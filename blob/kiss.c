/* Villager interactions: friendship and the "Kiss" interaction (the game has no kiss; this one is put
   together from its own reactions, turning, a heart particle and the Love jingle).
   Research: work/findings/villager_kiss.md */
#include "game.h"

extern int debug_on;
int mode_active_kiss(int m) { return FN(0x3170f8, int, int, int)(m, 0); }

#define talk_partner   FN(0x52c878, u8 *, void)                           /* NPC being talked to, during a talk */
#define rec_of         FN(0x309eb8 | 1, u8 *, void *, void *)              /* villager's record of a player (Thumb) */
#define friend_add     FN(0x112f9c | 1, void, void *, int, void *, int)    /* clamps 0..255 (Thumb) */
#define pl_emotion     FN(0x6739b8, int, u8 *, int, int, int, int, int, s16 *, int, int)
#define react_ok       FN(0x5c3e84, int, void)
#define npc_emotion    FN(0x6eb990, int, void *, int, int, float)
#define npc_turn       FN(0x6e9be8, int, void *, int, s16 *, s16 *, int, float)
#define yaw_to         FN(0x7521a4, s16, void *, void *)
#define ptcl_at        FN(0x2075d4, int, u32, float *, s16 *, void *, int, int)
#define BEST_FRIENDS   200                                                 /* the game's top friendship level */

enum { EMO_HAPPY = 1, EMO_LOVE = 4, EMO_BASHFUL = 0x1A };
#define rand_n FN(0x2ff6f4, int, int)                                      /* 0 <= x < n */

/* Friendship 0..255 of the selected player with a villager slot, or -1 if they never met. */
static int friendship(u8 *villager) {
    u8 *r = rec_of(villager, (u8 *)U32(0xAAF14C) + 0x55A6);
    return r ? ((r[0xB9] >> 1) | ((r[0xBA] & 1) << 7)) : -1;
}
/* The resident villager the player is talking to (and its save slot), or 0. */
u8 *partner_villager(u8 **npc_out) {
    u8 *npc = talk_partner();
    if (!npc) return 0;
    u16 prof = *(u16 *)(npc + 0xC);
    if (prof != 0x191 && prof != 0x192 && prof != 0x194) return 0;
    u8 *v = *(u8 **)(npc + 0x1028), *base = (u8 *)U32(0x95BF74) + 0x292A4;
    if (v < base || (u32)(v - base) % 0x2518 || (u32)(v - base) / 0x2518 >= 10) return 0;
    if (npc_out) *npc_out = npc;
    return v;
}
int friendship_of(u8 *v) { return friendship(v); }           /* wear.c */
int kiss_allowed_for(u8 *v) { return v && (debug_on || friendship(v) >= BEST_FRIENDS); }

/* ---- holding the villager in place, and its lean (work/findings/villager_hold_anim.md) ----------------
   Villager actions go through its controller (npc+0x78) with priorities; the town AI asks at priority 0.
   While held, a looping "play animation" action of its own idle at priority 2 keeps it standing; every one
   of our requests uses priority 2 too. */
#define HOLD_PRIO 2
#define npc_anim  FN(0x6ea834, int, void *, int, int, int, int, float, float)  /* ctrl, prio, id, mode, restart; start, blend */
#define npc_idle  FN(0x6e9c2c, int, void *, int, float)
typedef void (*npc_play_t)(void *, int, int, int, void *, int, float, float, float);
#define NPC_PLAY(m, id, loop, fl, st, sp, bl) ((npc_play_t)(**(void ***)(m)))(m, id, loop, fl, 0, 0, st, sp, bl)
static u8 *h_npc, *h_vil; static int h_on, h_wait, h_free;   /* h_free: the villager's own talk has ended */
static int k_npc_off;                                         /* the kiss leaves the villager alone (a talk began) */
enum { ST_OFF, ST_ASK, ST_UP, ST_DOWN, ST_SIT };              /* sitting down together on a walk (far below) */
#define SIT_ANIM 0xae                                         /* chair_sitdown_wait1 */
static int st_state;
static void tb_reset(void);
void hold_release(void); void hold_handoff(void);
static int h_alive(void) { return h_npc && *(u8 **)(h_npc + 0x1028) == h_vil; }
/* Letting go without killing the villager's AI (work/findings/villager_resume_ai.md, kiss_alt_design.md).
   The town AI (AcNpcOut vt+0x144, ModuleOutdoor) is a state machine at npc+0x1334 (state byte npc+0x2ca9, 0 =
   wandering). Each state sends its action request once, on entry, then waits for that action to finish. Our prio-2
   actions replaced such a request (the AI keeps running during a hold, and a talk's end enters the next state from the
   talk code), so after a couple of kisses the AI waited forever: standing still, untalkable (npc+0x1035 = 1).
   So (1) while held, the NPC execute runs our function from the game's own override slot npc+0x964 instead of the AI
   (as the stock net-hit reaction FUN_00579c9c does): the AI is frozen, nothing of it is lost. (2) At the end that
   function calls the AI's own "set state 0" (back to wandering: idle prio 0, talkable, timers, collision bits) and
   returns 1; the execute then clears the slot and the AI goes on. (3) Before a talk we open ourselves (hang out,
   compliment, Give top lines) the slot is just dropped: the talk owns the villager and its end re-plans as usual.
   Never action 0x1b (FUN_00304224): that is the off-stage state; entering it hides the villager. */
#define OUT_VT        0x982b8                                  /* AcNpcOut vtable, offset in ModuleOutdoor */
#define OUT_BRAIN     0x612a8                                  /* its vt+0x144 (the AI) */
#define OUT_SET_STATE 0x4121c                                  /* AI set state (ai, state), ARM */
#define OV_DELEGATE_VT 0x905f04                                /* npc+0x980: DelegateR<AcNpc,bool>, set by the ctor */
static u32 out_base(u8 *npc) {                                 /* 0 unless a town villager of that class */
    u32 vt = *(u32 *)npc, base = vt - OUT_VT;
    if (*(u16 *)(npc + 0xc) != 0x192 || *(u32 *)(vt + 0x144) != base + OUT_BRAIN) return 0;
    return base;
}
static u8 *ov_npc; static int ov_end;
static int ov_brain(u8 *npc);
static int ov_ours(u8 *npc) {
    return npc && *(u8 **)(npc + 0x964) == npc + 0x980 && *(void **)(npc + 0x988) == (void *)ov_brain;
}
static void ai_wander(u8 *npc) {                               /* the AI's own way back to wandering */
    u32 b = out_base(npc);
    if (b) ((void (*)(u8 *, u32))(b + OUT_SET_STATE))(npc + 0x1334, 0);
    else npc_idle(npc + 0x78, 0, 6.0f);
}
static int ov_brain(u8 *npc) {                                 /* from the NPC execute, instead of the AI (r0 = npc) */
    if (npc != ov_npc) return 1;                               /* stale: give the AI back */
    if (!ov_end) return 0;                                     /* held: the AI stays frozen */
    ai_wander(npc);
    ov_npc = 0; ov_end = 0;
    return 1;                                                  /* done: the game clears npc+0x964 */
}
static void ov_install(u8 *npc) {
    if (ov_ours(npc)) { ov_npc = npc; ov_end = 0; return; }
    if (*(u32 *)(npc + 0x964) || *(u32 *)(npc + 0x980) != OV_DELEGATE_VT || !out_base(npc)) return;   /* a stock reaction runs */
    *(u8 **)(npc + 0x984) = npc;
    *(void **)(npc + 0x988) = (void *)ov_brain;
    *(u32 *)(npc + 0x98c) = 0;                                 /* adj 0: plain function */
    *(u8 **)(npc + 0x964) = npc + 0x980;
    ov_npc = npc; ov_end = 0;
}
static void ov_drop(u8 *npc) { if (ov_ours(npc)) *(u32 *)(npc + 0x964) = 0; if (ov_npc == npc) { ov_npc = 0; ov_end = 0; } }
/* Fallback when the slot was not ours (another class, or a stock reaction took it): a prio-0 idle once ours is done. */
static u8 *r_npc, *r_vil; static int r_t;
static void release_tick(void) {
    if (!r_npc) return;
    u8 *c = r_npc + 0x78;
    if (*(u8 **)(r_npc + 0x1028) != r_vil || ++r_t > 180) { r_npc = 0; return; }
    if (c[0x474] < 0x1d || !c[0x4dc]) return;                   /* our idle not taken or not done yet */
    npc_idle(c, 0, 6.0f);
    r_npc = 0;
}
void hold_arm(u8 *npc, u8 *vil) {
    if (h_on && h_npc != npc) hold_release();               /* never two held: the first would idle forever */
    if (r_npc == npc) r_npc = 0;                             /* held again before the release finished */
    if (ov_npc && ov_npc != npc) ov_drop(ov_npc);
    h_npc = npc; h_vil = vil; h_on = 1; h_wait = 0; h_free = 0; k_npc_off = 0;
    ov_install(npc);
}
void hold_tick(void) {
    if (!h_on) return;
    if (!h_alive()) { h_on = 0; return; }
    /* The current interaction mode (*(0x9516a0+0xc), FUN_0052be40) and its target actor handle (+0x14). */
    u8 *m = (u8 *)U32(0x9516a0 + 0xc);
    int mode_on_npc = m && *(u32 *)(m + 0x14) == *(u32 *)(h_npc + 0x54);
    if (!h_free) {
        if (((h_npc[0xb07] & 0x60) || mode_on_npc) && ++h_wait < 600) return;   /* still in its talk */
        h_free = 1;
    } else if (mode_on_npc || (h_npc[0xb07] & 0x60)) {
        /* A new talk with this villager (the player pressed A). Its talk first asks the villager to turn
           (priority 0) and waits for the turn; our priority-2 hold would swallow it and freeze the player in
           the talk mode. Let go at once, and keep the kiss's own requests off the villager. */
        k_npc_off = 1;
        hold_handoff();                                     /* the talk owns it now */
        return;
    }
    u8 *c = h_npc + 0x78;
    int ours_pending = c[0x474] < 0x1d && c[0x475] >= HOLD_PRIO;
    int ours_running = c[0x4dd] >= HOLD_PRIO && !c[0x4dc];
    if (!ours_pending && !ours_running)                     /* stand: its own idle, looping (sitting: that pose) */
        npc_anim(c, HOLD_PRIO, st_state == ST_SIT ? SIT_ANIM : *(u16 *)(h_npc + 0x830), 0, 0, 0.0f, 6.0f);
}
void hold_release(void) {                                   /* the interaction is over: back to its own life */
    if (h_on && h_alive()) {
        npc_idle(h_npc + 0x78, HOLD_PRIO, 6.0f);              /* ends our prio-2 action */
        if (ov_ours(h_npc) && ov_npc == h_npc) ov_end = 1;   /* next execute: AI to wandering, slot cleared */
        else { r_npc = h_npc; r_vil = h_vil; r_t = 0; }
    }
    h_on = 0;
}
void hold_handoff(void) {                                   /* a talk takes the villager over: just let go */
    if (h_on && h_alive()) { npc_idle(h_npc + 0x78, HOLD_PRIO, 6.0f); ov_drop(h_npc); r_npc = h_npc; r_vil = h_vil; r_t = 0; }
    h_on = 0;
}
static int vl_state, vl_id, vl_cut;
static void vlean_start(u8 *npc, u8 *vil, int cut) {
    vl_id = 0x1ab;                                                  /* npc_aprG2 for everyone: it leans in most */
    npc_anim(npc + 0x78, HOLD_PRIO, vl_id, 0, 1, 0.0f, 6.0f);
    vl_cut = cut; vl_state = 1;
}
static void vlean_tick(u8 *npc) {
    if (vl_state != 1 || !npc) return;
    u8 *m = *(u8 **)(npc + 0x68);
    if (!m || npc[0xa8] != 0xd || *(u16 *)(m + 0x70) != vl_id) return;
    if (FN(0x70acac, float, void *, int)(m, 0) >= (float)vl_cut) {
        NPC_PLAY(m, vl_id, 0, 0xF, (float)vl_cut, 0.0f, 0.0f); vl_state = 2;
    }
}

