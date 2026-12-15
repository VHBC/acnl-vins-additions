# kiss_alt_design: a kiss that does not break the villager's AI

USA Welcome amiibo. Static research only. Nothing was run, built or edited. **V** = read in raw disassembly (`tools/xr.py`,
or capstone on `work/mods/Outdoor_01000000.bin`, which is ModuleOutdoor.cro loaded at base 0x1000000, so **image address =
0x1000000 + CRO file offset**). **I** = inferred. Builds on villager_kiss.md, villager_hold_anim.md, interaction_rules.md,
talk_end_quiet.md and title_events.md. (Worked out with throwaway scripts: an EVENT survey of all NNPC flows and a
disassembler for the Outdoor image.)

## 1. Summary / recommendation

* **One correction to villager_hold_anim.md §2.3 changes the picture.** The town villager is class **`AcNpcOut`**, not
  plain AcNpcNml. Its vtable is image **0x10982b8** (RTTI "8AcNpcOut"), and it **overrides vt+0x144 with the town AI
  brain (image 0x10612a8)** (V). So the AI does run from the NPC execute `FUN_0057a474`. Each frame that function picks
  exactly one "brain" (V, 0x57a8f0..0x57a99c):
  ```
  if      (npc[0xb07] & 0x40)  vt+0x14c (talk brain)            -> true: FUN_0052c790 (end talk)
  else if (npc[0xb07] & 0x20)  recept(+0x660)->+0xf8 callback    (player-started talk)
  else if (*(npc+0x964) == 0)  vt+0x144 = AcNpcOut AI brain       ; FUN_00303fb4(flags, 0x15, 0)
  else                         (*(npc+0x964))->vt[0]()  -> true: *(npc+0x964) = 0     (OVERRIDE DELEGATE)
  then FUN_006edda0(npc+0x78)  (controller: pending request -> enter, update)
  ```
* **Why the kiss probably kills the AI (I, strong).** The AI's behaviour states wait on their own actions. For example, a
  walk state does `if (npc[0xa8] == 1 && ctrl[0x4dc]) next; else return;` (V: image 0x1073204, 0x1072034. The same
  pattern for 0xD at 0x106f548 and for 4 at 0x10706c4). Nothing in these states notices a different action. The kiss/hold
  keeps the brain **running** while a priority-2 action swallows every AI request. If the brain had already asked for a
  walk when the hold took over, that state waits for "walk finished" forever. This happens on the frame the talk bits
  clear: the brain runs inside the execute **before** the blob's `hold_tick` gets a chance (V for the order inside the
  execute; I for the exact interleaving with the blob tick). The two-step idle release cannot fix it, because the state
  is waiting for action 1, not for an idle. It is a race, which fits "after a couple of kisses". "Cannot be talked to"
  is then the stuck state refusing talks (I, not traced).
* **Recommended (candidate B, §3): borrow the game's own AI-suspension slot, the override delegate `npc+0x964`.** It is
  what the stock hit-by-net reaction uses (`FUN_00579224` installs `FUN_00579c9c`). While it is set, **the AI brain is not
  called at all** (V), so no AI request is ever lost and no priority fight happens. Every kiss request then uses
  **priority 0**, as the stock reaction does. When our function returns 1, the execute clears the slot itself and the
  brain resumes on the next frame from exactly the state it had (V). Install it **at the Interact tap, while the talk is
  still running**. The execute checks the talk bits before the delegate, so it stays dormant until the talk ends. The
  first post-talk frame then goes to us, not to the brain (V). For the AI this is the same as a talk that simply lasted
  longer. This change also replaces the priority-2 hold, `release_tick` and the race.
* **Most "stock" alternative (candidate A, §4): do the kiss inside a talk**, the way the game's gift demos animate the
  villager (the "TalkDemo" at recept+0x118, events 0x17..0x29, priority-0 actions, e.g. the villager eating your gift).
  You open a talk with the villager as "Ask to hang out" does. A new BRANCH 0x60 node is answered by the existing
  `c_npc_branch` hook, and it **returns 2 (wait) each frame** while the kiss plays. The flow then ends and the stock talk
  end hands the villager back (V for the town recept reaching the hook and for 2 = wait). It costs more: flow edits plus
  two new lines per personality. The player's own Love reaction cannot run inside a talk.

