"""Player to player trade (client window ui_tradewnd, NetHandler@Trade 0x750920).  Packet family 0x50e.

The rules are the original server's (re/a9 DS.exe, State\\Process\\Trade\\On*.cpp; decompiled in re/a9/ds/trade.c), the layouts
the A6 client's.

  C->S 0x50e0000 {u32 me, u32 other, char name[25]}  ask (0x4f26f0; the client walks to within 2 tiles first)
       S->C 0x50e0001 {u32 result}   to the asker: 0 "Making a trade request" window, else refused
       S->C 0x50e0000 the same body   to the other: the yes / no question (0x75ea60)
  C->S 0x50e0002 {u32 answer}         0 yes, 1 no, 2 busy with another question, 3 trade requests are switched off
       S->C 0x50e0004 {u32, u32}      both character ids, to both: the window opens (0x750790)
  C->S 0x50e0011 {pos3}               a bag item goes in        -> S->C 0x50e0012 {u8}  0 ok, 1 personal, 2 quest, else failed
  C->S 0x50e000f {u32 suit position}  a worn item goes in       -> S->C 0x50e0010 {u8}  0 ok, 1 / 3 other messages
       the item lands in the first free spot of the trader's 10 x 5 grid, on both sides
       S->C 0x50e000a {pos3, pad, raw item 0x24, 12 bytes limit, u32 time, u8 flag}  the other's grid: flag 1 put, 0 taken out
  C->S 0x50e0006 {pos3 in my grid}    take an item back out     -> S->C 0x50e0007 {u32} 0 ok, 1 failed
  C->S 0x50e0008 {u32 DIL}            the amount I give         -> S->C 0x50e0009 {u32 result, u32 amount, u32 left in my purse}
       result 1 nobody there, 2 more than I have, 3 over the limit;  S->C 0x50e000b {u32 amount} to the other
  C->S 0x50e000c {u8}                 0 accept, 1 take it back  -> S->C 0x50e000d {u8} to me, 0x50e000e {u8} to the other
       every change of an item or of the DIL takes both accepts back (both clients do that themselves)
  C->S 0x50e0005                      cancel
       S->C 0x50e0003 {u32}           the end: 0 done (each client moves the goods itself, 0x829130), 1 declined, 2 cancelled,
                                      3 a bag is full, 4 failed (3 / 4 leave the window open), 5 busy, 6 not accepting

The goods stay in the bag / on the body until both have accepted; what is offered is checked again at that moment, so an item
that was dropped, used or sold meanwhile fails the trade."""
import copy, logging, struct, time

from . import items as I

log = logging.getLogger("trade")

DONE, DECLINED, CANCELLED, FULL, FAILED, BUSY, NOT_ACCEPTING = range(7)
ASK_S = 60                  # an unanswered question stops blocking both after this long
REACH = 12                  # tiles; the client itself walks up to 2 tiles before it asks
NO_HANDS = (13, 14, 15, 16, 17)         # second weapon set and potion belt: not tradable from the body (0x829810)


class Grid(I.Bag):
    """One trader's side of the window: a single 10 x 5 page."""
    def __init__(self):
        super().__init__({}, "grid")
        self.PAGES = 1


class Side:
    def __init__(self, sess):
        self.sess, self.grid, self.money, self.ok = sess, Grid(), 0, False
        self.offers = {}                    # grid cell -> ("bag" | "suit", position, the item as it was)


class Trade:
    def __init__(self, asker, other):
        self.sides = (Side(asker), Side(other))
        self.open, self.at = False, time.monotonic()
        asker.trade = other.trade = self

    def of(self, sess):
        return self.sides[0] if self.sides[0].sess is sess else self.sides[1]

    def other(self, sess):
        return self.sides[1] if self.sides[0].sess is sess else self.sides[0]

    def stale(self):
        return not self.open and time.monotonic() - self.at > ASK_S

    def changed(self):
        for s in self.sides:
            s.ok = False

    def end(self, *codes):
        """Both leave the trade; codes = the result each side (asker, other) is told."""
        for s, c in zip(self.sides, codes):
            if s.sess.trade is self:
                s.sess.trade = None
            s.sess.send(0x50e0003, struct.pack("<I", c) + bytes(12))

    def tell(self, code):
        for s in self.sides:
            s.sess.send(0x50e0003, struct.pack("<I", code) + bytes(12))


