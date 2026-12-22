# Big town (9x8 acres): actors, spawners and placement code that assume the 7x6 town

Static research only (decompiles in work/dc, disassembly with tools/xr.py, and a capstone
disassembly of the CRO modules that are not in the Ghidra project). Nothing here was tried in a
running game. Game: Welcome amiibo, USA. Every claim is marked V (the code path was read) or
I (inferred).

Units used below: 1 tile = 32 world units, 1 acre = 16 x 16 tiles = 512 units.

| | today (7x6 acres) | big town (9x8 acres) |
|---|---|---|
| whole map, tiles | 112 x 96 (0x70 x 0x60) | 144 x 128 (0x90 x 0x80) |
| playable acres | columns 1..5, rows 1..4 (20 acres) | columns 1..7, rows 1..6 (42 acres) |
| playable tiles | x 16..95, y 16..79 (80 x 64) | x 16..127, y 16..111 (112 x 96) |
| whole map, world units | 3584 x 3072 | 4608 x 4096 |
| playable area, world units | 512..3072 x 512..2560 | 512..4096 x 512..3584 |

Module addresses are written `Module+0xOFFSET` (offset inside the module image, the same offset
the work/dc/<Module> files use after subtracting their base); main executable addresses are plain.

## 1. Summary

- Most actor code is size-agnostic: it walks the map through the rectangle and iterator helpers
  (FUN_0052f200, FUN_00748284, FUN_007482d0, FUN_00317148) and asks the map for its own bounds.
  The hard-coded places are few in kind but many in number, and they fall into six groups.
- Group 1, daily field update (weeds, flowers, buried items and so on): a Thumb subsystem at
  0x100b8c..0x11a5f4 with helpers at 0x2fb9f0..0x315b50. It keeps one bit per playable tile in
  bitmaps of exactly 5 u16 per tile row x 64 rows (0x280 bytes) and loops over 5 x 4 acres.
  More than 60 functions share this layout. This is the largest single job: the layout cannot
  be patched by changing a few immediates, it has to be replaced or made map-size aware as a
  whole.
- Group 2, house placement: the candidate acre rectangle (1,1)-(5,4) is a static, and the
  candidate list holds at most 20 acres. A 42-acre town overflows the list (it silently drops
  entries), so new houses would only ever use the first 20 acres.
- Group 3, villager path finding: the A* engine is generic, but each of the eight search-window
  constructors clamps the window origin to tile 16 .. (96 - window size) with literals. Villagers
  would never plan a path that reaches past tile 95.
- Group 4, absolute world coordinates: the sea/play-area limits table (0x85f7a8), the balloon
  launch and despawn lines, the train (start, crossing and end x positions) and the ambient
  sound zone tables (built from 3584 x 3072).
- Group 5, small literal loops: tile scans 16..95 x 16..79, "random acre" = random(5)+1,
  random(4)+1, and 7 x 6 acre loops.
- Group 6, byte grids of 112 x 96 for building occupancy (0x2a00 bytes) with literal bounds.
- Biggest risks: (a) the daily-update bitmaps (silent memory corruption if only some functions
  are changed), (b) the 20-entry acre list, (c) code in CRO modules that was only sampled by
  pattern scan (ModuleOutdoor villager AI, RealVillage, Winter, Tour, Train, Prologue).
- Coordinates themselves are not a problem: building records, path nodes and A* cells store
  tile x and y as bytes (limit 255; a 9x8 town needs 143 and 127).

## 2. Every hard-coded size assumption found

"Needs" gives the value for a 9x8 town. Because the big town is chosen per save, every change
must stay conditional on the loaded map (several of these helpers are also used for the island
and the tour islands, see the notes).

### 2.1 Leaf predicates and static rectangles (main executable)

