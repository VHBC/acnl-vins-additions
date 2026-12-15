/* Debug looks editor (live on the player) and town-music switch. Research: work/findings/debug_looks_music.md */
#include "game.h"

#define look_refresh  FN(0x68a80c, void, void *)          /* save -> player -> model; parts reload over frames */
#define tan_shade     FN(0x712c48, u32, void *)           /* (block + 4) -> model tan value */
#define scene_obj     FN(0x308340, void *, void)
#define room_id_      FN(0x2f74c8, int, void)
#define room_reload   FN(0x5b5b78, int, void *, int, float *, s16 *, int, int, int, int, int)

/* attribute: 0 hair style, 1 hair colour, 2 eye colour, 3 skin tone (tan), 4 eye shape (face) */
static const u8 look_off[5] = { 4, 5, 7, 8, 6 };
static const u8 look_max[5] = { 0x22, 0x10, 6, 0x10, 0xC };

/* Step one attribute by +1/-1 (wrapping) and show it on the live player. Returns 1 if the player model is
   refreshing (wait for looks_busy() to clear before the next window), 0 if nothing to wait for (face). */
int looks_step(u8 *pl, int attr, int dir) {
    u8 *blk = save_selected();
    if (!blk || attr < 0 || attr > 4) return 0;
    int v = blk[look_off[attr]] + dir, n = look_max[attr];
    if (v < 0) v = n - 1;
    if (v >= n) v = 0;
    blk[look_off[attr]] = (u8)v;
    if (attr == 4) return 0;                               /* face: shown by a room reload when done */
    if (attr == 3) *(u32 *)(pl + 0x1B4 + 0x1C0) = tan_shade(blk + 4);
    look_refresh(pl);
    return 1;
}
int looks_busy(u8 *pl) { return (pl[0x173] & 0x20) != 0; }

/* Re-enter the room where the player stands (screen fades) so a new face is built. */
int looks_reload(u8 *pl) {
    float pos[3] = { *(float *)(pl + 0x14), *(float *)(pl + 0x18), *(float *)(pl + 0x1C) };
    s16 rot[3] = { 0, *(s16 *)(pl + 0x2E), 0 };
    return room_reload(scene_obj(), room_id_(), pos, rot, 6, 0, 0, 1, 1);
}

/* Town music: the music manager's per-frame update (vtable word 0x8EBCC8) sets the music's volume fader (sound +0xb8:
   start, target, frames, counter; FUN_004c5110 sets it, FUN_00134440 reads it). Right after, the target is scaled by
   music_vol / 10, remembering the game's own target (a target that is not ours is a new one from the game), so its
   fades still play, only quieter. Sound effects and ambience are separate sounds. */
int music_vol = 10;                                          /* 0-10 (debug "Town music" slider) */
/* Secret debug mode: the Debug tab. Distribution builds (build_blob.py --dist, VINS_DIST): hold L during Isabelle's
   title conversation (room 0x63). Other builds: always on. (Debug mode used to mute the town music; the recomp's
   in-game menu has volume sliders now, so it doesn't.)
   The music manager updates every frame in every scene, so its hook is where the title is watched. */
#ifdef VINS_DIST
int debug_on;
#else
int debug_on = 1;
#endif
static int was_title;
/* Held buttons, read the way the game's button check FUN_00304c1c does but without its "input locked" test
   (the title conversation may count as locked). 0x2000 = L. */
static int __attribute__((unused)) key_held(u32 key) {
    u32 c = U32(0x9752d4);
    if (!c || !U32(c + 0xd0)) return 0;
    u32 pad = U32(U32(c + 0xd8));
    return pad && (U32(pad + 0x110) & key);
}
static void music_scale(u8 *snd) {
    static u8 *last;
    static float game, ours;
    float *f = (float *)(snd + 0xb8);
    if (snd != last || f[1] != ours) game = f[1];            /* the game's target (new sound, or it set one) */
    last = snd;
    ours = music_vol >= 10 ? game : game * (float)music_vol / 10.0f;
    f[1] = ours;
}
void c_bgm_update(u8 *bgm) {
    int title = room_id_() == 0x63;
#ifdef VINS_DIST
    if (title && !was_title) debug_on = 0;           /* each new title visit starts with debug mode off */
    if (title && key_held(0x2000)) debug_on = 1;
#endif
    was_title = title;
    FN(0x1d7828, void, void *)(bgm);
    u8 *snd = (u8 *)U32(bgm + 0x10);
    if (snd) music_scale(snd);
}

