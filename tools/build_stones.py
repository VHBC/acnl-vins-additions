"""Build the waterfall stepping stones: romfs Item/Model/Custom/stone_d/ and stone_a/ (item.json + model.bcres).

Hidden custom furniture pieces (never in anyone's pockets) that blob/stones.c stands in the river in front of the waterfall:
the town's own field rocks (the ones a shovel hits), fg_stoneD (flattest top, ~22x22 units) and fg_stoneA, from
Fg/Bcres/Season00.bcres with their t_wild texture. Research: work/findings/stepping_stones_model.md.

Local coordinates: the rock's middle at x = z = 0, its top at y = TOP above the actor's y, which the blob sets to the water
surface (96): the rock is stretched to HEIGHT so it also reaches the river bed (72..80) and no floating bottom shows
through the water. The texture's alpha is the furniture shader's shine mask (t_wild's is 119..170 = shiny): SHINE.
Template 0x2FB3 (floor light): ItemIndoor byte 4 bit 2 = walk-over (no collision box, no shadow).
usage: python tools/build_stones.py
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bcres_writer, cgfx, cgfx_mesh, etc1
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f"{ROOT}/work/romfs/Fg/Bcres/Season00.bcres"
TEMPLATE = f"C:/Projects/acnl-blender/addons/vins_furniture/template.bin"
OUT = f"{ROOT}/mod/romfs/Item/Model/Custom"
PIECES = [("stone_d", "fg_stoneD", 1497), ("stone_a", "fg_stoneA", 1496)]   # item ID = 0x372A + slot
TOP = 8.0                      # the top this far above the water surface
HEIGHT = 34.0                  # top to bottom (the bed is 16..24 below the surface)
SHINE = 24                     # 0..255

u32, rel = cgfx.u32, cgfx.rel

def model_meshes(d, name):
    """cgfx_mesh.meshes for the model called name (that reads only the first model of a file)"""
    cmdl = dict(cgfx.sections(d)[0])[name]
    mats = cgfx.dict_entries(d, rel(d, cmdl + 0xc0))
    ml, sl = rel(d, cmdl + 0xb8), rel(d, cmdl + 0xc8)
    out = []
    for i in range(u32(d, cmdl + 0xb4)):
        o = rel(d, ml + 4 * i)
        shape, mat = u32(d, o + 0x18), u32(d, o + 0x1c)
        s = rel(d, sl + 4 * shape)
        off = struct.unpack_from("<3f", d, s + 0x20)
        vb = rel(d, rel(d, s + 0x3c))
        size, raw, stride = u32(d, vb + 0x14), rel(d, vb + 0x18), u32(d, vb + 0x24)
        at = cgfx_mesh._attribs(d, vb)
        if 0 not in at or 4 not in at: continue
        P, N, T = at[0], at.get(1), at[4]
        verts = []
        for k in range(size // stride):
            b = raw + k * stride
            p = cgfx_mesh._read(d, b + P[3], P[0], 3, P[2])
            verts.append(((p[0] + off[0], p[1] + off[1], p[2] + off[2]), tuple(cgfx_mesh._read(d, b + T[3], T[0], 2, T[2])),
                          tuple(cgfx_mesh._read(d, b + N[3], N[0], 3, N[2])) if N else (0.0, 1.0, 0.0)))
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
        out.append(dict(material=mats[mat][0], texture=cgfx_mesh._texture_of(d, mats[mat][1])[0], vertices=verts, triangles=tris))
    return out

def texture_rows(d, name):
    """-> (w, h, rows bottom row first) of the file's texture called name, alpha set to SHINE"""
    for n, o, w, h, mips, fmt, dat, size in cgfx.textures(d):
        if n == name:
            assert fmt in (12, 13), (name, fmt)
            level0 = w * h if fmt == 13 else w * h // 2              # ETC1A4 8 bits a pixel, ETC1 4 (first mip only)
            top_first = etc1.decode(d[dat:dat + level0], w, h, fmt == 13)
            return w, h, [[(r, g, b, SHINE) for (r, g, b, *_) in row] for row in reversed(top_first)]
    raise KeyError(name)

def build(folder, model, slot):
    d = open(SRC, "rb").read()
    ms = model_meshes(d, model)
    assert len(ms) == 1, (model, [m["material"] for m in ms])
    m = ms[0]
    V, T = m["vertices"], m["triangles"]
    xs = [p[0] for p, _, _ in V]; ys = [p[1] for p, _, _ in V]; zs = [p[2] for p, _, _ in V]
    cx, cz, y0, y1 = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2, min(ys), max(ys)
    k = HEIGHT / (y1 - y0)
    vs = []
    for (x, y, z), (u, v), (nx, ny, nz) in V:
        ny2 = ny / k; l = (nx * nx + ny2 * ny2 + nz * nz) ** 0.5 or 1.0
        vs.append(((x - cx, TOP - (y1 - y) * k, z - cz), (abs(u), v), (nx / l, ny2 / l, nz / l)))   # (mirrored repeat: |u|)
    w, h, rows = texture_rows(d, m["texture"])
    data = bcres_writer.build(open(TEMPLATE, "rb").read(), vs, T, w, h, rows, name=folder)
    os.makedirs(f"{OUT}/{folder}", exist_ok=True)
    open(f"{OUT}/{folder}/model.bcres", "wb").write(data)
    item = dict(id=slot, name="stepping stone", price=0, template="0x2fb3", shop=False, gifts=False, chance=0)
    json.dump(item, open(f"{OUT}/{folder}/item.json", "w", newline="\n"), indent=1)
    print(f"{folder}: {model} {len(V)} verts {len(T) // 3} tris, {w}x{h} {m['texture']}, "
          f"size {max(xs) - min(xs):.0f} x {HEIGHT:.0f} x {max(zs) - min(zs):.0f}, item {0x372A + slot:#x}")

if __name__ == "__main__":
    for folder, model, slot in PIECES:
        build(folder, model, slot)
