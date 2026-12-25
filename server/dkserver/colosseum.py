"""A11's Colosseum: Battle Royale, Party PvP and the guild match.  Lobby = map 162, halls = maps 163, 164, 165.

NPC jobs: 81 Battle Royale, 82 Party PvP, 88 guild match, 89 best fighters.  Data and windows: tools/port_events.py.

From A11's files: level classes (grade.csv), 8 people and 16 cages, 52 s in them, rounds of 150 s, the last is the 4th; two sides of 2 or of
3 to 5, 60 s behind the gates, 10 minutes; coins and points (reward_br.csv, reward.csv), what a Crystal of the Dead gives (buff_table.csv).
Battle Royale: everybody is sentenced to death when a round begins, a kill lifts the sentence, who still has it at the end of the round
falls.  A fallen fighter leaves a Crystal of the Dead that blesses the one who breaks it.
Not in A11's client, so chosen here: the guild match (there a tournament of 16 with bets; here the first two guilds that bring enough
people fight it out), bots that fill up a match somebody waits for, and that a cage opens early when everybody has come.

Client side: a11ui/colosseum.cpp shows what this module says and knows no rules.
  S->C 0x50f0037  changes of windows, one after the other, up to a 0 byte.  name, file: u8 length + text
       1 open {slot, file}   2 close {slot, 255 = all}   3 show {slot, name, u8 on}   4 text {slot, name, u32 colour, u16 length, text}
       5 picture {slot, name, u8 group (0 colosseum, 1 digits), u16 index}   6 bar {slot, name, u8 percent}
       7 clock {slot, name, u32 ms left, u8 length, text with %d, "" = m:ss as pictures name0..4}   8 number {slot, name, u8 places, u32}
       9 sides {u8 0, u8 fight, u8 n, n x (u32 id, u8 1 me / 2 mine / 3 foe)}: names, clicks and skills follow it; n = 0: no match
  C->S 0x50f0038  {u8 slot, u8 length, name of the button}

Every match has its own copy of its hall (instances.Floor), like a dungeon."""
import logging, random, struct, time

from .gamedata import data
from . import instances as IN, items as I, square as SQ

log = logging.getLogger("colosseum")

ROYALE, PARTY, GUILD = "royale", "party", "guild"
JOBS = {81: ROYALE, 82: PARTY, 88: GUILD}
JOB_BEST = 89
MAPS = {ROYALE: 163, PARTY: 164, GUILD: 165}
NAMES = {ROYALE: "Battle Royale", PARTY: "Party PvP", GUILD: "Guild Match"}
CLASSES = ((76, 99), (100, 114), (115, 130), (131, 144), (145, 159), (160, 170), (171, 255))
ASK, SOON = 30, 10                                                # s to answer; s until the start once everybody is there
GATHER = {ROYALE: 52, PARTY: 60, GUILD: 60}
ROUND, ROUNDS, PAUSE = 150, 4, 5
READY, FIGHT, END, LEAVE = 6, 600, 10, 120
MOST, SIDE, LARGE = 8, 7, 5                                       # people of a Battle Royale, of a guild's side, of a party's
SPOTS = {ROYALE: ((243, 227), (267, 227), (255, 240), (227, 243), (283, 243), (247, 248), (263, 248), (239, 256), (271, 256), (247, 263), (263, 263), (227, 268),
                  (283, 268), (255, 271), (243, 284), (267, 284)),
         PARTY: (((255, 214), (255, 215), (255, 213), (254, 214), (256, 214)), ((255, 297), (255, 296), (255, 298), (254, 297), (256, 298))),
         GUILD: (((250, 338), (248, 342), (252, 342), (250, 340), (248, 344), (252, 344), (250, 346)), ((250, 181), (250, 175), (248, 178), (252, 178), (248, 179), (252, 179), (250, 182)))}
CAGES, BARS = range(101, 165), range(165, 209)                    # placed objects of map 163: four bars around every spot; walls inside from the first round on
GATES = {PARTY: (101, 102), GUILD: (101, 102)}
SENTENCE, BLESSINGS, BLESSED_S, CRYSTAL = 7100, ((7101, 100), (7102, 75), (7103, 50), (7104, 25)), 450, 2826
B_COIN, P_COIN = 6804, 6805
# class of level: (coins, points) for going down in round 1, 2, 3, 4 and for the champion; points per kill, per blessing
ROYALE_PAY = {1: ((8, 21, 29, 60, 170), (3, 8, 15, 27, 45), 3, 2), 2: ((8, 22, 30, 65, 180), (4, 10, 19, 35, 60), 4, 3), 3: ((9, 24, 33, 75, 190), (5, 13, 25, 45, 75), 4, 3),
              4: ((10, 26, 35, 85, 200), (6, 15, 30, 55, 90), 4, 3), 5: ((11, 28, 38, 100, 210), (7, 17, 35, 65, 105), 5, 4), 6: ((11, 30, 40, 120, 230), (8, 21, 42, 77, 122), 5, 4),
              7: ((12, 32, 43, 140, 250), (9, 24, 47, 85, 135), 5, 4)}
# class of level: coins (won, lost, drawn) of a match of two, of up to five; points for the same; points per kill, extra for a victory
PARTY_PAY = {1: ((39, 3, 21), (81, 7, 44), (25, 4, 15), 1, 1), 2: ((41, 4, 23), (86, 7, 47), (35, 5, 18), 1, 1), 3: ((44, 4, 24), (93, 8, 51), (40, 7, 21), 2, 2),
             4: ((47, 4, 26), (101, 9, 55), (45, 9, 24), 2, 2), 5: ((51, 5, 28), (108, 9, 59), (55, 10, 27), 2, 2), 6: ((54, 5, 30), (116, 10, 63), (60, 12, 30), 2, 2),
             7: ((59, 5, 32), (125, 11, 68), (65, 14, 33), 3, 3)}
