"""Dump the process/actor factory table (pairs of [fn, factory]) with resolved class names."""
import struct, json, sys
sys.argv = sys.argv[:1] + ["callers", "0"]
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
import xr
u = xr.u32
# find table bounds around 0x9563cc
a = 0x9563c8
while u(a - 8) == 0x524b44: a -= 8
start = a
out = []
i = 0
while u(a) == 0x524b44:
    fac = u(a + 4)
    name = "?"
    size = None
    # scan factory: mov r0,#size ; push ; bl alloc ; ... b/bl ctor
    for ins in xr.md.disasm(xr.d[fac - xr.BASE: fac - xr.BASE + 64], fac):
        if ins.mnemonic == "mov" and ins.op_str.startswith("r0, #") and size is None:
            size = int(ins.op_str.split("#")[1], 0)
        if ins.mnemonic in ("b", "bl") and ins.address > fac + 8:
            tgt = int(ins.op_str.lstrip("#"), 0)
            if tgt == 0x529ddc: continue
            # look for vtable literal in ctor
            for j in xr.md.disasm(xr.d[tgt - xr.BASE: tgt - xr.BASE + 400], tgt):
                if j.mnemonic == "ldr" and "[pc" in j.op_str:
                    try:
                        off = int(j.op_str.split("#")[1].rstrip("]"), 0)
                        v = u(j.address + 8 + off)
                        if v in xr.VT: name = xr.VT[v]; break
                    except Exception: pass
            name = name if name != "?" else f"ctor@{tgt:#x}"
            ctor = tgt
            break
    out.append((i, a, fac, size, name))
    a += 8; i += 1
print(f"table {start:#x}..{a:#x}, {i} entries")
for i, a, fac, size, name in out:
    print(f"{i:#05x} {i:4d} factory={fac:#x} size={size if size is None else hex(size)} {name}")
