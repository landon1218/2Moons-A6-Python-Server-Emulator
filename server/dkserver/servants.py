"""Vicious Summoner servants (summons).  Client: 0x5190000 "New Enter : Servant" (0x539920).

S->C 0x5190000 (60 bytes, layout from the client's own developer command 0x77c9a0):
  +0 u32 owner id (the local owner gets the servant window), +4 u32 servant object id, +8 u16 servant.csv index,
  +0xc i32 HP, +0x10 u32, +0x14 MoveInfo (25 bytes; state byte at +0x1f, 8/9 = dead), +0x32 u8[8] status effects.
Movement / attacks / damage / death use the monster packets (0x50d0000, 0x6000007, 0x6000005, 0x50d0005);
servants animate with style 0 (data/share/action/servant/*.act.<idx>.csv).

Skills: family 5 (ResultCode 5000001), Arg1 = servant index (Vulcan Lv1 -> 4121 Bregon).
AI: follows the owner, attacks what the owner attacks, defends the owner (takes on monsters that target the owner)
and pulls aggro: a monster it hits targets the servant (monster_ai accepts a servant as a target).
"""
import csv, logging, math, os, random, struct, time

from . import combat as CB
from . import walk as WK
from .gamedata import SHARE

log = logging.getLogger("servant")

_DATA = None
KINDS = ("Melee", "Power_Melee", "Special_Melee", "Range", "Power_Range", "Special__Range", "Heal")
FOLLOW = 2.5          # tiles: stay this close to the owner when idle
LEASH = 14.0          # tiles: give up a fight this far from the owner
TELEPORT = 30.0
GUARD = 8.0           # tiles: defend / auto-aggro radius around the owner


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


def servant_data():
    """creature/servant.csv is transposed: one column per servant, one row per field (monster.csv names, some in
    lower camel case: aIKey, attackDamage_Min_Melee ...)."""
    global _DATA
    if _DATA is None:
        _DATA = {}
        with open(os.path.join(SHARE, "creature", "servant.csv"), newline="", encoding="latin-1") as f:
            rows = list(csv.reader(f))
        for c in range(1, len(rows[0])):
            r = {row[0].lower(): (row[c] if c < len(row) else "") for row in rows if row}
            idx = _i(r.get("index"), -1)
            if idx < 0:
                continue
            kinds = []
            for k, sfx in enumerate(KINDS):
                s = sfx.lower()
                hi = _i(r.get("attackdamage_max_" + s))
                if hi <= 0:
                    continue
                kinds.append(dict(kind=k, ranged=3 <= k <= 5, heal=k == 6, min=_i(r.get("attackdamage_min_" + s)),
                                  max=hi, cells=max(1, _i(r.get("cellrange_" + s), 2)),
                                  delay=max(800, _i(r.get("attackdelay_" + s), 2000)),
                                  rc=_i(r.get("resultcode_" + s)),
                                  args=[_i(r.get("resultvalue_%s_%d" % (s, j))) for j in range(1, 8)]))
            _DATA[idx] = dict(idx=idx, name=r.get("name", ""), level=_i(r.get("level")), hp=max(1, _i(r.get("maxhp"))),
                              hp_regen=_i(r.get("hprecovery")), def_min=_i(r.get("defence_min")),
                              def_max=_i(r.get("defence_max")), walk=float(r.get("walkspeed") or 2),
                              run=float(r.get("runspeed") or 5), ai=_i(r.get("aikey")), kinds=kinds,
                              leave_fx=_i(r.get("leaveeffectid")))
    return _DATA


