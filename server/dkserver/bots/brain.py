"""A bot's life: one asyncio task per online bot.

    life:  town errands (sell, potions, ammunition, gear, quests, own shop)  ->  pick a hunting ground
           -> travel there (walk, warp triggers, teleporters, gates)  ->  hunt + loot until the bag is full, the potions
           are gone or the ground is too easy  ->  home  ->  again
Death is an interrupt (Died): wait a few seconds like a player reading the death window, respawn, start over in town.
Every wait is short (<= 0.5 s), so a bot reacts to being hit, dying or being logged out within half a second.
"""
import asyncio, logging, math, random, struct, time

from ..gamedata import data
from .. import duel as DU, square as SQ
from .. import items as I
from . import nav, economy as EC, chat

log = logging.getLogger("bots")

mono = time.monotonic
TOWNS = (0, 7)


class Died(Exception):
    pass


class Stuck(Exception):
    pass


class Dueling(Exception):
    """Somebody's duel request was accepted."""


class Trading(Exception):
    """A trade window is open."""


class InArena(Exception):
    """Stands in a hall of the Colosseum."""


class Following(Exception):
    """In a party with a player: goes where they go."""


class Defending(Exception):
    """The town is raided by a custom event: helps to beat it back."""


# stat builds: share of the points per level for (str, dex, con, spr)
BUILDS = {"melee": (0.55, 0.10, 0.35, 0.0), "range": (0.10, 0.60, 0.30, 0.0), "magic": (0.0, 0.10, 0.30, 0.60)}


class Rival:
    """A player as something BotSession.swing can aim at."""
    def __init__(self, s):
        self.oid, (self.x, self.y) = s.ch["id"], s.pos


