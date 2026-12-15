/* Flower potting: Leif turns a flower from the pockets into a potted one, tools/build_potting.py has his dialogue and
   tools/build_potted.py the items (custom furniture, so they never wilt).

   His dialogue reaches this through event 7 with a parameter of 0x7000 and up (the cave in build_mod.py, in NpcSpTalkRecept's
   event handling, which every special NPC goes through). Event 0x11 is the stock item picker: it takes its "greyed out" mask from
   the filter at +0x68 of the flow sub-object (recept +0x7c) when there is one (FUN_005db7f0, FUN_006d1f78 calls it for each pocket with the item and its lock
   byte; non-zero greys it), and afterwards FUN_0029d960 keeps the picked item at recept +0x130. The flower goes back into the
   same pocket slot as the potted item, so full pockets don't matter. */
#include "game.h"
#include "vui.h"

#define RECEPT_FILTER 0xe4                                   /* the flow sub-object, recept +0x7c, then its +0x68 */
#define RECEPT_ITEM   0x130
#define FIRST_FLOWER  0x292f
#define FLOWERS       41
#define FIRST_POTTED  (0x372a + 1500)                        /* tools/build_potted.py FIRST_SLOT */
#define PLANTERS      9
#define POCKETS       0x6bd0
#define pocket_item   FN(0x724424, u32 *, u8 *, int, int)    /* -> slot's item */
#define pocket_lock   FN(0x724578, int, u8 *, int)
#define pocket_set    FN(0x2bf9cc, void, u8 *, int, const u32 *, int, int)
#define player_block  FN(0x2fb94c, u8 *, void)

static u32 pot_flower;                                       /* the picked flower's item id, 0 none */
static int pot_planter;

static int is_flower(u32 id) { id &= 0x7fff; return id >= FIRST_FLOWER && id < FIRST_FLOWER + FLOWERS; }
static int pot_filter(const u32 *item, int lock) { return lock || !is_flower(*item & 0xffff); }

/* Choosing the planter: a little stage above the shop's walls (tools/build_pot_stage.py), Re-Tail's table on a floor before a back
   wall, with the chosen planter in the middle of the table and the ones either side of it beside it, seen through the game camera
   (blob/fpcam.c c_cam_view asks pv_view for the eye). All of it is furniture actors in mode 1 (placed): mode 2, the catalog's, is
   pinned to the world's origin and never drew here. Room 0x44 holds 3 pieces in stock, build_mod.py raises that. A piece's
   position is +0x14; +0x554, +0x564, +0x574 is the world matrix's translation, both are kept so it is where we say from its first
   frame. Leif's text box and the wallet are hidden meanwhile. Event 0x7002 runs for as long as this is up (2 = again next
   frame). The numbers are read every frame, so they can be tuned over RPC. */
#define place_make  FN(0x691544, void, void *, void *, int, int, int, int, int)
#define spawn_place FN(0x6904b4, int, void *)
#define ftr_delete  FN(0x5204b0, void, void *)
#define CHOSEN      (*(volatile u8 *)0x94fd2b)               /* branch 0xd: case 0 when set */
#define STAGE_ITEM  (FIRST_POTTED - 1)                       /* tools/build_pot_stage.py SLOT */
#define TALK        (*(u8 **)0x95deac)                       /* +0x14 the talk: +0x340 its window, a layout at +0x5c */
#define LAYOUT_VT   0x8f7bc8                                 /* a layout object; +0x20 its nw::lyt::Layout's root pane holder */
#define WALLET      (*(u8 **)0x292cc8)                       /* +0xa: the wallet is up (FUN_00292ca8 clears it) */
float pv_x = 256.0f, pv_y = 400.0f, pv_z = 256.0f;           /* the stage */
float pv_spacing = 64.0f, pv_top = 8.0f, pv_radius = 175.0f, pv_eye = 30.0f, pv_look = 16.0f, pv_slide = 0.78f;
int pv_mode = 1;
u8 *pv_actor[6];                                             /* the stage, then five pots, left to right; the third is chosen */
static int pv_on, pv_shown, pv_wait, pv_choice, pv_wallet, pv_tile;
static float pv_off;                                         /* the pots' slide, in places, to 0 */
static u8 *pv_roots[6];                                      /* the talk window's layouts, hidden */

static const char *const pv_names[PLANTERS] = { "Brick box", "Wooden crate", "Wicker basket", "Wicker tray", "Barrel",
                                                "Ceramic bowl", "Teal vase", "Brown pot", "White pot" };
