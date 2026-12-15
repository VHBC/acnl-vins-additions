"""3DS BCLIM textures (Layout/*.arc timg/*.bclim) <-> PNG.

  python tools/bclim.py topng <in.bclim> <out.png>
  python tools/bclim.py frompng <in.png> <out.bclim>     (RGBA8; width/height must be powers of two, >= 8)
  python tools/bclim.py dumparc <file.arc> <outdir>      every texture of a layout archive as PNG
"""
import os, struct, sys
from PIL import Image

FMT = {0: "L8", 1: "A8", 2: "LA4", 3: "LA8", 4: "HILO8", 5: "RGB565", 6: "RGB8", 7: "RGBA5551",
       8: "RGBA4", 9: "RGBA8", 10: "ETC1", 11: "ETC1A4", 12: "L4", 13: "A4"}
BPP = {0: 8, 1: 8, 2: 8, 3: 16, 4: 16, 5: 16, 6: 24, 7: 16, 8: 16, 9: 32, 10: 4, 11: 8, 12: 4, 13: 4}

def morton(i):                    # index inside an 8x8 tile -> (x, y)
    x = (i & 1) | ((i >> 1) & 2) | ((i >> 2) & 4)
    y = ((i >> 1) & 1) | ((i >> 2) & 2) | ((i >> 3) & 4)
    return x, y

def header(d):
    i = d.rfind(b"imag")
    w, h, fmt = struct.unpack_from("<HHI", d, i + 8)
    return w, h, fmt

ETC_MOD = [(2, 8), (5, 17), (9, 29), (13, 42), (18, 60), (24, 80), (33, 106), (47, 183)]
def etc1_block(block):            # 64-bit little-endian ETC1 block -> 16 RGB tuples [x][y]
    hi, lo = block >> 32, block & 0xFFFFFFFF
    diff, flip = (hi >> 1) & 1, hi & 1
    if diff:
        def ext5(v): return (v << 3) | (v >> 2)
        r1, g1, b1 = (hi >> 27) & 31, (hi >> 19) & 31, (hi >> 11) & 31
        def s3(v): return v - 8 if v & 4 else v
        r2, g2, b2 = r1 + s3((hi >> 24) & 7), g1 + s3((hi >> 16) & 7), b1 + s3((hi >> 8) & 7)
        c1 = (ext5(r1), ext5(g1), ext5(b1)); c2 = (ext5(r2 & 31), ext5(g2 & 31), ext5(b2 & 31))
    else:
        def ext4(v): return (v << 4) | v
        c1 = (ext4((hi >> 28) & 15), ext4((hi >> 20) & 15), ext4((hi >> 12) & 15))
        c2 = (ext4((hi >> 24) & 15), ext4((hi >> 16) & 15), ext4((hi >> 8) & 15))
    t1, t2 = (hi >> 5) & 7, (hi >> 2) & 7
    out = [[None] * 4 for _ in range(4)]
    for x in range(4):
        for y in range(4):
            k = x * 4 + y
            sub = (y >= 2) if flip else (x >= 2)
            base, tab = (c2, t2) if sub else (c1, t1)
            idx = ((lo >> k) & 1) | (((lo >> (k + 16)) & 1) << 1)
            m = ETC_MOD[tab]
            mod = [m[0], m[1], -m[0], -m[1]][idx]
            out[x][y] = tuple(max(0, min(255, c + mod)) for c in base)
    return out