| Address | What it bounds | Kind | Needs | V/I |
|---|---|---|---|---|
| FUN_006136d4: 0x6136d4 `cmp r0,#7`, 0x6136d8 `cmplo r1,#6` | "acre exists" test (x<7, y<6); callers FUN_001ddfcc, FUN_0027d158 | hard-coded | 9, 8 | V |
| FUN_00613704: 0x613704 `cmp r0,#5`, 0x613708 `cmplo r1,#4` | index inside the 5x4 playable block; callers FUN_0027c8f8, FUN_00525ea8, FUN_006a5f50, FUN_006a6408 | hard-coded | 7, 6 | V |
| FUN_006136e8: 0x6136ec `cmp r1,#4`, 0x6136f4 `cmplo r0,#5` (after subtracting 1 from each) | "acre is playable" (1..5, 1..4); callers FUN_0062d060, FUN_0062d73c, FUN_0062d970, FUN_0062e6d0, FUN_00699b9c | hard-coded | 6, 7 | V |
| FUN_00613718: 0x613718 `sub r1,#0x10`, 0x61371c `cmp r1,#0x40`, 0x613720 `sub r0,#0x10`, 0x613724 `cmplo r0,#0x50` | "tile is playable" (16..95, 16..79); caller FUN_004e960c | hard-coded | 0x60, 0x70 | V |
| FUN_002faea4: 0x2faea4 `cmp r1,#5`, 0x2faea8 `cmplo r2,#4`, 0x2faeb4 `add r2,r2,r2,lsl #2` | pointer to the save's item block of a playable acre: base + 0x58 + (y*5 + x) * 0x400; callers FUN_0027c8f8, FUN_00525ea8, FUN_0069697c, FUN_006a6408 and the Thumb loops in 2.4 | hard-coded, and the save layout itself | 7, 6, multiply by 7 (storage is another topic) | V |
| FUN_00613684, FUN_006136a8, FUN_00613734, FUN_00613758, FUN_0075db98 | the same family of acre accessors with x<5,y<4 or x<7,y<6 tests (FUN_0075db98: acre id of the 7x6 save table; callers FUN_0027c8f8, FUN_0027d158, FUN_0029e4c8, FUN_002b3858, FUN_0030c9ec, FUN_00525da8, FUN_006a6408, FUN_006f94a4, FUN_006f9638, FUN_006f9d38, FUN_006fa430, and Train+0x7914) | hard-coded | 7/6 or 9/8 | V (function level; the immediates were not listed one by one) |
| FUN_0062d4e0: 0x62d504 `mov r2,#1`, 0x62d54c `mov r2,#4`, 0x62d550 `mov r1,#5` | static "playable acre rectangle" min (1,1) max (5,4), stored at 0xac3548 on first use | hard-coded | max (7,6) | V |
| FUN_00810aa0 (list constructor, capacity 0x14) | fixed candidate-acre list of 20 entries, used by the 13 callers of FUN_0062d4e0 (FUN_001dba70, FUN_001dbc04, FUN_001dc1c0, FUN_001dc6e8, FUN_001dc87c, FUN_001dcb90, FUN_001dcea4, FUN_001dd05c, FUN_001dd338, FUN_001dd4ac, FUN_001dd99c, FUN_001ddcb4, FUN_001ddfcc) plus FUN_001db7f0 and FUN_001dc354; entries beyond 20 are dropped | hard-coded capacity; the storage is inline in each caller's frame (I) | 42 entries | V for the capacity, I for where the storage lives |

Note: FUN_0062d4e0 is also called by the island-tour builders (for example FUN_001dc1c0 from
0x704c5c and FUN_001dd05c from 0x7046e0), which work on the tour map (map table index 0x1f).
A changed rectangle must not leak into tours. V.

### 2.2 Building placement (question 2)

| Address | What it bounds | Kind | Needs | V/I |
|---|---|---|---|---|
| FUN_00240c80 -> FUN_001dc87c, FUN_001dba70, FUN_001dbc04, FUN_001dcb90 | new-town villager houses: candidate acres = rectangle of FUN_0062d4e0, 20-entry list, shuffle, then FUN_0062d73c per acre | hard-coded through 2.1 | follows 2.1 | V |
| FUN_0062d73c, FUN_0062d970 | per-acre placement: FUN_006136e8 (playable), at most 4 buildings already in the acre (FUN_002412fc), all 256 tiles shuffled, validator FUN_0062d0f4, write with FUN_0024201c | generic apart from FUN_006136e8 | follows 2.1 | V |
| FUN_001db7f0 | generator step that uses a literal acre rectangle (2,2)-(4,3), the centre acres (values built on the stack), filter FUN_006cf4b4, placement FUN_0062d2b8 | hard-coded | a centre block of the 7x6 playable area, for example (3,3)-(5,4) | V (function level) |
| FUN_001ddfcc | generator step using FUN_006136d4 and FUN_0062d4e0 | hard-coded through 2.1 | follows 2.1 | V |
| FUN_00308a68 (0x308a68..0x308cf0) | plot for a villager moving in later: picks one of FUN_001dd4ac (called at 0x308b84, 0x308ba8), FUN_001dcea4 (0x308bec, 0x308c88), FUN_001ddcb4 (0x308c0c, 0x308ca8), FUN_001dc6e8 (0x308c2c), FUN_001dd99c (0x308c40, 0x308cc0); all end in FUN_0062d970 | hard-coded through 2.1 | follows 2.1 | V (read as disassembly; the decompile is truncated) |
| FUN_0062d1e4 chain: FUN_007153ec, FUN_00248fb0, FUN_00249728, FUN_00715780, FUN_0024919c, FUN_0024a0cc, FUN_00249eec, FUN_00715280, FUN_00248dd0 | the tile validators (footprint from FUN_005ca234); also used by the player-driven placement FUN_0029da30 and by FUN_0062ea78 (public works, player houses, tent) | generic: they read the map and the grids below; no size literal found. FUN_00248fb0 rejects acre row 0 | nothing | V (no literal found by scan and by reading; not every branch traced) |
| FUN_002e5a4c: 0x2e5a4c `cmp r2,#0x60`, 0x2e5a58 `cmp r1,#0x70` | set a cell of a building occupancy grid | hard-coded | 0x80, 0x90 | V |
| FUN_002e5a68: 0x2e5a94 `cmp r1,#0x70`, 0x2e5aa4 `cmp r4,#0x60` | clear cells | hard-coded | 0x90, 0x80 | V |
| FUN_007206b8: 0x7206b8 `cmp r2,#0x60`, 0x7206c4 `cmp r1,#0x70` | test a cell; users FUN_00225f4c, FUN_00248dd0, FUN_0024919c, FUN_00249728, FUN_00249eec, FUN_0024a0cc, FUN_0028357c, FUN_00713d94, FUN_0080c4b4, FUN_0080c66c, FUN_0080c824, FUN_0080c9dc | hard-coded | 0x80, 0x90 | V |
| FUN_007206e0: 0x7206e4 and 0x720710 `cmp r2,#0x60`; 0x7206f4 and 0x720718 `cmp r1,#0x70` | read a cell | hard-coded | 0x80, 0x90 | V |
| 0x241494 (in FUN_002410c0), 0x243bf4 (in FUN_00243bd0), FUN_002e5ab4 | allocation and clearing of the four occupancy grids, 0x2a00 bytes each (0x70 * 0x60), row stride 0x70 | hard-coded | 0x4800 bytes, stride 0x90 | V |

