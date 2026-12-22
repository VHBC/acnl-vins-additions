# bigtown_width: what a wider extra big town needs (9 x 8 playable acres, 11 x 10 with the border)

Survey for the width direction, 2026-12-18. The row direction is built (port_bigtown.cpp, the bt_* blocks of
hooks.txt; see bigtown_world.md, bigtown_generator.md, bigtown_actors.md, bigtown_ui.md, bigtown_save.md). This file
lists, per area, every site that holds the number of columns, and how to handle it in the style of the rows.

Target: 11 acre columns (0..10), playable columns 1..9, tiles x 0..175 (playable 16..159), world x 0..5632,
22 half-acre columns. Rows stay as built (10 acre rows, 8 playable).

Marks: V = read in the code for this survey (main executable at base 0x100000, module dumps). I = inferred.
"as rows" = the row twin of the site is already hooked. Addresses in ModuleOutdoor are dump addresses (dump at
0xc88000); the hook offset is the dump address - 0xc88180. ModuleTrain sites are given as hook offsets (+0x...;
dump address = offset + 0x2000180). ModuleVillage addresses are dump addresses (dump at 0xd00000).

Proposed new sizes for the generic size hook (it takes ARM cmp / mov / add / sub with any condition and Thumb
cmp / movs): `bt_cols` 7 -> 11, `bt_cols_in` 5 -> 9, `bt_cols_in1` 6 -> 10, `bt_xin` 0x50 -> 0x90,
`bt_out_cols` 7 -> 11, `bt_out_stride` 0x93 -> 0xE7, `bt_half_cols` 0xE -> 22, `bt_half_in_x` 8 -> 16,
`bt_map_cols` 5 -> 9, `bt_map_corner` 4 -> 8. All of them live only for a save whose town is wide, like the rows.

## 1. The map object, the town block and their accessors

### 1.1 What is generic already

| what | why nothing is needed | |
|---|---|---|
| The map object (`FUN_00201fa0` -> `FUN_005814d0(map, heap, w, h)`): acre rectangle at map+0, tile rectangle at map+0x10, acre array w*h*0xC, collision blocks w*h*0xA1C | sized from its arguments; every reader goes through the map's own bounds (`FUN_00317148`, `FUN_0075291c`, the iterators `FUN_0074824c` / `FUN_00748284` / `FUN_007481ec`) | V (bigtown_world.md 2.1, 2.3; not read again) |
| Position -> acre / tile (`FUN_00307374`, `FUN_003171b4`, `FUN_006a69ec`, `FUN_006a6ec0`) | shifts only | V (same) |
| The acre model's place: `FUN_004dcc80` x = acre x * 512; the drum rolls z only | x is flat: nothing shares a place across columns | V (same) |
| Coordinates kept in bytes: building records, path nodes, route nodes | 175 and 21 fit a byte | V (bigtown_save.md 3, bigtown_actors.md 3) |

### 1.2 Accessor hooks that already see (acre x, acre y) or (tile x, tile y)

All are function hooks in port_bigtown.cpp; the column limits are constants of our own code (`COLS`, `COLS_IN`),
so extra columns only need storage and a live column count. V (read in the source).

| hook | game function | arguments | what changes for columns |
|---|---|---|---|
| Ids | `FUN_0075db98`, `FUN_00613734` (block, ax, ay) | acre | ids table 10 x 11 in mod memory (now 10 x 7); bound `ax < cols` |
| Items | `FUN_002faea4`, `FUN_0075db38` (thunk 0x3fe3cc), `FUN_00613684` | playable acre | the save keeps the acres (0..4, 0..3); every other playable acre (52 of 72) in mod memory. The test is now "row >= 4 and column < 5": it becomes "outside the save's 5 x 4" |
| Steps | `FUN_006136a8`, `FUN_0075db6c` | playable acre | same split as Items |
| InMap, InPlay1, InPlay, InTiles | `FUN_006136d4`, `FUN_006136e8`, `FUN_00613704`, `FUN_00613718` | acre / tile | bounds from the live column count (InTiles: 16 .. 16 + 16 * playable columns) |
| Grass | `FUN_00613758` | - | see 3.8 |
| Init, Link | `FUN_006137d8`, `FUN_006a6408` | - | clear the bigger storage; the map's right edge is set with its bottom edge (map+8 in the acre rectangle, map+0x18 in the tile rectangle, as map+0xc / +0x1c now) |

No other code computes the town block's offsets inline (bigtown_save.md 2a: ARM text and Thumb literals scanned). V
(that scan), not repeated.

### 1.3 Sites with the column count as a number

