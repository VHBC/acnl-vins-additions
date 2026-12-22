"""The town map of a town that has not the game's 5 x 4 playable acres: romfs/Layout/Menu/map_village_small.arc (4 x 4),
map_village_large.arc (7 x 6), map_village_wide.arc (9 x 8, extra large) and map_village_big.arc (5 x 8, the first
extra big towns).

A copy of the game's Layout/Menu/map_village.arc whose map layout (blyt/map_00.bclyt) shows that many acres. Everything else in the archive (the icons' layouts, the list, the animations, the pictures) is
the game's. The game opens it in place of map_village.arc while such a town is on screen (native:
port_bigtown.cpp MapArc), so regular towns keep the game's own file.

The game's layout: 30 picture panes under N_map: P_mp_00..19 the 5 x 4 acres (36 x 36 px, row by row from the top
left), P_mp_20..24 the strip above them (acre row 0, the railway: 36 x 22), P_mp_25..29 the strip below (the sea:
36 x 9). The markers are placed from P_mp_00's size and from "acres across / down" of the whole town (7 x 6 with
the border), taking the whole town as centred on N_map.

5 x 8: an acre is 20 x 20 px, so the ten rows are centred the same way; P_mp_00..19 are rows 1..4, the new
P_mp_30..49 rows 5..8 (each with a material of its own, as the game sets a pane's picture through its material),
the strips are 20 x 12 and 20 x 5, and N_mp_win_00 (the rectangle the player's marker is kept in) follows. The
frame (the shadow W_mp_win_00 and the tiled background P_mp_win_00, 190 x 184) becomes 110 x 186 around the
narrower, taller picture, its tiles kept at their size. The markers' layouts (map_icon_00, _01, _exb_00) are
drawn at 0.75 of their size (N_All's scale), as an acre is 20 px instead of 36.

9 x 8: the same, nine acres across (180 px, the width of the game's own picture, so the frame stays 190 wide). The
acre number n (row by row) is on the pane P_mp_n, from 20 on P_mp_(n + 10): 30..81; the strip above has the game's
20..23 at its left (22 the station), 82..85, and the game's right end 24; the one below 25..28, 86..89, 29. The pane
P_mp_00 is a thousandth of a pixel wider than the others: that is how the native code tells this layout from 5 x 8.

7 x 6: the same numbering, acres of 26 px (182 x 156 px of them) and the markers at 0.85.

4 x 4: the game's 36 px acres, strips and frame, one column less: the acres are on the panes 0..15, the strips on
20, 21, 22, 24 and 25, 26, 27, 29; the panes left over are hidden. Its mark is the same thousandth of a pixel.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import darc
from build_layout import sections, name, mat_entries, rebuild_mat1

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_ARC = f"{ROOT}/work/lay/romfs/Layout/Menu/map_village.arc"
OUT_DIR = f"{ROOT}/mod/romfs/Layout/Menu"
MARK = 2.0 ** -10               # P_mp_00 wider by this: the mark of two of the layouts (port_bigtown.cpp MAP_MARK)
# file: acres across, acres down, an acre (px, the game's: 36), the strips' heights (the game's: 22 and 9), the frame
# (the game's: 190 x 184 around a picture of 180 x 175), the markers' scale, P_mp_00's extra width
KINDS = {
    "map_village_big.arc": (5, 8, 20.0, 12.0, 5.0, (110.0, 186.0), 0.75, 0.0),
    "map_village_wide.arc": (9, 8, 20.0, 12.0, 5.0, (190.0, 186.0), 0.75, MARK),
    "map_village_large.arc": (7, 6, 26.0, 16.0, 6.0, (190.0, 186.0), 0.85, 0.0),
    "map_village_small.arc": (4, 4, 36.0, 22.0, 9.0, (190.0, 184.0), 1.0, MARK),
}


def panes(cols, rows_in):
    """(rows of acres, the strip above, the strip below) as pane numbers, and each new pane's model"""
    acre = [n if n < 20 else n + 10 for n in range(cols * rows_in)]
    above, below, model = [20, 21, 22, 23][:cols - 1], [25, 26, 27, 28][:cols - 1], {n: 0 for n in acre if n >= 30}
    for k in range(cols - 5):
        above.append(82 + k)
        below.append(86 + k)
        model[82 + k] = 21 if k % 2 == 0 else 23
        model[86 + k] = 26
    return acre, above + [24], below + [29], model


