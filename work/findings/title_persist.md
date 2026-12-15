# title_persist — why title-screen look edits do not reach the town, and the fix

All addresses USA Welcome amiibo. **V** = read in raw disassembly (`tools/xr.py`, `cro.py`), **I** = inferred.
Static research only.

## 1. Summary
- The block returned by `FUN_002fb94c()` at the title IS the real, live save buffer (not a copy). The
  preview doll and the town player read the same memory.
- The edits are destroyed by the stock game itself: the "I'm ready" path of SYS_Start runs
  **EVENT 7 / param 0 (node 11) before EVENT 7 / param 1 (node 13)**. Param 0 launches a save task whose
  descriptor has flags **0x24000942**; operation field `flags & 0x3E == 2` = **re-read the whole
  garden_plus.dat (0x89B00 bytes, offset 0) into the live buffer `*(0x95BF74)`**. Our bytes are overwritten
  by the file contents. The same task then runs on-load fix-ups and **writes the whole file back**.
- Fix (recommended, option b): remember the edited bytes in our static block and re-apply them from the
  task's own "after load" callback (`0x5264e0`, one-instruction hook at **0x526520**). That point is after
  the re-read and before the stock full write, so the change lands in live memory AND in the file, with
  checksums recomputed by the stock writer. No extra save is triggered by us.
- New-day (tan fade) is not part of that task; it runs later, in ScStage's load poll, before the player
  actor is created. A title-set tan is therefore still reduced by the days elapsed (stock behaviour).

## 2. Q1 — what the pointers are (all V)
```
FUN_002fb328()        = *(u32*)0x95BF74                 ; save buffer base (= file offset 0)
FUN_002fae84()        = *(0x95BF74) + 0x80
FUN_002fb7e8(b, i)    = i < 4 ? b + i*0xA480 : 0        ; 0x149 << 7 = 0xA480 per player
FUN_002fb96c(idx)     : if FUN_00607bdc() -> 0
                        idx 0..3 -> *(0x95BF74) + 0xA0 + idx*0xA480      (local save players)
                        idx 4..7 -> 0xA84790 + (idx-4)*0xA480            (static blocks for visitors)
FUN_002fb94c()        = FUN_00607bdc() ? 0 : *(u32*)0xAAF14C
FUN_002fe8a8(slot)    : if FUN_00607bdc() -> 0 ; slot >= 4 -> slot = FUN_00305f44()
                        slot == FUN_00305f44() -> *(u32*)0xAAF14C        ; <- gameplay "current player"
                        else FUN_002fb96c(*(u8*)(0xA84790 + 0x29200 + slot))   (8 = empty)
FUN_00305f44()        = FUN_0075dfe8(*(0x95362C)) : own controller slot (obj+0x13268 if obj+0x132AC/AE set, else 0)
FUN_005c394c / 0x5c3958 (slot, idx, src) : *(u8*)(0xAAD990 + slot) = idx ;
                        if slot == FUN_00305f44(): *(0xAAF14C) = FUN_002fb96c(idx)
FUN_00607bdc()        = *(s8*)0x951484 != 0 && *(u32*)0x95148C == 0 && *(u32*)0x951490 == 0x89A60
                        (save I/O busy, offset 0, size 0x89A60). The garden_plus read/write uses size
                        0x89B00, so this does NOT trip during the title reload.
```
- `0xAAF14C` is the one "current player block" pointer for both the title and the town
  (`FUN_002fe8a8(ownSlot)` returns it verbatim). Module param-1 handler proves it points into the save
  buffer: `FUN_00309fbc(FUN_002fb328() + 0xA0, FUN_002fb94c())` = player index 0..3 (PlSelect+0x1B7C..0x1B88).
- There is a second buffer, `*(0x95BF78)` (0x89B00 bytes from StageHeap, `FUN_005ca708`, freed by
  `FUN_005ca768`): it only exists during a write. `FUN_005ca688(src, size, off)` memcpy's the live data
  into it and runs `FUN_00757f08` (all checksums, incl. the per-player CRC via `FUN_0071a2b0`) on the
  copy, which is what gets written. It is never copied back. Not the cause.

