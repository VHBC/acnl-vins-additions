/* Game functions and data (ACNL Welcome amiibo USA). Addresses from work/index/names.tsv and work/findings. */
#pragma once
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef signed int s32; typedef signed short s16;
#define FN(addr, ret, ...) ((ret (*)(__VA_ARGS__))(addr))
#define U8(a)  (*(volatile u8 *)(a))
#define U32(a) (*(volatile u32 *)(a))

#define player_exec_stock   FN(0x68d0a4, void, void *)            /* AcPlayer execute */
#define player_move_stock   FN(0x64f610, int, void *, int)        /* per-frame move + collision */
#define player_tan_daily    FN(0x20c03c, void, void *, int)       /* (player save block, days) */
#define player_get_local    FN(0x5c33cc, u8 *, int, int)          /* (4, 0) -> local player actor */
#define save_selected       FN(0x2fb94c, u8 *, void)              /* selected player's save block */
#define save_block_ok       FN(0x2fbd54, int, void *)             /* (block + 0x55A6) */
#define sys_msg             FN(0x67f0c8, void, void *, int, int, void *)   /* (player, msg, file 0 = SYS_Player, look-at) */
#define msg_idle            FN(0x723ad4, int, void *)             /* (player + 0x68): message slot free */
#define choice_stock        FN(0x2fabd8, void, void *, void *, int)
#define mode_active         FN(0x3170f8, int, int, int)           /* (mode, 0) */
#define player_stop         FN(0x52c01c, int, int)                /* (0x8b): mode-7 request, as a tab press does */
#define player_release      FN(0x52c698, void, void)
#define menu_can_open       FN(0x6d1d40, int, void)
#define state_change        FN(0x81bb74, void, void *, u32, u32)  /* (fsm, state exec, 0) */
#define tab_anim_reset      FN(0x2f6e14, void, void *)
#define wallet_add          FN(0x2bfadc, void, void *, int)       /* (block + 0x6BD0, n) */
#define bank_add            FN(0x305a40, void, void *, int)       /* (block, n) */

#define PL_STATE  0x1a9       /* player actor: current state byte (6 = idle, 0x29 = system message) */
#define PL_MSG    0x68        /* player actor: message object */
#define PL_CHOICE 0x154       /* player actor: last choice (0..3 only) */
#define MENU_MGR  0x94fd3c    /* BsMenuMgr*; +0x1e0 BsMenuTab*, +0x1e4 town map */

#define menu_request        FN(0x6d1ffc, int, int, int)           /* (menu id, arg) */
#define catalog_open        FN(0x6d2888, int, int)                /* (0) = T&T catalog book */
#define catalog_destroy     FN(0x21ca24, int, void *)
#define cat_order_stock     FN(0x1e4830, void, void *)
#define item_make           FN(0x2fcbb0, u16 *, u16 *, u32)       /* (Item*, id) */
#define give_pockets        FN(0x2bf814, int, void *, void *, int, int)   /* (pockets, Item*, 0, markCollected) */
#define MENU_FLAGS 0x94fd58
#define CAT_DLG    0x98c56c   /* catalog's message dialog request */
#define DBG_STORAGE 0x944e90  /* u8: storage screen shows the generated item list (patch AD) */

/* Software keyboard (BsSkb, menu 0x61) - settings as the catalog's own search (0x21bdb0..) */
#define SKB_CFG       0xad6140   /* +0x138: result 1 = Quit, 2 = Confirm */
#define SKB_MODE      0x95e0cb   /* 0xe = "Search for what?" */
#define SKB_CLOSE     0x95e0c9   /* set when Quit/Confirm pressed; the parent must close it */
#define SKB_OWNBUF    0x95e0ca
#define SKB_INIT      0x95e0e8
#define SKB_BUF       0x95e0f0
#define SKB_INST      0x950648   /* BsSkb instance or 0 */
#define MENU_REQ      0x94fd0c
#define skb_labels_default FN(0x6d2750, void, void)
#define msg_get       FN(0x75be20, int, void *, void *, const char *, int)   /* (msgmgr, WordRes*, file, idx) */
#define item_category FN(0x2fcb34, int, const void *)                       /* (Item*) */
