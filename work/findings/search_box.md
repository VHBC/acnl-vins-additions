# search_box — "Search" in the debug menu: the game's own keyboard, item-name search, results in the item giver

USA Welcome amiibo, code.bin + romfs CROs. Static research only. **V** = read in raw disassembly (`tools/xr.py`,
capstone on `work/romfs/*.cro`) or the decompile; **I** = inferred; **VC** = from Vapecord, not re-proved.
Scratch: `work/findings/scratch_search_box/` (`st.py` state-table dumper, `names.py`/`stats.py` item-name
statistics from `STR_Item_name.umsbt`, `croimp.py` CRO→static import scan, `vill*.py`/`vdis2.py` ModuleVillage
disassembly with resolved imports/relocs, `vt44.py` virtual-slot call scan).

## 1. Summary

* The game's software keyboard is **`BsSkb`** (vtable 0x8f799c, profile **0x23e**, size 0x1228). It is driven by
  three globals that the opener fills **before** spawning it: the parameter block **`SKB_CFG = 0xad6140`**, the
  keyboard state block **`SKB = 0x95e0c8`** (mode byte, close-request byte, buffer pointers, TextManager), and the
  instance pointer **`*(u32*)0x950648`**. The user types **directly into a u16 buffer that the opener supplies**
  (`*(u32*)0x95e0f0`); there is no copy-out step. (V)
* Every stock free-text input uses it: chat (tab 6 → menu 5 `BsMenuChat`, mode 0), passport comment (mode 1),
  friend chat (3), design name (0xd), **catalog search (0xe, title "Search for what?")**, bulletin board (0xf),
  letter (0x10), Dream Address (0x12). Most spawn BsSkb as a child of their own menu; **ModuleVillage opens it as a
  top-level menu, id 0x61** (`FUN_006d24e8` → `0x6d1ffc(0x61,…)` / `0x6d265c(0x61)`). BsSkb does the tab-bar
  handshake itself (MENU_FLAGS 8 at window-in, 0x10 at button-in, `&= ~0x38` in its destroy). (V)
* **Recipe:** reuse our tab-5 drive (`item_giver_step`) but make the state-5 request ask for **menu 0x61** instead
  of 0x89 after filling SKB_CFG/SKB exactly as the catalog search does (mode 0xe, max 20 chars, our buffer). Set
  `MENU_FLAGS |= 0x18` on accept (as TABIO does) so the tab bar takes the no-back-tab path (state 24). Our tick plays
  the parent's role: when `*(u8*)0x95e0c9` (close request) becomes 1 call `skb->vt[0x44](skb)` **once**; when
  `*(u32*)0x950648` returns to 0 read **`*(s32*)(0xad6140+0x138)`: 2 = Confirm, 1 = Quit**. The tab bar then runs
  its own return path (map, tabs, player released). (V for each step; the whole sequence is untested live.)
* Names: `STR_Item_name.umsbt` (resident Str file) has **one message per Item.bin id** (5931 = 0x172B, index =
  id − 0x2000), the same table for furniture/clothes/fish/bugs/tools/everything. No article/plural text — only a
  leading grammar tag `<14.0:4 bytes>`; max 20 visible chars. `FUN_002fe7f4` works but is heavy; for a scan use
  `FUN_0075be20` once to locate the loaded TXT2 and read all 5931 strings directly (≈ a few ms). (V)
* Results: point the ChangeStockWarehouse `get`/`pages` vtable words at blob C functions; in search mode
  `id = results[page*10+slot]`, pages = ⌈n/10⌉ (≤ 99 → cap at 990 results). No cheap title text in the storage
  screen; the keyboard itself already shows "Search for what?". (V for the hooks, I for the absence of a title pane)

## 2. The keyboard (BsSkb)

