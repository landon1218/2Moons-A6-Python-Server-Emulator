"""A11's DK Square: Miseria against Ricchez in the Egutt Desert (map 67), the PvP square of Ardeca.

Client side: bin/a11ui.dll (a11ui/square.cpp, which lists every packet); data: tools/port_square.py.
NPC jobs: 60 take part (lobby list), 61 the Solar Protection Stone, 62 leave; 31 the camps' warp stones.

From A11's files: the six ranks (arena/rank.csv), 30 minutes, 4 people to begin and 42 at most, the score that opens the stone
(ActiveScore), 180 s at the stone, 30 s pause, its power for 180 s (conquest.csv), the missions (field.csv), the seven grades and the
leaver's 15 minutes (activity.csv), where the guard stones stand and what they endure (brick_67_egutt.csv, brick.csv).
Not in A11's client, so chosen here: how many points a deed is worth, what breaks off the communication, and that a camp without its
guard stone cannot be reached by warp stone any more.

Every battle has its own copy of the battlefield, a map number from INSTANCE on that only the server knows (client_map)."""
import logging, math, random, struct, time

from .gamedata import data
from . import specialshop as SP

log = logging.getLogger("square")

JOB_ENTER, JOB_STONE, JOB_LEAVE, JOB_WARP = 60, 61, 62, 31
FIELD, INSTANCE, MAX_ROOMS = 67, 2000, 40
MISERIA, RICCHEZ = 1, 2
# rank: (lowest, highest level, score that opens the stone = 100 %, endurance of a guard stone).  A11 gives the stones of rank S 45 million,
# which its gear needs; here they have twice the A stones
RANKS = {1: (50, 75, 50, 581586), 2: (76, 99, 70, 927654), 3: (100, 130, 100, 1878597), 4: (131, 155, 300, 2400987),
         5: (156, 170, 500, 3453728), 6: (171, 255, 700, 6907456)}
GRADES = (0, 10, 20, 40, 60, 80, 100)
FIGHT, ENTRY, OVER, LEAST, MOST = 1800, 30, 30, 4, 42
TEXT_TITLE, TEXT_MAIN, TEXT_SUB = 300, 301, (302, 303, 0)
HOLD, PAUSE, POWER, POWER_S, PENALTY, PENALTY_S = 180, 30, 11009, 180, 11067, 900
REACH, ALONE, AGAIN = 7.0, 120, 60                                # tiles to the stone; s without any opponent; s before the same victim counts again
KILL, GUARD, TAKE, TAKE_ALL = 20, 20, 100, 20                     # % of the stone's score: a kill, a guard stone (all who hit it), the Solar stone, all of that army
BASE = {MISERIA: (72, 135), RICCHEZ: (431, 368)}
# camps fort, 1st, 2nd: (guard stone, warp stone npc, arrival, dialog of the warp stone)
CAMPS = {MISERIA: ((68.9, 94.2, 5007, (75, 83), 13000), (80.3, 328.9, 5008, (62, 326), 14000), (230.3, 428.6, 5009, (207, 429), 15000)),
         RICCHEZ: ((433.3, 408.8, 5004, (432, 417), 10000), (418.0, 173.6, 5005, (438, 158), 11000), (271.2, 72.0, 5006, (286, 54), 12000))}
WARP_STONES = {c[2]: (t, k) for t, cs in CAMPS.items() for k, c in enumerate(cs)}
GUARD_KIND = {MISERIA: 8523, RICCHEZ: 8522}
GUARD_LEAST = 0.1                                                 # a guard stone is made for 42 people: as strong as the part of them that begins the battle, at least 10 %
NO_FOE, NO_WAY = 16000, 17000                                     # dialogs: the other army's warp stone; that camp has fallen
WAITING, RUNNING, ENDED = 1, 5, 6
# "Mysterious Betrayal": each army's commander at its base blesses a fighter once per battle and has the enemies counted
COMMANDERS = {3471: RICCHEZ, 3476: MISERIA}
BLESSING = {0: 10010, 1: 11010, 3: 12010, 2: 13010, 4: 14010, 5: 15010, 6: 16010}        # "What kind of power ..?" by class; the others are asked like a Knight
RESIST = {15: 3, 30: 5}                                            # defeated enemies -> % PK resistance until the end of the battle


