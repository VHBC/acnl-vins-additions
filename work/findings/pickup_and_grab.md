# pickup_and_grab — indoor pickup and grab/push/pull/rotate versus the outdoor mod

Static read only (work/dc, work/dc/Indoor, work/dc/Ftr, code.bin tables). Nothing was run against the emulator.

## 1. Summary

- Indoor furniture pickup is **not state 0x29**. The Y handler `FUN_00677fd8` sends real pickups to
  **state 0x43** (ModuleIndoor: enter 0xb5af08, update 0xb59a0c). State 0x29 (static: enter 0x6869d4,
  update 0x67fdf0) is only a "show a system message" state used for the refusals
  (pockets full = `SYS_Player` msg 0x18; `SYS_Error` msg 1 / 0xd).
- Indoors the pockets-full test happens **before anything is touched**. Our hook L clears the footprint
  and rewrites the tile as a plain item first, then lets the outdoor pickup discover the pockets are full.
  Result: the piece silently stops being displayed furniture (no item is lost).
- Indoors the actor removes itself (state 6: sound 0x1000951, effect 0xd4, shrink, self-delete, footprint
  cleared in its destructor). Outdoors the actor is popped by hook K when the tile is overwritten, with
  the generic leaf pickup animation and none of those effects.
- Push/pull/rotate validity is one static function, `FUN_00576280` (rotate enters through `FUN_0056fa68`).
  It **does** read the current map's item grid and the terrain attribute grid, so outdoors a piece cannot
  be pushed onto a flower/tree/dropped item/buried item (any non-0x7FFE tile blocks) and nothing on the
  destination is destroyed. Hook K is not involved in moves (moves use the raw setter `FUN_002fc994`).
- There is **no NPC/other-player check** in the move test. Indoors that is covered by a whole-room gate
  (`FUN_005b43d4`) which always reports "normal" outdoors.
- The "blocked" bump sound (0x1000396) is gated by `FUN_005b4724()` in three ModuleIndoor state updates
  and is therefore silent outdoors.
- Terrain: the destination needs attribute-table bit 2 (`0x95dd1a[attr] & 2`). Two attributes that the
  outdoor *drop* table accepts (0xa0, 0xa1) lack that bit, so there may be ground where Display works
  but push/rotate is always refused. Which terrain those are could not be settled statically.

## 2. How it works indoors

### 2.1 Y button: `FUN_00677fd8(player, queryOnly)`

(decompiled excerpt removed)
Indoor branch, in order:

1. Pockets full flag: `inv = FUN_002fe8a8(player[0x1ac]) + 0x6bd0`; `(code removed)`
   (`FUN_007241b0` = first free pocket slot of 16, else -1).
2. Target: `player+0xba0 = FUN_00691210(player+0xba4, 0)` -> `FUN_00690fb8`. The 0x1c-byte record at
   player+0xba4 is {vec3 pos; +0xc (0xbb0) display item; +0x10 (0xbb4) pocket item; +0x14 float;
   +0x18 (0xbbc) layer; +0x19 (0xbbd) kind 0 floor / 1 on top / 2 wall}.
3. `FUN_005b43d4()` room mode: 3 -> `FUN_0067f0c8(player,1,1,&pos)` (state 0x29, `SYS_Error` 1);
   2 (`FUN_006dfe10(0)==0`: other players / visitors present) -> `FUN_0067f0c8(player,0xd,1,&pos)`.
4. Result >= 0 (a furniture actor index):
(decompiled excerpt removed)
   `FUN_00769840` = item belongs in pockets ((id&0x6000)==0x4000 or category flag byte1 bit4).
5. Result -2 / -3 (a plain item lying on furniture / on the floor): if not full,
   `FUN_00660a4c(player, tileX, tileY, layer = (res != -3), kind==2, 0)` — the same routine as outdoors
   (second call site 0x67820c); if full -> the 0x18 message.

### 2.2 Target selection `FUN_00690fb8` / `FUN_00692160`

- Gate: `FUN_004e24e4() == 0` (byte at mgr+1).
- 5 candidate offsets (index 0..4; 1 = own tile, others from yaw>>12 tables; 4 = wall items using
  table DAT_006911e0 and `FUN_0017c008`), each tried on **layer 1 first, then layer 0**
  (`(code removed)`), so something standing on a table is taken before the table.
