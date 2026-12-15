# Raising the town's furniture limit past 48 (2026-11-19)

Now 200 pieces in the town (rooms 0, 0x5e, 0x5f). 255 is the hard cap of this design: slot numbers are bytes in the
occupancy grid (0xff = empty), so the last usable slot is 254. Byte patches: D:/acnl-recomp/recomp/patches.txt
section "F." (and G / D edited); native code: ACNLRecomp/src/core/arm/recomp/native/ftr_limit.cpp (hooks.txt "at"
lines, always on), the mod's tables in port_modvars.cpp (ftr_slots / ftr_banks / ftr_bank_used / ftr_pool_used at
MODVAR_BASE + 0x13000 on, native.h FTR_*).

## The count
- Table 0x889308[room] (u32; FUN_005b69f8 reads it raw, FUN_005b42fc clamps it to 0x30 and has 50 callers). Town
  rooms 0 / 0x5e / 0x5f: stock 38, 48 since 2026-11-10, 200 now. Clamp 0x5b4314 / 0x5b431c -> 0xff.
- What it sizes at a town's setup (BsFtrMgr setup FUN_00690674): the actor pool (count elements), the model banks
  (min(count, 0x32) -> min(count, 0x100)), one 0x40000 heap + two VRAM heaps per bank, all made up front.

## The actor slot table (stock 0x9c7a14, 0x30 u32 actor pointers; the occupancy grid starts right after at 0x9c7ad4)
- 32 literal-pool references (all exact 0x9c7a14, none with an offset) -> 0x28393000 (256 entries). The getter
  FUN_004ea048 (40 callers, also imported by the Ftr module) is one of them.
- Bounds: after each FUN_005b42fc call `cmp rX, #0x30` + bhi / cmpls (24 places) -> 0xff; zeroing loops (two a pass)
  0x4e1290 (FUN_004e1208), 0x4e751c (FUN_004e74d8), 0x4e9e24 (FUN_004e9dc8), 0x79f060 (static init) -> 0x100;
  FUN_00571d28 `subs r1, r0, #0x30` (a found slot index must be < 0x30) -> 0x100. The `#0x2f` in FUN_004e1b20 /
  FUN_004e6200 / FUN_0018c370 are something else (item ids). Helpers over the table: FUN_004e958c (at index, < count),
  FUN_007455cc (index of an actor), FUN_0074557c (free slots), FUN_004e9464 / FUN_004e951c (find / remove).
- The mod's own loops (port_layer1.cpp slot_of / c_yaw / gyroid timer, port_outdoor.cpp c_map_set, port_stones.cpp
  alive) use FTR_SLOTS / FTR_SLOT_MAX.
- Actors keep their slot as s16 at +0x60c; the player's grabbed index is s32 at +0xba0.

