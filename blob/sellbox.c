/* The sell box beside Re-Tail: what goes in overnight comes back as Bells in the bank, and Reese says so.

   The box is a custom piece of the storage class (tools/build_sellbox.py), written into the town map once beside the Re-Tail building, so
   the town's own displayed furniture path shows it from then on. A on it reaches c_chest_event, which lets the chest go again and calls
   sell_begin. It opens the way the item giver does (blob/main.c): the tab bar stops the player (mode 7, so no villager walks up mid-sale), takes
   the tabs and map down, asks c_tab_req for the menu, and brings them back when MENU_FLAGS 8 and 0x10 go; sell_done clears those. If the tabs are
   parked out for some reason the screen is free already, so S_OPEN stops the player and asks directly, and bottom_up brings them back. The screen is the stock picker Reese uses: BsMenuItemSelect, menu 0xa, several at a time (FUN_006d3bd4 clears G+0x28 and sets
   G+0x1a, the object's +0xa1e8), with her filter FUN_0017648c. While it is up the marked pockets are the u16 at the object's +0x5a, and our
   line on the top screen (blob/vui.c, vsell.arc, kept small: VRAM is nearly full in town) adds them up. Confirm leaves that mask at G+0x28 (0x94fd34) and 1 in 0x94fd2b;
   the game only copies the items elsewhere, so they are taken from the pockets here. A confirm needs the callback at 0x94fd84 to give 0x248.
   The items go at once and the box keeps only the Bells owed, fixed then: Reese's price FUN_007696b4(item, 1) (a quarter of the base price,
   doubled for her item of the day, the town's ordinance on top, negative for what she charges to dump) less a fifth. So the total on screen
   is what is paid, and what she would not pay for is greyed out in sell_filter. One box per player of the save, saved beside the save. Paid
   the first time a local player is in town on a later day, into the bank (FUN_00305a40), and the amount waits for Reese (NPC_Recycle_In,
   tools/build_reese.py). */
#include "game.h"

#define SELL_ITEM    (0x372a + 1498)                         /* tools/build_sellbox.py SLOT */
#define EMPTY        0x7ffe
#define RETAIL       0x58
#define MAGIC        0x324c5356                              /* "VSL2" */
#define PATH         "/vins_sellbox.dat"
#define save_write   FN(0x1b8e44, int, const char *, int, const void *, u32, int)
#define save_read    FN(0x1b8b74, int, const char *, int, void *, u32)
#define player_block FN(0x2fb94c, u8 *, void)
#define local_index  FN(0x2ff8b0, int, int)
#define item_price   FN(0x7696b4, int, const u32 *, int)
#define cur_map      FN(0x6a5e34, void *, void)
#define item_at      FN(0x2feb00, u32 *, void *, int, int, int)
#define date_now     FN(0x56c45c, void, void *)
#define pocket_item  FN(0x724424, u32 *, u8 *, int, int)
#define pocket_set   FN(0x2bf9cc, void, u8 *, int, const u32 *, int, int)
#define POCKETS      0x6bd0
#define MENU_NOW     (*(volatile u32 *)0x98c500)
#define MENU_STATE   (*(volatile u8 *)(0x94fd0c + 2))
#define MARKED       (*(volatile u16 *)0x94fd34)
#define CHOSEN       (*(volatile u8 *)0x94fd2b)
#define CONFIRM      (*(volatile u32 *)0x94fd84)
#define menu_free    FN(0x6d1d40, int, void)
#define grey_mask    FN(0x6d1f78, u32, void *)
#define open_picker  FN(0x6d3bd4, void, u32, u32, u32)
#define reese_filter FN(0x17648c, u32, const u32 *, int)
#define PICKER       0xa
int sell_tab_open(void);                                     /* blob/main.c */
void bottom_up(void);                                        /* blob/layer1.c */
#define TAB_IDLE     0x6d5430                                /* tab bar state 3 */
#define TAB_PARKED   0x6d5128                                /* state 0: tabs out, nothing to do */
int sell_ui_start(void); void pot_ui_show(int on); void pot_ui_stop(void);
u8 *pot_ui_text(const char *name); void pot_ui_say(u8 *tb, const u16 *s);
void vui_put(u16 *out, int cap, const char *s); void vui_cat(u16 *out, int cap, const char *s); void vui_cat_n(u16 *out, int cap, int n);
int village(void);
void sell_spawn(int x, int y, u32 item, int rot); void sell_remove(int x, int y);   /* blob/outdoor.c */