static u8 *k_npc, *k_vil, *k_pl; static int k_phase, k_t;
/* While they are closer than their collision allows, nothing may push them apart, or the push and our placing
   fight every frame (the jitter). The villager: its execute FUN_0057a474 runs the movement-collision resolver
   FUN_00614a64 only while bit 2 of actor+0xb06 is set (0x57a6xx: "flags << 0x1d < 0"); cleared for the kiss and
   put back after. The player: blob/main.c hook_move takes the no-collision copy of its move (move_noclip) while
   kiss_ghost() says so. They slide back apart before either is solid again. */
#define KISS_BACK 12                                           /* frames to slide back apart */
/* What actually bumped them (measured, 2026-11-06): the game's soft push between characters, about 0.4 x (32 - distance)
   per frame each way. Each actor has a push receiver filled for it (villager actor+0x8e8, player +0x4fc; FUN_00766bf8
   reads it: +0x2c count, 0 = no push). The villager's execute adds it only while bit 1 of +0xb06 is set (cleared here
   with bit 2); the player's FUN_0065179c adds it, so blob/main.c empties the player's receiver before its execute. */
static int k_col = -1;                                         /* the villager's own bits 1 and 2, while held off */
static int k_alive(void) { return k_npc && *(u8 **)(k_npc + 0x1028) == k_vil; }
static void npc_solid(int on) {
    if (!on) {
        if (!k_alive()) return;
        if (k_col < 0) k_col = k_npc[0xb06] & 6;
        k_npc[0xb06] &= ~6;
    } else if (k_col >= 0) {
        if (k_alive()) k_npc[0xb06] |= k_col;
        k_col = -1;
    }
}
int kiss_ghost(void *actor) { return actor && actor == k_pl && (k_phase == 3 || k_phase == 4); }
/* Start the kiss for a villager remembered when the Interact button was tapped: the villager blushes. */
void kiss_begin(u8 *npc, u8 *vil) {
    if (!npc || !vil || *(u8 **)(npc + 0x1028) != vil) return;
    k_npc = npc; k_vil = vil;
    k_phase = 1; k_t = 0;
}
int kiss_active(void) { return k_phase != 0; }
void lean_start(u8 *pl, int cut, int hold); int lean_busy(void);
extern int lean_cut;
/* Per frame for the local player, once the talk has closed:
   1 villager turns to the player; 2 the player turns to it and leans in (Approach G2, frozen at frame 12)
   with the Love jingle; 3 the villager answers with Love and a sparkle between them; 4 when the player is
   upright again, its own Love reaction (heart icon); 5 a little friendship. */
/* While leaning in, both slide toward each other until their centres are KISS_GAP apart (world units; a
   tile is 32), so their faces meet. Positions are set directly; the player's previous and last-safe positions
   too, or its movement code would pull it back. */
#define KISS_GAP 20.0f
static float k_p0[3], k_n0[3], k_dx, k_dz;
static void kiss_close_in(u8 *pl, float t) {
    float *p = (float *)(pl + 0x14), *n = (float *)(k_npc + 0x14);
    if (t > 1.0f) t = 1.0f;
    float px = k_p0[0] + k_dx * t, pz = k_p0[2] + k_dz * t;
    float nx = k_n0[0] - k_dx * t, nz = k_n0[2] - k_dz * t;
    p[0] = px; p[2] = pz;
    *(float *)(pl + 0x20) = px; *(float *)(pl + 0x28) = pz;
    *(float *)(pl + 0x1558) = px; *(float *)(pl + 0x1560) = pz;
    if (!k_npc_off) { n[0] = nx; n[2] = nz; }
}
static float k_sqrt(float v) { float r; __asm__("vsqrt.f32 %0, %1" : "=t"(r) : "t"(v)); return r; }

/* Per frame for the local player, once the talk has closed:
   1 the villager turns to the player; 2 the player turns to it and both lean in (npc_aprG2, frozen at frame
   12) while sliding together, the player's eyes closed, with the Love jingle; 3 they hold the kiss;
   4 upright again, both show their hearts; 5 a little friendship, and the villager is let go. */
/* "Talk to this NPC" (FUN_00578054, the A button's talk; hooked at its entry): refused for the villager while the
   kiss plays or the villager is held for it. A talk started then reaches the villager while the kiss drives it,
   the villager ignores it, and the talk mode waits for it forever with the player frozen. */
int orig_npc_talk(void *npc);                                   /* start.S */
int orig_talk_req(void *actor);                                 /* start.S */
static int kz_frames, pl_talk_frame = -10000;                   /* frame of the player's last talk request */
static int wk_on; static u8 *wk_npc;                           /* the walk (below) */
static int from_module(void *ret);
/* The player's own talk request (FUN_0052c1a0: talk mode 1, the target is found afterwards; hooked at its
   entry): none while the kiss plays or the villager is held for it (kisstrace: A during the lean started a
   talk the villager ignored, and the orphaned talk mode froze the player / hid the menus until a reload). */
int c_talk_req(void *actor) {
    if (k_phase || h_on) return 0;
    pl_talk_frame = kz_frames;
    return orig_talk_req(actor);
}
int orig_check_req(void *actor);                                /* start.S */
/* "Check / talk to this" (FUN_0052c4d8, mode 2; hooked at its entry): ModuleOutdoor uses it for the walker's own
   talks with the player. Refused for the walker when the module asks; the player's A goes through c_npc_talk. */
static int ours(const u8 *npc);
int stones_busy(void);                                         /* stones.c */
int c_check_req(u8 *actor) {
    if (ours(actor) || stones_busy()) return 0;                                  /* (0x578054 tail-calls it; five other callers don't) */
    return orig_check_req(actor);
}
static int from_module(void *ret) { return (u32)ret >= 0xc79000 && (u32)ret < 0x10000000; }   /* CRO code (after the 1.5 MB blob) */
static int ours(const u8 *npc) { return npc && ((k_phase && npc == k_npc) || (h_on && npc == h_npc)); }
int c_npc_talk(u8 *npc) {                                       /* -> 1 when the talk was queued (its callers check) */
    if (ours(npc)) return 0;
    if (!from_module(__builtin_return_address(0))) pl_talk_frame = kz_frames;   /* the player's, not ModuleOutdoor's */
    return orig_npc_talk(npc);
}

