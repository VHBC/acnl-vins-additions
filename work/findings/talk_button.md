# talk_button: an "Interact" button on the bottom screen while talking to a villager

USA Welcome amiibo, code.bin. Static research only. **V** = read in raw disassembly (`tools/xr.py`) or the
decompile. **I** = inferred. Scratch: `work/findings/scratch_talk_button/` (layouts extracted from the ROM in `arc/`,
unpacked in `x_mvmnt_undscrn/`, `x_slct_win/`, `x_cmn_btn/`, `x_msg_win/`, `x_btn_pos/`).

## 1. Summary / recommendation

* **Draw the button inside the choice window's own layout, `Layout/selWin/slct_win.arc`.** Add a hidden pane group
  under `RootPane` and make it visible from the C tick only while the conversation partner is a resident villager and
  the talk is in its choice state. That layout is drawn exactly while a choice bubble is on screen. Its instance is
  reachable from the talk object (`choice+0x100`). It already contains the bubble frame, the fonts and the text
  materials, so no texture or font has to be added. A fallback is the BsMenuBg layout (§2.3).
* **Detection, all V:**
  * talk object `T = *(*(u32*)0x95deac + 0x14)`. `T[4] == 5` means the choice state (exec 0x602b34).
  * choice `C = *(u32*)(T+0x34c)` with vtable 0x909228 (ChoiceStandardWin).
  * partner actor `A = FUN_0052c878()`. This returns 0 unless talk mode 1 or 2 is active.
  * villager save slot `S = *(u8**)(A+0x1028)`. The slots are an array: `*(u32*)0x95BF74 + 0x292A4 + k*0x2518`, k = 0..9.
* **Tap:** TOUCH 0xad56e0 is not locked by the talk path (I, strong). The text page-advance treats a touch-down anywhere as
  A, but **only in states 3/4. In the choice state (5) a tap outside the option boxes does nothing** (V). Consume the tap
  with `FUN_001b732c(0xad56e0)` (V: clears the touch state).
* **Leaving the talk:** use the game's own "forced selection". Writing `*(s32*)(C+0x1270) = C[0xc0]` (the cancel option)
  makes the choice window take that option on its next update. This is the same write the stock auto-cancel does at
  0x602c6c, and `SelectWindow` update 0x208568 consumes it (V). The flow then takes its cancel branch and the villager
  ends the talk normally (I). When the mode is back to none and the player is idle (state 6), open our own
  SYS_Player choice window with `FUN_0067f0c8`, as the debug menu does.
  Do **not** cut the talk with `FUN_006021d0` or by deleting objects: the mode-1 handlers (0x165198) and the NPC recept
  keep their own state, and nothing static ends both cleanly.
  Injecting our options into the villager's flow would mean editing hundreds of personality flow files.

## 2. What is on the bottom screen during a villager talk

### 2.1 Background: BsMenuBg (V)
* BsMenuBg `*(u32*)0x94f708` (vtable 0x8f8904, create 0x694f0c) loads `Layout/Menu/mvmnt_undscrn.arc` twice: bottom
  instance at **bg+0x280**, top instance at bg+0x3cc. Draw 0x694eb0 draws +0x280 whenever `bg[0x610]`, and +0x3cc only if
  `bg[0x612]`.
* `bg[0x610]` is written every frame by BsMenuMgr execute 0x6d4190: `bg[0x610] = mgr[0x38]`, which is 1 in every room
  with room flag 4 or 8 (`*(bool*)(*(mgr+0x1dc)+0x610) = mgr[0x38] != 0`, room 0xa4 excepted). So the checkered layout
  is always drawn in town under the map. It shows wherever the map (mgr+0x1e4) is not covering it, which is the
  "plain checkered" screen in a talk (I: the exact map-hide path in `FUN_006d20f4` was not traced).
