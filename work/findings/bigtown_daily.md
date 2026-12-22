# Big town: the daily ground update, the town rating and the grass wear

Static research only (Thumb and ARM disassembly, own decompiles). Nothing here was tried in a running game.
Game: Welcome amiibo, USA, `code.bin` base 0x100000. **V** = read in the code, **I** = inferred. (T) = Thumb function.
"B" = the save object (0x2fb328); "ctx" = the 0x58ac byte work block. Town sizes are PLAYABLE acres (stock 5x4).

## 0. Verdict

Running the game's own update once per 5x4 window works, if the part that is run per window is **0x104b58 (T)** and
not the whole daily update. Everything else is run once, with its acre loops widened.

- 0x104b58 is the whole town ground update and nothing else. It is called once, at 0x10667c. (V)
- All bitmaps live in ctx, which it allocates and frees itself, so no bitmap state survives from window to window. (V)
- A bigger bitmap in place is not practical: ctx holds ~35 bitmaps at fixed offsets, the stride 5 is worked out
  inline in about 60 small functions. The alternative is a native rewrite of those functions; more work, no seams. (V)
- What needs care: the rim tests (section 4.3), tiles next to a window edge (4.4), the seeds (4.5), and the things
  the town has a fixed number of (4.6).

Windows (origin in playable acres, ox, oy; acres past the town simply do not exist for the update):

| town | windows |
|---|---|
| 4x4 | (0,0) |
| 7x6 | (0,0) (5,0) (0,4) (5,4) |
| 5x8 | (0,0) (0,4) |
| 9x8 | (0,0) (5,0) (0,4) (5,4) |

## 1. Call tree

- **0x114d00 (T)** (r0 = mode) is the daily entry. Callers: 0x5cc64c (mode 0), 0x611468 (mode 0; I: the day change of
  the running game) and 0x116cf8 (mode 1), which the save fix-ups 0x5cc968, 0x5cca58, 0x5ccaa0, 0x5ccc64, 0x5ccd78,
  0x5ccf54, 0x5cd014, 0x5cd508 use. (V)
- days = whole days between the date at B+0x621b2 and now (0x2fd4b4); first = 1 when there is no old date. Missed days
  are ONE call with days = n, not n calls; the code inside counts at most 30 days. (V)
- Order: 0x107538, **0x103e38** (no tiles), **0x106400** (called at 0x114da0), **0x103a1c** (called at 0x114dac),
  0x1083fc, then the new date is stored. The three take (mode, days, now*, last*, [sp] first). (V)
