"""Rover asks how big the town is (2026-12-18; four sizes since 2026-12-19).

On the train (Script/Flow/NPC_Rover_Train.msbf), after "The town of X?" / "Uh-huh!" (node 33, case 0) and before the
seeds are rolled and the map is looked up (node 122), Rover asks the town's size:

  "... how big a town is it?" [Small (4x4) / Normal (5x4) / Large (7x6) / Extra large (9x8)]
  -> EVENT 0xF5 (native BigTownNext: the next new town's size; parameter 0 normal, 1 extra large, 2 large, 3 small)
  -> node 122 as before

Event ids 0xF0..0xF7 reach native c_flow_event through the hook on the shared event dispatcher FUN_005d908c.
The question is message 0x3d of Script/Talk/NPC_Rover_Train.umsbt: empty and unused in the game's file, so the
message count stays as it is (the same text in each language of the file).
Writes romfs Script/Flow/NPC_Rover_Train.msbf and Script/Talk/NPC_Rover_Train.umsbt.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
import msbt_edit as me
import fontwidth

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f"{ROOT}/work/rx/romfs/Script"
OUT = f"{ROOT}/mod/romfs/Script"
FILE_ID = 0x0bb3
MSG, BRANCH, EVENT = bt.MSG, bt.BRANCH, bt.EVENT
EV_SIZE = 0xF5              # native port_bigtown.cpp (through c_flow_event)
SLOT = 0x3d                 # the empty message the question goes into
LINES = ["Oh, and how big a town is it?"]
OPTIONS = ["Small (4x4)", "Normal (5x4)", "Large (7x6)", "Extra large (9x8)"]
ANSWERS = [3, 0, 2, 1]      # the event's parameter for each (0 and 1 as in the first, two-way question)
# B picks nothing (choice type 2: the flow branches on condition 6), so the size is never chosen by accident
QUESTION = bt.choice_msg("\n".join(LINES), OPTIONS, cancel_last=False)


def check_widths():
    f = fontwidth.Font()
    for line in LINES + OPTIONS:
        w = f.width(line) if hasattr(f, "width") else sum(f.widths.get(ord(c), f.default) for c in line)
        assert w <= 300, (line, w)
        print(f"  {w:4.0f} px  {line}")
    assert len(LINES) <= 3


def build_text():
    d = open(f"{SRC}/Talk/NPC_Rover_Train.umsbt", "rb").read()
    ps = []
    for m in me.parts(d):
        if not m:
            ps.append(m)
            continue
        labels, raws = me.messages(m)
        assert len(raws) == 63 and raws[SLOT] == b"\0\0"                 # the slot is empty in every language
        names = [labels.get(i, f"{900 + i}") for i in range(len(raws))]
        raws = list(raws)
        raws[SLOT] = QUESTION
        ps.append(me.rebuild(m, raws, names))
    return me.join(ps)


def build_flow():
    d = open(f"{SRC}/Flow/NPC_Rover_Train.msbf", "rb").read()
    secs = bt.sections(d)
    f = dict(secs)[b"FLW3"]
    nn, nb = struct.unpack_from("<HH", f, 0)
    nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i * 16)) for i in range(nn)]
    btab = [struct.unpack_from("<H", f, 0x10 + nn * 16 + i * 2)[0] for i in range(nb)]
    pool = f[0x10 + nn * 16 + nb * 2:]
    # the stock nodes this leans on (checked)
    assert nn == 126 and nb == 60
    assert nodes[32][0] == MSG and nodes[32][7] == 0x0f and nodes[32][5] == 33                 # "The town of X?"
    assert nodes[33][0] == BRANCH and nodes[33][6] == 3 and nodes[33][8] == 15 and btab[15:17] == [122, 34]
    assert nodes[122][0] == EVENT and nodes[122][6] == 7 and nodes[122][3:5] == [5, 0] and nodes[122][5] == 35
    assert not any(n_[0] == MSG and n_[7] == SLOT for n_ in nodes)                           # nobody shows 0x3d
    new = []

    def node(*v):
        new.append(list(v))
        return nn + len(new) - 1

    def branch(sub, cond, cases, param=0):
        at = len(btab)
        btab.extend(cases)
        return node(BRANCH, sub, 0, param, 0, 0xffff, cond, len(cases), at)

    pick = branch(6, 6, [node(EVENT, 6, 0, a, 0, 122, EV_SIZE, 0, 0) for a in ANSWERS])
    ask = node(MSG, 0xff, 0, 0, 0, pick, FILE_ID, SLOT, 0)
    btab[15] = ask                                                    # "Uh-huh!" leads to the question first
    shift = 16 * len(new) + 2 * (len(btab) - nb)
    allnodes = nodes + new
    for n_ in allnodes:
        if n_[0] == EVENT and n_[1] == 5:
            n_[3] += shift                                            # (label-string pool offsets)
    out = struct.pack("<HH", len(allnodes), len(btab)) + bytes(12)
    out += b"".join(struct.pack("<BBHHHHHHH", *n_) for n_ in allnodes)
    out += b"".join(struct.pack("<H", x) for x in btab) + pool
    return bt.pack_sections(d, [(t, out if t == b"FLW3" else s) for t, s in secs])


def main():
    check_widths()
    for rel, data in (("Talk/NPC_Rover_Train.umsbt", build_text()), ("Flow/NPC_Rover_Train.msbf", build_flow())):
        p = os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data)
        print("wrote", p, len(data))


if __name__ == "__main__":
    main()
