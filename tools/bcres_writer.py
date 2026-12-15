"""Write a furniture model (.bcres) for the custom furniture system from plain mesh + texture data.

Pure Python (no PIL / numpy) so the Blender add-on can bundle it. The output keeps the structure of a template
model (the stock wooden box: one model, one rigid mesh, one material, one ETC1A4 texture) and replaces
everything that is art: the vertices, the triangles, the bounding box, the texture, and the names.

Template layout (CGFX, all pointers self-relative): DATA holds the objects, IMAG the raw buffers. Exactly
three pointers lead into IMAG: the index stream, the interleaved vertex buffer and the texture image; IMAG is
rebuilt from scratch with the new buffers. Vertex format (stride 24): position 3 floats, UV 2 floats, normal
3 signed bytes (scale 1/127) + 1 pad. Units: 1 floor tile = 32, Y up, origin at the centre of the footprint
on the floor; the model's front faces +Z. Texture rows are stored top row first: callers pass rows bottom
row first (Blender's pixel order, UV v = 0 at the bottom) and they are reversed here (confirmed in game with
an arrow texture). The texture's alpha has no visible effect with this material (tested 0/5/10/15 of 15).
"""
import struct
try:
    from . import etc1
except ImportError:
    import etc1

def _u32(d, o): return struct.unpack_from("<I", d, o)[0]
def _rel(d, o):
    v = _u32(d, o)
    return o + v if v else 0

class Template:
    """Offsets of the patchable fields of the template model."""
    def __init__(self, d):
        assert d[:4] == b"CGFX"
        self.d = bytearray(d)
        data = struct.unpack_from("<H", d, 6)[0]
        self.imag = data + _u32(d, data + 4)               # IMAG follows DATA
        assert d[self.imag:self.imag + 4] == b"IMAG"
        dicts = [_rel(d, data + 12 + 8 * k) for k in range(16)]
        self.model = _rel(d, dicts[0] + 0x1c + 12)          # first entry's data
        assert d[self.model + 4:self.model + 8] == b"CMDL"
        shape = _rel(d, _rel(d, self.model + 0xc8))
        assert d[shape + 4:shape + 8] == b"SOBJ"
        self.obb = _rel(d, shape + 0x1c)
        sub = _rel(d, _rel(d, shape + 0x30))
        face = _rel(d, _rel(d, sub + 0x10))
        self.fdesc = _rel(d, _rel(d, face + 4))             # index stream: +0 format, +8 size, +0xc ptr
        self.vb = _rel(d, _rel(d, shape + 0x3c))            # +0x14 size, +0x18 ptr, +0x24 stride
        assert _u32(d, self.vb) == 0x40000002 and _u32(d, self.vb + 0x24) == 24
        self.txob = _rel(d, dicts[1] + 0x1c + 12)
        assert d[self.txob + 4:self.txob + 8] == b"TXOB" and _u32(d, self.txob + 0x34) == 13   # ETC1A4
        self.img = _rel(d, self.txob + 0x38)                # +0 h, +4 w, +8 size, +0xc ptr
        self.shape = shape                                  # one contiguous block up to the texture object
        self.shape_end = self.txob
        assert shape < self.obb < self.fdesc < self.vb < self.shape_end and _u32(d, self.model + 0xc4) == 1
        self.mesh = _rel(d, _rel(d, self.model + 0xb8))     # the mesh object, up to the material
        assert d[self.mesh + 4:self.mesh + 8] == b"SOBJ" and _u32(d, self.model + 0xb4) == 1
        mats = _rel(d, self.model + 0xc0)
        self.mesh_end = _rel(d, mats + 0x1c + 12)           # the first material
        assert d[self.mesh_end + 4:self.mesh_end + 8] == b"MTOB" and self.mesh_end - self.mesh == 0x84
        name_ptr = _rel(d, self.model + 0xc)
        self.name = d[name_ptr:d.index(b"\0", name_ptr)].decode()

    def stripped(self):
        """The template without its art (IMAG emptied): what the add-on ships."""
        out = bytearray(self.d[:self.imag]) + b"IMAG" + struct.pack("<I", 8)
        struct.pack_into("<I", out, 0xc, len(out))
        for o in (self.fdesc + 0xc, self.vb + 0x18, self.img + 0xc): struct.pack_into("<I", out, o, 0)
        return bytes(out)

