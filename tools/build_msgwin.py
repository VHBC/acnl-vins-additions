"""The message window's look for the AI villager chat (blob/aichat.c c_win_color).

msg_win_win_color.bclan (frames 0..6 = the tints the game gives speaker kinds) gets frame 7 = Claude colours: an
orange glow (P_soft_*), an ivory inside (P_bg_*), orange corners and page arrow. It also gets colour entries for the
text boxes' materials (T_msg_00 ..., S_msg_00 ... = the text and its shadow): the game binds this animation to the
group G_winColor only, which has no text boxes, so stock windows never use them; the chat binds it to the text groups
G_txt__00 / G_txt_01 too (frame 7 = orange text, frames 0..6 = the layout's own colours, used to put them back).
Frames 0..6 of every existing entry stay exactly as they were (checked below).

  python -P tools/build_msgwin.py      -> mod/romfs/Layout/msgWin/msg_win.arc
"""
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import darc  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f"{ROOT}/work/rx/romfs/Layout/msgWin/msg_win.arc"
OUT = f"{ROOT}/mod/romfs/Layout/msgWin/msg_win.arc"
ANIM = "anim/msg_win_win_color.bclan"
LAYOUT = "blyt/msg_win.bclyt"
FRAME = 7                                   # blob/aichat.c AI_FRAME

ORANGE = (217, 119, 87)                     # Claude's orange (the spark)
PEACH = (236, 160, 128)                     # the glow's other stripe: a lighter orange, not white (calmer stripes)
IVORY = (240, 238, 230)                     # Claude's light background
IVORY_HI = (250, 249, 245)
TEXT = (193, 95, 60)                        # a deeper orange that stays readable on ivory
BG_ALPHA = 235                              # P_bg_L_00's pane alpha at frame 7 (stock 180: see-through, muddy on
                                            # ivory); its material alpha fills the dot pattern's gaps too
SHADOW = (60, 35, 25)                       # the text shadow: a warm near-black (the layout's is black) ...
SHADOW_ALPHA = 0                            # ... hidden (the user's pick after white, black and 40%; target 7 = the
                                            # glyph colour's alpha, stock 255)


def pair(black, white):
    """CLMC targets 0-2 = the material's black colour RGB, 4-6 = its white colour RGB"""
    return {0: black[0], 1: black[1], 2: black[2], 4: white[0], 5: white[1], 6: white[2]}


WINDOW = {                                   # existing entries: their frame 7
    "P_bas_00": pair(IVORY, IVORY_HI),
    "P_bg_L_00": pair(IVORY, IVORY_HI),
    "P_bg_R_00": pair(IVORY, IVORY_HI),
    "P_allow": {0: ORANGE[0], 1: ORANGE[1], 2: ORANGE[2]},     # the page arrow animates its first colour only
    **{f"W_msg_00{c}": pair(ORANGE, PEACH) for c in ("LT", "RT", "LB", "RB")},
    **{f"P_soft_{s}": pair(ORANGE, PEACH) for s in "LRTB"},
}
TEXTS = {                                    # new entries (text box materials): their frame 7
    **{m: pair(TEXT, TEXT) for m in ("T_msg_00", "T_msg_00_W", "RT_msg_00")},
    **{m: {**pair(SHADOW, SHADOW), 7: SHADOW_ALPHA} for m in ("S_msg_00", "S_msg_00_W", "RS_msg_00")},
}
BG_FILL = {"P_bg_L_00": {3: 255}, "P_bg_R_00": {3: 255}}  # new target 3 (the first colour's alpha): stock 0


# ---- .bclan (NW4C layout animation) -----------------------------------------------------------------------------
def parse_clan(b):
    assert b[:4] == b"CLAN"
    hsz = struct.unpack_from("<H", b, 6)[0]
    nsec = struct.unpack_from("<H", b, 0x10)[0]
    head, secs, off = b[:hsz], [], hsz
    for _ in range(nsec):
        magic, size = b[off:off + 4], struct.unpack_from("<I", b, off + 4)[0]
        secs.append([magic, b[off:off + size]])
        off += size
    assert off == len(b)
    return head, secs


