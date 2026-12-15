# move_sounds — why push/pull/rotate are silent in the town, and the loading fix

Scratch scripts: `work/findings/scratch_move_sounds/` (`ids2.py` sound -> seq/bank/WAR/groups,
`bank.py` bank 1529 from group 5, `war5.py` wave sizes, `attr.py`/`attr.txt` per-attribute tables,
`grd.py` town ground attributes from `Bg/Data/grd_jmp.bin`, `overlap.py` group overlaps, `names.py`
name search). They reuse `scratch_v12_onoff/bcsar.py` + `groups.pkl`; run from the project dir with `python -I`.

## 1. Summary

- All move sounds are **sequence sounds in seq file 626** — the very file the v1.2 hook already
  loads into slot 1. So the "is it loaded" test in `FUN_002d2684` (`FUN_0071d2d4(id, 1)` = sequence file
  only) **passes** in town, and the sound is started.
- What is missing is the instrument data: they all use **bank 0x30000B0 (file 1529, 960 B)**, whose
  waves are **WAR 0x5000005 (file 2245, 668,792 B)**. Both files have no stand-alone location in the
  BCSAR. They exist **only inside group 0x6000005** (group 5, the house main group). They are not in
  groups 0/1/0x11 (town), not in group 0x6000006 (our slot 3), and not loaded by the 0x1000834 request
  (that pulls bank 0x30000EF + WAR 0x500010B only). The sequence runs without a bank, so nothing is heard.
- Drag-sound selection already works outdoors. Town ground is attribute 0x14 (ordinary ground/grass),
  0x16 (sand), 0x11 (stone) or 0x15. Table 0x95d324 already gives these SLIDE_SOIL / SLIDE_SAND /
  SLIDE_STONE / SLIDE_SOIL. **No remap hook is needed.**
- Fix: load **group 0x6000005 (CGRP 0xDCC2C = 904 KB)** into our slot 3 as a second request after
  group 0x6000006, with slot 3 enlarged to about 0x1F0000. This is the smallest load the stock loader
  can do. No smaller group holds bank 1529 + WAR 2245. Side effect: furniture whose sounds live only
  in group 5 (88 items per v12_onoff, plus SLIDE_BIG / ROTATE_180 used by ModuleFtr) also gets sound.

## 2. The sound data (BCSAR, parsed from the ROM — VERIFIED by script)

| id | label (STRG) | type | seq file | bank (file) | WAR (file, size) | groups containing the files |
|---|---|---|---|---|---|---|
| 0x10007d1 | SE_ACT_FUR_CMN_SLIDE_GRASS | seq 0x2203 | 626 (25,632 B) | 0x30000B0 (1529, 960 B, group-only) | 0x5000005 (2245, 668,792 B, group-only) | seq 5/7/9/0x10; bank+WAR **5 only** |
| 0x10007d2 | SE_ACT_FUR_CMN_SLIDE_SOIL | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007d3 | SE_ACT_FUR_CMN_SLIDE_WOOD | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007d4 | SE_ACT_FUR_CMN_SLIDE_STONE | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007d5 | SE_ACT_FUR_CMN_SLIDE_SAND | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007d6 | SE_ACT_FUR_CMN_SLIDE_CARPET | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007d7 | SE_ACT_FUR_CMN_SLIDE_MUSHIRO (straw mat) | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007d8 | SE_ACT_FUR_CMN_SLIDE_FLOOR (wooden floor) | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007d9 | SE_ACT_FUR_CMN_SLIDE_IRON | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x10007da | SE_ACT_FUR_CMN_ROTATE | seq | 626 | 0x30000B0 | 0x5000005 | same |
| 0x1000963 | SE_ACT_FUR_CMN_SLIDE_SNOW | seq | 629 (group 5 only) | 0x300019C (1765, group 5 only) | — | 5 |
| 0x1000964 | SE_ACT_FUR_CMN_SLIDE_BIG (literal in ModuleFtr at +0x69ac) | seq | 629 | 0x300019C | — | 5 |
| 0x1000965 | SE_ACT_FUR_CMN_ROTATE_180 (ModuleFtr +0x1aee4, next to 0x10007da at +0x1aee0) | seq | 629 | 0x30000B0 | 0x5000005 | 5 |
| 0x1000834 (ref) | SE_FUR_DARUMA_M_WRITE | seq | 626 | 0x30000EF (1592, stand-alone) | 0x500010B (2507, stand-alone) | seq 5/7/9/0x10 |

