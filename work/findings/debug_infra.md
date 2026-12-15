# debug_infra — code space for a C debug menu, runtime toggles, native choice menu

USA Welcome amiibo. **V** = verified in code.bin / decompile / ACNL.exe bytes, **I** = inferred, **VC** = taken
from vapecord (2nd column) and checked against the bytes in work/code.bin. Static research only.

## 1. Summary
- **Code space (recommended): exheader BSS extension + RomFS blob.** Ship `exheader.bin` with `bss_size`
  raised by N (e.g. 0x100000). That maps N zeroed RW bytes at the fixed address **0xAF9000**.
  A ~30-instruction bootstrap in the free dead block 0x14e148 runs once at boot. It loads
  `romfs:/Vins/debug.bin` (LayeredFS) with the game's own loader `FUN_00125b38` and copies it to 0xAF9000.
  The C code is linked at 0xAF9000.
  **Required extra:** the game hard-codes 0xAF9000 as the base address of its CRO mapping area
  (4 literals). These must move to 0xAF9000+N, or the CROs get mapped over the new pages.
- Azahar (AzaharPlus build): loads `load/mods/<tid>/exheader.bin` (V strings). It has no NX/W^X on guest
  pages (I, Citra design). Its `svcInvalidateEntireInstructionCache` (0x94) really flushes the JIT on every
  core (V, x86 disassembly), so runtime code patching (vapecord style) is possible.
- Tan toggle: one-word call-site hook 0x20c198 into the blob (V).
- Walk through walls: vapecord's 8 patch sites translate 1:1 (VC, all 8 bytes match). To make it
  switchable, either patch at runtime + svc 0x94, or (purely static) run a patched copy of the move/collision
  function `FUN_0064f610` (0x7b8 bytes, relocatable) through a wrapper at its 3 call sites.
- Native menu: a flow file is found by **name** (`Script/Flow/%s.msbf`), so a NEW flow name works (LayeredFS
  creates new files, V). Text is referenced by MSBP id, so reuse an existing text file and **append**
  messages to it (as SYS_Start already does). Custom EVENT nodes: hook the base dispatcher **0x5d908c**,
  which every recept calls first. The event-7 hook (0x29da14) only exists for special NPCs. Starting a flow
  without an NPC needs a recept object (see section 4). This is the least verified part.

## 2. Code space

### 2.1 Facts (V)
| fact | evidence |
|---|---|
| exheader: text 0x100000 (0x739 pages), ro 0x839000 (0x10c), data 0x945000 (0x3e pages, size 0x3d740), **bss_size 0x175d54 @ exheader+0x3C**, flags byte +0xD = 0 (code not compressed) | parsed ROM partition 0 exheader. It is byte-identical to `work/exheader.bin`; ExeFS .code = 0x883000 = code.bin size |
| crt0 clears BSS 0x982740..0xAF8494 (literals 0x100040/0x100044); end of image rounds to **0xAF9000** | `0x100024: ldr r0,=0x982740; ldr r1,=0xaf8494; strlo r2,[r0],#4 ...` |
| **CRO mapping: heap buffer at 0x08000000+off is mapped at 0xAF9000+off** (that is why ModuleIndoor sits at 0xb08000). The constant is a literal at **0x12dd48, 0x135a88, 0x13e270, 0x34c670** (all = 0x00AF9000; no other copies in code.bin) | `FUN_0011f854` (ldr:ro Initialize/CRS): `if (0x7ffffff < p) p -= 0x8000000 - DAT_0012dd48`; same in `FUN_001228b0` (LoadCRO), `FUN_0034c51c`; inverse in `FUN_001358f4`, `FUN_0013e258` |
| heap size adapts to used memory: `avail = *(0x1FF80040) - svc 0x3A(COMMIT)`, regular heap = avail - 0x4000000 - 0x1b8000 (patch G) | `0x11cb8c..0x11cc0c`, `0x11d0f0: svc 0x3a` |
| Azahar: `exheader.bin`, `.exheader`, "Jump ID and Program ID don't match. The override exheader might not be decrypted.", `exefs/code.ips`, `code.bps`, "File {} overriding built-in ExeFS file", "LayeredFS created file {}" | strings in `C:\Games\Azahar\ACNL.exe` (AzaharPlus, `D:/dev/azahar/AzaharPlus/src/core/file_sys/layered_fs.cpp`) |
| svc 0x94 InvalidateEntireInstructionCache: implemented. It loops over all cores and calls a core virtual (+0x20, I = ClearInstructionCache). svc 0x93 handler also exists | SVC table entry {fn 0x1414630e0, name, 1000 cycles}; disassembled |
| game exheader SVC mask allows only svcs < 0x48 (descriptors 0xF0FA9F4E, 0xF1FFBFFF, 0xF2003FE7). 0x93/0x94 are not allowed | exheader +0x370 |

