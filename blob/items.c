/* Custom furniture, read at boot from romfs:/Item/Model/Custom/<folder>/ (item.json + model.bcres).

   Item IDs 0x372B..0x3FFF (one slot per custom piece, the json "id" 1..NSLOT) come after the game's last item.
   tools/build_mod.py raises the game's item count to ITEM_COUNT and sends these to the blob:
     c_item_rec / c_indoor_rec   the per-item data (Item/Param/Item.bin 30-byte and ItemIndoor.bin 5-byte
                                 records): a piece copies a stock template's records (json "type" + "size",
                                 or "template") with its own price and flags
     item_models                 the model-name table (stock at 0x871ac4): "Custom/<folder>/model", so the game
                                 loads Item/Model/Custom/<folder>/model.bcres
     c_item_name                 the name (the stock article tag + the json "name")
     c_bit_*                     the per-item bit lists (catalog, "got it" and the like): the save's lists hold
                                 0xBA words = NATIVE_COUNT items; past that, lists inside the save are mirrored
                                 in shadow lists keyed by their offset in the save, written to
                                 data:/vins_furniture.dat whenever the game commits its save and read back after
                                 it loads the save
     c_cat_list                  the catalog's furniture list gets the pieces the player has collected
     c_item_pick / _multipick    shops and gifts
   Slots: a piece's json "id" pins it to that slot; pieces without one are numbered automatically, and the
   folder -> slot assignment is kept in vins_furniture.dat with the save, so a piece keeps its slot when others
   are added or removed (new pieces take the lowest free slot, in folder-name order; a removed piece's slot stays
   reserved). Pieces are read at boot and numbered then; once the save (and its .dat) loads, the numbering is
   redone with the remembered assignments.
   A slot with no piece (an item saved with a piece that has since been removed) stands in as the dummy: a
   wooden box called "missing furniture" - or, for a slot the .dat remembers as clothing, a plain stock piece of
   clothing of that shape (a worn top must not turn into furniture).

   Clothing (json "type": "top", "dress" or "bottoms", with "shape"): the same machinery; the template is a regular
   stock piece of clothing of that shape (Item.bin +0x0f = 0x18 + its mesh in Outfit.bin: onpL onpH onpN shtL shtH
   shtN onpW shtH_nml pntL pntH skt), found once Item.bin is loaded; model.bcres holds the texture ("cloth" 32x128
   RGBA4 for tops and dresses, "btms" 32x64 ETC1A4 for bottoms; Player/tops_mdl, btms_mdl give the meshes).
   Hung on a wall, a top or dress becomes another item: the stock ones have TopsWall / OnePieceWall twins (kinds
   0x93 / 0x94, id + 0x1039, made by FUN_006b9858 from the kind table). A custom top or dress gets a second slot
   for its twin (assigned and remembered in the .dat like the piece's own, reg pad bit 15); the twin copies the
   template's stock twin record with the piece's colours, and has the piece's model and name. */
#include "game.h"
#include "custom_items.h"
#include "json.h"

#define NSLOT (ITEM_COUNT - STOCK_COUNT)
#define PIECE_MAX 1000                  /* custom pieces loaded at most (any of the NSLOT IDs; the table is ~0x110 each) */
#define item_index  FN(0x768da0, int, const u16 *)
#define item_id     FN(0x30b6b8, u32, const void *)                      /* item -> id */
#define file_read   FN(0x125b38, int, u32 *, const char *, void *, int)   /* (holder {heap, buf, size, owned}, path, heap, align) */
#define data_heap   FN(0x3045a8, void *, u32)
#define indoor_mgr  FN(0x5b3ec4, u8 *, void)
#define rand_n      FN(0x2ff6f4, int, int)                                /* 0 .. n-1 */
#define item_set    FN(0x2fcbb0, void, u32 *, u32)                        /* (item, id): a plain item */
#define item_copy   FN(0x2fc8e8, void, u32 *, const u32 *)
#define save_write  FN(0x1b8e44, int, const char *, int, const void *, u32, int)   /* data:<path>, offset, buf, size */
#define save_read   FN(0x1b8b74, int, const char *, int, void *, u32)
#define msg_text    FN(0x75be20, int, void *, u32 *, const char *, int)   /* (msgmgr, WordRes {vt, text, len}, file, idx) */
#define ITEM_BIN    (*(u8 *volatile *)(0xa1838c + 4))
#define FDMGR       (*(u8 *volatile *)0x9752e0)
#define SAVE_BUF    (*(u8 *volatile *)0x95bf74)
#define SAVE_SIZE   0x89b00
#define DAT_PATH    "/vins_furniture.dat"

const char *item_models[ITEM_COUNT];
struct custom_kind_t custom_kind = { CUSTOM_FIRST, CUSTOM_FIRST, 0 };   /* debug storage list: count = pieces found */
static u16 slot_list[ITEM_COUNT - STOCK_COUNT];                         /* their slots, in order */
#define NONE 0xFFFF

struct piece {
    u8 used, rec_ok, shop, gifts;
    u8 shop_chance, gift_chance;    /* percent of a furniture pick it takes (json "shop_chance" / "gift_chance", default "chance") */
    u8 catalog, text_ok;            /* json "catalog"; name text built */
    u8 sellable, article;           /* json "sellable"; json "article" code (0 none, 1 a, 2 an, 3 the, 4 some), 0xff = automatic */
    u8 series, colors, style, pers; /* Item.bin +0x0c, +0x18, +0x15 low nibble; json "gift_personalities" mask (0 = all) */
    u8 season[4];                   /* json "season": from month, day, to month, day (0 = all year) */
    s32 sell_price;                 /* json "sell_price", -1 = price / 4 as the game does */
    s16 table_h;                    /* json "table_height" (tiles) in game units (ItemIndoor byte 3), -1 = the template's */
    u8 indoor[5];                   /* ItemIndoor record handed to the game when table_h is set */
    u16 tmpl;                       /* template item id */
    u8 kind;                        /* json "kind": Item.bin +0x11 over the template's, 0 = the template's */
    u16 pinned, slot;               /* json "id" (0 = automatic); the slot it has (0-based) or NONE */
    s32 price;                      /* -1: the template's */
    char path[NAME_PATH];           /* "Custom/<folder>/model" */
    u16 name[NAME_MAX + 1];
    u16 text[8 + NAME_MAX + 1];     /* what the game shows: the article tag + the name */
    u8 rec[30];
    u8 cloth, shape, gender;        /* clothing: Item.bin kind (6 top, 7 dress, 9 bottoms; 0 furniture), +0x0f, +0x1a */
    u8 wrec_ok;                     /* wrec built */
    u16 wall;                       /* tops and dresses: the wall twin's slot, or NONE */
    u8 wrec[30];                    /* the twin's Item.bin record */
};
static struct piece pieces[PIECE_MAX];   /* the pieces found (npieces of them) */
static struct piece missing_piece;  /* every slot without a piece */
static struct piece missing_cloth[11];   /* ... remembered as clothing: by shape (0x18 + i) */
static u8 slot_shape[NSLOT];        /* the .dat's clothing shape per slot (0: furniture or unknown) */
static u8 slot_wall[NSLOT];         /* the slot holds a wall twin (of the piece by_slot gives, or a missing one) */
#define WALL_OFS (0x34ce - 0x2495)  /* stock clothing -> its wall twin (both kinds) */
#define REG_WALL 0x8000             /* .dat reg pad: the entry is the folder's wall twin */
static u16 by_slot[NSLOT];          /* slot -> index in pieces[], or NONE */
static int npieces;
static u16 order[PIECE_MAX];        /* pieces[] indexes in folder-name order */
int custom_found, custom_bad;       /* pieces loaded / folders skipped (bad json, duplicate or out-of-range id) */
static struct piece *at_slot(int slot) {
    if (slot < 0 || slot >= NSLOT) return &missing_piece;
    if (by_slot[slot] != NONE) return &pieces[by_slot[slot]];
    u8 sh = slot_shape[slot];
    return sh >= 0x18 && sh <= 0x22 ? &missing_cloth[sh - 0x18] : &missing_piece;
}
/* clothing: the Item.bin kind of a shape, and a regular stock piece of it (+0x0d 10: the shops' everyday stock) */
static int shape_kind(int sh) { return sh >= 0x20 ? 9 : (sh <= 0x1a || sh == 0x1e) ? 7 : 6; }
static u16 cloth_tmpl[11];
static u16 cloth_template(int sh) {
    if (sh < 0x18 || sh > 0x22) return 0;
    if (cloth_tmpl[sh - 0x18]) return cloth_tmpl[sh - 0x18];
    u8 *base = ITEM_BIN;
    if (!base) return 0;
    int kind = shape_kind(sh);
    for (int pass = 0; pass < 2; pass++)
        for (int i = 0x2495 - 0x2000; i <= 0x2776 - 0x2000; i++) {
            const u8 *r = base + i * 30;
            if (r[0xa] == kind && r[0xf] == sh && (pass || r[0xd] == 10)) return cloth_tmpl[sh - 0x18] = (u16)(0x2000 + i);
        }
    return 0;
}

