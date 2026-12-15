# villager_approach_gossip: villagers who come over to chat, and gossip that spreads (2026-11-09)

The user asked for both (gossip that spreads, kept subtle; villagers starting the chat too). PC build only
until the user asks for an Android build.

## Villager-started chats (blob kiss.c approach_tick, aichat.c, native villager_chat.cpp ApproachOp)
- The town AI's own approach (ModuleOutdoor state 2: enter 0x6b778, update 0x6b904 dispatching sub-steps through the
  PMF array at Outdoor+0x8e73c = {0x70d3c, 0x6e86c, 0x733f4}) is a reaction: the villager turns to the player and
  plays npc_aprB1/G1 (0x1a8/0x1aa, female +2 via FUN_0030e228). It does not walk anywhere. The AI's state table
  is Outdoor+0x8e174 (0x33 x 0x18: enter/resume/update PMFs). ModuleOutdoor's live base: villager vtable - 0x982b8.
  The code at 0x66bb0 (talk reason 0x25 + FUN_00578054) is in the remote/sync brain 0x66ac8 (vt+0x148,
  multiplayer), not single player.
- So the walk is ours, with the game's own requests: walk FUN_006e9c84(ctrl, prio, float dest[3], (s16 *)0x9537bc,
  0, 0.75f) and run FUN_006e9648(..., (s16 *)0x9537be, 0, 1.25f), exactly as the AI's wandering calls them
  (Outdoor 0x6a058 / 0x6a080). dest is copied to ctrl+0x484..0x48c (FUN_006e7204: ctrl, action 1 walk / 2 run,
  prio, dest; speeds from ctrl+0x510 / +0x514). Calling pattern = npc_turn's (ints in r0-r3 then the stack, the
  float in s0).
- The AI is frozen through the override slot while walking (hold_arm). Talk requests are refused meanwhile
  (c_talk_req / c_npc_talk: interaction_rules.md). At 1.5 tiles: hold_handoff, then wait until the hand-off's
  prio-2 idle is taken and finished (ctrl[0x474] >= 0x1d && ctrl[0x4dc]). Otherwise the talk's prio-0 turn is
  refused and the player freezes (villager_resume_ai.md 3.2). Then FUN_00578054(npc) = the villager's own talk
  (FUN_0052c4d8, mode 2). c_npc_talkflow -> ai_talkflow picks our chat flow for that villager (mode 2 or the
  player's A). Flow: B_CHAT 2 -> WAIT -> its opening line -> B_GIFT 2 -> ASK.
- Actor list: 0x9ab57c, +4 the first node, node +8 next, +0x10 actor (FUN_006e45d4 nearest talkable). Positions
  are actor +0x14/+0x18/+0x1c, and a tile is 32 units. Candidates: out_base (AcNpcOut 0x192), AI state
  npc[0x2ca9] == 0, npc[0x1035] == 0, npc+0x964 == 0, b06 & 0x40 (on stage), friendship >= 0, 2..9 tiles away,
  |dy| < 8.
- Native: BEGIN at the walk start with ai_info +608 = 1 (s.came). The persona says "you walked over yourself,
  because ...": gossip it heard (60% if any), a follow-up from its notes, or saying hi. Begin writes the opener
  stage direction without `said`, so it isn't remembered as a player line.
- Timing (ApproachOp): none within APPROACH_QUIET_S of any chat (and 90 s after a game start), then a chance per
  check, at most 6 a game day. The launcher's debug mode makes them come often (about every minute). The blob
  checks every 300 frames: the game's logic runs at 30 fps, so that's 10 s.

## Gossip (native villager_chat.cpp GossipPart, AfterChat)
- AfterChat's Haiku notes call also returns "GOSSIP: <one sentence>" or "none": harmless, happy news only, nothing
  secret, private, embarrassing, unkind or romantic. At most 3 a game day go to ai_chat/gossip.txt
  ("day vid name: text", the same format as letters.txt; the sync tool merges it, and the launcher's Forget drops it).
- Who has heard it: FNV-1a of "day text vid" % 100 < {15, 45, 70, 85}% for the same day, 1, 2 and 3+ days later.
  It's the same on PC and phone, and after 7 days it's old news. A villager never hears its own.
- Persona: up to 2 heard items, shared only when asked, or (30% of chats) when a natural moment comes, at most one
  per chat, never repeated (the chat memory shows what was told).
- Log lines: "chat: news from X's chat for the town grapevine: ...", "chat: X has heard N bit(s) of gossip ...",
  "chat: X walks over to Y to chat".

## Debug menu (user request 2026-11-09: replaces the launcher's debug-mode switches for letters and visits)
- "Villager chat..." page (main.c PG_CHAT): "A letter from..." (residents list -> ai_letter_now -> op 11
  LETTER_NOW: native builds the persona on the fiber, writes the letter on a thread, JSON "now": posted at the next
  letter_tick, ~2 s after Claude finishes) and "Call a villager over" (approach_force: candidates from 1.5 to 12
  tiles, met or not; ap_force = 300 frames; op 10 with r3 = 1 skips the quiet time, the chance and the daily cap).
- Debug mode no longer changes letters (no forced letter after every chat) or visit timing.

## The player's reactions from *actions* in their lines (user request 2026-11-09)
- Native EmoteOf: the words inside *asterisks* -> an emotion id (EMOTE_WORDS: stem + short endings, the first
  table entry that matches wins, a few look-alikes excluded); op 12 EMOTE hands it to the blob once.
- Blob aichat.c ai_emote at EV_ASK (the line was sent): the stock reaction is player state 0xAF (FUN_006739b8),
  which would replace the talk's state (villager_kiss.md: avoid in a talk). So only its animation and icon play:
  FUN_00654170(pl, emo) starts them (emo -> pl+0x1554, frames -> countdown pl+0x5ba from table 0x951cbc +8). Then
  FUN_0065de40(pl, emo, 1) every frame (FUN_00269208 on the emotion at pl+0xcfc) returns 1 when the countdown hits
  0. After that: model anim 0xc (standing) and the eyes open again. Only the reaction state calls these in stock
  code, so whether the talk state lets the animation show is unverified until the user's test.
- User test 2026-11-09: the reaction shows, but the blush stayed on the player after the chat (visual only).
  Cause (I, from the decompile): an emotion's steps are 12-byte records {u16 anim, u8 effect, u8, u8 face mode,
  u8, u8 call kind, u8, u32 value} (table 0x951cbc: {steps, count, frames} per emotion). Blush 0x1a = step 0
  {anim 0x16d, effect 0x14 = the cheeks}, step 1 {anim 0x16e, effect '$' = all effects off}. The next step only
  starts when the model's animation ends (FUN_00269208), which a talk never lets happen, so '$' never came.
  Fix: at the end ai_emote_tick does what the neutral emotion does: FUN_00269bd8(pl+0xcfc+4, '$', 0, 0) (the 4
  effect slots of 0xfc bytes, state at +0xec), emotion +0x402 = 0, face +0x17 = 0, +0x10 = 0xfa, +0x12 = 0xfb
  (the talking-mouth pair). Built and installed on PC; awaiting the user's test. Blob space left: 0x4ec bytes.

## Blob space
The blob region (0xAF9000 + 0x180000: code + data + bss) was full. json_scratch went 16 -> 12 KB (the largest
json is 4.9 KB), leaving ~2.7 KB; after the debug pages and the reactions ~1.3 KB is left.
