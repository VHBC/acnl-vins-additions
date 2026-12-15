"""Build the sell box's piece: romfs Item/Model/Custom/sell_box/ (item.json + model.bcres), see blob/sellbox.c.

The exotic chest's model on the snowman dresser's item: that template gives the storage class (so A reaches c_chest_event; the exotic chest
itself is a plain piece) and the two tiles the model needs. A copy, repainted with Re-Tail's own texture: the wood becomes the shop's pink
boards, its trim the shop's pale wood grain, the metal stays. The chest's light and dark are kept as shading. The stock chest is not touched.
Never in shops or gifts.

The lid opens. The storage kinds 0x1a and 0x1b play the animations in their own model (FUN_00572a20) where the others play a shared one, so the
item gets kind 0x1a (json "kind", blob/items.c) and the model is built on one of those, rmk_flo_chestF: a skeleton of bs_j and ck_j and one
mesh whose vertices have a bone index in the byte the exotic chest leaves as padding (24 bytes a vertex, the same layout otherwise). A vertex
on ck_j is stored relative to the bone, which is rigid. The chest's walls are single tall quads with the lid only painted on, so the shell
is cut at LID_Y; the latch goes with the lid, and two dark faces close the inside. ck_j moves to the hinge along the back, and its curve,
rotation x and two float keys, is turned over and made wider.
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_items as bi
import build_potted as bp
import cgfx_model as cm
import cgfx, etc1
from PIL import Image, ImageEnhance
ROOT = r"C:/Projects/acnl-outdoor-furniture"
OUT = f"{ROOT}/mod/romfs/Item/Model/Custom/sell_box"
ART = f"{ROOT}/custom_button/vpot"
ROM = r"C:\Games\Azahar\roms\Animal Crossing - New Leaf - Welcome Amiibo USA.3ds"
SLOT = 1498                              # blob/sellbox.c SELL_ITEM
TEMPLATE = 0x2A6F                        # snowman dresser: storage class, 2 x 1
CHEST = "rmk_asi_trunk"
BONES = "rmk_flo_chestF"                 # storage kind 0x1a, one mesh, a lid bone, its own animation
KIND = 0x1a
LID_Y = 22.5                             # where the lid is cut from the body
OPEN = -1.72                             # the stock curve opens 35 degrees: this way up, about 60
INSIDE = (76, 30, 90, 38)                # a free patch of the texture (128 x 64) for the inside
INSIDE_COLOUR = (116, 38, 74, 255)
RETAIL = "Strc/sobj/sobj_recycle/Textures/season00/season00.bcres"
BOARDS = (105, 21, 128, 64)              # Re-Tail's texture: the wall's pink boards, between two seams
BACK = 4.0                               # towards its back, the wall: the piece stands turned to face away from it
GRAIN = (17, 116, 105, 125)              # its pale pink wood grain (the step under the door)

def rom_file(path):
    for line in open(f"{ROOT}/work/rx/romfs_files.txt", encoding="utf-8"):
        size, off, p = line.split(None, 2)
        if p.strip() == path:
            with open(ROM, "rb") as f:
                f.seek(int(off, 16)); return f.read(int(size))
    raise FileNotFoundError(path)

def picture(d):
    name, _, w, h, _, fmt, dat, size = cgfx.textures(d)[0]
    rows = etc1.decode(d[dat:dat + size], w, h, fmt == 13)
    im = Image.new("RGBA", (w, h)); im.putdata([p for r in rows for p in r])
    return im

def luma(p): return 0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]

def repaint(chest, retail):
    """chest's texture -> the same picture in Re-Tail's boards and grain"""
    w, h = chest.size
    boards = retail.crop(BOARDS).convert("RGB")
    boards = boards.resize((boards.width * 2, boards.height), Image.BICUBIC)   # wider boards: the chest is a small thing
    boards = ImageEnhance.Color(ImageEnhance.Contrast(boards).enhance(1.4)).enhance(1.1)   # so they still read as boards at that size
    grain = retail.crop(GRAIN).convert("RGB")
    bw, bh, gw, gh = boards.width, boards.height, grain.width, grain.height
    src, bp, gp = chest.load(), boards.load(), grain.load()
    out = Image.new("RGBA", (w, h)); dst = out.load()
    def is_metal(p): return max(p[:3]) - min(p[:3]) < 44
    def is_trim(p): return p[1] > 0.62 * p[0] and max(p[:3]) > 200         # the chest's bright yellow edging
    wood = [luma(src[x, y]) for y in range(h) for x in range(w) if not is_metal(src[x, y]) and not is_trim(src[x, y])]
    ref = sum(wood) / len(wood)
    def mirror(i, n):
        i %= 2 * n
        return 2 * n - 1 - i if i >= n else i
    for y in range(h):
        for x in range(w):
            p = src[x, y]
            if is_metal(p):                      # the latch, hinges and feet
                dst[x, y] = p
                continue
            trim = is_trim(p)
            c = gp[mirror(x, gw), mirror(y, gh)] if trim else bp[mirror(x, bw), mirror(y, bh)]
            s = 1.0 if trim else max(0.78, min(1.12, 1.0 + 0.3 * (luma(p) / ref - 1.0)))   # a little of the chest's shading, not its oval
            dst[x, y] = tuple(min(255, int(v * s)) for v in c) + (p[3],)
    return out

def read_vertices(sh):
    """-> [(position, uv, normal bytes)] of a shape, and its triangles"""
    v = []
    for k in range(sh.vsize // sh.stride):
        o = k * sh.stride
        v.append((sh.points[k], struct.unpack_from("<2f", sh.vbuf, o + 12), sh.vbuf[o + 20:o + 23]))
    n = sh.isize // (2 if sh.ifmt == 0x1403 else 1)
    idx = struct.unpack(f"<{n}{'H' if sh.ifmt == 0x1403 else 'B'}", sh.ibuf)
    return v, [idx[i:i + 3] for i in range(0, n, 3)]

def islands(v, tris):
    """-> a root per vertex: joined by a triangle or by standing at the same place"""
    root = list(range(len(v)))
    def find(a):
        while root[a] != a:
            root[a] = root[root[a]]; a = root[a]
        return a
    for t in tris:
        root[find(t[0])] = find(t[1]); root[find(t[1])] = find(t[2])
    seen = {}
    for i, p in enumerate(v):
        k = tuple(round(c, 2) for c in p[0])
        if k in seen: root[find(i)] = find(seen[k])
        else: seen[k] = i
    return [find(i) for i in range(len(v))]

def split(v, tris):
    """-> body triangles, lid triangles: lists of three (position, uv, normal)"""
    roots = islands(v, tris)
    count = {}
    for r in roots: count[r] = count.get(r, 0) + 1
    shell = max(count, key=count.get)
    latch = next(r for r in count if r != shell and all(abs(v[i][0][0]) < 3 for i in range(len(v)) if roots[i] == r))
    body, lid = [], []
    def cut(a, b):
        t = (LID_Y - a[0][1]) / (b[0][1] - a[0][1])
        mix = lambda p, q: tuple(x + (y - x) * t for x, y in zip(p, q))
        return (mix(a[0], b[0]), mix(a[1], b[1]), a[2])
    for t in tris:
        tri = [v[i] for i in t]
        r = roots[t[0]]
        if r == latch: lid.append(tri); continue
        if r != shell: body.append(tri); continue
        up = [p[0][1] > LID_Y for p in tri]
        if all(up): lid.append(tri); continue
        if not any(up): body.append(tri); continue
        above, below = [], []                # one corner on one side: a triangle there and a quad on the other
        for k in range(3):
            p, q = tri[k], tri[(k + 1) % 3]
            (above if up[k] else below).append(p)
            if up[k] != up[(k + 1) % 3]:
                c = cut(p, q)
                above.append(c); below.append(c)
        for poly, out in ((above, lid), (below, body)):
            for k in range(1, len(poly) - 1): out.append([poly[0], poly[k], poly[k + 1]])
    return body, lid

def inside(uv):
    """the two faces that close the chest: body's top, the lid's underside"""
    x, z0, z1, y = 26.8, -11.2, 11.2, LID_Y
    up, down = bytes((0, 127, 0)), bytes((0, 0x81, 0))
    def v(px, pz, n): return ((px, y, pz), uv, n)
    a, b, c, d = (-x, z0), (-x, z1), (x, z1), (x, z0)
    top = [[v(*a, up), v(*b, up), v(*c, up)], [v(*a, up), v(*c, up), v(*d, up)]]
    under = [[v(*a, down), v(*c, down), v(*b, down)], [v(*a, down), v(*d, down), v(*c, down)]]
    return top, under

def chest_parts():
    """the chest's triangles, in model space, BACK applied: body, lid"""
    trunk = bp.shapes(rom_file(f"Item/Model/{CHEST}.bcres"))[0]
    v, tris = read_vertices(trunk)
    body, lid = split(v, tris)
    u = ((INSIDE[0] + INSIDE[2]) / 2 / 128, 1 - (INSIDE[1] + INSIDE[3]) / 2 / 64)
    top, under = inside(u)
    move = lambda part: [[((p[0], p[1], p[2] - BACK), uv, n) for p, uv, n in t] for t in part]
    return move(body + top), move(lid + under)

