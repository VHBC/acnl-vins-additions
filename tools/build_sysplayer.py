"""Build romfs/Script/Talk/SYS_Player.umsbt: the game's system messages plus the debug menu's messages.

The debug menu shows its windows through the player's system-message state (FUN_0067f0c8 with file 0 =
"SYS_Player"), so its text is appended to that file. MSG_* below must match the numbers in blob/main.c.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
SRC = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Script/Talk/SYS_Player.umsbt"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Script/Talk/SYS_Player.umsbt"
FIRST = 131                     # stock file has 131 messages (labels "001".."139", with gaps)
LABEL0 = 200                    # the game finds a message by its label, the number passed to FUN_0067f0c8
MSGS = [                        # label LABEL0 + i (the comments give the label)
    bt.choice_msg("Vins Additions debug menu.",
                  ["Item giver", "Catalog (3D)", "Search...", "Bells...", "More...", "Close"]),  # 200
    bt.choice_msg("How many Bells?",
                  ["Wallet: 10,000", "Wallet: 99,999", "Bank: 1,000,000", "Back"]),               # 201
    bt.plain_msg("Bells added."),                                                                  # 202
    bt.plain_msg("Tan timer OFF: your skin tone\nstays as it is."),                                # 203
    bt.plain_msg("Tan timer ON: tans fade and grow\nas normal again."),                            # 204
    bt.plain_msg("Walk through walls: ON."),                                                       # 205
    bt.plain_msg("Walk through walls: OFF."),                                                      # 206
    bt.choice_msg("More options.",
                  ["Looks...", "Speed...", "Toggles...", "Friendship...", "Custom...", "Back"]),     # 207
    bt.plain_msg("No items match that search."),                                                  # 208
    bt.choice_msg("Some of these can be shown in 3D.\nWhere would you like to look?",
                  ["Catalog (3D)", "Item grid (all)", "Cancel"]),                               # 209
    bt.choice_msg("Which part of your look?",
                  ["Hair style", "Hair color", "Eye color", "Skin tone", "Eye shape", "Done"]),  # 210
    bt.choice_msg("Hair style.", ["Next", "Previous", "Done"]),                                # 211
    bt.choice_msg("Hair color.", ["Next", "Previous", "Done"]),                                # 212
    bt.choice_msg("Eye color.", ["Next", "Previous", "Done"]),                                 # 213
    bt.choice_msg("Which skin tone?",
                  ["Lightest", "Light", "Medium", "Dark", "Darkest", "Done"]),                  # 214
    bt.choice_msg("Eye shape. The new shape shows\nwhen you pick Done in the list.",
                  ["Next", "Previous", "Done"]),                                               # 215
    bt.plain_msg("Town music OFF."),                                                           # 216
    bt.plain_msg("Town music ON."),                                                            # 217
    bt.choice_msg("How fast should you move?",
                  ["Normal", "Fast (1.5x)", "Faster (2x)", "Fastest (3x)", "Back"]),             # 218
    bt.plain_msg("Speed set."),                                                                # 219
    bt.choice_msg("What would you like to do?",
                  ["Kiss", "Ask to hang out", "Go for a walk", "Compliment", "Give top",
                   "Never mind"]),                                                           # 220
    bt.plain_msg("There's nothing special to do\nright now."),                                 # 221
    bt.choice_msg("Which switch?",
                  ["Tan timer", "Walk through walls", "Town music", "Back"]),                    # 222
    bt.choice_msg("Where should you hang out?", ["My place", "Their place", "Never mind"]),   # 223
    bt.plain_msg("It's too late in the day to make\nplans. Try again tomorrow!"),                # 224
    bt.plain_msg("It doesn't seem like a good time\nfor that right now."),                    # 225
    bt.plain_msg("@V0"),          # 226 friendship list: text made at run time (blob/friend.c)
    bt.plain_msg("@V1"),          # 227 one villager's friendship (blob/friend.c)
    bt.plain_msg("@V2"),          # 228 a walk ended: "You had a lovely walk with <name>." (blob/friend.c)
    bt.plain_msg("@V3"),          # 229 custom animations list (blob/friend.c, blob/anim.c)
    bt.choice_msg("Your custom content.", ["Animations...", "Villagers...", "Back"]),             # 230
    bt.plain_msg("@V4"),          # 231 custom villagers list (blob/friend.c, blob/villagers.c)
    bt.plain_msg("@V5"),          # 232 which resident the custom villager replaces
    bt.plain_msg("@V6"),          # 233 the replacement's result
    bt.plain_msg("You don't have any clothes they\ncould wear."),                         # 234 Give top, none
]

def append(m, msgs):
    secs = dict(bt.sections(m)); order = [t for t, _ in bt.sections(m)]
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    assert n == FIRST, n
    offs = [struct.unpack_from("<I", t, 4 + i * 4)[0] for i in range(n)] + [len(t)]
    allm = [t[offs[i]:offs[i + 1]] for i in range(n)] + msgs
    out = struct.pack("<I", len(allm)); pos = 4 + 4 * len(allm); blob = b""
    for r in allm:
        out += struct.pack("<I", pos + len(blob)); blob += r
    secs[b"TXT2"] = out + blob
    a = secs[b"ATR1"]; cnt, esz = struct.unpack_from("<II", a, 0)
    assert cnt == n and len(a) == 8 + cnt * esz
    secs[b"ATR1"] = struct.pack("<II", len(allm), esz) + a[8:] + bytes(esz) * len(msgs)
    l = secs[b"LBL1"]; nb = struct.unpack_from("<I", l, 0)[0]; labels = []
    for i in range(nb):
        c, o = struct.unpack_from("<II", l, 4 + i * 8)
        for _ in range(c):
            ln = l[o]; labels.append((l[o + 1:o + 1 + ln].decode(), struct.unpack_from("<I", l, o + 1 + ln)[0])); o += 5 + ln
    labels += [(f"{LABEL0 + i - n:03d}", i) for i in range(n, len(allm))]
    buckets = [[] for _ in range(nb)]
    for name, idx in labels: buckets[bt.label_hash(name, nb)].append((name, idx))
    head = struct.pack("<I", nb); pos = 4 + 8 * nb; lb = b""
    for b in buckets:
        head += struct.pack("<II", len(b), pos + len(lb))
        for name, idx in b: lb += bytes([len(name)]) + name.encode() + struct.pack("<I", idx)
    secs[b"LBL1"] = head + lb
    return bt.pack_sections(m, [(t_, secs[t_]) for t_ in order])

if __name__ == "__main__":
    d = open(SRC, "rb").read()
    hdr = struct.unpack_from("<I", d, 0)[0]
    parts = [struct.unpack_from("<II", d, i) for i in range(0, hdr, 8)]
    out = bytearray(hdr); body = b""
    for i, (o, s) in enumerate(parts):
        if not s: continue
        m = append(d[o:o + s], MSGS)
        struct.pack_into("<II", out, i * 8, hdr + len(body), len(m)); body += m; body += bytes(-len(body) % 16)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(bytes(out) + body)
    print("wrote", OUT, hdr + len(body))