/* ---- tiny json reader: flat objects, "key": "string" | number | true | false ------------------------------ */
const char *jfind(const char *j, const char *key) {
    for (const char *p = j; *p; p++) {
        if (*p != '"') continue;
        const char *k = key, *q = p + 1;
        while (*k && *q == *k) { k++; q++; }
        if (*k || *q != '"') continue;
        q++;
        while (*q == ' ' || *q == '\t' || *q == '\r' || *q == '\n') q++;
        if (*q != ':') continue;
        q++;
        while (*q == ' ' || *q == '\t' || *q == '\r' || *q == '\n') q++;
        return q;
    }
    return 0;
}
int jint(const char *j, const char *key, int def) {
    const char *p = jfind(j, key);
    if (!p) return def;
    int neg = 0, v = 0, base = 10, any = 0;
    if (*p == '"') p++;                                  /* "0x2c7a" as a string is fine too */
    if (*p == '-') { neg = 1; p++; }
    if (p[0] == '0' && (p[1] == 'x' || p[1] == 'X')) { base = 16; p += 2; }
    for (;; p++) {
        int d;
        if (*p >= '0' && *p <= '9') d = *p - '0';
        else if (base == 16 && *p >= 'a' && *p <= 'f') d = *p - 'a' + 10;
        else if (base == 16 && *p >= 'A' && *p <= 'F') d = *p - 'A' + 10;
        else break;
        v = v * base + d; any = 1;
    }
    return any ? (neg ? -v : v) : def;
}
int jbool(const char *j, const char *key, int def) {    /* true / false / 0 / 1 */
    const char *p = jfind(j, key);
    if (!p) return def;
    if (*p == 't') return 1;
    if (*p == 'f') return 0;
    return jint(j, key, def) != 0;
}
/* string value -> UTF-16 (from UTF-8), at most max chars; returns the length or -1 */
int jstr16(const char *j, const char *key, u16 *out, int max) {
    const u8 *p = (const u8 *)jfind(j, key);
    if (!p || *p != '"') return -1;
    p++;
    int n = 0;
    while (*p && *p != '"' && n < max) {
        u32 c = *p++;
        if (c == '\\' && *p) c = *p++;
        else if (c >= 0xE0 && p[0] && p[1]) { c = ((c & 0x0F) << 12) | ((p[0] & 0x3F) << 6) | (p[1] & 0x3F); p += 2; }
        else if (c >= 0xC0 && p[0]) { c = ((c & 0x1F) << 6) | (p[0] & 0x3F); p++; }
        out[n++] = (u16)c;
    }
    out[n] = 0;
    return n;
}
int jis(const char *j, const char *key, const char *val) {
    const char *p = jfind(j, key);
    if (!p || *p != '"') return 0;
    p++;
    while (*val && *p == *val) { p++; val++; }
    return !*val && *p == '"';
}
static int clamp100(int v) { return v < 0 ? 0 : v > 100 ? 100 : v; }
/* "key": a decimal number (0.75) -> round(value * scale), or def */
static int jfixed(const char *j, const char *key, int scale, int def) {
    const char *p = jfind(j, key);
    if (!p) return def;
    if (*p == '"') p++;
    int neg = 0, whole = 0, frac = 0, fd = 1, any = 0;
    if (*p == '-') { neg = 1; p++; }
    while (*p >= '0' && *p <= '9') { whole = whole * 10 + *p++ - '0'; any = 1; }
    if (*p == '.') for (p++; *p >= '0' && *p <= '9' && fd < 100000; p++) { frac = frac * 10 + *p - '0'; fd *= 10; any = 1; }
    if (!any) return def;
    int v = whole * scale + (frac * scale + fd / 2) / fd;
    return neg ? -v : v;
}
/* comments outside strings: from // to the end of the line, and block comments (item.json may explain itself) */
void jstrip(char *t) {
    char *o = t; int str = 0;
    while (*t) {
        if (str) {
            if (*t == '\\' && t[1]) { *o++ = *t++; *o++ = *t++; continue; }
            if (*t == '"') str = 0;
            *o++ = *t++;
        } else if (t[0] == '/' && t[1] == '/') {
            while (*t && *t != '\n') t++;
        } else if (t[0] == '/' && t[1] == '*') {
            t += 2;
            while (*t && !(t[0] == '*' && t[1] == '/')) t++;
            if (*t) t += 2;
        } else {
            if (*t == '"') str = 1;
            *o++ = *t++;
        }
    }
    *o = 0;
}
static int lower(int c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }
/* the string at p (pointing at its opening quote) equals s, ignoring case */
int streq(const char *p, const char *s) {
    if (*p != '"') return 0;
    p++;
    while (*s && lower((u8)*p) == lower((u8)*s)) { p++; s++; }
    return !*s && *p == '"';
}
/* index of the string at p in names[n], or -1 */
int name_index(const char *p, const char *const *names, int n) {
    for (int i = 0; i < n; i++)
        if (names[i][0] && streq(p, names[i])) return i;
    return -1;
}
/* "key": "name" or ["name", ...] -> calls back with each string (pointing at its quote); returns the count */
int jlist(const char *j, const char *key, void (*each)(const char *, void *), void *ctx) {
    const char *p = jfind(j, key);
    if (!p) return 0;
    if (*p == '"') { each(p, ctx); return 1; }
    if (*p != '[') return 0;
    int n = 0;
    for (p++; *p && *p != ']'; p++) {
        if (*p != '"') continue;
        each(p, ctx); n++;
        for (p++; *p && *p != '"'; p++) if (*p == '\\' && p[1]) p++;
        if (!*p) break;
    }
    return n;
}
static void add_color(const char *p, void *ctx) {
    u8 *c = ctx;
    int k = name_index(p, color_names, sizeof color_names / sizeof *color_names);
    if (k < 0) return;
    if (!(*c & 0xf0)) *c |= (k + 1) << 4;
    else if (!(*c & 0x0f)) *c |= k + 1;
}
static void add_pers(const char *p, void *ctx) {
    u8 *m = ctx;
    int k = name_index(p, personality_names, 8);
    if (k < 0 && streq(p, "uchi")) k = 7;
    if (k >= 0) *m |= 1 << k;
}
/* "MM-DD" at p (a quoted string) -> month, day; 0 when malformed */
int month_day(const char *p, u8 *md) {
    if (!p || *p != '"') return 0;
    int m = 0, d = 0;
    p++;
    while (*p >= '0' && *p <= '9') m = m * 10 + *p++ - '0';
    if (*p++ != '-') return 0;
    while (*p >= '0' && *p <= '9') d = d * 10 + *p++ - '0';
    if (m < 1 || m > 12 || d < 1 || d > 31) return 0;
    md[0] = m; md[1] = d;
    return 1;
}

