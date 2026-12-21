#!/usr/bin/env python3
"""Make EhBASIC's source assemble with the Lisa Workshop's Assembler.

    python3 ehbasic2lisa.py EHBASIC.S EASY68K.X68 LISA.S OUT.TEXT

EHBASIC.S is the CP/M-68K version of EhBASIC 3.52 (third_party/ehbasic),
EASY68K.X68 Lee Davison's EhBASIC for the EASy68K simulator
(third_party/ehbasic-easy68k), whose graphics statements are added,
LISA.S the Lisa code that takes the place of its CP/M code (src/lisa.s),
and OUT.TEXT the source for the Workshop, in Mac Roman with CR line ends.
The changes, made line by line:

- The CP/M code, from `.text` to `* end of cp/m specific code`, and the
  FCB after the messages are taken out; LISA.S goes in their place, after
  a `.PROC EHBASIC,8` line and `.REF`s of PASIO and PASGR.
- `ifeq`/`ifne` blocks are kept or dropped by the value of their symbol.
- The variables, in the bss, become `.EQU` offsets from a3, the start of
  the RAM, the way the assembler of CP/M lays them out: ds.w and ds.l on
  an even offset. The CP/M LOAD/SAVE variables are replaced by the
  variables of LISA.S.
- The Assembler only tells labels apart by their first 8 characters: a
  longer label gets a name of 8 that no other label has.
- `<<`, `*` and parentheses are not in the Assembler's expressions: an
  operand made of numbers and `.EQU`s is replaced by its value. Every
  .EQU goes before the code, so none is used before it is defined.
- `label(pc)` is written `label`: the Assembler makes it PC-relative.
- Code and words must be at an even address: a `.BYTE 0` goes before
  them where the bytes before leave it odd, as `.even` did.
- btst, bclr, bset, bchg, mulu, muls, divu and divs lose their size, and
  moveq's $80 to $FF are written -128 to -1.
- dc.b, dc.w and dc.l are .BYTE (and .ASCII for strings), .WORD and .LONG.
- `(an,xn)` is written `0(an,xn)`.
- The keyword offset tables move to the end of the code, after the
  labels they refer to (see main).
- Comments start with ; instead of *.
- The few lines in PATCHES are changed, each exactly once.
- The graphics statements of EASY68K.X68, LINE, MOVE, POINT, RECT, RECTF,
  ELLIPSE, ELLIPSEF, MODE and SIZE, and the POINT() function: his code
  for them goes after LISA.S, with GRTRAP (in LISA.S) called where he had
  the simulator's TRAP #15, EASY68K_PATCHES fix what 3.52 needs, and
  GRAPHICS_PATCHES put them in the tables.

Fails, writing nothing, if the source is not the one these changes fit.
"""
import hashlib
import re
import sys

SHA256 = "fb184374fc0d6004dcab304dd244c268e6fca476449917ccce3a3f0a5b283664"

# Values of the symbols of the conditional blocks, as at the top of the file
CONDITIONS = {"novar": 0, "nobrk": 0}

# The variables of LISA.S, in place of the CP/M LOAD/SAVE ones
LISA_VARS = [
    ("PasSP", "l"),    # Pascal's stack pointer, after the saved registers
    ("PasA5", "l"),    # Pascal's globals
    ("PasA6", "l"),    # Pascal's frame
    ("BasSP", "l"),    # BASIC's stack pointer while in Pascal
    ("InWait", "b"),   # non-zero: VEC_IN waits for a key
    ("CCcount", "b"),  # statements until the next CTRL-C check
    ("Loading", "b"),  # non-zero: LOAD is reading a file, no output
]

