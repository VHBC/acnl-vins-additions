# v12_onoff — why the exotic lamp does not change and the dharma is silent in town (v1.1)

All addresses USA Welcome amiibo. Module addresses are for the dumps (Ftr @0xb99000, Indoor @0xb08000).
"RAW" = read in capstone disassembly of code.bin / the module dumps in this session.
Scratch: `work/findings/scratch_v12_onoff/` (`md.py` module disassembler, `scan.py`, `gates.py`,
`own.py`, `bcsar.py`/`bcsar2.py` sound-archive parser, `groups.pkl`).

## 1. Summary

- The two symptoms have **two different causes, neither is the 4e8344 chain** that v1.1 widened.
- **Lamp (visual).** Exotic lamp = item 0x29E6, kind 1, class 0xBC (generic). Its lit/unlit look is NOT
  done by the class: it is the base-class "light" feature (Item.bin +0x1b bits 4-5 = 2) that fades the
  emission of the model material `lp_m` / `lp_m_f` / `lp_m_b` through a small object at actor+0x768.
  The per-frame driver `FUN_00570544` only follows the on/off byte when `FUN_00693410()` is true, and
  that predicate is "room flag 0x80 / 0x4000 / 0x2000, or flag 0x40 with a house bit" — false in town
  (flags 0x26). So the material keeps the state it got at spawn (Display = lit, after reload = unlit).
- **Dharma (sound).** Dharma = items 0x2B84-0x2B86, kind 9, class 0xC2. Its touch sounds are sequence
  sounds 0x1000834 / 0x1000835 (0x2B85) in sound file 626 of `GardenSound.bcsar`. File 626 exists only
  in sound groups 5, 7, 9, 0x10 (house / shop room groups). The town loads group 1 (+ 0x11, + base
  group 0). `SoundObjFurniture::start` (`FUN_002d2684`) first asks "is the sequence data loaded"
  (`FUN_0071d2d4(id, 1)`) and returns 0 if not -> nothing is played. No room flag is involved.
- Sounds stored in the always-loaded group 0 are NOT affected: e.g. the exotic lamp's click
  (0x100095E/F), the exotic bed, the placement thud 0x1000950 (all file 628). Of the furniture items
  with an "on" sound, 267 use file 628 (should already be audible in town), 429 use file 626 (silent),
  88 use files that exist only in house group 5 (silent), 22 use stand-alone files (not traced).
- Predicted (not live-tested): the dharma already wobbles in v1.1; the exotic lamp already clicks.
  If the lamp does NOT click, the on/off chain is still broken somewhere and section 5 test 1 applies.
- Side findings: `ItemIndoor.bin` is not loaded in town (actor+0x5f4 = NULL for every town actor);
  the two flag-8 thunks at 0x56ee94 / 0x570ff8 go to ModuleFtr (not ModuleIndoor) and only maintain the
  touch-screen editor table — unrelated to on/off and sound.

## 2. How it works indoors

### 2.1 The two items (A)

Item.bin record = 0x1E bytes, index = id - 0x2000 (RAW dump of the records):

| item | kind (+0x11) | profile / vtable | sound type (u16 +8) | light type (+0x1b>>4 &3) | default (+0x1d bit0) |
|---|---|---|---|---|---|
| 0x29E6 exotic lamp | 1 | 0xBC, vt 0xbc4764 (ModuleFtr) | 0x123 -> 0x100095E on / 0x100095F off | 2 | 0 -> starts ON |
| 0x2B84/85/86 dharmas | 9 | 0xC2, vt 0xbc4210 (ModuleFtr) | 0x94/0x95/0x96 -> 0x1000832..37 | 0 | 1 -> starts OFF |

(0x29E6 is the only item of the exotic series 0x29DF-0x29E9 with a light type; 97 furniture items have
one: 76 x kind 1, 13 x kind 0x3d, 4 x kind 2, 3 x kind 1 type 1, 1 x kind 6.)
Sound table: `0x83bec0 + type*0x10` = {on id, off id, loop id, flags} (RAW, read by `FUN_002d1f40`).

