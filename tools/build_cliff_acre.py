"""The blank model of an acre with raised ground: romfs/Bg/Outdoor/Models/vins_cliff.bcres.

A copy of the game's border cliff acre (grd_Ew_0: one rock shape, one grass shape), with room for many more vertices
and 16-bit indices. The program (native port_cliffs.cpp) loads it for every acre that has raised ground and writes that
acre's own vertices into it before the game looks at it. The last 0x40 bytes tell it where things are:
"VCLF", then for rock and grass: vertex buffer record, vertices, room for vertices, index record, indices, room.
usage: build_cliff_acre.py <folder with the game's Bg/Outdoor/Models>
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cgfx_model as M
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOM = ((1000, 2400, 48), (760, 2700, 44))          # rock, grass: vertices, indices, bytes a vertex (cliff_land.h ROCK_V ...)

def build(d):
    rd = M.R(d)
    data = struct.unpack_from("<H", d, 6)[0]
    model = rd.sections()[0][0][1]
    imag = data + rd.u32(data + 4)
    assert d[imag:imag + 4] == b"IMAG"
    out = bytearray(d)
    info = [0x464C4356]
    def place(n):
        out.extend(b"\0" * (-len(out) % 0x80))
        at = len(out); out.extend(b"\0" * n); return at
    mats = [n for n, _ in rd.dict(rd.rel(model + 0xc0))]
    assert mats == ["m_cliff", "m_grass"], mats
    for k, (nv, ni, stride) in enumerate(ROOM):
        sh = rd.rel(rd.rel(model + 0xc8) + 4 * k); vb = rd.rel(rd.rel(sh + 0x3c))
        assert rd.u32(vb + 0x24) == stride
        sub = rd.rel(rd.rel(sh + 0x30)); face = rd.rel(rd.rel(sub + 0x10)); fd = rd.rel(rd.rel(face + 4))
        ia, va = place(ni * 2), place(nv * stride)
        struct.pack_into("<I", out, fd, 0x1403); struct.pack_into("<I", out, fd + 8, ni * 2); struct.pack_into("<i", out, fd + 0xc, ia - fd - 0xc)
        struct.pack_into("<I", out, vb + 0x14, nv * stride); struct.pack_into("<i", out, vb + 0x18, va - vb - 0x18)
        # its box (what is off the screen is not drawn): the whole acre, raised ground and all, on the drum
        ob = rd.rel(sh + 0x1c)
        struct.pack_into("<3f9f3f", out, ob + 4, 256, 400, 256, 1, 0, 0, 0, 1, 0, 0, 0, 1, 640, 460, 660)
        info += [vb, va, nv, fd, ia, ni]
    out.extend(b"\0" * (-len(out) % 0x80)); out.extend(b"\0" * 0x40)
    out.extend(struct.pack("<13I", *info).ljust(0x40, b"\0"))
    struct.pack_into("<I", out, imag + 4, len(out) - imag); struct.pack_into("<I", out, 0xc, len(out))
    return bytes(out)

if __name__ == "__main__":
    src = open(os.path.join(sys.argv[1], "grd_Ew_0.bcres"), "rb").read()
    dst = f"{ROOT}/mod/romfs/Bg/Outdoor/Models/vins_cliff.bcres"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    b = build(src); open(dst, "wb").write(b); print("wrote", dst, len(b))
    print([(p.material, len(p.pos), len(p.tris)) for p in M.load(dst)["parts"]])
