"""The dropped pattern roller indoors: romfs Fg/Bcres/Vins/vins_fg_in.bcres (the user, 2026-11-17).

Indoors a ground item's model is the INDOOR name of its model-name table entry (0x878198, 12-byte entries by Item.bin
+0x0b: outdoor name, indoor name, outdoor sheet, indoor sheet), looked up in Fg/Bcres/FgItemInside.bcres. Every tool
has its own small model there (fg_S_jyoro for the silver can's index 0x1f, which the roller's record copies), each on
its own little texture (t_fg_S_jyoro, 32x32 ETC1A4), no skeleton, and the indoor sheet byte is 0 for every entry (each
item is drawn with its own material). Units: Y up, the model stands on y ~0.2..0.35, a tool is ~24 x 20 across
(a tile is 32).

This file holds one model, fg_vroll_in: the held roller's mesh and texture (tools/build_roller_model.py build_mesh /
paint) laid down on the floor (resting on its sleeve and the end of its grip), scaled to the size of the game's floor
tools, on the game's own fg_S_jyoro model (its material: the fg lighting tables, DefaultShader, all linked by name the
way the game's file is).

How the template is made (a file of one model, from the 1 MB FgItemInside.bcres): the model's block (CMDL, mesh,
material, shape, vertex buffer description; 0x840 bytes) is self-contained except for pointers to the shared string
pool, and three into IMAG (index stream, vertex data; the texture object's image data). So the block and the texture
object are copied, behind a new header, two one-entry dictionaries and our own strings (every string the block points
at, with the model and texture renamed), and those pointers re-aimed. bcres_writer then puts in the roller's
vertices, triangles and texture (it rebuilds IMAG).

  build_vins_fg_in.py            the file + work/vins_fg/preview_in.png (the stock silver can and ours, same scale)
  build_vins_fg_in.py template   only the stock-geometry template (work/vins_fg/template_in.bcres), for checking
"""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import bcres_writer
import cgfx_model as cm
import build_roller_model as brm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = f"{ROOT}/work/vins_fg"
SRC = f"{WORK}/FgItemInside.bcres"             # the stock file (tools/extract.py ... Fg/Bcres/FgItemInside.bcres)
OUT = f"{ROOT}/mod/romfs/Fg/Bcres/Vins/vins_fg_in.bcres"
STOCK_MODEL, STOCK_TEX = "fg_S_jyoro", "t_fg_S_jyoro"
MODEL, TEX = "fg_vroll_in", "t_vroll_in"       # native port_dpages.cpp asks for MODEL
SCALE = 1.45        # held -> floor units (the game's floor can is ~1.4-1.6 x its held can)
YAW = 60.0          # degrees about Y: the long axis turned off the screen's horizontal, so the sleeve shows its side
FLOOR_Y = 0.25      # the lowest point (the game's floor tools start at y 0.2..0.35)


def _u32(d, o): return struct.unpack_from("<I", d, o)[0]
def _s32(d, o): return struct.unpack_from("<i", d, o)[0]
def _rel(d, o):
    v = _s32(d, o)
    return o + v if v else 0


