# player_letters: the player's letters to villagers, delivery, the villager's summary and the reply (2026-12-11)

Goal: capture the text of a letter the player sends to a resident, with the villager and the player, so Claude
can write the reply. Static work only (code.bin disassembly + cached decompiles); nothing was run.
Legend: **[V]** = seen in disassembly or decompile; **[I]** = inferred from the code, not checked at runtime.

Scratch: work/findings/scratch_player_letters/ (thumb_1127b4.s = full disassembly of the classifier,
arm_1bbc30_deliver.s, td.py = Thumb/ARM disassembler with literal values, tcallers.py = Thumb+ARM BL/BLX callers).

## Why the cached decompiles did not show it
- **[V]** Ghidra treats `FUN_002fb328` (`ldr r0,=0x95bf74; ldr r0,[r0]; bx lr` = the save buffer) as *noreturn*, so
  every function that calls it is cut short ("Subroutine does not return"): f_001bbc30.c, f_00758128.c,
  f_001bace0.c, f_00112d34.c ... Read those with tools/xr.py dis (ARM) or td.py (Thumb) instead.
- **[V]** The writer is Thumb (0x1127b4) and is reached only through an ARM veneer at 0x1127ac
  (`add ip, pc, #1; bx ip`), so BL searches for 0x1127b4 find nothing. It was found through the literal 0x88ec5c
  (-> 0x00007ffe, the empty entry) that it loads at 0x112952.

## Letter object (0x280 bytes): corrected layout
- **[V]** +0x00 RECEIVER id block (copied as 0x31 bytes), type byte at **+0x30**: 1/3/6 = player
  (FUN_007580d0), 2/4 = villager (FUN_00758070).
- **[V]** +0x34 SENDER id block, type byte at **+0x64**: 1/3/6 = player (FUN_00311c50 returns letter+0x34 then).
  (villager_letters.md calls +0x00 "sender"; for the villager's letters +0x00 is the receiving player, type 1, and
  +0x64 = 2 is the sending villager. So +0x00 = receiver, +0x34 = sender in both directions.)
- **[V]** +0x68 greeting u16[33], +0xaa body u16[193] (0x182 bytes; the body wrapper FUN_00758d74 = letter+0xaa,
  0xc1 chars), +0x22c signature u16[33], +0x26e name position, +0x26f stationery, +0x270 flags, +0x271, +0x272,
  +0x274 attached item (u32; FUN_00311c48 = letter+0x274; id = u16 & 0x7fff, 0x7ffe = none), +0x278 date-ish
  (copied with FUN_00311c70 -> FUN_003081b4, 8 bytes).
- **[V]** +0x270 & 0x40: FUN_003099cc -> FUN_00758d60. When set the villager loses 3 friendship and keeps no
  summary (meaning unknown). +0x270 & 7: FUN_0030996c -> FUN_00758dd4.
- **[I]** For a player-written letter, whether the greeting at +0x68 holds the villager's name or a gap at +0x26e
  like the villager's letters: not checked.

## Where letters wait: the post office box
- **[V]** Town save = FUN_002fb918() = *0x95BF74 + 0x71900. Box = town + 0xa4f8 (= save + 0x7BDF8): 0x50 letters
  x 0x280 (FUN_00710614(box, i) = box + i*0x280). +0xc800 (save + 0x885F8) = time of the last check (8 bytes);
  +0xc808 (save + 0x88600) = next delivery time.
- **[V]** Insert: FUN_001e4348(box, idx, letter) copies a letter in. Free slot FUN_007105d4(box) (-1 = full).
  Compact FUN_001e442c (drops empty slots, returns the count). Clear slot FUN_002ff3fc(box, i).
- **[V]** Schedule FUN_001e4294: next = today 9:00 if hour < 9, today 17:00 if hour < 17, else tomorrow 9:00.
  FUN_001e4214(box, now): when now >= last check and now >= next, it reschedules and returns 1 (deliver). If the
  clock went backwards it only reschedules. So **letters are delivered at 9:00 and 17:00**.
- **[V]** Player's written letters: player + 0x7008, 10 x 0x280 (FUN_0071dcdc(p+0x7008, i)). The current player is
  `*(u32*)(0xAAEF18 + 0x234)`.