| address | instruction | stock | what it bounds | handling | |
|---|---|---|---|---|---|
| 0x6a68c0 (`FUN_006a6840`) | `mov r1,#7` | 7 | width of the village map when it is made (next to `mov r2,#6` at 0x6a68bc, which the row hook replaces) | new at-site: 11, always (as rows: made with room, then told its size at 0x6a68cc) | V |
| 0x6a6474 (`FUN_006a6408`) | `cmp r4,#7` | 7 | copy of the acre ids into the map | `bt_cols` (as rows 0x6a6480) | V |
| 0x6a64e8 (same) | `cmp r4,#5` | 5 | layer-0 pointers of the playable acres | `bt_cols_in` (as rows 0x6a64f4) | V |
| 0x27ca78 (`FUN_0027c8f8`) | `cmp r4,#7` | 7 | the same copy in the new-town builder | `bt_cols` (as rows 0x27ca84) | V |
| 0x27caec (same) | `cmp r4,#5` | 5 | layer pointers | `bt_cols_in` (as rows 0x27caf8) | V |
| 0x27cbd8, 0x27cc8c (same) | `cmp r8,#6`, `cmp r7,#6` | 6 | fixed items and fixed buildings per playable acre, map columns 1..5 | `bt_cols_in1` (the row twins 0x27cbe4, 0x27cc98 are `cmp #5`) | V (instructions), I (that the `#6` ones are x: by elimination, the `#5` ones are hooked as rows and work) |
| 0x6f9f14 (`FUN_006f9e94`) | `cmp r4,#7` | 7 | collision copy of every acre | `bt_cols` (as rows 0x6f9f20) | V |
| 0x242434 (`FUN_0024220c`) | `cmp r4,#7` | 7 | second collision copy | `bt_cols` (as rows 0x242440) | V |
| 0x6f9f68 (`FUN_006f9f34`) | `movne r7,#5` | 5 | the playable column at the east edge whose tile 15 gets the edge attributes (the other case, 0x6f9f60 `moveq r7,#1`, is the west edge) | `bt_cols_in` (a mov) | V |
| 0x6fa090 (same) | `cmp r5,#7` | 7 | the north row's loop over all columns | `bt_cols` | V |
| 0x6a7084 (`FUN_006a6f50`) | `cmp r0,#7` | 7 | scan for the cliff's "_A" acre (id 0x9B / 0xA5, picked by the sea-side byte) that gives the rectangle 0x9b4acc | `bt_cols` (as rows 0x6a7098). Needed: with the sea on the left that acre is in column 10 | V |
| 0x6f9d90, 0x6f950c, 0x6fa494, 0x6f97a4, 0x6f981c | `cmp r4,#7` | 7 | "is there an acre with id X" scans (`FUN_006f9d38`, `006f94a4`, `006fa430`, 0x6f9744 twice) | `bt_cols` (as rows, each 12 bytes later) | V |
| 0x27d17c, 0x27d1e8 (`FUN_0027d158`) | `mov r4,#7`, `cmp r4,#7` | 7 | pick of the plain cliff acre that becomes "_A" (list of 0x2a entries; only cliff acres go in, so 42 is enough) | `bt_cols` (as rows 0x27d180, 0x27d1f4). Needed for the same reason as 0x6a7084 | V |
| 0x6969f8 (`FUN_0069697c`) | `cmp r6,#5` | 5 | scan of all playable acres for one item kind | `bt_cols_in` (as rows 0x696a04) | V |
| 0x6a6c24 (`FUN_006a6bd4`) | `mov r1,#7` | 7 | the second 7 x 6 town map (table entry 0x1f, rooms with flag 0x80000) | leave: not this save's village | V (site), I (never a wide town) |

Not yet done for rows either, so owed in both directions (sites in bigtown_actors.md 2.4 / 2.5 and bigtown_save.md
2c; not read again here): the daily ground update (Thumb, 5 x 4 loops and 80 x 64 bit grids of 5 words a row), the
daily grass routine `FUN_001182b0` (42-entry stack array, `#7` / `#6` / `#5` / `#4`), the buried-item pick
(`FUN_005bc010` 0x5bc080 `mov r0,#5`, V) and the tile scans 16..95 x 16..79 (`FUN_005bbe44` 0x5bbe58 / 0x5bbe5c,
0x5b9d18 / 0x5b9d1c, V; `FUN_005bc1fc`, `FUN_00110ce8`). A scheme that runs the daily code on 5 x 4 windows has to
cope with 9 = 5 + 4 columns (two windows that overlap by one column, or a second window of four columns with the
fifth marked not playable).

## 2. The outdoor ground manager and the acre file streamer

Facts (V): the acre objects are indexed in line everywhere as
`manager + 0x2C + (row < 7 ? row * 0x498 : 0) + (column < 7 ? column * 0xA8 : 0)`. The row part is
`cmp row,#7` (hooked: `bt_out_rows`, 25 sites), `mov rX,#0x93` / `mul` / `lsl #3`; the column part follows it as
`cmp col,#7`, `rsb col,col,col,lsl #3`, `add col,col,col,lsl #1`, `lsl #3` (x 7 x 3 x 8 = 0xA8). A column of 7 or
more adds nothing, so (7, y) would alias (0, y).

### 2.1 Sites

