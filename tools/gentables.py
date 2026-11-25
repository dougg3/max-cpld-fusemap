#!/usr/bin/env python3
"""Generate the tables in FUSEMAP.md, TABLES.md and PINS.md from the JSON files in tools/.

A generated table sits between <!-- table:NAME --> and <!-- /table:NAME -->; everything outside the markers is
hand-written.  TABLES.md and PINS.md are generated whole.

usage: gentables.py --check    report every table that differs from the JSON (exit 1 if any)
       gentables.py --update   rewrite them"""
import json, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
sys.path.insert(0, HERE)
import devices

ALL = devices.LAYOUT
LAY = {n: d for n, d in ALL.items() if 'alias_of' not in d}          # devices with a layout of their own
ALIASES = {n: d['alias_of'] for n, d in ALL.items() if 'alias_of' in d}
PKG = devices.PACKAGES
FAMILIES = ('MAX3000A', 'MAX7000AE', 'MAX7000S', 'MAX7000B', 'MAX7000E', 'MAX7000')
FAMNAME = {'MAX3000A': 'MAX 3000A', 'MAX7000AE': 'MAX 7000AE', 'MAX7000S': 'MAX 7000S', 'MAX7000B': 'MAX 7000B',
           'MAX7000E': 'MAX 7000E', 'MAX7000': 'MAX 7000'}
SIZES = sorted({d['macrocells'] for d in LAY.values()})
DEDICATED = ('GCLK1', 'OE1', 'GCLRn', 'OE2_GCLK2')


def devs(aliases=False):
    """every device with a layout of its own, by family, then size; aliases=True adds the devices that share
    another's bitstreams (after the device they share it with)"""
    out = sorted(LAY, key=lambda n: (FAMILIES.index(LAY[n]['family']), LAY[n]['macrocells']))
    if aliases:
        for a, t in sorted(ALIASES.items()):
            out.insert(out.index(t) + 1, a)
    return out


def fuse_counts(d):
    return ' / '.join(str(v['fuses']) for v in d['variants']) if d.get('variants') else str(d['fuses'])


def parts_of(dev):
    return sorted(p for p in PKG if devices._device_of(p) == dev)


def table(name):
    return json.load(open(os.path.join(HERE, name)))


def ncells(d):
    if d.get('variants'):
        return ' / '.join(str(len(v['io_cells'])) for v in d['variants'])
    return len(d.get('io_cells') or ()) or d['macrocells']


def direct_positions(d):
    """the PIA positions of a mux that select a source (the link and the 7000B input-standard code excluded)"""
    if d.get('pia_code_bits'):                 # binary code: the wired positions (codes past them select nothing)
        return list(range(1 + max(int(k.split('.')[1]) for k in table(d['pia_table']))))
    skip = set(d.get('pia_in_std') or ()) | ({d['pia_link']['position']} if 'pia_link' in d else set())
    return [b for b in range(d['pia_bits']) if b not in skip]


def oe_selects(d):
    if d.get('oe_code_bits'):
        return list(range(2 ** d['oe_code_bits']))
    if not d['oe_lines']:
        return []
    skip = set(d.get('oe_in_std') or ()) | {d['oe_pol']}
    return [b for b in range(d['oe_bits']) if b not in skip]


def rep(size):
    """the device whose tables stand for a size (they are the same on every device of that size)"""
    return next(n for n in devs() if LAY[n]['macrocells'] == size)


def sizes_of(size):
    return [n for n in devs() if LAY[n]['macrocells'] == size]


def md(head, rows, align=None):
    align = align or ['---'] * len(head)
    return ['| ' + ' | '.join(head) + ' |', '|' + '|'.join(align) + '|'] + ['| ' + ' | '.join(map(str, r)) + ' |' for r in rows]


# ---- FUSEMAP.md tables

def t_devices():
    rows = []
    for n in devs():
        d = LAY[n]
        pia = f"{d['pia_bits']} (code {d['pia_code_bits']})" if d.get('pia_code_bits') else d['pia_bits']
        oe = 'OE1 / OE2 pins' if d.get('oe_fixed') else f"{d['oe_lines']} x {d['oe_bits']}"
        rows.append([n, FAMNAME[d['family']], d['macrocells'], d['labs'], ncells(d), d['cfg_bits'], pia,
                     oe, d['io_bits'], d['glb_bits'], fuse_counts(d)])
    return md(['device', 'family', 'macrocells', 'LABs', 'I/O cells', 'config word', 'PIA mux', 'OE lines',
               'I/O cell', 'global bits', 'total fuses'], rows, ['---', '---'] + ['---:'] * 9)


