/* Displayed furniture in the town: the map item setter hook (patch K: spawn on Display, despawn on overwrite),
   BsFtrMgr's per-frame hook (patch E: Display spawns, the leaf and filler sweeps, the furniture sound file) and
   the move check. Moved here from build_mod.py assembly.
   Mailbox 0x944e00 (also read by tools/run_test.py): +0 spawn trigger, +4 item, +8 x, +9 y, +10 rotation,
   +11 mode, +12 spawn result, +16 frame counter, +0x40 PLACE_MODE (patch J: frame stamp | 1 when "Display" was
   chosen), +0x44 the manager instance. */
#include "game.h"

#define MB          0x944e00
#define MB8(o)      U8(MB + (o))
#define SLOTS       ((u8 **)0x9c7a14)          /* furniture actor slots (0x30) */
#define FILLER      0x7ffc                     /* "occupied by multi-tile furniture" */
#define EMPTY       0x7ffe

int village(void);                             /* layer1.c */
int l1_orphan(int x, int y);
void und_frame(void); void und_keep(void *map, int x, int y, u32 id);   /* under.c */
#define multiplayer   FN(0x2fc900, int, void)                      /* more than one player in the session */
#define cur_map       FN(0x6a5e34, void *, void)
#define item_at       FN(0x2feb00, u32 *, void *, int, int, int)   /* (map, x, y, layer) */
#define placeable_    FN(0x30b654, int, void *)                    /* can stand in a room */
#define world_tile    FN(0x3171b4, void, int *, int *, void *)
#define ftr_delete    FN(0x5204b0, void, void *)
#define ftr_slots     FN(0x4ea048, void *, void)
#define free_slots    FN(0x74557c, int, void *)
#define grid_get      FN(0x4e0cb0, void *, void)
#define grid_actor    FN(0x4e9a28, void *, void *, int, int, int)
#define tile_rebuild  FN(0x59e65c, void, int, int, int)            /* drop the tile's ground objects, rebuild */
#define yaw_quadrant  FN(0x691598, int, void *)
#define place_check   FN(0x692afc, int, void *, int, int, int, void *, int, int, int, int, int)
#define place_make    FN(0x691544, void, void *, void *, int, int, int, int, int)
#define spawn_place   FN(0x6904b4, int, void *)

static int placeable(u32 id) { u16 it[2] = { (u16)(id & 0x7fff), 0 }; return placeable_(it) != 0; }
#define foot_init  FN(0x5757d4, void, void *)
#define foot_tiles FN(0x7500c8, void, void *, void *, void *, void *, void *)   /* (actor, out, pos delta, yaw delta, scratch) */
/* -> the tiles a piece covers where it stands now (from its position +0x14), as pairs; their count */
static int foot(u8 *a, int *xy) {
    u32 buf[64]; s16 dyaw = 0;
    foot_init(buf); foot_tiles(a, buf, 0, &dyaw, 0);
    int n = buf[0] < 11 ? (int)buf[0] : 11;
    for (int i = 0; i < 2 * n; i++) xy[i] = ((int *)((u8 *)buf + 0x14))[i];
    return n;
}
/* -> 1 when furniture actor a covers tile (x, y): a piece by its footprint, an item on a table by its logical
   position (its +0x14 goes stale when the table moves) */
static int covers(u8 *a, int x, int y) {
    int xy[22], tx, ty;
    if (a[0x7b4] == 0) {
        world_tile(&tx, &ty, a + 0x14);                     /* (cheap first: a footprint is within 2 tiles) */
        if (tx - x > 2 || x - tx > 2 || ty - y > 2 || y - ty > 2) return 0;
        for (int i = 0, n = foot(a, xy); i < n; i++) if (xy[2 * i] == x && xy[2 * i + 1] == y) return 1;
        return 0;
    }
    float p[3] = { *(float *)(a + 0x554), *(float *)(a + 0x564), *(float *)(a + 0x574) };
    world_tile(&tx, &ty, p);
    return tx == x && ty == y;
}
/* -> 1 while the map still holds piece a (a building put over it clears the map but not the actor) */
int ftr_on_map(u8 *a) {
    void *map = cur_map();
    if (!map || a[0x7b4] != 0) return 1;
    int xy[22];
    for (int i = 0, n = foot(a, xy); i < n; i++) {
        u32 *it = item_at(map, xy[2 * i], xy[2 * i + 1], 0);
        if (it && (*it & 0x7fff) == (*(u16 *)(a + 0x5e4) & 0x7fff)) return 1;
    }
    return 0;
}
static int sweep_in;                           /* frames until the filler sweep */

