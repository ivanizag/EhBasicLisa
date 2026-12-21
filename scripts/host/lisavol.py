"""
Copied from LisaCompilationScripts (scripts/host, commit cdf9583).

Reading and writing Lisa OS 3.0 volumes (file system version 17) on ProFile
images in the .image format: each 532-byte block whole, its 20-byte tag and
then its 512 bytes of data, in the order of the drive's block numbers.

Everything here is taken from the Lisa OS 3.0 source (LISA_OS/OS):

- The ProFile driver remaps the low four bits of each block number through
  INT1TAB (SOURCE-PROFILEASM.TEXT), so the file system's logical block L is
  the drive's block (L & ~15) | INT1TAB[L & 15].
- The file system's page p is the logical block p + firstblock (MDDF).
- The 24-byte page label (DRIVERDEFS: pagelabel) travels in the 20-byte tag
  as WRHDR writes it: bytes 0-5 as they are, then dataused with bit 15 set
  as "checksum present", abspage in 3 bytes, a checksum byte, relpage in 2
  bytes, fwdlink and bkwdlink in 3 bytes each. The checksum makes the XOR of
  all 20 tag bytes and 512 data bytes zero (RDHDR / S7).
"""

import struct

BLOCK = 512
TAG = 20
WHOLE = TAG + BLOCK
INT1TAB = [0, 5, 10, 15, 4, 9, 14, 3, 8, 13, 2, 7, 12, 1, 6, 11]
INT1INV = [INT1TAB.index(i) for i in range(16)]
REDLIGHT = -1

# File ids of the special s-files
FREE_ID, MDDF_ID, BITMAP_ID, SLIST_ID, TREE_ID = 0, 1, 2, 3, 4

KEY_SIZE = 36
NODE_BLKS = 4
NODE_SIZE = NODE_BLKS * BLOCK
NODEDESC_SIZE = 12

# Entry types (sfileio: entrytype)
EMPTYENTRY, DIRENTRY, LINKENTRY, FILEENTRY = 0, 1, 2, 3
THREADENTRY = 8


def logical_to_physical(lblock):
    return (lblock & ~15) | INT1TAB[lblock & 15]


def physical_to_logical(pblock):
    return (pblock & ~15) | INT1INV[pblock & 15]


def s24(v):
    """Sign-extend a 3-byte quantity, as RDHDR does for the links."""
    return v - (1 << 24) if v & 0x800000 else v


class Label:
    __slots__ = ("version", "flags", "fileid", "dataused", "abspage",
                 "relpage", "fwdlink", "bkwdlink", "checksummed")

    def __init__(self, version=0, flags=0, fileid=0, dataused=0, abspage=0,
                 relpage=0, fwdlink=REDLIGHT, bkwdlink=REDLIGHT):
        self.version = version
        self.flags = flags
        self.fileid = fileid
        self.dataused = dataused
        self.abspage = abspage
        self.relpage = relpage
        self.fwdlink = fwdlink
        self.bkwdlink = bkwdlink
        self.checksummed = True

    @classmethod
    def from_tag(cls, tag):
        version, flags, fileid, du = struct.unpack(">HHHH", tag[0:8])
        checksummed = bool(du & 0x8000)
        du &= 0x7FFF
        abspage = int.from_bytes(tag[8:11], "big")
        relpage = int.from_bytes(tag[12:14], "big")
        fwd = s24(int.from_bytes(tag[14:17], "big"))
        bkw = s24(int.from_bytes(tag[17:20], "big"))
        lab = cls(version, flags, fileid, du, abspage, relpage, fwd, bkw)
        lab.checksummed = checksummed
        return lab

    def to_tag(self, data):
        t = bytearray(TAG)
        struct.pack_into(">HHHH", t, 0, self.version & 0xFFFF,
                         self.flags & 0xFFFF, self.fileid & 0xFFFF,
                         (self.dataused & 0x7FFF) | 0x8000)
        t[8:11] = (self.abspage & 0xFFFFFF).to_bytes(3, "big")
        t[12:14] = (self.relpage & 0xFFFF).to_bytes(2, "big")
        t[14:17] = (self.fwdlink & 0xFFFFFF).to_bytes(3, "big")
        t[17:20] = (self.bkwdlink & 0xFFFFFF).to_bytes(3, "big")
        x = 0
        for b in t:
            x ^= b
        for b in data:
            x ^= b
        t[11] = x
        return bytes(t)

    def __repr__(self):
        return ("Label(v=%d fl=%04x fid=%d du=%d abs=%d rel=%d fwd=%d bkw=%d)"
                % (self.version, self.flags, self.fileid, self.dataused,
                   self.abspage, self.relpage, self.fwdlink, self.bkwdlink))