## 2. What was checked in the stock paths (c)

| path | what it is | use for the kiss |
|---|---|---|
| `FUN_0063ce1c` (NNPC_Approach) | a **BRANCH handler** of the Approach flow (cond id `FUN_007559ac`, param `FUN_00755a98`; case 3 = quest offer switch). It drives no animation (V) | none. It shows that flow branches are the talk's decision points |
| `FUN_0063cb74` | gift bookkeeping in the talk recept: stores the given item in the villager slot (+0x249a), recept+0x270/0x27a/0x130 (V) | none |
| **TalkDemo** `FUN_0023623c(recept+0x118, recept, {id,param}, 0)` | called by the NpcTalkRecept event dispatcher `FUN_0023014c` for **EVENT 0x17..0x29** (V). It is a 26-state machine, table **0x9538ec** {enter PMF, exec PMF}, set by `FUN_00231a4c`. It returns 2 while running (V). First it closes the window: `if (FUN_0075cf88(T,0)) FUN_0060393c(T,0,0,1)` (V 0x236570..0x236590) | the model for candidate A |
| TalkDemo state 7 (enter 0x233e94, exec 0x234314) | villager **eats the gift**: `npc[0x5cc]=1; FUN_006ea834(ctrl, prio 0, 0x107 trans_eat1, 2); npc[0x5cc]=0`; sound 0x1000540; particle 0x22e `cgu_npc_bev_eat` at a joint. Exec: when `FUN_0070ab24(model,0)` (anim end), idle `FUN_006e9c2c(ctrl, 0)`, done (V) | the pattern: prio-0 one-shot animation inside the talk, then idle at prio 0 |
| TalkDemo state 3 (0x231f54) | villager turns to the player (`FUN_006e9be8` prio 0) or plays 0xfe/0x108 `trans_pass1` (hand over), prio 0 (V) | same |
| `npc[0x5cc]` (= ctrl+0x554) | copied into the request (`ctrl+0x4a8`, V 0x6e723c). Action enters skip the network send when it is set (`FUN_007523a8(actor) && !req[0x4a8] && FUN_00300904()`, V 0x6e766c, 0x6ee108). It means "local only" for online play (I) | irrelevant offline. Copying the stock set/clear does no harm |
| `FUN_00579224` / `FUN_00579c9c` | **stock reaction through the override delegate** (AcNpcNml vt+0xcc). It sets npc+0x984 = npc, +0x988/0x98c = PMF {0x579c9c, 0}, `npc+0x964 = npc+0x980` (V). 0x579c9c steps via npc+0xafa: turn to player (prio 0), emotion 0x12 (prio 0), 20 frames, emotion 0xd (prio 0), wait, clear `b09` bit5, **idle at prio 0, return 1** (V 0x579ddc..0x579e00). Steps 1→2 and 4→5 advance in 0x579b64 (action-end notify) (V) | the model for candidate B |
| text tag group 3 `[e:N]` | villager expression in a MSG (already used by build_hangout.py). It goes to recept vt+0xB4 `FUN_00230aa0`, which is an emotion request at prio 0 (V, villager_kiss.md §3.2) | the villager's blush / Love inside a talk, with no code |

## 3. Candidate B: the override delegate npc+0x964 (recommended)

### 3.1 Mechanism (V)
* Delegate object `npc+0x980` = `sead::DelegateR<AcNpc,bool>`. Its vtable 0x905f04 is written by the AcNpc ctor (0x57b6cc,
  0x57b6b0 literal). Fields: +4 obj, +8 fn, +0xc adj. Invoke `0x813a30`: `r0 = obj + (adj >> 1); if (adj & 1) fn = vtable
  slot; bx fn` (V). With adj = 0, any ARM or Thumb address works (`bx`).
* Execute 0x57a958: `if (*(npc+0x964)) { r = (*(npc+0x964))->vt[0](); if (r) *(npc+0x964) = 0; } else vt+0x144 (AI)`.
  The controller update `FUN_006edda0` runs after it in the same execute, so a request made inside the delegate enters on
  the same frame (V).
