"""The Middlemen's "[Search Shop]" (Ardeca and the Trade Shops of Braiken and Loa): Global Auction House.

Merges (1) live Personal Shops open on the server and (2) persistent Global Auction House listings stored in
SQLite (`auction_listings` / `auction_payouts`), so players can list items directly from their bag via the
Auction House UI (Sell / My Listings) and receive DIL even while offline.

Client side: bin/a11ui.dll (a11ui/store.cpp); tree of categories: data/share/article/shoplist.csv.
  NPC job 59 -> S->C 0x51a0014  the window opens
  C->S 0x51a0010 {u8 page, u8 order, u8 category[6]}       order 0/1 date of listing up/down, 2/3 price up/down; category 0 0 .. = all
  S->C 0x51a0011 {u8 ok, u8 page, u8 order, u8 rows, u32 total, rows x {u8 cell, u8 n, seller[n], u32 price, u16 pieces, u8 m, item stream[m]}}
  C->S 0x51a0012 {char seller[25], item stream[35], u32 cell, u32 price}
  S->C 0x51a0013 {u8 result}                               0 bought, n = text 49 + n of <cate> 2009
  C->S 0x51a0015 closed;  S->C 0x51a0016 close it
  --- Global AH player listings (L37) ---
  C->S 0x51a0020 {u8 bag, u8 x, u8 y, u8 pad, u32 price}   list bag item on Global Auction House
  S->C 0x51a0021 {u8 result, u8 pad[3], u32 listing_id}    0 ok, 1 bad item, 2 bad price, 3 limit reached, 4 bound/untradable
  C->S 0x51a0022 {}                                         request own active listings
  S->C 0x51a0023 {u8 count, u8 pad[3], count x {u32 id, u32 price, u16 pieces, u8 m, item stream[m]}}
  C->S 0x51a0024 {u32 listing_id}                           cancel own listing and return item to bag
  S->C 0x51a0025 {u8 result}                                0 ok, 1 not found, 2 bag full"""
import csv, logging, os, struct, time

from . import items as I

log = logging.getLogger("auction")

NPC_JOB = 59
ROWS = 20
MAX_PLAYER_LISTINGS = 20
AH_CELL_FLAG = 0x80      # cell >= 0x80 identifies a persistent AH listing (low 7 bits = hash/slot; matched by seller+price+stream)
OK, BAG_FULL, NO_SELLER, NO_GOODS, CANCELLED, NO_MONEY, SELLER_FULL, FAILED = 0, 1, 2, 3, 6, 7, 8, 9
LIST_OK, LIST_NO_ITEM, LIST_BAD_PRICE, LIST_FULL, LIST_BOUND = 0, 1, 2, 3, 4
CANCEL_OK, CANCEL_NOT_FOUND, CANCEL_BAG_FULL = 0, 1, 2
_CATEGORY = None


def categories():
    """item index -> its category numbers, as many as it has levels"""
    global _CATEGORY
    if _CATEGORY is None:
        _CATEGORY = {}
        try:
            with open(os.path.join(I.SHARE, "article", "shoplist.csv"), newline="", encoding="cp949", errors="replace") as f:
                for r in list(csv.reader(f))[1:]:
                    path = tuple(int(v) for v in r[1:13:2] if v not in ("", "0"))
                    for v in r[13:]:
                        if v not in ("", "0"):
                            _CATEGORY[int(v)] = path
        except OSError as e:
            log.warning("no category table: %s", e)
    return _CATEGORY


def shops(sess):
    """Sessions of the other players whose Personal Shop is open."""
    return [o for o in sess.server.players.values() if o is not sess and o.in_world and o.ch and (o.ch.get("market") or {}).get("open")]


def ah_listings(sess):
    """Persistent Auction House listings from SQLite (excluding none, or all players' listings)."""
    db = getattr(getattr(sess, "server", None), "db", None)
    if not db or not hasattr(db, "ah_list"):
        return []
    return db.ah_list()


def find(sess, order=0, path=()):
    """[(seller_name, cell, entry)] merged from open Personal Shops + persistent Global AH listings."""
    cat = categories(); n = len(path)
    hits = []
    # 1. Live Personal Shops (cell 0..19)
    for o in shops(sess):
        for c, e in o.market()["items"].items():
            if not n or cat.get(I.norm(e["item"])["i"], ())[:n] == tuple(path):
                hits.append((o.ch["name"], int(c), e, o.ch["id"]))
    # 2. Persistent Global Auction House listings (cell = 0x80 | (id & 0x7f))
    my_id = sess.ch["id"] if getattr(sess, "ch", None) else -1
    for rec in ah_listings(sess):
        if rec["seller_id"] == my_id:
            continue  # own listings are managed in "My Listings" (prevents self-buy exploit)
        it = I.norm(rec["item"])
        if not n or cat.get(it["i"], ())[:n] == tuple(path):
            cell = AH_CELL_FLAG | (rec["id"] & 0x7F)
            hits.append((rec["seller_name"], cell, {"item": it, "price": rec["price"], "t": rec["t"], "ah_id": rec["id"]}, rec["seller_id"]))
    key = (lambda h: (h[2]["price"], h[2].get("t", 0))) if order in (2, 3) else (lambda h: (h[2].get("t", 0), h[3], h[1]))
    ordered = sorted(hits, key=key, reverse=order in (1, 3))
    return [(h[0], h[1], h[2]) for h in ordered]


