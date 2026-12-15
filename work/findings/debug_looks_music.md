# debug_looks_music — live appearance editor + town BGM mute

All addresses USA Welcome amiibo, main executable. **V** = read in decompile and/or raw disassembly
(`tools/xr.py`), **I** = inferred. Static research only; nothing here was run.

## 1. Summary
- **Hair style, hair colour, eye colour and tan can be changed live, in place, with the game's own
  Shampoodle path**: write the save bytes, (tan only) write `model+0x1C0`, then call
  `FUN_0068a80c(player)`. That copies save -> player cache -> `PlayerModel` (player+0x1B4) and sets
  `player[0x173] |= 0x28`; AcPlayer's own per-frame code (vt+0x30 `FUN_0068c974`) then calls
  `FUN_001d05d4(model)` every frame until all affected parts are reloaded. The parts are
  **double-buffered**, so the old look stays on screen until the new one is ready: no fade, no hide,
  no pop. This is exactly vapecord's "UpdateTan + UpdateStyle" (USA 0x713798/0x1D0B90/0x68B2E4 ->
  WA 0x712C48/0x1D05D4/0x68A80C, all three checked in code.bin). (V)
- **Face is the exception**: the face texture (`Player/face_tex/{boy|girl}NN{a|b}.bcres`) is loaded
  once per model build into face slots and bound into the head model at head-attach time. No stock
  path reloads it on a live player. Two ways: (a) **room reload** (stock scene re-entry, robust,
  screen fades) — recommended; (b) an experimental in-place swap using the two face slots
  (A/B ping-pong) — plausible but untested (section 2.6).
- A full in-place PlayerModel rebuild (release + rebuild) is not done by the game for AcPlayer
  and would free resources the live model still draws from — do not.
- **Town music off**: the town BGM sound is the handle at `SoundBgmMgr+0x10`
  (`SoundBgmMgr = *(u32*)0x94D080 + 0x754`). Every frame the manager does
  `SetVolume(handle, fader.current)` from its ducking fader at `+0xF4` (current float at `+0xF8`).
  Forcing that fader to 0.0 every tick mutes the BGM only; SFX/ambient are other sounds.
  Restoring = `bgm[+0x108] = 1` (the stock 30-frame fade back to 1.0). (V for the mechanism; I that
  the hourly music runs in mode 0/1 — one live read confirms.)

## 2. Appearance

### 2.1 Data (V)
Save block `blk = FUN_002fb94c()` (= `FUN_002fe8a8(player[0x1AC])` for the local player);
features at `blk+4`:
| field | byte | valid | getter (clamps to 0) | notes |
|---|---|---|---|---|
| hair style | blk+4 | 0..0x21 (34) | `FUN_00712c18` (>0x21 -> 0) | 0..0x10 = `head_mdl/boyNN`, 0x11..0x21 = `girlNN` (style % 17); 0x10 and 0x21 load `boy_msd`/`girl_msd` (I: bed head) |
| hair colour | blk+5 | 0..15 | `FUN_00712c38` (>0xF -> 0) | bound `*(u32*)0x88EF50` = 0x10 |
| face | blk+6 | 0..11 | `FUN_00712c08` (>0xB -> 0) | texture `Player/face_tex/%s%02d%s.bcres`, %s = "boy"/"girl" by gender |
| eye colour | blk+7 | 0..5 | `FUN_00712c28` (>5 -> 0) | bound `*(u32*)0x88EF54` = 6 |
| tan | blk+8 | 0..15 | `FUN_00712c48` -> `(tan>>1)`, 0..7 | only 8 visible shades (table `FUN_0020ce2c`, 8 RGB entries) |
| gender | blk+0x55BA bit0 | 0 boy / 1 girl | `FUN_001ceb78`: isMale = `~blk[0x55BA] & 1` | do not edit (PlayerID is copied all over the save, vapecord EditGender) |
| face variant | blk+0x570E bit6 | | -> player+0x94C -> model+0x234 | selects face slot B ("…b.bcres"); set/cleared by player anim 0xA7 (meaning unknown) |