static int lean_state;
void wear_reset(void);                                          /* wear.c */
void approach_reset(void);                                      /* below */
void kiss_reset(void) {
    wear_reset();
    approach_reset();
    npc_solid(1);                                               /* (only if that villager is still there) */
    if (ov_npc && h_alive() && h_npc == ov_npc) ov_drop(ov_npc);
    r_npc = 0; ov_npc = 0; ov_end = 0;                          /* (its actor is gone with the room) */
    k_phase = 0; k_npc = k_vil = 0; k_npc_off = 0; k_pl = 0;
    h_on = 0; h_npc = h_vil = 0;
    vl_state = 0; lean_state = 0; st_state = 0;
    tb_reset();
}
static void kiss_steps(u8 *pl);
void kiss_tick(u8 *pl) {
    static u8 *last_pl; static int last_room = -1;
    int room = FN(0x2f74c8, int, void)();
    if (pl != last_pl || room != last_room) {
        if (last_pl) kiss_reset();
        last_pl = pl; last_room = room;
    }
    kz_frames++;
    hold_tick();
    release_tick();
    vlean_tick(h_npc);
    if (!k_phase) return;
    kiss_steps(pl);
}
static void kiss_steps(u8 *pl) {
    if (k_phase == 1) {
        if (mode_active_kiss(1) || mode_active_kiss(2) || !react_ok()) { if (++k_t > 600) { k_phase = 0; hold_release(); } return; }
        if (*(u8 **)(k_npc + 0x1028) != k_vil) { k_phase = 0; hold_release(); return; }
        s16 y = yaw_to(k_npc, pl);
        if (!k_npc_off) npc_turn(k_npc + 0x78, HOLD_PRIO, &y, (s16 *)0x9537c2, 0, 6.0f);
        k_phase = 2; k_t = 0; return;
    }
    if (k_phase == 2 && ++k_t >= 12) {                  /* both lean in together */
        float *p = (float *)(pl + 0x14), *n = (float *)(k_npc + 0x14);
        for (int i = 0; i < 3; i++) { k_p0[i] = p[i]; k_n0[i] = n[i]; }
        float dx = n[0] - p[0], dz = n[2] - p[2], d = k_sqrt(dx * dx + dz * dz);
        float move = d > KISS_GAP ? (d - KISS_GAP) * 0.5f : 0.0f;   /* each covers half the extra distance */
        k_dx = d > 0.01f ? dx / d * move : 0.0f; k_dz = d > 0.01f ? dz / d * move : 0.0f;
        *(s16 *)(pl + 0x2e) = yaw_to(pl, k_npc);
        lean_start(pl, lean_cut, 50);
        if (!k_npc_off) vlean_start(k_npc, k_vil, lean_cut);
        k_phase = 3; k_t = 0; return;
    }
    if (k_phase == 3) {                                 /* slide together during the lean, then hold */
        k_pl = pl;
        if (k_npc_off) npc_solid(1); else npc_solid(0);
        kiss_close_in(pl, (float)++k_t / (float)lean_cut);
        if (!lean_busy() || k_t > 600) { k_phase = 4; k_t = 0; }   /* (never wait on the lean for good) */
        return;
    }
    if (k_phase == 4) {                                 /* upright again: back to where they stood */
        if (k_npc_off) npc_solid(1);
        ++k_t;
        kiss_close_in(pl, 1.0f - (float)k_t / (float)KISS_BACK);
        if (k_t < KISS_BACK) return;
        npc_solid(1);                                   /* apart again: solid again */
        k_pl = 0;
        vl_state = 0;
        /* hearts, or now and then a bashful blush instead: each of them on its own, 1 in 3 (game RNG) */
        if (!k_npc_off) npc_emotion(k_npc + 0x78, HOLD_PRIO, rand_n(3) ? EMO_LOVE : EMO_BASHFUL, 6.0f);
        s16 y = yaw_to(pl, k_npc);
        pl_emotion(pl, rand_n(3) ? EMO_LOVE : EMO_BASHFUL, 1, 0, 8, 0, &y, 2, 0);
        k_phase = 5; k_t = 0; return;
    }
    if (k_phase == 5 && ++k_t >= 70) {
        int f = friendship(k_vil);
        if (f >= 0 && f < 255) friend_add(k_vil, 2, 0, 0);
        hold_release();                                 /* the villager goes about its day again */
        k_phase = 0;
    }
}

/* ---- the Interact button in the choice bubble while talking to a villager -------------------------------
   Layout/selWin/slct_win.arc carries a hidden "Interact" button (tools/build_layout.py). It is shown at the
   first choice of a talk with a resident villager. A tap answers that choice with its cancel option (as the
   game's own auto-cancel does), so the villager ends the talk; then our interactions window opens.
   Research: work/findings/talk_button.md */
#define TALK_OBJ()   (*(u8 **)(U32(0x95deac) + 0x14))
#define mode_cur     FN(0x52be40, int, void)            /* 0xe = no talk */
#define pane_find    FN(0x56878c, u8 *, void *, const char *)
#define touch_clear  FN(0x1b732c, void, void *)
#define TOUCH        0xad56e0
enum { TB_IDLE, TB_WAIT_END };
static int tb_state, tb_timer, tb_first, tb_closed;
static u8 *tb_talk, *tb_npc, *tb_vil;
u8 *interact_npc, *interact_vil;                         /* the villager of the open interactions window */
int interact_kiss;                                       /* kiss offered */
/* Set from the tap until the talk has ended: the flow runner's "replace flow" (0x60028c, start.S
   replace_stub) is dropped. Aborted flows still run their end handlers, and NNPC_Approach's (0x643c4c)
   queues a follow-up flow there, which is where the goodbye came from. */
int flow_block;
int win_color = -1;                                      /* main.c show(); read by aichat.c c_win_color */
/* The bottom-screen choice bubble (one long-lived SelectWindow, layout slct_win) has no colour animation, so
   while our windows are up its materials get the colours the top window has for win_color (frames 3 and 4 of
   msg_win_win_color.bclan: the inside like P_bg_*, the border like the P_soft_* stripes, the underlines like the
   P_soft_* stripes' strong colour); otherwise the stock colours, as every choice in the game shares this layout.
   The cursor and the highlighted text are left alone: the layout's own select animations drive them.
   nw::lyt: Picture (vtable 0x901c70) material at +0x13c; Window (0x901be8) frame materials: array at +0x160 of
   {u8 flip; Material *} (8 bytes), count u8 at +0x168. Material colours at +0x10: black RGBA, white RGBA. */
typedef struct { const char *pane; u8 c[3][8]; } tint_t;       /* colours: stock, purple (3), green (4) */
static const tint_t tints[] = {
    { "P_pattern_00",  { { 5, 5, 0, 0,  25, 20, 0, 255 },      { 5, 0, 3, 0,  35, 0, 25, 255 },
                         { 0, 5, 0, 0,  0, 25, 5, 255 } } },
    { "W_slct_00",     { { 255, 255, 230, 0,  255, 235, 106, 255 }, { 255, 215, 230, 0,  255, 127, 200, 255 },
                         { 195, 255, 180, 0,  50, 220, 85, 255 } } },
    { "P_kuchi_00",    { { 255, 255, 225, 0,  255, 255, 225, 255 }, { 255, 215, 230, 0,  255, 215, 230, 255 },
                         { 195, 255, 180, 0,  195, 255, 180, 255 } } },
    { "W_slct_sh_00",  { { 255, 200, 180, 0,  255, 200, 180, 255 }, { 235, 160, 200, 0,  235, 160, 200, 255 },
                         { 150, 210, 150, 0,  150, 210, 150, 255 } } },
    { "P_kuchi_sh_00", { { 255, 200, 180, 0,  255, 200, 180, 255 }, { 235, 160, 200, 0,  235, 160, 200, 255 },
                         { 150, 210, 150, 0,  150, 210, 150, 255 } } },
};
static const char *const underlines[6] = { "P_undrLine_00", "P_undrLine_01", "P_undrLine_02",
                                           "P_undrLine_03", "P_undrLine_04", "P_undrLine_05" };
static const u8 underline_c[3][8] = { { 0, 0, 0, 0,  255, 173, 33, 255 }, { 0, 0, 0, 0,  255, 127, 200, 255 },
                                      { 0, 0, 0, 0,  50, 220, 85, 255 } };
static void mat_set(u8 *mat, const u8 *c) { if (mat) for (int i = 0; i < 8; i++) mat[0x10 + i] = c[i]; }
static void pane_tint(u8 *C, const char *name, const u8 *c) {
    u8 *p = pane_find(C + 0x100, name);
    if (!p) return;
    if (*(u32 *)p == 0x901c70) mat_set(*(u8 **)(p + 0x13c), c);
    else if (*(u32 *)p == 0x901be8) {
        u8 *frames = *(u8 **)(p + 0x160);
        for (int i = 0; frames && i < p[0x168]; i++) mat_set(*(u8 **)(frames + 8 * i + 4), c);
    }
}
void bubble_tint(void) {
    u8 *T = U32(0x95deac) ? TALK_OBJ() : 0;
    u8 *C = T ? *(u8 **)(T + 0x34c) : 0;
    if (!C || *(u32 *)C != 0x909228) return;
    int k = win_color == 3 ? 1 : win_color == 4 ? 2 : 0;
    for (u32 i = 0; i < sizeof(tints) / sizeof(tints[0]); i++) pane_tint(C, tints[i].pane, tints[i].c[k]);
    for (int i = 0; i < 6; i++) pane_tint(C, underlines[i], underline_c[k]);
}
/* Returns 1 when the interactions window should open now (the talk has ended). */
/* ---- "Ask to hang out": the game's own home-visit quests --------------------------------------------
   Each villager slot has a 0x50-byte runtime entry (array 0xa82c58, npc+0x102c points at it); byte +0x24 is
   its pending request (0x21 none). When a talk opens, NNPC_Approach's quest branch (FUN_0063ce1c case 3)
   turns 0xe/0xf into follow-up 6 = NNPC_Q08_Req ("can I come over to your place?") and 0x10/0x11 into
   7 = NNPC_Q09_Req ("come over to my place"), each behind the game's own checks (daytime 6-18 h, house,
   no other appointment: FUN_00760c70 / FUN_00761ab0). Then the game's time picker and visit take over.
   We set the request and open the talk as the A button does (FUN_00578054). */
