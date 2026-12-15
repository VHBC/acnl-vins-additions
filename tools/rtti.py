"""Recover RTTI class names, type_info objects and vtables from code.bin."""
import re, struct, sys, json
BASE = 0x100000
d = open(r"C:/Projects/acnl-outdoor-furniture/work/code.bin", "rb").read()
RO0, RO1 = 0x839000, 0x945000 + 0x3e000
TEXT1 = 0x100000 + 0x7387a8
def u32(a): return struct.unpack_from("<I", d, a - BASE)[0]
words = struct.unpack_from(f"<{len(d)//4}I", d)
refs = {}
for i, w in enumerate(words):
    if RO0 <= w < RO1:
        refs.setdefault(w, []).append(BASE + i * 4)
def demangle(s):
    # minimal Itanium nested-name demangle
    out, i = [], 0
    nested = s.startswith("N")
    if nested: i = 1
    while i < len(s):
        m = re.match(r"\d+", s[i:])
        if not m: break
        n = int(m.group()); i += len(m.group())
        out.append(s[i:i+n]); i += n
        if not nested: break
    rest = s[i:]
    return "::".join(out) + ("" if rest in ("", "E") else "<" + rest[:40] + ">")
classes = {}
for m in re.finditer(rb"(?:N?\d+[A-Za-z_][\x21-\x7e]{1,300}?)\x00", d[RO0-BASE:RO1-BASE]):
    s = m.group()[:-1].decode()
    addr = RO0 + m.start()
    if not re.match(r"^(N(\d+[A-Za-z_]\w*)+|(\d+)[A-Za-z_]\w*)", s): continue
    for ti_name_ref in refs.get(addr, []):
        ti = ti_name_ref - 4          # type_info: [vtable_of_typeinfo, name, (base)]
        for vt_ref in refs.get(ti, []):
            # vtable layout: [offset_to_top=0][typeinfo][vfuncs...]
            if u32(vt_ref - 4) == 0:
                first = u32(vt_ref + 4)
                if 0x100000 <= first < TEXT1:
                    classes.setdefault(demangle(s), {"name": addr, "ti": ti, "vtables": []})["vtables"].append(vt_ref + 4)
        classes.setdefault(demangle(s), {"name": addr, "ti": ti, "vtables": []})
        base = u32(ti + 8) if ti + 8 < RO1 else 0
        classes[demangle(s)]["base_ti"] = base
ti2name = {v["ti"]: k for k, v in classes.items()}
for k, v in classes.items():
    v["base"] = ti2name.get(v.get("base_ti"), "")
json.dump(classes, open(r"C:/Projects/acnl-outdoor-furniture/work/rtti.json", "w"), indent=1)
pat = re.compile(sys.argv[1], re.I) if len(sys.argv) > 1 else None
print(len(classes), "classes")
for k in sorted(classes):
    v = classes[k]
    if pat is None or pat.search(k):
        print(f"{k:60s} ti={v['ti']:#x} vt={[hex(x) for x in v['vtables']]} base={v['base']}")
