"""The two extra kinds of shop of the A11 client, shown in the ordinary shop window (client side: a11ui/shop.cpp).

  Contribution Shop  npc jobs 51 / 85, opened by 0x5360000 (A11 handler 0x8f00f0).  Goods cost Purchase Points (ch["pp"], A11's
                     column PurchasePoint); tab k opens with need[k] contribution points (ch["supply"]: all points ever earned).
                     Both are earned in DK Square.
  Exchange shop      npc jobs 83 / 84, opened by 0x50a000d (A11 handler 0x8f0420).  Goods are paid in B and P Coins.
Buying and closing are the ordinary shop packets 0x50a0001 .. 0x50a0008 (world.py).  data/special_shops.json, made by
tools/port_shops.py special: {"points": {shop: {need: [per tab], price: {item: points}}}, "exchange": {shop: {item: [[coin, count], ..]}}}."""
import json, logging, os, struct
from . import items as I

log = logging.getLogger("shop")
PATH = os.path.join(os.path.dirname(__file__), "..", "data", "special_shops.json")
JOBS_POINTS, JOBS_EXCHANGE = (51, 85), (83, 84)
JOBS = JOBS_POINTS + JOBS_EXCHANGE
_T = None


def table():
    global _T
    if _T is None:
        raw = json.load(open(PATH, encoding="utf-8"))
        _T = dict(points={int(s): (v["need"], {int(i): n for i, n in v["price"].items()}) for s, v in raw["points"].items()},
                  price={int(s): {int(i): [tuple(x) for x in v] for i, v in p.items()} for s, p in raw["exchange"].items()})
    return _T


def open_shop(sess, oid, jt, sid):
    """npc job -> the packet that opens the window; result 1 = "Cannot open the shop." """
    from .gamedata import data
    t = table(); head = lambda r: struct.pack("<IHBB", oid, sid, r, 0); ok = data().shop(sid) is not None
    sess.shop = (oid, sid) if ok else None
    if jt in JOBS_POINTS:
        need, p = t["points"].get(sid, ([0] * 5, {}))
        sess.send(0x5360000, head(0 if ok and p else 1) + struct.pack("<II5IH", sess.ch.get("supply", 0), sess.ch.get("pp", 0), *need, len(p))
                  + b"".join(struct.pack("<HI", *x) for x in p.items()))
    else:
        p = t["price"].get(sid, {})
        sess.send(0x50a000d, head(0 if ok and p else 1) + struct.pack("<H", len(p))
                  + b"".join(struct.pack("<HB", i, len(v)) + b"".join(struct.pack("<HH", *x) for x in v) for i, v in p.items()))


def earn(sess, n, grade=True):
    """n Purchase Points won on a battlefield, with them as many Grade Points; they count as contribution too."""
    sess.ch["supply"] = min(0xffffffff, sess.ch.get("supply", 0) + n); sess.ch["pp"] = sess.ch.get("pp", 0) + n; sess.save()
    sess.sys_msg("Acquired Purchase Points: [ %s ]" % format(n, ","))
    if grade:
        from . import grades
        grades.give(sess, n)


def contribute(sess, n):
    """n contribution points for a donation: they open the shelves of the shop, nothing can be bought with them."""
    sess.ch["supply"] = min(0xffffffff, sess.ch.get("supply", 0) + n); sess.save()


class Deal:
    """What `n` pieces of shop entry `it` cost here."""
    def __init__(self, sess, sid, tab, it, ratio, n=1):
        t = table(); self.s, self.why, self.points = sess, None, 0
        self.dil, self.coins = I.buy_price(it, ratio) * n, []
        if sid in t["price"]:
            p = t["price"][sid].get(it["i"]); self.dil = 0; self.coins = [(c, k * n * (it.get("c") or 1)) for c, k in p or ()]
            if not p:
                self.why = "This item is not for sale."
            elif any(sess.bag().count(c) < k for c, k in self.coins):
                self.why = "You need %s." % " and ".join("%d %s" % (k, I.table().get(c)["name"]) for c, k in self.coins)
        elif sid in t["points"]:
            need, p = t["points"][sid]; p = p.get(it["i"]); have, pp = sess.ch.get("supply", 0), sess.ch.get("pp", 0); self.dil, self.points = 0, (p or 0) * n
            if not p:
                self.why = "This item is not for sale."
            elif have < need[tab]:
                self.why = "You need %s Contribution Points, you have %s." % (format(need[tab], ","), format(have, ","))
            elif pp < self.points:
                self.why = "You need %s Purchase Points, you have %s." % (format(self.points, ","), format(pp, ","))
        if self.why:
            sess.sys_msg(self.why)

    def short(self):
        return self.s.ch.get("money", 0) < self.dil

    def pay(self):
        self.s.ch["money"] = self.s.ch.get("money", 0) - self.dil
        if self.points:
            self.s.ch["pp"] -= self.points
        for c, k in self.coins:
            self.s.bag().take(c, k)

    def tell(self):
        """After the answer to the purchase: both sides put the new item away while the coins still lie in the bag."""
        for c, k in self.coins:
            self.s.take_bag_item(c, k, server_side=False)
        if self.points:
            self.s.send(0x5360001, struct.pack("<II", self.s.ch.get("supply", 0), self.s.ch["pp"]) + bytes(8))
