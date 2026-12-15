# villager_resume_ai — why a released villager stands forever, and how to give it its life back

USA Welcome amiibo. Static only; nothing was run, nothing in the project was changed. **V** = read in decompile or raw
disassembly. **I** = inferred. Builds on villager_hold_anim.md, villager_kiss.md, interaction_rules.md, talk_end_quiet.md.

Tooling used (session scratch, not in the repo): ModuleOutdoor.cro loaded with `tools/cro_load.py` logic at the live base
**0xc88000** and imported into a throw-away Ghidra project (BinaryLoader, ARM:LE:32:v8). Module offsets below are
`addr - 0xc88000` (= CRO file offsets, the same numbering as the older notes). To redo it: `python tools/cro_load.py
work/romfs/ModuleOutdoor.cro 00c88000` and import the .bin like Village_00d00000.bin.

## 0. Correction to villager_hold_anim.md §2.3 / §2.4

* Profile 0x192's vtable **0xd202b8 = ModuleOutdoor + 0x982b8** (V: 45 of the first 0x60 slots equal AcNpcNml 0x8f8484;
  only base 0xc88000 puts it at 0xd202b8). So in the user's session ModuleOutdoor is loaded at **0xc88000** (V).
* That class **overrides vt+0x144** with `0xce92a8` (Outdoor+0x612a8) (V). AcNpcNml's no-op 0x577a24 is not used by
  town villagers. **The town AI does run inside the NPC execute 0x57a474**, through vt+0x144 (V). Consequences:
  * the `npc+0x964` override delegate **does** stop the town AI (V, see §4.3);
  * every gate in 0x57a474 that skips vt+0x144 also stops the wandering (V, §1.1).

## 1. Who starts a walk, and what gates it

### 1.1 The NPC execute 0x57a474 → brain (V)
```
if (npc[0xb08] & 2) return;                                    // whole execute skipped
...
rc = *(u8**)(npc+0x660);                                       // AcNpcNml::TalkRcpt (town subclass vt 0xd20e14)
if (rc[0x20d] == 0 && FUN_00713ad0(rc+0xf4) == 0) {            // no talk owns the villager (§3.2)
    ...
    if (!FUN_007523a8(npc))           vt+0x148 (remote/sync brain 0xceeac8)    // 1 in single player
    else if (npc[0xb07] & 0x40)       vt+0x14c → FUN_0052c790 when true        // talk flag 14
    else if (npc[0xb07] & 0x20)       wait on rc+0xf8 delegate                 // talk flag 13
    else if (*(u32*)(npc+0x964) == 0) vt+0x144(npc)  = BRAIN 0xce92a8          // ← the town AI
    else  if (delegate->vt[0](delegate)) npc+0x964 = 0                         // override delegate instead
} else if (...) FUN_0023a2a8(rc+0xf4);                          // talk-state update instead of the brain
FUN_006edda0(npc+0x78);                                         // action controller (executor 0x6e6dc4)
```
Raw: 0x57a960 `ldr r1,[r0]; ldr r1,[r1]; blx r1` (delegate, r0 = the object); 0x57a980..0x57a98c `ldr r1,[r0,#0x144]; blx r1`.

### 1.2 Brain 0xce92a8 (Outdoor+0x612a8) (V)
```
(b08 bit5 + aa0: re-sync AI state from the multiplayer object, single player: not taken)
npc+0x46c0 timer--;
FUN_00cc90b0(npc+0x1334);                         // AI state machine update
FUN_006326c8(npc+0xfe0, npc);                     // mood/status sub-object (clears its +0x39 pulse = npc+0x1019)
(npc+0x102c runtime entry +3 bit0 / area test ...)
if (npc[0x1034] != 0xff && !FUN_003170f8(0xe,0)) FUN_00578054(npc);   // villager-initiated talk, every frame
```