/* PLACE_MODE: set by patch J when "Display" is chosen (the frame counter | 1). It holds for the drop that follows
   (10 s, within 3 tiles of the player); a Display that never landed must not mark some later write. */
int place_mode_fresh(void) {
    u32 st = U32(MB + 0x40);
    if (!st) return 0;
    s32 age = (s32)(U32(MB + 16) - st);                    /* (st = counter | 1: one ahead while the menu holds it) */
    if (age > 300 || age < -2) { U32(MB + 0x40) = 0; return 0; }
    return 1;
}

/* ---- K: FUN_00168868(x, y, layer, room, Item*), before the stock setter ---------------------------------- */
void c_map_set(int x, int y, int layer, int room, u16 *item) {
    if (!village()) return;
    x &= 0xff; y &= 0xff;
    /* the furniture covering this tile in this layer goes (the game writing over it: moves don't come here) */
    for (int i = 0; i < 0x30; i++) {
        u8 *a = SLOTS[i];
        if (!a || a[0x5ec] == 3 || a[0x7b4] != (layer ? 1 : 0)) continue;   /* (mode 3: the game's benches) */
        if (covers(a, x, y)) { ftr_delete(a); sweep_in = 30; }             /* its fillers: swept soon */
    }
    if (!layer && item) und_keep(cur_map(), x, y, item[0]);                /* a pattern under what lands here is kept */
    if (layer || !item || !place_mode_fresh()) return;
    u8 *pl = player_get_local(4, 0);
    int px = -1, py = -1, rot = 0;
    if (pl) {
        world_tile(&px, &py, pl + 0x14);
        int dx = x - px, dy = y - py;
        if (dx < -3 || dx > 3 || dy < -3 || dy > 3) return;                /* not the player's drop */
        rot = (yaw_quadrant(pl + 0x2e) + 2) & 3;                           /* face the player, as indoors */
    }
    if (!placeable(item[0])) return;
    U32(MB + 0x40) = 0;                                                    /* consumed */
    if (multiplayer()) return;                                             /* others can't see or sync it */
    void *sl = ftr_slots();
    if (!sl || free_slots(sl) <= 0) return;                                /* the town's furniture budget is full */
    u8 res[12];
    if (place_check(res, x, y, rot, item, 0, -1, -1, 0, 0) != 0) return;   /* footprint: tiles exist, empty, terrain */
    /* not over the player: the drop may land on the player's own tile (as stock drops do), but a 2x1 / 2x2 must not
       reach the player's tile with its other tiles (the same test with the player's tile says 4 then) */
    if (px >= 0 && !(x == px && y == py) && place_check(res, x, y, rot, item, 0, px, py, 0, 0) == 4) return;
    item[0] |= 0x8000;                                                     /* PLACED_MARK; the actor keeps it too */
    U32(MB + 4) = item[0] | (u32)item[1] << 16;
    MB8(8) = (u8)x; MB8(9) = (u8)y; MB8(10) = (u8)rot; MB8(11) = 1;
    U32(MB) = 1;                                                           /* the frame hook spawns it */
}

/* ---- E: BsFtrMgr's per-frame method ------------------------------------------------------------------- */
#define SDM         (*(u8 **)0x94cd20)
#define SND_FTR     0x1000834                  /* furniture touch sounds (sequence file 626) */
static int snd_timer, snd_tries;
/* Load it into sound slot 1 (the music's: slots 2-4 have no heap in town). A music change frees everything
   loaded after the music in that slot, so it is checked every 4 s and loaded again (a few times per visit). */
static void sound_tick(int now) {
    if (!SDM) return;
    if (!now && ++snd_timer < 120) return;
    snd_timer = 0;
    if (FN(0x71d2d4, int, void *, u32, u32)(SDM, SND_FTR, 0xffffffff)) return;   /* loaded */
    if (snd_tries >= 8 || FN(0x71d2e4, int, void *, int)(SDM, 1)) return;          /* slot 1 busy */
    snd_tries++;
    FN(0x2bc94c, int, void *, u32, int)(SDM, SND_FTR, 1);
}
/* An unspawned displayed piece (marked anchor, no actor) next to this tile: its fillers are kept. */
static int unspawned_near(void *map, void *grid, int x, int y) {
    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
        u32 *it = item_at(map, x + dx, y + dy, 0);
        if (it && (*it & 0x8000) && (*it & 0x7fff) != FILLER && placeable(*it) && !grid_actor(grid, x + dx, y + dy, 0)) return 1;
    }
    return 0;
}
/* Filler tiles no furniture stands on (a piece deleted by K, built over...): empty again. */
static void filler_sweep(void) {
    void *grid = grid_get();
    for (int y = 16; y < 80; y++) for (int x = 16; x < 96; x++) {
        void *map = cur_map();
        if (!map) return;
        u32 *it = item_at(map, x, y, 0);
        if (!it || (*it & 0xffff) != FILLER || grid_actor(grid, x, y, 0) || unspawned_near(map, grid, x, y)) continue;
        *it = EMPTY;
    }
}
/* The leaf object of a displayed piece is hidden (patch W); a tile whose item changed under its object is
   rebuilt (one per frame). */
