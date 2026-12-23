"""Draws the raised ground of cliff_dump's output, with the game's own textures, unrolled or on the drum.
usage: draw.py out.bin picture.png tile_x tile_y [season] [back] [up]     (looks north at that tile)"""
import math, struct, sys, os
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cgfx_model as M
T = 'work/cliffs/romfs/Bg/Outdoor/Textures/'
def tex(f, n):
    w, h, rows = M.load(T + f)['textures'][n][:3]
    return np.array(rows, dtype=np.float32)[..., :4] / 255
def main():
    d = open(sys.argv[1], 'rb').read(); tx, ty = float(sys.argv[3]), float(sys.argv[4])
    season = sys.argv[5] if len(sys.argv) > 5 else '02'
    back, up = (float(sys.argv[6]) if len(sys.argv) > 6 else 330), (float(sys.argv[7]) if len(sys.argv) > 7 else 330)
    made, w, h = struct.unpack_from('<3i', d); o = 12 + w * h; parts = []
    have = set()
    while True:
        ax = struct.unpack_from('<i', d, o)[0]
        if ax < 0: break
        ay = struct.unpack_from('<i', d, o + 4)[0]; o += 8; have.add((ax, ay))
        for k in range(2):
            nv, ni = struct.unpack_from('<2i', d, o); o += 8
            v = np.frombuffer(d, '<f4', nv * 9, o).reshape(nv, 9).copy(); o += nv * 36
            i = np.frombuffer(d, '<u2', ni, o).reshape(-1, 3); o += ni * 2
            parts.append((k, ax, ay, v, i))
    R = 376.92 + 112
    for ay in range(h // 16):                       # plain grass where nothing is raised
        for ax in range(w // 16):
            if (ax, ay) in have: continue
            v = []
            for r in range(9):
                for x in (0, 512):
                    t = r * 64 * math.pi / 3 / 512; v.append((x, R * math.cos(t), R * math.sin(t), 0, math.cos(t), math.sin(t), x / 32, 16 - r * 2, 1))
            i = [q for r in range(8) for q in ((r*2, r*2+2, r*2+3), (r*2, r*2+3, r*2+1))]
            parts.append((0, ax, ay, np.array(v, np.float32), np.array(i)))
    gt = tex('grassA/season%s.bcres' % season, 'tex_grass'); rt = tex('cliffA.bcres', 'tex_cliff01')
    W, H = 960, 576; img = np.full((H, W, 3), (0.45, 0.65, 0.9), np.float32); zb = np.full((H, W), 1e9, np.float32)
    cx, cz = tx * 32, ty * 32; fov = 1.0 / math.tan(math.radians(17))
    turn = cz * math.pi / 3 / 512                  # the drum turned so that the tile is on top
    cam = np.array([cx, R + up, back]); aim = np.array([cx, R + 20, 0]); f = aim - cam; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    L = np.array([-0.35, 0.8, 0.5]); L /= np.linalg.norm(L)
    for k, ax, ay, v, idx in sorted(parts, key=lambda p: p[0]):
        a = ay * math.pi / 3 - turn; c, s = math.cos(a), math.sin(a)
        def spin(p): return np.stack([p[:, 0], p[:, 1] * c - p[:, 2] * s, p[:, 1] * s + p[:, 2] * c], 1)
        p = spin(v[:, :3]); p[:, 0] += ax * 512; n = spin(v[:, 3:6]); q = p - cam
        X, Y, Z = q @ r, q @ u, q @ f
        light = 0.5 + 0.62 * np.clip(n @ L, 0, 1)
        t = gt if k == 0 else rt
        for tri in idx:
            z = Z[tri]
            if (z < 20).any() or (z > 1400).any(): continue
            sx = W / 2 + X[tri] / z * fov * H / 2; sy = H / 2 - Y[tri] / z * fov * H / 2
            ar = (sx[1]-sx[0])*(sy[2]-sy[0]) - (sy[1]-sy[0])*(sx[2]-sx[0])
            if ar >= 0: continue                    # (its back)
            x0, x1, y0, y1 = max(0, int(sx.min())), min(W, int(sx.max()) + 2), max(0, int(sy.min())), min(H, int(sy.max()) + 2)
            if x0 >= x1 or y0 >= y1: continue
            gy, gx = np.mgrid[y0:y1, x0:x1]; gx = gx + .5; gy = gy + .5
            b1 = ((gx-sx[0])*(sy[2]-sy[0]) - (gy-sy[0])*(sx[2]-sx[0])) / ar; b2 = ((sx[1]-sx[0])*(gy-sy[0]) - (sy[1]-sy[0])*(gx-sx[0])) / ar; b0 = 1-b1-b2
            m = (b0 >= -1e-4) & (b1 >= -1e-4) & (b2 >= -1e-4)
            iz = b0/z[0] + b1/z[1] + b2/z[2]; zz = 1/np.maximum(iz, 1e-9); m &= zz < zb[y0:y1, x0:x1] + (0.6 if k else 0)
            if not m.any(): continue
            per = lambda col: (b0*v[tri[0],col]/z[0] + b1*v[tri[1],col]/z[1] + b2*v[tri[2],col]/z[2]) * zz
            th, tw = t.shape[:2]; U = (per(6) * tw).astype(int) % tw; V = ((1 - per(7)) * th).astype(int) % th
            tc = t[V, U]; li = ((b0*light[tri[0]]/z[0] + b1*light[tri[1]]/z[1] + b2*light[tri[2]]/z[2]) * zz)[..., None]
            al = (np.clip(per(8), 0, 1)[..., None] if k else 1.0); col = np.clip(tc[..., :3] * li, 0, 1)
            reg = img[y0:y1, x0:x1]; reg[m] = (col*al + reg*(1-al))[m]
            if k == 0: zb[y0:y1, x0:x1][m] = zz[m]
            else: sel = m & (al[..., 0] > .5); zb[y0:y1, x0:x1][sel] = zz[sel]
    Image.fromarray((img * 255).astype(np.uint8)).save(sys.argv[2])
main()