def tradable(it):
    """0 yes, 1 personal, 2 quest item (0x659e00: accessories 0x206, mount tokens 0x601 / 0x604; quest goods 0x004)."""
    from . import pets
    it = I.norm(it)
    t = I.table().get(it["i"])
    if not t:
        return 2
    if it["i"] in pets.AWAKE or it["i"] in pets.ASLEEP:
        return 1
    cls = t["type"] << 8 | t["code"]
    if cls in (0x206, 0x601, 0x604) or t["kind"] == "cash":
        return 1
    return 2 if cls == 0x004 else 0


def offered(side):
    """The entries of side's goods in the order the clients hand them over (by cell), or None when one is not there any more."""
    ch, out = side.sess.ch, []
    bag = side.sess.bag()
    for cell in sorted(side.offers):
        where, pos, was = side.offers[cell]
        e = next((e for e in (bag.entries if where == "bag" else ch["suit"]) if e[0] == pos), None)
        if not e or I.norm(e[1]) != was:
            return None
        out.append((where, e))
    return out


def settle(tr):
    """Both accepted: move the goods and the DIL.  Returns the result code; nothing is changed unless it is DONE."""
    from .pcdata import money_room
    a, b = tr.sides
    goods = [offered(a), offered(b)]
    if None in goods or any(s.money > s.sess.ch.get("money", 0) for s in tr.sides):
        return FAILED
    for s, o in ((a, b), (b, a)):
        if money_room(s.sess.ch, o.money - s.money) < o.money - s.money:
            return FAILED
    keep = [{k: copy.deepcopy(s.sess.ch.get(k)) for k in ("bag", "suit")} for s in tr.sides]
    for s, mine in zip(tr.sides, goods):
        for where, e in mine:
            lst = s.sess.ch[where]
            lst.remove(next(x for x in lst if x[0] == e[0]))
    for s, theirs in zip(tr.sides, (goods[1], goods[0])):
        for where, e in theirs:
            if not put(s.sess, e[1]):
                for q, k in zip(tr.sides, keep):
                    q.sess.ch.update(k)
                return FULL
    a.sess.ch["money"] += b.money - a.money
    b.sess.ch["money"] += a.money - b.money
    return DONE


def put(sess, it):
    """0x829130: onto the body when it fits an empty slot, else the first free spot of the bag (stacks are not joined)."""
    pos = sess.auto_equip_pos(it)
    if pos is not None:
        sess.ch["suit"].append([pos, dict(it)])
        return True
    bag = sess.bag()
    pos = bag.free_spot(it)
    if pos is None:
        return False
    bag.entries.append([pos, dict(it)])
    return True


