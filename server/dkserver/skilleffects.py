"""Skill results and timed statuses (buffs / debuffs).

A cast (0x5150008 -> 0x6040000 per combo step) picks one row of the skill's combo table
(skills.Skill.row) and that row's ResultCode says what the hit does.  Codes seen in data/share/skill:

  1 00 0xyy  damage, Arg3 = flat bonus damage.  x = shape:
             1 single target, 2 area round the caster (Arg1 = radius in 1/128 tiles),
             3 area round the target (Arg1 radius), 4 single + debuff, 5 area + debuff.
             Debuff (when present): Arg4 chance %, Arg5 status, Arg6 ms.
  2 00 0xyy  heal: 1/2 heal self by Arg1, 201 area heal (Arg1 radius, Arg2 amount), 301 cure debuffs
  3 00 000y  ranged / magic damage: Arg1 projectile, Arg2 area radius round the target (0 = single),
             Arg3 chance, Arg4 flat bonus damage, Arg5..7 debuff chance / status / ms
  4 00 0xyy  status: 2 debuff target, 3 buff self (Arg1 chance, Arg2 status, Arg3 ms),
             101 area buff (Arg1 radius, Arg2 chance, Arg3 status, Arg4 ms) on the caster and party,
             103 / 201 area debuff on monsters (same args), 5 dispel
  5 00 000y  summon (servants: see the Pets and Summon AI work)

Statuses come from status.csv (skills.statuses()).  The local PC's buff bar is driven by
S->C 0x5180000 +0 u16 status, +4 u32 length in ms, +8 u32 end on the client's clock (insert) and 0x5180001 +0 u16 status
(delete).  The client never removes one itself: past its end it reports C->S 0x5180004 every frame (0x746280, list check
0x6143e0) until the server deletes it.
"""
import logging, math, random, struct, time

from . import combat as CB
from . import conditions as CO
from . import items as I
from . import party as PA
from . import transup as TU
from .net import now_ms
from .skills import skills, statuses

log = logging.getLogger("skills")

# skill index -> tiles the caster travels before the hit lands (centre of the area effect)
LEAP = {83: 1.8, 2021: 2.5}      # Jumping Crash (AK), Leap Attack (Half Bagi — impact at Great Falchion tip)
# skill index -> extra forward offset (tiles along heading) for ResultEffectID anchor so the ground
# crack aligns with the weapon impact in front of the landed model (jumpingcrash_boom adds 1.0 via startposition 0 0 -1)
FX_FORWARD = {83: 0.5}
AROUND = 3000005      # a repeating area of a skill one casts on oneself: with this code it burns round the caster and goes where the caster goes
#                       (Dead Spark's "flame on the body", Blowoffury's shield, Dark Soul); 3000006 stays where it was cast (Protection Sanctuary)
TOUCH = 0.25          # seconds between two looks at who touches such a flame
TILE = 128.0          # Arg radii are in 1/128 tile units (Jumping Crash 384 = 3 tiles, Distance 4)

# option codes that change server-side numbers (status.csv / passive skill rows)
PCT = {"DAMAGE_PHYSICAL_MUL", "DAMAGE_MAGICAL_MUL", "DEFENSE_MUL", "HP_MAX_MUL", "MP_MAX_MUL",
       "SPEED_MOVE_MUL", "SPEED_ATTACK_MUL"}


# Weapon masteries only count with the right weapon (itemweapon.csv Code: 1 sword, 2 great sword, 4 lance,
# 5 polearm, 6 club, 7 hammer, 8 axe, 9 great axe, 10 bow, 11 crossbow, 14 shield).
MASTERY_WEAPON = {"swordmastery": {1, 2}, "macemastery": {6, 7}, "axemastery": {8, 9},
                  "twohandmastery": {2, 4, 5, 7, 9}, "bowmastery": {10}, "crossmastery": {11},
                  "dualmastery": "dual", "shieldmastery": "shield"}


def wielded(ch):
    """(main weapon code or None, has shield, dual wielding) from the equipped suit."""
    from .gamedata import data
    from . import items as I
    codes = {}
    for pos, it in ch.get("suit", []):
        if pos in (4, 5):
            w = data().weapons.get(I.norm(it)["i"])
            if w:
                codes[pos] = w.get("code")
    off = codes.get(5)
    return codes.get(4), off == 14, off is not None and off != 14


