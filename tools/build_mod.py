"""Build code.ips for the ACNL outdoor-furniture mod (USA Welcome amiibo, title 0004000000198E00).

  python tools/build_mod.py                the PC build: NOTHING since 2026-11-14. The ACNL recomp does every hook and cave
                                           natively (D:/acnl-recomp/recomp/hooks.txt, native/glue.cpp) and has the plain
                                           patches built in (recomp/patches.txt, made from this file once); its loader
                                           sets the New 3DS memory mode (was exheader.bin). Stale outputs are removed.
  python tools/build_mod.py --full [out]   every patch (a plain emulator / Citra, or a release)

The PC build leaves out every patch at an address D:/acnl-recomp/recomp/hooks.txt lists in an "at" line: the recomp
runs native code there instead (its native/glue.cpp), the mod's hooks into the game done natively (the user's rule
2026-11-13/14: the mod is native). Their caves and guards are still written, unused.
"""
import re, struct, sys, os
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
FULL = "--full" in sys.argv or "--dist" in sys.argv
if not FULL:
    for _stale in ("code.ips", "exheader.bin"):
        if os.path.exists(rf"C:/Projects/acnl-outdoor-furniture/mod/{_stale}"):
            os.remove(rf"C:/Projects/acnl-outdoor-furniture/mod/{_stale}")
    print("PC build: no code.ips / exheader.bin (the ACNL recomp has the mod natively; --full for a plain emulator)")
    sys.exit(0)
sys.argv = [a for a in sys.argv if a not in ("--full", "--dist")]
GLUE_SKIP = set()
if not FULL:
    for _line in open(r"D:/acnl-recomp/recomp/hooks.txt", encoding="utf-8"):
        _f = _line.split("#")[0].split()
        if len(_f) >= 2 and _f[0] in ("at", "word", "skip"):
            GLUE_SKIP.add(int(_f[1], 16))
BASE = 0x100000
code = bytearray(open(r"C:/Projects/acnl-outdoor-furniture/work/code.bin", "rb").read())
orig = bytes(code)
patches = {}
skipped = []
CAVE_LO, CAVE_HI = 0x8387b0, 0x839000      # unused tail padding of the text segment
_cave_ptr = [CAVE_LO]
_written = {}
def next_cave():
    """Address for the next injected routine (bump allocator inside the text padding).
    The padding ends at CAVE_HI, where the game's constants begin. A cave handed out AT that address used to pass
    put()'s checks (they only look inside the padding) and was written over the constants there: 0x839000..0x839017
    are Kapp'n's song tables (0x839002, the skip thresholds 0x839008, the position offsets 0x839010), so his song
    thought it was past its end from the first note (the user's report 2026-11-11: no lyrics, no skip). Full = an
    error here; more room: next_cave_e()."""
    assert _cave_ptr[0] < CAVE_HI, "the text cave is full: use next_cave_e() (dead block E)"
    return _cave_ptr[0]
# Dead block E (work/findings/v11_sites.md): unreferenced copy routines 0x14edf8-0x14ef18, hand-checked, no
# references of any kind. (The word at 0x14ef1c is a literal of live code: not ours.)
CAVE_E_LO, CAVE_E_HI = 0x14edf8, 0x14ef18
_cave_e = [CAVE_E_LO]
def next_cave_e(size):
    """Address of `size` bytes in dead block E."""
    a = _cave_e[0]
    assert a + size <= CAVE_E_HI, "dead block E is full"
    _cave_e[0] = (a + size + 3) & ~3
    return a
def put(addr, data, expect=None):
    off = addr - BASE
    if expect is not None:
        assert orig[off:off + len(expect)] == expect, f"unexpected bytes at {addr:#x}: {orig[off:off+len(expect)].hex()}"
    if addr in GLUE_SKIP:                     # the recomp hooks this one natively (hooks.txt "at")
        skipped.append(addr)
        return
    for a in range(addr, addr + len(data)):
        assert a not in _written, f"patch at {addr:#x} overlaps an earlier patch at {a:#x}"
        _written[a] = True
    if CAVE_LO <= addr < CAVE_HI:
        assert addr == _cave_ptr[0], f"cave at {addr:#x} not taken from next_cave()"
        assert addr + len(data) <= CAVE_HI, "out of cave space"
        _cave_ptr[0] = (addr + len(data) + 3) & ~3
    code[off:off + len(data)] = data
    patches[addr] = bytes(data)
def w(*words): return b"".join(struct.pack("<I", x) for x in words)
def u32(a): return struct.unpack_from("<I", orig, a - BASE)[0]
def br(src, dst, link=False, cond=0xE):
    return (cond << 28) | (0x0B000000 if link else 0x0A000000) | (((dst - src - 8) >> 2) & 0xFFFFFF)

# --- A. Outdoor rooms also request the Indoor + Ftr code modules ------------------------------
# Original: cmp r0,#0 ; nop ; beq skip ; <request "Outdoor"> ; skip:
# New:      cmp r0,#0 ; beq skip ; <request "Outdoor"> ; b <request "Indoor","Ftr" path>
assert u32(0x6a459c) == 0xE320F000 and u32(0x6a45a0) == br(0x6a45a0, 0x6a45bc, cond=0)
put(0x6a459c, w(
    br(0x6a459c, 0x6a45bc, cond=0),      # beq skip
    0xE28F0FAA,                          # adr r0, "Outdoor" (0x6a4850)
    u32(0x6a45a8), u32(0x6a45ac), u32(0x6a45b0), u32(0x6a45b4),
    br(0x6a45b4, 0x6a42e4, link=True),   # bl RequestModule
    br(0x6a45b8, 0x6a4558),              # b  indoor path (requests "Indoor" then "Ftr", then joins skip)
))
# The campground rooms 0x9f / 0xa0 (outdoor) also name "Ftr" in their room record's own module list (+0x10, the loop
# at the end of FUN_006a4530), and FUN_006a42e4 does not drop a name already requested: ModuleFtr was loaded twice.
# Leaving, the game unloaded the second copy, which reset every static-code import ModuleFtr resolves (to the
# unresolved stub) while the first copy stayed loaded for the town -> the next furniture actor whose vtable comes from
# ModuleFtr (profile 0xbc: furniture classes 1, 2, 0x34, 0x4e) crashed on its first virtual call (seen 2026-10-28).
# Patch A already requests Ftr there, so their own lists go.
for rec in (0x88a728, 0x88a73c):
    put(rec + 0x10, w(0), expect=w(u32(rec + 0x10)))

# --- B. Town scene manager lists gain BsFtrMgr (profile 0xEE) ---------------------------------
PAD = 0x944c40   # unused rodata tail padding (verified zero on disk and live)
LISTS = {
    0x88b524: [0x212,0x57,0xee,0x6c,0x186,0x112,0x11b,0x11c,0x11e,0x11d,0x26f,0x11f,0x121,0x68,0x203,0x58],
    0x88b564: [0x57,0xee,0x6c,0x186,0x112,0x11b,0x11c,0x11e,0x11d,0x26f,0x11f,0x121,0x68,0xf0,0x203,0x58],
}
for desc, ids in LISTS.items():
    cnt, ptr = struct.unpack_from("<II", orig, desc - BASE)
    assert cnt == (len(ids) - 1) << 16, hex(cnt)
    blob = b"".join(struct.pack("<HHI", i, 0, 0) for i in ids)
    put(PAD, blob, expect=bytes(len(blob)))
    put(desc, struct.pack("<II", len(ids) << 16, PAD))
    PAD += 0x90

# --- C. Enlarge the code-module heap ("DLLHeap") so Indoor + Ftr fit beside the outdoor set ------
# Thumb: movs r4,#0x37 ; lsls r4,r4,#15  (0x1B8000)  ->  movs r4,#0x54 (0x2A0000)
put(0x10004a, bytes([0x54, 0x24]), expect=bytes([0x37, 0x24]))

# --- G. Use the New 3DS memory the game leaves idle ---------------------------------------------
# The title runs in 124 MB mode but hard-codes a 49.7 MB device (linear) heap and puts the other
# ~64 MB in the regular heap, of which only 3.9 MB is ever used. Move 16 MB to the device heap,
# give 12 MB of it to StageHeap (which holds the furniture banks), and grow the 'NoDevice' arena
# by the amount DLLHeap grew so NetHeap still fits.
# 2026-10-28: the exheader asks for the New 3DS 178 MB mode (below, +~54 MB, all of it landing in the regular heap,
# which the game sizes from what is left); DEV_EXTRA 16 -> 32 MB and STAGE_EXTRA 12 -> 24 MB, for bigger furniture
# model banks (patch D2). The regular heap still keeps tens of MB idle in either mode.
DEV_EXTRA, STAGE_EXTRA, DLL_EXTRA = 0x3000000, 0x1800000, (0x54 - 0x37) << 15   # (+16 MB more for SystemHeap: patch D3)
assert DEV_EXTRA % 0x1000000 == 0
for lit in (0x11cc50, 0x11ca98):
    put(lit, w(0x31b8000 + DEV_EXTRA), expect=w(0x31b8000))
for ins in (0x11cbd4, 0x11cbfc):        # heap = avail - 0x3000000 - 0x1b8000  ->  avail - (0x3000000 + DEV_EXTRA) - 0x1b8000
    put(ins, w(0xE28004FD - DEV_EXTRA // 0x1000000), expect=w(0xE28004FD))
put(0x100318, w(0xeb8000 + STAGE_EXTRA), expect=w(0xeb8000))
put(0x11d444, w(0x3cd800 + DLL_EXTRA), expect=w(0x3cd800))
# 2D_UI_Heap (FUN_00569dd4, from SystemHeap: every 2D screen's archives and layouts, and the models they show, e.g. a
# letter's paper) 0x3b0000 -> 0x4b0000. With the mod's layouts (the debug menu box, kept built) it was full in town
# (one free block of 0x740 bytes, 5054 used): a letter's paper model could not load and letters opened as an empty
# grey screen. SystemHeap still had ~5 MB free in town.
put(0x616ec4, w(0xE3A0084B), expect=w(0xE3A0083B))                # mov r0, #0x3b0000 -> #0x4b0000
# graphicHeap (FUN_0011d670, literal 0x11d798 = 0x6af000): the "main memory" (FCRAM) area of the GL allocator
# (graphic::MemoryMgr area 0x10000). Custom furniture marks its vertex / index buffers for that area (location flag
# 0x10000 in the model file: bcres_writer.py) so their size is no longer bound by the banks' 20 KB / 5.5 KB VRAM
# heaps (patch D3, reverted). +8 MB from the device heap.
put(0x11d798, w(0x6af000 + 0x800000), expect=w(0x6af000))

# --- D2. Furniture model banks: 96000 bytes each (the literal BsFtrMgr's setup hands FUN_0031758c for every bank,
# StageHeap) caps a model file at about 94 KB; 0x40000 lets custom furniture be ~2.7x bigger (38 banks: +6.3 MB).
FTR_BANK = 0x40000
put(0x690a78, w(FTR_BANK), expect=w(96000))

# --- D. Furniture budget for town rooms -------------------------------------------------------
# Table 0x889308[room] is both the max furniture count and the number of 96000-byte model banks
# BsFtrMgr reserves. Stock value 38 (3.6 MB) only fits thanks to patch G; override with TOWN_FTR.
TOWN_FTR = int(os.environ.get("TOWN_FTR", "48"))       # 2026-11-10: 38 -> 48, what house rooms have (the slot array's size)
for room in (0x00, 0x5e, 0x5f):
    put(0x889308 + room * 4, struct.pack("<I", TOWN_FTR), expect=struct.pack("<I", 38))


# --- Shared helpers ------------------------------------------------------------------------------
# The mod only acts in village-type rooms (room flag 0x20: the town and its variants), not in every
# outdoor room (flag 4 also covers the island, main street and the campground).
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
def asm(src, addr, **kw):
    enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, addr)
    put(addr, bytes(enc), expect=bytes(len(enc)), **kw)
    return len(enc)
VILLAGE = next_cave()          # () -> r0 != 0 and flags NE when the current room is a village room
asm('''
    push {r4, lr}
    bl 0x2f74c8
    mov r1, r0
    mov r0, #0x20
    bl 0x2f74e0
    cmp r0, #0
    pop {r4, pc}
''', VILLAGE)
ISFTR = next_cave()            # r1 = item ID (mark ignored) -> flags LS when it can stand in a room; clobbers r1, r2
asm('''
    push {r0, r3, ip, lr}
    sub sp, sp, #8
    bic r1, r1, #0x8000        @ PLACED_MARK = item-ID bit 15 (set by "Display"; ID readers mask it off)
    str r1, [sp]               @ Item {id, flags 0}
    mov r0, sp
    bl 0x30b654                @ the game's own test: anything that can be placed in a room (furniture,
    add sp, sp, #8             @ villager pictures, gyroids, fossils, fish, bugs, art, ...)
    cmp r0, #0
    moveq r1, #1
    movne r1, #0
    cmp r1, #0                 @ Z (LS) when placeable, HI when not
    pop {r0, r3, ip, lr}
    bx lr
''', ISFTR)
def KASM(src, addr):
    return Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src.replace('VILLAGE_ADDR', hex(VILLAGE)).replace('ISFTR_ADDR', hex(ISFTR)), addr)