static struct {
    u32 magic;
    struct { u32 day[2]; int owed, reese; } box[4];          /* reese: paid, not told yet */
} sb __attribute__((aligned(8)));
int sell_dx = -2, sell_dy = -1;                              /* from Re-Tail's tile: along its left wall */
#define SELL_ROT 3                                           /* facing west: tiles y and y + 1 (the footprint table, rotation 3) */
int sell_paid;                                               /* the last payout, for reading over RPC */
enum { S_IDLE, S_OPEN, S_TAB, S_MENU, S_BACK };
static int state, seen, shown_mask, wait, settle, direct;
static u8 *sell_seen;                                        /* the map this visit's placement was for */

int sell_is(u32 id) { return (id & 0x7fff) == SELL_ITEM; }

static void today(u32 *d) {
    u8 t[16];
    t[6] = t[7] = 0;
    date_now(t);
    d[0] = *(u32 *)t; d[1] = t[4] | t[5] << 8;
}
static int worth(const u32 *item) {
    int p = item_price(item, 1);
    if (p <= 0) return 0;
    p = p * 4 / 5;
    return p ? p : 1;
}
static u32 sell_filter(const u32 *item, int lock) { return reese_filter(item, lock) || !worth(item); }
static int sell_ok(void) { return 0x248; }                   /* the picker's confirm: nothing refused */
/* The lid: the chest's main state, 2 opening and 0 closing, as FUN_004e8d5c asks for it (the class's vt+0x98, Ftr FUN_00b9a164). Being
   storage kind 0x1a it plays the animation in the model, tools/build_sellbox.py. */
