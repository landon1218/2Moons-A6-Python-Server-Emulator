"""D-shop (cash shop) paid with D-coins (ch["dcoin"], +25 per finished quest).

Client (two handler sets, 0x6fcd30 / 0x71c8f0, same ids):
  C->S 0x5200000 open  -> S->C 0x5200001 {u8 result} (0 opens, 1 'IN CASH - ERROR', 2 message)
  C->S 0x5200002 close -> S->C 0x5200003 {u8 0}
  C->S 0x0d000000      -> S->C 0x0d000001 SA_CashMoney {i32 result, u32 balance}
  C->S 0x0d000002 buy (builder 0x71cff0): +0 u16 item index, +2 char[21] name (receiver), +0x18 u32
                       -> S->C 0x0d000003 (see buy_reply: result, raw item, balance)
  C->S 0x0d000006 cart / gift (616 bytes): not supported yet, refused.
Prices: item/cashshop_itemlist.csv Cash (fallback cashshop.csv).
"""
import csv, logging, os, re, struct, time

from . import items as I

log = logging.getLogger("dshop")

BUY_FAIL = 1
_prices = None
_counts = {}            # item index -> pack size from the list's Description ("5 EA", "2500 EA")
_forever = set()                                                                    # the list calls them Permanent


def prices():
    global _prices
    if _prices is None:
        _prices = {}
        for fn, ic, pc in (("cashshop.csv", "ItemIndex", "Cash"), ("cashshop_itemlist.csv", "ItemIndex", "Cash")):
            p = os.path.join(I.SHARE, "item", fn)
            with open(p, newline="", encoding="latin-1") as f:
                rd = csv.DictReader(f)
                for r in rd:
                    try:
                        _prices[int(r[ic])] = int(r[pc])      # the item list (read last) wins
                    except (TypeError, ValueError, KeyError):
                        continue
                    if (r.get("Description") or "").strip() == "Permanent": _forever.add(int(r[ic]))
                    m = re.match(r"\s*(\d+)\s*EA", r.get("Description") or "")
                    if m:
                        _counts[int(r[ic])] = int(m.group(1))
    return _prices


def sold_for_good(idx):
    """The shop says Permanent and the item has no time of its own (a pet has: it falls asleep)."""
    from . import pets
    t = I.table().get(idx); prices()
    return idx in _forever and bool(t) and not t.get("period") and not pets.is_pet_item(idx)


def buy_reply(result, it, balance, price=0):
    """S->C 0x0d000003 SA_BUY (CashShop::NetHandler 0x6fbb60):
      +0x00 i32 result: 0 ok; -11 / -12 / -4 / -10 / 10 / 11 / 14 = the client's error messages, else generic
      +0x04 raw item (0x24, items.raw): on 0 the client creates the item from it (vfn 8 = 0x65a3b0, item index
            must be non-zero) and adds it to the bag's first free cell.  Leaving it empty made the client log
            'SA_BUY item open fail' and stop in its fatal-error routine 0x49d840 = the costume purchase crash.
      +0x28 u32 D-coin balance shown afterwards ([esi+0x38])
      +0x2c u32 D-coin price shown in resultBuy_cashItem ([esi+0x3c])
      +0x30 12 bytes item location (item+0x4c), unused for a bag insert"""
    return (struct.pack("<i", result) + (I.raw(it) if it else bytes(0x24))
            + struct.pack("<II", balance, int(price or 0)) + bytes(12))


class DShopMixin:
    MOD_HANDLERS = {0x5200000: "on_dshop_open", 0x5200002: "on_dshop_close", 0xd000000: "on_dshop_balance",
                    0xd000002: "on_dshop_buy", 0xd000006: "on_dshop_cart"}

    def expire_items(self):
        """Remove time-limited D-shop items (it["x"] = unix expiry) from the bag and equipment."""
        from . import pets
        ch = self.ch
        now = time.time()
        pets.expire(self)                    # a hatched pet falls asleep instead of vanishing
        gone = []
        for key in ("bag", "suit"):
            for e in list(ch.get(key, [])):
                x = e[1].get("x") if isinstance(e[1], dict) else None
                if x and sold_for_good(e[1]["i"]):   # "Permanent" things sold with a year to live until 1.4.1
                    e[1].pop("x"); x = None
                if x and x <= now:
                    self.take_entry(key, e)          # in-game removal packets (inventory.take_*)
                    gone.append(I.name(e[1]))
        if gone:
            for n in gone:
                self.sys_msg("%s has expired." % n)
            log.info("%s: expired %s", ch["name"], gone)
        return gone

    def send_dcoin(self):
        self.send(0xd000001, struct.pack("<iI", 0, self.ch.get("dcoin", 0)) + bytes(8))

    async def on_dshop_open(self, p, f8):
        if not self.ch:
            return
        # the client asks for the balance first (0x0d000000) and sends this open when it arrives:
        # answering the open with another balance makes it open again, forever
        self.send(0x5200001, bytes(16))

    async def on_dshop_close(self, p, f8):
        self.send(0x5200003, bytes(16))

    async def on_dshop_balance(self, p, f8):
        if self.ch:
            self.send_dcoin()

    async def on_dshop_buy(self, p, f8):
        ch = self.ch
        if not ch:
            return
        idx = struct.unpack_from("<H", p, 0)[0]
        price = prices().get(idx)
        it = I.table().get(idx)
        ok = bool(price and it) and ch.get("dcoin", 0) >= price
        new = None
        if ok:
            new = I.new_item(idx, _counts.get(idx))     # "5 EA" packs are a stack of 5
            from . import pets
            if it.get("exprate") or it.get("code") in (24, 25): new["ds"] = 1      # cashitems.exp_bonus: D-shop EXP items do not add up
            if it.get("period") and not pets.is_pet_item(idx):     # a pet's 30 days start when it hatches
                new["x"] = int(time.time()) + it["period"]   # 15 / 30-day items: expiry (see expire_items)
            bag = self.bag()
            spot = bag.free_spot(new)
            ok = spot is not None
            if ok:
                # the client puts the bought item in the first free cell itself (inventory vfn 0x40 = 0x618040:
                # find-empty 0x48 + insert 0x34, no stack merging): mirror exactly that, no SA_Pick
                ch["dcoin"] -= price
                bag.entries.append([spot, dict(new)])
                self.save()
        log.info("%s D-shop buy %s (%s) for %s -> %s, balance %d", ch["name"], idx, it and it["name"], price,
                 "ok" if ok else "refused", ch.get("dcoin", 0))
        self.send(0xd000003, buy_reply(0 if ok else BUY_FAIL, new if ok else None, ch.get("dcoin", 0),
                                       price if ok else 0))

    async def on_dshop_cart(self, p, f8):
        if self.ch:
            log.info("%s D-shop cart/gift request (%d bytes) refused", self.ch["name"], len(p))
            self.send(0xd000007, struct.pack("<iI", BUY_FAIL, self.ch.get("dcoin", 0)) + bytes(8))
