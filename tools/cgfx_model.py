"""Read CTR .bcres (CGFX) skeletal models: skeleton, skinned meshes and textures. Pure Python (the Blender
add-on bundles it).

Skeleton (CMDL +0xe0 when flags & 0x80): bones dict at +0x1c; a bone: +0 name, +4 flags, +8 joint id,
+0xc parent id, +0x20 scale, +0x2c rotation (euler XYZ, radians), +0x38 translation.
Shapes (CMDL +0xc4/+0xc8): position offset +0x20, submesh list +0x30 (submesh: bone palette count/ptr at +0/+4,
skinning +8: 0 none (vertices in the palette bone's space, or the model's when there is no palette), 1 rigid
(one bone per vertex, bone space), 2 smooth (model space, weighted)), vertex buffers +0x38/+0x3c.
Meshes (CMDL +0xb4/+0xb8): +0x18 shape index, +0x1c material index.
Interleaved vertex attribute: +4 usage (0 pos, 1 normal, 3 color, 4 uv0, 7 bone index, 8 bone weight), +0x24 GL
format, +0x28 elements, +0x2c scale, +0x30 offset. Fixed attributes (type != 0x40000001) are skipped.
Textures: PICA formats, 8x8 tiles in Z order (ETC: 4x4 blocks, see etc1.py); rows top row first.
"""
import math, struct
try:
    from . import etc1
except ImportError:
    import etc1

GLFMT = {0x1400: ("b", 1), 0x1401: ("B", 1), 0x1402: ("h", 2), 0x1403: ("H", 2), 0x1406: ("f", 4)}

class R:
    def __init__(self, d): self.d = d
    def u32(self, o): return struct.unpack_from("<I", self.d, o)[0]
    def s32(self, o): return struct.unpack_from("<i", self.d, o)[0]
    def f32(self, o): return struct.unpack_from("<f", self.d, o)[0]
    def rel(self, o): return o + self.s32(o) if self.u32(o) else 0
    def cstr(self, o): return self.d[o:self.d.index(b"\0", o)].decode("latin1") if o else ""
    def dict(self, o):
        assert self.d[o:o + 4] == b"DICT", self.d[o:o + 4]
        return [(self.cstr(self.rel(o + 0x1c + 0x10 * i + 8)), self.rel(o + 0x1c + 0x10 * i + 12))
                for i in range(self.u32(o + 8))]
    def sections(self):
        data = struct.unpack_from("<H", self.d, 6)[0]
        out = []
        for k in range(16):
            cnt, p = self.u32(data + 8 + 8 * k), self.rel(data + 12 + 8 * k)
            out.append(self.dict(p) if cnt and p else [])
        return out

# ---- maths (3x4 row-major matrices as lists of 12) --------------------------------------------------------
def mat_srt(s, r, t):
    """scale, euler XYZ radians (applied X then Y then Z), translation -> 3x4."""
    cx, sx, cy, sy, cz, sz = math.cos(r[0]), math.sin(r[0]), math.cos(r[1]), math.sin(r[1]), math.cos(r[2]), math.sin(r[2])
    m = [[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz],
         [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz],
         [-sy, sx * cy, cx * cy]]
    return [m[0][0] * s[0], m[0][1] * s[1], m[0][2] * s[2], t[0],
            m[1][0] * s[0], m[1][1] * s[1], m[1][2] * s[2], t[1],
            m[2][0] * s[0], m[2][1] * s[1], m[2][2] * s[2], t[2]]

def mat_mul(a, b):
    o = []
    for i in range(3):
        for j in range(4):
            v = a[i * 4] * b[j] + a[i * 4 + 1] * b[4 + j] + a[i * 4 + 2] * b[8 + j]
            if j == 3: v += a[i * 4 + 3]
            o.append(v)
    return o

def mat_apply(m, p, w=1.0):
    return tuple(m[i * 4] * p[0] + m[i * 4 + 1] * p[1] + m[i * 4 + 2] * p[2] + m[i * 4 + 3] * w for i in range(3))

# ---- skeleton ------------------------------------------------------------------------------------------------
class Bone:
    def __init__(self, name, jid, parent, s, r, t):
        self.name, self.id, self.parent, self.s, self.r, self.t = name, jid, parent, s, r, t
        self.local = mat_srt(s, r, t); self.world = None

