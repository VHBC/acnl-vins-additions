"""Launch Azahar with ACNL, attach over GDB, free-run, and report state at a fault or after a time limit.
usage: run_test.py [seconds]   (emulator is left running unless --kill)"""
import sys, struct, time, subprocess, socket
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from gdb import Gdb
ROM = r"C:\Games\Azahar\roms\Animal Crossing - New Leaf - Welcome Amiibo USA.3ds"
limit = float(next((a for a in sys.argv[1:] if not a.startswith("-")), 90))
proc = subprocess.Popen([r"C:\Games\Azahar\ACNL.exe", ROM], cwd=r"C:\Games\Azahar")
g = None
for _ in range(120):
    try: g = Gdb(timeout=20); break
    except OSError: time.sleep(0.5)
if not g: print("could not attach"); sys.exit(1)
print("attached:", g.cmd("?"))
def modules():
    out = []
    try:
        m = g.u32(0x95168c)
        if not m: return "no module mgr"
        out.append(f"mgr={m:#x} state={g.rd(m+0xe24,2).hex()} loaded={g.u32(m+0x18)}/{g.u32(m+0x24)} req={g.u32(m+0xbe8)}/{g.u32(m+0xbf4)}")
        n = g.u32(m + 0x14); k = 0
        while n - 0x124 != m - 0x114 and k < 40:
            nm = g.rd(g.u32(n - 0x34), 24).split(b"\0")[0].decode("latin1")
            out.append(f"{nm}:{g.rd(n-4,1)[0]}")
            n = g.u32(n + 4); k += 1
    except Exception as e: out.append(f"(err {e})")
    return " ".join(out)
def state():
    try: return f"room={g.rd(g.u32(0x2f74d4)+2,1)[0]:#x} ftrmgr={g.u32(g.u32(0x690568)+4):#x} | {modules()}"
    except Exception as e: return f"state? {e}"
