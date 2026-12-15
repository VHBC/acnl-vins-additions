"""Generator for the debug-menu ("vmenu") art.  Run:  python make_vmenu.py
Writes every PNG into the parent folder (icons/ for the round buttons), plus two self-check
sheets next to this script (_contact.png, _pieces.png).  Everything is drawn 4x supersampled
and reduced with premultiplied alpha; transparent pixels get their colour bled outwards so
bilinear filtering in game shows no dark fringe.  Recolour by editing the constants below.
"""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ICON_DIR = os.path.join(OUT, 'icons')
FONT = 'C:/Windows/Fonts/seguisb.ttf'   # mockup text only
SS = 4                                   # supersampling

CREAM = (255, 249, 228); EDGE = (214, 176, 150); INK = (88, 54, 28); SOFT = (150, 110, 70)
LEAF_T = (136, 210, 98); LEAF_B = (74, 170, 72); LEAF_D = (62, 146, 64); LEAF = (104, 190, 84)
LEAF_RIM = (226, 246, 198)
WHITE = (255, 255, 255)
Blur = ImageFilter.GaussianBlur


# ---------------------------------------------------------------- helpers
def mix(a, b, t):
    return tuple(int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3))


def vgrad(w, h, top, bot, y0=0, y1=None):
    y1 = h if y1 is None else y1
    t = np.clip((np.arange(h) - y0) / max(1.0, (y1 - y0 - 1)), 0, 1)[:, None, None]
    a = np.array(top, np.float32)[None, None, :] * (1 - t) + np.array(bot, np.float32)[None, None, :] * t
    return Image.fromarray(np.repeat(a, w, axis=1).round().astype(np.uint8), 'RGB')


def lgrad(w, h, a_top, a_bot, y0=0, y1=None):
    y1 = h if y1 is None else y1
    t = np.clip((np.arange(h) - y0) / max(1.0, (y1 - y0 - 1)), 0, 1)[:, None]
    a = (a_top * (1 - t) + a_bot * t) * 255
    return Image.fromarray(np.repeat(a, w, axis=1).round().astype(np.uint8), 'L')


def solid(col, mask):
    im = Image.new('RGBA', mask.size, tuple(col) + (0,)); im.putalpha(mask); return im


def layer(rgb, mask):
    im = rgb.convert('RGBA'); im.putalpha(mask); return im


def over(a, b):
    return Image.alpha_composite(a, b)


def amul(mask, a):
    return mask.point(lambda v: int(v * a))


def rs(im, size):
    """Resize RGBA with premultiplied alpha."""
    a = np.asarray(im.convert('RGBA')).astype(np.float32)
    a[..., :3] *= a[..., 3:4] / 255
    r = np.asarray(Image.fromarray(a.round().astype(np.uint8), 'RGBA').resize(size, Image.LANCZOS)).astype(np.float32)
    al = np.maximum(r[..., 3:4], 1)
    r[..., :3] = np.clip(r[..., :3] * 255 / al, 0, 255)
    return Image.fromarray(r.round().astype(np.uint8), 'RGBA')


def bleed(im):
    """Give fully transparent pixels the colour of the nearest visible ones."""
    a = np.asarray(im).astype(np.float32)
    need = a[..., 3] == 0
    if not need.any():
        return im
    pm = a.copy(); pm[..., :3] *= pm[..., 3:4] / 255
    pmi = Image.fromarray(pm.round().astype(np.uint8), 'RGBA')
    out = a.copy()
    for rad in (1.5, 4, 10, 30):
        b = np.asarray(pmi.filter(Blur(rad))).astype(np.float32)
        ok = need & (b[..., 3] >= 2)
        out[ok, :3] = np.clip(b[ok, :3] * 255 / b[ok, 3:4], 0, 255)
        need &= ~ok
    if need.any():
        vis = a[..., 3] > 0
        out[need, :3] = a[vis][:, :3].mean(axis=0) if vis.any() else 0
    return Image.fromarray(out.round().astype(np.uint8), 'RGBA')


def finish(big, size, path):
    im = bleed(rs(big, size))
    im.save(path)
    return im


def rrmask(w, h, inset=0, r=1e9, box=None):
    im = Image.new('L', (int(w * SS), int(h * SS)), 0)
    x0, y0, x1, y1 = box or (inset, inset, w - inset, h - inset)
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    ImageDraw.Draw(im).rounded_rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], radius=r * SS, fill=255)
    return im