/* ---- romfs folder listing through the game's file device ------------------------------------------- */
struct sstr { u32 vt; char *p; int cap; char buf[NAME_PATH + 32]; };      /* sead::FixedSafeString */
static void sstr_set(struct sstr *s, const char *a, const char *b, const char *c) {
    s->vt = 0x904950; s->p = s->buf; s->cap = sizeof s->buf;
    int n = 0;
    for (const char *q = a; q && *q && n < s->cap - 1; q++) s->buf[n++] = *q;
    for (const char *q = b; q && *q && n < s->cap - 1; q++) s->buf[n++] = *q;
    for (const char *q = c; q && *q && n < s->cap - 1; q++) s->buf[n++] = *q;
    s->buf[n] = 0;
}
struct dent { u32 vt; char *name; int cap; char buf[256]; u8 is_dir; u8 pad[3]; };   /* sead::DirectoryEntry, 0x110 */

static u8 *rom_device(void) {
    u8 *mgr = FDMGR;
    if (!mgr) return 0;
    u8 *dev = *(u8 **)(mgr + 0x1c);                  /* default device */
    if (dev && *(u32 *)dev == 0x904734) dev = *(u8 **)(dev + 0x50);   /* sead::MainFileDevice -> its device */
    if (!dev || *(u32 *)dev != 0x90431c) return 0;   /* sead::CtrFileDevice */
    return dev;
}

static void *heap;
static char *read_text(const char *path, u32 *holder) {      /* whole file */
    for (int i = 0; i < 4; i++) holder[i] = 0;
    if (!file_read(holder, path, heap, 0x20) || !holder[1]) return 0;
    return (char *)holder[1];
}
static void free_file(u32 *holder) {
    if (holder[0] && holder[1]) FN(((u32 *)*(u32 *)holder[0])[0x1c / 4], void, void *, void *)((void *)holder[0], (void *)holder[1]);
}

static u16 pick_template(const char *j) {
    int t = jint(j, "template", 0);
    if (t >= 0x29DF && t <= 0x30CB) return (u16)t;
    int size = jis(j, "size", "2x2") ? 2 : (jis(j, "size", "1x2") || jis(j, "size", "2x1")) ? 1 : 0;
    int place = jbool(j, "wall", 0) ? 1 : jbool(j, "on_table", 0) ? 2 : 0;
    if (place) size = 0;                                    /* wall and table-top pieces are 1x1 */
    const int nt = sizeof templates / sizeof templates[0];
    for (int pass = 0; pass < 2; pass++) {
        for (int k = 0; k < nt; k++)                        /* the type at this size and placement */
            if (templates[k].size == size && templates[k].place == place && jis(j, "type", templates[k].type))
                return templates[k].id;
        for (int k = 0; k < nt; k++)                        /* that type has none: plain at this size and placement */
            if (templates[k].size == size && templates[k].place == place && templates[k].type[0] == 'p')
                return templates[k].id;
        place = 0;                                          /* nothing for this placement: on the floor */
    }
    return DUMMY_TEMPLATE;
}

static int got_model;
static void find_model(const char *name, int is_dir) {
    const char *m = "model.bcres"; int i = 0;
    while (m[i] && name[i] == m[i]) i++;
    if (!is_dir && !m[i] && !name[i]) got_model = 1;
}

char json_scratch[12288];        /* the json loaders' copy (here and villagers.c): at boot, one file at a time, nothing keeps
                                    pointers into it. 12 KB (was 16; the largest file is 4.9 KB): the blob region was
                                    full, 2026-11-09 */
static void load_piece(const char *folder) {
    struct sstr p; u32 h[4];
    int fl = 0;
    while (folder[fl] && fl <= 32) fl++;
    if (fl > 32) { custom_bad++; return; }                  /* folder names: up to 32 characters */
    sstr_set(&p, "Item/Model/Custom/", folder, 0);
    got_model = 0; rom_list(p.buf, find_model, 64);
    if (!got_model) { custom_bad++; return; }               /* no model.bcres: the game would load a missing file */
    sstr_set(&p, "Item/Model/Custom/", folder, "/item.json");
    char *j = read_text(p.buf, h);
    if (!j) { custom_bad++; return; }
    char *text = json_scratch;                              /* a copy, NUL-terminated */
    u32 n = h[2] < sizeof json_scratch - 1 ? h[2] : sizeof json_scratch - 1;
    for (u32 i = 0; i < n; i++) text[i] = j[i];
    text[n] = 0;
    free_file(h);
    jstrip(text);
    int id = jint(text, "id", 0);
    if (id < 0 || id > NSLOT || npieces >= PIECE_MAX) { custom_bad++; return; }
    struct piece *c = &pieces[npieces];
    for (u32 i = 0; i < sizeof *c / 4; i++) ((u32 *)c)[i] = 0;
    if (jstr16(text, "name", c->name, NAME_MAX) <= 0) { custom_bad++; return; }
    c->pinned = id;
    c->tmpl = pick_template(text);
    int ck = jis(text, "type", "top") ? 6 : jis(text, "type", "dress") ? 7 : jis(text, "type", "bottoms") ? 9 : 0;
    if (ck) {                                               /* clothing: the template comes with Item.bin (c_item_rec) */
        static const char *const sh_tops[3] = { "short", "long", "sleeveless" }, *const sh_btms[3] = { "pants", "shorts", "skirt" };
        static const u8 tops[3] = { 0x1c, 0x1b, 0x1d }, dress[3] = { 0x19, 0x18, 0x1a }, btms[3] = { 0x20, 0x21, 0x22 };
        const char *sv = jfind(text, "shape");
        int k = sv ? name_index(sv, ck == 9 ? sh_btms : sh_tops, 3) : -1;
        if (k < 0) k = 0;
        c->cloth = (u8)ck; c->shape = ck == 6 ? tops[k] : ck == 7 ? dress[k] : btms[k];
        c->tmpl = 0;
        static const char *const genders[3] = { "female", "male", "both" };
        const char *g = jfind(text, "gender");
        int gk = g ? name_index(g, genders, 3) : -1;
        c->gender = gk >= 0 ? (u8)gk : 2;
    }
    c->price = jint(text, "price", -1);
    c->kind = jint(text, "kind", 0);
    c->shop = jbool(text, "shop", 1);
    c->gifts = jbool(text, "gifts", 1);
    int ch = clamp100(jint(text, "chance", 10));
    c->shop_chance = clamp100(jint(text, "shop_chance", ch));
    c->gift_chance = clamp100(jint(text, "gift_chance", ch));
    c->catalog = jbool(text, "catalog", 1);
    c->sellable = jbool(text, "sellable", 1);
    int th = jfixed(text, "table_height", 32, -1);          /* tiles -> game units (a tile is 32) */
    c->table_h = th < 0 ? -1 : th > 255 ? 255 : th;
    c->sell_price = jint(text, "sell_price", -1);
    static const char *const articles[5] = { "", "a", "an", "the", "some" };
    const char *a = jfind(text, "article");
    int ak = a ? name_index(a, articles, 5) : -1;
    c->article = a && (streq(a, "none") || streq(a, "")) ? 0 : ak > 0 ? ak : 0xff;
    const char *sr = jfind(text, "series");
    int sk = sr ? name_index(sr, series_names, sizeof series_names / sizeof *series_names) : -1;
    c->series = sk >= 0 ? sk : 0x65;                        /* 0x65 "other": no series */
    jlist(text, "colors", add_color, &c->colors);
    const char *st = jfind(text, "style");
    int tk = st ? name_index(st, style_names, sizeof style_names / sizeof *style_names) : -1;
    c->style = tk > 0 ? tk : 0;
    jlist(text, "gift_personalities", add_pers, &c->pers);
    const char *se = jfind(text, "season");
    if (se && *se == '{' && !(month_day(jfind(se, "from"), &c->season[0]) && month_day(jfind(se, "to"), &c->season[2])))
        c->season[0] = 0;
    struct sstr m; sstr_set(&m, "Custom/", folder, "/model");
    for (int i = 0; i < NAME_PATH; i++) c->path[i] = i < NAME_PATH - 1 ? m.buf[i] : 0;
    c->used = 1;
    c->slot = NONE;
    npieces++;
    custom_found++;
}

