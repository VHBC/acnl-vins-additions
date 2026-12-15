# Campground (room flag 0x10000000) — how Nintendo's own outdoor furniture works

Static research only. Addresses are USA Welcome amiibo. "Verified" = I read the decompiled code path;
"inferred" = deduced from data or naming. Scratch material: `work/findings/scratch_campground/`
(`emu_lists.py` = unicorn run of static-init `FUN_0078ae84` to recover the per-room manager lists,
`emu_fn.py` = same for the light-profile lists, `lists.txt` = output).

## 1. Summary

- The campground is rooms **0x9f and 0xa0** (flags `0x10001006`: outdoor 4, drum world 2, 0x1000,
  0x10000000). RV interiors are 0xa1/0xa2 (`0x20000008`).
- Nintendo's campground furniture is **not player furniture**. It is 4 fixed scenery pieces
  (items 0x2069, 0x206A, 2 x 0x2066 — Item.bin category 1) that `FUN_004e74d8` writes into the
  room's item map (layer 0) at fixed tiles on every scene load; the ordinary BsFtrMgr map scan
  `FUN_0068fbf0` then turns them into actors. Budget: 10 banks (`0x889308[0x9f]` = 0xA).
- The campground gets BsFtrMgr from its own per-room manager list (same position as our patch B
  puts it) and loads module **"Ftr" but NOT "Indoor"** through a per-room extra-module list. So
  Nintendo never runs the push/pull/rotate state machine outdoors; our mod goes further than stock.
- Rendering: same drum matrix builder `FUN_0052e294`, but the campground uses the *plain* drum
  (`FUN_0075d2f8`), the town the *camera-dependent* drum (`FUN_0075d178`). `FUN_0052e1ec` picks by
  room, so patch H already gets the correct town variant.
- Lighting: there is **no** light/shadow/material branch in the furniture draw path for either
  flag. Lights are global (BsLightMgr). The campground (light type 0x16) spawns exactly the same
  four light processes as the town (type 1): profiles 0xF6, 0xFB, 0xFC, 0x103; houses and RV
  interiors use 0xF6, 0xF9, 0xFA, 0x102. So town furniture in the mod is lit the campground way
  (outdoor time-of-day rig), not the indoor way. Only extra in the campground: one point light
  from `Light/AutoCampL|R.bltpp`.
- Things the campground does that our town furniture does not get: fgobj never builds a leaf for
  furniture items (one branch, would replace our frame-hook sweep); furniture counts as a
  32-unit-high obstacle for the player's "something in front of me" test; +16 (half tile) X offset.
- Things our town allows that the campground does not: sitting/lying on ordinary furniture
  (campground only allows category-1 scenery seats), move/rotate, pickup.
- NPC pathfinding: villagers use the same collision resolver as the player (`FUN_00614a64`), so
  they should be blocked like the player is; route planning is unknown. No campground-only code
  exists for it (see Open questions).

## 2. How it works in the campground

### 2.1 Manager list, modules, budget
- Per-room record pointer table `0x957344[room]` -> 0x14-byte record {count, p1, p2, p3, p4}.
  Room 0 -> `0x88a674`, 0x5e -> `0x88a624` (matches patch B/D), 0x9f -> `0x88a728`, 0xa0 -> `0x88a73c`.
- Manager lists live in BSS, built by `FUN_0078ae84`. Emulated result (profile ids):
  - 0x9f: desc `0x88b690` -> `0xac2ac0` = `186 57 EE 6C 112 11B 11C 26F 200`
  - 0xa0: desc `0x88b6b0` -> `0xac2b08` = same list
  - town 0: `0x88b564` -> `57 6C 186 112 11B 11C 11E 11D 26F 11F 121 68 F0 203 58` (no EE)
  These two are the only outdoor-style lists in the game that contain 0xEE (BsFtrMgr). EE sits
  right after 0x57 and before StrcMgr 0x6C — the same place patch B inserts it. (The earlier memory
  note calling `0xac2b08` "the indoor list" is wrong: it is the campground list. Indoor rooms use
  `[186 59]`; 0x59 brings up the indoor set.)
- Modules, `FUN_006a4530`: flag 8 -> "Indoor"+"Ftr"; flag 4 -> "Outdoor"; then in the flag-0x1000
  switch `(code removed)`; then a generic loop over the
  room record's 5th word (`*(FUN_005b4cc0(room) + 0x10)` -> {char** names, u16 count}).
  Extracted lists: `0x9f: ['Ftr']`, `0xa0: ['Ftr']`, `0xa4: ['Indoor','AmiiboCamera']`, town: none.
  So the campground loads Outdoor + AutoCamp + Ftr, no Indoor.