/* the bottom screen (tools/build_vpot.py GRID, layout coordinates: the middle of the screen, +y up) */
static const s16 pv_grid[PLANTERS][2] = { { -112, 56 }, { -56, 56 }, { 0, 56 }, { 56, 56 }, { 112, 56 }, { -84, 2 }, { -28, 2 }, { 28, 2 }, { 84, 2 } };
#define TOUCH       ((const volatile u8 *)0xad56e0)          /* +0 held, +1 changed this frame, +0xa x, +0xc y */
#define K_A 1
#define K_B 2
#define K_UP 0x10000
#define K_DOWN 0x20000
#define K_LEFT 0x40000
#define K_RIGHT 0x80000
#define sound       FN(0x58c514, void, void *, u32)
#define sound_mgr   FN(0x584134, void *, void)
#define SE_MOVE     0x100040e
#define SE_DECIDE   0x100040f
int pot_ui_start(void); void pot_ui_show(int on); void pot_ui_stop(void); void vui_keys(u32 *pressed, u32 *repeat);
u8 *pot_ui_pane(const char *name); u8 *pot_ui_text(const char *name); void pot_ui_say(u8 *tb, const u16 *s); void pot_ui_move(u8 *p, float x, float y);
static int pv_sel;

static void pv_show_sel(void) {
    static u16 text[24];
    pot_ui_move(pot_ui_pane("P_sel"), pv_grid[pv_sel][0], pv_grid[pv_sel][1]);
    vui_put(text, 24, pv_names[pv_sel]);
    pot_ui_say(pot_ui_text("T_name"), text);
}
/* one frame of input: -> 1 done (pv_choice says what) */
static int pv_input(void) {
    u32 t, r;
    vui_keys(&t, &r);
    int s = pv_sel;
    if (r & K_RIGHT) s = (s + 1) % PLANTERS;
    if (r & K_LEFT) s = (s + PLANTERS - 1) % PLANTERS;
    if (r & (K_UP | K_DOWN)) s = s < 5 ? 5 + (s > 3 ? 3 : s) : s - 5;
    if (TOUCH[0] && TOUCH[1]) {
        int x = *(volatile s16 *)(TOUCH + 0xa) - 160, y = 120 - *(volatile s16 *)(TOUCH + 0xc);
        if (y < -82 && y > -114) {
            if (x > 24 && x < 136) t |= K_A;
            if (x < -24 && x > -136) t |= K_B;
        }
        for (int i = 0; i < PLANTERS; i++) {
            int dx = x - pv_grid[i][0], dy = y - pv_grid[i][1];
            if (dx > -26 && dx < 26 && dy > -26 && dy < 26) s = i;
        }
    }
    if (s != pv_sel) { pv_sel = s; pv_show_sel(); sound(sound_mgr(), SE_MOVE); }
    if (t & K_A) { pv_choice = pv_sel; sound(sound_mgr(), SE_DECIDE); return 1; }
    if (t & K_B) { pv_choice = -1; sound(sound_mgr(), SE_DECIDE); return 1; }
    return 0;
}

