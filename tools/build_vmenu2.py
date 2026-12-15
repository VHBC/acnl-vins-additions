"""Build romfs/Layout/Vins/vmenu.arc: the debug menu box in its game-native look (2026-11-19, the user: cream card, green title tag, a round icon per section on the first page, toggle
switches for ON / OFF, a yellow band and a green arrow on the chosen row, dotted lines between rows). The art is
Fable's: custom_button/vmenu (regenerate with its tools/make_vmenu.py; notes.md there). The old box's builder,
tools/build_vmenu.py, is kept.

Made from Layout/mydsnWin/m_design.arc (its fonts and text material), as vint.arc is; the layout goes in as
blyt/m_design_scrn.bclyt (port_vui.cpp LYT_FILE). The recomp's port_vui.cpp runs it; it finds the panes by name:

  RootPane > N_vmenu (the box's top centre: x 0, y BOX_TOP; everything below is relative to it, +y up)
    P_sh_0..8        the shadow (9 slices)              P_card_0..8   the cream card (9 slices)
    P_div_00..07     the dotted lines between rows (hidden next to the chosen row and under the last)
    N_cur > P_sel_0..2 (the band, 3 slices), P_cur (the arrow)            moved to the chosen row
    P_ico_00..19     the first page's icons (hidden; port_vui shows and moves the visible rows' ones)
    N_row_00..08 > T_row_nn (the label, left), V_row_nn (the value, right), P_on_nn / P_off_nn (the switch that
                   stands for a value of exactly "ON" / "OFF")
    N_title > P_tag_0..2 (the green tag), T_title
    N_tab_0..3 > N_ton_k > P_ton_k_0..2 (the chosen tab's pill), N_tof_k > P_tof_k_0..2 (the others'), T_tab_k
    N_scrl > P_track_0..2 (3 slices, standing), P_knob

Also writes blob/vmenu_layout.h (copy it to azaharplus native/port_vmenu_layout.h) and a preview picture.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import bclim, darc, etc1
import build_vpot as bv
import build_vint as bvi
from PIL import Image, ImageDraw
ROOT = bv.ROOT
OUT = f"{ROOT}/mod/romfs/Layout/Vins/vmenu.arc"
WORK = f"{ROOT}/work/lay/build_vmenu2"
ART = f"{ROOT}/custom_button/vmenu"

# geometry (layout units = bottom-screen pixels); relative to N_vmenu (the box's top centre), +y up
ROWS = 9
BOX_TOP, BOX_W, BOX_H = 114.0, 284.0, 216.0
ROW_Y0, ROW_DY = -38.0, -20.0
TITLE_Y = -15.0
TEXT_X, ICON_X, ICON_SHIFT, ICON = -116.0, -108.0, 20.0, 17.0   # rows' text left edge; icons; the first page's shift
VAL_RIGHT, VAL_W = 108.0, 120.0
SWITCH_W, SWITCH_H = 30.0, 15.0
SEL_X, SEL_W, SEL_H = -8.0, 252.0, 18.0
CUR_X, CUR = -127.0, 16.0
DIV_X, DIV_W, DIV_H = -4.0, 232.0, 2.0
TAG_W, TAG_H = 264.0, 18.0
TABS, TAB_W, TAB_PILL = 4, 62.0, 58.0
SCRL_X, SCRL_Y, TRACK, TRACK_W, KNOB = 126.0, -30.0, 178.0, 4.0, 10.0
FONT, TFONT = (15.0, 20.0), (12.0, 16.0)
INK, CREAM, OLIVE = (88, 54, 28, 255), (255, 249, 228, 255), (96, 124, 66, 255)
ICONS = ["item_giver", "catalog", "search", "bells", "looks", "speed", "toggles", "friendship", "residents", "custom",
         "balloon", "ui_test", "sell_box", "tour_sounds", "waterfall", "cave_sounds", "villager_chat", "cyrus",
         "relationships", "items_letters", "stats"]           # the first page's rows, in order (port_main.cpp main_rows)


def pow2(n):
    p = 8
    while p < n:
        p *= 2
    return p


def fit(im, size=None):
    """to power-of-two sides (resampled, so slice fractions stay)"""
    w, h = size or (pow2(im.size[0]), pow2(im.size[1]))
    return im if im.size == (w, h) else im.resize((w, h), Image.LANCZOS)


def encode_etc1a4(im):
    im = im.convert("RGBA")
    w, h = im.size
    rows = [[im.getpixel((x, y)) for x in range(w)] for y in range(h)]
    data = etc1.encode(rows, w, h, True, quality=2)
    footer = b"CLIM" + struct.pack("<HHIIHH", 0xFEFF, 0x14, 0x02020000, len(data) + 0x28, 1, 0)
    footer += b"imag" + struct.pack("<IHHI", 0x10, w, h, 11) + struct.pack("<I", len(data))
    return bytes(data) + footer


def compose3(src, frac, w, h, tex, vertical=False):
    """a 3-slice source (caps frac of its width, or height when vertical) drawn at the aspect w : h it is shown at,
    then resampled to the texture size tex: one picture pane instead of three (each pane costs GPU commands: the box's
    command list overran its CMD_SIZE with the sliced pieces, 2026-11-20)"""
    if vertical:
        return compose3(src.transpose(Image.Transpose.TRANSPOSE), frac, h, w, tex[::-1]).transpose(Image.Transpose.TRANSPOSE)
    sw, sh = src.size
    W = tex[0]
    H = max(8, round(W * h / w))
    c = round(sw * frac)
    co = max(1, round(c * H / sh))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(src.crop((0, 0, c, sh)).resize((co, H), Image.LANCZOS), (0, 0))
    out.paste(src.crop((c, 0, sw - c, sh)).resize((W - 2 * co, H), Image.LANCZOS), (co, 0))
    out.paste(src.crop((sw - c, 0, sw, sh)).resize((co, H), Image.LANCZOS), (W - co, 0))
    return out.resize(tex, Image.LANCZOS)


def divider_tile(div):
    """one row's slot of the dotted line (20 units tall, the line 11 under its top), 16 units wide: tiled both ways"""
    t = Image.new("RGBA", (64, 64), (0, 0, 0, 0))                # 64 texels = 16 units across, 64 = 20 units down
    t.alpha_composite(div.resize((64, 7), Image.LANCZOS), (0, 32))  # the line 2 units tall, centred 11 under the top
    return t


