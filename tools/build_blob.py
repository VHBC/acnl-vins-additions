"""Compile the C code in blob/ into mod/romfs/Vins/debug.bin (loaded by the game at 0xAF9000).

  python tools/build_blob.py           the PC build: NOTHING since 2026-11-14 (the recomp runs the whole mod as native
                                       code, its variables and tables included: no blob at all; a stale debug.bin is
                                       removed). The emptied build below is kept for --native-only.
  python tools/build_blob.py --native-only   the emptied blob of 2026-11-14 (no longer used by the recomp)
  python tools/build_blob.py --full    the whole C code (a plain emulator / Citra, or to compare)
  python tools/build_blob.py --dist    a release build: whole C code, debug mode only when L is held during
                                       Isabelle's title talk

Also writes blob/blob.map and work/blob_symbols.json (symbol -> address) for build_mod.py.

The PC build (the ACNL recomp, D:/acnl-recomp) runs every file of this C code as native C++ (its
ACNLRecomp/src/core/arm/recomp/native/port_*.cpp, by function name: recomp/hooks.txt; the user's request
2026-11-14, every file ported and confirmed in play). So there every function body is emptied, the names the game,
the mod's assembly and the native code reach are kept (__attribute__((used, retain)): their symbols and the data
the native code reads by name), and --gc-sections drops the rest. The marker vins_native_only tells the native code
(its self-test compares nothing then). The mod's assembly (start.S, noclip) is untouched. Such a blob only works
with a recomp build of the same names: never in a plain emulator, and not on the phone before an Android build.
"""
import glob, json, os, re, subprocess, sys
ROOT = r"C:/Projects/acnl-outdoor-furniture"
if not any(a in sys.argv for a in ("--full", "--dist", "--native-only")):
    stale = f"{ROOT}/mod/romfs/Vins/debug.bin"
    if os.path.exists(stale):
        os.remove(stale)
    print("PC build: no blob (the ACNL recomp runs the mod as native code; --full / --dist for a plain emulator)")
    sys.exit(0)
sys.argv = [a for a in sys.argv if a != "--native-only"]
GCC = r"C:/Program Files (x86)/Arm GNU Toolchain arm-none-eabi/12.2 mpacbti-rel1/bin"
RECOMP = r"D:/acnl-recomp"                 # the native ports: what the emptied build must keep
BLOB_BASE, BLOB_SIZE = 0xAF9000, 0x180000
SRC = f"{ROOT}/blob"; OBJ = f"{ROOT}/work/blob_obj"; OUT = f"{ROOT}/mod/romfs/Vins/debug.bin"
FULL_OBJ = f"{ROOT}/work/blob_obj_full"    # (the emptied build first builds the whole one here, to check against)
os.makedirs(OBJ, exist_ok=True); os.makedirs(os.path.dirname(OUT), exist_ok=True)
CFLAGS = ["-march=armv6k", "-mtune=mpcore", "-marm", "-mfloat-abi=hard", "-mfpu=vfp", "-Os",
          "-ffreestanding", "-fno-builtin", "-nostdlib", "-ffunction-sections", "-fdata-sections",
          "-fno-exceptions", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra",
          "-Wno-unused-parameter"]
NATIVE_ONLY = True
if "--dist" in sys.argv:                 # a release: the Debug tab only after holding L at Isabelle (blob/looks.c)
    CFLAGS.append("-DVINS_DIST"); sys.argv.remove("--dist"); NATIVE_ONLY = False
if "--full" in sys.argv:
    sys.argv.remove("--full"); NATIVE_ONLY = False
