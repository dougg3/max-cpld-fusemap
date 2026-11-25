#!/usr/bin/env python3
"""MAX 3000A / MAX 7000 fuse-array decoder: POF -> logical design -> report / Verilog + QSF.

Fuse value 0 = programmed.  See FUSEMAP.md for the layout this implements; the per-device sizes, offsets and
lookup tables come from tools/layout.json through tools/devices.py (Decoder.L).
"""
import sys, os, json, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pof import fuses as read_fuses, PofError
import devices

PACKAGES = devices.PACKAGES                                          # per part: lc2pin, dedicated, jtag, power


def package_tables(device='EPM3064A', pkg='TC44'):
    L = devices.Layout(device)
    try:
        t = PACKAGES[L.part(pkg)]
    except KeyError:                      # package not in the table for this device: take its first listed part
        t = PACKAGES[L.parts()[0]]
        print(f'decode: no {device} in package {pkg} in packages.json; pin numbers are those of the {L.parts()[0]}', file=sys.stderr)
    conv = lambda p: int(p) if str(p).isdigit() else p
    jt = {int(k): v for k, v in t['jtag_lc'].items()} if 'jtag_lc' in t else dict(L.jtag_lc)     # the JTAG cells are a package property
    return {int(k): conv(v) for k, v in t['lc2pin'].items()}, {k: conv(v) for k, v in t['dedicated'].items()}, jt
# EPM3064A / EPM7064AE constants kept for older callers; new code uses Decoder.L
_L64 = devices.Layout('EPM3064A')
PT_END, MC_END, PIA_END = _L64.regions['cfg'], _L64.regions['pia'], _L64.regions['oe']
OE_BASE, IO_BASE, GLB_BASE = PIA_END, _L64.regions['io'], _L64.regions['glb']
PIA, OESRC, JTAG_LC = _L64.pia_table, _L64.oe_table, dict(_L64.jtag_lc)
UNUSED_CFG = '11110100000111'
UNUSED_CFGS = (UNUSED_CFG, '11110100000011')   # Quartus; MAX+PLUS II writes bit 11 = 0 in unused macrocells (turbo on most families, low power on the MAX 7000 / 7000E; EPM3064A width; Layout.unused_cfg per device)
UNUSED_BY_WIDTH = {d['cfg_bits']: devices.Layout(n).unused_cfg[0] for n, d in devices.LAYOUT.items() if 'alias_of' not in d}
# (GLB0,GLB1,GLB2) -> (clock line A, clock line B); '!' = falling edge of the pin
CLKSEL = {'001': ('GCLK1', 'OE2_GCLK2'), '101': ('GCLK1', '!OE2_GCLK2'), '011': ('GCLK1', '!GCLK1'),
          '100': ('!GCLK1', 'OE2_GCLK2'), '010': ('!GCLK1', '!OE2_GCLK2'), '110': ('!OE2_GCLK2', 'OE2_GCLK2')}
OECODE = {'111': 'on', '100': 'off', '101': 0, '110': 1, '000': 2, '001': 3, '010': 4, '011': 5}


DEVICES = {v['fuses']: (n, d['io_bits']) for n, d in devices.LAYOUT.items() if 'alias_of' not in d for v in (d.get('variants') or [d])}     # fuse count -> (name, bits per I/O cell)


