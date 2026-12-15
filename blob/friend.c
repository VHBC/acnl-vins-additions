/* Debug: view and set friendship with the town's villagers, with text made at run time.
   Messages whose stock text starts with "@V<n>" (SYS_Player labels 226/227, tools/build_sysplayer.py) get the
   text made here instead: the message window's call to LMS GetText (bl 0x1597e0 at 0x601f60) goes through
   c_gettext. Names come from the resident STR_NNpc_name the way the game names villagers (FUN_0056d874: ID ->
   Npc/Normal/ConstPack.bin entry -> label; the ID -> message index map is blob/npc_names.h). */
#include "game.h"
#include "npc_names.h"

#define VIL_SLOTS   ((u8 *)U32(0x95BF74) + 0x292A4)        /* 10 villager slots, 0x2518 bytes each */
#define rec_of      FN(0x309eb8 | 1, u8 *, void *, void *)   /* villager's record of a player (Thumb) */

u8 *fr_vil(int k) {
    if (!U32(0x95BF74) || k < 0 || k >= 10) return 0;
    u8 *v = VIL_SLOTS + k * 0x2518;
    return *(u16 *)(v + 0x2c) < NPC_NAME_COUNT ? v : 0;     /* 0xffff: nobody lives there */
}
static u8 *fr_rec(u8 *v) { return v && U32(0xAAF14C) ? rec_of(v, (u8 *)U32(0xAAF14C) + 0x55A6) : 0; }
int fr_get(u8 *v) {                                          /* 0..255, -1 = never met */
    u8 *r = fr_rec(v);
    return r ? ((r[0xB9] >> 1) | ((r[0xBA] & 1) << 7)) : -1;
}
int fr_set(u8 *v, int x) {
    u8 *r = fr_rec(v);
    if (!r) return 0;
    if (x < 0) x = 0;
    if (x > 255) x = 255;
    r[0xB9] = (u8)((r[0xB9] & 1) | ((x & 0x7f) << 1));
    r[0xBA] = (u8)((r[0xBA] & ~1) | (x >> 7));
    return 1;
}

/* ---- text building (UTF-16 with the game's tags) ------------------------------------------------- */
static u16 dyn[7][320]; static int dn;
static u16 *dp;
static void put_c(u16 c) { if (dn < 318) dp[dn++] = c; }
static void put_s(const char *s) { while (*s) put_c((u8)*s++); }
static void put_n(int x) {
    char b[8]; int i = 0;
    if (x < 0) { put_c('-'); x = -x; }
    do { b[i++] = (char)('0' + x % 10); x /= 10; } while (x && i < 7);
    while (i) put_c((u16)b[--i]);
}
const u16 *cvil_name_of_id(u32 id);                          /* villagers.c */
static void put_name(u8 *v) {                                /* the villager's name, tags skipped */
    u16 id = *(u16 *)(v + 0x2c);
    const u16 *cn = cvil_name_of_id(id);                     /* a custom villager borrowing this stock ID */
    if (cn && cn[0]) { for (int i = 0; i < 40 && cn[i]; i++) put_c(cn[i]); return; }
    void *mgr = (void *)U32(0x95debc);
    u32 r[3] = { 0x90a570, 0, 0 };
    if (id < NPC_NAME_COUNT && npc_name_idx[id] != 0xffff && mgr &&
        msg_get(mgr, r, (const char *)0x895cb8 /* "STR_NNpc_name" */, npc_name_idx[id]) && r[1]) {
        const u16 *s = (const u16 *)r[1];
        for (int i = 0; i < 40 && s[i]; i++) {
            if (s[i] == 0x0e) { i += 3 + s[i + 3] / 2; continue; }   /* tag: 0e group type len data */
            put_c(s[i]);
        }
        return;
    }
    put_s("Villager #"); put_n(id);
}
/* The villager's name into out (UTF-16, tags skipped), for the menu box (blob/vui.c). */
void vil_name(u8 *v, u16 *out, int cap) {
    u16 *odp = dp; int odn = dn;
    static u16 tmp[64];
    dp = tmp; dn = 0;
    if (v) put_name(v); else put_s("?");
    int n = 0;
    for (; n < dn && n < cap - 1 && n < 63; n++) out[n] = tmp[n];
    out[n] = 0;
    dp = odp; dn = odn;
}
void vil_name_id(u32 id, u16 *out, int cap) {               /* the same by villager ID */
    static u8 rec[0x30];
    *(u16 *)(rec + 0x2c) = (u16)id;
    vil_name(rec, out, cap);
}
static void put_choice(int n) {                               /* choice tag for n options; B picks the last */
    put_c(0x0e); put_c(15); put_c((u16)(n - 2 + 5)); put_c((u16)(2 * n));
    for (int i = 0; i < n; i++) put_c(0);
}

