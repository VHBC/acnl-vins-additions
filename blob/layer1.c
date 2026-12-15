/* Items on top of displayed furniture in the town: a second item layer for the town map, kept in the save,
   a town-sized occupancy grid for it, placing on top, pickup rules and facing.
   Research: work/findings/town_layer1_storage.md, town_layer1_interaction.md. */
#include "game.h"
int sell_is(u32 id);                                         /* blob/sellbox.c */

#define SAVE        (*(u8 **)0x95BF74)
#define TOWN_L0     (SAVE + 0x534D8)          /* acre 0, layer 0 (file offset == buffer offset) */
#define SIDE_OFF    0x5CD00                   /* 2 KB of save the game never uses (grass-wear rows 104..119) */
#define EMPTY       0x00007FFEu
#define SLOTS       ((u8 **)0x9c7a14)         /* furniture actor slots */
#define MAILBOX     0x944e00                  /* +0x40 PLACE_MODE (Display chosen) */
#define L1_MAGIC    0x42543131u               /* "11TB" */

typedef struct { u32 magic, stamp; u16 count, ver; u32 pad; } L1Hdr;
typedef struct { u8 x, y; u16 rsv; u32 item; } L1Ent;
#define L1_MAX ((2048 - sizeof(L1Hdr)) / sizeof(L1Ent))

u32 L1MAP[20][256];                           /* layer-1 item words for the 20 town acres */
u8  L1GRID[64 * 80];                          /* layer-1 occupancy: furniture slot index or 0xff */
static u32 g_stamp, g_seq, g_ready, g_town;
u32 town_key(void);                                           /* items.c */

#define room_flag   FN(0x2f74e0, int, int, int)
#define room_id     FN(0x2f74c8, int, void)
int village(void) { return room_flag(0x20, room_id()); }

/* ---- the layer-1 map buffers and their copy in the save ---------------------------------------- */
static L1Hdr *side(void) { return SAVE ? (L1Hdr *)(SAVE + SIDE_OFF) : 0; }
static void l1_clear(void) { for (int i = 0; i < 20 * 256; i++) ((u32 *)L1MAP)[i] = EMPTY; }
static void l1_unpack(void) {
    L1Hdr *h = side(); l1_clear(); g_stamp = 0xFFFFFFFFu; g_town = town_key();
    if (!h || h->magic != L1_MAGIC || h->count > L1_MAX) return;
    L1Ent *e = (L1Ent *)(h + 1);
    for (unsigned i = 0; i < h->count; i++) {
        unsigned x = e[i].x - 16u, y = e[i].y - 16u;
        if (x < 80 && y < 64) L1MAP[(y >> 4) * 5 + (x >> 4)][(y & 15) * 16 + (x & 15)] = e[i].item;
    }
    g_stamp = h->stamp;
}
static u32 tick_low(void) {                                    /* svcGetSystemTick */
    register u32 lo __asm__("r0"), hi __asm__("r1");
    __asm__ volatile("svc 0x28" : "=r"(lo), "=r"(hi) : : "r2", "r3", "memory");
    (void)hi; return lo;
}
/* Write the layer-1 words into the save copy if they changed (called every half second in the town). */
void l1_pack(void) {
    L1Hdr *h = side();
    if (!h || !g_ready) return;
    static L1Ent tmp[L1_MAX]; unsigned n = 0;
    for (int a = 0; a < 20; a++) for (int t = 0; t < 256; t++) {
        u32 v = L1MAP[a][t];
        if ((v & 0x7FFF) == 0x7FFE || n >= L1_MAX) continue;
        tmp[n].x = (a % 5) * 16 + 16 + (t & 15); tmp[n].y = (a / 5) * 16 + 16 + (t >> 4);
        tmp[n].rsv = 0; tmp[n].item = v; n++;
    }
    if (n == 0 && h->magic != L1_MAGIC) return;              /* never used: leave the stock zeros alone */
    L1Ent *e = (L1Ent *)(h + 1);
    int same = h->magic == L1_MAGIC && h->count == n;
    for (unsigned i = 0; same && i < n; i++)
        if (e[i].x != tmp[i].x || e[i].y != tmp[i].y || e[i].item != tmp[i].item) same = 0;
    if (same) return;
    for (unsigned i = 0; i < L1_MAX; i++) {
        if (i < n) e[i] = tmp[i]; else { e[i].x = e[i].y = 0; e[i].rsv = 0; e[i].item = 0; }
    }
    h->magic = L1_MAGIC; h->ver = 1; h->count = (u16)n; h->pad = 0;
    h->stamp = g_stamp = ((tick_low() ^ (++g_seq << 20)) << 1) | 1;   /* unlike any other boot's */
}
/* FUN_005ca688(src, size, offset) copies a part of the save into the staging copy every write is made from:
   the table tops go into the save first (not only every half second: a lamp taken off a table and saved at once
   would come back on the table and in the pockets). */
