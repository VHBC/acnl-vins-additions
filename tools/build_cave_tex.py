"""The waterfall cave's own wallpaper and floor (blob/cave.c points the cave's wall / floor items at these while the
player is inside): work/cave_textures/custom/cave_wall.png (64x128) and cave_floor.png (256x256), the user's art ->
mod/romfs/Item/Model/Vins/cave_wall.bcres and cave_floor.bcres, built from the stock wall_stratum / carpet_moss
files (same layout, ETC1A4), internal names renamed as tools/build_items.py does for custom furniture.

The texture's alpha is not transparency but a shine mask (stock: bright on fossils / stepping stones). A PNG with
alpha keeps it; without, a faint one is made from brightness (lighter rock = a little wet sheen), at most SHINE.
Also the cave's room: the 8x8 left-room shell idr_room_1W_8_e (model ID 0x11f) without its window ->
mod/romfs/Bg/Indoor/Models/idr_cave.bcres (cave.c points the shell name at it while inside): the west wall's ring of
triangles around the window hole gets its 4 hole corners moved to the wall's middle (with matching UVs: the ring then
covers the whole wall), the window quad and the "sunshine" beam are collapsed to a point. And the shell's walk
collision (Bg/Data/idr_jmp.bin entry 0x11f - 0x109, 0xa00 bytes; the game only has that file loaded while a save
loads) -> blob/cave_col.h.
usage: python tools/build_cave_tex.py"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cgfx, etc1
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f"{ROOT}/work/cave_textures/custom"
OUT = f"{ROOT}/mod/romfs/Item/Model/Vins"
SHINE = 0.35
PARTS = [("cave_wall", "wall_stratum"), ("cave_floor", "carpet_moss")]
NUL = bytes(1)

def rename_cgfx(d, old, new):
    """build_items.rename_cgfx for a texture-only file (wallpaper / floor files hold no model): the one shared name
    string, and the reference bit of every one-entry dictionary that holds it."""
    d = bytearray(d)
    assert len(new) <= len(old) and d.count(old.encode() + NUL) == 1
    o = d.index(old.encode() + NUL)
    d[o:o + len(old) + 1] = new.encode().ljust(len(old) + 1, NUL)
    # (the bit of the name's LAST character: all 2262 one-entry dictionaries of the game's own files have it so.
    # 2026-11-28: the first character's was used; the two differ for a name that ends in a digit or '-', and the
    # game then did not find the texture by name: the piece drew black)
    ref = 8 * (len(new.encode()) - 1) + new.encode()[-1].bit_length() - 1
    data = struct.unpack_from("<H", d, 6)[0]
    for k in range(16):
        if struct.unpack_from("<I", d, data + 8 + 8 * k)[0] != 1: continue      # (count, dict) pairs in DATA
        p = cgfx.rel(d, data + 12 + 8 * k)
        if struct.unpack_from("<I", d, p + 8)[0] == 1 and cgfx.cstr(d, cgfx.rel(d, p + 0x24)) == new:
            struct.pack_into("<I", d, p + 0x1c, ref)
    return bytes(d)

def main():
    os.makedirs(OUT, exist_ok=True)
    for name, stock in PARTS:
        d = open(f"{ROOT}/work/romfs/Item/Model/{stock}.bcres", "rb").read()
        d = bytearray(rename_cgfx(d, stock, name))
        (tname, o, w, h, mips, fmt, dat, size), = cgfx.textures(bytes(d))
        assert fmt == 13 and mips == 1 and tname == name, (stock, fmt, mips, tname)
        im = Image.open(f"{SRC}/{name}.png")
        has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
        im = im.convert("RGBA")
        if im.size != (w, h):
            print(f"{name}: {im.size} -> {w}x{h}"); im = im.resize((w, h), Image.LANCZOS)
        px = list(im.getdata())
        if not has_alpha:
            px = [(r, g, b, int(min(255, (0.299 * r + 0.587 * g + 0.114 * b) * SHINE))) for r, g, b, _ in px]
        rows = [px[y * w:(y + 1) * w] for y in range(h)]
        enc = etc1.encode(rows, w, h, True, 2)
        assert len(enc) == size, (len(enc), size)
        d[dat:dat + size] = enc
        open(f"{OUT}/{name}.bcres", "wb").write(d)
        print(f"{name}: {w}x{h} ETC1A4 from {stock}, alpha {'from the PNG' if has_alpha else 'from brightness'}")

SHELL, SHELL_ID = "idr_room_1W_8_e", 0x11f
LANDING = "cavelnd0"                                   # same length as "landing0", the doorway floor's texture

def landing_rows():
    """The doorway floor (64x128, top row first like the stock landing0 in RoomTextures/room.bcres): the stairs mesh
    uses v 0..0.5 = the bottom half, room side at the middle row, the far end at the bottom row. A 1:1 piece of the
    cave floor (the room's floor is 1 texel per unit, the landing 64x64 units), darkening to black at the far end."""
    fl = Image.open(f"{SRC}/cave_floor.png").convert("RGB").resize((256, 256), Image.LANCZOS)
    piece = fl.crop((96, 96, 160, 160))
    out = []
    for y in range(128):
        k = (y - 64) / 63.0 if y >= 64 else 0.0               # 0 at the room side .. 1 at the far end
        f = max(0.0, 1.0 - k) ** 1.6
        row = []
        for x in range(64):
            r, g, b = piece.getpixel((x, y % 64))
            r, g, b = int(r * f), int(g * f), int(b * f)
            row.append((r, g, b, int(min(255, (0.299 * r + 0.587 * g + 0.114 * b) * SHINE))))
        out.append(row)
    return out

def sections_of(d):
    hs = struct.unpack_from("<H", d, 6)[0]; o = hs; out = {}
    for _ in range(struct.unpack_from("<I", d, 0x10)[0]):
        out[bytes(d[o:o + 4])] = o; o += struct.unpack_from("<I", d, o + 4)[0]
    return out

def embed_landing(s):
    """Give the shell its own texture LANDING and point the doorway floor at it (other rooms keep landing0 from the
    shared room.bcres). The texture's dictionary + object + strings come from a one-texture file of the same size
    and format (the stock wall_stratum, 64x128 ETC1A4): that part of its DATA is copied whole to the end of the
    shell (all its pointers are self-relative and stay inside it), the pixels after it (0x80 aligned), then the
    shell's empty texture slot, the copied image's pixel pointer, the sizes and the reference name are set."""
    s = bytearray(s)
    w = bytearray(rename_cgfx(open(f"{ROOT}/work/romfs/Item/Model/wall_stratum.bcres", "rb").read(), "wall_stratum", LANDING))
    ws = sections_of(w); wdata, wimag = ws[b"DATA"], ws[b"IMAG"]
    head = wdata + 8 + 16 * 8                                   # the DATA header: 16 (count, dict) slots
    assert struct.unpack_from("<I", w, wdata + 8 + 8)[0] == 1
    wdict = cgfx.rel(w, wdata + 12 + 8)
    assert wdict == head, (hex(wdict), hex(head))
    (tname, o_tx, tw, th, mips, fmt, dat, size), = cgfx.textures(bytes(w))
    assert (tname, tw, th, fmt) == (LANDING, 64, 128, 13)
    img_ptr = cgfx.rel(w, o_tx + 0x38) + 12                        # the image's pixel pointer field
    assert head <= img_ptr < wimag and cgfx.rel(w, img_ptr) == dat
    chunk = w[head:wimag]
    ss = sections_of(s); sdata, simag = ss[b"DATA"], ss[b"IMAG"]
    assert simag + struct.unpack_from("<I", s, simag + 4)[0] == len(s), "IMAG must be last"
    assert struct.unpack_from("<I", s, sdata + 8 + 8)[0] == 0, "the shell already has textures"
    assert s.count(b"landing0" + NUL) == 1
    while len(s) % 4: s.append(0)
    base = len(s); s += chunk
    while len(s) % 0x80: s.append(0)
    pix = len(s)
    s += etc1.encode(landing_rows(), 64, 128, True, 2)
    assert len(s) - pix == size
    f = base + (img_ptr - head); struct.pack_into("<i", s, f, pix - f)
    f = sdata + 12 + 8; struct.pack_into("<Ii", s, f - 4, 1, base - f)
    struct.pack_into("<I", s, 0xc, len(s))
    struct.pack_into("<I", s, simag + 4, len(s) - simag)
    o = s.index(b"landing0" + NUL); s[o:o + 8] = LANDING.encode()
    # the game resolves a shell's texture references only against the shared room.bcres (live 2026-11-06: ours stayed
    # unresolved, the floor drew black, while the loader had set our own texture up in VRAM). A resolved reference
    # holds a self-relative pointer to the texture object's type word at +0x1c: fill ours in the file.
    refs = [r for r in range(0, len(s) - 0x20, 4) if s[r:r + 8] == bytes.fromhex("0400002054584f42")
            and cgfx.rel(s, r + 0x18) == o]
    assert len(refs) == 1, refs
    txob = base + (o_tx - head)
    assert s[txob:txob + 8] == bytes.fromhex("1100002054584f42"), s[txob:txob + 8].hex()
    struct.pack_into("<i", s, refs[0] + 0x1c, txob - (refs[0] + 0x1c))
    (n2, o2, w2, h2, m2, f2, dat2, size2), = cgfx.textures(bytes(s))   # read back through the shell's own slot
    assert (n2, w2, h2, f2, dat2, size2) == (LANDING, 64, 128, 13, pix, size), (n2, hex(dat2), hex(pix))
    print(f"idr_cave: own doorway floor texture {LANDING} at {pix:#x}")
    return s

def shell():
    import cgfx_model as cm
    d = bytearray(open(f"{ROOT}/work/romfs/Bg/Indoor/Models/{SHELL}.bcres", "rb").read())
    rd = cm.R(bytes(d))
    models = dict(rd.sections()[0])
    def mesh_vb(model, k):
        cmdl = models[model]
        mats = [n for n, _ in rd.dict(rd.rel(cmdl + 0xc0))]
        me = rd.rel(rd.rel(cmdl + 0xb8) + 4 * k)
        sh = rd.rel(rd.rel(cmdl + 0xc8) + 4 * rd.u32(me + 0x18))
        vb = rd.rel(rd.rel(sh + 0x3c))
        stride = rd.u32(vb + 0x24)
        return mats[rd.u32(me + 0x1c)], rd.rel(vb + 0x18), stride, rd.u32(vb + 0x14) // stride
    # west wall: the 4 vertices at the hole (z within +-28, y 14 / 56) -> the middle of the wall, UVs by its mapping
    mat, raw, stride, n = mesh_vb("wall_w", 0)
    assert mat == "m_wall" and stride == 36 and n == 8, (mat, stride, n)
    moved = 0
    for i in range(n):
        x, y, z = struct.unpack_from("<3f", d, raw + i * stride)
        if abs(z) < 100:
            struct.pack_into("<9f", d, raw + i * stride, x, 56.0, 0.0, 2.0, 0.5, 1.0, 0.5, 0.5, 0.5)
            moved += 1
    assert moved == 4, moved
    # the window quad and the light beam: every vertex to one point (nothing left to draw)
    for model, k, want in (("wall_w", 3, "m_window"), ("sunshine", 0, "m_sunshine")):
        mat, raw, stride, n = mesh_vb(model, k)
        assert mat == want, (model, mat)
        for i in range(n): struct.pack_into("<3f", d, raw + i * stride, 0.0, -200.0, 0.0)
    d = embed_landing(d)
    os.makedirs(f"{ROOT}/mod/romfs/Bg/Indoor/Models", exist_ok=True)
    open(f"{ROOT}/mod/romfs/Bg/Indoor/Models/idr_cave.bcres", "wb").write(d)
    print(f"idr_cave: {SHELL} without its window")
    j = open(f"{ROOT}/work/romfs/Bg/Data/idr_jmp.bin", "rb").read()
    col = j[(SHELL_ID - 0x109) * 0xa00:(SHELL_ID - 0x109 + 1) * 0xa00]
    NL = chr(10)
    with open(f"{ROOT}/blob/cave_col.h", "w", newline=NL) as h:
        h.write(f"/* generated by tools/build_cave_tex.py: walk collision of {SHELL} (Bg/Data/idr_jmp.bin) */" + NL)
        h.write(f"#define CAVE_SHELL_ID 0x{SHELL_ID:x}" + NL + "static const unsigned char cave_col[0xa00] = {" + NL)
        for r in range(0, 0xa00, 32): h.write("    " + ", ".join(str(b) for b in col[r:r + 32]) + "," + NL)
        h.write("};" + NL)
    print("blob/cave_col.h: collision", hex(len(col)))

if __name__ == "__main__":
    main()
    shell()
