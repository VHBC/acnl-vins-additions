# title_doll_anim — clothes-change spin + smoke puff for the title preview doll

USA Welcome amiibo. **V** = read in raw disassembly / decompile / data file, **I** = inferred.
Static research only; nothing was run. Scratch: `work/findings/scratch_title_doll_anim/`
(`AnimParam.bin`, `humanAnim*.bcres` extracted from the ROM, `anims.txt` = all 630 animation ids with
pack + names, `asm_check.py` = keystone size check of the recipe below).

## 1. Summary
- The player's clothes change is player state **0x36** (enter 0x67ab08, update 0x66c974, exit 0x671c0c).
  It plays HumanAnim id **0x16 = `menu_change1`** (+ eye `menu_change1_e1`, mouth `menu_change1_m1`),
  39 frames, one-shot, in pack 0 **Common** (`HumanAnim/humanAnimCommon.bcres`), which is loaded once at
  boot for every room. At anim frame 0 it spawns particle **effect 6** at a body joint and plays sound
  **0x1000530**; at frame 9 it swaps the clothes; when finished it blends back to idle over 8 frames. (V)
- The doll's `PlayerModel` (actor+0xB24) is the same class the real player uses (player+0x1B4), so the
  very same call works on it: `FUN_001ce548(model, 0x16, 0, 0xF, 0; s0=0, s1=1.0, s2..s4=blend)`. Any of
  the 630 HumanAnim ids whose pack is loaded can be played; in room 0x63 that is Common (425 ids),
  Indoor and AutoCampOrIndoor. (V for the call path, I for "looks right on a doll")
- NPCs have their own clothes-change: NPC action **0x11** plays id **0x106 `trans_change1`** (33 frames,
  Common) with the same effect 6 and the same default sound 0x1000530, then returns to the NPC's base
  animation (actor+0x830) by itself. Usable as a fallback (one call), but it is the villager version.
- The particle system (`SeadParticle` singleton, `BsSeadParticleMgr`) exists in every stage scene incl.
  room 0x63 (V). Whether sound 0x1000530 is in a sound group loaded at the title is NOT known (live test);
  an unloaded sound is silent, not a crash (precedent: furniture sounds in town).
- No spawn-arg "initial animation" exists. Cleanest timing: a **per-frame hook in the doll's own vtable**
  (slot +0x24, one 4-byte rodata patch, only this class) for "appear", and **event handler returning 2**
  (poll each frame, verified path) for "vanish". No flow / message changes are needed at all.
- Cost: about 0x1c8 bytes of new code in dead block A (0x14e330..), ~0x10 bytes in cave 2, 1 byte of data
  (PV+0x22), one vtable word.

## 2. The real player's clothes change (all V)
State table 0x843634 + 0x36*0x1c = `{0x67ab08, 0, 0x66c974, 0, 0x671c0c, 0, 0x68ba84}`.
(State 0x39, enter 0x688960, also plays 0x16. vapecord: "ChangeOutfit_36".)

Enter `FUN_0067ab08`:
```
0x67abc8: mov r0,#0xf ; str r0,[sp] ; r3=0 ; r2=0 ; r1=#0x16 ; r0=player
          s0=0.0  s1=1.0  s2=s3=s4=6.0
0x67abf4: bl 0x68db1c          ; player wrapper -> FUN_001ce548(player+0x1b4, 0x16, 0, 0xf, [sp]=0)
```
Update `FUN_0066c974` (frame tests are `FUN_0070acd0(model, slot 0, s0 = frame)` = "crossed this frame"):
```
frame 0.0 : FUN_0070ab44(model, mtx(sp), *(player+0x254) = model+0xA0, 0) ; if ok: FUN_0020758c(6, mtx, 0)   ; 0x66ca48
frame 19.0: FUN_0067c7d4(player)                         ; outdoor-only extra effect (table by ground type)
frame *(0x886c24)=0.0 : FUN_0068dc14(player, snd, 0)     ; snd = per-item (FUN_005c4534) else 0x1000530  (0x66cb44)
frame *(0x886c28)=9.0 : FUN_0067bc50(player)             ; the actual clothes swap
finished (FUN_0070ab24(model,0)) : FUN_00651484(player, mode, s0=8.0)   ; back to idle, 8-frame blend
```
Animation table: `HumanAnim/AnimParam.bin` = 630 records x 0x12 bytes (`FUN_006e5718(id)`); pack =
byte +0xF >> 4; byte +0x10 bit5 = loops, bit0 = "upper body only when the current anim is a sitting one".
Names: static table 0x865d00, 16 bytes/id {skeletal, eye, mouth, ?}. Pack names 0x952ccc.
```
0x00c Common nml_wait1 (32 f, loop)      0x016 Common menu_change1 (39 f)   0x106 Common trans_change1 (33 f)
0x118 Common halloween_change1 (48 f)    0x014 nml_equip1  0x015 tool_putaway1  0x013 menu_equip1
0x144/145 mr_happy1/2   0x146 mr_clap1 (loop)   0x17e/17f mr_greeting1/2   0x01c loan_complete1 (53 f)
0x029/02a menu_show1/2  0x1a0 npc_happy_wait1   0x0ae chair_sitdown_wait1 (the scripted doll's sit pose)
```
Common is loaded by `FUN_006e4dc4` (boot, caller 0x305054) -> `FUN_006e5528(mgr, heap, 0)`; per-room packs
by `FUN_006e4e80`. So 0x16 and 0x106 are available in room 0x63. (V)

