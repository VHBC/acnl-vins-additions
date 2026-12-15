"""Build the potted flowers: romfs Item/Model/Custom/pot_<planter>_<flower>/ (item.json + model.bcres), one per planter and flower.

A flower item's own model (Item/Model/flw_tulip_rd.bcres) is the flower standing in that species' stock planter: two meshes,
"m_flower" (the flower, its own 64x64 texture) and "df_m" (the planter). So a planter here is a stock model used as a template,
with another flower's mesh and texture moved in, and the stock materials are kept. The brown and white pots are the remake
pots' meshes moved into the violet's model in place of its bowl. Every model is the template's DATA with these changed: each
replaced shape's vertex attributes, buffer sizes, position offset and bounding box; IMAG is rebuilt from the buffers.

blob/potting.c gives these items: their ids follow from FIRST_SLOT, the planter's place in PLANTERS and the flower's in
flowers(). tools/build_potting.py writes the planters' names into Leif's dialogue, in this order.
"""
import json, os, shutil, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_items as bi
import cgfx
from cgfx_mesh import _attribs
u32, rel = cgfx.u32, cgfx.rel
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SRC = f"{ROOT}/work/rx/romfs/Item/Model"
OUT = f"{ROOT}/mod/romfs/Item/Model/Custom"
FIRST_FLOWER, FLOWERS = 0x292F, 41       # red tulips .. yellow violets
FIRST_SLOT = 1500                        # custom item slots: 0x372A + slot, past anything made in Blender
PRICE = 500                              # what Nook pays is a quarter of this; the service is 350
# name in Leif's list, words for the item's name (the longest that fits NAME_LIMIT), model the planter comes from, the flower's
# lowest point and widest span there (None: as the species' own flower)
PLANTERS = [("brick box", ("brick box", "brick"), "flw_tulip_rd", None), ("wooden crate", ("crate",), "flw_rose_rd", None),
            ("wicker basket", ("basket", "woven"), "flw_carna_rd", None), ("wicker tray", ("tray",), "flw_cosmos_pi", None),
            ("barrel", ("barrel", "cask"), "flw_pansy_vi", None), ("ceramic bowl", ("bowl",), "flw_violet_bl", None),
            ("teal vase", ("vase",), "flw_yuri_wt", (15.0, 15.0)),          # the lily's stems start inside it: others stand on the rim
            ("brown pot", ("brown pot", "clay pot", "clay"), "rmk_oth_kameB", (15.5, 20.0)),
            ("white pot", ("white pot", "pot"), "rmk_oth_kameW", (11.0, 16.0))]
NAME_LIMIT = 21                          # the game's windows cut a name here (the longest stock one has 20 characters)
SINGULAR = {"tulips": "tulip", "pansies": "pansy", "roses": "rose", "carnations": "carnation", "lilies": "lily", "violets": "violet"}
def item_name(flower, words):
    """"red roses", ("brown pot", ...) -> "red rose brown pot" """
    head, last = flower.rsplit(" ", 1)
    base = f"{head} {SINGULAR.get(last, last)}"
    return next(n for n in (f"{base} {w}" for w in words) if len(n) <= NAME_LIMIT)
POT_TEMPLATE = "flw_violet_bl"           # its bowl's texture is 64x64, as the pots'

def load(name): return open(f"{SRC}/{name}.bcres", "rb").read()

