#!/usr/bin/env python3
"""Minimal Altera POF parser: splits packets, extracts the fuse bit array."""
import struct, sys

class PofError(ValueError):
    """the file is not a POF, or is cut short"""


def packets(data):
    if data[:4] != b'POF\0':
        raise PofError('not a POF file (it does not start with "POF\\0")')
    if len(data) < 12:
        raise PofError('POF file cut short in its header')
    ver, n = struct.unpack_from('<II', data, 4)
    off = 12
    out = []
    for _ in range(n):
        if off + 6 > len(data):
            raise PofError(f'POF file cut short: the header lists {n} packets, the file ends after {len(out)}')
        tag, ln = struct.unpack_from('<HI', data, off)
        if off + 6 + ln > len(data):
            raise PofError(f'POF file cut short in packet {tag:#x}')
        out.append((tag, data[off+6:off+6+ln]))
        off += 6 + ln
    return out

def fuses(path):
    """Return list of fuse bits (LSB-first within each byte) from tag 0x11."""
    for tag, body in packets(open(path, 'rb').read()):
        if tag == 0x11:
            if len(body) < 12:
                raise PofError('POF fuse-data packet (0x11) cut short')
            nbits = struct.unpack_from('<I', body, 6)[0]
            raw = body[12:]
            if (nbits + 7) // 8 > len(raw):
                raise PofError(f'POF fuse-data packet holds {len(raw) * 8} fuses, but its header says {nbits}')
            return [(raw[i >> 3] >> (i & 7)) & 1 for i in range(nbits)]
    raise PofError('POF file has no fuse-data packet (0x11)')

def crc16_x25(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return crc ^ 0xFFFF


def write_pof(template_path, fuse_bits, out_path, fix_checksum=True):
    """Write a POF identical to the template except for the fuse payload (and optionally the tag-8 checksum)."""
    data = open(template_path, 'rb').read()
    out = bytearray(data[:12]); off = 12
    n = struct.unpack_from('<I', data, 8)[0]
    for _ in range(n):
        tag, ln = struct.unpack_from('<HI', data, off); body = bytearray(data[off+6:off+6+ln])
        if tag == 0x11:
            raw = bytearray((len(fuse_bits) + 7) // 8)
            for i, b in enumerate(fuse_bits):
                if b: raw[i >> 3] |= 1 << (i & 7)
            body[12:] = raw
        out += struct.pack('<HI', tag, len(body))
        if tag == 8 and fix_checksum:
            body = bytearray(struct.pack('<H', crc16_x25(bytes(out))))   # CRC-16/X-25 over everything before the value
        out += body; off += 6 + ln
    open(out_path, 'wb').write(out)


if __name__ == '__main__':
    usage = 'usage: pof.py <file.pof>   (lists the packets of a POF)'
    if len(sys.argv) == 2 and sys.argv[1] in ('-h', '--help'):
        print(usage)
        sys.exit(0)
    if len(sys.argv) != 2:
        sys.exit(usage)
    try:
        pk = packets(open(sys.argv[1], 'rb').read())
    except (OSError, PofError) as e:
        sys.exit(f'pof: {sys.argv[1]}: {getattr(e, "strerror", None) or e}')
    for tag, body in pk:
        if tag == 0x11:
            print(f'tag {tag:#x} len {len(body)} hdr {body[:12].hex()}')
        else:
            print(f'tag {tag:#x} len {len(body)} {body[:64]!r}')