class Servant:
    """Quacks like a GameSession where monster AI and combat need it (pos, ch, dead, defense ...)."""
    style = 0

    def __init__(self, world, owner, idx, oid):
        self.world, self.owner, self.idx, self.oid = world, owner, idx, oid
        self.st = servant_data()[idx]
        x, y = owner.pos
        self.x, self.y = x + 1.5, y
        self.dir = owner.ch.get("dir", 0)
        self.ch = {"id": oid, "map": owner.ch["map"], "hp": self.st["hp"], "mp": 0, "dir": self.dir,
                   "name": self.st["name"]}
        self.dead = False
        self.in_world = True
        self.god = False
        self.last_mi = None
        self.move_dir = None
        self.moving = False
        self.target = None
        self.next_atk = 0.0
        self.last_move_sent = 0.0
        self.last_combat = 0.0
        self.next_regen = 0.0
        self.statuses = {}
        # The owner's client treats its own servant as a "control actor" (FUN_00539920: owner id == local player)
        # and runs its AI itself: the servant window commands (attack / free / call / stop), follow, attack
        # animations. It sends the servant's MOVEs (0x50d0000 with the servant id) and hits (0x600000c); the
        # server only relays and resolves them (GameSession.on_move / on_servant_hit).
        self.client_driven = False
        self.assist = (0, 0.0)                        # the monster its owner's blows sent it to, and when

    # --- what monster AI / mob_hit_player use ---
    @property
    def pos(self):
        return (self.x, self.y)

    def dist(self, x, y):
        return math.hypot(self.x - x, self.y - y)

    def god_hidden(self):
        return False

    def defense(self):
        return (self.st["def_min"] + self.st["def_max"]) / 2.0

    def add_status(self, sid, ms, opts=None):
        pass

    def die(self):
        self.world.servant_remove(self, died=True)

    def appear(self):
        from .world import moveinfo, ST_STAND
        mi = self.last_mi or moveinfo(self.x, self.y, ST_STAND, self.dir, style=self.style)
        return (struct.pack("<IIHHiI", self.owner.ch["id"], self.oid, self.idx, 0, self.ch["hp"], 0) + mi +
                bytes(1) + bytes(8)).ljust(60, b"\0")