- Per candidate (`FUN_00692160`): distance limit by layer; actor = `FUN_004e9a28(grid,x,y,layer)`;
  layer 0 needs line of sight `FUN_00691b7c`; rug-type pieces need the player on the correct side;
  the actor must satisfy vtable+0x90 = `FUN_007513fc`: `(code removed)`
  (idle). With the Y handler's `(code removed)` the "items on top" test `FUN_00750ed0` is **not** applied.
- Record: +0xc = `FUN_00751058(actor)` (= actor+0x5e4), +0x10 = `FUN_006ba614(buf, actor)` = the item
  that goes to the pocket: actor item, normalised for categories 0x31/0x56/0x57/0x93/0x94
  (`FUN_006b9858`) and IDs 0x3058->0x3057, 0x305b->0x305a, 0x3065->0x3064, 0x3068->0x3067.
  Return value = actor index `FUN_007455cc(FUN_004ea048(), actor)`.

### 2.3 State 0x43 (ModuleIndoor; table entry resolved from static.crs imports: seg0+0x52d88 / +0x5188c)

Enter `0xb5af08`: animation from table 0xb69ee6 `[FUN_00303acc(item)*6 + kind*2]` via `FUN_0068db1c`;
target pos -> player+0x99c; facing -> +0x9a8.

Update `0xb59a0c`:
(decompiled excerpt removed)
- `FUN_004e19d4(idx,0)`: stops the actor's sounds, runs actor state-6 enter `FUN_0057278c`
  (plays 0x1000951, or 0x1000953 for rug-type, on the actor sound handle +0x300) and sets +0x5f8 = 6.
- Actor state 6 (`FUN_00571ee8`): scale +0x2ec lerps to 0, effect `FUN_002075d4(0xd4, pos, rot, ..)`
  once, then `FUN_005204b0(self)`.
- Actor destructor `FUN_00570f10`: for state 6/7 and mode != 2 -> `(code removed)`
  (rooms without flag 0x1000; town flags are 0x26) = clear item + fillers + occupancy.
- `FUN_006ba118(item)`: `(code removed)` (rotation bits dropped, the 14 customisation
  bits kept); it does **not** clear item-ID bit 15.
- `FUN_0064f314(player,&item)` -> `FUN_002bf814(inventory, item, 0, ..)` adds to the pocket.
- Player sound 0x1000557 (`FUN_0068dc14`) at frame 22.0 (20.0 for anims 0x25/0xa9); idle at anim end.
- No room-flag test anywhere in the two functions (only `room == 0x2b` inside `FUN_004e19d4`).

### 2.4 Grab, push, pull, rotate

Start: A handler `FUN_0067bec0` -> `FUN_0066a554` -> `FUN_0065795c` -> state 0x62; needs
`FUN_004e0f68()` and a target record `FUN_004e1768(mgrData,0)` (patches Q/R/O already cover these).

Hold state 0x63 update `0xb5a410` reads the stick action at player+0x91c (1 push, 3 pull, 2/4 rotate):
(decompiled excerpt removed)
`(code removed)` -> `(code removed)` and no move. Otherwise push ->
state 0x66, pull -> 0x64, rotate -> `FUN_00763278` / `FUN_00763258` (can rotate?) then `FUN_0065e238`.
States 0x66 / 0x64 (updates 0xb5ac78 / 0xb5ab20) call `FUN_00762678` / `FUN_00762658` at a key frame;
success -> 0x67 / 0x65 (the real move), failure:
(decompiled excerpt removed)

All checks end in `FUN_00576280(actor, Vec3* delta, s16* rot, flag)`
(`FUN_004e1918` for moves, `FUN_0056fa68` -> `FUN_00576280(actor,0,rot)` for floor-piece rotation):

1. map and local player exist; actor +0x5f8 == 2 and +0x7a4 == 0; `FUN_004e1080()` (patch M).
2. floor/wall pieces: every footprint tile's layer-1 occupant must be idle
   (`FUN_004e9a28(grid,x,y,1)` -> `+0x5f8 == 2`).
3. `(code removed)` temporarily removes the piece's own footprint; restored on every exit by
   `(code removed)`.
