# Fishing cast: where the float lands (static research 2026-11-07, USA WA)

Feature: blob/fish.c (hold A with a rod to aim, let go to cast; tap = stock cast; B cancels).

## Cast path (V = read in decompile/disassembly)
- A handler `FUN_0067bec0` (outdoor branch): held-item category `FUN_003117bc(item)` == 3 (fishing rod) ->
  `FUN_0066fb94(player, query)` (its only call, bl at **0x67c018**). Talk / pick-up checks run before it.
- `FUN_0066fb94`: start = rod object's float position (rod +0x644) or the player position; spot from
  `FUN_00763b7c(player, out)` (its only call, bl at **0x66fc5c**):
  - spot = 94.0 (literal 0x763c14) ahead along yaw (`FUN_007622f0(94, pl, out, yaw, 1)`), y = `FUN_006c5c60(spot, 0)`;
  - returns 0 if that ground is above the player's y (+0x18), else `FUN_006f9230(16.0, spot)` (water at the spot and 8
    points round it at the radius).
  - 1 -> `FUN_00659f14(pl, spot, start)` -> player state **0xB0** (cast); 0 -> `FUN_0067f208` -> state **0xB1** (float
    drops on land, comes back).
- State argument (`FUN_00656c20` -> block copied to player +0x8bc): +0xE..+0x13 start (3 x s16, x4), +0x14 spot (x, z as
  s16 x4, `FUN_005d41b8`). Other players get this, so they see the same cast.
- 0xB0 enter `FUN_00669a08` -> `FUN_006c1a8c(rod, pl, mtx, start, spot)`: rod +0x650 = spot (x, ground, z), +0x654 = water
  surface there (`FUN_006c5ef8`), +0x6cc = 1, rod state 1.
- Player state table 0x843634 (0x1c each): 0xB0 enter 0x669a08 / update 0x65c3d4 (anim 0x87 then 0x89; when rod state == 4
  -> state 0xB2 with the float position).

## Rod object (tool pool `FUN_001c4384()+0xecd0`, handle at player +0x348/+0x34c)
- State byte +0x640, table 0x95c580 (0x1c each, `FUN_006c00b8(rod, state, pl, mtx)` switches).
- 1 (enter 0x6c31fc, update 0x6c2dcc): wind-up swing, 23 frames; then 3 if +0x6cc else 2.
- 3 (enter 0x6c2d60, update 0x6c1f48): flight. 38 frames (0x26 at 0x95c554), gravity -0.45 (0x95c550); vy0 by
  `FUN_005d4608` so y meets the surface at frame 38. Rising: `FUN_00565958(0.08, 12, 2, pos, spot)`; falling: x/z +=
  (spot - x/z) / frames left -> **lands exactly on the spot at any distance**. Crossing +0x654 downwards -> state 4.
- 4 (update 0x6c2528): in water; drifting with a current spawns 0xEC cg_fsh_floatwait on handle rod +0x768.

## Particle handles (SeadParticleHandle, vtable 0x8f39ec, 0x18 bytes)
- ctor `FUN_003166a8(h)`; +0xc emitter set, +0x10 serial (alive if == es+0xc), +0x14 bit0 linked in list 0xabe0ac.
- start `FUN_002073dc(h, id, pos, s16 rot[3], scale (0xae5664 = none), curve, kind)` (stops the old one first); move
  `FUN_002e6500(h, pos, rot, curve)`; stop/fade `FUN_002e6368(h)`. The rod passes curve = 1, kind = 0, raw map coords.
- Effect ids = index in Particle/seadPtcl.ptcl (work/findings/scratch_villager_kiss/emitter_sets.txt). Fishing ones:
  0xE6 floatcatch, 0xE7 floathit, 0xE8 floatin, 0xE9 floatmiss, 0xEA floatout, 0xEB floatpick, 0xEC floatwait.
- Effect height: `FUN_006c81f8(pos, 0)` (water surface or ground).

## Input
- A pressed for the A handler = input block player +0x91a bit 6 (`FUN_007626c0`; campground rooms, flag 0x10000000,
  read +0x906 instead). The stick read c_stick (0x68d8ac) runs after the buttons are in the block and before the A
  handler in the same tick, so setting/clearing bits there is seen by the stock.
