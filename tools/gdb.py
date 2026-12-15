"""Minimal GDB remote-serial-protocol client for Azahar's GDB stub (ARM32)."""
import socket, struct, time

class Gdb:
    def __init__(self, host="127.0.0.1", port=24689, timeout=10):
        self.s = socket.create_connection((host, port), timeout=timeout)
        self.s.settimeout(timeout)
        self.buf = b""
    def _send(self, payload: str):
        p = payload.encode()
        pkt = b"$" + p + b"#" + f"{sum(p) & 0xff:02x}".encode()
        self.s.sendall(pkt)
    def _recv(self, timeout=None):
        if timeout is not None: self.s.settimeout(timeout)
        while True:
            i = self.buf.find(b"$")
            j = self.buf.find(b"#", i + 1) if i >= 0 else -1
            if i >= 0 and j >= 0 and len(self.buf) >= j + 3:
                data = self.buf[i + 1:j]
                self.buf = self.buf[j + 3:]
                self.s.sendall(b"+")
                return data.decode("latin1")
            chunk = self.s.recv(65536)
            if not chunk: raise ConnectionError("gdb stub closed")
            self.buf += chunk
    def cmd(self, payload, timeout=10):
        self._send(payload)
        return self._recv(timeout)
    def regs(self):
        r = self.cmd("g")
        vals = [struct.unpack("<I", bytes.fromhex(r[i * 8:i * 8 + 8]))[0] for i in range(16)]
        return vals
    def reg(self, n):
        return struct.unpack("<I", bytes.fromhex(self.cmd(f"p{n:x}")[:8]))[0]
    def set_reg(self, n, v):
        return self.cmd(f"P{n:x}={struct.pack('<I', v).hex()}")
    def rd(self, a, n):
        out = b""
        while n > 0:
            k = min(n, 0x400)
            r = self.cmd(f"m{a:x},{k:x}")
            if r.startswith("E"): raise RuntimeError(f"read {a:#x}: {r}")
            out += bytes.fromhex(r); a += k; n -= k
        return out
    def u32(self, a): return struct.unpack("<I", self.rd(a, 4))[0]
    def wr(self, a, b):
        return self.cmd(f"M{a:x},{len(b):x}:{bytes(b).hex()}")
    def bp(self, a):  return self.cmd(f"Z0,{a:x},4")
    def unbp(self, a): return self.cmd(f"z0,{a:x},4")
    def cont(self, timeout=600):
        self._send("c")
        return self._recv(timeout)
    def step(self): return self.cmd("s")
    def interrupt(self):
        self.s.sendall(b"\x03")
        return self._recv(10)
    def detach(self):
        try: self._send("D")
        except Exception: pass
        self.s.close()
    def show(self):
        r = self.regs()
        print(" ".join(f"r{i}={v:08x}" for i, v in enumerate(r[:13])))
        print(f"sp={r[13]:08x} lr={r[14]:08x} pc={r[15]:08x}")
        return r