int orig_save_stage(void *src, u32 size, u32 off);           /* start.S */
void dpage_stage(int begin);                                  /* dpages.c: the save holds the player's own designs */
void cave_stage(int begin);                                   /* cave.c: ... and the real basement */
int c_save_stage(void *src, u32 size, u32 off) {
    l1_pack();
    dpage_stage(1);
    cave_stage(1);
    int r = orig_save_stage(src, size, off);
    cave_stage(0);
    dpage_stage(0);
    return r;
}
/* A save was loaded: the layer in RAM is the old one until the town map is built again (not packed till then). */
void l1_forget(void) { g_ready = 0; }

/* Replaces the acre setup call (0x57bc20: acre->layer0, acre->layer1) at the three town-map builders. */
void l1_link(u32 *acre, u32 *l0, u32 *l1) {
    acre[1] = (u32)l0; acre[2] = (u32)l1;
    if (!SAVE) return;
    int off = (u8 *)l0 - TOWN_L0;
    if (off < 0 || (off & 0x3FF) || (off >> 10) >= 20) return;
    if (off == 0) {                                          /* once per build: is the save copy someone else's? */
        L1Hdr *h = side();
        u32 s = (h->magic == L1_MAGIC) ? h->stamp : 0xFFFFFFFFu;
        if (s != g_stamp || !g_ready || town_key() != g_town) l1_unpack();   /* another save's: its own tops */
        g_ready = 1;
    }
    acre[2] = (u32)L1MAP[off >> 10];
}

/* -> 1 when tile (x, y) has an item on top in the map but no actor for it (a move would wipe it) */
int c_l1_get(void *grid, int x, int y, u32 layer);
int l1_orphan(int x, int y) {
    unsigned c = x - 16u, r = y - 16u;
    if (!g_ready || c >= 80 || r >= 64) return 0;
    u32 v = L1MAP[(r >> 4) * 5 + (c >> 4)][(r & 15) * 16 + (c & 15)] & 0x7fff;
    if (v == 0x7ffe || v == 0x7ffc) return 0;                     /* empty; a stray filler may be wiped */
    return c_l1_get(0, x, y, 1) < 0;
}

/* ---- layer-1 occupancy grid for the town (the stock one is 16x16) ------------------------------- */
static int l1_idx(int x, int y) { unsigned c = x - 16, r = y - 16; return (c < 80 && r < 64) ? (int)(r * 80 + c) : -1; }
static int slot_of(void *a) { for (int i = 0; i < 0x30; i++) if (SLOTS[i] == a) return i; return -1; }
void l1_reset(void) { for (int i = 0; i < 64 * 80; i++) L1GRID[i] = 0xff; }
int c_l1_get(void *grid, int x, int y, u32 layer) {
    int i = l1_idx(x, y);
    if (i < 0 || L1GRID[i] == 0xff) return -1;
    u8 *a = SLOTS[L1GRID[i]];
    if (!a || a[0x7b4] != 1) { L1GRID[i] = 0xff; return -1; }    /* stale cell */
    return L1GRID[i];
}
int c_l1_set(void *grid, void *a, int x, int y, u32 layer) {
    int i = l1_idx(x, y), s = slot_of(a);
    if (i < 0 || s < 0) return 0;
    L1GRID[i] = (u8)s; return 1;
}
int c_l1_clr(void *grid, void *a, int x, int y, u32 layer) {
    int i = l1_idx(x, y);
    if (i < 0) return 0;
    L1GRID[i] = 0xff; return 1;
}