- File-info raw for 1529 and 2245: `0c220000 0c000000 00000000 00000000`, i.e. internal type with
  offset/size 0xFFFFFFFF, so there is no stand-alone copy. For comparison, 626 and 1592 have real
  offsets. **LoadData by sound id (0x10007da) therefore cannot fetch the bank.** The location is
  verified. That the loader then fails (record state 4, rolled back by `FUN_002fe1b4`) is inferred.
- Bank 1529's CBNK wave table holds 9 refs, all WAR 0x5000005 waves 40..48 (53,240 B of the 653 KB WAR).
- The group overlaps were checked (`overlap.py`). Group 5 ∩ groups 0/0x11/6 = ∅. Group 5 ∩ group 1 =
  {1202, 1203 (SE_MELODY_DOOR_HOME seqs), 1484 (bank 0x3000083), 2139 (bank 0x3000312)}.

Why the test passes and the sound is still silent (code VERIFIED, last step inferred):
(decompiled excerpt removed)
So the check is satisfied by file 626 alone. The started sequence finds bank 1529 unloaded, so it
either fails to start or plays without notes (nw::snd internals not traced). The drag path
(`FUN_00571acc` / `FUN_00571904`) calls the same vt+0x30.

## 3. Drag-sound selection outdoors (VERIFIED tables; town attribute set from data, medium-high)

`FUN_006c6714(actor+0x2e0)`: `(code removed)`. Only 0xe is resolved via room/floor
items. Then `(code removed)`.
- actor+0x2e0 is map-space, which is correct outdoors. `FUN_005772c0` copies +0x554/+0x564/+0x574 to
  +0x2e0, and patch H uses exactly those as the INPUT position of the drum transform. The output
  matrix is separate (MTXHOOK reads `[r0+0x554..]` and writes `out`). (v12_onoff 2.6 calls this the
  "drum-space matrix", but it is map-space.)
- `FUN_006c588c`: unit = `FUN_0075291c(map, acreX, acreZ)`, collision id = `FUN_0075d608` = byte
  `unit + 0x24 + z*0xa0 + x*10`, then `FUN_005cdfe8(&q, id)` = 4 quadrant attributes from table
  0x95c730 (8 bytes per id). The quadrant is picked by the position inside the tile.
- Town acre data = `Bg/Data/grd_jmp.bin` (loaded at boot by `FUN_001c1eb8`). It is 678,400 B = 265
  acres × 256 tiles × 10 B, and record byte 8 is the collision id. This matches the 10-byte stride and
  0xa0 row of `FUN_0075d608`; the unit header offset was not traced. The attributes over all town acre
  types are:

| attr | quads (all acre types) | meaning (inferred from walk/slide tables) | 0x95d324 slide sound |
|---|---|---|---|
| 0x14 | 136,908 | ordinary ground / grass (also cid 0x31, 0xac, 0xfc map to it) | 0x10007d2 SLIDE_SOIL |
| 0x16 | 22,914 | sand / beach (cid 0x80 too) | 0x10007d5 SLIDE_SAND |
| 0x11 | 20,366 | stone ground (acres 7-18, 133-168, 212-213; cid 0xaa, 0xf9) | 0x10007d4 SLIDE_STONE |
| 0x15 | 388 | ground variant (acres 182-205) | 0x10007d2 SLIDE_SOIL |
| 0x0f, 0x10, 0x00, 0x02 | 17,756 / 606 / 168 / 56 | edges, cliffs, unwalkable (move-table bit 2 clear) | -1 |
| 0x19, 0x1b-0x2a | ~70,000 | water: river, sea, waterfall directions (tables 0x95d81f / 0x95d91e non-zero) | -1 |

