"""Map static-module (static.crs) import patch sites to the CRO module that resolves them."""
import struct, sys
d = open(r"C:/Projects/acnl-outdoor-furniture/work/romfs/static.crs", "rb").read()
H = lambda o: struct.unpack_from("<I", d, o)[0]
seg_off, seg_n = H(0xC8), H(0xCC)
segs = [struct.unpack_from("<III", d, seg_off + i * 12) for i in range(seg_n)]
imod_off, imod_n = H(0xF0), H(0xF4)
def cstr(o):
    return d[o:d.index(b"\0", o)].decode()
def seg_addr(tag):
    s, off = tag & 0xF, tag >> 4
    return segs[s][0] + off          # for the CRS, segment offset field holds the load address
sites = {}
for i in range(imod_n):
    name_off, idx_head, idx_n, anon_head, anon_n = struct.unpack_from("<5I", d, imod_off + i * 20)
    name = cstr(name_off)
    for j in range(anon_n):
        sym_tag, patch_off = struct.unpack_from("<II", d, anon_head + j * 8)
        # walk the patch list
        p = patch_off
        while True:
            tgt, ptype, last, resolved, _, addend = struct.unpack_from("<IBBBBI", d, p)
            sites.setdefault(seg_addr(tgt), []).append((name, sym_tag, ptype, addend))
            if last: break
            p += 12
if __name__ == "__main__":
    print("segments:", [(hex(a), hex(s), t) for a, s, t in segs])
    import collections
    print(collections.Counter(n for v in sites.values() for n, *_ in v).most_common(40))
    for a in sys.argv[1:]:
        a = int(a, 0)
        print(hex(a), sites.get(a))