/* ---- placing on top: the pocket menu's "place" goes the indoor way when a table top is free ---- */
#define place_find  FN(0x691754, int, void *, void *, int)    /* (out placement, Item*, 1) -> 0 = ok */
#define spawn_place FN(0x6904b4, int, void *)
int place_mode_fresh(void);                                    /* outdoor.c */
int c_place_gate(int mask, int room, u16 *item) {
    int r = room_flag(mask, room);                            /* stock: flag 8 (indoor) */
    if (r || !village() || !place_mode_fresh() || FN(0x2fc900, int, void)()) return r;
    u16 it[2] = { (u16)(item[0] & 0x7fff), 0 };
    if (!FN(0x30b654, int, void *)(it)) return 0;              /* only what can be placed in a room */
    u8 out[12];
    if (place_find(out, item, 1) != 0 || out[7] != 1) return 0;   /* not onto a table: the usual Display */
    U32(MAILBOX + 0x40) = 0;                                   /* Display handled here */
    return 1;                                                  /* -> the indoor place path */
}
int c_place_spawn(u16 *pl) {
    if (village()) pl[0] |= 0x8000;                            /* PLACED_MARK, like every displayed piece */
    return spawn_place(pl);
}

/* ---- facing of an item on top: its table's facing plus its own ----------------------------------- */
int c_yaw(u8 *a) {
    s16 yaw = *(s16 *)(a + 0x2e);
    s16 ps = *(s16 *)(a + 0x60c);
    if (a[0x7b4] == 1 && ps >= 0 && ps < 0x30 && SLOTS[ps])
        yaw = (s16)(*(s16 *)(SLOTS[ps] + 0x2e) + *(s16 *)(a + 0x60e));
    return yaw;
}