class TradeMixin:
    trade = None
    no_trade = False                # set by someone who wants no requests at all
    MOD_HANDLERS = {0x50e0000: "on_trade_ask", 0x50e0002: "on_trade_answer", 0x50e0005: "on_trade_cancel",
                    0x50e0006: "on_trade_item_back", 0x50e0008: "on_trade_money", 0x50e000c: "on_trade_lock",
                    0x50e000f: "on_trade_suit", 0x50e0011: "on_trade_bag"}
    MOD_NAMES = {0x50e0000: "TRADE_ASK", 0x50e0001: "TRADE_ASKED", 0x50e0002: "TRADE_ANSWER", 0x50e0003: "TRADE_END",
                 0x50e0004: "TRADE_OPEN", 0x50e0005: "TRADE_CANCEL", 0x50e0006: "TRADE_BACK", 0x50e0007: "SA_TRADE_BACK",
                 0x50e0008: "TRADE_MONEY", 0x50e0009: "SA_TRADE_MONEY", 0x50e000a: "TRADE_THEIRS", 0x50e000b: "TRADE_THEIR_MONEY",
                 0x50e000c: "TRADE_ACCEPT", 0x50e000d: "SA_TRADE_ACCEPT", 0x50e000e: "TRADE_THEY_ACCEPT", 0x50e000f: "TRADE_SUIT",
                 0x50e0010: "SA_TRADE_SUIT", 0x50e0011: "TRADE_BAG", 0x50e0012: "SA_TRADE_BAG"}

    def trade_on(self):
        """The running trade of this player (window open), or None."""
        t = self.trade
        if t and t.open:
            o = t.other(self).sess
            if o.in_world and o.ch and not o.dead and not self.dead and o.ch["map"] == self.ch["map"]:
                return t
            t.end(CANCELLED, CANCELLED)
        return None

    def trade_drop(self):
        """Whatever trade this player is in ends (warp, death, logout)."""
        if self.trade:
            self.trade.end(CANCELLED, CANCELLED)

    def trade_busy(self):
        if self.trade and self.trade.stale():
            self.trade_drop()
        return bool(self.trade or self.dead or not self.in_world or (self.ch.get("market") or {}).get("open")
                    or getattr(self, "storage_open", False) or getattr(self, "arena", None) or getattr(self, "riding", False))

    # ---------- asking ----------
    async def on_trade_ask(self, p, f8):
        if not self.ch or len(p) < 8:
            return
        oid = struct.unpack_from("<I", p, 4)[0]
        o = self.server.players.get(oid)
        no = lambda c: self.send(0x50e0001, struct.pack("<I", c) + bytes(12))
        if not o or o is self or not o.in_world or not o.ch or o.ch["map"] != self.ch["map"] or self.dist(*o.pos) > REACH:
            return no(2)
        if self.trade_busy():
            return no(1)
        no(0)
        if o.trade_busy() or o.no_trade:
            log.info("%s asked %s to trade: %s", self.ch["name"], o.ch["name"], "not accepting" if o.no_trade else "busy")
            return self.send(0x50e0003, struct.pack("<I", NOT_ACCEPTING if o.no_trade else BUSY) + bytes(12))
        Trade(self, o)
        log.info("%s asks %s to trade", self.ch["name"], o.ch["name"])
        from . import pcdata
        name = pcdata.session_name(self).encode("latin-1", "replace")[:24]
        o.send(0x50e0000, struct.pack("<II", self.ch["id"], oid) + name.ljust(25, b"\0") + bytes(3))

    async def on_trade_answer(self, p, f8):
        t = self.trade
        if not self.ch or not t or t.open or t.other(self) is not t.sides[0]:
            return
        ans = struct.unpack_from("<I", p, 0)[0] if len(p) >= 4 else 1
        if ans:
            log.info("%s answers no (%d) to %s", self.ch["name"], ans, t.sides[0].sess.ch["name"])
            return t.end({2: BUSY, 3: NOT_ACCEPTING}.get(ans, DECLINED), DECLINED)
        t.open = True
        if not self.trade_on():
            return
        t.at = time.monotonic()
        log.info("%s and %s trade", t.sides[0].sess.ch["name"], self.ch["name"])
        body = struct.pack("<II", self.ch["id"], t.sides[0].sess.ch["id"]) + bytes(8)
        for s in t.sides:
            s.sess.send(0x50e0004, body)

    async def on_trade_cancel(self, p, f8):
        """Also sent by a client that is in no trade any more: it waits for the reply (wait lock 0)."""
        if not self.ch:
            return
        if self.trade:
            log.info("%s cancels the trade", self.ch["name"])
            return self.trade_drop()
        self.send(0x50e0003, struct.pack("<I", CANCELLED) + bytes(12))

    # ---------- goods ----------
    def _trade_put(self, where, e):
        """Offer an entry of my bag / suit; returns the result code for the client."""
        t = self.trade_on()
        if not t or not e or self.ch.get("cursor") and self.ch["cursor"] is e[1]:
            return 4
        side, it = t.of(self), I.norm(e[1])
        if any((w, p) == (where, e[0]) for w, p, _ in side.offers.values()):
            return 4
        bad = tradable(it)
        if bad:
            return bad
        cell = side.grid.free_spot(it)
        if cell is None:
            return 4
        side.grid.entries.append([cell, dict(it)])
        side.offers[cell] = (where, e[0], copy.deepcopy(it))
        t.changed()
        t.other(self).sess.send(0x50e000a, self._trade_cell(cell, it, 1))
        return 0

    def _trade_cell(self, cell, it, flag):
        return bytes(I.pos_split(cell)) + b"\0" + I.raw(it) + bytes(16) + bytes([flag]) + bytes(3)

    async def on_trade_bag(self, p, f8):
        if not self.ch:
            return
        pos = self.bag_pos(p)
        r = self._trade_put("bag", self.bag().at(pos) if pos is not None else None)
        self.send(0x50e0012, bytes([r]) + bytes(15))

    async def on_trade_suit(self, p, f8):
        if not self.ch:
            return
        pos = struct.unpack_from("<I", p, 0)[0]
        r = 4 if pos in NO_HANDS else self._trade_put("suit", self.suit_get(pos))
        self.send(0x50e0010, bytes([{1: 1, 2: 3}.get(r, r)]) + bytes(15))

    async def on_trade_item_back(self, p, f8):
        if not self.ch:
            return
        t, pos = self.trade_on(), self.bag_pos(p)
        side = t and t.of(self)
        e = side.grid.at(pos) if t and pos is not None else None
        if e:
            side.grid.entries.remove(e)
            side.offers.pop(e[0], None)
            t.changed()
            t.other(self).sess.send(0x50e000a, self._trade_cell(e[0], e[1], 0))
        self.send(0x50e0007, struct.pack("<I", 0 if e else 1) + bytes(12))

    async def on_trade_money(self, p, f8):
        if not self.ch:
            return
        from .pcdata import money_room
        n, t = struct.unpack_from("<I", p, 0)[0], self.trade_on()
        have = self.ch.get("money", 0)
        r = 1 if not t else 2 if n > have else 3 if money_room(t.other(self).sess.ch, n) < n else 0
        if not r:
            t.of(self).money = n
            t.changed()
            t.other(self).sess.send(0x50e000b, struct.pack("<I", n) + bytes(12))
        self.send(0x50e0009, struct.pack("<III", r, 0 if r else n, have if r else have - n) + bytes(4))

    # ---------- accepting ----------
    async def on_trade_lock(self, p, f8):
        if not self.ch:
            return
        t, off = self.trade_on(), bool(p and p[0])
        if not t:
            return self.send(0x50e000d, bytes([1]) + bytes(15))
        me, other = t.of(self), t.other(self)
        me.ok = not off
        self.send(0x50e000d, bytes([int(off)]) + bytes(15))
        other.sess.send(0x50e000e, bytes([int(off)]) + bytes(15))
        if not (me.ok and other.ok):
            return
        r = settle(t)
        names = [s.sess.ch["name"] for s in t.sides]
        if r != DONE:
            log.info("trade %s / %s failed: %d", *names, r)
            t.changed()
            return t.tell(r)
        log.info("trade %s / %s done: %s", *names, " <-> ".join(
            "%s + %d DIL" % ([I.name(v[2]) for v in s.offers.values()], s.money) for s in t.sides))
        t.end(DONE, DONE)
        for s in t.sides:
            s.sess.on_equipment_changed()
            if hasattr(s.sess, "quest_sync_items"):
                s.sess.quest_sync_items()
            s.sess.save()