def t_regions():
    rows = []
    for n in devs():
        d = LAY[n]
        R = d['regions']
        if d.get('variants'):
            ends = [v['fuses'] for v in d['variants']]
            glb = ' / '.join(str(e - d['glb_bits']) for e in ends)
            rows.append([n, R['pt'], R['cfg'], R['pia'], R['oe'] if d['oe_lines'] else '-', R['io'],
                         glb if d['glb_bits'] else '-', ' / '.join(map(str, ends))])
        else:
            rows.append([n, R['pt'], R['cfg'], R['pia'], R['oe'], R['io'], R['glb'], d['fuses']])
    return md(['device', 'AND array', 'configuration', 'PIA', 'OE lines', 'I/O cells', 'global bits', 'end'], rows,
              ['---'] + ['---:'] * 7)


def t_sizes():
    rows = []
    for s in SIZES:
        d = LAY[rep(s)]
        link = d.get('pia_link', {}).get('position')
        nd = len(direct_positions(d))
        if link is None:
            pairs = '-'
        elif d.get('pia_pairs'):
            pairs = ', '.join(f'{a}-{b}' for a, b in enumerate(d['pia_pairs']) if a < b)
        else:
            pairs = f"L and {d['labs'] - 1}-L"
        rows.append([s, d['labs'], ncells(d), 'one' if not link else 'two', f'0-{nd - 1}', link if link is not None else '-',
                     pairs, d['oe_lines'] or '-', f'0-{len(oe_selects(d)) - 1}' if oe_selects(d) else '-', d.get('oe_pol', '-')])
    return md(['macrocells', 'LABs', 'I/O cells', 'PIA levels', 'direct positions', 'link position', 'LAB pairs',
               'OE lines', 'OE selects', 'OE polarity'], rows, ['---:'] * 3 + ['---'] * 7)


def t_spare():
    rows = []
    for s in SIZES:
        d = LAY[rep(s)]
        pia = table(d['pia_table'])
        dp = direct_positions(d)
        empty = [f'{m}.{b}' for m in range(d['pia_muxes']) for b in dp if f'{m}.{b}' not in pia]
        byp = collections.Counter(int(k.split('.')[1]) for k in empty)
        oe = table(d['oe_table']) if d.get('oe_table') else {}
        oempty = [f'{l}.{b}' for l in range(d['oe_lines']) for b in range(len(oe_selects(d))) if f'{l}.{b}' not in oe]
        rows.append([s, f"{len(pia)} of {d['pia_muxes'] * len(dp)}",
                     ', '.join(f'position {b} of {c} muxes in each LAB' for b, c in sorted(byp.items())) or 'none',
                     f"{len(oe)} of {d['oe_lines'] * len(oe_selects(d))}" if d['oe_lines'] else '-', ', '.join(oempty) or ('none' if d['oe_lines'] else '-')])
    return md(['macrocells', 'PIA positions with a source', 'PIA positions with none', 'OE slots with a source',
               'OE slots with none'], rows, ['---:', '---', '---', '---', '---'])


def jtag_cells(p):
    return {int(k): v for k, v in PKG[p].get('jtag_lc', devices.by_part(p).jtag_lc).items()} if 'jtag' in PKG[p] else {}


def t_packages():
    rows = []
    for n in devs(aliases=True):
        for p in parts_of(n):
            e = PKG[p]
            jl = {v: k for k, v in jtag_cells(p).items()}
            vr = {v: k for k, v in e.get('vref_lc', {}).items()}
            rows.append([p + (' (pins unresolved)' if e.get('unresolved') else ' (MAX+PLUS II POFs wrong)' if e.get('maxplus_defect') else ''), e['npins'], len(e['lc2pin']), ' / '.join(str(jl[s]) for s in ('TDI', 'TMS', 'TCK', 'TDO')) if jl else '-',
                         ' / '.join(e['jtag'][s] for s in ('TDI', 'TMS', 'TCK', 'TDO')) if 'jtag' in e else '-',
                         ' / '.join(e['dedicated'][s] for s in DEDICATED),
                         ' / '.join(f"{vr[s]} (pin {e['lc2pin'][vr[s]]})" if vr[s] in e['lc2pin'] else f"{vr[s]} (no pin)" for s in ('VREFA', 'VREFB')) if vr else '-'])
    return md(['part', 'pins', 'macrocell pads', 'JTAG cells TDI / TMS / TCK / TDO', 'JTAG pins', 'GCLK1 / OE1 / GCLRn / OE2_GCLK2 pins',
               'VREFA / VREFB cells'], rows, ['---', '---:', '---:', '---', '---', '---', '---'])


def t_idcodes():
    return md(['device', 'IDCODE'], [[n, f"`{LAY[n]['idcode']}`"] for n in devs() if 'idcode' in LAY[n]])


