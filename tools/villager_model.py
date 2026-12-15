"""Custom villager models: a stock villager's .bcres with its textures replaced (same names, sizes and format).

Villager textures are all ETC1A4 (format 13): b0 (body, 64x128 or 64x256), e.0..e.7 (eye expressions, 64x32),
m.0.. (mouths, 64x32, some species). Rows are top row first, as cgfx_model.decode_texture gives them.
"""
import struct
try:
    from . import cgfx_model as cm, etc1
except ImportError:
    import cgfx_model as cm, etc1

def textures(data):
    """name -> (width, height, format, offset of the image data, size)."""
    rd = cm.R(data); out = {}
    for name, o in rd.sections()[1]:
        if rd.d[o + 4:o + 8] != b"TXOB" or rd.u32(o) != 0x20000011: continue
        img = rd.rel(o + 0x38)
        out[name] = (rd.u32(o + 0x1c), rd.u32(o + 0x18), rd.u32(o + 0x34), rd.rel(img + 0xc), rd.u32(img + 8))
    return out

def replace_textures(data, new):
    """new: name -> rows (top first) of (r, g, b, a). -> bytes with those textures re-encoded in place."""
    out = bytearray(data)
    have = textures(data)
    for name, rows in new.items():
        w, h, fmt, at, size = have[name]
        assert fmt in (12, 13), f"{name}: format {fmt} not supported"
        assert len(rows) == h and all(len(r) == w for r in rows), f"{name}: needs {w}x{h}"
        enc = etc1.encode(rows, w, h, fmt == 13)
        assert len(enc) == size, (name, len(enc), size)
        out[at:at + size] = enc
    return bytes(out)