class Brain:
    def __init__(self, bot, manager, persona):
        self.bot, self.mgr, self.p = bot, manager, persona
        self.world = bot.server
        self.ground = None
        self.ignore = {}                  # monster oid -> until (gave up on it)
        self.banned = set()               # map edges that did not work for this bot
        self.bad_grounds = {}             # (map, mob, x, y) -> until
        self.task = None
        self.state = "start"
        self.kills = 0
        self.started = mono()
        self.last_town = 0.0              # when the errands were last run
        self.following = False            # in follow()
        self.defending = False            # in defend()
        self.brave = random.random() < 0.8                       # comes to help when a town is raided
        self.next_alarm = 0.0
        self.next_team = self.started + random.uniform(20, 120)

    # ---------------------------------------------------------------- plumbing
    def start(self):
        self.task = asyncio.get_running_loop().create_task(self.run())
        return self.task

    async def run(self):
        b, do = self.bot, self.life                   # each of these may be interrupted by any other
        while b.in_world:
            now, do = do, self.life
            try:
                await self.nap(0.05)                     # never round and round without letting go of the world
                await now()
            except Died:
                do = self.after_death
            except Dueling:
                do = self.duel
            except Trading:
                do = self.trade
            except InArena:
                do = self.arena
            except Following:
                do = self.follow
            except Defending:
                do = self.defend
            except Stuck as e:
                log.info("bot %s stuck (%s) in map %d at (%d,%d), state %s", b.ch["name"], e, b.ch["map"],
                         b.pos[0], b.pos[1], self.state)
                do = self.recover
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("bot %s brain", b.ch["name"])
                await self.nap(5)

    def check(self):
        if self.bot.arena: raise InArena()
        if self.bot.dead:
            raise Died()
        if self.bot.duel and self.bot.duel.state in (DU.COUNT, DU.FIGHT):
            raise Dueling()
        if self.bot.trade and self.bot.trade.open:
            raise Trading()
        if not self.following and self.bot.party and self.bot.social.friend():
            raise Following()
        if self.brave and not self.following and not self.defending and mono() >= self.next_alarm:
            self.next_alarm = mono() + 3
            if self.raider(): raise Defending()

    async def nap(self, s):
        """asyncio.sleep, and then this bot's turn: many bots waking up at once must not hold up the players (BotManager.turn)."""
        await asyncio.sleep(s)
        while not self.mgr.turn(): await asyncio.sleep(0)

    async def breathe(self):
        await self.nap(0)

    async def sleep(self, s):
        end = mono() + s
        while True:
            self.check()
            left = end - mono()
            if left <= 0:
                return
            await self.nap(min(0.5, left))
            self.heal()

    async def wait_hold(self):
        while mono() < self.bot.hold_until:
            await self.nap(0.3)

    def dist(self, x, y):
        return math.hypot(self.bot.pos[0] - x, self.bot.pos[1] - y)

    def heal(self):
        b = self.bot
        if b.dead or not b.in_world:
            return
        ch = b.ch
        if ch["hp"] < b.most_hp() * self.p.get("drink_at", 0.45):
            EC.drink(b, EC.HP_POT)
        elif b.most_mp() and ch["mp"] < b.most_mp() * 0.25:
            EC.drink(b, EC.MP_POT)

    def alloc_stats(self):
        b, ch = self.bot, self.bot.ch
        pts = ch.get("statpoint", 0)
        if pts <= 0:
            return
        w = BUILDS[b.PRIMARY.get(ch["cls"], "melee")]
        adds = [int(pts * k) for k in w]
        adds[max(range(4), key=lambda i: w[i])] += pts - sum(adds)
        if sum(adds) > 0:
            b._apply_stats(adds)

    # ---------------------------------------------------------------- walking
    async def go(self, x, y, r=1.6, run=True, limit=180):
        """Walk until within r tiles of (x, y).  Raises Stuck when there is no way."""
        b = self.bot
        g = nav.grid(b.ch["map"])
        if not g.walkable(x, y):
            spot = g.nearest_walkable(x, y, 8)
            if spot:
                x, y = spot
                r = max(r, 1.0)
        tries, last, t_end = 0, None, mono() + limit
        while self.dist(x, y) > r:
            self.check()
            foe = self.attacker()
            if foe is not None:
                await self.fight(foe)
                await self.loot()
                b.path, b.leg = [], None
            if mono() > t_end:
                raise Stuck("walk timeout")
            if not b.walking:
                if last is not None and math.hypot(b.pos[0] - last[0], b.pos[1] - last[1]) < 0.5:
                    tries += 1
                if tries >= 3:
                    raise Stuck("cannot reach (%d,%d)" % (x, y))
                last = b.pos
                await g.find(*b.pos, x, y, self.breathe)
                if not b.walk_to(x, y, run):
                    tries += 1
                    await self.sleep(0.4)
                    continue
            await self.nap(0.3)
            self.heal()
        if b.walking:
            b.stop()

    def attacker(self):
        """A monster close by that has picked this bot as its target, or None."""
        b = self.bot
        return next((m for m in self.world.hunted_by(self.world.map(b.ch["map"]), b.ch["id"]) if self.dist(m.x, m.y) < 6), None)

    async def wander(self, cx, cy, radius=8):
        g = nav.grid(self.bot.ch["map"])
        for _ in range(8):
            a, d = random.uniform(0, 2 * math.pi), random.uniform(2, radius)
            x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
            if g.walkable(x, y):
                try:
                    await self.go(x, y, r=1.0, run=False, limit=30)
                except Stuck:
                    pass
                return

    # ---------------------------------------------------------------- travel
    async def travel(self, dst_map, spot=None):
        b = self.bot
        hops = 0
        while b.ch["map"] != dst_map:
            hops += 1
            if hops > 8:
                raise Stuck("too many hops to map %d" % dst_map)
            legs = nav.route(b.ch["map"], dst_map, b.ch["level"], b.ch.get("money", 0), self.banned)
            if not legs:
                raise Stuck("no way to map %d" % dst_map)
            e = legs[0]
            key = (e.src, e.dst, e.kind, e.at)
            self.state = "travel %d->%d" % (e.src, e.dst)
            try:
                await self.go(e.at[0], e.at[1], r=1.0 if e.kind == "warp" else 3.5)
            except Stuck:
                self.banned.add(key)
                continue
            if not await self.use_edge(e):
                self.banned.add(key)
        if spot:
            await self.go(spot[0], spot[1], r=2.5)

    def npc_oid(self, idx):
        for oid, n in self.world.map(self.bot.ch["map"]).npcs.items():
            if n["idx"] == idx:
                return oid, n
        return None, None

    async def use_edge(self, e):
        b = self.bot
        before = b.ch["map"]
        b.stop()
        b.inbox.clear()
        if e.kind == "warp":
            await b.on_warp_trigger(struct.pack("<H", e.warp), 0)
        elif e.kind == "tele":
            oid, n = self.npc_oid(e.npc)
            if not oid:
                return False
            b.teleport_npc = (oid, e.fly)
            await b.on_teleport_pick(struct.pack("<HHB", e.npc, e.fly, e.unit), 0)
        elif e.kind == "gate":
            oid, n = self.npc_oid(e.npc)
            if not oid:
                return False
            k = next((k for k, (jt, _ji) in enumerate(data().npc_jobs(n["idx"])["jobs"]) if jt == 96), None)
            if k is None:
                return False
            await b.on_npc_job(struct.pack("<IB", oid, k), 0)
        b.place(*b.pos)
        await self.wait_hold()
        if b.ch["map"] == before:
            return False
        log.info("bot %s: %s map %d -> %d", b.ch["name"], e.kind, before, b.ch["map"])
        return True

    async def go_home(self):
        b, ch = self.bot, self.bot.ch
        town = ch.get("rmap", 0)
        if ch["map"] == town:
            return
        self.state = "home"
        for e in list(b.bag().entries):
            if EC.is_return_scroll(EC.t_of(e[1])) and b.use_entry(e):
                b.place(*b.pos)
                await self.wait_hold()
                if ch["map"] == town:
                    return
        await self.travel(town, (ch.get("rx", 232), ch.get("ry", 158)))

    # ---------------------------------------------------------------- the life loop
    async def life(self):
        b = self.bot
        await self.sleep(random.uniform(1.0, 4.0))
        if random.random() < 0.3:
            chat.hello(self)
        while True:
            await self.nap(0.2)                          # whatever comes back at once below: the world must get its turn
            self.alloc_stats()
            await b.book.learn()
            EC.wear_best(b)
            self.ensure_ammo()
            if self.need_town():
                await self.go_home()
                await self.town()
            g = self.pick_ground()
            if not g:
                self.state = "idle"
                await self.wander(*b.pos)
                await self.sleep(random.uniform(5, 15))
                continue
            self.ground = g
            self.mgr.load[(g.map, g.mob, g.x, g.y)] = self.mgr.load.get((g.map, g.mob, g.x, g.y), 0) + 1
            try:
                try:
                    await self.travel(g.map, (g.x, g.y))
                except Stuck:
                    self.bad_grounds[(g.map, g.mob, g.x, g.y)] = mono() + 1800
                    raise
                why = await self.hunt(g)
            finally:
                k = (g.map, g.mob, g.x, g.y)
                self.mgr.load[k] = max(0, self.mgr.load.get(k, 1) - 1)
                self.ground = None
            if why in ("bag", "potions", "time"):
                self.last_town = 0.0                     # errands are due

    def need_town(self):
        """Is a trip to town worth it: first round, bag filling up, potions or ammunition low, quests to hand in, or a
        while since the last visit (the bot is already in town: then every 10 minutes)."""
        b, ch = self.bot, self.bot.ch
        if not self.last_town:
            return True
        at_home = ch["map"] == ch.get("rmap", 0) or ch["map"] in TOWNS
        since = mono() - self.last_town
        if since > (600 if at_home else 1800):
            return True
        if self.free_cells() < 12 or len(EC.junk(b)) >= 15:
            return True
        if ch.get("money", 0) > 300 and EC.potions(b, EC.HP_POT) < self.p.get("potions", 30) // 4:
            return True
        return False

    async def recover(self):
        """After being stuck: home by any means (the return point is always reachable by respawn rules)."""
        b = self.bot
        b.stop()
        await self.nap(1)
        if b.ch["map"] != b.ch.get("rmap", 0):
            try:
                await self.go_home()
                return
            except (Stuck, Died):
                pass
        elif nav.grid(b.ch["map"]).path(*b.pos, b.ch.get("rx", 232), b.ch.get("ry", 158)):
            return await self.wander(*b.pos, radius=6)
        ch = b.ch                                       # like a Return Scroll nobody sees being read; on the home map too when it is walled in
        b.warp(ch.get("rmap", 0), ch.get("rx", 232), ch.get("ry", 158))
        b.place(*b.pos)
        await self.wait_hold()

    async def duel(self):
        """Fight the player it was accepted from until one of them falls (duel.py keeps the rules)."""
        b, d = self.bot, self.bot.duel
        self.state = "duel"
        b.stop()
        foe = d and d.other(b)
        while foe and b.in_world and b.duel is d and not b.dead:
            if d.state == DU.FIGHT:
                m = Rival(foe)
                away, reach = self.dist(m.x, m.y), b.reach()
                if away > reach:
                    if not b.walking or b.path and math.hypot(b.path[-1][0] - m.x, b.path[-1][1] - m.y) > 1.5:
                        b.walk_to(m.x, m.y)
                else:
                    if b.walking: b.stop()
                    if mono() >= b.next_swing:
                        b.swing(m)
                        b.next_swing = mono() + self.p.get("swing", 1.1) * (1.2 if reach > 5 else 1.0)
            await self.nap(0.25)
        if b.duel_down:
            return await self.after_death()
        b.stand()
        await self.nap(random.uniform(1.0, 2.5))

    async def arena(self):
        """A match of the Colosseum: goes for the nearest enemy, breaks a crystal that lies close, waits when it is beaten (colosseum.py leads it in and out)."""
        b, m, self.state, foe, again = self.bot, self.bot.arena, "colosseum", None, 0.0
        b.stop(); log.info("bot %s fights in the Colosseum (map %d)", b.ch["name"], m.map)
        while b.in_world and b.arena is m:
            await self.nap(0.25); now = mono()
            if b.dead or not m.state == SQ.RUNNING or now < b.hold_until:
                if b.walking: b.stop()
                foe = None; continue
            if now >= again or not foe or foe.dead or foe.ch is None or foe.arena is not m:
                again = now + 2; foes = [f.sess for f in m.alive() if SQ.foes(b, f.sess)]
                foe = min(foes, key=lambda q: self.dist(*q.pos) * (0.6 if q is foe else 1.0), default=None)
            x = next((c for c in m.crystals.values() if self.dist(c.x, c.y) < 5), None); self.heal()
            t = x or foe and Rival(foe)
            if not t or now < b.book.busy: continue
            away, reach = self.dist(t.x, t.y), b.reach(); c = b.book.heal(b) if b.ch["hp"] < b.most_hp() * 0.4 else None
            if c or not x and now >= b.next_swing and (c := b.book.attack(t, away)):
                own = c[0].idx in b.book.own
                if b.walking: b.stop()
                await b.book.cast(*c, 0 if own else t.oid, *((None, None) if own else (t.x, t.y))); b.next_swing = b.book.busy + random.uniform(0.1, 0.4)
            elif away > reach:
                if (not b.walking or b.path and math.hypot(b.path[-1][0] - t.x, b.path[-1][1] - t.y) > 1.5) and not b.walk_to(t.x, t.y): again = 0.0; foe = None
            else:
                if b.walking: b.stop()
                if now >= b.next_swing: b.swing(t); b.next_swing = now + self.p.get("swing", 1.1) * (1.2 if reach > 5 else 1.0)
        await self.nap(random.uniform(1.0, 3.0)); self.last_town = 0.0

    async def trade(self):
        """Stands still in front of the other one until the window closes (social.py does the dealing)."""
        b, self.state = self.bot, "trade"
        b.stop()
        t = b.trade; q = t and t.other(b).sess
        if q: b.stand(self.toward(*q.pos))
        while b.in_world and not b.dead and b.trade and b.trade.open:
            await self.nap(0.4)
        await self.nap(random.uniform(0.8, 2.0))

    def toward(self, x, y):
        from ..world import dir_byte
        dx, dy = x - self.bot.pos[0], y - self.bot.pos[1]
        return dir_byte(dx, dy) if dx or dy else self.bot.ch.get("dir", 0)

    # ---------------------------------------------------------------- in a party with a player
    async def follow(self):
        """Goes with the player, fights what they and the others fight, heals and buffs them if it can."""
        b, soc = self.bot, self.bot.social
        self.following, lost, self.state = True, 0.0, "party"
        log.info("bot %s goes with %s", b.ch["name"], soc.friend().ch["name"])
        try:
            while b.in_world and b.party:
                q = soc.friend()
                if not q: soc.leave_party(); break
                self.check()
                if mono() > soc.leave_at > 0:
                    soc.leave_party(random.choice(("gtg, thx for the party!", "have to go now, was fun", "going to town, cya"))); break
                await b.book.learn()
                if q.ch["map"] != b.ch["map"]:
                    lost = lost or mono()
                    if mono() - lost > 240: soc.leave_party("cant find you, good luck!"); break
                    try: await self.travel(q.ch["map"])
                    except Stuck: await self.sleep(5)
                    continue
                lost = 0.0
                if await self.help_party(): continue
                m = self.party_target(q)
                if m:
                    await self.fight(m)
                    if b.party and b.party.rule in (1, 3): await self.loot()       # these two share the loot out by themselves
                    continue
                if self.dist(*q.pos) > 4.5:
                    if not b.walking or b.path and math.hypot(b.path[-1][0] - q.pos[0], b.path[-1][1] - q.pos[1]) > 5:
                        a = random.uniform(0, 6.28)
                        if not b.walk_to(q.pos[0] + 2 * math.cos(a), q.pos[1] + 2 * math.sin(a)) and not b.walk_to(*q.pos): await self.sleep(1)
                elif b.walking and self.dist(*q.pos) < 2.5: b.stop()
                await self.sleep(0.3)
            await self.nap(1)
        finally:
            self.following = False
        self.last_town = 0.0

    # ---------------------------------------------------------------- a raid on the town (custom events)
    def raider(self):
        """The nearest raider this bot can take on, None when there is none.  What protects their leader (totems) goes first."""
        b, now = self.bot, mono()
        foes = [m for m in self.world.events.raiders(b.ch["map"]) if not m.dead and self.ignore.get(m.oid, 0) < now
                and (m.st.get("level", 1) <= b.ch["level"] + 8 or m.st.get("rally") or m.target == b.ch["id"])]
        return min(foes, key=lambda m: (not (m.st.get("rally") and m.st.get("aura")), self.dist(m.x, m.y)), default=None)

    async def defend(self):
        b, self.state, self.defending = self.bot, "defend", True
        log.info("bot %s defends map %d", b.ch["name"], b.ch["map"])
        try:
            quiet = 0
            while b.in_world and quiet < 40:                     # half a minute without a raider: back to its own business
                self.check()
                m = self.raider()
                if m is None:
                    quiet += not self.world.events.raiders(b.ch["map"])
                    await self.sleep(0.8)
                    continue
                quiet = 0
                if self.dist(m.x, m.y) > 30:                     # meets them on the way, but looks again who is nearest
                    if not b.walking and not b.walk_to(m.x, m.y): self.ignore[m.oid] = mono() + (8 if m.st.get("rally") else 60)
                    await self.sleep(0.5)
                    continue
                await self.fight(m)
                await self.loot()
        finally:
            self.defending = False

    async def help_party(self):
        """Heals or buffs somebody of the party; True when it cast something."""
        b = self.bot
        if mono() < b.book.busy: return False
        near = [q for q in b.party.members if q.ch and q.in_world and not q.dead and q.ch["map"] == b.ch["map"] and self.dist(*q.pos) < 9]
        for q in sorted(near, key=lambda q: q.ch["hp"] / max(1, q.max_hp())):
            c = b.book.heal(q) if q.ch["hp"] < q.max_hp() * 0.6 else b.book.buff_for(q) if q is not b else None
            if c:
                await self.cast(*c, oid=q.ch["id"], at=q.pos)
                return True
        return False

    async def cast(self, sk, lvl, oid=0, at=None):
        await self.nap(await self.bot.book.cast(sk, lvl, oid, *(at or (None, None))))

    def party_target(self, q):
        """What attacks one of the party, else what the player is fighting."""
        mp, ids = self.world.map(self.bot.ch["map"]), {m.ch["id"] for m in self.bot.party.members if m.ch}
        near = [m for m in mp.monsters.values() if m.target in ids and not m.dead and self.dist(m.x, m.y) < 16 and self.ignore.get(m.oid, 0) < mono()]
        if near: return min(near, key=lambda m: self.dist(m.x, m.y))
        m = mp.monsters.get(getattr(q, "last_target", 0) or 0)
        return m if m and not m.dead and mono() - q.last_combat < 6 and self.dist(m.x, m.y) < 20 and self.ignore.get(m.oid, 0) < mono() else None

    async def after_death(self):
        b = self.bot
        if b.duel_down:                                # lost a duel: gets up where it lies
            await self.nap(random.uniform(3.0, 4.5))
            if b.duel_down: b.duel_rise()
            return
        self.state = "dead"
        log.info("bot %s died on map %d (lv %d)", b.ch["name"], b.ch["map"], b.ch["level"])
        if random.random() < 0.25:
            chat.died(self)
        await self.nap(random.uniform(4, 10))
        if not b.in_world:
            return
        await b.on_respawn_req(b"", 0)
        b.place(*b.pos)
        b.last_mi = None
        b.forget_me_for_viewers()                     # viewers drop the body; pc_view_tick shows it again standing
        await self.wait_hold()
        await self.nap(random.uniform(1, 3))

    # ---------------------------------------------------------------- town
    async def town(self):
        b = self.bot
        self.state = "town"
        self.last_town = mono()
        mid = b.ch["map"]
        shops = EC.shops(self.world, mid)
        if shops:
            junk = EC.junk(b, self.mgr.market.keep(b))
            if junk:
                oid, n, sid, _sh = min(shops, key=lambda s: self.dist(s[1]["x"], s[1]["y"]))
                if await self.visit(n):
                    gain, names = 0, [I.name(e[1]) for e in junk]
                    for e in junk:
                        gain += await EC.sell(b, oid, sid, e)
                    if gain:
                        log.info("bot %s sold %s for %d DIL", b.ch["name"], ", ".join(names[:6]), gain)
            await self.restock()
        if self.mgr.cfg.get("quests", True):
            await self.mgr.questing.town(self)
        if self.mgr.cfg.get("shops", True):
            await self.mgr.market.town(self)
        for _ in range(random.randint(0, 2)):
            await self.wander(*b.pos, radius=6)
            await self.sleep(random.uniform(1, 5))

    async def visit(self, npc):
        try:
            await self.go(npc["x"], npc["y"], r=3.5)
            return True
        except Stuck:
            return False

    async def restock(self):
        b, ch = self.bot, self.bot.ch
        mid = ch["map"]
        lvl = ch["level"]
        want_hp = int(self.p.get("potions", 30) * (1 + lvl / 60))
        plan = []
        have = EC.potions(b, EC.HP_POT)
        if have < want_hp // 2:
            o = EC.potion_tier(b, EC.offers(self.world, mid, lambda t: EC.is_potion(t, EC.HP_POT)))
            if o:
                plan.append((o, want_hp - have))
        if b.max_mp():
            if b.PRIMARY.get(ch["cls"]) != "magic": want_hp //= 2                # the others cast less
            have = EC.potions(b, EC.MP_POT)
            o = EC.potion_tier(b, EC.offers(self.world, mid, lambda t: EC.is_potion(t, EC.MP_POT)))
            if o and have < want_hp // 3:
                plan.append((o, want_hp // 2 - have))
        w = b.weapon()
        ammo = {10: 15, 11: 16}.get(w.get("code")) if w else None
        if ammo:
            have = EC.count(b, lambda t: t and t["type"] == 4 and t["code"] == ammo) + sum(
                e[1].get("c", 0) for e in ch["suit"] if (t := EC.t_of(e[1])) and t["type"] == 4 and t["code"] == ammo)
            o = EC.offers(self.world, mid, lambda t: t["type"] == 4 and t["code"] == ammo and t["reqlv"] <= lvl)
            if o and have < 400:
                plan.append((o[0], max(1, (1000 - have) // max(1, I.max_stack({"i": o[0][6]["idx"]}) or 1))))
        for o, n in plan:
            price = max(1, o[0])
            n = min(n, (ch.get("money", 0) - EC.KEEP_DIL) // price)
            if n > 0 and await self.visit(o[2]):
                await EC.buy(b, o, n)
        # one better piece of gear per visit, if it costs at most half of what the bot has
        budget = (ch.get("money", 0) - EC.KEEP_DIL) // 2
        gear = [o for o in EC.offers(self.world, mid, lambda t: t["kind"] in ("weapon", "armor") and t["reqlv"] <= lvl)
                if o[0] <= budget and EC.better(b, I.new_item(o[6]["idx"]))]
        if gear:
            o = max(gear, key=lambda o: EC.gear_score(o[6]))
            if await self.visit(o[2]) and await EC.buy(b, o, 1):
                EC.wear_best(b)
        self.ensure_ammo()

    def ensure_ammo(self):
        """Hunters: ammunition from the bag into the free hand."""
        b = self.bot
        w = b.weapon()
        code = {10: 15, 11: 16}.get(w.get("code")) if w else None
        if not code or b.has_ammo():
            return
        for e in list(b.bag().entries):
            t = EC.t_of(e[1])
            if t and t["type"] == 4 and t["code"] == code:
                for pos in (5, 4):
                    old = b.suit_get(pos)
                    if old and EC.t_of(old[1]) and EC.t_of(old[1])["type"] == 4 and EC.t_of(old[1])["code"] == code:
                        b.ch["suit"].remove(old)            # an empty stack's leftovers
                        old = None
                    if not old and b.suit_accepts(pos, e[1]):
                        b.bag().remove(e)
                        b.ch["suit"].append([pos, e[1]])
                        b.save()
                        b.on_equipment_changed()
                        return

    # ---------------------------------------------------------------- hunting
    def pick_ground(self):
        b, ch = self.bot, self.bot.ch
        lv = ch["level"]
        reach = nav.reachable(ch["map"], lv, ch.get("money", 0), max_hops=4)
        now = mono()
        quest_mobs = set(b.active_quest_target_mobs()) if self.mgr.cfg.get("quests", True) else set()
        best = None
        for lo, hi in ((lv - 5, lv + 1), (lv - 12, lv + 2), (0, lv + 3)):
            for g in nav.grounds():
                if g.map not in reach or not (lo <= g.level <= hi) or g.pvp and not self.p.get("pvp"):
                    continue
                k = (g.map, g.mob, g.x, g.y)
                if self.bad_grounds.get(k, 0) > now:
                    continue
                s = (abs(g.level - (lv - 1)) * 3 + reach[g.map] * 4 + self.mgr.load.get(k, 0) * 8
                     - min(g.n, 12) * 0.4 + random.random() * 4 - (25 if g.mob in quest_mobs else 0))
                if best is None or s < best[0]:
                    best = (s, g)
            if best:
                return best[1]
        return None

    def pick_target(self, g):
        b, ch = self.bot, self.bot.ch
        mp = self.world.map(ch["map"])
        now = mono()
        quest_mobs = set(b.active_quest_target_mobs())
        best = None
        for m in mp.monsters.values():
            if m.dead or m.brick or m.guard or m.team or m.st.get("aura") or self.ignore.get(m.oid, 0) > now:
                continue
            if m.target and m.target != ch["id"]:
                continue                                     # someone else's fight
            d = self.dist(m.x, m.y)
            if d > 30 or math.hypot(m.x - g.x, m.y - g.y) > 26 and m.target != ch["id"]:
                continue
            if m.st.get("level", 1) > ch["level"] + 4 and m.target != ch["id"]:
                continue
            s = d - (40 if m.target == ch["id"] else 0) - (8 if m.idx in quest_mobs else 0) - (4 if m.idx == g.mob else 0)
            if best is None or s < best[0]:
                best = (s, m)
        return best and best[1]

    def leave_reason(self, g, since):
        b, ch = self.bot, self.bot.ch
        if b.bag().free_spot({"i": 3801, "c": 1, "s": [], "o": []}) is None or self.free_cells() < 3:
            return "bag"
        if EC.potions(b, EC.HP_POT) == 0 and ch["hp"] < b.most_hp() * 0.5 and ch.get("money", 0) > 500:
            return "potions"
        if g.level < ch["level"] - 7:
            return "outgrown"
        if mono() - since > self.p.get("hunt_minutes", 30) * 60:
            return "time"
        return None

    def free_cells(self):
        bag = self.bot.bag()
        used = sum(len(bag.cells(e[0], e[1]) or ()) for e in bag.entries)
        return I.BAGS * I.BAG_CELLS - used

    async def hunt(self, g):
        b = self.bot
        self.state = "hunt %s" % g.name
        since = mono()
        idle = 0
        while True:
            why = self.leave_reason(g, since)
            if why:
                if b.party and not b.social.friend(): b.social.leave_party(random.choice(("gotta go sell, cya", "bag full, thx for the party", "back to town, gl")))
                log.info("bot %s leaves %s (%s), lv %d, %d kills", b.ch["name"], g.name, why, b.ch["level"], self.kills)
                return why
            self.alloc_stats()
            await b.book.learn()
            if mono() > self.next_team:
                self.next_team = mono() + random.uniform(60, 240)
                if self.mgr.cfg.get("parties", True): b.social.team_up()
            m = self.pick_target(g)
            if not m:
                idle += 1
                if idle > 12:
                    self.bad_grounds[(g.map, g.mob, g.x, g.y)] = mono() + 600
                    return "empty"
                await self.wander(g.x, g.y, 10)
                await self.sleep(random.uniform(0.5, 2.0))
                continue
            idle = 0
            await self.fight(m)
            await self.loot()

    async def fight(self, m):
        b = self.bot
        rally = isinstance(m.st, dict) and m.st.get("rally")    # a warlord takes minutes: only looks up now and then for his totems
        give_up = mono() + (10 if rally else 45)
        width = m.st.get("width", 0) if isinstance(m.st, dict) else 0
        c = b.book.before_fight()
        if c and mono() >= b.book.busy and self.dist(m.x, m.y) > 3:
            b.stop()
            await self.cast(*c)
        while not m.dead and m.oid in self.world.map(b.ch["map"]).monsters:
            self.check()
            now = mono()
            if now > give_up:
                if not rally: self.ignore[m.oid] = now + 120
                b.stop()
                return
            if now < b.book.busy:                                # a cast still plays
                await self.nap(0.2)
                continue
            d = self.dist(m.x, m.y)
            reach = max(b.reach(), b.book.far()) + width * 0.5
            c = b.book.heal(b) if b.ch["hp"] < b.most_hp() * 0.5 else None
            if c or now >= b.next_swing and (c := b.book.attack(m, d - width * 0.5)):
                own = c[0].idx in b.book.own
                if b.walking: b.stop()
                await b.book.cast(*c, 0 if own else m.oid, *((None, None) if own else (m.x, m.y)))
                b.next_swing = b.book.busy + random.uniform(0.1, 0.4)
                continue
            if d > b.reach() + width * 0.5 and now < b.next_swing: reach = max(reach, d)    # waits for its next spell where it stands
            elif not b.book.casts(d - width * 0.5): reach = b.reach() + width * 0.5
            if d > reach:
                if not b.walking or (b.path and math.hypot(b.path[-1][0] - m.x, b.path[-1][1] - m.y) > 1.5):
                    if not b.walk_to(m.x, m.y):
                        self.ignore[m.oid] = now + (8 if rally else 300)
                        return
                await self.nap(0.25)
                self.heal()
                continue
            if b.walking:
                b.stop()
            if now >= b.next_swing:
                b.swing(m)
                b.next_swing = now + self.p.get("swing", 1.1) * (1.2 if b.reach() > 5 else 1.0)
            await self.nap(0.25)
            self.heal()
        if m.dead:
            self.kills += 1
            self.mgr.stats["kills"] += 1

    async def loot(self):
        b = self.bot
        await self.nap(random.uniform(0.3, 0.9))
        mp = self.world.map(b.ch["map"])
        for _ in range(6):
            self.check()
            near = [(self.dist(gr["x"], gr["y"]), gid, gr) for gid, gr in mp.ground.items()
                    if self.dist(gr["x"], gr["y"]) <= 9 and gr.get("owner") in (None, b.ch["id"])
                    and gid not in self.ignore]
            if not near:
                return
            _d, gid, gr = min(near, key=lambda n: n[0])
            try:
                await self.go(gr["x"], gr["y"], r=1.4, limit=15)
            except Stuck:
                self.ignore[gid] = mono() + 120
                continue
            if gr["kind"] == "money":
                await b.on_pick_money(struct.pack("<I", gid), 0)
            else:
                await b.on_pick_item(struct.pack("<IB", gid, 0), 0)
                EC.wear_best(b)
                self.ensure_ammo()
            if gid in mp.ground:
                self.ignore[gid] = mono() + 120               # bag full or not ours: leave it
