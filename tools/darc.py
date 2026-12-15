"""Read and write 3DS 'darc' archives (Layout/*.arc).

  python tools/darc.py list  <file.arc>
  python tools/darc.py x     <file.arc> <outdir>          extract every file
  python tools/darc.py pack  <indir> <out.arc> [ref.arc]  rebuild (file order and alignment copied from ref.arc)
"""
import os, struct, sys

def read(path):
    d = open(path, "rb").read()
    assert d[:4] == b"darc", "not a darc"
    hdr_size, version, total, tbl_off, tbl_len, data_off = struct.unpack_from("<HIIIII", d, 6)
    root_end = struct.unpack_from("<I", d, tbl_off + 8)[0]
    names_off = tbl_off + root_end * 12
    def name(o):
        e = d.index(b"\0\0", names_off + o)
        e += (e - names_off - o) & 1
        return d[names_off + o:e].decode("utf-16-le")
    out = []          # (path, offset, size)
    stack = [(root_end, "")]
    for i in range(root_end):
        while stack and i >= stack[-1][0]: stack.pop()
        no, off, size = struct.unpack_from("<III", d, tbl_off + i * 12)
        is_dir = no >> 24; nm = name(no & 0xFFFFFF)
        path = (stack[-1][1] + "/" + nm) if stack else nm
        if is_dir:
            stack.append((size, path))
        else:
            out.append((path.lstrip("/"), off, size))
    return d, out

def extract(arc, outdir):
    d, files = read(arc)
    for p, off, size in files:
        dst = os.path.join(outdir, *p.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(d[off:off + size])
    return files

def pack(indir, out, ref):
    """Rebuild with ref's directory tree, file order and per-file alignment, taking file bytes from indir."""
    d, files = read(ref)
    hdr_size, version, total, tbl_off, tbl_len, data_off = struct.unpack_from("<HIIIII", d, 6)
    root_end = struct.unpack_from("<I", d, tbl_off + 8)[0]
    table = bytearray(d[tbl_off:tbl_off + tbl_len])
    blob = bytearray(); first = None
    newoffs = {}
    for p, off, size in sorted(files, key=lambda f: f[1]):
        data = open(os.path.join(indir, *p.split("/")), "rb").read()
        align = 0x80 if p.lower().endswith(".bclim") else 0x20
        pos = data_off + len(blob)
        pad = (-pos) % align
        blob += bytes(pad); pos += pad
        newoffs[p] = (pos, len(data)); blob += data
    # patch the table entries (same order as read())
    fi = iter(files)
    for i in range(root_end):
        no, off, size = struct.unpack_from("<III", table, i * 12)
        if not (no >> 24):
            p = next(fi)[0]
            struct.pack_into("<II", table, i * 12 + 4, *newoffs[p])
    head = bytearray(d[:tbl_off]) + table
    head += bytes(data_off - len(head))
    res = head + blob
    struct.pack_into("<I", res, 12, len(res))
    open(out, "wb").write(res)

def pack_add(indir, out, ref, new_files):
    """Like pack(), plus new files appended to ref's LAST directory (e.g. "timg/x.bclim").
    Each new name must sort after that directory's existing names (case-insensitive), as the table is ordered."""
    d, files = read(ref)
    hdr_size, version, total, tbl_off, tbl_len, data_off = struct.unpack_from("<HIIIII", d, 6)
    n = struct.unpack_from("<I", d, tbl_off + 8)[0]
    names_off = tbl_off + n * 12
    ents = [list(struct.unpack_from("<III", d, tbl_off + i * 12)) for i in range(n)]
    names = bytearray(d[names_off:tbl_off + tbl_len])
    end = len(names)                                    # cut the table padding after the last name
    while end >= 4 and names[end - 4:end] == bytes(4): end -= 2
    names = names[:end]
    last_dir = max(i for i, e in enumerate(ents) if e[0] >> 24)
    assert ents[last_dir][2] == n, "last directory must run to the end of the table"
    paths = [f[0] for f in files]
    last_dirname, last_base = paths[-1].rsplit("/", 1)
    for rel in new_files:
        dirname, base = rel.rsplit("/", 1)
        assert last_dirname.lstrip("./") == dirname, rel
        assert base.lower() > last_base.lower(), "new name must sort last"
        no = len(names); names += (base + "\0").encode("utf-16-le")
        for e in ents:
            if e[0] >> 24 and e[2] == len(ents): e[2] += 1
        ents.append([no, 0, 0]); paths.append(last_dirname + "/" + base); last_base = base
    names += bytes(-(tbl_off + len(ents) * 12 + len(names)) % 4)
    tbl_len = len(ents) * 12 + len(names)
    data_off = (tbl_off + tbl_len + 0x1f) & ~0x1f
    blob = bytearray(); fi = 0
    for e in ents:
        if e[0] >> 24: continue
        p = paths[fi]; fi += 1
        data = open(os.path.join(indir, *p.lstrip("./").split("/")), "rb").read()
        align = 0x80 if p.lower().endswith(".bclim") else 0x20
        pos = data_off + len(blob); pad = (-pos) % align
        blob += bytes(pad); pos += pad
        e[1], e[2] = pos, len(data); blob += data
    head = bytearray(d[:tbl_off])
    for e in ents: head += struct.pack("<III", *e)
    head += names; head += bytes(data_off - len(head))
    res = head + blob
    struct.pack_into("<I", res, 12, len(res))
    struct.pack_into("<I", res, 0x14, tbl_len)
    struct.pack_into("<I", res, 0x18, data_off)
    open(out, "wb").write(res)

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "list":
        for p, off, size in read(sys.argv[2])[1]: print(f"{off:#8x} {size:8d} {p}")
    elif cmd == "x":
        for p, *_ in extract(sys.argv[2], sys.argv[3]): print(p)
    elif cmd == "pack":
        pack(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else sys.argv[2])
