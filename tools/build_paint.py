"""Build the romfs half of Harriet's body paint (blob/looks.c paint_event; the user's request 2026-11-12):

  Script/Talk/NPC_Catherine.umsbt        her text plus the option "Body paint." and the new messages (appended, stock indexes stay)
  Script/Flow/NPC_Catherine_Seat.msbf    her "What can I do for you today?" gains the option; the choice of a paint
  Script/Flow/NPC_Catherine_Eye.msbf     her colour-contacts job, with a way round its questions for a paint

In the chair her menu (messages 0x9 / 0xa: Hairstyle, Makeup; 0xb: with Color contacts) gets "Body paint." before "I changed
my mind.". There: which colour (White, Green, Blue, Violet, Wash it off), the price and the Bells check (stock branch 0x22),
then event 7 with parameter 0x7040 + n, which goes to the mod (blob/potting.c c_pot_event -> looks.c paint_event: 0-3 a
paint, 5 the wash) and only notes the choice. Then on as her contacts job goes (node 61: event 0x13, the Eye flow), because
her machine belongs to that flow: her handlers go by the flow's name.

In the Eye flow, where her questions would start, a branch (0x60 with parameter 0x7001, answered by the recomp:
native/title.cpp, from the mod's paint_pending) turns off to: a line, the mod's 0x7046 (same eye colour, the skin written),
her machine (event 7, 1), the mod's 0x7047, her "Ta-daaaaa!", then (branch 0x7002: not the wash) her price line and the
Bells, the mod's 0x7048, and her own ending (node 32: belongings back, "All done!"). The wash is free.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
import fontwidth
SRC = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Script"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script"
FILE_ID = 0x0b32
PRICE = 3000
MENUS = ((5, (0x9, 0xa), 3), (20, (0xb,), 4))   # Seat: the menu's branch node, its messages, its options now
CANCEL, POOR, TO_EYE = 9, 50, 61                # Seat: "changed my mind", "not enough Bells", on to the contacts flow
EYE_ASK, EYE_HAT, EYE_READY, EYE_END = 3, 27, 30, 32   # Eye: her questions, the hat branch and the line that lead there, her ending
MSG_TADA, MSG_PRICE = 0x48, 0x3e                # her own "Ta-daaaaa! It looks fabulous!" and "That'll be 3,000 Bells, please!"
EV_MOD = 7
OPTION = "Body paint."
FONT = fontwidth.Font()
LINE_MAX = 310
def fits(s):
    for line in s.split("\n"):
        assert FONT.width(line) <= LINE_MAX, (FONT.width(line), line)
    return s
NEW = {}
NEW["which"] = bt.choice_msg(fits("Ooh, body paint! My machine can\ncolor you from head to toe, sugar.\nWhich shade would you like?"),
                             ["White.", "Green.", "Blue.", "Violet.", "Wash it off.", "I changed my mind."])
NEW["price"] = bt.choice_msg(fits("A full coat of paint comes to\n3,000 Bells. That fine with you,\nsugar?"), ["Great!", "Actually, no, thanks."])
NEW["go"] = bt.plain_msg(fits("Then sit back and relax, sugar.\nMy machine will take it from here!"))

def add_option(raw, text):
    """A choice message with one more option before its last one (the option data words are kept; the new one is 0)."""
    i = raw.find(struct.pack("<HH", 0x0e, 15)); assert i >= 0
    typ, ln = struct.unpack_from("<HH", raw, i + 4)
    assert typ in (5, 6, 7, 8) and ln == 2 * (typ - 3), (typ, ln)
    data = raw[i + 8:i + 8 + ln]
    rest = raw[i + 8 + ln:]
    assert rest[-2:] == b"\0\0"
    lines = rest[:-2].decode("utf-16-le").split("\n")
    lines.insert(len(lines) - 1, text)
    return raw[:i] + bt.tag(15, typ + 1, data[:-2] + bytes(2) + data[-2:]) + bt.u16("\n".join(lines)) + b"\0\0"

def rebuild_msbt(m):
    secs = dict(bt.sections(m)); order = [t for t, _ in bt.sections(m)]
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    offs = [struct.unpack_from("<I", t, 4 + i*4)[0] for i in range(n)] + [len(t)]
    msgs = [t[offs[i]:offs[i+1]] for i in range(n)]
    for _, ids, _ in MENUS:
        for k in ids: msgs[k] = add_option(msgs[k], OPTION)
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
    labels += [(f"vp{i:03d}", i) for i in range(n, len(msgs))]
    buckets = [[] for _ in range(nb)]
    for name, idx in labels: buckets[bt.label_hash(name, nb)].append((name, idx))
    head = struct.pack("<I", nb); pos = 4 + 8 * nb; blob = b""
    for b in buckets:
        head += struct.pack("<II", len(b), pos + len(blob))
        for name, idx in b: blob += bytes([len(name)]) + name.encode() + struct.pack("<I", idx)
    secs[b"LBL1"] = head + blob
    return bt.pack_sections(m, [(t_, secs[t_]) for t_ in order]), n

def build_text():
    d = open(f"{SRC}/Talk/NPC_Catherine.umsbt", "rb").read()
    hdr = struct.unpack_from("<I", d, 0)[0]
    parts = [struct.unpack_from("<II", d, i) for i in range(0, hdr, 8)]
    first = None; outs = []
    for o, s in parts:
        if not s: outs.append(b""); continue
        m, n = rebuild_msbt(d[o:o+s])
        assert first is None or first == n, (first, n)
        first = n; outs.append(m)
    out = bytearray(hdr); pos = hdr; body = b""
    for i, m in enumerate(outs):
        if m:
            struct.pack_into("<II", out, i*8, pos + len(body), len(m)); body += m
            body += bytes(-len(body) % 16)
    return bytes(out) + body, first

MSG, BRANCH, EVENT = 1, 2, 3
class Flow:
    """A flow file's nodes and case table, with new nodes added at the end."""
    def __init__(self, name, first_msg):
        self.d = open(f"{SRC}/Flow/{name}.msbf", "rb").read()
        self.secs = bt.sections(self.d)
        f = dict(self.secs)[b"FLW3"]
        self.nn, self.nb = struct.unpack_from("<HH", f, 0)
        self.nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i*16)) for i in range(self.nn)]
        self.bts = [struct.unpack_from("<H", f, 0x10 + self.nn*16 + i*2)[0] for i in range(self.nb)]
        self.pool = f[0x10 + self.nn*16 + self.nb*2:]
        self.idx = {name_: first_msg + i for i, name_ in enumerate(NEW)}
    def node(self, *v): self.nodes.append(list(v)); return len(self.nodes) - 1
    def msg(self, m, nxt): return self.node(MSG, 0xff, 0, 0, 0, nxt, FILE_ID, self.idx[m] if isinstance(m, str) else m, 0)
    def cases(self, *c):
        at = len(self.bts); self.bts.extend(c); return at
    def choice(self, c): return self.node(BRANCH, 6, 0, 0, 0, 0xffff, 2 * (len(c) - 1) + 1, len(c), self.cases(*c))
    def ask(self, cond, param, c): return self.node(BRANCH, 0, 0, param, 0, 0xffff, cond, len(c), self.cases(*c))
    def mod(self, param, nxt): return self.node(EVENT, 1, 0, param, 0, nxt, EV_MOD, 0, 0)
    def pack(self):
        shift = 16 * (len(self.nodes) - self.nn) + 2 * (len(self.bts) - self.nb)   # the label-string pool moves by this much
        for n_ in self.nodes:
            if n_[0] == EVENT and n_[1] == 5: n_[3] += shift
        out = struct.pack("<HH", len(self.nodes), len(self.bts)) + bytes(12)
        out += b"".join(struct.pack("<BBHHHHHHH", *n_) for n_ in self.nodes)
        out += b"".join(struct.pack("<H", x) for x in self.bts) + self.pool
        return bt.pack_sections(self.d, [(t_, out if t_ == b"FLW3" else s_) for t_, s_ in self.secs])

