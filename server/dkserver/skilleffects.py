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
S->C 0x5180000 +0 u16 status (insert, client log "Insert status: <icon>") and 0x5180001 +0 u16 status
(delete); the client never expires them itself, so the server removes them when they run out.
"""
import logging, random, struct, time

from .skills import skills, statuses

log = logging.getLogger("skills")

# skill index -> tiles the caster travels before the hit lands (centre of the area effect)
LEAP = {83: 1.8}      # Jumping Crash
# skill index -> extra forward offset (tiles along heading) for ResultEffectID anchor so the ground
# crack aligns with the weapon impact in front of the landed model (jumpingcrash_boom adds 1.0 via startposition 0 0 -1)
FX_FORWARD = {83: 0.5}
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
        known = (tuple(tuple(s) for s in self.ch.get("skills", [])), wielded(self.ch))
        cache = self.__dict__.get("_passive_cache")
        if not cache or cache[0] != known:
            S = skills().by_idx
            main, shield, dual = known[1]
            out = []
            for idx, lv in known[0]:
                sk = S.get(idx)
                if not (sk and sk.passive and lv in sk.levels):
                    continue
                need = next((v for k, v in MASTERY_WEAPON.items() if k in sk.file), None)
                if need == "dual" and not dual or need == "shield" and not shield or                         isinstance(need, set) and main not in need:
                    continue
                out += sk.levels[lv]["opts"]
            cache = self.__dict__["_passive_cache"] = (known, out)
        return cache[1]

    def mod(self, code):
        """Sum of an option over active statuses and learned passive skills."""
        total = sum(v for c, v in self.passive_opts() if c == code)
        st = statuses().by_idx
        for sid in self.statuses:
            total += sum(v for c, v in st.get(sid, {}).get("opts", ()) if c == code)
        return total

    # ---- buff bar ----
    def add_status(self, sid, ms):
        if sid not in statuses().by_idx:
            log.warning("unknown status %d", sid)
            return
        self.statuses[sid] = time.monotonic() + ms / 1000.0
        self.send(0x5180000, struct.pack("<HHII", sid, 0, ms, ms) + bytes(16))
        log.info("%s status +%d for %.1fs", self.ch["name"], sid, ms / 1000.0)
        self.send_points()

    def remove_status(self, sid):
        if self.statuses.pop(sid, None) is not None:
            self.send(0x5180001, struct.pack("<HHII", sid, 0, 0, 0) + bytes(16))
            self.ch["hp"] = min(self.ch["hp"], self.max_hp())
            self.ch["mp"] = min(self.ch["mp"], self.max_mp())
            self.send_points()

    def clear_debuffs(self):
        for sid in list(self.statuses):
            if any(c == "HP_DECREASE_ADD" or v < 0 for c, v in statuses().by_idx.get(sid, {}).get("opts", ())):
                self.remove_status(sid)

    def status_tick(self, now):
        """Expire statuses; damage / healing over time every 2 s."""
        # passive HP_RECOVERY_ADD / HP_DECREASE_ADD (learned skills) tick even without an active status
        if not self.statuses and not any(c in ("HP_RECOVERY_ADD", "HP_DECREASE_ADD") for c, v in self.passive_opts()):
            return
        for sid, exp in list(self.statuses.items()):
            if now >= exp:
                self.remove_status(sid)
        if now >= getattr(self, "_next_dot", 0):
            self._next_dot = now + 2
            d = self.mod("HP_DECREASE_ADD") - self.mod("HP_RECOVERY_ADD")
            if d and not self.dead:
                self.ch["hp"] = max(1, min(self.max_hp(), self.ch["hp"] - d))
                self.send_points()


# ---------- monsters ----------

def monster_add_status(m, sid, ms):
    if sid in statuses().by_idx:
        if not hasattr(m, "statuses"):
            m.statuses = {}
        m.statuses[sid] = time.monotonic() + ms / 1000.0


def monster_mod(m, code):
    st = getattr(m, "statuses", None)
    if not st:
        return 0
    tab = statuses().by_idx
    return sum(v for sid in st for c, v in tab.get(sid, {}).get("opts", ()) if c == code)


def monster_status_tick(world, mp, m, now):
    """Expire a monster's debuffs and apply poison / bleed ticks (HP_DECREASE_ADD) every 2 s."""
    st = getattr(m, "statuses", None)
    if not st or m.dead:
        return
    for sid, exp in list(st.items()):
        if now >= exp:
            del st[sid]
    if now >= getattr(m, "_next_dot", 0):
        m._next_dot = now + 2
        d = monster_mod(m, "HP_DECREASE_ADD")
        if d > 0:
            src = world.players.get(getattr(m, "dot_owner", 0))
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
    from .net import now_ms
    t = now_ms()
    pl = struct.pack("<HHIIHHB", eid, sid, t, (t + max(300, ms or 1000)) & 0xFFFFFFFF,
                     int(x * 128) & 0xFFFF, int(y * 128) & 0xFFFF, int(heading) & 0xFF) + bytes(7)
    world.combat_broadcast(p.ch["map"], p.ch["id"], 0, 0x6030006, pl, x, y)


