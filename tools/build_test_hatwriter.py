"""Check tools/hat_writer.py and make test pieces with it (2026-11-18, step 3 of the head wear work):

  round trip   the afro cap's own parts written from the stripped template, read back, compared
  test_party_hat   a new mesh: a cone with stripes and a pompom ("hat", "cap")     main part only, hat template
  test_hair_wig    the afro wig's mesh as a hair-colour part only ("hat", "wig")     hair part only, hair template
  test_wglasses    the blue glasses' mesh through the writer ("accessory")           main part only, accessory template

-> mod/romfs/Item/Model/Custom/<name>/{model.bcres,item.json}

  python tools/build_test_hatwriter.py
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cgfx_model as cm  # noqa: E402
import hat_writer as hw  # noqa: E402
from build_test_headwear import rom_file, OUT  # noqa: E402

TEMPLATE = "Item/Model/hlmt_afro_cap.bcres"


def parts_of(data):
    """-> {material name: (vertices, triangles)} and textures {name: (w, h, rows top first)} of a stock hat file"""
    rd = cm.R(data)
    cmdl = rd.sections()[0][0][1]
    out = {}
    for p in cm.meshes(rd, cmdl, None):
        out[p.material] = ([(p.pos[i], p.uv[i], p.nrm[i]) for i in range(len(p.pos))], list(p.tris))
    return out, cm.textures(rd)


def round_trip():
    stock = rom_file(TEMPLATE)
    tmpl = hw.Template(stock).stripped()
    parts, tex = parts_of(stock)
    hv, ht = parts["h"]
    mv, mt = parts["hlmt_afro_cap_0"]
    w1, h1, r1 = tex["h"]
    w2, h2, r2 = tex["hlmt_afro_cap_0"]
    new = hw.build(tmpl, {"hair": (hv, ht, w1, h1, r1), "main": (mv, mt, w2, h2, r2)})
    back, btex = parts_of(new)
    worst = 0.0
    for name in ("h", "hlmt_afro_cap_0"):
        (a, at), (b, bt) = parts[name], back[name]
        assert len(a) <= len(b) and len(at) == len(bt), (name, len(a), len(b))
        for i, j in zip(at, bt):                              # same triangles, same corners
            pa, pb = a[i][0], b[j][0]
            worst = max(worst, max(abs(x - y) for x, y in zip(pa, pb)))
    terr = max(abs(c1 - c2) for (_, _, ra), (_, _, rb) in ((tex[k], btex[k]) for k in tex)
               for r_a, r_b in zip(ra, rb) for p, q in zip(r_a, r_b) for c1, c2 in zip(p, q))
    print(f"round trip: {len(stock)} -> {len(new)} bytes; worst position error {worst:.6f}; "
          f"worst texture error {terr} (ETC1 re-encoding)")
    return tmpl


def cone():
    """a party hat: a cone with a ball on top, worn over the crown like a cap (x = up). The "b" head (hair cut for a
    cap) ends flat at x 16.8 with radius ~9.2 and is ~10.5 wide at x 14; a stock cap reaches down to x 7.8, ~15 wide.
    (The first cone started at x 17, 9 wide: it perched on top of the head, user screenshot 2026-11-18.)"""
    vs, ts = [], []
    n, base, top, r = 16, 13.5, 31.0, 12.0
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0 = (base, r * math.sin(a0), r * math.cos(a0))
        p1 = (base, r * math.sin(a1), r * math.cos(a1))
        tip = (top, 0.0, 0.0)
        nrm = lambda a: (r / (top - base), math.sin(a), math.cos(a))
        i = len(vs)
        vs += [(p0, (k / n, 0.0), nrm(a0)), (p1, ((k + 1) / n, 0.0), nrm(a1)), (tip, ((k + 0.5) / n, 0.75), (1, 0, 0))]
        ts += [i, i + 2, i + 1]                               # outward facing
    # the pompom: a small octahedron on the tip, the top quarter of the texture
    c, s = (top + 1.5, 0.0, 0.0), 2.5
    pts = [(c[0] + s, 0, 0), (c[0] - s, 0, 0), (c[0], s, 0), (c[0], -s, 0), (c[0], 0, s), (c[0], 0, -s)]
    for a, b, d in [(0, 2, 4), (0, 4, 3), (0, 3, 5), (0, 5, 2), (1, 4, 2), (1, 3, 4), (1, 5, 3), (1, 2, 5)]:
        i = len(vs)
        for q in (a, b, d):
            p = pts[q]
            nn = tuple(p[k] - c[k] for k in range(3))
            vs.append((p, (0.5, 0.9), nn))
        ts += [i, i + 1, i + 2]
    w = h = 32
    rows = []
    for y in range(h):                                        # top row first: the top quarter white (pompom)
        if y < 8:
            rows.append([(250, 250, 250, 160)] * w)
        else:
            rows.append([((240, 70, 140, 110) if (x // 4) % 2 else (70, 190, 240, 110)) for x in range(w)])
    return vs, ts, w, h, rows


def write(folder, model, info):
    d = os.path.join(OUT, folder)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "model.bcres"), "wb").write(model)
    with open(os.path.join(d, "item.json"), "w", newline="\n") as fp:
        json.dump({"shop": False, "gifts": False, **info}, fp, indent=2)
        fp.write("\n")
    print(f"{folder}: {len(model)} bytes")


def main():
    round_trip()
    tmpl = {k: hw.Template(rom_file(path)).stripped() for k, path in hw.TEMPLATES.items()}   # as the add-on does
    write("test_party_hat", hw.build(tmpl["hat"], {"main": cone()}),
          {"name": "test party hat", "type": "hat", "shape": "cap", "price": 520})
    wig, wtex = parts_of(rom_file("Item/Model/hlmt_wig_afro.bcres"))
    v, t = wig["h"]
    w, h, rows = wtex["h"]
    write("test_hair_wig", hw.build(tmpl["hair"], {"hair": (v, t, w, h, rows)}),
          {"name": "test hair wig", "type": "hat", "shape": "wig", "price": 1500})
    gl, gtex = parts_of(rom_file("Item/Model/acc_glass_blu.bcres"))
    v, t = gl["acc_glass_blu_0"]
    w, h, rows = gtex["acc_glass_blu_0"]
    rows = [[(255 - p[0], p[1], 255 - p[2], p[3]) for p in r] for r in rows]   # recoloured: tell it apart
    # (on the accessory template: its material cuts out alpha <= 128, so the stock lenses stay see-through; on the
    # afro cap's they drew as a solid bar, user screenshot 2026-11-18)
    write("test_wglasses", hw.build(tmpl["accessory"], {"main": (v, t, w, h, rows)}),
          {"name": "test writer glasses", "type": "accessory", "price": 320})


if __name__ == "__main__":
    main()
