# Player face textures (read 2026-11-17, for the "HD Textures" mod)

Asked by the user 2026-11-17: a new mod "HD Textures", the player's face textures re-made at 4x by Fable. Project:
C:/Projects/acnl-hd-textures (tools/faces.py holds the formula below in code). Static reading of the files; the
formula was checked by rendering it (the faces come out right: skin, eye colour, lids, nose, the bee-sting lump).

## Files

- `Player/face_tex/<boy|girl><00-11><a|b>.bcres`: 48 files, 12 faces per gender. "a" = the normal face, "b" = the same
  face in its other version (the bee-stung face: one eye swollen shut under a big lump, the other half shut).
  boy files 38656 bytes, girl files 38528.
- Each holds 28 textures (CGFX TXOB, one mip level):
  - `e.0`-`e.7`: 64x32 ETC1A4, eyes + nose, one per expression;
  - `eC.0`-`eC.7`: 64x32 ETC1A4 (5 of all 384 are LA4), the eyes' colour masks;
  - `m.0`-`m.5`: 16x16 ETC1A4, the mouth, one per expression;
  - `mC.0`-`mC.5`: 16x16 ETC1 (24 of 288 ETC1A4), the mouth's colour masks.
- 1344 textures, 639 different byte for byte (319 e, 296 eC, 12 m, 12 mC: the mouths are the same in every file).
  "a" and "b" share 288 of their 672 slots.

## How they are drawn (the head model's materials)

`Player/head_mdl/bald.bcres` has three materials (meshes "e", "h", "m"). Their PICA texture combiners (stages read
from the MTOB command words 0x804F00C0.. ; the constants are set at run time, e.g. skin by FUN_001ce934):

- eyes (tex0 = e, tex1 = eC): stage 0 `K0 x tex1.rgb + tex0.rgb`, stage 1 `tex1.a x K1 + prev`, then lighting
  `(frag_primary + vertex colour) x prev`, specular `frag_secondary x tex0.a`, added.
  So: **colour = e.rgb + skin x eC.rgb + eye colour x eC.a** (clamped); **e.a = shine mask** (as on villagers and
  clothes, not transparency).
  - e.rgb = the drawn art on black (black adds nothing); eC.rgb = where skin shows (grey, white = skin); eC.a = the
    iris (where the eye colour shows).
- mouth (tex0 = m, tex1 = mC): the same without the tex1.a stage: **colour = m.rgb + skin x mC.rgb**, m.a = shine.
- head (h 64x64 ETC1, hC 64x64 LA4): `tex1.rgb x K` then `tex1.a x K' + prev`; specular `frag_secondary x tex0.rgb`
  (h is a shine texture there, hC the colour masks). **K = the hair colour, K' = the skin** (2026-11-18, for the
  clothes add-on's mannequin head: rendered both ways, only this one puts the hair on top and skin on the ears and
  the bald head; seen, not read from the constant indices). The hair heads' hC is ETC1A4, bald's LA4.
- Because art and skin are added, the art is effectively premultiplied: at an edge the art fades to black while the
  skin mask fades to white over the same pixels.

UVs (bald.bcres): mesh e u -0.068..1.068, v 0..1.087; mesh m u -0.35..2.35, v -0.68..1.0: the 16x16 mouth texture is
a quarter of the mouth, mirrored across its edges.
Skin and eye colours: see [[acnl-skin-color]] (tables at 0xad55ea / 0xad55d8).

## Texture replacement (how the mod gets bigger textures in without changing the game's files)

The emulator's custom texture feature (video_core/custom_textures) matches a game texture by
**CityHash64 of its bytes as stored** ("use_new_hash"; level 0 only) and draws a PNG of any size instead.
Checked 2026-11-17 against the emulator's own dump at the title screen: 45 dumped textures matched the hash of
their data in the romfs extract, and every dumped PNG equals this project's decoder output as is (no flip) with
"flip_png_files": true. Dump name format: `tex1_<w>x<h>_<HASH>_<format>_mip<n>.png`, format = the PICA number
(ETC1 12, ETC1A4 13, RGBA4 4, LA4 9).
What worked for the 4x faces (2026-11-17, after Fable, two hand-built vector attempts and Topaz Gigapixel were
rejected): Real-ESRGAN's anime video model (realesr-animevideov3, x4 with TTA) run on each channel as its own opaque
image with an 8-pixel border (mirrored for the mouths), border cropped after; flat colours stay flat, noses clean.
Pipeline: C:/Projects/acnl-hd-textures (tools/gigapixel.py prep/import, upscale_variants.py, build_pack.py).
Confirmed in game by the user 2026-11-17: the game uploads the face textures exactly as stored in the face files, so
their hashes match (the log showed 24 replacements in use within one run).
The recomp's mod manager now treats `<mod>/textures/` as such a pack (core.cpp + custom_tex_manager.cpp, see
D:/acnl-recomp/NATIVE_MODS.md).