# ---------------------------------------------------------------- the MDDF

# (name, struct format) in order, from lisafs.h checked against the OS
MDDF_FIELDS = [
    ("fsversion", "h"), ("volid", "8s"), ("volnum", "h"),
    ("volname", "34s"), ("password", "34s"),
    ("init_machine_id", "l"), ("master_machine_id", "l"),
    ("DT_created", "L"), ("DT_copy_created", "L"), ("DT_copied", "L"),
    ("DT_scavenged", "L"), ("copy_thread", "l"),
    ("firstblock", "l"), ("lastblock", "l"), ("lastfspage", "l"),
    ("blockcount", "l"), ("blocksize", "h"), ("datasize", "h"),
    ("cluster_size", "h"), ("MDDFaddr", "l"), ("MDDFsize", "h"),
    ("bitmap_addr", "l"), ("bitmap_size", "l"), ("bitmap_bytes", "h"),
    ("bitmap_pages", "h"), ("slist_addr", "l"), ("slist_packing", "h"),
    ("slist_block_count", "h"), ("first_file", "h"), ("empty_file", "h"),
    ("maxfiles", "h"), ("hintsize", "h"), ("leader_offset", "h"),
    ("leader_pages", "h"), ("flabel_offset", "h"), ("unusedi1", "h"),
    ("map_offset", "h"), ("map_size", "h"), ("filecount", "h"),
    ("freestart", "l"), ("unusedl1", "l"), ("freecount", "l"),
    ("rootsnum", "h"), ("rootmaxentries", "h"), ("mountinfo", "h"),
    ("overmount_stamp", "8s"), ("pmem_id", "l"), ("pmem", "64s"),
    ("vol_scavenged", "h"), ("tbt_copied", "h"), ("smallmap_offset", "h"),
    ("hentry_offset", "h"), ("backup_volid", "8s"), ("flabel_size", "h"),
    ("fs_overhead", "h"), ("result_scavenge", "h"), ("boot_code", "h"),
    ("boot_environ", "h"), ("oem_id", "l"), ("root_page", "l"),
    ("tree_depth", "h"), ("node_id", "h"), ("vol_seq_no", "h"),
    ("vol_mounted", "h"),
]
MDDF_FMT = ">" + "".join(f for _, f in MDDF_FIELDS)
MDDF_SIZE = struct.calcsize(MDDF_FMT)
MDDF_OFFSETS = {}
_o = 0
for _n, _f in MDDF_FIELDS:
    MDDF_OFFSETS[_n] = _o
    _o += struct.calcsize(">" + _f)


# ------------------------------------------------------------ the s-list

SENTRY_FMT = ">lllh"  # hintaddr, fileaddr, filesize, version
SENTRY_SIZE = struct.calcsize(SENTRY_FMT)  # 14

# -------------------------------------------------------- file hints (hentry)

HENTRY_FIELDS = [
    ("name", "34s"), ("UID", "8s"), ("version", "h"), ("ftype", "h"),
    ("date_created", "L"), ("date_accessed", "L"), ("date_modified", "L"),
    ("date_backup", "L"), ("date_scavenged", "L"), ("machine_id", "l"),
    ("killed", "b"), ("safety_on", "b"), ("protected", "b"), ("master", "b"),
    ("close_by_OS", "b"), ("file_open", "b"), ("result_scavenge", "h"),
    ("unusedi1", "h"), ("system_type", "h"), ("user_type", "h"),
    ("user_subtype", "h"), ("build_info", "8s"), ("file_portion", "h"),
    ("password", "12s"), ("parentID", "h"), ("fsOverhead", "h"),
]
HENTRY_FMT = ">" + "".join(f for _, f in HENTRY_FIELDS)
HENTRY_SIZE = struct.calcsize(HENTRY_FMT)

SMALLMAP_HDR = ">lhh"  # size, max_entries, ecount
MAPENTRY = ">lh"       # address, cpages


def pstr(raw):
    """A Pascal string of the Lisa: a length byte and the characters."""
    n = raw[0]
    return raw[1:1 + n].decode("mac_roman")


