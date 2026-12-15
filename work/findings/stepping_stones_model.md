# Stepping stones in the town river: model + how to draw (research 2026-11-06, read-only, untested in game)

## 0. River levels (flat map coordinates; HIGH)
Acre meshes are pre-bent on a cylinder about X, radius 488.93 at land = drum R 376.92 + land y 112 (camera.md).
Unbent: land y 112, river surface (m_river) 96, bank walls step to 80, river bed 72 (m_cliff; the bed is
modelled, so the water is presumably see-through), beach 32, sea bed -16.
Waterfall acres grd_Ew_R / grd_Ee_R (town edge): the fall (m_fall) drops from the upper river (y 192, cliff top 208) to the town river at y 96; acre-local x 437..575 (Ew)
or -63..75 (Ee), z 208..351 (= the fall is ~4.5 tiles wide, its plunge pool reaches 2 tiles into the first
playable acre column); spray m_kemuri y 96..113. So a stone wants its top at ~102-106 and should reach the bed
(72-80) or its floating bottom may show through the water.

## 1. Candidate models (sizes in units, 1 tile = 32; HIGH for numbers, MEDIUM for "look")
| model (file) | w x h x d | flat top | look |
|---|---|---|---|
| **fg_stoneD** (Fg/Bcres/Season%02d.bcres) | 31 x 21 x 30 | ~22x22, 333 u^2 | town rock: faceted boulder, pale grey/lavender sides, near-white top |
| **fg_stoneA** (same) | 33 x 22 x 27 | ~20x19, 258 u^2 | same rock, rounder |
| fg_stoneB / C / E | 31x21x30 / 35x21x26 / 34x20x30 | ~15 (B), ~11 (C, E) | B ok; C, E are two-lump rocks |
| garden rock 0x2FD0 int_jpn_rockA | 28 x 18 x 26 | ~7x7 | dark grey peaked rock, moss tip: poor top |
| tall garden rock 0x2FD1 | 28 x 33 x 29 | none | spire |
| lily-pad table 0x2BC5 int_flg_tableS | 30 x 16 x 30 | 30 disc, flat | lily pad on a stem (whimsical alt) |
| tree-stump chair 0x2EC4 int_mon_12 | 31 x 16 x 31 | ~17x17 | December stump with holly + snow: no |
| Desert Island stool 0x3051, Gossip Stone 0x3084, Ayers Rock 0x2E71, wave breaker 0x2C2E | | | themed, no |
| PWP fobj_karesansui / fobj_stonehenge, minigame esc_rock01 (97 wide, normal-mapped) | | | too big / wrong |
Field rocks: 19-31 verts, 22-35 tris, material m_wild, texture t_wild 64x64 ETC1A4 (rock strips in the left
half; stone C/D use negative u = mirrored repeat, v 0..0.5). Seasonal files differ slightly (Season09 frostier).
**Recommend fg_stoneD (primary) + fg_stoneA (variety)**, yaw-varied, Y-scaled ~1.5 so top ~104 and bottom ~72.
Mock-up: they read clearly as stepping stones; the garden rock reads as a spike.