class Layout(bvi.Layout):
    def null(self, nm, x, y, visible=1):
        """a null pane (a parent for others), from the root's"""
        p = bytearray(self.root0)
        p[0xC:0x1C] = bv.nm16(nm)
        p[8] = (p[8] & ~1) | visible
        struct.pack_into("<2f", p, 0x24, float(x), float(y))
        struct.pack_into("<2f", p, 0x44, 0.0, 0.0)
        self.panes.append([b"pan1", bytes(p)])

    def open_(self):
        self.panes.append([b"pas1", self.pas])

    def close(self):
        self.panes.append([b"pae1", self.pae])

    def text2(self, nm, s, x, y, w, buf, ink, size, align):
        """align: 3 left, 4 centre, 5 right (origin and text position, vertically centred)"""
        self.text(nm, s, x, y, w, buf, ink=ink, size=size)
        t = bytearray(self.panes[-1][1])
        t[9] = align
        t[0x54] = align
        self.panes[-1][1] = bytes(t)

    def slice3v(self, nm, tex, x, top, w, length, cap, th):
        """three pictures standing: the caps (cap units tall, th the texture's height in its own units) and the middle"""
        c = cap / th
        for k, (py, ph, v0, v1) in enumerate(((top - cap / 2, cap, 0.0, c), (top - length / 2, length - 2 * cap, c, 1.0 - c),
                                              (top - length + cap / 2, cap, 1.0 - c, 1.0))):
            self.pic2(f"{nm}_{k}", tex, x, py, w, ph, (0.0, v0, 1.0, v1))


