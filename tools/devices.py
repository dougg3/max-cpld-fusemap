#!/usr/bin/env python3
"""Per-device layout of the fuse array, from tools/layout.json: sizes, region offsets, lookup tables.

    L = devices.by_fuses(len(fuses))      # from a bitstream
    L = devices.by_part('EPM3064ATC44-10')  # from an orderable part name
    L.pt_base(n, p), L.cfg_base(n), L.pia_base(lab, mux), L.oe_base(line), L.io_base(n), L.glb_base

Region offsets are stored explicitly and checked against the sizes when the layout is loaded, so a typo in either
is caught at once.  FUSEMAP.md section 2 is the prose form of the same numbers.
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = json.load(open(os.path.join(HERE, 'layout.json')))
PACKAGES = json.load(open(os.path.join(HERE, 'packages.json')))   # per orderable part: lc2pin, dedicated, jtag, power
_tables = {}


def _table(name):
    if name not in _tables:
        _tables[name] = json.load(open(os.path.join(HERE, name)))
    return _tables[name]


def canonical(name):
    """the layout entry a device's bitstreams use: 'EPM7128A' -> 'EPM7128S' (layout.json 'alias_of'), else the name"""
    return LAYOUT[name].get('alias_of', name) if name in LAYOUT else name


class Layout:
    def __init__(self, name, fuses=None):
        """fuses: the bitstream length, which picks the package variant on devices whose POF holds only the bonded
        pads' I/O cells (MAX 7000 / 7000E, layout 'variants'); default the largest package"""
        self.alias = name
        name = canonical(name)
        d = dict(LAYOUT[name])
        self.name = name
        self.variants = d.get('variants')
        if self.variants:
            v = next((v for v in self.variants if v['fuses'] == fuses), None) if fuses else max(self.variants, key=lambda v: v['fuses'])
            if v is None:
                raise KeyError(f'{name}: no package variant of {fuses} fuses')
            d['fuses'], d['io_cells'] = v['fuses'], v['io_cells']
            d['regions'] = dict(d['regions'], glb=d['regions']['io'] + len(v['io_cells']) * d['io_bits'])
        for k in ('family', 'fuses', 'macrocells', 'labs', 'mc_per_lab', 'pterms', 'columns', 'sexp_column',
                  'cfg_bits', 'pia_muxes', 'pia_bits', 'oe_lines', 'oe_bits', 'io_bits', 'io_fields', 'glb_bits',
                  'regions', 'power_up_bit', 'glb_fields'):
            setattr(self, k, d[k])
        # MAX 7000 / 7000E (MAX+PLUS II only): binary-coded PIA and OE selects (the first code-bits fuses of the mux,
        # first fuse most significant = the table position); 'turbo_on' = the bit-11 value meaning turbo (0 on the
        # other families); 'clock_lines' = 1 on the MAX 7000 (one global clock, no bit 12); 'fast_cfg_bit' = 13 on the
        # 7000E (0 = fast input); 'oe_fixed' = the MAX 7000's two OE lines, driven only by the OE1 / OE2 pins,
        # [[source, inverted], ...]; 'io_oe_codes' = its 2-bit I/O-cell code -> 'on' / 'off' / line
        self.pia_code_bits = d.get('pia_code_bits')
        self.oe_code_bits = d.get('oe_code_bits')
        self.turbo_on = d.get('turbo_on', 0)
        self.clock_lines = d.get('clock_lines', 2)
        self.fast_cfg_bit = d.get('fast_cfg_bit')
        self.oe_fixed = d.get('oe_fixed')
        self.io_oe_codes = d.get('io_oe_codes')
        # configuration word of an unused macrocell (Quartus; MAX+PLUS II writes bit 11 = 0, which is turbo on the
        # MAX 3000A / 7000S / AE / B and low power on the MAX 7000 / 7000E, layout 'turbo_on'): the EPM3064A's
        # 14-bit words 11110100000111 / 11110100000011 shortened or extended with 1s to the device's width
        self.unused_cfg = tuple((w + '1' * 8)[:self.cfg_bits] for w in ('1111010000011', '1111010000001'))
        self.oe_pol = d.get('oe_pol', 8)                  # polarity fuse of an OE line (8 on the 64-cell parts, 4 on the 32-cell)
        # 'mux.bit' -> source name; one table for every LAB, or (two-level PIA) a list of one table per LAB block
        self.pia_table = _table(d['pia_table']) if isinstance(d['pia_table'], str) else None
        self._pia_tables = [_table(t) for t in d['pia_table']] if isinstance(d['pia_table'], list) else None
        self.pia_pairs = d.get('pia_pairs')        # partner LAB per LAB (the 256-cell parts: 0-3 <-> 12-15, 4-7 <-> 8-11)
        self.pia_link = d.get('pia_link')          # {"position": 13, "table": file ('mux' -> partner mux)}; partner LAB = labs-1-L
        # link table in the upper-LAB orientation: mux m of LAB L (L >= labs/2) borrows mux table[m] of LAB labs-1-L;
        # a lower LAB's mux m borrows the upper mux that maps to it (the inverse)
        self.pia_link_table = {int(k): v for k, v in _table(self.pia_link['table']).items()} if self.pia_link else {}
        self._pia_link_inv = {v: k for k, v in self.pia_link_table.items()}
        self.oe_table = _table(d['oe_table']) if d.get('oe_table') else {}       # 'line.bit' -> source name
        self.jtag_lc = {int(k): v for k, v in d.get('jtag_lc', {}).items()}
        self.jtag_lc_alt = {int(k): v for k, v in d.get('jtag_lc_alt', {}).items()}   # the other JTAG cell set, used by some packages
        # 7000B: the two PIA-mux / OE-line positions holding the selected pin's input-standard code (IN_STD), not a source
        self.pia_in_std, self.oe_in_std = d.get('pia_in_std'), d.get('oe_in_std')
        self.pia_markers = set(self.pia_in_std or ())
        self.oe_markers = set(self.oe_in_std or ())
        # macrocells that have an I/O cell, in I/O-cell order (the 128-macrocell parts have 96 cells for 128 macrocells)
        self.io_cells = list(d.get('io_cells') or range(1, self.macrocells + 1))
        self._io_index = {mc: i for i, mc in enumerate(self.io_cells)}
        r = self.regions
        assert self.macrocells == self.labs * self.mc_per_lab, name
        assert r['cfg'] == r['pt'] + self.macrocells * self.pterms * self.columns, name
        assert r['pia'] == r['cfg'] + self.macrocells * self.cfg_bits, name
        assert r['oe'] == r['pia'] + self.labs * self.pia_muxes * self.pia_bits, name
        assert r['io'] == r['oe'] + self.oe_lines * self.oe_bits, name
        assert r['glb'] == r['io'] + len(self.io_cells) * self.io_bits, name
        assert self.fuses == r['glb'] + self.glb_bits, name
        assert self.sexp_column == 2 * self.pia_muxes and self.columns == self.sexp_column + self.mc_per_lab, name

    # ---- addresses
    def lab(self, mc):
        return (mc - 1) // self.mc_per_lab

    def lab_letter(self, lab):
        """Quartus's LAB names: A-Z, then AA, AB, ... (the 512-cell parts have 32 LABs)"""
        return ('A' + chr(ord('A') + lab - 26)) if lab >= 26 else chr(ord('A') + lab)

    def mcs(self):
        return range(1, self.macrocells + 1)

    def pt_base(self, mc, pt):
        return self.regions['pt'] + ((mc - 1) * self.pterms + pt) * self.columns

    def cfg_base(self, mc):
        return self.regions['cfg'] + (mc - 1) * self.cfg_bits

    def pia_base(self, lab, mux):
        return self.regions['pia'] + (lab * self.pia_muxes + mux) * self.pia_bits

    def oe_base(self, line):
        return self.regions['oe'] + line * self.oe_bits

    def padded(self):
        """macrocells that have an I/O cell, in I/O-cell order"""
        return list(self.io_cells)

    def io_base(self, mc):
        """first fuse of macrocell mc's I/O cell, or None for a buried macrocell"""
        i = self._io_index.get(mc)
        return None if i is None else self.regions['io'] + i * self.io_bits

    @property
    def glb_base(self):
        return self.regions['glb']

    def sexp_index(self, lab, col):
        """shared-expander number (1-based, device-wide) carried by AND-array column col of a LAB"""
        return lab * self.mc_per_lab + (col - self.sexp_column) + 1

    def pia_table_for(self, lab):
        return self._pia_tables[lab] if self._pia_tables else self.pia_table

    def pia_partner(self, lab):
        """the LAB whose muxes this LAB's link position borrows from: layout 'pia_pairs' (partner per LAB), else labs-1-L"""
        return self.pia_pairs[lab] if self.pia_pairs else self.labs - 1 - lab

    def pia_link_mux(self, lab, mux):
        """the partner LAB's mux that mux `mux` of LAB `lab` borrows through the link position, or None"""
        return self.pia_link_table.get(mux) if lab >= self.labs // 2 else self._pia_link_inv.get(mux)

    def pia_position(self, f, lab, mux):
        """the selected table position of a PIA mux: a binary code, or the one-hot fuse (None if none or several
        fuses are programmed; markers and the link position excluded)"""
        base = self.pia_base(lab, mux)
        if self.pia_code_bits:
            return int(''.join(str(int(f[base + i])) for i in range(self.pia_code_bits)), 2)
        sel = [b for b in range(self.pia_bits) if int(f[base + b]) == 0 and b not in self.pia_markers
               and not (self.pia_link and b == self.pia_link['position'])]
        return sel[0] if len(sel) == 1 else None

    # ---- parts
    def parts(self):
        return [p for p in PACKAGES if _device_of(p) == self.alias]

    def variant_of(self, part):
        """the fuse count of a part's bitstream (package variants), else the device's"""
        return PACKAGES.get(part, {}).get('fuses', self.fuses)

    def packages(self):
        """the package codes this device comes in, e.g. ['LC44', 'LC84', 'TC100', 'TC44']"""
        return [package_code(p) for p in self.parts()]

    def part(self, pkg):
        """the orderable part in packages.json for this device and a package code ('TC44') or any part name in that
        package ('EPM7064SLC44-10': the speed grade need not be one packages.json lists)"""
        dev = _device_of(pkg.strip().upper())
        if dev is not None and dev != self.alias:
            raise KeyError(f'{pkg} is for the {dev}, not the {self.alias}')
        code = package_code(pkg)
        for p in self.parts():
            if package_code(p) == code:
                return p
        raise KeyError(f'no {self.alias} in package {pkg} in packages.json (packages: {", ".join(self.packages())})')


