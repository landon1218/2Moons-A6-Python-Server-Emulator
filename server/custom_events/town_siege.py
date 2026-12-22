"""Town Siege: raiders storm Loa Castle, Braiken Castle or Ardeca.

A warning goes out, then waves come in from all sides, each stronger than the last one.  After the last wave their warlord walks in, a level
150 boss with a lot of HP.  At 75, 50 and 25 % he calls his guard and raises three totems: each weakens everybody near it and heals him as long
as it stands.  Bring him down in time and the raiders' chests are left behind in the town square; let the time run out and they carry them off."""
import math, random, time

from dkserver import customevents as CE
from dkserver import variants as VR
from dkserver.gamedata import data

# town: map, the square the raiders are after, where they come from, their warlord
TOWNS = {
    "loa": dict(name="Loa Castle", map=7, square=(255.5, 253.5), gates=[(252, 74), (247, 420), (436, 255), (72, 249)],
                boss=3610, lines=("Loa will burn!", "Rise, my guard! Tear them apart!", "The totems drink your strength!", "ENOUGH! I will end this myself!")),
    "braiken": dict(name="Braiken Castle", map=0, square=(265, 245), gates=[(265, 380), (252, 133), (155, 256), (354, 250)],
                    boss=8173, lines=("Your walls mean nothing to me!", "To me, my brood!", "Feel your arms grow heavy!", "You will all turn to stone!")),
    "ardeca": dict(name="Ardeca", map=150, square=(405, 90), gates=[(366, 182), (486, 43), (323, 50), (478, 122)],
                   boss=3611, lines=("Kneel, Ardeca!", "Guards! Leave no one standing!", "The old stones serve me now!", "I am the emperor here!")),
}

# level band, what they are called, the troops, their captain
WAVES = [
    ("a pack of beasts and lizardmen", (901, 104, 103, 301, 302), 303),
    ("the skeleton host", (402, 304, 1004, 1403, 1501), 503),
    ("the Ishuma warband", (1601, 1602, 1603, 1604, 1605), 1507),
    ("the Lasputin legion", (1701, 1702, 1703, 1704, 1705), 1706),
    ("the Gielogun horde", (2021, 2022, 2023, 2057), 2055),
    ("the Seetooth clan", (2327, 2328, 2329, 2330, 2331), 2332),
    ("the damned of the abyss", (5525, 5526, 5527, 5528), 5531),
]

# totems: monster (its looks), what it does to those near it (status.csv index), what it is called
TOTEMS = [(3182, 30061, "Totem of Frailty"), (3182, 30081, "Totem of Weakness"), (3182, 1021, "Totem of Chains")]
TOTEM_RADIUS = 14.0
ARMOUR = 700                                                      # the warlord's
CHEST, GOLDEN = 2437, 2446

ARGATES, MAVRICS = ((9901, 6), (9903, 3), (9902, 1)), ((9904, 6), (9905, 3), (9906, 1))
# what the exchange boards ask for
COLLECT = ((54371, 6), (6103, 4), (6099, 3), (6104, 4), (6108, 3), (3950, 3), (6232, 3), (6191, 4), (6217, 2), (6234, 2), (6229, 2), (6148, 2),
           (6149, 2), (6720, 1))
PREMIUM = ((60144, 40), (60145, 15), (60148, 6),                                              # Veteran's Talisman, 1 / 3 / 7 days
           (60090, 4), (60093, 4), (60096, 3), (60374, 2), (60426, 1), (60408, 1),            # pet eggs
           (62511, 6), (62728, 4), (62510, 2), (62513, 2), (62001, 1),                        # mounts: 7 days, 30 days, for good
           (48629, 2), (48630, 2), (48631, 2), (48632, 2), (48633, 2), (48634, 2), (48671, 2))  # costume boxes, 30 days
PLUS = ((0, 20), (1, 20), (2, 18), (3, 16), (4, 12), (5, 8), (6, 6))                          # upgrade level -> weight

