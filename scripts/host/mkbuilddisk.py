"""
Copied from LisaCompilationScripts (scripts/host, commit cdf9583).

mkbuilddisk: makes the build disk: puts the source files, as Workshop text
files, and files copied from Apple's diskettes on a copy of a ProFile volume
the Lisa made (the Workshop install). Nothing else of the volume is changed
than what the OS would change creating the files: s-list entries, leader
pages, data pages, the allocation bitmap, the catalog B-tree and the MDDF
counts. The files already there are left as they are.

    python3 mkbuilddisk.py BASE.image SOURCE_DIR OUT.image [COPY ...]

The source files are the .TEXT files of SOURCE_DIR, with the Lisa names
and lines sourcelist.py gives them. Each COPY is DISKETTE.dc42:NAME:LISANAME,
the file NAME of a diskette copied as LISANAME, with its dates, sizes and
attributes, as the Workshop's File Manager copies it.
"""

import struct
import sys
import time

from lisavol import (
    BLOCK, FILEENTRY, HENTRY_FIELDS, HENTRY_FMT, KEY_SIZE,
    NODE_BLKS, NODE_SIZE, NODEDESC_SIZE, REDLIGHT, SENTRY_FMT, SENTRY_SIZE,
    SMALLMAP_HDR, MAPENTRY, THREADENTRY, TREE_ID, Label, Volume, key_sort,
    make_key, mkpstr, parse_record,
)
from dc42vol import DC42Volume, files as volume_files
from sourcelist import lisa_lines, source_files

TEXT_PAGE = 1024
# The fullest page the Workshop wrote on the base image still ended in two
# nulls: never fill one more than that
TEXT_SLACK = 2
# Leaves are filled to this many records, leaving room for a few inserts
LEAF_FILL = 24
MAXSMALLINDEX = 9
USERFILE = 14
CUR_FILE_VERSION = 21
UNIX_TO_LISA = 2177452800  # seconds from 1901 to 1970


def text_file(lines):
    """A Workshop text file: a header page of nulls and pages of lines, each
    ended by a CR, none across pages, the pages padded with nulls."""
    out = bytearray(TEXT_PAGE)
    page = bytearray()
    for line in lines:
        rec = line + b'\r'
        assert len(rec) <= TEXT_PAGE - TEXT_SLACK
        if len(page) + len(rec) > TEXT_PAGE - TEXT_SLACK:
            out += page + bytes(TEXT_PAGE - len(page))
            page = bytearray()
        page += rec
    if page or len(out) == TEXT_PAGE:
        out += page + bytes(TEXT_PAGE - len(page))
    return bytes(out)


