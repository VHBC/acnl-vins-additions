"""Wait until the player is in a given room, then log state transitions and grab inputs for N seconds."""
import sys, time, struct
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from rpc import *
dur = float(sys.argv[1]); want_room = int(sys.argv[2], 0)
LOG = open(r"C:/Projects/acnl-outdoor-furniture/work/pwatch.log", "w", buffering=1)
def player():
    for i in range(4):
        try:
            p = u32(0xa84790 + 0x29204 + 4 * i)
            if p: return p
        except Exception: pass
    return 0
t_wait = time.time()
while time.time() - t_wait < 1800:
    try:
        if u8(u32(0x2f74d4) + 2) == want_room and player(): break
    except Exception: pass
    time.sleep(2)
p = player(); LOG.write(f"player {p:#x} in room {want_room:#x}\n")
last = None; t0 = time.time()
while time.time() - t0 < dur:
    try:
        cur = (u8(p + 0x1a9), u8(p + 0x91a) & 0x40, u8(p + 0x8c7) & 1)
    except Exception as e:
        LOG.write(f"read failed {e}\n"); break
    if cur != last:
        LOG.write(f"[{time.time()-t0:6.2f}] state={cur[0]:#x} A-held-bit={cur[1]:#x} touch-bit={cur[2]}\n"); last = cur
LOG.write("end\n")
