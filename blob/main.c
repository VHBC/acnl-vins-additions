/* Vins Additions: compiled code. Reached from IPS hooks through the jump table in start.S. */
#include "game.h"
#include "custom_items.h"

/* Message labels in Script/Talk/SYS_Player.umsbt (tools/build_sysplayer.py); the game looks messages up by label. */
enum { MSG_MENU = 200, MSG_BELLS, MSG_BELLS_DONE, MSG_TAN_OFF, MSG_TAN_ON, MSG_WALLS_ON, MSG_WALLS_OFF,
       MSG_MORE, MSG_NOT_FOUND, MSG_WHERE, MSG_LOOKS, MSG_HAIR, MSG_HCOL, MSG_ECOL, MSG_TAN, MSG_FACE,
       MSG_MUSIC_OFF, MSG_MUSIC_ON, MSG_SPEED, MSG_SPEED_SET, MSG_INTERACT, MSG_NOTHING, MSG_SWITCHES,
       MSG_HANGOUT, MSG_HANG_LATE, MSG_HANG_NO, MSG_FR_LIST, MSG_FR_ONE, MSG_WALK_END, MSG_ANIMS,
       MSG_CUSTOM, MSG_VLIST, MSG_VWHO, MSG_VDONE, MSG_NO_CLOTHES };
/* Message indices in Script/Str/SYS_2D_UI.umsbt (tools/build_ui_text.py), shown by the catalog's own dialog. */
enum { UI_CAT_GOT = 584, UI_CAT_FULL = 585 };
enum { M_IDLE, M_REQ, M_WAIT, M_STATUS, M_GIVE, M_KBD, M_KBD_UP, M_RESULTS, M_LOOK_APPLY, M_HANG, M_ANIM, M_UI };   /* debug menu state */
#define DBG_NO_TAN  (1u << 0)                                /* tan stays as it is */
#define DBG_NOCLIP  (1u << 1)                                /* walk through walls */

struct vins_state {
    u32 frames;          /* gameplay ticks (proves the tick runs) */
    u32 flags;           /* DBG_* switches */
    s32 menu, shown, sel, timer, stopped;
    s32 target;          /* what the Debug tab's open path opens: 0x89 storage list, 0x7C catalog */
    s32 cat_search;      /* the catalog shows search results instead of everything */
    s32 grid_results;    /* the storage list shows search results instead of everything */
    u32 skb;             /* keyboard instance we still have to close */
    s32 found, found_cat;               /* search hits, and how many of them the catalog can show */
    s32 cat_wallet;      /* was the top-screen wallet already shown before the catalog opened */
    s32 look_attr, look_msg, face_dirty;   /* looks editor: attribute being changed, its window, face changed */
    s32 look_dir;        /* pending change (+1/-1), applied once the player is idle again; 0 = applied */
    s32 look_value;      /* pending absolute value (skin tone by name), or -1 */
} vins;

#define KBD_MAX 20
#define RES_MAX 990                     /* 99 pages of 10: the page label has two digits */
u16 kbd_buf[32];
u16 results[RES_MAX];

/* Catalog in debug mode: its list builder reads these bits instead of the save's "collected" bits. */
u8  vins_cat_open;                  /* read by cat_gate (start.S) */
u32 *cat_bits_ptr;                  /* read by cat_bits (start.S); 0 = stock */
u32 cat_all[0xBA];                  /* every item id 0x2000.. (one bit each) */
u32 cat_found[0xBA];                /* search results */

int move_noclip(void *actor, int mode);                     /* copy of 0x64f610 with collision off (noclip.S) */
void items_init(void);                                  /* items.c */
extern struct custom_kind_t custom_kind; const u16 *custom_name(int slot);
void sell_tick(void); void design_tick(void); int design_busy(void);               /* design.c */
void letter_tick(void);                                                           /* aichat.c */
void buy_tick(u8 *pl);                                                            /* buy.c */
void approach_tick(u8 *pl);                                                       /* kiss.c */
void ai_emote_tick(u8 *pl);                                                       /* aichat.c */
void l1_reset(void); void l1_pack(void); int village(void); void gyroid_tick(void); void wardrobe_tick(void);   /* layer1.c */
int looks_step(u8 *pl, int attr, int dir); int looks_busy(u8 *pl); int looks_reload(u8 *pl);   /* looks.c */
int looks_set(u8 *pl, int attr, int value); void speed_set(int mult_x2);
void bubble_tint(void); int talk_button_tick(u8 *pl); void kiss_tick(u8 *pl); void kiss_begin(u8 *npc, u8 *vil); void hold_release(void); void hold_handoff(void);   /* kiss.c */
extern u8 *interact_npc, *interact_vil; extern int interact_kiss;
int hangout_hour_ok(void); int hangout_check(u8 *npc, int their_place); int hangout_set(u8 *npc, u8 *vil, int kind); void hangout_talk(void);   /* kiss.c */
extern int walk_msg;                                         /* kiss.c: a walk ended, show MSG_WALK_END */
void lean_tick(u8 *pl);
#include "vui.h"                                             /* the mod's own menu box (vui.c) */
int vui_ready(void);
#define VUI_TARGET 0x1000                                    /* vins.target: the menu box */
#define WEAR_TARGET 0x1002                                   /* vins.target: "Wear this" picker (blob/wear.c) */
#define SELL_TARGET 0x1001                                   /* vins.target: the sell box's picker (blob/sellbox.c) */
static const vui_page_t PG_MAIN, PG_WHERE;                   /* the debug menu's pages (below) */
static const vui_page_t *ui_start;                           /* the page the box opens on */
enum { PEND_NONE, PEND_GIVE, PEND_ANIM };                    /* what to do once the box has closed */
static int pend, pend_target, pend_search;
void canim_init(void); void canim_play(u8 *model, int k); void canim_tick(u8 *pl);   /* anim.c */
extern int canim_count, canim_page, canim_shown; static int anim_pick;
void cvil_init(void); int cvil_replace(int i, int slot); int cvil_plan(int i); int cvil_camp(int i); extern int cvil_count;   /* villagers.c */
extern int cv_page, cv_shown, cv_pick, cv_result, who_page, who_count, who_more; extern u8 who_map[6];   /* friend.c */
extern int music_vol, debug_on;
void konami_tick(void);                                       /* looks.c */
extern u32 L1MAP[20][256];
extern int fr_page, fr_slot, fr_count; extern u8 fr_map[6]; u8 *fr_vil(int k); int fr_set(u8 *v, int x); int fr_get(u8 *v);   /* friend.c */

void blob_init(void) {
    u32 *p = (u32 *)&vins;
    for (unsigned i = 0; i < sizeof vins / 4; i++) p[i] = 0;
    vins.sel = -1;
    vins.look_value = -1;
    vins.target = 0x89;
    vins.flags = DBG_NO_TAN;                                /* no tanning by default: the skin tone is the player's choice */
    for (unsigned i = 0; i < 0xBA; i++) cat_all[i] = 0xFFFFFFFFu;
    for (int i = 0; i < 20 * 256; i++) ((u32 *)L1MAP)[i] = 0x7FFE;    /* empty layer-1 tiles */
    l1_reset();
    items_init();
    canim_init();                                           /* after items_init: it sets up the file heap */
    cvil_init();
}

/* ---- hooks ------------------------------------------------------------------------------------- */
void hook_tan(void *player, int days) {
    if (!(vins.flags & DBG_NO_TAN)) player_tan_daily(player, days);
}

int kiss_ghost(void *actor);                                  /* kiss.c: nothing pushes the kissing player */
int stones_hold(u8 *pl);                                      /* stones.c: on the stepping stones */
int sit_hold(u8 *pl);                                         /* kiss.c: sitting on the ground with a villager */
int hook_move(void *actor, int mode) {
    if (stones_hold(actor) || sit_hold(actor)) return player_move_stock(actor, 3);   /* mode 3: no gravity, collision or snap back */
    return ((vins.flags & DBG_NOCLIP) || kiss_ghost(actor)) ? move_noclip(actor, mode) : player_move_stock(actor, mode);
}

/* The player's message object reports the option picked in a choice window (all six, not just 0..3). */
void hook_choice(void *msg, void *opt, int sel) {
    if (vins.menu == M_WAIT) vins.sel = sel;
    choice_stock(msg, opt, sel);
}

/* Tab bar state 5 asks for the menu of the tab it is opening (the Debug tab asks for 0x89). The Debug menu
   picks what actually opens; either way MENU_FLAGS 8/0x10 are reported for the screen, which does not do it. */
int sell_request(void);                                      /* blob/sellbox.c */
int wear_request(void); int wear_has_tops(void); void wear_tick(u8 *pl);   /* wear.c */
int c_tab_req(int id, int arg) {
    if (id == 0x89 && vins.target == WEAR_TARGET) {
        int ok = wear_request();
        if (ok) U32(MENU_FLAGS) |= 0x18;                    /* wear.c clears them when the picker is gone */
        vins.target = 0x89;
        return ok;
    }
    if (id == 0x89 && vins.target == SELL_TARGET) {         /* first: it is not a debug screen */
        int ok = sell_request();
        if (ok) U32(MENU_FLAGS) |= 0x18;                    /* sell_done clears them: the tab bar's state 24 closes */
        vins.target = 0x89;
        return ok;
    }
    if (id == 0x89 && !debug_on) id = 7;                    /* no debug mode: the tab's stock "people here" list */
    if (id != 0x89) return menu_request(id, arg);
    int ok;
    if (vins.target == 0x61) {                              /* the keyboard, set up like the catalog's search */
        u8 *c = (u8 *)SKB_CFG;
        for (int i = 0; i < 32; i++) kbd_buf[i] = 0;
        skb_labels_default();
        U32(c + 4) = 1; c[0x11a] = 1; c[0x11b] = 1; c[0x11c] = 1;
        U32(c + 8) = 2; U32(c + 0x18) = 0; c[0x113] = 0; c[0x114] = 0;
        *(volatile u16 *)(c + 0x20) = KBD_MAX;
        U8(SKB_MODE) = 0xe;
        U32(SKB_INIT) = (u32)kbd_buf; U32(SKB_BUF) = (u32)kbd_buf;
        U8(SKB_OWNBUF) = 0;
        ok = menu_request(0x61, arg);
        if (ok) { U32(MENU_REQ + 0x50) = 0xFFFFFFFFu; vins.menu = M_KBD; vins.timer = 0; vins.skb = 0; }
    } else if (vins.target == 0x7C) {
        vins.cat_wallet = U8(0x950712);
        ok = catalog_open(0);
        if (ok) { vins_cat_open = 1; cat_bits_ptr = vins.cat_search ? cat_found : cat_all; }
    } else if (vins.target == VUI_TARGET) {                 /* the menu box (blob/vui.c): the tab bar has stopped the */
        ok = vui_open_page(ui_start ? ui_start : &PG_MAIN, 0);   /* player and taken the map and tabs down; it brings */
        ui_start = 0; pend = PEND_NONE;                     /* them back when MENU_FLAGS 8 goes (M_UI) */
        if (ok) vins.menu = M_UI;
    } else {
        ok = menu_request(0x89, arg);
        U8(DBG_STORAGE) = ok;
    }
    if (ok) U32(MENU_FLAGS) |= 0x18;
    vins.target = 0x89;
    return ok;
}