Building records (save + 0x4BE88, 58 entries of id, x, y) keep tile x and y as one byte each, so
a 144 x 128 map fits. V (see residents.md).

### 2.3 Villager path finding and wandering (question 1)

The A* search itself, FUN_007ceb80 with helpers FUN_007cf1c0, FUN_007cf3ac, FUN_007cf434,
FUN_007cee58, FUN_007cefbc and FUN_007cf170, works on a small moving window and is generic. V.
The window object stores: bytes 0/1 current origin, bytes 2/3 lowest origin allowed, bytes 4/5
highest origin allowed, then width, height, node count and nodes. The limits are literals in
each constructor (class template `RoadSearchCand<W,H,...>`):

| Address | What it bounds | Kind | Needs | V/I |
|---|---|---|---|---|
| FUN_0027ef8c: 0x27f0ac `mov r1,#0x50` (stored to bytes 4/5), 0x27f0cc and 0x27f0ec `cmp #0x10`, 0x27f0d8 and 0x27f0f8 `cmp #0x50` | 16 x 16 window of the villager's own grid (object inside the villager, re-centred by FUN_0027ec34); this function sits in the virtual tables of the villager classes | hard-coded: origin 16..80 on both axes (80 + 16 = 96) | highest origin 0x70 (0x80 - 16); see note | V |
| FUN_0022d3e8: 0x22d47c `mov ip,#0x10`, 0x22d484 `mov r2,#0x57`, 0x22d4c4 and 0x22d4e4 `cmp #0x10`, 0x22d4d0 and 0x22d4f0 `cmp #0x57` | 9 x 9 window (0x51 nodes) | hard-coded: origin 16..87 | 0x77 | V |
| FUN_006a8280: 0x6a8310 `mov r3,#0x10`, 0x6a833c `mov r1,#0x51`, 0x6a8358 and 0x6a8378 `cmp #0x10`, 0x6a8364 and 0x6a8384 `cmp #0x51`, 0x6a83b0 `mov r2,#0x51`, 0x6a83d0 and 0x6a83e0 `cmp #0x51` | 15 x 15 window (0xe1 nodes), called from FUN_0026b2e0; when the room id is 1 the lowest origin is 0 instead of 16 | hard-coded: origin 16..81 | 0x71 | V |
| function at 0x577a4c: 0x577b3c `mov ip,#0x10`, 0x577b44 `mov r2,#0x55`, 0x577b68 and 0x577b88 `cmp #0x10`, 0x577b74 and 0x577b94 `cmp #0x55` | 11 x 11 window (0x79 nodes) | hard-coded: origin 16..85 | 0x75 | V |
| function at 0x7856dc: 0x7857a8 `mov r2,#0x10`, 0x7857b0 `mov ip,#0x50`, 0x7857fc and 0x78581c `cmp #0x50` | a static 16 x 16 window object built at start-up (referenced from the initializer table entry 0x95641c) | hard-coded | 0x70 | V |
| ModuleSummer+0x2f38..+0x2f68 (`cmp #0x10`; +0x2f44 and +0x2f64 `cmp #0x50`) | the same 16 x 16 constructor inlined in a visitor class of that module | hard-coded | 0x70 | V |
| ModuleNpcDt+0x6808, +0x6828 `cmp #0x50` | same, main-street villagers (main street is a different map, probably no change needed) | hard-coded | none (I) | V for the code, I for "no change" |
| ModuleDream+0x9e9c, +0x9ebc `cmp #0x57` | 9 x 9 window in the dream module | hard-coded | 0x77 if dream towns can be big | V |
| function at 0x20a35c (caller FUN_001c0378) | another 16 x 16 node array; no origin limits were seen in it | not checked further | unknown | I |

Note on the limits: one literal is used for both axes, so today the y limit is already looser
than the playable area (origin up to 80 although playable rows end at 79). For the big town a
single value based on the x extent (0x80 minus the window size) keeps the same behaviour.

Other path and wander code:

- FUN_006a7e4c (called from FUN_0026aee4) centres the window at start minus 7 and clamps to the
  limit bytes; FUN_0027ec34 does the same for the villager grid. Generic once the limit bytes are
  right. V.