def t_jtag_rows():
    rows = []
    for n in devs():
        if 'idcode' not in LAY[n]:             # no JTAG (MAX 7000, MAX 7000E)
            continue
        j = table(f'jtag_{n.lower()}.json')
        multi = sum(len(v) > 1 for v in j['map'].values())
        g = ', '.join(f"IR `{ir}` {v['rows']} x {v['row_bits']}" for ir, v in j['groups'].items())
        rows.append([n, g, 'one each' if not multi else f'one each, plus filler copies of {multi} fuses'])
    return md(['device', 'PROGRAM data shifts (IR, count x bits)', 'stream positions per fuse'], rows)


# ---- TABLES.md

def tables_md():
    o = ['# PIA and output-enable tables', '',
         'Generated from `tools/pia_<size>.json`, `tools/pia_link.json` and `tools/oe_<size>.json` by `tools/gentables.py`. '
         'What a position means is in `FUSEMAP.md` sections 7 and 8: on most families one programmed fuse selects it, on '
         'the MAX 7000 and MAX 7000E it is stored as a binary code. The tables depend only on the device size: every device '
         'of a size and every LAB of a device is wired the same way (`FUSEMAP.md` 14.4 lists the few positions taken on '
         'trust). A dash means the position has no source.', '',
         'Source names: `MCn` is the output of macrocell n, `IOn` the pad of macrocell n read as an input, and `GCLK1`, '
         '`OE1`, `GCLRn` and `OE2_GCLK2` are the dedicated inputs.', '']
    o += ['## Contents', ''] + [f'- [{s} macrocells](#{s}-macrocells)' for s in SIZES] + ['- [PIA link](#pia-link)', '']
    for s in SIZES:
        d = LAY[rep(s)]
        pia = table(d['pia_table'])
        oe = table(d['oe_table']) if d.get('oe_table') else {}
        dp = [b for b in direct_positions(d) if any(f'{m}.{b}' in pia for m in range(d['pia_muxes']))]
        fams = {LAY[n]['family'] for n in sizes_of(s)}
        bins = [f for f in ('MAX7000', 'MAX7000E') if f in fams]
        note = ''
        if bins == ['MAX7000']:
            note = (' The MAX 7000 device stores the PIA positions below as binary codes (`FUSEMAP.md` 7.4)'
                    + (' and has no output-enable lines, only the OE1 / OE2 pins (8)' if d.get('oe_table') else '') + '.')
        elif bins:
            note = (' The MAX 7000 and MAX 7000E devices store the PIA positions below as binary codes (`FUSEMAP.md` 7.4),'
                    ' and the MAX 7000E its output-enable positions too (8); the MAX 7000 has no output-enable lines,'
                    ' only the OE1 / OE2 pins.')
        al = sorted(n for n, a in ALIASES.items() if a in sizes_of(s))
        if al:
            note += ' ' + ' '.join(f'The {n} uses the {ALIASES[n]}\'s bitstreams.' for n in al)
        o += [f'## {s} macrocells', '', 'Devices: ' + ', '.join(sizes_of(s)) + '.' + note, '', f'### PIA, mux m, direct position b', '']
        o += md(['mux'] + [str(b) for b in dp], [[m] + [pia.get(f'{m}.{b}', '-') for b in dp] for m in range(d['pia_muxes'])],
                ['---:'] + ['---'] * len(dp))
        if not oe:
            o += ['', 'No output-enable lines at this size (the MAX 7000 EPM7096 has only the OE1 / OE2 pins).', '']
            continue
        o += ['', '### Output-enable lines, line l, select position b', '']
        sel = [b for b in oe_selects(d) if any(f'{l}.{b}' in oe for l in range(d['oe_lines']))]
        o += md(['line'] + [str(b) for b in sel], [[l] + [oe.get(f'{l}.{b}', '-') for b in sel] for l in range(d['oe_lines'])],
                ['---:'] + ['---'] * len(sel))
        o += ['']
    link = {int(k): v for k, v in table('pia_link.json').items()}
    o += ['## PIA link', '', 'Used by the two-level PIA of 128 macrocells and up (`FUSEMAP.md` 7.2), on every family but the MAX 7000 '
          'and MAX 7000E (7.4). When the link position of mux m in an upper LAB (index >= LABs/2) is programmed, the mux '
          'takes the direct selection of mux T(m) of its partner LAB. A lower LAB\'s mux m takes the direct selection of '
          'the upper LAB\'s mux u with T(u) = m.', '']
    o += md(['m', 'T(m)', 'm', 'T(m)', 'm', 'T(m)', 'm', 'T(m)'],
            [sum(([m, link[m]] for m in range(r, 36, 9)), []) for r in range(9)], ['---:'] * 8)
    return '\n'.join(o) + '\n'


# ---- PINS.md