Gender constraints (V for the paths): hair model path depends only on the style number, so **all 34
styles render on either gender** (the salon's per-gender menus are a UI matter, not checked). Face
0..11 is valid for both genders; it picks that gender's face N. Eye colour / hair colour / tan have no
gender dependence.

AcPlayer cache (V, `FUN_0068a80c`/`FUN_0067bc50`): +0x920 equipment (8 items + byte),
+0x942 u8 hair style, +0x944 u32 hair colour, +0x948 u32 eye colour, +0x94C u8 face variant.
PlayerModel (`pl+0x1B4`): +0x1C0 tan level (0..7), +0x1C4 features ptr, +0x200..0x220 equipment,
+0x224 head request `{u8 style; u32 hairCol @+4; u32 eyeCol @+8; Item @+0xC; bool faceB @+0x10;
tan rgb @+0x11}`, flags +0x1C8 (bit1 requested, bit2 built).

### 2.2 How the game applies hair / eye colour (V)
- Shampoodle anim state `FUN_00683be8`: at the cut frame writes player+0x942/+0x944/+0x948 and
  calls `FUN_0067bc50(pl)`; on exit `FUN_00686168` writes the save (style, `FUN_0020ce80` colour,
  `FUN_0020ce74` eye colour). Net-sync anim 0xB9 (`FUN_00677cc0` case 0xB9) writes the same save bytes.
- `FUN_0067bc50(pl)` = `FUN_001d32c8(model, pl+0x920)` (clothes), `FUN_001d2e8c(model, style, hairCol)`,
  `model+0x22C = eyeCol`, `model+0x234 = pl[0x94C]`, `pl[0x173] |= 0x28`.
- `FUN_0068a80c(pl)` = re-read all of that from the save first, then the same copies and
  `pl[0x173] |= 0x28`. Callers: vt+0x80 init, accessory equip `FUN_005c2484`, `FUN_00653df4`, and an
  un-called wrapper `0x5c4300` (get local player, `FUN_0068a80c`, `pl[0x172]|=2`, `pl[0x8C5]|=1`; I: a
  module-imported "refresh look" API).
- Per frame, AcPlayer vt+0x30 `FUN_0068c974`:
  ```c
  if ((pl[0x173] & 0x40) && !(pl[0x173] & 0x80) && !(pl[0x172] & 0x20)) {
      if (pl[0x173] & 0x20) { if (FUN_001d27c0(model, x, 0)) pl[0x173] &= ~0x20; }  // -> FUN_001d05d4
      else FUN_001d27c0(model, x, 1);
  ```
  0x173 bit6 is set by the init (`FUN_00813d2c(pl+0x171, 0x16, 1)`); bit7 = off-screen cull
  (`FUN_00762074`). So the local player on screen is always eligible.
- `FUN_001d05d4(model)` (returns 1 when every part is done): builds a request per bank part and
  reloads only parts whose request changed (`FUN_007c8bdc`/`FUN_00724e98` compare style, hair colour,
  eye colour, face-B bool, item, tan rgb). Loads go into the *inactive* buffer (`part[0x24]&1`), the
  swap happens when ready. Then `FUN_001d0098` re-applies skin/hair/eye material colours (head,
  top, bottoms, socks — some read the colours straight from the save features pointer).
  The hair model path builder is `FUN_0027190c` (hat category 0x29 -> `…b.bcres`, 0x2C/0x2D
  `bald_ear`, 0x2E/0x2F `bald`), so hats keep working.

### 2.3 Tan (V)
`FUN_00712c48` has one caller (`FUN_001cef5c`, the one-time build); the daily tan (`FUN_0020c03c`)
changes only the save. Nothing stock re-applies tan live. But `model+0x1C0` is plain data read by
`FUN_001d05d4` (`FUN_0020ce2c(rgb, model[0x1C0])`) and `FUN_001d0098`; tan rgb is part of the head,
top, bottom and sock requests, so after writing it, the `0x28` refresh reloads/retints all of them.

### 2.4 Recipe: hair style / hair colour / eye colour / tan (V, as vapecord does it)
```c
#define look_reload   FN(0x68a80c, void, void *)    /* (AcPlayer*) save -> cache -> model, |= 0x28 */
#define tan_level     FN(0x712c48, u32, void *)     /* (blk+4) -> 0..7 */
#define PL_LOOKFLAGS  0x173                         /* bit 0x20: model refresh pending */

static int look_busy(u8 *pl) { return pl[PL_LOOKFLAGS] & 0x20; }
/* what: 0 style, 1 hair colour, 2 face, 3 eye colour, 4 tan */
static int look_set(u8 *pl, int what, int v) {
    static const u8 lim[5] = { 0x22, 0x10, 0x0C, 0x06, 0x10 };
    u8 *blk = save_selected();
    if (!blk || !save_block_ok(blk + 0x55A6) || v < 0 || v >= lim[what] || look_busy(pl)) return 0;
    blk[4 + what] = (u8)v;
    if (what == 2) return 2;                         /* face: needs section 2.5/2.6 */
    U32(pl + 0x1B4 + 0x1C0) = tan_level(blk + 4);    /* harmless when tan did not change */
    look_reload(pl);
    return 1;
}
```
Requirements: call from the local-player tick (after `player_exec_stock`), player idle
(`pl[PL_STATE] == 6`, message closed). Do not issue the next change while `pl[0x173] & 0x20`
(the stock code would restart a pending load; let it finish). Async: a few frames of RomFS reads;
no resource ownership to manage. Avoid while swimming / in costumes: `FUN_0068a80c` re-copies the
equipment from the save, which would drop a temporary outfit (I). Do not call `FUN_001d05d4`
yourself (vapecord does; it is redundant once bit 0x20 is set).

### 2.5 Recipe: face, robust — room reload (V for the call, vapecord's ReloadRoom translated)
```c
#define scene_obj    FN(0x308340, void *, void)
#define room_id      FN(0x2f74c8, int, void)
#define room_reload  FN(0x5b5b78, int, void *, int, float *, s16 *, int, int, int, int, int)
static int reload_here(u8 *pl) {
    float pos[3] = { *(float *)(pl + 0x14), *(float *)(pl + 0x18), *(float *)(pl + 0x1C) };
    s16 rot[3] = { 0, *(s16 *)(pl + 0x2E), 0 };
    return room_reload(scene_obj(), room_id(), pos, rot, 6, 0, 0, 1, 1);  /* 0 = refused */
}
```
`FUN_005b5b78` copies pos/rot into the scene object at once (stack args are fine), refuses when a
room change is already pending (`*(u8*)(DAT_005b5c10+3) < 0xA5`), and goes through
`FUN_005b4d7c` -> `FUN_00606a24` (stock fade-out / re-enter). The new AcPlayer builds its model
from the save (`FUN_001cef5c` reads face, tan, everything). The 0x975BEE "u0Data" vapecord passes
is just three zero s16 (checked). Cost: a fade and the room re-entry (villagers re-placed etc.).
This is also the universal fallback for everything else.

### 2.6 Recipe: face in place — experimental A/B ping-pong (I, needs a live test)
Facts (V): face slots live in bank `B0 = FUN_001c4384()` (= `*(0x950368)+0x18`) at
`B0+0x9C`; model+0x14C/+0x150 = slot A (bank ptr, index), +0x154/+0x158 = slot B; slot =
`B0+0x9C+0xC+idx*0x11C`. `FUN_00270ce0(slot)` releases its file (`FUN_002f73b8(slot+0x14)`, used by
the model release `FUN_001d2bb8`). `FUN_00270ce8(slot, blk+4, isMale, variantB)` loads
`face_tex/{boy|girl}NN{a|b}` and returns 1 when loaded (early 1 if already loaded; poll every frame
like the stock builder does). The head attach `FUN_00271438` binds **slot A if request+0x10 == 0,
else slot B** (falls back to the other if null) via `FUN_00317a88(head, …, slot+0x14, 1)`. Slot B
exists only if `model[0x154] == B0+0x9C` (allocated when `(pl[0x1B0]&2)==0` or the face-B save bit).
Releasing a slot the *drawn* head buffer still references would leave dangling texture refs, so
always re-bind the head to the other slot first:
```c
#define face_release FN(0x270ce0, void, void *)
#define face_load    FN(0x270ce8, int, void *, void *, int, int)
#define look_apply   FN(0x67bc50, void, void *)     /* cache -> model, |= 0x28 (no save read) */
static u8 *face_slot(u8 *model, int off) {          /* off 0x14C (A) or 0x154 (B) */
    u8 *b0 = FN(0x1c4384, u8 *, void)(), *bank = b0 + 0x9C;
    u32 i = U32(model + off + 4);
    return (U32(model + off) == (u32)bank && i < U32(b0 + 0xA0)) ? bank + 0xC + i * 0x11C : 0;
}
/* step machine, one step per tick, player idle (optionally player_stop(0x8b) around it) */
case F_START:  A = face_slot(m,0x14C); B = face_slot(m,0x154);
               if (!A || !B) { reload_here(pl); done; }
               orig = pl[0x94C]; cur = orig ? B : A; stage = orig ? A : B;
               face_release(stage); st = F_STAGE; break;
case F_STAGE:  if (face_load(stage, blk+4, male, orig)) {          /* new face, shown variant */
                   pl[0x94C] = !orig; look_apply(pl); st = F_WAIT1; } break;
case F_WAIT1:  if (!(pl[0x173] & 0x20)) { face_release(cur); st = F_CUR; } break;  /* head now on stage */
case F_CUR:    if (face_load(cur, blk+4, male, cur == B)) {
                   pl[0x94C] = orig; look_apply(pl); st = F_WAIT2; } break;
case F_WAIT2:  if (!(pl[0x173] & 0x20)) { face_release(stage); st = F_FIX; } break;
case F_FIX:    if (face_load(stage, blk+4, male, stage == B)) st = F_DONE; break;  /* restore its variant */
```
Untested points: (1) releasing a head buffer's file after the head swapped away from it (the
inactive buffer still references it until its next reload) — expected harmless; (2) a stock
`FUN_0068a80c` call during the sequence resets `pl[0x94C]` from the save; (3) the blink animation
(`FUN_0031dff8`, per head buffer) also references the face file. If any of this misbehaves, use 2.5.