* Panes (bclyt dump): `RootPane` 400x240 → `N_mvmnt_Uscrn` → `P_base_00`, `P_base_01` (432x240, mat0/1,
  texture `my_mvm_check.bclim`, the only texture; **no fnl1 = no fonts**). Kind animation `mvmnt_undscrn_kind.bclan`
  switches the tile icon for menus (`FUN_00694918(bg, kind)`, ~25 menu callers, none in talk code).
* The layout is visible in town all the time (map, menus, talks), so a pane added here must be shown and hidden from code.

### 2.2 Choice bubble: SelectWindow inside ChoiceStandardWin (V)
* `script::ChoiceStandardWin` (vtable 0x909228) = `*(talk+0x34c)`. **It embeds a `SelectWindow` (state::Mode, vtable
  0x8ed7e0) at choice+0xdc** (V from 0x602c20: `r8 = choice+0xdc`, and `r8+0x538` is the button manager. SelectWindow
  init 0x2097cc and update 0x208568 use `this+0x538` for the same manager. choice+0x1270 = SelectWindow+0x1194, below).
* SelectWindow layout = **sw+0x24 = choice+0x100**. `FUN_0056878c(layout, "name")` finds a pane (V, used everywhere,
  e.g. 0x207d58 `(code removed)`). The archive is `Layout/selWin/%s.arc` with
  "slct_win" / "cmn_slct_win" (strings 0x8879f0 / 0x92fad8 / 0x92fad4). BsMenuMgr preloads slct_win.arc
  (`FUN_00209770`, from 0x6d36e8).
* slct_win.bclyt (320x240, origin = screen centre, +y up): `RootPane` → `N_all` → `N_slct_win` (0,106) →
  `P_kuchi_sh_00`, `W_slct_sh_00` (wnd1 shadow), `P_kuchi_00` (tail), `P_pattern_00`, **`W_slct_00` (wnd1 bubble
  frame, 234x64)** → rows `N_meg_00..05` (y -32 … -192 under the window, each `S_meg_0n`/`T_meg_0n` (txt1 font 0 =
  Garden_msg_size16, mat 18/20/…)/`RS`/`RT` + `B_cntnts_0n` bnd1 186x30 at x-24), `N_slct_00` cursor; `N_anlg_slct`;
  `N_cmnbtn_pos` (0,-161). fnl1 = Garden_msg_size16.bcfnt, Garden_ruby.bcfnt. Fonts are global, so menu_tab.arc
  likewise holds no .bcfnt.
* Layout code 0x207d58 sizes `W_slct_00`/`W_slct_sh_00` to the widest option text and moves the `N_meg_0n` x
  positions. **The width of the bubble, and so the left edge of the option hit boxes, depends on the text** (V). With long
  options the hit boxes can reach x < 60. Hence the forced-selection design in §5, which wins over a simultaneous tap.
* Option buttons: `ButtonActionControl` at sw+0x538, button i at sw+0x620+i*0xe0, bound panes `B_cntnts_0n`. The touch
  hit test is in the button control, `FUN_002f5bbc` (debug_ui_button.md). Decided button: `FUN_007237e0(sw+0x538)`.
  The back button is a `cmn_btn` at sw+0xb60 (`N_cmnbtn_pos`, SYS_2D_UI msg 0x4f).

### 2.3 How to add the button (layout edit, a tools/build_layout.py-style script)
Recommended: **slct_win.arc** (`romfs/Layout/selWin/slct_win.arc`, LayeredFS). Copy sections byte for byte as
build_layout.py does for menu_tab, and insert them directly after `pae1` of `N_all`, i.e. as children of `RootPane`.
They then do not follow the bubble's in/out animation and stay at a fixed spot:
1. `pan1 N_vins_btn`: copy of `N_cmnbtn_pos` (pan1). Set name, **flags byte +8 bit0 = 0 (hidden)**, translation
   +0x24 = layout (x, y). Screen → layout: `x = sx - 160`, `y = 120 - sy`. For a button centred at screen (35, 78):
   **(-125, 42)**.
