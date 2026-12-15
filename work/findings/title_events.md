# title_events — MSBF interpreter, SYS_Start event 7, player appearance at the title

All addresses USA Welcome amiibo. "V" = verified in raw disassembly/decompile, "I" = inferred.
Module addresses are written as `PlSelect+0xNNNN` = **file offset in ModulePlSelect.cro** (my scratch
loader maps file offset + 0xC00000; `scratch_title_events/cro.py`, full listing `plselect.asm`).

## 1. Summary
- The flow interpreter is `script::FlowSeq` (vtable 0x9097c8) on top of libms (`LMS_*` at 0x1594ec-0x159a0c).
  It calls an `IFlowRecept` object for BRANCH and EVENT nodes. Handlers return 0 = not handled,
  1 = handled, **2 = wait (same node is executed again next frame)**. Anything other than 2 advances to
  `next` in the same frame (the runner loops until a node waits).
- EVENT id is the u16 at node+0xA (my field `e`); the parameter is the u32 at node+4 (`b` | `c`<<16).
- Event 7 = "NPC-specific callback". For the title Isabelle the recept is `AcNpcSpPlSelect::TalkRecept`,
  which lives in **ModulePlSelect.cro (not patchable by code.ips)**. Its event-7 handler for SYS_Start is
  PlSelect+0x1A34 (jump table, params 0..0xC, anything else returns 0 = harmless no-op).
- BUT the module's dispatcher first calls the static `NpcSpTalkRecept` dispatcher **0x29d960**, which for
  event 7 calls `this->vt[0x140](this, b, c)`; PlSelect does not override that slot (static stub 0x29e0fc
  `mov r0,#0; bx lr`). If that call returns non-zero the module returns immediately. This is the hook.
- Current player save pointer during the dialogue: `FUN_002fb94c()` (= `*(u32*)0xAAF14C`). Appearance is
  at ptr+4: HairStyle +4, HairColor +5, **Face +6 (0..0xB), EyeColor +7 (0..5), Tan +8 (0..0xF)**.
- Tan is changed by the per-player new-day function `FUN_0020c03c(player, days)`: −1 per elapsed day
  (or +3−days if the "sun" flag player+0x570B bit1 is set). It runs from the new-day routine, which is
  triggered when the stage starts (ScStage) = after the title dialogue. A tan set at the title will be
  reduced by the days elapsed since the last new-day processing.
- Choice tags: group 15 types 0..4 = 2..6 options (no cancel), 5..9 = 2..6 options with B = last option,
  10 = special 8-slot picker. Max 6 options. All BRANCH conds 2..0xB run identical code.
- Number tag: `<4.13: idx 00>` prints Insert number slot idx (0..9), set with
  `Insert->vt[0x50](insert, value, idx)` (FUN_005ecff0).

## 2. MSBF interpreter (static, all V unless noted)

### libms
| function | meaning |
|---|---|
| 0x159984 | LMS_InitFlowchart: checks "MsgFlwBn", finds FLW3 (+0x10), FEN1 (+0x14), REF1 (+0x18) |
| 0x1597b0/b8 | LMS_GetFlowNode(flow, idx) = FLW3 + 0x10 + idx*0x10 |
| 0x1594ec | LMS_GetBranchTable(flow, idx) = FLW3 + 0x10 + nodeCount*0x10 + node[+0xE]*2 (only if type==2) |
| 0x1596f4 | LMS_GetFlowString(flow, off) = FLW3 + off (bounds-checked against section size) |
| 0x159610 / 0x159880 | entry-node index by label name (FEN1 hash lookup) |

### Node layout (16 bytes) — accessors at 0x7558f4..0x755ac0
| off | my name | meaning |
|---|---|---|
| +0 u8 | type | 1 MSG, 2 BRANCH, 3 EVENT, 4 ENTRY, 5 JUMP (0x755a80) |
| +1 u8 | sub | parameter-format tag, read by handlers through 0x755a8c |
| +2 u16 | a | never read by any accessor |
| +4 u32 | b,c | parameter. 0x755a98 returns the u32; 0x755a68 splits it: lo16 (`b`) -> *r1, hi16 (`c`) -> *r2 |
| +8 u16 | next | next node, 0xFFFF = end of flow (MSG/EVENT/ENTRY/JUMP) |
| +0xA u16 | e | MSG: msbt file id (0xFFFF none). BRANCH: condition id. EVENT: **event id**. JUMP: target flow file id (0xFFFF = local) |
| +0xC u16 | g | MSG: message index. BRANCH: case count |
| +0xE u16 | h | BRANCH: start index in the branch table |

