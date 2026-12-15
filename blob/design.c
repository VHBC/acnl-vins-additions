/* The pocket design screen's "pattern storage" button (book icon, bottom left).

   BsMenuMyDesign (menu 1, profile 0x222) builds its layout in FUN_0025a458; for the round Mii button it does
   FUN_0056878c(layout obj+0x310, "B_chara_00") (the tap area), FUN_004b4fc0(layout, "G_Mii", 1) (the panes the
   button animations move), FUN_002b6a00(button obj+0x2140, {bounding, group, 0, 0, 0, index 0, 0}) and
   FUN_002f7508(controller obj+0x205c, button, 1) (binds the touch / select animations and adds it to the
   controller), then FUN_0025ab64 shows or hides N_Mii. tools/build_design_layout.py adds our twin N_vbook
   (B_vbook_00, G_vbook) to Layout/mydsnWin/m_design.arc; c_dsn_setup (in place of that FUN_0025ab64 call)
   registers it the same way, on a control of our own (ctor FUN_002b6de0, 0x110 bytes like the menu's).
   A decided control's index (+0xc8) reaches FUN_00258734(screen, index) at 0x257b64, followed by the change to
   the "selected" state (table 0x851d24 +0x20); c_dsn_decide takes our index instead (state table entries are
   {fn, adj} pairs: +0x28 is NOT a close, it is the Mii button's handler FUN_00256e08 - it hung the screen).
   But the screen locks that controller (+0x2130 bit 8, FUN_0025a904 every frame) unless the icon grid hands it
   the focus, which it does not while N_Mii is hidden: touches on our button never reached it (seen live). So
   c_dsn_tick (after the controller's update, bl at 0x25aa2c) does the button's touch itself with the control's
   own methods: vt+0x14 hit test (touch point *0xad56e0 +0xa/+0xc; +0 held, +1 pressed / released this frame),
   vt+0x1c(on, sound) highlight + touch sound + touch anim, vt+0x24 the "ok" anims + decide sound, vt+0x2c
   true while those play, vt+0x30 steps them a frame (nothing else does: frame stuck at 0, seen live). Only in
   the browsing state (FUN_00257864).

   The QR button (bottom right, where the Mii button goes) is the book's twin: N_vqr, B_vqr_00, G_vqr, its own control, so
   its own copies of the animations (FUN_002f7508 gives each control them). It is only there when ModuleShop is: see
   c_room_modules. A press swaps the page control for two wide buttons, Scan and Make (N_vqrm); one of those asks for a
   pattern, and the grid's next decide goes to the QR menu instead of the pattern's option list (c_dsn_decide). A design has
   to come from that decide: the grid's own cursor reads -1 once a touch has left it (FUN_007234f8, focus bit +0xd4). */
#include "game.h"

#define find_pane    FN(0x56878c, void *, void *, const char *)
#define find_group   FN(0x4b4fc0, void *, void *, const char *, int)
#define ctrl_ctor    FN(0x2b6de0, void *, void *)
#define ctrl_set     FN(0x2b6a00, void, void *, u32 *)
#define ctrl_add     FN(0x2f7508, void, void *, void *, int)
#define dsn_decide   FN(0x258734, void, u8 *, int)
#define dsn_menu_ui  FN(0x25ab64, void, u8 *)
#define state_set    FN(0x8177a0, void, void *, u32, u32)
#define DSN_STATES   ((const u32 *)0x851d24)
#define VBOOK_INDEX  0x56                                    /* our control's index (design slots are 0..9) */
#define VQR_INDEX    0x59

static u32 vbook_ctrl[0x110 / 4] __attribute__((aligned(8)));
static u32 vqr_ctrl[0x110 / 4] __attribute__((aligned(8)));
static u8 *vbtn;                                             /* the button in use: vbook_ctrl or vqr_ctrl */
static int vqr_on;                                           /* the QR button is up */
static int vbook_held, vbook_ok;
static int vstore_pending, vstore_on, vstore_seen, vstore_back;   /* our storage screen: to open / open / seen;
                                                                 the pattern screen to reopen after it */                             /* touch on our button; its confirm anim playing */
static u8 *vbook_screen;                                     /* the screen our control was added to */
/* The page arrows (blob/dpages.c): controls like the book's for the hit test and the sounds only. Not added to the
   controller: its animations are one object shared by all its controls, so an arrow's press lit the book (seen). */
