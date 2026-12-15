"""The pattern roller's pocket icon (icn_vroll.bclim, 32x32 ETC1A4 like the game's icn_NNN), drawn from its model.

The game's tool icons are small rendered pictures with soft two-tone shading and a dark outline, lying on a diagonal
(the shovel, the axe). This renders work/roller/roller_mesh.json (build_roller_model.py) the same way: smooth normals,
a soft key light from the top left, a rim of shade; big, then shrunk to 30x30 and given a one-pixel dark outline.

usage: make_roller_icon.py [--sheet]   (--sheet: a contact sheet of view angles to choose from)
writes work/roller/icon.png, icon_big.png and work/roller/icn_vroll.bclim (header from the game's icn_354.bclim).
"""
import json, math, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(__file__))
import etc1, bclim
import build_roller_model as brm

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(os.path.dirname(HERE), "work", "roller")
# the view: yaw round the held tool's up axis, pitch down onto it, roll of the picture (the diagonal)
VIEW = (-38.0, 25.0, -20.0)
ICON_WIRE, ICON_GRIP = 0.85, 1.15       # the thin parts drawn fatter
ICON_QUILT = (4, 3)                      # the sleeve's squares, as the model's (the icon is not compressed: below)
OUTLINE_K = 0.30                         # the outline: the colour inside it, darker (the game's icons are tinted)
OUTLINE = (58, 40, 34)                   # (where nothing is next to it)


def rot(axis, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    x, y, z = axis
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


def render(view, size=256):
    bm = brm.build_mesh(wire=ICON_WIRE, grip_k=ICON_GRIP)
    mesh = {"v": bm.v, "t": bm.t}
    tex = np.asarray(brm.paint(ICON_QUILT).convert("RGB"), dtype=np.float32) / 255.0
    P = np.array([v[0] for v in mesh["v"]]); UV = np.array([v[1] for v in mesh["v"]]); N = np.array([v[2] for v in mesh["v"]])
    T = np.array(mesh["t"]).reshape(-1, 3)
    # the held tool as carried: -X is up. Turn so up is +Y, then the view.
    hold = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], dtype=float).T   # x -> -y ... (columns)
    hold = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])  # model -> world: (x, y, z) -> (y, -x, z)
    yaw, pitch, roll = view
    R = rot((0, 0, 1), roll) @ rot((1, 0, 0), pitch) @ rot((0, 1, 0), yaw) @ hold
    p = P @ R.T; n = N @ R.T
    lo, hi = p.min(0), p.max(0)
    c = (lo + hi) / 2
    span = max(hi[0] - lo[0], hi[1] - lo[1])
    sc = size * 0.98 / span
    sx = size / 2 + (p[:, 0] - c[0]) * sc
    sy = size / 2 - (p[:, 1] - c[1]) * sc
    sz = -(p[:, 2])                       # the camera looks along -z: nearer = bigger z
    img = np.zeros((size, size, 3), np.float32); alpha = np.zeros((size, size), np.float32)
    zb = np.full((size, size), 1e9, np.float32)
    L = np.array([-0.45, 0.75, 0.55]); L /= np.linalg.norm(L)
    th, tw = tex.shape[:2]
    for i0, i1, i2 in T:
        x0, y0, x1, y1, x2, y2 = sx[i0], sy[i0], sx[i1], sy[i1], sx[i2], sy[i2]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if den >= -1e-9:                  # back faces (counter-clockwise in the model = clockwise here, y down)
            continue
        minx, maxx = int(max(0, math.floor(min(x0, x1, x2)))), int(min(size - 1, math.ceil(max(x0, x1, x2))))
        miny, maxy = int(max(0, math.floor(min(y0, y1, y2)))), int(min(size - 1, math.ceil(max(y0, y1, y2))))
        if minx > maxx or miny > maxy:
            continue
        gx, gy = np.meshgrid(np.arange(minx, maxx + 1) + 0.5, np.arange(miny, maxy + 1) + 0.5)
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        z = w0 * sz[i0] + w1 * sz[i1] + w2 * sz[i2]
        sub = zb[miny:maxy + 1, minx:maxx + 1]
        m = inside & (z < sub)
        if not m.any():
            continue
        sub[m] = z[m]
        nn = w0[m, None] * n[i0] + w1[m, None] * n[i1] + w2[m, None] * n[i2]
        nn /= np.linalg.norm(nn, axis=1)[:, None]
        d = nn @ L
        # two-tone with a soft step, a little rim darkening where the surface turns away
        lit = 0.62 + 0.42 * np.clip((d + 0.10) / 0.40, 0, 1)
        rim = np.clip(nn[:, 2] * -1.0, 0, 1)            # facing the camera: z of the normal (camera on -z side)
        lit *= 0.88 + 0.12 * (1 - np.clip(1 - np.abs(nn[:, 2]) * 1.6, 0, 1))
        u = w0[m] * UV[i0, 0] + w1[m] * UV[i1, 0] + w2[m] * UV[i2, 0]
        v = w0[m] * UV[i0, 1] + w1[m] * UV[i1, 1] + w2[m] * UV[i2, 1]
        px = np.clip(u * tw, 0, tw - 1).astype(int); py = np.clip((1 - v) * th, 0, th - 1).astype(int)
        img[miny:maxy + 1, minx:maxx + 1][m] = tex[py, px] * lit[:, None]
        alpha[miny:maxy + 1, minx:maxx + 1][m] = 1.0
    # a small specular dot feel: brighten the top-left-most lit areas slightly
    rgba = np.dstack([np.clip(img, 0, 1), alpha])
    return Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")


