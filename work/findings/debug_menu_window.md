# debug_menu_window — Debug tab opens a native choice window (C tick), "Item giver" opens storage via the tab bar

USA Welcome amiibo, code.bin. Static research only. **V** = read in raw disassembly (`tools/xr.py`) or the
decompile; **I** = inferred. Builds on debug_infra.md §4, debug_tab_close.md, debug_ui_button.md,
title_events.md §5, build_mod.py patch AD / TABIO, blob/ (start.S jump table, main.c tick).

## 1. Summary

* **Recommended: option (a), the player's own system-message state 0x29**, text appended to
  `Script/Talk/SYS_Player.umsbt`. It is the same mechanism as the stock "pockets full, swap it?" message.
  Choices inside SYS_Player messages are stock (msgs 18/20/21/38/78/93-95/126 carry `<15.2>` / `<15.5>`).
  The selection is delivered to the player's message object through the talk system. The C tick reads it after the window closes.
  State 0x29 freezes the player and puts it back to idle (state 6) by itself. Every link in this chain was read in code (V).
* Option (b) (AcVersatileFlow / VersatileFlowTalkRecept, own `.msbf`) is **not recommended**. No static spawner
  of profile 0xA4 exists (scan below). Its talk is started by the player's "check object" path (signs and boards
  use the same AcSimpleTalk template). The three open points of debug_infra §4.3 remain open. See §4.
* **Tab press:** hook **0x6d54d0** (first instruction of tab-select's "can a menu open?" block, reached only for a
  newly decided index, r8 = index). For index 5, set a request flag and jump to the refuse path **0x6d55f8**.
  This creates no menu request and no player mode object, so the player keeps walking. The tab bar re-enters
  state 3 with its init (buttons re-armed) in the same frame (V, §2).
* **Item giver:** from the tick, replicate exactly what tab-select does for an accepted tab. The steps are:
  (1) `FUN_0052c01c(0x8b)` (player mode 7 = stopped for a menu),
  (2) once mode 7 is active and the map is ready, `tab[0x191b] = 5`, lock both button managers,
  `FUN_0081bb74(tab+0x14, 0x6d53e4, 0)` (= state 4).
  From there the stock states 4→5 (0x6d701c TABIO `req`)→24→18→7 run unchanged, and the existing flag and close hooks keep working.
  BsMenuTab instance = `*(*(u32*)0x94fd3c + 0x1e0)` (V).
* **Bells:** `FUN_002bfadc(save+0x6BD0, n)` wallet and `FUN_00305a40(save, n)` bank are correct (V). Neither plays
  a sound or shows a message. Skip the stock follow-up `FUN_006b7380` (badge "Bells earned" counter).

## 2. Intercepting the Debug tab (button 5) — V

### 2.1 Where and what the refuse path does
Tab-select exec `0x6d5430` (state 3; current exec PTMF of BsMenuTab is at **tab+0x20**, adj tab+0x24, written by
`FUN_0081bb74`, read by the execute 0x6d8c88 `ldrd r6,r7,[r4,#0xc]` with r4 = tab+0x14):
```
0x6d5484 bl 0x72355c            ; decided index
0x6d5490 sxtb r8, r1            ; r8 = index
0x6d5494 cmp r0(0x191b),#0xa / cmpne r0,r8 / beq 0x6d55d8   ; current tab or back tab: skip
0x6d54a0 strb sl(0),[sb]        ; tab+0x1916 = 0
0x6d54a4 ldrb r0,[r7] ; cmp #0 ; beq 0x6d54d0   ; tab+0x191c (decision) not made yet
0x6d54d0 ldr r0,[pc,#0x468]     ; =0x94fd88   <-- HOOK (E59F0468)
...
0x6d55f8 mov r1,#0xff ; mov r0,fp(1) ; strb r1,[r6]   ; 0x191b = -1
0x6d5604 b 0x6d55c4 : strb r0,[r7]                    ; 0x191c = 1
0x6d55c8 bl 0x5c4034 ; cmp #0 ; moveq r0,#4 ; strbeq r0,[r7] ; (0 only if player+0x8c7 bit0/bit5)
```
Then the second half (same frame): 0x6d5624 (0x1916 = 0) → 0x191c = 1 → 0x6d56b0 `+0x568 |= 8; +0x6ec |= 8` →
0x6d56e0 `0x191b = 5` → not 8/9 → 0x191c ∉ {2,3,4} → `0x191b = 0xff` → `FUN_0081bb74(tab+0x14, 0x6d5430, 0)`
(state 3). `FUN_0081bb74` calls the new state's **init immediately** (0x81bc50..0x81bc74 `blx r3`). Init
0x6d5a70: `FUN_002f6b14/FUN_002f6e14` on button manager tab+0x494, `+0x568 &= ~8`, `+0x564 = 9`, counter
`+0x190c = 5`, `0x191c = 0`, `0x1916 = 1`, `*0x94fd78 = 0`. Back at 0x6d574c `FUN_002f6e14(tab+0x494)` and
0x6d5858 `0x1916 = 0` (stock behaviour, the same for every state change from tab-select).

