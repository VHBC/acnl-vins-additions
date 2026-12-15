# v11_display — calling recipes for footprint validation, facing, wall-item test, player pointer

USA Welcome amiibo. "DIS" = checked in raw disassembly (`tools/xr.py`), "DC" = decompile only, "INF" = inferred.
Scratch: `work/findings/scratch_v11_display/` (`tables.py` dumps the tables; `f692afc*.txt` = full disassembly).

## 1. Summary

- `FUN_00692afc` is usable from hook K in town. It is memory-safe for every item 0x29DF-0x30CB, takes the
  rotation in r3, checks every footprint tile (anchor included) for: tile exists, tile empty (0x7FFE),
  terrain (`FUN_00300298`, the same test the stock drop uses), optionally "not the player's tile".
- It masks the ID mark (bit 15) everywhere, so marked or unmarked both work. The anchor tile MUST still be
  empty, so call it at the entry of `FUN_00168868`, before the stock write (that is where K runs).
- The `FUN_00284ee4` path (Item.bin +0x1c bit 2) is harmless in town: `FUN_00284b58` returns without writing
  its outputs when flag 8 is clear; the stale stack it then converts is deterministic and yields tiles
  (0,0)/(-1,-1), which never match a town tile, so the extra door checks are skipped.
- Wall items are NOT guaranteed to be refused (depends on tile attributes 0x78-0x83/0xfa/0xfb); filter them
  in patch I with `FUN_00303acc(Item*)` (returns 1 for category 4/5).
- Facing: `rot = (FUN_00691598(&player.yaw) + 2) & 3`; `rot` is the placement byte +6, the actor yaw is
  `rot << 14`, the saved item flags bits 14-15 are `rot`. The frame hook already forwards mailbox +10.
- Local player: `FUN_005c33cc(4, 0)`; yaw = u16 at +0x2e, position Vec3 at +0x14 (exactly what the stock
  "Place in room" wrapper `FUN_00691754` does).

## 2. A — validator `FUN_00692afc`

### Prototype (DIS: prologue `push {r0-r3,r4-fp,lr}; vpush {d8}; sub sp,#0x9c`, so stack arg n is at sp+0xd8+4n)

```
int FUN_00692afc(Placement* out /*r0*/, int x /*r1*/, int y /*r2*/, u32 rot /*r3*/,
                 Item* item      /*[sp+0x00]*/,
                 u32   layer     /*[sp+0x04]*/,
                 int   playerX   /*[sp+0x08]  tile, <0 = no player test*/,
                 int   playerY   /*[sp+0x0c]*/,
                 u32   playerRot /*[sp+0x10]  quadrant 0..3; only read in the wall branch when player test on*/,
                 u32   mode      /*[sp+0x14]  only read when layer==1 and player test on (==4)*/);
returns 0 ok | 3,4,5 refused.   Clobbers r0-r3, ip, lr, s0-s5 (d8 saved). Frame 0xd8 bytes + callees.
```
On 0 it fills `out` (9 bytes used): +0 u16 id (mark kept), +2 u16 flags & 0x3fff, +4 x, +5 y, +6 rot,
+7 layer, +8 mode (1; 4 only for item 0x2C17 when `*(0x94f310)+0x862` != 0). On failure `out` is untouched.

### Trace for town (room 0, flag 8 clear), layer 0

