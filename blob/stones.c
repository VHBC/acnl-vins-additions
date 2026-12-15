/* Stepping stones to the waterfall room (blob/cave.c).

   Where: a town's waterfall is drawn by the border acre beside the river, grd_Ew_R_0 (0xa6, west column) or
   grd_Ee_R_0 (0x9c, east column, mirrored); the falling water meets the pool at local (16, 96, 304) of the playable
   acre next to it = tile (0, 9) (or (15, 9)). The pool in front differs from town to town (procedural, and edited
   towns too), so the stones are found here from the live tile data: a breadth-first search through flat river / pond
   tiles (bed at 80) from the fall to a tile that touches the bank (grass at 112), 3 stones preferred.
   Research: work/findings/waterfall_terrain.md.

   The stones: hidden custom furniture (tools/build_stones.py: the town's own field rocks, walk-over template, so
   no collision box and no shadow), spawned by the furniture manager's frame hook (c_ftr_frame) once per town visit
   and held at the water surface every frame. A furniture spawn writes its item into the map; for these that is
   skipped (start.S stone_commit_stub at 0x575840, as the catalog preview's mode 2). Research:
   work/findings/stepping_stones_model.md.

   The player (work/findings/stone_hop_player.md): stays in the stock idle state. The stick read (c_stick, fpcam.c)
   reports this frame's A and the stick to us and, while on the stones, gives the game no input at all; the move call
   (hook_move, main.c) holds the player where we say with move mode 3 (no gravity, no collision, no snapping back to
   the last safe spot). A on the bank facing a stone, or on a stone facing the next one / the bank / the fall, hops
   there (the boat stand-up's leap, 0x12e from frame 21); the last one dives into the fall (the pitfall somersault,
   0xda) and the cave takes over (cave_from_fall: the way out leads back to the bank). */
#include "game.h"

#define map_tab      FN(0x2fe7cc, u8 *, int)                   /* ((u8 **)0x9b4a24)[i]: 1 = the village map */
#define acre_at      FN(0x317148, u16 *, void *, int, int)     /* (map, ax 0..6, ay 0..5) -> acre, +0 model ID */
#define tile_attr    FN(0x315788, int, int, int, int)          /* (tile x, tile y, 0 = current map) */
#define tile_top     FN(0x6c602c, float, int, int, int)        /* the tile's collision height */
#define water_class  FN(0x5ce12c, int, const float *, int)     /* 0 land, 1 river, 2 sea, 3 pond */
#define surface_y    FN(0x6c5ef8, float, const float *, int)   /* water surface (river: bed + 16) */
#define ground_y     FN(0x6c6640, float, const float *, int)
#define yaw_to       FN(0x57ba08, s16, const float *, const float *)   /* atan2(dx, dz): 0 = +Z, 0x4000 = +X */
#define stick_yaw    FN(0x565cc0, int, float, float)           /* (x, -y) -> yaw, 0 = stick down */
#define model_anim   FN(0x1ce548, void, void *, int, int, int, int, float, float, float, float, float)
#define snd_play     FN(0x58d3b4, void, u32, float)
#define place_make   FN(0x691544, void, void *, void *, int, int, int, int, int)
#define spawn_place  FN(0x6904b4, int, void *)
#define multiplayer  FN(0x2fc900, int, void)
#define cur_map      FN(0x6a5e34, void *, void)
#define item_at      FN(0x2feb00, u32 *, void *, int, int, int)
#define room_id      FN(0x2f74c8, int, void)
#define FTR_SLOTS    ((u8 **)0x9c7a14)                         /* furniture actor slots (0x30) */
#define NEXT_ROOM    (*(volatile u8 *)(*(u32 *)0x2f74d4 + 3))  /* 0xa5 = no room change pending */

#define STONE_A      (0x372a + 1496)                           /* tools/build_stones.py */
#define STONE_D      (0x372a + 1497)
#define ACRE_FALL_W  0xa6
#define ACRE_FALL_E  0x9c
#define MAXF         2                                         /* falls (an edited town can have two) */
#define MAXS         10                                        /* stones per fall */
#define STONE_TOP    8.0f                                      /* the rock's top above the water (build_stones TOP) */
#define REACH        76.0f                                     /* a hop: up to this far (2 tiles + jitter) */
#define AIM          0x3000                                    /* ... within this of the facing (about 67 degrees) */

#define SE_JUMP_STONE 0x100075b
#define SE_JUMP_GRASS 0x1000757
#define SE_LAND_STONE 0x100076c
#define SE_LAND_GRASS 0x1000768
#define SE_JUMP_WATER 0x100075d
#define SE_LAND_WATER 0x100076e
#define SE_SPLASH_L   0x1000611                                /* (village group: loaded in town) */
#define SE_WALK_L_WATER 0x1000741
#define SE_WALK_R_WATER 0x1000742

int cave_from_fall(const float *ret, s16 yaw);               /* cave.c */
void fp_dir(s16 yaw, float *sx, float *cz);                  /* fpcam.c: yaw -> (sin, cos) */

typedef struct { int tx, ty; float pos[3]; s16 yaw; u8 *actor; } Stone;
typedef struct {
    int tx, ty, dir;                                          /* the fall's tile, +1 west fall (town to the east) */
    float fall[3];                                            /* where the dive ends */
    int n; Stone s[MAXS];                                     /* s[0] by the bank .. s[n-1] by the fall */
    int bx, by; float bank[3]; s16 bank_yaw;                  /* the bank tile, the way back from the cave */
} Fall;
static struct { u8 *mgr; int wait, ready, nf; Fall f[MAXF]; } sf;

