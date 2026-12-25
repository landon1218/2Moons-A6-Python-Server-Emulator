"""BotSession: a GameSession with no socket.

Everything the bot does runs through the same server code a client's packets reach; what the server would send to
the bot's client is dropped, apart from the few answers the brain reads (WATCH).  Other players see the bot like any
player: pc_view_tick -> pc_appear, and every MoveInfo the bot "sends" is relayed to them the way on_move relays a
client's (0x50d0000 {u32 id, MoveInfo, 3 pad}).

MoveInfo the original client sends for its own actions (logs/packets.log, 2026-12-17):
  run     state 2, +9 = 0xfc, +0xc dir, +0xd run 1, +0xe u16 speed*128 = 0x286 (5.05 tiles/s)
  attack  state 6, +0xc u16 animation rate*128, +0xe u8 combo 0..4 (next swing of the chain), +0xf u32 end time
"""
import collections, logging, math, random, struct, time

from .. import world as W
from .. import items as I
from .. import pcdata
from .. import skilleffects as SE
from .. import conditions as CO
from .. import combat as CB
from .. import grades as GRD
from .. import duel as DU
from ..world import moveinfo, dir_byte, ST_STAND, ST_MOVE, ST_ATTACK
from . import nav

log = logging.getLogger("bots")

RUN_SPEED = 0x286 / 128.0          # what the client sends for a running PC
WALK_SPEED = 2.2
# Answers the brain reads (everything else a client would get is dropped on the floor)
WATCH = {0x50f0007, 0x50f0006, 0x5050002, 0x50a0000, 0x50a0002, 0x50a0004, 0x50a0008, 0x5170002, 0x5160001,
         0x51a0005, 0x51a0009, 0x51a000d}
# What another player does with the bot: answered at once by social.py
ASKED = {0x5060000: "whisper", 0x50d0003: "heard", 0x5100003: "party_asked", 0x50e0000: "trade_asked", 0x50e0004: "trade_opened",
         0x50e000a: "trade_goods", 0x50e000b: "trade_money", 0x50e000e: "trade_accepts", 0x50e0003: "trade_over", 0x09020003: "guild_asked",
         0x511000c: "party_said"}


