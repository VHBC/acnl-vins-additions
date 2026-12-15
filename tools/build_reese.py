"""Build Reese's line about the sell box (blob/sellbox.c): when you come into Re-Tail after a payout she says how much went to the bank.

  Script/Talk/NPC_Recycle.umsbt    her text plus one message (appended, stock indexes stay), the amount as hers: red, text slot 4.12 #0
  Script/Flow/NPC_Recycle_In.msbf  on the way in: event 7 0x7030 (blob/sellbox.c sell_reese sets the number and 0x94fd2b), branch 0xd,
                                   the message, event 7 0x7031 (clears 0x94fd2b), then what follows the greeting: her line is the greeting.
                                   A copy of the stock branch 0x59 without the "Welcome!" case, so the consignment news still comes
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
import fontwidth
SRC = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Script"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script"
FILE_ID = 0x0bac
LINE1, LINE2 = "Hey! We've deposited", " Bells to your bank!"
FONT = fontwidth.Font()
assert FONT.width(LINE1) <= 310 and FONT.width("99,999,999" + LINE2) <= 310   # two lines, the amount on the second
RED, PLAIN = bt.tag(0, 3, b"\x02\0"), bt.tag(0, 3, b"\xff\xff")     # as her stock price lines
NEW = bt.tag(3, 1) + bt.u16(LINE1 + "\n") + RED + bt.tag(4, 12, bytes(2)) + bt.u16(" Bells") + PLAIN + bt.u16(LINE2[6:]) + b"\0\0"

def rebuild_msbt(m, first_new):
    secs = dict(bt.sections(m)); order = [t for t, _ in bt.sections(m)]
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    offs = [struct.unpack_from("<I", t, 4 + i*4)[0] for i in range(n)] + [len(t)]
    msgs = [t[offs[i]:offs[i+1]] for i in range(n)]
    assert n == first_new, (n, first_new)
    msgs.append(NEW)
    out = struct.pack("<I", len(msgs)); pos = 4 + 4 * len(msgs); blob = b""
    for r in msgs:
        out += struct.pack("<I", pos + len(blob)); blob += r
    secs[b"TXT2"] = out + blob
    a = secs[b"ATR1"]; cnt, esz = struct.unpack_from("<II", a, 0)
    assert cnt == n and len(a) == 8 + cnt * esz
    secs[b"ATR1"] = struct.pack("<II", len(msgs), esz) + a[8:] + bytes(esz)
    l = secs[b"LBL1"]; nb = struct.unpack_from("<I", l, 0)[0]; labels = []
    for i in range(nb):
        c, o = struct.unpack_from("<II", l, 4 + i*8)
        for _ in range(c):
            ln = l[o]; labels.append((l[o+1:o+1+ln].decode(), struct.unpack_from("<I", l, o+1+ln)[0])); o += 5 + ln
    labels.append((f"{n+1:03d}", n))
    buckets = [[] for _ in range(nb)]
    for name, idx in labels: buckets[bt.label_hash(name, nb)].append((name, idx))
    head = struct.pack("<I", nb); pos = 4 + 8 * nb; blob = b""
    for b in buckets:
        head += struct.pack("<II", len(b), pos + len(blob))
        for name, idx in b: blob += bytes([len(name)]) + name.encode() + struct.pack("<I", idx)
    secs[b"LBL1"] = head + blob
    return bt.pack_sections(m, [(t_, secs[t_]) for t_ in order]), n

def build_text():
    d = open(f"{SRC}/Talk/NPC_Recycle.umsbt", "rb").read()
    hdr = struct.unpack_from("<I", d, 0)[0]
    parts = [struct.unpack_from("<II", d, i) for i in range(0, hdr, 8)]
    first = None; outs = []
    for o, s in parts:
        if not s: outs.append(b""); continue
        m, n = rebuild_msbt(d[o:o+s], first if first is not None else struct.unpack_from("<I", dict(bt.sections(d[o:o+s]))[b"TXT2"], 0)[0])
        first = n; outs.append(m)
    out = bytearray(hdr); body = b""
    for i, m in enumerate(outs):
        if m:
            struct.pack_into("<II", out, i*8, hdr + len(body), len(m)); body += m
            body += bytes(-len(body) % 16)
    return bytes(out) + body, first

def build_flow(msg):
    d = open(f"{SRC}/Flow/NPC_Recycle_In.msbf", "rb").read()
    secs = bt.sections(d)
    f = dict(secs)[b"FLW3"]
    nn, nb = struct.unpack_from("<HH", f, 0)
    nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i*16)) for i in range(nn)]
    bts = [struct.unpack_from("<H", f, 0x10 + nn*16 + i*2)[0] for i in range(nb)]
    pool = f[0x10 + nn*16 + nb*2:]
    MSG, BRANCH, EVENT = 1, 2, 3
    stock = nodes[0][5]
    assert nodes[stock][0] == BRANCH and nodes[stock][6] == 0x59 and nodes[stock][7] == 2
    welcome, other = bts[nodes[stock][8]:nodes[stock][8] + 2]   # her greeting, and the case with another line
    assert nodes[welcome][0] == MSG and nodes[welcome][6:8] == [FILE_ID, 0x48]
    clear = nn; say = nn + 1; branch = nn + 2; ask = nn + 3; skip = nn + 4
    new = [[EVENT, 1, 0, 0x7031, 0, skip, 7, 0, 0],
           [MSG, 0xff, 0, 0, 0, clear, FILE_ID, msg, 0],
           [BRANCH, 6, 0, 0, 0, 0xffff, 0xd, 2, len(bts)],
           [EVENT, 1, 0, 0x7030, 0, branch, 7, 0, 0],
           [BRANCH, 6, 0, 0, 0, 0xffff, 0x59, 2, len(bts) + 2]]
    bts += [say, stock, nodes[welcome][5], other]
    nodes[0][5] = ask
    shift = 16 * len(new) + 2 * 4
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
    for rel, data in (("Talk/NPC_Recycle.umsbt", text), ("Flow/NPC_Recycle_In.msbf", flow)):
        p = f"{OUT}/{rel}"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data)
    print("wrote message", first, len(flow), "byte flow")