- Users of the A* engine: FUN_0022c980, FUN_0022cc48, FUN_0022cd50, FUN_0026a7d4, FUN_0027ec34,
  FUN_0027eeac, FUN_0029b88c, FUN_005779a4, FUN_0032cf38, FUN_00342b28, FUN_0062c93c,
  FUN_0069a7dc, FUN_006a7e4c. No size literal was found in them. V (literal scan), I (not every
  one read line by line).
- The outdoor villager AI is in ModuleOutdoor (not in the Ghidra project). Its search callbacks
  (class names from the type info: NpcOutMacroRoadSearchCB at Outdoor+0x5ea08,
  NpcOutAStarSetupCandCB +0x4173c, NpcOutAStarSetupCand6CB +0x5e950,
  NpcOutAStarSetupCandCDBoardCB +0x5ec60, NpcOutAStarForeachCB +0x5e144,
  NpcOutAStarForeachCBWithGoal +0x5ec0c) take tile coordinates as bytes, convert tile to acre
  with FUN_006a6c78 and compare distances; the ones disassembled (+0x5ea08, +0x5eb20, +0x5ec0c)
  contain no map-size literal. V for those three, I for the rest.
- The wander destination picker at Outdoor+0x6fbe0 calls generic helpers (FUN_006fa524,
  FUN_00318944, FUN_00300904, FUN_00307374, FUN_006a5f0c, FUN_007ceb80) and uses only small
  constants (32.0, 1.5, random 8/3/2). No tile bound was found in +0x3dd30..+0x3e400. V for the
  absence in the parts read; the whole 905 KB module was only pattern-scanned (see section 4).
- FUN_006fa524 (finds the first acre of a given kind) iterates the rectangle of map 1. Generic. V.
- A pattern scan of every module for the "clamp to 16 .. N then store byte" shape found only the
  Summer, NpcDt and Dream sites above (V for the scan), which means the outdoor villager class
  reuses the main-executable constructor FUN_0027ef8c (I).

### 2.4 Daily field update: the playable-tile bitmaps (questions 3 and 5)

This is where the daily changes of ground items are decided (the code replaces items on tiles
picked at random from bitmaps of candidate tiles). It is Thumb code. The data model is a set of
bitmaps with one bit per playable tile: word index = ((x - 16) >> 4) + (y - 16) * 5,
bit = x & 15, so 5 u16 per tile row, 64 rows, 320 words = 0x280 bytes, each bitmap followed by a
4-byte count (objects 0x284 bytes apart). What exactly each bitmap stands for (weed spots,
flower spots, free ground ...) was not worked out: I.