def build_seat(first_msg):
    f = Flow("NPC_Catherine_Seat", first_msg)
    assert f.nodes[CANCEL][0] == MSG and f.nodes[POOR][0] == MSG
    assert f.nodes[TO_EYE][:2] == [EVENT, 6] and f.nodes[TO_EYE][6] == 0x13, f.nodes[TO_EYE]
    picks = []
    for k in range(4):                                       # a colour: the price, the Bells check, the choice noted
        enough = f.ask(0x22, PRICE, [f.mod(0x7040 + k, TO_EYE), POOR])
        picks.append(f.msg("price", f.choice([enough, CANCEL])))
    enter = f.msg("which", f.choice(picks + [f.mod(0x7045, TO_EYE), CANCEL]))
    for at, _, count in MENUS:                               # the menus: one more case before the last
        t, sub, a, b, c, nxt, e, g, h = f.nodes[at]
        assert t == BRANCH and sub == 6 and g == count and e == 2 * (count - 1) + 1, f.nodes[at]
        grown = f.bts[h:h+g]; grown.insert(len(grown) - 1, enter)
        f.nodes[at][6] = e + 2; f.nodes[at][7] = g + 1; f.nodes[at][8] = f.cases(*grown)
    return f.pack()

def build_eye(first_msg):
    f = Flow("NPC_Catherine_Eye", first_msg)
    n = f.nodes
    assert n[EYE_ASK][0] == MSG and n[EYE_READY][0] == MSG and n[EYE_READY][5] == EYE_ASK, (n[EYE_ASK], n[EYE_READY])
    assert n[EYE_HAT][0] == BRANCH and n[EYE_HAT][6] == 0x60 and f.bts[n[EYE_HAT][8] + 1] == EYE_ASK, n[EYE_HAT]
    assert n[EYE_END][0] == BRANCH and n[EYE_END][6] == 0x60 and n[EYE_END][3] == 3, n[EYE_END]
    assert n[1][:2] == [EVENT, 1] and n[1][3] == 1 and n[1][6] == 7, n[1]          # her machine
    over = f.mod(0x7048, EYE_END)
    pay = f.node(EVENT, 0, 0, PRICE, 0, over, 1, 0, 0)
    wash = f.ask(0x60, 0x7002, [f.msg(MSG_PRICE, pay), over])
    tada = f.msg(MSG_TADA, f.node(EVENT, 6, 0, 0, 0, wash, 0x13, 0, 0))
    machine = f.node(EVENT, 1, 0, 1, 0, f.mod(0x7047, tada), 7, 0, 0)
    paint = f.msg("go", f.mod(0x7046, machine))
    turn = f.ask(0x60, 0x7001, [EYE_ASK, paint])             # case 0: her questions, as ever
    n[EYE_READY][5] = turn
    f.bts[n[EYE_HAT][8] + 1] = turn
    return f.pack()

if __name__ == "__main__":
    text, first = build_text()
    for rel, data in (("Talk/NPC_Catherine.umsbt", text), ("Flow/NPC_Catherine_Seat.msbf", build_seat(first)),
                      ("Flow/NPC_Catherine_Eye.msbf", build_eye(first))):
        o = f"{OUT}/{rel}"; os.makedirs(os.path.dirname(o), exist_ok=True)
        open(o, "wb").write(data)
        print("wrote", o, len(data))
