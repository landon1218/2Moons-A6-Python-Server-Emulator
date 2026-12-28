"""Creating and removing the random options of weapons and armor (NPC job 44, A11's window, client side: a11ui/option.cpp).

  S->C 0x53a0000  open the window                0x53a0004  close it
  C->S 0x53a0001  {u8 options now, u8 has Will, u8 has Protector, pos Will, pos Protector, pos stone, pos Ruin stone, pos item,
                   pos Arrangement, 3 bytes, u32 remove}                     (pos = {u8 bag, u8 x, u8 y})
  S->C 0x53a0002  {u8 result, u8, u16 option[2], u8 percent[2], u32 DIL now}
  C->S 0x53a0003  window closed

Rules from A11's item/itemoptionupgrade.csv, one row per number of options the item has (0..3) and item level:
  * the stone: Copper, Copper, Silver, Gold Mavric.  DK items (rank 5) need a Ruin Mavric with it, Colosseum items (rank 6) a
    Colosseum Mavric.  The table also has a "high" stone, the Cho Mavric: it fails less badly and can make two options at once.
    (A11's window only takes the low one; ours takes both, else Cho Mavrics had no use.)
  * chance to succeed (50, 50, 25, 10 %), times 2 to 6 with an Alchemist's Will; DIL; what a failure costs: 0, 1 or 2 options
  * an Alchemist's Protector saves the options when it fails, an Alchemist's Arrangement takes the last option off (free, always works)
Everything put in is used up whatever happens.  The client takes the pieces and the DIL off by itself when it gets a result."""
import csv, logging, os, random, re, struct

from . import gearrolls, items as I

log = logging.getLogger("options")

MADE, MADE_TWO, REMOVED = 0, 1, 2
NO_ITEM, BAD_ITEM, NOTHING_TO_REMOVE, CANNOT, NO_DIL, BAD_USE, BAD_PLACE, BAD_STONE = 3, 4, 5, 6, 7, 8, 9, 10
FAILED = 11                                                                     # + options lost
STONE, WILL, CUT, SAFE = 0x10c, 0x10d, 0x10e, 0x10f
MAX = 4
_table = None


def table():
    """{(options, level): row}"""
    global _table
    if _table is None:
        _table = {}
        for r in csv.reader(open(os.path.join(I.SHARE, "item", "itemoptionupgrade.csv"), newline="", encoding="latin-1")):
            if len(r) >= 14 and r[0].isdigit():
                v = [int(x) for x in r[:14]]
                _table[v[0], v[1]] = dict(rate=v[2], low=v[3], low_loss=v[4:7], high=v[7], high_made=v[8:10], high_loss=v[10:13], dil=v[13])
    return _table


def code(t):
    return (t.get("type") or 0) << 8 | (t.get("code") or 0)


def gear(t):
    """Weapons and armor that can have options made (A11 client 0x891910)."""
    if not t or t["kind"] not in ("weapon", "armor") or t.get("stack") or t.get("rank") == 3:
        return False
    return not (t["kind"] == "weapon" and t.get("code") in (15, 16, 19)) and not (t["kind"] == "armor" and t.get("rank") == 4 and t.get("code") == 10)


def pvp(t):
    return t.get("rank") in (5, 6)


def row(t, options):
    return table().get((options, min(200, max(1, t.get("reqlv") or 1))))


def times(name):
    """What an Alchemist's Will multiplies the chance with: in its name ("3X", "x4"), else 2."""
    m = re.search(r"([2-9])\s*x\b|\bx\s*([2-9])", name, re.I)
    return int(m[1] or m[2]) if m else 2


def pick(weights):
    """Index drawn from chances out of 100,000."""
    return random.choices(range(len(weights)), weights=weights)[0] if sum(weights) else 0


def new_option(t, have):
    """One more option for an item that has `have`: from the option level range of that place, not the same bonus twice."""
    codes, o = I.option_table(), None
    old = {codes.get(i, {}).get("code") for i, _ in have}
    for _ in range(20):
        got = gearrolls.roll_options(t, len(have) + 1)
        if not got:
            return None
        o = got[-1]
        if codes[o[0]]["code"] not in old:
            break
    return o


