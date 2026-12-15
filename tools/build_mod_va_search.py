"""Build code.ips for the ACNL outdoor-furniture mod (USA Welcome amiibo, title 0004000000198E00)."""
import struct, sys, os
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
BASE = 0x100000
code = bytearray(open(r"C:/Projects/acnl-outdoor-furniture/work/code.bin", "rb").read())
orig = bytes(code)
patches = {}
CAVE_LO, CAVE_HI = 0x8387b0, 0x839000      # unused tail padding of the text segment
_cave_ptr = [CAVE_LO]
_written = {}
def next_cave():
    """Address for the next injected routine (bump allocator inside the text padding)."""
    return _cave_ptr[0]
def put(addr, data, expect=None):
    off = addr - BASE
    if expect is not None:
        assert orig[off:off + len(expect)] == expect, f"unexpected bytes at {addr:#x}: {orig[off:off+len(expect)].hex()}"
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
DEV_EXTRA, STAGE_EXTRA, DLL_EXTRA = 0x1000000, 0xC00000, (0x54 - 0x37) << 15
for lit in (0x11cc50, 0x11ca98):
    put(lit, w(0x31b8000 + DEV_EXTRA), expect=w(0x31b8000))
for ins in (0x11cbd4, 0x11cbfc):        # heap = avail - 0x3000000 - 0x1b8000  ->  avail - 0x4000000 - 0x1b8000
    put(ins, w(0xE28004FC), expect=w(0xE28004FD))
put(0x100318, w(0xeb8000 + STAGE_EXTRA), expect=w(0xeb8000))
put(0x11d444, w(0x3cd800 + DLL_EXTRA), expect=w(0x3cd800))