2. Under it (`pas1` … `pae1`): `wnd1 W_vins_btn`, a copy of `W_slct_00` (same frame and materials 39/40, i.e. the bubble
   look), size +0x44 = (50, 28), translation 0. Then `txt1 T_vins_btn`, a copy of `T_meg_00` (mat 18, font 0) with new
   text. Text recipe from build_layout.py: buffer/len +0x4C, text offset +0x58, glyph size +0x64. For "Interact"
   (8 glyphs) in 50 px use about 6x9 glyphs, or use a shorter label / two lines.
3. Update the section count in the header (+0x10) and the file size (+0xC), then repack with `tools/darc.py pack` against the
   original arc. No new texture, material or font is needed. Pane names are free (the code looks panes up by name only).
Visibility from code: `pane = FUN_0056878c(C+0x100, "N_vins_btn")`, then `pane[0xb7] |= 1` / `&= ~1` (bit0 of +0xb7 =
visible, V: 0x207d58 and debug_ui_button.md). The children follow their parent. Set it **every frame**. The layout is shared by
every choice in the game (shops, our own SYS_Player debug menu), so it must be hidden whenever our condition is false.
Hidden is the file default.

Fallback (if the slct_win route misbehaves): the same pane in **mvmnt_undscrn.arc**, reached as
`FUN_0056878c(*(u32*)0x94f708 + 0x280, "N_vins_btn")`, which is always reachable. It needs one extra fnl1
(Garden_msg_size16.bcfnt) and an extra texture/material, because that layout has neither. It sits *under* the map. Not
recommended.

Not usable: reusing a hidden stock pane. slct_win's spare panes (`N_anlg_slct`, `N_cmnbtn_pos`) are driven by the
window code, and BsMenuBg has no spare panes.

## 3. Detecting "talking to a villager" and which villager

### 3.1 Talk mode / partner (V)
* Mode manager `0x9516a0`: +4 = **partner actor id**, +0xc = current mode object (u8 +0x18 phase, +0x19 mode, +0x1a step,
  +0x10 player id, +0x14 partner id, +0x1c talk kind). `FUN_0052be40()` = current mode (0xe = none). `FUN_003170f8(m,0)` =
  "mode m active" (0xe = any). Mode handler table 0x85e248 (16 bytes per mode).
* Mode 1 = player-initiated talk (idle A press: 0x659a54..0x659a8c, `FUN_006e45d4(player)` nearest talkable,
  `FUN_0052c1a0(player)`). Mode 2 = NPC-initiated (`FUN_0052c4d8(npc)`: +0x10 player, +0x14 npc+0x54). Mode 7 = menu stop.
* **`FUN_0052c878()`**: `if (mode 1 || mode 2) && *(0x9516a0+4) → FUN_006e46c8(id)` (actor by id = `*(entry+0x10)`), else
  returns 0 (0x52c878..0x52c8bc).
* Talk object: `T = *(u32*)(*(u32*)0x95deac + 0x14)` (debug_menu_window §3.1). State byte **T+4** (next state T+5, 9 = none),
  exec table 0x891010 (dispatcher 0x603e80): 3 = 0x602f04 page wait, 4 = 0x602d6c text display, **5 = 0x602b34 choice**,
  8 = 0x602994. `T+0x34c` = choice object, `T+0x364` = current recept.

### 3.2 Which villager (V)
* Normal villagers: profile 0x192 outdoor (size 0x46d8, constructed in **ModuleOutdoor**: thunk 0x150814 → import
  resolved by ModuleOutdoor), 0x191 indoor (ModuleIndoor), 0x194 main street. Static base class `AcNpcNml` (vtable 0x8f8484).
