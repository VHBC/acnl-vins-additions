"""Render the bottom tab bar's reactions tab (Layout/Menu/menu_tab.arc: N_manp_00 = im_tab_08 + P_pct_manp) the way
the game draws it, for the user to design a custom button from. Writes custom_button/reactions_tab/.

Material model (no TEV stages): colour = black + (white - black) * texture, times the pane's vertex colours
(TL, TR, BL, BR, interpolated), alpha = texture alpha * vertex alpha * pane alpha.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import bclim, darc
from PIL import Image
ROOT = r"C:/Projects/acnl-outdoor-furniture"
OUT = f"{ROOT}/custom_button/reactions_tab"
ARC = f"{ROOT}/work/lay/romfs/Layout/Menu/menu_tab.arc"

def sections(d):
    hdr = struct.unpack_from("<H", d, 6)[0]; n = struct.unpack_from("<I", d, 0x10)[0]; off = hdr; out = []
    for _ in range(n):
        t = d[off:off + 4]; sz = struct.unpack_from("<I", d, off + 4)[0]; out.append((t, off, sz)); off += sz
    return out

def shade(tex, black, white, vc, size):
    """tex: RGBA image already at pane size. vc: 4 RGBA corner colours (TL, TR, BL, BR)."""
    w, h = size; tex = tex.resize(size, Image.BILINEAR); src = tex.load()
    out = Image.new("RGBA", size); px = out.load()
    for y in range(h):
        fy = y / (h - 1) if h > 1 else 0
        for x in range(w):
            fx = x / (w - 1) if w > 1 else 0
            v = [((1 - fx) * (1 - fy) * vc[0][k] + fx * (1 - fy) * vc[1][k] + (1 - fx) * fy * vc[2][k] + fx * fy * vc[3][k]) / 255
                 for k in range(4)]
            r, g, b, a = src[x, y]
            c = [black[k] + (white[k] - black[k]) * (t / 255) for k, t in enumerate((r, g, b))]
            px[x, y] = (int(c[0] * v[0]), int(c[1] * v[1]), int(c[2] * v[2]), int(a * v[3]))
    return out

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    data, files = darc.read(ARC)
    get = lambda name: [data[o:o + s] for p, o, s in files if p.endswith(name)][0]
    lay = get("menu_tab.bclyt"); S = sections(lay)
    mat = [o for t, o, s in S if t == b"mat1"][0]; mn = struct.unpack_from("<I", lay, mat + 8)[0]
    offs = [struct.unpack_from("<I", lay, mat + 12 + 4 * i)[0] for i in range(mn)]
    def matcol(i):
        m = lay[mat + offs[i]:]
        return tuple(m[0x14:0x18]), tuple(m[0x18:0x1c])
    def pane(off):
        p = lay[off:off + 0x80]
        vc = [tuple(p[0x4c + 4 * k:0x50 + 4 * k]) for k in range(4)]
        return vc, struct.unpack_from("<2f", p, 0x44), p[0xA]
    tab_tex = bclim.decode(get("my_men_btn_00.bclim")); icon_tex = bclim.decode(get("my_pct_manp.bclim"))
    tab_tex.save(f"{OUT}/raw_my_men_btn_00_{tab_tex.size[0]}x{tab_tex.size[1]}.png")
    icon_tex.save(f"{OUT}/raw_my_pct_manp_{icon_tex.size[0]}x{icon_tex.size[1]}.png")
    (tb, tw), (ib, iw) = matcol(26), matcol(25)
    tvc, tsize, ta = pane(0x1254); ivc, isize, ia = pane(0x12dc)
    tab = shade(tab_tex, tb, tw, tvc, (int(tsize[0]), int(tsize[1])))
    icon = shade(icon_tex, ib, iw, ivc, (int(isize[0]), int(isize[1])))
    tab.save(f"{OUT}/tab_only_128x32.png"); icon.save(f"{OUT}/icon_only_32x32.png")
    full = tab.copy()
    full.alpha_composite(icon, ((full.size[0] - icon.size[0]) // 2, (full.size[1] - icon.size[1]) // 2 - 1))  # icon 1 up
    full.save(f"{OUT}/reactions_tab_128x32.png")
    full.resize((full.size[0] * 4, full.size[1] * 4), Image.NEAREST).save(f"{OUT}/reactions_tab_x4_preview.png")
    blank = tab.copy(); blank.save(f"{OUT}/reactions_tab_blank_128x32.png")
    print("wrote", OUT, "tab texture", tab_tex.size, "icon texture", icon_tex.size,
          "colours tab", tb, tw, "icon", ib, iw, "vertex", tvc, ivc)
