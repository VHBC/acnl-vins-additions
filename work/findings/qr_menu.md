# QR button on the pocket pattern screen: research (2026-10-31, static only, nothing built)

Goal: a QR button beside the book that reads and makes QR codes, as the Able Sisters' machine does.

## Menus
- Menu id table: u16[0x8c] at 0x98c3e4 (BSS, filled by code at 0x7877d4, not rodata). Ids 0..0x7b recovered; the rest by wrapper.
- CORRECTED by the user's test 2026-11-01: 0x80 makes codes, 0x81 reads them; the two lines below had them swapped.
- 0x80 = BsMenuQREncoder: FUN_006d2f94(slot) -> FUN_006d1ffc(0x80,0), thunk 0x14fe2c(slot) (a ModuleShop import,
  unresolved outside ModuleShop), G+0x1f = 2.
- 0x81 = BsMenuQRReader: FUN_006d2a00(slot) -> FUN_006d1ffc(0x81,0), G+0x20 = 0, G+0x5c = slot, G+0x1f = 2.
- Profiles 0x257 BsMenuQRReader, 0x25d BsMenuQREncoder; which id maps to which was confirmed by the test, not the table.
- slot = *0x94fda0, the selected design: FUN_00712850(player+0x2c, list index) at 0x256dd0 / 0x259d0c / 0x319e20 stores it,
  and the editor opens from the same value (0x1a0cc8: FUN_006d1e74(*0x94fda0, 9)). So the pocket screen can supply it.

## Module
- Both classes are in ModuleShop.cro (0x40000 bytes file, BSS 0x50c; imports static and ModuleIndoor). The sewing machine's
  state function is ModuleShop +0x28bc: step 1 of each mode checks FUN_0075cdc8, then opens the menu with *0x94fda0.
- Loaded by FUN_006a4530 for rooms with flag 0x1000 and id 0x2b, 0x38-0x3f, 0x40-0x44, 0x48 (with NpcDt); room 0x1a lists it
  in its record. Room records: 0x889abc + room * 0x14, +0x10 = {names, count}.
- RequestModule FUN_006a42e4(mgr, SafeString*) keeps duplicates, and unloading a duplicate breaks imports (the campground
  crash). Any added request must first see that the room did not ask for Shop. SafeString vtable: literal 0x6a4840.
- Menus are gated in FUN_006d1d78: (*DAT_006d1e54 & 4) or room 0xa4.
- Layout/QR/qr.arc (QR, QR_bg, QR_white bclyt). Lives in the romfs, check it is not room specific.

## Memory: the open question
- Both QR paths make a 6 MB heap: FUN_002f6e78(0x600000, "QRDecode" / "QREncode", *0x952c3c, 1, 0) (0x6c94c8, 0x6ca8c8).
  *0x952c3c is a global parent heap used all over. Free space in town and at home is unknown. Measure over RPC (ExpHeap via
  its vtable and free list), in town, at home and at Able Sisters, before building anything. FUN_002f6e78 -> FUN_0012c314.
- If town has under 6 MB free: smaller heap (is 6 MB all used?), or free something for the menu's lifetime, or a fallback.

## Measured, town (room 0, 2026-10-31)
- *0x952c3c: 40.7 MB ExpHeap, free list at +0x78 (count +0x80, link offset +0x84, block size +0xc): 12.34 MB largest block.
- Module manager *0x95168c: 10 slots (+0x24, +0xbf4), 9 used in town (+0x18). So Shop takes the last one; a town that already
  uses all ten is refused, RequestModule returns 0, and the button stays hidden.
- Pane fields: translate x +0x28 (constructor 0x4b78b0). Each control has its own animation copies (FUN_002f7508 -> FUN_00569774).
- N_Mii shows when player +0x5540 is set (FUN_0025ab64); 0 on this save.

## Built 2026-10-31, untested in game
- c_module_note (FUN_006a42e4 entry, guarded, JT108), c_room_modules (0x606c94, 0x606cdc, guarded, JT109), qr_options, qr_go,
  design_qr, option ids 30 / 31 in dopt_table, text 597 / 598, N_vqr at x 123 (69 with the page control at -30 if N_Mii is up).
- Open: does a QR menu return cleanly to design_tick's reopen; does a scan refresh placed tiles; Reader in town at all.

## First test (2026-11-01)
- ModuleShop loaded in town, button shown, Scan / Make in the option list did nothing: FUN_007234f8(screen+0x464) reads -1 once a
  touch leaves the grid (focus bit +0xd4), so qr_go gave up. The list also looked out of place. Replaced: QR button -> two wide
  buttons in the page control's place -> "Choose ..." line -> the grid's next decide (c_dsn_decide index 0..9) opens the menu.

## Confirmed by the user, 2026-11-01
- Scan and Make both work from the pocket screen in town and return cleanly to it. Scanning over a pattern works as wanted.

## Plan
1. Measure. 2. Hook FUN_006a42e4 to note a Shop request and the FUN_006a4530 callers (0x606c94, 0x606cdc) to add Shop where
missing. 3. Button: twin of the book in m_design.arc with a QR icon; press opens an option list (Scan / Make / Cancel) for the
highlighted design; close the screen, open 0x80 / 0x81, reopen menu 1 afterwards as design_tick does.

## QR and transparency
- The mod changes no palette bytes: transparency is only pixel value 0xF. Decoder and encoder work on 0x870 byte records.
- Stock FUN_0070bd74 has `if (v == 0xf) v = 0`: an unmodded game draws a transparent pixel as the design's first palette colour.
- Not traced: whether the reader rejects anything in the record. Only a read on an unmodded game settles that.
