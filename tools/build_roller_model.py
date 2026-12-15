"""The pattern roller's held model (Item/Model/Custom/pattern_roller/model.bcres), made in code.

A paint roller in the game's chunky style: a rounded green grip, a silver collar, a bent wire frame and a fat sleeve
quilted with four soft colours (it lays designs), yellow end caps. One 32x32 ETC1A4 texture with painted soft shading.

SIZE: the game's held items load into room made for its own (every stock hand-held model is 14 KB or less, the tools
11.6 KB or less): a 26.7 KB first version (555 vertices, a 64x64 texture) was invisible in the hand (the user,
2026-11-16). So the file must stay under MAX_BYTES (checked): about the watering can's count of vertices (it has 104),
fewer than 256 so the indices are bytes, and the 32x32 texture.

The hand's frame (from the stock watering can, jyoro.bcres, posed by jyoro_wait1 / jyoro_raise1 on the right hand
bone with no offset): the fist grips along +Z (the can's handle bar), +X points down while the tool is carried, +Y is
sideways. So: the grip runs along Z through the origin, the frame goes forward and down, the sleeve's axle runs along
Y in front of and below the hand.

The writer (bcres_writer) uses the watering can itself as the template: the held-tool material, the bones
(jyoro_mdl, eff) and the vertex format stay the game's.

usage: build_roller_model.py [out.bcres]   (also writes work/roller/preview_tex.png and the mesh as roller_mesh.json
for the icon and the previews)
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import bcres_writer
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
TEMPLATE = os.path.join(PROJ, "work", "roller", "jyoro.bcres")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJ, "mod", "romfs", "Item", "Model", "Custom", "pattern_roller", "model.bcres")
WORK = os.path.join(PROJ, "work", "roller")

TEX = 32
MAX_BYTES = 11648              # the biggest stock tool (pole.bcres)
# texture regions (u0, v0, u1, v1) in pixels, v from the TOP of the image
R_SLEEVE = (0, 0, 32, 16)      # the quilted sleeve: u round the roller, v along it
R_GRIP = (0, 16, 16, 24)       # green grip: u round, v along
R_METAL = (16, 16, 32, 24)     # silver collar, frame
R_CAP = (0, 24, 16, 32)        # yellow end caps
R_GRIPEND = (16, 24, 32, 32)   # darker green grip end

GREEN = (88, 186, 74)
GREEN_D = (52, 134, 50)
SILVER = (196, 204, 214)
YELLOW = (250, 206, 70)
QUILT = [(244, 104, 150), (255, 204, 64), (76, 164, 244), (96, 204, 122)]


def paint(quilt=(4, 3)):
    """quilt: the sleeve's squares round it and along it (the icon uses bigger ones: ETC1 smears small ones)"""
    img = Image.new("RGBA", (TEX, TEX), (255, 255, 255, 255))
    px = img.load()

    def region(r, f):
        u0, v0, u1, v1 = r
        for y in range(v0, v1):
            for x in range(u0, u1):
                px[x, y] = f((x - u0 + 0.5) / (u1 - u0), (y - v0 + 0.5) / (v1 - v0)) + (255,)

    def shade(c, k):
        return tuple(max(0, min(255, int(v * k))) for v in c)

    # the sleeve: a 4 x 2 quilt round it (u), 4 along it (v), soft fuzzy seams; a light band where it faces up
    def sleeve(u, v):
        cu, cv = int(u * quilt[0]), int(v * quilt[1])
        c = QUILT[(cu + cv) % 4]
        fu, fv = (u * quilt[0]) % 1, (v * quilt[1]) % 1
        seam = min(fu, 1 - fu, fv, 1 - fv)
        k = 0.86 + 0.14 * min(seam / 0.12, 1.0)
        # end rims darker (the sleeve's rounded ends)
        k *= 0.80 + 0.20 * min(min(v, 1 - v) / 0.08, 1.0)
        fuzz = ((int(u * 32) * 7 + int(v * 16) * 13) % 5) / 100.0
        return shade(c, k + fuzz)
    region(R_SLEEVE, sleeve)

    def grip(u, v):
        k = 0.92 + 0.10 * math.cos(u * 2 * math.pi)          # a soft highlight running along it
        ring = 0.9 if (v * 6) % 1 < 0.15 else 1.0            # finger rings
        return shade(GREEN, k * ring)
    region(R_GRIP, grip)

    def metal(u, v):
        k = 0.85 + 0.25 * max(0.0, math.cos(u * 2 * math.pi))
        return shade(SILVER, k)
    region(R_METAL, metal)

    def cap(u, v):
        return shade(YELLOW, 0.88 + 0.12 * math.cos(u * 2 * math.pi))
    region(R_CAP, cap)

    def gripend(u, v):
        return shade(GREEN_D, 0.95 + 0.05 * math.cos(u * 2 * math.pi))
    region(R_GRIPEND, gripend)
    return img


