# Head wear: hats, helmets, wigs, accessories (read 2026-11-18, for custom head wear in the clothes add-on)

Asked by the user 2026-11-18: custom head wear and accessories made in Blender on a mannequin head, plus wigs that take
the player's hair colour. Read from the ROM's files (scratch scripts headwear_survey.py, hat_records.py,
hat_correlate.py) and the cached decompiles f_0027190c.c, Ftr/f_00baae7c.c. Status: read, not yet seen in game.

## Items (Item.bin, 30-byte records, index id - 0x2000)

- Kinds (table 0x877770): 12 "Cap" 0x280b-0x28f4 (+0x0a = 0x0c), 13 "Acce" 0x28f5-0x292e (+0x0a = 0x0d). Eight more
  caps at 0x22d7.. have +0x0a = 0x25 (event pieces).
- Models: Item/Model/<name>.bcres from the model-name table 0x871ac4 (same as clothing): `cap_*` (133), `hlmt_*`
  (109), `acc_*` (58). (`mjk_*` are K.K. records, not clothing.)
- **+0x0f = category** (read by FUN_003117bc, the item's shape getter, shared with tools and clothing):

| +0x0f | stock pieces | player's head under it (FUN_0027190c) | head stand / mannequin head (FUN_00baae7c) |
|---|---|---|---|
| 0x29 | caps, knit hats, berets, top hats, helmets that sit on hair (102) | `%s%02db` hair cut flat on top (`_msd_b` for style 16) | mnqn `bald_ear_b` |
| 0x2a | feathers, ribbons, hairpins, halos, crowns, hair flowers (31) | `%s%02da` full hair | mnqn `bald_ear` |
| 0x2b | diving mask, Samus mask, jack-o'-lanterns, King Tut (10) | **no head at all** (returns 0) | no head |
| 0x2c | wigs, kaffiyeh, warbonnet, cow bone (25) | `bald_ear` | mnqn `bald_ear` |
| 0x2d | tall helmets: Roman, Toad hat, Midna, veil, headkerchief (7) | `bald_ear` | mnqn `bald_ear` |
| 0x2e | hoods, knit caps over hidden hair, turbans, wigs (39) | `bald` | mnqn `bald` |
| 0x2f | full helmets: racing, football, space, ski / wrestling mask (21) | `bald` | mnqn `bald` |
| 0x30 | face masks: ogre, Majora, birthday glasses, dharma (7) | `%s%02da` full hair | mnqn `bald_ear` |
| 0x01 | every accessory (glasses, beards, mustaches, masks): own slot (58) | (no effect on the head) | |

  `%s` = "boy" / "girl" (style index < 17 -> first table entry), `%02d` = style % 17; style 16 = the `_msd_` files.
- Other fields: +0x00 icon group (0x31 caps, 0x32 helmets, 0x33 accessories; the pocket icon table 0x878990),
  +0x0d source group (0x2d on most: everyday stock), +0x16 a flag byte (wigs 0x00, soft caps 0x6x, full helmets
  0xbx, accessories 0x00/0x30/0x40) whose meaning is not read; a custom piece copies a stock template's record,
  so it comes along.

## Models

- Player/head_mdl: the player's head + hair, one file per style: boy00a..boy15a (full hair) and boy00b..boy15b (hair cut
  flat for a cap), girl.., `*_msd_a/b`, `bald`, `bald_ear` (wider at the sides, one bone `bald_ear_mdl`). Materials
  `h` (head and hair), `e` (eyes), `m` (mouth); textures `h` 64x64 and `hC` 64x64. No skeleton: vertices are in the
  **head bone's space: x = up (1.2 .. ~21.5), y = side (-13.4 .. 13.4), z = forward (glasses sit at z 6..12)**.