class StatusMixin:
    """Timed statuses and passive-skill options for a GameSession."""

    @property
    def statuses(self):
        """status id -> expire time (monotonic); created on first use."""
        return self.__dict__.setdefault("_statuses", {})

    # ---- stat modifiers ----
    def passive_opts(self):
        """Options of learned MASTERY / PASSIVE skills (cached until the skill list changes)."""
        ch = self.ch
        known = (repr(ch.get("skills")), [(p, repr(it)) for p, it in ch.get("suit") or () if p == 4 or p == 5])     # asked for thousands of times a second
        cache = self.__dict__.get("_passive_cache")
        if not cache or cache[0] != known:
            S = skills().by_idx
            main, shield, dual = wielded(ch)
            out, self._hellion = [], 0
            for idx, lv in ch.get("skills", []):
                sk = S.get(idx)
                if not (sk and sk.passive and lv in sk.levels):
                    continue
                need = next((v for k, v in MASTERY_WEAPON.items() if k in sk.file), None)
                if need == "dual" and not dual or need == "shield" and not shield or                         isinstance(need, set) and main not in need:
                    continue
                out += sk.levels[lv]["opts"]
                if "ofthehellion" in sk.file.lower().replace(" ", ""): self._hellion += sum(v for c, v in sk.levels[lv]["opts"] if c == "DEFENSE_MIN_ADD")
            total = {}
            for c, v in out: total[c] = total.get(c, 0) + v
            cache = self.__dict__["_passive_cache"] = (known, out, total)
        return cache[1]

    def passive_sum(self, code):
        """What the passive skills add to one option."""
        self.passive_opts(); return self.__dict__["_passive_cache"][2].get(code, 0)

    def hellion_defence(self):
        """Defence of the level 200 "of the Hellion" passives: A11 points, see combat.armour."""
        self.passive_opts(); return self._hellion

    def gear_opts(self):
        """Option totals of the worn items that count (cached until the suit, the stats or the level change)."""
        return self._gear()[1]

    def fit_gear(self):
        """[(position, item)] of the worn items the character has the level and the stats for."""
        snap = self.__dict__.get("_snap")
        return snap[1] if snap else self._gear()[2]

    def _gear(self):
        buffs = {k: self.mod("STAT_%s_ADD" % k.upper(), gear=False) for k in I.STATS}; riding = bool(getattr(self, "riding", False))
        key = (self.ch.get("level"), [self.ch.get(k) for k in I.STATS], buffs, riding, repr(self.ch.get("suit")))
        cache = self.__dict__.get("_gear_cache")
        if not cache or cache[0] != key:
            cache = self.__dict__["_gear_cache"] = (key, I.worn_options(self.ch, buffs, riding), I.fit_gear(self.ch, buffs, riding)[0])
        return cache

    def mod(self, code, gear=True):
        """Sum of an option over active statuses, learned passive skills and worn gear."""
        snap = self.__dict__.get("_snap")
        if snap and gear: return snap[0].get(code, 0)
        total = self.passive_sum(code)
        if gear and (not code.startswith("PC_DAMAGE_") or getattr(self, "arena", None)):       # "takes effect only while in DK Square"
            total += self.gear_opts().get(code, 0)
        st = statuses().by_idx
        own = self.__dict__.get("_status_opts", {})
        for sid in self.statuses:
            total += sum(v for c, v in (own.get(sid) or st.get(sid, {}).get("opts", ())) if c == code) * CO.stacks(self, sid)
        return total

    def snapshot(self):
        """({option: what mod() gives for it}, fit_gear()): a blow asks for some forty options, combat.still() looks them all up at once."""
        gear, out = self._gear(), {}; arena = getattr(self, "arena", None)
        for c, v in gear[1].items():
            if arena or not c.startswith("PC_DAMAGE_"): out[c] = v
        for c, v in self.passive_opts(): out[c] = out.get(c, 0) + v
        st, own = statuses().by_idx, self.__dict__.get("_status_opts", {})
        for sid in self.statuses:
            n = CO.stacks(self, sid)
            for c, v in own.get(sid) or st.get(sid, {}).get("opts", ()): out[c] = out.get(c, 0) + v * n
        return out, gear[2]

    # ---- buff bar ----
    def add_status(self, sid, ms, opts=None):
        """opts = [(code, value)] to use instead of the status.csv row's (a burn scaled to the hit that caused it).
        False when it cannot be added: unknown, or piled up to its most already (conditions.make_room)."""
        if sid not in statuses().by_idx:
            log.warning("unknown status %d", sid)
            return False
        n = CO.make_room(self, sid, self._replaced)
        if not n: return False
        if sid not in self.statuses: CO.show(getattr(self, "server", None), self, sid, True)
        self.__dict__.setdefault("_status_opts", {})[sid] = opts
        self.statuses[sid] = time.monotonic() + ms / 1000.0
        self.send(0x5180000, struct.pack("<HHII", sid, n, ms, (now_ms() + ms) & 0xFFFFFFFF) + bytes(16))     # +2: a11ui/icons.cpp
        log.info("%s status +%d for %.1fs", self.ch["name"], sid, ms / 1000.0)
        self.send_points()
        TU.changed(self, sid)
        o = CO.opts(sid)
        if o.get("ACTION_SLEEP"): CO.slept(self, sid)
        if o.get("ACTION_INVISIBLE") and getattr(self, "server", None): CO.vanish(self.server, self)

    def remove_status(self, sid, quiet=False):
        if self.statuses.pop(sid, None) is not None:
            (getattr(self, "stacks", None) or {}).pop(sid, None); CO.show(getattr(self, "server", None), self, sid, False)
            self.send(0x5180001, struct.pack("<HHII", sid, 0, 0, 0) + bytes(16))
            self.ch["hp"] = min(self.ch["hp"], self.max_hp())
            self.ch["mp"] = min(self.ch["mp"], self.max_mp())
            self.send_points()
            if not quiet: TU.changed(self, sid)

    def _replaced(self, sid):
        """Another status with the same icon comes: the client takes this one off by itself."""
        self.statuses.pop(sid, None); (getattr(self, "stacks", None) or {}).pop(sid, None); self.__dict__.get("_status_opts", {}).pop(sid, None)
        CO.show(getattr(self, "server", None), self, sid, False); TU.changed(self, sid)

    def drop_over(self):
        """The client says one is over (0x5180004); clocks differ by some ms."""
        now = time.monotonic() + 0.25
        for sid in [s for s, t in self.statuses.items() if now >= t]: self.remove_status(sid)

    def clear_debuffs(self):
        for sid in list(self.statuses):
            if CO.harms(sid):
                self.remove_status(sid)

    def status_tick(self, now):
        """Expire statuses; damage / healing over time every 2 s."""
        # passive HP_RECOVERY_ADD / HP_DECREASE_ADD (learned skills) tick even without an active status
        dot = ("HP_RECOVERY_ADD", "HP_DECREASE_ADD", "HP_DECREASERATE_MUL", "MP_DECREASE_ADD")
        if not self.statuses and not any(c in dot for c, v in self.passive_opts()) and                 not any(self.gear_opts().get(c) for c in dot):
            return
        for sid, exp in list(self.statuses.items()):
            if now >= exp:
                self.remove_status(sid)
        if now >= getattr(self, "_next_dot", 0):
            self._next_dot = now + 2
            hp, mp = CO.flow(self)
            if (hp or mp) and not self.dead:
                a, b = self.ch["hp"], self.ch["mp"]
                self.ch["hp"] = max(1, min(self.max_hp(), int(round(a + hp)))); self.ch["mp"] = max(0, min(self.max_mp(), int(round(b + mp))))
                if (a, b) != (self.ch["hp"], self.ch["mp"]): self.send_points()
            from . import itembuffs
            itembuffs.tick(self)