**No pending request:** the path never calls `FUN_006d1ffc` (G+2 stays 1) and never calls `FUN_0052c01c` (no mode
object at `*(0x9516a0+0xc)`). **Player can move:** player movement is only stopped by a mode-7 object (tab-select
requests it at 0x6d55a8 only on the accept path). The refuse path does not create one (V).
Exception: if `FUN_005c4034()` = 0 (player+0x8c7 bit0/bit5 set), the stock code goes to state 22 (top tabs out) instead of
state 3. The same happens on every stock refuse, so it is harmless.

### 2.2 Hook (blob .S + C)
IPS: `0x6d54d0: E59F0468 -> b tab_hook` (ARM B, about 4 MB, in range).
At the hook r0–r3, ip and lr are dead (r0/r1 are reloaded before use at 0x6d54d4 and 0x6d54e0; lr was saved by the prologue). Live:
r4 = BsMenuTab, r5 = tab+0x1900, r6 = tab+0x191b, r7 = tab+0x191c, r8 = index, sb = tab+0x1916, sl = 0, fp = 1,
[sp] = tab+0x494. sp is 8-aligned (9 regs + d8 + 4).
```
tab_hook:
    mov   r0, r4
    mov   r1, r8
    bl    c_tab_pressed          @ int c_tab_pressed(u8 *tab, int idx): 1 = consume (refuse), 0 = stock
    cmp   r0, #0
    ldrne pc, =0x6d55f8          @ refuse path (state 3 again, buttons re-armed)
    ldr   r0, =0x94fd88          @ replayed instruction
    ldr   pc, =0x6d54d4
```
```c
int c_tab_pressed(u8 *tab, int idx) {
    /* our menu busy: refuse every tab. 8/9 (online-only) switch state at 0x6d570c even when refused,
       so leave them stock */
    if (vins.menu != M_IDLE) return (idx == 8 || idx == 9) ? 0 : 1;
    if (idx != 5) return 0;
    if (FN(0x3170f8,int,int,int)(0xe, 0)) return 1;   /* some mode object (talk, menu...) active: just refuse */
    vins.menu = M_REQ; vins.timer = 0;                /* serviced by the gameplay tick next frame */
    return 1;
}
```
The 0x85376c[5] = 0x89 byte, the TABIO `req`/`close` hooks and 0x6d5014 stay as they are. A press no longer
reaches state 4 for index 5. Only §5's programmatic path does.

## 3. Choice window from the tick — option (a), all V unless marked

### 3.1 The mechanism
* `FUN_0067f0c8(u8 *player, u8 msg, u8 file, float *pos_or_0)` writes the state-argument block
  (`FUN_00656c20`; +0xe file, +0xf msg, +0x10 pos*4 as 3×s16; pos 0 → static vector 0xae5658, a widely shared
  global, **I** = zero) and calls `FUN_0064d0b8(player, 0x29, block, 0)`.
  `FUN_0064d0b8` = **immediate** state change: old exit → `player+0x1a9 = new` → block copied to player+0x8bc → new
  enter. File names: table 0x94df94 = {"SYS_Player","SYS_Error","SYS_Get_Badge"} (bytes read).
