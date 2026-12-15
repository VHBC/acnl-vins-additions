"""Clothing textures: Item/Model/tops_*.bcres ("cloth", 32x128 RGBA4: tops and dresses) and btms_*.bcres ("btms",
32x64 ETC1A4: pants, shorts, skirts). A custom piece of clothing is a stock one's file with the pixels replaced.
The meshes are shared: Player/tops_mdl/<shape>.bcres, Player/btms_mdl/<shape>.bcres (Item.bin +0x0f = 0x18 + the
mesh's index in Outfit.bin: onpL onpH onpN shtL shtH shtN onpW shtH_nml pntL pntH skt).

  python tools/cloth_tex.py get <file.bcres> <out.png>
  python tools/cloth_tex.py put <file.bcres> <in.png> <out.bcres>
"""
import sys
try:
    from . import cgfx_model as cm, etc1, villager_model as vm
except ImportError:
    import cgfx_model as cm, etc1, villager_model as vm

# shapes: (json "type", json "shape") -> (Item.bin +0x0f, mesh file under Player/, texture size)
SHAPES = {
    ("top", "short"): (0x1c, "tops_mdl/shtH", 32, 128), ("top", "long"): (0x1b, "tops_mdl/shtL", 32, 128),
    ("top", "sleeveless"): (0x1d, "tops_mdl/shtN", 32, 128),
    ("dress", "short"): (0x19, "tops_mdl/onpH", 32, 128), ("dress", "long"): (0x18, "tops_mdl/onpL", 32, 128),
    ("dress", "sleeveless"): (0x1a, "tops_mdl/onpN", 32, 128),
    ("bottoms", "pants"): (0x20, "btms_mdl/pntL", 32, 64), ("bottoms", "shorts"): (0x21, "btms_mdl/pntH", 32, 64),
    ("bottoms", "skirt"): (0x22, "btms_mdl/skt", 32, 64),
}

def texture(data):
    """-> (name, width, height, format, rows top first)."""
    for name, (w, h, fmt, at, size) in vm.textures(data).items():
        return name, w, h, fmt, cm.decode_texture(data[at:at + size], w, h, fmt)
    raise ValueError("no texture")

def encode_rgba4(rows, w, h):
    out = bytearray(w * h * 2)
    q = lambda v: max(0, min(15, (v * 15 + 127) // 255))
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            tile = ((ty // 8) * (w // 8) + tx // 8) * 64
            for y in range(8):
                for x in range(8):
                    r, g, b, a = rows[ty + y][tx + x]
                    v = q(r) << 12 | q(g) << 8 | q(b) << 4 | q(a)
                    o = (tile + cm._morton(x, y)) * 2
                    out[o] = v & 0xff; out[o + 1] = v >> 8
    return bytes(out)

def replace(data, rows):
    """-> data with its texture's pixels replaced by rows (top first, its size)."""
    for name, (w, h, fmt, at, size) in vm.textures(data).items():
        assert len(rows) == h and all(len(r) == w for r in rows), f"needs {w}x{h}"
        if fmt == 4: enc = encode_rgba4(rows, w, h)
        elif fmt in (12, 13): enc = etc1.encode(rows, w, h, fmt == 13, quality=2)   # (small: the close search)
        else: raise ValueError(f"format {fmt}")
        assert len(enc) == size
        out = bytearray(data); out[at:at + size] = enc
        return bytes(out)
    raise ValueError("no texture")

if __name__ == "__main__":
    from PIL import Image
    if sys.argv[1] == "get":
        name, w, h, fmt, rows = texture(open(sys.argv[2], "rb").read())
        im = Image.new("RGBA", (w, h)); im.putdata([p for r in rows for p in r]); im.save(sys.argv[3])
        print(name, w, h, fmt)
    else:
        data = open(sys.argv[2], "rb").read()
        im = Image.open(sys.argv[3]).convert("RGBA"); w, h = im.size; px = list(im.getdata())
        open(sys.argv[4], "wb").write(replace(data, [px[y * w:(y + 1) * w] for y in range(h)]))
