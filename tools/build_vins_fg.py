"""The mod's own ground-item models: romfs Fg/Bcres/Vins/vins_fg.bcres (the user, 2026-11-16: the dropped pattern
roller showed the silver watering can's toolbox; a new texture sheet of the mod's own rather than changes to the game's; Fable paints the
sheet).

How the game shows a dropped tool: a ground item's model comes from the name table 0x878194 (12-byte entries: outdoor
name, indoor name; picked by Item.bin +0x0b) and is looked up by name (FUN_004a6bb8) in Fg/Bcres/FgItemOutside.bcres,
whose models all share two texture atlases (t_fg_outside 64x1024, t_fg_outside_2 64x256, ETC1A4). The roller has the
silver can's record: +0x0b 0x1f -> fg_S_toolbox_C_out.

This file is separate (native port_dpages.cpp loads it beside the game's, the same way, and hands the roller's model
over), and holds:
  fg_vroll_toolbox_out   the toolbox (geometry and material of the game's fg_toolbox_C_out) on its own sheet
  t_vins_fg              the sheet (SHEET_W x SHEET_H, ETC1A4): the toolbox body and its lid emblem

Building it: the game's model is one contiguous block in FgItemOutside.bcres (CMDL, its mesh, material, texture and
shader references, shape) whose pointers lead out to the shared string pool and to IMAG (vertex / index data and the
material's command data). So the file is the game's file from that block to its end, copied byte for byte (every
pointer in it stays good; the 0x80 alignment of the IMAG data is kept), behind a new header and new dictionaries that
list only our model and our sheet; our model's texture reference is aimed at the sheet's name, our copy of the
t_fg_outside texture object becomes the sheet (name, size, data), and the copied vertices get the sheet's UVs. The
other models in the copy are never listed, so the game never sets them up.

  build_vins_fg.py layout     the sheet's layout and Fable's references in work/vins_fg/ (ref_original.png,
                              ref_wire.png, mask.png, layout.json)
  build_vins_fg.py            the file, from work/vins_fg/sheet.png
"""
import json, math, os, struct, sys, zlib
sys.path.insert(0, os.path.dirname(__file__))
import cgfx_model as cm
import etc1
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = f"{ROOT}/work/vins_fg"
SRC = f"{WORK}/FgItemOutside.bcres"            # the stock file (tools/extract.py ... Fg/Bcres/FgItemOutside.bcres)
OUT = f"{ROOT}/mod/romfs/Fg/Bcres/Vins/vins_fg.bcres"
STOCK_MODEL = "fg_toolbox_C_out"
MODEL = "fg_vroll_toolbox_out"
SHEET = "t_vins_fg"
SHEET_W, SHEET_H = 128, 64
BODY_SCALE = 2.0                                # the body's atlas pixels -> sheet pixels
BODY_AT = (6.0, 3.0)                            # where the body's box starts on the sheet
EMBLEM_BOX = (68.0, 4.0, 124.0, 60.0)           # the lid emblem, seen from above, fitted in here


def load():
    d = open(SRC, "rb").read()
    rd = cm.R(d)
    mods = dict(rd.sections()[0])
    w, h, rows = cm.textures(rd)["t_fg_outside"]
    atlas = Image.new("RGBA", (w, h))
    atlas.putdata([tuple(px) for r in rows for px in r])
    cmdl = mods[STOCK_MODEL]
    part = cm.meshes(rd, cmdl, cm.skeleton(rd, cmdl))[0]
    return d, rd, mods, atlas, part


