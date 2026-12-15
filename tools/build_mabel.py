"""Buying a pattern roller from Mabel (the user, 2026-11-16).

Mabel is NPC_Kinuyo (Sable is NPC_Asami). Her talk at the counter (Script/Flow/NPC_Kinuyo_Talk.msbf) asks
"Yes, what would you like to do?" (message 0x29: Make a pro design! / Save a design! / Nothing.). Once Sable's letter
has come (BRANCH 0xF9, native: 1 = this player has had the letter), that question is asked with a fourth choice,
"A pattern roller?", in front of "Nothing.":

  offer "... 620 Bells. Would you like one?" [Yes, please! / No, thanks. -> stock 0x2d "just let me know"]
  -> BRANCH 0x22 (stock: enough Bells, param 620) else stock 0x0e "you don't quite have enough money"
  -> BRANCH 0xF8 (native: a free pocket) else stock 0x10 "your pockets are completely full"
  -> EVENT 1 (stock: pay, param 620) -> EVENT 0xF4 (native: the roller into the pockets) -> thanks

Branch ids 0xF8.. reach native c_flow_branch through the hook on the shared branch handler FUN_005d97a8 (every
character's flow asks it first); event ids 0xF0..0xF7 reach c_flow_event through the hook on FUN_005d908c.
Writes romfs Script/Flow/NPC_Kinuyo_Talk.msbf and Script/Talk/NPC_Kinuyo.umsbt (new messages appended, the same text
in each language of the file).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
import msbt_edit as me
import fontwidth

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f"{ROOT}/work/rx/romfs/Script"
OUT = f"{ROOT}/mod/romfs/Script"
FILE_ID = 0x0b93
MSG, BRANCH, EVENT = bt.MSG, bt.BRANCH, bt.EVENT
PRICE = 620
BR_POCKET, BR_LETTER, EV_GIVE = 0xF8, 0xF9, 0xF4     # native port_dpages.cpp
STOCK_MENU_MSG = 0x29
SMILE = bt.tag(3, 1)

NEW = {   # name -> raw message
    # three lines: a page of the talk window shows no more (it was four; the last one fell out of the window)
    "offer": SMILE + bt.choice_msg("Oh, a pattern roller? Sable" + chr(10) + "makes those by hand! They're" + chr(10) +
                                   f"{PRICE} Bells. Would you like one?", ["Yes, please!", "No, thanks."]),
    "thanks": SMILE + me.text("Here you go!\nPlease take good care of it."),
}
OPTION = "A pattern roller?"


def check_widths(raw):
    f = fontwidth.Font()
    s = raw.decode("utf-16-le", "ignore")
    for line in s.split("\n"):
        clean = "".join(ch for ch in line if " " <= ch < "")
        w = f.width(clean) if hasattr(f, "width") else sum(f.widths.get(ord(c), f.default) for c in clean)
        assert w <= 300, (clean, w)


def build_text():
    d = open(f"{SRC}/Talk/NPC_Kinuyo.umsbt", "rb").read()
    ps = []
    first = None
    for m in me.parts(d):
        if not m:
            ps.append(m)
            continue
        labels, raws = me.messages(m)
        n = len(raws)
        first = n if first is None else first
        assert n == first
        names = [labels.get(i, f"{900 + i}") for i in range(n)]
        menu = bt.add_option(raws[STOCK_MENU_MSG], OPTION)
        new = [menu] + list(NEW.values())
        used = set(names)
        k = 200
        for _ in new:
            while f"{k:03d}" in used:
                k += 1
            names.append(f"{k:03d}")
            used.add(names[-1])
        ps.append(me.rebuild(m, raws + new, names))
    for raw in NEW.values():
        check_widths(raw)
    idx = {"menu": first}
    for i, name in enumerate(NEW):
        idx[name] = first + 1 + i
    return me.join(ps), idx


def build_flow(idx):
    d = open(f"{SRC}/Flow/NPC_Kinuyo_Talk.msbf", "rb").read()
    secs = bt.sections(d)
    f = dict(secs)[b"FLW3"]
    nn, nb = struct.unpack_from("<HH", f, 0)
    nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i * 16)) for i in range(nn)]
    btab = [struct.unpack_from("<H", f, 0x10 + nn * 16 + i * 2)[0] for i in range(nb)]
    pool = f[0x10 + nn * 16 + nb * 2:]
    # the stock nodes this leans on (checked)
    assert nodes[3][:1] == [MSG] and nodes[3][7] == STOCK_MENU_MSG and nodes[3][5] == 4
    assert nodes[4][0] == BRANCH and nodes[4][6] == 5 and btab[nodes[4][8]:nodes[4][8] + 3] == [6, 58, 5]
    assert nodes[12][0] == MSG and nodes[12][7] == 0x2d and nodes[12][5] == 0xffff      # "just let me know"
    assert nodes[17][0] == MSG and nodes[17][7] == 0x0e and nodes[17][5] == 0xffff      # not enough money
    assert nodes[28][0] == BRANCH and btab[nodes[28][8]:nodes[28][8] + 2] == [3, 29]
    new = []

    def node(*v):
        new.append(list(v))
        return nn + len(new) - 1

    def msg(i, nxt=0xffff):
        return node(MSG, 0xff, 0, 0, 0, nxt, FILE_ID, i, 0)

    def branch(sub, cond, cases, param=0):
        at = len(btab)
        btab.extend(cases)
        return node(BRANCH, sub, 0, param, 0, 0xffff, cond, len(cases), at)

    thanks = msg(idx["thanks"])
    give = node(EVENT, 6, 0, 0, 0, thanks, EV_GIVE, 0, 0)
    pay = node(EVENT, 0, 0, PRICE, 0, give, 1, 0, 0)                     # as node 22 pays 500 for a pro design
    full = msg(0x10)
    pocket = branch(0, BR_POCKET, [pay, full])
    money = branch(0, 0x22, [pocket, 17], PRICE)                       # as node 16 checks 500
    yes_no = branch(6, 3, [money, 12])
    offer = msg(idx["offer"], yes_no)
    menu_b = branch(6, 7, [6, 58, offer, 5])
    menu = msg(idx["menu"], menu_b)
    has = branch(0, BR_LETTER, [3, menu])
    btab[nodes[28][8]] = has                                           # the way into the menu asks first
    shift = 16 * len(new) + 2 * (len(btab) - nb)
    allnodes = nodes + new
    for n_ in allnodes:
        if n_[0] == EVENT and n_[1] == 5:
            n_[3] += shift                                             # (label-string pool offsets)
    out = struct.pack("<HH", len(allnodes), len(btab)) + bytes(12)
    out += b"".join(struct.pack("<BBHHHHHHH", *n_) for n_ in allnodes)
    out += b"".join(struct.pack("<H", x) for x in btab) + pool
    return bt.pack_sections(d, [(t, out if t == b"FLW3" else s) for t, s in secs])


def main():
    text, idx = build_text()
    flow = build_flow(idx)
    for rel, data in (("Talk/NPC_Kinuyo.umsbt", text), ("Flow/NPC_Kinuyo_Talk.msbf", flow)):
        p = os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data)
        print("wrote", p, len(data))
    print("messages:", idx)


if __name__ == "__main__":
    main()
