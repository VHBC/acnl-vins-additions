# talk_end_quiet: end the villager talk at the first choice with no goodbye line

USA Welcome amiibo, code.bin. Static research only. **V** = read in raw disassembly (`tools/xr.py`) or the
decompile. **I** = inferred. Builds on talk_button.md and title_events.md.

## 1. Summary / recommendation

* The talk is driven by **two** singletons under the talk manager `M0 = *(u32*)0x95deac`. One is the message window
  state machine `T = *(M0+0x14)`. The other is the **flow runner `R = *(M0+0x18)`**, which holds up to 4 nested
  `FlowSeq`s. The villager's lines come from R. Each MSG node posts a request into T, then waits until T has shown it.
* **Recommended: keep the forced cancel, and in the same tap call the game's own "abort all flows" function
  `FUN_006002b8(R)`.** It sets `seq+0x1e7 = 1` on every seq slot. On the next runner tick every seq goes straight to its
  END state without running another node, so no BRANCH, no goodbye MSG and no EVENT runs. The runner's normal end path then
  closes the window (`T[0x1d]=1`, state 6 close animation, reset to state 0). The NPC recept sees "flow idle + window idle"
  and finishes the talk exactly as after a normal last line. Stock code does this too: the NPC "interrupt and
  start another flow" path calls `FUN_006002b8` at 0x238034 (in 0x237fcc) and 0x3303f0 (in 0x330390).
* The forced selection `*(s32*)(C+0x1270) = cancel` is still needed. It is what moves T out of the choice state (5). The
  runner's end path waits for T to reach state 8 (or 7) before it closes the window.
* Change to the blob: 2 lines at the tap, plus an optional stricter wait condition (§6). No code cave and no patch to the
  executable.

## 2. How a talk runs (V unless marked)

### 2.1 Per-frame order: `FUN_005e9c10(M0)` (called from 0x5e9dfc, `M0 = *(0x95deac)`)
```
R = *(M0+0x18);  table 0x891110[R[0x20]](R)     // R[0x20]=0: run flows 0x5fffc4, =1: end path 0x5ffedc
T = *(M0+0x14);  FUN_00603e80(T)                 // window state machine
if (T[4]) { FUN_005fc558(*(T+0x340)); FUN_005e77e0(*(T+0x34c)); }   // window + choice (SelectWindow) update
(*(T+0x364))->vt[0x94]()                          // current recept update (NPC: 0x23a7e0)
```
So the flow runner always runs **before** T and before the choice window in the same tick. Disassembly 0x5e9c10..0x5e9c44:
`ldr r0,[r0,#0x18]; ldr r1,=0x891110; ldrb r2,[r0,#0x20]; add r1,r1,r2,lsl#3 ... blx r1`.

### 2.2 Window state machine T (dispatcher 0x603e80; exec 0x891010, exit 0x891058, enter 0x890fc8; T[4] state,
T[5] next (9 = none))
| st | exec | enter | meaning |
|---|---|---|---|
| 0 | 0x602360 (nop) | 0x602618 (nop) | idle |
| 1 | 0x602364 | 0x60261c | load next request (T+0x360 → T+0x35c), → 2 (open) or 4 |
| 2 | 0x602094 | 0x6020b8 | window open animation, `T[6]=5` → 4 |
| 3 | 0x602f04 | 0x603298 | page wait (A / touch) |
| 4 | 0x602d6c | 0x60325c | text display |
| 5 | 0x602b34 | 0x603204 | **choice** |
| 6 | 0x602234 | 0x602294 | **window close animation**. When done: `T[6]==5 \|\| T[0x1d]` → `FUN_00603d04` (full reset, → 0), else → 7 |
| 7 | 0x60335c | 0x6033b4 | window closed, talk paused. A pending request → 1 |
| 8 | 0x602994 | 0x602a8c | **message done, window kept open, waiting for the next request** (`T[0x1c]` + new request → 1; `T[0x21]` (choice pending) → 5) |