def parse_pai(s):
    frames, loop, pad, ntex, ncont, cont_off = struct.unpack_from("<HBBHHI", s, 8)
    assert ntex == 0 and cont_off == 0x14
    contents = []
    for i in range(ncont):
        co = struct.unpack_from("<I", s, cont_off + 4 * i)[0]
        name = s[co:co + 20]
        cnt, typ, cpad = struct.unpack_from("<BBH", s, co + 20)
        infos = []
        for k in range(cnt):
            ao = co + struct.unpack_from("<I", s, co + 24 + 4 * k)[0]
            tag, ntg = s[ao:ao + 4], s[ao + 4]
            apad = s[ao + 5:ao + 8]
            targets = []
            for t in range(ntg):
                tg = ao + struct.unpack_from("<I", s, ao + 8 + 4 * t)[0]
                idx, tid, ctype, tpad, nkey, tpad2, koff = struct.unpack_from("<BBBBHHI", s, tg)
                assert ctype == 2 and koff == 12, (ctype, koff)
                keys = [list(struct.unpack_from("<fff", s, tg + koff + 12 * q)) for q in range(nkey)]
                targets.append([idx, tid, ctype, tpad, tpad2, keys])
            infos.append([tag, apad, targets])
        contents.append([name, typ, cpad, infos])
    return [frames, loop, pad, contents]


def build_pai(p):
    frames, loop, pad, contents = p
    blocks = []
    for name, typ, cpad, infos in contents:
        ib = []
        for tag, apad, targets in infos:
            tb = []
            for idx, tid, ctype, tpad, tpad2, keys in targets:
                tb.append(struct.pack("<BBBBHHI", idx, tid, ctype, tpad, len(keys), tpad2, 12)
                          + b"".join(struct.pack("<fff", *k) for k in keys))
            pos, offs = 8 + 4 * len(tb), []
            for t in tb:
                offs.append(pos)
                pos += len(t)
            ib.append(tag + bytes([len(tb)]) + apad + b"".join(struct.pack("<I", o) for o in offs) + b"".join(tb))
        pos, offs = 24 + 4 * len(ib), []
        for x in ib:
            offs.append(pos)
            pos += len(x)
        blocks.append(name + struct.pack("<BBH", len(ib), typ, cpad) + b"".join(struct.pack("<I", o) for o in offs)
                      + b"".join(ib))
    pos, offs = 0x14 + 4 * len(blocks), []
    for x in blocks:
        offs.append(pos)
        pos += len(x)
    body = struct.pack("<HBBHHI", frames, loop, pad, 0, len(blocks), 0x14) + b"".join(struct.pack("<I", o) for o in offs) \
        + b"".join(blocks)
    return b"pai1" + struct.pack("<I", 8 + len(body)) + body


def build_clan(head, secs):
    out = bytearray(head) + b"".join(s for _, s in secs)
    struct.pack_into("<I", out, 12, len(out))
    return bytes(out)


def value_at(keys, f):
    """The curve at an integer frame (the data is steps: keys share frames, slopes 0)"""
    v = keys[0][1]
    for kf, kv, _ in keys:
        if kf <= f:
            v = kv
    return v


# ---- .bclyt: a material's black / white colours ------------------------------------------------------------------
def material_colours(b):
    """{material: (first colour RGBA, second colour RGBA)} and {pane: alpha}"""
    hsz = struct.unpack_from("<H", b, 6)[0]
    nsec = struct.unpack_from("<I", b, 0x10)[0]
    off, mats, alphas = hsz, {}, {}
    for _ in range(nsec):
        magic, size = b[off:off + 4], struct.unpack_from("<I", b, off + 4)[0]
        if magic == b"mat1":
            s = off + 8
            for i in range(struct.unpack_from("<I", b, s)[0]):
                mo = off + struct.unpack_from("<I", b, s + 4 + 4 * i)[0]
                name = b[mo:mo + 20].split(b"\0")[0].decode()
                mats[name] = (tuple(b[mo + 20:mo + 24]), tuple(b[mo + 24:mo + 28]))
        elif magic in (b"pan1", b"pic1", b"txt1", b"wnd1", b"bnd1"):
            alphas[b[off + 12:off + 36].split(b"\0")[0].decode()] = b[off + 10]
        off += size
    return mats, alphas


