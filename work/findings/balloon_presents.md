# Balloon presents (2026-10-26)

- ModuleVillage.cro: BsVillageBalloonMgr (profile 0xF0, ctor Village text +0x1860, vtable +0x20bbc), AcBalloon (0xF1,
  ctor +0x1b5f4, vtable +0x2102c). Static view: `python tools/cro_load.py work/romfs/ModuleVillage.cro 00d00000`
  -> work/mods/Village_00d00000.bin (imported in the Ghidra project; `tools/dcm.sh Village_00d00000.bin <addr>`).
- Manager pointer at 0x94edc4 (set in create +0x1190, never cleared: stale outside town). States (+0x584, table
  Village +0x1e5dc): 0 normal (0xd01688), 1 (0xd01874, sky-egg day: +0x596 = FUN_002fdf10(10)). Every 300 frames
  (+0x590), minute % 10 == 4, no balloon out (+0x594), player save +0x5701 bit 1, not during an event/multiplayer:
  rand(1000) < +0x588 (starts 125*(rand 8 + 1), +125 per miss up to 1000, 125 after a launch). Launch: pos from
  Village +0x12424 (mgr, float[3]), +0x594 = 1, +0x595 = cargo (0 present; with all 3 bits of save +0x560c: 20%
  silver slingshot, 10% golden unless +0x5715 bit 6), FUN_0057b9dc(0xF1, mgr, cargo, pos, 0). AcBalloon teardown
  (Village +0x1a0dc) clears +0x594.
- The popped balloon drops (Village +0x19c44): present 0x2036 / slingshots 0x3362, 0x3363 / sky egg 0x211b.
- Opening present 0x2036: pockets action FUN_0019dd90 (pointer at 0x94fa8c). Builds FUN_002fc2a4(bits, 0x12) (Item.bin
  +0x0d group 0x12 = 11 balloon furniture + balloon wall/floor + 1 more); when all group-0x12 items are collected
  (catalog bits player+0x6c20): 5% group 0xb4, 45% mode 8 (store stock), else 0x12. Then FUN_002fea2c (pick) and
  into the pocket slot (menu +0xcc) via 0x2bf9cc.
- Mod: 0x19de78 `b 0x19ded0` (one list always), 0x19ded8 `bl JT78 c_balloon_list` (blob/balloon.c): furniture
  0x29DF-0x30CB with +0x1c bit 7 clear (sellable/tradeable: no event or special sets) and the region rule (+0x1b
  bit 0 when FUN_002fae84()+0x6214e >> 4). Debug "Balloon fly-by" = balloon_summon().
- FUN_002fc2a4(bits, mode): 1/2 = kinds 3,4,5 of group mode; 3 = by random; 4 = groups 5-7; 5/6/7/8 = the store's
  current pools (FUN_0070b510 / 5e8 / 49c / 574 for kinds 3,4,5); other = every item with +0x0d == mode
  (skipping +0x1b bit 0 in some regions). FUN_006f2908(bits, kind, group, ...).
- Live (2026-10-26): ModuleVillage loads at 0xdc3000 (loaded CRO list: static.crs header +0x88 next); the manager
  sits in the linear heap (0x33bb8428). A linked CRO's +0x80 magic reads "FIXD", not "CRO0" (balloon_summon
  accepts both).
- Several at once CRASH the game (tried 2026-10-26, even 2; reverted). Notes: the getter Village +0x1bb40 (imported by static at 0x14f894, used only by
  FUN_001f8bac -> FUN_00765220, the slingshot's aim pitch) reads "the balloon" 0x94edcc, set by each AcBalloon's
  create (+0x195fc) and cleared with mgr +0x594 by its teardown (+0x1a0dc); the manager's teardown (+0x1658)
  deletes only that one (the rest are its children).
