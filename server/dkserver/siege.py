"""The castle siege of Genoa (map 23): its rules come from share/siege/*.csv, the client's texts and the A9 server (re/a9/ds/siege.c), its
windows and packets are the ones the client has had all along.  Offsets here count from the payload (the client's handlers add 0x10).

A week:  a guild master asks for the battle (Leonhart / Bastian, job 22: fee, guild level, emblem, members)  ->  ASKED
         from Wednesday 18:00 on they begin the Seal Ritual (job 32)  ->  RITUAL, and finish the Cave of Abyss (map 29)  ->  PASSED
         they register with it (job 23), three guilds at most  ->  FIGHTER;   the castle's owner may announce the hour (job 24)
Sunday:  the battle, 80 minutes.  Break the gates and the pendants (a broken one goes to the guild that did it the most damage), get up again at
         one's own side or at an own pendant, and with two of them let someone stand by Juto for five minutes: that guild gets the castle.
Not known from any file and chosen here: who holds the pendants at the start (the owner), what a place in the week costs a small server
(config "siege": members 1), the owner's income (a part of what the shops take), a castle that keeps its gates' fortification after a won battle.

packets  0f020006 {npc, code} ask?      0f020001 {i32, fee, DIL} asked       0f02000f / 0f020013 ritual    0f020009 / 0f020003 register
         0f02000c / 0f020005 hour       05280007, 0528000b information       05280000, 05280002 tunnel      05280014, 05280018, 0528001a gates
         0528000f..11 Juto, 05270005 a pendant's owner, 05280013 the battle so far, 05280019 / 0528001b begins / ends at
         12000000 / 12000001 at the login, 12020000..7 news of guilds (8 bytes of routing first)                05290000 a guard"""
import csv, datetime, logging, math, os, struct, time

from . import instances as IN, items as I, pcdata
from .gamedata import data
from .net import now_ms

log = logging.getLogger("siege")

MAP, RITUAL_MAP, JUTO = 23, 29, 2203
FREE, OWNER, ASKED, FIGHTER, RITUAL, PASSED = range(6)                                    # what the client calls the siege state of a guild
JOBS = (21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 32, 36, 40)
JOB_GUARDS = 33                                                                          # the guards' shop is an ordinary shop
GATES = {0: "East Gate", 1: "West Gate", 2: "South Gate"}
GATE_JOB = {27: 0, 28: 1, 29: 2}
PENDANTS = (101, 102, 103, 104, 105)
BOND_STATUS, MOST_GUILDS, NEED = 10050, 3, 2                                              # "you possess 2 or more pendants"
GUARDS = {4010 + k: 50001 + k for k in range(6)}                                         # item -> creature/sentry.csv
WATCH = {36: (0x52d0000, MAP), 40: (0x5310000, 22)}                                      # observer windows


def config():
    """share/siege/config.csv"""
    out = dict(MONEY=50000000, LEVEL=3, MAXSENTRY=100, WARTIME=4800, REVIVALTICK=15000, DESCREASETICKPERZEOLITE=2000, REIGNOCCUPYTIME=300,
               REIGNMAXDISTANCE=5, INFORMALARMTIME=5, ZEOLITENONPKTIME=300000, DAMAGEBONUSRATIO=15)
    p = os.path.join(I.SHARE, "siege", "config.csv")
    if os.path.exists(p): out.update({r[0].strip(): int(r[1]) for r in csv.reader(open(p, encoding="latin-1")) if len(r) > 1 and r[1].strip().lstrip("-").isdigit()})
    return out


def places():
    """{number: (x, y)} of share/siege/location.csv: 1 inner castle, 2 outer castle, 101.. by the pendants, 201 after the battle"""
    loc, out = pcdata.tables().locations, {}
    for r in IN.rows(os.path.join(I.SHARE, "siege", "location.csv")):
        if r and r[0].isdigit() and int(r[1]) in loc: out[int(r[0])] = (loc[int(r[1])]["x"], loc[int(r[1])]["y"])
    return out


def _s(t, n): return (t or "").encode("latin-1", "replace")[:n - 1].ljust(n, b"\0")


def routed(b): return bytes(8) + b


class Stone(IN.Brick):
    """A gate or a pendant.  Pendants carry the name of the guild that holds them."""
    def __init__(self, oid, uid, idx, d, x, y, extra=0):
        super().__init__(oid, uid, idx, _Place, d, x, y); self.owner, self.by, self.safe = 0, {}, 0.0      # safe: until then a pendant that changed hands cannot be hit
        self.st = dict(self.st, hp=self.st["hp"] + extra); self.hp = self.st["hp"]; self.sign = (0, 0, "")

    @property
    def mode(self): return int(not self.safe)

    def appear(self):
        b = bytearray(super().appear()); bg, icon, name = self.sign
        struct.pack_into("<I", b, 0, self.uid); struct.pack_into("<HH", b, 0x24, icon, bg); b[0x2a:0x4b] = _s(name, 33); return bytes(b)


class _Place: id = real = MAP


def _guard(world, key, idx, x, y, d, hp=None):
    from .world import MON_STYLE, ST_STAND, Monster, moveinfo

    class Guard(Monster):
        APPEAR, guard = 0x5290000, True

        def appear(self):
            return struct.pack("<IHHiI", self.oid, self.idx, 0, self.hp, self.key) + moveinfo(self.x, self.y, ST_STAND, self.dir, ahead=0, style=MON_STYLE)[:25] + bytes(11)

    g = Guard(world.new_oid(), idx, MAP, x, y, 1e9); g.key = key; g.dir = d & 0xFF; g.next_wander = 1e18
    if hp: g.hp = hp
    return g