### 2.1 Identity (V)
* menuId → profile table (BSS u16 at 0x98c3e4, built by 0x7877d4; `menuprof.py`): **0x61 → 0x23e = BsSkb**,
  0x05 → 0x23f = BsMenuChat, 0x89 → 0x230 = BsMenuChest (note `work/profiles.txt` names are listed one index
  low: its "0x23d BsSkb" row is profile 0x23e). Proof: BsMenuChat's window-in init 0x193368 spawns
  `FUN_00529c80(*(u16*)0x887386 = 0x23e, this, 0, 0)` and its other states treat the result as the keyboard
  (`0x57f2b8(skb)` = `skb+0x574 state == 2`), and the profile factory 0x7f1df4 builds vtable 0x8f799c "BsSkb".
* Tab table 0x85376c = `00 01 02 03 04 07 05 06 02 02 03 00`: **tab 6 = menu 5 = chat keyboard**, tab 7 = menu 6
  (BsMenuReaction). Tab 5 = our debug tab (byte patched 7 → 0x89).
* BsSkb vtable: +0xc create 0x57f30c (5-step loader on `skb+0x1210`), +0x18 destroy 0x580524, +0x24 exec
  0x580324, **+0x44 close 0x57be18**. State table 0x854368 (names: window in, window out, button in, button out,
  wait, return wait, ng check, …, keyset load, idle); exec PTMF list 0x854288.
* Layouts (create step 1): `Layout/Swkbd/swkbd_common.arc` always; then by mode `*(u8*)0x95e0cb`:
  0..3 → `Layout/Key/key16.arc`, 0xf → `Layout/Board/board.arc`, 0x10 → `Layout/Letter/ltr.arc`, anything else →
  `Layout/common/cmn_title_win.arc` (title window). Key layout by `*(u32*)0xad6544`: qwerty/kana/grid/cell
  (`swkbd_*.arc`, user setting, defaulted per region by `FUN_00523b24(0xad6540)` for modes other than 0/3/0x11/0x12).
* Title text by mode (`FUN_00507e5c`, SYS_2D_UI msg): 4 0xa5 "What's your name?", 5 0xa4 "Enter town name!",
  6 0xa6 nickname, 7 0xa7 catchphrase, 8 0xa8 greeting, 9 0xa9 "Name the exhibit!", 0xa 0xab "Request which
  song?", 0xb 0xad player name, 0xc 0xac town name, 0xd 0xaa "Name your design!", **0xe 0xb8 "Search for what?"**,
  0x11/0x12 0x9f "Enter Dream Address!". (V: jump table at 0x507e80, strings from SYS_2D_UI.umsbt lang 0)

### 2.2 Globals (V)
`SKB_CFG = 0xad6140` (opener writes, keyboard reads; `FUN_00523d88`, called from the BsSkb ctor 0x580d88, resets
most other fields at open and sets **+0x138 = −1**):

| off | stock search value (0x21bdb0) | meaning |
|---|---|---|
| +0x04 | 1 | button set: 0 = one button (+0x588), **1 = two buttons [Quit, Confirm]** (+0x58c), 2 = three (+0x590) |
| +0x08 | 2 | (all openers 2; ModuleVillage 4) **I**: input class |
| +0x18 | 0 | validation flags: 0x10/0x20 route Confirm through "ng check" (comment uses 0x20 = "no numbers") — keep 0 |
| +0x20 (u16) | 0x14 (US/EU) / 0xc (JP) | **max characters**; TextManager max; `0x95e0ec = max+1` |
| +0x113/+0x114 | 0 / 0 | |
| +0x11a/+0x11b/+0x11c | 1 / 1 / 1 | (chat etc.: 0 / – / 1) **I** |
| **+0x138** | — | **result: 1 = Quit (left button), 2 = Confirm (right button)**, −1 while open |

`SKB = 0x95e0c8`: +1 **0x95e0c9 close request** (`FUN_00523d60(1, result)` sets it and +0x138); +2 **0x95e0ca
"keyboard owns the buffer"** (destroy `FUN_005242d4` frees `*0x95e0f0` if set — must be **0**); +3 **0x95e0cb
mode**; +0x20 **0x95e0e8 initial-text pointer** (sanitised in place, catalog passes the same buffer); +0x24
0x95e0ec = max+1; +0x28 **0x95e0f0 text buffer** (TextManager+0x10); +0x34 **0x95e0fc TextManager*** (Vapecord
CHATPOINT; +8 length, +0xc max, +0x10 buffer, +0x14 cursor). `*(u32*)0x950648` = BsSkb instance (create step 4
stores it, destroy clears it). `0x98c508[0..2]` = SYS_2D_UI ids of the button labels, 0x248 = default ("Quit" 0x4c /
"Confirm" 0x4f); `FUN_006d2750()` resets them (BsSkb destroy calls it too).

