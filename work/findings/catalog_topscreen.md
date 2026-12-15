# catalog_topscreen — why the top screen stays covered after the debug catalog closes, and the fix

Static research only (code.bin, `work/dc`, `tools/xr.py`). **V** = read in raw disassembly; **I** = inferred.
Scratch: `work/findings/scratch_catalog_topscreen/` (`scan612.py <offs>` = every `strb [rX,#off]` in .text;
`scanld.py <offs>` = every `ldrb [rX,#off]`).

## 1. Summary

The "2D panel" is **two separate stock objects that the catalog turned on and that the stock exit leaves on
in our setup**:

| what the player sees | object | on-switch | why it stays on |
|---|---|---|---|
| orange checkered full-screen background (top) | **BsMenuBg** (`*0x94f708`, = BsMenuMgr+0x1dc, layout `Layout/Menu/mvmnt_undscrn.arc`), its top layer (+0x3cc) drawn while **+0x612 = 1** | catalog create step 4 `FUN_0021a298` → `FUN_006953b8(bg, 1, 0)` (0x21a49c) | the exit requests "top off" (`FUN_006953b8(bg,0,6)`, a fade that only writes +0x612 = 0 when its animation ends) and deletes itself **in the same frame**. Our `c_cat_destroy` clears 0x18, tab-bar state 24 then calls `FUN_00694918(bg,10)` (0x6d7ed4) one frame later. That **replaces** the BsMenuBg state, so the fade never finishes and +0x612 stays 1 |
| wallet ("471,250", gold bar, top middle) + date/time (bottom left) | **BsTimeBelWindow** (vt 0x8f076c, `Layout/Menu/time_bel_win.arc`), drawn while its MoneyProc (+0xb64) is shown (+0xb90) | book enter state 選択入場 init 0x21ba64: `FUN_00290cfc(1)` → **0x950712 (0x950708+0xa) = 1** | book exit state 選択退場 init 0x21bf78..0x21bfa0 calls the hide `FUN_00292ca8` **only when mode ≠ 0**. Mode 0 (T&T) leaves the wallet to the shop. In town nobody clears it until the next scene change |

Neither leftover touches MENU_FLAGS, G or the open-menu list. That is why everything we watched (0x94fd58 = 2, G, tab bar)
looked normal. G+7 = 1 is the normal value after a close: the stock destroy writes it at 0x21ca84 (V). It has no
literal-pool readers besides the two writers 0x21ca24 / 0x315818 (V).

**Fix (≈ 10 instructions, all in `c_cat_destroy`):** after the stock destroy, do what the stock destroy itself does on
its "killed while open" path (0x21cb54..0x21cb5c): `bg+0x611 = 0; bg+0x612 = 0`. Also hide the wallet with
`FUN_00292ca8()` if it was off before the catalog opened.

## 2. BsMenuBg top cover (V)

* Instance: `*(u32*)0x94f708` (getter `FUN_006947d0`, 0x6947d0: `ldr r0,=0x94f708; ldr r0,[r0]`), the same pointer
  as BsMenuMgr+0x1dc (created in BsMenuMgr create 0x6d3e28 from profile 0x260). Create 0x694f0c loads
  `mvmnt_undscrn.bclyt` twice: +0x280 (bottom) and +0x3cc (top).
* Draw 0x694eb0:
  ```
  0x694ebc ldrb r0,[r0,#0x610]; cmp #0; beq out          ; 0x610 = BsMenuMgr+0x38 != 0, set every frame (0x6d4190)
  0x694ecc mov r2,#1; add r1,r4,#0x280; bl 0x569e6c       ; bottom layer, screen 1
  0x694ed8 ldrb r0,[r5,#0x12] (=+0x612); cmp #0; beq out
  0x694ef8 mov r2,#0; add r1,r4,#0x3cc; bl 0x569e6c       ; TOP layer, screen 0  <- the orange cover
  ```
  (Screen 0 = top: BsTimeBelWindow, which the player sees on top, also draws with r2 = 0, at 0x2934bc / 0x2934f8.)
* States (FSM +0x14, table 0x848140, names in UTF-8): 待機 idle (0x6947e4/0x6947e0), 背景替え "bottom bg change"
  (init 0x694cf0 / exec 0x694bdc, requested by `FUN_00694918(bg, kind)` → +0x614 = kind), 上画面着替え "top change"
  (init 0x6949e0 / exec 0x694990, requested by `FUN_006953b8(bg, on, kind)`).
