"""Build romfs/Layout/Vins/vint.arc: the Interact menu, the mod's own bottom-screen screen (the recomp's native
port_vui.cpp loads it, port_interact.cpp runs it).

One layout, m_design_scrn.bclyt (the archive is made from Layout/mydsnWin/m_design.arc, for its fonts and text material,
as vpot.arc is), 320 x 240, origin in the middle, +y up:

  P_bg                 lilac with paler dots (one 32 x 32 tile, repeated)
  P_card_0..8          the cream card (one 32 x 32 texture, nine slices)
  P_tag_0..2, T_title  the pink name tag across the top: who you are with
  P_ico_0..5, T_lab_0..5   the first page's round buttons in two rows of three (GRID) and their names
  P_ico_8, T_lab_8     the third row: Hug in the middle (GRID's seventh; pane 8: added 2026-11-16)
  P_ico_9, T_lab_9     ... Confess on its left (GRID's eighth; pane 9: the relationships, 2026-11-16; port_interact
                       hides it for a partner)
  P_ico_6..7, T_lab_6..7   the second page's two (Hang out: my place / their place), hidden at first
  P_sel                the ring around the chosen button (P_sel2: the second page's, bigger); P_selbtn the pill's
  T_desc               one line about the chosen button
  P_back, T_back       the pill at the bottom (Never mind / Back)

port_interact.cpp's table of positions follows GRID / GRID2 / BACK below (it is printed for it).
"""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import bclim, darc
import build_vpot as bv
from PIL import Image, ImageDraw, ImageFilter
ROOT = bv.ROOT
OUT = f"{ROOT}/mod/romfs/Layout/Vins/vint.arc"
WORK = f"{ROOT}/work/lay/build_vint"
ART = f"{ROOT}/custom_button/vint"
GRID = [(-96, 62), (0, 62), (96, 62), (-96, 8), (0, 8), (96, 8), (0, -48), (-96, -48)]
PANE = [0, 1, 2, 3, 4, 5, 8, 9]       # GRID's buttons' pane numbers (6, 7: the second page's)
GRID2 = [(-56, 22), (56, 22)]
BACK = (0, -110)
ICO, ICO2, SEL, LAB = 38.0, 68.0, 46.0, 26
TAG_Y, CARD_Y, CARD_H, DESC_Y = 104, -7, 186, -90
INK, INK_SOFT = (88, 54, 28, 255), (150, 110, 70, 255)
CARD, CARD_EDGE = (255, 249, 228), (214, 176, 150)
BG, DOT = (226, 208, 244), (240, 228, 252)
# name, top colour, low colour (the button), then the white picture on it
ICONS = [("pet", (255, 206, 92), (242, 152, 40)), ("kiss", (255, 150, 182), (234, 84, 132)),
         ("compliment", (128, 204, 252), (66, 148, 230)), ("hangout", (255, 170, 112), (238, 110, 62)),
         ("walk", (156, 220, 118), (92, 178, 88)), ("give", (196, 160, 244), (138, 100, 212)),
         ("mine", (255, 170, 112), (238, 110, 62)), ("theirs", (118, 214, 204), (58, 168, 170)),
         ("hug", (255, 160, 150), (232, 96, 96)), ("confess", (255, 182, 214), (226, 98, 160))]
SS = 4

def rounded(size, box, radius, fill):
    return bv.ss_rounded(size, box, radius, fill)

def tile():
    S = 32
    img = Image.new("RGBA", (S, S), BG + (255,))
    m = Image.new("L", (S * SS, S * SS), 0)
    ImageDraw.Draw(m).ellipse([10 * SS, 10 * SS, 22 * SS, 22 * SS], fill=255)   # (the edges stay plain: a clamped
    img.paste(Image.new("RGBA", (S, S), DOT + (255,)), (0, 0), m.resize((S, S), Image.LANCZOS))   # tile is flat)
    return img

def card():
    S = 32
    img = rounded((S, S), (0, 0, S - 1, S - 1), 11, CARD_EDGE)
    img.alpha_composite(rounded((S, S), (2, 2, S - 3, S - 3), 9, CARD))
    return img

def pill(top, low, rim=(255, 250, 240)):
    W, H = 128, 32
    g = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(g)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, low)) + (255,))
    g.putalpha(rounded((W, H), (2, 2, W - 3, H - 3), 13, (0, 0, 0)).split()[3])
    edge = rounded((W, H), (0, 0, W - 1, H - 1), 15, rim)
    edge.alpha_composite(g)
    return edge

