# EhBASIC for EASy68K

Lee Davison's Enhanced BASIC for the EASy68K 68000 simulator, version
1.10/1.01 (25 April 2003). Derived from EhBASIC. Its graphics statements
are the ones this project's BASIC has.

- `Basic68s.x68` and `readme.txt` are the two files of Davison's
  `source.zip`, exactly as published, from his site as archived at
  <https://philpem.me.uk/leeedavison/68k/simbasic/source.zip>
  (zip SHA-256 `c555a1e58a8fc28a2c57d1b79310835be8ac7f1684fe2a6d969eb4714d7962f3`,
  `Basic68s.x68` SHA-256
  `9b425aa4a8e5acd9c46a16153d30ff7107af6866d9193469b3d2cbecec3e9e74`).
  The language reference is at
  <https://philpem.me.uk/leeedavison/68k/simbasic/language.html>.
- `scripts/host/ehbasic2lisa.py` checks that hash and takes from this file
  the code of LINE, MOVE, POINT, POINT(), RECT, RECTF, ELLIPSE, ELLIPSEF,
  MODE and SIZE, with its parameter routines. That code calls
  `src/lisa.s`'s GRTRAP where it called the simulator (`TRAP #15`), and
  its MOVE keeps X on the stack, as 3.52's expressions change d1. FILL,
  CLS, CURSOR and the rest of this file are not used.

## License

`readme.txt` carries this notice:

    EhBASIC is free but not copyright free. For non commercial use there is
    only one restriction, any derivative work should include, in any binary
    image distributed, the string "Derived from EhBASIC" and in any
    distribution that includes human readable files a file that includes
    the above string in a human readable form e.g. not as a comment in an
    HTML file.

    For commercial use please contact me, Lee Davison, at
    leeedavison@lycos.co.uk for conditions.

The tool this project builds is derived from EhBASIC: its code holds the
string "Derived from EhBASIC" (at the end of `src/lisa.s`), and this file
says so in readable form. Like the rest of EhBASIC (see
`../ehbasic/README.md`), it is for personal, non-commercial use.