Class 0xBC (RAW): vt+0xb8 update `0xbb7370` (state byte +0x834, table 0xbbc054 = {0xbb72ac off, 0xbb7208
on}); vt+0x98 set-state `0xbb7434` (-> base `FUN_00573214`, table 0xbbc044 = {0xbb7410 enter-off,
0xbb734c enter-on}); vt+0xb0 setup `0xbb7700`; vt+0x9c `0xbb8140`; vt+0xbc `0xbb4a04` (return 1).
```
0xbb72ac: bl thunk 0x751224 ; beq out ; (actor,1,-1,-1,0,0,1) -> bl thunk 0x4e8344
0xbb734c: FUN_00577410(actor,1,0) ; FUN_00571ea4(actor)          ; enter ON  = bytes + sound "on"
0xbb7410: FUN_00577410(actor,0,0) ; FUN_005724ec(actor)          ; enter OFF = bytes + sound "off"
```
So for a kind-1 item the class does nothing visual at all.

Class 0xC2 (RAW): 4 states at +0x834: 1 idle-off, 2 switching on, 3 idle-on, 0 switching off.
vt+0xb8 `0xbb6944` (table 0xbbc154 = {0xbb6a34, 0xbb6808, 0xbb68f0, 0xbb6790}); vt+0x98 `0xbb6b54`
(table 0xbbc134 = {0xbb6bb8, 0xbb6990, 0xbb6a88, 0xbb6880}); vt+0xb0 `0xbb6cc8`; vt+0x10c `0xbb6a00`
(`FUN_004e8344(actor,2,-1,-1,0,0,1)`), vt+0x110 `0xbb6b24` (`...,0,...`), vt+0x114 `0xbb8108` (return 0).
```
0xbb6808 (idle-off): if FUN_00751224 -> vt+0x10c ; elif FUN_00751500 && timer(+0x838) -> vt+0x98(2)
0xbb6a88 (enter 2):  FUN_00577410(actor,1,0) ; vt+0x114==0 -> FUN_00571ea4 (sound "on") ; FUN_00572a20(anim slot 0x1f)
0xbb68f0 (update 2): FUN_005707f0(actor,0x1f,-10.0) anim finished -> vt+0x98(3)
0xbb6cc8 (setup):    +0x7a3 && !flag 0x1000 -> vt+0x98(3) else vt+0x98(1)
```
The wobble is the animation started in enter-2 / enter-0; the sound is `FUN_00571ea4` / `FUN_005724ec`.

### 2.2 Trigger (B) — RAW, no difference found for town

Player state 0x62 update `0xb59354`: with player+0x171 bit5 set it calls (short press / release)
`FUN_00762e5c` (r6 = player+0x8c7 bit0 = 0 in town; the `FUN_0076433c` alternative is only taken when
that bit is 1) -> `FUN_004e13d0(0x9c8fd4)` -> `FUN_00573aac(actor)`:
```
0x573aac: ldrb r1,[r0,#0x7a4] ; cmp r1,#0 ; movne r0,#0 ; bne ret
0x573abc: ldrb r2,[r0,#0x7a5] ; ... strb (1 & ~[+0x7a3]),[r0,#0x7a3]
```
- +0x7a5 is set in `FUN_0056ea04` with no room test: `0x56ee5c cmp mode,#2 ; strbne #1 / strbeq #0`.
  Mode 1 -> 1. (`FUN_0056eed8` clears it again only for light items in rooms with flag 0x40,
  flag 0x20000000 or `FUN_005b4954` (needs flag 0x100000) — none true in town.)
- +0x7a4 is only set in the network branch (0x4e8608) and cleared by every vt+0x98.
- `FUN_004e13d0` needs the manager touch record (`FUN_004e12b4`/`FUN_004e1768`, widened by patch Q) and
  `FUN_00750eb4` (ItemIndoor byte 4 bit 3; record is NULL in town -> 0 -> passes).
