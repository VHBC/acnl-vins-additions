"""The pocket icon archives with the mod's own icons: mod/romfs/Layout/ItemWin/item_icon.arc (the pocket screen's
own: its layout and 408 icons) and item_icon_tex.arc (394 icons: the other screens').

The game draws an item's icon from those archives by name ("icn_NNN.bclim"; the name comes from
FUN_00536130, which the native port_items.cpp does itself so a custom piece with json "icon" gets its own).

A texture ADDED to the archive (darc.pack_add, "icn_vroll") was not found by the game: the roller showed the leaf
(the fallback) while every stock icon worked (the user, 2026-11-16). So the mod's icons take the place of stock icons
that nothing uses instead, same name (since 2026-11-16 uncompressed RGBA8, 4 KB where the stock is 1 KB ETC1A4): of the 394 icons only icn_350 is named by no entry of the game's
name table (0x878990) and nowhere else in the code.

  icn_350    the pattern roller (tools/make_roller_icon.py -> work/roller/icn_vroll.bclim)
  vins_bush  the leafy bush, an added texture (tools/make_bush_icon.py). The game finds an icon by its file name, so
             an added one works when it is in both archives; the roller's first try was in one only.

(The first try changed item_icon_tex.arc only and the pocket showed the stock icn_350, a silver axe: the pockets read
item_icon.arc. Both are done.)

The stock archives are read from work/lay/romfs (tools/extract.py <rom> work/lay Layout/ItemWin/item_icon.arc
Layout/ItemWin/item_icon_tex.arc).
"""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(__file__))
import darc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCS = ["item_icon.arc", "item_icon_tex.arc"]
REPLACE = [("icn_350.bclim", f"{ROOT}/work/roller/icn_vroll.bclim")]
# added to both archives (no stock icon is left that nothing uses); a name that sorts after all others
ADD = [("vins_bush.bclim", f"{ROOT}/work/bush/icn_vbush.bclim")]     # tools/make_bush_icon.py


def build(arc):
    SRC_ARC = f"{ROOT}/work/lay/romfs/Layout/ItemWin/{arc}"
    OUT = f"{ROOT}/mod/romfs/Layout/ItemWin/{arc}"
    if not os.path.exists(SRC_ARC):
        sys.exit("needs the stock archive at " + SRC_ARC)
    tmp = f"{ROOT}/work/lay/build_" + arc.replace(".", "_")
    shutil.rmtree(tmp, ignore_errors=True)
    darc.extract(SRC_ARC, tmp)
    for name, src in REPLACE:
        dst = f"{tmp}/timg/{name}"
        shutil.copyfile(src, dst)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for name, src in ADD:
        shutil.copyfile(src, f"{tmp}/timg/{name}")
    darc.pack_add(tmp, OUT, SRC_ARC, [f"timg/{name}" for name, _ in ADD])
    print(f"wrote {OUT} ({os.path.getsize(OUT)} bytes; stock {os.path.getsize(SRC_ARC)})")


def main():
    for arc in ARCS:
        build(arc)


if __name__ == "__main__":
    main()
