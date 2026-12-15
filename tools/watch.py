"""Take over the GDB connection, set a write watchpoint, report who writes, then keep the game running."""
import sys, struct, time, subprocess
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from gdb import Gdb
addrs = [int(x, 0) for x in sys.argv[1].split(",")]; addr = addrs[0]; nhits = int(sys.argv[2]) if len(sys.argv) > 2 else 3; WT = sys.argv[3] if len(sys.argv) > 3 else "2"
OUT = open(r"C:/Projects/acnl-outdoor-furniture/work/watch.log", "w", buffering=1)
def log(*a):
    s = " ".join(str(x) for x in a); print(s); OUT.write(s + "\n")
g = None
for _ in range(40):
    try: g = Gdb(timeout=15); break
    except OSError: time.sleep(0.25)
log("attached", g.cmd("?"))
log("Z:", [g.cmd(f"Z{WT},{a:x},4") for a in addrs])
hits = 0; t0 = time.time()
while True:
    st = g.cont(timeout=14000)
    r = g.regs(); pc = r[15]
    if hits < nhits and ("watch" in st or st.startswith("T05")):
        hits += 1
        try: sw = struct.unpack("<96I", g.rd(r[13], 0x180))
        except Exception: sw = ()
        log(f"HIT {hits} [{time.time()-t0:.1f}s] {st[:40]} pc={pc:#x} lr={r[14]:#x} r0={r[0]:#x} r1={r[1]:#x} r2={r[2]:#x} r4={r[4]:#x}")
        log("   stack code addrs:", " ".join(f"{x:x}" for x in sw if 0x100000 <= x < 0x839000 or 0xb00000 <= x < 0xe00000))
        if hits == nhits: log("z:", [g.cmd(f"z{WT},{a:x},4") for a in addrs]); log("watch removed; continuing as monitor")
        continue
    if not (0x100000 <= pc < 0x1000000):
        log(f"FAULT {st} pc={pc:#x} lr={r[14]:#x}"); break