/* Calls each(name, is_dir) for the entries of a romfs folder (not "." ones); 0 when there is no such folder. */
int rom_list(const char *path, void (*each)(const char *, int), int max) {
    u8 *dev = rom_device();
    if (!dev) return 0;
    u32 *vt = *(u32 **)dev;
    u32 handle[16];
    for (int i = 0; i < 16; i++) handle[i] = 0;
    struct sstr dir; sstr_set(&dir, path, 0, 0);
    if (!FN(vt[0x58 / 4], void *, void *, void *, void *)(dev, handle, &dir)) return 0;
    struct dent e;
    for (int guard = 0; guard < max; guard++) {
        u32 got = 0;
        e.vt = 0x904950; e.name = e.buf; e.cap = sizeof e.buf; e.buf[0] = 0; e.is_dir = 0;
        if (!FN(vt[0x60 / 4], int, void *, u32 *, void *, void *, u32)(dev, &got, handle, &e, 1) || !got) break;
        if (e.buf[0] && e.buf[0] != '.') each(e.buf, e.is_dir);
    }
    FN(vt[0x5c / 4], int, void *, void *)(dev, handle);
    return 1;
}
static void each_piece(const char *name, int is_dir) { if (is_dir) load_piece(name); }
static void scan(void) { rom_list("Item/Model/Custom", each_piece, PIECE_MAX + 64); }

/* Whole romfs file into the shared data heap: -> its bytes (size in holder[2]); free with rom_free(holder). */
void *rom_read(const char *path, u32 *holder) { return read_text(path, holder); }
void rom_free(u32 *holder) { free_file(holder); }

/* folder of a piece: path "Custom/<folder>/model" */
static int folder_cmp(const struct piece *c, const char *f) {   /* 0 when c's folder is f (f up to 32 chars) */
    const char *p = c->path + 7;
    int i = 0;
    for (; i < 32 && f[i]; i++)
        if (p[i] != f[i]) return 1;
    return !(p[i] == '/' && (i == 32 || !f[i]));
}
static int folder_lt(const struct piece *a, const struct piece *b) {
    const char *p = a->path + 7, *q = b->path + 7;
    while (*p == *q && *p != '/') { p++; q++; }
    if (*p == '/') return *q != '/';
    if (*q == '/') return 0;
    return (u8)*p < (u8)*q;
}

static void assign(void);
void items_init(void) {
    const char *const *stock = (const char *const *)0x871ac4;
    for (int i = 0; i < STOCK_COUNT; i++) item_models[i] = stock[i];
    missing_piece.tmpl = DUMMY_TEMPLATE;
    heap = data_heap(*(u32 *)0x975338);
    scan();
    for (int i = 0; i < npieces; i++) order[i] = i;        /* folder-name order (insertion sort of indexes) */
    for (int i = 1; i < npieces; i++) {
        u16 v = order[i]; int j = i;
        for (; j > 0 && folder_lt(&pieces[v], &pieces[order[j - 1]]); j--) order[j] = order[j - 1];
        order[j] = v;
    }
    assign();
}
/* the item ID of the custom piece in folder f (up to 32 chars), or 0 (none loaded, or no slot yet) */
u32 custom_item_of(const char *f) {
    for (int i = 0; i < npieces; i++)
        if (pieces[i].used && !folder_cmp(&pieces[i], f) && pieces[i].slot != NONE) return CUSTOM_FIRST + pieces[i].slot;
    return 0;
}
int custom_id_at(u32 k) {                                    /* the debug storage list: k-th piece's id, */
    return k < custom_kind.count ? CUSTOM_FIRST + slot_list[k] : -(int)custom_kind.count;   /* or -(count) */
}

/* ---- the game's per-item data accessors ------------------------------------------------------------ */
static const u8 *piece_rec(struct piece *c, u8 *base);
const u8 *c_item_rec(const u16 *id) {
    int idx = item_index(id);
    u8 *base = ITEM_BIN;
    if (idx < 0 || !base) return 0;
    if (idx < STOCK_COUNT) return base + idx * 30;
    struct piece *c = at_slot(idx - STOCK_COUNT);
    if (!slot_wall[idx - STOCK_COUNT] || (c->cloth != 6 && c->cloth != 7)) return piece_rec(c, base);
    if (!c->wrec_ok) {                                      /* a wall twin: the template's stock twin */
        const u8 *pr = piece_rec(c, base);
        if (!c->rec_ok || !c->tmpl) return base + (0x34ce - 0x2000) * 30;
        const u8 *r = base + (c->tmpl + WALL_OFS - 0x2000) * 30;
        for (int i = 0; i < 30; i++) c->wrec[i] = r[i];
        c->wrec[0x18] = pr[0x18];                           /* with the piece's colours */
        c->wrec_ok = 1;
    }
    return c->wrec;
}
static const u8 *piece_rec(struct piece *c, u8 *base) {
    if (!c->rec_ok) {
        if (c->shape && !c->tmpl) { c->tmpl = cloth_template(c->shape); if (!c->tmpl) return base + (0x2493 - 0x2000) * 30; }
        u16 t = c->tmpl ? c->tmpl : DUMMY_TEMPLATE;          /* (Item.bin not read yet: the default shirt for now) */
        const u8 *r = base + (t - 0x2000) * 30;
        for (int i = 0; i < 30; i++) c->rec[i] = r[i];
        if (c->used && c->kind) c->rec[0x11] = c->kind;
        if (c->used && c->price >= 0) { c->rec[2] = c->price & 0xff; c->rec[3] = (c->price >> 8) & 0xff; }
        if (c->used && c->cloth) {                          /* clothing keeps the template's style and colours */
            if (c->style) c->rec[0x15] = (c->rec[0x15] & 0xf0) | c->style;   /* unless the json gives them */
            if (c->colors) c->rec[0x18] = c->colors;
            c->rec[0x1a] = c->gender;                       /* 0 girls, 1 boys, 2 both */
            if (!c->catalog) c->rec[0x1c] &= ~0x10;
            if (!c->sellable) c->rec[0x1c] |= 0x80;
        } else if (c->used) {
            c->rec[0x0c] = c->series;
            c->rec[0x0e] = 1;                               /* price multiplier */
            c->rec[0x15] = (c->rec[0x15] & 0xf0) | c->style;
            c->rec[0x18] = c->colors;
            if (!c->catalog) c->rec[0x1c] &= ~0x10;         /* not in the catalog */
            if (!c->sellable) c->rec[0x1c] |= 0x80;         /* not for sale or trade */
        }
        c->rec[6] = c->rec[7] = 0;                          /* no Cyrus remake (its index: the template's fabrics) */
        c->rec_ok = 1;
    }
    return c->rec;
}

