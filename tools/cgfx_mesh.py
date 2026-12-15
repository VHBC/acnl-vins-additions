"""Read a stock CTR .bcres model's geometry: for each mesh, its material, texture, vertices and triangles.

meshes(data) -> [{"material", "texture", "vertices": [((x, y, z), (u, v), (nx, ny, nz))], "triangles": [i, ...]}]
"""
import struct, sys
import cgfx
u32, rel = cgfx.u32, cgfx.rel

def _attribs(d, vb):
    out = {}
    for a in range(u32(d, vb + 0x28)):
        o = rel(d, rel(d, vb + 0x2c) + 4 * a)
        out[u32(d, o + 4)] = (u32(d, o + 0x24), u32(d, o + 0x28), struct.unpack_from("<f", d, o + 0x2c)[0], u32(d, o + 0x30))
    return out

def _read(d, at, fmt, count, scale):
    code = {0x1400: "b", 0x1401: "B", 0x1402: "h", 0x1403: "H", 0x1406: "f"}[fmt]
    return [v * scale for v in struct.unpack_from(f"<{count}{code}", d, at)]

def _texture_of(d, mat):
    """-> the texture a material's first mapper names (its reference object: +0x18 the name)"""
    ref = d.find(b"TXOB", mat + 8) - 4
    return cgfx.cstr(d, rel(d, ref + 0x18)), ref

def _wrap(d, mat):
    """-> (wrap s, wrap t) of the first mapper, from its PICA commands: 0 clamp, 1 border, 2 repeat, 3 mirrored repeat"""
    ref = rel(d, mat + 0x2e0)
    for o in range(ref - 0x60, ref + 0x60, 4):
        if u32(d, o + 4) & 0xffff == 0x83:
            v = u32(d, o)
            return (v >> 12) & 7, (v >> 8) & 7
    return None

def meshes(d):
    secs = cgfx.sections(d)
    _, m = secs[0][0]
    mats = cgfx.dict_entries(d, rel(d, m + 0xc0))
    out = []
    ml, sl = rel(d, m + 0xb8), rel(d, m + 0xc8)
    for i in range(u32(d, m + 0xb4)):
        o = rel(d, ml + 4 * i)
        shape, mat = u32(d, o + 0x18), u32(d, o + 0x1c)
        s = rel(d, sl + 4 * shape)
        off = struct.unpack_from("<3f", d, s + 0x20)
        vb = rel(d, rel(d, s + 0x3c))
        size, raw, stride = u32(d, vb + 0x14), rel(d, vb + 0x18), u32(d, vb + 0x24)
        at = _attribs(d, vb)
        if 0 not in at or 4 not in at: continue              # (shadow and light meshes)
        P, N, T = at[0], at.get(1), at[4]
        verts = []
        for k in range(size // stride):
            b = raw + k * stride
            p = _read(d, b + P[3], P[0], 3, P[2])
            verts.append(((p[0] + off[0], p[1] + off[1], p[2] + off[2]),
                          tuple(_read(d, b + T[3], T[0], 2, T[2])), tuple(_read(d, b + N[3], N[0], 3, N[2])) if N else (0.0, 1.0, 0.0)))
        tris = []
        subs = rel(d, s + 0x30)
        for q in range(u32(d, s + 0x2c)):
            sub = rel(d, subs + 4 * q)
            faces = rel(d, sub + 0x10)
            for f in range(u32(d, sub + 0xc)):
                face = rel(d, faces + 4 * f)
                streams = rel(d, face + 4)
                for g in range(u32(d, face)):
                    fd = rel(d, streams + 4 * g)
                    fmt, n, ptr = u32(d, fd), u32(d, fd + 8), rel(d, fd + 0xc)
                    tris += list(d[ptr:ptr + n]) if fmt == 0x1401 else list(struct.unpack_from(f"<{n // 2}H", d, ptr))
        out.append(dict(material=mats[mat][0], texture=_texture_of(d, mats[mat][1])[0], wrap=_wrap(d, mats[mat][1]), vertices=verts, triangles=tris))
    return out
