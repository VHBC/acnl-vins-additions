"""Build the RomFS half of the 'Change my look' title-screen option:
   Script/Flow/SYS_Start.msbf and Script/Talk/SYS_Start.umsbt (Azahar LayeredFS: load/mods/<tid>/romfs/...)."""
import struct, sys, os
SRC = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Script"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script"
FILE_ID = 0x0e2d                      # SYS_Start text file id used by MSG nodes
EV_LOOK = 7                           # event id; params >= 0x100 are handled by the code.ips cave
FACE, EYE, TAN, SHOW, HIDE, HAIR, FACE_NEXT, FACE_PREV = 0x100, 0x200, 0x300, 0x400, 0x500, 0x600, 0x700, 0x800   # param = field | value

# ---------------------------------------------------------------------------------------- text
def tag(group, typ, data=b""):
    return struct.pack("<HHHH", 0x0e, group, typ, len(data)) + data
def u16(s): return s.encode("utf-16-le")
def choice_msg(body, options, cancel_last=True):
    """Message that ends in a choice window. Types 5..9 = 2..6 options where B picks the last one."""
    n = len(options); assert 2 <= n <= 6
    typ = (n - 2) + (5 if cancel_last else 0)
    return u16(body) + tag(15, typ, bytes(2 * n)) + u16("\n" + "\n".join(options)) + b"\0\0"
def plain_msg(body): return u16(body) + b"\0\0"

NEW_MSGS = {}                         # name -> bytes, in insertion order
def M(name, raw): NEW_MSGS[name] = raw
M("look", choice_msg("Of course! What would you like\nto change about your look?",
                     ["Skin tone.", "Eye shape.", "Eye color.", "Hair color.", "Never mind..."]))
M("hair1", choice_msg("Which hair color would you like?",
                      ["Black.", "Dark brown.", "Ash brown.", "Auburn.", "More colors...", "Never mind..."]))
M("hair2", choice_msg("Which hair color would you like?",
                      ["Light brown.", "Orange.", "Blonde.", "Golden.", "Go back...", "Never mind..."]))
M("tan", choice_msg("Which skin tone would you like?",
                    ["Lightest.", "Light.", "Medium.", "Dark.", "Darkest.", "Never mind..."]))
M("eye1", choice_msg("Which eye color would you like?",
                     ["Black.", "Brown.", "Green.", "Gray.", "More colors...", "Never mind..."]))
M("eye2", choice_msg("Which eye color would you like?",
                     ["Blue.", "Light blue.", "Go back..."]))
M("face", choice_msg("Take a look and tell me when\nyou see a style you like!",
                     ["Next style.", "Previous style.", "That one!"]))
M("done", plain_msg("There you go! How does that look?"))
NEW_OPTION = "Change my look."

def label_hash(s, buckets):
    h = 0
    for ch in s.encode(): h = (h * 0x492 + ch) & 0xffffffff
    return h % buckets
def sections(m):
    n = struct.unpack_from("<H", m, 0xe)[0]; off = 0x20; out = []
    for _ in range(n):
        t = m[off:off+4]; size = struct.unpack_from("<I", m, off+4)[0]
        out.append((t, m[off+0x10:off+0x10+size])); off = (off + 0x10 + size + 15) & ~15
    return out
def pack_sections(header, secs):
    body = b""
    for t, data in secs:
        body += t + struct.pack("<I", len(data)) + bytes(8) + data
        body += b"\xab" * (-len(body) % 16)
    h = bytearray(header[:0x20]); struct.pack_into("<I", h, 0x12, 0x20 + len(body))
    return bytes(h) + body
