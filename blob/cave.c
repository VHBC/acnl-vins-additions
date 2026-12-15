/* The secret waterfall room ("the cave").

   No new room ID: the cave borrows the local player's own LEFT room scene (PlayerHouseN_Left, room 7 + 6N; its shell
   idr_room_1W_8_e has the doorway on the east wall, so the cave is entered from the right; the user's choice after
   the first build used the basement and its stairs). A room's
   whole contents are one 0x302-byte record in the save (flags incl. size and light, 10x10 floor items, 8x8 table
   tops, wallpaper, floor, music; vapecord's ACNL_Room), the basement's at
   save + 0x5D900 + N * 0x1228 + 0x18 + 2 * 0x302. So:
   - going in: the real basement record is put aside, the cave's record goes into its place, then a room warp
     (FUN_00304c68, as vapecord's room warper) into the basement scene. The game then runs it as the player's own
     room: placing, moving, storage, everything works as at home.
   - every room change goes through FUN_005b5b78 (mgr, room, pos, rot, ...); while in the cave, leaving to any other
     room (the stairs) is turned into a warp to the town at the spot the player went in from.
   - the furniture itself is NOT read from the record when the room is entered: every house room has a map object
     (FUN_002fe7cc(room - 1), built when the save loads) whose 16x16 item layers (map +0x30 floor, +0x34 table tops,
     0x400 bytes each) the room runs on. So those two layers are swapped too (measured live 2026-11-06: the cave showed
     the real basement's furniture with only the record swapped).
   - once the player is out (another room, no change pending) record and layers are taken back into the cave buffer
     and the real basement goes back. A save made while inside writes the real basement (cave_stage, around every save
     staging copy), the cave itself lives in data:/vins_cave.dat (written whenever the game commits a save).
   Milestone 1: entered from the debug menu; rocks, waterfall entry, darkness and the fixed look come next. */
#include "game.h"
#include "cave_col.h"                                    /* tools/build_cave_tex.py: the 8x8 shell's walk collision */

#define save_write   FN(0x1b8e44, int, const char *, int, const void *, u32, int)
#define save_read    FN(0x1b8b74, int, const char *, int, void *, u32)
#define SAVE_BUF     (*(u8 *volatile *)0x95bf74)          /* = save file offset 0 */
#define room_id      FN(0x2f74c8, int, void)
#define local_index  FN(0x2ff8b0, int, int)               /* (4): the local player's save slot */
#define room_warp    FN(0x304c68, int, int, int, int, int) /* (room, 1, 1, 0) */
#define map_of       FN(0x2fe7cc, u8 *, int)              /* map object of room + 1 */
#define LAYER        0x400                                /* one 16x16 item layer */
#define house_of     FN(0x30fbb4, u8 *, u8 *, int)        /* (save + 0x5D900, slot) -> that player's house */
#define room_vsize   FN(0x6fae98, u32, u8 *, int)          /* (house, room index) -> size code from the record */
#define MAP_VSIZE    0x50                                 /* map object: cached size code (vapecord RoomData.visualSize;
                                                             set when the save loads, so a swapped record alone kept the
                                                             left room's 4x4: user screenshot 2026-11-06) */
#define ROOM_INDEX   4                                    /* left */
#define col_of       FN(0x75291c, u8 *, u8 *, int, int)   /* (map, 0, 0) -> acre 0's collision block; the grid is
                                                             at +0x1c (FUN_006a92f4 copies there; at +0 the cave's
                                                             grid sat 14 cells off: player stuck, 2026-11-06) */
#define COL_GRID     0x1c
#define jmp_res      FN(0x304530, void *, void)
#define jmp_of       FN(0x1c2074, u8 *, void *, u32)       /* (jmp_res(), model ID) -> its grid in Bg/Data/idr_jmp.bin */
#define COL          0xa00                                /* (the map builder FUN_006a6408 copies it at save load:
                                                             0x6a6678..0x6a669c; it does not follow +0x50, so the
                                                             cave walked like 4x4 in an 8x8 look). jmp_of() is 0
                                                             once the save has loaded (the file is gone again):
                                                             the grid comes with the mod instead (cave_col.h). */
