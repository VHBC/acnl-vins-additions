# outdoor_hats_gyroids — hat lost after town reload; gyroids never sing/dance in town

All addresses USA Welcome amiibo. ModuleFtr addresses are the OLD dump base (Ftr @0xb99000); the
mod shifts modules by +0x40000 at run time (irrelevant here, all proposed patches are in the main exe).
"RAW" = read in capstone disassembly this session (`tools/xr.py`, `work/findings/scratch_v12_onoff/md.py`
for the module). Scratch: `work/findings/scratch_outdoor_hats_gyroids/` (BCSAR scripts).

## 1. Summary

- **Hat (cause verified RAW, not live-tested).** The hat class (profile 0xD2, kind 0x1f, vt 0xbbdecc)
  draws the HAT model only while the actor's on/off byte `+0x7a3` is 1 (its vt+0xcc, 0xb9bbf8). The
  mannequin head is the main model and is always drawn. `+0x7a3` comes from the item default for
  placement modes 1/2/3 (hats: Item.bin +0x1d bit0 = 0 -> ON), but for mode 0 (the town-load scan)
  from the per-room on/off bitmap `FUN_00582b1c` — and the town has no bitmap (`FUN_005826e8(0)` = 0),
  so it reads 0 -> hat not submitted for drawing. Indoors the bitmap holds 1 for the tile.
  No resource preloading, room-id or flag-8 test is involved: the hat model is created in both modes.
- Same root cause, same fix, also affects: clothes on mannequins (0xCD, draw/texture-link gated by
  `+0x7a3` at 0xb9b658 / 0xb9baa0 — inferred to show a bare mannequin after reload), lamps (start
  unlit after reload, already known), and gyroids (start silent after reload).
- **Gyroid (three causes).** (G1) sound data: gyroid sequences (sound ids 0x1000A96..0x1000B18,
  seq files 672-802, banks 1915-2045) and the wave archive their banks use (WAR 0x5000006 = file 2246,
  790 KB) exist ONLY in sound groups 6/0xC/0xE (house secondary groups); the town loads 0/1/0x11.
  `SoundObjHaniwa` start (0x277a4c `FUN_0071d2d4(...,-1)`) fails -> no sound, and since the dance is
  driven by the playing sound (`vt+0x88` beat count), no animation either; the actor sits in state 1
  forever. (G2) the A-tap toggle goes through `FUN_0017d2ac`, which has its own flag-8 gate at
  **0x17d2e0** (not covered by patch X). (G3) after a town reload the initial state is OFF (same
  `+0x7a3`/bitmap issue as hats). Patch Q (0x693504) is load-bearing for gyroids (see 2.2) — keep it.

## 2. How it works indoors

### 2.1 Hat on a head stand — class 0xD2 (RAW)

Factory 0x7eae48: size 0x950, base ctor 0x57742c, sub-object at actor+0x838 (a resource holder, same
type as the base holder at +0x1c0; its file pointer at +0x840) and a model wrapper at +0x940 (nw model
at +0x944). Vtable 0xbbdecc (offsets = real vtable offsets):

| slot | fn | what |
|---|---|---|
| +0x98 | 0xb9bd7c | set state (table 0xbbc4d4: 0 -> 0xb9be58 ON, 1 -> 0xb9be04 OFF) |
| +0xac | 0xb9bee4 | create hat model + link mannequin (below) |
| +0xb0 | 0xb9be90 | find joint "set" in the main model -> +0x94c |
| +0xb8 | 0xb9bd18 | update (table 0xbbc4e4) |
| +0xc4 | 0xb9bde0 | destroy +0x940 model and +0x838 holder |
| +0xcc | 0xb9bbf8 | **draw submit** (called from base draw `FUN_005755cc` vt+0x30) |
| +0xd0 | 0xb9bcc4 | hat matrix = joint "set" of the main model |
| +0xd8 | 0xb9bcb4 | main-model resource = model 0 of the +0x838 holder's file (the mannequin) |
| +0xe8 / +0xec | 0xb9bd0c / 0xb9be84 | load the mannequin file, mode != 0 (sync) / mode 0 (async) |