- The touch record is written by `FUN_00574e34`, which needs actor+0x5f8 == 2 (`0x574e6c`). Grab works in
  town on Displayed pieces, so they do reach movement state 2 (see 2.3).

### 2.3 Movement state for placement mode 1 (new, RAW)

`FUN_0056e24c` (vt+0x80) picks the first movement state from table 0x83e6d4 by mode (+0x5ec):
mode 0 -> 2, **mode 1 -> 0**, mode 2 -> 10, mode 3 -> 2, mode 4 -> 0. State 0 (`0x571604`) is the
drop-in bounce; it asks the actor's audio object to play 0x1000950 and goes to state 1. State 1
(`0x574030`) waits until that sound has finished and only then goes to state 2:
```
0x574038: ldr r0,[r4,#0x300] ; cmp r0,#0 ; beq 0x574154   ; no audio object -> stays in state 1 forever
```
`FUN_00575d4c` (execute) runs the class update vt+0xb8 only when +0x5f8 is not 0 and not 6; in states
0/6 it calls vt+0xbc and reverts a toggle request (0x575e50-0x575e78). So right after Display (bounce,
about a second) taps are ignored; afterwards a mode-1 actor behaves like a mode-0 one. Not a difference
between town and house, listed because the task asked about mode 1.

### 2.4 Apply chain

`FUN_004e8344` -> `FUN_004e843c` -> `FUN_004e8d5c` -> vt+0x98, all three flag-8 gates are the v1.1
redirect sites; re-read RAW, nothing else room dependent: `FUN_0075127c` (cached anchor +0x75c/+0x760,
else position -> tiles; mode 2/3 only shortcut), `FUN_00751a20` (layer = +0x7b4, >= 2 -> 0),
`FUN_004e9a28` -> `FUN_007457e8` (needs `FUN_005b41e8(room)` < 2 and >= layer: village returns 0) ->
`FUN_004e960c` village mapping, `FUN_001656e8` (returns 1 offline). Note `FUN_004e8344` bypasses the
whole chain and calls vt+0x98 directly when actor+0x7fd (grab state) is neither 0 nor 2 (0x4e8384).

### 2.5 The lamp visual (cause 1) — RAW

Init `FUN_0056eed8` (called from vt+0x80, no flag-8 test): for light type != 0 and mode != 2 it looks up
the material by name and binds it:
```
0x56effc: add r6,pc,#0x188 ; "lp_m"  (then "lp_m_f", "lp_m_b") ; bl 0x73baf8
0x56f0a8: r0 = actor+0x768 ; r1 = model ; r2 = name ; r3 = [+0x7a3] (type 3: forced 1) ; bl 0x5754d0
0x56f0c8: bl 0x693410 ; bne go ; flag 0x40 ? ; beq out        ; room-light registration only
```
`FUN_005754d0` stores the material at obj+0x1c and sets the start value (`FUN_006a996c`), so the object
exists in town. Per frame `FUN_00575d4c` -> `FUN_00570544` (0x575ee0, when mode != 2):
```
0x570564: light type (record+0x1b bits 4-5) == 0 -> skip ; flags(+0x764) bit 9 && mode != 2
0x5705ac: bl 0x693410 ; cmp r0,#0 ; beq 0x5706b0             ; <<< THE GATE
0x5705dc: type 3 -> skip
0x5705e4: r1 = [+0x7a3] ; r2 = 1 ; r3 = (type==1) ; r0 = actor+0x768 ; 0x57061c: bl 0x6a98b0
0x570620: cmp r0,#0 ; beq 0x5706b0                            ; changed?
0x570634: bl 0x768524 (light colour index) ; on: bl 0x1e601c(idx,0,room,1,type1) / off: bl 0x1e6df4(idx,0,room,1)
0x5706b0: bl 0x6a9a80 (interpolate) ; [obj+0x1c] != 0 -> bl 0x4f2c10(material, {1,1,1,value}, 3)
```
`FUN_00693410` (RAW 0x693410-0x693494): true for room flag 0x80, 0x4000, 0x2000, or flag 0x40 with
`*(house+0x44) & 0x20`. Town: false -> `FUN_006a98b0` is never called -> the target emission never
changes; the tail at 0x5706b0 keeps re-applying the spawn value.
`FUN_001e601c` / `FUN_001e6df4` / `FUN_001e6c88` are the ROOM light (counters 0x9ab688[colour], light
environment 0x9b2b68, `FUN_001e6fb8` recompute, save record `FUN_006f9c08(room)` only under flag 0x80).
They must NOT be run in town (unknown effect on the outdoor environment light).

