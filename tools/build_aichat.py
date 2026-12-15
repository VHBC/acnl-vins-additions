"""Build the romfs half of the villager chat through Claude (blob/aichat.c; the PC build's
native/villager_chat.cpp asks Claude Code):
  Script/Flow/NNPC_ApB_Nickname.msbf      the stock nickname flow plus one branch at its entry: for a chat (the player
                                          held R; the blob answers BRANCH 0x60/0x6c with 1) our nodes, else stock
  Script/Talk/<P>_ApB_Nickname.umsbt      each personality's file plus our messages (same indices in all eight)
The chat's nodes:
  greeting -> ASK (EVENT 0xF0: the PC build's text box, up while 2) -> SENT? -> "Hmm..." -> WAIT (EVENT 0xF1: until
  the answer is in) -> READY? -> reply page (insert tag 5.0, one message per mood) -> PAGE? (more pages) ->
  GIFT? -> the stock hand-over (EVENT 0x17) -> GIVEN -> "Anything else?" [Say something / That's all!] -> ASK
  again, or END -> goodbye.
  A villager that came over to chat (blob kiss.c approach_tick, its own talk): CHAT? 2 -> WAIT (its opening line,
  asked for at BEGIN) -> the pages -> GIFT? 2 -> ASK (the player answers).
BRANCH 0x60 parameters (blob/aichat.c): 0x6c chat, 0x6b sent, 0x6a ready, 0x69 next page, 0x68 end, 0x6d gift,
0x6e given (0x6d/0x6e: no stock flow uses them). EVENT ids 0xF0/0xF1 reach the blob through the dispatcher hook in
build_mod.py; EVENT 0x17 is the game's own (TalkDemo).

The relationship scenes (the user's request, 2026-11-16; native/port_kiss.cpp "Relationships") are a branch in
front of the chat's: BRANCH 0x67 = which scene (0: none, on to the chat's branch). 1: the player confessed (the
Interact menu's Confess): the villager says yes, BRANCH 0x66 (they are partners now: the villager's nickname for the
player becomes a pet name, so [n] in the next line is it), the last line. 2: the villager confesses (it wrote a love
letter first and came over): the question with a choice, then BRANCH 0x66 (yes) or 0x65 (no) and its answer.
The stock flows use BRANCH 0x60 parameters 0x00..0x1c only.

Callbacks (the user's request, 2026-12-11): a plain talk (NNPC_Talk_Seq) that opens with a line about the last chat
is switched to this flow (native/port_aichat.cpp ai_callback_flow): B_CHAT 3 -> B_CB (BRANCH 0x64: 1..12 the line's
next page, shown with the reply messages; 0 = done: the blob replaces the flow with NNPC_Talk_Seq, the plain talk
goes on). B_CHAT 4 = end the talk (only if that replacement didn't happen).

  python -P tools/build_aichat.py [out_dir]       (default: mod/romfs/Script)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build_hangout as bh  # noqa: E402
import build_title as bt  # noqa: E402

SRC = bh.SRC
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script"
FLOW = "NNPC_ApB_Nickname"
P_CHAT, P_SEND, P_READY, P_PAGE, P_END = 0x6c, 0x6b, 0x6a, 0x69, 0x68
P_GIFT, P_GIVEN = 0x6d, 0x6e         # after the reply: 1 = the villager gives the gift; then: it's in the pockets
P_LOVE, P_YES, P_NO = 0x67, 0x66, 0x65   # the relationship scenes: which one; the answer (port_kiss.cpp)
P_CB = 0x64                          # a plain talk's callback line: its pages, then on to NNPC_Talk_Seq
EV_ASK, EV_WAIT = 0xF0, 0xF1         # flow EVENT ids answered by blob/aichat.c c_flow_event
EV_HANDOVER = 0x17                   # the game's TalkDemo, state 3: the villager turns and hands its item over (the
                                     # item at recept+0x130) with trans_pass1, the player takes it (FUN_0023623c)

# Reply variants in case order: must match MOODS in native/villager_chat.cpp. Expression numbers from the game's own
# dialogue (which [e:N] it uses with which kind of line).
MOODS = [("neutral", 37), ("happy", 38), ("laugh", 2), ("excited", 3), ("love", 4), ("surprised", 15),
         ("thinking", 11), ("sad", 41), ("crying", 14), ("annoyed", 6), ("angry", 7), ("embarrassed", 13)]

# The personality files' prefixes are the Japanese type names (checked 2026-11-09 against the stock letters and
# talks): AN sisterly (ane), BO lazy, FU normal, GE peppy (genki), HA jock, KO cranky (kowai), OT snooty, ZK smug.
GREET = {
    "AN": "[e:15]Oh, hey [n]! What's up?\nGot something on your mind?",
    "BO": "[e:15]Oh, hey [n]! You wanna\nchat? I'm all ears, [c].",
    "FU": "[e:38]Oh, [n]! Did you want to\ntalk? I'd love to chat!",
    "GE": "[e:38]Ooh, [n]! You wanna chat?\nYay! Tell me everything!",      # GE = peppy (genki)
    "HA": "[e:3]Yo, [n]! You wanna talk?\nLet's hear it, [c]!",
    "KO": "[e:6]Hmm? Oh, it's you, [n].\nWell? Spit it out.",              # KO = cranky (kowai)
    "OT": "[e:37]Oh, [n]. You wish to\nchat? Do go on, darling.",
    "ZK": "[e:37]Ah, [n]! Always a pleasure.\nWhat's on your mind?",
}
BYE = {
    "AN": "[e:38]Anytime, [n]! Catch you\nlater, [c]!",
    "BO": "[e:38]That was fun. Later, [n]!\nSee ya, [c]...",
    "FU": "[e:38]I loved chatting! See you\nsoon, [c]!",
    "GE": "[e:38]Byeee! Come chat again\nsoon, [c]!",
    "HA": "[e:3]Good talk! Stay strong,\n[c]!",
    "KO": "[e:37]Yeah, yeah. See you around,\n[c].",
    "OT": "[e:37]Lovely chat, darling. Do come\nby again, [c].",
    "ZK": "[e:38]A delightful chat. Until next\ntime, [c]!",
}
THINK = "[e:11]Hmm..."
MORE = ("[e:37]Anything else on your mind?", ["Say something", "That's all!"])


# ---- the relationship scenes. [n] is the villager's nickname for the player (the player's name until they are
# partners; a pet name after BRANCH 0x66). Scene 1: the player confessed.
YES1 = {
    "AN": "[e:15]Wait, what? You like me? Like,\nLIKE like me?[p][e:13]...Heh. Took you long enough.\nI like you too, [n]!",
    "BO": "[e:15]Huh? You like me? Like, more\nthan snacks?[p][e:13]Whoa... I like you too. A lot.\nBest day ever, [c].",
    "FU": "[e:15]O-oh! You like me? Really,\nreally?[p][e:13]I've liked you for so long,\n[n]. I feel the same way!",
    "GE": "[e:15]Wait, WHAT?! You LIKE like me?![p][e:3]Eeeee! I like you too! I like\nyou SO much, [c]!",
    "HA": "[e:15]Whoa, whoa! You like me? Like,\nfor real?![p][e:3]Me too! My heart's doing\nlaps right now, [c]!",
    "KO": "[e:15]Hmph. You like me, huh? Me?[p][e:13]...Well. I suppose I like you\ntoo. Don't go telling folks.",
    "OT": "[e:15]Oh! You fancy me, darling?\nHow terribly bold of you.[p][e:13]Well... I fancy you too. I have\nfor quite some time, [c].",
    "ZK": "[e:15]You like me? I had a feeling,\nbut hearing it...[p][e:4]I like you too, [n]. More\nthan I can say, [c].",
}
YES2 = {
    "AN": "[e:4]So we're a thing now. And\nyou're my [n] from now on!",
    "BO": "[e:4]You're my [n] now, OK?\nC'mere, I want a hug...",
    "FU": "[e:4]Now you're my [n]! Hehe!\nCome here, you!",
    "GE": "[e:4]You're my [n] now! Hehe!\nGimme a big hug!",
    "HA": "[e:4]You're my [n] now! Bring\nit in, [c]!",
    "KO": "[e:4]You're my [n] now. And\nyeah... c'mere.",
    "OT": "[e:4]You shall be my [n].\nNow come here, darling.",
    "ZK": "[e:4]Now you're my [n].\nCome here, you.",
}
# Scene 2: the villager confesses (after its letter): the question, then the answer to yes / to no.
ASK = {
    "AN": "[e:13]Hey, [n]. Got my letter?\nI meant every word.[p][e:4]So... will you be my partner?",
    "BO": "[e:13]Oh, hey... did you read my\nletter? I meant it all.[p][e:4]So, um... wanna be my partner?",
    "FU": "[e:13][n]... did you get my letter?\nI meant every single word.[p][e:4]Will you be my partner?",
    "GE": "[e:13]Did you read it? Did you?!\nI meant all of it!![p][e:4]Will you be my partner?! Please?",
    "HA": "[e:13]Hey! You got my letter, right?\nEvery word was true![p][e:4]So, will you be my partner?",
    "KO": "[e:13]You read my letter. Don't\nlaugh. I meant it.[p][e:4]So. You wanna be my partner?",
    "OT": "[e:13]Darling, you've read my letter,\nI trust? I meant every word.[p][e:4]Will you be my partner?",
    "ZK": "[e:13]You read my letter, I hope.\nEvery word was sincere.[p][e:4]Will you be my partner, [n]?",
}
ASK_CHOICES = ["Yes! I like you too!", "I'm sorry..."]
ASK_YES = {
    "AN": "[e:3]Yes! I knew it! You're my\n[n] now, got it?",
    "BO": "[e:3]Really? Whoa... You're my\n[n] now. Hug time?",
    "FU": "[e:3]Oh, I'm so happy! You're my\n[n] now! Come here!",
    "GE": "[e:3]EEEEE! You're my [n] now!\nThis is the BEST day!",
    "HA": "[e:3]YES! Best day of my life!\nC'mere, [n]!",
    "KO": "[e:3]Heh. Good. You're my [n]\nnow. Come here.",
    "OT": "[e:3]Splendid! You're my [n]\nnow, darling. Come here.",
    "ZK": "[e:3]You've made me so happy.\nCome here, my [n].",
}
ASK_NO = {
    "AN": "[e:41]Oh... OK. Thanks for being\nhonest with me.[p][e:37]We're still pals, right? Good,\n[c].",
    "BO": "[e:41]Aw... that's OK. I get it.[p][e:37]Still friends? I'd like that,\n[c].",
    "FU": "[e:41]Oh... I understand. Thank you\nfor being honest.[p][e:37]I hope we can still be friends,\n[c].",
    "GE": "[e:14]Waaah... OK. I'm OK! Really![p][e:37]We're still besties, right,\n[c]?",
    "HA": "[e:41]Oof. That's OK! Thanks for\nbeing straight with me.[p][e:37]Still training buddies, right,\n[c]?",
    "KO": "[e:41]...Fine. Forget I said\nanything.[p][e:37]We're still... friends. Yeah.",
    "OT": "[e:41]Oh. Well. That's... quite all\nright, darling.[p][e:37]Do let's remain friends, [c].",
    "ZK": "[e:41]I see. Thank you for your\nhonesty.[p][e:37]I hope we stay close, [c].",
}
LOVE_COUNT = 5


def messages(p):
    """Our messages for personality p, in order: greeting, thinking, the 12 reply variants, more?, goodbye; then the
    relationship scenes: yes 1, yes 2, the question, its yes, its no."""
    raws = [bh.T(GREET[p]), bh.T(THINK)]
    raws += [bt.tag(3, n) + bt.tag(5, 0) + bytes(2) for _, n in MOODS]     # [e:N] + insert 5.0
    raws += [bh.T_choice(*MORE), bh.T(BYE[p])]
    raws += [bh.T(YES1[p]), bh.T(YES2[p]), bh.T_choice(ASK[p], ASK_CHOICES), bh.T(ASK_YES[p]), bh.T(ASK_NO[p])]
    return raws


def build_flow(first, file_id):
    d, secs, nodes, bt_, pool = bh.flow_parts(FLOW)
    nn, nb = len(nodes), len(bt_)
    entry = [i for i, n in enumerate(nodes) if n[0] == 4]
    assert len(entry) == 1, entry
    entry = entry[0]
    msgs = [n for n in nodes if n[0] == 1]
    assert msgs and all(n[6] == file_id for n in msgs), "the flow's text file id"
    M_GREET, M_THINK, M_REPLY0 = first, first + 1, first + 2
    M_MORE, M_BYE = first + 2 + len(MOODS), first + 3 + len(MOODS)
    B_CHAT, GREET_, ASK, B_SEND, THINK_, WAIT, B_READY = range(nn, nn + 7)
    REPLY = [nn + 7 + k for k in range(len(MOODS))]
    B_PAGE, MORE_, CHOICE, B_END, BYE_ = range(nn + 7 + len(MOODS), nn + 12 + len(MOODS))
    B_GIFT, GIVE, B_GIVEN = range(nn + 12 + len(MOODS), nn + 15 + len(MOODS))
    new, add_bt = [], []
    # the callback's nodes go last (after the relationship scenes' 10): B_CB, then a page message per mood
    B_CB = B_GIVEN + 1 + 10
    CB_REPLY = [B_CB + 1 + k for k in range(len(MOODS))]

    def branch(param, targets):
        new.append([2, 0, 0, param, 0, 0xffff, 0x60, len(targets), nb + len(add_bt)])
        add_bt.extend(targets)

    def msg(index, nxt):
        new.append([1, 0xff, 0, 0, 0, nxt, file_id, index, 0])

    branch(P_CHAT, [nodes[entry][5], GREET_, WAIT, B_CB, 0xffff])   # B_CHAT: 0 = stock, 1 = our chat, 2 = the
                                                                    # villager came over: its opening line first,
                                                                    # 3 = a callback line, 4 = end (see above)
    msg(M_GREET, ASK)                                               # GREET
    new.append([3, 6, 0, 0, 0, B_SEND, EV_ASK, 0, 0])               # ASK: the text box (the blob waits on it)
    branch(P_SEND, [MORE_, THINK_])                                 # B_SEND: 0 = cancelled, 1 = sent
    msg(M_THINK, WAIT)                                              # THINK: "Hmm..."
    new.append([3, 6, 0, 0, 0, B_READY, EV_WAIT, 0, 0])             # WAIT: until the answer is in
    branch(P_READY, [WAIT] + REPLY + [MORE_])                       # B_READY: (0 wait), 1..12 a page, 13 nothing
    for k in range(len(MOODS)):
        msg(M_REPLY0 + k, B_PAGE)                                   # REPLY_k: [e:N] + the page
    branch(P_PAGE, [B_GIFT] + REPLY)                                # B_PAGE: 0 done (-> the gift?), 1..12 next page
    msg(M_MORE, CHOICE)                                             # MORE: "Anything else?" + choice
    new.append([2, 6, 0, 0, 0, 0xffff, 0x0003, 2, nb + len(add_bt)])   # CHOICE (as stock node 12)
    add_bt.extend([ASK, B_END])
    branch(P_END, [BYE_, BYE_])                                     # B_END: the blob ends the chat
    msg(M_BYE, 0xffff)                                              # BYE: the talk ends
    branch(P_GIFT, [MORE_, GIVE, ASK])                              # B_GIFT: 1 = the villager gives its gift now,
                                                                    # 2 = that was its opening line: the player
                                                                    # answers
    new.append([3, 6, 0, 0, 0, B_GIVEN, EV_HANDOVER, 0, 0])         # GIVE: the stock hand-over, param 0
    branch(P_GIVEN, [MORE_, MORE_])                                 # B_GIVEN: the blob checks the pockets
    assert len(new) == B_GIVEN - nn + 1, (len(new), B_GIVEN - nn + 1)
    # the relationship scenes, in front of the chat's branch
    M_YES1 = M_BYE + 1
    M_YES2, M_ASK, M_ASKYES, M_ASKNO = M_YES1 + 1, M_YES1 + 2, M_YES1 + 3, M_YES1 + 4
    B_LOVE, YES1_, B_YES1, YES2_, ASK_, ASK_CH, B_YES2, ASKYES_, B_NO, ASKNO_ = range(nn + len(new), nn + len(new) + 10)
    branch(P_LOVE, [B_CHAT, YES1_, ASK_])                          # B_LOVE: 0 = on to the chat's branch, 1 the
                                                                    # villager answers a confession, 2 it confesses
    msg(M_YES1, B_YES1)                                             # YES1: "I like you too!"
    branch(P_YES, [YES2_, YES2_])                                   # B_YES1: partners now (the nickname: a pet name)
    msg(M_YES2, 0xffff)                                             # YES2: "you're my <pet name>": the talk ends
    msg(M_ASK, ASK_CH)                                              # ASK: the question + choice
    new.append([2, 6, 0, 0, 0, 0xffff, 0x0003, 2, nb + len(add_bt)])   # ASK_CH (as the chat's CHOICE)
    add_bt.extend([B_YES2, B_NO])
    branch(P_YES, [ASKYES_, ASKYES_])                               # B_YES2: partners now
    msg(M_ASKYES, 0xffff)                                           # ASKYES: the talk ends
    branch(P_NO, [ASKNO_, ASKNO_])                                  # B_NO: turned down
    msg(M_ASKNO, 0xffff)                                            # ASKNO: the talk ends
    assert len(new) == ASKNO_ - nn + 1, (len(new), ASKNO_ - nn + 1)
    assert nn + len(new) == B_CB, (nn + len(new), B_CB)
    branch(P_CB, [entry] + CB_REPLY)                                # B_CB: 0 = done (the flow is replaced; as the
                                                                    # walk's WSTOP, on to the entry), 1..12 a page
    for k in range(len(MOODS)):
        msg(M_REPLY0 + k, B_CB)                                     # CB_REPLY_k: [e:N] + the page
    assert len(new) == CB_REPLY[-1] - nn + 1, (len(new), CB_REPLY[-1] - nn + 1)
    nodes[entry][5] = B_LOVE
    nodes += new
    bt_ += add_bt
    return bh.flow_pack(d, secs, nodes, bt_, pool, len(new), len(add_bt))


def main():
    os.makedirs(f"{OUT}/Flow", exist_ok=True)
    os.makedirs(f"{OUT}/Talk", exist_ok=True)
    counts = {}
    for p in bh.PERS:                    # the files differ (17 or 18 messages): ours start after the longest
        d = open(f"{SRC}/Talk/{p}_{FLOW[5:]}.umsbt", "rb").read()
        part0 = struct.unpack_from("<II", d, 0)
        t = dict(bt.sections(d[part0[0]:part0[0] + part0[1]]))[b"TXT2"]
        counts[p] = struct.unpack_from("<I", t, 0)[0]
    first = max(counts.values())
    for p in bh.PERS:
        d = open(f"{SRC}/Talk/{p}_{FLOW[5:]}.umsbt", "rb").read()
        raws = [bytes(2)] * (first - counts[p]) + messages(p)       # empty fillers keep the indices equal
        open(f"{OUT}/Talk/{p}_{FLOW[5:]}.umsbt", "wb").write(bh.build_umsbt(d, raws, first=counts[p]))
    if bh.TOO_WIDE:
        for w, line in bh.TOO_WIDE:
            print(f"TOO WIDE ({w} px): {line!r}")
        sys.exit(1)
    file_id = [n for n in bh.flow_parts(FLOW)[2] if n[0] == 1][0][6]
    open(f"{OUT}/Flow/{FLOW}.msbf", "wb").write(build_flow(first, file_id))
    print(f"{FLOW}: chat, callback and relationship branches added; messages {first}..{first + 3 + len(MOODS) + LOVE_COUNT} in 8 "
          f"text files; file id {file_id:#x}")


if __name__ == "__main__":
    main()
