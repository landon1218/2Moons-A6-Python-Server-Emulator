"""Player bots: characters on accounts bot_NNNN that log in on their own schedule and play (see server/BOTS.md).

    world.bots = BotManager(world)      (World.__init__ when config "bots": {"enabled": true})
    world.bots.run()                    started next to world.tick_loop() by run_server.py

The roster (who the bots are, their personalities and play times) is kept in server_state["bots"]; everything a bot
owns or has done (level, gear, money, quests, shop) is in its character record like any player's.
"""
import asyncio, logging, random, secrets, time

from .. import pcdata
from . import chat

log = logging.getLogger("bots")

DEFAULTS = {"enabled": False, "population": 30, "min_online": 4, "max_online": 20, "logins_per_cycle": 3,
            "chat": True, "shops": True, "trade": True, "quests": True, "parties": True, "always_on": False}
# class weights (pc/pcclass.csv columns: 0 Knight 1 Hunter 2 Magician 3 Summoner 4 Segnale 5 Bagi, 6.. A11 classes)
CLASS_WEIGHT = {0: 14, 1: 14, 2: 12, 3: 10, 4: 10, 5: 10, 6: 6, 7: 6, 9: 5, 10: 5, 11: 4, 12: 4}


def minute_of_day(t=None):
    lt = time.localtime(t)
    return lt.tm_hour * 60 + lt.tm_min


def in_window(windows, minute):
    for start, length in windows:
        end = start + length
        if start <= minute < end or (end > 1440 and minute < end - 1440):
            return True
    return False


class BotManager:
    def __init__(self, world, cfg=None):
        self.world = world
        self.cfg = dict(DEFAULTS, **((cfg if cfg is not None else world.cfg.get("bots")) or {}))
        self.roster = world.db.get_state("bots") or {"next": 1, "bots": []}
        self.online = {}                 # char id -> BotSession
        self.load = {}                   # hunting ground -> bots there
        self.stats = {"kills": 0, "logins": 0, "trades": 0, "sales": 0, "quests": 0}
        self.forced = None               # .bots on N: keep N online whatever the clock says
        self.rnd = random.Random()
        from .quests import Questing
        from .market import Market
        self.questing = Questing(self)
        self.market = Market(self)
        self.task = None
        self.round = 0.0                 # when the first bot began in this round of the event loop

    BUDGET = 0.004                       # seconds the bots together may think before the network is looked at again

    def turn(self):
        """May a bot think now?  No: again in the next round."""
        now = time.perf_counter()
        if not self.round:
            self.round = now
            asyncio.get_running_loop().call_soon(setattr, self, "round", 0.0)
            return True
        return now - self.round < self.BUDGET

    # ---------------------------------------------------------------- roster
    def save_roster(self):
        self.world.db.set_state("bots", self.roster)

    def entry(self, cid):
        return next((e for e in self.roster["bots"] if e["cid"] == cid), None)

    def persona(self):
        r = self.rnd
        return {"chatty": round(r.uniform(0.05, 0.6), 2), "potions": r.choice((15, 20, 30, 40)),
                "hunt_minutes": r.choice((15, 20, 30, 45)), "drink_at": round(r.uniform(0.35, 0.55), 2),
                "swing": round(r.uniform(0.95, 1.25), 2), "shopkeeper": r.random() < 0.35,
                "markup": round(r.uniform(1.4, 3.5), 2), "quester": r.random() < 0.75, "trader": r.random() < 0.5}

    def windows(self):
        """1-3 play times a day: (start minute, length), evenings most likely."""
        r, out = self.rnd, []
        for _ in range(r.choice((1, 1, 2, 2, 3))):
            hour = r.choices(range(24), weights=[2, 1, 1, 1, 1, 1, 2, 3, 3, 3, 3, 4, 5, 4, 4, 4, 5, 6, 8, 9, 9, 8, 6, 4])[0]
            out.append([hour * 60 + r.randrange(60), r.choice((30, 45, 60, 90, 120, 180, 240))])
        return out

    def create_bot(self, cls=None):
        n = self.roster["next"]
        self.roster["next"] = n + 1
        db = self.world.db
        acc, err = db.login("bot_%04d" % n, secrets.token_hex(16), auto_create=True)
        if err or not acc:
            log.warning("bot account bot_%04d: error %s", n, err)
            return None
        if cls is None:
            cls = self.rnd.choices(list(CLASS_WEIGHT), weights=list(CLASS_WEIGHT.values()))[0]
        if cls not in pcdata.tables().classes:
            cls = 0
        for _ in range(30):
            name = chat.make_name(self.rnd)
            cid = db.create_char(acc, 0, name, pcdata.new_char(cls, 0))
            if cid:
                break
        else:
            return None
        e = {"cid": cid, "acc": acc, "name": name, "cls": cls, "persona": self.persona(), "windows": self.windows(),
             "created": int(time.time()), "logins": 0, "played_s": 0}
        self.roster["bots"].append(e)
        self.save_roster()
        log.info("created bot %s (class %d, account bot_%04d), plays at %s", name, cls, n, e["windows"])
        return e

    def ensure_population(self):
        while len(self.roster["bots"]) < int(self.cfg["population"]):
            if not self.create_bot():
                break

    # ---------------------------------------------------------------- online / offline
    def wanted(self):
        """Roster entries that should be online now, in login priority order."""
        if self.forced is not None:
            return self.roster["bots"][:self.forced]
        if self.cfg.get("always_on"):
            return self.roster["bots"][:int(self.cfg["max_online"])]
        m = minute_of_day()
        want = [e for e in self.roster["bots"] if in_window(e["windows"], m)]
        if len(want) < int(self.cfg["min_online"]):
            # top up with the bots whose next play time is nearest
            rest = [e for e in self.roster["bots"] if e not in want]
            rest.sort(key=lambda e: min(((s - m) % 1440) for s, _l in e["windows"]))
            want += rest[:int(self.cfg["min_online"]) - len(want)]
        return want[:int(self.cfg["max_online"])]

    async def login(self, e):
        from .session import BotSession
        from .brain import Brain
        w = self.world
        if e["cid"] in w.players:
            return None
        ch = w.db.char(e["cid"])
        if not ch:
            log.warning("bot %s: character %d is gone, dropped from the roster", e["name"], e["cid"])
            self.roster["bots"].remove(e)
            self.save_roster()
            return None
        bot = BotSession(w, ch, e["acc"], self)
        bot.enter()
        bot.brain = Brain(bot, self, e["persona"])
        bot.brain.start()
        bot.online_since = time.monotonic()
        self.online[e["cid"]] = bot
        e["logins"] = e.get("logins", 0) + 1
        self.stats["logins"] += 1
        return bot

    async def logout(self, cid, quiet=False):
        bot = self.online.pop(cid, None)
        if not bot:
            return
        if bot.brain and bot.brain.task:
            bot.brain.task.cancel()
            try:
                await bot.brain.task
            except (asyncio.CancelledError, Exception):
                pass
        if not quiet and not bot.dead and bot.brain.p.get("chatty", 0) > random.random():
            chat.bye(bot)
        e = self.entry(cid)
        if e:
            e["played_s"] = int(e.get("played_s", 0) + time.monotonic() - getattr(bot, "online_since", time.monotonic()))
        await bot.leave()

    async def schedule(self):
        want = self.wanted()
        ids = {e["cid"] for e in want}
        now = time.monotonic()
        for cid, bot in list(self.online.items()):
            if cid not in ids and now - getattr(bot, "online_since", now) > 300:
                await self.logout(cid)
        n = 0
        for e in want:
            if e["cid"] not in self.online and n < int(self.cfg["logins_per_cycle"]):
                if await self.login(e):
                    n += 1
        if n:
            self.save_roster()

    async def run(self):
        await asyncio.sleep(3)
        try:
            self.ensure_population()
        except Exception:
            log.exception("bot population")
        log.info("bots: %d in the roster, %d-%d online", len(self.roster["bots"]), self.cfg["min_online"], self.cfg["max_online"])
        while True:
            try:
                await self.schedule()
                self.market.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("bot schedule")
            await asyncio.sleep(8 + random.random() * 4)

    def start(self):
        self.task = asyncio.get_running_loop().create_task(self.run())
        return self.task

    async def stop_all(self):
        for cid in list(self.online):
            await self.logout(cid, quiet=True)

    # ---------------------------------------------------------------- reports
    def status(self):
        lines = ["bots: %d roster, %d online, kills %d, trades %d, shop sales %d, quests %d" % (
            len(self.roster["bots"]), len(self.online), self.stats["kills"], self.stats["trades"], self.stats["sales"],
            self.stats["quests"])]
        for bot in sorted(self.online.values(), key=lambda b: -b.ch["level"]):
            ch = bot.ch
            lines.append("%s L%d c%d map %d (%d,%d) %s %d DIL" % (ch["name"], ch["level"], ch["cls"], ch["map"], bot.pos[0],
                                                                  bot.pos[1], bot.brain.state if bot.brain else "-",
                                                                  ch.get("money", 0)))
        return lines