def decode(d):
    w, h, fmt = header(d)
    img = Image.new("RGBA", (w, h))
    px = img.load()
    if fmt in (10, 11):
        pos = 0
        for ty in range(0, h, 8):
            for tx in range(0, w, 8):
                for b in range(4):
                    bx, by = tx + (b & 1) * 4, ty + (b >> 1) * 4
                    alpha = None
                    if fmt == 11:
                        alpha = struct.unpack_from("<Q", d, pos)[0]; pos += 8
                    blk = struct.unpack_from("<Q", d, pos)[0]; pos += 8
                    cols = etc1_block(blk)
                    for x in range(4):
                        for y in range(4):
                            a = 255 if alpha is None else ((alpha >> ((x * 4 + y) * 4)) & 15) * 17
                            r, g, bb = cols[x][y]
                            px[bx + x, by + y] = (r, g, bb, a)
    else:
        bpp = BPP[fmt]; pos = 0
        for ty in range(0, h, 8):
            for tx in range(0, w, 8):
                for i in range(64):
                    x, y = morton(i); X, Y = tx + x, ty + y
                    if bpp == 4:
                        v = (d[pos >> 1] >> ((pos & 1) * 4)) & 15; pos += 1
                        if fmt == 12: px[X, Y] = (v * 17,) * 3 + (255,)
                        else: px[X, Y] = (0, 0, 0, v * 17)          # A4: the GPU reads black + alpha
                        continue
                    n = bpp // 8; v = int.from_bytes(d[pos:pos + n], "little"); pos += n
                    if fmt == 0: px[X, Y] = (v, v, v, 255)
                    elif fmt == 1: px[X, Y] = (0, 0, 0, v)                          # A8: black + alpha
                    elif fmt == 2: l = (v >> 4) * 17; px[X, Y] = (l, l, l, (v & 15) * 17)
                    elif fmt == 3: l = v >> 8; px[X, Y] = (l, l, l, v & 255)
                    elif fmt == 4: px[X, Y] = (v >> 8, v & 255, 0, 255)
                    elif fmt == 5: px[X, Y] = (((v >> 11) & 31) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31, 255)
                    elif fmt == 6: px[X, Y] = ((v >> 16) & 255, (v >> 8) & 255, v & 255, 255)
                    elif fmt == 7: px[X, Y] = (((v >> 11) & 31) * 255 // 31, ((v >> 6) & 31) * 255 // 31, ((v >> 1) & 31) * 255 // 31, 255 if v & 1 else 0)
                    elif fmt == 8: px[X, Y] = (((v >> 12) & 15) * 17, ((v >> 8) & 15) * 17, ((v >> 4) & 15) * 17, (v & 15) * 17)
                    elif fmt == 9: px[X, Y] = ((v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255)
    return img          # row 0 = the top of the picture as layouts draw it with the stock UVs (0,0 top-left)

def encode_rgba8(img, template=None):
    """PNG -> BCLIM RGBA8. The header/footer is taken from template (a .bclim) or built here."""
    img = img.convert("RGBA")
    w, h = img.size
    assert w >= 8 and h >= 8 and w & (w - 1) == 0 and h & (h - 1) == 0, "width/height: powers of two"
    px = img.load(); data = bytearray()
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for i in range(64):
                x, y = morton(i); r, g, b, a = px[tx + x, ty + y]
                data += bytes((a, b, g, r))
    footer = b"CLIM" + struct.pack("<HHIIHH", 0xFEFF, 0x14, 0x02020000, len(data) + 0x28, 1, 0)
    footer += b"imag" + struct.pack("<IHHI", 0x10, w, h, 9) + struct.pack("<I", len(data))
    return bytes(data) + footer

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "topng":
        decode(open(sys.argv[2], "rb").read()).save(sys.argv[3])
    elif cmd == "frompng":
        open(sys.argv[3], "wb").write(encode_rgba8(Image.open(sys.argv[2])))
    elif cmd == "dumparc":
        sys.path.insert(0, os.path.dirname(__file__)); import darc
        d, files = darc.read(sys.argv[2]); os.makedirs(sys.argv[3], exist_ok=True)
        for p, off, size in files:
            if p.endswith(".bclim"):
                data = d[off:off + size]; w, h, fmt = header(data)
                out = os.path.join(sys.argv[3], os.path.basename(p)[:-6] + ".png")
                decode(data).save(out); print(f"{os.path.basename(out)}  {w}x{h}  {FMT.get(fmt, fmt)}")
