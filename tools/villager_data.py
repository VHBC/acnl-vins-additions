"""The game's villager and item tables, read from an extracted romfs (for the Blender villager add-on).

Npc/Normal/ConstPack.bin  399 x 0x22: +0 ID, +2 species, +3 birthday day, +10 model code, +0x1c >> 4 personality,
                          +0x1d: high nibble birthday month, low nibble house style; +0x1e: wall / roof colours;
                          +8 door, +9 fence, +0x1f high nibble chimney smoke (house.py)
Npc/Normal/Package.bin    399 x 0x58: u32 clothes, song, wallpaper, carpet, umbrella, 16 furniture, u16 ID, u8 template
Script/Str/STR_NNpc_name / STR_NNpc_habit.umsbt   name / default catchphrase, labelled by the model code
Item/Param/Item.bin       30-byte records: +0xa kind (5 furniture), +0x17 low nibble footprint (0 1x1, 1 2x1, 2 2x2,
                          3 3x3, 4 4x4), +0x19 high nibble 4/5 wall-mounted
Script/Str/STR_Item_name.umsbt   item names by index (ID - 0x2000)
FgData/npc_room/npc_room.bin      80 room templates x 12 placements (rotation code, 0x60, 0, 0, x, y); the first
                                  10 place furniture 0..9 on the floor (x 5..10, y 8..13; code 2/0/3/1 = rot 0/1/2/3)
"""
import os, struct

SPECIES = ["cat", "elephant", "sheep", "bear", "dog", "squirrel", "rabbit", "duck", "hippo", "wolf", "mouse", "pig",
           "chicken", "bull", "cow", "bird", "frog", "alligator", "goat", "tiger", "anteater", "koala", "horse",
           "octopus", "lion", "bear cub", "rhinoceros", "gorilla", "ostrich", "kangaroo", "eagle", "penguin", "monkey",
           "hamster", "deer"]
PERSONALITIES = ["lazy", "jock", "cranky", "smug", "normal", "peppy", "snooty", "sisterly"]
KIT = ["clothes", "song", "wallpaper", "carpet", "umbrella"]
FOOT = {0: (1, 1), 1: (2, 1), 2: (2, 2), 3: (3, 3), 4: (4, 4)}
# What each eye / mouth texture is, from the game's own face animations (HumanAnim texture pattern animations: the
# animations whose main texture each one is, e.g. e.3: mr_muka / mr_pun / fight / npc_angry; e.4: mr_aseru /
# mr_buru / mr_komari / npc_sad / scary; m.4: mr_aseru / mr_buru / mr_hot / mr_naku).
EYES = ["normal", "half closed", "closed", "angry", "worried / sad", "happy", "surprised", "squeezed shut (pain, crying)"]
MOUTHS = ["closed", "smile", "open (laughing)", "frown", "open (upset)", "wide open (shocked)"]

SIDES = ["left", "right", "back", "front"]
def _wall_spot(x, y):
    """a room template's wall entry -> (side 0 left / 1 right / 2 back / 3 front, place 0..5 along it)"""
    if x == 4: return 0, max(0, min(5, y - 8))
    if x == 11: return 1, max(0, min(5, y - 8))
    if y == 14: return 3, max(0, min(5, x - 5))
    return 2, max(0, min(5, x - 5))

def _umsbt(path):
    d = open(path, "rb").read()
    if d[:8] != b"MsgStdBn":
        o, s = struct.unpack_from("<II", d, 0); d = d[o:o + s]          # the first language
    nsec = struct.unpack_from("<H", d, 0xe)[0]; off = 0x20; secs = {}
    for _ in range(nsec):
        tag, size = d[off:off + 4], struct.unpack_from("<I", d, off + 4)[0]
        secs[tag] = d[off + 0x10:off + 0x10 + size]; off = (off + 0x10 + size + 15) & ~15
    labels = {}
    l = secs.get(b"LBL1", bytes(4))
    for i in range(struct.unpack_from("<I", l, 0)[0]):
        cnt, o = struct.unpack_from("<II", l, 4 + i * 8)
        for _ in range(cnt):
            ln = l[o]; labels[struct.unpack_from("<I", l, o + 1 + ln)[0]] = l[o + 1:o + 1 + ln].decode(); o += 5 + ln
    t = secs[b"TXT2"]; n = struct.unpack_from("<I", t, 0)[0]
    offs = [struct.unpack_from("<I", t, 4 + i * 4)[0] for i in range(n)] + [len(t)]
    return labels, [_plain(t[offs[i]:offs[i + 1]]) for i in range(n)]

def _plain(raw):
    """UTF-16 message -> text without the game's tags."""
    out, i = [], 0
    while i + 1 < len(raw):
        c = struct.unpack_from("<H", raw, i)[0]; i += 2
        if c == 0x0e:
            ln = struct.unpack_from("<H", raw, i + 4)[0]; i += 6 + ln; continue
        if c == 0: break
        out.append(chr(c))
    return "".join(out)