### 2.6 The sound path (C) — RAW

- Audio object: `actor+0x300`, class `AudioObjFurniture` (vt 0x8f2294), inner `SoundObjFurniture`
  (vt 0x8f2ccc) at obj+8. Created in vt+0xb4 `FUN_00574cfc` from the ScStage pool "FtrSoundObject"
  (`scene = *(0x957328)`, pool at scene+0x18, capacity `min(0x889308[room], 0x32)` set at 0x611f44-0x611f5c
  from StageHeap — exists in every room, 38 entries in town). Slot reserved in `FUN_0056ea04`
  (`0x56ee34 bl 0x5b3ec4 ; ... bl 0x2132d0`). No flag-8 test. Only room test: `0x574dc0` flag 0x1000 ->
  `vt+0x34(1)` (mute byte obj+0x81; town has no 0x1000).
- Init `FUN_002c4e2c` -> `FUN_002d1f40(obj, viewPos, soundType, state)`: `[obj+0x7c] = 0x83bec0 + type*0x10`.
  Position = view-space transform (`FUN_001e5894`, matrix `*(0x94edd8)+0x29c`) of actor+0x2e0, which is the
  model-matrix translation (+0x554/+0x564/+0x574) — in town that is the drum-space matrix of patch H,
  i.e. the same space every other outdoor model uses with that camera.
- On/off request: `FUN_00571ea4` (on) / `FUN_005724ec` (off):
  ```
  0x571eac: ldrh r2,[+0x764] bit0 ; ldrb [+0x7a5] != 0 ; ldr r0,[actor,#0x300] != 0 ; -> vt+0x40 (on) / vt+0x44 (off)
  ```
  -> `0x2d2a0c` / `0x2d2008`: id = `[[obj+0x7c]+0]` / `+4`, 0 -> nothing; else `FUN_002d2264(obj,id,0)`:
  returns silently while one of the two handles still plays 0x1000950 / 0x1000952 (placement), or
  `FUN_0071bfa0` (id already queued); then `obj->vt[0x1c](id)` = `FUN_002d2684`:
  ```
  0x2d2754: ldr r0,=0x94cd20 ; mov r2,#1 ; ldr r0,[r0] ; bl 0x71d2d4   ; SoundDataManager "is data loaded", flag 1 = sequence file
  0x2d2764: cmp r0,#0 ; beq return                                     ; <<< not loaded -> no sound
  0x2d2770: bl 0x820938 (start; needs obj+0x18 distance volume > 0)
  ```
- Which groups a scene loads: `FUN_006b2298(mgr, room)` (RAW): main group `0x8896e8[room]` into slot 5,
  secondary into slot 4: main 0x6000029 -> 0x600002A, 0x6000005 -> 0x6000006, 0x600000B -> 0x600000C,
  0x600000D -> 0x600000E, else rooms with flags 0x200016 -> 0x6000011. Room table: rooms 0 / 0x5e / 0x63 /
  0x65 / 0x66 / 0x9c -> 0x6000001; house rooms 3-0x25, 0x56-0x59, 0x81-0x8a, ... -> 0x6000005; shops
  -> 0x6000007; 2 / 0x27-0x29 -> 0x6000009; 0x49-0x55 -> 0x6000010; campground 0x9f/0xa0 -> 0x600002C.
  Group 0 (0x6000000) is loaded once at boot (`FUN_00123224`, 0x1232b4-0x123314).
