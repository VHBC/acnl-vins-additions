# debug_ui_button — a native "Debug" button in the bottom-left of the town touch screen

Static research only (code.bin = stock USA Welcome amiibo, `work/dc`, `tools/xr.py`). Every address below
was read in raw disassembly or in the decompile unless it is marked **inferred**.
Scratch: `work/findings/scratch_debug_ui/` (`darc.py` = darc lister + BCLYT pane/anim dumper,
`clim.py` = A4/A8/LA4 BCLIM viewer, `arc/romfs/Layout/Menu/menu_tab.arc` extracted, `x_menu_tab/` unpacked).

## 1. Summary

* The bottom-screen tab bar is the process **BsMenuTab** (vtable 0x8f9384, size 0x19b8, real profile 0x218,
  child of BsMenuMgr at `*(0x94fd3c)+0x1e0`). It loads **`Layout/Menu/menu_tab.arc`** (darc) →
  `blyt/menu_tab.bclyt` (320x240, origin = screen centre, +y up).
* It has **11 table-driven buttons** (hard-coded count 0xb everywhere). Button **index 5 = `N_plus_00` /
  `B_plus_00`, the "plus" side-tab in the bottom-left corner** — exactly the empty spot. It is the online
  "people here" button (menu id 7) and is hidden only because `FUN_00300904()` (online session) returns 0
  (single verified test at **0x6d5014**).
* Cheapest native-looking route: **reuse button 5** — 1 instruction to always show it, a small cave hook at
  **0x6d54d0** (the "a new tab was decided" spot of the tab-select state) that runs our debug action and then
  takes the game's own "refuse/cancel" path, plus an optional RomFS `menu_tab.arc` that relabels the tab
  ("Debug" text or icon instead of the three person silhouettes). No new pane, no new button object.
* Bottom-screen menus are opened with **`request_open_menu(menuId, 1)` = `FUN_006d1ffc`** (Vapecord
  OPEN_MENU, same address) → BsMenuMgr spawns `profile = u16 table 0x98c3e4[menuId]`.
* **No reusable in-game debug menu exists.** `sead::DebugMenuSkinDefault` is only a static object;
  the HostIO nodes (EditHostIO, MailboxHostIO, …) have a one-slot vtable `0x74de5c: mov r0,#1; bx lr`
  (stubbed in retail); `Layout/debug/nameTest.arc` is an unreferenced string and the file is not in RomFS.

## 2. How the tab bar works (verified)

### 2.1 Process tree and globals
| what | address / offset |
|---|---|
| menu globals G | `0x94fd0c` (G+2 request state, G+3 requested menu id, G+4 arg, G+0x30 = BsMenuMgr*) — Vapecord names `0x94fd58` MENU_FLAGS |
| BsMenuMgr* | `*(0x94fd3c)` (= G+0x30). Create `0x6d3e28` spawns children: +0x1f4 profile 0x216, +0x1d8 0x217 (BsMenuMain), +0x1dc 0x260 (BsMenuBg), **+0x1e0 0x218 (BsMenuTab)** (u16s at 0x887336/38/ca/3a; `work/profiles.txt` index = id-1) |
| BsMenuTab create | `0x6d8b3c`: `FUN_00567e24(this+0x38,"Layout/Menu/menu_tab.arc")`, `FUN_006d487c` (layout + panes), `FUN_006d5ed8` (buttons), `FUN_006d8880`, state table 0x85385c (0x1b states) |
| BsMenuTab execute | `0x6d8c3c` (vtable slot 0x8f93a8), runs only when `this+0x1910` (= BsMenuMgr+0x38 "tabs active") != 0 |
| BsMenuTab draw | `0x6d884c` |
| open-menus list | `0x98c4fc` (+4 head; node+0xc = MenuBase*, MenuBase+0x24 = menu id). Menu-id-open test `FUN_006d1f38(id)` |
| touch state TOUCH | `0xad56e0`, updated each frame by `FUN_001b735c` (from `FUN_001b666c`) |