* State 0x29 (table 0x843634 + 0x29*0x1c): enter **0x6869d4**, update **0x67fdf0**, exit **0x6824dc = `bx lr`**.
  Enter (only if player+0x171 bit5, the local-player flag): `FUN_002faa58(player+0x68, 1, name, msg = player[0x8cb],
  -1,-1,-1,-1, 0, emptyItem, 0, -1,-1,-1,-1)`, then `player[0x8cb] = 0`.
  Update: `if (FUN_00723ad4(player+0x68)) FUN_0067c674(player, 0, 8.0f)` → `FUN_0065196c` → `FUN_0064d0b8(player,6,..)`
  = **back to idle state 6 automatically**. Otherwise it only turns the head toward pos (skipped when |pos|²≈0).
  No movement code → the player is frozen during the window.
* `player+0x68` = the player's **PlayerSimpleMessage** (ITalkRecept). The AcPlayer ctor 0x68e1a4 sets `[player+0x68] =
  0x8f8630+0x98 = 0x8f86c8`, AcPlayer's secondary vtable: +0x98 begin 0x2fb2a4, +0xa4 chain 0x2fa51c, **+0xa8 choice
  0x2fabd8 (word 0x8f8770)**.
  `FUN_002faa58(comp, …)` accepts only if `!(comp[0x79]&1) && comp+0xd0 < 0`. It sets +0xd0 = first msg,
  **+0xec = -1** (choice result), +0xd4.. msg chain, +0xf0..+0xfc follow-up msg per choice.
  `FUN_00723ad4(comp)` = exactly that "idle" test (`!(+0x79&1) && +0xd0 < 0`).
* Per-frame driver `0x2fa65c(comp)` (from `FUN_0064d9d4` at 0x64db8c, AcPlayer execute 0x68d164 — after the state
  update): it starts a pending message with `FUN_00602144(talk, comp)` (talk+0x364 = comp, comp+4 = talk) +
  `FUN_00602938`; talk = `*(*(0x95deac)+0x14)`. When `FUN_0075d0f0(talk)` reports the end it calls
  `FUN_006021d0(talk)`, clears busy and sets +0xd0..+0xe4 = -1, +0xe8 = 0. **It does not touch +0xec.**
* Choice delivery: TalkSeq choice state **0x602b34** (state table 0x891038): when `choice->vt[0xc]()` (decided):
  `opt = choice->vt[0x14](); sel = choice->vt[0x18](); talk+0x364 ->vt[0xa8](recept, opt, sel)`.
  For the player that is `FUN_002fabd8(comp, opt, sel)`: `if (0 <= sel && sel < 4) { follow-up msg; comp+0xec = sel }`.
  **So the result is `*(s32*)(player+0x154)` (0x68+0xec), only for sel 0..3.** Selections 4/5 leave -1.
* Stock reader pattern, identical in 0x68aab0, 0x6848e0, 0x6792bc, 0x687c8c, 0x68c098, 0x68c644:
  `if (FUN_00723ad4(player+0x68)) { sel = *(s32*)(player+0x154); …; *(s32*)(player+0x154) = -1; }`.

### 3.2 Reading the selection (choose one)
1. **4 options max, no extra patch:** read `*(s32*)(pl+0x154)` once `FUN_00723ad4(pl+0x68)` is true. -1 = no
   option 0..3 was taken (option 5/6 or nothing).
2. **Up to 6 options (recommended): one rodata word.** `0x8f8770: 0x002fabd8 -> &hook_choice` (a C function in the blob,
   ARM). Do **not** patch 0x8f4110 (the base PlayerSimpleMessage vtable; the player object uses 0x8f86c8).
   ```c
   void hook_choice(void *recept, void *opt, int sel) {      /* recept = player+0x68 */
       if (vins.menu == M_WAIT) vins.sel = sel;
       ((void(*)(void*,void*,int))0x2fabd8)(recept, opt, sel);
   }
   ```
   With tag type 9 (6 options, B = last option) sel is 0..5. B gives sel = 5 = "Close" (title_events §5, **I** for the B path).

### 3.3 Chaining
* Start condition = `FUN_00723ad4(pl+0x68)` (otherwise `FUN_002faa58` silently refuses; the state then drops to idle
  on its next update). After the end, start the next message whenever that is true again. Recommended: also wait
  for `pl[0x1a9] != 0x29`. Order in one frame: state update (0x68d0ac/0x68d0bc path) runs before the component driver
  (0x68d164), so the state returns to 6 one frame after the talk ends, **I** from call order. A 0x29→0x29 change is
  harmless too: the exit is `bx lr`. The game itself chains after reading +0x154 (0x6792bc).
* Only start from a "free" state: `pl[0x1a9] == 6` (idle, V). States 7/8/9 share idle's attribute record
  0x842c20+s*10 (`06066400002004033440`), **I** = walk/run family. Requiring 6 with a timeout is the safe choice.

### 3.4 Text
Append to **all three** language MSBTs of `Script/Talk/SYS_Player.umsbt` (split with `tools/msbt.split_umsbt`;
131 messages each; reuse `build_title.py`'s `choice_msg` / `rebuild_msbt`). Indices 131..255 (msg is a u8, V).
Example: `131: "Debug menu<15.9:000000000000000000000000>\nItem giver\nAdd Bells\nTan timer\nWalk through walls\nNext day\nClose"`
(type 9 = 6 options, 12 data bytes all 0; stock SYS_Player choices use 0 data). Status/confirm messages are plain
text, e.g. 132 "Tan timer: ON", 133 "Tan timer: OFF", 134/135 walls, 136 "Added 99,999 Bells.". For live values a
4.13 number slot is possible (talk insert `*(*(talk+0x354)+4)`, `vt[0x50](ins, value, idx)`, title_events §6; not
tested for player messages, **I**).

### 3.5 Tick state machine (inside `hook_player_exec`, after `player_exec_stock`, local player only)
```c
#define sys_msg     FN(0x67f0c8, void, void*, int, int, void*)
#define msg_idle    FN(0x723ad4, int, void*)                    /* (player+0x68) */
switch (vins.menu) {
case M_REQ:   /* from c_tab_pressed */
    if (pl[0x1a9] == 6 && msg_idle(pl+0x68)) { vins.sel = -1; *(s32*)(pl+0x154) = -1;
        sys_msg(pl, 131, 0, 0); vins.menu = M_WAIT; }
    else if (++vins.timer > 120) vins.menu = M_IDLE;
    break;
case M_WAIT:
    if (msg_idle(pl+0x68) && pl[0x1a9] != 0x29) { int s = vins.sel; vins.sel = -1; vins.menu = M_IDLE;
        switch (s) { case 0: vins.menu = M_GIVE0; vins.timer = 0; break;              /* §5 */
                     case 1: add_bells(); sys_msg(pl,136,0,0); vins.menu = M_STATUS; break;
                     case 2: vins.flags ^= DBG_NO_TAN; sys_msg(pl, ...); vins.menu = M_STATUS; break;
                     ... default: break; } }                                          /* Close / B */
    break;
case M_STATUS: if (msg_idle(pl+0x68) && pl[0x1a9] != 0x29) vins.menu = M_IDLE; break; /* or reopen 131 */
}
```
While `vins.menu != M_IDLE`, `c_tab_pressed` refuses every tab (§2.2). That also covers other tabs pressed during the
window. The talk start does not create a mode object (0x602144 only touches 0x94ee44), so stock tab-select would otherwise accept them.

## 4. Option (b) VersatileFlowTalkRecept — why not
* Factory 0x7ee45c: size 0x1a8, `AcSimpleTalk<VersatileFlowTalkRecept>` (vtable 0x8ecc20) then AcVersatileFlow (0x8f0118),
  recept at actor+0x78 built by `FUN_003357cc` (its only caller, V). Scan of code.bin for `mov r0,#0xa4` followed by
  `bl 0x529c80 / 0x57b9dc` within 12 instructions found **no** spawner (V). So 0xA4 is spawned from data (map/event tables, I).