- BCSAR (parsed from the ROM, INFO + the CGRP file lists): sound 0x1000834 -> seq file 626, bank
  0x30000EF (file 1592, stand-alone), wave archive 0x500010B (file 2507, stand-alone). File 626 is in
  groups 5, 7, 9, 0x10 only. Sound 0x100095E/0x1000950/0x100095C -> seq file 628 + bank 0x30000AF, both
  in group 0. The bump sound 0x1000396 -> file 596, group 0.
  (The campground group 0x2C does not contain file 626 either — Nintendo's own outdoor furniture has
  no touch sounds, consistent with the flag-0x1000 mute.)
- The TV / kind-0x41 emitters (mgr+0x4a0, +0x7b4) and the room stereo are separate and were not re-read.

## 3. Differences outdoors

| what | where (address, condition) | effect a player sees | confidence |
|---|---|---|---|
| Lamp material never follows on/off | `0x5705ac bl 0x693410 ; cmp r0,#0 ; beq 0x5706b0` in `FUN_00570544`; 693410 = flags 0x80/0x4000/0x2000/(0x40+house bit) | All 97 light items (exotic lamp...) keep the look they had at spawn: lit after Display, unlit after a reload. A-tap changes nothing visible | high (RAW end to end; not live-tested) |
| Furniture sequence file 626 not loaded | `0x2d2760 bl 0x71d2d4 ; beq` in `FUN_002d2684`; town groups = 0, 1, 0x11 (`FUN_006b2298`, table 0x8896e8); file 626 only in groups 5/7/9/0x10 | 429 furniture items (dharmas, bureau 0x29E0...) are silent when toggled/touched; looping sounds of 82 items likewise | high for the mechanism; medium that nothing else also mutes them |
| House-only sound files | same test; files only in group 5 | 88 more items silent | high |
| No room light from lamps | `0x56f0c8` / `0x5705ac` / `0x570168` (`FUN_00693410`) | lamps never light the surroundings (expected by the user) | high |
| ItemIndoor.bin not loaded | `0x6114c4 orrs r2,r6,r4` (r6 = flag 8 at 0x611488, r4 = flag 0x10000000) before `bl 0x56a94c "Item/Param/ItemIndoor.bin"`; `FUN_00535a1c` then returns 0 (`[scene+0xc74] == 0`) | actor+0x5f4 = NULL: `FUN_00750eb4` false, `FUN_005772c0` byte-4 bit-2 test false, held-preview scale (0x56ecd8) default. No visible effect identified | high for the fact; low for consequences |
| Taps ignored during the Display bounce | movement state 0 for mode 1 (table 0x83e6d4), revert at 0x575e50 | about one second after Display a tap does nothing — same indoors | high |

Not different (RAW): trigger path 2.2; +0x7a5; chain 2.4; class state functions of 0xBC and 0xC2
(only `FUN_00577410`, `FUN_00571ea4`, `FUN_005724ec`, `FUN_00572a20`, `FUN_00574588`, `FUN_005707f0`,
`FUN_005757b8`/`FUN_0057579c`; none of them calls 0x2f74e0); audio object creation; the registration
thunks 0x14fc14 -> Ftr `0xbb60c4` / 0x14fc2c -> Ftr `0xbb62cc` (0x70-entry table at module data
0x80e8164, editor only).

## 4. Remaining gates (D)

### 4.1 Main executable, AcFtr base (0x56e000-0x577800, 0x744000-0x752000), mask 8 only
(script `gates.py`; every `bl 0x2f74e0` with its mask is in the script output)

