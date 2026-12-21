"""
checkbuild: tells if the Workshop built the tool, and if the Office System
catalogued it.

    python3 checkbuild.py BUILD.image TOOL.dc42
    python3 checkbuild.py --catalog TOOL.dc42
    python3 checkbuild.py --installed PROFILE.image

The first reads the listings BASIC/MAKE left on the build disk, printing
their error lines, and checks that the tool's files are on the diskette it
wrote. The second checks that the Office System's catalog of the diskette
names the tool and its paper. The third checks that the tool's files are
on a ProFile it was installed on, and that its catalog names the tool and
its paper.

Exits with 1 if anything is missing or wrong. Needs this folder on
PYTHONPATH, as lisaget.py does.
"""
import sys

from lisaget import entries, read, text, volume

TOOL = '{T6800}'
NAME = b'EhBASIC'


def assembled(line):
    return line.split() == ['0', 'Errors']


def compiled(line):
    return 'Compilation complete - no errors found.' in line


def linked(line):
    return line.split() == ['0', 'Errors', 'detected.']


# each listing, and the test of the line it has when all went well
LISTINGS = [
    ('BASIC/ASMLIST.TEXT', assembled),
    ('BASIC/MAINLIST.TEXT', compiled),
    ('BASIC/TOOLDISKLIST.TEXT', compiled),
    ('BASIC/TOOLDISKLINK.TEXT', linked),
    ('BASIC/LINKLIST.TEXT', linked),
]

# the files of the tool on its diskette: BASIC/MAKE copies the first two,
# BASIC/TOOLDISK makes the icon
FILES = [TOOL + 'OBJ', TOOL + 'PHRASE', TOOL + 'icon']


def problem(msg):
    print('checkbuild: ' + msg)
    return False


def check_build(image, diskette):
    vol = volume(image)
    ok = True
    for name, good in LISTINGS:
        raw = read(vol, name)
        if raw is None:
            ok = problem('no %s: the build stopped before it' % name)
            continue
        lines = text(raw).split('\n')
        if not any(good(line) for line in lines):
            ok = problem('%s tells of errors:' % name)
            for line in lines:
                if '***' in line or 'Error' in line:
                    print('   ', line)
    if not ok:
        return ok
    sizes = {r['name'].upper(): r['fsize'] for r in entries(volume(diskette))}
    for name in FILES:
        if not sizes.get(name.upper()):
            ok = problem('%s has no %s' % (diskette, name))
    return ok


def check_installed(image):
    sizes = {r['name'].upper(): r['fsize'] for r in entries(volume(image))}
    ok = True
    for name in FILES:
        if not sizes.get(name.upper()):
            ok = problem('%s has no %s: the tool was not installed' %
                         (image, name))
    return check_catalog(image) and ok


def check_catalog(diskette):
    raw = read(volume(diskette), '{!CATALOG}')
    if raw is None:
        return problem('%s has no catalog' % diskette)
    ok = True
    for name in (NAME, NAME + b' Paper'):
        if name not in raw:
            ok = problem('the catalog of %s does not name %s' %
                         (diskette, name.decode()))
    return ok


def main(args):
    if len(args) == 2 and args[0] == '--catalog':
        ok = check_catalog(args[1])
    elif len(args) == 2 and args[0] == '--installed':
        ok = check_installed(args[1])
    elif len(args) == 2:
        ok = check_build(*args)
    else:
        sys.exit(__doc__)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(sys.argv[1:])