def mkpstr(s, size):
    b = s.encode("mac_roman")
    out = bytearray(size)
    out[0] = len(b)
    out[1:1 + len(b)] = b
    return bytes(out)


def make_key(parent_id, name):
    """MakeKey (fsasm): length 36, parent id, the name padded with nulls to
    32 bytes, and a null terminator."""
    b = name.encode("mac_roman")
    assert len(b) <= 32, name
    return bytes([KEY_SIZE]) + struct.pack(">h", parent_id) + \
        b + bytes(32 - len(b)) + b"\0"


def _up(c):
    return c - 32 if 97 <= c <= 122 else c


def key_sort(key):
    """The order of SearchNode (fsasm): the parent id as unsigned bytes, then
    the 33 bytes of the name, with a to z upshifted, unsigned."""
    return bytes(key[1:3]) + bytes(_up(c) for c in key[3:36])


class Volume:
    def __init__(self, filename):
        self.filename = filename
        with open(filename, "rb") as f:
            self.raw = bytearray(f.read())
        assert len(self.raw) % WHOLE == 0, "not a .image file"
        self.blocks = len(self.raw) // WHOLE
        self.mddf_lblock = self._find_mddf()
        self.read_mddf()

    # -------------------------------------------------------- raw blocks

    def read_lblock(self, lblock):
        p = logical_to_physical(lblock)
        blk = self.raw[p * WHOLE:(p + 1) * WHOLE]
        return Label.from_tag(blk[:TAG]), bytes(blk[TAG:])

    def write_lblock(self, lblock, label, data):
        assert len(data) == BLOCK
        p = logical_to_physical(lblock)
        self.raw[p * WHOLE:p * WHOLE + TAG] = label.to_tag(data)
        self.raw[p * WHOLE + TAG:(p + 1) * WHOLE] = data

    def _find_mddf(self):
        for p in range(min(self.blocks, 4096)):
            tag = self.raw[p * WHOLE:p * WHOLE + TAG]
            fid = int.from_bytes(tag[4:6], "big")
            absp = int.from_bytes(tag[8:11], "big")
            if fid == MDDF_ID and absp == 0:
                return physical_to_logical(p)
        raise ValueError("no MDDF found")

    # ------------------------------------------------------------- pages

    def read_page(self, page):
        return self.read_lblock(page + self.firstblock)

    def write_page(self, page, label, data):
        self.write_lblock(page + self.firstblock, label, data)

    # -------------------------------------------------------------- MDDF

    def read_mddf(self):
        lab, data = self.read_lblock(self.mddf_lblock)
        self.mddf_label = lab
        self.mddf_raw = bytearray(data)
        vals = struct.unpack_from(MDDF_FMT, data, 0)
        self.mddf = dict(zip([n for n, _ in MDDF_FIELDS], vals))
        # The driver puts the volume after a start block of its own
        # (strt_blok), so page 0 is where the MDDF is found, not at
        # firstblock: the offset is kept as found.
        self.firstblock = self.mddf_lblock - self.mddf["MDDFaddr"]

    def set_mddf(self, name, value):
        fmt = ">" + dict(MDDF_FIELDS)[name]
        struct.pack_into(fmt, self.mddf_raw, MDDF_OFFSETS[name], value)
        self.mddf[name] = value

    def write_mddf(self):
        self.write_lblock(self.mddf_lblock, self.mddf_label,
                          bytes(self.mddf_raw))

    # ------------------------------------------------------------ bitmap

    def read_bitmap(self):
        """The allocation bitmap, a bit a page, 1 for allocated. The bit
        order is checked against the volume by check_bitmap."""
        m = self.mddf
        out = bytearray()
        for i in range(m["bitmap_pages"]):
            _, d = self.read_page(m["bitmap_addr"] + i)
            out += d
        return out[:m["bitmap_bytes"]]

    # ------------------------------------------------------------ s-list

    def slist_entry(self, snum):
        m = self.mddf
        pk = m["slist_packing"]
        page = m["slist_addr"] + snum // pk
        _, d = self.read_page(page)
        off = (snum % pk) * SENTRY_SIZE
        return struct.unpack_from(SENTRY_FMT, d, off)

    def slist(self):
        m = self.mddf
        pk = m["slist_packing"]
        out = []
        for b in range(m["slist_block_count"]):
            _, d = self.read_page(m["slist_addr"] + b)
            for i in range(pk):
                out.append(struct.unpack_from(SENTRY_FMT, d, i * SENTRY_SIZE))
        return out[:m["maxfiles"]]

    # ------------------------------------------------------------- hints

    def hints(self, hintaddr):
        _, d = self.read_page(hintaddr)
        off = self.mddf["hentry_offset"]
        vals = struct.unpack_from(HENTRY_FMT, d, off)
        h = dict(zip([n for n, _ in HENTRY_FIELDS], vals))
        h["name"] = pstr(h["name"])
        return h

    def smallmap(self, hintaddr):
        """The file map: (size in pages, max_entries of the first map page,
        every (address, cpages) entry). A map too long for the leader page
        goes on in further leader pages, chained by the label's fwdlink,
        each with a header of its own at offset 0 (see OPEN_FILE in
        LISA_OS/OS/LDLFS)."""
        lab, d = self.read_page(hintaddr)
        off = self.mddf["smallmap_offset"]
        size, maxe, ecount = struct.unpack_from(SMALLMAP_HDR, d, off)
        first_maxe = maxe
        ents = []
        while True:
            for i in range(ecount):
                ents.append(struct.unpack_from(MAPENTRY, d, off + 8 + 6 * i))
            if lab.fwdlink == REDLIGHT or sum(n for _, n in ents) >= size:
                break
            lab, d = self.read_page(lab.fwdlink)
            off = 0
            _, maxe, ecount = struct.unpack_from(SMALLMAP_HDR, d, off)
        return size, first_maxe, ents

    def read_file(self, snum):
        hint, faddr, fsize, ver = self.slist_entry(snum)
        size, maxe, ents = self.smallmap(hint)
        out = bytearray()
        rel = 0
        for addr, n in ents:
            for j in range(n):
                lab, d = self.read_page(addr + j)
                assert lab.fileid == snum, (snum, lab)
                assert lab.relpage == rel, (snum, rel, lab)
                out += d[:lab.dataused] if lab.dataused < BLOCK else d
                rel += 1
        return bytes(out[:fsize]) if fsize <= len(out) else bytes(out)

    # ------------------------------------------------------------ B-tree

    def read_node(self, page):
        data = bytearray()
        labels = []
        for i in range(NODE_BLKS):
            lab, d = self.read_page(page + i)
            labels.append(lab)
            data += d
        nkeys, prior, nxt, kind, cksum = struct.unpack_from(
            ">hllbb", data, NODE_SIZE - NODEDESC_SIZE)
        offs = [struct.unpack_from(">h", data,
                                   NODE_SIZE - NODEDESC_SIZE - 2 - 2 * i)[0]
                for i in range(nkeys + 1)]
        return dict(page=page, nkeys=nkeys, prior=prior, next=nxt,
                    kind=kind, cksum=cksum, offs=offs, data=bytes(data),
                    labels=labels)

    def walk_tree(self):
        """Yields (depth, node) in order, and checks the tree as it goes."""
        m = self.mddf
        depth = m["tree_depth"]

        def rec(page, level):
            node = self.read_node(page)
            yield level, node
            if level < depth:
                assert node["kind"] == 1, node
                for i in range(node["nkeys"]):
                    child = struct.unpack_from(">l", node["data"],
                                               node["offs"][i])[0]
                    yield from rec(child, level + 1)
            else:
                assert node["kind"] == 0, node

        yield from rec(m["root_page"], 1)

    def leaf_records(self):
        for level, node in self.walk_tree():
            if node["kind"] != 0:
                continue
            for i in range(node["nkeys"]):
                a, b = node["offs"][i], node["offs"][i + 1]
                yield node, node["data"][a:b]


def parse_record(rec):
    key = rec[:KEY_SIZE]
    parent = struct.unpack(">h", key[1:3])[0]
    name = key[3:35].split(b"\0")[0].decode("mac_roman")
    etype = rec[36]
    out = dict(parent=parent, name=name, etype=etype, size=len(rec))
    if etype == DIRENTRY:
        out["id"], out["dtc"] = struct.unpack_from(">hl", rec, 38)
    elif etype == THREADENTRY:
        out["parid"] = struct.unpack_from(">h", rec, 38)[0]
        out["myname"] = pstr(rec[40:74])
    elif etype in (FILEENTRY, LINKENTRY):
        (out["sfile"], out["dtc"], out["dtm"], out["fsize"], out["psize"],
         out["fsovrhd"], out["flags"]) = struct.unpack_from(">hLLllhh", rec, 38)
    return out
