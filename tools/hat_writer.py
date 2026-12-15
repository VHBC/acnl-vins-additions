"""Write a custom hat / helmet / wig / accessory model (.bcres) from plain mesh + texture data (findings/headwear.md).

Pure Python (no PIL / numpy) so the clothes add-on (vins_cloth) can bundle it.

Templates (stock files, shipped with their art removed: stripped()), one model, no skeleton, one mesh / shape /
material / texture a part, the way every stock hat is made:
  "hair"  material "h": takes the player's hair colour in the game (as on wigs)   texture "h"
  "main"  any other material: the ordinary textured material                       its texture
TEMPLATES says which stock file a piece is written on: the smallest that has its parts, because the game loads a
piece into a buffer that holds the stock pieces (an accessory of 15.5 KB on the afro cap did not show on the player,
2026-11-18; the largest stock accessory is 10,880 bytes): BUDGET.
Both shapes are unskinned with no bone palette: positions are in the player's head bone's space (game units: x up,
y side, z forward), vertex stride 24 = position 3 floats, UV 2 floats, normal 3 signed bytes (1/127) + 1 pad.
Textures ETC1A4 (any power-of-two size 8..128). The alpha depends on the material: a hat's (red cap, afro cap: no
alpha test) uses it as the shine mask; an accessory's (blue glasses: alpha test GREATER 128, PICA 0x104) draws only
pixels with alpha above 128, so there it is a cut-out (a fixed shine of 102 made a whole piece invisible on the player,
2026-11-18). The caller fills it accordingly. A part that is not used gets one zero-size triangle (draws nothing) and an 8x8 texture.

The template's art lives in IMAG behind exactly six pointers (each shape's index stream and vertex buffer, each
texture's image); IMAG is rebuilt from scratch, as in bcres_writer.py (the furniture writer).
"""
import math
import struct
try:
    from . import etc1
except ImportError:
    import etc1

MAX_VERTS = 1500   # per part (no splitting). The biggest stock piece (Midna's Mask) has 600 vertices and 447
MAX_TRIS = 1500    # triangles in all, files up to 28 KB: STOCK_MAX_VERTS; how far past that the game goes is not
STOCK_MAX_VERTS = 600  # known yet (a hat loads with the player's own model): the add-on warns past it
PARTS = ("hair", "main")
# which stock file a piece is written on (the template's overhead: the afro cap 6520 bytes, the others 3832)
TEMPLATES = {
    "hair": "Item/Model/hlmt_afro_cap.bcres",       # a hair part (+ a main part): any category
    "hat": "Item/Model/cap_cap_red.bcres",          # a hat with a main part only
    "accessory": "Item/Model/acc_glass_blu.bcres",  # an accessory with a main part only (an accessory's material)
}
# the largest stock file of a kind (bytes): what the game is known to load into the player's model
BUDGET = {"hat": 28416, "accessory": 10880}


def _u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def _rel(d, o):
    v = struct.unpack_from("<i", d, o)[0]
    return o + v if v else 0


def _cstr(d, o):
    return d[o:d.index(b"\0", o)].decode("latin1")


def _dict(d, p):
    return [(_cstr(d, _rel(d, p + 0x1c + 0x10 * i + 8)), _rel(d, p + 0x1c + 0x10 * i + 12)) for i in range(_u32(d, p + 8))]


