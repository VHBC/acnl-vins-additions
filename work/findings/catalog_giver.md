# catalog_giver — the T&T catalog (menu 0x7C) as an item giver with 3D previews

USA Welcome amiibo, code.bin. Static research only. **V** = read in raw disassembly (`tools/xr.py`) or the
decompile; **VC** = from Vapecord (second address column), not re-proved; **I** = inferred.
Scratch: `work/findings/scratch_catalog_giver/` (`itembits.py`, `kinds.py` = Item.bin flags per category,
`croimp.py` = which CRO imports which exe function, `msg.py` = dump SYS_2D_UI messages by index).
Builds on debug_items_money.md §1.4, debug_tab_close.md, debug_menu_window.md, blob/main.c, patch AD/TABIO.

## 1. Summary

* Menu 0x7C = **BsMenuCatalog** (vtable 0x8edd1c, layout `Layout/catalog/catalogue.arc`). Stock opener
  `FUN_006d2888(mode)`; the **T&T shop (ModuleShop.cro) calls it with mode 0** = the catalog *book* (6 books →
  FtrList, ClothesList, LetterList, MusicList, ExcavateList, SearchList). Mode 0 is the only mode with a 3D preview.
* BsMenuCatalog is **not** a tab-style menu: it never writes MENU_FLAGS 8/0x10 (its only 0x94fd58 access is
  `tst #0x20` at 0x21c71c, which deletes it at once). It needs the same set-0x18 / clear-0x18 hooks as the chest.
* **Every catalog list is built by one function, `FUN_001b0070(list, u16 *out, cat, mode)`**, which reads the
  collected bits through one pointer computed at **0x1b0098** (`add r7,r7,#0xc20` → save+0x6C20). Pointing that
  register at our own 0xBA-word bit array (all ones = everything; or bits of our search results) lists any set of
  catalog items without touching the save. One `bl` + a 6-instruction stub.
* Preview: `FUN_00691858(*0x94f328 struct, Item)` every frame in the browse state; no collected-bit test. It
  spawns the model actor under **BsFtrMgr (`*0x94f310`)**; if that is null (stock town) there is simply no model.
  In our modded town BsFtrMgr is alive, so previews should appear (live test).
* Ordering: browse (監視, 0x21ad70) → 購入確認 dialog "Is this the item you want to order?" (Cancel/Order) →
  カタログ購入処理 init 0x21c180 → **`bl 0x1e4830` at 0x21c188** (money check, pay, queue letter with item,
  set message) → message dialog → back to browse. Recommended hook: replace that `bl` (give to pockets, own
  message). Alternative (Vapecord): 0x21aef4.
* Recommended open: reuse the existing tab-5 state-4 trick unchanged; in the state-5 request hook (0x6d701c),
  when the tick asked for the catalog, call **`FUN_006d2888(0)`** instead of `FUN_006d1ffc(0x89,1)`, then set
  MENU_FLAGS |= 0x18 and our flags. No rodata byte rewrite needed. Close hook on vtable word **0x8edd34**.

## 2. Classes and stock open paths (V)

| item | address / value |
|---|---|
| BsMenuCatalog vtable | 0x8edd1c; create +0xC 0x21c270, execute +0x24 0x21c714, **destroy +0x18 0x21ca24 (word 0x8edd34)** |
| profile (factory) | BsMenuCatalog 0x257/0x258 (two tools disagree by one), menu id 0x7C |
| BsMenuCatalog fields | +0x28 FSM (state change `FUN_0081715c(this+0x28, fn, adj)`), +0x1018 book buttons, +0x1494 bottom bar (0 = Quit/Back, 1 = Order), **+0x1fdc current list object**, +0x1fe0 last list index, +0x3b9c current Item, +0x3ba0 list type, **+0x3ba1 mode**, +0x3ba2 "Order enabled", +0x3ba8 dialog done, +0x3baa, +0x3bac search-results object |
| catalog globals 0x94f7e0 | +0 mode for the next open, +1 set 1 at open (mode≠3) / 0 at destroy, +2 "ordered" (set by 0x1e4830 on success, read by ModuleShop via 0x21cb94), +4 name object for the confirm text callback 0x21a72c |
| preview struct 0x94f328 | +0 preview actor, +4 Item (`FUN_006924f8` returns 0x94f328 = Vapecord GET_CURRENT_CATALOG_ITEM) |
| dialog block 0x98c56c | +0 type, +1 flag, +4 msg index, +8/+0x10 button msgs, +0x14, +0x24 file name, +0x34 text callback, +0x38/0x39/0x3a; opened as sub-menu 0x8a by `FUN_006d351c(1)` |