# --- F. Outdoors, only genuine furniture items become furniture actors --------------------------
# BsFtrMgr's startup scan (FUN_0068fbf0) spawns an actor for every room-displayable item in the
# current map grid; in town that includes seashells, fruit, etc. Filter by item ID when outdoors.
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
FILTER = next_cave()
src = '''
    push {r4, lr}
    mov r4, r0
    bl VILLAGE_ADDR
    mov r0, r4
    beq orig
    ldrh r1, [r4]
    tst r1, #0x8000        @ PLACED_MARK = item-ID bit 15 (set by "Display"; ID readers mask it off)
    beq no
    bl ISFTR_ADDR
    bhi no
orig:
    pop {r4, lr}
    b 0x30b654
no:
    mov r0, #0
    pop {r4, pc}
'''
enc, _ = KASM(src, FILTER)
put(FILTER, bytes(enc), expect=bytes(len(enc)))
put(0x68ffa8, w(br(0x68ffa8, FILTER, link=True)), expect=w(br(0x68ffa8, 0x30b654, link=True)))

# --- H. Draw town furniture in the rolling-world (drum) space ------------------------------------
# Outdoor models need matrices built by FUN_0052e294(out, pos, rotY). AcFtr's matrix builder
# FUN_00750a48(actor, outMtx, ...) only does that for campground rooms (flag 0x10000000) and adds
# campground grid offsets there. For other outdoor rooms (flag 4) build the drum matrix directly
# from the actor's position (+0x554/+0x564/+0x574) and yaw (+0x2e).
MTXHOOK = next_cave()
first = u32(0x750a48)
assert first & 0xFFFF0000 == 0xE92D0000, hex(first)      # push {...}
src = f'''
    push {{r0-r3, lr}}
    bl VILLAGE_ADDR
    beq orig                    @ not a village room: stock behaviour (indoor, campground)
    ldr r0, [sp]                @ actor
    ldr r3, [sp, #4]            @ out matrix
    sub sp, sp, #0x10
    add r1, r0, #0x500
    ldr r2, [r1, #0x54]
    str r2, [sp]
    ldr r2, [r1, #0x64]
    str r2, [sp, #4]
    ldr r2, [r1, #0x74]
    str r2, [sp, #8]
    bl 0xaf9060                 @ yaw: the actor's, or its table's plus its own for items on top (blob slot 22)
    mov r1, sp
    mov r0, r3
    bl 0x52e294
    add sp, sp, #0x10
    pop {{r0-r3, pc}}
orig:
    pop {{r0-r3, lr}}
    .word 0x{first:08x}         @ displaced first instruction
    b 0x750a4c
'''
# r4 is callee-saved and clobbered above: save/restore it too
src = src.replace("push {r0-r3, lr}", "push {r0-r4, lr}").replace("pop {r0-r3, pc}", "pop {r0-r4, pc}").replace("pop {r0-r3, lr}", "pop {r0-r4, lr}")
enc, _ = KASM(src, MTXHOOK)
put(MTXHOOK, bytes(enc), expect=bytes(len(enc)))
put(0x750a48, w(br(0x750a48, MTXHOOK)))

# --- I. Outdoor item menu: offer "Place in room" (option 0x16) next to "Drop" for furniture --------
# Builder FUN_0019b288 adds one option here (r8 = 0xF Drop outdoors). r4 = option count, r6 = item,
# fp = button array, sb/sl = per-option params, name buffer at sp+0x138.
MENUHOOK = next_cave()
assert u32(0x19bba8) == 0xE2844001        # add r4, r4, #1
src = '''
    add r4, r4, #1
    cmp r8, #0xf
    bne back                   @ only when the option just added was Drop
    bl VILLAGE_ADDR
    beq back                   @ only in village rooms
    bl 0x2fc900                @ more than one player in the session?
    cmp r0, #0
    bne back                   @ then not: others can't see or sync displayed furniture
    ldr r0, =0x94f310
    ldr r0, [r0]
    cmp r0, #0
    beq back                   @ ... that have a furniture manager (the prologue village has none)
    ldrh r1, [r6]
    bl ISFTR_ADDR
    bhi back
    mov r0, r6
    bl 0x303acc                @ wall-mounted item? (clobbers r0-r2 only)
    cmp r0, #0
    bne back                   @ those cannot stand on the ground
    add ip, sp, #4
    str sb, [sp]
    mov r0, #0x7e              @ private command code for outdoor Display
    stm ip, {r0, sl}
    add r0, fp, r4, lsl #5
    mov r3, #0
    mov r2, #0x16
    add r1, sp, #0x138
    bl 0x5e34c4
    add r4, r4, #1
back:
    b 0x19bbac
'''
enc, _ = KASM(src, MENUHOOK)
put(MENUHOOK, bytes(enc), expect=bytes(len(enc)))
put(0x19bba8, w(br(0x19bba8, MENUHOOK)))

# --- J. Selection handler: command 0x7e = put down (command 0) with PLACE_MODE set -----------------
MAILBOX_ = 0x944e00          # same mailbox the BsFtrMgr frame hook services
SELHOOK = next_cave()
assert u32(0x19e8b0) == 0xE350002A and u32(0x19e8b4) == 0xE1A05000   # cmp r0,#0x2a ; mov r5,r0
src = f'''
    ldr r1, =0x{MAILBOX_:x}
    mov r2, #0
    cmp r0, #0x7e
    ldreq r2, [r1, #16]        @ PLACE_MODE = the frame counter | 1 (blob/outdoor.c: it holds for 10 s)
    orreq r2, r2, #1
    moveq r0, #0
    str r2, [r1, #0x40]        @ (cleared by any other selection)
    cmp r0, #0x2a
    mov r5, r0
    b 0x19e8b8
'''
enc, _ = KASM(src, SELHOOK)
put(SELHOOK, bytes(enc), expect=bytes(len(enc)))
put(0x19e8b0, w(br(0x19e8b0, SELHOOK)))

# --- K. Map item setter FUN_00168868(x, y, layer, room, Item*): spawn on Display, despawn on overwrite
# blob/outdoor.c c_map_set (jump-table slot 66) runs first with the same arguments; then the stock setter.
SETHOOK = next_cave()
assert u32(0x168868) == 0xE92D41F0                                   # push {{r4-r8, lr}}
src = f'''
    push {{r0-r4, lr}}          @ 6 words: Item* (the 5th argument) is at [sp, #24]
    ldr r4, [sp, #24]
    sub sp, sp, #8
    str r4, [sp]
    bl 0x{0xAF9000 + 8 + 4 * 66:x}            @ c_map_set(x, y, layer, room, item)
    add sp, sp, #8
    pop {{r0-r4, lr}}
    push {{r4, r5, r6, r7, r8, lr}}
    b 0x16886c
'''
enc, _ = KASM(src, SETHOOK)
put(SETHOOK, bytes(enc), expect=bytes(len(enc)))
put(0x168868, w(br(0x168868, SETHOOK)))
print(f"hooks: sel {SELHOOK:#x}, set {SETHOOK:#x}+{len(enc):#x}")

# --- L. Outdoor pickup reaches displayed furniture -------------------------------------------------
# FUN_00677fd8's outdoor branch calls FUN_00660a4c(player, -1, -1, 0, 0, queryOnly) which looks at the
# tile right in front of the player; furniture collision keeps the player too far away. Use the
# furniture-in-front search (FUN_00691210) first, then the occupancy grid, and for a displayed piece run
# the real indoor pickup (player state 0x43: the piece shrinks away and goes to the pockets with its
# customisation; the actor's destructor clears its footprint). Pockets full: the indoor message, no change.
# (now compiled C: blob/layer1.c c_pick, slot 23 — also handles items on top of furniture)
assert u32(0x67824c) == br(0x67824c, 0x660a4c, link=True)
put(0x67824c, w(br(0x67824c, 0xAF9008 + 4 * 23, link=True)))

# --- M. Let the indoor grab/push/pull/rotate logic run for outdoor furniture ----------------------
# FUN_005b4724 = "furniture in this room may be rearranged". Open the two actor-side gates
# (FUN_004e1080, FUN_004e7208) for outdoor rooms, and run AcFtr's ModuleIndoor interaction state
# machine (called from FUN_00575d4c only when the room has flag 8) outdoors as well.
GATE = next_cave()
src = '''
    push {r4, lr}
    bl 0x5b4724
    cmp r0, #0
    popne {r4, pc}
    pop {r4, lr}
    b VILLAGE_ADDR
'''
enc, _ = KASM(src, GATE)
put(GATE, bytes(enc), expect=bytes(len(enc)))
for site in (0x4e1098, 0x4e7220):
    put(site, w(br(site, GATE, link=True)), expect=w(br(site, 0x5b4724, link=True)))
FLAG8OR4 = next_cave()
src = '''
    push {r4, lr}
    mov r4, r1
    bl 0x2f74e0                 @ original test (r0 = 8)
    cmp r0, #0
    popne {r4, pc}
    mov r0, #0x20               @ ... or a village room
    mov r1, r4
    bl 0x2f74e0
    pop {r4, pc}
'''
enc, _ = KASM(src, FLAG8OR4)
put(FLAG8OR4, bytes(enc), expect=bytes(len(enc)))
put(0x575db8, w(br(0x575db8, FLAG8OR4, link=True)), expect=w(br(0x575db8, 0x2f74e0, link=True)))

# --- O. Grab start no longer requires the player's "indoor" bit ------------------------------------
# player+0x174 bit0 mirrors room flag 8 (set at 0x66b3e8). The grab-start test in the idle update
# (FUN_0067c9a8) and in FUN_00764500 both require it; the room gate (patch N) already limits where
# grabbing is allowed, so drop the bit test in these two places only.
NOP = 0xE320F000
put(0x67ca78, w(NOP), expect=w(br(0x67ca78, 0x67caec, cond=0)))
put(0x764524, w(NOP), expect=w(br(0x764524, 0x7645ec, cond=0)))

# --- P. Outdoors, grabbing does not need the "pressing against furniture" bit ---------------------
# FUN_00764500 also requires player+0x8c7 bit0, which the indoor movement code maintains and which
# stays 0 in town. Outdoors accept the grab whenever a furniture actor is found in front.
TOUCH = next_cave()
assert u32(0x764538) == 0xE2100001            # ands r0, r0, #1
src = '''
    ands r0, r0, #1
    bxne lr
    b VILLAGE_ADDR
'''
enc, _ = KASM(src, TOUCH)
put(TOUCH, bytes(enc), expect=bytes(len(enc)))
put(0x764538, w(br(0x764538, TOUCH, link=True)))

# --- Q. The shared "furniture can be handled in this room" gate -------------------------------------
# The same inline test (room flags 0x80/0x40, own house, ..., else flag 0x20000000) ends
# FUN_004e0f68 (grab allowed), FUN_004e1768 (player's grab-target record) and FUN_006934a0 (the
# manager's per-frame target tracking). Make its final flag test also pass for outdoor rooms, and drop
# the indoor-bit test at the top of FUN_0066a554, which starts state 0x62 from the idle state.
for site in (0x4e1060, 0x4e1868, 0x693504):
    put(site, w(br(site, FLAG8OR4, link=True)), expect=w(br(site, 0x2f74e0, link=True)))
put(0x66a588, w(NOP), expect=w(br(0x66a588, 0x66a600, cond=0)))

# --- R. A-button handler: try the furniture grab outdoors too --------------------------------------
# FUN_0067bec0 only calls FUN_0066a554 (start grab, state 0x62) on its indoor branch (player+0x174
# bit1 clear). At the start of the outdoor branch try the grab first; fall through if nothing to grab.
AHOOK = next_cave()
assert u32(0x67bf10) == 0xE5D50001            # ldrb r0, [r5, #1]
src = '''
    mov r0, r4
    mov r1, r7
    bl 0x66a554
    cmp r0, #0
    bne grabbed
    ldrb r0, [r5, #1]
    b 0x67bf14
grabbed:
    mov r0, #1
    add sp, sp, #0x20
    pop {r4, r5, r6, r7, r8, pc}
'''
enc, _ = KASM(src, AHOOK)
put(AHOOK, bytes(enc), expect=bytes(len(enc)))
put(0x67bf10, w(br(0x67bf10, AHOOK)))

# --- S. Commit furniture moves to the map outdoors ----------------------------------------------
# AcFtr removes itself from / writes itself to the current map through FUN_004e6f74 (clear footprint)
# and FUN_004e5924 (write footprint). Both start with "room must have flag 8" (the writer also accepts
# the campground flag). Accept outdoor rooms as well.
for site in (0x4e5944, 0x4e6f94):
    put(site, w(br(site, FLAG8OR4, link=True)), expect=w(br(site, 0x2f74e0, link=True)))

# --- T. Load the indoor character animations outdoors ----------------------------------------------
# FUN_006e4e80 loads HumanAnim packs per room; flag 8 selects pack 1 "Indoor" (push/pull/rotate
# furniture) and pack 9 "AutoCampOrIndoor". Treat outdoor rooms the same for that test.
ANIM_SITE = 0x6e4f88
if os.environ.get("ANIM", "1") == "1":
    put(ANIM_SITE, w(br(ANIM_SITE, FLAG8OR4, link=True)), expect=w(br(ANIM_SITE, 0x2f74e0, link=True)))