| what | sites | handling | |
|---|---|---|---|
| column bound `cmp rX,#7` (24) | 0xcc0f64, 0xcc1030, 0xcc2dbc, 0xcc2e04, 0xcc2e44, 0xcc2f54, 0xcc3adc, 0xccbdf8, 0xccbe74, 0xcccba0, 0xcccbcc, 0xcd4f68, 0xcd4fe8, 0xcd5138, 0xcd52b0, 0xcd53d4, 0xcd54f4, 0xcd565c, 0xcd56dc, 0xcd572c, 0xcd57d8, 0xcd59d4, 0xcd5a24, 0xd0611c. Hook offsets: +0x38de4, +0x38eb0, +0x3ac3c, +0x3ac84, +0x3acc4, +0x3add4, +0x3b95c, +0x43c78, +0x43cf4, +0x44a20, +0x44a4c, +0x4cde8, +0x4ce68, +0x4cfb8, +0x4d130, +0x4d254, +0x4d374, +0x4d4dc, +0x4d55c, +0x4d5ac, +0x4d658, +0x4d854, +0x4d8a4, +0x7df9c | `bt_out_cols`: 11 while a big town's ground is up | V (each is the `cmp #7` 0x18..0x20 bytes after a hooked row test; pattern scan of the whole module around every `mov #0x93`) |
| row stride `mov rX,#0x93` (23) | 0xcc0f4c, 0xcc1018, 0xcc2dac, 0xcc2df4, 0xcc2e34, 0xcc2f3c, 0xcc3ac4, 0xccbde0, 0xccbe5c, 0xcccb68, 0xcd4f50, 0xcd4fd0, 0xcd5120, 0xcd5298, 0xcd53bc, 0xcd54dc, 0xcd5644, 0xcd56c4, 0xcd5714, 0xcd57c0, 0xcd59bc, 0xcd5a0c, 0xd0610c. Hook offsets: +0x38dcc, +0x38e98, +0x3ac2c, +0x3ac74, +0x3acb4, +0x3adbc, +0x3b944, +0x43c60, +0x43cdc, +0x449e8, +0x4cdd0, +0x4ce50, +0x4cfa0, +0x4d118, +0x4d23c, +0x4d35c, +0x4d4c4, +0x4d544, +0x4d594, +0x4d640, +0x4d83c, +0x4d88c, +0x7df8c | `bt_out_stride`: 0xE7 (0xE7 * 8 = 0x738 = 11 * 0xA8) while a big town's ground is up | V |
| not part of the array | 0xce6a84 `mov r1,#0x93` (an argument of another call), 0xcbb588 `add r4,r4,#0x93`, 0xcd593c `cmp r0,#7` (a jump table), 0xd06088 `rsbne` (a table of 7 words) | nothing | V |
| the streamer's loaders, `streamer + 8 + ay * 0x738 + ax * 0x108`, each index tested `< 7`: `FUN_0018e6bc` (0x18e6bc `cmp r2,#7`, 0x18e6d4 `cmp r1,#7`), `FUN_0018e740`, `FUN_002f741c` (7 x 7 loop, 0x2f743c .. 0x2f7468) | reached only through the five hooked functions (0x18e6e4, 0x18e740, 0x18e6bc, 0x2f741c, 0x18e970). Callers: Outdoor 0xcc1b1c, 0xcd51bc, 0xccc52c, 0xcd4474, 0xcc1d70; the indoor twin in the main program 0x2c53ac, 0x2c511c, 0x2c54f0, 0x2c5a04, 0x2c56ec, 0x2c5dcc, 0x2c6be0 | function hooks (exist): see 2.2 | V |
| the manager's rectangle (manager+0x18, from the map's width and height) and its loops | generic iterators | nothing | V (bigtown_world.md) |
| the window of drawn acres (0xcccd94): x - 7 tiles .. x + 7 tiles; on a beach acre (types 0x25..0x3a, jump table 0xcccebc) either x1 += 8 (0xcccf1c: types 0x25, 0x26, 0x2b, 0x2e, 0x31, 0x35, 0x38, the beach of a town with the sea on the right) or x0 -= 8 (0xcccf3c: 0x29, 0x2a, 0x2c, 0x2f, 0x33, 0x36, 0x3a, the sea on the left), both with y0 -= 8 | the widening in x goes toward the sea, where only the border column is left: any amount of 1 or more does | nothing for the width (the existing hook keeps the north edge) | V |
| the draw test 0xcccc04, the second rectangle 0xd6406c | no column count in them (no `#5..#8` immediates in 0xcccc04 .. 0xcccd94) | nothing | V |

### 2.2 Relocation plan, in the style of rows 7..9

- The array needs 10 rows x 11 columns x 0xA8 = 0x4830 bytes from manager+0x2C, ending at +0x485C. The game's own
  array (49 objects, to +0x2054) and the streamer behind it (0x3290 bytes, to +0x52E4) are one run of 0x52B8 bytes,
  and the streamer already lives in mod memory for a big town: the whole 110-object array fits in place. (V:
  arithmetic on the sizes port_bigtown.cpp uses.)
- With the row stride 0x738 the objects are simply slots 0..109 of that run. The game constructs slots 0..48; the
  mod constructs and destroys slots 49..109 where it now does 21 (same calls, same start address manager+0x2054).
  The stride and both bounds must be fixed for the life of one manager (tie them to the "ground is up" state, as
  `bt_out_rows` is). A 7-column big town works with the new stride too, so the tall town tests it. (I: that no
  code walks the 49 objects linearly. The only `#0x31` in 0xcc0000 .. 0xcd6000, at 0xcc5ff4, 0xcc640c and 0xcc6a34,
  clamp the length of a linked list to 50: V.)
- Streamer: 110 loaders. Keep the game's shape: three streamers of 7 x 7 loaders in mod memory sharing one heap;
  loader number n = ay * 11 + ax goes to streamer n / 49, row (n % 49) / 7, column (n % 49) % 7. The hooks on
  `FUN_0018e740` / `FUN_0018e6bc` rewrite (streamer, ax, ay) that way; the free-all hook runs the game's loop on
  each of the three before the heap goes. This replaces the three one-row streamers of the tall town. (I: design;
  the hooks exist and already rewrite the pair.)
- Heaps: see 7.

## 3. Fixed grids with a width