`FUN_006d2888(mode)` (0x6d2888): modes 4/5 → `FUN_006d265c(0x7c)` (sub-menu on top of an open menu), else
`FUN_006d1ffc(0x7c, 0)`; if accepted: SE 0x1e (0x21 for mode 3), `*(u8*)0x94f7e0 = mode`, `G+0x1f (0x94fd2b) = 2`,
`G+7 (0x94fd13) = 0`. Callers: exe flow event 0x10/0x12 (0x5daee4, mode 3, museum-style list), BsMenuModelHomeBoard
注文生成 (0x315818, mode 4 = HHA showcase order list), ModuleIndoor 0xb16158 (mode 5 = MEOW-coupon TicketList),
**ModuleShop fileoff 0x21e10: `mov r0,#0; bl thunk→0x6d2888`** (T&T catalog), then ModuleShop reads 0x94f7e2
(thunk → 0x21cb94) to pick Timmy's line 0x5d/0x5e. List type = book index (mode 0) or mode+5, factory table
**0x848b00**: 0 FtrList 0x60ccc4, 1 ClothesList 0x1c752c, 2 LetterList, 3 MusicList, 4 ExcavateList 0x200454,
5 SearchList, 6/7 PWorkList, 8 CatalogList (museum bits, mode 3), 9 OrderList (mode 4), 10 TicketList (mode 5).

States (table 0x848b58.., name/init/exec): 選択入場 0x21ba24/0x21b90c, 選択待機 0x21b4bc/0x21b23c (book choice),
選択退場 0x21bf34/0x21bcb4 (→ `FUN_005210a8(this)` = close), list初期化 0x21b978/0x21b848 (factory), list入場,
list退場, ボタン入場, ボタン退場, **監視 (browse) 0x21af68/0x21ad70**, 検索内容入力 0x21bd50/0x21ba84,
検索中, ヒットなし, **購入確認 0x21c094/0x21bfb0**, **カタログ購入処理 0x21c180/0x21c040**. PMF list base
**0x84898c**: +0x50 = 監視 (0x8489dc, Vapecord ARGDATA), +0x68 = list退場, +0x70 = 購入確認, +0x88 = 購入処理.

Can it be opened from the tab path? Yes, like the chest: BsMenuMgr spawns any id < 0x8C once MENU_FLAGS bit 4 is
set (debug_tab_close §2.1), which tab state 4 provides in town. A bare `FUN_006d2888(0)` from the tick in town would
stay pending (bit 4 missing) exactly like attempt 2 of debug_tab_close. **BsMenuCatalog does not report 8/0x10**
(flags_ops.txt has only 0x21c71c `tst #0x20`; V) → needs our hooks. Note its execute reacts to 0x20 with an
immediate `FUN_005210a8` (no exit animation), so 0x20 must stay clear while it is open (tab state 4 init clears
it; state 24 sets it only after bit 8 drops; V per debug_tab_close §3).
The dialog sub-menu 0x8a (BsCommonDialog, 0x251480/0x251514/0x251714) only touches bit 0x20 (`bic 0x20` / `tst
0x20`), never 8/0x10 → the tab bar stays in state 24 while the catalog shows its dialogs (V).

## 3. How the lists are built (V)