* `FUN_006953b8(bg,on,k)` 0x6953b8: `if (bg[0x611]==on) return; bg[0x611]=on; bg[0x618]=k; state = 上画面着替え`.
  Init 0x694a10..0x694a28: `bg[0x612] = bg[0x612] | bg[0x611]` (stays 1 while fading out). Exec 0x694990:
  ```
  0x69499c bl 0x74fdd0 (anim +0x5e0 done?) ; beq return
  0x6949b4 ldrb r0,[r4,#0x611]; strb r0,[r4,#0x612]      ; the ONLY place that ends the cover after a fade
  0x6949c8 state = 待機 (0x848120)
  ```
  The state change `FUN_0081b218` (0x81b218) looks up the new state, stores it and calls its init at once. A second
  request replaces the running state (V).
* All writers of +0x611/+0x612 (scan612.py, V): 0x6949b8 / 0x694a28 (top change), 0x694b5c/60 (menu-system reset
  0x694b54), 0x69506c/70 and 0x69523c (create), 0x695480/84 (ctor), and **0x21cb58/0x21cb5c in the catalog destroy**.
  `FUN_00694918` (bottom change) never writes them (0x694918 / 0x694cf0 V).

### Sequence that leaves the cover on (V except the timing marked I)
1. Catalog create step 4 (mode 0): `FUN_0021a298` → 0x21a49c `FUN_006953b8(bg,1,0)` → cover fades in, +0x612 = 1.
2. Quit / B: ボタン退場 0x21b008 → 選択退場 (or list退場 for mode≠0). Exec 0x21bcb4 (選択退場), after its own animation:
   `0x21bd18 FUN_006953b8(bg,0,6)` (fade-out starts, +0x611 = 0, +0x612 still 1), `0x21bd24 FUN_002f6d18()`,
   **`0x21bd30 b 0x5210a8`** (delete self, no wait). Same pattern in list退場 0x21b640 / 0x21b64c.
3. Destroy 0x21ca24 → our `c_cat_destroy` clears MENU_FLAGS 0x18. The stock destroy clears the cover only
   if `*(u8*)0x952a20 == 1` (0x21cb10..0x21cb5c), but ボタン退場 already cleared that flag via `FUN_004effb0`
   (0x21b08c), so this branch is skipped.
4. Next tab-bar frame, state 24 exec 0x6d7e78: bit 8 clear → `0x6d7ed4 bl 0x694918(*0x94f708, 10)` → BsMenuBg goes
   to 背景替え **before the fade-out ends** (I: the fade lasts more than 1–2 frames) → exec 0x694990 never reaches 0x6949b8
   → **+0x612 stays 1 forever**. Nothing in town requests another top change.

Why stock works: in the T&T shop nobody touches BsMenuBg after the catalog, so the fade finishes. Stock tab menus avoid
the problem by waiting: BsMenuItem's close 0x19569c does `if (FUN_00765f54(bg)) FUN_005210a8(this)`. FUN_00765f54
(0x765f54) returns 0 while BsMenuBg is in the top-change state. The catalog was never written for the tab bar, so it
does not wait (V).

## 3. Wallet + clock panel (V)

* BsTimeBelWindow (RTTI vt 0x8f076c; create 0x293510, exec 0x29435c, draw 0x293474, destroy 0x29480c; globals
  0x950708, instance at 0x950708+0xc). Draw: when `0x950708[2] == 0` (no event timer), it draws `time_bel_win`
  (+0x6c, screen 0) iff **+0xb90 == 1**. +0xb90 is MoneyProc(+0xb64)+0x2c "shown".
* MoneyProc update 0x294fb4: it hides while menu 0x6c/0x6d/0x6e/0x68/0x69 is open (table 0x856a5c), or while
  `0x952a20 == 1` and the catalog (0x7C) is closed. Otherwise it **follows 0x950708+0xa** (show request) through its show (+0x70)
  and hide (+0x78) states.
* Show: `FUN_00290cfc(k)` 0x290cfc: `if (!g[0xa]) { g[0xa]=1; g[0xb]=k; return 1 } return 0`.
  Hide: `FUN_00292ca8()` 0x292ca8: `if (g[0xa]) { g[0xa]=0; return 1 } return 0`.
