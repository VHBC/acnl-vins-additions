"""Build the romfs half of "Ask to hang out" (blob/kiss.c, hangout_*):

  Script/Talk/<P>_Q08_Req.umsbt, <P>_Q09_Req.umsbt   each personality's request text plus one new message
                                                      (label "007", index 6): the villager agreeing to the
                                                      player's invitation, in that personality's voice
  Script/Flow/NNPC_Q08_Req.msbf, NNPC_Q09_Req.msbf    the stock "right now" visit requests plus one branch at
                                                      the entry: for a hangout the player asked for, the new
                                                      message, then the stock "accepted" event and the visit

The game builds a talk's flow name as "NNPC_" + suffix (FUN_002371cc); for the hangout talk the blob starts
"Q08_Req"/"Q09_Req" directly (no greeting) and answers the added branch. MSG nodes name a text file id and an index; the personality's file is chosen by the game,
so index 6 must be the new message in all eight files (each has 6 messages in each of its 3 languages).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
SRC = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Script"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script"
PERS = ["AN", "BO", "FU", "GE", "HA", "KO", "OT", "ZK"]   # sisterly lazy normal cranky jock peppy snooty smug
NEW_INDEX = 6

import fontwidth
_FONT = fontwidth.Font()
LINE_MAX = 310          # talk window: about 320 px of Garden_msg_size16 (99.5% of villager lines fit 320)
NAME_W = 90             # room kept for a catchphrase / the player's name
TOO_WIDE = []
def check_width(s):
    """Each line (split on newlines and [p]) must fit the talk window; tags count as below."""
    import re
    for page in s.split("[p]"):
        for line in page.split(chr(10)):
            w = _FONT.width(re.sub(r"\[[^\]]*\]", "", line)) + NAME_W * (line.count("[c]") + line.count("[n]"))
            if w > LINE_MAX: TOO_WIDE.append((w, line))

def T(s):
    """Text with the game's tags: [p] page break, [c] catchphrase (with its emphasis cue), [n] player name,
    [e:N] villager expression N."""
    import re
    check_width(s)
    out = b""
    for part in re.split(r"(\[[^\]]*\])", s):
        if part == "[p]": out += bt.tag(0, 4)
        elif part == "[c]": out += bt.tag(14, 3) + bt.tag(5, 7)
        elif part == "[n]": out += bt.tag(5, 8)
        elif part.startswith("[e:"): out += bt.tag(3, int(part[3:-1]))
        elif part: out += bt.u16(part)
    return out + bytes(2)

# Q08: the villager comes to the PLAYER's house now (the player leads). Q09: the player goes to the
# VILLAGER's house now (stock: "You lead, and I'll follow!"). Expressions as the game uses them: 15 surprise
# at the start of a question, 38 delight.
LINES = {
    "AN": ("[e:15]Huh? You want me to come\nover to your place? Right now?[p][e:38]Heck yeah, I'm in! Lead the way,\n[c]!",
           "[e:15]Whoa, you wanna hang out at my\nplace? Right now?[p][e:38]Sure thing! Just don't mind the\nmess, OK? Let's go, [c]!"),
    "BO": ("[e:15]Oh, you want me to come over to\nyour house? Like...right now?[p][e:38]Ooh, sounds fun! Do you have\nsnacks? Lead the way, [c]!",
           "[e:15]Wanna come over to my place?\nRight now?[p][e:38]Yeah, sure! I was just gonna nap\nanyway. Let's go, [c]!"),
    "FU": ("[e:15]Oh! You're inviting me over to\nyour house? Right now?[p][e:38]I'd love to! I'll be on my best\nbehavior. Lead on, [c]!",
           "[e:15]You'd like to come to my house?\nRight now?[p][e:38]Oh, how lovely! I'll make us some\ntea when we get there, [c]!"),
    "KO": ("[e:15]Hmph. You want me to come see\nyour place, huh? Right now?[p]...Fine. But only 'cause you asked\nnice. Lead the way, [c].",
           "[e:15]Wanna come over to my place?\nNow? Heh. Nobody ever asks that.[p]All right, all right. Let's go. And\ndon't touch anything, [c]."),
    "HA": ("[e:15]Whoa, an invite to your place?!\nRight now? You bet![p][e:38]I'll jog the whole way there!\nLead on, [c]!",
           "[e:15]You wanna see my place? Right\nnow? Heck yeah![p][e:38]Time to show you my legendary\ntraining palace! Let's move,\n[c]!"),
    "GE": ("[e:15]Omigosh! You're inviting me over?!\nRight now?![p][e:38]Yes, yes, YES! This is gonna be the\nbest! Lead the way, [c]!",
           "[e:15]Eee! You wanna see my place?!\nRight now?![p][e:38]OK, OK! It's gonna be soooo fun!\nLet's go, [c]!"),
    "OT": ("[e:15]Oh? You're inviting me over?\nHow thoughtful of you, darling.[p]Very well. I shall grace your place\nwith a visit. Lead on, [c].",
           "[e:15]You'd like to see my home? Well,\nI suppose you've earned it.[p]Come along, then. Just try not to\nbe too dazzled, [c]."),
    "ZK": ("[e:15]You want me to drop by?\nRight now? I'd be honored.[p][e:38]I'll bring my charming company.\nAfter you, [c]!",
           "[e:15]You'd like to see my place? Right\nnow? Great idea.[p][e:38]I think you'll find it's very me.\nLet's go, [c]!"),
}

# "Go for a walk": the villager agrees, then follows the player (blob/kiss.c walk_*). In <P>_Q08_Req, index 7.
WALK = {
    "AN": "[e:15]A walk? With me? Heck yeah!\nLet's get some fresh air![p][e:38]You lead, I'll follow, [c]!",
    "BO": "[e:15]A walk? Ooh, OK! Maybe we'll find\nsome snacks along the way![p][e:38]Lead the way, [c]!",
    "FU": "[e:15]Oh, a walk together? That sounds\nlovely![p][e:38]I'd love to come along, [c]!",
    "KO": "[e:15]A walk, huh? My knees aren't what\nthey used to be...[p]Heh. Fine, I'll come along. Don't go\ntoo fast, [c].",
    "HA": "[e:15]A walk? How about a power walk?![p][e:38]Great cardio! Lead on, [c]!",
    "GE": "[e:15]Omigosh, a walk together?![p][e:38]That's so cute! Let's go, let's go,\n[c]!",
    "OT": "[e:15]A stroll, darling? How delightful.[p]Very well, I'll accompany you.\nLead on, [c].",
    "ZK": "[e:15]A walk with me? Excellent taste.[p][e:38]After you. I'll be right behind you,\n[c]!",
}

# "Compliment": the villager's reaction to a compliment the player gives it (blob/kiss.c, hangout kind 3), one of
# four at random (the game's random branch, type 0x5d). Vague on purpose: villagers are every kind of animal.
# Expressions: 26 flattered ("Aww, cut it out!"), 39 embarrassed, 38 delighted, 1 pleased. <P>_Q08_Req 11-14.
COMPLIMENT_PARAM = 0x77
COMPLIMENT = {          # a slight romantic undertone, never spelled out
    "AN": ["[e:26]Aww, cut it out! You're gonna\nmake me blush, [c]!",
           "[e:39]Wh-where'd that come from?\n...Heh. You sure know how to\nget to me, [c].",
           "[e:38]Heh, you always know just what\nto say to me, [c].",
           "[e:26]Keep talkin' like that and I might\nstart gettin' ideas, [c]!"],
    "BO": ["[e:26]Aww... That makes me feel all\nwarm and fuzzy inside, [c].",
           "[e:39]Oh! Um... Nobody ever says\nstuff like that to me...\nThanks, [c].",
           "[e:38]Heh heh... Hanging out with you\nis my favorite thing, [c].",
           "[e:26]You're the sweetest... You know\nthat, right, [c]?"],
    "FU": ["[e:26]Oh my... You've got my heart\nall aflutter, [c]!",
           "[e:39]Goodness... I don't know what\nto say. That means a lot from you.",
           "[e:38]Hee hee! You always know how\nto make my day, [c].",
           "[e:26]You're too kind... I'll be\nthinking about that all day,\n[c]."],
    "KO": ["[e:26]Hmph. Flattery won't work on\nme... OK, maybe a little,\n[c].",
           "[e:39]Wh-what's gotten into you?\n...Not that I mind, [c].",
           "Bah! Cut it out! ...I mean it.\n...OK, maybe say it again,\n[c].",
           "[e:26]Heh. You're not so bad yourself,\nyou know that, [c]?"],
    "HA": ["[e:26]Whoa... My heart's racing, and\nI didn't even work out, [c]!",
           "[e:38]Ha! You always know how to\npump me up, [c]!",
           "[e:39]Aw, you're gonna make me blush!\nKeep that up, [c]!",
           "[e:26]Coming from you? That means\nmore than any trophy, [c]."],
    "GE": ["[e:26]Eee! Stop it, you're gonna\nmake my heart explode,\n[c]!",
           "[e:39]Wh-whaaat? You really think so?\nHee hee... [c]!",
           "[e:38]Omigosh, you're the sweetest!\nI'm, like, totally blushing,\n[c]!",
           "[e:26]You always say the nicest\nthings to me... Hee hee, [c]."],
    "OT": ["[e:26]Oh, darling... You do know how\nto make a lady blush, [c].",
           "[e:1]Why, thank you. Coming from you,\nit means rather a lot, [c].",
           "[e:39]My, my... You've quite caught\nme off guard, [c].",
           "[e:26]Oh, stop. ...No, really, do go\non, [c]."],
    "ZK": ["[e:26]Heh... Now you've got me\nblushing, [c].",
           "[e:1]Coming from you, that means\nmore than you know, [c].",
           "[e:38]You have excellent taste...\nin friends especially, [c].",
           "[e:39]Careful... Talk like that might\nsweep me off my feet, [c]."],
}

# Talking to the villager during the walk (blob pauses the walk): its question with the player's choice, then the
# reply to "Keep walking!" or to "Let's call it a day." (the blob ends the walk). In <P>_Q08_Req, indexes 8, 9, 10.
WALK_OPTIONS = ["Keep walking!", "Let's call it a day."]
WALK_TALK = {
    "AN": ("[e:15]What's up? This walk's been great!\nWanna keep going?",
           "[e:38]Heck yeah! Lead on, [c]!",
           "[e:38]That was a blast! Let's do it again\nsometime, [c]!"),
    "BO": ("Whew, all this walking is making me\nhungry... Wanna keep going?",
           "[e:38]OK! Maybe we'll find snacks,\n[c]!",
           "That was fun! I'm gonna go find a\nsnack now, [c]."),
    "FU": ("[e:38]I'm having such a nice time!\nShall we keep walking?",
           "[e:38]Wonderful! Lead on, [c]!",
           "[e:38]Thank you for the lovely walk!\nLet's do it again soon, [c]!"),
    "KO": ("Hmph. My feet are getting tired...\nYou wanna keep going or what?",
           "Fine, fine. Lead on, [c].",
           "Heh. Not bad. Maybe we'll do\nthis again sometime, [c]."),
    "HA": ("[e:15]Feelin' the burn yet?! Want to keep\nthis walk going?",
           "[e:38]That's the spirit!\nLet's move, [c]!",
           "[e:38]Great workout! Same time next\nweek, [c]?"),
    "GE": ("[e:38]This is so fun!\nWanna keep walking?!",
           "[e:38]Yay! Let's goooo, [c]!",
           "[e:38]That was the best walk ever! Let's\ndo it again, [c]!"),
    "OT": ("What a pleasant stroll, darling.\nShall we continue?",
           "Very well. Do lead on, [c].",
           "A delightful stroll. You may\nwalk with me again, [c]."),
    "ZK": ("Quite the scenic route!\nShall we carry on?",
           "[e:38]Splendid. After you, [c]!",
           "[e:38]A pleasure, as always. Until next\ntime, [c]!"),
}
# "Give top" (blob/wear.c, hangout kinds 4-6): the villager's "what is it?" before the pockets open (<P>_Q08_Req 15),
# its reaction once it has changed into the top, one of four at random (16-19), and its line when the player gives
# nothing after all (20). Expressions: 15 surprise, 38 delight, 26 flattered, 39 embarrassed, 1 pleased.
GIVE_ASK_PARAM, GIVE_THANKS_PARAM, GIVE_NONE_PARAM = 0x76, 0x75, 0x74
GIVE_ASK = {
    "AN": "[e:15]Huh? What is it, [c]?",
    "BO": "[e:15]Huh? What is it? Is it food,\n[c]?",
    "FU": "[e:15]Oh? What is it, [c]?",
    "KO": "[e:15]Huh? What is it? Spit it out,\n[c].",
    "HA": "[e:15]Huh? What is it? Whatcha got,\n[c]?",
    "GE": "[e:15]Huh? What is it?! Is it a\nsurprise, [c]?!",
    "OT": "[e:15]Hm? What is it, darling?",
    "ZK": "[e:15]Huh? What is it? Something\nfor me, [c]?",
}
GIVE_THANKS = {
    "AN": ["[e:38]Ooh, this is so my style! How\ndo I look? Sharp, huh, [c]?",
           "[e:38]Heck yeah, it fits perfect! You\nknow me so well, [c]!",
           "[e:26]Aww, you got this for me? I'm\ngonna wear it with pride,\n[c]!",
           "[e:38]Whaddaya think? I'm gonna turn\nsome heads in this, [c]!"],
    "BO": ["[e:38]Ooh, it's so comfy! I could nap\nin this all day, [c].",
           "[e:38]Heh heh, how do I look? Pretty\ngood, right, [c]?",
           "[e:26]For me? Aww... I'm gonna wear\nit every day, [c].",
           "[e:38]It's so soft! It's like wearing\na big hug, [c]."],
    "FU": ["[e:38]Oh, it's lovely! How do I look,\n[c]?",
           "[e:26]You picked this out for me? I'll\ntreasure it, [c]!",
           "[e:38]It fits perfectly! You have such\ngood taste, [c].",
           "[e:38]I feel so fresh and new! Thank\nyou so much, [c]!"],
    "KO": ["Hmph. Not bad. Not bad at all,\n[c].",
           "[e:39]Wh-what are you staring at?\n...It looks good, doesn't it,\n[c]?",
           "Heh. Haven't had new duds in\nages. ...Thanks, [c].",
           "Bah, I don't usually go for this\nstuff. ...But I'll keep it on,\n[c]."],
    "HA": ["[e:38]Whoa, this is great! Perfect for\nmy morning run, [c]!",
           "[e:38]Check it out! Does it make my\nmuscles look bigger, [c]?",
           "[e:38]Fits like a champ! I'm ready to\ntake on the world, [c]!",
           "[e:26]You got this for me? Now that's\nwhat I call teamwork, [c]!"],
    "GE": ["[e:38]Eee! It's soooo cute! How do I\nlook, [c]?!",
           "[e:38]Omigosh, I love it! I'm never\ntaking it off, [c]!",
           "[e:26]You picked this out just for me?!\nYou're the best, [c]!",
           "[e:38]Twirl! Twirl! Isn't it perfect,\n[c]?!"],
    "OT": ["Hmm... Well, it isn't couture, but\nI suppose it suits me, [c].",
           "[e:1]How thoughtful, darling. I do\nlook rather divine, don't I,\n[c]?",
           "[e:38]My, this is actually quite chic.\nYou have taste after all,\n[c].",
           "[e:26]Only someone special could\nget me to wear this, [c]."],
    "ZK": ["[e:38]Well? I make this look good,\ndon't I, [c]?",
           "[e:1]Excellent choice. It really\nbrings out my best features,\n[c].",
           "[e:38]Stylish. Just like the one who\ngave it to me, [c].",
           "[e:26]You picked this for me? You\nreally know my style, [c]."],
}
GIVE_NONE = {
    "AN": "Huh? Nothing? OK, you're\nweird, [c].",
    "BO": "Oh... It wasn't a snack?\nOK, [c]...",
    "FU": "Oh, never mind? That's all right,\n[c]!",
    "KO": "Hmph. Quit wasting my time,\n[c].",
    "HA": "Huh? Nothing? OK, back to my\nworkout, [c]!",
    "GE": "Aww, no surprise? Boo,\n[c]!",
    "OT": "Nothing at all? How\npeculiar, darling.",
    "ZK": "Nothing? A tease, are you,\n[c]?",
}
GIVE_FIRST = NEW_INDEX + 9            # 15: ask, 16-19: reactions, 20: nothing given

def T_choice(s, options):
    """Text ending in a choice window (B picks the last option), as bt.choice_msg but with T()'s tags."""
    n = len(options); body = T(s)[:-2]
    return body + bt.tag(15, n - 2 + 5, bytes(2 * n)) + bt.u16("\n" + "\n".join(options)) + bytes(2)