int c_cat_destroy(void *cat) {
    int r = catalog_destroy(cat);
    if (vins_cat_open) {
        /* In the shop, two top-screen layers the catalog turned on go away by themselves; in town they stay:
           the checkered menu background (its fade-out is cut short when the tab bar returns) and the wallet
           and clock panel (the T&T book leaves it for the shop to clear). Turn both off here. */
        u8 *bg = (u8 *)U32(0x94f708);                       /* BsMenuBg */
        if (bg) { bg[0x611] = 0; bg[0x612] = 0; }
        if (!vins.cat_wallet) FN(0x292ca8, int, void)();    /* hide the wallet panel */
        vins_cat_open = 0; cat_bits_ptr = 0; U32(MENU_FLAGS) &= ~0x18u;
    }
    return r;
}

/* Catalog "order": in the debug catalog the item goes straight into the pockets, free. */
void c_cat_order(u8 *cat) {
    if (!vins_cat_open) { cat_order_stock(cat); return; }
    u8 *dlg = (u8 *)CAT_DLG;
    dlg[0] = 0; U32(dlg + 0x10) = 0x57; U32(dlg + 0x24) = 0x1e4b20;      /* "OK!" button, file "SYS_2D_UI" */
    dlg[0x38] = 1; dlg[0x39] = 1; dlg[0x3a] = 0;
    void **list = *(void ***)(cat + 0x1fdc);
    int id = ((int (*)(void *))((u32 *)*list)[0x20 / 4])(list);         /* item under the cursor */
    u16 it[2];
    item_make(it, (u32)id & 0xffff);
    u8 *p = save_selected();
    int ok = id != -1 && p && save_block_ok(p + 0x55A6) && give_pockets(p + 0x6BD0, it, 0, 1);
    U32(dlg + 4) = ok ? UI_CAT_GOT : UI_CAT_FULL;
    if (!ok) dlg[1] = 1;
}

/* Storage list: in search-result mode the pages hold the results; otherwise the generated list (patch AD). */
#define GRID_PAGES_ASM 0x14e150        /* CAVE3 entries of patch AD */
#define GRID_GET_ASM   0x14e154
void c_grid_pages(u8 *cab) {
    FN(GRID_PAGES_ASM, void, void *)(cab);
    if (U8(DBG_STORAGE) && vins.grid_results) {
        int pages = (vins.found + 9) / 10;
        *(volatile u32 *)(cab + 0x1870) = pages ? pages : 1;
    }
}
void *c_grid_get(u8 *cab, int idx) {
    if (!U8(DBG_STORAGE) || !vins.grid_results) return FN(GRID_GET_ASM, void *, void *, int)(cab, idx);
    int slot = ((int (*)(void *, int))(((u32 *)*(u32 *)cab)[0x28 / 4]))(cab, idx);
    int tab = *(volatile s32 *)(cab + 0x185c);
    int page = *(volatile s32 *)(cab + 0x1860 + 4 * tab) - 1;
    int k = page * 10 + slot;
    u32 *scratch = (u32 *)(DBG_STORAGE + 4);
    scratch[slot] = (k >= 0 && k < vins.found) ? results[k] : 0x7ffe;
    return &scratch[slot];
}

/* ---- search ------------------------------------------------------------------------------------- */
static const u32 *item_names(void) {                        /* TXT2 of the loaded STR_Item_name, or 0 */
    u32 r[3] = { 0x90a570, 0, 0 };
    void *mgr = *(void **)0x95debc;
    if (!mgr || !msg_get(mgr, r, (const char *)0x895c9c, 0)) return 0;
    const u32 *t = (const u32 *)(r[1] - (4 + 4 * STOCK_COUNT));
    return (t[0] == STOCK_COUNT && t[1] == 4 + 4 * STOCK_COUNT) ? t : 0;
}
static u16 fold(u16 c) { return ((c >= 'A' && c <= 'Z') || (c >= 0xC0 && c <= 0xDE && c != 0xD7)) ? c + 32 : c; }
static int name_has(const u16 *s, const u16 *q, int qn) {
    u16 n[40]; int len = 0;
    while (*s && len < 40) {
        if (*s == 0x0E) { s += 4 + (s[3] + 1) / 2; continue; }   /* tag: 0E group type size data */
        if (*s == 0x0F) { s += 3; continue; }
        n[len++] = fold(*s++);
    }
    for (int i = 0; i + qn <= len; i++) {
        int j = 0;
        while (j < qn && n[i + j] == q[j]) j++;
        if (j == qn) return 1;
    }
    return 0;
}
static int catalogable(u32 id) {                            /* the 15 categories the catalog books list */
    u16 it[2] = { (u16)id, 0 };
    switch (item_category(it)) {
    case 0x03: case 0x04: case 0x05: case 0x06: case 0x07: case 0x09: case 0x0a: case 0x0b:
    case 0x0c: case 0x0d: case 0x19: case 0x29: case 0x2c: case 0x2e: case 0x2f: return 1;
    default: return 0;
    }
}
/* A modest gift for the villager chat (aichat.c): a random stock item of the catalog's categories that sells for at
   most GIFT_PRICE bells (nothing rare: the user's rule), and its name without tags; 0 when none turned up. */
#define GIFT_PRICE 1500
u32 gift_pick(u16 *name, int cap) {
    const u32 *t = item_names();
    if (!t) return 0;
    for (int tries = 0; tries < 300; tries++) {
        int idx = 1 + FN(0x2ff6f4, int, int)(STOCK_COUNT - 1);              /* rand: 0 .. n-1 */
        u32 id = 0x2000 + idx;
        if ((id >= 0x33A7 && id <= 0x33BB) || (id >= 0x34CE && id <= 0x3725) || !catalogable(id)) continue;
        u16 it[2];
        item_make(it, id);
        int price = FN(0x7696b4, int, const u32 *, int)((const u32 *)it, 1);  /* what Re-Tail pays (sellbox.c) */
        if (price <= 0 || price > GIFT_PRICE) continue;
        const u16 *s = (const u16 *)((const u8 *)t + t[idx + 1]);
        int n = 0;
        while (*s && n < cap - 1) {
            if (*s == 0x0E) { s += 4 + (s[3] + 1) / 2; continue; }   /* tag: 0E group type size data */
            if (*s == 0x0F) { s += 3; continue; }
            name[n++] = *s++;
        }
        name[n] = 0;
        if (n) return id;
    }
    return 0;
}

static void search_items(const u16 *in) {
    u16 q[KBD_MAX + 1]; int qn = 0;
    while (in[qn] && qn < KBD_MAX) { q[qn] = fold(in[qn]); qn++; }
    while (qn && q[qn - 1] == ' ') qn--;
    vins.found = vins.found_cat = 0;
    for (unsigned i = 0; i < 0xBA; i++) cat_found[i] = 0;
    const u32 *t = item_names();
    if (!t || !qn) return;
    for (int idx = 1; idx < ITEM_COUNT && vins.found < RES_MAX; idx++) {
        u32 id = 0x2000 + idx;
        if ((id >= 0x33A7 && id <= 0x33BB) || (id >= 0x34CE && id <= 0x3725)) continue;   /* player-named, wall copies */
        const u16 *nm = idx < STOCK_COUNT ? (const u16 *)((const u8 *)t + t[idx + 1]) : custom_name(idx - STOCK_COUNT);
        if (!nm || !name_has(nm, q, qn)) continue;
        results[vins.found++] = (u16)id;
        if (idx < 0xBA * 32) cat_found[idx >> 5] |= 1u << (idx & 31);
        if (catalogable(id)) vins.found_cat++;
    }
}
static void open_giver(int target, int search) {
    vins.target = target;
    vins.cat_search = (target == 0x7C) && search;
    vins.grid_results = (target == 0x89) && search;
    vins.menu = M_GIVE; vins.timer = 0; vins.stopped = 0;
}

static int free_to_show(u8 *pl);
void hang_start(u8 *npc, u8 *vil, int kind) {               /* a talk of ours with the villager, once the player is free */
    hold_handoff();
    if (vins.menu == M_IDLE && hangout_set(npc, vil, kind)) { vins.menu = M_HANG; vins.timer = 0; }
}
int wear_tab_open(u8 *pl) {                                  /* blob/wear.c: once the Interactions window is gone */
    if (vins.menu != M_IDLE || !free_to_show(pl)) return 0;
    open_giver(WEAR_TARGET, 0);
    return 1;
}
int sell_tab_open(void) {                                    /* blob/sellbox.c: the player stops, tabs and map go, then c_tab_req */
    if (vins.menu != M_IDLE) return 0;
    open_giver(SELL_TARGET, 0);
    return 1;
}