# 7000B input-standard code of a pin, wherever it enters the array (I/O cell, PIA mux, OE line, dedicated input):
# two fuses [r, s], programmed = 0.  r selects a referenced receiver, s then picks the VREF pin, else the 1.8 V level
IN_STD = {(1, 1): 'lvttl', (1, 0): '1v8', (0, 1): 'vrefa', (0, 0): 'vrefb'}   # lvttl also covers LVCMOS, 2.5 V and PCI


def in_std(f, base, bits):
    """the input-standard code of the fuse pair `bits` (= [r, s]) at offset `base` of the fuse list `f` (ints or '0'/'1')"""
    return IN_STD[(int(f[base + bits[0]]), int(f[base + bits[1]]))]


def _device_of(part):
    """'EPM7064AETC44-10' -> 'EPM7064AE': the device name is followed by the package code (two letters, a number)"""
    # the package code is two letters and a number ('TC44'), or in MAX+PLUS II's short names one letter ('EPM7064BT100')
    hits = [n for n in LAYOUT if part.startswith(n) and re.match(r'[A-Z]{1,2}\d', part[len(n):])]
    return max(hits, key=len) if hits else None


# the 883B-screened military parts name no pin count: their packages are those of the M-grade parts
MIL883 = {('EPM7192E', 'GM883'): 'GM160', ('EPM7256E', 'GM883'): 'GM192', ('EPM7256E', 'WM883'): 'WM208'}


