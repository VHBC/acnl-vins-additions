"""Build the stage behind Leif's planter preview: romfs Item/Model/Custom/pot_stage/ (item.json + model.bcres).

One custom furniture piece, stood outside the shop's walls by blob/potting.c and never in anyone's pockets: Re-Tail's long teal
plank table (Bg/Indoor/Models/idr_recycle.bcres, the parts of its "obj" mesh in TABLE), a floor and a back wall in the same room's
textures. bcres_writer makes one mesh with one texture, so those are baked into one 128 x 128 atlas: the planks' strip of "obj" on
the top half, the floor and the wall under it. Local coordinates: the table's centre at the origin, its top at y = TABLE_TOP.
"""
import json, math, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import bcres_writer, cgfx, cgfx_mesh, etc1
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SRC = f"{ROOT}/work/rx/romfs/Bg/Indoor/Models/idr_recycle.bcres"
TEMPLATE = f"C:/Projects/acnl-blender/addons/vins_furniture/template.bin"
OUT = f"{ROOT}/mod/romfs/Item/Model/Custom/pot_stage"
SLOT = 1499                              # the slot before the potted flowers (tools/build_potted.py FIRST_SLOT)
TABLE = ((30, -2, 95), (290, 10, 161))   # the row of four tables in the room
CENTRE = (160.0, 128.0)
TABLE_TOP = 8.0
U_RANGE, V_RANGE = (-0.28, 0.28), (0.41, 0.58)   # where the planks sit in "obj"
FLOOR = ((-340.0, 340.0), (-90.0, 300.0))
WALL_Z, WALL_TOP = -90.0, 320.0
GRID = 80.0                              # one atlas cell of floor or wall per this many units

def sample(tex, u, v):
    w, h, rows = tex
    return rows[min(h - 1, int((1.0 - (v % 1.0)) * h))][min(w - 1, int((u % 1.0) * w))]

def atlas(obj, floor, wall):
    """-> rows, bottom row first: top half planks, bottom left floor, bottom right wall"""
    S = 128
    rows = [[(0, 0, 0, 255)] * S for _ in range(S)]
    for y in range(S // 2, S):
        for x in range(S):
            u = U_RANGE[0] + (U_RANGE[1] - U_RANGE[0]) * (x + 0.5) / S
            v = V_RANGE[0] + (V_RANGE[1] - V_RANGE[0]) * (y - S / 2 + 0.5) / (S / 2)
            rows[y][x] = sample(obj, abs(u), v)                  # (the room's texture wraps mirrored)
    for y in range(S // 2):
        for x in range(S // 2):
            rows[y][x] = sample(floor, (x + 0.5) / (S / 2), (y + 0.5) / (S / 2))
            rows[y][x + S // 2] = sample(wall, (x + 0.5) / (S / 2), (y + 0.5) / (S / 2))
    return rows

def quad(vs, tris, a, b, c, d, n, cell):
    """a b c d counter-clockwise from outside; cell = (u0, v0, u1, v1) of the atlas"""
    i = len(vs)
    u0, v0, u1, v1 = cell
    vs += [(a, (u0, v0), n), (b, (u1, v0), n), (c, (u1, v1), n), (d, (u0, v1), n)]
    tris += [i, i + 1, i + 2, i, i + 2, i + 3]

def mesh():
    d = open(SRC, "rb").read()
    ms = cgfx_mesh.meshes(d)
    obj = next(m for m in ms if m["texture"] == "obj")
    tx = {n: (w, h, etc1.decode(d[dat:dat + size], w, h, fmt == 13)) for n, o, w, h, mip, fmt, dat, size in cgfx.textures(d)}
    rows = atlas(tx["obj"], tx["etc_carpet"], tx["etc_wall"])
    V, T = obj["vertices"], obj["triangles"]
    vs, tris = [], []
    lo, hi = TABLE
    def pad(c, a, b): return (c - a) / (b - a)
    remap = {}
    for t in range(0, len(T), 3):
        tri = T[t:t + 3]
        if not all(all(lo[k] <= V[i][0][k] <= hi[k] for k in range(3)) for i in tri): continue
        if any(not (V[i][1][1] >= V_RANGE[0] - 0.02 and V[i][1][1] <= V_RANGE[1] + 0.02) for i in tri): continue
        for i in tri:
            if i not in remap:
                p, uv, n = V[i]
                u = (uv[0] - U_RANGE[0]) / (U_RANGE[1] - U_RANGE[0])
                v = 0.5 + 0.5 * pad(uv[1], *V_RANGE)
                remap[i] = len(vs)
                vs.append(((p[0] - CENTRE[0], p[1], p[2] - CENTRE[1]), (min(0.995, max(0.005, u)), min(0.995, max(0.505, v))), n))
            tris.append(remap[i])
    m = 1.5 / 128                        # a little inside each cell: quads side by side don't show the neighbour's edge
    floor_cell, wall_cell = (m, m, 0.5 - m, 0.5 - m), (0.5 + m, m, 1.0 - m, 0.5 - m)
    x0, x1 = FLOOR[0]; z0, z1 = FLOOR[1]
    x = x0
    while x < x1:
        z = z0
        while z < z1:
            quad(vs, tris, (x, 0.0, z + GRID), (x + GRID, 0.0, z + GRID), (x + GRID, 0.0, z), (x, 0.0, z), (0, 1, 0), floor_cell)
            z += GRID
        y = 0.0
        while y < WALL_TOP:
            quad(vs, tris, (x, y, WALL_Z), (x + GRID, y, WALL_Z), (x + GRID, y + GRID, WALL_Z), (x, y + GRID, WALL_Z), (0, 0, 1), wall_cell)
            y += GRID
        x += GRID
    return vs, tris, rows

def main():
    vs, tris, rows = mesh()
    template = open(TEMPLATE, "rb").read()
    print("stage:", bcres_writer.counts(vs, tris), "(vertices, triangles, shapes)")
    data = bcres_writer.build(template, vs, tris, 128, 128, rows, name="stage")
    os.makedirs(OUT, exist_ok=True)
    open(f"{OUT}/model.bcres", "wb").write(data)
    item = dict(id=SLOT, name="potting stage", price=0, type="plain", size="1x1", shop=False, gifts=False, chance=0)
    json.dump(item, open(f"{OUT}/item.json", "w"), indent=1)
    print("wrote", OUT, len(data))

if __name__ == "__main__":
    main()