def dilate(mask, px):
    """Round dilation of an SS-scale mask by about px (1x units)."""
    s = px / 0.86 * SS
    return mask.filter(Blur(s)).point(lambda v: 255 if v > 50 else 0).filter(Blur(SS * 0.35))


class Pic:
    """A white-on-black pictogram mask in n x n units, drawn at SS scale. f=0 cuts."""
    def __init__(s, n=128):
        s.n = n; s.k = SS; s.im = Image.new('L', (n * SS, n * SS), 0); s.d = ImageDraw.Draw(s.im)

    def ell(s, cx, cy, rx, ry=None, f=255):
        ry = rx if ry is None else ry
        s.d.ellipse([(cx - rx) * s.k, (cy - ry) * s.k, (cx + rx) * s.k, (cy + ry) * s.k], fill=f)

    def rr(s, x0, y0, x1, y1, r, f=255):
        s.d.rounded_rectangle([x0 * s.k, y0 * s.k, x1 * s.k, y1 * s.k], radius=r * s.k, fill=f)

    def line(s, pts, w, f=255):
        s.d.line([(x * s.k, y * s.k) for x, y in pts], fill=f, width=int(round(w * s.k)), joint='curve')
        for x, y in pts:
            s.ell(x, y, w / 2, f=f)

    def poly(s, pts, f=255, rnd=0):
        s.d.polygon([(x * s.k, y * s.k) for x, y in pts], fill=f)
        if rnd:
            s.line(list(pts) + [pts[0]], rnd, f)

    def curve(s, p0, p1, p2, w, f=255, n=24):
        pts = []
        for i in range(n + 1):
            t = i / n
            pts.append(((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * p1[0] + t * t * p2[0],
                        (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * p1[1] + t * t * p2[1]))
        s.line(pts, w, f)

    def arc(s, cx, cy, r, a0, a1, w, f=255, n=32):
        pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        s.line(pts, w, f)

    def pie(s, cx, cy, rx, ry, a0, a1, f=255):
        s.d.pieslice([(cx - rx) * s.k, (cy - ry) * s.k, (cx + rx) * s.k, (cy + ry) * s.k], a0, a1, fill=f)


def star(cx, cy, R, r, n=5):
    return [(cx + (R if i % 2 == 0 else r) * math.cos(math.radians(i * 180 / n - 90)),
             cy + (R if i % 2 == 0 else r) * math.sin(math.radians(i * 180 / n - 90))) for i in range(2 * n)]


def sparkle(cx, cy, R, k=0.34):
    return star(cx, cy, R, R * k, 4)


def heart(cx, cy, s):
    return [(cx + s * 16 * math.sin(t) ** 3,
             cy - s * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)))
            for t in np.linspace(0, 2 * math.pi, 72)]


def mirror(pts):
    return [(128 - x, y) for x, y in pts]


# ---------------------------------------------------------------- pictograms (128 units, centre 64,64)
def p_item_giver(p):
    p.poly([(63, 45), (42, 31), (40, 49)], rnd=7); p.poly([(65, 45), (86, 31), (88, 49)], rnd=7)
    p.rr(30, 52, 98, 66, 4); p.rr(35, 66, 93, 100, 4)
    p.line([(35, 67.5), (93, 67.5)], 2.5, 0)
    p.rr(58, 52, 70, 101, 0, 0)
    p.ell(64, 46, 7, 6)


def p_catalog(p):
    L = [(24, 42), (58, 50), (58, 96), (24, 88)]
    p.poly(L, rnd=5); p.poly(mirror(L), rnd=5)
    for a, b in (((32, 57), (51, 61)), ((32, 72), (51, 76))):
        p.line([a, b], 5, 0); p.line(mirror([a, b]), 5, 0)


def p_search(p):
    p.line([(77, 75), (94, 92)], 14)
    p.ell(56, 54, 27); p.ell(56, 54, 16, f=0)


def p_bells(p):
    p.ell(64, 80, 30, 24)
    p.poly([(52, 62), (76, 62), (72, 46), (56, 46)])
    p.poly([(50, 46), (78, 46), (86, 29), (73, 35), (64, 28), (55, 35), (42, 29)], rnd=4)
    p.line([(51, 50), (77, 50)], 4, 0)
    p.poly(star(64, 80, 15, 7), 0)


def p_looks(p):
    p.rr(56, 80, 72, 108, 6)
    p.ell(64, 52, 29, 30)
    p.line([(52, 85.5), (76, 85.5)], 3.5, 0)
    p.ell(53, 47, 4.5, 6.5, 0); p.ell(75, 47, 4.5, 6.5, 0)
    p.arc(64, 53, 15, 35, 145, 4.5, 0)