# --- U. No leaf under displayed furniture ---------------------------------------------------------
# FUN_0058faa0 sets up the static ground-item object for a tile (item copy at obj+0x64, model wrapper
# at obj+0x58). For an item carrying PLACED_MARK in an outdoor room, shrink it to nothing.
if os.environ.get("LEAF", "0") == "1":
    LEAFHOOK = next_cave()
    src = """
        push {r4, lr}
        mov r4, r0
        bl 0x58f81c
        ldrh r1, [r4, #0x64]
        tst r1, #0x8000
        beq out
    bl ISFTR_ADDR
    bhi out
    bl VILLAGE_ADDR
        beq out
        sub sp, sp, #0x10
        mov r0, #0
        str r0, [sp]
        str r0, [sp, #4]
        str r0, [sp, #8]
        add r0, r4, #0x58
        mov r1, sp
        bl 0x4ee3e8                 @ set model scale (clamped to a tiny minimum by the game)
        add sp, sp, #0x10
    out:
        pop {r4, pc}
    """
    enc, _ = KASM(src, LEAFHOOK)
    put(LEAFHOOK, bytes(enc), expect=bytes(len(enc)))
    put(0x58fc14, w(br(0x58fc14, LEAFHOOK, link=True)), expect=w(br(0x58fc14, 0x58f81c, link=True)))


# --- V. Rotation bits are not "watered"/"buried" on displayed furniture -----------------------------
# Furniture keeps its facing in item flags bits 14-15 (FUN_0076936c). Outdoors those bits mean
# watered (14) and buried (15). For items carrying PLACED_MARK make the readers report "no" and the
# setters/clearers leave the bits alone.
if os.environ.get("ROTBITS", "1") == "1":
    for fn, tail in ((0x2fcb9c, "ldrh r0, [r0, #2]\n lsr r0, r0, #15\n bx lr"),          # isBuried
                     (0x2fd000, "ldrh r0, [r0, #2]\n lsl r0, r0, #17\n lsr r0, r0, #31\n bx lr")):  # isWatered
        assert u32(fn) == 0xE1D000B2
        cave = next_cave()
        # isBuried answers "yes" to the town-rating count (Thumb caller, lr = 0x2fafed) so displayed
        # furniture is not counted as a dropped item there
        yes = "ldr r1, =0x2fafed\n cmp lr, r1\n moveq r0, #1\n bxeq lr\n " if fn == 0x2fcb9c else ""
        enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm("ldrh r1, [r0]\n tst r1, #0x8000\n beq stock\n " + yes + "mov r0, #0\n bx lr\n stock:\n " + tail, cave)
        put(cave, bytes(enc), expect=bytes(len(enc)))
        put(fn, w(br(fn, cave)))
    for fn in (0x2fe3fc, 0x6bbbbc, 0x2ff800, 0x6b9b5c):    # set/clear watered, set/clear buried
        assert u32(fn) == 0xE1D020B2                       # ldrh r2, [r0, #2]
        cave = next_cave()
        enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(f"ldrh r1, [r0]\n tst r1, #0x8000\n bxne lr\n ldrh r2, [r0, #2]\n b {fn + 4:#x}", cave)
        put(cave, bytes(enc), expect=bytes(len(enc)))
        put(fn, w(br(fn, cave)))



# --- W. No ground-item object under displayed furniture --------------------------------------------
# FUN_0059dab8 builds the ground object (leaf) for a tile; for the campground (flag 0x10000000) it skips
# tiles holding furniture. Do the same for marked items in village rooms. r5 = the map tile.
LEAFSKIP = next_cave()
asm(f'''
    push {{r4, lr}}
    bl 0x2f74e0                 @ stock campground test
    cmp r0, #0
    popne {{r4, pc}}
    bl {VILLAGE:#x}
    ldrhne r0, [r5]
    andne r0, r0, #0x8000       @ PLACED_MARK
    pop {{r4, pc}}
''', LEAFSKIP)
put(0x59dbe4, w(br(0x59dbe4, LEAFSKIP, link=True)), expect=w(br(0x59dbe4, 0x2f74e0, link=True)))
# A move commit clears the old footprint through FUN_004e6f74, which gave up after its layer-1 clear
# failed (the town has no layer 1) and so never refreshed the vacated tile's ground object.
put(0x4e7118, w(br(0x4e7118, 0x4e7138, cond=0)), expect=w(br(0x4e7118, 0x4e71ec, cond=0)))

# --- X. Switching furniture on/off (lamps, TVs, ...) works in village rooms ---------------------------
for site in (0x4e8378, 0x4e8474, 0x4e8d98, 0x4e7e98, 0x4e8cd4):
    put(site, w(br(site, FLAG8OR4, link=True)), expect=w(br(site, 0x2f74e0, link=True)))

# --- Y. Lost & Found never keeps PLACED_MARK ---------------------------------------------------------
# FUN_006b9924 (flags &= 0x3fff) is only used when an item is moved to the Lost & Found, e.g. when a
# building is placed over it.
assert u32(0x6b9924) == 0xE1D010B2
LOSTHOOK = next_cave()
asm('''
    ldrh r1, [r0]
    bic r1, r1, #0x8000
    strh r1, [r0]
    ldrh r1, [r0, #2]
    b 0x6b9928
''', LOSTHOOK)
put(0x6b9924, w(br(0x6b9924, LOSTHOOK)))

# --- Z. "Bump" sound when a push/pull/rotate is refused ----------------------------------------------
# ModuleIndoor asks FUN_005b4724 (rearrangeable room?) before playing it; it is the module's only use of
# that function. Answer yes to callers outside the main executable when in a village room.
assert u32(0x5b4728) == 0xE92D4070            # push {r4, r5, r6, lr}
BUMP = next_cave()
asm(f'''
    cmp lr, #0x840000
    blo stock
    push {{r0, lr}}
    bl {VILLAGE:#x}
    pop {{r0, lr}}
    movne r0, #1
    bxne lr
stock:
    push {{r4, r5, r6, lr}}
    b 0x5b472c
''', BUMP)
put(0x5b4728, w(br(0x5b4728, BUMP)))


# --- AA. Lamps and other light furniture change their lit/unlit look in village rooms -----------------
# AcFtr's per-frame material fade (FUN_00570544) only runs where FUN_00693410 says the room has house
# lighting. Run it in village rooms too, but keep the room-light calls that follow it house-only.
LAMPGATE = next_cave()
asm(f'''
    push {{r4, lr}}
    bl 0x693410
    cmp r0, #0
    popne {{r4, pc}}
    pop {{r4, lr}}
    b {VILLAGE:#x}
''', LAMPGATE)
put(0x5705ac, w(br(0x5705ac, LAMPGATE, link=True)), expect=w(br(0x5705ac, 0x693410, link=True)))
LAMPSET = next_cave()
asm('''
    push {r4, lr}
    bl 0x6a98b0
    movs r4, r0
    blne 0x693410
    pop {r4, pc}
''', LAMPSET)
put(0x57061c, w(br(0x57061c, LAMPSET, link=True)), expect=w(br(0x57061c, 0x6a98b0, link=True)))

# --- AB. Furniture touch sounds in village rooms ------------------------------------------------------
# Most furniture sounds (sequence file 626) are only in the sound groups loaded for house rooms. When the
# town's sound groups are requested, also load that file into the idle slot 2.
if os.environ.get("SNDHOOK", "0") == "1":
    SNDLOAD = next_cave()
    asm(f'''
        push {{r4, r5, lr}}
        mov r4, r0
        bl 0x2bc94c
        mov r5, r0
        bl {VILLAGE:#x}
        beq sdone
        mov r0, r4
        mov r1, #2
        bl 0x71d2e4
        cmp r0, #0
        moveq r0, r4
        ldreq r1, sndid
        moveq r2, #2
        bleq 0x2bc94c
    sdone:
        mov r0, r5
        pop {{r4, r5, pc}}
    sndid:
        .word 0x1000834
    ''', SNDLOAD)
    put(0x6b24ec, w(br(0x6b24ec, SNDLOAD)), expect=w(br(0x6b24ec, 0x2bc94c)))


# --- AC. Title-screen "Change my look" events + character preview -------------------------------------
# Dialogue flows run event 7 through FUN_0029d960, which calls the talk recept's virtual +0x140 with
# r1 = the node's first parameter. Stock flows only use small values; the modified SYS_Start flow
# (tools/build_title.py) sends field<<8 | value:
#   1 face, 2 eye colour, 3 tan, 6 hair colour -> write that byte into the selected player's save block
#   4 show the preview, 5 hide it, 7 / 8 next / previous face
# The preview is the game's own player look-alike NPC (AcNpcDemoDollPlayer, profile 0x189), spawned under
# BsNpcMgr from the save block; it reads the look only when built, so every change respawns it.
# This code lives in a second cave: a block of unreferenced copy routines (see work/findings/v11_sites.md).
PV = 0x944e60                 # +0 doll actor, +4 its BsNpcMgr, +8 spawn arg {2,0,-,save*}, +0x10 pos, +0x1c rot
put(PV, struct.pack("<IIII3f", 0, 0, 2, 0, 300.0, 0.0, 448.0) + bytes(8), expect=bytes(0x24))
CAVE2_LO, CAVE2_HI = 0x14e330, 0x14e6f8      # (the smaller block 0x14e148-0x14e314 is free again)
assert u32(0x29da14) == 0xE12FFF33            # blx r3
src = f'''
    b look                      @ +0: event-7 hook
    b tick                      @ +4: the doll's per-frame execute (vtable slot)
look:
    cmp r1, #0x100
    bxlo r3                     @ stock events: the original virtual call
    push {{r4, r5, r6, lr}}
    mov r6, r1
    ldr r4, =0x{PV:x}
    lsr r5, r6, #8              @ field
    cmp r5, #5
    beq hide
    cmp r5, #4
    beq show
    bl 0x2fb94c                 @ selected player's save block
    cmp r0, #0
    beq ret
    cmp r5, #7
    blo setval
    ldrb r1, [r0, #6]           @ 7 / 8: next / previous face (12 of them, wrapping)
    addeq r1, r1, #1
    subne r1, r1, #1
    cmp r1, #12
    moveq r1, #0
    cmp r1, #0
    movlt r1, #11
    mov r5, #6
    b store
setval:
    cmp r5, #6
    moveq r5, #0                @ hair colour +5, face +6, eye colour +7, tan +8
    add r5, r5, #5
    and r1, r6, #0xff
store:
    strb r1, [r0, r5]
    ldr r2, =0x944e84           @ remember the look: starting the game re-reads the save file over it
    str r0, [r2]                @ +0 whose block
    ldr r3, [r0, #4]
    str r3, [r2, #4]            @ +4 hair style / hair colour / face / eye colour
    ldrb r3, [r0, #8]
    strb r3, [r2, #8]           @ +8 tan
    ldr r0, [r4]
    cmp r0, #0
    beq ret                     @ no preview showing
show:
    bl dohide
    ldr r5, =0x950148
    ldr r5, [r5]                @ BsNpcMgr
    cmp r5, #0
    beq ret
    bl 0x2fb94c
    cmp r0, #0
    beq ret
    str r0, [r4, #0xc]
    sub sp, sp, #8
    add r0, r4, #0x1c
    str r0, [sp]                @ rot*
    ldr r0, =0x887220
    ldrh r0, [r0]               @ profile id of AcNpcDemoDollPlayer
    mov r1, r5
    add r2, r4, #8
    add r3, r4, #0x10
    bl 0x57b9dc                 @ spawn (profile, parent, arg*, pos*, rot*)
    add sp, sp, #8
    str r0, [r4]
    str r5, [r4, #4]
    mov r1, #1
    strb r1, [r4, #0x22]        @ phase 1: spin in as soon as it is alive
    b ret
hide:
    bl hidestep                 @ 1 = gone, 2 = still spinning out: run this event again next frame
    pop {{r4, r5, r6, pc}}
ret:
    mov r0, #1
    pop {{r4, r5, r6, pc}}
dohide:
    push {{r5, lr}}
    ldr r5, =0x950148
    ldr r5, [r5]
    ldr r0, [r4]
    ldr r1, [r4, #4]
    mov r2, #0
    str r2, [r4]
    cmp r0, #0
    popeq {{r5, pc}}
    cmp r1, r5
    popne {{r5, pc}}            @ spawned under another (dead) manager: just forget it
    ldr r1, [r0]
    ldr r2, =0x8f3b4c
    cmp r1, r2
    bleq 0x5204b0               @ still our doll: delete it
    pop {{r5, pc}}

@ --- appear / vanish like the player's clothes change: animation 0x16 (menu_change1), smoke puff, sound ---
tick:                           @ r0 = doll actor; replaces AcNpcDemoDollPlayer's execute (0x2c4c38)
    push {{r4, r5, r6, lr}}
    mov r4, r0
    bl 0x2c4c38                 @ stock execute first (its first run resets the animation)
    ldr r5, =0x{PV:x}
    ldr r0, [r5]
    cmp r0, r4
    bne tout                    @ not our preview doll
    ldrb r6, [r5, #0x22]
    cmp r6, #1
    bne t2
    mov r0, r4
    bl spin
    mov r6, #2
    b tset
t2:
    cmp r6, #2
    bne tout
    add r0, r4, #0xb00
    add r0, r0, #0x24
    mov r1, #0
    bl 0x70acac                 @ current frame -> s0
    vmov r0, s0
    ldr r1, =0x41b80000         @ 23.0: the stock clothes change leaves the animation here (its tail is a
    cmp r0, r1                  @ look-at-yourself pose) and blends to idle over 14 frames
    blt tout
    add r0, r4, #0xb00
    add r0, r0, #0x24
    add r1, r4, #0x800
    ldrh r1, [r1, #0x30]        @ back to the doll's idle animation, looping
    mov r2, #1
    mov r3, #0
    ldr ip, =0x41600000         @ 14.0
    bl anim
    mov r6, #0
tset:
    strb r6, [r5, #0x22]
tout:
    mov r0, #2
    pop {{r4, r5, r6, pc}}
anim:                           @ r0 model, r1 id, r2 loop mode, r3 flags, ip = blend frames (float bits)
    push {{r3, lr}}
    vmov s2, ip
    vmov s3, ip
    vmov s4, ip
    mov ip, #0
    str ip, [sp]
    vmov s0, ip
    mov ip, #0x3f800000
    vmov s1, ip
    bl 0x1ce548
    pop {{r3, pc}}
spin:                           @ r0 = doll actor
    push {{r4, r5, lr}}
    sub sp, sp, #0x34
    mov r5, r0
    add r4, r0, #0xb00
    add r4, r4, #0x24           @ its PlayerModel
    mov r0, r4
    mov r1, #0x16
    mov r2, #0
    mov r3, #0xf
    mov ip, #0
    bl anim
    mov r0, r4
    mov r1, sp
    ldr r2, [r4, #0xa0]
    mov r3, #0
    bl 0x70ab44                 @ joint matrix for the effect
    cmp r0, #0
    movne r0, #6
    movne r1, sp
    movne r2, #0
    blne 0x20758c               @ smoke puff
    add r0, r5, #0x9b0
    add r0, r0, #4
    ldr r1, =0x1000530
    bl 0x1c0c54                 @ sound
    add sp, sp, #0x34
    pop {{r4, r5, pc}}
hidestep:                       @ r4 = PV. Returns 1 when the doll is gone, 2 to be called again next frame
    push {{r5, lr}}
    ldr r0, [r4]
    cmp r0, #0
    beq hdel
    ldr r1, [r4, #4]
    ldr r2, =0x950148
    ldr r2, [r2]
    cmp r1, r2
    bne hdel
    ldr r1, [r0]
    ldr r2, =0x8f3b4c
    cmp r1, r2
    bne hdel
    ldrb r1, [r4, #0x22]
    cmp r1, #3
    beq hwait
    cmp r1, #1
    beq hdel                    @ never became visible: delete at once
    bl spin
    mov r1, #3
    strb r1, [r4, #0x22]
    b hagain
hwait:
    add r0, r0, #0xb00
    add r0, r0, #0x24
    mov r1, #0
    bl 0x70acac                 @ current animation frame -> s0
    vmov r0, s0
    ldr r1, =0x41100000         @ 9.0: where the real clothes change swaps the outfit, under the smoke
    cmp r0, r1
    blt hagain
hdel:
    bl dohide
    mov r0, #0
    strb r0, [r4, #0x22]
    mov r0, #1
    pop {{r5, pc}}
hagain:
    mov r0, #2
    pop {{r5, pc}}
'''
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, CAVE2_LO)
assert CAVE2_LO + len(enc) <= CAVE2_HI, hex(len(enc))
put(CAVE2_LO, bytes(enc))
put(0x8f3b70, w(CAVE2_LO + 4), expect=w(0x2c4c38))     # AcNpcDemoDollPlayer vtable +0x24 (execute)
print(f"second cave: {len(enc):#x} of {CAVE2_HI-CAVE2_LO:#x} bytes")
# "I'm ready" runs a save task that reloads garden_plus.dat, calls this post-load callback (FUN_005264e0),
# applies fix-ups and writes the file back. Put the remembered look back right after the reload, so the
# stock write stores it. One-shot, and only if the same player block is still the selected one.
assert u32(0x526520) == 0xE3A00001 and u32(0x526524) == 0xE8BD8010     # mov r0,#1 ; pop {r4,pc}
REAPPLY = next_cave()
asm('''
    ldr r2, =0x944e84
    ldr r0, [r2]
    mov r3, #0
    str r3, [r2]
    cmp r0, #0
    beq out
    ldr r1, =0xaaf14c
    ldr r1, [r1]
    cmp r0, r1
    bne out
    ldr r3, [r2, #4]
    str r3, [r0, #4]
    ldrb r3, [r2, #8]
    strb r3, [r0, #8]
out:
    mov r0, #1
    pop {r4, pc}
''', REAPPLY)
put(0x526520, w(br(0x526520, REAPPLY)))