| addr | what | town behaviour |
|---|---|---|
| 0x692b1c | `rec = FUN_005361a8(item)` (Item.bin record; ID masked `bic #0x8000` in `FUN_00768da0`) | NULL -> return 4 |
| 0x692b28 | `ind = FUN_00535a1c(item)` (ItemIndoor record; needs `*(0x..)+0xc74` loaded) | may be NULL in town; harmless |
| 0x692b3c-58 | `if (flag8(room) && ind == 0) return 4` | flag 8 clear -> gate passes regardless of `ind` |
| 0x692b74 | `flat = ind ? (ind[4] >> 2) & 1 : 0` | only used to skip the player-tile test |
| 0x692b80-b0 | `tmp = item with flags = (flags & 0x3fff) | rot<<14` (`FUN_003117dc`), `fp = {type, rot}` (`FUN_004e95b4`), `n = FUN_00745784(fp)` = tile count | rot comes from r3 |
| 0x692bd4-f4 | `ptest = playerX >= 0 && playerY >= 0` | |
| loop | `off = FUN_007457a4(fp, i)`; `tx = x + off[0]; ty = y + off[1]` | i = 0 is always (0,0) = anchor |
| 0x692c54 | `tile = FUN_002feb00(curMap, tx, ty, layer)` | NULL outside the map / layer 1 |
| 0x692c60 | `FUN_00748534(rec)` wall item? -> wall branch (below) | |
| 0x692cfc-18 | `if (ptest && !flat && tx==playerX && ty==playerY) return 4` | |
| 0x692d1c | `if (tile == 0) return 4` | |
| 0x692d28 | `if (!FUN_002fcaf4(tile)) return 4` — `(id & 0x7fff) == 0x7ffe` | every tile incl. anchor must be EMPTY |
| 0x692d44 | `if (!FUN_00300298(tx, ty, 0)) return 4` | terrain, see below |
| 0x692d54-60 | `if (rec[0x1c] & 4)` -> `FUN_00284ee4(&a,&b,&c,&d)` door box + neighbour furniture checks | see "bit 2" below: skipped in practice |
| 0x6931c0 | `if (layer == 1)` layer-1 rules | not taken for layer 0 |
| 0x6932ac-d8 | mode = 1 or 4, fill `out`, return 0 | |

Room-flag/room-id dependences inside it: only the flag-8 gate at 0x692b48 (passes in town) and the flag-8
test inside `FUN_00284b58`. `FUN_004e9a28` (occupancy) is only reached from the bit-2 and wall branches.

Terrain test (DIS): `FUN_00300298(int x /*r0*/, int y /*r1*/, int mapIdx /*r2, 0 = current map*/)` returns
1 = placeable, 0 = not. It is `attr(x,y-1) != 3 && attr(x,y-2) != 3 && (table_0x95dd1a[attr(x,y)] & 2)`, where
`attr = FUN_00315788(x, y, mapIdx)` (collision attribute, 0 when out of range). `FUN_00300290(x, y)` is the
same function entered 2 instructions earlier with `mov r2,#0` (identical result). The stock drop check
`FUN_00164ea8` calls the same `FUN_00300298` (0x165084), so validator terrain == drop terrain.

Item.bin +0x1c bit 2 (70 items) (DIS): `FUN_00284ee4(int* x0, int* y0, int* x1, int* y1)` calls
`FUN_00284b58(float* ...)`, whose first action is `if (!flag8(room)) return;` (0x284b6c-80) WITHOUT writing its
4 float outputs. `FUN_00284ee4` then runs `FUN_003171b4` on its own uninitialised locals (sp+0, +8, +0xc,
+0x14). At 0x692d74 those stack words are what the immediately preceding `FUN_00300298` -> `FUN_00315788`
left there (acre x, tile x, tile y in acre, and a return address 0x3002e4): as floats all are denormals ->
`vcvt` gives 0 -> outputs (0,0) and (0-1,0-1). Town tiles are 16..95, so `tx`/`ty` never equal 0 or -1 and
0x692d9c branches straight to 0x6931c0. No memory hazard in any case (pure int compares, bounds-checked
occupancy lookups). Confidence: DIS for the code, INF for "always denormal" (follows from the frame layout).

Wall items (category 4/5) in town: wall branch at 0x692c70. Returns 5 if tile missing / not empty / on the
player tile; then `side = table_0x95dc1b[attr(tx,ty)]` (`FUN_005ce104`): 0 -> return 3, >=5 -> return 4,
side must map to `rot` (3->0, 4->1, 1->2, else 3) else 5. The side table is non-zero only for attributes
0x78-0x7f, 0x81-0x83, 0xfa, 0xfb (dumped). So on ordinary ground it returns 3, but on a tile with one of
those attributes and a matching rot it can return 0 (INF: whether the town has such tiles). Do not rely on
it: reject wall items in patch I (section 4).

Verdict: safe to call in town for all of 0x29DF-0x30CB. Pass the item unmarked or marked (no difference).
Requirement: anchor tile still empty -> call before the stock write and before nothing else writes it.
Note: it tests only map words and terrain, not `FUN_005a06d4`/`FUN_0076600c`/other-player lists (the stock
drop already ran those for the anchor only).

