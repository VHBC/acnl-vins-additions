/* The mod's own bottom-screen menu box (romfs Layout/Vins/vmenu.arc, tools/build_vmenu.py): a tall choice bubble
   with a title row and 9 rows, the pointing-hand cursor and a scroll line; pages of rows (vui.h), B goes back.
   Hosted by BsMenuBg (the checkered bottom background, in every room with the tab bar): its create builds ours, its
   execute runs ours, its draw draws ours above the menus and dialogs, its teardown and destructor free ours.
   Research: work/findings/custom_ui.md */
#include "game.h"
#include "vui.h"
#include "vmenu_layout.h"                      /* ROWS, BOX_TOP, ROW_Y0, ... (tools/build_vmenu.py) */

#define SCRL_TOP   (BOX_TOP + SCRL_Y - SCRL_CAP)  /* the scroll line's top, under its cap */
#define PRIORITY   0xb0                        /* draw order: menus 0x80-0x9f, dialogs 0xa0-0xa3 */
#define ARC        "Layout/Vins/vmenu.arc"
#define LYT        "slct_win.bclyt"            /* (the archive keeps the bubble's file names) */

#define arc_ctor   FN(0x1207d8, void *, void *)
#define arc_dtor   FN(0x567ef0, void *, void *)
#define lyt_ctor   FN(0x125e3c, void *, void *)
#define lyt_dtor   FN(0x5bf744, void *, void *)
#define arc_load   FN(0x567e24, int, void *, const char *)          /* 0 until loaded */
#define lyt_build  FN(0x569184, int, void *, const char *, void *, int)
#define lyt_calc   FN(0x568c10, void, void *)                       /* animate + matrices, per frame */
#define lyt_draw   FN(0x569e6c, void, void *, void *, int)          /* register for a screen (1 = bottom) */
#define renderer   FN(0x1323bc, void *, void)
#define lyt_release FN(0x1323b4, void, void *, int)
#define pane_find  FN(0x56878c, u8 *, void *, const char *)
#define text_find  FN(0x568a80, u8 *, void *, const char *)
#define pane_move  FN(0x4b71c8, void, void *, float *)              /* SetTranslate */
#define TOUCH      ((u8 *)0xad56e0)
#define FONTS      (*(void **)0x9529bc)                              /* the game's font manager */
#define font_name  FN(0x7480d0, u8 *, void *, int)                  /* -> a string object (+4 the name) */
#define font_get   FN(0x52e6c8, void *, void *, int)
#define font_add   FN(0x4b4c6c, void *, void *, const char *, void *)   /* (archive + 0xc, name, font) */

static u8 arc[0x248] __attribute__((aligned(8)));
static u8 lyt[0x14c] __attribute__((aligned(8)));
enum { V_NONE, V_LOADING, V_READY, V_FAILED };
static int state, load_timer, built;
static u8 *host;
static u8 *t_row[ROWS], *s_row[ROWS], *n_row[ROWS], *n_cur, *p_knob, *n_scrl, *t_title, *s_title;
static u8 *v_row[ROWS], *n_title, *n_tab[TABS], *t_tab[TABS];

/* ---- the pages shown ---------------------------------------------------------------------------------- */
#define DEPTH 8
static struct { const vui_page_t *page; int sel, top, tab; } stack[DEPTH];
static int depth;                                 /* stack[depth - 1] is shown */
static int count, sel, top, open_, dirty, dragging, status_t;
static u16 sbuf[ROWS][64], vbuf[ROWS][32], tbuf[64], status_buf[64];
/* the page whose rows are shown: the stacked page, or its current tab */
static const vui_page_t *cur(void) {
    if (!depth) return 0;
    const vui_page_t *p = stack[depth - 1].page;
    return p->ntabs ? p->tabs[stack[depth - 1].tab] : p;
}
static int row_on(const vui_page_t *p, int i) { return !p->enabled || p->enabled(i); }

