"""A front view of a villager's face for painting: one image where the head's pattern lines up across the body
texture (b0: the head's sides and back, and the front for some species) and the face patches (e: upper face with
the eyes, m: lower face with the mouth), which the game draws over the head like decals.

Each patch has 8 eye / 6 mouth expression textures sharing one skin. split() separates that skin (pixels equal in
every expression, with the varying area filled from the skin around it) from each expression's drawing (the pixels
that differ from that skin). render() draws the head from the front (orthographic, x right, y up) and records which
part owns each canvas pixel; bake() writes painted canvas pixels back into the part's texture. Colour only: every
texture keeps its own alpha. Pure Python (the Blender add-on bundles it).
"""
import math

SCALE = 8                                   # canvas pixels per game unit
NEAR = 40                                   # an expression pixel this close (sum of |dRGB|) to the skin is skin

def split(textures, prefix):
    """-> (skin rows, {name: drawing rows with alpha 0 where it is skin}, names) for prefix "e" or "m", or None."""
    names = sorted(n for n in textures if n.startswith(prefix + "."))
    if not names: return None
    w, h, _ = textures[names[0]]
    stack = [textures[n][2] for n in names]
    fixed = [[all(s[y][x] == stack[0][y][x] for s in stack) for x in range(w)] for y in range(h)]
    skin = [[stack[0][y][x] if fixed[y][x] else None for x in range(w)] for y in range(h)]
    todo = [(x, y) for y in range(h) for x in range(w) if not fixed[y][x]]
    while todo:                                                 # fill the varying area from its neighbours
        nxt, done = [], []
        for x, y in todo:
            nb = [skin[y + dy][x + dx] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))
                  if 0 <= x + dx < w and 0 <= y + dy < h and skin[y + dy][x + dx] is not None]
            if nb: done.append((x, y, tuple(sum(c[i] for c in nb) // len(nb) for i in range(3)) + (stack[0][y][x][3],)))
            else: nxt.append((x, y))
        if not done: break
        for x, y, c in done: skin[y][x] = c
        todo = nxt
    for x, y in todo: skin[y][x] = stack[0][y][x]
    draw = {}
    for n, rows in zip(names, stack):
        draw[n] = [[(0, 0, 0, 0) if fixed[y][x] or sum(abs(rows[y][x][i] - skin[y][x][i]) for i in range(3)) < NEAR
                    else rows[y][x][:3] + (255,) for x in range(w)] for y in range(h)]
    return skin, draw, names

def compose(skin, drawing):
    """an expression texture: the drawing over the skin, keeping the skin's alpha."""
    return [[d[:3] + (s[3],) if d[3] else s for s, d in zip(sr, dr)] for sr, dr in zip(skin, drawing)]

class Face:
    def __init__(self, parts):
        """parts: cgfx_model.Part list (model space, rest pose)."""
        self.parts = {p.material: p for p in parts if p.material in ("b0", "e", "m")}
        e_m = [v for k in ("e", "m") if k in self.parts for v in self.parts[k].pos] or self.parts["b0"].pos
        x0, x1 = min(v[0] for v in e_m), max(v[0] for v in e_m)
        y0, y1 = min(v[1] for v in e_m), max(v[1] for v in e_m)
        pad = 0.3 * max(x1 - x0, y1 - y0)
        self.x0, self.y1 = x0 - pad, y1 + pad
        self.w = int(math.ceil((x1 - x0 + 2 * pad) * SCALE)); self.h = int(math.ceil((y1 - y0 + 2 * pad) * SCALE))

    def to_canvas(self, p):
        return (p[0] - self.x0) * SCALE, (self.y1 - p[1]) * SCALE

    def render(self, tex):
        """tex: part -> (w, h, rows) -> (canvas rows, owner rows: part name or None per pixel). The head first
        (front-facing triangles, nearest wins), then the patches over it (nearest patch wins)."""
        img = [[(0, 0, 0, 0)] * self.w for _ in range(self.h)]
        owner = [[None] * self.w for _ in range(self.h)]           # the part seen at each pixel
        for group in (("b0",), ("e", "m")):
            zb = [[-1e9] * self.w for _ in range(self.h)]
            for part in group:
                if part not in self.parts or part not in tex: continue
                p = self.parts[part]; w, h, rows = tex[part]
                for ids, pos, cv in self._tris(part):
                    if _normal_z(pos) <= 0.05: continue
                    uv = tri_uv(p, ids, w, h)
                    for cx, cy, b in _raster(cv, self.w, self.h):
                        z = sum(b[k] * pos[k][2] for k in range(3))
                        if z <= zb[cy][cx]: continue
                        tx = _texel(sum(b[k] * uv[k][0] for k in range(3)), w)
                        ty = _texel(sum(b[k] * uv[k][1] for k in range(3)), h)
                        zb[cy][cx] = z; img[cy][cx] = rows[ty][tx][:3] + (255,); owner[cy][cx] = part
        return img, owner

    def bake(self, canvas, owner, part, w, h, rows, changed=None, keep=None):
        """rows with the canvas colour written into every texel whose canvas pixel this part owns. changed: only
        canvas pixels in this set of (cx, cy) are written (the ones painted since the canvas was made); keep: texels
        (tx, ty) left alone (an expression's drawing)."""
        p = self.parts[part]; out = [list(r) for r in rows]
        for ids, pos, cv in self._tris(part):
            if _normal_z(pos) <= 0.05: continue
            uv = tri_uv(p, ids, w, h)
            for tx, ty, b in _raster_wrapped(uv, w, h):
                cx, cy = (int(sum(b[k] * cv[k][c] for k in range(3))) for c in (0, 1))
                if not (0 <= cx < self.w and 0 <= cy < self.h) or owner[cy][cx] != part: continue
                if changed is not None and (cx, cy) not in changed: continue
                if keep and (tx, ty) in keep: continue
                c = canvas[cy][cx]
                out[ty][tx] = c[:3] + (out[ty][tx][3],)
        return out

    def _tris(self, part):
        p = self.parts[part]
        for t in range(0, len(p.tris) - 2, 3):
            ids = p.tris[t:t + 3]; pos = [p.pos[i] for i in ids]
            yield ids, pos, [self.to_canvas(v) for v in pos]

def tri_uv(p, ids, w, h):
    """the triangle's UVs in texels (top row 0), moved by whole textures so it lies around 0..1 as one piece
    (a triangle at u -0.01 .. 0.02 stays small instead of spanning the texture)."""
    fu = math.floor(sum(p.uv[i][0] for i in ids) / 3); fv = math.floor(sum(p.uv[i][1] for i in ids) / 3)
    return [((p.uv[i][0] - fu) * w, (1 - (p.uv[i][1] - fv)) * h) for i in ids]

def _raster_wrapped(tri, w, h):
    """texels covered by a UV triangle that may reach past the texture's edges (they wrap)."""
    xs, ys = [a[0] for a in tri], [a[1] for a in tri]
    for y in range(int(math.floor(min(ys))), int(math.ceil(max(ys))) + 1):
        for x in range(int(math.floor(min(xs))), int(math.ceil(max(xs))) + 1):
            b = _bary((x + 0.5, y + 0.5), tri)
            if b: yield x % w, y % h, b

def _texel(x, n):
    return min(n - 1, max(0, int(x % n if x >= n or x < 0 else x)))

def _raster(tri, w, h):
    xs, ys = [a[0] for a in tri], [a[1] for a in tri]
    for y in range(max(0, int(min(ys))), min(h, int(math.ceil(max(ys))) + 1)):
        for x in range(max(0, int(min(xs))), min(w, int(math.ceil(max(xs))) + 1)):
            b = _bary((x + 0.5, y + 0.5), tri)
            if b: yield x, y, b

def _normal_z(pos):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pos
    nx = (by - ay) * (cz - az) - (bz - az) * (cy - ay); ny = (bz - az) * (cx - ax) - (bx - ax) * (cz - az)
    nz = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    l = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return nz / l

def _bary(p, tri):
    (x1, y1), (x2, y2), (x3, y3) = tri
    d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
    if abs(d) < 1e-12: return None
    a = ((y2 - y3) * (p[0] - x3) + (x3 - x2) * (p[1] - y3)) / d
    b = ((y3 - y1) * (p[0] - x3) + (x1 - x3) * (p[1] - y3)) / d
    c = 1 - a - b
    return (a, b, c) if a >= -1e-6 and b >= -1e-6 and c >= -1e-6 else None
