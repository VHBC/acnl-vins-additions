# debug_tab_close — why closing the storage opened from tab 5 softlocks, and the fix

Static research only (code.bin, `work/dc`, `tools/xr.py`). **V** = read in raw disassembly or decompile;
**I** = inferred. Scratch: `work/findings/scratch_debug_tab_close/` (`flags2.py <addr>` lists every
literal-pool load of an address and the bit ops applied to it; `flags_ops.txt` = all 0x94fd58 sites).

## 1. Summary

* The tab bar only works with menus that report their life cycle in **MENU_FLAGS 0x94fd58 bits 8 and 0x10**
  (8 = "menu started entering", 0x10 = "menu fully in"; both cleared by the menu itself when it finishes
  leaving). Every menu that a tab opens (pockets, book, best friends, menu 7, ...) writes these bits itself.
  **BsMenuChest never writes 0x94fd58** (its only reference is the `tst #0x20` at 0x1c3a4c). It was written for
  the in-house storage button (BsMenuMain), which does not wait for these bits. **V**
* Attempt 1: tab-bar state 5 "メニュー切り替え" (exec 0x6d6d44) waits for bit 8 forever. The storage still opens
  (BsMenuMgr only needs bit 4) and closes by itself, but the tab bar never leaves state 5. It never runs the
  return path (state 24 → 18 → 7), so the map is not created again (G+9 = 1 is never written), the tabs never
  come back and the player is never released (`FUN_0052c698` is called only in state 7). The memory read
  matches this exactly: flags = 4 (map gone, no 8/0x10), G+2 = 1, no menu open. **V**
* Attempt 2: BsMenuMgr only spawns a requested menu while **bit 4** is set ("bottom-screen field panel gone").
  In town that bit is set only when the town map (BsMenuMgr+0x1e4 = **BsMenuMap**) has been taken down, and
  only tab-bar state 4 (or a BsMenuMain state) does that. From tab-select, flags = 2 (map shown), so the
  request stays at G+2 = 2 forever and blocks every other request. **V**
* **Fix (approach 1, preferred):** keep the table byte 0x85376c[5] = 0x89 and drop the 0x6d54d0 hook. Then
  (a) hook the state-5 request `bl` at **0x6d701c**: when id = 0x89 and the request is accepted, set DBG and
  `MENU_FLAGS |= 0x18`. State 5 then takes its own tab-5 path to state 24, "wait until the menu ends".
  (b) Replace the BsMenuChest destroy vtable word **0x8eb8bc** (0x1c3c90): call the stock destroy, then if DBG
  is set clear DBG and `MENU_FLAGS &= ~0x18`. State 24 then runs the stock return path (as menu 7 does): map
  back, tabs in, player released. About 24 instructions, net about +0x4c bytes in cave 3 after removing `dbgtab`/`tabstock`.

## 2. MENU_FLAGS 0x94fd58 (= G+0x4c, G = 0x94fd0c) — bit meanings (A)

Every load of the literal 0x94fd58 is classified in `scratch_debug_tab_close/flags_ops.txt`, 187 sites. **V** for
the listed writers; the names are mine.