static void leaf_sweep(void) {
    u8 *gm = *(u8 **)0x94ee60;
    if (!gm) return;
    for (u8 *o = *(u8 **)(gm + 0x3500 + 0xa4); o; o = *(u8 **)(o + 8)) {
        u32 id = *(u16 *)(o + 0x64);
        if (!(id & 0x8000) || !placeable(id)) continue;
        void *map = cur_map();
        if (!map) return;
        u32 *it = item_at(map, *(int *)(o + 0x28), *(int *)(o + 0x2c), 0);
        if (it && *it != *(u32 *)(o + 0x64)) { tile_rebuild(*(int *)(o + 0x28), *(int *)(o + 0x2c), 0); return; }
    }
}
void sell_spawn(int x, int y, u32 item, int rot) {                                  /* blob/sellbox.c: a piece just written to the map */
    U32(MB + 4) = item;
    MB8(8) = (u8)x; MB8(9) = (u8)y; MB8(10) = (u8)rot; MB8(11) = 1;
    U32(MB) = 1;
}
void sell_remove(int x, int y) {                                           /* blob/sellbox.c: a box left at an earlier spot */
    void *grid = grid_get(), *a = grid ? grid_actor(grid, x, y, 0) : 0, *map = cur_map();
    u32 *it = map ? item_at(map, x, y, 0) : 0;
    if (it) *it = EMPTY;
    if (a) ftr_delete(a);
    tile_rebuild(x, y, 0);
}
static void spawn_request(void) {
    if (!U32(MB)) return;
    U32(MB) = 0;
    int x = MB8(8), y = MB8(9);
    u32 place[4];
    tile_rebuild(x, y, 1);                                                 /* the fallen leaf goes */
    place_make(place, (void *)(MB + 4), x, y, MB8(10), 0, MB8(11));
    int r = spawn_place(place);
    U32(MB + 12) = r;
    if (r) return;
    void *map = cur_map();                                                 /* no actor after all (heap): an */
    u32 *it = map ? item_at(map, x, y, 0) : 0;                             /* ordinary dropped item again */
    if (it && (*it & 0x8000) && (*it & 0x7fff) == (U32(MB + 4) & 0x7fff)) { *it &= ~0x8000u; tile_rebuild(x, y, 0); }
}
void stones_frame(u8 *mgr); int stone_item(u32 id);         /* stones.c */
void c_ftr_frame(void *mgr) {
    U32(MB + 16)++;                                                        /* frame counter */
    if ((u32)mgr != U32(MB + 0x44)) {                                      /* a new visit to the town */
        U32(MB + 0x44) = (u32)mgr;
        sweep_in = 60; snd_tries = 0; snd_timer = 0;
        U32(MB + 0x40) = 0;
    }
    if (sweep_in && --sweep_in == 0 && village()) { sound_tick(1); filler_sweep(); }
    else if (village()) sound_tick(0);
    leaf_sweep();
    und_frame();                                                           /* covered patterns back when their tile is empty */
    spawn_request();
    stones_frame(mgr);
}

/* ---- the move check FUN_00576280(actor, ...) -> 0 refused (push, pull, rotate) ------------------------- */
int orig_can_move(void *a, void *p, void *q, int r);                      /* start.S */
int sell_is(u32 id);
int c_can_move(u8 *a, void *p, void *q, int r) {
    if (a && sell_is(*(u16 *)(a + 0x5e4))) return 0;                       /* the sell box stays by Re-Tail */
    if (a && stone_item(*(u16 *)(a + 0x5e4))) return 0;                    /* the stepping stones stay put */
    if (a && village()) {
        if (multiplayer()) return 0;                                       /* the move can't be synced */
        if (a[0x7b4] == 0 && a[0x5ec] != 3) {                              /* an item on it without its actor would */
            int xy[22];                                                    /* be wiped by the move (the commit clears */
            for (int i = 0, n = foot(a, xy); i < n; i++)                   /* layer 1 over the old footprint) */
                if (l1_orphan(xy[2 * i], xy[2 * i + 1])) return 0;
        }
    }
    return orig_can_move(a, p, q, r);
}
