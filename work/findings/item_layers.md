# item_layers — item layers, "things on top of furniture", footprints, placement validity

All addresses USA Welcome amiibo. "Read" = I read the decompile/disassembly end to end. "Inferred" is marked.
Scratch scripts: `work/findings/scratch_item_layers/` (`fp.py` footprint tables, `rooms.py` per-room layer count).

## 1. Summary

- A map is a grid of acres; each acre is 0xC bytes `{u16 id; pad; u32* layer0; u32* layer1}`. Every tile
  accessor does `if (layer < 2) p = *(acre + 4 + layer*4); if (p == 0) return 0`. House rooms get two
  heap-backed layers. **Town acres are created with `layer1 = NULL`**, so in town every layer-1 read
  returns NULL and every layer-1 write returns 0 without writing. No clamp, no out-of-bounds; it just fails.
- The occupancy grid has the same split: layer 0 is 64x80 bytes, layer 1 is only 16x16 bytes, and the
  per-room "max layer" (`FUN_005b41e8`) is 0 for the village, so layer-1 lookups return "no actor".
- "On top of furniture" is purely a layer-1 feature: base must be item category 1 (has a surface), the
  placed item category 2 or 3, base idle, layer-1 tile empty. Height = base Y + a signed byte from
  ItemIndoor.bin. Children are linked to the base while it moves and re-written at the new tile on commit.
- Outdoors it cannot work without new storage: the town save grid is exactly one u32 per tile (20 acres x
  0x400 bytes) and the base tile word is fully used. Also needs a bigger layer-1 occupancy grid.
- **Real bug found (high confidence): Display of a multi-tile piece never checks its extra footprint
  tiles.** The actor's init writes filler 0x7FFC with the raw map setter, overwriting whatever is on the
  neighbouring tiles (tree, flower, another item) and ignoring terrain. Pushes and rotations ARE checked.
- Wall-type furniture (119 items, category 4/5) is offered "Display" by patch I but gets the indoor
  wall-mount treatment in town (actor Y = 0). Medium confidence it renders wrongly/underground.
- `FUN_004e6f74` (footprint clear) aborts outdoors right after its failed layer-1 clear, so stock
  `FUN_0059e65c` (ground-object refresh of the vacated tile) is never reached on a push. This is the root
  cause of the "leaf left on the old tile" symptom that the frame-hook sweep works around.
- The anchor tile of a Display goes through the stock outdoor drop check, so water/cliff/building rules
  are applied to it correctly.

## 2. How it works indoors

### 2.1 Map object and layers (read)

`FUN_006a5e34()` = `*(0x9b4a24)` = current map. Table `0x9b4a24[i]`: [0] current, [1] village (7x6 acres),
[2..0x19] the 24 player-house rooms (1x1 acre each), [0x1a..0x1d] 1x1, [0x1e] island (`FUN_006a6840`).
Map: `+0..+0xc` acre bounds, `+0x20` acre array (0xC each), `+0x30/+0x34` owned layer buffers.

Tile pointer, `FUN_0075281c(acre, tx, ty, layer)` (used by `FUN_002feb00`, `FUN_00752b44`; the writer twin
is `FUN_00752820` via `FUN_0057bce0` <- `FUN_002fc994`):

(decompiled excerpt removed)

Layer pointers are set only by `FUN_0057bc20(acre, l0, l1)` (`acre+4 = l0; acre+8 = l1`).

### 2.2 House room storage (read)

Save accessor `FUN_002fae84()` returns file base + 0x80. House block for player p:
`FUN_00317ee0(base + 0x5d880, p)` = `+ p*0x1228` (0x245*8); room r: `FUN_00317efc` = `house + 0x18 + r*0x302`.
Room struct (0x302 bytes):

| offset | size | content | accessor |
|---|---|---|---|
| +0x1e | 1 | room size level | `FUN_006fae98` |
| +0x22 | 0x40 | on/off state bitmap: 2 layers x 16 rows x u16 (bit = tile x) | `FUN_005826e8` -> `FUN_00319aa4` / `FUN_00582b1c` |
| +0x62 | 0x190 | layer 0 items, 10x10 u32 | `FUN_00720358(room,x,y,0)` = `room + y*0x28 + x*4 + 0x62` |
| +0x1f2 | 0x100 | layer 1 items, 8x8 u32 | `FUN_00720358(room,x,y,1)` = `room + y*0x20 + x*4 + 0x1f2` |
| +0x2f2 | 4 | wallpaper item (kind 3) | `FUN_0072031c` |
| +0x2f6 | 4 | flooring item (kind 4) | `FUN_007203f0` |

