# Custom player animations

## Playing (blob/anim.c)
- Animation manager object at 0xa14b5c (literal at 0x1abfa4). ID -> resource: FUN_0076f954(mgr, id) returns
  `mgr + 0xe80 + id*0x10` (first word = the CANM in the loaded bcres) when id < 0x276 and the ID's group
  (AnimParam byte +0xf >> 4) bit is set in `mgr + 0x35e0`; otherwise `mgr + 0xf40` (= ID 0xc's entry).
- AnimParam.bin: 18-byte records, FUN_006e5718(id), table pointer at mgr + 0xe74, 0x276 records; out-of-range IDs
  get record 0.
- Play: FUN_001ce548(model, id, loop, flags, 0, start, speed, blend x3) -> FUN_001cf6d4 -> FUN_001abfb4 ->
  FUN_001abd24, which reads the entry once and binds it with FUN_004eedec(model + 0xcc, slot, res) ->
  FUN_004ef77c (AnimEvaluator ChangeAnim). Slot IDs at model + 0x70 + slot*2 (previous at +0x68). Same ID and no
  flag 8: no rebind. A player's model is actor + 0x1b4.
- So custom animations play as ID 0xc (nml_wait1) with that entry's word swapped for the call only. No limit or
  table patch needed; nothing stock is replaced.
- IDs: humanAnimCommon dict index + 1 (0xc nml_wait1, 0x16 menu_change1); other files' IDs follow.

## Format (tools/cgfx_anim.py has the full description)
- DICT Patricia tree: bit n = (name[n >> 3] >> (n & 7)) & 1; builder reproduces all 404 dicts of humanAnimCommon.
- CANM element type 8 (baked QuatTransform: per-frame quaternion / vec3 tracks, frames 0..N plus a copy of the
  last) — what we write. Type 5 (per-component Euler curves: constant / absent / curve; 8 key quantizations) is what
  most game animations use; the reader samples it.

## Tools
- tools/cgfx_model.py: skeleton, skinned meshes (smooth = model space, rigid/none = bone space), textures.
- blender/vins_anim (dist/vins_anim-<ver>.zip via tools/build_addon.py): Add Player / Add Villager, IK controls
  (pole angle = standard formula + pi; limbs pre-bent 0.03 rad in FK because the game's rest limbs are straight and
  Blender's IK cannot start a bend), Import Game Animation, Convert to IK (bakes controls; within 0.0005 tiles),
  Export to Mod (romfs/Vins/Anim/<name>.bcres, baked from the evaluated pose).
- Import -> export of nml_wait1 / menu_change1 / chair_sitdown_wait1 round-trips to 1e-8.