### 2.3 Stock openers (V; config read from disassembly)
| opener | mode | max | how spawned | result handling |
|---|---|---|---|---|
| BsMenuChat (menu 5, tab 6) create 0x193518 / "window In" init 0x193368 | 0 | 0x20 | child, `0x529c80(0x23e, this,0,0)` | "send" exec 0x1933c4: on `skb+0x574 state==2` sends `this+0x4c` as chat, clears via `FUN_00523658(tm,0,-1)`, stays open; closes on MENU_FLAGS 0x20 |
| BsMenuInputComment 0x2d9c1c | 1 | 0x20 | child | |
| BsMenuFriendChat 0x2adef8 | 3 | 0x20 | child | |
| MyDesign "名前入力ウィンドウ" 0x196168 | 0xd | | child | |
| **Catalog "検索内容入力" 0x21bd50** | **0xe** | **0x14/0xc** | child | exec 0x21ba84: `if (skb && *0x95e0c9) { skb->vt[0x44](skb); skb = 0 }`; when `*0x950648 == 0 && skb == 0`: `cfg+0x138 != 1 && !FUN_00521d3c(2 /*B held*/)` → search, else back to list |
| board 0x2857d0 | 0xf | 0xc0 | child | |
| 0x1fdfd8 (letter family, mode from r4; 0x10 = letter) | var | var | `0x529d08` | |
| **ModuleVillage.cro +0x6cb4** | 0x12 | 0xb | **top-level menu 0x61** via static `0x6d24e8(1)` | polls `0x95e0c9`, then waits `*0x950648 == 0`, reads `cfg+0x138` (2 = OK, 1 = cancel) and its buffer |

### 2.4 Life cycle of a BsSkb (V)
1. Create (several frames): step 0 returns "wait" while another BsSkb exists (`*0x950648 != 0`); step 1 loads
   layouts and allocates the button set chosen by cfg+4; step 4 sets the first state "window in",
   `*0x950648 = this`, `MENU_FLAGS &= ~0x10`.
2. window in (init 0x57d9a8): `MENU_FLAGS = MENU_FLAGS & ~0x90 | 8`; button in (init 0x57d87c): `|= 0x10`; then
   "wait" (exec 0x57c358) = typing.
3. Button set 1: left button → `skb+0x11e4 = 1; FUN_00523d60(1,1)` (immediate close request, cancel); right
   button → `skb+0x11e4 = 2; FUN_00522ae0(tm,1)` (commit IME composition) → "return wait" (0x57e300) →
   `FUN_00523d60(1, skb+0x11e4)` → `0x95e0c9 = 1, cfg+0x138 = result` → back to "wait" with buttons disabled.
   **BsSkb never closes itself**: every stock parent calls `skb->vt[0x44]` (0x57be18: buttons off, → button out →
   window out → `FUN_005204b0(this)` delete). 115 call sites of slot +0x44 were scanned (`vt44.py`); none is generic
   menu-manager code, the keyboard ones are 0x195fd8, 0x1fe648, 0x21bac4, 0x2ae110/0x2ae154, 0x2d9e80/0x2d9eb0,
   0x2da6a8 (and chat's `bx` at 0x193484). (How ModuleVillage's mode-0x12 keyboard closes was not found — its mode
   0x11/0x12 runs an extra `skb+0x568->vt[0x18]` in "wait", **I**: mode-specific.)
4. Destroy 0x580524: frees layouts, `FUN_005242d4` (deletes the TextManager; frees the buffer only if 0x95e0ca),
   `*0x950648 = 0`, **`MENU_FLAGS &= ~0x38`**, `FUN_006d2750()`. cfg+0x138 survives (ModuleVillage reads it after).

