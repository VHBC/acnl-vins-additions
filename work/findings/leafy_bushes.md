# leafy_bushes: low flat bushes the player walks through (2026-12-21)

A custom furniture piece (`leafy_bush`, json id 1495 = item 0x3D01), 2 x 2 tiles, displayed in town as any other
piece: so the map keeps it, and it is picked up and put down as one. Model: tools/build_leafbush.py. Game side:
ACNLRecomp native/port_bushes.cpp.

## Facts used
- **The town's plant season**: FUN_0056c45c(out u32[3]) = the date now; FUN_0056bc28(date) = 0..22 (12 on the island),
  the number in Fg/Bcres/SeasonNN.bcres. Last days (month, day; table 0x89027e): 1/15 2/18 2/24 3/31 4/5 4/10 4/14 6/7
  6/15 6/27 7/5 7/23 9/7 9/15 10/16 10/24 11/1 11/9 11/17 11/25 11/30 12/10 12/31. Snow on the bushes: 0, 1, 2, 22.
- **Bush look**: texture fg_bush (128 x 256, ETC1A4), leaf strips laid over each other as cards. The separate leaves
  used here are the hibiscus row (x 29..95, y 192..223). Stock bush: about 48 wide, 35 high; ours about 100 wide, 12 high (first version 76 x 17: too small and round).
- **Cut-out material**: a flower item's model has `m_flower` (alpha 102 = leaf, 0 = hole) and `df_m` (solid). The
  texture's size may be changed (TXOB +0x18 h, +0x1c w; image +0, +4, +8 = h, w, bytes).
- **ItemIndoor record** (5 bytes): +1 0x50 / 0x48 / 0x40 = 1x1 / 1x2 / 2x2, +3 surface height, +4 bit 2 = no collision
  box and no shadow. No stock piece is 2x2 with that bit; json `"walk_over": true` sets it for a custom one (and
  clears the Item.bin category +0x19 >> 4: nothing can be put on it).
- **Footprint**: FUN_004e95b4(out u8[2], item, rot), FUN_00745784(out) = tiles, FUN_007457a4(out, k) = (dx, dy). For
  2x2 the anchor is the north-west tile in every rotation.
- **Making a displayed piece from code**: item | 0x8000, place_make(..., rot, layer 0, mode 0), spawn_place: the actor
  writes the item (rotation in flag bits 14-15) and three 0x7FFC fillers into the map itself.
- **Grass wear of a tile**: FUN_00317eac({FUN_00613758(town block), 128, 128}, x, y): 255 whole .. 0 bare.
- Pickup goes by the occupancy grid, not by collision: walk-over pieces are picked up as others. The town rating
  leaves displayed pieces out (item_bits.md), so bushes do not count as litter.
- Leaf step sounds: 0x1000743 (left), 0x1000744 (right).

## Rules of the scattering
Once a town (/vins_bushes.dat, written with the save); 0.7 an acre (about 15 in a regular town, at most 48), half of the
groups alone, else 2 or 3 touching. Level grass with a free ring round it, off worn paths (relaxed after many
tries), 5 tiles from buildings, 8 from the plaza, town hall, station and Re-Tail. Not in multiplayer, not before the
player has a house, and only while more than 60 furniture slots are free. Picked-up bushes do not grow back.

Checked headless: ACNL_BUSH_TEST=1 plants in the title screen's town (never saved) and logs each tile.

## Matching the shading of the game's plants
- The trees' and bushes' material (Season files) lights a pixel as texture x (light + vertex colour) x **vertex alpha**:
  the alpha is a painted shadow, about 0.7 on what lies under other leaves and 1.0 on top. Its shine is
  (texture alpha - 0.5) x 2, so the leaves (alpha about 119 of 255) are matt.
- A flower item's `m_flower` has no vertex colour and shines by texture alpha x specular. So the bush has the shadow painted
  into its strips, specular 0.1 instead of 0.8 (floats at material +0x54, bytes at +0xe0), normals that point outward
  as the game's do, and the material's hashes (+0x2a0..+0x2d4) zeroed so it is always sent whole.
- `m_flower` drops pixels with alpha 81 and less.
- Winter cedar (treeB): leaves about (12, 45, 45) .. (43, 92, 76); snow in flat steps (232, 240, 248), (192, 208, 224),
  (144, 160, 192) at the outline, darkest and widest on the lower side.

## Digging a bush up (2026-12-21) and the shovel's states
- Player state table 0x843634 (0x1c each: enter +0, update +8, exit +0x10). Animation ids 0x47.. : scoop_swing1,
  swing_wait1, dig1 (0x49), hane1, suka1, **stump1 (0x4c)**, get1 (0x4d), putaway1, bury1 (0x4f).