### Recipe for hook K (insert where K now sets the mark; r4 = mailbox, r5 = Item*, r6 = x, r7 = y)

K has pushed 9 words, so `sub sp,#0x24` restores 8-byte alignment. Scratch: [sp+0x18..0x23].

```
    mov   r0, #4
    mov   r1, #0
    bl    0x5c33cc              @ local player object or 0            (section 5)
    sub   sp, sp, #0x24
    mvn   r1, #0
    str   r1, [sp, #8]          @ playerX = -1 (no player test) until known
    str   r1, [sp, #0xc]
    mov   r3, #0                @ quadrant 0 if no player
    cmp   r0, #0
    beq   1f
    ldrh  r3, [r0, #0x2e]       @ player yaw (u16)
    str   r3, [sp, #0x18]       @ park it in the scratch area
    add   r2, r0, #0x14         @ Vec3* player position
    add   r0, sp, #8            @ -> playerX arg slot
    add   r1, sp, #0xc          @ -> playerY arg slot
    bl    0x3171b4              @ (int* tx, int* ty, Vec3* pos): world -> tile
    add   r0, sp, #0x18
    bl    0x691598              @ (u16* yaw) -> quadrant 0..3; leaf, touches r0 only
    mov   r3, r0
1:  str   r3, [sp, #0x10]       @ playerRot = quadrant (unused for floor items)
    add   r3, r3, #2
    and   r3, r3, #3            @ rot = face the player
    str   r5, [sp]              @ Item*
    mov   r0, #0
    str   r0, [sp, #4]          @ layer 0
    str   r0, [sp, #0x14]       @ mode 0
    add   r0, sp, #0x18         @ out placement (scratch, 12 bytes)
    mov   r1, r6
    mov   r2, r7
    bl    0x692afc
    ldrb  r3, [sp, #0x1e]       @ out+6 = rot (valid only when r0 == 0)
    add   sp, sp, #0x24
    cmp   r0, #0
    bne   refuse                @ -> clear PLACE_MODE, leave the item unmarked: ordinary leaf drop
    strb  r3, [r4, #10]         @ mailbox rot (replaces "strb r0,[r4,#10]" = 0)
    ... set mark, file request as today
```
34 instructions. Cheaper variants: drop the player-tile test (remove the `0x3171b4` call, 4 instr.) — then a
3x3/2x2 footprint may cover the tile the player stands on. To try the other rotations on failure use the
stock order `(rot0 + {0,2,1,3}) & 3` (table 0x846e24); only footprint types 1 (418 items) and 3 (6 items)
depend on rotation, so a retry loop helps only those.

## 3. B — rotation

`FUN_00691754(out, Item*, arg)` (stock "Place in room" wrapper, DIS 0x691768-0x69179c):
`p = FUN_005c33cc(4,0); FUN_00692504(out, Item*, Vec3* pos = p+0x14, u16 yaw = *(u16*)(p+0x2e), [sp]=arg)`.

`FUN_00692504` (DIS 0x6925b0-c4, 0x692710-18, 0x69280c-20):
```
q    = (((yaw >> 12) << 28) + 0x20000000) >> 30      @ = ((yaw + 0x2000) >> 14) & 3 ; same code as FUN_00691598
base = (q + 2) & 3                                    @ [sp+0xa4]
for i in 0..3: rot = (table_0x846e24[i] + base) & 3   @ table = {0, 2, 1, 3}
    FUN_00692afc(out, cx, cy, rot, item, layer, playerTileX, playerTileY, q, candidateIdx)
```
(5 candidate tiles, layer 1 then 0; for footprint type 1 it may also move the anchor to the other tile and
use rot+2 so the long piece still faces the player — not needed for Display.)

Mapping (all the same 0..3 number):
- placement struct +6 = rot (validator 0x693310 `strb r6,[r4,#6]`; `FUN_00691544` 0x69157c `strb r5,[r4,#6]`).
- actor yaw `+0x2e = rot << 14` (`FUN_0056ea04`, 0x56eb20 `lsl #0xe` / 0x56eb3c `strh r1,[r4,#0x2e]`).
- item flags bits 14-15 = rot (`FUN_003117dc(dst, src, rot)`: `flags = (flags & 0x3fff) | rot << 14`).
- yaw -> rot: `FUN_00691598(u16* yaw)`.

