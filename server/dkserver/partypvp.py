"""Party PvP by request: a click on a player, "Party PvP" under "PvP" in the menu, and the two parties fight in an arena of their own.

The A6 client has no such entry (it came with a later Action); the button is in ui_pcpopwnd.txt, a11ui/colosseum.cpp tells the server about it.
  C->S 0x50f0039  {u32 id of the player clicked}
The windows and the course of a match are the Colosseum's (colosseum.py): SETUP_ asks for arena, time and stake, ASKED_ asks the other side.

From A11 (share/article/partypvp.csv -> data/a11_partypvp.csv): the four arenas (maps 56 to 59) with the places the sides start from, 30 s to get ready,
12 people at most, stakes of 100 to 99,999 DIL; the time limits 15, 30 and 60 minutes from its texts.  The rest is chosen here:
  - Somebody without a party counts as a party of one, so 1 against 1 works.  Of a party only the leader can ask or answer.
  - Everybody else of both parties is asked whether they come; who does not answer stays where they are.
  - The last side standing wins; when the time is up the side with more people left, else it is a draw.  Nobody gets up again.
  - Everybody pays the same stake when the fight begins and the winners share all of it; a draw gives it back, who runs away loses it.
  - No P Coins, points or D-Coins for it, or two friends could earn them from each other.
config.json "party_pvp": {"open": true, "stakes": true}"""
import csv, logging, os, random, struct, time

from . import colosseum as C, instances as IN, party as PA

log = logging.getLogger("colosseum")
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "a11_partypvp.csv")
KIND = "challenge"; C.NAMES[KIND] = "Party PvP"
ARENAS = {56: "Undo Stadion", 57: "Oasis Cartell", 58: "Secret Arena in Norak", 59: "Helicita Colosseum"}
TIMES, STAKES = (15, 30, 60), (0, 100, 1000, 10000, 99999)
DEFAULTS = {"open": True, "stakes": True}
REACH, AGAIN = 40.0, 30.0                                         # tiles between the two leaders; s until a refused leader can be asked again
PLACES = [(x, y) for d in range(5) for x in range(-d, d + 1) for y in range(-d, d + 1) if max(abs(x), abs(y)) == d and not x % 2 and not y % 2]
_arenas = None


def arenas():
    """[(map, seconds to get ready, place of side 1, place of side 2)]"""
    global _arenas
    if _arenas is None:
        with open(PATH, encoding="latin-1", newline="") as f:
            _arenas = [(int(r["MapIndex"]), int(r["WaitTime(SEC)"]), (int(r["Start_X_0"]), int(r["Start_Y_0"])), (int(r["Start_X_1"]), int(r["Start_Y_1"]))) for r in csv.DictReader(f) if int(r["MapIndex"]) in ARENAS]
    return _arenas


def spots(m, at, n):
    """n free places around the start of a side."""
    from .bots import nav
    g = nav.grid(m); free = [(at[0] + x, at[1] + y) for x, y in PLACES if g.walkable(at[0] + x, at[1] + y)] or [at]
    return [free[k % len(free)] for k in range(n)]


def side(sess):
    g = PA.of(sess); return list(g.members) if g else [sess]


def leader(sess):
    g = PA.of(sess); return g.leader if g else sess


def dil(n): return "%s DIL each" % format(n, ",") if n else "no stake"


