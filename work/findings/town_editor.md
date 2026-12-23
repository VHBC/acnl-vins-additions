# Town editor: what the save's town data means outside the game (2026-12-21)

Facts used by the town editor (a separate Windows program). File offsets of garden_plus.dat (0x89B00 bytes).

## Where things are
- Buildings: 0x4BE88, 58 x {u16 id, u8 x, u8 y}; empty id 0xfc; x, y are whole-map tiles (the border acre is 0..15).
  Checksum (CRC-32C) at 0x4BE80 over 0x4BE84, length 0x44B8.
- Town block: acre ids 0x53484 (7 x 6 u16), items 0x534D8 (20 acres x 256 u32, acre ay*5+ax, tile ty*16+tx), steps
  today 0x584D8 (20 x 256 bytes), grass 0x59900 (128 x 128 bytes). Checksum at 0x53424 over 0x53428, length 0x1E4D8.
- A town that is not 5 x 4 keeps the acre ids (10 rows x 11 u16 at 0x20), the acres outside x < 5, y < 4 (items at
  0x100, slot ay*9+ax; steps at 0x12100) and all its grass (0x16900, 0x8000 bytes) in vins_bigtown.dat (0x1E900
  bytes, no checksum). The save's own acre ids are then filler (0x109). The grass is 256 tiles wide when the map is
  wider than 128 tiles (wide_grass = 1), else 128.
- Villager in slot s: u16 id at 0x292D0 + s * 0x2518 (0xffff: empty); the house is building 8 + s.

## Grass wear
- One byte a tile: 255 = full grass, 0 = bare dirt. A fresh town is mostly 250..255 with patches around 64..128.
- Byte index = 64 * (((y >> 3) % 16) * (width / 8) + ((x >> 3) % (width / 8))) + m, where m interleaves the low three
  bits of x and y (x0, y0, x1, y1, x2, y2), the same order as the table at 0x8574c8.
- Tiles of the border acres read as 0 in a sized town (they are never written there).

## Buildings
- Welcome amiibo ids are the original game's from 0x00 to 0x8b; from 0x8e on they are two higher (a cobblestone
  bridge west-east is 0x93, not 0x91). Checked on two towns: the bridge directions fit the rivers.
- Seen: 0x54 station, 0x5a crossing, 0x5b bulletin board (all in the top border acre), 0x50 town hall, 0x58 Re-Tail,
  0x59 plaza tree, 0x5c dock (on the beach), 0x5d something in the sea in front of the dock, 0x00 player 1's house.
- Footprints used for drawing: a villager's house is 3 x 3 round the stored tile plus the door tile below; a
  player's house and the town hall 5 x 3 plus a door tile; Re-Tail 5 wide; the plaza tree 3 x 3.

## Acres
- The map screen's pictures (Layout/Menu/map_village.arc, grd_*.bclim, name table 0x94e4c4) are 64 x 64, exactly
  4 px a tile; the top strip's are 64 x 40 (the lower part of the acre). 216 of the 361 names have a picture.
- The paving of the town square (grd_F_H_*), of the town hall's yard (grd_F_O_*), of Re-Tail's yard (grd_F_R_*) and
  in front of the station (grd_F_S_*) is part of the acre, not of the building: to move one of these places, the
  acre has to change too (swap it with another flat acre and move the building by the same amount).

## Cliffs (vins_cliffs.dat, see cliffs.md)
- The editor keeps only "raised or not" and the ramps; the cut corners follow from them by the maker's rule. Recomputed
  from the game's own layouts (5 of them) they come out byte for byte the same.
- The room an acre's edges need can be counted without making the mesh: triangles exactly (36 rock indices per tile side
  or diagonal with a wall), vertices as an upper bound (rock at most 88 too many, grass at most 5, against the game's
  own numbers for 20 acres).
- Whether ground can be raised depends on the acre: only the plain grass acres (0, 1, 2, 6) have a model that can be
  replaced, so ponds, rivers, beach and paved yards never can.

## Not known
- Whether the game minds a house on water or a cliff when it loads (the editor does not check terrain).
- What 0x5d is exactly.
