# chat_change_things: nickname, catchphrase and greeting of a resident villager (static research, 2026-12-19)

Marks: **V** = read in the code or data, **I** = inferred.

## Summary
- All three are plain save data with no cache: writing the save bytes is enough, and the text tags read the save
  every time they are expanded, so the next message shows the new value.
- **Catchphrase**: per villager, `slot + 0x24f2`, UTF-16, 11 units (10 letters + NUL). Cooldown byte `slot + 0x2517`.
- **Nickname** and **greeting**: per villager *and* player, in the villager's record of that player
  (`rec = FUN_00309eb8(slot, player + 0x55a6)`, 16 records of 0xf2 bytes from `slot + 0x8ee`):
  nickname `rec + 0x50` (9 units, 8 letters + NUL), greeting `rec + 0x2e` (17 units, 16 letters + NUL).
- Both record strings need a flag, or the game ignores them: the nickname is used only if `rec[0xb6] & 0x80` or
  `rec[0xba] & 0x80` (else the player's name is printed); the greeting only if `rec[0xb7] & 1`.
- There are no stand-alone setter functions. The stock game commits inside the talk recept: the catchphrase and the
  greeting inside their *text tag getters* (when the running talk is `_ApB_Habit` / `_ApB_Greeting` and the keyboard
  buffer is not empty), the nickname in the flow EVENT 7 handler of `NNPC_ApB_Nickname`.
- No catchphrase spreading and no actor-side copy were found. A *nickname* does spread: the record with
  `rec[0xba] & 0x80` is the source other villagers pick up in their own nickname talk.
- Stock gating is by cooldown, not by a friendship number, inside the topic picker: catchphrase 10 days, nickname and
  greeting 14 days each (counted down by the daily villager update).

## Facts

### Shared pieces
- **V** Slot size 0x2518 (`FUN_00110dc0` steps by it); 10 slots. Current player block = `*(u32*)(0xaaef18 + 0x234)`,
  its id block at `+0x55a6` (u16 id, name from +2, gender bit at +0x14 bit 0).
- **V** `FUN_00309eb8(slot, id)` and `FUN_00309f84(slot, id)` (both Thumb, same body): scan 16 records at
  `slot + 0x8ee + i * 0xf2`, compare with `FUN_00311a34(rec, id)` (id word, gender bit, name); 0 if none.
  `FUN_00632acc(recept)` does the same for the talk's villager (`*(recept + 0xf0) + 0x1028`) and the current player.
  `FUN_002fbd54(rec)` = record in use (id word not 0 and the town part valid).
- **V** Record flag bytes (bit fields initialised by `FUN_001df69c(rec + 0xb6)`):
  - `rec[0xb6]` bit 7: uses a nickname (kept or adopted one).
  - `rec[0xba]` bit 7: holds the player's newest nickname (the source for spreading). Known from before: +0xb9/+0xba
    friendship bits, `rec[0xbc] & 0x80` valid.
  - `rec[0xb7]` bit 0: has a greeting. Bits 1..4: nickname cooldown (0..14). Bits 5..7 plus `rec[0xb8]` bit 0:
    greeting cooldown (0..14, low 3 bits in 0xb7, bit 3 in 0xb8).
- **V** Daily update `FUN_0030cc40(slot, days, x)` (Thumb callers in 0x10ea10): `slot[0x2517]` minus days (floor 0);
  for each used record both 4-bit cooldowns minus days (floor 0).
- **V** Keyboard: flow EVENT 0x10 is handled by 0x5da7e0, which maps its parameter to a row of the name-window table
  at 0x853d84 (16-byte rows: mode byte, max JP/KR, max other regions, button set): parameter 7 -> row 2 = mode 6
  nickname, max 6 / **8**; parameter 8 -> row 3 = mode 7 catchphrase, max 4 / **10**; parameter 9 -> row 4 = mode 8
  greeting, max 12 / **16**. The window (BsNameWindow, open code 0x1fdfd8) is prefilled through a second recept
  interface: 0x7618d4 nickname (`rec + 0x50`, 9), 0x760f4c catchphrase (`slot + 0x24f2`, 0xb), 0x760fcc greeting
  (`rec + 0x2e`, 0x11). The same functions for the other recept class: 0x7730d4, 0x77302c.
- **V** The typed text is the string object at 0x993064 (buffer pointer at +4). `FUN_001fddb8(out)` wraps it,
  `FUN_001fde7c()` empties it (writes a NUL at the start).
- **V** String wrappers: `FUN_003083bc(obj, ptr, units)` writable fixed buffer, `FUN_005fdf68(obj, ptr, units)`
  read-only view; `obj->vt[0x14](obj, src)` copies (clamped to units - 1 letters **I**).

### 1. Nickname
- **V** Storage `rec + 0x50`, u16[9]. Tag getter = NPC talk recept vtable 0x90ac84 + 0x34 = `FUN_00636c60(recept, out)`
  (the `[n]` tag, group 5 tag 8):
  1. only in the flow `NNPC_ApB_Nickname`: if `recept[0x277]` is set, the keyboard text is copied to the recept's own
     buffer (string object at `recept + 0x28c`) and 0x277 is cleared; if that buffer is not empty and
     `recept[0x276] != 0` the buffer is printed (the proposed nickname, before it is saved);
  2. otherwise: record found and (`rec[0xb6] & 0x80` or `rec[0xba] & 0x80`) -> `FUN_0011b394(rec, out)` (Thumb; prints
     `rec + 0x50` and sets the word gender) ; else the player's name (`FUN_0056d488` from player + 0x55a8).
- **V** Stock commit = `FUN_0063bee4(recept, x, node)`, the flow's EVENT 7 handler, by the node's first parameter:
  - 0 = save: copy `recept + 0x28c` into `rec + 0x50`. Second parameter 0 (the player accepted or typed one):
    `FUN_00110dc0(slot array)` demotes every other villager's record of this player (`0xba &= 0x7f`, `0xb6 |= 0x80`
    where 0xba bit 7 was set), then `rec[0xba] |= 0x80`, `rec[0xb6] &= 0x7f`, nickname cooldown = 14
    (`rec[0xb7] = rec[0xb7] & 0xe1 | 0x1c`). Second parameter 1 (adopted from another villager):
    `rec[0xba] &= 0x7f`, `rec[0xb6] |= 0x80`, no cooldown.
  - 1 = the villager makes one up: a random line of `STR_Nickname` (`FUN_0075bedc`, tried until it differs from the
    current one) into `recept + 0x28c`. 2 = empty that buffer.
