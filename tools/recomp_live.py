"""Read the guest memory of the running PC game (ACNL.exe), read-only. Nothing is written and the game is not paused.

  from recomp_live import *     ->  rd(addr, n), u8, u16, u32, i32, f32
  python tools/recomp_live.py ADDR [N]     hex dump

How: the program keeps a page table (one host pointer per 4 KiB guest page). The game's code is found in the
process by a piece of work/code.bin, then the table by the pointers to three code pages in a row; entry k of it is
the host address of guest page k. The table's place is looked up again when the process is another one.
The Azahar scripting RPC (tools/rpc.py) does not exist in this program.
"""
import ctypes, ctypes.wintypes as w, struct, subprocess, sys, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
k = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_ulonglong), ("AllocationBase", ctypes.c_ulonglong),
                ("AllocationProtect", w.DWORD), ("PartitionId", w.WORD), ("RegionSize", ctypes.c_ulonglong),
                ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]


def _pid(name="ACNL.exe"):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True, creationflags=0x08000000).stdout
    for line in out.splitlines():
        p = line.split('","')
        if len(p) > 1 and p[0].strip('"').lower() == name.lower():
            return int(p[1])
    raise SystemExit(f"{name} is not running")


k.OpenProcess.restype = w.HANDLE
k.VirtualQueryEx.argtypes = [w.HANDLE, ctypes.c_ulonglong, ctypes.POINTER(MBI), ctypes.c_size_t]
k.VirtualQueryEx.restype = ctypes.c_size_t
k.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_ulonglong, ctypes.c_void_p, ctypes.c_size_t,
                                ctypes.POINTER(ctypes.c_size_t)]
PID = _pid()
H = k.OpenProcess(0x400 | 0x10, False, PID)          # query + read only
assert H, ctypes.get_last_error()


def host_read(a, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t()
    if not k.ReadProcessMemory(H, a, buf, n, ctypes.byref(got)):
        return None
    return buf.raw[:got.value]


def _scan(sig):
    """host addresses of sig in the process's committed memory"""
    a = 0
    m = MBI()
    while k.VirtualQueryEx(H, a, ctypes.byref(m), ctypes.sizeof(m)):
        base, size = m.BaseAddress, m.RegionSize
        a = base + size
        if m.State != 0x1000 or m.Protect & 0x101 or size > (1 << 34):
            continue
        off = 0
        while off < size:
            d = host_read(base + off, min(size - off, 1 << 24))
            if d:
                i = d.find(sig)
                while i >= 0:
                    yield base + off + i
                    i = d.find(sig, i + 1)
            off += 1 << 24


def _table():
    cache = f"{ROOT}/work/recomp_live_table.txt"
    try:
        pid, t = open(cache).read().split()
        if int(pid) == PID:
            return int(t, 16)
    except Exception:
        pass
    code = open(f"{ROOT}/work/code.bin", "rb").read()
    G = 0x2b355c                                      # a string in the code: the same bytes in every copy
    sig = code[G - 0x100000 - 0x20:G - 0x100000 + 0x40]
    for hit in _scan(sig):
        page = hit + 0x20 - G + 0x100000              # host address of guest 0x100000 in this copy
        for t in _scan(struct.pack("<3Q", page, page + 0x1000, page + 0x2000)):
            t -= 0x100 * 8
            open(cache, "w").write(f"{PID} {t:#x}")
            return t
    raise SystemExit("the game's page table was not found (is a game loaded?)")


T = _table()


def rd(a, n):
    out = b""
    while n > 0:
        p = struct.unpack("<Q", host_read(T + (a >> 12) * 8, 8))[0]
        if not p:
            raise RuntimeError(f"unmapped {a:#x}")
        c = min(n, 0x1000 - (a & 0xfff))
        out += host_read(p + (a & 0xfff), c)
        a += c
        n -= c
    return out


u8 = lambda a: rd(a, 1)[0]
u16 = lambda a: struct.unpack("<H", rd(a, 2))[0]
u32 = lambda a: struct.unpack("<I", rd(a, 4))[0]
i32 = lambda a: struct.unpack("<i", rd(a, 4))[0]
f32 = lambda a: struct.unpack("<f", rd(a, 4))[0]

if __name__ == "__main__":
    a = int(sys.argv[1], 0)
    n = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x40
    d = rd(a, n)
    for i in range(0, n, 16):
        print(f"{a + i:08x}  {d[i:i + 16].hex(' ')}")
