"""The leafy bush's pocket icon (icn_vbush.bclim, 32x32), in the manner of the game's saplings (icn_333, icn_334): their
clay pot, and out of it a low, wide mound of leaves. The leaves are drawn 16 times the size (each a pointed oval with a lit
and a shaded half, the lower ones first and darker), outlined and shrunk by make_roller_icon.iconify; the pot is the
sapling's own picture, from the stock archive.

writes work/bush/icon.png and work/bush/icn_vbush.bclim
"""
import math, os, random, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bclim, make_roller_icon as mri

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/work/bush"
K = 16
POT_TOP = 15                                            # the pot's rim in the sapling's picture: from this row on
RAMP = [(10, 74, 14), (24, 110, 18), (58, 150, 22), (104, 186, 28), (150, 214, 48)]


def leaf(d, x, y, a, size, tone):
    """a pointed oval from (x, y) outward along a, in icon pixels"""
    def side(s):
        pts = [(x, y)]
        for t in (.2, .4, .6, .8, 1.0):
            w = s * size * .36 * math.sin(math.pi * t ** .8) if t < 1 else 0
            pts.append((x + math.cos(a) * size * t - math.sin(a) * w, y + math.sin(a) * size * t + math.cos(a) * w))
        return [(px * K, py * K) for px, py in pts]
    up = -1 if math.cos(a) >= 0 else 1                  # the half that looks up is lit
    d.polygon(side(up), fill=RAMP[min(4, tone + 1)] + (255,))
    d.polygon(side(-up), fill=RAMP[max(0, tone - 0)] + (255,))


def main():
    os.makedirs(OUT, exist_ok=True)
    big = Image.new("RGBA", (32 * K, 32 * K)); d = ImageDraw.Draw(big)
    rnd = random.Random(4)
    cx, cy = 16.0, 14.0
    d.ellipse([(cx - 8.5) * K, (cy - 4) * K, (cx + 8.5) * K, (cy + 1) * K], fill=RAMP[0] + (255,))
    for n, rx, ry, size, tone in ((11, 8.0, 1.7, 5.6, 0), (9, 5.2, 1.3, 5.4, 1), (7, 2.6, .8, 5.0, 2), (5, .6, .2, 3.8, 3)):
        order = sorted(range(n), key=lambda i: -math.sin(2 * math.pi * (i + .5) / n))
        for i in order:
            a = 2 * math.pi * (i + .5) / n + rnd.uniform(-.1, .1)
            y = cy - 1.4 - tone * .9 + math.sin(a) * ry
            leaf(d, cx + math.cos(a) * rx, y, math.atan2(math.sin(a) * .5 + .02, math.cos(a)), size, tone)
    top = mri.iconify(big)
    pot = bclim.decode(open(f"{ROOT}/work/lay/build_item_icon_arc/timg/icn_333.bclim", "rb").read()).convert("RGBA")
    icon = Image.new("RGBA", (32, 32))
    icon.paste(pot.crop((0, POT_TOP, 32, 32)), (0, POT_TOP))
    icon.alpha_composite(top)
    icon.save(f"{OUT}/icon.png")
    open(f"{OUT}/icn_vbush.bclim", "wb").write(mri.to_bclim(icon, f"{ROOT}/work/roller/icn_354.bclim"))


if __name__ == "__main__":
    main()
