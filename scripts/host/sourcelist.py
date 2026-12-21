"""
The files of a staging folder to put on the Lisa, with their Lisa names, and
their lines as the Lisa keeps them. Used by mkbuilddisk.py.

A file NAME.TEXT is put on the Lisa as a Workshop text file, with each - of
NAME made a /: BASIC-MAIN.TEXT is BASIC/MAIN.TEXT.
"""

import os


def lisa_name(file_name):
    n = file_name.upper().replace('-', '/')
    return n[:-5] + '.' + n[-4:]


def source_files(root):
    """(path, Lisa name) of each .TEXT file under root, in a fixed order"""
    out = []
    for dirpath, dirs, files in os.walk(root):
        dirs.sort()
        for file_name in sorted(files):
            if not file_name.upper().endswith('.TEXT'):
                continue
            full = os.path.abspath(os.path.join(dirpath, file_name))
            out.append((full, lisa_name(file_name)))
    return out


def lisa_lines(raw):
    """The lines of a file: CR LF and LF are line ends as CR is, and a last
    line without an end is a line"""
    raw = raw.replace(b'\r\n', b'\r').replace(b'\n', b'\r')
    if not raw.endswith(b'\r'):
        raw += b'\r'
    return raw.split(b'\r')[:-1]