def main():
    tmp = tempfile.mkdtemp()
    try:
        darc.extract(SRC, tmp)
        clan = open(f"{tmp}/{ANIM}", "rb").read()
        head, secs = parse_clan(clan)
        assert [m for m, _ in secs] == [b"pat1", b"pai1"]
        pai = parse_pai(secs[1][1])
        assert build_pai(pai) == secs[1][1], "pai1 writer does not round-trip"
        assert pai[0] == FRAME, f"expected {FRAME} stock frames, found {pai[0]}"
        assert all(k[2] == 0 for c in pai[3] for i in c[3] for t in i[2] for k in t[5]), "a stock key has a slope"
        before = {(c[0], i[0], t[1]): [value_at(t[5], f) for f in range(FRAME)]
                  for c in pai[3] for i in c[3] for t in i[2]}

        names = {c[0].split(b"\0")[0].decode(): c for c in pai[3]}
        assert set(WINDOW) <= set(names), set(WINDOW) - set(names)
        assert not set(TEXTS) & set(names)
        for name, new in WINDOW.items():                    # frame 7 on every existing entry we recolour
            for tag, _, targets in names[name][3]:
                assert tag == b"CLMC"
                for t in targets:
                    if t[1] in new:
                        last = t[5][-1][1]
                        t[5] += [[float(FRAME), last, 0.0], [float(FRAME), float(new[t[1]]), 0.0]]
        # the other entries keep their frame-6 look at frame 7 (nothing to add: past the last key = its value)
        mats, alphas = material_colours(open(f"{tmp}/{LAYOUT}", "rb").read())

        def step(stock, new):                               # stock at frames 0..6, new at 7
            return [[0.0, float(stock), 0.0], [float(FRAME), float(stock), 0.0], [float(FRAME), float(new), 0.0]]

        def stock_of(name, tid):                            # a material colour component from the layout
            first, second = mats[name]
            return (first + second)[tid]

        for name, new in TEXTS.items():                     # new material entries for the text boxes
            targets = [[0, tid, 2, 0, 0, step(stock_of(name, tid), new[tid])] for tid in sorted(new)]
            pai[3].append([name.encode().ljust(20, b"\0"), 1, 0, [[b"CLMC", bytes(3), targets]]])
        for name, new in BG_FILL.items():                   # new targets in existing material entries
            info = names[name][3][0]
            assert info[0] == b"CLMC"
            for tid, v in new.items():
                assert tid not in [t[1] for t in info[2]]
                info[2].append([0, tid, 2, 0, 0, step(stock_of(name, tid), v)])
            info[2].sort(key=lambda t: t[1])
        assert alphas["P_bg_L_00"] == 180, alphas["P_bg_L_00"]  # a pane entry (type 0; matched by type and name)
        pai[3].append([b"P_bg_L_00".ljust(20, b"\0"), 0, 0,
                       [[b"CLVC", bytes(3), [[0, 16, 2, 0, 0, step(alphas["P_bg_L_00"], BG_ALPHA)]]]]])
        pai[0] = FRAME + 1

        after = {(c[0], i[0], t[1]): [value_at(t[5], f) for f in range(FRAME)]
                 for c in pai[3] for i in c[3] for t in i[2]}
        for k, v in before.items():
            assert after[k] == v, f"frames 0..6 changed for {k}"
        pat = bytearray(secs[0][1])                          # the tag's frame range (editor data): one more frame
        start, end = struct.unpack_from("<hh", pat, 0x14)
        assert end - start == FRAME - 1, (start, end)
        struct.pack_into("<h", pat, 0x16, end + 1)
        new_clan = build_clan(head, [[b"pat1", bytes(pat)], [b"pai1", build_pai(pai)]])
        open(f"{tmp}/{ANIM}", "wb").write(new_clan)

        h2, s2 = parse_clan(new_clan)                        # read back: frame 7 is what we asked for
        p2 = parse_pai(s2[1][1])
        n2 = {(c[0].split(b"\0")[0].decode(), c[1]): c for c in p2[3]}
        want = [(n, 1, v) for n, v in WINDOW.items()] + [(n, 1, v) for n, v in TEXTS.items()] \
            + [(n, 1, v) for n, v in BG_FILL.items()] + [("P_bg_L_00", 0, {16: BG_ALPHA})]
        for name, typ, new in want:
            seen = set()
            for _, _, targets in n2[(name, typ)][3]:
                for t in targets:
                    if t[1] in new:
                        assert value_at(t[5], FRAME) == new[t[1]], (name, t[1])
                        seen.add(t[1])
            assert seen == set(new), (name, typ, set(new) - seen)
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        darc.pack(tmp, OUT, SRC)
        d, files = darc.read(OUT)
        got = {p.lstrip("./"): d[o:o + n] for p, o, n in files}
        assert got[ANIM] == new_clan
        print(f"{OUT}: {len(d)} bytes; {ANIM} {len(clan)} -> {len(new_clan)} bytes, frame {FRAME} added, "
              f"{len(TEXTS)} text materials")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