void vui_put(u16 *out, int cap, const char *s) { int n = 0; for (; s && s[n] && n < cap - 1; n++) out[n] = (u8)s[n]; out[n] = 0; }
void vui_cat(u16 *out, int cap, const char *s) {
    int n = 0; while (n < cap - 1 && out[n]) n++;
    for (; s && *s && n < cap - 1; s++) out[n++] = (u8)*s;
    out[n] = 0;
}
void vui_cat_n(u16 *out, int cap, int x) {
    char b[12], o[13]; int i = 0, k = 0;
    if (x < 0) { o[k++] = '-'; x = -x; }
    do { b[i++] = (char)('0' + x % 10); x /= 10; } while (x && i < 10);
    while (i) o[k++] = b[--i];
    o[k] = 0;
    vui_cat(out, cap, o);
}

/* ---- keys -----------------------------------------------------------------------------------------------
   The sead controller (*0x9752d4; the active one's +4 pressed, +0xc repeat), sead's bits. (BsMenuMgr's own key words
   +0x48 / +0x50 use another layout: Up 0x400, Down 0x800; seen in game.) */
enum { K_A = 1, K_B = 2, K_L = 0x2000, K_R = 0x4000, K_UP = 0x10000, K_DOWN = 0x20000, K_LEFT = 0x40000, K_RIGHT = 0x80000 };
static u8 *pad(void) {
    u8 *m = *(u8 **)0x9752d4;
    if (!m || !*(u32 *)(m + 0xd0) || !*(u8 **)(m + 0xd8)) return 0;
    return **(u8 ***)(m + 0xd8);
}
static void keys(u32 *pressed, u32 *repeat) {
    u8 *p = pad();
    u32 t = p ? *(u32 *)(p + 4) : 0;
    *pressed = t; *repeat = t | (p ? *(u32 *)(p + 0xc) : 0);
}

static void set_text(u8 *tb, const u16 *s) {
    if (!tb) return;
    (*(void (**)(void *, const u16 *, int))(*(u32 *)tb + 0x78))(tb, s, 0);   /* TextBox::SetString */
}
static void visible(u8 *p, int on) { if (p) p[0xb7] = (p[0xb7] & ~1) | (on ? 1 : 0); }
static void move_x(u8 *p, float x) {
    if (!p) return;
    float v[3] = { x, *(float *)(p + 0x2c), *(float *)(p + 0x30) };
    pane_move(p, v);
}
static void move_y(u8 *p, float y) {
    if (!p) return;
    float v[3] = { *(float *)(p + 0x28), y, *(float *)(p + 0x30) };
    pane_move(p, v);
}

/* The debug menu's look (kiss.c bubble_tint, colour 4): green frame and underlines on a dark green fill. Each pane
   has its own material object (the layout builds one per pane), colours at +0x10: black RGBA, white RGBA. */
static void mat_set(u8 *m, const u8 *c) { if (m) for (int i = 0; i < 8; i++) m[0x10 + i] = c[i]; }
static void tint(const char *name, const u8 *c) {
    u8 *p = pane_find(lyt, name);
    if (!p) return;
    if (*(u32 *)p == 0x901c70) mat_set(*(u8 **)(p + 0x13c), c);                 /* Picture */
    else if (*(u32 *)p == 0x901be8) {                                           /* Window: its frames */
        u8 *f = *(u8 **)(p + 0x160);
        for (int i = 0; f && i < p[0x168]; i++) mat_set(*(u8 **)(f + 8 * i + 4), c);
    }
}
static const u8 C_FILL[8] = { 0, 5, 0, 0, 0, 25, 5, 255 }, C_FRAME[8] = { 195, 255, 180, 0, 50, 220, 85, 255 },
                C_SHADOW[8] = { 150, 210, 150, 0, 150, 210, 150, 255 }, C_LINE[8] = { 0, 0, 0, 0, 50, 220, 85, 255 },
                /* the scroll line light against the dark fill, its knob the cursor's orange */
                C_TRACK[8] = { 120, 200, 130, 0, 205, 255, 200, 255 }, C_KNOB[8] = { 230, 90, 0, 0, 255, 200, 40, 255 };