- The furniture bank resource of a hat item (`*(actor+0x1c8)`, loaded by ftr::ResLoader exactly as for
  any furniture) holds the HAT. The mannequin comes from `Ftr/Mannequin/mq_%s.bcres`, name built by Ftr
  0xbb3214 from Item.bin category +0xf: hats (cat 0x29) -> `mq_stndA` (room 0x3e -> `stndA_grc`,
  0x40 -> `stndA_kte`). Base loader `FUN_0056e6c4` (vt+0x84): mode != 0 -> vt+0xe8 -> 0xbae8f0 ->
  `FUN_004ee55c` (`FUN_0056a780(...,0,0)`, sync); mode 0 -> vt+0xec -> 0xbae824 -> `FUN_00317a50`
  (`FUN_0056a780(...,1,*(0x975c30+8))`, async). Same file either way; this is why the head shows.
- vt+0xac 0xb9bee4 (called from `FUN_0056e24c` line `(code removed)`), RAW:
  ```
  0xb9bef0 bl 0x570db8            ; recompute +0x7a2/+0x7a3 (mode 0 -> bitmap FUN_00582b1c)
  0xb9befc bl 0xbae93c(actor+0x1c8, 0)  ; model 0 of the hat file
  0xb9bf40 bl 0x4f11c0(actor+0x940, model, heap, heap, ...)   ; hat model created ALWAYS
  0xb9bf88 bl 0x750090 (= +0x7a3) ; beq 0xb9c008
     on : 0x317a88(holder838, heap, actor+0x1c0, 1) ... vt+0x98(0)   ; link mannequin to hat file, ON
     off: 0x317a88(holder838, heap, 0, 1) ...          vt+0x98(1)   ; OFF
  ```
- vt+0xcc 0xb9bbf8 (every frame from `FUN_005755cc`), decompiled:
(decompiled excerpt removed)
  `FUN_004ee364(wrapper, i)` = `model->vt[0x10](model, *(0x9c90c4 + 4*i))`; 0x9c90c4 is a table of 3
  render queues that `FUN_004f2a18` flushes every frame (`bl 0x49a0e4` x3) — i.e. "enqueue for drawing
  this frame". Not calling it = model not drawn.

### 2.2 Where +0x7a3 comes from (RAW)

`FUN_0056ea04` (create) and `FUN_00570db8` (called by hat/clothes/0xb9abf8 classes) both do:
mode 1/2/3 -> `!FUN_007485a8(rec)` = `!(rec[0x1d] & 1)`; mode 4 -> 0; **mode 0 -> FUN_00582b1c(x, y,
layer, room)** at **0x56ed6c** (actor in r4) / **0x570e68** (actor in r5):
(decompiled excerpt removed)
`FUN_005826e8(room)`: flags 0x80/0x2000 -> house save record +0x22; rooms 0xa1/0xa2, flag 0x40, 0x4000,
0x400000, rooms 0x25/0x55/0x46/0x2b/0x3e/0x3f/0x40/0x42/0x67, flag-0x100000 rooms; else **0** (town).
The town-load scan `FUN_0068fbf0` spawns with mode byte `(code removed)` (RAW decompile) -> mode 0.
Item.bin: all 300 kind-0x1f (hats/accessories), 1451 kind-0x1e (clothes) and 131 kind-0x1c (gyroids)
records have +0x1d bit0 = 0, i.e. default ON (script over `work/romfs/Item/Param/Item.bin`).

### 2.3 Gyroid — class 0xCB (RAW)

Vtable 0xbbe3f4: +0x50 event 0xb9d1dc (talk sub-machine +0x86c, not on the sing path), +0x98 set
state 0xb9c660 (table 0xbbc334), +0xb0 setup 0xb9d128 (anim controller at +0x838 on the main model),
**+0xb4 0xb9ce60** (creates its own audio object instead of the base `FUN_00574cfc`), +0xb8 update
0xb9c4b4 (table 0xbbc354), +0xdc 0xb9c6c4 (per-frame audio position/tempo -> +0x850).

| state +0x834 | enter | update | meaning |
|---|---|---|---|
| 0 | 0xb9c7e8: bytes 0, `audio->vt[0x84]` stop, idle pose | 0xb9c558: on tap -> `FUN_004e9278(room,pos,layer,1,+0x85a)` | off |
| 1 | 0xb9ca40: bytes 1, +0x858=-1, if `+0x300 && (FUN_006934a0() \|\| room==0x46) && mode!=2` -> `audio->vt[0x80]` start | 0xb9c960: `+0x858 = audio->vt[0x88]()`; >0 -> state 2, ==0 -> state 3, <0 -> stay | waiting for the song's beat |
| 2 | 0xb9d0a8: skeletal anim 0 of own file from frame +0x858 | 0xb9cdc4: count down, 0 -> state 3 | dancing |
| 3 | 0xb9c5b0 | 0xb9c418: on tap -> `FUN_004e9278(...)` | singing; tap turns off |