/* ---- pickup (replaces the outdoor pickup call at 0x67824c) -------------------------------------- */
#define outdoor_pick  FN(0x660a4c, int, void *, int, int, int, int, int)
#define ftr_in_front  FN(0x691210, int, void *, int)
#define ftr_slots     FN(0x4ea048, void *, void)
#define ftr_actor_at  FN(0x4e958c, u8 *, void *, int)
#define ftr_index_of  FN(0x7455cc, int, void *, void *)
#define front_point   FN(0x7635c4, void, void *, void *)
#define world_tile    FN(0x3171b4, void, int *, int *, void *)
#define grid_get      FN(0x4e0cb0, void *, void)
#define grid_actor    FN(0x4e9a28, u8 *, void *, int, int, int)
#define base_has_top  FN(0x750ed0, int, void *)
#define variant_norm  FN(0x6ba62c, void, void *)
#define save_by_index FN(0x2fe8a8, u8 *, int)
#define pocket_free   FN(0x7241b0, int, void *)
#define item_pockets  FN(0x769840, int, void *)
#define set_state     FN(0x64d0b8, int, void *, int, int, int)
int ftr_on_map(u8 *a);                                         /* outdoor.c */
int c_pick(u8 *pl, int a1, int a2, int a3, int s0, int query) {
    u8 *rec = pl + 0xba4, *a = 0;
    int idx = ftr_in_front(rec, 0);
    if (idx >= 0) a = ftr_actor_at(ftr_slots(), idx);
    if (!a) {
        float v[3]; int tx, ty;
        front_point(pl, v); world_tile(&tx, &ty, v);
        void *g = grid_get();
        a = grid_actor(g, tx, ty, 1);                          /* something on top first */
        if (!a) a = grid_actor(g, tx, ty, 0);
    }
    if (!a || a[0x5ec] == 3 || !(*(u16 *)(a + 0x5e4) & 0x8000)) return outdoor_pick(pl, -1, -1, 0, 0, query);
    if (sell_is(*(u16 *)(a + 0x5e4))) return 0;                /* the sell box stays by Re-Tail */
    if (a[0x5f8] != 2) return 0;                               /* busy */
    if (FN(0x2fc900, int, void)()) return 0;                   /* others in the session: not synced, so not here */
    if (!ftr_on_map(a)) { if (!query) FN(0x5204b0, void, void *)(a); return 0; }   /* built over: only the actor */
    int layer = a[0x7b4];
    if (layer == 0 && base_has_top(a)) return 0;               /* take what is on it first, as indoors */
    if (query) return 1;
    for (int i = 0; i < 3; i++) ((u32 *)rec)[i] = *(u32 *)(a + 0x554 + 0x10 * i);
    u32 item = *(u32 *)(a + 0x5e4) & ~0x8000u;
    *(u32 *)(rec + 0xc) = item; *(u32 *)(rec + 0x10) = item;
    *(u32 *)(rec + 0x14) = layer ? 0 : 0x41a00000;             /* 0.0 / 20.0 */
    rec[0x18] = (u8)layer; rec[0x19] = (u8)layer;
    variant_norm(rec + 0x10);
    int index = ftr_index_of(ftr_slots(), a);
    if (index < 0) return 0;
    *(s32 *)(pl + 0xba0) = index;
    u8 *p = save_by_index(pl[0x1ac]);
    if (p && pocket_free(p + 0x6bd0) < 0 && item_pockets(rec + 0x10)) {
        sys_msg(pl, 0x18, 0, rec);                             /* pockets full */
        return 1;
    }
    return set_state(pl, 0x43, 0, 0);
}

/* ---- initial on/off state of a piece spawned from the town map ------------------------------------
   Indoors it comes from the room's saved on/off bitmap; the town has none, so the lookup answered "off":
   lamps came back unlit, gyroids switched off, hats on their stands and clothes on mannequins invisible
   (those are only drawn while "on"). In the town use the item's default, as Display does. */
u8 *onoff_actor;
#define onoff_stock  FN(0x582b1c, int, int, int, int, int)
#define item_record  FN(0x5361a8, u8 *, void *)
int c_onoff(int x, int y, int layer, int room) {
    if (!village() || !onoff_actor) return onoff_stock(x, y, layer, room);
    u8 *rec = item_record(onoff_actor + 0x5e4);
    return rec ? !(rec[0x1d] & 1) : 0;
}

/* ---- gyroid songs in the town ----------------------------------------------------------------------
   A gyroid's dance follows its song, and the songs (sound group 0x6000006: wave archive plus one sequence
   per gyroid, about 1 MB) are only loaded for house rooms. Once per town visit: make a sound slot for it
   (slot 3, from the stage's sound heap if it has room, else StageHeap) and load the group; when it is in,
   restart the gyroids that gave up waiting for their song. */
#define SDM        (*(u8 **)0x94cd20)
#define SLOTH(s)   (*(void **)(SDM + 0x14 + 4 * (s)))
#define FTRMGR     (*(u32 *)0x94f310)
enum { GY_SLOT = 3, GY_SIZE = 0x108000, GY_SIZE_BIG = 0x1F0000 };
/* Groups loaded into slot 3, one after another: gyroid songs (0x6000006), then the house main group
   (0x6000005), which holds the instruments for furniture slide/rotate sounds and a few other furniture
   sounds (work/findings/move_sounds.md). The second only if the big slot could be made. */
