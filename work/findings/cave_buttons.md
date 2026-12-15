# cave_buttons: hiding the house light switch + secret-storage button in the cave (research, 2026-11-06, read-only)

## 1. What draws them (verified in disassembly)
- One process, **BsMenuRoomLightSwitch** (vtable 0x8f501c, profile 0x252, size 0xad0, instance ptr `*(0x950020)`,
  null when absent). Spawned by **BsMenuRoomMgr** (profile 0x261, `*(0x950028)`, create 0x225070) when room-UI kind
  `*(u8*)0x94fd1a == 1` (the kind is set in BsMenuMgr 0x6d2ae0: room flag 8 needed (0x6d2b4c), then 0x4000 -> 2,
  0x20000000 -> 3, else 1). Archive `Layout/room/room.arc`; layouts:
  - `rom_lgt.bclyt` (main, this+0x38, priority 0x87): N_swich_00 = light switch (yellow plate + leaf, hit boxes
    B_btnT_00/B_btnB_00), N_angl_00, N_btn_pos_00 / N_btn_pos_01 = mount points.
  - button 0 = `rom_strg.bclyt` (garage-door picture my_rom_strg_00) = **secret storage**, root pane +0x5d8,
    reparented under N_btn_pos_00 (+0x47c).
  - button 1 = `rom_chip.bclyt` (grid + furniture "chip" + arrows; likely the WA top-down arrange button, inferred),
    root pane +0x8f0, under N_btn_pos_01 (+0x480).
  Both sub-layouts are children of the main layout, so ONE draw registration covers all three.
- Create 0x32772c (vtable +0xc) -> layout build 0x326360 -> "In" state enter **0x327308**, which decides:
  - r5 "switch room" = `FUN_005b6a10(room)` (own house) && `FUN_006a5e34()` (map) && `FUN_00317148(map,0,0)` &&
    `*(u16*)that != 0x109` -> N_swich_00 visible AND N_btn_pos_00 visible (0x327430..0x327454).
  - r7 = (`FUN_005b6a10` || `FUN_005b4018`) && map -> N_btn_pos_01 visible (0x327504..0x327518).
  - **`this+0xabc = r5 | r7`** (0x32751c/0x327520) = master "room UI active" flag.
  - FUN_00326550 (called first, 0x327314): `p = FUN_002fb94c()`; garage root pane visible = bit7 of `p+0x5727`
    (secret storage unlocked, inferred from the picture), and `this+0x7a1 = !that`; chip root pane visible =
    bit3 of `p+0x572c`. Also picks the "G_kind_00" layout frame (positions).
- Per frame, both gated on **this+0xabc** (verified):
  - draw 0x3276fc: `ldrb r0,[r0,#0xabc]` at 0x327704 -> 0 = layout not registered (invisible).
  - execute 0x327814: `ldrb r0,[r2,#0xbc]` (this+0xabc) at 0x32784c, `beq 0x32798c` skips the button objects AND
    the state function (Neutral 0x326770 = all tap handling) -> 0 = untouchable.
  `+0xabc == 0` is the stock path for a kind-1 room that is not the player's own (e.g. a housemate's house in the
  same town: both own-house tests fail) (inferred; same code path, not tested).

## 2. Hook (recommended: one word in the In-state enter)
0x32751c `e1850007 orr r0, r5, r7` -> `bl thunk`. 0x327520 `e5c40abc strb r0,[r4,#0xabc]` stays. The `beq` at
0x327524 (`0a000018`) uses flags from `cmp r5,#0` at 0x327508, so the thunk must set them again:
```
thunk: orr   r0, r5, r7
       push  {r0-r3, r12, lr}
       bl    cave_active          @ 1 while in the cave room
       cmp   r0, #0
       pop   {r0-r3, r12, lr}
       movne r0, #0               @ +0xabc = 0: not drawn, no input, no state machine
       movne r5, #0               @ also skip the switch-animation block (0x327528..)
       cmp   r5, #0               @ flags for the beq at 0x327524
       bx    lr
```
Alternative with no flag handling (3 sites): redirect the own-house calls in 0x327308 to a wrapper that returns 0
in the cave: 0x3273e0 `eb0a3d8a bl 0x5b6a10`, 0x327464 `eb0a3d69 bl 0x5b6a10`, 0x327480 `eb0a32e4 bl 0x5b4018`
(each followed by `cmp r0,#0`). Result: r5 = r7 = 0, +0xabc = 0, same as a housemate's house.
Not recommended: changing FUN_005b6a10 / FUN_005b4018 / room flag 8 globally (used by furniture, wardrobe, etc.).
Pane-only route (clear `pane+0xb7` bit 0 of +0x478/+0x47c/+0x480) hides them but the hit tests in Neutral still
run; use +0xabc instead.

## 3. When it is decided
Once per spawn, in create (In-state enter). Spawns happen at room entry and each time the bottom-screen menus
return to idle: opening a menu calls 0x2252ec (state -> Out, enter 0x327610); Out exec 0x3275a0 deletes the process
(0x327994 clears `*(0x950020)`, sets RoomMgr+0x44); BsMenuMgr 0x6d2ae0 then spawns a new BsMenuRoomMgr.
With +0xabc = 0 the Out exec never runs (gated), so the process stays (hidden) until the scene changes; no respawn.
Live toggle without the patch: blob tick `inst = *(u8**)0x950020; if (inst) inst[0xabc] = 0;` hides it from the
next draw (keep the old value to restore; restoring lets a pending Out run and the normal respawn resume). Risk:
one frame visible on spawn if the tick runs after the first draw; the 0x32751c hook avoids that.

Confidence: process/layout/pane mapping, conditions and gates verified in disassembly (code.bin + room.arc).
"Housemate house = stock abc 0 path" and the meaning of p+0x5727 bit7 / p+0x572c bit3 are inferred. Untested.