class Mesh:
    def __init__(self):
        self.v = []      # ((x, y, z), (u, v), (nx, ny, nz)) with uv in 0..1, v up (Blender order)
        self.t = []

    def add(self, p, uv, n):
        self.v.append((tuple(p), tuple(uv), tuple(n)))
        return len(self.v) - 1

    def tri(self, a, b, c):
        self.t += [a, b, c]


def uv_of(region, s, t):
    """region pixels (v from top) + local s, t in 0..1 (t down the region) -> uv (v up)"""
    u0, v0, u1, v1 = region
    eps = 0.5
    u = (u0 + eps + s * (u1 - u0 - 2 * eps)) / TEX
    v = (v0 + eps + t * (v1 - v0 - 2 * eps)) / TEX
    return (u, 1.0 - v)


def norm(a):
    L = math.sqrt(sum(x * x for x in a)) or 1.0
    return tuple(x / L for x in a)


def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def mul(a, k): return tuple(x * k for x in a)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def dot(a, b): return sum(x * y for x, y in zip(a, b))


def tube(m, path, radii, region, sides, cap0=None, cap1=None, cap_region=None, v_tiles=1.0):
    """a tube along path (points) with radius per point; rings oriented by a rotation-minimising frame"""
    n = len(path)
    tang = []
    for i in range(n):
        a = path[max(i - 1, 0)]; b = path[min(i + 1, n - 1)]
        tang.append(norm(sub(b, a)))
    up = (1.0, 0.0, 0.0) if abs(tang[0][0]) < 0.9 else (0.0, 1.0, 0.0)
    nrm = norm(cross(cross(tang[0], up), tang[0]))
    rings = []
    total = sum(math.dist(path[i], path[i + 1]) for i in range(n - 1)) or 1.0
    acc = 0.0
    for i in range(n):
        if i:
            acc += math.dist(path[i - 1], path[i])
            # parallel transport
            t0, t1 = tang[i - 1], tang[i]
            ax = cross(t0, t1)
            if math.sqrt(dot(ax, ax)) > 1e-6:
                ang = math.acos(max(-1.0, min(1.0, dot(t0, t1))))
                ax = norm(ax)
                c, s = math.cos(ang), math.sin(ang)
                nrm = add(add(mul(nrm, c), mul(cross(ax, nrm), s)), mul(ax, dot(ax, nrm) * (1 - c)))
        bi = cross(tang[i], nrm)
        ring = []
        for k in range(sides + 1):
            a = 2 * math.pi * k / sides
            d = add(mul(nrm, math.cos(a)), mul(bi, math.sin(a)))
            p = add(path[i], mul(d, radii[i]))
            ring.append(m.add(p, uv_of(region, k / sides, (acc / total * v_tiles) % 1.0001), d))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(sides):
            a, b, c, d = rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]
            m.tri(a, b, c); m.tri(a, c, d)
    for end, sign in ((0, -1), (n - 1, 1)):
        kind = cap0 if end == 0 else cap1
        if not kind:
            continue
        reg = cap_region or region
        t = mul(tang[end], sign)
        c = add(path[end], mul(t, radii[end] * (0.55 if kind == "dome" else 0.0)))
        ci = m.add(c, uv_of(reg, 0.5, 0.5), t)
        ring = rings[end]
        # a cap ring with its own normals (flat cap) or a dome
        cap_ring = []
        for k in range(sides + 1):
            p = m.v[ring[k]][0]
            nn = t if kind == "flat" else norm(add(sub(p, path[end]), mul(t, radii[end] * 0.6)))
            a = 2 * math.pi * k / sides
            cap_ring.append(m.add(p, uv_of(reg, 0.5 + 0.45 * math.cos(a), 0.5 + 0.45 * math.sin(a)), nn))
        for k in range(sides):  # counter-clockwise seen from outside (the sides' winding)
            if sign > 0:
                m.tri(cap_ring[k], cap_ring[k + 1], ci)
            else:
                m.tri(cap_ring[k + 1], cap_ring[k], ci)


