"""Dump messages from an ACNL .umsbt (container of per-language MSBT) or .msbt."""
import struct, sys
def split_umsbt(d):
    if d[:8] == b'MsgStdBn': return [d]
    out = []
    for i in range(0, struct.unpack_from('<I', d, 0)[0], 8):
        o, s = struct.unpack_from('<II', d, i)
        if s: out.append(d[o:o+s])
    return out
def parse(m):
    nsec = struct.unpack_from('<H', m, 0xe)[0]; off = 0x20; secs = {}
    for _ in range(nsec):
        tag = m[off:off+4]; size = struct.unpack_from('<I', m, off+4)[0]
        secs[tag] = m[off+0x10:off+0x10+size]; off = (off + 0x10 + size + 15) & ~15
    labels = {}
    l = secs.get(b'LBL1', bytes(4)); n = struct.unpack_from('<I', l, 0)[0]
    for i in range(n):
        cnt, o = struct.unpack_from('<II', l, 4 + i*8)
        for _ in range(cnt):
            ln = l[o]; labels[struct.unpack_from('<I', l, o+1+ln)[0]] = l[o+1:o+1+ln].decode(); o += 5 + ln
    t = secs[b'TXT2']; n = struct.unpack_from('<I', t, 0)[0]
    offs = [struct.unpack_from('<I', t, 4 + i*4)[0] for i in range(n)] + [len(t)]
    return labels, [t[offs[i]:offs[i+1]] for i in range(n)], secs
def render(raw):
    s = ''; i = 0
    while i + 1 < len(raw):
        c = struct.unpack_from('<H', raw, i)[0]; i += 2
        if c == 0x0e:
            g, ty, ln = struct.unpack_from('<HHH', raw, i); i += 6
            s += f'<{g}.{ty}:{raw[i:i+ln].hex()}>'; i += ln
        elif c == 0x0f:
            g, ty = struct.unpack_from('<HH', raw, i); i += 4; s += f'</{g}.{ty}>'
        elif c == 0: break
        elif c == 10: s += '\n'
        else: s += chr(c)
    return s
if __name__ == '__main__':
    ms = split_umsbt(open(sys.argv[1], 'rb').read())
    labels, txt, _ = parse(ms[int(sys.argv[2]) if len(sys.argv) > 2 else 0])
    want = [int(x, 0) for x in sys.argv[3:]]
    for i, r in enumerate(txt):
        if not want or i in want: print(f'[{i:#x} {labels.get(i,"")}] {render(r)}')
