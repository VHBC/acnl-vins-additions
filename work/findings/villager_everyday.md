# villager_everyday: villagers remember the game's own talks (2026-11-09)

The user's report: a villager asked for a pear in a normal talk, got it, and in the Claude chat said "what pear?".
Now every stock talk with a resident is kept word for word and shown to Claude. Native only (no blob space used):
D:\acnl-recomp native/villager_chat.cpp "everyday talks", hooks in recomp/hooks.txt. PC build only until the user
asks for an Android build.

## Where the text is (V = read in the decompile)
- script::TalkSeq (vtable 0x909850): vt+8 0x5fb938 page start (clears the buffers seq+0x90 / +0x94, line count),
  vt+0x14 **0x5f7560 the letter step** (every printed letter, inserted text included, goes into the page buffer
  seq+0x90), vt+0x18 0x5fb8a0 tag dispatch. seq+0x8c = the talk window T (its +0x334 / +0x358 match T's own use).
- Page buffer (FUN_005d60d4 clears it): +0x14 start, +0x18 capacity, +0x1c cursor count, +0x20 cursor array
  (cursor 0 = where the next letter goes), +0x24 dirty flags, +0x28 end. The letter step writes 1 unit (or a few
  via FUN_005ea21c); tags (line offsets, colour) are appended elsewhere, so the cursor delta around the letter
  step is exactly the printed text. The cursor going back = a new page.
- Inserts: tag handlers push the string onto seq+0x64 (FUN_005fd374 / FUN_006017d0 / FUN_005fd3d4), and those
  letters then go through the letter step. Group tables: 0x8919b4 (21 groups); the per-group type tables are behind
  literal pointers (g5 0x891b7c, g14 0x891f04, g17 0x891ff4); g12 calls the recept's vt+0xdc. Getters on the insert
  (ctx+0x354 -> +4): 5.8 player name vt+0x238, 17.1 vt+0x2b8, 17.3 vt+0x2c0 (item names, idx < 10), 14.x articles
  from STR_Article. Survey of the 8 personality sets (AN BO FU GE HA KO OT ZK, 288 files each): 7.0 pause, 0.3
  colour, 0.4 page break, 3.x expression, 5.7, 5.8, 14.2/14.3, 17.0/17.1/17.3, 12.x.
- The talk window T: +0x24 the choice wait (0 until the pick is taken; the frame it's taken it goes to 1 or 0xf),
  +0x34c the choice window (vt+0xc decided, vt+0x14 the picked option 0x75b050, vt+0x18 its index 0x75b170), an
  option is 0xAC bytes (+0 id, +4 data, +8 a word {vt, buffer +0xc, capacity +0x10}; FUN_0075a048 fills it from
  the message lines after the choice tag), +0x35c the request (+0x4c the speaker's name word), +0x364 the recept:
  **AcNpcNml::TalkRcpt, vtable 0x90ac84, for residents** (+0xf0 the villager actor, actor+0x1028 its save record).
- The window's reset **0x603d04** ends every talk (callers 0x602364 failed load, 0x60295c, 0x5ffedc the runner's
  end path, 0x602234 the close animation). A mid-talk close (state 7, e.g. an item hand-over) is not a reset.

## What the native code does
- 0x5f7560 hook: a resident's talk (recept vtable 0x90ac84, save record) -> the new letters into the talk's words;
  "V: ..." until the player's pick. A Claude session with that villager at any letter = the whole talk is skipped
  (it's in the chat memory already). 0x602b34 hook: the pick -> "P: <option text>". 0x603d04 hook: the line goes to
  ai_chat/<vid hex>.everyday.txt: "<game day> <hh:mm> V: ... | P: ... | V: ..." (append only, so the sync tool's
  line merge works; at most 1500 bytes a talk: start + end). Log: "chat: everyday talk with villager X kept: ...".
- Persona (FullPersona) and letters (WriteLetter): EverydayPart = the latest 8 talks of the last 7 game days.
- The launcher: the file has no space in its name, so the chat history list ignores it; Forget / Forget everyone
  delete it. sync_saves.pyw names it "<Name>'s everyday talks".

## First test failed: no talk was kept (2026-11-09, the user's cricket for Frank, Flurry's moving talk)
- The log had "everyday talks on" but never "kept", and no .everyday.txt existed. Cause: the letter hook only took
  talks whose recept vtable was 0x90ac84 (AcNpcNml::TalkRcpt). A villager out in town has its own recept class in
  ModuleOutdoor.cro (kiss_alt_design.md: its branch slot +0x120 is image 0x1061584 and calls the base 0x6331b8), so
  its vtable is in the module, never 0x90ac84. T+0x364 is still the main object (its vt+0x94 is 0x23a7e0).
- Fix (ResidentOf): no vtable check. recept+0xf0 = the actor, actor+0x1028 must be one of the save's 10 resident
  records (*0x95BF74 + 0x292A4 + k*0x2518, id at +0x2c < 399). Villager id 0 (Cyrano) counts now (an `on` flag).
- In case the reset hook doesn't come at a talk's end (unverified in game): Begin (a chat starts) keeps the open
  talk first, EverydayPart writes the waiting lines before it reads the file, and a chat-flagged talk ends at the
  first stock letter more than 2 s after the chat's last one. Log per talk: "chat: a talk with villager X begins".
- RULE: never tell an object's class by a main-program vtable when a CRO module can subclass it (town actors do).
- Built and installed on PC (ACNL.exe md5 D5215670...), awaiting the user's test.

## Not covered (ideas if asked)
- Letters the player writes at the post office, and stock letters from villagers.
- The notes model doesn't see everyday talks: older than 7 days or beyond the latest 8 they're forgotten.