## The occupancy grid 0x9c7ad4 (0x40 x 0x50 bytes, then 16 x 16 at +0x1400 for layer 1; the mod's town layer 1 is
## L1GRID, port_layer1.cpp)
- One reader, FUN_007457e8(grid, x, y, layer) (the mod's l1get hooks its layer 1 in towns), read the byte SIGNED
  (ldrsb): slots >= 128 would read as negative = none. Rewritten in place (0x74585c..0x745880): ldrb, then
  `cmp r0, #0xff; mvneq r0, #0`; the three locals popped into r1-r3 so the tail fits (`pop {r1-r7, pc}`).
- Writers FUN_004e9738 (slot index via sxtb, strb) and FUN_004e9894 (-1); resets fill 0xff. No other values.

## The furniture actors' pool 0x98af24 {+0 element size (max of the 0x29 sizes at 0x846e34, rounded to 0x20), +4
## count, +8 base, +0xc a 56-bit map in place; +0x14 the mannequin heaps follow}
- Made by FUN_0069409c(pool, count) (only when count is 0) from StageHeap; getter FUN_00691538; alloc FUN_00694178,
  free FUN_00694034 (callers: AcFtr operator new FUN_00577814 and the deletes FUN_005776bc / FUN_005777d8 /
  FUN_00771e0c / FUN_0077454c / FUN_007753c0). The map had no bound but the count: 200 would have run over the
  mannequin heaps. Now: alloc / free / the reset natively with a 256-bit map (ftr_pool_used).

## The model banks: BsFtrMgr (vtable 0x8f885c, ctor FUN_00694430, setup FUN_00690674, release FUN_00691394, global
## 0x94f30c, pointer 0x94f310)
- BankTable at mgr+0x14 (vtable 0x8f9178 "BankTable<Bank<96000,1,0,BankVramConfig>>"): +4 count, +8 u16 used, +0xa
  last index, +0xc 50 entries of 0x14, +0x3f4 a 50-bit used map; mgr fields go on right after (+0x410 ...), so it
  can't grow in place.
- Entry (class Bank, vtable 0x8f7484, built by FUN_007f5e78): +0 vtable, +4 an ssys::ma::HeapAllocator (vtable
  0x906120) whose +4 (entry +8) is the bank's heap (FUN_0031758c(entry + 4, 0x40000, StageHeap, name, 1, 0)), +0xc
  "<name>VramA" (0x5014), +0x10 "<name>VramB" (0x157c) (FUN_00566b68). Entry vt[2] FUN_007f5e70 = 1.
- Methods: [0] check FUN_00825154, [1] get FUN_0082d090 (returns r0 = ok, r1 = the heap), [2] is_used FUN_0082d06c,
  [3] set FUN_008251a8, [4] clear FUN_00825120 (bound `cmp r1, #0x32`), [5] clear all FUN_0082514c (7 bytes),
  [6] destructor FUN_008251e4 ([7] FUN_008251d4 calls it directly). Generic alloc FUN_002132d0 / free FUN_00213400 /
  reset FUN_002132b4 use only the vtable and the header.
- Every entry address is `add rD, <table>, idx5, lsl #2` (idx5 = idx * 5) then +0xc: setup 0x6907a0 / 0x690af8 (and
  `add r4, fp, #0xc` 0x6907a4 for the first), release 0x6913f8 / 0x691478 (first: 0x6913ec), destructor 0x825208 /
  0x825284 (first: 0x8251f4), check 0x82516c, get 0x82d0a4, and the readers FUN_00570750 (0x5707a0), FUN_005733b4
  (0x573420: points graphic::MemoryMgr at the bank's VRAM heaps while a model loads) and FUN_007511bc (0x751208).
  Each is an at-hook now (bank_at / bank_at1 / bank_first / bank_first_new) giving the mod's entry (ftr_banks, 256);
  the map's `add r0, r0, #0x3f4` -> ftr_bank_used (bank_bits), clear-all natively; bounds 0x32 -> 0x100; setup's
  clamp `mov r1, #0x32` 0x690778 -> 0x100. Setup's at-hook also builds the 256 entries (the two vtables) and clears
  the map. bank_report (0x690b08) logs the banks made and any without memory.
- The Ftr module (0xb99000) only uses the manager's other fields and the pool getter; no entry addresses.

## Found by the 150 / 210-piece test (each held the town at its own number)
- **ScStage's sound banks** (one "FtrSoundObject" heap of 0x400 per piece, FUN_0056ea04 allocates it after the model
  bank; handle at actor +0x310 / +0x314): a second BankTable<Bank<1024>> (vtable 0x8f9100, entries vtable 0x8f72cc)
  at ScStage+0x18 (ScStage vtable 0x8f80f4, made in FUN_007f20bc), clamp 0x32 in ScStage's setup FUN_006118bc
  (0x611f54). The 51st piece got none and deleted itself (freed at once by the actor manager, FUN_005207dc). Same
  treatment as the model banks: setup 0x611f64 / 0x611f68 / 0x611fac, release FUN_00612048 (0x6120d4 / 0x6120e0 /
  0x61215c), destructor 0x824cdc and deleting destructor 0x824bec (each its own loop), check 0x824b84, get 0x82cfc0,
  map 0x82cf8c / 0x824bc4 / 0x824b3c / clear-all 0x824b64, readers FUN_0018b7cc / FUN_00574cfc / FUN_00751514.
- **Video memory past 6 MB was not mapped for the CPU**: the PC runtime (azaharplus os_space.cpp) mapped VRAM as big
  as the game file asks (a console's 0x600000), though our build has 15 MB (patches D4) and rootVramB runs to
  0x1FEFFFFF. Banks past 48 put models there and the writes failed ("unmapped WriteBlock @ 0x1F7D5620"). Now the
  whole 0xF00000 is mapped.
- **Round shadows** (BsShadowViewMgr, setup FUN_0028f96c): 100 static objects of 0x8c at 0xabe1a4 on a free list
  (head 0x957318, next +0x88), linked by FUN_006eeef4; alloc FUN_006ef48c (no callers check for null except the
  furniture's FUN_00570b40, which then just drops its shadow flag). Each piece keeps one at actor +0x5c4; an
  Outdoor-module object (its +0x4b0) wrote through null when they ran out. 256 more chained at the setup's end
  (shadow_more, ftr_shadows). The draw loop (FUN_0028e4cc) copies each object's GPU command fragment (+0x3c..+0x7c)
  with the CPU, so the objects may live in the mod's memory.
- **Collision boxes**: four shape lists {?, count, 100 entries} back to back at 0x986be0 / 0x986d78 / 0x986f10 /
  0x9870a8 (size 0x198 each, made by FUN_006f8094 in the static init FUN_00784dd4); the add FUN_006f7e90 has no
  bound. Each piece registers a box in the third (FUN_005761c8 -> FUN_0061479c -> FUN_00614a34); 150 pieces ran over
  the fourth's count, the next append to it wrote somewhere random and a stray call followed (the JIT slid through
  zeroed data into 0xAF9000). The third list's users (add 0x614a60, remove 0x1329c0, the collision check FUN_00614a64
  at 0x614de4) point at ftr_shapes (512) now; its static constructor still makes the old one (unused).
- Result (test copy, 210 extra pieces): 200 furniture actors, 200 banks, 200 grid tiles found by the game's own
  reader (72 of them slots >= 128); the pieces past 200 are simply not spawned. Test save:
  D:/acnl-recomp/work/test_save_ftr200/garden_plus.dat (clean one: ../test_save_before_ftr200/).

## Memory (New 3DS, 178 MB for the app)
- Device heap (RootHeap) 0x031b8000 stock -> 0x061b8000 (2026-11-10) -> 0x091b8000 (literals 0x11ca98 / 0x11cc50),
  taken from the regular heap (`add r0, r0, #0xf7000000` at 0x11cbd4 / 0x11cbfc), which held only NoDevice 4.71 MB of
  its ~80 MB (now ~32 MB).
- StageHeap (literal 0x100318) 0x00eb8000 stock -> 0x026b8000 -> 0x04eb8000: 200 banks x 0x40000 = 50 MB (+38 MB
  over 48), pool +0.5 MB.
- Bank size stays 0x40000 (literal 0x690a78; stock 96000; the 146 KB test_big needed it).
- Video memory: per bank 0x5014 + 0x157c (~26 KB). Setup alternates the parents by bank (getter table 0x982358:
  [0] rootVramA 3 MB, [1] rootVramB 12 MB in our build, patches D4); banks from 48 on take both from rootVramB
  (vram_pick_a / vram_pick_b at 0x6908a8 / 0x6909c8): +3.95 MB there (~9 MB free in town).

## Testing
- Boot test (title town, room 0x5e, count 200): the log's "ftr limit: N furniture banks made" and "N furniture
  actors" lines.
- In the user's town: place more than 48 pieces outdoors; check they stay through a reload, can be picked up, layer-1
  (things on tables) still works, shadows show, walking into pieces past 100 collides.

## Animated furniture outdoors (2026-11-20; not the limit: the lab bench crash)
Two furniture classes build their animation players in their "model ready" virtual (AcFtr init FUN_0056e24c calls
vt+0xb0, then vt+0xb4 the sound object FUN_00574cfc): the lab bench's (item 0x2B41; vtable 0x8f81f0, slot 44
FUN_006310d8 -> 0x6310dc) and FUN_0018cb0c's. Both skip it when FUN_007516a4 says no (room flags 0x20 / 0x200 /
0x40000000; the town has one) and set +0x308 for one frame, but their per-frame updates (slot 46 FUN_00630e44, slot
62 FUN_00630f20, FUN_0018c9bc) play the animation (FUN_00572a20) whenever the piece isn't in mode 2 / 3 and +0x308 is
clear (cleared every frame). The skeletal player (actor +0x2c8: +0x14 the model, +0xc a HeapAllocator made by
SkeletalAnim::build FUN_004ecd30) was empty -> a call through a null heap -> PC 0. Only models with a skeletal
animation crash (0x2F44 has none). Fix: glue.cpp FtrAnimGuard at the three play calls skips them in rooms where
FUN_007516a4 says no (hooks.txt "ftr_anim_guard"); tested with three lab benches in the test copy's town.
