"""Build the romfs half of "I want to buy that" (blob/buy.c): Hold R + A at a villager's furniture, in its home.

  Script/Flow/NNPC_Q09_Trading.msbf    the game's own furniture sale with four BRANCH 0x60 nodes added, answered by
                                        the blob (buy_branch). In the game's own sale (a visit) they all answer 0 and
                                        the flow runs as before.
  Script/Talk/<P>_Q09_Trade2.umsbt     each personality's sale text plus four lines (indexes 12-15): two ways of
                                        saying "I already sold you one today", two of "you've bought enough today"

The stock flow: 0 entry -> 1 BRANCH 0x60/0 (0 = it sells -> 3, 1 = it refuses -> 11: one of six refusal lines by
handler +0x27c) ... 23 EVENT 0x19 (the hand-over, paid) -> 10 (a random thank-you line).
Added:  entry -> LIMIT (0x73: 0 -> 1, 1 -> "one a day" line, 2 -> "enough for today" line)
        1: sells -> SELLING (0x72: 0 -> 3, 1 -> 11)        the blob sets the price, or says no after all
           refuses -> REFUSED (0x71: 0 -> 11, 1 -> 3)      a close friend sells anyway
        23 -> DONE (0x70) -> 10                             the blob counts the purchase
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_hangout as bh

OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script"
FILE = 0x2d9                            # <P>_Q09_Trade2 (12 messages)
FIRST = 12
P_DONE, P_REFUSED, P_SELLING, P_LIMIT = 0x70, 0x71, 0x72, 0x73

# Expression 9: the game's own for its "sorry" lines in this file.
ONE_A_DAY = {       # this villager sold the player a piece today
    "AN": ["[e:9]Whoa there! I already sold you\nsomething today, [c]![p]Lemme hang on to the rest of my\nstuff. Try me tomorrow, OK?",
           "[e:9]Easy, kiddo! One piece a day is\nall you're gettin' outta me.[p]Come back tomorrow, [c]."],
    "BO": ["[e:9]Huh? But I already sold you\nsomething today...[p]If I sell any more, I won't have\nanywhere to nap, [c].",
           "[e:9]One thing a day, OK? My room\nneeds time to get used to it.[p]Ask me again tomorrow,\n[c]."],
    "FU": ["[e:9]Oh! But I already sold you\nsomething today.[p]Let's leave the rest for another\nday, OK, [c]?",
           "[e:9]Hmm, one piece a day feels like\nplenty to me.[p]Please ask me again tomorrow,\n[c]!"],
    "KO": ["[e:9]Hmph. I already sold you one\nthing today. Don't get greedy.[p]Come back tomorrow, [c].",
           "[e:9]What do I look like, a shop?\nOne piece a day. That's it.[p]Try again tomorrow, [c]."],
    "HA": ["[e:9]Whoa, slow down! I already sold\nyou something today![p]Rest day for my room. Hit me up\ntomorrow, [c]!",
           "[e:9]One sale a day, champ! Gotta\npace yourself.[p]Come back tomorrow and we'll\ntalk, [c]!"],
    "GE": ["[e:9]Whaaat? But I already sold you\nsomething today![p]My room's gonna look totally\nempty! Tomorrow, OK, [c]?",
           "[e:9]Nope, nope! One thing a day is\nmy limit![p]Ask me again tomorrow, 'kay,\n[c]?"],
    "OT": ["[e:9]Darling, I already parted with\none piece today.[p]One must have limits. Do ask\nagain tomorrow, [c].",
           "[e:9]Again? I'm not running a rummage\nsale, you know.[p]One piece a day. Tomorrow,\nperhaps, [c]."],
    "ZK": ["[e:9]Ah, but I already sold you\nsomething today.[p]Leave them wanting more, I always\nsay. Tomorrow, [c].",
           "[e:9]One piece a day keeps my place\nlooking sharp.[p]Ask me again tomorrow,\n[c]."],
}
ENOUGH_TODAY = {    # the player bought six pieces today
    "AN": ["[e:9]Hold up! How much stuff have you\nbought today, [c]?[p]Your place has gotta be packed.\nGive it a rest till tomorrow!",
           "[e:9]Whoa, kiddo, you've been on a\nshopping spree all day![p]No more till tomorrow. I mean it,\n[c]."],
    "BO": ["[e:9]Whoa... You've bought so much\nstuff today, [c].[p]Where do you even put it all?\nLet's wait till tomorrow.",
           "[e:9]I heard you've been buying\neverybody's stuff today...[p]Save some Bells for snacks. Try\ntomorrow, [c]."],
    "FU": ["[e:9]Oh my! You've done so much\nshopping today already.[p]Why don't we wait until\ntomorrow, [c]?",
           "[e:9]Goodness, haven't you bought\nenough for one day?[p]Let's talk about it tomorrow,\n[c]."],
    "KO": ["[e:9]Bah. You've been buying up the\nwhole town today.[p]Enough's enough. Come back\ntomorrow, [c].",
           "[e:9]You've got shopping fever, kid.\nGo home and cool off.[p]No more sales today, [c]."],
    "HA": ["[e:9]Whoa! You've been power\nshopping all day, [c]![p]Even champs need a rest day.\nCome back tomorrow!",
           "[e:9]That's a lot of heavy lifting\nfor one day![p]Save your strength. Try me\ntomorrow, [c]!"],
    "GE": ["[e:9]Omigosh, you've bought, like,\nSO much stuff today![p]Save some for tomorrow, OK,\n[c]?",
           "[e:9]Whoa, total shopping spree!\nI'm so jealous![p]But that's enough for today,\n[c]!"],
    "OT": ["[e:9]My, my. You've been shopping\nall over town today.[p]Even I know when to stop. Come\nback tomorrow, [c].",
           "[e:9]Darling, there is such a thing\nas too much shopping.[p]That's enough for one day,\n[c]."],
    "ZK": ["[e:9]You've had quite the shopping\nspree today, haven't you?[p]Pace yourself. Ask me again\ntomorrow, [c].",
           "[e:9]A true collector knows when to\ncall it a day.[p]Come back tomorrow, [c]."],
}

def build_flow():
    d, secs, nodes, bt_, pool = bh.flow_parts("NNPC_Q09_Trading")
    nn, nb = len(nodes), len(bt_)
    assert nn == 27 and nodes[0][5] == 1, (nn, nodes[0])
    assert nodes[1][0] == 2 and nodes[1][6] == 0x60 and nodes[1][3] == 0 and bt_[nodes[1][8]:nodes[1][8] + 2] == [3, 11]
    assert nodes[23][0] == 3 and nodes[23][6] == 0x19 and nodes[23][5] == 10, nodes[23]
    LIMIT, SELLING, REFUSED, DONE, RV, RD, MV, MD = nn, nn + 1, nn + 2, nn + 3, nn + 4, nn + 5, nn + 6, nn + 8
    nodes += [[2, 0, 0, P_LIMIT, 0, 0xffff, 0x60, 3, nb],            # LIMIT: 0 go on, 1 one a day, 2 enough today
              [2, 0, 0, P_SELLING, 0, 0xffff, 0x60, 2, nb + 3],      # SELLING: 0 sell, 1 a refusal line
              [2, 0, 0, P_REFUSED, 0, 0xffff, 0x60, 2, nb + 5],      # REFUSED: 0 the refusal line, 1 sell anyway
              [2, 0, 0, P_DONE, 0, 0xffff, 0x60, 2, nb + 7],         # DONE: counted, on to the thank-you line
              [2, 0, 0, 0, 0, 0xffff, 0x5d, 2, nb + 9],              # RV: the game's random branch, two lines
              [2, 0, 0, 0, 0, 0xffff, 0x5d, 2, nb + 11]]             # RD
    nodes += [[1, 0xff, 0, 0, 0, 0xffff, FILE, FIRST + k, 0] for k in range(4)]   # MV, MV + 1, MD, MD + 1
    bt_ += [1, RV, RD,  3, 11,  11, 3,  10, 10,  MV, MV + 1,  MD, MD + 1]
    nodes[0][5] = LIMIT
    bt_[nodes[1][8]] = SELLING; bt_[nodes[1][8] + 1] = REFUSED
    nodes[23][5] = DONE
    return bh.flow_pack(d, secs, nodes, bt_, pool, 10, 13)

if __name__ == "__main__":
    for p in bh.PERS:
        d = open(f"{bh.SRC}/Talk/{p}_Q09_Trade2.umsbt", "rb").read()
        raws = [bh.T(x) for x in ONE_A_DAY[p] + ENOUGH_TODAY[p]]
        o = f"{OUT}/Talk/{p}_Q09_Trade2.umsbt"; os.makedirs(os.path.dirname(o), exist_ok=True)
        open(o, "wb").write(bh.build_umsbt(d, raws, FIRST))
    o = f"{OUT}/Flow/NNPC_Q09_Trading.msbf"; os.makedirs(os.path.dirname(o), exist_ok=True)
    open(o, "wb").write(build_flow())
    if bh.TOO_WIDE:
        for w, l in sorted(set(bh.TOO_WIDE), reverse=True): print(f"TOO WIDE {w} px: {l!r}")
        raise SystemExit(f"{len(set(bh.TOO_WIDE))} lines wider than {bh.LINE_MAX} px")
    print("wrote 8 text files and 1 flow under", OUT)
