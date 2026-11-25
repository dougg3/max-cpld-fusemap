#!/usr/bin/env python3
"""Pin-level simulator of a MAX 3000A / MAX 7000 POF, written only from FUSEMAP.md and its tables.  The
per-device sizes and region offsets are read from tools/layout.json (the table form of FUSEMAP.md section 2).

It deliberately does not use tools/decode.py, so that the two can check each other.  Anything the fuse map
leaves undefined (an unknown PIA/OE slot, a clock code that is not in the table, ...) raises DocGap instead of
being guessed.

Simulation model: step(inputs) applies new pad values, settles the combinational logic, clocks every register
whose clock went 0 -> 1, applies asynchronous clear/preset, and settles again.  A clock that is already 1 on the
very first step is not an edge: the registers come up in their power-up state and wait for a real 0 -> 1.
"""
import json, struct, os, re

TOOLS = os.path.dirname(os.path.abspath(__file__))
PKG = json.load(open(os.path.join(TOOLS, 'packages.json')))
LAYOUT = json.load(open(os.path.join(TOOLS, 'layout.json')))
CLKSEL = {'001': ('GCLK1', 'OE2_GCLK2'), '101': ('GCLK1', '!OE2_GCLK2'), '011': ('GCLK1', '!GCLK1'),
          '100': ('!GCLK1', 'OE2_GCLK2'), '010': ('!GCLK1', '!OE2_GCLK2'), '110': ('!OE2_GCLK2', 'OE2_GCLK2')}
OECODE = {'111': 'on', '100': 'off', '101': 0, '110': 1, '000': 2, '001': 3, '010': 4, '011': 5}


class DocGap(Exception):
    """The bitstream uses something FUSEMAP.md does not define."""


# the value of a node whose configuration FUSEMAP.md section 14.2 leaves undetermined; it may sit unread (a pure
# lender's own output), but reading it in a product term, an OE line or a toggle register is a DocGap, and so is
# finding it on a pin being compared (drive() returns it; the test harnesses raise)
UNDET = 'undetermined'


def layout_of(part):
    """'EPM7064AETC44-10' -> the layout.json entry for the EPM7064AE (device name, then a two-letter package code)"""
    import sys
    sys.path.insert(0, TOOLS)
    import devices                             # the one part-name parser (short names, temperature grades, 883B)
    name = devices._device_of(part.strip().upper())
    if name is None or name not in LAYOUT:
        raise DocGap(f'no layout for part {part}')
    L = LAYOUT[name]
    L = LAYOUT[L['alias_of']] if 'alias_of' in L else L
    if L.get('variants'):                      # MAX 7000 / 7000E: the POF holds the bonded pads' I/O cells only
        n = package_of(part).get('fuses')
        v = next((v for v in L['variants'] if v['fuses'] == n), None)
        if v is None:
            raise DocGap(f'{part}: no package variant for {n} fuses')
        L = dict(L, fuses=v['fuses'], io_cells=v['io_cells'])
        L['regions'] = dict(L['regions'], glb=L['regions']['io'] + len(v['io_cells']) * L['io_bits'])
    return L


def package_of(part):
    """the packages.json entry for an orderable part.  packages.json lists one speed grade per device and package,
    so 'EPM7128SLC84-15' finds the 'EPM7128SLC84-10' entry: the pinout doesn't depend on the speed grade"""
    if part in PKG:
        return PKG[part]
    base = part.rsplit('-', 1)[0]
    hits = [p for p in PKG if p.rsplit('-', 1)[0] == base]
    if not hits:                               # e.g. the 883B parts, whose names have no pin count
        import devices
        dev, code = devices._device_of(part.upper()), devices.package_code(part)
        hits = [p for p in PKG if dev and devices._device_of(p) == dev and devices.package_code(p) == code]
    if not hits:
        raise DocGap(f'no package table for part {part}')
    return PKG[hits[0]]


def table(name):
    return json.load(open(os.path.join(TOOLS, name)))