## 3. Q2 — what discards the change (V)
Flow (mod/romfs SYS_Start.msbf): `9 MSG -> 11 EVENT 7/0 -> 12 EVENT 8 "SYS_Start2" -> 13 EVENT 7/1`.
The look menu (nodes 99-135) runs before node 11.

Param 0, PlSelect+0x1AB0 (first call, step counter 0):
```
FUN_002f98a8(*(0x95386C)) ; FUN_0023c6e0()
FUN_0027e670(recept + 0x278)          ; build the save-task descriptor
...
FUN_002383c0(recept, 2, *(0x9506C8), recept+0x278, 1, 1)   ; dialogue "please wait" state machine
   -> FUN_00236644 state 5 -> object recept+0x168 (vtable slot 0x8fa34c) FUN_0023736c
   -> FUN_00304640(desc)              ; creates "SvProc Thread" (ProcThread vtable 0x8eb29c, desc at thread+0x90)
when it returns 1: FUN_0030ca30() (once-per-load villager processing, Thumb 0x30ca58), FUN_00237048
```
`FUN_0027e670(desc)` (0x27e670-0x27e6b4):
```
FUN_005cd270(desc)                    ; defaults
desc+0x08 = 0x24000942 ; desc+0x0C = 0          ; literal at 0x27e6bc
desc+0x20 = 0x5264e0 ; desc+0x24 = 0x526474 ; desc+0x28 = 0x526484
```
Thread body `FUN_001af1b0` -> `FUN_001d3720(&{.., desc})`, with flags 0x24000942 (order as in the code):
| step | address | what |
|---|---|---|
| 1 | 0x1d377c | `flags & 0xF800` (0x800) -> `FUN_00305f2c() == 3` aborts |
| 2 | 0x1d37b0 | `flags & 0x400F83E` -> open archive `FUN_001b9254` if not open |
| 3 | 0x1d37e4 | `flags & 0x4000000` -> `FUN_001d3d14(.., 4, 0)` (secondary file, object 0x9b3ac0) |
| **4** | **0x1d39d8** | **`FUN_001d3d14(.., flags)`: `flags & 0x3E == 2` -> `FUN_001b8350()` (busy=1), `FUN_001b96a0()` = `FUN_001b8b74(*(0x95BF70) file, 0, *(0x95BF74), *(0x88E5BC)=0x89B00)` — reads the whole file over the live buffer**; 0x400000 clear -> no checksum verify; `FUN_001b847c()` (busy=0), `FUN_0056b550()` |
| **5** | **0x1d3a24** | **`desc+0x20` callback = `0x5264e0`** (must return non-zero) |
| 6 | 0x1d3a40-0x1d3ac4 | `flags & 0x3C0 == 0x40` -> `blx 0x110cdc`, table `0x88f2c4[0]` = `0x5cc684` (on-load fix-ups, tail Thumb 0x10f16c), `FUN_0013873c`, `*(0x95BF80) = 1` |
| 7 | 0x1d3ae8 / 0x1d3b04 | `FUN_0070e864`, `FUN_0070e76c(flags)`: section `(0x800>>11)-1 = 0`: pre `0x1b8350`,`0x757bfc`; staging alloc; **`0x90b9a8[0] = FUN_001b96d0` = full write of the live buffer (0x89B00, offset 0, checksums fixed in the staging copy)**; flag 0x20000000 -> also section 0x5000 |
| 8 | 0x1d3b94 | `flags & 0x4000000` -> `FUN_0070e76c(0x3800)` |
| 9 | 0x1d3bc0 / 0x1d3c88.. | `desc+0x24` = 0x526474, commit `FUN_001b9400`, `desc+0x28` = 0x526484 |

So "I'm ready" = reload from file, fix up, save. Step 4 is what erases the edits; nothing else is needed
to explain the symptom. Table `0x88f2c4` is indexed by `(flags & 0x3C0) >> 6) - 1`; index 9 = `0x5cc5c4`
is the entry that calls new-day (0x5cc64c), index 0 does not.

