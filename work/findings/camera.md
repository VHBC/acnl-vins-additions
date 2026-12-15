# Camera (2026-10-27)

- BsCamera (vtable 0x8f87cc; slot 9 execute FUN_0068f6c8, slot 12 draw FUN_0068f494, create FUN_0068f4e8). Its game
  camera (CameraGame, vtable 0x8eb118, 0x1c0 bytes, FUN_001a684c) at BsCamera +0x1a4; a second one at +0x1a8.
- Execute: game camera vt+0x10 update, then FUN_0068ecd8(bs, bs+0x14 camera, bs+0x29c view matrix, game camera,
  main): view from target = game camera +0x24, eye = +0x30, up rotated by -(s16 +0x1c) and (s16 +0x1e); main = 1
  runs eye/target through FUN_0052e1ec (the rolling world). Then camera vt+8, FUN_007467c8.
- Debug first person (blob/fpcam.c, JT81 at the bl 0x68f704): swaps eye/target for the player's head view around
  the call and restores them after.
- Player skeleton (Player/sklt_mdl/Common.bcres): head bone y 26.4, top ("feel") 37.4, chest 17.8, base 14.
- Yaw: FUN_00565cc0 = atan2(dx, dz) as s16 (0 = +Z, 0x4000 = +X).
- Live town values: game camera +0x04 player position, +0x14 30.0 (fov), +0x18 16.0, +0x1c pitch 6917 (~38 deg),
  +0x1e yaw 0, +0x20 distance 300; target = player + (0, 30, 16); eye = target + 300 (0, sin p, cos p).
- FUN_0068ecd8 main path: eye' = FUN_0052e1ec(eye) -> FUN_004ee2b0 (camera position); target' = FUN_0052e1ec(target)
  (also returns the drum roll) -> FUN_004f1e44(camera, target', -pitch, yaw, roll): target, and the UP vector from
  the angles. Changing eye/target alone tilts the view (first try); first person zeroes the angles for the call.
- FUN_0052e1ec(out, pos): the rolling world (FUN_0075d178) relative to the game camera's target (+0x24); rooms with
  flag 0x10000000 use FUN_0052ddf8; elsewhere a plain copy.
- Stick: sead controller (pad = **(*0x9752d4 + 0xd8)) left stick +0x11c x / +0x120 y (up = +y); +0x110 held bits.
  Player input FUN_0068d410 (from 0x64e0d0) reads it through FUN_00521e74 (only caller: bl 0x68d8ac; zeros while
  FUN_005ce6dc says input is locked): player +0x90c/+0x910 stick, +0x914 magnitude (<= 1), +0x918 = atan2(x, -y)
  + camera yaw (FUN_0057ba08(game camera target, eye)). Debug first person: JT82 c_stick (tank controls).
- Writing the pad's stick over RPC did not move the player (the controller update overwrites it each frame).
- BsCamera pointer: *0x94edd4 (and +4), set by its create FUN_0068f4e8.
- Projection: the camera at bs+0x14 (FUN_004f1ed0) keeps its parameters at +0x10: FUN_0054a98c(params r0, near
  s0, far s1, fovy s2 radians, aspect s3) -> +0x94 near, +0x98 far, +0x9c fovy, +0xa0..+0xa8 sin/cos/tan(fovy/2),
  +0xac aspect, +0x04 changed flag; the projection is built from those in the camera update (vt+8). Town: fovy
  0.384 (22 deg), aspect 1.667, near 50, far 1750. FUN_007467c8 (after the update) only copies them to bs+0x1ac:
  writing the fov there (first try) changed nothing. Debug first person sets them with FUN_0054a98c.
- Drum parameters: FUN_0060c5c4 -> 0x9ab614 (town: R 376.92, k 0.11719, 0, 60, 512, -112, 268, 0.3, 0.08); set per
  scene by FUN_0052db0c (table) / FUN_0060c560; [2] scales the horizon term of FUN_0075d178 ([6],[7],[8]); [3] read
  by FUN_004dcc80 (FUN_0075d150); k and R also read by FUN_0022aa54 (a GPU command list). Debug "Flat world":
  R x6, k / 6 was tried and REMOVED: the ground vanished and objects floated in the sky.
- The ground is baked: each acre model (with m_ocean / m_river / m_fall materials) is a pre-bent mesh placed once
  at load by FUN_006d01a8 -> FUN_004dcc80(matrix, acre x, acre z): x = acre x * size, rotated about X by
  a ([3], 60) x acre z x const. Parameters: FUN_0060c560(out, scale, {a, b, c}, horizon) from the table 0x9516c0:
  k = a / b, R = b C1 / (C2 a) + c (town a 60, b 512, c -112). Flattening would need unbent acre models plus the
  drum switched off (room flag 2 / FUN_005b4c94) for everything else.
- Debug camera zoom (2026-11-17, port_fpcam.cpp `CamZoom`, Toggles row "Camera zoom": OFF / 2x..8x): the main
  camera's fovy divided by the zoom through the same setter FUN_0054a98c, near plane kept. The town camera's target
  (player + (0, 30, 16)) is at head height, so it closes in on the face. The camera's own values are kept and put
  back; if the game sets its own projection meanwhile (seen as +0x9c no longer being what we set), that becomes the
  kept value and the zoom is applied again. USER-CONFIRMED in game 2026-11-17.
- A first person fovy above 30 degrees (vertical) garbles Azahar's top screen (surfaces at the wrong scale, at 5x
  resolution) until the emulator restarts; the debug slider is capped at 15-30, default 30.
