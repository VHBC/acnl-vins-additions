/* Talking with a villager through Claude: hold R and press A on a villager.
   The talk runs the branch tools/build_aichat.py adds to NNPC_ApB_Nickname: a greeting, then flow EVENTs and
   BRANCH 0x60 nodes answered here, with ai_bridge doing the work (the PC build's native/villager_chat.cpp: a text
   box over the game for the player's line, Claude Code for the answer):
     EVENT 0xF0  ask: the text box is up until the player sends or cancels (2 = still open)
     BRANCH 0x6b 1 = a line was sent
     "Hmm..." then EVENT 0xF1  wait: until the answer is in (2 = still answering)
     BRANCH 0x6a / 0x69  the answer's pages in the villager's own speech bubble (insert tag 5.0, a message per mood)
     "Anything else?" [Say something -> ask again / That's all! -> BRANCH 0x68 end]
   Flow EVENT ids 0xF0..0xF3 reach c_flow_event through the hook on the IFlowRecept event dispatcher 0x5d908c
   (build_mod.py, slot 128). The chat only starts when ai_bridge(READY) says it can (the recomp's native bridge, with
   the chat switched on): otherwise holding R is a normal talk.
   It works wherever a resident is: in town and in its own home through the flow pick FUN_00634e58 (kiss.c
   c_npc_talkflow), visiting the player's house or out on Main Street through the talk's start (kiss.c c_talk_start).
   The chat's message windows use frame 7 of msg_win_win_color.bclan: Claude colours (c_win_color, tools/build_msgwin.py). */
#include "game.h"

#define P_CHAT   0x6c   /* entry: 1 = this talk is a chat (R was held when it started) */
#define P_SEND   0x6b   /* after the text box: 1 = a line was sent, 0 = cancelled */
#define P_READY  0x6a   /* 1..12 = a page with that mood, 0 = (still answering), 13 = nothing */
#define P_PAGE   0x69   /* after a page: 0 = the answer is done, 1..12 = the next page with that mood */
#define P_END    0x68   /* the player said goodbye */
#define P_GIFT   0x6d   /* after the reply: 1 = the villager hands over the gift it gave (EVENT 0x17 next) */
#define P_GIVEN  0x6e   /* after the hand-over: the gift is in the pockets (else the blob puts it there) */
#define EV_ASK   0xF0
#define EV_WAIT  0xF1
#define MOODS    12

#define PAD_R      0x4000                               /* sead pad held bits (+0x110): L 0x2000, R 0x4000 */
#define WORD_VIEW  0x90a538                             /* script::Word over a u16 buffer (FUN_003083bc's vtable):
                                                           {vtable, buffer, capacity} */
#define NAME_WORD  0x90a3e8                             /* the tag 5.0 holder's class: a Word with an inline buffer of
                                                           9 (an 8-letter nickname; FUN_0081e8d0) */
#define TEXT_SLOT  0x1904                               /* insert + 0x1904 = the tag 5.0 holder */
#define PAGE_MAX   200                                  /* 3 lines of the narrowest letters (56 a line) + 2 breaks + 0 */

enum { AI_BEGIN, AI_SEND, AI_POLL, AI_END, AI_ASK, AI_WAIT, AI_READY, AI_GIFT, AI_LETTER, AI_LETTER_DONE, AI_APPROACH,
       AI_LETTER_NOW, AI_EMOTE };
#define SE_GIFT    0x010003ce                           /* SE_SYS_BALLOON_ITEM_GET: the gift lands in the pockets */
#define pocket_free FN(0x7241b0, int, void *)           /* a free pocket's index, -1 = full (layer1.c) */

#define AI_FRAME   7                                    /* msg_win_win_color.bclan frame 7 = Claude colours
                                                           (tools/build_msgwin.py) */

u8 *ai_npc;                                  /* the villager being chatted with */
static int ai_sent;                          /* the last text box sent a line */
static int ai_look;                          /* message windows in the chat's colours: 1 = on, 2 = one more (bye) */
static u32 ai_tinted;                        /* the window whose text has the chat colours */
static u16 ai_page[PAGE_MAX], ai_text[PAGE_MAX], ai_name[24];
static u32 ai_view[3];                       /* {vtable, buffer, capacity}: what the insert copies from */
static u32 ai_slot, ai_slot_buf, ai_slot_cap;   /* the tag 5.0 holder lent ai_text, and its own buffer */