### 1.3 The AI state machine: `S = npc + 0x1334` (V)
| field | npc offset | meaning |
|---|---|---|
| S+0x1960 | +0x2c94 | back pointer to npc |
| S+0x1970 | +0x2ca4 | current state entry (table **0xd16174** = Outdoor+0x8e174, 0x33 × 0x18: {enter PMF, resume PMF, update PMF}) |
| **S+0x1975** | **+0x2ca9** | **current AI state** (0..0x32). Mirrored into the aa0 object `*FUN_007ca670(aa0+0xd)` |
| S+0x1976 | +0x2caa | next state picked by `FUN_00cc94b0` |
| S+0x19a4 | +0x2cd8 | sub-state, zeroed on every state change |
| S+0x19a5/6 | +0x2cd9/+0x2cda | flag bytes (bit3 "stand timer", bit4 "run instead of walk", bit 9 …) |
| S+0x1978 | +0x2cac | walk time-out (90 after each walk request); S+0x197c +0x2cb0 stand time; S+0x1984/8c/90/94/98 more timers (all −1 per frame in cc90b0) |
| npc+0x4650 | | "standing on purpose" (state 0) |
| npc+0x4651 | | walk-target mode (5, 6 …) |
| npc+0x4670/74 | | **post-talk callback PMF** (set by every state change, §2) |
| **npc+0x1035** | | **1 = not talkable.** Base talkable `FUN_00761fdc`: `if (npc[0x1035]) return 0` (DAT_00762060 = 0x1035). Set to 1 by the enter of states 1,2,3,4,5,7,0xc,0x11,0x12,0x15,0x29,0x2a,0x2e,0x2f,0x30,0x31,0x32; set to 0 by state 0's reset |

* Update `FUN_00cc90b0(S)` (Outdoor+0x410b0): decrement timers, call `entry->update`.
* **Set state `FUN_00cc921c(S, st)`** (Outdoor+0x4121c, ARM): clears b06 flags 0x1e/0x1c, old-state cleanups
  (0x13/0x14/0x18/0x19), installs the default post-talk callback (`npc+0x4670 = 0xcef5cc`), stores state, sub = 0,
  clears b06 flag 5 and npc+0x65c, **calls entry->enter**, mirrors the state to aa0. Stock callers use `(npc+0x1334, 0)`
  as "back to wandering" (0x15, 0x0d, 0x0e, 0x2b updates).
* `FUN_00cc8d98` (Outdoor+0x40d98) = set state + call the *resume* PMF instead of enter (multiplayer sync only).

### 1.4 State 0 = wandering (V)
* Enter `0xcf1cac` (Outdoor+0x69cac) → reset `0xcf33b8`: vt+0x168 (base anim `npc+0x830` = default idle, effect
  off), b06 flags 0x1e/0x1c set, **b06 bits 2 and 1 set** (collision resolver and soft push back on; the second call's
  value is I), stand timer `S+0x1988 = rand(300)+60`, **npc+0x1035 = 0**, npc+0x101a = 1, +0x101b = 0, +0x82c = 0,
  +0x46d0 = 0, **post-talk cb = 0xcef544**, flags S+0x19a5 bits 3/9 cleared, npc+0x4650 = 0; then idle at prio 0,
  `S+0x197c = rand + base`.
