"""Items: static tables (data/share/item/*.csv), the two item encodings the client uses, the bag grid and drops.

Item encodings (reversed from the client, see PROTOCOL.md "Items"):
  * stream record (LoadSuit / LoadBag entries, converter 0x4734b0 reads it, 0x4737b0 writes it), BIG-endian:
      u8 b0 (bit0 -> +0x23), u8 flags (bit0 stackable, bits1-3 option count, bits4-6 socket count, bit7 -> +0x22),
      u16 index, sockets x u16, options x {u16 id, u8 value}, [u16 stack count]
  * raw struct (0x24 bytes, the client's in-memory ITEM, LITTLE-endian), used by fixed-size messages such as
      SA_Pick 0x5020004: +0 u16 index, +4..+0xb u16 sockets[4], +0xc u16 stack count,
      +0xe + 4k {u16 option id, u8 value, pad} k<4, +0x1e u8 socket count, +0x1f u8 option count,
      +0x21 u8 stackable, +0x22 u8, +0x23 u8

Stored form (character JSON): {"i": index, "c": stack count (0 = not stackable), "s": [sockets], "o": [[id, val]]}.

Bag: 4 bags of 10 x 5 cells (ui_invenwnd.txt slotbag 319x160, 32 px cells); position byte = bag*50 + y*10 + x.
Items occupy Width x Height cells (item csv columns), anchored at their top-left cell.
"""
import csv, logging, os, random, struct

log = logging.getLogger("items")
from .paths import SHARE
BAGS, BAG_W, BAG_H = 4, 10, 5
BAG_CELLS = BAG_W * BAG_H


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


class ItemTable:
    def __init__(self):
        self.items = {}
        # exactly the tables the client loads (exe strings Item\ItemWeapon.csv etc.; item.csv / itemcostume.csv are
        # unused leftovers whose indexes collide with these)
        for fn, kind in (("itemweapon.csv", "weapon"), ("itemarmor.csv", "armor"), ("itemetc.csv", "etc"),
                         ("itemcash.csv", "cash")):
            p = os.path.join(SHARE, "item", fn)
            if not os.path.exists(p):
                continue
            with open(p, newline="", encoding="latin-1") as f:
                rd = csv.reader(f)
                h = next(rd)
                col = {k: n for n, k in enumerate(h)}
                for r in rd:
                    if not r or not r[0].strip().isdigit():
                        continue
                    g = lambda k, d="": r[col[k]] if k in col and col[k] < len(r) else d
                    idx = int(r[0])
                    self.items[idx] = dict(
                        idx=idx, name=g("Name"), kind=kind, type=_i(g("Type")), code=_i(g("Code")),
                        job=g("Job"), reqlv=_i(g("ReqLv")), price=_i(g("Price")), value=_i(g("Value")),
                        w=max(1, _i(g("Width"), 1)), h=max(1, _i(g("Height"), 1)),
                        stack=_i(g("StackNumber")), auto_stack=_i(g("AutoStack")),
                        stack_min=max(1, _i(g("StackDrop_Min"), 1)),
                        stack_max=max(1, _i(g("StackDrop_Max"), 1)),
                        # fortification chain: each +N is its own item (BeforeLevelIndex / NextLevelIndex)
                        ulv=_i(g("Level 0 Item LV")), rank=_i(g("Rank")), prev=_i(g("BeforeLevelIndex")), next=_i(g("NextLevelIndex")),
                        # socket slot eligibility (0x7905b0 / 0x65a6c0: Wear : Drop Socket 1EA..4EA Rate != 0)
                        socket_rates=(
                            _i(g("Wear : Drop Socket 1EA Rate")),
                            _i(g("Wear : Drop Socket 2EA Rate")),
                            _i(g("Wear : Drop Socket 3EA Rate")),
                            _i(g("Wear : Drop Socket 4EA Rate")),
                        ),
                        # itemcash.csv: seconds a D-shop item lasts (1296000 = 15 days), 0 = permanent
                        period=_i(g("CashItemUsePeriod")),
                        # itemcash.csv: Veteran's Amulet +0.2 EXP while worn; drop-rate bonus; EventType (Guild of Glory effect ID 1100..1120)
                        exprate=float(g("AddExpRate") or 0) if g("AddExpRate").replace(".", "", 1).isdigit() else 0.0,
                        droprate=float(g("AddDropItemRate") or 0) if g("AddDropItemRate").replace(".", "", 1).isdigit() else 0.0,
                        event_type=_i(g("EventType")))
        # item sets (drop tables): set index -> (total ratio, [(item index, ratio)])
        self.sets = {}
        with open(os.path.join(SHARE, "item", "itemset.csv"), newline="", encoding="latin-1") as f:
            rd = csv.reader(f)
            h = next(rd)
            for r in rd:
                if not r or not r[0].strip().isdigit():
                    continue
                total, n = _i(r[2]), _i(r[3])
                entries = []
                for k in range(n):
                    base = 4 + k * 5
                    if base + 1 < len(r) and _i(r[base]) > 0:
                        entries.append((_i(r[base]), _i(r[base + 1])))
                self.sets[int(r[0])] = (total or sum(e[1] for e in entries), entries)
        log.info("items: %d items, %d drop sets", len(self.items), len(self.sets))

    def get(self, idx):
        return self.items.get(idx)

    def find(self, q):
        if str(q).isdigit():
            return int(q) if int(q) in self.items else None
        q = q.lower()
        hits = [i for i, it in self.items.items() if it["name"].lower() == q] or \
               [i for i, it in sorted(self.items.items()) if q in it["name"].lower()]
        return hits[0] if hits else None

    def roll_set(self, set_idx):
        total, entries = self.sets.get(set_idx, (0, []))
        if not entries or total <= 0:
            return None
        r = random.randrange(total)
        for idx, ratio in entries:
            if r < ratio:
                return idx if idx in self.items else None
            r -= ratio
        return None