/* ---- the two windows ------------------------------------------------------------------------------ */
int cvil_town_full(void); int cvil_status(int i);              /* villagers.c */
int fr_page, fr_slot;
int cv_page, cv_shown, cv_pick, cv_result, who_page, who_count, who_more; u8 who_map[6];   /* villagers windows */                                         /* list page; villager slot of the detail window */
u8 fr_map[6]; int fr_count;                                   /* list window: option -> slot (0xff = More/Back) */
static int fr_list_slots(int *out) {
    int n = 0;
    for (int k = 0; k < 10; k++) if (fr_vil(k)) out[n++] = k;
    return n;
}
static const u16 *fr_text(int which) {
    dp = dyn[which]; dn = 0;
    if (which == 0) {                                         /* list */
        int all[10], n = fr_list_slots(all);
        int first = fr_page * 5, more = n > first + 5;
        if (first >= n) { fr_page = 0; first = 0; more = n > 5; }
        int shown = n - first < 5 ? n - first : 5;
        put_s("Whose friendship? (Best friends\nfrom 200, the most is 255.)");
        put_choice(shown + 1);
        fr_count = shown + 1;
        for (int i = 0; i < shown; i++) {
            u8 *v = fr_vil(all[first + i]); int f = fr_get(v);
            fr_map[i] = (u8)all[first + i];
            put_c('\n'); put_name(v); put_s(" (");
            if (f < 0) put_s("not met"); else put_n(f);
            put_c(')');
        }
        fr_map[shown] = 0xff;
        put_s(more ? "\nMore..." : "\nBack");
    } else if (which == 3) {                                  /* custom animations (blob/anim.c) */
        extern int canim_count, canim_page, canim_shown; const char *canim_name(int k);
        int first = canim_page * 5;
        if (first >= canim_count) { canim_page = 0; first = 0; }
        int shown = canim_count - first < 5 ? canim_count - first : 5;
        int more = canim_count > first + 5;
        if (!canim_count) put_s("No custom animations found.\n(romfs/Vins/Anim/*.bcres)");
        else put_s("Play which animation?\n(Walk to stop a looping one.)");
        put_choice(shown + 1);
        canim_shown = shown;
        for (int i = 0; i < shown; i++) {
            const char *n = canim_name(first + i);
            put_c('\n');
            for (int c = 0; n[c] && c < 24; c++) put_c((u8)n[c]);
        }
        put_s(more ? "\nMore..." : "\nBack");
    } else if (which == 4) {                                  /* custom villagers (blob/villagers.c) */
        extern int cvil_count; const u16 *cvil_name(int i);
        int first = cv_page * 5;
        if (first >= cvil_count) { cv_page = 0; first = 0; }
        int shown = cvil_count - first < 5 ? cvil_count - first : 5;
        int more = cvil_count > first + 5;
        if (!cvil_count) put_s("No custom villagers found.\n(romfs/Npc/Custom/)");
        else put_s("Which custom villager should\nmove in?");
        put_choice(shown + 1);
        cv_shown = shown;
        for (int i = 0; i < shown; i++) {
            const u16 *n = cvil_name(first + i);
            int st = cvil_status(first + i);
            put_c('\n');
            for (int c = 0; n[c] && c < 15; c++) put_c(n[c]);
            if (st) put_s(st == 1 ? " (in town)" : " (moving in)");
        }
        put_s(more ? "\nMore..." : "\nBack");
    } else if (which == 5) {                                  /* the resident they replace */
        int all[10], n = fr_list_slots(all);
        int room = !cvil_town_full();                              /* room in town: the empty plot first */
        int first = who_page * 5 - (room && who_page ? 1 : 0);    /* (it takes a place on the first page) */
        if (first >= n) { who_page = 0; first = 0; }
        int plot = room && who_page == 0;
        int per = plot ? 4 : 5;
        int shown = n - first < per ? n - first : per;
        who_more = n > first + per;
        put_s(plot ? "Move into the empty plot, or\nreplace someone?" : "Who moves out to make room?");
        put_choice(shown + plot + 1);
        who_count = shown + plot + 1;
        if (plot) { who_map[0] = 0xfe; put_s("\nThe empty plot (tomorrow)"); }
        for (int i = 0; i < shown; i++) {
            who_map[i + plot] = (u8)all[first + i];
            put_c('\n'); put_name(fr_vil(all[first + i]));
        }
        who_map[shown + plot] = 0xff;
        put_s(who_more ? "\nMore..." : "\nBack");
    } else if (which == 6) {                                  /* the replacement's result */
        if (cv_result == 3) put_s("They'll move into the empty plot\ntomorrow. Save, then come back.");
        else if (cv_result == 0) put_s("Done! Go into a building and\nback out to meet them.");
        else if (cv_result == 1) put_s("Every villager of that species\nis already in use.");
        else if (cv_result == 4) put_s("Someone is already moving in.\nTry again once they arrive.");
        else if (cv_result == 5) put_s("They already live here (or are\nmoving in).");
        else put_s("That didn't work.");
    } else if (which == 2) {                                  /* a walk ended (blob/kiss.c walk_end) */
        extern u8 *walk_msg_vil;
        put_s("You had a lovely walk with ");
        if (walk_msg_vil && *(u16 *)(walk_msg_vil + 0x2c) < NPC_NAME_COUNT) put_name(walk_msg_vil); else put_s("your friend");
        put_s(".");
    } else {                                                  /* one villager */
        u8 *v = fr_vil(fr_slot); int f = fr_get(v);
        if (!v) { put_s("That villager has moved away."); put_choice(2); put_s("\nBack\nDone"); }
        else if (f < 0) {
            put_name(v); put_s(" hasn't met you yet.");
            put_choice(2); put_s("\nBack\nDone");
        } else {
            put_name(v); put_s("'s friendship: "); put_n(f); put_s(" / 255");
            put_choice(5);
            put_s("\nMax (255)\nBest friends (200)\nFriends (100)\nStrangers (0)\nBack");
        }
    }
    put_c(0);
    return dyn[which];
}

/* bl 0x1597e0 at 0x601f60 (guarded): LMS GetText for the message window. */
const u16 *c_gettext(void *msbt, int idx) {
    const u16 *t = FN(0x1597e0, const u16 *, void *, int)(msbt, idx);
    if (t && t[0] == '@' && t[1] == 'V' && t[2] >= '0' && t[2] <= '6') return fr_text(t[2] - '0');
    return t;
}