Param 1 (PlSelect+0x1B68) does not touch the save: `FUN_005b522c(FUN_00308340(), playerIdx, 1, 0, 1, 1)`
(next-stage / entrance record), `FUN_0027e1bc(1, recept[0x5C0])` (arrival event flags, sets the
"playing" bit player+0x8F7B |= 4, secretary mail), `FUN_006154ac` (empty). (V)
`0x5264e0` is referenced only from `FUN_0027e670`; `FUN_0027e670` is called by the module and by the
static twins 0x608bf4 / 0x609028 (same class also has the twin of param 0/1 at 0x6098f0). (V)

## 4. Q3 — fix

### Recommended: (b) shadow + re-apply in the post-load callback
Static data `LK = 0x944e84` (12 free zero bytes after PV 0x944e60..0x944e83; verified zero in code.bin):
`+0 u32 player block the edit was made on (0 = nothing pending)`, `+4 u32 copy of block+4..+7`
(HairStyle, HairColor, Face, EyeColor), `+8 u8 copy of block+8` (Tan).

1. In the existing LOOK cave, right after `store: strb r1, [r0, r5]` (r0 = block, r2/r3 free):
```
    ldr  r2, =0x944e84
    str  r0, [r2]            @ owner
    ldr  r3, [r0, #4]        @ +4 is 4-aligned (block = base + 0xA0 + i*0xA480)
    str  r3, [r2, #4]
    ldrb r3, [r0, #8]
    strb r3, [r2, #8]
```
2. Hook `0x526520: e3a00001 mov r0,#1` -> `b REAPPLY` (next instruction 0x526524 `pop {r4,pc}` is
   replicated in the cave). Context: SvProc thread, inside `0x5264e0` after its own work; stack = {r4, lr};
   free r0-r3, ip, r4. 0x526520 is also the target of `beq` at 0x526500 — fine, single instruction.
```
REAPPLY:
    ldr  r2, =0x944e84
    ldr  r0, [r2]
    mov  r3, #0
    str  r3, [r2]            @ consume (one shot)
    cmp  r0, #0
    beq  1f
    ldr  r1, =0xaaf14c
    ldr  r1, [r1]
    cmp  r0, r1              @ still the selected player? (another character chosen -> drop)
    bne  1f
    ldr  r3, [r2, #4]
    str  r3, [r0, #4]
    ldrb r3, [r2, #8]
    strb r3, [r0, #8]
1:  mov  r0, #1
    pop  {r4, pc}
```
   About 22 instructions + 2 literals in total; cave 2 (0x14e148..0x14e314) has 0xC0 bytes left.
- Why here: runs after the re-read (step 4), before fix-ups (6) and the full write (7). The stock write
  then stores the new look with a correct player CRC, so nothing has to be done about checksums.
- Player identity: the pointer itself identifies the character (`index = (ptr - *(0x95BF74) - 0xA0) / 0xA480`,
  `FUN_00309fbc`). Title and town use the same `*(0xAAF14C)`; the save index of a slot is
  `*(u8*)(0xAAD990 + slot)`, own slot = `FUN_00305f44()` (0 in single player).
- Derived data: none needs updating. Model caches (model+0x1C0 tan, +0x224/228/22C hair/eye) are filled
  when the town model is built. Bed-head (`FUN_0020c18c`) only overwrites HairStyle (+4) with 0x10/0x21,
  there is no separate hair-colour copy. The TPC photo (JPEG at block+0x57D8) keeps the old face until the
  player retakes it. The live block's own CRC word (+0) stays stale in RAM, as it always does between saves.
- Side effect to know: because the stock task saves right after, the new look is permanent in the file
  from the moment the "saving" icon finishes, even if the player later quits without saving.

### (a) write to "the other buffer" — not applicable
There is only one buffer; the title pointer is already the right one.