| grid | stock | sites with the width | handling | |
|---|---|---|---|---|
| 3.1 furniture occupancy, static 0x9c7ad4: layer 0 = 64 rows x 80 columns | cell = grid + row * 0x50 + column | `FUN_004e960c` (tile -> row, column): 0x4e970c `cmplo r0,#0x50` (column bound, after the row bound 0x4e9704 that is hooked), 0x4e963c `moveq r0,#0x50`. It has three callers only, the indexers `FUN_007457e8` (0x745838), `FUN_004e9738` (0x4e9828), `FUN_004e9894` (0x4e9984), each for one tile and each forming `row * 0x50 + column` itself (0x745854 .. 0x74585c) | `bt_xin` at 0x4e970c. The existing hook on `FUN_004e960c` already rewrites the row so that the cell lands in mod memory; because every use is one tile at a time, it can rewrite (row, column) to reach any byte: (row', column') = divmod(own grid + row * 144 + column - 0x9c7ad4, 0x50) for a cell outside the stock 64 x 80. One own grid of 128 x 144 then serves rows and columns. The three whole-grid clears are hooked (ours is cleared with them) | V |
| 3.2 ground objects' bit maps (three, inside the fg object), 112 x 96 bits | bit = x + y * 0x70 | `FUN_005a2624` 0x5a2630 `cmp r1,#0x70`, `FUN_005a2708` 0x5a2714, `FUN_00753c94` (no bounds: 0x753c94 `rsb` x 7, `lsl #4`) | function hooks exist (set, clear, test, clear all) with (bitmap, x, y): route x >= 0x70 to the mod's bits as y >= 0x60 is now (own stride 176) | V |
| 3.3 buildings' byte maps (table 0xab7de4, four of 0x2A00 bytes) | byte = x + y * 0x70 | `FUN_002e5a4c` 0x2e5a58 `cmp r1,#0x70`; `FUN_007206b8` 0x7206c4; `FUN_007206e0` 0x7206f4, 0x720718; `FUN_002e5a68` 0x2e5a94 (fill); allocation 0x241494, 0x243bf4 `mov r0,#0x2a00` | function hooks exist (write, has, get, fill, zero) with (map, x, y): route x >= 0x70 to mod memory too. The game's maps cannot grow: their heap has no room (found when building the rows) | V |
| 3.4 "stepped on" bits, static 0xaadaf4, 112 x 112 | index < 0x3100 | `FUN_00659674`: 0x6596ac / 0x6596b0 and 0x6596ec / 0x6596f0 `cmp #0x70`, 0x6596c4 and 0x659704 `cmp r0,#0x3100`; five more setters and the insect reader (bigtown_world.md 2.5) | leave at first: out of range is ignored, so insects east of tile 112 (and south of 112, already today) do not react to steps. Later: hooks on the setters and the reader | V (bounds), I (effect) |
| 3.5 half-acre route grid, static 0x993334, 14 x 12 cells of 2 bytes | cell = grid + (x + y * 14) * 2 | fill 0x699b9c: clear loop 0x699bd8 `cmp r1,#0xe`; own cell 0x699f20 (`rsb`: 7 * row) .. 0x699f44 with x in r3 (hooked at 0x699f38); 0x699f68 `cmp r4,#8` (x - 3 < 8: a playable half column on both sides; the row twin 0x699f74 `cmp ip,#6` is hooked); neighbour: 0x69a070 `cmp r6,#0xe` (x bound), 0x69a08c `rsb ip,ip,ip,lsl #3`, 0x69a090 `add r6,r6,ip,lsl #1` (x + 14 * y), 0x69a094 grid address (hooked). Literal users of the grid: 0x69a20c (this function), 0x29b978 (route copy, hooked function 0x29b8bc), 0x785ac8 (start-up) | a wide town keeps the whole grid in mod memory, 22 x 20: `bt_half_cols` at 0x69a070, `bt_half_in_x` at 0x699f68; the handler at 0x699f38 has x (r3) and 7 * row (r1) apart and forms x + 22 * row; a new at-site at 0x69a090 forms x + 22 * y from r6 and ip / 7 (after it the combined index cannot be split again); 0x69a094 then takes the index as ours | V (sites), I (that 0x699f68 is the column twin: by its place beside the hooked row test; the other `cmp #8` of the function, 0x69a020, 0x69a0b0, 0x69a0dc, 0x69a15c, 0x69a170, 0x69a188, look like direction / list counts and were not traced) |
| 3.6 villagers' route objects (width +0xba8, height +0xbac, node count +0xbb0, pointer +0xbb4) | 14 x 12, 168 nodes inside the object | the search indexes with the stored width: 0x7ce32c `ldr r3,[r0]`, 0x7ce340 `mla r1,r3,r2,r1`, 0x7ce33c pointer | the existing hook on 0x29b8bc already lends an own node array and sets the height; it also sets the width to 22 and fills 440 nodes (x = i % 22) | V |
| 3.7 path windows: byte 4 = the highest column the window's left edge may take (byte 5 = the same for rows, hooked) | 0x50, 0x57, 0x51, 0x51, 0x55 | `strb rX,[rB,#4]` at 0x27f0b8, 0x22d4b0, 0x6a8344, 0x6a83b4, 0x577b50 (each the instruction before a `bt_win_y` site); the static window 0x993484 (bytes 4 / 5 stored at 0x7857d8 / 0x7857dc) | `bt_win_x`: the twin of the row handler for `#4`, value + 16 * (playable columns - 5); the static window's byte 4 with its byte 5. The same makers inlined in ModuleSummer, ModuleDream and the first-day code of ModulePrologue are open for rows too | V |
| 3.8 grass wear, 128 x 128 bytes in 8 x 8 blocks; x and y wrap modulo 128 | descriptor {pointer, 0x80, 0x80} | `mov r3,#0x80` at 0x6c8884 (`FUN_006c87ac`), 0x6f8f44 (`FUN_006f8f18`), 0x6f999c (`FUN_006f9978`), 0x6fac5c (`FUN_006fac2c`); Thumb 0x1183ac; texel address `FUN_00757aa0` | as it stands, tiles x 128..175 (acre columns 8, 9, 10) share the bytes of columns 0, 1, 2: column 9's wear shows in column 1 and the other way round (rows 8, 9 already share with rows 0, 1). A real fix needs a bigger grid (0xB0 x 0xA0 holds 176 x 160, both multiples of 8), the five width / height sites, and the drawing side: the buffer is laid out as the texture image itself, so the texture and its mapping over the town must grow with it. Do last | V (ARM sites; wrap and Thumb site: bigtown_save.md 2c), I (drawing side) |
| 3.9 shadow map manager (heap "BsShadowMapMgr") | a piece of geometry per map acre | 0x264768 `mov r5,#0xf000` (hooked), second site 0x26478c `moveq r5,#0xf000`; the village builder 0x7ccfc8 has no `#7` / `#6` / `#0x2a` bound (scan to 0x7cd500) | bigger heap: 0xf000 * 110 / 42 = about 0x28000 | V (sites), I (size) |
| 3.10 water sound sources, `FUN_006d0860` | pools of 50 and 10 (0x6d0a5c, 0x6d0ba0 `cmp #0x32`; 0x6d0b10, 0x6d0be4 `cmp #0xa`) | generic over the map; a longer river makes more sources | leave: one over the pool reuses slot 0 | V (sites), I (effect) |
| 3.11 edge attributes | - | `FUN_006f9f34`, see 1.3 | - | V |

