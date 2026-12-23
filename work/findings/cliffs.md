# cliffs: raised ground inside a town (research, 2026-12-22)

V = verified in the data or the code, I = inferred.

- Heights are 5 bits in steps of 8 (0..248). Town ground 112, beach 32, the border cliff's top 208, the upper river's
  water 192: one raised level of +96 (208) fits, a second one does not. (V)
- Walls come from the heights (`FUN_00708000`): where the edges of two neighbouring tiles' triangles differ by 2 steps
  (16) or more there is a wall; a slope whose edges meet is walkable. The stock ramps to the beach are attribute 0x4b,
  rising 80 over two tiles. Attributes 2, 3, 4, 0xf8, 0xaa are exempt, 0xfd has a one-sided wall. (V reading, not tried)
- Around stock cliffs: the row above has attribute 0x31, the foot 0x80 on the beach, corners 0x48 / 0x49. The border
  cliff's tiles are 0x0f. (V)
- The live collision blocks (map+0x24, 0xA1C an acre, grid at +0x1C) are copies made by `FUN_006f9e94` at the map's
  link: raised ground can be written there. One reader uses the file's data instead: `FUN_006c62d8` (the player's
  height, 0x64f768 and others); `FUN_006c5c60` is the same from the live copy, without the bridge case. (V)
- Models: an acre is 512 x 512 rolled on the drum: (y, z) = (376.92 + h)(cos t, sin t), t = z * 60 deg / 512. (V)
  m_grass: 44 bytes a vertex (position, normal, uv, tangent as floats), uv = 1/32 per unit; m_cliff: 48 bytes (the
  same and a colour of 4 bytes), u = 1/64 per unit along the wall, v 0..1.12 from foot to top. grd_F_0 has 27 grass
  vertices and nothing else; grd_Ew_0 has one m_cliff and one m_grass shape: a template for a raised acre. (V)

## How the mod does it (native/port_cliffs.cpp, cliff_land.h)

- Side file `/vins_cliffs.dat`: "CLIF", version, number of areas, map size in acres, `sweep`, then a byte a tile
  (160 rows of 176): 0 low, 1 high, 2..5 half high along a diagonal (high towards NW, NE, SE, SW), 8 + way * 8 + step a
  ramp (ways S, E, W, N; step 0 on top, 5 at the foot). `sweep` = 1: items on walls and ramps go at the next load.
- A ramp is 6 tiles long, 16 down a tile. Four tiles (24 down each) does not work: a tile's middle would be at 12, and
  heights are kept in eighths.
- Who asks for a villager's route is told apart by the return address: tile windows 0x22cc48, 0x32cf38, 0x342b28 and
  two in ModuleOutdoor (code offsets 0x415d0, 0x684f0), and the long-way grid 0x699b9c. They all want: "can stand"
  (0x51ca50), flat (0x6c8368) and a height near the town's constant 112 (0x6f9574). Ramps and raised tiles pass there
  only because the mod says so; tiles at a cliff's edge are refused, so a route never steps over one.
- The long-way grid (half acres) joins two halves if a single pair of open tiles touches; the mod closes a way when
  the main grounds of the two halves are not joined within 5 tiles.
- Building sites (the game's own and the player's) all go through 0x7153ec (tile kinds 0x14, 0x31, 0x32, 0x33 are
  fine). A site is refused unless its whole box is on one level with no wall beside it, no ramp within 2 tiles and, on
  high ground, room to stand on all of it and the row in front (`site_ok` in cliff_land.h; the town editor has a copy).
- Buildings on raised ground: a building's height, and the place in front of its door, come from 0x6c75e0 (reached by
  0x6c7540, 0x6c7908 and others), which reads the game's collision FILE, not the live copy: answered from our land.
