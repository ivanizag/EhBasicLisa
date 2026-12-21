# EhBASIC as a tool of the Lisa Office System, built as a developer of 1984
# would have: with Apple's Lisa Workshop 3.0, in the izlisa emulator. `make`
# runs every step that is out of date:
#
#   fetch     clones izlisa at a pinned commit and builds it, and downloads
#             Apple's diskettes from Bitsavers, checked against SHA256SUMS:
#             Workshop 3.0 1-6, 8 (the ToolKit libraries) and 9 (QuickPort),
#             and Office System 3.1 1-5
#   workshop  installs the Workshop from its diskettes on a blank 10 MB
#             ProFile: out/checkpoints/workshop.image
#   office    installs the Office System from its diskettes on another:
#             out/checkpoints/office.image
#   build     the tool, built by the Workshop and written by it on a
#             diskette: out/workshop.dc42. BASIC/MAKE (scripts/exec)
#             assembles EhBASIC, converted for the Workshop with the
#             graphics of EhBASIC for EASy68K (scripts/host/ehbasic2lisa.py),
#             compiles src/main.pas and links them with QuickPort;
#             scripts/host/checkbuild.py reads the listings and checks the
#             diskette
#   diskette  out/EhBASIC.dc42: that diskette after the Office System has
#             made its catalog, as it does when a diskette has none, and
#             put it away, without the boot blocks the Workshop wrote on it
#             (scripts/host/noboot.py). Drag the EhBASIC tool from it onto
#             the ProFile
#   profile   out/EhBASIC.image: a 10 MB ProFile that starts the Office
#             System, with EhBASIC and its paper installed from the
#             diskette, as a user would by dragging them onto the ProFile
#
# Other targets:
#   test      opens the tool from the diskette in the Office System and
#             runs a program that checks BASIC and its graphics, and SAVEs
#             itself; scripts/host/checktest.py checks the results. The
#             window: out/test.png. Then boots the diskette alone, which
#             the Lisa cannot start from: out/test-boot.png. Then starts
#             out/EhBASIC.image and runs and SAVEs a program in EhBASIC
#             from it: out/test-profile.png
#   help      lists the targets
#   clean     removes out/, everything made here
#   distclean also removes what was fetched: fetched/
#
# Works with GNU make 3.81: a recipe that needs one shell for several
# commands (a cd) joins them with ; and \, and -e and pipefail come with
# SHELL

SHELL := /bin/bash -eo pipefail
.DELETE_ON_ERROR:
.NOTPARALLEL:
.SUFFIXES:

IZLISA_REPO   := https://github.com/ivanizag/izlisa.git
IZLISA_COMMIT := 26d3d00391fd950c7ca2d13fb093653255241750
MIRROR ?= https://bitsavers.mirrorservice.org/bits/Apple/Lisa
OFFICE_ARCHIVE := Lisa_Office_System_3.1.7z

R     := $(CURDIR)
O     := $(R)/fetched/originals
IZLISA := $(R)/fetched/repositories/izlisa
IZLISA_PIN := $(IZLISA)/.git/pinned-$(IZLISA_COMMIT)
OUT   := $(R)/out
EMU   := $(OUT)/bin/izlisa-headless
UN7Z  := $(OUT)/bin/un7z
C     := $(OUT)/checkpoints
W     := $(OUT)/work
STAGE := $(OUT)/stage
P     := $(R)/scripts/izlisa
H     := $(R)/scripts/host
PY    := PYTHONPATH=$(H) python3
# script FILE: a scripts/izlisa/ emulator script as one -script argument
script = "$$(tr '\n' ' ' < $(P)/$(1))"
# a blank ProFile of 10 MB: 19,456 blocks of 532 bytes
BLANK_PROFILE = head -c 10350592 /dev/zero >
# has DISK NAME...: fails unless the disk has each file
has = for f in $(2); do $(PY) $(H)/lisaget.py $(1) | grep -qi "  $$f$$" \
  || { echo "$(1) has no $$f" >&2; exit 1; }; done