| bit | meaning | set by | cleared by / consumed by |
|---|---|---|---|
| 1 | bottom "field panel" (town map / room panel) **entering** | map child enter 0x2b2400 (`bic 6; orr 1`); tab state 18 init 0x6d7d44 when not outdoors (or campground); 0x6d4d50 | `bic 1; orr 2` writers below. Tab state 18 exec 0x6d7c44 waits for it |
| 2 | field panel **shown** (normal field mode) | map 0x2b21f4, BsMenuRoomMgr create 0x225194, tab state 7 init 0x6d77a8 (if no map), state 12 0x6d85ec, BsMenuMain 0x1a0318, 0x3272d8 (`bic 1; orr 2`) | `bic 2; orr 4` writers below. Tab state 7 exec 0x6d74d4 waits for it |
| 4 | field panel **gone → a menu may spawn** | **BsMenuMap destroy 0x6d1b90** (`bic 2; orr 4`, then mgr+0x1e4 = 0); BsMenuMgr create 0x6d3fc8; BsMenuMgr 0x6d20f4 (G+9 == 0 and no map, or map not ready); tab state 4 init 0x6d5a20 (only if no map); BsMenuMain 0x1a0784 / 0x1a0a94 (only if no map); BsMenuRoomMgr 0x2252b8; tab states 9/25/26 (0x6d71c8, 0x6d7828, 0x6d7cb8) | replaced by 1/2 when the panel comes back. **Read by the spawner 0x6d1dac** and tab state 4 exec 0x6d540c |
| 8 | tab-opened menu **has started entering** | the menu's enter-state init (`bic 0x10; orr 8`): BsMenuItem 0x199a7c / 0x19dd58, menu 7 (BsMenuBestFriendRegister) 0x338794, Book 0x19193c, … | the menu, when its exit animation ends, right before it deletes itself (`bic 0x18`): 0x19a5b4, 0x338c48, 0x1919c8 … Read only by the tab bar: state 5 0x6d6d58, state 11 0x6d7df0, **state 24 0x6d7e88** |
| 0x10 | tab-opened menu **fully in / interactive** | the menu's enter-anim-done (`orr 0x10`): 0x199a38, 0x3386f0 (and menu 7 create 0x33a3a4) | `bic 0x10; orr 8` (enter) and `bic 0x18` (exit) |
| 0x20 | **close request** to the current menu | tab state 6 init 0x6d5c5c (back tab / B), state 24 exec 0x6d7ec4, state 14 0x6d84b0, state 4 init 0x6d5a50 (only if `FUN_006d1d40()` fails, i.e. a menu is still open), BsMenuMain 0x1a07bc / 0x1a0acc; Vapecord | menus' exit-state init (`bic 0x20`, e.g. 0x19a64c, 0x338c80). Tab state 4 init 0x6d59a8 and **state 7 exec 0x6d754c** clear it. BsMenuChest exec 0x1c3a4c reacts to it (goes to its exit state) but does not clear it |
| 0x40/0x80/0x100 | other system around 0x57d000 | 0x57d354, 0x57d624, 0x57ee60 | not researched |
| 0x200 | BsMenuMgr: skip the map/panel logic | 0x5daa24 | 0x6d20f4. Not researched |
| 0x400 | (0x25d2c0 / 0x25d9e4) | | tested 0x6d2590. Not researched |
| 0x800 | menu busy (set by many menus) | e.g. 0x19f0fc (0x810), 0x6ad68c | menu create; tested by tab state 0 (0x6d5150), 0x2f64f4. Not researched |
| 0x1000/0x2000 | 0x315f30 / 0x316b28 | | not researched |
| 0x4000 | tested by the tab show filter 0x6d4eb0 | | not researched |

Bits 1/2/4 are a three-way state of the bottom screen. Bits 8/0x10 are the **handshake between the tab bar and
a menu it opened**. 0x20 means "close now".

### 2.1 Spawn condition (BsMenuMgr 0x6d1d78, V)
```
0x6d1d84 ldrb r0,[G,#2]; cmp #2; bne out           ; a request is pending
0x6d1d90 bl 0x5ce6dc; cmp r0,#0; strbne #1,[G,#2]  ; (system busy -> request cancelled)
0x6d1da8 ldr r0,[0x94fd58]; tst r0,#4; bne spawn   ; bottom screen free
0x6d1db4 bl 0x2f74c8; cmp r0,#0xa4; bne out        ;   or room 0xA4
0x6d1dc0 ldrb r0,[G,#3]; cmp #0x8c; bhs out
spawn:   G+2 = 3; proc_spawn(0x98c3e4[id], parent = top open menu or BsMenuMgr, id)
```

### 2.2 BsMenuMgr+0x1e4 / +0x1e8 (V)
* **+0x1e4 = BsMenuMap** (profile 0x219, factory 0x7f294c, vtable 0x8f92cc), the town-map panel. BsMenuMgr
  0x6d20f4 creates it in outdoor rooms (not the campground) when **G+9 (0x94fd15) == 1**. When **G+9 == 0** and
  the map child is ready (`*(u8*)0x94fc20`), it calls `FUN_006d1820` (the map child plays its exit), and BsMenuMap's
  destroy (0x6d1afc) sets flags `&~2 | 4` and clears +0x1e4. If the map exists but is not ready yet, bit 4
  is set directly. So in town **+0x1e4 != 0 is the normal field state**; it is not an error.
* **+0x1e8 = BsMenuRoomMgr** (profile 0x261, vtable 0x8edfc0), the in-house bottom panel; its command byte is
  G+0xd (0x94fd19).
* Attempt 2 failed because nobody wrote G+9 = 0. Tab-bar state 4 init 0x6d5998 does exactly that:
  `if (mgr+0x1e4) G+9 = 0; else flags = flags&~2|4; if (mgr+0x1e8) G+0xd = 0;`, and its exec 0x6d53e4 waits
  for `anim done && FUN_006d1d40() && (flags & 4)` before state 5 sends the request.

## 3. Tab-bar protocol for a menu opened by the tab bar (B)

State table 0x85385c (name, init, exec); exec→PTMF list 0x853694 (state 3 = +0x00, state 18 = +0x20,
state 24 = +0x98, state 7 = +0xc8). **V** throughout.

1. **State 3** tab select (exec 0x6d5430). Before opening, the player must be in mode 7/8
   (`FUN_003170f8`). If not, `FUN_0052c01c(0x8b)` puts an action request with mode 7 (+0x19 = 7), which stops
   the player. Then → **state 4**.
