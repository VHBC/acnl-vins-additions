# villager_hold_anim — keep the villager standing after the talk + a villager "lean in"

USA Welcome amiibo. Static only, nothing was run. **V** = I read it in raw disassembly (`tools/xr.py`, or capstone on
`romfs/ModuleOutdoor.cro`). **I** = inferred. Scratch: `work/findings/scratch_villager_hold_anim/` (`scan.py` is an insn regex scan,
`prio.py` surveys request priorities, `cro_sites.py` / `cro_bl.py` / `veneer.py` resolve CRO imports and call sites).
Builds on villager_kiss.md, talk_end_quiet.md and title_doll_anim.md.

## 1. Summary
* All NPC behaviour goes through the **NPC action controller** `ctrl = npc+0x78`. Each controller has one *pending* request
  and one *current* action, and each has a **priority**. A pending request only starts if
  `pending.prio >= current.prio` **or** the current action has finished (`ctrl+0x4dc`). Otherwise it is **thrown away** (V, 0x6e6dc4).
* The town villager AI is in **ModuleOutdoor.cro**. It writes AcNpcNml fields at npc+0x1000.. and calls the main-exe wrappers
  (walk 0x6eb164, route walk 0x6e9c84, anim 0x6ea834, turn, idle, emotion). In the CRO it uses **priority 0** for all of them.
  Main-exe stock code also uses 0 almost everywhere (V, survey §2.4).
* **Hold = give the villager a long action at priority 2 that never finishes**: action 0xD ("play animation") with its own looping
  idle animation (`npc+0x830`, nml_wait1). After that, every AI request is dropped. Run a small keeper each frame. It re-asserts the
  hold whenever one of our own one-shot actions (turn, emotion) has finished. **Release** = request idle (action 0) at the same
  priority. Idle finishes on its first update, so the AI takes over again on the next frame. No patch, no code cave.
* **The villager's own "approach" animation is stock**: `npc_aprB1/B2/G1/G2` = HumanAnim ids **0x1a8/0x1a9/0x1aa/0x1ab**. Villagers play
  the same HumanAnim ids as the player. ModuleOutdoor itself plays `0x1a8 + 2*(female)` through `FUN_006ea834` when a villager walks
  up to you. The player's lean (0x1ab npc_aprG2 at frame 12) **is** the girl villagers' approach loop, so the villager can play the
  exact same pose: G2 (0x1ab) for female personalities, B2 (0x1a9) for male. Freeze it at frame 12 the same way as the player (replay at speed 0).

## 2. Holding the villager (A)

### 2.1 Controller (V)
| field | meaning |
|---|---|
| `ctrl+0x28` | NPC actor. `ctrl = npc+0x78` |
| `ctrl+0x30` (= npc+0xa8) | current action id (table 0x880744, 0x20 bytes {enter, update, late, exit}) |
| `ctrl+0x4dc` (= npc+0x554) | current action finished |
| `ctrl+0x4dd` (= npc+0x555) | current priority (written by enter dispatcher 0x6e7138: `strb r6,[r4,#0x4dd]`) |
| `ctrl+0x474` / `+0x475` (= npc+0x4ec/0x4ed) | pending action (0x1d = none) / pending priority |
| `ctrl+0x20` / `+0x22` | target yaw / turn rate, applied in 0x6edda0 |

Request `FUN_006e7204` (raw 0x6e7210..0x6e7224):
```
if (prio < ctrl[0x475] && ctrl[0x474] < 0x1d) return 0;    // lower than what is already pending: refused
store as pending                                            // equal or higher replaces the pending one
```
Execute `FUN_006e6dc4` (called by `FUN_006edda0(ctrl)` inside the NPC execute 0x57a474 at 0x57a9d0):
```
0x6e6de4: if (pend.prio < ctrl[0x4dd] && ctrl[0x4dc] == 0) goto drop;    // current is stronger and still running
          ... enter pending (0x6e7138) ...
drop:     ctrl[0x474] = 0x1d; ctrl[0x475] = 0;                            // pending cleared every frame
```
Update (+8) runs in 0x6edda0. The late update (+0x10) runs in `FUN_006ea318` (0x6ea338), called from the NPC execute after the model
update (V).

