"""Bots and player shops (market.py, family 0x51a), and bot-to-bot trades.

Sellers: a shopkeeper bot keeps its better loot (keep()), and in town now and then sets up a shop with it: the items
go in through on_market_put (cursor -> shop slot, a price), the shop opens with on_market_open and the bot shows the
seller sign the way a client does (MOVE state 0x11 OPENMARKET + title, relayed; 0x5070000 +0x20 carries the title for
viewers who arrive later).  It sits there for a while, then closes (market_close puts the rest back in the bag).
Real players buy from it with the normal Market window: it is the same server code as a player's shop.

Buyers: a bot in town looks through the open shops on its map (bots' and players') for gear it would wear and pays
the asking price if it is fair (on_market_visit + on_market_buy, like a client).

Bot-to-bot trades: two bots idle in the same town meet; one hands over an item the other would wear for DIL
(both records change in one step and are saved), and both say a line about it.
"""
import asyncio, logging, math, random, struct, time

from .. import ah_seeder as AHS
from .. import auction as AU
from .. import items as I
from .. import market as MK
from ..world import moveinfo
from . import economy as EC

log = logging.getLogger("bots")

ST_OPENMARKET = 0x11
SHOP_NAMES = ["%s's goods", "Cheap stuff", "Gear for sale", "Bargains!", "%s trading", "Loot sale", "Good prices",
              "Weapons & armor", "Everything must go", "Fair deals"]
MIN_VALUE = 1500                  # NPC sell price from which loot is worth a shop slot
AH_MIN_VALUE = 5000               # market DIL threshold for listing unneeded loot on Global AH