- Animation packs, `FUN_006e4e80`: `(code removed)`
  -> packs 8 (AutoCamp) and 0xd; pack 1 (Indoor) only for flag 8.
- Banks: `0x889308[0x9f] = 0x889308[0xa0] = 0xA`; RV interiors 0x24; town stock 0x26.
- Scene heap, `FUN_006118bc` (vtable 0x8f8138): outdoor non-village rooms get `FUN_0010c33c(heap,0x400000)`,
  campground `0x200000`, village `0x500000`. Same function allocates one 0x400 "FtrSoundObject" heap
  per bank (`FUN_005b69f8(room)`), and for flag 4 calls `FUN_004e95f0()` which zeroes bytes +1..+3
  of the furniture static block `0x9529d4`.

### 2.2 Where the furniture comes from
`FUN_004e74d8` (called from scene setup `FUN_006a6024` only when room has flag 8 or 0x10000000:
`(code removed)`
— note the label still calls `FUN_004e74d8`, the skipped part is `FUN_00562154`).
Inside, after clearing the occupancy grid, the flag-4 branch is campground-only data:
(decompiled excerpt removed)
(`DAT_004e7b14` = 0x2069, +1, -3; rotation via `FUN_003055b4`.) Layer argument is 0. For other
flag-4 rooms (the town) this branch does nothing. Then BsFtrMgr vt18 `FUN_0068fbf0` scans the map
exactly as it does for us. Item 0x2069 is additionally pinned to exact world coordinates in
`FUN_005741e0`: room 0x9f -> x=200, z=170; room 0xa0 -> x=232, z=170.
Item.bin (index = (id & 0x7fff) - 0x2000, 0x1E-byte records): 0x2061..0x2074 are all category
(+0xA) = 1, kinds 0x0d/0x0e/0x10/0x13/0x14/0x23...; real furniture 0x29DF..0x30CB is category 5;
0x2065 (the stock town bench our notes saw) is category 1 kind 0x13.

### 2.3 Matrix / curved world
- `FUN_00750a48`: `(code removed)`.
- `FUN_0052e294` -> `FUN_0052e1ec`: `(code removed)`
  (`FUN_005b4c94` = room flag bit 2). `FUN_0052ddf8` -> `FUN_0075d2f8` = pure cylinder
  (angle = z * k, radius = y + R). `FUN_0075d178` adds the camera-relative horizon term
  (`(code removed)`).
- In the campground branch the builder also adds a +X translation of `*DAT_00750d2c` for
  single-tile pieces (`(code removed)`), i.e. the half-tile shift below.

### 2.4 Half-tile shift (campground and Re-Tail-like room 0x2b)
Constant 16.0 added to X in: actor position `FUN_00573aec` (`(code removed)`),
`FUN_00571ee8`, `FUN_0057322c` (two sites), fgobj `FUN_0058faa0`, `FUN_0059a9ac`, `FUN_0059c090`,
and item-position helper `FUN_00535ab0`. Scenery sits on tile edges there. Town: no shift.

### 2.5 Leaf handling (fgobj)
`FUN_0059dab8` (per-tile ground-object builder):
(decompiled excerpt removed)
(`(code removed)` = `0x94ee4c`, the fg static block; +2 looks like the "indoor" byte, +3 the "outdoor"
byte.) So for a tile holding a furniture item the builder removes/does not create the ground
object in indoor rooms and in the campground. The town falls through and builds the leaf, which
is what our frame-hook sweep then hides. Also campground-only: `FUN_0059a644` loads
`Fg/Bcres/FgItemAutoCamp.bcres` and registers `fg_soldout`; `FUN_0059c1a4` uses different pool sizes.

### 2.6 Lighting, fog, shadow
- BsLightMgr (profile 0xF5, vtable 0x8ead4c) create `FUN_00190800` makes 4 light sets (global
  array `0x98b29c`) and calls `FUN_00190050`, which picks a child-light profile list by the room's
  light type `FUN_005b3f88(room)` (byte table `0x889641`): town 0/0x5e/0x5f/islands = 1,
  house rooms 2/3/4/0x15, campground **0x16**, RV interior 0x17.
(decompiled excerpt removed)
  Lists (filled by static init `0x790a58`, emulated): `0x94f5b8` (types 1 and 0x16) =
  **0xF6, 0xFB, 0xFC, 0x103**; `0x94f5c0` (houses, 0xf, 0x10, 0x14, 0x17) = 0xF6, 0xF9, 0xFA, 0x102.