## 2. Drawing: furniture actor with a custom piece (RECOMMENDED; HIGH for each verified fact)
Build a hidden custom piece like pot_stage / sellbox (tools/build_pot_stage.py pattern): fg_stoneD geometry +
the t_wild rock strip re-encoded (alpha is the furniture TEV shine mask; stock t_wild alpha is 119-170 = shiny, so
write ~0-30), Y scale baked in, own slot (e.g. 1497). json "template": **0x2FB3 floor light** (1x1, profile 0,
ItemIndoor `00 50 00 00 04`) or 0x2B14 manhole cover: ItemIndoor byte 4 bit 2 = rug/mat "walk-over".
Verified in the decompile:
- Spawn `place_make(buf,&item,tx,ty,rot,0,1)` + `spawn_place(buf)` (FUN_006904b4) does NOT validate the tile
  (only item placeable, room 0x10000 clear, a free actor slot); water tiles are fine. The first create step
  FUN_0056ea04 (vt+0x78) runs inside that call (inferred: it reads the caller's stack place struct via proc+8).
- **It writes the map**: FUN_0056ea04 -> FUN_00575824(actor, ...) = commit footprint: FUN_004e5924 writes the
  item + fillers into the map at the spawn tile (gate 0x4e5944 = patch S FLAG8OR4, true in town) and
  FUN_004e9738 registers the village occupancy grid (likely grabbable from the bank). Must be stopped for
  stones: hook **0x575840** `ldrb r0,[r6,#0x5ec]` -> `bl cave` {ldrb r0,[r6,#0x5ec]; ldrh r1,[r6,#0x5e4];
  bic r1,r1,#0x8000; ldr r2,=STONE; cmp r1,r2; moveq r0,#2; bx lr}: the next `cmp r0,#2; beq 0x575b24` exits like mode 2
  (r1-r3 are reloaded from the stack after 0x575850, free to clobber; pure asm, no 'V' guard needed). It also
  covers the move/rotate callers (0x576ac0/aec, 0x56fd5c/84, 0x576088/dc).
- Collision: FUN_005761c8 (create) registers a 1-tile box at +0x554 via FUN_0061479c(scale, actor+0x68, ...)
  unless wall item, mode 2, or ItemIndoor byte4 bit 2 -> walk-over template = no box (it would otherwise stay at
  the SPAWN spot: it is not refreshed by later +0x14 writes). Shadow FUN_00570b40: same bit clears +0x764 bit 4.
  The villager/player soft push (+0x8e8 / +0x4fc) was not seen in furniture code (inferred). So it neither
  blocks nor pushes.
- Height: create sets y = FUN_006c602c(tile) (BG floor). No per-frame snap in town: FUN_00573aec only uses terrain
  height FUN_006c5fa0 with room flag 0x1000; town flags = 0x26.
- Per frame (execute FUN_00575d4c -> vt+0xd0 FUN_00570950): patch H builds the model matrix with FUN_0052e294
  from +0x554/+0x564/+0x574 and yaw c_yaw = +0x2e (s16, 0 = +Z), THEN FUN_00751a64 rewrites the flat matrix
  +0x548 from +0x14 (no clamp when +0x60c == -1). So write +0x14/+0x18/+0x1c AND +0x554/+0x564/+0x574 (as
  potting.c pv_put) every frame from c_ftr_frame; any x/y/z/yaw works, it follows the camera automatically.
  Optional runtime scale: FUN_004ee3e8(actor+0x1b4, float[3]) (nwModel +0x7c..), set once.
- Culling: furniture test FUN_0056e5c4 only runs when Item.bin +0x1c bit 2 is set (0x2FB3: 0x18 -> never culled
  by it); nw::gfx frustum culling uses the bcres OBB at the drum matrix (fine). hfps.c carries all models via
  c_mesh_node, so 60 fps needs nothing extra.
- Costs/caveats: one actor slot + one bank each (3-4 of TOWN_FTR; spawn_place returns 0 when full: spawn stones
  first after a new manager, re-spawn every town visit, skip in multiplayer as Display does). VRAM tiny (~1 KB
  geometry + 2-4 KB texture). c_map_set deletes furniture whose footprint a map write hits
  (water tiles are normally not written; could skip STONE there). village() includes title rooms 0x5e/0x5f.
- Player side (not researched): stones give no ground; the hop needs noclip (move_noclip) and a y override after
  the player's own ground snap.

## 3. Direct field-object instance (possible, NOT recommended; LOW-MEDIUM)
The town already has fg_stone* in memory: FUN_00599eb4(name) -> ResModel from the loaded Season file
(global 0x94ee4c: s8 +3 loaded, +0x14 resource; FUN_004a6bb8(res+0x34, name); verified disasm). fgobj objects
(FUN_0058faa0) do: wrapper ctor FUN_004edd3c (g3d::SkeletalModel, vtable 0x90295c, 12 bytes: +4 nw::gfx::Model,
+8 flag) -> FUN_004f11c0(wrapper, resModel, alloc, alloc, 0, 0, 1) (-> FUN_0048efe8 -> FUN_00736d00, no parent
passed) with an allocator object at obj+0x20 (built by FUN_005673c8, inferred); per frame FUN_00590c14 = drum pos
FUN_0052ddf8/FUN_0052e1ec + rotations -> FUN_004ee4c8(wrapper, mtx) (copies to model+0x4c, dirty 0x800) ->
FUN_004edd20 (vt+8, world update); g3d::Model vt+0xc FUN_004f1270 is probably the release. NOT found: how a new
model gets into the drawn scene, and the safe teardown order versus the fg resource / StageHeap at scene change.
The furniture actor gives all of that for free; the only reasons to go this way would be to save actor slots or
to keep the seasonal rock texture.
Rejected: writing rocks into the item map (saved in the save, tile-locked, shovel/money-rock gameplay); PWP
structures (save slots, footprints, no fitting model).
