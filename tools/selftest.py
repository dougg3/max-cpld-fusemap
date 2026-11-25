#!/usr/bin/env python3
"""Check the fuse map against the example bitstreams in examples/, one per device.

Each example is the same design (an 8-bit counter with enable and asynchronous clear, a parity output, a 4-bit
comparator and a 4-bit tri-state bus), in examples/*/top.v compiled by Quartus II 13.0sp1, or for the devices only
MAX+PLUS II supports in examples/*/top.tdf compiled by MAX+PLUS II 10.2 (on the MAX 7000 the bus is enabled by the
active-low OE1 pin, port oen).  For every example:

- tools/decode.py must decode it without a warning;
- tools/fmsim.py, the pin-level simulator written only from the fuse-map documents, runs the bitstream through
  a clear, 300 clock cycles with the enable toggling, and the tri-state bus switched on and off, and every output
  pin is compared with what the Verilog source does.

usage: selftest.py [example dir ...]   (all of examples/ by default)"""
import sys, os, re, random, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fmsim
from decode import Decoder, vref_cells
from pof import fuses


def pins(d):
    out = {}
    for l in open(os.path.join(d, 'pins.txt')):
        if not l.startswith('#') and l.strip():
            sig, pin = l.split()
            out[sig] = pin
    return out


def check(d):
    part = os.path.basename(os.path.normpath(d))
    pof = os.path.join(d, 'top.pof')
    dec = Decoder(fuses(pof))
    dec.decode(jtag_cells={int(k): v for k, v in fmsim.PKG[part].get('jtag_lc', {}).items()} or None,
               pads={int(k) for k in fmsim.PKG[part]['lc2pin']}, vref=vref_cells(fmsim.PKG[part]))
    if dec.warn:
        return f'decoder warnings: {dec.warn[:3]}'
    P = fmsim.PKG[part]
    src = {v: k for k, v in P['dedicated'].items()}               # package pin -> source name for fmsim
    src.update({str(p): f'IO{lc}' for lc, p in P['lc2pin'].items()})
    name = {sig: src[p] for sig, p in pins(d).items()}
    chip = fmsim.Chip(fmsim.read_pof(pof)[0], part)
    chip.reset()
    rnd = random.Random(1)
    cnt = 0
    k = 0

    def step(clk, clrn, en, oe):
        nonlocal cnt
        ext = {name['clk']: clk, name['clrn']: clrn, name['en']: en}
        ext.update({name['oe']: oe} if 'oe' in name else {name['oen']: 1 - oe})   # MAX 7000: the active-low OE1 pin
        ext.update({name[f'k[{i}]']: (k >> i) & 1 for i in range(4)})
        ext.update({name[f'bus[{i}]']: 0 for i in range(4)})       # the bus pins read 0 when nothing drives them
        st = chip.step(ext)
        if not clrn:
            cnt = 0
        want = {f'cnt[{i}]': (cnt >> i) & 1 for i in range(8)}
        want['par'] = bin(cnt).count('1') & 1
        want['eq'] = int(cnt & 15 == k)
        want.update({f'bus[{i}]': (cnt >> (4 + i)) & 1 if oe else 0 for i in range(4)})
        for sig, v in want.items():
            if st[name[sig]] == fmsim.UNDET:
                raise fmsim.DocGap(f'{sig} carries a value the fuse map leaves undetermined')
            if st[name[sig]] != v:
                return f'{sig} = {st[name[sig]]}, the source gives {v} (count {cnt})'

    err = step(0, 0, 0, 0)
    for _ in range(300):
        if err:
            return err
        en, oe, k = rnd.random() < 0.8, rnd.random() < 0.5, rnd.randrange(16)
        err = step(0, 1, en, oe)
        if err:
            return err
        if en:
            cnt = (cnt + 1) & 255
        err = step(1, 1, en, oe)
    return err


if __name__ == '__main__':
    if '-h' in sys.argv or '--help' in sys.argv:
        print(__doc__ + '\nusage: selftest.py [example-folder ...]   (default: every folder in examples/)')
        sys.exit(0)
    dirs = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, '..', 'examples', '*', '')))
    bad = 0
    for d in dirs:
        try:
            err = check(d)
        except fmsim.DocGap as e:
            err = f'not covered by the fuse map: {e}'
        except OSError as e:
            err = f'{e.filename}: {e.strerror}'
        bad += bool(err)
        print(f'{os.path.basename(os.path.normpath(d)):20s} {err or "ok"}')
    print(f'{len(dirs) - bad} of {len(dirs)} examples pass')
    sys.exit(bool(bad))