/* Tab bar: a tab was pressed. Return 1 to refuse it (the tab bar stays as it is). */
int kiss_active(void);                                       /* kiss.c */
int c_tab_pressed(u8 *tab, int idx) {
    if (vins.menu != M_IDLE || kiss_active()) return idx != 8 && idx != 9;   /* our window is busy, or the kiss */
    if (design_busy()) return 1;                            /* design.c: our pattern storage screen is up */
    if (idx != 5 || !debug_on) return 0;
    if (mode_active(0xe, 0)) return 1;
    if (vui_ready()) { ui_start = &PG_MAIN; open_giver(VUI_TARGET, 0); return 1; }   /* opened the item giver's way */
    vins.menu = M_REQ; vins.timer = 0;                      /* (no menu box: the speech-bubble menu) */
    return 1;
}

/* ---- debug menu (runs once per frame for the local player) -------------------------------------- */
/* Window colour while our windows are up (start.S win_color_stub): a frame of msg_win_win_color.bclan, the
   tints the game gives speaker kinds (table 0x8944f8). 4 = green (debug menu), 3 = purple (interactions).
   Cleared whenever the menu is idle, so other messages keep their own colour. */
extern int win_color;
static void show(u8 *pl, int msg) {
    win_color = (msg == MSG_INTERACT || msg == MSG_NOTHING || msg == MSG_HANGOUT || msg == MSG_HANG_LATE || msg == MSG_HANG_NO || msg == MSG_WALK_END ||
                 msg == MSG_NO_CLOTHES) ? 3 : 4;
    *(s32 *)(pl + PL_CHOICE) = -1;
    vins.sel = -1;
    sys_msg(pl, msg, 0, 0);
    vins.shown = msg;
}
static int window_done(u8 *pl) { return msg_idle(pl + PL_MSG) && pl[PL_STATE] != 0x29; }
static int free_to_show(u8 *pl) { return pl[PL_STATE] == 6 && msg_idle(pl + PL_MSG); }

static void give_bells(int which) {
    u8 *p = save_selected();
    if (!p || !save_block_ok(p + 0x55A6)) return;
    if (which == 0) wallet_add(p + 0x6BD0, 10000);
    else if (which == 1) wallet_add(p + 0x6BD0, 99999);
    else if (which == 2) bank_add(p, 1000000);
    else FN(0x303534, void, u8 *, u32)(p + 0x6B8C, 0);          /* the bank's EncInt (MONEYSET) */
}

/* Item giver: do what the tab bar does when tab 5 is accepted, so its own path opens the storage list. */
static void item_giver_step(void) {
    u8 *mgr = (u8 *)U32(MENU_MGR);
    u8 *tab = mgr ? (u8 *)U32(mgr + 0x1e0) : 0;
    if (++vins.timer > 300 || !tab) {                       /* gave up: undo the stop, if we made one */
        if (vins.stopped) player_release();
        vins.target = 0x89; vins.menu = M_IDLE; return;
    }
    if (U32(tab + 0x20) != 0x6d5430 || !tab[0x1910] || !menu_can_open()) return;   /* tab bar not ready */
    if (!mode_active(7, 0) && !mode_active(8, 0)) {
        if (!vins.stopped) vins.stopped = player_stop(0x8b);
        return;
    }
    if (U32(mgr + 0x1e4) != 0 && U8(0x94fc20) == 0) return;    /* town map not ready yet */
    U32(tab + 0x568) |= 8;
    U32(tab + 0x6ec) |= 8;
    tab[0x191b] = 5;
    state_change(tab + 0x14, 0x6d53e4, 0);                  /* state 4: tabs out, then the menu opens */
    tab_anim_reset(tab + 0x494);
    tab[0x1916] = 0;
    vins.menu = M_IDLE;                                     /* from here the stock states take over */
}

/* ---- the debug menu in the menu box (blob/vui.c) ---------------------------------------------------------
   Pages of rows under a title; A picks, B goes back (and closes on the first page). What opens a game screen (item
   list, catalog, keyboard) or plays an animation closes the box first (pend, then M_UI). */
static int n_const(const char *const *t) { int n = 0; while (t[n]) n++; return n; }
static void lbl_const(const char *const *t, int i, u16 *o, int cap) { vui_put(o, cap, t[i]); }
#define PAGE_ROWS(name, ...) static const char *const name##_rows[] = { __VA_ARGS__, 0 }; \
    static int __attribute__((unused)) name##_count(void) { return n_const(name##_rows); } \
    static void name##_label(int i, u16 *o, int cap) { lbl_const(name##_rows, i, o, cap); }
static int close_then(int what, int target, int search) { pend = what; pend_target = target; pend_search = search; return VUI_CLOSE; }

static const vui_page_t PG_BELLS, PG_LOOKS, PG_SPEED, PG_TOGGLES, PG_FRIENDS, PG_RES, PG_CUSTOM;
static const vui_page_t PG_UITEST, PG_BOXES, PG_SOUNDS, PG_CAVESND, PG_WATERFALL, PG_CHAT;
PAGE_ROWS(main, "Item giver", "Catalog (3D)", "Search...", "Bells...", "Looks...", "Speed...", "Toggles...",
          "Friendship...", "Residents...", "Custom content...", "Balloon fly-by", "UI test...", "Sell box looks...",
          "Island tour sounds...", "Waterfall room...", "Cave sounds...", "Villager chat...",
          "Finish Cyrus's order")
int balloon_summon(void);                                    /* balloon.c */
int cave_request(void); void cave_tick(u8 *pl);             /* cave.c */
void stones_tick(u8 *pl); void stones_unlock(void); void stones_lock(void); int stones_progress(int *best);   /* stones.c */
void fish_tick(u8 *pl);                                                                                        /* fish.c */
static int main_choose(int i) {
    static const vui_page_t *const sub[] = { 0, 0, 0, &PG_BELLS, &PG_LOOKS, &PG_SPEED, &PG_TOGGLES, &PG_FRIENDS, &PG_RES,
                                             &PG_CUSTOM, 0, &PG_UITEST, &PG_BOXES, &PG_SOUNDS, 0, &PG_CAVESND, &PG_CHAT };
    if (i == 0) return close_then(PEND_GIVE, 0x89, 0);
    if (i == 1) return close_then(PEND_GIVE, 0x7C, 0);
    if (i == 2) return close_then(PEND_GIVE, 0x61, 0);     /* the keyboard; see M_KBD */
    if (i == 14) { vui_push(&PG_WATERFALL, 0); return VUI_STAY; }   /* the secret waterfall room */
    if (i == 10) {                                          /* closes the box to watch it, or says why not */
        int r = balloon_summon();
        if (r > 0) return VUI_CLOSE;
        static const char *const why[] = { "", "A balloon is already out.", "Balloons only fly in town.",
                                           "No balloon manager in this town.", "Balloon manager not found." };
        vui_status(why[-r]);
        return VUI_STAY;
    }
    if (i == 17) {
        /* Cyrus's wait, over (the user 2026-11-11: he makes you wait 30 minutes). His record in the save, file offset
           0x66820, by player: +0x2c the piece handed in (0x7ffe: none), +0x3c the finished piece, +0x4c working,
           +0x50 the time of the last count (u64 ns), +0x70 seconds left (u32; found in the user's saves: it falls by
           the time played, and at 0 the piece moves to +0x3c). One second left: the game's own next count ends it. */
        u8 *c = *(u8 **)0x95bf74;
        u32 p = FN(0x2ff8b0, u32, int)(4) & 3;
        if (!c || (*(u16 *)(c + 0x66820 + 0x2c + 4 * p) & 0x7fff) == 0x7ffe) { vui_status("Cyrus has no piece of yours in work."); return VUI_STAY; }
        *(u32 *)(c + 0x66820 + 0x70 + 4 * p) = 1;
        vui_status("Cyrus is done: go and see him.");
        return VUI_STAY;
    }
    vui_push(sub[i], 0);
    return VUI_STAY;
}
static const vui_page_t PG_MAIN = { .title = "Vins Additions debug menu", .count = main_count, .label = main_label, .choose = main_choose };

/* The secret waterfall room (cave.c, stones.c): in now, the rock-hitting unlock done / undone, the progress. */
static int waterfall_count(void) { return 4; }
static void waterfall_label(int i, u16 *o, int cap) {
    static const char *const rows[] = { "Go into the cave now", "Unlock now (jingle, stones)", "Lock again (reset rocks)" };
    if (i < 3) { vui_put(o, cap, rows[i]); return; }
    int best, done = stones_progress(&best);
    char t[40] = "Rocks done: 0/4 (next: 0/10 hits)";
    t[12] = (char)('0' + (done > 9 ? 9 : done));
    t[23] = (char)('0' + (best > 9 ? 9 : best));
    if (done >= 4) { const char *u = "Unlocked: the stones are out"; int k = 0; for (; u[k]; k++) t[k] = u[k]; t[k] = 0; }
    vui_put(o, cap, t);
}
static int waterfall_choose(int i) {
    if (i == 0) {
        int r = cave_request();
        if (!r) return VUI_CLOSE;
        vui_status(r == -2 ? "Only from the town." : "Already on the way.");
        return VUI_STAY;
    }
    if (i == 1) { stones_unlock(); vui_status("Unlocked."); return VUI_STAY; }
    if (i == 2) { stones_lock(); vui_status("Locked: hit 4 rocks 10 times each."); return VUI_STAY; }
    return VUI_STAY;
}
static const vui_page_t PG_WATERFALL = { .title = "Waterfall room", .count = waterfall_count, .label = waterfall_label,
                                         .choose = waterfall_choose };

/* Island tour minigame sound effects (BCSAR seq file 596 + bank 0x3000068, group 0 = always loaded; FOSSIL_RIGHT is
   seq file 597, groups 5/7/0x10 only, so it may be silent here). A plays one; the status line names it. */