def main():
    darc.extract(bv.SRC_ARC, WORK)
    load = lambda n: Image.open(f"{ART}/{n}.png").convert("RGBA")
    art = {"vmn_card": fit(load("card")), "vmn_shadow": fit(load("shadow"), (64, 64)),
           "vmn_tabon": compose3(load("tab_on"), 1 / 3, TAB_PILL, TAG_H, (128, 64)),
           "vmn_taboff": compose3(load("tab_off"), 1 / 3, TAB_PILL, TAG_H, (128, 64)),
           "vmn_cur": fit(load("pointer_arrow")),
           "vmn_on": fit(load("switch_on"), (64, 32)), "vmn_off": fit(load("switch_off"), (64, 32)),
           "vmn_track": compose3(load("scroll_track"), 1 / 6, TRACK_W, TRACK, (16, 512), vertical=True),
           "vmn_knob": fit(load("scroll_knob"), (32, 32)), "vmn_div": divider_tile(load("divider"))}
    etc = {"vmn_tag": compose3(load("tag"), 0.25, TAG_W, TAG_H, (512, 64)),           # (compressed: big and smooth)
           "vmn_sel": compose3(load("row_sel"), 0.25, SEL_W, SEL_H, (512, 64))}
    icons = {f"vmn_i_{n}": Image.open(f"{ART}/icons/{n}.png").convert("RGBA").resize((64, 64), Image.LANCZOS)
             for n in ICONS}
    size = 0
    for k, im in art.items():
        data = bclim.encode_rgba8(im)
        open(f"{WORK}/timg/{k}.bclim", "wb").write(data)
        size += len(data)
    for k, im in list(icons.items()) + list(etc.items()):
        data = encode_etc1a4(im)
        assert bclim.decode(data).size == im.size
        open(f"{WORK}/timg/{k}.bclim", "wb").write(data)
        size += len(data)
    files = sorted(f"{k}.bclim" for k in list(art) + list(icons) + list(etc))
    change = open(f"{WORK}/blyt/m_design_change.bclyt", "rb").read()
    scrn = open(f"{WORK}/blyt/m_design_scrn.bclyt", "rb").read()
    b = Layout(change, scrn, files, (320.0, 240.0))
    secs = bv.sections(change)[1]
    b.root0 = next(s[1] for s in secs if s[0] == b"pan1")
    b.pas = next(s[1] for s in secs if s[0] == b"pas1")
    b.pae = next(s[1] for s in secs if s[0] == b"pae1")

    b.null("N_vmenu", 0, BOX_TOP)
    b.open_()
    # the shadow: the box grown 3 on every side, shifted (+2, -3); the card; corners 8 (a third of the texture)
    b.pic2("P_sh", "vmn_shadow.bclim", 2.0, -BOX_H / 2 - 3.0, BOX_W + 6, BOX_H + 6)   # (one pane, stretched: a blur)
    b.slice9("P_card", "vmn_card.bclim", 0.0, -BOX_H / 2, BOX_W, BOX_H, 8.0, 24.0)
    # the eight dotted lines in one pane: from the first row's centre down eight rows, a slot (the tile) a row
    b.pic2("P_div", "vmn_div.bclim", DIV_X, ROW_Y0 + ROW_DY * (ROWS - 1) / 2, DIV_W, -ROW_DY * (ROWS - 1),
           (0.0, 0.0, DIV_W / 16.0, float(ROWS - 1)), repeat=True, visible=0)
    b.null("N_cur", 0, ROW_Y0)
    b.open_()
    b.pic2("P_sel", "vmn_sel.bclim", SEL_X, 0.0, SEL_W, SEL_H)
    b.pic2("P_cur", "vmn_cur.bclim", CUR_X, 0.0, CUR, CUR)
    b.close()
    for i, n in enumerate(ICONS):
        b.pic2(f"P_ico_{i:02d}", f"vmn_i_{n}.bclim", ICON_X, ROW_Y0 + ROW_DY * i, ICON, ICON, visible=0)
    for r in range(ROWS):
        b.null(f"N_row_{r:02d}", 0, ROW_Y0 + ROW_DY * r)
        b.open_()
        b.text2(f"T_row_{r:02d}", "Row", TEXT_X, 0.0, 232.0, 16, INK, FONT, 3)
        b.text2(f"V_row_{r:02d}", "Value", VAL_RIGHT, 0.0, VAL_W, 16, INK, FONT, 5)
        b.pic2(f"P_on_{r:02d}", "vmn_on.bclim", VAL_RIGHT - SWITCH_W / 2, 0.0, SWITCH_W, SWITCH_H, visible=0)
        b.pic2(f"P_off_{r:02d}", "vmn_off.bclim", VAL_RIGHT - SWITCH_W / 2, 0.0, SWITCH_W, SWITCH_H, visible=0)
        b.close()
    b.null("N_title", 0, TITLE_Y)
    b.open_()
    b.pic2("P_tag", "vmn_tag.bclim", 0.0, 0.0, TAG_W, TAG_H)
    b.text2("T_title", "Vins Additions debug menu", 0.0, 0.0, TAG_W - 14, 64, CREAM, TFONT, 4)
    b.close()
    for k in range(TABS):
        b.null(f"N_tab_{k}", (k - (TABS - 1) / 2) * TAB_W, TITLE_Y, visible=0)
        b.open_()
        b.null(f"N_ton_{k}", 0, 0)
        b.open_()
        b.pic2(f"P_ton_{k}", "vmn_tabon.bclim", 0.0, 0.0, TAB_PILL, TAG_H)
        b.close()
        b.null(f"N_tof_{k}", 0, 0, visible=0)
        b.open_()
        b.pic2(f"P_tof_{k}", "vmn_taboff.bclim", 0.0, 0.0, TAB_PILL, TAG_H)
        b.close()
        b.text2(f"T_tab_{k}", "Tab", 0.0, 0.0, TAB_PILL, 16, OLIVE, TFONT, 4)
        b.close()
    b.null("N_scrl", SCRL_X, SCRL_Y, visible=0)
    b.open_()
    b.pic2("P_track", "vmn_track.bclim", 0.0, -TRACK / 2, TRACK_W, TRACK)
    b.pic2("P_knob", "vmn_knob.bclim", 0.0, -KNOB / 2, KNOB, KNOB)
    b.close()
    b.close()                                                 # N_vmenu
    open(f"{WORK}/blyt/m_design_scrn.bclyt", "wb").write(b.bytes())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack_add(WORK, OUT, bv.SRC_ARC, [f"timg/{f}" for f in files])
    print(f"wrote {OUT}: {os.path.getsize(OUT)} bytes (new textures {size // 1024} KB), {len(b.panes)} pane sections, "
          f"{len(b.new_mats)} materials")
    with open(f"{ROOT}/blob/vmenu_layout.h", "w", newline="\n") as h:
        h.write("/* generated by tools/build_vmenu2.py: the menu box's geometry (layout units; screen centre 0, +y up) */\n")
        for k, v in (("ROWS", ROWS), ("BOX_TOP", BOX_TOP), ("BOX_W", BOX_W), ("BOX_H", BOX_H), ("ROW_Y0", ROW_Y0),
                     ("ROW_DY", ROW_DY), ("SCRL_Y", SCRL_Y), ("SCRL_CAP", 0.0), ("TRACK", TRACK), ("KNOB", KNOB),
                     ("TITLE_Y", TITLE_Y), ("VAL_RIGHT", VAL_RIGHT), ("VAL_W", VAL_W), ("TABS", TABS), ("TAB_W", TAB_W),
                     ("TEXT_X", TEXT_X), ("ICON_SHIFT", ICON_SHIFT), ("MAIN_ICONS", len(ICONS))):
            h.write(f"#define {k} {v if isinstance(v, int) else f'({v:.1f}f)'}\n")
    preview(art, icons, etc)


