"""Build romfs/Layout/Vins/vpot.arc: Leif's planter screen (blob/vui.c loads it, blob/potting.c runs it).

Two layouts, in the file names of the archive they are made from (Layout/mydsnWin/m_design.arc, for its fonts and text material):
  m_design_scrn.bclyt  bottom screen: P_bg (the panel), T_title, P_slot_n and P_thumb_n (the nine planters, rendered from their
                       models), P_sel (the selection), T_name, T_price, P_ok / T_ok, P_back / T_back
  m_design_icon.bclyt  top screen: P_dim, dark at the sides and clear in the middle, a spotlight on the chosen planter
blob/potting.c's table of positions follows GRID below.
"""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import bclim, cgfx, cgfx_mesh, darc, etc1
from build_layout import sections, name, rebuild_txl1, mat_entries, rebuild_mat1
from PIL import Image, ImageDraw, ImageFilter
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SRC_ARC = f"{ROOT}/work/lay/romfs/Layout/mydsnWin/m_design.arc"
OUT = f"{ROOT}/mod/romfs/Layout/Vins/vpot.arc"
WORK = f"{ROOT}/work/lay/build_vpot"
ART = f"{ROOT}/custom_button/vpot"
MODELS = f"{ROOT}/work/rx/romfs/Item/Model"
# the planter's meshes: model, material
PLANTERS = [("flw_tulip_rd", "df_m"), ("flw_rose_rd", "df_m"), ("flw_carna_rd", "df_m"), ("flw_cosmos_pi", "df_m"), ("flw_pansy_vi", "df_m"),
            ("flw_violet_bl", "df_m"), ("flw_yuri_wt", "df_m"), ("rmk_oth_kameB", "m_b"), ("rmk_oth_kameW", "m_b")]
GRID = [(-112 + 56 * i, 56) for i in range(5)] + [(-84 + 56 * i, 2) for i in range(4)]
SLOT, THUMB, SEL = 52.0, 46.0, 60.0
INK = (88, 54, 28, 255)
GREEN_TOP, GREEN_LOW = (146, 214, 120), (96, 182, 96)
CARD, CARD_EDGE = (255, 249, 228), (196, 158, 98)

def ss_rounded(size, box, radius, fill, ss=4):
    m = Image.new("L", (size[0] * ss, size[1] * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([v * ss for v in box], radius=radius * ss, fill=255)
    m = m.resize(size, Image.LANCZOS)
    im = Image.new("RGBA", size, fill + (0,))
    im.putalpha(m)
    return im

def panel():
    """256 x 128, drawn at 320 x 240: green with paler leaves, the cream card, the wood strip"""
    W, H = 256, 128
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(GREEN_TOP, GREEN_LOW)) + (255,))
    leaf = Image.new("L", (W * 4, H * 4), 0)
    ld = ImageDraw.Draw(leaf)
    for j in range(5):
        for i in range(9):
            cx, cy = (i * 32 + (j % 2) * 16) * 4, (j * 28 + 8) * 4
            ld.ellipse([cx - 28, cy - 14, cx + 28, cy + 14], fill=46)
    img.paste(Image.new("RGBA", (W, H), (255, 255, 255, 255)), (0, 0), leaf.resize((W, H), Image.LANCZOS))
    card = ss_rounded((W, H), (9, 9, W - 10, 104), 8, CARD_EDGE)
    img.alpha_composite(card)
    img.alpha_composite(ss_rounded((W, H), (11, 11, W - 12, 102), 7, CARD))
    d = ImageDraw.Draw(img)
    for y in range(107, H):                          # the wood strip
        c = (150, 100, 58) if (y - 107) % 7 else (118, 76, 42)
        d.line([(0, y), (W, y)], fill=c + (255,))
    d.line([(0, 106), (W, 106)], fill=(96, 60, 32, 255))
    return img

def slot():
    """the round tile under a thumbnail"""
    S = 64
    img = ss_rounded((S, S), (3, 3, S - 4, S - 4), 14, (222, 200, 150))
    img.alpha_composite(ss_rounded((S, S), (6, 6, S - 7, S - 7), 12, (246, 234, 200)))
    return img