#define snd_play  FN(0x58d3b4, void, u32, float)            /* play a sound effect by ID (as the tour code does, s0 = 0) */
static const struct { u32 id; const char *row, *name; } tour_snd[] = {
    { 0x10004b0, "Game start",          "SE_SYS_TOUR_GAME_START" },
    { 0x10004b1, "Time running out",    "SE_SYS_TOUR_GAME_REMAINING" },
    { 0x10004b2, "Game finish",         "SE_SYS_TOUR_GAME_FINISH" },
    { 0x10004bb, "Goal reached",        "SE_SYS_TOUR_NORMA_CLEAR" },
    { 0x10004b4, "Fish count",          "SE_SYS_TOUR_FISH_COUNT" },
    { 0x10004b5, "Bug count",           "SE_SYS_TOUR_INSECT_COUNT" },
    { 0x10004b9, "Treasure count",      "SE_SYS_TOUR_TREASURE_COUNT" },
    { 0x10004ba, "Dive count",          "SE_SYS_TOUR_DIVE_COUNT" },
    { 0x10004b3, "Hide and seek count", "SE_SYS_TOUR_HIDE_COUNT" },
    { 0x10004b6, "Balloon score",       "SE_SYS_TOUR_BALLOON_SCORE" },
    { 0x10004b7, "Balloon bonus",       "SE_SYS_TOUR_BALLOON_SCORE_BONUS" },
    { 0x10004b8, "Wind shift",          "SE_SYS_TOUR_GAME_WIND_SHIFT" },
    { 0x10004f6, "Fossil right",        "SE_SYS_TOUR_GAME_FOSSIL_RIGHT" },
    { 0x1000493, "Medal roll",          "SE_SYS_TOUR_MEDAL_ROLL" },
    { 0x1000494, "Medal roll (end)",    "SE_SYS_TOUR_MEDAL_ROLL_F" },
    { 0x10004af, "Ship whistle",        "SE_SYS_TOUR_SHIP_WHISTLE" },
};
static int sounds_count(void) { return sizeof tour_snd / sizeof tour_snd[0]; }
static void sounds_label(int i, u16 *o, int cap) {
    static const char hex[] = "0123456789abcdef";
    char num[6] = { '#', hex[(tour_snd[i].id >> 12) & 15], hex[(tour_snd[i].id >> 8) & 15], hex[(tour_snd[i].id >> 4) & 15],
                    hex[tour_snd[i].id & 15], 0 };
    vui_put(o, cap, tour_snd[i].row); vui_cat(o, cap, "  "); vui_cat(o, cap, num);
}
static int sounds_choose(int i) { snd_play(tour_snd[i].id, 0.0f); vui_status(tour_snd[i].name); return VUI_STAY; }
static const vui_page_t PG_SOUNDS = { .title = "Island tour sounds (A plays)", .count = sounds_count, .label = sounds_label,
                                      .choose = sounds_choose };

/* Waterfall room sound candidates (cave.c). Loops toggle with A; "use as roar" rows set the cave's roar for this
   session. Only GROUP_STATIC / GROUP_HOUSE sounds play in rooms; the town waterfall is listed to check that. */
int cave_audition(u32 id, int loop, int row); extern u32 cave_roar_id; int cave_music_step(void); int cave_music_pct(void);
static const struct { u32 id; u8 loop; const char *row, *name; } cave_snd[] = {
    { 0x100077e, 1, "Heavy rain (loop)",       "SE_ENV_RAIN_HEAVY" },
    { 0x100077d, 1, "Rain (loop)",             "SE_ENV_RAIN" },
    { 0x100079c, 1, "Sea, indoors (loop)",     "SE_ENV_SEA_IND" },
    { 0x1000786, 1, "Town waterfall (loop)",   "SE_ENV_WATERFALL" },
    { 0x1000781, 1, "River (loop)",            "SE_ENV_RIVER" },
    { 0x1000741, 0, "Water step L (drip)",     "SE_ACT_WALK_L_WATER" },
    { 0x1000742, 0, "Water step R (drip)",     "SE_ACT_WALK_R_WATER" },
    { 0x100076e, 0, "Land in water",           "SE_ACT_LAND_WATER" },
    { 0x100075d, 0, "Jump into water",         "SE_ACT_JUMP_WATER" },
    { 0x10008b7, 0, "Leaky bucket",            "SE_FUR_LEAK_BUCKET" },
    { 0x10000e2, 1, "Cave music (loop)",       "Waterfall Room ost" },
};
#define CAVE_SND_N (int)(sizeof cave_snd / sizeof cave_snd[0])
static int cavesnd_count(void) { return CAVE_SND_N + 4; }
static void cavesnd_label(int i, u16 *o, int cap) {
    if (i == CAVE_SND_N + 3) {                               /* the cave music's volume (A: the next step) */
        int p = cave_music_pct();
        char t[6], *q = t;
        if (p >= 100) *q++ = (char)('0' + p / 100);
        if (p >= 10) *q++ = (char)('0' + p / 10 % 10);
        *q++ = (char)('0' + p % 10); *q++ = '%'; *q = 0;
        vui_put(o, cap, "Music volume: "); vui_cat(o, cap, t);
        return;
    }
    if (i < CAVE_SND_N) {
        static const char hex[] = "0123456789abcdef";
        char num[6] = { '#', hex[(cave_snd[i].id >> 12) & 15], hex[(cave_snd[i].id >> 8) & 15], hex[(cave_snd[i].id >> 4) & 15],
                        hex[cave_snd[i].id & 15], 0 };
        vui_put(o, cap, cave_snd[i].row); vui_cat(o, cap, "  "); vui_cat(o, cap, num);
        return;
    }
    static const char *const use[] = { "Use heavy rain as roar", "Use rain as roar", "Use indoor sea as roar" };
    vui_put(o, cap, use[i - CAVE_SND_N]);
}
static int cavesnd_choose(int i) {
    if (i == CAVE_SND_N + 3) { cave_music_step(); vui_status("Music volume changed."); return VUI_STAY; }
    if (i >= CAVE_SND_N) { cave_roar_id = cave_snd[i - CAVE_SND_N].id; vui_status("Next visit uses that roar."); return VUI_STAY; }
    int on = cave_audition(cave_snd[i].id, cave_snd[i].loop, i);
    vui_status(cave_snd[i].loop && !on ? "Stopped." : cave_snd[i].name);
    return VUI_STAY;
}
static const vui_page_t PG_CAVESND = { .title = "Cave sounds (A plays / stops)", .count = cavesnd_count,
                                       .label = cavesnd_label, .choose = cavesnd_choose };

PAGE_ROWS(bells, "Wallet: +10,000", "Wallet: +99,999", "Bank: +1,000,000", "Bank: empty it")
static int bells_choose(int i) { give_bells(i); vui_status(i == 3 ? "Bank emptied." : "Bells added."); return VUI_STAY; }
static const vui_page_t PG_BELLS = { .title = "How many Bells?", .count = bells_count, .label = bells_label, .choose = bells_choose };

/* stock pieces to judge as the sell box: into the pockets, to set down outside */
PAGE_ROWS(boxes, "Zen barrel", "Wood display stand", "Keg (lying down)", "Wooden bucket", "Exotic chest", "Barrel", "Wooden box")
static int boxes_choose(int i) {
    static const u16 id[] = { 0x2f8e, 0x2fae, 0x2b4a, 0x2eda, 0x29e8, 0x2b49, 0x2c7a };
    u16 it[2];
    u8 *p = save_selected();
    item_make(it, id[i]);
    int ok = p && save_block_ok(p + 0x55A6) && give_pockets(p + 0x6BD0, it, 0, 1);
    vui_status(ok ? "In your pockets." : "Pockets are full.");
    return VUI_STAY;
}
static const vui_page_t PG_BOXES = { .title = "Sell box candidates", .count = boxes_count, .label = boxes_label, .choose = boxes_choose };

/* looks: changed at once on the player (top screen); the eye shape shows when the Looks page is left */
static int look_attr;
static const char *const look_names[] = { "Hair style", "Hair color", "Eye color", "Skin tone", "Eye shape", 0 };
static const vui_page_t PG_LOOK_STEP, PG_SKIN;
static int looks_count(void) { return n_const(look_names); }
static void looks_label(int i, u16 *o, int cap) { vui_put(o, cap, look_names[i]); if (i == 3) vui_cat(o, cap, "..."); }
static int looks_choose(int i) { look_attr = i; vui_push(i == 3 ? &PG_SKIN : &PG_LOOK_STEP, 0); return VUI_STAY; }
static void looks_leave(void) {
    u8 *pl = player_get_local(4, 0);
    if (vins.face_dirty && pl) { vins.face_dirty = 0; looks_reload(pl); }
}
static const vui_page_t PG_LOOKS = { .title = "Which part of your look?", .count = looks_count, .label = looks_label, .choose = looks_choose, .leave = looks_leave };
PAGE_ROWS(step, "Next", "Previous")
static void step_title(u16 *o, int cap) {
    vui_put(o, cap, look_names[look_attr]);
    if (look_attr == 4) vui_cat(o, cap, " (shows when you go back)");
}
static int step_choose(int i) {
    u8 *pl = player_get_local(4, 0);
    if (!pl || looks_busy(pl)) { vui_status("One moment..."); return VUI_STAY; }
    looks_step(pl, look_attr, i == 0 ? 1 : -1);
    if (look_attr == 4) vins.face_dirty = 1;
    return VUI_STAY;
}
static const vui_page_t PG_LOOK_STEP = { .title_fn = step_title, .count = step_count, .label = step_label, .choose = step_choose };
PAGE_ROWS(skin, "Lightest", "Light", "Medium", "Dark", "Darkest", "Paint: white", "Paint: green", "Paint: blue",
          "Paint: violet")
