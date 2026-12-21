; ehBasicLisa: the Lisa side of EhBASIC, in the Workshop assembler's syntax.
; scripts/host/ehbasic2lisa.py puts this where the CP/M-68K code of the
; original was: right after the .PROC line, so the first instruction here is
; the entry point.
;
; PROCEDURE EhBasic(ram, size: LONGINT); EXTERNAL;
;
; Pascal calls it with the RAM BASIC is to use, a data segment of its own.
; BASIC's own stack is in that RAM, below ram_base. The Pascal side (PASIO)
; runs on the Lisa's stack, with Pascal's A5 and A6, all saved here at the
; start in the RAM, at the offsets of PasSP, PasA5 and PasA6.

        movem.l d3-d7/a2-a6,-(sp)       ; Pascal's registers, 40 bytes
        move.l  44(sp),d0               ; size
        movea.l 48(sp),a0               ; ram
        movea.l a0,a1                   ; clear the variables: the data
        lea     prg_strt(a0),a2         ; segment is not, and BASIC was
@1      clr.l   (a1)+                   ; made for a zeroed bss
        cmpa.l  a2,a1
        bcs.s   @1
        move.l  sp,PasSP(a0)
        move.l  a5,PasA5(a0)
        move.l  a6,PasA6(a0)
        clr.b   InWait(a0)
        move.b  #1,CCcount(a0)
        bra     LAB_COLD

; PASCALL: calls FUNCTION PasIO(op, arg: INTEGER): INTEGER with op in d0.w
; and arg in d1.w, on Pascal's stack with its A5 and A6. Returns the result
; in d0.w and keeps every other register.

PASCALL movem.l d1-d7/a0-a6,-(sp)
        move.l  sp,BasSP(a3)
        movea.l PasSP(a3),sp
        movea.l PasA5(a3),a5
        movea.l PasA6(a3),a6
        move.l  a3,-(sp)
        clr.w   -(sp)                   ; the result
        move.w  d0,-(sp)                ; op
        move.w  d1,-(sp)                ; arg
        jsr     PASIO
        move.w  (sp)+,d0
        movea.l (sp)+,a3
        movea.l BasSP(a3),sp
        movem.l (sp)+,d1-d7/a0-a6
        rts

; GRTRAP: the graphics of Lee Davison's EhBASIC for EASy68K, whose code
; calls it where it had the simulator's TRAP #15: the function in d0.w, 80
; to 93, and its parameters in d1 to d4. Calls FUNCTION PasGr(fn, p1, p2,
; p3, p4: INTEGER): INTEGER, as PASCALL calls PasIO. The colours of 80 and
; 81, 24 bits, are given as 0 or 1: the Lisa's screen is black and white.
; Returns in d0.l the colour of a pixel for 83, 1 for black and 0 for
; white, and keeps every other register.

GRTRAP  movem.l d1-d7/a0-a6,-(sp)
        cmp.w   #81,d0                  ; a colour?
        bhi.s   @1
        tst.l   d1
        sne     d1
        and.w   #1,d1
@1      move.l  sp,BasSP(a3)
        movea.l PasSP(a3),sp
        movea.l PasA5(a3),a5
        movea.l PasA6(a3),a6
        move.l  a3,-(sp)
        clr.w   -(sp)                   ; the result
        move.w  d0,-(sp)                ; fn
        move.w  d1,-(sp)                ; p1 to p4
        move.w  d2,-(sp)
        move.w  d3,-(sp)
        move.w  d4,-(sp)
        jsr     PASGR
        move.w  (sp)+,d0
        movea.l (sp)+,a3
        movea.l BasSP(a3),sp
        movem.l (sp)+,d1-d7/a0-a6
        ext.l   d0
        rts

; scan for "(", else do syntax error: Davison's POINT() uses it, 3.52 has
; not got it

LAB_1BFE moveq  #40,d0                  ; "("
        bra     LAB_SCCA

; output the character in d0.b, keeping every register. Nothing while a
; LOAD feeds the lines of a file to BASIC, which echoes them

VEC_OUT tst.b   Loading(a3)
        bne.s   @1
        movem.l d0-d1,-(sp)
        moveq   #0,d1
        move.b  d0,d1
        moveq   #1,d0
        bsr     PASCALL
        movem.l (sp)+,d0-d1