class Siege:
    def __init__(self, world):
        self.world, self.cfg, self.own = world, config(), dict(world.cfg.get("siege") or {})
        self.s = dict(owner=0, states={}, hour=None, gates={}, guards=[], fought="", week="", chest=0, next_key=1)
        self.s.update(world.db.get_state("siege") or {}); self.shift = datetime.timedelta(); self.open = bool(self.own.get("always_open"))
        self.on = False; self.until = self.next_second = self.next_news = 0.0; self.stones, self.bond, self.late, self.back = {}, None, False, []

    # ---- calendar ----
    def clock(self): return datetime.datetime.now() + self.shift
    def save(self): self.world.db.set_state("siege", self.s)
    def sunday(self, now=None): now = now or self.clock(); return (now + datetime.timedelta(days=6 - now.weekday())).date()

    def day(self, now):
        """The Sunday all requests and the announced hour are for: after this week's battle that is the next one."""
        day = self.sunday(now); return day + datetime.timedelta(days=7) if self.s["fought"] == day.isoformat() else day

    def start(self):
        """When the next battle begins."""
        now = self.clock(); day = self.day(now); hour = self.s["hour"] if self.s["hour"] is not None else 21
        if now >= datetime.datetime.combine(day, datetime.time(hour)) + datetime.timedelta(seconds=self.cfg["WARTIME"]):
            day += datetime.timedelta(days=7); hour = 21
        return datetime.datetime.combine(day, datetime.time(hour))

    def to_start(self): return max(0, int((self.start() - self.clock()).total_seconds()))
    def date(self): return int(self.start().strftime("%y%m%d%H%M"))
    def asking(self): return not self.on and (self.open or self.clock().weekday() < 6)

    def ritual_time(self):
        n = self.clock(); return not self.on and (self.open or (n.weekday(), n.hour) >= (2, 18) and n.weekday() < 6)

    # ---- guilds ----
    def guild(self, gid): return self.world.db.guild(gid) if gid else None
    def state(self, gid): return OWNER if gid and gid == self.s["owner"] else self.s["states"].get(str(gid), FREE) if gid else FREE
    def fighters(self): return [int(g) for g, st in self.s["states"].items() if st == FIGHTER and self.guild(int(g))]
    def side(self, p): gid = (p.ch or {}).get("guild_id") or 0; return gid if self.state(gid) in (OWNER, FIGHTER) else 0
    def people(self): return [p for p in list(self.world.players.values()) if p.ch and p.in_world]
    def field(self): return self.world.players_on(MAP)
    def tell(self, msg, b, gid=None): [p.send(msg, b) for p in self.people() if gid is None or p.ch.get("guild_id") == gid]

    def master(self, g):
        from .guild import _find_member, _mn
        m = _find_member(g, char_id=g.get("master")); return _mn(m) if m else ""

    def record(self, gid):
        g = self.guild(gid)
        if not g: return bytes(0x42)
        return _s(g["name"], 33) + _s(self.master(g), 25) + struct.pack("<HHHBB", int(g.get("mark_bg", 0)), int(g.get("mark_icon", 0)), int(g.get("mark_effect", 0)), 0, 0)

    def set_state(self, gid, st):
        self.s["states"].pop(str(gid), None)
        if st: self.s["states"][str(gid)] = st
        self.save(); log.info("guild %s: siege state %d", gid, st)

    def why_not(self, p):
        """(guild, the reasons that every step has in common: 0, 'guild', 'master')"""
        g = p.current_guild()
        return (None, "guild") if not g else (g, "master" if g.get("master") != p.ch["id"] else 0)

    # ---- the week: each step returns the number of its answer ----
    def may_ask(self, p):
        g, why = self.why_not(p)
        if self.on: return -300
        if why: return -33 if why == "guild" else -301
        st = self.state(g["id"])
        if st: return {OWNER: -307, ASKED: -303, FIGHTER: -306, RITUAL: -304, PASSED: -305}[st]
        if not self.asking(): return -308
        if len(self.fighters()) >= MOST_GUILDS: return -311
        if int(g.get("level", 1)) < self.cfg["LEVEL"]: return -302
        if not g.get("mark_icon") and not g.get("mark_bg"): return -34
        if len(g.get("members", [])) < int(self.own.get("members", 1)): return -310
        return -32 if p.ch.get("money", 0) < self.fee() else 0

    def fee(self): return int(self.own.get("fee", self.cfg["MONEY"]))

    def ask(self, p):
        r = self.may_ask(p); gid = p.ch.get("guild_id")
        if not r:
            p.ch["money"] -= self.fee(); p.save(); self.set_state(gid, ASKED); self.tell(0x12020000, routed(bytes(8)), gid)
        p.send(0xf020001, struct.pack("<iII", r, self.fee(), p.ch.get("money", 0)) + bytes(4)); return r

    def may_ritual(self, p):
        g, why = self.why_not(p)
        if why: return 2 if why == "guild" else 5
        st = self.state(g["id"])
        if st != ASKED: return {FREE: 7, OWNER: 11, FIGHTER: 10, RITUAL: 8, PASSED: 9}[st]
        if len(self.fighters()) >= MOST_GUILDS: return 12
        return 0 if self.ritual_time() else 1

    def ritual(self, p):
        r = self.may_ritual(p); gid = p.ch.get("guild_id")
        if not r: self.set_state(gid, RITUAL); self.news(gid)
        p.send(0xf020013, struct.pack("<i", r) + bytes(12)); return r

    def may_begin_abyss(self, p):
        """Asked by the Cave of Abyss at its end: is this the master of a guild that has begun the ritual?"""
        g, why = self.why_not(p); return int(not why)

    def passed(self, p):
        """The Seal Ritual is done (0x12020007: the client's text for each result)."""
        g, why = self.why_not(p); st = self.state(g["id"]) if g else FREE
        r = -301 if why else 0 if st == RITUAL else {FREE: -303, ASKED: -302, OWNER: -306, FIGHTER: -305, PASSED: -304}[st]
        if not r: self.set_state(g["id"], PASSED); self.news(g["id"])
        p.send(0x12020007, routed(struct.pack("<i", r) + bytes(4))); return r

    def may_register(self, p):
        g, why = self.why_not(p)
        if self.on: return -300
        if why: return -33 if why == "guild" else -301
        st = self.state(g["id"])
        if st != PASSED: return {FREE: -302, ASKED: -303, FIGHTER: -305, RITUAL: -304, OWNER: -306}[st]
        if len(self.fighters()) >= MOST_GUILDS: return -309
        return 0

    def register(self, p):
        r = self.may_register(p)
        if not r: self.confirm(p.ch["guild_id"])
        p.send(0xf020003, struct.pack("<i", r) + bytes(12)); return r

    def confirm(self, gid):
        g = self.guild(gid); self.set_state(gid, FIGHTER)
        self.tell(0x12020001, routed(_s(g["name"], 33) + bytes(7)), gid); self.tell(0x12020002, routed(self.record(gid) + bytes(6)))

    def news(self, gid): self.tell(0x12020004, routed(bytes([self.state(gid)]) + bytes(7)), gid)

    def may_announce(self, p):
        g, why = self.why_not(p)
        if why == "guild": return -32
        if self.state(g["id"]) != OWNER: return -301
        if why: return -302
        if self.on: return -35
        if self.s["hour"] is not None: return -304
        return 0 if self.asking() else -34

    def announce(self, p, hour):
        r = self.may_announce(p)
        if not r and not 10 <= hour <= 22: r = -33                                     # the hours the window names
        if not r: self.s["hour"] = hour; self.save(); self.tell(0x12020003, routed(struct.pack("<IIII", self.date(), self.to_start(), 0, 0)))
        p.send(0xf020005, struct.pack("<iB3xII", r, hour & 0xFF, self.date(), self.to_start())); return r

    # ---- the castle ----
    def furnish(self, mp=None):
        """Gates, pendants and guards of the castle.  In peace its gates stand open."""
        mp = mp or self.world.map(MAP)
        for o in list(self.stones.values()) + [m for m in mp.monsters.values() if getattr(m, "guard", 0)]: self.vanish(mp, o)
        self.stones = {}; self.back = []
        for uid in IN.placed_bricks(MAP): self.put(mp, uid, self.s["owner"])
        for key, idx, x, y, d in self.s["guards"]: g = _guard(self.world, key, idx, x, y, d); mp.monsters[g.oid] = g

    def put(self, mp, uid, owner=0):
        idx, d, x, y, _ = IN.placed_bricks(MAP)[uid]; gate = uid in GATES
        o = Stone(self.world.new_oid(), uid, idx, d, x, y, int(self.s["gates"].get(str(uid), 0)) if gate else 0)
        if gate: o.state = IN.ST_CLOSE if self.on else IN.ST_OPEN
        else: self.give(o, owner)
        self.stones[uid] = o; mp.monsters[o.oid] = o; return o

    def give(self, o, gid):
        g = self.guild(gid); o.owner = gid if g else 0; o.by = {}; o.sign = (int(g.get("mark_icon", 0)), int(g.get("mark_bg", 0)), g["name"]) if g else (0, 0, "")      # guild.py has the names the wrong way round: mark_bg is the symbol

    def vanish(self, mp, o):
        mp.monsters.pop(o.oid, None)
        for p in self.field():
            if o.oid in p.known: p.known.discard(o.oid); p.send(0x5270001 if o.brick else 0x50d0005, struct.pack("<I", o.oid) + bytes(12 if o.brick else 0))

    @staticmethod
    def whose(p, n): p.send(0x5270005, struct.pack("<I", n.uid) + _s(n.sign[2], 33) + bytes(3))

    def held(self, gid): return [u for u in PENDANTS if gid and u in self.stones and self.stones[u].owner == gid]

    # ---- fighting ----
    def foes(self, a, b):
        """In the castle only the sides of a battle fight each other."""
        sa, sb = self.side(a), self.side(b); return bool(self.on and sa and sb and sa != sb and not watching(a) and not watching(b))

    def may_hit(self, p, m):
        s = self.side(p)
        if not self.on or not s or watching(p): return False
        if getattr(m, "guard", 0) or m.uid in GATES: return s != self.s["owner"]
        return s != m.owner and not m.safe

    def hit(self, m, p, dmg): s = self.side(p); m.by[s] = m.by.get(s, 0) + dmg

    def down(self, m, p):
        """A gate or a pendant is broken.  A pendant comes back at once for the guild that did it the most damage; who breaks it gets
        DAMAGEBONUSRATIO % of its endurance on top, and wins a tie (A9 DS.exe 0x4fd570, 0x4fd630)."""
        m.corpse_at = 0; m.respawn_at = 1e18; now = time.monotonic(); m.state = IN.ST_DEAD
        log.info("%s broke %s", p.ch["name"], m.st["name"])
        last = self.side(p); m.by[last] = m.by.get(last, 0) + m.st["hp"] * self.cfg["DAMAGEBONUSRATIO"] // 100
        most = max((g for g in m.by if self.state(g) in (OWNER, FIGHTER)), key=lambda g: (m.by[g], g == last), default=last)
        self.back.append((now + (2 if m.uid in GATES else 3), m, most))
        if m.uid not in GATES: m.owner = 0

    def guard_down(self, m):
        self.s["guards"] = [g for g in self.s["guards"] if g[0] != m.key]; self.save(); m.respawn_at = 1e18

    def begin(self, seconds=None):
        self.on, self.late = True, False; self.until = time.monotonic() + (seconds or self.cfg["WARTIME"]); self.next_news = 0.0; self.bond = None
        log.info("the battle begins: owner %s, attackers %s", self.s["owner"], self.fighters())
        for p in self.field():
            if not self.side(p) and not watching(p) and not p.gm: p.warp(*p.town())
        self.furnish(); self.tell(0x5280019, bytes(16)); self.tell(0x528001b, self.end_packet())

    def end_packet(self): return struct.pack("<I", int(now_ms() / 1000 + max(0, self.until - time.monotonic()))) + bytes(12)

    def finish(self, winner=0):
        """winner = the guild that stood by Juto; without one the owner keeps the castle."""
        if self.bond: self.break_bond(0)
        old, new = self.s["owner"], winner or self.s["owner"]; self.on = False; self.until = 0.0; took = {int(k) for k in self.s["states"]} | {old}
        self.s.update(owner=new, states={}, hour=None, guards=[], fought=self.sunday().isoformat())      # the guards' item text: they go when the battle ends
        if new != old: self.s.update(gates={}, chest=0)
        self.save(); g = self.guild(new); log.info("the battle is over: %s", g["name"] if g else "nobody's castle")
        self.tell(0x12020006, routed(_s(g["name"] if g else "", 33) + bytes([0 if g else 1]) + bytes(6)))
        if g: self.tell(0x12020005, routed(_s(g["name"], 33) + struct.pack("<BxxIB3xI", 0, self.date(), 0, self.to_start()) + bytes(8)))
        for gid in took - {new, 0, None}: self.news(gid)                                # their part is over: the box at the screen's edge goes
        for p in self.field():
            if watching(p): continue
            if p.dead: p.dead = False; p.ch["hp"], p.ch["mp"] = p.max_hp(), p.max_mp(); p.shield = p.shield_max(); p.pending_revive = True
            if p.ch.get("guild_id") == new and new: p.warp(MAP, *places()[201])
            elif not p.gm: p.warp(*p.town())
        self.furnish()
        for p in self.people(): self.welcome(p)

    # ---- Juto ----
    def touch(self, p, npc):
        """0x528000f: 0 begins, 5 not an attacker, 7 fewer than two pendants"""
        s = self.side(p); r = 0
        if not self.on: r, t = 1, "You can empathize with Juto only during the Siege Battle."
        elif self.state(s) != FIGHTER: r, t = 5, "Only the offending guild can empathize with Juto."
        elif self.bond: r, t = 2, "Juto is already empathizing with somebody."
        elif len(self.held(s)) < NEED: r, t = 7, ""
        elif p.dist(npc["x"], npc["y"]) > self.cfg["REIGNMAXDISTANCE"] + 2: r, t = 8, "You are too far away from Juto."
        p.send(0x528000f, bytes([r]) + bytes(15))
        if r: t and p.sys_msg(t); return r
        now = time.monotonic(); sec = self.cfg["REIGNOCCUPYTIME"]
        self.bond = dict(p=p, gid=s, npc=npc, end=now + sec); p.add_status(BOND_STATUS, sec * 1000)
        self.tell(0x5280010, self.names(p, s) + bytes(20)); self.juto(npc, 1); return 0

    def names(self, p, gid): return _s(self.guild(gid)["name"], 33) + _s(pcdata.session_name(p), 25) + bytes(2)

    def juto(self, npc, st):
        npc["juto"] = st
        for p in self.field(): npc["oid"] in p.known and p.send(0x5050010, struct.pack("<IB", npc["oid"], st) + bytes(11))

    def bond_fails(self):
        b = self.bond; p = b["p"]
        if self.world.players.get((p.ch or {}).get("id")) is not p or p.ch["map"] != MAP: return 3
        return 2 if p.dead else 1 if p.dist(b["npc"]["x"], b["npc"]["y"]) > self.cfg["REIGNMAXDISTANCE"] + 2 else 4 if len(self.held(b["gid"])) < NEED else 0

    def break_bond(self, why):
        b, self.bond = self.bond, None; p = b["p"]
        if p.ch: p.remove_status(BOND_STATUS)
        self.juto(b["npc"], 2 if why else 0)
        if why: self.tell(0x5280011, self.names(p, b["gid"])[:58] + bytes([why]) + bytes(5)) if p.ch else None

    # ---- time ----
    def tick(self, now):
        if now < self.next_second: return
        self.next_second = now + 1.0
        for e in [e for e in self.back if now >= e[0]]:
            self.back.remove(e); mp = self.world.map(MAP); _, o, gid = e; self.vanish(mp, o)
            if o.uid in GATES: self.stones.pop(o.uid, None)
            elif self.on:
                n = self.put(mp, o.uid, gid); n.safe = now + self.cfg["ZEOLITENONPKTIME"] / 1000
                for p in self.field(): self.whose(p, n)
        for p in self.field():                                                          # every map load forgets the owners (the death window reads them)
            if p.siege_seen != p.entered_at:
                p.siege_seen = p.entered_at
                for u in PENDANTS: u in self.stones and self.stones[u].owner and self.whose(p, self.stones[u])
        if not self.on: return self.calendar()
        for o in self.stones.values():
            if o.safe and now >= o.safe:
                o.safe = 0.0
                for p in self.field(): o.oid in p.known and p.send(0x5270003, struct.pack("<IB", o.oid, 1) + bytes(3))
        if self.bond:
            why = self.bond_fails()
            if why: self.break_bond(why)
            elif now >= self.bond["end"]: return self.finish(self.bond["gid"])
        if now >= self.until:
            if not self.bond: return self.finish()
            if not self.late: self.late = True; self.until = self.bond["end"] + 1; self.tell(0xf030008, bytes(16)); self.tell(0x528001b, self.end_packet())      # extra time
        if now >= self.next_news: self.next_news = now + self.cfg["INFORMALARMTIME"]; b = self.report(); [p.send(0x5280013, b) for p in self.field()]

    def calendar(self):
        now = self.clock(); day = self.day(now).isoformat()
        if self.s["week"] != day:                                                        # a new week: all requests of the last one are gone
            if self.s["week"]: self.s.update(states={}, hour=None)
            self.s["week"] = day; self.save()
        if not self.own.get("enabled", True) or now.date().isoformat() != day: return
        begin = datetime.datetime.combine(now.date(), datetime.time(self.s["hour"] if self.s["hour"] is not None else 21)); over = begin + datetime.timedelta(seconds=self.cfg["WARTIME"])
        if not begin <= now < over: return
        if self.fighters(): return self.begin((over - now).total_seconds())
        self.s.update(fought=day, states={}, hour=None); self.save(); log.info("no guild came to the battle")

    def report(self):
        """0x5280013, 0x3a4 bytes: the gates, then every pendant with its holder, what is left of it and who has hit it most."""
        left = lambda o: 0 if not o or o.dead else max(1, math.ceil(100 * o.hp / o.st["most"])); b = bytearray(0x3a4); b[0] = 3; b[0x1c] = 5
        for k in GATES: struct.pack_into("<IB", b, 4 + 8 * k, k, left(self.stones.get(k)))
        for k, u in enumerate(PENDANTS):
            o = self.stones.get(u); at = 0x20 + 0xb4 * k; struct.pack_into("<I", b, at, u)
            if not o: continue
            bg, icon, name = o.sign; b[at + 4:at + 37] = _s(name, 33); struct.pack_into("<HHB", b, at + 0x26, bg, icon, left(o))
            for n, (gid, dmg) in enumerate(sorted(o.by.items(), key=lambda e: -e[1])[:4]):
                g = self.guild(gid); b[at + 0x2b + 0x22 * n:at + 0x4c + 0x22 * n] = _s(g["name"] if g else "", 33); b[at + 0x4c + 0x22 * n] = min(100, 100 * dmg // o.st["most"])
        return bytes(b)

    # ---- people ----
    def welcome(self, p):
        """The login, and the new week after a battle."""
        p.send(0x12000000, routed(struct.pack("<III", 0, self.date(), self.to_start()) + bytes(20))); gid = p.ch.get("guild_id") or 0
        if gid and p.current_guild():
            r = self.record(self.s["owner"]); p.send(0x12000001, routed(bytes(1) + r[:58] + bytes(1) + r[58:64] + bytes(6)))       # the own state came with the guild (0x11000005)
        if gid and gid == self.s["owner"]: p.send(0x12000002, routed(bytes(4) + self.defence())); self.pay(p)
        if self.on: p.send(0x528001b, self.end_packet())

    def defence(self):
        """What the owner has built: {u16 length, u8 gates, u8 guards, gates {u32, u8 level, u32 endurance}, guards {u32, u16 kind, map, x, y}}"""
        b = b"".join(struct.pack("<IBI", k, 0, int(self.s["gates"].get(str(k), 0))) for k in GATES) + b"".join(struct.pack("<IHHHH", k, i, MAP, int(x), int(y)) for k, i, x, y, _ in self.s["guards"])
        return struct.pack(">H", len(b) + 4) + bytes([len(GATES), len(self.s["guards"])]) + b

    def tax(self, dil):
        """The owner of the castle gets share/siege/tax.csv's 6 % of what the shops take (prices stay as they are)."""
        if self.s["owner"] and dil > 0: self.s["chest"] += int(dil * 6 // 100)

    def pay(self, p):
        g, why = self.why_not(p)
        if why or not self.s["chest"] or g["id"] != self.s["owner"]: return
        n = p.add_money(min(self.s["chest"], 2000000000)); n = self.s["chest"] if n is None else n
        p.sys_msg("Taxes of Genoa Castle: %s DIL." % format(self.s["chest"], ",")); self.s["chest"] = 0; self.save()

    def bring_home(self, ch):
        """A login inside the castle: only the owner's people and the sides of a battle stay."""
        back = ch.pop("watch", None); st = self.state(ch.get("guild_id") or 0)
        if back: ch["map"], ch["x"], ch["y"] = back; return                                 # logged out as a spectator
        if ch["map"] == MAP and not (st == OWNER or st == FIGHTER and self.on): ch["map"], ch["x"], ch["y"] = ch.get("rmap", 0), ch.get("rx", 232), ch.get("ry", 158)

    def closed_for(self, p): return self.on and not self.side(p) and not watching(p) and not p.gm

    def revive(self, p, where=None):
        """Where a fallen fighter gets up: the own side, or the place of a pendant the own guild holds."""
        s = self.side(p); home = 1 if self.state(s) == OWNER else 2; at = places()
        if where in PENDANTS and where in self.held(s): return (MAP,) + at[where]
        return (MAP,) + at[home] if where in (None, home) else None

    def wait(self, p): return max(0.0, self.cfg["REVIVALTICK"] - self.cfg["DESCREASETICKPERZEOLITE"] * len(self.held(self.side(p)))) / 1000

    # ---- the owner's defence ----
    def may_build(self, p):
        g, why = self.why_not(p)
        return 2 if self.on else 4 if why == "guild" or self.state(g["id"]) != OWNER else 5 if why else 0

    def fortify(self, p, gate, dil):
        """1,000 DIL are one point of endurance, up to the gate's MaxHP in brick.csv (original 0x847810)."""
        r = {0: 0, 2: 1, 4: 3, 5: 4}[self.may_build(p)]; have = int(self.s["gates"].get(str(gate), 0)); n = dil // 1000; st = IN.brick_table()[IN.placed_bricks(MAP)[gate][0]] if gate in GATES else {}
        if not r: r = 6 if gate not in GATES else 7 if p.ch.get("money", 0) < dil else 8 if n < 1 else 10 if dil % 1000 else 9 if st["hp"] + have + n > st["most"] else 0
        if not r: p.ch["money"] -= n * 1000; p.save(); self.s["gates"][str(gate)] = have = have + n; self.save()
        p.send(0x5280018, struct.pack("<B3xIII", r, gate, 0 if r else n * 1000, have))
        if not r: p.sync_money(); self.furnish()
        return r

    def place(self, p, item):
        """A guard item is used: the guard stands where its master does."""
        idx = GUARDS[item]; why = self.may_build(p)
        if p.ch["map"] != MAP: why = "Guards can be placed only in Genoa Castle."
        elif why: why = {2: "Cannot position guard during the battle.", 4: "Only the defending guild can position guards.", 5: "Only the master of defending guild can position it."}[why]
        elif len(self.s["guards"]) >= self.cfg["MAXSENTRY"]: why = "Exceeded the max number of guards."
        if why: p.sys_msg(why); return False
        key = self.s["next_key"]; self.s["next_key"] += 1; x, y = p.pos; d = p.ch.get("dir", 0) & 0xFF
        self.s["guards"].append([key, idx, round(x, 2), round(y, 2), d]); self.save(); g = _guard(self.world, key, idx, x, y, d); self.world.map(MAP).monsters[g.oid] = g
        for q in self.field():                                                          # the client counts a guard only when it already sees it
            if q.ch.get("guild_id") != self.s["owner"] or q.dist(x, y) > 32: continue
            if g.oid not in q.known: q.known.add(g.oid); q.send(g.APPEAR, g.appear())
            q.send(0x528000c, struct.pack("<IIHH", g.oid, key, int(x), int(y)) + bytes(4))
        return True

    def recall(self, p, oid):
        """0x528000d: the master takes a guard back (0x528000e: the item, the guard's number, result)."""
        g = self.world.map(MAP).monsters.get(oid); why = self.may_build(p); item = None
        r = 1 if p.dead else 3 if p.ch["map"] != MAP else 4 if why == 2 else 6 if why == 4 else 7 if why == 5 else 0 if getattr(g, "guard", 0) else 2
        if not r:
            item = I.new_item(next(i for i, k in GUARDS.items() if k == g.idx))
            if not p.give_item(item): r = 9
        p.send(0x528000e, (I.raw(item) if item and not r else b"").ljust(0x24, b"\0") + struct.pack("<IB", oid, r) + bytes(7))
        if not r: self.guard_down(g); self.vanish(self.world.map(MAP), g)
        return r

    def prey(self, mp, m, now):
        """Guards go for the attackers they see."""
        if not self.on: return
        for p in self.field():
            if not p.dead and p.dist(m.x, m.y) <= m.st["sight"] and self.state(self.side(p)) == FIGHTER: m.target = p.ch["id"]; m.next_atk = now + 0.8; return


def watching(p): return p.__dict__.get("watch_from")


class SiegeMixin:
    MOD_HANDLERS = {0xf020000: "on_siege_ask", 0xf020012: "on_siege_ritual", 0xf020002: "on_siege_register", 0xf020004: "on_siege_hour", 0x528000a: "on_siege_info",
                      0x5280001: "on_siege_tunnel", 0x5280003: "on_siege_revive", 0x5280017: "on_siege_fortify", 0x5280015: "on_siege_gates_close", 0x528000d: "on_siege_recall",
                      0x52d0001: "on_watch_move", 0x52d0003: "on_watch_enter", 0x52d0005: "on_watch_leave", 0x52d0007: "on_watch_chat", 0x5310001: "on_watch_enter", 0x5310003: "on_watch_leave"}

    def open_siege_job(self, n, jt):
        g = self.server.siege; oid = n["oid"]; ask = lambda msg, code: self.send(msg, struct.pack("<IB", oid, code) + bytes(11)); self.siege_npc = n
        log.info("%s: siege job %d", self.ch["name"], jt)
        if jt == 22: ask(0xf020006, {0: 0, -32: 0, -34: 0, -310: 0, -300: 11, -33: 3, -301: 4, -302: 6, -303: 7, -304: 7, -305: 8, -306: 9, -307: 10, -308: 2, -311: 5}[g.may_ask(self)])
        elif jt == 32: ask(0xf02000f, {0: 0, 1: 1, 2: 2, 5: 4, 7: 5, 8: 6, 9: 7, 10: 8, 11: 9, 12: 3}[g.may_ritual(self)]); g.may_ritual(self) == 1 and self.sys_msg("The Seal Ritual is available from Wednesday 18:00 until Saturday.")
        elif jt == 23: ask(0xf020009, {0: 0, -300: 10, -33: 2, -301: 3, -302: 6, -303: 7, -304: 7, -305: 8, -306: 9, -309: 4}[g.may_register(self)])
        elif jt == 24:
            r = g.may_announce(self); ask(0xf02000c, {0: 0, -32: 2, -301: 3, -302: 4}.get(r, 5) if r in (0, -32, -301, -302) else 5)
            if r not in (0, -32, -301, -302): self.sys_msg({-304: "You have already announced the time for Siege Battle.", -35: "Siege Battle has already started."}.get(r, "It is not the right time period to announce Siege Battle."))
        elif jt == 26: self.send(0x5280007, struct.pack("<B3xI", 0, oid) + bytes(8))
        elif jt == 21: self.send(0x5280000, struct.pack("<B3xI", self._tunnel_why(), oid) + bytes(8)); self._tunnel_why() and self.release_dialog()
        elif jt in GATE_JOB: r = g.may_build(self); self.send(0x5280014, struct.pack("<B3xIB", r, oid, jt) + bytes(7)); r and self.release_dialog()
        elif jt == 30:
            r = {0: 0, 2: 2, 4: 3, 5: 0}[g.may_build(self)]
            self.send(0x528001a, struct.pack("<B3xI", r, oid) + b"".join(struct.pack("<II", k, int(g.s["gates"].get(str(k), 0))) for k in GATES)); r and self.release_dialog()
        elif jt == 25: self.release_dialog(); g.touch(self, n)
        elif jt in WATCH: self.watch_open(jt)

    async def on_siege_ask(self, p, f8): self.server.siege.ask(self) if self.ch else None
    async def on_siege_ritual(self, p, f8): self.server.siege.ritual(self) if self.ch else None
    async def on_siege_register(self, p, f8): self.server.siege.register(self) if self.ch else None
    async def on_siege_hour(self, p, f8): self.server.siege.announce(self, p[0]) if self.ch else None
    async def on_siege_recall(self, p, f8): self.server.siege.recall(self, struct.unpack_from("<I", p)[0]) if self.ch else None
    async def on_siege_fortify(self, p, f8): self.server.siege.fortify(self, *struct.unpack_from("<II", p)) if self.ch else None
    async def on_siege_gates_close(self, p, f8): self.send(0x5280016, bytes(16))

    async def on_siege_info(self, p, f8):
        """0x528000b: show the date (it is always known here), battle, ritual, date, the owner's record and up to three attackers'."""
        g = self.server.siege; f = g.fighters()[:3]; own = g.guild(g.s["owner"])
        b = struct.pack("<BBBBIBB", 0, 1, g.on, g.ritual_time(), g.date(), bool(own), 0) + g.record(g.s["owner"] if own else 0)
        self.send(0x528000b, (b + bytes([len(f), 0]) + b"".join(g.record(x) for x in f)).ljust(0x114, b"\0"))

    # ---- tunnels and getting up ----
    def _tunnel_why(self):
        g = self.server.siege; st = g.state(self.ch.get("guild_id") or 0) if self.current_guild() else FREE
        return 2 if not self.ch.get("guild_id") else 3 if st not in (OWNER, FIGHTER) else 0

    async def on_siege_tunnel(self, p, f8):
        """The owner's people go in at any time, attackers during the battle."""
        if not self.ch: return
        g = self.server.siege; to = struct.unpack_from("<H", p)[0]; st = g.state(g.side(self)) if self.current_guild() else FREE
        why = 3 if not self.ch.get("guild_id") else 4 if st not in (OWNER, FIGHTER) else 8 if st == OWNER and to != 1 else 9 if st == FIGHTER and to != 2 else 6 if st == FIGHTER and not g.on else 0
        at = places().get(to, (0, 0)); answer = (0x5280002, struct.pack("<HHHB", MAP, at[0], at[1], why) + bytes(9))      # a map point is {map, x, y}
        if why: return self.send(*answer)
        self.warp(MAP, *at, reply=answer); self.save()

    async def on_siege_revive(self, p, f8):
        if not self.ch: return
        g = self.server.siege; to = struct.unpack_from("<H", p)[0]; no = lambda r: self.send(0x5280004, bytes([r]) + bytes(27))
        if not self.dead: return no(6)
        if not g.on or not g.side(self): return no(5)
        if time.monotonic() - self.__dict__.get("fell_at", 0) < g.wait(self): return no(1)
        spot = g.revive(self, to)
        if not spot: return no(3)
        self.dead = False; self.ch["hp"], self.ch["mp"] = self.max_hp(), self.max_mp(); self.shield = self.shield_max(); self.warp(*spot); self.send_revive(1); self.pending_revive = True; self.save()

    # ---- spectators ----
    def watch_open(self, jt):
        msg, m = WATCH[jt]; self.watch_job = jt; self.release_dialog(); n = sum(1 for q in self.server.players.values() if watching(q) and q.ch["map"] == m); self.send(msg, struct.pack("<II", n, 1000) + bytes(8))

    async def on_watch_enter(self, p, f8):
        """The camera flies over the castle: nobody sees the spectator, and nothing can be hit."""
        jt = self.__dict__.get("watch_job")
        if not self.ch or jt not in WATCH or watching(self) or self.dead: return
        msg, m = WATCH[jt]; at = (204, 258) if m == MAP else (266, 250); self.watch_from = (self.ch["map"], int(self.pos[0]), int(self.pos[1])); self.ch["watch"] = list(self.watch_from); g = self.server.siege
        where = struct.pack("<HHH", m, at[0], at[1]); end = struct.unpack("<I", g.end_packet()[:4])[0] if g.on else 0
        b = struct.pack("<iII", 0, 0, end) + where + struct.pack("<BBf", 0, 0, 10.0) if m == MAP else struct.pack("<iI", 0, 0) + where + struct.pack("<BBf", 0, 0, 5.0)
        self.warp(m, *at, reply=(msg + (4 if m == MAP else 2), b.ljust(0x20, b"\0")))

    async def on_watch_move(self, p, f8):
        if not self.ch or not watching(self): return
        k = struct.unpack_from("<H", p)[0]; row = next((r for r in IN.rows(os.path.join(I.SHARE, "observer", "info.csv")) if r and r[0] == str(MAP)), []); ok = 0 <= k < (len(row) - 5) // 4
        x, y = (int(row[4 + 4 * k]), int(row[5 + 4 * k])) if ok else self.pos; self.pos = (float(x), float(y)); self.ch["x"], self.ch["y"] = int(x), int(y)
        self.send(0x52d0002, struct.pack("<IHHHH", 0, 0, 0, int(y), int(x))[:6] + struct.pack("<HH", int(x), int(y)) + bytes(6))

    async def on_watch_leave(self, p, f8): self.watch_end()

    def watch_end(self):
        back = self.__dict__.pop("watch_from", None)
        if not back or not self.ch: return
        self.ch.pop("watch", None)
        m = self.ch["map"]; b = struct.pack("<iHHHBBf", 0, back[0], back[1], back[2], 0, 0, self.move_speed() if hasattr(self, "move_speed") else 4.0)
        self.warp(*back, reply=(0x52d0006 if m == MAP else 0x5310004, b.ljust(0x20, b"\0"))); self.save()

    async def on_watch_chat(self, p, f8): self.send(0x52d0008, bytes(4) + bytes(p)[4:].ljust(0x1c, b"\0"))


def command(sess, a):
    """.siege [open | close | ask | ritual | pass | join [guild] | owner [guild | none] | hour n | start [minutes] | end [guild] | reset]"""
    g = sess.server.siege; db = sess.server.db; cmd = a[0].lower() if a else ""; name = " ".join(a[1:])
    who = next((x for x in db.guilds() if x["name"].lower() == name.lower()), None) if name else sess.current_guild(); gid = who["id"] if who else 0
    if cmd in ("open", "close"): g.open = cmd == "open"
    elif cmd in ("ask", "ritual", "pass", "join"):
        if not gid: return "Which guild?"
        if gid == g.s["owner"]: return "%s owns the castle." % who["name"]
        if cmd == "join":
            if len(g.fighters()) >= MOST_GUILDS: return "Three guilds are the most."
            g.confirm(gid)
        else: g.set_state(gid, dict(ask=ASKED, ritual=RITUAL)[cmd] if cmd != "pass" else PASSED); g.news(gid)
    elif cmd == "owner":
        if name.lower() != "none" and not gid: return "Which guild?"
        gid = 0 if name.lower() == "none" else gid; g.s["states"].pop(str(gid), None); g.s.update(owner=gid, gates={}, guards=[], chest=0); g.save(); g.furnish(); [g.welcome(p) for p in g.people()]
    elif cmd == "hour":
        if not name.isdigit() or not 10 <= int(name) <= 22: return "An hour from 10 to 22."
        g.s["hour"] = int(name); g.save()
    elif cmd == "start":
        if g.on: return "The battle is on."
        if not g.fighters(): return "No guild takes part (.siege join GUILD)."
        g.begin(float(name) * 60 if name.replace(".", "", 1).isdigit() else None)
    elif cmd == "end":
        if not g.on: return "There is no battle."
        g.finish(gid if name else 0)
    elif cmd == "reset": g.s.update(states={}, hour=None, fought=""); g.save()
    own = g.guild(g.s["owner"]); names = {ASKED: "asked", RITUAL: "in the ritual", PASSED: "passed the ritual", FIGHTER: "attacker"}
    return "Genoa: %s. %s%s. Next battle %s. %s" % (own["name"] if own else "nobody's", "BATTLE, %d min left" % ((g.until - time.monotonic()) / 60) if g.on else "peace", ", all steps open" if g.open else "", g.start().strftime("%a %d.%m. %H:%M"),
                                                    ", ".join("%s: %s" % ((g.guild(int(i)) or {}).get("name", i), names.get(st, st)) for i, st in g.s["states"].items()) or "No requests.")
