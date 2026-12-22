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

## The mark's own effect (2026-12-19; boot-tested, look not yet seen in play)

### Particle files
- The particle object (`*0x957308`): +4 the system, +8 the main file, +0xc the minigame file. The system (made by
  0x550564) has room for 3 files (config byte + 1): slot pointers at `*(system+8)`, count at system+0xc. The game
  fills slot 0 (main, 0x207b1c) and slot 1 (minigames, 0x20763c) only; slot 2 is free.
- `0x54ee94(system, heap, file, slot, mode, 0)` registers a file: mode 1 copies the textures to VRAM (main), 0 uses
  them where they are (minigames). The file must stay in memory; its textures must sit in linear memory.
- `0x2073dc`'s last argument picks the file: 3 or 4 = slot 1, 5 and up = slot 2 (group 0), else slot 0.

### File layout (SPBD, version 11)
- Header 0x1c: magic, version, +8 set count, +0x10 name table, +0x14 texture table, +0x18 its size.
- Sets, 0x1c each from 0x1c: +0 a group word, +8 name (offset in the name table), +0x10 emitter count, +0x14 offset
  of a table of {emitter offset, 0}. (The older note's "0x24, +0 name" is the same thing counted from +8.)
- Simple emitter, 0x1f4 bytes (type 1 = complex, 0x2f4, with a child part from +0x208):
  | at | what |
  |---|---|
  | +0 | type; +8 random seed (0 = random); +0xc name |
  | +0x14 | texture: u16 width, height; +0x18 u16 format (the GPU's numbers: 3 RGB565, 4 RGBA4444, 5 LA8, 7 L8, 8 A8, 9 LA4, 10 L4, 12 ETC1, 13 ETC1A4), +0x1a smaller copies, +0x1b wrap (low nibble across, high down: 0 mirror, 1 repeat, 2 clamp), +0x1c 0 = smooth; +0x20 size, +0x24 offset in the texture table |
  | +0x2d | 1 = the particles follow the emitter when it is moved |
  | +0x34 | where particles appear: 0 the spot, 1 somewhere within the radius at +0x38 |
  | +0x84 | a particle's life in frames (0x7fffffff = for ever), +0x88 random part |
  | +0x90 | blending (table 0x97e698; 0 = the usual see-through one) |
  | +0x98 | depth test type |
  | +0xa8 | three RGBA colours (floats); +0xd8 colour scale, 255 = full |
  | +0xf4 | alpha: start, change over the first part, change over the last part; +0x100, +0x104 where the parts end (% of life) |
  | +0x108 | size x, y: start; +0x110 change over the first part; +0x118 over the last; +0x120, +0x124 part ends (%); +0x128 random part |
  | +0x12c | how the picture faces (2 = flat on the ground) |
  | +0x134 | how texture and colour mix (table 0x98189c; 1 = the one the game's RGBA4444 pictures use) |
  | +0x138 | turn x, y, z (u32, a full circle = 2^32), +0x144 random parts, +0x150 spin a frame, +0x15c random parts |
  | +0x170, +0x1a0 | the emitter's matrices (+0x18c / +0x1bc = height above the spot) |
  | +0x1d8 | texture scale x, y |
  A part end at 100 % divides by zero: keep the last part at least a frame long.

### What the mod does
`own_fx` (port_fish.cpp), at the first aim: copies the settings of the game's `cg_joro_ato` (set 0xf7, the wet patch
of the watering can: one flat picture) out of the game's file in memory, changes the fields above, draws two 64 x 64
RGBA4444 pictures and registers the result in slot 2. Set 0 = target, set 1 = X. Falls back to the game's effects
if the slot is taken or the game's file is not as expected.

### Why the first version of the own effect was invisible (2026-12-19)

The first version copied its settings from `cg_joro_ato` (set 0xf7, the wet patch of the watering can) and switched
"follow the emitter" (+0x2d) on. The game accepted the file and drew the picture every frame, but at position
(0, 0, 0): nothing on screen. What the emitter fields do together:

- +0x2c / +0x2d / +0x2e go in fixed combinations in the game's file: 1/0/0 (stays where it was made), 0/1/0 and
  1/1/1 (follows its emitter).
- +0x130 is 1 only in effects that stay where they were made. With +0x130 = 1 and +0x2d = 1 the position handed to
  the shader is zero, whatever +0x2e says.
- A base that already follows its emitter works: `cgu_fsh_move` (set 0x1fa, the ripple of a swimming fish; flat on
  the water, facing 5). The mod now copies that one and sets: one picture a start (+0x74 = 1, +0x78 = 0), height
  0.8 (+0x18c, +0x1bc), picture scale 1 (+0x1d8, +0x1dc: the base shows a quarter, mirrored).

How it was seen without a picture: the renderer's draw log (GPU watch) set to the effect file's memory range logs
the vertex shader's values for draws with the mod's pictures: position in c8.xyz, fade in c9.y, size in c9.zw.
