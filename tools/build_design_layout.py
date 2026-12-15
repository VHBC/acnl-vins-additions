"""Build romfs/Layout/mydsnWin/m_design.arc: the pocket design screen (BsMenuMyDesign) gains a round "pattern
storage" button in its bottom-left corner.

The screen's own round button N_Mii (bottom right, hidden unless the Mii feature applies) is copied as N_vbook at
the mirrored place: shadow P_vbk_sh, teal disc P_vbk_btn, mint disc P_vbk_btn1, icon P_vbk_logo (the book of
custom_button/vins_book.png, tools/make_book_icon.py, as timg/vins_book.bclim) and the tap area B_vbook_00. Each
picture gets its own copy of the original's material (same name as the pane, as the stock ones), and the group
G_vbook lists the three pictures the button animations move. The four button animations
(m_design_scrn_touch / _select / _touch_ok / _select_ok) get copies of their N_Mii entries renamed to ours, so
the button squishes and highlights like the stock one. blob/design.c registers the button with the screen's
controller (the same calls the game makes for N_Mii) and acts on it. N_vqr is the same again on N_Mii's own spot, with the
QR icon (custom_button/vins_qr.png, tools/make_qr_icon.py), hidden until blob/design.c shows it where ModuleShop is loaded.
N_vqrm, in the page control's place and hidden until the QR button is pressed, holds N_vqrb with the two wide buttons (N_vsc and
N_vmk: custom_button/vins_pill.png, tools/make_pill.py, under text in the page number's font; tap areas B_vscan, B_vmake) and
T_vhint, the line blob/design.c writes while it waits for a pattern.

T_vroll (hidden): the roller's line "Roller: <design>", written by port_design.cpp in tool mode.
P_vroll (the pattern roller's green box, 2026-11-16): a copy of the screen's own selection frame P_slct_crsl (its
corner texture mirrored into a box, coloured by the pane's vertex colours) in a deeper green and a little bigger, a child
of N_dsgn beside the ten designs, hidden; the native port_design.cpp puts it on the design loaded into the roller (that
design's own position, which the game sets) while the roller is in the player's hand.

The page control N_vpage (bottom centre, hidden until blob/design.c shows it on the pattern screen) reuses the storage
screen's own pieces from m_design_change: the arrows (P_allo_T / _B and their shadows, turned to point left and right)
and the page text T_page_T (font Garden_msg_size16, so this layout gains that font in a fnl1 section).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import darc, bclim
from build_layout import sections, name, rebuild_txl1, mat_entries, rebuild_mat1
from PIL import Image
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SRC_ARC = f"{ROOT}/work/lay/romfs/Layout/mydsnWin/m_design.arc"
OUT = f"{ROOT}/mod/romfs/Layout/mydsnWin/m_design.arc"
ICON = f"{ROOT}/custom_button/vins_book.png"
TEX = "vins_book.bclim"
ICON_QR = f"{ROOT}/custom_button/vins_qr.png"
TEX_QR = "vins_qr.bclim"
PILL = f"{ROOT}/custom_button/vins_pill.png"
TEX_PILL = "vins_pill.bclim"
PILL_X, PILL_SIZE = 47.0, (96.0, 48.0)             # either side of the centre; the art's margins leave a 90 x 36 button
INK = (128, 24, 80, 255)                           # the icons' dark magenta: text on the pale buttons
POS_X = -123.0                                     # N_Mii is at (123, -77)
# stock pane -> our pane (pictures share the name with their material)
PANES = {"N_Mii": "N_vbook", "P_btn_sh_00": "P_vbk_sh", "P_btn_00": "P_vbk_btn", "P_btn_01": "P_vbk_btn1",
         "P_Mii_logo": "P_vbk_logo", "B_chara_00": "B_vbook_00"}
GROUP = ("G_vbook", ["P_vbk_btn", "P_vbk_btn1", "P_vbk_logo"])
QR_X = 123.0
PANES_QR = {"N_Mii": "N_vqr", "P_btn_sh_00": "P_vqr_sh", "P_btn_00": "P_vqr_btn", "P_btn_01": "P_vqr_btn1",
            "P_Mii_logo": "P_vqr_logo", "B_chara_00": "B_vqr_00"}
GROUP_QR = ("G_vqr", ["P_vqr_btn", "P_vqr_btn1", "P_vqr_logo"])
# pink instead of the Mii button's teal (the screen: background 255,109,165, pink tab 203,41,132, trim 255,208,239)
VCOLS = {"P_btn_00": ((236, 64, 150), (204, 38, 124)),      # outer disc, top -> bottom
         "P_btn_01": ((255, 226, 242), (255, 196, 228))}    # inner disc
ANIMS = ["m_design_scrn_touch", "m_design_scrn_select", "m_design_scrn_touch_ok", "m_design_scrn_select_ok"]
ANIM_MAP = {(0, "P_btn_00"): ("P_vbk_btn", "P_vqr_btn"), (0, "P_btn_01"): ("P_vbk_btn1", "P_vqr_btn1"),
            (0, "P_Mii_texture"): ("P_vbk_logo", "P_vqr_logo"),
            (1, "P_Mii_logo"): ("P_vbk_logo", "P_vqr_logo")}       # (is material, stock name) -> ours

PAGE_X = 46.0                                      # the arrows, either side of the page text
ROLL_SIZE = 70.0                                   # the roller's box (the designs are 64, the stock frame 64)
ROLL_COLS = ((40, 200, 70), (10, 150, 50))         # deeper green than the stock frame (216,255,0 -> 0,255,0)
ROLL_INK = (24, 84, 36, 255)                       # the roller's line: dark green
ROLL_TEXT_Y = 89.5                                 # in N_m_design (itself at y -5): the gap between the tabs and the designs
ROLL_TEXT_SCALE = 0.9                              # its letters a little smaller than the page counter's
PAGE_TEXT = "1/13"
PAGE_BUF = 24                                      # text buffer, bytes

def nm16(s): return s.encode().ljust(16, b"\0")

def build_layout(bclyt, change):
    head, secs = sections(bclyt)
    chead, csecs = sections(change)
    ti = next(i for i, s in enumerate(secs) if s[0] == b"txl1")
    secs[ti][1], tex_index = rebuild_txl1(secs[ti][1], [TEX, "my_cmn_allo_B.bclim", "my_cmn_allo_T.bclim", TEX_QR, TEX_PILL])
    assert not any(s[0] == b"fnl1" for s in secs)
    secs.insert(ti + 1, [b"fnl1", next(s[1] for s in csecs if s[0] == b"fnl1")])
    mi = next(i for i, s in enumerate(secs) if s[0] == b"mat1")
    mats = mat_entries(secs[mi][1])
    mnames = [m[:20].split(b"\0")[0].decode() for m in mats]
    new_mats, mat_of = [], {}
    for stock in ("P_btn_sh_00", "P_btn_00", "P_btn_01", "P_Mii_logo"):
        m = bytearray(mats[mnames.index(stock)])
        assert struct.unpack_from("<I", m, 0x30)[0] == 0x15 and len(m) == 0x50     # 1 texture, plain
        m[0:20] = PANES[stock].encode().ljust(20, b"\0")
        if stock == "P_Mii_logo":
            struct.pack_into("<H", m, 0x34, tex_index)
        mat_of[stock] = len(mats) + len(new_mats); new_mats.append(bytes(m))
    mat_qr = {}
    for stock in ("P_btn_sh_00", "P_btn_00", "P_btn_01", "P_Mii_logo"):
        m = bytearray(mats[mnames.index(stock)])
        m[0:20] = PANES_QR[stock].encode().ljust(20, b"\0")
        if stock == "P_Mii_logo":
            struct.pack_into("<H", m, 0x34, tex_index + 3)
        mat_qr[stock] = len(mats) + len(new_mats); new_mats.append(bytes(m))
    m = bytearray(mats[mnames.index("P_slct_crsl")])
    m[0:20] = b"P_vroll".ljust(20, b"\0")
    mat_roll = len(mats) + len(new_mats); new_mats.append(bytes(m))
    m = bytearray(mats[mnames.index("P_Mii_logo")])
    m[0:20] = b"P_vpill".ljust(20, b"\0")
    struct.pack_into("<H", m, 0x34, tex_index + 4)
    mat_pill = len(mats) + len(new_mats); new_mats.append(bytes(m))
    cmats = mat_entries(next(s[1] for s in csecs if s[0] == b"mat1"))
    cnames = [m[:20].split(b"\0")[0].decode() for m in cmats]
    cmat_of = {}
    for stock, ours, tex in (("T_page_T", "T_vpage", None), ("P_allo_T_sh", "P_vprv_s", 2), ("P_allo_T", "P_vprv", 2),
                             ("P_allo_B_sh", "P_vnxt_s", 1), ("P_allo_B", "P_vnxt", 1)):
        m = bytearray(cmats[cnames.index(stock)])
        m[0:20] = ours.encode().ljust(20, b"\0")
        if tex is not None: struct.pack_into("<H", m, 0x34, tex_index + tex)
        cmat_of[ours] = len(mats) + len(new_mats); new_mats.append(bytes(m))
    secs[mi][1], _ = rebuild_mat1(secs[mi][1], new_mats)
    idx = {name(s[1]): i for i, s in enumerate(secs) if s[0] in (b"pan1", b"pic1", b"bnd1")}
    def copy(stock, pos=None, names=PANES, mat=mat_of):
        p = bytearray(secs[idx[stock]][1])
        p[0xC:0x1C] = nm16(names[stock])
        if pos is not None: struct.pack_into("<f", p, 0x24, pos)
        if p[:4] == b"pic1": struct.pack_into("<H", p, 0x5C, mat[stock])
        if stock in VCOLS:                                   # vertex colours: top-left, top-right, bottom-left, bottom-right
            t, b = VCOLS[stock]
            p[0x4C:0x5C] = bytes(t) + b"\xff" + bytes(t) + b"\xff" + bytes(b) + b"\xff" + bytes(b) + b"\xff"
        return [p[:4], bytes(p)]
    pas = next(s for s in secs if s[0] == b"pas1")[1]; pae = next(s for s in secs if s[0] == b"pae1")[1]
    group = copy("N_Mii", POS_X)
    group[1] = bytes([group[1][8] & ~1]).join([group[1][:8], group[1][9:]])   # hidden: blob/design.c shows it on
                                                                              # the pattern screen only
    new = [group, [b"pas1", pas],
           copy("P_btn_sh_00"), copy("P_btn_00"), [b"pas1", pas], copy("P_btn_01"), copy("P_Mii_logo"),
           [b"pae1", pae], copy("B_chara_00"), [b"pae1", pae]]
    qgroup = copy("N_Mii", QR_X, PANES_QR, mat_qr)
    qgroup[1] = bytes([qgroup[1][8] & ~1]).join([qgroup[1][:8], qgroup[1][9:]])
    q = lambda stock: copy(stock, None, PANES_QR, mat_qr)
    new += [qgroup, [b"pas1", pas],
            q("P_btn_sh_00"), q("P_btn_00"), [b"pas1", pas], q("P_btn_01"), q("P_Mii_logo"),
            [b"pae1", pae], q("B_chara_00"), [b"pae1", pae]]
    cidx = {name(s[1]): i for i, s in enumerate(csecs) if s[0] in (b"pic1", b"txt1")}
    def arrow(stock, ours, x, y):                          # a picture of the change layout, turned a quarter
        p = bytearray(csecs[cidx[stock]][1])
        p[0xC:0x1C] = nm16(ours)
        struct.pack_into("<3f", p, 0x24, x, y, 0.0)
        struct.pack_into("<f", p, 0x38, 90.0)              # z rotation: up -> left, down -> right
        struct.pack_into("<H", p, 0x5C, cmat_of[ours])
        return [b"pic1", bytes(p)]
    def bound(ours, x, w=44.0, h=44.0):
        p = bytearray(secs[idx["B_chara_00"]][1])
        p[0xC:0x1C] = nm16(ours)
        struct.pack_into("<2f", p, 0x24, x, 0.0)
        struct.pack_into("<2f", p, 0x44, w, h)
        return [b"bnd1", bytes(p)]
    def text_pane(nm, s, w, buf, ink=None, visible=1):
        t = bytearray(csecs[cidx["T_page_T"]][1][:0x74])
        t[0xC:0x1C] = nm16(nm)
        t[8] = (t[8] & ~1) | visible
        struct.pack_into("<2f", t, 0x24, 0.0, 0.0)
        struct.pack_into("<2f", t, 0x44, w, 20.0)
        text = (s + "\0").encode("utf-16-le")
        struct.pack_into("<HH", t, 0x4C, buf, len(text))
        struct.pack_into("<H", t, 0x50, cmat_of["T_vpage"])
        struct.pack_into("<I", t, 0x58, 0x74)
        if ink: t[0x5C:0x64] = bytes(ink) * 2
        t += text.ljust(buf, b"\0")
        struct.pack_into("<I", t, 4, len(t))
        return t
    t = text_pane("T_vpage", PAGE_TEXT, 60.0, PAGE_BUF)
    pgroup = bytearray(secs[idx["N_Mii"]][1])
    pgroup[0xC:0x1C] = nm16("N_vpage")
    pgroup[8] &= ~1
    struct.pack_into("<f", pgroup, 0x24, 0.0)
    new += [[b"pan1", bytes(pgroup)], [b"pas1", pas], [b"txt1", bytes(t)],
            arrow("P_allo_T_sh", "P_vprv_s", -PAGE_X + 1, -2.0), arrow("P_allo_T", "P_vprv", -PAGE_X, 0.0),
            arrow("P_allo_B_sh", "P_vnxt_s", PAGE_X + 1, -2.0), arrow("P_allo_B", "P_vnxt", PAGE_X, 0.0),
            bound("B_vprv", -PAGE_X), bound("B_vnxt", PAGE_X), [b"pae1", pae]]
    def panel(nm, x, visible):
        p = bytearray(secs[idx["N_Mii"]][1])
        p[0xC:0x1C] = nm16(nm)
        p[8] = (p[8] & ~1) | visible
        struct.pack_into("<f", p, 0x24, x)
        return p
    def wide(nm, label, tap, x):                           # a pane, so the art and the text press together
        g = panel(nm, x, 1)
        struct.pack_into("<f", g, 0x28, 0.0)
        pic = bytearray(secs[idx["P_Mii_logo"]][1])
        pic[0xC:0x1C] = nm16("P_v" + nm[3:] + "bg")
        struct.pack_into("<2f", pic, 0x44, *PILL_SIZE)
        struct.pack_into("<H", pic, 0x5C, mat_pill)
        return [[b"pan1", bytes(g)], [b"pas1", pas], [b"pic1", bytes(pic)],
                [b"txt1", bytes(text_pane("T_v" + nm[3:], label, 70.0, 16, INK))], [b"pae1", pae], bound(tap, x, 88.0, 36.0)]
    main = panel("N_vqrm", 0.0, 0)
    pills = panel("N_vqrb", 0.0, 1)
    struct.pack_into("<f", pills, 0x28, 0.0)
    new += [[b"pan1", bytes(main)], [b"pas1", pas], [b"pan1", bytes(pills)], [b"pas1", pas]]
    new += wide("N_vsc", "Scan", "B_vscan", -PILL_X) + wide("N_vmk", "Make", "B_vmake", PILL_X)
    new += [[b"pae1", pae], [b"txt1", bytes(text_pane("T_vhint", "Choose a pattern", 190.0, 64, None, 0))], [b"pae1", pae]]
    tr = text_pane("T_vroll", "Pattern Roller: pattern name", 312.0, 96, ROLL_INK, 0)   # the roller's line, hidden
    struct.pack_into("<2f", tr, 0x24, 0.0, ROLL_TEXT_Y)
    fw, fh = struct.unpack_from("<2f", tr, 0x64)
    struct.pack_into("<2f", tr, 0x64, fw * ROLL_TEXT_SCALE, fh * ROLL_TEXT_SCALE)
    new += [[b"txt1", bytes(tr)]]
    # the roller's green box: after B_dsgn_09, in N_dsgn's children
    roll = bytearray(secs[idx["P_slct_crsl"]][1])
    roll[0xC:0x1C] = nm16("P_vroll")
    roll[8] &= ~1                                          # hidden (port_design.cpp shows it)
    roll[0xA] = 255                                        # opaque (the stock frame's 0: its animation fades it in)
    struct.pack_into("<2f", roll, 0x24, 0.0, 0.0)
    struct.pack_into("<2f", roll, 0x44, ROLL_SIZE, ROLL_SIZE)
    struct.pack_into("<H", roll, 0x5C, mat_roll)
    t_, b_ = ROLL_COLS
    roll[0x4C:0x5C] = bytes(t_) + b"\xff" + bytes(t_) + b"\xff" + bytes(b_) + b"\xff" + bytes(b_) + b"\xff"
    at = idx["B_dsgn_09"] + 1
    secs[at:at] = [[b"pic1", bytes(roll)]]
    idx = {name(s[1]): i for i, s in enumerate(secs) if s[0] in (b"pan1", b"pic1", b"bnd1")}
    # after N_Mii's block: its pae1 is the one right after B_chara_00
    end = idx["B_chara_00"] + 1
    assert secs[end][0] == b"pae1"
    secs[end + 1:end + 1] = new
    # the group, as a child of the root group (before the last gre1)
    for gname, members in (GROUP, GROUP_QR):
        g = b"grp1" + b"\0" * 4 + nm16(gname) + struct.pack("<HH", len(members), 0) + b"".join(nm16(m) for m in members)
        g = g[:4] + struct.pack("<I", len(g)) + g[8:]
        last = max(i for i, s in enumerate(secs) if s[0] == b"gre1")
        secs.insert(last, [b"grp1", g])
    body = b"".join(s[1] for s in secs)
    head = bytearray(head)
    struct.pack_into("<I", head, 0xC, len(head) + len(body))
    struct.pack_into("<I", head, 0x10, len(secs))
    return bytes(head) + body

def build_anim(d):
    """copies of the stock button's entries, renamed to our panes / materials"""
    d = bytearray(d)
    hdr = struct.unpack_from("<H", d, 6)[0]; nsec = struct.unpack_from("<I", d, 0x10)[0]
    off = hdr; out = bytearray(d[:hdr])
    for _ in range(nsec):
        tag = bytes(d[off:off + 4]); size = struct.unpack_from("<I", d, off + 4)[0]
        sec = bytes(d[off:off + size]); off += size
        if tag == b"pai1":
            nent, ent_off = struct.unpack_from("<HI", sec, 0xE)
            offs = [struct.unpack_from("<I", sec, ent_off + 4 * i)[0] for i in range(nent)] + [len(sec)]
            ents = [sec[offs[i]:offs[i + 1]] for i in range(nent)]
            have = {(e[0x15], e[:0x14].split(b"\0")[0].decode()) for e in ents}
            add = []
            for e in ents:
                key = (e[0x15], e[:0x14].split(b"\0")[0].decode())
                for ours in ANIM_MAP.get(key, ()):
                    if (key[0], ours) not in have:
                        have.add((key[0], ours))
                        add.append(ours.encode().ljust(0x14, b"\0") + e[0x14:])
            ents += add
            table_end = ent_off + 4 * len(ents)
            pos = table_end; table = b""; blob = b""
            for e in ents:
                table += struct.pack("<I", pos + len(blob)); blob += e
            sec = bytearray(sec[:ent_off]) + table + blob
            struct.pack_into("<H", sec, 0xE, len(ents))
            struct.pack_into("<I", sec, 4, len(sec))
            sec = bytes(sec)
        out += sec
    struct.pack_into("<I", out, 0xC, len(out))
    return bytes(out)

