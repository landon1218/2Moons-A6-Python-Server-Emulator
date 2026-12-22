"""Starfall: every now and then a star falls on a hunting ground.

The herald tells the map and the place a minute ahead.  Where it comes down lies its core, and what lives there has changed: guardians in the
elements of the star stand round it, and as long as the core glows it wakes new ones.  Whoever breaks it gets a shower of socket stones,
Argates, Mavrics, exchange materials and DIL.  A core nobody breaks burns out.  The places fit the levels of the players who are online."""
import math, random, re, time

from dkserver import customevents as CE
from dkserver import skilleffects as SE
from dkserver import variants as VR
from dkserver.gamedata import data

CORE = 2602                                                       # Hell Crystal
ELEMENTS = ("flame", "frost", "storm", "toxic", "cursed")
IMPACT, GLOW = (1001, 1, 5000), (3292, 1, 4200)                   # effect, scene, ms (the skills Jumping Crash and Frost Nova)
SIDES = ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")
ARGATES, MAVRICS = ((9901, 6), (9903, 3), (9902, 1)), ((9904, 6), (9905, 3), (9906, 1))
COLLECT = (54371, 6103, 6099, 6104, 6108, 3950, 6232, 6191, 6148, 6149)


ROOFED = re.compile(r"cave|temple|maze|dungeon|\bfl\b|floor|mine\b|\bden\b|tomb|catacomb|prison|challenge|tower|labyrinth|abyss|sanctu|corrid|honeymoon|fire pot|\[", re.I)      # no star falls in there


def pick(table): return random.choices([i for i, _w in table], [w for _i, w in table])[0]


class Star:
    """One falling star, from the news to its end."""
    def __init__(self, ground, falls):
        self.map, self.x, self.y, self.level, self.mob = ground.map, ground.x, ground.y, ground.level, ground.mob
        self.falls, self.ends, self.core, self.guards = falls, 0.0, None, []
        self.element, self.pulse = random.choice(ELEMENTS), 0.0