enum { SO_OFF, SO_HOP, SO_STAND, SO_WARP, SO_ARRIVE, SO_INFALL, SO_PENDING };
#define SE_JINGLE    0x10004b7                                 /* SE_SYS_TOUR_BALLOON_SCORE_BONUS: the user's pick */
#define WALK_IN      1.8f                                      /* into the falling water: units a tick (a walk) */
#define WALK_MAX     42.0f                                     /* ... at most this far (behind the sheet, not into rock) */
#define WALK_WARP    8                                         /* ticks of it before the fade starts */
#define ANIM_WALK    0x0d                                      /* nml_walk1 */
enum { TG_STONE, TG_LAND, TG_FALL };
static struct {
    int mode; u8 *pl;
    float pos[3]; s16 yaw;
    int fi, si;                                               /* the fall, the stone stood on (-1: none) */
    int tg, tgf, tgs; float from[3], to[3]; int t, n; float arc;
    int a; float sx, sy;                                      /* this tick's A press and stick (from c_stick) */
} so;

/* Back from the cave (cave.c c_room_go calls stones_arriving): the player arrives inside the falling water (sa.fall),
   stays there a moment while the screen fades in, then leaps out onto the last stone. */
static struct { int pending; float fall[3], stone[3], bank[3]; s16 yaw, bank_yaw; } sa;
#define ARRIVE_WAIT 28                                         /* ticks in the falling water first */

/* The waterfall's state, data:/vins_waterfall.dat, per save (= per town): written at once when something happens
   that must not be lost (the jingle, a rock done, the unlock) and with every game save.
   The unlock (the user, 2026-11-07): hit 4 different rocks of the town 10 times each; then the jingle plays (once
   ever) and the stepping stones appear. A rock hit = the local player entering state 0x4c (the recoil off a rock:
   enter 0x67b754, update 0x66de88, from vapecord's ROCKHITTING 0x66DF18) with a rock (items 0x98..0x9c, rock A..E)
   around the spot in front of it; rocks are told apart by their tile. */
#define save_write   FN(0x1b8e44, int, const char *, int, const void *, u32, int)
#define save_read    FN(0x1b8b74, int, const char *, int, void *, u32)
#define WF_PATH      "/vins_waterfall.dat"
#define WF_MAGIC     0x4c465756                                /* "VWFL" */
#define WF_VERSION   2
#define WF_JINGLE    1                                         /* the jingle has played */
#define WF_UNLOCKED  2                                         /* the stones are there */
#define WF_ROCKS     12                                        /* rocks remembered */
#define ROCK_HITS    10                                        /* hits a rock needs */
#define ROCKS_NEEDED 4                                         /* rocks that need them */
static struct { u32 magic, version, flags; u8 n, pad[3]; struct { u8 x, y, hits, pad; } rock[WF_ROCKS]; } wf;
static void wf_fresh(void) {
    u8 *p = (u8 *)&wf;
    for (unsigned i = 0; i < sizeof wf; i++) p[i] = 0;
    wf.magic = WF_MAGIC; wf.version = WF_VERSION;
}
static void wf_write(void) { wf.magic = WF_MAGIC; wf.version = WF_VERSION; save_write(WF_PATH, 0, &wf, sizeof wf, 0); }
void stones_load(void) {                                     /* a save was loaded (design.c dsn_load) */
    if (save_read(WF_PATH, 0, &wf, sizeof wf) != 1 || wf.magic != WF_MAGIC || wf.version != WF_VERSION || wf.n > WF_ROCKS)
        wf_fresh();
}
void stones_save(void) { wf_write(); }

static float fabsf_(float v) { return v < 0 ? -v : v; }
static int adiff(s16 a, s16 b) { int d = (s16)(a - b); return d < 0 ? -d : d; }
static float dist2(const float *a, const float *b) { float dx = a[0] - b[0], dz = a[2] - b[2]; return dx * dx + dz * dz; }
static void centre(float *p, int x, int y, float h) { p[0] = x * 32 + 16.0f; p[1] = h; p[2] = y * 32 + 16.0f; }

/* ---- where ------------------------------------------------------------------------------------------- */
static int in_map(int x, int y) { return x >= 0 && y >= 0 && x < 112 && y < 96; }
static int water_ok(int x, int y) {                           /* flat river or pond, bed at 80, no bridge site */
    if (!in_map(x, y)) return 0;
    int a = tile_attr(x, y, 0);
    if ((a >= 0x94 && a <= 0x9b) || (a >= 0xef && a <= 0xf3) || (a >= 0x44 && a <= 0x47)) return 0;
    float c[3]; centre(c, x, y, 0.0f);
    int k = water_class(c, 0);
    if (k != 1 && k != 3) return 0;
    return fabsf_(tile_top(x, y, 0) - 80.0f) < 1.0f;
}
static int land_ok(int x, int y) {                            /* plain grass at 112 */
    if (!in_map(x, y)) return 0;
    int a = tile_attr(x, y, 0);
    if (a != 0x14 && a != 0x31 && a != 0x32) return 0;
    return fabsf_(tile_top(x, y, 0) - 112.0f) < 1.0f;
}
static int tile_empty(int x, int y) {
    void *m = cur_map(); u32 *it = m ? item_at(m, x, y, 0) : 0;
    return !it || (*it & 0xffff) == 0x7ffe;
}

static void set_fall(Fall *f) {                               /* where the dive ends: in the falling water's foot */
    centre(f->fall, f->tx, f->ty, 100.0f);
    f->fall[0] += 4.0f * f->dir;
}
/* The path: a breadth-first distance D (8 neighbours, flat river / pond tiles) from the fall over a window of the
   pool; a start beside the bank about 6 steps out (4..9, else nearer); from there three tiles straight out from the
   bank, then down the distance to the fall (keeping the direction where it can); that route's corners rounded
   (Chaikin, twice) and a stone every SPACING along it, the last one by the fall: a curving line of stones rising from
   the bank and arcing into the waterfall (the user's sketch, 2026-11-07). */
