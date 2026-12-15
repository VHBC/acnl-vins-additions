"""Summarise CRO0 modules: segments, named/indexed exports, import modules."""
import struct, sys, os, glob

def cstr(d, off):
    end = d.index(b"\0", off)
    return d[off:end].decode("ascii", "replace")

def info(path, verbose=False):
    d = open(path, "rb").read()
    assert d[0x80:0x84] == b"CRO0", d[0x80:0x84]
    H = lambda o: struct.unpack_from("<I", d, o)[0]
    name_off = H(0x84)
    code_off, code_size, data_off, data_size = H(0xB0), H(0xB4), H(0xB8), H(0xBC)
    modname_off, modname_size = H(0xC0), H(0xC4)
    seg_off, seg_n = H(0xC8), H(0xCC)
    nexp_off, nexp_n = H(0xD0), H(0xD4)
    iexp_off, iexp_n = H(0xD8), H(0xDC)
    estr_off, estr_sz = H(0xE0), H(0xE4)
    imod_off, imod_n = H(0xF0), H(0xF4)
    ipatch_off, ipatch_n = H(0xF8), H(0xFC)
    nimp_off, nimp_n = H(0x100), H(0x104)
    iimp_off, iimp_n = H(0x108), H(0x10C)
    aimp_off, aimp_n = H(0x110), H(0x114)
    istr_off, istr_sz = H(0x118), H(0x11C)
    reloc_off, reloc_n = H(0x128), H(0x12C)
    name = cstr(d, name_off)
    print(f"== {os.path.basename(path)} name={name} size={len(d):#x} code={code_off:#x}+{code_size:#x} "
          f"data={data_off:#x}+{data_size:#x} bss={H(0x94):#x}")
    for i in range(seg_n):
        so, ss, st = struct.unpack_from("<III", d, seg_off + i * 12)
        print(f"   seg{i} off={so:#x} size={ss:#x} type={st}")
    print(f"   named exports={nexp_n} indexed exports={iexp_n} import modules={imod_n} "
          f"named imports={nimp_n} indexed imports={iimp_n} anon imports={aimp_n} relocs={reloc_n}")
    mods = []
    for i in range(imod_n):
        no, ih, ic, ah, ac = struct.unpack_from("<5I", d, imod_off + i * 20)
        mods.append((cstr(d, no), ic, ac))
    print("   imports from: " + ", ".join(f"{m}(idx {a}, anon {b})" for m, a, b in mods))
    if verbose:
        for i in range(nexp_n):
            no, seg = struct.unpack_from("<II", d, nexp_off + i * 8)
            print(f"   export {cstr(d, no)} seg{seg & 0xF}+{seg >> 4:#x}")
        for i in range(nimp_n):
            no, po = struct.unpack_from("<II", d, nimp_off + i * 8)
            print(f"   import {cstr(d, no)}")

paths = sys.argv[1:]
verbose = "-v" in paths
for p in [p for p in paths if p != "-v"]:
    for g in sorted(glob.glob(p)):
        info(g, verbose)
