"""Write dist/ACNL_Pattern_Palette.act: New Leaf's 159 pattern colours as an Adobe Color Table (Photoshop's Color Table dialog, Load).

The colours are Pattern Vault's (native/colors.h, main.c): 16 groups of 9, in the game's order, then the 15 greys, light to dark. A .act
is 256 RGB triplets, then two big-endian shorts: how many entries are used, and the transparent one (0xFFFF: none).
"""
import re, struct
from PIL import Image, ImageDraw
ROOT = r"C:/Projects/acnl-outdoor-furniture"
COLORS = r"C:/Projects/acnl_pattern_vault/handoff_readmeplease/native/colors.h"
GRAYS = (255, 236, 218, 200, 182, 163, 145, 127, 109, 91, 72, 54, 36, 18, 0)
hexes = re.findall(r'"([0-9A-Fa-f]{6})"', open(COLORS, encoding="utf-8-sig").read())
assert len(hexes) == 16 * 9, len(hexes)
pal = [tuple(bytes.fromhex(h)) for h in hexes] + [(g, g, g) for g in GRAYS]
assert len(pal) == 159
data = b"".join(bytes(c) for c in pal).ljust(768, b"\0") + struct.pack(">HH", len(pal), 0xFFFF)
open(f"{ROOT}/dist/ACNL_Pattern_Palette.act", "wb").write(data)
S = 24
img = Image.new("RGB", (9 * S + 8 + 2 * S, 16 * S), (255, 255, 255))
d = ImageDraw.Draw(img)
for i, c in enumerate(pal[:144]):
    d.rectangle([(i % 9) * S, (i // 9) * S, (i % 9) * S + S - 1, (i // 9) * S + S - 1], fill=c)
for i, c in enumerate(pal[144:]):
    d.rectangle([9 * S + 8, i * S, 9 * S + 8 + 2 * S - 1, i * S + S - 1], fill=c)
img.save(f"{ROOT}/dist/ACNL_Pattern_Palette_preview.png")
print("wrote", len(data), "bytes,", len(pal), "colours,", len(set(pal)), "different")