#define WW 18                                                 /* 1 behind the fall .. 16 into the town */
#define WH 19
#define SPACING 44.0f                                         /* between stones along the curve */
#define NPT 100
static void plan_path(Fall *f) {
    signed char D[WH][WW];
    static const signed char nx[8] = { 1, 0, 0, -1, 1, 1, -1, -1 }, ny[8] = { 0, 1, -1, 0, 1, -1, 1, -1 };
    int qx[WW * WH], qy[WW * WH], qh = 0, qt = 0;
    for (int y = 0; y < WH; y++) for (int x = 0; x < WW; x++) D[y][x] = -1;
    #define LX(x) (((x) - f->tx) * f->dir + 1)
    #define LY(y) ((y) - f->ty + WH / 2)
    #define GX(lx) (f->tx + ((lx) - 1) * f->dir)
    #define GY(ly) (f->ty + (ly) - WH / 2)
    #define DAT(x, y) ((LX(x) < 0 || LX(x) >= WW || LY(y) < 0 || LY(y) >= WH) ? -1 : D[LY(y)][LX(x)])
    D[LY(f->ty)][LX(f->tx)] = 0; qx[qt] = LX(f->tx); qy[qt++] = LY(f->ty);
    while (qh < qt) {
        int lx = qx[qh], ly = qy[qh++];
        for (int k = 0; k < 8; k++) {
            int ax = lx + nx[k], ay = ly + ny[k];
            if (ax < 0 || ay < 0 || ax >= WW || ay >= WH || D[ay][ax] >= 0 || !water_ok(GX(ax), GY(ay))) continue;
            D[ay][ax] = D[ly][lx] + 1;
            qx[qt] = ax; qy[qt++] = ay;
        }
    }
    static const signed char lo[4] = { 4, 3, 2, 1 }, hi[4] = { 9, 3, 2, 1 };
    int bx = -1, by = -1, wx = -1, wy = -1, best = -1000000;
    for (int r = 0; r < 4 && wx < 0; r++)
        for (int ly = 0; ly < WH; ly++) for (int lx = 0; lx < WW; lx++) {
            int d = D[ly][lx];
            if (d < lo[r] || d > hi[r]) continue;
            for (int k = 0; k < 4; k++) {                      /* a bank tile beside it (not diagonal) */
                int gx = GX(lx) + nx[k], gy = GY(ly) + ny[k];
                if (!land_ok(gx, gy)) continue;
                int score = 1000 - (d > 6 ? d - 6 : 6 - d) * 10 + lx + (tile_empty(gx, gy) ? 100 : 0);
                if (score > best) { best = score; bx = gx; by = gy; wx = GX(lx); wy = GY(ly); }
            }
        }
    f->n = 0;
    if (wx < 0) return;
    int px[24], py[24], np = 0;                                /* the route, bank side first */
    int cx = wx, cy = wy, ox = wx - bx, oy = wy - by;
    px[np] = cx; py[np++] = cy;
    for (int s = 0; s < 3; s++) {                              /* straight out from the bank */
        int d = DAT(cx + ox, cy + oy);
        if (d <= 0 || d > DAT(cx, cy)) break;
        cx += ox; cy += oy; px[np] = cx; py[np++] = cy;
    }
    int ldx = ox, ldy = oy;
    while (DAT(cx, cy) > 1 && np < 24) {                       /* then down to the fall */
        int want = DAT(cx, cy) - 1, pk = -1, pp = 9;
        for (int k = 0; k < 8; k++) {
            if (DAT(cx + nx[k], cy + ny[k]) != want) continue;
            int pref = (nx[k] == ldx && ny[k] == ldy) ? 0 : (k < 4 ? 1 : 2);
            if (pref < pp) { pp = pref; pk = k; }
        }
        if (pk < 0) break;
        ldx = nx[pk]; ldy = ny[pk]; cx += ldx; cy += ldy;
        px[np] = cx; py[np++] = cy;
    }
    if (DAT(cx, cy) != 1) return;                              /* (always reached: D falls by one each step) */
    static float ax_[NPT], az_[NPT], bx_[NPT], bz_[NPT];       /* the route's tile centres, then rounded */
    int na = 0;
    for (int j = 0; j < np; j++) { ax_[na] = px[j] * 32 + 16.0f; az_[na++] = py[j] * 32 + 16.0f; }
    for (int it = 0; it < 2 && na >= 3; it++) {                /* Chaikin: each corner cut, the ends kept */
        int nb = 0;
        bx_[nb] = ax_[0]; bz_[nb++] = az_[0];
        for (int i = 0; i < na - 1 && nb < NPT - 3; i++) {
            if (i > 0) { bx_[nb] = 0.75f * ax_[i] + 0.25f * ax_[i + 1]; bz_[nb++] = 0.75f * az_[i] + 0.25f * az_[i + 1]; }
            if (i < na - 2) { bx_[nb] = 0.25f * ax_[i] + 0.75f * ax_[i + 1]; bz_[nb++] = 0.25f * az_[i] + 0.75f * az_[i + 1]; }
        }
        bx_[nb] = ax_[na - 1]; bz_[nb++] = az_[na - 1];
        for (int i = 0; i < nb; i++) { ax_[i] = bx_[i]; az_[i] = bz_[i]; }
        na = nb;
    }
    int n = 0;
    float sxf[MAXS], szf[MAXS];
    sxf[n] = ax_[0]; szf[n++] = az_[0];
    float acc = 0.0f;
    for (int i = 0; i < na - 1 && n < MAXS; i++) {             /* a stone every SPACING along it */
        float dx = ax_[i + 1] - ax_[i], dz = az_[i + 1] - az_[i];
        float l = dx * dx + dz * dz, t = 0.0f;
        if (l <= 0.0f) continue;
        float seg = l > 1.0f ? l : 1.0f;                        /* sqrt by Newton (no libm here) */
        for (int k = 0; k < 16; k++) seg = 0.5f * (seg + l / seg);
        while (acc + (seg - t) >= SPACING && n < MAXS) {
            t += SPACING - acc; acc = 0.0f;
            sxf[n] = ax_[i] + dx * t / seg; szf[n++] = az_[i] + dz * t / seg;
        }
        acc += seg - t;
    }
    float ex = ax_[na - 1], ez = az_[na - 1];                  /* the last one: by the fall */
    float e2 = (sxf[n - 1] - ex) * (sxf[n - 1] - ex) + (szf[n - 1] - ez) * (szf[n - 1] - ez);
    if (e2 < SPACING * SPACING * 0.25f || n >= MAXS) { sxf[n - 1] = ex; szf[n - 1] = ez; }
    else { sxf[n] = ex; szf[n++] = ez; }
    for (int i = 0; i < n; i++) { f->s[i].tx = (int)(sxf[i] / 32.0f); f->s[i].ty = (int)(szf[i] / 32.0f); }
    f->n = n;
    f->bx = bx; f->by = by;
    float bc[3]; centre(bc, bx, by, 112.0f);
    bc[1] = ground_y(bc, 0);
    for (int i = 0; i < 3; i++) f->bank[i] = bc[i];
    float fc[3]; centre(fc, f->tx, f->ty, 96.0f);
    f->bank_yaw = yaw_to(fc, bc);
    for (int i = 0; i < n; i++) {
        Stone *s = &f->s[i];
        s->pos[0] = sxf[i] + (float)((int)((s->tx * 7 + s->ty * 13) % 5) - 2);   /* (a touch less tidy) */
        s->pos[1] = 96.0f;
        s->pos[2] = szf[i] + (float)((int)((s->tx * 11 + s->ty * 5) % 5) - 2);
        float h = surface_y(s->pos, 0);
        s->pos[1] = (h > 90.0f && h < 102.0f ? h : 96.0f) + STONE_TOP;     /* the top, where the player stands */
        s->yaw = (s16)(0x2f00 * (i + 1) + 0x1100 * f->dir);
        s->actor = 0;
    }
    set_fall(f);
}