### 2.5 Text access (V; VC for the helpers)
* Typed text is in **our buffer** (null-terminated: ModuleVillage scans it to the terminator; `FUN_00523658` writes
  the terminator), length = `*(u32*)(*(u32*)0x95e0fc + 8)` while open.
* Prefill (optional, **I**): after `*0x95e0fc != 0`, `FUN_00523658(tm, const u16 *s, -1)` sets the text (clamped
  to max) and refreshes the line view; chat uses `(tm, 0, -1)` to clear. Vapecord: insert char
  `FUN_00522b24(tm, ch, pos, 0, 0)`, delete `FUN_005230d4(tm, pos, n)`, "keyboard open" `FUN_0052389c()` (=
  `*(0x95e0fc)+4` LineManager) — VC (USA-WA column).

## 3. Opening it from the gameplay tick (recipe)

### 3.1 Why menu 0x61 through the tab bar (V)
* Same reasons as the item giver (debug_tab_close §5): the tab bar's state 4 stops the player (mode 7), takes the
  map down and sets MENU_FLAGS bit 4, without which BsMenuMgr spawns nothing in town; spawning BsSkb ourselves
  as a child would put it over the live BsMenuMap.
* State-5 exec 0x6d6d44 for index 5: if bit 8 is set **and** 0x10 is set → state 24 (wait until bit 8 clears, no back
  tab). If 8 is set but 0x10 is not, it takes the **normal** path (back tab, then state 3 with back armed). BsSkb sets
  8 a few frames before 0x10 and ignores the 0x20 close request a back tab would send, so **set 0x18 on accept**
  (like TABIO does for 0x89); BsSkb's window-in keeps 8, its destroy clears 0x38 → state 24 → 18 → 7 → 3.
* BsSkb (MenuBase family: shares 0x6aa8c4/0x6aa9bc/0x6aa8c8/0x6aa8ec/0x6aa904 with other menus) is a legal
  top-level menu: the stock ModuleVillage path requests exactly id 0x61 (`croimp.py`: ModuleVillage imports
  static 0x6d24e8; call at file offset 0x6dbc).

### 3.2 Patch: let the state-5 request choose the id
The `req` hook at 0x6d701c (build_mod.py TABIO, asm) only knows 0x89. Recommended: point the 0x6d701c `bl`
at a new blob jump-table slot and do it in C (the TABIO `close` hook on 0x8eb8bc stays):
```c
#define menu_request  FN(0x6d1ffc, int, int, int)        /* (id, arg) -> 1 accepted */
#define MENU_REQ      0x94fd0c                            /* +0x50 extra word */
#define MENU_FLAGS    0x94fd58
#define DBG_LIST      0x944e90                            /* u8, patch AD: storage shows the debug list */
#define SKB_CFG       0xad6140
#define SKB_MODE      0x95e0cb
#define SKB_CLOSE     0x95e0c9
#define SKB_OWNBUF    0x95e0ca
#define SKB_INIT      0x95e0e8
#define SKB_BUF       0x95e0f0
#define SKB_INST      0x950648
#define skb_labels_default FN(0x6d2750, void, void)
#define KBD_MAX 20
u16 kbd_buf[32];

static void kbd_config(void) {                            /* = catalog search 0x21bdb0..0x21be40 */
    u8 *c = (u8 *)SKB_CFG;
    for (int i = 0; i < 32; i++) kbd_buf[i] = 0;
    skb_labels_default();                                  /* buttons "Quit" / "Confirm" */
    U32(c + 4) = 1; c[0x11a] = 1; c[0x11b] = 1; c[0x11c] = 1;
    U32(c + 8) = 2; U32(c + 0x18) = 0; c[0x113] = 0; c[0x114] = 0;
    *(volatile u16 *)(c + 0x20) = KBD_MAX;
    U8(SKB_MODE) = 0xe;                                    /* title "Search for what?" */
    U32(SKB_INIT) = (u32)kbd_buf; U32(SKB_BUF) = (u32)kbd_buf;
    U8(SKB_OWNBUF) = 0;                                    /* our buffer: the keyboard must not free it */
}
int c_tab_req(int id, int arg) {                           /* from 0x6d701c: r0 = 0x85376c[tab], r1 = 1 */
    if (id != 0x89) return menu_request(id, arg);          /* other tabs: stock */
    int kbd = (vins.want == WANT_KBD);
    if (kbd) { kbd_config(); id = 0x61; }
    int ok = menu_request(id, arg);
    U8(DBG_LIST) = (!kbd && ok);
    if (ok) {
        U32(MENU_FLAGS) |= 0x18;                           /* -> tab state 24 (no back tab) */
        if (kbd) { U32(MENU_REQ + 0x50) = -1; vins.menu = M_KBD; vins.timer = 0; vins.skb = 0; }
    }
    if (kbd) vins.want = 0;
    return ok;
}
```
(`U32(MENU_REQ+0x50) = -1` copies what the stock wrapper 0x6d24e8 does; harmless, **I** that BsSkb ignores it.)