`sub` values seen in all 3299 flows: EVENT sub=1 -> two u16 params (b, c); sub=5 -> the u32 is a
**byte offset from the start of the FLW3 section data to a NUL-terminated label string** (string pool
after the branch table; in SYS_Start the pool starts at 0x6B4 = 0x10 + 99*16 + 58*2); sub=6 -> u32 enum;
sub=0 -> no parameter (some BRANCH handlers still read the u32, e.g. cond 0x60, 0x1F, 0x81).
**Consequence for editing: adding N nodes and M branch-table entries moves the string pool by
16N + 2M bytes, so every sub=5 parameter must be increased by that amount.**

### FlowSeq (vtable 0x9097c8; base script::FlowEngine)
- `FUN_005d5430` = FlowEngine::step: on node change calls vt+0x1C (enter, 0x5f4908), then switches on
  type: 1 -> vt+8 (MSG 0x5f4014), 2 -> vt+0xC (BRANCH 0x5f3ab4), 3 -> vt+0x10 (EVENT 0x5f3a04),
  4 -> vt+0x14 (ENTRY 0x5f395c), 5 -> vt+0x18 (JUMP 0x5f4960). Engine fields: +0xC current idx,
  +0x10 next idx, +0x14 node ptr, +0x1C finished, +0x1E0 pending override of next (-1 none),
  +0x1E4 yield, +0x1E5 "wait on this node".
- EVENT (0x5f3a04): `r = recept->vt[0x10](recept, flow, &FlowNodeEvent)`; `+0x1E5 = (r == 2)`;
  if not waiting: next = pending(+0x1E0) if >= 0 else node.next (0xFFFF -> finished).
  Quote: `(code removed)`
- BRANCH (0x5f3ab4): `r = recept->vt[0xC](recept, &caseIdx (preset to caseCount), &node)`; 2 = wait;
  caseIdx >= count is replaced by 0; target = branchTable[caseIdx] (0xFFFF -> finished).
- MSG (0x5f4014): file id -> `FUN_001595a8(project+0x110, id)` -> message `g`; waits until the window
  is done, then next.
- JUMP (0x5f4960): e != 0xFFFF -> start flow file `e` at `next`; else local goto `next`.
- Runner `FUN_005fffc4` loops the sequence state function (table 0x8910f0, state 2 = 0x5f4628)
  `while (seq->+0x1E4 == 0)` -> several nodes run in one frame; only a "2" yields. (V: 0x60019c-0x6001a4)
- Recept pointer: `*(*(FlowSeq+0x20)+0x1C)` = the IFlowRecept sub-object (for NPC recepts = recept+0x7C).

### IFlowRecept (vtable 0x908cf0): +8 msg 0x5db288, +0xC branch 0x5d97a8, +0x10 event 0x5d908c
Both dispatchers scan a table of 12-byte entries `{u8 id; pad; PMF{fn, adj}}` and call
`fn(this + adj>>1, a1, FlowNode*)`.
- **EVENT base table 0x892664** (21 entries; prototype `int h(IFlowRecept*, flow*, FlowNode*)`):
  0,1 -> 0x5da4a4; **8 -> 0x5da378**; 9 -> 0x5da354; **0xA -> 0x5da554**; 0xB 0x5dbc20; 0xD 0x5db178;
  **0x10 -> 0x5da7e0**; 0x11 0x5db7f0; 0x12 0x5dbe80; 0x14 0x5dc528; 6 0x5db938; 0x16 0x5dcce4;
  0x5D 0x5dcfcc; 0x5E 0x5dc258; 0x62 0x5da578; 0x63 0x5dc2c0; 0x64 0x5d522c; 0xE 0x5db0c4;
  0x65 0x5dbd18; 0x66 0x5dc2a4. **7 is not in this table.**
  - 8 (sub must be 5): label string -> `FUN_005f4860(newSeq, label, 0)` pushes a nested sequence
    (node 12 passes "SYS_Start2", which is not a label of SYS_Start.msbf -> I: starts that flow file).
  - 0xA (sub 5): `idx = FUN_00159610(flow, label)`; if the EVENT node has no next -> `seq->+0x1E0 = idx`
    (goto); else pushes a nested sequence at idx (call, then continues at next).
  - 0x10 (sub 6): big switch on the u32 (0 -> `FUN_005dcac4(this, 0x2E)`, I: opens the clock-setting UI);
    uses `recept->+0x64` as a step counter and returns 2 while waiting.