/* The cluster (the user's diagram, 2026-11-07): a handful of rocks in the pool right at the foot of the fall, spread
   across the river, with the one you dive from ("entry") the nearest to the fall and not touching the land. Frame:
   u along the flow away from the fall (tiles, x * dir), v across (rows, + = south). The entry: the water tile 2 (else
   3) out with the smallest |v| that does not touch land; the others at the diagram's offsets from it (0.85 x), each
   moved toward the middle or mirrored if that spot is dry, kept if in hopping reach of the rest. At least one of
   them (not the entry) must be in hopping reach of plain grass, else the path planner is used instead.
   */
static int wet(int x, int y) {                                 /* any river / pond water (bridge sites too) */
    if (!in_map(x, y)) return 0;
    int a = tile_attr(x, y, 0);
    if (a >= 0x44 && a <= 0x47) return 0;
    float c[3]; centre(c, x, y, 0.0f);
    int k = water_class(c, 0);
    return (k == 1 || k == 3) && tile_top(x, y, 0) < 100.0f;
}
static int touches_land(int x, int y) {
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) if ((i || j) && !wet(x + i, y + j)) return 1;
    return 0;
}
static float d2f(float ax, float ay, float bx, float by) { return (ax - bx) * (ax - bx) + (ay - by) * (ay - by); }
static int flr(float v) { return v < 0 ? (int)v - 1 : (int)v; }
static int plan_cluster(Fall *f) {
    static const float pat[4][2] = { { 0.17f, 1.3f }, { 0.95f, -1.2f }, { 1.55f, 2.2f }, { 2.45f, 0.35f } };
    int eu = 0, ev = 0, best = 1000000;
    for (int u = 2; u <= 3; u++)
        for (int v = -3; v <= 3; v++) {
            int x = f->tx + u * f->dir, y = f->ty + v;
            if (!water_ok(x, y)) continue;
            int sc = (u - 2) * 10 + (v < 0 ? -v : v) * 3 + (touches_land(x, y) ? 100 : 0);
            if (sc < best) { best = sc; eu = u; ev = v; }
        }
    if (best == 1000000) return 0;
    float ex = f->tx + 0.5f + eu * f->dir, ey = f->ty + 0.5f + ev;   /* tile units */
    float rx[MAXS], ry[MAXS]; int n = 0;
    for (int k = 0; k < 4; k++) {
        static const float var[4][2] = { { 1.0f, 1.0f }, { 1.0f, 0.5f }, { 1.0f, -1.0f }, { 1.0f, 0.5f } };
        for (int t = 0; t < 4; t++) {
            float du = pat[k][0] * var[t][0] + (t == 3 ? 0.6f : 0.0f), dv = pat[k][1] * var[t][1];
            float x = ex + du * f->dir, y = ey + dv;
            if (!water_ok(flr(x), flr(y))) continue;
            int near = d2f(x, y, ex, ey) <= 1.0f;
            for (int i = 0; i < n && !near; i++) near = d2f(x, y, rx[i], ry[i]) <= 1.0f;
            if (near) continue;
            rx[n] = x; ry[n++] = y;
            break;
        }
    }
    const float reach2 = (REACH / 32.0f) * (REACH / 32.0f);
    int in[MAXS], grow = 1;                                     /* in hopping reach of the entry, rock by rock */
    for (int i = 0; i < MAXS; i++) in[i] = 0;                  /* (no memset in the blob) */
    while (grow) {
        grow = 0;
        for (int i = 0; i < n; i++) {
            if (in[i]) continue;
            int ok = d2f(rx[i], ry[i], ex, ey) <= reach2;
            for (int j = 0; j < n && !ok; j++) ok = in[j] && d2f(rx[i], ry[i], rx[j], ry[j]) <= reach2;
            if (ok) { in[i] = 1; grow = 1; }
        }
    }
    int m = 0, bx = -1, by = -1; float bd = 2.1f * 2.1f;
    for (int i = 0; i < n; i++) {
        if (!in[i]) continue;
        rx[m] = rx[i]; ry[m] = ry[i];
        for (int j = -2; j <= 2; j++) for (int k = -2; k <= 2; k++) {   /* plain grass in reach: a way on */
            int gx = flr(rx[m]) + k, gy = flr(ry[m]) + j;
            float dd = d2f(rx[m], ry[m], gx + 0.5f, gy + 0.5f);
            if (land_ok(gx, gy) && dd < bd) { bd = dd; bx = gx; by = gy; }
        }
        m++;
    }
    if (bx < 0) return 0;
    rx[m] = ex; ry[m++] = ey;                                  /* the entry last: the only one to dive from */
    for (int i = 0; i < m; i++) {
        Stone *st = &f->s[i];
        st->tx = flr(rx[i]); st->ty = flr(ry[i]);
        st->pos[0] = rx[i] * 32.0f; st->pos[1] = 96.0f; st->pos[2] = ry[i] * 32.0f;
        float h = surface_y(st->pos, 0);
        st->pos[1] = (h > 90.0f && h < 102.0f ? h : 96.0f) + STONE_TOP;
        st->yaw = (s16)(0x2f00 * (i + 1) + 0x1100 * f->dir);
        st->actor = 0;
    }
    f->n = m;
    f->bx = bx; f->by = by;
    float bc[3]; centre(bc, bx, by, 112.0f);
    bc[1] = ground_y(bc, 0);
    for (int i = 0; i < 3; i++) f->bank[i] = bc[i];
    float fc[3]; centre(fc, f->tx, f->ty, 96.0f);
    f->bank_yaw = yaw_to(fc, bc);
    set_fall(f);
    return 1;
}
static void plan_fall(Fall *f) { if (!plan_cluster(f)) plan_path(f); }