def append_msg(m, raw, label, expect):
    secs = dict(bt.sections(m)); order = [t for t, _ in bt.sections(m)]
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    assert n == expect, n
    offs = [struct.unpack_from("<I", t, 4 + i * 4)[0] for i in range(n)] + [len(t)]
    allm = [t[offs[i]:offs[i + 1]] for i in range(n)] + [raw]
    out = struct.pack("<I", len(allm)); pos = 4 + 4 * len(allm); blob = b""
    for r in allm:
        out += struct.pack("<I", pos + len(blob)); blob += r
    secs[b"TXT2"] = out + blob
    if b"ATR1" in secs:
        a = secs[b"ATR1"]; cnt, esz = struct.unpack_from("<II", a, 0)
        assert cnt == n and len(a) >= 8 + cnt * esz
        secs[b"ATR1"] = struct.pack("<II", len(allm), esz) + a[8:8 + cnt * esz] + a[8:8 + esz]   # same attributes as message 0
    l = secs[b"LBL1"]; nb = struct.unpack_from("<I", l, 0)[0]; labels = []
    for i in range(nb):
        c, o = struct.unpack_from("<II", l, 4 + i * 8)
        for _ in range(c):
            ln = l[o]; labels.append((l[o + 1:o + 1 + ln].decode(), struct.unpack_from("<I", l, o + 1 + ln)[0])); o += 5 + ln
    labels.append((label, n))
    buckets = [[] for _ in range(nb)]
    for name, idx in labels: buckets[bt.label_hash(name, nb)].append((name, idx))
    head = struct.pack("<I", nb); pos = 4 + 8 * nb; lb = b""
    for b_ in buckets:
        head += struct.pack("<II", len(b_), pos + len(lb))
        for name, idx in b_: lb += bytes([len(name)]) + name.encode() + struct.pack("<I", idx)
    secs[b"LBL1"] = head + lb
    return bt.pack_sections(m, [(t_, secs[t_]) for t_ in order])