#define SHELL_NAMES  ((const char **)0x94e4c4)            /* acre / room model names by model ID ("Bg/Indoor/Models/
                                                             %s.bcres"); the cave's shell has no window: idr_cave */
#define NEXT_ROOM    (*(volatile u8 *)(*(u32 *)0x2f74d4 + 3))   /* 0xa5 = no change pending */

#define REC          0x302
#define HOUSE0       0x5D900
#define HOUSE_SIZE   0x1228
#define BF_REC       (0x18 + 4 * REC)                     /* house room 4 = left (0 mid, 1 2F, 2 BF, 3 right, 5 back) */
#define CAVE_WALL    0x23aa                               /* dig-site wall (wall_stratum: rock layers, fossils) */
#define CAVE_FLOOR   0x241c                               /* mossy carpet */
#define CAVE_PATH    "/vins_cave.dat"
#define CAVE_MAGIC   0x56414356                           /* "VCAV" */

int orig_room_go(void *mgr, int room, float *pos, s16 *rot, u32 p5, u32 p6, u32 p7, u32 p8, u32 p9);   /* start.S */
void stones_arriving(void);                                  /* stones.c */
void vui_status(const char *s);

static struct { u32 magic, version; u8 rec[REC]; u8 pad[2]; u8 layer[2][LAYER]; } cave;
static u8 real[REC], tmp[REC], real_layer[2][LAYER];
static u32 real_vsize;

/* The cave's own wallpaper and floor (the user's art, tools/build_cave_tex.py -> romfs Item/Model/Vins/): while the
   cave is in, the two stock items it uses load from there instead (items.c item_models = the game's item -> model
   name table, "Item/Model/<name>.bcres"); everywhere else they stay the stock dig-site wall and mossy carpet. */
extern const char *item_models[];
static const char *real_model[2]; static int models_in;
static const char *real_shell; static u32 shell_id;
static void shell_swap(u32 model) {                          /* model ID: the cave's shell in; 0: back */
    if (shell_id) { SHELL_NAMES[shell_id] = real_shell; shell_id = 0; }
    if (model == CAVE_SHELL_ID) { real_shell = SHELL_NAMES[model]; SHELL_NAMES[model] = "idr_cave"; shell_id = model; }
}
static void models_swap(int in) {
    static const u16 ids[2] = { CAVE_WALL, CAVE_FLOOR };
    static const char *const ours[2] = { "Vins/cave_wall", "Vins/cave_floor" };
    if (in == models_in) return;
    for (int i = 0; i < 2; i++) {
        if (in) { real_model[i] = item_models[ids[i] - 0x2000]; item_models[ids[i] - 0x2000] = ours[i]; }
        else item_models[ids[i] - 0x2000] = real_model[i];
    }
    models_in = in;
}
static u8 real_col[COL]; static int col_saved;
enum { CV_OFF, CV_REQ, CV_IN };
static int cv_state, cv_slot, cv_wait;
static float cv_pos[3];
static s16 cv_rot[3];

static void copy(void *d, const void *s, u32 n) { u8 *a = d; const u8 *b = s; while (n--) *a++ = *b++; }
static u8 *bf(int slot) { return SAVE_BUF + HOUSE0 + slot * HOUSE_SIZE + BF_REC; }
static int cave_room(void) { return 7 + 6 * cv_slot; }
static void take_out(int restore);
static u8 *layer(int i) { u8 *m = map_of(cave_room() - 1); return m ? *(u8 **)(m + 0x30 + 4 * i) : 0; }

static void fresh(void) {                                   /* an empty 8x8 cave */
    u8 *r = cave.rec;
    for (int i = 0; i < REC; i++) r[i] = 0;
    r[0x1d] = 0xff; r[0x1e] = 4;                              /* (as unused rooms) size 4 = 8x8 */
    for (int i = 0x22; i < 0x62; i++) r[i] = 0xff;           /* the two active-state bitmaps, as unused rooms */
    for (int i = 0; i < 100 + 64 + 4; i++) *(u32 *)(r + 0x62 + i * 4) = 0x7ffe;
    *(u32 *)(r + 0x2f2) = CAVE_WALL; *(u32 *)(r + 0x2f6) = CAVE_FLOOR;
    for (int l = 0; l < 2; l++) for (int i = 0; i < LAYER / 4; i++) ((u32 *)cave.layer[l])[i] = 0x7ffe;
    cave.pad[0] = cave.pad[1] = 0;                           /* (the "set up" bits, below) */
    cave.magic = CAVE_MAGIC; cave.version = 2;
}

