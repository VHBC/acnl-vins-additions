# pattern_roller — the mod's pattern roller tool: what the game does underneath, and the hooks it uses

All addresses USA Welcome amiibo. "Read" = I read the decompile/disassembly. "Seen" = confirmed at run time (log or
the user's eyes). "Inferred" is marked. Work of 2026-11-16/17, every step user-confirmed on PC.
Code: D:/acnl-recomp/ACNLRecomp/src/core/arm/recomp/native/port_dpages.cpp (placement, walk and roll, water, letter,
Mabel, ground toolbox), port_design.cpp (tool mode UI), port_items.cpp (the tool item, icon, save), port_fpcam.cpp
(stick), port_main.cpp (debug page). Hooks: D:/acnl-recomp/recomp/hooks.txt (search "roller", "c_pour", "c_fg").
Ground toolbox (its own model file): work/findings/ground_items_fg.md. Dropped indoors (the roller itself on the
floor, Fg/Bcres/Vins/vins_fg_in.bcres, tools/build_vins_fg_in.py): the same file, §8.

## 1. Held tools and their items (read; seen)

- Held tools are ordinary item models in `Item/Model` (jyoro = watering can, scoop, net, pole, axe, sling; `g_*` golden),
  named through the item model-name table 0x871ac4 (index = id - 0x2000), which the mod's custom item system redirects.
- Tool IDs: axe 0x334C, net 0x3350, pole 0x3354, scoop 0x3358, watering can 0x335C / 0x335D (0x335F golden).
  Item.bin: +0x0a kind (0x13 can), +0x0b ground model index (0x1f = toolbox), +0x0f tool type (6 can, 5 shovel, 4 net),
  +0x11 0 for tools. The roller is a custom piece (`"type": "tool"`, `"roller": true` in its item.json) that copies the
  silver can's (0x335D) record except the price.
- jyoro.bcres: bones jyoro_mdl + eff (spout at (3.6, 0, 12.7)), one part m_jyoro0, 104 vertices, texture jyoro0 16x64
  ETC1A4. In ETC1A4 16-byte blocks the colour bytes R/G/B are block+15/+14/+13 (both ETC1 modes): a quick recolour.
- Hand frame (seen by rendering jyoro on Rhand with no offset under jyoro_wait1 / jyoro_raise1): item +Z = the fist's
  grip axis / forward while carried, +X = down, Y sideways; the grip at the origin.
- **Held models have a size limit** (seen): a 26.7 KB model was invisible in the hand; every stock hand item is
  <= 14 KB, tools <= 11.6 KB. The roller's is 11264 bytes (205 vertices, 32x32 texture); the builder asserts
  <= 11648 bytes and <= 256 vertices. The limit itself was not found (inferred: a fixed-size slot).
- Held item while carried: `FUN_006ab5dc` binds the carry pose via `FUN_006e5500(item)` when the arm slot id
  (model+0x74) or the parts mask (+0x4c8) changed; setting model+0x74 = 0xffff forces a rebind.

## 2. Animations (read; seen)

- Name table 0x865d00, 16-byte entries by ID = body / `_e1` eyes / `_m1` mouth names: 0x5 jyoro_wait1 (carry),
  0xc nml_wait1, 0xd nml_walk1, 0x47..0x50 scoop_*, **0x64 jyoro_raise1 (the pour)**, 0x65 jyoro_raise_sp1.
- The animation used for an ID is the table entry's resource word: the mod swaps entry 0x64 word 0
  (0xa14b5c + 0xe80 + 0x64*16) for its vins_roll while the roller is held, and the carry entry (ID 5) for
  vins_roll_walk while walking and rolling; both restored afterwards. Never overwrites stock animation data.
- HumanAnim/AnimParam.bin (0x12-byte entries): +0xe / +0xf part masks (carry animations +0xf 2/3), +0x10 bit 0
  upper-body capable; `FUN_001cf6d4` binds to slot 1 from "chest" when the new +0x10 bit 0 and the current +0x11 bit 7.

## 3. Putting a design on the ground (read; seen)

- `FUN_005982d8(slot, owner; 4 = local player)` = the pocket design screen's "Place" (only caller 0x258c0c).
  `FUN_005985c4` finds the tile: it tries **9 tiles per facing**, candidate 0 = the player's own tile, 1 = the front
  tile, then diagonals and sides (facings table 0x5988ac, 8 x 0x2000, margin 0x105b; candidates 0x5988b4,
  dx/dy 0x5988b8 / +9). That is why stock placement can land beside you.
- Per tile: `FUN_00164ea8(x, y, 0xa5, 2, 1)`, mode 4 `FUN_006140b8(x, y, actor+0x14)`, mode 8 `FUN_004e36c0`;
  then `FUN_002fcbb0(item, 0x9d)`, the design item (`FUN_00304f30`, hooked by the mod as c_place_design for its
  pages), `FUN_0059f194(0xd, 0x95bfdc, item, 0x95bfdc, x, y, 0...)` queues the ground change.
- Player tile `FUN_005c08dc(&x, &y, 4, 1)`; facing actor+0x2e (0..7). The roller uses only the front tile.
- **Ground change queue**: 4 slots at 0x9b417c (0x12 bytes: +0xe kind, +0xf busy, +0x10 index). The pocket screen
  keeps the returned index (screen+0x22ac) and the player's put-down action ends the request later
  (`FUN_00596a60` from 0x2ae84c: `FUN_0059ec48` finds the slot, `FUN_0059ecbc`, then +0x10 = idx, +0xe = 0,
  +0xf = 0). Seen: requests never ended fill the queue after 4 and block ALL design placing until a restart. The
  roller ends its own right away (the change is applied locally at once) and refuses while other players are in
  the session (`FUN_002fc900() && !FUN_0030b6c4()`: there the request waits for the network).

## 4. The watering can's pour (read; seen)

- Pour = player state start `FUN_00669e74` / per frame `FUN_0065ce58` (state table 0x844204 / 0x84420c).
- Sound: 0x669f50 `FUN_0068dc14(SE 0x10005d4 SE_ACT_WATER_POT_POUR)`. Spray: 0x65d13c `FUN_00207740(effect 0xfc
  cg_joro_water)`. Ground: 0x65d300 `FUN_00670060` (0xfb cg_joro_hamon, 0xf7 cg_joro_ato via `FUN_002073dc`).
  Effect IDs = emitter set index in Particle/seadPtcl.ptcl (SPBD v11, entries at 0x24 stride 28, +0 name offset into
  the string table at header+0x10). The mod skips all three while the roller is held (bl hooks c_pour_se /
  c_pour_fx / c_pour_ground).
- The can's A press: `FUN_0066a6c8` case 6 -> `FUN_0064d0b8(pl, 0x6c, 0)` at 0x66a7dc (hooked c_can_a: held back while
  the roller is held, for tap vs. hold).