def command(world, a):
    """.bots [status|on N|off|auto|spawn N|kick NAME|where NAME]"""
    mgr = getattr(world, "bots", None)
    if mgr is None:
        return "Bots are off (config.json \"bots\": {\"enabled\": true})."
    sub = a[0].lower() if a else "status"
    loop = asyncio.get_event_loop()
    if sub == "status":
        return "\n".join(mgr.status()[:12])
    if sub == "on":
        mgr.forced = max(0, int(a[1])) if len(a) > 1 else int(mgr.cfg["max_online"])
        while len(mgr.roster["bots"]) < mgr.forced:
            if not mgr.create_bot():
                break
        loop.create_task(mgr.schedule())
        return "keeping %d bots online" % mgr.forced
    if sub == "off":
        mgr.forced = 0
        loop.create_task(mgr.stop_all())
        return "all bots log out"
    if sub == "auto":
        mgr.forced = None
        return "bots follow their play times again"
    if sub == "spawn":
        n = int(a[1]) if len(a) > 1 else 1
        made = [mgr.create_bot() for _ in range(n)]
        return "created %s" % ", ".join(e["name"] for e in made if e)
    if sub in ("kick", "where") and len(a) > 1:
        name = a[1].lower()
        bot = next((b for b in mgr.online.values() if b.ch["name"].lower() == name), None)
        if not bot:
            return "no bot %s online" % a[1]
        if sub == "kick":
            loop.create_task(mgr.logout(bot.ch["id"]))
            return "%s logs out" % bot.ch["name"]
        return "%s map %d (%d,%d) %s" % (bot.ch["name"], bot.ch["map"], bot.pos[0], bot.pos[1], bot.brain.state)
    return ".bots status | on N | off | auto | spawn N | kick NAME | where NAME"