def _rename(d, old, new, data_off):
    """Rename the model and its texture (one shared string, one-entry patricia dictionaries)."""
    raw = old.encode() + b"\0"
    assert len(new) <= len(old) and d.count(raw) == 1, (old, new)
    o = d.index(raw)
    d[o:o + len(raw)] = new.encode().ljust(len(raw), b"\0")
    # (the bit of the name's LAST character: all 2262 one-entry dictionaries of the game's own files have it so.
    # 2026-11-28: the first character's was used; the two differ for a name that ends in a digit or '-', and the
    # game then did not find the texture by name: the piece drew black)
    ref = 8 * (len(new.encode()) - 1) + new.encode()[-1].bit_length() - 1
    for k in (0, 1):
        p = _rel(d, data_off + 12 + 8 * k)
        if _u32(d, p + 8) == 1: struct.pack_into("<I", d, p + 0x1c, ref)

MAX_TRIS = 800          # per shape, as stock: every one of 438 stock furniture models keeps each shape at 2658
MAX_VERTS = 700         # indices or fewer (2400 here) and 942 vertices or fewer

# The whole model. The old hangs (a 2904-index shape, a 957-vertex piece) were a furniture bank's own VRAM heaps
# (0x5014 / 0x157c bytes, vertices / indices) running out; buffers now spill into the shared VRAM (blob/ftrvram.c).
# A 2186-vertex, 3648-triangle piece works (outdoors, catalog, indoors); the limit leaves room for many big pieces
# in one room (the shared VRAM is ~1.4 MB free in town).
MAX_TOTAL_VERTS = 4000

def counts(vertices, triangles):
    """-> (vertices, triangles, shapes) as build() writes them (after the UV fix-up and the split)."""
    vs, ts = _uv_home(vertices, triangles)
    parts = _chunks(vs, ts)
    return sum(len(v) for v, _ in parts), len(ts) // 3, len(parts)

def _uv_home(vertices, triangles):
    """Move each triangle's UVs by whole tiles so its centre lies in 0..1 (the template samples with mirrored
    repeat, so UVs Blender wraps would show mirrored). New vertices where a shared one has to move."""
    import math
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
                    seen[key] = len(vs); vs.append((p, (uv[0] - du, uv[1] - dv), n))
                i = seen[key]
            out.append(i)
    return vs, out

