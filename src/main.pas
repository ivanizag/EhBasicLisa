PROGRAM EhBasicLisa;

{ EhBASIC in a window of the Lisa Office System, as a QuickPort tool.

  The QuickPort runs this program in a window with a terminal: what it
  WRITEs shows there and what it reads comes from the keyboard. This
  program makes a data segment for BASIC's RAM and calls EhBASIC
  (BASIC/EHBASIC, made from ehbasic.s), which calls PasIO back to print
  and to read the keyboard, and PasGr to draw in the window's graphics
  panel, above the text. The window opens with the text only: the
  graphics panel is opened by the first statement that draws. }

USES
    {$U TKLIB.Obj           }  UObject,
    QuickDraw,
    {$U TKLIB.Obj           }  UDraw,
                               UABC,
    {$U TK2LIB.Obj          }  UTKUniversalText,
                               UText,
                               UDialog,
    {$U SysCall.Obj         }  SysCall,
    {$U PasLibCall.Obj      }  PasLibCall,
    {$U IOSPASLIB.Obj       }  UClascal,
                               Blkiointr,
    {$U QPLIB.Obj           }  UQPPrint,
    {$U QP/Hardware.Obj     }  Hardware,
    {$U QPLIB.Obj           }  UStdTerm,
    {$U QP/UQuickPort.Obj   }  UQuickPort,
    {$U QP/UQPortGraph.Obj  }  UQPortGraph;

