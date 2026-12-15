"""Dump a 3DS layout animation (CLAN / .bclan): which panes/materials it animates, targets and keys.

  python tools/bclan.py <file.bclan>
"""
import struct, sys

def sections(d):
    hdr = struct.unpack_from("<H", d, 6)[0]; n = struct.unpack_from("<I", d, 0x10)[0]
    off = hdr; out = []
    for _ in range(n):
        tag = d[off:off + 4]; size = struct.unpack_from("<I", d, off + 4)[0]
        out.append((tag.decode(), off, size)); off += size
    return out

def dump(path):
    d = open(path, "rb").read()
    for tag, off, size in sections(d):
        if tag == "pat1":
            order, ngroups, name_off, groups_off, start, end = struct.unpack_from("<HHIIhh", d, off + 8)
            print(f"pat1: frames {start}..{end}, groups {ngroups}")
        if tag != "pai1": continue
        frame_size, loop, ntex, nent, ent_off = struct.unpack_from("<HB1xHHI", d, off + 8)
        print(f"pai1: frameSize {frame_size} loop {loop} textures {ntex} entries {nent}")
        for i in range(nent):
            eo = off + struct.unpack_from("<I", d, off + ent_off + 4 * i)[0]
            name = d[eo:eo + 0x14].split(b"\0")[0].decode()
            ntags, is_mat = d[eo + 0x14], d[eo + 0x15]
            print(f"  {'mat ' if is_mat else 'pane'} {name}")
            for t in range(ntags):
                to = eo + struct.unpack_from("<I", d, eo + 0x18 + 4 * t)[0]
                magic = d[to:to + 4].decode(); n = d[to + 4]
                for k in range(n):
                    ko = to + struct.unpack_from("<I", d, to + 8 + 4 * k)[0]
                    idx, target, ctype, _, nkeys = struct.unpack_from("<BBBBH", d, ko)
                    keys = []
                    for j in range(nkeys):
                        if ctype == 2:
                            f, v, s = struct.unpack_from("<3f", d, ko + 8 + 12 * j); keys.append((f, round(v, 1)))
                        else:
                            f, v = struct.unpack_from("<fH", d, ko + 8 + 8 * j); keys.append((f, v))
                    print(f"    {magic} idx {idx} target {target} curve {ctype}: {keys}")

if __name__ == "__main__":
    dump(sys.argv[1])