DEFAULTS = {"open": True, "bots": True, "wait_s": 60, "royale_least": 2, "guild_least": 3}      # config.json "colosseum"
# texts <cate> 164: get ready, fight, won, lost, drawn; <cate> 163: fight, the rounds, sentence lifted, sentenced
READY_, OPEN_, WON_, LOST_, DRAWN_ = 100, 200, 300, 400, 500
FIGHT_, ROUND_, LIFTED_, SENTENCED_ = 100, (200, 300, 400, 500), 600, 700
WON, LOST, DRAWN = 0, 1, 2
ASKED, HERE, DOWN, LEFT, GONE = range(5)                          # asked to come; fights; beaten; beaten and gone home; ran away or never came
WAIT_, ENTRY_, DOWN_, CLOCK_, LIST_, RESULT_, SIDES_, SCORE_, BEST_, SETUP_, ASKED_ = range(11)                    # the last two: partypvp.py
FILES = {WAIT_: "ui_wait", ENTRY_: "ui_entry", DOWN_: "ui_down", CLOCK_: "ui_clock", LIST_: "ui_list", RESULT_: "ui_result", SIDES_: "ui_sides", SCORE_: "ui_score", BEST_: "ui_best", SETUP_: "ui_setup", ASKED_: "ui_entry"}
WHITE, GOLD, GREY = 0xffffffff, 0xffffca40, 0xff808080
LOOKS = (0, 1, 2, 3, 4, 5, 6, 0, 0, 2, 3, 1, 5)                   # A11 has pictures of seven classes; the later ones show the one they descend from


def class_of(level):
    return next((k for k, (lo, hi) in enumerate(CLASSES, 1) if lo <= level <= hi), 0)


def look(cls):
    return LOOKS[cls] if cls < len(LOOKS) else 0


class Screen:
    """Changes of a client's windows, sent together."""
    def __init__(self): self.parts = []

    def _add(self, op, slot, fmt="", *a): self.parts.append(struct.pack("<BB" + fmt, op, slot, *a)); return self

    @staticmethod
    def _s(t): b = str(t).encode("latin-1", "replace")[:250]; return bytes([len(b)]) + b

    def open(self, slot): self._add(1, slot); self.parts[-1] += self._s("UI/Game2/Colosseum/%s.txt" % FILES[slot]); return self
    def close(self, *slots):
        for s in slots or (255,): self._add(2, s)
        return self
    def _named(self, op, slot, name, fmt, *a): self.parts.append(struct.pack("<BB", op, slot) + self._s(name) + struct.pack("<" + fmt, *a)); return self
    def show(self, slot, name, on=True): return self._named(3, slot, name, "B", bool(on))
    def text(self, slot, name, t, colour=0):
        b = str(t).replace("\n", "\\").encode("latin-1", "replace")[:500]; self._named(4, slot, name, "IH", colour, len(b)); self.parts[-1] += b; return self
    def picture(self, slot, name, index): return self._named(5, slot, name, "BH", 0, index)
    def bar(self, slot, name, percent): return self._named(6, slot, name, "B", max(0, min(100, int(percent))))
    def clock(self, slot, name, s, t=""): self._named(7, slot, name, "I", int(max(0, s) * 1000)); self.parts[-1] += self._s(t.replace("\n", "\\")); return self
    def number(self, slot, name, places, n): return self._named(8, slot, name, "BI", places, n)
    def sides(self, fight, rows): self.parts.append(struct.pack("<4B", 9, 0, fight, len(rows)) + b"".join(struct.pack("<IB", *r) for r in rows)); return self

    def packets(self):
        """The client's packets end at 1 KB."""
        out = b""
        for p in self.parts:
            if len(out) + len(p) > 900: yield out + b"\0"; out = b""
            out += p
        if out: yield out + b"\0"

    def send(self, sess):
        for p in self.packets(): sess.send(0x50f0037, p)


class Hall(IN.Floor):
    """The copy of a hall: its cages and gates, and packets that wait until a client has loaded it."""
    def __init__(self, world, real, vid):
        self.world, self.real, self.id, self.bricks, self.asking = world, real, vid, {}, None
        data().maps[vid] = dict(data().maps[real], real=real, mon=None); self.map = world.map(vid)

    def bars(self, uids):
        """Walls inside the hall that people can break; bots walk around them."""
        from .bots import nav
        g = nav.walled[self.id] = nav.Walled(nav.grid(self.real))
        for uid in uids:
            if self.brick_create(uid): b = self.bricks[uid]; g.wall(b.x, b.y, True)

    def brick_broken(self, o, killer):
        from .bots import nav
        o.state = IN.ST_DEAD; self.bricks.pop(o.uid, None)
        if self.id in nav.walled: nav.walled[self.id].wall(o.x, o.y, False)

    def close(self):
        from .bots import nav
        self.world.maps.pop(self.id, None); data().maps.pop(self.id, None); nav.walled.pop(self.id, None)


class Fighter:
    def __init__(self, sess, team, now):
        self.sess, self.team, self.id, self.name, self.level, self.cls = sess, team, sess.ch["id"], sess.ch["name"], sess.ch["level"], sess.ch["cls"]
        self.section, self.bot = class_of(self.level), getattr(sess, "is_bot", False); self.answer_at = now + (random.uniform(1, 6) if self.bot else ASK)
        self.state, self.shown, self.kills, self.blessed, self.round, self.diary, self.listed, self.spot = ASKED, False, 0, 0, 0, [], False, None
        self.coins = self.points = 0; self.paid = False; self.seen = None

    @property
    def here(self): return self.state in (HERE, DOWN)


