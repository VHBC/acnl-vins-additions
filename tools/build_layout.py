"""Build romfs/Layout/Menu/menu_tab.arc: the bottom-screen tab bar's side tab as the Debug tab.

The bottom-left side tab (N_plus_00, normally the online "people here" list) keeps its shape and green, and its
three-people icon (P_man_00 and its children P_man_01 / 02) becomes one beetle, for "debug" (the user's request
2026-11-11: fit the game's style; it said "Debug" in text before, and the game's tabs never use text). The
beetle is a silhouette like the game's own icons (tools/make_debug_icon.py): a new texture vins_dbg.bclim, P_man_00's
material pointed at it (its white material and cream vertex gradient stay), the pane resized to the icon, its two
children hidden.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import darc
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SRC_ARC = f"{ROOT}/work/lay/romfs/Layout/Menu/menu_tab.arc"
OUT = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/mod/romfs/Layout/Menu/menu_tab.arc"
DBG_TEX = "vins_dbg.bclim"                # (a new file must sort last in the archive: tools/darc.py pack_add)

def sections(d):
    hdr = struct.unpack_from("<H", d, 6)[0]; n = struct.unpack_from("<I", d, 0x10)[0]
    off = hdr; out = []
    for _ in range(n):
        size = struct.unpack_from("<I", d, off + 4)[0]
        out.append([d[off:off + 4], bytes(d[off:off + size])]); off += size
    return d[:hdr], out

def name(sec): return sec[0xC:0x1C].split(b"\0")[0].decode()

def build(bclyt):
    import make_debug_icon
    head, secs = sections(bclyt)
    ti = next(i for i, s in enumerate(secs) if s[0] == b"txl1")
    secs[ti][1], tex_index = rebuild_txl1(secs[ti][1], [DBG_TEX])
    mi = next(i for i, s in enumerate(secs) if s[0] == b"mat1")
    mats = mat_entries(secs[mi][1])
    names = [m[:20].split(b"\0")[0].decode() for m in mats]
    k = names.index("P_man_00")
    m = bytearray(mats[k])
    assert struct.unpack_from("<I", m, 0x30)[0] == 0x15 and len(m) == 0x50
    struct.pack_into("<H", m, 0x34, tex_index)
    mats[k] = bytes(m)
    pos = 12 + 4 * len(mats); offs = b""; body = b""
    for e in mats:
        offs += struct.pack("<I", pos + len(body)); body += e
    sec = secs[mi][1][:4] + struct.pack("<II", 0, len(mats)) + offs + body
    secs[mi][1] = sec[:4] + struct.pack("<I", len(sec)) + sec[8:]
    idx = {name(s[1]): i for i, s in enumerate(secs) if s[0] in (b"pan1", b"pic1", b"txt1", b"bnd1", b"wnd1")}
    man = bytearray(secs[idx["P_man_00"]][1])
    man[8] |= 1
    struct.pack_into("<2f", man, 0x44, float(make_debug_icon.ICON_SIZE), float(make_debug_icon.ICON_SIZE))
    secs[idx["P_man_00"]][1] = bytes(man)
    for child in ("P_man_01", "P_man_02"):
        c = bytearray(secs[idx[child]][1]); c[8] &= ~1; secs[idx[child]][1] = bytes(c)
    body = b"".join(s[1] for s in secs)
    head = bytearray(head)
    struct.pack_into("<I", head, 0xC, len(head) + len(body))
    struct.pack_into("<I", head, 0x10, len(secs))
    return bytes(head) + body

def main_tab():
    import bclim, make_debug_icon
    tmp = f"{ROOT}/work/lay/build_menu_tab"
    darc.extract(SRC_ARC, tmp)
    p = f"{tmp}/blyt/menu_tab.bclyt"
    open(p, "wb").write(build(open(f"{ROOT}/work/lay/menu_tab/blyt/menu_tab.bclyt", "rb").read()))
    open(f"{tmp}/timg/{DBG_TEX}", "wb").write(bclim.encode_rgba8(make_debug_icon.icon()))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack_add(tmp, OUT, SRC_ARC, [f"timg/{DBG_TEX}"])
    print("wrote", OUT, os.path.getsize(OUT))


# ---- the choice bubble (Layout/selWin/slct_win.arc): the Interact button, hidden until code shows it ---------
# The user's picture (custom_button/"new button.png": a 512x256 canvas with the button in its bottom-left corner,
# flush with the bottom edge, opaque at x 24..220, y 186..256) becomes timg/vins_btn.bclim (RGBA8, the 256x128
# bottom-left quarter), with its own material (a copy of the cursor's P_crsl_00 with no tint: black colour 0,
# white colour opaque white, so the texture shows as drawn) and a picture pane P_vins_btn under the group
# N_vins_btn, shown at half size in the bottom-left corner of the touch screen. blob/kiss.c shows the group and
# has the tap rectangle in screen pixels, which must follow BTN_POS and the picture's opaque area.
import bclim
from PIL import Image
SLCT_ARC = f"{ROOT}/work/lay/romfs/Layout/selWin/slct_win.arc"
SLCT_OUT = f"{ROOT}/mod/romfs/Layout/selWin/slct_win.arc"
BTN_PNG = f"{ROOT}/custom_button/interact_bubble.png"   # tools/make_interact_btn.py (game UI pieces); was "new button.png"
BTN_CROP = (0, 128, 256, 256)     # the bottom-left quarter of the canvas: the whole button
BTN_TEX = "vins_btn.bclim"
BTN_SIZE = (128.0, 64.0)          # the 256x128 texture at half size: the button shows about 98 x 35 px
BTN_POS = (-96.0, -88.0)          # layout coordinates (origin = screen centre, y up): pane x 0..128, y 176..240 on
                                  # screen (bottom-left corner); the button itself at x 12..110, y 205..240

def rebuild_txl1(sec, names):
    old = []
    n = struct.unpack_from("<I", sec, 8)[0]
    for i in range(n):
        o = 12 + struct.unpack_from("<I", sec, 12 + 4 * i)[0]
        old.append(sec[o:sec.index(b"\0", o)].decode())
    allnames = old + names
    offs, blob = b"", b""
    for nm in allnames:
        offs += struct.pack("<I", 4 * len(allnames) + len(blob)); blob += nm.encode() + b"\0"
    body = struct.pack("<I", len(allnames)) + offs + blob
    body += bytes(-(8 + len(body)) % 4)
    return sec[:4] + struct.pack("<I", 8 + len(body)) + body, len(old)

def mat_entries(sec):
    n = struct.unpack_from("<I", sec, 8)[0]
    offs = [struct.unpack_from("<I", sec, 12 + 4 * i)[0] for i in range(n)] + [len(sec)]
    return [sec[offs[i]:offs[i + 1]] for i in range(n)]

def rebuild_mat1(sec, new):
    mats = mat_entries(sec) + new
    pos = 12 + 4 * len(mats); offs = b""; body = b""
    for m in mats:
        offs += struct.pack("<I", pos + len(body)); body += m
    out = sec[:4] + struct.pack("<II", 0, len(mats)) + offs + body
    return out[:4] + struct.pack("<I", len(out)) + out[8:], len(mats) - len(new)

def build_slct(bclyt):
    head, secs = sections(bclyt)
    ti = next(i for i, s in enumerate(secs) if s[0] == b"txl1")
    secs[ti][1], tex_index = rebuild_txl1(secs[ti][1], [BTN_TEX])
    mi = next(i for i, s in enumerate(secs) if s[0] == b"mat1")
    names = [m[:20].split(b"\0")[0].decode() for m in mat_entries(secs[mi][1])]
    mat = bytearray(mat_entries(secs[mi][1])[names.index("P_crsl_00")])
    assert struct.unpack_from("<I", mat, 0x30)[0] == 0x15 and len(mat) == 0x50   # 1 texture, 1 matrix, 1 coord gen, no TEV
    mat[0:20] = b"M_vins_btn".ljust(20, b"\0")
    mat[0x14:0x18] = bytes(4)                                 # black colour: 0 (no tint)
    mat[0x18:0x1C] = b"\xff\xff\xff\xff"                      # white colour: opaque white
    struct.pack_into("<H", mat, 0x34, tex_index)
    secs[mi][1], mat_index = rebuild_mat1(secs[mi][1], [bytes(mat)])
    idx = {name(s[1]): i for i, s in enumerate(secs) if s[0] in (b"pan1", b"pic1", b"txt1", b"bnd1", b"wnd1")}
    root = idx["RootPane"]
    group = bytearray(secs[root][1])                         # a plain pane as the group: N_vins_btn
    group[0xC:0x1C] = b"N_vins_btn".ljust(0x10, b"\0")
    group[8] &= ~1                                            # hidden; the code shows it during villager talks
    group[9] = 4                                              # origin: centre
    struct.pack_into("<3f", group, 0x24, BTN_POS[0], BTN_POS[1], 0.0)
    struct.pack_into("<3f", group, 0x30, 0.0, 0.0, 0.0)
    struct.pack_into("<2f", group, 0x3C, 1.0, 1.0)
    struct.pack_into("<2f", group, 0x44, *BTN_SIZE)
    pic = bytearray(secs[idx["P_crsl_00"]][1])                # picture pane: 4 vertex colours, material, 1 UV set
    assert len(pic) == 0x80
    pic[0xC:0x1C] = b"P_vins_btn".ljust(0x10, b"\0")
    pic[8] |= 1; pic[9] = 4; pic[0xA] = 0xFF
    struct.pack_into("<3f", pic, 0x24, 0.0, 0.0, 0.0)
    struct.pack_into("<3f", pic, 0x30, 0.0, 0.0, 0.0)
    struct.pack_into("<2f", pic, 0x3C, 1.0, 1.0)
    struct.pack_into("<2f", pic, 0x44, *BTN_SIZE)
    pic[0x4C:0x5C] = b"\xff" * 16                             # vertex colours white (the cursor's are a yellow tint)
    # UVs: the cursor's stock ones (0,0 top-left), now that tools/bclim.py keeps rows top-down
    struct.pack_into("<H", pic, 0x5C, mat_index)
    pas = next(s for s in secs if s[0] == b"pas1"); pae = next(s for s in secs if s[0] == b"pae1")
    # RootPane's children end at the pae1 that brings the depth back to RootPane's level
    depth, end = 0, None
    for i in range(root + 1, len(secs)):
        if secs[i][0] == b"pas1": depth += 1
        elif secs[i][0] == b"pae1":
            depth -= 1
            if depth == 0: end = i; break
    assert end is not None
    secs[end:end] = [[b"pan1", bytes(group)], [b"pas1", pas[1]], [b"pic1", bytes(pic)], [b"pae1", pae[1]]]
    body = b"".join(s[1] for s in secs)
    head = bytearray(head)
    struct.pack_into("<I", head, 0xC, len(head) + len(body))
    struct.pack_into("<I", head, 0x10, len(secs))
    return bytes(head) + body

if __name__ == "__main__":
    main_tab()
    tmp = f"{ROOT}/work/lay/build_slct_win"
    darc.extract(SLCT_ARC, tmp)
    p = f"{tmp}/blyt/slct_win.bclyt"
    open(p, "wb").write(build_slct(open(f"{ROOT}/work/lay/slct_win/blyt/slct_win.bclyt", "rb").read()))
    img = Image.open(BTN_PNG).convert("RGBA")
    assert img.size == (512, 256), img.size
    img = img.crop(BTN_CROP)
    open(f"{tmp}/timg/{BTN_TEX}", "wb").write(bclim.encode_rgba8(img))
    os.makedirs(os.path.dirname(SLCT_OUT), exist_ok=True)
    darc.pack_add(tmp, SLCT_OUT, SLCT_ARC, [f"timg/{BTN_TEX}"])
    print("wrote", SLCT_OUT, os.path.getsize(SLCT_OUT))
