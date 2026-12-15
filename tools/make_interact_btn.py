"""Draw the villager Interact button from the game's own UI pieces, in the talk screen's choice-window style:
a small pill made of the choice window's frame corner (Layout/selWin/slct_win.arc im_WinCorner_R, its material
W_slct_00LT: cream outer band ffffe6, yellow inner line ffeb6a), the window's soft shadow (im_WinCorner_R_sh,
W_slct_sh_00LT ffc8b4), the dark fill of the bubble (P_pattern_00 191400, see-through like the bubble), the bottom tab
bar's chat icon (Layout/Menu/menu_tab.arc my_pct_chat) and "Interact" in the game's message font
(Font/Garden_msg_size16.bcfnt). Tinting as the layout materials do: colour = black + (white - black) * texture.

Drawn at 2x into the bottom-left quarter of a 512x256 canvas (tools/build_layout.py BTN_PNG / BTN_CROP: the quarter
becomes the 256x128 texture shown at 128x64), so the pill lands at screen x PILL_X..PILL_X+PILL_W, y PILL_Y..+PILL_H
(blob/kiss.c has the tap rectangle).  Writes custom_button/interact_bubble.png (+ a 2x preview on a talk screen)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import bclim, darc
from fontwidth import Font, FONT
from PIL import Image
ROOT = r"C:/Projects/acnl-outdoor-furniture"
OUT = f"{ROOT}/custom_button/interact_bubble.png"
PILL_X, PILL_Y, PILL_W, PILL_H = 4, 205, 100, 30          # screen pixels (1x)
CREAM, YELLOW, SHADOW = (0xff, 0xff, 0xe6), (0xff, 0xeb, 0x6a), (0xff, 0xc8, 0xb4)
FILL = (0x19, 0x14, 0x00, 215)
TEXT = (255, 255, 255)
S = 2                                                       # texture pixels per screen pixel
TEXT_SCALE = 0.8                                            # the font is 24 px cells; the choice lines draw it smaller

def arc_tex(arc, name):
    d, files = darc.read(arc)
    for p, off, size in files:
        if os.path.basename(p) == name + ".bclim": return bclim.decode(d[off:off + size])
    raise KeyError(name)

def tint(im, black, white):
    out = Image.new("RGBA", im.size); src, px = im.load(), out.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = src[x, y]; l = (r + g + b) / 765
            px[x, y] = tuple(round(black[k] + (white[k] - black[k]) * l) for k in range(3)) + (a,)
    return out

def pill_from_corner(corner, w, h, r):
    """A pill w x h (texture px) from a top-left corner piece scaled to r x r: four mirrored corners, edges stretched
    from the corner's straight end (its last column / row)."""
    c = corner.resize((r, r), Image.LANCZOS)
    out = Image.new("RGBA", (w, h))
    tl, tr = c, c.transpose(Image.FLIP_LEFT_RIGHT)
    bl, br = c.transpose(Image.FLIP_TOP_BOTTOM), c.transpose(Image.ROTATE_180)
    out.alpha_composite(tl, (0, 0)); out.alpha_composite(tr, (w - r, 0))
    out.alpha_composite(bl, (0, h - r)); out.alpha_composite(br, (w - r, h - r))
    top = c.crop((r - 1, 0, r, r)).resize((w - 2 * r, r))              # straight top edge
    out.alpha_composite(top, (r, 0)); out.alpha_composite(top.transpose(Image.FLIP_TOP_BOTTOM), (r, h - r))
    if h > 2 * r:
        left = c.crop((0, r - 1, r, r)).resize((r, h - 2 * r))
        out.alpha_composite(left, (0, r)); out.alpha_composite(left.transpose(Image.FLIP_LEFT_RIGHT), (w - r, r))
    return out

