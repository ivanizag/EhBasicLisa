# EhBASIC

Lee Davison's Enhanced BASIC 3.52 for the 68000, in the CP/M-68K version
of Ignacio Teira's Atari ST port of CP/M-68K.

- `ehbasic.s` is that source exactly as published, from
  <https://github.com/teiram/atari-st-cpm>, `ports/ehbasic/ehbasic.s` at
  commit `ec4c0e27d1c3c17e89e8b52daaa9e429efff7428`
  (SHA-256 `fb184374fc0d6004dcab304dd244c268e6fca476449917ccce3a3f0a5b283664`).
- `scripts/host/ehbasic2lisa.py` checks that hash, makes the changes the
  Lisa needs, writes it in the syntax of the Workshop's assembler and puts
  `src/lisa.s` where the CP/M code was. That script lists each change.

## License

The source carries this notice:

    Copyright(C) 2002-12 by Lee Davison. This program may be freely
    distributed for personal use only. All commercial rights are reserved.

It is not an open source license. EhBASIC may be passed on for personal
use, but not sold or used commercially. The tool diskette this project
builds contains EhBASIC, so it is under the same terms.