### 2.2 Options
**(a) heap only (no exheader).** The blob is loaded into a game-heap buffer and run in place. Azahar runs it
(I: Citra has no execute permission check on heap pages). The address is not fixed, so the C code would have to be
position independent with a self-relocator. Works on Azahar only. Not recommended: more toolchain work.

**(b) exheader BSS extension (RECOMMENDED).**
- New `bss_size = 0x175d54 + N` (N = page multiple). Citra maps data pages + roundup(bss) = 0x983000 +
  0x176000 + N, so the region **0xAF9000 .. 0xAF9000+N** is mapped RW, zero-filled, and outside the crt0
  clear range. This matches the real-kernel layout too. 0xAF8494..0xAF9000 stays unused slack.
- Patch the 4 CRO-base literals 0x12dd48 / 0x135a88 / 0x13e270 / 0x34c670: `0x00AF9000 -> 0xAF9000+N`.
  **Without this the first CRO (static.crs, Indoor...) is mapped onto our pages.** The mod's own patches
  hold no module-absolute addresses (grep of build_mod.py / build_title.py; ModuleFtr base is read from
  `*(0x14fc18)`). Developer tools that assume Indoor at 0xb08000 / Ftr at 0xb99000 must add N.
- Memory: the region is taken from the app memory, and the regular heap shrinks by N (60+ MB of it is unused,
  see patch G). Keep N modest (256 KB to 1 MB). I: Azahar counts the code set in COMMIT (otherwise the
  game's "fill all memory" heap sizing would already fail today).
- Delivery: `load/mods/0004000000198E00/exheader.bin` (I: path from Citra `NCCHContainer::Load`,
  `mods_path + "exheader.bin"`; V: the string is present next to the override warning). Copy the original
  0x800 bytes and change only +0x3C (optionally add an SVC descriptor `0xF6000018` in the free slot +0x3A0
  to allow 0x93/0x94 for correctness; Citra does not enforce the mask, I).
- Real 3DS: Luma also honours exheader.bin, but BSS is XN, so this stays Azahar-only (accepted).

**(c) other.** `code.bps` that grows code.bin past 0x883000 (Citra copies file bytes beyond the data pages into
the BSS mapping) would put the blob in place with no runtime loader. But that relies on an internal detail of
the Citra loader, and IPS cannot grow the buffer (I: bounds check). Rejected. Custom CRO module: needs a CRR hash
and RO relocations. Rejected.

### 2.3 Bootstrap (V for every callee and site)
- Hook: **0x3050e8** `b 0x53579c` (ARM thunk of the Item.bin loader; single caller, Thumb `blx` at
  0x109c22 in the boot staging function `FUN_00109c14`, stage 0, polled until all loaders return 1) ->
  `b BOOT`. At that point the RomFS file device and heaps are up: the same function loads
  Item/Param/*.bin with the same API.
- Loader: `int FUN_00125b38(Holder* h, const char* path, Heap* heap, u32 align)`. Holder = 16 bytes
  `{Heap* heap; void* buf; u32 size; u8 owned}` and **must be zeroed** (it returns 1 at once if
  h->buf != 0). Returns 1 on success, with buf/size filled (size via LoadArg+0x20). Heap = `FUN_003045a8()`
  (exactly what FUN_0053579c uses). Free = `heap->vt[0x1c](heap, buf)` (the game's own path in
  FUN_00125b38). Paths are RomFS-relative: `"Vins/debug.bin"`.
- BOOT (ARM, about 0x80 bytes, in the free dead block **0x14e148..0x14e314**):
```
BOOT: push {r4-r6,lr}
      ldr  r4,=BLOB            @ 0xAF9000
      ldr  r0,[r4]             @ magic 'VINS' already there? (BSS is zero at power-on)
      ldr  r1,=0x534e4956
      cmp  r0,r1
      beq  9f
      sub  sp,sp,#16
      mov  r0,#0 ; str r0,[sp] ; str r0,[sp,#4] ; str r0,[sp,#8] ; str r0,[sp,#12]
      bl   0x3045a8            @ heap
      mov  r2,r0 ; mov r0,sp ; adr r1,path ; mov r3,#0x20
      bl   0x125b38
      cmp  r0,#0 ; beq 8f
      ldr  r1,[sp,#4] ; ldr r2,[sp,#8] ; ldr r3,=N ; cmp r2,r3 ; movhi r2,r3
1:    subs r2,r2,#4 ; ldrge r3,[r1,r2] ; strge r3,[r4,r2] ; bgt 1b
      ldr  r0,[sp] ; ldr r1,[sp,#4] ; ldr r3,[r0] ; ldr r3,[r3,#0x1c] ; blx r3   @ free temp
      ldr  r0,[r4,#8] ...  /  blx BLOB+8                                        @ blob init()
8:    add  sp,sp,#16
9:    pop  {r4-r6,lr}
      b    0x53579c
path: .asciz "Vins/debug.bin"
```
  No JIT flush is needed: nothing at 0xAF9000 has executed yet. A later "reload blob" debug command
  would need `svc 0x94` (I: allowed by Azahar, see above).
- I: what a missing file does inside the loader (assumed: returns 0 and the bootstrap skips).
  Always ship the blob together with the IPS.

### 2.4 Blob layout and C toolchain
- `0xAF9000: 'VINS'`, `+4 size/version`, `+8 b init`, `+0xC.. b hook_k` (jump table). IPS hooks branch to
  `0xAF900C + 4k`; `bl` reaches it from all of text (< 32 MB). Mid-function hooks that must preserve
  registers or flags are written as `.S` stubs inside the blob. Flags and menu state live in the blob's
  .bss, at fixed addresses from the map file.
- Build: `arm-none-eabi-gcc -march=armv6k -mtune=mpcore -marm -mfloat-abi=hard -mfpu=vfp -O2
  -ffreestanding -fno-builtin -nostdlib -ffunction-sections -fdata-sections -fno-exceptions
  -fno-unwind-tables`, link with `-T blob.ld -lgcc` (no hardware divide on ARMv6K).
  Script: `MEMORY { B (rwx): ORIGIN = 0xAF9000, LENGTH = N }`, `.header` KEEP first, then .text/.rodata/.data,
  then `.bss (NOLOAD)`. `objcopy -O binary` gives the file. Assert size <= N.
  Hard-float matches the game (floats are passed in s0..s4, e.g. `FUN_001ce548`).
- Game calls: generate a header from `work/index/names.tsv`, for example
  `#define player_set_state ((void(*)(void*,int,void*,int))0x64d0b8)`. This compiles to `ldr; blx` and
  handles Thumb targets (pass addr|1, e.g. `0x1187cc|1`). Avoid linker-script absolute symbols for calls:
  ld cannot tell ARM targets from Thumb ones.
- Gameplay tick: AcPlayer execute vtable word **0x8f8654** (= 0x68d0a4, V). Point it at a blob function that
  calls `FUN_0068d0a4(p)` and then the debug tick (same pattern as the doll vtable hook 0x8f3b70).

## 3. Debug toggles

### 3.1 Tan timer (V)
`FUN_0020c03c(player, days)` has exactly one caller: **0x20c198 `bl 0x20c03c`** (inside `FUN_0020c18c`).
Patch it to `bl JT_TAN`:
```c
void tan_hook(u8 *pl, int days) { if (!(g_dbg & DBG_NO_TAN)) ((void(*)(u8*,int))0x20c03c)(pl, days); }
```
Skipping also leaves the sun flag pl[0x570B] bit1 set (harmless). Bed-head in the same caller:
**0x20c1dc `strb r1,[r4,#4]`** (VC ANTIBEDHEAD), runs when days >= 15. Toggle it the same way if wanted.

### 3.2 Walk through walls (VC)
Player per-frame move/collision = `FUN_0064f610(actor, mode)` (actor+0x14 pos, +0x20 old pos, +0x1558 last
safe pos). It is called from AcPlayer execute `FUN_0068d0a4` (**0x68d144**) and from `FUN_006896ac`
(**0x6897ec, 0x689820**). The same function runs in town and indoors (no room gate).
vapecord WALKOVER rows (2nd column), stock instruction in work/code.bin -> patch:
| addr | stock | patch |
|---|---|---|
| 0x64f924 | beq 0x64fb7c | EA000094 b 0x64fb7c |
| 0x64f93c | beq 0x64fa8c | EA000052 |
| 0x64faa0 | beq 0x64faac | EA000001 |
| 0x64fb18 | ble 0x64fb70 | EA000014 |
| 0x64fbcc | vstr s2,[r4,#0x14] | E1A00000 nop |
| 0x64fbe4 | vstr s0,[r4,#0x1c] | E1A00000 nop |
| 0x64fbe8 | beq 0x64fc88 | EA000026 |
| 0x64fc14 | beq 0x64fdb0 | EA000065 |
Every forced branch has the same target as the stock conditional, so the column is correct.
Runtime switch, two ways:
1. **Static, no emulator assumption (recommended):** the build script copies 0x64f610..0x64fdc8 (code +
   both literal pools, 0x7b8 bytes) into the blob, applies the 8 words, and re-encodes the 19 outside
   calls: `blx 0x2fe7dc` (Thumb!) and bl 0x6c62d8, 0x7638d8, 0x765590, 0x614760 x2, 0x614a64 x2, 0x5ce12c x2,
   0x6c6640 x2, 0x75dc00 x3, 0x6148cc, 0x316f4c, 0x6f8c9c. Every pc-relative load is inside the range; there are
   no other pc-relative references (V, scanned). Then patch the 3 call sites to
   `bl JT_MOVE`: `int move(void*a,int m){ return (g_dbg&DBG_NOCLIP)? move_copy(a,m) : FUN_0064f610(a,m); }`.
2. **Runtime patching:** write the 8 words (or the originals) into text, then `svc 0x94`. This needs a live
   check that Azahar lets guest code write the text pages (I: no permission check). The svc 0x94 flush is V.
   The same helper would make every vapecord-style toggle a one-liner.

### 3.3 Other cheap toggles
| toggle | address / recipe | status |
|---|---|---|
| Day / time skip (test rollover) | clock struct **0x95c4d0**: +0x18 s64 = time offset loaded from save `*(0x95BF74)+0x80+0x62120` (file 0x621A0); +0x10 = uptime part; +0x8 = sum (`FUN_0056b550`). vapecord `SetCurrentTime` adds the delta in **ns** to both garden+0x621A0 and 0x95c4e8 (=+0x18). New-day work then runs at the next stage load (ScStage new-day pass, title_persist section 5); go through a door | V struct, VC units, I trigger |
| Speed boost | rodata floats **0x886878 (0.97), 0x886880 (1.05), 0x886950 (0.42)** (vapecord SP1-3 write the multiplier), swim 0x5d41b0 (4096.0), slide u8 0x88689c (0x14). Data writes, no JIT issue | VC (I: Azahar allows writes to rodata pages) |
| Instant tree chop | **0x598974** `bgt 0x598990` -> nop | VC |
| Fast text | **0x5fbbdc** `mov r0,r4` -> `EA000000` (skips `bl 0x5f8eb0`), **0x5fbbe4** `cmp r0,#0` -> `E3500001` | VC |
| Money | wallet = EncVal (u64) at player block + 0x6FA8 (vapecord struct, I). Decrypt `0x303660(EncVal*)`, encrypt `0x303534(EncVal*, int)` (both are function prologues, V). Bank +0x6C2C | VC/I |
| Teleport to tile | player actor (`FUN_005c33cc(4,0)`, names.tsv; vapecord PLAYERINSTANCE 0x5c33d0 = the same function after its `mov r0,r0`). Set x = tx*32+16, z = ty*32+16 at actor+0x14/+0x1c **and** old pos +0x20/+0x28 **and** safe pos +0x1558/+0x1560 (otherwise `FUN_0064f610` snaps you back). y = `FUN_006c62d8(actor+0x14, 0)` (the ground-height call used at 0x64f768) | I (offsets V from FUN_0064f610) |
For data-only toggles the C tick simply writes every frame. Code toggles use the 3.2 mechanism.

## 4. Native options menu

### 4.1 Name -> file (V)
- Recept setup `FUN_005dc374(IFlowRecept* r, const char* flowName, const char* textName)` stores two
  SafeStrings (+0xC flow, +0x38 text). Examples: `("OBJ_Donationbox","OBJ_Donationbox")` (0x328004),
  `("NPC_Shisho_Visit", same)` (0x27e6cc). The loader slot 0x5db288 formats **`Script/Flow/%s.msbf`**.
  Text files are `Script/Talk/%s.umsbt`. So a brand-new flow file name is fine.
- MSG nodes do not name their text: node field `e` = **MSBP CTI1 index** (`Script/CTR_GardenPlus.msbp`,
  0xE8E names). Checked: 0xE2D = `SYS_MESS/SYS_Start.mstxt` (= FILE_ID in build_title.py),
  0xE2A = `SYS_MESS/SYS_Player.mstxt`, 0x19C = `FLOW/FLOW_SYS/SYS_Start.msflow`. A new text file would need a new
  CTI1 entry (MSBP edit) **plus** an unknown mapping from id to loaded file (not traced). **Recommendation:** new flow
  file `Script/Flow/SYS_Vins.msbf`, text name `"SYS_Start"` (id 0xE2D, the pair our tools already extend
  successfully), with messages **appended** to SYS_Start.umsbt. Stock indices stay unchanged.
  Fallback: replace a rarely used flow name (e.g. OBJ_Manualbook) together with its text.

### 4.2 Custom EVENT nodes -> C (V)
- Base IFlowRecept event dispatcher **0x5d908c** `(IFlowRecept*, flow*, FlowNodeW*)` is called FIRST by
  NpcTalkRecept (0x230164), ObjTalkRecept slot 0x10c (`0x23adcc: bl 0x5d908c; movs r5,r0; bne done`) and
  0x26ff90 / 0x2e48e4 / 0x772630. A non-zero result ends the derived handling. Event id =
  `*(u16*)(*(node+4)+0xA)` (`FUN_0075596c`). Highest event id in all 426 stock flows = **0x66**, so
  0x67..0xFFFF are free (e.g. 0xF0).
- Hook: `0x5d908c: push {r4-sl,lr}` -> `b STUB`. In STUB: `ldr r3,[r2,#4]; ldrh r3,[r3,#0xa]; cmp r3,#0xF0;
  bne orig; b c_event` (C returns 0/1/2, 2 = run again next frame); `orig: push {r4-sl,lr}; b 0x5d9090`.
  r3 is free at entry (3-argument function). Parameter: u32 at raw node+4 (`FUN_00755a98`).
- The existing event-7 hook (0x29da14) lives in `NpcSpTalkRecept` (0x29d960) and only sees special-NPC
  recepts, **not** system or object flows.

### 4.3 Starting a talk with no NPC
- Engine (V, `FUN_0023b9dc` = ObjTalkRecept per-frame driver, start branch 0x23bae0..0x23bb3c),
  G = `*(0x95deac)`:
  `r->vt[0x100](r); r->vt[0x104](r) /*sets names*/; FUN_005ffd94(*(G+0x18), r+0x7c, *(G+0x14));
  FUN_006001f0(*(r+0x84),0); r->vt[0x11c](r); FUN_00813b80(r+0x100,3,0)`. If the flow name is empty it takes
  the text-only path `FUN_00602144(*(G+0x14), r); FUN_00602938(*(r+4),1)` instead. On later frames the same
  driver detects the end (`FUN_0075cd14` / `FUN_0075d0f0`) and calls vt+0x118.
- Ready-made recept: **VersatileFlowTalkRecept** (vtable 0x8f6284, IFlowRecept sub-vtable +0x128 at r+0x7c,
  ctor `FUN_003357cc(r)`, base ctor `FUN_0023bbe4`). Its slot 0x104 = `FUN_0033577c`:
  `FUN_005dc374(r+0x7c, name, name)` with name = FixedSafeString<0x20> at r+0x104 (char* +0x108, buffer
  +0x110). Owner actor **AcVersatileFlow = profile 0xA4** (factory 0x7ee458, size 0x1a8, recept at actor+0x78).
  Note it uses the same name for flow and text. To use text "SYS_Start", either name the flow file
  "SYS_Start" with our own entry label (ruled out: it is the title file) or override slot 0x104 with a blob
  function that calls `FUN_005dc374(r+0x7c, "SYS_Vins", "SYS_Start")`. That override needs a copy of the
  vtable in the blob.
- Recipe (I, needs a prototype): build a VersatileFlowTalkRecept in blob .bss (>= 0x130 bytes) with
  `FUN_003357cc`, point its vtable at a blob copy with slot 0x104 replaced, then run the start sequence above
  from the gameplay tick when the debug button is pressed, and call `FUN_0023b9dc(r)` every frame until it
  reports the end. Open points: (1) the "no talk active" test before the start
  (`*(*(0x94fd3c)+0x1d8)+0x20` vs 0x8813b4); (2) which player state freezes control during an object talk (the
  sign/board path sets one; not traced); (3) the recept's owner pointer (r+4) and camera.
- Simplest working fallback (V for the mechanism): the system-message player state.
  `FUN_0067f0c8(player, msgIdx(u8), file(0..2: "SYS_Player","SYS_Error","SYS_Get_Badge"), Vec3* or 0)` ->
  state 0x29 -> `FUN_002faa58(player+0x68, 1, name, idx, ...)` (sprintf "%s" into req+0x7c). The
  PlayerSimpleMessage (vtable 0x8f4068) shows message idx of `Script/Talk/<name>.umsbt`
  (`FUN_005e1974(talk, name)`, `FUN_005e1a00(talk, idx)`). This is text only (no flow, no events).
  SYS_Player.umsbt has 131 messages, so appended choice messages can use idx 131..255. Choice tags (group 15)
  work in any message (I). Read the selection from the C tick when the message closes
  (`choice->vt[0x18]`, choice = `*(talkCtx+0x34C)`, see title_events section 5; I for the context pointer here),
  then chain the next message. No new msbf is needed for this.

## 5. Open questions -> live tests
1. Boot with the exheader (bss +N) and the 4 literals patched: the game reaches the title, `*(0x14fc18)` and
   module bases are shifted by N, and 0xAF9000 holds 'VINS' after boot.
2. Execute from 0xAF9000 (first jump-table call) and confirm there is no fault.
3. Runtime text patching + svc 0x94: patch instant chop (0x598974) live and chop a tree.
4. Missing `Vins/debug.bin`: does the loader return 0 or fatal?
5. Prototype 4.3 (VersatileFlowTalkRecept) vs the SYS_Player fallback, starting with a 2-option choice.