* **`A+0x1028` = pointer to that villager's save slot.** AcNpcNml methods use `this+0x1028` directly (vt+0x154 0x6319a0:
  `+0x249a` shirt, vt+0x158 0x631b30: `+0x8e6`). `AcNpcNml::TalkRcpt` (vtable 0x90ac84) uses `*(*(recept+0xf0)+0x1028)`
  (0x760fcc, 0x6342dc, 0x634928 `+0x24f2` catchphrase, …).
* Slot array: `*(u32*)0x95BF74 + 0x292A4 + k*0x2518`, k = 0..9 (0x5ca9cc: `ldr r0,=0x95bf74; ldr r0,[r0]; add #0x29000;
  add #0x2a4`; stride = literal 0x119304 = 0x2518). Slot VID u16 at +0x2c, personality u8 at +0x2e. Valid slot =
  `FUN_00301e20(slot)` (VID < 0x18f, personality < 8, town-id check). Index `k = (S - base) / 0x2518`.
* Actor VID: `FUN_0051cbdc(A)` = `A[0x9a8]==0 ? *(u16*)(A+0x9ac) : 0x18f`. Use it as a cross-check against `S+0x2c`.
* Friendship (V, per player): record = `FUN_00309eb8(S, playerBlock + 0x55A6)` → `S+0x8EE+i*0xF2` (16 records) or 0.
  The player block is `*(u32*)(0xAAEF18+0x234)` (= 0xAAF14C, current player). Record valid if `rec[0xbc] & 0x80`.
  **friendship = (rec[0xb9] >> 1) | ((rec[0xba] & 1) << 7)**, 0..255 (0x11b248, 0x10ea10, 0x1119ac). The friendship tiers
  are table 0x88ec60 = {200,150,100,60,30,0}. Writing it back means preserving the other bits of b9/ba (I).

## 4. Touch during a talk

* TOUCH 0xad56e0 (+0 touching, +1 changed this frame, +0xa/+0xc s16 x/y, +0xe frames held, +0xf frames since release,
  +0x1a previous). It is updated every frame by `FUN_001b735c` (from `FUN_001b666c`). The only per-frame clear is BsMenuMgr execute
  0x6d4198: `if (mgr[0x208]) FUN_001b732c(TOUCH)`. mgr+0x208 is set by `FUN_006d3b80` (callers 0x284994/0x284aa8 only) and
  cleared at 0x6d2878. **None of these is in the talk path**, so touch keeps updating in a conversation (I, strong).
* Game-side touch consumers in a talk (V):
  * TalkSeq turns the virtual key **0x8000 = touch-down** (pad trigger word `*(pad+4)`, `FUN_00521d3c(0x8000)`) into "advance".
    It does this at 0x603040 (page wait, state 3) and 0x602db8 (text speed-up, state 4). Masks 1/2 = A/B.
    **In state 5 (choice) neither runs.**
  * SelectWindow update 0x208568 uses `FUN_00521d3c(0x8000)` only to hide the cursor (`*(FUN_006d1e64()+0x40) = 0`).
  * The option buttons hit-test their `B_cntnts_0n` boxes. A tap outside them is ignored.
* So: show and accept the button **only in T[4] == 5**. Then a tap on it is seen by nobody else, unless the bubble is wide
  enough to reach it. In that case our forced selection (§5) takes priority anyway (0x208568 tests `sw+0x1194 >= 0` before the
  normal decision). Call `FUN_001b732c(0xad56e0)` (V: zeroes touching/changed, x/y = -1, frames = 0/200) after accepting the
  tap, so later consumers this frame do not see it. Whether they run before or after `hook_player_exec` is unknown (I).
  The forced selection makes the order irrelevant.

## 5. Leaving the conversation and opening our menu

### 5.1 Forced selection (V)
* SelectWindow update `FUN_00208568`: `if (*(s32*)(sw+0x1194) >= 0) { sw+0x504 = it; FUN_002f6db4(sw+0x538, it, 1);
  sw+0x608 |= 0x40; → end state }`, otherwise the normal touch/key decision.
