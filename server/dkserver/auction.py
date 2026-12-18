"""The Middlemen's "[Search Shop]" (Ardeca and the Trade Shops of Braiken and Loa): A11's Store Search Window.

It looks through all Personal Shops that are open on the server, whatever map they stand on, and buys from them directly.
Client side: bin/a11ui.dll (a11ui/store.cpp); tree of categories: data/share/article/shoplist.csv (tools/port_auction.py).
  NPC job 59 -> S->C 0x51a0014  the window opens
  C->S 0x51a0010 {u8 page, u8 order, u8 category[6]}       order 0/1 date of listing up/down, 2/3 price up/down; category 0 0 .. = all
  S->C 0x51a0011 {u8 ok, u8 page, u8 order, u8 rows, u32 total, rows x {u8 cell, u8 n, seller[n], u32 price, u16 pieces, u8 m, item stream[m]}}
  C->S 0x51a0012 {char seller[25], item stream[35], u32 cell, u32 price}
  S->C 0x51a0013 {u8 result}                               0 bought, n = text 49 + n of <cate> 2009
  C->S 0x51a0015 closed;  S->C 0x51a0016 close it"""
import csv, logging, os, struct

from . import items as I

log = logging.getLogger("auction")

NPC_JOB = 59
ROWS = 20
OK, BAG_FULL, NO_SELLER, NO_GOODS, CANCELLED, NO_MONEY, SELLER_FULL, FAILED = 0, 1, 2, 3, 6, 7, 8, 9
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


def find(sess, order=0, path=()):
    """[(owner, cell, entry)]"""
    cat = categories(); n = len(path)
    hits = [(o, int(c), e) for o in shops(sess) for c, e in o.market()["items"].items() if not n or cat.get(I.norm(e["item"])["i"], ())[:n] == tuple(path)]
    key = (lambda h: (h[2]["price"], h[2].get("t", 0))) if order in (2, 3) else (lambda h: (h[2].get("t", 0), h[0].ch["id"], h[1]))
    return sorted(hits, key=key, reverse=order in (1, 3))


def row(o, cell, e):
    name, s = o.ch["name"].encode("latin-1", "replace")[:24], I.stream(e["item"])
    return struct.pack("<BB", cell, len(name)) + name + struct.pack("<IHB", e["price"], min(65535, I.norm(e["item"]).get("c") or 1), len(s)) + s


class AuctionMixin:
    MOD_HANDLERS = {0x51a0010: "on_shop_search", 0x51a0012: "on_shop_search_buy", 0x51a0015: "on_shop_search_close"}
    shop_searching = False

    def open_shop_search(self):
        self.release_dialog()
        self.shop_searching = True
        self.send(0x51a0014, bytes(16))

    def shut_shop_search(self):
        """The player leaves the Middleman's map."""
        if self.shop_searching:
            self.shop_searching = False
            self.send(0x51a0016, bytes(16))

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

    def shop_search_buy(self, seller, cell, price, stream):
        ch = self.ch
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
