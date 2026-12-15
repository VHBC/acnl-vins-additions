# kiss_state_leaks: why a villager can stand still for good after a couple of kisses

Read-only review, 2026-11-06. Files: blob/kiss.c, blob/main.c, blob/wear.c, blob/start.S. CRO disassembly of
`work/romfs/ModuleOutdoor.cro` (capstone, file offsets) for the AI side. **V** = I read it in code or disassembly.
**I** = inferred. Nothing was run or built.

## 0. The main point

**The controller priority was never the cause.** Per the controller rules in villager_hold_anim.md §2.1 (V, 0x6e6de4):
a pending request is dropped only if `pend.prio < cur.prio && !cur.finished`. Idle (action 0) sets `finished` on its
first update (0x6ee184). So the old release, an idle at priority 2, did **not** block the AI's priority-0 requests: from
the next frame any AI request would have entered. When the villager still "stood still for good" after that release
(kiss.c:56-59), it means **the AI was not issuing any requests**. The AI itself was stuck. The two-step release only
changed what the controller looks like (action 0, prio 0, finished). The bug you see now is the same bug.

So the stuck state is not in our variables and not in the controller. It is in **ModuleOutdoor's per-villager AI
state machine**, which our hold puts out of step. Findings 1-3 are the ways our code can do that. They are ranked by
likelihood.

---

## 1. (HIGH) The hold throws away the AI's own requests while the AI keeps running. An AI state that waits for its own action never finishes.

**Code:** kiss.c:76-98 (`hold_tick` keeper, priority-2 looping 0xD), kiss.c:104-116 (vlean at priority 2),
kiss.c:239/269 (turn and emotion at priority 2), wear.c:86 (wear action at priority 2).

**Mechanism (V for the controller, V for the CRO code below, I for the overall picture):**
* Nothing pauses ModuleOutdoor's AI while we hold the villager. Only a talk pauses it, through the talk-brain bit. The AI
  keeps changing state and keeps making priority-0 requests through the main-exe wrappers. Each one is **silently
  dropped**: `ctrl+0x474 = 0x1d` in 0x6e6dc4 every frame, and the AI is never told.
* Some AI states make a request and then **poll until that action has finished**, with no timeout. An example is the
  "approach the player" handler at CRO **0x733f4**:
  * 0x73494..0x734a0: if `AI+0x1978` is set (the request was made; AI object = npc+0x1334, so this is npc+0x2cac, I) ...
  * 0x734a4..0x734d4: `if (npc[0xa8] != 0xD || model anim not in {0x1a8, 0x1aa} || !ctrl[0x4dc]) return;` (0x735cc
    is just the epilogue). There is no counter or timer in that path. The other branch (0x73518..) only turns the
    villager to face the player.
  * Only once the approach has finished does it set `npc+0x830 = 0x1a9 / 0x1ab` (literal 0x73664 = 0x1a9, `| >>7` for
    female) and request idle at priority 0 (tail `b 0x1688`).
* If the approach request (CRO 0x6e914, priority 0) arrives while our priority-2 0xD runs, it is dropped. The check
  `action == 0xD` then passes, because our hold *is* 0xD, but the anim is the idle `npc+0x830`, not 0x1a8 / 0x1aa. So it
  fails every frame. After our release the action is 0 and it fails for good. The villager stands there, turns at most
  (action 4, which then finishes back to an idle-looking controller), and never walks again.
* The same thing happens if the AI's approach slips in between our one-shots (turn or emotion finished, keeper not yet
  re-asserted): the keeper's priority-2 request replaces it on the next execute, before it has finished.

**Why "after a couple":** each kiss holds the villager for about 5-15 s (the window, then the kiss) with the player
right next to it, a best friend who has just talked to it. Those are exactly the conditions for a villager to decide to
walk up to the player and start a talk itself. So every kiss is a dice roll. The first one often survives. Two or three
almost never do. A reload rebuilds the AI, which fixes it.

**Why it cannot be talked to (I):** the AI is stuck in its own "about to talk to the player" state, from the approach
and then the talk call in finding 3. The player's A request to it (0x578054, then the actor's talk checks) is refused
while the AI owns a pending talk of its own. This was not proven statically.