- **[V]** FUN_001bb424(u16 mask) (ARM) sends the selected letters from that storage: for each bit, the letter goes to
  the box (0x1bb6a4 FUN_001e4348). Then it counts the body's visible characters (>= 10 -> FUN_0024b7b8(0x10, 1),
  likely a counter or badge) and removes the letter from the player's storage (FUN_002c003c). When the box is full it
  first delivers everything due (0x1bb850). Then it can deliver a letter straight from the storage (0x1bb984). Both
  go through FUN_001bbc30.
  **[I]** This is Pelly's / Phyllis's "send" step. No caller is visible in code.bin (no BL, no pointer), so it is
  probably called from a CRO module (post office scene).

## Delivery: FUN_001bbc30(letter) (ARM), and its callers
- **[V]** If the receiver is a player, the letter goes to that player's mailbox. If the receiver is a villager:
  `slot = FUN_00118c9c(save+0x292a4, letter)` (index by villager id, -1 = not living here), then
  `v = FUN_0010cadc(villagers, letter)` and **`0x1bbcf4: blne 0x1127ac` with r0 = v (villager slot pointer),
  r1 = letter**. That is the only call of 0x1127ac / 0x1127b4. The function returns 1, and the caller clears the box
  slot.
- **[V]** Callers of FUN_001bbc30:
  - FUN_001bb0c4 (ARM, no args): the daytime delivery (box due check, then deliver all), called from Thumb 0x1175ac
    inside 0x117584. 0x117584 is in a table at 0x8f88c8 (a script or scene command). It is skipped while
    FUN_002f74e0(0x10 / 0x20000, FUN_002f74c8()) or FUN_002fc900() are set.
  - FUN_001bb354(now): the day-change delivery, called at 0x103e9c in FUN_00103e38 only when days_passed > 0.
  - FUN_001bb424 (send, box full), see above.

## The villager receives a letter: Thumb 0x1127b4 (veneer ARM 0x1127ac)
`void villager_receive_letter(u8 *villager /*r0*/, u8 *letter /*r1*/)`, Thumb, `push {r0,r1,r4-r7,lr}; sub sp,#0x3c`
([sp+0x3c] = villager, [sp+0x40] = letter). **[V]** step by step:
1. If letter == 0, or the sender is not a player (FUN_00311c50 == 0): return.
2. pidx = FUN_00309fbc(save+0xa0, FUN_0071a0b0(save+0xa0, sender)) = the player's index (players at
   save+0xa0 + i*0xa480, id block at +0x55a6).
3. **Copies the whole letter to villager+0x2210** (the last letter received, from anyone). If pidx < 4 and
   `(villager+0x1810+pidx*0x280)[0x270] & 7 == 0`, it also copies it to **villager+0x1810 + pidx*0x280** (one kept
   letter per player). So the villager DOES keep the text, in the save: FUN_00113830(villager, player) picks a random
   kept letter from that player, FUN_0011a5f4 asks "has a letter from this player" (talk code 0x63b590), and
   FUN_00113430 clears the 4 slots and sets u16 villager+0x2492[i].
