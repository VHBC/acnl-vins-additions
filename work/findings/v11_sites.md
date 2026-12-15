# v11_sites — patch-site verification from raw disassembly

All disassembly below is from `work/code.bin` via `tools/xr.py` (ARM) or capstone in Thumb mode,
unless a module dump is named. "Verified" = read in raw disassembly. Decompiler output was used
only to navigate. Nothing was run; no live test.

---------------------------------------------------------------------------------------------

## 1. Leaf suppression — `bl 0x2f74e0` at 0x59dbe4 in `FUN_0059dab8`  — GO

`FUN_0059dab8(fgProc r0, x r1, y r2, layerFlag r3)` = build the static ground object of ONE tile.
Only caller: `FUN_0059a420` (4 `bl`s: 0x59a4a8/4c8/548/604), the per-frame "build tiles whose
built-bit is clear" loop.

```
0x59dab8: push {r4-r8,sb,sl,fp,lr} ; sub sp,#0x2c
0x59dac0: mov r7,r0 (proc)   0x59dac8: mov r4,r3 (layer flag)   0x59dacc: ldr r6,=0x94ee4c
0x59dad0: mov sb,r1 (x)      0x59dad4: mov sl,r2 (y)            r8 = proc+0x3b08
0x59dadc: ldrb r0,[r6,#3] ; cmp r0,#0 ; beq 0x59db14          ; outdoor byte
0x59dae8: bl 0x753c94(r8) ; bne 0x59db14
0x59daf8: bl 0x594c54(proc+0x3560, x, y) ; beq 0x59debc        ; (returns r0=0)
0x59db18: bl 0x6a5e34            ; current map
0x59db20: add r0,sp,#0x14 ; bl 0x2fc20c   ; init local Item copy (NOT yet filled)
0x59db28: r3 = (r4!=0) ; r2=sl ; r1=sb ; r0=map
0x59db40: bl 0x2feb00            ; -> pointer INTO THE MAP (tile slot), or 0
0x59db44: movs r5,r0             ; r5 = Item* = the live map tile  <-- what r5 is at 0x59dbe4
0x59db50: str (proc+0x35c4),[sp,#0x1c]    ; "tile built" bitmap object
0x59db54: beq 0x59db70
0x59db58: mov r0,r5 ; bl 0x2fccc4 ; beq 0x59db84 ; b 0x59dc54   ; (id&0x7fff)<=0xfd -> normal build
0x59db84: mov r0,r5 ; bl 0x2fcb10 ; beq 0x59dc40                ; (id&0x7fff) in 0x2000..0x372a ?
0x59db98: ldrb r0,[r6,#2] ; cmp r0,#0 ; beq 0x59dbd4            ; indoor byte
0x59dba4: mov r0,r5 ; bl 0x30b654 ; beq 0x59dbd4
0x59dbb8: bl 0x2f74c8 ; bl 0x5b4678 ; beq 0x59dc24              ; room flag 0x10000
0x59dbd8: bl 0x2f74c8
0x59dbdc: mov r1,r0
0x59dbe0: mov r0,#0x10000000
0x59dbe4: bl 0x2f74e0            <== SITE   (r0 = 0x10000000, r1 = room id)
0x59dbe8: cmp r0,#0 ; nop ; beq 0x59dc54      ; not campground -> normal build
0x59dbf4: mov r0,r5 ; bl 0x30b654 ; cmp r0,#0 ; nop ; beq 0x59dc54
0x59dc08: ldr r0,[sp,#0x1c] ; mov r2,sl ; mov r1,sb ; bl 0x5a2624
0x59dc20: b 0x59deb0 -> mov r0,#0 ; add sp,#0x2c ; pop {r4-r8,sb,sl,fp,pc}
...
0x59dc54: mov r1,r5 ; add r0,sp,#0x14 ; bl 0x2fc8e8   ; only HERE is the item copied to the stack
```

Facts
- **r5 at 0x59dbe4 = pointer to the map tile itself** (return of `FUN_002feb00(map,x,y,layer)`), not a
  copy. `ldrh [r5]` = full u16 ID *including bit 15*; `ldrh [r5,#2]` = flags. The stack copy at
  sp+0x14 is not filled until 0x59dc5c.
- Live across the call: r4 (layer flag), r5 (Item*), r6 (0x94ee4c), r7 (proc), r8, sb (x), sl (y),
  [sp,#0x1c]. All callee-saved, so a cave only has to preserve r4-r11 as usual; r0-r3, ip are dead
  after the call except r0 = result (only `cmp r0,#0`). The cave may freely read r5.
- A marked furniture ID reaches the site: `FUN_002fccc4` and `FUN_002fcb10` both `bic #0x8000` first
  (0x2fccc8, 0x2fcb18); furniture 0x29df..0x30cb is inside 0x2000..0x372a.
- `FUN_0030b654` masks bit 15: `0x30b658 bl 0x5361a8` -> `0x5361ac bl 0x768da0`, and
  `0x768da8: bic r0,r0,#0x8000` then `id-0x2000 < 0x172b ? id-0x2000 : -1`; 0x5361a8 returns
  `*(0xa1838c+4) + idx*0x1e` (item record); `0x7486dc: ldrb r0,[r0,#0x11]` -> 1 if kind in 1..0x55.
  So for a marked furniture ID it returns 1. (No room test inside; patch F's hook is only the one
  call site 0x68ffa8.)
- `FUN_005a2624(bitmap, x, y)` does NOT remove anything: it SETS bit (x + y*0x70) in the
  0x70 x 0x60 bitmap at proc+0x35c4 (+4) = "this tile has been built". The very same call is made
  after a normal object build (0x59ddec). So the campground path = "mark tile built, create no
  object, return 0". Existing objects for the tile are not touched by this function at all.
- Bytes at 0x94ee4c: written once per fgobj proc start in `FUN_0059d554`:
  `0x59d574 mov r0,#8 ; bl 0x2f74e0 ; 0x59d57c strb r0,[r4,#2]` and
  `0x59d588 mov r0,#4 ; bl 0x2f74e0 ; 0x59d590 strb r0,[r4,#3]`. **Town: +2 = 0, +3 = 1.**
  (No other `strb ..,#2/#3` on that base in any function that loads the literal.) Hence in town
  the earlier branch (0x59db98) is skipped and control always arrives at 0x59dbd8. That earlier
  branch is the indoor rule: furniture item in a room WITHOUT flag 0x10000 -> no ground object
  (`0x59dc24`: if layerFlag==0 set built-bit; return 0).
- Return value 0 is what the normal path returns too; in the outdoor loop of `FUN_0059a420` the
  result is ignored.
- 0x7FFC fillers never get an object anyway: `FUN_002fcb10` false -> 0x59dc40 `FUN_00768174`
  ((id&0x6000)==0x4000) false -> 0x59dc90 -> 0x59dc08 (set bit, return).

Does skipping the object break drop animation / pickup?
- Drop animation: NOT built here. Drop events (`FUN_00597790` cases 8/9/0xe/0xf -> `FUN_005a1c8c`)
  create the falling object with `FUN_0059ac94` (-> `FUN_00593b6c`, 0x170-byte pool of 0x14) and
  then set the built-bit themselves (`FUN_005a2624` at 0x59aff8). That path never passes through
  0x59dab8, so the drop animation is unchanged — and equally **the cave does not suppress the
  object created by the drop itself**; only the frame hook's `FUN_0059e65c(x,y,1)` (delete tile
  objects incl. moving list proc+0x3598, clear built-bit) followed by the rebuild through 0x59dab8
  is what the cave then suppresses. Keep that call in the frame hook.