def run(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(r.stdout, r.stderr); sys.exit(1)
    if r.stderr.strip(): print(r.stderr.strip())
    return r.stdout

# ---- the emptied build ------------------------------------------------------------------------------------------
def keep_names():
    """What must stay: every name recomp/hooks.txt lists (replaced functions, data the native code reads), every name
    the native ports use (BLOB_FN / BLOB_VAR / Sym / CB / PG / Glob / Needs), and build_mod.py's."""
    keep = {"dopt_table", "item_models", "edit_paint", "blob_init"}
    hooks = f"{RECOMP}/recomp/hooks.txt"
    assert os.path.exists(hooks), f"{hooks} is missing: the emptied build needs the recomp's names (or use --full)"
    for line in open(hooks, encoding="utf-8"):
        f = line.split("#")[0].split()
        if not f:
            continue
        if f[0] == "at":                       # "at 0xADDR kind:FN ...": the mod's FN; other names are glue.cpp's
            if len(f) >= 3 and ":" in f[2]:
                keep.add(f[2].split(":", 1)[1])
            continue
        if f[0] == "skip":
            continue
        if f[0] == "word":                     # "word 0xADDR FN 0xSTOCK": the mod's FN
            if len(f) >= 3:
                keep.add(f[2])
            continue
        keep |= {w for w in f if re.fullmatch(r"[A-Za-z_]\w*", w)} - {"data"}
    for p in glob.glob(f"{RECOMP}/ACNLRecomp/src/core/arm/recomp/native/*.cpp"):
        s = open(p, encoding="utf-8", errors="replace").read()
        keep |= set(re.findall(r"BLOB_(?:FN|VAR)\(\s*[^,]+?,\s*(\w+)", s))
        keep |= set(re.findall(r'(?:Sym|CB|PG|Glob<[^>]*>|Symbol|Has|Hook|need_\w+)\s*[({]\s*"(\w+)"', s))
        keep |= set(re.findall(r'"(PG_\w+)"', s))       # (debug menu pages, also by names held in tables)
    return keep

TOKEN = re.compile(r'''(?P<ws>\s+)|(?P<mark>^\#[^\n]*)|(?P<str>"(?:\\.|[^"\\])*")|(?P<chr>'(?:\\.|[^'\\])*')|'''
                   r'''(?P<id>[A-Za-z_]\w*)|(?P<num>\.?\d[\w.]*)|(?P<op>.)''', re.M | re.S)
OPEN, CLOSE = "([{", ")]}"
def tokens(text):
    out = []
    for m in TOKEN.finditer(text):
        k = m.lastgroup
        if k not in ("ws", "mark"):
            out.append((k, m.group(), m.start(), m.end()))
    return out

def empty_out(text, keep):
    """Preprocessed C -> the same declarations with every function body emptied; declarations of kept names lose
    their `static` (this toolchain ignores __attribute__((retain)), so they are kept as global linker roots: -u) and
    get __attribute__((used)). -> (new text, [kept names found])."""
    t = tokens(text)
    match = {}                                   # bracket token index -> its partner
    stack = []
    for i, (k, v, s, e) in enumerate(t):
        if k == "op" and v in OPEN:
            stack.append(i)
        elif k == "op" and v in CLOSE:
            j = stack.pop()
            match[i], match[j] = j, i
    edits = []                                   # (start, end, replacement)
    found = []
    def keep_item(first, last):                  # tokens [first, last): drop `static`, mark used
        edits.append((t[first][2], t[first][2], "__attribute__((used)) "))
        depth = 0
        for j in range(first, last):
            v = t[j][1]
            if v in OPEN: depth += 1
            elif v in CLOSE: depth -= 1
            elif v == "static" and depth == 0: edits.append((t[j][2], t[j][3], ""))
    i, start = 0, 0                              # start: the current top-level item's first token
    while i < len(t):
        k, v, s, e = t[i]
        if k == "op" and v == ";":
            decl = t[start:i]
            if decl and decl[0][1] not in ("extern", "typedef"):
                depth, names, proto, init = 0, [], False, False
                for j, (dk, dv, ds, de) in enumerate(decl):
                    nxt = decl[j + 1][1] if j + 1 < len(decl) else ";"
                    if dk == "op" and dv in OPEN: depth += 1
                    elif dk == "op" and dv in CLOSE: depth -= 1
                    elif dk == "op" and dv == "=" and depth == 0: init = True
                    elif dk == "op" and dv == "," and depth == 0: init = False
                    elif dk == "id" and depth == 0 and not init:
                        if nxt == "(" and dv in keep:
                            proto = True                        # a prototype: only its `static` goes
                        elif nxt in (",", ";", "[", "=", "__attribute__"):
                            names.append(dv)                    # a declarator's name
                if any(n in keep for n in names):
                    keep |= set(names)                          # (one declaration: all of its names alike)
                    keep_item(start, i)
                    found += names
                elif proto:
                    keep_item(start, i)
            i += 1; start = i
            continue
        if k == "op" and v == "{":
            # a function body: the token before it (attributes skipped) closes a parameter list, and no '=' before
            j = i - 1; name = None
            while j >= start and t[j][1] == ")":
                o = match[j]
                if o - 1 >= start and t[o - 1][1] in ("__attribute__", "__attribute"):
                    j = o - 2
                    continue
                if o - 1 >= start and t[o - 1][0] == "id":
                    name = t[o - 1][1]
                break
            is_fn = name is not None and not any(x[1] == "=" for x in t[start:i])
            if is_fn:
                end = match[i]
                edits.append((s, t[end][3], "{ }"))
                if name in keep:
                    keep_item(start, i)
                    found.append(name)
                i = end + 1; start = i
                continue
            i = match[i] + 1                          # a struct / union / enum body or an initializer: inside the item
            continue
        i += 1
    for a, b, r in sorted(edits, key=lambda x: (x[0], x[1]), reverse=True):
        text = text[:a] + r + text[b:]
    return text, found

# Walk-through-walls copy of the player's move/collision function FUN_0064f610 (0x64f610..0x64fdc8, code and
# its literal pools), with vapecord's eight collision patches applied. Branches out of the function are
# re-encoded for the copy's address, which is only known after linking: link twice.
import struct
CODE = open(f"{ROOT}/work/code.bin", "rb").read()
MV0, MV1 = 0x64f610, 0x64fdc8
NOCLIP_PATCH = {0x64f924: 0xEA000094, 0x64f93c: 0xEA000052, 0x64faa0: 0xEA000001, 0x64fb18: 0xEA000014,
                0x64fbcc: 0xE1A00000, 0x64fbe4: 0xE1A00000, 0x64fbe8: 0xEA000026, 0x64fc14: 0xEA000065}
def gen_noclip(dest):
    words = []; moved = 0
    for a in range(MV0, MV1, 4):
        v = NOCLIP_PATCH.get(a, struct.unpack_from("<I", CODE, a - 0x100000)[0])
        if (v & 0x0E000000) == 0x0A000000:                       # B / BL / BLX imm
            off = (v & 0xFFFFFF) << 2
            if off & 0x2000000: off -= 0x4000000
            if (v >> 28) == 0xF: off += ((v >> 24) & 1) << 1     # BLX: H bit
            tgt = a + 8 + off
            if not (MV0 <= tgt < MV1):
                na = dest + (a - MV0); noff = tgt - (na + 8)
                if (v >> 28) == 0xF:
                    v = 0xFA000000 | ((noff & 2) << 23) | ((noff >> 2) & 0xFFFFFF)
                else:
                    v = (v & 0xFF000000) | ((noff >> 2) & 0xFFFFFF)
                moved += 1
        words.append(v)
    with open(f"{SRC}/noclip_gen.S", "w") as f:
        f.write("@ GENERATED by tools/build_blob.py: copy of FUN_0064f610 with collision off. Do not edit.\n")
        f.write("    .section .text.noclip, \"ax\"\n    .arm\n    .global move_noclip\nmove_noclip:\n")
        for v in words: f.write(f"    .word {v:#010x}\n")
    return moved

def symbols(elf):
    syms = {}
    for line in run(f"{GCC}/arm-none-eabi-nm", elf).splitlines():
        a, t, n = line.split()[:3]; syms[n] = int(a, 16)
    return syms

def link(objs, obj_dir, map_file, roots=()):
    elf = f"{obj_dir}/blob.elf"
    ld = f"{SRC}/blob_native.ld" if roots else f"{SRC}/blob.ld"   # the emptied build: variables 1 MB up (see there)
    run(f"{GCC}/arm-none-eabi-gcc", *CFLAGS, "-T", ld, "-Wl,--gc-sections", f"-Wl,-Map,{map_file}",
        *[f"-Wl,-u,{n}" for n in sorted(roots)], *objs, "-lgcc", "-o", elf)
    return elf

def build_full(obj_dir, map_file):
    os.makedirs(obj_dir, exist_ok=True)
    objs = []
    for src in sorted(glob.glob(f"{SRC}/*.c") + glob.glob(f"{SRC}/*.S")):
        o = f"{obj_dir}/{os.path.basename(src)}.o"; objs.append(o)
        run(f"{GCC}/arm-none-eabi-gcc", *CFLAGS, "-c", src, "-o", o)
    return link(objs, obj_dir, map_file)

def build_native_only(keep, roots):
    objs = []; found = set()
    for src in sorted(glob.glob(f"{SRC}/*.c")):
        base = os.path.basename(src)
        pre = run(f"{GCC}/arm-none-eabi-gcc", *CFLAGS, "-E", src)
        text, names = empty_out(pre, set(keep))
        found |= set(names)
        i_file = f"{OBJ}/{base[:-2]}.native.i"
        open(i_file, "w", encoding="utf-8", newline="\n").write(text)
        o = f"{OBJ}/{base}.o"; objs.append(o)
        run(f"{GCC}/arm-none-eabi-gcc", *CFLAGS, "-fno-ipa-icf", "-Wno-return-type", "-Wno-unused-function",
            "-Wno-unused-variable", "-Wno-unused-but-set-variable", "-Wno-unused-const-variable",
            "-Wno-attributes", "-c", i_file, "-o", o)
    marker = f"{OBJ}/native_only.c"
    open(marker, "w").write("/* GENERATED by tools/build_blob.py: this blob's C code is emptied out (the recomp runs it\n"
                            "   natively). The native code looks for this name. */\n"
                            "const int vins_native_only = 1;\n")
    objs.append(f"{OBJ}/native_only.c.o")
    run(f"{GCC}/arm-none-eabi-gcc", *CFLAGS, "-c", marker, "-o", objs[-1])
    for src in sorted(glob.glob(f"{SRC}/*.S")):
        o = f"{OBJ}/{os.path.basename(src)}.o"; objs.append(o)
        run(f"{GCC}/arm-none-eabi-gcc", *CFLAGS, "-c", src, "-o", o)
    return link(objs, OBJ, f"{SRC}/blob.map", set(roots) | {"vins_native_only"})

def build():
    if NATIVE_ONLY:
        full = symbols(build_full(FULL_OBJ, f"{FULL_OBJ}/blob.map"))
        keep = keep_names()
        elf = build_native_only(keep, keep & set(full))
    else:
        elf = build_full(OBJ, f"{SRC}/blob.map")
    run(f"{GCC}/arm-none-eabi-objcopy", "-O", "binary", "-j", ".header", "-j", ".text", "-j", ".rodata", "-j", ".data", elf, OUT)
    syms = symbols(elf)
    json.dump({k: hex(v) for k, v in syms.items()}, open(f"{ROOT}/work/blob_symbols.json", "w"), indent=1)
    data = open(OUT, "rb").read()
    open(OUT, "wb").write(data + bytes(-len(data) % 16))   # whole words: the boot loader copies 4 bytes at a time
    size = os.path.getsize(OUT); bss = syms["__bss_end"] - syms["__bss_start"]
    assert BLOB_BASE + size + bss <= BLOB_BASE + BLOB_SIZE, "blob too large"
    assert open(OUT, "rb").read(4) == b"VINS"
    if NATIVE_ONLY:
        lost = sorted(n for n in keep if n in full and n not in syms)
        assert not lost, f"the emptied build lost names the recomp uses: {lost}"
        fsize = full["__blob_file_end"] - BLOB_BASE; fbss = full["__bss_end"] - full["__bss_start"]
        print(f"native only: {len(keep & set(full))} names kept; whole C code would be {fsize:#x} file + {fbss:#x} bss")
    print(f"blob: {size:#x} bytes file + {bss:#x} bss of {BLOB_SIZE:#x}; vins state at {syms.get('vins', 0):#x}")

gen_noclip(0)
build()
dest = int(json.load(open(f"{ROOT}/work/blob_symbols.json"))["move_noclip"], 16)
moved = gen_noclip(dest)
build()
assert int(json.load(open(f"{ROOT}/work/blob_symbols.json"))["move_noclip"], 16) == dest
print(f"walk-through-walls copy at {dest:#x}, {moved} outside calls re-encoded")