static u32 arrow_ctrl[4][0x110 / 4] __attribute__((aligned(8)));   /* +: the Scan and Make buttons */
static int arrow_held;                                       /* 1 / 2: that arrow is pressed */
static u8 *page_text, *page_pane;
static u8 *qr_panel, *qr_pills, *qr_hint, *qr_pill[2];        /* N_vqrm, N_vqrb, T_vhint, N_vsc, N_vmk */
static void row_panes(u8 *screen);                         /* the key row (below) */
static int qr_ui;                                            /* 0 off, 1 the two buttons, 2 pick for a scan, 3 pick for a
                                                                code, 4 not enough memory */
extern int dpage;
void dpage_go(int p); void dpage_label(u8 *text); void dpage_icons(u8 *screen); void dpage_tick(void);
int qr_room(void);
void design_qr(int mode, u32 slot);
extern int mod_shop;
u32 dsn_presses, dsn_calls, dsn_last_index, dsn_state;       /* (read over RPC) */

u32 dsn_bg_kind = 10, dsn_bg_frame;                          /* BsMenuBg (*0x94f708) +0x614 kind / +0x61c frame as
                                                                the pattern screen had them (read over RPC) */
static int vstore_back_seen;
void c_dsn_setup(u8 *screen) {
    dsn_menu_ui(screen);
    u8 *bg = *(u8 **)0x94f708;
    if (bg && !vstore_back_seen) { dsn_bg_kind = *(u32 *)(bg + 0x614); dsn_bg_frame = *(u32 *)(bg + 0x61c); }
    vstore_back_seen = 0;
    void *bnd = find_pane(screen + 0x310, "B_vbook_00");
    void *grp = bnd ? find_group(screen + 0x310, "G_vbook", 1) : 0;
    if (!bnd || !grp) return;                               /* an older m_design.arc: no button */
    u8 *pane = find_pane(screen + 0x310, "N_vbook");
    if (pane) pane[0xb7] |= 1;                               /* shown (nw::lyt pane flag bit 0, as N_Mii's) */
    u8 *c = (u8 *)vbook_ctrl;
    ctrl_ctor(c);
    u32 p[7] = { (u32)bnd, (u32)grp, 0, 0, 0, VBOOK_INDEX, 0 };
    ctrl_set(c, p);
    *(u32 *)(c + 0xcc) = 0x100040f; *(u32 *)(c + 0xd0) = 0x100040e;   /* decide / touch sounds, */
    c[0xda] = 1; c[0xdb] = 1; c[0xdc] = 1;                  /* as FUN_0025ab64 does for a shown Mii button */
    vbook_held = vbook_ok = 0;
    ctrl_add(screen + 0x205c, c, 1);
    vbook_screen = screen;
    vqr_on = 0; vbtn = 0;
    int mii_up = 0;
    void *qbnd = mod_shop ? find_pane(screen + 0x310, "B_vqr_00") : 0;
    void *qgrp = qbnd ? find_group(screen + 0x310, "G_vqr", 1) : 0;
    if (qgrp) {
        u8 *q = (u8 *)vqr_ctrl, *qp = find_pane(screen + 0x310, "N_vqr"), *pl = *(u8 **)(0xaaef18 + 0x234);
        ctrl_ctor(q);
        u32 r[7] = { (u32)qbnd, (u32)qgrp, 0, 0, 0, VQR_INDEX, 0 };
        ctrl_set(q, r);
        *(u32 *)(q + 0xcc) = 0x100040f; *(u32 *)(q + 0xd0) = 0x100040e;
        q[0xda] = 1; q[0xdb] = 1; q[0xdc] = 1;
        ctrl_add(screen + 0x205c, q, 1);
        if (qp) {
            qp[0xb7] |= 1;
            if (pl && pl[0x5540]) {                          /* the Mii button is up (as FUN_0025ab64): it has this
                                                                corner, so we sit beside it and the page control moves
                                                                over. Pane x: +0x28 */
                u8 *pg = find_pane(screen + 0x310, "N_vpage");
                *(float *)(qp + 0x28) = 69.0f;
                if (pg) *(float *)(pg + 0x28) = -30.0f;
                mii_up = 1;
            }
        }
        vqr_on = 1;
    }
    static const char *const bnds[4] = { "B_vprv", "B_vnxt", "B_vscan", "B_vmake" };
    arrow_held = 0;
    for (int k = 0; k < 4; k++) {
        u8 *a = (u8 *)arrow_ctrl[k];
        ctrl_ctor(a);
        u32 q[7] = { (u32)find_pane(screen + 0x310, bnds[k]), 0, 0, 0, 0, VBOOK_INDEX + 1 + k, 0 };
        ctrl_set(a, q);
        *(u32 *)(a + 0x1c) = *(u32 *)(screen + 0x205c + 0xc);   /* the hit test's layout, as FUN_002f7508 sets it */
        *(u32 *)(a + 0xcc) = 0x100040f; *(u32 *)(a + 0xd0) = 0x100040e;
        a[0xda] = 1; a[0xdb] = 1; a[0xdc] = 1;
    }
    u8 *pg = page_pane = find_pane(screen + 0x310, "N_vpage");
    if (pg) pg[0xb7] |= 1;
    qr_ui = 0;
    qr_panel = find_pane(screen + 0x310, "N_vqrm");
    qr_pills = find_pane(screen + 0x310, "N_vqrb");
    qr_hint = find_pane(screen + 0x310, "T_vhint");
    qr_pill[0] = find_pane(screen + 0x310, "N_vsc");
    qr_pill[1] = find_pane(screen + 0x310, "N_vmk");
    if (vqr_on && qr_panel && mii_up) {                      /* narrower, between the book and the moved QR button */
        *(float *)(qr_panel + 0x28) = -20.0f;
        *(float *)(qr_panel + 0x40) = 0.72f;
        *(float *)(qr_panel + 0x44) = 0.72f;
    }
    page_text = find_pane(screen + 0x310, "T_vpage");
    row_panes(screen);
    dpage_label(page_text);
    if (dpage) dpage_icons(screen);                          /* reopened on another page: its designs and order */
}