void vil_name(u8 *v, u16 *out, int cap);    /* friend.c */
u8 *fr_vil(int k);                           /* friend.c: the k-th resident's save slot, 0 = nobody lives there */

u32 gift_pick(u16 *name, int cap);          /* main.c: a modest random item and its name */
int ai_bridge(int op, u16 *buf, int cap, u8 *slot);

/* What the native bridge reads at BEGIN (native/villager_chat.cpp; keep the layout): the town's residents, so a
   villager knows the neighbours (gossip), 52 bytes each; then a gift the villager could give today (0 = none) and
   whether the pockets are full (then the villager only says so: the user's rule, 2026-11-08). The bridge decides with
   Claude whether it's given, and keeps the daily limits. */
typedef struct { u8 *slot; u16 name[24]; } ai_resident;
static struct {
    ai_resident town[10];                    /* +0 */
    u32 gift;                                /* +520: item id */
    u16 gift_name[40];                       /* +524 */
    u32 pockets_full;                        /* +604 */
    u32 came;                                /* +608: the villager walked up to the player (kiss.c): it speaks first */
    u32 place;                               /* +612: where the chat is: 0 out in town, 1 the villager's own home,
                                                2 the player's house (it is visiting), 3 Main Street and its shops */
} ai_info;
static int ai_came;                          /* this chat's villager came over: its opening line is the first answer */
static int ai_opener;                        /* ... not shown yet (after it the player answers: B_GIFT 2 -> ASK) */
int ai_came_talk;                            /* the talk of a villager-started chat has begun (kiss.c approach_tick) */

/* The gift's hand-over is the game's own: the talk's TalkDemo (recept + 0x118, FUN_0023623c) runs state 3 for flow
   EVENT 0x17 param 0 (tools/build_aichat.py GIVE): the villager turns to the player, takes out the item at
   TalkDemo + 0x18 and hands it over (trans_pass1), and the player takes it (FUN_0018f70c). */
#define DEMO_ITEM   0x130                               /* recept + 0x118 + 0x18: the item it hands over */
#define pocket_item FN(0x724424, u32 *, u8 *, int, int) /* (pockets, slot, 0) -> the slot's item */
static u32 ai_gift;                                     /* the gift being handed over */
static int ai_gift_had;                                 /* how many of it were in the pockets before */

static int pocket_count(u32 id) {
    u8 *p = save_selected();
    if (!p || !save_block_ok(p + 0x55A6)) return 0;
    int n = 0;
    for (int i = 0; i < 16; i++) {
        u32 *it = pocket_item(p + 0x6BD0, i, 0);
        if (it && (*it & 0x7fff) == (id & 0x7fff)) n++;
    }
    return n;
}

/* B_GIFT: the villager gave its gift in the answer: the TalkDemo gets it, EVENT 0x17 next hands it over */
static int ai_gift_start(u8 *recept) {
    u32 id = (u32)ai_bridge(AI_GIFT, 0, 0, 0);
    if (!id || id > 0xffff) return 0;
    item_make((u16 *)(recept + DEMO_ITEM), id);
    recept[DEMO_ITEM + 8] = 0;                          /* TalkDemo + 0x20: an item (not Bells) */
    ai_gift = id;
    ai_gift_had = pocket_count(id);
    return 1;
}

/* ---- letters (the user's request, 2026-11-09) ----
   A villager's Claude-written letter (native/villager_chat.cpp writes it after a chat, due the next game day) is
   sent the way the game sends its villagers' letters (FUN_001119ac): a stock letter of the villager's personality,
   filled by the game (sender, receiver, stationery: FUN_0030dfa0), our texts over its greeting (+0x68; the player's
   name goes at +0x26e), body (+0xaa) and signature (+0x22c), then posted (FUN_0030da04, mode 1: the mailbox, else the
   post office). Checked against a real letter in a save: greeting "Howdy, !" with the name at 7. */