def read_pof(path):
    """"POF container": returns (fuse list, {tag: (offset, body)}) and checks the CRC-16/X-25 checksum."""
    d = open(path, 'rb').read()
    assert d[:4] == b'POF\0'
    n = struct.unpack_from('<I', d, 8)[0]
    off, pk = 12, {}
    for _ in range(n):
        tag, ln = struct.unpack_from('<HI', d, off)
        pk[tag] = (off, d[off + 6:off + 6 + ln])
        off += 6 + ln
    assert off == len(d), 'trailing bytes after the last packet'
    body = pk[0x11][1]
    nb = struct.unpack_from('<I', body, 6)[0]
    f = [(body[12 + (i >> 3)] >> (i & 7)) & 1 for i in range(nb)]
    coff, cbody = pk[8]
    crc = 0xFFFF
    for b in d[:coff + 6]:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    assert struct.unpack_from('<H', cbody)[0] == crc ^ 0xFFFF, 'POF checksum does not match'
    return f, pk


class Chip:
    def __init__(self, fuses, part, hyp=None):  # part: an orderable name such as 'EPM3064ATC44-10', any speed grade
        # hyp: assumed behavior for configurations the fuse map leaves undetermined (used to predict hardware
        # tests): {'bit13_3000a': 'high' | 'low', 'lender_pt1_lent': 'vcc' (default, measured) | 'zero' | 'pt1',
        #         'clksel': (line A, line B) for clock codes 000 / 111, each a CLKSEL line name or 'none'}
        self.hyp = dict(hyp or {})
        f = self.f = fuses
        L = self.L = layout_of(part)
        if len(f) != L['fuses']:
            raise DocGap(f"{part}: {len(f)} fuses, layout.json says {L['fuses']} for this package")
        R = L['regions']                       # FUSEMAP.md section 2
        self.dev7 = L['power_up_bit']          # the register power-up bit is in use (MAX 7000AE / 7000B), section 6.4
        self.iob = L['io_bits']                # section 9
        self.glb = R['glb']
        self.nmc, self.per_lab = L['macrocells'], L['mc_per_lab']
        pia_tabs = [table(t) for t in L['pia_table']] if isinstance(L['pia_table'], list) else [table(L['pia_table'])] * L['labs']
        link = L.get('pia_link'); link_tab = {int(k): v for k, v in table(link['table']).items()} if link else {}
        link_inv = {v: k for k, v in link_tab.items()}            # lower LABs borrow through the inverse (section 7.2)
        oe_tab = table(L['oe_table']) if L.get('oe_table') else {}
        pk = package_of(part)
        self.lc2pin = {int(k): v for k, v in pk['lc2pin'].items()}
        self.jtag_cells = {int(k) for k in pk.get('jtag_lc', {})}    # their pads are the JTAG pins while JTAG is on
        # an unbonded pad read through the PIA: unknown on every family (FUSEMAP.md 14.2; the MAX 7000 / 7000E POF
        # has no I/O cell for it, and elsewhere whether the array sees the cell's own drive was never measured)
        self.unbonded = {f'IO{n}' for n in range(1, L['macrocells'] + 1) if n not in self.lc2pin}
        self.ded = pk['dedicated']
        # section 11
        g = f[self.glb:self.glb + L['glb_bits']]
        G = L['glb_fields']
        self.jtag = 'jtag' in G and g[G['jtag']] == 1
        known = {i for k, v in G.items() if k != 'usercode_bits' for i in (v if isinstance(v, list) else
                 range(v, v + 3) if k == 'clk' else range(v, v + G['usercode_bits']) if k == 'usercode' else [v])}
        unk = [i for i in range(len(g)) if i not in known and g[i] == 0]
        if unk:
            raise DocGap(f'global bits {unk} programmed (meaning unknown)')
        self.jtag_pads = self.jtag_cells if self.jtag else set()
        # MAX 7000B: an enabled VREF pin's pad is the reference input; using it as logic I/O too is undetermined (14.2)
        on = {v for v in ('VREFA', 'VREFB') if v.lower() in G and g[G[v.lower()]] == 0}
        self.vref_pads = {int(k) for k, v in pk.get('vref_lc', {}).items() if v in on}
        self.unbonded |= {f'IO{n}' for n in self.vref_pads}
        # JTAG on: its pads belong to the JTAG port; reading one as logic is undetermined (14.2).  The macrocells stay
        # ordinary logic (Quartus reads the 512-macrocell parts' JTAG macrocells through the PIA with JTAG on)
        self.unbonded |= {f'IO{n}' for n in self.jtag_pads}
        self.usercode = sum(b << i for i, b in enumerate(g[G['usercode']:G['usercode'] + G['usercode_bits']])) if 'usercode' in G else None
        code = ''.join(map(str, g[G['clk']:G['clk'] + 3])) if 'clk' in G else None
        if code is None:                       # MAX 7000: one global clock line, GCLK1, never inverted
            self.lineA, self.lineB = 'GCLK1', 'none'
        elif code in CLKSEL:
            self.lineA, self.lineB = CLKSEL[code]
        elif 'clksel' in self.hyp:              # codes 000 / 111: (line A, line B), 'none' = never clocks
            self.lineA, self.lineB = self.hyp['clksel']
        else:
            raise DocGap(f'clock code {code}')
        # section 7: one-hot per mux, same wiring in every LAB. On the 7000B the last two positions of a PIA mux and of
        # an OE line hold the input-standard code of the selected pin (in_std) and select nothing
        pia_markers = set(L.get('pia_in_std') or ())
        oe_markers = set(L.get('oe_in_std') or ())
        self.mux, direct = {}, {}
        for lab in range(L['labs']):
            for m in range(L['pia_muxes']):
                base = R['pia'] + (lab * L['pia_muxes'] + m) * L['pia_bits']
                if L.get('pia_code_bits'):     # MAX 7000 / 7000E: binary-coded position; every mux selects something
                    if 0 in f[base + L['pia_code_bits']:base + L['pia_bits']]:
                        raise DocGap(f'PIA LAB {lab} mux {m}: the fuse after the code is programmed (never written by MAX+PLUS II)')
                    k = f"{m}.{int(''.join(map(str, f[base:base + L['pia_code_bits']])), 2)}"
                    self.mux[lab, m] = direct[lab, m] = pia_tabs[lab].get(k, f'UNKNOWN_PIA_SLOT_{k}')
                    continue
                sel = [b for b in range(L['pia_bits']) if f[base + b] == 0 and b not in pia_markers]
                linked = bool(link) and link['position'] in sel
                sel = [b for b in sel if not (link and b == link['position'])]
                if len(sel) > 1:
                    raise DocGap(f'PIA LAB {lab} mux {m}: several fuses programmed {sel}')
                if sel:                                                           # the mux's own (direct) selection
                    k = f'{m}.{sel[0]}'
                    direct[lab, m] = pia_tabs[lab].get(k, f'UNKNOWN_PIA_SLOT_{k}')    # DocGap if it is ever evaluated
                if linked:                                                        # the column takes the partner mux's direct selection
                    partner = L['pia_pairs'][lab] if L.get('pia_pairs') else L['labs'] - 1 - lab      # layout: partner LAB per LAB
                    self.mux[lab, m] = ('link', partner, (link_tab if lab >= L['labs'] // 2 else link_inv).get(m))
                elif sel:
                    self.mux[lab, m] = direct[lab, m]
        for key, v in list(self.mux.items()):                                 # resolve links to the partner's direct selection
            if isinstance(v, tuple):
                self.mux[key] = direct.get((v[1], v[2]), f'UNKNOWN_PIA_LINK_{key[0]}.{key[1]}')
        # section 5: column 2k / 2k+1 = PIA mux k true / complement, 72+k = shared expander of the k-th MC
        self.pt = {}
        sx = L['sexp_column']
        for n in self.mcs():
            lab = (n - 1) // self.per_lab
            for p in range(L['pterms']):
                base = R['pt'] + ((n - 1) * L['pterms'] + p) * L['columns']
                self.pt[n, p] = [('pia', (lab, c // 2), c & 1) if c < sx else ('sexp', lab * self.per_lab + c - sx + 1, 0)
                                 for c in range(L['columns']) if f[base + c] == 0]
        # section 6
        cb = L['cfg_bits']
        self.cfg = {n: f[R['cfg'] + (n - 1) * cb:R['cfg'] + n * cb] for n in self.mcs()}
        for n, c in self.cfg.items():
            if len(c) > 13 and c[13] == 0 and not self.dev7 and L.get('fast_cfg_bit') != 13 and 'bit13_3000a' not in self.hyp:
                raise DocGap(f'config bit 13 = 0 on the MAX 3000A (MC{n})')
            # MAX 7000B: bit 14 = 0 on a registered cell = fast input (D from the pad), section 6.6
        for n, c in self.cfg.items():                  # section 6.4 / 14.2: global clear and a real PT2 clear together
            pia = {(a, inv) for k, a, inv in self.pt[n, 2] if k == 'pia'}
            const0 = any((a, 1 - inv) in pia for a, inv in pia)
            if c[10] == 0 and c[6] == 1 and c[2] == 1 and not const0:
                raise DocGap(f'MC{n}: global clear and a product-term clear together (undetermined)')
        # section 8
        self.oe = [(src, int(inv)) for src, inv in L.get('oe_fixed') or ()]   # MAX 7000: the OE1 / OE2 pins, active low
        ob = L['oe_bits']
        for l in range(L['oe_lines']):
            b = f[R['oe'] + l * ob:R['oe'] + (l + 1) * ob]
            pol = L.get('oe_pol', 8)
            if L.get('oe_code_bits'):          # MAX 7000E: binary-coded position
                k = f"{l}.{int(''.join(map(str, b[:L['oe_code_bits']])), 2)}"
                if all(b[:L['oe_code_bits']]) and b[pol] == 0:
                    raise DocGap(f'OE line {l}: no source selected but the polarity fuse programmed (never written)')
                self.oe.append((oe_tab.get(k, None if all(b[:L['oe_code_bits']]) else f'UNKNOWN_OE_SLOT_{k}'), b[pol]))
                continue
            sel = [i for i in range(ob) if b[i] == 0 and i != pol and i not in oe_markers]
            if len(sel) > 1:
                raise DocGap(f'OE line {l}: several fuses programmed')
            src = oe_tab.get(f'{l}.{sel[0]}', f'UNKNOWN_OE_SLOT_{l}.{sel[0]}') if sel else None
            self.oe.append((src, b[pol]))
        # section 9 (MAX 7000AE: bit 1 = fast input, the rest shifted by one)
        self.io = {n: dict(slow=0, fast=False, od=False, drv=0, oe='off') for n in self.mcs()}     # buried: never drives
        self.cells = set(L.get('io_cells') or self.mcs())     # the macrocells that have an I/O cell
        F = L['io_fields']
        for idx, n in enumerate(L.get('io_cells') or range(1, self.nmc + 1)):
            b = f[R['io'] + idx * self.iob:R['io'] + (idx + 1) * self.iob]
            if L.get('io_oe_codes') or 'slow' not in F:      # MAX 7000 (2-bit OE code) / 7000E (the 7000S's OE field)
                c = self.cfg[n]
                oesel = L['io_oe_codes'][''.join(map(str, b))] if L.get('io_oe_codes') else OECODE[''.join(str(b[i]) for i in F['oe'])]
                fb = L.get('fast_cfg_bit')
                self.io[n] = dict(slow=0, fast=bool(fb and c[fb] == 0 and c[10] == 0), od=False, drv=1, oe=oesel)
                continue
            slew, od, drv = b[F['slow']], b[F['open_drain']], (b[F['drive']] if 'drive' in F else 1)
            fast = b[F['fast']] if 'fast' in F else 1
            oe = ''.join(str(b[i]) for i in F['oe'])
            c = self.cfg[n]
            oesel = OECODE[oe]
            if 'oe_ext' in F and b[F['oe_ext']] == 1:        # ten-line parts: the extra select bit moves codes 2-5 to lines 6-9
                if isinstance(oesel, int) and oesel >= 2:
                    oesel += 4
                elif oesel != 'on':            # MAX+PLUS II sets the bit on its output and unused cells (code 111; input cells, code 100, have it clear); other codes never seen with it
                    raise DocGap(f'I/O cell {n}: OE select {oe} with the extension bit set')
            self.io[n] = dict(slow=slew, fast=fast == 0 or (len(c) > 14 and c[14] == 0 and c[10] == 0), od=od == 0, drv=drv, oe=oesel)
        # MAX 7000E fast-input bit on a combinational macrocell or on a register with no I/O cell: never written (14.2)
        fb = L.get('fast_cfg_bit')
        self.fast_comb = {n for n in self.mcs() if fb and self.cfg[n][fb] == 0 and (self.cfg[n][10] == 1 or n not in self.lc2pin)}
        # MAX 7000AE / 7000S: the I/O cell's fast-input bit on a combinational macrocell: never written (14.2)
        self.fast_comb |= {n for n in self.mcs() if not fb and self.io.get(n, {}).get('fast') and self.cfg[n][10] == 1}
        # MAX 7000B: bit 14 (fast input) on a register with no I/O cell: never written (14.2)
        self.fast_comb |= {n for n in self.mcs() if len(self.cfg[n]) > 14 and self.cfg[n][14] == 0 and self.cfg[n][10] == 0 and n not in self.cells}
        self.reset()

    def mcs(self):
        return range(1, self.nmc + 1)

    def reset(self):
        """Power-up: config bit 13 = 1 -> low, 0 -> high (MAX 7000AE / 7000B; MAX 3000A only with hyp['bit13_3000a'])."""
        high = self.dev7 or self.hyp.get('bit13_3000a') == 'high'
        self.q = {n: int(high and len(self.cfg[n]) > 13 and self.cfg[n][13] == 0) for n in self.mcs()}
        self.prevclk = {n: None for n in self.mcs()}
        self.last = {}

    # ---------------------------------------------------------------- logic
    def ptval(self, n, p, st):
        lits = self.pt[n, p]
        pia = {(a, inv) for k, a, inv in lits if k == 'pia'}
        if any((a, 1 - inv) in pia for a, inv in pia):
            return 0                                   # x AND !x: constant 0 whatever the mux carries
        v = 1
        for kind, a, inv in lits:
            if kind == 'pia':
                if a not in self.mux:
                    raise DocGap(f'MC{n} PT{p} uses PIA mux {a}, which selects nothing')
                src = self.mux[a]
                if src in self.unbonded:
                    raise DocGap(f'MC{n} PT{p} reads {src}, a pad with no logic value here (unbonded, an enabled VREF pin, or a JTAG pad with JTAG on)')
                if src not in st:
                    raise DocGap(f'no value for PIA source {src}')
                x = st[src]
                if x == UNDET:
                    raise DocGap(f'MC{n} PT{p} reads {src}, whose value the fuse map leaves undetermined')
            else:
                if a == n and p == 0:
                    raise DocGap(f'MC{n} PT0 uses its own shared expander')
                if self.cfg[a][0] == 0:
                    raise DocGap(f'MC{n} PT{p} reads the shared expander of MC{a}, whose PT0 is in its OR gate (undetermined)')
                x = 1 - self.ptval(a, 0, st)           # shared expander = NOT(PT0) of that macrocell
            v &= x ^ inv
        return v

    def orsum(self, n, st, cache):
        """OR of the macrocell's OR-routed PTs plus whatever macrocell n-1 lends (bit 7), chained."""
        if n in cache:
            return cache[n]
        c = self.cfg[n]
        s = 0
        for p in range(5):
            if c[p] == 0:
                s |= self.ptval(n, p, st)
        if n % self.per_lab != 1 and self.cfg[n - 1][7] == 1:
            s |= self.orsum(n - 1, st, cache)
        cache[n] = s
        return s

    def mc_d(self, n, st, cache):
        """The value after the XOR gate: register D/T input, or the combinational output."""
        if n in getattr(self, 'fast_comb', ()):
            raise DocGap(f'MC{n}: fast-input bit set on a combinational macrocell (never written)')
        c = self.cfg[n]
        if c[7]:
            # lender mode: own input = PT1; bit 9 XORs it with PT0 (bit 0 = 1) or with 1 (bit 0 = 0).
            # PT1 lent as well (bit 1 = 0): own input constant 1 (FUSEMAP.md 6.5, also seen on hardware)
            if c[1] != 1:
                if c[9] and 'lender_pt1_lent' not in self.hyp:
                    return UNDET                       # section 14.2: PT1 lent with bit 9 = 1, never observed
                h = self.hyp.get('lender_pt1_lent', 'vcc')
                s = {'vcc': 1, 'zero': 0}.get(h) if h != 'pt1' else self.ptval(n, 1, st)
            else:
                s = self.ptval(n, 1, st)
            if c[9]:
                s ^= self.ptval(n, 0, st) if c[0] else 1
            return s
        s = self.orsum(n, st, cache)
        if c[9]:                                       # bit 1 = 1: XOR with PT1, else invert
            s ^= self.ptval(n, 1, st) if c[1] else 1
        return s

    def pads_and_values(self, ext):
        """Settle to a fixed point.  ext = {'IOn' or dedicated-pin name: value}.  Returns every source's value."""
        # start from the previous settled state, so a loop through logic and pads keeps its state as hardware does
        last = getattr(self, 'last', {})
        st = {k: ext.get(k, 0) for k in ('GCLK1', 'OE1', 'GCLRn', 'OE2_GCLK2')}
        for n in self.mcs():
            st[f'MC{n}'] = last.get(f'MC{n}', self.q[n]) if self.cfg[n][10] else self.q[n]
            st[f'IO{n}'] = last[f'IO{n}'] if last.get(('drv', n)) else ext.get(f'IO{n}', 0 if n in self.lc2pin else UNDET)
        for _ in range(60):
            old = dict(st)
            cache = {}
            for n in self.mcs():
                st[f'MC{n}'] = self.mc_d(n, st, cache) if self.cfg[n][10] else self.q[n]
            for n in self.mcs():
                dr, v = self.drive(n, st)
                st[f'IO{n}'] = v if dr else ext.get(f'IO{n}', 0 if n in self.lc2pin else UNDET)   # an undriven unbonded pad floats
            if st == old:
                self.last = dict(st)
                self.last.update({('drv', n): self.drive(n, st)[0] for n in self.mcs()})
                return st
        raise DocGap('combinational logic does not settle')

    def drive(self, n, st):
        """(driven, value) of the pad of macrocell n."""
        io = self.io[n]
        en = {'on': 1, 'off': 0}.get(io['oe'])
        if en is None:
            src, inv = self.oe[io['oe']]
            if src is None or src not in st or st[src] == UNDET or src in self.unbonded:
                raise DocGap(f'OE line {io["oe"]} source {src}')
            en = st[src] ^ inv
        if n in self.vref_pads or n in self.jtag_pads:   # the reference input / the JTAG port: not a user pin
            en = 0
        v = st[f'MC{n}'] if io['drv'] else 0           # bit "drive": 0 = pad driven to ground
        if io['od'] and v == 1:
            en = 0
        return bool(en), (v if en else None)

    def clock(self, n, st):
        """bits 5, 12: 0,1 line A; 0,0 line B; 1,x PT3 (1,1 measured on hardware to clock from PT3 like 1,0)."""
        c = self.cfg[n]
        if c[5] == 1:
            return self.ptval(n, 3, st)
        line = self.lineA if len(c) <= 12 or c[12] else self.lineB       # MAX 7000: no bit 12, line A
        if line == 'none':
            return 0
        return (1 - st[line[1:]]) if line[0] == '!' else st[line]

    def step(self, ext):
        # one pass per register that a clock edge reaches through other registers (a ripple counter needs one per
        # stage); a register still clocking after that many passes clocks itself
        for _ in range(self.nmc + 2):
            st = self.pads_and_values(ext)
            nq = dict(self.q)
            for n in self.mcs():
                c = self.cfg[n]
                if c[10]:
                    continue
                if c[5] == 1 and c[3] == 0:          # 14.2: PT3 in the OR gate and clocking: whether, and how, it clocks
                    nq[n] = UNDET                    # is unknown, PT3 constant or not
                    continue
                clk = self.clock(n, st)
                prev, self.prevclk[n] = self.prevclk[n], clk
                if clk is None or not (clk == 1 and (prev == 0 or (prev is None and self.hyp.get('t0_edge')))):   # no edge on the first step unless hyp['t0_edge'] asks for the old Verilog x -> 1 convention
                    continue
                if c[5] == 0 and c[3] == 1 and not self.ptval(n, 3, st):   # PT3 = clock enable
                    continue
                if self.io[n]['fast'] and c[9]:
                    raise DocGap(f'MC{n}: fast input with config bit 9 = 1 (undetermined)')
                if self.io[n]['fast'] and f'IO{n}' in self.unbonded:
                    raise DocGap(f'MC{n}: fast-input register on a pad with no logic value here (unbonded, an enabled VREF pin, or a JTAG pad with JTAG on; 14.2)')
                d = st[f'IO{n}'] if self.io[n]['fast'] else self.mc_d(n, st, {})
                if d == UNDET or (c[8] and self.q[n] == UNDET):
                    nq[n] = UNDET
                else:
                    nq[n] = (self.q[n] ^ d) if c[8] else d
            for n in self.mcs():                     # asynchronous, level sensitive; clear beats preset
                c = self.cfg[n]
                if c[10]:
                    continue
                if (c[2] and self.ptval(n, 2, st)) or (c[6] and st['GCLRn'] == 0):
                    nq[n] = 0
                elif c[4] and self.ptval(n, 4, st):
                    nq[n] = 1
            if nq == self.q:
                break
            self.q = nq
        else:
            raise DocGap('registers keep clocking each other (a register clocks itself)')
        return self.pads_and_values(ext)


if __name__ == '__main__':
    print(__doc__ + '\nfmsim.py is a library; tools/selftest.py shows how to use it.')