Wall items are ordinary layer-0 items (category 4/5) on the tiles along the walls; rugs are the flooring
item plus "flat" furniture (ItemIndoor byte 4 bit 2). There is no separate wall or rug grid.

The room's map does not point into the save. `FUN_006a6408` (0x6a65c0-0x6a6658) copies save -> map with
the item setter: layer 0 tile (x,y) of the save goes to map tile (x+3, y+4), layer 1 (x,y) to (x+4, y+5):

```
0x6a65dc: bl 0x720358 (room, x, y, 0) ; add r3,r5,#4 ; add r2,r4,#3 ; str fp(=0),[sp] ; bl 0x57bce0   ; 10x10
0x6a6628: bl 0x720358 (room, x, y, 1) ; add r3,r5,#5 ; add r2,r4,#4 ; str sl(=1),[sp] ; bl 0x57bce0   ; 8x8
```

Rooms that own their buffers get them from `FUN_005810ac(map, heap, w, h, maxLayer)`: one `w*h*0x400`
buffer per layer at `map+0x30+layer*4`, then `FUN_0057bc20(acre, l0, l1)` for every acre.

### 2.3 Occupancy grid and per-room layer count (read)

Grid object `FUN_004e0cb0()`. `FUN_007457e8(grid, x, y, layer)`:

(decompiled excerpt removed)

`FUN_004e960c` maps tile -> grid cell; layer 1 is bounded to 16x16 (`(code removed)`).
`FUN_005b41e8(room)`: room descriptor `+8 -> +0xc` byte; with no descriptor it is 0 for village-flag rooms
and 2 (= disabled) otherwise. Dumped for all rooms (`rooms.py`): house rooms 3..0x26 etc = 1; town 0 and
title 0x5e = 0; campground 0x9f/0xa0 = 0; island 0x68 = 0.