### 3.3 Tick (inside `menu_tick`, after the debug choice "Search")
```c
case M_SEARCH0:                     /* chosen in the debug window */
    vins.want = WANT_KBD; vins.menu = M_GIVE; vins.timer = 0; vins.stopped = 0;   /* reuse item_giver_step */
    break;                          /* item_giver_step drives tab state 4; c_tab_req switches to 0x61 */
case M_KBD: {                       /* request accepted; keyboard being built */
    u32 skb = U32(SKB_INST);
    if (skb) { vins.skb = skb; vins.menu = M_KBD_UP; }
    else if (++vins.timer > 300) vins.menu = M_IDLE;       /* never appeared (tab bar would wait in state 24) */
    break; }
case M_KBD_UP:
    if (vins.skb && U8(SKB_CLOSE)) {                        /* Quit or Confirm pressed: do the parent's job once */
        void *s = (void *)vins.skb; vins.skb = 0;
        (*(void (**)(void *))(*(u32 *)s + 0x44))(s);       /* BsSkb::close 0x57be18 */
    }
    if (U32(SKB_INST) == 0) {                               /* destroyed: tab bar returns by itself */
        int res = *(volatile s32 *)(SKB_CFG + 0x138);
        vins.menu = M_IDLE;
        if (res == 2 && kbd_buf[0]) { search_items(kbd_buf); vins.menu = M_SEARCH_SHOW; vins.timer = 0; }
    }
    break;
case M_SEARCH_SHOW:                 /* open the giver again, now in result mode */
    if (vins.found == 0) { show(pl, MSG_NOT_FOUND); vins.menu = M_STATUS; break; }   /* optional message */
    vins.want = WANT_RESULTS; vins.menu = M_GIVE; vins.timer = 0; vins.stopped = 0;
    break;
```
* `item_giver_step` already waits for the tab bar to be back in state 3 (`tab+0x20 == 0x6d5430`, `tab[0x1910]`,
  `menu_can_open()`); the return path 24 → 18 → 7 needs the map rebuilt, so raise its 180-frame timeout (300).
* `hook_player_exec` must keep running while the keyboard is up (**I**: AcPlayer execute runs while a bottom
  menu is open; the player is only frozen by mode 7). If not, poll from another per-frame hook (the BsFtrMgr frame
  hook of patch E also runs every frame).
* B button: the catalog additionally treats "B held when the keyboard vanished" as cancel (`FUN_00521d3c(2)`);
  with `res == 2` only, we already ignore anything that is not Confirm.

## 4. Item names

### 4.1 Source (V)
* `FUN_002fe7f4(void *buf, const Item *it, void *ctx)` → `IWord *`: builds a **`script::WordFix<33>`** in `buf`
  (+0 vtable 0x909f18, +4 `u16 *` = buf+0x18, +8 capacity 33, +0xc..+0x17 attrs, **+0x18 u16[33]**; needs ≥ 0x5c
  bytes) and fills it with `FUN_0056de54(word, it, ctx)`:
  - `msgmgr = *(void **)0x95debc` (0 → empty);
  - id < 0x2000 with `(id & 0x6000) == 0x4000` → SYS_2D_UI msg 0x25; other ids < 0x2000 → nothing;
  - Item.bin category 0x47/0x48 (ids 0x33A7..0x33BB) → player-made names from the item flags / ctx;
  - everything else → **`STR_Item_name[id − 0x2000]`** via `FUN_00312a4c(msgmgr, word, "STR_Item_name"
    (0x895c9c), idx)` if `idx < count`; empty result → fallback text `*0x95e0bc`.
  So furniture, clothes, fish, bugs, sea creatures, tools, fruit, songs, fossils, art … all come from one table.
