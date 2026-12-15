"""A look at two posed actors with their REAL skinned meshes (the player's head, shirt, trousers, legs, shoes; a
villager's whole model), drawn with a small z-buffer in numpy: for judging a two-character animation (the hug) before
it goes into the game. Stick figures hid what looked wrong.

  import hug_view as hv
  P = hv.Actor.player()                       # once
  V = hv.Actor.villager("cat00")              # once per model
  img = hv.sheet([(P.posed(wq, pos), V.posed(vwq, vpos, place=(L, D)))], views=hv.VIEWS)   # PIL image

wq / pos: each bone's world rotation (x, y, z, w) and joint position by name, as build_hug_anim.fk gives them.
place=(L, D): the actor stands L to the +x side and D ahead (+z) of the first one, facing back at it.
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(__file__))
import cgfx_model as cm, cgfx_anim as ca

ROOT = r"C:/Projects/acnl-outdoor-furniture/work/romfs"
VIEWS = [("front-left", 35.0, 12.0), ("side", 90.0, 5.0), ("back-right", 215.0, 12.0), ("top", 0.0, 89.0)]


def qmat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Actor:
    def __init__(self, skel, parts, colours, textures=None):
        """parts: [(Part, colour key)]"""
        self.skel = skel
        self.names = [b.name for b in skel]
        self.bind_R = [np.array([[b.world[0], b.world[1], b.world[2]], [b.world[4], b.world[5], b.world[6]],
                                 [b.world[8], b.world[9], b.world[10]]]) for b in skel]
        self.bind_t = [np.array([b.world[3], b.world[7], b.world[11]]) for b in skel]
        V, B, W, T, C, UV, TEX = [], [], [], [], [], [], []
        self.tex = []
        base = 0
        for part, key in parts:
            n = len(part.pos)
            V += list(part.pos)
            for w in part.weights:
                w = sorted(w, key=lambda t: -t[1])[:4]
                tot = sum(wt for _, wt in w) or 1.0
                B.append([b for b, _ in w] + [0] * (4 - len(w)))
                W.append([wt / tot for _, wt in w] + [0.0] * (4 - len(w)))
            tex_id = -1
            if textures:
                for cand in (part.material, part.material + ".0", part.material + "0"):
                    if cand in textures:
                        w_, h_, rows = textures[cand]
                        self.tex.append(np.array(rows, dtype=np.float32)[:, :, :3] / 255.0)
                        tex_id = len(self.tex) - 1
                        break
            for k in range(0, len(part.tris) - 2, 3):
                T.append([base + part.tris[k], base + part.tris[k + 1], base + part.tris[k + 2]])
                C.append(colours.get(key, colours.get(part.material, (0.8, 0.8, 0.8))))
                TEX.append(tex_id)
            UV += [tuple(u[:2]) for u in part.uv]
            base += n
        self.V = np.array(V, dtype=np.float64)
        self.B = np.array(B, dtype=np.int64)
        self.W = np.array(W, dtype=np.float64)
        self.T = np.array(T, dtype=np.int64)
        self.C = np.array(C, dtype=np.float32)
        self.UV = np.array(UV, dtype=np.float32)
        self.TEX = np.array(TEX, dtype=np.int64)

    @staticmethod
    def player(hair="boy00a", tops="shtN"):
        sk = cm.load(ROOT + "/Player/sklt_mdl/Common.bcres")["skeleton"]
        parts = []
        for f, key in ((f"head_mdl/{hair}.bcres", "skin"), (f"tops_mdl/{tops}.bcres", "shirt"), ("btms_mdl/pntH.bcres", "pants"),
                       ("legs_mdl/Common.bcres", "skin"), ("shoe_mdl/nml.bcres", "shoes")):
            m = cm.load(ROOT + "/Player/" + f, attach_bone_name="head", bones=sk)
            for p in m["parts"]:
                k = key
                if f.startswith("head") and p.material == "e": k = "eye"
                if f.startswith("head") and p.material == "m": k = "mouth"
                parts.append((p, k))
        cols = dict(skin=(0.98, 0.80, 0.66), shirt=(0.30, 0.55, 0.90), pants=(0.25, 0.28, 0.45), shoes=(0.55, 0.30, 0.20),
                    eye=(0.12, 0.10, 0.10), mouth=(0.75, 0.30, 0.30))
        return Actor(sk, parts, cols)

    @staticmethod
    def villager(model):
        m = cm.load(ROOT + f"/Npc/Normal/Model/{model}.bcres")
        cols = dict(b0=(0.95, 0.75, 0.45), cloth=(0.90, 0.35, 0.40), e=(0.12, 0.10, 0.10), m=(0.75, 0.30, 0.30))
        return Actor(m["skeleton"], [(p, p.material) for p in m["parts"]], cols, m["textures"])

    def posed(self, wq, pos, place=None):
        """-> (vertices in the first actor's space, self)"""
        nb = len(self.skel)
        M = np.zeros((nb, 3, 3))
        t = np.zeros((nb, 3))
        for i, n in enumerate(self.names):
            R = qmat(wq[n]) @ self.bind_R[i].T
            M[i] = R
            t[i] = np.array(pos[n]) - R @ self.bind_t[i]
        out = np.zeros_like(self.V)
        for k in range(4):
            b = self.B[:, k]
            out += self.W[:, k:k + 1] * (np.einsum("nij,nj->ni", M[b], self.V) + t[b])
        if place is not None:
            L, D = place
            out = np.stack([L - out[:, 0], out[:, 1], D - out[:, 2]], axis=1)
        return out, self


def draw(posed, yaw, pitch, size=(300, 330), scale=6.2, centre=(0.0, 21.0, 4.0), bg=(250, 246, 232)):
    """orthographic: the camera looks at `centre` from yaw degrees round (0: from in front of the first actor, looking
    back at it along -z; 90: from its left side) and pitch degrees up"""
    W, H = size
    ya, pa = math.radians(yaw), math.radians(pitch)
    fwd = np.array([-math.sin(ya) * math.cos(pa), -math.sin(pa), -math.cos(ya) * math.cos(pa)])     # camera -> scene
    right = np.cross(fwd, np.array([0.0, 1.0, 0.0])); right /= np.linalg.norm(right)
    if abs(pitch) > 80: right = np.array([-1.0, 0.0, 0.0])
    up = np.cross(right, fwd)
    img = np.zeros((H, W, 3), dtype=np.float32); img[:] = np.array(bg, dtype=np.float32) / 255.0
    zb = np.full((H, W), 1e9, dtype=np.float32)
    light = -fwd * 0.75 + up * 0.55 + right * 0.3; light /= np.linalg.norm(light)
    c = np.array(centre)
    # the ground: a faint disc is not worth it; a line where y = 0 is drawn by the caller
    for verts, actor in posed:
        p = verts - c
        sx = W / 2 + (p @ right) * scale
        sy = H / 2 - (p @ up) * scale
        sz = p @ fwd
        tri = actor.T
        a, b, d = verts[tri[:, 0]], verts[tri[:, 1]], verts[tri[:, 2]]
        nrm = np.cross(b - a, d - a)
        ln = np.linalg.norm(nrm, axis=1); ln[ln == 0] = 1.0
        nrm /= ln[:, None]
        facing = nrm @ (-fwd)
        nrm[facing < 0] *= -1.0
        shade = 0.50 + 0.50 * np.clip(nrm @ light, 0.0, 1.0)
        for k in range(len(tri)):
            i0, i1, i2 = tri[k]
            x0, y0, x1, y1, x2, y2 = sx[i0], sy[i0], sx[i1], sy[i1], sx[i2], sy[i2]
            minx, maxx = int(max(0, math.floor(min(x0, x1, x2)))), int(min(W - 1, math.ceil(max(x0, x1, x2))))
            miny, maxy = int(max(0, math.floor(min(y0, y1, y2)))), int(min(H - 1, math.ceil(max(y0, y1, y2))))
            if minx > maxx or miny > maxy: continue
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-9: continue
            xs = np.arange(minx, maxx + 1) + 0.5
            ys = np.arange(miny, maxy + 1) + 0.5
            gx, gy = np.meshgrid(xs, ys)
            w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
            w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not inside.any(): continue
            z = w0 * sz[i0] + w1 * sz[i1] + w2 * sz[i2]
            sub = zb[miny:maxy + 1, minx:maxx + 1]
            m = inside & (z < sub)
            if not m.any(): continue
            sub[m] = z[m]
            ti = actor.TEX[k]
            if ti >= 0:
                tex = actor.tex[ti]
                u = w0 * actor.UV[i0, 0] + w1 * actor.UV[i1, 0] + w2 * actor.UV[i2, 0]
                v = w0 * actor.UV[i0, 1] + w1 * actor.UV[i1, 1] + w2 * actor.UV[i2, 1]
                th, tw = tex.shape[:2]
                px = np.clip((u[m] % 1.0) * tw, 0, tw - 1).astype(int)
                py = np.clip(((1.0 - v[m]) % 1.0) * th, 0, th - 1).astype(int)
                col = tex[py, px] * shade[k]
            else:
                col = actor.C[k] * shade[k]
            img[miny:maxy + 1, minx:maxx + 1][m] = col
    # edges: where the depth jumps, a darker line (reads better than flat shapes)
    dz = np.zeros_like(zb, dtype=bool)
    zz = np.where(zb > 1e8, 1e4, zb)
    dz[:, 1:] |= np.abs(zz[:, 1:] - zz[:, :-1]) > 1.6
    dz[1:, :] |= np.abs(zz[1:, :] - zz[:-1, :]) > 1.6
    img[dz] *= 0.45
    out = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    if abs(pitch) < 60:
        gy = H / 2 - (np.array([0.0, 0.0, 0.0]) - c) @ up * scale
        ImageDraw.Draw(out).line([(0, gy), (W, gy)], fill=(190, 170, 140))
    return out


def sheet(frames, views=VIEWS, labels=None, size=(300, 330), scale=6.2, centre=(0.0, 21.0, 4.0)):
    """frames: [[posed, posed, ...], ...] -> one picture: a column per frame, a row per view"""
    W, H = size
    out = Image.new("RGB", (W * len(frames), H * len(views)), (250, 246, 232))
    d = ImageDraw.Draw(out)
    for i, posed in enumerate(frames):
        for j, (name, yaw, pitch) in enumerate(views):
            out.paste(draw(posed, yaw, pitch, size, scale, centre), (i * W, j * H))
            d.text((i * W + 4, j * H + 3), (labels[i] + "  " if labels else "") + name, fill=(90, 60, 30))
    return out
