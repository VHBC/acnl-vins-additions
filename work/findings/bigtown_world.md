# bigtown_world: the live village map and world at run time (for a 9x8-acre town)

Static research, USA Welcome amiibo. **V** = I read the code path (disassembly with tools/xr.py or the cached
decompile, cross-checked), **I** = inferred. Main-executable addresses are absolute. Addresses in the CRO modules
are given as the address in the live dump (`work/mods/Outdoor_00c88000.bin`, base 0xC88000;
`work/mods/Village_00d00000.bin`, base 0xD00000) with the module offset in brackets.
Scratch scripts: `work/findings/scratch_bigtown_world/` (`scan2.py` + `q.py`: per-function immediates of the whole
main executable; `callers.py` / `union.py`: callers of the map API with size-like immediates; `ctx.py`: disassembly
around an immediate; `mscan.py` / `mlit.py`: the same for a module dump, import veneers resolved).

Method warning: 1474 of the cached decompiles are cut short (Ghidra took `FUN_002fb328`, `FUN_00568c10`,
`FUN_002fb94c`, `FUN_002fd108` ... for functions that do not return), so a grep of work/dc alone misses code. Every
row below was checked in the disassembly; the sweep was done on instructions, not on the decompiles.

## 1. Summary

- The map object itself is easy: it is built by one generic routine from a width and a height, and the village's
  7 and 6 are two immediates. Collision, height, tile and item lookups all go through bounds-checked accessors
  that read the map's own bounds, so the terrain / collision engine works for 9x8 once the map is created 9x8.
- The hard part is the ground models. The outdoor background manager (in ModuleOutdoor.cro, not in the main
  executable) keeps the acre models in a fixed 7x7 array inside its own object, and the acre file streamer
  (main executable) keeps a fixed 7x7 array of resource loaders right behind it. Column 7, column 8 and row 7
  fall outside both. Eleven functions index these arrays with the stride and the bound 7 inline.
- Acre models are NOT all loaded at once in the village: they are streamed in a window of about 14x11 tiles
  around the camera target (at most 3 new acres per frame). So memory for ground models does not grow with the
  town, and rows 6 and 7 can share the drum position of rows 0 and 1 without being drawn together.
- The world drum is exactly 6 acres around (60 degrees per acre row). Rows 6 and 7 are placed at 360 and 420
  degrees = on top of rows 0 and 1. The placement maths is periodic, so nothing breaks numerically; the risk is
  only visual, if anything far away is ever drawn (horizon, sea, far cliffs, the acre window near the seam).
- Fixed-size per-tile grids that are too small: the furniture occupancy grid (64x80, static), three fg bitmaps
  (112x96, inside the fg object), four building byte maps (112x96, heap), three "tile was stepped on" bitmaps
  (112x112, static), a 14x12 half-acre grid (static) and the grass-wear grid (0x4000 bytes = 128x128; I).
- The player's walking limits are a table of floats in read-only data (x 192..3072 or 512..3392, z 512..2912).
- Biggest risks: (1) the two 7x7 arrays and their eleven users in the Outdoor module; (2) grids with silent
  fall-backs (an out-of-range coordinate is mapped to cell 0 or ignored, so nothing crashes but things go wrong
  quietly); (3) other CRO modules were only scanned for float limits and calls, not read.

## 2. Hard-coded size assumptions

### 2.1 The map object (question 1)

