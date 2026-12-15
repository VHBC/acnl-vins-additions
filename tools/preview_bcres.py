"""Render a custom furniture model (written by bcres_writer) to a PNG for a quick check, no game needed.

usage: preview_bcres.py model.bcres out.png
Three-quarter view from the front-right-above (the game's front is +Z), flat-shaded with the texture, a tile
grid on the floor. Reads only the template-shaped models bcres_writer produces.
"""
import math, struct, sys
from PIL import Image, ImageDraw
sys.path.insert(0, __import__("os").path.dirname(__file__))
import bcres_writer, etc1

def load(path):
    d = open(path, "rb").read()
    t = bcres_writer.Template(d)
    u = lambda o: struct.unpack_from("<I", d, o)[0]
    vb_size, vb_raw = u(t.vb + 0x14), t.vb + 0x18 + u(t.vb + 0x18)
    V = [struct.unpack_from("<3f2f3b", d, vb_raw + 24 * i) for i in range(vb_size // 24)]
    fmt, isz, iraw = u(t.fdesc), u(t.fdesc + 8), t.fdesc + 0xc + u(t.fdesc + 0xc)
    I = list(d[iraw:iraw + isz]) if fmt == 0x1401 else list(struct.unpack_from(f"<{isz // 2}H", d, iraw))
    h, w, size = u(t.img), u(t.img + 4), u(t.img + 8)
    traw = t.img + 0xc + u(t.img + 0xc)
    rows = etc1.decode(d[traw:traw + size], w, h, True)       # storage order: top row first
    return V, I, rows, w, h

def render(path, out, W=480, H=400):
    V, I, tex, tw, th = load(path)
    ay, ax = math.radians(35), math.radians(25)
    def proj(p):
        x, y, z = p
        x, z = x * math.cos(ay) + z * math.sin(ay), -x * math.sin(ay) + z * math.cos(ay)
        y, z = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax)
        return x, y, z
    pts = [proj(v[:3]) for v in V]
    xs = [p[0] for p in pts] + [-40, 40]; ys = [p[1] for p in pts] + [-20, 40]
    s = min(W / (max(xs) - min(xs) + 10), H / (max(ys) - min(ys) + 10))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    scr = lambda p: (W / 2 + (p[0] - cx) * s, H / 2 - (p[1] - cy) * s)
    img = Image.new("RGB", (W, H), (60, 60, 70)); dr = ImageDraw.Draw(img)
    for gx in range(-64, 65, 32):                               # floor grid, 1 tile = 32
        dr.line([scr(proj((gx, 0, -64))), scr(proj((gx, 0, 64)))], fill=(90, 90, 100))
        dr.line([scr(proj((-64, 0, gx))), scr(proj((64, 0, gx)))], fill=(90, 90, 100))
    dr.line([scr(proj((0, 0, 0))), scr(proj((0, 0, 48)))], fill=(255, 80, 80), width=2)   # +Z = front
    light = (0.4, 0.8, 0.45)
    tris = []
    for k in range(0, len(I), 3):
        a, b, c = I[k:k + 3]
        pa, pb, pc = pts[a], pts[b], pts[c]
        cross = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
        if cross <= 0: continue                                 # back face (counter-clockwise = front)
        u = (V[a][3] + V[b][3] + V[c][3]) / 3; v = (V[a][4] + V[b][4] + V[c][4]) / 3
        tx = int(u * tw) % tw; ty = int((1 - v) * th) % th      # stored top row first, v = 0 at the bottom
        col = tex[ty][tx]
        n = [(V[a][5 + i] + V[b][5 + i] + V[c][5 + i]) / 381 for i in range(3)]
        l = 0.45 + 0.55 * max(0, sum(n[i] * light[i] for i in range(3)))
        tris.append(((pa[2] + pb[2] + pc[2]) / 3, [scr(pa), scr(pb), scr(pc)], tuple(int(col[i] * l) for i in range(3))))
    for _, poly, col in sorted(tris, key=lambda t: t[0]):
        dr.polygon(poly, fill=col)
    img.save(out)

if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