def _chunks(vertices, triangles):
    """Split the triangles into shapes of at most MAX_TRIS triangles and MAX_VERTS vertices, each with its own
    (re-indexed) vertices."""
    out = []
    remap, vs, tris = {}, [], []
    for t0 in range(0, len(triangles), 3):
        tri = triangles[t0:t0 + 3]
        new = len({i for i in tri if i not in remap})
        if tris and (len(tris) // 3 >= MAX_TRIS or len(vs) + new > MAX_VERTS):
            out.append((vs, tris)); remap, vs, tris = {}, [], []
        for i in tri:
            if i not in remap:
                remap[i] = len(vs); vs.append(vertices[i])
            tris.append(remap[i])
    out.append((vs, tris))
    return out

def _buffers(vertices, triangles):
    vbuf = bytearray()
    lo = [1e9] * 3; hi = [-1e9] * 3
    for (p, uv, n) in vertices:
        ln = (n[0] * n[0] + n[1] * n[1] + n[2] * n[2]) ** 0.5 or 1.0
        nb = [max(-127, min(127, round(c / ln * 127))) for c in n]
        vbuf += struct.pack("<3f2f3bx", p[0], p[1], p[2], uv[0], uv[1], *nb)
        for k in range(3): lo[k] = min(lo[k], p[k]); hi[k] = max(hi[k], p[k])
    if len(vertices) <= 256:
        ibuf, ifmt = bytes(triangles), 0x1401               # GL_UNSIGNED_BYTE
    else:
        ibuf, ifmt = struct.pack(f"<{len(triangles)}H", *triangles), 0x1403   # GL_UNSIGNED_SHORT
    return vbuf, ibuf, ifmt, lo, hi

def build(template_bytes, vertices, triangles, tex_w, tex_h, tex_rows, name=None):
    """vertices: [((x, y, z), (u, v), (nx, ny, nz))] in game units; triangles: flat list of vertex indices;
    tex_rows: tex_h rows of tex_w (r, g, b, a) tuples, bottom row first. -> .bcres bytes.
    More than MAX_TRIS triangles or MAX_VERTS vertices become several shapes: the template's shape and mesh objects are copied (both
    are contiguous blocks; the few pointers that leave a block are re-aimed) and the model gets new mesh and
    shape lists."""
    t = Template(template_bytes)
    d = t.d
    assert tex_w in (8, 16, 32, 64, 128, 256) and tex_h in (8, 16, 32, 64, 128, 256)
    assert len(vertices) and len(triangles) % 3 == 0 and triangles
    vertices, triangles = _uv_home(vertices, triangles)
    parts = _chunks(vertices, triangles)
    data = struct.unpack_from("<H", d, 6)[0]
    out = bytearray(d[:t.imag])                              # DATA; copies are appended to it
    def u32(o): return struct.unpack_from("<I", out, o)[0]
    def aim(o, target): struct.pack_into("<i", out, o, target - o)      # self-relative, may be negative
    def clone(lo, hi, leaving):
        """Copy [lo, hi) to the end of DATA; re-aim the self-relative pointers at the given offsets."""
        at = len(out)
        out.extend(d[lo:hi])
        for f in leaving:
            aim(at + f, lo + f + struct.unpack_from("<i", d, lo + f)[0])
        return at
    shapes, meshes = [t.shape], [t.mesh]
    for k in range(1, len(parts)):
        sh = clone(t.shape, t.shape_end, [0xc])              # its name
        me = clone(t.mesh, t.mesh_end, [0xc, 0x20, 0x70])    # name, owner model, node name
        struct.pack_into("<I", out, me + 0x18, k)            # shape index
        shapes.append(sh); meshes.append(me)
    if len(parts) > 1:                                       # the model's mesh and shape lists
        for count_off, objs in ((0xb4, meshes), (0xc4, shapes)):
            lst = len(out)
            for o in objs:
                out.extend(b"\0\0\0\0"); aim(len(out) - 4, o)
            struct.pack_into("<I", out, t.model + count_off, len(objs))
            aim(t.model + count_off + 4, lst)
    tu = out.find(struct.pack("<I", 0x809f0081))           # texture unit 0 registers 0x81..: 0x83 holds the wrap
    if tu > 0:                                              # modes, mirrored repeat (3) in the template -> repeat (2)
        w = struct.unpack_from("<I", out, tu + 8)[0]
        struct.pack_into("<I", out, tu + 8, (w & ~0x7700) | 0x2200)
    imag_at = len(out)
    struct.pack_into("<I", out, data + 4, imag_at - data)   # DATA size
    imag = bytearray(b"IMAG\0\0\0\0")
    def place(buf):
        nonlocal imag
        while (imag_at + len(imag)) % 0x80: imag += b"\0"
        at = imag_at + len(imag); imag += buf
        return at
    for (vs, tris), sh in zip(parts, shapes):
        vbuf, ibuf, ifmt, lo, hi = _buffers(vs, tris)
        fdesc, vb, obb = sh + (t.fdesc - t.shape), sh + (t.vb - t.shape), sh + (t.obb - t.shape)
        ia, va = place(ibuf), place(vbuf)
        struct.pack_into("<I", out, fdesc, ifmt)
        struct.pack_into("<I", out, fdesc + 8, len(ibuf))
        aim(fdesc + 0xc, ia)
        struct.pack_into("<I", out, vb + 0x14, len(vbuf))
        aim(vb + 0x18, va)
        c = [(lo[k] + hi[k]) / 2 for k in range(3)]; sz = [hi[k] - lo[k] for k in range(3)]
        struct.pack_into("<3f9f3f", out, obb + 4, *c, 1, 0, 0, 0, 1, 0, 0, 0, 1, *sz)
    tbuf = etc1.encode(list(reversed(tex_rows)), tex_w, tex_h, True)
    ta = place(tbuf)
    struct.pack_into("<II", out, t.txob + 0x18, tex_h, tex_w)
    struct.pack_into("<III", out, t.img, tex_h, tex_w, len(tbuf))
    aim(t.img + 0xc, ta)
    while (imag_at + len(imag)) % 0x80: imag += b"\0"
    struct.pack_into("<I", imag, 4, len(imag))
    if name: _rename(out, t.name, name, data)
    out += imag
    struct.pack_into("<I", out, 0xc, len(out))
    return bytes(out)