```
int FUN_001b0070(void *list, u16 *out, u32 cat, int mode)          // 0x1b0070
  bits = *(u32*)(0xaaef18+0x234) + 0x6C20                          // 0x1b0090..0x1b0098  <- HOOK 0x1b0098
  tmp  = FUN_006ef7a4(bits, cat)            (mode 0)   // indices i (0..count-1) of cat whose bit (id-0x2000) is set
         + if cat==5: FUN_006efab8(tmp,0xb2)            //   drop items with Item.bin+0x0D == 0xB2
         FUN_006ef8e8(bits, cat, 0xb2)      (mode 1)   //   only items with +0x0D == 0xB2 (20 furniture, 0x302E..)
  for each: Item = FUN_006b9b30(cat,i); if (Item.bin+0x1C bit4 /*FUN_00769650*/) *out++ = id;  return n;
```
After it, each list sorts the array with `FUN_001af914` (selection sort by a per-ID u16 key table,
`*(DAT+0xd0) + id*2 - 0x4000` = alphabetical) and builds 0x5C-byte entries with `FUN_001b0010` → `FUN_0056de54(entry,
Item, 0)`. All callers (V): LetterList 0x1ace50 (cat 0x29), ClothesList 0x1c7210 (6, 9, 7, 0xC | 0xD, 0xB+0xA in one
tab, 0x19), ExcavateList 0x2002ec (0x2E gyroids, 0x2C fossils), **FtrList 0x60caec** (3 wallpaper, 4 carpet, 5 mode 0,
5 mode 1), MusicList 0x6e6cac (0x2F). So the catalog shows exactly 15 categories (= Vapecord's fill list, VC agrees).
Tab arrays are sized to the category count (V for FtrList: u16 arrays at +0x58f44/+0x59082/+0x591d2/+0x59fac →
159/168/1773 entries; LetterList/MusicList pass capacity 0x43/0x5B = category counts).

Bits are read nowhere else in the catalog: list vt+0x20 (current id: 0x75d59c FtrList, 0x70dae8 ClothesList),
+0x28 "unavailable" 0x70d928 → `FUN_0076c318` (Item.bin+0x1C bit3 clear = not orderable, etc.), +0x2c price 0x70d994
→ `FUN_007699fc`, +0x24 name are all ID-based (V). The full list of save+0x6C20 readers (grep) contains no other
catalog code.

**(a) List everything without touching the save** — redirect the bits pointer (V that this is the only source):
```
0x1b0098: E2877EC2 (add r7,r7,#0xc20) -> bl cat_bits          @ lr is already saved by the prologue
cat_bits:  add  r7, r7, #0xc20
           ldr  ip, =cat_bits_ptr      @ u32* in the blob, 0 = stock
           ldr  ip, [ip]
           cmp  ip, #0
           movne r7, ip
           bx   lr                     @ flags are recomputed before use (cmp r6,#0 at 0x1b00a4)
```
`cat_bits_ptr` = an all-ones u32[0xBA] (744 B) for "everything". Equivalent to Vapecord's Fill Catalog for these 15
categories (VC, widely used), so capacities hold. The `+0x1C bit4` filter still removes the few non-catalog dummies
(wallpaper 151/159, carpet 160/168, furniture 1769/1773 listable; `itembits.py`).

**(b) Arbitrary item-ID list (search results)** — same hook, pointer to a bit array built from our IDs:
`idx = (id & 0x7fff) - 0x2000; if (idx < 0x172B) bits[idx>>5] |= 1u << (idx&31)`. Results appear in their natural
book/tab (furniture in book 0, shirts in book 1 tab 0, …), sorted alphabetically; other tabs are empty (empty lists
are the stock state of a new player). No capacity risk (subset of each category).

**Unsupported kinds** (tools 0x0E–0x23, fish 0x27, bugs 0x24, sea 0x28, fruit 0x33–0x35, art 0x54–0x59, fossil
models 0x2D, wet suits 0x08 …): no book asks for their category, so they never appear (no crash). To show them,
append IDs to one tab after its stock build, e.g. replace `bl 0x1b0070` at **0x60cb98** (FtrList furniture tab,
cat 5 mode 0) with `bl c_ftr_tab` that calls the stock builder and appends extras while `n < 1773` (V capacity).
Name/price/order are ID-generic (V); entry build `FUN_0056de54` generic (I); preview: fish/bugs/sea/fossils/art/
songs/gyroids have a furniture kind (Item.bin+0x11 in 1..0x55, `kinds.py`) → model shown (I); tools have
+0x1B bit1 → generic kind-1 profile `FUN_00536110(1)` (I, unknown look); fruit/bags/turnips neither → no actor,
empty preview, no crash (V: `(code removed)` stays 0, return 1). Recommended: keep phase 1 to the 15 catalog categories;
the storage giver already covers the rest.

## 4. 3D preview (V unless marked)

Browse refresh `FUN_0021a500` (from 0x21aefc every frame): `if (mode == 0 && idx != -1) FUN_00691858(0x94f328,
Item)` (0x21a6dc..0x21a714). `FUN_00691858`: wallpaper/carpet/stationery use stand-in item 0x2078 for the model;
if no actor yet and (furniture kind `FUN_0030b654` or `FUN_0076c458` = Item.bin+0x1B bit1): profile
`FUN_00748574(rec)` / `FUN_00536110(1)`, spawn `FUN_0057b9dc(profile, *(u32*)0x94f310, params)`; blocked only in
rooms with flag 0x10000 (`FUN_005b4678`: rooms 0x30, 0x31). Different item → delete actor, next frame respawn.
**No collected/catalog bit is consulted** → works for any listed ID.
Extra condition: **`FUN_0057b9dc` returns 0 when the parent is null** (0x57b9dc `cmp r1,#0; moveq r0,#0; bxeq lr`),
and the parent is BsFtrMgr's instance `*0x94f310` (memory notes: null in stock town). So stock town = no model,
no crash; our mod's town (BsFtrMgr in village rooms, ModuleFtr loaded) = real AcFtr actor spawned (I: memory —
FtrList alone is 0xE2F58 bytes from the menu heap, plus a model bank from StageHeap, see memory notes "~2–3 pieces";
our outdoor-furniture hooks see this actor too). CameraCatalog lives inside the always-present BsCamera
(0x68f858) (V); where the actor stands in town / what the top screen shows is a live test.