class Match:
    colosseum = True
    winner = 0

    def __init__(self, colo, kind, section, sides, now):
        self.colo, self.world, self.kind, self.section = colo, colo.world, kind, section
        self.hall = Hall(self.world, MAPS[kind], self.world.dungeons.new_id()); self.map = self.hall.id
        self.fighters = {s.ch["id"]: Fighter(s, t, now) for t, side in enumerate(sides, 1) for s in side}
        self.phase, self.until, self.round, self.hit, self.crystals, self.told = "gather", now + GATHER[kind], 0, {}, {}, None
        self.size, self.closed = max(len(s) for s in sides), False
        spots = list(SPOTS[ROYALE]); random.shuffle(spots)
        for t in range(1, len(sides) + 1):
            for k, f in enumerate(self.side(t)): f.spot = spots.pop() if kind == ROYALE else SPOTS[kind][t - 1][k]
        self.gates = CAGES if kind == ROYALE else GATES[kind]
        for uid in self.gates: self.hall.brick_create(uid)
        for f in self.fighters.values(): f.bot or self.ask(f)
        log.info("%s (map %d, class %d) called: %s", NAMES[kind], self.map, section, " | ".join(", ".join(f.name for f in self.side(t)) for t in range(1, len(sides) + 1)))

    # ---- what the rest of the server asks a battle ----
    @property
    def state(self): return SQ.RUNNING if self.phase == "fight" else SQ.ENDED

    def of(self, sess): return self.fighters.get(sess.ch["id"]) if sess.ch else None

    def team(self, sess):
        f = self.of(sess); return f.team if f and f.here else 0

    def may_hit(self, sess, m):
        if self.phase != "fight" or m.oid not in self.crystals or self.of(sess).state != HERE: return False
        self.hit[m.oid] = sess; return True

    def guard_down(self, m):
        """A Crystal of the Dead is broken: its blessings for the one who struck last."""
        by = self.hit.pop(m.oid, None); f = self.of(by) if by else None; self.crystals.pop(m.oid, None)
        if not f or f.state != HERE: return
        got = [s for s, chance in BLESSINGS if random.random() * 100 < chance]; f.blessed += 1; f.diary.append("Crystal: %d blessings" % len(got))
        for s in got: f.sess.add_status(s, BLESSED_S * 1000)

    def killed(self, sess, victim):
        """Always False: no D-Coins for it."""
        f, v = self.of(sess), self.of(victim)
        if self.phase != "fight" or not f or not v or v.state != HERE: return False
        f.kills += 1; f.diary.append("Killed %s" % v.name); v.diary.append("Died: %s" % f.name)
        if self.kind == ROYALE:
            if SENTENCE in sess.statuses: sess.remove_status(SENTENCE); self.notice(LIFTED_, f); self.sentence(f)
            self.crystal(*victim.pos)
        self.beaten(v, "%s has beaten you." % f.name); return False

    # ---- people ----
    def side(self, t): return [f for f in self.fighters.values() if f.team == t]
    def alive(self, t=0): return [f for f in self.fighters.values() if f.state == HERE and t in (0, f.team)]
    def present(self): return [f for f in self.fighters.values() if f.here]

    def push(self, scr, who=None):
        for f in ([who] if who else self.present()):
            if f.here and f.shown and not f.bot:
                for p in scr.packets(): self.hall.tell(f.sess, 0x50f0037, p)

    def notice(self, code, who=None):
        for f in ([who] if who else self.present()):
            if f.here and not f.bot: self.hall.tell(f.sess, 0x5260001, struct.pack("<HH", self.hall.real, code) + bytes(12))

    def ask(self, f):
        n = NAMES[self.kind]
        Screen().close(WAIT_).open(ENTRY_).text(ENTRY_, "lbl_title", n).clock(ENTRY_, "lbl_text", ASK, "%s is available.\nDo you want to join?\n(You will join in %%d sec.)" % n).send(f.sess)

    def answer(self, f, yes):
        if f.state != ASKED: return
        Screen().close(ENTRY_).send(f.sess); why = self.cannot(f) if yes else "You have cancelled joining the %s." % NAMES[self.kind]
        if why: f.state = GONE; f.sess.sys_msg(why); return
        s, ch = f.sess, f.sess.ch; s.get_off(); f.state = HERE
        ch["dks_back"] = [ch["map"], int(ch["x"]), int(ch["y"])]; s.arena = self; s.warp(self.map, *f.spot); log.info("%s enters %s on map %d", f.name, NAMES[self.kind], self.map)

    def cannot(self, f): return self.colo.busy(f.sess)
    def joins(self, f): return True                               # no answer in time: comes

    def show(self, f, now):
        """The hall is on the screen."""
        f.shown = True
        for g in self.present(): g.shown and self.sides(g)
        scr = Screen()
        if self.kind == ROYALE: scr.open(CLOCK_).open(LIST_); self.rows(scr)
        else: scr.open(SIDES_); self.dashboard(scr, True)
        self.push(scr, f); self.clocks(now, f)

    def sides(self, f):
        rows = [(g.id, 1 if g is f else 2 if g.team == f.team else 3) for g in self.present()]
        self.push(Screen().sides(self.phase == "fight" and f.state == HERE, rows), f)

    def all_sides(self):
        for f in self.present(): self.sides(f)

    def beaten(self, f, why):
        f.state, f.round = DOWN, self.round; s = f.sess
        for st in (SENTENCE,) + tuple(b for b, _ in BLESSINGS): s.remove_status(st)
        if self.kind == ROYALE:
            coins, points, kill, bless = ROYALE_PAY[f.section or 1]; k = max(0, min(ROUNDS, self.round) - 1); self.pay(f, B_COIN, coins[k], points[k] + f.kills * kill + f.blessed * bless, False)
        self.push(Screen().open(DOWN_).text(DOWN_, "lbl_title", NAMES[self.kind]).text(DOWN_, "lbl_text", why + "\nYou can watch the others\nor leave the arena.").show(CLOCK_, "pan_death", False), f)
        self.all_sides(); self.refresh()

    def fall(self, f):
        """Dead without an enemy."""
        s = f.sess; s.ch["hp"] = 0; s.die(); self.world.send_kill(self.map, 0, f.id, 0, *s.pos, window=1); self.beaten(f, "Your sentence has been carried out.")

    def pay(self, f, coin, coins, points, won):
        if f.paid or f.state == GONE or not f.sess.ch: return
        f.paid, f.coins, f.points = True, coins, points; self.colo.score(f, self.kind, points, won)
        if f.bot: return
        s, left = f.sess, coins
        while left > 0:
            it = I.new_item(coin, left); left -= max(1, it.get("c") or 1)
            if s.ch and not s.give_item(it, quiet_fail=True): self.colo.mail(s, it)
        s.sys_msg("%s: %d %s and %d points." % (NAMES[self.kind], coins, I.table().get(coin)["name"], points)); s.save()

    def crystal(self, x, y):
        from .world import Monster
        m = Monster(self.world.new_oid(), CRYSTAL, self.map, float(x), float(y), 1e9); m.team = -1; self.hall.map.monsters[m.oid] = m; self.crystals[m.oid] = m

    def sentence(self, f): self.push(Screen().show(CLOCK_, "pan_death", f.state == HERE and SENTENCE in f.sess.statuses), f)

    # ---- windows ----
    def clocks(self, now, who=None):
        scr = Screen()
        if self.phase not in ("end", "result"):
            scr.clock(CLOCK_ if self.kind == ROYALE else SIDES_, "ntm", self.until - now)
            if self.kind == ROYALE: scr.show(CLOCK_, "pan_wait", self.phase != "fight")
        self.push(scr, who)
        for f in ([who] if who else self.present()):
            if self.kind == ROYALE: self.sentence(f)

    def ranking(self): return sorted((f for f in self.fighters.values() if f.state != ASKED), key=lambda f: (f.state == HERE, f.team == self.winner, f.round, f.kills), reverse=True)

    def rows(self, scr, slot=LIST_):
        fs = self.ranking()[:MOST]
        for r in range(MOST):
            f = fs[r] if r < len(fs) else None; scr.show(slot, "rcl%d" % r, f)
            if slot == LIST_: scr.show(slot, "rha%d" % r, f and f.state == HERE).show(slot, "rhd%d" % r, f and f.state != HERE)
            if f: scr.picture(slot, "rcl%d" % r, 41 + look(f.cls))
            if slot == RESULT_: scr.text(slot, "rno%d" % r, r + 1 if f else "")
            for n, v in (("rnm", f and f.name), ("rlv", f and f.level), ("rsv", f and "2Moons"), ("rkl", f and f.kills)): scr.text(slot, n + str(r), "" if f is None else v, WHITE if f and f.state == HERE else GREY)
        return scr

    def dashboard(self, scr, whole=False):
        """Rings of the two sides: who is left, how much life and shield they have."""
        for t, c in ((1, "r"), (2, "b")):
            for i, f in enumerate(self.side(t)):
                s, up = f.sess, f.state == HERE and bool(f.sess.ch)
                now = (f.state, int(s.ch["hp"] * 100 / max(1, s.max_hp())) if up else 0, int(s.shield * 100 / max(1, s.shield_max())) if up and s.shield_max() else 0)
                if now == f.seen and not whole: continue
                if whole or not f.seen or (now[0] != f.seen[0]): scr.show(SIDES_, "d%sc%d" % (c, i)).picture(SIDES_, "d%sc%d" % (c, i), (20 if up or f.state == ASKED else 32) + look(f.cls)).show(SIDES_, "d%sh%d" % (c, i), up).show(SIDES_, "d%ss%d" % (c, i), up)
                if up: scr.bar(SIDES_, "d%sh%d" % (c, i), max(1, now[1])).bar(SIDES_, "d%ss%d" % (c, i), now[2])
                if not whole: f.seen = now
        return scr

    def refresh(self):
        if self.phase in ("end", "result"): return
        scr = Screen(); self.push(self.rows(scr) if self.kind == ROYALE else self.dashboard(scr))

    def result(self):
        for f in self.present():
            scr = Screen().close(DOWN_, CLOCK_, LIST_, SIDES_)
            if self.kind == ROYALE:
                w = next((g for g in self.fighters.values() if g.team == self.winner), None); self.rows(scr.open(RESULT_), RESULT_).show(RESULT_, "pan_wcl", w)
                if w: scr.picture(RESULT_, "pan_wcl", 41 + look(w.cls))
                scr.text(RESULT_, "lbl_wname", w.name if w else "-", GOLD).text(RESULT_, "lbl_wcoin", w.coins if w else 0, GOLD).number(RESULT_, "nco", 3, f.coins).number(RESULT_, "npt", 3, f.points)
                for i, t in enumerate(f.diary[-14:]): scr.text(RESULT_, "log%02d" % i, t)
            else:
                scr.open(SCORE_).picture(SCORE_, "pan_winlose", 3 if not self.winner else 2 if self.winner == f.team else 4)
                for t, c in ((1, "r"), (2, "b")):
                    for r, g in enumerate(sorted(self.side(t), key=lambda g: -g.kills)):
                        col = GOLD if g is f else WHITE if g.state != GONE else GREY; scr.show(SCORE_, "%scl%d" % (c, r)).picture(SCORE_, "%scl%d" % (c, r), 5 + look(g.cls))
                        for n, v in (("nm", g.name), ("sv", "2M"), ("lv", g.level), ("kl", g.kills), ("pp", g.points), ("pc", g.coins)): scr.text(SCORE_, "%s%s%d" % (c, n, r), v, col)
            self.push(scr, f)

    def click(self, f, slot, name):
        if name == "btn_leave": return self.leave(f)
        if slot == DOWN_: self.push(Screen().close(DOWN_), f)
        elif slot == LIST_:
            f.listed = name == "btn_list" and not f.listed; self.push(Screen().show(LIST_, "pan_main", f.listed).show(LIST_, "btn_leave", f.state == DOWN), f)

    # ---- course ----
    def tick(self, now):
        for f in list(self.fighters.values()):
            if f.state == ASKED and now >= f.answer_at: self.answer(f, bool(f.sess.ch) and self.world.players.get(f.id) is f.sess and self.joins(f))
            if f.here and now >= f.sess.hold_until:
                if not f.shown: self.show(f, now)
                self.hall.flush(f.sess)
        getattr(self, "on_" + self.phase)(now)
        if self.kind != ROYALE and not self.closed: self.refresh()

    def go(self, phase, now, s):
        self.phase, self.until = phase, now + s; self.all_sides(); self.clocks(now)

    def on_gather(self, now):
        if not any(f.state == ASKED for f in self.fighters.values()) and all(f.shown for f in self.present()) and self.until - now > SOON:
            self.until = now + SOON; self.clocks(now)
        if not any(f.state == ASKED for f in self.fighters.values()) and not self.present(): return self.end()
        if self.kind == ROYALE:
            if now >= self.until - 3 and not self.told: self.told = 1; self.notice(ROUND_[0])
            if now >= self.until: self.start_round(now) if len(self.alive()) > 1 else self.call_off()
        elif now >= self.until:
            a, b = len(self.alive(1)), len(self.alive(2))
            if a and b: self.notice(READY_); self.go("ready", now, READY)
            else: self.over(now, 0)

    def call_off(self):
        for f in self.present(): f.sess.sys_msg("Too few people came: the match is off.")
        self.end()

    # Battle Royale
    def start_round(self, now):
        self.round += 1
        for uid in self.gates: self.hall.brick_destroy(uid)
        if self.round == 1: self.hall.bars(BARS)
        for f in self.alive(): self.fresh(f); f.sess.add_status(SENTENCE, (ROUND + 5) * 1000); self.notice(SENTENCED_, f)
        self.go("fight", now, ROUND); self.notice(FIGHT_); self.refresh()

    @staticmethod
    def fresh(f): s = f.sess; s.ch["hp"], s.ch["mp"], s.shield = s.max_hp(), s.max_mp(), s.shield_max(); s.send_points()

    def on_fight(self, now):
        if self.kind != ROYALE:
            a, b = len(self.alive(1)), len(self.alive(2))
            if not a or not b or now >= self.until: self.over(now, 1 if a > b else 2 if b > a else 0)
            return
        up = self.alive(); doomed = [f for f in up if SENTENCE in f.sess.statuses]
        if len(up) > 1 and doomed and now < self.until: return
        if len(up) > 1:
            for f in doomed: self.fall(f)
            up = self.alive()
        if len(up) <= 1 or self.round >= ROUNDS: return self.crown(now, max(up, key=lambda f: (f.kills, f.sess.ch["hp"]), default=None))
        for uid in self.gates: self.hall.brick_create(uid)
        for m in list(self.crystals.values()): self.hall.drop_out(m)
        self.crystals.clear(); self.hit.clear(); self.told = None; self.go("pause", now, PAUSE)
        for f in up: self.fresh(f); f.sess.warp(self.map, *f.spot)

    def on_pause(self, now):
        if now >= self.until - 3 and not self.told: self.told = 1; self.notice(ROUND_[self.round])
        if now >= self.until: self.start_round(now) if len(self.alive()) > 1 else self.crown(now, next(iter(self.alive()), None))

    def crown(self, now, f):
        self.winner = f.team if f else 0; coins, points, kill, bless = ROYALE_PAY[f.section or 1] if f else (0, 0, 0, 0)
        for g in self.alive():
            g.round = self.round; k = 4 if g is f else min(self.round, ROUNDS) - 1; c, p, kill, bless = ROYALE_PAY[g.section or 1]
            g.sess.remove_status(SENTENCE); self.pay(g, B_COIN, c[k], p[k] + g.kills * kill + g.blessed * bless, g is f)
        if f: self.colo.tell_all("%s is the champion of the Battle Royale!" % f.name)
        log.info("Battle Royale on map %d: champion %s", self.map, f and f.name); self.go("end", now, END // 2)

    # two sides
    def on_ready(self, now):
        if now < self.until: return
        for uid in self.gates: self.hall.brick_destroy(uid)       # these gates have no movement for opening, only one for breaking down
        for f in self.alive(): self.fresh(f)
        self.go("fight", now, FIGHT); self.notice(OPEN_)

    def over(self, now, winner):
        self.winner = winner; small = self.size <= 2 and self.kind == PARTY
        for f in self.fighters.values():
            if f.state in (GONE, ASKED) or not f.sess.ch: continue
            how = DRAWN if not winner else WON if f.team == winner else LOST; two, five, points, kill, win = PARTY_PAY[f.section or 1]
            self.pay(f, P_COIN, (two if small else five)[how], points[how] + f.kills * kill + (win if how == WON else 0), how == WON)
            if f.here: self.notice((WON_, LOST_, DRAWN_)[how], f) if self.kind == PARTY else self.colo.banner(f.sess, (WON_, LOST_, DRAWN_)[how])
        log.info("%s on map %d: side %d wins (%d : %d left)", NAMES[self.kind], self.map, winner, len(self.alive(1)), len(self.alive(2))); self.go("end", now, END)

    def on_end(self, now):
        if now >= self.until: self.phase, self.until = "result", now + LEAVE; self.result(); [self.leave(f) for f in self.present() if f.bot]

    def on_result(self, now):
        if now >= self.until or not self.present(): self.end()

    # ---- the way out ----
    def leave(self, f, home=True):
        """f goes home; from a running match only the beaten can without losing what is theirs."""
        if not f.here: return
        s, f.state = f.sess, LEFT if f.state == DOWN or self.phase in ("end", "result") else GONE; f.round = f.round or self.round
        f.shown = False; s.arena = None
        if s.ch:
            for st in (SENTENCE,) + tuple(b for b, _ in BLESSINGS): s.remove_status(st)
            Screen().close().sides(False, []).send(s); back = s.ch.pop("dks_back", None)
            if home:
                dead, s.dead = s.dead, False; s.ch["hp"], s.ch["mp"] = s.max_hp(), s.max_mp(); s.warp(*(back or s.town()))
                if dead: s.send_revive(1); s.pending_revive = True
        self.all_sides(); self.refresh()

    def moved(self, sess, map_id):
        """Any warp: scroll, teleporter, GM."""
        if map_id != self.map: self.leave(self.of(sess), home=False)

    def gone(self, sess):
        """Connection closed."""
        f = self.of(sess); f.state, f.shown, sess.arena = GONE if f.state == HERE and self.phase not in ("end", "result") else LEFT, False, None
        for st in (SENTENCE,) + tuple(b for b, _ in BLESSINGS): sess.statuses.pop(st, None)
        if sess.dead: sess.ch["hp"], sess.ch["mp"] = sess.max_hp(), sess.max_mp()
        SQ.bring_home(sess.ch); self.all_sides(); self.refresh()

    def end(self):
        for f in list(self.fighters.values()):
            if f.state == ASKED: f.state = GONE; Screen().close(ENTRY_).send(f.sess)
            self.leave(f)
        self.closed = True; self.hall.close(); self.colo.matches.remove(self)


class Ticket:
    def __init__(self, kind, people, section, now): self.kind, self.people, self.section, self.since, self.shown = kind, people, section, now, None

    @property
    def large(self): return self.kind == PARTY and len(self.people) > 2


class Colosseum:
    """world.colosseum: who waits, what is fought."""
    def __init__(self, world):
        self.world, self.tickets, self.matches, self._next = world, [], [], 0.0; self.cfg = dict(DEFAULTS, **(world.cfg.get("colosseum") or {}))
        self.book = world.db.get_state("colosseum") or {}                # character id -> [name, class, level, guild, Royale points, party points, wins, kills, matches]

    # ---- waiting ----
    def ticket(self, sess): return next((t for t in self.tickets if sess in t.people), None)
    def offer(self, sess): return next((m for m in self.matches if sess.ch and sess.ch["id"] in m.fighters and m.fighters[sess.ch["id"]].state == ASKED), None)

    def busy(self, s):
        """Why this one cannot go to a match now, None = nothing in the way."""
        if not s.ch or not s.in_world: return "is not here"
        m = s.ch["map"]; w = self.world
        if s.dead: return "You cannot go to the Colosseum while you are dead."
        if s.arena or m >= SQ.INSTANCE or w.dungeons.floor_of(s): return "You cannot go to the Colosseum from here."
        if getattr(s, "trade", None) or (s.ch.get("market") or {}).get("open") or getattr(s, "storage_open", False): return "Close your trade, shop or storage first."
        if getattr(s, "duel", None): return "Finish your duel first."
        if w.siege.on and m == 23: return "You cannot leave the siege for the Colosseum."
        if w.square.waiting(s) or any(s.ch["id"] in b.asked for b in w.square.battles.values()): return "You cannot request to join the Colosseum while registering to DK Square."
        return None

    def refuse(self, sess, kind):
        """-> (people, class of level, None) or (.., .., reason)"""
        no = lambda t: ((), 0, t); lv = class_of(sess.ch["level"]); people = [sess]; g = getattr(sess, "party", None)
        if not self.cfg["open"]: return no("The Colosseum is closed at the moment.")
        if self.offer(sess): return no("Your match is waiting for you.")
        if kind == PARTY:
            if not g or g.leader is not sess: return no("Only Party Masters can request for a party match.")
            people = list(g.members)
            if len(people) < 2: return no("You need at least 2 people for a party match.")
            if len(people) > LARGE: return no("Your party has exceeded the maximum capacity.")
        elif g and kind == ROYALE: return no("You cannot request a Colosseum match while in a party.")
        elif kind == GUILD:
            if not sess.current_guild(): return no("You are not in a guild.")
        if any(not class_of(p.ch["level"]) for p in people if p.ch): return no("Your ranking is not eligible to join Colosseum: it begins at level %d." % CLASSES[0][0])
        if any(p.ch and class_of(p.ch["level"]) != lv for p in people): return no("Some of your party members are ranked differently than the others; your request cannot be processed.")
        for p in people:
            why = self.busy(p) or (p is not sess and self.ticket(p) and "is waiting for another match already.")
            if why: return no(why if p is sess else "%s: %s" % (p.ch["name"] if p.ch else "?", why))
        return people, 0 if kind == GUILD else lv, None

    def register(self, sess, kind):
        t = self.ticket(sess)
        if t: t.shown = None; return self.show_wait(t, only=sess)
        people, lv, why = self.refuse(sess, kind)
        if why: return sess.sys_msg(why)
        t = Ticket(kind, people, lv, time.monotonic()); self.tickets.append(t); log.info("%s waits for %s (class %d, %d people)", sess.ch["name"], NAMES[kind], lv, len(people)); self.show_wait(t)

    def waiting(self, t): return sum(len(x.people) for x in self.tickets if x.kind == t.kind and x.section == t.section and x.large == t.large)

    def show_wait(self, t, only=None, new=True):
        n = self.waiting(t); t.shown = n
        for p in [only] if only else t.people:
            scr = Screen()
            if new: scr.open(WAIT_).text(WAIT_, "lbl_title", NAMES[t.kind])
            scr.text(WAIT_, "lbl_text", "Waiting to join the %s mode...\n%d players are waiting." % (NAMES[t.kind], n)).send(p)

    def drop(self, t, why=None):
        if t in self.tickets: self.tickets.remove(t)
        for p in t.people:
            if p.ch and p.in_world: Screen().close(WAIT_).send(p); why and p.sys_msg(why)

    def cancel(self, sess):
        t = self.ticket(sess)
        if not t: return Screen().close(WAIT_).send(sess)
        if sess is not t.people[0]: return sess.sys_msg("Only Party Masters can cancel Colosseum Matches.")
        self.drop(t, "You have cancelled registering the Colosseum Match.")

    def check(self, t):
        for p in t.people:
            if self.world.players.get(p.ch["id"] if p.ch else 0) is not p: return "A member of your group is gone: the request for the Colosseum is off."
            if t.kind != GUILD and class_of(p.ch["level"]) != t.section: return "The level of your group has changed: please register again."
        if t.kind == PARTY:
            g = getattr(t.people[0], "party", None)
            if not g or g.leader is not t.people[0] or set(g.members) != set(t.people): return "Your party has changed: the request for the Colosseum is off."
        if t.kind == ROYALE and getattr(t.people[0], "party", None): return "You are in a party now: the request for the Battle Royale is off."
        return None

    # ---- who against whom ----
    def bots(self, section, n, any_level=False):
        """n bots that have nothing better to do, [] when there are fewer."""
        mgr = getattr(self.world, "bots", None)
        if not mgr or n <= 0: return []
        free = [b for b in mgr.online.values() if not self.busy(b) and not b.party and not self.offer(b) and (any_level or class_of(b.ch["level"]) == section)]
        random.shuffle(free); return free[:n]

    def start(self, kind, tickets, sides, now):
        for t in tickets: self.tickets.remove(t)
        m = Match(self, kind, tickets[0].section, sides, now); self.matches.append(m); return m

    def pair(self, now, force=None):
        """force = a ticket that does not wait any longer; bots of every level then."""
        late = lambda t: t is force or now - t.since >= float(self.cfg["wait_s"]); help_ = self.cfg["bots"] or force
        for section in sorted({t.section for t in self.tickets if t.kind == ROYALE}):
            ts = [t for t in self.tickets if t.kind == ROYALE and t.section == section]
            while len(ts) >= MOST: self.start(ROYALE, ts[:MOST], [t.people for t in ts[:MOST]], now); ts = ts[MOST:]
            if ts and any(late(t) for t in ts):
                extra = self.bots(section, MOST - len(ts), force in ts) if help_ else []
                if len(ts) + len(extra) >= max(2, int(self.cfg["royale_least"])): self.start(ROYALE, ts, [t.people for t in ts] + [[b] for b in extra], now)
        for t in [t for t in self.tickets if t.kind == PARTY]:
            if t not in self.tickets: continue
            others = [o for o in self.tickets if o.kind == PARTY and o is not t and o.section == t.section and o.large == t.large]
            o = next((o for o in others if len(o.people) == len(t.people)), None) or (others[0] if others and late(t) else None)
            if o: self.start(PARTY, [t, o], [t.people, o.people], now); continue
            if late(t) and help_:
                b = self.bots(t.section, len(t.people), t is force)
                if len(b) == len(t.people): self.start(PARTY, [t], [t.people, b], now)
        guilds = {}
        for t in self.tickets:
            if t.kind == GUILD: guilds.setdefault(t.people[0].ch.get("guild_id"), []).append(t)
        ready = sorted((ts for ts in guilds.values() if len(ts) >= max(1, int(self.cfg["guild_least"])) or force in ts), key=lambda ts: ts[0].since)
        if len(ready) > 1:
            a, b = ready[:2]; n = min(SIDE, len(a), len(b))
            if len(a) >= SIDE <= len(b) or late(a[0]) and late(b[0]): self.start(GUILD, a[:n] + b[:n], [[t.people[0] for t in x[:n]] for x in (a, b)], now)

    def tick(self, now):
        if now < self._next: return
        self._next = now + 0.5
        for t in list(self.tickets):
            why = self.check(t)
            if why: self.drop(t, why)
        if self.tickets: self.pair(now)
        for t in self.tickets:
            if self.waiting(t) != t.shown: self.show_wait(t, new=False)
        for m in list(self.matches):
            try: m.tick(now)
            except Exception:
                log.exception("match on map %d", m.map)
                if m in self.matches: m.end()

    # ---- points ----
    def score(self, f, kind, points, won):
        ch = f.sess.ch; r = ch.setdefault("colo", {})
        for k, n in ((kind, points), ("won", int(won)), ("kills", f.kills), ("n", 1)): r[k] = r.get(k, 0) + n
        if f.bot: return
        g = f.sess.current_guild(); self.book[str(f.id)] = [f.name, f.cls, f.level, g["name"] if g else "", r.get(ROYALE, 0), r.get(PARTY, 0) + r.get(GUILD, 0), r["won"], r["kills"], r["n"]]
        self.world.db.set_state("colosseum", self.book)

    def hall(self, map_id): return next((m.hall for m in self.matches if m.map == map_id), None)

    def show_best(self, sess, tab=0, new=True):
        key = (lambda r: r[4] + r[5], lambda r: r[4], lambda r: r[5])[tab]; rows = sorted(((int(i), r) for i, r in self.book.items() if key(r)), key=lambda x: (-key(x[1]), -x[1][6])); scr = Screen()
        if new: scr.open(BEST_)
        for i in range(3): scr.show(BEST_, "tab%da" % i, i == tab).show(BEST_, "tab%db" % i, i != tab)
        for r in range(10):
            i, v = rows[r] if r < len(rows) else (0, None); col = GOLD if i == sess.ch["id"] else WHITE; scr.show(BEST_, "rcl%d" % r, v)
            if v: scr.picture(BEST_, "rcl%d" % r, 41 + look(v[1]))
            for n, x in zip(("no", "nm", "lv", "sv", "gd", "ts", "rs", "ps", "wn", "kl"), (r + 1, v[0], v[2], "2M", v[3], v[4] + v[5], v[4], v[5], v[6], v[7]) if v else [""] * 10): scr.text(BEST_, "r%s%d" % (n, r), x, col)
        mine = next((k for k, (i, _) in enumerate(rows, 1) if i == sess.ch["id"]), 0); scr.text(BEST_, "lbl_rank", mine or "-").send(sess)

    # ---- small things ----
    def mail(self, sess, it):
        from . import mail as ML
        ML.post(self.world.db, sess.ch["id"], "2Moons", "Your prize from the Colosseum", "Your bag was full, so here is your prize.", it); ML.announce(self.world, sess.ch["id"])

    def banner(self, sess, code): sess.send(0x5260001, struct.pack("<HH", MAPS[PARTY], code) + bytes(12))

    def tell_all(self, text):
        for p in self.world.players_on(162): p.sys_msg(text)

    def welcome(self, sess): Screen().close().sides(False, []).send(sess)

    def gone(self, sess):
        t = self.ticket(sess)
        if t: self.drop(t, "A member of your group is gone: the request for the Colosseum is off." if len(t.people) > 1 else None)
        m = self.offer(sess)
        if m: m.fighters[sess.ch["id"]].state = GONE

    def job(self, sess, jt):
        if jt == JOB_BEST: return self.show_best(sess)
        self.register(sess, JOBS[jt])

    def click(self, sess, slot, name):
        if slot in (SETUP_, ASKED_): return self.world.party_pvp.click(sess, slot, name)
        if slot == WAIT_: return self.cancel(sess) if name == "btn_cancel" else Screen().close(WAIT_).send(sess)
        if slot == ENTRY_:
            m = self.offer(sess); return m.answer(m.fighters[sess.ch["id"]], name == "btn_entry") if m else Screen().close(ENTRY_).send(sess)
        if slot == BEST_:
            tab = {"btn_total": 0, "btn_royale": 1, "btn_party": 2}.get(name); return Screen().close(BEST_).send(sess) if tab is None else self.show_best(sess, tab, new=False)
        m = sess.arena
        if m and getattr(m, "colosseum", False): m.click(m.of(sess), slot, name)
        else: Screen().close(slot).send(sess)


class ColosseumMixin:
    MOD_HANDLERS = {0x50f0038: "on_colosseum_click"}
    MOD_NAMES = {0x50f0037: "COLOSSEUM_WINDOWS", 0x50f0038: "COLOSSEUM_CLICK"}

    async def on_colosseum_click(self, p, f8):
        if self.ch and self.in_world and len(p) >= 2: self.server.colosseum.click(self, p[0], bytes(p[2:2 + p[1]]).decode("latin-1"))


def command(sess, a):
    """.colosseum [royale | party | guild | start | next | end | open | close | best]: register, begin at once (with bots), ring the clock, end the match, open or close the registration"""
    c = sess.server.colosseum; what = a[0].lower() if a else ""; now = time.monotonic(); m = sess.arena if getattr(sess.arena, "colosseum", False) else None
    if what in MAPS: c.register(sess, what); return "Registered." if c.ticket(sess) else "Not registered."
    if what == "start":
        t = c.ticket(sess)
        if not t: return "You are not registered."
        c.pair(now, t); return "Still waiting: nobody is free." if t in c.tickets else "The match is called."
    if what == "next" and m: m.until = now; return "The clock rings."
    if what == "end" and m: m.end(); return "The match is off."
    if what in ("open", "close"): c.cfg["open"] = what == "open"; return "The Colosseum is %s." % ("open" if c.cfg["open"] else "closed")
    if what == "best": c.show_best(sess); return "done"
    return "Colosseum %s; waiting: %s; matches: %s" % ("open" if c.cfg["open"] else "closed", ", ".join("%s %s (class %d)" % (NAMES[t.kind], "+".join(p.ch["name"] for p in t.people if p.ch), t.section) for t in c.tickets) or "nobody",
        ", ".join("%s on map %d: %s, round %d, %d left" % (NAMES[x.kind], x.map, x.phase, x.round, len(x.alive())) for x in c.matches) or "none")