def p_speed(p):
    shoe = [(46, 50), (60, 50), (66, 60), (82, 68), (97, 72), (103, 82), (103, 89), (44, 89), (44, 60)]
    p.poly(shoe, rnd=6)
    p.line([(41, 81), (106, 81)], 3.5, 0)
    p.line([(64, 67), (70, 59)], 3.5, 0); p.line([(74, 72), (80, 64)], 3.5, 0)
    p.line([(22, 56), (32, 56)], 6); p.line([(16, 70), (32, 70)], 6); p.line([(24, 84), (32, 84)], 6)


def p_toggles(p):
    p.rr(22, 42, 106, 86, 22)
    p.ell(84, 64, 15, f=0)


def p_friendship(p):
    p.ell(44, 68, 23)
    p.ell(36, 65, 3.5, 5, 0); p.ell(51, 65, 3.5, 5, 0); p.arc(43.5, 68, 10, 30, 150, 4, 0)
    p.ell(86, 60, 26.5, f=0); p.ell(86, 60, 22)
    p.ell(78, 56, 3.5, 5, 0); p.ell(94, 56, 3.5, 5, 0); p.arc(86, 60, 11, 30, 150, 4, 0)


def p_residents(p):
    p.rr(80, 28, 92, 50, 2)
    p.poly([(64, 26), (104, 62), (24, 62)], rnd=6)
    p.rr(33, 58, 95, 100, 5)
    p.ell(64, 71, 9, f=0)
    p.ell(64, 102, 15, 19, f=0)


def p_custom(p):
    p.line([(58, 58), (22, 84), (94, 84), (58, 58)], 8)
    p.line([(58, 58), (58, 50)], 7)
    p.arc(58, 42, 8, 90, -160, 7)
    p.poly(sparkle(92, 38, 18), rnd=2)


def p_balloon(p):
    p.ell(64, 44, 23, 26)
    p.poly([(64, 68), (58, 77), (70, 77)], rnd=2)
    p.line([(64, 77), (64, 87)], 4.5)
    p.rr(50, 86, 78, 108, 3)
    p.rr(61, 85, 67, 109, 0, f=0)
    p.arc(64, 44, 15, 195, 250, 5, f=0)


def p_ui_test(p):
    p.line([(40, 90), (76, 52)], 17)
    p.ell(79, 48, 21)
    p.line([(82, 45), (104, 22)], 14, f=0)
    p.ell(40, 90, 4.5, f=0)


def p_sell_box(p):
    p.ell(64, 44, 18); p.poly(star(64, 44, 10.5, 5), 0)
    p.rr(34, 68, 94, 102, 5)
    p.line([(35, 70), (22, 58)], 8); p.line([(93, 70), (106, 58)], 8)
    p.line([(52, 82), (76, 82)], 5.5, 0)


def p_tour_sounds(p):
    C = (52, 52)
    p.curve((44, 104), (42, 78), C, 9.5)
    p.curve(C, (36, 40), (20, 58), 9.5); p.curve(C, (38, 26), (24, 34), 9.5)
    p.curve(C, (66, 26), (80, 34), 9.5); p.curve(C, (70, 40), (84, 58), 9.5)
    p.ell(86, 94, 9, 7); p.line([(92.5, 94), (92.5, 70)], 5); p.line([(92.5, 70), (103, 76)], 5.5)


def p_waterfall(p):
    p.rr(34, 26, 94, 39, 6)
    p.poly([(45, 38), (83, 38), (88, 92), (40, 92)])
    p.line([(56, 48), (54, 80)], 5.5, 0); p.line([(71, 52), (73, 84)], 5.5, 0)
    for x, y, r in ((36, 92, 9), (50, 96, 11), (64, 98, 11), (78, 96, 11), (92, 92, 9)):
        p.ell(x, y, r)


def p_cave_sounds(p):
    p.pie(64, 94, 38, 56, 180, 360)
    p.pie(60, 95, 23, 37, 180, 360, f=0)
    p.ell(55, 85, 7.5, 6); p.line([(60.5, 85), (60.5, 67)], 4.5); p.line([(60.5, 67), (69, 72)], 5)


def p_villager_chat(p):
    p.rr(20, 28, 82, 68, 16); p.poly([(30, 62), (28, 82), (48, 66)])
    p.rr(42, 54, 110, 100, 20, f=0)
    p.rr(46, 58, 106, 96, 16); p.poly([(82, 90), (92, 106), (96, 88)])
    for x in (62, 76, 90):
        p.ell(x, 77, 5, f=0)