* TalkSeq choice state 0x602b34 (stock auto-cancel after a 180-frame timer when `FUN_0075e058(*(0x95362c)+0x1e4, 4)`):
  `idx = C[0xc0]` (cancel option; ≥ 0 only for tag types 5..9). If `0 <= idx < C[8]` and no button is decided →
  **`*(s32*)(C+0x1270) = idx`** (0x602c68 literal 0x1270, `streq r6,[r0,r5]`). C+0x1270 = (C+0xdc)+0x1194.
* The result then goes through the normal path. When `C->vt[0xc]()` reports decided, TalkSeq passes `opt, sel` to the recept
  (0x602c7c..0x602d10) and the flow takes the matching BRANCH case.
* For a choice without cancel (`C[0xc0] < 0`), the last option `C[8]-1` is the nearest equivalent (I).

### 5.2 Why not the alternatives
* Ending the talk object directly (`FUN_006021d0(T)`): the mode-1 object's step machine (`FUN_00165198`, sub-steps 4/5/6/7 via
  the NPC's vt+0x50/+0x6c) and the NPC recept would be left mid-talk. No static "abort NPC talk" exists (none found).
* Showing our messages inside the villager talk: the talk object is a singleton that one recept owns at a time
  (`FUN_00602144` sets `T+0x364 = recept`). `FUN_002faa58` (player message) only starts when the player message slot is idle.
  Injection would mean new flow nodes in the villager flows (hundreds of personality files). Event 7 could be hooked
  (title_events.md), but the villager flows would still need an EVENT node.
* Not recommended.

### 5.3 Risk of the forced cancel
The button is available at every villager choice, including questions the villager asks ("Can I have your X?", trades).
Forcing "cancel" answers the question with its last option. To be safe, show the button only at the **first choice of a
conversation** (track the T[4] transitions into 5 since `FUN_0052c878()` became non-zero). Alternatively accept it as
"Never mind". Either way a live test must confirm that the villager's top menu ends the talk on its cancel option (I).

## 6. Pseudo-C for the blob (inside hook_player_exec, after player_exec_stock, local player only)