* Writers of `npc+0x964` in the main exe: ctor 0x57b694 (=0), 0x5792e0 and 0x579c80 (the two stock reactions), 0x57a978
  (clear on done). ModuleOutdoor only **reads** it, at file 0x40330 (V scan of all `ldr/str [..,#0x964]`). That read sits in
  a predicate that also rejects `npc[0xb07] & 0x20` and many player modes, and returns 0 while a delegate is set (V).
  It is probably "may the villager approach / start its own talk now" (I). So a set delegate also keeps the villager's
  own talk requests away (I).
* AcNpcOut vt+0xcc (image 0x1067e5c) replaces the stock net-reaction entry. No CRO code writes 0x964 (V), so the town
  version installs through the main-exe functions or not at all (I).

### 3.2 How to use it from the blob
```c
/* our brain: called from the NPC execute instead of the AI (r0 = npc). Return 1 = done (the game clears npc+0x964). */
static u8 *ov_npc; static int ov_end;                   /* ov_end: finish on the next call */
static int ov_brain(u8 *npc) {
    if (npc != ov_npc) return 1;                         /* not ours (stale): let the AI have it */
    if (ov_end) {                                        /* the stock way out (0x579df0): idle at prio 0, done */
        FN(0x6e9c2c, int, void *, int, float)(npc + 0x78, 0, 6.0f);
        ov_npc = 0; ov_end = 0;
        return 1;
    }
    /* optional: the kiss's villager steps can run here (one call per NPC execute, before the controller update) */
    return 0;
}
static int ov_install(u8 *npc) {                         /* at the Interact tap (talk still on): dormant until it ends */
    if (*(u32 *)(npc + 0x964)) return 0;                 /* a stock reaction is running */
    if (*(u32 *)(npc + 0x980) != 0x905f04) return 0;     /* the delegate object from the ctor */
    *(u8 **)(npc + 0x984) = npc;
    *(void **)(npc + 0x988) = (void *)ov_brain;
    *(u32 *)(npc + 0x98c) = 0;                           /* adj 0: plain function */
    *(u8 **)(npc + 0x964) = npc + 0x980;
    ov_npc = npc; ov_end = 0;
    return 1;
}
static int ov_ours(u8 *npc) { return *(u8 **)(npc + 0x964) == npc + 0x980 && *(void **)(npc + 0x988) == (void *)ov_brain; }
static void ov_release(void) { ov_end = 1; }              /* window closed / kiss over: one more call returns 1 */
static void ov_drop_now(u8 *npc) { if (ov_ours(npc)) *(u32 *)(npc + 0x964) = 0; ov_npc = 0; }   /* before any talk we open */
```
* Replace `hold_arm` with `ov_install`, `hold_release` with `ov_release`, and delete `hold_tick` (the keeper), `release_tick`
  and HOLD_PRIO. Every villager request in kiss.c (`npc_turn`, `vlean_start`'s `npc_anim`, `npc_emotion`) uses **priority 0**.
  Nothing competes with them now (I: no other source of requests for a resident villager outside its brain and its talk
  was found).
* `vlean`: the frozen 0xD (speed 0) never finishes. That is fine, because nothing waits for it. The final `ov_end` idle
  replaces it. The idle finishes on its first update, so the AI's first request takes over (V for idle).
* "Ask to hang out" / "Give top" / compliment, i.e. everything that opens a talk with the villager: call
  `ov_drop_now(npc)` (instead of `hold_release`) **before** `FUN_00578054`. The talk then owns the villager, and the AI
  brain resumes after it as after any talk (rule 2 of interaction_rules.md, unchanged).
* If a talk starts anyway, the delegate is dormant while the talk bits are set (V). Drop it then (`hold_tick`'s "a talk
  began" branch becomes `ov_drop_now`). Otherwise our brain would get control back after that talk.
* Keep the c_npc_talk / c_talk_req / c_check_req / c_npc_req refusals keyed on "delegate is ours" (`ov_ours`).
* `kiss_reset` (room change / reload): the actor goes away with the room. Only clear `ov_npc`. On a reload with the
  same actor, call `ov_drop_now`.

### 3.3 What the AI does afterwards
The brain was not called while the delegate was set. On the first frame after our brain returns 1, the execute calls
vt+0x144 again. The AI state machine (object at npc+0x1334, state byte npc+0x2ca9, set-state image 0x104121c, timers
updated in 0x10410b0) is exactly as the talk left it, and the current action is a finished idle. That is the same
situation as at the end of a normal talk, or after the stock net reaction (V for the mechanism. I that the post-talk
state re-plans by itself, but every stock talk relies on it).

### 3.4 Risks
| # | risk | assessment / check |
|---|---|---|
| 1 | Our brain is stale after a blob rebuild or reload | the delegate holds a code address. Its lifetime is one window/kiss, and room changes destroy the actor. On reload, drop it (`kiss_reset`) |
| 2 | A stock reaction (net hit) overwrites +0x984..0x98c/0x964 during the kiss | `ov_ours()` fails, so abort the kiss's villager steps. The stock reaction ends with an idle and hands back to the AI itself (V 0x579df0) |
| 3 | The outer gate in the execute: the brain block only runs when `*(recept+0x20d) == 0 && !FUN_00713ad0(recept+0xf4)`, otherwise `FUN_0023a2a8` (V). The delegate is not called then, but stays set | harmless (it waits). Meaning of the gate not traced (I) |
| 4 | Online / remote copies: `FUN_007523a8(npc) == 0` takes the vt+0x148 path instead (V 0x57a974 area) | the kiss is offline only |
| 5 | Talk start while installed | the talk path has priority (V). Drop on the "a talk began" detection, as the hold does today |
| 6 | Push / BG bits `npc+0xb06 & 6` | unchanged from today. Restore them before `ov_end` |
| 7 | The AI brain not running also stops its timers (npc+0x1334+0x1978..) | they resume. Harmless (I) |

Live checks: after the tap, `*(u32*)(npc+0x964) == npc+0x980` and `*(npc+0x988) == ov_brain`. During the window `npc[0xa8]`
stays at what the talk left it (no walk, action 1). After the kiss, the execute clears 0x964 within one frame and `npc[0xa8]`
goes 0 → 1 (walk) within seconds. Repeat 10 kisses with A spammed at 200% speed. The villager must walk off and stay
talkable every time.

## 4. Candidate A: the kiss inside a talk (most stock-like)

### 4.1 Mechanism (V unless marked)
* Town villager talk recept vtable image **0x1098e14** (= the "0xbe0e14" in kiss.c comments). Its branch slot +0x120
  (image 0x1061584) calls **base `FUN_006331b8` first and returns its result if non-zero** (`bl 0x6331b8; movs r5,r0;
  bne ret`). Its event slot +0x11c (image 0x106145c) calls base `FUN_00632b20` first. So the existing `c_npc_branch`
  hook (and a possible hook at 0x632b20) is reached for town villagers.
* FlowSeq BRANCH 0x5f3ab4: handler result **2 → `seq+0x1e5 = 1`** → the same node runs again next frame (V 0x5f3b0c..
  0x5f3b2c). EVENT works the same way (title_events.md).
* While the talk runs, the execute takes the talk path (bits 6/5) and **never calls the AI brain** (V). The stock TalkDemo
  drives the villager at **priority 0** inside the talk, and it works in the shipped game. So priority 0 holds inside a
  talk (V for the stock calls. I that nothing in the town talk brain re-requests every frame).
* Window: `T = *(*(u32*)0x95deac + 0x14)`. Stock close for a demo: `if (FUN_0075cf88(T, 0)) FUN_0060393c(T, 0, 0, 1)`
  (T in state 3/4/5/8 → `T[6]=0, T[7]=0, T[8]=1`). In state 8, exec 0x602994 sees `T[6] != 5` and calls `FUN_00603978`,
  which goes to state 6 (close) and then 7 (closed, talk paused) (V). The next MSG reopens it (state 7 + request → 1,
  talk_end_quiet.md table, V).
* Player during the talk: state 0xf. Enter 0x669434 saves the position (+0x8ca), sets `+0x5b0 = 9` and plays anim 0xC once.
  Update 0x65abf0 turns the player to the partner each frame (`FUN_006547e4`) and snaps it to +0x8ca while `+0x5b0 != 0`.
  It plays **no animation per frame** (V for the calls present). So `lean_start`'s direct model animation on `pl+0x1b4`
  should hold (I). The player's Love reaction (state 0xAF via `FUN_006739b8`) would replace the talk state, so do it
  after the talk.

### 4.2 How to trigger it
1. Kiss chosen in the Interactions window: reuse the hangout path. `hangout_set(npc, vil, HG_KISS)` (no `q[0x24]` change,
   like HG_COMPLIMENT), then `hangout_talk()` (`FUN_00578054`). `c_npc_talkflow` starts "Q08_Req".
2. tools/build_hangout.py: at the Q08_Req entry, add `BRANCH 0x60 p=0x73` (1 = kiss) → `MSG` new index (blush line,
   `[e:26]`) → **`BRANCH 0x60 p=0x72`** (the wait node) → `MSG` new index (`[e:4]` Love line) → end. Keep lines within
   310 px. Shift the sub=5 string offsets as usual.
3. `c_npc_branch`, param 0x72, `hg_forced(recept) && hg_kind == HG_KISS`:
   * first call: close the window (above), start the steps (villager turn / lean at **prio 0**, player lean, slide), return 2;
   * later calls: tick the steps, return 2 until done; at the end, villager idle at prio 0 (stock state-7 pattern), restore
     the push bits, `*result = 0`, return 1.
   * Param 0x73: `*result = hg_forced(recept) && hg_kind == HG_KISS`.
4. After the talk (`hangout_tick` sees mode 0xe): the player's Love reaction and the friendship gain. The existing
   "give back `q[0x24]`" line for kinds ≥ HG_COMPLIMENT covers the Q08_Req end handler.

### 4.3 What the AI does after
The talk ends through the normal recept polling (`FUN_0052c790`, talk_end_quiet.md §2.5). The talk-start events
(2/4/8) of AcNpcOut vt+0x50 (image 0x10795b0) reset the recept (`FUN_00635974(npc+0x1038)`) and clear npc+0x130c / +0x1310
(V). After the talk, the brain resumes as after any talk (I, the same as every stock gift demo).

### 4.4 Risks
| # | risk | assessment |
|---|---|---|
| 1 | Something in the talk re-requests the villager's action every frame and replaces the lean | the stock TalkDemo works at prio 0 (V), so low risk. If it happens, use prio 1, and make the final idle prio 1 too (it finishes at once) |
| 2 | Player snapped back by state 0xf (`+0x5b0` countdown) | it only lasts the first ~9 frames (I). Start the slide later, or skip the slide inside the talk |
| 3 | Q08_Req end handler side effects | already lived with by the compliment / give-top kinds |
| 4 | A pressed during the wait node | the talk is already ours. A ends nothing while the flow waits (I) |
| 5 | More work | flow and text edits in 8 personality files, plus a new talk after the window (the villager is asked to talk twice) |

## 5. Verified vs inferred
| claim | status |
|---|---|
| Town villager class AcNpcOut, vtable image 0x10982b8, vt+0x144 = image 0x10612a8 (AI brain) | V (vtable match + RTTI name) |
| Execute picks talk-brain / talk callback / AI brain / override delegate, clears 0x964 on true | V (0x57a8f0..0x57a99c) |
| AI states wait for `action == X && finished` and do nothing otherwise | V (image 0x1073204, 0x1072034, 0x106f548, 0x10706c4) |
| The hold race at talk end is what kills the AI | I |
| Stock net reaction installs the delegate and ends with idle prio 0 + return 1 | V (0x579224, 0x579c9c..0x579e00) |
| Delegate invoke 0x813a30 semantics, delegate vtable set in ctor 0x57b6cc | V |
| ModuleOutdoor never writes 0x964; its predicate at file 0x40330 refuses while set | V for the scan/read; I for the meaning |
| Town talk recept branch/event slots call the base handlers first | V (image 0x1061594, 0x106146c) |
| BRANCH returning 2 waits on the node | V (0x5f3b0c) |
| TalkDemo events 0x17..0x29, state table 0x9538ec, prio-0 actions, window close via 0x60393c | V |
| `npc[0x5cc]` = "don't send this action online" | I (V for the copy and the guarded send call) |
| Player state 0xf plays no per-frame animation; snap while `+0x5b0` | V for the code read; I for the visual |
| villager_hold_anim.md §2.3 ("vt+0x144 is a no-op, the AI is not in the execute") | **wrong for town villagers** (AcNpcOut) |
