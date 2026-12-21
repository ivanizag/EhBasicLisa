"""
checktest: tells if `make test` passed.

    python3 checktest.py PROFILE.image WINDOW.png TEST.script

TEST.script (scripts/izlisa/test.script) types a BASIC program that checks
itself, runs it and SAVEs it as ETEST, and the Lisa is switched off. The
program draws a black box in the graphics panel only if all its checks
pass: arithmetic, and POINT() on the shapes it draws.

This checks that:
- ETEST.TEXT on the ProFile is the program as typed: SAVE wrote it, and
  LIST, which SAVE uses, gave back each keyword, the graphics ones too;
- WINDOW.png, the screen after RUN, has the box.

Exits with 1 if not. Needs this folder on PYTHONPATH, as lisaget.py does.
"""
import difflib
import re
import struct
import sys
import zlib

from lisaget import read, text, volume

SAVED = 'ETEST.TEXT'
# the box, RECTF 520,40,580,100, on the screen: the graphics panel's 0,0 is
# at 10,40 there. A margin is left inside it
BOX = (535, 85, 585, 135)


def typed_program(script):
    """The program lines TEST.script types, as BASIC lists them"""
    out = []
    for word in open(script).read().split():
        m = re.fullmatch(r'type=(\d+_.*)\|', word)
        if m:
            out.append(m.group(1).replace('_', ' '))
    return out


def gray(png):
    """(width, height, rows of 8-bit gray pixels) of an izlisa screenshot"""
    raw = open(png, 'rb').read()
    i, idat, w, h = 8, b'', 0, 0
    while i < len(raw):
        n, kind = struct.unpack('>I4s', raw[i:i + 8])
        chunk = raw[i + 8:i + 8 + n]
        if kind == b'IHDR':
            w, h, depth, colour = struct.unpack('>IIBB', chunk[:10])
            if (depth, colour) != (8, 0):
                sys.exit('checktest: %s is not 8-bit gray' % png)
        elif kind == b'IDAT':
            idat += chunk
        i += 12 + n
    data = zlib.decompress(idat)
    rows, prev = [], bytearray(w)
    for y in range(h):
        kind = data[y * (w + 1)]
        row = bytearray(data[y * (w + 1) + 1:(y + 1) * (w + 1)])
        for x in range(w):
            a = row[x - 1] if x else 0
            b = prev[x]
            c = prev[x - 1] if x else 0
            if kind == 1:
                row[x] = (row[x] + a) & 0xFF
            elif kind == 2:
                row[x] = (row[x] + b) & 0xFF
            elif kind == 3:
                row[x] = (row[x] + (a + b) // 2) & 0xFF
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
                row[x] = (row[x] + pred) & 0xFF
        rows.append(row)
        prev = row
    return w, h, rows


def main(image, png, script):
    ok = True
    raw = read(volume(image), SAVED)
    want = typed_program(script)
    if raw is None:
        print('checktest: no %s: SAVE did not write it' % SAVED)
        ok = False
    else:
        got = [l for l in text(raw).split('\n') if l.strip()]
        if got != want:
            print('checktest: %s is not the program typed:' % SAVED)
            for line in difflib.unified_diff(want, got, 'typed', 'saved',
                                             lineterm=''):
                print('    ' + line)
            ok = False
    _, _, rows = gray(png)
    x0, y0, x1, y1 = BOX
    white = sum(1 for y in range(y0, y1) for x in range(x0, x1)
                if rows[y][x] >= 128)
    if white:
        print('checktest: no black box in %s: the program found errors '
              '(it printed them)' % png)
        ok = False
    print('checktest: %s' % ('passed' if ok else 'FAILED'))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