def ring(W, H, radius):
    """the selection: a yellow band with a white one inside it"""
    out = rounded((W, H), (0, 0, W - 1, H - 1), radius, (255, 196, 40))
    out.alpha_composite(rounded((W, H), (3, 3, W - 4, H - 4), radius - 3, (255, 255, 255)))
    hole = rounded((W, H), (6, 6, W - 7, H - 7), radius - 6, (0, 0, 0)).split()[3]
    a = out.split()[3]
    out.putalpha(Image.eval(Image.merge("L", [a]), lambda v: v).point(lambda v: v))
    px, ho = out.load(), hole.load()
    for y in range(H):
        for x in range(W):
            r, g, b, al = px[x, y]
            px[x, y] = (r, g, b, al * (255 - ho[x, y]) // 255)
    return out

def glyph(name, d, ink, base):
    """the white picture of a button, on a 64-unit square (d draws at SS times that)"""
    def E(cx, cy, rx, ry, fill=ink): d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=fill)
    def P(pts, fill=ink): d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill)
    def R(x0, y0, x1, y1, r=0, fill=ink): d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], radius=r * SS, fill=fill)
    def heart(cx, cy, s, fill=ink):
        E(cx - 0.5 * s, cy - 0.3 * s, 0.55 * s, 0.5 * s, fill); E(cx + 0.5 * s, cy - 0.3 * s, 0.55 * s, 0.5 * s, fill)
        P([(cx - 1.02 * s, cy - 0.12 * s), (cx + 1.02 * s, cy - 0.12 * s), (cx, cy + 1.05 * s)], fill)
    def paw(cx, cy, s, fill=ink):
        E(cx, cy + 0.42 * s, 0.62 * s, 0.5 * s, fill)
        for dx, dy in ((-0.78, -0.2), (-0.3, -0.62), (0.3, -0.62), (0.78, -0.2)):
            E(cx + dx * s, cy + dy * s, 0.25 * s, 0.31 * s, fill)
    def house(fill=ink):
        P([(13, 32), (32, 14), (51, 32), (47, 32), (47, 49), (17, 49), (17, 32)], fill)
        R(39, 17, 44, 26, 0, fill)                                         # the chimney
    if name == "pet": paw(32, 33, 17)
    elif name == "kiss": heart(32, 30, 13.5)
    elif name == "compliment":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5; r = 16 if i % 2 == 0 else 7
            pts.append((30 + r * math.cos(a), 34 + r * math.sin(a)))
        P(pts)
        for cx, cy, r in ((48, 18, 5.5),):                                  # a sparkle
            P([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy), (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
               (cx - r * 0.28, cy + r * 0.28), (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)])
    elif name == "hangout":
        house(); R(28, 37, 36, 49, 2, base)
    elif name == "walk":
        for cx, cy in ((24, 37), (40, 27)):                                 # two footprints
            E(cx, cy, 6.2, 8.5); E(cx, cy + 12.5, 4.3, 3.6)
    elif name == "give":
        P([(22, 16), (27, 16), (32, 21), (37, 16), (42, 16), (53, 24), (48, 32), (43, 29), (43, 49), (21, 49), (21, 29),
           (16, 32), (11, 24)])
    elif name == "mine":
        house(); heart(32, 39, 6.5, base)
    elif name == "theirs":
        house(); paw(32, 39.5, 8.5, base)
    elif name == "hug":                                                   # two heads together, a heart between them
        E(22.5, 23, 9.5, 9.5); E(41.5, 23, 9.5, 9.5)
        R(11, 33, 53, 52, 10)
        heart(32, 41, 5.5, base)
    elif name == "confess":                                               # a love letter: envelope, heart seal
        R(11, 19, 53, 47, 3)
        P([(11, 20), (53, 20), (32, 36)], base)
        P([(14, 20), (50, 20), (32, 33)])
        heart(32, 34, 5.0, base)