# (old, new): the old text, whole lines, must be in the source exactly once
PATCHES = [
    # the line input waits for a key instead of polling for one; teiram's
    # a5 detour is not needed
    ("""    move.l  a5,-(sp)
    lea.l   V_INPT(a3),a5
    jsr     (a5)
    move.l  (sp)+,a5
""", """	st	InWait(a3)
	JSR	V_INPT(a3)
	sf	InWait(a3)
"""),
    # EhBASIC echoes what is typed: the QuickPort's VRead doesn't. The
    # CP/M version had it commented out, as the BDOS echoed
    ("""LAB_137F
*	BSR		LAB_PRNA			* go print the character
""", """LAB_137F
	BSR		LAB_PRNA			* go print the character
"""),
    # PRINT of a number checks that it fits the line with the length of its
    # string, the low byte of the descriptor's length word at 4(a4): 7(a4)
    # is past the descriptor, a byte that is zero in the bss of CP/M but
    # not in a Lisa data segment, where numbers then went to a new line
    ("""	SUB.b		7(a4),d0			* subtract string length
""", """	SUB.b		5(a4),d0			* subtract string length
"""),
    # the CTRL-C check, once every few statements
    ("""	LEA		VEC_CC(pc),a1		* save CTRL-C check vector
""", """	LEA		LISA_CC(pc),a1		* CTRL-C check, Lisa: not every statement
"""),
]

# The graphics statements of Lee Davison's EhBASIC for EASy68K, with the
# names of his tokens and handlers, in the order of his tokens. FILL is
# left out: QuickDraw has no flood fill. (token, keyword, handler)
GRAPHICS = [
    ("TK_LINE", "LINE", "LAB_LINE"),
    ("TK_MOVE", "MOVE", "LAB_MOVE"),
    ("TK_POINT", "POINT", "LAB_POINT"),
    ("TK_RECT", "RECT", "LAB_RECT"),
    ("TK_FRECT", "RECTF", "LAB_FRECT"),
    ("TK_ELLIPSE", "ELLIPSE", "LAB_ELLIPSE"),
    ("TK_FELLIPSE", "ELLIPSEF", "LAB_FELLIPSE"),
    ("TK_MODE", "MODE", "LAB_MODE"),
    ("TK_SIZE", "SIZE", "LAB_SIZE"),
]


def keyword(tok, word):
    """The entry of word in its letter's keyword table, as KEY_ + the
    token's name."""
    return "KEY_%s:\n\tdc.b\t'%s',%s\t\t\t* %s\n" % (tok[3:], word[1:], tok,
                                                    word)


# The graphics statements go in the tables of 3.52 as Davison put them in
# his: their tokens after the last statement's, BITCLR, so that they can
# start a statement; their handlers and LIST's keywords in the same place
# in the vector and LIST tables; each keyword in its letter's table, a
# longer one before the one it starts with; and POINT( in an expression is
# his POINT() function.
GRAPHICS_PATCHES = [
    ("TK_BITCLR\t\tEQU TK_BITSET+1\t\t* $A7\n"
     "TK_TAB\t\tEQU TK_BITCLR+1\t\t* $A8\n",
     "TK_BITCLR\t\tEQU TK_BITSET+1\t\t* $A7\n" +
     "".join("%s\t\tEQU %s+1\t\t* EASy68K graphics\n" %
             (t, GRAPHICS[i - 1][0] if i else "TK_BITCLR")
             for i, (t, _, _) in enumerate(GRAPHICS)) +
     "TK_TAB\t\tEQU %s+1\n" % GRAPHICS[-1][0]),
    ("\tdc.w\tLAB_BITCLR-LAB_CTBL\t\t* BITCLR\n",
     "\tdc.w\tLAB_BITCLR-LAB_CTBL\t\t* BITCLR\n" +
     "".join("\tdc.w\t%s-LAB_CTBL\t\t* %s\n" % (h, w)
             for _, w, h in GRAPHICS)),
    ("\tdc.w\tKEY_BITCLR-TAB_STAR\t\t* BITCLR\n",
     "\tdc.w\tKEY_BITCLR-TAB_STAR\t\t* BITCLR\n" +
     "".join("\tdc.b\t'%s',%d\n\tdc.w\tKEY_%s-TAB_STAR\t\t* %s\n" %
             (w[0], len(w) - 2, t[3:], w) for t, w, _ in GRAPHICS)),
    ("TAB_ASCE:\n",
     "TAB_ASCE:\n" + keyword("TK_FELLIPSE", "ELLIPSEF") +
     keyword("TK_ELLIPSE", "ELLIPSE")),
    ("KEY_LIST:\n", keyword("TK_LINE", "LINE") + "KEY_LIST:\n"),
    ("KEY_MIN:\n\tdc.b\t'IN(',TK_MIN\t\t\t* MIN(\n",
     "KEY_MIN:\n\tdc.b\t'IN(',TK_MIN\t\t\t* MIN(\n" +
     keyword("TK_MODE", "MODE") + keyword("TK_MOVE", "MOVE")),
    ("KEY_POKE:\n", keyword("TK_POINT", "POINT") + "KEY_POKE:\n"),
    ("KEY_REM:\n", keyword("TK_FRECT", "RECTF") + keyword("TK_RECT", "RECT") +
     "KEY_REM:\n"),
    ("KEY_SPC:\n", keyword("TK_SIZE", "SIZE") + "KEY_SPC:\n"),
    ("\tBEQ\t\tLAB_201E\t\t\t* if FN go evaluate FNx\n",
     "\tBEQ\t\tLAB_201E\t\t\t* if FN go evaluate FNx\n"
     "\tCMP.b\t\t#TK_POINT,d0\t\t* compare with token for POINT\n"
     "\tBEQ\t\tLAB_FPOINT\t\t* if POINT go evaluate POINT(x,y)\n"),
]

