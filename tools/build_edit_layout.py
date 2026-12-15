"""Build romfs/Layout/Edit/edit.arc: the pattern editor gains a transparent "colour", a checkered swatch above the small
preview, on the left of the bottom screen.

The palette layout edit_palt gets N_vtrans under N_palt_00 (it moves with the palette): P_vtrans, and over it P_vtrans_h,
the colours' green box (a copy of P_ok_00's material), shown while the swatch is the paint (blob/dpages.c). One new texture,
drawn here: the shape of the palette's colour blob (timg/my_edt_color_00.bclim) filled with a light checker, under the
blob's own highlight and shadow (timg/my_edt_color_01.bclim, P_color_hi). blob/dpages.c does the touch (the rectangle
follows POS below).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import darc, bclim
from build_layout import sections, name, rebuild_txl1, mat_entries, rebuild_mat1
from PIL import Image
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SRC_ARC = f"{ROOT}/work/lay/romfs/Layout/Edit/edit.arc"
OUT = f"{ROOT}/mod/romfs/Layout/Edit/edit.arc"
DESIGN = f"{ROOT}/work/lay/build_m_design/blyt/m_design_scrn.bclyt"    # for a plain picture material
TEX = "vins_trans.bclim"
POS = (-126.0, -5.0)                               # layout coordinates: x 34, y 125 on the bottom screen: between the
                                                   # small preview and the grid buttons (the top left is the regular
                                                   # editor's preview button)
PARENT = (123.0, -6.0)                             # N_palt_00
CHECK = ((255, 255, 255), (198, 198, 214))         # the swatch's two squares
CELL = 5                                           # pixels per square, of 32

def nm16(s): return s.encode().ljust(16, b"\0")

def art(blob, shade):
    """blob: the palette's colour blob, RGBA 32x32: its outline stays, the fill becomes a checker; shade goes over it"""
    a = blob.split()[3]
    out = Image.new("RGBA", blob.size, (0, 0, 0, 0))
    for y in range(blob.size[1]):
        for x in range(blob.size[0]):
            c = CHECK[((x // CELL) + (y // CELL)) & 1]
            out.putpixel((x, y), c + (a.getpixel((x, y)),))
    out.alpha_composite(shade)
    return out

def build_layout(bclyt, design):
    head, secs = sections(bclyt)
    ti = next(i for i, s in enumerate(secs) if s[0] == b"txl1")
    secs[ti][1], tex_index = rebuild_txl1(secs[ti][1], [TEX])
    mi = next(i for i, s in enumerate(secs) if s[0] == b"mat1")
    own = mat_entries(secs[mi][1])
    count = len(own)
    dh, dsecs = sections(design)
    dm = mat_entries(next(s[1] for s in dsecs if s[0] == b"mat1"))
    plain = bytearray(next(m for m in dm if m[:20].split(b"\0")[0] == b"P_Mii_logo"))
    assert struct.unpack_from("<I", plain, 0x30)[0] == 0x15 and len(plain) == 0x50      # 1 texture, plain
    swatch = bytearray(plain)
    swatch[0:20] = b"P_vtrans".ljust(20, b"\0")
    struct.pack_into("<H", swatch, 0x34, tex_index)
    box = bytearray(next(m for m in own if m[:20].split(b"\0")[0] == b"P_ok_00"))
    box[0:20] = b"P_vtrans_h".ljust(20, b"\0")
    secs[mi][1], _ = rebuild_mat1(secs[mi][1], [bytes(swatch), bytes(box)])
    idx = {name(s[1]): i for i, s in enumerate(secs) if s[0] in (b"pan1", b"pic1", b"bnd1")}
    group = bytearray(secs[idx["N_color_00"]][1])
    group[0xC:0x1C] = nm16("N_vtrans")
    struct.pack_into("<2f", group, 0x24, POS[0] - PARENT[0], POS[1] - PARENT[1])
    def pic(nm, mat, size, visible):
        p = bytearray(secs[idx["P_color_00"]][1])
        p[0xC:0x1C] = nm16(nm)
        p[8] = (p[8] & ~1) | visible
        p[0xA] = 255
        struct.pack_into("<2f", p, 0x24, 0.0, 0.0)
        struct.pack_into("<2f", p, 0x44, size, size)
        p[0x4C:0x5C] = b"\xff" * 16
        struct.pack_into("<H", p, 0x5C, mat)
        return [b"pic1", bytes(p)]
    pas = next(s for s in secs if s[0] == b"pas1")[1]; pae = next(s for s in secs if s[0] == b"pae1")[1]
    block = [[b"pan1", bytes(group)], [b"pas1", pas], pic("P_vtrans", count, 32.0, 1), pic("P_vtrans_h", count + 1, 32.0, 0), [b"pae1", pae]]
    end = idx["B_btn_01"] + 1                       # the pae1 of N_btn_01: the last child of N_palt_00
    assert secs[end][0] == b"pae1"
    secs[end + 1:end + 1] = block
    body = b"".join(s[1] for s in secs)
    head = bytearray(head)
    struct.pack_into("<I", head, 0xC, len(head) + len(body))
    struct.pack_into("<I", head, 0x10, len(secs))
    return bytes(head) + body

if __name__ == "__main__":
    tmp = f"{ROOT}/work/lay/build_edit"
    darc.extract(SRC_ARC, tmp)
    blob = bclim.decode(open(f"{tmp}/timg/my_edt_color_00.bclim", "rb").read()).convert("RGBA")
    assert blob.size == (32, 32), blob.size
    shade = bclim.decode(open(f"{tmp}/timg/my_edt_color_01.bclim", "rb").read()).convert("RGBA")
    sw = art(blob, shade)
    sw.save(f"{ROOT}/custom_button/vins_trans.png")
    p = f"{tmp}/blyt/edit_palt.bclyt"
    d = build_layout(open(p, "rb").read(), open(DESIGN, "rb").read()); open(p, "wb").write(d)
    open(f"{tmp}/timg/{TEX}", "wb").write(bclim.encode_rgba8(sw))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack_add(tmp, OUT, SRC_ARC, [f"timg/{TEX}"])
    print("wrote", OUT, os.path.getsize(OUT))
