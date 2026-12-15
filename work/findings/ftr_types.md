# ftr_types — furniture actor classes and their type-specific interaction

Status: draft 2 (sit/bed player states re-read; see "Open questions" for what is not traced).
All addresses USA Welcome amiibo. Module addresses are for the dumps in `work/mods`
(Indoor @0xb08000, Ftr @0xb99000); in town the bases differ, offsets match.

## 1. Summary

- There are 49 furniture profiles (0xBB-0xEB). Item -> class is `Item.bin` record byte +0x11 ("kind",
  0..0x55) -> `FUN_00536110(kind)` -> u16 table in BSS `0xa184e4` (filled by static-init `0x79f490`).
  Only 4 classes live in the executable (AcFtr 0xBB, AcFtrChair 0xC5, AcFtrBed 0xC6, AcFtrAudio 0xC8);
  the other 45 have their vtables in ModuleFtr.
- **Sitting on chairs / lying on beds is driven by the furniture actor, not by the A button.** The
  chair/bed per-frame update reads the "player is pushing against me" record and asks the player to
  enter state 0x79 (sit) / 0x80 (bed). I found no room gate on that path that fails in the town
  (the one gate, `FUN_004e0e90`, fails only in flag-0x1000 rooms). Predicted: works as-is. Not live-tested.
- **Switching things on/off (lamps, TVs, most animated items) is BLOCKED outdoors** by three chained
  "room flag 8" tests: `0x4e8378` (FUN_004e8344), `0x4e8474` (FUN_004e843c), `0x4e8d98` (FUN_004e8d5c).
  The A-tap does flip the actor's request byte (+0x7a3) outdoors (through grab state 0x62, which the
  mod already enabled), but the class never gets its "set state" call, so nothing visible changes.
  All three sites are plain `bl 0x2f74e0` and can be pointed at the existing FLAG8OR4 cave (no new cave).
- On/off state is not persisted outdoors (`FUN_005826e8(room 0)` = no bitmap): a freshly Displayed lamp
  starts ON (item default), after a town reload it starts OFF.
- **Stereos cannot work outdoors as-is**: the menu only opens in the player's own house rooms
  (`FUN_005b6a10` / `FUN_005b4018`), the play request `FUN_004e8ed4` only accepts rooms with flags
  0x80/0x40/0x2000/0x20000000, and the selected song is stored in the house-room save record
  (`FUN_006f9c08(room)+0x2fa`), which does not exist for the town.
- **Wardrobes/dressers**: the class ignores the interaction event unless room flag 8 (module code
  in Ftr FUN_00b9adf4, about 0xb9ae24-0xb9ae48, in ModuleFtr — not patchable through code.ips).
- Wall-item toggling (player state 0x69) is only reachable from the indoor branch of the A handler;
  irrelevant outdoors because nothing can be hung.
- Side effect of existing patch Q found: `FUN_006934a0` (patched at 0x693504) is not "target tracking";
  it gates the BsFtrMgr room-stereo audio player. With Q the town now allocates/initialises that
  player at load (`FUN_0058d248`/`FUN_0058d220`) and services it every frame.

## 2. How it works indoors

### 2.1 Item -> class

`FUN_006904b4` / `FUN_0068fbf0` / `FUN_00691858` call `FUN_00536110(kind)`:
(decompiled excerpt removed)
kind = `*(u8*)(itemRecord + 0x11)` (`FUN_00751870(actor)`: record ptr at actor+0x5f0; kind > 0x55 -> 0;
mode 2 with kind 0 -> 1). Table values recovered by emulating the static-init at 0x79f490.

Actor fields used below: +0xc profile id, +0x2e yaw, +0x5e4 item copy, +0x5e8/9 tile, +0x5ea rot,
+0x5eb layer, +0x5ec mode (0 loaded from map, 1 placed, 2 held/preview, 3 game-owned, 4), +0x5f0 Item.bin
record, +0x5f4 ItemIndoor.bin record, +0x5f8 movement state, +0x7a2 current on/off, +0x7a3 requested
on/off, +0x7a4 toggle-busy, +0x7a5 togglable, +0x7b4 layer (0/1), +0x7fd grab state machine,
+0x834.. class state bytes, +0x300 "gimmick"/effect object.