`FUN_00691544(Placement* out /*r0*/, Item* /*r1*/, x /*r2*/, y /*r3*/, [sp]=rot, [sp+4]=layer, [sp+8]=mode)`
(DIS, whole function): copies the item (flags & 0x3fff), then `+4=x, +5=y, +6=rot, +7=layer, +8=mode`. No
mode dependence at all — it is a plain struct fill, so mode 1 with rot != 0 is fine.

Footprint vs rotation: table `0x9529fc[type]` -> descriptor `{ s32 (*offs[4])[2]; u8 count @+0x10 }`,
`offs[rot][i] = {s32 dx, s32 dy}`, entry 0 always (0,0). Dumped:

| type | count | rot 0 | rot 1 | rot 2 | rot 3 |
|---|---|---|---|---|---|
| 0 (0x865454) | 1 | (0,0) | same | same | same |
| 1 (0x8654a8) | 2 | (0,0)(1,0) | (0,0)(0,-1) | (0,0)(-1,0) | (0,0)(0,1) |
| 2 (0x8654dc) | 4 | (0,0)(1,0)(0,1)(1,1) | same | same | same |
| 3 (0x8655b0) | 6 | (0,0)(-1,0)(1,0)(-1,1)(0,1)(1,1) | (0,0)(0,1)(0,-1)(1,1)(1,0)(1,-1) | (0,0)(1,0)(-1,0)(1,-1)(0,-1)(-1,-1) | (0,0)(0,-1)(0,1)(-1,-1)(-1,0)(-1,1) |
| 4 (0x86560c) | 9 | (0,0) + all 8 neighbours | same | same | same |

Validator and writer use the same table with the same index: validator via `FUN_007457a4` (`offs[rot & 3]`,
rot = r3), writer `FUN_004e5924` via `FUN_0076936c(item)` = item flags >> 14 (0x4e59d0).