- A building's own tiles are stamped by 0x527c34 as heights relative to its anchor tile and added to that (0x60d0d0,
  four halfwords of three 5-bit heights): from ground 208 walls more than 40 up spill into the next field, so the sum is
  held at 31. Taking a building away (0x241870, 0x240590) copies tiles from the file through 0x60d264: raised again.
- The box of ground each building id wants: 4 signed bytes (x0, y0, x1, y1) an id at 0x88b948 (`FUN_005ca234`).
- Model: romfs `Bg/Outdoor/Models/vins_cliff.bcres` (tools/build_cliff_acre.py) is a blank with room; its last 0x40
  bytes say where the buffers are. The name is swapped inside 0x18e740 only, the mesh is written right after it.
- tools/cliff_preview: runs the same header outside the game and draws it.
- The acre file loader (0x18e740) is a poll: 0 until the file is there, then 1 and the acre is made at once.
- The soft foot of a wall needs something behind it: near the top of the drum the view runs almost along the ground, under
  the high ground, and meets only the sky. A strip of grass stands behind it. A ramp's normals lean only in its middle.
- Hidden tiles: the camera looks north, about 40 degrees down, so high ground hides about 4 tiles north of it.
- Who puts things on random tiles: the daily change (0x114d00, Thumb, everything inside it), 0x5bc010 (a villager's
  buried thing; asks 0x300298 at 0x5bc0d8) and the snowballs (ModuleWinter code +0x92a0: "can one be here", r1, r2 the
  tile). Rocks are items 0x98..0x9c; the daily gem rock is a new one. The last day is at the save object +0x80 +0x621b2,
  8 bytes, nanoseconds.
- Town map: 0x222c80 puts an acre's picture on its pane. The pane's material +0x34 is the texture record: +4 physical
  address, +8 and +0xc width and height (16 bits each), +0x10 bits 8..11 the format (5 = RGB565); then 0x4ba4c8(record)
  and material +0x4d &= 0xfb. 0x3206bc does the same with a picture made at run time.
- Test switches: ACNL_CLIFFS_CHECK=1 (hidden rocks, map pictures), ACNL_CLIFFS_DAYS=n (n times 30 days away at the start).
- Texture packs replace the game's acre pictures on the map by hash; pictures made at run time are never replaced. So ours
  take the pack's grass colour when the pack has the plain grass tile (885A55620241D52F).
- Flat acres (type 0) have the ids 0..6; 3, 4 and 5 have a pond. The new town's layout keeps a 2 x 2 block of 0, 1, 2, 6
  in or by a top corner for the big raised area.
- The shadow map manager's heap (0x264768) needs more than 0x28000 in some 9 x 8 towns: 0x40000. Sign: hundreds of
  unmapped writes near address 0 at PC 0x210bc0, 0x1f7c00, 0x246bdc while the town loads (with or without cliffs).
- Test switches: ACNL_CLIFFS_NONE=1 (new towns stay flat), ACNL_CLIFFS_SITES=path (writes the ground of towns made),
  ACNL_UNMAPPED_TRACE=1 (registers and stack of the first bad writes). tools/cliff_preview/cliff_many.cpp: many layouts at once.
- Patterns on the ground (item 0x9d) are squares of 32 x 32; a tile's length from north to south grows with its height
  (drum radius 376.92 + height). `FUN_0058faa0` stretches them with two constants only (z 1.01 in town, 0.86 on the
  beach), so on ground 208 they need 1.01 * 584.92 / 488.92 = 1.208, or gaps of 6 units show. (V, measured)
- A ground object's matrix is made by `FUN_00590c14` (r0 the object, s0 a height to add): turned by the drum's angle
  (+0x6c) about x, +0x6e about y, +0x70 about z (1/65536 turns). Patterns may be laid on ramps (tile kind 0x31): the mod
  tilts them there and makes them as long as the slope. Test: ACNL_CLIFFS_CHECK=1 with ACNL_CLIFFS_PATTERNS=1 (needs a
  town with cliffs) logs how far the squares' edges are from the tiles'.