def skeleton(rd, cmdl):
    if not rd.u32(cmdl) & 0x80:
        return None
    sk = rd.rel(cmdl + 0xe0)
    bones = {}
    for name, b in rd.dict(rd.rel(sk + 0x1c)):
        bones[rd.u32(b + 8)] = Bone(name, rd.u32(b + 8), rd.s32(b + 0xc),
                                    struct.unpack_from("<3f", rd.d, b + 0x20), struct.unpack_from("<3f", rd.d, b + 0x2c),
                                    struct.unpack_from("<3f", rd.d, b + 0x38))
    for i in sorted(bones):
        b = bones[i]
        b.world = b.local if b.parent < 0 else mat_mul(bones[b.parent].world, b.local)
    return [bones[i] for i in sorted(bones)]

# ---- meshes --------------------------------------------------------------------------------------------------
class Part:
    """One mesh: positions in model space (rest pose), normals, uvs, per-vertex [(bone id, weight)], triangles;
    col: the vertex colours (RGBA 0-1) when the mesh has them (buildings: their painted shading), else empty."""
    def __init__(self):
        self.pos, self.nrm, self.uv, self.weights, self.tris, self.material = [], [], [], [], [], ""
        self.col = []

def meshes(rd, cmdl, bones, attach_bone=None):
    """attach_bone: bone id whose space unskinned models without a palette live in (a player's head: "head")."""
    out = []
    mats = [n for n, _ in rd.dict(rd.rel(cmdl + 0xc0))] if rd.u32(cmdl + 0xbc) else []
    shapes = [rd.rel(rd.rel(cmdl + 0xc8) + 4 * k) for k in range(rd.u32(cmdl + 0xc4))]
    for k in range(rd.u32(cmdl + 0xb4)):
        me = rd.rel(rd.rel(cmdl + 0xb8) + 4 * k)
        sh = shapes[rd.u32(me + 0x18)]
        mi = rd.u32(me + 0x1c)
        off = struct.unpack_from("<3f", rd.d, sh + 0x20)
        vb = rd.rel(rd.rel(sh + 0x3c))
        if rd.u32(vb) != 0x40000002:
            continue
        stride, n, raw = rd.u32(vb + 0x24), rd.u32(vb + 0x14) // max(1, rd.u32(vb + 0x24)), rd.rel(vb + 0x18)
        cols = {}
        for a in range(rd.u32(vb + 0x28)):
            at = rd.rel(rd.rel(vb + 0x2c) + 4 * a)
            if rd.u32(at) != 0x40000001: continue
            usage, fmt, el, sc, ao = rd.u32(at + 4), rd.u32(at + 0x24), rd.u32(at + 0x28), rd.f32(at + 0x2c), rd.u32(at + 0x30)
            c, _ = GLFMT[fmt]
            cols[usage] = [tuple(x * sc for x in struct.unpack_from(f"<{el}{c}", rd.d, raw + i * stride + ao)) for i in range(n)]
        for s_ in range(rd.u32(sh + 0x2c)):
            sub = rd.rel(rd.rel(sh + 0x30) + 4 * s_)
            pal = [rd.u32(rd.rel(sub + 4) + 4 * i) for i in range(rd.u32(sub))]
            skin = rd.u32(sub + 8)
            p = Part(); p.material = mats[mi] if mi < len(mats) else ""
            used = {}
            for fc in range(rd.u32(sub + 0xc)):
                face = rd.rel(rd.rel(sub + 0x10) + 4 * fc)
                for q in range(rd.u32(face)):
                    fd = rd.rel(rd.rel(face + 4) + 4 * q)
                    fmt, size, iraw = rd.u32(fd), rd.u32(fd + 8), rd.rel(fd + 0xc)
                    c, sz = GLFMT[fmt]
                    idx = list(struct.unpack_from(f"<{size // sz}{c}", rd.d, iraw))
                    for i in idx:
                        if i not in used:
                            used[i] = len(p.pos)
                            pos = tuple(cols[0][i][j] + off[j] for j in range(3))
                            nrm = cols.get(1, [(0, 1, 0)] * n)[i]
                            if skin == 2:                              # smooth: model space
                                bi, bw = cols.get(7, [()] * n)[i], cols.get(8, [()] * n)[i]
                                w = [(pal[int(b)], wt) for b, wt in zip(bi, bw) if wt > 0]
                            else:                                      # rigid / none: bone space
                                b = pal[int(cols[7][i][0])] if (skin == 1 and 7 in cols) else (pal[0] if pal else attach_bone)
                                if b is not None and bones:
                                    m = bones[b].world
                                    pos = mat_apply(m, pos); nrm = mat_apply(m, nrm, 0.0)
                                w = [(b, 1.0)] if b is not None else []
                            p.pos.append(pos); p.nrm.append(nrm)
                            p.uv.append(cols[4][i][:2] if 4 in cols else (0.0, 0.0))
                            if 3 in cols: p.col.append((tuple(cols[3][i]) + (1.0, 1.0, 1.0, 1.0))[:4])
                            p.weights.append(w)
                        p.tris.append(used[i])
            out.append(p)
    return out