def build_umsbt(d, raws, first=None):
    """Append the messages raws (indexes NEW_INDEX, NEW_INDEX + 1, ...) to every language part."""
    hdr = struct.unpack_from("<I", d, 0)[0]
    parts = [struct.unpack_from("<II", d, i) for i in range(0, hdr, 8)]
    out = bytearray(hdr); body = b""
    for i, (o, s) in enumerate(parts):
        if not s: continue
        m = d[o:o + s]
        base = NEW_INDEX if first is None else first
        for k, raw in enumerate(raws):
            m = append_msg(m, raw, f"{base + k + 1:03d}", base + k)
        struct.pack_into("<II", out, i * 8, hdr + len(body), len(m)); body += m; body += bytes(-len(body) % 16)
    return bytes(out) + body

HANG_PARAM = 0x7f                     # BRANCH type 0x60 parameter answered by the blob (c_npc_branch): 1 = forced
WALK_PARAM = 0x7e                     # ... 1 = "Go for a walk": the walk line (index NEW_INDEX + 1), then the stock
                                      #     accepted + start-visit events: the game's own following (blob/kiss.c)
WTALK_PARAM = 0x7d                    # ... 1 = talking to the walker: question (NEW_INDEX + 2) with a choice, then
                                      #     keep going (NEW_INDEX + 3) or stop (asks WSTOP_PARAM, NEW_INDEX + 4)
