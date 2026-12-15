/* Aim the fishing rod (the user, 2026-11-07): hold A with a fishing rod to aim, let go to cast to the mark.
   A tap still casts straight ahead, as in the stock game. B while aiming lowers the rod again (no cast).

   The stock cast (research: work/findings/fishing_aim.md):
   - A with a fishing rod (held item category 3): the A handler FUN_0067bec0 calls FUN_0066fb94 (its only call, bl at
     0x67c018). That asks FUN_00763b7c (its only call, bl at 0x66fc5c) for the landing spot: 94 units ahead along
     the player's yaw, y = ground (FUN_006c5c60); 1 if that ground is not above the player's feet and
     FUN_006f9230(16.0, spot) finds water all round it. 1: FUN_00659f14 -> player state 0xB0 (the cast); 0:
     FUN_0067f208 -> 0xB1 (the float drops on land and comes back). The spot goes into the state's argument (+0x14,
     x and z * 4), which is also what other players get.
   - The float flies 38 frames (rod object state 3, FUN_006c1f48) on an arc that ends on the spot exactly: its
     horizontal part closes what is left over the frames left. So any distance lands where it is aimed.
   Here: c_rod_a (slot 126 on that bl) holds a new press back. Let go within HOLD_T ticks, the press is handed back
   (input block +0x91a bit 6, where the stock reads it: the stick read c_stick runs before the A handler in the same
   tick) and the stock casts as before. Held longer: the Circle Pad moves a mark (camera-relative, kept MARK_MIN..
   MARK_MAX from the player), the player turns to it and one of the game's own effects pulses on it. Letting go
   hands the press back with the player facing the mark, and c_cast_target (slot 127 on the second bl) gives the
   mark as the landing spot, with the stock's two tests. */
#include "game.h"

#define rod_a_stock     FN(0x66fb94, int, u8 *, int)              /* (player, query): the rod's A */
#define cast_spot_stock FN(0x763b7c, int, u8 *, float *)          /* -> the stock landing spot; 1 = water */
#define ground_at       FN(0x6c5c60, float, const float *, int)
#define water_round     FN(0x6f9230, int, float, const float *)   /* (radius, spot): water all round it */
#define fx_height       FN(0x6c81f8, float, const float *, int)   /* the height effects use: water surface or ground */
#define yaw_to          FN(0x57ba08, s16, const float *, const float *)   /* atan2(dx, dz): 0 = +Z, 0x4000 = +X */
#define room_id         FN(0x2f74c8, int, void)
#define room_flag       FN(0x2f74e0, int, u32, int)
#define ptcl_init       FN(0x3166a8, void, void *)                /* SeadParticleHandle (0x18 bytes) constructor */
#define ptcl_start      FN(0x2073dc, int, void *, u32, const float *, const s16 *, const float *, int, int)
#define ptcl_move       FN(0x2e6500, void, void *, const float *, const s16 *, int)
#define ptcl_stop       FN(0x2e6368, int, void *)                 /* fades it out; fine on a dead or unused handle */
#define UNIT_SCALE      ((const float *)0xae5664)                 /* "no scale" */
#define NEXT_ROOM       (*(volatile u8 *)(*(u32 *)0x2f74d4 + 3))  /* 0xa5 = no room change pending */
void fp_dir(s16 yaw, float *sx, float *cz);                       /* fpcam.c */

#define HOLD_T     6         /* ticks (30 a second) A must stay down before aiming starts; shorter = the stock cast */
#define MARK_MIN   40.0f     /* the mark's distance from the player (the stock cast: 94; a tile is 32) */
#define MARK_MAX   160.0f
#define MARK_SPEED 4.0f      /* units a tick at a full push; a light push moves it slower (speed ~ push squared) */
#define DEAD       0.15f
#define TURN_MAX   0x800     /* yaw a tick while turning to the mark */
#define PULSE      20        /* ticks between the mark's effects */
#define FX_LAND    0x23d     /* cgu_ply_down_dust: the mark on land (the float would drop there and come back) */
#define PAD_B      2         /* sead pad bit */
#define A_BIT      0x40      /* input block +0x91a pressed / +0x91b held */
#define MARK_N     3         /* at most this many copies of the mark's effect */

int fish_aim_on = 1;                                              /* debug Switches */
int fish_mark_n = 2;                                              /* copies of the mark's effect on the spot (1..MARK_N):
                                                                     more = brighter (one was too dim) */