def place(sec, x, y, w, h):
    s = bytearray(sec)
    struct.pack_into("<2f", s, 0x24, x, y)
    struct.pack_into("<2f", s, 0x44, w, h)
    return bytes(s)


def hide(sec):
    s = bytearray(sec)
    assert s[8] & 1                                       # (the pane's "visible" flag)
    s[8] &= 0xFE
    return place(s, 0.0, 0.0, 0.0, 0.0)


def build(bclyt, COLS, ROWS_IN, ACRE, TOP, BOTTOM, FRAME, mark):
    acre, above, below, model = panes(COLS, ROWS_IN)
    ROWS = ROWS_IN + 2                                    # with the railway row and the sea row

    def row_y(r):
        """Centre of acre row r (0 = the railway row) with the whole town centred on N_map"""
        return ACRE * (ROWS / 2 - 0.5 - r)

    def col_x(c):
        return ACRE * (c - (COLS - 1) / 2)

    head, secs = sections(bclyt)
    idx = {name(s[1]): i for i, s in enumerate(secs) if s[0] in (b"pan1", b"pic1", b"txt1", b"bnd1", b"wnd1")}
    for i in range(30):
        s = secs[idx[f"P_mp_{i:02d}"]]
        assert s[0] == b"pic1" and len(s[1]) == 0x80, (i, s[0], len(s[1]))
    assert struct.unpack_from("<2f", secs[idx["P_mp_00"]][1], 0x44) == (36.0, 36.0)
    # materials for the new panes: copies of their models'
    mi = next(i for i, s in enumerate(secs) if s[0] == b"mat1")
    mats = mat_entries(secs[mi][1])
    names = [m[:20].split(b"\0")[0].decode() for m in mats]
    new = []
    for i in sorted(model):
        m = bytearray(mats[names.index(f"P_mp_{model[i]:02d}")])
        m[0:20] = f"P_mp_{i:02d}".encode().ljust(20, b"\0")
        new.append(bytes(m))
    secs[mi][1], first_mat = rebuild_mat1(secs[mi][1], new)
    # every pane's place: the acres, the strip above (its bottom edge on row 1's top edge), the strip below
    spot = {}
    for n, i in enumerate(acre):
        spot[i] = (col_x(n % COLS), row_y(1 + n // COLS), ACRE, ACRE)
    for c in range(COLS):
        spot[above[c]] = (col_x(c), row_y(1) + ACRE / 2 + TOP / 2, ACRE, TOP)
        spot[below[c]] = (col_x(c), row_y(ROWS_IN) - ACRE / 2 - BOTTOM / 2, ACRE, BOTTOM)
    spot[0] = spot[0][:2] + (ACRE + mark, ACRE)
    extra = []                                            # the new ones go after P_mp_29 (still inside N_map)
    for n, i in enumerate(sorted(model)):
        s = bytearray(place(secs[idx[f"P_mp_{model[i]:02d}"]][1], *spot[i]))
        s[0xC:0x1C] = f"P_mp_{i:02d}".encode().ljust(0x10, b"\0")
        struct.pack_into("<H", s, 0x5C, first_mat + n)
        extra.append([b"pic1", bytes(s)])
    for i in range(30):
        k = idx[f"P_mp_{i:02d}"]
        secs[k][1] = place(secs[k][1], *spot[i]) if i in spot else hide(secs[k][1])
    at = idx["P_mp_29"] + 1
    secs[at:at] = extra
    idx = {name(s[1]): i for i, s in enumerate(secs) if s[0] in (b"pan1", b"pic1", b"txt1", b"bnd1", b"wnd1")}
    # the rectangle the player's marker stays in: the acres plus the strip below, as the game's (178 x 162)
    k = idx["N_mp_win_00"]
    assert struct.unpack_from("<2f", secs[k][1], 0x44) == (178.0, 162.0)
    secs[k][1] = place(secs[k][1], 0.0, 0.0, COLS * ACRE - 2, ROWS_IN * ACRE + 2 * BOTTOM)
    # the frame: centred on the picture as the game's is (the game's picture spans 94..-81, its frame sits at y 5)
    k = idx["W_mp_win_00"]
    fx, fy = struct.unpack_from("<2f", secs[k][1], 0x24)
    assert (fx, fy) == (2.0, 5.0)
    top = row_y(1) + ACRE / 2 + TOP
    bottom = row_y(ROWS_IN) - ACRE / 2 - BOTTOM
    s = bytearray(secs[k][1])
    assert struct.unpack_from("<2f", s, 0x44) == (190.0, 184.0)
    struct.pack_into("<2f", s, 0x24, fx, (top + bottom) / 2 - 1.5)
    struct.pack_into("<2f", s, 0x44, *FRAME)
    secs[k][1] = bytes(s)
    k = idx["P_mp_win_00"]
    s = bytearray(secs[k][1])
    assert struct.unpack_from("<2f", s, 0x44) == (190.0, 184.0)
    struct.pack_into("<2f", s, 0x44, *FRAME)
    secs[k][1] = bytes(s)
    # its background is a tiled picture (11 x 9 tiles over 190 x 184): the same tile size on the new rectangle
    mats = mat_entries(secs[mi][1])
    n = [m[:20].split(b"\0")[0].decode() for m in mats].index("P_mp_win_00")
    m = bytearray(mats[n])
    tx, ty, rot, sx, sy = struct.unpack_from("<5f", m, 56)
    assert (tx, ty, sx, sy) == (5.25, 4.0, 11.0, 9.0), (tx, ty, sx, sy)
    nsx, nsy = sx * FRAME[0] / 190.0, sy * FRAME[1] / 184.0
    struct.pack_into("<5f", m, 56, (nsx - 1) / 2 + 0.25, (nsy - 1) / 2, rot, nsx, nsy)
    at = secs[mi][1].index(bytes(mats[n]))
    assert secs[mi][1].count(bytes(mats[n])) == 1
    secs[mi][1] = secs[mi][1][:at] + bytes(m) + secs[mi][1][at + len(m):]
    body = b"".join(s[1] for s in secs)
    head = bytearray(head)
    struct.pack_into("<I", head, 0xC, len(head) + len(body))
    struct.pack_into("<I", head, 0x10, len(secs))
    return bytes(head) + body


def shrink_icon(bclyt, scale):
    """A marker's layout with N_All drawn at that scale"""
    head, secs = sections(bclyt)
    k = next(i for i, s in enumerate(secs) if s[0] == b"pan1" and name(s[1]) == "N_All")
    s = bytearray(secs[k][1])
    assert struct.unpack_from("<2f", s, 0x3C) == (1.0, 1.0)
    struct.pack_into("<2f", s, 0x3C, scale, scale)
    secs[k][1] = bytes(s)
    return bytes(head) + b"".join(s[1] for s in secs)


def make(file, cols, rows_in, acre, top, bottom, frame, icon_scale, mark):
    tmp = f"{ROOT}/work/lay/build_{file[:-4]}"
    darc.extract(SRC_ARC, tmp)
    p = f"{tmp}/blyt/map_00.bclyt"
    src = open(p, "rb").read()
    out = build(src, cols, rows_in, acre, top, bottom, frame, mark)
    open(p, "wb").write(out)
    for icon in ("map_icon_00", "map_icon_01", "map_icon_exb_00"):
        q = f"{tmp}/blyt/{icon}.bclyt"
        d = open(q, "rb").read()
        e = shrink_icon(d, icon_scale)
        assert len(e) == len(d)
        open(q, "wb").write(e)
    os.makedirs(OUT_DIR, exist_ok=True)
    dst = f"{OUT_DIR}/{file}"
    darc.pack(tmp, dst, SRC_ARC)
    print("wrote", dst, os.path.getsize(dst), f"(layout {len(src)} -> {len(out)} bytes)")


def main():
    for file, kind in KINDS.items():
        make(file, *kind)


if __name__ == "__main__":
    main()
