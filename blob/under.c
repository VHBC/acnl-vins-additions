/* A ground pattern under an item: things can be dropped, and furniture displayed or pushed, onto a placed pattern.
   The town map holds one item a tile, so while something is on a pattern its word leaves the map for a small table
   in the save (a part the game never uses). It is still drawn (a second ground object on the tile) and goes back
   into the map when the tile is empty again. Research: work/findings/pattern_under.md */
#include "game.h"

#define SAVE        (*(u8 **)0x95BF74)
#define UND_OFF     0x5C900                   /* 1 KB of save the game never uses (grass-wear rows 96..103) */
#define UND_MAGIC   0x52444e55u               /* "UNDR" */
#define UND_MAX     254
#define DESIGN      0x9d
#define EMPTY       0x7ffe

typedef struct { u8 x, y; u16 flags; } UndEnt;
typedef struct { u32 magic; u16 count, ver; UndEnt e[UND_MAX]; } Und;   /* 1024 bytes */

int village(void);                                                 /* layer1.c */
#define multiplayer   FN(0x2fc900, int, void)
#define scene_kind    FN(0x305f2c, int, void)                      /* 3: a dream town (not this save's map) */
#define cur_map       FN(0x6a5e34, void *, void)
#define item_at       FN(0x2feb00, u32 *, void *, int, int, int)   /* (map, x, y, layer) */
#define tile_rebuild  FN(0x59e65c, void, int, int, int)
#define tile_build    FN(0x59dab8, int, u8 *, int, int, int)       /* (ground objects, x, y, layer) */

static int ours(void) { return village() && scene_kind() != 3 && !multiplayer(); }
static Und *und(int make) {
    if (!SAVE) return 0;
    Und *u = (Und *)(SAVE + UND_OFF);
    if (u->magic == UND_MAGIC && u->count <= UND_MAX) return u;
    if (!make) return 0;
    u->magic = UND_MAGIC; u->count = 0; u->ver = 1;
    return u;
}
static int und_find(Und *u, int x, int y) {
    for (int i = 0; u && i < u->count; i++) if (u->e[i].x == x && u->e[i].y == y) return i;
    return -1;
}
/* The pattern on a tile, shown or covered: its map word, 0 = none (the styles' look at a tile's neighbours). */
u32 und_tile(void *map, int x, int y) {
    u32 *it = item_at(map, x, y, 0);
    if (it && (*it & 0x7fff) == DESIGN) return *it;
    Und *u = und(0);
    int i = u && u->count ? und_find(u, x, y) : -1;
    return i >= 0 ? DESIGN | (u32)u->e[i].flags << 16 : 0;
}

/* ---- "is this tile free": yes for a pattern too --------------------------------------------------------
   The drop check FUN_00164ea8 (mode in r8: 0 = an item lands; placing a design and planting keep the stock answer)
   and the furniture checks (Display's footprint FUN_00692afc, the move check FUN_00576280). */
int c_drop_empty(u16 *it, int mode) {
    u32 id = it[0] & 0x7fff;
    if (id == EMPTY) return 1;
    if (id != DESIGN || mode != 0 || !ours()) return 0;
    Und *u = und(0);
    return !u || u->count < UND_MAX;
}
int c_ftr_empty(u16 *it) { return c_drop_empty(it, 0); }
/* The ground events are checked again when they run (FUN_005a0410): kinds 10 (an item dropped, Display too), 0xc, 0xd
   (a design placed), 0x1a and 0x22 need an empty tile. Only the drop may land on a pattern. */
int c_event_empty(u16 *it, int kind) { return c_drop_empty(it, kind == 10 ? 0 : 1); }

/* ---- a pattern written over is kept -------------------------------------------------------------------
   und_keep: before a write of item id to the town tile (x, y), layer 0. Called for every outdoor item write
   (FUN_00168868, by c_map_set in outdoor.c) and for furniture's footprint writes (FUN_004e5924's call of the
   map setter FUN_002fc994(map, Item*, x, y, layer) at 0x4e5a90: Display's tiles, a move's new tiles). */
void und_keep(void *map, int x, int y, u32 id) {
    id &= 0x7fff;
    if (!map || id == DESIGN || id == EMPTY || !ours() || map != cur_map()) return;
    u32 *old = item_at(map, x, y, 0);
    Und *u;
    if (!old || (*old & 0x7fff) != DESIGN || !(u = und(1))) return;
    int i = und_find(u, x, y);
    if (i < 0 && u->count < UND_MAX) i = u->count++;
    if (i >= 0) { u->e[i].x = (u8)x; u->e[i].y = (u8)y; u->e[i].flags = (u16)(*old >> 16); }
}
int c_tile_set(void *map, u16 *item, int x, int y, int layer) {
    if (!layer && item) und_keep(map, x, y, item[0]);
    return FN(0x2fc994, int, void *, u16 *, int, int, int)(map, item, x, y, layer);
}

/* ---- each frame in the town: a covered pattern whose tile is empty again goes back (one a frame) ------- */
void und_frame(void) {
    Und *u = und(0);
    void *map = cur_map();
    if (!u || !map || !ours()) return;
    for (int i = 0; i < u->count; i++) {
        int x = u->e[i].x, y = u->e[i].y;
        u32 *it = item_at(map, x, y, 0);
        u32 id = it ? *it & 0x7fff : DESIGN;                          /* no such tile: forgotten */
        if (id != EMPTY && id != DESIGN) continue;                     /* still covered */
        if (id == EMPTY) *it = DESIGN | (u32)u->e[i].flags << 16;
        u->e[i] = u->e[--u->count];
        if (id == EMPTY) tile_rebuild(x, y, 0);
        return;
    }
}

/* ---- drawing: a tile's ground objects are made by FUN_0059dab8; a covered pattern gets one as well ------
   (the same steps as the stock function takes for the tile's own item: a free object block from the pool at
   0x98a47c, constructor, set-up from the item word, into the sorted list at +0x35a0) */
static int und_drawn(u8 *gm, int x, int y) {
    for (u8 *o = *(u8 **)(gm + 0x35a4); o; o = *(u8 **)(o + 8))
        if (*(int *)(o + 0x28) == x && *(int *)(o + 0x2c) == y && (*(u16 *)(o + 0x64) & 0x7fff) == DESIGN) return 1;
    return 0;
}
int c_tile_build(u8 *gm, int x, int y, int layer) {
    Und *u = !layer && ours() ? und(0) : 0;
    int i = u && u->count ? und_find(u, x, y) : -1;
    if (i >= 0 && !und_drawn(gm, x, y)) {
        u32 *pool = (u32 *)0x98a47c;
        int k = 0;
        while (k < 0x226 && !pool[k]) k++;
        if (k == 0x226) return 0;                                      /* none free: the tile is tried again */
        void *heap = (void *)pool[k];
        pool[k] = 0;
        u8 *o = FN(0x590f1c, u8 *, u8 *)(FN(0x2fd108, u8 *, u32, void *, u32)(0x124, heap, 4));
        u16 it[2] = { DESIGN, u->e[i].flags };
        FN(0x12ca6c, void, void *, void *)(o + 0x20, heap);
        FN(0x590720, void, u8 *, u16 *, int, int, int)(o, it, x, y, 0);
        FN(0x58fe4c, void, u8 *)(o);
        FN(0x125ca8, void, void *, void *)(gm + 0x35a0, o);
        (*(u16 *)(gm + 0x3590))++;                                     /* objects made this frame */
    }
    return tile_build(gm, x, y, layer);
}