def pack(body, lid, hinge):
    """-> vertex buffer, index buffer (u16), model-space points"""
    vb, ib, pts, seen = bytearray(), [], [], {}
    for bone, part in ((0, body), (1, lid)):
        for tri in part:
            for p, uv, n in tri:
                key = (bone, p, uv, n)
                if key not in seen:
                    seen[key] = len(pts)
                    local = p if not bone else tuple(p[i] - hinge[i] for i in range(3))
                    vb += struct.pack("<3f2f", *local, *uv) + n + bytes((bone,))
                    pts.append(p)
                ib.append(seen[key])
    return bytes(vb), struct.pack(f"<{len(ib)}H", *ib), pts

def set_bone(d, hinge):
    """ck_j to the hinge: rest position, its local and inverse matrices"""
    rd = cm.R(bytes(d))
    bone = dict(rd.dict(rd.rel(rd.rel(rd.sections()[0][0][1] + 0xe0) + 0x1c)))["ck_j"]
    struct.pack_into("<3f", d, bone + 0x38, *hinge)
    for i in range(3):
        struct.pack_into("<f", d, bone + 0x44 + (i * 4 + 3) * 4, hinge[i])
        struct.pack_into("<f", d, bone + 0xa4 + (i * 4 + 3) * 4, -hinge[i])

