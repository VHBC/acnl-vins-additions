# villager_letters — the game's villager letters, and Claude-written ones through them (2026-11-09)

## Vanilla letters (romfs Script/MailN/{To,Msg,From}/Mail_<P>_<kind>.umsbt)
- Three files per kind: To = greeting (a '\n' marks where the player's name goes), Msg = body, From = signature with
  tag 5.1 (the villager's name). Kinds: SendNormal, SendPresent (with an item), Re (replies), Bday, Npcbday,
  Pcbday, Move, Q03..Q11; MailR/ = replies to the player's letters (ReRND, MsgA/B/C).
- The 80 SendNormal bodies: median 163 chars, max 177; always <= 6 lines; widest line 256 px in Garden_msg_size16
  (tools/fontwidth.py), 95th pct 254 px. Greetings mostly <= 128 px before the name; signatures <= 160 px.
- Style: one small thought: a little anecdote (a dream, a walk by the sea, found stationery, a flower that died), a
  heartfelt line about the player, a light question/invitation at the end, jokes about letter writing; the greeting
  hints at it ("Tell the truth, X!", "My rad friend X,"); the signature echoes it ("From forgetful X", "It's our
  secret! —X", "—X, failed typist"). Signatures use the em dash (the font has it, 16 px).
- File prefixes are the Japanese type names: AN sisterly (ane), BO lazy, FU normal, GE peppy (genki), HA jock,
  KO cranky (kowai), OT snooty, ZK smug. build_aichat.py / build_hangout.py had GE and KO swapped (fixed).

## Sending (FUN_001119ac, Thumb, the daily villager letter; called from FUN_0010ea10)
- personality FUN_002fe4c0(villager slot) (ARM); stationery item FUN_0030ddc0(&item, pers) (ARM);
  prefix table 0x881168 (char *[8]); file "Mail_%s_SendNormal" / "_SendPresent" (rand(400) < friendship).
- letter (0x280 bytes) init FUN_002ff368 (ARM); fill FUN_0030dfa0(letter, file, index 1..10, villager, player+0x55A6,
  &stationery, 0) (ARM; stack args at 0x111cb0: player, &item, 0) -> FUN_0022d958 loads To/Msg/From.
- send FUN_0030da04(villager, letter, player+0x55A6, mode, 1, 0) (Thumb): FUN_002ff4d4(letter, mode, 1, 0) posts
  it (mode 0 = mailbox only (FUN_001bace0); mode 1 = mailbox, else the post office (FUN_001baf6c)); then the
  villager's record of the player: +0xe6 = today (last letter), attached gifts remembered at +0x62.
- Letter layout (CORRECTED 2026-12-11, player_letters.md): +0x00 receiver (type byte +0x30), +0x34 sender (type
  byte +0x64), +0x274 attached item; +0x68 greeting
  u16[33] WITHOUT the player's name, +0xaa body u16[193] ('\n' line breaks), +0x22c signature u16[33] (plain text,
  name included), +0x26e name position (u8: index in the greeting), +0x26f stationery, +0x270 flags.
  Confirmed on a real letter in a save: greeting "Howdy, !" name position 7, signature "Take care! —Punchy".

## Claude letters (blob/aichat.c ai_post / letter_tick, native/villager_chat.cpp AfterChat / LetterOp)
- After a chat (>= 1 player line): notes rewrite (Haiku 5.5), then 32% chance of a letter (was 50; made rarer
  2026-11-09), at most 1 a game day per
  town (counts ai_chat/letters.txt + the waiting ones in the file). Waiting letters: <town>/ai_letters.txt (JSON
  lines, outside ai_chat so they sync with the save); posted from the next game day: the stock SendNormal letter #1
  of the villager's personality is filled by the game, our texts overwrite the three fields, FUN_0030da04 mode 1.
- BUG fixed 2026-11-09: native InstallAll installs hooks once per app run but calls ResetVillagerChat at every game
  start; the letters were loaded only at install and cleared at each reset, so after the launcher's second Play in
  the same app run (the usual "next day" test) nothing was waiting and new letters weren't saved. Now ReloadLetters
  at every reset; AfterChat appends to the chat's own town file (AddLetter), posting removes by key (RemoveLetter).
- Debug mode (launcher switch = blob debug_on, read by native via Symbol): every chat ends in a letter (no roll, no
  daily limit), JSON "now": true, posted at the next letter_tick (~2 s, in town, outside a chat).
- Log lines (acnl_log.txt, "chat:"): "N letter(s) waiting", "no letter from X ...", "X wrote Y a letter",
  "posting X's letter", "posted", "wasn't posted ... trying again in 10 minutes", "dropped".
- Prompt: 120-150 chars (6 automatically wrapped lines hold less than the hand-broken vanilla ones); one retry
  asking for shorter before sentences are dropped.
- The blob's bss region is full (0x180000): the letter buffers live on the stack.
