"""ETC1 / ETC1A4 for 3DS textures (PICA200 layout), decode and encode.

Layout: the image is cut into 8x8 tiles (row by row); each tile holds four 4x4 blocks in Z order (top-left,
top-right, bottom-left, bottom-right). A block is a little-endian u64 (ETC1A4: a u64 of 4-bit alphas first).
Within a block, pixel (x, y) is entry x * 4 + y (column-major) for both the colour indices and the alphas.
Rows are stored top-down as decoded here; whether that is the image's top depends on the format's UV origin
(see the callers).
"""
import struct

TABLES = [(2, 8), (5, 17), (9, 29), (13, 42), (18, 60), (24, 80), (33, 106), (47, 183)]

def _clamp(v): return 0 if v < 0 else 255 if v > 255 else v
def _ext4(v): return (v << 4) | v
def _ext5(v): return (v << 3) | (v >> 2)

def decode_block(v):
    """64-bit ETC1 block -> 16 RGB tuples indexed [x * 4 + y]."""
    hi = v >> 32
    diff = (hi >> 1) & 1; flip = hi & 1
    if diff:
        r, g, b = (hi >> 27) & 31, (hi >> 19) & 31, (hi >> 11) & 31
        dr, dg, db = [((hi >> s) & 7) - (8 if (hi >> s) & 4 else 0) for s in (24, 16, 8)]
        c0 = (_ext5(r), _ext5(g), _ext5(b)); c1 = (_ext5(r + dr), _ext5(g + dg), _ext5(b + db))
    else:
        c0 = (_ext4((hi >> 28) & 15), _ext4((hi >> 20) & 15), _ext4((hi >> 12) & 15))
        c1 = (_ext4((hi >> 24) & 15), _ext4((hi >> 16) & 15), _ext4((hi >> 8) & 15))
    t0, t1 = (hi >> 5) & 7, (hi >> 2) & 7
    out = [None] * 16
    for x in range(4):
        for y in range(4):
            i = x * 4 + y
            second = (y >= 2) if flip else (x >= 2)
            base = c1 if second else c0
            tab = TABLES[t1 if second else t0]
            msb = (v >> (16 + i)) & 1; lsb = (v >> i) & 1
            mod = (tab[1] if msb else tab[0]) * (-1 if msb else 1) if False else \
                  [tab[0], tab[1], -tab[0], -tab[1]][(msb << 1) | lsb]
            out[i] = tuple(_clamp(c + mod) for c in base)
    return out

def _blocks(w, h):
    """(block x, block y) in storage order."""
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for by, bx in ((0, 0), (0, 4), (4, 0), (4, 4)):
                yield tx + bx, ty + by

def decode(data, w, h, alpha):
    """-> list of rows of RGBA tuples."""
    img = [[(0, 0, 0, 255)] * w for _ in range(h)]
    o = 0
    for bx, by in _blocks(w, h):
        a = struct.unpack_from("<Q", data, o)[0] if alpha else None
        if alpha: o += 8
        v = struct.unpack_from("<Q", data, o)[0]; o += 8
        px = decode_block(v)
        for x in range(4):
            for y in range(4):
                i = x * 4 + y
                al = ((a >> (4 * i)) & 15) * 17 if alpha else 255
                img[by + y][bx + x] = px[i] + (al,)
    return img

# ---- encoder (individual + differential modes, exhaustive over tables, both flips) -----------------------
def _avg(px):
    n = len(px)
    return tuple(sum(p[k] for p in px) / n for k in range(3))

def _best_table(px, base):
    """-> (error, table, indices) for pixels px (list of RGB) around base colour."""
    best = None
    for t, (a, b) in enumerate(TABLES):
        mods = (a, b, -a, -b)
        err = 0; idx = []
        for p in px:
            be = None
            for k, m in enumerate(mods):
                e = sum((_clamp(base[c] + m) - p[c]) ** 2 for c in range(3))
                if be is None or e < be[0]: be = (e, k)
            err += be[0]; idx.append(be[1])
            if best and err >= best[0]: break
        else:
            if best is None or err < best[0]: best = (err, t, idx)
    return best

def _shifts(a, quality):
    """base colours to try for a half block whose average is a: the average, and with quality > 1 also moved along the
    grey axis (the table's modifiers add the same amount to every channel, so the best base is often not the average)"""
    if quality <= 1: return [a]
    return [tuple(v + d for v in a) for d in range(-30, 31, 5)]

