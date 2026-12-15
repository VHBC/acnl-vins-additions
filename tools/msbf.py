"""Dump an MSBF flowchart (FLW3 nodes + FEN1 labels)."""
import struct, sys
def parse(path):
    d = open(path, 'rb').read()
    assert d[:8] == b'MsgFlwBn'
    nsec = struct.unpack_from('<H', d, 0xe)[0]
    off = 0x20; secs = {}
    for _ in range(nsec):
        tag = d[off:off+4]; size = struct.unpack_from('<I', d, off+4)[0]
        secs[tag] = d[off+0x10:off+0x10+size]; off = (off + 0x10 + size + 15) & ~15
    f = secs[b'FLW3']; nn, nb = struct.unpack_from('<HH', f, 0)
    nodes = [struct.unpack_from('<BBHHHHHHH', f, 0x10 + i*16) for i in range(nn)]
    bt = [struct.unpack_from('<H', f, 0x10 + nn*16 + i*2)[0] for i in range(nb)]
    labels = {}
    if b'FEN1' in secs:
        e = secs[b'FEN1']; n = struct.unpack_from('<I', e, 0)[0]
        for i in range(n):
            cnt, o = struct.unpack_from('<II', e, 4 + i*8)
            for _ in range(cnt):
                ln = e[o]; name = e[o+1:o+1+ln].decode(); idx = struct.unpack_from('<I', e, o+1+ln)[0]
                labels[idx] = name; o += 1 + ln + 4
    return nodes, bt, labels, d
if __name__ == '__main__':
    nodes, bt, labels, _ = parse(sys.argv[1])
    T = {1: 'MSG', 2: 'BRANCH', 3: 'EVENT', 4: 'ENTRY', 5: 'JUMP'}
    for i, n in enumerate(nodes):
        t, sub, a, b, c, nxt, e, g, h = n
        extra = ''
        if t == 2: extra = ' -> ' + str(bt[g:g+e]) if False else f' cases={bt[h:h+g]}'
        print(f'{i:3d} {T.get(t,t):6s} sub={sub:3d} raw={a:04x} {b:04x} {c:04x} next={nxt if nxt!=0xffff else -1:4d} {e:04x} {g:04x} {h:04x}{extra} {labels.get(i,"")}')
    print('branch table', bt)