def icon(name, top, low):
    S = 64
    big = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.ellipse([3 * SS, 5 * SS, 61 * SS, 63 * SS], fill=(90, 60, 40, 70))            # a soft shadow under it
    d.ellipse([2 * SS, 2 * SS, 62 * SS, 62 * SS], fill=(255, 252, 244, 255))        # the white rim
    grad = Image.new("RGBA", (S * SS, S * SS))
    gd = ImageDraw.Draw(grad)
    for y in range(S * SS):
        t = y / (S * SS - 1)
        gd.line([(0, y), (S * SS, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, low)) + (255,))
    m = Image.new("L", (S * SS, S * SS), 0)
    ImageDraw.Draw(m).ellipse([5 * SS, 5 * SS, 59 * SS, 59 * SS], fill=255)
    big.paste(grad, (0, 0), m)
    shine = Image.new("L", (S * SS, S * SS), 0)
    ImageDraw.Draw(shine).ellipse([12 * SS, 8 * SS, 52 * SS, 30 * SS], fill=46)     # a little light on the top half
    shine = Image.composite(shine, Image.new("L", shine.size, 0), m)
    big.paste(Image.new("RGBA", big.size, (255, 255, 255, 255)), (0, 0), shine)
    dark = tuple(max(0, c - 70) for c in low)
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    glyph(name, ImageDraw.Draw(sh), dark + (110,), low + (255,))                  # the picture's own shadow
    big.alpha_composite(sh, (0, 2 * SS))
    glyph(name, ImageDraw.Draw(big), (255, 255, 255, 255), tuple((a + b) // 2 for a, b in zip(top, low)) + (255,))
    return big.resize((S, S), Image.LANCZOS)

class Layout(bv.Layout):
    def pic2(self, nm, tex, x, y, w, h, uv=(0.0, 0.0, 1.0, 1.0), repeat=False, visible=1):
        self.pic(nm, tex, x, y, w, h, visible)
        p = bytearray(self.panes[-1][1])
        u0, v0, u1, v1 = uv
        struct.pack_into("<8f", p, 0x60, u0, v0, u1, v0, u0, v1, u1, v1)
        self.panes[-1][1] = bytes(p)
        if repeat:
            m = bytearray(self.new_mats[-1])
            m[0x36] = (m[0x36] & ~3) | 1                              # wrap S / T: repeat
            m[0x37] = (m[0x37] & ~3) | 1
            self.new_mats[-1] = bytes(m)
    def slice9(self, nm, tex, x, y, w, h, corner, size):
        """nine pictures of one texture (size px square): the corners as they are, the sides stretched"""
        c = corner / size
        us = [(0.0, c), (c, 1.0 - c), (1.0 - c, 1.0)]
        xs = [(x - w / 2 + corner / 2, corner), (x, w - 2 * corner), (x + w / 2 - corner / 2, corner)]
        ys = [(y + h / 2 - corner / 2, corner), (y, h - 2 * corner), (y - h / 2 + corner / 2, corner)]
        k = 0
        for j in range(3):
            for i in range(3):
                self.pic2(f"{nm}_{k}", tex, xs[i][0], ys[j][0], xs[i][1], ys[j][1], (us[i][0], us[j][0], us[i][1], us[j][1]))
                k += 1
    def slice3(self, nm, tex, x, y, w, h, cap, tw):
        c = cap / tw
        for k, (px, pw, u0, u1) in enumerate(((x - w / 2 + cap / 2, cap, 0.0, c), (x, w - 2 * cap, c, 1.0 - c),
                                             (x + w / 2 - cap / 2, cap, 1.0 - c, 1.0))):
            self.pic2(f"{nm}_{k}", tex, px, y, pw, h, (u0, 0.0, u1, 1.0))

def main():
    os.makedirs(ART, exist_ok=True)
    darc.extract(bv.SRC_ARC, WORK)
    art = {"vint_bg": tile(), "vint_card": card(), "vint_tag": pill((255, 150, 190), (232, 84, 150)),
           "vint_back": pill((204, 220, 180), (140, 174, 122)), "vint_sel": ring(64, 64, 31), "vint_selbtn": ring(128, 32, 15)}
    for name, top, low in ICONS: art[f"vint_i_{name}"] = icon(name, top, low)
    for k, im in art.items():
        im.save(f"{ART}/{k}.png")
        open(f"{WORK}/timg/{k}.bclim", "wb").write(bclim.encode_rgba8(im))
    files = sorted(f"{k}.bclim" for k in art)
    change = open(f"{WORK}/blyt/m_design_change.bclyt", "rb").read()
    scrn = open(f"{WORK}/blyt/m_design_scrn.bclyt", "rb").read()
    b = Layout(change, scrn, files, (320.0, 240.0))
    b.pic2("P_bg", "vint_bg.bclim", 0, 0, 320, 240, (0.0, 0.0, 10.0, 7.5), repeat=True)
    b.slice9("P_card", "vint_card.bclim", 0, CARD_Y, 300, CARD_H, 12, 32)
    b.slice3("P_tag", "vint_tag.bclim", 0, TAG_Y, 196, 28, 16, 128)
    b.text("T_title", "Punchy", 0, TAG_Y, 180, 48, ink=(255, 255, 255, 255), size=(14.0, 18.0))
    for (x, y), k in zip(GRID, PANE):
        b.pic2(f"P_ico_{k}", f"vint_i_{ICONS[k][0]}.bclim", x, y, ICO, ICO)
        b.text(f"T_lab_{k}", "Compliment", x, y - LAB, 100, 40, size=(10.0, 13.0))
    for i, (x, y) in enumerate(GRID2):
        b.pic2(f"P_ico_{6 + i}", f"vint_i_{ICONS[6 + i][0]}.bclim", x, y, ICO2, ICO2, visible=0)
        b.text(f"T_lab_{6 + i}", "Their place", x, y - 44, 110, 40, size=(12.0, 16.0))
    b.pic2("P_sel", "vint_sel.bclim", GRID[0][0], GRID[0][1], SEL, SEL)
    b.pic2("P_sel2", "vint_sel.bclim", GRID2[0][0], GRID2[0][1], 80, 80, visible=0)
    b.text("T_desc", "Take a stroll around town together.", 0, DESC_Y, 284, 96, ink=INK_SOFT, size=(10.0, 13.0))
    b.pic2("P_back", "vint_back.bclim", BACK[0], BACK[1], 120, 22)
    b.pic2("P_selbtn", "vint_selbtn.bclim", BACK[0], BACK[1], 128, 28, visible=0)
    b.text("T_back", "Never mind", BACK[0], BACK[1], 116, 28, ink=(52, 76, 40, 255), size=(11.0, 14.0))
    open(f"{WORK}/blyt/m_design_scrn.bclyt", "wb").write(b.bytes())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack_add(WORK, OUT, bv.SRC_ARC, [f"timg/{f}" for f in files])
    total = sum(im.size[0] * im.size[1] * 4 for im in art.values())
    print("wrote", OUT, os.path.getsize(OUT), f"; textures {total // 1024} KB in video memory; {len(b.panes)} panes")
    print("for port_interact.cpp:  GRID", GRID, " PANE", PANE, " GRID2", GRID2, " BACK", BACK)
    # a picture of the bottom screen, for looking at (the game's own font is not used here)
    S = Image.new("RGBA", (320, 240))
    def put(im, x, y, w, h): S.alpha_composite(im.resize((int(w), int(h)), Image.LANCZOS), (int(160 + x - w / 2), int(120 - y - h / 2)))
    for ty in range(0, 240, 32):
        for tx in range(0, 320, 32): S.alpha_composite(art["vint_bg"], (tx, ty))
    def nine(im, x, y, w, h, c):
        for j, (sy, sh, dy, dh) in enumerate(((0, c, y + h / 2 - c / 2, c), (c, 32 - 2 * c, y, h - 2 * c), (32 - c, c, y - h / 2 + c / 2, c))):
            for i, (sx, sw, dx, dw) in enumerate(((0, c, x - w / 2 + c / 2, c), (c, 32 - 2 * c, x, w - 2 * c), (32 - c, c, x + w / 2 - c / 2, c))):
                put(im.crop((sx, sy, sx + sw, sy + sh)), dx, dy, dw, dh)
    nine(art["vint_card"], 0, CARD_Y, 300, CARD_H, 12)
    for k, (sx, sw, dx, dw) in enumerate(((0, 16, -98 + 8, 16), (16, 96, 0, 196 - 32), (112, 16, 98 - 8, 16))):
        put(art["vint_tag"].crop((sx, 0, sx + sw, 32)), dx, TAG_Y, dw, 28)
    d = ImageDraw.Draw(S)
    names = ["Pet", "Kiss", "Compliment", "Hang out", "Walk", "Give top", "Hug", "Confess"]
    for i, ((x, y), k) in enumerate(zip(GRID, PANE)):
        put(art[f"vint_i_{ICONS[k][0]}"], x, y, ICO, ICO)
        d.text((160 + x - 3 * len(names[i]), 120 - (y - LAB) - 5), names[i], fill=INK)
    put(art["vint_sel"], GRID[6][0], GRID[6][1], SEL, SEL)
    put(art["vint_back"], BACK[0], BACK[1], 120, 22)
    d.text((160 - 18, 120 - TAG_Y - 5), "Punchy", fill=(255, 255, 255, 255))
    d.text((160 - 100, 120 - DESC_Y - 5), "Give them a warm hug.", fill=INK_SOFT)
    d.text((160 - 30, 120 - BACK[1] - 5), "Never mind", fill=(52, 76, 40, 255))
    S.resize((640, 480), Image.NEAREST).save(f"{ART}/preview.png")
    S2 = Image.new("RGBA", (64 * len(ICONS), 64), (255, 249, 228, 255))
    for i, (name, _, _) in enumerate(ICONS): S2.alpha_composite(art[f"vint_i_{name}"], (64 * i, 0))
    S2.resize((64 * len(ICONS) * 2, 128), Image.LANCZOS).save(f"{ART}/icons.png")

if __name__ == "__main__":
    main()
