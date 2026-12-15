"""Text width in the game's message font (Font/Garden_msg_size16.bcfnt, BCFNT/CFNT): per-character advance
from the CWDH tables, mapped through CMAP. Used to check that new dialogue lines fit the talk window.

  python tools/fontwidth.py "some line"          width in font pixels
"""
import os, struct, sys
FONT = r"C:/Projects/acnl-outdoor-furniture/work/rx/romfs/Font/Garden_msg_size16.bcfnt"

class Font:
    def __init__(self, path=FONT):
        d = open(path, "rb").read()
        assert d[:4] == b"CFNT", d[:4]
        hdr = struct.unpack_from("<H", d, 6)[0]
        self.cmap, self.widths = {}, {}
        off = hdr
        n = struct.unpack_from("<I", d, 0x10)[0]
        finf = d.find(b"FINF")
        self.default = d[finf + 0x10 + 2] if finf >= 0 else 10   # FINF default width: left, glyph, char
        for _ in range(n):
            tag = d[off:off + 4]; size = struct.unpack_from("<I", d, off + 4)[0]
            if tag == b"CWDH":
                start, end = struct.unpack_from("<HH", d, off + 8)
                for i in range(end - start + 1):
                    left, glyph, char = struct.unpack_from("<bBB", d, off + 0x10 + 3 * i)
                    self.widths[start + i] = char
            elif tag == b"CMAP":
                lo, hi, method = struct.unpack_from("<HHH", d, off + 8)
                body = off + 0x14
                if method == 0:                                   # direct: index = offset + (code - lo)
                    first = struct.unpack_from("<H", d, body)[0]
                    for c in range(lo, hi + 1): self.cmap[c] = first + (c - lo)
                elif method == 1:                                 # table
                    for i, c in enumerate(range(lo, hi + 1)):
                        g = struct.unpack_from("<H", d, body + 2 * i)[0]
                        if g != 0xffff: self.cmap[c] = g
                elif method == 2:                                 # scan: count, (code, index) pairs
                    cnt = struct.unpack_from("<H", d, body)[0]
                    for i in range(cnt):
                        c, g = struct.unpack_from("<HH", d, body + 2 + 4 * i)
                        self.cmap[c] = g
            off += size
            if off >= len(d): break

    def width(self, text):
        return sum(self.widths.get(self.cmap.get(ord(ch), -1), self.default) for ch in text)

if __name__ == "__main__":
    f = Font()
    for t in sys.argv[1:]: print(f.width(t), repr(t))