WS     := $(foreach n,1 2 3 4 5 6,$(O)/688-00$(shell echo $$((35+$(n))))_Pascal_Workshop_3.0_$(n).dc42)
WS8    := $(O)/688-0043_Pascal_Workshop_3.0_8.dc42
WS9    := $(O)/688-0044_Pascal_Workshop_3.0_9.dc42
OFFICE := $(O)/682-0096-B_Office_System_3.1_1.dc42 \
  $(O)/682-0097-B_Office_System_3.1_2.dc42 \
  $(O)/682-0097-B_Office_System_3.1_3.dc42 \
  $(O)/682-0099-B_Office_System_3.1_4.dc42 \
  $(O)/682-0100-B_Office_System_3.1_5.dc42
# Lee Davison's EhBASIC for EASy68K, for its graphics statements
EASY68K := $(R)/third_party/ehbasic-easy68k/Basic68s.x68
WORKSHOP := $(C)/workshop.image
INSTALLED := $(C)/office.image

# What the build takes from Workshop diskettes 8 and 9, DISKETTE:NAME:LISANAME
COPIES := $(WS8):TKLIB.Obj:TKLIB.OBJ $(WS8):TK2LIB.Obj:TK2LIB.OBJ \
  $(WS9):QPlib.Obj:QPLIB.OBJ $(WS9):QP/UQuickPort.Obj:QP/UQUICKPORT.OBJ \
  $(WS9):QP/Hardware.Obj:QP/HARDWARE.OBJ \
  $(WS9):QP/UQPortGraph.Obj:QP/UQPORTGRAPH.OBJ $(WS9):QP/PHRASE:QP/PHRASE
# The files of the build, on the build disk as BASIC/<name>
STAGED := $(STAGE)/BASIC-EHBASIC.TEXT $(STAGE)/BASIC-MAIN.TEXT \
  $(STAGE)/BASIC-TOOLDISK.TEXT $(STAGE)/BASIC-ICON.TEXT \
  $(STAGE)/BASIC-MAKE.TEXT
DISKTOOLS := $(H)/lisavol.py $(H)/dc42vol.py $(H)/lisaget.py

.PHONY: all fetch workshop office build diskette profile test clean distclean help
all: diskette profile
fetch: $(EMU) $(WS) $(WS8) $(WS9) $(OFFICE)
workshop: fetch $(WORKSHOP)
office: fetch $(INSTALLED)
build: fetch $(OUT)/workshop.dc42
diskette: fetch $(OUT)/EhBASIC.dc42
profile: fetch $(OUT)/EhBASIC.image
help:
	@sed -n '1,/^$$/s/^# \{0,1\}//p' $(R)/Makefile
clean:
	rm -rf $(OUT)
distclean: clean
	rm -rf $(R)/fetched

$(O) $(C) $(W) $(STAGE):
	mkdir -p $@

# ---- fetch

$(IZLISA_PIN):
	[ -d $(IZLISA)/.git ] || git clone -q $(IZLISA_REPO) $(IZLISA)
	git -C $(IZLISA) cat-file -e $(IZLISA_COMMIT)^{commit} 2>/dev/null || git -C $(IZLISA) fetch -q origin
	git -C $(IZLISA) checkout -q $(IZLISA_COMMIT)
	touch $@

$(EMU): $(IZLISA_PIN)
	cd $(IZLISA) && go build -o $@ ./frontend/headless

$(UN7Z): $(H)/un7z/main.go $(H)/un7z/go.mod $(H)/un7z/go.sum
	cd $(H)/un7z && go build -o $@ .

# keep a fetched file FILE.part as FILE if SHA256SUMS has its hash
keep = [ "$$(shasum -a 256 < $@.part | cut -d' ' -f1)" = \
  "$$(grep ' $(notdir $@)$$' $(R)/SHA256SUMS | cut -d' ' -f1)" ] && mv $@.part $@ \
  || { echo "$(notdir $@) is not the file SHA256SUMS expects" >&2; exit 1; }

$(O)/688-%.dc42: | $(O)
	curl -fsS -o $@.part $(MIRROR)/workshop_3.0/$(notdir $@)
	$(keep)

$(O)/$(OFFICE_ARCHIVE): | $(O)
	curl -fsS -o $@.part $(MIRROR)/office_3.x/$(notdir $@)
	$(keep)

