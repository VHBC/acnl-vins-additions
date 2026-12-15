"""Build the romfs half of Leif's flower potting (blob/potting.c):

  Script/Talk/NPC_Gardening.umsbt         his text plus the option "Pot a flower." and the new messages (appended, stock indexes stay)
  Script/Flow/NPC_Gardening_Talk.msbf     his "Can I help you?" gains the option; the new branch below

The branch: pick a flower in the pockets (event 0x11, the item picker, with only flowers selectable), pick a planter on the preview
screen, pay. Event 7 with a parameter of 0x7000 and up goes to blob/potting.c: 0x7000 the picker's filter on, 0x7001 off and note the
flower, 0x7002 the preview, 0x7020 swap the flower for the potted item. Bells: the stock branch 0x22 and event 1.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
import build_hangout as bh
import build_potted as bp
SRC = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Script"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script"
FILE_ID = 0x0b58
PRICE = 350
ASK_MSG, ASK_BRANCH, DECLINE = 0x2b, 23, 55     # "Can I help you?", its branch, "come see me again"
EV_POT = 7
PICKER = 0                                      # event 0x11's table entry: menu 9, the villagers' "give" picker

import fontwidth
FONT = fontwidth.Font()
LINE_MAX = 310                                  # the talk window, about 320 px of Garden_msg_size16
def cap(s): return s[0].upper() + s[1:] + "."
NAMES = [cap(p[0]) for p in bp.PLANTERS]
NEW = {}
def fits(s):
    for line in s.split("\n"):
        assert FONT.width(line) <= LINE_MAX, (FONT.width(line), line)
    return s
NEW["intro"] = bt.plain_msg(fits(f"Oh, happy idea! For {PRICE} Bells,\nI'll pot them so they never wilt.\nWhich flowers should I pot?"))
NEW["sure"] = bt.choice_msg(f"That'll be {PRICE} Bells.\nShall I get to it?", ["Yes, please.", "Not today."])
NEW["poor"] = bt.plain_msg(fits(f"Oh no! You don't have enough\nBells. Come back with {PRICE}, OK?"))
NEW["done"] = bt.plain_msg("All done! They'll stay happy\nforever now. Yes indeed!")
OPTION = "Pot some flowers."

def rebuild_msbt(m, first_new):
    secs = dict(bt.sections(m)); order = [t for t, _ in bt.sections(m)]
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    offs = [struct.unpack_from("<I", t, 4 + i*4)[0] for i in range(n)] + [len(t)]
    msgs = [t[offs[i]:offs[i+1]] for i in range(n)]
    assert n == first_new, (n, first_new)
    msgs[ASK_MSG] = bt.add_option(msgs[ASK_MSG], OPTION)
    msgs += list(NEW.values())
    out = struct.pack("<I", len(msgs)); pos = 4 + 4 * len(msgs); blob = b""
    for r in msgs:
        out += struct.pack("<I", pos + len(blob)); blob += r
    secs[b"TXT2"] = out + blob
    a = secs[b"ATR1"]; cnt, esz = struct.unpack_from("<II", a, 0)
    assert cnt == n and len(a) == 8 + cnt * esz
    secs[b"ATR1"] = struct.pack("<II", len(msgs), esz) + a[8:] + bytes(esz) * len(NEW)
    l = secs[b"LBL1"]; nb = struct.unpack_from("<I", l, 0)[0]; labels = []
    for i in range(nb):
        c, o = struct.unpack_from("<II", l, 4 + i*8)
        for _ in range(c):
            ln = l[o]; labels.append((l[o+1:o+1+ln].decode(), struct.unpack_from("<I", l, o+1+ln)[0])); o += 5 + ln
    labels += [(f"{i+1:03d}", i) for i in range(n, len(msgs))]
    buckets = [[] for _ in range(nb)]
    for name, idx in labels: buckets[bt.label_hash(name, nb)].append((name, idx))
    head = struct.pack("<I", nb); pos = 4 + 8 * nb; blob = b""
    for b in buckets:
        head += struct.pack("<II", len(b), pos + len(blob))
        for name, idx in b: blob += bytes([len(name)]) + name.encode() + struct.pack("<I", idx)
    secs[b"LBL1"] = head + blob
    return bt.pack_sections(m, [(t_, secs[t_]) for t_ in order]), n

def build_text():
    d = open(f"{SRC}/Talk/NPC_Gardening.umsbt", "rb").read()
    hdr = struct.unpack_from("<I", d, 0)[0]
    parts = [struct.unpack_from("<II", d, i) for i in range(0, hdr, 8)]
    first = None; outs = []
    for o, s in parts:
        if not s: outs.append(b""); continue
        m, n = rebuild_msbt(d[o:o+s], first if first is not None else struct.unpack_from("<I", dict(bt.sections(d[o:o+s]))[b"TXT2"], 0)[0])
        first = n; outs.append(m)
    out = bytearray(hdr); pos = hdr; body = b""
    for i, m in enumerate(outs):
        if m:
            struct.pack_into("<II", out, i*8, pos + len(body), len(m)); body += m
            body += bytes(-len(body) % 16)
    return bytes(out) + body, first

def build_flow(first_msg):
    d = open(f"{SRC}/Flow/NPC_Gardening_Talk.msbf", "rb").read()
    secs = bt.sections(d)
    f = dict(secs)[b"FLW3"]
    nn, nb = struct.unpack_from("<HH", f, 0)
    nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i*16)) for i in range(nn)]
    bts = [struct.unpack_from("<H", f, 0x10 + nn*16 + i*2)[0] for i in range(nb)]
    pool = f[0x10 + nn*16 + nb*2:]
    idx = {name: first_msg + i for i, name in enumerate(NEW)}
    new = []; fix = []; lab = {}
    MSG, BRANCH, EVENT = 1, 2, 3
    def node(*v): new.append(list(v)); return nn + len(new) - 1
    def msg(name, nxt):
        i = node(MSG, 0xff, 0, 0, 0, 0xffff, FILE_ID, idx[name], 0); fix.append((i, 5, nxt)); return i
    def cases(*c):
        at = len(bts)
        for x in c: fix.append((None, len(bts), x)); bts.append(0)
        return at
    def choice(c):
        return node(BRANCH, 6, 0, 0, 0, 0xffff, 2 * (len(c) - 1) + 1, len(c), cases(*c))
    def blob(param, nxt):
        i = node(EVENT, 1, 0, param, 0, 0xffff, EV_POT, 0, 0); fix.append((i, 5, nxt)); return i
    def menu(name, c):
        lab[name] = msg(name, None); new[lab[name] - nn][5] = choice(c)
    lab["bye"] = DECLINE
    lab["done"] = msg("done", 0xffff)
    swap = blob(0x7020, "done")
    pay = node(EVENT, 0, 0, PRICE, 0, 0xffff, 1, 0, 0); fix.append((pay, 5, swap))
    lab["poor"] = msg("poor", 0xffff)
    enough = node(BRANCH, 0, 0, PRICE, 0, 0xffff, 0x22, 2, cases(pay, "poor"))
    menu("sure", [enough, "bye"])
    planted = node(BRANCH, 6, 0, 0, 0, 0xffff, 0xd, 2, cases("sure", "bye"))
    preview = blob(0x7002, planted)
    picked = node(BRANCH, 6, 0, 0, 0, 0xffff, 0xd, 2, cases(preview, "bye"))
    after = blob(0x7001, picked)
    picker = node(EVENT, 6, 0, PICKER, 0, 0xffff, 0x11, 0, 0); fix.append((picker, 5, after))
    filt = blob(0x7000, picker)
    lab["enter"] = msg("intro", filt)
    res = lambda t: t if isinstance(t, int) else lab[t]
    for i, fld, t in fix:
        if t is None: continue
        if i is None: bts[fld] = res(t)
        else: new[i - nn][fld] = res(t)
    t, sub, a, b, c, nxt, e, g, h = nodes[ASK_BRANCH]
    assert t == BRANCH and e == 3 and g == 2, nodes[ASK_BRANCH]
    grown = bts[h:h+g]; grown.insert(len(grown) - 1, lab["enter"])
    nodes[ASK_BRANCH][6] = 5; nodes[ASK_BRANCH][7] = 3; nodes[ASK_BRANCH][8] = len(bts); bts.extend(grown)
    shift = 16 * len(new) + 2 * (len(bts) - nb)                # the label-string pool moves by this much
    allnodes = nodes + new
    for n_ in allnodes:
        if n_[0] == EVENT and n_[1] == 5: n_[3] += shift
    out = struct.pack("<HH", len(allnodes), len(bts)) + bytes(12)
    out += b"".join(struct.pack("<BBHHHHHHH", *n_) for n_ in allnodes)
    out += b"".join(struct.pack("<H", x) for x in bts) + pool
    return bt.pack_sections(d, [(t_, out if t_ == b"FLW3" else s) for t_, s in secs])

if __name__ == "__main__":
    text, first = build_text()
    flow = build_flow(first)
    for rel, data in (("Talk/NPC_Gardening.umsbt", text), ("Flow/NPC_Gardening_Talk.msbf", flow)):
        p = f"{OUT}/{rel}"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data)
    print("wrote", first, "+", len(NEW), "messages,", len(flow), "byte flow")