### Effect call prototypes (V)
- `int FUN_0020758c(u32 effectId, const Mtx34* m /*48 bytes*/, int kind)` -> builds a temp
  `SeadParticleHandle`, `FUN_00207750(handle, id, kind, m)`. Used by both clothes-change paths with
  (6, joint matrix, 0).
- `int FUN_002075d4(u32 effectId, const Vec3* pos, const s16 rot[3] /*8 bytes are read*/,
  const Vec3* scale /*compared with the unit vector at 0xae5664; pass 0xae5664 for none*/,
  [sp+0] int noCurve /*0 = apply the outdoor drum curve when the room has one*/, [sp+4] int kind)`
  -> `FUN_002073dc(handle, id, pos, rot, scale, noCurve, kind)` -> same `FUN_00207750`.
  kind: 0 normal; 3/4 -> resource 1 (minigame ptcl); >4 -> resource 2. Returns non-zero if an emitter
  was created.
- `FUN_0070ab44(HumanModel* m, Mtx34* out, int joint, 0)` -> 1 if the joint exists.
- `FUN_00207750` -> `FUN_0054fbb0(*(*(0x957308)+4), ...)`: **no null checks** on the particle system or
  the resource. `SeadParticle` is created in the boot singleton batch (Thumb 0x10993c `blx 0x207330`,
  destroyed in the shutdown batch 0x10062e), and `BsSeadParticleMgr` (profile id 0x278) +
  `BsModelEffectMgr` are in the common manager record 0x889d50 that `FUN_005b4b18` runs for every stage
  scene. So the call is safe in room 0x63. (V for existence; I that the main ptcl file is what the ctor
  0x207b1c loads.)

### Sound (V for calls, unknown for availability)
Player: `FUN_0068dc14(player, id, 0)` -> `FUN_00250024(player+0x5ec, id)`.
NPC: `FUN_001c0c54(actor+0x9b4, id)` (returns early if `u8 [emitter+0x34] == 0` or the sound system state
`*(*(0x94d080)+0xcb8) == 3`). Default id for clothes = **0x1000530** (literal 0x66cc50 / 0x6e7728).

## 3. Animating an AcNpcDemoDollPlayer

### 3.1 Model-level API (V)
`actor+0x68` = `HumanModel*` (= actor+0xB24 for the doll). PlayerModel vtable 0x8ebc68 slot 0 =
`FUN_001d2e6c` -> `FUN_001ce548`.
```
int FUN_001ce548(PlayerModel* m, u32 animId, u32 loopMode, u32 flags, [sp+0] u32 0;
                 s0 = start frame, s1 = speed, s2 = blend frames, s3, s4 = blend for held-item parts)
   loopMode: 0 one-shot, 1 loop, 2 = take it from AnimParam (+0x10 bit5)
   flags   : bit3 = restart even if this id is already playing (stock uses 0xF for "play now",
             0 for "ensure playing"); bits0-2 only matter when the id is already playing
   speed < 0 plays backwards
   -> FUN_001cf6d4 -> FUN_001abfb4 -> FUN_001abd24(s0,s1,s2, m, id, slot 0, loopMode, flags, ...)
   returns 0 if the id has no resource (pack not loaded)
```
Current id of slot n: `u16 [m + 0x70 + 2n]`. Slot object n: `m + 0xE0 + n*0x18`.
- finished: `int FUN_0070ab24(m, slot)` (1 when a one-shot reached its end)
- current frame: `float FUN_0070acac(m, slot)` (in s0)
- "frame f passed this tick": `int FUN_0070acd0(m, slot; s0 = f)`

