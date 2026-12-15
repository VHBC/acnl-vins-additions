# Custom clothing (2026-10-26, game side tested in game: a top and a skirt worn)

- Kinds (table 0x877770): Tops 0x2495-0x2681 (kind 6), OnePiece 0x2682-0x26ec (7), Bottoms 0x26f8-0x2776 (9); also
  TopsWall / OnePieceWall copies (0x34ce.., 0x36bb..) for hanging on walls (custom tops have none: untested).
- Item.bin: +0x0a kind, +0x0f shape = 0x18 + mesh index in Item/Param/Outfit.bin's name list (onpL onpH onpN shtL shtH
  shtN onpW shtH_nml pntL pntH skt nml botL botH Common...): used 0x18-0x1d and 0x20-0x22; +0x15 low nibble style
  (furniture's list), +0x18 two colours (nibbles = index + 1), +0x1a gender (0 girls, 1 boys, 2 both), +0x0d source
  group (10 = everyday shop stock on 401/493 tops; others event sets). No HHA field found for clothing.
- Meshes Player/tops_mdl/<shape>.bcres (material "cloth"; tops also have a "mask" texture), Player/btms_mdl; textures
  Item/Model/<name>.bcres (name: per-item table 0x871ac4): "cloth" 32x128 RGBA4 (tops, dresses), "btms" 32x64 ETC1A4.
- Few ID-range checks (around 0x2776: socks); the game goes by Item.bin kind, so a custom ID with a copied record works.
- blob/items.c: json "type" top/dress/bottoms + "shape" (short/long/sleeveless; pants/shorts/skirt) + "gender";
  template = first stock piece of that kind/shape with +0x0d 10, found lazily (Item.bin isn't loaded at boot);
  .dat reg pad = shape so a removed clothing folder's saved items become a stock piece of that shape; the shops'
  multipick hook swaps clothing slots for custom clothing of the same kind; catalog kinds 6/7/9 list them.
- tools/cloth_tex.py (get/put textures), tools/build_cloth_index.py (blender/vins_cloth/cloth_index.json: 727
  pieces), Blender add-on blender/vins_cloth (Load mesh + start design at 1-8x, Texture Paint, Save/Load PNG,
  Export model.bcres + item.json). etc1.encode(quality=2): grey-axis base search + refinement (clothing only).
- Custom villagers can wear custom clothing (2026-10-26): villager.json kit "clothes": "custom:<folder>" (any kit
  field takes it); villagers.c resolves it with custom_item_of() when it patches the Package record (save load).
  Stock villagers only ever wear tops (Item.bin kind 6, shapes shtH 281 / shtL 97 / shtN 21), so the villager
  add-on (0.8.1) lists custom tops in its Clothes search; its furniture lists now skip custom clothing.

## Hanging on walls (2026-10-26)
- Hanging: 0x19fb24 (menu +0x1e9c == 1, wall mode) -> `bl 0x6ba4c8` (to-wall: 6 -> 0x93, 7 -> 0x94, 0x2f -> 0x31,
  0x54 -> 0x56, 0x55 -> 0x57) -> `FUN_006b9858(item, from, to)` = start(to) + (id - start(from)) from the kind table
  0x877770 (12-byte entries {u16 first, last; u32 count; name}). Past the end -> DAT_006b9900 (an empty item), so a
  custom top became nothing and FUN_00691754 refused the spot ("no space"). Ghidra lists no callers of 0x6ba4c8;
  tools/xr.py callers finds 0x19fb5c.
- Taking down: FUN_006ba614 (BsFtrMgr 0x692068 / 0x692398: actor +0x5e4 item) falls into FUN_006ba62c (0x93 -> 6,
  0x94 -> 7). FUN_006b9798 (0x1afc9c catalog, 0x6901bc BsFtrMgr) does 0x94 -> 7 inline.
- Stock twins: same model name and shape as the top, +0x02 price 0, +0x0d 0, +0x15 0x40, +0x16 0, +0x19 0x5d (wall
  category 5), +0x1b 02, +0x1c 08; ItemIndoor byte 4 = 04.
- Mod: JT76 c_kind_conv (entry 0x6b9858), JT77 c_wall_back (entry 0x6b9798). Each custom top / dress gets a twin
  slot (assign() step 4, .dat reg pad bit 15); c_item_rec gives it the template's stock twin record with the piece's
  colours; c_indoor_rec the stock twin's; model and name are the piece's. partner(s) maps both ways (missing pieces
  via the .dat folder). Bottoms have no twins in the stock game either.