Wood (0x13 / 0x18), FLOOR (0x12) and 0x0d do not occur in town acres. Bridges and PWPs are structures,
so furniture never stands on them.

Full non-default slide table 0x95d324 (VERIFIED dump): 0x0d STONE, 0x11 STONE, 0x12 FLOOR, 0x13 WOOD,
0x14 SOIL, 0x15 SOIL, 0x16 SAND, 0x17 STONE, 0x18 WOOD, 0x2b CARPET, 0x2c IRON, 0x2d MUSHIRO,
0x2e SAND, 0x2f SOIL, 0x30 GRASS, 0xaa STONE, 0xab SOIL, 0xac SOIL, 0xf4 WOOD, 0xf5 SOIL, 0xf7 MUSHIRO,
0xf9 STONE, 0xfa CARPET, 0xfb CARPET. Everything else is -1. This adds 0xaa-0xac and 0xf4-0xfb to
the list in pickup_and_grab 2.5. The parallel walk table is at 0x95cf28 (`FUN_005ce2e8`). The room
default walk is `0x88997c[room]` (`FUN_005b493c`; town = SE_ACT_WALK_L_SOIL).

**Conclusion:** no remap is needed. Every attribute a piece can stand on in town already has a sound.
Only if a "grass" rustle is wanted instead of soil scrape, hook `FUN_006c6714`'s
return for village rooms (0x14 → 0x10007d1 SLIDE_GRASS). That is cosmetic and optional.

## 4. Slots and heaps (VERIFIED code; sizes from table 0x8391f8 = {0x6000, 0x26c00, 0x20000, 0x20000, 0, ...})

- `FUN_002bc94c(mgr, id, slot)` returns -1 in four cases: slot >= 6, no heap (`mgr+0x14+4*slot`), or
  `FUN_001332d4(..., id, 0xffffffff)` (already fully loaded). Otherwise it reads the heap level and
  calls `FUN_00321a80(mgr+0x2c+slot*0x18, heap, id)`. **That call is ignored while the record is in
  state 1/2** (queued/loading). Worker `FUN_002fe1b4` sets state 2, then
  `FUN_0012c0e8(dataMgr, id, 0xffffffff, 0x20000, heap)`. On failure it sets state 4 and rolls the
  heap back (`FUN_0013b6e0(heap, level)`). On success it sets state 3 and `FUN_0012b3dc(heap)`
  saves a new heap state.
  => **One request per slot at a time, but any number of requests one after another.** Each success
  stacks a heap state. The record only remembers the last id. A failed request (out of memory) is
  harmless: rolled back, state 4.
- Group loads register every embedded file with the data manager vt+8 (SetFileAddress), with no
  "already loaded" check (`FUN_001371c0`: `(code removed)`).
  Destroying or rolling back a heap runs the block disposal callbacks (`FUN_0013ecd8` loop over
  `(code removed)`). That those callbacks are nw::snd's InvalidateData, nulling the addresses, is inferred.
- **Slot 1 (0x26c00 = 155 KB) is a shared scratch slot. Do not put more there.** `FUN_001d69d8`
  does `FUN_00135010(mgr, 0, 1)` (reset to empty) before its own `FUN_002bc94c(.., 1)`, and
  `FUN_001d7ba8` / `FUN_0012ebf4` restore slot 1 to a saved level. Its free space cannot be known
  statically, and it cannot hold group 5 anyway.
- **Slot 3 (ours, 0x108000)** holds group 0x6000006 (CGRP 0xFC8D4). That leaves 0xB72C ≈ 46 KB minus
  a few hundred bytes of heap overhead. This fits the dharma extras (bank 1592 + WAR 2507 ≈ 15 KB) but
  not group 5 (0xDCC2C).