4. For each destination tile (and, for rotation, each half-turn tile):
(decompiled excerpt removed)
   - map item on layer 0 must be empty (`FUN_002fcaf4`: `(id & 0x7fff) == 0x7ffe`);
   - `FUN_00300290(x,y)`: attributes of (x,y-1) and (x,y-2) must not be 3, and
     `FUN_005cdf68(attr(x,y))` = `(code removed)` must be 1
     (table 0x95dd1a, attribute read by `FUN_00315788` -> `FUN_006c5ad8` -> `FUN_0075d608` from the
     per-acre collision grid, byte at +0x24 + ty*0xa0 + tx*10);
   - `FUN_004e7c54`: no rug-type neighbour conflict (4 offsets, occupancy grid).
5. Moves only (`(code removed)`): the tile the player will end on must hold no furniture
   (`FUN_004e9a28(grid, tile, 0)`), `FUN_005ce32c(&newpos,0)` must be -1 (table 0x95d720: attributes
   0x07-0x0d, 0x81-0x83, 0xfe are refused), and terrain height must match:
   `(code removed)` -> fail (`FUN_006c5fa0`).
6. Rotation only: player's own tile / distance tests by size class.
7. The test is repeated for 5 small offsets of the player position (table 0x5767d4).

Room bounds: there is no rectangle. An out-of-map tile gives `FUN_002feb00 == 0` (passes that clause)
and attribute 0 (`0x95dd1a[0] = 0`), so `FUN_00300290` refuses it; walls are attributes without bit 2.
The occupancy grid (`FUN_004e960c`) has an explicit village mapping (x-16 < 0x50, y-16 < 0x40).

Callees of `FUN_00576280` (complete): 6a5e34, 5c33cc, 4e1080, 5757d4, 7500c8, 4e0cb0, 4e9a28, 2fe7dc,
3171b4, 576b10, 301d0c, 2feb00, 2fcaf4, 4e7c54, 300290, 6c5fa0, 5ce32c, 6f9638, 748534, 6c778c, 575824.
None of them queries NPC or player actors.

Commit: `FUN_00575824` -> `FUN_004e5924` writes the actor's item (+0x5e4, rotation from yaw) and fillers
with the raw setter `FUN_002fc994` + `FUN_00319aa4`; it never goes through `FUN_00168868`.

### 2.5 Sounds and effects of moving

- Drag: actor state 4/5 enter (`FUN_00571acc` / `FUN_00571904`):
(decompiled excerpt removed)
  `FUN_006c6714` = floor material at the actor (`FUN_006c588c`) -> table 0x95d324[kind]; sounds exist
  only for kinds 0x0d, 0x11-0x18, 0x2b-0x30 (0x10007d1-0x10007d9), everything else is -1 (silent).
  Not room-gated. Kind 0x0e (indoor flooring) is resolved through the room's floor item.
- Rotate: `FUN_00572284` plays 0x10007da on the actor handle. Not gated.
- Blocked bump 0x1000396: gated by `FUN_005b4724()` (see 2.4).
- No dust/particle effect was found on the push/pull/rotate path (the only effect is 0xd4 on pickup).
- The actor sound handle (+0x300) is created in `FUN_00574cfc` with no room test.

## 3. Differences outdoors (ranked: state/data first)