* The AcSimpleTalk family is SignRecept, BoardRecept, ScreenRecept, PosterTalkRecept… These are objects the player talks
  to by pressing A, so the talk start, player freeze and camera come from the player's check-object state, which was not
  traced. A tick-started recept would have to build that state by hand (open points 1-3 of debug_infra §4.3 remain).
  It also needs a vtable copy for slot 0x104 to use "SYS_Vins"/"SYS_Start" plus the EVENT hook at 0x5d908c.
* (a) gives the same native window and choices with stock code end to end. (b)'s only advantage is custom EVENT nodes,
  which the C tick makes unnecessary.

## 5. Item giver: drive the tab bar's own button-5 path from the tick (V for every address)

Stock accept path for a pressed tab (0x6d5524..0x6d55c0 and the second half):
1. Player not in mode 7/8 (`FUN_003170f8(7,0)`, `(8,0)`: mode object `*(u32*)0x9516ac`, byte +0x19) →
   `FUN_0052c01c(0x8b)` creates the mode-7 action request (+0x19 = 7, +0x1b = 0x8b). It returns 0 if any mode object
   already exists. Wait.
2. Mode 7/8 and (`*(u32*)(mgr+0x1e4) == 0` || `*(u8*)0x94fc20 != 0`) (map absent or ready) → accept.
3. `tab+0x568 |= 8; tab+0x6ec |= 8` (both button managers locked) → `tab[0x191b] = idx` → `FUN_0081bb74(tab+0x14,
   0x6d53e4, 0)` (state 4 "メニューイン"; PTMF pair from list 0x853694+0x80) → `FUN_002f6e14(tab+0x494)` → `tab[0x1916] = 0`.
