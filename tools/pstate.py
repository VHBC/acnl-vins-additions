"""Log the local player's state-id transitions (player+0x1a9) for N seconds."""
import sys, time, struct
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from rpc import *
dur = float(sys.argv[1]) if len(sys.argv) > 1 else 25
def player():
    for i in range(4):
        p = u32(0xa84790 + 0x29204 + 4 * i)
        if p: return p
    return 0
p = player(); print("player", hex(p), "room", hex(u8(u32(0x2f74d4) + 2)))
last = None; t0 = time.time(); out = []
while time.time() - t0 < dur:
    b = rd(p + 0x1a8, 4); st = b[1]
    extra = rd(p + 0x8c8, 8)
    if st != last:
        out.append(f"[{time.time()-t0:5.2f}] state {st:#x} (prev {b[2]:#x})  +0x8c8..: {extra.hex()}")
        last = st
print("\n".join(out))
open(r"C:/Projects/acnl-outdoor-furniture/work/pstate.log", "w").write("\n".join(out))