class OptionMixin:
    MOD_HANDLERS = {0x53a0001: "on_option", 0x53a0003: "on_option_close"}

    def open_options(self, npc_oid):
        self.send(0x53a0000, struct.pack("<I", npc_oid) + bytes(12))

    async def on_option_close(self, p, f8):
        self.send(0x53a0004, bytes(16))

    def _option_reply(self, result, made=()):
        o = list(made) + [(0, 0)] * (2 - len(made))
        self.send(0x53a0002, struct.pack("<BBHHBBI", result, 0, o[0][0], o[1][0], o[0][1], o[1][1], self.ch.get("money", 0)) + bytes(4))

    async def on_option(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 0x1c:
            return
        bag, T = self.bag(), I.table().items

        def at(o):
            pos = self.bag_pos(p[o:o + 3])
            e = bag.at(pos) if pos is not None else None
            return (e, T.get(e[1]["i"])) if e else (None, None)

        e, t = at(15)
        remove = struct.unpack_from("<I", p, 24)[0]
        if not e:
            return self._option_reply(NO_ITEM)
        if not gear(t):
            return self._option_reply(BAD_ITEM)
        it = I.norm(e[1])
        have = it["o"]
        if remove:
            c, ct = at(18)
            if not c or ct["kind"] != "cash" or code(ct) != CUT:
                return self._option_reply(BAD_USE)
            if not have:
                return self._option_reply(NOTHING_TO_REMOVE)
            self._option_use(bag, [c])
            gone = have.pop()
            log.info("%s option removed from %s: %s", ch["name"], t["name"], gone)
            self._option_reply(REMOVED)
            return self.save()
        if len(have) >= MAX:
            return self._option_reply(CANNOT)
        r = row(t, len(have))
        s, st = at(9)
        if not r or not s or code(st) != STONE or st["idx"] not in (r["low"], r["high"]):
            return self._option_reply(BAD_STONE)
        use, high = [s], st["idx"] == r["high"]
        if pvp(t):
            x, xt = at(12)
            if not x or code(xt) != STONE or xt.get("rank") != t["rank"]:
                return self._option_reply(BAD_STONE)
            use.append(x)
        mul, safe = 1, False
        if p[1]:
            w, wt = at(3)
            if not w or wt["kind"] != "cash" or code(wt) != WILL:
                return self._option_reply(BAD_PLACE)
            mul = times(wt["name"]); use.append(w)
        if p[2]:
            g, gt = at(6)
            if not g or gt["kind"] != "cash" or code(gt) != SAFE or not have:
                return self._option_reply(BAD_PLACE)
            safe = True; use.append(g)
        if ch.get("money", 0) < r["dil"]:
            return self._option_reply(NO_DIL)
        if not gearrolls.option_ranges(t):
            return self._option_reply(CANNOT)
        ch["money"] -= r["dil"]
        self._option_use(bag, use)
        made = []
        if random.uniform(0, 100000) < r["rate"] * mul:
            for _ in range(min(MAX - len(have), 1 + (pick(r["high_made"]) if high else 0))):
                o = new_option(t, have)
                if o:
                    have.append(o); made.append(o)
            res = MADE_TWO if len(made) == 2 else MADE
        else:
            safe = safe or bool(have and ch.pop("option_safe", None))      # a Protector that was armed by a click before 1.4.2
            lost = 0 if safe else min(len(have), pick(r["high_loss"] if high else r["low_loss"]))
            if lost:
                del have[-lost:]
            res = FAILED + lost
        log.info("%s options of %s with %s (x%d%s): result %d, now %s", ch["name"], t["name"], st["name"], mul, ", safe" if safe else "", res, have)
        self._option_reply(res, made)
        self.save()

    @staticmethod
    def _option_use(bag, entries):
        for e in entries:
            if e[1].get("c", 0) > 1:
                e[1]["c"] -= 1
            else:
                bag.remove(e)