def client_map(m):
    """The map number the client knows."""
    from .instances import FIRST
    return data().maps.get(m, {}).get("real", 0) if m >= FIRST else FIELD if m >= INSTANCE else m          # FIRST.. = copies of dungeon maps


def bring_home(ch):
    """A character saved in a battle that is gone (server stopped, client lost) stands where it came from."""
    back = ch.pop("dks_back", None)
    if ch["map"] >= INSTANCE:
        ch["map"], ch["x"], ch["y"] = back or (ch.get("rmap", 0), ch.get("rx", 232), ch.get("ry", 158))


def rank_of(level):
    return next((r for r, (lo, hi, _, _) in RANKS.items() if lo <= level <= hi), 0)


def foes(a, b):
    """May a hit b?  None = neither is in a battle, the rules of the map count."""
    ba, bb = getattr(a, "arena", None), getattr(b, "arena", None)
    if not ba and not bb:
        if a.ch["map"] != 23: return None
        return a.server.siege.foes(a, b)                              # Genoa Castle: only the sides of its siege
    return ba is bb and ba.state == RUNNING and ba.team(a) != ba.team(b) and ba.team(a) and ba.team(b)


def commander(sess, q, msg):
    """Talk with the commander of an army (quests 3471, 3476)."""
    from . import quests as QM
    b = getattr(sess, "arena", None); active = QM.qstate(sess.ch)["active"]; ask = BLESSING.get(sess.ch["cls"], 10010)
    if not b or b.state != RUNNING or b.team(sess) != COMMANDERS[q.idx]:
        sess.release_dialog(); return sess.sys_msg("This commander gives no orders to you.")
    if msg == 10001:
        if str(q.idx) in active: return sess.quest_say(q, ask)
        a = active[str(q.idx)] = {"n": 0, "counts": {"1": 0}, "npc": getattr(sess, "quest_npc", -1)}
        sess.send(0x50f0002, struct.pack("<H", q.idx) + bytes(14)); sess._send_quest_counters(q, a); sess.save(); return sess.quest_say(q, ask)
    if msg == 10002: return sess.quest_say(q, 10020)
    if msg in q.dialog[ask][1] and str(q.idx) in active and not active[str(q.idx)].get("blessed"):
        active[str(q.idx)]["blessed"] = True; sess.add_status(POWER, POWER_S * 1000)
    sess.release_dialog()


def count_enemy(sess):
    from . import questdata as QD, quests as QM
    for i, a in QM.qstate(sess.ch)["active"].items():
        if int(i) not in COMMANDERS or a["n"] >= max(RESIST): continue
        a["n"] += 1; a["counts"]["1"] = a["n"]; sess.send(0x50f0003, struct.pack("<HBB", int(i), 1, a["n"]) + bytes(12))
        sess.send(0x50f0006, struct.pack("<HH", int(i), {15: 201, 20: 202, 30: 203}.get(a["n"], 200)) + bytes(12))
        if a["n"] in RESIST:
            sess.pk_resist = RESIST[a["n"]]; sess.sys_msg("Your PK Resistance is raised by %d%% until the end of the battle." % sess.pk_resist)


def end_orders(sess):
    """The commander's quest ends with the battle."""
    from . import quests as QM
    sess.pk_resist = 0; active = QM.qstate(sess.ch)["active"]
    for i in COMMANDERS:
        if active.pop(str(i), None) is not None: sess.send(0x50f0005, struct.pack("<H", i) + bytes(14))