static int skin_choose(int i) {
    static const u8 shade[9] = { 0, 4, 8, 12, 15, 0x10, 0x20, 0x30, 0x40 };   /* as Isabelle's menu; then the body paints
                                                                        (tools/build_mod.py, section AJ) */
    u8 *pl = player_get_local(4, 0);
    if (!pl || looks_busy(pl)) { vui_status("One moment..."); return VUI_STAY; }
    looks_set(pl, 3, shade[i]);
    vui_status("Skin tone set.");
    return VUI_STAY;
}
static const vui_page_t PG_SKIN = { .title = "Which skin tone?", .count = skin_count, .label = skin_label, .choose = skin_choose };

static int speed_now;                                        /* 0 normal .. 3 fastest */
static const char *const speed_rows[] = { "Normal", "Fast (1.5x)", "Faster (2x)", "Fastest (3x)", 0 };
static int speed_count(void) { return 4; }
static void speed_label(int i, u16 *o, int cap) { vui_put(o, cap, speed_rows[i]); if (i == speed_now) vui_cat(o, cap, "  <"); }
static int speed_choose(int i) {
    static const u8 mult[4] = { 2, 3, 4, 6 };
    speed_set(mult[i]); speed_now = i; vui_status("Speed set.");
    return VUI_STAY;
}
static const vui_page_t PG_SPEED = { .title = "How fast should you move?", .count = speed_count, .label = speed_label, .choose = speed_choose };

extern int fp_on, fp_fov;                                    /* fpcam.c */
extern int style_strength;                                   /* dpages.c: pattern styles */
#define STYLE_STRENGTH_ROW 5
#define HFPS_ROW 6
#define HFPS_AHEAD_ROW 7
extern int hfps_on, hfps_ahead;                              /* hfps.c */
extern int fish_aim_on, fish_mark_n;                         /* fish.c */
const char *fish_mark_name(void);
void fish_mark_step(int dir);
#define FISH_ROW 8
#define FISH_MARK_ROW 9
#define FISH_BRIGHT_ROW 10
static int toggles_count(void) { return 11; }
static void toggles_label(int i, u16 *o, int cap) {
    static const char *const nm[11] = { "Tan timer", "Walk through walls", "Town music", "First person", "First person FOV", "Style strength", "60 fps (test)", "60 fps model step",
                                        "Aim fishing rod", "Aim mark", "Aim mark brightness" };
    vui_put(o, cap, nm[i]);
}
static void toggles_value(int i, u16 *o, int cap) {
    if (i == FISH_MARK_ROW) { vui_put(o, cap, fish_mark_name()); return; }
    if (i == FISH_BRIGHT_ROW) { o[0] = 0; vui_cat_n(o, cap, fish_mark_n); vui_cat(o, cap, "x"); return; }
    if (i == FISH_ROW) { vui_put(o, cap, fish_aim_on ? "ON" : "OFF"); return; }
    if (i == 4) { o[0] = 0; vui_cat_n(o, cap, fp_fov); vui_cat(o, cap, " deg"); return; }
    if (i == STYLE_STRENGTH_ROW) { o[0] = 0; vui_cat_n(o, cap, style_strength); vui_cat(o, cap, "%"); return; }
    if (i == HFPS_AHEAD_ROW) { o[0] = 0; vui_cat_n(o, cap, hfps_ahead); vui_cat(o, cap, "%"); return; }
    if (i == 2) {                                            /* the music volume: a bar of 10 */
        int k = 0;
        for (; k < 10 && k < cap - 1; k++) o[k] = k < music_vol ? '|' : '.';
        o[k] = 0;
        return;
    }
    int on = i == HFPS_ROW ? hfps_on : i == 0 ? !(vins.flags & DBG_NO_TAN) : i == 1 ? (vins.flags & DBG_NOCLIP) != 0 : fp_on;
    vui_put(o, cap, on ? "ON" : "OFF");
}
static int toggles_choose(int i) {
    if (i == 0) vins.flags ^= DBG_NO_TAN;
    else if (i == 1) vins.flags ^= DBG_NOCLIP;
    else if (i == 3) fp_on = !fp_on;
    else if (i == 4) fp_fov = 30;                            /* A: back to the default */
    else if (i == STYLE_STRENGTH_ROW) style_strength = 60;   /* A: back to the default */
    else if (i == HFPS_ROW) hfps_on = !hfps_on;
    else if (i == HFPS_AHEAD_ROW) hfps_ahead = 50;           /* A: back to the default */
    else if (i == FISH_ROW) fish_aim_on = !fish_aim_on;
    else if (i == FISH_MARK_ROW) fish_mark_step(1);
    else if (i == FISH_BRIGHT_ROW) fish_mark_n = fish_mark_n % 3 + 1;   /* A: 1x, 2x, 3x */
    else music_vol = music_vol ? 0 : 10;                     /* A: off / full */
    return VUI_STAY;
}
static int toggles_adjust(int i, int dir) {
    if (i == FISH_MARK_ROW) { fish_mark_step(dir); return 1; }
    if (i == FISH_BRIGHT_ROW) {
        int v = fish_mark_n + dir;
        if (v < 1 || v > 3) return 0;
        fish_mark_n = v;
        return 1;
    }
    if (i == STYLE_STRENGTH_ROW) {                           /* 0 none .. 200, 100 being the strength before the 15% cut */
        int v = style_strength + dir * 5;
        style_strength = v < 0 ? 0 : v > 200 ? 200 : v;
        return 1;
    }
    if (i == HFPS_AHEAD_ROW) {                               /* 0 stays put .. 400 far too far, to see that it does anything */
        int v = hfps_ahead + dir * 25;
        hfps_ahead = v < 0 ? 0 : v > 400 ? 400 : v;
        return 1;
    }
    if (i == 4) {                                            /* FOV: 5 degrees a step */
        int v = fp_fov + dir * 5;
        if (v < 15 || v > 30) return 0;                      /* wider breaks the top screen's display */
        fp_fov = v;
        return 1;
    }
    if (i != 2) { toggles_choose(i); return 1; }
    int v = music_vol + dir;
    if (v < 0 || v > 10) return 0;
    music_vol = v;
    return 1;
}
static const vui_page_t PG_TOGGLES = { .title = "Switches (A flips, Left/Right)", .count = toggles_count, .label = toggles_label,
                                       .choose = toggles_choose, .value = toggles_value, .adjust = toggles_adjust };

/* friendship: the residents, then one of them */
void vil_name(u8 *v, u16 *out, int cap);                     /* friend.c */
static int res_slots[10];
static int residents(void) { int n = 0; for (int k = 0; k < 10; k++) if (fr_vil(k)) res_slots[n++] = k; return n; }
static void friends_label(int i, u16 *o, int cap) { vil_name(fr_vil(res_slots[i]), o, cap); }
static void friends_value(int i, u16 *o, int cap) {
    int f = fr_get(fr_vil(res_slots[i]));
    o[0] = 0;
    if (f < 0) vui_put(o, cap, "not met"); else vui_cat_n(o, cap, f);
}
static const vui_page_t PG_FRIEND_ONE;
static int friends_choose(int i) { fr_slot = res_slots[i]; vui_push(&PG_FRIEND_ONE, 0); return VUI_STAY; }
static const vui_page_t PG_FRIENDS = { .title = "Whose friendship? (200+ is best)", .count = residents, .label = friends_label,
                                       .choose = friends_choose, .value = friends_value };
static void one_title(u16 *o, int cap) {
    u8 *v = fr_vil(fr_slot); int f = fr_get(v);
    if (!v) { vui_put(o, cap, "They have moved away."); return; }
    vil_name(v, o, cap);
    if (f < 0) vui_cat(o, cap, " hasn't met you yet.");
    else { vui_cat(o, cap, ": "); vui_cat_n(o, cap, f); vui_cat(o, cap, " / 255"); }
}
static int one_count(void) { u8 *v = fr_vil(fr_slot); return v && fr_get(v) >= 0 ? 4 : 0; }
PAGE_ROWS(levels, "Max (255)", "Best friends (200)", "Friends (100)", "Strangers (0)")
static int one_choose(int i) {
    static const u8 lv[4] = { 255, 200, 100, 0 };
    u8 *v = fr_vil(fr_slot);
    if (v && fr_set(v, lv[i])) vui_status("Friendship set.");
    return VUI_STAY;
}
static const vui_page_t PG_FRIEND_ONE = { .title_fn = one_title, .count = one_count, .label = levels_label, .choose = one_choose };

/* the villager chat through Claude, for testing (the user's request, 2026-11-09): a letter now, a villager comes over */
int ai_letter_now(u8 *slot);                                 /* aichat.c */
int approach_force(u8 *pl);                                  /* kiss.c */
static const vui_page_t PG_LETTER;
PAGE_ROWS(chat, "A letter from...", "Call a villager over")
static int chat_choose(int i) {
    if (i == 0) { vui_push(&PG_LETTER, 0); return VUI_STAY; }
    if (approach_force(player_get_local(4, 0))) return VUI_CLOSE;   /* stand still: someone's on the way */
    vui_status("Nobody close enough (2-12 tiles).");
    return VUI_STAY;
}
static const vui_page_t PG_CHAT = { .title = "Villager chat (Claude)", .count = chat_count, .label = chat_label,
                                    .choose = chat_choose };
static int letter_choose(int i) {
    vui_status(ai_letter_now(fr_vil(res_slots[i])) ? "Writing: check your mailbox soon." : "The chat isn't on.");
    return VUI_STAY;
}
static const vui_page_t PG_LETTER = { .title = "Who writes you a letter?", .count = residents, .label = friends_label,
                                      .choose = letter_choose };