### 2.2 Layout (menu_tab.bclyt, pane offsets are file offsets inside the bclyt)
Button index → group / pane / bounding (name tables at 0x853694+0xe4/+0x110/+0x13c, verified):

| i | group | N pane (pos) | bounding (size) | what | menu id (0x85376c[i]) |
|---|---|---|---|---|---|
| 0 | G_itm_scrn_00 | N_itm_scrn_00 (-134,120) | B_itm_00 52x24 | pockets | 0 |
| 1 | G_Dsin_scrn_00 | (-82,120) | B_Dsin_00 | design | 1 |
| 2 | G_rfrnc_scrn_00 | (-30,120) | B_rfrnc_00 | encyclopedia | 2 |
| 3 | G_frnd_scrn_00 | (22,120) | B_frnd_00 | passport/TPC | 3 |
| 4 | G_list_scrn_00 | (74,120) | B_list_00 | best friends | 4 |
| **5** | **Gr_plus_00** | **N_plus_00 (-131,-110)** | **B_plus_00 65x27 at (+3,+3)** | **online "people here" side tab** | **7** |
| 6 | G_chat_scrn_00 | (-44,-110) | B_chat_00 76x30 | chat/keyboard | 5 |
| 7 | G_manp_00 | (44,-110) | B_manp_00 76x30 | emotions (cat face) | 6 |
| 8 | G_post_00 | (142,-109) | B_post_00 | image post (Miiverse) | — (state 25) |
| 9 | G_call_00 | (126,-74) | B_call_00 | random-match return | — (state 26) |
| 10 | G_back_00 | (134,120) | B_back_00 | "back" tab while a menu is open | — (state 6) |

`N_plus_00` subtree: `P_plus` (rot z=90, 32x114, texture `my_cmn_btn_side.bclim`, a horizontal side tab
poking in from the left edge; visible part ≈ screen x 0..74, y 212..240), children `P_plus_on`
(glow, anim `menu_tab_plus_on`), `P_man_00/01/02` (16x16 person icons, texture `my_pct_pspo.bclim`, shared
with the passport tab icon). `B_plus_00` (pane @0x11ac) spans layout x -160.5..-95.5, y -120.5..-93.5 —
does not overlap chat (`B_chat_00` x -82..-6).

### 2.3 Button objects
* `FUN_006d487c` (0x6d487c): groups → `this+0x1920+4i` (`FUN_004b4fc0(layout,name,1)`), N panes →
  `this+0x194c+4i` (`FUN_0056878c(layout,name)` = find pane). Pane visible = `pane+0xb7` bit0.
* `FUN_006d5ed8`: two `ButtonActionControlEx` managers (vtable 0x8f5084): `this+0x494` (all buttons except
  6, 7) and `this+0x618` (6, 7). Button i is the 0x184-byte object at `this+0x79c+i*0x184`, initialised by
  `FUN_002b6a00(btn, {B_pane, group, 0, -60.0f, keymask, index, 0})` → btn+0xc = bounding pane,
  **btn+0xc8 = index**, +0xc4 = key shortcut mask (0x10 for i=0, 8 for i=10); registered with
  `FUN_00327ce8(mgr, btn, 1)`. btn+0xd9 (`this+0x875+i*0x184`) = enabled.
* Hit test (in `ButtonActionControl` slot +0x10 = `FUN_002f5bbc`): reads TOUCH (`0xad56e0` +0 down,
  +0xa/+0xc s16 x/y), converts with `FUN_0074fc40`, bounds-tests the bounding pane (`FUN_004bef3c`).
* Decided button index: `FUN_0072355c(mgr)` (returns btn+0xc8 of the decided button, -1 if none);
  "something decided": `FUN_007237e0(mgr)` (mgr+0xd4 bit0).