2. **State 4** "メニューイン" (init 0x6d5998): clears 0x20, tabs fly out, G+9 = 0 (take down the map) or set bit 4.
   Exec 0x6d53e4 waits for bit 4 → **state 5**.
3. **State 5** "メニュー切り替え" init 0x6d6f90: back tab only for i != 5; **0x6d701c `bl 0x6d1ffc(0x85376c[i], 1)`**.
   Exec 0x6d6d44:
   ```
   0x6d6d54 ldr r0,[0x94fd58]; tst #8; beq return        ; wait: menu started entering
            (first time: tab sound 0x950060[i])
   0x6d6d94 cmp index,#5; bne normal
   0x6d6d9c tst flags,#0x10; addne sl,0x853694,#0x98 -> change state  ; tab 5: -> STATE 24
   normal:  show the back tab (N_back_00 in-anim) ...
   0x6d6e38 tst flags,#0x10; beq return                ; wait: menu fully in
            arm button i, -> state 0x853694+0 = STATE 3 (tab select, back tab live)
   ```
4. **Tabs 0–4 (pockets, etc.)**: the tab bar sits in state 3 with the back tab (key mask 8, i.e. B) armed.
   Pressing back / B / the same tab gives **state 6** (init 0x6d5bcc: `flags |= 0x20`, back tab out). The menu sees 0x20
   and runs its exit state (`bic 0x20`). When the exit animation ends it does `bic 0x18` and deletes itself. State 6 exec 0x6d5b40
   waits for `FUN_006d5df4(this,10) && FUN_006d1d40()` (G+2 == 1, no menu open) → **state 18**.
5. **Tab 5 (menu 7, no back tab)**: the tab bar sits in **state 24** "メニュー終了まで待機" (exec 0x6d7e78):
   ```
   0x6d7e84 ldr r0,[0x94fd58]; tst #8; bne return       ; menu still there
            if (mgr+0x40 == 1) { if (mgr+0x1f4) FUN_001fa354(); mgr+0x40 = 0 }
   0x6d7ec4 flags |= 0x20; FUN_00694918(*0x94f708, 10); this+0x19b0 |= 1
            -> state 0x8536b4 = STATE 18
   ```
   So for tab 5, the signal that "the menu closed" is **bit 8 going to 0**. The menu closes itself (B / its own close
   button) and clears 0x18 when its exit ends.
6. **State 18** "地図同期タブ入場" init 0x6d7d00: outdoors and not the campground → **G+9 = 1** (BsMenuMgr
   recreates BsMenuMap; the map child sets bit 1 then 2). Otherwise `flags = flags&~6|1`. Also G+0xd = 1,
   mgr+0x1fc = 0xe, SE. Exec 0x6d7c44: wait for bit 1 → **state 7**.
7. **State 7** "メニューアウト待ち" init 0x6d77a8: `0x19b4 |= 0x3ff` (all tabs in, including tab 5 with our
   0x6d5014 patch); if no map, `flags = flags&~1|2`. Exec 0x6d74d4: wait until tab anim done && bit 2. Then
   **`FUN_0052c698()` / `FUN_0052c664()`**: if the player mode is 7 (resp. 0xd), set mode-object+0x1a = 1, which releases the
   player (**I**: +0x1a = "end request"). Clear 0x20; 0x191b = -1 → **state 3**.

### Why attempt 1 softlocks (V)
BsMenuChest never sets bit 8, so the tab bar never leaves step 3 (state 5 exec returns at 0x6d6d5c every frame).
The chest's own close (B / close button → exit state 1 0x1c2d5c/0x1c2cfc → `FUN_005210a8(this)` → destroy
0x1c3c90 → open-list removal 0x6aa8c8) leaves flags = 4 and G+2 = 1. States 18/7 never run, so there is no map
(G+9 stays 0), no tabs, and the player stays in mode 7. The chest destroy's own writes (`G+0x1f = 1` = "menu
result ready" for BsMenuMain wrappers; `BsMenuMain+0x4d7 = 0`, a shared tooltip toggle that ~20 menus write)
have nothing to do with the hang.

## 4. Fix for approach 1 (C) — recommended

Keep: 0x6d5014 `mov r0,#1`; **0x85376c[5] = 0x89** (stock 0x07; this table is also read by state 11 init 0x6d805c,
but only for indices 6/7); the 4 ChangeStockWarehouse vtable words; the 0x6d2ff4 `clrflag` hook (extra safety).
**Remove** the 0x6d54d0 hook (restore `E59F0468`) and the `dbgtab`/`tabstock` code (frees 8 insns + the
0x94fd88 literal).