static u8 *hg_npc, *hg_vil, *hg_q; static int hg_state, hg_kind, hg_timer, hg_old;    /* state: 1 requested, 2 seen */
enum { HG_MINE, HG_THEIRS, HG_WALK, HG_COMPLIMENT, HG_GIVE_ASK, HG_GIVE_THANKS, HG_GIVE_NONE };   /* hg_kind; */
                                                              /* HG_GIVE_*: "Give top" (blob/wear.c) */
void wear_begin(u8 *npc, u8 *vil);                            /* wear.c */
static void walk_begin(void); static void walk_end(int message);
static void sit_ask(u8 *recept); static void sit_tick(u8 *pl);   /* sitting down together on a walk (below) */
static int wk_stop;                                           /* the player chose to end the walk (below) */
static int wk_is(u8 *recept);
static int hg_flow;                                           /* the next talk with hg_npc opens on the request */
int orig_npc_branch(void *, int *, void *); void orig_npc_talkflow(void *);   /* start.S */
int hangout_hour_ok(void) {
    int h = ((signed char *)FN(0x2fb378, u8 *, void)())[7];
    return h >= 6 && h < 18;
}
/* The game's own checks for offering these quests (as NNPC_Approach's quest branch does): FUN_00760c70 for
   the visit to the player (not online, in the town, daytime, the player's house, no other appointment),
   FUN_00761ab0 plus the appointment / house checks of 0x644814 for the visit to the villager. They read
   only the talk handler's villager (+0xf0), so a stand-in handler is enough. */
int hangout_check(u8 *npc, int their_place) {
    u8 fake[0x100];
    for (int i = 0; i < 0x100; i++) fake[i] = 0;
    *(u8 **)(fake + 0xf0) = npc;
    if (!their_place) return FN(0x760c70, int, void *, int)(fake, 1);
    if (!FN(0x761ab0, int, void *, int)(fake, 1)) return 0;
    u8 *pl = (u8 *)U32(0xAAEF18 + 0x234), *vil = *(u8 **)(npc + 0x1028);
    if (!pl || !vil) return 0;
    if (FN(0x309ef0, int, void *)(pl + 0x8dfa) && pl[0x8dfa + 9] != 3) return 0;   /* another appointment */
    if (*(u16 *)(pl + 0x8ec4) == *(u16 *)(npc + 0x9ac)) return 0;
    return vil[0x250f] == 0;
}
int hangout_set(u8 *npc, u8 *vil, int kind) {               /* kind: HG_MINE, HG_THEIRS, HG_WALK */
    if (!npc || !vil || *(u8 **)(npc + 0x1028) != vil) return 0;
    u8 *q = *(u8 **)(npc + 0x102c);
    if (!q) return 0;
    if (wk_on) walk_end(0);
    hg_q = q; hg_old = q[0x24];
    if (kind <= HG_WALK) q[0x24] = kind == HG_THEIRS ? 0x11 : 0x0f;   /* "right now" visits (0xe / 0x10: a set time); the */
                                                              /* walk borrows the visit to the player's following */
    hg_npc = npc; hg_vil = vil; hg_kind = kind; hg_state = 0;
    return 1;
}
void hangout_talk(void) {                                     /* once the player is free again */
    if (!hg_npc || *(u8 **)(hg_npc + 0x1028) != hg_vil) return;
    hg_state = 1; hg_timer = 0; hg_flow = 1;
    FN(0x578054, void, void *)(hg_npc);
}
static void hangout_tick(void) {                              /* the Interact button stays off in that talk */
    if (!hg_state) return;
    u8 *npc = 0; partner_villager(&npc);
    if (npc == hg_npc) hg_state = 2;
    else if (hg_state == 2 && mode_cur() == 0xe) {           /* the talk is over */
        hg_state = 0;
        if (hg_kind == HG_WALK) walk_begin();
        if (hg_kind == HG_COMPLIMENT && hg_vil) {               /* a compliment: a little friendship */
            int f = friendship(hg_vil);
            if (f >= 0 && f < 255) friend_add(hg_vil, 1, 0, 0);
        }
        /* the request flow's end handler cleared its pending request: give it back */
        if (hg_kind >= HG_COMPLIMENT && hg_q && hg_q[0x24] == 0x21 && hg_old != 0x21) hg_q[0x24] = (u8)hg_old;
        if (hg_kind == HG_GIVE_ASK && hg_npc && *(u8 **)(hg_npc + 0x1028) == hg_vil) {   /* "what is it?": hold it, */
            hold_arm(hg_npc, hg_vil);                                                       /* open the pockets */
            wear_begin(hg_npc, hg_vil);
        }
    } else if (hg_state == 1 && ++hg_timer > 300) {         /* the talk never started: undo the request */
        if (hg_kind <= HG_WALK && hg_q && hg_q[0x24] == (hg_kind == HG_THEIRS ? 0x11 : 0x0f)) hg_q[0x24] = (u8)hg_old;
        hg_state = 0; hg_flow = 0;
    }
}
static int hg_forced(u8 *recept) { return hg_state && hg_npc && *(u8 **)(recept + 0xf0) == hg_npc; }
/* Villager talk handler slot +0x104 = FUN_00634e58 (hooked at its entry) picks the talk's flow ("NNPC_" + name,
   FUN_002371cc; normally "Talk_Seq"). For the hangout talk, start the request flow itself: no greeting. */
int buy_branch(u8 *recept, int prm, int *result); int buy_is(const u8 *npc);   /* buy.c */
int ai_talkflow(u8 *recept);                                    /* aichat.c: Hold R + A = chat */
int ai_branch(u8 *recept, int prm, int *result);
static u8 *tf_recept; static int tf_frame;                   /* the talk whose flow this function picked, and when */
void c_npc_talkflow(u8 *recept) {
    orig_npc_talkflow(recept);
    tf_recept = recept; tf_frame = kz_frames;

    if (hg_flow && hg_forced(recept)) {
        hg_flow = 0;
        FN(0x2371cc, void, void *, const char *)(recept, hg_kind == HG_THEIRS ? "Q09_Req" : "Q08_Req");
    } else if (!hg_forced(recept)) {
        ai_talkflow(recept);
    }
}
/* Slot +0x120 = FUN_006331b8 (hooked at its entry) answers the flow's BRANCH nodes. tools/build_hangout.py adds a BRANCH 0x60 with
   parameter 0x7f at the entry of NNPC_Q08_Req / NNPC_Q09_Req: 1 = this is the hangout the player asked for. */
int c_npc_branch(u8 *recept, int *result, void *info) {
    if (FN(0x7559ac, int, void *)(info) == 0x60) {
        int prm = FN(0x755a98, int, void *)(info);
        if (prm == 0x7f) { *result = hg_forced(recept) && hg_kind <= HG_THEIRS; return 1; }   /* a hangout */
        if (prm == 0x7e) { *result = hg_forced(recept) && hg_kind == HG_WALK; return 1; }   /* a walk */
        if (prm == 0x77) { *result = hg_forced(recept) && hg_kind == HG_COMPLIMENT; return 1; }   /* a compliment */
        if (prm == 0x76) { *result = hg_forced(recept) && hg_kind == HG_GIVE_ASK; return 1; }     /* give top: */
        if (prm == 0x75) { *result = hg_forced(recept) && hg_kind == HG_GIVE_THANKS; return 1; }  /* what is it, */
        if (prm == 0x74) { *result = hg_forced(recept) && hg_kind == HG_GIVE_NONE; return 1; }    /* thanks, none */
        if (prm == 0x7d) { *result = 0; return 1; }                                       /* (unused) */
        if (prm == 0x7a) { *result = wk_is(recept) && kz_frames - pl_talk_frame < 180; return 1; }  /* WalkingA */
        if (prm == 0x7c) {                                    /* WalkingA: "call it a day" -> WalkingB's cancel */
            if (wk_is(recept)) { wk_stop = 1; FN(0x60028c, void, void *, const char *, int)(*(u8 **)(recept + 0x84), "NNPC_Q08_WalkingB", 0); }
            *result = 0; return 1;
        }
        if (prm == 0x79) { *result = wk_is(recept); return 1; }                           /* WalkingB: our walk */
        if (prm == 0x78) { *result = wk_stop; return 1; }                                 /* ... stopping */
        if (prm == 0x6f) { sit_ask(recept); *result = 0; return 1; }                      /* WalkingA: sit down */
        if (ai_branch(recept, prm, result)) return 1;                                     /* 0x68-0x6e: chat */
        if (buy_branch(recept, prm, result)) return 1;                                    /* 0x70-0x73: buy.c */
    }
    return orig_npc_branch(recept, result, info);
}

