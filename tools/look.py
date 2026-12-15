"""Look something up in the decompiled-code index (build it with tools/build_index.py).

  python tools/look.py 0x67bec0        everything known about a function or address: names, class slots,
                                       strings it references, our notes, the decompile file
  python tools/look.py AcFtrChair      classes whose name contains the text, with their vtable functions
  python tools/look.py "Indoor"        strings containing the text and the functions that reference them
  python tools/look.py -n 0x67bec0 a_button_handler "player A-button dispatcher"     add or replace a name
Matching is case-insensitive. Use quotes for text with spaces.
"""
import csv, os, sys
ROOT = r"C:/Projects/acnl-outdoor-furniture"; IDX = f"{ROOT}/work/index"
def rows(name):
    p = f"{IDX}/{name}.tsv"
    if not os.path.exists(p): return []
    with open(p, encoding="utf-8", errors="replace") as f:
        return list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))[1:]
def show_addr(a):
    key = f"{a:#x}"
    for r in rows("names"):
        if r and r[0] == key: print(f"name: {r[1]}   {r[2] if len(r) > 2 else ''}")
    fr = [r for r in rows("functions") if r[0] == key]
    if fr:
        r = fr[0]; print(f"function {key}  size {r[1]}  callers {r[2]}  ->  work/dc/f_{a:08x}.c")
    else:
        fs = sorted(int(r[0], 16) for r in rows("functions"))
        prev = [e for e in fs if e <= a]
        if prev: print(f"{key} is not a function entry; nearest function before it: {prev[-1]:#x}")
    for r in rows("classes"):
        if r[4] == key: print(f"class slot: {r[0]} (base {r[1]})  vtable {r[2]} + {r[3]}")
    st = [r for r in rows("strings") if r[0] == key]
    for r in st[:25]: print(f'string: "{r[2]}"')
    nt = [r for r in rows("notes") if r[0] == key]
    for r in nt[:40]: print(f"note [{r[1]}]: {r[2]}")
    if len(nt) > 40: print(f"... {len(nt) - 40} more notes")
def show_text(t):
    t = t.lower(); n = 0
    for r in rows("names"):
        if len(r) > 1 and t in (r[1] + " " + (r[2] if len(r) > 2 else "")).lower():
            print(f"name: {r[0]}  {r[1]}  {r[2] if len(r) > 2 else ''}"); n += 1
    seen = set()
    for r in rows("classes"):
        if t in r[0].lower():
            if r[0] not in seen:
                if len(seen) >= 12: break
                seen.add(r[0]); print(f"class {r[0]}  (base {r[1]})  vtable {r[2]}")
            print(f"    +{r[3]:6s} {r[4]}")
    for r in rows("strings"):
        if t in r[2].lower():
            print(f'string "{r[2]}"  used by {r[0]} (at {r[1]})'); n += 1
            if n > 60: print("... more; narrow the text"); break
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit()
    if a[0] == "-n":
        addr = f"{int(a[1], 16):#x}"; keep = [r for r in rows("names") if r and r[0] != addr]
        keep.append([addr, a[2], a[3] if len(a) > 3 else ""])
        with open(f"{IDX}/names.tsv", "w", encoding="utf-8") as f:
            f.write("address\tname\tnote\n")
            for r in sorted(keep, key=lambda r: int(r[0], 16)): f.write("\t".join(r) + "\n")
        print("named", addr, a[2])
    else:
        try: show_addr(int(a[0], 16) if a[0].lower().startswith("0x") else int("x", 16))
        except ValueError: show_text(" ".join(a))
