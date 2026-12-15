"""Draw the wide button behind the QR screen's Scan and Make text: the round buttons' two discs and shadow as a pill, same pinks
(tools/build_design_layout.py VCOLS, shadow as P_btn_sh_00). 128x64, drawn at 96x48 by the layout. Writes custom_button/vins_pill.png."""
from PIL import Image, ImageDraw, ImageFilter
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SS = 8
W, H = 128, 64
OUTER = ((236, 64, 150), (204, 38, 124))
INNER = ((255, 226, 242), (255, 196, 228))

def gradient(top, bottom):
    g = Image.new("RGB", (W * SS, H * SS))
    d = ImageDraw.Draw(g)
    for y in range(H * SS):
        t = y / (H * SS - 1)
        d.line([(0, y), (W * SS, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return g

def pill(x0, y0, x1, y1):
    m = Image.new("L", (W * SS, H * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], radius=(y1 - y0) * SS // 2, fill=255)
    return m

img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
shadow = pill(5, 10, 125, 58).filter(ImageFilter.GaussianBlur(1.5 * SS)).point(lambda v: v * 70 // 255)
img.paste(Image.new("RGBA", img.size, (0, 0, 0, 255)), (0, 0), shadow)
outer, inner = pill(4, 6, 124, 54), pill(10, 12, 118, 48)
img.paste(gradient(*OUTER), (0, 0), outer)
img.paste(gradient(*INNER), (0, 0), inner)
out = img.resize((W, H), Image.LANCZOS)
out.save(f"{ROOT}/custom_button/vins_pill.png")
print("wrote custom_button/vins_pill.png")
