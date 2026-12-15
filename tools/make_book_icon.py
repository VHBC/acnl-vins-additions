"""Draw the pattern-storage button icon (an open book) in the style of the design screen's "Mii" logo
(Layout/mydsnWin/m_design.arc timg/my_mde_mii.bclim), recoloured to the screen's pinks: white to pale-pink fill,
dark magenta outline, 64x64 with the
glyph about 36x28 in the middle. Writes custom_button/vins_book.png (and a preview of the whole round button)."""
import math, sys
from PIL import Image, ImageDraw, ImageFilter
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SS = 8                                   # supersampling
OUTLINE = (128, 24, 80)                  # dark magenta (the pink tab is 203,41,132)
TOP, BOTTOM = (255, 255, 255), (255, 214, 236)

def poly_page(left):
    """one page: a quad from the spine outward, the outer edge curving up a little"""
    pts = []
    cx, top, bot = 32.0, 19.0, 45.0
    w = 17.0
    s = -1 if left else 1
    n = 12
    for i in range(n + 1):                                # top edge, spine -> outside (dips at the spine)
        t = i / n
        pts.append((cx + s * w * t, top + 3.0 * (1 - t) ** 2 - 1.0 * t))
    for i in range(n + 1):                                # bottom edge, outside -> spine
        t = 1 - i / n
        pts.append((cx + s * w * t, bot - 1.0 * t + 2.0 * (1 - t) ** 2))
    return pts

def render():
    W = 64 * SS
    mask = Image.new("L", (W, W), 0); md = ImageDraw.Draw(mask)
    edge = Image.new("L", (W, W), 0); ed = ImageDraw.Draw(edge)
    sc = lambda pts: [(x * SS, y * SS) for x, y in pts]
    for left in (True, False):
        p = sc(poly_page(left))
        md.polygon(p, fill=255)
        ed.line(p + [p[0]], fill=255, width=int(2.2 * SS), joint="curve")
    # spine and a few text lines on each page
    ed.line(sc([(32, 22), (32, 47)]), fill=255, width=int(1.6 * SS))
    lines = Image.new("L", (W, W), 0); ld = ImageDraw.Draw(lines)
    for k in range(3):
        y = 26 + 5.5 * k
        ld.line(sc([(20, y + 0.6), (29, y + 1.6)]), fill=255, width=int(1.3 * SS))
        ld.line(sc([(35, y + 1.6), (44, y + 0.6)]), fill=255, width=int(1.3 * SS))
    grad = Image.new("RGB", (W, W))
    for y in range(W):
        t = min(1.0, max(0.0, (y / SS - 19) / 27))
        c = tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM))
        ImageDraw.Draw(grad).line([(0, y), (W, y)], fill=c)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    ink = Image.new("RGBA", (W, W), OUTLINE + (255,))
    img.paste(ink, (0, 0), edge)
    soft = Image.new("RGBA", (W, W), (226, 140, 186, 255))   # the text lines: a softer pink
    img.paste(soft, (0, 0), lines)
    return img.resize((64, 64), Image.LANCZOS)

def preview(icon):
    """the whole button as the layout draws it: shadow, teal disc, mint inner disc, icon (on the screen's pink)"""
    disc = Image.open(sys.argv[1]).convert("RGBA") if len(sys.argv) > 1 else None
    return disc

if __name__ == "__main__":
    icon = render()
    icon.save(f"{ROOT}/custom_button/vins_book.png")
    print("wrote custom_button/vins_book.png")
