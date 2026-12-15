"""Build romfs/Script/Str/SYS_2D_UI.umsbt: the game's UI strings plus the debug catalog's two messages.

This file has no label section; messages are referenced by index (584 stock messages per language).
UI_* below must match the numbers in blob/main.c.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
SRC = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Script/Str/SYS_2D_UI.umsbt"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script/Str/SYS_2D_UI.umsbt"
FIRST = 584
MSGS = [bt.plain_msg("It went straight into your pockets!"),     # 584
        bt.plain_msg("Your pockets are full!"),                  # 585
        bt.plain_msg("Change shape"),                            # 586: blob/dpages.c UI_SHAPE, the pattern option lists
        bt.plain_msg("Dress"), bt.plain_msg("Shirt"), bt.plain_msg("Hat"),   # 587-589
        bt.plain_msg("Standee"), bt.plain_msg("Plain"),          # 590-591
        bt.plain_msg("Long sleeves"), bt.plain_msg("Short sleeves"), bt.plain_msg("No sleeves"),   # 592-594
        bt.plain_msg("Horned hat"), bt.plain_msg("Knit hat"),    # 595-596
        bt.plain_msg("Styles"),                                  # 597: blob/dpages.c UI_STYLE
        bt.plain_msg("Regular"), bt.plain_msg("Inset"), bt.plain_msg("Bumpy"), bt.plain_msg("Outline"),   # 598-601
        bt.plain_msg("More..."), bt.plain_msg("Inset2"), bt.plain_msg("Bumpy2")]   # 602-604

def append(m):
    secs = dict(bt.sections(m)); order = [t for t, _ in bt.sections(m)]
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    assert n == FIRST, n
    offs = [struct.unpack_from("<I", t, 4 + i * 4)[0] for i in range(n)] + [len(t)]
    allm = [t[offs[i]:offs[i + 1]] for i in range(n)] + MSGS
    out = struct.pack("<I", len(allm)); pos = 4 + 4 * len(allm); blob = b""
    for r in allm:
        out += struct.pack("<I", pos + len(blob)); blob += r
    secs[b"TXT2"] = out + blob
    a = secs[b"ATR1"]; cnt, esz = struct.unpack_from("<II", a, 0)
    assert cnt == n and len(a) == 8 + cnt * esz
    secs[b"ATR1"] = struct.pack("<II", len(allm), esz) + a[8:] + bytes(esz) * len(MSGS)
    return bt.pack_sections(m, [(t_, secs[t_]) for t_ in order])

if __name__ == "__main__":
    d = open(SRC, "rb").read()
    hdr = struct.unpack_from("<I", d, 0)[0]
    parts = [struct.unpack_from("<II", d, i) for i in range(0, hdr, 8)]
    out = bytearray(hdr); body = b""
    for i, (o, s) in enumerate(parts):
        if not s: continue
        m = append(d[o:o + s])
        struct.pack_into("<II", out, i * 8, hdr + len(body), len(m)); body += m; body += bytes(-len(body) % 16)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(bytes(out) + body)
    print("wrote", OUT, hdr + len(body))
