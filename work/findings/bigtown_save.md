# bigtown_save: the save data that depends on the town's size, and the code that reads or writes it

Static research for the "extra big town" (9x8 acres instead of 7x6). V = verified (the code path was read in
disassembly or decompile, address given), I = inferred. Main executable only unless a CRO module is named. Thumb code
is marked (T); everything else is ARM. B = `FUN_002fae84()` (save body), file offset = B offset + 0x80;
`FUN_002fb328()` = B - 0x80 (file offset 0), so code that adds 0x53480 to it reaches the same town block.

## 1. Summary

- The save is a fixed 0x89B00-byte image and the town block in it has room for exactly 42 acre ids, 20 acre item
  grids, 20 "steps today" grids and one 128x128 grass grid. Nothing in it can grow in place: the 22 extra playable
  acres and 30 extra acre ids of a 9x8 town have to live in our own memory and side file. (V)
- The block is reached through a small, closed set of accessors (10 functions, about 45 call sites, section 2a). No
  other code computes the block's offsets inline (ARM text scanned for the offset patterns; Thumb literals scanned).
  That part is easy to redirect. (V)
- The hard part is the daily processing, all Thumb code in 0x103a00..0x107000, 0x114000..0x117000 and
  0x2fb000..0x2ffe00: it keeps 80x64-bit grids (0x280 bytes, 5 words per row) inside fixed-layout work blocks
  (0xf24 and 0x58ac bytes), loops 5x4 in about 20 places and tests the playable edge (tiles 16..95 / 16..79) in about
  30 more. It cannot be patched constant by constant; it needs a native rewrite or a scheme that runs it on 5x4 windows.
- The daily grass routine has a 42-entry array on its stack and a median hard-wired for 5120 tiles (0x9ff / 0xa01).
- The grass grid survives better than expected: the texel address wraps x and y modulo 128, so a 7x6 playable area
  (tiles 16..127 x 16..111) fits; only the outermost border column (x 128..143) would alias onto column 0..15.
- Buildings (58 x {u16 id, u8 x, u8 y}) store whole-map tile coordinates in bytes: 144x128 fits. No loader check
  that rejects positions or acre ids outside 7x6 was found; a save is only checked by CRC. (V for the code read)
- Biggest risks: a daily walker that is missed (it would only ever see the first 5x4 acres), stack overflow of the
  42-entry array, and data that leaves the console (multiplayer, Dream Suite, StreetPass), which was not traced.

## 2. Hard-coded size assumptions

### 2a. The town block's accessors and their users (question 1)

Layout (V, `FUN_006137d8`, `FUN_00613764`): +0 three bytes (2,3,3 at init), +4 7x6 u16 acre ids, +0x58 20 x 0x400 item
grid (u32 per tile, acre index ay*5+ax), +0x5058 20 x 0x100 "steps today" bytes, +0x6458 0x28 unused bytes, +0x6480
0x4000 grass. Size 0xA480; file 0x53480..0x5D900.

