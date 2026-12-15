# Picking ONE pocket item with the stock picker ("Wear this") (2026-11-06, research only, nothing built)

V = read in code.bin disassembly (tools/xr.py dis; the Ghidra MCP was down, work/dc decompiles used where present), I = inferred.
G = 0x94fd0c (the menu request block). obj = the BsMenuItemSelect object = *0x98c500 - 0x14 (as sellbox.c).

## Recipe

```c
#define open_one     FN(0x6d3240, void, u32, u32, u32)        /* single-select opener (sellbox uses 0x6d3bd4 = multi) */
#define grey_mask    FN(0x6d1f78, u32, void *)                /* filter -> u16 mask of greyed pockets */
#define item_kind    FN(0x2fcb34, u32, const u32 *)           /* Item.bin +0x0a, 0x9b = no record */
#define item_valid   FN(0x2fcb10, int, const u32 *)           /* (id & 0x7fff) - 0x2000 < count (count raised by build_mod.py) */
#define PICK_IDX     (*(volatile u8 *)0x94fd25)               /* G+0x19: chosen pocket 0..15, 0xff = none */
#define CHOSEN       (*(volatile u8 *)0x94fd2b)               /* G+0x1f: 2 while up, 1 confirmed, else not */
#define WEAR_MENU    9                                        /* "Give what?" */
static u32 wear_filter(const u32 *item, int lock) {           /* 0 = selectable, non-zero = greyed */
    return lock || !item_valid(item) || item_kind(item) != 6; /* 6 Tops (add 7 = OnePiece only if villagers can wear dresses) */
}
int wear_request(void) {                                      /* from c_tab_req, like sell_request */
    CHOSEN = 0;
    open_one(grey_mask(wear_filter), WEAR_MENU, *(volatile u32 *)0x94fd7c);
    if (MENU_STATE != 2) return 0;                            /* MENU_STATE = *(u8 *)0x94fd0e, as sellbox.c */
    state = W_MENU; seen = 0; wait = 0; return 1;
}
/* each frame in W_MENU: MENU_NOW (*0x98c500) != 0 -> seen = 1; once seen and MENU_NOW == 0 and menu_free():          */
/*   ok = CHOSEN == 1 && PICK_IDX < 16;  if ok: copy the item, re-check wear_filter, take it from the pocket (below)  */
/*   then MENU_FLAGS &= ~0x18 (tabs, map, player come back), W_BACK: tab idle -> if mode_active(7,0) player_release(). */
```
No confirm callback is needed: in single mode the picker never calls *0x94fd84 (below). Everything else (opening
through the tab bar, timeouts, S_BACK) is a copy of blob/sellbox.c with a new target, e.g. `WEAR_TARGET 0x1002`.
That means a `wear_tab_open()` in main.c like sell_tab_open (open_giver is static), and a branch in c_tab_req placed
before the `!debug_on` line: `if (id == 0x89 && vins.target == WEAR_TARGET) { ok = wear_request(); if (ok) MENU_FLAGS |= 0x18;
vins.target = 0x89; return ok; }`.

## 1. Single vs multi select (V)
- Openers. Both go through FUN_006d1ffc(menu, 0), which fails unless G+2 == 1 (idle). On success it sets G+2 = 2, G+3 = menu.
  - **FUN_006d3240(mask, menu, x)** = SINGLE: G+0x26 = mask, G+0x50 = x, **G+0x19 = 0xff**, **G+0x1a = 0**.
  - FUN_006d3bd4(mask, menu, x) = MULTI: G+0x28 = 0, then G+0x26 = mask, G+0x50 = x, **G+0x1a = 1**.
  - Multi vs single is decided only by G+0x1a. The constructor copies it into obj+0xa1e8 (0x2b0fcc) and stores the
    menu id at obj+0xa1ec. The menu id only sets the title, icon and sounds, so any id 0x08-0x2d can be either mode.
