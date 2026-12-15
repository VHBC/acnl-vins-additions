# Residents: buildings, house footprint, whereabouts (2026-10-28)

- Buildings: save +0x4BE88, 58 x {u16 id, u8 x, u8 y}, empty = {0xfc, 0, 0}; CRC-32C at +0x4BE80 over +0x4BE84
  .. +0x44B8 (found by search, verified on the save). Villager slot s's house = building 0x08 + s (slot 7 empty <->
  no 0x0f). Others seen: 0x00 player house, 0x50.. town buildings, 0x93 (x2), 0x90, 0xa8, 0xb7, 0xc6, 0xbe, 0x60.
  x, y = tiles of the 7x6-acre map = world position / 32 (player at world (861, 2298) next to house 0x00 at (23, 66)).
- House footprint (Strc/data/hobj/npc_house/hobj_npchouse_%02d.bin: 16x16 cells x 10 bytes around the anchor):
  5x5 at x-2..x+2, y-2..y+2, path x-1..x+1 at y+3; door faces +y. (Anchor = centre: inferred from the grid.)
- Slot status: +0x2508 (0 settled; 1 after a move-in; 5 planned; install puts the flag here), +0x250a u16 year,
  +0x250c month, +0x250d day (moved in), +0x250e "at home today" (FUN_0010e7ac each morning: all 1, up to 5 set to
  0), +0x250f where (0 town, 2 own house = room 0x1b + slot, 5 room 0x2b, 6 room 0x32, 8 rooms 0x38-0x3c, 0x15
  room 0x3f, 0x16 room 0x3c: FUN_006a183c), +0x2510 flags.
- Install: FUN_003089d4(villagers, &id, flag) (Thumb): first empty slot (or +0x2508 == 6), FUN_0030bd9c setup,
  FUN_0030bc90(villagers, slot, index, flag) (+0x2508 = flag, +0x250e = 1, +0x250f = 2, date). It does not place a
  house; the plot comes from elsewhere in the day's move-in.
- Debug: main menu "Residents..." (blob/villagers.c res_*, main.c PG_RES*): add (install flag 0 + building +
  ground cleared), move out (FUN_00308354 + building removed), move house (player stands on the path), home / out.
  All followed by fix_crc (villagers, town map, buildings).
- Custom villagers: add_now(id, ci) takes the alias after the checks, then the stock install + installed(slot) (custom template and items). Residents' add list shows unused custom villagers first; Custom content > Villagers > one has "Move in now (house here)".