def catmull(pts, steps):
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t +
                                    (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t * t * t) for k in range(3)))
    out.append(pts[-1])
    return out


# ---- the shape (game units; X down, Y sideways, Z forward; the fist at the origin) -------------------------------
GRIP = (-3.6, 3.0, 1.30)                 # z from, z to, radius
COLLAR = (3.0, 4.3, 1.02)
ROLL_C = (7.4, 0.0, 9.2)                 # the sleeve's centre
ROLL_R, ROLL_HALF = 2.75, 4.5
WIRE_R = 0.42
AXLE_Y = ROLL_HALF + 1.2                 # where the frame turns into the axle


def build_mesh(wire=WIRE_R, grip_k=1.0):
    """wire / grip_k: the icon draws the thin parts fatter (a 32-pixel picture loses a thin wire)"""
    m = Mesh()
    # grip: a rounded bar along Z, a little fatter in the middle
    zs = [GRIP[0] + (GRIP[1] - GRIP[0]) * i / 2 for i in range(3)]
    rs = [grip_k * GRIP[2] * k for k in (0.92, 1.0, 0.94)]
    tube(m, [(0.0, 0.0, z) for z in zs], rs, R_GRIP, 8, cap0="dome", cap_region=R_GRIPEND)
    # collar
    tube(m, [(0.0, 0.0, COLLAR[0]), (0.0, 0.0, COLLAR[1])], [COLLAR[2], COLLAR[2] * 0.8], R_METAL, 8, cap1="flat")
    # the wire frame: forward out of the collar, down and out to one end of the sleeve, then in along the axle
    ax = ROLL_C
    pts = [(0.0, 0.0, COLLAR[1] - 0.2), (0.0, 0.0, 6.0), (1.6, 0.8, 8.0), (4.2, 3.6, ax[2] + 0.4),
           (ax[0], AXLE_Y, ax[2]), (ax[0], AXLE_Y - 0.01, ax[2])]
    path = catmull(pts[:5], 2)
    path.append((ax[0], ROLL_HALF + 0.2, ax[2]))
    tube(m, path, [wire] * len(path), R_METAL, 5, cap0=None, cap1=None)
    # the sleeve: rounded ends (a ring a little in from each end), its flat ends the yellow caps
    prof = [(-ROLL_HALF, 0.86), (-ROLL_HALF + 0.45, 1.0), (ROLL_HALF - 0.45, 1.0), (ROLL_HALF, 0.86)]
    tube(m, [(ax[0], y, ax[2]) for y, _ in prof], [ROLL_R * k for _, k in prof], R_SLEEVE, 12, cap0="flat", cap1="flat",
         cap_region=R_CAP)
    return m


def main():
    os.makedirs(WORK, exist_ok=True)
    if not os.path.exists(TEMPLATE):
        sys.exit("needs the stock watering can at " + TEMPLATE + " (tools/extract.py ... Item/Model/jyoro.bcres)")
    img = paint()
    img.save(os.path.join(WORK, "preview_tex.png"))
    m = build_mesh()
    rows = [tuple(img.getpixel((x, y))) for y in range(TEX - 1, -1, -1) for x in range(TEX)]
    rows = [rows[i * TEX:(i + 1) * TEX] for i in range(TEX)]
    assert len(m.v) <= 256, len(m.v)                                  # byte indices, as the can's
    data = bcres_writer.build(open(TEMPLATE, "rb").read(), m.v, m.t, TEX, TEX, rows)
    assert len(data) <= MAX_BYTES, f"{len(data)} bytes: too big for the hand (at most {MAX_BYTES})"
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(data)
    json.dump({"v": m.v, "t": m.t}, open(os.path.join(WORK, "roller_mesh.json"), "w"))
    print(f"wrote {OUT} ({len(data)} bytes, {len(m.v)} verts, {len(m.t) // 3} tris)")


if __name__ == "__main__":
    main()