WSTOP_PARAM = 0x7c                    # ... asked only on "Let's call it a day.": the blob ends the walk

def build_flow(src_name, accept, after_accept, walk=False):
    """The stock request flow with one branch added at its entry: for a hangout the player asked for (blob
    answers BRANCH 0x60/HANG_PARAM with 1), the new message (index NEW_INDEX of the ask's text file), then a
    copy of the stock "accepted" event going straight to the start of the visit (skipping the ask, its choice
    and the random OK line). Otherwise the stock flow runs unchanged. The flow keeps its name, so the game's
    per-flow handlers (looked up by flow name) still apply."""
    d = open(f"{SRC}/Flow/{src_name}.msbf", "rb").read()
    secs = bt.sections(d); f = dict(secs)[b"FLW3"]
    nn, nb = struct.unpack_from("<HH", f, 0)
    nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i * 16)) for i in range(nn)]
    bt_ = [struct.unpack_from("<H", f, 0x10 + nn * 16 + i * 2)[0] for i in range(nb)]
    pool = f[0x10 + nn * 16 + nb * 2:]
    asks = [n for n in nodes if n[0] == 1]
    file_id = asks[0][6]
    assert all(n[6] == file_id for n in asks[:3])
    assert nodes[0][0] == 4 and nodes[accept][0] == 3 and nodes[accept][1] == 6, (nodes[0], nodes[accept])
    B, M_, E = nn, nn + 1, nn + 2
    new = [[2, 0, 0, HANG_PARAM, 0, 0xffff, 0x60, 2, len(bt_)],      # BRANCH: 0 = stock, 1 = hangout
           [1, 0xff, 0, 0, 0, E, file_id, NEW_INDEX, 0],              # MSG: the new line
           list(nodes[accept])]                                      # EVENT: accepted ...
    new[2][5] = after_accept                                         # ... then the start of the visit
    bt_ += [nodes[0][5], M_]
    nodes[0][5] = B
    nbt = 2
    if walk:                                                         # entry -> walk branch -> [hangout branch, walk line]
        W, MW = nn + len(new), nn + len(new) + 1
        new += [[2, 0, 0, WALK_PARAM, 0, 0xffff, 0x60, 2, len(bt_)],
                [1, 0xff, 0, 0, 0, 0xffff, file_id, NEW_INDEX + 1, 0]]   # the walk line ...
        new[-1][5] = nn + len(new)                                     # ... then accepted and the follow starts
        new += [list(nodes[accept])]; new[-1][5] = after_accept
        bt_ += [B, MW]
        nodes[0][5] = W
        nbt += 2
        # talking to the walker: entry -> [walk branch, question] ; choice 0 -> keep going, 1 -> stop
        T0 = nn + len(new)
        Q, C, K, SB, S, EK = T0 + 1, T0 + 2, T0 + 3, T0 + 4, T0 + 5, T0 + 6
        new += [[2, 0, 0, WTALK_PARAM, 0, 0xffff, 0x60, 2, len(bt_)],          # T0: walk talk?
                [1, 0xff, 0, 0, 0, C, file_id, NEW_INDEX + 2, 0],              # Q: the question + choice
                [2, 6, 0, 0, 0, 0xffff, 0x0003, 2, len(bt_) + 2],             # C: the choice (as stock node 9)
                [1, 0xff, 0, 0, 0, EK, file_id, NEW_INDEX + 3, 0],             # K: "keep going" reply
                [2, 0, 0, WSTOP_PARAM, 0, 0xffff, 0x60, 2, len(bt_) + 4],     # SB: tell the blob to stop
                [1, 0xff, 0, 0, 0, 0xffff, file_id, NEW_INDEX + 4, 0],         # S: goodbye
                list(nodes[accept])]                                           # EK: accepted again ...
        new[-1][5] = after_accept                                              # ... and the follow restarts
        bt_ += [W, Q, K, SB, S, S]
        nodes[0][5] = T0
        nbt += 6
    if walk:                                                         # "Compliment": entry -> [the rest, 4 at random]
        CB = nn + len(new)
        RND, M0 = CB + 1, CB + 2
        new += [[2, 0, 0, COMPLIMENT_PARAM, 0, 0xffff, 0x60, 2, len(bt_)],
                [2, 0, 0, 0, 0, 0xffff, 0x5d, 4, len(bt_) + 2]]            # the game's random branch
        new += [[1, 0xff, 0, 0, 0, 0xffff, file_id, NEW_INDEX + 5 + k, 0] for k in range(4)]
        bt_ += [nodes[0][5], RND] + [M0 + k for k in range(4)]
        nodes[0][5] = CB
        nbt += 6
        for prm, first, count in ((GIVE_ASK_PARAM, GIVE_FIRST, 1), (GIVE_THANKS_PARAM, GIVE_FIRST + 1, 4),
                                  (GIVE_NONE_PARAM, GIVE_FIRST + 5, 1)):   # "Give top": entry -> [the rest, ours]
            GB = nn + len(new)
            new += [[2, 0, 0, prm, 0, 0xffff, 0x60, 2, len(bt_)]]
            if count == 1:
                new += [[1, 0xff, 0, 0, 0, 0xffff, file_id, first, 0]]
                bt_ += [nodes[0][5], GB + 1]
                nbt += 2
            else:                                                    # the game's random branch, as above
                new += [[2, 0, 0, 0, 0, 0xffff, 0x5d, count, len(bt_) + 2]]
                new += [[1, 0xff, 0, 0, 0, 0xffff, file_id, first + k, 0] for k in range(count)]
                bt_ += [nodes[0][5], GB + 1] + [GB + 2 + k for k in range(count)]
                nbt += 2 + count
            nodes[0][5] = GB
    shift = 16 * len(new) + 2 * nbt                                  # the string pool moves by this much
    allnodes = nodes + new
    for n_ in allnodes:
        if n_[0] == 3 and n_[1] == 5: n_[3] += shift
    flw = struct.pack("<HH", len(allnodes), len(bt_)) + bytes(12)
    flw += b"".join(struct.pack("<BBHHHHHHH", *n_) for n_ in allnodes)
    flw += b"".join(struct.pack("<H", x) for x in bt_) + pool
    return bt.pack_sections(d, [(t, flw if t == b"FLW3" else s) for t, s in secs])