/* The screen's layout is built here (bl FUN_00569184 at 0x25a5a8): our page number needs a font, which a layout finds
   through its archive (screen +0xc8) and only while it is built; this screen has no text of its own, so it never
   registers the two global fonts as the menus with text do (as vui.c add_fonts, 0x1fb83c). */
void c_dsn_build(u8 *layout, u32 a, u32 b, u32 c) {
    void *fm = *(void **)0x9529bc;
    u8 *arc = layout - 0x310 + 0xc8;
    for (int n = 0; fm && n < 2; n++) {
        u8 *o = FN(0x7480d0, u8 *, void *, int)(fm, n);
        if (!o) continue;
        (*(void (**)(void *))(*(u32 *)o + 8))(o);
        FN(0x4b4c6c, void *, void *, const char *, void *)(arc + 0xc, *(const char **)(o + 4), FN(0x52e6c8, void *, void *, int)(fm, n));
    }
    FN(0x569184, void, u8 *, u32, u32, u32)(layout, a, b, c);
}

static void vbook_action(u8 *screen);
static void pane_show(u8 *p, int on) { if (p) p[0xb7] = (p[0xb7] & ~1) | (on != 0); }
static void qr_ui_set(int m) {
    qr_ui = m;
    pane_show(qr_panel, m != 0);
    pane_show(qr_pills, m == 1);
    pane_show(qr_hint, m >= 2);
    pane_show(page_pane, m == 0);
    static const unsigned short *const say[3] = { u"Choose a slot to replace", u"Choose a pattern", u"Not enough memory here" };
    if (m >= 2 && qr_hint) (*(void (**)(void *, const unsigned short *, int))(*(u32 *)qr_hint + 0x78))(qr_hint, say[m - 2], 0);
}
static void qr_toggle(void) { qr_ui_set(qr_ui ? 0 : qr_room() ? 1 : 4); }
int c_dsn_decide(u8 *screen, int index) {
    dsn_calls++; dsn_last_index = (u32)index;
    if (screen == vbook_screen && (qr_ui == 2 || qr_ui == 3) && index >= 0 && index < 10) {
        int mode = qr_ui - 1;
        u8 *pl = *(u8 **)(0xaaef18 + 0x234);
        qr_ui_set(0);
        if (pl) design_qr(mode, FN(0x712850, u32, u8 *, u32)(pl + 0x2c, index));
        return 1;
    }
    if ((index != VBOOK_INDEX && index != VQR_INDEX) || screen != vbook_screen) { dsn_decide(screen, index); return 0; }
    if (index == VQR_INDEX) qr_toggle(); else vbook_action(screen);
    return 1;
}

