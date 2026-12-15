"""Custom furniture: the files the mod ships so the blob can add pieces found at boot (blob/items.c).

Custom item IDs come after the game's last item (0x372A): slot n (the piece's json "id", 1..NSLOT) is item
0x372A + n, up to 0x3FFF (the 0x4000 bit means something else to the game). tools/build_mod.py raises the
game's item count to ITEM_COUNT and sends the per-item data accessors, the item names and the per-item save
bit lists to the blob. This script writes:
  blob/custom_items.h                   counts, the template table (json "type" + "size" -> stock item)
  romfs Item/Model/Custom/test_box/     the example piece (item.json + model.bcres: the stock wooden box,
                                        recoloured)
The save's per-item bit lists (catalog etc.) are 0xBA words = 5952 bits: items below that use them as the game
does; the rest live in the blob's shadow lists, saved as vins_furniture.dat next to the save (blob/items.c).
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import cgfx
ROOT = r"C:/Projects/acnl-outdoor-furniture"
STOCK_COUNT = 0x172B
ITEM_COUNT = 0x2000                      # item IDs 0x2000..0x3FFF
NATIVE_COUNT = 0xBA * 32                 # indexes the save's own bit lists hold
FIRST_ID = 0x2000 + STOCK_COUNT          # 0x372B = slot 1
NSLOT = ITEM_COUNT - STOCK_COUNT         # 2261
NAME_MAX = 32                            # characters of a custom name
NAME_PATH = 48                           # "Custom/<folder>/model" (folder up to 32 characters)
SHADOW_FIELDS = 32                       # save bit lists the shadow can mirror
DUMMY = 0x2C7A                           # wooden box: stands in for a piece that is no longer installed

# json "type" -> stock template per footprint (Item.bin +0x17 low nibble: 0 = 1x1, 1 = 2x1, 2 = 2x2) and placement
# (0 floor, 1 wall: Item.bin +0x19 high nibble 4/5 and ItemIndoor byte 2 = 0x19, 2 on tables: ItemIndoor byte 2 =
# 0x08). All plain int_ models (no remake textures); the profile at Item.bin +8 gives the behaviour.
TEMPLATES = [
    ("plain", 0, 0, 0x2C7A), ("plain", 1, 0, 0x2A8B), ("plain", 2, 0, 0x2A73),    # wooden box, Pave bookshelf, snowman table
    ("table", 0, 0, 0x2A7F), ("table", 1, 0, 0x2AC0), ("table", 2, 0, 0x2A73),    # mush end table, princess table, snowman table
    ("chair", 0, 0, 0x2A7C), ("chair", 1, 0, 0x2AC9),                             # mush chair, Gracie bench
    ("sofa", 0, 0, 0x2A71), ("sofa", 1, 0, 0x2A72),                               # snowman chair, snowman sofa
    ("bed", 1, 0, 0x2A79), ("bed", 2, 0, 0x2A8F),                                 # mush bed, egg bed
    ("dresser", 0, 0, 0x2C6D), ("dresser", 1, 0, 0x2A6F),                         # storage case, snowman dresser
    ("wardrobe", 0, 0, 0x2A70),                                                   # snowman wardrobe
    ("lamp", 0, 0, 0x2A77),                                                       # snowman lamp
    ("clock", 0, 0, 0x2C52),                                                      # kitschy clock
    ("plain", 0, 1, 0x2D6E), ("lamp", 0, 1, 0x2A81), ("clock", 0, 1, 0x2A8E),    # wall: blue certificate, mush wall lamp, Pave clock
    ("plain", 0, 2, 0x2B44), ("lamp", 0, 2, 0x2C7F), ("clock", 0, 2, 0x2D89),    # on tables: florence flask, table lamp, snail clock
]
COLORS = ["yellow", "red", "orange", "green", "blue", "white", "black", "purple", "brown", "pink", "gray",
          "colorful", "aqua", "beige"]                                  # STR_Color; Item.bin +0x18 nibbles = index + 1
STYLES = ["", "sporty", "cute", "exotic", "robot", "school", "regal", "spooky", "modern", "western", "rustic"]
                                                                        # Item.bin +0x15 low nibble (HHA style groups)
PERSONALITIES = ["lazy", "jock", "peppy", "smug", "normal", "cranky", "snooty", "sisterly"]   # table 0x881168 order

EXAMPLES = [
    dict(folder="test_box", template_model=DUMMY, recolor="swap_rb",
         json={"id": 1, "name": "test box", "price": 1200, "type": "plain", "size": "1x1",
               "shop": True, "gifts": True, "chance": 10}),
]

def model_name(code, idx):
    p = struct.unpack_from("<I", code, 0x871ac4 + 4 * idx - 0x100000)[0]
    return code[p - 0x100000:code.index(b"\0", p - 0x100000)].decode()

def rename_cgfx(d, old, new):
    """Rename the single model and texture of a stock item model (one shared string)."""
    d = bytearray(d)
    assert len(new) <= len(old) and d.count(old.encode() + b"\0") == 1
    o = d.index(old.encode() + b"\0")
    d[o:o + len(old) + 1] = new.encode().ljust(len(old) + 1, b"\0")
    # one-entry patricia dictionaries: the entry's reference bit is the name's highest set bit, counting
    # bytes from the start of the string: 8 * (len - 1) + top bit of the last character
    # (the bit of the name's LAST character: all 2262 one-entry dictionaries of the game's own files have it so.
    # 2026-11-28: the first character's was used; the two differ for a name that ends in a digit or '-', and the
    # game then did not find the texture by name: the piece drew black)
    ref = 8 * (len(new.encode()) - 1) + new.encode()[-1].bit_length() - 1
    data = struct.unpack_from("<H", d, 6)[0]
    for k in (0, 1):
        p = cgfx.rel(d, data + 12 + 8 * k)
        assert struct.unpack_from("<I", d, p + 8)[0] == 1
        if cgfx.cstr(d, cgfx.rel(d, p + 0x24)) == new:      # a texture with a name of its own keeps its entry: a wrong bit
            struct.pack_into("<I", d, p + 0x1c, ref)        # here and the game cannot find it, and the piece draws black
    return bytes(d)

def swap_rb(d):
    """ETC1 / ETC1A4 textures: swap the red and blue colour fields of every block (bytes 7 and 5 of each
    little-endian 64-bit colour block hold R and B with the same layout in both ETC1 modes)."""
    d = bytearray(d)
    for name, o, w, h, mips, fmt, dat, size in cgfx.textures(d):
        assert fmt in (12, 13), fmt
        step = 16 if fmt == 13 else 8; c = 8 if fmt == 13 else 0
        for b in range(dat, dat + size, step):
            d[b + c + 7], d[b + c + 5] = d[b + c + 5], d[b + c + 7]
    return bytes(d)

def main():
    code = open(f"{ROOT}/work/code.bin", "rb").read()
    ib = open(f"{ROOT}/work/romfs/Item/Param/Item.bin", "rb").read()
    ii = open(f"{ROOT}/work/romfs/Item/Param/ItemIndoor.bin", "rb").read()
    for t, size, place, tid in TEMPLATES:                   # the table must match the game's data
        r = ib[(tid - 0x2000) * 30:(tid - 0x2000 + 1) * 30]
        assert r[10] == 5 and (r[0x17] & 0xf) == size and r[0x17] >> 4 == 0, (t, size, hex(tid))
        assert place == 0 or ii[(tid - 0x2000) * 5 + 2] == {1: 0x19, 2: 0x08}[place], (t, hex(tid))
        assert place != 1 or r[0x19] >> 4 in (4, 5), hex(tid)
    import msbt
    lab, txt, _ = msbt.parse(msbt.split_umsbt(open(f"{ROOT}/work/rx/romfs/Script/Str/STR_Item_series.umsbt", "rb").read())[0])
    series = [msbt.render(t).split(">")[-1].lower() for t in txt]
    series = ["".join(c if c < "\x80" else "e" for c in n) for n in series]    # pave, cafe
    out = f"{ROOT}/mod/romfs"
    for stale in ("Item/Param/Item.bin", "Item/Param/ItemIndoor.bin", "Item/Model/vins_test.bcres",
                  "Script/Str/STR_Item_name.umsbt"):              # earlier prototypes (names now come from the blob)
        if os.path.exists(f"{out}/{stale}"): os.remove(f"{out}/{stale}")
    for ex in EXAMPLES:
        folder = f"{out}/Item/Model/Custom/{ex['folder']}"
        os.makedirs(folder, exist_ok=True)
        tm = model_name(code, ex["template_model"] - 0x2000)
        d = open(f"{ROOT}/work/romfs/Item/Model/{tm}.bcres", "rb").read()
        d = rename_cgfx(d, tm, ex["folder"])
        if ex.get("recolor") == "swap_rb": d = swap_rb(d)
        open(f"{folder}/model.bcres", "wb").write(d)
        open(f"{folder}/item.json", "w", newline="\n").write(json.dumps(ex["json"], indent=2) + "\n")
    with open(f"{ROOT}/blob/custom_items.h", "w") as h:
        h.write("/* generated by tools/build_items.py */\n")
        h.write(f"#define STOCK_COUNT 0x{STOCK_COUNT:x}\n#define ITEM_COUNT 0x{ITEM_COUNT:x}\n")
        h.write(f"#define NATIVE_COUNT 0x{NATIVE_COUNT:x}\n#define SHADOW_FIELDS {SHADOW_FIELDS}\n")
        h.write(f"#define CUSTOM_FIRST 0x{FIRST_ID:x}\n#define NAME_MAX {NAME_MAX}\n#define NAME_PATH {NAME_PATH}\n")
        h.write(f"#define DUMMY_TEMPLATE 0x{DUMMY:x}\n")
        h.write("struct custom_kind_t { unsigned short first, last; unsigned int count; };\n")
        h.write("static const struct { char type[10]; unsigned char size, place; unsigned short id; } templates[] = {\n")
        for t, size, place, tid in TEMPLATES:
            h.write(f'    {{ "{t}", {size}, {place}, 0x{tid:x} }},\n')
        h.write("};\n")
        def table(name, items):
            h.write(f"static const char *const {name}[{len(items)}] = {{ " + ", ".join(f'"{x}"' for x in items) + " };\n")
        table("series_names", series)                       # Item.bin +0x0c (0x65 "other" = none)
        table("color_names", COLORS)
        table("style_names", STYLES)
        table("personality_names", PERSONALITIES)
    print(f"custom furniture: {NSLOT} slots from {FIRST_ID:#x}, {len(TEMPLATES)} templates, examples:",
          ", ".join(e["folder"] for e in EXAMPLES))

if __name__ == "__main__":
    main()
