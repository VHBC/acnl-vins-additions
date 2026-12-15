"""Load a CRO module statically at a chosen base: internal relocations applied, imports from the static module
(static.crs: anonymous by segment tag, named by export name) resolved; imports from other modules are left
unresolved (pointing at 0x7b1b88, as before the game links them). Writes work/mods/<Name>_<base>.bin, the
same kind of image as the live dumps there (load it with Ghidra / capstone at <base>).

  python tools/cro_load.py <ModuleX.cro> <base hex>
"""
import struct, sys, os
ROOT = r"C:/Projects/acnl-outdoor-furniture"

def cstr(d, o):
    return d[o:d.index(b"\0", o)].decode("ascii", "replace")

def static_exports():
    d = open(f"{ROOT}/work/romfs/static.crs", "rb").read()
    H = lambda o: struct.unpack_from("<I", d, o)[0]
    segs = [struct.unpack_from("<III", d, H(0xC8) + i * 12) for i in range(H(0xCC))]
    addr = lambda tag: segs[tag & 0xF][0] + (tag >> 4)
    named = {}
    for i in range(H(0xD4)):
        no, tag = struct.unpack_from("<II", d, H(0xD0) + i * 8)
        named[cstr(d, no)] = addr(tag)
    return addr, named

def load(path, base):
    d = bytearray(open(path, "rb").read())
    H = lambda o: struct.unpack_from("<I", d, o)[0]
    segs = [struct.unpack_from("<III", d, H(0xC8) + i * 12) for i in range(H(0xCC))]
    end = (len(d) + 0xfff) & ~0xfff
    segbase = []
    for off, size, typ in segs:
        if typ == 3:                                          # bss after the file
            segbase.append(base + end); bss = size
        else:
            segbase.append(base + off)
    img = d + bytearray(bss if any(t == 3 for _, _, t in segs) else 0)
    img = img + bytearray(end + (bss if any(t == 3 for _, _, t in segs) else 0) - len(img))
    tagaddr = lambda tag: segbase[tag & 0xF] + (tag >> 4)
    def patch(target_tag, typ, value):
        t = tagaddr(target_tag); o = t - base
        if typ == 2: struct.pack_into("<I", img, o, value & 0xffffffff)
        elif typ == 3: struct.pack_into("<I", img, o, (value - t) & 0xffffffff)
        elif typ in (0x1c, 0x1d):
            w = struct.unpack_from("<I", img, o)[0]
            off = (value - t - 8) >> 2
            struct.pack_into("<I", img, o, (w & 0xff000000) | (off & 0xffffff))
        else: return 0
        return 1
    done = skipped = 0
    for i in range(H(0x12C)):                                 # internal relocations
        tag, typ, sseg, _, _, add = struct.unpack_from("<IBBBBI", d, H(0x128) + i * 12)
        done += patch(tag, typ, segbase[sseg] + add)
    saddr, snamed = static_exports()
    def batch(p, value):
        n = 0
        while True:
            tag, typ, last, _, _, add = struct.unpack_from("<IBBBBI", d, p)
            n += patch(tag, typ, value + add)
            if last: return n
            p += 12
    for i in range(H(0xF4)):                                  # import modules
        no, ih, inum, ah, anum = struct.unpack_from("<5I", d, H(0xF0) + i * 20)
        mod = cstr(d, no)
        for j in range(anum):
            tag, p = struct.unpack_from("<II", d, ah + j * 8)
            if mod.strip("|") == "static": done += batch(p, saddr(tag))
            else: skipped += 1
        skipped += inum if mod.strip("|") != "static" else 0
    for i in range(H(0x104)):                                 # named imports
        no, p = struct.unpack_from("<II", d, H(0x100) + i * 8)
        a = snamed.get(cstr(d, no))
        if a is not None: done += batch(p, a)
        else: skipped += 1
    name = os.path.basename(path).replace("Module", "").replace(".cro", "")
    out = f"{ROOT}/work/mods/{name}_{base:08x}.bin"
    open(out, "wb").write(img)
    print(f"{out}: {len(img):#x} bytes, segments {[hex(s) for s in segbase]}, {done} patches, {skipped} imports left")
    return out

if __name__ == "__main__":
    load(sys.argv[1], int(sys.argv[2], 16))