### 2.7 Other paths checked
Clothes: `FUN_0067acf8` (equip) and accessory `FUN_005c2484` use the same `0x28` refresh. No separate
"wet hair" path found. Bed head = styles 0x10/0x21 (`_msd` models) (I). AcPlayer model request is vt+0x7C
`FUN_001170a0` -> `FUN_001cebc0` (only during creation); release `FUN_001d2bb8` is used by doll NPCs.

## 3. Town music off

### 3.1 BGM manager (V)
- `SoundMgr` singleton `*(u32*)0x94D080` (every BGM API loads this literal). `SoundBgmMgr`
  (vtable 0x8EBCAC, ctor `FUN_00127fc8`) is embedded at **SoundMgr+0x754** (callers use
  `*DAT + 0x754`, e.g. `FUN_005832c0`, `FUN_00583858`, `FUN_0058cf04`).
- Fields (offsets from SoundBgmMgr): +0x0C mode (set from the sound id by `FUN_001d5c48`), +0x10 main
  BGM sound (nw BasicSound*), +0x14 play state, +0x18 current id, +0x34 jingle sound, +0x50 second
  sound (mode 3 crossfade), +0x68 mode-2 fader, **+0xF4 ducking fader** `{+4 cur @0xF8, +8 target
  @0xFC, +0xC step @0x100, +0x10 frames @0x104}`, **+0x108** "restore" countdown.