void cave_load(void) {                                      /* a save was loaded (design.c dsn_load) */
    cv_state = CV_OFF;                                       /* (the buffer holds the real room again) */
    models_swap(0);
    shell_swap(0);
    if (save_read(CAVE_PATH, 0, &cave, sizeof cave) != 1 || cave.magic != CAVE_MAGIC || cave.version != 2) fresh();
}
void cave_save(void) {                                      /* the game commits its save (design.c dsn_save) */
    if (cave.magic != CAVE_MAGIC) fresh();
    if (cv_state == CV_IN && SAVE_BUF) take_out(0);
    save_write(CAVE_PATH, 0, &cave, sizeof cave, 0);
}
void cave_stage(int begin) {                                /* around every save staging copy: the real basement */
    if (cv_state != CV_IN || !SAVE_BUF) return;
    if (begin) { copy(tmp, bf(cv_slot), REC); copy(bf(cv_slot), real, REC); }
    else copy(bf(cv_slot), tmp, REC);
}

int cave_request(void) {                                    /* debug menu: 0 ok, < 0 why not */
    if (cv_state != CV_OFF) return -1;
    if (room_id() != 0) return -2;
    cv_state = CV_REQ; cv_wait = 0;
    return 0;
}

static void take_out(int restore) {                         /* the live cave -> buffer; restore: the real basement back */
    copy(cave.rec, bf(cv_slot), REC);
    for (int l = 0; l < 2; l++) if (layer(l)) copy(cave.layer[l], layer(l), LAYER);
    if (!restore) return;
    copy(bf(cv_slot), real, REC);
    for (int l = 0; l < 2; l++) if (layer(l)) copy(layer(l), real_layer[l], LAYER);
    u8 *m = map_of(cave_room() - 1);
    if (m) *(u32 *)(m + MAP_VSIZE) = real_vsize;
    if (m && col_saved && col_of(m, 0, 0)) copy(col_of(m, 0, 0) + COL_GRID, real_col, COL);
    col_saved = 0;
    models_swap(0);
    shell_swap(0);
}

/* The cave's own pieces, put in once (the user, 2026-11-07): the custom furniture "moon_slab" in the middle of the
   room and "moon_statue" two tiles north of it (first one; the user asked for two) (the user's own pieces; their item IDs are per save, so looked up by
   folder). The floor of the 8x8 shell (idr_room_1W_8_e) is tiles x 4..11, y 5..12 of the room's 16x16 item layer
   (Bg/Data/idr_jmp.bin attr 0x0e; back wall row 4, doorway (12, 10..11)). A tile already taken: the nearest free
   one. Done once each (bits in cave.pad[0], saved with the cave), so moving or taking them away sticks. */
