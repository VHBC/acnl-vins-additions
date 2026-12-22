"""Build the town's ball: romfs Item/Model/Custom/ball/ (item.json + model.bcres).

A hidden custom furniture piece (never in anyone's pockets) that the program rolls about the town (native/port_ball.cpp):
the game's own "ball" item, rmk_sch_ball, in its black and white design (rmk_sch_ball_base_01), a little larger and
with its middle at the origin, which it turns about. Template 0x2FB3 as the stepping stones: walk-over, no collision.
Research: work/findings/ball.md. usage: python tools/build_ball.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bcres_writer, cgfx, etc1
from build_stones import model_meshes, TEMPLATE, OUT, ROOT
RADIUS = 9.0                   # port_ball.cpp R
SLOT = 1494                    # item 0x372A + slot = 0x3D00

def rows_of(path):
    """-> (w, h, rows bottom row first) of the file's first texture, its alpha (the shine) kept"""
    d = open(path, "rb").read()
    n, o, w, h, mips, fmt, dat, size = cgfx.textures(d)[0]
    assert fmt in (12, 13), fmt
    top_first = etc1.decode(d[dat:dat + (w * h if fmt == 13 else w * h // 2)], w, h, fmt == 13)
    return w, h, [list(row) for row in reversed(top_first)]

def main():
    src = f"{ROOT}/work/ball"
    d = open(f"{src}/rmk_sch_ball.bcres", "rb").read()
    m, = model_meshes(d, "rmk_sch_ball")
    V = m["vertices"]
    mid = [(min(p[i] for p, _, _ in V) + max(p[i] for p, _, _ in V)) / 2 for i in range(3)]
    r = max(p[1] for p, _, _ in V) - mid[1]
    k = RADIUS / r
    vs = [(tuple((p[i] - mid[i]) * k for i in range(3)), uv, n) for p, uv, n in V]
    w, h, rows = rows_of(f"{src}/rmk_sch_ball_base_01.bcres")
    data = bcres_writer.build(open(TEMPLATE, "rb").read(), vs, m["triangles"], w, h, rows, name="ball")
    os.makedirs(f"{OUT}/ball", exist_ok=True)
    open(f"{OUT}/ball/model.bcres", "wb").write(data)
    item = dict(id=SLOT, name="ball", price=0, template="0x2fb3", shop=False, gifts=False, chance=0)
    json.dump(item, open(f"{OUT}/ball/item.json", "w", newline="\n"), indent=1)
    print(f"ball: {len(V)} verts {len(m['triangles']) // 3} tris, {w}x{h}, radius {r:.2f} -> {RADIUS}, item {0x372A + SLOT:#x}")

if __name__ == "__main__":
    main()