* Update `0xcf1de4` (Outdoor+0x69de4), in order:
  1. `cc7748` (looking-at-player counter), then early exits that may switch state: `cc75b4(S,1)` (interrupt lists
     0xd16684 (6) / 0xd166b4 (7): reactions; room 0x5e → state 0x20), `cf35dc` (walk-to-target when S+0x19a5 bit3),
     `cef7f0` (npc+0x4650/0x4651 arrival handling, may → 0x2b / FUN_00cf1518).
  2. `FUN_00752408(npc+0x868, 4, npc) != 0` → **state 1** (off-stage; then action 0x1b) (V call, I meaning).
  3. if `*(u32*)0x951674 > 0x1d`: `cc7bb8` → if `vil+0x8e6` (held item, u32) ≠ `npc+0x46ac` (shown item, vt+0x164)
     → **state 0x15** (I: take out / put away an umbrella-type item; action 0x12 checks item kind 0x19 = umbrellas).
  4. Controller (ctrl = npc+0x78):
     * `npc+0x554 == 0` (current action running) and action ≠ 0: when the walk time-out `S+0x1978` hits 0 → idle prio 0,
       stand time `S+0x197c = rand(3)*90+60`.
     * `npc+0x554 == 1` and (`action ≠ 0` or `S+0x197c == 0` or `npc+0x4650 ≠ 1`):
       * stand: if `npc+0x1019` (status pulse) or (!S+0x19a5 bit4 && !S+0x19a6 bit1 && rand(5) ≥ 4) → stand time,
         idle prio 0 if moving, npc+0x4650 = 1;
       * else `cf7be0(S, &dest)` picks a destination (fails when npc+0x4651 > 5 …) → **walk request**:
         `0xcf2080: bl veneer → FUN_006e9c84(ctrl, prio r1=0, &dest, ...)` = **action 1, priority 0**, or
         `0xcf2058 → FUN_006e9648` = action 2 (run) when S+0x19a5 bit4; then `S+0x1978 = 90`;
         no destination → idle prio 0.
* So a state-0 villager never deadlocks on a swallowed request: it re-decides every time the action has finished (V).

### 1.5 Complete gate list for "on-stage resident starts a walk" (V unless marked)
`npc[0xb08]&2 == 0` · `rc[0x20d] == 0` · `FUN_00713ad0(rc+0xf4) == 0` (§3.2) · `FUN_007523a8(npc) != 0` ·
`npc[0xb07] & 0x60 == 0` · `*(u32*)(npc+0x964) == 0` · **`npc[0x2ca9] == 0`** · not off-stage (`FUN_00752408`, I) ·
no interrupt from cc75b4/cf35dc/cef7f0 · `npc+0x554 == 1` · stand timer `+0x2cb0` == 0 or `+0x4650 != 1` · destination found.

## 2. How the game puts a villager back after a normal talk (V)

1. Flow and window go idle. The recept update `0x23b9dc` (0x23bb48..) calls `FUN_0052c790(npc)` → mode+0x1a = 1 →
   the mode ends (waits for the player's idle) → **event 0xe** to the NPC (0x57b0d4 case 0xe: clear b07 flags 13/14,
   `rc[600] = 4`, aa0+5 bits 3-5 = 4; town override 0xd015b0 only handles state 0xd). Event 0xe does **not** touch the
   talk state or the AI state.
2. Talk state `TS = rc+0xf4` (§3.2), state 2 update `0x239b74`: sub 1 (flow/window idle) → `rc->vt[0x130]`
   (town 0xce9544 → 0x230494: releases the window) → `FUN_0023a440`: sub 2 (wait while an emotion 0xC is running) or
   sub 3 (wait TS+8) → **reset**: `rc[0x20d] = 0`, rc flags, `npc->vt[0x128]`, sound off, `rc+0x158/0x15c/0x24c = 0`,
   group members get next = 6, TS+4 = 0, TS+0xc = 0, **`rc->vt[0x110]`** (0x230e98) → **`npc->vt[0x11c]`** (town
   0xcedff8) → **calls the post-talk PMF at npc+0x4670** → then base 0x63161c (`npc[0x1034] = 0xff` etc.). Finally
   TS sub = 0, **TS state (rc+0x101) = 4**. From the next frame the brain runs again.
3. The post-talk PMF:
   * state 0 had installed **0xcef544**: sets the status pulse `npc+0x1019 = 1` (→ "stand a moment, then walk"), no
     state change.
   * any other state has the default **0xcef5cc**: `npc+0x1019 = 1; FUN_00cc94b0(S, 0); FUN_00cc921c(S, npc[0x2caa])`.
     With arg 0 only two pickers can fire: `cf6cc0` → **0x21** (if `FUN_002fdf10(2)` and `FUN_0051d380(npc+0x1030)`)
     and `cf3964` → **0x2f** (if `vil+0x8e6` is item 0x338f); otherwise **state 0**. **The new state's enter fires its
     action requests at priority 0 right here**, inside the NPC execute, before the controller runs.

