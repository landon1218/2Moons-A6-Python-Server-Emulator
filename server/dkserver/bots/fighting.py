"""The skills of a bot: which ones it uses, when, and where its skill points go.

A cast is the two requests a client sends: 0x5150008 (the motion everybody sees) and a 0x6040000 for every combo step when that
step's hit is due, so MP, cooldowns, weapon rules, damage and effects are the server's own.  The weapon a skill needs is its file's
StyleCode list (skills.Skill.fits), which for a player the client checks."""
import random, struct, time

from .. import conditions as CO
from .. import fishing as FS
from .. import skilleffects as SE
from .. import transup as TU
from ..skills import skills
from ..world import dir_byte, weapon_style
from . import nav

ATTACK, BUFF, HEAL, SUMMON = "attack", "buff", "heal", "summon"
SELF, FRIEND, ENEMY = 16, 2, 4                       # bits of a skill file's Target row
MP_KEEP = 0.12                                       # share of the MP that stays for the next heal


def style_of(bot):
    from .. import items as I
    worn = [I.table().get(I.norm(it)["i"]) for pos, it in bot.ch["suit"] if pos in (4, 5)]
    return weapon_style(t["code"] for t in worn if t and t["type"] == 4)


def role(sk):
    """What a bot uses a skill for, None = not at all."""
    if sk.passive or sk.idx in FS.FISHING_SKILLS.values() or sk.idx in TU.data()["needs"]:
        return None
    rows = [r for step in range(1, 9) for r in [sk.row(1, step)] if r]
    fams = {r[0] // 1000000 for r in rows}
    if not rows: return None
    if 2 in fams: return HEAL if all(r[0] % 1000000 < 300 for r in rows if r[0] // 1000000 == 2) else None
    if any(r[0] == 5000001 for r in rows): return SUMMON
    if fams & {1, 3}: return ATTACK
    if fams == {4} and all(r[0] in (4000003, 4000101) or r[0] == 4000002 and not CO.harms(r[1][1]) for r in rows): return BUFF
    return None


def status_of(sk, lvl):
    """The status a buff gives the caster."""
    r = sk.row(lvl, 1) or sk.row(lvl, 2)
    return r and r[1][2 if r[0] == 4000101 else 1]


class Book:
    """The skills a bot knows, by use; made anew when it learned something or holds another weapon."""
    def __init__(self, bot):
        self.bot, self.key, self.by = bot, None, {}
        self.busy = 0.0                              # until then a cast plays
        self.own = set()                             # heals: cast on itself

    def skills(self, what):
        b = self.bot
        key = (tuple((i, l) for i, l, *_ in b.ch["skills"]), style_of(b))
        if key != self.key:
            self.key, self.by = key, {}
            for i, l in key[0]:
                sk = skills().by_idx.get(i)
                r = sk and sk.cls == b.ch["cls"] and sk.fits(key[1]) and role(sk)
                if r and sk.levels.get(l): self.by.setdefault(r, []).append((sk, l))
            self.own = {sk.idx for sk, _ in self.by.get(HEAL, ())}
            for L in self.by.values(): L.sort(key=lambda s: -s[0].levels[s[1]]["pclv"])
        return self.by.get(what, ())

    def ready(self, sk, lvl):
        b = self.bot; ch = b.ch
        return (time.monotonic() >= b.__dict__.setdefault("cooldowns", {}).get(sk.idx, 0) and ch["mp"] - sk.levels[lvl]["mp"] >= b.max_mp() * MP_KEEP
                and not (b.statuses and CO.speechless(b)))

    # ---------- choosing ----------
    def attack(self, m, away):
        """Something to throw at m, `away` tiles off, or None for a normal swing."""
        if not self.bot.may_strike(quiet=True): return None
        L = [(sk, l) for sk, l in self.skills(ATTACK) if self.ready(sk, l) and away <= self.reach(sk)]
        if not L or random.random() < 0.15: return None
        return random.choice(L[:4])

    def reach(self, sk):
        return max(2.2, float(sk.distance or 2) + 0.4)

    def far(self):
        """How far off this one stands to fight: 0 = goes close, as most of its attacks need it."""
        L = sorted(min(self.reach(sk), 12.0) for sk, l in self.skills(ATTACK))
        return L[len(L) // 2] if L and L[len(L) // 2] > 5 else 0.0

    def casts(self, away):
        """Has it a spell for this distance, now or in the next two seconds?"""
        if away > self.far(): return False
        cd, now, ch = self.bot.__dict__.get("cooldowns", {}), time.monotonic(), self.bot.ch
        return any(away <= self.reach(sk) and cd.get(sk.idx, 0) < now + 2 and ch["mp"] - sk.levels[l]["mp"] >= self.bot.max_mp() * MP_KEEP for sk, l in self.skills(ATTACK))

    def before_fight(self):
        """A buff that has run out, or the creature that is missing."""
        b = self.bot
        for sk, l in self.skills(SUMMON):
            if not b.server.servant_of(b) and self.ready(sk, l): return sk, l
        for sk, l in self.skills(BUFF):
            st = status_of(sk, l)
            if st and st not in b.statuses and self.ready(sk, l): return sk, l
        return None

    def buff_for(self, who):
        """A buff for another player who lacks it."""
        for sk, l in self.skills(BUFF):
            r = sk.row(l, 1) or sk.row(l, 2)
            if r and r[0] == 4000002 and r[1][1] not in who.statuses and self.ready(sk, l): return sk, l
        return None

    def heal(self, who):
        """(skill, level) that helps `who` (a session, the bot itself included), or None."""
        me = who is self.bot
        for sk, l in self.skills(HEAL):
            if self.ready(sk, l) and (me or sk.row(l, 1) and sk.row(l, 1)[0] in (2000001, 2000201)): return sk, l
        return None

    # ---------- casting ----------
    async def cast(self, sk, lvl, oid=0, x=None, y=None):
        """Starts a cast on oid (0 = the bot itself); the hits follow by themselves.  Returns the seconds it takes."""
        b = self.bot; ch = b.ch; lv = sk.levels[lvl]
        b.path, b.leg = [], None
        if x is not None and (x - b.pos[0]) ** 2 + (y - b.pos[1]) ** 2 > 0.01: ch["dir"] = dir_byte(x - b.pos[0], y - b.pos[1])
        px, py = int(b.pos[0] * 128), int(b.pos[1] * 128); key = sk.idx << 4 | lvl
        await b.on_skill_cast(struct.pack("<HBBHIHH", key, 0, 0, 0, oid or ch["id"], px, py), 0)
        n, at = max(1, (lv.get("end") or lv["combo"]) - lv["combo"] + 1), 0.0
        steps = []
        for k in range(1, n + 1):
            at += max(50, sk.ticks.get(lv["combo"] + k - 1, 400)) / 1000.0
            if sk.row(lvl, k) or k == 1: steps.append((k, at))
        hit = lambda k: b.in_world and not b.dead and b.ch and b.ch["map"] == ch["map"] and self._step(key, lv["combo"] + k - 1, px, py, ch["dir"])      # the row, as a client sends it
        for k, t in steps: SE._later(min(t, 4.0), lambda k=k: hit(k))
        at = min(max(at, 0.6), 4.0)
        self.busy = time.monotonic() + at
        b.last_combat = time.monotonic()
        if sk.idx in SE.LEAP: SE._later(at, lambda: self._landed(sk, px / 128.0, py / 128.0))
        return at

    def _step(self, key, k, px, py, d):
        import asyncio
        p = struct.pack("<IHB4xBHH", self.bot.ch["id"], key, k, d & 0xFF, px, py) + bytes(20)
        asyncio.ensure_future(self.bot.on_skill(p, 0))

    def _landed(self, sk, x, y):
        b = self.bot
        if not b.in_world or b.dead: return
        x, y = b.leap_landing(sk, sk.idx, b.skill_target, x, y, b.ch.get("dir", 0))
        if nav.grid(b.ch["map"]).walkable(x, y): b.pos = (x, y)

    # ---------- skill points ----------
    async def learn(self):
        """Spends the skill points like a player who keeps to one weapon: attacks first, then its mastery, then the rest."""
        b, ch = self.bot, self.bot.ch
        for _ in range(12):
            if ch.get("skillpoint", 0) <= 0: return
            st, best = style_of(b), None
            for i, l, *_ in ch["skills"]:
                sk = skills().by_idx.get(i); row = sk and sk.levels.get(l + 1)
                if not row or sk.cls != ch["cls"] or l >= sk.max_level or row["pclv"] > ch["level"] or row["sp"] > ch["skillpoint"] or not sk.fits(st): continue
                if i in FS.FISHING_SKILLS.values(): continue
                w = {ATTACK: 6, HEAL: 5, SUMMON: 5, BUFF: 3}.get(role(sk), 4 if sk.passive else 0)
                s = w - l * 0.8 + sk.levels[1]["pclv"] * 0.03
                if w and (best is None or s > best[0]): best = (s, i)
            if not best: return
            left = ch["skillpoint"]
            await b.on_skill_levelup(struct.pack("<HH", best[1], 1), 0)
            if ch["skillpoint"] >= left and left: return
