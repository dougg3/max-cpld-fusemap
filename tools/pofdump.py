#!/usr/bin/env python3
"""Dump a POF in diff-friendly text forms.

  pofdump.py <file.pof> [--names names] [--hex]            -> stdout
  pofdump.py --pair <a.pof> <b.pof> <outdir> [--names names] -> writes a/b .struct.txt and .hex.txt, prints a summary

The structured dump has one line per product term, PIA mux, OE mux and I/O cell, each showing the raw
fuses ('#' = programmed, '.' = erased) followed by the decoded meaning, so meld/diff line up by location."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pof import packets, fuses as read_fuses, PofError
from decode import *

def header(path):
    out = []
    for tag, body in packets(open(path, 'rb').read()):
        if tag == 0x11: out.append(f'packet 0x11 fuse data: {len(body)-12} bytes')
        elif tag in (1, 2, 3): out.append(f'packet {tag}: {body.rstrip(bytes([0])).decode("latin1")!r}')
        else: out.append(f'packet {tag}: {body.hex()}')
    return out

def hexdump(f):
    by = bytearray((len(f) + 7) // 8)
    for i, b in enumerate(f):
        if b: by[i >> 3] |= 1 << (i & 7)
    return [f'{o:06x}: ' + ' '.join(f'{x:02x}' for x in by[o:o+16]) for o in range(0, len(by), 16)]

_warned = set()

def struct(f, nm, path=None):
    dec = Decoder(f); d = None
    if path or nm.L.name != dec.device:         # the Namer was made before the bitstream's device and part were known:
        pkg = 'TC44'                            # number pins by the part the POF names, as decode.py does
        if path:
            pkg, part, why = pof_package(path, dec.device, len(f))
            pindev = devices._device_of(part) if part else dec.device     # an alias (EPM7128A) numbers its own pins
            if why and (path, why) not in _warned:
                _warned.add((path, why))
                print(f'pofdump: {path}: {why}', file=sys.stderr)
        n2 = Namer(pkg=pkg, names=nm.names, device=pindev if path else dec.device); n2.lcnames = getattr(nm, 'lcnames', None); nm = n2
    if d is None:                               # decoded with the package's JTAG cells, as decode.py does
        d = dec.decode(jtag_cells=nm.jtag_lcs, pads=set(nm.lc2pin), vref=vref_cells(devices.PACKAGES[nm.part]))
        if path:                                # the same caveats decode.py prints
            for w in package_caveats(nm.part) + list(dict.fromkeys(dec.warn)):
                if (path, w) not in _warned:
                    _warned.add((path, w))
                    print(f'pofdump: {path}: {w}', file=sys.stderr)
    allpins = dict(nm.lc2pin)                   # bind() drops the JTAG pads while JTAG is on
    nm.bind(d, getattr(nm, 'lcnames', None))
    bits = lambda lo, n: ''.join('#' if f[lo+i] == 0 else '.' for i in range(n))
    Y = dec.L
    L = ['# AND array + macrocell config  (# = programmed fuse)']
    for mc in Y.mcs():
        cfg = dec.bits(Y.cfg_base(mc), Y.cfg_bits); m = d['mcs'].get(mc)
        if m is None:
            L.append(f'MC{mc:02d} unused'); continue
        L.append(f'MC{mc:02d} cfg={cfg}  {nm.mc(mc)}')
        for pt in range(Y.pterms):
            row = dec.pterm(mc, pt)
            L.append(f'MC{mc:02d}.PT{pt} {bits(Y.pt_base(mc, pt), Y.columns)}  ' + ('OFF' if row is None else nm.term(row)))
    L.append('# PIA: which source each LAB input mux selects')
    for lab in range(Y.labs):
        for mux in range(Y.pia_muxes):
            b = bits(Y.pia_base(lab, mux), Y.pia_bits)
            if Y.pia_code_bits:                # binary code: the value is a table position (all-erased too; it may have no source)
                L.append(f'LAB{Y.lab_letter(lab)}.mux{mux:02d} {b}  position {Y.pia_position(f, lab, mux)} = {nm.sig(dec.pia(lab, mux))}')
            else:
                L.append(f'LAB{Y.lab_letter(lab)}.mux{mux:02d} {b}  ' + ('-' if '#' not in b else nm.sig(dec.pia(lab, mux))))
    L.append('# global output enables' + (' (MAX 7000: the OE1 and OE2 pins only, active low)' if Y.oe_fixed else ''))
    for i in range(Y.oe_lines):
        L.append(f'OE{i} {bits(Y.oe_base(i), Y.oe_bits)}  ' + (('!' if d['oe'][i][1] else '') + nm.sig(d['oe'][i][0]) if i in d['oe'] else '-'))
    L.append('# I/O cells')
    for mc in Y.padded():
        p = d['pins'][mc]; pin = nm.lc2pin.get(mc)
        mode = pin_mode(p) if mc in d['mcs'] and pin else pin_mode(dict(p, unused_word=False))   # reserved? only on a bonded pad of a used macrocell
        L.append(f'IO{mc:02d} {bits(Y.io_base(mc), Y.io_bits)}  ' + (f'pin {pin} {nm.names.get(pin, "")} ' if pin else f'pin {allpins[mc]} JTAG {nm.jtag_lcs[mc]} ' if mc in allpins else 'no pin ') + mode + (' slow' if p['slow'] else '') + (' fast-input' if p.get('fast_input') else ''))
    if d['usercode'] is not None:
        L.append(f'GLOBAL {bits(dec.glb_base, Y.glb_bits)}  jtag={d["jtag"]} usercode={d["usercode"]:0{Y.glb_fields["usercode_bits"] // 4}X} {clock_text(d["clk_bits"], nm)}')
    else:                                      # MAX 7000E: the clock code only; MAX 7000: no global bits
        L.append(f'GLOBAL {bits(dec.glb_base, Y.glb_bits)}  no JTAG, {clock_text(d["clk_bits"], nm)}')
    return L

if __name__ == '__main__':
    import argparse, signal
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    ap.add_argument('files', nargs='+', metavar='file')
    ap.add_argument('--names', help='signal names, as decode.py --names takes them')
    ap.add_argument('--hex', action='store_true', help='a hex dump of the fuse data instead')
    ap.add_argument('--pair', action='store_true', help='compare two POFs: --pair a.pof b.pof outdir')
    a = ap.parse_args()
    if len(a.files) != (3 if a.pair else 1):
        ap.error('--pair takes two POFs and an output directory' if a.pair else 'give one POF (or --pair a.pof b.pof outdir)')
    if hasattr(signal, 'SIGPIPE'):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)    # pofdump.py x.pof | head: stop quietly
    names, lcnames = Namer.load(a.names) if a.names else (None, None)
    def mk():
        n = Namer(names=names)
        n.lcnames = lcnames
        return n
    def read(p):
        try:
            return read_fuses(p)
        except (OSError, PofError) as e:
            sys.exit(f'pofdump: {p}: {getattr(e, "strerror", None) or e}')
    try:
        if a.pair:
            pa, pb, out = a.files
            fa, fb = read(pa), read(pb)
            if len(fa) != len(fb):              # different devices or package groups: a fuse-by-fuse diff means nothing
                sys.exit(f'pofdump: --pair: {pa} has {len(fa)} fuses, {pb} {len(fb)}; only POFs of the same layout can be compared')
            sa, sb = struct(fa, mk(), pa), struct(fb, mk(), pb)
            os.makedirs(out, exist_ok=True)
            for tag, p, f, st in (('a', pa, fa, sa), ('b', pb, fb, sb)):
                open(f'{out}/{tag}.struct.txt', 'w').write('\n'.join([f'# {p}'] + st) + '\n')
                open(f'{out}/{tag}.hex.txt', 'w').write('\n'.join([f'# {p}'] + header(p) + hexdump(f)) + '\n')
            nd = sum(x != y for x, y in zip(fa, fb)); ld = sum(x != y for x, y in zip(sa, sb))
            print(f'{out}: {nd} fuses differ, {ld} structured lines differ')
        else:
            f = read(a.files[0])
            print('\n'.join(header(a.files[0]) + (hexdump(f) if a.hex else struct(f, mk(), a.files[0]))))
    except devices.UnknownDevice as e:
        sys.exit(f'pofdump: {e}')
    except OSError as e:
        sys.exit(f'pofdump: {e.filename}: {e.strerror}')