### 2.4 Which tabs are shown — the only reason the bottom-left is empty
Masks: `this+0x19b2` = currently shown bits, `this+0x19b4` = bits to animate in/out (bit 15 = busy).
Show filter `FUN_006d4e94` (called from `FUN_006d6500` when tabs come in):
```
0x6d5000  ldrh r0,[r5]        ; r5 = this+0x19b4
0x6d5008  tst  r0,#0x20       ; bit 5 = plus requested?
0x6d5010  beq  0x6d5040
0x6d5014  bl   0x300904       ; FUN_00300904 = *(char*)(*DAT+0x132ad)  (online session)
0x6d5018  cmp r0,#0 / movne r0,#1 / cmp r0,#0
0x6d5024  ldrh r0,[r4] ; orrne r0,#0x20 ; biceq r0,#0x20 ; strh   -> offline: plus dropped
```
Then for each requested bit not yet shown: pane vis bit set, "in" anim, btn enabled (0x6d5090..0x6d50e0).
Bit 5 is requested by the main "tab IN" state (state 1, `FUN_006d7354`: all bits except conditional 8/9 and
10). State 19 ("all top tabs in", 0x6d706c) skips 5..8 on purpose. Tab-out for any opened menu always
includes bits 5, 8, 9 (`FUN_006d5998`: `|= 0x320`).

## 3. What happens when a tab is pressed (verified unless noted)
State machine (BsMenuTab, table 0x85385c, entry = {name, init ptmf, exec ptmf}, change state with
`FUN_0081bb74(this+0x14, exec, adj)`; exec→state map at 0x853694):

1. **State 3 "タブ選択" (tab select), exec `0x6d5430`, init `0x6d5a70`.** On a newly decided index
   (`0x6d5484 bl 0x72355c` → r8 = index; skip if index == 10 or == current `this+0x191b`) it decides
   `this+0x191c` (the result):
   * `*(0x94fd88)` != 0 (set only by Mr. Resetti, AcNpcSpResetsan) → call its vt[0], state 8 (wait).
   * `FUN_003170f8(0xe,0)` && !`FUN_003170f8(7,0)` → **refuse**: `0x6d55f8: strb 0xff → 0x191b`, result 1.
   * mode 7 or 8 (`FUN_003170f8`, object `*(0x9516a0+0xc)`, byte +0x19) and (BsMenuMgr+0x1e4 == 0 or
     `*0x94fc20`) → result 3 → **state 4 "menu in"**; otherwise error beep `FUN_0052c01c(0x8b)`.
   * `FUN_005c4034()==0` → 4 (top tabs out).
   Then the second half stores the index in `this+0x191b` and: 10/same → state 6 (menu out); 8 → state 25;
   9 → state 26; result 2 → state 8; 3 → **state 4**; 4 → state 22; anything else → `0x191b=-1`, back to
   state 3 (clean cancel, buttons re-armed by init 0x6d5a70).
2. **State 4 "メニューイン"** init `0x6d5998`: tabs that must go away animate out (`FUN_006d6a8c`);
   exec `0x6d53e4` waits for `FUN_006d720c` (anim done) && `FUN_006d1d40()` (G+2 == 1 && no open menu)
   && `*0x94fd58 & 4`, then →
3. **State 5 "メニュー切り替え"** init **`0x6d6f90`**: for i != 5 shows the "back" tab (N_back_00), then
   **`0x6d701c bl 0x6d1ffc`** with `r0 = byte 0x85376c[i]`, r1 = 1, and `FUN_00694918(*0x94f708, i)`.
   Exec `0x6d6d44` waits for `*0x94fd58 & 8` (menu up), plays the tab sound, then for `*0x94fd58 & 0x10`.
4. **`request_open_menu` = `FUN_006d1ffc(id, arg)`** (0x6d1ffc; also Vapecord OPEN_MENU): refuses unless
   G+2 == 1 and no menu open and BsMenuMgr+0x1fe == 0; sets **G+2 = 2, G+3 = id, G+4 = arg**, plays a UI
   sound (`FUN_0058c514(FUN_00584134(), 0x21/0x1f/0x1e)`), returns 1.