- **V** Flow shape: BRANCH 0x47 (`recept[0x276] != 0` -> "I thought up a nickname", else "I heard people call you
  ..." with the other record's nickname copied to the buffer); a refusal goes through BRANCH 0x73 (parameter 0x3c) to
  the keyboard (EVENT 0x10, 7), then a confirm choice, then EVENT 7 (0, 0).

### 2. Catchphrase
- **V** Storage `slot + 0x24f2`, u16[11]; one per villager, shared by all players. `FUN_00312a40(slot)` returns the
  address; its only users (0x3122bc, 0x1132e0) write the default from `STR_NNpc_habit`.
- **V** Tag getter = recept vtable + 0x30 = `FUN_00634928(recept, out)` (group 5 tag 7):
  1. keyboard text not empty and the talk's name contains `_ApB_Habit`: print the typed text, copy it to
     `slot + 0x24f2` (11 units), `slot[0x2517] = 10`, empty the keyboard text. This is the whole stock setter; it
     runs when the "so X should be my catchphrase?" line is shown, before the player confirms.
  2. otherwise: a flea line (`STR_Itchy`) if the villager has a flea; if the game's region differs from the save's
     region nibble (`save + 0x6214e >> 4`) the default by villager id (`FUN_0071b708`, actor + 0x9ac); else
     `slot + 0x24f2`.
- **V** No other copy: the tag reads the slot each time; `slot[0x2517]` is only the ask-again cooldown.
- **I** No spreading between villagers: no code path copies one slot's +0x24f2 to another (searched the decompiled
  set and the literal pools; Thumb code builds such offsets inline, so this is not a proof).

### 3. Greeting
- **V** Storage `rec + 0x2e`, u16[17], per villager and player. Flag `rec[0xb7] & 1`.
- **V** Getter = recept vtable + 0xb8 = `FUN_0063c7a8(recept, out)`, called by the tag handler 0x5d7fa0 when its own
  text buffer is empty:
  1. keyboard text not empty and the talk's name contains `_ApB_Greeting`: print it, copy to `rec + 0x2e` (17 units),
     `rec[0xb7] = rec[0xb7] & 0x1f | 0xc1` and `rec[0xb8] |= 1` (flag on, greeting cooldown 14), empty the keyboard
     text;
  2. otherwise print `rec + 0x2e` only if `rec[0xb7] & 1`; without the flag nothing is printed.
- **I** Use: the villager's special hello to that player in talks that carry the greeting tag; which messages those
  are was not listed.