# Davison's source, Basic68s.x68 of EhBASIC for EASy68K 1.10/1.01
EASY68K_SHA256 = \
    "9b425aa4a8e5acd9c46a16153d30ff7107af6866d9193469b3d2cbecec3e9e74"

# The blocks of it that are taken as they are, from the first line to the
# one before the second: the signed word parameters, LINE with its colour
# routines, and from MOVE to SIZE. Not FILL, CLS or CURSOR
EASY68K_BLOCKS = [
    ("* get signed word parameter, result in d0 and Itemp", "* perform CLS"),
    ("* perform LINE [[X1,Y1],X2,Y2][,][LINE_COLOUR]",
     "* perform FILL [X,Y][,][FILL_COLOUR]"),
    ("* perform MOVE X,Y", "* perform RUN"),
]

# (old, new) in those blocks, each exactly once. MOVE kept X in d1 while it
# got Y: 3.52's expression evaluation changes d1, and X was lost. It keeps
# it on the stack, as Davison's other statements do
EASY68K_PATCHES = [
    ("""\tMOVE.l\td0,d1\t\t\t* copy X co-ordinate
\tBSR\t\tLAB_1C01\t\t* scan for "," else do syntax error/warm start
\tBSR\t\tLAB_GTSW\t\t* get Y co-ordinate
\tMOVE.l\td0,d2\t\t\t* copy Y co-ordinate
""", """\tMOVE.l\td0,-(sp)\t\t* save X co-ordinate
\tBSR\t\tLAB_1C01\t\t* scan for "," else do syntax error/warm start
\tBSR\t\tLAB_GTSW\t\t* get Y co-ordinate
\tMOVE.l\td0,d2\t\t\t* copy Y co-ordinate
\tMOVE.l\t(sp)+,d1\t\t* restore X co-ordinate
"""),
]

# the EASy68K simulator's graphics are its TRAP #15 functions 80 to 93,
# with their parameters in d0 to d4. GRTRAP in lisa.s takes their place
EASY68K_TRAPS = 10


