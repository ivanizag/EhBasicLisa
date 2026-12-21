"""Copied from LisaCompilationScripts (scripts/host, commit cdf9583).

Read-only access to a Lisa (v17+) volume on a DC42 Sony diskette image.

The Sony driver keeps a 12-byte tag a block: version, flags?, file id,
relative page, then two words that each hold an 11-bit link (forward,
backward; 0x7FF is the end) in the low bits. The data used is not decoded:
files are cut to their size from the catalog instead.
"""
import struct
import sys

import lisavol
from lisavol import Label, REDLIGHT, BLOCK


class DC42Volume(lisavol.Volume):
    def __init__(self, filename):
        self.filename = filename
        with open(filename, "rb") as f:
            self.raw = bytearray(f.read())
        dsize, tsize = struct.unpack_from(">II", self.raw, 64)
        self.blocks = dsize // BLOCK
        self.tagsize = tsize // self.blocks
        assert self.tagsize == 12, self.tagsize
        self.data0 = 84
        self.tag0 = 84 + dsize
        self.mddf_lblock = self._find_mddf()
        self.read_mddf()

    def read_lblock(self, lblock):
        t = self.raw[self.tag0 + lblock * 12:self.tag0 + lblock * 12 + 12]
        ver, flags, fid, rel, w1, w2 = struct.unpack(">HHHHHH", t)
        fwd = w1 & 0x7FF
        bkw = w2 & 0x7FF
        lab = Label(ver, flags, fid, BLOCK, 0, rel,
                    REDLIGHT if fwd == 0x7FF else fwd,
                    REDLIGHT if bkw == 0x7FF else bkw)
        d = bytes(self.raw[self.data0 + lblock * BLOCK:
                           self.data0 + (lblock + 1) * BLOCK])
        return lab, d

    def write_lblock(self, *a):
        raise NotImplementedError

    def _find_mddf(self):
        for b in range(self.blocks):
            t = self.raw[self.tag0 + b * 12:self.tag0 + b * 12 + 12]
            fid, rel = struct.unpack_from(">HH", t, 4)
            if fid == lisavol.MDDF_ID and rel == 0:
                return b
        raise ValueError("no MDDF found")


def files(vol):
    out = []
    for node, rec in vol.leaf_records():
        r = lisavol.parse_record(rec)
        if r["etype"] == lisavol.FILEENTRY:
            out.append(r)
    return out


if __name__ == "__main__":
    for fn in sys.argv[1:]:
        v = DC42Volume(fn)
        print("==", fn, v.mddf.get("volname"))
        for r in files(v):
            print("  %-34s %8d" % (r["name"], r["fsize"]))
