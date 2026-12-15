"""Build romfs/Layout/Vins/vsell.arc: the sell box's line on the top screen (blob/vui.c loads it, blob/sellbox.c fills it).

One layout, m_design_scrn.bclyt: P_tag (a cream label) and T_total. On its own and small on purpose: it is loaded in town, where VRAM bank A
has about 400 KB left, and vpot.arc's textures take nearly all of that (one 64 KB texture more froze the game).
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import bclim, darc
import build_vpot as bv
ROOT = bv.ROOT
OUT = f"{ROOT}/mod/romfs/Layout/Vins/vsell.arc"
WORK = f"{ROOT}/work/lay/build_vsell"
ART = f"{ROOT}/custom_button/vpot"

def tag():
    W, H = 128, 32
    img = bv.ss_rounded((W, H), (0, 0, W - 1, H - 1), 8, bv.CARD_EDGE)
    img.alpha_composite(bv.ss_rounded((W, H), (2, 2, W - 3, H - 3), 6, bv.CARD))
    return img

def main():
    darc.extract(bv.SRC_ARC, WORK)
    im = tag()
    os.makedirs(ART, exist_ok=True)
    im.save(f"{ART}/vsell_tag.png")
    open(f"{WORK}/timg/vsell_tag.bclim", "wb").write(bclim.encode_rgba8(im))
    change = open(f"{WORK}/blyt/m_design_change.bclyt", "rb").read()
    scrn = open(f"{WORK}/blyt/m_design_scrn.bclyt", "rb").read()
    v = bv.Layout(change, scrn, ["vsell_tag.bclim"], (400.0, 240.0))
    v.pic("P_tag", "vsell_tag.bclim", 0, 92, 300, 40)
    v.text("T_total", "Worth 0 Bells tomorrow", 0, 92, 280, 64, size=(16.0, 21.0))
    open(f"{WORK}/blyt/m_design_scrn.bclyt", "wb").write(v.bytes())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    darc.pack_add(WORK, OUT, bv.SRC_ARC, ["timg/vsell_tag.bclim"])
    print("wrote", OUT, os.path.getsize(OUT))

if __name__ == "__main__":
    main()