- `FUN_0018fda8` distributes lights into the 4 light sets by each light's mask (`*(light+8) & 1<<n`)
  and hands the sets to the scene environment. Which set a furniture material uses is baked in
  its bcres; no code in the AcFtr draw path (`FUN_005755cc`, `FUN_0056f1b8`, `FUN_005737fc`,
  `FUN_00750a48`) touches lights, and none of it tests flag 0x10000000 or 8 for shading.
- Time-of-day colour: `FUN_001e84f0` -> `FUN_001e63b4`; its light-type tests are only for 3, 0x18,
  0xb (fixed index 0x16) and 2, 4, 0x17, 0x18 — types 1 and 0x16 take identical branches.
- Campground extra: `FUN_00190050` formats `"Light/%s.bltpp"` with the room name and, if the file
  exists, spawns point-light profile 0x104. RomFS has `Light/AutoCampL.bltpp` and `AutoCampR.bltpp`
  (plus Fortune, FortuneTent, Igloo). The town has no .bltpp. Point lights `FUN_002ad9b8` use the
  campground drum variant.
- Fog: BsFogMgr (vtable 0x8f8814, profile 0xF3, in the global list) creates an nw::gfx fog for any
  flag-4 room (`FUN_0068fa84`) and updates colour/range each frame (`FUN_0068f8d4`). Flag 4, not
  0x10000000, so the town has it.
- Lamp furniture: `FUN_001e601c` (room-light switch, called from AcFtr `FUN_0056eed8`/`0x570690`)
  returns early unless `FUN_002f74e0(0x40,room)` or `FUN_002f74e0(0x20000000,room)`. Lamps cannot
  change scene lighting in the campground or the town.
- Shadows: BsShadowMapMgr `FUN_00264730` and BsShadowViewMgr `FUN_0028f96c` branch on flag 8 / 4 /
  room ids 0x9d, 0x9e only; nothing for 0x10000000. No furniture code references either manager
  (`0x95043c`, `0x9505a8`). I did not find how (or whether) furniture casts a shadow.

### 2.7 Interactions
- Sit / lie: AcFtrChair execute `FUN_0018c9bc` -> `FUN_0018c434`, bed `FUN_00630b90`:
(decompiled excerpt removed)
  `FUN_004e0e90` = `*(0x9529d4+3) == 0 && !flag 0x1000 && !(*(u8*)0xaadad4 & 0x20)`. The campground
  has flag 0x1000, so only category-1 scenery (the 0x2066 log seats) can be used. The town has no
  0x1000 and `FUN_004e95f0` clears `0x9529d4+3` on outdoor scene setup, so in the town ordinary
  chairs/beds should be usable exactly like indoors, unless one of those two bytes is set later.
- A button: the campground takes the outdoor branch of `FUN_0067bec0` (player+0x174 bit1) and never
  reaches `FUN_0066a554` (grab). `FUN_00689d7c` there handles *structures* (`FUN_006dabd8`), with a
  campground-only case for structure type 0xc9. No grab, no pickup (the items are never in a
  pocketable state), no menu Place.
- Move/rotate gates: `FUN_004e0f68`/`FUN_004e1768`/`FUN_006934a0` accept 0x20000000 (RV interior),
  not 0x10000000 — patch Q's sites. Map commit `FUN_004e5924` accepts 8 or 0x10000000
  (`(code removed)`),
  clear `FUN_004e6f74` only 8 — patch S.
- Tool hit on furniture: `FUN_0069125c` / `FUN_006915b0` have a flag-4 branch (reaction via
  `FUN_0057456c`, item 0x206C excluded). Flag 4, so the town gets it.
- On/off state: `FUN_005826e8(room)` (state bitmap) returns a buffer only for house/shop rooms and
  0xa1/0xa2; campground and town get 0, so lamp/TV state is not remembered in either.
- Input: `FUN_007626c0`, `FUN_0076239c`, `FUN_00762d38`, `FUN_006833c4` read the A-button bits from
  player+0x906/0x907/0x8f3 in the campground instead of +0x91a/0x91b/0x907 (one input record
  earlier). Player flag bit index 0x1b (= +0x174 bit 3) mirrors flag 0x10000000 (`FUN_0066b32c`).

### 2.8 Collision / occupancy
- Occupancy grid mapping `FUN_004e960c`: campground (and flag 0x200) uses identity
  (`(code removed)`), village uses `-0x10` on both axes. Same grid, same
  registration (`FUN_00575824` -> `FUN_004e9738`).
- `FUN_0056f34c` (actor id word): village, 0x200, 0x40000000, 0x800000 and campground all take the
  `FUN_007455cc` branch, so town == campground there.