- **BRANCH base table 0x8922c8** (77 entries; prototype `int h(IFlowRecept*, int* outCase, FlowNode*)`):
  2,4,6,8,0xA -> 0x5da230; 3,5,7,9,0xB -> 0x5db4c0 (byte-identical code); 0x10 -> 0x5da470;
  0x1F -> 0x5dcd78; **0x2B -> 0x5db66c (tan shade 0..7 of current player)**; 0x28 -> 0x5dbdf0 (calls the
  hair-style accessor); 0x2E -> 0x5dba28; 0x35 -> 0x5db9f0; full list in scratch notes below.
  - 2..0xB (choice result): `sel = (*(*(*(this+4)+4)+0x34c))->vt[0x18]()`; if sel < 0 or sel >= caseCount
    -> case = caseCount-1, else case = sel.
  - 0x2E: `p = *(0xAAF14C)`; case 0 if p && valid(p+0x55A6) && (p[0x5700] & 0x10) else case 1
    (SYS_Start node 78: case 0 -> "Mayor" greetings) -> the bit is the mayor flag (I).
  - 0x35: case 0 if `FUN_005c710c() && FUN_007165d0()==1` else 1 (meaning not analysed).
  - 0x1F: case = `FUN_00759260(save+0x4BE00) < param`.
  - 0x10: case = `FUN_0056b970()` (I: time-of-day slot; SYS_Start uses 6 cases).
- Derived dispatch chain for the title Isabelle (each level calls the one below first):
  `PlSelect+0x1860` (branch) / `PlSelect+0x1764` (event) -> NpcSpTalkRecept `0x29da30` / **`0x29d960`**
  -> NpcTalkRecept `0x23083c` / `0x23014c` -> base `0x5d97a8` / `0x5d908c`.
  - 0x52 and 0x60 are handled in the module (PlSelect+0x1998 / +0x1908): 0x52 = move-out search result
    (`u16 this+0x59A == 3` -> 0; else `this+0x5A6 != 0` -> 2; else 1). 0x60 (sub 0): param 1 ->
    `this+0x5C0 != 0`; param 2 -> `FUN_00537484() == 0`; param 3 -> `this+0x5C1 == 0`.
  - 0x81 is handled somewhere in 0x29da30/0x23083c (not analysed).

## 3. Event 7 in SYS_Start

### Dispatch (V)
```
PlSelect+0x1764: bl 0x29d960(this, flow, node)   ; static
                 movs r6,r0 ; bne return          ; non-zero -> done, module handler skipped
                 if eventId != 7 return 0
                 name = current flow name (FUN_00713a70(this) -> SafeString)
                 look up name in table {name,len,PMF} x4 at module BSS (built by PlSelect+0x4A88):
                   "SYS_Start", "SYS_Start2" -> PlSelect+0x1A34 ; "NPC_Reset_First" -> +0x20E0 ;
                   "NPC_Kotobuki_Start" -> +0x324C
                 return handler(this, flow, node)
0x29d960 (static NpcSpTalkRecept): r5 = FUN_0023014c(this, flow, node)   ; NpcTalkRecept + base table
                 if r5 == 0 && eventId == 7:
                     FUN_00755a68(node, &b, &c)
                     r5 = this->vt[0x140](this, b, c)        ; 0x29da0c..0x29da14
                 return r5
```
`FUN_0023014c` returns 0 for event 7 here: base table has no 7; `FUN_0023877c` only acts when recept
flag byte +0x224 bit6 is set and then only for params 10/11/12 or flows named NNPC_Sp_Game01/03.
(I: bit6 is clear for PlSelect, since the module handles 0xA..0xC itself.)