- Slot 2 is **not** free for us. `FUN_001db118` (the TV-program loader, caller `FUN_00343ae8`
  "NextTV") takes slot 2 if it has level 0, else slot 3 if level 0. With slot 2 heapless and slot 3
  full in town, TV programs already cannot load in town (side finding, not asked).
- Slot 4: the stock outdoor secondary group 0x6000011 is requested into it at 0x6b24ec, and the stock
  scene-exit destroy loop runs only `if (FUN_0071d314(mgr,4) != 0)` (`FUN_006b27a0`). Making a slot-4
  heap in town would make the stock town exit destroy slots 2-4. That could be good (clean teardown),
  but it changes stock behaviour. Not recommended without a live test.
- `FUN_002bcaa0(mgr,1)` (house set-up) **skips slots that already have a heap**. So an enlarged
  slot 3 survives into a house unchanged and is destroyed on the house exit (`FUN_002bcb10` loop), as
  observed with the gyroid slot.

## 5. The fix (recipe)

Smallest stock-loadable set: **group 0x6000005**. It needs heap 0xDCC2C plus about 0x100 more. Load it
into slot 3 after group 0x6000006, and optionally move the dharma request 0x1000834 to the end of
slot 3 too. After group 5 that request only adds bank 1592 + WAR 2507, about 15 KB, because seq 626
is already present. Slot 3 size: 0xFC8D4 + 0xDCC2C + 0x3A60 + about 0x100 overhead = 0x1DD000 → use
**GY_SIZE 0x1F0000** (1.94 MB, about 76 KB margin). SoundExtStageHeap (0x140000) can never hold that,
so the parent is StageHeap (the existing fallback). Fall back to 0x108000 (gyroids only) if StageHeap
lacks room.