```c
#define TALK_OBJ()      (*(u8 **)(U32(0x95deac) + 0x14))
#define talk_partner    FN(0x52c878, u8 *, void)
#define mode_cur        FN(0x52be40, int, void)          /* 0xe = none */
#define pane_find       FN(0x56878c, u8 *, void *, const char *)
#define touch_clear     FN(0x1b732c, void, void *)
#define TOUCH           0xad56e0
#define VIL_BASE()      (U32(0x95BF74) + 0x292A4)
#define VIL_STRIDE      0x2518

static int vil_slot(u8 *a) {                              /* -> 0..9 or -1 */
    if (!a || a[0x9a8]) return -1;
    u32 s = *(u32 *)(a + 0x1028), b = VIL_BASE();
    if (s < b || s >= b + 10 * VIL_STRIDE || (s - b) % VIL_STRIDE) return -1;
    if (*(u16 *)(a + 0x9ac) != *(u16 *)(s + 0x2c)) return -1;
    return (s - b) / VIL_STRIDE;
}

void talk_button_tick(u8 *pl) {
    u8 *T = (U32(0x95deac)) ? TALK_OBJ() : 0;
    u8 *C = T ? *(u8 **)(T + 0x34c) : 0;
    int choice = T && C && T[4] == 5 && *(u32 *)C == 0x909228;
    u8 *a = talk_partner();
    int k = vil_slot(a);
    u8 *btn = choice ? pane_find(C + 0x100, "N_vins_btn") : 0;
    int want = btn && k >= 0 && vins.tb_state == TB_IDLE /* && first choice of this talk */;
    if (btn) { if (want) btn[0xb7] |= 1; else btn[0xb7] &= ~1; }    /* every frame: layout is shared */

    switch (vins.tb_state) {
    case TB_IDLE:
        if (want) {
            u8 *t = (u8 *)TOUCH; s16 x = *(s16 *)(t + 0xa), y = *(s16 *)(t + 0xc);
            if (t[0] && t[1] && x >= 10 && x < 60 && y >= 64 && y < 92) {       /* touch-down inside */
                vins.tb_slot = k;
                s32 idx = *(s32 *)(C + 0xc0); if (idx < 0) idx = *(s32 *)(C + 8) - 1;
                *(s32 *)(C + 0x1270) = idx;                                     /* forced selection */
                touch_clear((void *)TOUCH);
                btn[0xb7] &= ~1;
                vins.tb_state = TB_WAIT_END; vins.timer = 0;
            }
        }
        break;
    case TB_WAIT_END:              /* villager answers the cancel branch, talk ends, player back to idle */
        if (mode_cur() == 0xe && pl[PL_STATE] == 6 && msg_idle(pl + PL_MSG)) {
            vins.sel = -1; *(s32 *)(pl + PL_CHOICE) = -1;
            sys_msg(pl, MSG_INTERACT, 0, 0);        /* new SYS_Player label, e.g. 220 */
            vins.menu = M_WAIT;                     /* existing hook_choice / menu_tick path; vins.tb_slot = villager */
            vins.tb_state = TB_IDLE;
        } else if (++vins.timer > 1800) vins.tb_state = TB_IDLE;               /* 60 s watchdog */
        break;
    }
}

static int friendship(int k) {                             /* current player, -1 if never met */
    u8 *s = (u8 *)(VIL_BASE() + k * VIL_STRIDE);
    u8 *rec = FN(0x309eb8, u8 *, void *, void *)(s, (void *)(U32(0xAAEF18 + 0x234) + 0x55A6));
    if (!rec || !(rec[0xbc] & 0x80)) return -1;
    return (rec[0xb9] >> 1) | ((rec[0xba] & 1) << 7);
}
```
`menu_tick` must not treat the villager menu as the debug menu (use its own `vins.menu` values or a separate state).
`c_tab_pressed` already refuses tabs while `vins.menu != M_IDLE`.

## 7. Verified vs inferred

| claim | status |
|---|---|
| BsMenuBg layout at bg+0x280 drawn whenever bg[0x610]; bg[0x610] = 1 in flag-4/8 rooms (0x6d4190) | V |
| The checkered talk screen is BsMenuBg showing through (map hidden) | I (user observation + above) |
| Choice = ChoiceStandardWin at T+0x34c, SelectWindow at C+0xdc, layout C+0x100 | V |
| Pane visibility = pane+0xb7 bit0, `FUN_0056878c` find by name | V |
| T[4]==5 ⇔ choice state | V (table 0x891010, dispatcher 0x603e80) |
| Touch-down advances text only in states 3/4 | V |
| TOUCH not cleared during talks | I (strong: only clear site gated by mgr+0x208, not set by talk code) |
| Partner = FUN_0052c878(); villager slot = A+0x1028; slot array/stride | V |
| Friendship bit layout and tiers | V (code); "this is friendship" I (tiers 30..200 match the known 0..255 friendship) |
| Forced selection C+0x1270 = idx consumed by 0x208568 | V |
| Cancel option ends the villager's top-level talk | I |
| New panes appended to slct_win render (fonts resolved globally) | I (same mechanism as the confirmed menu_tab "Debug" label) |

## 8. Live tests
1. Talk to a villager: the button appears left of the bubble only at the choice and only for villagers (not Isabelle or shops,
   not our debug menu). Read `T[4]`, `C` and its vtable, `FUN_0052c878()`, A+0x1028 and k over RPC.
2. Tap: the bubble closes with the cancel option, the villager says goodbye, then our window opens. Repeat with a long-text
   choice to check for no double hit.
3. Friendship: compare `friendship(k)` with a known save editor value.
4. Tap during plain text (button hidden): the text advances as stock.