### (a') one-word alternative, NOT recommended
`0x27e6bc: 24000942 -> 24000940` removes the re-read (op field 0 -> `FUN_001d3d14` returns 1), keeping
fix-ups and the write. It would also keep every other change the title made to the live buffer (town demo
simulation in room 0x5e, clock/demolish flows) which the stock reload deliberately throws away. Unknown
blast radius.

### (c) force a save at the title — not needed
The stock flow already saves at step 7; (b) rides on it.

## 5. Q4 — new-day / tan order
- Title task: no new-day. `0x5cc684` has no call to `0x114d00` (V for its direct calls; its Thumb tail
  0x10f16c is villager/house fix-up code). `FUN_0030ca30` after the task is the once-per-load villager pass.
- ScStage vtable 0x8f80f4: +0x48 `FUN_006113f4` = resource-load poll. When the base resources are ready
  (`FUN_00612358`) it does, once per stage: `if (*(u8*)0x9516A0 & 2) { FUN_0017cec0(); blx 0x114d00(0); }`
  (0x611454-0x611468, V). +0x4C `FUN_006110b4` then calls `FUN_005b4b18` (scene setup: BsPlayerMgr, actors).
  So: **reload -> our re-apply -> fix-ups -> file write -> scene change -> new-day -> player actor/model**
  (I for "+0x48 completes before +0x4C"; who sets bit 1 of 0x9516A0 was not traced).
- Effect on tan (from title_events, V there): `playerNewDay` adds the elapsed days to player+0x8F34 and for
  the current player calls `FUN_0020c03c(player, days)`: tan = clamp(tan - days, 0, 15) (or tan + 3 - days
  with the sun flag). Days = 0 (same day as last play) -> unchanged. Shade shown = tan >> 1, so a title
  value of N appears as (N - d) >> 1 after d days away. This is the stock daily fade, not a bug of the hook.
- If the chosen tan must survive the first new-day: second one-shot hook at `0x611468: faec0e24
  blx 0x114d00` -> `bl ND` ; `ND: push {r4,lr}; blx 0x114d00; <if LK2 pending: p = *(0xAAF14C); strb tan,[p,#8]; clear>; pop {r4,pc}`
  with a separate pending byte set by REAPPLY (e.g. 0x944e8d = tan + 1, 0 = none; LK uses 0x944e84..0x944e8c).
  Optional; not needed for face / eyes / hair colour. Not designed in detail: if the gate bit is clear at
  the first stage the byte would linger until a later new-day, so clear it on the next title visit.

## 6. Verified vs inferred
V: every address and constant in sections 2-4 (raw disassembly); descriptor flags literal; read target and
size; order of callback vs write in `FUN_001d3720`; write tables 0x90b8c4/0x90b910/0x90b9a8/0x90b95c;
hook-site bytes 0x526520 = e3a00001, 0x526524 = e8bd8010.
I: that the dialogue state machine reaches `FUN_0023736c` -> `FUN_00304640` for this recept (object at
recept+0x168 not traced to its constructor; the descriptor pointer is stored at recept+0x16C by
`FUN_002383c0` and `FUN_0023736c` launches `*(obj+4)`); ScStage phase order; new-day gate.

## 7. Live reads that would settle the rest
| question | read |
|---|---|
| title pointer is in the save buffer | `*(u32*)0xAAF14C - *(u32*)0x95BF74` == 0xA0 + i*0xA480 |
| reload is the cause (without the fix) | bytes `*(0xAAF14C)+5..+8` show the edit during the menu and revert when the "saving" icon of "I'm ready" ends |
| fix works | same bytes keep the edit after the icon; `*(u32*)0x944e84 == 0`; garden_plus.dat offset 0xA0 + i*0xA480 + 5..8 has the new values |
| new-day at first stage | `*(u8*)0x9516A0 & 2` while the town loads; `*(u8*)(block+8)` before/after; `*(u32*)(block+0x8F34)` |
| busy flags | `*(u8*)0x951484`, `*(u32*)0x95148C`, `*(u32*)0x951490` during the icon (expect 1, 0, 0x89B00) |