const u8 *c_indoor_rec(const u16 *id) {
    u8 *m = indoor_mgr();
    int idx = item_index(id);
    if (!m || idx < 0) return 0;
    u8 *table = *(u8 **)(m + 0xc74);
    if (!table) return 0;
    if (idx >= STOCK_COUNT) {
        int wall = slot_wall[idx - STOCK_COUNT];
        struct piece *c = at_slot(idx - STOCK_COUNT);
        if (c->shape && !c->tmpl) c->tmpl = cloth_template(c->shape);
        idx = (c->tmpl ? c->tmpl : c->shape ? 0x2495 : DUMMY_TEMPLATE) - 0x2000;
        if (wall && (c->cloth == 6 || c->cloth == 7)) return table + (idx + WALL_OFS) * 5;   /* the stock twin's */
        if (c->used && c->table_h >= 0) {                 /* the template's record with this table's surface height */
            for (int i = 0; i < 5; i++) c->indoor[i] = table[idx * 5 + i];
            c->indoor[3] = c->table_h;
            return c->indoor;
        }
    }
    return table + idx * 5;
}

/* ---- names ----------------------------------------------------------------------------------------------- */
/* The game appends an item's name with FUN_00312a4c(msgmgr, string, "STR_Item_name", index) after checking the
   index against the file's message count (patched out for custom items, build_mod.py). Custom names: the
   stock wooden box's article tag (the loaded language's grammar data) with English "a"/"an" fixed up for the
   name, then the json name, appended as a WordRes {0x90a570, text, 0x3fffffff}. */
static const u16 missing[] = { 'm','i','s','s','i','n','g',' ','f','u','r','n','i','t','u','r','e',0 };
static const u16 *piece_text(int slot, void *mgr, const char *file) {
    struct piece *c = at_slot(slot);
    if (c->text_ok) return c->text;
    u32 r[3] = { 0x90a570, 0, 0 };
    const u16 *stock = msg_text(mgr, r, file, DUMMY_TEMPLATE - 0x2000) ? (const u16 *)r[1] : 0;
    int n = 0;
    if (stock && stock[0] == 0x0E) {                        /* tag: 0E group type size data */
        int len = 4 + (stock[3] + 1) / 2;
        if (len > 8) len = 8;
        for (; n < len; n++) c->text[n] = stock[n];
    }
    const u16 *src = c->used ? c->name : missing;
    if (n >= 5 && (c->text[4] & 0xff) == 0) {               /* English: the article code is the tag's second byte */
        u16 c0 = src[0] | 0x20;
        int art = c->used && c->article != 0xff ? c->article
                : (c0 == 'a' || c0 == 'e' || c0 == 'i' || c0 == 'o' || c0 == 'u') ? 2 : 1;
        c->text[4] = art << 8;
    }
    for (int k = 0; src[k] && k < NAME_MAX; k++) c->text[n++] = src[k];
    c->text[n] = 0;
    c->text_ok = stock != 0;
    return c->text;
}
int c_item_name(void *mgr, void *sb, const char *file, int idx) {
    if (idx < STOCK_COUNT) return FN(0x312a4c, int, void *, void *, const char *, int)(mgr, sb, file, idx);
    if (idx >= ITEM_COUNT) return 0;
    u32 ref[3] = { 0x90a570, (u32)piece_text(idx - STOCK_COUNT, mgr, file), 0x3fffffff };
    FN(((u32 *)*(u32 *)sb)[0x14 / 4], void, void *, u32 *)(sb, ref);
    return 1;
}
const u16 *custom_name(int slot) {                         /* the bare name, for the debug search */
    struct piece *c = at_slot(slot);
    return c->used ? c->name : 0;
}

/* ---- per-item bit lists past the save's own (vins_furniture.dat) -------------------------------------- */
#define SHADOW_BYTES ((ITEM_COUNT - NATIVE_COUNT + 7) / 8)
static struct {
    u32 magic, version, count, town;                         /* town: town_key() (0: any) */
    u32 native, fields, fbytes, nslot;                       /* version 3: the layout (versions 1-2 have no such */
    struct { u32 off; u8 bits[SHADOW_BYTES]; } f[SHADOW_FIELDS];   /* words: f[] follows the first 16 bytes) */
    u32 nreg, pad2;                                          /* version 2+: folder -> slot, every piece ever seen */
    struct { char folder[32]; u16 slot, pad; } reg[NSLOT];
} dat;
#define DAT_MAGIC 0x31444656                                /* 'VFD1' */
static void dat_mark(void) {
    dat.magic = DAT_MAGIC; dat.version = 3;
    dat.native = NATIVE_COUNT; dat.fields = SHADOW_FIELDS; dat.fbytes = SHADOW_BYTES; dat.nslot = NSLOT;
}
static void dat_clear(void) { u32 *p = (u32 *)&dat; for (unsigned i = 0; i < sizeof dat / 4; i++) p[i] = 0; }
/* Read vins_furniture.dat whatever its layout: -> 1, or 0 (nothing usable). Bits of a file whose item numbering
   differs (NATIVE_COUNT) mean other items and are dropped; other sizes are copied as far as both reach. */
static int dat_read(void) {
    dat_clear();
    if (save_read(DAT_PATH, 0, &dat, 16) != 1 || dat.magic != DAT_MAGIC) return 0;
    u32 ver = dat.version, cnt = dat.count, hdr = 16;
    u32 native = NATIVE_COUNT, fields = SHADOW_FIELDS, fbytes = SHADOW_BYTES;   /* versions 1-2: this build's */
    if (ver >= 3) {
        u32 lay[4];
        if (save_read(DAT_PATH, 16, lay, 16) != 1) return 0;
        native = lay[0]; fields = lay[1]; fbytes = lay[2]; hdr = 32;
        if (fields > 1024 || fbytes > 0x4000) return 0;
    }
    if (cnt > fields) return 0;
    dat.count = 0;
    if (native == NATIVE_COUNT && cnt) {
        if (fields == SHADOW_FIELDS && fbytes == SHADOW_BYTES) {
            if (save_read(DAT_PATH, hdr, dat.f, sizeof dat.f) != 1) return 0;
            dat.count = cnt;
        } else {
            u32 n = cnt < SHADOW_FIELDS ? cnt : SHADOW_FIELDS, nb = fbytes < SHADOW_BYTES ? fbytes : SHADOW_BYTES;
            for (u32 i = 0; i < n; i++) {
                u32 at = hdr + i * (4 + fbytes);
                if (save_read(DAT_PATH, at, &dat.f[i].off, 4) != 1) return 0;
                if (nb && save_read(DAT_PATH, at + 4, dat.f[i].bits, nb) != 1) return 0;
            }
            dat.count = n;
        }
    }
    if (ver >= 2) {
        u32 rg[2], at = hdr + fields * (4 + fbytes);
        if (save_read(DAT_PATH, at, rg, 8) != 1) return 0;
        u32 n = rg[0] < NSLOT ? rg[0] : NSLOT;
        if (n && save_read(DAT_PATH, at + 8, dat.reg, n * sizeof dat.reg[0]) != 1) return 0;
        dat.nreg = n;
    }
    dat_mark();
    return 1;
}

