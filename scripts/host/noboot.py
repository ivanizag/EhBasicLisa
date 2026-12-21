#!/usr/bin/env python3
"""noboot: makes a Lisa diskette image not bootable.

    python3 noboot.py DISK.dc42

Initializing a diskette in the Workshop writes the Lisa OS loader on it:
the boot block, block 0, tagged with file id $AAAA, and the loader after
it, tagged $BBBB. Booted, a tool diskette's loader finds no system and
stops with system error 10735 (the loader's error 11, no SYSTEM.LLD), as
Apple's own diskettes do. With those blocks blank, data and tags, the boot
ROM finds no boot block, ejects the diskette and offers Continue and
Startup From: what a Lisa does with a diskette it cannot start from.

The file system does not use those blocks. The image's data and tag
checksums are made again.
"""
import struct
import sys

from blankdc42 import checksum

BLOCK = 512
TAG = 12
BOOT_IDS = (0xAAAA, 0xBBBB)


def main(path):
    d = bytearray(open(path, "rb").read())
    dsize, tsize = struct.unpack_from(">II", d, 64)
    blocks = dsize // BLOCK
    if tsize != blocks * TAG:
        sys.exit("noboot: %s has no tags of %d bytes" % (path, TAG))
    data0, tag0 = 84, 84 + dsize
    n = 0
    for b in range(blocks):
        t = tag0 + b * TAG
        if struct.unpack_from(">H", d, t + 4)[0] in BOOT_IDS:
            d[data0 + b * BLOCK:data0 + (b + 1) * BLOCK] = bytes(BLOCK)
            d[t:t + TAG] = bytes(TAG)
            n += 1
    if not n:
        sys.exit("noboot: %s has no boot blocks" % path)
    struct.pack_into(">II", d, 72, checksum(d[data0:tag0]),
                     checksum(d[tag0 + TAG:tag0 + tsize]))
    with open(path, "wb") as f:
        f.write(d)
    print("noboot: %d boot blocks blanked" % n)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
