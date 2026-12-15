# pattern_under: items and furniture on top of a placed ground pattern (2026-11-10)

User request: drop items onto placed patterns, and Display furniture on placed patterns outdoors.
Code: blob/under.c, hooks in tools/build_mod.py section AN, jump-table slots 129-132 (blob/start.S).
Status: built, boot test passed, installed on PC. NOT yet tested in game.

## Why it needs storage
A placed pattern is map item 0x9d on layer 0 (design_storage.md), so it fills the tile's one item word. Layer 1 is taken
by table tops (layer1.c) and furniture code treats a layer-1 word as "something on this piece". So the pattern's word
leaves the map while something is on it:
- table in the save at buffer offset 0x5C900, 1 KB (grass-wear rows 96..103, never written: town_layer1_storage.md §5;
  the table tops use 0x5CD00..0x5D500): {u32 "UNDR"; u16 count, ver; {u8 x, y; u16 flags}[254]}. It lives only in
  the save buffer, so it is saved, loaded and swapped with the town by the game itself. No blob BSS.
- the stock game ignores it: without the mod a covered pattern is simply gone, the item on it stays.

## The pieces (V = read in the disassembly)
- "Tile empty" says yes for a pattern (c_drop_empty / c_ftr_empty), only in the village, not in a dream town or with
  other players, and only while the table has room:
  - drop check FUN_00164ea8: `bl 0x2fcaf4` at 0x164f70, r8 = mode (V). Mode 0 only (an item lands: pocket drop,
    Display, fruit, rock bells...). Mode 1 (FUN_00596bcc) and mode 2 (placing a design, FUN_005982d8) keep stock.
  - Display's footprint check FUN_00692afc: 0x692cac, 0x692d28. Move check FUN_00576280: 0x576800, 0x576850,
    0x57686c, 0x5768d0 (layer-0 tiles; 0x576798 is the layer-1 one, left). The rotate check FUN_0056fa68 tests the
    occupancy grid for layer 0, not the map, so it needs nothing.
- Keeping the pattern (und_keep): c_map_set (hook K, every FUN_00168868 write) and c_tile_set (the `bl 0x2fc994` at
  0x4e5a90 in FUN_004e5924, furniture's footprint write: Display tiles, a move's new tiles, fillers).
- Putting it back (und_frame, from c_ftr_frame, one a frame): an entry whose tile is empty (0x7ffe) gets its word
  back and the tile's ground objects rebuilt; an entry whose tile already shows a pattern is dropped. So pickup,
  a push away, a deleted piece, the filler sweep and new-day removals all end the same way.
- Drawing (c_tile_build, the town's two calls of FUN_0059dab8 at 0x59a548 / 0x59a604): for a tile with an entry and no
  pattern object yet, make one the stock way (V, 0x59dd1c..0x59dde0): free block from the pool 0x98a47c[0x226],
  FUN_002fd108(0x124, heap, 4), ctor FUN_00590f1c, FUN_0012ca6c(obj + 0x20, heap), FUN_00590720(obj, Item*, x, y,
  layer), FUN_0058fe4c(obj), sorted list insert FUN_00125ca8(gm + 0x35a0, obj), counter gm + 0x3590. Both objects
  have the tile's coordinates, so FUN_005a2670 deletes both on a rebuild.
- Pattern styles' neighbour look (dpages.c tile_word) uses und_tile: a covered pattern still counts as a neighbour.

## Space (this was the hard part)
- Blob was 0x4ec bytes from full: PIECE_MAX (custom pieces) 1024 -> 1000 frees ~7 KB (389 pieces installed).
- Text cave 0x8387b0..0x839000 is FULL (0x850 of 0x850) and so are the dead blocks 0x14e148..0x14eabc: no room for
  another guarded entry cave. That is why the map setter is hooked at two call sites instead of its entry.

## Not known until tested in game
1. Two ground objects on one tile: code that takes "the first object at this tile" (e.g. FUN_0059c934, the pickup
   animation) may pick the pattern instead of the item. The list is sorted by a comparator (vt + 8), order unknown.
2. Draw order / flicker between the pattern quad and an item's leaf or a rug-like flat piece.
3. A pattern tile's flags bit 14 is copied onto what lands there by FUN_00168868 (stock per-tile watered state;
   empty tiles do the same).
4. Multi-tile pieces over several patterns, and a push from one pattern tile to the next.

## First user test (2026-11-10): push onto a pattern worked, drop and Display did not
The ground events are validated again when they run: FUN_005a0410 (from FUN_0059f4d8), kinds 10 (drop, Display
too), 0xc, 0xd (design), 0x1a, 0x22 end in `mov r0, r5; pop {r4-r6, lr}; b 0x2fcaf4` at 0x5a0544. Fix: 0x5a0548 ->
`ldrb r1, [r4, #0xc]`, 0x5a054c -> slot 133 (event_empty_stub does the pop, kind = r1 >> 2, c_event_empty: only
kind 10 may land on a pattern). Installed, awaiting the second test. The push working confirms keep, draw and the
"tile empty" hooks.

## Furniture limit (asked the same day, nothing built)
38 pieces = table 0x889308[room]. What caps it: (1) the actor slot array 0x9c7a14 has 0x30 entries, the occupancy
grid follows it directly; (2) video memory: each bank reserves 0x5014 + 0x157c bytes of the 6 MB VRAM (rootVramA / B,
719 / 304 KB free in town, memory.md); (3) main memory is NOT the cap (178 MB mode, StageHeap 12.5 MB free, a bank
is 0x40000). Ideas: bigger emulated VRAM in our own emulator build (vaddr 0x1F600000..0x1FF00000 is unmapped: up to
15 MB) + bigger rootVram heaps, recomp only; slot array moved into the blob.