- Campground-only obstacle height, `FUN_006c1168`:
(decompiled excerpt removed)
  Used by `FUN_0076419c` ("is there a step/obstacle in front of the player"), called from
  `FUN_006896ac` <- `FUN_0066a6c8` (outdoor A-with-tool path; chooses state 0x9a vs a blocked
  variant). In the town furniture does not count there.
- Terrain attribute for the campground is table index 0xd (`FUN_0023fc84`, `FUN_00242d90`);
  `FUN_006c588c` returns attribute 0x14 for off-map points in the campground. Not furniture-related.
- Floor material under an actor (`FUN_006c6fe8` -> `FUN_004e3a1c`) asks the occupancy grid in every
  room, so walking on a rug-type piece gives its footstep sound in town as well.

## 3. Table: campground behaviour vs our town furniture

| Campground behaviour | Mechanism (address, condition) | Town furniture in the mod gets it? | Confidence | What it would take |
|---|---|---|---|---|
| BsFtrMgr in room list | list `0xac2ac0`/`0xac2b08` via desc `0x88b690`/`0x88b6b0` | Yes (patch B, same slot) | high | — |
| "Ftr" module without "Indoor" | room record +0x10 name list, loop at end of `FUN_006a4530` | Yes, by code patch A (and Indoor too) | high | Optional: replace patch A by data — point `0x88a674+0x10` and `0x88a624+0x10` at a {names*, count} pair in rodata padding (about 0x20 bytes, no cave) |
| 10 banks | `0x889308[0x9f]` | Yes, 38 (patch D/G) | high | — |
| Furniture list = map scan of seeded fixed items, layer 0 | `FUN_004e74d8` flag-4 branch + `FUN_0068fbf0` | Same scan; our items are player-placed and marked | high | — |
| Drum matrix | `FUN_00750a48` -> `FUN_0052e294` | Yes (patch H); correct town drum chosen inside `FUN_0052e1ec` | high | — |
| +16 X half-tile shift | `FUN_00573aec`, `FUN_00571ee8`, `FUN_0057322c`, `FUN_00750a48`, fgobj `0x58fb54`/`0x59aa00`/`0x59c0e4` | No — and should not (town items are tile-centred) | high | none |
| Outdoor light rig (0xF6,0xFB,0xFC,0x103), time-of-day colour | `FUN_00190050` type 0x16 == type 1 list; `FUN_001e63b4` | Yes, automatically (town is type 1) | medium-high (rig identical by code; per-material light-set index not inspected) | — |
| Extra point light | `Light/AutoCampL|R.bltpp`, profile 0x104 | No (no file for the town) | high | not needed |
| Fog | BsFogMgr `FUN_0068fa84`/`FUN_0068f8d4`, flag 4 | Yes | high | — |
| No leaf for furniture tiles | `FUN_0059dab8`, `bl FUN_002f74e0` at `0x59dbe4` | No — leaf is built, frame hook hides it | high | Redirect the `bl` at `0x59dbe4` to a cave returning "campground OR (outdoor AND item has PLACED_MARK)" (item pointer is `(code removed)`; about 8-10 instructions, needs a cave). Would make the per-frame sweep and the Display-time `FUN_0059e65c` unnecessary |
| Furniture is a 32-high obstacle for the player's front test | `FUN_006c1168`, `bl` at `0x6c1184` | No | high (code), low (what the player sees) | Redirect `0x6c1184` to the existing flag-or-outdoor cave (1 instruction). Check first that off-map handling in the same branch (`(code removed)`, `FUN_00307374`) is harmless in town — it returns 140.0 outside the acre grid |
| Sit/lie only on category-1 scenery | `FUN_0018c434`, `FUN_00630b90` via `FUN_004e0e90` (flag 0x1000) | Town is more permissive: `FUN_004e0e90` should return 1, all chairs/beds usable | medium (depends on `0x9529d7` and `0xaadad4` bit 5 at run time) | none if it works |
| No grab/move/rotate/pickup | outdoor branch of `FUN_0067bec0`; gates accept only 0x20000000 | Mod adds all of these (patches L–S) | high | — |
| Map commit allowed | `FUN_004e5924` accepts 0x10000000 | Yes (patch S) | high | — |
| Tool-hit reaction | `FUN_0069125c`/`FUN_006915b0`, flag 4 | Yes | high | — |
| Lamp cannot switch scene light; on/off not remembered | `FUN_001e601c` (0x40/0x20000000 only); `FUN_005826e8` returns 0 | Same as campground | high | none (a town state bitmap would need new storage) |
| Occupancy grid | `FUN_004e960c` identity vs village -16 | Yes | high | — |
| Rain/snow parameters differ | `FUN_00228fac` (`+0x48a4`), `FUN_0022a288` (`+0x40fc`) | n/a — weather tuning, not furniture | medium | none |