#define SEED_SLAB    1
#define SEED_STATUE  2
#define SEED_BACK2   4                                         /* the statue two tiles back (moved once if it was one) */
u32 custom_item_of(const char *folder);                      /* items.c */
static int floor_free(int x, int y) {
    if (x < 4 || x > 11 || y < 5 || y > 12) return 0;
    return (((u32 *)cave.layer[0])[y * 16 + x] & 0xffff) == 0x7ffe;
}
static int put_near(int x, int y, u32 id, int *px, int *py) {   /* -> 1 put (at *px, *py) */
    for (int r = 0; r < 8; r++)
        for (int dy = -r; dy <= r; dy++) for (int dx = -r; dx <= r; dx++) {
            if ((dx < 0 ? -dx : dx) != r && (dy < 0 ? -dy : dy) != r) continue;   /* the ring at distance r */
            if (!floor_free(x + dx, y + dy)) continue;
            ((u32 *)cave.layer[0])[(y + dy) * 16 + x + dx] = id & 0xffff;
            *px = x + dx; *py = y + dy;
            return 1;
        }
    return 0;
}
static int find_item(u32 id, int *px, int *py) {             /* -> 1: the first tile of the floor holding id */
    for (int y = 5; y <= 12; y++) for (int x = 4; x <= 11; x++)
        if ((((u32 *)cave.layer[0])[y * 16 + x] & 0x7fff) == (id & 0x7fff)) { *px = x; *py = y; return 1; }
    return 0;
}
static void seed(void) {
    int sx = 7, sy = 9, qx, qy;
    u32 slab = custom_item_of("moon_slab"), statue = custom_item_of("moon_statue");
    if (!(cave.pad[0] & SEED_SLAB)) {
        if (slab && put_near(7, 9, slab, &sx, &sy)) cave.pad[0] |= SEED_SLAB;
    } else if (slab) find_item(slab, &sx, &sy);
    if (!(cave.pad[0] & SEED_STATUE)) {
        if (statue && put_near(sx, sy - 2, statue, &qx, &qy)) cave.pad[0] |= SEED_STATUE | SEED_BACK2;
    } else if (!(cave.pad[0] & SEED_BACK2) && slab && statue) {   /* placed one back by the first build: one more */
        int bx, by;
        u32 *g = (u32 *)cave.layer[0];
        if (find_item(slab, &bx, &by) && find_item(statue, &qx, &qy) && qx == bx && qy == by - 1 && floor_free(bx, by - 2)) {
            g[(by - 2) * 16 + bx] = g[qy * 16 + qx];
            g[qy * 16 + qx] = 0x7ffe;
        }
        cave.pad[0] |= SEED_BACK2;
    }
}

static void enter_at(const float *ret, s16 yaw) {           /* in; the way out leads to ret, facing yaw */
    if (!SAVE_BUF) { cv_state = CV_OFF; return; }
    if (cave.magic != CAVE_MAGIC) fresh();
    cv_slot = local_index(4) & 3;
    if (!layer(0) || !layer(1)) { cv_state = CV_OFF; return; }
    seed();
    for (int i = 0; i < 3; i++) cv_pos[i] = ret[i];
    cv_rot[0] = cv_rot[2] = 0; cv_rot[1] = yaw;
    copy(real, bf(cv_slot), REC);
    *(u32 *)(cave.rec + 0x2f2) = CAVE_WALL; *(u32 *)(cave.rec + 0x2f6) = CAVE_FLOOR;   /* the fixed cave look */
    cave.rec[0x1e] = 4;                                      /* 8x8 */
    copy(bf(cv_slot), cave.rec, REC);
    for (int l = 0; l < 2; l++) { copy(real_layer[l], layer(l), LAYER); copy(layer(l), cave.layer[l], LAYER); }
    u8 *m = map_of(cave_room() - 1);
    real_vsize = *(u32 *)(m + MAP_VSIZE);
    u32 model = room_vsize(house_of(SAVE_BUF + HOUSE0, cv_slot), ROOM_INDEX) & 0xffff;
    *(u16 *)(m + MAP_VSIZE) = model;                         /* acre 0's model ID: the 8x8 shell */
    u8 *col = col_of(m, 0, 0);
    if (col) col += COL_GRID;
    col_saved = 0;
    if (col && model == CAVE_SHELL_ID) { copy(real_col, col, COL); copy(col, cave_col, COL); col_saved = 1; }
    shell_swap(model);
    models_swap(1);
    cv_state = CV_IN;
    if (!room_warp(cave_room(), 1, 1, 0)) {                  /* refused: undo */
        copy(bf(cv_slot), real, REC);
        for (int l = 0; l < 2; l++) copy(layer(l), real_layer[l], LAYER);
        *(u32 *)(m + MAP_VSIZE) = real_vsize;
        if (col_saved) copy(col, real_col, COL);
        col_saved = 0;
        models_swap(0);
        shell_swap(0);
        cv_state = CV_OFF;
    }
}
static int cv_fall;                                          /* entered by the waterfall (stones.c): out the same way */
static void enter(u8 *pl) { cv_fall = 0; enter_at((float *)(pl + 0x14), 0); }
/* The stepping stones' last hop (stones.c): straight in, back out on the bank (ret, facing away from the fall). */
int cave_from_fall(const float *ret, s16 yaw) {
    if (cv_state != CV_OFF || room_id() != 0 || NEXT_ROOM != 0xa5) return 0;
    cv_fall = 1;
    enter_at(ret, yaw);
    return cv_state == CV_IN;
}

