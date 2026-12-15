# villager_callbacks — plain talks that open with a line about the last chat (2026-12-11)

The user's pick from "more villager chat" ideas: "Callbacks in normal talks". Built 2026-12-11, awaiting the in-game
test.

## How the game picks a villager's talk
- FUN_00634e58 (the base flow pick; hooked: port_kiss.cpp c_npc_talkflow) ends with FUN_002371cc(recept, suffix):
  FUN_00811b38 formats "NNPC_%s", then FUN_005dc374(recept + 0x7c, name, name) stores it twice: the flow file
  string at (recept + 0x7c) + 0xc and the entry label at + 0x38 (sead SafeStrings: vtable, then the char * at
  +4, so the file name's text is at *(recept + 0x8c)). FUN_006001f0 (the talk's start) reads both and runs
  FUN_005f4860(flow, file, label).
- The picks in FUN_00634e58: Ev_Carnival, Ev_Countdown, Ev_Xmas, Ev_Setsubun (events), else "Talk_Seq": every plain
  talk is NNPC_Talk_Seq (quests, requests, moving out are branches inside it and the NNPC_Approach flows).
- A villager's pending request: its 0x50-byte runtime entry (npc + 0x102c) byte +0x24, 0x21 = none (see
  villager_kiss.md / hangout notes). Callbacks skip a villager with one.

## Replacing the running flow
- FUN_0060028c(runner, file, label) (runner = *(recept + 0x84)): sets the current flow's stop flag
  (*(runner + 0x18) + 0x1c = 1) and the next flow's names (+0x80 file, +0x84 label, +0x88 = -1). The walk's WSTOP
  (build_hangout.py) uses it the same way with label 0, then points its BRANCH at the flow's entry node.

## Our flow (tools/build_aichat.py, native/port_aichat.cpp ai_callback_flow / ai_branch P_CB)
- After a chat: native WriteCallback (worker thread, the chat model with the villager's persona) writes one line
  "for next time" (mood tag + < 130 chars, <= 2 pages) or "none"; kept in <town>/ai_chat/callbacks.txt
  (append-only: "<day> <vid> NEW <unix time> <name>\t<text>" / "<day> <vid> SAID").
- A plain talk (player-started, R not held, flow string = NNPC_Talk_Seq, no request, not on a walk, no chat on):
  CALLBACK op decides (waiting line, not within 10 min the same game day, <= 3 game days old, 60% a talk). Then the
  flow becomes ApB_Nickname: B_CHAT answers 3 -> B_CB (BRANCH 0x64): each page via the insert tag 5.0 and the reply
  messages (one per mood), then 0: FUN_0060028c(runner, "NNPC_Talk_Seq", 0) and the entry node: the plain talk runs.
  B_CHAT 4 (ai_cb_left) ends the talk should the flow ever come back to B_CHAT before the replacement took over.
- Look: ai_look 3 = the stock window, only the message palette whitened (the insert would draw in a palette colour).
- The line goes into the villager's chat memory file when shown, so the next chat knows it was said.
- Unverified: that the plain talk after the replacement starts with its greeting as usual (the walk's use of
  FUN_0060028c is the only proof the runner switches mid-flow).