static const u32 gy_groups[2] = { 0x6000006, 0x6000005 };
static int gy_group, gy_ngroups;
static u32 gy_mgr; static int gy_step, gy_timer;
static int heap_room(void *h) { return h ? (*(int (**)(void *, int))(*(u32 *)h + 0x40))(h, 0x20) : 0; }
#define SLOT_STATE(s) (*(u8 *)(SDM + 0x2c + (s) * 0x18 + 0xc))
#define SLOT_ID(s)    (*(u32 *)(SDM + 0x2c + (s) * 0x18 + 0x14))
void gyroid_tick(void) {
    if (!SDM || !FTRMGR) return;
    if (gy_mgr != FTRMGR) { gy_mgr = FTRMGR; gy_step = 0; gy_timer = 0; }   /* a new visit to the town */
    switch (gy_step) {
    case 0:                                     /* let the scene's own sound set-up and clean-up finish first */
        if (++gy_timer < 90) break;
        if (!SLOTH(GY_SLOT)) {                  /* the game deletes slots 2..4 when a scene ends: make it anew */
            void *par = *(void **)0x952c98;                      /* SoundExtStageHeap */
            u32 size = GY_SIZE_BIG;
            if (heap_room(par) < (int)size + 0x40) par = *(void **)0x952c3c;   /* StageHeap */
            if (heap_room(par) < (int)size + 0x40) size = GY_SIZE;            /* gyroids only */
            if (heap_room(par) < (int)size + 0x40) { gy_step = 9; break; }
            void *h = FN(0x2fd108, void *, u32, void *, u32)(0x30, par, 0x20);
            SLOTH(GY_SLOT) = FN(0x12c048, void *, void *, u32, void *)(h, size, par);
            if (!SLOTH(GY_SLOT)) { gy_step = 9; break; }
            SLOT_STATE(GY_SLOT) = 0;            /* a request record left from a heap that no longer exists */
            gy_ngroups = (size == GY_SIZE_BIG) ? 2 : 1;
        } else if (!gy_ngroups) gy_ngroups = 1;
        gy_group = 0; gy_step = 1; gy_timer = 0;
        break;
    case 1:                                     /* request the next group (one request at a time per slot) */
        if (!FN(0x71d2e4, int, void *, int)(SDM, GY_SLOT)) {
            FN(0x2bc94c, int, void *, u32, int)(SDM, gy_groups[gy_group], GY_SLOT);
            gy_step = 2; gy_timer = 0;
        }
        break;
    case 2:                                     /* wait until it is in, then the next one */
        if (!SLOTH(GY_SLOT)) { gy_step = 0; break; }
        if (SLOT_STATE(GY_SLOT) == 3 && SLOT_ID(GY_SLOT) == gy_groups[gy_group]) {
            if (++gy_group < gy_ngroups) gy_step = 1; else gy_step = 3;
            gy_timer = 0;
        } else if (SLOT_STATE(GY_SLOT) == 4 || ++gy_timer > 900) {
            gy_step = gy_group ? 3 : 9;         /* the house group failed: keep the gyroid songs */
        }
        break;
    case 3:                                     /* twice a second: restart gyroids still waiting for their song */
        if (!SLOTH(GY_SLOT)) { gy_step = 0; gy_timer = 0; break; }
        if (++gy_timer < 30) break;
        gy_timer = 0;
        for (int i = 0; i < 0x30; i++) {
            u8 *a = SLOTS[i];
            if (a && *(u16 *)(a + 0xc) == 0xCB && a[0x5f8] == 2 && a[0x834] == 1 && *(s16 *)(a + 0x858) < 0 && *(u32 *)(a + 0x300))
                (*(int (**)(void *, int, int, int))(*(u32 *)a + 0x98))(a, 1, -1, -1);
        }
        break;
    }
}

/* ---- wardrobes and dressers in the town ------------------------------------------------------------
   A press on storage furniture starts the player's "check object" mode 2, which sends events 3 and 4 to the
   chest and waits for it. The chest (ModuleFtr) ignores event 4 outside houses, so the player waited
   forever. Answer it here: put the chest on its open path (as its own handler does), and take the town map
   down so the closet menu the chest requests can appear; bring the map back when the closet closes.
   Research: work/findings/outdoor_wardrobe.md */