class Fighter:
    def __init__(self, sess, team):
        self.sess, self.team, self.id, self.name = sess, team, sess.ch["id"], sess.ch["name"]
        self.points = [0, 0, 0]                                   # battle, mission, bonus
        self.here, self.shown, self.killed = True, False, {}      # on the field; the client has the battle display; victim id -> time
        self.look()

    def look(self):
        if self.sess.ch: self.level, self.cls = self.sess.ch["level"], self.sess.ch["cls"]

    def record(self):
        n = self.name.encode("latin-1", "replace")[:24]; self.look()
        return struct.pack("<BIB", self.team, self.id, len(n)) + n + struct.pack("<HB4I", self.level, self.cls, *self.points, sum(self.points))


class Battle:
    colosseum = False                                             # sess.arena is a Battle or a colosseum.Match

    def __init__(self, square, number, rank):
        self.sq, self.world, self.number, self.rank = square, square.world, number, rank
        self.id, self.goal = number << 16 | random.randrange(1, 0xffff), RANKS[rank][2]
        self.state, self.people, self.asked, self.fighters = WAITING, [], {}, {}                     # sessions in the waiting room; id -> time to answer
        self.score, self.map, self.end_at, self.over_at, self.forced = {MISERIA: 0, RICCHEZ: 0}, 0, 0, 0, False
        self.guards, self.hit, self.stone = {}, {}, None          # monster id -> (team, camp); monster id -> ids that hit it; (fighter, end)
        self.blocked, self.alone_since, self.empty_since = {MISERIA: 0, RICCHEZ: 0}, 0, 0

    # ---- people ----
    def team(self, sess):
        f = self.fighters.get(sess.ch["id"]) if sess.ch else None
        return f.team if f and f.here else 0

    def on_field(self, team=0):
        return [f for f in self.fighters.values() if f.here and team in (0, f.team)]

    def count(self):
        return len(self.people) + len([i for i in self.asked if i not in self.fighters]) + len(self.on_field())

    def tell(self, msg, payload, team=0, but=None):
        for f in self.on_field(team):
            if f.shown and f is not but: f.sess.send(msg, payload)

    def row(self):
        return struct.pack("<IHBBHHHBB", self.id, self.count(), 0, 0, self.sq.least, 0, MOST, self.state, 0)

    # ---- course ----
    def begin(self, now):
        self.map = self.sq.new_map(); self.state, self.end_at = RUNNING, now + FIGHT + ENTRY
        from .world import Monster
        mp = self.world.map(self.map); hp = int(RANKS[self.rank][3] * max(GUARD_LEAST, min(1, len(self.people) / MOST)))
        for team, camps in CAMPS.items():
            for k, c in enumerate(camps):
                if GUARD_KIND[team] not in data().monsters: continue
                m = Monster(self.world.new_oid(), GUARD_KIND[team], self.map, c[0], c[1], 10 ** 9)
                m.st = dict(m.st, hp=hp, exp=0, aggressive=False); m.hp, m.team = m.st["hp"], team
                mp.monsters[m.oid] = m; self.guards[m.oid] = (team, k)
        log.info("battle %d (rank %d) begins on map %d with %d people", self.number, self.rank, self.map, len(self.people))
        for s in self.people: self.ask(s, now, False)
        self.people = []

    def ask(self, sess, now, raid):
        self.asked[sess.ch["id"]] = now + ENTRY + 5
        sess.send(0x20000008, routed(bytes(5) + bytes([RUNNING if raid else 0]) + bytes(2)))

    def enter(self, sess):
        ch = sess.ch; self.asked.pop(ch["id"], None); f = self.fighters.get(ch["id"])
        if f: f.sess, f.here, f.shown = sess, True, False
        else:
            a, b = len(self.on_field(MISERIA)), len(self.on_field(RICCHEZ))
            f = self.fighters[ch["id"]] = Fighter(sess, MISERIA if a < b or a == b and random.random() < 0.5 else RICCHEZ)
        ch["dks_back"] = [ch["map"], int(ch["x"]), int(ch["y"])]
        sess.arena = self; sess.warp(self.map, *self.spot(BASE[f.team]))
        log.info("%s enters battle %d for team %d", ch["name"], self.number, f.team)

    @staticmethod
    def spot(at, r=3.0):
        a, d = random.uniform(0, 2 * math.pi), random.uniform(0, r)
        return at[0] + math.cos(a) * d, at[1] + math.sin(a) * d

    def show(self, f, now):
        """The map is on the screen: battle display, everybody's record, scores, the stone."""
        s, first = f.sess, not getattr(f, "met", False); f.shown = f.met = True
        left = int(max(0, (self.over_at if self.state == ENDED else self.end_at) - now) * 1000)
        s.send(0x20000013, routed(struct.pack("<BBHIIIH7Bx", 0, f.team, 0, f.id, left, (FIGHT + ENTRY) * 1000, self.goal, *GRADES)))
        rows = [g.record() for g in self.fighters.values() if g.here]
        for i in range(0, len(rows), 10): s.send(0x53c0011, people(rows[i:i + 10]))
        s.send(0x53c0012, self.total())
        if self.stone: s.send(0x53c001e, struct.pack("<IIII", 0, HOLD * 1000, int(max(0, self.stone[1] - now) * 1000), self.stone[0].id))
        if self.state == ENDED: s.send(0x53c001c, struct.pack("<I", self.winner) + bytes(12)); s.send(0x53c001b, struct.pack("<I", 2) + bytes(12))
        if first: self.tell(0x53c0016, struct.pack("<IBxxxI", 0, f.team, f.id) + f.name.encode("latin-1", "replace")[:24].ljust(28, b"\0"), but=f)
        self.tell(0x53c0011, people([f.record()]), but=f)

    def total(self):
        return struct.pack("<5I", 0, self.score[MISERIA], self.score[RICCHEZ], 0, 0) + bytes(12)

    def award(self, f, kind, percent):
        n = max(1, self.goal * percent // 100); f.points[kind] += n; self.score[f.team] += n

    def publish(self, fs):
        fs = list(fs)
        for i in range(0, len(fs), 10): self.tell(0x53c0011, people([f.record() for f in fs[i:i + 10]]))
        self.tell(0x53c0012, self.total())

    def killed(self, sess, victim):
        """True when the kill counts."""
        f, v, now = self.fighters.get(sess.ch["id"]), self.fighters.get(victim.ch["id"]), time.monotonic()
        if self.stone and self.stone[0] is v: self.stone_lost(now)
        if not f or not v or self.state != RUNNING or now - f.killed.get(v.id, -1e9) < AGAIN: return False
        f.killed[v.id] = now; self.award(f, 0, KILL); self.publish([f]); count_enemy(sess); return True

    def guard_hit(self, m, sess):
        self.hit.setdefault(m.oid, set()).add(sess.ch["id"])

    def guard_down(self, m):
        (team, camp), hit = self.guards.pop(m.oid, (0, 0)), self.hit.pop(m.oid, ()); fs = [f for f in self.on_field() if f.id in hit]
        for f in fs: self.award(f, 1, GUARD)
        self.publish(fs); who = "Miseria" if team == MISERIA else "Ricchez"
        for f in self.on_field(): f.sess.sys_msg("The Guard Stone in the %s has been destroyed." % ("%s Fort" % who if camp == 0 else "%s %s Camp" % (("1st", "2nd")[camp - 1], who)))

    # ---- the Solar Protection Stone ----
    def stone_ask(self, sess):
        f, now = self.fighters.get(sess.ch["id"]), time.monotonic(); why = 0
        if not f or not f.here or self.state != RUNNING or sess.dead: why = 4
        elif self.stone: why = 1
        elif now < self.blocked[f.team]: why = 2
        elif f.points[0] + f.points[1] < self.goal: why = 5
        if why: return sess.send(0x53c001e, struct.pack("<4I", why, 0, 0, 0))
        self.stone = (f, now + HOLD); self.tell(0x53c001e, struct.pack("<4I", 0, HOLD * 1000, HOLD * 1000, f.id))

    def stone_lost(self, now):
        f, self.stone = self.stone[0], None; self.blocked[f.team] = now + PAUSE
        self.tell(0x53c001f, struct.pack("<B3xI8x", 1, f.id))
        if f.here: f.sess.send(0x53c001e, struct.pack("<4I", 3, 0, 0, 0))

    def stone_taken(self, now):
        f, self.stone = self.stone[0], None; self.blocked = dict.fromkeys(self.blocked, now + PAUSE); fs = self.on_field(f.team)
        self.award(f, 1, TAKE)
        for g in fs:
            self.award(g, 2, TAKE_ALL)
            if not g.sess.dead: g.sess.add_status(POWER, POWER_S * 1000)
        self.tell(0x53c001f, struct.pack("<B3xI8x", 0, f.id)); self.publish(fs)
        log.info("battle %d: %s takes the stone for team %d", self.number, f.name, f.team)

    # ---- time ----
    def tick(self, now):
        for i in [i for i, t in self.asked.items() if now > t]: del self.asked[i]
        if self.state == WAITING:
            online = self.world.players; self.people, before = [s for s in self.people if s.ch and online.get(s.ch["id"]) is s], len(self.people)
            if len(self.people) != before: self.people_changed()
            if not self.people: return self.sq.close(self)
            if len(self.people) >= self.sq.least or self.forced: self.begin(now)
            return
        for f in self.on_field():
            if not f.sess.ch: f.here = False
            elif not f.shown and now >= f.sess.hold_until: self.show(f, now)
        if self.state == ENDED:
            if now >= self.over_at or not self.on_field():
                for f in self.on_field(): self.out(f, home=True)
                self.sq.close(self)
            return
        if self.stone:
            f, end = self.stone
            if not f.here or f.sess.dead or f.sess.dist(255.99, 255.9) > REACH + 2: self.stone_lost(now)
            elif now >= end: self.stone_taken(now)
        a, b = len(self.on_field(MISERIA)), len(self.on_field(RICCHEZ))
        self.empty_since = 0 if a or b or self.asked else self.empty_since or now
        self.alone_since = 0 if a and b or self.asked or self.forced else self.alone_since or now
        if self.empty_since and now - self.empty_since > ENTRY: return self.sq.close(self)
        if now >= self.end_at or self.alone_since and (a or b) and now - self.alone_since > ALONE: self.finish(now, RICCHEZ if not a else MISERIA if not b else 0)

    def finish(self, now, winner=0):
        a, b = self.score[MISERIA], self.score[RICCHEZ]
        self.winner = winner or (MISERIA if a > b else RICCHEZ if b > a else 0); self.state, self.over_at, self.stone = ENDED, now + OVER, None
        log.info("battle %d over: %d : %d, winner %d", self.number, a, b, self.winner)
        for f in self.on_field():
            s = f.sess; how = "draw" if not self.winner else "win" if f.team == self.winner else "lose"
            r = s.ch.setdefault("dks", {}); r[how] = r.get(how, 0) + 1
            if s.dead: s.ch["hp"] = 0
            SP.earn(s, supply(how, sum(f.points), self.goal))
        self.tell(0x53c001c, struct.pack("<I", self.winner) + bytes(12)); self.tell(0x53c001b, struct.pack("<I", 2) + bytes(12))

    def out(self, f, home):
        """f is off the battlefield; home = and goes back where it came from."""
        s = f.sess; f.here = f.shown = False
        if self.stone and self.stone[0] is f: self.stone_lost(time.monotonic())
        self.tell(0x53c0016, struct.pack("<IBxxxI", 1, f.team, f.id) + bytes(28))
        if not s.ch: return
        end_orders(s); s.arena = None; s.send(0x53c0017, bytes(16)); s.remove_status(POWER); back = s.ch.pop("dks_back", None)
        if home:
            if s.dead:
                s.dead = False; s.ch["hp"], s.ch["mp"] = s.max_hp(), s.max_mp(); s.warp(*(back or s.town()))
                s.send_revive(1); s.pending_revive = True
            else: s.warp(*(back or s.town()))

    def people_changed(self):
        for s in self.people: s.send(0x20000015, routed(struct.pack("<HH", len(self.people), MOST) + bytes(12)))


def supply(how, points, goal):
    """Purchase Points for a battle: the own score, all of it for a victory; at least a fifth of the personal goal."""
    return max(points, goal // 5) * {"win": 100, "draw": 75, "lose": 50}[how] // 100


def routed(rest):
    """Payload of family 0x2000....: 0x20 bytes of routing (the first is the round), then the fields."""
    return bytes([1]) + bytes(31) + rest


def people(rows):
    return struct.pack("<IB", 0, len(rows)) + b"".join(rows)


class Square:
    """world.square: lobbies and battles."""
    def __init__(self, world):
        self.world, self.battles, self._next = world, {}, 0.0
        self.least = max(1, int(world.cfg.get("dksquare_min_players", LEAST)))

    def new_map(self):
        m = INSTANCE
        while m in data().maps: m += 1
        data().maps[m] = dict(data().maps[FIELD], mon=None, dungeon=0)
        return m

    def close(self, b):
        self.battles.pop(b.number, None)
        for s in b.people: s.send(0x20000014, bytes(0x30))
        for f in b.on_field(): b.out(f, home=True)
        if b.map: self.world.maps.pop(b.map, None); data().maps.pop(b.map, None)
        log.info("battle %d closed", b.number)

    def tick(self, now):
        if now < self._next: return
        self._next = now + 0.5
        for b in list(self.battles.values()):
            try: b.tick(now)
            except Exception: log.exception("battle %d", b.number); self.close(b)

    def waiting(self, sess):
        return next((b for b in self.battles.values() if sess in b.people), None)

    def by_id(self, i):
        b = self.battles.get(i >> 16); return b if b and b.id == i else None

    def welcome(self, sess):
        """World entry: the client may still show a battle from before."""
        sess.send(0x20000014, bytes(0x30)); sess.send(0x53c0017, bytes(16)); self.penalty(sess); end_orders(sess)

    def penalty(self, sess):
        left = sess.ch.get("dks_awol", 0) - time.time()
        if left <= 0: sess.ch.pop("dks_awol", None); return 0
        if PENALTY not in sess.statuses: sess.add_status(PENALTY, int(left * 1000))
        return left

    def open(self, sess):
        ch = sess.ch; rank = rank_of(ch["level"])
        if not rank: return sess.send(0x53c0003, bytes([2]) + bytes(31))
        lo, hi = RANKS[rank][:2]
        sess.send(0x53c0003, struct.pack("<BB10H", 0, rank, lo, hi, TEXT_TITLE, TEXT_MAIN, *TEXT_SUB, FIGHT // 60, self.least, MOST) + bytes(10))

    def list(self, sess):
        r = rank_of(sess.ch["level"]); rows = [b.row() for _, b in sorted(self.battles.items()) if b.rank == r and b.state != ENDED]
        sess.send(0x2000000d, routed(struct.pack("<B3xI", 0, len(rows)) + bytes(8)))
        for i in range(0, len(rows), 20): sess.send(0x2000000e, struct.pack("<B3x", len(rows[i:i + 20])) + b"".join(rows[i:i + 20]) + bytes(12))
        sess.send(0x2000000f, bytes(0x20))

    def _in(self, sess, msg, b):
        sess.send(msg, routed(struct.pack("<BBHIHH", 0, 0, 0, b.id, MOST, b.count()) + bytes(4)))

    def create(self, sess):
        no = lambda why: sess.send(0x20000004, routed(bytes([why]) + bytes(15)))
        if self.penalty(sess): return no(3)
        if self.waiting(sess) or getattr(sess, "arena", None) or sess.server.colosseum.ticket(sess) or not rank_of(sess.ch["level"]): return no(1)
        n = next((i for i in range(1, MAX_ROOMS + 1) if i not in self.battles), 0)
        if not n: return no(2)
        b = self.battles[n] = Battle(self, n, rank_of(sess.ch["level"])); b.people.append(sess); self._in(sess, 0x20000004, b)

    def join(self, sess, i):
        no = lambda why: sess.send(0x20000005, routed(bytes([why]) + bytes(15)))
        b = self.by_id(i)
        if not b: return no(4)
        if self.penalty(sess): return no(5)
        if b.state == ENDED: return no(3)
        if self.waiting(sess) or getattr(sess, "arena", None) or sess.server.colosseum.ticket(sess) or b.rank != rank_of(sess.ch["level"]): return no(1)
        if b.count() >= MOST: return no(2)
        if b.state == WAITING: b.people.append(sess); self._in(sess, 0x20000005, b); b.people_changed()
        else: self._in(sess, 0x20000005, b); b.ask(sess, time.monotonic(), True)

    def leave(self, sess):
        b = self.waiting(sess)
        if b: b.people.remove(sess); b.people_changed()
        sess.send(0x20000006, routed(bytes(16)))

    def answer(self, sess, i, no):
        b, ch = self.by_id(i), sess.ch
        reply = lambda why: sess.send(0x2000000b, routed(struct.pack("<BBB", why, 0, 1) + bytes(13)))
        if not b or ch["id"] not in b.asked: return None if no else reply(1)
        if no: del b.asked[ch["id"]]; return
        busy = getattr(sess, "trade", None) or (ch.get("market") or {}).get("open") or getattr(sess, "riding", False)
        if sess.dead or busy or getattr(sess, "arena", None) or b.state != RUNNING: del b.asked[ch["id"]]; return reply(6)
        reply(0); b.enter(sess)

    def detach(self, sess):
        """The player's own wish to leave: "Leave Now", the NPC."""
        b = getattr(sess, "arena", None); f = b and not b.colosseum and b.fighters.get(sess.ch["id"])
        if not f: return sess.send(0x53c0017, bytes(16))
        if b.state == RUNNING and (sess.dead or time.monotonic() - sess.last_combat < 10): return sess.send(0x53c0021, bytes([1]) + bytes(15))
        self.went(sess); b.out(f, home=True)

    def went(self, sess):
        """Someone turns his back on a running battle."""
        if sess.arena.state == RUNNING and not sess.arena.forced: sess.ch["dks_awol"] = time.time() + PENALTY_S; self.penalty(sess)

    def moved(self, sess, map_id):
        """Any warp: scroll, teleporter, GM."""
        b = getattr(sess, "arena", None)
        if not b or not sess.ch: return
        if b.colosseum: return b.moved(sess, map_id)
        f = b.fighters.get(sess.ch["id"])
        if map_id == b.map: f.shown = False
        else: self.went(sess); b.out(f, home=False)

    def gone(self, sess):
        """Connection closed: the place in the battle stays free for him, the character is saved where it came from."""
        b = self.waiting(sess)
        if b: b.people.remove(sess); b.people_changed()
        b = getattr(sess, "arena", None)
        if b and sess.ch and b.colosseum: return b.gone(sess)
        if b and sess.ch:
            f = b.fighters[sess.ch["id"]]; f.here = f.shown = False
            if b.stone and b.stone[0] is f: b.stone_lost(time.monotonic())
            b.tell(0x53c0016, struct.pack("<IBxxxI", 1, f.team, f.id) + bytes(28)); sess.arena = None
            if sess.dead: sess.ch["hp"], sess.ch["mp"] = sess.max_hp(), sess.max_mp()
            bring_home(sess.ch)

    def revive_point(self, sess):
        b = sess.arena; return (b.map,) + b.spot(BASE[b.fighters[sess.ch["id"]].team])

    # ---- warp stones ----
    def warp_stone(self, sess, npc):
        b = getattr(sess, "arena", None); team, camp = WARP_STONES[npc["idx"]]
        if not b or b.colosseum: return sess.release_dialog()
        sess.send(0x5260002, struct.pack("<IHH", npc["oid"], FIELD, CAMPS[team][camp][4] if team == b.team(sess) else NO_FOE))

    def warp_choice(self, sess, npc_oid, menu):
        b = sess.arena; sess.send(0x5260011, bytes(16)); n = self.world.map(b.map).npcs.get(npc_oid)
        team, camp = WARP_STONES.get(n["idx"], (0, 0)) if n else (0, 0)
        if not team or team != b.team(sess) or sess.dead or sess.dist(n["x"], n["y"]) > 12 or menu % 1000 not in (1, 2): return
        to = [k for k in range(3) if k != camp][menu % 1000 - 1]
        if to and (team, to) not in b.guards.values(): return sess.send(0x5260002, struct.pack("<IHH", npc_oid, FIELD, NO_WAY))
        sess.warp(b.map, *CAMPS[team][to][3])


class SquareMixin:
    MOD_HANDLERS = {0x2000000c: "on_dks_list", 0x20000000: "on_dks_create", 0x20000001: "on_dks_join", 0x20000002: "on_dks_leave",
                    0x2000000a: "on_dks_answer", 0x53c0020: "on_dks_detach", 0x53c001d: "on_dks_scene", 0x53c0022: "on_dks_scene"}
    arena = None

    def town(self):
        return self.ch.get("rmap", 0), self.ch.get("rx", 232), self.ch.get("ry", 158)

    def may_hit_guard(self, m):
        """a guard stone of the other army; remembers who helped to break it"""
        b = self.arena
        if b and b.colosseum: return b.may_hit(self, m)
        if not b or b.state != RUNNING or m.oid not in b.guards or b.team(self) in (0, m.team): return False
        b.guard_hit(m, self); return True

    def open_square_job(self, npc, jt):
        sq = self.server.square
        if jt == JOB_WARP: return sq.warp_stone(self, npc)
        self.release_dialog()
        if jt == JOB_ENTER: sq.detach(self) if self.arena else sq.open(self)
        elif jt == JOB_LEAVE: sq.detach(self)
        elif self.arena and not self.arena.colosseum: self.arena.stone_ask(self)
        else: self.send(0x53c001e, struct.pack("<4I", 4, 0, 0, 0))

    async def on_dks_list(self, p, f8):
        if self.ch: self.server.square.list(self)

    async def on_dks_create(self, p, f8):
        if self.ch: self.server.square.create(self)

    async def on_dks_join(self, p, f8):
        if self.ch and len(p) >= 0x24: self.server.square.join(self, struct.unpack_from("<I", p, 0x20)[0])

    async def on_dks_leave(self, p, f8):
        if self.ch: self.server.square.leave(self)

    async def on_dks_answer(self, p, f8):
        if self.ch and len(p) >= 0x29: self.server.square.answer(self, struct.unpack_from("<I", p, 0x24)[0], p[0x28])

    async def on_dks_detach(self, p, f8):
        if self.ch: self.server.square.detach(self)

    async def on_dks_scene(self, p, f8):
        """the battlefield is on the screen / wants a record: everything was sent already"""


def command(sess, a):
    """!dks [start | end | score n | stone]: the lobby or battle one is in."""
    sq = sess.server.square; b = (None if getattr(sess.arena, "colosseum", False) else sess.arena) or sq.waiting(sess); what = a[0] if a else ""
    if not b: return "DK Square: %s" % (", ".join("#%d rank %d %s %d people" % (x.number, x.rank, {1: "waiting", 5: "fighting", 6: "over"}[x.state], x.count()) for x in sq.battles.values()) or "no lobbies")
    f = b.fighters.get(sess.ch["id"])
    if what == "start" and b.state == WAITING: b.forced = True; return "The battle begins."
    if what == "end" and b.state == RUNNING: b.finish(time.monotonic()); return "The battle is over."
    if what == "score" and f and len(a) > 1: f.points[0] += int(a[1]); b.score[f.team] += int(a[1]); b.publish([f]); return "done"
    if what == "stone" and b.stone: b.stone = (b.stone[0], time.monotonic()); return "done"
    return "#%d %s, %d : %d, people %s" % (b.number, {1: "waiting", 5: "fighting", 6: "over"}[b.state], b.score[1], b.score[2], [(x.name, x.team, x.points, x.here) for x in b.fighters.values()])
