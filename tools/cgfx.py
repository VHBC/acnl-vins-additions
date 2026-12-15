"""Minimal reader for CTR .bcres (CGFX) files: walk the DATA dictionaries and list or patch textures.

Relative pointers in CGFX are relative to the address of the pointer field itself.
DATA holds 16 (count, dict pointer) pairs: 0 models, 1 textures, 2 LUTs, 3 materials, 4 shaders, 5 cameras,
6 lights, 7 fogs, 8 environments, 9 skeletal anims, 10 texture anims, 11 visibility anims, 12 camera anims,
13 light anims, 14 fog anims, 15 emitters.
"""
import struct, sys

FORMATS = {0: "RGBA8", 1: "RGB8", 2: "RGBA5551", 3: "RGB565", 4: "RGBA4", 5: "LA8", 6: "HILO8", 7: "L8",
           8: "A8", 9: "LA4", 10: "L4", 11: "A4", 12: "ETC1", 13: "ETC1A4"}
BPP = {0: 32, 1: 24, 2: 16, 3: 16, 4: 16, 5: 16, 6: 16, 7: 8, 8: 8, 9: 8, 10: 4, 11: 4, 12: 4, 13: 8}

def u32(d, o): return struct.unpack_from("<I", d, o)[0]
def rel(d, o):
    v = u32(d, o)
    return o + v if v else 0
def cstr(d, o): return d[o:d.index(b"\0", o)].decode("latin1")

def dict_entries(d, o):
    """CGFX DICT at o -> [(name, data offset)]."""
    assert d[o:o + 4] == b"DICT", d[o:o + 4]
    n = u32(d, o + 8); out = []
    for i in range(n):
        e = o + 0x1c + 0x10 * i            # skip the root node (0x10 bytes after the 0xC header)
        out.append((cstr(d, rel(d, e + 8)), rel(d, e + 12)))
    return out

def sections(d):
    assert d[:4] == b"CGFX"
    hs = struct.unpack_from("<H", d, 6)[0]
    data = hs
    assert d[data:data + 4] == b"DATA"
    out = []
    for k in range(16):
        cnt = u32(d, data + 8 + 8 * k)
        p = rel(d, data + 12 + 8 * k)
        out.append(dict_entries(d, p) if cnt and p else [])
    return out

def textures(d):
    """[(name, txob offset, width, height, mips, format, data offset, data size)]"""
    out = []
    for name, o in sections(d)[1]:
        assert d[o + 4:o + 8] == b"TXOB", d[o + 4:o + 8]
        h, w = u32(d, o + 0x18), u32(d, o + 0x1c)
        mips = u32(d, o + 0x28); fmt = u32(d, o + 0x34)
        img = rel(d, o + 0x38)
        ih, iw, size = u32(d, img), u32(d, img + 4), u32(d, img + 8)
        dat = rel(d, img + 12)
        out.append((name, o, w, h, mips, fmt, dat, size))
    return out

if __name__ == "__main__":
    d = open(sys.argv[1], "rb").read()
    for k, s in enumerate(sections(d)):
        if s: print(k, [n for n, _ in s])
    for t in textures(d):
        print(t[0], f"{t[2]}x{t[3]} mips={t[4]} {FORMATS.get(t[5], t[5])} data@{t[6]:#x} size={t[7]:#x}")