### Module handler PlSelect+0x1A34 — `int h(TalkRecept* this, flow*, FlowNode* node)` (not patchable)
Requires sub == 1; `b` indexes a 13-entry jump table; `b >= 0xD` -> returns 0.
| b | code | what it does |
|---|---|---|
| 0 | +0x1AB0 | first call: fade/setup (`FUN_0027e670(this+0x278)`), then runs system task 2 via `FUN_002383c0`; returns that result (2 while busy, 1 when done) |
| 1 | +0x1B68 | `p = FUN_002fb94c()`; if p: `FUN_00309fbc(save+0xA0, p)`, `FUN_005b522c(...)`, `FUN_0027e1bc(1, (s8)this[0x5C0])`, `FUN_006154ac` -> enters the game; returns 1 |
| 2 | +0x1BD8 | starts flow "SYS_Network" entry 0xB (move-out search), result later read by cond 0x52 |
| 3 | +0x1C58 | starts flow "SYS_Save" entry 4 |
| 4 | +0x1CD4 | `FUN_00304c68(0x61,1,0,1,1)` scene change (back to title); returns 1 |
| 5 | +0x1CFC | system task `c==1 ? 0x2E : 0x25` (delete town / related) via `FUN_002383c0(this, id, "SYS_Start", ...)` |
| 6 | +0x1D7C | system task 0x28 (demolish house) |
| 7 | +0x1E18 | builds a dynamic choice (unused by SYS_Start) |
| 8 | +0x1E68 | -> PlSelect+0x2300 |
| 9, 0xC | +0x1E84 / +0x1FD8 | camera/fade move, returns 2 until `(*(this+0xF0)+0x78)[0x4DC]` is set |
| 0xA | +0x1F74 | cancels the network search (`this+0x59A`), waits |
| 0xB | +0x1FA8 | `*(0x9C9FD2)=1`, scene change 0x9C; returns 1 |
Results for later BRANCH nodes are plain fields of the recept (this+0x59A, +0x5A6, +0x5C0...) read by
the module's branch handler. Multi-frame params keep a step counter at `this+0xE0` (or
`*(this+0x24C)+0xE0`).

### Hook recipe (static, V from raw bytes)
Largest `b` used with event 7 in all 3299 flows is 0x24, so `b >= 0x100` is free.

Option A — in the dispatcher:
```
0x29da00: e5940000  ldr  r0,[r4]
0x29da04: e1dd20b4  ldrh r2,[sp,#4]      ; c
0x29da08: e1dd10b0  ldrh r1,[sp]         ; b
0x29da0c: e5903140  ldr  r3,[r0,#0x140]
0x29da10: e1a00004  mov  r0,r4
0x29da14: e12fff33  blx  r3              ; <- replace with  bl CAVE
0x29da18: e1a05000  mov  r5,r0           ; return value
0x29da1c: add sp,#8 ; mov r0,r5 ; pop {r4,r5,r6,pc}
```
At CAVE: r0 = r4 = recept, r1 = b, r2 = c, r3 = original virtual, r6 = FlowNode wrapper
(`[r6,#4]` = raw 16-byte node), lr = 0x29da18. Free: r0-r3, ip (r5 is overwritten at 0x29da18).
```
CAVE: cmp  r1,#0x100
      bxlo r3                 ; stock behaviour, returns to 0x29da18
      push {r4,r5,lr} ... bl 0x2fb94c ; cmp r0,#0 ; strbne <val>,[r0,#6|7|8] ...
      mov  r0,#1              ; handled -> flow goes to `next` in the same frame
      pop  {r4,r5,pc}
```
Option B — one-instruction entry hook on the stub `0x29e0fc: e3a00000 mov r0,#0` (-> `b CAVE`;
r0 = recept, r1 = b, r2 = c, lr = 0x29da18; cave does `cmp r1,#0x100; movlo r0,#0; bxlo lr`). The stub is
slot +0x140 of NpcSpTalkRecept (0x8f0d40), AcNpcSpTourDesk (0x8fa8ac) and of the module classes that do
not override it (PlSelect: vtable word at PlSelect+0x6878 relocates to 0x29e0fc).
Both hooks are shared by every special NPC; the `b >= 0x100` test is what keeps them inert elsewhere.
Return 1 = handled and continue; return 2 = call me again next frame; return 0 = falls through to the
module handler, which returns 0 for b >= 0xD (also continues).

## 4. Selected player and appearance bytes

- `FUN_002fb94c()` (V): `FUN_00607bdc() ? 0 : *(u32*)0xAAF14C`. Writers of 0xAAF14C:
  `FUN_005c3958` / `FUN_005c4cdc` (`= FUN_002fb96c(saveIdx)`), cleared in `FUN_005c4408`.
  `FUN_002fb96c(i)`: local slot -> `FUN_002fae84() + 0x20 + i*0xA480` (`FUN_002fae84` = `*(0x95BF74)+0x80`),
  i.e. file offset 0xA0 + i*0xA480 of garden_plus.dat — a pointer **into the live save buffer**.