/* custom content: animations, villagers */
const char *canim_name(int k); const u16 *cvil_name(int i); int cvil_status(int i); int cvil_town_full(void);
static const vui_page_t PG_ANIMS, PG_VILS, PG_WHO;
PAGE_ROWS(custom, "Animations...", "Villagers...")
static int custom_choose(int i) { vui_push(i ? &PG_VILS : &PG_ANIMS, 0); return VUI_STAY; }
static const vui_page_t PG_CUSTOM = { .title = "Your custom content", .count = custom_count, .label = custom_label, .choose = custom_choose };
static int anims_count(void) { return canim_count; }
static void anims_label(int i, u16 *o, int cap) { vui_put(o, cap, canim_name(i)); }
static void anims_title(u16 *o, int cap) {
    vui_put(o, cap, canim_count ? "Play which? (walk to stop a loop)" : "No custom animations (Vins/Anim)");
}
static int anims_choose(int i) { anim_pick = i; return close_then(PEND_ANIM, 0, 0); }
static const vui_page_t PG_ANIMS = { .title_fn = anims_title, .count = anims_count, .label = anims_label, .choose = anims_choose };
static int vils_count(void) { return cvil_count; }
static void vils_label(int i, u16 *o, int cap) {
    const u16 *n = cvil_name(i); int st = cvil_status(i), k = 0;
    for (; n && n[k] && k < 20 && k < cap - 1; k++) o[k] = n[k];
    o[k] = 0;
    if (st) vui_cat(o, cap, st == 1 ? " (in town)" : st == 2 ? " (moving in)" : " (camping)");
}
static void vils_title(u16 *o, int cap) {
    vui_put(o, cap, cvil_count ? "Which one should move in?" : "No custom villagers (Npc/Custom)");
}
static int vils_choose(int i) { cv_pick = i; vui_push(&PG_WHO, 0); return VUI_STAY; }
static const vui_page_t PG_VILS = { .title_fn = vils_title, .count = vils_count, .label = vils_label, .choose = vils_choose };
int res_add_custom(int ci, u16 *other);                       /* villagers.c */
static int who_plot(void) { return !cvil_town_full(); }       /* room in town: move in now / the plot first */
static int who_count_(void) { return 1 + 2 * who_plot() + residents(); }   /* campsite, now, plot, the residents */
static void who_label(int i, u16 *o, int cap) {
    if (i == 0) { vui_put(o, cap, "The campsite (today)"); return; }
    i--;
    if (who_plot()) {
        if (i == 0) { vui_put(o, cap, "Move in now (house here)"); return; }
        if (i == 1) { vui_put(o, cap, "The empty plot (tomorrow)"); return; }
        i -= 2;
    }
    vil_name(fr_vil(res_slots[i]), o, cap);
}
static void who_title(u16 *o, int cap) {
    vui_put(o, cap, who_plot() ? "Where should they go?" : "Campsite, or who moves out?");
}
static int who_choose(int i) {
    static const char *const res[8] = { "Done! Go in and out of a building.", "That species is all in use.",
        "That didn't work.", "They move in tomorrow. Save first!", "Someone is already moving in.",
        "They're already here.", "This town has no campsite yet.", "Camping! Save, quit and load to see." };
    static const char *const now[7] = { "Moved in! Go in and out of a building.", "Only in town, standing outside.",
        "Too close to another building.", "Too close to the edge of town.", "No room for that.", "They're already here.",
        "That species is all in use." };
    int plot = who_plot(), r;
    residents();
    if (plot && i == 1) {                                     /* house where the player stands (on its path) */
        u16 other = 0;
        r = res_add_custom(cv_pick, &other);
        vui_status(r >= 0 && r <= 6 ? now[r] : now[4]);
        return r == 0 ? VUI_BACK : VUI_STAY;
    }
    if (i == 0) { r = cvil_camp(cv_pick); if (r == 0) r = 7; }
    else if (plot && i == 2) { r = cvil_plan(cv_pick); if (r == 0) r = 3; }
    else r = cvil_replace(cv_pick, res_slots[i - 1 - 2 * plot]);
    vui_status(r >= 0 && r <= 7 ? res[r] : res[2]);
    return VUI_BACK;                                         /* back to the list (its status shows the result) */
}
static const vui_page_t PG_WHO = { .title_fn = who_title, .count = who_count_, .label = who_label, .choose = who_choose };

/* residents: the ten slots (who lives there, home or out), what to do with one, who moves into an empty one.
   Changes show after a trip into a building (the town is built when it loads). villagers.c does the work. */
u16 res_id(int s); int res_home(int s); int res_move_house(int s, u16 *other); int res_add(u32 id, u16 *other);
int res_add_custom(int ci, u16 *other);
int res_remove(int s); void res_where(int s, int home); int res_candidates(u16 *out, int max); const char *res_species(u32 id);
void vil_name_id(u32 id, u16 *out, int cap);                  /* friend.c */
static int res_slot;                                         /* the slot picked on the list */
static u16 res_cand[480]; static int res_ncand;                /* custom villagers first (0x8000 | index), then stock IDs */
static const char *const res_err[7] = { "Done! Go in and out of a building.", "Only in town, standing outside.",
    "Too close to another building.", "Too close to the edge of town.", "No room for that.", "They already live here.",
    "That isn't a villager." };
static int res_count(void) { return 12; }                    /* 10 slots, then everyone home / out */
static void res_label(int i, u16 *o, int cap) {
    if (i == 10) { vui_put(o, cap, "Everyone home"); return; }
    if (i == 11) { vui_put(o, cap, "Everyone outside"); return; }
    u16 id = res_id(i);
    if (id == 0xffff) { vui_put(o, cap, "(empty)"); return; }
    vil_name_id(id, o, cap);
}
static void res_value(int i, u16 *o, int cap) {
    o[0] = 0;
    if (i < 10 && res_id(i) != 0xffff) vui_put(o, cap, res_home(i) ? "home" : "out");
}
static const vui_page_t PG_RES_ONE, PG_RES_ADD;
static int res_choose(int i) {
    if (i >= 10) { res_where(-1, i == 10); vui_status(res_err[0]); return VUI_STAY; }
    res_slot = i;
    if (res_id(i) == 0xffff) {
        res_ncand = 0;
        for (int c = 0; c < cvil_count && res_ncand < 64; c++) if (!cvil_status(c)) res_cand[res_ncand++] = 0x8000 | c;
        res_ncand += res_candidates(res_cand + res_ncand, 480 - res_ncand);
        vui_push(&PG_RES_ADD, 0);
    }
    else vui_push(&PG_RES_ONE, 0);
    return VUI_STAY;
}
static const vui_page_t PG_RES = { .title = "Residents (changes: go in and out)", .count = res_count, .label = res_label,
                                   .choose = res_choose, .value = res_value };
PAGE_ROWS(rone, "Send home", "Send outside", "Move house here", "Move out now...")
static void rone_title(u16 *o, int cap) {
    u16 id = res_id(res_slot);
    if (id == 0xffff) { vui_put(o, cap, "Nobody lives here now."); return; }
    vil_name_id(id, o, cap);
    vui_cat(o, cap, res_home(res_slot) ? " (at home)" : " (out)");
}
static const vui_page_t PG_RES_BYE;
static int rone_choose(int i) {
    u16 other = 0;
    if (res_id(res_slot) == 0xffff) return VUI_BACK;
    if (i <= 1) { res_where(res_slot, i == 0); vui_status(res_err[0]); return VUI_STAY; }
    if (i == 2) {                                            /* stand where the path to the door should be */
        int r = res_move_house(res_slot, &other);
        vui_status(r >= 0 && r <= 6 ? res_err[r] : res_err[4]);
        return VUI_STAY;
    }
    vui_push(&PG_RES_BYE, 0);
    return VUI_STAY;
}
static const vui_page_t PG_RES_ONE = { .title_fn = rone_title, .count = rone_count, .label = rone_label, .choose = rone_choose };
PAGE_ROWS(rbye, "No, keep them", "Yes, they leave now")
static int rbye_choose(int i) {
    if (i == 1) { res_remove(res_slot); vui_status("They've gone. Go in and out of a building."); return VUI_BACK; }
    return VUI_BACK;
}
static const vui_page_t PG_RES_BYE = { .title = "Move out right now? (no goodbye)", .count = rbye_count, .label = rbye_label,
                                       .choose = rbye_choose };
static int radd_count(void) { return res_ncand; }
static void radd_label(int i, u16 *o, int cap) {
    u16 c = res_cand[i];
    if (!(c & 0x8000)) { vil_name_id(c, o, cap); return; }
    const u16 *n = cvil_name(c & 0x7fff); int k = 0;
    for (; n && n[k] && k < cap - 1; k++) o[k] = n[k];
    o[k] = 0;
}
static void radd_value(int i, u16 *o, int cap) { vui_put(o, cap, res_cand[i] & 0x8000 ? "custom" : res_species(res_cand[i])); }
static int radd_choose(int i) {
    u16 other = 0, c = res_cand[i];
    int r = c & 0x8000 ? res_add_custom(c & 0x7fff, &other) : res_add(c, &other);
    vui_status(r >= 0 && r <= 6 ? res_err[r] : res_err[4]);
    return r == 0 ? VUI_BACK : VUI_STAY;
}
static const vui_page_t PG_RES_ADD = { .title = "Who moves in? (stand at their door)", .count = radd_count, .label = radd_label,
                                       .choose = radd_choose, .value = radd_value };

/* the menu box's features, to try out: tabs (L / R or a tap), values (Left / Right), greyed rows, a long list,
   pages, status lines */
static int ut_num = 5, ut_fruit, ut_on = 1, ut_vol = 6;
static const char *const ut_fruits[] = { "Apple", "Cherry", "Orange", "Peach", "Pear", "Coconut", 0 };
PAGE_ROWS(utv, "Number", "Fruit", "Switch", "Volume", "Greyed out")
static void utv_value(int i, u16 *o, int cap) {
    o[0] = 0;
    if (i == 0) vui_cat_n(o, cap, ut_num);
    else if (i == 1) vui_put(o, cap, ut_fruits[ut_fruit]);
    else if (i == 2) vui_put(o, cap, ut_on ? "ON" : "OFF");
    else if (i == 3) { for (int k = 0; k < 10 && k < cap - 1; k++) o[k] = k < ut_vol ? '|' : '.'; o[10] = 0; }
    else vui_put(o, cap, "--");
}
static int utv_adjust(int i, int dir) {
    if (i == 0) { ut_num += dir; if (ut_num < 0) ut_num = 99; if (ut_num > 99) ut_num = 0; }
    else if (i == 1) { int n = n_const(ut_fruits); ut_fruit = (ut_fruit + dir + n) % n; }
    else if (i == 2) ut_on = !ut_on;
    else if (i == 3) { ut_vol += dir; if (ut_vol < 0) ut_vol = 0; if (ut_vol > 10) ut_vol = 10; }
    else return 0;
    return 1;
}
static int utv_enabled(int i) { return i != 4; }
static int utv_choose(int i) {
    if (i == 2) { ut_on = !ut_on; return VUI_STAY; }
    vui_status(i == 0 ? "A on a number: nothing. Use Left/Right." : "Left / Right change values.");
    return VUI_STAY;
}
static const vui_page_t PG_UT_VALUES = { .title = "Values", .count = utv_count, .label = utv_label, .choose = utv_choose,
                                         .value = utv_value, .adjust = utv_adjust, .enabled = utv_enabled };