#define L_GREETING  0x68
#define L_BODY      0xaa
#define L_SIGN      0x22c
#define L_NAMEPOS   0x26e
#define MAIL_PREFIX 0x881168                            /* char *[8]: the personalities' mail file prefixes */
typedef struct { u32 vid, namepos; u16 greeting[33], body[193], sign[33]; } ai_letter_t;   /* LETTER's (526 bytes) */
/* (on the stack, like the game's own letter in FUN_001119ac: the blob's bss region is full) */

static void put16(u8 *dst, const u16 *src, int cap) {
    int i = 0;
    for (; src[i] && i < cap - 1; i++) ((u16 *)dst)[i] = src[i];
    for (; i < cap; i++) ((u16 *)dst)[i] = 0;
}

static int ai_post(u8 *v, const ai_letter_t *l) {
    u8 *p = save_selected();
    if (!p || !save_block_ok(p + 0x55A6)) return 0;
    u32 mail[0x280 / 4];
    char file[40];
    int pers = FN(0x2fe4c0, int, u8 *)(v) & 7;
    u32 paper = 0;                                      /* the personality's stationery (an item) */
    FN(0x30ddc0, void, u32 *, int)(&paper, pers);
    char *f = file;
    const char *s;
    for (s = "Mail_"; *s; ) *f++ = *s++;
    for (s = ((const char **)MAIL_PREFIX)[pers]; *s && f < file + 20; ) *f++ = *s++;
    for (s = "_SendNormal"; *s; ) *f++ = *s++;
    *f = 0;
    u8 *m = (u8 *)mail;
    FN(0x2ff368, int, u8 *)(m);
    int ok = FN(0x30dfa0, int, u8 *, const char *, int, u8 *, u8 *, u32 *, void *)(m, file, 1, v, p + 0x55A6, &paper, 0);
    if (ok) {
        put16(m + L_GREETING, l->greeting, 33);
        m[L_NAMEPOS] = (u8)l->namepos;
        put16(m + L_BODY, l->body, 193);
        put16(m + L_SIGN, l->sign, 33);
        ok = FN(0x30da04 | 1, int, u8 *, u8 *, u8 *, int, int, int)(v, m, p + 0x55A6, 1, 1, 0);
    }
    FN(0x2f77e8, void, u8 *)(m);
    FN(0x2f777c, void, u32 *)(&paper);
    return ok;
}

/* From the player's frame hook, in town: every 2 seconds outside a chat, a letter that's due gets posted */
void letter_tick(void) {
    static u32 frames;
    if (++frames % 60 || ai_npc) return;
    ai_letter_t l;
    if (ai_bridge(AI_LETTER, (u16 *)&l, sizeof l, 0) != 1) return;
    u8 *v = 0;
    for (int k = 0; k < 10 && !v; k++) {
        u8 *s = fr_vil(k);
        if (s && *(u16 *)(s + 0x2c) == (u16)l.vid) v = s;
    }
    ai_bridge(AI_LETTER_DONE, 0, v ? (ai_post(v, &l) ? 1 : 0) : 2, 0);    /* 2: moved away, the letter is dropped */
}

/* B_GIVEN: after the hand-over the gift must be in the pockets; if the game didn't put it there, we do */
static void ai_gift_done(void) {
    if (!ai_gift) return;
    if (pocket_count(ai_gift) <= ai_gift_had) {
        u16 it[2];
        item_make(it, ai_gift);
        u8 *p = save_selected();
        if (p && save_block_ok(p + 0x55A6) && give_pockets(p + 0x6BD0, it, 0, 1))
            FN(0x58d3b4, void, u32, float)(SE_GIFT, 0.0f);
    }
    ai_gift = 0;
}

/* The PC build replaces this (recomp/hooks.txt -> native/villager_chat.cpp):
   BEGIN (buf = name, cap = &ai_info, slot) / SEND (buf = line) / POLL (page into buf: 0 wait, 1..12 mood, -1 none) / END /
   ASK (2 = text box open, 1 = sent, 0 = cancelled) / WAIT (2 = answering, 1 = done) / READY (1 = a chat can start) /
   GIFT (the item id the villager just gave, once; 0 = none).
   Here, without it, there is no chat: READY says no, so R + A is a normal talk (the rest is a fallback: the "line" is
   taken as sent, then one apology). */