static void apply_tint(void) {
    char nm[12] = "P_line_00";
    tint("P_fill", C_FILL); tint("W_vbox", C_FRAME); tint("W_vbox_sh", C_SHADOW);
    tint("N_scrl", C_TRACK); tint("P_track", C_TRACK); tint("P_knob", C_KNOB);
    for (int r = 0; r < ROWS; r++) { nm[7] = '0' + r / 10; nm[8] = '0' + r % 10; tint(nm, C_LINE); }
}
/* the text's vertex colours (TextBox +0xd8 top RGBA, +0xdc bottom; SetVtxColorElement): white, the stock choice's
   orange for the row under the cursor, grey for a row that can't be chosen */
static void colour8(u8 *tb, const u8 *c) { if (tb) for (int i = 0; i < 8; i++) tb[0xd8 + i] = c[i]; }
static const u8 TITLE_C[8] = { 160, 255, 160, 255, 90, 225, 110, 255 }, STATUS_C[8] = { 255, 190, 0, 255, 255, 120, 0, 255 },
                WHITE_C[8] = { 255, 255, 255, 255, 255, 255, 255, 255 }, GREY_C[8] = { 140, 150, 140, 255, 110, 120, 110, 255 },
                TAB_C[8] = { 120, 190, 120, 255, 80, 150, 90, 255 };
static void page_title(const vui_page_t *p, u16 *o) {
    o[0] = 0;
    if (p && p->title_fn) p->title_fn(o, 64);
    else if (p) vui_put(o, 64, p->title);
}
static void show_title(void) {                     /* the page's title (or its tabs), or a status line for a moment */
    const vui_page_t *p = depth ? stack[depth - 1].page : 0;
    int tabs = p && p->ntabs && !status_t;
    visible(n_title, !tabs);
    for (int k = 0; k < TABS; k++) {
        visible(n_tab[k], tabs && k < p->ntabs);
        if (!tabs || k >= p->ntabs) continue;
        move_x(n_tab[k], ((float)k - (float)(p->ntabs - 1) / 2) * TAB_W);   /* centred, however many */
        static u16 nb[TABS][32];
        u16 full[64]; page_title(p->tabs[k], full);
        int n = 0; for (; full[n] && n < 31; n++) nb[k][n] = full[n];
        nb[k][n] = 0;
        colour8(t_tab[k], k == stack[depth - 1].tab ? STATUS_C : TAB_C);
        set_text(t_tab[k], nb[k]);
    }
    if (tabs) return;
    if (status_t) { colour8(t_title, STATUS_C); set_text(t_title, status_buf); set_text(s_title, status_buf); return; }
    page_title(p, tbuf);
    colour8(t_title, TITLE_C); set_text(t_title, tbuf); set_text(s_title, tbuf);
}
static void refresh(void) {
    const vui_page_t *p = cur();
    count = p ? p->count() : 0;
    if (sel >= count) sel = count ? count - 1 : 0;
    if (top > sel) top = sel;
    if (count <= ROWS) top = 0;
    else if (top > count - ROWS) top = count - ROWS;
    if (sel >= top + ROWS) top = sel - ROWS + 1;
    show_title();
    for (int r = 0; r < ROWS; r++) {
        int i = top + r, on = i < count && row_on(p, i);
        const u8 *c = !on ? GREY_C : i == sel ? STATUS_C : WHITE_C;   /* greyed, under the cursor, plain */
        colour8(t_row[r], c); colour8(v_row[r], c);
        sbuf[r][0] = 0; vbuf[r][0] = 0;
        if (i < count) p->label(i, sbuf[r], 64);
        if (i < count && p->value) {
            p->value(i, vbuf[r], 32);
            if (p->adjust && on && i == sel) {                   /* a value Left / Right changes: < x > */
                u16 t[32]; int n = 0;
                t[n++] = '<'; t[n++] = ' ';
                for (int k = 0; vbuf[r][k] && n < 28; k++) t[n++] = vbuf[r][k];
                t[n++] = ' '; t[n++] = '>'; t[n] = 0;
                for (int k = 0; k <= n; k++) vbuf[r][k] = t[k];
            }
        }
        set_text(t_row[r], sbuf[r]); set_text(s_row[r], sbuf[r]);
        set_text(v_row[r], vbuf[r]);
        visible(v_row[r], vbuf[r][0] != 0);                      /* (not drawn when empty) */
        visible(n_row[r], i < count);
    }
    visible(n_cur, count > 0);
    move_y(n_cur, ROW_Y0 + ROW_DY * (sel - top));
    visible(n_scrl, count > ROWS);
    if (count > ROWS) move_y(p_knob, -SCRL_CAP - KNOB / 2 - (TRACK - KNOB) * (float)top / (float)(count - ROWS));
    dirty = 0;
}

