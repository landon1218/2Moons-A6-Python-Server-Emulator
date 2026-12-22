"""How a bot deals with other people: whispers and talk nearby, the trade window, parties and guild invitations.

BotSession.send() hands over what the server would show the bot's client (session.ASKED); a bot answers after the few seconds a
person needs, with the requests a client would send.  Whatever it says or does concerns only what the packet shows it.

Trading (trade.py is the server's side): the bot lays out what it has to sell to that player and names its price; for goods the
other side lays in it offers DIL.  It accepts when what it gets is worth what it gives, and looks again after every change."""
import logging, math, random, struct, time

from .. import items as I
from .. import party as PA
from .. import pcdata
from .. import skilleffects as SE
from .. import trade as TR
from . import chat, economy as EC

log = logging.getLogger("bots")
mono = time.monotonic
PARTY_LEVELS = 25                                    # a party with somebody further away in level is refused
BUY_AT, ENOUGH = 0.9, 0.97                           # share of an item's value a bot pays; of its price a bot takes


def later(lo, hi, fn): SE._later(random.uniform(lo, hi), fn)


def go(coro):
    import asyncio
    asyncio.ensure_future(coro)


class Social:
    def __init__(self, bot):
        self.bot = bot
        self.spoke = {}                              # player id -> when this bot answered last
        self.asked_price = 0                         # what the goods in the open trade shall cost
        self.told = None                             # the last thing said about the open trade
        self.look = 0                                # number of the latest change in the trade
        self.leave_at = 0.0                          # when a party with a player ends

    @property
    def p(self):
        return self.bot.brain.p if self.bot.brain else {}

    def alive(self):
        b = self.bot
        return bool(b.in_world and not b.closed and b.ch)

    def talks(self):
        m = self.bot.manager
        return not m or m.cfg.get("chat", True)

    def person(self, oid):
        """A real player's session."""
        q = self.bot.server.players.get(oid)
        return q if q and q.ch and not getattr(q, "is_bot", False) else None

    def busy(self):
        b = self.bot
        return b.dead or bool(b.duel) or mono() - b.last_combat < 4 or bool((b.ch.get("market") or {}).get("open"))

    # ---------- talk ----------
    def leveled(self, lv):
        if self.talks() and random.random() < self.p.get("chatty", 0.3):
            later(0.5, 2, lambda: self.alive() and chat.leveled(self.bot, lv))

    def whisper_to(self, q, text):
        if not q or not q.ch or not self.alive(): return
        a, t, x = (s.encode("latin-1", "replace") for s in (self.bot.ch["name"], q.ch["name"], text))
        go(self.bot.on_whisper(bytes([len(a), len(t), len(x[:200]), 0]) + a + t + x[:200], 0))

    def whisper(self, p):
        """0x5060000 {u8 l1, l2, l3, 0, sender, target, text}"""
        a, b_, c = p[0], p[1], p[2]
        name = pcdata.strip_tag(p[4:4 + a].decode("latin-1", "replace")).strip().lower(); text = p[4 + a + b_:4 + a + b_ + c].decode("latin-1", "replace")
        q = next((s for s in self.bot.server.players.values() if s.ch and s.ch["name"].lower() == name), None)
        if not q or getattr(q, "is_bot", False) or not self.talks(): return
        self.spoke[q.ch["id"]] = mono()
        later(1.5, 5, lambda: self.answer(q, text, lambda s: self.whisper_to(q, s)))

    def heard(self, p):
        """0x50d0003 {u32 speaker, u16 length, u16, text}: answers when spoken to by name, now and then to a greeting."""
        oid, n = struct.unpack_from("<IH", p, 0); q = self.person(oid); b = self.bot
        if not q or not self.talks() or not self.alive() or b.dist(*q.pos) > 14: return
        text = p[8:8 + n].split(b"\0")[0].decode("latin-1", "replace"); low = text.lower()
        me = b.ch["name"].lower() in low
        if not me and not (chat.kind(low) in ("hello", "party") and b.dist(*q.pos) < 9 and random.random() < 0.35 and mono() - self.spoke.get(oid, -999) > 120): return
        self.spoke[oid] = mono()
        later(1.5, 4, lambda: self.alive() and self.answer(q, low.replace(b.ch["name"].lower(), " "), b.say))

    def party_said(self, p):
        oid, n = struct.unpack_from("<IH", p, 0); q = self.person(oid)
        if not q or not self.talks() or mono() - self.spoke.get(oid, -999) < 8: return
        self.spoke[oid] = mono(); text = p[8:8 + n].split(b"\0")[0].decode("latin-1", "replace")
        later(1, 3, lambda: self.alive() and self.answer(q, text, self.party_say))

    def party_say(self, text):
        t = text.encode("latin-1", "replace")
        go(self.bot.on_party_chat(struct.pack("<IHH", self.bot.ch["id"], len(t) + 1, 0) + t + b"\0", 0))

    def answer(self, q, text, say):
        if not self.alive() or not q.ch: return
        b, k = self.bot, chat.kind(text.lower())
        if k == "party":
            if b.party: return say("already in a party")
            if self.party_ok(q): self.invite(q); return say(random.choice(("sure, inviting you", "ok", "yes lets go")))
            return say(random.choice(("not now", "our levels dont fit, sorry", "maybe later")))
        if k == "trade":
            goods = self.wares(q)
            if goods: return say("i have %s, open a trade with me" % ", ".join(I.name(e[1]) for e in goods[:2]))
            return say(random.choice(("nothing to sell right now", "show me what you have")))
        if k == "where": return say("%s, %d:%d" % (self.place(), *b.pos))
        if k == "level": return say("lvl %d" % b.ch["level"])
        if k == "duel": return say(random.choice(("send me the duel", "ok, one round", "not in the mood")))
        say(chat.answer(k))

    def place(self):
        from ..gamedata import data
        m = data().maps.get(self.bot.ch["map"], {})
        return m.get("name") or "map %d" % self.bot.ch["map"]

    # ---------- parties ----------
    def party_ok(self, q):
        return not self.busy() and abs(q.ch["level"] - self.bot.ch["level"]) <= PARTY_LEVELS

    def invite(self, q):
        t, s, n = q.ch["name"].encode("latin-1"), self.bot.ch["name"].encode("latin-1"), (self.bot.ch["name"] + "'s party").encode("latin-1")
        go(self.bot.on_party_invite(bytes([len(t), len(s), len(n), 0]) + t + s + n, 0))

    def party_asked(self, p):
        """0x5100003 {u8 l1, l2, l3, 0, invited, inviter, party}"""
        b = self.bot; ask = b.__dict__.get("party_ask")
        q = ask and b.server.players.get(ask[0])
        if not q or not q.ch: return
        known = getattr(q, "is_bot", False)
        yes = not b.party and (known and abs(q.ch["level"] - b.ch["level"]) <= 10 or not known and self.party_ok(q) and random.random() < 0.92)

        def reply():
            if not self.alive() or b.__dict__.get("party_ask") != ask: return
            if not yes: return go(b.on_party_refuse(bytes([0 if self.busy() else 1]), 0))
            go(b.on_party_accept(struct.pack("<I", ask[0]), 0))
            if not known:
                self.leave_at = mono() + 60 * random.uniform(1, 2) * self.p.get("hunt_minutes", 30)
                if self.talks(): later(1, 3, lambda: b.party and self.party_say(random.choice(("hi", "hey, thx for the inv", "lets go", "where to?"))))
        later(1.5, 4, reply)

    def friend(self):
        """The real player whose party this bot is in (the leader first), or None."""
        g = self.bot.party
        if not g: return None
        real = [m for m in g.members if m is not self.bot and m.ch and m.in_world and not getattr(m, "is_bot", False)]
        return next((m for m in real if m is g.leader), real[0] if real else None)

    def team_up(self):
        """Hunting bots of about one level at one place join up now and then."""
        b = self.bot; g = b.brain.ground if b.brain else None
        if b.party and len(b.party.members) >= 4 or not g or not b.manager: return
        if b.party and b.party.leader is not b: return
        for q in b.manager.online.values():
            if (q is not b and not q.party and not q.dead and q.brain and q.brain.ground and q.brain.ground.map == g.map and q.ch["map"] == b.ch["map"]
                    and b.dist(*q.pos) < 40 and abs(q.ch["level"] - b.ch["level"]) <= 8):
                return self.invite(q)

    def leave_party(self, words=None):
        b = self.bot
        if not b.party: return
        if words and self.talks(): self.party_say(words)
        go(b.on_party_leave(b"", 0))

    # ---------- guilds ----------
    def guild_asked(self, p):
        """0x09020003 {char guild[33], char inviter[25], ..}"""
        b = self.bot; ask = getattr(b, "_guild_invite", None)
        yes = bool(ask) and random.random() < 0.75

        def reply():
            if not self.alive(): return
            go(b.on_guild_invite_answer(p[:58] + bytes([int(yes)]) + bytes(5), 0))
            q = ask and self.person(ask[1])
            if q and self.talks(): self.whisper_to(q, random.choice(("thx for the invite!", "nice, thanks", "happy to join")) if yes else
                                                   random.choice(("no guild for me, thx", "not looking for a guild right now")))
        later(2, 6, reply)

    # ---------- the trade window ----------
    def wares(self, q, most=4):
        """What the bot would sell q: gear it does not need, first what q's class can wear; dearest first."""
        from . import market as MK
        b = self.bot; out = []
        for e in b.bag().entries:
            t = EC.t_of(e[1])
            if not t or t["kind"] not in ("weapon", "armor") or EC.is_ammo(t) or TR.tradable(e[1]) or EC.better(b, e[1]): continue
            v = MK.value(e[1])
            if v >= 100: out.append((q.can_wear(e[1]), v, e))
        out.sort(key=lambda o: (-bool(o[0]), -o[1]))
        return [e for _w, _v, e in out[:most]]

    def price(self, e):
        from . import market as MK
        return max(50, int(round(MK.value(e[1]) * min(2.2, max(1.2, self.p.get("markup", 1.8))), -1)))

    def trade_asked(self, p):
        b = self.bot; t = b.trade; q = t and t.sides[0].sess
        if not q: return
        yes = not self.busy()

        def reply():
            if not self.alive() or b.trade is not t: return
            b.stop()
            go(b.on_trade_answer(struct.pack("<I", 0 if yes and not self.busy() else 2), 0))
        later(1.2, 3.0, reply)

    def trade_opened(self, p):
        t = self.bot.trade; self.asked_price, self.told = 0, None
        q = t.other(self.bot).sess
        if getattr(q, "is_bot", False): return

        async def lay_out():
            if not self.alive() or self.bot.trade is not t or t.other(self.bot).offers or t.other(self.bot).money: return
            for e in self.wares(q):
                await self.bot.on_trade_bag(bytes(I.pos_split(e[0])) + b"\0", 0)
                if any(o[:2] == ("bag", e[0]) for o in t.of(self.bot).offers.values()): self.asked_price += self.price(e)
            if self.asked_price: self.tell("%s DIL for %s" % (format(self.asked_price, ","), "all of it" if len(t.of(self.bot).offers) > 1 else "it"))
            else: self.tell(random.choice(("nothing to sell, but show me what you have", "what do you have?")))
        later(1.0, 2.0, lambda: go(lay_out()))
        self.keep_watch(t)

    def keep_watch(self, t):
        """Nobody waits for ever in front of an open window."""
        def look():
            if self.bot.trade is not t: return
            if mono() - t.at > 150:
                self.tell("sorry, got to go"); return go(self.bot.on_trade_cancel(b"", 0))
            SE._later(10, look)
        SE._later(30, look)

    def trade_goods(self, p): self.think_again()
    def trade_money(self, p): self.think_again()

    def trade_accepts(self, p):
        if p and not p[0]: self.think_again(0.5, 1.2)

    def trade_over(self, p):
        code = struct.unpack_from("<I", p, 0)[0]
        self.look += 1
        if code == TR.DONE and self.told is not None:
            self.told = None
            if self.talks(): later(0.5, 1.5, lambda: self.alive() and self.bot.say(random.choice(("thanks!", "ty", "good deal", "nice, thx"))))
            if self.bot.manager: self.bot.manager.stats["trades"] += 1
            EC.wear_best(self.bot)

    def tell(self, text):
        if text != self.told:
            self.told = text
            self.bot.say(text)

    def think_again(self, lo=1.2, hi=2.4):
        """The other side changed something: judge the deal once they pause."""
        self.look += 1; n = self.look
        later(lo, hi, lambda: n == self.look and self.alive() and go(self.judge()))

    def worth(self, it):
        """DIL this bot pays for an item: more for something it would wear, nothing for what it has no use for."""
        from . import market as MK
        t = EC.t_of(it)
        if not t: return 0
        v = MK.value(it)
        if EC.better(self.bot, it): return int(v * 1.15)
        if t["kind"] in ("weapon", "armor") or MK.is_ah_worthy(self.bot, it): return int(v * BUY_AT)
        return I.sell_price(it) if not EC.is_quest_thing(t) else 0

    async def judge(self):
        b, t = self.bot, self.bot.trade
        if not t or not t.open: return
        me, they = t.of(b), t.other(b)
        if getattr(they.sess, "is_bot", False): return
        goods = sum(self.worth(o[2]) for o in they.offers.values())
        if goods and not they.money and me.offers and goods < self.asked_price * ENOUGH:
            # they are selling, not buying: take the own goods out again and offer DIL
            for cell in list(me.offers): await b.on_trade_item_back(bytes(I.pos_split(cell)) + b"\0", 0)
            self.asked_price = 0
        if not me.offers:
            if not they.offers:
                if me.money: await b.on_trade_money(struct.pack("<I", 0), 0)
                return
            if not goods and not they.money: return self.tell(random.choice(("no use for that, sorry", "i dont need that")))
            pay = max(0, min(goods, b.ch.get("money", 0) - EC.KEEP_DIL)) if goods else 0
            pay = int(pay // 10 * 10)
            if goods and pay < goods * 0.6 and not they.money: return self.tell("i cant afford that, sorry")
            if pay != me.money: await b.on_trade_money(struct.pack("<I", pay), 0)
            if b.trade is t and me.money == pay:
                self.tell("i give you %s DIL" % format(pay, ",") if pay else "thank you!")
                await b.on_trade_lock(b"\0", 0)
            return
        have = they.money + goods
        if have >= self.asked_price * ENOUGH:
            self.tell("deal")
            return await b.on_trade_lock(b"\0", 0)
        if they.money or they.offers: self.tell("%s DIL and its yours" % format(self.asked_price - goods, ","))
