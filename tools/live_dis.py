"""Disassemble live game memory (works for loaded CRO modules). usage: live_dis.py addr [count] [--func]"""
import sys, struct
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from rpc import *
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
a = int(sys.argv[1], 0); n = int(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("-") else 60
if "--func" in sys.argv:
    for _ in range(3000):
        if (u32(a) & 0xFFFF4000) == 0xE92D4000: break
        a -= 4
code = rd(a, n * 4)
for ins in md.disasm(code, a):
    note = ""
    if "[pc" in ins.op_str and ins.mnemonic.startswith(("ldr", "vldr")):
        try:
            off = int(ins.op_str.split("#")[1].rstrip("]"), 0); v = u32(ins.address + 8 + off)
            note = f"  ; ={v:#x}" + (f" ({struct.unpack('<f', struct.pack('<I', v))[0]:.5g})" if ins.mnemonic.startswith("vldr") or 0x3a000000 < v < 0x4a000000 or 0xba000000 < v < 0xca000000 else "")
        except Exception: pass
    if ins.mnemonic in ("bl", "b", "blx") and ins.op_str.startswith("#"):
        t = int(ins.op_str[1:], 0)
        try:
            w = u32(t)
            if w == 0xE51FF004: note = f"  ; -> thunk to {u32(t+4):#x}"
        except Exception: pass
    print(f"{ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{note}")