## 5. Ordering (V) and the free-give hook

Stock mode 0: browse exec 0x21ad70 computes "Order enabled" = `id != -1 && !list->vt[0x28]()` (blx at **0x21adf0**,
also **0x21afd8** in the init and **0x21a5a4** for the price/"not for sale" panes); Order pressed (bar idx ≠ 0) →
**0x21aef4 `bl 0x81715c(this+0x28, PMF +0x70)`** → 購入確認 init 0x21c094: dialog 0x128 "<name> Is this the item you
want to order?" buttons 0x12b Cancel / 0x12c Order, callback 0x21a72c, `FUN_006d351c(1)`; exec 0x21bfb0: when done,
`G+0x1f (0x94fd2b) != 0` → 購入処理 (+0x88) else browse (+0x50). 購入処理 init 0x21c180: **0x21c188 `bl 0x1e4830`**,
`FUN_006d351c(1)`, `+0x3ba8 = 0`; exec 0x21c040 → browse (0x8489dc).
`FUN_001e4830(cat)` (mode 0): dlg+0 = 0, +0x10 = 0x57 "OK!", +0x24 = "SYS_2D_UI" (string at **0x1e4b20**), +0x38/39 = 1,
+0x3a = 0; price = list vt+0x2c; if price > `FUN_0071da54(pockets)` → msg 0x124 "not enough Bells" (+1 = 1); find a
slot in the T&T mail queue `FUN_007105d4(FUN_002fb918()+0xa4f8)` else 0x125 "distribution center full"; pay
`FUN_002bfcfc(pockets, price)`, stats `FUN_006b8918`, badge `FUN_0024b448(player+0x8ae0, 0x1d, 1)`, letter
"Mail_SP_Kodanuki" with the item `FUN_00768138`, `FUN_001e4348` stores it, msg **0x126** "Your order has been placed!
… delivered … through the mail", 0x94f7e2 = 1; tail adds the price to the shop's sales EncInt (`0x1e4c7c`).

**Recommended hook (B): 0x21c188 `EBFF21A8` → `bl c_cat_order`** (r0 = BsMenuCatalog). Keeps the stock confirm dialog,
then shows our message with the stock dialog and returns to browse. Needs 2 messages appended to
`romfs/Script/Str/SYS_2D_UI.umsbt` (3 languages, 584 messages each, sections ATR1 (11-byte records) + TXT2, no
LBL1; new indices 584/585), e.g. "It went into your pockets!" / "Your pockets are full!".
**Alternative (A), Vapecord's (VC + V site): 0x21aef4 `EB17F098` → `bl c_cat_pick`**: give immediately, then change
state to browse (+0x50) instead of confirm. No dialog, no text; feedback only by SE (ids not researched, I).
Order button for non-orderable items (most clothes: 89/493 shirts orderable, `kinds.py`): the three `blx r1` at
0x21a5a4 / 0x21adf0 / 0x21afd8 → `bl gate28` (returns 0 while the debug catalog is open, else tail-jumps to r1).
Vapecord patches the first two to `mov r0,#0` unconditionally (VC).

