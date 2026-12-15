"""Small MSBT / UMSBT editing helpers (on top of build_title's section packer).

  parts(umsbt) -> [msbt bytes per language]          join(parts) -> umsbt bytes
  messages(msbt) -> (labels {index: name}, [raw message bytes])
  rebuild(msbt, raw_list, names) -> msbt with exactly these messages and labels (attributes zeroed for new ones)
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt


def parts(d):
    if d[:8] == b"MsgStdBn":
        return [d]
    hdr = struct.unpack_from("<I", d, 0)[0]
    out = []
    for i in range(0, hdr, 8):
        o, s = struct.unpack_from("<II", d, i)
        out.append(d[o:o + s] if s else b"")
    return out


def join(ps):
    hdr = 8 * len(ps)
    out = bytearray(hdr)
    body = b""
    for i, m in enumerate(ps):
        if not m:
            continue
        struct.pack_into("<II", out, i * 8, hdr + len(body), len(m))
        body += m
        body += bytes(-len(body) % 16)
    return bytes(out) + body


def messages(m):
    secs = dict(bt.sections(m))
    t = secs[b"TXT2"]
    n = struct.unpack_from("<I", t, 0)[0]
    offs = [struct.unpack_from("<I", t, 4 + i * 4)[0] for i in range(n)] + [len(t)]
    raws = [t[offs[i]:offs[i + 1]] for i in range(n)]
    labels = {}
    if b"LBL1" not in secs:              # (Script/Str files: found by number, no labels)
        return labels, raws
    l = secs[b"LBL1"]
    nb = struct.unpack_from("<I", l, 0)[0]
    for i in range(nb):
        c, o = struct.unpack_from("<II", l, 4 + i * 8)
        for _ in range(c):
            ln = l[o]
            labels[struct.unpack_from("<I", l, o + 1 + ln)[0]] = l[o + 1:o + 1 + ln].decode()
            o += 5 + ln
    return labels, raws


def rebuild(m, raws, names):
    """names[i]: message i's label. The stock attributes stay for the messages that were there."""
    secs = dict(bt.sections(m))
    order = [t for t, _ in bt.sections(m)]
    out = struct.pack("<I", len(raws))
    pos = 4 + 4 * len(raws)
    blob = b""
    for r in raws:
        out += struct.pack("<I", pos + len(blob))
        blob += r
    secs[b"TXT2"] = out + blob
    if b"ATR1" in secs:
        a = secs[b"ATR1"]
        cnt, esz = struct.unpack_from("<II", a, 0)
        old = [a[8 + i * esz:8 + (i + 1) * esz] for i in range(cnt)]
        new = [old[i] if i < cnt else bytes(esz) for i in range(len(raws))]
        secs[b"ATR1"] = struct.pack("<II", len(raws), esz) + b"".join(new)
    if b"LBL1" not in secs:
        return bt.pack_sections(m, [(t, secs[t]) for t in order])
    l = secs[b"LBL1"]
    nb = struct.unpack_from("<I", l, 0)[0]
    buckets = [[] for _ in range(nb)]
    for idx, name in enumerate(names):
        buckets[bt.label_hash(name, nb)].append((name, idx))
    head = struct.pack("<I", nb)
    pos = 4 + 8 * nb
    lb = b""
    for b in buckets:
        head += struct.pack("<II", len(b), pos + len(lb))
        for name, idx in b:
            lb += bytes([len(name)]) + name.encode() + struct.pack("<I", idx)
    secs[b"LBL1"] = head + lb
    return bt.pack_sections(m, [(t, secs[t]) for t in order])


def text(s):
    return bt.u16(s) + b"\0\0"