- 0x106400 and 0x103e38 write once-per-day state: weather flags B+0x621b2+0x18 (bit 2 "rain" is moved to bit 4 "rained
  yesterday" and cleared), the day counter, the "already done this year" years of the players. A second run on the same
  day would lose "rained yesterday". So the whole daily update must NOT be repeated. (V)
- Static block 0x952b9c: +1 the current room id (1 town, 0x1e island), +4 number of beach acres, +8 the work heap.
  Shell bitmap: static 0xa14898. (V)
- **0x104b58 (T)**: r0 days, r1 now*, r2 last*, r3 first. Works on the current map with room id 0x952b9c+1.

Other entry points with the same bitmap: 0x117784 (hour change) -> 0x114e10 (T): one shell in a random beach acre. (V)

## 2. The bitmap and the point

- Grid: 64 rows of five u16 = 0x280 bytes, then an s32 count at +0x280 (stride 0x284). Word = (y-16)*5 + ((x-16)>>4),
  bit = x & 15; x 16..95, y 16..79 are map tiles. (V)
- Callbacks get a "point": [0] word index, [1] bit number, [2] x, [3] y (map tiles), +0x10 the u16 mask. **The bitmap is
  only reached through [0] and the mask, the map and the terrain only through [2] and [3].** So the point can stay in
  window coordinates and only the accessors of section 3 translate. (V)

ctx (V for the offsets, names from the item kinds tested):
+0x44 rocks, +0x2c8 rocks that can take a reward, +0x54c blocked ground, +0x7d0 oak / +0xa54 cedar / +0xcd8 palm / +0xf5c
bush saplings, +0x11e0 bamboo shoots, +0x1464 all saplings, +0x16e8 grown trees, +0x196c oak and cedar, +0x1bf0 bushes,
+0x1e74 stumps, +0x20f8 special stumps, +0x237c plain trees, +0x2600 cedars, +0x2884 lit cedars, +0x2b08 fruit trees,
+0x2d8c growing, +0x3010 bamboo, +0x3294 just sprouted, +0x3518 dead saplings, +0x379c watered or new flowers, +0x3a20 dry
flowers, +0x3ca4 wilted, +0x3f28 wilted but watered, +0x41ac flowers able to breed, +0x4430 dandelions, +0x46b4 puffs,
+0x4938 **empty tiles**, +0x4bbc buried fertilizer, +0x4e40 special fertilizer, +0x50c4 / +0x5348 / +0x55cc scratch.
Counters: +0x5850 item id to place, +0x5854 buried fossils, +0x5858 / +0x585c mushrooms, +0x5860 buried items of category
0x41 (I: pitfall seeds), +0x5864 furniture trees, +0x5868 Jacob's ladders, +0x586c days, +0x587c[5] "this column has a
beehive tree", +0x5881[ax*4+ay] beach acre, +0x5895[ax*4+ay] "this acre has a bell tree", +0x58a9 rained yesterday,
+0x58aa a rafflesia exists, +0x58ab a gem rock exists.

## 3. Accessors to translate while a window is active

Add (ox, oy) acres or (ox*16, oy*16) tiles. "Outside" = outside the 5x4 window or outside the town.

| hook | arguments | coordinates | while a window is active |
|---|---|---|---|
| 0x2faea4 | block, ax, ay | playable acres from 0 | outside: 0 (every iterator skips such an acre), else + (ox, oy) |
| 0x2feb00 | map, x, y, layer | map tiles from 16 | x outside 16..95 or y outside 16..79: 0, else + (ox*16, oy*16) |
| 0x2fc994 | map, item*, x, y, layer on the stack | map tiles | outside: do nothing, else + the same |
| 0x6c5ad8 | ax, ay, tx, ty, room on the stack | **MAP** acres (playable + 1) | + (ox, oy) |
| 0x2ffc18 | ax, ay, room | **MAP** acres | outside the town: "no beach", else + (ox, oy) |
| 0x748058 | list, i; returns a pointer to two bytes x, y | map tiles | return a copy minus (ox*16, oy*16), 0 if that is negative |

- 0x6c5ad8 is the bottom of every terrain question the update asks: 0x2fca6c, 0x315788, 0x2fe6b8, 0x2ff160, 0x300a74,
  0x300298, 0x6c5744. One hook there covers all of them; do not translate in the callers as well. (V)
- 0x2fcc14 takes the acre pointer and needs nothing. (V)
- These six are shared with the rest of the game. Make them act only between the start and end of the hooked 0x104b58,
  only on the thread that runs it, and only when 0x952b9c+1 is 1 (the island run uses 0x1e).
- 0x2faea4 must return 0 for ax >= 5 or ay >= 4 **while a window is active**, also where the town goes on: the
  iterators may have wider loops by then, and 0x2fd648 would write past its bitmap.
- 0x748058's caller (0x1057be) ignores points outside 16..95 / 16..79 itself; it also uses the tiles x-1 and y-1. (V)

## 4. 0x104b58 in detail

### 4.1 The steps, in order

Each step is seeded by 0x2fd844(last date*, constant). "Scales" = the amount follows the area, so once per window is right.

| step | where | what | per window? |
|---|---|---|---|
| 1 | 0x2fd11c, cb 0x104561 at 0x104cb4 | beach acres, then every tile is sorted into the bitmaps. Side effects: **trees on the rim are deleted**, some markers cleared, rafflesia turned to its wilting form unless the town status is 4, watered wilted flowers revived | yes |
| 2 | 0x1154b5, 0x115841 | filters: placeable ground; hides the tiles behind trees | yes |
| 3 | seed 0x223a, 0x2fd8d0 (T) at 0x104d68 (not when first) | saplings live or die, grow (max 4 stages), fruit, fertilizer, bamboo | yes |
| 4 | seed 0x224a, cb 0x115765 at 0x104e00 | status perfect: chance 50/(n+1) % of a Jacob's ladder | **town total** |
| 5 | seeds 0x223b+i, 0x223c, 0x223d | per 7 days: wilting 0x115149, removal of wilted 0x114f91, five breeding tries 0x1155f1 (0x104ecc), one new flower a day 0x116065 (0x105016) | scales |
| 6 | 0x105094 | "weeds were cleared" flag: deletes all weeds, clears the flag, letters to the players | **first window only takes it, see 4.6** |
| 7 | seed 0x223e, cb 0x115ae9 (0x10514e, 0x10516c) | two weeds a day (10 % a day with the ordinance) | scales |
| 8 | seed 0x223f, cb 0x115f31 (0x1051b6) | clovers, 50 % per day of the season | scales |
| 9 | seed 0x2244, cb 0x11559d (0x1051e0) | buried fossils, filled up to 4 | **town total** |
| 10 | seed 0x2246, cb 0x11559d (0x105208) | one 0x209f if none (I: pitfall seed) | **town total** |
| 11 | seed 0x2247, cb 0x11615d (0x105226) | 3 gyroids if it rained yesterday | **town total** |
| 12 | seed 0x2243, 0x1154dd, cb 0x1150b5 (0x10524c) | all rocks are reset; 4 random rocks get the reward roles 0..3 | reset: yes; roles: **town total** |
| 13 | seed 0x2241, cb 0x115e3d | Dec 15 to Jan 3: 3 lit cedars per acre, acre rows 0 and 1 only | yes (4.3) |
| 14 | seed 0x2242, cb 0x1158b9, 0x115941 (0x1054a8), 0x115d6d | one beehive tree per acre column; furniture trees filled up to 2; one bell tree per acre | scales; furniture trees **town total** |
| 15 | seed 0x2240, cb 0x11697d (0x10560a) | a rafflesia if status is 4 and there is none | **town total** |
| 16 | seed 0x2249, cb 0x115c95 (0x105670), 0x1157d1 (0x1056ea), 0x114fbd (0x105700) | mushrooms: 21 % at a special stump; in November up to 5 | **town total** |
| 17 | seed 0x2245, cb 0x116779 (0x105790), 0x115f8d (0x10584a) | dandelions; tiles where a puff was blown, then the list is cleared by 0x302ddc -> 0x52ab34 at 0x1058d8 | scales; the clear **after the last window** |
| 18 | seed 0x2248, cb 0x1169f9 (0x105924) | a gem rock if there is none | **town total** |
| 19 | 0x114f91 at 0x105930 | used fertilizer removed, heap freed | yes |

### 4.2 What a window cannot see

Density 7x7 (0x315b50, 0x106da4) is bounded, so a tree near a seam sees fewer neighbours and is a little more likely to
grow. Clusters that cross a seam are counted per side. Adjacency rules use x&3 and y&1; window origins are multiples of
16, so they keep their phase. (V)

### 4.3 Rim tests: 48 compares

Trees and placements test "x is 16 or 95, y is 16 or 79" with `cmp #0x10 / #0x5f / #0x4f` and beq / bne only. Without a
change, **the trees along every inner window edge are deleted every day** (0x104754 block). (V)

Order in each block: x first, x last, y first, y last.

- 0x104754, 0x104758, 0x10475c, 0x104760 (step 1: deletes)
- 0x105e40, 0x105e44, 0x105e4a, 0x105e4e
- 0x105ffe, 0x106002, 0x106006, 0x10600a
- 0x115a9a, 0x115aa0, 0x115aa6, 0x115aaa
- 0x115b9e, 0x115ba6, 0x115bac, 0x115bb0
- 0x116208, 0x11620c, 0x116212, 0x116216
- 0x116268, 0x11626c, 0x116272, 0x116276
- 0x116554, 0x116558, 0x11655e, 0x116562
- 0x116860, 0x116864, 0x11686a, 0x11686e
- 0x116a30, 0x116a36, 0x116a3c, 0x116a40
- 0x116b08, 0x116b10, 0x116b16, 0x116b1a
- 0x116b2a, 0x116b32, 0x116b38, 0x116b3c

New values: first = 16 - origin*16; last = 15 + size*16 - origin*16 (origin and size of that axis, in acres). Only the
town's own rim can then match; a value outside 16..95 never does. Compare as 32-bit numbers. On the island: stock values.

Other compares of the same kind, not rim tests:
- 0x116568 `cmp r2,#0xa0`: cedars take only in the north half (word index). New: (rows/2 - oy)*0x50, limited to 0..0x140.
- 0x105458 `cmp r0,#2`: lit cedars in the two northern acre rows. New: rows/2 - oy, limited to 0..4.
- 0x1168e4 / 0x11692e: keep x inside the bitmap. Leave.

### 4.4 Functions that touch tiles outside the window

| function | problem | fix |
|---|---|---|
| 0x2ff0e0 (T) any of 8 neighbours (r0 predicate, r1 ctx, r2 point) | no bounds, relies on the rim tests (15 call sites) | replace: skip neighbours outside 16..95 / 16..79 |
| 0x31568c (T) flood fill | no bounds | outside counts as "no" |
| 0x315110 (T) breeding places, 0x115208 (T) bamboo | no bounds, but ask 0x2feb00 first | safe once 0x2feb00 gives 0 outside |
| 0x1168b8 (T) neighbours of a stump | writes row y+1; at y = 79 that is past the bitmap, inside ctx | skip at y = 79 |

**0x2ff0e0 and 0x31568c are required**: after 4.3, a tile on an inner edge reaches them, and they would read or write the
next word row or another bitmap. The cost of "outside = no" is that a seam tile can get a tree or a flower next to
something solid across the seam, and flowers do not breed across it. To avoid a permanent seam, shift the windows every
other day (for nine columns: origins 0, 5 and -1, 4; acres outside the town do not exist, see section 3). (I)

### 4.5 Seeds

0x2fd844 (ARM; r0 date*, r1 constant): seed = year*365 + day + month + 31 + constant + two values of the save. The same in
every window, so the windows would get the same pattern. Hook it and add a window number times, say, 0x1000 to r1; the low
three bits (used for a warm-up count) stay. Window 0 adds 0, which keeps a stock town as it was. (V)

### 4.6 Things the town has a fixed number of

The counts come from step 1 of the same window, so every window would fill up its own share.

1. Count the town once before the first window (native loop over all acres): fossils, 0x41 items, furniture trees,
   mushrooms, ladders, rafflesia, gem rock.
2. After step 1 (hook the call at 0x104cb4, or the return of 0x2fd648 when its r0 is 0x104561) write the town's numbers
   into ctx: +0x5854, +0x5858, +0x585c, +0x5860, +0x5864, +0x5868, +0x58aa, +0x58ab.
3. Choose one random window for these steps. In the others write "full" values: fossils 4, +0x5860 1, furniture trees 2,
   mushrooms +0x5858 5 and +0x585c 1, +0x58aa 1, +0x58ab 1.
4. By callback in 0x2fdcf0 (T; r0 bitmap, r1 callback, r2 ctx, r3 count): return at once for 0x115765 (ladder), 0x11615d
   (gyroids), 0x115c95 / 0x1157d1 / 0x114fbd (mushrooms) in the windows not chosen.
5. 0x1150b5 (reward rocks): skip in all windows. After the last one choose 4 of the town's rocks and give them roles 0..3
   (flags = (flags & 0xc000) | 0x800 | role), leaving out rocks with flag 0x400 or 0x200.
6. "Weeds cleared" (bit 4 of byte B+0x6214f+0xb): the first window clears it, so the others keep their weeds. Read the bit
   before the first window; if set, delete the weeds of the whole town natively, or set it again before each window and
   send the letters once.
7. 0x52ab34: do nothing until the last window.

Better spread than one window: share out the fossils (one random window for each).
**Decision:** keep the stock totals (as above), or scale them by the area (9x8 is 3.6 times stock).

## 5. What runs once, and the loops to widen

Same totals as the stock game; only the acre loops need the town's size (`cmp #5` columns / `cmp #4` rows).

| function | columns | rows | used for |
|---|---|---|---|
| 0x2faedc (T) every tile | 0x2faf30 | 0x2faf3a | holes, weeds, event clean-up, "watered" reset, weed counts; 13 callers |
| 0x2fd648 (T) every tile + bitmap | 0x2fd6a4 | 0x2fd6ae | **leave at 5x4** (fills a bitmap). Outside the windows: 0x1065f0, 0x11499e, 0x114ae6 |
| 0x314c74 (T) does any tile ... | 0x314cc8 | 0x314cd2 | 5 callers |
| 0x103a1c (T) inline loop | 0x103a84 | 0x103a8e | removes one rafflesia |
| 0x106400 (T) inline loop | 0x1064b4 | 0x1064ba | shells on every beach acre |
| 0x114e10 (T) inline loop | 0x114e68 | 0x114e6e | one shell an hour |
| 0x2faf8c (T) rating | 0x2fb07e | 0x2fb088 | section 7 |

All use 0x2faea4 (or 0x3fe3cc in the rating) and see the mod's acres once the loops are wider. (V)

- **Shells, 0x2ffc8c (T)** (r0 room, r1 ax, r2 ay in MAP acres): builds a bitmap of its own for one acre. Run it with that
  acre as the window: origin (ax-1, ay-1), r1 = r2 = 1. Its callback 0x10446c also places the visible shell
  (0x3026a4, 0x3026b0) with x, y of the point: those two need the town's coordinates. Both callers (0x106400, 0x114e10).
- **Event 10 in 0x106400 (I: Bunny Day)**: block with its own bitmaps (call 0x1065f0; callbacks 0x1060ed, 0x105e95, 0x106095):
  15 eggs, 10 egg trees, 10 egg rocks per town. Run it in one random window, with the rim tests of 4.3. The clean-up
  afterwards (0x1068b8) is a plain loop.
- Not read in detail: 0x11499e and 0x114ae6 (also 0x2fd648). They fill 5x4 bitmaps and see only the first 5x4 acres.
- 0x103a1c else: villagers, shops, letters, turnips and so on: once, no tiles. It calls the rating at 0x103ace / 0x103af2
  and the grass at 0x103afc, after the windows have finished.

## 6. Other 80 x 64 places

| place | what | sites | fix |
|---|---|---|---|
| 0x110ce8 (T), from 0x30cad4 | visitor scheduler: "is there a free tile" | 0x110d3a `#0x50`, 0x110d3c `#0x60` | can stay |
| 0x2faedc, 0x314c74 | section 5 | | loops |
| 0x69697c, from 0x69c6a4 | is there an item of category 0x95 in town | 0x6969f8 `#5`, 0x696a04 `#4` | loops |
| 0x5bc010, via 0x306c74 from 0x10cc68 | a villager's item (category 0x4e) is buried in a random acre | 0x5bc080 `#5`, 0x5bc090 `#4` | loops; else the item is always in the first 5x4 acres |
| 0x5bbe44, from 0x1bb800 (T), 0x30818c | finds and removes it | 0x5bbe58 `#0x60`, 0x5bbe5c `#0x50` | **must match 0x5bc010** |
| 0x5bc1fc, via 0x307108 from 0x10d9b0 | daily expiry of it | two scans, from 0x5bc28c and 0x5bc45c | the same |
| 0x5b9cc8, from 0x5ba350, 0x5ba5b4, 0x1b9684 (T) | finds a given villager's buried item | 0x5b9d18 `#0x60`, 0x5b9d1c `#0x50` | loops |

All are plain loops without a bitmap. The tile ends are exclusive: 16 + columns*16 and 16 + rows*16. (V)

## 7. Town rating

**0x2faf8c (T)**, out = 0xa14b1c; callers 0x103ace, 0x103af2, 0x10443c, 0x114804, 0x114b2c. (V)

- Counts weeds, trash, dropped items (not shells, fruit, mushrooms), rafflesia, trees, flowers over the acres. It reads
  acres with 0x3fe3cc **without a null check**: the loop must not go past the town (matters for 4x4).
- Clean: 100, less (n - 10) for weeds above 10, the same for items, less 3 per piece of trash, less 10 per rafflesia.
- Nature: 100, less (110 - trees) below 110, less (trees - 200) above 200; plus (flowers - 50), at most 25; plus public
  works. Development: 100 plus public works.
- Grades: 100 and more 0, 95 and more 1, 80 and more 2, else 3. Out: +0 status (0 perfect .. 4 worst), +1..+3 the grades,
  +4 trees too few (1) / too many (2), +8 clean, +0xc development, +0x10 nature.
- The numbers are for 20 acres. In a 9x8 town 200 trees are sparse, and 10 weeds much stricter. Suggested: multiply each
  count by 20 / (columns*rows) before the formulas, or scale the limits (trees 0x2fb0e8, 0x2fb0fc; flowers 0x2fb10c,
  0x2fb110). **Decision.**

## 8. Grass wear

### 8.1 Data (V)

- Buffer: 0x4000 bytes, 128 x 128, one byte per tile, from 0x613758 (town block +0x6480); kept at map +0x28. Coordinates are
  **whole-map tiles**, border acres included.
- Layout (0x757aa0: r0 = {pointer, width, height}, r1 x, r2 y): 8x8 blocks, Morton order inside (table 0x8574c8), block =
  ((y>>3) mod (height>>3)) * (width>>3) + ((x>>3) mod (width>>3)). Both axes **wrap**: today x = 128 lands on x = 0.
- Read 0x317eac, write 0x6a2c2c (through 0x30ca20). Descriptors of 0x80 x 0x80 are made at 0x1183ac (T), 0x6c8884 (wear
  under a tile), 0x6f8f44 (new town), 0x6f999c and 0x6fac5c (limits after building), and in the Outdoor module (8.3).
- Other users of 0x757aa0 (0x1a7760, 0x1c4bc8, 0x1c4bf4, 0x70d904) are other textures.
- 0x4000 also at 0x581070, 0x581318, 0x6138a4 (buffers of maps without a save).

### 8.2 The daily change (V)

0x1182b0 (T), called at 0x103afc; only 0x1182bc..0x1184e6 is grass, the rest of the function runs once and stays. For every tile:
- change = +20 in the season tested by 0x168c94 (I: snow); else by the steps on the tile against the town's median: more
  -5, equal +5, fewer +8. Then + 8 for each further day.
- limited to 0 .. the acre's mask (GrassBaldness.bcres, a 7x6 table on the stack), then to the ground's maximum (0x5cdfd0).
- afterwards the steps are cleared (0x6136a8, loops 0x1184c4 / 0x1184ca).

5x4 and 7x6 sizes: table stride 0x1c at 0x11832e and 0x1183e4, loops 0x118374 `#7` and 0x11837e `#6`, limits 0x1183d8 and
0x1183de, tile loops 0x1184a0 `#5` and 0x1184a6 `#4`. Median 0x4dc8a8 (called at 0x1183a0): 0x1400 values, middle elements
0x9ff / 0xa01, loops 0x4dc964 / 0x4dc970 and 0x4dca38 / 0x4dca44.

Recommended: a native replacement of 0x1182bc..0x1184e6 with the median. The stack table cannot grow in place. No windows:
the median is the town's.

### 8.3 Drawing (V for the code, I for the units)

Outdoor module, function 0xccbed0 "create acre" (file offset = address - 0xc88000):
- 0xccc82c takes the wear buffer, 0xccc840 calls 0x4f2398 (texture, data, **width r2, height r3**) with 0x80 x 0x80 (0xccc838,
  0xccc830; r2 is copied from r3): **the buffer is the GPU texture**, no copy.
- The m_grass material's texture transform: shift (-16*ax, 16*(ay+1) - 128) from the literals at 0xcccbf4..0xcccbfc, scale
  times 1/8 (literal 0xcccc00; multiplied at 0xccc940 for x and 0xccc944 for y). I: the shift is in tiles, before the scale.
- The same function writes wear under some buildings (0x6a2c58 with 0x80, then 0x317eac / 0x6a2c2c).

### 8.4 A wider town

A texture needs powers of two: **256 x 128 = 0x8000 bytes**.
- Width: 176 map tiles (nine columns) fit 256. Set width 256 in the texture call (r2 only), x scale 1/16 instead of 1/8 (0xccc940 only).
- Height: playable rows 16..143 are 128 rows, which is exactly one wrap. Keep 128 and the y scale. The border rows 0..15
  then share with rows 128..143, and 144..159 with 16..31: **writers must leave out the border acres** in a town of eight
  rows (new-town stamp 0x6f8f18, 0x6fac2c, the module's own writes).
- CPU: hook 0x757aa0; if the descriptor's pointer is the mod's buffer, use width 256. Covers all readers and writers.
- Only nine playable columns need it: up to eight (x 16..143) are 128 distinct columns and the stock width is enough if
  writers leave out the border acres. Existing wear has to be re-laid when the width changes.

## 9. Step counts and the "stepped on" bits

- Steps per tile (what the grass uses): 0x6a5f50 adds 1 (max 255) through 0x6136a8; read by 0x75db6c; cleared by the daily
  grass. Per acre, through accessors; no size problem apart from the loops in 8.2. (V)
- "Stepped on" bits are something else: three static 112 x 112 bitmaps (0x620 bytes + a dirty byte) at 0xaadaf4, 0xaae115,
  0xaae736; not saved, not part of the daily update. Bounds `cmp #0x3100` at 0x1eca28, 0x1eca48, 0x1eca64, 0x5945e8, 0x656284,
  0x6563d4, 0x6596c4, 0x659704, 0x65dfc4, 0x65e008, 0x660864, 0x6608a4, 0x660920, 0x660960, 0x673514, 0x6b0e54, 0x6b0e90,
  0x6b0eac. A tile past 112 is ignored: insects there do not notice the player (I). Harmless; can stay.

## 10. Order of work

1. Widen the once-only loops (section 5, section 6) and the rating; native grass update. Useful without the windows.
2. Window hooks of section 3, 0x2ff0e0, 0x31568c, 0x1168b8, the 48 compares, 0x116568, 0x105458, the seed.
3. Hook 0x104b58: not the town room, or a stock 5x4 town: run it as it is. Else once per window, with 4.6 around it.
4. Shells (0x2ffc8c) and the event block.
5. Grass texture width for nine columns.

Check first in a test: trees on tiles x = 95, 96 and y = 79, 80 are still there after a day change.

## 11. Open

- 0x11499e, 0x114ae6: what their bitmaps are for.
- The units of the m_grass texture shift (8.3): needs a look in the game.
- The save fix-ups that run the daily update with mode 1 were not read one by one.

## 12. Built (2026-12-19, native/port_bigtown.cpp "the daily update")

As section 10, with these differences and answers:
- 0x748058 is only reached through its thunk 0x302dd8: that is where the hook goes. Thumb functions are hooked at their
  first instruction.
- 0x952b9d is not yet 1 when 0x104b58 starts (the shells before it leave the island's 0x1e there): do not test it there.
- "Weeds cleared": the one call of 0x2faedc inside 0x104b58 runs with no window, so the first window takes all weeds.
- Reward rocks: each window's rock bitmap is noted; in the last window 0x1150b5 runs for 4 of them in town tiles.
- Amounts that follow the area (weeds, clovers, dandelions, the new flower, the stump mushroom) are scaled by the window's
  acres / 20: windows differ in size (7 x 6: 20, 8, 10 and 4 acres).
- Windows on odd days start at size - 5n (9 columns: -1, 4), or at half a window before the town when it divides evenly.
- Grass: the game's own loop runs over more acres; only its table of masks (store 0x118376, load 0x1183f0) is replaced.
- 0x11499e (callback 0x105fcd) and 0x114ae6 (0x10617d) fill no bitmap: their loops can cover the whole town. 0x105fcd has
  rim tests too (0x105ffe ...).
- Plant kind 0x11 is the Jacob's ladder.
- Rating: weeds, dropped items, trees and flowers are scaled by 20 / acres; trash and rafflesias are not.
- Checked without playing: 46 missed days in a 9 x 8 town change every acre, trees at the window edges stay, and the stock
  acres lose the same flowers as with the game's own update.

- Fossils: a town larger than the regular one gets 5 a day (a window is never given more than 4, the number the game fills
  it up to); the other fixed amounts stay the game's.