| # | What | Where | Player-visible effect | Confidence |
|---|------|-------|-----------------------|------------|
| 1 | Pockets-full is tested after the piece was already converted | Hook L (cave reached from 0x67824c) calls `FUN_00576b10` and writes the clean item before `FUN_00660a4c`. Then `FUN_00596958`: `(code removed)` and state 0x3d ends with `(code removed)` (hold item / swap flow). Indoors: `(code removed)` and nothing changes. | With full pockets the piece loses PLACED_MARK and its rotation and ends as an ordinary dropped item (or is swapped). No item is lost. Whether the actor stays visible until the tile is next written through `FUN_00168868` depends on the type-2 request flow, which was not read to the end. | high for the ordering and the type-2 path; medium for the final visual |
| 2 | Pickup can strand a "ghost" if the outdoor pickup refuses after L's rewrite | Same hook; `FUN_00660a4c` returns 0 when `FUN_00596958` returns -1 (`FUN_0059f194`: all 4 request slots at 0x59f318 busy) | Actor keeps standing, map holds a plain item, occupancy unregistered. Rare (needs concurrent item requests, e.g. multiplayer). | medium |
| 3 | No whole-room "someone else is here" gate | `FUN_005b43d4`: `(code removed)` -> hold state treats 1 as normal (`(code removed)` stays 0); patch M's cave makes the actor-side gates true outdoors for everyone | Furniture can be pushed/pulled/rotated onto a tile where a villager or another player stands (no per-tile actor test exists in `FUN_00576280`). In multiplayer a visitor can move and pick up the host's displayed furniture; indoors the same situation gives `SYS_Error` 9 / 0xd. | high that no check exists; consequence for the NPC not examined |
| 4 | Blocked-move bump sound missing | ModuleIndoor 0xb5ac78 (push), 0xb5ab20 (pull), 0xb5a410 (rotate): `(code removed)`; thunk 0xb0bc7c -> `FUN_005b4724`, false outdoors. These three are the only users of that thunk. | Pushing against an obstacle outdoors is silent; indoors it bonks. | high |
| 5 | Pickup presentation | Indoors state 0x43 + actor state 6 (0x1000951, effect 0xd4, shrink). Outdoors state 0x3c -> 0x3d (anim 0x25/0xa6/0xa7, sounds 0x1000555 + 0x1000557), actor deleted by hook K (`bl 0x5204b0`) on the map write. | Furniture vanishes instantly with no poof, no actor sound, and the generic item pickup animation. | high |
| 6 | Pocket item is taken from the actor's raw item, not `FUN_006ba614` | Hook L: `ldr r1,[r3,#0xe4]` then `bic` mark and 0xc0000000 | Customisation (flags & 0x3fff) is preserved, same as indoors. Only the variant-to-base normalisation is skipped (categories 0x31/0x56/0x57/0x93/0x94, IDs 0x3058/0x305b/0x3065/0x3068): such a piece would enter the pocket in its variant state. | high for the code; low for whether any outdoor piece ever holds a variant ID |
| 7 | Pickup does not require the actor to be idle | Indoors `FUN_007513fc` (+0x5f8 == 2); hook L only tests mode != 3 and the mark | Y on a piece that is not idle is accepted. Hard to reach (the player is locked in grab states while a piece moves). | high for the code; low impact |
| 8 | Terrain rule differs between Display and move | Display uses the stock drop test (`FUN_00300a74` -> table 0x95db1c, value 0 for attributes 0x14, 0x31-0x33, 0xa0, 0xa1); moves need `0x95dd1a[attr] & 2`, which is 0 for 0xa0 and 0xa1 | On whatever ground carries 0xa0/0xa1, a piece can be displayed but every push/pull/rotate is refused. Conversely moves accept many attributes the drop table refuses (0x0e, 0x11-0x13, 0x15-0x18, 0x2b-0x30, 0x34-0x3b, 0x4c-0x5f, 0x80, 0x9c-0x9f, 0xbd-0xc8, 0xf6, 0xf9), so a piece might be pushed onto ground where items cannot be dropped. | high for the tables; low for which terrain these attributes are |
| 9 | Pull does not test the map item on the tile the player backs onto | `FUN_00576280` move branch tests only furniture occupancy, `FUN_005ce32c` and height for the player's new tile | Pulling with a tree/rock/item directly behind the player passes the test; the piece moves onto the player's tile. What the player then does (blocked by collision, overlap) was not read. | medium |
| 10 | Layer-1 occupancy grid is 16x16 only | `FUN_004e960c` with `(code removed)`: `(code removed)` | Nothing visible today (no way to put items on furniture outdoors); it rules out supporting it later without more work. | high |

Checked and found equivalent: destination item test (flowers, trees, dropped and buried items block
because any non-0x7FFE id blocks); cliffs through the height comparison; map edge through attribute 0;
occupancy grid bounds; drag and rotate sounds (not gated, but see open question 3); customisation bits.

Does a push destroy what is on the destination tile? **No** — verified: the test refuses any occupied
tile before the commit, and the commit does not call `FUN_00168868`, so hook K never fires for moves.

### Would routing outdoor pickup into state 0x29 work?

No: 0x29 only shows a message. The pickup itself is **state 0x43**, and nothing in its two functions is
indoor-only. It needs: ModuleIndoor loaded (patch A), the indoor animation pack (patch T), the record at
player+0xba0..0xbbd filled by `FUN_00691210(player+0xba4, 0)`, and patch S so the destructor's
`FUN_00576b10(actor,1,0)` clears the town tile. Two things must be handled by the hook:
- player+0xbb4 carries the actor's item, which outdoors has ID bit 15 set; `FUN_006ba118` does not clear
  it, so the mark must be cleared there before the state change or a marked ID lands in the pocket.