| address | what it bounds | kind | a 9x8 town needs | |
|---|---|---|---|---|
| `FUN_0075db98` 0x75db98 `cmp r1,#7` / 0x75db9c `cmplo r2,#6`; index y*14+x*2 (0x75dba8) | acre id pointer; out of range returns the pointer to acre (0,0) | hard | replace: 9x8 ids from our own table | V |
| `FUN_00613734` 0x613734 / 0x613738 | same (second copy) | hard | replace | V |
| `FUN_002faea4` 0x2faea4 `cmp r1,#5` / 0x2faea8 `cmplo r2,#4`; (ay*5+ax)<<10 + 0x58 | item grid of an acre; out of range returns 0 | hard | replace: 7x6, pointer into our buffers | V |
| `FUN_00613684` 0x613684 / 0x613688 | same, out of range returns acre 0 | hard | replace | V |
| `FUN_0075db38` 0x75db38 / 0x75db3c | same, returns 0 out of range; only user is the thunk 0x3fe3cc | hard | replace | V |
| `FUN_006136a8` 0x6136a8 / 0x6136ac; `FUN_0075db6c` 0x75db6c / 0x75db70 | "steps today" grid of an acre ((ay*5+ax)<<8 + 0x5058); out of range returns acre 0 | hard | replace: 42 grids of our own | V |
| `FUN_006136d4` 0x6136d4 / 0x6136d8 | acre inside 7x6 | hard | 9 / 8 | V |
| `FUN_006136e8` 0x6136ec (`#4`) / 0x6136f4 (`#5`) | acre inside the playable 5x4 (x-1, y-1) | hard | 7 / 6 | V |
| `FUN_00613704` 0x613704 / 0x613708 | playable acre index inside 5x4 | hard | 7 / 6 | V |
| `FUN_00613718` 0x61371c (`#0x40`) / 0x613724 (`#0x50`) | tile inside the playable area (x-16 < 80, y-16 < 64) | hard | 0x70 / 0x60 | V |
| `FUN_00613758` | grass pointer (+0x6480) | fixed block | keep, or point at a bigger grid | V |
| `FUN_0075dbbc`, 0x75db64, 0x75db5c | bytes +0, +1, +2 | no size | nothing | V |
| `FUN_006137d8` 0x613814 `#7`, 0x613820 `#6`, 0x613848 `#5`, 0x613854 `#4`, 0x613880 `#5`, 0x61388c `#4`, clear of 0x4000 | new-save init of the block | hard | also init our side data | V |
| `FUN_00613764` 0x613780 `mov r3,#0x2a`, 0x613790 and 0x6137a4 `mov r3,#0x14` | constructor: arrays of 42 ids, 20 x 0x400, 20 x 0x100 | hard | leave (stock block stays) | V |
| `FUN_0013293c` 0x13295c, 0x132970 `mov r3,#0x14`, 0x132984 `mov r3,#0x2a` | destructor of the same arrays (from `FUN_0012cc78`) | hard | leave | V |

Every caller (found with a scan of ARM b/bl/blx, Thumb bl/blx and literal references; nothing else calls them):