So the "return to wandering" is: TS back to 4 + rc[0x20d] = 0 (brain allowed again) + the AI re-entering a state
(state 0 → wander). Nothing re-requests an action later if that enter's request is lost.

## 3. What an external hold can leave blocking

### 3.1 Main cause: an AI state whose enter request was swallowed (V mechanism, I which state hit the user)
* Each AI state fires its requests **once, in enter**, at priority 0 (survey of all 51 enters, V): turn, emotion,
  anim, idle, route walk, action 0x12. Many updates then wait for **"action X running and finished"**:
  * **0x15**: update `0xcf4a90`: `if (!npc[0x554] || npc[0xa8] != 0x12) return;` — action 0x12 requested by enter
    `0xcf49b0` through `FUN_006edc28(ctrl, 0, vil+0x8e6)`. Enter also sets **npc+0x1035 = 1**, and the town
    talkable (vt+0x48 `0xd072e0`) additionally refuses state 0x15 (`vt+0x190` = state == 0x18 ? … : state != 0x15). (V)
  * 0x29 waits for action 0x15; 0x2a / 0x2b wait for action 4 (0x2a has a time-out to 0x2c, 0x2b re-checks); the
    reaction states 2/3/5/7/0x11/0x12/0x31 run sub-machines after an emotion/turn request (V for the requests, I that
    some wait on them). States 0x20/0x2e/0x2f/0x30/0x32 only wait for "finished" and self-heal after any idle (V).
* While held, the current action is ours (prio 2, not finished), so the executor drops every prio-0 request (V,
  0x6e6de4). Two ways a request is lost:
  1. **During the hold the brain keeps running** (TS is idle, nothing gates it). State 0's update can switch state at
     any time (interrupt lists, 0x15 held-item swap, off-stage …), and the new enter's request is dropped.
  2. **At the end of the talk** (§2.3) the post-talk PMF enters 0x21 / 0x2f / 0 *before* our hold starts. Its request
     becomes the current action (prio 0), and our prio-2 0xD then **replaces** it (prio 2 ≥ 0). The state waits for an
     action that is gone.
  After release the controller looks perfect (idle, prio 0, finished, nothing pending) but the AI is parked in a
  state ≠ 0, so no walk is ever requested. If that state set **npc+0x1035 = 1** (most reaction states, 0x15) the
  villager is also **not talkable**. That is exactly the reported picture (I, strong). "Only after a couple of kisses"
  fits: a state change has to fall inside the hold window.
* Stand-alone proof points to check live: `npc[0x2ca9] != 0` and `npc[0x1035] == 1` on the stuck villager.

### 3.2 Second possibility: the talk state left busy (V mechanism)
`FUN_00713ad0(TS)` = busy unless `TS+0xd (rc+0x101) == 4 && TS+0xe (rc+0x102) > 3 && !(TS+4 (rc+0xf8) && TS+0xc (rc+0x100) == 1)`.
While busy, the brain is skipped and `FUN_00752690` (talk check) returns 0. TS states: 0 = turn to player (listener),
1 = listener without turn, 2 = turn then talk, 3 = talk without turn, 5 = listening; set by the NPC event handler
(0x57b0d4: events 1/3/5/7 → next 0/1, events 2/4/6/8 → next 2/3). States 0 and 2 request a turn at prio 0 in enter
(`0x239f28`, `0x2399d4`) and their update waits for `action == 4 && finished` (`0x239f74`; `0x239b74` sub 0 also needs
`yaw == rc+0x104`). A talk event that reaches the villager while our prio-2 action runs, or in the same frame as
`hold_release`'s **prio-2 idle is still pending** (the request function refuses a prio-0 turn against a pending prio 2),
hangs TS forever. Usually the talk mode then freezes the player too (interaction_rules.md), but if that mode is ended
by anything else the villager stays busy for good: no walk, no talk. Event 0xe does not reset TS (V). Check:
`rc = *(u32*)(npc+0x660)`, `rc[0x101]` (4 = free), `rc[0x102]` (4 = nothing queued), `rc[0x10d]` (sub), `rc[0x20d]`.