class Template:
    """A template's patchable fields: per part its shape's index stream / vertex buffer / bounding box, and its
    material's texture object and image."""

    def __init__(self, d):
        assert d[:4] == b"CGFX", "not a CGFX file"
        self.d = bytearray(d)
        data = struct.unpack_from("<H", d, 6)[0]
        self.data = data
        self.imag = data + _u32(d, data + 4)
        assert d[self.imag:self.imag + 4] == b"IMAG"
        dicts = [_rel(d, data + 12 + 8 * k) for k in range(16)]
        model = _dict(d, dicts[0])[0][1]
        assert d[model + 4:model + 8] == b"CMDL" and not _u32(d, model) & 0x80, "a skinned model"
        mats = [n for n, _ in _dict(d, _rel(d, model + 0xc0))]
        texs = dict(_dict(d, dicts[1]))
        shapes = [_rel(d, _rel(d, model + 0xc8) + 4 * k) for k in range(_u32(d, model + 0xc4))]
        self.parts = {}
        for k in range(_u32(d, model + 0xb4)):
            me = _rel(d, _rel(d, model + 0xb8) + 4 * k)
            sh = shapes[_u32(d, me + 0x18)]
            mat = mats[_u32(d, me + 0x1c)]
            part = "hair" if mat == "h" else "main"
            assert part not in self.parts and mat in texs, f"unexpected material {mat}"
            sub = _rel(d, _rel(d, sh + 0x30))
            face = _rel(d, _rel(d, sub + 0x10))
            assert _u32(d, sh + 0x2c) == 1 and _u32(d, sub + 0xc) == 1 and _u32(d, face) == 1
            vb = _rel(d, _rel(d, sh + 0x3c))
            assert _u32(d, vb) == 0x40000002 and _u32(d, vb + 0x24) == 24
            txob = texs[mat]
            assert _u32(d, txob + 0x34) == 13, "ETC1A4 expected"
            self.parts[part] = dict(obb=_rel(d, sh + 0x1c), fdesc=_rel(d, _rel(d, face + 4)), vb=vb,
                                    txob=txob, img=_rel(d, txob + 0x38))
        assert "main" in self.parts, self.parts.keys()

    def stripped(self):
        """The template without its art (IMAG emptied): what the add-on ships."""
        out = bytearray(self.d[:self.imag]) + b"IMAG" + struct.pack("<I", 8)
        struct.pack_into("<I", out, 0xc, len(out))
        for p in self.parts.values():
            for o in (p["fdesc"] + 0xc, p["vb"] + 0x18, p["img"] + 0xc):
                struct.pack_into("<I", out, o, 0)
        return bytes(out)


def _uv_home(vertices, triangles):
    """Move each triangle's UVs by whole tiles so its centre lies in 0..1 (new vertices where a shared one moves)."""
    vs, out, seen = list(vertices), [], {}
    for t0 in range(0, len(triangles), 3):
        tri = triangles[t0:t0 + 3]
        du = math.floor(sum(vertices[i][1][0] for i in tri) / 3)
        dv = math.floor(sum(vertices[i][1][1] for i in tri) / 3)
        for i in tri:
            if du or dv:
                key = (i, du, dv)
                if key not in seen:
                    p, uv, n = vertices[i]
                    seen[key] = len(vs)
                    vs.append((p, (uv[0] - du, uv[1] - dv), n))
                i = seen[key]
            out.append(i)
    return vs, out


def counts(vertices, triangles):
    """-> (vertices, triangles) as build() writes a part"""
    vs, ts = _uv_home(vertices, triangles)
    return len(vs), len(ts) // 3


def _buffers(vertices, triangles):
    vbuf = bytearray()
    lo, hi = [1e9] * 3, [-1e9] * 3
    for (p, uv, n) in vertices:
        ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]) or 1.0
        nb = [max(-127, min(127, round(c / ln * 127))) for c in n]
        vbuf += struct.pack("<3f2f3bx", p[0], p[1], p[2], uv[0], uv[1], *nb)
        for k in range(3):
            lo[k] = min(lo[k], p[k])
            hi[k] = max(hi[k], p[k])
    if len(vertices) <= 256:
        ibuf, ifmt = bytes(triangles), 0x1401                       # GL_UNSIGNED_BYTE
    else:
        ibuf, ifmt = struct.pack(f"<{len(triangles)}H", *triangles), 0x1403
    return vbuf, ibuf, ifmt, lo, hi