static int utl_count(void) { return 40; }
static void utl_label(int i, u16 *o, int cap) { vui_put(o, cap, "Item "); if (i < 9) vui_cat(o, cap, "0"); vui_cat_n(o, cap, i + 1); }
static void utl_value(int i, u16 *o, int cap) { o[0] = 0; vui_cat_n(o, cap, (i * 37 + 11) % 1000); vui_cat(o, cap, " Bells"); }
static int utl_choose(int i) { (void)i; vui_status("You picked an item."); return VUI_STAY; }
static const vui_page_t PG_UT_LIST = { .title = "Long list", .count = utl_count, .label = utl_label, .choose = utl_choose,
                                       .value = utl_value };
static const vui_page_t PG_UT_DEEP;
PAGE_ROWS(utp, "A deeper page...", "Show a status line", "Close the box")
static int utp_choose(int i) {
    if (i == 0) { vui_push(&PG_UT_DEEP, 0); return VUI_STAY; }
    if (i == 1) { vui_status("Hello from the status line!"); return VUI_STAY; }
    return VUI_CLOSE;
}
static const vui_page_t PG_UT_PAGES = { .title = "Pages", .count = utp_count, .label = utp_label, .choose = utp_choose };
PAGE_ROWS(utd, "Back (or press B)", "Close the box")
static int utd_choose(int i) { return i ? VUI_CLOSE : VUI_BACK; }
static const vui_page_t PG_UT_DEEP = { .title = "A deeper page", .count = utd_count, .label = utd_label, .choose = utd_choose };
static const vui_page_t *const ut_tabs[] = { &PG_UT_VALUES, &PG_UT_LIST, &PG_UT_PAGES };
static int ut_none(void) { return 0; }
static const vui_page_t PG_UITEST = { .title = "UI test", .count = ut_none, .tabs = ut_tabs, .ntabs = 3 };

/* after a search that found items both views can show */
PAGE_ROWS(where, "Catalog (3D)", "Item grid (all)")
static int where_choose(int i) { return close_then(PEND_GIVE, i ? 0x89 : 0x7C, 1); }
static const vui_page_t PG_WHERE = { .title = "Some can be shown in 3D. Where?", .count = where_count, .label = where_label, .choose = where_choose };

static void menu_tick(u8 *pl) {
    switch (vins.menu) {
    case M_REQ:
        if (free_to_show(pl)) { show(pl, MSG_MENU); vins.menu = M_WAIT; }
        else if (++vins.timer > 120) vins.menu = M_IDLE;
        break;
    case M_WAIT: {
        if (!window_done(pl)) break;
        int s = vins.sel; vins.menu = M_IDLE;
        if (vins.shown == MSG_MENU) {
            switch (s) {
            case 0: open_giver(0x89, 0); break;
            case 1: open_giver(0x7C, 0); break;
            case 2: open_giver(0x61, 0); break;            /* keyboard; see M_KBD */
            case 3: show(pl, MSG_BELLS); vins.menu = M_WAIT; break;
            case 4: show(pl, MSG_MORE); vins.menu = M_WAIT; break;
            default: break;                                 /* Close, or B */
            }
        } else if (vins.shown == MSG_WHERE) {
            if (s == 0) open_giver(0x7C, 1);
            else if (s == 1) open_giver(0x89, 1);
        } else if (vins.shown == MSG_MORE) {
            switch (s) {
            case 0: vins.face_dirty = 0; show(pl, MSG_LOOKS); vins.menu = M_WAIT; break;
            case 1: show(pl, MSG_SPEED); vins.menu = M_WAIT; break;
            case 2: show(pl, MSG_SWITCHES); vins.menu = M_WAIT; break;
            case 3: fr_page = 0; show(pl, MSG_FR_LIST); vins.menu = M_WAIT; break;
            case 4: show(pl, MSG_CUSTOM); vins.menu = M_WAIT; break;
            default: show(pl, MSG_MENU); vins.menu = M_WAIT; break;       /* Back */
            }
        } else if (vins.shown == MSG_CUSTOM) {
            if (s == 0) { canim_page = 0; show(pl, MSG_ANIMS); }
            else if (s == 1) { cv_page = 0; show(pl, MSG_VLIST); }
            else show(pl, MSG_MORE);
            vins.menu = M_WAIT;
        } else if (vins.shown == MSG_VLIST) {                 /* custom villagers: pick one */
            if (s >= 0 && s < cv_shown) { cv_pick = cv_page * 5 + s; who_page = 0; show(pl, MSG_VWHO); }
            else if (s == cv_shown && cvil_count > (cv_page + 1) * 5) { cv_page++; show(pl, MSG_VLIST); }
            else show(pl, MSG_CUSTOM);
            vins.menu = M_WAIT;
        } else if (vins.shown == MSG_VWHO) {                  /* ... and the resident they replace */
            if (s >= 0 && s < who_count && who_map[s] == 0xfe) {        /* the empty plot */
                cv_result = cvil_plan(cv_pick); if (cv_result == 0) cv_result = 3;
                show(pl, MSG_VDONE); vins.menu = M_STATUS;
            } else if (s >= 0 && s < who_count && who_map[s] != 0xff) {
                cv_result = cvil_replace(cv_pick, who_map[s]);
                show(pl, MSG_VDONE); vins.menu = M_STATUS;
            } else if (s == who_count - 1 && who_more) { who_page++; show(pl, MSG_VWHO); vins.menu = M_WAIT; }
            else { show(pl, MSG_VLIST); vins.menu = M_WAIT; }
        } else if (vins.shown == MSG_ANIMS) {                 /* custom animations: play one once the window is gone */
            if (s >= 0 && s < canim_shown) { anim_pick = canim_page * 5 + s; vins.menu = M_ANIM; vins.timer = 0; }
            else if (s == canim_shown && canim_count > (canim_page + 1) * 5) { canim_page++; show(pl, MSG_ANIMS); vins.menu = M_WAIT; }
            else { show(pl, MSG_CUSTOM); vins.menu = M_WAIT; }            /* Back */
        } else if (vins.shown == MSG_FR_LIST) {               /* friendship: pick a villager */
            if (s >= 0 && s < fr_count && fr_map[s] != 0xff) { fr_slot = fr_map[s]; show(pl, MSG_FR_ONE); vins.menu = M_WAIT; }
            else if (s == fr_count - 1) {                     /* More... / Back */
                int n = 0; for (int k = 0; k < 10; k++) if (fr_vil(k)) n++;
                if ((fr_page + 1) * 5 < n) { fr_page++; show(pl, MSG_FR_LIST); }
                else show(pl, MSG_MORE);
                vins.menu = M_WAIT;
            }
        } else if (vins.shown == MSG_FR_ONE) {                /* friendship: set one villager's */
            static const u8 lv[4] = { 255, 200, 100, 0 };
            u8 *v = fr_vil(fr_slot);
            if (v && fr_get(v) >= 0) {
                if (s >= 0 && s <= 3) { fr_set(v, lv[s]); show(pl, MSG_FR_ONE); vins.menu = M_WAIT; }
                else { show(pl, MSG_FR_LIST); vins.menu = M_WAIT; }      /* Back */
            } else if (s == 0) { show(pl, MSG_FR_LIST); vins.menu = M_WAIT; }   /* Back; Done closes */
        } else if (vins.shown == MSG_SWITCHES) {
            switch (s) {
            case 0: vins.flags ^= DBG_NO_TAN;
                    show(pl, (vins.flags & DBG_NO_TAN) ? MSG_TAN_OFF : MSG_TAN_ON); vins.menu = M_STATUS; break;
            case 1: vins.flags ^= DBG_NOCLIP;
                    show(pl, (vins.flags & DBG_NOCLIP) ? MSG_WALLS_ON : MSG_WALLS_OFF); vins.menu = M_STATUS; break;
            case 2: music_vol = music_vol ? 0 : 10;
                    show(pl, music_vol ? MSG_MUSIC_ON : MSG_MUSIC_OFF); vins.menu = M_STATUS; break;
            default: show(pl, MSG_MORE); vins.menu = M_WAIT; break;       /* Back */
            }
        } else if (vins.shown == MSG_LOOKS) {
            static const u8 win[5] = { MSG_HAIR, MSG_HCOL, MSG_ECOL, MSG_TAN, MSG_FACE };
            if (s >= 0 && s <= 4) { vins.look_attr = s; vins.look_msg = win[s]; show(pl, win[s]); vins.menu = M_WAIT; }
            else if (vins.face_dirty) { vins.face_dirty = 0; looks_reload(pl); }   /* Done: show a new face */
        } else if (vins.shown == MSG_HANGOUT) {                 /* My place / Your place */
            if (s == 0 || s == 1) {
                if (!hangout_hour_ok()) { show(pl, MSG_HANG_LATE); vins.menu = M_STATUS; }
                else if (!hangout_check(interact_npc, s == 1)) { show(pl, MSG_HANG_NO); vins.menu = M_STATUS; }
                else {
                    hold_handoff();
                    if (hangout_set(interact_npc, interact_vil, s == 1)) { vins.menu = M_HANG; vins.timer = 0; }
                }
            } else hold_release();                                         /* Never mind */
        } else if (vins.shown == MSG_INTERACT) {
            if (s == 0) kiss_begin(interact_npc, interact_vil);
            else if (s == 1) { show(pl, MSG_HANGOUT); vins.menu = M_WAIT; }      /* Ask to hang out */
            else if (s == 3) {                                                  /* Compliment */
                hold_handoff();
                if (hangout_set(interact_npc, interact_vil, 3)) { vins.menu = M_HANG; vins.timer = 0; }
            }
            else if (s == 4) {                                                  /* Give top: "what is it?", then */
                if (!wear_has_tops()) { hold_release(); show(pl, MSG_NO_CLOTHES); vins.menu = M_STATUS; }
                else hang_start(interact_npc, interact_vil, 4);                 /* the pockets (kiss.c, wear.c) */
            }
            else if (s == 2) {                                                  /* Go for a walk: town only */
                if (!hangout_hour_ok()) { show(pl, MSG_HANG_LATE); vins.menu = M_STATUS; }      /* the walk borrows */
                else if (!village() || !hangout_check(interact_npc, 0)) { show(pl, MSG_HANG_NO); vins.menu = M_STATUS; }
                else {                                                          /* the visit's following */
                    hold_handoff();
                    if (hangout_set(interact_npc, interact_vil, 2)) { vins.menu = M_HANG; vins.timer = 0; }
                }
            }
            else hold_release();                                         /* Never mind: let the villager go */
        } else if (vins.shown == MSG_SPEED) {
            static const u8 mult[4] = { 2, 3, 4, 6 };        /* normal, 1.5x, 2x, 3x */
            if (s >= 0 && s <= 3) { speed_set(mult[s]); show(pl, MSG_SPEED_SET); vins.menu = M_STATUS; }
            else { show(pl, MSG_MORE); vins.menu = M_WAIT; }
        } else if (vins.shown == MSG_TAN && vins.look_msg == MSG_TAN) {
            static const u8 shade[5] = { 0, 4, 8, 12, 15 };  /* as Isabelle's menu */
            if (s >= 0 && s <= 4) { vins.look_value = shade[s]; vins.look_dir = 0; vins.menu = M_LOOK_APPLY; vins.timer = 0; }
            else { show(pl, MSG_LOOKS); vins.menu = M_WAIT; }
        } else if (vins.shown == vins.look_msg && vins.look_msg) {
            if (s == 0 || s == 1) {                          /* Next / Previous: change it on the player */
                if (vins.look_attr == 4) vins.face_dirty = 1;
                vins.look_dir = (s == 0) ? 1 : -1;
                vins.menu = M_LOOK_APPLY; vins.timer = 0;
            } else { show(pl, MSG_LOOKS); vins.menu = M_WAIT; }      /* Done: back to the parts list */
        } else if (vins.shown == MSG_BELLS) {
            if (s >= 0 && s <= 2) { give_bells(s); show(pl, MSG_BELLS_DONE); vins.menu = M_STATUS; }
            else { show(pl, MSG_MENU); vins.menu = M_WAIT; }        /* Back */
        }
        break;
    }
    case M_STATUS:
        if (window_done(pl)) { vins.menu = M_IDLE; if (vins.shown == MSG_NOTHING || vins.shown == MSG_HANG_LATE || vins.shown == MSG_HANG_NO) hold_release(); }
        break;
    case M_HANG:                                            /* hang out: talk to the villager once free */
        if (free_to_show(pl)) { hangout_talk(); vins.menu = M_IDLE; }
        else if (++vins.timer > 240) vins.menu = M_IDLE;
        break;
    case M_GIVE:
        item_giver_step();
        break;
    case M_UI:                                              /* the menu box is open (c_tab_req) */
        if (!vui_is_open()) {                               /* closed: B on the first page, or a page closed it */
            U32(MENU_FLAGS) &= ~0x18u;                      /* "the menu is gone": the tab bar's state 24 closes */
            vins.menu = M_IDLE;
            if (pend == PEND_GIVE) open_giver(pend_target, pend_search);   /* then what the page asked for */
            else if (pend == PEND_ANIM) { vins.menu = M_ANIM; vins.timer = 0; }
            pend = PEND_NONE;
        }
        break;
    case M_ANIM:
        if (free_to_show(pl)) { canim_play(pl + 0x1b4, anim_pick); vins.menu = M_IDLE; }
        else if (++vins.timer > 240) vins.menu = M_IDLE;
        break;
    case M_LOOK_APPLY:                                      /* change it once the player is idle, then wait for */
        if (vins.look_dir || vins.look_value >= 0) {        /* the model's parts to finish reloading */
            if (!free_to_show(pl)) { if (++vins.timer > 240) vins.menu = M_IDLE; break; }
            if (vins.look_dir) looks_step(pl, vins.look_attr, vins.look_dir);
            else looks_set(pl, vins.look_attr, vins.look_value);
            vins.look_dir = 0; vins.look_value = -1; vins.timer = 0;
            break;
        }
        if ((looks_busy(pl) || !free_to_show(pl)) && ++vins.timer < 240) break;
        show(pl, vins.look_msg); vins.menu = M_WAIT;
        break;
    case M_KBD:                                             /* keyboard requested; wait for it to exist */
        if (U32(SKB_INST)) { vins.skb = U32(SKB_INST); vins.menu = M_KBD_UP; }
        else if (++vins.timer > 300) vins.menu = M_IDLE;
        break;
    case M_KBD_UP:
        if (vins.skb && U8(SKB_CLOSE)) {                    /* Quit or Confirm: close it, as its parent would */
            void *k = (void *)vins.skb; vins.skb = 0;
            (*(void (**)(void *))(*(u32 *)k + 0x44))(k);
        }
        if (U32(SKB_INST) == 0) {
            U32(MENU_FLAGS) &= ~0x80u;          /* the keyboard's typing state sets this; its parent clears it */
            vins.menu = M_IDLE;
            if (*(volatile s32 *)(SKB_CFG + 0x138) == 2 && kbd_buf[0]) {
                search_items(kbd_buf);
                vins.menu = M_RESULTS; vins.timer = 0;
            }
        }
        break;
    case M_RESULTS:                                         /* once the tab bar is back: show the hits */
        if (!free_to_show(pl)) { if (++vins.timer > 300) vins.menu = M_IDLE; break; }
        if (vins.found == 0) { show(pl, MSG_NOT_FOUND); vins.menu = M_STATUS; }
        else if (vins.found_cat == vins.found) open_giver(0x7C, 1);
        else if (vins.found_cat == 0) open_giver(0x89, 1);
        else if (vui_ready()) { ui_start = &PG_WHERE; open_giver(VUI_TARGET, 0); }   /* where to look: the menu box */
        else { show(pl, MSG_WHERE); vins.menu = M_WAIT; }
        break;
    }
}