def selection():
    """four green corners, as the pattern editor's"""
    S = 64
    m = Image.new("L", (S * 4, S * 4), 0)
    d = ImageDraw.Draw(m)
    e, t, l = 8, 20, 64
    for x0, sx in ((e, 1), (S * 4 - e, -1)):
        for y0, sy in ((e, 1), (S * 4 - e, -1)):
            d.rectangle(sorted([x0, x0 + sx * l]) and [min(x0, x0 + sx * l), min(y0, y0 + sy * t), max(x0, x0 + sx * l), max(y0, y0 + sy * t)], fill=255)
            d.rectangle([min(x0, x0 + sx * t), min(y0, y0 + sy * l), max(x0, x0 + sx * t), max(y0, y0 + sy * l)], fill=255)
    m = m.resize((S, S), Image.LANCZOS)
    img = Image.new("RGBA", (S, S), (70, 210, 80, 255))
    edge = m.filter(ImageFilter.MaxFilter(3))
    back = Image.new("RGBA", (S, S), (255, 255, 255, 255)); back.putalpha(edge)
    img.putalpha(m)
    back.alpha_composite(img)
    return back

def button(top, low):
    """a wide pill"""
    W, H = 128, 32
    g = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(g)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, low)) + (255,))
    m = ss_rounded((W, H), (1, 1, W - 2, H - 2), 13, (0, 0, 0)).split()[3]
    g.putalpha(m)
    edge = ss_rounded((W, H), (0, 0, W - 1, H - 1), 14, (255, 250, 235))
    edge.alpha_composite(g)
    return edge

def dim():
    """128 x 64, drawn at 400 x 240: dark at the sides"""
    W, H = 128, 64
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = img.load()
    for x in range(W):
        d = abs((x + 0.5) / W - 0.5) * 400          # pixels from the top screen's middle
        t = min(1.0, max(0.0, (d - 62.0) / 22.0))
        t = t * t * (3 - 2 * t)
        for y in range(H):
            px[x, y] = (10, 8, 24, round(150 * t))
    return img

def thumb(model, material):
    d = open(f"{MODELS}/{model}.bcres", "rb").read()
    mesh = next(m for m in cgfx_mesh.meshes(d) if m["material"] == material)
    tx = {t[0]: (t[2], t[3], etc1.decode(d[t[6]:t[6] + t[7]], t[2], t[3], t[5] == 13)) for t in cgfx.textures(d)}
    w, h, rows = tx[mesh["texture"]]
    V, T = mesh["vertices"], mesh["triangles"]
    S = 256
    yaw, pitch = -0.5, 0.42
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    def proj(p):
        x = p[0] * cy + p[2] * sy; z = -p[0] * sy + p[2] * cy
        return x, p[1] * cp - z * sp, p[1] * sp + z * cp
    pts = [proj(v[0]) for v in V]
    lo = (min(p[0] for p in pts), min(p[1] for p in pts)); hi = (max(p[0] for p in pts), max(p[1] for p in pts))
    k = (S - 24) / max(hi[0] - lo[0], hi[1] - lo[1])
    cx, cyy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    scr = [(S / 2 + (p[0] - cx) * k, S / 2 - (p[1] - cyy) * k, p[2]) for p in pts]
    img = [[(0, 0, 0, 0)] * S for _ in range(S)]; zb = [[-1e9] * S for _ in range(S)]
    def mir(x):
        x = abs(x) % 2
        return 2 - x if x > 1 else x
    for i in range(0, len(T), 3):
        ia, ib, ic = T[i:i + 3]
        a, b, c = scr[ia], scr[ib], scr[ic]
        ar = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(ar) < 1e-6: continue
        for py in range(max(0, int(min(a[1], b[1], c[1]))), min(S, int(max(a[1], b[1], c[1])) + 2)):
            for px in range(max(0, int(min(a[0], b[0], c[0]))), min(S, int(max(a[0], b[0], c[0])) + 2)):
                w0 = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) / ar
                w1 = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) / ar
                w2 = 1 - w0 - w1
                if w0 < 0 or w1 < 0 or w2 < 0: continue
                z = w0 * a[2] + w1 * b[2] + w2 * c[2]
                if z <= zb[py][px]: continue
                u = w0 * V[ia][1][0] + w1 * V[ib][1][0] + w2 * V[ic][1][0]
                v = w0 * V[ia][1][1] + w1 * V[ib][1][1] + w2 * V[ic][1][1]
                n = [w0 * V[ia][2][q] + w1 * V[ib][2][q] + w2 * V[ic][2][q] for q in range(3)]
                l = 0.72 + 0.4 * max(0.0, n[0] * 0.4 + n[1] * 0.8 + n[2] * 0.45)
                r, g, bb, _ = rows[min(h - 1, int((1 - mir(v)) * h))][min(w - 1, int(mir(u) * w))]
                img[py][px] = (min(255, int(r * l)), min(255, int(g * l)), min(255, int(bb * l)), 255)
                zb[py][px] = z
    im = Image.new("RGBA", (S, S)); im.putdata([p for r in img for p in r])
    return im.resize((64, 64), Image.LANCZOS)