static u8 *pv_spawn(u32 item, int tile) {
    u8 place[16];
    place_make(place, &item, tile, 8, 0, 0, pv_mode);
    return (u8 *)spawn_place(place);
}
static void pv_put(u8 *a, float x, float y, float z) {
    if (!a) return;
    float *p = (float *)(a + 0x14);
    p[0] = x; p[1] = y; p[2] = z;
    *(float *)(a + 0x554) = x; *(float *)(a + 0x564) = y; *(float *)(a + 0x574) = z;
}
static void pv_screen(int on) {                              /* the top screen to itself */
    u8 *win = TALK ? *(u8 **)(*(u8 **)(TALK + 0x14) + 0x340) : 0;
    if (on) {
        int n = 0;
        for (int i = 0; win && i < 0xd00 && n < 6; i += 4)
            if (*(u32 *)(win + i) == LAYOUT_VT && *(u8 **)(win + i + 0x20)) {
                pv_roots[n] = *(u8 **)(win + i + 0x20);
                pv_roots[n][0xb7] &= ~1;
                n++;
            }
        pv_wallet = FN(0x292ca8, int, void)();
    } else {
        for (int i = 0; i < 6; i++) { if (pv_roots[i]) pv_roots[i][0xb7] |= 1; pv_roots[i] = 0; }
        if (pv_wallet) WALLET[0xa] = 1;
    }
}
static void pv_clear(int from) {
    for (int i = from; i < 6; i++) { if (pv_actor[i]) ftr_delete(pv_actor[i]); pv_actor[i] = 0; }
}
int pv_view(float *eye, float *at) {                         /* -> 1: the camera looks at the stage */
    if (!pv_on) return 0;
    at[0] = pv_x; at[1] = pv_y + pv_look; at[2] = pv_z;
    eye[0] = pv_x; eye[1] = pv_y + pv_look + pv_eye; eye[2] = pv_z + pv_radius;
    return 1;
}
static int pv_run(void) {
    if (!pv_on) {
        if (!pot_flower) { CHOSEN = 0; return 1; }
        int st = pot_ui_start();
        if (st == 3) { pot_ui_stop(); CHOSEN = 0; return 1; }
        if (st != 2) return 2;
        pv_choice = -1; pv_shown = -1; pv_sel = 0; pv_off = 0.0f;
        pv_show_sel();
        pot_ui_show(1);
        pv_screen(1);
        pv_actor[0] = pv_spawn(STAGE_ITEM, 6);
        pv_on = 1;
        return 2;
    }
    if (pv_input()) {
        pot_ui_stop();
        pv_clear(0);
        pv_screen(0);
        pv_on = 0;
        if (pv_choice >= 0) pot_planter = pv_choice;
        CHOSEN = pv_choice >= 0;
        return 1;
    }
    int want = pv_sel;
    #define POTTED(n) (FIRST_POTTED + (((n) + 2 * PLANTERS) % PLANTERS) * FLOWERS + (pot_flower - FIRST_FLOWER))
    #define NEXT_TILE (8 + (pv_tile++ & 3))
    if (want != pv_shown) {                                  /* five pots: the two past the screen's edges are there so a pot is
                                                                loaded before it comes into view */
        int d = (want - pv_shown + PLANTERS) % PLANTERS;
        if (pv_shown >= 0 && pv_actor[1] && pv_actor[5] && (d == 1 || d == PLANTERS - 1)) {
            if (d == 1) {
                ftr_delete(pv_actor[1]);
                for (int i = 1; i < 5; i++) pv_actor[i] = pv_actor[i + 1];
                pv_actor[5] = pv_spawn(POTTED(want + 2), NEXT_TILE);
                pv_off += 1.0f;
            } else {
                ftr_delete(pv_actor[5]);
                for (int i = 5; i > 1; i--) pv_actor[i] = pv_actor[i - 1];
                pv_actor[1] = pv_spawn(POTTED(want - 2), NEXT_TILE);
                pv_off -= 1.0f;
            }
        } else {                                             /* any further: all five, gone this frame, new the next */
            int any = 0;
            for (int i = 1; i < 6; i++) any |= pv_actor[i] != 0;
            if (any) { pv_clear(1); return 2; }
            for (int i = 0; i < 5; i++) pv_actor[1 + i] = pv_spawn(POTTED(want + i - 2), NEXT_TILE);
            pv_off = 0.0f;
        }
        pv_shown = want;
    }
    pv_put(pv_actor[0], pv_x, pv_y, pv_z);
    pv_off *= pv_slide;
    for (int i = 0; i < 5; i++) pv_put(pv_actor[1 + i], pv_x + (i - 2 + pv_off) * pv_spacing, pv_y + pv_top, pv_z);
    return 2;
}

int sell_reese(u8 *recept);                                  /* blob/sellbox.c */
int paint_event(u8 *recept, u32 k);                                     /* blob/looks.c */
int c_pot_event(u8 *recept, u32 param) {
    if ((param & 0xff) == 2) return pv_run();
    if ((param & 0xff) == 0x30) return sell_reese(recept);
    if ((param & 0xff) == 0x31) { CHOSEN = 0; return 1; }
    if ((param & 0xf0) == 0x40) return paint_event(recept, param & 0xf);   /* Harriet's body paint (looks.c) */
    switch (param & 0xff) {
    case 0:
        *(u32 *)(recept + RECEPT_FILTER) = (u32)pot_filter;
        pot_flower = 0;
        break;
    case 1:
        *(u32 *)(recept + RECEPT_FILTER) = 0;
        if (is_flower(*(u32 *)(recept + RECEPT_ITEM) & 0xffff)) pot_flower = *(u32 *)(recept + RECEPT_ITEM) & 0x7fff;
        break;
    case 0x20: {
        u8 *block = player_block();
        if (!block || !pot_flower || pot_planter >= PLANTERS) break;
        u8 *pockets = block + POCKETS;
        for (int i = 0; i < 16; i++) {
            if ((*pocket_item(pockets, i, 0) & 0x7fff) != pot_flower || pocket_lock(pockets, i)) continue;
            u32 item = FIRST_POTTED + pot_planter * FLOWERS + (pot_flower - FIRST_FLOWER);
            pocket_set(pockets, i, &item, 0, 1);
            break;
        }
        pot_flower = 0;
        break;
    }
    default:
        if ((param & 0xf0) == 0x10) pot_planter = param & 0xf;
    }
    return 1;
}