#define G_TABCMD   0x94fd14   /* tab bar command (0 out, 1 in, 2 in + map) */
#define G_PANEL    0x94fd15   /* town map (0 take down, 1 create) */
#define chest_release FN(0x52c790, int, void *)
#define mode_active_  FN(0x3170f8, int, int, int)
#define menu_can_open_ FN(0x6d1d40, int, void)
enum { W_IDLE, W_WAIT_MENU, W_MENU };
static struct { s32 state, timer; } ward;
void bottom_down(void); void bottom_up(void);
void sell_begin(u8 *actor);                                  /* blob/sellbox.c */
/* Lets the check go without a word to the bottom screen, for a chest that opens nothing of its own. BsMenuMgr (FUN_006d4190) steps mgr
   +0x42 while mode 2 waits with +0x1a other than 2: 0 to 1 and 2, then 3 and 0 when it stops. BsMenuMain hides tabs and map at 1 and
   brings them back at 3. There is no step out of 1, so a chest released here, +0x1a = 1 for the one frame the wait stage then
   lasts, left it at 1: tabs and map gone and the save menu refused until the next check, one frame again, walked it on. +0x1a = 2 is
   the same to the wait (FUN_0018973c), and the end (FUN_00189648) only skips event 0xe, for a chest that was open, and this call. */
static void chest_done(void) {
    u8 *mode = *(u8 **)(0x9516a0 + 0xc);
    if (mode) mode[0x1a] = 2;
    FN(0x52d0dc, void, void)();
}
void c_chest_event(u8 *actor, int ev) {
    if (ev != 4 || !actor || *(volatile u16 *)(actor + 0xc) != 0xC7 || !village()) return;
    if (actor[0x835] != 0) return;                                  /* the chest reacted itself */
    u8 *mgr = (u8 *)U32(0x94fd3c);
    int busy = ((int (*)(void *))((u32 *)*(u32 *)actor)[0xf0 / 4])(actor);
    if (busy || !mgr || !menu_can_open_() || ward.state != W_IDLE) { chest_release(actor); return; }
    if (sell_is(*(u16 *)(actor + 0x5e4))) { chest_done(); sell_begin(actor); return; }   /* the sell box has its own screen */
    actor[0x835] = 1;                                               /* the chest's open path */
    bottom_down();                                                  /* tabs out, map down (as BsMenuMain) */
    ward.state = W_WAIT_MENU; ward.timer = 0;
}
/* The bottom screen's tabs and town map: taken down (as BsMenuMain does for a menu) and brought back. */
void bottom_down(void) {
    u8 *mgr = (u8 *)U32(0x94fd3c);
    U8(G_TABCMD) = 0;                                               /* tabs out, map down */
    if (mgr && U32(mgr + 0x1e4)) U8(G_PANEL) = 0;
    else U32(0x94fd58) = (U32(0x94fd58) & ~2u) | 4;
}
void bottom_up(void) {
    u8 *mgr = (u8 *)U32(0x94fd3c), *tab = mgr ? (u8 *)U32(mgr + 0x1e0) : 0;
    if (mgr && U32(mgr + 0x1e4) == 0) { U8(G_PANEL) = 1; U8(G_TABCMD) = 2; }   /* map and tabs back */
    else if (tab && U32(tab + 0x20) == 0x6d5128) U8(G_TABCMD) = 1;
}
static void wardrobe_restore(void) {
    bottom_up();
    ward.state = W_IDLE;
}
void wardrobe_tick(void) {
    switch (ward.state) {
    case W_WAIT_MENU:
        if (U8(0x94fd0c + 2) == 3 || U32(0x98c500)) { ward.state = W_MENU; break; }   /* closet spawned */
        if (!mode_active_(2, 0) || ++ward.timer > 600) {
            if (U8(0x94fd0c + 2) == 2) U8(0x94fd0c + 2) = 1;        /* cancel a request that never spawned */
            wardrobe_restore();
        }
        break;
    case W_MENU:
        if (menu_can_open_()) wardrobe_restore();                   /* closet closed */
        break;
    }
}