def nm16(s): return s.encode().ljust(16, b"\0")

class Layout:
    """a layout made from m_design_change: its lyt1, fonts and materials, new textures and panes"""
    def __init__(self, change, scrn, textures, canvas):
        self.head, secs = sections(change)
        self.secs = secs
        hs, ss = sections(scrn)
        self.plain = bytearray(next(m for m in mat_entries(next(s[1] for s in ss if s[0] == b"mat1")) if m[:20].split(b"\0")[0] == b"P_Mii_logo"))
        self.pic0 = next(s[1] for s in ss if s[0] == b"pic1" and name(s[1]) == "P_Mii_logo")
        self.txt0 = next(s[1] for s in secs if s[0] == b"txt1" and name(s[1]) == "T_page_T")[:0x74]
        ti = next(i for i, s in enumerate(secs) if s[0] == b"txl1")
        secs[ti][1], self.tex0 = rebuild_txl1(secs[ti][1], textures)
        self.tex = {t: self.tex0 + i for i, t in enumerate(textures)}
        self.mi = next(i for i, s in enumerate(secs) if s[0] == b"mat1")
        self.nmat = len(mat_entries(secs[self.mi][1]))
        mats = mat_entries(secs[self.mi][1])
        self.text_mat = [m[:20].split(b"\0")[0] for m in mats].index(b"T_page_T")
        self.new_mats = []
        self.panes = []
        lyt = next(s for s in secs if s[0] == b"lyt1")
        b = bytearray(lyt[1])
        struct.pack_into("<2f", b, 0xC, *canvas)
        lyt[1] = bytes(b)
        self.canvas = canvas
    def pic(self, nm, tex, x, y, w, h, visible=1):
        m = bytearray(self.plain)
        m[0:20] = nm.encode()[:19].ljust(20, b"\0")
        struct.pack_into("<H", m, 0x34, self.tex[tex])
        idx = self.nmat + len(self.new_mats); self.new_mats.append(bytes(m))
        p = bytearray(self.pic0)
        p[0xC:0x1C] = nm16(nm)
        p[8] = (p[8] & ~1) | visible
        p[0xA] = 255
        struct.pack_into("<2f", p, 0x24, float(x), float(y))
        struct.pack_into("<2f", p, 0x44, float(w), float(h))
        p[0x4C:0x5C] = b"\xff" * 16
        struct.pack_into("<H", p, 0x5C, idx)
        self.panes.append([b"pic1", bytes(p)])
    def text(self, nm, s, x, y, w, buf, ink=INK, size=None):
        t = bytearray(self.txt0)
        t[0xC:0x1C] = nm16(nm)
        struct.pack_into("<2f", t, 0x24, float(x), float(y))
        struct.pack_into("<2f", t, 0x44, float(w), 26.0)
        raw = (s + "\0").encode("utf-16-le")
        struct.pack_into("<HH", t, 0x4C, buf, len(raw))
        struct.pack_into("<H", t, 0x50, self.text_mat)
        struct.pack_into("<I", t, 0x58, 0x74)
        t[0x5C:0x64] = bytes(ink) * 2
        if size: struct.pack_into("<2f", t, 0x64, *size)
        t += raw.ljust(buf, b"\0")
        struct.pack_into("<I", t, 4, len(t))
        self.panes.append([b"txt1", bytes(t)])
    def bytes(self):
        secs = self.secs
        secs[self.mi][1], _ = rebuild_mat1(secs[self.mi][1], self.new_mats)
        keep = [s for s in secs if s[0] in (b"lyt1", b"txl1", b"fnl1", b"mat1")]
        root = bytearray(next(s for s in secs if s[0] == b"pan1")[1])
        struct.pack_into("<2f", root, 0x44, *self.canvas)
        pas = next(s for s in secs if s[0] == b"pas1")[1]; pae = next(s for s in secs if s[0] == b"pae1")[1]
        grp = next(s for s in secs if s[0] == b"grp1")
        out = keep + [[b"pan1", bytes(root)], [b"pas1", pas]] + self.panes + [[b"pae1", pae], grp]
        body = b"".join(s[1] for s in out)
        head = bytearray(self.head)
        struct.pack_into("<I", head, 0xC, len(head) + len(body))
        struct.pack_into("<I", head, 0x10, len(out))
        return bytes(head) + body