## 4. What a fix would take (only the real differences)

1. **Leaf suppression the Nintendo way** — `0x59dbe4` (`bl FUN_002f74e0` with r0 = 0x10000000).
   One redirected call plus a small cave (the item pointer is in r5 there: `0x59dbf4 mov r0, r5; bl 0x30b654` follows). Frees the frame-hook sweep code,
   which is larger than the new cave, so net cave use goes down.
2. **Obstacle height** — `0x6c1184`, 1 instruction to the existing cave. Only worth doing if a
   live test shows a tool/action passing through furniture.
3. **Modules as data** (optional tidy-up) — two 4-byte pointer writes plus ~0x20 bytes of rodata;
   lets patch A be dropped. No behaviour change.
4. Nothing to do for lighting, fog, matrix, occupancy, tool hits.

## 5. Open questions (need a live look, read-only is enough)

- **Villager pathfinding / walking through furniture: partly answered.** Villagers and the player
  share one movement-collision resolver, `FUN_00614a64` (callers: NPC update `FUN_0057a474` at
  `0x57a720`, player `FUN_0064f610` at `0x64f9f8`/`0x64fa64`, BsFtrMgr `FUN_00691b7c`). It tests the
  same four collider sets for both (`0x986be0`, `0x9870a8`, `0x986f10`, `0x986d78`). The player is
  confirmed (by the user) to be blocked by town furniture, so a villager that moves through this
  resolver should be blocked the same way (inferred, medium). Two things remain unknown: which of
  the four sets furniture colliders are in (I did not find the registration), and whether villager
  *route planning* knows about furniture — if not, a villager may walk into a piece and keep
  pushing. I found no campground-specific code for either, so the town is not missing a Nintendo
  mechanism here. One room difference inside the resolver, for slow moves with `(code removed)`:
  `(code removed)`
  — outside flag-8 rooms the mover is simply put back, the type-8 collider callback pass
  (`(code removed)`) only runs indoors. Test: watch a villager whose path crosses a
  displayed piece.
- Terrain wall builder `FUN_00708000` treats the campground like an indoor room for corner
  handling (`bl` at `0x7087a8`: flag 8 without 0x800000, or 0x10000000 -> `(code removed)`).
  Terrain only, not furniture; listed for completeness.
- Do furniture materials use a light set the outdoor rig actually fills? Code says the rig is the
  same as the campground's, so it should look like Nintendo's scenery there. Test: compare a
  displayed piece at noon and at night, and next to campground scenery.
- Shadows: no furniture-specific shadow code found. Test: look for a ground shadow under a town
  piece versus indoors.
- Sitting in town: read `*(u8*)0x9529d7` and `*(u8*)0xaadad4 & 0x20` in town; if both 0, chairs and
  beds are usable by walking into them.
- What player state 0x9a (via `FUN_006896ac`) is, to know what the 32-unit obstacle prevents.
- `FUN_004e74d8` runs in the town too (flag 0x10000 clear) and rebuilds the occupancy grid; its
  flag-4 branch is campground data only, so no town side effect — verified by reading, not live.

## Crash leaving the campground (fixed 2026-10-28)
- Patch A makes outdoor rooms request Indoor + Ftr; the campground rooms 0x9f / 0xa0 also list "Ftr" in their room
  record (+0x10) and RequestModule FUN_006a42e4 keeps duplicates: log showed Outdoor, Indoor, Ftr, AutoCamp, Ftr.
  Leaving, the second ModuleFtr was unloaded -> ldr:ro reset all static imports ModuleFtr resolves to the unresolved
  stub + addend (e.g. 0x7f25a8: 0x7b1b88 -> 0x7b1b90), while the first copy stayed loaded for the town (no relink).
  The next furniture actor of profile 0xbc (classes 1, 2, 0x34, 0x4e; table 0x7485a0) got vptr 0x7b1b90 and crashed:
  NoExecuteFault pc 0xE1A04000, lr 0x520fb0 (BsFtrMgr FUN_0068fbf0 -> 0x57b9dc -> actor create 0x51ff28).
- Fix: room records 0x88a728 / 0x88a73c +0x10 = 0 (build_mod.py after patch A). Present since patch A (v1.0).
- Diagnosis tools: Azahar log "LoadCRO/UnloadCRO" lines; tools/crs_imports.py <addr> names the module resolving a
  static import slot.