static void plan(void) {
    void *map = map_tab(1);
    sf.nf = 0;
    if (!map) return;
    for (int ay = 1; ay <= 4 && sf.nf < MAXF; ay++)
        for (int side = 0; side < 2 && sf.nf < MAXF; side++) {
            u16 *a = acre_at(map, side ? 6 : 0, ay);
            if (!a || *a != (side ? ACRE_FALL_E : ACRE_FALL_W)) continue;
            Fall *f = &sf.f[sf.nf];
            f->dir = side ? -1 : 1;
            f->tx = side ? 16 * 5 + 15 : 16; f->ty = 16 * ay + 9;
            plan_fall(f);
            if (f->n) sf.nf++;
        }
}

/* ---- the stones -------------------------------------------------------------------------------------- */
static int alive(u8 *a) { for (int i = 0; i < 0x30; i++) if (FTR_SLOTS[i] == a) return 1; return 0; }
static void put(Stone *s) {
    u8 *a = s->actor;
    if (!a) return;
    float *p = (float *)(a + 0x14);
    float y = s->pos[1] - STONE_TOP;                           /* the model's origin: the water surface */
    p[0] = s->pos[0]; p[1] = y; p[2] = s->pos[2];
    *(float *)(a + 0x554) = s->pos[0]; *(float *)(a + 0x564) = y; *(float *)(a + 0x574) = s->pos[2];
    *(s16 *)(a + 0x2e) = s->yaw;
}
static void spawn_all(void) {
    for (int fi = 0; fi < sf.nf; fi++)
        for (int i = 0; i < sf.f[fi].n; i++) {
            Stone *s = &sf.f[fi].s[i];
            u32 item = (i & 1) ? STONE_A : STONE_D;
            u32 place[4];
            place_make(place, &item, s->tx, s->ty, 0, 0, 0);   /* mode 0: as loaded with the town (1 = put down: its sound) */
            s->actor = (u8 *)spawn_place(place);
            put(s);
        }
}
int stone_item(u32 id) { id &= 0x7fff; return id == STONE_A || id == STONE_D; }

/* ---- the player -------------------------------------------------------------------------------------- */
static void anim(u8 *pl, int id, int loop, float start, float blend) {
    model_anim(pl + 0x1b4, id, loop, 0xF, 0, start, 1.0f, blend, blend, blend);
}
static void hop_to(u8 *pl, int tg, int fi, int si, const float *to) {
    for (int i = 0; i < 3; i++) { so.from[i] = so.pos[i]; so.to[i] = to[i]; }
    so.tg = tg; so.tgf = fi; so.tgs = si; so.t = 0;
    so.yaw = yaw_to(so.from, so.to);
    if (tg == TG_FALL) { so.n = 16; so.arc = 26.0f; anim(pl, 0xda, 0, 4.0f, 4.0f); snd_play(SE_JUMP_WATER, 0.0f); }
    else {
        so.n = 16; so.arc = 16.0f; anim(pl, 0x12e, 0, 21.0f, 4.0f);
        snd_play(so.mode == SO_ARRIVE ? SE_JUMP_WATER : so.si >= 0 ? SE_JUMP_STONE : SE_JUMP_GRASS, 0.0f);
    }
    so.mode = SO_HOP;
}
static void release(u8 *pl) {                                 /* back on land: the stock move again */
    float g = ground_y(so.pos, 0);
    if (g > 100.0f) so.pos[1] = g;
    for (int i = 0; i < 3; i++) {
        ((float *)(pl + 0x14))[i] = ((float *)(pl + 0x20))[i] = so.pos[i];
        ((float *)(pl + 0x1558))[i] = so.pos[i];               /* the safe spot the move falls back to */
    }
    *(s16 *)(pl + 0x2e) = *(s16 *)(pl + 0x34) = so.yaw;
    so.mode = SO_OFF; so.si = -1;
}
/* A on a stone / the bank: the best target in front, or 0 */
/* Along the facing from the stone stood on: the first plain grass in hopping reach (-> its distance, 0: none). The
   landing point a little inside it, clear of the water's edge (the stock move's safe-spot test looks 3 units around).
   (Was: only the tile exactly one ahead, so a stone 1.5 tiles out could not be left; the user, 2026-11-07.) */