def easy68k_graphics(path):
    """The lines of the graphics code of EhBASIC for EASy68K, with GRTRAP
    for TRAP #15."""
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != EASY68K_SHA256:
        fail("%s is not the EhBASIC for EASy68K source these changes are "
             "for" % path)
    lines = raw.decode("latin-1").replace("\r\n", "\n").split("\n")
    out = []
    for first, end in EASY68K_BLOCKS:
        a = [k for k, l in enumerate(lines) if l.rstrip() == first]
        b = [k for k, l in enumerate(lines) if l.rstrip() == end]
        if len(a) != 1 or len(b) != 1 or not a[0] < b[0]:
            fail("no single block from %r to %r" % (first, end))
        out += lines[a[0]:b[0]]
    text = "\n".join(out)
    for old, new in EASY68K_PATCHES:
        if text.count(old) != 1:
            fail("patch does not fit: " + old.splitlines()[0])
        text = text.replace(old, new)
    out = text.split("\n")
    traps = 0
    for k, l in enumerate(out):
        if re.match(r"\s+TRAP\s+#15\b", l):
            out[k] = "\tBSR\t\tGRTRAP\t\t* TRAP #15 of EASy68K: GRTRAP"
            traps += 1
        elif re.search(r"\bTRAP\b", l, re.I) and not l.lstrip().startswith("*"):
            fail("another trap: " + l)
    if traps != EASY68K_TRAPS:
        fail("%d TRAP #15 in the graphics code, not %d" %
             (traps, EASY68K_TRAPS))
    return out


SIZES = {"b": 1, "w": 2, "l": 4}
MAXLABEL = 8


def fail(msg):
    sys.exit("ehbasic2lisa: " + msg)


# ---------------------------------------------------------------- lines

def split_fields(line):
    """(label, op, operands, comment) of a source line, with the comment
    without its leading * or ;."""
    s = line.rstrip()
    if not s.strip():
        return None, None, None, None
    if s.lstrip().startswith(("*", ";")):
        return None, None, None, s.lstrip()[1:]
    label = None
    rest = s
    if not s[0].isspace():
        m = re.match(r"(@?[A-Za-z0-9_]+):?", s)
        if not m:
            fail("cannot read the label of: " + line)
        label = m.group(1)
        rest = s[m.end():]
    toks = tokens(rest)
    op = operands = comment = None
    if toks:
        op, end = toks[0]
        if op.startswith(("*", ";")):
            return label, None, None, rest.strip()[1:]
        if len(toks) > 1:
            first, end2 = toks[1]
            if first.startswith(("*", ";")):
                comment = rest[rest.index(first, end) + 1:].strip()
            else:
                operands = first
                tail = rest[end2:].strip()
                if tail:
                    comment = tail[1:] if tail[0] in "*;" else tail
    return label, op, operands, comment


def tokens(s):
    """Whitespace separated words of s, quotes kept together: (word, end)."""
    out = []
    i = 0
    while i < len(s):
        if s[i].isspace():
            i += 1
            continue
        j = i
        q = False
        while j < len(s) and (q or not s[j].isspace()):
            if s[j] == "'":
                q = not q
            j += 1
        out.append((s[i:j], j))
        i = j
    return out


def split_commas(s):
    """The operands of s, split at commas outside quotes and parentheses."""
    out, cur, depth, q = [], "", 0, False
    for c in s:
        if c == "'":
            q = not q
        elif not q and c == "(":
            depth += 1
        elif not q and c == ")":
            depth -= 1
        if c == "," and depth == 0 and not q:
            out.append(cur)
            cur = ""
        else:
            cur += c
    out.append(cur)
    return out


# ---------------------------------------------------------- expressions

class Unknown(Exception):
    pass