# ---- the walk's talks while following (the game's NNPC_Q08_WalkingA / WalkingB, kept under their names) ----
# Text in <P>_Q08_Walking.umsbt (25 messages; the flows' own file 0x2cd): 25 question + choice, 26 keep going,
# 27 goodbye, 28 the cheerful line instead of the visit's "that's not the way to your place".
WALKFILE_FIRST = 25
WALK_HAPPY = {
    "AN": "[e:15]Ooh, where are we headed now?\nLead on, [c]!",
    "BO": "[e:15]Ooh, is this an adventure?\nI'm right behind you, [c]!",
    "FU": "[e:38]What a lovely route! I'm right\nbehind you, [c]!",
    "KO": "Hmph. The scenic route, huh?\nFine. Lead on, [c].",
    "HA": "[e:15]Taking the long way? Great cardio!\nLet's go, [c]!",
    "GE": "[e:15]Ooh, where are we going?! I'm\nright behind you, [c]!",
    "OT": "A detour, darling? How\nadventurous! Lead on, [c].",
    "ZK": "[e:15]Exploring, are we? I like your style.\nAfter you, [c]!",
}
# 29: heading for the beach (the follow can't take the ramp down): the villager would rather stay in town.
WALK_BEACH = {
    "AN": "[e:15]Whoa, the beach? Nah, I'm\nnot going down there.\nLet's stay up here, [c]!",
    "BO": "The beach? Sand gets in my fur...\nLet's stay up here, OK, [c]?",
    "FU": "Oh, the beach? I'd rather not\nget sand everywhere.\nLet's stay in town, [c]!",
    "KO": "The beach? Forget it. I'm\nnot hiking down there.\nStay up here, [c].",
    "HA": "[e:15]The beach? Not today!\nLet's keep our walk in town,\n[c]!",
    "GE": "[e:15]Eek, the beach? Sand in my\nshoes? No way!\nLet's stay up here, [c]!",
    "OT": "The beach, darling? I simply\ndon't do sand.\nLet's stay in town, [c].",
    "ZK": "The beach? I'd rather keep my\nlook sand-free.\nLet's stay up here, [c]!",
}
# 30: "Let's sit for a bit." (the blob then sits both down, blob/kiss.c sit_tick). The walk's choice has three
# options in this file (the copy in <P>_Q08_Req keeps two).
WALK_OPTIONS3 = ["Keep walking!", "Let's sit for a bit.", "Let's call it a day."]
WALK_SIT = {
    "AN": "[e:38]Good call! My legs could use\na breather, [c]!",
    "BO": "[e:38]Ooh, sitting... That's my\nfavorite part of a walk,\n[c].",
    "FU": "[e:38]Oh, that sounds lovely. Let's\nrest a little, [c]!",
    "KO": "Hmph. Fine by me. These legs\ncould use a rest, [c].",
    "HA": "[e:38]A rest between sets! Smart\ntraining, [c]!",
    "GE": "[e:38]Yay, a little break! Let's\nsit right here, [c]!",
    "OT": "[e:38]How civilized. Do pick us\na clean spot, [c].",
    "ZK": "[e:38]A quiet moment together?\nI'd like that, [c].",
}
WSIT = 0x6f        # asked after that line: the blob starts the sit once the talk is over
WTALK_A = 0x7a     # BRANCH 0x60 param answered by the blob: the player talks to the walker (WalkingA)
WSTOP = 0x7c       # asked on "Let's call it a day.": the blob ends the walk and starts WalkingB (the cancel)
WALK_ON = 0x79     # WalkingB: this villager is on our walk
WALK_STOPPING = 0x78   # WalkingB: ... and the player chose to stop