/* ---- "Go for a walk": the villager follows the player around town --------------------------------------
   The game's own following, borrowed from the "right now" visit to the player (its pace, speeds and path-finding):
   the walk talk is NNPC_Q08_Req, branch 0x7e: the walk line, then the stock accepted + start-visit events. While
   following, the villager's runtime entry (*(npc+0x102c)) byte +0x1e is non-zero.
   The talks while following are the game's NNPC_Q08_WalkingA (the player talks to it) and WalkingB (its own:
   "that's not the way to your place", "how long have we been wandering"). ModuleOutdoor picks them (talk reason
   npc+0x1034, its flow pick 0xba97ec), so tools/build_hangout.py edits the two flows under their own names:
   WalkingA, branch 0x7a (the player asked, on our walk): "keep walking?" -> keep: its reply (the follow goes on)
   / stop: the goodbye, branch 0x7c (we replace the flow with WalkingB). WalkingB, branch 0x79 (on our walk) ->
   0x78 (stopping): the stock "visit's off" event (EVENT 7, parameter 1: the game ends the follow) / otherwise
   a cheerful line and the stock "keep following" event. After the stop: the "nice walk" window and a little
   friendship. Entering the player's house with it: the game's visit takes over. */
static u8 *wk_vil, *wk_q; static int wk_room, wk_seen, wk_wait;
u8 *walk_msg_vil; int walk_msg;                               /* main.c shows the window when the player is free */
static void walk_begin(void) {                               /* after the walk talk: watch the follow */
    if (!hg_npc || *(u8 **)(hg_npc + 0x1028) != hg_vil) return;
    wk_npc = hg_npc; wk_vil = hg_vil; wk_q = *(u8 **)(hg_npc + 0x102c);
    wk_room = FN(0x2f74c8, int, void)(); wk_on = 1; wk_seen = 0; wk_wait = 0; wk_stop = 0;
}
static int wk_alive(void) { return wk_npc && *(u8 **)(wk_npc + 0x1028) == wk_vil; }
static int wk_ramps;                                          /* the beach ramps are open for our walker */
/* The beach ramps for a follower (walk_tick has the walls). The user's second test (2026-11-11, a GIF): the walls
   were off, the villager still stopped at the top and soon said its "where are we going" line (talk reason 0xc: the
   player is too far). The follow itself (FUN_0026ae88, steps at 0x95299c; FUN_0026aee4 decides to move) only walks
   when FUN_006a7e4c / FUN_006a748c find a way, tile by tile, and those refuse a tile that
   - lies in one of the two ramp rectangles town +0xf0f4 / +0xf104 ({x0, y0, x1, y1} in tiles, FUN_007482d0), or
   - has a ground type whose flag byte (0x95dd1a + type) lacks bit 0 (FUN_0051f70c(x, y, 1, 1) -> FUN_005ce300):
     the ramps are types 0x48 / 0x49, flags 0 (grass and sand: 7).
   Open: both rectangles emptied, bit 0 given to the two ramp types, the walls' masks 0. Closed: as the game has
   them. in_town: the town object is still there (the flag table is the program's own, always put back). */
#define GROUND_FLAGS ((u8 *)0x95dd1a)
static u32 wk_rect[2];
static void ramps(int open, int in_town) {
    u8 *town = in_town ? *(u8 **)0x950148 : 0;
    GROUND_FLAGS[0x48] = GROUND_FLAGS[0x49] = (u8)open;
    for (int k = 0; town && k < 2; k++) {
        *(u32 *)(town + 0xf02c + k * 0x4c + 0xc) = open ? 0 : 2 | (*(u8 **)(town + 0xf130) != 0);
        u32 *r = (u32 *)(town + 0xf0f4 + k * 0x10);
        if (open) { if (r[0] != 0x7fffffff) wk_rect[k] = r[0]; r[0] = 0x7fffffff; }
        else if (r[0] == 0x7fffffff) r[0] = wk_rect[k];
    }
}
static void walk_end_at(int message) {
    if (!wk_on) return;
    wk_on = 0; wk_stop = 0;
    if (wk_ramps) { wk_ramps = 0; ramps(0, FN(0x2f74c8, int, void)() == wk_room); }
    if (wk_q && (wk_q[0x24] == 0x21 || wk_q[0x24] == 0x0f) && hg_q == wk_q) wk_q[0x24] = (u8)hg_old;   /* its own request */
    if (wk_vil && message) {                                  /* the villager's goodbye says it all: no window */
        int f = friendship(wk_vil);
        if (f >= 0 && f < 255) friend_add(wk_vil, 1, 0, 0);
    }
}
static void walk_end(int message) { walk_end_at(message); }
static void walk_tick(void) {
    if (!wk_on) return;
    if (!wk_alive()) { walk_end_at(0); return; }
    if (FN(0x2f74c8, int, void)() != wk_room) { walk_end_at(0); return; }   /* indoors: the visit, or lost */
    /* The beach is part of the walk (the user's request, 2026-11-11). A visit's follow closes it: registering the
       follower (FUN_00695fb0(town, npc): town = *0x950148, follower at +0xf130) switches on four walls (collider
       flags +0xc bit 0), two of them across the beach ramps (+0xf02c, +0xf078; ModuleVillage builds them, 0xd19204
       in the analysis image). They stop the player and the follower alike, and pushing against one makes the
       follower complain (its vt+0x114(1) -> talk reason 5, "that's the way to the beach"). Ours: the two ramp walls
       off for as long as our walker is the follower; the game's own visits keep them.
       +0xc is who a wall stops (FUN_006f7eac: collider +0xc & the mover's kind): 2 = villagers, always there (why
       they never reach the beach), 1 = the player, added for a follow. The user's test of "bit 0 off": the player
       got through, the follower still stood at the wall and complained. So all of it off (ramps), and 2 back when
       the walk ends. */
    u8 *town = *(u8 **)0x950148;
    if (town && *(u8 **)(town + 0xf130) == wk_npc) { ramps(1, 1); wk_ramps = 1; }
    if (wk_q && wk_q[0x1e]) { wk_seen = 1; wk_wait = 0; return; }
    if (wk_stop) { if (!U32(0x9516a0 + 0xc)) walk_end_at(1); return; }      /* stopped: once the talk is over */
    if (wk_seen || ++wk_wait > 600) walk_end_at(0);           /* the game ended the follow, or it never began */
}
static int wk_is(u8 *recept) { return wk_on && recept && *(u8 **)(recept + 0xf0) == wk_npc; }

/* The talk's flow name ("NNPC_" + suffix, FUN_002371cc; hooked at its entry). The town villagers' talk handler
   (ModuleOutdoor subclass, vtable 0xbe0e14) picks "<P>_Q08_Walking" itself while following, so the walk is ended
   here: a talk with the walker is the player's (the villager's own talk requests are refused below), so it ends
   the walk and becomes a normal chat. */
void orig_flowname(void *recept, const char *suffix);          /* start.S */
void c_flowname(u8 *recept, const char *suffix) {
    orig_flowname(recept, suffix);
}
/* The villager's own talk requests (FUN_0052c8c4 / 0052ca50 / 0052cacc / 0052cbe0: talk modes it starts with the
   player; r0 = the villager; hooked at their entries): refused for the walker, so the visit's "that's not the way
   to your house" / "how long have we been wandering" talks never come and it follows anywhere in town. */
int orig_npc_req1(void *), orig_npc_req2(void *), orig_npc_req3(void *), orig_npc_req4(void *);   /* start.S */
#define NPC_REQ_HOOK(n) int c_npc_req##n(u8 *npc) { return ((wk_on && npc == wk_npc) || ours(npc)) ? 0 : orig_npc_req##n(npc); }
NPC_REQ_HOOK(1) NPC_REQ_HOOK(2) NPC_REQ_HOOK(3) NPC_REQ_HOOK(4)

/* Every villager talk starts its flow at FUN_006001f0(runner, 0) (bl at 0x23bb1c in the talk handler 0x23b9dc,
   hooked); the runner's +0x1c is the talk handler + 0x7c. ModuleOutdoor names the walking villager's flows itself
   (NNPC_Q08_WalkingA/B: "that's not the way to your place"), so the walk is handled here:
   - the player asked for this talk (A, within 2 s): end the walk, a normal chat (Talk_Seq), then the walk window;
   - the villager started it (the visit's detour complaints): no flow at all. The talk handler then sees the
     runner and the window idle and closes the talk by itself (0x23bb48), and the villager keeps following. */
/* The chat (Hold R + A) for the villagers whose flow pick never reaches FUN_00634e58 (the user's report,
   2026-11-10): a villager visiting the player's house (ModuleIndoor's pick 0xb4bf84 names the visit's flows by the
   talk reason and only falls back to the base for none) and one out on Main Street (ModuleNpcDt's pick 0x1400fe4
   never calls the base). FUN_006001f0 is what reads the flow's name, so the chat can still be picked here. The talk
   handler can be any talk's (a sign, an object), so its +0xf0 is only compared with the villager the player is
   talking to, never followed. */
void c_talk_start(u8 *R, int arg) {
    u8 *io = *(u8 **)(R + 0x1c), *npc = 0;                    /* the talk handler + 0x7c */
    u8 *recept = io ? io - 0x7c : 0;
    int picked = recept && recept == tf_recept && tf_frame == kz_frames;   /* c_npc_talkflow saw it already */
    tf_recept = 0;
    if (recept && !picked && partner_villager(&npc) && npc == *(u8 **)(recept + 0xf0) && !hg_forced(recept) &&
        !buy_is(npc))                                         /* R is held for the sale too (buy.c) */
        ai_talkflow(recept);
    FN(0x6001f0, void, void *, int)(R, arg);
}

