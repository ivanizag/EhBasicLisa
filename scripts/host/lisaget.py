#!/usr/bin/env python3
"""lisaget: copies files out of a Lisa ProFile image (.image) or diskette
(.dc42), with lisavol.py and dc42vol.py of this folder on PYTHONPATH.

    python3 lisaget.py DISK NAME OUT       a file, as it is on the disk
    python3 lisaget.py DISK NAME.TEXT -    a Workshop text file, as UTF-8 text
    python3 lisaget.py DISK                lists the files and their sizes

Names are matched without regard to case. A Workshop text file is a header
page and pages of lines ended by CR, padded with nulls; a DLE (16) and a
byte 32+N at the start of a line stand for N spaces.
"""
import sys

import lisavol
from dc42vol import DC42Volume


def volume(path):
    return DC42Volume(path) if path.lower().endswith(".dc42") \
        else lisavol.Volume(path)


def entries(vol):
    for _node, rec in vol.leaf_records():
        r = lisavol.parse_record(rec)
        if r["etype"] == lisavol.FILEENTRY:
            yield r


def text(raw):
    out = bytearray()
    for i in range(1024, len(raw), 1024):
        page = raw[i:i + 1024]
        j = 0
        while j < len(page):
            c = page[j]
            if c == 0:
                j += 1
                continue
            if c == 16 and j + 1 < len(page):
                out += b" " * (page[j + 1] - 32)
                j += 2
                continue
            out.append(10 if c == 13 else c)
            j += 1
    return out.decode("mac_roman")


def read(vol, name):
    """The contents of the file NAME, or None if there is none"""
    for r in entries(vol):
        if r["name"].upper() == name.upper():
            return vol.read_file(r["sfile"])
    return None


def main(disk, name=None, out=None):
    vol = volume(disk)
    if name is None:
        for r in entries(vol):
            print("%8d  %s" % (r["fsize"], r["name"]))
        return
    raw = read(vol, name)
    if raw is None:
        sys.exit("%s: no file %s" % (disk, name))
    if out == "-":
        sys.stdout.write(text(raw))
    else:
        with open(out, "wb") as f:
            f.write(raw)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
