# Pattern (My Design) inventory expansion — notes (2026-10-29)

- Pocket design screen (10 slots) = menu id 1 -> profile 0x222 **BsMenuMyDesign** (ctor 0x25b06c, vtables
  0x8eed5c / 0x8eedc8 / 0x8eeecc, typeinfo 0x8cabc0). Live: menu process *0x98c500 = obj+0x14 (MenuBase::List
  vtable 0x90afc0); obj 0x34d54140 seen. Ctor calls FUN_00301d0c(obj+0x140, DAT_0025b1ac, 0x290, 10) (10 entries
  of 0x290?).
- **BsMenuMyDesignKeep** = menu id 0x5d -> profile 0x224 (ctor 0x2dc7b8, vtable 0x8f32a4, typeinfo 0x8cb7a4).
  Probably Able Sisters' design "keep" screen; data source likely "MenuChangeStockMyDesign" (cf. BsMenuChest's
  Cabinet sources, debug_items_money.md).
- BsMenuMyDesignSelect = menu ids 0x4e..0x5c -> profile 0x223 (ctor 0x31acb8); DreamPresent = 0x5e -> 0x25f.
- Both MyDesign and Keep use layout Layout/mydsnWin/m_design.arc (pane N_dsgn_crsl, anims m_design_scrn_*).
  Textures MyDesign/tex/myD_%02d.bin, palettes MyDesign/plt/*.bin, heap "MyDesignWorkHeap".

## Able Sisters keep screen, live (room 0x3f, menu 0x5d)
- BsMenuMyDesignKeep object = *0x98c500 - 0x14. Left pane: 10 MyDesignDragIconNode (pocket designs, group
  0x34d5470c). Right pane: PartsDragIconNode icons, data source **ChangeStockMyDesign** at obj+0x20ac (vtable
  0x8f3ef4, base ChangeListBase 0x8cac84; second vtable 0x8f3f20).
- ChangeStockMyDesign refresh FUN_002f7f50 (vtable slot 8): 4 designs per page (page at +0x2434, list at +0x185c,
  per-list counts at +0x1860[]); occupancy FUN_0076ef60(S, list, page, i) = bit (i (+4 if odd)) of
  S[0x25f84 + (list*6+page)/2] == 0 -> empty; design data FUN_0076ef28(S, list, page, i) = S + 4 +
  ((list*6+page)*4 + i) * 0x870. S = FUN_001df40c() = *(*0x1df428) when *(*0x1df424) != 0 (live 0x30ae8de0).
  Icons via FUN_0070bd74 / FUN_0070bd30 -> FUN_0032069c.
- So the shop's storage is pages of 4 x 0x870-byte designs, 6 pages per list: redirecting slot 8 (and the move /
  set paths, still to find) to our own store is the BsMenuChest-giver approach again.

## Button plan (2026-10-29)
- m_design.arc (romfs Layout/mydsnWin, 48552 bytes) blyt: m_design_scrn (pocket screen), m_design_change
  (Keep's change pane), m_design_icon. m_design_scrn panes: N_dsgn (P_dsgn_00..09 pictures, B_dsgn_00..09
  boundings), N_dsgn_crsl (cursor), **N_Mii** at (123,-77): P_btn_sh_00 shadow 54x54 a=60, P_btn_00 54x54 (mat 3),
  P_btn_01 44x44 (mat 17), P_Mii_texture, P_Mii_logo, bounding B_chara_00 50x50; group G_Mii.
- BsMenuMyDesign layout setup FUN_0025a458: FUN_0056878c(layout obj+0x310, "B_chara_00") +
  FUN_004b4fc0(layout, "G_Mii", 1) -> FUN_002b6a00(obj+0x2140, {bounding, group}) (a button control) ->
  FUN_002f7508(obj+0x205c controller, obj+0x2140, 1). FUN_0025ab64 sets up the Mii pictures (N_Mii).
- The Keep screen also loads Layout/Change/change.arc (CommonButtonSingle, text button). Shared button layouts:
  Layout/common/cmn_btn.arc, btn_pos.arc.
- Plan: twin of N_Mii (bottom-left) in an edited m_design.arc + a second button control registered the same way;
  press -> open menu 0x5d in a "Vins storage" mode whose ChangeStockMyDesign reads our own pages.
- Button look (from the layout): shadow P_btn_sh_00 (disc mask im_cmn_crl64_00, black colour 000080, alpha 60,
  offset (1,-3)), P_btn_00 54x54 vertex colours 29b7bf (top) -> 3bcbb0 (bottom), P_btn_01 44x44 c1ffe5 -> 9bf2ce,
  icon 64x64 (my_mde_mii: white -> c8e9e9 fill, outline 476870). Our icon: tools/make_book_icon.py ->
  custom_button/vins_book.png; preview custom_button/book_button_preview.png.
- Button press path: controller obj+0x205c; FUN_007237d0 (ctrl+0xd4 & 2) "decided", FUN_0072355c returns the
  decided control's index (+0xc8, set by FUN_002b6a00 param[5]; a control is decided when its +0xd7 == 1), then
  FUN_00258734(this, index) handles it (index = design slot). Hook that call with our own index.
- Touch/select anims (m_design_scrn_touch/_select/_touch_ok/_select_ok.bclan) target G_Mii's panes by name
  (P_btn_00, P_btn_01, P_Mii_logo, P_Mii_texture; CLPA pane + CLMC material + CLVC vertex colour): our panes need
  their own names, materials and copied anim entries.

## Built (2026-10-29): blob/design.c, tools/build_design_layout.py, tools/make_book_icon.py
- Button: N_vbook hidden in the layout (the Keep screen loads m_design_scrn too), shown by c_dsn_setup (bl at
  0x25a774 replaces FUN_0025ab64; pane +0xb7 bit 0). The screen locks its button controller (+0x2130 bit 8,
  FUN_0025a904 each frame) unless the icon grid hands over focus - never with N_Mii hidden - so c_dsn_tick
  (bl FUN_002f71e4 at 0x25aa2c) drives our control itself: vt+0x14 hit, vt+0x1c highlight/sound, vt+0x24 ok
  anims, vt+0x30 steps them (nobody else does), vt+0x2c playing. Control needs +0xcc/+0xd0 sounds, +0xda/db/dc.
- State table 0x851d24 = {fn, adj} pairs: +0x28 is the Mii button handler FUN_00256e08 (hangs), not a close.
  Close = MENU_FLAGS (0x94fd58) |= 0x20; then design_tick requests menu 0x5d; when it closes, menu 1 (arg 1)
  again + FUN_00694918(*0x94f708, 10) (BsMenuBg kind 10 = the tab's own background; Keep sets 1, then 0/0xd).
- Data: FUN_001df40c (read) and FUN_001df368 (write: + lock byte 0x98207d) both return *0x982068 (0 in town);
  guarded caves -> c_able_data / c_able_data_w = our vstore while ours is open. Store FUN_006cce5c, 72 slots
  (A/B/C x 6 pages x 4). Tabs refused while busy (c_tab_pressed -> design_busy). Saved: data:/vins_designs.dat
  = vstore[0 .. 0x25f90] (magic "VDSN" in word 0), written in items.c write_ours, read in c_save_load.

## Placed designs on the ground (2026-10-31, static + the user's save)
- A placed design is map item 0x9d (FUN_00768c28). u32 tile = {u16 id, u16 flags}: flags & 0xf slot (FUN_0076bac4,
  must be <= 9 for type 0), bits 4-7 owner (FUN_0076b1e0, only caller 0x590100; < 8 for type 0), bits 8-11 type
  (0 player, 1 / 2 / 3 / 4 / 5 / 6 other sources, FUN_006aaae8 flags -> design record), bits 12-13 unused so far,
  bit 14+ rotation (0x4000 seen). Seen in save: 0x9d flags 0..8, 86 tiles of slot 4. (0xb2 etc. are NOT designs.)
- Built by FUN_005982d8(slot, owner): FUN_00304f30(item, 0, owner, slot), FUN_0059f194(0xd, ...).
- Draw: FUN_0058faa0 sets obj+0x11e = slot + owner*10, clamped to 0 when > 0x27 (cmp at 0x590110), and draw
  callback +0x78 = 0x5901dc: writes GPU texture register 0x208 = table[+0x11e] >> 3, table = *(*0x94ee4c + 0xc) +
  0x2b28 (u32[40], GPU addresses). NOT 0x94ee94 (that table is tree textures, FUN_0059ceb4 treeA / treeA2).
- Table filled by FUN_005a2750 (0x59d888): r5 = mgr + 0x45c, 40 objects of 0x114 bytes at r5+8.. (dtor FUN_00537028),
  each a small bcres loaded into the 0x19800 heap (mgr+0x45c, FUN_0059c7e0), +0x10 resource, FUN_001435b4 = texture
  GPU address. One texture 32x32, 16 bpp, 0x800 bytes; refreshed by FUN_006ab0b0(design) through the list at
  0xa21d48 (node[2] = design, node[-0x40] = resource); pixels from FUN_0070bd74 (palette byte +0x58, nibbles +0x6c,
  colour table DAT_0070bee4).
- Plan A: tiles keep their own copy: at placement snapshot the design into a mod bank (index via owner 4-7 + bits
  12-13 + slot: up to 160), own 0x800 textures in GPU-visible memory, cave in the callback for index >= 40, cmp at
  0x590110 widened, bank saved in a .dat. Unproven until tested in game: bits 12-13 surviving every map path.
  Without the mod such tiles clamp to index 0.

## Option B chosen by the user (2026-10-31): 13 pages of 10 (blob/dpages.c; save backup work/save_backup_2026-10-31_before_pages)
- Page = copy swapped into the player's records + order (player+0x2c, 0x546a bytes); page 0 kept in dhome while
  away; saves always hold page 0 (dpage_stage around c_save_stage); pages 1-12 in data:/vins_pages.dat.
- Tile on page p: type 0, owner p+3 (nibble 4..15), index 40+; c_tile_owner (0x590100), limit 0x590110 -> 0xa0,
  c_tile_tex (0x5901ec), c_place_design (0x598340), c_dsn_refresh (FUN_006ab0b0), c_dsn_tiles (FUN_006aaf98).
  Own textures 0x41000 bytes from graphicHeap (area 0x10000), low nibble 0xf assumed opaque: check on a real tile.
- BLOB_SIZE now 0x180000 (build_mod, build_blob, blob.ld, kiss.c from_module 0xc79000): CRO base 0xc79000.
- Known limits: worn designs follow the page in the slot; Mii button state untouched; dtex_mem kept across a return
  to title (graphicHeap assumed not reset: test).
- Ownership: "is it mine" FUN_0070bd48 = FUN_002fe940(player+0x55a6, design+0x2a) over 0x2c bytes: ID, name, +0x3e gender
  byte, town ID + name, +0x54 byte (Pattern Vault's handoff has the same field map). Records imported with the tool have
  +0x3e/+0x54 = 0 and fail it (slots 1 and 6 here). Patched to always yes (0x70bd48). Blank pages use the game's own
  FUN_001b3684 (type 9, default palette, pixels 0xCC, default name, ownership).
- Pattern index 0xF: Pattern Vault's TRANSPARENCY_HANDOVER.md asks for it as a possible future transparency; not done.

## Pattern pages confirmed by the user (2026-10-31): counter, edit, place, indoors and back, save / quit / reload.

## Pro patterns from the inventory (scoping only, nothing built)
- One editor, BsMenuEdit (vtable 0x8eae94, setup state FUN_00198868). Its request word (+4 in its work block): bits 0-3
  design slot, bits 4-7 type (0xc = keep the design's type, else +0x69 is set to it and FUN_001b3ab0 converts), bits 8-11
  unknown, bit 12 = the 64 x 64 path (type 8; forces 8 and FUN_001b312c unless already 8). Type < 6: pro flag, 32 x 64
  canvas; 6, 7, 9: 32 x 32.
- The pocket screen's option list is in FUN_00258734 (0x258954: type >= 9 and 6..8 / < 6 take different branches); which
  option leads to the editor and how the Able Sisters screen fills the request word are still to be traced.
- Editor: menu 0x7b via FUN_006d1e74(slot, mode) -> FUN_00194bc0 writes request word 0x94f860 = slot | mode << 4. Pocket
  screen: mode 9 (forces plain), so stock diverts type < 9 at FUN_00256ce0 (0x256da0). Patched: no diversion, c_edit_open
  (0x1a0cd4) uses mode 0xc (keep type) for type < 9 and sets bit 12 for type 8. Save backup work/save_backup_2026-10-31_before_pro.
- Pro editor crash (pc 0, lr 0x2f50d4): BsMyDesignEditModel (profile 0x9f, a scene object: runtime list 0xac1a4c, static
  init 0x78ae84) loads garment models only when room == 0x3f (+0x19e5, FUN_002f47d8); else the town signboard. Model index
  +0x19d6 = design type (FUN_002f5110). c_edit_model (0x195510) falls back to 0xb outside the shop: no 3D garment preview
  there. Restoring it would mean loading the else branch as well as the signboard, in FUN_002f4198 and FUN_002f34f8.
- Part picker: FUN_002f4ab0 / FUN_002f48c4 use a per-model animator (+0x1094 + index*0x20) the plain preview lacks: skipped outside the shop (c_edit_turn, c_edit_back at 0x23f080, 0x23f35c).
- Correction: the shop branch of FUN_002f4198 / FUN_002f34f8 is a superset (garments, hats AND signboard, plus Lut and mask), so
  +0x19e5 is now always 1 (0x2f47f0): the right garment everywhere; the stand-in code stays as a fallback. Loaded per scene from
  the heap *0x952c3c; setup heap 0xf000.
- Change shape: literal 0x259ae4 -> dopt_table (blob/dpages.c). Edit (id 5) opens Edit (8, stock 0x256ce0) / Change shape (9);
  shapes set +0x69 only, art untouched (FUN_001b3ab0 not called: it wipes pixels outside a standee). Text SYS_2D_UI 586-596.
- Confirmed by the user 2026-10-31: pro editing from the inventory, correct garment models, Change shape.

## Transparent pixels (2026-11-01, built, untested): value 0xF in a design (blob/dpages.c, tools/build_edit_layout.py)
- Editor canvas (FUN_0070ba0c load, FUN_001b3340 save) is u16 RGB | index; index 0xF = masked (fill and stamps skip it, saved as
  0xC). Paint = u16 at editor +0x9e6 (read at 0x194c94, 0x197ff0, 0x19808c, 0x198398). So transparency is a reserved canvas value
  (canvas_clear: an RGB in no colour, index 14), c_canvas_load / c_canvas_get convert it, clamps at 0x1b3400 / 0x1b3498 / 0x1b353c
  moved into c_canvas_get. Known gap: FUN_0023f704's palette change rewrites by index, so editing palette colour 15 paints them.
- Swatch: edit_palt N_vtrans, touch rectangle in edit_tick, highlight pal_hi. Colour table 0x95c010; design +0x67 is free.
- Ground: all the local player's tiles use our textures now. Transparent pixels alpha 0, others >= 1. c_tile_flags fakes bit 0x800
  (reads 0x59045c, 0x59047c), c_tile_fade replaces FUN_0058fcb0: TEV5 alpha = texture 0, alpha test GREATER 0, nearest.
  Other surfaces (clothes, signs) keep the stock 0xF -> palette 0.
- Paint: FUN_001950dc rewrites +0x9e6 every frame from the palette; edit_paint (cave at 0x1953dc) overrides it. Swatch moved to y 125 (the regular editor's preview button covers the top left).
- Soft edges: c_tile_fade alpha x4 + blending; tex_make coverage in alpha 0..3 (centre 4, orthogonal 2, diagonal 1 of 16), solid pixels surface >= 4, transparent pixels take a neighbour's colour. User confirmed hard-edge transparency worked first.
- Editor checker: all canvas access is FUN_001c4bf4 (write) / FUN_0070d904 (read), both 16-bit, hooked at entry (JT106/107, guarded). Reserved values 0xeefe / 0xbbce (RGB not in 0x95c010; white is, so it can't be used), 2 pixel squares. Reads return one value so flood fill (FUN_00197fa4 compares exact u16s) and the paint-equals-pixel check (FUN_001983d0) work. Other FUN_00757aa0 callers are 8 / 24 bit, not the canvas.
- Green box: P_ok_NN (my_edt_color_cursor), shown only by a CLVI track in edit_palt_select, no pane alpha track, so hiding it = pane alpha +0xb4 = 0 (constructor 0x4b78e4: +0xb4 alpha, +0xb5 global alpha, +0xb6 base position, +0xb7 flags). P_vtrans_h now uses a copy of P_ok_00's material. Palette selection is editor +0x5c3c; edit_paint clears when it changes (buttons).
- Transparent patterns with soft edges confirmed by the user 2026-11-01 (stepping stones on grass). Open: palette colour 15 edit paints transparent pixels; other players' tiles; surfaces other than the ground.
- Palette set screen (for the transparent slot request, 2026-11-01): widget class around 0x60ed18 (layout edit_palt at widget +0x2c, so widget = c_pal_build's layout - 0x2c). State FUN_0060ff0c = setting colours: buttons 0..14 pick the slot (+0x1f20), button set at +0x1c58 confirms (id 0x14) or cancels (restores 15 saved bytes at +0x1f34), FUN_0060f884 commits a touch on the sheet; FUN_001b3174(design, slot, colour) writes palette byte +0x58 + slot; FUN_0070b7dc reads it. FUN_00610284 = preset palettes page. FUN_0023f704 is a canvas copy, not the palette change (the note above is loose). N_pick (colour sheet, 4x4 + grey bar) starts at x 168 and slides in; N_vtrans moves off with the palette, so the set screen needs its own button.
- Palette colour to transparent (built 2026-11-01): widget = editor + 0x3d1c (EDIT_SEL is its +0x1f20), state at +0xc (0x60ff0c = setting colours), +0x1f4c mode (0 = not there), +0x1f4b changed: FUN_00195974 sees it and FUN_00195dd4 reloads the canvas from the design. Work design 0x98b2b8. The swatch stays visible on this screen (the earlier "slides off" note is wrong). Back: restore loops 0x610180 (setting) and 0x6104e8 (presets); 0x610480 is the preset page 0 restore, not Back. The 0xF pixels keep a slot's colour unused rather than making the slot itself transparent.
- Edge styles (built 2026-11-01): record byte +0x6a (0 in all 120 stored designs; +0x6b and the last 4 bytes are spare too), 0 regular, 1 inset, 2 bumpy, 3 outline. tex_make only: pixels are untouched, so Regular restores it. Options after Edit: Edit / Change shape / Styles / Cancel, ids 13 (list) and 14..17 in dopt_table. Preview tool idea: run tex_make's steps in Python on vins_pages.dat with the Vault's colors.h (palette byte hi * 9 + lo; lo 15 = grey hi).
- Styles, second go: the town's sun is real: FUN_002d6bc8 (BsLightDiffuseBase vt+0x64) rotates (0, 1, 0) by -30 degrees on x, by the fraction of the day (seconds / 86400 x 65536) on y, then 0x8000 + camera yaw on x. Clock FUN_002fb378: +7 hour, +8 minute, +9 second. So elevation is fixed and only the bearing moves: east at 6, south at noon, west at 18, north at midnight. Inset and Bumpy are now height (shoulder over 3 pixels) against that. Tile borders: c_tile_tex gets the tile in r2 (rearranged 0x5901e4..f4), tile_edges looks at the four neighbours, dvar[32] holds copies per (texture, edge sides). Item words on the map: id in the low 15 bits.
- Styles, third go: lit by the true sun, Bumpy read as a dent and Inset as a bump at midday (seen): the sun is behind the camera, and the eye takes light from the top of the picture. So x (east/west) stays the sun's and z is always towards the top of the picture. Height = chamfer distance through a profile, then 1 2 1 blur (2 passes Bumpy, 1 Inset), which took out the staircase. Inset's profile is a pillow: rim falls inwards, middle swells back. Dithered: the texture has 4 bits a channel.
- Styles, fourth go, from the user's Photoshop references: Inset = Pillow Emboss, Bumpy = Emboss: a height across the edge from two chamfer fields (inside minus outside), so the ground is lit too. Transparent pixels get white or black at alpha levels 1-2 (dithered); the band stops at the tile, so it needs a margin. Style byte: 1 Inset, 2 Bumpy, 3 Outline, 4 Inset2, 5 Bumpy2 (the third-go looks). Menu: Regular, Inset, Bumpy, Outline, More..., Cancel; More: Inset2 (id 19), Bumpy2 (id 30, past the shapes).
- Styles, fifth go: seams between different designs (a path's pieces): a texture imagined itself repeating past its border. Now the effect runs on a 44 x 44 canvas: the tile and 6 pixels of the eight tiles around it, real pixels or holes. dvar[64] copies are keyed by (texture, eight neighbours' textures). A tile surrounded by itself uses the plain texture. Neighbour's item word: flags >> 16, slot bits 0-3, owner 4-7, type 8-11; index = slot + owner * 10, the same mapping as the draw.
- Seams fixed, confirmed by the user on a mixed dirt path. Inset2 then narrowed 10% (rim 2.25 px, swell 4.5), its gain raised to keep the strength. Inset/Bumpy/Outline got about 20% softer before that.
- style_strength (percent, default 60 as chosen by the user, 0-200 in 5s) scales every style's shading, the ground glow and Outline. Debug menu, Switches, last row: Left/Right, A resets. Not saved: when the user settles on a value, make it the default.
- Title screen showing the wrong design (2026-11-03): the save in memory holds the page in use (dpage_stage swaps page 0 in only around the staging copy), and on the title screen the tiles read it, so with page p last open every page 0 tile showed page p's design of the same slot. save_rec reads dhome then. Tiles of pages 1+ were also never made on the title screen (dpage_tick needs a player): c_tile_tex makes them on demand, else they drew texture 0. Styled copies are built on demand there too.