## 4. The layout generator

The acres of a big town are made by our own code (port_bigtown.cpp `layout`, `Generate`, hook on `FUN_00528d60`);
the game's builder `FUN_0027c8f8` then places the buildings. Width is assumed in these places (V: read in the
source unless an address is given):

| where | assumption | smallest change |
|---|---|---|
| `layout`: grid `g[8][5]`, beach column 0, cliff side column 4 | source at `g[sy][4]`, river starts at x = 3 heading west, step bound `nx > 4`, 40 steps at most | width W = 9: source at column W-1, start at W-2, bound W-1, about 80 steps. The walk's weights (W 3, S 4, N 1, E 1) can stay: the mouth is then mostly on the south beach |
| `layout`: south beach row | corner 0x29, then 0x27, 0x22, 0x22, 0x24 | 0x29, 0x27, 0x22 x (W-3), 0x24 |
| `layout`: mouth on the south beach | columns 1..3 (0x32 in column 1, else 0x2d) | columns 1..W-2 |
| `layout`: the flat acre in front of the station | `used[0][2]` | the station's map column - 1; see the note below for the sea on the right |
| `Generate`: top row | 7 fixed types per side: 0x4e, 0x44, 0x3f, 0x40, 0x3f, 0x3f, 0x41 / 0x43, 0x3f, 0x3f, 0x40, 0x3f, 0x42, 0x4e | sea left: 0x4e, 0x44, then 0x3f with 0x40 at the station's column, last 0x41; sea right: 0x43, then 0x3f with 0x40 at the station's column, 0x42 in column 9, 0x4e in column 10 |
| `Generate`: bottom row | 0x51 + 0x4f x 6 / 0x4f x 6 + 0x50 | the same with 0x4f x 10 |
| `Generate`: side columns | `row[0]`, `row[6]`, waterfall edge beside `g[iy][4]` | `row[10]`, beside `g[iy][W-1]` |
| `Generate`: `t[1][3] = 4` | the station acre is map column 3 (under the 0x40 of the top row) | keep column 3 at first (see below) |
| `Generate`: mirror for the sea on the right | `g[iy][4 - ix]` | `g[iy][W-1 - ix]` |
| picks (plaza, town hall, Re-Tail, one "_P" river acre, one "_S" south and one "_S" side beach) | loops over the whole type grid | only the grid's width |
| ids table, type grid | `[10][7]` | `[10][11]` |
| builder `FUN_0027c8f8` | 0x27ca78, 0x27caec, 0x27cbd8, 0x27cc8c | see 1.3 |
| the "_A" cliff pick `FUN_0027d158` | 0x27d17c, 0x27d1e8 | see 1.3 |
| first bridge `FUN_001db7f0`: river acres inside the map acres (2..4, 2..3) | 0x1db81c `mov r1,#4` (last column; 0x1db818 `mov r2,#3`, the last row, is hooked) | new at-site: 8 (columns 2..8, leaving out both edge columns as the game does). Its list holds 20 acres; more river acres are dropped silently. V |
| playable rectangle `FUN_0062d4e0`: static (1,1)..(5,4) at 0x95b6cc / 0x95b6dc (0x62d504 `mov r2,#1`, 0x62d54c `mov r2,#4`, 0x62d550 `mov r1,#5`); its 13 users fill lists of 20 acres (`FUN_00810aa0`) | 5 x 4 = 20 | the existing hook gives a four-row window; make it a 5 x 4 window in both directions: first column random in 1..5 (rectangle +0 and +8), rows as now (bottom rows for the dock, any five columns). A 9 x 4 rectangle would overflow the lists (36 > 20) and only ever give the west part. V (sites) |
| the game's own layouts (56 templates of 5 x 4, base grids 0x894ecc / 0x894ef6, `FUN_00202610` y * 7 + x) | 5 wide | not used for a big town; unchanged for regular ones |