- Stock users:
  - Flow event 0x11, FUN_005db7f0. Table 0x892760 is indexed by the flow's type, 8 bytes per entry: {u8 menu, u32 default filter}.
    Types 1, 7, 8, 0x13, 0x18, 0x21, 0x22 go to 0x6d3bd4 (multi). All the others go to 0x6d3240 (single): type 0/3 -> menu 9 with
    no filter (villager "give"), 4 -> 0xc, 5 -> 0xd, ... Recept +0x68 overrides the filter, and +0x6c is stored into 0x94fd84.
  - The closest code-only model is the gyroid swap: 0x1b9e08 calls `FUN_006d3240(FUN_006d1f78(0x17c1d4), 0x1f, *0x94fd7c)`.
    Its result is read at 0x1b9d94: `item = (*0x94fd2b == 1) ? pocket_item(player+0x6bd0, *0x94fd25, 0) : empty (0x95bfdc)`,
    then it clears 0x94fd32. The flow's own reader FUN_0075aa60 does the same, with the bound `*0x94fd25 < 0x10`.
  - Wrap (BsMenuMain FUN_001a0e28) checks menu_free (FUN_006d1d40), then calls 0x6d3240(*0x94fd32, 0x2b, *0x94fd7c).
- What the picker does (BsMenuItemSelect, vtable 0x8f1598):
  - Init (vt+0xc, 0x2b04a8): sets the title (FUN_002b0904, see 3), copies G+0x26 to obj+0x58 and clears G+0x26.
    Then obj+0x5a = 0, **0x94fd2b = 2**, and each pocket is greyed from the mask (FUN_0026eb6c).
  - Confirm (0x2affc0): the button result FUN_0071ef10(obj+0x96a0) goes into 0x94fd2b, 1 = decide.
    - Single (obj+0xa1e8 == 0): at 0x2b03bc, **0x94fd25 = obj+0x4c** (the highlighted pocket). The pockets are not touched.
    - Multi: calls *0x94fd84 (must give 0x248), then the mask goes to 0x94fd34 and FUN_006d2964 runs.
  - Cancel: Quit gives a button result other than 1, which ends up in 0x94fd2b.
    MENU_FLAGS & 0x20 (forced close, vt+0x24 0x2b06c0) writes **0x94fd2b = 0**. In both cases 0x94fd25 stays 0xff.
    **Picked = (0x94fd2b == 1 && 0x94fd25 < 16).**
  - Destroy (vt+0x18, 0x2b08ac) clears 0x94fd84.
- x (the third argument) = *0x94fd7c, same as every stock caller. It goes to G+0x50 (0x94fd5c), which init passes with
  message 0x4c "Quit" to FUN_002688cc (the Quit button).

## 2. Filter (V)
- FUN_006d1f78(filter) loops over the 16 pockets and calls `filter(u32 *item, u8 lock)`.
  item = FUN_00724424(pockets, i, 0). lock = FUN_00724578(pockets, i) = byte at pockets + 0x40 + i (player + 0x6c10).
  A **non-zero return sets bit i = greyed; 0 = selectable**. It returns the u16 mask.
- Stock filters have the same shape, e.g. FUN_001794f0: `return !(lock == 0 && FUN_002fcb10(item) && FUN_002fcb34(item) == 0x2b);`.
  Reese's FUN_0017648c uses FUN_0076c4d8 (sellable) as its last test. The gyroid filter 0x17c1d4 ignores lock.
- **FUN_002fcb34(item) = item kind**: FUN_005361a8(item) (the Item.bin record) -> byte +0x0a. It returns 0x9b when there is no record
  and 0 when the kind is >= 0x9b. FUN_005361a8 is the slot-43 hook -> blob c_item_rec (start.S), so custom ids get
  their copied stock record. Inside the blob you can equally use `c_item_rec(&id)[0xa]`.
  - Empty pockets (0x7ffe) have no record, so they come out greyed.
  - FUN_002fcb10's count literal 0x2fcb30 is raised to ITEM_COUNT by tools/build_mod.py:1254, so custom ids pass it.
  - The blob has no kind helper of its own: items.c shape_kind / r[0xa] compares are internal to items.c.
- Kind values (kind table 0x877770, {u16 first, last; u32 count; name}): **6 Tops** 0x2495-0x2681, **7 OnePiece** (dresses)
  0x2682-0x26ec, 8 TopsWetSuit, 9 Bottoms, 0x93 / 0x94 TopsWall / OnePieceWall.
  custom_clothing.md: stock villagers only ever wear kind 6, so allow tops only unless the wearing side supports dresses (I).