| caller | uses | what it does | size constants | |
|---|---|---|---|---|
| `FUN_006a6408` | 0x6a6454 ids, 0x6a6498 test, 0x6a64b4 items, 0x6a6500 grass | links the village map object to the save: copies the ids into the acres, points each playable acre's layer 0 into the save, sets map+0x28. Run by every save fix-up (table 0x88f2c4) and by `FUN_005ca9e4` | 0x6a6474 `#7`, 0x6a6480 `#6`, 0x6a64e8 `#5`, 0x6a64f4 `#4` | V |
| `FUN_0027c8f8` (generator, also links) | 0x27ca58, 0x27cb60, 0x27cc18 ids; 0x27ca9c, 0x27cab8, 0x27cb4c items; 0x27cb04 grass; 0x27c990 init | same link plus generation | 0x27ca78 `#7`, 0x27ca84 `#6`, 0x27caec `#5`, 0x27caf8 `#4`, 0x27cbd8 `#6`, 0x27cc8c `#6`, 0x27cc98 `#5` | V |
| `FUN_0027d158` (generator) | 0x27d1b8, 0x27d27c, 0x27d2f4, 0x27d260 | picks an acre with a given id; local list of capacity 0x2a (0x27d18c), dims 7, 6 | 0x27d1e8 `#7`, 0x27d1f4 `#6` | V |
| `FUN_00528d60` (generator) | 0x528f30 | writes ids | see the generator report | V |
| `FUN_00525da8` (VillagePrologueBuilder) | 0x525e50 | copies ids into the map's acres through the map's own iterator | generic except the accessor | V |
| `FUN_00525ea8` (same class) | 0x525f1c, 0x525f4c | sets layer 0 of each playable acre (iterator; `bl 0x57bc20` at 0x525f94) | generic except the accessors | V |
| `FUN_005817bc` (same class) | 0x5817d0 | sets map+0x28 (grass) | none | V |
| `FUN_0029e4c8` 0x29e5b0, `FUN_002b3858` 0x2b38b4 | ids | town map menus (map_village.arc): acre picture for x 1..5, rows 0..4 | 0x29e604 `#5`, 0x29e610 `#5`; 0x2b3914 `#5`, 0x2b3920 `#5`; 5x5 pane tables 0x848a9c, 0x84b314 | V |
| `FUN_006f94ac`, `FUN_006f9744` (twice), `FUN_006f9d38`, `FUN_006fa438` | 0x6f94d8, 0x6f9770, 0x6f97e8, 0x6f9d5c, 0x6fa460 | search all ids for the acre 0x9b / 0xa5 and return its position | 0x6f950c/18, 0x6f97a4/b0, 0x6f981c/28, 0x6f9d90/9c, 0x6fa494/a0 (`#7` / `#6`) | V |
| `FUN_0069697c` | 0x6969a0 | scans every town tile for an item of kind 0x95 | 0x6969f8 `#5`, 0x696a04 `#4` | V |
| `FUN_006a5f50` (from `FUN_0064d9d4`, player moved to a new tile) | 0x6a5fe8, 0x6a600c | adds 1 (max 255) to the "steps today" byte of the tile | through the accessors | V |
| `FUN_004dc8a8` (from 0x1183a0) | 0x4dc914, 0x4dc9d4 | median of all "steps today" bytes (counting sort) | 0x4dc8e8 buffer 0x1400; 0x4dc964, 0x4dca38 `#5`; 0x4dc970, 0x4dca44 `#4`; 0x4dca4c / 0x4dca50 `ldrb [r8,#0x9ff]` / `[r8,#0xa01]` | V |
| `FUN_001182b0` (T), daily grass | thunks 0x30c9f0 (ids, 0x11833e), 0x30ca00 (grass, 0x11839a), 0x30ca0c (steps, 0x1183ce), 0x30ca24 (steps, 0x1184ba) | section 2c | section 2c | V |
| `FUN_00103a1c` (T), new day | 0x103a46 items | walks all town tiles with callback 0x105dec | 0x103a84 `#5`, 0x103a8e `#4` | V |
| `FUN_002faedc` (T) | 0x2faefa | "for every town tile" with a callback | 0x2faf30 `#5`, 0x2faf3a `#4` | V |
| `FUN_002fd648` (T) | 0x2fd666 | same, callback also gets tile and acre x, y | 0x2fd6a4 `#5`, 0x2fd6ae `#4` | V |
| `FUN_00314c74` (T) | 0x314c92 | same, stops at the first hit | 0x314cc8 `#5`, 0x314cd2 `#4` | V |
| `FUN_002faf8c` (T) | 0x2fafb8 (thunk 0x3fe3cc) | town rating: counts weeds, dropped items, trees, flowers over all tiles | 0x2fb07e `#5`, 0x2fb088 `#4`; absolute thresholds 200 / 110 at 0x2fb0e8 / 0x2fb0fc and 50 / 75 at 0x2fb10c / 0x2fb110 (trees and flowers: I) | V |
| `FUN_001ddfcc`, `FUN_0062d060`, `FUN_0062d73c`, `FUN_0062d970`, `FUN_0062e6d0` (generator), 0x699c44 in `FUN_00699b9c` | range tests only | building placement at generation; see 2e for `FUN_00699b9c` | | V |
| `FUN_004e960c` | 0x4e96cc | maps a town tile to the 64x80 furniture occupancy grid | 0x4e9704 `#0x40`, 0x4e970c `#0x50` (runtime grid, see item_layers.md) | V |
| byte +0 readers | `FUN_006f9580`; `FUN_002fb328`-based at 0x1a6b3c, 0x1f3938, 0x1f7fe4, 0x200fb0, 0x20de2c, 0x20deb0, 0x24ee74, 0x24eec0, 0x2b397c, 0x587810, 0x58794c, 0x587d48, 0x588850, 0x58ccfc, 0x58cd64, 0x60df10, 0x60e158, 0x698d84, 0x6a6f74, 0x6f8ce4, 0x6f955c, 0x7123f8, 0x712474; (T) 0x10bbee | a town variant flag (0 / 1 choose between acre ids 0x9b / 0xa5 and 0x9f / 0xa0) | none | V |
| CRO modules | ModuleOutdoor (file offsets 0x39f00, 0x3a920, 0x3ac04, 0x4dcac, 0x7bbf0), ModuleIndoor 0x1367c, ModuleDowntown 0xf900: the pointer goes straight into a one-argument getter (bytes +0..+2). ModuleTrain 0x7800 / 0x7914: calls a (town, x+1, y) accessor in a loop with a 5-wide table = a map picture from the acre ids | not decompiled | check ModuleTrain when the map choice of a new save is done | I |