The station's column. Keeping the station at map column 3 keeps every fixed coordinate tied to it valid: the
train's speed profile around x 1680 +- 600 (Outdoor 0xc94840 / 0xc94848, V) and an object the ground manager's
start places at x 1728 (literal 0xcc2d60, used at 0xcc2cb8; V for the number, I for what it is). For the sea on the
right the mirror puts `g` column 2 at map column W - 2 = 7, so the flat acre has to be `g` column W - 3 = 6 in that
case (`layout` must know the side), or the station acre is fixed after the mirror. A centred station (map column 5)
is the nicer town but moves those coordinates: a later step.

## 5. Play-area limits, camera, fixed world coordinates

| where | stock | handling | |
|---|---|---|---|
| walk box `FUN_006f8c9c(min, max)`, table 0x85f7a8 (sets of min z, max z, min x, max x): village, sea-side byte 0: z 512..2912, x 192..3072; else x 512..3392 | max x 3072 / 3392 | the existing hook moves max z (max+8); move max x (max+0) by 512 * (playable columns - 5) = +2048 the same way, when it reads 3072 or 3392 | V (table read; one literal reference, at 0x6f8ea4) |
| the sea-side byte (town block +0) | 0 = sea on the left | users: the walk box, `FUN_006f9f34` (edge column), `FUN_006a6f50` (0x9B / 0xA5), the map screens' corner pane, the generator. No other width in them than listed | V (those users), I (no further users) |
| camera | no clamp in x is known: the camera follows its target; only the walk box limits the player | nothing | I (camera.md has none; not searched again) |
| horizon, far cliffs, sea | part of the border acres' own models (materials m_ocean, m_cliff_far ..), drawn per acre | nothing | I |
| train (ModuleOutdoor, class AcStrcTrain): start x 160 / 3200 (literals 0xc946cc / 0xc946d0), run ends 200 / 3800 (0xc9436c / 0xc94370, again 0xc94a64), state changes at 3072, 782, 511, 2798 (0xc94a50 .. 0xc94a5c), clamp 608 / 2976 (0xc9406c / 0xc94070, used at 0xc93fd8 / 0xc93fe4) and the same pair for the train's sound (0xce6400 / 0xce63fc, used at 0xce6318 / 0xce6314) | east-side values for 7 columns | east-side values + 2048: 3200 -> 5248, 3800 -> 5848, 3072 -> 5120, 2798 -> 4846, 2976 -> 5024; west-side values stay. As at-sites on the `vldr` that load them (do not rely on changing a literal in a module's code) | V (literals; users of the clamp pairs), I (the role of each, the users of the others) |
| balloon (ModuleVillage): start x = tile 14 or 98 (0xd1243c `vldr` 98.0, 0xd12444 14.0), z = 16 + random 0x30 (0xd1244c); leaves the map at x 3552, z 3040 (literals 0xd1b678 / 0xd1b67c) | 7 x 6 acres | 98 -> 162, 3552 -> 5600 (the z twins are open for rows too) | V (literals) |
| ambient sound tables written at start-up (0x7906d8 .. 0x790858): map size (3584, 3072) at 0x94d558, centre (1792, 32, 1536) at 0x9841b0, zone tables 0x984110 .. | from 3584 x 3072 | writable data: rewrite after a wide town loads (5632 wide, centre x 2816) | V (values), I (zones) |
| `FUN_006b31f4`: listener x against 511 and 3072 (literals 0x6b334c / 0x6b3350) | east edge of the playable part | 3072 -> 5120 | V (literals), I (which sound) |

## 6. Map screens

A 9 x 8 playable town at the current 20 px an acre is 180 px wide: exactly the stock map's width (5 x 36), so the
picture fills the notebook frame again. Height as built (8 x 20 + the two strips).