def pins_md():
    o = ['# Package pins', '',
         'Generated from `tools/packages.json` by `tools/gentables.py`. For every device, the package pin bonded to each '
         "macrocell's pad. A dash means the macrocell has no pad in that package; it can still be used as buried logic. "
         'The JTAG and VREF pads are marked. With JTAG disabled the JTAG pads are ordinary I/O, and a VREF pad is an '
         'ordinary pad unless its VREF pin is enabled (`FUSEMAP.md` 11.1). The I/O cell column gives the macrocell\'s '
         'position in the I/O-cell order (`FUSEMAP.md` 9.1; none = the macrocell has no I/O cell). '
         'On the MAX 7000B, bank is the VCCIO bank of the pad. Each package column is headed by one part; every other '
         'speed and temperature grade in that package has the same pins.', '', '## Contents', '']
    o += [f'- [{n}](#{n.lower()})' for n in devs(aliases=True)] + ['']
    for n in devs(aliases=True):
        d = LAY[ALIASES.get(n, n)]
        L = devices.Layout(n)
        ps = parts_of(n)
        if not ps:
            continue
        order = d.get('io_cells') or list(range(1, d['macrocells'] + 1))
        idx = {mc: i for i, mc in enumerate(order)} if not d.get('variants') else {}
        banks = {}
        for p in ps:
            banks.update({int(k): v for k, v in PKG[p].get('bank', {}).items()})
        head = ['macrocell', 'LAB'] + ([] if d.get('variants') else ['I/O cell']) + (['bank'] if banks else []) + [p for p in ps]
        rows = []
        for mc in range(1, d['macrocells'] + 1):
            r = [mc, L.lab_name(L.lab(mc)) if hasattr(L, 'lab_name') else lab_name(L.lab(mc))] + ([] if d.get('variants') else [idx.get(mc, 'none')])
            if banks:
                r.append(banks.get(mc, '-'))
            for p in ps:
                e = PKG[p]
                pin = e['lc2pin'].get(str(mc))
                mark = jtag_cells(p).get(mc) or e.get('vref_lc', {}).get(str(mc))
                r.append((f'- ({mark} cell)' if mark else '-') if pin is None else f'{pin} ({mark})' if mark else pin)
            rows.append(r)
        o += [f'## {n}', '']
        if n in ALIASES:
            o += [f'Same bitstreams as the {ALIASES[n]} (`FUSEMAP.md` 2).', '']
        for p in ps:
            if PKG[p].get('unresolved'):
                o += [f"**{p}: pins unresolved.** {PKG[p]['unresolved'][0].upper()}{PKG[p]['unresolved'][1:]}; the column gives the report's pins.", '']
            if PKG[p].get('maxplus_defect'):
                o += [f"**{p}: MAX+PLUS II's POFs don't match the part.** {PKG[p]['maxplus_defect']}; the column gives the part's pins.", '']
        if d.get('variants'):
            o += ["The POF has an I/O cell only for each bonded pad, in macrocell order, so a pad's I/O cell is at its position "
                  "among the package's bonded macrocells (`FUSEMAP.md` 9.1).", '']
        o += md(head, rows, ['---:', ':---:'] + ([] if d.get('variants') else ['---:']) + (['---:'] if banks else []) + ['---:'] * len(ps))
        o += ['']
    return '\n'.join(o) + '\n'


def lab_name(L):
    """Quartus's LAB names: A-Z, then AA-AF"""
    return chr(65 + L) if L < 26 else 'A' + chr(65 + L - 26)


INLINE = {'devices': t_devices, 'regions': t_regions, 'sizes': t_sizes, 'spare': t_spare, 'packages': t_packages,
          'idcodes': t_idcodes, 'jtag-rows': t_jtag_rows}
WHOLE = {'TABLES.md': tables_md, 'PINS.md': pins_md}


def fill(text):
    def sub(m):
        return f'<!-- table:{m[1]} -->\n' + '\n'.join(INLINE[m[1]]()) + f'\n<!-- /table:{m[1]} -->'
    return re.sub(r'<!-- table:([\w-]+) -->\n.*?<!-- /table:\1 -->', sub, text, flags=re.S)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else '--check'
    if len(sys.argv) > 2 or mode not in ('--check', '--update'):
        print(__doc__)
        sys.exit(0 if mode in ('-h', '--help') else 2)
    bad = []
    targets = {'FUSEMAP.md': lambda: fill(open(os.path.join(ROOT, 'FUSEMAP.md')).read())}
    targets.update(WHOLE)
    for name, gen in targets.items():
        path = os.path.join(ROOT, name)
        new = gen()
        old = open(path).read() if os.path.exists(path) else ''
        if new != old:
            bad.append(name)
            if mode == '--update':
                open(path, 'w').write(new)
    if mode == '--update':
        print('updated:', ', '.join(bad) or 'nothing')
    else:
        print('differ from the JSON:', ', '.join(bad) if bad else 'none, all tables match')
        sys.exit(bool(bad))
