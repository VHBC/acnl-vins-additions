# bigtown_generator: how a new town's acres are chosen

Static research, USA Welcome amiibo. Everything here was read in the cached decompiles and the data dumped from the
executable and the two template files (V), unless marked I.

## Flow
- `FUN_0027c2c8(town data, index 0..3)` loads `TemplateData/village/sea_side_left.bin` and `sea_side_right.bin`
  (`FUN_002ee898`), then repeats `FUN_0027c8f8` until it returns 1. `FUN_0027c8f8` is a three-phase state machine
  (state word 0x95df50): phase 0 makes the acres and the fixed buildings and checks that the train station
  (0x54..0x57), the town hall (0x50..0x53) and Re-Tail (0x58) each exist once; the first bridge (0x90..0x93) is put
  on a river acre among the map acres (2..4, 2..3) before the count; phase 1 places five villager houses (`FUN_00240c80(5, rng)`) and checks them; phase 2
  stamps the grass (`FUN_006f8f18`) and finishes. A failed check rolls a new seed (table 0xad5b90, one per index).
- The sea side comes from the byte table 0x95df54 (per index): 0 = sea on the left, else on the right. It is stored
  in the town data's first byte.
- `FUN_00528d60(town data, rng, side, table)`: picks one template at random, puts its 20 codes into a 7x6 base grid
  of type codes, then:
  - the cell in front of the station (column 3, row 1) becomes type 4 (always flat, type 0, in the templates): its
    acre brings the train station 0x54..0x57 and the two things beside it (0x5a, 0x5b) as fixed buildings;
  - three random flat cells (type 0) become types 1, 2, 3 (`FUN_00202370`);
  - one random river cell (types 8..0x13) becomes its "_P" twin, type + 0xC (`FUN_00202740`);
  - one random south-beach cell (types 0x22, 0x23, 0x27) and one random side-beach cell (0x2c, 0x2a for the sea on
    the left; 0x2b, 0x26 on the right) become their "_S" twins (`FUN_00202c78`, `FUN_00202ef4` / `FUN_002029fc`;
    candidate lists at 0x85f5b4);
  - the cliff acre beside the river's source becomes the waterfall edge: right of a type 0x21 cell goes 0x3d, left
    of a type 0x20 cell goes 0x47 (`FUN_002021d4`);
  - every cell's type code becomes an acre id: a random one of the (up to 7) acre ids with that type
    (`FUN_00201ff4`, type table 0x94ea68, 0x169 bytes, one type per acre id).
- Back in `FUN_0027c8f8`, `FUN_0027d158` turns one plain cliff acre (id 0x9a, or 0xa4 on the other side) into its
  "_A" twin (0x9b / 0xa5); the scans that look for 0x9b / 0xa5 later (`FUN_006f9d38` and friends) rely on it.

## Templates
- Each file is 56 entries of 20 u16 type codes (5x4, row-major), 0x28 bytes each.
- Base grids (7x6 bytes, 0x78 = taken from the template): 0x894ecc for the sea on the left, 0x894ef6 for the right.
  Top row: train-track types 0x3f with the station 0x40 at column 3 and corner types; side columns: cliff 0x45 /
  0x3b or sea 0x53 / 0x52; bottom row: sea 0x4f with corners 0x50 / 0x51; the cliff's bottom cell is 0x48 / 0x3e.

## Type codes and acre names (acre model names from the table 0x94e4c4)
- 0 flat `grd_F`; 1 `F_H` (plaza), 2 `F_O` (town hall), 3 `F_R` (Re-Tail) (I for which building is which).
- River, named by the direction the water flows in and then out: 8 `Re` (in from the west, out east), 9 `Ren`
  (in west, out north), 0xa `Res`, 0xb `Rn` (in south, out north), 0xc `Rne`, 0xd `Rnw`, 0xe `Rse` (in north, out
  east), 0xf `Rsw`, 0x10 `Rw` (in east, out west), 0x11 `Rwn`, 0x12 `Rws`, 0x13 `Rs`. 0x14..0x1f are the "_P" twins.