Users of the three "every tile" iterators (all Thumb, all limited to 5x4 by the iterator): `FUN_002faedc` from
0x103aa0 and 0x106906 (callback 0x105bf4), 0x103abe (0x105bd0), 0x106470 (0x105970), 0x106500 (0x10625c), 0x1068b8
(0x105c3c), 0x1068f0 (0x104b2c), 0x105094, 0x1147b0 (`FUN_001147a8`), 0x114afc (`FUN_00114af0`), 0x114bdc
(`FUN_00114bd0`), 0x116ce2, 0x2fb4e0 (`FUN_002fb4d8`, removes one item kind on a new day). `FUN_002fd648` from 0x104cb4
(callback 0x104560), 0x1065f0 (0x105a64), 0x11499e, 0x114ae6. `FUN_00314c74` from 0x114bfa, 0x114c74, 0x114c84,
0x114cdc, 0x114cf4. `FUN_002faf8c` from 0x103ace, 0x103af2, 0x10443c, 0x114804, 0x114b2c. (V for the call sites, the
callbacks were not all read.)

### 2b. Daily processing (question 4)

Entry: `FUN_00114d00` (T; from the fix-up `FUN_005cc5c4` at 0x5cc64c, from `FUN_006113f4`, and from `FUN_00116cf4`
which the other fix-ups call). It runs `FUN_00107538`, `FUN_00103e38`, `FUN_00106400` (ground items: weeds, flowers,
trees, fossils, gyroids, rocks, mushrooms, ...), `FUN_00103a1c` (the rest of the new day, which calls
`FUN_001182b0` for the grass) and `FUN_001083fc`. (V for the call chain)

The ground-item part works on bit grids, one bit per playable tile:

- Grid type: 0x140 u16 = 64 rows x 5 words, plus a count at +0x280. Helpers (all T): `FUN_002fb9f0` (count, loop
  0x140), `FUN_002fba4c` (for each set bit; x runs 0x10..0x5f, wraps at 0x2fbaa6 `cmp r0,#0x60`), `FUN_002fdd50` (n-th
  set bit, 0x2fdda0 `cmp r4,#0x60`), `FUN_002fdcf0` (pick up to n random set bits), `FUN_002fe054` (count inside one
  acre: start word (ay*0x50 + ax), step 5 words, 16 rows), `FUN_002fbbc4`, the combine / copy helpers at
  0x2fd9a6..0x2fdaf0 and `FUN_002fbb30` calls with size 0x280. (V for the five named, I for the rest)
- Bits are also set inline with the test "x-16 < 0x50, 16 <= y < 0x50" and word index y*5 + ((x-16)>>4) - 0x50:
  0x1057e6..0x1057fe, 0x106dca..0x106de4, 0x2ffd08..0x2ffd22. (V)