## 6. Open recipe from the gameplay tick

Keep `item_giver_step()` exactly as it is (tab[0x191b] = 5, state 4 → 5 → 24 → 18 → 7). Add a target byte; the
state-5 request (0x6d701c, today TABIO `req`, asm) becomes C (new jump-table slot). Registers: the state-5 init
keeps r4/r5/r7/r8 live across the call (debug_tab_close §4) — AAPCS preserves them; result unused.
**No rodata write is needed**: the table byte stays 0x89, the hook substitutes the menu.

```c
/* game.h additions */
#define menu_request     FN(0x6d1ffc, int, int, int)
#define catalog_open     FN(0x6d2888, int, int)         /* (0) = T&T catalog book, as ModuleShop */
#define catalog_destroy  FN(0x21ca24, int, void *)
#define cat_order_stock  FN(0x1e4830, void, void *)
#define cat_state        FN(0x81715c, void, void *, u32, u32)
#define item_make        FN(0x2fcbb0, u16 *, u16 *, u32)  /* (Item*, id): id & 0x7fff, flags 0 */
#define give_pockets     FN(0x2bf814, int, void *, void *, int, int)
#define MENU_FLAGS 0x94fd58
#define CAT_DLG    0x98c56c

u32 cat_all[0xBA];            /* filled with 0xFFFFFFFF in blob_init */
u32 cat_found[0xBA];          /* search results as bits */
u32 *cat_bits_ptr;            /* read by the 0x1b0098 stub; 0 = stock */
/* vins: + u8 target (0x89 storage / 0x7C catalog), u8 cat_open, u8 cat_search */

int c_tab_req(int id, int arg) {                 /* replaces bl 0x6d1ffc at 0x6d701c */
    if (id != 0x89) return menu_request(id, arg);
    int ok;
    if (vins.target == 0x7C) {
        ok = catalog_open(0);                     /* mode byte, G+0x1f=2, G+7=0, SE 0x1e */
        if (ok) { vins.cat_open = 1; cat_bits_ptr = vins.cat_search ? cat_found : cat_all; }
    } else {
        ok = menu_request(0x89, arg);
        U8(DBG_STORAGE) = ok;                     /* the existing storage-giver flag 0x944e90 */
    }
    if (ok) U32(MENU_FLAGS) |= 0x18;              /* "menu in": state 5 -> state 24 (tab-5 path) */
    vins.target = 0x89;
    return ok;
}

int c_cat_destroy(void *cat) {                   /* vtable word 0x8edd34 (was 0x21ca24) */
    int r = catalog_destroy(cat);                 /* returns 2; bits still valid during teardown */
    if (vins.cat_open) { vins.cat_open = 0; cat_bits_ptr = 0; U32(MENU_FLAGS) &= ~0x18u; }
    return r;                                     /* state 24 -> 18 (map) -> 7 (tabs, player freed) */
}

void c_cat_order(u8 *cat) {                      /* replaces bl 0x1e4830 at 0x21c188 */
    if (!vins.cat_open) { cat_order_stock(cat); return; }
    u8 *dlg = (u8 *)CAT_DLG;
    dlg[0] = 0; U32(dlg + 0x10) = 0x57; U32(dlg + 0x24) = 0x1e4b20;   /* "OK!", "SYS_2D_UI" */
    dlg[0x38] = 1; dlg[0x39] = 1; dlg[0x3a] = 0;
    void **list = *(void ***)(cat + 0x1fdc);
    int id = ((int (*)(void *))((u32 *)*list)[0x20 / 4])(list);
    u16 it[2]; item_make(it, (u32)id & 0xffff);
    u8 *p = save_selected();
    int ok = id != -1 && p && save_block_ok(p + 0x55A6) && give_pockets(p + 0x6BD0, it, 0, 1);
    U32(dlg + 4) = ok ? MSG_CAT_GOT /*584*/ : MSG_CAT_FULL /*585*/;
    if (!ok) dlg[1] = 1;                          /* stock sets +1 only on its error messages */
}                                                 /* no Bells, no letter, no sales/badge stats, 0x94f7e2 untouched */

/* alternative (A) at 0x21aef4 */
void c_cat_pick(u8 *fsm, u32 fn, u32 adj) {
    if (vins.cat_open) { /* give as above with cat = fsm - 0x28; play an SE */ fn = U32(0x8489dc); adj = U32(0x8489e0); }
    cat_state(fsm, fn, adj);
}

/* debug menu: new choice "Catalog" -> vins.target = 0x7C; vins.cat_search = 0; then the same M_GIVE path.
   Search: fill cat_found from the computed IDs, vins.cat_search = 1, vins.target = 0x7C, M_GIVE. */
```
`markCollected = 1` in `give_pockets` matches every stock pocket write (and the storage giver); pass 0 to keep the
save's catalog bits untouched.
Stubs in asm (start.S): `cat_bits` (§3) and
```
gate28:   ldr ip, =vins_cat_open ; ldrb ip,[ip] ; cmp ip,#0 ; movne r0,#0 ; bxne lr ; bx r1   @ lr intact
```