class Decoder:
    def __init__(self, f):
        self.f = f
        self.warn = []
        self.L = devices.by_fuses(len(f))
        self.device, self.io_bits = self.L.name, self.L.io_bits
        self.glb_base = self.L.glb_base

    def bits(self, lo, n):
        return ''.join(str(x) for x in self.f[lo:lo + n])

    def pia(self, lab, mux, direct_only=False):
        """source on LAB `lab`'s PIA column `mux`.  Two-level PIA (128+ macrocells): the mux's direct selection
        (positions 0..12) also drives a line to the partner LAB's mux; the link position makes this column take the
        partner mux's direct selection instead of its own.  direct_only: the selection, ignoring the link position."""
        L = self.L
        if L.pia_code_bits:                    # MAX 7000 / 7000E: binary-coded position, no link
            base = L.pia_base(lab, mux)
            if 0 in self.f[base + L.pia_code_bits:base + L.pia_bits]:
                self.warn.append(f'LAB{lab} PIA mux {mux}: the fuse after the code is programmed (never written by MAX+PLUS II; meaning unknown)')
            key = f'{mux}.{L.pia_position(self.f, lab, mux)}'
            tab = L.pia_table_for(lab)
            if key not in tab:
                self.warn.append(f'unknown PIA slot {key} (LAB{lab})')
                return f'?slot{key}'
            return tab[key]
        base = L.pia_base(lab, mux)
        sel = [b for b in range(L.pia_bits) if self.f[base + b] == 0 and b not in L.pia_markers]
        linkpos = L.pia_link['position'] if L.pia_link else None
        if linkpos is not None and linkpos in sel and not direct_only:
            pm = L.pia_link_mux(lab, mux)
            if pm is None:
                self.warn.append(f'LAB{lab} PIA mux {mux}: link position without a partner mux in the table'); return f'?link{lab}m{mux}'
            return self.pia(L.pia_partner(lab), pm, direct_only=True)
        sel = [b for b in sel if b != linkpos]
        if len(sel) != 1:
            self.warn.append(f'LAB{lab} PIA mux {mux}: {len(sel)} fuses programmed')
            return f'?lab{lab}m{mux}'
        key = f'{mux}.{sel[0]}'
        tab = L.pia_table_for(lab)
        if key not in tab:
            self.warn.append(f'unknown PIA slot {key} (LAB{lab})')
            return f'?slot{key}'
        return tab[key]

    DED_IN_STD = {'GCLK1': 'in_std_gclk1', 'OE2_GCLK2': 'in_std_gclk2_oe2', 'GCLRn': 'in_std_gclrn', 'OE1': 'in_std_oe1'}

    def in_std_codes(self, d):
        """7000B input-standard codes (devices.IN_STD): d['in_std'] for the dedicated inputs (global bits), and every PIA
        mux and OE line's code with the source it selects, d['in_std_pia'][(lab, mux)] = (source or None, code, linked) and
        d['in_std_oe'][line] = (source or None, code).  A pin source must carry one code at every PIA mux its own LAB's
        product terms use (directly or through the link) and every OE line; for a dedicated input that is also its global
        code, for an input-only pad (input_en) its I/O cell's (a bidirectional pad's I/O cell has none, even when its
        output is never enabled).  A direct selection that
        only feeds the partner LAB's link carries lvttl.  Anything else is reported in self.warn."""
        L, f = self.L, self.f
        d['in_std'] = {n: devices.in_std(f, self.glb_base, L.glb_fields[k]) for n, k in self.DED_IN_STD.items()}
        d['in_std_pia'], d['in_std_oe'] = {}, {}
        nwarn = len(self.warn)
        for lab in range(L.labs):
            for m in range(L.pia_muxes):
                base = L.pia_base(lab, m)
                sel = [b for b in range(L.pia_bits) if f[base + b] == 0 and b not in L.pia_markers]
                linked = bool(L.pia_link) and L.pia_link['position'] in sel
                d['in_std_pia'][(lab, m)] = (self.pia(lab, m) if sel else None, devices.in_std(f, base, L.pia_in_std), linked)
        del self.warn[nwarn:]                  # the PIA's own warnings come from the product terms that use it
        for i in range(L.oe_lines):
            base = L.oe_base(i)
            d['in_std_oe'][i] = (d['oe'][i][0] if i in d['oe'] else None, devices.in_std(f, base, L.oe_in_std))
        used = set()                           # PIA muxes read by a product term of their own LAB
        for mc in L.mcs():
            for pt in range(L.pterms):
                b = L.pt_base(mc, pt)
                z = [c for c in range(L.sexp_column) if f[b + c] == 0]
                if not any(c % 2 == 0 and c + 1 in z for c in z):   # not a switched-off row (x AND NOT x, or all programmed)
                    used |= {(L.lab(mc), c // 2) for c in z}
        by_src = {}
        for where, (src, code, *_) in list(d['in_std_pia'].items()) + list(d['in_std_oe'].items()):
            if src is None or src.startswith(('MC', '?')):
                if code != 'lvttl':
                    self.warn.append(f'input-standard code {code} at {where} with no pin source ({src})')
                continue
            if isinstance(where, tuple) and where not in used:
                if code == 'lvttl':
                    continue
            by_src.setdefault(src, set()).add(code)
        for src, codes in by_src.items():
            if src in d['in_std']:
                codes = codes | {d['in_std'][src]}
            elif src.startswith('IO') and d['pins'].get(int(src[2:]), {}).get('mode') == 'in' and d['pins'][int(src[2:])].get('input_en'):
                codes = codes | {d['pins'][int(src[2:])]['in_std']}
            if len(codes) > 1:
                self.warn.append(f'{src}: input-standard codes {sorted(codes)} differ between the places it enters the array')

    def pterm(self, mc, pt):
        """Return None if the row is all-programmed (constant 0), else a frozenset of (signal, inverted)."""
        L = self.L
        base = L.pt_base(mc, pt)
        z = [c for c in range(L.columns) if self.f[base + c] == 0]
        if len(z) == L.columns:
            return None
        if any(c % 2 == 0 and c + 1 in z for c in z if c < L.sexp_column):
            return None       # x AND NOT x: constant 0 (Quartus II 3.0 switches a row off with just mux 0's two columns)
        lab = L.lab(mc)
        lits = set()
        for c in z:
            if c < L.sexp_column:
                lits.add((self.pia(lab, c // 2), bool(c & 1)))
            else:
                lits.add((f'SEXP{L.sexp_index(lab, c)}', False))
        return frozenset(lits)

    def decode(self, jtag_cells=None, pads=None, vref=None):
        """jtag_cells: the package's JTAG macrocells ({mc: name}); default the layout's set.  pads: the macrocells
        whose pads the package bonds (default: every pad).  vref: {'VREFA': {mc, ...}, ...}, the macrocells whose pads are
        each VREF pin in this package (vref_cells())"""
        f, L = self.f, self.L
        glb = self.bits(self.glb_base, L.glb_bits)
        G = L.glb_fields
        clk_bits = glb[G['clk']:G['clk'] + 3] if 'clk' in G else None
        lines = CLKSEL.get(clk_bits) if clk_bits else ('GCLK1', None)     # MAX 7000: one global clock, no select bits
        d = {'device': self.device, 'mcs': {}, 'pins': {}, 'oe': {}, 'jtag': 'jtag' in G and glb[G['jtag']] == '1',
             'usercode': int(glb[G['usercode']:G['usercode'] + G['usercode_bits']][::-1], 2) if 'usercode' in G else None,
             'clk_bits': clk_bits,
             'vref': [n for n in ('vrefa', 'vrefb') if n in G and glb[G[n]] == '0']}       # MAX 7000B: 0 = VREF pin enabled
        raw = {}
        for mc in L.mcs():
            cfg = self.bits(L.cfg_base(mc), L.cfg_bits)
            pts = [self.pterm(mc, p) for p in range(L.pterms)]
            raw[mc] = (cfg, pts)
        for mc in L.mcs():
            cfg, pts = raw[mc]
            if cfg in L.unused_cfg and all(p == frozenset() for p in pts):
                continue
            b = [int(c) for c in cfg]
            if L.clock_lines == 1:
                b = b + [1]                    # MAX 7000: no bit 12; read as 1 (line A / PT3 clock with bit 5)
            m = {'cfg': cfg, 'rows': pts, 'b': b}
            orterms = {pts[i] for i in range(L.pterms) if b[i] == 0 and pts[i] is not None}
            m['lender'] = bool(b[7])
            if b[7]:
                # bit 7: this macrocell's OR sum goes to macrocell n+1, and its own XOR/register input becomes PT1
                # (max_mcell pexp_mode "on": data = &pterm5).  Bit 9 then XORs it with PT0 if PT0 is not lent
                # (bit 0 = 1), else inverts it.  A pure lender leaves PT1 erased (constant 1 = operation_mode "vcc").
                # With bit 1 = 0 PT1 is lent too; Quartus only does that when the macrocell's own output is unused,
                # and it is decoded as constant 1.
                m['lend_terms'] = frozenset(orterms)
                own = pts[1] if b[1] else frozenset()
                orterms = {own} if own is not None else set()
            # parallel expanders: a lender's sum (plus whatever it borrowed itself) feeds macrocell n+1 in the same LAB
            k = mc - 1
            while not b[7] and k >= 1 and k % L.mc_per_lab != 0 and raw[k][0][7] == '1':
                pb, pp = raw[k]
                orterms |= {pp[i] for i in range(L.pterms) if pb[i] == '0' and pp[i] is not None}
                k -= 1
            m['or'] = frozenset(orterms)
            if b[7]:
                m['invert'] = bool(b[9] and not b[0])
                m['xor'] = pts[0] if (b[9] and b[0]) else None
            else:
                m['invert'] = bool(b[9] and not b[1])
                m['xor'] = pts[1] if (b[9] and b[1]) else None
            if b[1] and not b[9] and not b[7] and pts[1] not in (frozenset(), None):
                self.warn.append(f'MC{mc}: PT1 populated but neither in OR nor XOR')
            if b[0] and pts[0] != frozenset():
                m['shared_exp'] = pts[0]          # column 72+((mc-1)%16) of this LAB carries NOT(PT0)
            m['reg'] = not b[10]
            m['tff'] = bool(b[8])
            m['turbo'] = b[11] == L.turbo_on
            m['power_up_high'] = L.cfg_bits > 13 and not b[13] and L.fast_cfg_bit != 13   # MAX 7000AE / 7000B; Altera's tools never clear it on the MAX 3000A; the MAX 7000S has no bit 13
            if L.cfg_bits > 14:
                m['bit14'] = not b[14]            # MAX 7000B: fast input on a register; also programmed in combinational cells (meaning there unknown)
            if m['power_up_high'] and not L.power_up_bit:
                self.warn.append(f'MC{mc}: cfg bit 13 = 0 (power-up high; no Altera tool programs it on the {L.name})')
            if m['reg']:
                if b[5] == 0:
                    if lines is None:
                        self.warn.append(f'unknown global clock select {clk_bits}')
                    m['clk'] = (lines or ('?A', '?B'))[0 if b[12] else 1]
                    m['ena'] = pts[3] if (b[3] and pts[3] != frozenset()) else None
                    if b[3] and pts[3] is None:
                        m['clk'] = m['ena'] = None     # enable PT3 constant 0: the register never loads (FUSEMAP.md 6.4)
                elif b[12] == 0 or pts[3] not in (None, frozenset()):
                    m['clk'] = ('PT', pts[3])     # bit 12 = 1 with bit 5 = 1 also clocks from PT3 (measured on hardware)
                    m['ena'] = None
                else:
                    m['clk'] = None   # PT3 constant (erased or switched off): never clocks; lenders / unused registers
                m['aclr'] = pts[2] if (b[2] and pts[2] is not None) else None
                m['apre'] = pts[4] if (b[4] and pts[4] is not None) else None
                m['gclr'] = bool(b[6])
            d['mcs'][mc] = m
        for i, (src, inv) in enumerate(L.oe_fixed or ()):       # MAX 7000: OE1 / OE2 pins, active low
            d['oe'][i] = (src, inv)
        unknown_oe = {}
        for i in range(L.oe_lines):
            o = self.bits(L.oe_base(i), L.oe_bits)
            if o == '1' * L.oe_bits:
                continue
            if L.oe_code_bits:                 # MAX 7000E: binary-coded position
                key = f'{i}.{int(o[:L.oe_code_bits], 2)}'
                src = L.oe_table.get(key)
                if src is None and o[:L.oe_code_bits] == '1' * L.oe_code_bits:
                    if o[L.oe_pol] == '0':
                        self.warn.append(f'OE line {i}: no source selected but the polarity fuse programmed (never written; meaning unknown)')
                    continue                   # erased select: line unused
                if src is None:
                    unknown_oe[i] = o              # warned below, if an I/O cell uses the line
                    src = f'?oe{i}:{o}'
                d['oe'][i] = (src, o[L.oe_pol] == '1')
                continue
            sel = [k for k in range(L.oe_bits) if o[k] == '0' and k != L.oe_pol and k not in L.oe_markers]
            src = L.oe_table.get(f'{i}.{sel[0]}') if len(sel) == 1 else None
            if src is None:
                unknown_oe[i] = o                  # warned below, if an I/O cell uses the line
                src = f'?oe{i}:{o}'
            d['oe'][i] = (src, o[L.oe_pol] == '1')
        F = L.io_fields
        for mc in L.mcs():
            if L.io_base(mc) is None:          # buried macrocell (128-macrocell parts): no pad, no I/O cell
                d['pins'][mc] = {'mode': 'buried', 'slow': False, 'opendrain': False, 'raw': None, 'fast_input': False}
                continue
            raw_io = self.bits(L.io_base(mc), L.io_bits)
            if L.io_oe_codes or 'slow' not in F:
                # MAX 7000 (2-bit cell: OE code only) and MAX 7000E (3-bit cell: the 7000S's OE field; slew follows
                # the macrocell's turbo bit, fast input is cfg bit 13)
                oe = L.io_oe_codes[raw_io] if L.io_oe_codes else OECODE[''.join(raw_io[i] for i in F['oe'])]
                mode = 'in' if oe == 'off' else 'out' if oe == 'on' else ('tri', oe)
                m = d['mcs'].get(mc)
                fast = bool(L.fast_cfg_bit and m and m['reg'] and m['b'][L.fast_cfg_bit] == 0)
                slow = bool(L.fast_cfg_bit and int(raw[mc][0][11]) != L.turbo_on)   # 7000E: turbo off = slow slew (unused macrocells too)
                d['pins'][mc] = {'mode': mode, 'slow': slow, 'opendrain': False, 'raw': raw_io, 'fast_input': fast, 'unused_word': False,
                                  'oe_pin': bool(L.oe_fixed)}   # MAX 7000: the OE1 / OE2 pin itself, not an OE line
                if fast:                       # the register takes D straight from its own pad
                    m['fast_input'] = True
                    if m['b'][9]:
                        self.warn.append(f'MC{mc}: fast input with config bit 9 = 1 (undetermined; the inversion / XOR is dropped here)')
                    m['or'] = frozenset({frozenset({(f'IO{mc}', False)})})
                    m['xor'] = None
                continue
            # fast-input select (MAX 7000AE bit 1, MAX 7000S bit 4; 0 = register D taken from the pad), then the common 6-bit form:
            # slow slew, open drain, drive, output-enable select (3 bits)
            fast = ('fast' in F and raw_io[F['fast']] == '0') or (mc in d['mcs'] and d['mcs'][mc].get('bit14') and d['mcs'][mc]['reg'])   # MAX 7000B: cfg bit 14 on a register
            io = raw_io[F['slow']] + raw_io[F['open_drain']] + (raw_io[F['drive']] if 'drive' in F else '1') + ''.join(raw_io[i] for i in F['oe'])
            oe = OECODE[io[3:]]
            if 'oe_ext' in F and raw_io[F['oe_ext']] == '1':         # ten OE lines (512-cell parts): codes 2-5 become lines 6-9
                oe = oe + 4 if isinstance(oe, int) and oe >= 2 else oe if oe == 'on' else f'UNKNOWN_OE_SELECT_{io[3:]}+ext'   # MAX+PLUS II sets the bit with code 111
            if io == '110111':
                mode = 'gnd'          # Quartus "unused pin: output driving ground"
            elif oe == 'off':
                mode = 'in'
            elif str(oe).startswith('UNKNOWN'):
                mode = ('tri', oe)    # warned below (14.2)
            elif io[2] == '0':
                mode = 'gnd'
                if oe != 'on':        # drive to ground under an output enable: never written
                    self.warn.append(f'MC{mc}: I/O cell drive bit 0 with OE select {io[3:]} (undetermined; decoded as driving ground)')
            elif oe == 'on':
                mode = 'out'
            else:
                mode = ('tri', oe)
            d['pins'][mc] = {'mode': mode, 'slow': io[0] == '1', 'opendrain': io[1] == '0', 'raw': io, 'fast_input': fast,
                             # MAX 7000S: Quartus's unused word (FUSEMAP.md 9.4) is an always-on output with slow slew, so
                             # on a used macrocell it is a RESERVED pad carrying the signal (9.4), or a slow-slew output:
                             # the fuses are the same
                             'unused_word': L.family == 'MAX7000S' and mode == 'out' and set(raw_io) == {'1'}}
            for k, i in F.items():                 # device extras (MAX 7000B: bus_hold, pull_up, input_en), programmed = True
                if k not in ('slow', 'open_drain', 'drive', 'oe', 'fast', 'in_std'):
                    d['pins'][mc][k] = raw_io[i] == '0'
            if 'in_std' in F:                      # 7000B: the pad's input-standard code (devices.IN_STD)
                d['pins'][mc]['in_std'] = devices.in_std(raw_io, 0, F['in_std'])
            if fast and mc in d['mcs'] and not d['mcs'][mc]['reg']:
                self.warn.append(f'MC{mc}: fast-input bit on a combinational macrocell (never written; meaning unknown, the logic is kept)')
            elif fast and mc in d['mcs']:
                # fast input: the register takes D straight from its own pad instead of the product terms
                # (Quartus only builds this with config bit 9 = 0, i.e. no inversion)
                m = d['mcs'][mc]
                m['fast_input'] = True
                if pads is not None and mc not in pads:
                    self.warn.append(f'MC{mc}: fast-input register on a pad this package does not bond (it would load a floating pin)')
                if m['b'][9]:
                    self.warn.append(f'MC{mc}: fast input with config bit 9 = 1 (undetermined; the inversion / XOR is dropped here)')
                m['or'] = frozenset({frozenset({(f'IO{mc}', False)})})
                m['xor'] = None
        if L.pia_in_std:
            self.in_std_codes(d)
        # a lender's own register that loads constant 1 from a PT3 clock but is read by nothing (no product term,
        # no pin; a JTAG pad belongs to the JTAG port while JTAG is enabled) has no effect: treat it as unclocked, so it is left out like any other pure lender
        for mc, pin in d['pins'].items():           # an I/O cell enabled by an OE line with no source: undetermined (14.2)
            if isinstance(pin['mode'], tuple) and pin['mode'][1] not in d['oe'] and (mc in d['mcs'] or str(pin['mode'][1]).startswith('UNKNOWN')):
                l = pin['mode'][1]
                self.warn.append(f'MC{mc}: I/O cell OE select {l[len("UNKNOWN_OE_SELECT_"):]} (undetermined)' if str(l).startswith('UNKNOWN')
                                 else f'MC{mc}: I/O cell enabled by OE line {l}, which selects no source (never written; meaning unknown)')
        oe_used = {p['mode'][1] for p in d['pins'].values() if isinstance(p.get('mode'), tuple)}
        self.warn += [f'OE line {i}: unknown select {o}' for i, o in sorted(unknown_oe.items()) if i in oe_used]
        if L.oe_fixed:                         # MAX 7000: keep only the OE pins some I/O cell selects
            sel = {p['mode'][1] for p in d['pins'].values() if isinstance(p.get('mode'), tuple)}
            d['oe'] = {i: v for i, v in d['oe'].items() if i in sel}
        used = used_inputs(d)
        # the combinations FUSEMAP.md 14.2 leaves undetermined, where their result can matter
        def read(mc):                          # the macrocell's output reaches the array or a bonded pin
            pin = d['pins'].get(mc, {})
            # an output pad holding the MAX 7000S unused-pad word is a pin Quartus reserved or left unused, not a design output
            out = pin.get('mode') not in (None, 'in', 'gnd', 'buried') and not pin.get('unused_word')
            jtag_pad = d['jtag'] and mc in (L.jtag_lc if jtag_cells is None else jtag_cells)   # the JTAG port owns it
            return f'MC{mc}' in used or (out and not jtag_pad and (pads is None or mc in pads))
        for mc, m in d['mcs'].items():
            b, rows = m['b'], m['rows']
            if m['reg'] and b[6] and b[2] and rows[2] is not None:
                self.warn.append(f'MC{mc}: global clear and a product-term clear together (undetermined)')
            if m['reg'] and b[5] and not b[3] and read(mc):
                self.warn.append(f'MC{mc}: PT3 both in the OR gate and as the clock (undetermined whether it clocks)')
            if rows[0] and (f'SEXP{mc}', False) in rows[0]:
                self.warn.append(f'MC{mc}: PT0 uses its own shared expander (undetermined)')
            # (MAX+PLUS II writes this in pure lenders on every family but the 7000E; where the unused word drives, a
            # bonded pad of one is a RESERVED pin showing the value)
            pin = d['pins'].get(mc, {})
            jtag_pad = d['jtag'] and mc in (L.jtag_lc if jtag_cells is None else jtag_cells)
            on_pin = pads is not None and mc in pads and not jtag_pad and pin.get('mode') not in (None, 'in', 'gnd', 'buried')
            if b[7] and not b[1] and b[9] and (f'MC{mc}' in used or on_pin):
                self.warn.append(f'MC{mc}: lender with PT1 lent and bit 9 = 1, ' + ('read' if f'MC{mc}' in used else 'driving its pad')
                                 + ' (undetermined; decoded as ' + ('PT0 XOR 1)' if b[0] else 'constant 0)'))
            bonded_cell = pin.get('mode') not in (None, 'buried')
            if L.fast_cfg_bit and b[L.fast_cfg_bit] == 0 and (not m['reg'] or not bonded_cell):
                self.warn.append(f'MC{mc}: fast-input bit (config bit {L.fast_cfg_bit}) = 0 on a '
                                 + ('combinational macrocell' if not m['reg'] else 'register without an I/O cell') + ' (never written; meaning unknown)')
            if L.cfg_bits > 14 and m['reg'] and not b[14] and mc not in L.padded():
                self.warn.append(f'MC{mc}: fast-input bit 14 = 0 on a register without an I/O cell (never written; meaning unknown)')
            if not b[0] and f'SEXP{mc}' in used:   # PT0 in the OR gate while its shared-expander column is read
                self.warn.append(f'MC{mc}: PT0 is in the OR gate (bit 0 = 0) and its shared expander is read (undetermined)')
        if d['jtag']:                          # JTAG on: its pads belong to the JTAG port (14.2)
            jc = L.jtag_lc if jtag_cells is None else jtag_cells
            self.warn += [f'IO{n} ({jc[n]}) is read while JTAG is enabled (undetermined)' for n in sorted(jc) if f'IO{n}' in used]
        if pads is not None:                   # an unbonded pad read through the PIA: its value is unknown (14.2)
            self.warn += [f'{s} is read, but this package does not bond that pad (its value is unknown)'
                          for s in sorted(used) if s.startswith('IO') and int(s[2:]) not in pads]
        G = L.glb_fields                       # global bits no field covers (MAX 7000S bits 3-9): never programmed
        known = {i for k, v in G.items() if k != 'usercode_bits' for i in (v if isinstance(v, list) else
                 range(v, v + 3) if k == 'clk' else range(v, v + G['usercode_bits']) if k == 'usercode' else [v])}
        glb = self.bits(self.glb_base, L.glb_bits) if L.glb_bits else ''
        self.warn += [f'global bit {i} programmed (its meaning is unknown' + ('; Quartus\'s MAX7000_USE_CHECKSUM_AS_USERCODE defect writes these, FUSEMAP.md 11.1)' if L.family == 'MAX7000S' else ')')
                      for i in range(len(glb)) if i not in known and glb[i] == '0']
        for v in d['vref']:                    # an enabled VREF pin: its pad is the reference input
            for mc in sorted((vref or {}).get(v.upper(), ())):
                pin = d['pins'].get(mc)
                if pin is not None:            # MAX+PLUS II leaves an output word in the cell, Quartus the input word
                    pin.update(mode='in', vref=v.upper())
                if f'IO{mc}' in used:          # read as logic input as well: undetermined (14.2)
                    self.warn.append(f'MC{mc}: {v.upper()} is enabled on this pad, which the design also reads as an input (undetermined)')
        for mc, m in d['mcs'].items():
            if (m.get('lender') and isinstance(m.get('clk'), tuple) and m['or'] == {frozenset()} and not m['invert']
                    and m['xor'] is None and f'MC{mc}' not in used
                    and (d['pins'].get(mc, {}).get('mode') in (None, 'in', 'gnd') or (d['jtag'] and mc in (L.jtag_lc if jtag_cells is None else jtag_cells)))):
                m['clk'] = None
        self.design = d
        return d


# ---------------------------------------------------------------- output
class Namer:
    """Signal naming.  `names` maps package pin number -> user signal name (e.g. 'D[0]', 'nRXF')."""
    def __init__(self, pkg='TC44', names=None, device='EPM3064A'):
        self.L = devices.Layout(device)
        self.lc2pin, self.ded, self.jtag_lcs = package_tables(device, pkg)
        try:                                   # the packages.json part the pins come from (package_tables' choice)
            self.part = self.L.part(pkg)
        except KeyError:
            self.part = self.L.parts()[0]
        self.names = dict(names or {})
        self.pin_of = {}
        self.mcname = {}

    @staticmethod
    def _assignments(path):
        """(location, name) pairs from a names file: QSF set_location_assignment lines (the name bare, "quoted" or
        {braced}; # comments skipped), or lines of a signal name and its pin, as in the examples' pins.txt."""
        import re
        try:
            text = open(path, encoding='latin-1').read()
        except OSError as e:
            sys.exit(f'--names {path}: {e.strerror}')
        out = []
        for line in text.splitlines():
            line = line.split('#', 1)[0].strip()
            m = re.match(r'set_location_assignment\s+(\S+)\s+-to\s+(?:"([^"]+)"|\{([^}]+)\}|(\S+))', line)
            if m:
                out.append((m[1], m[2] or m[3] or m[4]))
            elif re.fullmatch(r'[A-Za-z_][\w\[\]]*\s+[A-Z]*\d+', line):
                name, pin = line.split()
                out.append(('PIN_' + pin, name))
        if not out:
            print(f'--names {path}: no pin assignments found (set_location_assignment PIN_n -to NAME, or NAME PIN)', file=sys.stderr)
        return out

    @staticmethod
    def load(path):
        """the names file's pin names {pin: name} and macrocell names {macrocell: name}"""
        import re
        a = Namer._assignments(path)
        return ({(int(loc[4:]) if loc[4:].isdigit() else loc[4:]): name for loc, name in a if loc.startswith('PIN_')},
                {int(loc[2:]): re.sub(r'\W', '', name) for loc, name in a if re.fullmatch(r'LC\d+', loc)})

    def bind(self, d, lcnames=None):
        if d.get('jtag'):                      # with JTAG enabled the four JTAG pads are not user I/O
            self.lc2pin = {n: p for n, p in self.lc2pin.items() if n not in self.jtag_lcs}
        """Name registers/cells that drive a user-named pin after that pin (D[3] -> D3_r)."""
        for n, m in d['mcs'].items():
            p = self.lc2pin.get(n)
            if p in self.names and d['pins'][n]['mode'] not in ('in', 'gnd') and not is_pure_lender(m):
                self.mcname[n] = self.names[p].replace('[', '').replace(']', '') + ('_r' if m['reg'] else '_c')
        self.mcname.update(lcnames or {})
        return self

    def pin(self, p):
        nm = self.names.get(p, f'pin{p}')
        self.pin_of[nm] = p
        return nm

    def mc(self, n):
        return self.mcname.get(n, f'mc{n}')

    def sig(self, s):
        if s.startswith('IO'):
            n = int(s[2:])
            return self.pin(self.lc2pin[n]) if n in self.lc2pin else f'io{n}_nopin'
        if s in self.ded:
            return self.pin(self.ded[s])
        if s.startswith('MC'):
            return self.mc(int(s[2:]))
        return s.lower()

    def ports(self, ins, outs):
        """Verilog port declarations, grouping name[i] signals into buses."""
        import re
        dirs = {s: ('inout' if s in ins and s in outs else 'output' if s in outs else 'input') for s in set(ins) | set(outs)}
        buses, decl = {}, []
        for s in dirs:
            m = re.fullmatch(r'(\w+)\[(\d+)\]', s)
            if m:
                buses.setdefault(m[1], {})[int(m[2])] = dirs[s]
        done = set()
        def by_pin(x):                         # by pin (numbers before grid names like 'C3'), then name; pinless last
            p = self.pin_of.get(x)
            return (0, int(p), '', x) if str(p).isdigit() else (1, 0, str(p), x) if p is not None else (2, 0, '', x)
        for s in sorted(dirs, key=by_pin):
            m = re.fullmatch(r'(\w+)\[(\d+)\]', s)
            if m:
                if m[1] in done:
                    continue
                done.add(m[1])
                b = buses[m[1]]
                dd = set(b.values())
                decl.append(f"{'inout' if len(dd) > 1 else dd.pop()} [{max(b)}:{min(b)}] {m[1]}")
            else:
                decl.append(f'{dirs[s]} {s}')
        return decl

    def term(self, t):
        if t is None:
            return "1'b0"
        if not t:
            return "1'b1"
        return ' & '.join(('!' if inv else '') + self.sig(s) for s, inv in sorted(t, key=lambda x: (self.sig(x[0]), x[1])))

    def sop(self, terms):
        if not terms:
            return "1'b0"
        ts = sorted(self.term(t) for t in terms)
        return ' | '.join(f'({t})' if '&' in t else t for t in ts)


def used_inputs(d):
    s = set()
    def add(t):
        if t:
            s.update(x for x, _ in t)
    for m in d['mcs'].values():
        for t in m['or']:
            add(t)
        for k in ('xor', 'ena', 'aclr', 'apre', 'shared_exp'):     # a pin may be used only inside a shared expander
            add(m.get(k))
        c = m.get('clk')
        if isinstance(c, tuple):
            add(c[1])
        elif c:
            s.add(c.lstrip('!'))
        if m.get('gclr'):
            s.add('GCLRn')
    for src, _ in d['oe'].values():
        s.add(src)
    return s


def is_pure_sexp(m):
    """macrocell used only for its shared expander (PT0): config is the unused pattern apart from the turbo bit"""
    return ('shared_exp' in m and m['cfg'][:11] + '1' + m['cfg'][12:] == UNUSED_BY_WIDTH[len(m['cfg'])]
            and all(r == frozenset() for r in m['rows'][1:]))


def is_pure_lender(m):
    """lender whose own output is not used: own input constant 1 (PT1 erased or lent) and no clock edge (see decode) / not combinational use"""
    return m['lender'] and m['or'] == {frozenset()} and m.get('clk') is None and not m['invert'] and m['xor'] is None


def pin_mode(pin):
    """a pad's I/O-cell setting as the report prints it: 'in', 'out', 'gnd', 'tri(OE3)', with ' open-drain' and
    ' reserved?' (the MAX 7000S unused word on a used macrocell: a RESERVED pad, or an output with slow slew)"""
    if pin.get('vref'):
        return pin['vref']
    l = pin['mode'][1] if isinstance(pin['mode'], tuple) else None
    s = (pin['mode'] if l is None else f'tri(OE{l + 1} pin)' if pin.get('oe_pin') else
         f'tri(OE{l})' if isinstance(l, int) else f'tri(OE select {l[len("UNKNOWN_OE_SELECT_"):]}, unknown)')
    if pin['opendrain'] and pin['mode'] not in ('in', 'gnd', 'buried'):
        s += ' open-drain'
    if pin.get('unused_word'):
        s += ' reserved?'
    return s


def clock_text(bits, nm):
    """the global clock code as words: 'clock bits 001 (line A = GCLK1 pin 37, line B = OE2_GCLK2 pin 40)'"""
    if not bits:
        return 'one global clock (GCLK1)'
    if bits not in CLKSEL:
        return f'clock bits {bits} (unknown code)'
    def line(s):
        p = nm.ded.get(s.lstrip('!'))
        return s + (f' pin {p}' if p else '')
    return f'clock bits {bits} (line A = {line(CLKSEL[bits][0])}, line B = {line(CLKSEL[bits][1])})'


def report(d, nm):
    out = [f"JTAG {'enabled' if d['jtag'] else 'disabled'}, usercode {d['usercode']:0{nm.L.glb_fields['usercode_bits'] // 4}X}, {clock_text(d['clk_bits'], nm)}" if d['usercode'] is not None
           else f"no JTAG, {clock_text(d['clk_bits'], nm)}"]
    for v in d.get('vref', ()):
        mc = next((int(k) for k, x in devices.PACKAGES[nm.part].get('vref_lc', {}).items() if x == v.upper()), None)
        out.append(f"{v.upper()} pin enabled (reference input" + (f"; the I/O cell of MC{mc}, " + (f"pin {nm.lc2pin[mc]})" if mc in nm.lc2pin else "which has no pin)") if mc else ')'))
    if any(p.get('unused_word') and n in d['mcs'] and n in nm.lc2pin for n, p in d['pins'].items()):
        out.append("reserved? = the pad has the MAX 7000S unused I/O-cell word: Quartus writes it for a pin it reserves "
                   "(the pad carries the macrocell's signal) and for an output with slow slew rate; the fuses can't tell them apart")
    for i, (src, inv) in sorted(d['oe'].items()):
        if nm.L.oe_fixed:                      # MAX 7000: no OE lines, the I/O cell picks the OE1 / OE2 pin (active low)
            out.append(f"OE{i + 1} = {nm.sig(src)} (active low; no OE line, each I/O cell picks OE1 or OE2)")
        else:
            out.append(f"OE line {i} = {'!' if inv else ''}{nm.sig(src)}")
    used = used_inputs(d)
    for n, m in sorted(d['mcs'].items()):
        pin = d['pins'][n]
        p = nm.lc2pin.get(n)
        where = f"pin {p}{' ' + nm.names[p] if p in nm.names else ''} {pin_mode(pin)}" if p else ('JTAG ' + nm.jtag_lcs[n] if n in nm.jtag_lcs else 'buried')
        if 'shared_exp' in m:
            out.append(f'MC{n:<2} shared expander sexp{n} = !({nm.term(m["shared_exp"])})')
            if is_pure_sexp(m): continue
        # a lender whose own output goes nowhere: Quartus leaves it a register that never clocks, MAX+PLUS II makes
        # it a combinational cell whose data is PT1 (bit 9 = 0, bit 1 = 1; sometimes PT1 lent too with bit 9 = 1, every family but the 7000E)
        unused_out = (f'MC{n}' not in used and (pin['mode'] in ('in', 'gnd') or p is None or (d['jtag'] and n in nm.jtag_lcs)))
        if is_pure_lender(m) or (m['lender'] and not m['reg'] and m['or'] == {frozenset()} and unused_out):
            out.append(f'MC{n:<2} {nm.mc(n) + " " if n in nm.mcname else ""}[{where}] parallel-expander lender -> MC{n+1}: {nm.sop(m["lend_terms"])}')
            continue
        if m['lender']:
            out.append(f'MC{n:<2} parallel-expander lender -> MC{n+1}: {nm.sop(m["lend_terms"])}  (own input below is PT1)')
        e = nm.sop(m['or'])
        if m['invert']:
            e = f'!({e})'
        if m['xor'] is not None:
            e = f'({e}) ^ ({nm.term(m["xor"])})'
        if m['reg']:
            kind = 'TFF' if m['tff'] else 'DFF'
            c = m['clk']
            cs = f'PT({nm.term(c[1])})' if isinstance(c, tuple) else ('none' if c is None else ('!' if c[0] == '!' else '') + nm.sig(c.lstrip('!')))
            extra = ''.join(f' {k}=({nm.term(m[k])})' for k in ('ena', 'aclr', 'apre') if m.get(k) is not None)
            extra += ' gclr' if m['gclr'] else ''
            out.append(f'MC{n:<2} {nm.mc(n) + " " if n in nm.mcname else ""}[{where}] {kind} clk={cs}{extra}: {"T" if m["tff"] else "D"} = {e}')
        else:
            out.append(f'MC{n:<2} {nm.mc(n) + " " if n in nm.mcname else ""}[{where}] comb = {e}')
    return out


def canonical(d):
    """Placement/routing-independent form for equivalence comparison."""
    c = {}
    for n, m in d['mcs'].items():
        if is_pure_lender(m) or is_pure_sexp(m):
            continue
        c[n] = {k: m.get(k) for k in ('or', 'invert', 'xor', 'reg', 'tff', 'clk', 'ena', 'aclr', 'apre', 'gclr', 'turbo')}
    pins = {n: (p['mode'], p['slow'], p['opendrain']) for n, p in d['pins'].items()}
    return {'mcs': c, 'pins': pins, 'oe': {d['oe'][k] for k in d['oe']}, 'jtag': d['jtag'], 'usercode': d['usercode']}


def next_state_fn(n, m):
    """Return (support, truth table as int) of the macrocell's next-state / output function."""
    terms = list(m['or']) + ([m['xor']] if m['xor'] is not None else [])
    sup = sorted({s for t in terms for s, _ in t} | ({f'MC{n}'} if m['tff'] else set()))
    return sup, terms


def truth(n, m, sup):
    k = len(sup); full = (1 << (1 << k)) - 1
    var = {}
    for i, s in enumerate(sup):
        blk = (1 << (1 << i)) - 1
        v = 0
        for j in range(1 << (k - i - 1)):
            v |= blk << ((2 * j + 1) << i)
        var[s] = v
    def tt(t):
        r = full
        for s, inv in t:
            r &= (var[s] ^ full) if inv else var[s]
        return r
    e = 0
    for t in m['or']:
        e |= tt(t)
    if m['invert']: e ^= full
    if m['xor'] is not None: e ^= tt(m['xor'])
    if m['tff']: e ^= var[f'MC{n}']
    return e


def equivalent(n, a, b):
    """Functional equivalence of two decoded macrocells (same clocking/controls, same next-state function)."""
    for k in ('reg', 'clk', 'ena', 'aclr', 'apre', 'gclr'):
        if a.get(k) != b.get(k): return False
    sup = sorted(set(next_state_fn(n, a)[0]) | set(next_state_fn(n, b)[0]))
    if len(sup) > 18: return None
    return truth(n, a, sup) == truth(n, b, sup)


def verilog(d, nm, top='top'):
    ins = {nm.sig(s) for s in used_inputs(d) if not s.startswith('MC') and not s.startswith('?') and not s.startswith('SEXP')}
    outs = {}
    for n, p in d['pins'].items():
        if n in nm.lc2pin and p['mode'] not in ('in', 'gnd', 'buried') and n in d['mcs'] and not (is_pure_lender(d['mcs'][n]) or is_pure_sexp(d['mcs'][n])):
            outs[nm.pin(nm.lc2pin[n])] = n          # (the 7000S keeps a pure lender's unused pad enabled: nothing to emit for it)
    ports = nm.ports(ins, outs)
    v = [f'module {top}(', '    ' + ',\n    '.join(ports), ');']
    body, decl, sdefs, defs = [], [], [], []      # declarations first, then wires defined from them (ModelSim needs that order)
    oe_expr = {i: ('!' if inv else '') + nm.sig(src) for i, (src, inv) in d['oe'].items()}
    for n, m in sorted(d['mcs'].items()):
        if 'shared_exp' in m:
            decl.append(f'wire sexp{n};'); sdefs.append(f'assign sexp{n} = !({nm.term(m["shared_exp"])});')
        if is_pure_lender(m) or is_pure_sexp(m):
            continue
        e = nm.sop(m['or'])
        if m['invert']:
            e = f'!({e})'
        if m['xor'] is not None:
            e = f'({e}) ^ ({nm.term(m["xor"])})'
        name = nm.mc(n)
        if not m['reg']:
            decl.append(f'wire {name};')
            body.append(f'assign {name} = {e};')
        else:
            decl.append(f"reg {name} = 1'b{int(m['power_up_high'])};")   # the chip's power-up state (config bit 13)
            c = m['clk']
            if isinstance(c, tuple):
                decl.append(f'wire {name}_clk;'); defs.append(f'assign {name}_clk = {nm.term(c[1])};')
                edge = f'posedge {name}_clk'
            elif c is None:
                body.append(f'// MC{n}: register with no clock source decoded')
                continue
            else:
                edge = ('negedge ' if c[0] == '!' else 'posedge ') + nm.sig(c.lstrip('!'))
            sens, pre = [edge], []
            if m['gclr']:
                sens.append(f'negedge {nm.sig("GCLRn")}')
                pre.append((f'!{nm.sig("GCLRn")}', "1'b0"))
            if m['aclr'] is not None:
                decl.append(f'wire {name}_clr;'); defs.append(f'assign {name}_clr = {nm.term(m["aclr"])};')
                sens.append(f'posedge {name}_clr')
                pre.append((f'{name}_clr', "1'b0"))
            if m['apre'] is not None:
                decl.append(f'wire {name}_pre;'); defs.append(f'assign {name}_pre = {nm.term(m["apre"])};')
                sens.append(f'posedge {name}_pre')
                pre.append((f'{name}_pre', "1'b1"))
            nxt = f'{name} ^ ({e})' if m['tff'] else e
            s = f'always @({" or ".join(sens)})\n'
            for cond, val in pre:
                s += f'    if ({cond}) {name} <= {val};\n    else '
            if not pre:
                s += '    '
            if m['ena'] is not None:
                s += f'if ({nm.term(m["ena"])}) '
            s += f'{name} <= {nxt};'
            body.append(s)
    for p, n in sorted(outs.items(), key=lambda x: nm.pin_of[x[0]]):
        body.append(pin_assign(d, nm, p, n, nm.mc(n), oe_expr))
    return '\n'.join(v + [''] + decl + [''] + sdefs + defs + [''] + body + ['', 'endmodule', ''])


def pin_assign(d, nm, p, n, src, oe_expr):
    """assign statement for an output / tri-state / open-drain pin (open drain: only ever drives 0)"""
    mode, od = d['pins'][n]['mode'], d['pins'][n]['opendrain']
    en = None if mode == 'out' else oe_expr.get(mode[1], '?oe')
    if od:
        return f"assign {p} = ({en + ' && ' if en else ''}!{src}) ? 1'b0 : 1'bz;"
    return f'assign {p} = {src};' if en is None else f"assign {p} = {en} ? {src} : 1'bz;"


def wysiwyg(d, nm, top='top'):
    """Structural netlist of max_mcell primitives preserving product-term rows, FF type and expander lending."""
    ins = {nm.sig(s) for s in used_inputs(d) if not s.startswith(('MC', '?', 'SEXP'))}
    outs = {nm.pin(nm.lc2pin[n]): n for n, p in d['pins'].items()
            if n in nm.lc2pin and p['mode'] not in ('in', 'gnd') and n in d['mcs']}
    ports = nm.ports(ins, outs)
    v = [f'module {top}(', '    ' + ',\n    '.join(ports), ');', '']
    def bus(t):
        if not t:
            return '{vcc_w}'
        return '{' + ', '.join(('!' if inv else '') + nm.sig(s) for s, inv in sorted(t, key=lambda x: (nm.sig(x[0]), x[1]))) + '}'
    v.append('wire vcc_w = 1\'b1;')
    for n in sorted(d['mcs']):
        v.append(f'wire {nm.mc(n)}, mc{n}_pexp;')
    v.append('')
    for n, m in sorted(d['mcs'].items()):
        b, rows = m['b'], m['rows']
        conns = []
        # the fitter fills physical rows 1,2,3,4,0 in port order, so emit the rows in that order
        k = 0
        for i in (1, 2, 3, 4, 0):
            if b[i] == 0 and rows[i] is not None:
                conns.append(f'.pterm{k}({bus(rows[i])})')
                k += 1
        if m['xor'] is not None:
            conns.append(f'.pxor({bus(m["xor"])})')
        own_logic = m['lender'] and m['or'] != {frozenset()}
        if own_logic:
            conns.append('.pterm5(%s)' % (bus(rows[1]) if rows[1] is not None else "{1'b0}"))
        prev = d['mcs'].get(n - 1)
        if prev and prev['lender'] and (n - 1) % devices.Layout(d['device']).mc_per_lab != 0:
            conns.append(f'.pexpin(mc{n-1}_pexp)')
        par = {'operation_mode': ('xor' if m['xor'] is not None else 'invert' if m['invert'] else 'normal' if own_logic else 'vcc') if m['lender'] else 'xor' if m['xor'] is not None else 'invert' if m['invert'] else 'normal',
               'output_mode': 'reg' if (m['reg'] and m.get('clk')) else 'comb', 'pexp_mode': 'on' if m['lender'] else 'off'}
        if m['reg'] and m.get('clk'):
            c = m['clk']
            if isinstance(c, tuple):
                conns.append(f'.pclk({bus(c[1])})')
            else:
                conns.append(f'.clk({"!" if c[0] == "!" else ""}{nm.sig(c.lstrip("!"))})')
            if m['ena'] is not None: conns.append(f'.pena({bus(m["ena"])})')
            if m['aclr'] is not None: conns.append(f'.paclr({bus(m["aclr"])})')
            if m['apre'] is not None: conns.append(f'.papre({bus(m["apre"])})')
            if m['gclr']: conns.append(f'.aclr(!{nm.sig("GCLRn")})')
            par['register_mode'] = 'tff' if m['tff'] else 'dff'
            par['power_up'] = 'low'
        if not is_pure_lender(m):
            conns.append(f'.dataout({nm.mc(n)})')
        if m['lender']:
            conns.append(f'.pexpout(mc{n}_pexp)')
        v.append(f'max_mcell mc{n}_cell (\n    ' + ',\n    '.join(conns) + ');')
        v += [f'defparam mc{n}_cell.{k} = "{val}";' for k, val in par.items()]
        v.append('')
    oe_expr = {i: ('!' if inv else '') + nm.sig(src) for i, (src, inv) in d['oe'].items()}
    for p, n in sorted(outs.items(), key=lambda x: nm.pin_of[x[0]]):
        v.append(pin_assign(d, nm, p, n, nm.mc(n), oe_expr))
    return '\n'.join(v + ['', 'endmodule', ''])


def package_caveats(part):
    """the packages.json warnings for a part: pins MAX+PLUS II reports inconsistently, or POFs it writes wrongly"""
    e = devices.PACKAGES[part]
    return ([f"pin numbers of the {part} are unreliable: {e['unresolved']}"] if e.get('unresolved') else []) + \
           ([f"MAX+PLUS II's POFs for the {part} don't match the part: {e['maxplus_defect']}"] if e.get('maxplus_defect') else [])


def vref_cells(entry):
    """{'VREFA': {mc}, 'VREFB': {mc}}: the macrocell whose pad is the VREF pin, from a packages.json entry"""
    out = {}
    for k, v in entry.get('vref_lc', {}).items():
        out.setdefault(v, set()).add(int(k))
    return out


def pof_package(path, device, nfuses=None):
    """The package to number pins by, from the part Quartus wrote into the POF header.  Device and package are
    matched, not the speed grade, which packages.json lists only one of.  Returns (package code, the part as the
    POF names it or None, a warning or None); with no usable part in the header, TC44 or the device's first package."""
    import re
    L = devices.Layout(device)
    hdr = open(path, 'rb').read(1024).decode('latin-1')
    # a part of the device itself or of a device that shares its bitstreams (EPM7128A for the EPM7128S, ...)
    found = [p for p in re.findall(r'EPM[0-9A-Z]+(?:-\d+[A-Z]*)?', hdr) if devices._device_of(p) and devices.package_code(p)]
    named = [p for p in found if devices._device_of(p) and devices.canonical(devices._device_of(p)) == device]
    def fits(p):                               # MAX 7000 / 7000E: the package group must match the POF's length
        return nfuses is None or devices.PACKAGES.get(devices.Layout(devices._device_of(p)).part(devices.package_code(p)), {}).get('fuses', nfuses) == nfuses
    part = next((p for p in named if devices.package_code(p) in devices.Layout(devices._device_of(p)).packages() and fits(p)), None)
    if part:
        return devices.package_code(part), part, None
    same = [c for c in L.packages() if fits(L.part(c))]
    hint = [devices.package_code(p) for p in found if devices.package_code(p) in same]   # another device's part: its package
    pkg = hint[0] if hint else 'TC44' if 'TC44' in same else (same or L.packages())[0]
    known = [p for p in named if devices.package_code(p) in devices.Layout(devices._device_of(p)).packages()]
    if known:
        why = f'the POF names {known[0]}, whose POF has {devices.PACKAGES[devices.Layout(devices._device_of(known[0])).part(devices.package_code(known[0]))]["fuses"]} fuses, not {nfuses}'
    elif named:
        why = f'the POF names {named[0]}, which is not in packages.json'
    elif found:
        why = f'the POF names {found[0]}, a part of another device than its fuses (the {device})'
    elif re.search(r'\b' + re.escape(device) + r'\b', hdr) or any(re.search(r'\b' + n + r'\b', hdr) for n, e in devices.LAYOUT.items() if e.get('alias_of') == device):
        why = 'the POF names only the device, not the package'
    else:
        why = 'the POF names no part'
    return pkg, None, f'{why}; pin numbers are those of the {L.part(pkg)}'


def qsf(d, nm, device=None, top='top', vfile='top.v', cell_suffix='', pkg='TC44'):
    L = devices.Layout(d.get('device', 'EPM3064A'))
    device = device or L.part(pkg)
    q = [f"set_global_assignment -name FAMILY {L.family}", f'set_global_assignment -name DEVICE "{device}"',
         f'set_global_assignment -name TOP_LEVEL_ENTITY {top}', f'set_global_assignment -name VERILOG_FILE {vfile}']
    pins = set()
    for s in used_inputs(d):
        if not s.startswith(('MC', '?', 'SEXP')):
            pins.add(nm.sig(s))
    for n, m in d['mcs'].items():
        if (is_pure_lender(m) and not cell_suffix) or is_pure_sexp(m):
            continue
        p = d['pins'][n]
        if n in nm.lc2pin and p['mode'] not in ('in', 'gnd') and not is_pure_lender(m):
            pins.add(nm.pin(nm.lc2pin[n]))
            if p['slow']:
                q.append(f'set_instance_assignment -name SLOW_SLEW_RATE ON -to {nm.pin(nm.lc2pin[n])}')
        else:
            q.append(f'set_location_assignment LC{n} -to ' + (f'mc{n}{cell_suffix}' if cell_suffix else nm.mc(n)))
        if not m['turbo']:
            q.append(f'set_instance_assignment -name MAX7000_INDIVIDUAL_TURBO_BIT OFF -to ' + (f'mc{n}{cell_suffix}' if cell_suffix else nm.mc(n)))
    for p in sorted(pins, key=lambda x: nm.pin_of.get(x, 0)):
        if p in nm.pin_of:
            q.append(f'set_location_assignment PIN_{nm.pin_of[p]} -to {p}')
    unused = [p['mode'] for n, p in d['pins'].items() if n in nm.lc2pin and f'IO{n}' not in used_inputs(d)
              and (n not in d['mcs'] or p['mode'] in ('in', 'gnd'))]
    if unused and unused.count('in') > unused.count('gnd'):
        q.append('set_global_assignment -name RESERVE_ALL_UNUSED_PINS "AS INPUT TRI-STATED"')
    if not d['jtag']:
        q.append('set_global_assignment -name MAX7000_ENABLE_JTAG_BST_SUPPORT OFF')
    for v in d.get('vref', ()):
        q.append(f'set_global_assignment -name ENABLE_{v.upper()}_PIN ON')
    ucbits = L.glb_fields['usercode_bits']
    if d['usercode'] != (1 << ucbits) - 1:
        # The MAX 7000S has a 16-bit user code under its own assignment; Quartus ignores the 32-bit one there.
        name = 'MAX7000S_JTAG_USER_CODE' if ucbits == 16 else 'MAX7000_JTAG_USER_CODE'
        q.append(f'set_global_assignment -name {name} {d["usercode"]:0{ucbits // 4}X}')
    return '\n'.join(q) + '\n'


if __name__ == '__main__':
    import argparse, signal
    ap = argparse.ArgumentParser()
    ap.add_argument('pof')
    ap.add_argument('--verilog')
    ap.add_argument('--qsf')
    ap.add_argument('--package', help="package for pin numbering: a code such as TC44 or LC44, or a part name such as EPM7064SLC44-10 (default: the part named in the POF; if it names none, TC44 if the device comes in it, else its first package)")
    ap.add_argument('--names', help='signal names: a QSF with set_location_assignment PIN_n -to NAME lines, or lines of NAME PIN like the examples\' pins.txt')
    ap.add_argument('--wysiwyg', action='store_true', help='emit max_mcell structural netlist instead of behavioral RTL')
    a = ap.parse_args()
    if hasattr(signal, 'SIGPIPE'):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)    # decode.py x.pof | head: stop quietly
    try:
        dec = Decoder(read_fuses(a.pof))
    except (OSError, PofError, devices.UnknownDevice) as e:
        sys.exit(f'decode: {a.pof}: {getattr(e, "strerror", None) or e}')
    def write(path, text):
        try:
            open(path, 'w').write(text)
        except OSError as e:
            sys.exit(f'decode: {path}: {e.strerror}')
    d = {'device': dec.device}                 # the package is worked out first: its JTAG cells matter to decode()
    part = None                                # the full part name for the QSF, when known
    pindev = d['device']                       # the device whose packages number the pins (an alias such as EPM7128A)
    if a.package:
        dev = devices._device_of(a.package.strip().upper())
        if dev and devices.canonical(dev) == d['device']:
            pindev = dev
        elif not dev and devices.package_code(a.package) not in devices.Layout(pindev).packages():
            # a package only a device sharing these bitstreams comes in (EPM7128A TQFP-144 for an EPM7128S POF)
            pindev = next((n for n, e in devices.LAYOUT.items() if e.get('alias_of') == d['device']
                           and devices.package_code(a.package) in devices.Layout(n).packages()), pindev)
        try:
            pp = devices.Layout(pindev).part(a.package)
        except KeyError as e:
            sys.exit(f'decode: --package {a.package}: {e.args[0]}')
        want = devices.PACKAGES[pp].get('fuses')
        if want is not None and want != len(dec.f):
            sys.exit(f'decode: --package {a.package}: its POF has {want} fuses, this one {len(dec.f)} (another package of the {pindev})')
        if dev:
            part = a.package.strip().upper()
    else:
        a.package, part, why = pof_package(a.pof, d['device'], len(dec.f))
        if part:
            pindev = devices._device_of(part)
        if why:
            print(f'decode: {why} (use --package to choose)', file=sys.stderr)
    lc2pin, _, jt = package_tables(pindev, a.package)
    for w in package_caveats(Namer(pkg=a.package, device=pindev).part):
        print(f'decode: {w}', file=sys.stderr)
    d = dec.decode(jtag_cells=jt, pads=set(lc2pin), vref=vref_cells(devices.PACKAGES[Namer(pkg=a.package, device=pindev).part]))
    names, lcnames = Namer.load(a.names) if a.names else (None, None)
    nm = Namer(pkg=a.package, device=pindev, names=names).bind(d, lcnames)
    print('\n'.join(report(d, nm)))
    for w in dict.fromkeys(dec.warn):
        print('WARNING:', w)
    if a.verilog:
        write(a.verilog, (wysiwyg if a.wysiwyg else verilog)(d, nm))
    if a.qsf and devices.Layout(d['device']).family in ('MAX7000', 'MAX7000E'):
        print(f"decode: no QSF for the {d['device']}: no Quartus version supports the MAX 7000 / 7000E (MAX+PLUS II only)", file=sys.stderr)
    elif a.qsf and pindev != d['device']:
        print(f"decode: no QSF for the {pindev}: Quartus II 13.0sp1 doesn't support it (its bitstreams are the {d['device']}'s)", file=sys.stderr)
    elif a.qsf and devices.PACKAGES[nm.part].get('maxplus_only'):
        print(f"decode: no QSF for the {nm.part}: Quartus II 13.0sp1 doesn't offer this package (MAX+PLUS II only)", file=sys.stderr)
    elif a.qsf:
        # the POF's own part name when Quartus II 13.0sp1 has it, else packages.json's part (or a Quartus part of that package)
        qp = devices.PACKAGES[nm.part].get('quartus_parts', [])
        if part not in qp:
            new = nm.part if nm.part in qp or not qp else qp[0]
            if part and part != new:
                print(f'decode: QSF device {new}: Quartus II 13.0sp1 has no {part}', file=sys.stderr)
            part = new
        write(a.qsf, qsf(d, nm, device=part, vfile=os.path.basename(a.verilog or 'top.v'), cell_suffix='_cell' if a.wysiwyg else '', pkg=a.package))