_remotes = None


def remotes():
    """data/share/creature/remote.csv: projectile id -> flight effect, MoveSpeed, MaxDistance."""
    global _remotes
    if _remotes is None:
        import csv, os
        from .skills import DIR
        _remotes = {}
        p = os.path.join(DIR, "..", "creature", "remote.csv")
        for r in csv.reader(open(p, encoding="cp949", errors="replace")):
            if r and r[0].isdigit():
                _remotes[int(r[0])] = dict(eid=int(r[1] or 0), life=int(r[3] or 0), speed=float(r[7] or 20),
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
    from .net import now_ms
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


def _in_radius(x, y, cx, cy, r):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


ELEMENT_OF_TREE = {"m_2": "FIRE", "m_3": "ICE", "m_4": "LIGHTNING", "h_2": "CURSE"}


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
            world.player_attack(p, tgt, reach=max(4, sk.distance + 2))
        return
    rc, a, fx = row
    fam, sub = rc // 1000000, rc % 1000000
    if fam == 4 and sub == 103 and a[3] == 0 and a[2] > 0:
        # Evil Cry lv2+ step 2 is coded "area debuff" but carries its neighbours' area-damage args
        # (radius 768, 100, bonus 1267.., 0 ms: a debuff that lasts 0 ms is no debuff): it is the cry's second hit
        fam, sub = 1, 310
    mp = world.map(p.ch["map"])
    target = mp.monsters.get(tgt) if tgt else None
    if target and target.dead:
        target = None
    reach = max(4, sk.distance + 3)

    # elemental masteries (Fire / Ice / Lightning Mastery 3..45 %, Curse Mastery 1..8 %) raise the damage of the
    # skills of their tree: the element is the file's class+tab prefix
    el = ELEMENT_OF_TREE.get(sk.file[:3])
    emult = 1.0 + (p.mod("DAMAGERATE_%s_ADD" % el) / 100.0 if el else 0.0)

    def hit(m, add, debuff=None, fx_each=True):
        if m.dead or p.dist(m.x, m.y) > max(reach, 12) + 4:
            return
        if fx_each:
            play_effect(world, p, fx, m.x, m.y, heading=heading)
        world._attack_monster(p, mp, m, False, emult, reach, add=add)
        if debuff and not m.dead and debuff[1] and random.randint(1, 100) <= max(1, debuff[0]):
            monster_add_status(m, debuff[1], debuff[2])
            m.dot_owner = p.ch["id"]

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
        return n

    if fam == 1:
        shape = sub // 100
        deb = (a[3], a[4], a[5]) if a[4] else None
        if shape in (2, 5):
            n = area(cx, cy, max(1.5, a[0] / TILE), a[2], deb)
        elif shape == 3:
            x, y = (target.x, target.y) if target else (cx, cy)
            n = area(x, y, max(1.5, a[0] / TILE), a[2], deb)
        elif target:
            hit(target, a[2], deb)
            n = 1
        else:
            n = _player_hit(world, p, tgt, a[2], reach)
        log.info("%s %s lv%d step %d rc %d -> %d hit", p.ch["name"], sk.file, lvl, step, rc, n)
    elif fam == 3:
        # Arg1 projectile (remote.csv), Arg2 area radius round the target (0 = single; Chain Lightning 460),
        # Arg3 chance, Arg4 damage, Arg5..7 debuff chance / status / ms (Ice Wave 100 / 2041 / 3000)
        deb = (a[4], a[5], a[6]) if a[5] else None
        is_area = sub % 100 >= 5 or a[1] > 0

        def land():
            if is_area:
                x, y = (target.x, target.y) if target else (cx, cy)
                n = area(x, y, max(1.5, a[1] / TILE), a[3], deb)
            elif target:
                hit(target, a[3], deb, fx_each=not flying)
                n = 1
            else:
                n = _player_hit(world, p, tgt, a[3], reach)
            log.info("%s %s lv%d step %d rc %d -> %d hit", p.ch["name"], sk.file, lvl, step, rc, n)

        rm = remotes().get(a[0], {})
        flying = bool(target and rm and rm["eid"])
        if rm.get("hitcycle") and is_area:
            # a standing remote (Fire Fury's pillar: no flight effect, EffectTime 4000, HitCycle 500):
            # the area is hit every HitCycle ms for the remote's life, centred where it was cast
            x, y = (target.x, target.y) if target else (cx, cy)
            r = max(1.5, a[1] / TILE)
            play_effect(world, p, fx, x, y)
            if flying:
                launch_remote(world, p, a[0], target)      # remotes with their own visual (storms, waves)
            cyc = rm["hitcycle"] / 1000.0
            ticks = max(1, rm["life"] // rm["hitcycle"])

            def tick(i):
                if p.ch is None or p.ch["map"] != mp.id:
                    return
                n = sum(1 for m in list(mp.monsters.values())
                        if not m.dead and _in_radius(m.x, m.y, x, y, r) and (hit(m, a[3], deb, fx_each=False) or True))
                log.info("%s %s tick %d/%d -> %d hit", p.ch["name"], sk.file, i + 1, ticks, n)
            for i in range(ticks):
                _later(0.3 + i * cyc, lambda i=i: tick(i))
        elif flying:
            _later(launch_remote(world, p, a[0], target), land)
        else:
            land()
    elif fam == 2:
        if sub == 301:
            p.clear_debuffs()
        else:
            amt = a[1] if sub == 201 else a[0]
            for s in _allies(world, p, a[0] / TILE if sub == 201 else 0):
                s.ch["hp"] = min(s.max_hp(), s.ch["hp"] + amt)
                s.send_points()
                play_effect(world, p, fx, *s.pos)
    elif fam == 4:
        if sub == 3:
            if random.randint(1, 100) <= max(1, a[0]):
                p.add_status(a[1], a[2])
                play_effect(world, p, fx, *p.pos)
        elif sub == 101:
            for s in _allies(world, p, a[0] / TILE):
                s.add_status(a[2], a[3])
        elif sub == 2:
            if target and random.randint(1, 100) <= max(1, a[0]):
                play_effect(world, p, fx, target.x, target.y)
                monster_add_status(target, a[1], a[2])
                target.dot_owner = p.ch["id"]
        elif sub in (103, 201):
            x, y = (target.x, target.y) if target else (cx, cy)
            for m in mp.monsters.values():
                if not m.dead and _in_radius(m.x, m.y, x, y, max(1.5, a[0] / TILE)) \
                        and random.randint(1, 100) <= max(1, a[1]):
                    monster_add_status(m, a[2], a[3])
                    m.dot_owner = p.ch["id"]
        elif sub == 5 and target:
            target.statuses = {}
        log.info("%s %s lv%d rc %d args %s", p.ch["name"], sk.file, lvl, rc, a)
    elif fam == 5:
        world.summon_servant(p, a[0])


def _player_hit(world, p, tgt, add, reach):
    tp = world.players.get(tgt) if tgt else None
    if not tp or tp is p:
        return 0
    world.player_attack(p, tgt, reach=reach, add=add)
    return 1


def _allies(world, p, radius):
    """The caster, plus party members on the same map within radius (tiles)."""
    out = [p]
    party = getattr(p, "party", None)
    members = getattr(party, "members", None) or []
    for s in members:
        if s is not p and s.ch and s.ch["map"] == p.ch["map"] and radius and \
                _in_radius(s.pos[0], s.pos[1], p.pos[0], p.pos[1], radius):
            out.append(s)
    return out
