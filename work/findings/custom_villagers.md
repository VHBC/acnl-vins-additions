# Custom villagers (research)

User's spec (2026-10-24): folder per villager with json (species base, name, catchphrase, personality, ...) + model;
same species meshes, own textures; normal move-in pool AND debug move-in; missing folder -> move them out;
fully custom house with a layout editor in Blender (furniture by ID, custom furniture allowed, no meshes).

## Data
- Npc/Normal/ConstPack.bin: 399 records x 0x22 (+2 bytes). Holder 0xa83aec (+4 = data). Count 0x18f appears
  as a literal in 79 loads / ~72 functions (list: see session; e.g. 0x56d874 name, 0x238eac, 0x30bb4c).
  +0 u16 ID, +2 species, +3 birthday day, +10 model code "ant00" (Npc/Normal/Model/%s.bcres,
  also the label in STR_NNpc_name / STR_NNpc_habit?), +16/+20/+24 three 4-byte codes ("m05" / "f08": unknown),
  +0x1c high nibble = personality (0 lazy 1 jock 2 cranky 3 smug 4 normal 5 peppy 6 snooty 7 sisterly; 0-3 male),
  low nibble a flag (non-zero: never a random pick). +0x1d high nibble = BIRTHDAY MONTH (not +4: checked Bob 1/1,
  Chelsea 1/18, Holden 6/11, Curly 7/26), low nibble house style 0-5; +0x1e wall colour << 4 | roof colour;
  +8, +9, +0x1f >> 4 other house parts (read by the ModuleOutdoor house ctor 0x535140).
- Npc/Normal/Package.bin: 399 x 88 bytes, holder 0xa8349c. u32 items: clothes, song, wallpaper, carpet, umbrella,
  16 furniture (0x7ffe empty), then u16 ID, u16 room template index (0..79).
- FgData/npc_room/npc_room.bin: u16 80, 80 x u8 count (12), then 80 x 12 x 6 bytes: (dir 0-3, 0x60, 0, 0, x, y).
  Loaded through a data-side file table (0x952674 / 0x952688).
- Npc/Special/ConstPack.bin: holder 0xa8413c (special NPCs).
- Resident loads: Thumb table at 0x109b40 (path, holder) pairs.
- Exterior: Strc/hobj/npc_house/hobj_npchouse_%02d (6 styles), roof_%d_%02d / wall_%d_%02d textures.

## Save (garden_plus.dat = the memory save buffer, *0x95bf74)
- Villagers at +0x292A4, 10 x 0x2518. Slot: +0x2c u16 ID (0xffff empty), +0x2e personality?, +0x2498 u32 x 21:
  clothes, song, wallpaper, carpet, umbrella (the Package order), 16 furniture (live: gifts replace them), +0x24f2 catchphrase UTF-16.

## Built (2026-10-24), confirmed in game: debug replace, name, catchphrase, model, kit, house layout
- Alias design (blob/villagers.c): a custom villager borrows a stock ID of its species not in town; ConstPack /
  Package records patched in place (kept copies restore them); vins_villagers.dat = {stock ID, items sum, folder}.
- Hooks: 0x56d8c0 bl / 0x3122ec Thumb blx (msg by label) -> c_npc_text; 0x69662c bl / 0x2041fc b (model path
  format) -> c_npc_model; 0x318fbc entry (npc_room template) -> c_room_template. Template numbers: 0x50 + slot for a villager in town (stable when the
  alias list shifts), 0x5a + alias index before moving in; anything else falls back to a stock template (< 80).
- Move-ins: random (Thumb bl 0x10fe78 -> FUN_003089d4) -> c_movein; planned (Thumb bl 0x10cb2a) ->
  c_movein_planned. Aliases are resolved at save load: unpatch first, then read vins_villagers.dat; a dead
  folder's slot gets the stock record back (+ CRC); a house added/removed resyncs the slot record + template.