def encode_block(px, quality=1):
    """px: 16 RGB tuples indexed [x * 4 + y] -> 64-bit block."""
    best = None
    for flip in (0, 1):
        halves = [[], []]; pos = [[], []]
        for x in range(4):
            for y in range(4):
                s = (y >= 2) if flip else (x >= 2)
                halves[s].append(px[x * 4 + y]); pos[s].append(x * 4 + y)
        a0, a1 = _avg(halves[0]), _avg(halves[1])
        cands = []
        q4 = lambda c: tuple(min(15, max(0, round(v / 17))) for v in c)
        i0, i1 = q4(a0), q4(a1)
        cands.append((0, [_ext4(v) for v in i0], [_ext4(v) for v in i1], i0, i1))
        q5 = lambda c: tuple(min(31, max(0, round(v * 31 / 255))) for v in c)
        d0, d1 = q5(a0), q5(a1)
        dd = tuple(d1[k] - d0[k] for k in range(3))
        if all(-4 <= v <= 3 for v in dd):
            cands.append((1, [_ext5(v) for v in d0], [_ext5(v) for v in d1], d0, dd))
        if quality > 1:                                 # individual mode: each half's best base on its own
            def best_q(half, a, q, ext):
                b = None
                for c in _shifts(a, quality):
                    f = q(c); r = _best_table(half, [ext(v) for v in f])
                    if b is None or r[0] < b[0][0]: b = (r, f)
                for _ in range(2):                      # refine: with the chosen modifiers, the best base per channel
                    r, f = b                            # is the average of (pixel - its modifier)
                    ta, tb = TABLES[r[1]]; mods = (ta, tb, -ta, -tb)
                    c = tuple(sum(p[k] - mods[i] for p, i in zip(half, r[2])) / len(half) for k in range(3))
                    f2 = q(c); r2 = _best_table(half, [ext(v) for v in f2])
                    if r2[0] < r[0]: b = (r2, f2)
                    else: break
                return b
            (r0, i0), (r1, i1) = best_q(halves[0], a0, q4, _ext4), best_q(halves[1], a1, q4, _ext4)
            if r0[0] + r1[0] < (best[0] if best else 1 << 62):
                best = (r0[0] + r1[0], flip, 0, i0, i1, r0, r1, pos)
            (r0, d0), (r1, d1) = best_q(halves[0], a0, q5, _ext5), best_q(halves[1], a1, q5, _ext5)
            dd = tuple(d1[k] - d0[k] for k in range(3))
            if all(-4 <= v <= 3 for v in dd) and r0[0] + r1[0] < best[0]:
                best = (r0[0] + r1[0], flip, 1, d0, dd, r0, r1, pos)
        for diff, b0, b1, f0, f1 in cands:
            r0 = _best_table(halves[0], b0); r1 = _best_table(halves[1], b1)
            err = r0[0] + r1[0]
            if best is None or err < best[0]:
                best = (err, flip, diff, f0, f1, r0, r1, pos)
    err, flip, diff, f0, f1, r0, r1, pos = best
    hi = 0
    if diff:
        hi |= (f0[0] << 27) | ((f1[0] & 7) << 24) | (f0[1] << 19) | ((f1[1] & 7) << 16) | (f0[2] << 11) | ((f1[2] & 7) << 8)
    else:
        hi |= (f0[0] << 28) | (f1[0] << 24) | (f0[1] << 20) | (f1[1] << 16) | (f0[2] << 12) | (f1[2] << 8)
    hi |= (r0[1] << 5) | (r1[1] << 2) | (diff << 1) | flip
    lo = 0
    for (r, ps) in ((r0, pos[0]), (r1, pos[1])):
        for k, i in zip(r[2], ps):
            lo |= ((k >> 1) << (16 + i)) | ((k & 1) << i)
    return (hi << 32) | lo

def encode(img, w, h, alpha, quality=1):
    """img: rows of RGBA tuples (w and h multiples of 8) -> bytes. quality > 1: a slower, closer search."""
    out = bytearray()
    for bx, by in _blocks(w, h):
        px = [None] * 16; a = 0
        for x in range(4):
            for y in range(4):
                p = img[by + y][bx + x]
                px[x * 4 + y] = p[:3]
                a |= (min(15, (p[3] + 8) // 17) if len(p) > 3 else 15) << (4 * (x * 4 + y))
        if alpha: out += struct.pack("<Q", a)
        out += struct.pack("<Q", encode_block(px, quality))
    return bytes(out)