- Audio object (vt+0xb4 0xb9ce60): `FUN_00324934(FUN_00751514(actor), 3)` -> factory table 0x845304[3]
  = 0x24fb48 -> **AudioObjHaniwa** (vt 0x8eea28, inner SoundObjHaniwa vt 0x8ef798 at +8). Init vt+0xc
  -> `FUN_00276c98`: sound id `+0x74 = gyroidIndex + 0x1000A96` (index = `FUN_002ffad8(item)`, < 0x83).
  Then `if (FUN_006934a0() && mode != 2) audio->vt[0x74]()` = 0x277234: register with
  **SoundHaniwaMgr** `*(0x94cff4)` (`FUN_002767bc`). Initial state: room 0x2b / flag 0x800000 -> 0;
  else (mode != 2) flag 0x40 or `FUN_005b4954` with the "max singing" limit -> 0; else
  **`+0x7a3 ? state 1 : state 0`** (0xb9d04c `bl 0x750090`).
- SoundHaniwaMgr is created by `FUN_00321cd4` (`FUN_0027646c(StageHeap)`, mode 0 = follow the room
  stereo player) via `FUN_0058d220`, which the BsFtrMgr setup `FUN_0068fbf0` calls first thing
  (`0x68fbf8 bl 0x6934a0 ; beq ; bl 0x58d248 ; bl 0x58d220`). With patch Q (0x693504 -> FLAG8OR4)
  `FUN_006934a0` is true in village rooms, so the manager exists in town and gyroids register. The
  three gyroid `FUN_006934a0` gates (0xb9c6e0, 0xb9ca6c, 0xb9cea8) also pass because of Q.
- Start, `SoundObjHaniwa` vt+0x80 = 0x277938 (RAW): registers if needed (then needs mgr+0x10 == 1);
  skips if the id already plays; then
  ```
  0x277a3c ldr r0,=0x94cd20 ; mvn r2,#0 ; mov r1,r3(id) ; ldr r0,[r0] ; bl 0x71d2d4   ; data loaded? (all parts)
  0x277a50 cmp r0,#0 ; beq 0x277ab4                                                    ; <<< not loaded -> return
  0x277a6c blx [vt+0x2c](obj, id) ; ... str #1,[r4,#0x80]                               ; playing
  ```
  `vt+0x88` = 0x277720 returns -1 while the id is not playing, else frames to the next beat from the
  manager (`FUN_0071904c`/`FUN_0071902c`). Start is attempted only once, in enter-1.
- Toggle (A tap): `FUN_00573aac` flips +0x7a3 (v12_onoff 2.2, works in town). State-0/3 update ->
  `FUN_004e9278(room, pos, layer, 1, +0x85a)` (RAW 0x4e9338: not online -> `bl 0x17d2ac`) ->
  `FUN_0017d2ac(room, x, y, layer)`:
  ```
  0x17d2cc bl 0x2f74c8 ; cmp r4,r0 ; bne out
  0x17d2dc mov r0,#8 ; 0x17d2e0 bl 0x2f74e0 ; cmp r0,#0 ; beq out        ; <<< flag-8 gate (NOT patched)
  0x17d2fc bl 0x4e9a28(0x9c7ad4, x, y, layer) ; actor at tile
  off -> count ON gyroids FUN_004e1174(FUN_00572800 /*profile==*(u16*)0x8870a6=0xCB*/, 1) vs
         FUN_005838a0() (= *(*(0x94d080)+0xc48)+0x30); over the limit -> FUN_004e7e38(random ON one, 0)
         then FUN_004e8d5c(x,y,layer,1,1) -> vt+0x98(1)
  on  -> FUN_004e8d5c(x,y,layer,0,0) -> vt+0x98(0)
  ```
  `FUN_004e7e38` (0x4e7e98) and `FUN_004e8d5c` (0x4e8d98) are already patch-X sites.

### 2.4 Gyroid sound data (BCSAR, parsed from the ROM; scripts in the scratch dir)

- Sounds 0x1000A96..0x1000B18 (131) -> seq files 672..802, banks 0x3000232.. (files 1915..2045). Each
  seq+bank pair is 1.2-4.8 KB (all 131: 0x38198 = 229 KB). INFO lists no wave archive for these banks,
  but every gyroid CBNK (checked 1915, 1916, 2045) references **WAR 0x5000006** (file 2246, 0xC1240 =
  790 KB, not individually loadable). So loading only the sound ids would load seq+bank and pass the
  "loaded" test while the notes have no waves.