- Per-frame update = vt+0x1C `FUN_001d7828` -> `FUN_001d5e80`:
  ```
  0x1d5e90  add r0,r4,#0xf4 ; bl 0x1b0504          ; fader step
  0x1d5e98  ldr r0,[r4,#0x108] ; if >0 and --==0: FUN_001b0544(fader, 1.0, 30)   ; fade back
  0x1d5ec4  ldr r0,[r4,#0x10] ; vldrne s0,[r4,#0xf8] ; movne r1,#0 ; blne 0x4c5110 ; SetVolume(snd, 0 frames, s0)
  ```
  `FUN_004c5110(snd, frames, float vol)` stores into the sound's volume MoveValue (snd+0xB8).
- Stock duck API `FUN_001d7070(bgm, on)`: on -> fader to 0.0 in 2 frames (`vldr s0,=0.0; r1=2`);
  off -> +0x108 = 30 (fade back after 30 frames). Used around jingles (`FUN_0058cf04`, `FUN_006b34c4`).
  Room entry `FUN_00583858` -> `FUN_001d68c8` sets the fader to 1.0 immediately.
- Start BGM `FUN_00582de4(id)`: modes 0/1 (default, incl. ids 0x100003F..0x100006E) play into +0x10
  through the default path 0x1d656c (`add r1,r4,#0x10; bl 0x6b1da4`). The three 24-id ranges the
  manager special-cases (0x100000F..0x1000026 and 0x100003F..0x100006E = 72 = 24 h x 3 weathers)
  are the hourly tunes (I). Mode 2 (ids 0x1000075..0x1000091, 3 weather variants each) overrides the
  volume a second time with fader +0x68 (0x1d6eb0..0x1d6ed8) — the +0xF4 mute does not reach it.