# the Office System diskettes come in one archive; as secondary files, it and
# un7z are made only when a diskette is missing, and never deleted
.SECONDARY: $(O)/$(OFFICE_ARCHIVE) $(UN7Z)
$(O)/682-%.dc42: $(O)/$(OFFICE_ARCHIVE) | $(UN7Z)
	$(UN7Z) $< $(notdir $@) > $@.part
	$(keep)

# ---- the Workshop and the Office System, installed from their diskettes

# The Workshop installs from diskette 1, booted with Apple-2 from the boot
# menu; the emulator puts in the next diskette each time one is ejected
$(WORKSHOP): $(WS) $(P)/workshop.script $(DISKTOOLS) | $(EMU) $(C) $(W)
	cd $(W); \
	n=1; for f in $(WS); do cp $$f w$$n.dc42; n=$$((n+1)); done; \
	$(BLANK_PROFILE) w.image; \
	$(EMU) -pram "" -profile w.image -frames 3000 \
	  -script $(call script,workshop.script) -png workshop.png \
	  w1.dc42 w2.dc42 w3.dc42 w4.dc42 w5.dc42 w6.dc42 w1.dc42 | tail -1; \
	rm -f w?.dc42; \
	$(call has,w.image,Pascal.Obj Code.Obj Assembler.Obj Linker.Obj \
	  Sys1Lib.Obj IOSPasLib.Obj SysCall.Obj PasLibCall.Obj); \
	mv w.image $@

# The Office System installs from diskette 1; then it starts once, and is
# switched off
$(INSTALLED): $(OFFICE) $(P)/office.script $(DISKTOOLS) | $(EMU) $(C) $(W)
	cd $(W); \
	n=1; for f in $(OFFICE); do cp $$f o$$n.dc42; n=$$((n+1)); done; \
	$(BLANK_PROFILE) o.image; \
	$(EMU) -pram "" -profile o.image -frames 600 -floppyboot -after 9000 \
	  -script $(call script,office.script) -png office.png \
	  o1.dc42 o2.dc42 o3.dc42 o4.dc42 o5.dc42 o1.dc42 | tail -1; \
	rm -f o?.dc42; \
	$(EMU) -pram "" -profile o.image -frames 1 \
	  -script "idle=1800,100000 png=office-desktop.png power idle=1800,100000" \
	  | tee office.log | tail -1; \
	grep -q "The Lisa is off" office.log \
	  || { echo "the Office System did not switch off" >&2; exit 1; }; \
	$(call has,o.image,system.os 'shell.Office System' QPLIB.OBJ TKLIB.OBJ); \
	mv o.image $@

# ---- the tool

$(STAGE)/BASIC-EHBASIC.TEXT: $(R)/third_party/ehbasic/ehbasic.s $(EASY68K) \
  $(R)/src/lisa.s $(H)/ehbasic2lisa.py | $(STAGE)
	python3 $(H)/ehbasic2lisa.py $(R)/third_party/ehbasic/ehbasic.s $(EASY68K) \
	  $(R)/src/lisa.s $@
$(STAGE)/BASIC-MAIN.TEXT: $(R)/src/main.pas | $(STAGE)
	cp $< $@
$(STAGE)/BASIC-TOOLDISK.TEXT: $(R)/src/tooldisk.pas | $(STAGE)
	cp $< $@
$(STAGE)/BASIC-ICON.TEXT: $(H)/mkicon.py | $(STAGE)
	python3 $< $@
$(STAGE)/BASIC-MAKE.TEXT: $(R)/scripts/exec/BASIC-MAKE.TEXT | $(STAGE)
	cp $< $@

# The sources and QuickPort go on a copy of the Workshop's ProFile; the
# Workshop builds the tool and writes it on a blank diskette, then switches
# the Lisa off (about two minutes)
$(OUT)/workshop.dc42: $(STAGED) $(WORKSHOP) $(WS8) $(WS9) $(P)/build.script \
  $(H)/checkbuild.py $(H)/mkbuilddisk.py $(H)/sourcelist.py \
  $(H)/blankdc42.py $(DISKTOOLS) | $(EMU) $(W)
	cd $(W); rm -f b.image tool.dc42; \
	$(PY) $(H)/mkbuilddisk.py $(WORKSHOP) $(STAGE) b.image $(COPIES) > /dev/null; \
	$(PY) $(H)/blankdc42.py tool.dc42; \
	$(EMU) -pram "" -ram 2048 -profile b.image -frames 14000 \
	  -script $(call script,build.script) -png build.png | tail -1; \
	$(PY) $(H)/checkbuild.py b.image tool.dc42; \
	mv tool.dc42 $@

