# waterfall_terrain: grd_jmp.bin, the waterfall basin, and the runtime terrain API

V = verified (disassembly, decompile or data checked over all 265 acres), I = inferred. Static research only.
Data: `waterfall_terrain.json` (next to this file). Scripts, unbent meshes and top-down plots (`plot_0x4a..4f.png`,
`plot_work_0x36.png`): a session scratch folder `agent_terrain\` (not kept).

## 1. grd_jmp.bin (V)
- 265 x 0xA00, entry = acre model ID (names: 0x94e4c4); idr_jmp.bin same format for IDs >= 0x109.
  `FUN_001c1fcc(FUN_00304530(), id)` = `*(res+0xd0) + id*0xa00` (grd) / `*(res+0x1bc) + (id-0x109)*0xa00` (idr).
- 16x16 cells, row-major, **cell = grid + ty*0xA0 + tx*10**, 10 bytes: `u16 tri[4]` = triangles **N, W, S, E** around
  the tile centre, each 3 x 5-bit heights x 8 units (bits 0-4 centre, 5-9 / 10-14 the corners: N NE,NW; W NW,SW;
  S SW,SE; E SE,NE; corners +-16; `FUN_0075d630/d718/d6a4/d788`); `u8 attr` (+8, `FUN_0075d608`); `u8 flags` (+9):
  0x40 = flat (exactly the cells with 12 equal heights, all 67840 checked), bits 0-1 = 2-bit index (`FUN_0075d7fc`;
  the 8x8 quarter in plain acres, 0 in edge acres; use unknown), bit 7 (`FUN_0075d898`) never set in the file.
- Live copy: town map `+0x24` = 7x6 blocks of 0xA1C, grid at +0x1C (`FUN_0075291c(map,ax,ay)`), filled by
  `FUN_006f9e94(1)` from the town builder (`bl` 0x6a6518), which also turns 0x14->0x32 / 0x16->0x80 on the north row
  and one side column of the playable area. Attr setter `FUN_0060d0a4(block,tx,ty,attr)`.

## 2. Attribute codes (tables V, names I)
attr -> 4 triangle materials (N,W,S,E) via 0x95c730 (8-byte rows) -> 255-entry tables: **0x95d91e water class (0 none,
1 river, 2 sea, 3 pond)**, 0x95d81f flow dir (0 S,1 SE,2 E,3 NE,4 N,5 NW,6 W,7 SW, 8 none), 0x95dd1a flags (bit1 =
items may be dropped, `FUN_005cdf68`), 0x95cf28 footstep SE, 0x95d324 drag SE; 0x95da1d/db1c/dc1b/d720 not named.

| attr | meaning | collision h |
|---|---|---|
| 0x14 / 0x31 / 0x32 | grass / bank-top & cliff-top land / map-edge land | 112 |
| 0x16, 0x80 / 0x11, 0xaa, 0xf9 | beach sand, edge sand / stone (0xf9 = stone beach stairs) | 32 / - |
| 0x0f | cliff / wall | 144..248 (208 at the fall) |
| **0x1b..0x22** | **river**, flow dir 4,5,6,7,0,1,2,3 (edge cells point to the middle) | **80** (176 upper river) |
| 0x94..0x9b, 0xef..0xf3 | river, same materials; all 3 bridges of the personal town stand on 0x94/0x98/0x9a = bridge sites | 80 |
| 0x10 / 0x23..0x2a, 0x1a / 0x19, 0x34..0x3f | pond (class 3) / sea / surf, wet sand, shore halves | 80 / 0 / 16 |
| 0x44..0x47 | river-bank diagonal (half river, half grass) | 80 / 112 |
| 0x84..0x8f | cliff diagonals: 0x8b grass+cliff, **0x8c/0x8d cliff+river at the fall** | mixed |
| 0x02, 0xf8, 0xa2..0xa5 (+3, 4) | bridge deck (material 0x02 = wood SE); `FUN_002fca6c` / `FUN_006c62d8` test this set | |

Validated: grd_F_0 all 0x14@112; grd_Re_0 straight river @80; grd_Os_0 all 0x27@0; grd_Ms_3 sand@32, surf@16, sea@0,
0x48/49 ramps; grd_Ew_0 all 0x0f@208. Meshes unbent (model (y,z) = (376.92+h)(cos t, sin t), t = z*60deg/512; grd_F_0's
27 vertices all -> h 112) agree: m_grass 112, **m_river 96** (= floor 80 + 16), upper river 192, upper ground 208, beach 32.

## 3. The waterfall (V)
- **The falling water is not in 0x4a..0x4f**: it is `m_fall` + `m_kemuri` (mist) of the border acre beside it,
  **grd_Ew_R_0 (0xa6, map column 0)** for Re_F_0..2 (fall at the west edge, river flows east), **grd_Ee_R_0 (0x9c,
  column 6)** for Rw_F_0..2 (exact mirror, x' = 512-x). Other m_fall: river-mouth falls to the beach (0x70..0x84,
  h 97->30) and the campground.
- Re_F-local (Rw_F mirrored): fall bbox x -75.2..62.9, z 208.1..350.9, h 96..193. Lip (h 193) (-75,297)->(26,230); the
  sheet faces SE and meets the basin (h 96) along (-61,317) (-7,320) (15,303) (35,277) (40,249); mist h 96..113, x -61..54,
  z 246..342. **Hop target (16, 96, 304) = tile (0,9)**; Rw_F (496, 96, 304) = (15,9).
- Collision drop 176->80 runs diagonally through edge (15,8),(14,9) and basin (0,6) W/S, (0,7) N/W (176) and (1,6) N/W
  (cliff 208): **keep the player out of (0,6), (0,7), (1,6)**; (0..1, 8..12) are flat river at 80.
- Full-river cells downstream: Re_F_0 cols 0-1 rows 7-12 (6 wide), 2-4: 5-12, 5: 5-11, 6: 4-10, 7: 4-9; Re_F_1 cols 0-1
  7-12, 2-3: 6-12, 4: 7-12, 5: 8-12, 6-7: 9-12; Re_F_2 cols 0-1 7-12, 2-5: 5-12, 6: 6-11, 7: 6-10. Rw_F_k = Re_F_k
  mirrored (checked). Banks (land @112 beside the river): **south row 13 cols 0-5** (all), north row 4 (F_0, F_2) /
  row 5 (F_1) cols 2-5.
- **Path valid in all six (checked): bank (1,13) -> stones (1,12), (1,11), (1,10) -> fall (0,9)**; Rw_F (14,13) ->
  (14,12..10) -> (15,9). Heights: ground 112, river floor 80, **water surface 96**, mist top 113, lip 193.

## 4. The two saves (V)
- `C:\Games\ACNL_Recomp\temp_backups\personal save`: (0,2)=0xa6, (1,2)=0x4b. Fall world x 436.8..574.9, z 1232.1..1374.9;
  target (528,96,1328) = tile (16,41); path bank (17,45) = (560,112,1456) -> (17,44..42) = (560,96,1424/1392/1360).
  Buildings at save 0x4be88 (58 x u16 id, u8 x, u8 y): bridges 0x90 at (32,40), 0x93 at (55,48) and (71,45).
- **The current AzaharPlus save (= `temp_backups\Work save`) is an edited layout with no 0x4a..0x4f**: two west falls
  ((0,1),(0,2) = 0xa6) beside 0x38 grd_Res_P_0 / 0x36 grd_Ren_P_0, whose rivers (rows 6-9) do not match the fall basin
  (rows 7-12). **The user's (618,112,1375) = tile (19,42) = 0x36 local (3,10), attr 0x47, land triangle @112: it fits
  this town** (in the personal town it is river 0x21 @80). Same fall position; e.g. bank (19,42) -> (19,41), (18,41),
  (17,41) -> (16,41). So **locate the fall from the edge acre (0xa6 / 0x9c)**, not from 0x4a..0x4f.

## 5. Runtime functions (V by disassembly; hard-float, result in s0; `map` indexes 0x9b4a24: 0 = current map (the
village map [1] while in town, set by `FUN_006a6024`, I), 1 = village)
- `float FUN_006c5c60(const float pos[3], int map)` precise ground at x,z from the live copy (flat: tile height, else
  triangle interpolation `FUN_006a930c` + `FUN_006f6810`); 0.0 off-map.
- `float FUN_006c5ef8(const float pos[3], int map)` surface: ground <= 32 -> 32 (sea level `FUN_006f8f0c`), else ground
  + {0, river 16, sea 32 (set on first call), pond 16}[class] (0x95de9c) -> **96 over the river**.
- `float FUN_006c5fa0(pos, map)` / `float FUN_006c602c(int tileX, int tileY, int map)` tile max (`FUN_006a96d8`);
  `float FUN_006c62d8(pos, map)` precise, from the static grd_jmp + bridge case (player move 0x64f768, so grd_jmp stays loaded, I).
- `int FUN_00315788(int tileX, int tileY, int map)` raw attr (0 = none); `FUN_006c5ad8(ax,ay,tx,ty,map)` the same.
- `int FUN_006c588c(pos, map)` material under the point (triangle-resolved; 0x19 surf resolved by waves).
  **`int FUN_005ce12c(pos, map)` = water class at the point (0 land, 1 river, 2 sea, 3 pond)**; `FUN_006c8760` = class != 0,
  `FUN_006c8590` = sea, `FUN_005ce2a8` = flow dir, `FUN_002fca6c(tx,ty,map)` = bridge attr.
- Acre ID: `u16 *FUN_00317148(void *map, int ax, int ay)` -> 12-byte acre (+0 u16 model ID, +4 layer0, +8 layer1); map =
  `FUN_002fe7cc(i)` = `((void**)0x9b4a24)[i]`; ax 0..6, ay 0..5 incl. the border; save copy `FUN_0075db98(B+0x53400,ax,ay)`.
- Conversions: `FUN_006a69ec(&ax,&ay,&tx,&ty,pos)`, `FUN_006a6ec0(&ax,&ay,&tx,&ty,tileX,tileY)`,
  `FUN_003171b4(&tileX,&tileY,pos)`, `FUN_006a6dbc(out,tileX,tileY)` = tile centre with y = `FUN_006c602c`.
- Not traced: how the walk resolver (`FUN_00614a64` -> `FUN_00708000`/`FUN_00708a74`) turns attributes into walls
  (I: water/cliff cells and height steps; 2,3,4,0xf8 and 0xaa are special-cased there).