GPU_TO_BCLIM = {0: 9, 1: 6, 2: 7, 3: 5, 4: 8, 5: 3, 6: 4, 7: 0, 8: 1, 9: 2, 10: 12, 11: 13, 12: 10, 13: 11}   # font sheets: GPU enum
class Glyphs:
    """Glyphs of a BCFNT: TGLP sheets (decoded like a BCLIM), CWDH (left, glyph width, advance), CMAP via fontwidth."""
    def __init__(self, path=FONT):
        d = open(path, "rb").read(); self.f = Font(path)
        t = d.find(b"TGLP")
        self.cw, self.ch, self.base, _ = struct.unpack_from("<BBbB", d, t + 8)
        ssize, nsheets, fmt, self.cols, self.rows, sw, sh, off = struct.unpack_from("<IHHHHHHI", d, t + 0xC)
        self.sheets = [bclim.decode(d[off + i * ssize: off + (i + 1) * ssize] + b"imag" + bytes(4) + struct.pack("<HHI", sw, sh, GPU_TO_BCLIM[fmt]))
                       for i in range(nsheets)]
        self.cwdh = {}
        o = d.find(b"CWDH")
        while o >= 0:
            start, end, nxt = struct.unpack_from("<HHI", d, o + 8)
            for i in range(end - start + 1): self.cwdh[start + i] = struct.unpack_from("<bBB", d, o + 0x10 + 3 * i)
            o = d.find(b"CWDH", o + 4)
    def render(self, text, colour):
        per = self.cols * self.rows
        w = sum(self.cwdh[self.f.cmap[ord(c)]][2] for c in text)
        out = Image.new("RGBA", (w + 2, self.ch + 2)); x = 0
        for c in text:
            g = self.f.cmap[ord(c)]; left, gw, adv = self.cwdh[g]
            sheet = self.sheets[g // per]; cell = g % per
            cx, cy = (cell % self.cols) * (self.cw + 1) + 1, (cell // self.cols) * (self.ch + 1) + 1
            glyph = sheet.crop((cx, cy, cx + gw, cy + self.ch))
            a = glyph.split()[3]
            out.paste(Image.new("RGBA", glyph.size, colour + (255,)), (x + left, 0), a)
            x += adv
        return out

def build():
    corner = arc_tex(f"{ROOT}/work/lay/romfs/Layout/selWin/slct_win.arc", "im_WinCorner_R")
    corner_sh = arc_tex(f"{ROOT}/work/lay/romfs/Layout/selWin/slct_win.arc", "im_WinCorner_R_sh")
    chat = arc_tex(f"{ROOT}/work/lay/romfs/Layout/Menu/menu_tab.arc", "my_pct_chat")
    W, H, R = PILL_W * S, PILL_H * S, PILL_H * S // 2
    btn = Image.new("RGBA", (W + 8 * S, H + 8 * S))
    btn.alpha_composite(pill_from_corner(tint(corner_sh, SHADOW, SHADOW), W, H, R), (2 * S, 3 * S))   # shadow, offset
    fill = Image.new("RGBA", (W - 4 * S, H - 4 * S))
    fm = Image.new("L", fill.size, 0)
    from PIL import ImageDraw
    ImageDraw.Draw(fm).rounded_rectangle([0, 0, fill.width - 1, fill.height - 1], radius=fill.height // 2, fill=FILL[3])
    fill.paste(Image.new("RGBA", fill.size, FILL[:3] + (255,)), (0, 0), fm)
    btn.alpha_composite(fill, (2 * S, 2 * S))
    btn.alpha_composite(pill_from_corner(tint(corner, CREAM, YELLOW), W, H, R), (0, 0))
    icon = tint(chat, YELLOW, YELLOW).resize((17 * S, 17 * S), Image.LANCZOS)
    btn.alpha_composite(icon, (11 * S, (H - icon.height) // 2))
    txt = Glyphs().render("Interact", TEXT)
    txt = txt.resize((round(txt.width * S * TEXT_SCALE), round(txt.height * S * TEXT_SCALE)), Image.LANCZOS)
    btn.alpha_composite(txt, (32 * S, (H - txt.height) // 2 + S))
    canvas = Image.new("RGBA", (512, 256))
    canvas.alpha_composite(btn, (PILL_X * S, 128 + (PILL_Y - 176) * S))       # quarter (0,128)-(256,256) = screen (0,176)
    canvas.save(OUT)
    return canvas

if __name__ == "__main__":
    c = build()
    print("wrote", OUT, "pill at screen", (PILL_X, PILL_Y, PILL_X + PILL_W, PILL_Y + PILL_H))
    if len(sys.argv) > 1:                                    # preview: the quarter at 1x on a talk-screen backdrop, x2
        bg = Image.new("RGBA", (320, 240), (244, 210, 144, 255))
        q = c.crop((0, 128, 256, 256)).resize((128, 64), Image.LANCZOS)
        bg.alpha_composite(q, (0, 176))
        bg.resize((640, 480), Image.NEAREST).save(sys.argv[1])