State 4 init 0x6d5998 reads `tab[0x191b] == 5` (tabs-out mask `|0x1f`), clears 0x20, G+9 = 0 / bit 4. Exec 0x6d53e4
waits for anim && `FUN_006d1d40()` && bit 4 → state 5. Init 0x6d6f90 `r0 = 0x85376c[tab[0x191b]] = 0x89` →
**0x6d701c bl TABIO req** → DBG = 1, flags |= 0x18 → state 24 → chest … close → TABIO `close` → 18 → 7 (`FUN_0052c698`
releases mode 7) → 3.

Pointers: `mgr = *(u8**)0x94fd3c` (= G+0x30; BsMenuMgr create 0x6d3e28 stores the BsMenuTab spawn result at
mgr+0x1e0; `FUN_006d27e4` reads `*(*(G+0x30)+0x1e0)+0x1916`); `tab = *(u8**)(mgr+0x1e0)`. Tabs active = `tab[0x1910]`
(execute 0x6d8c48 skips everything when 0). State 3 ⇔ `*(u32*)(tab+0x20) == 0x6d5430 && *(u32*)(tab+0x24) == 0`.
```c
#define tab_set_state FN(0x81bb74, void, void*, u32, u32)      /* (tab+0x14, exec fn, adj) - runs init now */
#define mode_is       FN(0x3170f8, int, int, int)              /* (mode, 0); (0xe,0) = any mode object      */
#define mode_menu_req FN(0x52c01c, int, int)                   /* (0x8b) -> mode 7, 0 if refused             */
#define mode_release  FN(0x52c698, void, void)                 /* mode 7 -> +0x1a = 1                       */
#define menu_idle     FN(0x6d1d40, int, void)                  /* G+2 == 1 && no open menu                  */
#define btnmgr_reset  FN(0x2f6e14, void, void*)
case M_GIVE0: {           /* after the choice; player back in state 6 */
    u8 *mgr = *(u8**)0x94fd3c, *tab = mgr ? *(u8**)(mgr+0x1e0) : 0;
    if (tab && tab[0x1910] && *(u32*)(tab+0x20) == 0x6d5430 && menu_idle() && pl[0x1a9] == 6) {
        if (mode_is(7,0) || mode_is(8,0) || mode_menu_req(0x8b)) { vins.menu = M_GIVE1; vins.timer = 0; }
        else vins.menu = M_IDLE;                         /* another mode object owns the player */
    } else if (++vins.timer > 120) vins.menu = M_IDLE;
    break; }
case M_GIVE1: {
    u8 *mgr = *(u8**)0x94fd3c, *tab = *(u8**)(mgr+0x1e0);
    if ((mode_is(7,0) || mode_is(8,0)) && (*(u32*)(mgr+0x1e4) == 0 || *(u8*)0x94fc20)
        && *(u32*)(tab+0x20) == 0x6d5430) {
        *(u32*)(tab+0x568) |= 8; *(u32*)(tab+0x6ec) |= 8;
        tab[0x191b] = 5;
        tab_set_state(tab+0x14, 0x6d53e4, 0);            /* state 4 */
        btnmgr_reset(tab+0x494); tab[0x1916] = 0;
        vins.menu = M_IDLE;                              /* stock states + TABIO take over */
    } else if (++vins.timer > 120) { mode_release(); vins.menu = M_IDLE; }
    break; }
```
Why not a direct `FUN_006d2ff4` / `FUN_006d1ffc(0x89)`: BsMenuMgr spawns only with MENU_FLAGS bit 4, which only state 4
sets in town (debug_tab_close §2.1/§5). Writing 0x191b and calling the state change is exactly what 0x6d56e0..0x6d57b4 do.
Nothing else in the skipped code matters: 0x6d5648 only resets the previous button when 0x191b != -1, and it is -1 in state 3 after a refuse or a state-7 return.