| where | what it bounds | kind | 9x8 needs | |
|---|---|---|---|---|
| `FUN_006a6840` 0x6a68bc `mov r2,#6` / 0x6a68c0 `mov r1,#7` -> `FUN_00201fa0(heap, w, h)` | creates the village map (table entry [1]) | hard-coded immediates | 9 and 8 for a big town (per save, so a hook) | V |
| `FUN_00201fa0` (0x201fa0): allocates the 0x38-byte map object, `FUN_005819ec`, then `FUN_005814d0(map, heap, w, h)` | - | generic | nothing | V |
| `FUN_005814d0`: acre bounds (0,0)..(w-1,h-1) at map+0, tile bounds (0,0)..(16w-1,16h-1) at map+0x10, acre array `w*h*0xC + 8` bytes -> map+0x20, collision blocks `w*h*0xA1C + 8` -> map+0x24 (size literal 0x5817a8 = 0xA1C; block ctor `FUN_006a97a0`) | all per-acre arrays of the map | generic (w, h are arguments; nothing else per-acre is allocated here) | nothing. 9x8: acre array 0x368 bytes, collision 72 x 0xA1C = 0x2D7E8 bytes (now 0x1A8F0), from the same heap | V |
| `FUN_006a6840` 0x6a6924 `mov r2,#4 ; mov r1,r2` -> `FUN_002025bc` -> `FUN_00581050` | island map [0x1e] 4x4 (also 0x6a7208 in `FUN_006a71ec`) | immediates | nothing (shows how the other outdoor maps get their size) | V |
| `FUN_006a6bd4` 0x6a6c1c..0x6a6c24 `mov r3,#0 ; mov r2,#6 ; mov r1,#7` -> `FUN_00203170` -> `FUN_005812ec` -> `FUN_005810ac(map, heap, 7, 6, maxLayer 0)` | map [0x1f]: a second 7x6 town map with its own item layer (`w*h*0x400 + 8`) and its own 0x4000 grass buffer; chosen by `FUN_006a6024` for rooms with flag 0x80000 (I: a visited / other town) | immediates | 9 and 8 if such a town can be big; otherwise leave | V (purpose I) |
| `FUN_00200d0c(.., room)` (from `FUN_006a6024`) -> `FUN_002026e4(heap, w, h, maxLayer)` with w, h, maxLayer read from the room descriptor (`FUN_005b4cc0(room)+8` -> +4, +8, +0xC) | main street, shops, other rooms | table-driven | nothing | V |
| `FUN_00581050` 0x581070 and `FUN_005812ec` 0x581318: `mov r0,#0x4000` (align 0x80), cleared by `FUN_006138a4` (0x6138a4, memset 0x4000) | grass-wear buffer owned by a map (island, map [0x1f]) -> map+0x2c / +0x28 | hard-coded size | bigger buffer if the grid grows (see 3) | V |
| `FUN_006a6408` (links the village map to the save): 0x6a6474 `cmp r4,#7` / 0x6a6480 `cmp r6,#6` (copy acre ids), 0x6a64e8 `cmp r4,#5` / 0x6a64f4 `cmp r5,#4` (layer-0 pointers, acre +1,+1), then map+0x28 = save grass (`FUN_00613758`) | acre ids and item layers of the live map | hard-coded loops | 9/8 and 7/6, reading the big town's own storage | V |
| `FUN_00525ea8` (same linking, iterates the map's bounds but filters with `FUN_00613704` and reads `FUN_002faea4`) | layer-0 pointers | generic loop, hard-coded accessors | follows the accessors | V |
| `FUN_006f9e94` 0x6f9f14 `cmp r4,#7` / 0x6f9f20 `cmp r7,#6` (called at 0x6a6518, 0x27cb1c; `FUN_0030cc0c` is a branch to it) | copies grd_jmp collision (0xA00 per acre, `FUN_001c2040`, `FUN_006a92f4`) into every acre's block | hard-coded loop | 9/8 | V |
| `FUN_006f9f34` (tail of the above; also called 0x242c58): 0x6f9f68 `movne r7,#5` (else column 1), 0x6f9ffc `cmp r5,#6`, 0x6fa090 `cmp r5,#7`; row constant 1 | rewrites attr 0x14->0x32, 0x16->0x80 on the edge column of the playable area (column 1 tile 0, or column 5 tile 15, chosen from the acre id at (0,1)) and on the north row (acre row 1, tile row 0) | hard-coded: east playable column 5, loop counts 6 and 7 | east column 7, loops 8 and 9 | V |
| `FUN_0024220c` 0x242434 `cmp r4,#7` / 0x242440 `cmp r7,#6` (uses `FUN_002fe7cc`, `FUN_00317148`, `FUN_0075291c`, size 0xA00) | re-copies collision for all village acres (building manager; I: before buildings stamp their collision) | hard-coded loop | 9/8 | V (loop), I (purpose) |
| `FUN_006a6f50` / 0x6a6f60: 0x6a7084 `cmp r0,#7`, 0x6a7098 `cmp r0,#6` | scans the village for the acre with id 0x9B or 0xA5 (by save byte +0x53480), then its 16x16 cells for attr 0xB / 0xC, and stores a world rectangle at 0x9b4acc (read through `FUN_006a6bc8`, 7 callers) | hard-coded loop | 9/8, or the rectangle is never found when that acre is in column 7-8 / row 6-7 | V (I: it is the pier) |
| `FUN_006f9d38` 0x6f9d90/0x6f9d9c, `FUN_006f94a4` 0x6f950c/0x6f9518, `FUN_006fa430` 0x6fa494/0x6fa4a0: `cmp #7` / `cmp #6` over `FUN_0075db98` | "does the town contain acre id X" scans of the save's acre ids (6f9d38: 0x9B / 0xA5; callers 0x22118c, the game camera constructor 0x1a6c60 / 0x1a6d48, 0x698d30; 6f94a4 from 0x22119c; 6fa430 from 0x24ee94) | hard-coded loops | 9/8 | V (loops), ids of the other two not read |
| save accessors `FUN_0075db98` 0x75db98/9c, `FUN_00613734` 0x613734/38, `FUN_006136d4` 0x6136d4/d8 (`cmp #7 ; cmplo #6`); `FUN_002faea4` 0x2faea4/a8, `FUN_00613684`, `FUN_006136a8`, `FUN_00613704` (`cmp #5 ; cmplo #4`); `FUN_006136e8` 0x6136ec `cmp r1,#4` / 0x6136f4 `cmplo r0,#5` (acre-1 inside 5x4; callers 0x62d73c, 0x62d970, 0x62d060 x2, 0x62e6d0); `FUN_00613718` 0x61371c `cmp r1,#0x40` / 0x613724 `cmplo r0,#0x50` (tile-16 inside 80x64); `FUN_006137d8` 0x613814/20, 0x613848/54, 0x613880/8c; `FUN_00613764` 0x613780 `mov r3,#0x2a`, 0x613790 / 0x6137a4 `mov r3,#0x14` | the town part of the save | hard-coded | replaced by the big town's storage (save topic) | V |
| 5x4 loops over the save item grid: `FUN_0069697c` 0x6969f8 `cmp r6,#5` / 0x696a04 `cmp r8,#4`; Thumb `FUN_002faedc`, `FUN_00314c74`, `FUN_00103a1c` (call `FUN_002faea4`); `FUN_006a5f50` (day grid +1 per tile, via `FUN_00613704` + `FUN_006136a8`, caller 0x64da28) | whole-town item / day-grid walks | hard-coded | 7x6 (item topic) | V (existence), not read further |
| `FUN_0027d158` 0x27d17c `mov r4,#7` / 0x27d180 `mov r6,#6`, 0x27d1e8 / 0x27d1f4, buffer of 0x2A entries | generator helper (acre ids) | hard-coded | generator topic | V (existence) |
| `FUN_00202610`: index `y*7 + x` into a byte grid, 0x202680 `cmp r5,#7` (a list of at most 7 candidates, not a size) | generator | hard-coded 7-wide grid | generator topic | V |

Generic (read the map's bounds, nothing to change; V): `FUN_00317148`, `FUN_0075291c`, `FUN_007482bc`,
`FUN_007482d0`, `FUN_002feb00`, `FUN_002fc994`, `FUN_00752b44`, `FUN_00752a80`, `FUN_00581354`, `FUN_00581428`,
`FUN_0075281c` / `FUN_00752820` (16x16 inside an acre), `FUN_005817f0` (free), `FUN_00201ea0`, `FUN_00200ca0`,
`FUN_00202564`, `FUN_002e3bd4` (island: 4x4 bounds built from the constants 3,3; inner 2x2 at 0x2e3d28 / 0x2e3d34).
Map table bookkeeping (`FUN_006a6024`, `FUN_006a694c`, `FUN_006a6b48`, `FUN_006f9638`: room -> table index,
loops over the table indexes 2..0x19, 0x1a..0x1d, 0x20..0x29) has no acre sizes.

### 2.2 Acre models (question 2)

The acre draw object is in the main executable (`FUN_006d01a8` init, `FUN_006d0710` re-place, `FUN_006d0170`,
`FUN_006d00e4`, `FUN_006cf874` ..., 0xA8 bytes each) but has no caller there: its owner, the outdoor background
manager, is in **ModuleOutdoor.cro**, which has no cached decompile (read as ARM from the dump).

| where | what | kind | 9x8 needs | |
|---|---|---|---|---|
| `FUN_004dcc80(matrix, ax, az)` (called by 6d01a8 at 0x6d035c and 6d0710 at 0x6d075c) | translation x = ax * 512 (0x85f2c4), rotation about X by `[3]` of the drum parameters (60, `FUN_0075d150`) * az * pi/180 (0x4dcdcc = 0x3c8efa35) | generic maths, but 60 deg x 6 rows = one full turn | row 6 = 360 deg = the place of row 0, row 7 = the place of row 1. No overflow (sin/cos). Fine as long as rows 6 apart are never drawn together (see streaming below); the drum radius comes from the scene table 0x9516c0 (camera.md): a 8-row drum would need a = 45 and re-bent acre meshes, so keep 60 | V |
| Outdoor 0xccbed0 [+0x43ed0] "create acre (ax, ay)": 0xcccb68 `mov r0,#0x93` / `mul r0,sl,r0` / `add r4,r1,r0,lsl #3` (row stride 0x498 = 7 x 0xA8), `rsb r0,sb,sb,lsl #3` ... `lsl #3` (column stride 0xA8), bounds 0xcccb7c `cmp sl,#7`, 0xcccba0 `cmp sb,#7`, again 0xcccbc0 / 0xcccbcc; then `bl FUN_006d01a8` (0xcccbbc) | acre objects at manager+0x2C, indexed [ay][ax], **7 rows x 7 columns x 0xA8 = 0x2028 bytes** inside the manager object (ends exactly at +0x2054 where the streamer starts) | hard-coded array in a class instance; an index >= 7 is silently dropped from the address sum, so (7,y) aliases (0,y) and (x,7) aliases (x,0) | a 9x8 array elsewhere (72 x 0xA8 = 0x2F40) and every user below changed | V |
| other users of the same stride/bound (`mov #0x93` + `cmp #7`): Outdoor 0xcc0d6c [+0x38d6c] (0xcc0f44..0xcc1030), 0xcc2d68 [+0x3ad68] (0xcc2da4..0xcc2e44), 0xcc2edc [+0x3aedc] (0xcc2f34/54), 0xcc3a38 [+0x3ba38] (0xcc3abc/dc), 0xccbd64 [+0x43d64] (0xccbdd8..0xccbe74), 0xcd4ecc [+0x4cecc] (0xcd4f48..0xcd4fe8), 0xcd5048 [+0x4d048] (ten sites 0xcd5118..0xcd5a24) | get / draw / update / free of acre objects | hard-coded | same | V for cc0d6c, cc2d68, ccbed0, cd5048 (read); the others by the identical instruction pattern (I) |
| `mov #0x93` also in Outdoor 0xcbb408 (0xcbb588), 0xce6a4c (0xce6a84), 0xd060e0 (0xd0610c) | possibly the same array reached from other objects | unknown | check | I (not read) |
| `FUN_0018e740(streamer, ax, ay, acre id)` and `FUN_0018e6bc(streamer, ax, ay)`: `streamer + 8 + ay*0x738 + ax*0x108`, each with `ax < 7`, `ay < 7`; `FUN_002f741c` (7x7 loop over the same array); constructor `FUN_0018e944` (array-constructs 7 rows of 0x738) | acre resource loaders (one g3d ResourceLoader of 0x108 bytes per acre), **7x7 = 0x3288 bytes** at manager+0x2054+8; file `Bg/Outdoor/Models/<name>.bcres` (name from `FUN_006055e0(id)`), loaded with `FUN_00317a50(loader, name, heap = *(streamer+4), align 0x80)` | hard-coded array, same silent aliasing | 9x8 array (72 x 0x108 = 0x4A40) | V |
| callers of the streamer: Outdoor 0xcc1b1c (in 0xcc10c0), 0xcd51bc (in 0xcd5048), 0xccc52c (in 0xccbed0), 0xcd4474 (in 0xcd4438); main 0x2c53ac, 0x2c511c, 0x2c5a04, 0x2c54f0 (I: the indoor twin) | | | | V |
| manager rectangle at manager+0x18 (built in Outdoor 0xcc1bd4 [+0x39bd4] from the current map's width and height; iterated by 0xcc0d6c and 0xcd5048 with the generic iterators `FUN_0074824c` / `FUN_00748284` / `FUN_007481ec`) | which acres exist | generic | nothing | V |
| streaming flag manager+0x15, set at Outdoor 0xcc2cf0 when the room has flag 0x20 (village) and not flag 0x10 | 1 = acres are created only inside the camera window | - | - | V |
| window: Outdoor 0xcccd94 [+0x44d94] computes it every update from the camera target: x -7..+7 tiles, z -8..+3 tiles (tile = 0x85f2cc), converted to acres with `FUN_00307374`, stored at Outdoor data 0xd6405c..0xd64068 [+0xdc05c] (x0, y0, x1, y1); some acre ids shift an edge by 8. Test: Outdoor 0xcccc04 [+0x44c04] (window widened by 1 acre for acre types 0xE/0xF, 0xB/0xC/0xD/0x11 ...); 0xcd5048 creates at most 3 acres per frame (0xcd51f8 `cmp r6,#3`) and calls 0xccbd64 every 0x708 frames (counter manager+0x28, literal used at 0xcd5098; I: that frees the acres left outside the window) | acre models are streamed: normally 1-4 acres live, more with the widened types | generic | nothing; this is what makes rows 0/6 and 1/7 safe to share a drum position | V (window maths), I (number alive) |
| heap: `FUN_0018e6e4(streamer, parent heap, size)` creates the heap "BgModelMgr" (called from Outdoor 0xcc1d70; the size comes from a per-scene table, `[r6,#4]`, not read) and the files are loaded into it; `FUN_004eada4` is called in 0xccbed0 with the constants 0x30000 / 0x20000 near it (0xccc978, 0xccc980) = video-memory placement like the indoor fg file | where acre data lives | - | no growth with the town size because of the streaming | V (heap name, call), I (VRAM placement, sizes) |

Not measured: the size of one acre file (the extracted romfs in work/ has no `Bg/Outdoor`), so "heap and VRAM
per acre" stays open; memory.md's live numbers (StageHeap 12.5 MB free, VRAM A/B 719 / 304 KB free in town, 12 MB
VRAM B in our build) already include the streamed acres.

### 2.3 Collision and height lookup (question 3)

| where | what | kind | |
|---|---|---|---|
| `FUN_00307374` (acre from position, `>> 9`), `FUN_003171b4` (tile, `>> 5`), `FUN_006a69ec` (acre + cell), `FUN_006a6ec0` (acre + cell from tile, `>> 4`, `& 0xF`), `FUN_006a6dbc` (tile centre) | pure arithmetic, no limits; negative coordinates handled | generic | V |
| `FUN_0075291c(map, ax, ay)` -> collision block, used by the whole `FUN_006c5xxx..006c8xxx` family (`FUN_006c5c60`, `006c5ef8`, `006c5fa0`, `006c602c`, `006c62d8`, `006c588c`, `006c5ad8`, `00315788`, `005ce12c`, `002fca6c` ...) | bounds-checked with the map's own bounds; off-map returns 0 | generic | V for the accessors; the family members were checked for size immediates only (none of 7/6 as loop bounds; the `cmp #6` / `#4` / `#0x13` hits in 0x6c61d8, 0x6c62d8, 0x6c6b84, 0x6c6f54, 0x6c778c, 0x6c8478, 0x6c850c are attribute / material values, I) |
| walk resolver `FUN_00708a74` / `FUN_00708000` | call `FUN_00317148` / `FUN_0075291c`; no world-limit immediates found by the scan | generic (I) | I |
| integer world limits 3584 / 3072 / 2560 as immediates (`cmp` or `mov #0xE00 / #0xC00 / #0xA00`) | none used as a world limit in the main executable: the only `cmp #0xC00` are 0x11b40c and 0x4c9720 (not map code), `cmp #0xA00` is the block copy size in `FUN_006a92f4`; `mov #0xA00` hits are the 0xA00 collision size | - | V (scan) |

### 2.4 Player, camera and moving things (question 4)

| where | what | kind | 9x8 needs | |
|---|---|---|---|---|
| `FUN_006f8c9c(min, max)`: copies the table 0x85f7a8 (0x50 bytes, 20 floats) and returns a box. Village (flag 0x20): save byte +0x53480 == 0 -> x 192..3072, z 512..2912; != 0 -> x 512..3392, z 512..2912. Table words: 0x85f7a8 512, 0x85f7ac 2912, 0x85f7b0 192, 0x85f7b4 3072, 0x85f7b8 512, 0x85f7bc 2912, 0x85f7c0 512, 0x85f7c4 3392; the next three sets of four (0x85f7c8: 240, 2912, 192, 3392; 0x85f7d8: -1, 2912, 512, 3072; 0x85f7e8: 240, 1888, 192, 1856) are for flag 0x80000 rooms (picked by two bytes of `*0x95c6d0`) and flag 0x40000 rooms; any other room gets +-10000 | the walking box of the town (beach side decides which x pair) | table in read-only data | x max 3072 -> 4096 (or 3392 -> 4416), z max 2912 -> 3936; per save, so replace the function for big towns | V |
| callers of `FUN_006f8c9c`: `FUN_002528fc` (0x252a18, 0x252ac0, 0x252b6c, 0x252c18, 0x252cc8), `FUN_00254648` (0x2546ac), `FUN_0064eec0` (0x64ef34), `FUN_0068d318` (0x68d334), `FUN_0064f610` (player move, 0x64fd24), `FUN_0070ea84` (0x70eaa4); Outdoor 0xcb9d50 (in 0xcb9c88), 0xcbab74 (in 0xcbaad8) | everything clamped to that box (player; the others not identified) | generic through the function | nothing more | V (call sites), I (who they are) |
| Village module 0xd1b534 [+0x1b534]: position x (+0x14) against 32.0 and 3552.0 (literal 0xd1b678 = 0x455E0000, used at 0xd1b5ac), z (+0x1c) against 32.0 and 3040.0 (literal 0xd1b67c = 0x453E0000, used at 0xd1b5e8), chosen by the sign of the velocity; then calls 0xd00240 | a moving village actor that turns back or leaves at the map edge (7x512-32, 6x512-32); I: a flying thing such as the balloon present | hard-coded floats | 4576.0 and 4064.0 | V (code), I (which actor) |
| `FUN_0052e1ec` / `FUN_0075d178` (the rolling world) and the camera (`FUN_0068ecd8`) | positions are bent relative to the camera target; no town extent in them (camera.md) | generic | nothing | I (from camera.md, not re-read) |
| float literals of town size in the main executable that I did not classify: 3072.0 at 0x6b3350 (`FUN_006b31f4` clamps a value to 0..3072 and passes it to `FUN_004c5110`); 3584.0 / 3072.0 / 1792.0 / 1536.0 / 1024.0 / 512.0 at 0x790864..0x790878 (`FUN_0078ae84`); 512 / 2304 / 1280 at 0x20e07c..0x20e094 (`FUN_0020dbbc`); 1792.0 at 0x6606dc (`FUN_00660670`, a scale factor, not a limit); 1536.0 at 0x2d2d44 (`FUN_002d2c34`, a constructor argument); 2304.0 at 0x306c60 and 0x6e4734 (stored to an object's +0x5C; the same value in Outdoor 0xcd3d18 and 0xca37f0); 2048.0 pairs in data 0x83ddb4 / 0x83ddbc | unknown | - | read before relying on them | I |
| Outdoor: 3072.0 at 0xc94a50 (function 0xc94800), 3200.0 at 0xc946d0 (0xc944fc), 1728.0 at 0xcc2d60 and 496.0 (0xcc2c40) in the manager init 0xcc1bd4, 1680.0 +- 600 in 0xc94800 | objects placed at fixed world coordinates (I: train line / far scenery / sea) | hard-coded floats | move with the map | I (not read) |
| train, ocean, sky / horizon, river sounds | the river / waterfall / sea sound sources are made by `FUN_006d0860` (BsBgSeMgr) from every acre's object list (`FUN_006eedc8(buf, 0xF0, acre id)`), generic over the map bounds, with fixed pools: **50** sources for types 0x72 / 0x70 (obj+0x24, guard `count < 0x32`, an extra one overwrites slot 0) and **10** for type 0x66 (guard `< 10`). The train and the horizon were not found in the main executable (ModuleTrain.cro, ModuleOutdoor.cro; not read) | pools of 50 and 10 | a 9x8 town has more river acres: may exceed 50 | V (sound manager), open (train, sky) |

### 2.5 Field objects, ground items, grass, footprints (question 5) and occupancy (question 6)

| where | what | kind | 9x8 needs | |
|---|---|---|---|---|
| fg bitmaps: `FUN_005a2624` (set; 0x5a2630 `cmp #0x70`, 0x5a2634 `cmp #0x60`), `FUN_005a2708` (clear; 0x5a2714 / 0x5a2718), `FUN_005a2670` (walks the list at fg+0x35A4, then clears the bit in the bitmap at fg+0x35C4 by going into `FUN_005a2708` at 0x5a26f0..), `FUN_00753c94` (test, `x + y*0x70`, no bounds check), `FUN_005a2664` (clear all: 0x5a2664 `mov r1,#0x540`, called three times in the fg tick at 0x59d84c, 0x59d858, 0x59d864) | three bitmaps of **112x96 bits** (4-byte header + 336 words = 0x544 bytes each) inside the fg object at fg+0x35C4, +0x3B08, +0x404C; bit = `x + y*0x70` with whole-map tile coordinates | hard-coded size, inline in the object | 144x128 bits = 576 words each: move them out of the object and replace the five functions. Callers: set 0x59aff8, 0x59c68c, 0x59e6c8, 0x59ce94, 0x59a414, 0x59dc14, 0x59dc38, 0x59dcdc, 0x59ddec, 0x59da90; clear 0x59e6ac, 0x59e77c, 0x59b05c, 0x59e748, 0x59b610, 0x59e0b8, 0x59e6dc, 0x59ad18, 0x59c61c, 0x59ce80, 0x59da30; test 0x59e68c, 0x59daec, 0x59dc7c, 0x59dcec, 0x59a480, 0x59a528, 0x59a5e4. `FUN_00753c94` has no bound: x >= 112 reads the next row | V |
| fg tick `FUN_0059d554`: loop 4 x 10 at 0x59d748 `cmp r4,#0xa` / 0x59d75c `cmp r8,#4` (40 loads of 0x144-byte entries) | resource slots, not per acre (I) | - | nothing (I) | I |
| occupancy grid (question 6): static object at **0x9c7ad4**, 0x1500 bytes: layer 0 = 64 rows x 80 columns of s8 (furniture actor slot, -1 = empty) at `(y-16)*0x50 + (x-16)`, layer 1 = 16x16 at +0x1400; the next object starts at 0x9c8fd4, the actor slot array 0x9c7a14 (0x30 entries) is right before | hard-coded, static BSS | 96 x 112 = 0x2A00 bytes (plus layer 1) in our own memory | V |
| - mapping `FUN_004e960c`: 0x4e9630 `moveq r1,#0x40`, 0x4e963c `moveq r0,#0x50`, village offset `sub ..,#0x10` at 0x4e96dc / 0x4e96e0 (after `FUN_00613718`), bounds 0x4e9704 `cmp r0,#0x40`, 0x4e970c `cmplo r0,#0x50` (layer 1: 0x10 / 0x10 at 0x4e9720 / 0x4e9728) | tile -> cell | hard-coded | 0x60 and 0x70 | V |
| - read `FUN_007457e8` (`cell_y*0x50 + cell_x`, `+0x1400` for layer 1), write `FUN_004e9738`, clear `FUN_004e9894` | the three indexers | hard-coded stride 0x50 and offset 0x1400 | stride 0x70, layer-1 offset 0x2A00 | V |
| - whole-grid clears inline: `FUN_004e1204` 0x4e1238..0x4e1270, `FUN_004e74d8` 0x4e7540..0x4e7574, `FUN_004e9dc8` 0x4e9e48..0x4e9e80 (each `mov r3,#0x50` ... `add ..,#0x1400` ... `cmp ..,#0x40`) | fill with 0xFF | hard-coded | new size | V |
| - callers of the indexers: read 0x4e9a2c, 0x4e9aa0, 0x4e5df8, 0x4e6068, 0x4e7c84, 0x576c64, 0x56fb6c, 0x56fc48, 0x56fc78, 0x4e2438, 0x4e3dec, 0x58fc64, 0x4e0cd4, 0x4e3844, 0x4e7bc8; write 0x575acc; clear 0x576c3c, 0x576c8c. No other function indexes the grid directly (all 37 literal references to 0x9c7ad4 checked for the 0x50 / 0x1400 / 0x40 immediates: only the three clears) | - | - | nothing more | V |
| building byte maps: pointer table 0xab7de4 (4 entries); each map is **0x2A00 bytes = 112x96**, allocated at 0x241494 (`mov r0,#0x2a00`, in `FUN_002413e0`) and 0x243bf4 (`FUN_00243bd0`, entries 1..3), filled with 0xFF by `FUN_002e5a68` (0x2e5a94 `cmp #0x70`, 0x2e5aa4 `cmp #0x60`) / `FUN_002e5ab4` (0x2e5abc `mov r1,#0x2a00`); write `FUN_002e5a4c` (0x2e5a4c `cmp r2,#0x60`, 0x2e5a58 `cmp r1,#0x70`), read `FUN_007206b8` (0x7206b8 / 0x7206c4), `FUN_007206e0` (0x7206e4, 0x7206f4, 0x720710, 0x720718) | "which building covers this tile" (byte = building index, 0xFF none), stamped by `FUN_00527a2c` from a 7x7-tile footprint | hard-coded size; an out-of-range x or y is dropped from the address (aliases column / row 0) | 144x128 = 0x4800 bytes each and the four accessors + two fills; users of the table: 0x23fc84, 0x23ffb8, 0x240028, 0x241414, 0x241d34, 0x242158, 0x243bd0, 0x527a34, 0x5284b8 | V |
| "stepped on" bitmaps: three static bitmaps of **112x112 bits** (0x620 bytes + a dirty byte at +0x620) at 0xaadaf4, 0xaae115, 0xaae736; set by `FUN_00659674` (bounds 0x70 / 0x70, index < 0x3100 at 0x6596c4 / 0x659704), `FUN_0065df50`, `FUN_00660808`, `FUN_006608d8`, `FUN_0067349c`, `FUN_006b0d98`, `FUN_00655ee8` (0x656284, 0x6563d4), the fg item timer `FUN_00594580` (0x5945e8); read by the insect update `FUN_001ec74c` (0x1eca28, 0x1eca48, 0x1eca64) | tiles the player walked / ran on, used to scare insects (I for the meaning) | hard-coded, static; out of range is ignored | harmless if left (insects past x 112 or y 112 never notice the player); 144x128 bits to do it properly | V (code), I (meaning) |
| half-acre grid: static 0x993334, **14 x 12** cells of 2 bytes; `FUN_00699b9c` (entered by a branch from 0x301df0) clears it at 0x699bd8 `cmp r1,#0xe` / 0x699bec `cmp r2,#0xc` and indexes it with bounds 0x69a070 `cmp r6,#0xe`, 0x69a084 `cmp ip,#0xc` (`y*14 + x`); other users 0x29b978 (function ~0x29b8bc, not decompiled) and 0x785ac8 (`FUN_007856dc`) | one cell per 8x8 tiles of the 7x6 map; uses `FUN_002fca6c` (bridge) and `FUN_006136e8` | hard-coded, static | 18 x 16 | V (sizes), purpose not read |
| grass wear: map+0x28 -> save +0x6480, 0x4000 bytes (`FUN_00613758`; `FUN_006137d8` and `FUN_006138a4` clear 0x4000) | I: 128 x 128, one byte per tile, laid out as a texture ("Bg/Outdoor/Textures/GrassBaldness.bcres" is loaded next to it in `FUN_002e3bd4`); the indexing code was not found | hard-coded size | 144 columns do not fit 128 (I) | V (size), I (layout) |
| water | drawn from the acre models' own m_ocean / m_river / m_fall materials (`FUN_006d01a8`, `FUN_006cfb1c`); no per-acre array found | generic | nothing | V |
| ground items (`FUN_0058f558`, `FUN_00590298`, lists fg+0x35AC / +0x35B8) | per item, no per-acre arrays seen | generic | nothing | I (from ground_items_fg.md + the scan) |

## 3. Data sizes and encodings that overflow

| what | now | limit | 9x8 |
|---|---|---|---|
| acre object array (Outdoor manager +0x2C) | 7x7 x 0xA8 | ax < 7, ay < 7 | needs 9 x 8 |
| acre resource loader array (streamer +8) | 7x7 x 0x108 | ax < 7, ay < 7 | needs 9 x 8 |
| collision blocks (map+0x24) | 42 x 0xA1C = 0x1A8F0 | none (heap) | 72 x 0xA1C = 0x2D7E8 (+0x12EF8 from the map heap `*DAT_006a6944`, heap not identified) |
| occupancy grid 0x9c7ad4 | 64 x 80 + 16 x 16 bytes | x-16 < 80, y-16 < 64 | 96 x 112 |
| fg bitmaps (3) | 112 x 96 bits | x < 0x70, y < 0x60 | 144 x 128 |
| building byte maps (4) | 112 x 96 bytes | x < 0x70, y < 0x60 | 144 x 128 |
| stepped-on bitmaps (3) | 112 x 112 bits | x, y < 0x70 | 144 x 128 |
| half-acre grid 0x993334 | 14 x 12 x 2 bytes | 0xE, 0xC | 18 x 16 |
| grass wear | 0x4000 bytes | 128 x 128 (I) | 144 x 128 |
| sound sources of BsBgSeMgr | 50 + 10 | counts | more river / sea acres |
| drum | 6 acre rows per turn | - | rows 6, 7 overlay rows 0, 1 |
| tile coordinates | ints everywhere in this topic; the fg and building grids use `x + y*0x70` | - | stride changes to 0x90 |
| world coordinates | floats; x up to 4608, z up to 4096 | no fixed-point seen here | fine |

## 4. Open questions

1. Is anything drawn beyond the streamed acre window (far cliffs "m_cliff_far" / "m_grass_far", the sea, the
   horizon)? If yes, rows 6-7 would show over rows 0-1 at the drum seam. Needs a look in game.
2. How many acre objects are alive at once and how big one `Bg/Outdoor/Models/*.bcres` is (heap "BgModelMgr"
   size; the extracted romfs lacks the folder). Read the heap live.
3. Where the acre window crosses row 5 -> 6 the window is 11 tiles deep: check that rows 0 and 6 are never both
   inside it (they are 6 acres apart, so only through the "widened" acre types; I: no).
4. The three other `mov #0x93` sites in the Outdoor module (0xcbb588, 0xce6a84, 0xd0610c) and the float sites
   listed in 2.4 need reading; so do ModuleTrain.cro, ModuleRealVillage.cro and the rest of ModuleOutdoor.cro
   (only scanned for calls into the map API and for town-size floats; RealVillage and Village had no other hit).
5. The grass-wear layout (128x128?) and its reader.
6. Which actors use the callers of `FUN_006f8c9c` other than the player, and which actor is Village 0xd1b534.
7. Functions that call the map API and compare with 7 / 6 / 5 / 4 but were not read (most are state or type
   values, not sizes; listed so nothing is silently dropped): 0x16dad0, 0x173bac, 0x174014, 0x1e46e8, 0x20fe78,
   0x225bf0, 0x23fc84, 0x2aace8, 0x2ab86c, 0x317fd8, 0x4e3a7c, 0x4e4d7c, 0x4e7f28, 0x4e9a78, 0x526ea0, 0x535ab0,
   0x562154, 0x56ea04, 0x570f10, 0x573aec, 0x588aac, 0x59ac94, 0x59c364, 0x59fa24, 0x5ba02c, 0x62d970, 0x654c70,
   0x656f74, 0x65b5ec, 0x65ff68, 0x664270, 0x66c974, 0x685478, 0x690674, 0x690fb8, 0x691cb4, 0x692504, 0x692afc,
   0x69c890, 0x6fa1fc (0x6fa2e8 `cmpne #5`, 0x6fa2f0 `cmp #7`), 0x713d94, 0x7500c8, 0x7cb3c0, 0x7cc1c0, 0x7ccfc8.
   In the Outdoor module: 0xc90408, 0xcc75b4, 0xcc7aa8, 0xcde1a0, 0xce2d24, 0xcebc94 (both `cmp #7` and `cmp #6`).

## Corrections and additions from building it (2026-12-18)

- Ground models: every acre of the village is loaded, not only the ones near the camera. The outdoor module's
  background manager (vtable 0xd1e0b8 in the dump at 0xc88000; start 0xcc1bd4, update 0xcd5048, acre creation
  0xccbed0) loads the acres in view at start and the rest three per frame; the camera window only decides what is
  drawn. Its acre objects are a [7][7] array of 0xA8 bytes at +0x2C and its file streamer (main exe class, heap
  "BgModelMgr") sits at +0x2054 with a [7][7] array of 0x108-byte loaders; row indexes of 7 or more fall back to
  row 0 in the inline index code (`cmp row, #7`).
- The manager's heap sizes come from a table in the module (address in the literal at dump 0xcc2180): four rows by
  scene kind, four sizes each: the whole heap ("BgHeap", from StageHeap), the model files ("BgModelMgr"), the
  resources ("ResourceMgr") and the view objects ("BsOutdoorViewMgr"). Village row: 0x202800, 0x16b800, 0x3e800,
  0x4b000. All four are sized for 42 acres; a model that does not fit gives a null model and null reads in the
  material animation code (0x4eca40, 0x4ec900).
- The village map object and its 42 collision blocks (0xA1C bytes each) come from FieldHeap (0x133000 bytes, size
  literal at 0x100244), with almost nothing to spare.
- The half-acre grid (0x993334, 14 x 12 cells of 2 bytes) is filled by the function at 0x699b9c..0x69a208 for every
  acre of the current map: the write at 0x699f38..0x699f44 has no row limit (only the neighbour-cell updates at
  0x69a070 / 0x69a084 are bounded). Directly behind the grid, at 0x993484, is a static 16 x 16 path window object.
  The grid is read by the route search at 0x29b8bc (it copies the cells into its own node array).
- The shadow map manager (start 0x264730, heap "BsShadowMapMgr" of 0xf000 in the village, literal at 0x264768)
  builds a piece of shadow geometry per map acre in 0x7ccfc8 (village), 0x7cc1c0, 0x7cb3c0.
- The playable-acre rectangle (1,1)..(5,4) is a static made by 0x62d4e0. Its 13 users (0x1dba70, 0x1dbc04,
  0x1dc1c0, 0x1dc6e8, 0x1dc87c, 0x1dcb90, 0x1dcea4, 0x1dd05c, 0x1dd338, 0x1dd4ac, 0x1dd99c, 0x1ddcb4, 0x1ddfcc)
  each collect the acres that suit them in a fixed list of 20 (list setup 0x810aa0), then shuffle. Callers: the
  first houses (0x240c80), 0x242880, 0x308b84..0x308cc0 and 0x70471c..0x704d44.

## The rolled world has a period of six acre rows (2026-12-18)

- Outdoors the ground is drawn rolled on a drum. Flat to rolled (FUN_0075d178, reached through FUN_0052e1ec) turns
  z into an angle with a period of 3072 units = six acre rows: a regular town is exactly one turn. A taller town
  goes round further; drawing is periodic, so it still looks right. (V)
- Rolled back to flat is FUN_0052e3ec(out, in): when the world is rolled (FUN_005b4c94) it tail-calls 0x75d24c with
  the drum's numbers (FUN_0060c5c4: [0] radius, [3] degrees per acre = 60, [4] units per acre = 512): the angle from
  atan2 as 0..360 degrees, so the z it answers is always within 0..3072. For a point in acre rows 6..9 that is 3072
  too far north. Otherwise it copies. (V)
- Users of the inverse: FUN_0070ac68(model, out, joint, flag) = a joint's place (flag 1 = flat), about 30 callers, and
  some 25 direct callers. The model keeps its own flat place at +0x84..+0x8c (set by FUN_001ac6e8). The player's
  per-frame bone places (player +0x424, +0x454, +0x460) come from it; +0x460 is where the push cylinder that other
  actors collide with is placed, and +0x424 is followed by the camera in some player states (doors). (V for the
  chain; the villagers' look-at target using the same bones is inferred.)
- Seen in play before the fix: in the south half villagers walked through the player and did not face them, and
  the camera showed the far north edge for a moment when entering or leaving a tent or house.
- Fix: hooks on 0x52e3ec and 0x70ac68 (port_bigtown.cpp, "the rolled world, back to flat"): the answer's z is moved
  by whole turns to the one nearest a reference: the model's flat z for a bone, the local player's z otherwise.
  Only for the tall village; a regular town's z never changes.
- Not the cause (checked): the push manager (all pairs, no grid), the movement resolver's collider lists, the
  80 x 64 occupancy grid (furniture), the 112 x 112 bit grid (stepped-on bits), the player state packet.
- Open: two things six rows apart share a place on the drum; only culling keeps them from being drawn together.

## The window of drawn acres (2026-12-18)

- Outdoor dump 0xcccd94 makes the window every frame from the camera target (object +0x1a4, then +0x24..+0x2c):
  x - 7 tiles .. x + 7 tiles, z - 8 tiles .. z + 3 tiles (one tile more to the south in one case), each turned into
  an acre index by FUN_00307374 (units >> 9), stored as x0, y0, x1, y1 at the module's data 0xd6405c. So the units
  are acres, not tiles.
- Then, by what FUN_00605618 says about the ground at the camera (values 0x25..0x3a, a jump table at 0xcccebc),
  one of two cases moves edges by eight acres: x1 += 8 and y0 -= 8, or x0 -= 8 and y0 -= 8: "everything to the
  north, and to one side". In a regular town that is at most the whole town.
- The draw test 0xcccc04 reads the window and may add one acre on each side for some acre types.
- Other readers of the window: Outdoor dump 0xcc25c4, 0xcc35cc, 0xcccd78, 0xcd58e8 (literals). A second rectangle
  at 0xd6406c.. is made right after (x +- 3 tiles, z - 10 tiles ..) and is not widened.
- In a tall town, seen in the running game at a spot in rows 7 / 8: window (-7, -1, 2, 8): rows 1 and 2 were drawn
  on the same place of the drum as rows 7 and 8 (the far north "popping in"). Fix: after the window is made (dump
  0xcccf50) y0 is kept >= y1 - 3 (port_bigtown.cpp DrawWindow); with the test's extra acre that is six rows, one turn.

## The sea's rope of buoys, and what is culled how (2026-12-18)

- BsBuoyMgr (outdoor module; model sobj_buoy). Its set-up (dump 0xd03a20) copies a 0x40-byte block from a table in
  the module's data (dump 0xd63e50) to manager +0x174: four corners of 12 bytes (x, z as floats, yaw as u16) and
  the buoys per side at +0x1a4, +0x1a8, +0x1ac. Village blocks: sea in the west (table +0x20): (162, 508),
  (162, 2942), (3102, 2942), (3102, 2190), counts 5, 20, 20 (east stub, south, west); sea in the east (+0x60):
  (482, 2190), (482, 2942), (3422, 2942), (3422, 508), counts 20, 20, 5. A side's array holds 30 buoys of 0x28
  bytes. A buoy's height is a constant, not the ground's. (V)
- A buoy shows when its tile is within the camera target's tile x +- 10, z -16..+5; the rope between them tests
  flat distance too. (V) So the rope seen on the sand of a tall town was the stock south side at row 5.75, not an
  alias. Fix: at the loop head after the copy (dump 0xd03c74, first pass) the corners with z > 1024 move down by
  the extra rows and the 20-buoy long side gets 30 (port_bigtown.cpp BuoyRope).
- A wider town will need the east corners' x moved the same way.
- Culling elsewhere (read, V unless marked): players by a flat box (x +- 13 tiles, z -20.5..+7 tiles) in
  FUN_00762074; other actors through FUN_0075256c (flat box; that these are the villagers is I); buildings are made
  only inside a flat box (FUN_006495c8, FUN_007525fc); ground items only exist inside a flat tile window (item
  manager +0x354c / +0x3560, FUN_0059bc48, FUN_00594c54). Frustum-only tests in rolled space exist (FUN_001f499c
  for "spawn out of sight", FUN_007526bc for an actor's on-screen bit) but are not what decides drawing.