5. BsMenuMgr state "通常" exec `0x6d1d74`: if G+2 == 2 and G+3 < 0x8c → G+2 = 3,
   `proc_spawn_child(*(u16*)(0x98c3e4 + 2*id), parent = BsMenuMgr (or top open menu), arg = id, 0)`.
   The u16 table 0x98c3e4 is filled by the static init at 0x78789c..: [0] BsMenuItem 0x220, [1] MyDesign 0x222,
   [2] Book 0x221, [3] Passport 0x225, [4] BestFriendListMgr 0x24e, [5] Chat 0x23f, [6] Reaction 0x259,
   [7] 0x244. Vapecord `MenuType` (include/core/game_api/Inventory.hpp) names all 0x8c ids.
6. The new screen is a `MenuBase` (vtable 0x8f8ba0). Its pre-create `0x6aa988` → `FUN_006d1cf8(this+0x14)`
   adds it to the open-menu list 0x98c4fc and sets G+2 = 1; post-delete `0x6aa8c8` → `FUN_006d2800` removes it.
7. Return: the "back" tab (index 10) or B → state 6 "menu out"; the menu deletes itself. Vapecord closes a
   menu from outside with `*0x94fd58 |= 0x20` + `FUN_005204b0(menu)` (CustomKeyboard.cpp).

Player while a menu is open: the player is not driven by these menus directly (no player code reads
0x94fd58 or the open list; `FUN_005c8c20` asks `FUN_006d1f38` for specific menu ids). The bottom screen
belongs to the menu and the menu consumes the buttons; **inferred** that the player stands still because
input is routed to the menu, not because the world is paused (NPCs keep walking in stock ACNL). Not verified.

## 4. Recommendation — reuse button 5 (option b)

### 4.1 Code (main exe, 2 sites)
1. **Always show the plus tab** — 0x6d5014 `bl 0x300904` → `mov r0,#1` (`E3A00001`).
   Effect: offline the side tab animates in with the other tabs exactly like online (same in/out anims,
   same enable path). The online pulse anim (`FUN_006d8720`, also tests `FUN_00300904`) stays off offline.
2. **Intercept the press** — 0x6d54d0 (`ldr r0,[pc,#0x468]` = 0x94fd88, first instruction of the
   "can a menu open now?" block; reached only for a newly decided index) → `b CAVE`:
   ```
   CAVE: cmp   r8, #5            ; r8 = decided index (sxtb at 0x6d5490)
         bne   orig
         [optional: bl 0x300904 ; cmp r0,#0 ; bne orig   -> keep stock "people here" when online]
         bl    DEBUG_OPEN        ; must preserve r4-r11 (AAPCS is fine)
         b     0x6d55f8          ; game's refuse path: 0x191b = -1, 0x191c = 1 -> back to state 3, buttons re-armed
   orig: ldr   r0, =0x94fd88
         b     0x6d54d4
   ```
   ~8 words + literal. Live registers at the hook: r4 = BsMenuTab, r5 = this+0x1900, r6 = this+0x191b,
   r7 = this+0x191c, sb = this+0x1916, sl = 0, fp = 1, [sp] = this+0x494. Going through the refuse path keeps
   the tab bar in "tab select" (no tabs fly out, no "back" tab, no wait on MENU_FLAGS), so whatever
   DEBUG_OPEN shows has to be self-contained. Hooking later (0x6d701c, state 5) is worse: state 5 then waits
   forever for `*0x94fd58 & 8`, which only a real MenuBase sets.
   Cave space: main cave is full (0x84c/0x850); cave 2 has 0x78 bytes, dead block A 0x98 bytes free.