static int land_point(s16 face, float *to) {
    float s, c;
    fp_dir(face, &s, &c);
    for (float d = 16.0f; d <= REACH; d += 4.0f) {
        float x = so.pos[0] + s * d, z = so.pos[2] + c * d;
        if (!land_ok(flr(x / 32.0f), flr(z / 32.0f))) continue;
        float x2 = so.pos[0] + s * (d + 12.0f), z2 = so.pos[2] + c * (d + 12.0f);
        if (land_ok(flr(x2 / 32.0f), flr(z2 / 32.0f))) { x = x2; z = z2; }
        to[0] = x; to[1] = 112.0f; to[2] = z;
        to[1] = ground_y(to, 0);
        return (int)d;
    }
    return 0;
}
/* A on a stone / the bank: the best target in front, or 0. From a stone the bank ahead wins unless a stone is clearly
   aimed at (within ~25 degrees) and nearer than the bank. */
static int pick(u8 *pl, int on_land, float *to, int *tg, int *tfi, int *tsi) {
    s16 face = *(s16 *)(pl + 0x2e);
    int best = AIM, found = 0; float bd2 = 0.0f;
    for (int fi = 0; fi < sf.nf; fi++) {
        Fall *f = &sf.f[fi];
        for (int i = 0; i < f->n; i++) {
            if (!on_land && fi == so.fi && i == so.si) continue;
            if (on_land && i == f->n - 1) continue;              /* the entry rock: only from the other rocks */
            float d2 = dist2(so.pos, f->s[i].pos);
            if (d2 > REACH * REACH || d2 < 4.0f) continue;
            int d = adiff(yaw_to(so.pos, f->s[i].pos), face);
            if (d < best) { best = d; bd2 = d2; found = 1; *tg = TG_STONE; *tfi = fi; *tsi = i; for (int k = 0; k < 3; k++) to[k] = f->s[i].pos[k]; }
        }
        if (!on_land && fi == so.fi && so.si == f->n - 1) {   /* the last stone: the fall */
            int d = adiff(yaw_to(so.pos, f->fall), face);
            if (d < best) { best = d; bd2 = dist2(so.pos, f->fall); found = 1; *tg = TG_FALL; *tfi = fi; *tsi = -1; for (int k = 0; k < 3; k++) to[k] = f->fall[k]; }
        }
    }
    if (on_land) return found;
    float lp[3];
    int dl = land_point(face, lp);
    if (dl && !(found && best < 0x1200 && bd2 < (float)dl * (float)dl)) {
        for (int k = 0; k < 3; k++) to[k] = lp[k];
        *tg = TG_LAND; *tfi = so.fi; *tsi = -1;
        return 1;
    }
    return found;
}
static void land(u8 *pl) {
    for (int i = 0; i < 3; i++) so.pos[i] = so.to[i];
    if (so.tg == TG_STONE) {
        so.fi = so.tgf; so.si = so.tgs;
        snd_play(SE_LAND_STONE, 0.0f);
        anim(pl, 0xc, 1, 0.0f, 8.0f);
        so.mode = SO_STAND;
    } else if (so.tg == TG_LAND) {
        snd_play(SE_LAND_GRASS, 0.0f);
        anim(pl, 0xc, 1, 0.0f, 8.0f);
        release(pl);
    } else {                                                  /* into the waterfall */
        snd_play(SE_LAND_WATER, 0.0f); snd_play(SE_SPLASH_L, 0.0f);
        so.mode = SO_INFALL; so.t = 0;                          /* then walk on into it; the cave fades in meanwhile */
        so.yaw = so.tgf >= 0 && sf.f[so.tgf].dir < 0 ? 0x4000 : (s16)0xc000;   /* toward the cliff */
        for (int i = 0; i < 3; i++) so.from[i] = so.pos[i];
        anim(pl, ANIM_WALK, 1, 0.0f, 6.0f);
    }
}
static void into_cave(u8 *pl) {
    {
        Fall *f = &sf.f[so.tgf];
        Stone *ls = &f->s[f->n - 1];
        s16 out = yaw_to(f->fall, ls->pos);                     /* coming back: out of the fall, toward the last stone */
        if (cave_from_fall(f->fall, out)) {
            so.mode = SO_WARP;
            for (int i = 0; i < 3; i++) { sa.fall[i] = f->fall[i]; sa.stone[i] = ls->pos[i]; sa.bank[i] = f->bank[i]; }
            sa.yaw = out; sa.bank_yaw = f->bank_yaw;
        }
        else {                                                /* refused: back on the last stone */
            Stone *s = &f->s[f->n - 1];
            for (int i = 0; i < 3; i++) so.pos[i] = s->pos[i];
            so.fi = so.tgf; so.si = f->n - 1;
            anim(pl, 0xc, 1, 0.0f, 8.0f);
            so.mode = SO_STAND;
        }
    }
}

/* From the stick read (c_stick), the local player's input step, every logic tick it runs. st = the real stick.
   -> the stick to give the game (0: the real one). */