def preview(art, icons, etc):
    """the first page as the layout places it (2x; not the game's font), to check the geometry"""
    S = 2
    im = Image.new("RGBA", (320 * S, 240 * S), (110, 150, 110, 255))
    def at(x, y): return (160 + x) * S, (120 - (BOX_TOP + y)) * S        # N_vmenu-relative -> picture
    def put(src, cx, cy, w, h):
        X, Y = at(cx, cy)
        q = src.resize((max(1, int(w * S)), max(1, int(h * S))), Image.LANCZOS)
        im.alpha_composite(q, (int(X - w * S / 2), int(Y - h * S / 2)))
    def nine(src, cx, cy, w, h, c):
        s = src.size[0]; k = s // 3
        for sy, sh, dy, dh in ((0, k, cy + h / 2 - c / 2, c), (k, s - 2 * k, cy, h - 2 * c), (s - k, k, cy - h / 2 + c / 2, c)):
            for sx, sw, dx, dw in ((0, k, cx - w / 2 + c / 2, c), (k, s - 2 * k, cx, w - 2 * c), (s - k, k, cx + w / 2 - c / 2, c)):
                put(src.crop((sx, sy, sx + sw, sy + sh)), dx, dy, dw, dh)
    put(art["vmn_shadow"], 2.0, -BOX_H / 2 - 3.0, BOX_W + 6, BOX_H + 6)
    nine(art["vmn_card"], 0.0, -BOX_H / 2, BOX_W, BOX_H, 8.0)
    tile = art["vmn_div"]
    for k in range(ROWS - 1):
        for x in range(int(DIV_X - DIV_W / 2), int(DIV_X + DIV_W / 2), 16):
            put(tile, x + 8, ROW_Y0 + ROW_DY * k - 10.0, 16, 20)
    sel = 2
    put(etc["vmn_sel"], SEL_X, ROW_Y0 + ROW_DY * sel, SEL_W, SEL_H)
    put(art["vmn_cur"], CUR_X, ROW_Y0 + ROW_DY * sel, CUR, CUR)
    d = ImageDraw.Draw(im)
    labels = ["Item giver", "Catalog (3D)", "Search...", "Bells...", "Looks...", "Speed...", "Toggles...", "Friendship...", "Residents..."]
    for r in range(ROWS):
        y = ROW_Y0 + ROW_DY * r
        put(icons[f"vmn_i_{ICONS[r]}"], ICON_X, y, ICON, ICON)
        X, Y = at(TEXT_X + ICON_SHIFT, y)
        d.text((X, Y - 6 * S), labels[r], fill=INK, font_size=13 * S)
        if r in (3, 6):
            put(art["vmn_on" if r == 3 else "vmn_off"], VAL_RIGHT - SWITCH_W / 2, y, SWITCH_W, SWITCH_H)
    put(etc["vmn_tag"], 0.0, TITLE_Y, TAG_W, TAG_H)
    X, Y = at(-90, TITLE_Y)
    d.text((X, Y - 6 * S), "Vins Additions debug menu", fill=CREAM, font_size=12 * S)
    put(art["vmn_track"], SCRL_X, SCRL_Y - TRACK / 2, TRACK_W, TRACK)
    put(art["vmn_knob"], SCRL_X, SCRL_Y - KNOB / 2, KNOB, KNOB)
    im.save(f"{ART}/preview_layout.png")
    # the tabs too, for a look
    tb = Image.new("RGBA", (TABS * int(TAB_W) * S, 40), (255, 249, 228, 255))
    for k in range(TABS):
        tb.alpha_composite(art["vmn_tabon" if k == 2 else "vmn_taboff"].resize((int(TAB_PILL) * S, int(TAG_H) * S), Image.LANCZOS), (k * int(TAB_W) * S + 4, 2))
    tb.save(f"{ART}/preview_tabs.png")


if __name__ == "__main__":
    main()