int __attribute__((noinline)) ai_bridge(int op, u16 *buf, int cap, u8 *slot) {
    static int said;
    static const char sorry[] = "Huh? Sorry, I'm all spaced out\ntoday. Let's chat some other time!";
    (void)slot;
    if (op == AI_READY) return 0;
    if (op == AI_APPROACH) return -1;           /* nobody comes over without the bridge */
    if (op == AI_BEGIN) said = 0;
    if (op == AI_ASK || op == AI_WAIT) return 1;
    if (op != AI_POLL) return 0;
    if (said) return -1;
    int i = 0;
    for (; sorry[i] && i < cap - 1; i++) buf[i] = (u8)sorry[i];
    buf[i] = 0;
    said = 1;
    return 7;                                   /* "thinking" */
}

int r_held(void) {                       /* as looks.c key_held, without the game's input-lock test */
    u32 c = U32(0x9752d4);
    if (!c || !U32(c + 0xd0)) return 0;
    u32 pad = U32(U32(c + 0xd8));
    return pad && (U32(pad + 0x110) & PAD_R);
}

/* BEGIN: the chat's villager, its neighbours, a gift it could give today (the bridge starts Claude) */
static void ai_begin(u8 *npc, int came) {
    u8 *slot = *(u8 **)(npc + 0x1028);
    u16 prof = *(u16 *)(npc + 0xC);             /* 0x192 a town villager, 0x191 indoors, 0x194 Main Street */
    ai_info.place = prof == 0x194 ? 3 : prof != 0x191 ? 0 :
                    FN(0x5b6a10, int, int)(FN(0x2f74c8, int, void)()) ? 2 : 1;   /* a room of the player's house */
    vil_name(slot, ai_name, 24);
    for (int k = 0; k < 10; k++) {
        u8 *v = fr_vil(k);
        ai_info.town[k].slot = v;
        ai_info.town[k].name[0] = 0;
        if (v) vil_name(v, ai_info.town[k].name, 24);
    }
    u8 *p = save_selected();
    int ok = p && save_block_ok(p + 0x55A6);
    ai_info.gift = ok ? gift_pick(ai_info.gift_name, 40) : 0;
    ai_info.pockets_full = ok && pocket_free(p + 0x6BD0) < 0;
    ai_info.came = came;
    ai_bridge(AI_BEGIN, ai_name, (int)&ai_info, slot);
}

/* A villager comes over to chat (kiss.c approach_tick): who, of the candidates {friendship << 16 | id}; -1 = nobody.
   force: the debug menu's "Call a villager over" (the bridge then skips its waiting and chances) */
int ai_approach_pick(u32 *cands, int n, int force) {
    return ai_npc ? -1 : ai_bridge(AI_APPROACH, (u16 *)cands, n, (u8 *)force);
}
/* The debug menu: this resident writes the player a letter now (posted as soon as Claude has written it) */
int ai_letter_now(u8 *slot) {
    if (!slot) return 0;
    vil_name(slot, ai_name, 24);
    for (int k = 0; k < 10; k++) {                       /* its neighbours, as at BEGIN */
        u8 *v = fr_vil(k);
        ai_info.town[k].slot = v;
        ai_info.town[k].name[0] = 0;
        if (v) vil_name(v, ai_info.town[k].name, 24);
    }
    ai_info.gift = 0; ai_info.pockets_full = 0; ai_info.came = 0; ai_info.place = 0;
    return ai_bridge(AI_LETTER_NOW, ai_name, (int)&ai_info, slot) == 1;
}

/* The player's own reaction to their line (*blushes*: native villager_chat.cpp EmoteOf picks the game's emotion id).
   The stock reaction is a player state (0xAF, FUN_006739b8) that would replace the talk's, so during the talk only
   its animation and icon play, the way that state does it: FUN_00654170 starts them (and the frame countdown at
   +0x5ba), FUN_0065de40 runs them each frame (FUN_00269208 on the emotion at +0xcfc) and says when they're done;
   then back to the standing animation (0xc) with the eyes open. */
