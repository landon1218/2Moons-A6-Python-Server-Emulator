"""PvP duels between two players (the "Duel" entry of the menu on another player).

Client: 0x6eexxx (states 1 none, 2 asked someone, 3 was asked, 4 countdown, 5 fight, 6 result) with the packet handlers behind
0x6f64b0; texts "<cate> 1008" of stringtable_message.txt.  Rules from the original server (A9 GameProcess::State::Process::PVP).

  C->S 0x5220000 {u32 id, char name[25]}                 duel request
  S->C 0x5220001 {u8 0 waiting | 1 in a duel already | 3 too far away | 4 cancelled | 5 again in 30 s | 6 not available}
  C->S 0x5220002 {char name[25]}                         the one who asked takes it back
  S->C 0x5220003 {u8}                                    the duel is off (either side, before the fight)
  S->C 0x5220004 {u32 id, u32 sn}                        "... has requested a PvP duel" with yes / no
  C->S 0x5220005 {char name[25], +0x1c u32 id, +0x20 u8 0 yes | 1 no}
  S->C 0x5220006 {u32 id, u8 0 yes | 1 no}               the answer, to the one who asked
  S->C 0x5220007 {u32 asked, u32 asker, u32 sn, char asked[25], char asker[25], u16 map, u16 x*128, u16 y*128}
                                                         five seconds to go; the place is the middle of the two.  0x6f6100: who asked takes
                                                         the first as opponent, who was asked the second (the other way round nobody can hit)
  C->S 0x5220008 {u32 id, char name[25]}                 the client's countdown is over
  S->C 0x5220009                                         fight
  C->S 0x522000a                                         am I still inside?  (32 tiles around the middle)
  S->C 0x522000b {u32 ms outside, u8 0 inside | 1 outside}      ten seconds outside lose the duel
  S->C 0x522000d {u32 winner, u32 loser, u32 sn, u16 x3, u32, u8}   result, to both
  S->C 0x522000e {u32 winner, u32 loser}                 the winner's effect, to everyone near
  C->S 0x522000f {u16 x, u16 y, u16 z}                   the loser gets up
  S->C 0x5220011 {u8 0, u32 id, u32 HP, u32 MP, u32 shield, MoveInfo[21]}

Nobody dies in a duel: the loser falls, gets up on the spot with what they had before it, and loses nothing."""
import logging, struct, time

from . import siege as SG

log = logging.getLogger("game")

ASKED, COUNT, FIGHT, OVER = 2, 4, 5, 6
RANGE = 32.0             # tiles around the middle, and between the two at the start
OUTSIDE = 10.0           # seconds
COUNTDOWN = 5.0
ANSWER_TIME = 30.0       # an unanswered request ends by itself
AGAIN = 30.0             # after a refusal ("<cate> 1008 16")
LONGEST = 600.0
ASK_RANGE = 16.0

R_WAIT, R_BUSY, R_FAR, R_CANCEL, R_AGAIN, R_NOT = 0, 1, 3, 4, 5, 6
_sn = 0


def of(p):
    return getattr(p, "duel", None)


def fighting(p, q):
    """These two fight a duel with each other right now."""
    d = of(p)
    return d is not None and d is of(q) and d.state == FIGHT