- Player input block: pl+0x91a pressed, +0x91b held (A = 0x40).

## 5. The pattern screen in tool mode (read; seen)

- Design records: player block +0x2c, 10 x 0x870; title u16[20] at the record start. Grid index -> record slot:
  `FUN_00712850(pl + 0x2c, index)` (as the screen's Place does at 0x258c28..34). A design item's flags: slot in bits
  0-3, owner in 4-7, type in 8-11.
- **Runtime pane translate: x at pane+0x28, y at +0x2c** (not +0x24/+0x28). Panes are laid out at run time (the
  file has y 0 for the design rows): P_dsgn_00..04 are in N_P_T (+32), 05..09 in N_P_B; a box made a child of
  N_B_B (y -32) needs the row offset added.
- Picture vertex colours: pane+0x140 (4 RGBA: TL, TR, BL, BR); Picture constructor `FUN_004bb700` copies pic1 +0x4c;
  Picture vtable 0x901c70; TexCoordAry +0x150. Material white colour: picture+0x13c material, +0x14. P_slct_crsl's
  layout alpha is 0 (the stock animation fades it in): byte 0xA = 255 in the file + runtime pane +0xb4 = 255.
- **After a decide the grid controller stays locked** (screen+0x464: +0xd4 bit 0 busy, bit 1 decided, +0xb4 cursor
  control, +0xb8 state) until the browse state is ENTERED again: `FUN_008177a0(screen+0xa4, 0x257864, 0)` changes
  state and calls the new state's enter function at once (state entries 20 bytes: +4 enter, +0xc update; browse's
  enter `FUN_00257c58` re-arms the grid via `FUN_0029b5fc` / `FUN_0029aeac`, +0x406d = 0, +0x22a8 = -1). Stock does it
  when the option list closes (cancel 0x257644 -> state 0x258e98 -> browse). The mod re-enters browse 10 frames
  after a pick so the next pick works.

## 6. Pocket icons (read; seen)

- Name from `FUN_00536130(item ptr)` via table 0x878990 (507 entries) indexed by Item.bin +0x00 u16 (axe 0x136 ->
  icn_319, can 0x335C 0x13e -> icn_327, 0x335D 0x157 -> icn_354). The mod replaces it (`at 0x536130 b:c_item_icon`,
  piece json "icon").