How the saved rotation is derived (DIS 0x575a20-50, 0x4e59c0-d4): the spawn (`FUN_0056ea04`) ends in
`FUN_00575824(actor, ..)`, which for layer 0 builds
`tmp = FUN_003117dc(tmp, actor+0x5e4, FUN_00691598(&(u16)(actor.yaw(+0x2e) + delta)))` and passes `tmp` to
`FUN_004e5924(room, x, y, layer, state, Item* tmp, notify)`; that writes `tmp` on tile 0 and filler on the
rest, reading type and rot from `tmp`. So a piece spawned with placement rot r gets yaw r<<14 and is written
to the map with flags bits 14-15 = r in the same call; nothing else to do. On reload `FUN_0068fbf0` reads
it back with `FUN_0076936c` (0x68ffec). (The word the stock drop writes one frame earlier has rot 0; the
spawn overwrites it.)
INF: that the first tile computed by `FUN_007500c8` from the actor matrix equals the placement (x,y) for
rot != 0 (it is the same path indoors; the user's rot-0 couch test matched).

## 4. C — wall-item test

`int FUN_00303acc(Item* /*r0*/)` -> 1 if the item is furniture (kind 1..0x55) with Item.bin `+0x19 >> 4` == 4
or 5, else 0 (also 0 for non-items). DIS: `push {r4,lr}`; calls `FUN_005361a8` twice, `FUN_007486dc`, tail
`FUN_00748534(rec)`. Clobbers r0, r1, r2, lr, flags. Preserves r3, r4-r11, ip. Mark bit is ignored.
It is the predicate `FUN_00692504` itself uses (0x692564).

Patch I (r6 = Item*; r4, r8, sb, sl, fp live — all preserved):
```
    ldrh  r1, [r6]
    bl    ISFTR_ADDR
    bhi   back
    mov   r0, r6
    bl    0x303acc
    cmp   r0, #0
    bne   back                  @ wall item: no Display
```
4 extra instructions. Lower-level alternative: `rec = FUN_005361a8(Item*)` (r0 in/out, clobbers r1, r2; NULL
if not an item) then `ldrb r0,[r0,#0x19]; lsr r0,#4; cmp r0,#4 / #5`, or `FUN_00748534(rec)`.

## 5. D — local player in hook K

`Player* FUN_005c33cc(u32 who /*r0: 4 = local player*/, u32 anyState /*r1*/)` (DIS). With r0 >= 4 it takes the
index from `FUN_00305f44()`; object = `*(0xa84790 + 0x29204 + 4*idx)`; returns 0 if absent, or (r1 == 0) if
the state byte +0x1a9 is 0, or if the player is not in the current room. Clobbers r0-r3, lr (pushes r4-r6).
Fields: `+0x14` Vec3 position, `+0x2e` u16 yaw (0x691784 `ldrh r1,[r0,#0x2e]`, 0x691788 `add r2,r0,#0x14`).
No room gate. During the drop the player is in a non-zero state, so `(4, 0)` returns it (INF: not run live;
use `(4, 1)` to be independent of the state byte).

## 6. Differences outdoors / what a fix takes

| what | where | effect | conf. |
|---|---|---|---|
| footprint not validated | K, before mark: call 0x692afc (recipe 2) | multi-tile Display no longer overwrites neighbours / water / cliffs; refused -> leaf | high (static) |
| facing | same recipe, `strb r3,[r4,#10]` | piece faces the player, saved in flags 14-15 | high |
| wall items | patch I + `bl 0x303acc` | no Display for 119 wall items | high |

Cost: about 34 + 4 instructions against ~47 free in the text cave; if tight, drop the player-tile test
(-4 instructions) or the no-player fallback.

## 7. Verified vs inferred

DIS-verified: validator prototype and every branch/return listed; `FUN_00691544`, `FUN_00691598`,
`FUN_00691754`, `FUN_00303acc`, `FUN_005361a8`, `FUN_00768da0`, `FUN_00748534`, `FUN_00300298/90`,
`FUN_00315788`, `FUN_00284ee4`, `FUN_00284b58` (gate), `FUN_003171b4`, `FUN_005c33cc`; yaw/rot code at
0x6925b0, 0x692710, 0x69280c; stack args of the stock call at 0x692964-98; tables dumped from code.bin.
DC only: `FUN_00575824` control flow around the dis-checked call, `FUN_0056ea04` field copies,
`FUN_005741e0`, `FUN_007500c8`.
Inferred: stale-stack values in `FUN_00284ee4` being denormals; town tiles never having wall-side
attributes; `FUN_00535a1c` result in town; anchor empty at K (from item_layers, not re-traced).

## 8. Open questions (live)

1. Display a 1x2 piece facing each of 4 directions; check map words: anchor `rot<<30 | id|0x8000`, filler at
   the table offset for that rot.
2. Display one of the 70 `+0x1c` bit-2 items on open grass: expect validator 0.
3. Does the stock drop ever choose the player's own tile? If so the player-tile test turns that case into a
   leaf drop (pass -1 to keep today's behaviour).

## Bug-hunt fix pass (2026-10-25)
- Patches K and E are now stubs into blob/outdoor.c (JT 66 c_map_set, JT 67 c_ftr_frame); same mailbox layout.
- Display refuses (ordinary drop) when free_slots(FUN_0074557c(FUN_004ea048())) <= 0, in a session with others
  (FUN_002fc900: player count > 1; the menu hides Display then too), or when the footprint covers the player's tile
  (validator FUN_00692afc args 7/8 = player tile). A spawn that still fails unmarks the item again.
- PLACE_MODE (mailbox +0x40) = frame counter | 1 from patch J; valid 300 frames, within 3 tiles of the player,
  cleared on a new manager instance.
- K deletes an actor when the write tile is in its footprint (FUN_007500c8 from +0x14) on the same layer; items on
  tables by their logical position (+0x554/+0x574). The filler sweep runs 30 frames after such a delete as well as
  60 frames after town entry, and keeps fillers next to a marked anchor without an actor.
- Move check FUN_00576280 (JT 68): refused in a session with others, and when the piece's footprint has a layer-1
  item word without a live actor (the commit would wipe it).
- c_pick: refused with others; an actor whose piece is no longer on the map (built over) is deleted, not picked up.
- Table tops are packed at FUN_005ca688 (the save staging copy, JT 69); l1_forget() at save load; the stamp uses
  svcGetSystemTick, and the layer is unpacked again when the save's town key differs.
- Furniture sound file 0x1000834 (slot 1): re-requested every 4 s when FUN_0071d2d4(SDM, id, -1) says not loaded
  (a music change frees it), up to 8 times per visit.