Choice exit (0x602b34, after `C->vt[0xc]()` = decided): `FUN_0060351c(T, opt[0], 0)` posts a type-2 request whose id is
`opt[0]`. That id is **0** for both dynamic options (`FUN_005e3550` stores `(code removed)` at +0x10 → opt+0) and msbt-tag
options (`FUN_0075a048`: `(code removed)`). An id of 0 counts as an empty request (`FUN_0075ad18`: type bit 2 and id 0 → returns 1).
Then `recept->vt[0xa8](recept, opt, sel)` and a ≤14-frame wait (`T+0x24`, set to 0xe when `FUN_005c8460(opt[1],0)==0`).
Then **`FUN_006033b8`**: `recept->vt[0xac]()`, request empty, `T[0x20]==0` → **state 8**, `T[0x21]=0`.
T API used by recepts: `FUN_00602144(T,rcpt)` owner, `FUN_00602938(T,closeAfter)` start (T[0x20]),
`FUN_00603e64(T)` T[0x1c]=1, `FUN_006021d0(T)` release owner, `FUN_00603d04(T)` reset.
Idle tests: `FUN_0075d0f0(T)` = `T[4]==0 && FUN_0075ad18(T+0x360)` (V, 0x75d0f0).

### 2.3 Flow runner R (ctor 0x6002e4)
* `R+4..R+0x10` = 4 preallocated FlowSeq (0x1e8 bytes, vtable 0x9097c8). `R+0x14` = depth, `R+0x18` = current seq
  (0 = none), `R+0x20` = runner state, `R+0x24..` = the **shared MSG sub-state** "Msg" (`seq+0x24 = R+0x24`; Msg[0] =
  IFlowRecept, Msg[1] = recept (its +4 = T), **Msg state byte = R+0x2c**), `R+0x7c` = end phase, `R+0x80/84/88` =
  pending "replace flow" (`FUN_0060028c`).
* Seq states (exec 0x8910f0, enter 0x8910d0; seq+0x28 state, +0x29 next): 0 idle 0x5f4000, 1 start 0x5f4544,
  2 run **0x5f4628**, 3 end **0x5f3f08**.
  * 0x5f4628 (raw): `ldrb r0,[r0,#0x1e7]; cmp #0; bne skip_step; bl 0x5d5430 ...; skip: ldrb [r4,#0x1c]; cmpeq
    [+0x1e7]; movne #3; strbne [r4,#0x29]`. **`+0x1e7 != 0` = do not run the node, go to END.** `+0x1c` = finished.
  * 0x5f3f08 END: `if (!seq[0x1dc]) IFlowRecept->vt[0x24]()` (flow-end callback, villagers: 0x772dc4 = per-flow-name
    end handler from the table at 0x984cc0), reset, `+0x1e6 = 1` (done), `+0x29 = 0`.
* Runner run 0x5fffc4: loops the current seq. On `+0x1e6` it pops to the parent (depth−1; 0 → `R+0x18 = 0`). If the stack
  is empty: `R+0x7c = 1; R+0x20 = 1` (→ end path).
* **End path 0x5ffedc** (raw 0x5ffedc..0x5fffa0):
  * phase 1 (`R+0x7c==1`): wait until `T[4]==8 && T[6]==5` → `T[0x1d]=1; T[5]=6` (close), or `T[4]==7` →
    `FUN_00603d04(T); T[5]=0`. Then `R+0x7c=2`.
  * phase 2: when `T[4]==0 && FUN_0075ad18(T+0x360)` → clears `R+0x24/28`, **`R+0x2c=0` (Msg state)**, +0x30/34 = −1,
    strings, `R+0x7c=0`, `R+0x20=0`.
* MSG node 0x5f4014 + Msg sub-states (table 0x8910a0): 1/2 post the request (`T[0x20]=0`, `T[5]=1`), 3 = wait
  (`0x5f355c`: T idle → 4 (done, reset Msg) / T state 8 or 7+request → 5 (done, window kept)). The flow advances only from
  4/5. While T is in state 5 (choice) the MSG node keeps waiting.
* Dynamic choices (e.g. AcNpcNml EVENT 7 b=0, 0x636554: two `STR_Select_Talk` options, `FUN_006039ec(T,2,1)` = cancel 1)
  wait in the EVENT node until `FUN_0075ce84(T)` = `T[0x21]==0`, which only becomes true in `FUN_006033b8`.
  Their step counter `recept+0xe0` (= IFlowRecept+0x64) is zeroed on every node change by 0x5f4908
  (`(code removed)`), so a stale value from an aborted node is cleared at the next talk's first node.

### 2.4 The villager flow is nested (V)
`NNPC_Talk_Seq.msbf`: `EVENT 8 "NNPC_Approach"` → `BRANCH 0x45` → `EVENT 8 "NNPC_Re"` → `BRANCH 0x45` →
`EVENT 8 "NNPC_Ai"`. EVENT 8 pushes a new seq (`FUN_005f4860`). **Ending only the current seq (`+0x1c = 1`) would let the
parent continue** to the next sub-flow. `FUN_006002b8` marks every slot, so the whole stack ends.