**Concrete sequence:**
1. Talk, then the Interact tap. `hold_arm`; after the talk bits clear, the keeper holds 0xD at priority 2 (kiss.c:97).
2. During the window or the kiss, the AI enters approach: it requests 0xD 0x1a8/0x1aa at priority 0 and sets
   AI+0x1978. The request is dropped (0x6e6de4).
3. The kiss ends. `hold_release` gives idle at priority 2, then release_tick gives idle at priority 0. The controller
   is "healthy".
4. AI handler 0x734a4: action 0 is not 0xD, so it returns. That repeats every frame, forever.

**Fixes (text only):**
* **Best: pause the brain instead of swallowing its requests.** Find the ModuleOutdoor per-villager AI tick, the caller
  that dispatches on the state byte at AI+0x1975 (npc+0x2ca9, I; state change = CRO 0x4121c(AI, state), next =
  AI+0x1976). Skip it for the held villager while `h_on || (k_phase && npc == k_npc)`. With the AI not running, nothing
  is requested and nothing is lost. The state just resumes. This needs a hook placed into the CRO after it loads, or a
  main-exe call site that drives it, if there is one.
* **Main-exe alternative, no CRO hook:** hook the AI-facing wrappers at their entry (0x6eb164 walk, 0x6e9c84 route
  walk, 0x6ea834 anim, 0x6e9be8 turn, 0x6e9c2c idle, 0x6eb990 emotion). When `ctrl == h_npc + 0x78`, `prio <
  HOLD_PRIO` and the return address is in the CRO (`from_module`), store the call (wrapper and all its arguments,
  including s0/s1) as "deferred", and return as the controller would. At release, **replay the last deferred AI request
  at its own priority instead of the plain idle**. The AI's wait is then satisfied.
* **Targeted stopgap for the one wait confirmed in code:** at release, if AI+0x1978 != 0 and the current action is not
  0xD with 0x1a8/0x1aa, request `npc_anim(c, 0, 0x1a8 + 2*female, 2, 1; 0.0, 6.0)` as CRO 0x6e914 does (female =
  `FUN_0030e228(vil) == 1`).
* Fewer dice rolls: don't hold during the interactions window, only from `kiss_begin` on. This lowers the odds. It
  doesn't fix the problem.

**Live check that settles it:** add to work/kisstrace.py, for the kissed npc, the bytes npc+0x2ca8..0x2cac (AI state,
next state, approach flag), npc+0x1034 (talk reason, s8, -1 = none), u16 npc+0x830, npc+0xb06..0xb0a, and also
`*(u16*)(*(npc+0x68)+0x70)` (model anim). A stuck villager that shows the same AI state for minutes, with +0x2cac != 0
or +0x1034 != -1, confirms this. Compare with a healthy villager after a successful kiss.

---

## 2. (HIGH, makes 1 worse) release_tick hits the AI's first action after the release, at the moment it finishes

**Code:** kiss.c:63-70 (called each frame from kiss_tick, kiss.c:229), armed by kiss.c:100.

`release_tick` waits for "nothing pending and the current action finished", for up to 180 frames, and then queues
an idle at priority 0. Once the AI is free (one frame after the priority-2 idle), its first request enters. From then on
`!c[0x4dc]` holds, so release_tick waits for **the AI's own action** to finish. On the frame it finishes, release_tick
queues an idle at the same priority. The next NPC execute enters that idle (an equal priority replaces it, and the
current action has finished). Any AI handler that runs after the NPC execute then sees `action == 0` where it expects
"action X, finished". The approach handler in finding 1 is one such handler. A walk or turn step that tests its own
action id would be another (I). Whether the AI sees our idle or its own finished action depends on the order of player
execute, NPC execute and ModuleOutdoor update. So this one is probabilistic too.

