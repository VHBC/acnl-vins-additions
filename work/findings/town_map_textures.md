# Town map textures (read 2026-11-17, for the HD Textures mod)

Asked by the user 2026-11-17: the town map's pictures re-drawn "using math" instead of an upscaler. Project:
C:/Projects/acnl-hd-textures (tools/map_icons.py, vecdraw.py).

## Where they are

- `Layout/Menu/map_village.arc` (town), `map_island.arc`, `map_downtown.arc` (Main Street), `map_exb.arc`,
  `map_lobby.arc`, `Friend/map_bestFrnd.arc`.
- The map itself is built from 64x64 ETC1 acre tiles `grd_*.bclim` (map_village: 253 uses, 217 different): names by
  kind (E edge with the train line `En_*`, F fields with ponds `F_O/F_R`, plaza `F_H`, dirt squares `F_F`, I/M/O coast
  and ocean, R river pieces, `_P` pond pieces, `_S`/`_R` cliff and river mouths), some 64x16/64x40 strips (`_s`).
  Grass has faint lighter chevrons, water faint lighter dots, cliffs and banks 1-pixel brown lines.
- The symbols are sheets of 16x16 pictures (RGBA4 unless noted):
  - `tc_mpi_A_00`: player houses (yellow = you, blue = others), villager house, Re-Tail (two arrows in a ring), town
    hall (purple), dome hut, pot, pink shop, station (grey), player pin (red ball on orange stand), tree, tent, two
    signs, and a 5-pixel grass strip at x16-20 y48-63 under the first sign;
  - `tc_mpi_B_00`: railway piece, the dock (pier with a 45-degree arm), a red/white pole with a white panel,
    round balloons and bunny balloons (red, blue, yellow, purple, with strings), Lloid, the star;
  - `tc_mpi_dt_00`: Main Street shops (camera, shirt, flower, scissors, notes, yarn, UFO, house, leaf, boot, owl at
    38,38, letter at 8,49), all with a white rim;
  - `tc_mpi_exb_00/01` (ETC1A4, 104x52 in 128x64): Happy Home Showcase houses, some with a padlock, plain and with a
    glow (yellow in _00, magenta + white outline in _01);
  - the `_01` sheets are the "selected" copies the map blinks to: the SAME geometry at the same place, recoloured
    magenta, with a 1-pixel white rim (A_01 also holds an X with a drop shadow in the pin's empty cell; B_01 changes
    only the pole (one flat silhouette) and the star (white rim)).

## Alpha-only textures (A4 / A8) in replacement packs

137 UI textures are A4 (PICA 11) or A8 (PICA 8). The GPU reads them as rgb 0 + alpha (azaharplus
video_core/rasterizer_cache/texture_codec.h: "A8 [a] -> [0,0,0,a]", A4 expands to A8). Layout materials then turn
black into their own colour (colour = black + (white - black) x texture): e.g. the chat button icon
(Menu/menu_tab.arc P_pct_chat, my_pct_chat.bclim) has black (10,140,70) = green, white = white. A replacement PNG
is drawn as it is, so it must keep rgb 0 for these formats; white rgb drew the chat / reactions icons white (fixed
2026-11-17). Likewise formats without alpha (RGB8, RGB565, L8, L4, ETC1) need alpha 255.