def p_cyrus(p):
    p.rr(34, 32, 47, 102, 5); p.rr(34, 64, 90, 77, 5); p.rr(77, 70, 90, 102, 5)
    p.poly(sparkle(80, 40, 19), rnd=2)


def p_relationships(p):
    p.poly(heart(64, 60, 2.05), rnd=2)


def p_items_letters(p):
    p.rr(24, 38, 104, 92, 7)
    p.line([(27, 42), (64, 70), (101, 42)], 4.5, f=0)


def p_stats(p):
    # (added 2026-11-20 for the Statistics page, in the set's style) three bars rising on a base line
    p.rr(28, 70, 46, 98, 4); p.rr(55, 52, 73, 98, 4); p.rr(82, 32, 100, 98, 4)
    p.rr(22, 98, 106, 105, 3)


#        name            pictogram         colour           scale  dy
ICONS = [
    ('item_giver',    p_item_giver,    (228, 76, 82),   0.96, 0),
    ('catalog',       p_catalog,       (44, 178, 170),  1.0, -4),
    ('search',        p_search,        (74, 144, 236),  1.0, 2),
    ('bells',         p_bells,         (242, 190, 44),  0.96, -1),
    ('looks',         p_looks,         (240, 116, 176), 0.94, 0),
    ('speed',         p_speed,         (112, 122, 232), 0.96, -4),
    ('toggles',       p_toggles,       (104, 192, 84),  1.0, 0),
    ('friendship',    p_friendship,    (248, 134, 110), 0.98, 0),
    ('residents',     p_residents,     (242, 150, 50),  0.96, -1),
    ('custom',        p_custom,        (164, 120, 228), 1.0, 6),
    ('balloon',       p_balloon,       (240, 104, 64),  0.96, 0),
    ('ui_test',       p_ui_test,       (124, 142, 172), 1.0, 3),
    ('sell_box',      p_sell_box,      (190, 138, 88),  0.98, 0),
    ('tour_sounds',   p_tour_sounds,   (156, 198, 56),  0.94, -2),
    ('waterfall',     p_waterfall,     (56, 184, 232),  0.96, -2),
    ('cave_sounds',   p_cave_sounds,   (76, 126, 142),  1.0, -2),
    ('villager_chat', p_villager_chat, (64, 196, 142),  0.95, -2),
    ('cyrus',         p_cyrus,         (200, 112, 216), 0.98, -3),
    ('relationships', p_relationships, (238, 92, 130),  1.0, 2),
    ('items_letters', p_items_letters, (244, 150, 190), 1.0, 0),
    ('stats',         p_stats,         (66, 96, 176),   0.96, -2),
]


