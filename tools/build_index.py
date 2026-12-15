"""Build the lookup index over the decompiled main executable (work/dc/f_<entry>.c).

Outputs (work/index/, tab-separated, one header line each):
  functions.tsv  entry, size, callers (count in the export header), class slots, strings (count), notes (count)
  classes.tsv    class, base, vtable, slot, function            (from RTTI: work/rtti.json)
  strings.tsv    function, reference address, string             (text literal pools -> rodata/data strings)
  notes.tsv      address, source file:line, text                 (every mention in our findings, notes and patch generators)
  names.tsv      address, name, note                             (hand-curated names; edited by hand or by Claude, never regenerated)
Re-run any time: python tools/build_index.py
"""
import bisect, glob, json, os, re, struct, sys
ROOT = r"C:/Projects/acnl-outdoor-furniture"
BASE, TEXT_END, RO_END, DATA_END = 0x100000, 0x839000, 0x945000, 0x982740
code = open(f"{ROOT}/work/code.bin", "rb").read()
u32 = lambda a: struct.unpack_from("<I", code, a - BASE)[0]
OUT = f"{ROOT}/work/index"; os.makedirs(OUT, exist_ok=True)

# ---- functions on disk
funcs = {}
for p in glob.glob(f"{ROOT}/work/dc/f_*.c"):
    try: e = int(os.path.basename(p)[2:-2], 16)
    except ValueError: continue
    with open(p, encoding="utf-8", errors="replace") as f:
        h1 = f.readline(); h2 = f.readline()
    m = re.search(r"size (\d+)", h1)
    funcs[e] = [int(m.group(1)) if m else 0, max(0, len(h2.split()) - 2)]
entries = sorted(funcs)
def func_of(addr):
    """Function containing addr (by the exported entry list), or None."""
    i = bisect.bisect_right(entries, addr) - 1
    if i < 0: return None
    e = entries[i]
    return e if addr < e + max(funcs[e][0], 4) + 0x400 else None      # literal pools sit just past the body

# ---- classes: RTTI vtables -> slots
rtti = json.load(open(f"{ROOT}/work/rtti.json"))
vt_starts = sorted(v for c in rtti.values() for v in c["vtables"])
slots = {}                                   # function -> ["Class+0xNN", ...]
with open(f"{OUT}/classes.tsv", "w", encoding="utf-8") as o:
    o.write("class\tbase\tvtable\tslot\tfunction\n")
    for name, c in sorted(rtti.items()):
        for vt in c["vtables"]:
            if not (TEXT_END <= vt < DATA_END): continue
            nxt = vt_starts[bisect.bisect_right(vt_starts, vt)] if bisect.bisect_right(vt_starts, vt) < len(vt_starts) else DATA_END
            a = vt
            while a < min(nxt - 8, DATA_END - 4):
                f = u32(a)
                if not (BASE <= (f & ~1) < TEXT_END): break
                o.write(f"{name}\t{c['base']}\t{vt:#x}\t{a - vt:#x}\t{f & ~1:#x}\n")
                slots.setdefault(f & ~1, []).append(f"{name}+{a - vt:#x}")
                a += 4

# ---- strings referenced from text literal pools
def cstr(a):
    if not (TEXT_END <= a < DATA_END): return None
    off = a - BASE; end = code.find(b"\0", off, off + 200)
    if end < 0 or end - off < 4: return None
    s = code[off:end]
    return s.decode("ascii") if all(32 <= ch < 127 for ch in s) else None
nstr = {}
with open(f"{OUT}/strings.tsv", "w", encoding="utf-8") as o:
    o.write("function\tref\tstring\n")
    for a in range(BASE, TEXT_END, 4):
        v = u32(a)
        if TEXT_END <= v < DATA_END:
            s = cstr(v)
            if s:
                f = func_of(a)
                if f is not None:
                    o.write(f"{f:#x}\t{a:#x}\t{s}\n"); nstr[f] = nstr.get(f, 0) + 1

# ---- strings the decompiler resolved inside each function (covers pc-relative references too)
lit = re.compile(r'"([^"\\\n]{4,120})"')
with open(f"{OUT}/strings.tsv", "a", encoding="utf-8") as o:
    for e in entries:
        with open(f"{ROOT}/work/dc/f_{e:08x}.c", encoding="utf-8", errors="replace") as f:
            body = f.read()
        if '"' not in body: continue
        for t in sorted(set(lit.findall(body))):
            o.write(f"{e:#x}\tdecompiler\t{t}\n"); nstr[e] = nstr.get(e, 0) + 1

# ---- notes: every address mentioned in our own write-ups
SRC = glob.glob(f"{ROOT}/work/findings/*.md") + glob.glob(f"{ROOT}/tools/build_*.py") + \
      glob.glob(os.path.expanduser("~/.claude/projects/*/memory/acnl-outdoor-furniture.md"))
pat = re.compile(r"(?:FUN_00|0x)([0-9a-fA-F]{6,7})\b")
nnote = {}
with open(f"{OUT}/notes.tsv", "w", encoding="utf-8") as o:
    o.write("address\tsource\ttext\n")
    for p in SRC:
        if not os.path.exists(p) or re.search(r"build_mod_v|build_mod_va", p): continue
        for ln, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
            seen = set()
            for m in pat.finditer(line):
                a = int(m.group(1), 16)
                if not (BASE <= a < 0xb00000) or a in seen: continue
                seen.add(a)
                o.write(f"{a:#x}\t{os.path.basename(p)}:{ln}\t{line.strip()[:300]}\n")
                if a in funcs: nnote[a] = nnote.get(a, 0) + 1

# ---- names.tsv is hand-curated: create once, never overwrite
if not os.path.exists(f"{OUT}/names.tsv"):
    open(f"{OUT}/names.tsv", "w", encoding="utf-8").write("address\tname\tnote\n")

with open(f"{OUT}/functions.tsv", "w", encoding="utf-8") as o:
    o.write("entry\tsize\tcallers\tclass_slots\tstrings\tnotes\n")
    for e in entries:
        o.write(f"{e:#x}\t{funcs[e][0]}\t{funcs[e][1]}\t{' '.join(slots.get(e, [])[:6])}\t{nstr.get(e, 0)}\t{nnote.get(e, 0)}\n")
print(f"functions {len(entries)}, with class slot {sum(1 for e in entries if e in slots)}, "
      f"with strings {len(nstr)}, with notes {len(nnote)}; classes {len(rtti)}")
