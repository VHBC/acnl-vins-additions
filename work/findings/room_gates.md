# room_gates — every "am I indoors?" test that touches furniture

Static only. Addresses are USA Welcome amiibo. Module addresses are for the house-scene dumps
(Ftr @0xb99000, Indoor @0xb08000); module offset = address − base.
Scratch: `work/findings/scratch_room_gates/` (`scan.py` classifies all 1047 callers of
`FUN_002f74e0` by mask into `sites.pkl`; `p174.py` scans reads of player+0x174).

## 1. Summary

- `FUN_002f74e0(mask, room)` returns 1 only if ALL mask bits are set in `0x889074[room]`
  (`bics r0,r0,r1 ; moveq r0,#1`), and always 0 for room 0xa5. Town (room 0) = 0x26 = flags 2|4|0x20.
  1047 call sites in the main exe: 109 test flag 8, 103 flag 4, 90 flag 0x20, 77 flag 0x10000000,
  28 flag 0x20000000. About 95 of those sit in furniture / player-furniture / menu / occupancy code.
- The room flags are also cached per player in `player+0x174` by `FUN_0066b32c` (bit0 = flag 8,
  bit1 = flag 4, bit2 = flag 0x20, bit3 = flag 0x10000000). Every test of those bits is a hidden room
  gate; there are 15 readers of bit0. The mod patched 3 of them (0x67ca78, 0x764524, 0x66a588).
- Most un-widened flag-8 gates concern things the town cannot have anyway (layer-1 items on table tops,
  house ownership, multiplayer packets). The ones a player would notice are few:
  storage furniture (AcFtrChest) ignores the A-tap outdoors, the indoor A-press interaction (player
  state 0x69) is unreachable, chair/bed "reaction" calls are skipped, lamp/TV on-off state is not
  saved, items cannot be dropped onto tables.
- The three module calls in the AcFtr actor (init 0x56ee94, execute 0x575db8, destroy 0x570ff8) are now
  resolved through the CRS import table: all three go to **ModuleFtr**, not ModuleIndoor. Init/destroy
  only register/unregister the actor in the BsObjControl table, so leaving them un-widened is harmless.
- Flag-4 gates in stock furniture code were written for the campground and now also fire in town
  (sit handler variant, NPC seat check skipped, manager init skips map normalisation). They look benign.
- Widened gates use "flag 4", which is every outdoor room (campground, island, other towns, title),
  not just the town. Three side effects are worth a look (section 3b): tool use next to furniture,
  campground furniture becoming movable, and patch K walking the actor slot array in outdoor rooms
  that have no furniture manager.

## 2. How it works indoors

Room tests
- `FUN_002f74c8()` = `*(u8*)(0x957320+2)`. `FUN_002f74e0` at 0x2f74e0, table literal at 0x2f7504.
- Direct readers of table 0x889074 (wrappers, all in 0x5b4018–0x5b6924): `FUN_005b4018` (flag 0x2000 +
  owner), `FUN_005b4678` (0x10000), `FUN_005b4724` ("may rearrange": flag 8, not 0x10, plus own-house
  lists / room 0xa3 / `FUN_004e6e84` / `FUN_005b4954`), `FUN_005b48b4` ("outdoor drop allowed": flag 4
  and one of 0x20/0x40000/0x80000), `FUN_005b4954` (0x100000 + mode 0xb), `FUN_005b4c94` (flag 2).
- Player cache: `FUN_0066b32c` writes bitfield indices 0x18..0x1b at player+0x171
  (`FUN_00813d2c(player+0x171, 0x18, flag8)`; the four flag tests are the `bl 0x2f74e0` at 0x66b3d8
  (8), 0x66b400 (4), 0x66b428 (0x20), 0x66b450 (0x10000000)).

AcFtr actor (static vtables 0x8f7508 AcFtr, 0x8ea888 Chair, 0x8f81f0 Bed, 0x8ea5f4 Audio)
- create `FUN_0056ea04`: flag 8 and mode != 2 -> raw write of the item into the map (0x56eadc);
  on/off state from the per-room bitmap `FUN_00582b1c(x,y,layer,room)` for mode 0, else item default;
  ends with `if (+0x7a5 && flag 8) thunk 0x14fc14(actor)` (0x56ee94).