/* ---- dark and damp: a water roar and drips while inside ----------------------------------------------
   Sounds start like the game's room ambiences (FUN_001d7f24): FUN_006b1d88(*0x94d080, &handle, id) starts one into a
   handle (the sound clears the handle itself when it ends, so a handle is never zeroed by hand), FUN_004c5110(sound,
   frames, s0 = volume) moves its volume (the rain does it this way), FUN_00136e58(sound, frames) stops it.
   Only sounds whose data is always loaded in a house play here: GROUP_STATIC (0) and GROUP_HOUSE (5). The town's own
   SE_ENV_WATERFALL is in GROUP_VILLAGE / ISLAND / DOWNTOWN / AUTOCAMP, not loaded in rooms. */
#define SND          (*(void **)0x94d080)
#define snd_start    FN(0x6b1d88, void, void *, u32 *, u32)
#define snd_vol      FN(0x4c5110, void, u32, int, float)
#define snd_stop     FN(0x136e58, void, u32, int)
#define SE_WATERFALL 0x1000786                           /* the town's waterfall: plays here (user-tested 2026-11-06) */
#define SE_LEAK_BUCKET 0x10008b7                         /* leaky bucket furniture drips (user's pick) */
#define ROAR_VOL     0.55f                                /* as auditioned: a muffled waterfall behind the wall */
#define DRIP_VOL     1.0f
static u32 roar_h, drip_h, amb_rng;
static int amb_on, amb_t, drip_t;
u32 cave_roar_id = SE_WATERFALL;                          /* (the debug page can change it for this session) */
/* Music (the user, 2026-11-07): their "Waterfall Room ost", quiet and looping under the roar and the drips. It is the
   game's stream STRM_SE_FUR_MNH_MEAT_IT (sound 0x10000e2: player 7, stereo, archive volume 40) with its file replaced
   (romfs Sound/stream/, tools/build_cave_music.py): the Italian voice of the Monster Hunter meat furniture, which
   the USA game never plays (FUN_002d2684 picks it by FUN_005d46dc, which gives only EN / FR / ES for region 1).
   Streams need no sound group, so it plays in a room. Stopped by something while inside: again 2 s later. */
#define MUSIC_ID     0x10000e2
static const float music_vols[] = { 0.25f, 0.35f, 0.5f, 0.7f, 1.0f };
static int music_v = 2;                                    /* 0.5: about 5 dB under the quietest room music */
static u32 music_h;
static int music_t;
static u32 rnd(void) { amb_rng ^= amb_rng << 13; amb_rng ^= amb_rng >> 17; amb_rng ^= amb_rng << 5; return amb_rng; }
static void play(u32 *h, u32 id, int fade, float vol) {
    if (!SND) return;
    snd_start(SND, h, id);
    if (*h) { snd_vol(*h, 0, fade ? 0.0f : vol); if (fade) snd_vol(*h, fade, vol); }
}
static void amb_tick(void) {
    int in = cv_state == CV_IN && room_id() == cave_room() && NEXT_ROOM == 0xa5;
    if (!in) {
        if (amb_on && roar_h) snd_stop(roar_h, 30);          /* leaving: fade out with the screen */
        if (amb_on && drip_h) snd_stop(drip_h, 30);
        if (amb_on && music_h) snd_stop(music_h, 30);
        amb_on = 0; amb_t = 0;
        return;
    }
    if (!amb_rng) amb_rng = 0x2545f491u ^ (u32)cv_pos[0] ^ ((u32)cv_pos[2] << 9);
    if (!amb_on) {                                            /* just arrived: let the room's own sounds set up */
        if (++amb_t < 20) return;
        play(&roar_h, cave_roar_id, 90, ROAR_VOL);
        play(&music_h, MUSIC_ID, 120, music_vols[music_v]);   /* fades in over 2 s */
        amb_on = 1; drip_t = 60 + rnd() % 120; music_t = 0;
        return;
    }
    if (music_h) music_t = 0;
    else if (++music_t >= 120) { music_t = 0; play(&music_h, MUSIC_ID, 120, music_vols[music_v]); }
    if (drip_h) return;                                       /* the drips still going (it clears its own handle) */
    if (--drip_t <= 0) {                                      /* then a pause of 1.5 - 6 s and again */
        play(&drip_h, SE_LEAK_BUCKET, 0, DRIP_VOL);
        drip_t = 90 + rnd() % 270;
    }
}