u32 shadow_full;                                             /* lists refused for want of room (read over RPC) */
static u8 *shadow(const void *bits, int create) {
    u8 *save = SAVE_BUF;
    u32 off = (u32)((const u8 *)bits - save);
    if (!save || off >= SAVE_SIZE) return 0;                /* a temporary list: as the game, no room */
    for (u32 i = 0; i < dat.count && i < SHADOW_FIELDS; i++)
        if (dat.f[i].off == off) return dat.f[i].bits;
    if (!create || dat.count >= SHADOW_FIELDS) { shadow_full++; return 0; }
    dat_mark();
    dat.f[dat.count].off = off;
    for (int k = 0; k < SHADOW_BYTES; k++) dat.f[dat.count].bits[k] = 0;
    return dat.f[dat.count++].bits;
}
static int bit_op(u32 *bits, int idx, int op) {             /* op 0 test, 1 set, 2 clear */
    if (idx < 0 || idx >= ITEM_COUNT) return 0;
    if (idx < NATIVE_COUNT) {
        u32 m = 1u << (idx & 31);
        if (op == 1) bits[idx >> 5] |= m;
        else if (op == 2) bits[idx >> 5] &= ~m;
        else return (bits[idx >> 5] & m) != 0;
        return 1;
    }
    u8 *s = shadow(bits, op == 1);
    if (!s) return 0;
    idx -= NATIVE_COUNT;
    u8 m = 1 << (idx & 7);
    if (op == 1) s[idx >> 3] |= m;
    else if (op == 2) s[idx >> 3] &= ~m;
    else return (s[idx >> 3] & m) != 0;
    return 1;
}
u32 c_bit_set(u32 *bits, const u16 *id)   { return bit_op(bits, item_index(id), 1); }    /* FUN_0024a5f4 */
u32 c_bit_clear(u32 *bits, const u16 *id) { return bit_op(bits, item_index(id), 2); }    /* FUN_0024a63c */
u32 c_bit_get(u32 *bits, const u16 *id)   { return bit_op(bits, item_index(id), 0); }    /* FUN_00770438, FUN_007701b8 */
void c_bit_got(u32 *bits, const void *it) {                 /* FUN_00303094: set by raw id */
    u32 id = item_id(it);
    if (id - 0x2000 < ITEM_COUNT) bit_op(bits, id - 0x2000, 1);
}

/* the town the save is of: player 1's record holds its town ID (save +0x10c) and name (+0x10e, 8 UTF-16) */
u32 town_key(void) {
    const u8 *s = SAVE_BUF;
    if (!s) return 0;
    u32 h = 2166136261u;
    for (int i = 0x10c; i < 0x11e; i++) h = (h ^ s[i]) * 16777619u;
    return h ? h : 1;
}
static void other_town(void) {                               /* another town's collected bits: not this one's */
    u32 t = town_key();
    if (dat.town && t && dat.town != t) {
        for (u32 i = 0; i < SHADOW_FIELDS; i++) dat.f[i].off = 0;
        dat.count = 0;                                       /* (the folder -> slot list stays: numbering only) */
    }
    if (t) dat.town = t;
}

int orig_save_commit(int a);                                 /* start.S */
int orig_save_load(void);
void cvil_save(void); void cvil_load(void);                 /* villagers.c */
void kiss_reset(void); void l1_forget(void);
void dsn_save(void); void dsn_load(void);                   /* design.c */
static int commit_seen;                                      /* this save task ran FUN_001b9400 */
static void write_ours(void) {
    if (dat.magic == DAT_MAGIC) { other_town(); save_write(DAT_PATH, 0, &dat, sizeof dat, 0); }
    cvil_save();
    dsn_save();
}
int c_save_commit(int a) {                                   /* FUN_001b9400: a save's commit (and full write) */
    write_ours();
    commit_seen = 1;
    return orig_save_commit(a);
}
/* FUN_001d3588(task, arg) ends the save task FUN_001d3720 (bl at 0x1d3c80 and 0x1d3ce0). The task calls
   FUN_001b9400 only when its flags (*(task+4)+8) have one of 0x401f800 and not 0x8000000; the others write
   sections of garden_plus.dat directly (FUN_001b8408 / 84f8): ours are written there too. Not after a load
   (flags & 0x3e == 2), nor after a failed task. */
void c_save_done(u8 *task, int arg) {
    u8 *t = *(u8 **)(task + 4);
    if (!commit_seen && t && *(u32 *)(t + 0x2c) == 2 && (*(u32 *)(t + 8) & 0x3e) != 2) write_ours();
    commit_seen = 0;
    FN(0x1d3588, void, void *, int)(task, arg);
}
int c_save_load(void) {                                      /* FUN_001b96a0: the whole save read */
    int r = orig_save_load();
    if (!dat_read()) dat_clear();
    other_town();
    assign();                                                /* again, with this save's remembered slots */
    cvil_load();
    dsn_load();
    kiss_reset();                                            /* kiss.c: no villager of the old session is held */
    l1_forget();                                             /* layer1.c: the table tops are this save's now */
    return r;
}

/* ---- slot numbering ---------------------------------------------------------------------------------------
   1. pinned pieces (json "id") take their slot, unless another piece has it or the .dat remembers it for another
      folder (then they are numbered as in 2 and 3);
   2. pieces the .dat remembers take their slot again, unless a pinned piece has it;
   3. new pieces take the lowest slot that is neither used nor remembered for another folder nor found in the
      save (an item of a piece that existed before the .dat remembered slots, e.g. one pinned by "id" and since
      removed: its slot must not become another piece), in folder order.
   Every assignment is (re)recorded, so the next save keeps it.
   4. then each top and dress gets its wall twin's slot: the remembered one, or the lowest free as in 3. */