- Valid during the dialogue (V by use, the caller that sets it at the title was not traced):
  cond 0x2E on the very first SYS_Start node reads `*(0xAAF14C)`; module param-1 handler calls
  `FUN_002fb94c()` and feeds it to the enter-game code; the module also reads `*(0xAAEF18+0x234)` directly
  (PlSelect+0x283C). Current player slot index: `FUN_00305f44()`.
- Tag 5.0 prints the Insert name slot (Insert+0x1904, getter vt+0x218 = 0x75ba08); it is filled with
  `Insert->vt[0x6C](insert, wstr)` (0x5eca4c). The caller for the title was not traced.
- Offsets (V): accessors take `Player_Appearance* = player+4`:
  `0x712c18` hair style `[+0]` (<0x22), `0x712c38` hair colour `[+1]` (<0x10), `0x712c08` face `[+2]`
  (<0xC), `0x712c28` eye colour `[+3]` (<6), `0x712c48` tan shade `= [+4] < 0x10 ? [+4]>>1 : 0` (0..7).
  Player-model setup `FUN_001cef5c(model, player+4, ...)` calls all of them; cond 0x2B does
  `FUN_00712c48(FUN_002fb94c() + 4)`. So relative to `FUN_002fb94c()`:
  **+4 HairStyle, +5 HairColor, +6 Face, +7 EyeColor, +8 Tan (byte; +9 unused by the code read)**.
  Vapecord's 0xA4.. are file offsets of player 0 (block starts at 0xA0 with Checksum1).
- Checksum (V): `*(u32*)player = crc(player+4, 0x6B84)`. Verified only by `FUN_0071a310` <- `FUN_00757f78`
  <- `FUN_00757c3c` <- save-load `FUN_001d3d14`; rewritten by `FUN_0071a2b0`/`FUN_00712bac` on save
  (`FUN_00757f08`, callers 0x1b83xx-0x1b97xx). Nothing between title and game re-verifies it (I).
- Cached copies: the in-game player model caches the shade at model+0x1C0 and the appearance pointer at
  model+0x1C4 (model = playerActor+0x1B4), but it is built from the save when the stage loads, after the
  dialogue. The player-select models already on screen are not rebuilt (cosmetic, I). TPC photo is a
  stored JPEG (player+0x57D8) and keeps the old look.

### Tan update (V)
`FUN_0020c03c(player, days)`, F = player[0x570B] bit1:
```
days == 0 : nothing
days  > 0 : tan = clamp(F ? tan + 3 - days : tan - days, 0, 15)
days  < 0 : if F: tan = clamp(tan + 2, 0, 15)
then F = 0
```
Called only from `FUN_0020c18c(player, days)` (also sets bed-head hair 0x10/0x21 when days >= 15), which
is called only from Thumb `0x1187cc playerNewDay(player, days)`: adds `days` to player+0x8F34/+0x8F38 and,
**only if player == FUN_002fb94c()**, calls `FUN_0020c18c(player, player[0x8F34])` then zeroes +0x8F34.
`0x1187cc` <- `FUN_0027aac0` (loop over 4 players) <- Thumb new-day routine `0x114d00` (call at 0x1043ea)
<- `ScStage` vtable+0x48 `FUN_006113f4` (0x611468, once per stage start), `FUN_005cc5c4` (0x5cc64c) and
Thumb `0x116cf4` (from the task table 0x88f2c4).
I: the new-day pass for the selected player runs when the town stage starts, i.e. after the dialogue
(it must, the dialogue can still change the clock). So a title-set tan loses 1 per elapsed day.
Who sets the sun flag (player+0x570B bit1) was not found.
Simplest way to make a title-set tan permanent: `0x20c03c: e2802c57 -> e12fff1e (bx lr)` (also disables
natural tanning); otherwise compensate in the cave.