New patches:
| site | stock | new |
|---|---|---|
| 0x6d701c (state-5 init) | `bl 0x6d1ffc` (EBFFEBF6); r0 = id byte, r1 = 1, result unused (next insn reloads r0) | `bl CAVE3+0` → `req` |
| 0x8eb8bc (BsMenuChest vt+0x18 destroy, only reference to 0x1c3c90) | 0x001c3c90 | CAVE3+24 → `close` (new jump entry) |

```
req:                            @ from 0x6d701c. r0 = menu id (0x85376c[tab]), r1 = 1
    cmp   r0, #0x89
    bne   0x6d1ffc              @ other tabs: stock request (tail call, lr = 0x6d7020)
    push  {r4, lr}
    bl    0x6d1ffc
    ldr   r1, =DBG
    strb  r0, [r1]              @ DBG = 1 only if accepted (0x6d1ffc returns 0 or 1)
    cmp   r0, #0
    ldrne r1, =0x94fd58
    ldrne r2, [r1]
    orrne r2, r2, #0x18         @ "menu entered + ready": state 5 -> state 24 (tab-5 path, no back tab)
    strne r2, [r1]
    pop   {r4, pc}
close:                          @ BsMenuChest destroy (vt+0x18); r0 = chest
    push  {r4, lr}
    bl    0x1c3c90              @ stock destroy; returns 2 in r0 (kept). DBG still 1 here, so any
                                @ cabinet write during teardown still goes to our discard hooks
    ldr   r1, =DBG
    ldrb  r2, [r1]
    cmp   r2, #0
    movne r2, #0
    strbne r2, [r1]             @ leave debug mode
    ldrne r1, =0x94fd58
    ldrne r2, [r1]
    bicne r2, r2, #0x18         @ "menu gone": state 24 -> 18 (map back) -> 7 (tabs in, player freed)
    strne r2, [r1]
    pop   {r4, pc}
```
Size: 12 + 12 insns + 1 jump-table word + literals (DBG, 0x94fd58) ≈ 0x6c bytes. After removing `dbgtab`/`tabstock`
(0x20 + literal), the net growth is ≈ 0x4c. Registers: `req` keeps r4–r11 (the state-5 init keeps r4/r5/r7/r8 live
across the call: r5 = this+0x1900, r7 = 0, r8 = 1). `close` keeps r0 = 2 for the framework.

How DBG is cleared: in `close`, after the stock destroy, so it covers every way the chest closes (B, close button,
0x20). The `clrflag` hook on 0x6d2ff4 (stock house button) and the `strb r0` in `req` (refused → 0) also clear it.
The locker (menu 0x3D) and the stock storage never see DBG = 1, so `close` leaves the flags alone for them.

Optional, more faithful variant (+4 insns): set 0x18 in the chest's enter-state init instead of at request time
(rodata PTMF word **0x848dfc** = 0x1c2a88, BsMenuChest state 0 "入場" init; table 0x848df8):
`ldr r1,=DBG; ldrb r2,[r1]; cmp r2,#0; ldrne r1,=0x94fd58; ldrne r2,[r1]; orrne r2,r2,#0x18; strne r2,[r1]; b 0x1c2a88`
and `req` shrinks to `cmp/bne/push/bl/ldr/strb/pop`. This only matters if BsMenuMgr accepts the request and then
fails to spawn the chest (heap exhausted). In that case the request-time variant leaves 0x18 set with no menu,
and the tab bar waits in state 24.

Expected sequence (all stock code after our two writes): tap tab 5 → state 3 stops player → state 4 tabs out,
G+9 = 0, map exits, bit 4 → state 5 requests 0x89 (DBG = 1, flags |= 0x18) → state 24 (bit 8 set) → chest
spawns, item list → B / close → chest exit → destroy → `close` clears 0x18 → state 24: flags |= 0x20 → state 18:
G+9 = 1, map recreated → bit 1 → state 7: tabs in (tab 5 included), bit 2 → clear 0x20, release player → state 3.

## 5. Approach 2 (D) — not recommended

To spawn from tab-select you would have to do yourself what states 4/5/24/18/7 already do: stop the player
(mode 7), animate the tabs out, take the map down (G+9 = 0 and wait for bit 4), send the request only after bit 4,
and after the chest closes set G+9 = 1, wait for bits 1/2, bring the tabs back and release the player. Only
setting bit 4 by hand would spawn the chest over a live BsMenuMap (two bottom-screen owners) and still leave the
tabs and player unhandled. Approach 1 reuses all of that, so it is both smaller and cleaner.

## 6. Open questions / live tests
1. After closing: tab bar back with tab 5 visible, map back, player moves (state-7 release). Then open pockets and
   close them; open storage at home (stock button) and check that it shows the real storage (DBG = 0).
2. Online: tab 5 now opens storage instead of the people list (as before).
3. Close via the chest's on-screen close button as well as B; both go through destroy (V), but check both.
4. `FUN_0052c698` releasing the player via +0x1a = 1 is inferred from state 7 being the only place that runs it on this path.