/* A very rare night-time chime in town: the island tour's balloon bonus jingle (SE_SYS_TOUR_BALLOON_SCORE_BONUS),
   out of nowhere. Rolled once a second (every 30 player frames), 20:00-5:00 in the town only: 1 in 7200, so about
   once per two hours of night play. Own RNG, so the game's random numbers are left alone. */
#define NIGHT_CHIME_SE   0x10004b7
#define NIGHT_CHIME_ODDS 7200
static u32 chime_rng;
static void night_chime(u8 *pl) {
    if (vins.frames % 30 || !village()) return;
    int h = ((signed char *)FN(0x2fb378, u8 *, void)())[7];
    if (h >= 5 && h < 20) return;                            /* 20:00-5:00 */
    if (!chime_rng) chime_rng = 0x9e3779b9u ^ vins.frames ^ *(u32 *)(pl + 0x14) ^ (*(u32 *)(pl + 0x1c) << 7);
    chime_rng ^= chime_rng << 13; chime_rng ^= chime_rng >> 17; chime_rng ^= chime_rng << 5;   /* xorshift32 */
    if (chime_rng % NIGHT_CHIME_ODDS == 0) snd_play(NIGHT_CHIME_SE, 0.0f);
}

/* Called instead of AcPlayer's execute; runs the stock one first. */
void hook_player_exec(void *actor) {
    if (kiss_ghost(actor)) *(u32 *)((u8 *)actor + 0x4fc + 0x2c) = 0;   /* no push from the villager (kiss.c) */
    player_exec_stock(actor);
    u8 *pl = player_get_local(4, 0);
    if ((u8 *)actor != pl) return;                          /* once per frame: the local player only */
    vins.frames++;
    if (vins.menu == M_IDLE) win_color = -1;
    if (talk_button_tick(pl)) {                             /* Interact tapped and the talk has ended */
        if (vins.menu == M_IDLE) {
            show(pl, interact_kiss ? MSG_INTERACT : MSG_NOTHING);
            vins.menu = interact_kiss ? M_WAIT : M_STATUS;
        } else hold_release();                              /* our window is busy: no interactions this time */
    }
    kiss_tick(pl);
    approach_tick(pl);                                      /* a villager comes over to chat (kiss.c) */
    buy_tick(pl);                                           /* Hold R + A at a villager's furniture (buy.c) */
    ai_emote_tick(pl);                                      /* the player's *blushes* in a chat (aichat.c) */
    wear_tick(pl);
    lean_tick(pl);
    canim_tick(pl);
    menu_tick(pl);
    bubble_tint();
    if (walk_msg && vins.menu == M_IDLE && free_to_show(pl)) { walk_msg = 0; show(pl, MSG_WALK_END); vins.menu = M_STATUS; }
    if ((vins.frames & 31) == 0 && village()) l1_pack();     /* keep the save copy of table tops current */
    if (village()) gyroid_tick();
    if (village()) letter_tick();                           /* villagers' Claude-written letters (aichat.c) */
    night_chime(pl);
    cave_tick(pl);
    stones_tick(pl);
    fish_tick(pl);
    wardrobe_tick();
    design_tick();
    sell_tick();
    konami_tick();                                          /* looks.c: the Contra code toggles debug mode */
}