- Optional: Reese's sellable test also refuses `(u16 & 0x6000) == 0x4000` ids. Re-check the item after confirm anyway
  (I: the greyed flag is applied via FUN_0026eb6c, and it was not traced whether it blocks the decide button).

## 3. Title text (V for the stock part, I for changing it)
- FUN_002b0904 (called from init) switches on menu id - 8. It calls `FUN_006a32c4(obj+0x89b8, menu, icon frame, msg)`;
  the msg is an index into Script/Str/SYS_2D_UI. Some ids also get button sounds (FUN_0026876c).
  The top-screen header shows "B00_icn" plus the text, set by FUN_006a2ca4(header, msg) -> FUN_005ea964(*0x95decc, buf, "SYS_2D_UI", msg).
- Stock titles (English):
  - Menu 9 / 0x0c / 0x0d / 0x0e / 0x11 / 0x12 / 0x15-0x18 / ...: #0x93 "Give what?"
  - 0x1d: #0xa1 "Give what?" (another icon)
  - 0x0a / 0x2c: #0x94 "Sell what?"
  - 0x0f: #0x96 "Donate what?"
  - 0x10: #0x97 "Assess what?"
  - 0x13: #0xa2 "Show what?"
  - 0x14: #0xa3 "Display what?"
  - 0x2b: #0xae "Wrap what?"
  - 0x2a: #0xba "Throw what away?"
  - 0x1f: #0xb9 "Swap with which gyroid?"
  Menu 9 with "Give what?" is the natural pick. There is no stock "Which one?" in this header.
- Custom text (I, untested): add a message to tools/build_ui_text.py MSGS (next free index **605**). Once MENU_NOW is set,
  call `FN(0x6a2ca4, void, u8 *, int)((u8 *)MENU_NOW - 0x14 + 0x89b8, 605)`; init has already set the stock title by then.
  Alternatively put our own line on the top screen with vui / pot_ui as the sell box does; keep VRAM small in town.

## 4. Opening right after the talk (V for the parts below, I overall)
- The Interact choice is the player's own system message (state 0x29). Wait for `free_to_show(pl)` (state 6, msg idle)
  and `vins.menu == M_IDLE`, then wear_tab_open(). M_RESULTS -> open_giver (main.c ~889) already opens a menu the same way.
- item_giver_step waits until the tab bar is idle (0x6d5430, tab[0x1910], menu_can_open), retries player_stop(0x8b), and gives up after
  300 frames. player_stop returns 0 while mode_active(0xe,0) holds, so the retry matters.
  It also sets vins.menu = M_IDLE once it hands off, so the wear module needs its own state machine (like sellbox S_TAB / S_MENU / S_BACK).
- The hold survives the picker. player_stop's mode entry (FUN_0052c01c) is kind 4, mode 7, with +0x10 = 0 and +0x14 = the
  **player's own** handle. hold_tick only releases when a mode targets the villager (m+0x14 == npc+0x54) or on the talk bits.
  While h_on, kiss.c already refuses c_npc_talk / c_talk_req / c_check_req / c_npc_req*, so no extra busy flag is needed
  as long as the villager stays held (interaction_rules.md rule 1).
- Release the hold yourself on cancel, timeout, or failure to open, with hold_release().
- c_tab_pressed refuses tabs only while vins.menu != M_IDLE, and the tabs are down during the picker anyway.

## 5. Taking the one item (V)
```c
u8 *pockets = player_block() + 0x6bd0;  u32 none = 0x7ffe;
u32 item = *pocket_item(pockets, PICK_IDX, 0);   /* copy first: the pointer is into the pockets */
pocket_set(pockets, PICK_IDX, &none, 0, 0);      /* (pockets, slot, Item*, lock, markCollected) */
```
- FUN_002bf9cc is per slot. sellbox.c deposit() just calls it once per marked bit, and debug_items_money.md 1.3 gives
  its argument meanings. Passing lock 0 clears the slot's lock byte.
- The stock single-select callers also only read the item and remove it later themselves (the trade at 0x2afdc0 writes
  through FUN_002bf9cc too). The picker never empties a slot.