float *stones_stick(u8 *pl, float *st) {
    static float zero[2];
    if (!pl || !sf.ready || !sf.nf || room_id() != 0) return 0;
    int a = (pl[0x91a] & 0x40) != 0;
    if (so.mode == SO_OFF) {
        int st = pl[0x1a9];                                    /* idle (6, and 7..0xb: the same with things in hand) or */
        if (!a || !((st >= 6 && st <= 0xb) || st == 0xd)) return 0;   /* walking (0xd): A was too picky idle-only */
        float c[3] = { ((float *)(pl + 0x14))[0], 0.0f, ((float *)(pl + 0x14))[2] };
        if (water_class(c, 0) != 0) return 0;
        for (int i = 0; i < 3; i++) so.pos[i] = ((float *)(pl + 0x14))[i];
        so.si = -1; so.fi = 0;
        float to[3]; int tg, tfi, tsi;
        if (!pick(pl, 1, to, &tg, &tfi, &tsi)) return 0;
        so.pl = pl;
        pl[0x91a] = pl[0x91b] = 0;                             /* the stock A handler never sees it */
        if (st == 6) hop_to(pl, tg, tfi, tsi, to);
        else {                                                /* walking: held where it is, the walk turns to idle */
            so.yaw = *(s16 *)(pl + 0x2e);                      /* (no input), then the hop (stones_hold) */
            for (int i = 0; i < 3; i++) so.to[i] = to[i];
            so.tg = tg; so.tgf = tfi; so.tgs = tsi; so.t = 0;
            so.mode = SO_PENDING;
        }
        return zero;
    }
    if (pl != so.pl) { if (so.mode != SO_ARRIVE) so.mode = SO_OFF; return 0; }   /* (another player actor now) */
    so.a |= a;
    if (st) { so.sx = st[0]; so.sy = st[1]; }
    pl[0x91a] = pl[0x91b] = 0;                                 /* no walking, tools or talks */
    return zero;
}

/* From the move call (hook_move): -> 1 when we hold the player (main.c then moves in mode 3). */
void stones_arriving(void) { sa.pending = 1; }               /* cave.c: leaving the cave that was entered by the fall */
int stones_hold(u8 *pl) {
    if (sa.pending && room_id() == 0 && NEXT_ROOM == 0xa5 && pl == player_get_local(4, 0)) {
        sa.pending = 0;
        so.pl = pl; so.mode = SO_ARRIVE; so.t = 0; so.si = -1; so.fi = 0;
        for (int i = 0; i < 3; i++) so.pos[i] = sa.fall[i];
        so.yaw = sa.yaw;
    }
    if (so.mode == SO_OFF || pl != so.pl) return 0;
    if (room_id() != 0) { so.mode = SO_OFF; return 0; }
    if (so.mode == SO_ARRIVE && ++so.t >= ARRIVE_WAIT) {      /* out of the falling water onto the last stone */
        int tfi = -1, tsi = -1; float bd = 24.0f * 24.0f;
        for (int fi = 0; sf.ready && fi < sf.nf; fi++)
            for (int i = 0; i < sf.f[fi].n; i++) {
                float d2 = dist2(sa.stone, sf.f[fi].s[i].pos);
                if (d2 < bd) { bd = d2; tfi = fi; tsi = i; }
            }
        if (tfi >= 0) hop_to(pl, TG_STONE, tfi, tsi, sf.f[tfi].s[tsi].pos);
        else {                                                /* no stones (yet): onto the bank */
            for (int i = 0; i < 3; i++) so.pos[i] = sa.bank[i];
            so.yaw = sa.bank_yaw;
            release(pl);
            return 0;
        }
    }
    if (so.mode == SO_HOP) {
        int t = ++so.t;
        float k = t < 2 ? 0.0f : (t - 2) / (float)(so.n - 2);
        if (k > 1.0f) k = 1.0f;
        for (int i = 0; i < 3; i++) so.pos[i] = so.from[i] + (so.to[i] - so.from[i]) * k;
        so.pos[1] += so.arc * 4.0f * k * (1.0f - k);
        if (t >= so.n) land(pl);
    } else if (so.mode == SO_PENDING) {                        /* idle now (its enter has run): leap */
        if (pl[0x1a9] == 6) { float to[3] = { so.to[0], so.to[1], so.to[2] }; hop_to(pl, so.tg, so.tgf, so.tgs, to); }
        else if (++so.t > 15) so.mode = SO_OFF;
    }
    if (so.mode == SO_INFALL || (so.mode == SO_WARP && so.tgf >= 0)) {   /* walking into the falling water */
        int dir = sf.f[so.tgf].dir;
        float gone = (so.from[0] - so.pos[0]) * dir;
        if (gone < WALK_MAX) so.pos[0] -= WALK_IN * dir;
        if ((++so.t & 7) == 0) snd_play((so.t & 8) ? SE_WALK_L_WATER : SE_WALK_R_WATER, 0.0f);
        if (so.mode == SO_INFALL && so.t >= WALK_WARP) into_cave(pl);
    } else if (so.mode == SO_STAND) {
        float x = so.sx, y = so.sy;
        if (x * x + y * y > 0.16f) {                           /* turn on the spot with the stick */
            u8 *bs = *(u8 **)0x94edd4, *gc = bs ? *(u8 **)(bs + 0x1a4) : 0;
            s16 cam = gc ? yaw_to((float *)(gc + 0x24), (float *)(gc + 0x30)) : 0;
            s16 want = (s16)(stick_yaw(x, -y) + cam);
            int d = (s16)(want - so.yaw);
            if (d > 0xc00) d = 0xc00; else if (d < -0xc00) d = -0xc00;
            so.yaw = (s16)(so.yaw + d);
        }
        if (so.a) {
            float to[3]; int tg, tfi, tsi;
            if (pick(pl, 0, to, &tg, &tfi, &tsi)) hop_to(pl, tg, tfi, tsi, to);
        }
    }
    so.a = 0;
    if (so.mode == SO_OFF) return 0;
    for (int i = 0; i < 3; i++) ((float *)(pl + 0x14))[i] = ((float *)(pl + 0x20))[i] = so.pos[i];
    *(s16 *)(pl + 0x2e) = *(s16 *)(pl + 0x34) = so.yaw;
    return 1;
}
int stones_busy(void) { return so.mode != SO_OFF; }

