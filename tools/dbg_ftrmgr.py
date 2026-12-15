"""Apply the outdoor-FtrMgr list patch at boot, then log furniture-manager lifecycle breakpoints until a fault."""
import sys, struct, time
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from gdb import Gdb
LOG = open(r"C:/Projects/acnl-outdoor-furniture/work/dbg.log", "a", buffering=1)
def log(*a):
    s = " ".join(str(x) for x in a); print(s); LOG.write(s + "\n")
g = Gdb(timeout=20)
log("halt:", g.cmd("?"))
LISTS = {
    0x88b524: [0x212,0x57,0xee,0x6c,0x186,0x112,0x11b,0x11c,0x11e,0x11d,0x26f,0x11f,0x121,0x68,0x203,0x58],
    0x88b564: [0x57,0xee,0x6c,0x186,0x112,0x11b,0x11c,0x11e,0x11d,0x26f,0x11f,0x121,0x68,0xf0,0x203,0x58],
}
new = 0x944c40
for desc, ids in LISTS.items():
    blob = b"".join(struct.pack("<HHI", i, 0, 0) for i in ids)
    log("wr list", g.wr(new, blob), "wr desc", g.wr(desc, struct.pack("<II", len(ids) << 16, new)), g.rd(desc, 8).hex())
    new += 0x90
BPS = {0x694430: "FtrMgr ctor", 0x690674: "FtrMgr setup(vt16)", 0x69452c: "FtrMgr dtor(vt1)", 0x6945c8: "FtrMgr dtor(vt0)",
       0x69056c: "FtrMgr vt17", 0x68fbf0: "FtrMgr vt18", 0x693d28: "FtrMgr vt9 execute", 0x693bfc: "FtrMgr vt12"}
for a in BPS: log("bp", hex(a), g.bp(a))
temp = {}
counts = {}
unk = {}
last_pc = None
nsp = 0
t0 = time.time()
while True:
    try:
        st = g.cont(timeout=3600)
    except Exception as e:
        log("cont ended:", type(e).__name__, e); break
    r = g.regs(); pc = r[15]
    if pc in temp:
        log(f"[{time.time()-t0:7.1f}]   return from {temp[pc]} -> r0={r[0]:#x}")
        g.unbp(pc); del temp[pc]; continue
    if pc in BPS:
        counts[pc] = counts.get(pc, 0) + 1
        if counts[pc] <= 6:
            room = g.rd(g.u32(0x2f74d4) + 2, 1)[0]
            log(f"[{time.time()-t0:7.1f}] {BPS[pc]} #{counts[pc]} r0={r[0]:#x} r1={r[1]:#x} lr={r[14]:#x} room={room:#x} ftrmgr={g.u32(g.u32(0x690568)+4):#x}")
            if r[14] not in temp and r[14] not in BPS:
                temp[r[14]] = BPS[pc]; g.bp(r[14])
        if counts[pc] == 6 and pc in (0x693d28, 0x693bfc):
            g.unbp(pc); log("   (silencing", BPS[pc], ")")
        # step over the breakpoint instruction
        g.unbp(pc); g.step(); g.bp(pc) if not (counts[pc] >= 6 and pc in (0x693d28, 0x693bfc)) else None
        continue
    spurious = 0x100000 <= pc < 0x2000000 and pc != last_pc
    last_pc = pc
    if spurious:
        nsp += 1
        if nsp <= 5 or nsp % 200 == 0: log(f"[{time.time()-t0:7.1f}] spurious stop #{nsp} {st[:6]} pc={pc:#x}")
        continue
    log(f"[{time.time()-t0:7.1f}] STOP {st} pc={pc:#x} lr={r[14]:#x}")
    log(" regs", " ".join(f"{v:08x}" for v in r))
    for base, n, nm in ((r[0], 0x40, "r0"), (r[4], 0x40, "r4"), (r[13], 0x180, "stack")):
        try:
            b = g.rd(base, n)
            log(" mem", nm, hex(base))
            for i in range(0, len(b) - 15, 16): log("   ", " ".join(f"{x:08x}" for x in struct.unpack_from("<4I", b, i)))
        except Exception as e:
            log(" mem", nm, "read failed", e)
    try: log(" ftrmgr", hex(g.u32(g.u32(0x690568) + 4)), "room", hex(g.rd(g.u32(0x2f74d4) + 2, 1)[0]))
    except Exception as e: log(e)
    break
log("done")