class Duel:
    def __init__(self, a, b):
        global _sn
        _sn += 1
        self.a, self.b, self.sn, self.state, self.since = a, b, _sn, ASKED, time.monotonic()
        self.map, self.mid, self.out, self.before = a.ch["map"], (0.0, 0.0), {}, {}
        a.duel = b.duel = self

    def other(self, p):
        return self.b if p is self.a else self.a

    def both(self):
        return self.a, self.b

    def off(self, code=R_CANCEL, but=None):
        """Called off before the fight."""
        self.state = OVER
        for p in self.both():
            if of(p) is self: p.duel = None
            if p is not but and p.in_world: p.send(0x5220003, bytes([code]) + bytes(15))

    def countdown(self):
        a, b = self.both()
        self.state, self.since = COUNT, time.monotonic()
        self.mid = ((a.pos[0] + b.pos[0]) / 2, (a.pos[1] + b.pos[1]) / 2)
        name = lambda p: p.ch["name"].encode("latin-1", "replace")[:24].ljust(25, b"\0")
        pl = (struct.pack("<III", b.ch["id"], a.ch["id"], self.sn) + name(b) + name(a)
              + struct.pack("<HHH", a.ch["map"], int(self.mid[0] * 128) & 0xFFFF, int(self.mid[1] * 128) & 0xFFFF)).ljust(0x44, b"\0")
        for p in self.both():
            p.send(0x5220007, pl)

    def start(self):
        if self.state != COUNT: return
        self.state, self.since = FIGHT, time.monotonic()
        for p in self.both():
            self.before[p.ch["id"]] = (p.ch["hp"], p.ch["mp"], p.shield)
            p.send(0x5220009)
        log.info("duel %s - %s begins", self.a.ch["name"], self.b.ch["name"])

    def outside(self, p):
        return p.ch["map"] != self.map or abs(p.pos[0] - self.mid[0]) > RANGE or abs(p.pos[1] - self.mid[1]) > RANGE

    def end(self, winner, fell=False):
        """winner beats the other one; fell: the loser lies on the ground and gets up with 0x522000f."""
        if self.state != FIGHT: return
        loser = self.other(winner)
        self.state = OVER
        x, y = (int(v * 128) & 0xFFFF for v in loser.pos)
        pl = struct.pack("<IIIHHHHIB", winner.ch["id"], loser.ch["id"], self.sn, x, y, 0, 0, 0, 0).ljust(0x1c, b"\0")
        for p in self.both():
            if of(p) is self: p.duel = None
            p.last_combat = 0.0
            if p.in_world: p.send(0x522000d, pl)
        srv = winner.server
        srv.broadcast(self.map, 0x522000e, struct.pack("<II", winner.ch["id"], loser.ch["id"]), *winner.pos)
        log.info("duel: %s beat %s", winner.ch["name"], loser.ch["name"])
        for p, won in ((winner, True), (loser, False)):
            rec = p.ch.setdefault("duels", [0, 0])
            rec[0 if won else 1] += 1
            if hasattr(p, "on_duel_over"): p.on_duel_over(self.other(p), won)

    def tick(self, now):
        """The server's own clock: what a client that stopped talking would leave open."""
        a, b = self.both()
        if self.state == ASKED and now - self.since > ANSWER_TIME or \
                self.state in (ASKED, COUNT) and (a.ch["map"] != b.ch["map"] or a.dead or b.dead):
            return self.off()
        if self.state == COUNT and now - self.since > COUNTDOWN + 1.5:
            self.start()
        if self.state != FIGHT: return
        for p in self.both():
            if not self.outside(p): self.out.pop(p.ch["id"], None)
            elif p.ch["map"] != self.map or now - self.out.setdefault(p.ch["id"], now) >= OUTSIDE:
                return self.end(self.other(p))
        if now - self.since > LONGEST:                    # nobody can win: the healthier one does
            self.end(max(self.both(), key=lambda p: p.ch["hp"] / max(1, p.max_hp())))


def tick(world, now):
    for d in {id(d): d for d in (of(p) for p in list(world.players.values())) if d}.values():
        d.tick(now)