- Groups containing them (seq, bank and file 2246): **0x6000006** (house secondary, 0xFC8D4 = 1.0 MB
  total, 289 files), 0x600000C, 0x600000E. Not in 0/1/0x11 (town). The dharma fix's group 5/626 issue
  is the same mechanism.
- Sound-slot heaps (table 0x8391f8): slot 0 0x6000, **slot 1 0x26c00 (155 KB, now also holds file 626)**,
  slots 2/3 0x20000 each, slot 4 = rest of SoundExtStageHeap; slots 2-4 are created by `FUN_002bcaa0`
  from `*(0x952c98)` = **SoundExtStageHeap** (`FUN_0010c4b8`, 0x140000, created for town too by
  `FUN_006118bc` — flag 0x200016 path), destroyed at scene exit by `FUN_002bcb10` (0x6b28b4).
  Project live note: in town only slots 0, 1, 5 had heaps. So WAR 6 does not fit slot 1; it needs a
  slot heap of ~1 MB.
- `FUN_002bc94c(mgr, id, slot)`: -1 if slot >= 6, no heap, or already loaded; else saves the heap level
  and `FUN_00321a80` queues the request in record mgr+0x2c+slot*0x18 — **ignored if that record is
  already busy** (state 1/2), so one request per slot at a time (`FUN_0071d2e4(mgr, slot)` = busy).

## 3. Differences outdoors

| what | where (address, condition) | effect | confidence |
|---|---|---|---|
| Hat not drawn after reload | 0xb9bbf8 `(code removed)` with +0x7a3 = `FUN_00582b1c` = 0 for mode 0 in room 0 (0x56ed6c / 0x570e68) | only the mannequin head after re-entering town | high (RAW end to end; matches the live symptom) |
| Clothes mannequin bare after reload | 0xCD vt+0xcc 0xb9b640 (`FUN_00751950==0xb && !+0x7a3` -> no draw) and vt+0xac 0xb9ba58 (0xb9baa0: texture link only when +0x7a3) | displayed clothes probably lose the garment after reload (not reported yet) | medium (code read, not traced to pixels) |
| Gyroid silent + still | 0x277a4c `FUN_0071d2d4(id,-1)` false: seq/bank/WAR 6 only in groups 6/0xC/0xE | no sound, no dance, stuck in state 1 after Display | high for the data mechanism; medium that nothing else mutes it |
| Gyroid tap does nothing | 0x17d2e0 `bl 0x2f74e0` (mask 8) in `FUN_0017d2ac` | cannot switch a gyroid on/off | high |
| Gyroid starts OFF after reload | 0xb9d04c (`+0x7a3 ? 1 : 0`), +0x7a3 from the missing bitmap | silent after reload even once sound works | high |
| Gyroid depends on patch Q | `FUN_006934a0` at 0xb9cea8/0xb9ca6c/0xb9c6e0 and haniwa-mgr creation 0x68fbf8 | if Q at 0x693504 is ever reverted (ftr_types suggested it), gyroids stop registering | high |

Not different / not involved: no flag-8 or player+0x174 test in the hat or gyroid classes on these
paths; mannequin file loads in town (room tests only 0x3e/0x40); ItemIndoor.bin is not used here.

## 4. What a fix would take

### Fix 1 — on/off default for mode-0 spawns in village rooms (hats, clothes, lamps, gyroids)
Hook both `bl 0x582b1c`: **0x56ed6c** (actor r4) and **0x570e68** (actor r5). Expected words:
`bl 0x582b1c` at both (verified). Two blob JT slots + C:
```
ONOFF_A:  push {r4, lr} ; sub sp,sp,#8 ; str r4,[sp] ; bl c_onoff ; add sp,sp,#8 ; pop {r4, pc}
ONOFF_B:  push {r5, lr} ; sub sp,sp,#8 ; str r5,[sp] ; bl c_onoff ; add sp,sp,#8 ; pop {r5, pc}

u32 c_onoff(u32 x, u32 y, u32 layer, u32 room, u8 *actor) {
    if (FN(0x5826e8, void *, u32)(room) == 0 && FN(0x2f74e0, int, u32, u32)(0x20, room)) {
        u8 *rec = *(u8 **)(actor + 0x5f0);            /* Item.bin record */
        return rec ? !(rec[0x1d] & 1) : 1;           /* same as Display (mode 1) */
    }
    return FN(0x582b1c, u32, u32, u32, u32, u32)(x, y, layer, room);
}
```
r0-r3 are untouched before the call at both sites; only r0 is used afterwards (`mov r5,r0` /
`mov r4,r0`). Result: after reload every piece looks as it did right after Display (hat on, lamp lit,
gyroid singing). Optional real persistence: keep a 64x80-bit town on/off map in the blob's save area
(the L1 region) and write it where the apply chain changes state (vt+0x98 via `FUN_004e8d5c`); not
traced here.

