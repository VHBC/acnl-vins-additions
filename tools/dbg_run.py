"""Attach, clear breakpoints, and let the game run; only stop on a real fault (pc outside code)."""
import sys, struct, time
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from gdb import Gdb
LOG = open(r"C:/Projects/acnl-outdoor-furniture/work/dbg.log", "a", buffering=1)
def log(*a):
    s = " ".join(str(x) for x in a); print(s); LOG.write(s + "\n")
g = Gdb(timeout=20)
log("---- free run ----", g.cmd("?"))
for a in (0x694430,0x690674,0x69452c,0x6945c8,0x69056c,0x68fbf0,0x693d28,0x693bfc,0x51ff64): g.unbp(a)
t0 = time.time(); n = 0; lastinfo = 0
def state():
    try: return f"room={g.rd(g.u32(0x2f74d4)+2,1)[0]:#x} ftrmgr={g.u32(g.u32(0x690568)+4):#x}"
    except Exception as e: return f"state? {e}"
while True:
    st = g.cont(timeout=7200)
    r = g.regs(); pc = r[15]; n += 1
    ok = 0x100000 <= pc < 0x1000000
    if ok:
        if time.time() - lastinfo > 5:
            lastinfo = time.time(); log(f"[{time.time()-t0:6.1f}] stop#{n} {st[:5]} pc={pc:#x} {state()}")
        continue
    log(f"[{time.time()-t0:6.1f}] FAULT {st} pc={pc:#x} lr={r[14]:#x} {state()}")
    log(" regs", " ".join(f"{v:08x}" for v in r))
    for base, nb, nm in ((r[0], 0x60, "r0"), (r[4], 0x60, "r4"), (r[13], 0x200, "stack")):
        try:
            b = g.rd(base, nb); log(" mem", nm, hex(base))
            for i in range(0, len(b) - 15, 16): log("   ", " ".join(f"{x:08x}" for x in struct.unpack_from("<4I", b, i)))
        except Exception as e: log(" mem", nm, "read failed", e)
    break
log("done (game left halted at fault)")