def template(with_stock=False):
    """-> a CGFX file holding only the game's fg_S_jyoro model and its texture; IMAG empty (bcres_writer fills it),
    or with_stock: the game's own index, vertex and texture data (a complete file, to check the copy)."""
    d = open(SRC, "rb").read()
    rd = cm.R(d)
    data = struct.unpack_from("<H", d, 6)[0]
    imag = data + _u32(d, data + 4)
    secs = rd.sections()
    mods, texs = dict(secs[0]), dict(secs[1])
    starts = sorted(o for _, o in secs[0])
    tstarts = sorted(o for _, o in secs[1])
    s0 = mods[STOCK_MODEL]; s1 = starts[starts.index(s0) + 1]
    t0 = texs[STOCK_TEX]; t1 = tstarts[tstarts.index(t0) + 1]
    pool = tstarts[-1] + (t1 - t0)                   # the string pool: after the last texture object, up to IMAG
    assert d[t0 + 4:t0 + 8] == b"TXOB" and _u32(d, t0 + 0x34) == 13 and _u32(d, t0 + 0x28) == 1
    # the known IMAG pointers: the index stream, the vertex data (the shape), the image data (the texture object)
    shape = _rel(d, _rel(d, s0 + 0xc8))
    sub = _rel(d, _rel(d, shape + 0x30)); face = _rel(d, _rel(d, sub + 0x10)); fdesc = _rel(d, _rel(d, face + 4))
    vb = _rel(d, _rel(d, shape + 0x3c))
    img = _rel(d, t0 + 0x38)
    imag_ptrs = {fdesc + 0xc, vb + 0x18, img + 0xc}
    assert all(_rel(d, o) >= imag for o in imag_ptrs)
    # every pointer leaving the two blocks: strings (string starts in the pool, the empty one too) or the three above
    strings = {}                                     # where (in the source) -> the string
    for lo, hi in ((s0, s1), (t0, t1)):
        for o in range(lo, hi, 4):
            t = _rel(d, o)
            if not t or lo <= t < hi or o in imag_ptrs:
                continue
            if pool <= t < imag and d[t - 1] == 0:
                strings[o] = d[t:d.index(b"\0", t)].decode("latin1")
            # anything else is not a pointer: floats, flags, dictionary left/right pairs, GPU commands that land in
            # the file by chance (read 2026-11-17: none aims at a string start, and those reaching IMAG land on odd
            # or unaligned places, or far from the model's own buffers)
    names = {s0 + 0xc: MODEL, t0 + 0xc: TEX}
    for o, s in list(strings.items()):
        if s == STOCK_TEX:
            strings[o] = TEX                          # the material's texture reference follows the texture's new name
    strings.update(names)
    assert sorted(set(strings.values())) == sorted({MODEL, TEX, "m_fg_S_jyoro", "", "polySurface1", "DefaultShader",
                                                    "Lut_fg", "lu_flower_spc1", "lu_fg_spc1"}), sorted(set(strings.values()))
    # the new file: header, DATA (16 slots), two dictionaries, the strings; the block (same 0x80 phase), the texture
    head = bytearray(d[:0x14])
    head += b"DATA" + bytes(4)
    slots = len(head)
    head += bytes(16 * 8)
    import cgfx_anim as ca
    fills = []
    def put_dict(name, target):
        at = len(head)
        tree = ca.dict_tree([name])
        head.extend(b"DICT" + struct.pack("<II", 0x1c + 0x10, 1))
        for i, (rb, l, r) in enumerate(tree):
            head.extend(struct.pack("<IHH", rb, l, r))
            if i == 0:
                head.extend(bytes(8))
            else:
                fills.append((len(head), ("str", name))); head.extend(bytes(4))
                fills.append((len(head), ("src", target))); head.extend(bytes(4))
        return at
    mdict = put_dict(MODEL, s0)
    tdict = put_dict(TEX, t0)
    while (len(head) - s0) % 0x80:
        head.append(0)
    bat = len(head)
    out = head + d[s0:s1]
    while (len(out) - t0) % 4:
        out.append(0)
    tat = len(out)
    out += d[t0:t1]
    spos = {}                                        # the strings after the blocks (bcres_writer reads its pointers
    for s in sorted(set(strings.values())):          # as unsigned: they must point forward)
        spos[s] = len(out); out.extend(s.encode("latin1") + b"\0")
    while len(out) % 4:
        out.append(0)
    def where(src):                                  # a source offset in one of the copied blocks -> the new file
        if s0 <= src < s1: return bat + src - s0
        if t0 <= src < t1: return tat + src - t0
        raise ValueError(hex(src))
    def aim(at, target): struct.pack_into("<i", out, at, target - at)
    struct.pack_into("<I", out, slots + 0, 1); aim(slots + 4, mdict)
    struct.pack_into("<I", out, slots + 8, 1); aim(slots + 12, tdict)
    for at, (kind, v) in fills:
        aim(at, spos[v] if kind == "str" else where(v))
    for o, s in strings.items():
        aim(where(o), spos[s])
    for o in imag_ptrs:
        struct.pack_into("<I", out, where(o), 0)    # bcres_writer aims these at the new IMAG
    imag_at = len(out)
    out += b"IMAG" + struct.pack("<I", 8)
    if with_stock:
        sizes = {fdesc + 0xc: _u32(d, fdesc + 8), vb + 0x18: _u32(d, vb + 0x14), img + 0xc: _u32(d, img + 8)}
        for o in sorted(imag_ptrs):
            while len(out) % 0x80:
                out.append(0)
            at = len(out)
            src = _rel(d, o)
            out += d[src:src + sizes[o]]
            aim(where(o), at)
        while len(out) % 0x80:
            out.append(0)
        struct.pack_into("<I", out, imag_at + 4, len(out) - imag_at)
    struct.pack_into("<I", out, 0x18, imag_at - 0x14)          # DATA size
    struct.pack_into("<I", out, 0xc, len(out))                  # file size
    struct.pack_into("<I", out, 0x10, 2)                        # blocks: DATA, IMAG
    return bytes(out), d, (s0, fdesc, vb, img)


