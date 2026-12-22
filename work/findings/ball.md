# The town's ball

A ball that lies about in the town and rolls when somebody runs into it, as in the GameCube game. New Leaf has no such
thing; its nearest relative is the snowball. Program: `native/port_ball.cpp`; model: `tools/build_ball.py`.

## The snowball (AcSnowBall, profile 0x203)
Its class is in ModuleWinter.cro, loaded in winter only, so it cannot be used all year. Everything it collides with is
in the main program:

| address | what |
|---|---|
| 0x614a64 | (s0 radius, r0 result, r1 position (corrected in place), r2 the position before, r3 actor or 0, [sp] who, [sp+4] what to test, [sp+8] 0): pushed out of the terrain's walls and all colliders. The player and villagers use it too |
| 0x614788 | the snowball's "what to test" (0x175c); its "who" is 0x80. Players and villagers: 0x614760 (0x1d6c), who 1 |
| 0x6148e4 | clears the result (0x4c bytes): +0 bits (0xf a wall, 0x10 the ground), +8 number of walls, +0xc their normals (0x10 each) |
| 0x6c5c60 | (pos, 0) ground height |
| 0x6c5d30 | (out, pos, 0) ground normal |
| 0x6c8760 | (pos, 0) is it water; 0x6c5ef8 the water's height |
| 0x5ce2a8 | (pos, 0) the current, 0..7 in eighths of a turn (yaw = n << 13), 8 none |
| 0x6eefa4 | (s0 size, s1 second size, s2 height (< 0: on the ground), s3 darkness, s4, r0 pos, 0, 1, 0) a round shadow for this frame; has to be asked for in a draw |

Only the colliders' base class has its callbacks in the main program, and those do nothing, so actor 0 is safe.

## The piece
The game's own "ball" item (rmk_sch_ball) in its black and white design, as hidden custom item 0x3D00: spawned each
visit from the furniture manager's frame, never put on the map (hook 0x575840) and without the placed mark, so it is
not picked up. Its middle is the model's origin.

- A furniture piece's model matrix is made anew every frame: 0x570950 asks 0x750a48 (hooked for the rolling world) and
  hands it to the model, then writes the plain matrix from +0x14 and yaw +0x2e to +0x548. A turn about other axes
  therefore goes in after 0x52e294, in the hook of 0x750a48.
- 0x5755cc is the piece's draw. Its first call (0x5755dc) is where the ball's shadow is added.
- BsNpcMgr (*0x950148) +0xeb54 / +0xeb58: begin and end of its list of actors (4 bytes each, 0 = gone).

## Test
`ACNL_BALL_TEST=1` puts a ball in the title screen's town and logs trials: kicks in all directions, drops into the
river and into still water.

## Water
- Rivers: surface at 96 and up, and their current leads to the sea. The sea (surface about 32) has currents too, but
  they lead out of the town, so the ball heads for the nearest land there instead.
- The player's and snowball's wall test closes the sea off from the beach and catches on river corners; a floating ball
  looks at the ground height round it instead.
- Under a bridge the ground is the deck (attributes 0x50..0x5f, height 128) and it is no water: the ball looks for water
  at the same height on the far side and goes straight through.
- The title screen's town has two waterfalls and no mouth: its two currents meet at tile 23,32 and the ball stays there.