#define TOUCH        ((const volatile u8 *)0xad56e0)
#define DSN_BROWSE   0x257864                                /* the screen's state while the grid takes input */
#define VT(c, off)   (*(u32 *)(*(u32 *)(c) + (off)))

static void vbook_action(u8 *screen) {
    dsn_presses++;
    (void)screen;
    *(volatile u32 *)0x94fd58 |= 0x20;                       /* close: MENU_FLAGS "close now", as the tab bar's back /
                                                                B does (debug_tab_close.md); design_tick opens ours */
    vstore_pending = 1;
}

static void pill_scale(int k, float v) {                     /* a pressed wide button sinks a little: pane scale +0x40 */
    if (qr_pill[k]) { *(float *)(qr_pill[k] + 0x40) = v; *(float *)(qr_pill[k] + 0x44) = v; }
}

/* Keys for the bottom row (book, page arrows or Scan / Make, QR). The stock grid only ever hands its key focus to the
   Mii button, so the row keeps a focus of its own: Down from the grid's bottom row moves onto it, Left / Right along
   it, A presses, Up goes back to the patterns (a touch also leaves it). While the row has the focus the grid's update
   (bl FUN_0029b6f8 at 0x25a9a0 -> c_dsn_grid) is skipped, so the grid neither moves nor decides on those keys. The
   focused button is drawn a little bigger: the arrows have no animations of their own (see arrow_ctrl). */
enum { RK_A = 1, RK_UP = 0x10000, RK_DOWN = 0x20000, RK_LEFT = 0x40000, RK_RIGHT = 0x80000 };
enum { R_BOOK, R_LEFT, R_RIGHT, R_QR };
static int row_on, row_at, row_shown = -1, row_shown_ui, hover_at = -1;   /* hover_at: under the C-stick hand */
static u8 *row_pane[6][2];                                   /* book, prev, next, scan, make, QR: picture (+ shadow) */
static u32 row_keys(void) {
    u8 *m = *(u8 **)0x9752d4;
    if (!m || !*(u32 *)(m + 0xd0) || !*(u8 **)(m + 0xd8)) return 0;
    return *(u32 *)(**(u8 ***)(m + 0xd8) + 4);               /* pressed this frame (sead bits, as blob/vui.c) */
}
static void row_panes(u8 *screen) {
    static const char *const names[6][2] = { {"N_vbook", 0}, {"P_vprv", "P_vprv_s"}, {"P_vnxt", "P_vnxt_s"},
                                             {"N_vsc", 0}, {"N_vmk", 0}, {"N_vqr", 0} };
    for (int i = 0; i < 6; i++)
        for (int j = 0; j < 2; j++) row_pane[i][j] = names[i][j] ? find_pane(screen + 0x310, names[i][j]) : 0;
    row_on = 0; row_shown = -1;
}
static int row_slot(int at, int ui) { return at == R_BOOK ? 0 : at == R_QR ? 5 : ui == 1 ? 2 + at : at; }
static void row_scale(int slot, float v) {
    for (int j = 0; j < 2; j++) {
        u8 *p = row_pane[slot][j];
        if (p) { *(float *)(p + 0x40) = v; *(float *)(p + 0x44) = v; }
    }
}
static void row_show(void) {                                 /* the focused button bigger, the one before back */
    int at = row_on ? row_at : hover_at;
    if (at == row_shown && qr_ui == row_shown_ui) return;
    if (row_shown >= 0) row_scale(row_slot(row_shown, row_shown_ui), 1.0f);
    if (at >= 0) row_scale(row_slot(at, qr_ui), 1.18f);
    row_shown = at; row_shown_ui = qr_ui;
}
static void row_leave(void) { row_on = 0; row_show(); }
static int row_ok(int at) { return at != R_QR || vqr_on; }
static void row_press(u8 *screen) {
    u8 *c;
    if (row_at == R_BOOK || row_at == R_QR) {               /* as a touch released over it: the ok animation, then */
        c = row_at == R_BOOK ? (u8 *)vbook_ctrl : (u8 *)vqr_ctrl;   /* c_dsn_tick acts */
        vbtn = c;
        FN(VT(c, 0x24), void, u8 *)(c);
        vbook_ok = 1;
        if (row_at == R_BOOK) row_leave();                   /* the screen closes */
        return;
    }
    int k = qr_ui * 2 + (row_at == R_RIGHT);
    u8 *a = (u8 *)arrow_ctrl[k];
    FN(VT(a, 0x38), void, u8 *)(a);                          /* the decide sound */
    if (k >= 2) { row_leave(); qr_ui_set(k); return; }       /* Scan / Make: now pick a pattern in the grid */
    dpage_go((dpage + (k == 0 ? -1 : 1) + 13) % 13);
    dpage_label(page_text);
    dpage_icons(screen);
}
/* The C-stick hand (New 3DS): the menu manager FUN_006d1e64 has it on at +0x40, its point at *(+0x1f4)+0x4c0; a
   control's vt+0x18 is the hit test against it (vt+0x14 is the touch one). Stock buttons take A over it as a tap. */
