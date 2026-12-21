PROGRAM ToolDisk;

(* Finishes the tool on the diskette in the drive, as Apple's "Tool
  Install" (TKIN) would, but without a catalog: the Desktop makes the
  diskette's the first time it is inserted.

  -LOWER-{T6800}obj gets the file label the Desktop Manager's LabelIO writes
  (APDM/GLOBALS), where the Desktop finds the tool's name when it makes a
  catalog.

  -LOWER-{T6800}icon is made from the hex digits of BASIC/ICON.TEXT
  (scripts/host/mkicon.py): the font with the tool's icon. *)

USES
    {$U SysCall.Obj} SysCall;

CONST
    labelVersion = 2;
    toolKind     = 24;          { LIBFC/FILERCOMM }
    nullInt2     = -32768;
    toolPath     = '-LOWER-{T6800}obj';
    iconPath     = '-LOWER-{T6800}icon';
    hexPath      = 'BASIC/ICON.TEXT';
    toolName     = 'EhBASIC';

TYPE
    { as LabelFmt in APDM/GLOBALS, with QuickDraw's Rect as its integers }
    LabelFmt = RECORD
        version:   INTEGER;
        name:      STRING[63];
        kind:      INTEGER;
        toolOnly:  BOOLEAN;     { TRUE: does not support documents }
        multiDoc:  BOOLEAN;
        windTop, windLeft, windBottom, windRight: INTEGER;
        split:     INTEGER;
        totalSize: LONGINT;
        parentID:  LONGINT;
        END;

VAR
    rec:    LabelFmt;
    path:   Pathname;
    err:    INTEGER;
    actual: LONGINT;
    hex:    TEXT;
    line:   STRING[80];
    buf:    PACKED ARRAY [0..4095] OF 0..255;
    count:  INTEGER;
    i:      INTEGER;
    refnum: INTEGER;


FUNCTION Digit(c: CHAR): INTEGER;
BEGIN
    IF c >= 'A' THEN
        Digit := ORD(c) - ORD('A') + 10
    ELSE
        Digit := ORD(c) - ORD('0');
END;


BEGIN
    WITH rec DO
        BEGIN
        version := labelVersion;
        name := toolName;
        kind := toolKind;
        toolOnly := FALSE;
        multiDoc := FALSE;
        windTop := 40;
        windLeft := 20;
        windBottom := 330;
        windRight := 700;
        split := nullInt2;
        totalSize := 0;
        parentID := 1;          { idDisk }
        END;
    path := toolPath;
    Write_Label(err, path, ORD(@rec), SIZEOF(rec), actual);
    WRITELN('Label of ', path, ': error ', err:1, ', ', actual:1, ' bytes.');

    count := 0;
    RESET(hex, hexPath);
    WHILE NOT EOF(hex) DO
        BEGIN
        READLN(hex, line);
        i := 1;
        WHILE i < LENGTH(line) DO
            BEGIN
            buf[count] := Digit(line[i]) * 16 + Digit(line[i + 1]);
            count := count + 1;
            i := i + 2;
            END;
        END;
    CLOSE(hex);

    path := iconPath;
    Make_File(err, path, 0);
    Open(err, path, refnum, [dwrite]);
    IF err <= 0 THEN
        BEGIN
        Write_Data(err, refnum, ORD(@buf), count, actual, sequential, 0);
        Close_Object(i, refnum);
        END;
    WRITELN('Icon ', path, ': error ', err:1, ', ', actual:1, ' bytes.');
END.