def flow_parts(name):
    d = open(f"{SRC}/Flow/{name}.msbf", "rb").read()
    secs = bt.sections(d); f = dict(secs)[b"FLW3"]
    nn, nb = struct.unpack_from("<HH", f, 0)
    nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i * 16)) for i in range(nn)]
    bt_ = [struct.unpack_from("<H", f, 0x10 + nn * 16 + i * 2)[0] for i in range(nb)]
    return d, secs, nodes, bt_, f[0x10 + nn * 16 + nb * 2:]

def flow_pack(d, secs, nodes, bt_, pool, added_nodes, added_bt):
    for n_ in nodes:
        if n_[0] == 3 and n_[1] == 5: n_[3] += 16 * added_nodes + 2 * added_bt
    flw = struct.pack("<HH", len(nodes), len(bt_)) + bytes(12)
    flw += b"".join(struct.pack("<BBHHHHHHH", *n_) for n_ in nodes)
    flw += b"".join(struct.pack("<H", x) for x in bt_) + pool
    return bt.pack_sections(d, [(t, flw if t == b"FLW3" else s_) for t, s_ in secs])

def build_walking_a():
    """The player talks to the follower: on our walk, "keep walking?" instead of the visit's chatter."""
    d, secs, nodes, bt_, pool = flow_parts("NNPC_Q08_WalkingA")
    nn, nb = len(nodes), len(bt_); F = 0x2cd
    B, Q, C, K, S, SB, SM, SI = range(nn, nn + 8)
    nodes += [[2, 0, 0, WTALK_A, 0, 0xffff, 0x60, 2, nb],                  # B: our walk, the player asked?
              [1, 0xff, 0, 0, 0, C, F, WALKFILE_FIRST, 0],                 # Q: question + choice
              [2, 6, 0, 0, 0, 0xffff, 0x0003, 3, nb + 2],                  # C: the choice (keep / sit / stop)
              [1, 0xff, 0, 0, 0, 0xffff, F, WALKFILE_FIRST + 1, 0],        # K: keep going (follow goes on)
              [1, 0xff, 0, 0, 0, SB, F, WALKFILE_FIRST + 2, 0],            # S: goodbye ...
              [2, 0, 0, WSTOP, 0, 0xffff, 0x60, 2, nb + 5],                # SB: ... blob ends the walk (and
              [1, 0xff, 0, 0, 0, SI, F, WALKFILE_FIRST + 5, 0],            #     replaces this flow with WalkingB)
              [2, 0, 0, WSIT, 0, 0xffff, 0x60, 2, nb + 7]]                 # SM, SI: the sit line, the blob sits them
    bt_ += [nodes[0][5], Q, K, SM, S, 0, 0, 0xffff, 0xffff]                # (the talk ends there, the follow goes on)
    nodes[0][5] = B
    return flow_pack(d, secs, nodes, bt_, pool, 8, 9)