static int ptr_mode(void) { u8 *m = FN(0x6d1e64, u8 *, void)(); return m && m[0x40]; }
static u8 *row_ctrl(int at) {
    if (at == R_BOOK) return (u8 *)vbook_ctrl;
    if (at == R_QR) return vqr_on ? (u8 *)vqr_ctrl : 0;
    return (u8 *)arrow_ctrl[qr_ui * 2 + (at == R_RIGHT)];
}
static int ptr_over(void) {
    for (int at = R_BOOK; at <= R_QR; at++) {
        u8 *c = row_ctrl(at);
        if (c && FN(VT(c, 0x18), int, u8 *)(c)) return at;
    }
    return -1;
}
void c_dsn_grid(u8 *grid) {                                  /* in place of FUN_0029b6f8(screen + 0x464) */
    u8 *screen = grid - 0x464;
    int ours = screen == vbook_screen && dsn_state == DSN_BROWSE && qr_ui <= 1 && !vbook_ok && !vbook_held && !arrow_held;
    if (!ours || TOUCH[0]) { row_on = 0; hover_at = -1; row_show(); FN(0x29b6f8, void, u8 *)(grid); return; }
    u32 k = row_keys();
    if (ptr_mode()) {                                        /* the hand: over one of ours, A presses it */
        row_on = 0;
        hover_at = ptr_over();
        if (hover_at >= 0 && (k & RK_A)) {
            row_at = hover_at;
            hover_at = -1;
            row_press(screen);
            row_show();
            return;                                          /* the grid does not see this A */
        }
        row_show();
        FN(0x29b6f8, void, u8 *)(grid);
        return;
    }
    hover_at = -1;
    if (!row_on) {
        int at = FN(0x7234f8, int, u8 *)(grid);              /* the grid's cursor: 0-4 top row, 5-9 bottom, < 0 none */
        if ((k & RK_DOWN) && at >= 5 && at <= 9) {
            static const u8 col[5] = { R_BOOK, R_LEFT, R_LEFT, R_RIGHT, R_QR };
            row_at = col[at - 5];
            if (!row_ok(row_at)) row_at = R_RIGHT;
            row_on = 1;
            FN(VT((u8 *)vbook_ctrl, 0x3c), void, u8 *)((u8 *)vbook_ctrl);   /* the touch sound as a move cue */
            row_show();
            return;
        }
        FN(0x29b6f8, void, u8 *)(grid);
        return;
    }
    if (k & RK_UP) { row_leave(); return; }
    if (k & (RK_LEFT | RK_RIGHT)) {
        int d = (k & RK_LEFT) ? -1 : 1, at = row_at + d;
        while (at >= R_BOOK && at <= R_QR && !row_ok(at)) at += d;
        if (at >= R_BOOK && at <= R_QR && at != row_at) {
            row_at = at;
            FN(VT((u8 *)vbook_ctrl, 0x3c), void, u8 *)((u8 *)vbook_ctrl);
        }
    } else if (k & RK_A) row_press(screen);
    row_show();
}