#define pl_emo_start FN(0x654170, void, u8 *, u32)
#define pl_emo_step  FN(0x65de40, int, u8 *, u32, int)
#define pl_anim      FN(0x1ce548, void, void *, int, int, int, int, float, float, float, float, float)
#define face_of      FN(0x271d60, void *, void *)
#define face_eye     FN(0x31d7f4, void, void *, int, int, int, float, float)
#define emo_fx       FN(0x269bd8, int, u8 *, int, int, int)   /* the emotion's effects (4 at +4); '$' = all off */
static u32 ai_emo; static int ai_emo_t;
static void ai_emote(void) {
    u32 e = (u32)ai_bridge(AI_EMOTE, 0, 0, 0);
    u8 *pl = player_get_local(4, 0);
    if (!e || e > 0x2e || !pl || ai_emo) return;
    pl_emo_start(pl, e);
    ai_emo = e; ai_emo_t = 0;
}
void ai_emote_tick(u8 *pl) {                             /* main.c, every frame of the local player */
    if (!ai_emo || !pl) return;
    if (pl_emo_step(pl, ai_emo, 1) || ++ai_emo_t > 300) {
        pl_anim(pl + 0x1b4, 0xc, 1, 0xF, 0, 0.0f, 1.0f, 8.0f, 8.0f, 8.0f);   /* standing, as after the kiss's lean */
        u8 *f = face_of(pl + 0x1b4);
        /* The effects (the blush on the cheeks) go off when the emotion's next step starts, which a talk never
           lets happen: the user stayed blushing. So end it as the neutral emotion does (FUN_00269208's reset). */
        emo_fx(pl + 0xcfc + 4, 0x24, 0, 0);
        *(volatile u16 *)(pl + 0xcfc + 0x402) = 0;
        if (f) { face_eye(f, 0xc, 1, 1, 0.0f, 1.0f); f[0x17] = 0; *(volatile u16 *)(f + 0x10) = 0xfa; *(volatile u16 *)(f + 0x12) = 0xfb; }
        ai_emo = 0;
    }
}
/* ... it sets off: Claude writes its opening line while it walks (0 = a chat is on already) */
int ai_approach_begin(u8 *npc) {
    if (ai_npc || !npc || !*(u8 **)(npc + 0x1028)) return 0;
    ai_begin(npc, 1);
    ai_npc = npc; ai_came = 1; ai_opener = 1; ai_came_talk = 0; ai_look = 0;
    return 1;
}
/* ... it came to nothing (the player went off, the villager couldn't get there): the chat that never was ends */
void ai_approach_end(void) {
    if (ai_came && !ai_came_talk) {
        if (ai_npc) ai_bridge(AI_END, 0, 0, 0);
        ai_npc = 0;
    }
    if (!ai_came_talk) { ai_came = 0; ai_opener = 0; }
}

static void lend_back(void);
/* A chat whose talk ended some other way than its goodbye (kiss.c approach_tick sees no talk for 10 s): let it go */
void ai_chat_drop(void) {
    if (ai_npc) ai_bridge(AI_END, 0, 0, 0);
    ai_npc = 0; ai_came = 0; ai_opener = 0; ai_came_talk = 0;
    lend_back();
}

/* Villager talk flow choice (kiss.c c_npc_talkflow): the player started this talk holding R -> our chat; the
   villager that came over to chat (its own talk, mode 2, or the player's A on it) -> our chat, it speaks first. */
int ai_talkflow(u8 *recept) {
    u8 *npc = *(u8 **)(recept + 0xf0);
    u32 mode = U32(0x9516a0 + 0xc);
    int came = ai_came && npc && npc == ai_npc && !ai_came_talk;
    if (!came && (!npc || !*(u8 **)(npc + 0x1028) || !mode || U8(mode + 0x19) != 1 || !r_held() ||
                  ai_bridge(AI_READY, 0, 0, 0) != 1)) {
        ai_look = 0;
        return 0;
    }
    if (came) ai_came_talk = 1;
    else if (ai_came) { ai_came = 0; ai_opener = 0; ai_came_talk = 0; }   /* another chat: BEGIN replaces that one */
    ai_npc = npc;                               /* a talk with a villager that has a save record */
    ai_look = 1;
    FN(0x2371cc, void, void *, const char *)(recept, "ApB_Nickname");
    return 1;
}

