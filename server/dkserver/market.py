"""Player shops ("Market"; client UI = auction/ui_auctionwnd.txt, PCStoreWnd).  Packet family 0x51a.

Owner
  C->S 0x51a0008 {pos3 store slot, u8 pad, u32 price}  item on the CURSOR goes into the shop slot
       S->C 0x51a0009 {u8 result}  0 ok (client moves cursor item into the slot), 1 not item, 2 quest item,
            3 cannot put, 4/5 count over, 6 price > 100,000,000, 7/9 fail          (handler 0x78bfb0)
       S->C 0x51a000b {u8 result}  remove item result (0 ok, 1 not item, 2 cannot put, 3 fail)
  C->S 0x51a0004 {char[28] shop name}  open  -> S->C 0x51a0005 {u8 result} 0 ok (1/2/4 errors)
       then the client sends a MOVE with state 0x11 (OPENMARKET) + title, relayed to the other players
  C->S 0x51a0006 close  -> S->C 0x51a0007 {u32 owner id, u8 0} (also closes visitors' windows)
  C->S 0x51a000e collect income -> S->C 0x51a000f {u32 amount, u8 result} (handler 0x73cc20)
  sale notice: S->C 0x51a000d {u32 price, pos3, u8 0} (owner handler 0x78b5d0 removes the item)
Visitor
  C->S 0x51a0000 {u32 owner id} -> S->C 0x51a0001 {u8 result (0 ok, 1/2/3 errors), 3 pad, char[] shop name}
       + S->C 0x2040013 LoadStoreItem (parser 0x495d30): pre(owner id, 0) + u16 BE total size, then per item
         {u8 size, u8 linear pos, u32 BE price, LIMIT 12 bytes, u32 open time, item stream}
  C->S 0x51a000c {u32 owner, pos3, u8 flag} buy -> S->C 0x51a000d {u32 price, pos3, u8 result, u8 flag}
       result 1 no user, 2 no item, 3 item on cursor, 4 bag full, 5 not enough DIL; the client takes the
       price from its own wallet (0x8275e0) and moves the item: flag 0 onto its cursor, flag 1 where a picked up
       thing goes (0x78a8b0 -> 0x827870).
  C->S 0x51a0002 leave -> S->C 0x51a0003
pos3 = {page, column, row}: linear = page*50 + row*10 + column (LoadStoreItem splits the byte that way).
"""
import logging, struct, time

from . import items as I

log = logging.getLogger("market")

MAX_PRICE = 100_000_000
NO_USER, NO_ITEM, CURSOR_ITEM, BAG_FULL, NO_MONEY = 1, 2, 3, 4, 5


def lin(p3):
    page, col, row = p3[0], p3[1], p3[2]
    return page * 50 + row * 10 + col