/* Text panes find their fonts (the layout's fnl1: Garden_msg_size16, Garden_ruby) through the archive object; the
   game's menus register the two global fonts on theirs before building (0x1fb83c). Without a font a text pane
   takes no string. */
static void add_fonts_to(u8 *a) {
    void *fm = FONTS;
    if (!fm) return;
    for (int n = 0; n < 2; n++) {
        u8 *o = font_name(fm, n);
        if (!o) continue;
        (*(void (**)(void *))(*(u32 *)o + 8))(o);
        font_add(a + 0xc, *(const char **)(o + 4), font_get(fm, n));
    }
}
static void add_fonts(void) { add_fonts_to(arc); }

static void setup_panes(void) {
    char nm[12] = "T_row_00";
    for (int r = 0; r < ROWS; r++) {
        nm[6] = '0' + r / 10; nm[7] = '0' + r % 10;
        nm[0] = 'T'; nm[1] = '_'; t_row[r] = text_find(lyt, nm);
        nm[0] = 'S'; s_row[r] = text_find(lyt, nm);
        nm[0] = 'N'; n_row[r] = pane_find(lyt, nm);
        char vn[12] = "V_row_00", vs[12] = "VS_row_00";
        vn[6] = vs[7] = nm[6]; vn[7] = vs[8] = nm[7];
        (void)vs; v_row[r] = text_find(lyt, vn);
        u8 *tbs[3] = { t_row[r], s_row[r], v_row[r] };
        for (int k = 0; k < 3; k++)                                            /* string buffers */
            if (tbs[k]) (*(void (**)(void *, int, int))(*(u32 *)tbs[k] + 0x70))(tbs[k], k < 2 ? 64 : 32, 0);   /* values: 32 */
    }
    char tn[8] = "T_tab_0";
    for (int k = 0; k < TABS; k++) {
        tn[6] = '0' + k;
        tn[0] = 'T'; t_tab[k] = text_find(lyt, tn);
        tn[0] = 'N'; n_tab[k] = pane_find(lyt, tn);
        if (t_tab[k]) (*(void (**)(void *, int, int))(*(u32 *)t_tab[k] + 0x70))(t_tab[k], 32, 0);
    }
    n_title = pane_find(lyt, "N_title");
    n_cur = pane_find(lyt, "N_cur"); p_knob = pane_find(lyt, "P_knob"); n_scrl = pane_find(lyt, "N_scrl");
    t_title = text_find(lyt, "T_title"); s_title = text_find(lyt, "S_title");
    for (int k = 0; k < 2; k++) {
        u8 *tb = k ? s_title : t_title;
        if (tb) (*(void (**)(void *, int, int))(*(u32 *)tb + 0x70))(tb, 64, 0);
    }
    apply_tint();
}

/* ---- the host's steps ------------------------------------------------------------------------------- */
/* The layout's GPU command list (the 4th argument of the build) comes from a pool every layout shares. 0x4000 overflowed
   once the box had value columns (the item list crashed); 0x10000 left too little for others (the pockets' ltr_icon
   failed to build: a crash); so did 0x6000. Building it on open and freeing it on close froze the game, so it is built
   once, small: the value columns and tabs have no shadows and are hidden on pages without them (the text drawn is
   what fills the list). */