static void tb_reset(void) { tb_state = TB_IDLE; flow_block = 0; tb_talk = tb_npc = tb_vil = 0; interact_npc = interact_vil = 0; }
int talk_button_tick(u8 *pl) {
    u8 *T = U32(0x95deac) ? TALK_OBJ() : 0;
    u8 *C = T ? *(u8 **)(T + 0x34c) : 0;
    int choice = T && C && T[4] == 5 && *(u32 *)C == 0x909228;
    u8 *npc = 0, *vil = partner_villager(&npc);
    if (npc != tb_talk) { tb_talk = npc; tb_first = 1; }          /* a new conversation */
    static int was_choice;
    if (was_choice && !choice) tb_first = 0;                       /* only the first choice of a talk */
    was_choice = choice;
    /* The choice window is one long-lived object whose layout stays drawn after a choice (talk, give an item),
       so the button is hidden every frame it is not wanted, not only during a choice. */
    u8 *btn = (C && *(u32 *)C == 0x909228) ? pane_find(C + 0x100, "N_vins_btn") : 0;
    hangout_tick();
    walk_tick();
    sit_tick(pl);
    int want = btn && choice && vil && tb_first && tb_state == TB_IDLE && !hg_state && !h_on && !k_phase;
    if (btn) { if (want) btn[0xb7] |= 1; else btn[0xb7] &= ~1; }
    switch (tb_state) {
    case TB_IDLE:
        if (want) {
            u8 *t = (u8 *)TOUCH; s16 x = *(s16 *)(t + 0xa), y = *(s16 *)(t + 0xc);
            if (t[0] && t[1] && x >= 4 && x < 105 && y >= 204 && y < 237) {    /* the pill, bottom-left (tools/make_interact_btn.py) */
                tb_npc = npc; tb_vil = vil;
                hold_arm(npc, vil);                                 /* keep it standing until we are done */
                s32 idx = *(s32 *)(C + 0xc0); if (idx < 0) idx = *(s32 *)(C + 8) - 1;
                *(s32 *)(C + 0x1270) = idx;                        /* close the choice (cancel option) ... */
                /* ... with no reply: when the choice closes, the window calls its talk handler's "answer
                   picked" (vt+0xa8 = 0x639350 for villagers, in town and in houses), which runs two one-shot
                   callbacks, +0x1fc (base, 0x236ca4) and +0x2b8; the villager's posts its answer line ("Oh,
                   OK. Don't be a stranger!"). Unset them (the empty callback is {0, 0}, 0x83fe20). */
                u8 *rc = *(u8 **)(T + 0x364);
                if (rc && *(u32 *)(*(u32 *)rc + 0xa8) == 0x639350) {
                    *(u32 *)(rc + 0x1fc) = 0; *(u32 *)(rc + 0x200) = 0;
                    *(u32 *)(rc + 0x2b8) = 0; *(u32 *)(rc + 0x2bc) = 0;
                }
                u8 *R = *(u8 **)(U32(0x95deac) + 0x18);             /* ... and end the villager's flows before */
                if (R) FN(0x6002b8, void, void *)(R);              /* their cancel branch runs: no goodbye line */
                flow_block = 1;                                     /* nor a follow-up flow (start.S) */
                touch_clear((void *)TOUCH);
                btn[0xb7] &= ~1;
                tb_state = TB_WAIT_END; tb_timer = 0; tb_closed = 0;
            }
        }
        break;
    case TB_WAIT_END:
        if (mode_cur() != 0xe) tb_closed = 0;
        else if (++tb_closed > 30) flow_block = 0;
        if (mode_cur() == 0xe && pl[0x1a9] == 6 && FN(0x723ad4, int, void *)(pl + 0x68)) {
            tb_state = TB_IDLE; flow_block = 0;
            interact_npc = tb_npc; interact_vil = tb_vil;
            interact_kiss = kiss_allowed_for(tb_vil);
            return 1;
        }
        if (++tb_timer > 1800) { tb_state = TB_IDLE; flow_block = 0; hold_release(); }
        break;
    }
    return 0;
}

/* ---- the kiss lean ----------------------------------------------------------------------------------
   The player plays the custom animation KISS_ANIM (romfs Vins/Anim, made with the Blender add-on) once through.
   Without it: the girl villagers' "approach" (0x1ab npc_aprG2, shared human set), played on the player and
   frozen part-way, before its head bob, reads as leaning in. */
#define KISS_ANIM "cnpc_kiss"
int canim_find(const char *name); float canim_frames(int k); void canim_start(u8 *model, int k, int loop);   /* anim.c */
static int lean_custom, lean_ticks; static float lean_prev;
#define model_anim  FN(0x1ce548, void, void *, int, int, int, int, float, float, float, float, float)
#define model_frame FN(0x70acac, float, void *, int)
#define LEAN_ANIM 0x1ab
int lean_cut = 12;                                   /* used by the kiss (chosen by the user) */
static int lean_hold, lean_at;
/* Start the lean on the player; it freezes at frame `cut` and holds for `hold` frames, then back to idle. */
#define face_of  FN(0x271d60, void *, void *)
#define face_eye FN(0x31d7f4, void, void *, int, int, int, float, float)
void lean_start(u8 *pl, int cut, int hold) {
    lean_custom = canim_find(KISS_ANIM);
    if (lean_custom >= 0) canim_start(pl + 0x1b4, lean_custom, 0);      /* once through, no freeze */
    else model_anim(pl + 0x1b4, LEAN_ANIM, 0, 0xF, 0, 0.0f, 1.0f, 6.0f, 6.0f, 6.0f);
    void *f = face_of(pl + 0x1b4);
    if (f) face_eye(f, 0x196, 1, 1, 0.0f, 1.0f);        /* eyes closed (the sleep reaction's eyes) */
    lean_at = cut; lean_hold = hold; lean_state = lean_custom >= 0 ? 3 : 1; lean_ticks = 0; lean_prev = 0.0f;
}
int lean_busy(void) { return lean_state != 0; }
/* The custom kiss is over: something else took the model, the last frame came, the frame went back (a looping
   export wraps, and a lag frame can step past the end unseen), or twice its length has passed whatever happened. */
static int custom_done(u8 *m) {
    float f = model_frame(m, 0), n = canim_frames(lean_custom);
    int done = *(u16 *)(m + 0x70) != 0xc || f >= n - 0.5f || f < lean_prev || ++lean_ticks > (int)n * 2 + 30;
    lean_prev = f;
    return done;
}
static void eyes_open(void *m) { void *f = face_of(m); if (f) face_eye(f, 0xc, 1, 1, 0.0f, 1.0f); }
void lean_tick(u8 *pl) {
    void *m = pl + 0x1b4;
    u32 cur = *(u16 *)((u8 *)m + 0x70);
    if ((lean_state == 1 || lean_state == 2) && cur != LEAN_ANIM) {   /* walking, a tool, a menu took the model */
        eyes_open(m); lean_state = 0; return;
    }
    if (lean_state == 1) {                           /* playing: freeze once the cut frame is reached */
        if (model_frame(m, 0) >= (float)lean_at) {
            model_anim(m, LEAN_ANIM, 0, 0xF, 0, (float)lean_at, 0.0f, 0.0f, 0.0f, 0.0f);
            lean_state = 2;
        }
    } else if ((lean_state == 2 && --lean_hold <= 0) ||  /* back to standing, smoothly: after the hold, or once */
               (lean_state == 3 && custom_done(m))) {    /* the custom kiss has played */
        if (lean_state == 2 || cur == 0xc)           /* (the custom kiss plays as 0xc: still ours) */
            model_anim(m, 0xc, 1, 0xF, 0, 0.0f, 1.0f, 8.0f, 8.0f, 8.0f);
        eyes_open(m);                                /* eyes open again */
        lean_state = 0;
    }
}

/* ---- a villager comes over to chat (the user's request, 2026-11-09) ----------
   Every 10 s (300 frames), while the player stands free in town, the native bridge hears which villagers could come
   over (wandering, talkable, on stage, on the player's level, 2..9 tiles away, met before: ai_approach_pick); now and
   then picks one (villager_chat.cpp ApproachOp: not within 4 minutes of a chat, then about one every 6 minutes,
   likelier for closer friends). Its chat begins at once, so Claude writes the opening line while it walks
   (ai_approach_begin). The walk is the game's own (route walk FUN_006e9c84 / run FUN_006e9648, requested as the
   town AI's wandering does them) at the hold's priority, with the AI frozen through the override slot (hold_arm;
   talk requests are refused meanwhile, interaction_rules.md). Next to the player the hold is handed off, and once
   the hand-off's idle has run and the player is free, the villager's own talk opens (FUN_00578054, as the town AI
   does: mode 2). Its flow becomes the chat (aichat.c ai_talkflow) and the villager speaks first. Anything else
   (the player walks off or gets busy, it can't get there, a room change): the hold is released (back to
   wandering) and the chat that never was is ended. */