static int reg_find(const struct piece *c, int wall) {      /* the folder's entry (wall: its twin's) */
    for (u32 i = 0; i < dat.nreg; i++)
        if (!folder_cmp(c, dat.reg[i].folder) && !(dat.reg[i].pad & REG_WALL) == !wall) return i;
    return -1;
}
static void reg_put(const struct piece *c, int wall) {
    int i = reg_find(c, wall);
    if (i < 0) {
        if (dat.nreg >= NSLOT) return;
        i = dat.nreg++;
        const char *f = c->path + 7;                         /* "Custom/<folder>/model" */
        int k = 0;
        for (; k < 32 && f[k] && f[k] != '/'; k++) dat.reg[i].folder[k] = f[k];
        for (; k < 32; k++) dat.reg[i].folder[k] = 0;
    }
    dat.reg[i].slot = wall ? c->wall : c->slot;
    dat.reg[i].pad = c->shape | (wall ? REG_WALL : 0);       /* clothing: its shape (a missing one stays clothing) */
    dat_mark();
}
static int slot_owner_other(const struct piece *c, int s) {   /* the .dat gives slot s to another folder (or a twin) */
    for (u32 i = 0; i < dat.nreg; i++)
        if (dat.reg[i].slot == s && (folder_cmp(c, dat.reg[i].folder) || (dat.reg[i].pad & REG_WALL))) return 1;
    return 0;
}
/* the other half of slot s (a piece of clothing <-> its wall twin), or NONE */
static int partner(int s) {
    if (s < 0 || s >= NSLOT) return NONE;
    if (by_slot[s] != NONE) {
        const struct piece *c = &pieces[by_slot[s]];
        return slot_wall[s] ? c->slot : c->wall;
    }
    for (u32 i = 0; i < dat.nreg; i++) {                     /* a missing piece: by the .dat's folder */
        if (dat.reg[i].slot != s) continue;
        for (u32 j = 0; j < dat.nreg; j++) {
            if (!((dat.reg[i].pad ^ dat.reg[j].pad) & REG_WALL) || dat.reg[j].slot >= NSLOT) continue;
            int k = 0;
            while (k < 32 && dat.reg[i].folder[k] == dat.reg[j].folder[k]) k++;
            if (k == 32) return dat.reg[j].slot;
        }
    }
    return NONE;
}
static void assign(void) {
    static u8 reserved[NSLOT];
    const char *const *stock = (const char *const *)0x871ac4;
    for (int i = 0; i < NSLOT; i++) { by_slot[i] = NONE; reserved[i] = 0; slot_shape[i] = 0; slot_wall[i] = 0; }
    for (int k = 0; k < 11; k++) { missing_cloth[k].shape = (u8)(0x18 + k); missing_cloth[k].cloth = (u8)shape_kind(0x18 + k); }
    for (u32 i = 0; i < dat.nreg; i++) {
        u32 s = dat.reg[i].slot, sh = dat.reg[i].pad & 0xff;
        if (s >= NSLOT || sh < 0x18 || sh > 0x22) continue;
        slot_shape[s] = (u8)sh;
        slot_wall[s] = (dat.reg[i].pad & REG_WALL) != 0;
    }
    for (int k = 0; k < npieces; k++) pieces[k].slot = pieces[k].wall = NONE;
    for (u32 i = 0; i < dat.nreg; i++)
        if (dat.reg[i].slot < NSLOT) reserved[dat.reg[i].slot] = 1;
    const u16 *sv = (const u16 *)SAVE_BUF;                   /* custom item ids anywhere in the loaded save */
    if (sv && dat.nreg)                                      /* (no .dat: nothing to tell them apart by) */
        for (u32 i = 0; i < SAVE_SIZE / 2; i++) {
            u32 id = sv[i] & 0x7fff;
            if (id >= CUSTOM_FIRST && id < CUSTOM_FIRST + NSLOT) reserved[id - CUSTOM_FIRST] = 1;
        }
    for (int k = 0; k < npieces; k++) {                      /* 1. pinned */
        struct piece *c = &pieces[order[k]];
        int s = c->pinned - 1;
        if (!c->pinned || by_slot[s] != NONE || slot_owner_other(c, s)) continue;
        by_slot[s] = order[k]; c->slot = s;
    }
    for (int k = 0; k < npieces; k++) {                      /* 2. remembered */
        struct piece *c = &pieces[order[k]];
        if (c->slot != NONE) continue;
        int r = reg_find(c, 0);
        if (r >= 0 && dat.reg[r].slot < NSLOT && by_slot[dat.reg[r].slot] == NONE) {
            c->slot = dat.reg[r].slot; by_slot[c->slot] = order[k];
        }
    }
    int next = 0;
    for (int k = 0; k < npieces; k++) {                      /* 3. new */
        struct piece *c = &pieces[order[k]];
        if (c->slot != NONE) continue;
        while (next < NSLOT && (by_slot[next] != NONE || reserved[next])) next++;
        if (next >= NSLOT) break;
        c->slot = next; by_slot[next] = order[k];
    }
    for (int k = 0; k < npieces; k++) {                      /* 4. wall twins */
        struct piece *c = &pieces[order[k]];
        if (c->slot == NONE || (c->cloth != 6 && c->cloth != 7)) continue;
        int r = reg_find(c, 1), s = r >= 0 ? dat.reg[r].slot : NONE;
        if (s >= NSLOT || by_slot[s] != NONE) {
            while (next < NSLOT && (by_slot[next] != NONE || reserved[next])) next++;
            if (next >= NSLOT) continue;
            s = next;
        }
        c->wall = s; by_slot[s] = order[k]; slot_wall[s] = 1; slot_shape[s] = c->shape;
    }
    for (int k = 0; k < npieces; k++) {                      /* remember them all */
        if (pieces[k].slot != NONE) reg_put(&pieces[k], 0);
        if (pieces[k].wall != NONE) reg_put(&pieces[k], 1);
    }
    custom_kind.count = 0;
    int last = 0;
    for (int i = 0; i < NSLOT; i++) {
        u16 ct = by_slot[i] == NONE && slot_shape[i] ? cloth_template(slot_shape[i]) : 0;   /* missing clothing */
        item_models[STOCK_COUNT + i] = by_slot[i] != NONE ? pieces[by_slot[i]].path : stock[(ct ? ct : DUMMY_TEMPLATE) - 0x2000];
        if (by_slot[i] != NONE && !slot_wall[i]) { slot_list[custom_kind.count++] = i; last = i + 1; }
    }
    custom_kind.last = CUSTOM_FIRST + (last ? last - 1 : 0);
}

/* ---- wall twins -------------------------------------------------------------------------------------------- */
/* FUN_006b9858(item, from, to): an item of kind `from` -> the one at the same index in kind `to` (an empty item
   past its end), 0 when the item is not of kind `from`. The pairs 6 <-> 0x93 (tops) and 7 <-> 0x94 (dresses)
   hang clothing on a wall (FUN_006ba4c8, from 0x19fb5c) and take it down (FUN_006ba62c, 0x6ba614). Custom
   clothing: its twin's slot. FUN_006b9798 does 0x94 -> 7 itself: c_wall_back. */
int orig_kind_conv(u16 *it, u32 from, u32 to);               /* start.S */
int c_kind_conv(u16 *it, u32 from, u32 to) {
    int s = (*it & 0x7fff) - CUSTOM_FIRST;
    int hang = (from == 6 || from == 7) && to == from + 0x8d, down = (from == 0x93 || from == 0x94) && to == from - 0x8d;
    if (s < 0 || s >= NSLOT || !(hang || down)) return orig_kind_conv(it, from, to);
    const u8 *r = c_item_rec(it);
    if (!r || r[0xa] != from) return 0;
    int p = partner(s);
    if (p == NONE || (slot_wall[p] != 0) != hang) return orig_kind_conv(it, from, to);   /* none: as the game */
    *it = (*it & 0x8000) | (CUSTOM_FIRST + p);
    return 1;
}
int orig_wall_back(u16 *it);                                 /* start.S */
int c_wall_back(u16 *it) {
    int s = (*it & 0x7fff) - CUSTOM_FIRST;
    if (s >= 0 && s < NSLOT && slot_wall[s]) {
        const u8 *r = c_item_rec(it);
        if (r && (r[0xa] == 0x93 || r[0xa] == 0x94)) return c_kind_conv(it, r[0xa], r[0xa] - 0x8d);
    }
    return orig_wall_back(it);
}

/* ---- the catalog's furniture list --------------------------------------------------------------------- */
/* FUN_001b0070(catalog, out u16 ids[], kind, mode) fills a catalog page's id list from the player's collected
   bits (player + 0x6c20) and returns the count. The furniture lists (kind 5) hold up to 0x6ED ids, one per
   stock piece; a player never has them all, so the collected custom pieces go into the room left. */
int orig_cat_list(void *cat, u16 *out, u32 kind, int mode);
extern u32 *cat_bits_ptr;                                    /* main.c: the debug catalog's own bits */
int c_cat_list(void *cat, u16 *out, u32 kind, int mode) {
    int n = orig_cat_list(cat, out, kind, mode);
    int ck = kind & 0xff;
    if (!npieces || !(ck == 5 ? mode == 0 : (ck == 6 || ck == 7 || ck == 9))) return n;   /* (furniture mode 1: the 20 0xB2 pieces' own tab) */
    u32 *bits = cat_bits_ptr ? cat_bits_ptr : (u32 *)(*(u8 **)(*(u8 **)0x1b017c + 0x234) + 0x6c20);
    for (int k = 0; k < npieces && n < 0x6ED; k++) {
        struct piece *c = &pieces[order[k]];
        if (c->slot == NONE || !c->catalog || c->cloth != (ck == 5 ? 0 : ck)) continue;
        if (!cat_bits_ptr && !bit_op(bits, STOCK_COUNT + c->slot, 0)) continue;   /* the debug catalog lists them all */
        out[n++] = CUSTOM_FIRST + c->slot;
    }
    return n;
}

/* FUN_001af914(_, u16 ids[], n): the catalog's sort by a key table (*(0xa18690 + 0xd0), one u16 per stock item).
   Replaced: the same selection sort, custom pieces (past the table) keyed last. */
static u32 sort_key(const u16 *key, u32 id) { return id - 0x2000 < STOCK_COUNT ? key[id - 0x2000] : 0xffff; }
void c_item_sort(u32 unused, u16 *ids, int n) {
    const u16 *key = *(const u16 **)(0xa18690 + 0xd0);
    for (int i = 0; i < n - 1; i++) {
        u32 ki = sort_key(key, ids[i]);
        for (int j = i + 1; j < n; j++)
            if (sort_key(key, ids[j]) < ki) { u16 t = ids[i]; ids[i] = ids[j]; ids[j] = t; ki = sort_key(key, ids[i]); }
    }
}