# --- D. Furniture budget for town rooms -------------------------------------------------------
# Table 0x889308[room] is both the max furniture count and the number of 96000-byte model banks
# BsFtrMgr reserves. Stock value 38 (3.6 MB) only fits thanks to patch G; override with TOWN_FTR.
TOWN_FTR = int(os.environ.get("TOWN_FTR", "38"))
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
ISFTR = next_cave()            # r1 = item ID (mark ignored) -> flags LS when it is a furniture item; clobbers r1, r2
asm('''
    bic r1, r1, #0x8000        @ PLACED_MARK = item-ID bit 15 (set by "Display"; ID readers mask it off)
    ldr r2, =0x29df            @ first furniture item
    sub r1, r1, r2
    ldr r2, =0x6ec             @ 0x30cb - 0x29df
    cmp r1, r2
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
    ldrsh r2, [r0, #0x2e]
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
    moveq r2, #1
    moveq r0, #0
    str r2, [r1, #0x40]        @ PLACE_MODE (cleared by any other selection)
    cmp r0, #0x2a
    mov r5, r0
    b 0x19e8b8
'''
enc, _ = KASM(src, SELHOOK)
put(SELHOOK, bytes(enc), expect=bytes(len(enc)))
put(0x19e8b0, w(br(0x19e8b0, SELHOOK)))

# --- K. Map item setter FUN_00168868(x, y, layer, room, Item*): spawn on Display, despawn on overwrite
SETHOOK = next_cave()
assert u32(0x168868) == 0xE92D41F0                                   # push {{r4-r8, lr}}
src = f'''
    push {{r0-r7, lr}}          @ 9 words: Item* is at [sp, #36]
    bl VILLAGE_ADDR
    beq done                    @ outdoor rooms only
    ldr r4, =0x{MAILBOX_:x}
    ldr r5, [sp, #36]
    ldr r6, [sp]
    ldr r7, [sp, #4]
    and r6, r6, #0xff
    and r7, r7, #0xff
    ldr r0, =0x9c7a14           @ furniture actor slot array
    mov r1, #0
scan:
    ldr r2, [r0, r1, lsl #2]
    cmp r2, #0
    beq next
    add r3, r2, #0x500
    ldrb ip, [r3, #0xec]
    cmp ip, #3                  @ leave the game's own mode-3 actors (benches) alone
    beq next
    push {{r0, r1, r2, r3}}
    sub sp, sp, #8
    add r2, r2, #0x14           @ actor position -> current tile (the +0x5e8 tile goes stale after a move)
    mov r0, sp
    add r1, sp, #4
    bl 0x3171b4
    ldr r0, [sp]
    ldr r1, [sp, #4]
    add sp, sp, #8
    cmp r0, r6
    cmpeq r1, r7
    pop {{r0, r1, r2, r3}}
    bne next
    push {{r0, r1}}
    mov r0, r2
    bl 0x5204b0                 @ delete the furniture actor standing on this tile
    pop {{r0, r1}}
next:
    add r1, r1, #1
    cmp r1, #0x30
    blt scan
    ldr r0, [r4, #0x40]
    cmp r0, #0
    beq done
    ldrh r1, [r5]
    bl ISFTR_ADDR
    bhi done
    mov r0, #0
    str r0, [r4, #0x40]         @ consume PLACE_MODE
    mov r0, #4
    mov r1, #0
    bl 0x5c33cc                 @ local player object or 0
    subs r3, r0, #0
    beq norot
    add r0, r0, #0x2e
    bl 0x691598                 @ (u16* yaw) -> quadrant 0..3
    add r3, r0, #2
    and r3, r3, #3              @ face the player, as indoor placement does
norot:
    strb r3, [r4, #10]          @ rotation for the spawn request
    sub sp, sp, #0x24           @ 6 stack args + 12 bytes for the validator's result
    str r5, [sp]                @ Item*
    mov r0, #0
    str r0, [sp, #4]            @ layer 0
    str r0, [sp, #0x10]
    str r0, [sp, #0x14]
    mvn r0, #0
    str r0, [sp, #8]            @ no "player's own tile" test
    str r0, [sp, #0xc]
    add r0, sp, #0x18
    mov r1, r6
    mov r2, r7
    bl 0x692afc                 @ indoor placement validator: every footprint tile exists, is empty, terrain ok
    add sp, sp, #0x24
    cmp r0, #0
    bne done                    @ refused: leave the item unmarked, it lands as an ordinary dropped item
    ldrh r1, [r5]
    orr r1, r1, #0x8000         @ PLACED_MARK = item-ID bit 15
    strh r1, [r5]               @ the actor keeps the marked ID too, so moves write it back marked
    ldrh r2, [r5, #2]
    orr r1, r1, r2, lsl #16
    str r1, [r4, #4]            @ spawn request for the frame hook: item (clean ID + flags)
    strb r6, [r4, #8]           @ x
    strb r7, [r4, #9]           @ y
    mov r1, #1
    strb r1, [r4, #11]          @ mode 1
    str r1, [r4]                @ trigger
done:
    pop {{r0-r7, lr}}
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
PICKHOOK = next_cave()
assert u32(0x67824c) == br(0x67824c, 0x660a4c, link=True)
src = '''
    push {r4-r7, lr}            @ caller's stack args now at [sp,#20] (0) and [sp,#24] (queryOnly)
    mov r4, r0                  @ r4 = player
    ldr r5, [sp, #24]           @ r5 = queryOnly
    sub sp, sp, #0x14           @ [sp],[sp,#4] = stack args for 0x660a4c; [sp,#8..0x13] = vec3 / tile x,y
    add r7, r4, #0xb00
    add r7, r7, #0xa4           @ r7 = target record = player+0xba4 (0x1c bytes, the game's own buffer)
    mov r0, r7
    mov r1, #0
    bl 0x691210                 @ furniture index in front (<0: none / plain item); may fill the record
    cmp r0, #0
    blt tryfront
    mov r6, r0
    bl 0x4ea048                 @ r0 = actor slot array (0x9c7a14)
    mov r1, r6
    bl 0x4e958c                 @ actor for that index (0 if out of range)
    cmp r0, #0
    bne have
tryfront:
    mov r0, r4
    add r1, sp, #8
    bl 0x7635c4                 @ point 12.0 in front of the player
    add r0, sp, #8
    add r1, sp, #12
    mov r2, r0
    bl 0x3171b4                 @ world pos -> tile; x -> [sp,#8], y -> [sp,#12] (in place is safe)
    bl 0x4e0cb0                 @ r0 = occupancy grid
    ldr r1, [sp, #8]
    ldr r2, [sp, #12]
    mov r3, #0
    bl 0x4e9a28                 @ furniture actor covering that tile (any footprint tile), or 0
    cmp r0, #0
    beq normal
have:
    mov r6, r0                  @ r6 = actor
    add r3, r0, #0x500
    ldrb r2, [r3, #0xec]
    cmp r2, #3                  @ the game's own mode-3 actors (benches): stock behaviour
    beq normal
    ldrh r2, [r3, #0xe4]
    tst r2, #0x8000             @ only furniture carrying PLACED_MARK
    beq normal
    ldrb r2, [r3, #0xf8]
    cmp r2, #2                  @ actor must be idle (indoor rule: vtable+0x90 = FUN_007513fc)
    bne no
    cmp r5, #0
    bne yes                     @ query only: there is something to pick up
    ldr r0, [r3, #0x54]         @ --- fill the record exactly as FUN_00692160 does for a floor piece ---
    str r0, [r7]                @ +0x00 pos.x  (actor world position, same source as FUN_00751410)
    ldr r0, [r3, #0x64]
    str r0, [r7, #4]            @ +0x04 pos.y
    ldr r0, [r3, #0x74]
    str r0, [r7, #8]            @ +0x08 pos.z
    ldr r0, [r3, #0xe4]         @ actor item (u16 id, u16 flags)
    bic r0, r0, #0x8000         @ drop PLACED_MARK (ID bit 15)
    str r0, [r7, #0xc]          @ +0x0c display item (player+0xbb0)
    str r0, [r7, #0x10]         @ +0x10 pocket item  (player+0xbb4)
    ldr r0, =0x41a00000
    str r0, [r7, #0x14]         @ +0x14 float 20.0 (layer 0)
    mov r0, #0
    strh r0, [r7, #0x18]        @ +0x18 layer 0, +0x19 kind 0 (floor)
    add r0, r7, #0x10
    bl 0x6ba62c                 @ variant -> base normalisation in place (second half of FUN_006ba614)
    bl 0x4ea048
    mov r1, r6
    bl 0x7455cc                 @ actor -> slot index (-1 if not found)
    cmp r0, #0
    blt no
    str r0, [r4, #0xba0]        @ player+0xba0 = actor index (state 0x43 passes it to FUN_004e19d4)
    ldrb r0, [r4, #0x1ac]       @ --- pockets full? (same sequence as 0x677ff8) ---
    bl 0x2fe8a8                 @ player data for that player index, or 0
    cmp r0, #0
    addne r0, r0, #0x6000
    addsne r0, r0, #0xbd0       @ pocket array (16 items)
    blne 0x7241b0               @ first free slot, -1 = none
    cmp r0, #0
    bge go
    add r0, r7, #0x10
    bl 0x769840                 @ would this item occupy a pocket slot?
    cmp r0, #0
    beq go
    mov r0, r4
    mov r1, #0x18               @ message 0x18
    mov r2, #0                  @ file 0 = "SYS_Player"
    mov r3, r7                  @ Vec3* the player looks at
    bl 0x67f0c8                 @ -> state 0x29
yes:
    mov r0, #1
    b out
go:
    mov r0, r4
    mov r1, #0x43
    mov r2, #0
    mov r3, #0
    bl 0x64d0b8                 @ indoor pickup state; result is the handler's return value
    b out
no:
    mov r0, #0
    b out
normal:
    mov r0, #0
    str r0, [sp]
    str r5, [sp, #4]
    mov r0, r4
    mvn r1, #0
    mvn r2, #0
    mov r3, #0
    bl 0x660a4c                 @ stock outdoor pickup
out:
    add sp, sp, #0x14
    pop {r4-r7, pc}
'''
enc, _ = KASM(src, PICKHOOK)
put(PICKHOOK, bytes(enc), expect=bytes(len(enc)))
put(0x67824c, w(br(0x67824c, PICKHOOK, link=True)))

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
put(0x29da14, w(br(0x29da14, CAVE2_LO, link=True)))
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
DBG = 0x944e90               # +0 u8 flag "storage opened from the debug tab", +4 10 scratch Items
DBG_PAGES = int(os.environ.get("DBG_PAGES", "180"))
put(DBG, bytes(0x2c), expect=bytes(0x2c))
assert struct.unpack_from("<B", orig, 0x85376c + 5 - BASE)[0] == 7
put(0x85376c + 5, bytes([0x89]))                                  # tab 5 -> menu 0x89 (storage)
put(0x6d5014, w(0xE3A00001), expect=w(br(0x6d5014, 0x300904, link=True)))   # show tab 5 offline too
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
    .byte 4, {4 + 2}, {4 + 2 + 12}, {4 + 2 + 12 + 25}
    .byte 0x5, 0xff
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
BLOB, BLOB_SIZE = 0xAF9000, 0x40000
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
exh = bytearray(open(r"C:/Projects/acnl-outdoor-furniture/work/exheader.bin", "rb").read())
assert struct.unpack_from("<I", exh, 0x3C)[0] == 0x175d54
struct.pack_into("<I", exh, 0x3C, 0x175d54 + BLOB_SIZE)
open(r"C:/Projects/acnl-outdoor-furniture/mod/exheader.bin", "wb").write(exh)

# --- E. (debug) spawn mailbox: hook BsFtrMgr's per-frame method to spawn furniture on request ----
if True:   # the frame hook is required: it services Display spawns and the leaf sweep
    from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
    CAVE, MAILBOX = next_cave(), 0x944e00
    # Heap free-size readout for run_test.py; costs a free-list walk per frame, so off unless asked for.
    HEAPDBG = '        ldr r0, =0x952c3c          @ heap BsFtrMgr allocates its banks from\n        ldr r0, [r0]\n        cmp r0, #0\n        beq noheap\n        str r0, [r4, #28]\n        ldr r1, [r0]\n        ldr r1, [r1, #0x3c]        @ sead::Heap::getFreeSize\n        blx r1\n        str r0, [r4, #20]\n        ldr r0, [r4, #28]\n        ldr r1, [r0]\n        ldr r2, [r1, #0x40]        @ getMaxAllocatableSize(align)\n        mov r1, #4\n        blx r2\n        str r0, [r4, #24]\n' if os.environ.get("DEBUG_HEAP", "0") == "1" else ""   # text tail padding / rodata tail padding
    src = f'''
        push {{r0-r7, lr}}
        ldr r4, =0x{MAILBOX:x}
        ldr r1, [r4, #16]
        add r1, r1, #1
        str r1, [r4, #16]          @ frame counter (proves the hook runs)
{HEAPDBG}    noheap:
        @ --- once per manager instance (60 frames after it appears): clear orphaned "occupied" markers ---
        ldr r0, [sp]               @ BsFtrMgr this
        ldr r1, [r4, #0x44]
        cmp r0, r1
        strne r0, [r4, #0x44]
        movne r1, #60
        strne r1, [r4, #0x48]
        ldr r1, [r4, #0x48]
        cmp r1, #0
        beq cl_done
        subs r1, r1, #1
        str r1, [r4, #0x48]
        bne cl_done
        bl 0x2f74c8
        mov r1, r0
        mov r0, #0x20
        bl 0x2f74e0                @ village rooms only (the occupancy grid covers tiles 16..95 x 16..79)
        cmp r0, #0
        beq cl_done
        ldr r7, =0x94cd20          @ sound manager: load the furniture sound file (sequence file 626, only in
        ldr r0, [r7]               @ the house-room sound groups) into slot 1 (slots 2-4 have no heap in town; 1 has one and is idle)
        mov r1, #1
        bl 0x71d2e4                @ slot-1 request busy?
        cmp r0, #0
        ldreq r0, [r7]
        ldreq r1, sndid
        moveq r2, #1
        bleq 0x2bc94c
        mov r6, #16
    cl_y:
        mov r5, #16
    cl_x:
        bl 0x6a5e34
        cmp r0, #0
        beq cl_done
        mov r1, r5
        mov r2, r6
        mov r3, #0
        bl 0x2feb00
        cmp r0, #0
        beq cl_next
        mov r7, r0
        ldrh r1, [r7]
        ldr r2, =0x7ffc            @ "occupied by multi-tile furniture" filler
        cmp r1, r2
        bne cl_next
        bl 0x4e0cb0
        mov r1, r5
        mov r2, r6
        mov r3, #0
        bl 0x4e9a28                @ is any furniture actually on this tile?
        cmp r0, #0
        bne cl_next
        ldr r1, =0x7ffe
        str r1, [r7]               @ no: make the tile empty again
    cl_next:
        add r5, r5, #1
        cmp r5, #96
        blt cl_x
        add r6, r6, #1
        cmp r6, #80
        blt cl_y
    cl_done:
        @ --- ground-item sweep: hide the leaf object of displayed furniture, refresh stale tiles ---
        ldr r0, =0x94ee60
        ldr r5, [r0]
        cmp r5, #0
        beq sweep_done
        add r5, r5, #0x3500
        ldr r5, [r5, #0xa4]        @ first static ground-item object (next at +8)
    sloop:
        cmp r5, #0
        beq sweep_done
        ldrh r1, [r5, #0x64]
        tst r1, #0x8000            @ PLACED_MARK
        beq snext
    bl ISFTR_ADDR
    bhi snext
        bl 0x6a5e34                @ current map
        cmp r0, #0
        beq snext
        ldr r1, [r5, #0x28]
        ldr r2, [r5, #0x2c]
        mov r3, #0
        bl 0x2feb00                @ item on the object's tile
        cmp r0, #0
        beq snext
        ldr r1, [r0]
        ldr r2, [r5, #0x64]
        cmp r1, r2
        beq snext
        ldr r0, [r5, #0x28]        @ tile no longer holds this item: rebuild it and stop for this frame
        ldr r1, [r5, #0x2c]
        mov r2, #0
        bl 0x59e65c
        b sweep_done
    snext:
        ldr r5, [r5, #8]
        b sloop
    sweep_done:
        ldr r1, [r4]
        cmp r1, #0
        beq done
        mov r1, #0
        str r1, [r4]               @ consume trigger
        sub sp, sp, #0x20
        ldrb r1, [r4, #10]
        str r1, [sp]               @ rotation
        mov r1, #0
        str r1, [sp, #4]
        ldrb r1, [r4, #11]
        str r1, [sp, #8]           @ mode
        ldrb r0, [r4, #8]
        ldrb r1, [r4, #9]
        mov r2, #1
        bl 0x59e65c                @ drop the tile's ground-item objects (incl. the fallen leaf) and rebuild it
        add r0, sp, #0x10          @ placement struct
        add r1, r4, #4             @ item
        ldrb r2, [r4, #8]          @ x
        ldrb r3, [r4, #9]          @ y
        bl 0x691544
        add r0, sp, #0x10
        bl 0x6904b4
        str r0, [r4, #12]          @ result: actor pointer
        add sp, sp, #0x20
    done:
        pop {{r0-r7, lr}}
        b 0x693d28
    sndid:
        .word 0x1000834
    '''
    enc, _ = KASM(src, CAVE)
    put(CAVE, bytes(enc), expect=bytes(len(enc)))
    put(0x8f8880, struct.pack("<I", CAVE), expect=struct.pack("<I", 0x693d28))
    print(f"debug hook: cave {CAVE:#x} ({len(enc)} bytes), mailbox {MAILBOX:#x}")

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