class Game:
    def __init__(self, romfs):
        self.romfs = romfs
        p = lambda *a: os.path.join(romfs, *a)
        cp = open(p("Npc", "Normal", "ConstPack.bin"), "rb").read()
        pk = open(p("Npc", "Normal", "Package.bin"), "rb").read()
        lab, names = _umsbt(p("Script", "Str", "STR_NNpc_name.umsbt"))
        by_label = {v: names[k] for k, v in lab.items()}
        try:
            lab2, phrases = _umsbt(p("Script", "Str", "STR_NNpc_habit.umsbt"))
            phrase_of = {v: phrases[k] for k, v in lab2.items()}
        except OSError:
            phrase_of = {}
        self.villagers = []
        for i in range(len(cp) // 0x22):
            r = cp[i * 0x22:(i + 1) * 0x22]
            code = r[10:15].decode("latin1")
            k = pk[i * 0x58:(i + 1) * 0x58]
            items = struct.unpack_from("<21I", k)
            self.villagers.append(dict(id=i, code=code, species=r[2], day=r[3], month=r[0x1d] >> 4, personality=r[0x1c] >> 4,
                                       style=r[0x1d] & 0xf, wall_color=r[0x1e] >> 4, roof_color=r[0x1e] & 0xf,
                                       door=r[8], fence=r[9], smoke=r[0x1f] >> 4,
                                       name=by_label.get(code, code), catchphrase=phrase_of.get(code, ""),
                                       kit=list(items[:5]), furniture=list(items[5:21]), template=k[0x56]))
        self.by_code = {v["code"]: v for v in self.villagers}
        it = open(p("Item", "Param", "Item.bin"), "rb").read()
        _, inames = _umsbt(p("Script", "Str", "STR_Item_name.umsbt"))
        self.items = {}
        for i in range(min(len(it) // 30, len(inames))):
            r = it[i * 30:(i + 1) * 30]
            self.items[0x2000 + i] = dict(name=inames[i], kind=r[0xa], foot=FOOT.get(r[0x17] & 0xf, (1, 1)),
                                          wall=(r[0x19] >> 4) in (4, 5))
        try:                                                  # ItemIndoor.bin byte 2: 0x08 = can stand on tables
            ind = open(p("Item", "Param", "ItemIndoor.bin"), "rb").read()
            for i in range(min(len(ind) // 5, len(inames))):
                if 0x2000 + i in self.items: self.items[0x2000 + i]["on_table"] = bool(ind[i * 5 + 2] & 0x08)
        except OSError:
            pass

        try:
            fg = open(p("FgData", "npc_room", "npc_room.bin"), "rb").read()
            n = fg[0] | fg[1] << 8
            self.templates = [[(fg[2 + n + t * 72 + i * 6 + 4] - 5, fg[2 + n + t * 72 + i * 6 + 5] - 8,
                                {2: 0, 0: 1, 3: 2, 1: 3}.get(fg[2 + n + t * 72 + i * 6], 0)) for i in range(10)]
                              for t in range(n)]
            self.wall_spots = [[_wall_spot(fg[2 + n + t * 72 + i * 6 + 4], fg[2 + n + t * 72 + i * 6 + 5]) for i in (10, 11)]
                               for t in range(n)]
        except OSError:
            self.templates, self.wall_spots = [], []

    def house(self, code):
        """The stock villager's furniture on its room template: [(item, x, y, rot)] (floor tiles 0..5)."""
        v = self.by_code[code]
        t = self.templates[v["template"]] if v["template"] < len(self.templates) else []
        return [(f, *t[i]) for i, f in enumerate(v["furniture"][:10]) if i < len(t) and f != 0x7ffe]

    def extras(self, code):
        """-> (table items [id], wall items [(id, side, pos)]) of the stock villager's house."""
        v = self.by_code[code]
        tables = [f for f in v["furniture"][10:14] if f != 0x7ffe]
        ws = self.wall_spots[v["template"]] if v["template"] < len(self.wall_spots) else [(2, 0), (2, 3)]
        walls = [(f, *ws[i]) for i, f in enumerate(v["furniture"][14:16]) if f != 0x7ffe]
        return tables, walls

    def item_name(self, iid):
        it = self.items.get(iid & 0x7fff)
        return it["name"] if it else f"{iid:#x}"

    def furniture(self, kind="floor"):
        """(id, name, (w, d)) by name: "floor" pieces, "wall" pieces, or small pieces that go "on_table"."""
        def ok(v):
            if kind == "wall": return v["wall"]
            if kind == "on_table": return not v["wall"] and v["foot"] == (1, 1) and v.get("on_table", True)
            return not v["wall"]
        out = [(i, v["name"], v["foot"]) for i, v in self.items.items()
               if v["kind"] == 5 and v["name"] and 0x29DF <= i <= 0x30CB and ok(v)]
        return sorted(out, key=lambda x: x[1].lower())