- post-create `FUN_0056e24c`: flag 8 and mode != 2 -> compare map tile with own item, else state 6 (0x56e488).
- execute `FUN_00575d4c`: `if flag 8: thunk 0x14fc3c(actor)` (0x575db8, patched M).
- destroy `FUN_00570f10`: saves on/off bit with `FUN_00319aa4(x,y,layer,state,room)`, then
  `if flag 8: thunk 0x14fc2c(actor)` (0x570ff8).
- Thunk targets (from `tools/crs_imports.py`, checked against the dump):
  0x14fc14 -> Ftr `FUN_00bb60c4` (claim a free 0x20-byte entry in the 0x70-entry BsObjControl table),
  0x14fc2c -> Ftr `FUN_00bb62cc` (release that entry),
  0x14fc3c -> Ftr `FUN_00bb3fe4` (dispatch `table 0xbbca04[actor+0x7fd].update`),
  0x14fc34 -> Ftr `FUN_00ba98d0` (re-seat a stacked child), 0x14fea4 -> Ftr `FUN_00bb3cdc`.
- On/off bitmap: `FUN_005826e8(room)` returns a 0x40-byte block per room for houses (0x80/0x2000),
  0x40, 0x4000, 0x400000 rooms and a fixed list (0x25, 0x55, 0x46, 0x2b, 0x3e, 0x3f, 0x40, 0x42, 0x67,
  0xa1/0xa2); for every other room it returns 0 and `FUN_00319aa4`/`FUN_00582b1c` do nothing.

Manager (BsFtrMgr 0x8f885c, data at `FUN_004e0cb0()`)
- `FUN_004e74d8` init: `if !flag 4` rebuild every furniture footprint from the map through
  `FUN_004e5924` (0x4e758c). `FUN_0068fbf0` startup: `if flag 8` spawn child profiles 0xEC and 0xED
  (ctors in ModuleIndoor 0xb2c2b4 / 0xb4702c) into mgr+0x8b8/+0x8bc (0x690438).
- Shared "furniture can be handled" test (flags 0x80 / 0x40 / 0x2000 / 0x4000, own house, else
  0x20000000, else `FUN_005b4954`): `FUN_004e0f68`, `FUN_004e1768`, `FUN_006934a0` (patched Q).

Player
- A handler `FUN_0067bec0`: branch on player+0x174 bit1 at 0x67befc..0x67bf0c. Indoor branch:
  `FUN_0066a554` (grab, state 0x62) -> `FUN_0076538c` + `FUN_0067ee90` (state 0x69) -> `FUN_006875a8`
  (room 0x34 only). Outdoor branch starts at 0x67bf10 (patch R hook).
- Sitting is player state 0x7c (update `FUN_0067c9a8`); it already has an outdoor village path
  (`FUN_00764dc8` -> `FUN_004e6200`, flag 0x20, items 0x2070–0x2072 = public benches).

## 3. Differences outdoors

### 3a. Gates NOT widened, ranked by how noticeable the missing behaviour is