class Bitmap:
    def __init__(self, vol):
        self.vol = vol
        self.bits = bytearray(vol.read_bitmap())
        self.size = vol.mddf["bitmap_size"]

    def used(self, p):
        return (self.bits[p // 8] >> (p % 8)) & 1

    def set(self, p, v):
        assert self.used(p) != v, (p, v)
        if v:
            self.bits[p // 8] |= 1 << (p % 8)
        else:
            self.bits[p // 8] &= ~(1 << (p % 8))

    def allocate(self, count, start):
        """The first run of count free pages from start, made used."""
        run = 0
        p = start
        while p < self.size:
            if self.used(p):
                run = 0
            else:
                run += 1
                if run == count:
                    first = p - count + 1
                    for q in range(first, p + 1):
                        self.set(q, 1)
                    return first
            p += 1
        raise RuntimeError("the volume is full: no %d free pages" % count)

    def write(self):
        m = self.vol.mddf
        for i in range(m["bitmap_pages"]):
            page = m["bitmap_addr"] + i
            lab, old = self.vol.read_page(page)
            new = bytearray(old)
            chunk = self.bits[i * BLOCK:(i + 1) * BLOCK]
            new[:len(chunk)] = chunk
            self.vol.write_page(page, lab, bytes(new))


def hentry_bytes(name, uid, date):
    vals = dict(
        name=mkpstr(name, 34), UID=uid, version=CUR_FILE_VERSION,
        ftype=USERFILE << 8, date_created=date, date_accessed=date,
        date_modified=date, date_backup=0, date_scavenged=0, machine_id=0,
        killed=0, safety_on=0, protected=0, master=0, close_by_OS=0,
        file_open=0, result_scavenge=0, unusedi1=0, system_type=0,
        user_type=0, user_subtype=0, build_info=bytes(8), file_portion=0,
        password=bytes(12), parentID=0, fsOverhead=1)
    return struct.pack(HENTRY_FMT, *[vals[n] for n, _ in HENTRY_FIELDS])


def file_record(name, snum, date, size, pages):
    rec = make_key(0, name) + bytes([FILEENTRY, 0])
    rec += struct.pack(">hLLllhhl", snum, date, date, size, pages * BLOCK,
                       1, 0, 0)
    assert len(rec) == 64
    return rec


class Writer:
    def __init__(self, vol):
        self.vol = vol
        self.bitmap = Bitmap(vol)
        self.slist_pages = {}
        m = vol.mddf
        self.machine = m["init_machine_id"] & 0xFFFFFF
        # A UID is a high word, a count byte and the machine id: the new ones
        # start after the highest word on the volume, so none repeats
        highs = [struct.unpack(">l", m["volid"][:4])[0]]
        for snum, (hint, _faddr, _size, _ver) in enumerate(vol.slist()):
            if hint > 0 and vol.read_page(hint)[0].fileid == (-snum) & 0xFFFF:
                highs.append(struct.unpack(">l", vol.hints(hint)["UID"][:4])[0])
        self.uid_hi = max(highs) + 1
        self.uid_count = 0x10
        self.date = m["DT_created"] + 3600
        self.new_pages = 0      # pages taken from the free count
        self.new_overhead = 0   # of them, the file system's own
        self.files = 0
        self.next_snum = m["empty_file"]

    # ---------------------------------------------------------- s-list

    def _slist_page(self, snum):
        m = self.vol.mddf
        page = m["slist_addr"] + snum // m["slist_packing"]
        if page not in self.slist_pages:
            lab, d = self.vol.read_page(page)
            self.slist_pages[page] = (lab, bytearray(d))
        return page, (snum % m["slist_packing"]) * SENTRY_SIZE

    def slist_get(self, snum):
        page, off = self._slist_page(snum)
        return struct.unpack_from(SENTRY_FMT, self.slist_pages[page][1], off)

    def slist_set(self, snum, entry):
        page, off = self._slist_page(snum)
        struct.pack_into(SENTRY_FMT, self.slist_pages[page][1], off, *entry)

    def new_snum(self):
        m = self.vol.mddf
        s = self.next_snum
        while s <= m["maxfiles"]:
            if self.slist_get(s)[0] == 0:
                self.next_snum = s + 1
                return s
            s += 1
        raise RuntimeError("no free s-list entries")

    def uid(self):
        self.uid_count += 1
        if self.uid_count > 0xFF:
            self.uid_count = 0x10
            self.uid_hi += 1
        return struct.pack(">lL", self.uid_hi,
                           (self.uid_count << 24) | self.machine)

    # ----------------------------------------------------------- files

    def add_file(self, name, content, size=None, hentry=None, tail=None):
        """A file of content, padded to pages; size is its logical size, all
        of it by default. hentry and tail are the raw hints and the catalog
        record after the s-file number of a file it copies, else those of a
        new Workshop text file."""
        size = len(content) if size is None else size
        npages = -(-len(content) // BLOCK)
        content = content + bytes(npages * BLOCK - len(content))
        assert npages and (npages - 1) * BLOCK < size <= npages * BLOCK
        snum = self.new_snum()
        start = self.vol.mddf["freestart"]
        first = self.bitmap.allocate(1 + npages, start)
        leader, data0 = first, first + 1
        version = 0

        # The data pages, chained by their labels
        for i in range(npages):
            used = BLOCK if i + 1 < npages else size - i * BLOCK
            lab = Label(version=version, flags=0, fileid=snum,
                        dataused=used, abspage=data0 + i, relpage=i,
                        fwdlink=data0 + i + 1 if i + 1 < npages else REDLIGHT,
                        bkwdlink=data0 + i - 1 if i > 0 else REDLIGHT)
            self.vol.write_page(data0 + i, lab,
                                content[i * BLOCK:(i + 1) * BLOCK])

        # The leader: the hints, and the small file map at its offset
        m = self.vol.mddf
        page = bytearray(BLOCK)
        if hentry is None:
            h = hentry_bytes(name, self.uid(), self.date)
        else:
            h = bytearray(hentry)
            h[0:34] = mkpstr(name, 34)
            h[34:42] = self.uid()
            h = bytes(h)
        page[m["hentry_offset"]:m["hentry_offset"] + len(h)] = h
        off = m["smallmap_offset"]
        struct.pack_into(SMALLMAP_HDR, page, off, npages, MAXSMALLINDEX,
                         1 if npages else 0)
        if npages:
            struct.pack_into(MAPENTRY, page, off + 8, data0, npages)
        lab = Label(version=version, flags=0x0100, fileid=(-snum) & 0xFFFF,
                    dataused=0, abspage=leader, relpage=0,
                    fwdlink=REDLIGHT, bkwdlink=REDLIGHT)
        self.vol.write_page(leader, lab, bytes(page))

        self.slist_set(snum, (leader, data0, size, version))
        self.new_pages += 1 + npages
        self.new_overhead += 1
        self.files += 1
        if tail is None:
            return file_record(name, snum, self.date, size, npages)
        rec = make_key(0, name) + bytes([FILEENTRY, 0]) + \
            struct.pack(">h", snum) + tail
        assert len(rec) == 64
        return rec

    # ---------------------------------------------------------- B-tree

    def take_tree(self):
        """Takes the leaf records of the old tree, and keeps its nodes'
        pages to be the first nodes of the new one, so that no page is
        freed."""
        recs = []
        self.spare_nodes = []
        for level, node in self.vol.walk_tree():
            self.spare_nodes.append(node["page"])
            if node["kind"] == 0:
                for i in range(node["nkeys"]):
                    a, b = node["offs"][i], node["offs"][i + 1]
                    recs.append(node["data"][a:b])
        return recs

    def write_node(self, page, records, kind, prior, nxt):
        data = bytearray(NODE_SIZE)
        offs = [0]
        pos = 0
        for r in records:
            data[pos:pos + len(r)] = r
            pos += len(r)
            offs.append(pos)
        assert pos + NODEDESC_SIZE + 2 * len(offs) <= NODE_SIZE, \
            "node overflows"
        desc = NODE_SIZE - NODEDESC_SIZE
        struct.pack_into(">hllbb", data, desc, len(records), prior, nxt,
                         kind, 0)
        for i, o in enumerate(offs):
            struct.pack_into(">h", data, desc - 2 - 2 * i, o)
        for i in range(NODE_BLKS):
            lab = Label(version=0, flags=0, fileid=TREE_ID, dataused=BLOCK,
                        abspage=page + i, relpage=i,
                        fwdlink=page + i + 1 if i + 1 < NODE_BLKS
                        else REDLIGHT,
                        bkwdlink=page + i - 1 if i > 0 else REDLIGHT)
            self.vol.write_page(page + i, lab,
                                bytes(data[i * BLOCK:(i + 1) * BLOCK]))

    def alloc_node(self):
        if self.spare_nodes:
            return self.spare_nodes.pop(0)
        p = self.bitmap.allocate(NODE_BLKS, self.vol.mddf["freestart"])
        self.new_pages += NODE_BLKS
        self.new_overhead += NODE_BLKS
        return p

    def build_tree(self, records):
        records = sorted(records, key=lambda r: key_sort(r[:KEY_SIZE]))
        keys = [key_sort(r[:KEY_SIZE]) for r in records]
        assert len(set(keys)) == len(keys), "duplicate names"

        # Leaves
        groups = [records[i:i + LEAF_FILL]
                  for i in range(0, len(records), LEAF_FILL)]
        level = [(self.alloc_node(), g) for g in groups]
        kind = 0
        depth = 1
        while True:
            for i, (page, g) in enumerate(level):
                prior = level[i - 1][0] if i > 0 else REDLIGHT
                nxt = level[i + 1][0] if i + 1 < len(level) else REDLIGHT
                self.write_node(page, g, kind, prior, nxt)
            if len(level) == 1:
                root = level[0][0]
                break
            # The level above: each child's page and its low key
            up = []
            for page, g in level:
                low = g[0][:KEY_SIZE] if kind == 0 else g[0][4:4 + KEY_SIZE]
                up.append(struct.pack(">l", page) + low)
            fill = (NODE_SIZE - NODEDESC_SIZE - 2) // (KEY_SIZE + 4 + 2) - 2
            level = [(self.alloc_node(), up[i:i + fill])
                     for i in range(0, len(up), fill)]
            kind = 1
            depth += 1
        return root, depth

    # ------------------------------------------------------------ done

    def free_spare_nodes(self):
        """Old tree nodes the new tree did not take go back to the free
        pages."""
        for page in self.spare_nodes:
            for i in range(NODE_BLKS):
                self.bitmap.set(page + i, 0)
                self.vol.write_page(page + i, Label(), bytes(BLOCK))
            self.new_pages -= NODE_BLKS
            self.new_overhead -= NODE_BLKS
        self.spare_nodes = []

    def finish(self, root, depth):
        self.free_spare_nodes()
        for page, (lab, d) in self.slist_pages.items():
            self.vol.write_page(page, lab, bytes(d))
        self.bitmap.write()
        v = self.vol
        m = v.mddf
        v.set_mddf("filecount", m["filecount"] + self.files)
        v.set_mddf("empty_file", self.next_snum)
        v.set_mddf("freecount", m["freecount"] - self.new_pages)
        v.set_mddf("fs_overhead", m["fs_overhead"] + self.new_overhead)
        v.set_mddf("root_page", root)
        v.set_mddf("tree_depth", depth)
        v.write_mddf()


def copied_file(spec, cache={}):
    """(LISANAME, content, size, hentry, tail) of a COPY argument."""
    disk, name, lisaname = spec.split(":")
    if disk not in cache:
        cache[disk] = DC42Volume(disk)
    d = cache[disk]
    for node, raw in d.leaf_records():
        r = parse_record(raw)
        if r["etype"] == FILEENTRY and r["name"] == name:
            break
    else:
        raise SystemExit("%s has no %s" % (disk, name))
    hint = d.slist_entry(r["sfile"])[0]
    _, leader = d.read_page(hint)
    off = d.mddf["hentry_offset"]
    hentry = leader[off:off + struct.calcsize(HENTRY_FMT)]
    content = d.read_file(r["sfile"])
    assert len(content) == r["fsize"], (name, len(content), r["fsize"])
    return lisaname, content, r["fsize"], hentry, bytes(raw[40:64])


def main(base, srcdir, out, *copies):
    vol = Volume(base)
    w = Writer(vol)
    old = w.take_tree()
    names = set()
    for r in old:
        p = parse_record(r)
        names.add(p["name"].upper())
    records = list(old)
    total = 0

    def add(name, *a, **k):
        assert name.upper() not in names, name
        names.add(name.upper())
        records.append(w.add_file(name, *a, **k))

    for spec in copies:
        lisaname, content, size, hentry, tail = copied_file(spec)
        add(lisaname, content, size, hentry, tail)
    files = source_files(srcdir)
    for path, name in files:
        with open(path, "rb") as f:
            content = text_file(lisa_lines(f.read()))
        total += len(content)
        add(name, content)
    root, depth = w.build_tree(records)
    w.finish(root, depth)
    with open(out, "wb") as f:
        f.write(vol.raw)
    print("%d files copied, %d source files, %d bytes of text, tree depth %d,"
          " %d pages free" % (len(copies), len(files), total, depth,
                              vol.mddf["freecount"]))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