if __name__ == "__main__":
    tmp = f"{ROOT}/work/lay/build_m_design"
    darc.extract(SRC_ARC, tmp)
    p = f"{tmp}/blyt/m_design_scrn.bclyt"
    d = build_layout(open(p, "rb").read(), open(f"{tmp}/blyt/m_design_change.bclyt", "rb").read()); open(p, "wb").write(d)
    for a in ANIMS:
        p = f"{tmp}/anim/{a}.bclan"
        d = build_anim(open(p, "rb").read()); open(p, "wb").write(d)
    img = Image.open(ICON).convert("RGBA")
    assert img.size == (64, 64), img.size
    open(f"{tmp}/timg/{TEX}", "wb").write(bclim.encode_rgba8(img))
    img = Image.open(ICON_QR).convert("RGBA")
    assert img.size == (64, 64), img.size
    open(f"{tmp}/timg/{TEX_QR}", "wb").write(bclim.encode_rgba8(img))
    img = Image.open(PILL).convert("RGBA")
    assert img.size == (128, 64), img.size
    open(f"{tmp}/timg/{TEX_PILL}", "wb").write(bclim.encode_rgba8(img))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack_add(tmp, OUT, SRC_ARC, [f"timg/{TEX}", f"timg/{TEX_PILL}", f"timg/{TEX_QR}"])
    print("wrote", OUT, os.path.getsize(OUT))