#define front_point  FN(0x7635c4, void, void *, float *)     /* the spot in front of a player */
#define world_tile   FN(0x3171b4, void, int *, int *, const float *)
#define ftr_delete   FN(0x5204b0, void, void *)
static int rocks_done(void) { int k = 0; for (int i = 0; i < wf.n; i++) k += wf.rock[i].hits >= ROCK_HITS; return k; }
void stones_unlock(void) {                                   /* (also the debug menu) */
    if (wf.flags & WF_UNLOCKED) return;
    wf.flags |= WF_UNLOCKED;
    if (!(wf.flags & WF_JINGLE)) { snd_play(SE_JINGLE, 0.0f); wf.flags |= WF_JINGLE; }   /* once ever */
    wf_write();
    sf.ready = 0; sf.wait = 1;                                 /* the stones: next frame */
}
void stones_lock(void) {                                     /* debug: as new (the stones go, hits and jingle reset) */
    wf_fresh(); wf_write();
    for (int fi = 0; fi < sf.nf; fi++)
        for (int i = 0; i < sf.f[fi].n; i++) {
            Stone *s = &sf.f[fi].s[i];
            if (s->actor && alive(s->actor)) ftr_delete(s->actor);
            s->actor = 0;
        }
    sf.nf = 0; sf.ready = 0; sf.wait = 1;
    if (so.mode == SO_STAND || so.mode == SO_PENDING) so.mode = SO_OFF;
}
int stones_progress(int *best) {                             /* -> rocks done; *best = hits of the best one not done */
    int b = 0;
    for (int i = 0; i < wf.n; i++) if (wf.rock[i].hits < ROCK_HITS && wf.rock[i].hits > b) b = wf.rock[i].hits;
    *best = b;
    return (wf.flags & WF_UNLOCKED) ? ROCKS_NEEDED : rocks_done();
}
static void rock_hit(u8 *pl) {
    void *map = cur_map();
    if (!map) return;
    float v[3]; int fx, fy;
    front_point(pl, v);
    world_tile(&fx, &fy, v);
    int rx = -1, ry = -1, bd = 99;
    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
        u32 *it = item_at(map, fx + dx, fy + dy, 0);
        u32 id = it ? (*it & 0xffff) : 0;
        int d = (dx < 0 ? -dx : dx) + (dy < 0 ? -dy : dy);
        if (id >= 0x98 && id <= 0x9c && d < bd) { bd = d; rx = fx + dx; ry = fy + dy; }
    }
    if (rx < 0) return;
    int k = 0;
    while (k < wf.n && !(wf.rock[k].x == rx && wf.rock[k].y == ry)) k++;
    if (k == wf.n) {
        if (wf.n < WF_ROCKS) wf.n++;
        else {                                                /* full: the least hit one makes room */
            k = 0;
            for (int i = 1; i < wf.n; i++) if (wf.rock[i].hits < wf.rock[k].hits) k = i;
        }
        wf.rock[k].x = (u8)rx; wf.rock[k].y = (u8)ry; wf.rock[k].hits = 0;
    }
    if (wf.rock[k].hits < 255) wf.rock[k].hits++;
    if (wf.rock[k].hits == ROCK_HITS) {
        if (rocks_done() >= ROCKS_NEEDED) stones_unlock();
        else wf_write();                                       /* a rock done: kept at once */
    }
}
/* Every frame for the local player (main.c): count rock hits in the own town until it is unlocked. */
void stones_tick(u8 *pl) {
    static u8 last;
    u8 st = pl[0x1a9];
    if (st == 0x4c && last != 0x4c && room_id() == 0 && !(wf.flags & WF_UNLOCKED) && !multiplayer()) rock_hit(pl);
    last = st;
}

/* From the furniture manager's frame hook (c_ftr_frame, outdoor.c), every frame it runs. */
void stones_frame(u8 *mgr) {
    if (mgr != sf.mgr) {                                       /* a new scene: plan again once the town has settled */
        sf.mgr = mgr; sf.wait = 10; sf.ready = 0; sf.nf = 0;
    }
    if (room_id() != 0) return;                                /* the town only (not the title's) */
    if (!sf.ready) {
        if (--sf.wait > 0) return;
        if (!(wf.flags & WF_UNLOCKED)) { sf.wait = 1; return; }   /* locked: look again next frame */
        sf.ready = 1;
        if (multiplayer()) return;                             /* others' games would not have them */
        plan();
        spawn_all();
        u8 *pl = player_get_local(4, 0);                       /* saved while standing on a stone: stand on it */
        for (int fi = 0; pl && fi < sf.nf; fi++)
            for (int i = 0; i < sf.f[fi].n; i++)
                if (dist2((float *)(pl + 0x14), sf.f[fi].s[i].pos) < 20.0f * 20.0f) {
                    for (int k = 0; k < 3; k++) so.pos[k] = sf.f[fi].s[i].pos[k];
                    so.yaw = *(s16 *)(pl + 0x2e); so.fi = fi; so.si = i; so.pl = pl; so.mode = SO_STAND;
                }
        return;
    }
    for (int fi = 0; fi < sf.nf; fi++)
        for (int i = 0; i < sf.f[fi].n; i++) {
            Stone *s = &sf.f[fi].s[i];
            if (s->actor && !alive(s->actor)) s->actor = 0;
            put(s);
        }
}