# The Office System, finding no catalog on the diskette, offers to repair
# it: Repair, then Check (the diskette was "in use"), and it makes one,
# with the tool's name from the label BASIC/TOOLDISK wrote. Switching the
# Lisa off puts the diskette away. Then its boot blocks go: booted, the
# loader the Workshop wrote stopped with system error 10735
$(OUT)/EhBASIC.dc42: $(OUT)/workshop.dc42 $(INSTALLED) $(P)/catalog.script \
  $(H)/noboot.py $(H)/blankdc42.py $(H)/checkbuild.py $(DISKTOOLS) | $(EMU) $(W)
	cd $(W); cp $(INSTALLED) los.image; cp $< tool.dc42; \
	$(EMU) -pram "" -ram 2048 -profile los.image -frames 1 \
	  -script $(call script,catalog.script) -png catalog.png | tee catalog.log | tail -1; \
	grep -q "The Lisa is off" catalog.log \
	  || { echo "the Lisa did not switch off" >&2; exit 1; }; \
	$(PY) $(H)/checkbuild.py --catalog tool.dc42; \
	$(PY) $(H)/noboot.py tool.dc42; \
	rm los.image; mv tool.dc42 $@

# The test program checks itself and SAVEs itself; then the Lisa is
# switched off, and checktest.py reads what it saved and looks at the window
# The Office System, started from a copy of its ProFile with the diskette
# in the drive, opens the diskette, and the tool and its paper are dragged
# onto the ProFile's icon: it moves them there. Switching the Lisa off puts
# the diskette away
$(OUT)/EhBASIC.image: $(OUT)/EhBASIC.dc42 $(INSTALLED) $(P)/install.script \
  $(H)/checkbuild.py $(DISKTOOLS) | $(EMU) $(W)
	cd $(W); rm -f profile.image; \
	cp $(INSTALLED) profile.image; cp $< EhBASIC.dc42; \
	$(EMU) -pram "" -ram 2048 -profile profile.image -frames 1 \
	  -script $(call script,install.script) -png install.png | tee install.log | tail -1; \
	grep -q "The Lisa is off" install.log \
	  || { echo "the Lisa did not switch off" >&2; exit 1; }; \
	$(PY) $(H)/checkbuild.py --installed profile.image; \
	rm EhBASIC.dc42; mv profile.image $@

test: diskette profile $(P)/test.script $(P)/test-profile.script $(H)/checktest.py $(DISKTOOLS) | $(W)
	cd $(W); rm -f test-window.png; \
	cp $(INSTALLED) los.image; cp $(OUT)/EhBASIC.dc42 EhBASIC.dc42; \
	$(EMU) -pram "" -ram 2048 -profile los.image -frames 1 \
	  -script $(call script,test.script) -png test-off.png | tee test.log | tail -1; \
	grep -q "The Lisa is off" test.log \
	  || { echo "the Lisa did not switch off" >&2; exit 1; }; \
	cp test-window.png $(OUT)/test.png; \
	$(EMU) -pram "" -frames 2500 -floppyboot -png $(OUT)/test-boot.png \
	  EhBASIC.dc42 | tail -1; \
	$(PY) $(H)/checktest.py los.image $(OUT)/test.png $(P)/test.script; \
	rm los.image EhBASIC.dc42; \
	cp $(OUT)/EhBASIC.image los.image; \
	$(EMU) -pram "" -ram 2048 -profile los.image -frames 1 \
	  -script $(call script,test-profile.script) -png test-off.png | tail -1; \
	$(PY) $(H)/lisaget.py los.image PTEST.TEXT - | grep -q "^10 PRINT 6\*7" \
	  || { echo "EhBASIC did not run from out/EhBASIC.image" >&2; exit 1; }; \
	echo "EhBASIC runs from out/EhBASIC.image"; \
	cp test-profile.png $(OUT)/test-profile.png; rm los.image
	@echo "out/test.png: the tool's window; out/test-boot.png: booting the diskette;" \
	  "out/test-profile.png: EhBASIC from out/EhBASIC.image"