| site | function | gates | needed for on/off or sound? |
|---|---|---|---|
| 0x56e488 | FUN_0056e24c | map-consistency check after spawn -> movement state 6 | no (would be harmful to widen blindly: needs the map item to equal the actor's item incl. mark) |
| 0x56ea74 | FUN_0056ea04 | result discarded | - |
| 0x56eadc | FUN_0056ea04 | raw map write of the item at create (mode != 2) | no (patch K writes the map) |
| 0x56ee94 | FUN_0056ea04 | `blne 0x14fc14` -> Ftr 0xbb60c4 editor table add | no |
| 0x56f408 | FUN_0056f34c | packs anchor x/y (4-bit) for a model/remake request | no |
| 0x570ff8 | FUN_00570f10 | `blne 0x14fc2c` -> Ftr 0xbb62cc editor table remove | no |
| 0x571ccc | FUN_00571c94 (enter state 2/9) | `blne 0x14fc34` -> Ftr 0xba98d0 for the 4 child actors (+0x61c) | no (no items on top in town) |
| 0x575db8 | FUN_00575d4c | grab state machine | already patch M |
| 0x751c24 | FUN_00751a64 | scale by [+0x7b8] for the footprint box (`bl 0x545390`) | no |

Other room tests in the same code that matter here: `FUN_00693410` (0x56f0c8, 0x570168, 0x5705ac).
No test of player+0x174 and no reference to 0x94ee4c exists in these ranges, in 0x4e0000-0x4eb000,
0x690000-0x695000 or anywhere in ModuleFtr (scanned).

### 4.2 ModuleFtr — all 54 calls to 0x2f74e0 go through one thunk, 0xb99390

Mask 8 (3 sites):
| site | function / class | gates |
|---|---|---|
| 0xb9ae48 | FUN_00b9adf4 = 0xC7 storage vt+0x50 | interaction event msg 4 -> storage menu |
| 0xbaeb9c | FUN_00baeb70 (0xC7, called from 0xb99f64 / 0xb9abb8) | which message the storage shows (own house / 0x3d / villager) |
| 0xbb4a20 | FUN_00bb4a0c = grab state table 0xbbca04 entry | notify the 4 child actors (Ftr 0xba98d0) |

Mask 0x1000 ("display rooms force off", 16 sites, all in vt+0xb0 setup or one vt+0xb8): 0xb9ad30 (C7),
0xb9b324/3ac/484 (D4 vt+0xb8), 0xb9d7fc (BF), 0xb9dc98 (CA), 0xb9f4b8 (D9/E7), 0xb9fb10 (C0), 0xba2d38
(E0), 0xba367c (C4), 0xba620c (D8), 0xba6fa0 (C3), 0xbb0650 (DF), 0xbb5a14 (C9), 0xbb6d44 (C2/E6),
0xbb71a0 (C1). Town has no 0x1000 -> same result as in a house. No patch wanted.
Own-house style masks (0x80 / 0x40 / 0x2000 / 0x4000 / 0x8000 / 0x20000000 / 0x800000): 0xb9c6f8,
0xb9cefc, 0xb9cfdc (CB gyroid), 0xba1e48/60, 0xba8860, 0xba9bbc, 0xba9e34, 0xba9f1c-78 (CE / E2 /
E6 / E7 / E1 / EA helpers), 0xbb0550-0xbb05a0, 0xbb08c8-0xbb0918, 0xbb1078-0xbb10d8 (DF stationery),
0xbb2a48, 0xbb2cf0 (CE), 0xbb3c68, 0xbb64d0-0xbb6518. Also 4 calls to `FUN_006934a0` (0xb9c6e0,
0xb9ca6c, 0xb9cea8 gyroid; 0xba760c CF) and 2 to `FUN_005b4954` (0xb9cff0, 0xba2efc). None is on the
lamp / dharma path. No ModuleFtr call to 0x5b4724, 0x5b43d4, 0x693410, 0x4e0e90, 0x7516a4, 0x4e0f68.

How a module site could be patched: every call arrives at the main-exe entry with lr = site + 4 inside
the module. `FUN_002f74e0` starts with `cmp r1,#0xa5` (not pc-relative), so an entry hook is possible:
`b CAVE` at 0x2f74e0, cave = `cmp r0,#8 ; bne stock ; <lr test> ; village -> mov r0,#1 ; bx lr ;
stock: cmp r1,#0xa5 ; b 0x2f74e4` (the `cmp` must be re-executed last, 0x2f74e4 is `beq`).
**ModuleFtr is not at a fixed address**: the project's own live note says the bases differ between
house and town (CROs are first-fit allocated from DLLHeap; with patch A the town loads Outdoor +
Indoor + Ftr). The allocation order was not re-derived here — treat as not determinable statically.
A cave must therefore compute the base at run time from a relocated import literal, e.g.
`FtrBase = *(0x14fc18) - 0x1d0c4` (thunk 0x14fc14 -> Ftr 0xbb60c4), then compare lr with
`FtrBase + 0x1e4c` (0xb9ae4c). A plain "lr >= 0x840000" test (as patch Z) would widen every mask-8
test of ModuleIndoor / ModuleOutdoor as well — not recommended for 0x2f74e0. None of this is needed for
on/off or sound; it is only the route to the storage menu (0xb9ae48), which also needs 0xbaeb9c.

## 5. What a fix would take (E)

Cave budget: 0x4c bytes left in the tail cave; fix 1 = 0x2c, fix 2 = 0x44. Put fix 2 (or both) in dead
block B 0x14e148-0x14e314 (v11_sites item 9).

### Fix 1 — lamp material follows on/off in village rooms (confidence: high for cause, medium-high for result)

| address | old | new |
|---|---|---|
| 0x5705ac | `bl 0x693410` | `bl LAMPGATE` |
| 0x57061c | `bl 0x6a98b0` | `bl LAMPSET` |
```
LAMPGATE:                       @ 6 instr, 0x18 bytes: stock predicate OR village
    push {r4, lr}
    bl   0x693410
    cmp  r0, #0
    popne {r4, pc}
    pop  {r4, lr}
    b    VILLAGE                 @ r0 != 0 in village rooms
LAMPSET:                        @ 5 instr, 0x14 bytes: do the material change; room light only in stock rooms
    push {r4, lr}
    bl   0x6a98b0                @ r0..r3 untouched before the call
    movs r4, r0                  @ unchanged -> return 0
    blne 0x693410                @ changed: return the stock predicate (0 in town -> skips 0x1e601c / 0x1e6df4)
    pop  {r4, pc}
```
Caller state: at both sites r4 = actor, r5 = actor+0x700, r6 = actor+0x768, r7 free; only r0 is read
afterwards (`cmp r0,#0`). In stock rooms the behaviour is unchanged (LAMPSET returns 1 exactly when the
stock code would continue). Leave 0x56f0c8 and 0x570168 alone so no room light is ever registered or
removed in town.
Cheaper variant (0x14 bytes, affects every room without a room light, e.g. shops): NOP at 0x5705ac
(r0 is 1 there: `0x57059c movne r0,#1`, re-tested by `0x5705b0 cmp r0,#0`) + LAMPSET only.
Expected: the lamp shade fades between lit and unlit on each tap (0.2 per frame, `FUN_006a9a80`).
Still not persisted: after a reload every lamp starts unlit (mode 0, no bitmap for room 0).

### Fix 2 — load furniture sequence file 626 in village rooms (confidence: medium; needs a live check)

`FUN_002bc94c(mgr, itemId, slot)` is the game's "load this item into sound-heap slot n" (also used with
plain sound ids, e.g. 0x1d54b8 `ldr r1,=0x100026b ; mov r2,#1`): returns -1 when the slot has no heap or
the item is already loaded, else saves the heap level and queues an asynchronous `LoadData(item, all)`
(`FUN_00321a80`, worker `FUN_002fe1b4`). Slot heaps 2, 3 (0x20000 bytes each, table 0x8391f8) and 4 (rest
of the 0x140000 heap `*(0x952c98)`) are created by `FUN_002bcaa0(mgr,1)` at 0x6b2458, immediately before
the secondary group is requested, and destroyed together on scene exit (`FUN_002bcb10`, 0x6b28b4).
Loading sound 0x1000834 pulls file 626 (25.6 KB) + bank file 1592 (0.4 KB) + wave archive 2507
(14.7 KB) = about 41 KB into the 128 KB slot-2 heap; with file 626 present all 429 "file 626" items
pass the test (their own banks / wave archives are stand-alone files fetched on demand, as indoors).