- The grids sit at fixed offsets inside two work blocks allocated per run: 0xf24 bytes (0x106556) and 0x58ac bytes
  (0x104b82, 0x1066ac; fields seen: +0x54c, +0xa54, +0xcd8, +0x1464, +0x16e8, +0x237c, +0x379c, +0x3a20, +0x3ca4,
  +0x3f28, +0x41ac, +0x4938, +0x4bbc, +0x55cc, plus per-acre byte tables [5][4] at +0x5881 and +0x5895 written by
  `FUN_002fd11c` at 0x2fd37a `#5` / 0x2fd382 `#4`). One more grid is static at 0xa14898 (`FUN_002ffc8c`). (V)
- 0x280 is built as `movs #5` + `lsls #7` at about 60 places in these ranges (0x104480 .. 0x116ab8, 0x2fb9f0 ..
  0x2ffc96); 0x540 (two grids) at 0x11589e, 0x115f0c, 0x116746, 0x2fbb14. (V: scan; each site not read)

| address (T) | what it bounds | kind | a 9x8 town needs | |
|---|---|---|---|---|
| `FUN_00106400` 0x1064b4 `#5`, 0x1064ba `#4` | acre loop of the daily ground-item driver | hard | 7 / 6 | V |
| `FUN_00104b58` 0x10548e `#5`, 0x1055b0 `#5`, 0x1055ba `#4`, 0x1052a2 `movs #0x50` | per-acre passes of the second stage | hard | 7 / 6, word stride 7 | V |
| `FUN_00114e10` 0x114e68 `#5`, 0x114e6e `#4` | picks one of the playable acres that pass `FUN_002ffc18(ax+1, ay+1, 1)` at random | hard | 7 / 6 | V |
| edge tests `cmp #0x5f` / `cmp #0x4f` (with `#0x10`): 0x104758/60, 0x105e44/4e, 0x106002/0a, 0x115aa0/aa, 0x115ba6/b0, 0x11620c/16, 0x11626c/76, 0x116558/62, 0x116864/6e, 0x11692e, 0x116a36/40, 0x116b10/1a, 0x116b32/3c | "tile on the rim of the playable area" (x = 0x10 or 0x5f, y = 0x10 or 0x4f) in the placement callbacks | hard | 0x7f / 0x6f | V for 0x104754, 0x105e40, 0x116208 (read); the rest by scan |
| `FUN_00315b50` 0x315b64, 0x315b70 `#0x10`, 0x315b76 `#0x60`, 0x315b7e `#0x50` | clamps a +-3 tile neighbourhood to the playable area (callers 0x11632e, 0x11636a, 0x1165fe, 0x11663e) | hard | 0x80 / 0x70 | V |
| bit-grid helpers above | 0x140 words, 5 words per row, x wrap 0x60 | hard | 96 rows x 7 words (0x540 bytes) | V |
| work blocks 0xf24 / 0x58ac, static grid 0xa14898 | fixed field offsets between 0x280-byte grids | hard | new layout: not patchable in place | V |

Other daily code in `FUN_00103a1c` that takes B-relative blocks (not size dependent as far as read): +0x6214f,
+0x621b2, +0x621d0 (`FUN_00114488`, `FUN_00114694`; it holds the ground-item day state at +0x8c04, `FUN_00106998`),
+0x6fe34 (`FUN_002a6c54`, island), +0x6fb4c, +0x6fb68, +0x6fcb2, +0x70e60, +0x70e62, the players, the villagers. (V
for the calls, I for "no town position inside")

### 2c. Grass (question 2)

- Storage: 0x4000 bytes, one byte per tile, as a 128x128 texture in 8x8 blocks. Texel address `FUN_00757aa0(desc,
  x, y)` with desc = {pointer, width, height}: `table[y&7][x&7] + 64 * (((y>>3) mod (h>>3)) * (w>>3) + ((x>>3) mod
  (w>>3)))`, table = 8x8 u32 at 0x8574c8 (Morton order inside a block). So block row y>>3 owns 0x400 bytes, and x
  and y wrap modulo 128. (V; that `FUN_002f86c0` returns the remainder in r1 is I)