### 2.2 The actions we use (V)
* **0xD play animation**, wrapper `FUN_006ea834(ctrl, prio, animId, mode, [sp] restart; s0 = start frame, s1 = blend)`.
  Raw 0x6ea834: anim → +0x49e, s0 → +0x494, r3 → +0x4a4, [sp] → +0x4a5.
  Enter 0x6e7a90: `model->vt[0](model, id, 2 /*loop per AnimParam*/, restart ? 0xF : 0, 0, 0; s0 = start, s1 = 1.0, s2 = blend)`.
  It sets the target yaw to the current yaw and `ctrl+0x4dc = 0`. **No update.** The late update 0x6e7be4 sets `ctrl+0x20 = yaw`, and
  sets `ctrl+0x4dc = 1` only when a one-shot animation has reached its end (`[slot+0x18] == 1 && FUN_00745f8c(..)`).
  So a **looping** animation, or one frozen with speed 0, **never finishes**. (V for the code. I for the exact meaning of the slot byte.
  ModuleOutdoor 0x734a4 waits for `action == 0xD && anim == 0x1a8|0x1aa && finished`, which is consistent: one-shot 0xD does finish.)
* **0 idle**, `FUN_006e9c2c(ctrl, prio; s0 = blend)`. Enter 0x6ee054 plays the base animation `u16 npc+0x830` (loop). Update 0x6ee178
  does `strb #1, [r4,#0x4dc]` at once, so **any** request can replace idle from the next frame.
* **4 turn**, `FUN_006e9be8(ctrl, prio, s16* yaw, s16* rate /*stock 0x9537c2*/, [sp] u8 0; s0 = 6.0)`. It finishes when yaw == target.
* **0xC emotion**, `FUN_006eb990(ctrl, prio, emo; s0 = 6.0)`. It finishes when the reaction ends.

### 2.3 Who makes the villager walk off (V / I)
* `AcNpcNml` vt+0x144 (the "no talk, no override" brain slot in 0x57a474 at 0x57a984) is `0x577a24: mov r0,#1; bx lr`, which does nothing (V).
  So in the town the wandering is **not** in the actor's execute.
* ModuleOutdoor.cro is the villager AI (V from the CRO file: it imports the wrappers 0x6eb164, 0x6e9c84, 0x6ea834, 0x6e9be8, 0x6e9c2c,
  0x6eb990, 0x304224, and writes `npc+0x1035`. For example the code at 0x70e68 does `ldr r0,[r4]; add r0,#0x1000; strb sb,[r0,#0x35]`.
  0x70f2c is a walk request).
  Priority at every call site I resolved (`cro_bl.py`): walk6 2/2 = **0**; route-walk act1 14/14 = **0** (0x7208c sets `r1 = 0` at 0x72070,
  outside the scan window). In the rest, `#0` dominates: anim 21 of 28, idle 53/55, turn 16/21, emotion 20/33. The non-constant ones are register
  values (`r5`, `r8`, …). For the emotion wrapper, many of those are really the emotion id; my scan just took the last write to r1.
  So almost everything is 0, and **I** did not prove that the register values are never ≥ 2.
* Main exe (`prio.py`): turn 22×`#0`, idle 60×`#0`, anim 65×`#0`. The few others come from registers (I: small values).
  The only "same priority" trick in stock is 0x6328a4: idle at `ctrl[0x4dd]`.
* No CRO code writes `ctrl+0x4dc/0x4dd/0x474/0x475` directly. The two stores with those offsets are in other objects (0x37abc, 0x9d44) (V).
* Conclusion: an action at **priority 2** that has not finished blocks the AI (V for the mechanism, I that no AI path uses priority ≥ 2
  or moves the actor without an action).