Vtable slots (base AcFtr vtable 0x8f7508): +0x24 execute `FUN_00575d4c`; +0x78 create `FUN_0056ea04`;
+0x50 interaction-event handler (msg 4 = interaction begins, 0xe = ends); +0x98 **set class state**
(0 = off, 1 = on, more for some classes); +0x9c; +0xa0 player-collision callback `FUN_00574e34`;
+0xa4 class init; +0xb0 class setup after load (chooses the initial state from +0x7a3);
+0xb4 create effect object; +0xb8 class per-frame update; +0xbc update while not idle-state; +0xc0 destroy.
The base class implementations of 0x98/0xb0/0xb8/0xbc are stubs (`return 1` / `return 0`).

### 2.2 Class table

vt = vtable address (object's vptr value). "st" = number of class states behind vt+0x98 where known.
Kind names: **bold = established from code or known item IDs**, plain = inferred from item counts,
default-on/off and placement types in Item.bin, "?" = unknown.

| profile | size | vtable | kinds | what |
|---|---|---|---|---|
| 0xBB | 0x838 | 0x8f7508 (exe) AcFtr | 0 (+ any kind > 0x55) | **base, no behaviour** |
| 0xBC | 0x838 | 0xbc4764 | 1, 2, 0x34, 0x4e | **generic furniture** (tables, lamps without own class, plants...; 914 + 81 items). 2 states off/on |
| 0xBD | 0x840 | 0xbc009c | 3, 4, 0x55 | switchable items (65 + 21 items, default on) — lamps? |
| 0xBE | 0x840 | 0xbc2800 | 5 | 1 item (0x309b) |
| 0xBF | 0x8e0 | 0xbbebb4 | 6 | 5 items, switchable |
| 0xC0 | 0x8e0 | 0xbbfe08 | 7 | 16 items, switchable |
| 0xC1 | 0x840 | 0xbc44b0 | 8 | 16 items, switchable |
| 0xC2 | 0x840 | 0xbc4210 | 9 | 25 items, default OFF, switchable (0x2b84-0x2b86...) |
| 0xC3 | 0x840 | 0xbc183c | 0xa | 10 items, switchable |
| 0xC4 | 0x8f0 | 0xbc0ddc | 0x3d, 0x3e | 30 items, switchable, own vt+0xbc |
| 0xC5 | 0x838 | 0x8ea888 (exe) **AcFtrChair** | 0xb-0x16 | **chairs, sofas, stools, benches** (0x10: 83, 0x13: 79, 0x14: 32 items; 0x2061-0x2072 game-owned seats) |
| 0xC6 | 0x838 | 0x8f81f0 (exe) **AcFtrBed** | 0x23, 0x24 | **beds** (0x29DF exotic bed = kind 0x23) |
| 0xC7 | 0x850 | 0xbbd478 | 0x17-0x1b | **storage: dressers / wardrobes** (0x29E0 bureau = 0x17, 0x29E1 wardrobe = 0x19). 4 states + 12 sub-states |
| 0xC8 | 0x8f0 | 0x8ea5f4 (exe) **AcFtrAudio** | 0x25-0x28 | **music players** (0x26: 12, 0x27: 14 items). 11 states + 7 sub-states |
| 0xC9 | 0x8e0 | 0xbc3cd4 | 0x29 | **TVs** (26 items, all default OFF; manager plays positional sound for kind 0x29/0x2a) |
| 0xCA | 0x988 | 0xbbee48 | 0x2a | **special TVs** (2 items; derives from 0xC9) |
| 0xCB | 0x888 | 0xbbe3f4 | 0x1c | **gyroids** (0x295C-0x29DE, 131 items) |
| 0xCC | 0x840 | 0xbbe68c | 0x33 | 2 items |
| 0xCD | 0x940 | 0xbbdc38 | 0x1e | **clothes on display** (0x2493-0x27E5) |
| 0xCE | 0xb78 | 0xbc3a40 | 0x21 | 0x33A8-0x33BB (20 worn items, wetsuits?) |
| 0xCF | 0x838 | 0xbc1d64 | 0x2d | 35 items |
| 0xD0 | 0x838 | 0xbc0b48 | 0x20 | **umbrellas** (0x27E6-0x280A) |
| 0xD1 | 0xa50 | 0xbc2fd4 | 0x1d | 1 item (0x2078) |
| 0xD2 | 0x950 | 0xbbdecc | 0x1f | **hats / accessories** (0x280B-0x292E) |
| 0xD3 | 0x838 | 0xbbfb74 | 0x2f | 1 item (0x2ca3) |
| 0xD4 | 0x8c0 | 0xbbd9a4 | 0x39, 0x3a, 0x3b | 60 items, about half wall-mounted, own vt+0xbc — clocks? |
| 0xD5 | 0x840 | 0xbc34fc | 0x3c | 6 items, 5 wall-mounted |
| 0xD6 | 0x838 | 0xbc038c | 0x2b, 0x2c | 5 items |
| 0xD7 | 0x888 | 0xbbf63c | 0x2e | 2 items |
| 0xD8 | 0x848 | 0xbc130c | 0x30 | 1 item (0x2bf4) |
| 0xD9 | 0x8e0 | 0xbbf8d0 | 0x3f | 14 items, switchable |
| 0xDA | 0x840 | 0xbbd710 | 0x32 | 0x229d... (10 non-furniture-range items) |
| 0xDB | 0x840 | 0xbc15a0 | 0x31, 0x36 | 2 items, own event handler |
| 0xDC | 0x838 | 0xbc3f68 | 0x38 | 2 items, own event handler |
| 0xDD | 0x840 | 0xbbe160 | 0x35 | 4 items |
| 0xDE | 0x838 | 0xbbe920 | 0x37 | 23 items, no own update |
| 0xDF | 0x850 | 0xbc3268 | 0x40 | **stationery** (0x21E4-0x223E) |
| 0xE0 | 0x838 | 0xbc0620 | 0x41 | 1 item (0x2cf2), default OFF; manager plays a positional sound for it |
| 0xE1 | 0x940 | 0xbbf38c | 0x42-0x49 | **villager pictures** (8 kinds = 8 personalities), own event handler |
| 0xE2 | 0x940 | 0xbc2d40 | 0x4a | **K.K. song items** (0x212B-0x21E3) |
| 0xE3 | 0x840 | 0xbc08b4 | 0x4b, 0x4c | 8 items, own event handler |
| 0xE4 | 0xb50 | 0xbc1ad0 | 0x4d | 0x343C-0x34C9 (119 items) |
| 0xE5 | ? | 0xbc1070 | 0x22 | 0x30CC-0x30D1 (6 items) |
| 0xE6 | 0x848 | 0xbc2a94 | 0x4f | 8 items; derives from 0xC2 |
| 0xE7 | 0x8e0 | 0xbc3790 | 0x50 | 1 item (0x2f92); derives from 0xD9 |
| 0xE8 | 0x850 | 0xbc1ff8 | 0x53 | 1 item (0x30cb); derives from 0xC1 |
| 0xE9 | 0x860 | 0xbc22b4 | 0x51 | item 0x3726 (special-cased in `FUN_007654a8`) |
| 0xEA | 0x838 | 0xbbf0dc | 0x52 | item 0x372a |
| 0xEB | 0x848 | 0xbc2550 | 0x54 | 1 item (0x3084); derives from 0xBD |

Method: factory `*(0x955da4 + 8*id)`; the vtable literal in each factory is either a static address or
a CRS import patch site resolved through `static.crs` (script `scratch_ftr_types/classes.py`, `vt.py`).

### 2.3 Per-frame execute (`FUN_00575d4c`, vt+0x24) — all classes

```
movement-state PMF table by actor+0x5f8
if (FUN_002f74e0(8, room))  thunk -> Ftr FUN_00bb3fe4   // grab state machine on +0x7fd; site 0x575db8, patch M
vt+0xd0 (matrix), vt+0xd4, FUN_005772c0
if (+0x5f8 == 0 || +0x5f8 == 6) { vt+0xbc;  if (+0x7a2 != +0x7a3 && +0x7a5) revert the request }
else { vt+0xdc; vt+0xb8 }                               // class update
...
if (mode != 2) +0x7a2 = +0x7a3;                         // request consumed
```

### 2.4 Switching on/off (lamps, TVs, animated items)

1. **A press, floor/table items.** `FUN_0067bec0` indoor branch -> `FUN_0066a554` -> player state 0x62
   (grab start, ModuleIndoor 0xb59354). Its update calls `FUN_00762e5c(player)` on a short press:
(decompiled excerpt removed)
   `FUN_004e13d0` takes the actor(s) in the manager's touch records (`FUN_004e12b4`/`FUN_004e1768`),
   prefers profile 0xC7 / 0xC8 (`FUN_007519d8`, `FUN_00751990`), and calls
   `FUN_00573aac(actor)`:
(decompiled excerpt removed)
   (Alternative when state arg +0x8c7 bit0 is set: `FUN_0076433c`, which looks up the actor in front by
   position, `FUN_004e99f0`.)
2. **A press, wall items.** `FUN_0067bec0` indoor branch only: `FUN_0076538c` (tile in front; module
   predicate Ftr `FUN_00bb3cdc`: wall-mounted (`FUN_007500b4`: record+0x19>>4 is 4 or 5) and kind in
   {1,2 (if resource id), 3,4,6,7,8,9,0xa,0x29,0x2a,0x3d,0x3e,0x3f}) -> `FUN_0067ee90` -> player state 0x69
   (ModuleIndoor enter 0xb5c0f0 / update 0xb5bc84, animation 0xa8) -> `FUN_00764bb0` -> `FUN_00573aac`.
3. **Class reaction.** The class update (vt+0xb8) runs the function of its current state; that function
   tests `FUN_00751224(actor)` (+0x7a2 != +0x7a3) and calls the central setter, e.g. generic 0xBC
   (Ftr `FUN_00bb72ac` / `FUN_00bb7208`):
(decompiled excerpt removed)
   `FUN_004e8344(actor, state, ...)`:
(decompiled excerpt removed)
   -> `FUN_004e843c` (again `FUN_002f74e0(8)`, then multiplayer packet 0x51 or) -> `FUN_004e8d5c`
   (again `FUN_002f74e0(8)`) -> occupancy lookup `FUN_004e9a28` -> **`actor->vt[0x98](actor, state, ...)`**,
   which switches the class state (animation, material, effect object).
4. **Initial state** (`FUN_0056ea04`): mode 0 reads the per-room bitmap `FUN_00582b1c(x, y, layer, room)`
   (16x16 bits x 2 layers, `FUN_005826e8(room)`; written by `FUN_00319aa4`); modes 1/2/3 use the item default
   `!(record[0x1d] & 1)`; mode 4 = off. vt+0xb0 then calls vt+0x98 with that state directly (not
   through `FUN_004e8344`), except that flag-0x1000 rooms force "off".
5. **Sound.** BsFtrMgr per-frame `FUN_00693d28` -> `FUN_006937a4` scans all actors that are ON and of kind
   0x29/0x2a (`FUN_00751808`) or 0x41 (`FUN_0075009c`) and drives two positional emitters
   (mgr+0x4a0, mgr+0x7b4). No room test on this part.

### 2.5 Chairs (AcFtrChair, 0xC5)

- Player collision callback vt+0xa0 `FUN_00574e34(actor, normal, player)` (no room test; needs
  actor+0x5f8 == 2) writes the touch record via `FUN_004e1570(0x9c8fd4, actorIdx, side, ...)`.
  Record (0x40 bytes, two of them): [0] actor slot, +4 side (0..3), +8 player pos, +0x14 previous pos,
  +0x20 contact pos, +0x38 angle.
- Class update `FUN_0018c9bc` -> `FUN_0018c434(actor)`:
(decompiled excerpt removed)
  `FUN_004e0e90`: `*(u8*)(0x9529d4+3) == 0 && !FUN_002f74e0(0x1000, room) && !(*(u8*)0xaadad4 & 0x20)`.
  Then: seat direction from kind + side; player is pushing (`FUN_005c3d84` != 0, moved more than a
  threshold); nothing on the seat (`FUN_002feb00(map, x, y, 1)` = layer-1 item empty or absent);
  no other player there (`FUN_00572d64`); after 10 consecutive frames (actor+0x834)
  `FUN_005c5328` -> `FUN_0067ee38` -> **player state 0x79** (static: enter 0x6863fc, update 0x67f430) ->
  seat request `FUN_007656b0`/`FUN_006b14cc` (no room test) -> state 0x7b -> 0x7c (sitting, update 0x67c9a8).
- While seated, `FUN_0067c9a8` branches on the cached room bits at player+0x174:
(decompiled excerpt removed)
  i.e. indoors it drives the chair's reaction (`FUN_004e7b24`: only kinds 0x11/0x12, `FUN_00750d84`),
  outdoors it runs the town-seat sequence on player+0x1520 and falls into the same case 6 when that
  does not apply. `FUN_004e7b24` is also called under the same bit at 0x667144 and 0x670468.
- Setup vt+0xb0 `FUN_0018cb08`: `FUN_007516a4()` (false in rooms with flag 0x20, 0x200 or 0x40000000)
  only decides whether kinds 0x11/0x12 get their idle animation started.

### 2.6 Beds (AcFtrBed, 0xC6)

Class update `FUN_00630e44` -> `FUN_00630b90`: same record + `FUN_004e0e90()` gate (else campground and
category 1), side must be 0 or 2, the target tile must be free (`FUN_0075f91c` + `FUN_004e49fc`: collision
attribute tables via `FUN_00315788`, occupancy grid), pushing, 10 frames -> `FUN_005c1a38` ->
**player state 0x80** (static: enter 0x672380, update 0x661d88). Two special bed items go to a module
routine instead (thunk through `*DAT_00630e3c`).
State 0x80's update splits on the cached OUTDOOR bit (player+0x174 bit1, test at 0x661e1c-0x661e28):
(decompiled excerpt removed)
`FUN_005c06e8` is Nintendo's outdoor variant (it tests `FUN_002f74e0(4, room)` itself): if the player
holds a tool it first runs the put-away states (`FUN_00682330` / `FUN_00688144`), otherwise
`FUN_00653888`; all three set the follow-up state byte player+0x1ab = 0x82. Indoors the next state is
0x81. State 0x82's update (0x657a28) calls the bed reaction `FUN_004e7398` only with the indoor bit
(0x657a40), and that reaction only concerns kind 0x24.

### 2.7 Music players (AcFtrAudio, 0xC8)

- Off-state update `FUN_00189c50`: on a toggle request
(decompiled excerpt removed)
  `FUN_005b6a10(room)` = room belongs to the current player's house; `FUN_005b4018` = that player's
  storeroom (flag 0x2000). Then the generic interaction request -> vt+0x50 msg 4 (`FUN_0018c2cc`) ->
  sub-state 4 or 1 -> song menu.
- Starting/stopping playback: `FUN_004e8ed4(actor, state, ..., songItem, ...)`:
  ```
  if (flag 0x80 || flag 0x40 || flag 0x2000 || flag 0x20000000) && ... { ... FUN_001746f4(room, ...) ; FUN_004e8344(actor,state,0,0,0) }
  return 0;
  ```
- The current song lives in the house-room save record: `FUN_006f9c08(room) + 0x2fa / +0x2fe`
  (read in the on-state enter `FUN_0018be90` and in `FUN_0018a428`).
- The stream itself is the BsFtrMgr player (mgr+0x71c, source actor index mgr+0x850), serviced in
  `FUN_00693d28` only when `FUN_006934a0()` (room flags 0x80/0x40/0x2000/0x4000/0x20000000).

### 2.8 Storage (0xC7)

Event handler vt+0x50 = Ftr `FUN_00b9adf4`:
(decompiled excerpt removed)
(sub-state machine of 12 states at actor+0x835 that opens the storage menu). `FUN_004e13d0` gives
profile 0xC7 priority when the A press is resolved.

### 2.9 Other per-actor registration

`FUN_0056ea04` ends with `if (+0x7a5 && FUN_002f74e0(8, room)) thunk 0x14fc14 -> Ftr FUN_00bb60c4(actor)`
(site 0x56ee94): registers the actor in a 0x70-entry table of a ModuleFtr object (same object that
implements the touch-screen drag editing, Ftr `FUN_00ba1f0c`). Not done outdoors.

## 3. Differences outdoors

| what | where | effect a player would see | confidence |
|---|---|---|---|
| On/off never applied | `0x4e8378` in FUN_004e8344: `(code removed)` and the same test at `0x4e8474` (FUN_004e843c) and `0x4e8d98` (FUN_004e8d5c) | Pressing A at a lamp/TV/animated item plays the short grab motion but the item does not change. Internally +0x7a3 flips each press, so state and visuals disagree | high (path read end to end; not live-tested) |
| On/off not persisted | `FUN_005826e8(room)` returns 0 for room 0 (only flags 0x80/0x2000/0x40/0x4000/0x400000 and listed rooms have a bitmap); `FUN_00582b1c` then returns 0 | A lamp shown ON right after Display (mode 1, item default) is OFF after re-entering town (mode 0). Even with the gate fixed, state would reset on every load | high for the lookup; medium for the mode used on reload |
| Stereo does nothing | `FUN_00189c50` (0x189cd4..: FUN_005b4954 / FUN_005b6a10 / FUN_005b4018 all false -> `return 0`); `FUN_004e8ed4` room-flag test; song slot `FUN_006f9c08(room)+0x2fa` absent | A press on a music player: no menu, no music | high |
| Wardrobe/dresser does nothing | Ftr `FUN_00b9adf4`: `(code removed)` | No storage menu outdoors | high for the gate; medium that the event is delivered at all outdoors |
| Wall-item toggle path absent | `FUN_0067bec0` indoor branch only (`FUN_0076538c` -> state 0x69); patch R hooks only `FUN_0066a554` into the outdoor branch | none (nothing can be wall-mounted outdoors) | high |
| Bed is entered through the outdoor branch | `0x661e1c`: player+0x174 bit1 set -> `FUN_005c06e8(...)` instead of state 0x81 | Expected to work (this is the branch the campground uses): a held tool is put away first, then the player lies down. The exact animation sequence may differ from indoors | medium (branch read; the three callees not read) |
| Seat/bed reaction animation skipped | `0x67cb8c`, `0x667144`, `0x670468` (`tst r0,#1` on player+0x174 before `bl 0x4e7b24`), `0x657a40` (before `bl 0x4e7398`) | Only kinds 0x11/0x12 chairs (4 items) and the kind-0x24 bed (1 item) do not move while used | high |
| Idle animation of kinds 0x11/0x12 chairs and kind 0x24 bed not started | `FUN_007516a4` at `0x7516b8` (`(code removed)` = village) called from `FUN_0018cb08`, `FUN_006310d8` | 4 chair items and 1 bed item sit still where indoors they animate | medium |
| Actor not registered with the ModuleFtr editor table | `0x56ee94`: `(code removed)` after `FUN_002f74e0(8,...)` | none known (touch-screen arranging is not available outdoors) | medium |
| Room-stereo player now created in town (side effect of patch Q) | `FUN_006934a0` final test at `0x693504` now true outdoors; callers `0x68fbf8` (`FUN_0058d248(); FUN_0058d220();`) and `0x693e14` (per-frame emitter service, `FUN_0058d284`) | none expected; extra allocation in the sound heap and per-frame work. Listed because the patch comment says "target tracking", which is not what this predicate gates | medium |
| Seat-occupied test reads map layer 1 | `FUN_0018c434`: `(code removed)` | If the town map's layer-1 cell under a chair holds a non-empty item, sitting is refused | low (do not know what town layer 1 holds) |

Not different (verified by reading): chair/bed collision callback, touch record, `FUN_004e0e90` in the
town (flags 0x26, no 0x1000), seat request, player states 0x79/0x7b/0x80 are static code with no
room-flag test on the paths read (0x79 enter/update, 0x7b update, 0x7c update, 0x80 update);
TV/kind-0x41 positional sound in the manager has no room test.

## 4. What a fix would take

- **On/off**: retarget three `bl 0x2f74e0` to the existing FLAG8OR4 cave: `0x4e8378`, `0x4e8474`,
  `0x4e8d98`. 3 instructions, no new cave. Check first that `FUN_0075127c` finds the anchor tile for a
  marked item and that `FUN_004e9a28` returns the actor (it does for pickup).
  The class state functions I read (generic 0xBC: Ftr `FUN_00bb7410`/`FUN_00bb734c`; TV 0xC9:
  `FUN_00bb5868`) call only actor-local helpers (`FUN_00577410`, `FUN_00571ea4`, `FUN_005724ec`,
  `FUN_00575b44`), no room-light or indoor manager, so the visual switch should follow once the gates
  pass. The other switchable classes (0xBD-0xC4, 0xD9) were not read individually.
- **On/off persistence**: needs storage that does not exist (town has no bitmap). Options: accept
  "always default after load", or keep one bit in the item word (no free bit known: flags 14-15 =
  rotation, low 14 = customisation). New code; cave needed (roughly 20+ instructions) — not recommended yet.
- **Stereo**: not a gate fix. Needs (a) the three room predicates in `FUN_00189c50`, (b) the flag test in
  `FUN_004e8ed4`, (c) a song slot for the town in place of `FUN_006f9c08(room)+0x2fa`, plus the song
  menu's own room assumptions (not traced). Large; needs cave space the mod does not have.
- **Storage**: the gate is in ModuleFtr (offset 0x15e24+ from the module base), so code.ips cannot reach
  it; it would need a patched `ModuleFtr.cro` in a romfs mod (and the CRR hash check to be satisfied or
  ignored by the emulator). Not recommended.
- **Seat/bed reaction animations**: the four `tst` sites could be NOPed (4 instructions, no cave), but
  each sits in front of other indoor-only logic in the same function; cosmetic for 5 items; leave.
- **Chair/bed idle animations**: `0x7516b8` — do not widen blindly; it also covers flags 0x200 and
  0x40000000 and Nintendo excluded the village on purpose. Cosmetic; leave.
- **Patch Q side effect**: if unwanted, give 0x693504 its original target back and keep Q only at
  0x4e1060 and 0x4e1868. Needs a check that grab still works (the record gate is in FUN_004e1768).

## 5. Open questions

- Sit/lie outdoors is predicted to work but has not been tried; test: walk into a Displayed chair from
  its front for about half a second, and into the long side of a bed.
- Bed outdoors: `FUN_00682330`, `FUN_00688144`, `FUN_00653888` and states 0x81/0x82 were not read;
  whether getting OUT of bed returns cleanly outdoors needs the live test.
- Standing up from a chair outdoors goes through `FUN_0066b5d4` (not read).
- What the town map's layer 1 holds under furniture tiles.
- Which mode the town startup scan uses for marked items (0 assumed).
- Whether the interaction event (vt+0x50 msg 4) is delivered to furniture outdoors at all.
- Exact identity of many kinds in the table (marked "?" or unbolded).
