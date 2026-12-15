"""Build romfs/Layout/Vins/vmenu.arc: the mod's own bottom-screen menu box (blob/vui.c draws it).

Made from the choice bubble's archive (Layout/selWin/slct_win.arc): its textures, fonts and materials are kept as
they are, and the pane tree is replaced by a taller box:
  RootPane > N_vmenu (top centre) > W_vbox_sh (shadow), P_fill (the bubble's fill), W_vbox (the bubble frame)
      > N_title (S_title, T_title: the page's title, smaller), N_tab_0..3 (S_tab_n, T_tab_n: tabs, in the title's
        place on pages with tabs), P_tline (under them),
        N_row_00..08 (S_row_nn shadow text, P_line_nn underline, T_row_nn text, VS_row_nn / V_row_nn: the value
        column, right-aligned), N_cur (the pointing hand)
    > N_scrl (scroll line) > P_track, P_knob (its knob)
Also writes blob/vmenu_layout.h: the geometry blob/vui.c needs.
The file names inside the archive stay slct_win's (the layout is built through the mod's own archive object).
Research: work/findings/custom_ui.md
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import darc
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SRC_ARC = f"{ROOT}/work/lay/romfs/Layout/selWin/slct_win.arc"
OUT = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/mod/romfs/Layout/Vins/vmenu.arc"
WORK = f"{ROOT}/work/lay/build_vmenu"

ROWS = 9
WIDTH = 284.0                  # the box (the stock bubble is 234 wide for short options)
TITLE_Y = -15.0                # the title's centre below the box's top edge
ROW_Y0, ROW_DY = -38.0, -20.0  # row centres below the box's top edge
FONT = (15.0, 20.0)            # glyph size (stock 18 x 24)
TFONT = (12.0, 16.0)           # the title's
TOP = 114.0                    # the box's top edge (screen centre = 0, +y up)
HEIGHT = -(ROW_Y0 + ROW_DY * (ROWS - 1)) + 18.0
INSET = 11.0                   # the fill, inside the frame's edge
SCRL_Y, CAP = -30.0, 16.0      # the scroll line's cap (top edge, under the title) and its height
TRACK = HEIGHT - INSET + SCRL_Y - CAP - 3.0   # the line, from under the cap to the fill's bottom edge
KNOB = 22.0
VAL_RIGHT = WIDTH / 2 - 34.0   # the value column's right edge (left of the scroll line), from the box's centre
VAL_W = 120.0
TABS, TAB_W = 4, 62.0          # tabs in the title row, centred, TAB_W apart

def sections(d):
    hdr = struct.unpack_from("<H", d, 6)[0]; n = struct.unpack_from("<I", d, 0x10)[0]
    off, out = hdr, []
    for _ in range(n):
        size = struct.unpack_from("<I", d, off + 4)[0]
        out.append(bytes(d[off:off + size])); off += size
    return d[:hdr], out

def pname(s): return s[0xC:0x1C].split(b"\0")[0].decode()

def pane(src, name, pos=None, size=None, font=None, alpha=None, origin=None, textpos=None):
    """A copy of section src (pan1/pic1/txt1/wnd1/bnd1) with a new name, position, size, font size; origin (the
    pane's anchor) and textpos (where the text sits in its box): H + 3 V, H 0 left 1 centre 2 right, V 0 top..."""
    s = bytearray(src)
    if origin is not None: s[9] = origin
    if textpos is not None:
        assert s[:4] == b"txt1"
        s[0x54] = textpos
    s[0xC:0x1C] = name.encode().ljust(0x10, b"\0")
    if pos is not None: struct.pack_into("<2f", s, 0x24, *pos)
    if size is not None: struct.pack_into("<2f", s, 0x44, *size)
    if alpha is not None: s[0xA] = alpha
    if font is not None:
        assert s[:4] == b"txt1"
        struct.pack_into("<2f", s, 0x64, *font)
        struct.pack_into("<2f", s, 0x6c, 0.0, 2.0)          # character / line spacing
    return bytes(s)

PAS, PAE = b"pas1" + struct.pack("<I", 8), b"pae1" + struct.pack("<I", 8)

def build(bclyt):
    head, secs = sections(bclyt)
    first_pane = next(i for i, s in enumerate(secs) if s[:4] == b"pan1")
    keep = secs[:first_pane]                                  # lyt1 txl1 fnl1 mat1, unchanged
    by = {pname(s): s for s in secs if s[:4] in (b"pan1", b"pic1", b"txt1", b"wnd1", b"bnd1")}
    root_group = next(s for s in secs if s[:4] == b"grp1")    # "RootGroup", no panes
    dx = (WIDTH - 234.0) / 2                                  # rows keep the stock left margin
    out = [by["RootPane"], PAS,
           pane(by["N_slct_win"], "N_vmenu", pos=(0.0, TOP)), PAS,
           pane(by["W_slct_sh_00"], "W_vbox_sh", pos=(4.0, -4.0), size=(WIDTH + 1, HEIGHT)),
           # the fill: the bubble frame (a window pane) has none; stock draws P_pattern_00 under it (76% opaque)
           # (inset by about the frame's width: the frame, drawn over it, hides its corners)
           pane(by["P_pattern_00"], "P_fill", pos=(0.0, -INSET), size=(WIDTH - 2 * INSET, HEIGHT - 2 * INSET), alpha=255),
           pane(by["W_slct_00"], "W_vbox", pos=(0.0, 0.0), size=(WIDTH, HEIGHT)), PAS,
           pane(by["N_meg_00"], "N_title", pos=(-70.0 - dx - 22.0, TITLE_Y)), PAS,
           pane(by["S_meg_00"], "S_title", pos=(1.0, -1.0), size=(WIDTH - 30, 18.0), font=TFONT),
           pane(by["T_meg_00"], "T_title", size=(WIDTH - 30, 18.0), font=TFONT),
           PAE]
    for k in range(TABS):                                     # tabs: centred text, hidden unless the page has tabs
        x = (k - (TABS - 1) / 2) * TAB_W
        out += [pane(by["N_meg_00"], f"N_tab_{k}", pos=(x, TITLE_Y), origin=4), PAS,     # (no shadow: every text pane
                pane(by["T_meg_00"], f"T_tab_{k}", size=(TAB_W, 18.0), font=TFONT, origin=4, textpos=1),   # costs command-
                PAE]                                                                     # list space, see vui.c)
    out += [pane(by["P_undrLine_00"], "P_tline", pos=(-(WIDTH - 40) / 2, TITLE_Y - 11.0), size=(WIDTH - 40, 1.8))]   # (anchored left)
    for i in range(ROWS):
        k = i % 6                                             # the stock rows' materials, reused
        y = ROW_Y0 + ROW_DY * i
        out += [pane(by[f"N_meg_0{k}"], f"N_row_{i:02d}", pos=(-70.0 - dx, y)), PAS,
                pane(by[f"S_meg_0{k}"], f"S_row_{i:02d}", pos=(1.5, -1.5), size=(WIDTH - 40, 22.0), font=FONT),
                pane(by[f"P_undrLine_0{k}"], f"P_line_{i:02d}", pos=(0.0, -9.0), size=(WIDTH - 70, 1.8)),
                pane(by[f"T_meg_0{k}"], f"T_row_{i:02d}", size=(WIDTH - 40, 22.0), font=FONT),
                # the value column: anchored and set on its right edge (N_row sits at -70 - dx); no shadow
                pane(by[f"T_meg_0{k}"], f"V_row_{i:02d}", pos=(VAL_RIGHT + 70.0 + dx, 0.0), size=(VAL_W, 22.0),
                     font=FONT, origin=5, textpos=2),
                PAE]
    out += [pane(by["N_slct_00"], "N_cur", pos=(-70.0 - dx, ROW_Y0)), PAS,
            pane(by["P_crsl_sh_00"], "P_cur_sh", size=(28.0, 28.0)),
            pane(by["P_crsl_00"], "P_cur", size=(28.0, 28.0)),
            PAE, PAE]                                         # end of W_vbox's children
    # the scroll line (anchored top centre: the cap, the line hanging under it) and its knob (anchored on its right
    # edge, so x = half its width centres it); blob/vui.c moves the knob along the line
    out += [pane(by["im_scrol_Line_01"], "N_scrl", pos=(WIDTH / 2 - 16.0, SCRL_Y), alpha=255), PAS,
            pane(by["im_scrol_Line_00"], "P_track", pos=(0.0, -CAP), size=(12.0, TRACK)),
            pane(by["P_anlg_crsl_00"], "P_knob", pos=(KNOB / 2, -CAP - KNOB / 2), size=(KNOB, KNOB), alpha=255),
            PAE]
    out += [PAE, PAE, root_group]                             # N_vmenu, RootPane
    body = b"".join(keep + out)
    res = bytearray(head) + body
    struct.pack_into("<I", res, 0x0C, len(res))
    struct.pack_into("<I", res, 0x10, len(keep) + len(out))
    return bytes(res)

if __name__ == "__main__":
    import shutil
    shutil.rmtree(WORK, ignore_errors=True)
    darc.extract(SRC_ARC, WORK)
    p = os.path.join(WORK, "blyt", "slct_win.bclyt")
    data = build(open(p, "rb").read())
    open(p, "wb").write(data)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack(WORK, OUT, SRC_ARC)
    with open(f"{ROOT}/blob/vmenu_layout.h", "w", newline="\n") as h:
        h.write("/* generated by tools/build_vmenu.py: the menu box's geometry (layout units; screen centre 0, +y up) */\n")
        for k, v in (("ROWS", ROWS), ("BOX_TOP", TOP), ("BOX_W", WIDTH), ("BOX_H", HEIGHT), ("ROW_Y0", ROW_Y0),
                     ("ROW_DY", ROW_DY), ("SCRL_Y", SCRL_Y), ("SCRL_CAP", CAP), ("TRACK", TRACK), ("KNOB", KNOB),
                     ("TITLE_Y", TITLE_Y), ("VAL_RIGHT", VAL_RIGHT), ("VAL_W", VAL_W), ("TABS", TABS), ("TAB_W", TAB_W)):
            h.write(f"#define {k} {v if isinstance(v, int) else f'({v:.1f}f)'}\n")
    print(f"wrote {OUT}: {os.path.getsize(OUT)} bytes, box {WIDTH:.0f} x {HEIGHT:.0f}, {ROWS} rows, scroll line {TRACK:.0f}")