static const struct { u16 id; const char *name; } marks[] = {     /* the mark on water (Particle/seadPtcl.ptcl ids) */
    { 0x244, "ripple" },                                          /* cgu_ripple */
    { 0x0fb, "can ripple" },                                      /* cg_joro_hamon: watering can water on water */
    { 0x0e8, "splash" },                                          /* cg_fsh_floatin: the float landing */
    { 0x14c, "swim ring" },                                       /* cg_ply_swimripple */
    { 0x0ec, "wake" },                                            /* cg_fsh_floatwait: a float in a current */
};
#define N_MARKS (int)(sizeof marks / sizeof marks[0])
static int mark_i;
const char *fish_mark_name(void) { return marks[mark_i].name; }
void fish_mark_step(int dir) { mark_i = (mark_i + dir + N_MARKS) % N_MARKS; }

enum { FA_OFF, FA_HOLD, FA_AIM, FA_CAST };
static struct { int mode, t, pulse, wet, ticked, miss, aimed; u8 *pl; float m[3]; } fa;
static u32 fx_h[MARK_N][6];                                       /* the mark's effect handles */
static int fx_ready;
static const s16 no_rot[4];

static float f_sqrt(float v) { float r; __asm__("vsqrt.f32 %0, %1" : "=t"(r) : "t"(v)); return r; }
static u8 *pad(void) {
    u8 *m = *(u8 **)0x9752d4;
    if (!m || !*(u32 *)(m + 0xd0) || !*(u8 **)(m + 0xd8)) return 0;
    return **(u8 ***)(m + 0xd8);
}
static void mark_off(void) { for (int i = 0; fx_ready && i < MARK_N; i++) ptcl_stop(fx_h[i]); }
static void aim_off(void) { mark_off(); fa.mode = FA_OFF; fa.pl = 0; }

/* The landing spot at m, with the stock's tests: 1 = water (the cast), 0 = not (the float drops and comes back). */
static int spot_at(u8 *pl, const float *m, float *out) {
    float p[3] = { m[0], 0.0f, m[2] };
    p[1] = ground_at(p, 0);
    if (out) { out[0] = p[0]; out[1] = p[1]; out[2] = p[2]; }
    if (((float *)(pl + 0x14))[1] < p[1]) return 0;               /* higher than the player's feet */
    return water_round(16.0f, p) != 0;
}

static void face_mark(u8 *pl, int snap) {
    s16 y = *(s16 *)(pl + 0x2e), d = (s16)(yaw_to((float *)(pl + 0x14), fa.m) - y);
    if (!snap) d = d > TURN_MAX ? TURN_MAX : d < -TURN_MAX ? -TURN_MAX : d;
    y = (s16)(y + d);
    *(s16 *)(pl + 0x2e) = y; *(s16 *)(pl + 0x34) = y;             /* yaw and last frame's yaw */
}

/* The stick moves the mark as it would walk the player: up = away from the camera. */
static void move_mark(const float *st) {
    float x = st ? st[0] : 0.0f, y = st ? st[1] : 0.0f, m2 = x * x + y * y;
    if (m2 <= DEAD * DEAD) return;
    if (m2 > 1.0f) { float k = 1.0f / f_sqrt(m2); x *= k; y *= k; m2 = 1.0f; }
    u8 *bs = *(u8 **)0x94edd4, *gc = bs ? *(u8 **)(bs + 0x1a4) : 0;   /* BsCamera, its game camera */
    s16 cam = gc ? yaw_to((float *)(gc + 0x24), (float *)(gc + 0x30)) : 0;   /* target -> eye: stick down */
    float s, c, v = MARK_SPEED * f_sqrt(m2);
    fp_dir(cam, &s, &c);                                          /* right = (c, -s), up = (-s, -c) */
    fa.m[0] += (x * c - y * s) * v;
    fa.m[2] += (-x * s - y * c) * v;
}
static void keep_in_reach(u8 *pl) {
    const float *pp = (const float *)(pl + 0x14);
    float dx = fa.m[0] - pp[0], dz = fa.m[2] - pp[2], d = f_sqrt(dx * dx + dz * dz);
    if (d < 0.5f) { fp_dir(*(s16 *)(pl + 0x2e), &dx, &dz); d = 1.0f; }   /* on the player: ahead of them */
    float k = d > MARK_MAX ? MARK_MAX / d : d < MARK_MIN ? MARK_MIN / d : 1.0f;
    fa.m[0] = pp[0] + dx * k; fa.m[2] = pp[2] + dz * k;
}
static void mark_tick(u8 *pl) {
    if (!fx_ready) { for (int i = 0; i < MARK_N; i++) ptcl_init(fx_h[i]); fx_ready = 1; }
    float p[3] = { fa.m[0], 0.0f, fa.m[2] };
    int wet = spot_at(pl, fa.m, 0), n = fish_mark_n < 1 ? 1 : fish_mark_n > MARK_N ? MARK_N : fish_mark_n;
    p[1] = fx_height(p, 0);
    if (--fa.pulse <= 0 || wet != fa.wet) {                       /* new ones (the old ones fade) */
        fa.pulse = PULSE; fa.wet = wet;
        for (int i = 0; i < MARK_N; i++)                          /* n copies on the same spot: brighter */
            if (i < n) ptcl_start(fx_h[i], wet ? marks[mark_i].id : FX_LAND, p, no_rot, UNIT_SCALE, 1, 0);   /* as the rod's */
            else ptcl_stop(fx_h[i]);
    } else for (int i = 0; i < n; i++) ptcl_move(fx_h[i], p, no_rot, 1);
}