# --- AD. Debug item giver: bottom-left tab opens the storage screen listing every item -----------------
# The bottom-screen tab bar (BsMenuTab) has a side tab in the bottom-left corner (button 5) that the game
# only shows online. Show it always and make it open the house-storage screen (menu 0x89) instead of the
# online "people here" list, through the same request the dresser uses. When opened from that tab, the storage screen's data source (vtable of
# ChangeStockWarehouse) serves a generated list of every item instead of the player's storage: four tabs
# of item categories, taking an item leaves it in the list, items dropped onto the list are discarded.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_items                                      # custom furniture IDs (patch AF), listed first in tab 0
import json
BLOB_SYMS = {k: int(v, 16) for k, v in json.load(open(r"C:/Projects/acnl-outdoor-furniture/work/blob_symbols.json")).items()}
DBG = 0x944e90               # +0 u8 flag "storage opened from the debug tab", +4 10 scratch Items
DBG_PAGES = int(os.environ.get("DBG_PAGES", "180"))
put(DBG, bytes(0x2c), expect=bytes(0x2c))
assert struct.unpack_from("<B", orig, 0x85376c + 5 - BASE)[0] == 7
put(0x85376c + 5, bytes([0x89]))                                  # tab 5 -> menu 0x89 (storage)
put(0x6d5014, w(br(0x6d5014, 0xAF9008 + 4 * 27, link=True)), expect=w(br(0x6d5014, 0x300904, link=True)))   # tab 5 shown: online, or debug mode (blob c_tab5_shown)
CAVE3 = 0x14e148
assert u32(0x6d2ff4) == 0xE3A01000                                # mov r1,#0 (stock storage button)
src = f'''
    b 0x6d1ffc                  @ +0  (unused)
    b clrflag                   @ +4  from the stock storage button (0x6d2ff4)
    b pages                     @ +8  vtable word 0x8f472c
    b get                       @ +12 vtable word 0x8f4740
    b set                       @ +16 vtable word 0x8f4744
    b empty                     @ +20 vtable word 0x8f474c
clrflag:
    ldr r2, =0x{DBG:x}
    mov r3, #0
    strb r3, [r2]
    mov r1, #0
    b 0x6d2ff8
pages:
    ldr r2, =0x{DBG:x}
    ldrb r2, [r2]
    cmp r2, #0
    beq 0x31ccd0
    push {{r4, lr}}
    mov r4, r0
    bl 0x31ccd0
    add r0, r4, #0x1800
    mov r1, #{DBG_PAGES}
    str r1, [r0, #0x70]         @ page count
    pop {{r4, pc}}
set:
    ldr r3, =0x{DBG:x}
    ldrb r3, [r3]
    cmp r3, #0
    beq 0x31cc54
    bx lr                       @ writes into the list are discarded
empty:
    ldr r3, =0x{DBG:x}
    ldrb r3, [r3]
    cmp r3, #0
    beq 0x31c9c4
    mvn r0, #0                  @ no free slot in the list
    bx lr
get:
    ldr r2, =0x{DBG:x}
    ldrb r2, [r2]
    cmp r2, #0
    beq 0x723c68
    push {{r4, r5, r6, r7, r8, lr}}
    mov r4, r0
    ldr r2, [r0]
    ldr r2, [r2, #0x28]
    blx r2                      @ slot on this page (0..9), as the stock getter does
    mov r8, r0
    add r1, r4, #0x1800
    ldr r6, [r1, #0x5c]         @ tab
    add r2, r4, r6, lsl #2
    add r2, r2, #0x1800
    ldr r5, [r2, #0x60]
    sub r5, r5, #1              @ page (0-based)
    add r5, r5, r5, lsl #2
    add r5, r8, r5, lsl #1      @ k = page * 10 + slot
    adr r7, tabs
    ldrb r0, [r7, r6]
    add r7, r7, r0              @ this tab's category list
    ldr r6, =0x7ffe             @ empty unless found
gnext:
    ldrb r0, [r7], #1
    cmp r0, #0xff
    beq gdone
    cmp r0, #0xfe               @ 0xfe: the custom furniture found at boot, in slot order (blob/items.c)
    bne gstock
    mov r0, r5
    bl {0xAF9008 + 4 * 55:#x}       @ blob jump table slot 55: custom_id_at -> id, or -(pieces found)
    cmp r0, #0
    movgt r6, r0
    bgt gdone
    add r5, r5, r0              @ past the pieces: index into the next category
    b gnext
gstock:
    bl 0x5359fc                 @ category record: +0 first id, +4 count
    ldr r1, [r0, #4]
    cmp r5, r1
    subhs r5, r5, r1
    bhs gnext
    ldrh r6, [r0]
    add r6, r6, r5
gdone:
    ldr r0, =0x{DBG + 4:x}
    lsl r6, r6, #16
    lsr r6, r6, #16             @ id, flags 0
    str r6, [r0, r8, lsl #2]
    add r0, r0, r8, lsl #2
    pop {{r4, r5, r6, r7, r8, pc}}
    .ltorg
tabs:
    .byte 4, {4 + 3}, {4 + 3 + 12}, {4 + 3 + 12 + 25}
    .byte 0xfe, 0x5, 0xff
    .byte 0x6, 0x7, 0x8, 0x9, 0xa, 0xb, 0xc, 0xd, 0x19, 0x3, 0x4, 0xff
    .byte 0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2a, 0x2b, 0x2c, 0x2d, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3a, 0x3b, 0x3c, 0x3d, 0x3e, 0x3f, 0x40, 0xff
    .byte 0x1, 0x2, 0xe, 0xf, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e, 0x1f, 0x20, 0x21, 0x22, 0x23, 0x2e, 0x2f, 0x30, 0x31, 0x32, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4a, 0x4b, 0x4c, 0x4d, 0x4e, 0x4f, 0x50, 0x51, 0x52, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x5a, 0x5b, 0x5c, 0x5d, 0x5e, 0x5f, 0x60, 0x61, 0x62, 0xff
'''
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, CAVE3)
assert CAVE3 + len(enc) <= 0x14e314, hex(len(enc))
put(CAVE3, bytes(enc))
# The tab bar waits for the menu it opened to report "entering" / "in" (MENU_FLAGS 0x94fd58 bits 8 and
# 0x10) and later "gone" (both cleared). The storage screen was built for the in-house button and never
# reports, so do it for it: set the bits when the tab's request is accepted, clear them when it is destroyed.
TABIO = 0x14e670             # rest of the dead block after patch AC
src = f'''
req:                            @ from the tab bar's open request (0x6d701c): r0 = menu id, r1 = 1
    cmp r0, #0x89
    bne 0x6d1ffc
    push {{r4, lr}}
    bl 0x6d1ffc
    ldr r1, =0x{DBG:x}
    strb r0, [r1]               @ debug list on while this storage screen lives
    cmp r0, #0
    ldrne r1, =0x94fd58
    ldrne r2, [r1]
    orrne r2, r2, #0x18
    strne r2, [r1]
    pop {{r4, pc}}
close:                          @ BsMenuChest destroy (vtable word 0x8eb8bc)
    push {{r4, lr}}
    bl 0x1c3c90
    ldr r1, =0x{DBG:x}
    ldrb r2, [r1]
    cmp r2, #0
    movne r2, #0
    strbne r2, [r1]
    ldrne r1, =0x94fd58
    ldrne r2, [r1]
    bicne r2, r2, #0x18         @ tell the tab bar the menu is gone
    strne r2, [r1]
    pop {{r4, pc}}
'''
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, TABIO)
assert TABIO + len(enc) <= 0x14e6f8, hex(len(enc))
put(TABIO, bytes(enc))
# the request itself is now made by the compiled code (blob c_tab_req: storage list or catalog), slot 6
put(0x6d701c, w(br(0x6d701c, 0xAF9008 + 4 * 6, link=True)), expect=w(br(0x6d701c, 0x6d1ffc, link=True)))
put(0x8eb8bc, w(TABIO + 0x30), expect=w(0x1c3c90))      # "close" label
put(0x6d2ff4, w(br(0x6d2ff4, CAVE3 + 4)))
for i, vt in enumerate((0x8f472c, 0x8f4740, 0x8f4744, 0x8f474c)):
    # pages and get go through the compiled code first (search-result mode, blob slots 11/12)
    put(vt, w((0xAF9008 + 4 * 11, 0xAF9008 + 4 * 12, CAVE3 + 16, CAVE3 + 20)[i]), expect=w((0x31ccd0, 0x723c68, 0x31cc54, 0x31c9c4)[i]))
