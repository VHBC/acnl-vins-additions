"""Build C:/Projects/acnl-blender/addons/vins_cloth/cloth_index.json: the game's tops, dresses and bottoms for the clothing add-on to start
from: [{id, name, type, shape, model}], with type / shape as item.json uses them (tools/cloth_tex.py SHAPES) and model
the texture file (Item/Model/<model>.bcres). Names from the game's STR_Item_name (tools/villager_data.py).

  python tools/build_cloth_index.py [game romfs]
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import villager_data as vd
from cloth_tex import SHAPES
ROOT = r"C:/Projects/acnl-outdoor-furniture"
GAME = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/work/romfs"
BY_CODE = {code: key for key, (code, _, _, _) in SHAPES.items()}

def main():
    code = open(f"{ROOT}/work/code.bin", "rb").read()
    item = open(os.path.join(GAME, "Item", "Param", "Item.bin"), "rb").read()
    g = vd.Game(GAME)
    out = []
    for i in range(0x2495, 0x2777):
        r = item[(i - 0x2000) * 30:(i - 0x2000) * 30 + 30]
        if r[0xa] not in (6, 7, 9) or r[0xf] not in BY_CODE: continue
        p = struct.unpack_from("<I", code, 0x871ac4 + 4 * (i - 0x2000) - 0x100000)[0]
        model = code[p - 0x100000:code.index(b"\0", p - 0x100000)].decode()
        if not os.path.isfile(os.path.join(GAME, "Item", "Model", model + ".bcres")): continue
        typ, shape = BY_CODE[r[0xf]]
        out.append(dict(id=i, name=g.item_name(i) or model, type=typ, shape=shape, model=model,
                        gender=r[0x1a], style=r[0x15] & 15, colors=r[0x18], price=r[2] | r[3] << 8))
    dst = f"C:/Projects/acnl-blender/addons/vins_cloth/cloth_index.json"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    json.dump(out, open(dst, "w", newline="\n"), indent=0)
    print(f"wrote {dst}: {len(out)} pieces of clothing")

if __name__ == "__main__":
    main()
