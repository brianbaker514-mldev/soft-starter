"""Minimal writer and reader for Altium .SchDoc files (binary format 5.0). Standard library only.
Coordinates are in units of 10 mil, y upwards."""
import hashlib
import struct

NAVY, MAROON, RED, GREEN, BLACK = 0x800000, 0x000080, 0x0000FF, 0x007000, 0
YELLOW = 0xB0FFFF
PURPLE = 0xC000A0  # proposed changes
SIZES = {"A3": (1, 1550, 1110), "A2": (2, 2230, 1570)}


# ---- OLE compound file -------------------------------------------------------
def ole_write(path, header, storage):
    END, FREE, FATS = 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFD
    header = header.ljust(4096, b"\0") if len(header) < 4096 else header
    pad = lambda b, n: b + b"\0" * (-len(b) % n)
    mini = pad(storage, 64)
    minifat = list(range(1, len(mini) // 64)) + [END]
    chunks = [pad(header, 512), pad(mini, 512)]
    chunks.append(struct.pack(f"<{len(minifat)}I", *minifat).ljust(512, b"\xff"))
    starts, fat, pos = [], [], 0
    for c in chunks + [b"\0" * 512]:  # last: directory
        n = len(c) // 512
        starts.append(pos)
        fat += [pos + i + 1 for i in range(n - 1)] + [END]
        pos += n
    nfat = 1
    while (pos + nfat) > nfat * 128:
        nfat += 1
    fat += [FATS] * nfat
    fat += [FREE] * (nfat * 128 - len(fat))

    def entry(name, typ, left, child, start, size):
        n = name.encode("utf-16le") + b"\0\0"
        return struct.pack("<64sHBBIII16sIQQIQ", n if name else b"", len(n) if name else 0, typ, 1, left, FREE,
                           child, b"", 0, 0, 0, start, size)
    directory = (entry("Root Entry", 5, FREE, 1, starts[1], len(mini)) + entry("FileHeader", 2, 2, FREE, starts[0], len(header))
                 + entry("Storage", 2, FREE, FREE, 0, len(storage)) + entry("", 0, FREE, FREE, 0, 0))
    head = struct.pack("<8s16sHHHHH6sIIIIIIIIII", bytes.fromhex("D0CF11E0A1B11AE1"), b"", 0x3E, 3, 0xFFFE, 9, 6, b"",
                       0, nfat, starts[3], 0, 4096, starts[2], 1, END, 0, pos)
    head += struct.pack("<108I", *([pos + 1 + i for i in range(nfat - 1)] + [FREE] * (109 - nfat)))
    with open(path, "wb") as f:
        f.write(head + b"".join(chunks) + directory + struct.pack(f"<{len(fat)}I", *fat))


def ole_read(path, name="FileHeader"):
    b = open(path, "rb").read()
    sec = lambda i: b[512 + i * 512:1024 + i * 512]
    nfat = struct.unpack_from("<I", b, 44)[0]
    fat = [v for i in struct.unpack_from(f"<{nfat}I", b, 76) for v in struct.unpack("<128I", sec(i))]
    d = sec(struct.unpack_from("<I", b, 48)[0])
    for i in range(4):
        e = d[i * 128:i * 128 + 128]
        if e[:64].decode("utf-16le").rstrip("\0") == name:
            s, size = struct.unpack_from("<IQ", e, 116)
            out = b""
            while s < 0xFFFFFFF0:
                out += sec(s)
                s = fat[s]
            return out[:size]
    raise KeyError(name)


def records(path):
    b, p, out = ole_read(path), 0, []
    while p + 4 <= len(b):
        n = struct.unpack_from("<I", b, p)[0] & 0xFFFFFF
        if not n:
            break
        out.append(dict(kv.split("=", 1) for kv in b[p + 4:p + 3 + n].decode("cp1252").split("|") if "=" in kv))
        p += 4 + n
    return out[1:]


# ---- drawing -------------------------------------------------------------------
DIRS = {0: (1, 0), 1: (0, 1), 2: (-1, 0), 3: (0, -1)}


class Sheet:
    def __init__(self, title, size="A3", number=""):
        self.title, self.style = title, SIZES[size]
        self.rec, self.n, self.owner = [], 0, None
        self.proposed, self.marked = {}, set()  # reference -> proposed value or (value, dx, dy); those already drawn
        fonts = [(10, 0), (10, 1), (18, 1), (12, 0)]
        f = "".join(f"|SIZE{i}={s}|FONTNAME{i}=Times New Roman" + (f"|BOLD{i}=T" if b else "") for i, (s, b) in enumerate(fonts, 1))
        self.rec.append(f"|RECORD=31|FONTIDCOUNT={len(fonts)}{f}|USEMBCS=T|ISBOC=T|HOTSPOTGRIDON=T|HOTSPOTGRIDSIZE=4"
                        f"|SHEETSTYLE={self.style[0]}|SYSTEMFONT=1|BORDERON=T|TITLEBLOCKON=T|SHEETNUMBERSPACESIZE=4"
                        f"|AREACOLOR=16317695|SNAPGRIDON=T|SNAPGRIDSIZE=10|VISIBLEGRIDON=T|VISIBLEGRIDSIZE=10"
                        f"|CUSTOMX=1500|CUSTOMY=950|CUSTOMXZONES=6|CUSTOMYZONES=4|CUSTOMMARGINWIDTH=20|DISPLAY_UNIT=4"
                        f"|REFERENCEZONESON=T")
        for k, v in (("Title", title), ("SheetNumber", number), ("Revision", "Proposal" if title.startswith("PROPOSED") else "Redrawn from photographs")):
            self.add(41, f"|OWNERPARTID=-1|COLOR=8388608|FONTID=1|ISHIDDEN=T|TEXT={v}|NAME={k}")

    def add(self, typ, body, own=True):
        assert all(32 <= ord(c) < 127 for c in body), body
        o = f"|OWNERINDEX={self.owner}" if self.owner is not None and own else ""
        uid = ""
        if typ in (1, 17, 25, 27, 34, 41):
            h = hashlib.sha256(f"{self.title}{len(self.rec)}".encode()).digest()
            uid = "|UNIQUEID=" + "".join(chr(65 + c % 25) for c in h[:8])
        self.rec.append(f"|RECORD={typ}{o}|INDEXINSHEET={self.n}{body}{uid}")
        self.n += 1
        return len(self.rec) - 1

    # sheet objects
    def wire(self, *p):
        c = "".join(f"|X{i}={x}|Y{i}={y}" for i, (x, y) in enumerate(p, 1))
        self.add(27, f"|OWNERPARTID=-1|LINEWIDTH=1|COLOR={NAVY}|LOCATIONCOUNT={len(p)}{c}")

    def net(self, x, y, t, col=MAROON, o=0):
        self.add(25, f"|OWNERPARTID=-1|LOCATION.X={x}|LOCATION.Y={y}" + (f"|ORIENTATION={o}" if o else "") + f"|COLOR={col}|FONTID=1|TEXT={t}")

    def pw(self, x, y, t, o=1, style=2, col=MAROON, show=True):
        self.add(17, f"|OWNERPARTID=-1|STYLE={style}" + ("|SHOWNETNAME=T" if show else "") +
                 f"|LOCATION.X={x}|LOCATION.Y={y}|ORIENTATION={o}|COLOR={col}|FONTID=1|TEXT={t}")

    def arrow(self, x, y, o=3):
        self.pw(x, y, "GND", o, 1, show=False)

    def gnd(self, x, y, o=3):
        self.pw(x, y, "GND", o, 4)

    def text(self, x, y, t, col=BLACK, font=1, just=0, o=0):
        a = "|OWNERPARTID=1" if self.owner is not None else "|OWNERPARTID=-1"
        self.add(4, f"|ISNOTACCESIBLE=T{a}|LOCATION.X={x}|LOCATION.Y={y}|COLOR={col}|FONTID={font}" +
                 (f"|JUSTIFICATION={just}" if just else "") + (f"|ORIENTATION={o}" if o else "") + f"|TEXT={t}")

    def note(self, x, y, lines, col=RED, step=14):
        for i, t in enumerate(lines):
            if t:
                self.text(x, y - i * step, t, col, 2 if i == 0 else 4)

    # component primitives (absolute coordinates)
    def begin(self, lib, x, y, desc=""):
        self.owner = None
        self.owner = self.add(1, f"|LIBREFERENCE={lib}|COMPONENTDESCRIPTION={desc}|PARTCOUNT=2|DISPLAYMODECOUNT=1|OWNERPARTID=-1"
                              f"|LOCATION.X={x}|LOCATION.Y={y}|CURRENTPARTID=1|SOURCELIBRARYNAME=*|TARGETFILENAME=*"
                              f"|AREACOLOR=11599871|COLOR=128|PARTIDLOCKED=F")

    def end(self, ref, val, rx, ry, vx, vy, col=None):
        a = f"|OWNERPARTID=-1|COLOR={NAVY if col is None else col}|FONTID=1"
        self.add(34, f"{a}|LOCATION.X={rx}|LOCATION.Y={ry}|TEXT={ref}|NAME=Designator|READONLYSTATE=1")
        self.add(41, f"{a}|LOCATION.X={vx}|LOCATION.Y={vy}|TEXT={val}|NAME=Comment")
        if ref in self.proposed:
            self.marked.add(ref)
            t, dx, dy = (self.proposed[ref], 0, 0) if isinstance(self.proposed[ref], str) else self.proposed[ref]
            self.add(41, f"|OWNERPARTID=-1|COLOR={PURPLE}|FONTID=1|LOCATION.X={vx + dx}|LOCATION.Y={vy - 11 + dy}|TEXT=PROPOSED: {t}|NAME=Proposed")
        self.rec.append(f"|RECORD=44|OWNERINDEX={self.owner}")
        self.owner = None

    def line(self, *p, w=1, col=NAVY):
        c = "".join(f"|X{i}={x}|Y{i}={y}" for i, (x, y) in enumerate(p, 1))
        self.add(6, f"|ISNOTACCESIBLE=T|OWNERPARTID={1 if self.owner is not None else -1}|LINEWIDTH={w}|COLOR={col}|LOCATIONCOUNT={len(p)}{c}")

    def poly(self, *p, col=NAVY):
        c = "".join(f"|X{i}={x}|Y{i}={y}" for i, (x, y) in enumerate(p, 1))
        self.add(7, f"|ISNOTACCESIBLE=T|OWNERPARTID={1 if self.owner is not None else -1}|LINEWIDTH=1|COLOR={col}|AREACOLOR={col}|ISSOLID=T|LOCATIONCOUNT={len(p)}{c}")

    def rect(self, x1, y1, x2, y2, fill=YELLOW, col=MAROON):
        self.add(14, f"|ISNOTACCESIBLE=T|OWNERPARTID=1|LOCATION.X={x1}|LOCATION.Y={y1}|CORNER.X={x2}|CORNER.Y={y2}"
                 f"|LINEWIDTH=1|COLOR={col}|AREACOLOR={fill}|ISSOLID=T")

    def circle(self, x, y, r, col=NAVY):
        self.add(12, f"|ISNOTACCESIBLE=T|OWNERPARTID={1 if self.owner is not None else -1}|LOCATION.X={x}|LOCATION.Y={y}|RADIUS={r}|LINEWIDTH=1|ENDANGLE=360.000|COLOR={col}")

    def pin(self, x, y, d, length, num, name="", elec=4, show=3):
        """x, y = point on the body; d = direction outwards; show: 1 name, 2 number"""
        self.add(2, f"|OWNERPARTID=1|FORMALTYPE=1|ELECTRICAL={elec}|PINCONGLOMERATE={32 | d | (8 if show & 1 else 0) | (16 if show & 2 else 0)}"
                 f"|PINLENGTH={length}|LOCATION.X={x}|LOCATION.Y={y}|NAME={name or num}|DESIGNATOR={num}")
        return x + DIRS[d][0] * length, y + DIRS[d][1] * length

    # two-pin parts: pin 1 at u = -20, pin 2 at u = +20
    def two(self, kind, ref, val, x, y, o="h", col=None, nums=("1", "2"), lay=None):
        """o: h = pin 1 left, v = pin 1 top, l = pin 1 right, u = pin 1 bottom. Diodes: pin 1 = anode."""
        T = {"h": lambda u, v: (x + u, y + v), "v": lambda u, v: (x + v, y - u),
             "l": lambda u, v: (x - u, y - v), "u": lambda u, v: (x - v, y + u)}[o]
        d1, d2 = {"h": (2, 0), "v": (1, 3), "l": (0, 2), "u": (3, 1)}[o]
        self.begin(kind, x, y)
        L = lambda *p, **k: self.line(*[T(*q) for q in p], **k)
        if kind == "RES":
            a, b = T(-10, -4), T(10, 4)
            self.rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
        elif kind in ("CAP", "CAPP"):
            L((-10, 0), (-2, 0)); L((2, 0), (10, 0)); L((-2, -7), (-2, 7), w=2); L((2, -7), (2, 7), w=2)
            if kind == "CAPP":
                L((-8, 3), (-4, 3)); L((-6, 1), (-6, 5))
        elif kind in ("DIODE", "LED", "ZENER", "TVS"):
            L((-10, 0), (-5, 0)); L((5, 0), (10, 0)); L((5, -6), (5, 6), w=2)
            self.poly(T(-5, -5), T(-5, 5), T(5, 0))
            if kind == "LED":
                L((0, 7), (5, 12)); L((5, 7), (10, 12)); L((5, 9), (5, 12), (2, 12)); L((10, 9), (10, 12), (7, 12))
            if kind == "ZENER":
                L((5, 6), (2, 6)); L((5, -6), (8, -6))
            if kind == "TVS":
                L((5, 6), (2, 8)); L((5, -6), (8, -8))
        elif kind == "XTAL":
            L((-10, 0), (-7, 0)); L((7, 0), (10, 0)); L((-7, -7), (-7, 7), w=2); L((7, -7), (7, 7), w=2)
            L((-4, -7), (-4, 7), (4, 7), (4, -7), (-4, -7))
        elif kind == "IND":
            L((-10, 0), (-8, 4), (-6, 0), (-4, 4), (-2, 0), (0, 4), (2, 0), (4, 4), (6, 0), (8, 4), (10, 0))
        elif kind == "FUSE":
            a, b = T(-10, -4), T(10, 4)
            self.rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])); L((-10, 0), (10, 0))
        elif kind in ("MOV", "NTC"):
            a, b = T(-10, -4), T(10, 4)
            self.rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])); L((-10, -9), (-6, -9), (7, 9))
        elif kind == "NO":  # contact, closes when operated
            L((-10, 0), (-6, 0), (7, 8)); L((6, 0), (10, 0))
        elif kind == "NC":  # contact, opens when operated
            L((-10, 0), (-6, 0), (8, 5)); L((6, 0), (10, 0)); L((6, 0), (6, 7))
        elif kind == "SW-PB":
            L((-10, 0), (-7, 0)); L((7, 0), (10, 0)); self.circle(*T(-5, 0), 2); self.circle(*T(5, 0), 2)
            L((-8, 5), (8, 5), w=2); L((0, 5), (0, 9))
        self.pin(*T(-10, 0), d1, 10, nums[0], show=0)
        self.pin(*T(10, 0), d2, 10, nums[1], show=0)
        off = 14 if kind == "LED" else 8
        if lay == "above":
            self.end(ref, val, x - 12, y + off, x + 8, y + off, col)
        elif lay == "below":
            self.end(ref, val, x - 10, y - 16, x + 8, y - 16, col)
        elif o in "hl":
            self.end(ref, val, x - 10, y + off, x - 10, y - 18, col)
        else:
            self.end(ref, val, x + off, y + 1, x + off, y - 10, col)

    def box(self, lib, ref, val, x, y, w, h, left=(), right=(), bottom=(), plen=20, names=True, col=None):
        """x, y = top left corner. Pins: (number, name, distance from the top or left[, electrical])"""
        self.begin(lib, x, y)
        self.rect(x, y - h, x + w, y)
        s = 3 if names else 2
        P = {}
        for p in left:
            P[p[0]] = self.pin(x, y - p[2], 2, plen, p[0], p[1], p[3] if len(p) > 3 else 4, s)
        for p in right:
            P[p[0]] = self.pin(x + w, y - p[2], 0, plen, p[0], p[1], p[3] if len(p) > 3 else 4, s)
        for p in bottom:
            P[p[0]] = self.pin(x + p[2], y - h, 3, plen, p[0], p[1], p[3] if len(p) > 3 else 4, s)
        if not names:
            for p in left:
                self.text(x + 4, y - p[2] - 5, p[0], NAVY)
            for p in right:
                self.text(x + w - 4, y - p[2] - 5, p[0], NAVY, just=2)
        self.end(ref, val, x, y + 3, x, y - h - 12, col)
        return P

    def header(self, ref, val, x, y, n, side="R", w=30, step=20, rev=False, col=None):
        nums = [str(i + 1) for i in range(n)]
        rows = [(k, k, 10 + i * step) for i, k in enumerate(nums[::-1] if rev else nums)]
        self.begin("HEADER", x, y)
        h = n * step
        self.rect(x, y - h, x + w, y)
        P = {}
        for k, _, dy in rows:
            P[k] = self.pin(x + w if side == "R" else x, y - dy, 0 if side == "R" else 2, 20, k, show=0)
            self.text(x + w // 2, y - dy - 5, k, NAVY, just=1)
        self.end(ref, val, x, y + 3, x, y - h - 12, col)
        return P

    def opto(self, ref, val, x, y, led="L", ledup=False, eup=False, col=None):
        """x, y = centre. Returns end points A, K, C, E."""
        m = 1 if led == "L" else -1
        X = lambda u: x + m * u
        self.begin("OPTO", x, y)
        self.rect(x - 30, y - 20, x + 30, y + 20)
        s = -1 if ledup else 1
        lx = X(-14)
        self.line((X(-30), y + 10), (lx, y + 10), (lx, y - 10), (X(-30), y - 10))
        self.poly((lx - 6, y + 4 * s), (lx + 6, y + 4 * s), (lx, y - 4 * s))
        self.line((lx - 6, y - 4 * s), (lx + 6, y - 4 * s), w=2)
        for dy in (0, 5):
            self.line((X(-5), y - 3 + dy), (X(3), y + 1 + dy))
            self.line((X(0), y + 1 + dy), (X(3), y + 1 + dy), (X(2), y - 2 + dy))
        self.line((X(12), y - 8), (X(12), y + 8), w=2)
        self.line((X(12), y + 4), (X(20), y + 10), (X(30), y + 10))
        self.line((X(12), y - 4), (X(20), y - 10), (X(30), y - 10))
        e = 1 if eup else -1  # emitter arrow
        self.poly((X(20), y + 10 * e), (X(15), y + 9 * e), (X(18), y + 5 * e))
        dl, dr = (2, 0) if m == 1 else (0, 2)
        up, dn = ("1", "2") if not ledup else ("2", "1")
        n = {"1": "A", "2": "K", "3": "E", "4": "C"}
        P = {n[up]: self.pin(X(-30), y + 10, dl, 10, up, n[up], show=0), n[dn]: self.pin(X(-30), y - 10, dl, 10, dn, n[dn], show=0)}
        up, dn = ("3", "4") if eup else ("4", "3")
        P[n[up]] = self.pin(X(30), y + 10, dr, 10, up, n[up], show=0)
        P[n[dn]] = self.pin(X(30), y - 10, dr, 10, dn, n[dn], show=0)
        self.end(ref, val, x - 30, y + 23, x - 30, y - 32, col)
        return P

    def bjt(self, ref, val, x, y, pnp=False, col=None):
        """NPN: base left, collector top. PNP: base right, emitter top."""
        m = -1 if pnp else 1
        self.begin("PNP" if pnp else "NPN", x, y)
        self.line((x, y - 10), (x, y + 10), w=2)
        self.line((x - m * 10, y), (x, y))
        self.line((x, y + 4), (x + m * 10, y + 10))
        self.line((x, y - 4), (x + m * 10, y - 10))
        if pnp:
            self.poly((x, y + 4), (x - 6, y + 4), (x - 3, y + 9))
        else:
            self.poly((x + 10, y - 10), (x + 7, y - 5), (x + 4, y - 10))
        self.pin(x - m * 10, y, 0 if pnp else 2, 10, "B", show=0)
        self.pin(x + m * 10, y + 10, 1, 10, "E" if pnp else "C", show=0)
        self.pin(x + m * 10, y - 10, 3, 10, "C" if pnp else "E", show=0)
        self.end(ref, val, x + 14, y + 4, x + 14, y - 8, col)

    def pmos(self, ref, val, x, y, col=None):
        """gate left (x-20, y), source top (x+10, y+20), drain bottom (x+10, y-20)"""
        self.begin("PMOS", x, y)
        self.line((x - 10, y), (x - 4, y)); self.line((x - 4, y - 10), (x - 4, y + 10), w=2); self.line((x, y - 10), (x, y + 10), w=2)
        self.line((x, y + 7), (x + 10, y + 7), (x + 10, y + 10)); self.line((x, y - 7), (x + 10, y - 7), (x + 10, y - 10))
        self.line((x, y), (x + 10, y), (x + 10, y + 7)); self.poly((x + 8, y), (x + 3, y + 3), (x + 3, y - 3))
        self.pin(x - 10, y, 2, 10, "1", "G", show=0); self.pin(x + 10, y + 10, 1, 10, "2", "S", show=0); self.pin(x + 10, y - 10, 3, 10, "3", "D", show=0)
        self.end(ref, val, x + 16, y + 2, x + 16, y - 10, col)

    def comparator(self, ref, val, x, y, plus, minus, out, col=None):
        """+ at (x-40, y+10), - at (x-40, y-10), output at (x+40, y)"""
        self.begin("LM339", x, y)
        self.line((x - 20, y + 25), (x - 20, y - 25), (x + 20, y), (x - 20, y + 25))
        self.text(x - 17, y + 5, "+", NAVY); self.text(x - 17, y - 15, "-", NAVY)
        self.pin(x - 20, y + 10, 2, 20, plus, show=2); self.pin(x - 20, y - 10, 2, 20, minus, show=2); self.pin(x + 20, y, 0, 20, out, show=2)
        self.end(ref, val, x - 5, y + 20, x - 5, y - 30, col)

    def pot(self, ref, val, x, y, col=None):
        """vertical, pin 1 top, 3 bottom, 2 = wiper on the left"""
        self.begin("RPOT", x, y)
        self.rect(x - 4, y - 10, x + 4, y + 10)
        self.poly((x - 4, y), (x - 10, y + 3), (x - 10, y - 3))
        self.pin(x, y + 10, 1, 10, "1", show=0)
        self.pin(x, y - 10, 3, 10, "3", show=0)
        self.pin(x - 10, y, 2, 10, "2", show=0)
        self.end(ref, val, x + 8, y + 1, x + 8, y - 10, col)

    # ---- connectivity, shared by the writer (junctions) and the checker ----
    def save(self, path):
        for x, y in junctions([dict(kv.split("=", 1) for kv in r.split("|") if "=" in kv) for r in self.rec]):
            self.add(29, f"|OWNERPARTID=-1|LOCATION.X={x}|LOCATION.Y={y}|COLOR=128")
        enc = lambda s: struct.pack("<I", len(s) + 1) + s.encode("cp1252") + b"\0"
        head = f"|HEADER=Protel for Windows - Schematic Capture Binary File Version 5.0|WEIGHT={len(self.rec)}"
        ole_write(path, enc(head) + b"".join(enc(r) for r in self.rec), enc("|HEADER=Icon storage"))


def geometry(recs):
    I = lambda r, k: int(r.get(k, 0))
    segs, pins, tags, comp = [], [], [], {}
    for i, r in enumerate(recs):
        t = r["RECORD"]
        if t == "34":
            comp[int(r["OWNERINDEX"])] = r["TEXT"]
        if t == "27":
            p = [(I(r, f"X{k}"), I(r, f"Y{k}")) for k in range(1, I(r, "LOCATIONCOUNT") + 1)]
            segs += list(zip(p, p[1:]))
        elif t == "2":
            d = DIRS[I(r, "PINCONGLOMERATE") & 3]
            n = I(r, "PINLENGTH")
            pins.append(((I(r, "LOCATION.X") + d[0] * n, I(r, "LOCATION.Y") + d[1] * n), int(r["OWNERINDEX"]), r["DESIGNATOR"]))
        elif t in ("17", "25"):
            tags.append(((I(r, "LOCATION.X"), I(r, "LOCATION.Y")), r["TEXT"]))
    return segs, pins, tags, comp


def on(p, s):
    (x, y), ((a, b), (c, d)) = p, s
    return (a == c == x and min(b, d) <= y <= max(b, d)) or (b == d == y and min(a, c) <= x <= max(a, c))


def junctions(recs):
    segs, pins, _, _ = geometry(recs)
    pts = {p for s in segs for p in s} | {p[0] for p in pins}
    out = []
    for p in sorted(pts):
        n = sum(1 if p in s else 2 for s in segs if on(p, s)) + sum(q[0] == p for q in pins)
        # two ends of one bent wire count as two: a real junction needs three
        if n >= 3:
            out.append(p)
    return out


def netlist(recs):
    """[(names, {'R1.1', ...})]"""
    segs, pins, tags, comp = geometry(recs)
    par = list(range(len(segs)))

    def find(i):
        while par[i] != i:
            i = par[i]
        return i
    for i, a in enumerate(segs):
        for j, b in enumerate(segs):
            if i < j and any(on(p, b) for p in a) or i < j and any(on(p, a) for p in b):
                par[find(i)] = find(j)
    nets = {}
    loose = {}

    def at(p):
        for i, s in enumerate(segs):
            if on(p, s):
                return ("w", find(i))
        return ("p", p)
    for p, o, num in pins:
        nets.setdefault(at(p), [set(), set()])[1].add(f"{comp[o]}.{num}")
    for p, t in tags:
        nets.setdefault(at(p), [set(), set()])[0].add(t)
    for i in range(len(segs)):
        nets.setdefault(("w", find(i)), [set(), set()])
    merged, out = {}, []
    for names, ps in nets.values():  # equal names on one sheet are one net
        hit = [m for m in out if m[0] & names]
        for m in hit:
            names |= m[0]; ps |= m[1]; out.remove(m)
        out.append((names, ps))
    return out