_STATUS = None


def item_status(value):
    """item/itemstatus.csv row for an itemetc Value: {status, life, hp, mp, hp_pct, mp_pct, msg} or None."""
    global _STATUS
    if _STATUS is None:
        _STATUS = {}
        path = os.path.join(SHARE, "item", "itemstatus.csv")
        if os.path.exists(path):
            with open(path, newline="", encoding="cp949", errors="replace") as f:
                for r in csv.reader(f):
                    if not r or not r[0].strip().isdigit():
                        continue
                    g = lambda k: int(float(r[k])) if len(r) > k and r[k].strip() else 0
                    _STATUS[int(r[0])] = dict(status=g(1), life=g(6), hp=g(7), mp=g(8), hp_pct=g(9), mp_pct=g(10),
                                              msg=(r[5].strip() if len(r) > 5 else ""))
    return _STATUS.get(int(value))


TABLE = None


def table():
    global TABLE
    if TABLE is None:
        TABLE = ItemTable()
    return TABLE


# ---------- item values ----------
def new_item(idx, count=None):
    it = table().get(idx)
    stackable = bool(it and it["stack"] > 0)
    c = 0
    if stackable:
        c = max(1, min(it["stack"], count if count else 1))
    return {"i": idx, "c": c, "s": [], "o": []}


def from_hex(h):
    """Old saves stored the stream record as hex."""
    b = bytes.fromhex(h)
    flags = b[1]
    idx = struct.unpack_from(">H", b, 2)[0]
    o = 4
    ns, no, st = (flags >> 4) & 7, (flags >> 1) & 7, flags & 1
    s = [struct.unpack_from(">H", b, o + 2 * k)[0] for k in range(ns)]
    o += 2 * ns
    opts = []
    for k in range(no):
        opts.append([struct.unpack_from(">H", b, o)[0], b[o + 2]]); o += 3
    c = struct.unpack_from(">H", b, o)[0] if st else 0
    return {"i": idx, "c": c, "s": s, "o": opts}


def norm(it):
    if isinstance(it, str):
        return from_hex(it)
    if isinstance(it, dict) and ("s" not in it or "o" not in it or "c" not in it):
        # a bare {"i": idx} (older saves, GM / quest grants): fill in what the item stream needs
        it.setdefault("s", []); it.setdefault("o", []); it.setdefault("c", new_item(it["i"]).get("c", 0))
    return it


def stream(it):
    it = norm(it)
    st = 1 if it.get("c") else 0
    flags = st | (min(7, len(it["o"])) << 1) | (min(4, len(it["s"])) << 4)
    b = struct.pack(">BBH", 0, flags, it["i"])
    b += b"".join(struct.pack(">H", s) for s in it["s"][:4])
    b += b"".join(struct.pack(">HB", o, v) for o, v in it["o"][:4])
    if st:
        b += struct.pack(">H", it["c"])
    return b