### 2.4 Rejected alternatives
| idea | why not |
|---|---|
| npc+0x964 override delegate (the hit-by-net reaction, `FUN_00579224`: `npc+0x980` = DelegateR<AcNpc,bool> {vt 0x905f04, obj, PMF}) | it only replaces vt+0x144, which is a no-op for AcNpcNml, so it would not stop the ModuleOutdoor AI (V for the replacement, I for the effect) |
| keep the talk bits `npc[0xb07]` bit5 (flag 13 "talk engaged") / bit6 (flag 14 "talk brain"). Set by AcNpc vt+0x50 `0x57b0d4` cases 1-8, cleared in case 0xe | with bit 6 set the execute calls vt+0x14c → delegate `npc+0x960`. When it returns true it calls `FUN_0052c790` (ends talk mode 1/2). That fights the mode end and our window (V for the path, I for the side effects) |
| delay the end of talk mode | our window needs mode 0xe (talk_button.md). The camera and player stay in the talk state |
| re-request a turn every frame | it works, but it re-enters action 4 every frame. The 0xD idle hold is quieter |

### 2.5 When to start it
Start it once the villager's own talk is over: `(npc[0xb07] & 0x60) == 0`. That is event 0xe in 0x57b0d4, which clears flags 14 and 13
(raw `FUN_00303fb4(npc+0xb06, 0xe, 0)` then `(..,0xd,0)`). This is before the AI can act, and before our window opens. Starting
inside the talk would discard the talk recept's own prio-0 requests. Its state 2 (0x2399d4/0x239b74) waits for a turn to finish, so
a turn swallowed at the start of a talk would hang it (V). At the tap that phase is long past (I). Waiting for the bits is the safe choice anyway.
Fallback: if the bits are still set 30 frames after `mode_cur() == 0xe`, start anyway.

## 3. Villager animations (B)

### 3.1 Model and play call (V)
* Model: `m = *(u8 **)(npc + 0x68)`. This is `NpcModel` (vt 0x8f8c1c, embedded at npc+0xb0c, built by `FUN_006ac784` in the AcNpcNml ctor 0x64c3d0).
  Base idle id: `u16 npc+0x830` (0xC nml_wait1). Next to it, `npc+0x832` is the turn/walk animation that action 4 plays.
* Play: `m->vt[0] = 0x6ac424(m, id, loopMode, flags, [sp] u8* 0, [sp+4] 0; s0 = start, s1 = speed, s2 = blend)`
  → `0x205de0` → `FUN_001abfb4` (normal branch 0x205ee8). This is the **same core** as the player's `FUN_001ce548 → 0x1cf6d4 → 0x1abfb4`,
  so speed 0 freezes the animation the same way (V for the pass-through of s1; I for the look).
  loopMode 0 = one-shot, 1 = loop, 2 = from AnimParam. flags 0xF = restart.
* Frame / end: `FUN_0070acac(m, 0)` (current frame in s0) and `FUN_0070ab24(m, 0)` are generic HumanModel (`m+0xe0+slot*0x18`) (V).
  Current id: `u16 m+0x70`.
* Animation ids = HumanAnim (`AnimParam.bin`, names table 0x865d00). Stock plays 0xC, 0x106, 0x15/0x43 and 0x1a8/0x1aa on villagers (V).
  Villagers have no separate animation set. The Common pack is always loaded.