def package_code(pkg):
    """'EPM7064SLC44-10', 'LC44-10' or 'lc44' -> 'LC44'; None if there is no package code in it.  The temperature
    grade is dropped: industrial (LI44) and automotive (TA44) parts have the commercial part's pinout and MAX+PLUS II
    database; MAX+PLUS II's short names (EPM7064BT100) mean the same package (TC100)"""
    s = pkg.strip().upper()
    dev = _device_of(s)
    m = re.match(r'([A-Z])([A-Z]?)(\d+)', s[len(dev):] if dev else s)
    if not m:
        return None
    code = m[1] + ('C' if m[2] in ('', 'I', 'A') else m[2]) + m[3]
    return MIL883.get((dev, code), code)


class UnknownDevice(KeyError, ValueError):
    """no device has a bitstream of this length"""
    def __str__(self):
        return self.args[0]


def by_fuses(n):
    for name, d in LAYOUT.items():
        if 'alias_of' in d:
            continue
        if d.get('fuses') == n or any(v['fuses'] == n for v in d.get('variants') or ()):
            return Layout(name, n)
    raise UnknownDevice(f'{n} fuses: no MAX 3000A or MAX 7000 device has a POF of this length')


def by_part(part):
    part = part.strip().upper()
    name = _device_of(part)
    if name is None:
        raise KeyError(f'no layout for part {part}')
    v = PACKAGES.get(part, {}).get('fuses')
    if v is None and LAYOUT[canonical(name)].get('variants'):       # any speed grade: the package's entry
        code = package_code(part)
        v = next((PACKAGES[p].get('fuses') for p in PACKAGES if _device_of(p) == name and package_code(p) == code), None)
        if v is None:
            raise KeyError(f'no {name} in package {code} in packages.json')
    return Layout(name, v)


if __name__ == '__main__':
    import sys
    if sys.argv[1:]:
        print(__doc__ + '\nusage: devices.py   (lists every device in layout.json)')
        sys.exit(0 if sys.argv[1] in ('-h', '--help') else 2)
    for name in LAYOUT:
        L = Layout(name)
        print(f"{name}: {L.family}, {L.fuses} fuses, {L.macrocells} macrocells in {L.labs} LABs, regions {L.regions}, parts {L.parts()}")