@1      rts

; input a character into d0, with the carry set; or, if there is none, d0
; zero and the carry clear. Waits for one if InWait is set: BASIC sets it
; while it reads a line.

VEC_IN  move.l  d1,-(sp)
        moveq   #0,d1
        move.b  InWait(a3),d1
        moveq   #2,d0
        bsr     PASCALL
        move.l  (sp)+,d1
        tst.w   d0
        bmi.s   @1
        tst.b   d0                      ; Z from the byte, carry clear
        ORI.b   #1,CCR                  ; carry set: there is a byte
        rts
@1      moveq   #0,d0                   ; Z set, carry clear
        rts

; the CTRL-C check, done only once every 255 statements: each check is a
; call to the QuickPort, and checking every statement made BASIC a third
; slower

LISA_CC subq.b  #1,CCcount(a3)
        bne.s   @1
        move.b  #255,CCcount(a3)
        bra     VEC_CC
@1      rts

; LOAD "name" and SAVE "name"[,range]: the program as text, in a Workshop
; text file (PasIO adds .TEXT to the name if it has not got it).
;
; LOAD does NEW and then reads the file as if its lines were typed, with
; the input vector on LOAD_IN until the end of the file, as the CP/M
; version did. SAVE does LIST with the output vector on SAVE_OUT.

VEC_LD  bsr     FILENAME
        moveq   #4,d0                   ; open to read
        bsr     PASCALL
        tst.w   d0
        bne     LAB_FCER                ; no such file
        bsr     LAB_1463                ; NEW
        lea     LOAD_IN,a1
        move.l  a1,V_INPTv(a3)
        st      Loading(a3)
        bra     LAB_127D                ; wait for lines, without "Ready"

LOAD_IN moveq   #5,d0                   ; read a byte
        bsr     PASCALL
        tst.w   d0
        bmi.s   @1
        ORI.b   #1,CCR                  ; carry set: there is a byte
        rts
@1      moveq   #8,d0                   ; the end: close the file
        bsr     PASCALL
        lea     VEC_IN,a1
        move.l  a1,V_INPTv(a3)
        sf      Loading(a3)
        bsr     LAB_147A                ; CLEAR
        bra     LAB_1274                ; warm start, "Ready"

VEC_SV  bsr     FILENAME
        bsr     LAB_GBYT                ; a range after a comma?
        beq.s   @1
        cmp.b   #44,d0                  ; ","
        bne     LAB_SNER
        bsr     LAB_IGBY
@1      moveq   #6,d0                   ; open to write
        bsr     PASCALL
        tst.w   d0
        bne     LAB_FCER                ; cannot make the file
        move.l  V_OUTPv(a3),-(sp)
        lea     SAVE_OUT,a1
        move.l  a1,V_OUTPv(a3)
        move.b  TWidth(a3),-(sp)
        clr.b   TWidth(a3)              ; lines of any length
        bsr     LAB_GBYT                ; the range again, with its flags
        bsr     LAB_LIST
        move.b  (sp)+,TWidth(a3)
        move.l  (sp)+,V_OUTPv(a3)
        moveq   #8,d0                   ; close the file
        bra     PASCALL

SAVE_OUT movem.l d0-d1,-(sp)
        moveq   #0,d1
        move.b  d0,d1
        moveq   #7,d0                   ; write a byte
        bsr     PASCALL
        movem.l (sp)+,d0-d1
        rts

; FILENAME: the string expression after LOAD or SAVE, given to PasIO a
; character at a time

FILENAME beq     LAB_SNER               ; nothing after LOAD or SAVE
        bsr     LAB_EVEX
        tst.b   Dtypef(a3)
        bpl     LAB_TMER                ; not a string
        bsr     LAB_22B6                ; d0 = length, a0 = the string
        move.w  d0,d2
        moveq   #3,d0                   ; a new name
        moveq   #-1,d1
        bsr     PASCALL
@1      subq.w  #1,d2
        bmi.s   @2
        moveq   #0,d1
        move.b  (a0)+,d1
        moveq   #3,d0                   ; a character of the name
        bsr     PASCALL
        bra.s   @1
@2      rts

; the notice of EhBASIC for EASy68K, whose graphics code is in this one, asks
; for this string in every binary made from it

        .ASCII  'Derived from EhBASIC'