### 3.2 NPC controller (actor+0x78) (V)
- `actor+0x830` (u16) is the NPC's **base animation**, not "the current one": Thumb 0x10b8dc stores 0xC
  (`nml_wait1`) when loading finishes; every action returns to it with
  `m->vt[0](m, [actor+0x830], 1, 0; s0=0, s1=1.0, s2=blend)`. Default idle of our doll = 0xC.
- Actions: table 0x880744, 0x20 bytes each {enter PMF, update PMF +8, late update +0x10, exit +0x18},
  ids 0..0x1c. Request: `FUN_006e7204(ctrl, action, prio, Vec3*, [sp]=s16*, [sp+4]=s16*, [sp+8]=u8,
  [sp+0xc]=u32[2]*; s0, s1)` -> stored at ctrl+0x474.., executed by `FUN_006e6dc4` on the next
  `FUN_006edda0(ctrl)` (called from the NPC execute `FUN_0057a474`). `ctrl+0x4dc` (= actor+0x554) is the
  "action finished" byte the stock handlers poll. `ctrl+0x30` current action, `+0x4dd` its priority.
- Action 0 (idle, enter 0x6ee054) sets the base animation. `FUN_00268c8c` (controller init at load end)
  leaves "action 0, prio 0" pending, so **the first execute re-enters action 0 and would overwrite an
  animation set before it** -> start ours after the first stock execute (post-hook).
  Action 0's update (0x6ee178) does not touch the animation for a local actor (I for "local":
  `FUN_007523a8(actor)` != 0 or actor+0xaa0 == 0).
- Action **0x11** (enter 0x6e752c, late update 0x6e772c) = NPC clothes change: `m->vt[0](m, 0x106, 2, 0)`,
  `FUN_001cd744/FUN_001cd668(actor+0x5d0, 1)` (face controller), sound `FUN_001c0c54(actor+0x9b4,
  item sound or 0x1000530)`, `FUN_0070ab44(m, mtx, [m+0xa0], 0)` + `FUN_0020758c(6, mtx, 0)`; when the
  anim ends: base animation, `ctrl+0x4dc = 1`. Only stock requester: 0x6e8ce4 in `FUN_006e8560`.
  Action 0x12 (enter 0x6ebc48) = held-tool change (ids 0x15 / 0x43), 0x1b = `FUN_00304224` (used when
  actor+0xB1C is set), 4 = turn (`FUN_006e9be8`, what PlSelect event 9 uses on Isabelle).
- Spawn arg: byte0 = kind (0 villager, 1 special, 2 player), +4 key; byte1 is not read by the code I
  followed. Start-up modes are the bytes actor+0xB1A..0xB1F (set by the modules' recept-hook factories,
  zeroed by the ctor `FUN_002c4c60`): +0xB1B sit (anim 0xAE), +0xB1C start action 0x1b, +0xB1D take a yaw,
  +0xB1E `FUN_001cd668(actor+0x5d0,1)`, +0xB1F model flag. None selects an animation. (V)

### 3.3 Create / execute sequence (V)
Actor create = vt+0x0C `0x81fa38`: vt+0x78 once (actor+0x66 bit0), then vt+0x7C (`0x10b8dc`) every frame
until it returns 2 (3 = still loading), then vt+0x80 (`0x2ec67c`) once -> actor+0x66 **bit1 = created**.
vt+0x24 `0x2c4c38` (shared by all DemoDoll classes; doll-player vtable word at **0x8f3b70**) is the
per-frame execute: `if (actor[0xb1a]) FUN_002c4ae8(actor); FUN_0057a474(actor); return 2;`.
I: execute only runs once create has completed (it dereferences the model and controller that are only
set up at that point).

## 4. Timing options (item 3)
- (a) spawn-arg / initial-animation field: **none** (3.2).
- (b) hook in the doll: **vtable word 0x8f3b70: 0x2c4c38 -> cave** (r0 = actor, must return 2; no
  displaced instruction, only AcNpcDemoDollPlayer instances pass through; gate on `r0 == *(PV)`).
  Alternative one-shot hook: vtable word 0x8f3bcc (vt+0x80, stock 0x2ec67c) = "model just became ready",
  but an animation set there is overwritten by the first execute (3.2), so it is not enough alone.