- x, y are whole-map tile coordinates: `FUN_006a6e90(&x, &y, acre x, acre y, tile x, tile y)` = acre*16 + tile. (V)
- Width and height are written as 0x80 by each user, not read from the map: `FUN_006c87ac`, `FUN_006f8f18`,
  `FUN_006f9978`, `FUN_006fac2c` (stack descriptor) and 0x1183ac (T, `movs r3,#0x80`). (V)
- Readers: `FUN_00317eac` from 0x6c88a4 (`FUN_006c87ac`, wear at a tile, bounds-checked by `FUN_007529d8`; callers
  0x57ad28, 0x6542a4, 0x654384, 0x654498, 0x6c87a0, 0x6c8904), 0x6f9140, 0x6f9b24, 0x6facbc, (T) 0x118424, 0x118460.
  Writers: `FUN_006a2c2c` from 0x6f91a0 (`FUN_006f8f18`: stamps each acre's baldness mask; callers 0x201d0c,
  0x22d718, 0x27d0f8, 0x2e4144), 0x6f9b84 (`FUN_006f9978`, from 0x2412e0), 0x6fad2c (`FUN_006fac2c`, from 0x6e0234)
  and the thunk 0x30ca20 from 0x118488 (daily). The three ARM writers walk the map with its own iterator (generic).
  Other callers of `FUN_00757aa0` (0x1a7774, 0x1c4bd4, 0x1c4c00, 0x70d90c) were not traced to this grid. (V / I)
- Rows 96..127: every writer takes y from the 7x6 map (y < 96) and the daily pass from playable acres (y 16..79), so
  bytes 0x3000..0x3fff (file 0x5C900..0x5D900) are not written by the main executable; the three decompiled CROs do
  not call any grass function. The other CRO modules were not checked. (V static)

| address | what it bounds | kind | a 9x8 town needs | |
|---|---|---|---|---|
| `FUN_001182b0` (T) 0x1182f6 `movs r3,#0x2a` (array of 42 x 4 bytes at sp+0x190), 0x118374 `#7`, 0x11837e `#6`, row stride 0x1c at 0x11832e and 0x1183e4 | per-acre baldness mask pointers for 7x6 acres, on the stack | hard | 72 entries, stride 0x24: the frame is too small, replace the routine | V |
| same, 0x1183d8 `#7` (else 6), 0x1183de `#6` (else 5) | clamps acre+1 to the 7x6 array | hard | 9 / 8 | V |
| same, 0x1184a0 `#5`, 0x1184a6 `#4` | wear update of every playable tile (steps against the median) | hard | 7 / 6 | V |
| same, 0x1184c4 `#5`, 0x1184ca `#4` | clears the "steps today" grids | hard | 7 / 6 | V |
| `FUN_004dc8a8` (above) | median over 0x1400 tiles | hard | 0x2a00 tiles, median index 0x14ff / 0x1501 | V |
| descriptors {ptr, 0x80, 0x80} | grid 128x128 | hard | enough for the 7x6 playable area; border column x >= 128 aliases x - 128 | V |
| the grass is also a GPU texture stretched over the map | UV scale for 112x96 of 128 | other report | rendering side | I |

### 2d. Save loading and checks (question 5)

- The fix-ups after a load (table 0x88f2c4: `FUN_005cc684`, 0x5cd00c, 0x5ccdb0, 0x5ccb60, 0x5cd31c, `FUN_005cc844`,
  0x5cccd4, 0x5cd5b0, 0x5cca98, `FUN_005cc5c4`, 0x5cc9a8): nine of them call `FUN_006a6408` (link) and `FUN_00241d34`
  (building map rebuild) themselves; 0x5cd00c and 0x5cca98 have no direct call. `FUN_005cc684`, 0x5ccdb0, 0x5cd5b0 and `FUN_005cc844` call `FUN_0027c2c8(town, n)` first,
  which generates a new town (loop until `FUN_0027c8f8` succeeds). `FUN_005cb1dc` then resets small fields of
  +0x4be00, +0x5d880, +0x621b2, +0x621cc, +0x621d0, +0x6ae38, +0x6fe28, +0x70e9c. (V)
