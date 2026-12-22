"""Build the low leafy bush: romfs Item/Model/Custom/leafy_bush/ (item.json, model.bcres and s00.bcres .. s22.bcres).

A wide, flat bush the player walks through (native port_bushes.cpp scatters it over the town and rustles it). It is made
the way the game makes its own bushes and trees: cut-out leaf strips laid over each other like shingles, lit from above,
on a dark body. The leaves are the game's (the hibiscus bush's loose leaves in Fg/Bcres/SeasonNN.bcres, texture fg_bush),
painted into strips here, so each of the game's 23 seasons has its own file with that season's leaves; in the seasons whose
own bushes carry snow the leaves have the winter cedar's colours under a blanket of snow. model.bcres is one of them (the loader wants that name).

Template: a flower item's model (build_potted.py): material m_flower draws cut-out (alpha 102 = the leaves of the game's
flowers, 0 = hole), df_m is solid. Units: 1 tile = 32; the piece covers 2 x 2 tiles.
usage: python tools/build_leafbush.py            the files

"""
import json, math, os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_potted as bp, cgfx, cgfx_model as cm, etc1
from PIL import Image, ImageEnhance
u32, rel = cgfx.u32, cgfx.rel
ROOT = bp.ROOT
SEASONS = f"{ROOT}/work/season_fg"            # tools/extract.py ... Fg/Bcres/Season (all 23)
OUT = f"{bp.OUT}/leafy_bush"
SLOT = 1495                                   # item id 0x372A + SLOT
SNOW = (0, 1, 2, 22)                          # the game's bushes have snow in these
RADIUS, HEIGHT = 56.0, 7.4
SHINE = .1
LEAF_BOX = (29, 192, 96, 224)                 # the loose leaves in fg_bush (128 x 256)
T = 64                                        # the leaf strips' and the body's size

def season_texture(k):
    d = open(f"{SEASONS}/Season{k:02d}.bcres", "rb").read()
    for n, _, w, h, _, f, at, size in cgfx.textures(d):
        if n == "fg_bush":
            im = Image.new("RGBA", (w, h))
            im.putdata([tuple(p) for r in cm.decode_texture(d[at:at + size], w, h, f) for p in r])
            return im
    raise KeyError("fg_bush")

def leaf_boxes(im):
    """the separate leaves (or pairs) in LEAF_BOX -> lists of their pixels"""
    x0, y0, x1, y1 = LEAF_BOX
    left = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if im.getpixel((x, y))[3] > 70}
    out = []
    while left:
        todo, part = [left.pop()], []
        while todo:
            x, y = todo.pop(); part.append((x, y))
            for q in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                if q in left: left.remove(q); todo.append(q)
        if len(part) > 40: out.append(sorted(part))
    return sorted(out)

def leaves(im, boxes):
    out = []
    for part in boxes:
        x0, y0 = min(p[0] for p in part), min(p[1] for p in part)
        w, h = max(p[0] for p in part) - x0 + 1, max(p[1] for p in part) - y0 + 1
        if w > 15: continue                    # (a pair)
        leaf = Image.new("RGBA", (w, h))
        for x, y in part: leaf.putpixel((x - x0, y - y0), im.getpixel((x, y))[:3] + (255,))
        out.append(leaf)
    return out

def shade(im, k):
    r = ImageEnhance.Brightness(im.convert("RGB")).enhance(k).convert("RGBA"); r.putalpha(im.getchannel("A")); return r

# the winter cedar's leaves (treeB in Season22), dark to light, and the game's painted snow, edge to middle
CEDAR = [(6, 42, 48), (8, 66, 66), (14, 90, 82), (32, 110, 94), (72, 138, 124)]
SNOW_TONES = [(1.3, (146, 164, 200)), (3.0, (190, 207, 228)), (4.8, (214, 229, 243)), (99, (234, 244, 251))]

def cedar(ls):
    """the leaves in the cedar's colours: each pixel's rank in brightness on its ramp"""
    lum = sorted(sum(p[:3]) for l in ls for p in l.getdata() if p[3])
    import bisect
    def tone(p):
        if not p[3]: return p
        t = bisect.bisect_left(lum, sum(p[:3])) / len(lum) * (len(CEDAR) - 1); i = min(int(t), len(CEDAR) - 2); t -= i
        return tuple(int(a + (b - a) * t) for a, b in zip(CEDAR[i], CEDAR[i + 1])) + (255,)
    out = []
    for l in ls:
        n = Image.new("RGBA", l.size); n.putdata([tone(p) for p in l.getdata()]); out.append(n)
    return out