EMPTY = ([((10.0, 0.0, 0.0), (0.5, 0.5), (1.0, 0.0, 0.0))] * 3, [0, 1, 2], 8, 8, [[(255, 255, 255, 0)] * 8] * 8)


def build(template_bytes, parts):
    """parts: {"hair" | "main": (vertices, triangles, tex_w, tex_h, tex_rows)}, either may be missing (not both).
    vertices: [((x, y, z), (u, v), (nx, ny, nz))] in the head bone's space; triangles: flat vertex indices;
    tex_rows: tex_h rows of tex_w (r, g, b, a) 0-255 tuples, TOP row first (UV v = 0 is the bottom row).
    -> .bcres bytes."""
    t = Template(template_bytes)
    assert any(parts.get(p) for p in PARTS), "nothing to write"
    assert not parts.get("hair") or "hair" in t.parts, "this template has no hair part"
    out = bytearray(t.d[:t.imag])
    data = t.data

    def aim(o, target):
        struct.pack_into("<i", out, o, target - o)

    for o in range(0, t.imag - 8, 4):                              # every texture unit: repeat, not mirrored repeat
        if struct.unpack_from("<I", out, o)[0] == 0x809f0081:     # (the UVs are moved into 0..1 per triangle)
            w = struct.unpack_from("<I", out, o + 8)[0]
            struct.pack_into("<I", out, o + 8, (w & ~0x7700) | 0x2200)
    imag_at = len(out)
    struct.pack_into("<I", out, data + 4, imag_at - data)          # DATA size
    imag = bytearray(b"IMAG\0\0\0\0")

    def place(buf):
        nonlocal imag
        while (imag_at + len(imag)) % 0x80:
            imag += b"\0"
        at = imag_at + len(imag)
        imag += buf
        return at

    for name in PARTS:
        if name not in t.parts:
            continue
        vertices, triangles, tw, th, rows = parts.get(name) or EMPTY
        assert tw in (8, 16, 32, 64, 128) and th in (8, 16, 32, 64, 128), (name, tw, th)
        assert len(rows) == th and all(len(r) == tw for r in rows), (name, "texture size")
        assert triangles and len(triangles) % 3 == 0, (name, "triangles")
        vertices, triangles = _uv_home(vertices, triangles)
        if len(vertices) > MAX_VERTS or len(triangles) // 3 > MAX_TRIS:
            raise ValueError(f"the {name} part has {len(vertices)} vertices and {len(triangles) // 3} triangles: "
                             f"at most {MAX_VERTS} and {MAX_TRIS}")
        p = t.parts[name]
        vbuf, ibuf, ifmt, lo, hi = _buffers(vertices, triangles)
        ia, va = place(ibuf), place(vbuf)
        struct.pack_into("<I", out, p["fdesc"], ifmt)
        struct.pack_into("<I", out, p["fdesc"] + 8, len(ibuf))
        aim(p["fdesc"] + 0xc, ia)
        struct.pack_into("<I", out, p["vb"] + 0x14, len(vbuf))
        aim(p["vb"] + 0x18, va)
        c = [(lo[k] + hi[k]) / 2 for k in range(3)]
        sz = [hi[k] - lo[k] for k in range(3)]
        struct.pack_into("<3f9f3f", out, p["obb"] + 4, *c, 1, 0, 0, 0, 1, 0, 0, 0, 1, *sz)
        tbuf = etc1.encode(rows, tw, th, True)
        ta = place(tbuf)
        struct.pack_into("<II", out, p["txob"] + 0x18, th, tw)
        struct.pack_into("<III", out, p["img"], th, tw, len(tbuf))
        aim(p["img"] + 0xc, ta)
    while (imag_at + len(imag)) % 0x80:
        imag += b"\0"
    struct.pack_into("<I", imag, 4, len(imag))
    out += imag
    struct.pack_into("<I", out, 0xc, len(out))
    return bytes(out)