def pos3(n):
    return bytes([n // 50, (n % 50) % 10, (n % 50) // 10])


def store_record(owner_id, mk):
    body = b""
    for n, e in sorted(mk["items"].items(), key=lambda kv: int(kv[0])):
        s = I.stream(e["item"])
        body += struct.pack(">BBI", 22 + len(s), int(n), e["price"]) + bytes(12) + bytes(4) + s
    return struct.pack("<II", owner_id, 0) + struct.pack(">H", 2 + len(body)) + body


class MarketMixin:
    MOD_HANDLERS = {0x51a0000: "on_market_visit", 0x51a0002: "on_market_leave", 0x51a0004: "on_market_open",
                    0x51a0006: "on_market_close", 0x51a0008: "on_market_put", 0x51a000a: "on_market_remove",
                    0x51a000c: "on_market_buy", 0x51a000e: "on_market_collect"}

    def market(self):
        mk = self.ch.setdefault("market", {})
        mk.setdefault("items", {})
        mk.setdefault("open", False)
        mk.setdefault("name", "")
        mk.setdefault("income", 0)
        return mk

    def market_title(self):
        mk = self.ch.get("market") or {}
        return mk.get("name", "") if mk.get("open") else ""

    # ---------- owner ----------
    async def on_market_put(self, p, f8):
        ch = self.ch
        if not ch:
            return
        n = lin(p[0:3])
        price = struct.unpack_from("<I", p, 4)[0]
        mk = self.market()
        it = ch.get("cursor")
        res = 0
        if not it:
            res = 1
        elif price <= 0 or price > MAX_PRICE:
            res = 6
        elif str(n) in mk["items"] or n >= 50 * 4:
            res = 3
        if not res:
            mk["items"][str(n)] = {"item": it, "price": price, "t": time.time()}
            ch["cursor"] = None
            self.save()
        log.info("%s market put %s at %d for %d -> %d", ch["name"], it and I.name(it), n, price, res)
        self.send(0x51a0009, bytes([res]) + bytes(15))

    async def on_market_remove(self, p, f8):
        """Not seen from the client yet (no 0x51a000a builder found); assumed {pos3}: shop slot -> cursor."""
        ch = self.ch
        mk = self.market()
        e = mk["items"].pop(str(lin(p[0:3])), None) if len(p) >= 3 else None
        if not e or ch.get("cursor"):
            if e:
                mk["items"][str(lin(p[0:3]))] = e
            return self.send(0x51a000b, bytes([1]) + bytes(15))
        ch["cursor"] = e["item"]
        self.save()
        self.send(0x51a000b, bytes([0]) + bytes(15))

    async def on_market_open(self, p, f8):
        ch = self.ch
        if not ch:
            return
        mk = self.market()
        name = p[:28].split(b"\0")[0].decode("latin-1", "replace") or ("%s's shop" % ch["name"])
        if not mk["items"]:
            log.info("%s market open refused: empty", ch["name"])
            return self.send(0x51a0005, bytes([1]) + bytes(15))
        mk.update(open=True, name=name)
        self.save()
        log.info("%s opened market '%s' with %d items", ch["name"], name, len(mk["items"]))
        self.send(0x51a0005, bytes([0]) + bytes(15))

    async def on_market_close(self, p, f8):
        if self.ch:
            self.market_close()

    def market_close(self, notify=True):
        """Close the shop: items go back to the bag (whatever does not fit stays listed for next time)."""
        ch = self.ch
        mk = self.market()
        mk["open"] = False
        for n, e in list(mk["items"].items()):
            if self.bag().add(dict(I.norm(e["item"]))) is not None:
                del mk["items"][n]
        self.save()
        pl = struct.pack("<IB", ch["id"], 0) + bytes(11)
        if notify:
            self.send(0x51a0007, pl)
            self.resync_items()
        for q in self.server.players_on(ch["map"]):
            if q is not self and getattr(q, "market_viewing", None) == ch["id"]:
                q.market_viewing = None
                q.send(0x51a0007, pl)
        log.info("%s closed market", ch["name"])

    async def on_market_collect(self, p, f8):
        ch = self.ch
        if not ch:
            return
        mk = self.market()
        amount = mk.get("income", 0)
        if amount <= 0:
            return self.send(0x51a000f, struct.pack("<IB", 0, 1) + bytes(11))
        from .pcdata import money_room
        amount = money_room(ch, amount)
        if amount <= 0:
            return self.send(0x51a000f, struct.pack("<IB", 0, 1) + bytes(11))
        mk["income"] -= amount
        ch["money"] = ch.get("money", 0) + amount
        self.save()
        self.send(0x51a000f, struct.pack("<IB", amount, 0) + bytes(11))

    # ---------- visitor ----------
    def _market_owner(self, oid):
        o = self.server.players.get(oid)
        if not o or o is self or not o.in_world or o.ch["map"] != self.ch["map"]:
            return None
        mk = o.ch.get("market") or {}
        return o if mk.get("open") else None

    async def on_market_visit(self, p, f8):
        if not self.ch:
            return
        oid = struct.unpack_from("<I", p, 0)[0]
        o = self._market_owner(oid)
        if not o:
            return self.send(0x51a0001, bytes([1]) + bytes(15))
        self.market_viewing = oid
        mk = o.market()
        self.send(0x51a0001, bytes([0, 0, 0, 0]) + mk["name"].encode("latin-1", "replace")[:24].ljust(28, b"\0"))
        self.send(0x2040013, store_record(oid, mk))

    async def on_market_leave(self, p, f8):
        self.market_viewing = None
        self.send(0x51a0003, bytes(16))

    async def on_market_buy(self, p, f8):
        ch = self.ch
        if not ch:
            return
        oid = struct.unpack_from("<I", p, 0)[0]
        p3, flag = bytes(p[4:7]), p[7] if len(p) > 7 else 0
        n = str(lin(p3))
        o = self._market_owner(oid)
        e = o and o.market()["items"].get(n)
        res, price = 0, (e or {}).get("price", 0)
        if not o:
            res = NO_USER
        elif not e:
            res = NO_ITEM
        elif ch.get("money", 0) < price:
            res = NO_MONEY
        elif not flag and ch.get("cursor"):
            res = CURSOR_ITEM
        elif not flag:
            ch["cursor"] = e["item"]
        elif not self.place_item(e["item"]):
            res = BAG_FULL
        if not res:
            ch["money"] -= price
            self.save()
            log.info("%s bought %s from %s for %d", ch["name"], I.name(e["item"]), o.ch["name"], price)
        self.send(0x51a000d, struct.pack("<I", price if not res else 0) + p3 + bytes([res, flag]) + bytes(7))
        if not res:
            o.market_sold(int(n))

    def market_sold(self, cell):
        """Owner: the item of a cell is sold; the money waits in the shop's income, an empty shop closes."""
        mk = self.market()
        e = mk["items"].pop(str(cell))
        mk["income"] = mk.get("income", 0) + e["price"]
        self.save()
        self.send(0x51a000d, struct.pack("<I", e["price"]) + pos3(cell) + bytes([0, 0]) + bytes(7))
        if not mk["items"]:
            self.market_close()
