# Rules for villager interactions (Kiss, Ask to hang out, and anything like them)

Learned the hard way while building the Kiss (blob/kiss.c), October 2026. Each rule below cost at least one
softlock. Read this before adding another interaction that animates, moves or holds a villager.

## 1. How a talk can freeze the game

* A talk is an **interaction mode**: a 0x20-byte entry in the queue at 0x9ab170. The active one is at
  `*(0x9516a0+0xc)`. Fields: +0xc kind (3 = actor to actor), +0x10 player handle (`actor+0x54`), +0x14 target
  handle, **+0x19 mode (1 = talk, 2 = check/talk to object)**, **+0x1a step** (5 = waiting for the other side).
  `FUN_0052be40` returns +0x19, or 0xe when there is no mode.
* While a talk mode runs, the player is frozen (player state `+0x1a9` = 0xf). The menus and the map are hidden.
* The mode ends only when the **villager** signals it: `FUN_0052c790(npc)` sets `mode+0x1a = 1`. That happens when
  the villager's talk finishes.
* So if the villager never joins the talk, the mode waits forever. The player stays frozen, or walks around with
  the menus hidden and later breaks things such as the bed.

## 2. What makes a villager ignore or hang a talk

* **A held villager.** Our hold is a priority-2 action on the villager's controller (`npc+0x78`). A talk starts by
  asking the villager to turn to the player at priority 0, then waits for that turn. The hold swallows the
  turn, and the talk waits forever.
* **A villager in the middle of our own scripted actions**: lean animation, emotion, turn, position slide. The
  talk-start event arrives and is dropped. Nothing resends it.
* Releasing the hold *after* the talk has started is too late. The turn or event is already lost.

## 3. The rules

1. **Block talk requests for the whole time a villager is held or scripted.** There are two separate request
   paths, and both must be blocked:
   * `FUN_00578054(npc)`: "talk to this NPC" (the A button on a villager, about 9 callers including tail calls).
     Hooked at its entry: blob `c_npc_talk`, slot 34.
   * `FUN_0052c1a0(actor)`: **the player's own talk request** (talk mode 1; the target is found afterwards, so
     it can't be filtered by villager). Hooked at its entry: blob `c_talk_req`, slot 35. Blocking only the first
     path was not enough: A pressed during the lean came in through this one.
   * In blob/kiss.c both refuse while `k_phase || h_on`. **A new interaction must add its own "busy" flag to
     these two checks.**
2. **Let the villager go before starting any talk with it yourself.** "Ask to hang out" calls `hold_release()`
   before it opens the talk with `FUN_00578054`.
3. **If a talk with the held villager starts anyway, release at once and stop scripting it.** `hold_tick` does
   this: once the villager's own talk is over (`h_free`), a mode targeting it, or its talk bits set, gives
   `hold_release()` plus `k_npc_off = 1` (no more turn, lean, emotion or slide on it).
4. **Do NOT use the talk bits `npc[0xb07] & 0x60` as "this villager is not in a talk".** They are also clear at
   legitimate moments: while the Interact tap ends the talk, and early in a normal talk. A watchdog built on them
   ("talk mode on the villager with its bits clear for 2 s, so end the talk") cut real conversations short. It
   left the window open with the map up, and ended the talk before the Interactions menu so the villager stayed
   frozen. It was removed. Prevention (rule 1) is the fix, not a cleanup timer.
5. **Test with the button spammed, during and after the interaction, at 200% emulator speed.** All three
   softlocks needed fast or repeated A presses. A single careful press never showed them.

## 4. Recovering a stuck game live (for diagnosis)

The mode queue is in static memory, which RPC can write. Writing **1** to `*(0x9516a0+0xc) + 0x1a`
(usually 0x9ab196) ends a stuck talk exactly like the villager would. The player is back to state 6 within a
frame. Use it to unfreeze a test session, never as the fix.

## 5. Tools

* `work/kisstrace.py`: per-frame, change-only log of the mode entry, the villager's controller and talk bits,
  its talk queue object (+0xaa0), the window and flow runner, the player state and the blob's kiss/hold state.
  It caught the A-during-lean path in one run.
* Player actor: `*(0xa84790 + 4*i + 0x29204)`; state at +0x1a9 (6 idle, 0xf frozen by a mode, 0x29 system
  message, 0x80+ bed).

## Fix pass (2026-10-25)
- FUN_00578054 returns 1 when the talk was queued; callers (0x282ddc, 0x1bf260) act on it: a refusing hook must return 0.
- The talk queue FUN_0052c4d8 (c_check_req) and the villager's own requests (c_npc_req1-4) also refuse the kissed /
  held villager. A room change or a new player actor (reload) resets the kiss / hold / Interact state (kiss_reset,
  also from c_save_load). No tabs during the kiss. flow_block ends 30 frames after the talk mode is 0xe.