### 4.2 Look ("Debug" instead of three people) — RomFS `Layout/Menu/menu_tab.arc` (LayeredFS, same as the Script files)
Pick one:
* **Text (most native):** add a `txt1` pane under `N_plus_00` (copy `T_call_00`: font
  `Garden_msg_size16.bcfnt`, its material copied as a new mat1 entry), static text "Debug", position about
  layout (-140,-107) (inside the visible part of the side tab), and set `P_man_00` vis flag to 0
  (its children follow). Needs a bclyt rebuild (section count, mat1 count/offsets, file size) and a darc
  rebuild (offsets) — a ~150-line Python script; no code change, BsMenuTab looks panes up by name only.
* **Icon:** add `my_pct_dbg.bclim` (A4 16x16, like `my_pct_pspo`) to the darc + `txl1`, point mat
  `P_man_00` (index 27) texMap at it, hide `P_man_01/02` (pane flag byte at bclyt+0x109c+8 / +0x111c+8 → 0).
  Do not edit `my_pct_pspo.bclim` itself: the passport tab icon uses it too.
* Nothing: with only 4.1 the tab shows the stock three-people icon.
Online, the relabelled tab is also shown as "Debug"; with the optional online check in the cave it would
open the stock people list.

### 4.3 What DEBUG_OPEN can do
* Open a stock bottom-screen menu: `FUN_006d1ffc(id, 1)` (returns 0 if busy). Only useful if the debug
  menu is built on an existing menu type.
* Our own UI: no custom MenuBase is possible without a new process; realistic options are a dialogue/choice
  flow (the MSBF tooling from the title look menu) or any self-contained screen. How to start an MSBF flow
  from the field was **not** researched here (open question).

### 4.4 Alternative (c) — pure code hotspot, if the layout must not change at all
Per frame (e.g. hook BsMenuTab execute vtable word 0x8f93a8, stock 0x6d8c3c): TOUCH @0xad56e0:
+0 u8 touching, +1 u8 changed-this-frame (touch XOR previous), +2/+4 s16 raw x/y, +6/+8 s16 position at
touch-down, +0xa/+0xc s16 last x/y while touching, +0xe u8 frames held (max 200), +0xf u8 frames since
release, +0x1a previous "touching", +0x20/+0x24 float layout coords (x-160, 120-y). Test release inside
screen x 0..64, y 213..240 (= B_plus_00). Drawing still needs a pane, so this only makes sense together with 4.1 step 1.
Adding a 12th button (option a) is the most work: count 0xb is hard-coded in ~15 loops, the 11 button
objects end exactly at this+0x1848 (the T_call_00 text object), and the object size 0x19b8 is fixed in the
factory 0x7f2a04.

## 5. Existing debug UI (item 4)
* RTTI: no `DebugMenu`/`DevMenu` class. `sead::DebugMenuSkinDefault` (vtable 0x90530c) is constructed
  statically at 0xaf3cf4 by the static init around 0x796ba8; nothing uses it as a menu.
* HostIO: `EditHostIO` (vtable 0x84a164), `MailboxHostIO` (0x84b018), ReactionHIO, MelodyHostIO, … are
  sead::hostio parameter nodes; their only vtable slot is `0x74de5c: mov r0,#1; bx lr`. Retail build:
  no PC link and no on-screen UI. Not reusable.
* Strings: the only "debug" strings in rodata are the two sead skin RTTI names and
  `Layout/debug/nameTest.arc` (0x87adf4, no code references, file not in RomFS).
* Conclusion: nothing to re-enable; build our own.

## 6. Open questions / live tests
1. After closing a menu, does the forced plus tab come back? (State 19 skips bit 5; state 1 includes it.
   Since online play must show it again after menus, the same path should work offline — inferred.)
   Test: open pockets, close, check bottom-left.
2. Tap the tab while an event/NPC talk is running: the refuse path is taken anyway, but DEBUG_OPEN runs
   first — gate it if needed (e.g. on `FUN_006d1d40()`).
3. Does the button play its press animation/sound before the refuse path (expected: touch anim yes,
   menu-open sound no)?
4. Player freeze while a stock menu is open — mechanism not found statically.
