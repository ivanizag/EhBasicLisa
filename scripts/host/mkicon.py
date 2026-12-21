"""
mkicon: the Desktop icon of the tool, as hex text for the Lisa.

    python3 mkicon.py OUT.TEXT

The Desktop Manager draws a tool that has documents with its standard tool
and paper shapes, and on them character 0 of the font {T<n>}icon on the
tool's disk, if there is one (APDM/DESK GetIcons). That font is a Lisa
font file (LIBFM/FONTMGR ReadFont), here uncompressed:

    format word    history byte, then fCompressed (top bit) and variety
    header         chFst chLst widMax kernMax nDescent fRectWidth
                   fRectHeight owTLoc ascent descent leading rowWords
    strike         rowWords words for each of the fRectHeight rows
    locTable       chLst-chFst+3 words: each glyph's first column
    owTable        as many words: offset << 8 | width, the last 0
    checksum       a word, which the Font Manager does not check

as the Desktop's own icon font, ICONFONTS.F of FONT.LIB, with its metrics:
icons 48 wide and 32 high, drawn down from the top left, the overlay
OFFSET columns to the right. The tool's page and the paper's are white
from row 11 to row 28, columns 10 to 35, where LisaWrite's overlay is.

The Workshop has no way to take a binary file from the host, so this writes
the file as hex, 32 digits to a line; BASIC/TOOLDISK makes the file from
them.
"""
import struct
import sys

OFFSET = 13         # first column of the overlay in the icon
TOP = 14            # its first row

# BASIC over a prompt and the cursor
OVERLAY = """
##...#...##.###..##
#.#.#.#.#....#..#..
##..###..#...#..#..
#.#.#.#...#..#..#..
##..#.#.##..###..##
...................
...................
#...###............
.#..###............
..#.###............
.#..###............
#...###............
"""

ASCENT, DESCENT = 0, 32
WIDMAX = 48


def font(rows):
    width = len(rows[0])
    assert all(len(r) == width for r in rows)
    row_words = (width + 15) // 16
    height = ASCENT + DESCENT
    strike = bytearray(row_words * 2 * height)
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == '#':
                i = (TOP + y) * row_words * 2 + x // 8
                strike[i] |= 0x80 >> (x % 8)
    loc = [0, width, width]                 # char 0, the missing glyph
    ow = [OFFSET << 8 | WIDMAX, WIDMAX, 0]
    # owTLoc counts words from its own field, the ninth word of the file
    ow_t_loc = (13 * 2 + len(strike) + 2 * len(loc) - 16) // 2
    header = struct.pack('>13h', 0x2000, 0, 0, WIDMAX, 0, 0, WIDMAX,
                         height, ow_t_loc, ASCENT, DESCENT, 0, row_words)
    data = header + strike + struct.pack('>%dH' % len(loc), *loc) \
        + struct.pack('>%dH' % len(ow), *ow)
    total = sum((b ^ 0x80) - 0x80 for b in data) % 32767
    return data + struct.pack('>h', total)


def main(out):
    rows = OVERLAY.strip().split('\n')
    data = font(rows)
    digits = data.hex().upper()
    lines = [digits[i:i + 32] for i in range(0, len(digits), 32)]
    with open(out, 'w', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