def add_option(raw, text):
    """Grow a choice message by one option, inserted before the last (cancel) option."""
    i = raw.find(struct.pack("<HH", 0x0e, 15)); assert i >= 0
    typ, ln = struct.unpack_from("<HH", raw, i + 4)
    assert typ in (5, 6, 7, 8) and ln == 2 * (typ - 3), (typ, ln)
    rest = raw[i + 8 + ln:]
    assert rest[-2:] == b"\0\0"
    lines = rest[:-2].decode("utf-16-le").split("\n")
    lines.insert(len(lines) - 1, text)
    return raw[:i] + tag(15, typ + 1, bytes(ln + 2)) + u16("\n".join(lines)) + b"\0\0"
def rebuild_msbt(m, first_new):
    secs = dict(sections(m)); order = [t for t, _ in sections(m)]
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    offs = [struct.unpack_from("<I", t, 4 + i*4)[0] for i in range(n)] + [len(t)]
    msgs = [t[offs[i]:offs[i+1]] for i in range(n)]
    assert n == first_new, (n, first_new)
    msgs[7] = add_option(msgs[7], NEW_OPTION)        # 5 -> 6 options
    msgs[8] = add_option(msgs[8], NEW_OPTION)        # 4 -> 5 options
    msgs += list(NEW_MSGS.values())
    out = struct.pack("<I", len(msgs)); pos = 4 + 4 * len(msgs); blob = b""
    for r in msgs:
        out += struct.pack("<I", pos + len(blob)); blob += r
    secs[b"TXT2"] = out + blob
    a = secs[b"ATR1"]; cnt, esz = struct.unpack_from("<II", a, 0)
    assert cnt == n and len(a) == 8 + cnt * esz
    secs[b"ATR1"] = struct.pack("<II", len(msgs), esz) + a[8:] + bytes(esz) * len(NEW_MSGS)
    l = secs[b"LBL1"]; nb = struct.unpack_from("<I", l, 0)[0]; labels = []
    for i in range(nb):
        c, o = struct.unpack_from("<II", l, 4 + i*8)
        for _ in range(c):
            ln = l[o]; labels.append((l[o+1:o+1+ln].decode(), struct.unpack_from("<I", l, o+1+ln)[0])); o += 5 + ln
    labels += [(f"{i+1:03d}", i) for i in range(n, len(msgs))]
    buckets = [[] for _ in range(nb)]
    for name, idx in labels: buckets[label_hash(name, nb)].append((name, idx))
    head = struct.pack("<I", nb); pos = 4 + 8 * nb; blob = b""
    for b in buckets:
        head += struct.pack("<II", len(b), pos + len(blob))
        for name, idx in b: blob += bytes([len(name)]) + name.encode() + struct.pack("<I", idx)
    secs[b"LBL1"] = head + blob
    return pack_sections(m, [(t_, secs[t_]) for t_ in order]), n

def build_text():
    d = open(f"{SRC}/Talk/SYS_Start.umsbt", "rb").read()
    hdr = struct.unpack_from("<I", d, 0)[0]
    parts = [struct.unpack_from("<II", d, i) for i in range(0, hdr, 8)]
    first = None; outs = []
    for o, s in parts:
        if not s: outs.append(b""); continue
        m, n = rebuild_msbt(d[o:o+s], first if first is not None else struct.unpack_from("<I", dict(sections(d[o:o+s]))[b"TXT2"], 0)[0])
        first = n; outs.append(m)
    out = bytearray(hdr); pos = hdr; body = b""
    for i, m in enumerate(outs):
        if m:
            struct.pack_into("<II", out, i*8, pos + len(body), len(m)); body += m
            body += bytes(-len(body) % 16)
    return bytes(out) + body, first