def raw(it):
    """0x24-byte in-memory ITEM struct (little-endian)."""
    it = norm(it)
    b = bytearray(0x24)
    struct.pack_into("<H", b, 0, it["i"])
    for k, s in enumerate(it["s"][:4]):
        struct.pack_into("<H", b, 4 + 2 * k, s)
    struct.pack_into("<H", b, 0xc, it.get("c", 0))
    for k, (o, v) in enumerate(it["o"][:4]):
        struct.pack_into("<HB", b, 0xe + 4 * k, o, v)
    b[0x1e], b[0x1f] = min(4, len(it["s"])), min(4, len(it["o"]))
    b[0x21] = 1 if it.get("c") else 0
    return bytes(b)


def unit_price(it, price):
    """Price of a stack: csv Price is per StackNumber items (0x8294b0: price * count / StackNumber)."""
    it = norm(it)
    t = table().get(it["i"])
    if t and t["stack"] and it.get("c"):
        return price * it["c"] // t["stack"]
    return price


def buy_price(it, buy_ratio=10):
    t = table().get(norm(it)["i"])
    return unit_price(it, t["price"]) * buy_ratio // 10 if t else 0


def sell_price(it, sell_ratio=3, max_sell=20000):
    """Client's sell price (0x8294b0): Price (per stack) * SellRatio / 10 * itemsellprice% / 100, capped at
    MaxSellCost * itemsellprice% / 100. Sockets pick the row, the option count the grade column."""
    from .gamedata import data
    it = norm(it)
    t = table().get(it["i"])
    if not t:
        return 0
    m = data().sell_mult(len(it.get("s") or []), len(it.get("o") or []))
    return min(unit_price(it, t["price"]) * sell_ratio // 10 * m // 100, max_sell * m // 100)


def name(it):
    it = norm(it)
    t = table().get(it["i"])
    return "%s%s" % (t["name"] if t else "item#%d" % it["i"], " x%d" % it["c"] if it.get("c") else "")


def size(it):
    t = table().get(norm(it)["i"])
    return (t["w"], t["h"]) if t else (1, 1)


def max_stack(it):
    t = table().get(norm(it)["i"])
    return t["stack"] if t else 0


def auto_stack(it):
    """Client Package::FindAutoStack (0x639800): only merges when item CSV AutoStack == 1."""
    t = table().get(norm(it)["i"])
    return bool(t and t.get("auto_stack") == 1)


# ---------- bag grid ----------
def pos_split(pos):
    return pos // BAG_CELLS, (pos % BAG_CELLS) % BAG_W, (pos % BAG_CELLS) // BAG_W


def pos_join(bag, x, y):
    return bag * BAG_CELLS + y * BAG_W + x


class Bag:
    """View over ch["bag"] = [[pos, item], ...] with footprint checks."""
    KEY, PAGES, W, H = "bag", BAGS, BAG_W, BAG_H

    def __init__(self, ch, key=None):
        if key:
            self.KEY = key
        ch.setdefault(self.KEY, [])
        self.ch = ch
        ch[self.KEY] = [[p, norm(i)] for p, i in ch[self.KEY]]
        if self.KEY == "bag":
            # the client unlocks bag pages 3/4 only with Traveler's Backpacks (LoadInfo FLAG low byte = page count,
            # 2..4, see pcdata.loadinfo / cashitems); never place anything on a page the client has locked
            self.PAGES = bag_pages(ch)

    @staticmethod
    def pos_join(b, x, y):
        return pos_join(b, x, y)

    @staticmethod
    def pos_split(pos):
        return pos_split(pos)

    @property
    def entries(self):
        return self.ch[self.KEY]

    def cells(self, pos, it):
        b, x, y = self.pos_split(pos)
        w, h = size(it)
        if b >= self.PAGES or x + w > self.W or y + h > self.H:
            return None
        return {self.pos_join(b, x + dx, y + dy) for dx in range(w) for dy in range(h)}

    def at(self, cell):
        """entry whose footprint covers this cell"""
        for e in self.entries:
            c = self.cells(e[0], e[1])
            if c and cell in c:
                return e
        return None

    def overlaps(self, pos, it, ignore=None):
        cs = self.cells(pos, it)
        if cs is None:
            return None
        return [e for e in self.entries if e is not ignore and (self.cells(e[0], e[1]) or set()) & cs]

    def free_spot(self, it):
        for b in range(self.PAGES):
            for y in range(self.H):
                for x in range(self.W):
                    p = self.pos_join(b, x, y)
                    if self.overlaps(p, it) == []:
                        return p
        return None

    def merge_target(self, it):
        """Mirror client Package::FindAutoStack (0x639800): scan in (page, y, x) order and only
        merge when AutoStack == 1 and existing + incoming <= max_stack (never split across slots)."""
        cnt = it.get("c", 0)
        if not cnt or not auto_stack(it):
            return None
        m = max_stack(it)
        if m <= 1:
            return None
        for e in sorted(self.entries, key=lambda x: x[0]):
            if e[1]["i"] == it["i"] and e[1].get("c", 0) + cnt <= m:
                return e
        return None

    def add(self, it):
        """auto-place like the client (0x827870 -> 0x639800 / 0x639120): merge whole stack if it fits
        in an existing AutoStack==1 stack, otherwise place in the first free spot.
        Returns the list of (pos, item) changed, or None when it does not fit."""
        it = dict(norm(it))
        e = self.merge_target(it)
        if e is not None:
            e[1]["c"] += it["c"]
            return [e]
        p = self.free_spot(it)
        if p is None:
            return None
        e = [p, it]
        self.entries.append(e)
        return [e]

    def remove(self, e):
        self.entries.remove(e)

    def count(self, idx):
        return sum(e[1].get("c") or 1 for e in self.entries if e[1]["i"] == idx)

    def take(self, idx, n):
        """remove n of item idx (stack-aware); returns True if enough were there"""
        if self.count(idx) < n:
            return False
        for e in list(self.entries):
            if n <= 0:
                break
            if e[1]["i"] != idx:
                continue
            c = e[1].get("c") or 1
            if c <= n:
                self.entries.remove(e); n -= c
            else:
                e[1]["c"] -= n; n = 0
        return True


class Storage(Bag):
    """NPC warehouse, ch["storage"]. ui_storagewnd.txt: 4 tabs of a 319x319 slot with 32 px cells = 10x10. The
    LoadStorage record (0x2040003, parser 0x491810) carries one u8 position split as page = pos/100,
    y = pos%100/10, x = pos%10, so only pages 0..2 fit in it."""
    KEY, PAGES, W, H = "storage", 3, 10, 10

    @staticmethod
    def pos_join(b, x, y):
        return b * 100 + y * 10 + x

    @staticmethod
    def pos_split(pos):
        return pos // 100, pos % 10, pos % 100 // 10


class PetBag(Bag):
    """Pet inventory grid (ui_petinvenwnd.txt slotbag: 320x128 with 32x32 cells = 10x4 = 40 cells).
    Position is y * 10 + x (0..39). Automatically migrates legacy list-indexed pet_bag entries."""
    KEY, PAGES, W, H = "pet_bag", 1, 10, 4

    def __init__(self, ch, key=None):
        super().__init__(ch, key)
        self._migrate_legacy()

    @staticmethod
    def pos_join(b, x, y):
        return y * 10 + x

    @staticmethod
    def pos_split(pos):
        return 0, pos % 10, pos // 10

    def _migrate_legacy(self):
        """Ensure every stored entry occupies valid non-overlapping cells in 10x4."""
        raw = list(self.entries)
        used = set()
        valid = True
        for p, it in raw:
            if not isinstance(p, int) or p < 0 or p >= self.W * self.H:
                valid = False
                break
            cs = self.cells(p, it)
            if cs is None or (cs & used):
                valid = False
                break
            used |= cs
        if valid:
            return
        self.ch[self.KEY] = []
        for _, it in raw:
            self.add(it)


def storage_pages(ch):
    return max(1, min(Storage.PAGES, int(ch.get("storage_pages", Storage.PAGES))))


def bag_pages(ch):
    return max(2, min(BAGS, int(ch.get("bag_pages", 2))))


def loadstorage_record(ch, key="storage"):
    """LoadStorage (0x2040003): u16 TotalSize (BE), then {u8 size incl. these 2 bytes, u8 position, stream item}.
    key "pet_bag" shows the pet's inventory in the same window."""
    Storage(ch, key)
    body = b""
    for p, it in ch[key]:
        s = stream(it)
        body += struct.pack(">BB", len(s) + 2, p) + s
    return struct.pack(">H", 2 + len(body)) + body


def loadbag_records(ch):
    """LoadBag (0x2040002, parser 0x48eaa0): one message per bag (the PC counts 4 of them):
    u16 TotalSize (BE), then {u8 size incl. these 2 bytes, u8 position, stream item}."""
    Bag(ch)
    out = []
    for b in range(BAGS):
        body = b""
        for p, it in ch["bag"]:
            if p // BAG_CELLS == b:
                s = stream(it)
                body += struct.pack(">BB", len(s) + 2, p) + s
        out.append(struct.pack(">H", 2 + len(body)) + body)
    return out