def row(seller_or_owner, cell, e):
    seller = seller_or_owner if isinstance(seller_or_owner, str) else seller_or_owner.ch["name"]
    name, s = seller.encode("latin-1", "replace")[:24], I.stream(e["item"])
    return struct.pack("<BB", cell & 0xFF, len(name)) + name + struct.pack("<IHB", e["price"], min(65535, I.norm(e["item"]).get("c") or 1), len(s)) + s


class AuctionMixin:
    MOD_HANDLERS = {
        0x51a0010: "on_shop_search",
        0x51a0012: "on_shop_search_buy",
        0x51a0015: "on_shop_search_close",
        0x51a0020: "on_ah_list_item",
        0x51a0022: "on_ah_my_listings",
        0x51a0024: "on_ah_cancel",
    }
    shop_searching = False

    def open_shop_search(self):
        self.release_dialog()
        self.shop_searching = True
        self.deliver_auction_payouts()
        self.send(0x51a0014, bytes(16))

    def shut_shop_search(self):
        """The player leaves the Middleman's map."""
        if self.shop_searching:
            self.shop_searching = False
            self.send(0x51a0016, bytes(16))

    def _auction_pay(self, db, amt, item, buyer, when):
        """What fits into the purse now (a purse holds pcdata.MAX_MONEY, the rest would be cut off at the next login); the rest waits."""
        from .pcdata import money_room
        ch = self.ch; fits = money_room(ch, amt); ch["money"] = ch.get("money", 0) + fits
        if fits < amt: db.ah_add_payout(ch["id"], amt - fits, item, buyer, when)
        if hasattr(self, "sys_msg"):
            if fits: self.sys_msg("Auction sold: %s to %s for %s DIL." % (item, buyer, f"{fits:,}"))
            if fits < amt: self.sys_msg("%s DIL for %s wait at the auction: you cannot carry more." % (f"{amt - fits:,}", item))
        return fits

    def deliver_auction_payouts(self):
        """Credit any pending DIL from offline Global AH sales."""
        ch = getattr(self, "ch", None)
        db = getattr(getattr(self, "server", None), "db", None)
        if not ch or not db or not hasattr(db, "ah_take_payouts"):
            return 0
        payouts = db.ah_take_payouts(ch["id"])
        if not payouts:
            return 0
        total = 0
        for po in payouts:
            total += self._auction_pay(db, max(0, int(po["amount"])), po["item_name"], po["buyer_name"], po["t"])
        self.sync_money()
        self.save()
        return total

    async def on_shop_search(self, p, f8):
        if not self.ch or len(p) < 8:
            return
        page, order, path = max(1, p[0]), p[1] if p[1] < 4 else 0, bytes(p[2:8]).rstrip(b"\0")
        hits = find(self, order, tuple(path)); last = max(1, (len(hits) + ROWS - 1) // ROWS); page = min(page, last)
        part = hits[(page - 1) * ROWS:page * ROWS]
        self.send(0x51a0011, struct.pack("<BBBBI", 1, page, order, len(part), len(hits)) + b"".join(row(*h) for h in part))

    async def on_shop_search_buy(self, p, f8):
        if not self.ch or len(p) < 0x44:
            return
        seller, (cell, price) = bytes(p[:25]).split(b"\0")[0].decode("latin-1"), struct.unpack_from("<II", p, 0x3c)
        res = self.shop_search_buy(seller, cell, price, bytes(p[25:60]))
        log.info("%s buys from %s cell %d for %d -> %d", self.ch["name"], seller, cell, price, res)
        self.send(0x51a0013, bytes([res]) + bytes(15))

    def _buy_ah_listing(self, seller, cell, price, stream):
        ch = self.ch
        db = getattr(getattr(self, "server", None), "db", None)
        if not db or not hasattr(db, "ah_list"):
            return NO_GOODS
        match = None
        for rec in db.ah_list():
            if rec["seller_name"] == seller and (AH_CELL_FLAG | (rec["id"] & 0x7F)) == (cell & 0xFF) and rec["price"] == price:
                if stream.startswith(I.stream(rec["item"])):
                    match = rec
                    break
        if not match:
            return CANCELLED
        if match["seller_id"] == ch["id"]:
            return FAILED
        if ch.get("money", 0) < price:
            return NO_MONEY
        if not self.give_item(match["item"], quiet_fail=True):
            return BAG_FULL
        if not db.ah_remove(match["id"]):
            return CANCELLED
        ch["money"] -= price
        self.sync_money(); self.save()
        iname = I.name(match["item"])
        # Pay seller immediately if online (real player), else store payout in SQLite (or skip for server NPC id <= 0)
        sid = match["seller_id"]
        if sid > 0:
            online = self.server.players.get(sid)
            if online and online.ch and online.in_world:
                online._auction_pay(db, price, iname, ch["name"], time.time())
                online.sync_money(); online.save()
            else:
                db.ah_add_payout(sid, price, iname, ch["name"], time.time())
        return OK

    def shop_search_buy(self, seller, cell, price, stream):
        ch = self.ch
        if cell & AH_CELL_FLAG:
            return self._buy_ah_listing(seller, cell, price, stream)
        o = next((x for x in self.server.players.values() if x is not self and x.in_world and x.ch and x.ch["name"] == seller), None)
        if not o:
            return NO_SELLER
        mk = o.market()
        if not mk["open"] or not mk["items"]:
            return NO_GOODS
        e = mk["items"].get(str(cell))
        if not e or e["price"] != price or not stream.startswith(I.stream(e["item"])):       # sold, or something else lies there now
            return CANCELLED
        if ch.get("money", 0) < price:
            return NO_MONEY
        if not self.give_item(e["item"], quiet_fail=True):
            return BAG_FULL
        ch["money"] -= price
        self.sync_money(); self.save()
        o.market_sold(cell)
        return OK

    async def on_shop_search_close(self, p, f8):
        self.shop_searching = False

    # ---------- L37: Player Global Auction House listing / cancel / my listings ----------
    def ah_list_bag_item(self, b, x, y, price):
        ch = self.ch
        db = getattr(getattr(self, "server", None), "db", None)
        if not ch or not db or not hasattr(db, "ah_add"):
            return LIST_NO_ITEM, 0
        if price <= 0 or price > 2_000_000_000:
            return LIST_BAD_PRICE, 0
        if len(db.ah_list(ch["id"])) >= MAX_PLAYER_LISTINGS:
            return LIST_FULL, 0
        if b >= I.BAGS or x >= I.BAG_W or y >= I.BAG_H:
            return LIST_NO_ITEM, 0
        bag = self.bag()
        pos = I.pos_join(b, x, y)
        e = bag.at(pos)
        if not e:
            return LIST_NO_ITEM, 0
        it = I.norm(e[1])
        # Disallow listing hatched active pets
        from . import pets
        if it["i"] in pets.AWAKE or it["i"] in pets.ASLEEP:
            return LIST_BOUND, 0
        bag.remove(e); self.send_cell_taken(e)
        self.save()
        lid = db.ah_add(ch["id"], ch["name"], price, it, time.time())
        log.info("%s listed %s (id=%d) on Global AH for %d DIL", ch["name"], I.name(it), lid, price)
        if hasattr(self, "sys_msg"):
            self.sys_msg("Listed %s on the Auction House for %s DIL." % (I.name(it), f"{price:,}"))
        return LIST_OK, lid

    async def on_ah_list_item(self, p, f8):
        if not self.ch or len(p) < 8:
            return
        b, x, y, _ = p[0], p[1], p[2], p[3]
        price = struct.unpack_from("<I", p, 4)[0]
        res, lid = self.ah_list_bag_item(b, x, y, price)
        self.send(0x51a0021, struct.pack("<B3xI", res, lid) + bytes(8))
        if res == LIST_OK:
            self.send_ah_my_listings()

    def send_ah_my_listings(self):
        ch = self.ch
        db = getattr(getattr(self, "server", None), "db", None)
        recs = db.ah_list(ch["id"]) if (ch and db and hasattr(db, "ah_list")) else []
        recs = recs[:MAX_PLAYER_LISTINGS]
        parts = []
        for rec in recs:
            it = I.norm(rec["item"])
            s = I.stream(it)
            parts.append(struct.pack("<IIHB", rec["id"], rec["price"], min(65535, it.get("c") or 1), len(s)) + s)
        self.send(0x51a0023, struct.pack("<B3x", len(parts)) + b"".join(parts))

    async def on_ah_my_listings(self, p, f8):
        if self.ch:
            self.deliver_auction_payouts()
            self.send_ah_my_listings()

    def ah_cancel_listing(self, lid):
        ch = self.ch
        db = getattr(getattr(self, "server", None), "db", None)
        if not ch or not db or not hasattr(db, "ah_get"):
            return CANCEL_NOT_FOUND
        rec = db.ah_get(lid)
        if not rec or rec["seller_id"] != ch["id"]:
            return CANCEL_NOT_FOUND
        if not self.give_item(rec["item"], quiet_fail=True):
            return CANCEL_BAG_FULL
        db.ah_remove(lid)
        log.info("%s cancelled Global AH listing %d (%s)", ch["name"], lid, I.name(rec["item"]))
        if hasattr(self, "sys_msg"):
            self.sys_msg("Returned %s from the Auction House to your bag." % I.name(rec["item"]))
        return CANCEL_OK

    async def on_ah_cancel(self, p, f8):
        if not self.ch or len(p) < 4:
            return
        lid = struct.unpack_from("<I", p, 0)[0]
        res = self.ah_cancel_listing(lid)
        self.send(0x51a0025, bytes([res]) + bytes(15))
        if res == CANCEL_OK:
            self.send_ah_my_listings()