/* The A handler's rod call (bl FUN_0066fb94 at 0x67c018, slot 126). query: only asking whether A would do something. */
int c_rod_a(u8 *pl, int query) {
    if (query || !fish_aim_on || pl != player_get_local(4, 0) || room_flag(0x10000000, room_id()))
        return rod_a_stock(pl, query);                           /* (campground rooms read A elsewhere) */
    if (fa.mode == FA_CAST) {                                     /* the press handed back: cast */
        int r = rod_a_stock(pl, 0);                               /* -> c_cast_target */
        aim_off();
        return r;
    }
    if (fa.mode != FA_OFF) return 1;
    fa.mode = FA_HOLD; fa.pl = pl; fa.t = 0; fa.aimed = 0; fa.miss = 0; fa.ticked = 1;
    return 1;                                                     /* held back: a tap, or the start of an aim */
}

/* The cast's landing spot (bl FUN_00763b7c at 0x66fc5c, slot 127). */
int c_cast_target(u8 *pl, float *out) {
    if (fa.mode != FA_CAST || !fa.aimed || pl != fa.pl) return cast_spot_stock(pl, out);
    return spot_at(pl, fa.m, out);
}

/* From the stick read (c_stick, fpcam.c), the local player's input step; st = the real stick. -> the stick to give
   the game (0: the real one). The buttons of this tick are already in the input block here. */
float *fish_stick(u8 *pl, float *st) {
    static float zero[2];
    if (fa.mode == FA_OFF || fa.mode == FA_CAST) return 0;
    if (pl != fa.pl) { aim_off(); return 0; }
    fa.ticked = 1;
    u8 *p = pad();
    if (p && (*(u32 *)(p + 4) & PAD_B)) { aim_off(); pl[0x91a] = pl[0x91b] = 0; return zero; }   /* B: no cast */
    if (!(pl[0x91b] & A_BIT)) {                                   /* let go: the cast */
        if (fa.mode == FA_AIM) { face_mark(pl, 1); fa.aimed = 1; }
        mark_off();
        fa.mode = FA_CAST;
        pl[0x91a] = A_BIT; pl[0x91b] = 0;                         /* A pressed, for the A handler later this tick */
        return zero;
    }
    pl[0x91a] = pl[0x91b] = 0;                                    /* meanwhile no walking, tools or talks */
    if (fa.mode == FA_HOLD) {
        if (++fa.t < HOLD_T) return zero;
        float t[3];
        cast_spot_stock(pl, t);                                   /* the mark starts where the stock would cast */
        fa.m[0] = t[0]; fa.m[1] = t[1]; fa.m[2] = t[2];
        fa.mode = FA_AIM; fa.pulse = 0; fa.wet = -1;
    }
    move_mark(st);
    keep_in_reach(pl);
    face_mark(pl, 0);
    return zero;
}

/* Every tick after the local player's execute (main.c hook_player_exec). */
void fish_tick(u8 *pl) {
    if (fa.mode == FA_OFF) return;
    if (fa.mode == FA_CAST || pl != fa.pl || NEXT_ROOM != 0xa5) { aim_off(); return; }   /* (CAST: A went elsewhere) */
    if (fa.ticked) fa.miss = 0;
    else if (++fa.miss >= 2) { aim_off(); return; }               /* no input step: a talk, an event, a menu */
    fa.ticked = 0;
    if (fa.mode == FA_AIM) mark_tick(pl);
}
