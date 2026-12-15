"""Thin wrapper over Azahar's scripting RPC (UDP 45987)."""
import sys, struct
sys.path.insert(0, r"C:/Games/Azahar/scripting")
from citra import Citra
c = Citra()
c.socket.settimeout(2.0)
def rd(a, n):
    out = b""
    while n > 0:
        k = min(n, 1024)
        r = c.read_memory(a, k)
        if r is None: raise RuntimeError(f"read failed at {a:#x}")
        out += r; a += k; n -= k
    return out
def u8(a): return rd(a, 1)[0]
def u16(a): return struct.unpack("<H", rd(a, 2))[0]
def u32(a): return struct.unpack("<I", rd(a, 4))[0]
def wr(a, b): return c.write_memory(a, bytes(b))
def w32(a, v): return wr(a, struct.pack("<I", v))
def w16(a, v): return wr(a, struct.pack("<H", v))
if __name__ == "__main__":
    try:
        print("code@0x100000:", rd(0x100000, 8).hex())
        print("room id:", hex(u8(u32(0x2f74d4) + 2)))
        print("BsFtrMgr global:", hex(u32(u32(0x690568) + 4)))
    except Exception as e:
        print("RPC not reachable:", type(e).__name__, e)