def snow_strip():
    """128 x 32, wraps in x: the snow blanket's edge, lumps hanging down over the leaves. One mass: the flat stepped
    tones follow its outline only, wider on the lower side, as the game paints it"""
    import numpy as np
    W, H, S, rnd = 2 * T, T // 2, 4, random.Random(5)
    y, x = np.mgrid[0:H * S, 0:W * S]; x = (x + .5) / S; y = (y + .5) / S
    def disc(cx, cy, q): return ((x - cx + W / 2) % W - W / 2) ** 2 + (y - cy) ** 2 < q * q
    snow, at = y < 9.0, 0.0
    while at < W - 4:
        q = rnd.uniform(5.5, 10.0); cx, cy = at + q * .8, rnd.uniform(10.0, 20.0 - q * .3); at += q * 1.5
        snow |= disc(cx, cy, q) | ((np.abs((x - cx + W / 2) % W - W / 2) < q * .96) & (y < cy))   # (solid up to the top)
    for cx, cy, q in ((21, 24.5, 2.7), (66, 25.5, 3.0), (108, 24.0, 2.3)): snow |= disc(cx, cy, q)
    out = np.zeros((H * S, W * S, 3)); out[:] = SNOW_TONES[-1][1]
    for depth, tone in reversed(SNOW_TONES[:-1]):       # what is nearer to the outline than depth takes its tone
        core = snow.copy()
        for k in range(32):
            a = 2 * math.pi * k / 32; q = depth * (.75 + .45 * max(0.0, math.sin(a))) * S
            dy, dx = round(math.sin(a) * q), round(math.cos(a) * q)
            m = np.roll(snow, -dx, axis=1); n = np.zeros_like(m); n[:] = dy < 0     # (above the picture all is snow)
            if dy >= 0: n[:H * S - dy] = m[dy:]
            else: n[-dy:] = m[:dy]
            core &= n
        out[~core] = tone
    im = Image.new("RGBA", (W, H))
    for v in range(H):
        for u in range(W):
            m = snow[v * S:v * S + S, u * S:u * S + S]
            if m.sum() * 2 >= S * S:
                c = out[v * S:v * S + S, u * S:u * S + S][m].mean(axis=0); im.putpixel((u, v), tuple(int(q) for q in c) + (255,))
    return im

def strip(im, ls, y0, rows, rnd):
    """rows [(y, brightness, spacing)], the lowest first: each lies over the one below it, as shingles; wraps in x"""
    for i, (y, k, step) in enumerate(rows):
        n = T // step
        order = list(range(n)); rnd.shuffle(order)
        for j in order:
            leaf = rnd.choice(ls)
            leaf = leaf.transpose(Image.FLIP_LEFT_RIGHT) if rnd.random() < .5 else leaf
            leaf = shade(leaf, k * rnd.uniform(.88, 1.12))
            x = int((j + (i % 2) / 2) * T / n + rnd.uniform(-1, 1)); yy = y0 + y + 13 - leaf.height + rnd.randint(-1, 1)   # (y: where a 13 high leaf starts)
            dark = shade(leaf, .42)
            for dx in (-T, 0, T):
                im.alpha_composite(dark, (x + dx + T, yy + 1)); im.alpha_composite(leaf, (x + dx + T, yy))

def cap(ls, rnd):
    """the top seen from above: leaves pointing outward from the middle, the outer ones first"""
    S = 4                                      # (drawn larger, for smooth turns)
    im = Image.new("RGBA", (T * S, T * S)); c = T * S / 2
    for r, n, k in ((21, 16, .96), (14, 12, 1.02), (8, 7, 1.06), (2, 3, 1.1)):
        for j in rnd.sample(range(n), n):
            a = (j + rnd.uniform(-.25, .25) + r * .13) / n * 2 * math.pi
            leaf = shade(rnd.choice(ls), k * rnd.uniform(.88, 1.14))
            leaf = leaf.resize((leaf.width * S, leaf.height * S), Image.NEAREST)
            m = r + 6.5 - leaf.height / S / 2      # its middle: the tip at r + 6.5, however long it is
            for l, off in ((shade(leaf, .42), S), (leaf, 0)):
                t = l.rotate(math.degrees(a), expand=True, resample=Image.NEAREST)   # (its tip points down at a = 0)
                im.alpha_composite(t, (int(c + math.sin(a) * m * S - t.width / 2),
                                       int(c + math.cos(a) * m * S - t.height / 2) + off))
    small = im.resize((T, T), Image.BOX)
    small.putdata([(p[0], p[1], p[2], 255 if p[3] > 127 else 0) for p in small.getdata()])
    return small