def iconify(big, size=32, line=0.8, inner_line=0.6):
    """big: the render, size * SS square (the model fitted inside with room for the line). The outline and the inner
    shade are drawn at that size (the outline: each pixel the colour of the nearest one of the model, darkened), then
    the whole is shrunk (premultiplied, an area average), so the edges come out soft with in-between alpha as the
    game's icons have (the user, 2026-11-16: the first icon looked rough, its hard one-pixel outline aliased)."""
    from scipy import ndimage
    a = np.asarray(big, dtype=np.float32) / 255.0
    n = a.shape[0]
    k = n / size                                         # big pixels per icon pixel
    inside = a[:, :, 3] > 0.5
    d_out, idx = ndimage.distance_transform_edt(~inside, return_indices=True)
    d_in = ndimage.distance_transform_edt(inside)
    rgb = a[:, :, :3].copy()
    near = rgb[idx[0], idx[1]]
    ring = (~inside) & (d_out <= line * k)
    out = np.zeros((n, n, 4), np.float32)
    shade = 1.0 - (1.0 - 0.80) * np.clip(1.0 - d_in / (inner_line * k), 0, 1)   # the inner line, fading in
    out[inside, :3] = rgb[inside] * shade[inside, None]
    out[ring, :3] = near[ring] * OUTLINE_K
    out[:, :, 3] = (inside | ring).astype(np.float32)
    pm = np.dstack([out[:, :, :3] * out[:, :, 3:], out[:, :, 3:]])
    sm = np.asarray(Image.fromarray((pm * 255).astype(np.uint8), "RGBA").resize((size, size), Image.BOX), dtype=np.float32) / 255.0
    al = sm[:, :, 3:]
    col = np.where(al > 1e-3, sm[:, :, :3] / np.maximum(al, 1e-3), 0)
    return Image.fromarray((np.dstack([np.clip(col, 0, 1), al]) * 255).astype(np.uint8), "RGBA")


def render_icon(view, size=32, ss=16, room=2.2):
    """the model rendered big enough for iconify: fitted into (size - room) icon pixels of a size * ss canvas"""
    n = size * ss
    fit = int(round((size - room) * ss))
    img = render(view, fit)
    canvas = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    canvas.alpha_composite(img, ((n - fit) // 2, (n - fit) // 2))
    return canvas


def to_bclim(icon, template_path):
    t = open(template_path, "rb").read()
    w, h, fmt = bclim.header(t)
    assert (w, h, fmt) == (32, 32, 11)          # (the stock icon it stands in for: 32 x 32)
    # the colour of every see-through pixel: its nearest visible one's (ETC1 mixes a block's colours, alpha apart:
    # black under the clear pixels darkened the soft edges)
    from scipy import ndimage
    a = np.asarray(icon, dtype=np.uint8)
    vis = a[:, :, 3] > 0
    _, idx = ndimage.distance_transform_edt(~vis, return_indices=True)
    rgb = a[:, :, :3][idx[0], idx[1]]
    rows = [[tuple(int(c) for c in rgb[y, x]) + (int(a[y, x, 3]),) for x in range(32)] for y in range(32)]
    # Uncompressed RGBA8 (the user, 2026-11-16): ETC1A4 keeps two colours per half of a 4x4 block, which smeared the sleeve. 4 KB instead of 1 KB; the
    # layout's texture loader takes the format from the file's header (the mod's other layout textures are RGBA8).
    img = Image.new("RGBA", (32, 32))
    img.putdata([px for row in rows for px in row])
    return bclim.encode_rgba8(img)


def main():
    os.makedirs(WORK, exist_ok=True)
    if "--sheet" in sys.argv:
        views = [(yw, pt, rl) for yw in (-70, -50, -30) for pt in (20, 35) for rl in (-40, -20, 0)]
        cell = 96
        sh = Image.new("RGBA", (cell * 6, (cell + 46) * 3), (120, 130, 140, 255))
        d = ImageDraw.Draw(sh)
        for k, v in enumerate(views):
            big = render_icon(v, ss=8)
            ic = iconify(big)
            big = big.resize((192, 192))
            x, y = (k % 6) * cell, (k // 6) * (cell + 46)
            sh.alpha_composite(big.resize((cell - 8, cell - 8)), (x + 4, y))
            sh.alpha_composite(ic.resize((64, 64), Image.NEAREST), (x + 16, y + cell - 18))
            d.text((x + 2, y + cell + 30), str(v), fill=(255, 255, 0, 255))
        sh.save(os.path.join(WORK, "icon_sheet.png"))
        print("wrote icon_sheet.png")
        return
    big = render_icon(VIEW)
    big.save(os.path.join(WORK, "icon_big.png"))
    ic = iconify(big)
    ic.save(os.path.join(WORK, "icon.png"))
    tmpl = os.path.join(WORK, "icn_354.bclim")
    b = to_bclim(ic, tmpl)
    open(os.path.join(WORK, "icn_vroll.bclim"), "wb").write(b)
    back = bclim.decode(b).convert("RGBA")
    back.save(os.path.join(WORK, "icon_roundtrip.png"))
    print("wrote icon.png, icn_vroll.bclim (round trip: icon_roundtrip.png)")


if __name__ == "__main__":
    main()
