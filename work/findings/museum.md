# The museum's records in the save (2026-11-20)

Source: Vapecord-ACNL-Plugin include/core/game_api/GameStructs.hpp (ACNL_TownData) and src/features/SaveCodes.cpp
(CompleteMuseum); checked against the user's personal save and the test copy's (counts and dates sensible). Offsets
are garden_plus.dat's, the same in the game's save buffer (*0x95bf74).

- 0x6AEB8: MuseumDonationDates[0x112], 4 bytes each {u16 year, u8 month, u8 day} (0 when not donated)
- 0x6B300: MuseumDonations[0x112], one byte each: the donor's player index + 1 (0 = not donated)
- order (start, count): fossils 0, 67 (items 0x3130..0x3172); fish 0x43, 72 (0x22E1..0x2328); sea creatures 0x8B,
  30 (0x232D..0x234A); insects 0xA9, 72 (0x228E..0x22D5); paintings 0xF1, 25 (real 0x30D2..0x30EA); statues 0x10A,
  8 (0x30EB..0x30F2). The index inside a group is FUN_002ff76c(&item) (Vapecord calls it so).
- 0x6B414: four special exhibit rooms (ACNL_MuseumExhibit, 0xB98 each).
- The local player's index: FUN_002ff8b0(4) & 3.
- The town block's CRC32C (0x53424 over 0x53428..0x71900) covers these.

Used by the debug menu's Statistics page (native/port_main.cpp stats_*).
