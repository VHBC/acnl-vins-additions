"""Find ASCII strings in code.bin matching a regex and list ARM literal-pool references to them."""
import re, struct, sys
BASE = 0x100000
d = open(r"C:/Projects/acnl-outdoor-furniture/work/code.bin", "rb").read()
pat = re.compile(sys.argv[1].encode(), re.I)
words = struct.unpack_from(f"<{len(d)//4}I", d)
index = {}
for i, w in enumerate(words):
    if BASE <= w < BASE + len(d):
        index.setdefault(w, []).append(BASE + i * 4)
for m in re.finditer(rb"[\x20-\x7e]{4,}", d):
    s = m.group()
    if pat.search(s):
        addr = BASE + m.start()
        refs = index.get(addr, [])
        print(f"{addr:#x} {s.decode()[:110]!r} refs={[hex(r) for r in refs[:6]]}")