def main():
    os.makedirs(ART, exist_ok=True)
    darc.extract(SRC_ARC, WORK)
    art = {"vpot_bg": panel(), "vpot_slot": slot(), "vpot_sel": selection(), "vpot_ok": button((255, 150, 190), (232, 84, 150)),
           "vpot_back": button((196, 214, 170), (136, 170, 118)), "vpot_dim": dim()}
    for i, (m, mat) in enumerate(PLANTERS): art[f"vpot_thumb{i}"] = thumb(m, mat)
    for k, im in art.items():
        im.save(f"{ART}/{k}.png")
        open(f"{WORK}/timg/{k}.bclim", "wb").write(bclim.encode_rgba8(im))
    files = sorted(f"{k}.bclim" for k in art)
    change = open(f"{WORK}/blyt/m_design_change.bclyt", "rb").read()
    scrn = open(f"{WORK}/blyt/m_design_scrn.bclyt", "rb").read()
    b = Layout(change, scrn, [f for f in files if "dim" not in f], (320.0, 240.0))
    b.pic("P_bg", "vpot_bg.bclim", 0, 0, 320, 240)
    b.text("T_title", "Choose a planter", 0, 94, 240, 40, size=(17.0, 22.0))
    for i, (x, y) in enumerate(GRID): b.pic(f"P_slot_{i}", "vpot_slot.bclim", x, y, SLOT, SLOT)
    for i, (x, y) in enumerate(GRID): b.pic(f"P_thumb_{i}", f"vpot_thumb{i}.bclim", x, y, THUMB, THUMB)
    b.pic("P_sel", "vpot_sel.bclim", GRID[0][0], GRID[0][1], SEL, SEL)
    b.text("T_name", "Brick box", 0, -44, 200, 40, size=(17.0, 22.0))
    b.text("T_price", "350 Bells", 0, -64, 200, 24, ink=(156, 104, 40, 255), size=(13.0, 17.0))
    b.pic("P_back", "vpot_back.bclim", -80, -98, 112, 32)
    b.text("T_back", "Back", -80, -98, 100, 16, ink=(52, 76, 40, 255))
    b.pic("P_ok", "vpot_ok.bclim", 80, -98, 112, 32)
    b.text("T_ok", "Pot it!", 80, -98, 100, 16, ink=(255, 255, 255, 255))
    open(f"{WORK}/blyt/m_design_scrn.bclyt", "wb").write(b.bytes())
    change2 = change
    t = Layout(change2, scrn, ["vpot_dim.bclim"], (400.0, 240.0))
    t.pic("P_dim", "vpot_dim.bclim", 0, 0, 400, 240)
    open(f"{WORK}/blyt/m_design_icon.bclyt", "wb").write(t.bytes())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack_add(WORK, OUT, SRC_ARC, [f"timg/{f}" for f in files])
    print("wrote", OUT, os.path.getsize(OUT))
    # a picture of the bottom screen, for looking at
    S = Image.new("RGBA", (320, 240))
    S.alpha_composite(art["vpot_bg"].resize((320, 240), Image.BILINEAR))
    for i, (x, y) in enumerate(GRID):
        S.alpha_composite(art["vpot_slot"].resize((int(SLOT), int(SLOT))), (160 + x - int(SLOT) // 2, 120 - y - int(SLOT) // 2))
        S.alpha_composite(art[f"vpot_thumb{i}"].resize((int(THUMB), int(THUMB)), Image.LANCZOS), (160 + x - int(THUMB) // 2, 120 - y - int(THUMB) // 2))
    S.alpha_composite(art["vpot_sel"].resize((int(SEL), int(SEL))), (160 + GRID[0][0] - int(SEL) // 2, 120 - GRID[0][1] - int(SEL) // 2))
    S.alpha_composite(art["vpot_back"].resize((112, 32)), (160 - 80 - 56, 120 + 98 - 16))
    S.alpha_composite(art["vpot_ok"].resize((112, 32)), (160 + 80 - 56, 120 + 98 - 16))
    S.resize((640, 480), Image.NEAREST).save(f"{ART}/preview.png")

if __name__ == "__main__":
    main()