Pseudo-C for `blob/layer1.c` (replaces gyroid_tick's cases 0-2; case 3 unchanged):
```c
enum { GY_SLOT = 3, GY_SIZE_FULL = 0x1F0000, GY_SIZE_MIN = 0x108000 };
static const u32 s3_list[] = { 0x6000006,   /* gyroid songs (as now) */
                               0x6000005,   /* house main group: bank 0x30000B0 + WAR 0x5000005 = move/rotate sounds,
                                               seq 629, and the group-5-only furniture sounds */
                               0x1000834 }; /* dharma bank/WAR (optional: lets the slot-1 load in the frame hook go) */
static int s3_i;
#define SLOT_BUSY(s) FN(0x71d2e4, int, void *, int)(SDM, (s))
#define SLOT_LOAD(id, s) FN(0x2bc94c, int, void *, u32, int)(SDM, (id), (s))

case 0:
    if (++gy_timer < 90) break;
    if (!SLOTH(GY_SLOT)) {
        void *par = *(void **)0x952c98;                         /* SoundExtStageHeap */
        u32 size = GY_SIZE_FULL;
        if (heap_room(par) < size + 0x40) par = *(void **)0x952c3c;          /* StageHeap */
        if (heap_room(par) < size + 0x40) size = GY_SIZE_MIN;               /* gyroids only */
        if (heap_room(par) < size + 0x40) { gy_step = 9; break; }
        void *h = FN(0x2fd108, void *, u32, void *, u32)(0x30, par, 0x20);
        SLOTH(GY_SLOT) = FN(0x12c048, void *, void *, u32, void *)(h, size, par);
        if (!SLOTH(GY_SLOT)) { gy_step = 9; break; }
        SLOT_STATE(GY_SLOT) = 0;
    }
    s3_i = 0; gy_step = 1; gy_timer = 0;
    break;
case 1:                                       /* next request, one at a time */
    if (s3_i >= 3) { gy_step = 3; gy_timer = 0; break; }
    if (SLOT_BUSY(GY_SLOT)) break;
    if (SLOT_LOAD(s3_list[s3_i], GY_SLOT) == -1) { s3_i++; break; }   /* already loaded / no heap: skip */
    gy_step = 2; gy_timer = 0;
    break;
case 2:
    if (!SLOTH(GY_SLOT)) { gy_step = 0; break; }
    if (SLOT_STATE(GY_SLOT) == 3 && SLOT_ID(GY_SLOT) == s3_list[s3_i]) { s3_i++; gy_step = 1; }
    else if (SLOT_STATE(GY_SLOT) == 4) { s3_i++; gy_step = 1; }      /* failed (heap too small): rolled back, go on */
    else if (++gy_timer > 900) gy_step = 9;
    break;
case 3: /* unchanged: restart waiting gyroids every 30 frames (needs only group 6, loaded first) */
```
No main-exe patch is needed for the sounds themselves: `FUN_002d2684`'s test already passes, and the
bank/WAR just have to be present when the sequence starts. Cave cost is zero; the change is blob C only.
Optional cleanup: drop the 0x1000834 slot-1 request from the frame hook (main cave). Today it can
re-load 626 into the shared slot 1 on every town visit after a house visit nulled 626 (inferred).

Not recommended: a home-made mini bank + WAR, about 55 KB instead of 904 KB. It would mean rebuilding
a CWAR of waves 40-48 (keeping indices), shipping it in romfs, reading it with `FUN_00125b38`, and
registering files 1529/2245 through the data manager's vt+8 (SetFileAddress) by hand. That is far more
code and risk for 0.85 MB of memory the user does not need.

## 6. Differences outdoors (table)

| what | where | effect | confidence |
|---|---|---|---|
| Bank 0x30000B0 / WAR 0x5000005 not loaded in town | BCSAR: files 1529/2245 only in group 5. Town groups 0/1/0x11 (`FUN_006b2298`, table 0x8896e8) + our 0x1000834 + 0x6000006 | push/pull scrape and rotate spin silent (SLIDE_* 0x10007d1-d9, ROTATE 0x10007da, ROTATE_180 0x1000965) | high for the data; medium for "sequence plays with no bank = silent" (nw::snd not traced) |
| SLIDE_BIG / SLIDE_SNOW (seq 629, bank 0x300019C) not loaded | group 5 only; ModuleFtr literal 0x1000964 at Ftr+0x69ac | big-furniture slide silent | high (data) / low (which class uses it) |
| Drag selection | `FUN_006c6714` -> 0x95d324[attr]; town attrs 0x14/0x16/0x11/0x15 all mapped | none — selects SOIL/SAND/STONE correctly | high for tables; medium-high for the town attribute set (grd_jmp.bin layout inferred) |
| TV programs in town | `FUN_001db118` needs slot 2 or 3 at level 0 | TV furniture without programme sound in town (side finding) | medium |

## 7. Open questions / live tests (read-only RPC)

1. Before the change, confirm the cause: in town, `mgr = *(0x94cd20)`, slot 1 record
   (+0x2c+0x18+0xc) = 3 with id 0x1000834 (626 present). The rotate stays silent, which matches the
   missing bank.
2. After the change: slot-3 record id 0x1000834 (or 0x6000005 if the dharma request skipped) state 3.
   `SLOTH(3)` heap size `*(h+0x20)` = 0x1F0000. StageHeap free before/after (`vt+0x3c`). Then push on
   grass (SOIL), on the beach (SAND), and rotate.
3. Teardown: town → house → town → shop → town and save/quit. Slot 3 must be recreated each visit,
   with no crash and dharma/gyroid sounds still working. The StageHeap-parent risk from
   outdoor_hats_gyroids open question 3 grows with the larger heap.
4. The 4 files shared with group 1 (door melodies 1202/1203, banks 0x3000083/0x3000312) get their
   address moved into slot 3. If slot 3 is ever destroyed while group 1 stays loaded (only possible via
   the stock 2-4 loop, which needs a slot-4 heap), those sounds go missing until the next group-1 load.
   Check the door melody once after a house visit.
