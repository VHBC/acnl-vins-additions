# Flower potting at Leif's (2026-11-01, built, untested in game)

Leif: room 0x44, AcNpcSpShopGardening in ModuleShop, flows NPC_Gardening_*. Option added to ENT_GARDENING_ASK's message 0x2b.

## Assets
- A flower item's model (flw_tulip_rd etc: tulip, pansy, cosmos, rose, carna, yuri = lily, violet) is the flower in that species' own
  stock planter, shown when a flower is placed indoors: meshes m_flower (64x64 ETC1A4 head) and df_m (planter, texture int_stm_flw_*).
- 41 pocket flowers 0x292F..0x2957 (hybrids included). 9 planters: the 7 species' + rmk_oth_kameB / W (brown, white pot).
- tools/cgfx_mesh.py reads stock geometry: mesh +0x18 shape, +0x1c material; shape +0x20 position offset, +0x2c/+0x30 sub meshes, +0x38/+0x3c
  vertex buffers; attribute +4 kind (0 position, 1 normal, 4 uv), +0x24 format, +0x28 count, +0x2c scale, +0x30 offset; material +0x2e0
  mapper reference, reference +0x18 texture name.
- tools/build_potted.py keeps the template's DATA and swaps shapes: 369 models, about 30 KB each, slots 1500.., ids 0x3D06...

## Talk
- Event 0x11 (FUN_005db7f0) item picker: table 0x892760 {menu, filter}; recept +0x68 overrides the filter; FUN_006d1f78 calls filter(item*,
  lock) per pocket, non-zero greys it. After it FUN_0029d960 copies the picked item to recept +0x130. Branch 0xd: case 0 picked, 1 cancelled.
- Event 7 reaches the virtual at 0x29da14; POTCAVE sends parameters 0x70xx to c_pot_event (JT110).
- Branch 0x22 param: enough Bells; event 1 param: take them (as the weeding fee).

## Preview (stage 1 built 2026-11-01, untested)
- Dialogue version confirmed working by the user. Item names cut at 21 characters in windows (longest stock name 20): now <= 21, ids unchanged.
- BsFtrMgr is alive in room 0x44 (*0x94f310), heap 12-15 MB free. Live camera there: fov 16, pitch 6371, distance 330, target (256,48,448).
- Catalog route dropped: 0x691858 is only called from catalog modes (TicketList, OrderList are catalog lists), CameraCatalog is unclear.
- Instead: event 0x7002 (pv_run) spawns the item as a furniture actor, mode 2, and c_cam_view takes the eye from pv_view (fp_proj gives near 4,
  fov fp_fov 30). Tunables over RPC: pv_forward, pv_lift, pv_radius, pv_eye, pv_look, pv_sway, pv_step, pv_mode (blob_symbols.json).
- Open: does mode 2 draw in the room; is actor +0x14 the position; bottom screen is still the plain vui list (stage 2 = real layout).

## Stage (2026-11-01, user's design: built, untested)
- Stage 1 showed the camera override, the vui list and the flow all work, the pot did not show. Bug: a piece's position is the matrix
  translation (+0x554, +0x564, +0x574; blob/outdoor.c), not +0x14 (that is the player's).
- User's design: a small stage out of bounds, the selected pot in the middle of a table, neighbours greyed either side, cycling.
- tools/build_pot_stage.py: Re-Tail's row of tables (idr_recycle.bcres mesh obj, 168 tris, uv mirrored) + floor + wall, one custom piece, slot 1499.
- blob/potting.c: stage at (2000, 0, 2000), 4 mode 2 actors, fixed camera. T[0x1d] = 1 closes Leif's text box (talk_end_quiet.md).
- Next: dim the sides with a top screen layout (cheaper than grey models), slide on change, the real bottom screen.

## Live results with the stage (2026-11-01)
- Corrections: +0x14 IS an actor's position; +0x554.. is the world matrix translation (what layer1 reads for pieces on tables). Scale in mode 2 is
  fine (0.8, ItemIndoor byte 1 x 0.01). Table 0x889308 is u32 per room: room 0x44 holds 3 pieces / banks, not 48.
- Mode 2 (catalog preview) is pinned to (0, -18, 0) and does not draw in the shop, matrix stays zero. Mode 1 draws: seen live, a white pot at (272, 192, 272).
- y 192 is above the room's walls, background black: no need to go far out of bounds. The pot looked dark up there: lighting to check.
- Talk window: script::TalkWin at T+0x340, layout at +0x5c; T[0x1d] = 1 does not close it mid flow. Wallet: g = literal 0x292cc8, g[0xa].

## Real screen (2026-11-01, stage confirmed by the user, screen built, untested)
- Stage above the walls at (256, 400, 256), mode 1 pieces: user confirmed the look. Talk window hidden through each layout's root pane (+0x20).
- Room 0x44 limit now 10: stage + 5 pots (two past the screen's edges, so a pot is loaded before it shows: the pop-in fix).
- tools/build_vpot.py: Layout/Vins/vpot.arc, bottom panel + 9 thumbnails + top spotlight (P_dim, 150 alpha at the sides). blob/vui.c loads it, blob/potting.c runs it.