| Address | What it bounds | Kind | Needs | V/I |
|---|---|---|---|---|
| FUN_00103a1c (daily update entry): 0x103a76 and 0x103a7c `cmp #0x10`; 0x103a84 `cmp r0,#5`; 0x103a8e `cmp r0,#4` | loop over the save's 5 x 4 acres x 16 x 16 tiles through FUN_002faea4; also calls the snowball refresh FUN_00225bf0 | hard-coded | 7, 6 | V |
| FUN_002faedc: 0x2faf30 `cmp r0,#5`, 0x2faf3a `cmp r0,#4` | "for every playable tile of the save call a callback"; called from 0x103aa0, 0x103abe, 0x106470, 0x106500, 0x1068b8, 0x1068f0, 0x114afc | hard-coded | 7, 6 | V |
| FUN_00314c74: 0x314cc8 `cmp r0,#5`, 0x314cd2 `cmp r0,#4` | "does any playable tile satisfy a callback" (caller 0x114c74) | hard-coded | 7, 6 | V |
| FUN_0069697c: 0x6969f8 `cmp r6,#5`, 0x696a04 `cmp r8,#4` | scan of all playable tiles for item kind 0x95 (caller FUN_0069be6c) | hard-coded | 7, 6 | V |
| FUN_00106400: 0x1064b4 `cmp r4,#5`, 0x1064ba `cmp r5,#4` (and 0x1066de `cmp #4`, 0x1066e2 `cmp #5`) | per-acre daily pass: calls FUN_002ffc8c(map, acre x + 1, acre y + 1) for 5 x 4 acres, and a second loop for the island map | hard-coded | 7, 6 for the town loop | V |
| code at 0x114e42..0x114e6e: 0x114e68 `cmp r4,#5`, 0x114e6e `cmp r5,#4` | the same per-acre loop from another entry (calls FUN_002ffc8c at 0x114e42 and 0x114e5e); start of the function not determined | hard-coded | 7, 6 | V |
| FUN_002ffc8c: 0x2ffd08 `subs r2,#0x10`, 0x2ffd0a `cmp r2,#0x50`, 0x2ffd0e `cmp r1,#0x10`, 0x2ffd12 `cmp r1,#0x50`, 0x2ffd1e `subs r1,#0x50` | builds a 0x280-byte bitmap for one acre; playable-tile test and bitmap index | hard-coded | 0x70, 0x70, row factor 7 | V |
| FUN_002fb9f0 (count bits), FUN_002fba4c (for each bit: 0x2fbaa6 `cmp r0,#0x60`), FUN_002fdd50 (n-th set bit: 0x2fdda0 `cmp r4,#0x60`), FUN_00114e78 (random set bit inside one acre column, step 5 words) | bitmap walkers: 0x140 words, x runs 16..95 then wraps to the next row | hard-coded | 0x2a0 words, wrap at 0x80, step 7 | V |
| FUN_00105a64 | the classifying callback (item, tile in acre, acre x, acre y): word index ((ay*16 + ty)*5 + ax); fills bitmaps at +0x284, +0xa10 and others of its object | hard-coded | row factor 7 | V |
| FUN_00105d9c: 0x105db8 and 0x105ddc `subs #0x50` | bitmap index | hard-coded | row factor 7, bias 0x70 | V |
| FUN_00106da4: 0x106dcc `cmp r2,#0x50`, 0x106dd6 `cmp r0,#0x50`, 0x106de4 `subs r0,#0x50` | 8 neighbours of a tile: playable test and bitmap index | hard-coded | 0x70, 0x70 | V |
| FUN_00115208: 0x115278 `subs r2,#0x50` | 15 offsets around a tile, bitmap index | hard-coded | as above | V |
| FUN_001159bc (0x115a56), FUN_001163a0 (0x11640a), FUN_00116678 (0x1166d8), FUN_002ff0e0 (0x2ff122), FUN_00315110 (0x3151ea), FUN_0031568c (0x31570c): each a `subs rX,#0x50` | bitmap index computations | hard-coded | as above | V |
| FUN_001169f8: 0x116a36 `cmp r3,#0x5f`, 0x116a40 `cmp r3,#0x4f`, 0x116a82 `cmp r0,#0x50` | clamp to the last playable tile and playable test | hard-coded | 0x7f, 0x6f, 0x70 | V |
| FUN_00315b50: 0x315b76 `cmp r3,#0x60`, 0x315b7a `movs r3,#0x5f`, 0x315b7e `cmp r1,#0x50`, 0x315b82 `movs r1,#0x4f`, 0x315bb4 `subs r0,#0x50` | counts marked tiles in the 7 x 7 window around a tile, clamped to 16..95 x 16..79, in four bitmaps (+0xf5c, +0x1464, +0x16e8, +0x1bf0 of the manager object); callers 0x11635c, 0x116630, 0x116320, 0x1165f0 | hard-coded | 0x80, 0x7f, 0x70, 0x6f | V |
| FUN_00110ce8: 0x110d3a `movs r0,#0x50`, 0x110d3c `movs r7,#0x60`, 0x110d3e and 0x110d42 `movs #0x10` | scan of tiles 16..95 x 16..79 (caller 0x30cad4) | hard-coded | 0x70, 0x80 | V |
| Callbacks that clear one bit and decrement the count at +0x280: 0x10446c, 0x105e94, 0x106094, 0x1060ec, 0x114fbc, 0x1150b4, 0x11559c, 0x115764, 0x1157d0, 0x1158b8, 0x115940, 0x115ae8, 0x115c94, 0x115d6c, 0x115e3c, 0x115f30, 0x116064, 0x11615c, 0x116430, 0x1165f0, 0x116630, 0x116778, 0x11697c | they receive a ready-made word index and tile x, y, so they follow the layout but hold no bound of their own; the count offset 0x280 is the bitmap size | layout | count offset 0x540 | V (function level) |
| Other holders of the 0x280 size: 0x100b8c, 0x112d9c, 0x113430, 0x113828, 0x113830, 0x113d14, 0x114088, 0x11a050, 0x11a5f4, 0x2fa2e0, 0x2fbbc4, 0x2fdcf0, 0x2ff3fc, 0x304f24, 0x3050e0, 0x308d4c, 0x30172c | objects or array elements of size 0x280; at least 0x100b8c and 0x113d14 build 4-element arrays that may be per-player data and unrelated | unknown | check each | I |

### 2.5 Small literal loops and "random acre" (question 5)

