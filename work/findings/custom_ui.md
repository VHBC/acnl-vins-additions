# custom_ui: building and drawing our own bottom-screen layout (step 1 research, 2026-10-26, read-only)

Model studied: **BsMenuBg** (vtable 0x8f8904, profile 0x260, the checkered bottom background, `Layout/Menu/mvmnt_undscrn.arc`),
the simplest bottom-screen layout process; cross-checked with BsMenuTab (`menu_tab.arc`).

## 1. Objects (all game classes; the blob can hold them in its BSS)
| object | size | ctor | dtor | BsMenuBg offset |
|---|---|---|---|---|
| archive / resource accessor | 0x248 | `0x1207d8` | `0x567ef0` | +0x38 |
| layout wrapper (nw::lyt::Layout at +0x10) | 0x14c | `0x125e3c` | `0x5bf744` | +0x280 (bottom), +0x3cc (top) |
| animation (bclan) | 0x28 | `0x125aec` | `0x56988c` | +0x518, +0x540, ... |
Ctors return `this` (BsMenuBg's ctor 0x6953f0 chains them: `bl 0x1207d8; add r0,#0x248; bl 0x125e3c; ...`).

## 2. Lifecycle (BsMenuBg create 0x694f0c, execute 0x69511c, draw 0x694eb0, init 0x69521c)
1. **Load**: `FUN_00567e24(acc, "Layout/Menu/mvmnt_undscrn.arc")` -> 0 until loaded (create returns 3 = "again next
   frame", 2 = done). Heap: `*(FUN_00569dc4()+4)`; romfs path, so LayeredFS files work (`romfs/Layout/...`).
2. **Build**: `*(acc*)(lyt + 0xec) = acc; FUN_00569184(lyt, "x.bclyt", 0, 0x3000)` (4th arg 0x3000 / 0x4000 = a
   size hint; menu_tab uses 0x4000). Then `lyt[0xc] = priority` (u8).
3. **Animations**: `FUN_005695e4(anim, "x_loop.bclan", acc)`; bind to a group:
   `g = FUN_004b4fc0(lyt, "G_base_00", 1); FUN_00568630(lyt, anim, g, 0)`, or the whole layout `FUN_004b9b64(lyt, anim)`.
   Per frame `FUN_00569544(anim)` advances the frame (+8 frame, +4 length, +0x10 speed, +0x14 flags 1 loop / 2 back).
4. **Per frame (execute)**: `FUN_00568c10(lyt)` = animate + calculate matrices.
5. **Draw**: `FUN_00569e6c(FUN_001323bc(), lyt, 1)` **registers** the layout in the renderer's list for screen 1
   (bottom; 0 = top), kept sorted by `lyt[0xc]` ascending: higher = drawn later = on top. Called each frame from the
   process's draw.
6. **Delete**: `FUN_001323b4(lyt, 0)` (BsMenuBg vt[6] 0x6951d8), then the dtors.

## 3. Draw priorities seen (lyt[0xc])
BsMenuBg 0; time_bel_win 0x80; scrl_bar 0x82; item_scrn 0x83; m_book_base / cmn_btn_mask 0x84; event_sign 0x85;
**menu_tab 0x87**; snt_bag 0x93; cmr_shutter / ltr 0x9b; itm_slct_win 0x9e/0x9f; **cmn_dialog_A 0xa0-0xa3**; one 0xff.
-> a Vins menu at ~0xb0 draws above menus, the tab bar and dialogs.

## 4. Panes and text
- Find a pane: `FUN_0056878c(lyt, "name")`; visible = `pane+0xb7` bit 0; alpha `pane+0xb4`.
- Find a text pane (type-checked): `FUN_00568a80(lyt, "T_name")`.
- Text, direct: TextBox vtable **+0x70 AllocStringBuffer(tb, len, 0)**, **+0x78 SetString(tb, const u16 *, 0)**
  (+0x7c: the variant with a length). Seen in `FUN_005e2f94`.
- Text with the game's message tags (colour, etc.): the 0xc4-byte message-text helper: bind `FUN_005e2c98(h, tb, 0)`,
  write `FUN_005e2e50(h, string_obj)` (string object: vt+0xc returns the u16 text; built e.g. by `FUN_00312c4c`),
  commit `FUN_005e2f94(h)`. Its ctor is not identified yet.
- Fonts are global (slct_win's fnl1: Garden_msg_size16.bcfnt, Garden_ruby.bcfnt; no .bcfnt in the arcs), so our
  bclyt names them and gets them.

## 5. Input
- Touch: TOUCH `0xad56e0` (+0 touching, +1 changed, +0xa/+0xc s16 x/y, +0xe frames held). The game's own hit test:
  screen -> layout `FUN_0074fc40`, pane bounds `FUN_004bef3c` (debug_ui_button.md), or ButtonActionControl objects.
- Buttons: **sead::ControllerMgr** at `*0x9752d4`; active controller = `**(mgr+0xd8)` when `mgr+0xd0 != 0`.
  Controller +4 pressed this frame, +8 released, +0xc auto-repeat, +0x110 held. Game helpers (return 0 while
  `FUN_005ce6dc()` blocks input): pressed `FUN_00521d3c(mask)`, released `FUN_00521cf4`, held `FUN_00304c1c`,
  pressed-or-repeat `FUN_00521f8c`. Bits (sead PadIdx): A 1, B 2, X 8, Y 0x10, Start 0x800, Select 0x1000, L 0x2000,
  R 0x4000, touch 0x8000, Up 0x10000, Down 0x20000, Left 0x40000, Right 0x80000 (touch 0x8000 confirmed by the
  touch updater 0x1b735c; the player's update 0x68d410 tests A 1, B 2, Y 0x10, Up 0x10000).
  (`FUN_006d40d4(BsMenuMgr, mask)` is BsMenuMgr's own "input taken" test, not the pad.)

## 6. Reusable stock pieces (all already in romfs)
slct_win (bubble window frames, rows, cursor), cmn_dialog_A, cmn_btn, scrl_bar / scrl_bar_W (a scroll bar),
itm_slct_win, menu_tab. Build our arc from copies of their panes/textures/materials (tools/bclyt.py, bclim.py, darc.py).

## 7. Plan for step 2 (proof of concept)
- Host: BsMenuBg (exists in every room with tabs). Hook its vtable words: create (+0xc 0x8f8910) to construct/load
  ours, execute (+0x24 0x8f8928) to calc + input, draw (+0x30 0x8f8934) to register ours at 0xb0, delete (+0x18
  0x8f891c) to unregister + destruct. Our objects live in blob BSS; the archive in the layout heap (freed with the scene).
- Archive `romfs/Layout/Vins/vmenu.arc`: a W_ window frame from slct_win stretched tall, 10 text rows (T_row_00..09),
  a cursor picture, a scroll bar; built by a new tools/build_vmenu.py from slct_win.arc parts.
- Open: pad input; whether execute/draw run while BsMenuBg is "off" (bg[0x610] == 0: execute returns early, so our
  part must run before that test); heap room in town.

## 8. Step 2 built (2026-10-26, not yet tested in game)
- `tools/build_vmenu.py` -> `romfs/Layout/Vins/vmenu.arc` (slct_win.arc with its own pane tree: N_vmenu (0,114) >
  W_vbox_sh / W_vbox 284x216 > N_row_00..09 (S_row / P_line / T_row, glyphs 15x20, rows 20 apart), N_cur; N_scrl >
  P_track, P_knob). File names inside stay slct_win's.
- `blob/vui.c`: arc/layout objects in BSS; BsMenuBg vtable 0x8f8904 slots 3/9/12/6/1/0 -> JT 70-75 (create builds,
  execute loads + input + calc, draw registers at priority 0xb0, teardown releases, destructors free).
  Input: raw controller (+4 pressed, +0xc repeat): Up/Down move (wrap), Left/Right page, A or a tap choose, B close.
- Debug menu: More... > Custom... > UI test (main.c M_UI; the player is stopped with player_stop(0x8b) while open).
- Seen in game (key readout): the raw sead controller is NOT held while the player is stopped: Up 0x10000, Down
  0x20000 (pressed +4, repeat +0xc). BsMenuMgr +0x48 / +0x50 use another layout (Up 0x400, Down 0x800), so the
  0x723618 / 0x7236ec masks (0x800/0x10000 etc.) are not D-pad + circle pad pairs as first guessed.

## 9. Step 3: the debug menu in the box (2026-10-26, built, not yet tested)
- Layout: a title row (N_title > S_title/T_title, glyphs 12x16, P_tline under it) and 9 rows; tools/build_vmenu.py
  also writes blob/vmenu_layout.h (ROWS, BOX_TOP, ROW_Y0, ROW_DY, SCRL_Y, SCRL_CAP, TRACK, KNOB) for vui.c.
- vui.h: pages {title or title_fn, count, label (UTF-16), choose -> VUI_STAY/BACK/CLOSE, leave}; a stack (B goes
  back); vui_status() flashes a line in the title row.
- The Debug tab press is refused and the box opened the item giver's way (open_giver(VUI_TARGET)): accepting it runs
  the stock tab-5 action (the online "people here" list), which offline only stops the player. -> c_tab_req ->
  vui_open_page(PG_MAIN). Pages that open game screens set pend and close; M_UI then
  clears MENU_FLAGS 0x18 and runs open_giver / M_ANIM. The speech-bubble menu stays as the fallback (no vmenu.arc).

## 10. Box features (2026-10-26, built, not yet tested)
- Layout: per row VS_row / V_row (value column, origin 5 right-middle, text position 2, right edge VAL_RIGHT = 108
  from the box centre); title row N_tab_0..3 (S_tab / T_tab, centred; vui.c moves them so any number is centred).
  txt1 +0x54 = text position (H + 3 V), pane +9 = origin (same encoding).
- vui_page_t extras: value(i), adjust(i, dir) (Left/Right; the selected adjustable value shows "< x >"; a tap on
  the selected row's value: left half less, right half more), enabled(i) (grey, not choosable), tabs/ntabs (the
  page's rows are the current tab's; L / R (sead 0x2000 / 0x4000) or a tap on a tab switches).
- Blob BSS was full (1 MB): items.c pieces[] capped at PIECE_MAX 1024 (was one per ID, 2261 x 0x110).
- Debug menu: "UI test..." (tabs Values / Long list / Pages); Toggles and Friendship use the value column.
- FUN_00569184's 4th argument = the layout's GPU command-list size (nngx cmdlist, FUN_001215b8 / FUN_0012140c),
  from a pool all layouts share (menus use 0x1000-0x7000). 0x4000 overflowed once the box had ~90 panes (item
  list crashed); a permanent 0x10000 starved others (the pockets' "ltr_icon" layout failed to build: crash at
  0x2e36cc). Now the box's layout is built on open (CMD_SIZE 0x8000) and released + destroyed on close; only the
  archive (and its registered fonts) stays loaded.
  UPDATE: building on open and freeing on close froze the game (item giver, twice, also with a 6-frame delay).
  Back to one permanent layout, CMD_SIZE 0x6000 (between the overflowing 0x4000 and the starving 0x10000).
- Letters opened as an empty grey screen (2026-10-28): BsMenuLetter builds ltr_base.bclyt with 0x7000 and
  mld_ply.bclyt with 0x2000 of command list (0x1fb8bc..0x1fb8e0). Layout command lists come from
  graphic::MemoryMgr (vtable 0x90abc0, *0x9752ec) area 0x10000 = "graphicHeap" (FUN_0011d670, size literal
  0x11d798 = 0x6af000, from the device heap; children rootVramA / rootVramB). Growing it did NOT help (reverted):
  both letter layouts were built fine (live: root panes, cmdlists 0x46 / 0x47, every pane visible).
- Real cause: the paper. FUN_001fc04c: FUN_006bbd54(item, kind letter+0x1cd0 (0x29: 0x223f.. letter_*), index) ->
  FUN_00537058(holder letter+0x1bbc, item, heap *(*(0x975c28)+4) = "2D_UI_Heap", ...) loads the stationery model
  and copies its 256x256 texture (0x20000 bytes) into the paper material; P_ltrBase_00's material had no texture.
  2D_UI_Heap (sead ExpHeap; free list +0x78 {head, tail, count}, used list +0x88; block header 0x10 before the
  node, size at node+0xc) was full: 1 free block of 0x740, 5054 used (layout objects: materials, pictures, panes,
  287 TexBufListNode). Created by FUN_00569dd4(0x3b0000, SystemHeap) from 0x616ec4 (mov r0, #0x3b0000); SystemHeap
  (0x3362ec50, 0xb893b0) had 0x4f44b0 free in town. Patch: 0x4b0000.

## Drawing a layout offline (2026-11-17, for the HD Textures mod's small title logo)

C:/Projects/acnl-hd-textures/tools/render_logo.py draws a .bclyt's picture panes as the game does, checked against the
game's own pre-made small logo (Title/opng_titl.arc: the big logo drawn from its pieces matches my_logo_s_B/T to 0.9998
after scaling by 0.375):
- pane +9 origin = 3 x vertical + horizontal (0 left / top, 1 centre, 2 right / bottom): the anchor of the pane's
  rectangle that sits at its position; children are placed from their parent's position. +0x30 rotation (degrees,
  z), +0x3C scale, +0x44 size; flags bit 1 = the pane's alpha multiplies its children's.
- pic1 +0x4C corner colours (TL TR BL BR), +0x5C material, +0x60 UVs (TL TR BL BR, v down); material +0x14 black,
  +0x18 white colour: colour = black + (white - black) x texture (the logo's letter shadows: white = black, alpha 60).
- The file's pane values are where the intro animation STARTS (the logo's letters scattered, alpha 0): the shown logo
  is the .bclan's last keys. CLAN on 3DS: tags CLPA (pane: 0-2 translate, 3-5 rotate, 6-7 scale, 8-9 size), CLVC
  (16 = alpha); pai1 +0xE entry count, +0x10 entry offsets; each key record: index, target, curve type, pad, u16 key
  count, pad, then +8 a u32 offset to its keys (hermite: frame, value, slope as floats; step: frame, u16 value).
  tools/bclan.py in this project reads the keys at +8 itself (4 bytes early): its printed values are shifted by one.

## The debug menu box's look of 2026-11-19 (user-confirmed)
tools/build_vmenu2.py builds romfs/Layout/Vins/vmenu.arc from m_design.arc (fonts, text material) with Fable's art
(custom_button/vmenu, its tools/make_vmenu.py regenerates the PNGs): cream 9-slice card + shadow, green title banner
(fixed 264 wide), 20 first-page icons (ETC1A4 64x64, the rest RGBA8 at powers of two), ON/OFF switches, yellow band +
green arrow, dotted dividers, tab pills, slim scroll bar. The layout is blyt/m_design_scrn.bclyt (port_vui.cpp
LYT_FILE); everything sits under N_vmenu at the box's top centre, so port_vui's ROW_Y0 / SCRL_* maths still apply
(blob/vmenu_layout.h -> azaharplus native/port_vmenu_layout.h). The text shadows (S_row_nn, S_title) are gone, which
keeps the shared GPU command list (CMD_SIZE 0x4800) within budget with the new picture panes. The old builder,
tools/build_vmenu.py, makes the previous dark green box.