- (c) flow level:
  - EVENT returning 2: **verified**. `0x29da14 blx r3` -> `0x29da18 mov r5,r0` -> `mov r0,r5 ; pop`
    (0x29d960 returns it unchanged); PlSelect+0x1764 `movs r6,r0 ; bne -> pop` returns it unchanged;
    FlowSeq EVENT 0x5f3a44 `cmp r0,#2` -> `[seq+0x1e5] = 1` -> the same node runs again next frame. Stock
    param 9 of this very handler returns 2 for many frames (Isabelle's turn). So our cave may return 2
    repeatedly to poll.
  - Text tags, group 7 (table 0x891cac, 19 types): **7.0 + u32 n = pause n frames** (stores n at
    TalkSeq+0xC0; ~81000 uses, typical 0x10) (V store, I meaning); 7.8 / 7.9 + u32 (0x78 / 0x3c) = timed
    auto-advance (ctx+0x36c, flag ctx+0x368 = 0/1) (I); 7.2 / 7.3 set / clear window flag bit1 and
    seq+0xCA; 7.4 / 7.5 seq+0xC9 = 1/0; 7.10-7.12 window style 0/1/2; 7.13-7.17 call
    `(*(ctx+0x364))->vt[0xBC](obj, 0xd..0x11)`, 7.18 (6 bytes) `->vt[0xC0](obj, u8, u8, u16, u16)` on the
    talk partner. Not needed for the recipe.

## 5. Recipe

### 5.1 Data
`PV+0x22` (0x944e82, currently padding = 0): **phase** — 0 idle, 1 spawned / not yet shown,
2 appear-spin running, 3 vanish-spin running. No other static data.

### 5.2 New helper block (dead block A, 0x14e330.., assembled size 0x128; see `asm_check.py`)
```
tick:                               @ vtable word 0x8f3b70: 0x2c4c38 -> tick      (expect 0x002c4c38)
    push {r4,r5,r6,lr} ; mov r4,r0
    bl 0x2c4c38                     @ stock execute FIRST
    ldr r5,=0x944e60 ; ldr r0,[r5] ; cmp r0,r4 ; bne tout
    ldrb r6,[r5,#0x22]
    cmp r6,#1 ; bne t2
    mov r0,r4 ; bl spin ; mov r6,#2 ; b tset           @ first frame alive
t2: cmp r6,#2 ; bne tout
    add r0,r4,#0xb00 ; add r0,r0,#0x24 ; mov r1,#0 ; bl 0x70ab24 ; cmp r0,#0 ; beq tout
    add r0,r4,#0xb00 ; add r0,r0,#0x24
    add r1,r4,#0x800 ; ldrh r1,[r1,#0x30]              @ base animation (0xC)
    mov r2,#1 ; mov r3,#0 ; mov ip,#0x41000000 ; bl anim   @ loop, blend 8 frames
    mov r6,#0
tset: strb r6,[r5,#0x22]
tout: mov r0,#2 ; pop {r4,r5,r6,pc}

anim:                               @ r0 model, r1 id, r2 loop mode, r3 flags, ip = blend (float bits)
    push {r3,lr}
    vmov s2,ip ; vmov s3,ip ; vmov s4,ip
    mov ip,#0 ; str ip,[sp] ; vmov s0,ip
    mov ip,#0x3f800000 ; vmov s1,ip
    bl 0x1ce548 ; pop {r3,pc}

spin:                               @ r0 = doll actor
    push {r4,r5,lr} ; sub sp,sp,#0x34 ; mov r5,r0
    add r4,r0,#0xb00 ; add r4,r4,#0x24
    mov r0,r4 ; mov r1,#0x16 ; mov r2,#0 ; mov r3,#0xf ; mov ip,#0 ; bl anim
    mov r0,r4 ; mov r1,sp ; ldr r2,[r4,#0xa0] ; mov r3,#0 ; bl 0x70ab44
    cmp r0,#0 ; movne r0,#6 ; movne r1,sp ; movne r2,#0 ; blne 0x20758c      @ smoke puff
    add r0,r5,#0x9b0 ; add r0,r0,#4 ; ldr r1,=0x1000530 ; bl 0x1c0c54           @ sound
    add sp,sp,#0x34 ; pop {r4,r5,pc}
```
plus, in the same block (about 0xa0 bytes), the hide step called from cave 2 (r4 = PV):
```
hidestep:                           @ returns r0 = 1 (done) or 2 (call me again next frame)
    push {r5,lr}
    ldr r0,[r4] ; cmp r0,#0 ; beq hdel
    ldr r1,[r4,#4] ; ldr r2,=0x950148 ; ldr r2,[r2] ; cmp r1,r2 ; bne hdel      @ same checks as dohide
    ldr r1,[r0] ; ldr r2,=0x8f3b4c ; cmp r1,r2 ; bne hdel
    ldrb r1,[r4,#0x22]
    cmp r1,#3 ; beq hwait
    cmp r1,#1 ; beq hdel            @ never became visible: delete at once
    bl spin ; mov r1,#3 ; strb r1,[r4,#0x22] ; b hagain
hwait:
    add r0,r0,#0xb00 ; add r0,r0,#0x24 ; mov r1,#0 ; bl 0x70acac     @ current frame -> s0
    vmov r0,s0 ; ldr r1,=0x41100000 ; cmp r0,r1 ; blt hagain         @ 9.0 = stock "swap" frame
hdel: bl dohide (cave 2) ; mov r0,#0 ; strb r0,[r4,#0x22] ; mov r0,#1 ; pop {r5,pc}
hagain: mov r0,#2 ; pop {r5,pc}
```
### 5.3 Changes inside the event-7 cave (cave 2, +4 instructions = 0x10 bytes; 0x78 free)
```
show: ... bl 0x57b9dc ; add sp,sp,#8 ; str r0,[r4] ; str r5,[r4,#4]
      mov r1,#1 ; strb r1,[r4,#0x22]          @ NEW: appear pending
      b ret
hide: bl hidestep                              @ was: bl dohide ; falls into ret (mov r0,#1)
      pop {r4,r5,r6,pc}                        @ NEW: return 1 or 2
```
### 5.4 Flow (`tools/build_title.py`): **no change**. SHOW 0x400 / HIDE 0x500 / value events stay.
### 5.5 Order of operations
- show: spawn, phase 1 -> (load frames, nothing visible) -> first execute: stock, then spin + puff +
  sound, phase 2 -> anim end (39 frames): base animation with 8-frame blend, phase 0.
- refresh (any look change): existing `dohide` (instant delete) + spawn + phase 1 -> the new doll comes
  in with spin + puff exactly like show. No extra cost.
- hide: event starts spin + puff + sound, phase 3, returns 2 -> re-run each frame -> at anim frame >= 9
  delete, PV+0 = 0, phase 0, return 1 -> flow continues to node 14. Dialogue is held for ~10 frames;
  nothing can end the scene meanwhile, so no pointer outlives the event.

### 5.6 Fallback variant (villager animation, less code)
Instead of `spin` + phase 2: after the first execute request NPC action 0x11:
`FUN_006e7204(actor+0x78, 0x11, 0, 0xae5658, [sp]=PV+0x1c, [sp+4]=PV+0x1c, [sp+8]=0, [sp+0xc]=0x8806c4;
s0=0.75, s1=0.0)` (argument pattern of the stock `FUN_00304224`). The game then plays 0x106 + effect 6 +
sound and returns to idle itself; finished when `u8 actor[0x554] == 1`. Untested point: nobody but
`FUN_006e8560` requests 0x11 in stock code, and I did not find who calls the +0x10 "late update" slot.

## 6. Risks / live tests
| # | question | read / look |
|---|---|---|
| 1 | Does 0x16 start on the doll? | `u16 doll[0xB24+0x70]` = 0x16 during the spin, back to 0xC after; `PV+0x22` (0x944e82) goes 1 -> 2 -> 0 |
| 2 | Is the spin overwritten by action 0? | if `doll[0xB24+0x70]` is 0xC right after phase became 2, move the start one frame later |
| 3 | Puff position / visibility | visual; if it appears at the wrong place use `FUN_002075d4(6, doll+0x14, PV+0x1c, 0xae5664, 0, 0)` instead of the joint matrix |
| 4 | Sound 0x1000530 audible at the title? | listen; if silent it is not loaded in room 0x63 (sound groups per room: `FUN_006b2298`, table 0x8896e8) |
| 5 | Execute never runs before create is complete | `u8 doll[0x66]` bit1 set whenever phase leaves 1 |
| 6 | Eyes / mouth during the spin (NPC face controller actor+0x5d0 vs the `_e1/_m1` tracks) | visual |
| 7 | Frozen last frame instead of idle (if `FUN_0070ab24` never reports the end) | `doll[0xB24+0x70]` stays 0x16 and phase stays 2 |
| 8 | Hide event really re-runs (return 2) and ends | phase 3 for ~10 frames, then `PV+0` = 0 |
| 9 | Stock dolls (EventDemo/Cafe/Tour ceremonies) unaffected by the vtable patch | they never equal `*(PV)`; watch one ceremony |
| 10 | One idle frame may show before the spin (post-hook) | visual; if visible, start the spin in the vt+0x80 hook too, or set `u8 doll[0x78+0x474] = 0x1d` before the first execute |
Dead block A caveat (v11_sites.md item 9): use only 0x14e330-0x14e6f8 and assert the stock bytes.