| Address | What it bounds | Kind | Needs | V/I |
|---|---|---|---|---|
| FUN_005bc010: 0x5bc080 `mov r0,#5` then random, plus 1; 0x5bc090 `mov r0,#4` then random, plus 1; up to 4 tries (0x5bc13c `cmp fp,#4`) | buries a quest item (item kind 0x4e, probably the time capsule: I) in a random playable acre, on a random free tile | hard-coded | 7, 6 | V |
| FUN_005bbe44: 0x5bbe58 `mov r5,#0x60`, 0x5bbe5c `mov r7,#0x50`, 0x5bbe60 and 0x5bbe64 `mov #0x10` | scan 16..95 x 16..79 for that item and remove it (caller FUN_0030802c) | hard-coded | 0x80, 0x70 | V |
| FUN_005bc1fc: 0x5bc28c..0x5bc298 and 0x5bc45c..0x5bc468 (`mov #0x60`, `mov #0x50`, `mov #0x10`, `mov #0x10`) | the same scan, twice | hard-coded | 0x80, 0x70 | V |
| function containing 0x5b9d18: 0x5b9d18 `mov r6,#0x60`, 0x5b9d1c `mov sb,#0x50`, 0x5b9d20 and 0x5b9d24 `mov #0x10` | the same kind of scan for an item that belongs to one villager | hard-coded | 0x80, 0x70 | V |
| FUN_006f9e94: 0x6f9f14 `cmp r4,#7`, 0x6f9f20 `cmp r7,#6` | copies the collision block (0xa00 bytes) of every acre, 7 x 6 literal loop; callers FUN_0027c8f8, 0x30cc0c, FUN_006a6408 | hard-coded | 9, 8 | V |
| FUN_006f9f34: 0x6f9f60 `moveq r7,#1`, 0x6f9f68 `movne r7,#5`, 0x6f9f6c `movne r8,#0xf`, 0x6f9ffc `cmp r5,#6`, 0x6fa090 `cmp r5,#7` | edge collision fix along the sea side: acre column 1 or 5 for rows 0..5, and acre row 1 for columns 0..6 (the same code is inlined at the end of FUN_006f9e94); also called for other maps from 0x704370 | hard-coded | column 7, 8 rows, 9 columns | V |
| FUN_00225bf0 (daily snowball refresh) | iterates the inner acres using the map's own width and height (FUN_007482b8, FUN_0074830c) | generic | nothing | V |
| Random calls with arguments 5, 4 or 0x10 in FUN_00108c44, FUN_0010a4b8, FUN_0010d454, FUN_00114488, FUN_0018d024, FUN_001c0268, FUN_002317ec, FUN_00266784, FUN_0027e9a4, FUN_00296938, FUN_00296d28, FUN_0030d1bc, FUN_003142b8, FUN_004dca80, FUN_0052ab60, FUN_00583778, FUN_00597d28, FUN_005b7048, FUN_005b8840, FUN_005b99b8, FUN_005d0628, FUN_00634928, FUN_0063fe40, FUN_00642e30, FUN_006bd6c0, FUN_00755d6c | the ones whose result could be a position were read (FUN_005b99b8, FUN_004dca80, FUN_006bd6c0): they are probabilities, counts or ids, not acres | not size related | nothing | V for the three named, I for the rest (judged from the matching lines only) |

No fixed array of 20 or 42 per-acre counters (bug or fish density, flower or tree counts for the
town rating) was found. The searches were: decompiles with loops "< 5" and "< 4", or "< 7" and
"< 6", next to acre accessors (all real hits are in the tables above; the rest were false
positives such as FUN_0017cec0, FUN_002ef27c, FUN_006f15c4). The town rating code itself was not
located, so this is the negative result of a search, not a proof. I.

### 2.6 Absolute world coordinates (questions 3 and 4)

| Address | What it bounds | Kind | Needs | V/I |
|---|---|---|---|---|
| FUN_006f8c9c with the 20-float table at 0x85f7a8 (copied at 0x6f8cb0) | play-area limits including the sea, chosen by room type and by the town-layout byte at save + 0x53480: x 192..3072, z 512..2912, or x 512..3392, z 512..2912; more rows for the island and the tour islands. Callers: FUN_002528fc (five sites), FUN_00254648 (fish manager), FUN_0064eec0, FUN_0064f610 (player, swimming), FUN_0068d318, FUN_0070ea84, Outdoor+0x31d50, Outdoor+0x32b74 (the sea otter visitor class) | hard-coded table | village rows: x max 3072 -> 4096 and 3392 -> 4416, z max 2912 -> 3936; other rows unchanged | V |
| Static initializer 0x7906d8..0x790858 | writes tables used by the ambient sound functions FUN_001da37c, FUN_001da698, FUN_001da788: 0x94d558 = (3584, 3072) map size, 0x9841b0 = (1792, 32, 1536) map centre, 0x9841bc = (1024, 32, 1024), 0x984110..0x9841ac = zone tables with values such as (1300,2000), (2284,2000), (900,2100), (2684,2100), (550,2500), (3034,2500), (1200,1200), (2384,1872), (800,900), (2784,2172), (500,500), (3084,2572) | hard-coded, derived from 3584 x 3072 (for example 2384 = 3584 - 1200); the tables are in writable memory, so they can be rewritten after start-up | recompute with 4608 x 4096, centre (2304, 32, 2048) | V for the values and readers, I for the meaning of each zone |
| FUN_006b31f4: literals at 0x6b334c (511.0) and 0x6b3350 (3072.0), compared at 0x6b3214 and 0x6b321c | a sound routine that compares the listener's x with 511 and 3072 and the hour with 7 and 19 | hard-coded | 3072 -> 4096 | V for the compare, I for which sound |
| ModuleVillage+0x12424 (balloon launch): +0x1243c loads 98.0 (literal at +0x124e8), +0x12444 loads 14.0 (literal at +0x124f0), +0x1244c `mov r0,#0x30` | balloon start: x = tile 14 or tile 98 (50/50), z = tile 16 + random(48), with a band of 4 tiles around one object avoided | hard-coded | 98 -> 130, random range 0x30 -> 0x50 | V |
| ModuleVillage balloon update (+0x1b4xx..+0x1b66c, a gap in the Village decompile): +0x1b594 compares x with 32.0, +0x1b5ac with 3552.0 (literal +0x1b678), +0x1b5d0 z with 32.0, +0x1b5e8 with 3040.0 (literal +0x1b67c) | the balloon is deleted when it leaves the map (map size minus 32) | hard-coded | 3552 -> 4576, 3040 -> 4064 | V |
| ModuleOutdoor train building class (type info name AcStrcTrain): +0xc64c 160.0 and +0xc664 3200.0 (start x by direction), +0xc960 3072.0, +0xc96c 782.0, +0xc97c 511.0, +0xc9a0 2798.0 (state changes by x), +0xc9fc 3800.0 (end of run), +0xbfd8 608.0 and +0xbfe4 2976.0 (clamp of x in another state); the same 608 / 2976 pair at Outdoor+0x5e314 and +0x5e318 | the train that crosses the top row of acres | hard-coded | right-hand values plus 1024: 3200 -> 4224, 3072 -> 4096, 2798 -> 3822, 3800 -> 4824, 2976 -> 4000; left-hand values unchanged | V for the literals and compares, I for the role of each threshold |
| Float scan of the main executable for round values 2040..4096 | only the hits already listed (3072.0 at 0x6b3350, 0x790874, 0x85f7b4, 0x85f7e4; 3584.0 at 0x790870; 2912.0 and 3392.0 in the 0x85f7a8 table; 2384 and 2784 in the initializer) plus 2304.0 at 0x20dbbc, 0x306978 and 0x6e46f4, which were not examined | negative result | none | V |