# ---------- monsters ----------

monster_mod = CO.mod


def monster_status_tick(world, mp, m, now):
    """Expire a monster's debuffs and apply poison / bleed ticks (HP_DECREASE_ADD) every 2 s."""
    st = getattr(m, "statuses", None)
    if not st or m.dead:
        return
    for sid, exp in list(st.items()):
        if now >= exp: CO.drop_monster(world, m, sid)
    if now >= getattr(m, "_next_dot", 0):
        m._next_dot = now + 2
        heal = monster_mod(m, "MONSTER_HEAL_HP_MAX_MUL")          # Ellonom's evangelist draws strength from the pattern
        if heal > 0:
            m.hp = min(m.st["hp"], m.hp + m.st["hp"] * heal // 100)
        src = world.players.get(getattr(m, "dot_owner", 0))
        d = CO.bleed(world, src, m)
        if d > 0:
            if src and src.ch["map"] == mp.id:
                world._attack_monster(src, mp, m, False, 1.0, 99, fixed=d)


# ---------- casting ----------

def play_effect(world, p, fx, x, y, heading=0):
    """S->C 0x6030006 NotifySkillEffect (handler 0x537d60): plays a combo row's ResultEffectID/SceneID at a map
    position.  +0 u16 EffectID, +2 u16 SceneID, +4 u32 start clock, +8 u32 end clock (client ms clock, the
    one in header field8 = net.now_ms), +0xc u16 x*128, +0xe u16 y*128, +0x10 u8 dir (decoded by 0x4f5410).
    `dir` rotates the effect's local startposition (e.g. jumpingcrash_boom's `0 0 -1` -> +1.0 tile forward)."""
    eid, sid, ms = fx
    if not eid or not sid:
        return
    t = now_ms()
    pl = struct.pack("<HHIIHHB", eid, sid, t, (t + max(300, ms or 1000)) & 0xFFFFFFFF,
                     int(x * 128) & 0xFFFF, int(y * 128) & 0xFFFF, int(heading) & 0xFF) + bytes(7)
    world.combat_broadcast(p.ch["map"], p.ch["id"], 0, 0x6030006, pl, x, y)


_remotes = None


def remotes():
    """data/share/creature/remote.csv: projectile id -> flight effect, MoveSpeed, MaxDistance, rc = ResultType: how its hit counts."""
    global _remotes
    if _remotes is None:
        import csv, os
        from .skills import DIR
        _remotes = {}
        p = os.path.join(DIR, "..", "creature", "remote.csv")
        for r in csv.reader(open(p, encoding="cp949", errors="replace")):
            if r and r[0].isdigit():
                _remotes[int(r[0])] = dict(eid=int(r[1] or 0), sid=int(r[2] or 0), life=int(r[3] or 0), speed=float(r[7] or 20), rc=int(r[5] or 0),
                                           maxdist=float(r[6] or 15),
                                           hitcycle=int(r[17] or 0) if len(r) > 17 and r[17].strip().isdigit() else 0)
    return _remotes


def launch_remote(world, p, rid, target):
    """S->C 0x6020000 "New Enter : Remote" (handler 0x539330, factory 0x522c50): a projectile actor.
    +0x10 u32 owner, +0x14 u32 new actor id, +0x18 u16 remote.csv index, +0x1a u8, +0x1b u8, +0x1c u32 target,
    +0x20 MoveInfo (read by the projectile class's init 0x53e1f0):
      +0 u32 clock, +4 u16 x*128, +6 u16 y*128, +8 u8 heading, +0xb u8 STATE 4 (= projectile, 0x522ae0),
      +0xc u16 0, +0xe u16 dest x*128, +0x10 u16 dest y*128, +0x12 u8 heading,
      +0x14 u16 height, +0x16 u16 speed*128 (tiles/s), +0x18 u32 target id.
    The flight starts at the owner actor (or +4 when the owner is unknown) and heads for +0xe/+0x10:
    the direction is normalize(dest - start), the heading byte is not used for it.  (Leaving +0xe zero
    sent Ice Bolt toward map origin, which looked like a random direction.)"""
    return launch_remote_from(world, p.ch["map"], p.ch["id"], p.pos[0], p.pos[1], rid, target)


def launch_remote_from(world, map_id, owner, x, y, rid, target):
    """launch_remote for any shooter (monsters too).  target: a monster (x, y, oid) or a player session."""
    from .world import dir_byte
    import math
    if hasattr(target, "pos"):
        (tx, ty), toid = target.pos, target.ch["id"]
    else:
        tx, ty, toid = target.x, target.y, target.oid
    # remote.csv MoveSpeed (Ice Bolt 30, arrows 20) read as half-tiles per second: fast but visible
    rm = remotes().get(rid, {})
    speed = max(4.0, rm.get("speed", 20) / 2.0)
    # The client flies the projectile for exactly EffectTime (remote.csv; arrow 700 ms, bolt 560 ms) and
    # then removes it (end point = start + dir * speed * EffectTime in 0x53e1f0).  At half speed a far
    # shot vanished half way (arrow 10 t/s * 0.7 s = 7 tiles of a 14-tile MaxDistance), so speed up just
    # enough to arrive in ~85% of the lifetime; near shots keep the slower, visible flight.
    life_s = rm.get("life", 0) / 1000.0
    if life_s > 0:
        speed = min(400.0, max(speed, math.hypot(tx - x, ty - y) / (life_s * 0.85)))   # u16 *128 field
    t = (now_ms() + 60) & 0xFFFFFFFF
    hd = dir_byte(tx - x, ty - y)
    mi = struct.pack("<IHHBBBB", t, int(x * 128) & 0xFFFF, int(y * 128) & 0xFFFF, hd, 0, 0, 4) +         struct.pack("<HHHBBHHI", 0, int(tx * 128) & 0xFFFF, int(ty * 128) & 0xFFFF, hd, 0,
                    0, int(speed * 128) & 0xFFFF, toid)
    rid_oid = world.new_oid()
    remotes_map = getattr(world, "active_remotes", None)
    if isinstance(remotes_map, dict):
        now = time.monotonic()
        if len(remotes_map) > 256:
            world.active_remotes = remotes_map = {k: v for k, v in remotes_map.items() if now - v[1] < 60.0}
        remotes_map[rid_oid] = (map_id, now)
    pl = struct.pack("<IIHBBI", owner, rid_oid, rid, 0, 0, toid) + mi + bytes(8)
    world.combat_broadcast(map_id, owner, toid, 0x6020000, pl, x, y)
    return min(1.5, math.hypot(tx - x, ty - y) / speed)


def _later(delay, fn):
    import asyncio
    try:
        asyncio.get_running_loop().call_later(delay, fn)
    except RuntimeError:
        fn()


def enemies(world, p, x, y, r, tgt=0):
    """Players an area skill of p reaches: the other army in a DK Square battle; elsewhere, where players may fight at all, only
    the one aimed at and those p is fighting with already."""
    from . import duel as DU, square as SQ
    from .gamedata import data
    out, now = [], time.monotonic()
    pvp = data().maps.get(p.ch["map"], {}).get("pvp")
    for q in list(getattr(world, "players", {}).values()):
        if q is p or not q.ch or q.ch["map"] != p.ch["map"] or not q.in_world or q.dead or getattr(q, "god", False) or not _in_radius(q.pos[0], q.pos[1], x, y, r): continue
        f = DU.fighting(p, q) or SQ.foes(p, q)
        if f or f is None and pvp and not PA.same(p, q) and (q.ch["id"] == tgt or now - q.__dict__.get("_fought", {}).get(p.ch["id"], -99) < 30):
            out.append(q)
    return out


def _in_radius(x, y, cx, cy, r):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


KNOCKBACK = (418, 513, 514)


def strikes(sk):
    """Is this skill an attack: does any of its steps damage or weaken an enemy (apply() below)?"""
    if sk.passive:
        return False
    codes = {_does(r) for lv in sk.levels for step in range(8) for r in [sk.row(lv, step)] if r}
    return any(c // 1000000 in (1, 3) or c // 1000000 == 4 and c % 1000000 in (2, 103, 201, 202) for c in codes) or not sk.rows


def _does(row):
    """The result code of a row; of a projectile that helps or weakens instead of striking (Shield Field), the code of what it does."""
    rc = row[0]; own = remotes().get(row[1][0], {}).get("rc", 0) if rc // 1000000 == 3 else 0
    return own if own // 1000000 == 4 else rc


def _burn(world, p, sk, rm, r, blow, foes):
    """A repeating area that goes with its caster: whoever touches it is hit at once, and again every HitCycle while still in it."""
    n = max(1, math.ceil(rm["hitcycle"] / 1000.0 / TOUCH)); ticks = max(1, rm["life"] // rm["hitcycle"]) * n
    here, last, gone = p.ch["map"], {}, []

    def look(i):
        if gone or p.ch is None or p.ch["map"] != here or p.dead: gone.append(1); return
        hits = 0
        for v in foes(*p.pos, r):
            k = v.ch["id"] if hasattr(v, "pos") else v.oid
            if i - last.get(k, -n) >= n: last[k] = i; blow(v); hits += 1
        if hits: log.info("%s %s burns %d (%d/%d)", p.ch["name"], sk.file, hits, i + 1, ticks)
    for i in range(ticks): _later(0.3 + i * rm["hitcycle"] / 1000.0 / n, lambda i=i: look(i))


def _pulse(world, p, mp, rc, a, x, y, tgt):
    """One beat of an area that helps the party (4000101) or weakens enemies (4000202).  a = Arg1..: projectile, radius, chance, status, ms"""
    r = max(1.5, a[1] / TILE)
    if not CO.harms(a[3]):
        who = [q for q in PA.near(world, p, x, y, r) if random.randint(1, 100) <= max(1, a[2])]
        for q in who: q.add_status(a[3], a[4])
        return len(who)
    who = [m for m in list(mp.monsters.values()) if not m.dead and not m.team and _in_radius(m.x, m.y, x, y, r)] + enemies(world, p, x, y, r, tgt)
    return sum(1 for v in who if CO.put(world, p, v, a[3], a[4], a[2]))


def apply(world, p, sk, lvl, step, tgt, cx, cy, heading=None):
    """Resolve one combo step of a cast.  p = caster session, tgt = target id from 0x5150008,
    (cx, cy) = where the step lands (0x6040000 x/y), heading = caster facing byte (0..255)."""
    import math
    row = sk.row(lvl, step)
    if heading is None:
        heading = p.ch.get("dir", 0) if getattr(p, "ch", None) else 0
    if not row:
        # no result on this step (wind-up), or a skill without combo data: a plain hit on step 1
        if step <= 1 and tgt and tgt != p.ch["id"] and not sk.rows:
            world.player_attack(p, tgt, reach=max(4, sk.distance + 2), blow=(p.main_kind(), None, 0))
        raw = sk.rows.get(sk.combo_index(lvl, step))
        if raw and raw[2][0]:                                     # Earth Eruption: the first step does nothing but show it
            m = world.map(p.ch["map"]).monsters.get(tgt) if tgt else None
            play_effect(world, p, raw[2], *((m.x, m.y) if m and not m.dead else (cx, cy)), heading=heading)
        return
    rc, a, fx = row
    fam, sub = rc // 1000000, rc % 1000000
    if sk.idx == 1906 and fam == 4 and step <= 1:                # Devil's Promise: A11's first five levels only list its buff
        p.skill_ready(getattr(p, "last_cast", 0))
    if fam == 4 and sub == 103 and a[3] == 0 and a[2] > 0:
        # Evil Cry lv2+ step 2 is coded "area debuff" but carries its neighbours' area-damage args
        # (radius 768, 100, bonus 1267.., 0 ms: a debuff that lasts 0 ms is no debuff): it is the cry's second hit
        rc, fam, sub = 1000310, 1, 310
    mp = world.map(p.ch["map"])
    target = mp.monsters.get(tgt) if tgt else None
    if target and target.dead:
        target = None
    reach = max(4, sk.distance + 3)

    # which attack value and element the blow has: its own code says it, for a projectile the one of remote.csv (combat.process)
    kind, el = CB.process(remotes().get(a[0], {}).get("rc", 0) if fam == 3 else rc)
    if rc == 5000003: kind = "max"                                # Fury Explosion: the better of the two attack values
    pct = a[2] if fam == 3 else a[1] if fam == 1 or rc == 5000003 else 0
    rate, part = CB.pc_rate(sk, lvl, step), CB.share(sk, lvl, step)
    # the first steps of some A11 skills only show their projectile (Curse Circle 0 %, 0 points): nobody is hit by them
    show = fam == 3 and el and not pct and not a[3] and not a[5]
    shove = fam == 1 and sub in KNOCKBACK
    tgt_pc = world.players.get(tgt) if tgt and not target else None

    def hit(m, add, debuff=None, fx_each=True):
        if m.dead or p.dist(m.x, m.y) > max(reach, 12) + 4:
            return
        if fx_each:
            play_effect(world, p, fx, m.x, m.y, heading=heading)
        world._attack_monster(p, mp, m, False, part, reach, add=add, blow=(kind, el, pct))
        if debuff and not m.dead and debuff[1]:
            CO.put(world, p, m, debuff[1], debuff[2], debuff[0])
        if shove: CO.knock(world, p, m)

    def hit_pc(q, add, debuff=None):
        """the same on a player one may fight"""
        world.player_attack(p, q.ch["id"], reach=99, mult=part, add=add, blow=(kind, el, pct, rate))
        if debuff and debuff[1] and not q.dead and q.ch["hp"] > 0: CO.put(world, p, q, debuff[1], debuff[2], debuff[0])

    def area(x, y, r, add, debuff=None):
        # an area skill's result effect is one ground effect at the centre (Jumping Crash's crack, Fire Fury)
        fx_x, fx_y = x, y
        fwd = FX_FORWARD.get(sk.idx, 0.0)
        if fwd:
            ang = (int(heading) & 0xFF) / 256.0 * 2.0 * math.pi
            fx_x += -math.sin(ang) * fwd
            fx_y += -math.cos(ang) * fwd
        play_effect(world, p, fx, fx_x, fx_y, heading=heading)
        n = 0
        for m in list(mp.monsters.values()):
            if not m.dead and _in_radius(m.x, m.y, x, y, r):
                hit(m, add, debuff, fx_each=False)
                n += 1
        for q in enemies(world, p, x, y, r, tgt):
            hit_pc(q, add, debuff); n += 1
        return n

    def foe():
        """the player aimed at, when p may fight them"""
        return tgt_pc if tgt_pc and tgt_pc is not p and tgt_pc in enemies(world, p, tgt_pc.pos[0], tgt_pc.pos[1], 1, tgt) else None

    if fam == 1:
        shape = sub // 100
        deb = (a[3], a[4], a[5]) if a[4] else None
        if shape in (2, 5):
            n = area(cx, cy, max(1.5, a[0] / TILE), a[2], deb)
        elif shape == 3:
            x, y = (target.x, target.y) if target else tgt_pc.pos if foe() else (cx, cy)
            n = area(x, y, max(1.5, a[0] / TILE), a[2], deb)
        elif target:
            hit(target, a[2], deb)
            n = 1
        elif foe() and p.dist(*tgt_pc.pos) <= reach:
            hit_pc(tgt_pc, a[2], deb); n = 1
        else:
            n = 0
        log.info("%s %s lv%d step %d rc %d -> %d hit", p.ch["name"], sk.file, lvl, step, rc, n)
    elif fam == 3:
        # Arg1 projectile (remote.csv), Arg2 area radius round the target (0 = single; Chain Lightning 460),
        # Arg3 chance, Arg4 damage, Arg5..7 debuff chance / status / ms (Ice Wave 100 / 2041 / 3000)
        deb = (a[4], a[5], a[6]) if a[5] else None
        is_area = sub % 100 >= 5 or a[1] > 0

        def land():
            if show: return
            if is_area:
                x, y = (target.x, target.y) if target else tgt_pc.pos if foe() else (cx, cy)
                n = area(x, y, max(1.5, a[1] / TILE), a[3], deb)
            elif target:
                hit(target, a[3], deb, fx_each=not flying)
                n = 1
            elif foe() and p.dist(*tgt_pc.pos) <= max(reach, 12) + 4:
                hit_pc(tgt_pc, a[3], deb); n = 1
            else:
                n = 0
            log.info("%s %s lv%d step %d rc %d -> %d hit", p.ch["name"], sk.file, lvl, step, rc, n)

        rm = remotes().get(a[0], {})
        aim = target or foe()
        if rm.get("eid") and not rm["speed"] and not any(a[1:7]):
            # an object that stands still and has no numbers is only the picture (Dark Avatar, Beristo, Ternalan): it stands where the caster
            # stands, turned as the caster is; the next row's invisible object does the harm.  Sent as a projectile it flew off and out of sight
            return play_effect(world, p, (rm["eid"], rm["sid"], rm["life"]), cx, cy, heading=heading)
        flying = bool(aim and rm and rm["eid"] and rm["speed"])
        if rm.get("hitcycle") and is_area and not show:
            # a standing remote (Fire Fury's pillar: no flight effect, EffectTime 4000, HitCycle 500):
            # the area is hit every HitCycle ms for the remote's life, centred where it was cast
            alone = sk.on_self()                         # whatever else is chosen, such a skill is about its caster
            x, y = (target.x, target.y) if target and not alone else (cx, cy)
            r = max(1.5, a[1] / TILE)
            play_effect(world, p, fx, x, y)
            if flying and not alone:
                launch_remote(world, p, a[0], aim)      # remotes with their own visual (storms, waves)
            elif rm["eid"]:                              # nobody to fly to: it stands where it was cast
                play_effect(world, p, (rm["eid"], rm["sid"], rm["life"]), x, y, heading=heading)
            if alone and rc == AROUND:
                def foes(x, y, r): return [m for m in list(mp.monsters.values()) if not m.dead and _in_radius(m.x, m.y, x, y, r)] + enemies(world, p, x, y, r, tgt)
                return _burn(world, p, sk, rm, r, lambda v: hit_pc(v, a[3], deb) if hasattr(v, "pos") else hit(v, a[3], deb, fx_each=False), foes)
            cyc = rm["hitcycle"] / 1000.0
            ticks = max(1, rm["life"] // rm["hitcycle"])

            def tick(i):
                if p.ch is None or p.ch["map"] != mp.id:
                    return
                if rm["rc"] // 1000000 == 4:
                    return log.info("%s %s beat %d/%d -> %d", p.ch["name"], sk.file, i + 1, ticks, _pulse(world, p, mp, rc, a, x, y, tgt))
                n = sum(1 for m in list(mp.monsters.values())
                        if not m.dead and _in_radius(m.x, m.y, x, y, r) and (hit(m, a[3], deb, fx_each=False) or True))
                n += sum(1 for q in enemies(world, p, x, y, r, tgt) if hit_pc(q, a[3], deb) or True)
                log.info("%s %s tick %d/%d -> %d hit", p.ch["name"], sk.file, i + 1, ticks, n)
            for i in range(ticks):
                _later(0.3 + i * cyc, lambda i=i: tick(i))
        elif flying:
            _later(launch_remote(world, p, a[0], aim), land)
        else:
            land()
    elif fam == 2:
        _heal(world, p, sk, sub, a, fx, tgt_pc)
    elif fam == 4:
        _status(world, p, sk, rc, a, fx, target, tgt_pc, foe(), cx, cy, tgt, heading)
        log.info("%s %s lv%d rc %d args %s", p.ch["name"], sk.file, lvl, rc, a)
    elif rc == 5000003:                                          # Fury Explosion: the summoned creature blows up
        sv = world.servant_of(p)
        if not sv:
            return p.sys_msg("You have no summoned creature to blow up.") if step <= 1 else None
        n = area(sv.x, sv.y, max(1.5, a[0] / TILE), a[2], (a[3], a[4], a[5]) if a[4] else None)
        if sk.row(lvl, step + 1) is None or sk.row(lvl, step + 1)[0] != rc or step >= _steps(sk, lvl): world.servant_remove(sv, died=True)
        log.info("%s %s lv%d blew up %s -> %d hit", p.ch["name"], sk.file, lvl, sv.st["name"], n)
    elif rc == 5100001:
        if not p.__dict__.get("_totem_at") or time.monotonic() - p._totem_at > 1:
            p._totem_at = time.monotonic(); CO.call_totem(world, p, a[0], *p.pos); play_effect(world, p, fx, *p.pos)
    elif fam == 5:
        world.summon_servant(p, a[0])
    elif rc == 6100001:                                          # Devil's Promise: the last skill is ready again
        p.skill_ready(getattr(p, "last_cast", 0)); play_effect(world, p, fx, *p.pos)
    elif rc == 7000001:
        p.add_status(a[3], a[5]); play_effect(world, p, fx, *p.pos)
    elif rc == 7000002:                                          # Shadow Catch
        play_effect(world, p, fx, *p.pos)
        for q in world.players_on(p.ch["map"]):
            if CO.hidden(q) and not PA.same(p, q) and p.dist(*q.pos) <= a[0] / TILE: CO.reveal(q)
    elif rc in (7000003, 7000004):                               # sleep
        wide = rc == 7000004
        x, y = (target.x, target.y) if target else tgt_pc.pos if foe() else (cx, cy)
        vic = [m for m in list(mp.monsters.values()) if not m.dead and not m.team and _in_radius(m.x, m.y, x, y, a[0] / TILE)] + enemies(world, p, x, y, a[0] / TILE, tgt) \
            if wide else [v for v in (target, foe()) if v]
        play_effect(world, p, fx, x, y)
        n = 0
        for v in vic:
            if a[4] and CO.put(world, p, v, a[4], a[5], a[3]): CO.slept(v, a[4]); n += 1
        log.info("%s %s lv%d rc %d -> %d asleep", p.ch["name"], sk.file, lvl, rc, n)
    elif rc in CO.CLEANSE:
        wake, free = CO.CLEANSE[rc]
        who = PA.near(world, p, p.pos[0], p.pos[1], a[0] / TILE) if rc == 7000008 else [tgt_pc if tgt_pc and not foe() else p]
        for q in who:
            play_effect(world, p, fx, *q.pos)
            if random.randint(1, 100) <= max(1, a[1]): CO.cleanse(world, q, (a[4],), max(1, a[5]), wake, free)


def _steps(sk, lvl):
    """the last combo step of a level that has a result"""
    lv = sk.levels.get(lvl, {}); n = max(1, (lv.get("end") or lv.get("combo", 1)) - lv.get("combo", 1) + 1)
    return max((s for s in range(1, n + 1) if sk.row(lvl, s)), default=1)


def _heal(world, p, sk, sub, a, fx, tgt_pc):
    """2 000 0xx: (Arg1 or, for the party ones, Arg2) + spirit x the next argument / 100 (A9 HP.cpp, PartyHP.cpp)."""
    friend = tgt_pc if tgt_pc and not enemies(world, p, tgt_pc.pos[0], tgt_pc.pos[1], 1, tgt_pc.ch["id"]) else None
    spr = p.stat("spr") if hasattr(p, "stat") else 0
    if sub == 301:
        if friend and friend.dead:
            friend.offer_revive(p, sk)
            if not friend.dead: play_effect(world, p, fx, *friend.pos)
        elif friend is None or not friend.dead: p.sys_msg("Choose a fallen player first.")
        return
    if sub in (401, 402):
        who = PA.near(world, p, p.pos[0], p.pos[1], a[0] / TILE) if sub == 402 else [friend or p]
        amt = (a[1] + spr * a[2] // 100) if sub == 402 else a[0] + spr * a[1] // 100
        for q in who:
            q.shield_heal(amt); play_effect(world, p, fx, *q.pos)
        return
    if sub == 201: who, amt = PA.near(world, p, p.pos[0], p.pos[1], a[0] / TILE), a[1] + spr * a[2] // 100
    else: who, amt = [friend if sub == 1 and friend else p], a[0] + spr * a[1] // 100
    for q in who:
        if q.dead: continue
        CO.heal(q, amt); q.send_points(); play_effect(world, p, fx, *q.pos)
    log.info("%s %s heals %d", p.ch["name"], sk.file, amt)


def _status(world, p, sk, rc, a, fx, target, tgt_pc, foe, cx, cy, tgt, heading=None):
    sub = rc % 1000000; mp = world.map(p.ch["map"])
    if sub == 3:
        if random.randint(1, 100) <= max(1, a[0]):
            p.add_status(a[1], a[2]); play_effect(world, p, fx, *p.pos)
    elif sub == 101:
        play_effect(world, p, fx, *p.pos)
        for s in PA.near(world, p, p.pos[0], p.pos[1], a[0] / TILE):
            s.add_status(a[2], a[3])
    elif sub == 2:
        # on the one aimed at: harmful ones on enemies, helpful ones on friends (Healing Moss, Revive's recovery) or oneself
        if not a[1]:                                             # Shadow Revenge: a row that only shows its picture
            v = target or foe or p; return play_effect(world, p, fx, *((v.x, v.y) if v is target else v.pos), heading=heading)
        good = not CO.harms(a[1]); v = (tgt_pc if tgt_pc and not foe else p) if good else target or foe
        if v is None: return
        if good:
            if random.randint(1, 100) <= max(1, a[0]): v.add_status(a[1], a[2]); play_effect(world, p, fx, *v.pos)
        elif CO.put(world, p, v, a[1], a[2], a[0]): play_effect(world, p, fx, *((v.x, v.y) if v is target else v.pos))
    elif sub in (103, 201, 202):
        x, y = (target.x, target.y) if target else tgt_pc.pos if foe else (cx, cy)
        r = max(1.5, a[0] / TILE)
        play_effect(world, p, fx, x, y, heading=heading)         # one picture for the whole area, whoever it catches (Flame Gushing, Curse Fog, Heartache)
        if not a[2] or not a[3]: return                          # a row without a status: it only shows something (Energy Hammer's first step, Fury of Rondow)
        if not CO.harms(a[2]):
            for s in PA.near(world, p, p.pos[0], p.pos[1], r): s.add_status(a[2], a[3])
            return
        for m in list(mp.monsters.values()):
            if not m.dead and not m.team and _in_radius(m.x, m.y, x, y, r): CO.put(world, p, m, a[2], a[3], a[1])
        for q in enemies(world, p, x, y, r, tgt): CO.put(world, p, q, a[2], a[3], a[1])
    elif sub == 5 and target:
        for s in list(target.statuses): CO.drop_monster(world, target, s)
    elif sub == 6:                                               # Trans-Up
        TU.begin(p, a[1], a[2], a[0]); play_effect(world, p, fx, *p.pos)
    elif 200001 <= sub <= 200004:
        cast_spell(world, p, rc, a, fx)
    elif sub == 500010:                                          # Recall: a party member comes to the caster, safe for 3 seconds
        q = tgt_pc if tgt_pc and tgt_pc is not p and PA.same(p, tgt_pc) and not tgt_pc.dead else None
        if not q: return p.sys_msg("Choose a member of your party first.")
        w = random.uniform(0, 2 * math.pi); CO.place(world, q, p.pos[0] + 1.2 * math.cos(w), p.pos[1] + 1.2 * math.sin(w)); q.shelter = time.monotonic() + 3; play_effect(world, p, fx, *q.pos)
    elif sub in (500021, 500022):                                # Charged Shock, Out of Sight
        v = target or foe or (tgt_pc if sub == 500022 and tgt_pc is not p else None)
        if v and not CO.held(p): CO.dash(world, p, v); play_effect(world, p, fx, *p.pos)


# ---------- Aloken spells (A11) ----------
# A "spell" is a charge buff: 42000yy puts spell.csv row Arg1 on the caster (01 attack spell, 03 defence spell) or on
# the caster and the party within Arg3 (02 / 04).  Each landed hit (attack spells) or each hit taken (defence spells)
# then has RATE % to fire it, COUNT times.  What fires is the row's RESULTCODE:
#   4500001  normal-attack damage to the monsters within DES (1/128 tiles) of the target (Increase Range)
#   4500002  STATUSINDEX for STATUSTIME ms on the caster (TARGETTYPE 1) or on the target (0) (Rebellion Sword: attack
#            +11 %, Weaken Resistance: target resistances down)
#   4500004  STATUSINDEX for STATUSTIME ms on the defender (Decrease Damage: damage taken -15 %)
_spells = None


def spells():
    """server/data/a11_spell.csv (A11 share/article/spell.csv, copied there by tools/port_class.py)."""
    global _spells
    if _spells is None:
        import csv, os
        _spells = {}
        p = os.path.join(os.path.dirname(__file__), "..", "data", "a11_spell.csv")
        if os.path.exists(p):
            rows = list(csv.reader(open(p, encoding="cp949", errors="replace")))
            h = [c.strip().upper() for c in rows[0]]
            for r in rows[1:]:
                if not r or not r[0].strip().isdigit():
                    continue
                d = {k: int(v) if v.strip().lstrip("-").isdigit() else 0 for k, v in zip(h, r)}
                _spells[d["INDEX"]] = dict(status=d["STATUSINDEX"], count=max(1, d["COUNT"]), rate=d["RATE"],
                                           des=d["DES"], rc=d["RESULTCODE"], ms=d["STATUSTIME"],
                                           target=d["TARGETTYPE"],
                                           pcfx=(d["PCEFFECTID"], d["PCSCENEID"], d["PCEFFECTTIME"]),
                                           monfx=(d["MONSTEREFFECTID"], d["MONSTERSCENEID"], d["MONSTEREFFECTTIME"]))
    return _spells


def cast_spell(world, p, rc, a, fx):
    row = spells().get(a[0])
    if not row:
        log.warning("%s: spell row %d missing (server/data/a11_spell.csv)", p.ch["name"], a[0])
        return
    sub = rc % 1000000
    slot = "spell_def" if sub in (200003, 200004) else "spell_off"
    who = PA.near(world, p, p.pos[0], p.pos[1], a[2] / TILE) if sub in (200002, 200004) else [p]
    for s in who:
        s.__dict__[slot] = {"row": row, "left": row["count"], "idx": a[0]}
        play_effect(world, p, fx, *s.pos)
    log.info("%s spell %d (%s, %d%% x%d) on %s", p.ch["name"], a[0], slot, row["rate"], row["count"],
             ", ".join(s.ch["name"] for s in who))


def _spell_fire(p, slot):
    sp = p.__dict__.get(slot)
    if not sp or random.uniform(0, 100) > sp["row"]["rate"] + (p.mod("SPELL_ADD_RATE") / 10.0 if hasattr(p, "mod") else 0):      # Self Bless +1.1 %
        return None
    sp["left"] -= 1
    if sp["left"] <= 0:
        p.__dict__.pop(slot, None)
    return sp["row"]


def spell_on_hit(world, p, mp, m):
    """After a hit of p on monster m lands: an attack spell may fire."""
    if p.__dict__.get("_in_spell"):
        return
    row = _spell_fire(p, "spell_off")
    if not row:
        return
    p.__dict__["_in_spell"] = True
    try:
        if row["rc"] == 4500001:
            r = max(1.5, row["des"] / TILE)
            n = 0
            for o in list(mp.monsters.values()):
                if o is not m and not o.dead and _in_radius(o.x, o.y, m.x, m.y, r):
                    world._attack_monster(p, mp, o, False, 1.0, 99)
                    n += 1
            play_effect(world, p, row["pcfx"], m.x, m.y)
            log.info("%s spell fired: %d hit round the target", p.ch["name"], n)
        elif row["rc"] == 4500002 and row["status"]:
            if row["target"] == 1:
                p.add_status(row["status"], row["ms"] or 5000)
                play_effect(world, p, row["pcfx"], *p.pos)
            elif not m.dead:
                CO.put(world, p, m, row["status"], row["ms"] or 5000)
                play_effect(world, p, row["monfx"] if row["monfx"][0] else row["pcfx"], m.x, m.y)
            log.info("%s spell fired: status %d", p.ch["name"], row["status"])
    finally:
        p.__dict__["_in_spell"] = False


def spell_on_hurt(world, p):
    """After p takes a monster hit: a defence spell may fire."""
    row = _spell_fire(p, "spell_def")
    if row and row["status"]:
        p.add_status(row["status"], row["ms"] or 5000)
        play_effect(world, p, row["pcfx"], *p.pos)
        log.info("%s defence spell fired: status %d", p.ch["name"], row["status"])