def build_walking_b():
    """The follower's own talks: on our walk a cheerful line and keep following; when stopping, the stock
    "the visit is off" event (EVENT 7, parameter 1)."""
    d, secs, nodes, bt_, pool = flow_parts("NNPC_Q08_WalkingB")
    nn, nb = len(nodes), len(bt_); F = 0x2cd
    keep = [n for n in nodes if n[0] == 3 and n[1] == 1 and n[6] == 7 and n[3] == 0][0]
    cancel = [n for n in nodes if n[0] == 3 and n[1] == 1 and n[6] == 7 and n[3] == 1][0]
    reason = nodes[nodes[0][5]]                                    # the stock "why am I talking" branch (0x68)
    assert reason[0] == 2 and reason[6] == 0x68 and reason[7] == 10, reason
    B1, B2, RB, H, HB, EK, EC = range(nn, nn + 7)
    rb = list(reason); rb[8] = nb + 4                              # RB: the same reasons, our lines:
    nodes += [[2, 0, 0, WALK_ON, 0, 0xffff, 0x60, 2, nb],                  # B1: our walk?
              [2, 0, 0, WALK_STOPPING, 0, 0xffff, 0x60, 2, nb + 2],        # B2: stopping?
              rb,
              [1, 0xff, 0, 0, 0, EK, F, WALKFILE_FIRST + 3, 0],            # H: the cheerful line
              [1, 0xff, 0, 0, 0, EK, F, WALKFILE_FIRST + 4, 0],            # HB: heading for the beach
              list(keep), list(cancel)]                                    # EK: keep following / EC: visit off
    nodes[EK][5] = 0xffff; nodes[EC][5] = 0xffff
    # reason case 1 is the stock "that's the way to the beach / you don't live on the beach" (node 3, msg 0xc)
    bt_ += [nodes[0][5], B2, RB, EC] + [HB if k == 1 else H for k in range(10)]
    nodes[0][5] = B1
    return flow_pack(d, secs, nodes, bt_, pool, 7, 14)