t0 = time.time(); last = 0; fault = False; nbt = 0
MB = 0x944e00
spawn = next((a.split("=")[1] for a in sys.argv if a.startswith("--spawn=")), None)   # item,x,y[,rot[,mode[,delay]]]
spawned_at = None; reported = False
while time.time() - t0 < limit:
    try: st = g.cont(timeout=max(1, limit - (time.time() - t0)))
    except (socket.timeout, TimeoutError):
        try: g.interrupt()
        except Exception as e: print("interrupt failed", e)
        break
    r = g.regs(); pc = r[15]
    if 0x100000 <= pc < 0x1000000:
        if time.time() - last > 6:
            last = time.time()
            try:
                hp = g.u32(MB + 28)
                if hp:
                    nm = g.rd(g.u32(hp + 0x14), 20).split(bytes(1))[0].decode("latin1")
                    mem = f"heap '{nm}' size={g.u32(hp+0x20)/1024:.0f}K free={g.u32(MB+20)/1024:.0f}K maxblock={g.u32(MB+24)/1024:.0f}K slots={sum(1 for k in range(48) if g.u32(0x9c7a14+4*k))}"
                else: mem = "heap n/a"
            except Exception as e: mem = f"mem? {e}"
            print(f"[{time.time()-t0:5.1f}] {mem} | {state()}")
        if spawn and spawned_at is None and time.time() - t0 > float((spawn.split(",") + [0]*6)[5] or 40):
            f = [int(x, 0) for x in spawn.split(",")] + [0, 1]
            item, x, y, rot, mode = f[0], f[1], f[2], f[3] if len(spawn.split(",")) > 3 else 0, f[4] if len(spawn.split(",")) > 4 else 1
            print(f"[{time.time()-t0:5.1f}] hook frames={g.u32(MB+16)}; requesting spawn item={item:#x} x={x} y={y} rot={rot} mode={mode}")
            g.wr(MB + 4, struct.pack("<IBBBB", item, x, y, rot, mode)); g.wr(MB, struct.pack("<I", 1))
            spawned_at = time.time()
        if spawned_at and not reported and time.time() - spawned_at > 4:
            reported = True
            a = g.u32(MB + 12)
            print(f"[{time.time()-t0:5.1f}] trigger={g.u32(MB)} actor={a:#x} frames={g.u32(MB+16)}")
            try:
                item = int(spawn.split(",")[0], 0)
                tbl = g.u32(0xa1838c + 4); info = tbl + ((item & 0x7fff) - 0x2000) * 0x1e
                ib = g.rd(info, 0x1e)
                print(f"   item tbl={tbl:#x} info={info:#x} kind={ib[0x11]:#x} raw={ib.hex()}")
                print(f"   pool@0x98af24:", " ".join(f"{v:08x}" for v in struct.unpack("<8I", g.rd(0x98af24, 32))), " flag94f310=", hex(g.u32(0x94f310)))
                print(f"   slots@0x9c7a14:", " ".join(f"{v:08x}" for v in struct.unpack("<12I", g.rd(0x9c7a14, 48))))
                m = g.u32(g.u32(0x690568) + 4)
                print("   mgr head:", g.rd(m, 0x20).hex(), "banks", g.u32(m + 0x18))
                kt = 0xa184e4
                print("   kinds -> 0xBC:", [hex(k) for k in range(0x56) if struct.unpack("<H", g.rd(kt + k * 2, 2))[0] == 0xbc])
                print("   last-created-profile var 0x94e476:", g.rd(0x94e476, 2).hex())
                for k in range(8):
                    sa = g.u32(0x9c7a14 + 4 * k)
                    if not sa: continue
                    b = g.rd(sa, 0x1c0)
                    w = struct.unpack("<112I", b)
                    fl = struct.unpack("<112f", b)
                    print(f"   actor{k} {sa:#x} vt={w[0]:#x} prof={w[3]&0xffff:#x}")
                    full = g.rd(sa, 0xb80)
                    tx, tz = int(fl[5] // 32), int(fl[7] // 32)
                    hits = [(o, full[o:o+9].hex()) for o in range(0, 0xb80 - 9) if full[o+4] == tx and full[o+5] == tz and 0x2000 <= struct.unpack_from("<H", full, o)[0] < 0x372b]
                    print(f"      pos=({fl[5]:.0f},{fl[6]:.0f},{fl[7]:.0f}) tile=({fl[5]/32:.1f},{fl[7]/32:.1f}) placement structs:", [(hex(o), v) for o, v in hits[:4]])
                    if k < 0:
                        for i in range(0, 0x1c0, 16): print(f"      +{i:03x}:", " ".join(f"{v:08x}" for v in w[i//4:i//4+4]), "|", " ".join(f"{x:9.2f}" if 1e-3 < abs(x) < 1e5 else "        ." for x in fl[i//4:i//4+4]))
            except Exception as e: print("   diag failed", e)
            if a:
                b = g.rd(a, 0x200)
                for i in range(0, 0x200, 16): print(f"   +{i:03x}:", " ".join(f"{v:08x}" for v in struct.unpack_from("<4I", b, i)))
        if "--bt" in sys.argv and time.time() - t0 > 25 and st.rstrip(";").endswith("thread:1") and nbt < 6:
            nbt += 1
            try:
                sw = struct.unpack("<160I", g.rd(r[13], 0x280))
                print(f"  bt pc={pc:#x} lr={r[14]:#x} r0={r[0]:#x} r1={r[1]:#x} r2={r[2]:#x} :", " ".join(f"{x:x}" for x in sw if 0x100000 <= x < 0x839000 or 0xb00000 <= x < 0xe00000))
            except Exception as e: print("  bt failed", e)
        continue
    fault = True
    print(f"[{time.time()-t0:5.1f}] FAULT {st} pc={pc:#x} lr={r[14]:#x}")
    print(" regs", " ".join(f"{v:08x}" for v in r))
    print(" ", state())
    for nm, a in (("Indoor",0x14f700),("Outdoor",0x14f868),("Village",0x14f898),("Ftr",0x14f918),("Ftr vt 0xBC",0x7f25a8),("Ftr vt 0xBD",0x7eba1c)):
        print(f"  import slot {nm:12s} {a:#x} = {g.u32(a):#x}")
    try:
        m = g.u32(0x95168c); n = g.u32(m + 0x14); k = 0
        while n - 0x124 != m - 0x114 and k < 40:
            o = n - 0x124
            nm = g.rd(g.u32(n - 0x34), 24).split(bytes(1))[0].decode("latin1")
            print(f"  modobj {nm:12s} {o:#x}:", " ".join(f"{x:08x}" for x in struct.unpack("<16I", g.rd(o + 0xe0, 0x40))))
            n = g.u32(n + 4); k += 1
    except Exception as e: print("  modobj dump failed", e)
    for hv in range(0x952c38, 0x952cac, 4):
        try:
            h = g.u32(hv)
            if not (0x08000000 <= h < 0x40000000): print(f"  heapvar {hv:#x} = {h:#x}"); continue
            w = struct.unpack("<24I", g.rd(h, 0x60))
            nm = ""
            for x in w[1:8]:
                if 0x100000 <= x < 0xb00000:
                    t = g.rd(x, 24).split(bytes(1))[0]
                    if len(t) > 2 and all(32 <= c < 127 for c in t): nm = t.decode(); break
            print(f"  heapvar {hv:#x} -> {h:#x} '{nm}':", " ".join(f"{x:08x}" for x in w[:20]))
        except Exception as e: print("  heap dump failed", hex(hv), e)
    try:
        b = g.rd(r[13], 0x40)
        for i in range(0, len(b), 16): print("   ", " ".join(f"{x:08x}" for x in struct.unpack_from("<4I", b, i)))
    except Exception as e: print(" stack read failed", e)
    break
if not fault: print(f"[{time.time()-t0:5.1f}] no fault; final {state()}")
if "--kill" in sys.argv: proc.kill(); print("emulator killed")