## 3. Data sizes and encodings that would overflow

| Data | Limit today | Big town needs | V/I |
|---|---|---|---|
| Daily-update bitmaps (section 2.4) | 80 x 64 bits = 320 u16 = 0x280 bytes, objects 0x284 apart inside one manager object | 112 x 96 bits = 672 u16 = 0x540 bytes; every offset after the first bitmap moves | V |
| Candidate acre list (FUN_00810aa0) | 20 entries, extra entries dropped silently | 42 | V |
| Building occupancy grids | 4 grids of 0x70 x 0x60 = 0x2a00 bytes, stride 0x70 | 0x90 x 0x80 = 0x4800 bytes, stride 0x90 | V |
| Save item blocks of FUN_002faea4 | 20 acres x 0x400 bytes = 0x5000, index y*5 + x | 42 acres = 0xA800 (save layout: another topic) | V |
| Path search window limits | origin bytes 16..(96 - window) | 16..(128 - window); the fields are bytes, so they fit | V |
| A* cell and path node coordinates | one byte per axis | 143 and 127 fit | V |
| Building record coordinates | u8 x, u8 y | fit | V |
| Tour-map candidate list in FUN_001dbdb4 | 42 entries (tour map, not the town) | unchanged | V |
| Seen in passing, belonging to the map and storage topics: a 112 x 96 bit grid (FUN_005a2624: 0x5a2630 `cmp r1,#0x70`, 0x5a2634 `cmplo r2,#0x60`; FUN_005a2708: 0x5a2714, 0x5a2718; FUN_00753c94 reads x + y*0x70 without a check; also called from ModuleFtr+0x1c774); a 112 x 112 bit grid of 0x620 bytes (FUN_00659674, FUN_0065df50, FUN_00660808, FUN_006608d8, FUN_0067349c, FUN_006b0d98); an 80 x 64 byte grid indexed x + y*0x50 (FUN_004e1204, FUN_004e74d8, FUN_004e9738, FUN_004e9894, FUN_004e9dc8, conversion FUN_004e960c with 0x4e9704 `cmp #0x40` and 0x4e970c `cmplo #0x50`; also FUN_0059666c, FUN_005a0410, FUN_005a0f5c, FUN_002fe054) | as stated | 144 x 128 or 112 x 96 | V for the literals, I for what each grid is |

## 4. What was not settled

Code that was not read, or only sampled:

- ModuleOutdoor (villager AI, all field insects, buildings as actors, sky and view managers) is
  not decompiled. It was scanned for calls into the map helpers, for float constants and for
  compare immediates. Open items in it: Outdoor+0x31c88 (the second caller of FUN_006f8c9c,
  class not identified); the view manager function at Outdoor+0x39bd4 with the constants 528,
  1152, 656, 896, 1728 (they look like view distances; not checked); 2304.0 at +0x1b7f0 and
  +0x4bd28; data values 1200, 1280, 1600, 2000 at +0xdc2b8..+0xdc3dc; the many `cmp #0x60` and
  `cmp #0x5f` sites, which look like room ids.
- Field insects and fish: the managers in the main executable (insects: functions 0x2ac89c,
  0x2accc4, 0x2acb78; fish: 0x254e9c, 0x2554fc, 0x254648, 0x2528fc) hold no map-size literal and
  no per-acre table (V). Read since: the acre is picked at random from the whole map, with fixed
  limits, so a larger town is thinner; see bug_fish_spawns.md.