- **The pockets read Layout/ItemWin/item_icon.arc** (its own layout + 408 icn_* textures); other screens read
  item_icon_tex.arc. A texture ADDED to an archive was not found; replacing one in place works. icn_350 is named by
  no table entry or code: the roller's picture replaces it in both archives (same size archives; or re-laid with
  darc.pack for an RGBA8 picture). RGBA8 (uncompressed) icons work and look better than ETC1A4 for fine outlines.
- Stock icons have soft (in-between alpha) edges; render big, shrink premultiplied, and bleed colour under clear
  pixels before compressing.

## 7. Getting the roller: Sable's letter and Mabel (read; seen)

- Letters like the Nintendo letter `FUN_005c0e0c`: `FUN_002ff368(mail, 0x2a0 buffer)`; `FUN_005cc160(mail, file, to 1,
  msg 1, from 1, receiver = block+0x55A6, paper item*, kind, 0)` (kind -> mail+0x271; Gulliver 0xe, Nintendo 0x1e);
  `FUN_00768138(mail, item*, 0)` attaches a present (mail+0x274); `FUN_002ff4d4(mail, 3, 2, 0)` into the mailbox;
  `FUN_002f77e8` frees. Text files Script/MailN/{To,Msg,From}/<name>.umsbt (To: greeting, Msg: body, From:
  signature).
- **Mail kind (mail+0x271) >= 0x23 is read as a person's letter** (the reader near 0x758bbc compares with 0x23 and
  uses a sender struct): never give a letter such a kind.
- The mailbox's sender line: `FUN_00758204` takes message table[kind] (0x88e7f8, kinds 1..0x22) from Script/Str
  SYS_2D_Mail (no labels; 0x0e Gulliver, 0x1e Nintendo, 0x1b "From <villager>" needs mail+0x64 == 7; none for the
  Able Sisters). The mod's glue MailKind (0x758254) marks kind 0x1e letters on lacy paper (stationery index +0x26f
  == 3) and c_mail_sender (bl `FUN_005ea964` at 0x758668) writes "From the Able Sisters" into the line (line+0x28
  string, vt+0x14 with a WordRes {0x90a570, UTF-16 text, 0x3fffffff}, then `FUN_005ec73c(*(line+0x18), a1,
  line+0x28, a4)`).
- Stationery index `FUN_002ffad8` = item id - the first id of its kind (table 0x877770, 12-byte entries by Item.bin
  +0x0a): kind 0x29 = 0x223f..0x2281 (lacy 0x2242 = index 3; Nintendo paper 0x2281 = index 0x42); +0x270 bit 0x20 =
  special paper.
- **Script/Str files cannot take appended messages** (their message-count check `FUN_00312a4c` fails -> fatal spin);
  Talk files can.
- Mabel = NPC_Kinuyo (Sable = NPC_Asami). Script/Flow/NPC_Kinuyo_Talk.msbf + Talk/NPC_Kinuyo.umsbt edited by
  tools/build_mabel.py: a branch 0xF9 (had the letter) leads to a 4-option menu with "A pattern roller?", then the
  stock money branch 0x22 (param 620) and pay event 1 (param 620), the mod's free-pocket branch 0xF8 and give event
  0xF4.
- Flow hooks: every NPC recept's branch handler calls the shared `FUN_005d97a8` first (signature (recept+0x7c, int*
  result, node), id = node data +0xa) -> glue FlowBranch -> c_flow_branch for ids 0xF8..0xFF. Base branch table
  0x8922c8 (12-byte entries id / ptmf), base event table 0x892664 (event 1 = pay param). The mod's events 0xF0..0xF7.
- Pockets: block+0x6BD0, 16 slots (`FUN_00724424`, empty = 0x7ffe). Pocket letters block+0x7008 (10 x 0x280). Own
  mailbox: town `FUN_002fb918()` + 0x2058 + idx*0x1b88 (idx = (block - (`FUN_002fb328()` + 0xa0)) / 0xa480). Post
  office: town save +0xa4f8 (80 x 0x280, `FUN_001baf6c`). Player id block+0x55A6.

## 8. The roller on the ground (see ground_items_fg.md)

Its dropped toolbox is the game's toolbox model on the mod's own texture sheet, in the mod's own file
Fg/Bcres/Vins/vins_fg.bcres (Fable painted the sheet). The hard part was the game's ground-item renderer, which draws
items of its shared sheets with a template material and reuses the previous item's state when the model index
repeats; the roller now counts as "no shared sheet".

## 9. Rules learned (also in NATIVE_MODS.md)

- A glue line that sets pc elsewhere must list every target (`at X name T1 T2 ...`); an unlisted target spins the
  game (music on, emulated time stops).
- Never CallOriginal for a game function replaced by `at X b:name`: it reaches the mod's own stub. Reimplement it.
- `U32(p)` reads `*p`; a pointer's address is `p.a`.