### 3.2 Recipe A (no patch, per-frame tick) — recommended for the town
```c
#define SOUND_MGR 0x94D080
#define DBG_NO_BGM (1u << 2)
static void bgm_tick(void) {
    u8 *sm = (u8 *)U32(SOUND_MGR);
    if (!sm) return;
    u8 *bgm = sm + 0x754;
    if (vins.flags & DBG_NO_BGM) {
        U32(bgm + 0xF8) = 0; U32(bgm + 0xFC) = 0;          /* fader cur = target = 0.0f */
        U32(bgm + 0x104) = 0xFFFFFFFF; U32(bgm + 0x108) = 0;  /* no fade running, no pending restore */
        vins.bgm_muted = 1;
    } else if (vins.bgm_muted) {
        vins.bgm_muted = 0;
        U32(bgm + 0x108) = 1;          /* next update: stock FUN_001b0544(fader, 1.0, 30) fade-in */
    }
}
/* in hook_player_exec, every frame (not only in the village): bgm_tick(); */
```
Ordering: our tick (AcPlayer execute) and the BGM update are both per frame; if the game re-raises the
fader (room entry, jingle end) the worst case is one frame at a small/target volume before the next tick
zeroes it again (I: inaudible). Jingles (+0x34), K.K./room music in other modes, SFX and ambience are
unaffected.

### 3.3 Recipe B (ordering-proof, all modes using +0x10) — needs one vtable-word patch
Replace the SoundBgmMgr vtable word **0x8EBCC8** (vt+0x1C = 0x1d7828) with a blob JT slot:
```c
void c_bgm_calc(u8 *bgm) {
    FN(0x1d7828, void, void *)(bgm);                         /* stock update first */
    if ((vins.flags & DBG_NO_BGM) && U32(bgm + 0x10))
        FN(0x4c5110, void, void *, int, float)((void *)U32(bgm + 0x10), 0, 0.0f);   /* s0 = 0.0 */
}
```
(hard-float ABI: r0 sound, r1 frames, s0 volume — matches 0x1d5ec4.) Unmute needs nothing: the stock
update re-sets the volume from its faders every frame (mode 0/1/2).

## 4. Open questions / live checks
| # | check | how |
|---|---|---|
| 1 | Town BGM mode | in town read `bgm=*(0x94D080)+0x754`: u8 +0x0C (expect 0/1), u32 +0x10 != 0, u32 +0x18 (expect 0x100000F..26 or 0x100003F..6E), f32 +0xF8 = 1.0 |
| 2 | Recipe A ordering | mute, listen for blips at hour change / after a fish-catch jingle |
| 3 | Look refresh | change hair style: `pl[0x173]` bit 0x20 set then cleared within ~1 s; no flicker |
| 4 | Tan | set tan 15 then 0: skin changes on face, arms, legs |
| 5 | Face B slot present? | `U32(pl+0x1B4+0x154) == *(0x950368)+0x18+0x9C` decides 2.6 vs 2.5 |
| 6 | Face ping-pong | run 2.6; watch for garbage textures or a crash on the swap frames |
| 7 | Room reload in town | `reload_here` from the debug menu: lands on the same spot, model rebuilt |