print(f"debug item giver cave: {len(enc):#x} of {0x14e314 - CAVE3:#x} bytes")


# --- AE. Compiled code ("blob") ------------------------------------------------------------------------
# A replacement exheader.bin enlarges the BSS by BLOB_SIZE, which gives a zero-filled region at 0xAF9000
# that the game's startup code never touches. The game maps its code modules right after its image; move
# that base up by the same amount. At boot (the Item.bin loader stage) a small loader reads
# romfs:/Vins/debug.bin (built by tools/build_blob.py from blob/*.c) into the region once and calls its
# init. IPS hooks then branch into the blob's jump table.
import json
BLOB, BLOB_SIZE = 0xAF9000, 0x180000          # 1.5 MB (custom furniture tables, pattern pages)
for lit in (0x12dd48, 0x135a88, 0x13e270, 0x34c670):
    put(lit, w(BLOB + BLOB_SIZE), expect=w(BLOB))
JT = lambda n: BLOB + 8 + 4 * n          # jump-table slot n (blob/start.S)
BOOT = 0x14df98                          # dead block C (0x14df98-0x14e12c), see work/findings/v11_sites.md
assert u32(0x3050e8) == br(0x3050e8, 0x53579c)
src = f"""
    push {{r4, lr}}
    ldr r4, ={BLOB:#x}
    ldr r0, [r4]
    ldr r1, =0x534e4956         @ 'VINS': already loaded
    cmp r0, r1
    beq done
    sub sp, sp, #16             @ file holder {{heap, buf, size, owned}}, must start zeroed
    mov r0, #0
    str r0, [sp]
    str r0, [sp, #4]
    str r0, [sp, #8]
    str r0, [sp, #12]
    bl 0x3045a8                 @ heap the game's own data files are read with
    mov r2, r0
    mov r0, sp
    adr r1, path
    mov r3, #0x20
    bl 0x125b38                 @ read romfs file -> holder
    cmp r0, #0
    beq fail
    ldr r1, [sp, #4]
    ldr r2, [sp, #8]
    ldr r3, ={BLOB_SIZE:#x}
    cmp r2, r3
    movhi r2, r3
    add r2, r2, #3              @ whole words (the copy runs from the end down to offset 0)
    bic r2, r2, #3
copy:
    subs r2, r2, #4
    ldrge r3, [r1, r2]
    strge r3, [r4, r2]
    bgt copy
    ldr r0, [sp]
    ldr r1, [sp, #4]
    ldr r3, [r0]
    ldr r3, [r3, #0x1c]
    blx r3                      @ free the temporary buffer
    ldr r0, [r4]
    ldr r1, =0x534e4956
    cmp r0, r1
    bleq {JT(0):#x}             @ blob init
fail:
    add sp, sp, #16
done:
    pop {{r4, lr}}
    b 0x53579c                  @ the Item.bin loader this hook stands in front of
path:
    .asciz "Vins/debug.bin"
    .align 2
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, BOOT)
assert BOOT + len(enc) <= 0x14e12c, hex(len(enc))
put(BOOT, bytes(enc))
put(0x3050e8, w(br(0x3050e8, BOOT)))
put(0x8f8654, w(JT(1)), expect=w(0x68d0a4))                      # AcPlayer execute -> blob tick
put(0x20c198, w(br(0x20c198, JT(2), link=True)), expect=w(br(0x20c198, 0x20c03c, link=True)))   # daily tan
print(f"blob loader: {len(enc):#x} bytes at {BOOT:#x}")
# Debug menu (blob/main.c): the Debug tab opens a choice window instead of going straight to the item list,
# the choice result hook sees all six options, and the player's move/collision call can switch to a copy
# with collision off (walk through walls).
assert u32(0x6d54d0) == 0xE59F0468                                # ldr r0, =0x94fd88
put(0x6d54d0, w(br(0x6d54d0, JT(3))))
put(0x8f8770, w(JT(4)), expect=w(0x2fabd8))
for site in (0x68d144, 0x6897ec, 0x689820):
    put(site, w(br(site, JT(5), link=True)), expect=w(br(site, 0x64f610, link=True)))
# Debug catalog (3D previews): blob c_cat_destroy / c_cat_order / cat_gate / cat_bits
put(0x8edd34, w(JT(7)), expect=w(0x21ca24))                       # BsMenuCatalog destroy
put(0x21c188, w(br(0x21c188, JT(8), link=True)), expect=w(br(0x21c188, 0x1e4830, link=True)))
for site in (0x21a5a4, 0x21adf0, 0x21afd8):
    put(site, w(br(site, JT(9), link=True)), expect=w(0xE12FFF31))   # blx r1 -> "not orderable?" gate
put(0x1b0098, w(br(0x1b0098, JT(10), link=True)), expect=w(0xE2877EC2))   # add r7,r7,#0xc20 -> bits source
# Items on top of displayed furniture (blob/layer1.c): a layer-1 map for the town kept in a free part of the
# save, a 64x80 layer-1 occupancy grid, "place" onto a table top, the height table loaded in the town.
L1GUARD = 0x14e958                       # dead block D; the town map can be built before the blob is loaded?
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56               @ 'V' of 'VINS': blob loaded
    bne 0x57bc20
    b {JT(13):#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, L1GUARD)
put(L1GUARD, bytes(enc))
for site in (0x6a64e0, 0x27cae4, 0x525f94):
    put(site, w(br(site, L1GUARD, link=True)), expect=w(br(site, 0x57bc20, link=True)))
for site, slot, stock in ((0x7457e8, 14, 0xE92D40F0), (0x4e9738, 15, 0xE92D43F0), (0x4e9894, 16, 0xE92D47F0),
                          (0x4e9dc8, 17, 0xE92D41F0), (0x4e74d8, 18, 0xE92D4FF0), (0x4e1204, 19, 0xE59F0098)):
    put(site, w(br(site, JT(slot))), expect=w(stock))
put(0x19a8cc, w(br(0x19a8cc, JT(20), link=True)), expect=w(br(0x19a8cc, 0x2f74e0, link=True)))
put(0x19fbd4, w(br(0x19fbd4, JT(21), link=True)), expect=w(br(0x19fbd4, 0x6904b4, link=True)))
put(0x611488, w(br(0x611488, FLAG8OR4, link=True)), expect=w(br(0x611488, 0x2f74e0, link=True)))   # ItemIndoor.bin
# Initial on/off state of pieces spawned from the town map (blob c_onoff), and tapping gyroids in the town
put(0x56ed6c, w(br(0x56ed6c, JT(24), link=True)), expect=w(br(0x56ed6c, 0x582b1c, link=True)))
put(0x570e68, w(br(0x570e68, JT(25), link=True)), expect=w(br(0x570e68, 0x582b1c, link=True)))
put(0x17d2e0, w(br(0x17d2e0, FLAG8OR4, link=True)), expect=w(br(0x17d2e0, 0x2f74e0, link=True)))
# The music manager runs from boot, before the blob is loaded: go through a guard (stock update until then).
BGMGUARD = L1GUARD + 0x20
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56               @ 'V' of 'VINS': blob loaded
    bne 0x1d7828
    b {JT(26):#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, BGMGUARD)
assert BGMGUARD + len(enc) <= 0x14eabc
put(BGMGUARD, bytes(enc))
put(0x8EBCC8, w(BGMGUARD), expect=w(0x1d7828))                    # music manager update (debug: town music off)
# Wardrobes/dressers in the town (blob c_chest_event via slot 28): the "check object" event call, guarded
CHESTGUARD = BGMGUARD + 0x20
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bxne r3
    b {JT(28):#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, CHESTGUARD)
assert CHESTGUARD + len(enc) <= 0x14eabc
put(CHESTGUARD, bytes(enc))
put(0x165308, w(br(0x165308, CHESTGUARD, link=True)), expect=w(0xE12FFF33))
# Flow "replace" (0x60028c): the blob drops it while the Interact button ends a talk (blob/kiss.c flow_block).
# Flows run at the title before the blob is loaded, so guarded; until then the stock first instruction.
FLOWGUARD = CHESTGUARD + 0x20
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    beq {JT(29):#x}
    ldr r3, [r0, #0x18]
    b 0x600290
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, FLOWGUARD)
assert FLOWGUARD + len(enc) <= 0x14eabc
put(FLOWGUARD, bytes(enc))
put(0x60028c, w(br(0x60028c, FLOWGUARD)), expect=w(0xE5903018))
# Message window colour (blob win_color_stub, slot 30): the window's call that sets its colour frame, guarded
# (the title's messages come before the blob is loaded).
WINGUARD = FLOWGUARD + 0x20
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne 0x6e59c0
    b {JT(30):#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, WINGUARD)
assert WINGUARD + len(enc) <= 0x14eabc
put(WINGUARD, bytes(enc))
put(0x602570, w(br(0x602570, WINGUARD, link=True)), expect=w(br(0x602570, 0x6e59c0, link=True)))
# "Ask to hang out" (blob/kiss.c): the villager talk handler's BRANCH answer FUN_006331b8 (slot 31) and flow
# pick FUN_00634e58 (slot 32), hooked at their entry (town and house villagers use module subclass vtables
# that point at these functions). Guarded: the stock first instruction (a push) and back, until the blob is up.
for guard, entry, slot, first in ((WINGUARD + 0x20, 0x6331b8, 31, "push {r0, r1, r2, r4, r5, r6, r7, r8, sb, sl, fp, lr}"),
                                  (WINGUARD + 0x40, 0x634e58, 32, "push {r4, r5, r6, r7, r8, sb, sl, fp, lr}"),
                                  (WINGUARD + 0x80, 0x578054, 34, "push {r4, r5, r6, lr}"),
                                  (WINGUARD + 0xa0, 0x52c1a0, 35, "push {r4, r5, r6, r7, r8, sb, sl, lr}")):
    src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    beq {JT(slot):#x}
    {first}
    b {entry + 4:#x}
"""
    enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, guard)
    assert guard + len(enc) <= 0x14eabc and len(enc) <= 0x20
    put(guard, bytes(enc))
    put(entry, w(br(entry, guard)), expect=bytes(orig[entry - BASE:entry - BASE + 4]))