def under(im, dark, light):
    """the shadow the game's trees and bushes carry in their vertices (about .7 on what lies under other leaves), painted:
    from dark at a strip's root to light at its tips"""
    h = im.height
    for y in range(h):
        k = dark + (light - dark) * min(1.0, max(0.0, (y / h - .35) / .5))
        for x in range(im.width):
            p = im.getpixel((x, y)); im.putpixel((x, y), tuple(min(255, int(c * k)) for c in p[:3]) + (p[3],))
    return im

def textures(k, boxes):
    """-> (the leaves, the body). The leaves, 128 x 64. Left the outer skirt's strip over the inner ones', right the cap;
    in winter above the outer skirt's two strips side by side, below the snow's edge"""
    src = season_texture(k); ls = leaves(src, boxes); rnd = random.Random(7)
    s = k in SNOW
    if s: ls = cedar(ls)
    im = Image.new("RGBA", (T * 2, T))
    outer = [(15, .84, 8), (8, .96, 8), (1, 1.0, 8), (-6, 1.0, 8)]
    for q, rows in enumerate((outer, outer if s else [(15, .95, 8), (8, 1.02, 8), (1, 1.06, 8), (-6, 1.06, 8)])):
        big = Image.new("RGBA", (T * 3, T))
        strip(big, ls, 8, rows, rnd)
        half = big.crop((T, 8, 2 * T, 8 + T // 2))
        # no leaf may reach the edge its mesh ends at: its tip would be cut off straight
        assert not any(half.getpixel((x, y))[3] for x in range(T) for y in (T // 2 - 2, T // 2 - 1)), (k, q)
        im.paste(under(half, .66, .98 if q else .92), (q * T, 0) if s else (0, q * T // 2))
    if s:
        im.paste(snow_strip(), (0, T // 2))
        assert not any(im.getpixel((x, T - 1))[3] for x in range(2 * T)), (k, "snow")
    else:
        im.paste(cap(ls, rnd), (T, 0))
        for y in range(T):
            for x in range(T):
                assert not im.getpixel((T + x, y))[3] or math.hypot(x - T / 2 + .5, y - T / 2 + .5) < 30.3, (k, "cap", x, y)
    # the holes take the colour of what is round them (no dark or white rims when the picture is filtered)
    def fill(box, rgb):
        for y in range(box[1], box[3]):
            for x in range(box[0], box[2]):
                p = im.getpixel((x, y)); im.putpixel((x, y), p[:3] + (102,) if p[3] > 127 else rgb + (0,))
    px = [p for p in im.crop((0, 0, T, T // 2)).getdata() if p[3]]
    mean = tuple(int(sum(p[c] for p in px) / len(px) * .6) for c in range(3))
    fill((0, 0, 2 * T, T // 2 if s else T), mean)
    if s: fill((0, T // 2, 2 * T, T), SNOW_TONES[0][1])
    body = Image.new("RGBA", (T, T)); body.putdata([tuple(int(c * .6) for c in mean) + (0,)] * (T * T))
    return im, body

def rim(a):
    """the outline is not a plain circle: soft lobes, as a grown bush"""
    return 1 + .045 * math.sin(3 * a + .6) + .035 * math.sin(5 * a + 2.1)
def height(r):
    """flat on top, steep at the edge"""
    return HEIGHT * max(0.0, 1 - (r / RADIUS) ** 3.2)

RINGS = [  # inner radius, outer radius, how far the leaf tips stand off the body, texture tiles round it, segments a tile, half
    (32.5, 57.0, 1.4, 8, 3, 0), (19.0, 44.2, 1.9, 6, 3, 1), (6.7, 31.4, 2.4, 3, 5, 1)]
CAP = 19.0                                     # the cap's radius
SNOW_RINGS = ((14.5, 11.6), (34.7, 9.3), (52.6, 4.2))   # the snow blanket: radius, height
def normal(a, r):
    """outward and up as on the game's bushes, but level in the middle and turning slowly: one vertex that points up
    among tilted ones gets a cone of light (a bright pin)"""
    k = 1.2 * (r / RADIUS) ** 1.5
    return (math.sin(a) * k, .8, math.cos(a) * k)
def leaf_mesh(snow=False):
    vs, ts = [], []
    def band(tiles, per, turn, points):
        """points(q, a) of three rings, inside out: (radius, height, (u 0..1, v 0..1) -> texture)"""
        for t in range(tiles):
            base = len(vs)
            for i in range(per + 1):
                a = 2 * math.pi * (t + i / per) / tiles + turn
                for j in range(3):
                    r, y, uv = points(t, j, i / per)
                    vs.append(((math.sin(a) * r * rim(a), y, math.cos(a) * r * rim(a)), uv, normal(a, r)))
            for i in range(per):
                for j in range(2):
                    a, b, c, d = base + 3 * i + j, base + 3 * i + j + 1, base + 3 * i + j + 3, base + 3 * i + j + 4
                    ts.extend([a, b, d, a, d, c])
    for q, (r0, r1, lift, tiles, per, half) in enumerate(RINGS[:1] if snow else RINGS):
        def leaf(t, j, u):
            r, v = r0 + (r1 - r0) * j / 2, j / 2
            y = .2 if q == 0 and j == 2 else height(r) + lift * (.35 + .65 * v)
            side = t % 2 if snow else 0
            return r, y, ((.008 + u * .984) / 2 + side * .5, 1 - (half * .5 + .008 + v * .484))
        band(tiles, per, q * .7, leaf)
    if snow:
        band(2, 13, .4, lambda t, j, u: (*SNOW_RINGS[j], (.004 + u * .992, 1 - (.5 + (.02, .16, .492)[j]))))
        base, n, (r, y) = len(vs), 14, SNOW_RINGS[0]
        vs.append(((0.0, y + .5, 0.0), (.5, .47), (0.0, 1.0, 0.0)))
        for q, h in ((r * .5, y + .4), (r + 2, y - .5)):
            for i in range(n):
                a = 2 * math.pi * i / n
                vs.append(((math.sin(a) * q * rim(a), h, math.cos(a) * q * rim(a)), (.5, .47), normal(a, q)))
        for i in range(n):
            p, q = base + 1 + i, base + 1 + (i + 1) % n
            ts += [base, p, q, p, p + n, q + n, p, q + n, q]
        return vs, ts
    base, n = len(vs), 12
    vs.append(((0.0, HEIGHT + 3.2, 0.0), (.75, .5), (0.0, 1.0, 0.0)))
    for f, up in ((.62, 3.0), (1.0, 2.6)):
        for i in range(n):
            a, r = 2 * math.pi * i / n, CAP * f
            vs.append(((math.sin(a) * r, height(r) + up, math.cos(a) * r),
                       (.75 + math.sin(a) * .245 * f, .5 - math.cos(a) * .49 * f), normal(a, r)))
    for i in range(n):
        j = (i + 1) % n
        p, q, u, v = base + 1 + i, base + 1 + j, base + 1 + n + i, base + 1 + n + j
        ts += [base, p, q, p, u, v, p, v, q]
    return vs, ts
def body_mesh():
    vs, ts, n, rs = [], [], 14, (0.0, 22.4, 35.8, 44.8)
    for r in rs:
        for i in range(n):
            a = 2 * math.pi * i / n
            y = height(r) - .8 if r < 44 else 0.0      # (it ends well inside the leaf tips)
            vs.append(((math.sin(a) * r * rim(a), y, math.cos(a) * r * rim(a)), (.5, .5), normal(a, r)))
    for q in range(len(rs) - 1):
        for i in range(n):
            a, b, c, d = q * n + i, (q + 1) * n + i, q * n + (i + 1) % n, (q + 1) * n + (i + 1) % n
            ts += ([] if q == 0 else [a, d, c]) + [a, b, d]
    return vs, ts

def write(template, meshes, pictures):
    """meshes / pictures: {material: (vertices, triangles)} / {texture index: image}; the template's DATA, new buffers"""
    d = template
    data = struct.unpack_from("<H", d, 6)[0]
    imag = data + u32(d, data + 4)
    out, body = bytearray(d[:imag]), bytearray(b"IMAG\0\0\0\0")
    def aim(o, target): struct.pack_into("<i", out, o, target - o)
    def place(buf):
        while (imag + len(body)) % 0x80: body.extend(b"\0")
        at = imag + len(body); body.extend(buf); return at
    for s in bp.shapes(d):
        vs, ts = meshes[s.material]
        lo = [min(v[0][i] for v in vs) for i in range(3)]; hi = [max(v[0][i] for v in vs) for i in range(3)]
        c = [(a + b) / 2 for a, b in zip(lo, hi)]; size = [b - a for a, b in zip(lo, hi)]
        scale = max(size) / 2 / 127
        assert s.stride == 16 and [u32(d, a + 4) for a in s.attrs] == [4, 0, 1] and len(vs) < 256
        buf = bytearray()
        for p, uv, n in vs:
            l = math.sqrt(sum(x * x for x in n))
            buf += struct.pack("<2f3b3bxx", *uv, *(max(-127, min(127, round((p[i] - c[i]) / scale))) for i in range(3)),
                               *(round(x / l * 127) for x in n))
        struct.pack_into("<f", out, s.attrs[1] + 0x2c, scale)
        struct.pack_into("<3f", out, s.s + 0x20, *c)
        struct.pack_into("<3f9f3f", out, s.obb + 4, *c, 1, 0, 0, 0, 1, 0, 0, 0, 1, *size)
        struct.pack_into("<I", out, s.fd, 0x1401); struct.pack_into("<I", out, s.fd + 8, len(ts))
        aim(s.fd + 0xc, place(bytes(ts)))
        struct.pack_into("<I", out, s.vb + 0x14, len(buf)); aim(s.vb + 0x18, place(buf))
    # nearly matt, as the game's leaves (a flower item shines); no hashes: the material is then sent whole, never taken
    # for the stock flower's
    m = cgfx.sections(d)[0][0][1]
    for _, o in cgfx.dict_entries(d, rel(d, m + 0xc0)):
        struct.pack_into("<8f", out, o + 0x54, *([SHINE] * 3 + [0.0]) * 2)
        out[o + 0xd4 + 12:o + 0xd4 + 20] = bytes([int(SHINE * 255)] * 3 + [0]) * 2
        for q in range(0x2a0, 0x2d8, 4): struct.pack_into("<I", out, o + q, 0)
    for i, (name, o, w, h, mips, fmt, at, size) in enumerate(cgfx.textures(d)):
        assert (w, h, mips, fmt) == (T, T, 1, 13), name
        im = pictures[i]; w, h = im.size
        raw = etc1.encode([[im.getpixel((x, y)) for x in range(w)] for y in range(h)], w, h, True)
        img = rel(d, o + 0x38)
        struct.pack_into("<II", out, o + 0x18, h, w); struct.pack_into("<III", out, img, h, w, len(raw))
        aim(img + 0xc, place(raw))
    while (imag + len(body)) % 0x80: body.extend(b"\0")
    struct.pack_into("<I", body, 4, len(body))
    out += body
    struct.pack_into("<I", out, 0xc, len(out))
    return bytes(out)

def build(k, boxes):
    leaf, body = textures(k, boxes)
    return write(bp.load("flw_violet_bl"), {"m_flower": leaf_mesh(k in SNOW), "df_m": body_mesh()}, {0: leaf, 1: body})

def main():
    boxes = leaf_boxes(season_texture(6))
    os.makedirs(OUT, exist_ok=True)
    total = 0
    for k in range(23):
        m = build(k, boxes); total += len(m)
        open(f"{OUT}/s{k:02d}.bcres", "wb").write(m)
        if k == 6: open(f"{OUT}/model.bcres", "wb").write(m)
    item = dict(id=SLOT, name="leafy bush", icon="vins_bush", price=400, template="0x2a73", kind=1, table_height=0, walk_over=True,
                shop=False, gifts=False, chance=0, catalog=False)
    json.dump(item, open(f"{OUT}/item.json", "w", newline="\n"), indent=1)
    a, b = leaf_mesh(), body_mesh()
    print(f"leafy bush: item {0x372A + SLOT:#x}, {len(a[0]) + len(b[0])} vertices, {(len(a[1]) + len(b[1])) // 3} triangles,"
          f" {len(boxes)} leaf shapes; 24 files, {total / 1024:.0f} KB")

if __name__ == "__main__":
    main()