# ---- textures ------------------------------------------------------------------------------------------------
BPP = {0: 32, 1: 24, 2: 16, 3: 16, 4: 16, 5: 16, 6: 16, 7: 8, 8: 8, 9: 8, 10: 4, 11: 4, 12: 4, 13: 8}

def _morton(x, y):
    m = 0
    for i in range(3):
        m |= ((x >> i) & 1) << (2 * i) | ((y >> i) & 1) << (2 * i + 1)
    return m

def decode_texture(data, w, h, fmt):
    """-> rows (top row first) of RGBA tuples."""
    if fmt in (12, 13):
        return etc1.decode(data, w, h, fmt == 13)
    img = [[(0, 0, 0, 255)] * w for _ in range(h)]
    bpp = BPP[fmt]
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            tile = ((ty // 8) * (w // 8) + tx // 8) * 64
            for y in range(8):
                for x in range(8):
                    i = tile + _morton(x, y)
                    o = i * bpp // 8
                    if fmt == 0: a, b, g, r = data[o:o + 4]; px = (r, g, b, a)
                    elif fmt == 1: b, g, r = data[o:o + 3]; px = (r, g, b, 255)
                    elif fmt in (2, 3, 4, 5, 6):
                        v = data[o] | data[o + 1] << 8
                        if fmt == 2: px = (((v >> 11) & 31) * 255 // 31, ((v >> 6) & 31) * 255 // 31, ((v >> 1) & 31) * 255 // 31, 255 if v & 1 else 0)
                        elif fmt == 3: px = (((v >> 11) & 31) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31, 255)
                        elif fmt == 4: px = (((v >> 12) & 15) * 17, ((v >> 8) & 15) * 17, ((v >> 4) & 15) * 17, (v & 15) * 17)
                        elif fmt == 5: px = (data[o + 1],) * 3 + (data[o],)
                        else: px = (data[o + 1], data[o], 0, 255)
                    elif fmt == 7: px = (data[o],) * 3 + (255,)
                    elif fmt == 8: px = (255, 255, 255, data[o])
                    elif fmt == 9: v = data[o]; px = ((v >> 4) * 17,) * 3 + ((v & 15) * 17,)
                    elif fmt == 10: v = (data[i // 2] >> (4 * (i & 1))) & 15; px = (v * 17,) * 3 + (255,)
                    elif fmt == 11: v = (data[i // 2] >> (4 * (i & 1))) & 15; px = (255, 255, 255, v * 17)
                    img[ty + y][tx + x] = px
    return img

def textures(rd):
    out = {}
    for name, o in rd.sections()[1]:
        if rd.d[o + 4:o + 8] != b"TXOB" or rd.u32(o) != 0x20000011: continue
        h, w, fmt = rd.u32(o + 0x18), rd.u32(o + 0x1c), rd.u32(o + 0x34)
        img = rd.rel(o + 0x38); size, dat = rd.u32(img + 8), rd.rel(img + 0xc)
        try:
            out[name] = (w, h, decode_texture(rd.d[dat:dat + size], w, h, fmt))
        except Exception:
            pass
    return out

def load(path, attach_bone_name=None, bones=None):
    d = open(path, "rb").read()
    rd = R(d)
    secs = rd.sections()
    cmdl = secs[0][0][1] if secs[0] else None
    sk = skeleton(rd, cmdl) if cmdl else None
    b = sk or bones
    attach = None
    if attach_bone_name and b:
        attach = next((x.id for x in b if x.name == attach_bone_name), None)
    parts = meshes(rd, cmdl, b, attach) if cmdl else []
    return dict(name=secs[0][0][0] if secs[0] else "", skeleton=sk, parts=parts, textures=textures(rd))