class Starfall(CE.Event):
    name = "Starfall"
    version = "1.0"
    description = ("Stars fall on the hunting grounds, where the herald says. Guardians of fire, ice, storm, poison or curse stand round the glowing "
                   "core; break it for socket stones, Argates, Mavrics, exchange materials and DIL.")
    every = 0.5
    settings = {
        "pause": CE.number("Minutes between two showers", 20, 2, 720),
        "stars": CE.number("Stars in a shower", 2, 1, 6, "They fall on different grounds, for different levels"),
        "warning": CE.number("Warning (seconds)", 60, 10, 600),
        "minutes": CE.number("A core glows for (minutes)", 10, 2, 60),
        "loot": CE.number("Loot", 1.0, 0.1, 10, "2 = twice as much"),
    }
    actions = {"now": "Let the stars fall now"}

    def setup(self): self.stars, self.again = [], 0.0

    def on_start(self):
        self.setup()
        self.again = time.monotonic() + 20

    def on_tick(self, now):
        if not self.stars and now >= self.again:
            self.announce(now)
            self.again = now + self.cfg["pause"] * 60
        for s in list(self.stars):
            if s.core is None:
                if now >= s.falls: self.impact(s, now)
            elif s.core.dead: self.stars.remove(s)
            elif now >= s.ends:
                self.tell(s.map, "The fallen star has burnt out.")
                self.remove([s.core] + s.guards)
                self.stars.remove(s)
            else: self.glow(s, now)

    # ---------- where ----------
    def announce(self, now):
        """Grounds for the levels of those who are online, each on another map."""
        from dkserver.bots import nav
        players = [p for p in self.players() if not getattr(p, "is_bot", False)] or self.players()
        if not players: return
        random.shuffle(players)
        used = set()
        for i in range(self.cfg["stars"]):
            lv = players[i % len(players)].ch["level"]
            fit = [g for g in nav.grounds() if g.map not in used and g.n >= 4 and not data().maps[g.map].get("dungeon") and not ROOFED.search(data().maps[g.map]["name"])]
            near = [g for g in fit if lv - 8 <= g.level <= lv + 3] or sorted(fit, key=lambda g: abs(g.level - lv))[:5]
            if not near: break
            g = random.choice(near)
            used.add(g.map)
            s = Star(g, now + self.cfg["warning"])
            s.x, s.y = self.spot(g.map, g.x, g.y, 0, 8)
            self.stars.append(s)
            self.herald("{[Starfall]} A star is falling towards {%s} (%s, near {%d, %d}, level %d)! It comes down in {%d seconds}."
                        % (data().maps[g.map]["name"], self.side(s), s.x, s.y, s.level, self.cfg["warning"]))

    @staticmethod
    def side(s):
        dx, dy = s.x - 256, s.y - 256
        if math.hypot(dx, dy) < 60: return "in the middle"
        return "in the " + SIDES[round(math.degrees(math.atan2(dy, dx)) / 45) % 8]

    # ---------- the core and its guardians ----------
    def effect(self, s, fx, x=None, y=None):
        near = [p for p in self.players(s.map) if p.dist(s.x, s.y) < 40]
        if near: SE.play_effect(self.world, near[0], fx, s.x if x is None else x, s.y if y is None else y)

    def impact(self, s, now):
        st = data().monsters[s.mob]
        s.core = self.spawn(s.map, CORE, s.x, s.y, hp=max(300, st["hp"] * 14), def_min=st["def_min"], def_max=st["def_max"], exp=st["exp"] * 10,
                            drops=[], money_rate=0, keeps_wounds=True, aura=dict(radius=1.0, chance=0, status=0, ms=0, delay=60.0))
        s.ends, s.pulse = now + self.cfg["minutes"] * 60, now + 12
        self.effect(s, IMPACT)
        for i in range(6): self.guard(s, i * math.pi / 3, "giant" if i == 0 else s.element)
        self.tell(s.map, "The ground shakes: the star has come down near %d, %d!" % (s.x, s.y))

    def guard(self, s, angle=None, variant=None):
        a = random.uniform(0, 2 * math.pi) if angle is None else angle
        x, y = self.spot(s.map, s.x + 4 * math.cos(a), s.y + 4 * math.sin(a), 0, 1.5)
        if not CE.WK.free(s.map, s.core, x, y): x, y = self.spot(s.map, s.x, s.y, 2, 6)
        s.guards.append(self.spawn(s.map, s.mob, x, y, variant=variant or s.element, aggressive=True, explore=5, sight=10))

    def glow(self, s, now):
        """While somebody works on the core it wakes new guardians, eight at a time at the most."""
        if now < s.pulse: return
        s.pulse = now + 12
        self.effect(s, GLOW)
        if now - s.core.last_hit < 15 and sum(not m.dead for m in s.guards) < 8:
            for _ in range(2): self.guard(s)

    def on_monster_killed(self, mp, m, killer):
        s = next((s for s in self.stars if s.core is m), None)
        if s is None: return
        self.effect(s, IMPACT)
        n = self.cfg["loot"]
        for _ in range(max(1, round(random.randint(4, 6) * n))):
            self.drop_dil(s.map, s.x, s.y, random.randint(300, 700) * max(4, s.level), spread=4)
        for _ in range(max(1, round(random.randint(3, 5) * n))):
            self.drop(s.map, s.x, s.y, VR.gem_for(s.element if random.random() < 0.7 else random.choice(list(VR.VARIANT_GEMS)), s.level), spread=4)
        for _ in range(max(1, round(random.randint(2, 4) * n))): self.drop(s.map, s.x, s.y, pick(ARGATES), random.randint(1, 3), spread=4)
        for _ in range(max(1, round(random.randint(1, 2) * n))): self.drop(s.map, s.x, s.y, pick(MAVRICS), 1, spread=4)
        for _ in range(max(1, round(2 * n))): self.drop(s.map, s.x, s.y, random.choice(COLLECT), random.randint(1, 3), spread=4)
        if killer is not None and killer.ch:
            self.herald("{[Starfall]} {%s} has broken the fallen star of {%s}!" % (killer.ch["name"], data().maps[s.map]["name"]))
        self.stars.remove(s)

    # ---------- the panel ----------
    def on_action(self, name):
        if self.stars: return "Stars are falling already."
        self.again = 0
        return "The herald announces the next shower."

    def on_settings(self): self.again = min(self.again, time.monotonic() + self.cfg["pause"] * 60)

    def status(self):
        now = time.monotonic()
        if not self.stars: return "Next shower in %d:%02d" % divmod(max(0, int(self.again - now)), 60)
        return " | ".join("%s (%d, %d) lv. %d: %s" % (data().maps[s.map]["name"], s.x, s.y, s.level, "falls in %d s" % max(0, s.falls - now) if s.core is None
                                                    else "core %d%%, %d guardians" % (100 * s.core.hp // s.core.st["hp"], sum(not m.dead for m in s.guards)))
                          for s in self.stars)
