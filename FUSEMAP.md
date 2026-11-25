# MAX 3000A / MAX 7000 fuse map

What every fuse in a POF programming file does, for the 32 devices of the MAX 3000A, MAX 7000, MAX 7000E, MAX 7000S, MAX 7000AE and MAX 7000B families, and for the EPM7032V, EPM7128A and EPM7256A, which use the bitstreams of the EPM7032, EPM7128S and EPM7256S, respectively. All of them share the same architecture: macrocells in logic array blocks (LABs) of 16, five product terms per macrocell, a programmable interconnect array (PIA) feeding each LAB, output enables, an I/O cell per pad and (on most families) a field of global bits. The families differ in a few fields, and the device sizes in how wide some of them are. This document describes the common structure once and gives each difference where it applies.

The MAX 7000 (EPM7032 to EPM7256, no suffix) and the MAX 7000E are supported only by MAX+PLUS II, so what is said here about them comes only from MAX+PLUS II 10.2's bitstreams; so do the pinouts of the packages only MAX+PLUS II offers (12.1). Everything else was worked out with Quartus II and checked against MAX+PLUS II.

The tables that are too long for this document are generated from the JSON files in `tools/`:

- [`TABLES.md`](TABLES.md): the PIA, PIA-link and output-enable source tables of every size.
- [`PINS.md`](PINS.md): the pin of every macrocell's pad in every package.

## Contents