REST, WARNING, WAVE, BREAK, BOSS, LOOT = "rest", "warning", "wave", "break", "boss", "loot"


def pick(table):
    return random.choices([i for i, _w in table], [w for _i, w in table])[0]


def clock(s):
    s = max(0, int(s))
    return "%d:%02d" % (s // 60, s % 60)


class TownSiege(CE.Event):
    name = "Town Siege"
    version = "1.0"
    description = ("Waves of raiders storm a town, then a level 150 warlord with his guard and debuff totems. Beat him in time and treasure "
                   "chests appear in the town square: gear up to +6, exchange materials, Argates, Mavrics, DIL and rare premium items.")
    every = 0.5
    settings = {
        "town": CE.choice("Town", [("random", "A different one each time")] + [(k, t["name"]) for k, t in TOWNS.items()], "random"),
        "waves": CE.number("Waves", 6, 2, 12),
        "levels": CE.choice("Strength", [("fit", "Fits the defenders"), ("full", "Full: level 10 to 140")], "fit",
                            "Fits: the last waves are of the defenders' own level, and the warlord hits as hard as they can take. "
                            "Full: the last waves are level 110 to 140 and the warlord strikes with all his strength"),
        "size": CE.choice("Size of a wave", [(0.6, "Small"), (1.0, "Normal"), (1.6, "Large")], 1.0),
        "warning": CE.number("Warning (minutes)", 3, 0, 30, "From the first news to the first wave"),
        "wave_minutes": CE.number("Time for a wave (minutes)", 8, 2, 60, "When it runs out the town is lost"),
        "boss_minutes": CE.number("Time for the warlord (minutes)", 15, 3, 120),
        "boss_hp": CE.number("Warlord HP (millions)", 0.0, 0, 500, "0 = as much as the defenders of the waves can bring down in about eight minutes"),
        "chests": CE.number("Chests", 0, 0, 40, "0 = by the number of defenders: 8, and 2 for each one more"),
        "pause": CE.number("Next siege after (minutes)", 120, 0, 1440, "0 = only one, then the event switches itself off"),
        "spare": CE.flag("Raiders leave beginners alone", True, "They do not go for players more than 40 levels below them unless those attack"),
    }
    actions = {"now": "Start a siege now", "skip": "Next wave", "win": "Defeat the warlord", "retreat": "Call the raiders off"}

    # ---------- course ----------
    def setup(self):
        self.phase, self.until, self.town = REST, 0.0, None
        self.clean()

    def clean(self):
        self.wave, self.gang, self.waiting, self.defenders, self.kills = -1, {}, [], {}, {}
        self.boss, self.rage, self.totems, self.chests, self.said = None, 0, {}, {}, set()

    def on_start(self):
        self.setup()
        self.begin()

    def on_stop(self):
        if self.phase not in (REST, LOOT): self.herald("{[Town Siege]} The raiders withdraw from {%s}." % self.town["name"])
        self.show_time(0)
        self.phase = REST

    def begin(self, warning=None):
        self.clean()
        keys = [k for k in TOWNS if self.town is None or TOWNS[k] is not self.town]
        self.town = TOWNS[random.choice(keys) if self.cfg["town"] == "random" else self.cfg["town"]]
        self.plan = self.waves_for(self.cfg["waves"])
        minutes = self.cfg["warning"] if warning is None else warning
        self.go(WARNING, minutes * 60)
        if minutes:
            self.herald("{[Town Siege]} Scouts report a raiding army on its way to {%s}! It will be there in {%d minutes}. "
                        "Defenders, gather in the town!" % (self.town["name"], minutes))

    def waves_for(self, n):
        """n waves that get stronger and stronger.  "fit": none is far above the best player who is online (else the best bot)."""
        kinds, top = WAVES, 999
        if self.cfg["levels"] == "fit":
            real = [p.ch["level"] for p in self.players() if not self.bot(p)] or [p.ch["level"] for p in self.players()] or [100]
            top = max(real) + 6
            kinds = [w for w in WAVES if min(data().monsters[i]["level"] for i in w[1]) <= top][:len(WAVES)] or WAVES[:1]
        return [kinds[round(i * (len(kinds) - 1) / (n - 1))] for i in range(n)]

    @staticmethod
    def bot(p): return bool(getattr(p, "is_bot", False))

    def go(self, phase, seconds):
        self.phase, self.until, self.said = phase, time.monotonic() + seconds, set()
        self.show_time(seconds)

    def show_time(self, seconds): self.countdown(self.town["map"] if self.town else None, 0 if self.phase in (REST, LOOT) else seconds)

    def on_tick(self, now):
        left = self.until - now
        if self.phase == REST:
            if left <= 0: self.begin()
            return
        mp = self.town["map"]
        for p in self.players(mp):                                              # who takes part
            if now - p.last_combat < 10 and getattr(p, "last_target", None) in self.spawned: self.defenders[p.ch["id"]] = p.ch["name"]
        if self.phase == WARNING:
            if left <= 60 and self.cfg["warning"] > 1: self.once("minute", "{[Town Siege]} One minute until the raiders reach {%s}!")
            if left <= 0: self.next_wave()
        elif self.phase == WAVE:
            self.march_in()
            alive = sum(not m.dead for m in self.gang.values())
            if not alive and not self.waiting:
                if self.wave + 1 < len(self.plan):
                    self.tell(mp, "Wave %d is beaten back! The next one is on its way." % (self.wave + 1))
                    self.go(BREAK, 15)
                else:
                    self.tell(mp, "The last wave is beaten! But the ground still trembles ...")
                    self.go(BREAK, 20)
            elif left <= 0: self.lost()
            elif left <= 60: self.once("hurry", None, "One minute left to beat this wave! %d raiders are still in the town." % (alive + len(self.waiting)))
        elif self.phase == BREAK:
            if left <= 0: self.next_wave() if self.wave + 1 < len(self.plan) else self.warlord()
        elif self.phase == BOSS:
            if self.boss.dead: return self.won()
            if left <= 0: return self.lost()
            if left <= 180: self.once("three", None, "The raiders have almost emptied the storehouses! Three minutes left!")
            if left <= 60: self.once("one", None, "One minute left to bring the warlord down!")
            self.fury(now)
        elif self.phase == LOOT and (left <= 0 or not self.chests):
            self.remove(list(self.chests.values()))
            self.clean()
            if not self.cfg["pause"]: return self.finish()
            self.go(REST, self.cfg["pause"] * 60)

    def once(self, key, news, line=None):
        if key in self.said: return
        self.said.add(key)
        if news: self.herald(news % self.town["name"])
        if line: self.tell(self.town["map"], line)

    # ---------- waves ----------
    def strength(self):
        """How many fight for the town: player bots count half."""
        return max(1.0, sum(0.5 if self.bot(p) else 1.0 for p in self.fighters()))

    def fighters(self):
        """Everybody online who has fought in this siege, in the town or on the way back to it."""
        return [p for p in self.players() if p.ch["id"] in self.defenders]

    def next_wave(self):
        self.wave += 1
        title, troops, captain = self.plan[self.wave]
        n = int(min(44, (20 + 2 * self.strength()) * self.cfg["size"]))
        gang = [random.choice(troops) for _ in range(n)]
        if self.wave:                                                          # stragglers of the wave before: something for lower levels
            old = self.plan[self.wave - 1][1]
            gang[:n // 4] = [random.choice(old) for _ in range(n // 4)]
        random.shuffle(gang)
        gates = random.sample(self.town["gates"], min(len(self.town["gates"]), 2 + self.wave // 2))
        self.waiting = [(idx, gates[i % len(gates)], False) for i, idx in enumerate(gang)] + [(captain, g, True) for g in gates[:1 + self.wave // 3]]
        self.gang = {}
        self.go(WAVE, self.cfg["wave_minutes"] * 60)
        lv = [data().monsters[i]["level"] for i in troops]
        self.herald("{[Town Siege]} Wave %d of %d: {%s} (Lv. %d-%d) attacks {%s}!" % (self.wave + 1, len(self.plan), title, min(lv), max(lv), self.town["name"]))
        self.march_in()

    def march_in(self):
        """A few at a time, so that they come as a column and not as a heap."""
        for _ in range(min(4, len(self.waiting))):
            idx, gate, captain = self.waiting.pop(0)
            m = self.raider(idx, gate, random.choice(("giant", "gold")) if captain else VR.roll(idx))
            self.gang[m.oid] = m

    def raider(self, idx, gate, variant=None):
        mp, st = self.town["map"], data().monsters[idx]
        x, y = self.spot(mp, *gate, 0, 5)
        m = self.spawn(mp, idx, x, y, variant=variant, aggressive=True, sight=max(12, st["sight"]), explore=8, stand_ms=3000,
                       spares=st["level"] - 40 if self.cfg["spare"] else 0)
        self.march(m, self.road(gate), min(4.2, max(2.6, st["run"] * 0.8)), spread=3.0)
        return m

    def road(self, gate):
        """The way from a gate to somewhere in the square."""
        mp = self.town["map"]
        roads = self.__dict__.setdefault("roads", {})
        if (mp, gate) not in roads:
            g = CE.WK.grid(mp)
            pts = [gate] + [tuple(p) for p in g.path(*gate, *self.town["square"], 60000) or [self.town["square"]]]
            fine = [pts[0]]
            for a, b in zip(pts, pts[1:]):                                     # a point every ten tiles: they find back to the road anywhere
                k = max(1, int(math.dist(a, b) / 10))
                fine += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
            roads[mp, gate] = fine
        return roads[mp, gate][:-1] + [self.spot(mp, *self.town["square"], 0, 9)]

    def foes(self, map_id):
        if self.phase not in (WAVE, BREAK, BOSS) or map_id != self.town["map"]: return []
        return [m for m in self.spawned.values() if not m.dead]

    # ---------- the warlord ----------
    def warlord(self):
        t, base = self.town, data().monsters[self.town["boss"]]
        who = self.fighters() or self.players(t["map"])
        # a plain blow of each against his armour, times what they strike in eight minutes with skills and critical hits, less the time
        # they need for his guard and the totems (measured with tools/event_sim.py: 3.5 plain blows a second each)
        power = sum(p.attack() * 200 / (100 + ARMOUR) * (0.7 if self.bot(p) else 1.0) for p in who)
        hp = int(self.cfg["boss_hp"] * 1e6) or int(min(200e6, max(400e3, power * 1000)))
        blow = (base["atk_min"] + base["atk_max"]) / 2
        takes = [blow * 100 / (100 + p.defense()) * self.world.dmg_rate / max(1, p.max_hp()) for p in who]      # part of their HP
        attack = 1.0 if self.cfg["levels"] == "full" or not takes else max(0.1, min(1.0, 0.09 * len(takes) / sum(takes)))
        gate = random.choice(t["gates"])
        self.boss = self.spawn(t["map"], t["boss"], *self.spot(t["map"], *gate, 0, 3), hp=hp, def_min=ARMOUR, def_max=ARMOUR, attack=attack,
                               aggressive=True, sight=18, pursuit=60, explore=6, run=max(4.5, base["run"]), keeps_wounds=True, rally=True)
        self.march(self.boss, self.road(gate), 4.0)
        self.rage = 0
        self.go(BOSS, self.cfg["boss_minutes"] * 60)
        self.boss_name = base["name"].split(".", 1)[-1].strip().lstrip("0123456789 ")
        self.herald("{[Town Siege]} {%s}, the warlord of the raiders, enters {%s}! Bring him down within {%d minutes}!"
                    % (self.boss_name, t["name"], self.cfg["boss_minutes"]))
        self.shout(0)

    def shout(self, n): self.tell(self.town["map"], "%s: %s" % (self.boss_name, self.town["lines"][n]))

    def fury(self, now):
        b = self.boss
        part = b.hp / max(1, b.st["hp"])
        if self.rage < 3 and part <= (0.75, 0.5, 0.25)[self.rage]:
            self.rage += 1
            self.call_guard()
            self.raise_totems()
            self.shout(self.rage)
            if self.rage == 3:                                                 # the last quarter: faster and harder
                st = dict(b.st, run=b.st["run"] * 1.25, atk_min=int(b.st["atk_min"] * 1.25), atk_max=int(b.st["atk_max"] * 1.25))
                st["kinds"] = [dict(k, min=int(k["min"] * 1.25), max=int(k["max"] * 1.25), delay=max(800, int(k["delay"] * 0.8))) for k in st.get("kinds") or ()]
                b.st = st
        standing = [o for o, m in self.totems.items() if not m.dead]
        for o in [o for o in self.totems if o not in standing]:
            del self.totems[o]
            left = len(standing)
            self.tell(self.town["map"], "A totem falls! %s" % ("%d still feed the warlord." % left if left else "The warlord gets no more strength from them."))
        top = int(b.st["hp"] * (0.75, 0.5, 0.25)[self.rage - 1])
        if standing and b.hp < top:                                            # each gives him back 0.12 % a second, up to where he called them
            b.hp = min(top, b.hp + int(b.st["hp"] * 0.0012 * len(standing) * self.every))

    def call_guard(self):
        b, mp = self.boss, self.town["map"]
        troops = self.plan[-1][1] if self.rage > 1 else self.plan[max(0, len(self.plan) - 2)][1]
        for _ in range(int(min(16, 5 + self.strength() + 2 * self.rage))):
            idx = random.choice(troops)
            x, y = self.spot(mp, b.x, b.y, 3, 9)
            self.spawn(mp, idx, x, y, variant=VR.roll(idx), aggressive=True, sight=16, pursuit=30, explore=5,
                       spares=data().monsters[idx]["level"] - 40 if self.cfg["spare"] else 0)

    def raise_totems(self):
        b, mp = self.boss, self.town["map"]
        turn = random.uniform(0, 2 * math.pi)
        for i, (idx, status, _name) in enumerate(TOTEMS):
            a = turn + i * 2 * math.pi / len(TOTEMS)
            x, y = self.spot(mp, b.x + 7 * math.cos(a), b.y + 7 * math.sin(a), 0, 2) if CE.WK.free(mp, b, b.x + 7 * math.cos(a), b.y + 7 * math.sin(a)) \
                else self.spot(mp, b.x, b.y, 4, 10)
            m = self.spawn(mp, idx, x, y, hp=max(20000, int(b.st["hp"] * 0.02)), exp=0, rally=True,
                           aura=dict(radius=TOTEM_RADIUS, chance=100, status=status, ms=3500, delay=2.0))
            self.totems[m.oid] = m
        self.herald("{[Town Siege]} {%s} raises three totems! They weaken all near them and heal him until they are {destroyed}!" % self.boss_name)

    # ---------- the end ----------
    def lost(self):
        self.herald("{[Town Siege]} {%s} has fallen to the raiders. They leave with all they could carry." % self.town["name"])
        self.remove(list(self.spawned.values()))
        self.chests = {}
        self.go(LOOT, 0)

    def won(self):
        best = sorted(self.kills.values(), key=lambda k: -k[1])[:3]
        self.herald("{[Town Siege]} {%s} is dead, {%s} is saved! The raiders' {treasure chests} lie in the town square!" % (self.boss_name, self.town["name"]))
        if best: self.herald("The best defenders: " + ", ".join("{%s} (%d)" % k for k in best))
        self.remove([m for m in self.spawned.values() if m is not self.boss])
        mp, n = self.town["map"], int(self.cfg["chests"] or min(30, 8 + 2 * (self.strength() - 1)))
        for i in range(n):
            x, y = self.spot(mp, *self.town["square"], 2, 13)
            m = self.spawn(mp, GOLDEN if i < 1 + n // 8 else CHEST, x, y, exp=0, drops=[], money_rate=0)
            self.chests[m.oid] = m
        self.go(LOOT, 300)

    def on_monster_killed(self, mp, m, killer):
        if m.oid in self.chests:
            del self.chests[m.oid]
            self.open_chest(m, killer)
        elif m.oid in self.spawned and killer is not None and killer.ch:
            k = self.kills.setdefault(killer.ch["id"], [killer.ch["name"], 0])
            self.kills[killer.ch["id"]] = (k[0], k[1] + 1)

    def open_chest(self, m, who):
        """What a chest holds: DIL always, the rest by luck.  The golden ones are the better ones."""
        gold, put = m.idx == GOLDEN, lambda i, n=1: self.drop(m.map, m.x, m.y, i, n, spread=1.8)
        for _ in range(random.randint(2, 4) if gold else random.randint(1, 2)):
            self.drop_dil(m.map, m.x, m.y, random.randint(*((150, 500) if gold else (40, 160))) * 1000, spread=1.8)
        if gold or random.random() < 0.6: put(pick(ARGATES), random.randint(1, 5 if gold else 3))
        if random.random() < (0.8 if gold else 0.35): put(pick(MAVRICS), random.randint(1, 2))
        for _ in range(2 if gold else 1):
            if gold or random.random() < 0.6: put(pick(COLLECT), random.randint(1, 4 if gold else 3))
        for _ in range(2 if gold else 1):
            if gold or random.random() < 0.7:
                plus = random.choices((4, 5, 6), (5, 3, 2))[0] if gold else pick(PLUS)
                lv = min(100, who.ch["level"]) if who is not None and who.ch and random.random() < 0.6 else random.randint(10, 100)
                idx = self.random_gear(max(1, lv - 15), lv, (plus, plus)) or self.random_gear(1, 100, (plus, plus))
                if idx: put(idx)
        if random.random() < (0.15 if gold else 0.03):
            idx = pick(PREMIUM)
            if put(idx) and who is not None and who.ch:
                self.herald("{%s} found {%s} in a chest of the raiders!" % (who.ch["name"], CE.I.table().get(idx)["name"]))

    # ---------- the panel ----------
    def on_action(self, name):
        if name == "now":
            if self.phase not in (REST, LOOT): return "A siege is on already."
            self.remove(list(self.spawned.values()))
            self.begin(warning=0)
            return "%s is under siege." % self.town["name"]
        if name == "skip":
            if self.phase == WARNING: self.until = 0
            elif self.phase in (WAVE, BREAK):
                self.waiting = []
                self.remove(list(self.gang.values()))
                self.gang, self.phase, self.until = {}, BREAK, 0
            else: return "There is no wave to skip."
            return "On to the next one."
        if name == "win":
            if self.phase != BOSS: return "The warlord is not here yet."
            self.remove([self.boss])
            self.won()
            return "The chests are out."
        if self.phase in (REST, LOOT): return "There is no siege."
        self.lost()
        return "The raiders are gone."

    def status(self):
        left = clock(self.until - time.monotonic())
        if self.phase == REST: return "Next siege in %s" % left
        at = self.town["name"]
        if self.phase == WARNING: return "%s: the first wave comes in %s" % (at, left)
        if self.phase == WAVE:
            return "%s: wave %d of %d, %d raiders left, %s" % (at, self.wave + 1, len(self.plan), len(self.waiting) + sum(not m.dead for m in self.gang.values()), left)
        if self.phase == BREAK: return "%s: a break after wave %d, %s" % (at, self.wave + 1, left)
        if self.phase == BOSS:
            return "%s: %s has %d%% of %.1f million HP, %d totems, %s left" % (at, self.boss_name, 100 * self.boss.hp // max(1, self.boss.st["hp"]),
                                                                            self.boss.st["hp"] / 1e6, len(self.totems), left)
        return "%s is saved: %d chests left, %s" % (at, len(self.chests), left)