CONST
    ramSize = 131072;       { BASIC's RAM: a data segment of 128K }
    ramLdsn = 10;           { its logical data segment number, one the
                              ToolKit leaves free }
    opOut   = 1;            { PasIO operations }
    opIn    = 2;
    opName  = 3;
    opRead  = 4;
    opGet   = 5;
    opWrite = 6;
    opPut   = 7;
    opClose = 8;
    grSize  = 150;          { the graphics panel's height, when opened }
    grText  = 60;           { the least left to the text below it }
    copyWidth  = 720;       { the copy of the drawing: the Lisa's screen }
    copyHeight = 364;
    copyRow    = 90;        { bytes in a row of it }
    copySize   = 32760;     { its bytes, after BASIC's RAM }

    { the draw modes of MODE, 0 to 15, for the two colours: what is done
      to each pixel drawn, for colour 0 (white) and for any other (black).
      0 clear it, 1 set it, 2 leave it, 3 invert it }
    modes   = '00112233011031031220213002132332';

VAR
    config:  TQPConfigRec;
    err:     INTEGER;
    refnum:  INTEGER;
    ram:     LONGINT;
    segName: Pathname;
    name:    STRING[255];   { of the file of LOAD or SAVE }
    f:       TEXT;
    panel:   GrafPtr;       { the QuickPort's, of the graphics panel }
    modeTab: STRING[32];    { modes }
    penInk:  BOOLEAN;       { the line colour of LINE, POINT and RECT is
                              black }
    fillInk: BOOLEAN;       { the fill colour of RECTF and ELLIPSEF is }
    drawMode: INTEGER;      { of MODE }
    grShown: BOOLEAN;       { the graphics panel was opened }
    copyPort: GrafPort;     { draws in the copy }


PROCEDURE EhBasic(ram, size: LONGINT); EXTERNAL;


{ PasIO, called by BASIC (PASCALL in src/lisa.s):

  opOut: prints the character arg. BASIC ends lines with CR LF; the
         QuickPort starts a new line on CR alone, so LF is left out.
  opIn:  returns the next key, or -1 if there is none. If arg is not 0 it
         waits for one. Apple-period, which the ToolKit takes before it is a
         key and PAbortFlag tells, is CTRL-C, BASIC's break; Enter is
         Return.

  LOAD and SAVE:
  opName:  adds the character arg to the file name, or starts a new name
           if arg is -1.
  opRead:  opens the file to read; returns 0, or the error.
  opGet:   returns the next character of the file, 13 at the end of each
           line, or -1 at the end of the file.
  opWrite: makes the file, replacing one of the name; returns 0, or the
           error.
  opPut:   writes the character arg, a line end for CR; LF is left out.
  opClose: closes the file, and keeps it if it was being written.

  Names without .TEXT get it: the files are Workshop text files. }


{ the name of the file: name, with .TEXT if it has not got it }

PROCEDURE FileName(VAR path: Pathname);
VAR
    n: Pathname;
    i: INTEGER;
BEGIN
    n := name;
    FOR i := 1 TO LENGTH(n) DO
        IF (n[i] >= 'a') AND (n[i] <= 'z') THEN
            n[i] := CHR(ORD(n[i]) - 32);
    IF (LENGTH(n) < 5) OR (POS('.TEXT', n) <> LENGTH(n) - 4) THEN
        path := CONCAT(name, '.TEXT')
    ELSE
        path := name;
END;

FUNCTION PasIO(op, arg: INTEGER): INTEGER;
VAR
    ch:      CHAR;
    keycap:  Byte;
    apple, shift, option: BOOLEAN;
    c:       INTEGER;
    one:     STRING[1];
    path:    Pathname;
BEGIN
    PasIO := 0;
    IF op = opOut THEN
        BEGIN
        IF arg <> 10 THEN
            WRITE(CHR(arg));
        END
    ELSE IF op = opIn THEN
        BEGIN
        c := -1;
        IF (arg = 0) AND PAbortFlag THEN
            c := 3
        ELSE IF (arg <> 0) OR KEYPRESS THEN
            BEGIN
            VRead(ch, keycap, apple, shift, option);
            c := ORD(ch);
            IF c = 3 THEN
                c := 13;
            IF c = 0 THEN
                c := -1;
            END
        ELSE
            QPYield_CPU;
        PasIO := c;
        END
    ELSE IF op = opName THEN
        BEGIN
        IF arg < 0 THEN
            name := ''
        ELSE IF LENGTH(name) < 200 THEN
            BEGIN
            one := ' ';
            one[1] := CHR(arg);
            name := CONCAT(name, one);
            END;
        END
    ELSE IF op = opRead THEN
        BEGIN
        FileName(path);
        {$I-}
        RESET(f, path);
        PasIO := IORESULT;
        {$I+}
        END
    ELSE IF op = opGet THEN
        BEGIN
        {$I-}
        IF EOF(f) THEN
            PasIO := -1
        ELSE IF EOLN(f) THEN
            BEGIN
            READLN(f);
            PasIO := 13;
            END
        ELSE
            BEGIN
            READ(f, ch);
            PasIO := ORD(ch);
            END;
        IF IORESULT <> 0 THEN
            PasIO := -1;
        {$I+}
        END
    ELSE IF op = opWrite THEN
        BEGIN
        FileName(path);
        {$I-}
        REWRITE(f, path);
        PasIO := IORESULT;
        {$I+}
        END
    ELSE IF op = opPut THEN
        BEGIN
        {$I-}
        IF arg = 13 THEN
            WRITELN(f)
        ELSE IF arg <> 10 THEN
            WRITE(f, CHR(arg));
        {$I+}
        END
    ELSE IF op = opClose THEN
        BEGIN
        {$I-}
        CLOSE(f, LOCK);
        {$I+}
        END;
END;


{ PasGr, called by BASIC's graphics statements (GRTRAP in src/lisa.s),
  which are those of Lee Davison's EhBASIC for EASy68K. fn is the number of
  the EASy68K simulator's TRAP #15 function they called, p1 to p4 its
  parameters, x before y. They draw in the graphics panel with QuickDraw;
  the QuickPort keeps what is drawn, and draws it again when it must.

  The Lisa's screen is white with black: colour 0, EASy68K's black, its
  background, is white, and any other colour is black. Its 16 draw modes
  then come down to clearing, setting, inverting or leaving each pixel,
  which QuickDraw's pen modes do (see modes).

  80: line colour p1 (0 or 1)    81: fill colour p1
  82: pixel at p1,p2             83: returns 1 if the pixel at p1,p2 is
                                     black, else 0
  84: line from p1,p2 to p3,p4   85: line to p1,p2
  86: move to p1,p2
  87: filled rectangle, corners p1,p2 and p3,p4    88: filled ellipse in it
  90: rectangle                  91: ellipse
  92: draw mode p1, 0 to 15      93: pen size p1, 0 to 255 (0 is 1)

  Shapes take in both corners; filled ones are filled with the fill colour
  and framed with the line colour. The fill is inside the frame, which is
  as wide as the pen: each pixel is drawn once, so the draw modes that
  invert do it to the frame too. }

{ the copy of the drawing: POINT() reads it. The QuickPort draws the
  panel from its picture of what was drawn, wherever the panel is; what
  GetPixel reads in its port is not that. So every drawing is done twice,
  in the QuickPort's port and in this one, with a pen of its own, on a
  bitmap after BASIC's RAM }

PROCEDURE OpenCopy;
VAR
    bits: BitMap;
BEGIN
    OpenPort(@copyPort);
    bits.baseAddr := POINTER(ram + ramSize);
    bits.rowBytes := copyRow;
    SetRect(bits.bounds, 0, 0, copyWidth, copyHeight);
    SetPortBits(bits);
    PortSize(copyWidth, copyHeight);
    RectRgn(copyPort.visRgn, bits.bounds);
    ClipRect(bits.bounds);
    EraseRect(bits.bounds);
END;

{ sets the pen for the colour ink in the draw mode; FALSE if it draws
  nothing }

FUNCTION SetPen(ink: BOOLEAN): BOOLEAN;
VAR
    a: CHAR;
BEGIN
    a := modeTab[2 * drawMode + ORD(ink) + 1];
    SetPen := a <> '2';
    IF a = '0' THEN
        PenMode(patBic)
    ELSE IF a = '1' THEN
        PenMode(patOr)
    ELSE IF a = '3' THEN
        PenMode(patXor);
END;

{ r: the rectangle with the corners x1,y1 and x2,y2, both in it }

PROCEDURE Corners(VAR r: Rect; x1, y1, x2, y2: INTEGER);
VAR
    t: INTEGER;
BEGIN
    IF x2 < x1 THEN
        BEGIN t := x1; x1 := x2; x2 := t; END;
    IF y2 < y1 THEN
        BEGIN t := y1; y1 := y2; y2 := t; END;
    SetRect(r, x1, y1, x2 + 1, y2 + 1);
END;

{ inner: r inside the frame QuickDraw draws in it with the pen: FrameRect
  and FrameOval draw between r and it }

PROCEDURE Inside(r: Rect; VAR inner: Rect);
BEGIN
    inner := r;
    WITH thePort^.pnSize DO
        InsetRect(inner, h, v);
END;

{ does fn in thePort }

PROCEDURE Draw(fn, p1, p2, p3, p4: INTEGER);
VAR
    r, inner: Rect;
BEGIN
    CASE fn OF
        80: penInk := p1 <> 0;
        81: fillInk := p1 <> 0;
        82: BEGIN
            SetRect(r, p1, p2, p1 + 1, p2 + 1);
            IF SetPen(penInk) THEN
                PaintRect(r);
            END;
        84: BEGIN
            MoveTo(p1, p2);
            IF SetPen(penInk) THEN
                LineTo(p3, p4)
            ELSE
                MoveTo(p3, p4);
            END;
        85: IF SetPen(penInk) THEN
                LineTo(p1, p2)
            ELSE
                MoveTo(p1, p2);
        86: MoveTo(p1, p2);
        87, 90: BEGIN
            Corners(r, p1, p2, p3, p4);
            IF fn = 87 THEN
                IF SetPen(fillInk) THEN
                    BEGIN
                    Inside(r, inner);
                    PaintRect(inner);
                    END;
            IF SetPen(penInk) THEN
                FrameRect(r);
            END;
        88, 91: BEGIN
            Corners(r, p1, p2, p3, p4);
            IF fn = 88 THEN
                IF SetPen(fillInk) THEN
                    BEGIN
                    Inside(r, inner);
                    PaintOval(inner);
                    END;
            IF SetPen(penInk) THEN
                FrameOval(r);
            END;
        92: drawMode := p1;
        93: BEGIN
            IF p1 = 0 THEN
                p1 := 1;
            PenSize(p1, p1);
            END;
        OTHERWISE
            ;
    END;
END;

{ the graphics panel. QPConfig makes it, above the text panel; Panels
  takes it out of the window, leaving the text alone, if show is FALSE, and
  puts it back, grSize high, if show is TRUE, as the ToolKit does to the
  panels of a window: TPanel.Remove and TPanel.Insert. }

PROCEDURE Panels(show: BOOLEAN);
VAR
    errnum: INTEGER;
    size:   INTEGER;
    r:      Rect;
    win:    TVanWindow;
BEGIN
    Sched_Class(errnum, TRUE);
    BindDocheap;
    PushFocus;
    win := ConsTerm.window;
    win.Focus;
    IF NOT show THEN
        BEGIN
        IF win.termPanel.parentBranch <> NIL THEN
            win.graphPanel.Remove;
        END
    ELSE IF win.termPanel.parentBranch = NIL THEN
        BEGIN
        r := win.termPanel.outerRect;
        size := r.bottom - r.top - grText;
        IF size > grSize THEN
            size := grSize;
        win.termPanel.Insert(win.graphPanel, v, size, pixelsFromEdge,
                             [userCanResizeIt, windowCanResizeIt]);
        END;
    PopFocus;
    Sched_Class(errnum, FALSE);
    QPYield_CPU;
END;

FUNCTION PasGr(fn, p1, p2, p3, p4: INTEGER): INTEGER;
VAR
    port: GrafPtr;
BEGIN
    PasGr := 0;
    IF NOT grShown THEN
        IF fn IN [82, 84, 85, 87, 88, 90, 91] THEN
            BEGIN
            grShown := TRUE;
            Panels(TRUE);
            END;
    GetPort(port);
    IF fn = 83 THEN
        BEGIN
        SetPort(@copyPort);
        IF (p1 >= 0) AND (p1 < copyWidth) AND (p2 >= 0) AND (p2 < copyHeight)
        THEN
            IF GetPixel(p1, p2) THEN
                PasGr := 1;
        END
    ELSE
        BEGIN
        Draw(fn, p1, p2, p3, p4);
        SetPort(@copyPort);
        Draw(fn, p1, p2, p3, p4);
        END;
    SetPort(port);
END;


BEGIN
    WITH config DO
        BEGIN
        tosaveBuffer := TRUE;
        passApplePeriod := TRUE;
        showInputPanel := FALSE;
        twoPanels := TRUE;
        vhs := v;
        grPanelSize := -grSize;   { the graphics panel: above }
        END;
    QPConfig(config);
    Panels(FALSE);
    modeTab := modes;
    penInk := TRUE;
    fillInk := TRUE;
    drawMode := 4;
    grShown := FALSE;
    PenPat(black);
    GetPort(panel);

    segName := 'EHBASIC';
    Make_Dataseg(err, segName, ramSize + copySize, ramSize + copySize,
                 refnum, ram, ramLdsn, ds_private);
    IF err > 0 THEN
        WRITELN('There is no memory for BASIC: error ', err:1, '.')
    ELSE
        BEGIN
        OpenCopy;
        SetPort(panel);
        EhBasic(ram, ramSize);
        END;
END.