- Hats, helmets, wigs, accessories: the same space, one model, no skeleton, unskinned shapes with no bone palette
  (skin 0, pal 0), vertex stride 24 = position 3 floats, UV 2 floats, normal 3 signed bytes + pad (the same layout as
  the custom furniture writer's template). Textures ETC1A4 (fmt 13), materials `<name>_N` with textures `<name>_N`;
  shiny parts add an environment texture `acc_envN`. A cap reaches about x 23, tall hats up to 30-33.
- **Hair colour: a material named `h`** (as on the player's own head) takes the player's hair colour. 50 helmets
  (+0x0f 0x2c-0x2f) have one: every real wig (afro, mohawk, regent, pigtail, bun, braid ...), and hats that show hair
  under them (afro cap, fencing / catcher's masks, veils, Link hat). Caps (0x29 / 0x2a) never do: they show the
  player's own hair. The `h` texture is near-white grey with faint strands (afro: 16x16 L8; mohawk 32x32 + an `hC`);
  its alpha is not a keep-colour mask (the braid's red tie is a separate normal material). A piece may mix both:
  hlmt_afro_cap = an `h` afro + a normal cap material.
- Player/mnqn_head_mdl: the clothes mannequin's heads (`bald`, `bald_ear`, `bald_ear_b`, one hair), material
  `mnqn_head` with a 16x16 texture, in the mannequin body's space (y up, 27..48).
- Ftr/Mannequin/mq_stndA / B / C: the hat stands; the hat goes on the stand's joint `set` (outdoor_hats_gyroids.md).

## For custom pieces

- The custom item system (port_items.cpp) already gives a piece its model name (`Custom/<folder>/model`) and copies a
  stock template record (clothing: kind + shape). Head wear fits the same way: kind 0x0c (hats) / 0x0d (accessories),
  template = a stock piece with the wanted +0x0f.
- A model = the stock layout: unskinned shapes in head space, ETC1A4 textures, a material named `h` for hair-coloured
  parts.
- Materials of the stock pieces (MTOB compared word by word with cap_cap_red_0): the ordinary one is the same on caps,
  ribbons and the afro cap's cap part; `h` is its own (the same on every wig / veil); see-through ones (sunglasses,
  3D glasses, the veil's cloth) differ in the blending words (+0x80, +0xe8, +0x1c8..); the hairpin's has an environment
  map. Stock texture alpha on the ordinary material is mid values everywhere (cap: 32-192): a shine mask, not holes.
- Sizes of the 300 stock pieces: at most 600 vertices / 447 triangles (Midna's Mask), files up to 28 KB, textures up
  to 128x128. Not known: how much more the game loads (test piece "test big hat": 1104 vertices, 40 KB).
- **Writer (2026-11-18): tools/hat_writer.py** on the afro cap (hlmt_afro_cap.bcres: two meshes / shapes / materials
  / textures, `h` + `hlmt_afro_cap_0`, both ETC1A4, no skeleton; shape offsets 0, position / UV scale 1, normals bytes
  at 1/127). The art is behind exactly six pointers into IMAG (per shape fdesc +0xc and vb +0x18, per texture img
  +0xc); IMAG is rebuilt. An unused part gets one zero-size triangle and an 8x8 texture. Round trip of the afro cap
  itself: positions exact, textures within 1 (ETC1). The clothes add-on ships the template stripped (hat_template.bin).
- **Size (2026-11-18, the user's first own piece):** an accessory of 15,488 bytes (the afro cap template, 156 vertices,
  64x64 picture) showed on the catalog's mannequin head but NOT on the player. The largest stock accessory file is
  10,880 bytes (acc_mask_snorkel; caps up to 23,296, helmets 28,416). The player's accessory loader is FUN_00270774
  (vtable 0x8ef5bc, category == 1): FUN_00537058(part + slot * 0x114 + 0x38, item, heap at part + slot * 8 + 8, ...)
  -> FUN_004ee55c loads the file into that heap and the part stays empty when it fails; where the heaps are made (and
  their size) was not found (the class constructor FUN_00270a98 makes none). Working assumption: the heap holds the
  stock pieces only. So the writer now uses the smallest template (single-material stock files: 3,832 bytes of
  overhead against the afro cap's 6,520) and the add-on keeps files within the largest stock file of their kind
  (hat_writer.BUDGET), halving pictures to fit. The same snout re-exported: 9,344 bytes (picture 32x32). To be
  confirmed in game.
- **Alpha test (2026-11-18, the second snout, 9,344 bytes on the glasses' structure, still invisible on the player):
  every stock accessory material has the alpha test ON, GREATER 128 (PICA 0x104 in its fragment shader: acc_glass_blu,
  acc_mask_hockey, acc_shade_huge ...); caps, helmets and the hair "h" have it OFF.** On an accessory the texture alpha
  is a cut-out (glasses frames: alpha 0 around them), on a hat the shine mask. The export had filled every alpha with
  the Shine setting (102): every pixel failed the test. The catalog's mannequin draws without it (the piece showed
  there). Now: accessories get the picture's own alpha (opaque unless painted see-through), hats the shine.

- **In game (2026-11-18, user screenshots):** each test piece got the right head model under it (cap -> "b" hair,
  accessory -> full hair). test big hat (a cap, 40 KB, 1104 vertices) is not drawn at all: hats are limited to about
  the largest stock file (28 KB), as accessories are (10.9 KB). A hat's material has no alpha test, so a piece written
  on it draws its alpha-0 areas solid (the writer glasses on the afro-cap template showed solid lenses).

## Hiding the player's nose (2026-11-18, for snouts: json "hide_nose")

- No stock piece hides it (accessory +0x16 is a type: 0x30 glasses, 0x40 sunglasses, 0x02 the kappa beak, 0x00 the
  rest; the red nose, beak and mustaches just sit on top).
- **The nose is geometry:** a small pyramid of 5 triangles in the head model's eye mesh (material `e`), every vertex
  with the same UV (0.5, 0.125), so it takes the colour of one texel of the eye picture (the red triangle drawn at the
  bottom middle of e.0-e.7, about x 27-36, y 21-29 of 64x32). The rest of that red triangle is not on any face-plate
  triangle (the plate's bottom-middle vertex sits at UV (0.5, 0.314), and below it a filler patch takes one skin texel
  at (0.958, 0.938)), except its very tip at that vertex: a speck can show when the pyramid is hidden. On all 70 head
  models (Player/head_mdl: boy/girl 00-15 a/b, *_msd_a/b, bald, bald_ear) the nose is exactly the 5 triangles whose
  three UVs are within 0.06 of (0.5, 0.125): triangles 0-4 of the eye mesh's single index stream (u8 indices, 45 or 39
  of them), 10-14 on bald, bald_ear and boy_msd_a; girl12's UVs are slightly off (0.503 / 0.4953, 0.125 / 0.1327).
- Painting the nose out of the eye textures (the first version) only turned the pyramid skin-coloured: a bump.
- **The player's head files:** player model +0x15c / +0x160 = the BankTable at FUN_001c4384() + 0x1034 (count at +4)
  and the slot (set in FUN_001cef5c, called from the model setup FUN_001cebc0; the faces are +0x14c..+0x158). A bank
  is table + 0xc + slot * 0x518: a class with vtable 0x8ef608 (slot 4 = FUN_0027133c loads a head file, slot 5 =
  FUN_002717c8) whose primary part is 0x27c bytes (a second base at +0x27c: offset-to-top -0x27c), with two file
  holders at +0x6c + k * 0x108 (heaps at +8 + k * 8), the file at holder + 8 (FUN_004ee55c), the current one by the
  byte at +0x24 bit 0 and the two model instances at +0x3e0 + k * 0x94 (FUN_00271d60). (The accessory part class next
  to it, vtable 0x8ef5bc, is laid out the same with 0x114-byte holders at +0x38: offset-to-top -0x260.)
- **Geometry is drawn from VRAM:** when a model is set up its index and vertex buffers are copied into VRAM; the
  index stream (the face's primitive, "fd") gets +0x10 buffer object, +0x14 location flag (0x2030000), +0x18 / +0x1c
  a command cache and its size, +0x20 the VRAM address, +0x24 the memory area (0x30000); a vertex stream gets its
  VRAM address at +0x1c (area 0x20000). Seen at the title: 131 set-up index streams, every VRAM copy byte-identical to
  the file's indices. So the native code (port_items.cpp nose_*) makes the 5 nose triangles degenerate in the VRAM
  copy while such a piece is worn (all three indices = the triangle's first) and writes the file's bytes back after,
  checking every frame (it writes only when the copy is exactly as stored or as hidden, so a model set up again is
  redone). The head bank is shared by the players that use it, so another player with the same head file would lose
  the nose too.
- A loaded face file (girl05a, read from the running game) differs from the ROM's only in one word per texture
  object, TXOB + 0x2c, which the game sets to the object's own address; the texture data is untouched.