### 3.2 Useful ids (frames from humanAnimCommon.bcres, V. "best lean" was measured on the player rig by the anim_upper_body scan)
| id | name | frames | note |
|---|---|---|---|
| 0x1a8 / 0x1aa | npc_aprB1 / npc_aprG1 | 9, once | **stock approach**: ModuleOutdoor 0x6e914: `anim = 0x1a8; if (FUN_0030e228(*(npc+0x1028)) == 1) anim += 2; FUN_006ea834(ctrl, 0, anim, 2, [sp]; s0 = 0.0, s1 = 6.0)` (V, veneers 0x1608 → 0x6ea834, 0x2c10 → 0x30e228, lit 0x6ea64 → 0x88069c) |
| 0x1a9 / 0x1ab | npc_aprB2 / npc_aprG2 | 48, loop | the approach loop. **G2 at frame 12-13 = the player's lean (23.8°)** |
| 0x1ac | npc_apr_find1 | 29, once | "spotted you" |
| 0x1a6 / 0x1a7 | npc_gre_friendly1/2 | 39 / 45, once | friendly greeting. 0x1a7 at f23 leans 32° with the head down 26° (a bow) |
| 0x1a0 | npc_happy_wait1 | 32, loop | happy idle |
| 0x165/0x166, 0x16d/0x16e | mr_love1/2, mr_tere1/2 | | what emotions 4 / 0x1A play |
Gender: `FUN_0030e228(vil)` (ARM) = 1 when the personality `vil[0x2e]` is 4..7 (female). 0 is male, 2 is invalid (V).
No kiss, bow or hug animation exists in any pack (name search).

### 3.3 Lean recipe
1. `FUN_006ea834(ctrl, HOLD_PRIO, id, 0, 1 /*restart*/; s0 = 0.0, s1 = 6.0)` with `id = female ? 0x1ab : 0x1a9`. It starts on the next NPC execute.
2. Each frame: once `npc[0xa8] == 0xD && *(u16*)(m+0x70) == id && FUN_0070acac(m,0) >= 12`, call
   `m->vt[0](m, id, 0, 0xF, 0, 0; s0 = 12.0, s1 = 0.0, s2 = 0.0)`. The action stays 0xD and never finishes, so the hold stays in force.
3. Back to standing: the 0xD base animation with an 8-frame blend (still holding), or go straight into an emotion at HOLD_PRIO.