| address | old | new |
|---|---|---|
| 0x6b24ec | `b 0x2bc94c` (tail call, r0 = mgr, r1 = 0x6000011, r2 = 4; stack already restored) | `b SNDLOAD` |
```
SNDLOAD:                        @ 16 instr + literal = 0x44 bytes
    push {r4, r5, lr}
    mov  r4, r0
    bl   0x2bc94c                @ stock: outdoor secondary group -> slot 4
    mov  r5, r0
    bl   VILLAGE
    beq  1f
    mov  r0, r4
    mov  r1, #2
    bl   0x71d2e4                @ slot-2 request still busy? (same test the stock code uses for slots 4/5)
    cmp  r0, #0
    moveq r0, r4
    ldreq r1, =0x1000834
    moveq r2, #2
    bleq 0x2bc94c                @ returns -1 at once when already loaded
1:  mov  r0, r5
    pop  {r4, r5, pc}
    .word 0x1000834
```
Not settled statically (check live before shipping):
1. who else uses slot 2 in town — `FUN_001db118` takes slot 2 if free, else slot 3 (0x1db168-0x1db1c8);
   with slot 2 occupied it has one slot left. If that is a problem use slot 3, or load into slot 4 after
   group 0x11 has finished (needs `FUN_006b2298` to be polled; its only caller is the wrapper 0x5834cc
   <- 0x58d840, which has no ARM caller, so the call frequency is unknown);
