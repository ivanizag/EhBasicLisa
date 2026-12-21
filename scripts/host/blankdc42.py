#!/usr/bin/env python3
"""Copied from LisaCompilationScripts (scripts/host, commit cdf9583).

Make blank Disk Copy 4.2 diskettes, with room for the tags.

Usage: blankdc42.py [-800] OUT.dc42 [OUT.dc42...]

400K by default: the Sony drive of a Lisa 2/5 has one side, and the Office
System 3.0 diskettes are 400K. -800 makes 800K ones.

A bare diskette image has no tags, and the Lisa file system keeps its page
labels in them, so diskettes for the Lisa to initialize are Disk Copy 4.2
images: 800 (or 1600) blocks of 512 bytes and as many tags of 12.
"""

import struct
import sys



def checksum(data):
    s = 0
    for i in range(0, len(data) - 1, 2):
        s = (s + (data[i] << 8 | data[i + 1])) & 0xFFFFFFFF
        s = (s >> 1 | s << 31) & 0xFFFFFFFF
    return s


def blank(blocks):
    data = bytes(blocks * 512)
    tags = bytes(blocks * 12)
    label = b"-not a Macintosh disk-"
    hdr = bytearray(84)
    hdr[0] = len(label)
    hdr[1:1 + len(label)] = label
    struct.pack_into(">LLLL", hdr, 64, len(data), len(tags), checksum(data),
                     checksum(tags[12:]))
    big = blocks == 1600
    hdr[80] = 1 if big else 0          # 800K or 400K
    hdr[81] = 0x22 if big else 0x12    # two sides or one, Lisa
    struct.pack_into(">H", hdr, 82, 0x0100)
    return bytes(hdr) + data + tags


if __name__ == "__main__":
    args = sys.argv[1:]
    blocks = 800
    if args and args[0] == "-800":
        blocks = 1600
        args = args[1:]
    if not args:
        sys.exit(__doc__)
    for out in args:
        with open(out, "wb") as f:
            f.write(blank(blocks))