/* The tag 5.0 holder gets its own buffer back */
static void lend_back(void) {
    if (ai_slot && U32(ai_slot) == NAME_WORD && U32(ai_slot + 4) == (u32)ai_text) {
        U32(ai_slot + 4) = ai_slot_buf;
        U32(ai_slot + 8) = ai_slot_cap;
    }
    ai_slot = 0;
}

/* Insert tag 5.0 = the page. TalkInsert vt+0x6c copies from a script::Word (not a bare string) into the tag 5.0
   holder, which only takes 8 letters: during a chat its buffer is ai_text. Its methods all go through the buffer
   pointer (+4) and capacity (+8), and nothing frees that pointer (the destructors are empty). */
static void say(u8 *recept, u16 *text) {
    u32 ctx = U32(U32(recept + 0x80) + 4);
    if (!ctx) return;
    u32 ins = U32(U32(ctx + 0x354) + 4);
    if (!ins) return;
    u32 slot = ins + TEXT_SLOT;
    if (U32(slot) == NAME_WORD && U32(slot + 4) != (u32)ai_text) {
        lend_back();
        ai_slot = slot; ai_slot_buf = U32(slot + 4); ai_slot_cap = U32(slot + 8);
        U32(slot + 4) = (u32)ai_text;
        U32(slot + 8) = PAGE_MAX;
    }
    ai_view[0] = WORD_VIEW; ai_view[1] = (u32)text; ai_view[2] = PAGE_MAX;
    (*(void (**)(u32, void *))(U32(ins) + 0x6c))(ins, ai_view);
}

/* BRANCH 0x60 nodes of the chat (kiss.c c_npc_branch): 1 = answered */
int ai_branch(u8 *recept, int prm, int *result) {
    if (prm < P_END || prm > P_GIVEN) return 0;
    u8 *npc = *(u8 **)(recept + 0xf0);
    int ours = ai_npc && npc == ai_npc, r = 0;
    if (prm == P_CHAT) {
        if (ours && ai_came) r = 2;                 /* it came over: begun already, its opening line is coming */
        else if (ours) { ai_begin(npc, 0); r = 1; }
    } else if (prm == P_SEND) {
        r = ours && ai_sent;
    } else if (prm == P_READY || prm == P_PAGE) {
        int k = ours ? ai_bridge(AI_POLL, ai_page, PAGE_MAX, 0) : -1;
        if (k >= 1 && k <= MOODS) { say(recept, ai_page); r = k; }
        else if (prm == P_READY) r = k == 0 ? 0 : MOODS + 1;
    } else if (prm == P_GIFT) {
        r = ours && ai_gift_start(recept);
        if (!r && ours && ai_opener) r = 2;         /* its opening line: now the player answers (ASK) */
        ai_opener = 0;
    } else if (prm == P_GIVEN) {
        if (ours) ai_gift_done();
    } else if (ours) {                              /* P_END */
        ai_bridge(AI_END, 0, 0, 0);
        ai_npc = 0;
        ai_came = 0; ai_opener = 0; ai_came_talk = 0;
        lend_back();
        ai_look = 2;                                /* the goodbye still in the chat's colours */
    }
    *result = r;
    return 1;
}

/* Flow EVENTs 0xF0..0xF3 (slot 128, from the dispatcher hook): 1 = done, 2 = run again next frame */
int c_flow_event(u8 *irecept, void *flow, u8 *node) {
    (void)flow;
    int id = *(u16 *)(U32(node + 4) + 0xa);
    u8 *npc = *(u8 **)(irecept - 0x7c + 0xf0);      /* the IFlowRecept is the talk recept's +0x7c */
    if (!ai_npc || npc != ai_npc) return 1;         /* not our chat: nothing to do */
    if (id == EV_ASK) {
        int k = ai_bridge(AI_ASK, 0, 0, 0);
        if (k == 2) return 2;
        ai_sent = k == 1;
        if (ai_sent) ai_emote();                    /* *blushes*: the player reacts while the villager thinks */
        return 1;
    }
    if (id == EV_WAIT) return ai_bridge(AI_WAIT, 0, 0, 0) == 2 ? 2 : 1;
    return 1;
}