# ---------------------------------------------------------------------------------------- flow
MSG, BRANCH, EVENT = 1, 2, 3
def build_flow(first_msg):
    d = open(f"{SRC}/Flow/SYS_Start.msbf", "rb").read()
    secs = sections(d); f = dict(secs)[b"FLW3"]
    nn, nb = struct.unpack_from("<HH", f, 0)
    nodes = [list(struct.unpack_from("<BBHHHHHHH", f, 0x10 + i*16)) for i in range(nn)]
    bt = [struct.unpack_from("<H", f, 0x10 + nn*16 + i*2)[0] for i in range(nb)]
    pool = f[0x10 + nn*16 + nb*2:]
    msg_idx = {name: first_msg + i for i, name in enumerate(NEW_MSGS)}
    new = []; fix = []                                # fix: (node index, field, label)
    lab = {}
    def node(*v): new.append(list(v)); return nn + len(new) - 1
    def msg(name, nxt):
        i = node(MSG, 0xff, 0, 0, 0, 0xffff, FILE_ID, msg_idx[name], 0); fix.append((i, 5, nxt)); return i
    def branch(cases):
        cond = 2 * (len(cases) - 1) + 1               # stock condition for the cancellable choice types
        i = node(BRANCH, 6, 0, 0, 0, 0xffff, cond, len(cases), len(bt))
        for c in cases: fix.append((None, len(bt), c)); bt.append(0)
        return i
    def event(param, nxt):
        i = node(EVENT, 1, 0, param, 0, 0xffff, EV_LOOK, 0, 0); fix.append((i, 5, nxt)); return i
    def menu(name, cases):
        lab[name] = msg(name, None); b = branch(cases); new[lab[name] - nn][5] = b
    BACK = 14                                         # "Well then, shall we get started?" (stock node)
    # every pick returns to the menu it was made in, so options can be tried one after another
    bye = event(HIDE, BACK)                           # preview off on the way out
    menu("look", ["tan", "face", "eye1", "hair1", bye])
    lab["enter"] = event(SHOW, "look")                # preview on when the menu is first opened
    menu("hair1", [event(HAIR | v, "hair1") for v in (8, 0, 15, 9)] + ["hair2", "look"])
    menu("hair2", [event(HAIR | v, "hair2") for v in (1, 2, 12, 4)] + ["hair1", "look"])
    menu("tan", [event(TAN | v, "tan") for v in (0, 4, 8, 12, 15)] + ["look"])
    menu("eye1", [event(EYE | v, "eye1") for v in (0, 1, 2, 3)] + ["eye2", "look"])
    menu("eye2", [event(EYE | v, "eye2") for v in (4, 5)] + ["eye1"])
    menu("face", [event(FACE_NEXT, "face"), event(FACE_PREV, "face"), "look"])
    res = lambda t: t if isinstance(t, int) else lab[t]
    for i, fld, t in fix:
        if t is None: continue
        if i is None: bt[fld] = res(t)
        else: new[i - nn][fld] = res(t)
    # the two stock menus get the extra option in front of "Never mind..."
    def grow(ni, old_cond):
        t, sub, a, b, c, nxt, e, g, h = nodes[ni]
        assert t == BRANCH and e == old_cond, (ni, nodes[ni])
        cases = bt[h:h+g]; cases.insert(len(cases) - 1, lab["enter"])
        nodes[ni][6] = old_cond + 2; nodes[ni][7] = len(cases); nodes[ni][8] = len(bt); bt.extend(cases)
    grow(17, 9); grow(56, 7)
    shift = 16 * len(new) + 2 * (len(bt) - nb)        # the label-string pool moves by this much
    allnodes = nodes + new
    for n_ in allnodes:
        if n_[0] == EVENT and n_[1] == 5: n_[3] += shift
    out = struct.pack("<HH", len(allnodes), len(bt)) + bytes(12)
    out += b"".join(struct.pack("<BBHHHHHHH", *n_) for n_ in allnodes)
    out += b"".join(struct.pack("<H", x) for x in bt) + pool
    return pack_sections(d, [(t, out if t == b"FLW3" else s) for t, s in secs])

if __name__ == "__main__":
    text, first = build_text()
    flow = build_flow(first)
    for rel, data in (("Talk/SYS_Start.umsbt", text), ("Flow/SYS_Start.msbf", flow)):
        p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data); print("wrote", p, len(data))
