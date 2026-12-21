# EhBASIC for the Lisa Office System

Lee Davison's [Enhanced 68k BASIC](https://philpem.me.uk/leeedavison/68k/ehbasic/index.html)
3.52 as a tool of the Apple Lisa Office System: an icon on the desktop that
opens a window where BASIC runs. It has the graphics statements of Davison's
[EhBASIC for EASy68K](https://philpem.me.uk/leeedavison/68k/simbasic/index.html),
drawn with QuickDraw in a panel above the text.

![EhBASIC in a window of the Office System](doc/ehbasic.png)

It is built as a developer would have built it in 1984: with the Lisa Workshop
3.0 and its QuickPort library, from Apple's diskettes, and not from Apple's
source code. The Workshop runs in my emulator
[izlisa](https://github.com/ivanizag/izlisa).

Use of AI: most of the code has been written by Opus 5.5 under Claude Code.

## Running it

`make` writes two disk images:

- `out/EhBASIC.image`: a 10 MB ProFile with the Office System 3.1 and
  EhBASIC installed. Start the Lisa from it, open the Disk icon, and open
  EhBASIC, or tear off a sheet of EhBASIC Paper.
- `out/EhBASIC.dc42`: the tool diskette, to install EhBASIC on a Lisa that
  already has the Office System.

In a real Lisa2 computer, boot the Office System and insert the `EhBASIC.dc42`
diskette to install the tool.

It shows the EhBASIC tool and its stationery,
EhBASIC Paper: drag them onto the ProFile's icon to install them. The
diskette doesn't start the Lisa: started from it, the Lisa ejects it and
offers Continue and Startup From.

In izlisa, you can run the profile image that has all the software installed:
```bash
izlisa EhBASIC.image
```

## Using it

It is EhBASIC as in Davison's
[language reference](https://philpem.me.uk/leeedavison/68k/ehbasic/language.html),
with 128K for programs and variables, and:

- Apple-period stops a running program, as CTRL-C does in EhBASIC.
- Enter works as Return.
- `LOAD "NAME"` and `SAVE "NAME"` read and write the program as text, in the
  Workshop text file `NAME.TEXT` (`.TEXT` is added if the name hasn't got
  it), at the root of the disk the Lisa started from. The Office System
  doesn't show these files on the desktop: only `LOAD` sees them. Any text
  can be loaded, so a program written in the Workshop's editor runs too.

## Graphics

The window opens with the text only. The first statement that draws opens
the graphics panel above the text, 150 pixels high: a program that doesn't
draw never sees it. 0,0 is the top left of the panel.

The statements are those of EhBASIC for EASy68K, with Davison's code for
them (see its
[language reference](https://philpem.me.uk/leeedavison/68k/simbasic/language.html)):

| Statement | Draws |
| --- | --- |
| `MOVE x,y` | nothing; moves the pen to x,y |
| `LINE x,y` | a line from the pen to x,y |
| `LINE x1,y1,x2,y2` | a line from x1,y1 to x2,y2 |
| `POINT x,y` | the pixel at x,y |
| `RECT x1,y1,x2,y2` | a rectangle with those corners |
| `ELLIPSE x1,y1,x2,y2` | the ellipse in that rectangle |
| `RECTF`, `ELLIPSEF` | the same, filled |
| `SIZE n` | sets the pen's width, 1 to 255 (0 is 1) |
| `MODE n` | sets the draw mode, 0 to 15 (4, the colour, at the start) |

`LINE`, `POINT`, `RECT` and `ELLIPSE` take a line colour after their
coordinates, and `RECTF` and `ELLIPSEF` a line colour and a fill colour;
`LINE c` alone sets the line colour. The function `POINT(x,y)` gives the
colour of a pixel, from 0,0 to 719,363, and 0 outside.

The Lisa's screen is black on white, and EASy68K's is colour on black. So
colour 0, EASy68K's background, is white here, and any other colour is black.
`POINT()` gives 1 for black and 0 for white. The 16 draw modes do what the
reference says with those two colours: 14 (exclusive OR) inverts what it
draws over.

Not there: `FILL` (QuickDraw has no flood fill), and `CLS` and `CURSOR`, which
in EASy68K are for its text screen.

## Building it

The build needs GNU `make` (3.81, the one macOS has, or later), `bash`, `git`,
`go`, `curl`, `shasum` and `python3`. `make` runs these steps, each a target
of its own:

- `make fetch`: clones izlisa at a pinned commit and builds it, and downloads
  Apple's diskettes from a [Bitsavers](https://bitsavers.org/bits/Apple/Lisa/)
  mirror, checked against `SHA256SUMS`.
- `make workshop`: installs the Workshop 3.0 on a blank 10 MB ProFile, with
  the installer of its diskette 1.
- `make office`: installs the Office System 3.1 on another one.
- `make build`: the Workshop assembles EhBASIC, compiles the Pascal program
  around it, links them with QuickPort and writes the tool on a diskette:
  `out/workshop.dc42`.
- `make diskette`: the Office System makes the diskette's catalog, then the
  boot blocks the Workshop wrote are blanked: `out/EhBASIC.dc42`.
- `make profile`: the Office System starts from a copy of its ProFile with the
  diskette in the drive, and the tool and its paper are dragged onto the
  ProFile, as a user installs them: `out/EhBASIC.image`.

The first `make` takes a few minutes, and each build after that about one.
Other targets are:

- `make test`: opens the tool from the diskette in the Office System and runs
  a BASIC program that checks BASIC and its graphics, and SAVEs itself; the
  build then checks what it saved and drew. The window is in `out/test.png`.
  It also boots the diskette alone (`out/test-boot.png`), and starts
  `out/EhBASIC.image` and runs and saves a program in EhBASIC from it
  (`out/test-profile.png`).
- `make help` lists the targets.
- `make clean` removes `out/`, everything made.
- `make distclean` also removes what was fetched: `fetched/`.

## How it works

QuickPort is Apple's library for bringing text programs to the Office System:
the tool's window is a terminal, and the program writes and reads text as it
would on a console. It comes on diskette 9 of the Workshop, with its samples.

- `scripts/host/ehbasic2lisa.py` converts EhBASIC to the syntax of the
  Workshop's assembler. It puts `src/lisa.s`, the Lisa side (start, terminal,
  `LOAD` and `SAVE`, the calls to the graphics), where the CP/M-68K code of the
  original was, and adds the graphics statements from EhBASIC for EASy68K.
  The script lists each change it makes.
- `src/main.pas` is the main program: a data segment for BASIC's memory, the
  terminal and the files for it, and the graphics, with QuickDraw. It opens
  the graphics panel on the first drawing by calling QuickPort's and the
  ToolKit's own units, whose interfaces come in `QPlib.Obj` and `TKLIB.Obj`.
- `scripts/exec/BASIC-MAKE.TEXT` is the Workshop exec file that builds the
  tool, as Apple's `QP/Make` on diskette 9 does, and writes it on a diskette.
  `src/tooldisk.pas` then writes the tool's name into the file's label and
  makes its icon, drawn by `scripts/host/mkicon.py`.
- `scripts/izlisa/` has the scripts that drive the emulator: the installs of
  the Workshop and the Office System, the build, the catalog, the install of
  EhBASIC on the ProFile and the tests. `scripts/host/` has the tools that
  read and write the Lisa's disks.

The tool number is 6800. Another tool with the same number on the same disk
would clash with this one.

## Licenses

- EhBASIC (`third_party/ehbasic`) is Copyright (C) 2002-12 by Lee Davison,
  and "may be freely distributed for personal use only. All commercial rights
  are reserved." It is not open source. The tool diskette contains it, so it
  can be passed on for personal use only.
- EhBASIC for EASy68K (`third_party/ehbasic-easy68k`) asks that what is
  derived from it says so: this BASIC is Derived from EhBASIC.

No Apple code or data is part of this project: the Workshop and the Office
System are downloaded from Bitsavers when it is built. `out/EhBASIC.image`
contains the Office System 3.1, so it is Apple's software as much as it is
this project's.

## References

- [Enhanced 68k BASIC](https://philpem.me.uk/leeedavison/68k/ehbasic/index.html),
  Lee Davison's page, with the
  [language reference](https://philpem.me.uk/leeedavison/68k/ehbasic/language.html)
- [EhBASIC for EASy68K](https://philpem.me.uk/leeedavison/68k/simbasic/index.html),
  with its [language reference](https://philpem.me.uk/leeedavison/68k/simbasic/language.html)
  and [source](https://philpem.me.uk/leeedavison/68k/simbasic/source.zip), for
  the [EASy68K](http://www.easy68k.com/) simulator
- Ignacio Teira's [CP/M-68K for the Atari ST](https://github.com/teiram/atari-st-cpm),
  where the EhBASIC 3.52 source comes from (`ports/ehbasic`)
- The [Workshop 3.0 diskettes](https://bitsavers.org/bits/Apple/Lisa/workshop_3.0/)
  and the [Office System 3.x diskettes](https://bitsavers.org/bits/Apple/Lisa/office_3.x/)
- The [Workshop 3.0 manuals](https://bitsavers.org/pdf/apple/lisa/workshop_3.0/):
  the Lisa Workshop User's Guide, the Lisa Pascal 3.0 Reference Manual and
  the Pascal System Software
- The [ToolKit 3.0 manuals](https://bitsavers.org/pdf/apple/lisa/toolkit_3.0/),
  for Clascal and the ToolKit's panels