### Patch list
| site | stock | new |
|---|---|---|
| 0x1b0098 | E2877EC2 `add r7,r7,#0xc20` | `bl cat_bits` |
| 0x6d701c | (TABIO req) | `bl c_tab_req` (replaces asm `req`) |
| 0x8edd34 (BsMenuCatalog vt+0x18) | 0x0021ca24 | `c_cat_destroy` |
| 0x21c188 | EBFF21A8 `bl 0x1e4830` | `bl c_cat_order` (B) — or 0x21aef4 EB17F098 → `bl c_cat_pick` (A) |
| 0x21a5a4, 0x21adf0, 0x21afd8 | E12FFF31 `blx r1` | `bl gate28` |
| SYS_2D_UI.umsbt | 584 msgs × 3 | + 2 messages (B only) |
| optional 0x21be4c / 0x21baf0 | `bl 0x529c80` / `bl 0x521d3c` | Search book outside shop rooms: Vapecord returns 0 / 1 (VC) |
All sites are ±32 MB from 0xAF9000 (BL range OK). None is patched today (stock words checked).

Search book (book 5) in town: the results object (this+0x3bac, 0x1c24 B) is allocated only in rooms 0x39–0x3C
(`FUN_005b43b0`, 0x21c6bc) (V); Vapecord refuses the keyboard there (VC). With our own search results the stock
search is redundant — gate it (optional row) or ignore.

Close: the catalog closes itself (Quit/B on the book screen → 選択退場 0x21bcb4 → `FUN_005210a8`) → destroy (vt+0x18)
→ `c_cat_destroy` clears 0x18 → stock tab return (V by analogy with the chest path; destroy word V).

## 7. Risks / open questions → live tests
1. **Heap in town**: FtrList (0xE2F58 B) etc. come from `FUN_00569d50()` heap; failure paths of `FUN_002fd108` not
   read. Vapecord opens the catalog anywhere (VC), but our mod changes memory (DLLHeap patch). Open every book in town.
2. **Preview outdoors**: model actor under BsFtrMgr in town; where it stands, whether the top screen frames it,
   interaction with our outdoor-furniture hooks (fillers, fgobj hiding), StageHeap bank budget. Also check a room
   without BsFtrMgr (no model expected, no crash).
3. Dialog `+1` byte meaning (only set on stock errors) and that indices 584/585 load after appending ATR1/TXT2.
4. `FUN_006d2888` uses request arg 0 (tab uses 1): only effect found is SE stop at 0x6d283c when the last menu closes
   (V scan of `[G,#4]` reads; I that there is no other reader).
5. Spawn failure after an accepted request would leave 0x18 set (tab bar waits in state 24) — same caveat as the chest;
   variant: set 0x18 in BsMenuCatalog create's last step instead.
6. Pockets-full / give / dialog sequence twice in a row; Quit and B both return the tab bar, map and player.