### 4. Stock conditions
- **V** The topic picker `FUN_0063b590` (EVENT 7 handler of the approach talk) draws up to three random topics out of
  ten (label table 0x94da84: ApA_Letter, ApA_Always, ApB_Habit, ApB_Greeting, nickname, ApB_Request, ApC_Present,
  ApC_Sell, ApC_Trade, ApC_Want) and takes the first that passes:
  - Habit: `slot[0x2517] == 0`. Greeting: greeting cooldown == 0.
  - Nickname: if this record is the source (`0xba & 0x80`): nickname cooldown == 0 -> the villager invents one
    (`recept[0x276] = 1`). Else look for another villager whose record of the player is the source: none, or its
    cooldown 0 -> invent; its cooldown 14 (set today) -> not this topic; same nickname already used here
    (`0xb6 & 0x80` and equal strings) -> not this topic; else adopt (`recept[0x276] = 0`, `recept + 0x270` = that
    record).
- **V** No friendship value is tested in the picker. **I** Whatever gates the approach itself (the villager walking
  up with a "!" topic) sits before it and was not traced.

## Recipes
`rec` = `FUN_00309eb8(slot, player + 0x55a6)` (Thumb: call with bit 0 set), or scan `slot + 0x8ee + i * 0xf2`
yourself. If it is 0 the villager has no record of the player yet: do nothing. All strings: write the letters, then
fill the rest of the field with 0.

1. **Nickname** (villager slot S, player P, at most 8 letters)
   - write u16[9] at `rec + 0x50`;
   - quiet variant (no spreading, no cooldown): `rec[0xb6] |= 0x80`;
   - stock "player gave it" variant: for every other slot's record of P with `0xba & 0x80`: `0xba &= 0x7f`,
     `0xb6 |= 0x80` (= `FUN_00110dc0(first slot)`, Thumb, current player only); then `rec[0xba] |= 0x80`,
     `rec[0xb6] &= 0x7f`, `rec[0xb7] = rec[0xb7] & 0xe1 | 0x1c`;
   - to drop the nickname: clear bit 7 of both `rec[0xb6]` and `rec[0xba]` (the player's name is used again);
   - inside the flow `NNPC_ApB_Nickname` make sure `recept[0x276] == 0` or the string at `recept + 0x28c` is empty,
     or `[n]` prints that buffer instead of the record.
2. **Catchphrase** (slot S, at most 10 letters)
   - write u16[11] at `S + 0x24f2`; optionally `S[0x2517] = 10` so the villager does not ask for a new one for ten
     days. Nothing else.
3. **Greeting** (slot S, player P, at most 16 letters)
   - write u16[17] at `rec + 0x2e`; `rec[0xb7] |= 1`;
   - optionally the stock cooldown: `rec[0xb7] = rec[0xb7] & 0x1f | 0xc1`, `rec[0xb8] |= 1`.

## Open questions
- What gates the approach talk itself (friendship, time since the last one): not traced; BRANCH 0x73 with parameter
  0x3c in the nickname flow is probably a 60 % roll, unread.
- Which stock messages print the greeting (the tag id behind handler 0x5d7fa0) and so where a new greeting becomes
  visible.
- The letter limits come from the keyboard table and the buffer sizes; whether the talk window wraps a 16-letter
  greeting or 10-letter catchphrase badly in long lines is a layout matter to try in game.
- Our partner pet name writes `rec + 0x50` only. If neither nickname bit was set for that villager the pet name would
  not be printed; worth a check of the flag bytes there.
- A record of the player must exist; how and when the game creates one (first talk?) was not traced.

## What the mod does with it (2026-12-19)

In a chat the villager may agree to a change and ends that answer with a tag: `[nickname: X]`, `[catchphrase: X]`,
`[greeting: X]` or `[wear: a top the player carries]`. The chat code takes the tags out of the text, checks them
(friendship: 30 for a nickname or a top, 100 for a catchphrase or greeting; the limits 8 / 10 / 16 letters; letters the
font has; the top really in the pockets) and hands each to the game side after that answer's pages:

- nickname: record + 0x50 and `record[0xb6] |= 0x80` (the quiet variant: no spreading to other villagers);
- catchphrase: slot + 0x24f2 and `slot[0x2517] = 10`;
- greeting: record + 0x2e and `record[0xb7] |= 1`;
- top: the slot's clothes (+0x249a), the model's clothes (actor + 0xe88, loads over the next frames), the pocket
  emptied, friendship + 1.

Not tried in a running game yet when this was written.