## 4. Pseudo-C for blob/kiss.c
```c
#define HOLD_PRIO 2
#define npc_anim  FN(0x6ea834, int, void *, int, int, int, int, float, float)  /* ctrl,prio,id,mode,[sp]restart; s0 start,s1 blend */
#define npc_idle  FN(0x6e9c2c, int, void *, int, float)                        /* ctrl,prio; s0 blend */
typedef void (*npc_play_t)(void *, int, int, int, void *, int, float, float, float);
#define NPC_PLAY(m, id, loop, fl, st, sp, bl) ((npc_play_t)(**(void ***)(m)))(m, id, loop, fl, 0, 0, st, sp, bl)
#define model_frame FN(0x70acac, float, void *, int)

static u8 *h_npc, *h_vil; static int h_on, h_wait;
static int h_alive(void) { return h_npc && *(u8 **)(h_npc + 0x1028) == h_vil; }
void hold_arm(u8 *npc, u8 *vil) { h_npc = npc; h_vil = vil; h_on = 1; h_wait = 0; }   /* at the Interact tap */
void hold_tick(void) {                                    /* every frame while armed (wait-end, window, kiss) */
    if (!h_on) return;
    if (!h_alive()) { h_on = 0; return; }
    if ((h_npc[0xb07] & 0x60) && ++h_wait < 600) return; /* villager still in its talk */
    u8 *c = h_npc + 0x78;
    int ours_pending = c[0x474] < 0x1d && c[0x475] >= HOLD_PRIO;
    int ours_running = c[0x4dd] >= HOLD_PRIO && !c[0x4dc];
    if (!ours_pending && !ours_running)                   /* AI action, or our turn/emotion has ended */
        npc_anim(c, HOLD_PRIO, *(u16 *)(h_npc + 0x830), 0, 0, 0.0f, 6.0f);   /* stand: own idle loop */
}
void hold_release(void) {                                 /* window closed / kiss done */
    if (h_on && h_alive()) npc_idle(h_npc + 0x78, HOLD_PRIO, 6.0f);         /* idle ends at once: AI resumes */
    h_on = 0;
}

static int vl_state, vl_id, vl_cut;
void vlean_start(u8 *npc, u8 *vil, int cut) {
    u8 p = vil[0x2e];
    vl_id = (p >= 4 && p < 8) ? 0x1ab : 0x1a9;            /* npc_aprG2 / npc_aprB2 */
    npc_anim(npc + 0x78, HOLD_PRIO, vl_id, 0, 1, 0.0f, 6.0f);
    vl_cut = cut; vl_state = 1;
}
void vlean_tick(u8 *npc) {
    u8 *m = *(u8 **)(npc + 0x68);
    if (vl_state != 1 || npc[0xa8] != 0xd || *(u16 *)(m + 0x70) != vl_id) return;
    if (model_frame(m, 0) >= (float)vl_cut) { NPC_PLAY(m, vl_id, 0, 0xF, (float)vl_cut, 0.0f, 0.0f); vl_state = 2; }
}
/* kiss changes: every NPC request uses HOLD_PRIO instead of 0:
     kiss_begin:  npc_emotion(k_npc+0x78, HOLD_PRIO, EMO_BASHFUL, 6.0f)
     phase 1:     npc_turn(k_npc+0x78, HOLD_PRIO, &y, (s16*)0x9537c2, 0, 6.0f)
     phase 2:     lean_start(pl, lean_cut, 50); vlean_start(k_npc, k_vil, 12);
     phase 3/4:   npc_emotion(k_npc+0x78, HOLD_PRIO, EMO_LOVE, 6.0f)   (replaces the frozen lean; do it when the player is upright)
     end (phase 5 done or window closed without a kiss): vl_state = 0; hold_release();
   per frame from TB_WAIT_END onward: hold_tick(); vlean_tick(h_npc);   talk_button_tick tap: hold_arm(npc, vil). */
```
The order of hold_tick against the NPC execute does not matter. If the AI wins one frame (its request entered while our action had
just finished), our priority-2 request replaces its action on the next execute.

## 5. Verified vs inferred
| claim | status |
|---|---|
| pending / current priority rules (0x6e7204, 0x6e6dc4), priority stored at enter (0x6e71b4) | V |
| action 0xD wrapper arguments, enter, and late-update finish rule; late update is called (0x6ea318) | V |
| idle finishes on its first update (0x6ee184) | V |
| AcNpcNml vt+0x144 = no-op; npc+0x964 replaces only that slot | V |
| ModuleOutdoor is the town AI and uses priority 0 at its walk call sites | V (file disasm); "never ≥ 2" is I |
| villagers play HumanAnim ids; stock approach = 0x1a8/0x1aa via 0xD | V |
| NpcModel vt[0] → 0x1abfb4 with speed passed through (freeze works) | V path / I look |
| 0x1ab frame 12 looks like a lean on an animal rig | I (scored on the player rig) |
| talk bits `npc[0xb07] & 0x60` clear at the NPC's talk end | V (0x57b0d4 case 0xe) |

## 6. Live checks
1. After the tap: `npc[0xa8]` becomes 0xD and `npc[0x555]` (prio) = 2, then stays 0xD. `u16 m+0x70` = base id. The villager stays put
   while the window is open.
2. Kiss: `u16 m+0x70` = 0x1ab/0x1a9 and the frame stops at 12. Then emotion 0xC, then back to 0xD idle (keeper).
3. Release: `npc[0xa8]` → 0, then the AI action (walk). Talk to it again: normal greeting.
4. If it still steps away: log `npc[0x4ec]/[0x4ed]` (pending action/prio) on the frame it moves. A priority ≥ 2 from the AI → raise HOLD_PRIO.
   Movement with no action → the AI moves the actor directly (not seen statically).
5. Watch for a talk-end hang (TB_WAIT_END timeout) only if the hold is ever moved before the talk bits clear.