class Shape:
    """one mesh of a model: where its fields are, its raw buffers"""
    def __init__(self, d, index):
        secs = cgfx.sections(d)
        m = secs[0][0][1]
        mats = cgfx.dict_entries(d, rel(d, m + 0xc0))
        o = rel(d, rel(d, m + 0xb8) + 4 * index)
        self.material = mats[u32(d, o + 0x1c)][0]
        self.d, self.s = d, rel(d, rel(d, m + 0xc8) + 4 * u32(d, o + 0x18))
        s = self.s
        assert u32(d, s + 0x2c) == 1 and u32(d, s + 0x38) == 1, "one sub mesh, one vertex buffer"
        sub = rel(d, rel(d, s + 0x30))
        assert u32(d, sub + 0xc) == 1
        face = rel(d, rel(d, sub + 0x10))
        assert u32(d, face) == 1
        self.fd = rel(d, rel(d, face + 4))
        self.vb = rel(d, rel(d, s + 0x3c))
        self.obb = rel(d, s + 0x1c)
        self.offset = struct.unpack_from("<3f", d, s + 0x20)
        self.attrs = [rel(d, rel(d, self.vb + 0x2c) + 4 * a) for a in range(u32(d, self.vb + 0x28))]
        self.ifmt, self.isize = u32(d, self.fd), u32(d, self.fd + 8)
        self.ibuf = d[rel(d, self.fd + 0xc):rel(d, self.fd + 0xc) + self.isize]
        self.vsize, self.stride = u32(d, self.vb + 0x14), u32(d, self.vb + 0x24)
        self.vbuf = d[rel(d, self.vb + 0x18):rel(d, self.vb + 0x18) + self.vsize]
        at = _attribs(d, self.vb)
        P = at[0]
        code = {0x1400: "b", 0x1401: "B", 0x1402: "h", 0x1403: "H", 0x1406: "f"}[P[0]]
        step = struct.calcsize(code)
        self.points = []
        for k in range(self.vsize // self.stride):
            v = struct.unpack_from(f"<3{code}", self.vbuf, k * self.stride + P[3])
            self.points.append(tuple(v[i] * P[2] + self.offset[i] for i in range(3)))
    def box(self):
        return [min(p[i] for p in self.points) for i in range(3)], [max(p[i] for p in self.points) for i in range(3)]

def shapes(d):
    return [Shape(d, i) for i in range(u32(d, cgfx.sections(d)[0][0][1] + 0xb4))]
def part(d, material):
    return next(s for s in shapes(d) if s.material == material)
def texture_data(d):
    return [d[t[6]:t[6] + t[7]] for t in cgfx.textures(d)]

def fit(flower, lowest, width, cx=0.0, cz=0.0):
    """-> (scale, offset) that stands the flower on lowest, no wider than width, centred on cx, cz"""
    lo, hi = flower.box()
    k = min(1.0, width / max(hi[0] - lo[0], hi[2] - lo[2]))
    return k, (cx - k * (lo[0] + hi[0]) / 2, lowest - k * lo[1], cz - k * (lo[2] + hi[2]) / 2)

def build(template, base, flower, flower_tex, base_tex, k, move):
    """template: the model's bytes; base / flower: Shapes to put in its df_m / m_flower; *_tex: their raw textures or None"""
    d = template
    data = struct.unpack_from("<H", d, 6)[0]
    imag = data + u32(d, data + 4)
    out = bytearray(d[:imag])
    def aim(o, target): struct.pack_into("<i", out, o, target - o)
    imag_at = len(out)
    body = bytearray(b"IMAG\0\0\0\0")
    def place(buf):
        while (imag_at + len(body)) % 0x80: body.extend(b"\0")
        at = imag_at + len(body); body.extend(buf)
        return at
    for slot in shapes(d):
        src, sc, off = (flower, k, move) if slot.material == "m_flower" else (base, 1.0, (0.0, 0.0, 0.0))
        assert len(src.attrs) == len(slot.attrs)
        for a, b in zip(slot.attrs, src.attrs):
            struct.pack_into("<I", out, a + 4, u32(src.d, b + 4))
            out[a + 0x24:a + 0x34] = src.d[b + 0x24:b + 0x34]
            if u32(src.d, b + 4) == 0:           # position: the scale
                struct.pack_into("<f", out, a + 0x2c, struct.unpack_from("<f", src.d, b + 0x2c)[0] * sc)
        moved = [tuple(p[i] * sc + off[i] for i in range(3)) for p in src.points]
        struct.pack_into("<3f", out, slot.s + 0x20, *(src.offset[i] * sc + off[i] for i in range(3)))
        lo = [min(p[i] for p in moved) for i in range(3)]; hi = [max(p[i] for p in moved) for i in range(3)]
        c = [(lo[i] + hi[i]) / 2 for i in range(3)]; size = [hi[i] - lo[i] for i in range(3)]
        struct.pack_into("<3f9f3f", out, slot.obb + 4, *c, 1, 0, 0, 0, 1, 0, 0, 0, 1, *size)
        struct.pack_into("<I", out, slot.fd, src.ifmt)
        struct.pack_into("<I", out, slot.fd + 8, src.isize)
        aim(slot.fd + 0xc, place(src.ibuf))
        struct.pack_into("<I", out, slot.vb + 0x14, src.vsize)
        struct.pack_into("<I", out, slot.vb + 0x24, src.stride)
        aim(slot.vb + 0x18, place(src.vbuf))
    for i, t in enumerate(cgfx.textures(d)):
        name, o, w, h, mips, fmt, dat, size = t
        raw = d[dat:dat + size]
        if name.startswith(("flw_", "int_flw_")) and flower_tex is not None:
            assert len(flower_tex) == size
            raw = flower_tex
        elif name.startswith("int_stm_") and base_tex is not None:
            assert len(base_tex) == size
            raw = base_tex
        aim(rel(d, o + 0x38) + 0xc, place(raw))
    while (imag_at + len(body)) % 0x80: body.extend(b"\0")
    struct.pack_into("<I", body, 4, len(body))
    struct.pack_into("<I", out, data + 4, imag_at - data)
    out += body
    struct.pack_into("<I", out, 0xc, len(out))
    return bytes(out)

def flowers(code, names):
    """-> [(item name, model name)] in item id order"""
    out = []
    for i in range(FLOWERS):
        idx = FIRST_FLOWER - 0x2000 + i
        out.append((names[idx], bi.model_name(code, idx)))
    return out

def flower_tex(d):
    t = next(x for x in cgfx.textures(d) if x[0].startswith(("flw_", "int_flw_")))
    return d[t[6]:t[6] + t[7]]

def main():
    import msbt
    code = open(f"{ROOT}/work/code.bin", "rb").read()
    lab, txt, _ = msbt.parse(msbt.split_umsbt(open(f"{ROOT}/work/romfs/Script/Str/STR_Item_name.umsbt", "rb").read())[0])
    names = [msbt.render(t).split(">")[-1] for t in txt]
    fl = flowers(code, names)
    if os.path.isdir(OUT):
        for f in os.listdir(OUT):
            if f.startswith("pot_"): shutil.rmtree(f"{OUT}/{f}")
    total = 0
    seen = set()
    for p, (pname, words, model, place) in enumerate(PLANTERS):
        short = pname.replace(" ", "")
        for f, (fname, fmodel) in enumerate(fl):
            fd = load(fmodel)
            flower = part(fd, "m_flower")
            if model.startswith("flw_"):
                t = load(model)
                base = part(t, "df_m")
                lo, hi = part(t, "m_flower").box()
                own = place is None or fmodel[:8] == model[:8]         # a flower in its own species' planter stands as stock
                lowest, width = (lo[1], max(hi[0] - lo[0], hi[2] - lo[2]) * 1.05) if own else place
                k, move = fit(flower, lowest, width, *(((lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2) if own else (0.0, 0.0)))
                m = build(t, base, flower, flower_tex(fd), None, k, move)
            else:
                t = load(POT_TEMPLATE)
                pot = load(model)
                base = shapes(pot)[0]
                k, move = fit(flower, place[0], place[1])
                m = build(t, base, flower, flower_tex(fd), texture_data(pot)[0], k, move)
            folder = f"pot_{short}_{fmodel[4:]}"
            os.makedirs(f"{OUT}/{folder}", exist_ok=True)
            open(f"{OUT}/{folder}/model.bcres", "wb").write(m)
            item = dict(id=FIRST_SLOT + p * FLOWERS + f, name=item_name(fname, words), price=PRICE, type="plain",
                        size="1x1", shop=False, gifts=False, chance=0)
            assert item["name"] not in seen, item["name"]
            seen.add(item["name"])
            json.dump(item, open(f"{OUT}/{folder}/item.json", "w"), indent=1)
            total += len(m)
    print(f"{len(PLANTERS) * len(fl)} potted flowers, {total / 1e6:.1f} MB; ids {0x372A + FIRST_SLOT:#x}..")

if __name__ == "__main__":
    main()