static u8 *chest;
static void chest_state(int s) { if (chest) (*(int (**)(u8 *, int, int, int))(*(u32 *)chest + 0x98))(chest, s, -1, -1); }
void sell_begin(u8 *actor) {                                 /* A on the box (blob/layer1.c) */
    if (state != S_IDLE) return;
    chest = actor;
    chest_state(2);
    sell_ui_start();                                         /* the label loads meanwhile */
    state = S_OPEN; wait = 0; settle = 0; direct = 0;
}
int sell_request(void) {                                     /* c_tab_req: bottom screen free, the tab bar is asking */
    CONFIRM = (u32)sell_ok;
    CHOSEN = 0;
    open_picker(grey_mask(sell_filter), PICKER, *(volatile u32 *)0x94fd7c);
    if (MENU_STATE != 2) { CONFIRM = 0; return 0; }
    state = S_MENU; seen = 0; shown_mask = -1; wait = 0;
    return 1;
}
static int show_total(int mask, u8 *pockets) {               /* -> 0 the label is not loaded yet */
    static u16 text[32];
    u8 *pane = pot_ui_text("T_total");
    char num[16];
    int total = 0, at = sizeof num - 1, digits = 0;
    if (!pane) return 0;
    for (int i = 0; i < 16; i++) if (mask & (1 << i)) total += worth(pocket_item(pockets, i, 0));
    num[at] = 0;
    do {
        if (digits && digits % 3 == 0) num[--at] = ',';
        num[--at] = '0' + total % 10;
        total /= 10; digits++;
    } while (total);
    vui_put(text, 32, "Worth ");
    vui_cat(text, 32, num + at);
    vui_cat(text, 32, " Bells tomorrow");
    pot_ui_say(pane, text);
    pot_ui_show(2);
    return 1;
}
static void deposit(u8 *block, int slot, int mask) {
    u8 *pockets = block + POCKETS;
    u32 none = EMPTY;
    int any = 0;
    for (int i = 0; i < 16; i++) {
        if (!(mask & (1 << i))) continue;
        sb.box[slot].owed += worth(pocket_item(pockets, i, 0));
        pocket_set(pockets, i, &none, 0, 0);
        any = 1;
    }
    if (any) today(sb.box[slot].day);
}
static void sell_done(u8 *block, int slot, int sold) {
    pot_ui_stop();
    if (sold && CHOSEN == 1) deposit(block, slot, MARKED);
    CONFIRM = 0;
    chest_state(0);
    chest = 0;
    if (direct) bottom_up();
    else U32(MENU_FLAGS) &= ~0x18u;                          /* "the menu is gone": tabs, map and the player come back */
    state = S_BACK; wait = 0;
}
static u32 tab_state(void) {
    u8 *mgr = *(u8 **)0x94fd3c, *tab = mgr ? *(u8 **)(mgr + 0x1e0) : 0;
    return tab ? *(u32 *)(tab + 0x20) : 0;
}
static void sell_open_step(void) {
    if (++wait > 300) {                                      /* never got there: put back what is ours */
        pot_ui_stop();
        chest_state(0);
        chest = 0;
        if (tab_state() == TAB_PARKED) bottom_up();
        if (mode_active(7, 0) && tab_state() != TAB_PARKED) FN(0x52c698, void, void)();
        state = tab_state() == TAB_PARKED ? S_BACK : S_IDLE;
        wait = 0;
        return;
    }
    if (mode_active(0xe, 0) && !mode_active(7, 0)) { settle = 0; return; }   /* the check is still ending */
    if (++settle < 4) return;                                /* the flip comes just after it */
    u32 at = tab_state();
    if (at == TAB_IDLE) {
        if (sell_tab_open()) { state = S_TAB; wait = 0; }
    } else if (at == TAB_PARKED && (U32(MENU_FLAGS) & 4) && menu_free()) {
        if (!mode_active(7, 0)) { player_stop(0x8b); return; }
        if (sell_request()) direct = 1;
    }
}
static void sell_step(u8 *block, int slot) {
    if (state == S_OPEN) { sell_open_step(); return; }
    if (state == S_TAB) {                                    /* the tab bar never got there: nothing to undo but the label */
        if (++wait > 400) { pot_ui_stop(); chest_state(0); chest = 0; state = S_IDLE; }
        return;
    }
    if (state == S_BACK) {                                   /* the player goes once the tabs are in; no press until then */
        if (tab_state() == TAB_IDLE || ++wait > 240) {
            if (mode_active(7, 0)) FN(0x52c698, void, void)();
            state = S_IDLE;
        }
        return;
    }
    if (sell_ui_start() == 3) pot_ui_stop();                 /* no label, still a working screen */
    if (MENU_NOW) {
        int mask = *(u16 *)((u8 *)MENU_NOW - 0x14 + 0x5a);
        seen = 1;
        if (mask != shown_mask && show_total(mask, block + POCKETS)) shown_mask = mask;
    } else if (seen) {
        if (menu_free()) sell_done(block, slot, 1);
    } else if (MENU_STATE != 3 && ++wait > 600) {
        if (MENU_STATE == 2) MENU_STATE = 1;                 /* cancel a request that never spawned */
        sell_done(block, slot, 0);
    }
}
static void pay(u8 *block, int slot) {
    int total = sb.box[slot].owed;
    if (total) bank_add(block, total);
    sell_paid = total;
    sb.box[slot].reese += total;
    sb.box[slot].owed = 0;
}
static void place(void) {
    void *map = cur_map();
    u8 *save = *(u8 **)0x95bf74;
    if (!map || !save) return;
    int bx = -1, by = -1;
    for (int i = 0; i < 58; i++) {
        const u8 *e = save + 0x4be88 + i * 4;
        if (*(const u16 *)e == RETAIL) { bx = e[2]; by = e[3]; break; }
    }
    if (bx < 0) return;
    static const signed char tries[][2] = { {0, 0}, {-1, 0}, {0, -1}, {-1, -1} };
    int there = 0;
    for (u32 i = 0; i < sizeof tries / sizeof tries[0]; i++) {
        int x = bx + sell_dx + tries[i][0], y = by + sell_dy + tries[i][1];
        u32 *it = item_at(map, x, y, 0);
        if (it && sell_is(*it)) there = 1;
    }
    for (int y = by - 4; y <= by + 6; y++) for (int x = bx - 8; x <= bx + 8; x++) {   /* one left at an earlier spot */
        int mine = 0;
        for (u32 i = 0; i < sizeof tries / sizeof tries[0]; i++)
            if (x == bx + sell_dx + tries[i][0] && y == by + sell_dy + tries[i][1]) mine = 1;
        u32 *it = item_at(map, x, y, 0);
        if (it && sell_is(*it) && !mine) sell_remove(x, y);
    }
    if (there) return;
    for (u32 i = 0; i < sizeof tries / sizeof tries[0]; i++) {
        int x = bx + sell_dx + tries[i][0], y = by + sell_dy + tries[i][1];
        u32 *it = item_at(map, x, y, 0), *next = item_at(map, x, y + 1, 0);
        if (it && next && (*it & 0xffff) == EMPTY && (*next & 0xffff) == EMPTY) {   /* (the piece's init writes the filler) */
            *it = (SELL_ITEM | 0x8000) | (u32)SELL_ROT << 30;   /* rotation: the item's top two bits */
            sell_spawn(x, y, SELL_ITEM | 0x8000, SELL_ROT);
            return;
        }
    }
}
void sell_tick(void) {
    if (!village() || FN(0x305f2c, int, void)() == 3 || FN(0x2fc900, int, void)()) return;
    u8 *map = cur_map();
    if (map != sell_seen) { sell_seen = map; place(); }
    int slot = local_index(4);
    u8 *block = player_block();
    if (slot < 0 || slot > 3 || !block) return;
    if (state != S_IDLE) { sell_step(block, slot); return; }
    u32 d[2];
    today(d);
    if ((sb.box[slot].day[0] || sb.box[slot].day[1]) && (d[0] != sb.box[slot].day[0] || d[1] != sb.box[slot].day[1])) {
        pay(block, slot);
        sb.box[slot].day[0] = sb.box[slot].day[1] = 0;
    }
}
void sell_save(void) {
    sb.magic = MAGIC;
    save_write(PATH, 0, &sb, sizeof sb, 0);
}
void sell_load(void) {
    state = S_IDLE; sell_seen = 0; chest = 0;
    if (save_read(PATH, 0, &sb, sizeof sb) == 1 && sb.magic == MAGIC) return;
    for (int p = 0; p < 4; p++) {
        sb.box[p].day[0] = sb.box[p].day[1] = 0;
        sb.box[p].owed = sb.box[p].reese = 0;
    }
}
/* Reese, when you come in (NPC_Recycle_In, event 7 0x7030): anything paid since? In her own way of printing Bells: text slot 4.12 #0
   (Insert +8), filled by the game's number setter FUN_005e32a0(slot, value, digits), which puts in the commas. */
int sell_reese(u8 *recept) {
    int slot = local_index(4), n = slot >= 0 && slot < 4 ? sb.box[slot].reese : 0;
    u8 *chain = *(u8 **)(recept + 0x80), *ctx = chain ? *(u8 **)(chain + 4) : 0;
    u8 *h = ctx ? *(u8 **)(ctx + 0x354) : 0, *insert = h ? *(u8 **)(h + 4) : 0;
    if (n > 0 && insert) {
        FN(0x5e32a0, void, u8 *, int, int)(insert + 8, n, 10);
        sb.box[slot].reese = 0;
        CHOSEN = 1;
    } else CHOSEN = 0;
    return 1;
}