| # | what | where (address, condition) | effect outdoors | confidence |
|---|------|----------------------------|-----------------|------------|
| 1 | Storage furniture (AcFtrChest, kinds 0x17–0x1b, profile 0xC7) reacts to event 4 only indoors | Ftr `FUN_00b9adf4` (vtable 0xbbd478 slot +0x50), `bl` at **0xb9ae48** (module +0x1e48): `(code removed)` | Wardrobes/dressers do not open their storage dialog in town. | gate: high. That event 4 is the A-tap: medium (inferred) |
| 2 | Indoor A-press interaction, player state 0x69 | `FUN_0067bec0`: `(code removed)` selects the branch at 0x67bf0c; only the indoor branch runs `FUN_0076538c` -> thunk 0x14fea4 = Ftr `FUN_00bb3cdc` (true for kinds 1,2,3,4,6,7,8,9,10,0x29,0x2a,0x3d,0x3e,0x3f when `FUN_007500b4`) -> `FUN_0067ee90` -> `(code removed)`. Also needs player+0x174 bit0 and `FUN_004e0f68()` | Whatever state 0x69 does for those kinds never starts in town. State 0x69 code is in a module (table 0x843634 entry is the 0x7b1b88 placeholder); not identified. | path: high. Meaning: low |
| 3 | Chair reaction while sitting | `FUN_004e7b24` (actor on the player's tile, kind 0x11/0x12 -> `FUN_0057456c`, `FUN_0018caf0` sets actor+0x308 and calls `FUN_005707f0(..,0x1f)`), called only under `tst r0,#1` of player+0x174 at **0x67cb8c**, **0x667144**, **0x670468** | Seats of kinds 0x11/0x12 do not play their sit reaction. Possible second gate: the neighbouring routine `FUN_0018cb08` calls `FUN_007516a4` (0x18cb30), which returns 0 in rooms with flag 0x20/0x200/0x40000000; its link to this path was not traced. | gates: high. Visible effect: low |
| 4 | Bed reaction | `FUN_004e7398` (actor on player's tile, kind 0x24 -> `FUN_0057456c`, `FUN_006310c0`), called at 0x657a48 under `tst r0,#1` at **0x657a40** in `FUN_00657a28` | Beds of kind 0x24 skip that call. `FUN_007516a4` is also consulted at 0x6310f8. | gate: high. Effect: low |
| 5 | On/off state of lamps, TVs, etc. is not stored | `FUN_005826e8(0)` returns 0 (falls through to `(code removed)`), so `FUN_00319aa4` at 0x570fc0/0x570fe4 and `FUN_00582b1c` are no-ops | Toggle state resets to the item default on every town reload. No stray write (verified: nothing is written for room 0). | high |
| 6 | Dropping / reading items on furniture surfaces (layer 1) | `FUN_004e36c0` 0x4e36d8, `FUN_005985c4` 0x598664 and 0x5987b8, `FUN_004e4870` 0x4e4894, `FUN_0068319c` 0x683268, `FUN_005a180c` 0x5a1aac, `FUN_004e6c70` 0x4e6cb0, `FUN_004e7234` 0x4e7260; e.g. `(code removed)` | Nothing can be put on or taken from table tops in town. Needs layer-1 storage as well, so not a pure gate. | high |
| 7 | Putting an item into furniture (two-item call, packet 0x52) | `FUN_004e8ed4` 0x4e8efc–0x4e8f38: needs flag 0x80, 0x40, 0x2000 or 0x20000000; then `FUN_004e8344` 0x4e8378 needs flag 8. Called from inventory code 0x18a428 / 0x18b7cc | The inventory action that hands an item to a piece of furniture (music into a player, by the item-category 0x2f test) is refused. Also refused in non-house indoor rooms. | gate: high. Exact feature: medium |
| 8 | Toggle-by-tile API with network echo | `FUN_004e7e38` 0x4e7e98, `FUN_004e843c` 0x4e8474, `FUN_004e8d5c` 0x4e8d98, `FUN_004e8c98` 0x4e8cd4 (all `FUN_002f74e0(8, current room)`); callers `FUN_0017d2ac`, `FUN_0017fc48` | Those callers cannot switch outdoor furniture. Callers not identified. | gate: high. Effect: low |
| 9 | Remote on/off packet 0x51 | `FUN_004e6850` 0x4e68d4 / 0x4e69b4: `(code removed)` else `FUN_00319aa4` | Multiplayer only: a visitor's toggle is not applied to the actor. | high |
| 10 | Map consistency check after spawn | `FUN_0056e24c` **0x56e488**: indoors, if the map tile no longer holds the actor's item -> `(code removed)` | A stale outdoor actor never removes itself. Patch K covers the overwrite case. | high |
| 11 | BsObjControl registration | 0x56ee94 (init) and 0x570ff8 (destroy), flag 8 | None in town: BsObjControl itself exits unless flag 0x80/0x8000 or room 0xa3 (Ftr `FUN_00ba1e24`). Init and destroy stay paired. | high |
| 12 | Stacked-child re-seat on state 0 entry / state 8,9 | Ftr `FUN_00bb4a0c` (0xbb4a20) and `FUN_00571c94` 0x571ccc | None while nothing can be stacked (row 6). | high |
| 13 | Manager child processes 0xEC / 0xED | `FUN_0068fbf0` **0x690438** | Two ModuleIndoor helpers are not created. Class unknown. | gate: high. Effect: low |
| 14 | Model matrix scale | `FUN_00751a64` 0x751c24: `(code removed)` with s = actor+0x7b8 | Patch H builds the town matrix itself, so the stock scale at +0x7b8 is never applied to the drawn model. | medium |
| 15 | Tile-to-world Y | `FUN_004dcc80` 0x4dcce4: adds `FUN_006f9de8()` only for flag 8; callers 0x6d01a8, 0x6d0710 | Not furniture-actor code. | low |
| 16 | Lamp light contribution | `FUN_0056eed8`: `FUN_00693410()` (flags 0x80/0x4000/0x2000/0x40) or flag 0x40 before `FUN_001e601c` | Lamps add no room light outdoors. Same in non-house indoor rooms. | medium |
| 17 | Chest dialogue variant | Ftr `FUN_00baeb70` 0xbaeb9c (flag 8) | Only reached after row 1. | high |
| 18 | Remaining `FUN_005b4724` callers | 0x19d374, 0x19a810, 0x26f91c, 0x76a7a8, 0x76a848, 0x76a864, 0x5b43d8, 0x5b4858, 0x677fe8 | Menu and Y handler keep the outdoor behaviour (Drop, patch I/L). Intended. | high |

Sites that test flag 8 but discard the result (no gate): 0x4e9a40, 0x4e7c9c, 0x4e385c, 0x4e3e04, 0x56ea74.

Campground offsets (flag 0x10000000) at 0x56e37c, 0x5711d8, 0x571f6c, 0x573300, 0x573370, 0x573b3c,
0x574424, 0x4e58f8, 0x4e9690 are position tweaks for rooms 0x9f/0xa0 only; nothing is withheld from town.

### 3b. Stock flag-4 gates that now run in town (campground code paths)

| what | where | effect | confidence |
|------|-------|--------|------------|
| Sit handler variant | `FUN_0069125c` 0x69132c, `FUN_006915b0` 0x691680: for the sittable profile and flag 4 -> `(code removed)` on actor+0x300 and return; indoors it falls through to `+0x40` | Sitting on a displayed chair takes the campground path. | medium |
| Seat search skips the NPC check | 0x4e3ff0, 0x4e4474, 0x4e5458, 0x4e552c, 0x4e57c0 pass `iVar == 0` to `FUN_004e21e0` / `FUN_006311a4`; used in `(code removed)` | Seats are not tested against NPC positions outdoors. | high |
| Manager init skips map normalisation | `FUN_004e74d8` 0x4e758c | Footprint fillers are not rebuilt at load; the saved ones are used. | high |
| Drop-spot extra test | `FUN_005985c4` 0x598754: flag 4 -> `FUN_006140b8` | Stock. | high |

### 3c. Widened gates with possible side effects

| patch | concern | confidence |
|-------|---------|------------|
| R (0x67bf10) | The outdoor A branch now tries `FUN_0066a554` first. Outdoors A is also tool use, so with a grab target record present (`FUN_004e1768`) an A-press swings no net/shovel/axe/can. Only when facing and touching furniture. | medium |
| M, Q, O, P, S | All use "flag 4". Flag 4 rooms: 0, 1, 0x5e, 0x5f, 0x65, 0x66, 0x68–0x80, 0x8e–0x91, 0x9f, 0xa0. In the campground (0x9f/0xa0) Nintendo's own furniture actors exist, so they become grabbable and `FUN_004e6f74` (0x4e6f94) will clear their footprint. In other players' towns the own-house restriction of `FUN_005b4724` is bypassed. | medium (not tested) |
| K (0x168868) | Runs in every flag-4 room and walks 0x30 entries of 0x9c7a14, calling `FUN_005204b0` on a match. `FUN_004e74d8` zeroes the array only when a manager starts. Whether slots are cleared when a manager dies was not checked; if not, flag-4 rooms without BsFtrMgr (island, 0x68–0x80, 0x8e–0x91) would read stale pointers. | low (open question) |
| O first site (0x67ca78) | `FUN_0067c9a8` is the update of state 0x7c (sitting), not idle. The NOP lets a seated player start a grab outdoors. Harmless, but it is not the patch it was meant to be. | high |
| T (0x6e4f88), A (0x6a459c) | Indoor anim pack (271 KB) and Indoor+Ftr modules load in every flag-4 room, not just rooms 0/0x5e/0x5f where patch G's heap growth was measured. | medium |
| Q at 0x693504 | `FUN_006934a0` now true in all outdoor rooms; it only enables per-frame target tracking. | high |

## 4. What a fix would take

Cave space: 0x794 of 0x850 used, about 0xbc bytes (47 instructions) left. The existing FLAG8OR4 cave
can be reused by any `bl 0x2f74e0` site, and player-bit tests need no cave.

- Row 1 (chest): the gate is inside ModuleFtr, so `code.ips` cannot reach it directly. Either patch
  ModuleFtr.cro in RomFS (1 instruction at module +0x1e48; CRO hash handling on Azahar untested), or
  hook `FUN_002f74e0` and special-case that return address (module base moves between scenes; about
  10 instructions of cave).
- Row 2 (state 0x69): in the patch-R cave, after the grab attempt fails, replicate the indoor sequence
  (`FUN_0076538c` then `FUN_0067ee90`): about 12 instructions, cave. Identify state 0x69 first.
- Rows 3, 4: change `tst r0,#1` to `tst r0,#3` at 0x67cb8c, 0x667144, 0x670468, 0x657a40
  (1 instruction each, no cave). If `FUN_007516a4` (flag 0x20 test at 0x7516b8) turns out to be on
  this path it needs widening too.
- Row 5: needs storage for a town bitmap; `FUN_005826e8` would have to return a buffer for room 0
  (cave plus 0x40 bytes per 16x16 block; the town is 80x64 tiles, so the 4-bit tile index does not fit).
  Not a one-line patch.
- Rows 7, 8: redirect 0x4e8378, 0x4e7e98, 0x4e8474, 0x4e8d98 to FLAG8OR4 (1 instruction each); row 7
  also needs 0x4e8f38 (mask 0x20000000) redirected the same way as patch Q.
- Row 10: redirect 0x56e488 to FLAG8OR4 (1 instruction). Check first that the marked item ID compares
  equal (`FUN_002fe574`), otherwise every outdoor actor would delete itself.
- Row 13: redirect 0x690438 to FLAG8OR4 (1 instruction), only after identifying profiles 0xEC/0xED.
- Row 6: not a gate fix; see the item-layer topic.
- 3c: to confine the widening to the town, change `mov r0,#4` to `mov r0,#0x20` in the GATE, FLAG8OR4
  and TOUCH caves (flag 0x20 = rooms 0, 0x5e, 0x5f, 0x65, 0x66 and the 0x6a.. set). For R, skip the grab
  when a tool is in hand (cave, about 4 instructions). For K, add a `*(0x690568)+4 != 0` test.

## 5. Open questions

- Is event 4 of the AcFtr slot +0x50 the A-tap? Test: tap A on a wardrobe in town and in a house.
- What is player state 0x69? Test indoors with `tools/pstate.py` while pressing A at kinds 1–10.
- Do lamps/TVs toggle outdoors at all, and does sitting/lying work? One user test each.
- Are entries of 0x9c7a14 nulled when an actor or the manager is destroyed? Read the array live on the
  island after leaving a house.
- Can campground furniture now be pushed, and does A with a net/shovel still work beside furniture?
- Which classes are profiles 0xEC / 0xED (ModuleIndoor ctors 0xb2c2b4, 0xb4702c)?
- Not audited: scene/camera setup (`0x6113f4`, `0x6118bc`), shop and museum code, and the 0x1a–0x2c menu
  range, which have flag 8/4 tests but no furniture actor involvement that I could see.