/* ---- shops and gifts: the game's random item picks ----------------------------------------------------
   Item sources build a candidate bit list over every item index and pick from it:
     FUN_003004c4(out[], n, bits)  picks n different items: the shops' daily stock ("shop" in the json)
     FUN_002fea2c(out, bits)       picks one: villager gifts, letters, rewards ("gifts")
   A furniture pick (a stock furniture result, or a list holding furniture) goes to one random eligible piece with
   that piece's chance (one roll, however many pieces there are). For one-item picks it must not cost more than
   the dearest furniture in the list (some gift sources cap the price), and the list must hold a broad choice of
   furniture (a themed list, e.g. one series, stays stock). */
#define BROAD_LIST 40
void *orig_pick(void *out, const u32 *bits, u32 a, u32 b);              /* start.S */
void *orig_multipick(u32 *out, u32 n, const u32 *bits, u32 b);         /* start.S */
static int rec_price(const u8 *r) { return r[2] | r[3] << 8; }
static int is_furniture(u32 id) { id &= 0x7fff; return id >= 0x29DF && id <= 0x30CB; }
/* json "season": only between those dates (inclusive; "12-15" to "01-10" wraps the new year) */
static int in_season(const struct piece *c) {
    if (!c->season[0]) return 1;
    const u8 *dt = FN(0x2fb378, u8 *, void)();              /* the game's date: +4 month, +5 day */
    int now = dt[4] * 32 + dt[5], a = c->season[0] * 32 + c->season[1], b = c->season[2] * 32 + c->season[3];
    return a <= b ? (now >= a && now <= b) : (now >= a || now <= b);
}
/* json "gift_personalities": the giving villager's personality, when the gift has one (-1 = unknown) */
static int gift_pers = -1;
#define VIL_SLOTS ((u8 *)U32(0x95BF74) + 0x292A4)           /* 10 villager slots, 0x2518 bytes each */
void *orig_gift_src(void *out, u32 src, u8 *rec, u32 b);     /* start.S */
void *c_gift_src(void *out, u32 src, u8 *rec, u32 b) {      /* FUN_005baa00: an item from a villager (rec = its */
    int old = gift_pers;                                     /* record of the player, inside the villager's slot) */
    u8 *v = U32(0x95BF74) ? VIL_SLOTS : 0;
    gift_pers = v && rec >= v && rec < v + 10 * 0x2518 ? v[(rec - v) / 0x2518 * 0x2518 + 0x2e] : -1;
    void *r = orig_gift_src(out, src, rec, b);
    gift_pers = old;
    return r;
}
void *orig_mail_present(void *out, u32 a, u32 pers, u32 b, void *c);
void *c_mail_present(void *out, u32 a, u32 pers, u32 b, void *c) {   /* FUN_00166730: a villager's mailed present */
    int old = gift_pers;
    gift_pers = pers < 8 ? (int)pers : -1;
    void *r = orig_mail_present(out, a, pers, b, c);
    gift_pers = old;
    return r;
}
static int gift_ok(const struct piece *c) {
    if (!c->gifts || !in_season(c)) return 0;
    if (!c->pers) return 1;
    return gift_pers >= 0 && gift_pers < 8 && (c->pers >> gift_pers & 1);
}

/* the price the game pays for an item (FUN_007696b4: price / 4; negative = it will not buy it) */
int orig_sell_price(const u16 *it, int mode);
int c_sell_price(const u16 *it, int mode) {
    int r = orig_sell_price(it, mode);
    int idx = item_index(it);
    if (idx < STOCK_COUNT || idx >= ITEM_COUNT) return r;
    struct piece *c = at_slot(idx - STOCK_COUNT);
    if (!c->used) return r;
    if (!c->sellable) return -100;
    return c->sell_price >= 0 ? c->sell_price : r;
}

struct { u32 n; struct { u32 ra; s16 maxp; u16 got; } e[16]; } pick_log;   /* read over RPC */
static void logpick(u32 ra, int maxp, u32 got) {
    int k = pick_log.n++ & 15;
    pick_log.e[k].ra = ra; pick_log.e[k].maxp = maxp > 0x7fff ? 0x7fff : maxp; pick_log.e[k].got = got;
}

void *c_item_pick(void *out, const u32 *bits, u32 a, u32 b) {
    u32 ra = (u32)__builtin_return_address(0);
    u8 *base = ITEM_BIN;
    if (!npieces || !base) return orig_pick(out, bits, a, b);
    int maxp = -1, nf = 0;
    for (int idx = 0x29DF - 0x2000; idx <= 0x30CB - 0x2000; idx++)
        if ((bits[idx >> 5] >> (idx & 31)) & 1) {
            int p = rec_price(base + idx * 30);
            if (p > maxp) maxp = p;
            nf++;
        }
    if (maxp < 0 || nf < BROAD_LIST) return orig_pick(out, bits, a, b);   /* no furniture, or a themed list */
    static u16 ok[PIECE_MAX];
    int ne = 0;
    for (int k = 0; k < npieces; k++) {
        struct piece *c = &pieces[k];
        u16 id = CUSTOM_FIRST + c->slot;
        if (c->slot == NONE || c->cloth || !gift_ok(c) || rec_price(c_item_rec(&id)) > maxp) continue;   /* (furniture picks) */
        ok[ne++] = k;
    }
    if (ne) {
        struct piece *c = &pieces[ok[rand_n(ne)]];
        if (rand_n(100) < c->gift_chance) {
            u32 it;
            item_set(&it, CUSTOM_FIRST + c->slot);
            item_copy(out, &it);
            logpick(ra, maxp, CUSTOM_FIRST + c->slot);
            return out;
        }
    }
    void *r = orig_pick(out, bits, a, b);
    logpick(ra, maxp, *(u16 *)out);
    return r;
}

void *c_item_multipick(u32 *out, u32 n, const u32 *bits, u32 b) {
    u32 ra = (u32)__builtin_return_address(0);
    void *r = orig_multipick(out, n, bits, b);
    if (!npieces) return r;
    static u8 taken[NSLOT];
    for (int i = 0; i < NSLOT; i++) taken[i] = 0;
    for (u32 k = 0; k < n; k++) {                            /* pieces already in this stock */
        u32 id = out[k] & 0x7fff;
        if (id >= CUSTOM_FIRST && id < CUSTOM_FIRST + NSLOT) taken[id - CUSTOM_FIRST] = 1;
    }
    static u16 ok[PIECE_MAX];
    u8 *ib = ITEM_BIN;
    for (u32 k = 0; k < n; k++) {
        u32 sid = (out[k] & 0x7fff) - 0x2000;
        int ck = is_furniture(out[k]) ? 0 : (ib && sid < STOCK_COUNT) ? ib[sid * 30 + 0xa] : -1;   /* furniture, or clothing */
        if (ck != 0 && ck != 6 && ck != 7 && ck != 9) continue;
        int ne = 0;
        for (int j = 0; j < npieces; j++) {
            struct piece *c = &pieces[j];
            if (c->slot != NONE && c->cloth == ck && c->shop && !taken[c->slot] && in_season(c)) ok[ne++] = j;
        }
        struct piece *c = ne ? &pieces[ok[rand_n(ne)]] : 0;
        if (c && rand_n(100) < c->shop_chance) {             /* one roll for this shop slot */
            u32 it;
            item_set(&it, CUSTOM_FIRST + c->slot);
            item_copy(&out[k], &it);
            taken[c->slot] = 1;
        }
        logpick(ra, -2, out[k]);
    }
    return r;
}