| where | stock / now | handling | |
|---|---|---|---|
| map menu `FUN_002b3858`: 0x2b3914 `cmp r4,#5` (columns), 0x2b38ac `add r1,r4,#1` | 5 | `bt_map_cols` (live with the big layout, as `bt_map_rows` at 0x2b3920) | V |
| same: row of the pane table, 0x2b3894 `add r0,r6,r6,lsl #2` (row * 5), 0x2b389c `add r7,sl,r0,lsl #2` | 5 words a row | new at-site at 0x2b389c: table + row * 9 * 4 (row = r0 / 5), with a 9 x 9 table from the existing table hook (0x2b387c) | V |
| same: the corner of row 0, 0x2b3988 `moveq r4,#4` (sea on the right), 0x2b398c `movne r4,#0` | column 4 | `bt_map_corner`: 8 | V |
| public works list `FUN_0029e4c8`: 0x29e604 `cmp r4,#5`, 0x29e59c / 0x29e5a0 (row * 5, row pointer in r6); every pane of row 0 is set, no corner case | 5 | `bt_map_cols`, at-site at 0x29e5a0 | V |
| train map (ModuleTrain): +0x77fc `cmp r5,#5`, +0x77a8 / +0x77b0 (row * 5, `add r0,sb,r0,lsl #2`), +0x7880 `mov r5,#4`; the default pictures put back on panes 20 (+0x783c `mov r3,#0x14`) and 24 (+0x76bc `mov r3,#0x18`) | 5; panes 20 and 24 are the strip's two ends | `bt_map_cols` at +0x77fc, at-site at +0x77b0, `bt_map_corner` at +0x7880; keep 20 and 24 as the numbers of the strip's end panes in the new layout, then the two pane numbers need nothing | V (sites), I (that +0x7880 is the corner column: from bigtown_ui.md 2c) |
| `FUN_00220110`: acres across 7.0 (literal 0x22026c, `vldr` 0x220240) -> screen +0xb3d4 | 7.0 | the existing hook sets +0xb3d8 to 10.0 for the big layout; +0xb3d4 = 11.0 the same way. Marker x = px - 0.5 * pane width * acres across + offset: the layout's acre panes must be centred on the 11-column town (playable column c, 0..8, at (c - 4) * 20 px from the middle) | V |
| layout: command-list size, 0x2227d0 `mov r3,#0x4000` (`FUN_002226cc`) | 0x4000; 52 picture panes work | about 90 picture panes (72 acres + two strips of 9): the mod's own menu box overflowed 0x4000 near 90 panes (custom_ui.md). New at-site: 0x6000 for the big layout | V (site), I (need) |
| layout file | map_village_big.arc: 20 px acres, panes 0..19 and 30..49, strips 20..24 / 25..29, window 98 x 170, frame 110 x 186 | 72 acre panes, two strips of 9, window about 180 x 170, the stock frame; pane numbers are free (two digits: 0..99) as long as the table matches | I (design) |
| markers: `FUN_0021fce4`, `FUN_00221170`, `FUN_00220c94` | pane width / 16 px a tile, 512 units an acre | nothing | V (bigtown_ui.md) |

## 7. Memory at 110 acres

All acre models stay loaded town-wide: the manager loads every acre of the village (three new ones a frame), the
window only decides what is drawn (V: bigtown_world.md, corrections). So everything per acre grows by 110 / 70 over
the tall town, 110 / 42 over stock.

| heap | stock | tall (70 acres) | wide (110 acres) | |
|---|---|---|---|---|
| FieldHeap (size literal 0x100244): the map object's collision blocks, 0xA1C + 0xC an acre | 0x133000 | 0x148000 (patches.txt) | + 40 * 0xA28 = 0x19640: about 0x162000. The map is made at full size for every save, so this is a plain patch | V (sizes), I (that the heap it comes from has the room) |
| ground manager, table read at Outdoor 0xcc1c50 (four sizes a scene kind): whole heap "BgHeap" (from StageHeap, `*0x952c3c`), model files "BgModelMgr", resources, view objects | 0x202800, 0x16b800, 0x3e800, 0x4b000 | + 0x1e0000, 0x130000, 0x2c000, 0x34000 | the same per-acre rates for 68 more acres than stock: + about 0x48E000, 0x2E3000, 0x6B000, 0x7F000 (BgHeap about 6.6 MB) | V (table, tall values), I (that the rates carry over; whether StageHeap can give 4.6 MB more was not measured, PC or phone) |
| shadow map manager | 0xf000 | 0x1a000 | about 0x28000 | I |
| video memory | - | - | open: where the acre models' vertex data and textures go was not measured (`FUN_004eada4` with 0x30000 / 0x20000 in the acre creation). 110 acres loaded at once is the largest unknown of the whole plan | I |
| mod memory: ids 110 x 2, items 52 x 0x400, steps 52 x 0x100, occupancy 128 x 144, bit and byte maps 176 wide, half grid 22 x 20 x 2, route nodes 440 x 0x14 for each of 40 villagers | - | - | under 1 MB in all | V (arithmetic) |

If the heaps do not fit: load an acre's model only near the window (the manager's own create / free path at 0xcd5048
and 0xccbd64) instead of town-wide. Not designed here.

## 8. Recommended build order

Each step ends with both boot tests (regular; `bigtown_next.txt` + `ACNL_BIGTOWN_GENTEST=1`). A test switch for
the width of generated towns (for example an environment variable giving the playable columns, 5 by default until
step 3 is done) lets every step be exercised before the next exists.

1. Plumbing, no behaviour change: a live column count beside the rows (maxima 11 and 9); the side file gets a
   version with the column count, ids 10 x 11 and the 52 extra acres' items and steps; a file without it loads as
   5 columns, so today's tall saves keep working. Proof: both boot tests as before, the log lines unchanged.
2. Ground manager: `bt_out_stride` (23 sites), `bt_out_cols` (24), slots 49..109 constructed, the three streamers
   by loader number, heap table and shadow heap for 110 acres. The tall town runs on the new stride (7 columns), so
   GENTEST proves the array's new layout before any wide town exists: "has ten acre rows", no null-model errors,
   alive 25 s.
3. A wide town exists: map made 11 wide (0x6a68c0), FieldHeap, the map's right edge, the column sites of 1.3,
   the generator for W = 9 with the station at map column 3, the builder's sites, the bridge's last column, the
   playable rectangle as a 5 x 4 window. Proof: GENTEST's layout line shows 10 rows of 11 types, the builder ends
   (station, town hall, Re-Tail, bridge, five houses, dock), the scene loads, 0 unmapped, no errors.