# ---- the roller on the floor -----------------------------------------------------------------------------------
def floor_pose(vertices):
    """The held mesh (X down, Y sideways, Z forward, the fist at the origin) set down on the floor: tilted about its Y
    so it rests on the bottom of the sleeve and the end of the grip, the long way turned YAW off the X axis, scaled and
    standing on FLOOR_Y. -> new vertices (position, uv, normal)."""
    P = [v[0] for v in vertices]
    grip = [p for p in P if abs(p[0]) < 1.6 and abs(p[1]) < 1.6 and p[2] < 2.0]
    gx, gy, gz = brm.ROLL_C
    sleeve = [p for p in P if (p[0] - gx) ** 2 + (p[2] - gz) ** 2 < (brm.ROLL_R + 0.05) ** 2 and abs(p[1]) <= brm.ROLL_HALF + 0.01]
    assert len(grip) > 10 and len(sleeve) > 20, (len(grip), len(sleeve))
    best = None
    for k in range(-9000, 0):                       # the down direction d = (cos a, 0, sin a), a in (-90, 0) degrees
        a = math.radians(k / 100)
        dx, dz = math.cos(a), math.sin(a)
        low = lambda ps: max(p[0] * dx + p[2] * dz for p in ps)
        s, g, m = low(sleeve), low(grip), low(P)
        if m > max(s, g) + 1e-6:
            continue                                 # something else would touch the floor first
        if best is None or abs(s - g) < best[0]:
            best = (abs(s - g), dx, dz)
    _, dx, dz = best
    down = (dx, 0.0, dz)
    fwd = (dz, 0.0, -dx)                             # along the floor, at right angles to the sleeve's axle
    if (gx * fwd[0] + gz * fwd[2]) < 0:              # pointing from the grip to the sleeve
        fwd = (-fwd[0], 0.0, -fwd[2])
    side = (0.0, 1.0, 0.0)
    # world = (along fwd, up = -down, along side): a rotation only if the basis is right-handed (else mirror side)
    rows = [fwd, tuple(-c for c in down), side]
    det = (rows[0][0] * (rows[1][1] * rows[2][2] - rows[1][2] * rows[2][1]) - rows[0][1] * (rows[1][0] * rows[2][2] - rows[1][2] * rows[2][0])
           + rows[0][2] * (rows[1][0] * rows[2][1] - rows[1][1] * rows[2][0]))
    if det < 0:
        rows[2] = (0.0, -1.0, 0.0)
    cy, sy = math.cos(math.radians(YAW)), math.sin(math.radians(YAW))
    def rot(p):
        x, y, z = (sum(r[i] * p[i] for i in range(3)) for r in rows)
        return (x * cy + z * sy, y, -x * sy + z * cy)
    out = [(tuple(c * SCALE for c in rot(p)), uv, rot(n)) for p, uv, n in vertices]
    xs = [v[0][0] for v in out]; ys = [v[0][1] for v in out]; zs = [v[0][2] for v in out]
    off = ((min(xs) + max(xs)) / 2, min(ys) - FLOOR_Y, (min(zs) + max(zs)) / 2)
    out = [((p[0] - off[0], p[1] - off[1], p[2] - off[2]), uv, n) for p, uv, n in out]
    print(f"  floor pose: tilt {math.degrees(math.atan2(dz, dx)):.2f} deg, yaw {YAW}, scale {SCALE}; "
          f"x {min(xs) - off[0]:.2f}..{max(xs) - off[0]:.2f} y {FLOOR_Y:.2f}..{max(ys) - off[1]:.2f} "
          f"z {min(zs) - off[2]:.2f}..{max(zs) - off[2]:.2f}")
    return out


def build():
    tpl, src, _ = template()
    os.makedirs(WORK, exist_ok=True)
    m = brm.build_mesh()
    img = brm.paint()
    rows = [tuple(img.getpixel((x, y))) for y in range(brm.TEX - 1, -1, -1) for x in range(brm.TEX)]
    rows = [rows[i * brm.TEX:(i + 1) * brm.TEX] for i in range(brm.TEX)]  # bottom row first, as bcres_writer wants
    verts = floor_pose(m.v)
    data = bcres_writer.build(tpl, verts, m.t, brm.TEX, brm.TEX, rows)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(data)
    print(f"wrote {OUT}: {len(data)} bytes, {len(verts)} vertices, {len(m.t) // 3} triangles")
    check(OUT)
    preview(src)


def check(path):
    d = open(path, "rb").read()
    rd = cm.R(d)
    secs = rd.sections()
    print("  models:", [n for n, _ in secs[0]], "textures:", [n for n, _ in secs[1]])
    cmdl = secs[0][0][1]
    p = cm.meshes(rd, cmdl, None)[0]
    print(f"  {len(p.pos)} vertices, material {p.material}, textures {[(k, v[0], v[1]) for k, v in cm.textures(rd).items()]}")
    # every string pointer still lands on a string
    txt = [rd.cstr(rd.rel(o)) for o in range(cmdl, cmdl + 0x840, 4)
           if rd.rel(o) and 0 < rd.rel(o) < len(d) and d[rd.rel(o):rd.rel(o) + 2] in (b"fg", b"m_", b"t_", b"De", b"Lu", b"lu", b"po")]
    print("  names in the model:", sorted(set(txt)))