* `STR_Item_name.umsbt` (romfs `Script/Str/`, in the resident Str list at 0x8913e4 → **I**: always loaded; the
  storage tooltip shows names in town): 3 languages (en/es/fr), **5931 messages each = Item.bin size**, TXT2 only
  (no labels), UTF-16. Each name = grammar tag `0E 00 | 0E 00 | 00 00 | 04 00 | 4 bytes` (group 14 type 0:
  article index etc.) + text + 0. **No "a/an/the" and no plural text** (articles live in `STR_Article`, chosen by
  the tag at message-insertion time). Max visible length 20 (`blue-hydrangea start`). 106 ids have empty names
  (unused: 0x2037, 0x2061–0x2088, 0x2186–0x2188, 0x22E0, 0x23E9, 0x2493–94, 0x267F, 0x2681, 0x26F6–F7, 0x2887,
  0x28F4, 0x30A3–A7, 0x30B2–B3, 0x30D0–D1, 0x324D, 0x3263, 0x33A7–0x33BB, 0x340C–0x3419, 0x341E, 0x36B8, 0x36BA,
  0x3727–0x3729). `STR_Item_name_search` is the JP reading table (empty in English); `STR_Item_search_keyword`
  holds the catalog's 19 keyword groups ("Seat/Chair/Stool", "Lamp/Light/Lantern", …).
* Whether WordFix keeps the tag in its buffer is not proved (copy is `vt+0x14` = 0x81d86c → tag-aware
  `FUN_005fcca4`); skip tags yourself in any case.

### 4.2 Cost and the fast path
* `FUN_002fe7f4` per id: WordFix init + two Item.bin lookups + `FUN_0075bdac` (walk of the loaded-message list
  with string compares, mutex) + `FUN_0075be20` (same walk + mutex) + a tag-aware copy. Estimated tens of µs → a
  5931-id scan ≈ 0.1–0.3 s (**I**, not measured): acceptable once, but a visible hitch.
* **Fast path (V for every link):** `int FUN_0075be20(void *msgmgr, WordRes *out, const char *file, int idx)`
  returns 1 and sets `out->p` (+4) = `FUN_001597e0(...)` = **TXT2 base + offs[idx]** (pointer into the loaded MSBT;
  `FUN_001597e0` = `if (idx < t[0]) return (u8*)t + t[idx+1]`). For this file offs[0] = 4 + 4·5931 = **0x5CB0** in
  all three languages, so one call gives the whole table:
```c
#define msg_get FN(0x75be20, int, void *, void *, const char *, int)
static const u32 *item_txt2(void) {                 /* TXT2 of the loaded STR_Item_name, or 0 */
    u32 r[3] = { 0x90a570 /* script::WordRes */, 0, 0 };
    void *mgr = *(void **)0x95debc;
    if (!mgr || !msg_get(mgr, r, (const char *)0x895c9c /* "STR_Item_name" */, 0)) return 0;
    const u32 *t = (const u32 *)(r[1] - 0x5cb0);
    return (t[0] == 0x172b && t[1] == 0x5cb0) ? t : 0;  /* sanity: count + first offset */
}
static const u16 *item_name_raw(const u32 *t, int idx) { return (const u16 *)((const u8 *)t + t[idx + 1]); }
```
  Then a full scan is ~5931 × ~20 chars of compares (≈ a few ms on O3DS, **I**) — one frame.

### 4.3 Enumeration (V)
* Every id 0x2001..0x372A belongs to exactly one category of table 0x877770 (checked against
  `categories.txt`: no gaps, no overlaps). Search space = `idx 1..0x172A` (id 0x2000 = "Mii").