class Challenge(C.Match):
    """A match two leaders have agreed on."""
    def __init__(self, book, sides, arena, minutes, stake, now):
        self.book, self.colo, self.world, self.kind, self.section = book, book.world.colosseum, book.world, KIND, 0
        self.minutes, self.stake, self.pot, self.arena = minutes, stake, {}, arena; self.ready = {s[0].ch["id"] for s in sides}      # the leaders have said yes already
        real, wait, *starts = arena; self.hall = C.Hall(self.world, real, self.world.dungeons.new_id()); self.map = self.hall.id
        self.fighters = {s.ch["id"]: C.Fighter(s, t, now) for t, people in enumerate(sides, 1) for s in people}
        self.phase, self.until, self.round, self.hit, self.crystals, self.told, self.size, self.closed = "gather", now + C.ASK + wait, 0, {}, {}, None, max(len(s) for s in sides), False
        for t in (1, 2):
            fs = self.side(t)
            for f, at in zip(fs, spots(real, starts[t - 1], len(fs))): f.spot = at
        self.gates = tuple(IN.placed_bricks(real))                 # the walls between the sides
        for uid in self.gates: self.hall.brick_create(uid)
        for f in self.fighters.values():
            if f.id in self.ready: f.answer_at = now
            elif not f.bot: self.ask(f)
        log.info("Party PvP (map %d, %s, %d min, stake %d) called: %s", self.map, ARENAS[real], minutes, stake, " | ".join(", ".join(f.name for f in self.side(t)) for t in (1, 2)))

    def terms(self): return "%s\n%d min, %s" % (ARENAS[self.arena[0]], self.minutes, dil(self.stake))

    def ask(self, f):
        boss = next(g for g in self.side(f.team)); foe = next(g for g in self.side(3 - f.team))
        C.Screen().open(C.ENTRY_).text(C.ENTRY_, "lbl_title", "Party PvP").clock(C.ENTRY_, "lbl_text", C.ASK, "%s against %s\n%s\nDo you want to join? (%%d sec.)" % (boss.name, foe.name, self.terms())).send(f.sess)

    def joins(self, f): return f.bot or f.id in self.ready         # who does not answer stays away

    def cannot(self, f):
        if self.stake and f.sess.ch.get("money", 0) < self.stake: return "You need %s DIL for the stake." % format(self.stake, ",")
        return busy(self.world, f.sess)

    def notice(self, code, who=None):
        for f in ([who] if who else self.present()):
            if f.here and not f.bot: self.hall.tell(f.sess, 0x5260001, struct.pack("<HH", C.MAPS[C.PARTY], code) + bytes(12))

    def tell(self, text):
        for f in self.fighters.values():
            if f.state not in (C.ASKED, C.GONE) and f.sess.ch and not f.bot: f.sess.sys_msg(text)

    # ---- the stake ----
    def collect(self):
        poor = [f for f in self.present() if f.sess.ch.get("money", 0) < self.stake]
        if poor: self.stake = 0; return self.tell("%s cannot pay the stake any more: you fight for the honour." % poor[0].name)
        for f in self.present(): f.sess.ch["pvp_stake"] = self.pot[f.id] = self.stake; f.sess.add_money(-self.stake)
        self.tell("Everybody has paid %s DIL. The winners share %s DIL." % (format(self.stake, ","), format(sum(self.pot.values()), ",")))

    def settle(self, winner):
        """All of it to the winners who have not run away; without a winner everybody gets their own back."""
        pot, self.pot = self.pot, {}; got = {}; mine = [f for f in self.fighters.values() if f.id in pot and f.state != C.GONE and (not winner or f.team == winner)]
        for k, f in enumerate(mine): got[f.id] = pot[f.id] if not winner else sum(pot.values()) // len(mine) + (k < sum(pot.values()) % len(mine))
        for f in self.fighters.values():
            if f.id not in pot or not f.sess.ch: continue
            f.sess.ch.pop("pvp_stake", None)
            if f.id in got: f.sess.add_money(got[f.id])
        return got

    def forfeit(self, f):
        """Ran away, or is no longer there to be paid."""
        if f.id in self.pot and f.sess.ch and f.sess.ch.pop("pvp_stake", None): f.sess.sys_msg("Your stake is lost.")

    # ---- course ----
    def on_ready(self, now):
        if now < self.until: return
        if self.stake: self.collect()
        for uid in self.gates: self.hall.brick_destroy(uid)
        for f in self.alive(): self.fresh(f)
        self.go("fight", now, self.minutes * 60); self.notice(C.OPEN_)

    def on_gather(self, now):
        if now >= self.until and not (self.alive(1) and self.alive(2)) and not any(f.state == C.ASKED for f in self.fighters.values()):
            return self.call_off()
        super().on_gather(now)

    def over(self, now, winner):
        self.winner = winner; got = self.settle(winner); names = lambda t: ", ".join(f.name for f in self.side(t) if f.state != C.ASKED)
        for f in self.present(): self.notice((C.WON_ if f.team == winner else C.LOST_) if winner else C.DRAWN_, f)
        self.tell("Party PvP: %s" % ("%s won against %s." % (names(winner), names(3 - winner)) if winner else "a draw."))
        for f in self.fighters.values():
            if winner and got.get(f.id) and f.sess.ch and not f.bot: f.sess.sys_msg("You receive %s DIL." % format(got[f.id], ","))
        log.info("Party PvP on map %d: side %d wins (%d : %d left)", self.map, winner, len(self.alive(1)), len(self.alive(2))); self.go("end", now, C.END)

    def leave(self, f, home=True):
        was = f.state; super().leave(f, home)
        if was == C.HERE and f.state == C.GONE: self.forfeit(f)

    def gone(self, sess):
        f = self.of(sess); self.forfeit(f); super().gone(sess); f.state = C.GONE      # nobody is paid through a session that is over

    def end(self):
        if self.pot: self.settle(0)
        super().end()


def busy(world, s):
    why = world.colosseum.busy(s); return why and why.replace("the Colosseum", "Party PvP")