if __name__ == "__main__":
    for p in PERS:
        for qi, q in enumerate(("Q08", "Q09")):
            d = open(f"{SRC}/Talk/{p}_{q}_Req.umsbt", "rb").read()
            o = f"{OUT}/Talk/{p}_{q}_Req.umsbt"; os.makedirs(os.path.dirname(o), exist_ok=True)
            raws = [T(LINES[p][qi])]
            if q == "Q08":                                   # walk: agree 7, question 8, keep going 9, stop 10
                ask, keep, stop = WALK_TALK[p]
                raws += [T(WALK[p]), T_choice(ask, WALK_OPTIONS), T(keep), T(stop)]
                raws += [T(x) for x in COMPLIMENT[p]]                 # compliment reactions 11-14
                raws += [T(GIVE_ASK[p])] + [T(x) for x in GIVE_THANKS[p]] + [T(GIVE_NONE[p])]   # give top 15-20
            open(o, "wb").write(build_umsbt(d, raws))
    # Q08_Req: 27 = accepted (EVENT 0x60), 13 = start of the visit (EVENT 7). Q09_Req: 28 and 14.
    for src, acc, nxt, walk in (("NNPC_Q08_Req", 27, 13, True), ("NNPC_Q09_Req", 28, 14, False)):
        o = f"{OUT}/Flow/{src}.msbf"; os.makedirs(os.path.dirname(o), exist_ok=True)
        open(o, "wb").write(build_flow(src, acc, nxt, walk))
    for p in PERS:
        d = open(f"{SRC}/Talk/{p}_Q08_Walking.umsbt", "rb").read()
        ask, keep, stop = WALK_TALK[p]
        raws = [T_choice(ask, WALK_OPTIONS3), T(keep), T(stop), T(WALK_HAPPY[p]), T(WALK_BEACH[p]), T(WALK_SIT[p])]
        o = f"{OUT}/Talk/{p}_Q08_Walking.umsbt"
        open(o, "wb").write(build_umsbt(d, raws, WALKFILE_FIRST))
    for name, data in (("NNPC_Q08_WalkingA", build_walking_a()), ("NNPC_Q08_WalkingB", build_walking_b())):
        open(f"{OUT}/Flow/{name}.msbf", "wb").write(data)
    if TOO_WIDE:                                          # the talk window would wrap them mid-word
        for w, l in sorted(set(TOO_WIDE), reverse=True): print(f"TOO WIDE {w} px: {l!r}")
        raise SystemExit(f"{len(set(TOO_WIDE))} lines wider than {LINE_MAX} px")
    print("wrote 24 text files and 4 flows under", OUT)