def islands(part):
    tris = [part.tris[i:i + 3] for i in range(0, len(part.tris) - 2, 3)]
    key = lambda i: (round(part.uv[i][0], 5), round(part.uv[i][1], 5))
    parent = list(range(len(tris)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    owner = {}
    for t, tri in enumerate(tris):
        for i in tri:
            k = key(i)
            if k in owner:
                parent[find(t)] = find(owner[k])
            else:
                owner[k] = t
    groups = {}
    for t in range(len(tris)):
        groups.setdefault(find(t), []).append(t)
    out = sorted(groups.values(), key=lambda ts: -len(ts))       # the body (most triangles) first
    return tris, out


def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def unit(a):
    L = math.sqrt(dot(a, a)) or 1.0
    return tuple(x / L for x in a)


def layout(part, atlas_size):
    """-> new sheet pixel coords per vertex (index -> (x, y)), the islands, triangles"""
    w, h = atlas_size
    tris, isl = islands(part)
    newpx = {}
    body = isl[0]
    bu = [part.uv[i][0] * w for t in body for i in tris[t]]
    bv = [(1 - part.uv[i][1]) * h for t in body for i in tris[t]]
    bx0, by0 = min(bu), min(bv)
    for t in body:
        for i in tris[t]:
            ax, ay = part.uv[i][0] * w, (1 - part.uv[i][1]) * h
            newpx[i] = (BODY_AT[0] + (ax - bx0) * BODY_SCALE, BODY_AT[1] + (ay - by0) * BODY_SCALE)
    # the emblem islands: seen along the lid's normal, the box's back at the top
    em = [t for g in isl[1:] for t in g]
    n = unit(tuple(sum(part.nrm[i][k] for t in em for i in tris[t]) for k in range(3)))
    e1 = unit(sub((1.0, 0.0, 0.0), tuple(n[k] * n[0] for k in range(3))))      # world +X on the lid
    e2 = cross(n, e1)                                                           # toward the back (-Z) if n is up-front
    pts = {i: (dot(part.pos[i], e1), dot(part.pos[i], e2)) for t in em for i in tris[t]}
    xs = [p[0] for p in pts.values()]; ys = [p[1] for p in pts.values()]
    span = max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    bw, bh = EMBLEM_BOX[2] - EMBLEM_BOX[0], EMBLEM_BOX[3] - EMBLEM_BOX[1]
    s = min(bw, bh) / span
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    for i, (x, y) in pts.items():
        newpx[i] = ((EMBLEM_BOX[0] + EMBLEM_BOX[2]) / 2 + (x - cx) * s, (EMBLEM_BOX[1] + EMBLEM_BOX[3]) / 2 - (y - cy) * s)
    return newpx, tris, isl


def raster(tri_new, tri_old, src, dst, mask):
    """fill tri_new on dst with src sampled at the matching tri_old point (barycentric); src wraps in u"""
    (x0, y0), (x1, y1), (x2, y2) = tri_new
    den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    if abs(den) < 1e-9:
        return
    sw, sh = src.size
    for py in range(max(0, int(min(y0, y1, y2))), min(dst.size[1], int(max(y0, y1, y2)) + 2)):
        for px in range(max(0, int(min(x0, x1, x2))), min(dst.size[0], int(max(x0, x1, x2)) + 2)):
            fx, fy = px + 0.5, py + 0.5
            a = ((y1 - y2) * (fx - x2) + (x2 - x1) * (fy - y2)) / den
            b = ((y2 - y0) * (fx - x2) + (x0 - x2) * (fy - y2)) / den
            c = 1 - a - b
            if min(a, b, c) < -0.06:
                continue
            ox = a * tri_old[0][0] + b * tri_old[1][0] + c * tri_old[2][0]
            oy = a * tri_old[0][1] + b * tri_old[1][1] + c * tri_old[2][1]
            dst.putpixel((px, py), src.getpixel((int(ox) % sw, min(sh - 1, max(0, int(oy))))))
            mask.putpixel((px, py), 255)


def make_layout():
    d, rd, mods, atlas, part = load()
    w, h = atlas.size
    newpx, tris, isl = layout(part, (w, h))
    ref = Image.new("RGBA", (SHEET_W, SHEET_H), (0, 0, 0, 0))
    mask = Image.new("L", (SHEET_W, SHEET_H), 0)
    for tri in tris:
        raster([newpx[i] for i in tri], [(part.uv[i][0] * w, (1 - part.uv[i][1]) * h) for i in tri], atlas, ref, mask)
    os.makedirs(WORK, exist_ok=True)
    ref.save(f"{WORK}/ref_original.png")
    mask.save(f"{WORK}/mask.png")
    big = 8
    wire = ref.resize((SHEET_W * big, SHEET_H * big), Image.NEAREST)
    dr = ImageDraw.Draw(wire)
    names = ["body (all four sides, the lid and the latch)", "lid emblem"]
    for k, g in enumerate(isl):
        col = (255, 40, 40, 255) if k == 0 else (40, 160, 255, 255)
        for t in g:
            dr.polygon([(newpx[i][0] * big, newpx[i][1] * big) for i in tris[t]], outline=col)
    dr.text((BODY_AT[0] * big, (SHEET_H - 2) * big - 12), names[0], fill=(255, 255, 0, 255))
    dr.text((EMBLEM_BOX[0] * big, (SHEET_H - 2) * big - 12), names[1], fill=(255, 255, 0, 255))
    wire.save(f"{WORK}/ref_wire.png")
    json.dump({"sheet": [SHEET_W, SHEET_H], "uv": {str(i): [x / SHEET_W, 1 - y / SHEET_H] for i, (x, y) in newpx.items()}},
              open(f"{WORK}/layout.json", "w"))
    print("wrote", WORK, "ref_original.png ref_wire.png mask.png layout.json;", len(isl), "islands")


def _u32(d, o): return struct.unpack_from("<I", d, o)[0]
def _rel(d, o):
    v = struct.unpack_from("<i", d, o)[0]
    return o + v if v else 0
def _cstr(d, a):
    return d[a:d.index(b"\0", a)].decode("latin1")


def build_file(sheet_path=None):
    d, rd, mods, atlas, part = load()
    sheet_path = sheet_path or f"{WORK}/sheet.png"
    sheet = Image.open(sheet_path).convert("RGBA")
    assert sheet.size == (SHEET_W, SHEET_H), sheet.size
    lay = json.load(open(f"{WORK}/layout.json"))
    data = struct.unpack_from("<H", d, 6)[0]
    imag = data + _u32(d, data + 4)
    s0 = mods[STOCK_MODEL]
    cmdl = s0
    # the stock model's block ends at the next model; its parts (as bcres_writer finds them)
    starts = sorted(o for _, o in rd.sections()[0])
    s1 = starts[starts.index(s0) + 1]
    shape = _rel(d, _rel(d, cmdl + 0xc8))
    vb = _rel(d, _rel(d, shape + 0x3c))
    assert _u32(d, vb) == 0x40000002 and _u32(d, vb + 0x24) == 24
    vdata, vsize = _rel(d, vb + 0x18), _u32(d, vb + 0x14)
    assert vsize // 24 == len(part.pos), (vsize, len(part.pos))
    txob = dict(rd.sections()[1])["t_fg_outside"]
    assert d[txob + 4:txob + 8] == b"TXOB" and txob > s0 and _u32(d, txob + 0x34) == 13
    tex_ref = None                                  # the material's texture reference: its name pointer
    for o in range(s0, s1, 4):
        tgt = _rel(d, o)
        if tgt and 0 < tgt < len(d) and d[tgt:tgt + 13] == b"t_fg_outside\0":
            assert tex_ref is None, "more than one texture reference"
            tex_ref = o
    assert tex_ref is not None
    # the highest place the block's words point at (pointers or not): the copy keeps up to there and a margin
    far = max(_rel(d, o) for o in range(s0, s1, 4) if 0 < _rel(d, o) < len(d))
    cut = min(len(d), ((max(far, vdata + vsize) + 0x400) + 0x7f) & ~0x7f)
    # head: the CGFX header, DATA with two dictionaries, our strings; then the copy at the same 0x80 phase
    head = bytearray(d[:0x14])
    head += b"DATA" + bytes(4)
    slots = len(head)
    head += bytes(16 * 8)
    strs = {}
    def string(s):
        if s not in strs:
            strs[s] = None
    string(MODEL); string(SHEET)
    def put_dict(names):
        at = len(head)
        tree = [(0xffffffff, 0, 0)] + []
        import cgfx_anim as ca
        tree = ca.dict_tree(names)
        head.extend(b"DICT" + struct.pack("<II", 0x1c + 0x10 * len(names), len(names)))
        fills = []
        for i, (rb, l, r) in enumerate(tree):
            head.extend(struct.pack("<IHH", rb, l, r))
            if i == 0:
                head.extend(bytes(8))
            else:
                fills.append((len(head), names[i - 1])); head.extend(bytes(4))
                fills.append((len(head), "#target")); head.extend(bytes(4))
        return at, fills
    mdict, mfill = put_dict([MODEL])
    tdict, tfill = put_dict([SHEET])
    spos = {}
    for s in strs:
        spos[s] = len(head); head.extend(s.encode("latin1") + b"\0")
    while (len(head) - s0) % 0x80:
        head.append(0)
    x = len(head)
    shift = x - s0
    tail = bytearray(d[s0:cut])
    out = head + tail
    def aim(at, target):
        struct.pack_into("<i", out, at, target - at)
    struct.pack_into("<I", out, slots + 0, 1); aim(slots + 4, mdict)
    struct.pack_into("<I", out, slots + 8, 1); aim(slots + 12, tdict)
    for at, what in mfill:
        aim(at, spos[MODEL] if what == MODEL else cmdl + shift)
    for at, what in tfill:
        aim(at, spos[SHEET] if what == SHEET else txob + shift)
    aim(cmdl + shift + 0xc, spos[MODEL])                       # the model's name
    aim(tex_ref + shift, spos[SHEET])                          # its texture reference -> the sheet
    aim(txob + shift + 0xc, spos[SHEET])                       # our texture object is the sheet
    # the sheet's data at the end (0x80-aligned), ETC1A4 (rows top first)
    while len(out) % 0x80:
        out.append(0)
    # all the mipmap levels the TXOB says (+0x28: 3, kept from the game's sheet), largest first, back to back: the game
    # reads the smaller ones (seen from a distance) right after the first (with only level 0 they were garbage)
    levels = _u32(out, txob + shift + 0x28)
    tbuf = b""
    for lv in range(levels):
        lw, lh = SHEET_W >> lv, SHEET_H >> lv
        im = sheet if lv == 0 else sheet.resize((lw, lh), Image.BOX)
        rows = [[tuple(im.getpixel((cx, cy))) for cx in range(lw)] for cy in range(lh)]
        tbuf += bytes(etc1.encode(rows, lw, lh, True))
    tat = len(out)
    out += tbuf
    while len(out) % 0x80:
        out.append(0)
    struct.pack_into("<II", out, txob + shift + 0x18, SHEET_H, SHEET_W)
    img = _rel(out, txob + shift + 0x38)
    struct.pack_into("<III", out, img, SHEET_H, SHEET_W, len(tbuf))
    aim(img + 0xc, tat)
    # (The material's state hashes, nw4c ResMaterial +0x2a0..+0x2d4, stay the stock toolbox's: they describe the
    # same state, and the texture mappers' hash is 0, which makes the activator always send the texture. The garbled
    # box (2026-11-16) was the game's ground-item renderer drawing toolbox-index items with its shared-sheet template
    # material and a shared draw key: the mod's c_fg_group gives our roller "no shared sheet".)
    # the vertices' UVs (the copy's vertex buffer: position, uv, normal; 24 bytes)
    # layout.json is keyed by the loader's vertex order (first use by the triangles), not the buffer's:
    # match each buffer vertex to the loader's by its position and original uv
    vat = vdata + shift
    def near(a, b): return all(abs(x - y) < 1e-4 for x, y in zip(a, b))
    for i in range(vsize // 24):
        pos = struct.unpack_from("<3f", d, vdata + 24 * i)
        uv0 = struct.unpack_from("<2f", d, vdata + 24 * i + 12)
        js = [j for j in range(len(part.pos)) if near(part.pos[j], pos) and near(part.uv[j][:2], uv0)]
        assert js, f"buffer vertex {i} not found in the loaded mesh"
        u, v = lay["uv"][str(js[0])]
        struct.pack_into("<2f", out, vat + 24 * i + 12, u, v)
    # sizes: DATA up to the copied IMAG header, IMAG to the end, the file
    new_imag = imag + shift
    assert out[new_imag:new_imag + 4] == b"IMAG"
    struct.pack_into("<I", out, 0x18, new_imag - 0x14)
    struct.pack_into("<I", out, new_imag + 4, len(out) - new_imag)
    struct.pack_into("<I", out, 0xc, len(out))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(out)
    print(f"wrote {OUT}: {len(out)} bytes (the stock block at {s0:#x}, copy to {cut:#x}; texture ref at +{tex_ref - s0:#x})")
    check(OUT)


def check(path):
    rd = cm.R(open(path, "rb").read())
    secs = rd.sections()
    print("  models:", [n for n, _ in secs[0]], "textures:", [n for n, _ in secs[1]])
    m = cm.load(path)
    p = m["parts"][0]
    print(f"  {m['name']}: {len(p.pos)} vertices, uv u {min(u[0] for u in p.uv):.3f}..{max(u[0] for u in p.uv):.3f}"
          f" v {min(u[1] for u in p.uv):.3f}..{max(u[1] for u in p.uv):.3f}; textures {[(k, v[0], v[1]) for k, v in m['textures'].items()]}")



def preview(path=OUT, out_png=None, size=320):
    """the toolbox from the front-right-above with its sheet, and from the back-left (z-buffer, the sheet sampled)"""
    import numpy as np
    m = cm.load(path)
    p = m["parts"][0]
    w, h, rows = next(iter(m["textures"].values()))
    tex = np.array([[px[:3] for px in r] for r in rows], dtype=np.float32) / 255.0
    P = np.array(p.pos, dtype=np.float64); UV = np.array([u[:2] for u in p.uv]); T = np.array(p.tris).reshape(-1, 3)
    img_all = []
    for yaw, pitch in ((35, 28), (215, 28), (0, 70)):
        ya, pa = math.radians(yaw), math.radians(pitch)
        fwd = np.array([-math.sin(ya) * math.cos(pa), -math.sin(pa), -math.cos(ya) * math.cos(pa)])
        right = np.cross(fwd, [0, 1, 0]); right /= np.linalg.norm(right); up = np.cross(right, fwd)
        c = P.mean(0)
        sx = size / 2 + (P - c) @ right * (size * 0.035); sy = size / 2 - (P - c) @ up * (size * 0.035); sz = (P - c) @ fwd
        img = np.ones((size, size, 3), np.float32) * 0.85; zb = np.full((size, size), 1e9)
        for i0, i1, i2 in T:
            x0, y0, x1, y1, x2, y2 = sx[i0], sy[i0], sx[i1], sy[i1], sx[i2], sy[i2]
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-9: continue
            n = np.cross(P[i1] - P[i0], P[i2] - P[i0]); ln = np.linalg.norm(n) or 1
            shade = 0.6 + 0.4 * abs(n @ np.array([0.3, 0.8, 0.5]) / ln)
            minx, maxx = int(max(0, min(x0, x1, x2))), int(min(size - 1, max(x0, x1, x2) + 1))
            miny, maxy = int(max(0, min(y0, y1, y2))), int(min(size - 1, max(y0, y1, y2) + 1))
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
            px = np.clip((u[mk] % 1) * w, 0, w - 1).astype(int); py = np.clip((1 - v[mk]) * h, 0, h - 1).astype(int)
            img[miny:maxy + 1, minx:maxx + 1][mk] = tex[py, px] * shade
        img_all.append(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)))
    sheet = Image.new("RGB", (size * len(img_all), size))
    for k, im in enumerate(img_all):
        sheet.paste(im, (k * size, 0))
    out_png = out_png or f"{WORK}/preview.png"
    sheet.save(out_png)
    print("preview", out_png)


if __name__ == "__main__":
    if "layout" in sys.argv:
        make_layout()
    elif "preview" in sys.argv:
        preview()
    else:
        build_file(sys.argv[1] if len(sys.argv) > 1 else None)
        preview()
