"""Test pieces for custom head wear (2026-11-18, step 1 of the head wear work; findings/headwear.md): stock files
from the ROM, recoloured so they can be told apart from the stock ones, with item.json:

  test_cap      the red cap turned purple        "type": "hat", "shape": "cap"  (hair cut flat under it)
  test_wig      the mohawk wig as it is          "type": "hat", "shape": "wig"  (its "h" parts: the hair colour)
  test_glasses  the blue glasses turned green    "type": "accessory"

-> mod/romfs/Item/Model/Custom/test_<name>/{model.bcres,item.json}

  python tools/build_test_headwear.py
"""
import colorsys
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cloth_tex  # noqa: E402

ROOT = r"C:/Projects/acnl-outdoor-furniture"
ROM = r"C:\Games\Azahar\roms\Animal Crossing - New Leaf - Welcome Amiibo USA.3ds"
OUT = f"{ROOT}/mod/romfs/Item/Model/Custom"


def rom_file(path):
    for line in open(f"{ROOT}/work/rx/romfs_files.txt", encoding="utf-8"):
        size, off, p = line.split(None, 2)
        if p.strip() == path:
            with open(ROM, "rb") as f:
                f.seek(int(off, 16))
                return f.read(int(size))
    raise FileNotFoundError(path)


def recolour(data, hue):
    """-> data with its (first) texture's coloured pixels turned to the hue (0-1); greys and alpha stay."""
    _, w, h, _, rows = cloth_tex.texture(data)
    out = []
    for r in rows:
        line = []
        for (cr, cg, cb, ca) in r:
            hh, s, v = colorsys.rgb_to_hsv(cr / 255, cg / 255, cb / 255)
            if s > 0.25:
                cr, cg, cb = (round(x * 255) for x in colorsys.hsv_to_rgb(hue, s, v))
            line.append((cr, cg, cb, ca))
        out.append(line)
    return cloth_tex.replace(data, out)


PIECES = [
    ("test_cap", "Item/Model/cap_cap_red.bcres", 0.78,
     {"name": "test cap", "type": "hat", "shape": "cap", "price": 480}),
    ("test_wig", "Item/Model/hlmt_wig_mohawk.bcres", None,
     {"name": "test wig", "type": "hat", "shape": "wig", "price": 1200}),
    ("test_glasses", "Item/Model/acc_glass_blu.bcres", 0.36,
     {"name": "test glasses", "type": "accessory", "price": 300}),
]


def main():
    for folder, src, hue, info in PIECES:
        data = rom_file(src)
        if hue is not None:
            data = recolour(data, hue)
        d = os.path.join(OUT, folder)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "model.bcres"), "wb").write(data)
        with open(os.path.join(d, "item.json"), "w", newline="\n") as fp:
            json.dump({"shop": False, "gifts": False, **info}, fp, indent=2)
            fp.write("\n")
        print(f"{folder}: {len(data)} bytes from {src}")


if __name__ == "__main__":
    main()