void c_dsn_tick(u8 *ctl) {                                   /* in place of FUN_002f71e4(screen + 0x205c) */
    FN(0x2f71e4, void, u8 *)(ctl);
    u8 *screen = ctl - 0x205c, *c = vbtn ? vbtn : (u8 *)vbook_ctrl;
    if (screen != vbook_screen) return;
    dsn_state = *(u32 *)(screen + 0xb0);
    if (vbook_ok) {                                          /* the confirm animation (stepped here: vt+0x30, the
                                                                locked controller does not), then act */
        if (vbook_ok++ < 30 && FN(VT(c, 0x2c), int, u8 *)(c)) { FN(VT(c, 0x30), void, u8 *)(c); return; }
        vbook_ok = 0;
        if (c == (u8 *)vqr_ctrl) qr_toggle(); else vbook_action(screen);
        return;
    }
    int held = TOUCH[0], edge = TOUCH[1];
    if (arrow_held) {                                        /* a page arrow or wide button: acts on release over it */
        int k = arrow_held - 1;
        u8 *a = (u8 *)arrow_ctrl[k];
        if (held) return;
        int hit = FN(VT(a, 0x14), int, u8 *)(a), d = k == 0 ? -1 : 1;
        arrow_held = 0;
        if (k >= 2) pill_scale(k - 2, 1.0f);
        if (hit) {
            FN(VT(a, 0x38), void, u8 *)(a);                  /* the decide sound */
            if (k >= 2) { qr_ui_set(k); return; }
            dpage_go((dpage + d + 13) % 13);
            dpage_label(page_text);
            dpage_icons(screen);
        }
        return;
    }
    if (!vbook_held) {
        if (held && edge && dsn_state == DSN_BROWSE && qr_ui <= 1)
            for (int k = qr_ui * 2; k < qr_ui * 2 + 2; k++) {
                u8 *a = (u8 *)arrow_ctrl[k];
                if (FN(VT(a, 0x14), int, u8 *)(a)) {
                    arrow_held = k + 1;
                    FN(VT(a, 0x3c), void, u8 *)(a);          /* touch sound */
                    if (k >= 2) pill_scale(k - 2, 0.94f);
                    return;
                }
            }
        if (held && edge && dsn_state == DSN_BROWSE) {
            c = (u8 *)vbook_ctrl;
            if (!FN(VT(c, 0x14), int, u8 *)(c)) c = vqr_on ? (u8 *)vqr_ctrl : 0;
            if (c && FN(VT(c, 0x14), int, u8 *)(c)) {
                vbtn = c;
                vbook_held = 1;
                FN(VT(c, 0x1c), void, u8 *, int, int)(c, 1, 1);
            }
        }
        return;
    }
    int hit = FN(VT(c, 0x14), int, u8 *)(c);
    if (held) {
        if (hit != c[0xd7]) FN(VT(c, 0x1c), void, u8 *, int, int)(c, hit, 0);
        return;
    }
    vbook_held = 0;                                          /* released */
    if (c[0xd7]) {
        FN(VT(c, 0x1c), void, u8 *, int, int)(c, 0, 0);
        FN(VT(c, 0x24), void, u8 *)(c);
        vbook_ok = 1;
    }
}

/* The storage screen. BsMenuMyDesignKeep (menu 0x5d, profile 0x224; at Able Sisters) shows the pocket designs
   beside ChangeStockMyDesign's pages of 4. All its design data comes from FUN_001df40c() = S (the shop's design
   data, *0x982068 when the byte *0x982064 is set; 0 in town): occupancy bit i (+4 when odd) of
   S[0x25f84 + (list*6+page)/2] set = filled, design S + 4 + ((list*6+page)*4 + i) * 0x870 (FUN_0076ef60 /
   FUN_0076ef28), 72 designs. c_able_data (FUN_001df40c, guarded cave) returns our own buffer of that shape while
   our storage screen is open, so the shop's data is never touched. */
#define VSTORE_SIZE  0x26000                                 /* > 0x25f84 + 9 occupancy bytes */
static u8 vstore[VSTORE_SIZE] __attribute__((aligned(8)));
static int qr_mode, qr_on;                                   /* a QR menu: 1 scan, 2 make, to open / open */
static u32 qr_slot;
#define MENU_OPEN    (*(volatile u32 *)0x98c500)             /* the current menu process */
#define menu_free    FN(0x6d1d40, int, void)                 /* no menu open and no request pending */
#define menu_request FN(0x6d1ffc, int, int, int)             /* (menu id, arg) -> 0 refused */

u32 c_able_data(void) {
    if (vstore_on) return (u32)vstore;
    return *(volatile u8 *)0x982064 ? *(volatile u32 *)0x982068 : 0;
}
u32 c_able_data_w(void) {                                    /* FUN_001df368: the same, for writing (the stores go
                                                                through it: FUN_006cce5c; also locked by *0x98207d) */
    if (vstore_on) return (u32)vstore;
    return (*(volatile signed char *)0x982064 & ~*(volatile signed char *)0x98207d) ? *(volatile u32 *)0x982068 : 0;
}