2. the room that reaches this branch must be a village room when the function runs (it tests the room
   passed in r1, the cave tests the current room — identical for a normal scene load);
3. whether a global volume factor (`*(0x94d080)+0x580`, used at 0x20a8c4 when obj+0x35 == 0) or the
   view-space distance cut-off (`FUN_0020a674`, table 0x94d0d8) additionally mutes furniture outdoors.
   The lamp click (group 0) answers this without any patch — see test 1.
The 88 "group 5 only" items stay silent: group 5 is 904 KB and does not fit (the slot-4 heap is what
remains of 0x140000 after slots 2 and 3, about 0x100000; group 0x11 takes 0x9327c of it, leaving
roughly 435 KB).

### Not recommended
- Running the room-light code in town (widening 0x56f0c8 / 0x570168).
- Loading ItemIndoor.bin in town (`bl 0x2f74e0` at 0x611488 -> FLAG8OR4, r6 is only used by the
  `orrs` at 0x6114c4): changes several actor behaviours at once (top-surface heights, flat-item flag,
  `FUN_00750eb4`); no known visible bug needs it.
- An entry hook on 0x2f74e0 for the ModuleFtr mask-8 sites (storage only).

## 6. Open questions / live tests

1. In v1.1 as installed: tap the exotic lamp and listen. A click means trigger + chain + audio object
   + volume all work in town (then only fix 1 is needed for the lamp). No click -> read actor+0x5f8
   (expect 2), +0x7a2/+0x7a3 (must flip per tap), +0x834 (must flip), +0x300 (non-null).
2. Does the dharma wobble in v1.1? Predicted yes (enter-2 starts the animation before/independently of
   the sound). If not, +0x834 never becomes 2 and the chain is the problem, not the sound.
3. For fix 2, read-only: `mgr = *(0x94cd20)`; slot heaps at mgr+0x14+4*slot (2, 3, 4 non-null in town?),
   request state byte at mgr+0x2c+slot*0x18+0xc (0 = idle, 1/2 = queued/loading, 3 = done); after the
   patch slot 2 should read 3 and `FUN_0071d2d4(0x1000834,1)` true.
4. Sound label names in the BCSAR string table were not decoded; ids are taken from the code table
   0x83bec0, so the mapping item -> id is exact, the human names are not known.
5. Stand-alone "on" sound files of 22 items (e.g. 0x2EF8) and the bank / wave-archive on-demand loader
   inside `SoundObj` (requests at obj+0x4c, `FUN_007cfb30`) were not traced.