4. rec = FUN_00309f84(villager, sender) (the villager's memory record of that player, villager+0x8ee+k*0xf2). If
   there is none, return (no summary).
5. If the previous box check (*0x953fa4, copied there by the delivery functions before they reschedule) is
   invalid, or is 7 or more days before now (FUN_002fd4b4): return.
6. If letter+0x270 & 0x40: friendship -3 (FUN_00311f7c(villager, -3, sender, 1)) and return.
7. Item = letter+0x274. If there is one: a wrapped present gets unwrapped (FUN_006baa64). If it is a junk kind
   (FUN_00768044: Item.bin kind 0x3d/0x70/0x4d/0x4f/0x51/0x79/0x35/0x3a): friendship -3 and return. Otherwise
   entry.item = id & 0x7fff, entry.days += 1. Some kinds are also remembered in rec+0x82 (8-item history) and
   rec+0xa2.
8. FUN_001df564(rec+0xb6, 1) (rec counter or flag, likely friendship-related).
9. Text analysis of the BODY only: analyzer = FUN_005f4c18(*0x95dec4), FUN_005e383c(analyzer, letter).
   chars = visible characters (FUN_005e90cc: not ' ', U+3000 or '\n'). words = 0x5e382c / 0x5e6bac / 0x5e6ab0 /
   0x75b154 (the word splitter; **[I]** a word count). Keyword scores: FUN_00312000(analyzer) -> sub,
   FUN_00312008(sub, category), FUN_0031201c, FUN_00312078 = score.
10. Kind (the first that applies). In each case `rand(100) < x` is checked and, if it fails, the next case is tried
   unless noted:
   | kind | when | days added |
   |---|---|---|
   | 1 BD | villager's birthday within +-7 days of both the last box check and today (FUN_0030f320(v,7,7,..)), and rand(100) < birthday keyword score (cat 0) | +5 |
   | 2 Movein | FUN_0011a440: villager+0x2508 != 0 (just moved in), both dates within 14 days of the move-in date (+0x250a), and rand < move-in keyword score (cat 1) | +4 |
   | 3 Winter | last check and today both in December of the same year, and rand < winter keyword score (cat 2) | +3 |
   | 6 Blank | chars == 0 and rand(100) < 5. **If that fails: no entry at all** | +1 |
   | 4 SP | an item is attached and rand(100) < 10 | +1 (chars < 16) or +2 |
   | 5 Short | chars <= 10 and rand(100) < 10. **If that fails: no entry** | +1 |
   | (none) | chars > 10 and words == 0 | no entry |
   | 7 Long | chars >= 48, words >= 5 and rand(100) < 30 | +2 |
   | 8 RND | everything else (chars > 10) | +1, or +0 if words < 3 (then dropped, see below) |
11. Insert into rec+0xa6[4] {u16 item, u8 kind, s8 days}, only if days > 0. The list is kept **sorted by days,
    largest first**: the new entry goes before the first entry whose days <= its own, the rest move down, and the
    4th entry falls off. So "days" works as a priority (BD 5-6 > Movein 4-5 > Winter 3-4 > Long/SP 2-3 > RND/Short 1-2).

## The reply: FUN_005b8840(entries, days_passed, tier, villager, player) (ARM)
- **[V]** It runs from FUN_0010ea10 only when days_passed >= 1. It loops over 4 players and 10 villagers, with
  rec = FUN_00309f84(villager, player+0x55a6).
- **[V]** First the "days" countdown: n = days_passed-1. An entry with days > n gets days -= n. Any other entry is
  cleared. So after 1 day nothing changes. After 2+ days away, low-priority entries (days 1) are dropped: no reply.
- **[V]** If entry[0] is empty: no reply. Otherwise it picks **uniformly at random among the entries whose days
  equal entry[0].days**, which is the HIGHEST priority, not the soonest. (Reservoir sampling: FUN_00565c0c(count)
  < 1.0f.)
- **[V]** If all 4 entries are used and rand(100) < 2 * sum(days): it sends one "Mail_%s_ReMax" letter instead (a
  reply to many letters).
- **[V]** Otherwise "Mail_%s_Re<kind>", filled from MailR, and posted with FUN_0030da04(villager, letter,
  player+0x55a6, 2, 1, 0). Mode 2 = the post office box, so the player gets it at the next 9:00 or 17:00 delivery.
  The return value marks the villager so FUN_001119ac skips its normal daily letter.
- **[V]** After the reply pass, FUN_0010ea10 **clears rec+0xa6..+0xb5 of every record of every villager**
  (0x10ec3e..0x10ec4e). So a summary lives only until the next day-change pass with days >= 1. The countdown never
  carries an entry over to a later day.

## When things happen (day change)
- **[V]** FUN_00114d00(flag) (Thumb) works out days = FUN_002fd4b4(now, last date at save+0x80+0x621b2) and then
  calls, in order: FUN_00103e38(.., days, &now, &last) (contains the box delivery FUN_001bb354(now) when
  days > 0), FUN_00106400, then FUN_00103a1c (contains FUN_0010ea10(villagers, days, ..) = the reply pass at
  0x103b32).
- **[V]** Callers: FUN_005cc5c4 (game start after loading, FUN_00114d00(0)), FUN_00116cf4 (FUN_00114d00(1), from
  several 0x5ccXXX load paths), and FUN_006113f4 (a scene's update, guarded by FUN_00612358).
  **[I]** That last one is the 6:00 rollover during play. So yes: **the pass runs at game start for the days
  missed**, with days_passed = the real number of days.
- What the player sees **[I]** (from the schedule; not tried in game):
  - Sent before 17:00: delivered to the villager at 17:00 the same day (daytime FUN_001bb0c4, entry written then).
    Reply at the next day change, in the player's mailbox from 9:00.
  - Sent after 17:00 and played through 6:00: at the 6:00 pass now < 9:00, so the box does not deliver. The letter
    reaches the villager at 9:00, and the reply comes one day later.
  - Game started on a later day after the delivery time: delivery and reply happen in the same start-up pass, but with
    days_passed >= 2 only entries with days >= days_passed survive.

## Hook point for the mod
**Recommended: `at 0x1bbcf4 blne:c_letter_to_villager`** (ARM `blne 0x1127ac` in FUN_001bbc30; the only call).
- Arguments: **r0 = villager slot** (u8*, `*(u32*)0x95BF74 + 0x292A4 + k*0x2518`; k = (r0 - base) / 0x2518;
  villager id u16 at +0x2c), **r1 = letter** (u8*, 0x280 bytes, in the box or the player's letter storage).
- Once per letter delivered to a villager: daytime, at the day change, or when the box is full. Not called for
  letters to players. It IS called when the villager keeps no summary (no record, a stale box, flag 0x40, a junk
  item, a failed roll), so decide in the hook whether you want those.
- Text: body = `(u16*)(letter+0xaa)`, max 193 u16, '\n' = line break, NUL-ended **[I]**. Greeting = +0x68 (33),
  signature = +0x22c (33), item = `*(u16*)(letter+0x274) & 0x7fff` (0x7ffe = none).
- Player: the sender id block is at letter+0x34 (only when letter[0x64] is 1/3/6). Player block =
  FUN_0071a0b0(save+0xa0, letter+0x34), or loop p = save+0xa0 + i*0xa480 (i < 4) and compare p+0x55a6.
  Index i = (p - (save+0xa0)) / 0xa480. FUN_0071a0b0 returns 0 for a player not in this town.
- To learn what the game made of it: snapshot `rec = FUN_00309f84(v, letter+0x34)`, rec+0xa6..+0xb5, before the
  stock call, call 0x1127ac (r0 = v, r1 = letter), and compare afterwards. The new entry's kind and days tell
  whether, and how likely, the stock reply will come.
- Alternatives: `note:` at the veneer entry 0x1127ac (ARM, 2 instructions) or at Thumb 0x1127b4. Not checked
  whether armrecomp treats either as a function entry. Capture at send time: FUN_001e4348(box, idx, letter) at
  0x1bb6a4 inside FUN_001bb424, but that insert also takes villager replies and other system letters; filter on
  letter[0x64] in {1,3,6} and letter[0x30] in {2,4}.
- For writing the reply: FUN_005b8840 (ARM entry 0x5b8840, thunk 0x307abc, called by `blx 0x307abc` at 0x10ebc4 in Thumb
  FUN_0010ea10) has (entries = rec+0xa6, days, tier, villager, player). A `pre:` hook there could post a Claude
  letter (as villager_chat's letters do: fill a stock letter and overwrite the three texts, FUN_0030da04 mode 2) and
  return nonzero so the stock reply is skipped. The return value also suppresses that villager's daily letter. The
  kept copy at villager+0x1810 + pidx*0x280 (or +0x2210) still holds the latest letter text at that point, if the
  hook at delivery wasn't used.

## Open questions
- Who calls FUN_001bb424 (the send). Probably a CRO module (post office scene), with the u16 mask of chosen letters.
- Meaning of letter+0x270 bits 0-2 (they decide whether the per-player kept slot is overwritten) and bit 6
  (friendship -3, no summary).
- Whether the player's greeting includes the villager's name or uses the +0x26e gap.
- Body NUL-termination and the exact word counter (0x5e382c..0x75b154) were read only at the level of their calls.
- The 0x117584 command table (0x8f88c8): which scene and how often it runs the daytime delivery.

## Built on this (2026-12-11, "letters both ways"; awaiting the user's in-game test)
- `at 0x1bbcf4 blne:c_letter_in` (native/port_aichat.cpp): looks up the villager's record of the sender
  (FUN_00309eb8(villager, letter + 0x34)), snapshots rec + 0xa6..0xb5, calls Thumb 0x1127b4 itself, and only when
  the entries changed (the game will answer) passes the letter on: ai_bridge(15 LETTER_IN, name, ai_info, villager)
  with ai_info + 616 = the letter, +520/+524 the attached item and its name (port_main.cpp ItemNameOf).
- native/villager_chat.cpp LetterInOp: body/greeting/signature read, persona built on the game's fiber, Claude writes
  the reply on a worker thread (LetterRules + ParseLetter, as the chat letters); ready replies in
  <town>/ai_letter_replies.txt (the ai_letters.txt format). Both letters go into the villager's chat memory.
- Native hooks 0x5b8840 (ReplyPass) + 0x5cc07c / 0x5cc210 (the reply's two fills): with a ready reply the stock pass
  runs and the fill's letter gets Claude's greeting / name position / body / signature; reply still being written ->
  the pass is skipped (r0 = 0) and the reply is posted as a waiting letter (now) when done; ready but the stock pass
  sent nothing -> posted as a waiting letter too.
- Correction carried into villager_letters.md: letter +0x00 is the RECEIVER, +0x34 the sender.
