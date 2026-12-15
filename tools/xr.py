"""Fast ARM-mode xref helpers over code.bin: BL/B callers, literal-pool refs, function disassembly.
usage: xr.py callers <addr> | refs <addr> | dis <addr> [maxinsns] | func <addr>
"""
import struct, sys, os, pickle, json
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
BASE = 0x100000
W = r"C:/Projects/acnl-outdoor-furniture/work/"
d = open(W + "code.bin", "rb").read()
TEXT_END = 0x100000 + 0x7387a8
words = struct.unpack_from(f"<{len(d)//4}I", d)
def u32(a): return words[(a - BASE) // 4]
IDX = W + "xr_index.pkl"
if os.path.exists(IDX):
    calls, lits = pickle.load(open(IDX, "rb"))
else:
    calls, lits = {}, {}
    nt = (TEXT_END - BASE) // 4
    for i in range(nt):
        w = words[i]
        if (w & 0x0E000000) == 0x0A000000 and (w >> 28) != 0xF:
            off = w & 0xFFFFFF
            if off & 0x800000: off -= 0x1000000
            tgt = BASE + i * 4 + 8 + off * 4
            if BASE <= tgt < TEXT_END:
                calls.setdefault(tgt, []).append((BASE + i * 4, bool(w & 0x01000000), w >> 28))
    for i, w in enumerate(words):
        if BASE <= w < BASE + len(d) + 0x180000:
            lits.setdefault(w, []).append(BASE + i * 4)
    pickle.dump((calls, lits), open(IDX, "wb"))
try:
    RT = json.load(open(W + "rtti.json"))
    VT = {vt: k for k, v in RT.items() for vt in v["vtables"]}
except Exception:
    VT = {}
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
def func_start(a):
    """Walk back to a likely prologue (push {..., lr} / stmdb sp!)."""
    a &= ~3
    for _ in range(4000):
        w = u32(a)
        if (w & 0xFFFF4000) == 0xE92D4000:   # push {...,lr}
            return a
        a -= 4
    return None
def dis(a, n=60, stop_at_ret=False):
    out = []
    for ins in md.disasm(d[a - BASE: a - BASE + n * 4], a):
        note = ""
        if "[pc" in ins.op_str and ins.mnemonic.startswith(("ldr", "vldr")):
            try:
                off = int(ins.op_str.split("#")[1].rstrip("]"), 0)
                v = u32(ins.address + 8 + off)
                note = f"  ; ={v:#x}" + (f" vtable {VT[v]}" if v in VT else "")
                if 0x839000 <= v < 0x945000:
                    s = d[v - BASE: v - BASE + 48].split(b"\0")[0]
                    if len(s) > 3 and all(32 <= c < 127 for c in s): note += f' "{s.decode()}"'
            except Exception: pass
        if ins.mnemonic in ("add", "sub") and ins.op_str.startswith(("r", "ip", "lr")) and ", pc, #" in ins.op_str:
            off = int(ins.op_str.split("#")[1], 0)
            v = ins.address + 8 + (off if ins.mnemonic == "add" else -off)
            s = d[v - BASE: v - BASE + 60].split(b"\0")[0]
            note = f"  ; ->{v:#x}" + (f' "{s.decode()}"' if len(s) > 3 and all(32 <= c < 127 for c in s) else "")
        out.append(f"{ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{note}")
        if stop_at_ret and (ins.mnemonic == "bx" or (ins.mnemonic.startswith("pop") and "pc" in ins.op_str) or (ins.mnemonic.startswith("ldm") and "pc" in ins.op_str)):
            break
    return out
if __name__ == "__main__":
    cmd = sys.argv[1]; a = int(sys.argv[2], 0)
    if cmd == "callers":
        for src, link, cond in calls.get(a, []):
            print(f"{src:#x} {'bl' if link else 'b'} (in func {func_start(src) or 0:#x})")
    elif cmd == "refs":
        for r in lits.get(a, []):
            fs = func_start(r) if r < TEXT_END else None
            print(f"{r:#x}" + (f" (lit pool; func ~{fs:#x})" if fs else " (data)"))
    elif cmd == "dis":
        print("\n".join(dis(a, int(sys.argv[3]) if len(sys.argv) > 3 else 60)))
    elif cmd == "func":
        print("\n".join(dis(a, int(sys.argv[3]) if len(sys.argv) > 3 else 400, True)))