- 0x49 swing (0x673080 / 0x663898): keeps the tile before the player at +0xbdc / +0xbdd and the next state at +0xbde;
  at the animation's end it goes on from 0x663ce4, 0x663d5c (0x4c), 0x663d8c (0x4a), 0x663de8 (0x4d).
- 0x4a asks the server and picks by its answer: 0x4c / 0x4d hits, 0x50 dig out an item, 0x52 fill a hole, 0x4f dig.
- 0x4f (0x669c10 / 0x65c6ac): state data +0xe x, +0xf y, +0x10 item, +0x14 stump, +0x17 packed position. With the stump
  byte: frame 7 sound 0x1000619, 16 roots (effect 0x199, on floor kind 0x16 0x198), 25 earth (0x15f / 0x160) and the
  hole's model (0x66ffb4), 30 sound 0x100061a. Position to stand +0xbf0, facing +0xbfe.
- The mod: the four exits of the swing go to `c_dig_state`; on a bush's own 2 x 2 tiles it starts 0x4f with the stump
  byte, no hole, effects from the bush's middle, and at frame 30 gives the item and removes the actor. Y leaves
  bushes alone in the town (indoors a bush is picked up as any furniture), A does not grab them.
- Its icon `vins_bush` is a texture added to both item_icon.arc and item_icon_tex.arc (tools/make_bush_icon.py,
  build_item_icons.py). Icons are found by file name; a missing one shows the leaf.

## No name bubble, no leaf when put down (2026-12-21)
- The thought bubble with an item's name: the player's update 0x652c34 looks up the tile (0x650140) and calls 0x664a44
  (player, item, x, y) at 0x653084, which hands the item to the bubble (0x216420; off again 0x66a074 -> 0x216468;
  player +0x984 shown, +0x980 / +0x982 its tile). Our hook passes an empty item for a bush.
- The pockets' drop action 0x19a808 asks room flag 8 at 0x19a8cc: yes -> 0x19fb24, the indoor "place" (search 0x691754,
  spawn 0x6904b4, straight onto the floor), no -> the thrown leaf. A bush in the town takes the first way, for Display
  and Drop alike; its search is limited to the player's own level. The result: +4 x, +5 y, +6 rotation, +7 layer;
  codes 1..5 are the menu's refusals. Without a free furniture slot it is the usual drop.

## The leaf of the indoor "place", and the bright pin on top (2026-12-21)
- A placed piece has mode 1 (placement +8, actor +0x5ec): movement state 0 first (enter 0x5720d4, update 0x571604),
  which throws the item as a leaf from the player's hands (0x6911e8) and keeps the model hidden until it lands, then
  the bounce. Mode 0 starts in state 2, simply there. A bush is placed with mode 0 and rustles instead.
- The glow in the middle was the normals: one vertex pointing up among tilted ones is lit as a cone. They now start
  level and turn slowly with the radius (k = 1.2 (r / R)^1.5), with one more ring in the snow's top.
- Size now: radius 56, height 7.4 (was 50, 9).

## The effect when one is put down (2026-12-21)
- 0x1e5e88(kind) -> the season's column for a kind of plant (3 = the cedar, 4, 5 = bushes, 1 / 2 = the other trees).
  Tables of effect ids (u32): bushes A..E 0x94f0cc, 0x94f114, 0x94f15c, 0x94f1a4, 0x94f1ec (18 columns each,
  cg_fg_bushX00..17), cedar 0x94f048 (cg_fg_treeB00..10). 0xd3 cg_fg_treesnow = snow off a tree.
- Filling a hole: effect 0x15d (sand 0x15e), sounds 0x100061c and 0x100061d.
- Ours: the bush springs up over 22 frames, 0x15d at its middle, the season's leaves (cedar + 0xd3 under snow),
  sound 0x100061c and a leaf step.
- A piece's size: three floats at actor +0x2ec, copied onto the model every frame (0x56f2ac). A scale set on the model
  itself (0x4ee3e8 on +0x1b4) is lost before it is drawn, so the first shake and spring-up never showed.

## The pockets' menu says "Plant"
- The menu builder 0x19b288 makes one 0x20-byte option after another at fp (r4 = how many) with 0x5e34c4: +0xc = the
  message (Script/Str/SYS_2D_UI), +0x18 = the command. Stock: 0x11 "Plant" (command 1, flowers and saplings, at 0x19b3ec),
  0xf "Put on Ground" (0), 0x15 "Place in Room", 0x16 "Display", 0x10 "Bury" (2).
- A bush that can be planted here (BushPlaced) has its "Put on Ground" option turned into message 0x11 with the command
  of Display, and no Display after it (glue.cpp PlaceOption, BushMenu). Otherwise (indoors, no free furniture slot,
  visitors) the menu is as before. Message 0x11 exists in every language of the game.