/* Debug page: the music's volume, the next step (heard at once if it is playing) -> its percent. */
int cave_music_pct(void) { return (int)(music_vols[music_v] * 100.0f + 0.5f); }
int cave_music_step(void) {
    music_v = (music_v + 1) % (int)(sizeof music_vols / sizeof music_vols[0]);
    if (music_h) snd_vol(music_h, 20, music_vols[music_v]);
    return cave_music_pct();
}

/* Debug page: hear candidates anywhere (loops toggle on / off). */
static u32 aud_h; static int aud_i = -1;
int cave_audition(u32 id, int loop, int row) {               /* -> 1 now playing, 0 stopped */
    if (loop && aud_i == row && aud_h) { snd_stop(aud_h, 20); aud_i = -1; return 0; }
    if (aud_h && aud_i >= 0) snd_stop(aud_h, 10);
    play(&aud_h, id, 0, loop ? ROAR_VOL : 1.0f);
    aud_i = loop ? row : -1;
    return 1;
}

void cave_tick(u8 *pl) {                                    /* local player, every frame (main.c) */
    amb_tick();
    if (cv_state == CV_REQ) {
        if (room_id() != 0 || NEXT_ROOM != 0xa5) { cv_state = CV_OFF; return; }
        if (pl[0x1a9] != 6) { cv_wait = 0; return; }        /* idle, the menu box gone */
        if (++cv_wait >= 20) enter(pl);
        return;
    }
    if (cv_state == CV_IN && room_id() != cave_room() && NEXT_ROOM == 0xa5) {   /* out: the cave goes home */
        if (!SAVE_BUF) { cv_state = CV_OFF; return; }
        take_out(1);
        cv_state = CV_OFF;
    }
}

/* The house-room buttons on the touch screen belong to BsMenuRoomLightSwitch (*0x950020; layouts in
   Layout/room/room.arc): the light switch (pane +0x478, N_swich_00), the secret storage (button 0, under +0x47c) and
   the furniture grid (button 1, under +0x480). Its "In" enter (0x327308) sets r5 = own house && map && model ID !=
   0x109 -> light switch + storage slot visible, and r7 -> grid slot visible; the panel's master byte +0xabc = r5 | r7.
   The user wants the grid kept, so the cave only clears r5 (slot 124, at 0x327430 where both r5 paths meet): the
   light switch is hidden, its taps are skipped (Neutral 0x326770 returns when +0x478 is hidden) and its animation
   block (0x327528, beq on r5) is skipped. The storage button is tested on its OWN root pane (+0x5d8, set from the
   unlock bit by FUN_00326550 just before): hidden too, so it is neither updated nor tapped. Panes are made again with
   each new panel (every menu close), so this runs every time. (Hiding the whole panel, +0xabc, also hid the grid;
   and BsMenuMgr's execute rewrites that byte every frame from its +0x39 through FUN_0022526c at 0x6d4274.)
   Research: work/findings/cave_buttons.md */
int c_cave_switch(u8 *panel) {                             /* -> 1: no light switch / storage (made while the room
                                                               change may still be going: room byte = old room) */
    if (!(cv_state == CV_IN && (room_id() == cave_room() || NEXT_ROOM == cave_room()))) return 0;
    u8 *storage = *(u8 **)(panel + 0x5d8);
    if (storage) storage[0xb7] &= ~1;
    return 1;
}

/* FUN_005b5b78 entry (slot 123): every room change with a place to arrive at. */
int c_room_go(void *mgr, int room, float *pos, s16 *rot, u32 p5, u32 p6, u32 p7, u32 p8, u32 p9) {
    if (cv_state == CV_IN && room_id() == cave_room() && room != cave_room()) {
        if (cv_fall) stones_arriving();                      /* back out through the waterfall */
        return orig_room_go(mgr, 0, cv_pos, cv_rot, 6, 0, 0, 1, 1);
    }   /* arrive idle (state 6), as the door-to-town
                                                                          exit in FUN_005b6378 (*0x881b48 = 6) */
    return orig_room_go(mgr, room, pos, rot, p5, p6, p7, p8, p9);
}