It also fires into a talk that starts within 3 s of the release. The release is not blocked for talks, because `ours()`
is false once `h_on = 0`. Examples: `hang_start` then `hangout_talk` (main.c:261/863), or the player pressing A right
after the kiss. When the talk's own turn or emotion has finished, our idle replaces the next state's view of it (I:
the talk recept's turn wait treats `action != 4` as done, so that case is likely harmless).

By §0, the second step is not needed. A finished priority-2 idle never blocks priority 0.

**Fix:** remove release_tick (and `r_npc` / `r_vil` / `r_t`, kiss.c:62, 73, 100, 213). Release is then only `npc_idle(c,
HOLD_PRIO)`. If you want to keep it, fire only if our idle is still the current action:
`c[0x30] == 0 && c[0x4dd] == HOLD_PRIO && c[0x4dc] && c[0x474] >= 0x1d`. Cancel (`r_npc = 0`) as soon as anything else
has entered: `c[0x30] != 0 || c[0x4dd] != HOLD_PRIO`. Also correct the comment at kiss.c:56-59. The diagnosis there
("stays in an idle at priority 2, so the wandering never starts again") is contradicted by 0x6e6de4 and 0x6ee184.

---

## 3. (MEDIUM) Our talk hooks also refuse the villager's own talk calls, and ModuleOutdoor ignores the return value

**Code:** kiss.c:201-206 (`c_npc_talk`: `if (ours(npc)) return 0` for every caller, the module included),
kiss.c:196-199 (`c_check_req`), kiss.c:505-506 (`c_npc_req1..4`).

interaction_rules.md rule 1 is about the **player's** request paths. The hooks refuse the **villager's own** paths too,
for as long as `k_phase || h_on`. ModuleOutdoor calls 0x578054 itself (V, CRO call sites through veneer 0x25d8):
* **0x66bb0..0x66bbc:** `npc+0x1034 = 0x25` (talk reason), then `bl 0x578054`. **The return value is ignored**, and the
  function returns 1 ("done").
* **0x61418..0x61440:** two fields are zeroed, then `if (npc+0x1034 != -1 && !mode_active(0xe)) 0x578054(npc)`. The
  return is ignored and the function returns 1. In the handler at 0x612a8 this is retried each frame. So in *that*
  state a refusal heals once the hold ends, and the villager would start its own talk with the player right after the
  kiss.
* 0x66f04..0x66f2c checks the return (on failure it returns -1). It is safe.

A refusal at 0x66bbc leaves talk reason 0x25 and the AI in its "talk requested" state with no talk coming. If no later
handler retries, that is one more permanent "stands, cannot be talked to" state (I). It is the natural next step after
the approach in finding 1, so the two often go together.

**Concrete sequence:** the kiss holds the villager. The AI finishes walking up (or the approach is skipped) and sets
+0x1034 = 0x25. `c_npc_talk` sees `ours(npc)` and returns 0. The AI believes the talk is under way. The kiss ends and
nothing resends the request.

**Fixes:**
* With fix 1 (AI paused during the hold) these calls never happen during the hold.
* Otherwise, treat a refused call from the module as "the villager wants to talk". Remember it
  (`want_talk_npc = npc`), and right after `hold_release` let it happen: call `orig_npc_talk(npc)` once when free, or
  just stop refusing calls from the module once `k_phase == 5`.
* At minimum log it: a counter plus `__builtin_return_address(0)` for every refusal of `ours(npc)` in `c_npc_talk`,
  `c_check_req` and `c_npc_req*`. A refusal from the module during a kiss that ends stuck is the proof.

---

## 4. (LOW-MEDIUM) flow_block is global and drops the villager's follow-up flow

**Code:** kiss.c:300, 555 (set at the tap), 563-566 / 571 / 518 (cleared), start.S:254-260 (`replace_stub`).

* While it is set (from the tap until the window opens, or 30 frames after mode 0xe), **every** "replace flow" in the
  game is dropped, not just this talk's. That includes other villagers' talks, and ModuleOutdoor's own flow replaces.
* It is meant to drop NNPC_Approach's end-handler follow-up (the goodbye). But NNPC_Approach's follow-ups are also how
  the game delivers the villager's pending topic or request (the quest branch FUN_0063ce1c, kiss.c:346-350). If the
  villager had something queued, its runtime entry (npc+0x102c: +0x24 and friends) or the AI's "has something to say"
  state can be left half-done (I). This is per tap, so it adds up across kisses with best friends, who queue requests
  often.
* Fix: make the block specific. Drop only when `*(runner + 0x1c) - 0x7c` (the talk handler, kiss.c:509) belongs to
  `tb_npc`, or only while `tb_state == TB_WAIT_END && mode_cur() != 0xe`. Live check: dump npc+0x102c+0x24 and
  npc+0x1034 before the tap and after the window opens.

## 5. (LOW) The tap zeroes the recept's answer callbacks; if that recept lives long, later talks lose them

**Code:** kiss.c:548-552. `rc = T+0x364` callbacks +0x1fc/+0x200 and +0x2b8/+0x2bc are set to {0, 0}. If this
TalkRcpt is part of the villager actor, and these "one-shot" callbacks are armed once (not per choice), every later talk
with that villager has no answer callback. That would also add up across taps (I). Check: read rc+0x1fc..+0x2bc at the
first choice of the **next** talk with the same villager. If they are still 0, re-arm them or restore them after the
talk (save the four words at the tap and put them back when `tb_state` leaves TB_WAIT_END).

## 6. (LOW) k_col / npc_solid: checked, no leak across kisses

**Code:** kiss.c:129-140, 212, 255, 261, 265.
* It is saved on the first `npc_solid(0)` of phase 3 and restored (`|=`) at the end of phase 4, which every phase-3
  path reaches (the phase-3 timeout at kiss.c:257 leads to phase 4, then KISS_BACK). With k_npc_off it is restored at
  once (kiss.c:255/261). In kiss_reset it is restored before `k_npc` is cleared (kiss.c:212-214). k_col is back to -1
  after every kiss, so the second kiss cannot save the first kiss's modified value. Phase-1/2 aborts
  (kiss.c:236-237) never touch it.
* Only theoretical: the restore ORs, so if the game itself cleared bit 1/2 during phases 3-4 we set it back, and a
  snapshot taken while the game had them off would restore "off". Our byte RMW (`&= ~6`) does not touch the AI's own
  bitfield flags in the same word (CRO uses flag indices 0x15, 0x1a, 0x1c, 0x1e of the +0xb06 bitfield, through
  0x4c3e4. Ours are 1 and 2). We never write b07, b08 or b0a.
* Cheap hardening: restore exactly, `b06 = (b06 & ~6) | k_col`.

## 7. Other persistent state, not on the kiss path (worth fixing anyway)

* **The hangout request byte leaks** (npc+0x102c +0x24):
  * main.c:862-865 `M_HANG`: if the player is not free within 240 frames, `vins.menu = M_IDLE` with no undo.
    `hangout_set` already wrote 0x0f/0x11 (kiss.c:387), and `hg_state` is still 0, so `hangout_tick` (kiss.c:398)
    never restores it. The villager keeps a "come over right now" request for good.
  * kiss.c:393 `hangout_talk` returns early (actor changed): same leak.
  * kiss.c:386: a second `hangout_set` on the same villager before the first was restored (hg_state 1/2) saves the
    **modified** value as `hg_old`, so the original request is lost. Fix: only take `hg_old` when
    `hg_state == 0 && !wk_on`, and undo in every path out of M_HANG (a helper `hangout_cancel()`).
* `kiss_reset` (kiss.c:210-218) does not reset `hg_state / hg_npc / hg_flow / wk_on`. After a room change `hg_npc` is
  a stale actor pointer that `hangout_tick` compares with the new partner (kiss.c:400). Reset them there, after
  restoring `hg_q[0x24]` if it is still ours.
* `hold_tick` while `!h_free` (kiss.c:82-84): the keeper is not active until the talk bits clear and the mode no longer
  targets the villager. If that takes a while, the AI is free during part of the window. That is harmless for this bug.
* Holds that could be left on: I checked every exit (main.c:815/818/823/827/834/838/860/934, kiss.c:236/237/277/571,
  wear.c:55, `hang_start`). Each one ends in `hold_release`. A leaked hold would show 0xD at priority 2 in the
  controller, which is not what you see.

## 8. Order of the fixes

1. Remove release_tick, or restrict it (finding 2). This is trivial and removes one cause of the stuck state.
2. Log the AI bytes and refusals (finding 1 live check, finding 3 logging) and reproduce. Expect the stuck villager to
   sit in one AI state with +0x2cac or +0x1034 set.
3. Then the real fix: pause the AI for the held villager, or defer and replay its last request at release (finding 1).
   That also covers finding 3.
4. Make flow_block specific to the talk (finding 4). Fix the hangout leaks (finding 7).