def evaluate(expr, symbols):
    """The value of a constant expression, or Unknown."""
    py = ""
    i = 0
    while i < len(expr):
        c = expr[i]
        if c == "$":
            m = re.match(r"\$([0-9A-Fa-f]+)", expr[i:])
            py += str(int(m.group(1), 16))
            i += m.end()
        elif c == "%":
            m = re.match(r"%([01]+)", expr[i:])
            if not m:
                raise Unknown(expr)
            py += str(int(m.group(1), 2))
            i += m.end()
        elif c == "'":
            m = re.match(r"'(.)'", expr[i:])
            if not m:
                raise Unknown(expr)
            py += str(ord(m.group(1)))
            i += m.end()
        elif c.isdigit():
            m = re.match(r"\d+", expr[i:])
            py += m.group(0)
            i += m.end()
        elif c.isalpha() or c == "_":
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", expr[i:])
            name = m.group(0)
            if name not in symbols:
                raise Unknown(name)
            py += "(%d)" % symbols[name]
            i += m.end()
        elif c in "+-*/()<>&|~ ":
            if c == "/":
                py += "//"
            else:
                py += c
            i += 1
        else:
            raise Unknown(expr)
    try:
        return int(eval(py, {"__builtins__": {}}))
    except Exception:
        raise Unknown(expr)


def simple(expr):
    """True if expr is a bare number or symbol: nothing to work out."""
    return re.fullmatch(r"-?(\$[0-9A-Fa-f]+|\d+|'.'|[A-Za-z_][A-Za-z0-9_]*)",
                        expr) is not None


def number(v):
    return ("-$%X" % -v) if v < 0 else ("$%X" % v) if v > 9 else str(v)


# ------------------------------------------------------------ the source

def cut(lines, start, end):
    """lines without those from the one equal to start to the one equal to
    end, both included; each must be there once."""
    a = [i for i, l in enumerate(lines) if l.strip() == start]
    b = [i for i, l in enumerate(lines) if l.strip() == end]
    if len(a) != 1 or len(b) != 1 or b[0] < a[0]:
        fail("no single block from %r to %r" % (start, end))
    return lines[:a[0]], lines[b[0] + 1:]


def conditionals(lines):
    out, keep = [], [True]
    for line in lines:
        f = line.split()
        if f and f[0].lower() in ("ifeq", "ifne"):
            v = CONDITIONS[f[1]]
            keep.append(keep[-1] and ((v == 0) == (f[0].lower() == "ifeq")))
            continue
        if f and f[0].lower() == "endc":
            keep.pop()
            continue
        if keep[-1]:
            out.append(line)
    if len(keep) != 1:
        fail("unbalanced ifeq/ifne")
    return out


def bss_layout(lines, symbols):
    """The .EQU lines of the bss, its variables at offsets from 0."""
    out = []
    off = 0
    pending = []
    lisa_done = False
    for line in lines:
        label, op, operands, comment = split_fields(line)
        if label is None and op is None:
            out.append(("comment", comment))
            continue
        if label == "byte_cnt":
            # the CP/M LOAD/SAVE variables become the Lisa ones
            for name, size in LISA_VARS:
                if SIZES[size] > 1 and off % 2:
                    off += 1
                symbols[name] = off
                out.append(("equ", name, off, "Lisa"))
                off += SIZES[size]
            lisa_done = True
            continue
        if label in ("file_id", "workfcb2", "secbuf") or (
                label is None and lisa_done and operands in ("2",) and
                op.lower() == "ds.b"):
            continue
        if label == "secbuf":
            continue
        if op is None:
            pending.append(label)
            continue
        opl = op.lower()
        if opl == ".bss":
            continue
        if opl == "equ":
            symbols[label] = evaluate(operands, symbols)
            out.append(("equ", label, symbols[label], comment))
            continue
        m = re.fullmatch(r"ds\.([bwl])", opl)
        if not m:
            fail("unexpected in the bss: " + line)
        size = SIZES[m.group(1)]
        if size > 1 and off % 2:
            off += 1
        for p in pending + ([label] if label else []):
            symbols[p] = off
            out.append(("equ", p, off, comment))
        pending = []
        off += size * evaluate(operands, symbols)
    if pending:
        for p in pending:
            symbols[p] = off
            out.append(("equ", p, off, None))
    return out, off