- Pickup: `FUN_00660a4c` -> `FUN_00596958(x,y)` reads only the map tile and files an event
  (`FUN_0059f194`); no lookup of the tile's static object is on that path (no reference to the
  object lists proc+0x35a4/0x3598 in 0x596958 / 0x59f194 / 0x5a0ef8). The later map write does
  `FUN_0059e65c(x,y,0)` which tolerates a tile without objects (`FUN_005a2670` just walks the
  list). Confidence medium-high (pickup animation code in player state 0x3c not read).
- After pickup patch L writes the clean item to the tile directly; the built-bit is still set and no
  object exists, but the pickup event empties the tile and refreshes it, so nothing is left behind.
  If the pickup is REFUSED (pockets full) the tile holds an unmarked furniture item with built-bit
  set and no leaf object until the next refresh/reload (invisible item) — same class of edge as the
  already-known "refused pickup" case; a `FUN_0059e65c(x,y,0)` after the raw write in L would fix.

Cave contract: entry r0 = 0x10000000, r1 = room, r5 = Item*; return nonzero when
`orig(r0,r1) != 0 || (flag 0x20 set for room && ([r5] & 0x8000))`. The following
`bl 0x30b654` then still requires a real furniture kind. **GO.**
(The frame-hook sweep's "tile differs -> FUN_0059e65c" half is still needed for stale objects;
the "shrink" half becomes dead once this works.)

---------------------------------------------------------------------------------------------

## 2. `FUN_004e6f74` 0x4e7118 `beq 0x4e71ec` -> `beq 0x4e7138`  — GO

