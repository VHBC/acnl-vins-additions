/* Balloon presents: any furniture, and a debug fly-by.

   Balloons belong to ModuleVillage (BsVillageBalloonMgr, profile 0xF0; AcBalloon, profile 0xF1). Every 300 frames at
   minutes ending in 4 the manager rolls for one; a popped balloon drops present 0x2036. Opening that present is
   the pockets' action FUN_0019dd90: it fills a bit list with FUN_002fc2a4(bits, 0x12) - the Item.bin +0x0d group
   0x12, the balloon set - or, once all of that is collected, now and then group 0xb4 or the store's stock (mode 8),
   and picks one with FUN_002fea2c (c_item_pick, items.c). build_mod.py sends it to c_balloon_list every time:
   every piece of furniture the game would let you sell or trade (Item.bin +0x1c bit 7 clear, which leaves out the
   event and special sets), with the game's own regional rule (+0x1b bit 0) - the older games' pool. The list is
   broad, so custom pieces with "gifts" join it as in other gift picks.

   The manager (u8 *) is at 0x94edc4, written by its create (Village +0x1190) and never cleared, so it is only
   trusted in town with the module where its vtable says: Village's text base = vtable - 0x20bbc. Fields: +0x594
   a balloon is out (cleared by AcBalloon's teardown, Village +0x1a0dc), +0x595 what it carries (0 present,
   1 silver slingshot, 2 golden slingshot, 3 sky egg). The start position comes from Village +0x12424
   (a random town edge at a random height above the ground); the actor is made by FUN_0057b9dc. */
#include "game.h"

#define ITEM_BIN     (*(u8 *volatile *)(0xa1838c + 4))
#define BALLOON_MGR  (*(u8 *volatile *)0x94edc4)
#define VILLAGE_VT   0x20bbc                                  /* the manager's vtable in ModuleVillage */
#define VILLAGE_POS  0x12424                                  /* FUN(mgr, float pos[3]): a start position */
#define item_list_group FN(0x2fc2a4, void, u32 *, u32)
#define actor_spawn  FN(0x57b9dc, void, u32, void *, u32, float *, u32)   /* (profile, parent, arg, pos, 0) */
int village(void);                                            /* layer1.c: town rooms */

void c_balloon_list(u32 *bits, u32 group) {                  /* at 0x19ded8: bl FUN_002fc2a4(bits, 0x12) */
    u8 *base = ITEM_BIN;
    if (!base) { item_list_group(bits, group); return; }
    int region = *(u8 *)(FN(0x2fae84, u8 *, void)() + 0x6214e) >> 4;
    for (u32 i = 0x29DF - 0x2000; i <= 0x30CB - 0x2000; i++) {
        const u8 *r = base + i * 30;
        if (r[0xa] != 5 || (r[0x1c] & 0x80) || (region && (r[0x1b] & 1))) continue;
        bits[i >> 5] |= 1u << (i & 31);
    }
}

/* debug: a balloon with a present now. -> 1 sent, -1 one is already out, -2 not a town room, -3 the town has no
   balloon manager (never created), -4 the manager pointer does not lead to ModuleVillage. One at a time: the
   manager tracks one (+0x594, "the balloon" at 0x94edcc), and two at once crash the game. */
int balloon_summon(void) {
    u8 *m = BALLOON_MGR;
    if (!village()) return -2;
    if (!m) return -3;
    u32 vt = U32(m), base = vt - VILLAGE_VT;
    u32 magic = vt < 0x100000 || (vt & 3) ? 0 : U32(base + 0x80);    /* "CRO0", "FIXD" once linked */
    if ((magic != 0x304f5243 && magic != 0x44584946) || U32(base + VILLAGE_POS) != 0xE92D4070) return -4;
    if (m[0x594]) return -1;
    float pos[3] = { 0, 0, 0 };
    FN(base + VILLAGE_POS, void, void *, float *)(m, pos);
    m[0x594] = 1;
    m[0x595] = 0;
    actor_spawn(0xF1, m, 0, pos, 0);
    return 1;
}