class ServantWorldMixin:
    """World methods: summon, AI tick, removal."""

    def summon_servant(self, owner, idx):
        if idx not in servant_data():
            log.warning("%s: unknown servant %d", owner.ch["name"], idx)
            return None
        old = self.servant_of(owner)
        if old:
            self.servant_remove(old)
        sv = Servant(self, owner, idx, self.new_oid())
        sv.client_driven = not getattr(owner, "is_bot", False)       # a bot has no client that could do it
        self.servants[sv.oid] = sv
        mp = self.map(owner.ch["map"])
        for q in self.players_on(mp.id):
            if q.dist(sv.x, sv.y) <= 40:
                q.known.add(sv.oid)
                q.send(0x5190000, sv.appear())
        log.info("%s summoned %s (%d) HP %d", owner.ch["name"], sv.st["name"], idx, sv.ch["hp"])
        return sv

    def servant_of(self, owner):
        for sv in self.servants.values():
            if sv.owner is owner and not getattr(sv, "is_pet", False):
                return sv
        return None

    def servant_carry(self, owner):
        """The owner's client loads a map (another one or the same again): the creature goes along, with the HP it has.  The
        client throws away every actor when it loads, so it is told of it anew once hold_until is over (visibility tick)."""
        sv = self.servant_of(owner)
        if not sv or sv.dead:
            return
        for q in self.players.values():
            if q is not owner and sv.oid in getattr(q, "known", ()):
                q.known.discard(sv.oid)
                q.send(0x50d0005, struct.pack("<I", sv.oid))
        for m in self.map(sv.ch["map"]).monsters.values():
            if m.target == sv.oid:
                m.target = owner.ch["id"]             # goes on after the owner, or home when they are gone (monster_ai)
        sv.ch["map"] = owner.ch["map"]
        ox, oy = owner.pos
        g = WK.grid(sv.ch["map"])
        sv.x, sv.y = next(((x, y) for x, y in ((ox + 1.5, oy), (ox - 1.5, oy), (ox, oy + 1.5), (ox, oy - 1.5))
                           if not g.known or g.line_clear(ox, oy, x, y)), (ox, oy))
        sv.last_mi = sv.move_dir = sv.target = None
        sv.moving = False
        sv.assist = (0, 0.0)

    def servant_assist(self, p, m):
        """The owner hit `m`: a creature left to act freely fights the same one (S->C 0x50f002d, a11ui/servant.cpp; the owner's
        client runs the creature and decides by the command it is under).  A blow that hits several does not pull it off the
        one it is at."""
        sv = self.servant_of(p)
        if not sv or sv.dead or not sv.client_driven or m.dead or p.dist(m.x, m.y) > LEASH:
            return
        now = time.monotonic()
        cur, since = sv.assist
        if cur == m.oid:
            if now - since < 3 or sv.target == m.oid and now - sv.last_combat < 5:
                return                                # on its way, or at it already
        elif m.oid != getattr(p, "last_target", None):
            at = self.map(sv.ch["map"]).monsters.get(cur)
            if at and not at.dead:
                return
        sv.assist = (m.oid, now)
        p.send(0x50f002d, struct.pack("<IIII", m.oid, sv.oid, 0, 0))

    def servant_remove(self, sv, died=False):
        if self.servants.pop(sv.oid, None) is None:
            return
        sv.dead = True
        sv.in_world = False
        mp = self.map(sv.ch["map"])
        if died:
            self.send_kill(mp.id, 0, sv.oid, 0, sv.x, sv.y, style=0)
        for m in mp.monsters.values():
            if m.target == sv.oid:
                m.target = sv.owner.ch["id"] if sv.owner.in_world and not sv.owner.dead else None
        from . import skilleffects as SE
        if died:
            SE._later(2.0, lambda: self.despawn(mp.id, [sv.oid]))
        else:                                         # at once: the owner's panel closes with it, and opens with the name of the next one
            self.despawn(mp.id, [sv.oid])
        if getattr(sv.owner, "pet_actor", None) is sv:
            sv.owner.pet_actor = None
        log.info("%s's %s %s", sv.owner.ch["name"], sv.st["name"], "died" if died else "left")

    def servant_tick(self, now, dt):
        for sv in list(self.servants.values()):
            o = sv.owner
            if sv.dead:
                continue
            if not o.in_world or o.dead or o.ch["map"] != sv.ch["map"] or self.players.get(o.ch["id"]) is not o:
                self.servant_remove(sv)
                continue
            try:
                if getattr(sv, "is_pet", False):
                    from . import pets
                    pets.ai(self, sv, now, dt)
                else:
                    self._servant_ai(sv, now, dt)
            except Exception:
                log.exception("servant ai")

    def _servant_pick_target(self, sv, mp):
        o = sv.owner
        m = mp.monsters.get(sv.target) if sv.target else None
        if m and not m.dead and o.dist(m.x, m.y) <= LEASH:
            return m
        # assist: whatever the owner is fighting
        m = mp.monsters.get(getattr(o, "last_target", None))
        if m and not m.dead and o.dist(m.x, m.y) <= LEASH and time.monotonic() - o.last_combat < 10:
            return m
        # defend: monsters going for the owner (or for the servant), nearest first
        threats = [m for m in mp.monsters.values() if not m.dead and m.target in (o.ch["id"], sv.oid)
                   and o.dist(m.x, m.y) <= GUARD]
        if threats:
            return min(threats, key=lambda m: sv.dist(m.x, m.y))
        return None

    def _servant_ai(self, sv, now, dt):
        from .world import ST_MOVE, ST_STAND, ST_ATTACK, dir_byte
        o = sv.owner
        mp = self.map(sv.ch["map"])
        if now >= sv.next_regen:
            sv.next_regen = now + 3
            if now - sv.last_combat > 5:
                sv.ch["hp"] = min(sv.st["hp"], sv.ch["hp"] + max(1, sv.st["hp"] // 30))
        if sv.client_driven:
            return                                    # the owner's client moves and fights with it
        od = sv.dist(*o.pos)
        if od > TELEPORT:
            sv.x, sv.y = o.pos[0] + 1.5, o.pos[1]
            sv.moving = False
            self.monster_move(mp, sv, sv.x, sv.y, ST_STAND)
            return
        m = self._servant_pick_target(sv, mp)
        sv.target = m.oid if m else None
        if not m:                                     # follow the owner
            if od > FOLLOW + 1.0:
                dx, dy = o.pos[0] - sv.x, o.pos[1] - sv.y
                step = min(od - FOLLOW, sv.st["run"] * 1.2 * dt)
                sv.x += dx / od * step; sv.y += dy / od * step
                sv.dir = dir_byte(dx, dy)
                turned = sv.move_dir is None or abs(((sv.dir - sv.move_dir + 128) & 0xFF) - 128) >= 6
                if not sv.moving or (turned and now - sv.last_move_sent >= 0.4):
                    sv.moving = True
                    sv.last_move_sent = now
                    self.monster_move(mp, sv, sv.x, sv.y, ST_MOVE, speed=sv.st["run"] * 1.2, run=1)
            elif sv.moving:
                sv.moving = False
                self.monster_move(mp, sv, sv.x, sv.y, ST_STAND)
            return
        kinds = [k for k in sv.st["kinds"] if not k["heal"]]
        reach = max([min(8.0, k["cells"] * 0.5) if k["ranged"] else k["cells"] * 0.5 + 0.8 for k in kinds] or [1.5])
        dx, dy = m.x - sv.x, m.y - sv.y
        d = math.hypot(dx, dy)
        if d > reach:
            step = min(d - reach * 0.7, sv.st["run"] * dt)
            sv.x += dx / d * step; sv.y += dy / d * step
            sv.dir = dir_byte(dx, dy)
            turned = sv.move_dir is None or abs(((sv.dir - sv.move_dir + 128) & 0xFF) - 128) >= 6
            if not sv.moving or (turned and now - sv.last_move_sent >= 0.4):
                sv.moving = True
                sv.last_move_sent = now
                self.monster_move(mp, sv, sv.x, sv.y, ST_MOVE, speed=sv.st["run"], run=1)
            return
        if sv.moving:
            sv.moving = False
            if now < sv.next_atk:
                self.monster_move(mp, sv, sv.x, sv.y, ST_STAND)
        if now < sv.next_atk or not kinds:
            return
        usable = [k for k in kinds if d <= (min(8.0, k["cells"] * 0.5) if k["ranged"] else k["cells"] * 0.5 + 0.8) + 0.5]
        k = random.choice(usable or kinds)
        sv.next_atk = now + k["delay"] / 1000.0
        sv.dir = dir_byte(dx, dy)
        sv.last_combat = now
        self.monster_move(mp, sv, sv.x, sv.y, ST_ATTACK, combo=k["kind"])
        dmg = CB.monster_hit(sv, m, k, (k["min"], k["max"]), a11=o.a11()).dmg

        def land():
            if not m.dead and not sv.dead and sv.oid in self.servants:
                self._attack_monster(o, mp, m, False, 1.0, 12, fixed=dmg, attacker_id=sv.oid, aggro_id=sv.oid)
        from . import skilleffects as SE
        if self.mob_projectile(k) and k["args"][0] in SE.remotes():
            SE._later(SE.launch_remote_from(self, mp.id, sv.oid, sv.x, sv.y, k["args"][0], m), land)
        else:
            SE._later(0.35, land)


class ServantSessionMixin:
    """GameSession side of client-driven servants."""
    MOD_HANDLERS = {0x5190002: "on_servant_destroy"}
    MOD_NAMES = {0x5190002: "CQ_SERVANT_DESTROY"}

    async def on_servant_destroy(self, p, f8):
        """C->S 0x5190002, no payload: servant window 'btn_destroy' (unsummon).  Path: UI 0x6acf20 -> command 4
        (0x6acd60) -> servant controller [0xb5ced4] vt+0x20 (0x73eda0) case 4 -> vt+0x1c = 0x73e7c0 sends it.
        Nothing answered it before, so the servant stayed out.  Removing it despawns it (0x50d0005) everywhere."""
        if not self.ch:
            return
        sv = self.server.servant_of(self)
        if sv is None:
            return
        log.info("%s unsummons %s", self.ch["name"], sv.st["name"])
        self.server.servant_remove(sv)

    def own_servant(self, oid):
        sv = self.server.servants.get(oid)
        if sv and sv.owner is self and not sv.dead and getattr(sv, "client_driven", False):
            return sv
        return None

    def servant_client_move(self, sv, p):
        """C->S 0x50d0000 with the servant's id: take the position, relay to everyone else who sees it."""
        _, t, x, y, d = struct.unpack_from("<IIHHB", p, 0)
        sv.x, sv.y, sv.dir = x / 128.0, y / 128.0, d
        sv.last_mi = bytes(p[4:29])
        for q in self.server.players_on(sv.ch["map"]):
            if q is not self and sv.oid in getattr(q, "known", ()):
                q.send(0x50d0000, bytes(p))

    async def on_servant_hit(self, p, f8):
        """C->S 0x600000c (FUN_0052e030 "Send Servant Hit"): +0 u32 servant id, +4 u32 target id, +8..+0xc u8
        attack details, +0xd u8 attack kind (servant.csv Melee 0 .. Special_Range 5, Heal 6), +0xf u8 counter.
        Sent by the owner's client when its servant's attack connects."""
        if not self.ch or len(p) < 14:
            return
        sid, tgt = struct.unpack_from("<II", p, 0)
        sv = self.own_servant(sid)
        if not sv:
            return
        self.on_first_step()
        now = time.monotonic()
        kinds = sv.st["kinds"]
        k = next((k for k in kinds if k["kind"] == p[0xd]), None) or next((k for k in kinds if not k["heal"]), None)
        if not k or now < sv.next_atk:
            return
        sv.next_atk = now + k["delay"] / 1000.0 * 0.6        # the client paces the swings; only stop floods
        sv.last_combat = now
        if k["heal"]:
            o = self.ch
            o["hp"] = min(self.max_hp(), o["hp"] + random.randint(k["min"], max(k["min"], k["max"])))
            self.send_points()
            return
        mp = self.server.map(sv.ch["map"])
        m = mp.monsters.get(tgt)
        if not m or m.dead or math.hypot(m.x - sv.x, m.y - sv.y) > 16:
            return
        sv.target = m.oid
        dmg = CB.monster_hit(sv, m, k, (k["min"], k["max"]), a11=self.a11()).dmg
        self.server._attack_monster(self, mp, m, False, 1.0, 16, fixed=dmg, attacker_id=sv.oid, aggro_id=sv.oid)