- Snowballs and snowmen: the daily refresh is generic (section 2.5); the snowball actor is in
  ModuleWinter, which calls the tile get and set helpers at Winter+0x27d0, +0x7780, +0x9150,
  +0x94d4, +0x96f0 and FUN_007482d0 at +0x8464, +0x847c. Not read. I.
- Gulliver, the plaza visitors, Isabelle's event roles and the other special visitors are in
  ModuleRealVillage (tile writes at +0x87dc, +0x95f0). Not read.
- Fireworks: the manager in the main executable (0x2196f4, 0x2199f0) has no size literal (V).
  Where the launch points come from was not found (I).
- Town tree ceremony and tree growth scenes, fishing tourney and bug-off tents, festivals:
  ModuleCeremony, ModulePrologue, ModuleEventDemo, ModuleEventNpc, ModuleFsInsAward. The float
  scan found no absolute map coordinate in them except 544.0 in FsInsAward (+0x21e4, +0x446c),
  which was not examined. Positions most likely come from the plaza and tree building records
  (I). Camera paths were not looked at.
- ModulePrologue+0x46f8..+0x4764 clamps a rectangle of plus or minus 5 tiles around a point to
  x 16..96 and y 16..80 (`cmp #0x60` at +0x4724 and +0x4738, `cmp #0x50` at +0x474c and +0x4760)
  and then iterates it (V for the clamp). This is first-day code; a big town needs 0x80 and 0x70.
- ModuleTrain+0x7914 calls FUN_0075db98 (acre id, x<7, y<6) and holds 592.0 at +0xcb90 and
  +0xe070. Not examined.
- ModuleTour (3072.0 and 2368.0 at +0x3d4c) concerns the tour islands only (I).
- Gem rock, money rock, fallen fruit, lost items, beach bottles, daily fossils and gyroids were
  not individually located. They are expected inside the daily update of section 2.4, but which
  bitmap and which callback belongs to which feature is not known (I).
- The town rating (perfect town) code was not found.
- The functions in the last row of table 2.4 each need a look to tell bitmaps from unrelated
  0x280-byte objects.

Questions only a live test can answer:

1. Do villagers walk into the new acres once the window limits are raised, or does the
   acre-to-acre route step in ModuleOutdoor hold a further limit?
2. With the acre rectangle at (1,1)-(7,6) and a larger list, do new houses appear in all 42
   acres, and does the "at most 4 buildings per acre" rule still leave enough plots?
3. Do weeds, flowers, fossils and buried quest items appear in the new acres after the daily
   update, and is anything next to the bitmaps corrupted after one day change?
4. Balloons: do they cross the whole wider map and get deleted at the far edge?
5. Train: does it stop at the station and run off the far side, and do its sounds switch at the
   right places?
6. Swimming and diving: is the outer sea limit right on the east and south sides for both town
   layouts (the layout byte at save + 0x53480 picks the side of the sea)?
7. Ambient sound (river, waterfall, sea): are the zones in the right places after the tables at
   0x984110..0x9841bc are recomputed?
8. Fish, sea creatures and insects: do they spawn normally in the new acres (expected yes)?

## 5. Villagers' routes, as found when building the 5 x 8 town (2026-12-18)

Seen in play: in the rows a regular town does not have, a following character falls behind and stops turning to
the player. Two things stop at the regular town's last row:

- The long-range route. Each outdoor villager owns a route object (a main executable class, vtable 0x8f0ad0) at
  +0x2d50 of the villager. Layout: +0xba8 width (14), +0xbac height (12), +0xbb0 node count (168), +0xbb4 pointer
  to the nodes, +0xbb8 open list, +0xbc0 result; the 168 nodes of 0x14 bytes sit inside the object at +0xbc4;
  +0x18e4 start and goal tiles; +0x18ec the result again. Node: byte 0 x, byte 1 y, byte 2 the directions the
  cell can be left in (bit 0 x-1, 1 x+1, 2 y-1, 3 y+1, 4..7 the diagonals), byte 3 state (3 = closed for good),
  two floats (cost so far, estimate), parent, next.
- 0x29b8bc (called once, from the villager's set-up in ModuleOutdoor at dump 0xce8f40 through its thunk) fills
  the nodes from the static half-acre grid 0x993334, in order. The search (0x29be8c: tiles to cells with
  0x29bde8, reset 0x7ce860, A* 0x7ce3a8, neighbour step 0x7ce1bc) goes only by the header's width, height and
  node pointer and refuses a start or goal outside them: so a goal in a row past 11 simply fails, and the node
  array can be replaced by a bigger one elsewhere.
- The grid's fill (0x699b9c): a cell of an acre that is not playable gets state 3 and clears the direction bits
  that lead to it in its neighbours (limits 14 and 12 at 0x69a070 / 0x69a084, grid address at 0x69a094); a
  playable cell gets the "leave upwards / downwards" bits when the row beyond is playable too, as
  `row - 3 < 6` (0x699f74), and the sideways ones as `column - 3 < 8` (0x699f68).
- The short-range windows: as section 2.3. The static 16 x 16 one is at 0x993484 (limit bytes at +2..+5), made at
  start-up by the initializer at 0x7856dc.