def preview(src_bytes, size=300):
    """the game's silver can (left) and our roller (right) on the same floor and scale, from the house camera's side
    (front, above), then ours from above: work/vins_fg/preview_in.png"""
    import numpy as np
    from PIL import Image
    def model(d, name):
        rd = cm.R(d)
        o = dict(rd.sections()[0])[name]
        p = cm.meshes(rd, o, None)[0]
        w, h, rows = cm.textures(rd)["t_" + name if name == STOCK_MODEL else TEX]
        return p, np.array([[px[:3] for px in r] for r in rows], np.float32) / 255.0
    stock = model(src_bytes, STOCK_MODEL)
    ours = model(open(OUT, "rb").read(), MODEL)
    def render(items, pitch):
        img = np.ones((size, size * 2, 3), np.float32) * 0.85
        zb = np.full((size, size * 2), 1e9)
        pa = math.radians(pitch)
        fwd = np.array([0, -math.sin(pa), -math.cos(pa)])
        right = np.array([1.0, 0, 0]); up = np.cross(right, fwd)
        k = size * 0.016
        # the floor: a grid of tiles (32) as faint lines
        for p, tex, dx in items:
            P = np.array(p.pos, np.float64) + [dx * 1.6, 0, 0]
            UV = np.array([u[:2] for u in p.uv]); T = np.array(p.tris).reshape(-1, 3)
            th, tw = tex.shape[:2]
            sx = size + P @ right * k; sy = size * 0.5 - P @ up * k; sz = P @ fwd
            for i0, i1, i2 in T:
                x0, y0, x1, y1, x2, y2 = sx[i0], sy[i0], sx[i1], sy[i1], sx[i2], sy[i2]
                den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                if abs(den) < 1e-9: continue
                n = np.cross(P[i1] - P[i0], P[i2] - P[i0]); ln = np.linalg.norm(n) or 1
                if n @ fwd > 0: continue                      # back faces (the game culls them too)
                shade = 0.55 + 0.45 * max(0.0, n @ np.array([0.3, 0.8, 0.5]) / ln)
                minx, maxx = int(max(0, min(x0, x1, x2))), int(min(size * 2 - 1, max(x0, x1, x2) + 1))
                miny, maxy = int(max(0, min(y0, y1, y2))), int(min(size - 1, max(y0, y1, y2) + 1))
                if minx > maxx or miny > maxy: continue
                gx, gy = np.meshgrid(np.arange(minx, maxx + 1) + 0.5, np.arange(miny, maxy + 1) + 0.5)
                a = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
                b = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
                cc = 1 - a - b
                ins = (a >= -1e-4) & (b >= -1e-4) & (cc >= -1e-4)
                z = a * sz[i0] + b * sz[i1] + cc * sz[i2]
                subz = zb[miny:maxy + 1, minx:maxx + 1]
                mk = ins & (z < subz)
                if not mk.any(): continue
                subz[mk] = z[mk]
                u = a * UV[i0, 0] + b * UV[i1, 0] + cc * UV[i2, 0]; v = a * UV[i0, 1] + b * UV[i1, 1] + cc * UV[i2, 1]
                px = np.clip((u[mk] % 1) * tw, 0, tw - 1).astype(int); py = np.clip((1 - v[mk] % 1) * th, 0, th - 1).astype(int)
                img[miny:maxy + 1, minx:maxx + 1][mk] = tex[py, px] * shade
        # the floor line (y = 0) at the side view
        return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    a = render([(stock[0], stock[1], -14), (ours[0], ours[1], 14)], 45)
    b = render([(stock[0], stock[1], -14), (ours[0], ours[1], 14)], 10)
    sheet = Image.new("RGB", (size * 2, size * 2))
    sheet.paste(a, (0, 0)); sheet.paste(b, (0, size))
    out = f"{WORK}/preview_in.png"
    sheet.save(out)
    print("preview", out)


if __name__ == "__main__":
    if "template" in sys.argv:
        tpl, src, _ = template(with_stock=True)
        path = f"{WORK}/template_in.bcres"
        open(path, "wb").write(tpl)
        check(path)
        rs = cm.R(src)
        a = cm.meshes(rs, dict(rs.sections()[0])[STOCK_MODEL], None)[0]
        rt = cm.R(tpl)
        b = cm.meshes(rt, rt.sections()[0][0][1], None)[0]
        assert a.pos == b.pos and a.uv == b.uv and a.tris == b.tris and a.material == b.material
        assert cm.textures(rs)[STOCK_TEX][2] == cm.textures(rt)[TEX][2]
        print(f"  {path}: the same mesh and texture as the game's {STOCK_MODEL} ({len(tpl)} bytes)")
    else:
        build()