def set_curve(d):
    """the lid's curve, two hermite keys of four floats: frame, value, slopes"""
    rd = cm.R(bytes(d))
    anim = rd.sections()[9][0][1]
    _, element = rd.dict(rd.rel(anim + 0x1c))[0]
    field = element + 0xc + 4 * 3             # rotation x
    curve = field + rd.u32(field)
    seg = curve + 0x14 + rd.u32(curve + 0x14)
    assert rd.u32(curve + 0x10) == 1 and rd.u32(seg + 8) == 8 and rd.u32(seg + 12) == 2
    for k in range(2):
        o = seg + 0x14 + 16 * k
        f, v, a, b = struct.unpack_from("<4f", d, o)
        struct.pack_into("<4f", d, o, f, v * OPEN, a * OPEN, b * OPEN)

def main():
    trunk = rom_file(f"Item/Model/{CHEST}.bcres")
    retail = picture(rom_file(RETAIL))
    art = repaint(picture(trunk), retail)
    os.makedirs(ART, exist_ok=True)
    art.save(f"{ART}/sell_box.png")
    small = art.resize((128, 64), Image.LANCZOS)              # the template's texture size: the same picture, UVs are 0..1
    for y in range(INSIDE[1], INSIDE[3]):
        for x in range(INSIDE[0], INSIDE[2]): small.putpixel((x, y), INSIDE_COLOUR)
    template = rom_file(f"Item/Model/{BONES}.bcres")
    body, lid = chest_parts()
    hinge = (0.0, LID_Y, -11.2 - BACK)
    vbuf, ibuf, points = pack(body, lid, hinge)
    print("vertices", len(points), "triangles", len(ibuf) // 6)
    base = bp.shapes(template)[0]
    assert base.ifmt == 0x1403 and base.stride == 24
    base.vbuf, base.ibuf, base.points = vbuf, ibuf, points
    base.vsize, base.isize = len(vbuf), len(ibuf)
    d = bytearray(bp.build(template, base, None, None, None, 1.0, (0.0, 0.0, 0.0)))
    name, _, w, h, _, fmt, dat, size = cgfx.textures(bytes(d))[0]
    assert (w, h) == small.size
    rows = [[small.getpixel((x, y)) for x in range(w)] for y in range(h)]
    d[dat:dat + size] = etc1.encode(rows, w, h, fmt == 13, 2)
    set_bone(d, hinge)
    set_curve(d)
    os.makedirs(OUT, exist_ok=True)
    open(f"{OUT}/model.bcres", "wb").write(d)
    item = dict(id=SLOT, name="sell box", price=0, template=f"{TEMPLATE:#x}", kind=KIND, shop=False, gifts=False, chance=0)
    json.dump(item, open(f"{OUT}/item.json", "w"), indent=1)
    print("wrote", OUT, len(d))

if __name__ == "__main__":
    main()