#define npc_walk  FN(0x6e9c84, int, void *, int, float *, s16 *, int, float)   /* ctrl, prio, dest xyz, turn, 0; speed */
#define npc_run   FN(0x6e9648, int, void *, int, float *, s16 *, int, float)
#define ACTORS    0x9ab57c                       /* the actor list (FUN_006e45d4): +4 first node; +8 next, +0x10 actor */
#define TILE      32.0f
/* ---- sitting down together on a walk (the user's request, 2026-11-11) ----------------------------------------
   "Let's sit for a bit" in the walk talk (NNPC_Q08_WalkingA, branch 0x6f; tools/build_hangout.py). Once the talk is
   over both sit down where they stand (the user); the villager is held meanwhile
   (hold_arm: the follow's AI frozen, not ended).
   The game has no sitting on the ground, only the chair pose (0xae chair_sitdown_wait1, shared by players and
   villagers), which holds the body a seat's height above the actor's feet (measured on the player's skeleton: the
   legs lie 16.6 up, standing hips at 14), so on its own it sits on an invisible chair (the user's first test). So
   both actors are lowered by that seat while the pose plays, and raised again as they stand up:
   - the player stays in its idle state; the stick read (fpcam.c c_stick -> sit_stick) gives the game no input and
     the move call (main.c hook_move -> sit_hold) keeps the lowered spot in move mode 3 (no gravity, no collision);
   - the villager's update (FUN_0057a474) puts it back on the ground every frame unless its flag byte +0xb06 has
     bit 3 set and takes the no-collision path with bit 2 clear: both set so while sitting, put back after.
   The stick or A stands both up; the hold is handed off (hold_handoff: the AI runs again from where it was), so
   the follow goes on. */
#define SIT_DROP 14.5f
/* Getting down and up (the user: no straight blend, and not the game's hop into Kapp'n's boat either, tried in
   between). Two animations of our own, made from the game's standing and chair poses (tools/build_sit_anim.py ->
   romfs/Vins/Anim/vins_sit.bcres): vins_sitdown, a squat that slides the legs forward, and vins_situp, the same
   backwards; SIT_N frames each, the body down by smooth(frame / SIT_N), and the actors are lowered by the same
   curve here. They play as the wait (ID 0xc) with its table entry aimed at ours for the play call (anim.c): the
   player through canim_start, the villager with its action asked to play the wait (no restart, so it leaves the
   model alone once that has ID 0xc) and its model played directly.
   Turning (the user):
   seated, the stick turns the player on the spot, and the villager turns to face the same way. A stands both up. */
#define SIT_N     30
#define cam_yaw   FN(0x57ba08, s16, const float *, const float *)   /* atan2(dx, dz) */
#define stick_yaw FN(0x565cc0, int, float, float)
int canim_find(const char *name); void canim_start(u8 *model, int k, int loop);
u32 canim_aim(int k); void canim_unaim(u32 keep);              /* anim.c */
static int st_t, st_up, st_fix;
static s16 st_yaw, st_p0, st_v0;                               /* the player's facing; both facings at the start */
static float st_sx, st_sy;
static u8 *st_pl, st_nflags;
static float st_drop, st_pp[3], st_ny;
static void sit_ask(u8 *recept) { if (wk_is(recept) && st_state == ST_OFF) { st_state = ST_ASK; st_t = 0; } }
static void sit_npc(float drop) {                              /* the villager's height; below 0: as it was */
    if (!wk_alive()) return;
    if (drop < 0.0f) { wk_npc[0xb06] = (wk_npc[0xb06] & ~0xc) | (st_nflags & 0xc); drop = 0.0f; }
    else wk_npc[0xb06] = (wk_npc[0xb06] | 8) & ~4;
    *(float *)(wk_npc + 0x18) = *(float *)(wk_npc + 0x24) = st_ny - drop;
}
static void sit_end(void) {                                    /* at once: both as they were */
    if (st_state >= ST_UP) {
        sit_npc(-1.0f);
        /* Our get-up plays as the wait (ID 0xc) and ends on its last frame; the villager's own idle is that ID
           too, so nothing would bind the real one again (the user's test). The game's wait back on the model, by force. */
        u8 *mv = wk_alive() ? *(u8 **)(wk_npc + 0x68) : 0;
        if (mv && *(u16 *)(mv + 0x70) == 0xc) NPC_PLAY(mv, 0xc, 1, 0xF, 0.0f, 1.0f, 4.0f);
        if (h_on && h_npc == wk_npc) hold_handoff();
        st_drop = 0.0f; st_fix = 1;                            /* (sit_hold puts the player back up once) */
    }
    st_state = ST_OFF;
}
float *sit_stick(u8 *pl, float *st) {                          /* -> the stick for the game (0: the real one) */
    static float zero[2];
    if (st_state < ST_UP || pl != st_pl) return 0;
    st_sx = st ? st[0] : 0.0f; st_sy = st ? st[1] : 0.0f;
    if (st_state == ST_SIT && st_t > 8 && (pl[0x91a] & 0x40)) st_up = 1;   /* A: up again */
    pl[0x91a] = pl[0x91b] = 0;                                 /* no walking, tools or talks meanwhile */
    return zero;
}
int sit_hold(u8 *pl) {                                         /* from the move call: -> 1 while we place the player */
    if (pl != st_pl || (st_state < ST_UP && !st_fix)) return 0;
    float *p = (float *)(pl + 0x14);
    p[0] = p[3] = st_pp[0]; p[1] = p[4] = st_pp[1] - st_drop; p[2] = p[5] = st_pp[2];
    if (st_state < ST_UP) { st_fix = 0; return 0; }            /* ended at once: back up, then the game's own move */
    *(s16 *)(pl + 0x2e) = *(s16 *)(pl + 0x34) = st_yaw;
    return 1;
}
static void sit_play(u8 *pl, const char *name, int stock, float blend) {   /* on both: ours, or a stock one */
    int k = canim_find(name);
    u8 *c = wk_npc + 0x78, *mv = *(u8 **)(wk_npc + 0x68);
    if (k < 0 || !mv) {                                        /* (the file is not there: the plain blend) */
        model_anim(pl + 0x1b4, stock, 1, 0xF, 0, 0.0f, 1.0f, blend, blend, blend);
        npc_anim(c, HOLD_PRIO, stock, 0, 1, 0.0f, blend);
        return;
    }
    canim_start(pl + 0x1b4, k, 0);
    npc_anim(c, HOLD_PRIO, 0xc, 0, 0, 0.0f, 4.0f);
    u32 keep = canim_aim(k);
    NPC_PLAY(mv, 0xc, 0, 0xF, 0.0f, 1.0f, 4.0f);
    canim_unaim(keep);
}
static s16 turn_to(s16 from, s16 to) {                         /* a step of a turn */
    int d = (s16)(to - from);
    if (d > 0x300) d = 0x300; else if (d < -0x300) d = -0x300;
    return (s16)(from + d);
}
static void sit_tick(u8 *pl) {
    if (st_state == ST_OFF) return;
    st_t++;
    if (!wk_on || !wk_alive()) { sit_end(); return; }
    int idle = pl[PL_STATE] >= 6 && pl[PL_STATE] <= 0xb;        /* standing, with or without something in hand */
    u8 *m = pl + 0x1b4;
    if (st_state == ST_ASK) {                                   /* the talk is over, both stand free */
        if (st_t > 300 || h_on || k_phase) { st_state = ST_OFF; return; }
        if (!idle || !msg_idle(pl + PL_MSG) || mode_cur() != 0xe || (wk_npc[0xb07] & 0x60)) return;
        hold_arm(wk_npc, wk_vil);
        st_pl = pl; st_nflags = wk_npc[0xb06]; st_ny = *(float *)(wk_npc + 0x18);
        for (int i = 0; i < 3; i++) st_pp[i] = ((float *)(pl + 0x14))[i];
        st_yaw = st_p0 = *(s16 *)(pl + 0x2e); st_v0 = *(s16 *)(wk_npc + 0x2e);
        st_drop = 0.0f; st_state = ST_DOWN; st_t = 0; st_up = 0;
        sit_play(pl, "vins_sitdown", SIT_ANIM, 10.0f);
        return;
    }
    if (!h_on || h_npc != wk_npc || pl != st_pl || !idle) {     /* the villager or the player was taken */
        int cur = *(u16 *)(m + 0x70);                           /* still ours (the wait's ID while getting down / up)? */
        if (cur == SIT_ANIM || cur == 0xc) model_anim(m, 0xc, 1, 0xF, 0, 0.0f, 1.0f, 4.0f, 4.0f, 4.0f);
        sit_end();
        return;
    }
    float k = (float)st_t / SIT_N;
    k = k >= 1.0f ? 1.0f : k * k * (3.0f - 2.0f * k);
    /* The villager mirrors the player's turning (a true mirror:
       the player turns left, the villager turns right by as much), tick for tick, from the way it faced when it
       sat down. (Stepping toward the player's facing looked slow; copying it was not what was meant.) */
    *(s16 *)(wk_npc + 0x2e) = *(s16 *)(wk_npc + 0x3a) = (s16)(st_v0 - (s16)(st_yaw - st_p0));
    if (st_state == ST_DOWN) {
        st_drop = SIT_DROP * k;
        if (st_t >= SIT_N) {                                    /* down: the game's sitting pose, looping */
            model_anim(m, SIT_ANIM, 1, 0xF, 0, 0.0f, 1.0f, 2.0f, 2.0f, 2.0f);
            npc_anim(wk_npc + 0x78, HOLD_PRIO, SIT_ANIM, 0, 1, 0.0f, 2.0f);
            st_state = ST_SIT; st_t = 0;
        }
    } else if (st_state == ST_SIT) {
        if (st_sx * st_sx + st_sy * st_sy > 0.16f) {            /* the stick: look somewhere else */
            u8 *bs = *(u8 **)0x94edd4, *gc = bs ? *(u8 **)(bs + 0x1a4) : 0;
            s16 cam = gc ? cam_yaw((float *)(gc + 0x24), (float *)(gc + 0x30)) : 0;
            st_yaw = turn_to(st_yaw, (s16)(stick_yaw(st_sx, -st_sy) + cam));
        }
        if (st_up || (st_t > 12 && *(u16 *)(m + 0x70) != SIT_ANIM)) {   /* A; or a menu / tool took the model */
            sit_play(pl, "vins_situp", 0xc, 8.0f);
            st_state = ST_UP; st_t = 0;
        }
    } else {                                                    /* ST_UP */
        st_drop = SIT_DROP * (1.0f - k);
        if (st_t >= SIT_N) {
            model_anim(m, 0xc, 1, 0xF, 0, 0.0f, 1.0f, 4.0f, 4.0f, 4.0f);
            sit_end();
            return;
        }
    }
    sit_npc(st_drop);
}