### 2.5 How the NPC side finishes (V, 0x23bb48..0x23bbb4 in `FUN_0023b9dc`)
```
if ((recept+0x84 == 0 || FUN_0075cd14(R))        // R[0x18]==0 && R[0x2c]==0
    && !(recept[0x100] & 2)
    && (recept+4 == 0 || FUN_0075d0f0(T))) {      // T idle
    recept->vt[0x118]();                          // AcNpcNml: 0x761bcc (table read by personality, no side effect)
    FUN_0052c790(*(recept+0xf8));                 // mode 1/2 active and npc+0x54 == mode+0x14 → mode+0x1a = 1
    FUN_00813b80(recept+0x100, 0);
}
```
`mode+0x1a = 1` is the "talk finished" step of the mode-1/2 object at `*(0x9516a0+0xc)`. The mode handler then ends the
mode, and `FUN_0052be40()` becomes 0xe. This is pure polling of R and T. Nothing depends on which flow nodes ran, so an
aborted flow ends the NPC talk the same way a normal one does.

## 3. The options compared

| option | verdict | why (V) |
|---|---|---|
| (a1) flow "goto end": `seq+0x1e0 = 0xffff` | **no** | 0x1e0 is used as a node index. `FUN_001597b0` has no bounds check (`ldr r0,[r0,#0xc]; ldr r0,[r0,r2,lsl#4]; add r1,#0x10+idx*16`), so 0xffff becomes a garbage node pointer |
| (a2) `seq+0x1c = 1` on the current seq | partial | it ends only that seq. The parent `NNPC_Talk_Seq` resumes at its BRANCH and can start `NNPC_Re`/`NNPC_Ai` |
| **(a3) `FUN_006002b8(R)` + forced cancel** | **yes** | every seq → END on the next runner tick. The stock end path closes the window and resets. Same function as the stock interrupt (0x238034) |
| (b) put T into state 6 directly (`T[0x1d]=1; T[5]=6`) | no | the flow is still alive. After T resets, its MSG wait (Msg state 3) sees T idle and continues to the goodbye MSG, which reopens the window |
| (c) a choice value that ends the talk | none | the flows branch on the case. There is no generic "end" case |
| (d) fast-forward the goodbye | no | the window would still open and flash the text, and the flow keeps running any later nodes |

## 4. Order of operations after the tap (V except durations)
1. Tap frame: `C+0x1270 = cancel`, `FUN_006002b8(R)`.
2. Next manager tick, **runner first**: the current seq has `+0x1e7` → END (`IFlowRecept->vt[0x24]`) → pop. The parents
   end the same way (same or later ticks). Stack empty → `R+0x20=1, R+0x7c=1`.
   No node runs, because T is still in state 5 and the MSG/EVENT wait can only finish after `FUN_006033b8`.
3. Same tick: SelectWindow update 0x208568 takes the forced index. T state 5: `vt[0xa8]`, ≤14 frames, `FUN_006033b8` →
   `vt[0xac]` → **state 8** (the request is empty because opt[0] == 0).
4. End path phase 1: `T[0x1d]=1`, state 6. The window-close animation runs (the same visual as the end of any talk, I).
   Then `FUN_00603d04` → state 0.
5. Phase 2: R cleared (Msg state 0), `R+0x20=0`.
6. NPC recept tick: R idle and T idle → `vt[0x118]`, `FUN_0052c790` → mode+0x1a=1 → the mode ends → the player is back to
   idle (state 6). Our existing TB_WAIT_END opens the interactions window.

## 5. Risks