#define CMD_SIZE 0x4800
static int build_layout(void) {
    if (built) return 1;
    lyt_ctor(lyt);
    *(void **)(lyt + 0xec) = arc;                                          /* the layout's archive */
    if (!lyt_build(lyt, LYT, 0, CMD_SIZE)) { lyt_dtor(lyt); return 0; }
    built = 1; lyt[0xc] = PRIORITY;
    setup_panes(); dirty = 1;
    return 1;
}
static void drop_layout(void) {
    if (!built) return;
    lyt_release(lyt, 0); lyt_dtor(lyt);
    built = 0;
}
static void vui_free(void) {
    if (state == V_NONE) return;
    open_ = 0;
    drop_layout(); arc_dtor(arc);
    state = V_NONE; host = 0;
}
static void vui_init(u8 *bg) {
    vui_free();
    arc_ctor(arc);
    state = V_LOADING; load_timer = 0; host = bg;
}
static void back(void) {                                    /* B: the page before, or close at the first */
    const vui_page_t *p = depth ? stack[depth - 1].page : 0, *c = cur();
    if (c && c != p && c->leave) c->leave();
    if (p && p->leave) p->leave();
    if (depth > 1) { depth--; sel = stack[depth - 1].sel; top = stack[depth - 1].top; dirty = 1; }
    else { depth = 0; open_ = 0; }
}
static void choose(void) {
    const vui_page_t *p = cur();
    int d = depth;
    if (!row_on(p, sel)) return;                            /* greyed out */
    stack[depth - 1].sel = sel; stack[depth - 1].top = top;
    int r = p->choose ? p->choose(sel) : VUI_STAY;
    if (r == VUI_CLOSE) { depth = 0; open_ = 0; return; }
    if (r == VUI_BACK && depth == d) back();
    dirty = 1;
}
static void set_tab(int k) {
    if (k == stack[depth - 1].tab) return;
    stack[depth - 1].tab = k; sel = 0; top = 0; dirty = 1;
}
static void vui_exec(void) {
    if (state == V_LOADING) {
        if (arc_load(arc, ARC)) { add_fonts(); state = build_layout() ? V_READY : V_FAILED; }
        else if (++load_timer > 600) state = V_FAILED;                          /* no such file */
        return;
    }
    if (state != V_READY || !open_) return;
    u32 trig, rep;
    keys(&trig, &rep);
    int old_sel = sel, old_top = top;
    if (rep & K_DOWN) sel = sel + 1 < count ? sel + 1 : 0;
    if (rep & K_UP) sel = sel > 0 ? sel - 1 : count - 1;
    const vui_page_t *cp = cur();
    int lr = (rep & K_RIGHT) ? 1 : (rep & K_LEFT) ? -1 : 0;
    if (lr && count > 0 && cp->adjust && row_on(cp, sel)) {   /* a value: change it */
        if (cp->adjust(sel, lr)) dirty = 1;
    } else if (lr > 0) { sel += ROWS; if (sel >= count) sel = count - 1; }   /* else a page */
    else if (lr < 0) { sel -= ROWS; if (sel < 0) sel = 0; }
    const vui_page_t *sp = stack[depth - 1].page;
    int tabd = (trig & K_R) ? 1 : (trig & K_L) ? -1 : 0;
    if (tabd && sp->ntabs > 1) set_tab((stack[depth - 1].tab + tabd + sp->ntabs) % sp->ntabs);
    u8 *t = TOUCH;
    int sx = 160 + (int)(BOX_W / 2) - 30;                   /* the scroll column (right edge of the box) */
    if (!t[0]) dragging = 0;
    else if (t[1] && *(s16 *)(t + 0xa) >= sx && count > ROWS) dragging = 1;   /* a touch that began on it */
    if (dragging) {                                         /* scroll with it wherever it goes, until let go */
        int y = *(s16 *)(t + 0xc) - (int)(120.0f - SCRL_TOP + KNOB / 2);   /* the knob's centre's range on screen */
        int span = (int)(TRACK - KNOB);
        int nt = y < 0 ? 0 : (y * (count - ROWS) + span / 2) / span;
        top = nt < 0 ? 0 : nt > count - ROWS ? count - ROWS : nt;
        if (sel < top) sel = top;
        if (sel >= top + ROWS) sel = top + ROWS - 1;
    } else if (t[0] && t[1] && sp->ntabs && *(s16 *)(t + 0xc) < (int)(120.0f - BOX_TOP - ROW_Y0) - 10) {   /* a tab */
        int x = *(s16 *)(t + 0xa) - 160 + (int)(TAB_W * sp->ntabs / 2);    /* (the tabs are centred) */
        int k = x >= 0 ? x / (int)TAB_W : -1;
        if (k >= 0 && k < sp->ntabs) set_tab(k);
    } else if (t[0] && t[1]) {                              /* a tap on a row: the cursor there; again: choose it */
        int x = *(s16 *)(t + 0xa), y = *(s16 *)(t + 0xc);
        int y0 = (int)(120.0f - BOX_TOP - ROW_Y0) - 10;     /* the first row's top edge on screen; rows 20 apart */
        int r = y >= y0 ? (y - y0) / 20 : -1;
        int vx = 160 + (int)VAL_RIGHT - (int)VAL_W / 2;     /* the value column's middle */
        if (x > 160 - (int)(BOX_W / 2) && x < sx && r >= 0 && r < ROWS && top + r < count) {
            if (sel == top + r && cp->adjust && cp->value && x > vx - 50 && row_on(cp, sel)) {   /* on its value: */
                if (cp->adjust(sel, x < vx ? -1 : 1)) dirty = 1;                 /* the left half less, the right more */
            } else if (sel == top + r) { choose(); return; }
            else sel = top + r;
        }
    }
    if (count > 0) {
        if (sel < top) top = sel;
        if (sel >= top + ROWS) top = sel - ROWS + 1;
    }
    if ((trig & K_A) && count > 0) { choose(); return; }
    if (trig & K_B) { back(); return; }
    if (status_t && --status_t == 0) show_title();
    if (dirty || sel != old_sel || top != old_top) refresh();
    lyt_calc(lyt);
}
static void vui_draw(void) {
    if (state == V_READY && open_ && built) lyt_draw(renderer(), lyt, 1);
}