class BotSession(W.GameSession):
    is_bot = True

    def __init__(self, server, ch, account_id, manager=None):
        # net.Session fields without a connection
        self.server, self.r, self.w, self.dec = server, None, None, None
        self.key, self.out_seq, self.handshaken, self.closed, self.clock_ref = 0, 0, True, False, None
        self.peer = ("bot", ch["id"])
        self.ch, self.account_id, self.gm = ch, account_id, ""
        self.manager = manager
        self.inbox = collections.deque(maxlen=48)
        self.said = collections.deque(maxlen=12)
        self.known, self.known_pc = set(), set()
        self.pos = (float(ch["x"]), float(ch["y"]))
        self.path = []               # waypoints still to walk
        self.leg = None              # (x0, y0, x1, y1, t0, t1) of the MOVE playing now
        self.combo = 0
        self.next_swing = 0.0
        self.next_calm = 0.0
        self.tops = None             # (max HP, max MP) of the last look: for the bot's own decisions
        self.brain = None
        from .social import Social
        from .fighting import Book
        self.social, self.book = Social(self), Book(self)

    # ---------- packets ----------
    def send(self, msg_id, payload=b"", field8=0, quiet=False):
        if msg_id in WATCH:
            self.inbox.append((msg_id, bytes(payload)))
        elif msg_id in ASKED:
            try: getattr(self.social, ASKED[msg_id])(bytes(payload))
            except Exception: log.exception("bot %s: %s", self.ch["name"], ASKED[msg_id])

    def gain_exp(self, n):
        lv = self.ch["level"]
        super().gain_exp(n)
        if self.ch["level"] > lv: self.social.leveled(self.ch["level"])

    def sys_msg(self, text):
        self.said.append(str(text))

    def take(self, msg_id):
        """The newest watched answer of this kind (removed from the inbox), or None."""
        for k in range(len(self.inbox) - 1, -1, -1):
            if self.inbox[k][0] == msg_id:
                p = self.inbox[k][1]
                del self.inbox[k]
                return p
        return None

    # ---------- world entry / exit (on_lock + on_enter_ready without the client records) ----------
    def enter(self):
        from .. import square as SQ
        ch = self.ch
        SQ.bring_home(ch)
        self.server.siege.bring_home(ch)
        pcdata.ensure_char(ch)
        if ch.get("cursor"):
            if I.Bag(ch).add(ch["cursor"]) is None:
                log.warning("bot %s: cursor item %s lost (bag full)", ch["name"], I.name(ch["cursor"]))
            ch["cursor"] = None
        if not nav.usable_map(ch["map"]) and ch["map"] not in (0, 7):
            ch["map"], ch["x"], ch["y"] = ch.get("rmap", 0), ch.get("rx", 232), ch.get("ry", 158)
        ch["hp"] = min(max(1, ch["hp"]), self.max_hp())
        ch["mp"] = min(ch["mp"], self.max_mp())
        self.shield_login()
        self.pos = (float(ch["x"]), float(ch["y"]))
        g = nav.grid(ch["map"])
        spot = g.nearest_walkable(*self.pos, r=12)
        if spot:
            self.pos = spot
        self.auto_unlock_skills(ch, send=False)
        self.client_name = pcdata.char_shown_name(ch, "")
        self.server.players[ch["id"]] = self
        now = time.monotonic()
        self.in_world, self.left, self.dead = True, False, False
        self.entered_at = now
        self.hold_until = now + 0.5
        self.last_save = now
        self._quests_sent = True
        try:
            from .. import itembuffs
            itembuffs.restore(self)
            self.server.events.on_player_enter(self)
        except Exception:
            log.exception("bot %s enter hooks", ch["name"])
        try:
            GRD.check(self)
        except Exception:
            pass
        self.last_mi = None
        log.info("bot %s (lv %d cls %d) logged in at map %d (%d,%d)", ch["name"], ch["level"], ch["cls"], ch["map"],
                 self.pos[0], self.pos[1])

    async def leave(self):
        ch = self.ch
        self.stop()
        ch["x"], ch["y"] = int(self.pos[0]), int(self.pos[1])
        try:
            self.forget_me_for_viewers()
        except Exception:
            log.exception("bot forget")
        self.closed = True
        await self.on_close()
        self.in_world, self.left = False, True
        log.info("bot %s logged out (lv %d, %d DIL)", ch["name"], ch["level"], ch.get("money", 0))

    # ---------- per-tick (no view bookkeeping: bots do not draw anything) ----------
    def tick(self, now):
        if now < self.hold_until:
            return
        self.move_tick(now)
        if now >= getattr(self, "next_expire_check", 0):
            self.next_expire_check = now + 120
            self.expire_items()
        self.duel_tick(now)
        if now >= self.next_calm:                               # nobody watches a bar here: once a second will do
            self.next_calm = now + 1
            self.status_tick(now)
            GRD.tick(self, now)
            with CB.still(self):
                self.recover(now)
                self.tops = self.max_hp(), self.max_mp()
        if now - self.last_save > 60:
            self.last_save = now
            self.ch["x"], self.ch["y"] = int(self.pos[0]), int(self.pos[1])
            self.server.db.save_char(self.ch)

    # ---------- movement ----------
    def relay(self, mi):
        """Show a MoveInfo to everyone who sees this bot (what on_move does for a client's MOVE)."""
        self.last_mi = bytes(mi)
        pl = struct.pack("<I", self.ch["id"]) + self.last_mi + bytes(3)
        cid = self.ch["id"]
        for q in self.server.players_on(self.ch["map"]):
            if q is not self and cid in q.known_pc:
                q.send(0x50d0000, pl)

    def hand_style(self):
        try:
            return self.expected_style()
        except Exception:
            return 1

    def walk_to(self, x, y, run=True):
        """Start walking (running) to (x, y) along the walk grid.  False when there is no way."""
        if self.dead:
            return False
        g = nav.grid(self.ch["map"])
        pts = g.path(self.pos[0], self.pos[1], x, y)
        if not pts:
            return False
        self.path = list(pts)
        self._speed = RUN_SPEED if run else WALK_SPEED
        self.leg = None
        self._next_leg(time.monotonic())
        return True

    def _next_leg(self, now):
        while self.path:
            tx, ty = self.path.pop(0)
            x, y = self.pos
            d = math.hypot(tx - x, ty - y)
            if d < 0.3:
                continue
            dirb = dir_byte(tx - x, ty - y)
            self.ch["dir"] = dirb
            mi = bytearray(moveinfo(x, y, ST_MOVE, dirb, ahead=0, speed=self._speed, run=1 if self._speed > 3 else 0,
                                    style=self.hand_style()))
            mi[9] = 0xfc
            self.relay(mi)
            self.leg = (x, y, tx, ty, now, now + d / self._speed)
            return True
        self.leg = None
        return False

    def move_tick(self, now):
        if not self.leg:
            return
        x0, y0, x1, y1, t0, t1 = self.leg
        if now >= t1:
            self.pos = (x1, y1)
            if not self._next_leg(now):
                self.stand()
        else:
            k = (now - t0) / max(0.001, t1 - t0)
            self.pos = (x0 + (x1 - x0) * k, y0 + (y1 - y0) * k)
        self.ch["x"], self.ch["y"] = int(self.pos[0]), int(self.pos[1])

    @property
    def walking(self):
        return self.leg is not None

    def stop(self):
        if self.leg:
            self.move_tick(time.monotonic())
            self.path, self.leg = [], None
            self.stand()

    def stand(self, face=None):
        self.path, self.leg = [], None
        if face is not None:
            self.ch["dir"] = face
        self.relay(moveinfo(self.pos[0], self.pos[1], ST_STAND, self.ch.get("dir", 0), ahead=0, style=self.hand_style()))

    def warp(self, map_id, x, y, reply=None):
        """The way it was on ends here, and there is no client that needs time to load the map."""
        self.path, self.leg = [], None
        super().warp(map_id, x, y, reply)
        self.hold_until = time.monotonic() + 0.5

    def place(self, x, y):
        """Moved by the server (warp, teleport, revive): no MOVE of its own."""
        self.path, self.leg = [], None
        self.pos = (float(x), float(y))

    # ---------- fighting ----------
    def reach(self):
        w = self.weapon()
        if self.PRIMARY.get(self.ch["cls"]) == "range" and w and w.get("code") in (10, 11):
            return float(w.get("range") or 14)
        return 2.2

    def most_hp(self): return self.tops[0] if self.tops else self.max_hp()
    def most_mp(self): return self.tops[1] if self.tops else self.max_mp()

    def has_ammo(self):
        w = self.weapon()
        code = {10: 15, 11: 16}.get(w.get("code")) if w else None
        if code is None:
            return False
        for pos in (pcdata.POS_SHIELD, pcdata.POS_WEAPON):
            e = self.suit_get(pos)
            t = e and I.table().get(e[1]["i"])
            if t and t["type"] == 4 and t["code"] == code and e[1].get("c", 0) > 0:
                return True
        return False

    def swing(self, m):
        """One normal attack on monster m: the swing other players see, the hit a moment later."""
        dx, dy = m.x - self.pos[0], m.y - self.pos[1]
        dirb = dir_byte(dx, dy)
        self.ch["dir"] = dirb
        self.path, self.leg = [], None
        ms = 650
        self.relay(moveinfo(self.pos[0], self.pos[1], ST_ATTACK, dirb, ahead=0, speed=1.6, action_ms=ms,
                            style=self.hand_style(), combo=self.combo))
        sweep = CB.sweep_radius(self.ch["cls"], self.held_style(), self.combo)
        self.combo = (self.combo + 1) % 4
        ranged = self.reach() > 5
        auto = ranged and self.has_ammo()
        reach = self.reach() if ranged else 12
        oid = m.oid
        srv = self.server

        def hit():
            if self.in_world and not self.dead and self.ch:
                srv.player_attack(self, oid, reach=reach, auto=auto, sweep=sweep)
        SE._later(0.3, hit)
        self.last_combat = time.monotonic()

    def on_duel_asked(self, by):
        """Another player wants a duel: think for a moment, then answer (brain.duel does the fighting)."""
        def answer():
            d = self.duel
            if not d or d.a is not by or d.state != DU.ASKED: return
            busy = self.dead or self.ch["hp"] < self.max_hp() * 0.6 or time.monotonic() - self.last_combat < 4
            shy = abs(by.ch["level"] - self.ch["level"]) > 40 and random.random() < 0.5
            self.duel_reply(not busy and not shy and random.random() < 0.9)
            if self.duel: self.say(random.choice(("ok lets go", "sure", "bring it", "ok, one round")))
            else: self.say(random.choice(("not now", "busy, sorry", "maybe later", "no thx") if busy or not shy else
                                         ("lol no", "that would not be fair", "no way")))
        SE._later(random.uniform(1.5, 4.0), answer)

    def on_party_pvp_asked(self, plan):
        """The same for a Party PvP (partypvp.py); it brings friends when the other side is a party."""
        def answer():
            pvp = self.server.party_pvp
            if not pvp.plans or plan not in pvp.plans.values(): return
            busy = self.dead or self.ch["hp"] < self.max_hp() * 0.6 or time.monotonic() - self.last_combat < 4
            yes = not busy and random.random() < 0.9 and (abs(plan.by.ch["level"] - self.ch["level"]) <= 40 or random.random() < 0.5)
            self.say(random.choice(("ok lets go", "sure, see you in the arena", "bring it")) if yes else random.choice(("not now", "busy, sorry", "maybe later")))
            pvp.answer(plan, yes)
        SE._later(random.uniform(1.5, 4.0), answer)

    def on_duel_over(self, other, won):
        if random.random() < 0.7:
            self.say(random.choice(("gg", "good fight", "gg wp", "close one") if won else ("gg", "well played", "ouch", "again?")))

    # ---------- items ----------
    def use_entry(self, e):
        """Use a bag entry like a right click (inventory.on_use_item without the client)."""
        it = I.table().get(e[1]["i"])
        self._use_entry, self._after_use = e, None
        ok = bool(it) and not self.dead and self._level_ok(it) and self._use_effect(it)
        if not ok:
            return False
        if e[1].get("c") and e[1]["c"] > 1:
            e[1]["c"] -= 1
        elif e in self.bag().entries:
            self.bag().remove(e)
        if self._after_use:
            self._after_use()
            self._after_use = None
        return True

    def to_cursor(self, e):
        """Take a bag entry onto the cursor (what a click on it does before a sale / shop listing)."""
        if self.ch.get("cursor") or e not in self.bag().entries:
            return False
        self.bag().remove(e)
        self.ch["cursor"] = e[1]
        return True

    def cursor_back(self):
        cur = self.ch.get("cursor")
        if cur:
            self.ch["cursor"] = None
            if self.bag().add(cur) is None:
                self.server.drop_item(self.ch["map"], self.pos[0], self.pos[1], cur, owner=self.ch["id"])

    # ---------- chat ----------
    def say(self, text):
        t = text.encode("latin-1", "replace")[:120]
        self.server.broadcast(self.ch["map"], 0x50d0003, struct.pack("<IHH", self.ch["id"], len(t) + 1, 0) + t + b"\0",
                              *self.pos)