static int tab_locked; static u32 tab_keep[2];             /* the tab bar's two button managers, locked meanwhile */
static void tab_lock(int on) {                               /* +0x568 / +0x6ec bit 8 (as the item giver's opening):
                                                                no touch, so no click sounds */
    u8 *mgr = *(u8 **)0x94fd3c, *tab = mgr ? *(u8 **)(mgr + 0x1e0) : 0;
    if (!tab) { tab_locked = 0; return; }
    if (on) {
        if (!tab_locked) { tab_keep[0] = *(u32 *)(tab + 0x568) & 8; tab_keep[1] = *(u32 *)(tab + 0x6ec) & 8; tab_locked = 1; }
        *(u32 *)(tab + 0x568) |= 8; *(u32 *)(tab + 0x6ec) |= 8;
    } else if (tab_locked) {
        *(u32 *)(tab + 0x568) = (*(u32 *)(tab + 0x568) & ~8) | tab_keep[0];
        *(u32 *)(tab + 0x6ec) = (*(u32 *)(tab + 0x6ec) & ~8) | tab_keep[1];
        tab_locked = 0;
    }
}

/* The QR menus, opened as the book opens the storage screen: the same close, wait and reopen, but they read the shop's
   design data as it is (vstore_on stays off). The wrappers are the ones the sewing machine calls (ModuleShop +0x299c /
   +0x2ad8) with the design's record index, *0x94fda0. */
void design_qr(int mode, u32 slot) {
    *(volatile u32 *)0x94fda0 = slot;
    qr_slot = slot;
    qr_mode = mode;
    *(volatile u32 *)0x94fd58 |= 0x20;
    vstore_pending = 1;
}

/* ---- the pages on the design picker (the user's report, 2026-11-11: at Cyrus, only the page last open,
   with no buttons to change the page). The picker an NPC opens (BsMenuMyDesignSelect, menus 0x4e-0x5c,
   vtable 0x8f444c; Cyrus's is 0x50) is built like the pattern screen: the same layout file (so our N_vpage with its
   arrows and counter is in it, hidden), the layout at +0x310 and the ten icons at +0x6bc, of the same class (checked
   on the running game). So the page control is shown there too and a flip is the pattern screen's: dpage_go, the
   counter, the icons. Polled (no hook of the picker): the open menu's node (MENU_OPEN) is the screen + 0x14.
   Only while the picker browses (its state function +0xa8 = 0x319a6c), by a touch on an arrow (N_vpage's place on
   screen +-DS_X, from the pane's own matrix) or L / R. */
#define DS_X 20                                             /* the arrows: this far either side of the centre */
static u8 *ds_screen, *ds_page;
static int ds_hit(int next) {
    const u8 *t = (const u8 *)TOUCH;
    int x = *(const s16 *)(t + 0xa) - 160 - (int)*(float *)(ds_page + 0x8c) + (next ? -DS_X : DS_X);
    int y = 120 - (int)*(float *)(ds_page + 0x9c) - *(const s16 *)(t + 0xc);
    return x > -18 && x < 18 && y > -22 && y < 22;
}
static void dsel_tick(void) {
    u8 *n = (u8 *)MENU_OPEN, *screen = n ? n - 0x14 : 0;
    if (!screen || *(u32 *)screen != 0x8f444c) { ds_screen = 0; return; }
    /* Nothing before the picker browses: the menu's node is there from the moment the screen object is made, with
       its layout not built yet (the first build looked a pane up right then: a call through a null pointer, the
       user's crash on opening the picker, 2026-11-11; in the crashed game the state function was still 0). */
    if (*(u32 *)(screen + 0xa8) != 0x319a6c) return;
    if (screen != ds_screen) {                               /* its first browsing frame */
        ds_screen = screen;
        ds_page = find_pane(screen + 0x310, "N_vpage");
        if (ds_page) ds_page[0xb7] |= 1;
        /* This screen has Quit and Confirm along the bottom, 78 pixels apart (the user's screenshot: at the pattern
           screen's +-46 the arrows sat half under them). So here: close together in that gap, and no page number
           (the user: it would take the room the arrows need). The panes are this screen's own copy of the layout. */
        static const char *const nm[5] = { "P_vprv", "P_vprv_s", "P_vnxt", "P_vnxt_s", "T_vpage" };
        for (int k = 0; k < 5; k++) {
            u8 *p = find_pane(screen + 0x310, nm[k]);
            if (!p) continue;
            if (k == 4) p[0xb7] &= ~1;
            else *(float *)(p + 0x28) = (float)((k < 2 ? -DS_X : DS_X) + (k & 1));
        }
    }
    if (!ds_page) return;
    int d = FN(0x521d3c, int, u32)(0x4000) - FN(0x521d3c, int, u32)(0x2000);   /* R / L pressed */
    if (TOUCH[0] && TOUCH[1]) d = ds_hit(1) - ds_hit(0);
    if (!d) return;
    FN(0x58d3b4, void, u32, float)(0x100040f, 0.0f);
    dpage_go((dpage + d + 13) % 13);
    dpage_icons(screen);
}