1. [Conventions](#1-conventions)
2. [Devices and layout](#2-devices-and-layout)
3. [The POF file](#3-the-pof-file)
4. [Decoding a fuse number](#4-decoding-a-fuse-number)
5. [AND array](#5-and-array)
6. [Macrocell configuration](#6-macrocell-configuration)
7. [PIA](#7-pia)
8. [Output-enable lines](#8-output-enable-lines)
9. [I/O cells](#9-io-cells)
10. [The MAX 7000B input-standard code](#10-the-max-7000b-input-standard-code)
11. [Global bits](#11-global-bits)
12. [Packages](#12-packages)
13. [JTAG](#13-jtag)
14. [What is not known](#14-what-is-not-known)
15. [Notes on the data sheets](#15-notes-on-the-data-sheets)

## 1. Conventions

A fuse value of **0 means programmed and 1 means erased**, which is the state of a blank chip. When this document says a fuse "connects" something or turns something on, it means the fuse is 0.

Fuses are numbered from 0 in the order they appear in the POF's fuse data (3). A group of fuses, such as a configuration word or an I/O cell, is written as a string of 0s and 1s with its bit 0, the lowest-numbered fuse, first: the unused MAX 7000S macrocell `1111010000011` has bits 0-3 = 1 and bit 4 = 0. Codes (the clock code, the output-enable code, the MAX 7000 / 7000E binary positions) are written the same way, first fuse first.

Macrocells are numbered from 1 (the compilers call them LC1, LC2, ...). Macrocells 1-16 form LAB 0, 17-32 LAB 1, and so on; the compilers name the LABs A, B, C ... Z, AA ... AF. In formulas, n is a macrocell number, L a LAB number from 0, and p a product term from 0 to 4.

Signal names:

| name | signal |
|---|---|
| MCn | output of macrocell n |
| IOn | the pad of macrocell n, read as an input |
| GCLK1, OE1, GCLRn, OE2_GCLK2 | the four dedicated input pins. OE2_GCLK2 is the second output enable and the second global clock (on the MAX 7000, which has one global clock, only an output enable) |

## 2. Devices and layout

<!-- table:devices -->
| device | family | macrocells | LABs | I/O cells | config word | PIA mux | OE lines | I/O cell | global bits | total fuses |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EPM3032A | MAX 3000A | 32 | 2 | 32 | 14 | 4 | 6 x 5 | 6 | 36 | 15074 |
| EPM3064A | MAX 3000A | 64 | 4 | 64 | 14 | 8 | 6 x 9 | 6 | 36 | 30682 |
| EPM3128A | MAX 3000A | 128 | 8 | 96 | 14 | 14 | 6 x 14 | 6 | 36 | 62840 |
| EPM3256A | MAX 3000A | 256 | 16 | 160 | 14 | 25 | 6 x 25 | 6 | 36 | 131770 |
| EPM3512A | MAX 3000A | 512 | 32 | 208 | 14 | 42 | 10 x 42 | 7 | 36 | 282744 |
| EPM7032AE | MAX 7000AE | 32 | 2 | 32 | 14 | 4 | 6 x 5 | 7 | 36 | 15106 |
| EPM7064AE | MAX 7000AE | 64 | 4 | 64 | 14 | 8 | 6 x 9 | 7 | 36 | 30746 |
| EPM7128AE | MAX 7000AE | 128 | 8 | 96 | 14 | 14 | 6 x 14 | 7 | 36 | 62936 |
| EPM7256AE | MAX 7000AE | 256 | 16 | 160 | 14 | 25 | 6 x 25 | 7 | 36 | 131930 |
| EPM7512AE | MAX 7000AE | 512 | 32 | 208 | 14 | 42 | 10 x 42 | 8 | 36 | 282952 |
| EPM7032S | MAX 7000S | 32 | 2 | 32 | 13 | 4 | 6 x 5 | 6 | 27 | 15033 |
| EPM7064S | MAX 7000S | 64 | 4 | 64 | 13 | 8 | 6 x 9 | 6 | 27 | 30609 |
| EPM7128S | MAX 7000S | 128 | 8 | 96 | 13 | 14 | 6 x 14 | 6 | 27 | 62703 |
| EPM7160S | MAX 7000S | 160 | 10 | 100 | 13 | 16 | 6 x 16 | 6 | 27 | 78963 |
| EPM7192S | MAX 7000S | 192 | 12 | 120 | 13 | 19 | 6 x 19 | 6 | 27 | 96045 |
| EPM7256S | MAX 7000S | 256 | 16 | 160 | 13 | 25 | 6 x 25 | 6 | 27 | 131505 |
| EPM7032B | MAX 7000B | 32 | 2 | 32 | 15 | 6 | 6 x 7 | 12 | 46 | 15464 |
| EPM7064B | MAX 7000B | 64 | 4 | 64 | 15 | 10 | 6 x 11 | 12 | 46 | 31440 |
| EPM7128B | MAX 7000B | 128 | 8 | 96 | 15 | 16 | 6 x 16 | 12 | 46 | 64142 |
| EPM7256B | MAX 7000B | 256 | 16 | 160 | 15 | 27 | 6 x 27 | 12 | 46 | 134160 |
| EPM7512B | MAX 7000B | 512 | 32 | 208 | 15 | 44 | 10 x 44 | 13 | 46 | 286838 |
| EPM7128E | MAX 7000E | 128 | 8 | 64 / 80 / 96 | 14 | 5 (code 4) | 6 x 5 | 3 | 3 | 59777 / 59825 / 59873 |
| EPM7160E | MAX 7000E | 160 | 10 | 60 / 80 / 100 | 14 | 5 (code 4) | 6 x 5 | 3 | 3 | 74653 / 74713 / 74773 |
| EPM7192E | MAX 7000E | 192 | 12 | 120 | 14 | 6 (code 5) | 6 x 6 | 3 | 3 | 90159 |
| EPM7256E | MAX 7000E | 256 | 16 | 128 / 160 | 14 | 6 (code 5) | 6 x 6 | 3 | 3 | 120103 / 120199 |
| EPM7032 | MAX 7000 | 32 | 2 | 32 | 12 | 2 (code 2) | OE1 / OE2 pins | 2 | 0 | 14672 |
| EPM7064 | MAX 7000 | 64 | 4 | 32 / 48 / 64 | 12 | 3 (code 3) | OE1 / OE2 pins | 2 | 0 | 29424 / 29456 / 29488 |
| EPM7096 | MAX 7000 | 96 | 6 | 48 / 60 / 72 | 12 | 4 (code 4) | OE1 / OE2 pins | 2 | 0 | 44352 / 44376 / 44400 |
| EPM7128 | MAX 7000 | 128 | 8 | 64 / 80 / 96 | 12 | 4 (code 4) | OE1 / OE2 pins | 2 | 0 | 59136 / 59168 / 59200 |
| EPM7160 | MAX 7000 | 160 | 10 | 60 / 100 | 12 | 4 (code 4) | OE1 / OE2 pins | 2 | 0 | 73880 / 73960 |
| EPM7192 | MAX 7000 | 192 | 12 | 120 | 12 | 5 (code 5) | OE1 / OE2 pins | 2 | 0 | 89184 |
| EPM7256 | MAX 7000 | 256 | 16 | 160 | 12 | 5 (code 5) | OE1 / OE2 pins | 2 | 0 | 118912 |
<!-- /table:devices -->

"Config word", "PIA mux", "I/O cell" and the second number of "OE lines" are widths in fuses; "code" is how many of a mux's fuses hold its position as a binary number (7.4). On the MAX 7000 and MAX 7000E the POF holds an I/O cell only for each pad the package bonds, so the I/O-cell count and the total depend on the package (one figure per package group, smallest first; section 12). The aliases EPM7032V, EPM7128A and EPM7256A are not listed (see the end of this section).

The fuse array has up to six regions, always in this order (the MAX 7000 has neither output-enable lines nor global bits). Their first fuses, called CFG, PIA, OE, IO and G in the formulas:

<!-- table:regions -->
| device | AND array | configuration | PIA | OE lines | I/O cells | global bits | end |
|---|---:|---:|---:|---:|---:|---:|---:|
| EPM3032A | 0 | 14080 | 14528 | 14816 | 14846 | 15038 | 15074 |
| EPM3064A | 0 | 28160 | 29056 | 30208 | 30262 | 30646 | 30682 |
| EPM3128A | 0 | 56320 | 58112 | 62144 | 62228 | 62804 | 62840 |
| EPM3256A | 0 | 112640 | 116224 | 130624 | 130774 | 131734 | 131770 |
| EPM3512A | 0 | 225280 | 232448 | 280832 | 281252 | 282708 | 282744 |
| EPM7032AE | 0 | 14080 | 14528 | 14816 | 14846 | 15070 | 15106 |
| EPM7064AE | 0 | 28160 | 29056 | 30208 | 30262 | 30710 | 30746 |
| EPM7128AE | 0 | 56320 | 58112 | 62144 | 62228 | 62900 | 62936 |
| EPM7256AE | 0 | 112640 | 116224 | 130624 | 130774 | 131894 | 131930 |
| EPM7512AE | 0 | 225280 | 232448 | 280832 | 281252 | 282916 | 282952 |
| EPM7032S | 0 | 14080 | 14496 | 14784 | 14814 | 15006 | 15033 |
| EPM7064S | 0 | 28160 | 28992 | 30144 | 30198 | 30582 | 30609 |
| EPM7128S | 0 | 56320 | 57984 | 62016 | 62100 | 62676 | 62703 |
| EPM7160S | 0 | 70400 | 72480 | 78240 | 78336 | 78936 | 78963 |
| EPM7192S | 0 | 84480 | 86976 | 95184 | 95298 | 96018 | 96045 |
| EPM7256S | 0 | 112640 | 115968 | 130368 | 130518 | 131478 | 131505 |
| EPM7032B | 0 | 14080 | 14560 | 14992 | 15034 | 15418 | 15464 |
| EPM7064B | 0 | 28160 | 29120 | 30560 | 30626 | 31394 | 31440 |
| EPM7128B | 0 | 56320 | 58240 | 62848 | 62944 | 64096 | 64142 |
| EPM7256B | 0 | 112640 | 116480 | 132032 | 132194 | 134114 | 134160 |
| EPM7512B | 0 | 225280 | 232960 | 283648 | 284088 | 286792 | 286838 |
| EPM7128E | 0 | 56320 | 58112 | 59552 | 59582 | 59774 / 59822 / 59870 | 59777 / 59825 / 59873 |
| EPM7160E | 0 | 70400 | 72640 | 74440 | 74470 | 74650 / 74710 / 74770 | 74653 / 74713 / 74773 |
| EPM7192E | 0 | 84480 | 87168 | 89760 | 89796 | 90156 | 90159 |
| EPM7256E | 0 | 112640 | 116224 | 119680 | 119716 | 120100 / 120196 | 120103 / 120199 |
| EPM7032 | 0 | 14080 | 14464 | - | 14608 | - | 14672 |
| EPM7064 | 0 | 28160 | 28928 | - | 29360 | - | 29424 / 29456 / 29488 |
| EPM7096 | 0 | 42240 | 43392 | - | 44256 | - | 44352 / 44376 / 44400 |
| EPM7128 | 0 | 56320 | 57856 | - | 59008 | - | 59136 / 59168 / 59200 |
| EPM7160 | 0 | 70400 | 72320 | - | 73760 | - | 73880 / 73960 |
| EPM7192 | 0 | 84480 | 86784 | - | 88944 | - | 89184 |
| EPM7256 | 0 | 112640 | 115712 | - | 118592 | - | 118912 |
<!-- /table:regions -->

| region | fuse index | |
|---|---|---|
| AND array | `((n-1)*5 + p)*88 + c` | c = column 0-87 |
| macrocell configuration | `CFG + (n-1)*Wc + b` | Wc = config word width |
| PIA | `PIA + (L*36 + m)*Wp + b` | m = mux 0-35, Wp = PIA mux width; on the MAX 7000 / 7000E the first code fuses are the position in binary (7.4) |
| output-enable lines | `OE + l*Wo + b` | l = line, Wo = OE line width; binary-coded on the MAX 7000E (8) |
| I/O cells | `IO + i*Wi + b` | i = the macrocell's position in the I/O-cell order (9.1), Wi = I/O cell width |
| global bits | `G + b` | |

What depends on the family:

| | MAX 3000A | MAX 7000AE | MAX 7000S | MAX 7000B | MAX 7000E | MAX 7000 |
|---|---|---|---|---|---|---|
| configuration word | 14 bits | 14 | 13 | 15 | 14 | 12 |
| turbo bit (6.1, bit 11) | 0 = turbo | 0 = turbo | 0 = turbo | 0 = turbo | 1 = turbo | 1 = turbo |
| global clocks (6.4) | 2 | 2 | 2 | 2 | 2 | 1 (no bit 12) |
| register power-up level (6.4) | bit 13, always 1 (6.4) | bit 13 | none | bit 13 | none | none |
| fast-input register (6.6) | none | I/O cell bit 1 | I/O cell bit 4 | configuration bit 14 | configuration bit 13 | none |
| PIA mux (7) | one-hot | one-hot | one-hot | one-hot, 2 fuses wider | binary, 1 fuse more | binary |
| output enables (8) | 6 lines (10 on the 512) | 6 lines (10) | 6 lines | 6 lines (10), 2 fuses wider | 6 lines, binary | the OE1 and OE2 pins only |
| I/O cell (9) | 6 bits (7 on the EPM3512A) | 7 (8 on the EPM7512AE) | 6 | 12 (13 on the EPM7512B) | 3 | 2 |
| I/O cells in the POF | every pad of the die | every pad | every pad | every pad | bonded pads only | bonded pads only |
| slew rate, open drain | I/O cell bits | I/O cell bits | I/O cell bits | I/O cell bits | slew = turbo bit; no open drain | none |
| pad driven to ground | yes | yes | no | yes | no | no |
| bus hold, weak pull-up | no fuse | no fuse | no fuse | I/O cell bits | no fuse | no fuse |
| input-standard code (10) | none | none | none | 2 fuses at each place a pin enters the array | none | none |
| global bits (11) | 36 | 36 | 27 | 46 | 3 | 0 |
| JTAG (13) | yes, 32-bit user code | yes, 32 | yes, 16 | yes, 32 | no | no |
| compiler | Quartus II, MAX+PLUS II | both | both | both | MAX+PLUS II | MAX+PLUS II |

What depends on the size (the rows give the one-hot families' PIA and output-enable structure; the MAX 7000 and 7000E store the same tables' positions as binary codes, 7.4 and 8, and their I/O cells depend on the package):

<!-- table:sizes -->
| macrocells | LABs | I/O cells | PIA levels | direct positions | link position | LAB pairs | OE lines | OE selects | OE polarity |
|---:|---:|---:|---|---|---|---|---|---|---|
| 32 | 2 | 32 | one | 0-3 | - | - | 6 | 0-3 | 4 |
| 64 | 4 | 64 | one | 0-7 | - | - | 6 | 0-7 | 8 |
| 96 | 6 | 48 / 60 / 72 | one | 0-9 | - | - | - | - | - |
| 128 | 8 | 96 | two | 0-12 | 13 | L and 7-L | 6 | 0-12 | 13 |
| 160 | 10 | 100 | two | 0-14 | 15 | L and 9-L | 6 | 0-14 | 15 |
| 192 | 12 | 120 | two | 0-17 | 18 | L and 11-L | 6 | 0-17 | 18 |
| 256 | 16 | 160 | two | 0-23 | 24 | 0-12, 1-13, 2-14, 3-15, 4-8, 5-9, 6-10, 7-11 | 6 | 0-23 | 24 |
| 512 | 32 | 208 | two | 0-40 | 41 | L and 31-L | 10 | 0-40 | 41 |
<!-- /table:sizes -->

On the MAX 3000A, 7000AE, 7000S and 7000B the layout is the same in every package; a package only decides which pads are bonded to pins and, on some devices, which pads serve as the JTAG and VREF pins (section 12). On the MAX 7000 and MAX 7000E it also decides how many I/O cells the POF has.

**Aliases.** The EPM7032V (3.3 V) is an EPM7032, and the EPM7128A and EPM7256A (MAX 7000A) are an EPM7128S and an EPM7256S, as far as the fuses go: for the same design and pins MAX+PLUS II writes identical fuse data (only the part name in the POF differs), and it uses the same device databases for them. Their pinouts are in section 12, and the EPM7128A's and EPM7256A's JTAG data in section 13.

## 3. The POF file

A POF starts with `"POF\0"`, a u32 version (0x10000) and a u32 packet count. Then come the packets, each a u16 tag, a u32 length and the data. All integers are little-endian. Quartus and MAX+PLUS II write packets 1, 2, 3, 5, 0x11, and 8, in that order; the strings in packets 1-3 end with a NUL byte.

| tag | contents |
|---|---|
| 1 | name of the program that wrote the file, e.g. `Quartus II 32-bit Programmer Version 13.0.1 Build 232 ...` |
| 2 | the part, e.g. `EPM7128STC100-10`. A POF read back from a chip names only the device, e.g. `EPM3064A` |
| 3 | title: `Untitled` (Quartus) or `Untitled\n` (MAX+PLUS II) |
| 5 | u16 flags. Bit 0 is the security bit: if it is set, the chip can't be read back. It isn't one of the fuses |
| 0x11 | the fuses: a 12-byte header (4 zero bytes; a u16 that Quartus writes as 0 and MAX+PLUS II as the fuse count's upper 16 bits; a u32 fuse count; a u16 = 1), then the fuse bits. Fuse i is bit i mod 8 of byte 12 + i div 8 of the packet, counting bit 0 as the least significant. The packet is 12 + ceil(count/8) bytes long |
| 8 | checksum: CRC-16/X-25 (polynomial 0x1021 reflected, initial value 0xFFFF, final XOR 0xFFFF) of every byte in the file before the checksum itself. Altera's tools reject a file with a bad checksum |

**Which device.** The fuse count alone identifies the device: every device, and on the MAX 7000 and 7000E every package group, has a different count ("total fuses" in section 2). The part name in packet 2 also gives the package: it is the device name, the package code and the speed grade, so `EPM7064STC44-5` is an EPM7064S in the TC44 package (section 12 lists every package code). An alias (EPM7032V, EPM7128A, EPM7256A) has its base device's fuse count; only the part name tells it apart, and only its pinout differs.

## 4. Decoding a fuse number

### 4.1 Formulas

For fuse i of a device, with the region starts of section 2 (CFG, PIA, OE, IO and G are the first fuses of the configuration, PIA, output-enable, I/O-cell and global-bit regions) and its field widths (Wc, Wp, Wo, Wi):

| range | split i into | meaning |
|---|---|---|
| i < CFG | t = i div 88, c = i mod 88, n = t div 5 + 1, p = t mod 5, L = (n-1) div 16 | input c of PTp of macrocell n (section 5). For c < 72 the input is PIA signal c div 2 of LAB L, true if c is even and inverted if odd. For c >= 72 it is the shared expander of macrocell 16*L + (c-72) + 1 |
| i < PIA | n = (i-CFG) div Wc + 1, b = (i-CFG) mod Wc | configuration bit b of macrocell n (section 6) |
| i < OE | j = (i-PIA) div Wp, L = j div 36, m = j mod 36, b = (i-PIA) mod Wp | position b of PIA mux m of LAB L (section 7); on the MAX 7000 / 7000E bit b of the mux's binary code (7.4) |
| i < IO | l = (i-OE) div Wo, b = (i-OE) mod Wo | position b of output-enable line l (section 8) |
| i < G | k = (i-IO) div Wi, b = (i-IO) mod Wi | bit b of the k-th I/O cell in the I/O-cell order (section 9) |
| otherwise | b = i - G | global bit b (section 11) |

`tools/pofdump.py file.pof` prints every fuse grouped this way, next to its meaning.

### 4.2 Example: one macrocell

Macrocell 21 of `examples/EPM7064STC44-5/top.pof`, which the example design uses for bit 2 of its counter, on pin 12. The POF has 30609 fuses, so it is an EPM7064S (section 2): CFG = 28160, PIA = 28992, OE = 30144, IO = 30198, G = 30582, Wc = 13, Wp = 8, Wi = 6. Macrocell 21 is in LAB 1.

1. **Configuration word** (6.1), fuses 28420-28432: `1011001010001`. Bits 1 and 4 are 0, so PT1 and PT4 go into the OR gate. Bit 2 = 1 makes PT2 the asynchronous clear. Bit 5 = 0 selects a global clock, and with it bit 3 = 1 makes PT3 the clock enable. Bit 6 = 1: the GCLRn pin clears the register. Bit 8 = 1: a T flip-flop. Bits 9 and 10 = 0: no inversion, and the output is the register's. Bit 11 = 0: turbo. Bit 12 = 1: global clock line A. Bit 0 = 1 sends PT0 to the shared expander.
2. **Clock** (11.2): global bits 0-2 are `001`, so line A is GCLK1, which is pin 37 of the TQFP-44 (section 12).
3. **Product terms** (5.1). PT1 (fuses 8888-8975) has columns 26 and 34 programmed: PIA signals 13 and 17, both true. PT3 has column 18: PIA signal 9, true. PT2 and PT4 have all 88 fuses programmed, so they are constant 0: no clear, and nothing added to the OR gate (5.2). PT0 has none programmed (constant 1); nothing reads that expander, which is how an unused PT0 is parked (6.2).
4. **PIA** (7). Of LAB 1's muxes, mux 13 (fuses 29384-29391) has position 2 programmed, mux 17 position 1 and mux 9 position 3. The 64-macrocell table in [`TABLES.md`](TABLES.md) gives MC17, MC20 and IO64.
5. **I/O cell** (9). The EPM7064S has an I/O cell for every macrocell, in macrocell order, so macrocell 21's is cell 20, fuses 30318-30323: `111011`. That is the output word of 9.4: output enable `111` (always on), fast slew rate, no fast input, not open drain.
6. **Pins**: [`PINS.md`](PINS.md) puts macrocell 21's pad on pin 12 and macrocell 64's (IO64) on pin 35 of the EPM7064STC44.

Together: a T flip-flop clocked by pin 37, with T = MC17 AND MC20, loading only while pin 35 is high, cleared by the GCLRn pin, and driving pin 12. In the example design that is `cnt[2]`: it toggles when `cnt[0]` (MC17) and `cnt[1]` (MC20) are both 1, while `en` (pin 35) is high. `tools/decode.py` prints the same macrocell as `MC21 [pin 12 out] TFF clk=pin37 ena=(pin35) gclr: T = (mc17 & mc20)`.

## 5. AND array

### 5.1 Rows and columns

Each product term is a row of 88 fuses. PTp of macrocell n is row t = (n-1)*5 + p, fuses 88*t to 88*t + 87. Each column is one input of the AND gate, and a programmed fuse connects it.

| column c | input |
|---|---|
| 2k (k = 0-35) | PIA signal k of the macrocell's LAB, the output of its mux k (section 7) |
| 2k+1 | PIA signal k, inverted |
| 72+k (k = 0-15) | the shared expander of the k-th macrocell of the same LAB (macrocell 16*L + k + 1): the inverse of that macrocell's PT0. There is no inverted expander column |

### 5.2 Constant rows

A row with no fuse programmed is the AND of nothing, which is 1. A row with both columns of some PIA signal programmed contains x AND NOT x and is 0, whatever the signal is. Quartus switches a row off by programming all 88 fuses (Quartus 3.0 programmed only columns 0 and 1). It parks product terms a macrocell doesn't need as constant rows; which constant depends on where the term is steered (6.2).

### 5.3 Shared expanders

Every macrocell's PT0 is available to the rest of its LAB, inverted, on expander column 72 + (n-1) mod 16. Any product term of the LAB can use it except that macrocell's own PT0. A macrocell whose PT0 serves as an expander has configuration bit 0 = 1, which keeps PT0 out of its own OR gate. Because the expander is inverted, it gives OR functions: if PT0 is NOT a AND NOT b, every term that uses the expander gets a OR b.

The fuse that would connect a macrocell's PT0 to its own expander column is programmed only as part of switching the whole PT0 row off, which Quartus does almost only in a lender whose PT0 is lent but unused (6.5). Quartus uses shared expanders with its default settings, more of them with `AUTO_PARALLEL_EXPANDERS OFF`, and chooses their locations itself (it ignores `SEXPn` location assignments).

## 6. Macrocell configuration

### 6.1 Summary

| bit | meaning |
|---:|---|
| 0-4 | where PT0-PT4 go: 0 = into the OR gate, 1 = to the term's other job (6.2) |
| 5 | clock: 0 = a global clock line (chosen by bit 12), 1 = PT3 |
| 6 | 1 = the GCLRn pin can clear the register |
| 7 | 1 = the macrocell is a lender: its OR output goes to macrocell n+1 (6.5) |
| 8 | 0 = D flip-flop, 1 = T flip-flop |
| 9 | 1 = invert or XOR after the OR gate (6.3) |
| 10 | 0 = registered output, 1 = combinational output |
| 11 | 0 = turbo, 1 = low power (timing only). The other way round on the MAX 7000 and 7000E: 1 = turbo. On the 7000E low power also gives the macrocell's pad slow slew (the data sheet: "when the Turbo Bit is turned off, the slew rate is set for low noise performance") |
| 12 | global clock line when bit 5 = 0: 1 = line A, 0 = line B. Absent on the MAX 7000, which has one global clock (GCLK1) |
| 13 | MAX 7000AE, 7000B: register power-up level, 1 = low, 0 = high (6.4). MAX 3000A: always 1; on one tested chip, 0 made the register power up high, but none of Altera's tools set it. MAX 7000E: 0 = the register takes its data from its own pad (fast input, 6.6). Absent on the MAX 7000S and MAX 7000 |
| 14 | MAX 7000B only: 0 = the register takes its data from its own pad (fast input, 6.6). Also 0 on combinational output cells |

### 6.2 Product-term steering

Bits 0-4 each send a product term one of two ways: into the OR gate, or to a job specific to that term. No setting disconnects a term. When Quartus doesn't need a term, it sets the row to whichever constant is harmless where the term goes:

| term | other job (bit = 1) | an unused term is parked as |
|---|---|---|
| PT0 | shared expander (5.3) | erased (1) on the expander, where nothing reads it. A lender that lends PT0 but doesn't need it switches it off (0) in the OR gate instead |
| PT1 | second input of the XOR gate (6.3), or the own data of a lender (6.5) | 0 in the OR gate, or erased on the XOR input with bit 9 = 0, where the XOR ignores it |
| PT2 | asynchronous clear | 0 on the clear |
| PT3 | clock enable if bit 5 = 0, clock if bit 5 = 1 | erased on the clock enable, so the register is always enabled |
| PT4 | asynchronous preset | 0 in the OR gate (never on the preset) |

So a steering bit of 0 doesn't by itself mean a term is in use; the row has to be read too. The order in which Quartus fills the rows has no meaning.

### 6.3 OR, invert and XOR

The OR gate adds up every product term whose steering bit is 0, plus the output of a lender in macrocell n-1 if there is one. The result goes through an XOR stage:

| bit 7 | bit 9 | bit 1 | bit 0 | data |
|---|---|---|---|---|
| 0 | 0 | - | - | OR |
| 0 | 1 | 0 | - | NOT OR |
| 0 | 1 | 1 | - | OR XOR PT1 |
| 1 | 0 | 1 | - | PT1 |
| 1 | 1 | 1 | 0 | NOT PT1 |
| 1 | 1 | 1 | 1 | PT1 XOR PT0 |
| 1 | 0 | 0 | - | 1 (PT1 is lent as well) |
| 1 | 1 | 0 | - | unknown (14.2) |

The data is the macrocell's output if bit 10 = 1, and the register's input if bit 10 = 0.

### 6.4 The register

Bit 8 picks a D flip-flop, which loads the data on each clock, or a T flip-flop, which toggles when the data is 1. Registers clock on the rising edge. The clock comes from bits 5 and 12; section 11.2 says what the two global clock lines carry.

| bit 5 | bit 12 | clock |
|---|---|---|
| 0 | 1 | global clock line A |
| 0 | 0 | global clock line B |
| 1 | 0 | PT3 |
| 1 | 1 | PT3 as well. Quartus writes this only where nothing uses the register: in combinational macrocells, unused macrocells and pure lenders |

The MAX 7000 has no bit 12 and one global clock line, GCLK1, never inverted; a register clocked on the inverted pin gets a PT3 clock.

With a global clock (bit 5 = 0), bit 3 = 1 makes PT3 a clock enable: the register loads only on edges where PT3 is 1. With bit 3 = 0, PT3 is an ordinary OR term. With a PT3 clock Quartus writes bit 3 = 1, except in lenders using clock bits 1,1, where PT3 is lent (bit 3 = 0) and formally also clocks the lender's own register, which nothing reads.

The asynchronous controls act regardless of the clock:

| control | active when | effect |
|---|---|---|
| clear | bit 2 = 1 and PT2 = 1, or bit 6 = 1 and GCLRn is low | register goes to 0 |
| preset | bit 4 = 1 and PT4 = 1 | register goes to 1 |

When clear and preset are both active, **clear wins**. Quartus relies on this: a preset of `!a0 & !a1` next to a clear of `a0` is fitted as a preset of just `!a1`. If a design needs the preset to win, Quartus adds the condition to the clear term instead (PT2 = `a0 & !a1`), and against the global clear it moves GCLRn into PT2 rather than using bit 6. Neither compiler turns on both kinds of clear in one macrocell (14.2).

Power-up: a register starts at 0 if bit 13 = 1 and at 1 if bit 13 = 0. On the MAX 7000AE and 7000B, Quartus clears bit 13 for `POWER_UP_LEVEL HIGH`. On the MAX 7000AE it also does so for `power_up = "high"` on a primitive, for an initial value of 1 (Quartus II 13.0sp1; 4.2 ignores initial values), and on its own when it moves an inverter back through a register (NOT-gate push-back); presumably the 7000B does the same. On the MAX 3000A neither Quartus nor MAX+PLUS II supports power-up high: they never clear the bit, so every register powers up low (14.3). The bit seemed to work correctly on a real MAX 3000A with limited testing; it's unknown why Altera doesn't officially support it. The MAX 7000S, MAX 7000 and MAX 7000E have no power-up bit, and their registers power up low (on the MAX 7000 and 7000E this is inferred, 14.4).

### 6.5 Parallel expanders (lenders)

When bit 7 is set the macrocell is a lender: its OR output (the terms steered into its OR gate, plus whatever it borrows itself) goes to the OR gate of macrocell n+1 instead of its own XOR stage. That gives the next macrocell up to five more terms. Lenders can chain, n-3 to n-2 to n-1 to n, for up to 20 terms in one macrocell, but no more than three deep. A chain can't cross into the next LAB: the last macrocell of a LAB (16, 32, ...) can't lend, and Quartus refuses to try. Within a LAB any macrocell can lend to the next, including 8 to 9.

A lender's own data comes from PT1 instead of its OR gate, optionally inverted or XORed with PT0 through bit 9 (the table in 6.3). That way a macrocell can lend four terms and still have a one-term register or output of its own, with the usual controls. If bit 1 = 0, PT1 is lent too and the lender's own data is the constant 1. Pure lenders, whose own output isn't used, usually lend PT1. Quartus lends PT1 only when the lender's output is unused, or for a fast-input register (which takes its data from the pad); it builds a registered D flip-flop with constant-1 data only with fast input.

Quartus leaves a pure lender registered (bit 10 = 0) with clock bits 1,1. MAX+PLUS II makes it combinational (bit 10 = 1) with bits 9, 1 = 0, 1: its unused output is PT1 (row `1 0 1` of the table in 6.3). On every family but the MAX 7000E it occasionally lends PT1 too with bit 9 = 1, the unknown row `1 1 0` (bit 0 = 1 when PT0 is the shared expander), always in pure lenders whose output nothing reads (14.2). Both compilers also lend from a macrocell that keeps a real register of its own (own data = PT1).

The same constant 1 with a T flip-flop gives a register that toggles on every clock. Quartus builds that in any macrocell, which is why bit 7 can be set in the last macrocell of a LAB even though it can't lend.

In Quartus's post-fit netlist a lender is a `max_mcell` with `pexp_mode = "on"`; its `pterm5` is PT1, its `pxor` is PT0, and its `operation_mode` is `"vcc"` when the own data is the constant 1.

### 6.6 Fast input

On the MAX 7000AE, 7000S, 7000B and 7000E a register can take its data straight from its own pad instead of from the logic of 6.3. The clock, enable, clears, preset and power-up level work as usual, also in a lender. The select is in the I/O cell on the MAX 7000AE (bit 1 = 0) and 7000S (bit 4 = 0), in configuration bit 14 on the MAX 7000B (0 on a registered macrocell) and in configuration bit 13 on the MAX 7000E. The MAX 3000A has no fast input: Quartus ignores `FAST_INPUT_REGISTER` there and refuses a primitive that uses the fast-input port. Neither has the MAX 7000.

Quartus uses fast input only for a plain `q <= pin`. With an enable, an inversion or a T flip-flop it ignores `FAST_INPUT_REGISTER` with a warning, and also when the register drives an output pin (seen on the MAX 7000B) or the pad is bidirectional. From HDL it always writes bit 9 = 0 with fast input. On the MAX 7000B, I/O cell bit 6 (bit 7 on the EPM7512B) chooses the fast-input path's delay (9.2).

### 6.7 Common configuration words

| family | unused macrocell | D register on clock line A, data in PT1 and PT4 |
|---|---|---|
| MAX 3000A, 7000AE | `11110100000111` | `10110000000011` |
| MAX 7000S | `1111010000011` | `1011000000001` |
| MAX 7000B | `111101000001111` | `101100000000111` |
| MAX 7000E | `11110100000011` | `10110000000111` |
| MAX 7000 | `111101000000` | `101100000001` |

These are the words Quartus writes (MAX+PLUS II on the MAX 7000 and 7000E). In an unused macrocell PT1-PT4 are erased, which leaves the register permanently cleared, so its output is 0. A macrocell that only provides a shared expander has the same word. Quartus sets bit 11 in unused macrocells (low power); MAX+PLUS II clears it on every family, which means turbo on the MAX 3000A, 7000AE, 7000S and 7000B and low power on the MAX 7000 and 7000E. A pure lender lending PT1 and PT4 is `10110101000011` (MAX 3000A / 7000AE).

A pin reserved "as output driving ground" through an unused macrocell is pulled low by that permanently cleared register, not by the I/O cell's ground bit.

## 7. PIA

The PIA brings signals into each LAB. Its sources are every macrocell output (MCn), every pad that has an I/O cell (IOn) and the four dedicated inputs. Each LAB takes in at most 36 of them, one through each of its 36 muxes; the output of mux m is PIA signal m, which appears in the LAB's AND array on columns 2m (true) and 2m+1 (inverted).

Fuse `PIA + (L*36 + m)*Wp + b`, when programmed, makes mux m of LAB L select what is at position b. At most one selecting position of a mux is programmed. Quartus leaves the muxes a LAB doesn't use with nothing selected; MAX+PLUS II parks every mux it doesn't use, in used and unused LABs alike, on one of its table positions, so a MAX+PLUS II file can have selections that nothing reads. Some table positions appear only in MAX+PLUS II files (on the EPM7160S and EPM7192S, mux 8 position 0 among them). All LABs of a device are wired the same way, and so are all devices of one size: the tables in [`TABLES.md`](TABLES.md) (and `tools/pia_<size>.json`, keyed `"m.b"`) hold for every LAB of every device of that size.

### 7.1 One-level PIA: 32, 64 and 96 macrocells

Every position of a mux is a direct selection. Every source is wired to exactly two positions (in two different muxes), so a LAB can bring in a given source through one of two muxes. The 32-macrocell parts have 68 sources and 4 positions per mux (136 of the 144 positions are wired); the 64-macrocell parts have 132 sources and 8 positions (264 of 288); the EPM7096 (MAX 7000) has 172 sources and a 4-bit code whose positions 0-9 are wired (344 of 360; codes 10-15 select nothing). The remaining positions are connected to nothing any tool uses (14.1).

On the 64-macrocell parts the muxes fall into four groups of nine (0-8, 9-17, 18-26, 27-35), and a source's two positions are always in the same group, so signals of one group compete for the same nine muxes. When a LAB needs more of them than it can get, Quartus passes one through another macrocell, or the design doesn't fit.

### 7.2 Two-level PIA: 128 macrocells and up

On the MAX 3000A, 7000AE, 7000S and 7000B the LABs form pairs (section 2, "LAB pairs"). Each mux has direct positions, which work as above, and one link position (the MAX 7000 and 7000E don't use it, 7.4):

- A mux's direct selection drives its own LAB's column and also a line to one mux of the partner LAB.
- Programming the link position makes the column take the partner mux's direct selection instead of its own. In an upper LAB (index at least half the LAB count), mux m takes the selection of mux T(m) of its partner; in a lower LAB, mux m takes the selection of the upper mux u with T(u) = m. T is the same 36-entry table on every two-level device ([`TABLES.md`](TABLES.md), `tools/pia_link.json`).
- Both directions can be in use at once: a mux with a direct selection and the link programmed sends its selection across and takes the partner's.

Every source is again wired to exactly two direct positions. Quartus routes a signal into a lower LAB directly, and into an upper LAB through the partner's mux and the link whenever it can; the upper LABs' own direct positions are used when the pair's muxes are busy. A lone source routed into a pair is given its lower-numbered mux in the partner LAB.

### 7.3 The extra positions of the MAX 7000B

A MAX 7000B mux has two more fuses than the size's width, at the end (positions 4-5 on the EPM7032B, 8-9 on the EPM7064B, 14-15 on the EPM7128B, 25-26 on the EPM7256B, 42-43 on the EPM7512B). They select nothing: they hold the input-standard code of the pin the mux selects (section 10).

### 7.4 Binary-coded muxes: MAX 7000 and MAX 7000E

On the MAX 7000 and MAX 7000E a mux stores its position as a binary number instead of one programmed fuse: the first code fuses of the mux, read as bits with the first fuse most significant (0 = programmed, as everywhere), are the position. The positions are those of the size's table in [`TABLES.md`](TABLES.md), which these parts share with the other families (the EPM7096 has a table of its own). Only direct positions occur: MAX+PLUS II never wrote a link position, so on the larger parts these muxes work as one-level muxes over the same direct table.

| | code fuses | mux width |
|---|---|---|
| EPM7032 | 2 | 2 |
| EPM7064 | 3 | 3 |
| EPM7096, EPM7128, EPM7160 | 4 | 4 |
| EPM7192, EPM7256 | 5 | 5 |
| EPM7128E, EPM7160E | 4 | 5 |
| EPM7192E, EPM7256E | 5 | 6 |

The last fuse of a MAX 7000E mux is erased in every design MAX+PLUS II writes (14.1). There is no code that means "nothing selected": the all-erased code is position 3, 7, 15 or 31, which has a source on 28 of the 36 muxes of the 32-macrocell parts, on 12 of the 64-macrocell parts', and on none from 96 macrocells up (past the wired positions, or the link position). Codes whose position has no source exist on every size (14.1), but MAX+PLUS II never writes them; it leaves the muxes a LAB doesn't use on positions that have a source.

Every position of the tables that has a source was seen in a MAX+PLUS II routing on every one of these devices, the EPM7096's own table included, and agrees with the table. MAX+PLUS II normally takes a source's first position; the others were reached with designs whose sources leave the fitter only one way to route them. The MAX 7000E output-enable tables (8) were checked the same way, every position on all four devices.

## 8. Output-enable lines

The output-enable lines are shared by the whole chip: six on every device except the 512-macrocell parts, which have ten, and the MAX 7000, which has none (end of this section). A pad's I/O cell picks one of them (9.3). Each line is Wo fuses at `OE + l*Wo + b`: select positions first, one of which is programmed, then the polarity fuse (1 = the line is inverted). On the MAX 7000B two more fuses follow the polarity: the input-standard code of the source pin (section 10). The positions are in section 2 ("OE selects", "OE polarity") and the sources in [`TABLES.md`](TABLES.md) (`tools/oe_<size>.json`, keyed `"l.b"`).

The OE1 pin reaches only line 0, and the OE2_GCLK2 pin only line 2 on the 64-macrocell parts and line 1 on the others. On the 64-, 128- and 160-macrocell parts a few sources have positions on two lines (Quartus uses either on the 64-macrocell parts). If an output enable comes from a signal that isn't in the table, or its positions are taken, Quartus copies it through a macrocell that is ("Macrocell buffer inserted after node ..."). On the 512-macrocell parts many sources have no OE slot (80 of the 208 pads and 238 of the 512 macrocells), and the four JTAG pads are PIA and OE sources only with JTAG disabled (their positions were found in JTAG-off designs; with JTAG on the pads are the JTAG port). The JTAG macrocells are sources either way: with JTAG on, Quartus uses them as buried logic and reads them through the PIA. An unused line is written with every fuse erased (no source selected).

On the MAX 7000E a line holds its position as a binary number in its first 4 (128 and 160 macrocells) or 5 (192 and 256) fuses, first fuse most significant, followed by the polarity fuse; the positions are those of the size's table in [`TABLES.md`](TABLES.md). An all-erased code selects nothing (an unused line). Macrocells, pads and the OE1 and OE2_GCLK2 pins reach the lines as on the MAX 7000S; MAX+PLUS II routes a pad straight to a line only with `AUTO_GLOBAL_OE = OFF`.

The MAX 7000 has no output-enable lines. Its I/O cells choose between the OE1 and OE2_GCLK2 pins directly (9.2), both active low: the output is enabled while the pin is low. Nothing else can drive an output enable; MAX+PLUS II builds an active-high or logic enable by driving a spare output pin that the board must connect to an OE pin.

## 9. I/O cells

### 9.1 Which macrocells have one

On the MAX 7000 and MAX 7000E the POF only has an I/O cell for each pad the package bonds to pins. They are stored in macrocell order: the cell of a bonded pad is at its position among the package's bonded macrocells ([`PINS.md`](PINS.md)). Which macrocells have pads, and so the length of the POF, depends on the package. The rest of this section is about the other families.

On the 32- and 64-macrocell parts every macrocell has an I/O cell, in macrocell order. On the larger parts only some macrocells do (12 per LAB on the 128-macrocell parts, 10 on the 160-, 192- and 256-macrocell parts, 6 or 7 on the 512-macrocell parts), and the cells are stored in a fixed order: `io_cells` in `tools/layout.json` lists the macrocell of each cell in storage order, and [`PINS.md`](PINS.md) gives each macrocell's position. A macrocell without an I/O cell is buried: it has no pad on any package, and IOn doesn't exist for it.

An I/O cell exists whether or not its pad is bonded in the package. A bonded pad can always be read through the PIA as IOn, whatever its I/O cell is set to; what an unbonded pad reads is unknown (14.2).

### 9.2 Fields

MAX 3000A (EPM3512A: plus bit 6) and MAX 7000AE (EPM7512AE: plus bit 7):

| MAX 3000A bit | MAX 7000AE bit | meaning |
|---:|---:|---|
| 0 | 0 | 1 = slow slew rate, 0 = fast (timing only) |
| - | 1 | 0 = fast input: the macrocell's register takes its data from this pad (6.6) |
| 1 | 2 | 0 = open drain (the pad only pulls low, and floats when the output is 1) |
| 2 | 3 | 1 = pad driven by the macrocell, 0 = pad driven to ground |
| 3-5 | 4-6 | output enable (9.3) |
| 6 (EPM3512A) | 7 (EPM7512AE) | output-enable extension (9.3) |

MAX 7000S:

| bit | meaning |
|---:|---|
| 0-2 | output enable: the code of 9.3 stored with its bits reversed (bit 2 holds the code's first bit) |
| 3 | 1 = slow slew rate |
| 4 | 0 = fast input (6.6) |
| 5 | 0 = open drain |

The MAX 7000S has no "driven to ground" bit: an unused pad is driven by its unused macrocell (constant 0).

MAX 7000E: three bits, the MAX 7000S's bits 0-2 (output enable, the code of 9.3 with its bits reversed). Slew rate follows the macrocell's turbo bit (6.1), fast input is configuration bit 13, and there is no open drain.

MAX 7000: two bits.

| bits 0-1 | output driver |
|---|---|
| `11` | always on |
| `00` | off (the pad is an input) |
| `10` | enabled while the OE1 pin is low |
| `01` | enabled while the OE2_GCLK2 pin is low |

MAX 7000B (EPM7512B: the bits from 6 up move one place, and bit 6 is the output-enable extension):

| bit | EPM7512B | meaning |
|---:|---:|---|
| 0 | 0 | 1 = slow slew rate |
| 1 | 1 | 0 = open drain. GTL+ inputs and outputs have it programmed too |
| 2 | 2 | 1 = pad driven by the macrocell, 0 = driven to ground |
| 3-5 | 3-5 | output enable (9.3) |
| - | 6 | output-enable extension (9.3) |
| 6 | 7 | 0 = the fast-input path's delay is bypassed: fastest setup instead of zero hold time (`DECREASE_INPUT_DELAY_TO_INPUT_REGISTER ON`, only on a pad whose register uses fast input) |
| 7 | 8 | 0 = bus hold |
| 8 | 9 | 0 = weak pull-up |
| 9-10 | 10-11 | the pad's input-standard code (section 10) |
| 11 | 12 | 0 on every pad used only as an input (the JTAG inputs included); 1 on outputs, bidirectional pins and unused pads |

PCI clamping and drive strength have no fuses on any family. I/O standards have none either, except on MAX 7000B inputs (section 10, plus the open-drain bit for GTL+); bus hold and pull-up have fuses only on the MAX 7000B.

### 9.3 Output-enable code

| code (first bit first) | output driver |
|---|---|
| `111` | always on |
| `100` | off (the pad is an input) |
| `101`, `110`, `000`, `001`, `010`, `011` | OE line 0, 1, 2, 3, 4, 5 |

On the 512-macrocell parts, with ten lines, the extension bit = 1 moves codes `000`, `001`, `010` and `011` to lines 6, 7, 8 and 9. MAX+PLUS II also sets the extension bit on cells with code `111`, which changes nothing.

### 9.4 Typical words

As Quartus writes them (MAX+PLUS II for the MAX 7000E and MAX 7000). "Unused" is the default for an unused pad (driven to ground, where the family can), also used for the cells of pads that aren't bonded (the MAX 7000 and 7000E have no cells for those, 9.1):

| cell | output | input | output on OE line 0 | unused | unused, tri-stated |
|---|---|---|---|---|---|
| MAX 3000A, 6 bits | `011111` | `011100` | `011101` | `110111` | `111100` |
| EPM3512A, 7 bits | `0111110` | `0111000` | `0111010` | `1101110` | `1111000` |
| MAX 7000AE, 7 bits | `0111111` | `0111100` | `0111101` | `1110111` | `1111100` |
| EPM7512AE, 8 bits | `01111110` | `01111000` | `01111010` | `11101110` | `11111000` |
| MAX 7000S, 6 bits | `111011` | `001011` | `101011` | `111111` | `001111` |
| MAX 7000B, 12 bits | `011111111111` | `011100111110` | `011101111111` | `110111111111` | `111100111111` |
| EPM7512B, 13 bits | `0111110111111` | `0111000111110` | `0111010111111` | `1101110111111` | `1111000111111` |
| MAX 7000E, 3 bits | `111` | `001` | `101` | `111` (driven low by the unused macrocell) | - |
| MAX 7000, 2 bits | `11` | `00` | `10` (OE1 pin) | `11` (driven low by the unused macrocell) | - |

"Unused, tri-stated" is `RESERVE_ALL_UNUSED_PINS "AS INPUT TRI-STATED"`. A pin reserved "as output driving ground" is written as an output, with its macrocell unused (6.7).

When JTAG is enabled (11.1) the four JTAG pads belong to the JTAG port and their I/O cells do nothing. Quartus writes TDI, TMS and TCK as inputs and TDO as an output; MAX+PLUS II writes all four as outputs (on every family with JTAG; on the EPM7512B TQFP-100 it writes them on the wrong cells, 12.2).

The pad of a used macrocell whose output is not a port gets the unused word: on the MAX 7000S (`111111`) it carries the internal signal (Quartus lists the pin as RESERVED); on the MAX 7000AE and 7000B it is driven to ground. On the MAX 7000 and 7000E the unused word (`11`, `111`) is the plain output word, which MAX+PLUS II writes for every pin it reports as RESERVED: the pad carries the macrocell's output, low for an unused macrocell and the internal signal for a used one.

## 10. The MAX 7000B input-standard code

Every place where a pin's signal enters the array has a pair of fuses [r, s] that tells the input receiver what the pin is: the pad's I/O cell (9.2), every PIA mux that selects the pin (7.3), every OE line it drives (section 8) and, for the four dedicated inputs, a pair of global bits (11.1). Programmed = 0:

| r | s | code | I/O standard |
|---|---|---|---|
| 1 | 1 | LVTTL | 3.3-V LVTTL, 3.3-V LVCMOS, 2.5 V, 3.3-V PCI: none of them changes a fuse |
| 1 | 0 | 1.8 V | 1.8 V |
| 0 | 1 | VREFA | SSTL-2, SSTL-3 (class I or II) or GTL+, referenced to the VREFA pin |
| 0 | 0 | VREFB | the same, referenced to VREFB |

In `tools/layout.json` the pairs are `in_std` (I/O cell), `pia_in_std`, `oe_in_std` and `in_std_gclk1`,
`in_std_gclk2_oe2`, `in_std_gclrn` and `in_std_oe1` (global bits), each listed as [r, s].

Where the code is written:

- A pin carries the same code at every place it enters the array.
- A PIA mux carries the code when its own LAB's product terms read the mux, directly or through the link. A direct selection made only to feed the partner LAB's link keeps LVTTL.
- The I/O cell carries it on every pad used only as an input (I/O cell input bit = 0), fast-input pads included. A bidirectional pad's I/O cell keeps LVTTL.
- The JTAG inputs TDI, TMS and TCK take the code of their bank: Quartus codes them 1.8 V in a 1.8 V bank, even when every used pin of the bank is an output. MAX+PLUS II leaves them at LVTTL.
- A referenced standard needs its VREF pin enabled (global bit 8 or 9, section 11.1).
- The code changes no logic.

I/O banks: the MAX 7000B has two VCCIO banks, and no fuse belongs to a bank. Quartus applies a bank's voltage to the outputs and bidirectional pins in it. An input may use any standard in either bank, and the bank voltage only sets the default standard of the bank's inputs (bank 1's also of the dedicated inputs). A referenced input may use either VREF pin, whatever its bank. [`PINS.md`](PINS.md) gives every pad's bank, and section 12 the VREF pads.

## 11. Global bits

### 11.1 Fields

The last fuses of the array, at `G + b`.

MAX 3000A and MAX 7000AE, 36 bits:

| bit | meaning |
|---:|---|
| 0-2 | global clock code (11.2) |
| 3 | 1 = JTAG enabled; 0 = the four JTAG pads are ordinary I/O |
| 4-35 | 32-bit JTAG user code, bit 4 = user-code bit 0. Blank is FFFFFFFF |

MAX 7000S, 27 bits:

| bit | meaning |
|---:|---|
| 0-2 | global clock code (11.2) |
| 3-9 | unknown: no Altera tool programs them (14.1) |
| 10 | 1 = JTAG enabled |
| 11-26 | 16-bit user code (`MAX7000S_JTAG_USER_CODE`, four hex digits; the 32-bit `MAX7000_JTAG_USER_CODE` is ignored) |

MAX 7000B, 46 bits:

| bit | meaning |
|---:|---|
| 0-1, 2-3, 4-5, 6-7 | the input-standard code [r, s] (section 10) of GCLK1, OE2_GCLK2, GCLRn and OE1 |
| 8 | 0 = the VREFA pin is enabled: its pad (section 12) becomes the reference input. The only other change is in that pad's I/O cell: Quartus writes the input word, MAX+PLUS II `011111111111` instead of the unused word `110111111111` (one bit longer on the EPM7512B, 9.4) |
| 9 | 0 = the VREFB pin is enabled, likewise |
| 10-12 | global clock code (11.2) |
| 13 | 1 = JTAG enabled |
| 14-45 | 32-bit JTAG user code |

MAX 7000E, 3 bits: the global clock code (11.2); no JTAG, no user code.

MAX 7000: no global bits. The only global clock is GCLK1 (6.4).

A blank chip (all fuses 1) has JTAG enabled on every family that has JTAG.

Quartus II 13.0sp1 has a defect on the MAX 7000S: `MAX7000_USE_CHECKSUM_AS_USERCODE ON` writes a 32-bit value into the last 32 fuses of the array, starting sixteen fuses before the user-code field. That overwrites the end of the last I/O cell and every global bit, the clock code and the JTAG-enable bit included, and can leave the chip with JTAG disabled. Don't use that option on a MAX 7000S.

### 11.2 Global clocks

The three clock bits are one code, not independent bits:

| code (first bit first) | line A | line B |
|---|---|---|
| `001` | GCLK1 | GCLK2 |
| `101` | GCLK1 | NOT GCLK2 |
| `011` | GCLK1 | NOT GCLK1 |
| `100` | NOT GCLK1 | GCLK2 |
| `010` | NOT GCLK1 | NOT GCLK2 |
| `110` | NOT GCLK2 | GCLK2 |
| `000`, `111` | not written by Altera's tools (14.3), except through the MAX 7000S checksum defect (11.1) | |

GCLK2 is the OE2_GCLK2 pin. Quartus writes `011` when the design uses no global clock. Since registers clock on the rising edge, a falling-edge register uses a line carrying the inverted clock. The six codes cover every pair of two different clock signals, and each register can use either line, so any two global clocks a design needs are available; a design with more uses PT3 clocks for the rest.

## 12. Packages

On the MAX 3000A, 7000AE, 7000S and 7000B the fuse layout is the same in every package; on the MAX 7000 and 7000E the POF holds the I/O cells of the bonded pads only, so its length tells the package group (section 2; `tools/packages.json`, key `fuses`). What a package decides:

- **Which pads are bonded.** [`PINS.md`](PINS.md) gives the pin of every macrocell's pad in every package. A pin that is neither a pad, a dedicated input, a JTAG pin, a power pin nor the EPM7032V's PDn (`packages.json`) is not connected.
- **Which pads are the JTAG pins.** On most devices every package uses the same four JTAG macrocells. On the 256- and 512-macrocell parts the PQFP-208 uses one set and every other package another: macrocells 77, 109, 141 and 173 in the PQFP-208 and 32, 112, 176 and 224 elsewhere at 256 macrocells (EPM3256A, EPM7256AE, EPM7256B, EPM7256A); 11, 158, 366 and 507 in the PQFP-208 and 80, 133, 369 and 446 elsewhere at 512. The EPM7256S uses the PQFP-208 set in all its packages. A design compiled for two packages with different sets differs only in the I/O cells of those eight macrocells; the cells of the set a package doesn't use are ordinary pads there. The MAX 7000 and MAX 7000E have no JTAG.
- **Which pads are the VREF pins** (MAX 7000B). They too depend on the package on every 7000B device but the EPM7032B: for example the EPM7064B uses macrocells 3 and 46 in every package except the FBGA-100, which uses 31 and 52. Enabling a VREF pin changes only global bit 8 or 9 and that pad's I/O cell (11.1).

<!-- table:packages -->
| part | pins | macrocell pads | JTAG cells TDI / TMS / TCK / TDO | JTAG pins | GCLK1 / OE1 / GCLRn / OE2_GCLK2 pins | VREFA / VREFB cells |
|---|---:|---:|---|---|---|---|
| EPM3032ALC44-10 | 44 | 30 | 4 / 9 / 25 / 20 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | - |
| EPM3032ATC44-10 | 44 | 30 | 4 / 9 / 25 / 20 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | - |
| EPM3064ALC44-10 | 44 | 30 | 8 / 32 / 48 / 56 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | - |
| EPM3064ATC100-10 | 100 | 62 | 8 / 32 / 48 / 56 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM3064ATC44-10 | 44 | 30 | 8 / 32 / 48 / 56 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | - |
| EPM3128AFI256-10 | 256 | 94 | 32 / 48 / 96 / 112 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM3128ATC100-10 | 100 | 76 | 32 / 48 / 96 / 112 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM3128ATC144-10 | 144 | 92 | 32 / 48 / 96 / 112 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | - |
| EPM3256AFC256-10 | 256 | 157 | 32 / 112 / 176 / 224 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM3256AQC208-10 | 208 | 154 | 77 / 109 / 173 / 141 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | - |
| EPM3256ATC144-10 | 144 | 112 | 32 / 112 / 176 / 224 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | - |
| EPM3512AFC256-10 | 256 | 204 | 80 / 133 / 369 / 446 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM3512AQC208-10 | 208 | 168 | 11 / 158 / 366 / 507 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | - |
| EPM7032AELC44-10 | 44 | 32 | 4 / 9 / 25 / 20 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | - |
| EPM7032AETC44-10 | 44 | 32 | 4 / 9 / 25 / 20 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | - |
| EPM7064AEFC100-10 | 100 | 64 | 8 / 32 / 48 / 56 | A1 / F3 / F8 / A10 | A6 / B6 / B5 / A5 | - |
| EPM7064AELC44-10 | 44 | 32 | 8 / 32 / 48 / 56 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | - |
| EPM7064AETC100-10 | 100 | 64 | 8 / 32 / 48 / 56 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7064AETC44-10 | 44 | 32 | 8 / 32 / 48 / 56 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | - |
| EPM7064AEUC49-10 | 49 | 37 | 8 / 32 / 48 / 56 | B1 / F1 / F7 / B7 | A5 / A4 / A3 / B4 | - |
| EPM7128AEFC100-10 | 100 | 80 | 32 / 48 / 96 / 112 | A1 / F3 / F8 / A10 | A6 / B6 / B5 / A5 | - |
| EPM7128AEFC256-10 | 256 | 96 | 32 / 48 / 96 / 112 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM7128AELC84-10 | 84 | 64 | 32 / 48 / 96 / 112 | 14 / 23 / 62 / 71 | 83 / 84 / 1 / 2 | - |
| EPM7128AETC100-10 | 100 | 80 | 32 / 48 / 96 / 112 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7128AETC144-10 | 144 | 96 | 32 / 48 / 96 / 112 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | - |
| EPM7128AEUC169-10 | 169 | 96 | 32 / 48 / 96 / 112 | E4 / J4 / J10 / E10 | D8 / D7 / D6 / E7 | - |
| EPM7256AEFC100-10 | 100 | 80 | 32 / 112 / 176 / 224 | A1 / F3 / F8 / A10 | A6 / B6 / B5 / A5 | - |
| EPM7256AEFC256-10 | 256 | 160 | 32 / 112 / 176 / 224 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM7256AEQC208-10 | 208 | 160 | 77 / 109 / 173 / 141 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | - |
| EPM7256AETC100-10 | 100 | 80 | 32 / 112 / 176 / 224 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7256AETC144-10 | 144 | 116 | 32 / 112 / 176 / 224 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | - |
| EPM7512AEBC256-10 | 256 | 208 | 80 / 133 / 369 / 446 | A2 / B12 / V12 / Y2 | L1 / K1 / K2 / K3 | - |
| EPM7512AEFC256-10 | 256 | 208 | 80 / 133 / 369 / 446 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM7512AEQC208-10 | 208 | 172 | 11 / 158 / 366 / 507 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | - |
| EPM7512AETC144-10 | 144 | 116 | 80 / 133 / 369 / 446 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | - |
| EPM7032SLC44-5 | 44 | 32 | 4 / 9 / 25 / 20 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | - |
| EPM7032STC44-5 | 44 | 32 | 4 / 9 / 25 / 20 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | - |
| EPM7064SLC44-5 | 44 | 32 | 8 / 32 / 48 / 56 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | - |
| EPM7064SLC84-5 | 84 | 64 | 8 / 32 / 48 / 56 | 14 / 23 / 62 / 71 | 83 / 84 / 1 / 2 | - |
| EPM7064STC100-5 | 100 | 64 | 8 / 32 / 48 / 56 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7064STC44-5 | 44 | 32 | 8 / 32 / 48 / 56 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | - |
| EPM7128SLC84-10 | 84 | 64 | 32 / 48 / 96 / 112 | 14 / 23 / 62 / 71 | 83 / 84 / 1 / 2 | - |
| EPM7128SQC100-10 | 100 | 80 | 32 / 48 / 96 / 112 | 6 / 17 / 64 / 75 | 89 / 90 / 91 / 92 | - |
| EPM7128SQC160-10 | 160 | 96 | 32 / 48 / 96 / 112 | 9 / 22 / 99 / 112 | 139 / 140 / 141 / 142 | - |
| EPM7128STC100-10 | 100 | 80 | 32 / 48 / 96 / 112 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7128AFC100-12 | 100 | 80 | 32 / 48 / 96 / 112 | A1 / F3 / F8 / A10 | A6 / B6 / B5 / A5 | - |
| EPM7128AFC256-12 | 256 | 96 | 32 / 48 / 96 / 112 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM7128ALC84-12 | 84 | 64 | 32 / 48 / 96 / 112 | 14 / 23 / 62 / 71 | 83 / 84 / 1 / 2 | - |
| EPM7128ATC100-12 | 100 | 80 | 32 / 48 / 96 / 112 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7128ATC144-12 | 144 | 96 | 32 / 48 / 96 / 112 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | - |
| EPM7160SLC84-10 | 84 | 60 | 27 / 40 / 120 / 139 | 14 / 23 / 62 / 71 | 83 / 84 / 1 / 2 | - |
| EPM7160SQC160-10 | 160 | 100 | 27 / 40 / 120 / 139 | 9 / 22 / 99 / 112 | 139 / 140 / 141 / 142 | - |
| EPM7160STC100-10 | 100 | 80 | 27 / 40 / 120 / 139 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7192SQC160-10 | 160 | 120 | 14 / 62 / 142 / 190 | 146 / 23 / 98 / 135 | 139 / 140 / 141 / 142 | - |
| EPM7256SQC160AA | 160 | 128 | 77 / 109 / 173 / 141 | 146 / 23 / 98 / 135 | 139 / 140 / 141 / 142 | - |
| EPM7256SQC208-10 | 208 | 160 | 77 / 109 / 173 / 141 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | - |
| EPM7256SRC208-10 | 208 | 160 | 77 / 109 / 173 / 141 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | - |
| EPM7256AFC256-12 | 256 | 160 | 32 / 112 / 176 / 224 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | - |
| EPM7256AQC208-12 | 208 | 160 | 77 / 109 / 173 / 141 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | - |
| EPM7256ATC100-12 | 100 | 80 | 32 / 112 / 176 / 224 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | - |
| EPM7256ATC144-12 | 144 | 116 | 32 / 112 / 176 / 224 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | - |
| EPM7032BLC44-7 | 44 | 32 | 4 / 9 / 25 / 20 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | 7 (pin 11) / 26 (pin 31) |
| EPM7032BTC44-3 | 44 | 32 | 4 / 9 / 25 / 20 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | 7 (pin 5) / 26 (pin 25) |
| EPM7032BTC48-7 | 48 | 32 | 4 / 9 / 25 / 20 | 2 / 8 / 29 / 35 | 41 / 42 / 43 / 44 | 7 (pin 6) / 26 (pin 28) |
| EPM7032BUC49-7 | 49 | 32 | 4 / 9 / 25 / 20 | B1 / F1 / F7 / B7 | A5 / A4 / A3 / B4 | 7 (pin D1) / 26 (pin E7) |
| EPM7064BFC100-3 | 100 | 64 | 8 / 32 / 48 / 56 | A1 / F3 / F8 / A10 | A6 / B6 / B5 / A5 | 31 (pin F1) / 52 (pin E8) |
| EPM7064BLC44-7 | 44 | 32 | 8 / 32 / 48 / 56 | 7 / 13 / 32 / 38 | 43 / 44 / 1 / 2 | 3 (pin 11) / 46 (pin 31) |
| EPM7064BTC100-3 | 100 | 64 | 8 / 32 / 48 / 56 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | 3 (pin 12) / 46 (pin 60) |
| EPM7064BTC44-3 | 44 | 32 | 8 / 32 / 48 / 56 | 1 / 7 / 26 / 32 | 37 / 38 / 39 / 40 | 3 (pin 5) / 46 (pin 25) |
| EPM7064BTC48-7 | 48 | 36 | 8 / 32 / 48 / 56 | 2 / 8 / 29 / 35 | 41 / 42 / 43 / 44 | 3 (pin 6) / 46 (pin 28) |
| EPM7064BUC49-7 | 49 | 37 | 8 / 32 / 48 / 56 | B1 / F1 / F7 / B7 | A5 / A4 / A3 / B4 | 3 (pin D1) / 46 (pin E7) |
| EPM7128BFC100-10 | 100 | 80 | 32 / 48 / 96 / 112 | A1 / F3 / F8 / A10 | A6 / B6 / B5 / A5 | 46 (pin F1) / 102 (pin E8) |
| EPM7128BFC256-10 | 256 | 96 | 32 / 48 / 96 / 112 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | 46 (pin J4) / 102 (pin H11) |
| EPM7128BTC100-4 | 100 | 80 | 32 / 48 / 96 / 112 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | 21 (pin 12) / 93 (pin 60) |
| EPM7128BTC144-4 | 144 | 96 | 32 / 48 / 96 / 112 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | 21 (pin 14) / 93 (pin 87) |
| EPM7128BTC48-10 (pins unresolved) | 48 | 36 | 32 / 48 / 96 / 112 | 2 / 8 / 29 / 35 | 41 / 42 / 43 / 44 | 21 (pin 6) / 93 (pin 28) |
| EPM7128BUC169-10 | 169 | 96 | 32 / 48 / 96 / 112 | E4 / J4 / J10 / E10 | D8 / D7 / D6 / E7 | 21 (pin G4) / 93 (pin H10) |
| EPM7128BUC49-10 | 49 | 37 | 32 / 48 / 96 / 112 | B1 / F1 / F7 / B7 | A5 / A4 / A3 / B4 | 21 (pin D1) / 93 (pin E7) |
| EPM7256BFC100-10 | 100 | 80 | 32 / 112 / 176 / 224 | A1 / F3 / F8 / A10 | A6 / B6 / B5 / A5 | 109 (pin F1) / 155 (pin E8) |
| EPM7256BFC256-10 | 256 | 160 | 32 / 112 / 176 / 224 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | 109 (pin J4) / 155 (pin H11) |
| EPM7256BQC208-10 | 208 | 160 | 77 / 109 / 173 / 141 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | 110 (pin 128) / 152 (pin 22) |
| EPM7256BTC100-10 | 100 | 80 | 32 / 112 / 176 / 224 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | 91 (pin 12) / 171 (pin 60) |
| EPM7256BTC144-10 | 144 | 116 | 32 / 112 / 176 / 224 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | 91 (pin 14) / 171 (pin 87) |
| EPM7256BUC169-10 | 169 | 137 | 32 / 112 / 176 / 224 | E4 / J4 / J10 / E10 | D8 / D7 / D6 / E7 | 91 (pin G4) / 171 (pin H10) |
| EPM7512BBC256-10 | 256 | 208 | 80 / 133 / 369 / 446 | A2 / B12 / V12 / Y2 | L1 / K1 / K2 / K3 | 131 (pin C12) / 389 (pin V10) |
| EPM7512BFC256-10 | 256 | 208 | 80 / 133 / 369 / 446 | D4 / J6 / J11 / D13 | D9 / E9 / E8 / D8 | 139 (pin J4) / 387 (pin H11) |
| EPM7512BQC208-10 | 208 | 172 | 11 / 158 / 366 / 507 | 176 / 127 / 30 / 189 | 184 / 183 / 182 / 181 | 160 (pin 128) / 385 (pin 22) |
| EPM7512BTC100-10 (MAX+PLUS II POFs wrong) | 100 | 80 | 80 / 133 / 369 / 446 | 4 / 15 / 62 / 73 | 87 / 88 / 89 / 90 | 101 (pin 12) / 366 (pin 60) |
| EPM7512BTC144-10 | 144 | 116 | 80 / 133 / 369 / 446 | 4 / 20 / 89 / 104 | 125 / 126 / 127 / 128 | 101 (pin 14) / 366 (pin 87) |
| EPM7512BUC169-10 | 169 | 137 | 80 / 133 / 369 / 446 | E4 / J4 / J10 / E10 | D8 / D7 / D6 / E7 | 101 (pin G4) / 366 (pin H10) |
| EPM7128ELC84-20 | 84 | 64 | - | - | 83 / 84 / 1 / 2 | - |
| EPM7128EQC100-20 | 100 | 80 | - | - | 89 / 90 / 91 / 92 | - |
| EPM7128EQC160-20 | 160 | 96 | - | - | 139 / 140 / 141 / 142 | - |
| EPM7160ELC84-20 | 84 | 60 | - | - | 83 / 84 / 1 / 2 | - |
| EPM7160EQC100-20 | 100 | 80 | - | - | 89 / 90 / 91 / 92 | - |
| EPM7160EQC160-20 | 160 | 100 | - | - | 139 / 140 / 141 / 142 | - |
| EPM7192EGC160-20 | 160 | 120 | - | - | M8 / P8 / N8 / R8 | - |
| EPM7192EGM160-20 | 160 | 120 | - | - | M8 / P8 / N8 / R8 | - |
| EPM7192EQC160-20 | 160 | 120 | - | - | 139 / 140 / 141 / 142 | - |
| EPM7256EGC192-20 | 192 | 160 | - | - | P9 / T9 / R9 / U9 | - |
| EPM7256EGM192-20 | 192 | 160 | - | - | P9 / T9 / R9 / U9 | - |
| EPM7256EQC160-20 | 160 | 128 | - | - | 139 / 140 / 141 / 142 | - |
| EPM7256ERC208-20 | 208 | 160 | - | - | 184 / 183 / 182 / 181 | - |
| EPM7256EWM208-20 | 208 | 160 | - | - | 184 / 183 / 182 / 181 | - |
| EPM7032JC44-15 | 44 | 32 | - | - | 43 / 44 / 1 / 2 | - |
| EPM7032LC44-15 | 44 | 32 | - | - | 43 / 44 / 1 / 2 | - |
| EPM7032QC44-15 | 44 | 32 | - | - | 37 / 38 / 39 / 40 | - |
| EPM7032TC44-15 | 44 | 32 | - | - | 37 / 38 / 39 / 40 | - |
| EPM7032VLC44-20 | 44 | 32 | - | - | 43 / 44 / 1 / 2 | - |
| EPM7032VTC44-20 | 44 | 32 | - | - | 37 / 38 / 39 / 40 | - |
| EPM7064LC44-15 | 44 | 32 | - | - | 43 / 44 / 1 / 2 | - |
| EPM7064LC68-15 | 68 | 48 | - | - | 67 / 68 / 1 / 2 | - |
| EPM7064LC84-15 | 84 | 64 | - | - | 83 / 84 / 1 / 2 | - |
| EPM7064QC100-15 | 100 | 64 | - | - | 89 / 90 / 91 / 92 | - |
| EPM7064QC44-15 | 44 | 32 | - | - | 37 / 38 / 39 / 40 | - |
| EPM7064TC44-15 | 44 | 32 | - | - | 37 / 38 / 39 / 40 | - |
| EPM7096JC68-3 | 68 | 48 | - | - | 67 / 68 / 1 / 2 | - |
| EPM7096JC84-3 | 84 | 60 | - | - | 83 / 84 / 1 / 2 | - |
| EPM7096LC68-3 | 68 | 48 | - | - | 67 / 68 / 1 / 2 | - |
| EPM7096LC84-3 | 84 | 60 | - | - | 83 / 84 / 1 / 2 | - |
| EPM7096QC100-3 | 100 | 72 | - | - | 89 / 90 / 91 / 92 | - |
| EPM7128LC84-20 | 84 | 64 | - | - | 83 / 84 / 1 / 2 | - |
| EPM7128QC100-20 | 100 | 80 | - | - | 89 / 90 / 91 / 92 | - |
| EPM7128QC160-20 | 160 | 96 | - | - | 139 / 140 / 141 / 142 | - |
| EPM7160LC84-20 | 84 | 60 | - | - | 83 / 84 / 1 / 2 | - |
| EPM7160QC160-20 | 160 | 100 | - | - | 139 / 140 / 141 / 142 | - |
| EPM7192GC160-20 | 160 | 120 | - | - | M8 / P8 / N8 / R8 | - |
| EPM7192QC160-20 | 160 | 120 | - | - | 139 / 140 / 141 / 142 | - |
| EPM7256GC192-25 | 192 | 160 | - | - | P9 / T9 / R9 / U9 | - |
| EPM7256MC208-25 | 208 | 160 | - | - | 184 / 183 / 182 / 181 | - |
| EPM7256WC208-25 | 208 | 160 | - | - | 181 / 182 / 183 / 184 | - |
<!-- /table:packages -->

"Macrocell pads" counts the bonded macrocell pads, the JTAG pads included. `tools/packages.json` also lists every part's power and ground pins, on the MAX 7000B each pad's bank (`bank`) and the VREF pads (`vref_lc`), and on the EPM7032V its power-down input `PDn` (`special`), which takes the place of one VCC pin.

### 12.1 Where the pinouts come from

The pinouts of the packages Quartus II 13.0sp1 offers come from its fitter. All others come from MAX+PLUS II 10.2's pin reports:

- Every MAX 7000 and MAX 7000E package. The military 7000E packages (EPM7192E GM160, EPM7256E GM192 and WM208) have the pins of the GC160, GC192 and RC208, and the 883B-screened parts are the same packages. The EPM7256's two 208-pin packages are not alike: the WC208 is the MC208 mirrored (pin 157 - p, mod 208; dedicated pins 181-184 in reverse order).
- 21 MAX 7000AE and 7000B packages that Quartus II 13.0sp1 doesn't offer (it has package databases for 16 of them, but no orderable part): EPM7032B LC44, TC48, UC49; EPM7064AE UC49; EPM7064B LC44, TC48, UC49; EPM7128AE LC84, UC169, FC256; EPM7128B TC48, UC49, FC100, UC169, FC256; EPM7256B FC100, UC169, QC208; EPM7512B TC100, QC208, BC256. They are marked `maxplus_only` in `packages.json`.
- The EPM7256S PQFP-160. MAX+PLUS II lists it as advance information for every speed grade except the part `EPM7256SQC160AA`, for which it writes a POF. It has the same pins as the EPM7256E QC160.
- The aliases. In a package that an alias and its base device both come in, the pinouts are the same (the EPM7032V has its power-down pin `PDn` in place of a VCC pin). The EPM7128A's TC144, FC100 and FC256 and the EPM7256A's TC100, TC144 and FC256 exist only for the alias.

Each report was checked against the I/O cells MAX+PLUS II writes. Except in the two packages of 12.2 they agree in every design: input pins always sit on cells holding the input word, and on the MAX 3000A, 7000AE and 7000B, whose unused word grounds the pad, every used pad can be told from an unused one. (On the EPM7064B TQFP-48 MAX+PLUS II's `.pin` file lists pin 24 twice and never pin 34; its `.rpt` report, which puts macrocell 53 on pin 34, is used instead.) MAX+PLUS II has every package in `packages.json` except the EPM3128A and EPM3256A FBGA-256.

### 12.2 Two packages where MAX+PLUS II contradicts itself

In two packages only MAX+PLUS II offers, its pin report disagrees with the I/O cells it writes: the reported pad's cell keeps the unused word while another cell gets the output or input word. The logic and the PIA follow the report (in every design the reported macrocell of each output holds its logic, and the PIA reads the reported pad of each input); only the I/O-cell words land elsewhere.

- **EPM7512B TQFP-100**: 76 of the 80 signal pins, the JTAG pins included (with JTAG on it writes the JTAG output word on macrocells 80, 126, 345 and 411 instead of 80, 133, 369 and 446). Altera's BSDL for the part (`EPM7512BT100`, final, 2007) confirms the report: every I/O, dedicated, JTAG and power pin matches `packages.json`. So the POFs MAX+PLUS II 10.2 writes for this package are wrong: they leave most of the design's pins on the unused word, which grounds the pad, and turn other pads into outputs. Its VREF pins are 12 and 60 (macrocells 101 and 366), but MAX+PLUS II changes the I/O cells of macrocells 97 and 341. `packages.json` has the part's real pins and marks the package `maxplus_defect`; the decoder warns on these files. One possibility is that this part in this package never actually existed.
- **EPM7128B TQFP-48**: pins 24 and 37 (macrocells 76 and 116 instead of 77 and 117), seen only on outputs. The MAX 7000B data sheet lists a TQFP-48 only for the EPM7032B and EPM7064B, and no BSDL for an EPM7128B TQFP-48 has been found, so which side is right can't be told; the package may never have been made. `packages.json` keeps the report's pins and marks the package `unresolved`, and the decoder warns when it numbers pins by it.

## 13. JTAG

The MAX 7000 and MAX 7000E have no JTAG and no in-system programming; they are programmed in a programmer. The EPM7128A and EPM7256A use the EPM7128S's and EPM7256S's JTAG data, IDCODE included (13.1). For the EPM7256A this was checked in Quartus II 4.2, which can't compile for it but has its FBGA-256 device database: an EPM7256S POF relabeled as an EPM7256AFC256 converts to the same SVF as the EPM7256S's. For the EPM7128A it is assumed.

### 13.1 IDCODEs

As Quartus's programmer checks them. The version nibble tells the families apart (1 = MAX 3000A and 7000AE, 0 = MAX 7000S, 2 = MAX 7000B), the part-number field is 7 followed by the macrocell count in BCD, and `0DD` is Altera's JEDEC manufacturer code (`0x6E`) followed by the mandatory 1 bit. The MAX 3000A and MAX 7000AE devices of one size have the same IDCODE.

<!-- table:idcodes -->
| device | IDCODE |
|---|---|
| EPM3032A | `0x170320DD` |
| EPM3064A | `0x170640DD` |
| EPM3128A | `0x171280DD` |
| EPM3256A | `0x172560DD` |
| EPM3512A | `0x175120DD` |
| EPM7032AE | `0x170320DD` |
| EPM7064AE | `0x170640DD` |
| EPM7128AE | `0x171280DD` |
| EPM7256AE | `0x172560DD` |
| EPM7512AE | `0x175120DD` |
| EPM7032S | `0x070320DD` |
| EPM7064S | `0x070640DD` |
| EPM7128S | `0x071280DD` |
| EPM7160S | `0x071600DD` |
| EPM7192S | `0x071920DD` |
| EPM7256S | `0x072560DD` |
| EPM7032B | `0x270320DD` |
| EPM7064B | `0x270640DD` |
| EPM7128B | `0x271280DD` |
| EPM7256B | `0x272560DD` |
| EPM7512B | `0x275120DD` |
<!-- /table:idcodes -->

### 13.2 Programming view

Inside the chip the fuses are stored in rows, which the programming sequence (an SVF or JAM file from `quartus_cpf`) shifts in one at a time. `tools/jtag_<device>.json` maps every POF fuse to its stream position(s): `{"groups": {IR: {"rows", "row_bits"}}, "map": {fuse: [[IR, row, bit], ...]}}`, where IR is the instruction of the data shift, rows of one IR are numbered in the order they are sent, and bit 0 is the first bit shifted in. A programmed fuse is a 0 in the stream.

<!-- table:jtag-rows -->
| device | PROGRAM data shifts (IR, count x bits) | stream positions per fuse |
|---|---|---|
| EPM3032A | IR `00E` 2 x 95, IR `016` 1 x 183, IR `012` 92 x 183 | one each |
| EPM3064A | IR `00E` 2 x 95, IR `016` 1 x 360, IR `012` 92 x 360 | one each |
| EPM3128A | IR `00E` 2 x 95, IR `016` 1 x 716, IR `012` 92 x 716 | one each |
| EPM3256A | IR `00E` 2 x 95, IR `016` 1 x 1574, IR `012` 92 x 1574 | one each |
| EPM3512A | IR `00E` 2 x 95, IR `016` 1 x 3144, IR `012` 92 x 3144 | one each |
| EPM7032AE | IR `00E` 2 x 95, IR `016` 1 x 183, IR `012` 92 x 183 | one each |
| EPM7064AE | IR `00E` 2 x 95, IR `016` 1 x 360, IR `012` 92 x 360 | one each |
| EPM7128AE | IR `00E` 2 x 95, IR `016` 1 x 716, IR `012` 92 x 716 | one each |
| EPM7256AE | IR `00E` 2 x 95, IR `016` 1 x 1574, IR `012` 92 x 1574 | one each |
| EPM7512AE | IR `00E` 2 x 95, IR `016` 1 x 3144, IR `012` 92 x 3144 | one each |
| EPM7032S | IR `01E` 127 x 237, IR `016` 127 x 80, IR `01A` 127 x 80, IR `00A` 127 x 1 | one each |
| EPM7064S | IR `01E` 143 x 253, IR `016` 143 x 160, IR `01A` 143 x 160, IR `00A` 143 x 1 | one each |
| EPM7128S | IR `01E` 163 x 273, IR `016` 163 x 320, IR `01A` 163 x 320, IR `00A` 163 x 1 | one each, plus filler copies of 32 fuses |
| EPM7160S | IR `01E` 171 x 281, IR `016` 171 x 400, IR `01A` 171 x 400, IR `00A` 171 x 1 | one each, plus filler copies of 89 fuses |
| EPM7192S | IR `01E` 183 x 293, IR `016` 183 x 480, IR `01A` 183 x 480, IR `00A` 183 x 1 | one each, plus filler copies of 147 fuses |
| EPM7256S | IR `01E` 207 x 317, IR `016` 207 x 640, IR `01A` 207 x 640, IR `00A` 207 x 1 | one each, plus filler copies of 256 fuses |
| EPM7032B | IR `00E` 95 x 96, IR `016` 94 x 183 | one each |
| EPM7064B | IR `00E` 95 x 96, IR `016` 94 x 360 | one each |
| EPM7128B | IR `00E` 95 x 96, IR `016` 94 x 716 | one each |
| EPM7256B | IR `00E` 95 x 96, IR `016` 94 x 1574 | one each |
| EPM7512B | IR `00E` 95 x 96, IR `016` 94 x 3144 | one each |
<!-- /table:jtag-rows -->

- MAX 3000A / 7000AE: the rows are selected with a one-hot address register (IR `00E`) and written with IR `016` (first row) and `012` (the rest). MAX 7000B: IR `016` rows, each addressed by a 96-bit shift (IR `00E`). MAX 7000S: each row is an address shift (IR `01E`), two data shifts (IR `016` and `01A`) and a 1-bit shift (IR `00A`).
- Stream positions without a fuse behind them are always 1. They exist because the chip is programmed a row at a time; nothing in a POF refers to them.
- On the MAX 7000S 128- to 256-macrocell parts, `quartus_cpf` also copies some fuses (AND-array column 87 of a few macrocells) into unused positions at the end of some rows. The copies are filler: the MAX 7000S verify step reads the array back through 32-bit words and never looks at them. Every other device maps each fuse to exactly one position.
- On the EPM3064A and EPM7064AE (93 rows of 360 bits, a 95-bit address register) two more address bits select rows outside the fuse array: address bit 93 is read by the `CHECKING SILICON ID` step, and the `PROGRAMMING SECURITY BIT` step, present only when the POF's security bit is set, programs its bit 180; address bit 94 holds the ISP_Done bit, whose bit 179 the `PROGRAMMING DONE BIT` step programs as the last step of every file.

## 14. What is not known

### 14.1 Fuses never changed by Altera tools

Every fuse not listed here has been seen as both `0` and `1` across the bitstreams Quartus and MAX+PLUS II wrote. On the MAX 7000 and 7000E this holds per configuration-bit position, not for every macrocell (some bits were only ever seen at one value in some macrocells of the larger devices); the remaining macrocells are taken to be alike.

- **PIA positions wired to nothing.** Neither compiler programs them, and no source has been found for them. The six OE slots of the 512-macrocell parts likewise: no source selects them.

<!-- table:spare -->
| macrocells | PIA positions with a source | PIA positions with none | OE slots with a source | OE slots with none |
|---:|---|---|---|---|
| 32 | 136 of 144 | position 3 of 8 muxes in each LAB | 24 of 24 | none |
| 64 | 264 of 288 | position 7 of 24 muxes in each LAB | 48 of 48 | none |
| 96 | 344 of 360 | position 9 of 16 muxes in each LAB | - | - |
| 128 | 456 of 468 | position 12 of 12 muxes in each LAB | 78 of 78 | none |
| 160 | 528 of 540 | position 14 of 12 muxes in each LAB | 90 of 90 | none |
| 192 | 632 of 648 | position 17 of 16 muxes in each LAB | 108 of 108 | none |
| 256 | 840 of 864 | position 23 of 24 muxes in each LAB | 144 of 144 | none |
| 512 | 1448 of 1476 | position 40 of 28 muxes in each LAB | 404 of 410 | 1.40, 3.40, 4.40, 5.40, 6.40, 8.40 |
<!-- /table:spare -->

- **The last fuse of each MAX 7000E PIA mux** (7.4). MAX+PLUS II never programs it.
- **PIA codes that select no source on the MAX 7000 and 7000E** (the positions left blank in the size's table, including the link position of the larger sizes, and the codes past the table's last position, such as the EPM7096's 10-15), and **OE codes of the MAX 7000E** likewise. MAX+PLUS II never writes them, except the all-erased code of an unused OE line.
- **MAX 7000S global bits 3-9.** No Quartus assignment or MAX+PLUS II option programs them (apart from the checksum defect of 11.1). The programmer reads them back and compares them like every other fuse.
- **MAX 3000A configuration bit 13.** Always 1 (14.3).
- **A macrocell's own expander column in its PT0**, except as part of a completely programmed row (5.3). In the last macrocell of a LAB (16, 32, ...), which can't lend, it is never programmed at all, and on the MAX 7000 and 7000E it is programmed in no macrocell of any MAX+PLUS II file, not even in a completely programmed row.

### 14.2 Combinations no Altera tool writes

What these do is unknown. Neither compiler writes them where their effect would show: most never appear at all, some appear only where nothing reads the result or only on a pin the compiler reports as RESERVED (noted below), and one comes only from a hand-built primitive. Where the data sheets' diagrams suggest an answer, it's given in brackets, but the diagrams are only drawings.

- More than one select programmed in a PIA mux or an output-enable line, or a mux or line with nothing selected that is still used. (The diagrams show AND-OR selects, which would OR several sources together and give 0 with nothing selected; an unused output-enable line, all fuses erased, would then be a constant 1 because of its polarity bit.)
- A macrocell's PT0 using its own expander column in a row that isn't completely programmed.
- A product term going into the OR gate while its other job also matters, such as PT3 in the OR gate (bit 3 = 0) clocking a register that something reads. Both compilers do this only where the register is unused.
- Bit 6 (global clear) together with bit 2 and a real PT2. (The data sheet draws a select between the two, so maybe only one works.)
- A lender that lends PT1 (bit 1 = 0) with bit 9 = 1 (6.3). MAX+PLUS II writes this on every family but the MAX 7000E, in pure lenders whose output nothing in the array reads; where the unused word is a driven output (MAX 7000, 7000S) a bonded pad of such a lender is a RESERVED pin that shows this unknown value.
- Fast input with bit 9 = 1. Quartus writes bit 9 = 0 from HDL; only a hand-built `max_mcell` with `operation_mode = "invert"` and the fast-input port produces it.
- Clock codes `000` and `111` (14.3). Each of the three clock bits does change, just never into these two codes, except through Quartus's MAX 7000S checksum defect (11.1), which can write any value there.
- On the 512-macrocell parts, the output-enable extension bit with codes `101`, `110` or `100`.
- The fast-input bit in a combinational macrocell (the I/O cell's bit on the MAX 7000AE and 7000S, configuration bit 13 on the MAX 7000E), and fast input in a register whose pad the package doesn't bond (every family with fast input: the register would load a floating pin).
- On the MAX 7000B, an enabled VREF pin (global bit 8 or 9) whose pad the design also reads as a logic input. (Whether the pad can also drive can't be told from the file: MAX+PLUS II writes an output word into an enabled VREF pad's cell, sometimes with buried logic in its macrocell, so the tools treat the pad as the reference input only.)
- On the MAX 7000B, bit 14 (fast input) in a register that has no I/O cell.
- With JTAG enabled, a JTAG pad read through the PIA or an OE line, or loaded by a fast-input register (its pad is the JTAG port); likewise an enabled VREF pad loaded by a fast-input register. Neither compiler writes this: no JTAG-on POF in either corpus reads a JTAG pad. (The JTAG macrocells themselves remain ordinary logic, 8.)
- A pad the package doesn't bond, read through the PIA (on the MAX 7000 and 7000E the POF has no I/O cell for it; on the other families whether the array sees what the cell drives onto it was never measured). Neither compiler writes such a read.

### 14.3 Observed on one chip only

These were tried on one EPM3064A and are observations, not features to rely on:

- Configuration bit 13 = 0 makes the register power up high (although neither Quartus nor MAX+PLUS II ever write it), and it otherwise works normally.
- Clock code `111`: lines A and B both carry GCLK1.
- Clock code `000`: line A never goes high, and line B goes high once at power-up and stays there. With the OE2_GCLK2 pin held low on that board, this fits line A = GCLK2 and line B = NOT GCLK2, but it can't tell GCLK2 apart from anything else that is held low.

The same chip also behaved as described for clock bits 1,1 (PT3 clock, 6.4), for a lender that lends PT1 (constant-1 data, 6.5), for clear winning over preset (6.4), and for macrocell 8 lending to 9 (6.5). No other device was measured on hardware; everything else in this document is how Altera's software writes and reads the fuses.

### 14.4 Not covered

- What MAX 7000B configuration bit 14 does in a combinational cell, where Quartus writes 0 on every output.
- The electrical effect of the MAX 7000B input-standard code (section 10) and of the fast-input delay bit: what the receivers do with them wasn't measured.
- The slew-rate and turbo bits: their effect is on speed and power, and wasn't measured.
- How a package selects its JTAG and VREF pads, since no fuse depends on it, and which JTAG set a blank 256- or 512-macrocell device answers on.
- On the 256-macrocell parts, link entries 8, 16, 25 and 35 have been seen only in crowded designs, never with a lone source.
- On the EPM7128AE, EPM7128S and EPM7128B, 416 of the 456 PIA positions of the 128-macrocell table were seen, all identical to the EPM3128A's; the other 40 are assumed to be the same. (Every wired position of the same table was seen in MAX+PLUS II's routings of the EPM7128 and EPM7128E, 7.4, which supports the assumption.)
- The MAX 7000 and MAX 7000E were mapped with MAX+PLUS II only, so anything that compiler never writes is unknown for them. Their registers are taken to power up low: nothing in the fuses selects a level, and every register in MAX+PLUS II's post-fit netlists of these parts starts at 0. No chip was measured.
- Which side is right for pins 24 and 37 of the EPM7128B TQFP-48 (12.2).
- Four packages that MAX+PLUS II 10.2 lists only as advance information and writes no POF for: EPM7064AE LC84, EPM7064S QC100, EPM7128AE LC44 and TC44. No Quartus version or data sheet has them either. Their fuse layout would be their device's, but their pins can't be checked against a bitstream, so they are not in `packages.json`. Quartus II 13.0sp1 also has package databases for an EPM3256A TQFP-100 and an EPM3512A TQFP-144, with no part in them.
- Speed and temperature grades. They give identical fuses wherever compared (all 28 EPM3064A and EPM7064AE parts Quartus II 13.0sp1 offers); the other devices were mapped on the parts in section 12. Industrial and automotive parts are taken to have the commercial part's pinout: MAX+PLUS II uses the same package database for all 88 of its industrial parts. (The EPM3128A FBGA-256 is in `packages.json` as `EPM3128AFI256-10`, the only part Quartus II 13.0sp1 offers in it.)
- The JTAG programming algorithm (instruction sequence, timing, erase and verify) is in the SVF and JAM files; only the positions of the data bits were worked out. How a programmer reads the 16-bit MAX 7000S user code wasn't examined.

## 15. Notes on the data sheets

The data sheets have no fuse-level information. The MAX 3000A data sheet was compared with this document in full; its architecture description matches except in two places:

- The MAX 3000A data sheet says registered outputs can power up high using the Power-Up Level assignment. Neither Quartus nor MAX+PLUS II supports that on the MAX 3000A; registers power up low (6.4). Doing it by hand works: store the inverse and invert it again after the register, while stopping Quartus from canceling the two inversions (`NOT_GATE_PUSH_BACK OFF` in every version; in Quartus II 13.0sp1 also `POWER_UP_LEVEL LOW` on the inverted register). That gives an output that powers up high, at the cost of a second macrocell.
- It says each LAB has two chains of eight macrocells, so macrocell 8 can't lend to 9 (the MAX 7000 and 7000A data sheets say the same). Quartus treats each LAB as a single chain of 16 and places 8-to-9 lenders on its own, and they worked on the EPM3064A tested.

Other points where the data sheets simplify:

- The PIA is described as connecting "any signal source to any destination". That's true of the PIA as a whole, but each LAB input reaches only a few of the sources, and each source reaches a LAB through only 2 of its 36 inputs (section 7).
- The global clocks are drawn as two independent selects. The fuses have only a 3-bit code, but it covers every usable pair (11.2).
- The macrocell diagram draws the clear source as a "Clear Select", choosing either the global clear or a product term, rather than an OR of the two.
- The lender switch feeds the lender's own XOR with GND. That covers a lender that keeps PT1 with bit 9 = 0; the constant 1 of a lender that lends PT1 isn't shown.
- The I/O block diagram has no "driven to ground" bit, and its output-enable lines are drawn as true/inverted selects of PIA-type signals.
- "When the configuration cell is turned off, the slew rate is set for low-noise performance": an erased slew bit means slow.
- The JK and SR flip-flops are built by the software out of D or T flip-flops; there is no fuse for them.
- The MAX 7000 data sheet lists the EPM7032, EPM7064 and EPM7096 without a suffix, and the larger devices only as MAX 7000E and 7000S parts. MAX+PLUS II also supports an EPM7128, EPM7160, EPM7192 and EPM7256 without a suffix, with their own bitstream layouts (section 2).