* Skip: empty names (after tag strip); categories **0x47/0x48** (player-named, 0x33A7–0x33BB, empty here anyway);
  **0x93/0x94** (0x34CE–0x3725 "wall" duplicates of shirts/dresses, same names as the real clothes). Ranges at run
  time: `FUN_005359fc(cat)` → entry (+0 u16 first id, +4 u32 count), as patch AD's `get` already uses.
  Remaining searchable ids: **5226**; 148 names repeat (paintings ×4, mannequin ×4, songs in cat 0x2F and 0x31).
* Category byte of an id: `FUN_002fcb34(const Item *)` (0x9B = invalid), or Item.bin +0x0A.
* Hit counts (English): "chair" 96, "a" 3465, "e" 3668 → cap the result list.

### 4.4 Search (pseudo-C)
```c
#define RES_MAX 990                                   /* 99 pages x 10: page label has 2 digits */
u16 results[RES_MAX]; int found;
static u16 fold(u16 c) { return (c >= 'A' && c <= 'Z') || (c >= 0xC0 && c <= 0xDE && c != 0xD7) ? c + 32 : c; }
static int name_has(const u16 *s, const u16 *q, int qn) {
    u16 n[40]; int len = 0;
    while (*s && len < 40) {
        if (*s == 0x0E) { s += 4 + (s[3] + 1) / 2; continue; }   /* tag: 0E grp type size(bytes) data */
        if (*s == 0x0F) { s += 3; continue; }                    /* closing tag */
        n[len++] = fold(*s++);
    }
    for (int i = 0; i + qn <= len; i++) { int j = 0; while (j < qn && n[i + j] == q[j]) j++; if (j == qn) return 1; }
    return 0;
}
static void search_items(const u16 *in) {
    u16 q[KBD_MAX + 1]; int qn = 0;
    while (in[qn] && qn < KBD_MAX) { q[qn] = fold(in[qn]); qn++; }
    while (qn && q[qn - 1] == ' ') qn--;              /* trailing spaces */
    found = 0;
    const u32 *t = item_txt2(); if (!t || !qn) return;
    u32 skip_lo = 0x33A7, skip_hi = 0x33BB, wall_lo = 0x34CE, wall_hi = 0x3725;  /* or from FUN_005359fc */
    for (int idx = 1; idx < 0x172b && found < RES_MAX; idx++) {
        u32 id = 0x2000 + idx;
        if ((id >= skip_lo && id <= skip_hi) || (id >= wall_lo && id <= wall_hi)) continue;
        if (name_has(item_name_raw(t, idx), q, qn)) results[found++] = id;
    }
}
```

## 5. Showing the results in the item giver

* Today (patch AD) the 4 ChangeStockWarehouse vtable words point into CAVE3 asm: `0x8f472c` pages (+0x20),
  `0x8f4740` get (+0x34), `0x8f4744` set (+0x38, discard), `0x8f474c` find-empty (+0x40, −1). Only **pages** and
  **get** need a result mode; re-point those two words at blob jump-table slots (C), keep set/empty in CAVE3.
* Cabinet fields (V, debug_items_money §1.3): `cab+0x185c` tab (0..3), `cab+0x1860+4*tab` current page (1-based),
  **`cab+0x1870` page count** (shared by all tabs; wrap). Label: `FUN_00267188` prints current/total with
  `FUN_00312c4c(buf, n, 10, 10, 4)` into text boxes cab+0x1798 / cab+0x16d4 — keep pages ≤ 99.