### Fix 2 — gyroid tap gate (1 word, no cave)
`0x17d2e0`: `bl 0x2f74e0` -> `bl FLAG8OR4` (r0 = 8, r1 = room at the site, as the cave expects).

### Fix 3 — load the gyroid sound data in village rooms (C, in the blob tick `hook_player_exec`)
Once per BsFtrMgr instance in village (like the dharma loader):
```
#define SDM   (*(u8 **)0x94cd20)                       /* SoundDataLoadMgr */
#define SLOTH(s) (*(void **)(SDM + 0x14 + 4*(s)))
enum { GY_SLOT = 3, GY_GROUP = 0x6000006, GY_SIZE = 0x108000 };
step 0: if (SLOTH(GY_SLOT) == 0) {
            void *par = *(void **)0x952c98;            /* SoundExtStageHeap (what stock uses) */
            if (!par || heap_max(par, 0x20) < GY_SIZE + 0x40) par = *(void **)0x952c3c;  /* StageHeap */
            void *h = FN(0x2fd108, void *, u32, void *, u32)(0x30, par, 0x20);
            SLOTH(GY_SLOT) = FN(0x12c048, void *, void *, u32, void *)(h, GY_SIZE, par);
        }
        /* heap_max(h,a) = (*(int(**)(void*,int))(*(u32*)h + 0x40))(h, a) as in FUN_0012c048 */
step 1: if (!FN(0x71d2e4, int, void *, int)(SDM, GY_SLOT))      /* slot record idle */
            FN(0x2bc94c, int, void *, u32, int)(SDM, GY_GROUP, GY_SLOT), step = 2;
step 2: wait until record state *(u8*)(SDM + 0x2c + GY_SLOT*0x18 + 0xc) == 3, then step 3
step 3: restart gyroids stuck without sound (one shot):
        for i < FN(0x5b42fc,u32,u32)(room): a = ((u8**)0x9c7a14)[i];
            if (a && *(u16*)(a+0xc) == 0xCB && a[0x834] == 1 && *(s16*)(a+0x858) < 0 && *(u32*)(a+0x300))
                (*(int(**)(void*,int,int,int))(*(u32*)a + 0x98))(a, 1, -1, -1);   /* re-enter state 1 */
```
Slot 3 keeps slot 2 for `FUN_001db118` (it takes 2 when free). If stock created slot 3 (128 KB) and it is
empty (`FUN_00138c2c(SDM,3) == 0`), destroy it the way `FUN_002bcb10` does (`FUN_004d4950(h);
h->vt[1](h)`) and recreate it at GY_SIZE. Memory: ~1.03 MB. Cheaper variant: load only WAR 0x5000006 +
the ids of the gyroids present (sequential requests, one at a time): 0xC1240 + ~5 KB each.

## 5. Open questions / live tests (read-only RPC)

1. Hat: in town after reload read hat actor +0x7a3 (expect 0) and +0x944 (expect non-null); with fix 1,
   +0x7a3 = 1 and the hat shows.
2. Town sound slots: `*(0x952c98)` (SoundExtStageHeap) and its free size, `*(SDM+0x14..+0x28)`, and slot
   records — decides parent heap and slot for fix 3 (static says SoundExtStageHeap exists in town;
   the earlier live note says slots 2-4 had no heaps).
3. Teardown order: with a StageHeap parent, leave town and come back several times — `FUN_002bcb10`
   must run before StageHeap is reset (not settled statically).
4. Gyroid after fix 3: `*(0x94cff4)` non-null, `FUN_0071d2d4(SDM, 0x1000A96+idx, -1)` true, actor +0x834
   cycling 1 -> 2 -> 3, +0x858 >= 0.
5. Not analysed: the gyroid talk sub-machine (+0x86c, SYS_Player msg 0x87, spawns item +0x874); class
   0xB9ABF8's owner (third `FUN_00570db8` caller, likely shoes/socks mannequin).