class Plan:
    """What a leader is putting together, then the question to the other side."""
    def __init__(self, by, to): self.by, self.to, self.arena, self.time, self.stake, self.until = by, to, 0, 0, 0, None


class PartyPvp:
    """world.party_pvp"""
    def __init__(self, world):
        self.world, self.plans, self.rest, self._next = world, {}, {}, 0.0; self.cfg = dict(DEFAULTS, **(world.cfg.get("party_pvp") or {}))      # plans: id of the asker -> Plan

    def here(self, s): return bool(s.ch) and s.in_world and self.world.players.get(s.ch["id"]) is s

    def refuse(self, by, to):
        """Why these two parties cannot fight, None = they can."""
        colo = self.world.colosseum
        if not self.cfg["open"]: return "Party PvP is closed at the moment."
        if by is to: return "You cannot challenge your own party."
        if leader(by) is not by: return "Only the Party Master can request a Party PvP."
        if PA.same(by, to): return "You cannot challenge your own party."
        if not self.here(to): return "The Party Master of the other side is not here."
        if by.ch["map"] != to.ch["map"] or by.dist(*to.pos) > REACH: return "%s is too far away." % to.ch["name"]
        if colo.ticket(by) or colo.offer(by): return "You are waiting for a match of the Colosseum."
        why = busy(self.world, by)
        if why: return why
        if colo.ticket(to) or colo.offer(to) or busy(self.world, to) or to.god_hidden(): return "%s cannot fight at the moment." % to.ch["name"]
        return None

    # ---- the one who asks ----
    def asked(self, sess, oid):
        """The button in the menu of player `oid`."""
        tp = self.world.players.get(oid)
        if not tp or not tp.ch: return sess.sys_msg("This player is not here.")
        if sess.ch["id"] in self.plans and self.plans[sess.ch["id"]].until: return sess.sys_msg("You have asked %s already." % self.plans[sess.ch["id"]].to.ch["name"])
        to = leader(tp); why = self.refuse(sess, to)
        left = self.rest.get((sess.ch["id"], to.ch["id"]), 0) - time.monotonic()
        if not why and left > 0: why = "%s has refused. You can ask again in %d seconds." % (to.ch["name"], left + 1)
        if why: return sess.sys_msg(why)
        self.plans[sess.ch["id"]] = Plan(sess, to); self.show(sess, True)

    def show(self, sess, new=False):
        p = self.plans[sess.ch["id"]]; scr = C.Screen();
        if new: scr.open(C.SETUP_)
        scr.text(C.SETUP_, "lbl_text", "Against %s: %d vs %d" % (p.to.ch["name"], len(side(sess)), len(side(p.to)))).text(C.SETUP_, "lbl_arena", ARENAS[arenas()[p.arena][0]]).text(C.SETUP_, "lbl_time", "%d minutes" % TIMES[p.time])
        scr.text(C.SETUP_, "lbl_stake", dil(STAKES[p.stake]).capitalize() if not STAKES[p.stake] else dil(STAKES[p.stake])).send(sess)

    def drop(self, p, why=None, theirs=None):
        if self.plans.get(p.by.ch["id"] if p.by.ch else 0) is p: del self.plans[p.by.ch["id"]]
        for s, slot, t in ((p.by, C.SETUP_, why), (p.to, C.ASKED_, theirs)):
            if s.ch and s.in_world and (slot == C.SETUP_ or p.until): C.Screen().close(slot).send(s); t and s.sys_msg(t)

    def click(self, sess, slot, name):
        if slot == C.ASKED_:
            p = next((p for p in self.plans.values() if p.to is sess and p.until), None)
            return self.answer(p, name == "btn_entry") if p else C.Screen().close(slot).send(sess)
        p = self.plans.get(sess.ch["id"])
        if not p or p.until: return C.Screen().close(slot).send(sess)
        if name == "btn_arena": p.arena = (p.arena + 1) % len(arenas())
        elif name == "btn_time": p.time = (p.time + 1) % len(TIMES)
        elif name == "btn_stake": self.next_stake(p)
        elif name == "btn_ask": return self.send(p)
        else: return self.drop(p)
        self.show(sess)

    def next_stake(self, p):
        if not self.cfg["stakes"]: p.stake = 0; return p.by.sys_msg("Party PvP is without stakes on this server.")
        if any(getattr(s, "is_bot", False) for s in side(p.to) + side(p.by)): p.stake = 0; return p.by.sys_msg("They do not play for DIL.")
        p.stake = (p.stake + 1) % len(STAKES)
        if STAKES[p.stake] > p.by.ch.get("money", 0): p.stake = 0

    def send(self, p):
        why = self.refuse(p.by, p.to)
        if not why and any(q.to is p.to and q.until for q in self.plans.values()): why = "%s is thinking about another request." % p.to.ch["name"]
        if why: return self.drop(p, why)
        p.until = time.monotonic() + C.ASK; C.Screen().close(C.SETUP_).send(p.by); p.by.sys_msg("You have asked %s for a Party PvP." % p.to.ch["name"]); log.info("%s asks %s for a Party PvP", p.by.ch["name"], p.to.ch["name"])
        n = len(side(p.by)); C.Screen().open(C.ASKED_).text(C.ASKED_, "lbl_title", "Party PvP").clock(C.ASKED_, "lbl_text", C.ASK, "%s (%d player%s) challenges you.\n%s, %d min\n%s\n(%%d sec.)" % (
            p.by.ch["name"], n, "" if n == 1 else "s", ARENAS[arenas()[p.arena][0]], TIMES[p.time], dil(STAKES[p.stake]).capitalize() if not STAKES[p.stake] else dil(STAKES[p.stake]))).send(p.to)
        if hasattr(p.to, "on_party_pvp_asked"): p.to.on_party_pvp_asked(p)

    # ---- the other side ----
    def answer(self, p, yes):
        by, to = p.by, p.to
        if not yes:
            self.rest[(by.ch["id"], to.ch["id"])] = time.monotonic() + AGAIN; return self.drop(p, "%s has refused the Party PvP." % to.ch["name"])
        why = self.refuse(by, to); stake = STAKES[p.stake]
        if not why and stake > to.ch.get("money", 0): why = "%s cannot pay the stake." % to.ch["name"]
        self.drop(p)
        if why: by.sys_msg(why); return to.sys_msg(why)
        sides = [[s] + [q for q in side(s) if q is not s and self.here(q)] for s in (by, to)]
        if getattr(to, "is_bot", False) and len(sides[1]) < len(sides[0]): sides[1] += self.friends(to, len(sides[0]) - len(sides[1]), {q.ch["id"] for q in sides[0]})
        for s in sides[0] + sides[1]: self.world.colosseum.ticket(s) and self.world.colosseum.drop(self.world.colosseum.ticket(s), "You are going to a Party PvP.")
        m = Challenge(self, sides, arenas()[p.arena], TIMES[p.time], stake, time.monotonic()); self.world.colosseum.matches.append(m); return m

    def friends(self, bot, n, taken):
        """Bots of about the same level that stand by an asked bot."""
        mgr, colo = getattr(self.world, "bots", None), self.world.colosseum
        free = [b for b in (mgr.online.values() if mgr else ()) if b is not bot and b.ch and b.ch["id"] not in taken and not colo.busy(b) and not b.party and not colo.offer(b)]
        return sorted(free, key=lambda b: abs(b.ch["level"] - bot.ch["level"]))[:n]

    # ---- time, people coming and going ----
    def tick(self, now):
        if now < self._next: return
        self._next = now + 0.5
        for p in list(self.plans.values()):
            if not self.here(p.by) or not self.here(p.to): self.drop(p, "The Party PvP is off: %s has gone." % (p.to.ch["name"] if p.to.ch else "the other side"), "The Party PvP is off.")
            elif p.until and now >= p.until: self.drop(p, "%s has not answered." % p.to.ch["name"], "You have not answered the request for a Party PvP.")
        for k in [k for k, t in self.rest.items() if now >= t]: del self.rest[k]

    def gone(self, sess):
        """Logs out, or back to the character list."""
        i = sess.ch["id"]
        for p in [p for p in self.plans.values() if sess in (p.by, p.to)]: self.drop(p, None if p.by is sess else "The Party PvP is off: %s has gone." % sess.ch["name"], None if p.to is sess else "The Party PvP is off.")
        for m in self.world.colosseum.matches:                        # beaten, already at home and waiting for the others: whoever is not there cannot be paid
            if isinstance(m, Challenge) and i in m.fighters and i in m.pot: sess.ch.pop("pvp_stake", None); m.fighters[i].state = C.GONE

    def welcome(self, sess):
        """A stake of a fight that never ended, because the server stopped."""
        n = sess.ch.pop("pvp_stake", 0)
        if n: sess.add_money(n); sess.sys_msg("Your Party PvP was cut off. You get your stake back: %s DIL." % format(n, ","))


class PartyPvpMixin:
    MOD_HANDLERS = {0x50f0039: "on_party_pvp"}
    MOD_NAMES = {0x50f0039: "PARTY_PVP_ASK"}

    async def on_party_pvp(self, p, f8):
        if self.ch and self.in_world and len(p) >= 4: self.server.party_pvp.asked(self, struct.unpack_from("<I", p, 0)[0])