# ---------------------------------------------------------------- the glossy round button
def button(col, pic=None, n=128, scale=1.0, dy=0):
    N = n * SS; u = N / 128.0; c = N / 2

    def circ(r, oy=0):
        m = Image.new('L', (N, N), 0)
        ImageDraw.Draw(m).ellipse([c - r, c - r + oy, c + r, c + r + oy], fill=255)
        return m

    img = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    img = over(img, solid((96, 62, 30), amul(circ(59 * u, 2.5 * u).filter(Blur(1.6 * u)), 0.30)))
    img = over(img, layer(vgrad(N, N, (255, 255, 250), (250, 240, 218)), circ(60 * u)))
    inner = circ(54 * u)
    img = over(img, layer(vgrad(N, N, mix(col, WHITE, 0.30), mix(col, (0, 0, 0), 0.12), c - 54 * u, c + 54 * u), inner))
    ring = ImageChops.subtract(inner, circ(51.5 * u))
    img = over(img, solid(mix(col, (0, 0, 0), 0.3), amul(ring, 0.22)))
    g = Image.new('L', (N, N), 0)
    ImageDraw.Draw(g).ellipse([c - 43 * u, c - 50 * u, c + 43 * u, c + 8 * u], fill=255)
    g = ImageChops.multiply(ImageChops.multiply(g, inner), lgrad(N, N, 0.34, 0.06, c - 50 * u, c + 8 * u))
    img = over(img, solid(WHITE, g))
    if pic is not None:
        m = pic.im
        if scale != 1.0 or dy:
            sw = int(round(N * scale)); m2 = Image.new('L', (N, N), 0)
            m2.paste(m.resize((sw, sw), Image.LANCZOS), ((N - sw) // 2, (N - sw) // 2 + int(round(dy * u))))
            m = m2
        sh = ImageChops.multiply(ImageChops.offset(m, 0, int(round(3.5 * u))), inner).filter(Blur(0.8 * u))
        img = over(img, solid(mix(col, (40, 10, 30), 0.5), amul(sh, 0.6)))
        img = over(img, layer(vgrad(N, N, WHITE, mix(WHITE, col, 0.16), c - 40 * u, c + 44 * u), m))
    return img


def make_icons():
    os.makedirs(ICON_DIR, exist_ok=True)
    out = {}
    for name, fn, col, sc, dy in ICONS:
        p = Pic(128); fn(p)
        out[name] = finish(button(col, p, 128, sc, dy), (128, 128), os.path.join(ICON_DIR, name + '.png'))
    return out


# ---------------------------------------------------------------- UI pieces
def pill(w, h, r, edge, top, bot, ew=2.5, rim=None, rim_w=3.5, gloss=0.0, inset=0):
    W, H = w * SS, h * SS
    img = solid(edge, rrmask(w, h, inset, r))
    i1 = inset + ew
    if rim:
        img = over(img, solid(rim, rrmask(w, h, i1, r - ew)))
        i1 += rim_w
    img = over(img, layer(vgrad(W, H, top, bot, int(i1 * SS), int((h - i1) * SS)), rrmask(w, h, i1, r - (i1 - inset))))
    if gloss:
        g = rrmask(w, h, box=(i1 + 3, i1 + 2, w - i1 - 3, h * 0.5), r=h)
        g = ImageChops.multiply(g, lgrad(W, H, gloss, gloss * 0.2, int(i1 * SS), int(h * 0.5 * SS)))
        img = over(img, solid(WHITE, g))
    return img


def make_card():
    w = h = 96
    img = solid(EDGE, rrmask(w, h, 0, 30))
    inner = rrmask(w, h, 5.5, 24.5)
    img = over(img, solid(CREAM, inner))
    core = rrmask(w, h, 9, 21).filter(Blur(5 * SS))
    shade = ImageChops.multiply(inner, ImageChops.invert(core))
    img = over(img, solid((232, 204, 164), amul(shade, 0.5)))
    return finish(img, (w, h), os.path.join(OUT, 'card.png'))


def make_shadow():
    m = rrmask(96, 96, box=(12, 12, 84, 84), r=20).filter(Blur(4.5 * SS))
    return finish(solid((64, 40, 22), amul(m, 0.42)), (96, 96), os.path.join(OUT, 'shadow.png'))


def make_tag():
    return finish(pill(128, 64, 32, LEAF_D, LEAF_T, LEAF_B, rim=LEAF_RIM, gloss=0.30), (128, 64), os.path.join(OUT, 'tag.png'))


def make_tabs():
    on = finish(pill(96, 64, 32, LEAF_D, LEAF_T, LEAF_B, rim=LEAF_RIM, gloss=0.30), (96, 64), os.path.join(OUT, 'tab_on.png'))
    off = finish(pill(96, 64, 32, (158, 204, 128), (244, 249, 226), (228, 240, 204), ew=3.5), (96, 64), os.path.join(OUT, 'tab_off.png'))
    return on, off


def make_row_sel():
    img = pill(96, 64, 24, (242, 202, 92), (255, 244, 184), (255, 232, 140), ew=3, rim=(255, 250, 214), rim_w=2.5)
    return finish(img, (96, 64), os.path.join(OUT, 'row_sel.png'))


def make_switch(on):
    w, h = 128, 64; W, H = w * SS, h * SS
    if on:
        img = pill(w, h, 32, LEAF_D, (76, 164, 70), (124, 204, 94), ew=3, inset=2)
        mk = Image.new('L', (W, H), 0)
        ImageDraw.Draw(mk).rounded_rectangle([32 * SS, 21 * SS, 39 * SS, 43 * SS], radius=3.5 * SS, fill=255)
        img = over(img, solid((244, 255, 232), amul(mk, 0.9)))
        cx = 96
    else:
        img = pill(w, h, 32, (168, 150, 126), (194, 180, 156), (220, 208, 186), ew=3, inset=2)
        mk = Image.new('L', (W, H), 0); d = ImageDraw.Draw(mk)
        d.ellipse([84 * SS, 21 * SS, 106 * SS, 43 * SS], fill=255); d.ellipse([89.5 * SS, 26.5 * SS, 100.5 * SS, 37.5 * SS], fill=0)
        img = over(img, solid((250, 244, 230), amul(mk, 0.9)))
        cx = 32

    def circ(r, oy=0):
        m = Image.new('L', (W, H), 0)
        ImageDraw.Draw(m).ellipse([(cx - r) * SS, (32 - r + oy) * SS, (cx + r) * SS, (32 + r + oy) * SS], fill=255)
        return m
    img = over(img, solid((50, 34, 16), amul(circ(25.5, 2.5).filter(Blur(2 * SS)), 0.40)))
    img = over(img, solid((196, 164, 126), circ(26)))
    img = over(img, layer(vgrad(W, H, (255, 255, 250), (244, 232, 206), 8 * SS, 56 * SS), circ(24)))
    return finish(img, (w, h), os.path.join(OUT, 'switch_on.png' if on else 'switch_off.png'))


def make_scroll():
    tr = pill(32, 96, 16, (208, 184, 150), (226, 208, 180), (234, 218, 192), ew=4)
    tr = finish(tr, (32, 96), os.path.join(OUT, 'scroll_track.png'))
    kn = finish(button(LEAF, None, 48), (48, 48), os.path.join(OUT, 'scroll_knob.png'))
    return tr, kn


def make_divider():
    W, H = 64 * SS, 8 * SS
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    for i in range(4):
        cx = (8 + 16 * i) * SS
        d.ellipse([cx - 3 * SS, H / 2 - 3 * SS, cx + 3 * SS, H / 2 + 3 * SS], fill=255)
    return finish(solid(EDGE, amul(m, 0.85)), (64, 8), os.path.join(OUT, 'divider.png'))


def make_pointer():
    """White glove pointing right, leaf-green cuff. Fingertip at about (61,27) of 64."""
    N = 64 * SS
    p = Pic(64)
    p.rr(7, 22, 34, 54, 10)                    # palm
    p.line([(26, 27), (52, 27)], 13)           # index finger
    p.line([(15, 24), (25, 13)], 11)           # thumb
    p.rr(26, 34, 43, 54, 8)                    # curled fingers
    hand = p.im.copy()
    c = Pic(64); c.rr(3, 25, 11, 51, 3.5)      # cuff
    allm = ImageChops.lighter(hand, c.im)
    outl = dilate(allm, 2.8)
    img = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    img = over(img, solid((70, 44, 20), amul(ImageChops.offset(outl, int(1.2 * SS), int(2.2 * SS)).filter(Blur(1.5 * SS)), 0.30)))
    img = over(img, solid((112, 72, 38), outl))
    img = over(img, layer(vgrad(N, N, LEAF_T, LEAF_B, 25 * SS, 51 * SS), c.im))
    img = over(img, layer(vgrad(N, N, (255, 255, 252), (240, 228, 206), 10 * SS, 56 * SS), hand))
    k = Pic(64)
    k.line([(29, 33.8), (43.5, 33.8)], 2.2); k.line([(34, 40.6), (43.5, 40.6)], 2.2); k.line([(34, 47.4), (43.5, 47.4)], 2.2)
    k.line([(10.5, 25), (10.5, 51)], 2.2)
    img = over(img, solid((112, 72, 38), ImageChops.multiply(k.im, allm)))
    return finish(img, (64, 64), os.path.join(OUT, 'pointer.png'))


def make_pointer_arrow():
    """Alternative pointer: a glossy leaf-green rounded arrow."""
    N = 64 * SS
    p = Pic(64); p.poly([(21, 17), (47, 32), (21, 47)], rnd=10)
    m = p.im; outl = dilate(m, 2.6); rim = dilate(m, 0.2)
    img = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    img = over(img, solid((70, 44, 20), amul(ImageChops.offset(outl, int(1.0 * SS), int(2.2 * SS)).filter(Blur(1.5 * SS)), 0.30)))
    img = over(img, solid((255, 252, 240), outl))
    img = over(img, layer(vgrad(N, N, LEAF_T, LEAF_B, 12 * SS, 52 * SS), rim))
    g = ImageChops.multiply(m, lgrad(N, N, 0.35, 0.0, 12 * SS, 34 * SS))
    img = over(img, solid(WHITE, g))
    return finish(img, (64, 64), os.path.join(OUT, 'pointer_arrow.png'))


# ---------------------------------------------------------------- mockups
def slice9(src, W, H, capx, capy, k=1.0):
    """Stretch a 9-slice (or 3-slice: give 0 for the unused cap) source to W x H. k scales the caps."""
    if k != 1.0:
        src = rs(src, (max(1, round(src.width * k)), max(1, round(src.height * k))))
        capx = round(capx * k); capy = round(capy * k)
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    xs = [0, capx, src.width - capx, src.width]; xd = [0, capx, W - capx, W]
    ys = [0, capy, src.height - capy, src.height]; yd = [0, capy, H - capy, H]
    for i in range(3):
        for j in range(3):
            sw, sh = xs[i + 1] - xs[i], ys[j + 1] - ys[j]; dw, dh = xd[i + 1] - xd[i], yd[j + 1] - yd[j]
            if sw <= 0 or sh <= 0 or dw <= 0 or dh <= 0:
                continue
            t = src.crop((xs[i], ys[j], xs[i + 1], ys[j + 1]))
            if (sw, sh) != (dw, dh):
                t = t.resize((dw, dh), Image.BILINEAR)
            out.paste(t, (xd[i], yd[j]))
    return out


def background(W, H):
    rng = np.random.default_rng(11)
    small = Image.fromarray((rng.random((7, 9)) * 255).astype(np.uint8), 'L').resize((W, H), Image.BICUBIC).filter(Blur(40))
    t = np.asarray(small, np.float32)[..., None] / 255
    arr = np.array([112, 150, 108], np.float32) * (1 - t) + np.array([160, 190, 142], np.float32) * t
    return Image.fromarray(arr.astype(np.uint8), 'RGB').convert('RGBA')


def mock(P, icons, fname, rows, sel, title=None, tabs=None, active=0, with_icons=False, dividers=False,
         knob=0.0, grey=(), pointer='pointer'):
    K = 4; W, H = 320 * K, 240 * K
    im = background(W, H)

    def put(piece, x, y):
        im.alpha_composite(piece, (int(round(x)), int(round(y))))
    put(slice9(P['shadow'], 290 * K, 222 * K, 32, 32), (18 - 3 + 2) * K, (6 - 3 + 3) * K)
    put(slice9(P['card'], 284 * K, 216 * K, 32, 32), 18 * K, 6 * K)
    d = ImageDraw.Draw(im)
    f_row = ImageFont.truetype(FONT, 13 * K); f_title = ImageFont.truetype(FONT, int(12.5 * K))
    f_tab = ImageFont.truetype(FONT, int(11.5 * K))
    if title:
        w = max(150 * K, int(d.textlength(title, font=f_title) + 36 * K))
        put(slice9(P['tag'], w, 18 * K, 32, 0, 18 / 16), 160 * K - w / 2, 12 * K)
        d.text((160 * K, 20.5 * K), title, font=f_title, fill=CREAM, anchor='mm')
    if tabs:
        for i, t in enumerate(tabs):
            cx = 160 + (i - (len(tabs) - 1) / 2) * 62
            put(slice9(P['tab_on' if i == active else 'tab_off'], 58 * K, 18 * K, 32, 0, 18 / 16), (cx - 29) * K, 12 * K)
            d.text((cx * K, 20.5 * K), t, font=f_tab, fill=CREAM if i == active else (96, 124, 66), anchor='mm')
    put(slice9(P['scroll_track'], 4 * K, 178 * K, 0, 16, 0.5), 284 * K, 36 * K)
    put(rs(P['scroll_knob'], (10 * K, 10 * K)), 281 * K, (36 + knob * 168) * K)
    for i, row in enumerate(rows):
        label, val = row if isinstance(row, tuple) else (row, None)
        y = 44 + 20 * i
        if dividers and i < len(rows) - 1 and sel not in (i, i + 1):
            for x in range(40 * K, 272 * K, 64):
                put(P['divider'].crop((0, 0, min(64, 272 * K - x), 8)), x, (y + 9) * K)
        if i == sel:
            put(slice9(P['row_sel'], 252 * K, 18 * K, 24, 24, 18 / 16), 26 * K, (y - 9) * K)
            put(P[pointer], 25 * K, (y - 7.5) * K)
        tx = 44
        if with_icons:
            put(rs(icons[with_icons[i]], (17 * K, 17 * K)), 43.5 * K, (y - 8.5) * K); tx = 64
        col = mix(INK, CREAM, 0.55) if i in grey else INK
        d.text((tx * K, (y - 0.5) * K), label, font=f_row, fill=col, anchor='lm')
        if val in ('ON', 'OFF'):
            put(rs(P['switch_on' if val == 'ON' else 'switch_off'], (30 * K, 15 * K)), 238 * K, (y - 7.5) * K)
        elif val:
            d.text((268 * K, (y - 0.5) * K), val, font=f_row, fill=col, anchor='rm')
    im.convert('RGB').resize((640, 480), Image.LANCZOS).save(os.path.join(OUT, fname))


def sheets(P, icons):
    names = [n for n, *_ in ICONS]
    sh = Image.new('RGBA', (1280, 256 + 2 * 96 + 60), CREAM + (255,))
    for i, n in enumerate(names):
        cx, cy = i % 10, i // 10
        sh.alpha_composite(icons[n], (cx * 128, cy * 128))
        small = rs(icons[n], (18, 18))
        sh.alpha_composite(small.resize((72, 72), Image.NEAREST), (cx * 128 + 28, 256 + cy * 96 + 12))
        sh.alpha_composite(small, (20 + i * 26, 256 + 192 + 8)); sh.alpha_composite(rs(icons[n], (16, 16)), (20 + i * 26, 256 + 192 + 34))
    sh.convert('RGB').save(os.path.join(HERE, '_contact.png'))
    ps = Image.new('RGBA', (900, 300), (150, 160, 150, 255))
    ImageDraw.Draw(ps).rectangle([0, 150, 900, 300], fill=CREAM + (255,))
    for oy in (0, 150):
        x = 8
        for key in ('card', 'shadow', 'tag', 'tab_on', 'tab_off', 'row_sel', 'pointer', 'pointer_arrow', 'scroll_track', 'scroll_knob'):
            ps.alpha_composite(P[key], (x, oy + 8)); x += P[key].width + 8
        ps.alpha_composite(P['switch_on'], (220, oy + 78)); ps.alpha_composite(P['switch_off'], (356, oy + 78))
        ps.alpha_composite(P['divider'], (500, oy + 100)); ps.alpha_composite(P['divider'], (564, oy + 100))
        for j, key in enumerate(('pointer', 'pointer_arrow')):
            ps.alpha_composite(rs(P[key], (16, 16)).resize((64, 64), Image.NEAREST), (660 + j * 72, oy + 78))
            ps.alpha_composite(rs(P[key], (16, 16)), (810 + j * 24, oy + 100))
    ps.convert('RGB').save(os.path.join(HERE, '_pieces.png'))


def main():
    icons = make_icons()
    P = {'card': make_card(), 'shadow': make_shadow(), 'tag': make_tag(), 'row_sel': make_row_sel(),
         'switch_on': make_switch(True), 'switch_off': make_switch(False), 'divider': make_divider(),
         'pointer': make_pointer(), 'pointer_arrow': make_pointer_arrow()}
    P['tab_on'], P['tab_off'] = make_tabs()
    P['scroll_track'], P['scroll_knob'] = make_scroll()
    main_rows = ['Item giver', 'Catalog (3D)', 'Search...', 'Bells...', 'Looks...', 'Speed...', 'Toggles...',
                 'Friendship...', 'Residents...']
    main_icons = ['item_giver', 'catalog', 'search', 'bells', 'looks', 'speed', 'toggles', 'friendship', 'residents']
    mock(P, icons, 'mock_main.png', main_rows, 2, title='Vins Additions debug menu', with_icons=main_icons, knob=0.0)
    mock(P, icons, 'mock_main_dividers.png', main_rows, 2, title='Vins Additions debug menu', with_icons=main_icons,
         knob=0.0, dividers=True)
    sw_rows = [('Tan timer', 'ON'), ('Walk through walls', 'OFF'), ('Town music', '||||||....'), ('First person', 'OFF'),
               ('First person FOV', '30 deg'), ('Style strength', '60%'), ('60 fps (test)', 'ON'),
               ('60 fps model step', '50%'), ('Aim fishing rod', 'ON')]
    mock(P, icons, 'mock_switches.png', sw_rows, 1, title='Switches (A flips, L/R changes)')
    tab_rows = ['Straw hat', 'Leaf umbrella', 'Garden bench', 'Stone lantern', 'Picnic blanket', 'Bird bath',
                'Flower arch', 'Log stool', 'Hammock']
    mock(P, icons, 'mock_tabs.png', tab_rows, 4, tabs=['Hats', 'Tops', 'Outdoor', 'Misc'], active=2, knob=0.45,
         grey=(1, 6), dividers=True, pointer='pointer_arrow')
    sheets(P, icons)
    print('done')


if __name__ == '__main__':
    main()