### 3.3 Other fields (checked, not blocking)
* `npc[0x1034]` talk reason: the brain calls `FUN_00578054` every frame while ≠ 0xff (refused by c_npc_talk while
  held). Harmless; after release the villager may start its own talk once (V path, I effect).
* b06 bits 1/2: restored by `npc_solid`; state 0 enter sets them again anyway (V).
* aa0 object (+0xaa0): per-villager sync record; +0xd mirrors the AI state, +5 holds talk bits. Single-player paths
  only write it (V), so it cannot block a local villager (I).
* `npc+0x964`: stays 0 unless set (net hit `FUN_00579224`). If something left it non-zero the AI is frozen (V).

## 4. Recommended release

### 4.1 Minimal fix: kick the AI back to state 0 when you let go
Do it at the point where `release_tick` now sends the prio-0 idle: our prio-2 idle has been taken and has finished,
and nothing is pending. The ModuleOutdoor base comes from the villager's own vtable, so a different CRO base is not a
problem:
```c
#define OUT_VT        0x982b8     /* profile 0x192 vtable, ModuleOutdoor offset */
#define OUT_BRAIN     0x612a8     /* vt+0x144 */
#define OUT_SET_STATE 0x4121c     /* FUN_00cc921c(ai, state), ARM */
typedef void (*ai_set_t)(u8 *ai, u32 state);
static u32 out_base(u8 *npc) {                     /* 0 if this is not a town villager of that class */
    u32 vt = *(u32 *)npc, base = vt - OUT_VT;
    if (*(u16 *)(npc + 0xc) != 0x192 || *(u32 *)(vt + 0x144) != base + OUT_BRAIN) return 0;
    return base;
}
static int talk_busy(u8 *npc) {                     /* a talk owns it: never touch the AI then */
    u8 *rc = *(u8 **)(npc + 0x660), *m = (u8 *)U32(0x9516a0 + 0xc);
    if (m && *(u32 *)(m + 0x14) == *(u32 *)(npc + 0x54)) return 1;
    if (npc[0xb07] & 0x60) return 1;
    return rc && (rc[0x20d] || rc[0x101] != 4 || rc[0x102] != 4);
}
/* in release_tick, instead of the plain npc_idle(c, 0, 6.0f): */
    u32 b = out_base(r_npc);
    if (b && r_npc[0x2ca9] != 0 && r_npc[0x2ca9] != 1 && !talk_busy(r_npc))
        ((ai_set_t)(b + OUT_SET_STATE))(r_npc + 0x1334, 0);   /* stock "back to wandering": idle prio 0, 0x1035 = 0, */
    else                                                      /* collision bits, base anim, timers */
        npc_idle(c, 0, 6.0f);
```
What the call restores (V, §1.4): state = 0, npc+0x1035 = 0 (talkable), base idle anim, b06 bits 1/2, stand/walk timers,
npc+0x4650 = 0 (so the next update decides at once), post-talk callback 0xcef544, idle at prio 0. The next frames'
state-0 update stands a moment or requests the walk (action 1, prio 0) (I for the exact delay).
State 1 (off-stage) is left alone; the villager is next to the player, so it should not be in it (I).
Wandering is the game's own default after most states (the 0x15/0x0d/0x0e/0x2b updates and `cc94b0`'s fallback all
go to 0) (V). An alternative that keeps the AI's intent is to re-enter the current state, `set_state(S, npc[0x2ca9])`, so its
enter re-sends the lost request. That also works for 0x15 (V), but it restarts reactions and turns whose context is
gone (I). I prefer state 0.