4. Per-tile grids and walkers: occupancy (0x4e970c + the cell rewrite), bit and byte maps for x >= 112, walk box
   max x, half-acre grid 22 wide with the route objects, path windows' byte 4. Proof: boot tests and a log line for
   the route grid's size; then the first play test (walk east, villagers follow and bump there, furniture put down
   in the east columns blocks the way).
5. Map screens: the new archive (9 x 8 at 20 px), the 9-wide table, `bt_map_cols` x 3, the row-pointer at-sites
   x 3, the corner columns, acres across 11.0, the command-list size. The boot test never opens a map: a play test
   (map menu, public works list, the train's map for both answers).
6. Fixed coordinates: train, balloon, ambient sound tables, `FUN_006b31f4`. Play test.
7. Owed in both directions, after the town is confirmed playable: the daily ground update and the grass routine
   (5 x 4 windows or a rewrite), the grass grid and its texture, the stepped-on bits, the window makers inlined in
   ModuleSummer / ModuleDream / ModulePrologue, a centred station.

## 9. Biggest risks

1. Memory for 110 acre models loaded at once (BgHeap about 6.6 MB from StageHeap, video memory unknown), above all
   on the phone. Step 2 finds it first if the heap table is raised there to the wide sizes.
2. The acre object array in place: it relies on nothing else living between manager+0x2054 and +0x485C once the
   streamer has moved, and on no linear walk over 49 objects. A miss shows as a crash at the manager's start or end.
3. The size hooks are live for the save, not for the map on the ground: functions shared with other maps
   (`FUN_006f9f34` is also called for tour maps, the id scans take any town block) get wide bounds while a wide save
   is loaded. True for the rows today; twice the surface with columns.
4. The lists of 20 acres behind the playable rectangle: a window keeps them valid, but every later placement (a
   house plot for a move-in, the dock) only ever looks at one 5 x 4 part of the town per call.
5. Sites missed in ModuleOutdoor: they were found by pattern (every `mov #0x93` and the `cmp #7` beside it); an
   index built another way would alias columns 7..10 onto column 0 without any error.
6. Fixed coordinates in modules not dumped or not scanned (event modules), and the train's literals: wrong values
   only look wrong (a train that vanishes mid-town), they do not crash.
7. The map layout at about 90 picture panes: a command-list overflow corrupts the graphics heap silently.
8. The daily ground update still sees 5 x 4 acres: weeds, flowers, fossils and wear only change in the north-west
   part until step 7.
9. The grass wear shared between columns 8..10 and 0..2 until the grid grows.
10. The station off-centre (map column 3 of 11) until its fixed coordinates are moved.

## 10. As built (2026-12-19): sections 1 to 6 done

Where the build differs from, or adds to, the plan above (all V unless marked):

- FieldHeap needs 0x180000, not 0x162000: the buildings' objects come from the same heap.
- Occupancy grid: besides the bound at 0x4e970c, the "outside" mark at 0x4e963c (`moveq r0,#0x50`) has to move; 80 is
  a valid column of a wide town, so tiles outside the town would have been given a cell.
- Half-acre grid: the fill's loops over acres are generic (from the map's own width and height); only the three sites
  of 3.5 carry a width. A wide town uses none of the game's own grid.
- 0x6a83b4 (path window, byte 4) is two instructions before its byte 5 twin, not one.
- Map screens: the command list of the 9 x 8 layout gets 0x7000 (menus take 0x1000..0x7000 from a shared pool; (I)
  that 0x4000 is too small for 97 panes). The layout is told from the 5 x 8 one by P_mp_00's width, 20 + 2^-10 px.
- The train's literals of section 5 are loaded at one site each except 3800 (two); all are plain pc-relative loads.
- The other `cmp #0x70` in the main program were read: they are the "stepped on" grid (3.4) or unrelated constants.
- Not done: ambient sound tables, everything in "owed in both directions".
- The fg object (pointer at 0x94ee4c + 0x14, zero during its tick) and the buildings' byte maps are made anew at each
  map load, often at another address, and no hook sees them go. A side table keyed by their address must let old
  entries make room: with 4 places and none freed, the "this tile has its object" bit was lost for tiles outside
  112 x 96 after a few loads, and the same objects were made again on every pass (seen: 570 objects on 10 tiles, 97 on
  one). It shows as pitch-black shadows (many transparent ones on top of each other) and a GPU at full load. The list
  to check: head at fg + 0x35a4, next at +8, tile x / y at +0x28 / +0x2c.

## Collision blocks hold their own place (2026-12-19)

Each collision block (map+0x24, 0xA1C bytes, row * width + column) starts with its acre x, y (+0, +4), its corner in world
units (+8, +0xC) and the same as floats (+0x10, 0, +0x18), written once by `FUN_006a97a0` when the map is made
(`FUN_005814d0`). `FUN_006a930c` (the triangle under a point) adds that corner; a flat tile's height does not use it. So a
map made 11 x 10 and then used with another width has right attributes but wrong heights on every uneven tile: the player is
put back at river banks, building edges and bridges. They have to be written again whenever the width changes. The acre
entries (map+0x20, 12 bytes) have no place, but the link (`FUN_006a6408`) never clears the item pointers of border acres:
after a change of width they keep those of other acres.