- hook L's fallback (actor found by occupancy when `FUN_00691210` returns < 0) has no filled record;
  it would have to fill it (index = `FUN_007455cc(FUN_004ea048(), actor)`).
State 0x29 with sub-code 0x18 is usable outdoors as the pockets-full message (static code, `SYS_Player`
message file); whether that message file is available in town is unverified.

## 4. What a fix would take

1. (#1, #2) In hook L, before `bl 0x576b10`: `ldrb r0,[r4,#0x1ac]; bl 0x2fe8a8; cmp r0,#0; addne r0,#0x6b00; addne r0,#0xd0; blne 0x7241b0; cmp r0,#0; blt full`.
   `full:` either return 0 (do nothing) or `FUN_0067f0c8(player, 0x18, 0, &pos)` and return 1.
   About 8-12 instructions inside the existing cave. Cleaner alternative that also fixes #5, #6, #7:
   replace the tail of L with "fill record, clear mark at player+0xbb4, `FUN_0064d0b8(player,0x43,0,0)`"
   — roughly the same size as the code it replaces (the `FUN_00576b10`, tile rewrite and second
   `FUN_00660a4c` call go away), so no net cave growth expected.
2. (#4) The gate is inside the CRO, reached through one import thunk. Options: (a) entry hook on
   `FUN_005b4724` (0x5b4724) that returns 1 when the room is outdoor **and** lr is outside the static
   text (lr >= 0x839000), about 10 instructions of new cave; (b) patch ModuleIndoor.cro in RomFS (three
   `cmp/beq` sites). The static callers of `FUN_005b4724` must keep seeing 0 outdoors (the Y handler
   depends on it).
3. (#3) Needs new logic: a per-tile actor test does not exist to reuse. Cheapest is a room-level refusal
   mirroring indoors: hook the `bl FUN_005b43d4` thunk result in hold state is in the CRO, so instead
   gate patch M's cave (`GATE`) on "no other player present" (`FUN_006dfe10`-style test, or
   `FUN_002fc900()` = online) — about 4 instructions added to an existing cave. Villager-on-tile
   protection would need a new routine (NPC list walk), 20+ instructions.
4. (#8) No patch until the attributes are identified (open question 1). If needed: one byte per
   attribute in data table 0x95dd1a (no cave).
5. (#9) Would need an extra `FUN_002feb00` test on the player's destination tile inside a hook on the
   move branch of `FUN_00576280` (around 0x5769a0-0x576a10), about 10 instructions of new cave.
6. (#6) Only if the 0x43 route is not taken: call `FUN_006ba614` instead of reading +0x5e4 (2 instructions).

Cave space is nearly exhausted (0x794 of 0x850 per the notes); items 2, 3 (villager variant) and 5 need
new cave bytes, item 1 does not.

## 5. Open questions (live tests)

1. Which terrain carries attributes 0xa0 / 0xa1 and the bit-2-only attributes: display a piece on beach
   sand, on a bridge, on the plaza paving and next to a building/river edge, then try push, pull and
   rotate in each direction (expect refusal on 0xa0/0xa1 ground; watch for a piece entering water or a
   building footprint). Reading the attribute byte at the tile (`FUN_00315788(x,y,0)`) settles it.
2. Full pockets: press Y on a displayed piece with 16 items; note whether the swap screen appears, what
   remains on the tile after cancelling, and whether the furniture model stays until a reload.
3. Drag sound outdoors: is it audible on grass, sand, stone? (depends on the floor-material kind
   returned by `FUN_006c588c`, table 0x95d324).
4. Pull with a tree, rock or building directly behind the player; push toward a tile where a villager
   stands.
5. Are ground patterns and holes stored in the item grid (they then block moves like any item)? Push a
   piece toward a pattern tile and a hole.
6. ModuleFtr per-actor state machine (actor+0x7fd, table 0xbbca04) now runs outdoors via patch M at
   0x575db8, but its destroy counterpart at 0x571004 (`FUN_00bb62cc`, clears a 0x70-entry registry) is
   still flag-8 only. Not determined whether anything registers outdoors; a long session with many
   Display/pickup cycles would show it.