def main(src, easy68k, lisa, out):
    raw = open(src, "rb").read()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        fail("%s is not the EhBASIC source these changes are for" % src)
    text = raw.decode("latin-1").replace("\r\n", "\n")
    graphics = easy68k_graphics(easy68k)
    for old, new in PATCHES + GRAPHICS_PATCHES:
        if text.count(old) != 1:
            fail("patch does not fit: " + old.splitlines()[0])
        text = text.replace(old, new)
    lines = text.split("\n")

    head, rest = cut(lines, ".text", "* end of cp/m specific code")
    i = [k for k, l in enumerate(rest) if l.strip() == ".bss"]
    if len(i) != 1:
        fail("no single .bss")
    code, bss = rest[:i[0]], rest[i[0] + 1:]
    # the CP/M FCB after the messages, up to the .bss
    fcb = [k for k, l in enumerate(code) if l.startswith("workfcb1")]
    if len(fcb) != 1:
        fail("no single workfcb1")
    code = code[:fcb[0]]
    # the tables of offsets into the keyword table, from LAB_2A9B to
    # TAB_STAR, go to the end: their words are differences of two labels
    # further on, and the Assembler takes only one label not yet defined
    # in an expression. LAB_2A9B stays: it is also the end of LAB_2A9A,
    # whose size, #LAB_2A9B-LAB_2A9A, is worked out here for the same reason
    a = [k for k, l in enumerate(code) if l.startswith("LAB_2A9B:")]
    b = [k for k, l in enumerate(code) if l.startswith("TAB_STAR:")]
    z = [k for k, l in enumerate(code) if l.strip() == "LAB_2A9A"]
    if len(a) != 1 or len(b) != 1 or len(z) != 1 or not z[0] < a[0] < b[0]:
        fail("no single block from LAB_2A9B to TAB_STAR")
    table = [split_fields(l)[1] for l in code[z[0] + 1:a[0]]]
    if any(t is not None and t.lower() != "dc.l" for t in table):
        fail("LAB_2A9A is not a table of longs")
    size = 4 * sum(1 for t in table if t is not None)
    use = [k for k, l in enumerate(code) if "#LAB_2A9B-LAB_2A9A," in l]
    if len(use) != 1:
        fail("no single use of #LAB_2A9B-LAB_2A9A")
    code[use[0]] = code[use[0]].replace("#LAB_2A9B-LAB_2A9A,", "#%d," % size)
    code = code[:a[0] + 1] + code[b[0]:] + code[a[0] + 1:b[0]]
    # what follows prg_strt in the bss is the keyword list, all comments
    end = [k for k, l in enumerate(bss) if l.startswith("prg_strt")]
    if len(end) != 1:
        fail("no single prg_strt")
    bss = bss[:end[0] + 1]

    head = conditionals(head)
    code = conditionals(code)
    lisa_lines = open(lisa, encoding="utf-8").read().split("\n")

    # symbols: the .EQUs of the head, the code and the bss
    symbols = {}
    for line in head + code:
        label, op, operands, _ = split_fields(line)
        if op and op.lower() == "equ":
            symbols[label] = evaluate(operands, symbols)
    bss_out, bss_size = bss_layout(bss, symbols)

    # labels: every name defined, here and in lisa.s
    defined = []
    for line in head + code + lisa_lines + graphics:
        label, op, _, _ = split_fields(line)
        if label and not label.startswith("@"):
            defined.append(label)
    defined += [e[1] for e in bss_out if e[0] == "equ"]
    renames = short_names(defined)

    w = Writer(renames, symbols)
    w.comment(" EhBASIC 3.52 for the Lisa Workshop's Assembler, made by")
    w.comment(" scripts/host/ehbasic2lisa.py from third_party/ehbasic/ehbasic.s,")
    w.comment(" the graphics of EhBASIC for EASy68K")
    w.comment(" (third_party/ehbasic-easy68k/Basic68s.x68) and src/lisa.s.")
    w.comment(" Copyright(C) 2002-12 by Lee Davison. This program may be freely")
    w.comment(" distributed for personal use only. All commercial rights are")
    w.comment(" reserved. Derived from EhBASIC.")
    w.blank()
    for e in bss_out:
        if e[0] == "equ":
            w.raw("%-8s .EQU    %s" % (w.name(e[1]), number(e[2])),
                  e[3])
    w.comment(" %d bytes of variables" % bss_size)
    w.blank()
    # every .EQU goes before the code: the Assembler wants them defined
    # before they are used in an immediate
    for line in head + code:
        label, op, operands, comment = split_fields(line)
        if op and op.lower() == "equ":
            w.raw("%-8s .EQU    %s" % (w.name(label), number(symbols[label])),
                  comment)
    w.blank()
    for line in head:
        w.line(line)
    w.raw("        .PROC   EHBASIC,8")
    w.raw("        .REF    PASIO")
    w.raw("        .REF    PASGR")
    w.blank()
    for line in lisa_lines:
        w.lisa(line)
    for line in graphics:
        w.line(line)
    for line in code:
        w.line(line)
    w.flush()
    w.raw("        .END")
    with open(out, "wb") as f:
        f.write("\r".join(w.out).encode("mac_roman", "replace") + b"\r")
    print("%d lines, %d labels renamed, %d bytes of variables" %
          (len(w.out), sum(1 for k, v in renames.items() if k != v),
           bss_size))