Prototype (from the prologue: `push {r0-r3,r4-r8,sb,sl,fp,lr}` = 0x34 bytes, `sub sp,#0x24`):
`FUN_004e6f74(room r0, x r1, y r2, layer r3, a5 [sp+0x58], Item* a6 [sp+0x5c], alsoLayer1 a7 [sp+0x60],
sendPacket a8 [sp+0x64])`. Saved room = [sp,#0x24]. r7 = x, r8 = y, r6 = layer, r5 = packed
{type = FUN_00305570(item) (0..4), rot<<8}, r4 = footprint index, fp = 0x9529fc (footprint tables:
type 0 = 1 tile, 1 = 2, 2 = 4, 3 = 6, 4 = 9 tiles; verified from the table data),
[sp,#0x18] = map, sb/sl = current footprint tile x/y.

```
0x4e7098: ldr r1,=0x95bfdc            ; the "empty" item constant
0x4e70a0: mov r2,sb ; str r6,[sp] ; add sl,r0,r8 ; ldr r0,[sp,#0x18] ; mov r3,sl
0x4e70b4: bl  0x2fc994                ; raw set(map, &empty, x, y, layer)
0x4e70b8: cmp r0,#0 ; nop ; beq 0x4e71ec      ; layer-0 write failed -> leave
0x4e70c4: ldr r0,[sp,#0x24]           ; room
0x4e70c8: ldr r3,[sp,#0x58]           ; a5
0x4e70cc: mov r2,r6                   ; layer
0x4e70d0: str r0,[sp]
0x4e70d4: mov r1,sl
0x4e70d8: mov r0,sb
0x4e70dc: bl  0x319aa4                ; on/off bitmap bit (x,y,layer,a5,room) - NULL bitmap is skipped
0x4e70e0: ldr r0,[sp,#0x60]           ; a7 "also clear layer 1"
0x4e70e4: cmp r0,#0
0x4e70e8: beq 0x4e7148                ; a7 == 0 -> next tile (NO FUN_0059e65c at all on this path)
0x4e70ec: cmp r6,#0
0x4e70f0: bne 0x4e7148
0x4e70f4: mov r0,#1
0x4e70f8: str r0,[sp]                 ; layer 1
0x4e70fc: ldr r1,=0x95bfdc
0x4e7100: ldr r0,[sp,#0x18]
0x4e7104: mov r3,sl
0x4e7108: mov r2,sb
0x4e710c: bl  0x2fc994                ; raw set(map, &empty, x, y, 1)
0x4e7110: cmp r0,#0
0x4e7114: nop
0x4e7118: beq 0x4e71ec                <== SITE (0A000033). New: beq 0x4e7138 = 0A000006
0x4e711c: ldr r0,[sp,#0x24]
0x4e7120: ldr r3,[sp,#0x58]
0x4e7124: mov r2,#1
0x4e7128: str r0,[sp]
0x4e712c: mov r1,sl
0x4e7130: mov r0,sb
0x4e7134: bl  0x319aa4                ; bitmap bit for layer 1
0x4e7138: mov r2,#1                   <== new target: self-contained argument set-up
0x4e713c: mov r1,sl
0x4e7140: mov r0,sb
0x4e7144: bl  0x59e65c                ; refresh tile (x, y, 1)
0x4e7148: and r0,r5,#0xff
0x4e714c: cmp r0,#5
0x4e7150: ldrlo r0,[fp,r0,lsl #2]
0x4e7154: add r4,r4,#1
0x4e7158: ldrblo r0,[r0,#0x10]
0x4e715c: movhs r0,#0
0x4e7160: cmp r0,r4
0x4e7164: bhi 0x4e7034                ; next footprint tile
0x4e7168: ldr r0,[sp,#0x64] ; cmp r0,#0 ; beq 0x4e71ec        ; a8
0x4e7174: bl 0x300904 ; cmp r0,#0 ; nop ; beq 0x4e71ec        ; *(s8*)(*(0x95362c)+0x132ad)
0x4e7184 .. 0x4e71e8: build 6-byte record, mov r1,#4 ; mov r0,#0x50 ; bl 0x6249b0   ; net packet
0x4e71ec: add r0,sp,#0x10
0x4e71f0: mov r0,r0
0x4e71f4: add sp,sp,#0x34
0x4e71f8: pop {r4-r8,sb,sl,fp,pc}
```

Facts
- The target 0x4e7138 needs only sb/sl (callee-saved, still valid) — the skipped block
  0x4e711c-0x4e7134 only sets up and makes the layer-1 bitmap call (which would be for a layer that
  does not exist). r4/r5/r6/fp/[sp,#0x18] are untouched, so the footprint loop continues correctly.
- Return value: none (r0 = sp+0x10 junk at exit; both callers — 0x576c1c in `FUN_00576b10` and
  0x4e6c5c in the packet receiver `FUN_004e6c00` — ignore it).
- Why layer 1 fails in town: `FUN_002fc994` -> `0x57bce0` -> `FUN_00752820(acre,lx,ly,layer)` returns
  0 when `*(acre + 4 + layer*4) == 0` (town acres have no layer 1), so 0x57bce0 returns 0.
  (0x57bce0 also returns 0 when any of `FUN_00607474/607bdc/6074b4/6077c0(0..3)` is nonzero — a
  global "map writes blocked" state; in that case layer 0 fails first and 0x4e70c0 leaves.)
- a7 == 1 comes from exactly one place: `0x576060: mov r2,#1 ; mov r1,r2 ; bl 0x576b10` in the move
  commit `FUN_00575fc4`. The other five callers of `FUN_00576b10` pass r2 = 0 (0x56fbb8, 0x571134,
  0x571158, 0x576520; 0x57138c passes r1=1,r2=0), incl. patch L. So the patch only changes the
  push/pull commit: per vacated tile it now (a) runs `FUN_0059e65c(x,y,1)` — exactly the missing
  refresh — (b) continues with the remaining footprint tiles inside the same call instead of
  relying on `FUN_00576b10`'s per-tile iterations (those then find 0x7FFE and skip: harmless),
  (c) reaches the packet tail with a8 = 1.
- Packet tail: guarded by `FUN_00300904()` (signed byte at `*(0x95362c)+0x132ad`, i.e. a session
  flag; not resolvable statically, expected 0 offline). Online in a town it would send record 0x50
  with x&0xF / y&0xF (4-bit coordinates, indoor format) — the receiver `FUN_004e6c00` would clear
  the wrong tile. Not new in kind: the a7 = 0 caller at 0x57138c (r1 = 1) already reaches this tail
  in town today. Multiplayer is unsupported either way.

**GO** — one word at 0x4e7118: `0x0A000033` -> `0x0A000006`.

---------------------------------------------------------------------------------------------

## 3. Lamp/TV on-off chain — sites 0x4e8378, 0x4e8474, 0x4e8d98 (+ 0x4e7e98, + 0x4e8cd4)  — GO

All five are the identical sequence (raw):
```
bl 0x2f74c8 ; mov r1,r0 ; mov r0,#8 ; bl 0x2f74e0 ; cmp r0,#0 ; beq <return 0>
```
| site | function | failure target | who calls the function |
|---|---|---|---|
| 0x4e8378 | `FUN_004e8344(actor, state, a, b, f,f,f)` | 0x4e842c (ret 0) | ModuleFtr thunk 0xb99420 (lamps etc.: `(actor,0/1,-1,-1,0,0,1)`), static 0x4e8a78/ac4/aec, 0x4e9120/916c |
| 0x4e8474 | `FUN_004e843c(x, y, layer, ...)` | 0x4e8624 (ret 0) | only 0x4e841c (from 4e8344) |
| 0x4e8d98 | `FUN_004e8d5c(x, y, layer, state, ...)` | 0x4e8ec4 (ret r0=0) | 0x4e8564, 0x4e7f08, 0x4e8d3c, 0x17d340/498, 0x17fcdc/fe2c (packet handlers) |
| 0x4e7e98 | `FUN_004e7e38(actor, state, a, b, f)` | 0x4e7f18 (ret 0) | ModuleFtr thunk 0xb99320 (9 call sites, `(actor,0/1/2,-1,-1,1)`), 0x17d450, 0x17fde0 |
| 0x4e8cd4 | `FUN_004e8c98(actor, ...9 args)` | 0x4e8d4c (ret 0) | ModuleFtr thunk 0xb999a0 only (`FUN_00ba6914`) |

r0 = 8 and r1 = room id at every site, same prototype as 0x2f74e0 -> FLAG8OR4 drops in directly
(it preserves r4, clobbers only r0-r3/ip/lr like the original).

**0x4e7e98** is the sibling entry `FUN_004e7e38`: same job as 4e8344 (actor -> anchor tile via
`FUN_0075127c` -> `FUN_004e8d5c`) but without the 4e843c hop; a different set of ModuleFtr
furniture classes uses it (9 call sites vs 8 for 4e8344). **Widen it too**, and **0x4e8cd4**
(`FUN_004e8c98`, third sibling, one ModuleFtr user) for completeness; otherwise those types stay
dead outdoors while lamps work.

Chain for an outdoor town actor (offline)
1. `FUN_004e8344`: `ldrb r0,[r4,#0x7fd]` (interaction state); if not 0/2 -> `vtable[0x98]` directly.
   Else `FUN_0075127c(actor,&x,&y,0,&u16)` -> 0 => return 0.
2. `FUN_0075127c`: mode (+0x5ec) 2/3 -> returns 1 with x=y=-1. Otherwise, if cached anchor
   +0x75c/+0x760 valid -> use it; else footprint from the actor POSITION (`FUN_007500c8` starts
   from +0x14/+0x18/+0x1c and converts with `FUN_003171b4`, i.e. town tiles, not the stale +0x5e8
   tile), then first tile on the current map (`FUN_006a5e34`, layer = +0x7b4 clamped) whose item
   passes `FUN_005361a8` + `FUN_007486dc` (ID masked &0x7fff, so the mark is fine; 0x7FFC fails) ->
   the anchor. Correct for town.
3. `FUN_004e843c(x,y,layer,..)`: `FUN_004e9a28(0x9c7ad4,x,y,layer)`:
   `0x4e9a2c bl 0x7457e8` (-> `FUN_004e960c`, village mapping grid[y-16][x-16], 64x80) ->
   index; `0x4e9a34..40` a flag-8 test whose result is DISCARDED; then
   `0x4e9a54 bl 0x5b42fc ; cmp r0,#0x30 ; bhi ->0 ; cmp r4,r0 ; ldrlo r0,[0x9c7a14 + idx*4]`.
   Works in town for any budget: `FUN_005b42fc` clamps table 0x889308[room] to 0x30, so the
   `bhi` never fires (slots beyond 48 simply do not exist).
   Then `bl 0x30b6c4` / `bl 0x300904` pick the network branch: only when
   `FUN_0030b6c4()==0 && FUN_00300904()!=0` does it build packet 0x51 (x&0xF, y&0xF — indoor 4-bit
   coords, wrong for town) and return. Offline -> 0x4e8514: `FUN_001656e8(room,x,y,..)` whose first
   test is `if (FUN_00300904()==0) return 1` -> `FUN_004e8d5c`.
4. `FUN_004e8d5c`: gate, `FUN_004e9a28` again, `actor->vtable[0x98](actor, state, a, b)`; then only if
   [sp,#0x58] != 0 and `FUN_00300904()!=0` a packet 0x51. Returns 1. **It does not touch the on/off
   bitmap** (no call to 0x319aa4 / 0x5826e8 / 0x582b1c in 4e8344, 4e843c, 4e8d5c).
   Base `AcFtr::vt[0x98]` = `FUN_00573214`: `actor+0x7a4 = 0; +0x2f8 = a; +0x2fc = b`.
   0x4e8608 `strbeq fp,[r5,#0x7a4]` (busy = 1, network branch only).

On/off bitmap: `FUN_005826e8(room)` returns 0 for the town on every path (room 0 flags 0x26: none of
0x80/0x2000/0x40/0x4000/0x400000; not one of the special rooms; final fallbacks need room-0x81 <= 5).
NULL is handled in both users: `0x319ac0 cmp r0,#0 ; beq 0x319af8` (writer) and `FUN_00582b1c`
(reader returns 0). In addition the reader is not even used for our actors: AcFtr init
`FUN_0056ea04` and `FUN_00570db8` take the initial on/off from the item record
(`!FUN_007485a8(record)`) when mode (+0x5ec) is 1/2/3 — Display spawns mode 1. Consequence:
**on/off state is not persisted outdoors; it resets to the item default on every reload.**

Trigger for a short A-press in state 0x62 (update = Indoor 0xb59354, no room test in it):
`thunk -> FUN_00762e5c(player)`:
```
0x762e64: ldrb r0,[r0,#0x171] ; lsl r0,#0x1a ; lsrs r0,#0x1f ; beq ret     ; player+0x171 bit5
0x762e74: ldr r0,=0x9c8fd4 ; bl 0x4e13d0 ; movs r1,r0 ; beq ret ; b 0x7654a8
```
- player+0x171 bit5 (0x762e64): same bit the state-0x62 update itself branches on (0xb59354 top);
  push/pull already work outdoors, so it is set in town. Not an indoor gate.
- `FUN_004e13d0`: `FUN_004e12b4` -> `FUN_004e1768` (inline room gate, already widened by patch Q at
  0x4e1868) and `FUN_005b42fc` bound; `FUN_00750eb4`/record byte checks; then
  `FUN_00573aac(actor)`: requires `actor+0x7a4 == 0`, and flips `+0x7a3` when `+0x7a5 != 0`
  (`+0x7a5` = 1 for every mode except 2, set in `FUN_0056ea04`). No room test.
- The A-press predicates `FUN_007626c0` / `FUN_0076239c` read player+0x91a/+0x91b bit6 (or
  +0x906/+0x907 in flag-0x10000000 rooms) — town uses the same bytes as indoors.
- **player+0x174 bit0 is NOT tested on this path** (only in the grab-start code already handled by
  patches O/Q). No remaining static-side indoor gate on the trigger.
- The flip is consumed in AcFtr execute `FUN_00575d4c`: `vt[0xbc]` (type handler, ModuleFtr) sees
  +0x7a2 != +0x7a3 and calls 4e8344/4e7e38/4e8c98; if nothing handled it the flip is reverted
  (`0x7a2 = 0x7a3 = ~0x7a3 & 1`). So today outdoors the toggle silently reverts; with the gates
  widened the type's `vt[0x98]` runs.

Residual risks (cannot be settled statically)
- ModuleFtr type handlers themselves test room flags (28 Ftr functions call 0x2f74e0, most with
  mask 0x1000 — e.g. `FUN_00b9b264`, `FUN_00b9abf8`, `FUN_00b9d79c`); town lacks 0x1000, the
  campground has it. They select light/effect variants; not reachable by code.ips.
- Two more flag-8 gates sit in AcFtr set-up, both guarding ModuleIndoor thunks:
  `0x56ee94` (end of `FUN_0056ea04`: `blne 0x14fc14`) and `0x570ff8` (`blne 0x14fc2c` in
  `FUN_00570f10`). Not part of the on/off chain; listed so they are not rediscovered.
- `FUN_004e8ed4` (music-player song change, callers 0x18xxxx / 0x4e1b20 / 0x4e3354) has the
  own-house gate (flags 0x80/0x40/0x2000/0x20000000) before it reaches 4e8344 — stays closed
  in town; leave it.

**GO** for 0x4e8378, 0x4e8474, 0x4e8d98 -> FLAG8OR4; recommend adding 0x4e7e98 and 0x4e8cd4.

---------------------------------------------------------------------------------------------

## 4. Perfect Town — Thumb `blx 0x2fcb9c` in `FUN_002faf8c`  — GO (lr = 0x2fafed)

Thumb disassembly (capstone, Thumb mode, file offset 0x1faf8c):
```
0x2faf8c: f1b5      push {r0,r4,r5,r6,r7,lr}
0x2faf8e..          r6 = 0 ; [sp+4]=[sp+8]=[sp+0xc]=[sp+0x10]=[sp+0x24]=0
0x2fafb8: 03f108ea  blx 0x3fe3cc ; 0x2fafc0: blx 0x3fe3d0 ; mov r7,r0     ; r7 = &acre tile[0]
0x2fafcc: 3846      mov r0,r7
0x2fafce: 01f0a0ed  blx 0x2fcb10          ; (id&0x7fff) in 0x2000..0x372a ?
0x2fafd2: 0028      cmp r0,#0
0x2fafd4: 3846      mov r0,r7
0x2fafd6: 1ad0      beq 0x2fb00e          ; -> environment-object branch
0x2fafd8: 01f0aced  blx 0x2fcb34          ; category = item record byte +0xa (0x9b if no record)
0x2fafdc: 3d28      cmp r0,#0x3d
0x2fafde: 0446      mov r4,r0
0x2fafe0: 07d0      beq 0x2faff2
0x2fafe2: 3a2c      cmp r4,#0x3a
0x2fafe4: 05d0      beq 0x2faff2
0x2fafe6: 3846      mov r0,r7
0x2fafe8: 01f0d8ed  blx 0x2fcb9c          <== 4-byte Thumb BLX at 0x2fafe8
0x2fafec: 0028      cmp r0,#0             <== return address
0x2fafee: 02d0      beq 0x2faff6
0x2faff0: 3ae0      b 0x2fb068            ; buried -> next tile, counted nowhere
0x2faff2: 761c      adds r6,r6,#1         ; category 0x3d/0x3a (trash) counter
0x2faff4: 38e0      b 0x2fb068
0x2faff6: 3c2c cmp r4,#0x3c ; beq 0x2fb068 ; 0x33 ; 0x3e ; 0x3f -> skip
0x2fb006: 0398      ldr r0,[sp,#0xc] ; adds r0,#1 ; str r0,[sp,#0xc]      ; DROPPED-ITEM counter
0x2fb00c: 2ce0      b 0x2fb068
0x2fb00e: blx 0x2fccc4 ((id&0x7fff)<=0xfd) ; beq 0x2fb068  -> else flowers [sp+4], trees [sp+8],
          type 0x12+id 0xcd [sp+0x24], type 9 (weeds) [sp+0x10]
0x2fb068: adds r7,#4 ; adds r5,#1 ; cmp r5,#0x10 ; blo 0x2fafcc ... (16x16 tiles, 5x4 acres)
0x2fb08e: score = 100 ; weeds>10: -(n-10) ; [sp+0xc]>10: -(n-10) ; r6: -3 each ; [sp+0x24]: -10 each
```

Facts
- The call instruction is at **0x2fafe8, 4 bytes** (`01 f0 d8 ed`), so on entry to 0x2fcb9c from
  this site **lr = 0x2fafec | 1 = 0x2fafed** (Thumb bit set; BLX to ARM, r0 = r7 = Item* in the
  map, full u16 ID with bit 15 at [r0]). An ARM cave compares `lr` with the literal 0x2fafed.
- A return address is unique to its call instruction; 0x2fcb9c is entered directly (no veneer), so
  no other caller can present lr = 0x2fafed. (For reference 0x2fcb9c has 21 ARM `bl` callers and 9
  Thumb `blx` callers: 0x104610, 0x10464c, 0x10467a, 0x104690, 0x105aea, 0x105c5c, 0x1152ae,
  0x2fafe8, 0x2ffd46; no pointer references.)
- Result use: nonzero ("buried") -> tile skipped; zero -> counted in [sp+0xc] unless category is
  0x3c/0x33/0x3e/0x3f. With patch V a marked piece reads "not buried", so each displayed piece
  costs a dropped-item point (penalty only above 10 pieces: score -= n-10). Returning nonzero for
  (marked && lr == 0x2fafed) makes the evaluator skip it, exactly like a buried item.
- Other counters in this function for a marked furniture item: none. All furniture IDs
  0x29df..0x30cb have category 5 in `romfs/Item/Param/Item.bin` (record 0x1e, byte +0xa; the only
  0x3a/0x3d "trash" items are 0x228d, 0x2329-0x232b), so they never hit the r6 trash counter; and
  `FUN_002fccc4` is false for them, so not weeds/flowers/trees. The 0x7FFC filler fails both
  `FUN_002fcb10` and `FUN_002fccc4` -> counted nowhere.
- Callers of the evaluator (all Thumb `bl`): 0x103ace, 0x103af2, 0x10443c, 0x114804, 0x114b2c.

**GO.** Note the rotation bits: a marked piece rotated 2/3 has flags bit 15 set; the cave must test
the mark first (as patch V already does) and only then the lr special case.

---------------------------------------------------------------------------------------------

## 5. Lost & Found — `bl 0x6b9924` in `FUN_001b21f4`  — GO (prefer an entry hook on 0x6b9924)

`FUN_006b9924` (leaf, 4 instructions): `ldrh r1,[r0,#2] ; bic r1,r1,#0xc000 ; strh r1,[r0,#2] ; bx lr`
= clear flags bits 14/15 (watered/buried) of the Item at r0.

`FUN_001b21f4(lf r0, slot r1, Item* src r2, u8 r3)`: r6 = lf, r4 = slot, r8 = src, r7 = byte;
`[sp]` = copy of *src (`FUN_002fc934` = copy u16 id + u16 flags).
```
0x1b222c: mov r0,r8 ; bl 0x2fcb34 ; cmp r0,#0x4e ; beq 0x1b2288
0x1b223c: cmp r4,#0x10 ; bhs 0x1b232c (ret 0)
0x1b2244: mov r0,r8 ; bl 0x768174          ; (id & 0x6000) == 0x4000
0x1b224c: add r5,r6,r4 ; add r6,r6,r4,lsl #2   ; r6 = &lf->item[slot]
0x1b2258: beq 0x1b22b8
0x1b225c: mov r1,sp ; mov r0,r6 ; bl 0x2fc8e8   ; slot = copy
0x1b2268: mov r0,r6
0x1b226c: bl 0x6b9924                      <== site 1: r0 = &lf->item[slot]  (Item*, id +0, flags +2)
0x1b2274: strb r7,[r5,#0x40] ... ret 1
0x1b22b8: mov r0,r8 ; bl 0x768cc8 ; beq 0x1b232c (ret 0)
0x1b22cc: mov r1,sp ; add r0,sp,#4 ; bl 0x2fc934     ; second local copy at sp+4
0x1b22d8: add r0,sp,#4 ; bl 0x2fcb34 ; cmp r0,#0x2b ; mov r4,r0
0x1b22ec: add r0,sp,#4
0x1b22f0: beq 0x1b2310
0x1b22f4: bl 0x6b9924                      <== site 2: r0 = sp+4 (local Item copy)
0x1b22f8: cmp r4,#0x27 ; cmpne r4,#0x24 ; beq 0x1b2324 (ret 0) ; cmp r4,#0x3f ; beq 0x1b2354 ; b 0x1b2378
0x1b2310: nop ; bl 0x2fcb9c ; cmp r0,#0 ; beq 0x1b2340 ; -> ret 0 if buried
0x1b2340: add r0,sp,#4
0x1b2344: bl 0x6b9924                      <== site 3: r0 = sp+4 (local Item copy)
0x1b2378: add r1,sp,#4 ; mov r0,r6 ; bl 0x2fc8e8     ; slot = *(sp+4)
0x1b2388: strb r7,[r5,#0x40] ... ret 1
```
- At all three sites r0 is an Item* (u16 id at +0, u16 flags at +2): site 1 the destination slot
  (already written), sites 2/3 the local copy that is stored into the slot at 0x1b2380.
- Site 1 is only reached when `(id & 0x6000) == 0x4000`; a marked furniture ID (0xA9DF..0xB0CB) has
  0x2000 there, so displayed furniture arrives through site 2 (category 5 != 0x2b). Site 3 is the
  category-0x2b path.
- **All callers of 0x6b9924** (ARM b/bl, ARM blx, Thumb bl/blx over the whole text, literal words in
  code.bin and both module dumps): five `bl`s — 0x1b226c, 0x1b22f4, 0x1b2344, plus
  **0x1b21cc** (loop `for i<0x10: FUN_006b9924(base + i*4)` in the function at 0x1b21bc: all 16
  Lost&Found slots) and **0x5ca998** (same 16-slot loop over `save+0x80+0x62162+i*4` at the end of
  a save-fix-up routine). No Thumb callers, no pointers, no module references.
- All five operate on Lost&Found Item slots, so clearing ID bit 15 inside 0x6b9924 is consistent:
  a displayed piece that lands in Lost&Found becomes a plain item (the function already strips
  the facing bits 14/15, which would otherwise read as watered/buried). Empty slots are 0x7FFE
  (bit 15 clear) — unaffected. Only the shop-list code (0x6d4e94-0x6d6a9c) uses ID bit 15 for its
  own purpose and it does not go through this function.

**GO.** Cheapest form: entry hook at 0x6b9924 (first instruction `ldrh r1,[r0,#2]` = E1D010B2 is
position-independent): cave = `ldrh r1,[r0] ; bic r1,r1,#0x8000 ; strh r1,[r0] ; ldrh r1,[r0,#2] ;
b 0x6b9928` (5 words, covers all five callers). Per-site redirect of the three `bl`s works too but
leaves 0x1b21cc/0x5ca998 uncovered. Not verified: whether the code that walks the town and feeds
`FUN_001b21f4` (callers 0x1b1d3c, 0x1b20b0, 0x1b216c) also removes the map item / actor.

---------------------------------------------------------------------------------------------

## 6. Bump sound — entry hook on `FUN_005b4724`  — GO (but do NOT displace the first instruction)

First instructions:
```
0x5b4724: E59F0118  ldr  r0,[pc,#0x118]   ; =0x957320   <-- PC-RELATIVE, cannot be moved as-is
0x5b4728: E92D4070  push {r4,r5,r6,lr}    ; position-independent  <-- displace THIS one
0x5b472c: E3A01010  mov  r1,#0x10
0x5b4730: E59F6110  ldr  r6,[pc,#0x110]   ; =0x889074
0x5b4734: E5D04002  ldrb r4,[r0,#2]       ; room id
```
Either put `b cave` at 0x5b4728 (lr still = caller's return address, nothing pushed yet, r0 =
0x957320 must be preserved; cave ends `push {r4,r5,r6,lr} ; b 0x5b472c`), or put it at 0x5b4724 and
let the cave re-materialise `ldr r0,=0x957320` before `b 0x5b4728`. No branch targets 0x5b4728 or
0x5b472c from elsewhere (function-internal branches go to 0x5b474c and later). `0x839000` is not an
ARM immediate; use `cmp lr,#0x840000` (encodable; text ends at 0x839000, rodata/data are not code).
Patch M's GATE cave calls `bl 0x5b4724` from inside the text padding (lr < 0x839000) -> unaffected.

Callers
- Static executable, ARM `bl` (11): 0x19a810, 0x19d374, 0x26f91c, 0x4e1098*, 0x4e7220* (* = already
  redirected to GATE by patch M, which then calls it from the cave), 0x5b43d8, 0x5b4858, 0x677fe8,
  0x76a7a8, 0x76a848, 0x76a864. No ARM `blx`, no Thumb `bl/blx`, no pointer word in code.bin.
  All have lr < 0x839000 -> stock behaviour.
- Module code: checked **all 38 CROs** from `romfs/Module*.cro` (not only the two dumps) by parsing
  each module's import table for the `|static|` module (anonymous imports = segment:offset; script
  `work/findings/scratch_v11_sites/cro_refs.py`, validated against known thunks). **Only
  ModuleIndoor imports 0x5b4724**; ModuleFtr, ModuleOutdoor and the other 35 do not.
- ModuleIndoor has one thunk (0xb0bc7c: `ldr pc,[pc,#-4] ; .word 0x5b4724` — a jump, so lr stays the
  module return address) and **four** `bl` to it, not three:

| site | function (player state update) | context (raw) | effect of "return 1" in town |
|---|---|---|---|
| 0xb5a674 | 0xb5a410 (state 0x63 holding) | after `FUN_00763278(player)==0` (0xb5a634): `bl thunk ; beq out ; ldrb r0,[r5,#5] ; bit4 set? -> out ; orr #0x10 ; strb ; mov r0,sl ; bl FUN_0058d3b4` (sl = 0x1000396, literal 0xb5a740) | bump sound once per blocked push attempt (latch = player+0x105 bit4) |
| 0xb5a804 | 0xb5a410 (state 0x63) | after `FUN_00763258(player)==0` (0xb5a7c4): same sequence, joins 0xb5a694 | same, pull direction |
| 0xb5abb4 | 0xb5ab20 (state 0x64 pull) | `bl thunk ; beq out ; ldr r0,=0x1000396 ; b FUN_0058d3b4` | bump sound |
| 0xb5ace0 | 0xb5ac78 (state 0x66 push) | `bl thunk ; beq out ; ldr r0,=0x1000396 ; b FUN_0058d3b4` | bump sound |

  In all four the result only decides "play sound 0x1000396 (and set the once-latch)"; nothing else
  is gated. So the hook is safe; the only behavioural change is the bump sound in flag-0x20 rooms.
  (Stock result in town is 0: room lacks flag 8 -> 0x5b4760 `bne 0x5b4834`.)

**GO**, with the displacement caveat above.

---------------------------------------------------------------------------------------------

## 7. Village confinement (flag 4 -> flag 0x20)  — GO, with one hole: room 0x5f

Flag table 0x889074 (u32 x 0xa5, read from code.bin) and room names (pointer table **0x9575d8**,
165 C strings):

- **flag 0x20 (village): only 0x00 Village (0x26), 0x5e Title (0x36), 0x5f VillagePrologue (0x36).**
- flag 4 (outdoor), 36 rooms: 0x00, 0x01 Downtown (0x206), 0x5e, 0x5f, 0x65 SeaDeparture and
  0x66 SeaReturn (0x200016), 0x68 LobbyIsland (0x60006), 0x69..0x80 the 12 island tours, odd =
  `Island_<Tour>` (0xa0006), even = `Island_<Tour>Result` (0xa0016) [HideAndSeek, FlowerPicking,
  Fishing, InsectCatching, Balloon, TreasureHunt, PikoHan, Maze, Mining, FossilDig, Diving,
  BorrowingRace], 0x8e..0x91 Exhibition_Entrance/North/East/West = Happy Home Showcase plaza
  (0x406), 0x9f/0xa0 AutoCampL/R = campground (0x10001006).
  (0x60..0x64 Save/Load/Format/PlayerSelect/DreamReturn, 0x67 TourDesk, 0x81..0x8a Island_Hut0-9,
  0x8b..0x8d RandomMatching*/PrepareTour are not flag-4 rooms.)

Scene manager lists. Room descriptor = `*(0x957344 + room*4)` -> {u32 n, ptr -> n x {u16 type,
u16 count, ptr}}; type 0 entries point at BSS lists (8-byte entries, u16 profile id) that the
static initialiser `FUN_0078ae84` fills at boot, so they are not readable from code.bin. I ran
that initialiser under unicorn (`scratch_v11_sites/emu_lists.py`; it makes no calls) and dumped
every flag-4 room; rooms 0 and 0x5e reproduce exactly the two lists hard-coded in patch B.

| room | list descriptor -> BSS | profiles (stock) | BsFtrMgr 0xEE |
|---|---|---|---|
| 0x00 Village | 0x88b564 -> 0xac2888 (15) | 57 6c 186 112 11b 11c 11e 11d 26f 11f 121 68 f0 203 58 | added by patch B |
| 0x5e Title | 0x88b524 -> 0xac27e0 (15) | 212 57 6c 186 112 11b 11c 11e 11d 26f 11f 121 68 203 58 | added by patch B |
| **0x5f VillagePrologue** | **0x88b574 -> 0xac2900 (9)** | 57 6c 112 11b 11c 11e 11d 26f 68 | **NO** |
| 0x01 Downtown | 0x88a9c4 -> 0xac1b8c (7) | 186 57 6c 112 11b 11c 26f | no |
| 0x65/0x66 Sea | (data-segment descriptors) | 186 57 6c 112 11b 11c 26f | no |
| 0x68 LobbyIsland | 0x88aef0 -> 0xac2400 (11) | 57 6c 186 112 11b 11c 26f 11f 121 58 274 | no |
| 0x69..0x80 tours | e.g. 0x88ac58 -> 0xac20a8 | 57 6c 186 112 11b 11c 26f 58 (+121 11f / ef / 183) | no |
| 0x8e..0x91 Exhibition | e.g. 0x88aa18 -> 0xac1c0c (7) | 57 112 11b 11c 186 26f 6c | no |
| 0x9f/0xa0 AutoCamp | 0x88b690 -> 0xac2ac0 (9) | 186 57 **ee** 6c 112 11b 11c 26f 200 | stock |

So among flag-0x20 rooms **BsFtrMgr does not exist in 0x5f VillagePrologue** (first-day town,
before the save exists; patch D already sets its budget to 38 but patch B never added the manager).
With the caves switched to flag 0x20 every cave is still live there (K map-write hook scanning
0x9c7a14, L pickup, GATE/FLAG8OR4, TOUCH, menu "Display" option I...). Either add 0xEE to that
9-entry list too (third relocated list in the rodata padding, descriptor 0x88b574) or add the
"manager alive" test below to the caves that touch furniture state (K, L, I).

Furniture actor slot array 0x9c7a14 (0x30 x 4):
- Each AcFtr clears its own slot when it is destroyed: actor delete `FUN_00570028` (vtable slot in
  all AcFtr vtables, static + 45 ModuleFtr vtables) -> `0x570110 bl 0x4e951c` (`slots[i] = 0` for
  the entry == actor). Register = `FUN_004e9464` from actor init (0x56ec88).
- Whole-array clears (store loops verified in disassembly): `FUN_004e1204` (0x4e1284-0x4e1294;
  callers 0x2bc4fc, 0x2bc7fc, 0x612060 — scene change code, independent of BsFtrMgr),
  `FUN_004e74d8` (0x4e750c/0x4e7518; caller 0x6a63d8, map start), `FUN_004e9dc8`
  (0x4e9e1c/0x4e9e28; callers 0x611fe8 and Thumb 0x10c806), static init 0x79f058.
- **Not** cleared by BsFtrMgr's destructor (`FUN_0069452c`/`0x6945c8`) nor by its vt[20]
  (`FUN_006916e8`). In practice stale pointers should not survive a scene change (actors
  unregister themselves + the scene-change clears), but nothing ties the array to the manager.

Cheap "BsFtrMgr is alive" test: **`*(u32*)0x94f310`** (= literal 0x94f30c + 4, the pointer the
memory file calls `*(0x690568)+4`).
- set: `0x690b08 ldr r1,=0x94f30c ; 0x690b0c ldr r0,[sp,#0x88] (this) ; 0x690b14 str r0,[r1,#4]`
  in the setup method vt[16] `FUN_00690674`;
- cleared: vt[20] `FUN_006916e8` (`0x6916ec mov r0,#0 ; 0x6916f4 str r0,[r1,#4] ; bl 0x4e95f0`) and
  the global reset `FUN_004e9dc8` (0x4e9e98).
- cave form: `ldr r0,=0x94f310 ; ldr r0,[r0] ; cmp r0,#0` (3 words + literal). ~35 static functions
  already use it as "manager or null". Caveat: it becomes non-null inside setup, i.e. before the
  startup scan vt[18] has spawned actors — harmless for our caves.
  (Inferred, not proven: vt[20] is the process "delete" callback. It returns 2 like other
  lifecycle callbacks and is the only place besides the global reset that nulls the pointer.)

---------------------------------------------------------------------------------------------

## 8. Wall-height gate `FUN_004e58e8` and obstacle test `FUN_006c1168`  — recommendation only

### 8a. `FUN_004e58e8(room)` (flag test at 0x4e58f8)
```
0x4e58e8: push {r4,lr} ; mov r4,r0 ; mov r1,r0 ; mov r0,#0x10000000
0x4e58f8: bl 0x2f74e0 ; cmp r0,#0 ; bne ->1
0x4e5904: cmp r4,#0x55 ; beq ->1 ; cmp r4,#0x2b ; cmpne r4,#0x67 ; movne r0,#0 ; ... ->1
```
= "wall-hanging furniture is shown free-standing in this room": campground, 0x55 Museum_Shop,
0x2b RecycleShop, 0x67 TourDesk. Every use is additionally conditioned on the item being a wall
item (`FUN_00748534(record)`: kind 1..0x55 and `record[0x19]>>4` in {4,5}). Seven callers:

| caller | function | what the gate changes |
|---|---|---|
| 0x573274 | `FUN_0057322c` (actor set-up) | true: stand anchor +0x7a8/+0x7ac/+0x7b0 = actor position, +0x7ac = ground height `FUN_006c602c(tile)`; extra x/z shifts only for room 0x2b / flag 0x10000000 (tested again inline). false: anchor stays (0,0,0) |
| 0x572634 | `FUN_00572624` | true: creates the display-stand object with `FUN_0059aab0(scale 16.0 or 24.0 by size type, &item{0x2079/0x207a..}, actor+0x7a8, ...)`; false: nothing |
| 0x750b38, 0x750c30 | matrix builder `FUN_00750a48` | false: wall types 4/5 get the "hang on wall" translation and return; true: translate by (0, +0x7ac + offset, 0) and (0,0,-depth) = lift the piece onto the stand. **In town these two are never executed: patch H hooks the entry of 0x750a48 and builds the drum matrix itself for outdoor non-campground rooms.** |
| 0x535c08, 0x535cc0 | 0x535ab8 (position helper) | true: adds a constant (s16) to y for the wall item's reference point |
| 0x5711c0 | `FUN_00570f10` (move state) | only inside the `flag 0x1000` branch (0x57112c), which town rooms do not take -> unreachable in town |

Effect of widening 0x4e58f8 to village rooms: wall items placed with Display would get a stand
anchor at ground height and a stand object spawned, but their model matrix would still come from
patch H (no lift, no wall offset), i.e. stand at the right place, picture not on it. It is only
useful together with a rework of the patch-H cave (apply +0x7ac lift and the depth offset for wall
items). **Recommendation: do not flip it on its own.** Cheaper and safe for v11: keep wall items
out of "Display" (patch I filter: skip when `FUN_00748534(FUN_005361a8(item))` is true), or accept
them lying at the tile with patch H's matrix. (The 0x4e58f8 call site itself is a plain
`bl 0x2f74e0` with r0 = 0x10000000, r1 = room, r4 = room preserved by FLAG-style caves.)

### 8b. `FUN_006c1168(Vec3* pos)` (flag test at 0x6c1184)  — NO-GO as a plain redirect
```
0x6c1178: bl 0x2f74c8 ; mov r1,r0 ; mov r0,#0x10000000
0x6c1184: bl 0x2f74e0 ; cmp r0,#0 ; beq 0x6c11dc
0x6c11dc: mov r1,#0 ; mov r0,r5 ; bl 0x6c80fc ; return        ; non-campground: plain ground height
campground branch (constants at 0x6c12c0: 112.0, 140.0, 0.0, 32.0, 13.0):
  h = FUN_006c80fc(pos,0)
  if pos.x < 0                      -> (h != 112.0) ? 140.0 : 112.0
  if pos.z < 0                      -> 140.0
  FUN_00307374(&ax,&az,pos)           ; acre index = coordinate >> 9
  if ax != 0                        -> (h != 112.0) ? 140.0 : 112.0
  if az != 0                        -> 140.0
  r = max(h, FUN_006c7cbc(pos,0))
  if (actor = FUN_004e99f0(FUN_004e0cb0(), pos, 0))  r = max(r, h + (FUN_007519b4(actor) ? 13.0 : 32.0))
  return (r != 120.0) ? r : 140.0
```
The campground branch is written for a one-acre map: anything outside acre (0,0) returns the
constant 140.0 (a wall). The town's playable area is acres 1..5 x 1..4, so redirecting 0x6c1184
to a "flag or village" cave would make every point of the town read 140.0/112.0 in all six callers
(0x76426c/0x7642fc in `FUN_0076419c` "step/obstacle in front of the player", 0x6c12e8/0x6c1450 in
`FUN_006c12d4`, 0x6c04dc in `FUN_006c0344`, 0x6858ac). **Do not redirect.**
If the "furniture is a 32-high (13 for low pieces) obstacle" behaviour is wanted, it needs its own
cave replacing the `bl 0x6c80fc` at 0x6c11e4 for village rooms:
`h = FUN_006c80fc(pos,0); a = FUN_004e99f0(FUN_004e0cb0(),pos,0); if (a) h += FUN_007519b4(a) ? 13 : 32`
(~14 instructions, VFP). Player-visible gain is small (tool use / step test against a piece);
recommendation: skip for v11.

---------------------------------------------------------------------------------------------

## 9. Code-cave space inside the text segment

Method (scripts in `work/findings/scratch_v11_sites/`: `dead.py`, `gaps.py`, `gaps3.py`,
`cro_refs.py`, `xref.py`). A deliberately OVER-approximate reference set for 0x100000-0x8387a8:
- every aligned word of text decoded as ARM `b/bl` (any condition) and `blx imm`;
- every halfword pair anywhere in text decoded as Thumb `bl/blx` (so the Thumb areas
  0x100000-0x116c00, the islands at 0x2fa000-0x300000 / 0x3159xx and everything else are covered,
  at the cost of spurious hits from ARM code);
- every ARM pc-relative `ldr/ldrb/ldrh/ldrd/vldr` literal and `add/sub rX,pc,#imm` (adr) target;
- every aligned 32-bit word of code.bin (text + rodata + data) and of both module dumps whose value
  or value&~1 is a text address, plus 2-byte-aligned words in rodata/data;
- ARM branches from the two module dumps;
- **all 38 `romfs/Module*.cro`**: every `|static|` import symbol (and symbol+addend) — 21309
  import records, so the "other CROs are not dumped" gap is closed by reading their import tables;
- static.crs named exports (200; indexed exports: 0);
- **the C++ static-init table: 496 PC-relative (prel32) entries at 0x944438-0x944bf8.** These are
  NOT absolute words — e.g. 0x78ae84 and the float-table initialiser at 0x30172c have no absolute
  reference anywhere and looked dead until this table was decoded. Anything "unreferenced" that
  starts `push {..,lr}` and fills a table must be checked against it.
A region counts as free only if it starts after an unconditional return of the preceding
referenced code, contains no reference of any kind from outside itself, decodes as ARM, and
contains no static.crs loader patch site (`tools/crs_imports.py`: 1307 sites, the lowest in text
is 0x14f700 — none inside the regions below).

Results
- **Zero/padding runs >= 0x100 inside text: none** (other than the tail 0x8387a8-0x839000 already
  in use).
- **Ordinary dead C/C++ functions >= 0x100: none.** The linker removed unused sections; every
  ARM gap >= 0x100 in compiled code turned out to be live (Thumb bodies, static initialisers,
  in-text tables such as 0x7bd150 / 0x2e8510).
- The only reclaimable space is a block of hand-written, fixed-size copy routines at
  0x14dc0c-0x14f2xx (leaf routines `vldmia r1!,{..} / vstmia r0!,{..} / bx lr` and
  `push {r4,r5,sb,sl,fp} ; ldm r1!,.. ; stm r0!,.. ; pop ; bx lr`, one per size). They live in one
  assembly section, so the sizes nobody calls were not garbage-collected. Live ones are called by
  direct `bl` (e.g. 0x1c92ec -> 0x14e314, 0x4b0bfc -> 0x14e12c, 0x4b1cac -> 0x14e7d0).

| # | range | size | bounded by | references into it (all kinds) |
|---|---|---|---|---|
| A | **0x14e330-0x14e7d0** | **0x4a0** | after `0x14e32c bx lr` (live 0x14e314) / before live 0x14e7d0 | 2 spurious: (1) Ftr word at 0xbc75ec = 0x14e7c0 — a mid-instruction address (`stm r0!,{r2-r5}`), member of a constant table {0x127240,2,0},{0x12dac0,2,0},{0x14e7c0,2,0},{0x151600,2,0}; the same value is in the unrelocated ModuleFtr.cro at file offset 0x2e5ec and it is not an import -> plain data; (2) an unaligned byte pattern at 0x93fc56 reading 0x14e72d. Conservative sub-range excluding both functions: 0x14e330-0x14e6f8 (0x3c8) |
| B | **0x14e148-0x14e314** | **0x1cc** | after `0x14e144 bx lr` (live 0x14e12c) / before live 0x14e314 | none |
| C | **0x14df98-0x14e12c** | **0x194** | after `0x14df94 bx lr` (live 0x14df7c) / before live 0x14e12c | 1 spurious: Thumb-decoding of ARM code at 0x184a90 (`bl 0x3429bc`) happens to read as `blx 0x14e0a0` |
| D | **0x14e958-0x14eabc** | **0x164** | after `0x14e954 bx lr` (live 0x14e948) / ends at `0x14eab8 bx lr`; **0x14eabc.. is a literal pool used by live code (0x14eafc, 0x14ecf8) — do not touch** | 1 spurious: Thumb-decoding of ARM thunks at 0x2f1260 (`sub r0,#0x400 ; sub r0,#0x114 ; bl`) |
| E | **0x14edf8-0x14ef1c** | **0x124** | after `0x14edf4 bx lr` / ends at `0x14ef18 bx lr`; **the word at 0x14ef1c is a literal used by live code at 0x14f008 — keep** | none |
| (f) | 0x14ebc0-0x14ec94 | 0xd4 | after `0x14ebbc bx lr` / before 0x14ec94 | none (below the 0x100 threshold) |

Total A-E = 0xa8c (2700 bytes), i.e. more than the whole existing tail cave (0x850).
Smaller unreferenced routines exist in the same block (0x14dde8-0x14de9c 0xb4, 0x14f1ec-0x14f280
0x94, 0x14e8f0-0x14e910, 0x14e91c-0x14e948) — found by the same scan but not hand-checked.

Residual risk, explicitly
- No vtable/pointer word, no CRO import, no CRS export, no init-array entry covers A-E; the
  evidence is "nothing in the 8.6 MB image or any module's import table can name these addresses".
  What the scan cannot see: an address formed arithmetically (base + size-dependent offset). The
  routines are not evenly spaced and the callers found all use direct `bl`, and this CPU
  (ARM11/ARMv6K) has no movw/movt, so I consider that remote, but it is not provable.
- Code inside one dead routine referencing another (e.g. 0x14ea0c -> 0x14ea3c) is internal and
  disappears with it.
- Suggested order of use: B (no reference of any kind), then A's conservative part
  0x14e330-0x14e6f8, then E, D, C. As a tripwire for the first test build, start each newly used
  range with a word that faults if the stock routine were ever entered (e.g. `udf`/`bkpt`), and
  have `build_mod.py` assert the stock bytes (`expect=`) so a wrong address cannot be patched
  silently. `put()`'s allocator needs to learn several disjoint cave ranges; all are within
  +-32 MB of every hook site, so plain `b/bl` reach is fine.
- Not text, for completeness: rodata tail 0x944bf8-0x945000 is data (mailbox/lists live there);
  it directly follows the init-array (which ends exactly at 0x944bf8) — never extend that table.

---------------------------------------------------------------------------------------------

## Verdict summary

| # | site | verdict |
|---|---|---|
| 1 | 0x59dbe4 `bl 0x2f74e0` | GO — r5 = live map tile (ID incl. bit 15); cave result only feeds `cmp`; 0x30b654 masks bit 15; 0x5a2624 sets the built-bit, nothing is deleted |
| 2 | 0x4e7118 `beq` -> 0x4e7138 | GO — 0x0A000033 -> 0x0A000006; only the move commit (a7=1) changes |
| 3 | 0x4e8378 / 0x4e8474 / 0x4e8d98 -> FLAG8OR4 | GO — add 0x4e7e98 and 0x4e8cd4 (sibling entries); on/off not persisted outdoors |
| 4 | Thumb `blx 0x2fcb9c` at 0x2fafe8 (4 bytes) | GO — lr = 0x2fafed |
| 5 | `bl 0x6b9924` x3 | GO — two more callers (0x1b21cc, 0x5ca998), all Lost&Found; entry hook preferred |
| 6 | entry hook 0x5b4724 | GO — displace 0x5b4728 (push), not 0x5b4724 (pc-relative ldr); 4 module call sites, all only gate sound 0x1000396; only ModuleIndoor imports it |
| 7 | flag 4 -> 0x20 | GO — but 0x5f VillagePrologue has flag 0x20 and no BsFtrMgr; alive test = `*(0x94f310) != 0` |
| 8 | 0x4e58f8 / 0x6c1184 | 0x4e58f8: not alone (needs patch-H rework); 0x6c1184: NO-GO as redirect (one-acre logic returns 140.0 everywhere in town) |
| 9 | cave space | 0xa8c bytes in five dead copy routines blocks at 0x14df98-0x14ef1c; no zero runs, no dead C++ |