| risk | assessment |
|---|---|
| NPC stuck in its talk pose / refuses the next talk | Low (I, strong). The recept finish is polling only (§2.5), and abort reaches the same END state 0x5f3f08 as a normal end. The game itself aborts mid-talk flows (0x237fcc / 0x330390). |
| Stale abort flag on the next talk | None (V). Every seq start clears `+0x1e7`: `FUN_005f4860` (used by `FUN_006001f0`, EVENT 8 0x5da404, the runner push 0x600180) and the push branch in 0x5fffc4. |
| Stale Msg state (R+0x2c = 3) | None (V). End-path phase 2 zeroes it before `FUN_0075cd14(R)` can report idle. |
| Stale recept step counter (+0xe0) from an aborted EVENT 7 | None (V). It is zeroed at every node change (0x5f4908). |
| Runner end path waiting forever | Only if T went 5 → 6 → 0 without passing state 8/7, which happens when `T[0x20]` (close-after) = 1. MSG posts set `T[0x20]=0` (0x5f35cc/0x5f3794), so in a flow talk it is 0 (V for MSG-driven talks; I that no villager top choice is shown with closeAfter=1). The 1800-frame watchdog already in TB_WAIT_END covers it. If it ever fires, check `R[0x20]==1 && R[0x7c]==1 && T[4]==0`. |
| Skipped flow EVENTs in the cancel branch (friendship, "talked today", expressions) | Accepted. Per-flow end callbacks (0x772dc4 table) still run, because they belong to END. |
| Camera / player talk state | Restored by the mode end, which runs the same as in a normal talk (I). |
| Villager stays facing the player | After the mode ends the villager is back on its normal AI, as after a stock "Never mind" talk, only sooner. It may stand briefly and then walk off while our window is open (I, not traced in the AI). Keeping it in place would need the talk mode kept alive, which is not covered here. |
| Choice not built from a flow (single message, R idle) | `FUN_006002b8` only sets flags on idle slots, which is harmless. T then closes by itself after the choice. |

## 6. Pseudo-C (replaces the forced-cancel part of `talk_button_tick`)

```c
#define TALK_MGR()   (*(u8 **)0x95deac)
#define flow_abort   FN(0x6002b8, void, void *)          /* stock: set seq+0x1e7 on all 4 runner slots */

    case TB_IDLE:
        if (want) {
            u8 *t = (u8 *)TOUCH; s16 x = *(s16 *)(t + 0xa), y = *(s16 *)(t + 0xc);
            if (t[0] && t[1] && x >= 3 && x < 64 && y >= 45 && y < 76) {
                u8 *R = *(u8 **)(TALK_MGR() + 0x18);            /* flow runner */
                tb_npc = npc; tb_vil = vil;
                s32 idx = *(s32 *)(C + 0xc0); if (idx < 0) idx = *(s32 *)(C + 8) - 1;
                *(s32 *)(C + 0x1270) = idx;      /* close the bubble through SelectWindow (T leaves state 5) */
                if (R) flow_abort(R);            /* no further flow node: no branch, no goodbye */
                touch_clear((void *)TOUCH);
                btn[0xb7] &= ~1;
                tb_state = TB_WAIT_END; tb_timer = 0;
            }
        }
        break;
    case TB_WAIT_END: {
        u8 *m = TALK_MGR();
        u8 *T = m ? *(u8 **)(m + 0x14) : 0, *R = m ? *(u8 **)(m + 0x18) : 0;
        int talk_idle = (!T || T[4] == 0) && (!R || R[0x20] == 0);
        if (talk_idle && mode_cur() == 0xe && pl[0x1a9] == 6 && FN(0x723ad4, int, void *)(pl + 0x68)) {
            ...unchanged...
        }
        if (++tb_timer > 1800) tb_state = TB_IDLE;
        break; }
```
The order of the two writes does not matter. Both are flags consumed in the next manager tick, and the runner runs before
the choice window in that tick (§2.1). It also does not matter whether `hook_player_exec` runs before or after the manager
tick in a frame.

## 7. Verified vs inferred
| claim | status |
|---|---|
| `R = *(M0+0x18)`, runner before T and the choice in the tick | V (0x5e9c10) |
| `FUN_006002b8` sets `+0x1e7` on R+4..R+0x10; 0x5f4628 skips the step and goes to END | V (raw) |
| Stock callers of `FUN_006002b8` mid-talk (0x238034, 0x3303f0) | V |
| Choice → state 8 with an empty request (opt[0]==0) | V (0x602b34, 0x6033b8, 0x5e3550, 0x75a048, 0x75ad18) |
| End path closes the window and clears R incl. Msg state | V (0x5ffedc raw) |
| NPC recept finish = polling R/T idle → `FUN_0052c790` → mode+0x1a=1 | V (0x23bb48..) |
| Mode end restores camera/player like a normal end | I |
| Villager behaviour right after the end (stands / walks off) | I |
| No villager top choice uses closeAfter=1 | I |

## 8. Live tests
1. Tap Interact at "What's new? / Never mind": the bubble closes, the window closes without any further line, then our
   window opens. Over RPC watch `T[4]` (5 → 8 → 6 → 0), `R[0x20]` (0 → 1 → 0), `R[0x7c]`, `FUN_0052be40()`.
2. Close our window and talk to the same villager again: a normal greeting and menu (checks for no stale abort/Msg state).
   Then talk to another villager and to a shop NPC.
3. Repeat at a villager that started the talk itself (mode 2), and indoors in a villager house.