void design_tick(void) {                                     /* every frame (main.c) */
    dpage_tick();
    dsel_tick();
    tab_lock(vstore_pending || vstore_on || vstore_back || qr_on);
    if (vstore_back) {                                       /* back to the pattern screen (the tab bar still has it
                                                                as its menu: Close left the game "thinking") */
        if (menu_free() && menu_request(1, 1)) {
            vstore_back = 0; vstore_back_seen = 1;
            FN(0x694918, void, u32, int)(*(volatile u32 *)0x94f708, dsn_bg_kind);   /* BsMenuBg: the kind the
                       pattern screen had (the storage screen sets its plaid, kind 1, then 0 / 0xd; 10 = a room
                       default, not the pencils) */
        }
        return;
    }
    if (vstore_pending) {
        if (!menu_free()) return;
        int ok = qr_mode == 1 ? FN(0x6d2a00, int, u32)(qr_slot) : qr_mode == 2 ? FN(0x6d2f94, int, u32)(qr_slot) : menu_request(0x5d, 0);   /* scan 0x81, make 0x80 */
        if (ok) { vstore_pending = 0; vstore_on = !qr_mode; qr_on = qr_mode != 0; vstore_seen = 0; }
        return;
    }
    if (!vstore_on && !qr_on) return;
    if (MENU_OPEN) vstore_seen = 1;
    else if (vstore_seen && *(volatile u8 *)(MENU_REQ + 2) == 1) { vstore_on = qr_on = qr_mode = 0; vstore_back = 1; }   /* ours has closed */
}

int design_busy(void) { return vstore_pending || vstore_on || vstore_back || qr_on; }   /* main.c: tabs refused meanwhile */

/* Saved in data:/vins_designs.dat beside the save: the whole storage block as the screen keeps it (designs at
   +4, slot k = (list*6+page)*4+i at +4 + k*0x870; occupancy bit k&7 of byte +0x25f84 + (k>>3)), with our magic
   in its first word (the shop data's checksum, which the screen does not use), in one write from offset 0 like
   the other .dat files. Written whenever the game commits its save (items.c write_ours), read after the save
   loads; no file = empty storage. Shared by the town's players. */
#define VS_PATH      "/vins_designs.dat"
#define VS_MAGIC     0x4e534456                              /* "VDSN" */
#define VS_BYTES     (0x25f84 + 12)
#define save_write   FN(0x1b8e44, int, const char *, int, const void *, u32, int)
#define save_read    FN(0x1b8b74, int, const char *, int, void *, u32)

void dpage_save(void); void dpage_load(void); void sell_save(void); void sell_load(void);
void cave_save(void); void cave_load(void); void stones_save(void); void stones_load(void);
void buy_save(void); void buy_load(void);
void dsn_save(void) {
    *(u32 *)vstore = VS_MAGIC;
    save_write(VS_PATH, 0, vstore, VS_BYTES, 0);
    dpage_save();
    sell_save();
    cave_save();
    stones_save();
    buy_save();
}
void dsn_load(void) {
    if (save_read(VS_PATH, 0, vstore, VS_BYTES) != 1 || *(u32 *)vstore != VS_MAGIC)
        for (int i = 0; i < 12; i++) vstore[0x25f84 + i] = 0;      /* none: empty storage */
    dpage_load();
    sell_load();
    cave_load();
    stones_load();
    buy_load();
}