```c
typedef struct { u16 id, flags; } Item;
static Item scratch[10];
#define cab_pages_stock FN(0x31ccd0, void, void *)
#define cab_get_stock   FN(0x723c68, Item *, void *, int)
void c_cab_pages(u8 *cab) {                         /* vtable word 0x8f472c */
    cab_pages_stock(cab);                            /* sets 9 pages and refreshes the 10 slots */
    if (!U8(DBG_LIST)) return;
    U32(cab + 0x1870) = vins.results ? (found ? (found + 9) / 10 : 1) : 180;
    /* (the stock refresh above already ran with the old count; slots are re-read on every page change) */
}
Item *c_cab_get(u8 *cab, int idx) {                 /* vtable word 0x8f4740, r0 = cabinet, r1 = index */
    if (!U8(DBG_LIST)) return cab_get_stock(cab, idx);
    int slot = (*(int (**)(void *, int))(*(u32 *)cab + 0x28))(cab, idx);   /* idx -> 0..9 as the stock getter */
    if ((u32)slot > 9) slot = 0;
    int tab = U32(cab + 0x185c), page = U32(cab + 0x1860 + 4 * tab) - 1, k = page * 10 + slot;
    u16 id = 0x7ffe;
    if (vins.results) { if (k < found) id = results[k]; }                    /* same list on every tab */
    else id = category_item(tab, k);                                        /* the existing TABCATS walk */
    scratch[slot].id = id; scratch[slot].flags = 0;
    return &scratch[slot];
}
```
  Clear `vins.results` when the giver closes (DBG_LIST 1 → 0, i.e. TABIO `close` ran) or when the normal "Item
  giver" entry is chosen. Taking/dropping/stack-split keep working through the unchanged set/empty hooks.
* Title / tab labels: the storage layout `cng_strg_itm` has graphic tabs (`G_tab_00`/`P_tab_00` panes, 0x1c57d8)
  and no title text pane was found in ChangeStockWarehouse/BsMenuChest (only the page-number text boxes and the
  name tooltip `FUN_0031e510(chest+0x9234, …)`) → **not cheap**; **I**. The query is already visible as the
  keyboard's "Search for what?" window, and "nothing found" can be a SYS_Player status message (SYS_2D_UI has the
  stock text 0x127 "The item you are searching for could not be found." but that file is not the player's message
  file; add an own SYS_Player message).

## 6. Patch list (proposal)
| site | now | new |
|---|---|---|
| 0x6d701c `bl` (tab state-5 request) | `bl TABIO` (0x14e670) | `bl JT(n)` → `c_tab_req` (§3.2); TABIO `req` becomes unused, its `close` (0x8eb8bc → TABIO+0x30) stays |
| 0x8f472c (pages) | CAVE3+8 | `JT(n+1)` → `c_cab_pages` |
| 0x8f4740 (get) | CAVE3+12 | `JT(n+2)` → `c_cab_get` (move the category walk to C or call CAVE3+12's body for non-search) |
| SYS_Player.umsbt menu message | 6 options | add "Search" (choice window max 6 options: replace one or chain a second page) |
No rodata byte change (0x85376c[5] stays 0x89; c_tab_req substitutes 0x61 at request time).

## 7. Risks / open questions (live tests)
1. **Keyboard as a top-level menu in town**: stock only ModuleVillage does it (mode 0x12). Test that mode 0xe shows
   the title window + keyboard, Quit/Confirm, and that the tab bar returns (map, tabs, player moves) after both
   buttons. If the window looks wrong, try mode 1 (key16 layout, title-less, max 32; keep cfg+0x18 = 0).
2. If BsMenuMgr accepts 0x61 but the spawn fails (heap), MENU_FLAGS keeps 0x18 and the tab bar waits in state 24
   forever (same risk as patch AD). Mitigation: in M_KBD after the timeout, `MENU_FLAGS &= ~0x18` if
   `*0x950648 == 0` and `*(0x98c500) == 0`.
3. Must call `vt[0x44]` exactly once per keyboard (each call restarts "button out"); clearing `vins.skb` does that.
4. B on the keyboard: not traced (backspace vs. cancel). The catalog treats "B held" as cancel; we only accept
   result 2 with non-empty text.
5. `hook_player_exec` running every frame while the bottom menu is open (I). Verify `vins.frames` increments.
6. Language: the loaded STR_Item_name is the active one (es/fr names also work; fold covers Latin-1 accents
   only for case, not accent-insensitive matching).
7. STR_Item_name resident in every room (I; the in-town item tooltip implies it). `item_txt2()` returns 0 if not.
8. `cfg+0x11a..0x11c` / `+8` meanings unknown; copying the catalog's values for mode 0xe is the safe choice.