def value(it):
    """What an item is worth to bots: NPC base raised for upgrade (+ulv), options, sockets, and rare stones."""
    it = I.norm(it)
    t = EC.t_of(it)
    base = max(I.sell_price(it), I.unit_price(it, t.get("price", 0)) // 3 if t else 0)
    ulv = int(t.get("ulv") or 0) if t else 0
    ulv_mult = 1.0 + 0.65 * ulv + 0.30 * ulv * ulv
    opt_mult = 1.0 + 0.5 * len(it.get("o") or ()) + 0.35 * len(it.get("s") or ())
    return int(base * ulv_mult * opt_mult)


def is_ah_worthy(bot, it):
    """True when `it` is an expensive, upgraded, or rare item the bot does not need and should list on the Global AH."""
    it = I.norm(it)
    t = EC.t_of(it)
    if not t or EC.is_potion(t) or EC.is_ammo(t) or EC.is_return_scroll(t) or EC.is_quest_thing(t):
        return False
    if EC.better(bot, it):
        return False
    if t["idx"] not in AU.categories():
        return False
    from .. import pets
    if t["idx"] in pets.AWAKE or t["idx"] in pets.ASLEEP:
        return False
    ulv = int(t.get("ulv") or 0)
    opts = len(it.get("o") or ())
    socks = len(it.get("s") or ())
    if ulv >= 1 or opts >= 2 or socks >= 1:
        return True
    if t["kind"] in ("weapon", "armor"):
        return value(it) >= MIN_VALUE or AHS.fit_price(it, variance=False) >= AH_MIN_VALUE
    if t["kind"] == "etc":
        nm = (t.get("name") or "").lower()
        if t.get("type") == 6 or any(w in nm for w in ("argate", "mavric", "wing", "ring", "necklace", "bracelet", "ruby", "sapphire", "emerald", "topaz", "pyramid", "rhombus")):
            return AHS.fit_price(it, variance=False) >= AH_MIN_VALUE
    return False


class Market:
    def __init__(self, mgr):
        self.mgr = mgr
        self.world = mgr.world

    def keep(self, bot):
        """Bag positions (e[0]) a bot keeps (instead of vendoring to NPC) for Global AH or Personal Shop."""
        if not bot.brain or not self.mgr.cfg.get("shops", True):
            return set()
        out = set()
        shopkeeper = bool(bot.brain.p.get("shopkeeper"))
        for e in bot.bag().entries:
            if is_ah_worthy(bot, e[1]):
                out.add(e[0])
                continue
            if shopkeeper:
                t = EC.t_of(e[1])
                if t and t["kind"] in ("weapon", "armor") and not EC.is_ammo(t) and value(e[1]) >= MIN_VALUE:
                    out.add(e[0])
        return out

    def list_unneeded_on_ah(self, bot, max_new=6):
        """List unneeded expensive/upgraded items from `bot`'s bag onto the persistent Global Auction House.
        Returns list of (listing_id, item_name, price) created."""
        db = getattr(self.world, "db", None)
        ch = getattr(bot, "ch", None)
        if not db or not ch or not hasattr(db, "ah_add"):
            return []
        if hasattr(bot, "deliver_auction_payouts"):
            bot.deliver_auction_payouts()
        existing = db.ah_list(ch["id"])
        room = AU.MAX_PLAYER_LISTINGS - len(existing)
        if room <= 0:
            return []
        # Equip anything better first so bots NEVER sell upgrades they actually need!
        EC.wear_best(bot)
        markup = bot.brain.p.get("markup", 1.05) if getattr(bot, "brain", None) else 1.0
        markup = max(0.85, min(1.35, markup * 0.55 if markup > 1.5 else markup))
        listed = []
        bag = bot.bag()
        for e in list(bag.entries):
            if len(listed) >= min(room, max_new):
                break
            if not is_ah_worthy(bot, e[1]):
                continue
            it = I.norm(e[1])
            price = AHS._nice_round(AHS.fit_price(it, variance=True) * markup)
            bag.remove(e)
            lid = db.ah_add(ch["id"], ch["name"], price, it, time.time())
            iname = I.name(it)
            listed.append((lid, iname, price))
            log.info("bot %s listed %s on Auction House for %s DIL (id=%d)", ch["name"], iname, f"{price:,}", lid)
        if listed:
            bot.save()
        return listed

    # ---------------------------------------------------------------- in town
    async def town(self, brain):
        b = brain.bot
        await self.browse(brain)
        if self.mgr.cfg.get("shops", True):
            self.list_unneeded_on_ah(b)
        if self.mgr.cfg.get("trade", True) and brain.p.get("trader"):
            await self.trade(brain)
        kept = self.keep(b)
        goods = [e for e in b.bag().entries if e[0] in kept]
        if brain.p.get("shopkeeper") and len(goods) >= 2 and random.random() < 0.5:
            await self.sell_session(brain, goods)

    async def sell_session(self, brain, goods):
        b, ch = brain.bot, brain.bot.ch
        spot = self.stall_spot(b)
        if not spot:
            return
        await brain.go(*spot, r=1.5)
        b.stop()
        mk = b.market()
        cell = 0
        for e in goods[:20]:
            while str(cell) in mk["items"]:
                cell += 1
            price = int(value(e[1]) * brain.p.get("markup", 2.0) * random.uniform(0.9, 1.15))
            price = max(100, min(MK.MAX_PRICE, round(price, -1)))
            if not b.to_cursor(e):
                continue
            b.inbox.clear()
            await b.on_market_put(MK.pos3(cell) + b"\0" + struct.pack("<I", price), 0)
            r = b.take(0x51a0009)
            if not r or r[0] != 0:
                b.cursor_back()
            cell += 1
        if not mk["items"]:
            return
        name = random.choice(SHOP_NAMES)
        name = (name % ch["name"] if "%s" in name else name)[:24]
        b.inbox.clear()
        await b.on_market_open(name.encode("latin-1", "replace").ljust(28, b"\0"), 0)
        r = b.take(0x51a0005)
        if not r or r[0] != 0:
            b.market_close(notify=False)
            return
        self.show_sign(b)
        brain.state = "shop %s" % name
        log.info("bot %s opened shop '%s' with %d items on map %d", ch["name"], name, len(mk["items"]), ch["map"])
        until = time.monotonic() + random.uniform(8, 30) * 60
        sold0 = len(mk["items"])
        while time.monotonic() < until and mk.get("open"):
            await brain.sleep(5)
            if not mk["items"]:
                break
        sold = sold0 - len(mk["items"])
        self.mgr.stats["sales"] += sold
        if mk.get("open"):
            b.market_close(notify=False)
        if mk.get("income"):
            ch["money"] = ch.get("money", 0) + mk["income"]
            mk["income"] = 0
            b.save()
        b.stand()
        log.info("bot %s closed its shop, %d sold", ch["name"], sold)

    def show_sign(self, b):
        """The seller sign: MOVE state 0x11 + the shop's title at +0x20 (what the client sends when its shop opens)."""
        mi = bytearray(moveinfo(b.pos[0], b.pos[1], 1, b.ch.get("dir", 0), ahead=0, style=b.hand_style()))
        mi[11] = ST_OPENMARKET
        b.last_mi = bytes(mi)
        title = b.market_title().encode("latin-1", "replace")[:24]
        pl = struct.pack("<I", b.ch["id"]) + b.last_mi + bytes(3) + title.ljust(0x20, b"\0")
        for q in self.world.players_on(b.ch["map"]):
            if q is not b and b.ch["id"] in q.known_pc:
                q.send(0x50d0000, pl)

    def stall_spot(self, b):
        """A free walkable spot a few tiles from where the bot stands, away from other open shops."""
        from . import nav
        g = nav.grid(b.ch["map"])
        shops = [q.pos for q in self.world.players_on(b.ch["map"]) if (q.ch.get("market") or {}).get("open")]
        for _ in range(30):
            a, d = random.uniform(0, 2 * math.pi), random.uniform(3, 14)
            x, y = b.pos[0] + math.cos(a) * d, b.pos[1] + math.sin(a) * d
            if g.walkable(x, y) and all(math.hypot(x - p[0], y - p[1]) > 3 for p in shops):
                return x, y
        return None

    # ---------------------------------------------------------------- buying from shops
    async def browse(self, brain):
        b, ch = brain.bot, brain.bot.ch
        budget = (ch.get("money", 0) - EC.KEEP_DIL) // 2
        if budget <= 0:
            return
        best = None
        for q in self.world.players_on(ch["map"]):
            mk = q.ch.get("market") or {}
            if q is b or not mk.get("open"):
                continue
            for n, e in mk.get("items", {}).items():
                if e["price"] > budget or e["price"] > value(e["item"]) * 4:
                    continue
                if EC.better(b, e["item"]):
                    s = EC.gear_score(EC.t_of(e["item"]))
                    if best is None or s > best[0]:
                        best = (s, q, n, e)
        if not best:
            return
        _s, q, n, e = best
        try:
            await brain.go(q.pos[0], q.pos[1], r=3.0, limit=60)
        except Exception:
            return
        b.inbox.clear()
        await b.on_market_visit(struct.pack("<I", q.ch["id"]), 0)
        await b.on_market_buy(struct.pack("<I", q.ch["id"]) + MK.pos3(int(n)) + b"\1", 0)
        r = b.take(0x51a000d)
        await b.on_market_leave(b"", 0)
        if r and r[7] == 0:
            log.info("bot %s bought %s from %s's shop for %d", ch["name"], I.name(e["item"]), q.ch["name"], e["price"])
            self.mgr.stats["sales"] += 1
            EC.wear_best(b)

    # ---------------------------------------------------------------- bot <-> bot
    async def trade(self, brain):
        """Offer a bot nearby an item it would wear, for DIL."""
        b, ch = brain.bot, brain.bot.ch
        mine = [e for e in b.bag().entries if (t := EC.t_of(e[1])) and t["kind"] in ("weapon", "armor") and not EC.is_ammo(t)]
        if not mine:
            return
        for q in self.mgr.online.values():
            if q is b or q.ch["map"] != ch["map"] or q.dead or not q.brain or not q.brain.state.startswith("town"):
                continue
            if math.hypot(q.pos[0] - b.pos[0], q.pos[1] - b.pos[1]) > 40:
                continue
            for e in mine:
                if not EC.better(q, e[1]):
                    continue
                price = max(50, int(round(value(e[1]) * random.uniform(1.1, 1.8), -1)))     # (round(x, -1) of a float is a float)
                if q.ch.get("money", 0) - EC.KEEP_DIL < price:
                    continue
                try:
                    await brain.go(q.pos[0], q.pos[1], r=2.5, limit=40)
                except Exception:
                    return
                if self.swap(b, q, e, price):
                    b.say(random.choice(["here you go", "deal", "enjoy", "good luck with it"]))
                    q.say(random.choice(["thanks!", "ty", "nice", "perfect"]))
                return

    def swap(self, seller, buyer, e, price):
        """Item for DIL, both sides at once (what a finished trade window does)."""
        price = int(price)
        if e not in seller.bag().entries or buyer.ch.get("money", 0) < price or buyer.bag().free_spot(e[1]) is None:
            return False
        seller.bag().remove(e)
        if buyer.bag().add(e[1]) is None:
            seller.bag().entries.append(e)
            return False
        buyer.ch["money"] -= price
        seller.ch["money"] = seller.ch.get("money", 0) + price
        seller.save()
        buyer.save()
        EC.wear_best(buyer)
        self.mgr.stats["trades"] += 1
        log.info("bot trade: %s sold %s to %s for %d DIL", seller.ch["name"], I.name(e[1]), buyer.ch["name"], price)
        return True

    def tick(self):
        pass