- Sources: 0x20 `Re_F` (waterfall on the west cliff, flows east), 0x21 `Rw_F` (east cliff, flows west).
- Beach: 0x22 `Ms` south; 0x23 `Mse_s`, 0x25 `Mse_c` (corner), 0x26 `Mse_e`, 0x2b `Me` for the sea on the right;
  0x27 `Msw_s`, 0x29 `Msw_c`, 0x2a `Msw_w`, 0x2c `Mw` on the left; 0x24 `Mse_s_E` / 0x28 `Msw_s_E` = the end of the
  south beach at the cliff. River mouths: 0x2d `Ms_R`, 0x2e `Me_R`, 0x2f `Mw_R`, 0x30 `Mse_s_R`, 0x31 `Mse_e_R`,
  0x32 `Msw_s_R`, 0x33 `Msw_w_R`. 0x34..0x3a are the "_S" twins.
- Border: 0x3b `Ee` / 0x45 `Ew` cliff, 0x3c / 0x46 "_A", 0x3d / 0x47 "_R" (waterfall), 0x3e / 0x48 "_M" (cliff
  meets the sea), 0x3f `En` tracks, 0x40 `En_C` station, 0x41..0x44 and 0x4e track corners, 0x4f..0x53 sea.
- In every template the river starts at the cliff side's source cell in the top row or lower, wanders through the
  cells left of the beach column, and ends in a mouth on the side beach or the south beach; it may turn north and
  back toward the cliff, and never crosses itself.

## For a taller town
The layout rules above are all local (each acre only has to match its neighbours), so a taller grid can be laid out
by the same rules: more plain side-beach and cliff rows, and a river path generated as a walk from the source to a
mouth. The fixed-building and house steps of `FUN_0027c8f8` work per acre and loop over the playable acres with the
literals 5 / 6 (rows) at 0x27cbd8, 0x27cc8c.

## What the builder checks (seen running it, 2026-12-18)
- Fixed buildings come from the acres: `FUN_001de400(buffer, 0xa0, acre id)` gives an acre's list of
  {building id, tile x, tile y in the acre}. Type 2 acres bring the town hall (0x50), type 3 Re-Tail (0x58), the
  type 4 acre in front of the station brings the station (0x54) and 0x5a, 0x5b beside it. Type 1 brings nothing:
  the plaza (0x59) is put in the middle of the type 1 acre in phase 1.
- Before the phase 0 count, `FUN_001db7f0` puts the first bridge (0x90..0x93, by the river's direction) on a river
  acre among the map acres (2..4, 2..3): a tile of that acre's template that allows a bridge (`FUN_0062d2b8`).
- Phase 0 count (list `FUN_00314a04(0)`): one of 0x54..0x57, one of 0x50..0x53, one building of kind 0xf (Re-Tail).
- Phase 1: five houses 0x08..0x0c (`FUN_00240c80(5, rng)`), then the dock 0x5c (`FUN_001ddfcc`: an acre of type
  0x34 / 0x37 / 0x39, the "_S" south beach, with four beach tiles of kind 0x36 in a row above water), then the
  plaza; the count wants five houses and one 0x5c.
- A failed count starts over with a new seed and a new layout; nothing limits the number of tries.
- The building list in the save: 56 entries of {u16 id, u8 x, u8 y} at file offset 0x4be88 of garden_plus.dat,
  0xfc = empty, then two more entries at +0xe0.
- Acre "kind" (table 0x94ebd1, one byte per acre id, next to the type table): 0..7 the flat kinds, 8 river, 9 river
  with a "_P" spot, 0xa source, 0xb beach, 0xc river mouth, 0xd beach "_S", 0xe border, 0xf border "_A", 0x10 sea.