## 6. Money — V
* Save block: `u8 *p = FUN_002fb94c()` (= `*(u32*)0xAAF14C` unless `FUN_00607bdc()`); stock validity test (flow event 0,
  0x5da4d4..0x5da4f0): `p && FUN_002fbd54(p + 0x55A6)`.
* Wallet: `void FUN_002bfadc(Item *pockets = p+0x6BD0, u32 n)`. The wallet is the EncInt at pockets+0x338 = p+0x6F08.
  n is clamped to `FUN_0071db38(pockets,0)`. ≤ 99,999 total → `FUN_00613c8c(wallet, n, -1)`. Otherwise existing Bell bags
  are merged and re-issued as 99,000-Bell bags (0x2117) into free pockets, and the remainder (≤ 99,999) goes to the wallet.
  The return value is meaningless.
* Bank: `FUN_00305a40(u8 *p, u32 n)` = `FUN_00613c8c(p+0x6B8C, n, 999,999,999)` (0x305a40..0x305a4c, 3 instructions + tail call).
* No sound or message in either. Stock event 0 then calls `FUN_006b7380(FUN_002fd068(), n)`, and the ATM calls `FUN_006b8cb8(FUN_002fd068(),
  balance)`. These are player statistics (FUN_002fd068 = player-stats + 0xc10; 0x6b7380 adds to "Bells collected"
  counters, capped). Skip them for a cheat (otherwise badge progress). For audible feedback either show a status message
  (§3.4) or play an SE: `FUN_0058c514(FUN_00584134(), id)` (the menu request uses 0x21).

## 7. Patch list
| site | stock | new |
|---|---|---|
| 0x6d54d0 | E59F0468 `ldr r0,[pc,#0x468]` | `b tab_hook` (blob) |
| 0x8f8770 (rodata, AcPlayer+0x68 vtable slot +0xa8) | 0x002fabd8 | `hook_choice` (only if > 4 options) |
| `romfs/Script/Talk/SYS_Player.umsbt` | 131 msgs × 3 languages | + menu/status messages at 131.. |
Unchanged: 0x6d5014, 0x85376c[5] = 0x89, 0x6d701c / 0x8eb8bc (TABIO), 0x6d2ff4, cabinet vtable words, AcPlayer exec word 0x8f8654.

## 8. Open questions → live tests
1. Debug tab: the window appears, the player is frozen, B closes it (sel 5 with type 9), and the player walks again afterwards.
2. `vins.sel` after each option, both with the 0x8f8770 hook and with +0x154 for options 0..3.
3. Chained status message right after the choice (state back to 6 first). Check that no window-close flicker hangs.
4. Item giver: mode 7 is granted within a frame or two, the tabs fly out, storage opens, and after close the map and tabs come back
   and the player moves (state 7 release). Repeat twice in a row.
5. During the window, tap pockets/other tabs: they must be refused by `c_tab_pressed`.
6. Static vector 0xae5658 is zero (otherwise the player turns its head toward that point; then pass `pl+0x14`).
7. Wallet overflow: add 99,999 with a non-empty wallet → 99,000-Bell bags appear in free pockets.