/* The text boxes' colours: the window colour animation (msg_win_win_color.bclan, window +0xa80) bound to the text
   groups at `frame` and applied once, as FUN_006e59c0 does for G_winColor. Only frame 7 differs from the layout's
   own text colours (tools/build_msgwin.py adds those entries; the game never binds them). */
static void tint_text(u32 win, int frame) {
    static const char *const groups[2] = { "G_txt__00", "G_txt_01" };
    u32 lay = win + 0x460, anim = win + 0xa80, g[2];
    for (int k = 0; k < 2; k++) {
        g[k] = FN(0x4b4fc0, u32, u32, const char *, int)(lay, groups[k], 1);         /* the group by name */
        if (g[k]) FN(0x568630, void, u32, u32, u32, int)(lay, anim, g[k], 0);        /* bind */
    }
    FN(0x5697e0, void, u32, float)(anim, (float)frame);                              /* frame */
    FN(0x568c10, void, u32)(lay);                                                     /* apply */
    for (int k = 0; k < 2; k++)
        if (g[k]) FN(0x568984, void, u32, u32, u32, int)(lay, anim, g[k], 0);        /* unbind */
}

/* The message palette: Script/CTR_GardenPlus.msbp's CLR1 (0 Default, 1 Town, 2 Important, 3 Player = green,
   4 NPC, 5 Tweet, 6 ForEscapeIsland), read straight from the loaded file by the message library. Names and the
   other inserts (the reply too: it comes through the nickname insert) are drawn in these colours times the text
   material's, so during a chat they are all white = the chat's orange. The loaded file: message system 0x95deac
   +8 = its project resource, +0x110 = the project wrapper (FUN_005b17b4), +4 of that = the file data. */
#define MSG_SYSTEM 0x95deac
#define PAL_MAX    8
static u32 *ai_pal;                          /* the palette while it is whitened (0 = stock colours) */
static u32 ai_pal_n, ai_pal_saved[PAL_MAX];

static u32 *msg_palette(u32 *n) {
    u32 res = U32(MSG_SYSTEM + 8);
    if (!res) return 0;
    u32 d = U32(res + 0x114);
    if (!d || U32(d) != 0x5067734d || U32(d + 4) != 0x6e426a72) return 0;       /* "MsgPrjBn" */
    u32 nsec = *(volatile u16 *)(d + 0xe), off = 0x20;
    for (u32 i = 0; i < nsec && i < 16; i++) {
        if (U32(d + off) == 0x31524c43) {                                       /* "CLR1": count, RGBA... */
            *n = U32(d + off + 16);
            return (u32 *)(d + off + 20);
        }
        off = (off + 16 + U32(d + off + 4) + 15) & ~15u;
    }
    return 0;
}

static void chat_palette(int on) {
    if (on && !ai_pal) {
        u32 n = 0, *p = msg_palette(&n);
        if (!p || n < 2 || n > PAL_MAX) return;
        for (u32 i = 0; i < n; i++) {
            ai_pal_saved[i] = p[i];
            if (i) p[i] = 0xffffffff;
        }
        ai_pal = p;
        ai_pal_n = n;
    } else if (!on && ai_pal) {
        for (u32 i = 1; i < ai_pal_n; i++) ai_pal[i] = ai_pal_saved[i];
        ai_pal = 0;
    }
}

/* start.S win_color_stub (0x602570, bl 0x6e59c0): a message starts and its window gets the colour frame for its
   speaker. Our windows (main.c win_color) and the AI chat (frame 7: Claude colours, text included) override it;
   the first message after a chat puts the stock text colours and palette back. */
void c_win_color(u32 win, int frame) {
    extern int win_color;                       /* kiss.c */
    int chat = ai_look != 0;
    if (ai_look == 2) ai_look = 0;
    if (win_color >= 0) frame = win_color;
    if (chat) frame = AI_FRAME;
    FN(0x6e59c0, void, u32, int)(win, frame);
    if (chat || (ai_tinted && win == ai_tinted)) {
        tint_text(win, frame);
        ai_tinted = chat ? win : 0;
    }
    chat_palette(chat);
}
