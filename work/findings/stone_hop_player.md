# Stone hop: taking full control of the local player (static research, nothing run)
V = read in disassembly / decompile / data, I = inferred, untested in game. Scratch (state + attribute dumps, anim scans):
a session scratch folder `agent_hop\` (not kept) (states.txt, attr.txt, anims.txt, hop*.py).

## Recommended design
1. **Park the player in stock idle (state 6), don't change state.** Idle keeps nml_wait1, draws normally, never touches the skeleton
   (anim_upper_body.md), and only walks when the input block says so. No stock state is a pure "hold": talk 0xf / menu 0x16 take no
   input (attr byte5 hi-nibble 6) but still run move mode 0 (gravity+collision) and 0xf snaps to +0x8ca and turns to its partner (V).
2. **Mute input in the existing `c_stick` hook** (fpcam.c, JT82, `bl FUN_00521e74` at 0x68d8ac inside the input step FUN_0068d410).
   When it runs, this frame's buttons are already in the player's block (A sampled at 0x68d754, before 0x68d8ac: V). While stone mode
   is on: remember `pl[0x91a]` (pressed) / `pl[0x91b]` (held) and the real stick, set both bytes to 0, return a zero stick -> no
   walk/run/A/Y/B for the stock code; FUN_0065991c (A -> talk request FUN_0052c1a0, button -> state 0xe4) gets no buttons (its
   button-free checks run as when standing still). When c_stick is not reached (no control) the block was already zeroed at the top of
   FUN_0068d410 (V). The bank trigger lives here too:
   `!stone_on && pl[0x1a9]==6 && (pl[0x91a]&0x40) && at_bank_spot && facing_stone` -> start the hop and clear the bits, so the stock
   A handler (fishing cast etc.) never sees that press. No new IPS patch needed. (V for the code path; I that nothing else reads input.)
3. **Own the position in `hook_move`** (JT5, 0x68d144 in the execute; 0x6897ec/0x689820 are only the grab path from the A handler):
   `if (stone_on && actor == player_get_local(4,0)) { write pos +0x14/18/1c AND old pos +0x20/24/28 = hop point, yaw +0x2e;
   return player_move_stock(actor, 3); }`. Move mode 3 = no gravity (table 0x8429ec = 01 00 01 00 01 per mode), no BG resolver, no
   class/step revert, no safe-pos update; it only clears the BG record (FUN_006148cc(pl+0x494)) (V). Doing it here (inside the
   execute, before FUN_00655070/FUN_0064d9d4) keeps the tile tracking and effects on the held spot (V), camera/model same frame (I).
   Mode 3 is the attr of ~30 stock scripted states (e.g. 0x44-0x48, 0x5e-0x61, 0x83-0x87; V table, I meaning). Don't use `move_noclip`: it only
   unconditions the revert/wall branches (0x64f924..0x64fc14); gravity still applies in mode 0 (V for the patch list, I for the result).
4. **Animate the model directly** (`FUN_001ce548` on pl+0x1b4, as kiss.c / anim.c), play SE_ACT_JUMP_*/LAND_* yourself.
5. **Release on a bank spot**: pos = old = safe (+0x1558/+0x155c/+0x1560) = spot with y = `FUN_006c6640(pos,0)`, yaw +0x2e (+0x34),
   `model_anim(m,0xc,1,0xF,0, 0,1,8,8,8)`, stone_on = 0. Next frame the stock move resumes. Bail out the same way (teleport to the nearest
   bank spot) on room change, `NEXT_ROOM != 0xa5`, or player actor change.

## 1. Player control facts (V unless marked)
- Execute 0x68d0a4: `FUN_0064df88` (input; FUN_0068d410 only if +0x171 bit5 = local) -> `FUN_00653a68` (push FUN_0065179c,
  FUN_0065991c, state update PMF 0x843634+state*0x1c+8) -> mode = attr[state].byte5 & 0xf (attr table 0x842c20, 10 B/state, FUN_0064f390)
  -> `FUN_0064f610(pl, mode)` at 0x68d144 -> FUN_00655070 (effects) -> FUN_0064d9d4 (tile +0x47c/+0x480 tracking). Idle attr byte5 = 0x20.
  Pre-execute FUN_0064cc24 -> FUN_0057b990: old pos +0x20.. = pos, old rot +0x32/34/36 = rot +0x2c/2e/30 every frame.
- Input block (written only by FUN_0068d410): +0x90c/+0x910 stick x/y, +0x914 |stick| (clamped 1.0), s16 +0x918 stick world yaw,
  +0x91a pressed / +0x91b held bits: bit0 B|L|R, 1 Dleft, 2 Dright, 3 Ddown, 4 Dup, 5 Y(0x10), 6 A(1); +0x91c/d stick dir vs facing
  (only if |stick| > 0.4), +0x91f = 1 "input valid". Previous frames at +0x8f8.. / +0x8e4... Sampled only if +0x171 bit7 clear and
  +0x177 bit0+1 set (armed by FUN_006742c0, called only for states with attr hi-nibble 1..5); block zeroed first unless +0x178 bit3
  ("reuse last input", set by the stock after entering 0xe4). Idle FUN_00652c34: -> 0xd walk only if +0x91f && +0x914 != 0.
- Other snaps that won't fire here: +0x177 bit7 (execute skips the move, y = ground; set only by FUN_0068778c when actor param +8
  == 8) and +0x178 bit0 (move snaps y to ground in any mode; set only in FUN_0064c5f8, vtable 0x8f86b0, when spawned overlapping).
- Yaw: s16 +0x2e, 0 = +Z, 0x4000 = +X. Smooth turn: `FUN_006547e4(pl, s16 target, 5, 0x3000, 0x200)` (5th arg on stack, stock use
  0x674520 sets r2 = 5, r3 = 0x3000; 0x200 per villager_kiss.md), returns 1 when reached. Direction to a point:
  `s16 FUN_0057ba08(Vec3 *from, Vec3 *to)` = atan2(dx, dz). A snap is +0x2e (and +0x34 old yaw) written directly, as kiss.c does.
- Safety: also refuse ModuleOutdoor talks (c_check_req) / c_npc_talk while stone_on, as for the kiss (a villager-started talk would
  still hold position via hook_move, I). Menus from the touch screen still open (state 0x16, position held, I); refuse them if unwanted.

## 2. Player on a river tile (V for code and tables)
- Ground attribute: `FUN_006c588c(pos,0)` (4 triangles per cell); class = table 0x95d91e[attr] via FUN_005ce12c:
  class 1 = 0x1b-0x22, 0x94-0x9b, 0xef-0xf3 (river/waterfall: surface = bed + 16, table 0x95de9c); class 2 = 0x1a, 0x23-0x2a,
  0xad-0xb1 (sea: surface = sea level 32.0); class 3 = 0x10; 0x19 = class 0 (walk-in-water sounds). River vs sea naming is I.
- Stock move, local player, mode 0/1: gravity (y -= 32*0.5 in modes 0/2/4), BG resolver FUN_00614a64, then if FUN_00765590(pl,0) or
  class not in {0,2} or any of 5 points (0,0) (+-3,+-3) differs > 32 in height (FUN_006c6640) -> pos = old = **safe pos +0x1558..**
  (snap back to the last good spot). Safe pos updated only when all 5 points pass. So a river position is undone every frame.
- No fall/wet state for rivers: idle/walk call FUN_0064dd00 -> **state 0x1f (swim, I)** only if class 2 AND ground (FUN_006c5c60) == 0.0
  AND water surface (FUN_006c5ef8) > pos.y. Wading effects (FUN_0066565c) only if surface - y > 30. Keep the stone top above
  `FUN_006c5ef8(stone,0)` (e.g. surface + 6) and nothing triggers; with mode 3 the revert can't happen.
- Bank landing spot: first land tile centre, >= 4 units from water on both axes (the 5-point check), y = FUN_006c6640(pos,0).

## 3. Hop animation (V = CANM data, FK of 'base' via scratch_anim_upper_body/fk.py; I = how it looks)
- No "jump" in the always-loaded Common pack (fly_up/fly_land/ladder_up/pitfall_outC are pack 11 MinigameEscape, not in town).
- **0x12e boat_standupA** (Common, 49 f): f0-21 seated/kneeling (thighs 57-119 deg), f21-37 spring off with 57 deg forward lean, base
  +7 at f25, lands standing f37, settled f42. Prototype: `model_anim(pl+0x1b4, 0x12e, 0, 0xF, 0, 21.0f, 1.0f, 4,4,4)`, move the actor
  over f23-37 (~14 ticks), then wait 0xc (blend 8). I: reads as crouch-and-leap.
- **0xda pitfall_outA1 / 0xdb outB1** (29/28 f): base -4 -> 32 at f10 -> 14 at f18 with a full forward somersault; nice for the dive
  into the waterfall: start at frame 4 (base 13.3). **0x16 menu_change1** (outfit change): flip with a half turn, +32 at f9-10.
- Play/stop: `FUN_001ce548(model, id, loop, 0xF, 0; s0 start, s1 speed, s2-s4 blend)`; current id u16 model+0x70 (= pl+0x224);
  frame `FUN_0070acac(model,0)`; freeze = replay at frame with speed 0; idle never restarts the wait, so restart 0xc yourself.
- Best: a custom hop through vins_anim (Add Player, ~22-26 f at 30 fps: crouch, take-off ~f5, airborne to ~f15, land, recover to the
  nml_wait1 f0 pose; **no root motion** (the blob moves the actor; only 'base' bobs, bind y 14); loop off; Export to Mod ->
  romfs/Vins/Anim/<name>.bcres; loads at boot (anim.c pool 0x20000, 64 anims); `canim_start(pl+0x1b4, canim_find(name), 0)` (plays as
  ID 0xc, stock untouched), back to the wait as canim_tick does.
- Sounds (all seq file 616 + bank 0x300008c in group 0 = always loaded, same as JUMP/LAND_WATER; V): SE_ACT_JUMP_GRASS 0x1000757,
  JUMP_SOIL 0x1000759, JUMP_STONE 0x100075b, LAND_GRASS 0x1000768, LAND_SOIL 0x100076a, LAND_STONE 0x100076c, JUMP/LAND_WATER
  0x100075d/0x100076e. `FUN_0058d3b4(id, 0.0f)` or at the player `FUN_0068dc14(pl, id, 0)`. Whether stock anims add their own: I.

## 4. Pad (V)
- sead controller: `m = *(u8**)0x9752d4; if (*(u32*)(m+0xd0)) pad = **(u8***)(m+0xd8)`: +4 pressed, +0xc repeat, +0x110 held,
  +0x11c/+0x120 Circle Pad x/y (float, up = +y). Bits: A 1, B 2, Y 0x10, L 0x2000, R 0x4000, touch 0x8000, D-pad U/D/L/R
  0x10000/0x20000/0x40000/0x80000 (vapecord: X 8, circle-pad digital 0x100000-0x800000, I). vui.c `vui_keys()` already reads +4/+0xc.
- Game helpers (return 0 while input is locked, FUN_005ce6dc): pressed `FUN_00521d3c(mask)`, held `FUN_00304c1c(mask)`, stick
  `float *FUN_00521e74()` (hooked as c_stick: call stick_stock() for the real one).
- World yaw of the stick, as the game: `FUN_00565cc0(s0 = x, s1 = -y)` (0 = stick down) + `FUN_0057ba08(gc+0x24 target, gc+0x30 eye)`,
  gc = `*(u8**)(*(u8**)0x94edd8 + 0x1a4)` (0x94edd4 holds the same BsCamera). Turn only if |stick| > 0.4 (game's threshold).
- In stone mode prefer the values captured in c_stick (`pl[0x91a] & 0x40` = A this tick); input runs with the logic at 30 Hz (hfps.c).

## Integration notes / risks
- cave.c `enter()` stores the player's current position as the return spot (cv_pos) and waits 20 idle frames: for the waterfall pass
  the bank spot instead (else the player returns into the river, and with safe pos = arrival point the stock move can't get them out).
  Drop stone_on when the warp starts (NEXT_ROOM != 0xa5) so hook_move doesn't fight the room change.
- Untested: player shadow over water (may draw on the river bed), saving from Start while on a stone (where the reload spawns),
  online play, tool-holding idles (require state 6, bare hands).