# "Go for a walk" (blob/kiss.c): the talk flow-name setter and the villager's own talk requests, hooked at their
# entries; guards in the text cave (block D is full).
P8 = "push {r4, r5, r6, r7, r8, sb, sl, lr}"
for entry, slot, first in ((0x2371cc, 36, "push {r4, lr}"), (0x52c8c4, 37, P8), (0x52ca50, 38, P8),
                           (0x52cacc, 39, P8), (0x52cbe0, 40, P8), (0x52c4d8, 42, P8)):
    guard = next_cave()
    src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    beq {JT(slot):#x}
    {first}
    b {entry + 4:#x}
"""
    enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, guard)
    put(guard, bytes(enc))
    put(entry, w(br(entry, guard)), expect=bytes(orig[entry - BASE:entry - BASE + 4]))
# "Go for a walk": where every villager talk starts its flow (bl 0x6001f0 at 0x23bb1c), slot 41, guarded.
TSGUARD = next_cave()
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne 0x6001f0
    b {JT(41):#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, TSGUARD)
put(TSGUARD, bytes(enc))
put(0x23bb1c, w(br(0x23bb1c, TSGUARD, link=True)), expect=w(br(0x23bb1c, 0x6001f0, link=True)))
# The game has more copies of that start, each with its own bl 0x6001f0 (flow name read from the talk handler):
# FUN_0023af68 (0x23b020) is the one ModuleIndoor calls (0xb22f1c) for a villager indoors, so the chat never started
# in the player's house (user test 2026-11-10); FUN_0023ae64 (0x23aefc) and FUN_00230538 (0x2306a0) are the rest.
for site in (0x23b020, 0x23aefc, 0x2306a0):
    put(site, w(br(site, TSGUARD, link=True)), expect=w(br(site, 0x6001f0, link=True)))
# Text made at run time for "@V" messages (blob/friend.c c_gettext, slot 33): the message window's GetText call.
TXTGUARD = WINGUARD + 0x60
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne 0x1597e0
    b {JT(33):#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, TXTGUARD)
assert TXTGUARD + len(enc) <= 0x14eabc
put(TXTGUARD, bytes(enc))
put(0x601f60, w(br(0x601f60, TXTGUARD, link=True)), expect=w(br(0x601f60, 0x1597e0, link=True)))
exh = bytearray(open(r"C:/Projects/acnl-outdoor-furniture/work/exheader.bin", "rb").read())
assert struct.unpack_from("<I", exh, 0x3C)[0] == 0x175d54
struct.pack_into("<I", exh, 0x3C, 0x175d54 + BLOB_SIZE)
assert exh[0x20d] == 1                  # ACI flag2: New 3DS memory mode 1 (124 MB) ->
exh[0x20d] = 2                          # 2 (178 MB: the extra lands in the regular heap)
assert exh[0x60d] == 1                  # (and the access descriptor's copy, the allowed limit)
exh[0x60d] = 2
open(r"C:/Projects/acnl-outdoor-furniture/mod/exheader.bin", "wb").write(exh)

# --- E. BsFtrMgr's per-frame method: Display spawns, the leaf / filler sweeps, the furniture sound file -------
# blob/outdoor.c c_ftr_frame (jump-table slot 67) runs first (r0 = the manager), then the stock method.
CAVE, MAILBOX = next_cave(), 0x944e00
src = f'''
    push {{r0-r4, lr}}
    bl 0x{JT(67):x}            @ c_ftr_frame(this)
    pop {{r0-r4, lr}}
    b 0x693d28
'''
enc, _ = KASM(src, CAVE)
put(CAVE, bytes(enc), expect=bytes(len(enc)))
put(0x8f8880, struct.pack("<I", CAVE), expect=struct.pack("<I", 0x693d28))
print(f"frame hook: cave {CAVE:#x} ({len(enc)} bytes), mailbox {MAILBOX:#x}")
assert TOWN_FTR <= 0x30                    # the actor slot array (0x9c7a14) has 0x30 entries

# --- AF. Custom furniture: item IDs past the game's last item (tools/build_items.py, blob/items.c) -----------
# Item lookups take index = (id & 0x7fff) - 0x2000 and accept it below a hard-coded count (0x172B). Raise it to
# ITEM_COUNT (ids up to 0x3FFF) in the lookups and validity checks, and send to the blob: the Item.bin and
# ItemIndoor.bin record accessors (custom pieces copy a stock template's records), the model-name table's three
# users (its extended copy), the item name (custom names come from the json), the per-item bit lists (the
# save's own hold 0xBA words; the blob mirrors the rest in data:/vins_furniture.dat, written at each save commit
# and read after each save load), the catalog's id lists (collected custom furniture) and the random picks
# (shops, gifts). The shop / random pickers' own bounds stay: their lists are 0xBA words.
ITEM_COUNT = build_items.ITEM_COUNT
assert ITEM_COUNT <= 0x2000                         # ids stay below 0x4000 (that bit means something else)
for lit in (0x2fcb30, 0x2fe538, 0x310790, 0x536088, 0x53663c, 0x5371cc, 0x6baa60, 0x767fac, 0x768134,
            0x768dc0):
    put(lit, w(ITEM_COUNT), expect=w(0x172B))
put(0x758d5c, w(ITEM_COUNT - 1), expect=w(0x172A))                  # index <= last
for lit in (0x536090, 0x536640, 0x5371d0):
    put(lit, w(BLOB_SYMS["item_models"]), expect=w(0x871ac4))
assert u32(0x5361a8) == 0xE92D4010 and u32(0x535a1c) == 0xE92D4070, (hex(u32(0x5361a8)), hex(u32(0x535a1c)))
put(0x5361a8, w(br(0x5361a8, JT(43))))                              # Item.bin record -> blob c_item_rec
put(0x535a1c, w(br(0x535a1c, JT(44))))                              # ItemIndoor.bin record -> blob c_indoor_rec
assert u32(0x2fea2c) == 0xE92D4038                                  # push {r3, r4, r5, lr} (replayed by orig_pick)
put(0x2fea2c, w(br(0x2fea2c, JT(45))))                              # one random item from a bit list -> blob c_item_pick (gifts)
assert u32(0x3004c4) == 0xE92D43F8                                  # push {r3-r8, sb, lr} (replayed by orig_multipick)
put(0x3004c4, w(br(0x3004c4, JT(46))))                              # n different items (shops' daily stock) -> c_item_multipick
for site, slot in ((0x24a5f4, 47), (0x24a63c, 48), (0x770438, 49), (0x7701b8, 49), (0x303094, 50)):
    assert u32(site) == 0xE92D4010, hex(site)                       # whole functions replaced: per-item bits
    put(site, w(br(site, JT(slot))))
assert u32(0x56df40) == 0xDA00002B                                  # ble: index >= STR_Item_name's count -> no name
put(0x56df40, w(0xE320F000))                                        # (custom names come from the blob)
put(0x56df68, w(br(0x56df68, JT(51), link=True)), expect=w(br(0x56df68, 0x312a4c, link=True)))
assert u32(0x1b0070) == 0xE92D47F0 and u32(0x1b9400) == 0xE92D4038 and u32(0x1b96a0) == 0xE92D4010
put(0x1b0070, w(br(0x1b0070, JT(52))))                              # catalog id list (orig_cat_list replays the push)
put(0x1b9400, w(br(0x1b9400, JT(53))))                              # save commit -> also write vins_furniture.dat
put(0x1b96a0, w(br(0x1b96a0, JT(54))))                              # save read -> also read vins_furniture.dat
assert u32(0x5baa00) == 0xE92D47F0 and u32(0x166730) == 0xE92D41F0 and u32(0x7696b4) == 0xE92D4070
put(0x5baa00, w(br(0x5baa00, JT(56))))                              # villager item picks: note the villager (json
put(0x166730, w(br(0x166730, JT(57))))                              #   "gift_personalities"); mailed presents too
put(0x7696b4, w(br(0x7696b4, JT(58))))                              # buy-back price (json "sellable", "sell_price")

# --- AG. Custom villagers (blob/villagers.c): a custom villager borrows a stock villager's ID; these lookups take
# its name, default catchphrase, model and room layout from romfs Npc/Custom/<folder> instead.
def thumb_blx(src, dst):
    """Thumb-2 BLX imm (to ARM code) at src."""
    off = dst - ((src + 4) & ~3)
    assert -(1 << 24) <= off < (1 << 24) and off % 4 == 0
    s = (off >> 24) & 1; i1 = (off >> 23) & 1; i2 = (off >> 22) & 1
    j1, j2 = (~i1 ^ s) & 1, (~i2 ^ s) & 1
    hi, lo = (off >> 12) & 0x3ff, (off >> 2) & 0x3ff
    return struct.pack("<HH", 0xF000 | s << 10 | hi, 0xC000 | j1 << 13 | j2 << 11 | lo << 1)
assert thumb_blx(0x3122ec, 0x3083e4) == orig[0x3122ec - BASE:0x3122f0 - BASE]       # the encoder, on the stock call
put(0x56d8c0, w(br(0x56d8c0, JT(59), link=True)), expect=w(br(0x56d8c0, 0x3083e4, link=True)))   # name: STR_NNpc_name
put(0x3122ec, thumb_blx(0x3122ec, JT(59)), expect=thumb_blx(0x3122ec, 0x3083e4))                  # catchphrase: STR_NNpc_habit
put(0x69662c, w(br(0x69662c, JT(60), link=True)), expect=w(br(0x69662c, 0x30f48c, link=True)))   # model path (villager actor)
put(0x2041fc, w(br(0x2041fc, JT(60))), expect=w(br(0x2041fc, 0x30f48c)))                         # model path (tail call)
put(0x318fbc, w(br(0x318fbc, JT(61))), expect=w(0xE1A03002))                                       # room template: mov r3, r2
put(0x10fe78, thumb_blx(0x10fe78, JT(62)), expect=bytes.fromhex("f8f1acfd"))                       # random move-in: bl 0x3089d4
put(0x10cb2a, thumb_blx(0x10cb2a, JT(63)), expect=bytes.fromhex("fbf153ff"))                       # planned move-in: bl 0x3089d4
put(0x1af914, w(br(0x1af914, JT(64))), expect=w(0xE59F0090))                                       # catalog sort: ldr r0, [pc, #0x90]
for site in (0x1d3c80, 0x1d3ce0):                                                                  # save task end: bl 0x1d3588
    put(site, w(br(site, JT(65), link=True)), expect=w(br(site, 0x1d3588, link=True)))
put(0x576280, w(br(0x576280, JT(68))), expect=w(0xE92D4FFF))                                       # move check: push {r0-fp, lr}
put(0x5ca688, w(br(0x5ca688, JT(69))), expect=w(0xE92D4070))                                       # save staging: push {r4-r6, lr}
put(0x6b9858, w(br(0x6b9858, JT(76))), expect=w(0xE92D4070))                                       # kind converter: push {r4-r6, lr}
put(0x6b9798, w(br(0x6b9798, JT(77))), expect=w(0xE92D4010))                                       # wall twin back: push {r4, lr}

# --- AI. Balloon presents (blob/balloon.c): opening present 0x2036 (FUN_0019dd90) lists any furniture, not group 0x12 --
put(0x19de78, w(br(0x19de78, 0x19ded0)), expect=w(0xE3590000))                                    # cmp sb, #0 -> b: one list always
put(0x19ded8, w(br(0x19ded8, JT(78), link=True)), expect=w(br(0x19ded8, 0x2fc2a4, link=True)))      # bl FUN_002fc2a4(bits, 0x12)

# --- AJ. Campsite campers (blob/villagers.c): the day's camper pick may become a custom villager --------------------
put(0x5b73ec, w(br(0x5b73ec, JT(79))), expect=w(br(0x5b73ec, 0x10c884)))                          # b FUN_0010c884(camper, id)
put(0x10c8da, thumb_blx(0x10c8da, JT(59)), expect=thumb_blx(0x10c8da, 0x3083e4))                  # camper's catchphrase lookup
put(0x10cb60, thumb_blx(0x10cb60, JT(80)), expect=bytes.fromhex("02f0f0f9"))                     # bl FUN_0010ef44: camper moves in

# --- AL. Pattern storage button on the pocket design screen (blob/design.c, Layout/mydsnWin/m_design.arc) ------------
put(0x25a774, w(br(0x25a774, JT(85), link=True)), expect=w(br(0x25a774, 0x25ab64, link=True)))   # bl FUN_0025ab64
DSNCAVE = next_cave()
src = f"""
    bl {JT(86):#x}              @ c_dsn_decide(screen, index): 1 = our button (it changed the state itself)
    cmp r0, #0
    bne 0x257b78
    add sl, sl, #0x20           @ the stock "selected" state change
    add r0, r4, #0xa4
    ldm sl, {{r1, r2}}
    bl 0x8177a0
    b 0x257b78
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, DSNCAVE)
put(DSNCAVE, bytes(enc))
put(0x257b64, w(br(0x257b64, DSNCAVE)), expect=w(br(0x257b64, 0x258734, link=True)))            # bl FUN_00258734
put(0x25aa2c, w(br(0x25aa2c, JT(87), link=True)), expect=w(br(0x25aa2c, 0x2f71e4, link=True)))   # bl FUN_002f71e4 (buttons)
put(0x25a9a0, w(br(0x25a9a0, JT(122), link=True)), expect=w(br(0x25a9a0, 0x29b6f8, link=True)))   # bl FUN_0029b6f8 (the grid): key row
# FUN_001df40c (the shop's design data) -> c_able_data, guarded (save code may ask before the blob is loaded)
ABLECAVE = next_cave()
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56               @ 'V' of 'VINS': blob loaded
    beq {JT(88):#x}
    ldr r0, =0x982064           @ the stock body
    ldrb r0, [r0]
    cmp r0, #0
    ldrne r0, =0x982068
    ldrne r0, [r0]
    bx lr
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, ABLECAVE)
put(ABLECAVE, bytes(enc))
put(0x1df40c, w(br(0x1df40c, ABLECAVE)), expect=bytes.fromhex("10009fe5"))
ABLEWCAVE = next_cave()
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    beq {JT(89):#x}
    ldr r0, =0x982064           @ the stock body
    ldr r1, =0x98207d
    ldrsb r0, [r0]
    ldrsb r1, [r1]
    bics r0, r0, r1
    ldrne r0, =0x982068
    ldrne r0, [r0]
    bx lr
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, ABLEWCAVE)
put(ABLEWCAVE, bytes(enc))
put(0x1df368, w(br(0x1df368, ABLEWCAVE)), expect=w(0xE59F0018))

# --- AM. Pattern pages (blob/dpages.c): ground designs of the extra pages draw from our own texture table ------------
def guarded(body, after_guard):
    """a cave: blob not loaded -> body; loaded -> after_guard (both asm text)"""
    cave = next_cave()
    src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56               @ 'V' of 'VINS': blob loaded
    bne stock
    {after_guard}
stock:
    {body}
"""
    enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, cave)
    put(cave, bytes(enc))
    return cave
NOP = 0xE320F000
TILECAVE = guarded("add r0, r1, r0, lsl #2\n    add r0, r0, #0x2800\n    add r0, r0, #0x328\n    bx lr", f"b {JT(90):#x}")
# The callback's five instructions rearranged, so the tile itself (r0 on entry, kept in r5, which it saves) reaches c_tile_tex in r2.
put(0x5901e4, w(0xE1A05000, 0xE591100C, 0xE5D5011E, 0xE1A02005, br(0x5901f4, TILECAVE, link=True)),
    expect=w(0xE5D0011E, 0xE591100C, 0xE0810100, 0xE2800B0A, 0xE2800FCA))
OWNCAVE = guarded("b 0x76b1e0", f"b {JT(91):#x}")
put(0x590100, w(br(0x590100, OWNCAVE, link=True)), expect=w(br(0x590100, 0x76b1e0, link=True)))
put(0x590110, w(0xE35000A0), expect=w(0xE3500028))                # cmp r0, #0xa0: 16 owners x 10 (was 40)
put(0x598340, w(br(0x598340, JT(92), link=True)), expect=w(br(0x598340, 0x304f30, link=True)))
REFCAVE = guarded("push {r4, r5, r6, r7, r8, sb, sl, fp, ip, lr}\n    b 0x6ab0b4",
                  f"push {{r0, lr}}\n    bl {JT(93):#x}\n    cmp r0, #0\n    pop {{r0, lr}}\n    bxne lr")
put(0x6ab0b0, w(br(0x6ab0b0, REFCAVE)), expect=bytes.fromhex("f05f2de9"))
TILESCAVE = guarded("push {r4, r5, r6, lr}\n    b 0x6aaf9c",
                    f"push {{r0, r1, r2, lr}}\n    bl {JT(94):#x}\n    cmp r0, #0\n    pop {{r0, r1, r2, lr}}\n    bxne lr")
put(0x6aaf98, w(br(0x6aaf98, TILESCAVE)), expect=bytes.fromhex("70402de9"))
# Worn and carried designs of the extra pages (blob/dpages.c c_design_rec, c_local_design): a design item's record by its
# page, and the local player's design items made with the page in them.
ITEMRECCAVE = guarded("push {r4, r5, r6, lr}\n    b 0x769d30",
                      f"push {{r0, lr}}\n    bl {JT(119):#x}\n    cmp r0, #0\n    popne {{r1, lr}}\n    bxne lr\n"
                      f"    pop {{r0, lr}}")
put(0x769d2c, w(br(0x769d2c, ITEMRECCAVE)), expect=w(0xE92D4070))
for fn in (0x304ef0, 0x6bb91c):
    cave = guarded(f"push {{r4, r5, r6, lr}}\n    b {fn + 4:#x}", f"b {JT(120):#x}")
    put(fn, w(br(fn, cave)), expect=w(0xE92D4070))
# The player model's worn designs (blob/dpages.c c_worn_rec): FUN_005c44a0, FUN_005c4f3c, FUN_005c4fd0 (each
# push {r3, r4, r5, lr}; bl FUN_002fb96c) start with `mov ip, #k; b WORN`, one cave for the three (the text cave is
# nearly full): blob loaded -> c_worn_rec(player, k); else the two instructions again and on in function k (r5 is
# saved by that push, so it can carry the way back over the bl).
WORN_FNS = (0x5c44a0, 0x5c4f3c, 0x5c4fd0)
WORNCAVE = next_cave()
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(f"""
    ldr r2, ={BLOB:#x}
    ldrb r2, [r2]
    cmp r2, #0x56
    moveq r1, ip
    beq {JT(121):#x}
    push {{r3, r4, r5, lr}}
    adr r5, back
    ldr r5, [r5, ip, lsl #2]
    bl 0x2fb96c
    bx r5
back:
    .word {WORN_FNS[0] + 8:#x}, {WORN_FNS[1] + 8:#x}, {WORN_FNS[2] + 8:#x}
""", WORNCAVE)
put(WORNCAVE, bytes(enc))
for k, fn in enumerate(WORN_FNS):
    put(fn, w(0xE3A0C000 | k, br(fn + 4, WORNCAVE)), expect=w(0xE92D4038, br(fn + 4, 0x2fb96c, link=True)))
put(0x25a5a8, w(br(0x25a5a8, JT(95), link=True)), expect=w(br(0x25a5a8, 0x569184, link=True)))   # fonts for the page number
# Pro designs edited from the pocket screen (blob/dpages.c c_edit_open): no turning away at Edit, and the editor keeps the type.
put(0x256da0, w(br(0x256da0, 0x256db8)), expect=w(br(0x256da0, 0x256db8, cond=0)))
put(0x1a0cd4, w(br(0x1a0cd4, JT(96), link=True)), expect=w(br(0x1a0cd4, 0x6d1e74, link=True)))
put(0x195510, w(br(0x195510, JT(97), link=True)), expect=w(br(0x195510, 0x2f5110, link=True)))
# The garment models load everywhere (they and the town's signboard: +0x19e5 = 1, not room == 0x3f; that branch has both).
put(0x2f47f0, w(0xE3A01001, NOP), expect=w(0x03A01001, 0x13A01000))
# The pattern option handlers (by id): our table, for Edit's and Change shape's lists.
put(0x259ae4, w(BLOB_SYMS["dopt_table"]), expect=w(0x94fee8))
put(0x23f080, w(br(0x23f080, JT(98), link=True)), expect=w(br(0x23f080, 0x2f4ab0, link=True)))
put(0x23f35c, w(br(0x23f35c, JT(99), link=True)), expect=w(br(0x23f35c, 0x2f48c4, link=True)))
# Anyone's design can be edited: FUN_0070bd48 "is it mine" (FUN_002fe940(player +0x55a6, design +0x2a): ID, name, gender,
# town, +0x54) answers yes. Its callers grey the design out or wipe it in the editor when it says no.
put(0x70bd48, w(0xE3A00001, 0xE12FFF1E), expect=bytes.fromhex("20109fe534229 1e5".replace(" ", "")))

# --- AN. Transparent pattern pixels (blob/dpages.c) -----------------------------------------------------------------
# The ground: both reads of the object's flags in the draw FUN_00590298 go through a cave that hands it r4 (the object).
FLAGCAVE = next_cave()
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    mov r0, r4
    cmp ip, #0x56               @ 'V' of 'VINS': blob loaded
    beq {JT(100):#x}
    ldr r0, [r4, #0x68]
    bx lr
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, FLAGCAVE)
put(FLAGCAVE, bytes(enc))
put(0x59045c, w(br(0x59045c, FLAGCAVE, link=True)), expect=w(0xE5940068))
put(0x59047c, w(br(0x59047c, FLAGCAVE, link=True)), expect=w(0xE5940068))
put(0x590468, w(br(0x590468, JT(101), link=True, cond=1)), expect=w(br(0x590468, 0x58fcb0, link=True, cond=1)))
# The editor: canvas from a design and back.
for site in (0x195df8, 0x194828, 0x23f138):
    put(site, w(br(site, JT(102), link=True)), expect=w(br(site, 0x70ba0c, link=True)))
for site in (0x1b33ac, 0x1b33f4, 0x1b3484, 0x1b3528):
    put(site, w(br(site, JT(103), link=True)), expect=w(br(site, 0x70d904, link=True)))
for site in (0x1b3400, 0x1b3498, 0x1b353c):                       # movhs r0, #0xc: now c_canvas_get's, for masked pixels only
    put(site, w(NOP), expect=w(0x23A0000C))
put(0x60ed3c, w(br(0x60ed3c, JT(104), link=True)), expect=w(br(0x60ed3c, 0x569184, link=True)))
for site in (0x2db0e0, 0x2dc708, 0x2f7910, 0x2f8064, 0x320840):    # icons show transparent pixels as a checker
    put(site, w(br(site, JT(105), link=True)), expect=w(br(site, 0x70bd74, link=True)))
# Every canvas write and read: transparent pixels show as a checker (blob/dpages.c).
WRITECAVE = guarded("push {r4, r5, r6, lr}\n    b 0x1c4bf8", f"b {JT(106):#x}")
put(0x1c4bf4, w(br(0x1c4bf4, WRITECAVE)), expect=w(0xE92D4070))
READCAVE = guarded("push {r4, lr}\n    b 0x70d908", f"b {JT(107):#x}")
put(0x70d904, w(br(0x70d904, READCAVE)), expect=w(0xE92D4010))
# Event 7 (blx r3 in NpcSpTalkRecept's handling): parameter 0x70xx is Leif's flower potting (blob/potting.c), the rest as before.
POTCAVE = next_cave()
src = f"""
    lsr ip, r1, #8
    cmp ip, #0x70
    beq {JT(110):#x}
    b {CAVE2_LO:#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, POTCAVE)
put(POTCAVE, bytes(enc))
put(0x29da14, w(br(0x29da14, POTCAVE, link=True)))
# The palette screen's Back: the colours go back at these two loops, and the pixels of a colour made transparent with them (blob/dpages.c).
for site in (0x610180, 0x6104e8):
    put(site, w(br(site, JT(111), link=True)), expect=w(br(site, 0x1b3174, link=True)))
# Higher frame rate (blob/hfps.c): a frame's logic and its input step, which the frames that only draw leave out.
EXECCAVE = guarded("bx r1", f"b {JT(112):#x}")
put(0x54d038, w(br(0x54d038, EXECCAVE, link=True)), expect=w(0xE12FFF31))
SYSCAVE = guarded("b 0x5cee84", f"b {JT(113):#x}")
put(0x24eaac, w(br(0x24eaac, SYSCAVE, link=True)), expect=w(br(0x24eaac, 0x5cee84, link=True)))
DRAWCAVE = next_cave()                                       # a model is about to be drawn: its node to the blob, then the function as usual
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(f"""
    push {{r0, r1, r2, r3, r4, lr}}
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne stock
    mov r0, r2
    bl {JT(114):#x}
stock:
    pop {{r0, r1, r2, r3, r4, lr}}
    push {{r4, r5, r6, r7, r8, lr}}
    b 0x48df08
""", DRAWCAVE)
put(DRAWCAVE, bytes(enc))
put(0x48df04, w(br(0x48df04, DRAWCAVE)), expect=w(0xE92D41F0))
LYTCAVE = next_cave()                                        # a layout registers for drawing: tell the blob (its arguments stay as they are)
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(f"""
    push {{r0, r1, r2, r3, r4, lr}}
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne stock
    bl {JT(115):#x}
stock:
    pop {{r0, r1, r2, r3, r4, lr}}
    cmp r2, #0
    b 0x569e70
""", LYTCAVE)
put(LYTCAVE, bytes(enc))
put(0x569e6c, w(br(0x569e6c, LYTCAVE)), expect=w(0xE3520000))
SHOWCAVE = next_cave()                                       # a show object's step (AcObjectShow vt+0x30): tell the blob first
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(f"""
    push {{r0, r1, r2, r3, r4, lr}}
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne stock
    bl {JT(116):#x}
stock:
    pop {{r0, r1, r2, r3, r4, lr}}
    push {{r4, r5, r6, lr}}
    b 0x1f7080
""", SHOWCAVE)
put(SHOWCAVE, bytes(enc))
put(0x1f707c, w(br(0x1f707c, SHOWCAVE)), expect=w(0xE92D4070))
RECCAVE = next_cave()                                        # a layout records its command list: the blob before and after
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(f"""
    push {{r4, lr}}
    mov r4, r0
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne skip_before
    bl {JT(117):#x}
    mov r0, r4
skip_before:
    bl stock
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    bne skip_after
    mov r0, r4
    bl {JT(118):#x}
skip_after:
    pop {{r4, pc}}
stock:
    push {{r3, r4, r5, lr}}
    b 0x5692b8
""", RECCAVE)
put(RECCAVE, bytes(enc))
put(0x5692b4, w(br(0x5692b4, RECCAVE)), expect=w(0xE92D4038))
# Leif's shop: room for the planter preview's stage and pots (blob/potting.c; table 0x889308: furniture pieces and model banks).
put(0x889308 + 0x44 * 4, struct.pack("<I", 10), expect=struct.pack("<I", 3))
# The QR menus: ModuleShop wherever the pocket screen can open it (blob/dpages.c c_room_modules).
NOTECAVE = guarded("push {r4, r5, r6, r7, r8, sb, sl, fp, lr}\n    b 0x6a42e8",
                   f"push {{r0, r1, r2, r3, ip, lr}}\n    bl {JT(108):#x}\n    pop {{r0, r1, r2, r3, ip, lr}}")
put(0x6a42e4, w(br(0x6a42e4, NOTECAVE)), expect=w(0xE92D4FF0))
ROOMCAVE = guarded("b 0x6a4530", f"b {JT(109):#x}")
# The waterfall room (blob/cave.c): FUN_005b5b78, every room change with an arrival place -> c_room_go (slot 123),
# guarded (title scenes change rooms before the blob is loaded).
ROOMGO = guarded("push {r4, r5, lr}; b 0x5b5b7c", f"b {JT(123):#x}")
put(0x5b5b78, w(br(0x5b5b78, ROOMGO)), expect=w(0xE92D4030))                                            # push {r4, r5, lr}
# ... and no light switch / storage button in it (the furniture grid button stays): BsMenuRoomLightSwitch's "In"
# enter, where both ways of setting r5 (light switch + storage slot shown) meet: ldr r0, [r4, #0x478] at 0x327430
# -> bl blob cave_sw_stub (slot 124; c_cave_switch clears r5 and hides the storage root pane in the cave). House
# rooms only, so no guard. Research: work/findings/cave_buttons.md
put(0x327430, w(br(0x327430, JT(124), link=True)), expect=w(0xE5940478))                               # ldr r0, [r4, #0x478]
# The waterfall's stepping stones (blob/stones.c) are furniture standing in the river: their spawn must not write the
# item into the map. FUN_00575824 (footprint commit) leaves for mode 2 (the catalog preview) at its mode test:
# ldrb r0, [r6, #0x5ec] at 0x575840 -> bl blob stone_commit_stub (slot 125), r0 = 2 for the stones. Research:
# work/findings/stepping_stones_model.md
put(0x575840, w(br(0x575840, JT(125), link=True)), expect=w(0xE5D605EC))                               # ldrb r0, [r6, #0x5ec]
# Aiming the fishing rod (blob/fish.c): the A handler's rod call (its only call) -> slot 126 c_rod_a, and the cast's
# landing spot (its only call) -> slot 127 c_cast_target. Player A handling only runs in game, never before the blob is
# loaded. Research: work/findings/fishing_aim.md
# The villager chat through Claude (blob/aichat.c): the entry of the IFlowRecept event dispatcher 0x5d908c (r0 recept,
# r1 flow, r2 node) -> slot 128 (start.S flow_event_stub: event ids 0xF0..0xF3, unused by the 426 stock flows whose
# highest is 0x66, go to c_flow_event; any other back to the stock code). Guarded in the last 0x20 bytes of dead
# block D: flows run on the title before the blob is up. Research: work/findings/debug_infra.md 4.2.
FLOWEVGUARD = WINGUARD + 0xc0
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56
    beq {JT(128):#x}
    push {{r4, r5, r6, r7, r8, sb, sl, lr}}
    b {0x5d9090:#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, FLOWEVGUARD)
assert FLOWEVGUARD + len(enc) <= 0x14eabc and len(enc) <= 0x20, (hex(FLOWEVGUARD), len(enc))
put(FLOWEVGUARD, bytes(enc))
put(0x5d908c, w(br(0x5d908c, FLOWEVGUARD)), expect=w(0xE92D47F0))                                      # push {r4-sl, lr}
put(0x67c018, w(br(0x67c018, JT(126), link=True)), expect=w(br(0x67c018, 0x66fb94, link=True)))       # bl FUN_0066fb94
put(0x66fc5c, w(br(0x66fc5c, JT(127), link=True)), expect=w(br(0x66fc5c, 0x763b7c, link=True)))       # bl FUN_00763b7c
for site in (0x606c94, 0x606cdc):
    put(site, w(br(site, ROOMCAVE, link=True, cond=0)), expect=w(br(site, 0x6a4530, link=True, cond=0)))
# The paint (u16 at editor +0x9e6) is set from the palette every frame: the transparent swatch overrides it (edit_paint).
PAINTCAVE = next_cave()
src = f"""
    orr r1, r1, r3              @ the stock value
    ldr ip, ={BLOB_SYMS["edit_paint"]:#x}
    ldr ip, [ip]
    cmp ip, #0
    movne r1, ip
    bx lr
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, PAINTCAVE)
put(PAINTCAVE, bytes(enc))
put(0x1953dc, w(br(0x1953dc, PAINTCAVE, link=True)), expect=w(0xE1811003))

# --- AN. A ground pattern under an item (blob/under.c): things land on, and furniture stands on, a placed pattern.
# Outdoor item writes (c_map_set) and furniture's footprint writes (c_tile_set) keep a pattern they write over
# in the save's table; the "tile empty" tests of the drop check and of the furniture checks say yes for a pattern;
# the town's two calls that make a tile's ground objects also make the covered pattern's.
put(0x4e5a90, w(br(0x4e5a90, JT(129), link=True)), expect=w(br(0x4e5a90, 0x2fc994, link=True)))       # furniture's footprint write
put(0x164f70, w(br(0x164f70, JT(130), link=True)), expect=w(br(0x164f70, 0x2fcaf4, link=True)))       # drop check
for site in (0x692cac, 0x692d28, 0x576800, 0x576850, 0x57686c, 0x5768d0):                             # Display's footprint, the move check
    put(site, w(br(site, JT(131), link=True)), expect=w(br(site, 0x2fcaf4, link=True)))
for site in (0x59a548, 0x59a604):
    put(site, w(br(site, JT(132), link=True)), expect=w(br(site, 0x59dab8, link=True)))
# The ground-event validator's tail for the kinds that need an empty tile (mov r0, r5; pop {r4-r6, lr}; b 0x2fcaf4):
# the kind byte goes along in r1 and the pop moves into the stub (slot 133).
put(0x5a0548, w(0xE5D4100C, br(0x5a054c, JT(133))), expect=w(0xE8BD4070, br(0x5a054c, 0x2fcaf4)))    # ldrb r1, [r4, #0xc]

# --- D4. More video memory in our own emulator build (15 MB instead of 6: azaharplus memory.h VRAM_SIZE, announced in
# the kernel config page at 0x1FF80080, where a console and other emulators have 0). The GL driver's "end of VRAM
# area" getter FUN_00121824 (A 0x1f2fffff, B 0x1f5fffff; rootVramA / B are made from it and its twin FUN_00121860,
# and the driver classifies addresses with them) is rewritten in place: B ends at 0x1fefffff when the page says so.
# The two hard-coded "is it VRAM" range tests take the larger range always (harmless without it). blob/ftrvram.c
# sends requests for a full first half into the second.
src = """
    cmp r0, #0x20000
    ldreq r0, lit_a
    bxeq lr
    cmp r0, #0x30000
    movne r0, #0
    bxne lr
    ldr r0, lit_b
    ldr r1, lit_cfg
    ldr r1, [r1]
    cmp r1, #0xF00000
    addeq r0, r0, #0x900000
    bx lr
lit_a: .word 0x1f2fffff
lit_b: .word 0x1f5fffff
lit_cfg: .word 0x1FF80080
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, 0x121824)
assert len(enc) == 0x3c
put(0x121824, bytes(enc), expect=w(0xE3500802))                    # cmp r0, #0x20000 (15 words to 0x121860)
put(0x135f4c, w(0xE35C060F), expect=w(0xE35C0606))                 # cmp ip, #0x600000 -> #0xF00000
put(0x140604, w(0xE350060F), expect=w(0xE3500606))                 # cmp r0, #0x600000 -> #0xF00000 (virtual -> physical)
put(0x140610, w(0xE25006FF), expect=w(0xE25006F6))                 # subs r0, r0, #0xf600000 -> #0xff00000 (the end itself)

# --- AK. Debug first person camera (blob/fpcam.c) --------------------------------------------------------------------
put(0x68f704, w(br(0x68f704, JT(81), link=True)), expect=w(br(0x68f704, 0x68ecd8, link=True)))    # bl FUN_0068ecd8 (main camera)
put(0x68d8ac, w(br(0x68d8ac, JT(82), link=True)), expect=w(br(0x68d8ac, 0x521e74, link=True)))    # bl FUN_00521e74 (player's stick)

# --- D3. ... and their geometry in main memory: the banks' VRAM heaps (vertex / index buffers, 0x5014 / 0x157c, the
# real ~900-vertex limit) come from blob/ftrvram.c's root over 12 MB of SystemHeap instead of rootVramA / B
# (getter table -> jump-table slots 83-84, two words).
# REVERTED 2026-10-28: the game froze drawing the title town's furniture. The GL driver turns a buffer's address into
# a GPU address by the memory area it was asked for (VRAM), so main-memory addresses from this root came out wrong.
FTR_VRAM_ROOT = False
if FTR_VRAM_ROOT:
    put(0x690a90, w(JT(83)), expect=w(0x982358))
    put(0x690a9c, w(0x20000), expect=w(0x5014))
    put(0x690f78, w(0x20000), expect=w(0x157c))
# Instead: a furniture model's buffers may spill from its bank's VRAM heaps into the shared VRAM (blob/ftrvram.c):
# graphic::MemoryMgr's alloc / free (vtable 0x90abc0 slots 2 / 3). The graphics allocate from boot, before the blob
# is loaded (unguarded, the boot ran into the empty jump table and crawled): guarded, the stock functions until then.
for vt, stock, slot in ((0x90abc8, 0x616fd8, 83), (0x90abcc, 0x616f40, 84)):
    # (24 bytes each. The text cave has room for the first only; the second was the one written over Kapp'n's
    # song tables at 0x839000, see next_cave().)
    guard = next_cave() if _cave_ptr[0] + 24 <= CAVE_HI else next_cave_e(24)
    src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56               @ 'V' of 'VINS': blob loaded
    bne {stock:#x}
    b {JT(slot):#x}
"""
    enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, guard)
    put(guard, bytes(enc))
    put(vt, w(guard), expect=w(stock))

# --- AH. The mod's own menu box (blob/vui.c, romfs Layout/Vins/vmenu.arc): hosted by BsMenuBg (vtable 0x8f8904) ----
for slot, stock, jt in ((3, 0x694f0c, 70), (9, 0x69511c, 71), (12, 0x694eb0, 72), (6, 0x6951d8, 73), (1, 0x6954b0, 74), (0, 0x69551c, 75)):
    put(0x8f8904 + 4 * slot, struct.pack("<I", JT(jt)), expect=struct.pack("<I", stock))

# --- AI. Furniture remade with a design (Cyrus), outdoors (the user 2026-11-11: such a table had only Quit in its
# pocket menu in town: no Drop, so no Display either, which is Drop with a mark) ---------------------------------
# 1. FUN_0026f8e4 (may this item be put down here) refuses a piece with a design as its fabric (FUN_00313124) in
#    rooms with flag 4 (outdoors). Now it may.
put(0x26f94c, w(0xE3A00000), expect=w(br(0x26f94c, 0x313124, link=True)))          # bl -> mov r0, #0
# 2. The fabric's texture (FUN_004e281c / FUN_004e2e54, design branch) makes the design item by room: the player's
#    house, rooms with flags 0x80 / 0x2000 (the design's player and slot), the showcase 0x2b, rooms with 0x4000;
#    any other room, the town among them, got a blank item = player 0's first design. Those now go the showcase's
#    way: a player's design by its player and slot, an Able Sisters one by its number.
put(0x4e2bcc, w(br(0x4e2bcc, 0x4e2c6c, cond=0x0)), expect=w(br(0x4e2bcc, 0x4e2cac, cond=0x0)))
put(0x4e321c, w(br(0x4e321c, 0x4e32bc, cond=0x0)), expect=w(br(0x4e321c, 0x4e32fc, cond=0x0)))

# --- AJ. Body paint: four more skin colours (the user 2026-11-12: white FDFCF8, green B7CF95, blue 90CFF8, violet
# B9A5FE, to get at Shampoodle) ----------------------------------------------------------------------------------
# The skin is a colour: the player's save byte (block +8, 0-15; the mod has tanning off, so nothing changes it) is
# halved to a level 0-7 by FUN_00712c48, and FUN_0020ce2c gives that level's colour from a table of 8 in memory
# (0xad55ea), which tints the head, top, bottoms and socks. A paint is the byte's high bits (tone | paint << 4, paint
# 1-4, so washing it off gives the tone back; blob/looks.c looks_set): levels 8-11, with their
# colours in the room the second function's shorter code leaves. Both rewritten in place; no cave.
PAINTS = (0xFDFCF8, 0xB7CF95, 0x90CFF8, 0xB9A5FE)
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm("""
    ldrb r0, [r0, #4]
    cmp r0, #0x10
    lsrlo r0, r0, #1           @ 0-15: the game's eight shades
    lsrhs r0, r0, #4           @ a paint (1-4) in the high bits, over the tone it covers:
    addhs r0, r0, #7           @ levels 8-11
    and r0, r0, #0xf           @ (a byte past the paints stays inside the function's own bytes)
    bx lr
""", 0x712c48)
assert len(enc) == 28
put(0x712c48, bytes(enc), expect=w(0xE5D00004, 0xE3500010))
assert u32(0x20ce70) == 0xad55ea and u32(0x20ce6c) == 0xE12FFF1E          # the table's address, after the bx lr
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm("""
    subs r3, r1, #8
    ldrlo r2, stock            @ levels 0-7: the game's table
    adrhs r2, paints           @ 8-11: ours
    movhs r1, r3
    add r1, r1, r1, lsl #1
    ldrb r3, [r1, r2]!
    strb r3, [r0]
    ldrb r3, [r1, #1]
    strb r3, [r0, #1]
    ldrb r3, [r1, #2]
    strb r3, [r0, #2]
    bx lr
paints:
    .byte """ + ", ".join(f"{(c >> 16) & 255}, {(c >> 8) & 255}, {c & 255}" for c in PAINTS) + """
    .space 8
stock:
    .word 0xad55ea
""", 0x20ce2c)
assert len(enc) == 0x48 and bytes(enc[-4:]) == w(0xad55ea), len(enc)
put(0x20ce2c, bytes(enc[:0x44]), expect=w(0xE59F203C, 0xE3510008))            # (the last word is already there)

print(f"cave space used: {_cave_ptr[0]-CAVE_LO:#x} of {CAVE_HI-CAVE_LO:#x} bytes")

# --- verify + emit ---------------------------------------------------------------------------
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
for ins in md.disasm(bytes(code[0x6a4598 - BASE:0x6a45c0 - BASE]), 0x6a4598):
    print(f"  {ins.address:#x}: {ins.mnemonic} {ins.op_str}")
ips = b"PATCH"
for addr in sorted(patches):
    off = addr - BASE; data = patches[addr]
    assert off != 0x454f46 and off < 0x1000000
    ips += off.to_bytes(3, "big") + len(data).to_bytes(2, "big") + data
ips += b"EOF"
out = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/code.ips"
open(out, "wb").write(ips)
print(f"wrote {out}: {len(patches)} records, {len(ips)} bytes")
if not FULL:
    missing = sorted(GLUE_SKIP - set(skipped))
    print(f"native hooks (hooks.txt \"at\"): {len(skipped)} patches left out" +
          (f"; no patch at {', '.join(hex(a) for a in missing)} (new native hooks)" if missing else ""))