class DuelMixin:
    """Mixed into GameSession."""
    duel, duel_down, duel_rest = None, None, 0.0
    MOD_HANDLERS = {0x5220000: "on_duel_ask", 0x5220002: "on_duel_cancel", 0x5220005: "on_duel_answer",
                    0x5220008: "on_duel_ready", 0x522000a: "on_duel_range", 0x522000f: "on_duel_up"}
    MOD_NAMES = {0x5220000: "DUEL_ASK", 0x5220001: "DUEL_ASK_ACK", 0x5220002: "DUEL_CANCEL", 0x5220003: "DUEL_OFF",
                 0x5220004: "DUEL_ASKED", 0x5220005: "DUEL_ANSWER", 0x5220006: "DUEL_ANSWERED", 0x5220007: "DUEL_COUNT",
                 0x5220008: "DUEL_READY", 0x5220009: "DUEL_FIGHT", 0x522000a: "DUEL_RANGE", 0x522000b: "DUEL_RANGE_ACK",
                 0x522000d: "DUEL_RESULT", 0x522000e: "DUEL_WINNER", 0x522000f: "DUEL_GET_UP", 0x5220011: "DUEL_UP"}

    def _duel_code(self, tp):
        now = time.monotonic()
        if of(self) or tp and of(tp): return R_BUSY
        if not tp or tp is self or not tp.in_world or tp.ch["map"] != self.ch["map"]: return R_FAR
        if self.dead or tp.dead or self.arena or tp.arena or self.ch["map"] == SG.MAP or tp.god_hidden(): return R_NOT
        if self.server.dungeons.floor_of(self) or any((q.ch.get("market") or {}).get("open") for q in (self, tp)): return R_NOT
        if self.dist(*tp.pos) > ASK_RANGE: return R_FAR
        if now < self.duel_rest: return R_AGAIN
        return R_WAIT

    async def on_duel_ask(self, p, f8):
        if not self.ch: return
        tp = self.server.players.get(struct.unpack_from("<I", p, 0)[0])
        code = self._duel_code(tp)
        self.send(0x5220001, bytes([code]) + bytes(15))
        if code != R_WAIT:
            return log.info("%s asks %s for a duel: refused (%d)", self.ch["name"], tp and tp.ch["name"], code)
        Duel(self, tp)
        log.info("%s asks %s for a duel", self.ch["name"], tp.ch["name"])
        tp.send(0x5220004, struct.pack("<II", self.ch["id"], self.duel.sn) + bytes(8))
        if hasattr(tp, "on_duel_asked"): tp.on_duel_asked(self)

    async def on_duel_cancel(self, p, f8):
        d = of(self)
        if d and d.state == ASKED and d.a is self: d.off(but=self)

    async def on_duel_answer(self, p, f8):
        d = of(self)
        if d and d.state == ASKED and d.b is self: self.duel_reply(len(p) > 0x20 and p[0x20] == 0)

    def duel_reply(self, yes):
        d, a = self.duel, self.duel.a
        if yes and self.dist(*a.pos) > RANGE: yes = False
        a.send(0x5220006, struct.pack("<IB", self.ch["id"], 0 if yes else 1) + bytes(3))
        if yes: return d.countdown()
        d.state, a.duel, self.duel = OVER, None, None
        a.duel_rest = time.monotonic() + AGAIN

    async def on_duel_ready(self, p, f8):
        d = of(self)
        if d and time.monotonic() - d.since > COUNTDOWN - 1: d.start()

    async def on_duel_range(self, p, f8):
        """Frees the client's lock 7 whatever the state is."""
        d, now, ms = of(self), time.monotonic(), 0
        out = bool(d and d.state == FIGHT and d.outside(self))
        if out: ms = int((now - d.out.setdefault(self.ch["id"], now)) * 1000)
        self.send(0x522000b, struct.pack("<IB", ms, out) + bytes(3))

    def duel_fall(self, winner):
        """HP 0 in a duel (world._attack_player): down, but not dead."""
        d = self.duel
        self.dead, self.duel_down = True, (time.monotonic(), d.before.get(self.ch["id"]))
        d.end(winner, True)

    async def on_duel_up(self, p, f8):
        if self.duel_down: self.duel_rise()

    def duel_rise(self):
        from .world import ST_REVIVE, moveinfo
        (_t, had), self.duel_down, ch = self.duel_down, None, self.ch
        if not self.dead: return
        self.dead = False
        hp, mp, sh = had or (self.max_hp(), self.max_mp(), self.shield_max())
        ch["hp"], ch["mp"], self.shield = max(1, min(hp, self.max_hp())), min(max(mp, ch["mp"]), self.max_mp()), min(sh, self.shield_max())
        ch["x"], ch["y"] = int(self.pos[0]), int(self.pos[1])
        mi = moveinfo(self.pos[0], self.pos[1], ST_REVIVE, ch.get("dir", 0))
        self.send(0x5220011, struct.pack("<B3xIIII", 0, ch["id"], ch["hp"], ch["mp"], self.shield) + bytes(mi)[:21] + bytes(3))
        self.send_points()
        self.revive_seen()

    def duel_tick(self, now):
        if self.duel_down and now - self.duel_down[0] > 8: self.duel_rise()      # a client that never asked to get up

    def duel_leave(self):
        """Logs out, or leaves the map: the other one wins, or the request is off."""
        d = of(self)
        if not d: return
        if d.state == FIGHT: d.end(d.other(self))
        else: d.off(but=self)