extern u8 *ai_npc; extern int ai_came_talk;
int ai_approach_pick(u32 *cands, int n, int force); int ai_approach_begin(u8 *npc); void ai_approach_end(void);
void ai_chat_drop(void);                                        /* aichat.c */
int village(void);                                              /* layer1.c */
enum { AP_OFF, AP_WALK, AP_SETTLE, AP_TALK };
static u8 *ap_npc, *ap_vil; static int ap_state, ap_t, ap_stuck, ap_force; static float ap_aim[2], ap_best;

static float ap_d2(const u8 *a, const u8 *b) {
    float dx = *(float *)(a + 0x14) - *(float *)(b + 0x14), dz = *(float *)(a + 0x1c) - *(float *)(b + 0x1c);
    return dx * dx + dz * dz;
}
static void ap_stop(void) {                                     /* it came to nothing */
    if (ap_state == AP_WALK && h_on && h_npc == ap_npc && h_alive()) hold_release();   /* back to wandering */
    ap_state = AP_OFF; ap_npc = ap_vil = 0;
    ai_approach_end();
}
void approach_reset(void) {                                     /* a room change (kiss_reset): the actors are gone */
    if (ap_state == AP_OFF) return;
    ap_state = AP_OFF; ap_npc = ap_vil = 0;
    ai_approach_end();
}
static void ap_aim_at(u8 *pl) {                                 /* a tile short of the player, on its own side */
    float px = *(float *)(pl + 0x14), pz = *(float *)(pl + 0x1c);
    float dx = *(float *)(ap_npc + 0x14) - px, dz = *(float *)(ap_npc + 0x1c) - pz, len = k_sqrt(dx * dx + dz * dz);
    if (len < 1.0f) return;
    float dest[3] = { px + dx / len * TILE, *(float *)(ap_npc + 0x18), pz + dz / len * TILE };
    if (len > 4 * TILE) npc_run(ap_npc + 0x78, HOLD_PRIO, dest, (s16 *)0x9537be, 0, 1.25f);   /* as the AI's own */
    else npc_walk(ap_npc + 0x78, HOLD_PRIO, dest, (s16 *)0x9537bc, 0, 0.75f);
    ap_aim[0] = px; ap_aim[1] = pz;
}
/* The villagers who could come over: {friendship << 16 | villager id}, and their actors. any: the debug menu's
   "Call a villager over" (also villagers the player hasn't met, from 1.5 to 12 tiles) */
static int ap_candidates(u8 *pl, u32 *cand, u8 **who, int any) {
    int n = 0;
    float py = *(float *)(pl + 0x18), lo = any ? 2.25f : 4.0f, hi = any ? 144.0f : 81.0f;
    for (u8 *node = *(u8 **)(ACTORS + 4); node && n < 10; node = *(u8 **)(node + 8)) {
        u8 *a = *(u8 **)(node + 0x10);
        if (!a || !out_base(a) || a[0x2ca9] != 0 || a[0x1035] || *(u32 *)(a + 0x964) || !(a[0xb06] & 0x40)) continue;
        u8 *v = *(u8 **)(a + 0x1028);                           /* wandering, talkable, its own AI, on stage */
        int f = v ? friendship(v) : -1;
        float d = ap_d2(a, pl), dy = *(float *)(a + 0x18) - py;
        if (!v || (f < 0 && !any) || d < lo * TILE * TILE || d > hi * TILE * TILE || dy > 8.0f || dy < -8.0f) continue;
        cand[n] = ((u32)(f < 0 ? 0 : f) << 16) | *(u16 *)(v + 0x2c);
        who[n++] = a;
    }
    return n;
}
/* The debug menu's "Call a villager over": how many could come right now (0: nobody near enough); one of them
   sets off once the menu is closed and the player stands free (within 10 s) */
int approach_force(u8 *pl) {
    u32 cand[10]; u8 *who[10];
    if (!pl || !village() || ap_state != AP_OFF || ai_npc) return 0;
    int n = ap_candidates(pl, cand, who, 1);
    if (n) ap_force = 300;
    return n;
}
void approach_tick(u8 *pl) {
    static u32 frames; static int stale;
    frames++;
    if (ap_state == AP_OFF) {
        int force = ap_force > 0;
        if (force) ap_force--;
        if ((!force && frames % 300) || !village()) return;
        if (ai_npc && mode_cur() == 0xe) {                      /* a chat whose talk ended without its goodbye */
            if (!force && ++stale >= 3) { ai_chat_drop(); stale = 0; }   /* (30 s: counted on the 10 s beat) */
            return;
        }
        stale = 0;
        if (ai_npc || pl[PL_STATE] != 6 || !msg_idle(pl + PL_MSG) || mode_cur() != 0xe || k_phase || h_on ||
            hg_state || wk_on || tb_state != TB_IDLE) return;
        u32 cand[10]; u8 *who[10];
        int n = ap_candidates(pl, cand, who, force);
        if (!n) return;
        int k = ai_approach_pick(cand, n, force);
        if (k < 0 || k >= n || !ai_approach_begin(who[k])) return;
        ap_force = 0;
        ap_npc = who[k]; ap_vil = *(u8 **)(ap_npc + 0x1028);
        hold_arm(ap_npc, ap_vil);                               /* the AI frozen: our walk below */
        ap_state = AP_WALK; ap_t = 0; ap_stuck = 0; ap_best = ap_d2(ap_npc, pl);
        ap_aim_at(pl);
        return;
    }
    if (!ap_npc || *(u8 **)(ap_npc + 0x1028) != ap_vil) { ap_stop(); return; }
    ap_t++;
    float d = ap_d2(ap_npc, pl);
    u8 *c = ap_npc + 0x78;
    int free = pl[PL_STATE] == 6 && msg_idle(pl + PL_MSG) && mode_cur() == 0xe;
    if (ap_state == AP_WALK) {
        if (!h_on || h_npc != ap_npc) { ap_stop(); return; }    /* something else took the hold */
        if (mode_cur() != 0xe || ap_t > 900 || d > 144 * TILE * TILE) { ap_stop(); return; }   /* busy, 30 s, 12 tiles */
        if (d <= 2.25f * TILE * TILE) {                         /* next to the player (1.5 tiles): held, standing, */
            if (!free) return;                                  /* until the player stands free too */
            hold_handoff();                                     /* idle at prio 2, the slot dropped: its own AI */
            ap_state = AP_SETTLE; ap_t = 0;
            return;
        }
        if (ap_t % 60 == 0) {                                   /* no closer in 3 s: blocked, or the player walks off */
            if (d > ap_best - 0.0625f * TILE * TILE) { if (++ap_stuck >= 3) { ap_stop(); return; } }
            else ap_stuck = 0;
            if (d < ap_best) ap_best = d;
        }
        if (ap_t % 15 == 0) {                                   /* the player moved, or the walk ended short of them */
            float mx = *(float *)(pl + 0x14) - ap_aim[0], mz = *(float *)(pl + 0x1c) - ap_aim[1];
            int ended = c[0x474] >= 0x1d && ((c[0x30] != 1 && c[0x30] != 2) || c[0x4dc]);   /* walk 1, run 2 */
            if (mx * mx + mz * mz > 0.5625f * TILE * TILE || ended) ap_aim_at(pl);
        }
    } else if (ap_state == AP_SETTLE) {
        if (ai_came_talk) { ap_state = AP_OFF; ap_npc = 0; return; }   /* the player's A got there first: the chat */
        if (ap_t > 60 || d > 9 * TILE * TILE) { ap_stop(); return; }    /* the player got busy again, or left */
        int pend2 = c[0x474] < 0x1d && c[0x475] >= HOLD_PRIO, run2 = c[0x4dd] >= HOLD_PRIO && !c[0x4dc];
        if (pend2 || run2 || !free) return;                     /* a prio-2 action of ours would refuse the talk's */
        FN(0x578054, void, void *)(ap_npc);                     /* prio-0 turn. Now: its own talk with the player */
        ap_state = AP_TALK; ap_t = 0;                           /* (the AI may have asked for a walk: the turn */
                                                                /* replaces it) */
    } else {                                                    /* AP_TALK: until its flow is the chat */
        if (ai_came_talk) { ap_state = AP_OFF; ap_npc = 0; return; }
        if (ap_t > 180) ap_stop();
    }
}