def short_names(names):
    """name -> a name of at most 8 characters, unique without regard to
    case among them all."""
    out = {}
    taken = set()
    for n in names:
        if len(n) <= MAXLABEL:
            if n.upper() in taken and n not in out:
                fail("label defined twice: " + n)
            taken.add(n.upper())
            out[n] = n
    k = 0
    for n in names:
        if n in out:
            continue
        cand = n[:MAXLABEL]
        while cand.upper() in taken:
            k += 1
            suffix = str(k)
            cand = n[:MAXLABEL - len(suffix)] + suffix
        taken.add(cand.upper())
        out[n] = cand
    return out


class Writer:
    def __init__(self, renames, symbols):
        self.out = []
        self.renames = renames
        self.symbols = symbols
        self.odd = False
        self.pending = []   # label lines waiting for what they label

    def name(self, n):
        return self.renames.get(n, n)

    def rename(self, s):
        """s with every defined name replaced, outside quotes."""
        parts = re.split(r"('[^']*')", s)
        for i in range(0, len(parts), 2):
            parts[i] = re.sub(r"[A-Za-z_][A-Za-z0-9_]*",
                              lambda m: self.name(m.group(0)), parts[i])
        return "".join(parts)

    def raw(self, text, comment=None):
        if comment:
            text = "%-40s; %s" % (text, comment.strip())
        self.out.append(text.rstrip())

    def comment(self, text):
        self.flush_comment(";" + text)

    def blank(self):
        self.flush_comment("")

    def flush_comment(self, text):
        # comments and blank lines don't move the location counter: keep
        # them after any label waiting
        self.out.append(text)

    def flush(self):
        for l in self.pending:
            self.out.append(l)
        self.pending = []

    def emit(self, label, op, operands, comment, even, nbytes):
        """Writes a line that needs an even address if even, and then
        leaves nbytes more (only its parity matters)."""
        if even and self.odd:
            self.out.append("        .BYTE   0                       ; even")
            self.odd = False
        self.flush()
        text = "%-8s %-7s %s" % (label or "", op, operands or "")
        self.raw(text, comment)
        if nbytes % 2:
            self.odd = not self.odd

    def label_only(self, label, comment):
        self.pending.append(self.name(label) +
                            (("" if not comment else "  ; " + comment.strip())))

    def lisa(self, line):
        label, op, operands, comment = split_fields(line)
        if label is None and op is None:
            if comment is not None:
                self.comment(comment)
            else:
                self.blank()
            return
        if op is None:
            self.label_only(label, comment)
            return
        # a string is a number of bytes: what follows it may need a .BYTE
        # to be even, as in the code of EhBASIC
        if op.upper() == ".ASCII":
            m = re.fullmatch(r"'([^']*)'", operands or "")
            if not m:
                fail("not a string: " + line)
            self.emit(self.name(label) if label else None, op, operands,
                      comment, False, len(m.group(1)))
            return
        self.emit(self.name(label) if label else None, op,
                  self.rename(operands) if operands else None, comment,
                  True, 0)

    def line(self, line):
        label, op, operands, comment = split_fields(line)
        if label is None and op is None:
            if comment is not None:
                self.comment(comment)
            else:
                self.blank()
            return
        lab = self.name(label) if label else None
        if op is None:
            self.label_only(label, comment)
            return
        opl = op.lower()
        if opl == "equ":
            return  # written before the code
        if opl in (".even", "even") or (opl == "ds.w" and operands == "0"):
            if self.odd:
                self.out.append("        .BYTE   0                       ; even")
                self.odd = False
            return
        if opl == "dc.b":
            self.data_bytes(lab, operands, comment)
            return
        if opl in ("dc.w", "dc.l"):
            vals = [self.value(v) for v in split_commas(operands)]
            self.emit(lab, ".WORD" if opl == "dc.w" else ".LONG",
                      ",".join(vals), comment, True, 0)
            return
        if opl.startswith("ds.") or opl == "trap":
            fail("not expected in the code: " + line)
        # the Assembler takes no size on these
        if re.fullmatch(r"(btst|bclr|bset|bchg|mulu|muls|divu|divs)\.[bwl]",
                        opl):
            op = op[:-2]
        ops = [self.operand(o) for o in split_commas(operands)] \
            if operands else []
        # moveq's byte is signed: #$80 to #$FF as -128 to -1
        if opl == "moveq" and ops and ops[0].startswith("#"):
            try:
                v = evaluate(ops[0][1:], self.symbols)
                if 128 <= v <= 255 or -256 <= v < -128:
                    ops[0] = "#" + number(((v + 128) & 0xFF) - 128)
            except Unknown:
                pass
        ops = ",".join(ops) if ops else None
        self.emit(lab, op, ops, comment, True, 0)

    def value(self, v):
        """v as the Assembler can take it: names, numbers, + and - as they
        are, other expressions worked out."""
        if re.fullmatch(r"[A-Za-z0-9_$+\-]+|'.'", v):
            return self.rename(v)
        try:
            return number(evaluate(v, self.symbols))
        except Unknown:
            return self.rename(v)

    def operand(self, o):
        o = re.sub(r"\((pc|PC)\)$", "", o)
        # (an,xn) needs its displacement: 0(an,xn)
        if re.fullmatch(r"\([aA][0-7],[adAD][0-7](\.[wlWL])?\)", o):
            return "0" + o
        if o.startswith("#"):
            return "#" + self.value(o[1:])
        m = re.fullmatch(r"(.+?)(\((?:a[0-7]|sp|A[0-7]|SP)(?:,[ad][0-7](?:\.[wlWL])?)?\))", o)
        if m and not m.group(1).startswith("-"):
            return self.value(m.group(1)) + m.group(2)
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", o):
            return self.name(o)
        if any(c in o for c in "<>*%"):
            return self.value(o)
        return self.rename(o)

    def data_bytes(self, lab, operands, comment):
        items = split_commas(operands)
        first = True
        n = 0
        group = []

        def flush_group():
            nonlocal first, group
            if group:
                self.emit(lab if first else None, ".BYTE", ",".join(group),
                          comment if first else None, False, len(group))
                first = False
                group = []

        for it in items:
            if len(it) > 3 and it.startswith("'") and it.endswith("'"):
                flush_group()
                s = it[1:-1]
                if "'" in s:
                    fail("quote in a string: " + it)
                self.emit(lab if first else None, ".ASCII", "'%s'" % s,
                          comment if first else None, False, len(s))
                first = False
            else:
                v = evaluate(it, self.symbols)
                group.append(str(v & 0xFF))
        flush_group()


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