/* Leif's planter screen (romfs Layout/Vins/vpot.arc, tools/build_vpot.py; blob/potting.c runs it): two layouts of an archive loaded
   for the occasion, bottom screen and top, built, run and drawn here beside the box. */
#define POT_ARC  "Layout/Vins/vpot.arc"
#define SELL_ARC "Layout/Vins/vsell.arc"
static const char *const pot_file[2] = { "m_design_scrn.bclyt", "m_design_icon.bclyt" };
static const char *const sell_file[1] = { "m_design_scrn.bclyt" };
static const char *parc_path;
static const char *const *parc_files;
static int parc_count;
static u8 parc[0x248] __attribute__((aligned(8)));
static u8 plyt[2][0x14c] __attribute__((aligned(8)));
static int pstate, ptimer, pbuilt, pshow;                    /* 0 none, 1 loading, 2 ready, 3 failed */
void pot_ui_stop(void) {
    pshow = 0;
    for (int i = 0; i < pbuilt; i++) { lyt_release(plyt[i], 0); lyt_dtor(plyt[i]); }
    pbuilt = 0;
    if (pstate) arc_dtor(parc);
    pstate = 0;
}
static int ui_start(const char *path, const char *const *files, int count) {
    if (!pstate) { parc_path = path; parc_files = files; parc_count = count; arc_ctor(parc); pstate = 1; ptimer = 0; }
    return pstate;
}
int pot_ui_start(void) { return ui_start(POT_ARC, pot_file, 2); }    /* -> 2 ready, 3 failed, else still loading */
int sell_ui_start(void) { return ui_start(SELL_ARC, sell_file, 1); }
void pot_ui_show(int on) { pshow = on; }
u8 *pot_ui_pane(const char *name) { return pbuilt ? pane_find(plyt[0], name) : 0; }
u8 *pot_ui_text(const char *name) { return pbuilt ? text_find(plyt[0], name) : 0; }
void pot_ui_say(u8 *tb, const u16 *s) { set_text(tb, s); }
void pot_ui_move(u8 *p, float x, float y) {
    if (!p) return;
    float v[3] = { x, y, 0.0f };
    pane_move(p, v);
}
static void pot_ui_exec(void) {
    if (pstate == 1) {
        if (arc_load(parc, parc_path)) {
            add_fonts_to(parc);
            pstate = 2;
            for (int i = 0; i < parc_count; i++) {
                lyt_ctor(plyt[i]);
                *(void **)(plyt[i] + 0xec) = parc;
                if (!lyt_build(plyt[i], parc_files[i], 0, 0x3000)) { lyt_dtor(plyt[i]); pstate = 3; break; }
                plyt[i][0xc] = PRIORITY;
                pbuilt = i + 1;
            }
        } else if (++ptimer > 600) pstate = 3;               /* no such file */
        return;
    }
    if (pstate == 2 && (pshow & 1)) { lyt_calc(plyt[0]); lyt_calc(plyt[1]); }
    if (pstate == 2 && (pshow & 2)) lyt_calc(plyt[0]);
}
static void pot_ui_draw(void) {
    if (pstate == 2 && (pshow & 1)) { lyt_draw(renderer(), plyt[0], 1); lyt_draw(renderer(), plyt[1], 0); }
    if (pstate == 2 && (pshow & 2)) lyt_draw(renderer(), plyt[0], 0);
}
void vui_keys(u32 *pressed, u32 *repeat) { keys(pressed, repeat); }