- Nothing in these paths validates acre ids, item positions or building positions against 7x6 / 5x4. Out-of-range
  requests are clamped by the accessors themselves (acre 0 or a null pointer). (V for the functions listed in 2a;
  the fix-ups' other callees were not all read)
- Integrity is CRC only: the town block is inside the block B+0x533A8, length 0x1E4D8, CRC at B+0x533A4 (written in
  `FUN_00757f08`, checked in `FUN_00757f78`; literals 0x757f70 / 0x758068). Buildings: CRC at B+0x4BE00 over
  +4, length 0x44B8 (`FUN_00759298`). Checksums are recomputed from the live buffer on every write. (V, see
  town_layer1_storage.md)
- The save image size 0x89B00 is a literal at 0x5ca6f0, 0x5ca764, 0x5cad24, 0x5caedc. (V literal, I use)

### 2e. Runtime tables built from the save (found on the way; they belong to other reports)

| address | what | size constant | |
|---|---|---|---|
| `FUN_002e5a68` (init to 0xff, 0x2e5a94 `#0x70`, 0x2e5aa4 `#0x60`), `FUN_002e5a4c` (store), `FUN_007206b8` / `FUN_007206e0` (read), clear of 0x2a00 at 0x2e5abc | building footprint map: one byte per tile of the whole map, index y*0x70+x; four of them (pointers at 0xab7de4), rebuilt by `FUN_00241d34` from the building lists | 112x96 | V |
| `FUN_005a2624`, `FUN_005a2708` (0x5a2630 / 0x5a2714 `cmp r1,#0x70`, `cmplo r2,#0x60`) | bit maps over the whole map, index y*0x70+x (ground object code 0x59a000..0x59e800) | 112x96 | V |
| `FUN_006f9e94` 0x6f9f14 `#7`, 0x6f9f20 `#6`; `FUN_002423a0` 0x242434 `#7`, 0x242440 `#6` | reload of each acre's 0xa00-byte height block (called from the link) | 7x6 | V |
| `FUN_00699b9c` (thunk 0x301df0, new day) | clears a table of 12 rows x 14 cells x 2 bytes at 0x993334 (half-acre cells) | 14 / 12 | V |
| `FUN_004e960c` | 64x80 furniture occupancy grid | 0x40 / 0x50 | V |

## 3. Data sizes and encodings (question 3)

| data | where (B-relative; file = +0x80) | encoding | limit | |
|---|---|---|---|---|
| acre ids | +0x53404, 42 x u16 | index y*7+x | 42 entries; next field follows directly | V |
| item grid | +0x53458, 20 x 0x400 | acre ay*5+ax, tile ty*16+tx, u32 | 20 acres | V |
| steps today | +0x58458, 20 x 0x100 | u8, saturates at 255 | 20 acres | V |
| unused gap | +0x59858, 0x28 bytes | never written by constructor or init | | V (ctor), I (unused) |
| grass | +0x59880, 0x4000 | 128x128 u8, 8x8 blocks | x, y < 128 (wraps) | V |
| buildings | +0x4BE00: +4 u8 count (read by the map menu at 0x29e658), +5 u8, +6 u8 (clamped to 7 at 0x759260), +8 56 x 4 bytes (`FUN_00759270`, `cmp r1,#0x38`), +0xe8 2 x 4 bytes (`FUN_00759280`), +0xf0 8 x 0x878, +0x44b0 3 x u32 | entry {u16 id, u8 x, u8 y}, empty id 0xfc (`FUN_0024ea1c`); x, y = whole-map tiles (residents.md) | 255: fits 144x128. 58 slots in all | V |
| villager houses, player houses, campsite, bridges, town hall, Re-Tail, station, police station, plaza tree | entries of the buildings table (villager slot s = id 8+s, player = id 0..3); the house blocks at +0x5D880 (4 x 0x1228, `FUN_00317ee0`) hold no town position | u8 x, y | fits | V (residents.md), I (complete list) |
| plaza | no stored position: found by searching the acre ids for 0x9b / 0xa5 (`FUN_006f94ac` and friends, 7x6 loops) | | loops 7x6 | V |
| other holders of a building-style entry | `FUN_0024ea1c` is also called from `FUN_001b1a44` (+0xc of its object), `FUN_0020bb20` / 0x20bb24, `FUN_005cda08`, `FUN_005cdb24`, `FUN_002eba90` (island, +0x6FE36) | {u16, u8, u8} | fits | V (calls), I (which save fields) |
| buried items, rocks, fruit trees | flags and ids inside the item grid; no separate position list was found | | | I |
| ground-item day state | +0x6ADD4 (= +0x621d0 + 0x8c04, `FUN_00106998` / `FUN_00106bb0`): two items, two bytes, two u16 set to 0xffff, a date | the u16 pair may be a tile or an index | unknown | I |
| town map picture | not stored: both map menus rebuild it from the acre ids and the buildings table each time | | 5x5 panes | V |
| second copy of the save | none in the file; RAM has the live buffer `*(0x95BF74)` and the staging copy `*(0x95BF78)`, both 0x89B00 | | | V (town_layer1_storage.md) |
| checksums | section 2d | | recomputed on write | V |
| multiplayer, Dream Suite, StreetPass copies | `FUN_005ca9e4` (join path) links the map from the save buffer it received, so a visited town is whatever the 0x89B00 image holds. ModuleDream.cro and ModuleIncSave.cro (old-save conversion) are not decompiled | | side data would not travel | V (link call), I (rest) |

## 4. Open questions

1. Which CRO modules besides Outdoor, Indoor, Downtown and Train touch the town block (the literal hits in
   ModuleAutoCamp 0x12d70, ModuleCafe 0x136d8 / 0x1378c and ModuleStation 0x1475c may be chance), and what the
   ModuleTrain loop at 0x7800..0x7930 draws. Needs the import tables resolved.
2. Whether the grass of the border acres matters at all: if not, a 7x6 playable area can keep the stock 128x128 grid
   with x taken modulo 128. A live look at a border acre's bytes in an existing save would settle it.
3. The daily ground-item code was mapped by its constants, not read line by line: the callbacks (0x104560, 0x105970,
   0x105a64, 0x105bd0, 0x105bf4, 0x105c3c, 0x105d9c, 0x105dec, 0x105e38, 0x105e94, 0x106094, 0x1060ec, 0x10625c,
   0x114f90, 0x1154b4, 0x1155f0, 0x115764, 0x115840, 0x115a8c, 0x115c04, 0x115d6c) may hold more per-acre quotas
   (how many weeds, fossils, rocks per day) that are tuned for 20 acres rather than bounds.
4. The Thumb function around 0x10bb34..0x10bdd0 reads byte +0 of the town block, the map's acre count
   (`FUN_007482b8` through thunk 0x3061b8) and uses the grid list helpers `FUN_00307040` / `FUN_00306f60`: probably
   the choice of an acre for a move-in. Not read.
5. Whether anything outside the game (multiplayer host / guest, Dream Suite upload, StreetPass) reads the item grid
   or acre ids of the 0x89B00 image directly: a town kept partly in a side file would arrive incomplete.
6. The meaning of the u16 pair at +0x6ADE0 and of the 8 x 0x878 blocks at +0x4BEF0 (two s32 set to -1 each).
7. The town rating thresholds in `FUN_002faf8c` (200 / 110, 50 / 75, weeds, dropped items) are absolute counts: with 42
   playable acres they need a decision, not a fix.