- Slot setup for the debug replace: FUN_0030bd9c(slot, id, 0, save_root + 0x62138) (Thumb; town creation's).
- Room: 16x16 grid, villager floor x 5..10 (left->right), y 8..13 (back->front); rot codes 2/0/3/1 = facing
  front/right/back/left. The builder places the villager's SAVED furniture (slot +0x24ae, 16 x u32) i at template
  entry i (only 0..9). Anchor: 2x1 extends to its own right (+x, -y, -x, +y for rot 0..3); every other size +x +y
  (verified on all 3693 stock house pieces: none outside, none overlapping).
- Villager colour is all in the textures (b0 body; e.N eyes incl. the face skin; m.N mouths), ETC1A4.
- Since built (2026-10-25): normal move-ins, empty-plot plan, wall / table items, exterior. Not yet: campsite.

## "The save data is corrupted" (2026-10-24, fixed)
- The save's parts carry CRC-32C (reflected 0x82F63B78, init/xor ~0) stored in front: 0x80 (+0x1C), players
  0xA0 + i*0xA480 (+0x6B84) and +0x6B88 (+0x38F4), villagers 0x292A0 (+0x22BC8), 0x53424 (+0x1E4D8), 0x71900 (+0x20),
  0x71924 (+0xBE4), 0x73954 (+0x16188) (0x4BE88 +0x44B8: length unverified). The game also checks them in memory, so
  any write into the save buffer outside the game's own save path (sync_items at load) must recompute the part's
  CRC (villagers.c fix_crc). Symptom: in town, "The save data is corrupted. Delete corrupted data now?".

## Wall / table items, exterior (2026-10-25)
- Furniture 10-13: small items the game sets on its tables itself (FUN_0011ac4c, from the floor pieces with a
  surface); 14-15: wall items, placed by template entries 10-11 on a wall line: x 4 left / 11 right (y 8..13),
  y 7 back / 14 front (x 5..10); codes 0/1/2/3 by side, facing in. FUN_0063ca1c: furniture i's spot (<12 template,
  12-15 table-tops), reads the template byte from the slot (+0x24f0).
- Exterior (ModuleOutdoor 0x34c54 / 0x29f0c -> hobj::NpcHouse ctor 0x535140): ConstPack +0x1d low nibble = style
  (hobj_npchouse_00..05), +0x1e high nibble = wall colour (wall_%d_%02d), low nibble = roof colour (roof_%d_%02d),
  +8 / +9 / +0x1f >> 4 = other house parts (not mapped).

## Campsite (2026-10-27)
- The camper: a full villager record at save SLOTS + 0x17676 (= save 0x4091A; ID at +0x2c, 0xffff none), flags
  word at SLOTS + 0x172f0 (bit 4: agreed to move in; bits 2-3 set to 2 when a camper leaves), days counter
  SLOTS + 0x19766. Inside the villagers CRC part.
- Day update FUN_005b71bc(SLOTS, days) (from 0x307fd0; only with public works 0xc6 or 0x5f = the campsite): a
  camper present and not agreed leaves after its day (FUN_00308354 clears the record); with none, a chance growing
  with the days since the last one, then a uniform pick over Package records (holder 0xa8349c, +0x54 ID): not in
  town (FUN_001121f0), not recent (FUN_00111f4c(id, SLOTS+0x196fc)), ConstPack +0x1c low nibble 0; then
  `b FUN_0010c884(camper, id)` at 0x5b73ec (clear + FUN_00308380 setup from ConstPack/Package + catchphrase via
  Thumb blx 0x3083e4 at 0x10c8da).
- Camper NPC: AcNpcCamp profile 0x1fd (ModuleIndoor ctor +0x58c98), spawned by Indoor FUN_00b5cf10 from the
  record. Checks: FUN_00119254 (camper + agreed), FUN_00112030 (hours), FUN_00118bc4 / FUN_00119044 (town full).
- Moving in: FUN_0010cb10 (day's move-ins) -> PLANNED via FUN_003089d4 (0x10cb2a), or FUN_0010ef44 (0x10cb60):
  an agreed camper's record copied into a free slot (FUN_0030dbe8).
- Mod: JT79 c_camper (0x5b73ec), JT59 also at 0x10c8da, JT80 c_camper_movein (0x10cb60); aliases are kept while
  camper / planned / resident; debug "The campsite (today)" = cvil_camp.
- Ghidra: Decomp.java "t<addr>" re-decodes a Thumb function (tools/dc.sh t0x...).
- The tent is built at town load only: a debug camper shows after save + reload (not a building trip).
