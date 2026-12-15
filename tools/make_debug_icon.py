"""The Debug tab's icon (romfs Layout/Menu/menu_tab.arc, built by tools/build_layout.py): a beetle, for "debug".

The game's tab icons (my_pct_*.bclim) are plain silhouettes: an alpha mask whose colour comes from the material
(white) and the pane's vertex colours (a cream gradient), so this is the same kind of picture: alpha only, drawn
8x larger and scaled down for soft edges like the stock ones. Writes custom_button/debug_icon_32.png (the texture)
and custom_button/debug_tab_preview.png (the tab as the game draws it, 4x, next to the stock people icon) when run
on its own; build_layout.py imports icon().
"""
import math, os, sys
from PIL import Image, ImageDraw
ROOT = r"C:/Projects/acnl-outdoor-furniture"
N = 32                     # texture size
S = 8                      # supersampling

def icon():
    big = N * S
    m = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(m)
    u = lambda v: v * S                                     # texture pixels -> canvas pixels
    cx = 16.0
    # legs: three a side, short and stubby, angled out from the body (drawn first, the body covers their roots)
    for side in (-1, 1):
        for y0, dy, dx in ((14.5, -3.0, 6.2), (18.5, 0.0, 6.8), (22.5, 3.2, 6.2)):
            x0 = cx + side * 6.0
            d.line([u(x0), u(y0), u(x0 + side * dx), u(y0 + dy)], fill=255, width=round(u(2.9)))
            d.ellipse([u(x0 + side * dx - 1.3), u(y0 + dy - 1.3), u(x0 + side * dx + 1.3), u(y0 + dy + 1.3)], fill=255)
    # antennae: two curls from the head
    for side in (-1, 1):
        pts = [(cx + side * (1.4 + 3.6 * math.sin(t * math.pi / 2)), 7.4 - 5.6 * t) for t in [k / 10 for k in range(11)]]
        d.line([(u(x), u(y)) for x, y in pts], fill=255, width=round(u(1.7)), joint="curve")
        x, y = pts[-1]
        d.ellipse([u(x - 1.2), u(y - 1.2), u(x + 1.2), u(y + 1.2)], fill=255)
    d.ellipse([u(cx - 4.2), u(5.2), u(cx + 4.2), u(12.6)], fill=255)             # head
    d.ellipse([u(cx - 8.6), u(9.6), u(cx + 8.6), u(29.6)], fill=255)             # body
    # the seam between the wing cases and the line behind the head, cut out
    d.line([u(cx), u(13.2), u(cx), u(29.0)], fill=0, width=round(u(1.3)))
    d.arc([u(cx - 7.0), u(8.4), u(cx + 7.0), u(17.8)], 30, 150, fill=0, width=round(u(1.3)))
    a = m.resize((N, N), Image.LANCZOS)
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    img.putalpha(a)
    return img

def shade(tex, black, white, vc, size):
    """As the game: colour = black + (white - black) * texture, times the vertex colours (TL TR BL BR)."""
    w, h = size; tex = tex.convert("RGBA").resize(size, Image.BILINEAR); src = tex.load()
    out = Image.new("RGBA", size); px = out.load()
    for y in range(h):
        fy = y / (h - 1) if h > 1 else 0
        for x in range(w):
            fx = x / (w - 1) if w > 1 else 0
            v = [((1 - fx) * (1 - fy) * vc[0][k] + fx * (1 - fy) * vc[1][k] + (1 - fx) * fy * vc[2][k] + fx * fy * vc[3][k]) / 255
                 for k in range(4)]
            r, g, b, al = src[x, y]
            c = [black[k] + (white[k] - black[k]) * (t / 255) for k, t in enumerate((r, g, b))]
            px[x, y] = (int(c[0] * v[0]), int(c[1] * v[1]), int(c[2] * v[2]), int(al * v[3]))
    return out

def preview(path):
    sys.path.insert(0, os.path.dirname(__file__))
    import bclim, darc
    data, files = darc.read(f"{ROOT}/work/lay/romfs/Layout/Menu/menu_tab.arc")
    get = lambda n: [data[o:o + s] for p, o, s in files if p.endswith(n)][0]
    side = bclim.decode(get("my_cmn_btn_side.bclim"))
    tab_vc = [(129, 227, 129, 255), (255, 255, 255, 255), (129, 227, 129, 255), (255, 255, 255, 255)]
    tab = shade(side, (40, 170, 135), (180, 245, 215), tab_vc, (32, 114)).rotate(90, expand=True)   # as P_plus
    ivc = [(244, 244, 244, 255), (244, 244, 244, 255), (226, 227, 219, 255), (226, 227, 219, 255)]
    people = bclim.decode(get("my_pct_pspo.bclim"))
    def panel(icons):
        bg = Image.new("RGBA", (96, 40), (250, 236, 200, 255))      # the bottom screen's paper behind it
        bg.alpha_composite(tab, (-40, 6))                            # its left part is off the screen edge
        for im, (x, y) in icons: bg.alpha_composite(im, (x, y))
        return bg
    stock = panel([(shade(people, (255,) * 3, (255,) * 3, ivc, (12, 16)), (20, 18)),
                   (shade(people, (255,) * 3, (255,) * 3, ivc, (10, 12)), (11, 20)),
                   (shade(people, (255,) * 3, (255,) * 3, ivc, (10, 12)), (29, 20))])
    ours = panel([(shade(icon(), (255,) * 3, (255,) * 3, ivc, (ICON_SIZE, ICON_SIZE)), (26 - ICON_SIZE // 2, 26 - ICON_SIZE // 2))])
    out = Image.new("RGBA", (96 * 2 + 8, 40), (255, 255, 255, 255))
    out.alpha_composite(stock, (0, 0)); out.alpha_composite(ours, (104, 0))
    out.resize((out.size[0] * 4, out.size[1] * 4), Image.NEAREST).save(path)

ICON_SIZE = 22             # on screen (the pane's size; build_layout.py)

if __name__ == "__main__":
    os.makedirs(f"{ROOT}/custom_button", exist_ok=True)
    icon().save(f"{ROOT}/custom_button/debug_icon_32.png")
    preview(f"{ROOT}/custom_button/debug_tab_preview.png")
    print("wrote custom_button/debug_icon_32.png and debug_tab_preview.png")