/* The Contra code turns debug mode on (or off again) in the middle of a game (the user's request, 2026-11-11):
   Up Up Down Down Left Right Left Right B A on the D-pad. Read as the game's own presses (FUN_00521d3c: buttons
   pressed this tick, nothing while input is locked, so not inside menus or talks); sead pad bits: D-pad up 0x10000,
   down 0x20000, left 0x40000, right 0x80000, B 2, A 1. Called once a logic tick (main.c, the player's execute).
   The Debug tab itself appears the next time the tab bar brings its tabs in (opening and closing any menu, or a
   room change): its show filter (FUN_006d4e94 -> c_tab5_shown) only runs then. */
void konami_tick(void) {
    static const u32 seq[10] = { 0x10000, 0x10000, 0x20000, 0x20000, 0x40000, 0x80000, 0x40000, 0x80000, 2, 1 };
    static int at, idle;
    u32 got = 0;
    for (int k = 0; k < 6; k++) {
        static const u32 keys[6] = { 0x10000, 0x20000, 0x40000, 0x80000, 2, 1 };
        if (FN(0x521d3c, int, u32)(keys[k])) got = keys[k];
    }
    if (!got) { if (at && ++idle > 60) at = 0; return; }     /* 2 s with nothing: start over */
    idle = 0;
    if (got != seq[at]) { at = got == seq[0]; return; }
    if (++at < 10) return;
    at = 0;
    debug_on = !debug_on;
    FN(0x58d3b4, void, u32, float)(0x100040f, 0.0f);       /* the menus' "decided" sound */
}

/* Bottom-left tab shown? Stock: only online (FUN_00300904). With debug mode: always. */
int c_tab5_shown(void) { return debug_on || FN(0x300904, int, void)(); }

/* Skin tone by name, like Isabelle's title menu: Lightest, Light, Medium, Dark, Darkest. */
int looks_set(u8 *pl, int attr, int value) {
    u8 *blk = save_selected();
    if (!blk || attr < 0 || attr > 4) return 0;
    /* Body paint (tools/build_mod.py, section AJ): the skin byte is tone | paint << 4, paint 1-4 (white, green, blue,
       violet). 0x10-0x40 here puts a paint on over the tone that is there, 0x80 takes it off; a plain tone 0-15
       replaces both. */
    if (attr == 3 && value >= 0x10) value = (value & 0x70) | (blk[8] & 0xf);
    blk[look_off[attr]] = (u8)value;
    if (attr == 4) return 0;
    if (attr == 3) *(u32 *)(pl + 0x1B4 + 0x1C0) = tan_shade(blk + 4);
    look_refresh(pl);
    return 1;
}

/* Harriet's body paint (romfs: tools/build_paint.py; event 7, parameter 0x7040 + k through c_pot_event). It rides on
   her colour-contacts job, so her machine plays (the user 2026-11-12):
   in the chair, k 0-3 picks a paint and 5 the wash; her talk then goes to the contacts flow, where a branch the
   recomp answers (native/title.cpp: paint_pending) skips the eye questions. There: 6, before the machine: the eye
   colour she is to put in is the one the player has (her handler's two words: before +0x2e2, wanted +0x2e8), and the
   skin is already written, save and model, so the machine's own reload of the model shows it; 7, after it: a reload
   in case hers left the parts alone; 8: the job is over. */
int paint_pending;                                           /* 0 none, 1-4 a paint, 6 wash it off */
int paint_event(u8 *recept, u32 k) {
    u8 *pl = player_get_local(4, 0), *blk = save_selected();
    if (k < 6) paint_pending = (int)k + 1;
    else if (k == 8) paint_pending = 0;
    else if (pl && blk) {
        if (k == 6) {
            *(u16 *)(recept + 0x2e2) = *(u16 *)(recept + 0x2e8) = blk[7];
            blk[8] = (u8)((blk[8] & 0xf) | (paint_pending < 5 ? paint_pending << 4 : 0));
            *(u32 *)(pl + 0x1B4 + 0x1C0) = tan_shade(blk + 4);
        } else look_refresh(pl);
    }
    return 1;
}

/* Walking / running / swimming speed: the game's movement factors (data, same places vapecord's speed
   changer uses), scaled from their stock values. */
static const u32 spd_f[4] = { 0x886878, 0x886880, 0x886950, 0x5D41B0 };   /* floats; the last is swimming */
static float spd_stock[4]; static u8 spd_slide; static int spd_saved;
void speed_set(int mult_x2) {                        /* mult_x2: 2 = normal, 3 = 1.5x, 4 = 2x, 6 = 3x */
    if (!spd_saved) {
        for (int i = 0; i < 4; i++) spd_stock[i] = *(volatile float *)spd_f[i];
        spd_slide = U8(0x88689C); spd_saved = 1;
    }
    float m = mult_x2 * 0.5f;
    for (int i = 0; i < 4; i++) *(volatile float *)spd_f[i] = spd_stock[i] * m;
    U8(0x88689C) = (u8)(spd_slide * mult_x2 / 2);
}