* Catalog: 選択入場 init 0x21ba54..0x21ba64 `if (!this[0x3bab]) FUN_00290cfc(1)`. 選択退場 init:
  ```
  0x21bf78 ldr r0,=0x3bab; ldrb r0,[r0,r4]; cmp #0; bne out
  0x21bf90 ldrb r0,[this+0x3ba1] (mode); cmp #0; beq out     ; mode 0 = T&T book: wallet NOT hidden
  0x21bfa0 b 0x292ca8
  ```
  Modes 4/5 show/hide in list入場/list退場 (0x21b488/0x21b498, 0x21b82c). Mode 0 relies on the shop. BsTimeBelWindow
  destroy (scene change) zeroes +9/+0xa/+2 (0x294840..0x294848), which explains why the stock T&T exit is clean.

## 4. The fix

```c
/* game.h */
#define MENU_BG      0x94f708                       /* u32: BsMenuBg instance */
#define WALLET_REQ   0x950712                       /* u8: BsTimeBelWindow wallet show request (0x950708+0xa) */
#define wallet_hide  FN(0x292ca8, int, void)        /* clears WALLET_REQ, returns 1 if it was set */

/* vins: + s32 cat_wallet;  in c_tab_req, catalog branch, when ok:  vins.cat_wallet = U8(WALLET_REQ); */

int c_cat_destroy(void *cat) {                      /* vtable word 0x8edd34 */
    int r = catalog_destroy(cat);                   /* stock 0x21ca24, returns 2 */
    if (vins_cat_open) {
        u8 *bg = (u8 *)U32(MENU_BG);
        if (bg) { bg[0x611] = 0; bg[0x612] = 0; }   /* top cover off now, as stock 0x21cb54..0x21cb5c */
        if (!vins.cat_wallet) wallet_hide();        /* the T&T book leaves the wallet to the shop */
        vins_cat_open = 0; cat_bits_ptr = 0;
        U32(MENU_FLAGS) &= ~0x18u;                  /* only now: tab state 24 -> 18 -> 7 */
    }
    return r;
}
```
* Writing +0x612 = 0 while the fade-out state is still running is safe. That state's exec would write
  +0x612 = +0x611 = 0 anyway, and the draw skips the top layer at once. The next open (`FUN_006953b8(bg,1,0)`) passes the
  `+0x611 == on` early-out (0) and re-inits the animation (0x694a30..0x694a58). The cover disappears instantly instead of fading
  (cosmetic).
* `wallet_hide()` lets MoneyProc play its own hide animation (the next update sees +0x2c ≠ +0xa). The `cat_wallet` guard
  only matters if something else had the wallet up before the catalog opened. A plain unconditional `wallet_hide()` is
  the 1-line variant.
* Cost: about 10–12 ARM instructions + 2 literals, plus 1 byte/word in vins and 2 instructions in `c_tab_req`. It is C in the blob, so no new cave.

**Animated alternative (more faithful, more patches, not recommended):** make the catalog wait like BsMenuItem. Replace
`b 0x5210a8` at **0x21bd30** and `bl 0x5210a8` at **0x21b64c** with a stub that deletes only when
`FUN_00765f54(*0x94f708) != 0`. The exec re-runs each frame. The repeated `FUN_006953b8(bg,0,6)` is a no-op (+0x611 already 0),
but `FUN_002f6d18` (mgr+0x40 = 0, `FUN_001fa354(mgr+0x1f4)`) would run each waiting frame at 0x21bd24 (I: harmless). The wallet hide is still needed.

## 5. Open questions / live tests
1. In the stuck state, read `*(u32*)0x94f708` → bytes +0x610/+0x611/+0x612. The diagnosis predicts **1/0/1**.
   Also read u8 **0x950712**, which should be **1**. The time-bell instance is `*(u32*)0x950714`, and its +0xb90 should be 1.
2. Discriminating test without a rebuild: open and close the pockets. Their close runs a full top change and waits for it
   (0x19569c), so the **checkered cover should go away, but the wallet+clock should stay** (0x950712 still 1).
3. After the fix, check four cases: close from the book screen (Quit/B → 選択退場), after ordering (dialog → browse → back),
   and from the list screen. Every path ends in `FUN_005210a8` → destroy → hook. Also check that the pockets still show
   the cover and wallet normally afterwards.
4. Not verified: the length of the `mvmnt_undscrn_change` animation, and whether the destroy runs in the same or the next
   frame after `FUN_005210a8`. Either way state 24 needs only 1 frame, so the fade cannot finish unless it is ≤ 1 frame.