Actor side: `actor+0x7b4` = layer (copy of placement `+7`, set in `FUN_0056ea04`), `actor+0x304` = slot index,
`actor+0x5f0` = Item.bin record, `actor+0x5f4` = ItemIndoor.bin record (5 bytes),
`actor+0x75c/+0x760` = cached anchor tile x/y (-1 = unknown; filled by `FUN_0075127c`, which scans the
footprint for the tile that holds a furniture item — this is the game's own answer to "+0x5e8/9 go stale").

### 2.4 Item categories and "can it go on top" (read; data checked against Item.bin)

Item.bin record (0x1E, index = id-0x2000, no file header): `+0x11` kind, `+0x17 & 0xf` footprint type,
`+0x19 >> 4` category (`FUN_0074870c`). ItemIndoor.bin (5 bytes/record, `FUN_00535a1c`): `+3` s8 top-surface
height, `+4 bit2` flat/walk-over (`FUN_00750894`), `+2` s8 wall height.
Counts for IDs 0x29DF-0x30CB: category 0 = 1018 (plain floor), **1 = 194 (has a surface; heights 2..32)**,
**2 = 263 and 3 = 179 (may sit on a surface)**, 4 = 99 and 5 = 20 (wall items, `FUN_00748534`).

The validity check is `FUN_00692afc(out, x, y, rot, Item*, layer, playerX, playerY, playerRot, mode)`;
returns 0 = ok (and fills the placement struct), 3/4/5 = refused. `FUN_00692504` (indoor "Place in room")
calls it for 5 candidate tiles x 4 rotations, **layer 1 first, then layer 0** (`(code removed)` runs 1 -> 0).
Layer-0 rules per footprint tile: tile exists, `FUN_002fcaf4` (empty = 0x7FFE), `FUN_00300298(x,y,0)`
(collision attribute), not the player's own tile; wall items instead need `FUN_005ce104` (wall side) to
match the rotation. Layer-1 rule:

(decompiled excerpt removed)

Dropping (not placing) onto furniture: `FUN_005985c4` (drop-tile finder, Vapecord DROPCHECK) tries
`FUN_004e36c0(x,y)` first when the room has flag 8 and reports layer 1 through `(code removed)`:

(decompiled excerpt removed)

Y/A target search `FUN_00692160(out, x, y, layer, ...)` takes the layer too. A base with something on it
is not a pickup target (`FUN_00750ed0` = "any footprint tile has a non-empty layer-1 item").

### 2.5 Height and following the base (read)

- Spawn position `FUN_005741e0`: layer 1 -> `y = FUN_004e9fe8(x, y)` = `FUN_00751d00(base)` =
  `base.y (+0x18) + (s8) ItemIndoor[base][3]`. Layer 0 -> `FUN_006c602c` terrain/floor height, **except wall
  items, which get y = 0**.
- When the base starts moving, `FUN_00571d28` (from `FUN_0056e24c`) links each layer-1 actor above it:
  child `+0x60c` = parent slot, `+0x60e` = relative yaw, `+0x610..+0x618` = position in the parent's local
  space; parent `+0x61c[4]` = child slots, `+0x62c` = count. `FUN_00751a64` then builds the child matrix as
  parent matrix x local offset, so it rides along in pushes, pulls and rotations.
- The can-move check `FUN_00576280` refuses while a child is not idle:
  `(code removed)`
- Commit `FUN_00575fc4`: `FUN_00576b10(base,1,1)` (clear old footprint, both layers), `FUN_00575824(base,...)`
  (write new), then `FUN_00575824(child,1,delta,rot,1)` for each of the 4 child slots. Links are dropped in
  `FUN_00572530` / `FUN_0056fee8`.

### 2.6 Footprints (read; tables dumped with `fp.py`)

Type = Item.bin `+0x17 & 0xf` (`FUN_00305570`), rotation = flags >> 14 (`FUN_0076936c`).
Table `0x9529fc[type]` -> `{int(*offs[4])[2]; u8 count @+0x10}`; `FUN_004e5924`/`FUN_004e6f74` walk it.
Tile 0 gets the item, the rest get filler `*(0x95bfe0)` (0x7FFC); clearing writes `*(0x95bfdc)` (0x7FFE).

| type | tiles | count in 0x29DF-0x30CB | offsets (dx,dy) rot 0 / 1 / 2 / 3 |
|---|---|---|---|
| 0 | 1x1 | 1215 | (0,0) |
| 1 | 1x2 | 418 | +(1,0) / +(0,-1) / +(-1,0) / +(0,1) |
| 2 | 2x2 | 114 | (1,0)(0,1)(1,1), same for all rotations |
| 3 | 2x3 | 6 | rot0: (-1,0)(1,0)(-1,1)(0,1)(1,1); rotates |
| 4 | 3x3 | 20 | all 8 neighbours |

There is no half-tile storage. Half-tile is only a model offset: 1x2 is drawn 16 units (half a tile) along
its long axis (`actor+0x5cc`, set in `FUN_0056ea04` from `*0x85f2d4 = 16.0`), 2x2 at (+16,+16)
(`FUN_005741e0`). The layer-1 8x8 grid uses the same whole-tile pitch.

## 3. Differences outdoors

| # | what | where | effect a player would see | conf. |
|---|---|---|---|---|
| 1 | Town acres have no layer 1 | `FUN_006a6408` 0x6a64d8: `mov r2,#0 ; mov r1,r6 ; bl 0x57bc20` (same at 0x27cadc, 0x525f8c) | Nothing can be stored on top of furniture. `FUN_002feb00(map,x,y,1)` = NULL, `FUN_002fc994(...,1)` = 0, `FUN_00168868(x,y,1,...)` silently does nothing (it also reads the layer-0 tile for its watered-bit handling regardless of the layer argument). Layer >= 2 is rejected by `(code removed)`. | high |
| 2 | Occupancy layer 1 disabled and too small | `FUN_005b41e8` returns 0 for room 0; `FUN_004e960c` layer-1 dims 0x10 x 0x10; grid bytes at `+0x1400` | `FUN_004e9a28(...,1)` = 0 always. Even if enabled, the village mapping (`x-16`, `y-16`) would only cover tiles 16..31. | high |
| 3 | Drop-onto-furniture gate | `FUN_004e36c0`: `(code removed)`; three flag-8 tests in `FUN_005985c4` | Outdoors a drop next to a table never offers the table top. Correct for now (no storage). | high |
| 4 | **Display does not validate extra footprint tiles** | Spawn path is frame hook -> `FUN_00691544` + `FUN_006904b4` -> `FUN_0056ea04` -> `FUN_00575824` -> `FUN_004e5924`, which does `(code removed)` for every footprint tile with no emptiness or terrain test (indoors `FUN_00692afc` did that beforehand). Same on every town load via `FUN_0068fbf0`. | Displaying a couch/bed/3x3 piece with something on the neighbouring tile(s) replaces that item's map word with 0x7FFC: a flower, tree, dropped item or another piece's tile is destroyed (and it is saved that way). Extra tiles can also land on water, cliff edges, building tiles. Rotation is always 0, so 1x2 extends to x+1, 2x2 to x+1/y+1. | high (code); effect on trees etc. needs one live test |
| 5 | Wall items offered for Display | Patch I accepts all of 0x29DF-0x30CB; `FUN_005741e0`: `(code removed)` (0.0). The floor-standing variant is gated by `FUN_004e58e8(room)` = flag 0x10000000 or rooms 0x55/0x2b/0x67 (`FUN_0057322c`, `FUN_00750a48`) | The 119 wall-category items (clocks, wall shelves, 0x29E9, 0x29F4...) spawn at y = 0 instead of ground height (ground is ~112-144), i.e. buried/invisible but occupying the tile. | medium (patch H's matrix path not traced for this case) |
| 6 | Footprint clear aborts after the failed layer-1 clear | `FUN_004e6f74`, called with `(code removed)` from the move commit (`0x576060: mov r2,#1 ; bl 0x576b10`): `0x4e710c: bl 0x2fc994 (layer 1) ; 0x4e7118: beq 0x4e71ec` | The old tile is cleared (each tile is handled by its own `FUN_00576b10` iteration, so fillers do go), but `FUN_0059e65c(x,y,1)` at 0x4e7144 is never reached (nor the multiplayer packet `FUN_006249b0(0x50,...)` at the end of the function). Stale leaf object on the vacated tile — the symptom the sweep fixes. | high (code), medium (that it is the only cause) |
| 7 | No on/off state storage outdoors | `FUN_005826e8(0)` returns 0 for the town, so `FUN_00319aa4` is a no-op and `FUN_00582b1c` returns 0 | A lamp/TV/etc. switched on outdoors comes back in state 0 after a reload (`FUN_0056ea04` reads the bit for mode-0 spawns). Indoors it is saved in the room's 0x40-byte bitmap. | high (code), medium (visible effect) |
| 8 | Facing on placement | Indoors `FUN_00692504` derives rotation from the player yaw (`(code removed)`) and tries 4 rotations; the mod passes rotation 0 (`strb r0,[r4,#10]`) | Displayed furniture always faces the default direction instead of facing the player. Already noticed by the user. | high |
| 9 | Push/rotate checks vs the drop check | `FUN_00576280` / `FUN_0056fa68` test every destination tile with `FUN_002fcaf4` and `FUN_00300290`; the drop check `FUN_00164ea8` additionally tests `FUN_005a06d4` (locked tiles), `FUN_0076600c` (a reserved-tile list) and other players within a radius | Terrain is equivalent: `FUN_00300290` and drop mode 0 `FUN_00300298` use the same attribute table `0x95dd1a` bit 1, which already excludes the attributes `FUN_002fca6c` rejects (2, 3, 4, 0xf8, 0xa2-0xa5 all have the bit clear). Only the three extra lists are skipped; matters mostly in multiplayer. | high (table read), low impact |

Not a difference (checked): the Display anchor tile. Command 0 goes through `FUN_005985c4` ->
`FUN_00164ea8(x, y, 0xa5, mode, 1)` then, for flag-4 rooms, `FUN_006140b8(x, y, playerPos)` (within one
tile, line trace, height). Pushes across height changes are refused by `FUN_00576280`
(`(code removed)`), which is static code and applies
outdoors.

## 4. What a fix would take

Cave space: 0x794 of 0x850 used, about 0xBC bytes (47 instructions) left.

- **#4 footprint validation (recommended).** In patch K, before setting PLACED_MARK, validate the footprint
  and fall back to an ordinary leaf drop when it fails. Two options:
  (a) reuse the game's validator: `FUN_00692afc(buf, x, y, 0, Item*, 0, -1, -1, 0, 0)`, mark only if it
  returns 0 — about 14 instructions (6 stack args). Outdoors it passes its first gate because
  `FUN_00535a1c(item)` is non-zero; it tests every tile for exists / empty / `FUN_00300298`. It refuses wall
  items outdoors (wall-side attribute is 0 -> returns 3), which would fix #5 for free. Risk: for the 70
  items with Item.bin `+0x1c` bit 2 it calls `FUN_00284ee4` (room door position) — behaviour in town not
  traced; needs a live test.
  (b) hand-written loop over `0x9529fc[type]` rot 0 calling `FUN_002feb00` + `FUN_002fcaf4` +
  `FUN_00300298` — about 30 instructions; fits only if something else is trimmed.
  The anchor tile is still empty when K runs, which is what both options expect.
- **#5 wall items** if (a) is not used: reject categories 4/5 in patch I (`ldrb [rec,#0x19] ; lsr #4 ;
  cmp #4`), about 6 instructions including the record lookup `FUN_005361a8`; or redirect the flag test in
  `FUN_004e58e8` (the `bl 0x2f74e0` at 0x4e58f8) to the existing flag||outdoor cave, 1 instruction, to get
  the campground "stands on the floor" behaviour — untested, and `FUN_005741e0` would still give y = 0
  before `FUN_0057322c` fills `+0x7a8..+0x7b0`.
- **#6** one instruction: `0x4e7118: beq 0x4e71ec` -> `beq 0x4e7138`, so a failed layer-1 clear still runs
  `FUN_0059e65c(x, y, 1)` and continues the loop. Harmless indoors (layer-1 writes do not fail there). Could
  let the per-frame leaf sweep be reduced; needs a live test first.
- **#8** read the player yaw in K and store `((yaw >> 12) * 0x10000000 + 0x20000000 >> 30) + 2 & 3` in
  mailbox +10 — about 6 instructions. Must then validate the footprint for that rotation (#4).
- **#7** needs storage (640 bits for the playable town). None available; leave.
- **#1/#2/#3 items on top outdoors** — not feasible without new save storage. Needed:
  1. a layer-1 buffer for the 20 town acres (0x5000 bytes RAM) wired in at 0x6a64d8, or a sparse table;
  2. persistence: the town grid in the save is exactly 20 x 0x400 bytes at file offset 0x534D8 (file =
     accessor base + 0x80; checked against the user's pot at 0x5727C = tile (25,70)); the base tile's u32 is
     full (15-bit id + mark, 14 customisation bits, 2 rotation bits). Smallest design is a side table of
     <= 38 entries x 8 bytes, but no free save region is known;
  3. `FUN_005b41e8` returning 1 for room 0, and a 64x80 layer-1 occupancy grid (0x1400 bytes) with the
     dims in `FUN_004e960c` and the `*0x10 + 0x1400` indexing in `FUN_007457e8` / `FUN_004e9738` /
     `FUN_004e9894` changed;
  4. gates: `FUN_004e36c0`, three in `FUN_005985c4`; patch K/L made layer-aware (K's hook
     `FUN_00168868` applies the layer-0 tile's watered bit to whatever is written);
  5. far more code than the remaining cave space.
  The height and follow-the-base logic (2.5) is static and room-independent, so it would work as is.
  Speculative only: filler tiles of multi-tile bases carry 16 unused flag bits (id compares mask `&0x7fff`),
  enough for a 13-bit item index + 2-bit rotation, but that loses the top item's customisation, does not
  cover 1x1 bases, and no code path would read it.

## 5. Open questions (live tests)

1. #4: Display a 1x2 couch with a flower or dropped item on the tile to its right (x+1), then
   `tools/map.py near X Y`: expect the neighbour's word replaced by 0x00007FFC. Repeat next to a tree and
   next to water.
2. #5: Display a wall item (e.g. 0x29E9) in town; read the actor's `+0x18` and `+0x564`. Expect 0.0.
3. #6: with the one-instruction patch, push a piece with the frame-hook sweep disabled and see whether the
   old tile's leaf disappears on its own.
4. Option (a) of #4: does `FUN_00692afc` return 0 in town for a plain 1x1 item on open grass, and what does
   it return for an item with Item.bin `+0x1c` bit 2?
5. Whether the 0x1428 bytes between the end of the town grid (file 0x584D8) and the next accessor
   (`FUN_00613758`, file 0x59900) are free — not examined; relevant only if side storage is ever wanted.
6. #7: switch a lamp on outdoors, reload the town, check whether it is still lit.