## 5. Choice system (V)
TalkSeq tag dispatch `FUN_005fb8a0`: group table 0x8919b4 (8-byte PMFs, groups 0..20), group 15 ->
`FUN_005fa420` -> type table 0x891f9c (11 types). Tag info struct: +4 group, +8 type, +0x10 data ptr,
+0x14 data size.
| type | handler | options | data | cancel (B) |
|---|---|---|---|---|
| 0 / 1 / 2 / 3 / 4 | 0x5f9f7c 0x5fac1c 0x5fac28 0x5fac34 0x5fac40 | 2 / 3 / 4 / 5 / 6 | 4 / 6 / 8 / 10 / 12 bytes | none (`choice+0xC0 = -1`, `+0xC4 = 0`) |
| 5 / 6 / 7 / 8 / 9 | 0x5fb670 0x5fb67c 0x5fb688 0x5fb694 0x5fb6a0 | 2 / 3 / 4 / 5 / 6 | same | `choice+0xC0 = count-1`, `+0xC4 = 2`: last option is the cancel option |
| 10 | 0x5faf7c | 8 slots, text only for slots 0 and 3, `choice+6 = 1` | 0 bytes | special analogue picker, not a menu |
- Parser `FUN_0075a048(tag, options, cancelOut, count, f1, f2)`: data = one u16 per option, stored in
  option+4, values > 0x2E become 0 (meaning not analysed; 0 everywhere in SYS_Start; msg 0x1A uses
  0x15 / 0x28). Option texts are the following `count` lines. Option struct = 0xAC bytes at
  `*(choice+0xC)`; choice object = `*(talkCtx+0x34C)`.
- Usage counts in the ROM confirm sizes: 15.1 x257 (6 bytes), 15.6 x499 (6), 15.4 x6 (12), 15.9 x18 (12).
- Result: `choice->vt[0x18]()` (ChoiceStandardWin 0x75b170 = `choice[0x5E0]`). BRANCH cond used by the
  stock flows: A-types 2,4,6,8,0xA and B-types 3,5,7,9,0xB for 2..6 options (cond = 2*(n-1) + isB), but
  all ten ids run the same handler, which takes the case count from the node. Selection < 0 or
  >= caseCount -> last case.
- "Cancel = last case" is therefore a property of the tag type (5..9), I for the exact B-button path
  (`choice+0xC0/+0xC4` consumers not read).

## 6. Dynamic text (V unless noted)
Text inserts live in one `script::Insert` object (TalkInsert vtable 0x908884); tag handlers call a
getter virtual and print the returned string slot. From an event handler:
`ctx = *(*(recept+0x80)+4)` (may be 0), `insert = *(*(ctx+0x354)+4)` (same chain as base event 0x10,
`FUN_005da7e0`; in the hook `recept` = r4).
| tag | data | getter (vt off) | storage | setter |
|---|---|---|---|---|
| **4.13** | 2 bytes, byte0 = idx < 10 | +0x1F8 0x75bb24 | insert+0x448+idx*0x44 | **vt+0x50 `FUN_005ecff0(insert, int value, int idx)`**: negative -> 0, formatted by `FUN_005f6eb0(.., value, 4, 0, 4)` (plain decimal of any length, no commas: the first 4 is only a padding width). No bounds check on idx |
| 4.16 / 4.17 | idx < 10 | +0x204 / +0x208 | +0xE20 / +0x10C8 | vt+0x5C hour (0..23, 12h/24h aware) / vt+0x60 minute (0..59, 2 digits) |
| 4.14 / 4.15 | idx < 10 | +0x1FC / +0x200 | +0x6F0 / +0xA88 (0x5C each) | vt+0x54 month name (1..12) / vt+0x58 day name (1..31) from STR_Month / STR_Day |
| 4.6-4.12 | idx < 16 | +0x1F4 0x75b980 | +8+idx*0x44 | vt+0x4C `FUN_005ec9fc(insert, srcSlot, idx)` |
| 5.0 / 5.5 | none | +0x218 / +0x22C | +0x1904 / +0x1B90 | vt+0x6C / vt+0x70 `(insert, wstr)` |
| 5.14-5.21, 5.24, 5.29-5.31, 5.33 | idx < 10 | +0x24C.. | string arrays (+0x20EC, +0x281C, +0x2F4C, +0x3514 "STR_Food", +0x38AC "STR_Music", +0x3C44, +0x4838, +0x5030, +0x54B8) | per-array "fill if empty" virtuals (slots 77-95); assign directly with `slot->vt[0x14](slot, wstr)` |
4.13 is used 39 times in the ROM (always 2 data bytes); SYS_Start uses none of the indexed slots.
Alternative without a number tag: BRANCH cond 0x2B gives the tan shade 0..7 as the case index.

## 7. Open questions (need a live test)
1. Whether recept flag +0x224 bit6 is set for PlSelect (only matters for stock params 10..12).
2. Exact moment the new-day pass runs for the selected player (expected: stage start after the dialogue).
3. Number format of 4.13 for small values ("3" vs padded) and whether an unset slot prints nothing.
4. That nothing re-verifies the player checksum between the dialogue and the first save.
5. Which label/flow event 8 resolves "SYS_Start2" against.