/* BsMenuBg (vtable 0x8f8904) slots, through the jump table */
int c_bg_create(u8 *bg) { int r = FN(0x694f0c, int, void *)(bg); if (r == 2) vui_init(bg); return r; }
int c_bg_exec(u8 *bg)   { if (bg == host) { vui_exec(); pot_ui_exec(); } return FN(0x69511c, int, void *)(bg); }
int c_bg_draw(u8 *bg)   { int r = FN(0x694eb0, int, void *)(bg); if (bg == host) { vui_draw(); pot_ui_draw(); } return r; }
int c_bg_stop(u8 *bg)   { if (bg == host) { open_ = 0; drop_layout(); pot_ui_stop(); } return FN(0x6951d8, int, void *)(bg); }
void *c_bg_dtor(u8 *bg) { if (bg == host) { pot_ui_stop(); vui_free(); } return FN(0x6954b0, void *, void *)(bg); }
void *c_bg_ddtor(u8 *bg){ if (bg == host) { pot_ui_stop(); vui_free(); } return FN(0x69551c, void *, void *)(bg); }

/* ---- for the menus (main.c) ------------------------------------------------------------------------- */
int vui_ready(void) { return state == V_READY; }
int vui_open_page(const vui_page_t *p, int start) {
    if (state != V_READY || !p || !build_layout()) return 0;
    depth = 0; status_t = 0;
    vui_push(p, start);
    open_ = 1; dragging = 0;
    return 1;
}
void vui_push(const vui_page_t *p, int start) {
    if (depth) { stack[depth - 1].sel = sel; stack[depth - 1].top = top; }
    if (depth >= DEPTH) depth = DEPTH - 1;
    stack[depth].page = p; stack[depth].sel = start; stack[depth].top = 0; stack[depth].tab = 0; depth++;
    sel = start < 0 ? 0 : start; top = sel >= ROWS ? sel - ROWS + 1 : 0;
    dirty = 1;
}
void vui_status(const char *s) { vui_put(status_buf, 64, s); status_t = 75; dirty = 1; }
int vui_is_open(void) { return open_; }
int vui_row(void) { return sel; }