### 4.2 If TS is the stuck part (§3.2)
Do not kick the AI. If `rc[0x101]` is 0 or 2 with sub 0 and no mode targets the villager, re-send the lost turn the
way the state's enter does: `npc_turn(c, 0, (s16 *)(rc + 0x104), (s16 *)(rc + 0x106), 0, 6.0f)` (I: state 0 then goes
to 5 = listening, which only the partner's talk end releases, with next = 6). Prevention is better:
* keep rule 1 (both talk-request hooks) for the whole hold, **including the frame of `hold_release`** (the prio-2 idle is
  still pending then): clear `h_on` only after the pending idle has been taken (`c[0x474] == 0x1d`).
* or release with `npc_idle(c, 2, …)` only when `c[0x474] == 0x1d`, and refuse talks while `r_npc` is set.

### 4.3 Optional prevention: freeze the AI while held
Set `*(u32 *)(npc + 0x964) = (u32)&hold_delegate` at hold start (only if it is 0), with
`static void *hold_vt[1] = { hold_delegate_fn }; static void **hold_delegate = hold_vt;` and
`int hold_delegate_fn(void *self) { return !h_on; }` (returns 1 → the execute clears 0x964 itself, V 0x57a970). While
set, vt+0x144 is not called: no state changes, no timers, no `FUN_00578054` spam during the hold (V). It does **not**
cover §3.1 case 2 (the post-talk enter runs from the talk end, not from the brain), so keep 4.1 anyway. If something else
owns 0x964 (a net hit), leave it.

## 5. Live checks (read-only peeks; add to kisstrace.py)
| what | where | stuck by 3.1 | stuck by 3.2 |
|---|---|---|---|
| AI state | `u8 npc+0x2ca9` | ≠ 0 (0x15, 0x21, 0x07, …) | any |
| not talkable | `u8 npc+0x1035` | 1 | any |
| talk state | `rc=*(u32*)(npc+0x660)`: `rc[0x101]`, `rc[0x102]`, `rc[0x10d]`, `rc[0x20d]` | 4 / 4 / 0 / 0 | ≠ 4 or 0x20d = 1 |
| override | `u32 npc+0x964` | 0 | 0 |
| timers | `u32 npc+0x2cac` (walk), `+0x2cb0` (stand), `u8 npc+0x4650/0x4651` | | |
Recovery test on a stuck session (the RPC poke method of interaction_rules.md §4 does not cover this, because
it needs a call): with 3.1, poking `npc[0x1035] = 0` makes the villager talkable again but does not make it walk. Only
the state change does that.

## 6. Verified vs inferred
| claim | status |
|---|---|
| vtable 0xd202b8 = Outdoor+0x982b8, base 0xc88000; vt+0x144 = brain 0xce92a8 | V |
| execute gates (b08, rc+0x20d, TS free, 7523a8, b07 0x60, npc+0x964) around vt+0x144 | V |
| AI machine at npc+0x1334, state npc+0x2ca9, table 0xd16174, set-state 0xcc921c, update 0xcc90b0 | V |
| state 0 walk request 0xcf2080 → 0x6e9c84 (action 1, prio 0) and run 0xcf2058 → 0x6e9648 (action 2); gates in §1.4 | V |
| npc+0x1035 = 1 blocks talking (0x761fdc); per-state 0x1035 values | V |
| state 0x15 waits for action 0x12 and is untalkable; the 0x15 trigger = held item ≠ shown item | V / meaning I |
| post-talk chain 0x239b74 → rc vt+0x110 → npc vt+0x11c → PMF npc+0x4670 → 0xcef5cc → cc94b0 + cc921c | V |
| our hold replaces or drops those prio-0 requests (executor rule) | V |
| that this is what froze the user's villager | I (strong). Confirm with npc[0x2ca9] / npc[0x1035] |
| TS-busy alternative and its fields | V mechanism, I occurrence |
| FUN_00752408 = on-stage test; state 1 = off-stage | I |
