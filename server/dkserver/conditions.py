"""What buffs and debuffs do besides changing numbers: stuns, sleep, hiding, reflected damage, drained mana, chakras, dashes.
Rules of A9's DekaronServer.exe (re/a9/results.py: result code -> handler; re/a9/options.py: option codes) and A11's texts.

Units (A9 writes them out in its status texts): HP/MP_RECOVERY_ADD and _DECREASE_ADD 1/100 point per second,
.._DECREASERATE_MUL % of the maximum per second, SPELL_ADD_RATE tenths of a percent.
A harmful status needs its chance and then must get past RATING_ANTI_STATUS_ADD (players) / AntiStatusRate (monsters)."""
import csv, json, logging, math, os, random, struct, time

from .skills import statuses

log = logging.getLogger("skills")
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
TILE, TICK_S = 128.0, 2
DASH_FREE = 1.2                                  # tiles left between a dasher and its target
KNOCK = 1.5                                      # tiles a knock-back moves a monster
RATE_CAP = 20                                    # monsters: a "% of max HP" bleed takes at most this many of the attacker's hits a second
_files = {}


def _json(name):
    if name not in _files:
        p = os.path.join(DATA, name)
        _files[name] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return _files[name]


def harms(sid):
    p = _json("status_props.json").get(str(sid))
    if p and p[1]:
        return not p[0]
    return any("DECREASE" in c or c.startswith("ACTION_DIS") or v < 0 for c, v in statuses().by_idx.get(sid, {}).get("opts", ()))


def group(sid):
    return (_json("status_props.json").get(str(sid)) or (0, 0))[1]


def opts(sid):
    return dict(statuses().by_idx.get(sid, {}).get("opts", ()))


def mod(x, code):
    """Sum of an option on a player, a monster or (nothing) a pet."""
    if hasattr(x, "mod"):
        return x.mod(code)
    st = getattr(x, "statuses", None)
    tab = statuses().by_idx
    return sum(v * stacks(x, sid) for sid in st for c, v in tab.get(sid, {}).get("opts", ()) if c == code) if st else 0


# ---------- one icon, one status ----------
def icon(sid):
    return statuses().by_idx.get(sid, {}).get("icon", 0)


def most(sid):
    """MaxStackCount of a status that piles up (Style 1), 0 for the others."""
    p = _json("status_props.json").get(str(sid))
    return p[2] if p and len(p) > 2 else 0


def left_map(p):
    for sid in set(_json("status_props.json").get("map", ())) & set(p.statuses): p.remove_status(sid)


def stacks(x, sid):
    return (getattr(x, "stacks", None) or {}).get(sid, 1)


def make_room(x, sid, forget):
    """The rule of A9's DekaronServer (0x5caca0), which the client follows too (0x828390): a status takes the place of the running one with
    the same icon; one that piles up counts once more instead, and nothing happens once it is at its most.  -> how often it counts, 0 = refused."""
    run, i, now = x.statuses, icon(sid), time.monotonic()
    old = sid if sid in run else next((s for s in run if i and icon(s) == i), None)
    n = 1
    if old is not None:
        if most(sid):
            n = stacks(x, old) + 1 if run[old] > now else 1
            if n > most(sid): return 0
        if old != sid: forget(old)
    if getattr(x, "stacks", None) is None: x.stacks = {}
    x.stacks[sid] = n
    return n


def show(world, x, sid, on, to=None):
    """0x5180002 / 3 (0x744da0, 0x744f80): others see the effect of a status on a monster or player.  +0 u32 id, +4 i32 HP, +8 f32 0, +0xc u8, u8 0,
    +0xe u16 icon (u8 before a11ui/icons.cpp); only statuses with SendToOthers."""
    d = statuses().by_idx.get(sid, {})
    if not d.get("icon") or not d.get("others") or not hasattr(world, "players_on"): return
    ch = getattr(x, "ch", None); oid, hp, m = (ch["id"], ch["hp"], ch["map"]) if ch else (x.oid, x.hp, x.map)
    pl = struct.pack("<IifBBH", oid, int(hp), 0.0, 0, 0, d["icon"])
    for q in [to] if to is not None else world.players_on(m):
        if q is not x and oid in (q.known_pc if ch else q.known): q.send(0x5180002 if on else 0x5180003, pl)


def show_all(world, x, to):
    """Somebody comes into view with statuses running."""
    for sid in getattr(x, "statuses", None) or (): show(world, x, sid, True, to)


def put_monster(world, m, sid, ms):
    """False when a status that piles up is at its most already."""
    if sid not in statuses().by_idx: return False
    if not hasattr(m, "statuses"): m.statuses = {}
    if not make_room(m, sid, lambda s: drop_monster(world, m, s)): return False
    if sid not in m.statuses: show(world, m, sid, True)
    m.statuses[sid] = time.monotonic() + ms / 1000.0
    return True


def drop_monster(world, m, sid):
    if getattr(m, "statuses", {}).pop(sid, None) is not None:
        (getattr(m, "stacks", None) or {}).pop(sid, None); show(world, m, sid, False)


# ---------- what one cannot do ----------
def held(x):
    return bool(mod(x, "ACTION_DISALLOW_MOVE") or mod(x, "ACTION_SLEEP") or mod(x, "SPEED_MOVE_MUL") <= -100)


def unarmed(x):
    """No attack: stunned, asleep, or the target is lost (Shock: "Momentary Target Loss")."""
    return bool(mod(x, "ACTION_DISALLOW_ATTACK") or mod(x, "ACTION_SLEEP") or mod(x, "ACTION_DISALLOW_TARGET") or mod(x, "SPEED_ATTACK_MUL") <= -100)


def stunned(x):
    return bool(mod(x, "ACTION_SLEEP") or mod(x, "ACTION_DISALLOW_ATTACK"))


def speechless(x):
    """No skills (Great Mana Barrier: "at the cost of your ability to use skills")."""
    return bool(mod(x, "SKILL_USESKILL") or stunned(x))


def handless(x):
    return bool(mod(x, "ACTION_DISALLOW_ITEM") or mod(x, "ACTION_SLEEP"))


# ---------- putting statuses on somebody ----------
def put(world, src, x, sid, ms, chance=100):
    """A harmful status from src on a monster or player.  False when it missed, was resisted or does not exist."""
    if not sid or not ms or sid not in statuses().by_idx or random.randint(1, 100) > max(1, chance):
        return False
    player = hasattr(x, "mod")
    anti = x.mod("RATING_ANTI_STATUS_ADD") if player else _json("monster_anti.json").get(str(getattr(x, "idx", 0)), (0, 0))[0]
    if random.randint(1, 100) <= anti or getattr(x, "god", False) or getattr(x, "brick", None):
        return False
    o = opts(sid)
    if player:
        if x.add_status(sid, ms) is False: return False
        if o.get("DAMAGE_MP_ADD"):                               # Mana Shock: "losing 1173 MP"
            x.ch["mp"] = max(0, x.ch["mp"] - o["DAMAGE_MP_ADD"]); x.send_points()
        if o.get("KNIGHT_SPECIAL_OTHER_DEATHBLOW"):              # Passionate Dance: "in PvP .. additional Shield damage"
            x.shield_hit(o["KNIGHT_SPECIAL_OTHER_DEATHBLOW"]); x.send_points()
        return True
    if not put_monster(world, x, sid, ms): return False
    x.dot_owner = src.ch["id"] if src is not None and getattr(src, "ch", None) else getattr(x, "dot_owner", 0)
    if o.get("HP_MAX_MUL", 0) < 0:                               # Blow Attack "HP by 1%", Bloody Mist
        x.hp = max(1, min(x.hp, x.st["hp"] * (100 + o["HP_MAX_MUL"]) // 100))
    if (o.get("ACTION_DISALLOW_MOVE") or o.get("ACTION_SLEEP") or o.get("ACTION_DISALLOW_TARGET") or o.get("SPEED_MOVE_MUL", 0) <= -100) and x.moving:
        from .world import ST_STAND
        x.moving, x.dest = False, None
        world.monster_move(world.map(x.map), x, x.x, x.y, ST_STAND)
    if o.get("KNIGHT_SPECIAL_OTHER_DEATHBLOW") and src is not None and not x.dead:
        mp = world.map(x.map); world._attack_monster(src, mp, x, False, 1.0, 99, fixed=o["KNIGHT_SPECIAL_OTHER_DEATHBLOW"])
    return True


def drop(world, x, sid):
    if hasattr(x, "remove_status"): x.remove_status(sid)
    else: drop_monster(world, x, sid)


def cleanse(world, x, groups, n, wake=False, free=False):
    """Remove Curse / Remove: n harmful statuses of these groups; wake = out of sleep, free = out of deportation."""
    out = []
    for sid in list(getattr(x, "statuses", None) or ()):
        o = opts(sid)
        if wake and o.get("ACTION_SLEEP") or free and (o.get("ACTION_PURGE") or group(sid) == 116): out.append(sid)
        elif n > 0 and harms(sid) and group(sid) in groups: out.append(sid); n -= 1
    for sid in out: drop(world, x, sid)
    return len(out)


# result code -> (wakes a sleeper, frees a deported one); Arg5 is the status group (114 curse, 120 spell, 109 weaken, 113 poison)
CLEANSE = {7000006: (True, False), 7000007: (False, True), 7000008: (False, True)}


# ---------- damage ----------
def taken(x, dmg, ranged=False, pvp=False):
    """Damage after the reductions that come last: Decrease Damage, monsters' / players' tolerance, damage from near / from afar."""
    if dmg <= 0:
        return dmg
    tol = mod(x, "KNIGHT_SPECIAL_PC_TOLERANCE" if pvp else "KNIGHT_SPECIAL_MONSTER_TOLERANCE")
    if tol >= 100:
        return 0                                                 # "100% chance of blocking all damage"
    d = float(dmg)
    for cut in (tol, mod(x, "DAMAGERATE_DAMAGEHP_MUL"), mod(x, "RESIST_DISTANCE_RANGEDAMAGE" if ranged else "RESIST_DISTANCE_MELEEDAMAGE")):
        d *= (100 - max(-100, min(90, cut))) / 100.0
    return max(1, int(d))


def struck(world, src, x, dmg):
    """After dmg reached x: sleepers may wake, reflecting skin gives some of it back to src."""
    if dmg <= 0:
        return
    for sid in list(getattr(x, "statuses", None) or ()):
        r = opts(sid).get("SUFFER_DAMAGE_DELETE_STATUS_RATIO")   # hits needed on average; Ghost of Time: "canceled as soon as .. receives damage"
        if r and time.monotonic() - _naps(x).get(sid, 0) > 0.5:
            drop(world, x, sid)
    if not hasattr(x, "mod") or src is None or getattr(x, "_reflecting", False):
        return
    if hasattr(src, "mod") and not src.dead and not src.god:                     # (the Mana Reflection rings; monsters have no MP to lose)
        mana = int(x.mod("REFLECT_DAMAGEMP_ADD") + dmg * x.mod("REFLECT_DAMAGEMP_MUL") / 100)
        if mana > 0: src.ch["mp"] = max(0, src.ch["mp"] - mana); src.send_points()
    back = int(x.mod("REFLECT_DAMAGEHP_ADD") + dmg * x.mod("REFLECT_DAMAGEHP_MUL") / 100)
    if back <= 0:
        return
    x._reflecting = True
    try:
        if hasattr(src, "mod"):
            if not src.dead and not src.god:
                src.ch["hp"] = max(1, src.ch["hp"] - back); src.send_points()
        elif not getattr(src, "dead", True):
            world._attack_monster(x, world.map(src.map), src, False, 1.0, 99, fixed=back)
    finally:
        x._reflecting = False


def slept(x, sid):
    """The hit that puts somebody to sleep does not wake them again."""
    _naps(x)[sid] = time.monotonic()


def _naps(x):
    return x.slept if hasattr(x, "slept") else x.__dict__.setdefault("slept", {})


def knock(world, src, m):
    """Throw a monster back from src; bosses and the like stand firm (AntiKnockBackRate)."""
    if m.dead or getattr(m, "brick", None) or m.team or random.randint(1, 100) <= _json("monster_anti.json").get(str(m.idx), (0, 0))[1]:
        return False
    from .world import ST_STAND
    dx, dy = m.x - src.pos[0], m.y - src.pos[1]; d = math.hypot(dx, dy)
    if d < 0.05: dx, dy, d = 1.0, 0.0, 1.0
    m.x += dx / d * KNOCK; m.y += dy / d * KNOCK; m.moving, m.dest = False, None
    m.next_atk = max(m.next_atk, time.monotonic() + 1.0)         # "cancel the skills being casted"
    world.monster_move(world.map(m.map), m, m.x, m.y, ST_STAND)
    return True


# ---------- health and mana over time ----------
def healing(p):
    """Factor on everything that gives HP: Infected Earth -30 %, Parting Glass nothing at all."""
    if p.mod("HP_RECOVERY_IMPOSSIBLE"):
        return 0.0
    return max(0.0, 1 + (p.mod("HP_FLUCTUATE_PLUSE_MUL") - p.mod("HP_FLUCTUATE_REDUCE_MUL")) / 100.0)


def heal(p, hp=0, mp=0):
    hp = int(hp * healing(p)); mp = 0 if p.mod("MP_RECOVERY_IMPOSSIBLE") else int(mp)
    a, b = p.ch["hp"], p.ch["mp"]
    p.ch["hp"] = max(min(a, 1), min(p.max_hp(), a + hp)); p.ch["mp"] = max(0, min(p.max_mp(), b + mp))
    if (a, b) != (p.ch["hp"], p.ch["mp"]): p.send_points()
    return hp


def flow(p):
    """(HP, MP) a tick of TICK_S seconds brings (or takes) from the running statuses and learned passives."""
    own, hp, mp, lose = p.__dict__.get("_status_opts", {}), 0.0, 0.0, 0.0
    st, rec = statuses().by_idx, 1 + (p.mod("HP_RECOVERYRATE_MUL") if p.mod("HP_RECOVERYRATE_MUL") < 60 else 0) / 100.0
    for sid in p.statuses:
        mine = own.get(sid)                                      # itembuffs / variants: already points per tick
        for c, v in mine or st.get(sid, {}).get("opts", ()):
            v = (v if mine else v / 100.0 * TICK_S) * stacks(p, sid)
            if c == "HP_RECOVERY_ADD": hp += v
            elif c == "HP_DECREASE_ADD": lose += v
            elif c == "MP_RECOVERY_ADD" and not mine: mp += v
            elif c == "MP_DECREASE_ADD": mp -= v
    for src in (p.passive_opts(), p.gear_opts().items()):
        for c, v in src:
            if c == "HP_RECOVERY_ADD": hp += v / 100.0 * TICK_S if v >= 100 else v
            elif c == "HP_DECREASE_ADD": lose += v
    lose += p.max_hp() * p.mod("HP_DECREASERATE_MUL") / 100.0 * TICK_S
    mp -= p.max_mp() * p.mod("MP_DECREASERATE_MUL") / 100.0 * TICK_S
    if mp > 0: mp = 0 if p.mod("MP_RECOVERY_IMPOSSIBLE") else mp * max(0, 1 + p.mod("MP_RECOVERYRATE_MUL") / 100.0)
    return hp * rec * healing(p) - lose, mp


def bleed(world, src, m):
    """Damage over time of a monster's statuses for one tick."""
    d = mod(m, "HP_DECREASE_ADD") / 100.0 * TICK_S
    r = mod(m, "HP_DECREASERATE_MUL")
    if r > 0:
        d += min(m.st["hp"] * r / 100.0, src.attack() * RATE_CAP if src else 0) * TICK_S
    return int(d)


# ---------- monsters under a debuff ----------
def pace(m):
    return max(0.0, 1 + mod(m, "SPEED_MOVE_MUL") / 100.0)


def haste(m):
    """Factor on the pause between two attacks."""
    return 1 / max(0.1, 1 + mod(m, "SPEED_ATTACK_MUL") / 100.0)


def force(m, ranged=False):
    """Factor on a monster's damage (Darkness, Curse of Weakness ..)."""
    v = mod(m, "RANGE_DAMAGE_RANGECAL_MUL") if ranged and mod(m, "RANGE_DAMAGE_RANGECAL_MUL") else mod(m, "DAMAGE_PHYSICAL_MUL") or mod(m, "DAMAGE_MAGICAL_MUL")
    return max(0.1, 1 + v / 100.0)


# ---------- hiding (Invisible Shadow) ----------
def hidden(p):
    return bool(getattr(p, "ch", None) and p.__dict__.get("_statuses") and p.mod("ACTION_INVISIBLE"))


def sees(viewer, p):
    """May viewer see p?  "Only party members can see the caster"."""
    if getattr(p, "watch_from", None): return viewer is p                # a spectator (siege.py)
    return viewer is p or not hidden(p) or same_party(viewer, p)


def same_party(a, b):
    from . import party
    return party.same(a, b)


def vanish(world, p):
    oid = p.ch["id"]
    for q in world.players_on(p.ch["map"]):
        if q is not p and oid in q.known_pc and not same_party(q, p):
            q.known_pc.discard(oid); q.known.discard(oid); q.send(0x50d0005, struct.pack("<I", oid))
    for m in world.map(p.ch["map"]).monsters.values():
        if m.target == oid: world.monster_reset(world.map(p.ch["map"]), m)


def reveal(p):
    for sid in list(p.__dict__.get("_statuses", ())):
        if opts(sid).get("ACTION_INVISIBLE"): p.remove_status(sid)


# ---------- moving at once ----------
def place(world, p, x, y):
    """Put a player somewhere else on the same map without a loading screen: the revive record (0x5060006) places one's own
    body, a MoveInfo the others' picture of it."""
    from .world import ST_STAND, moveinfo
    ch = p.ch; p.pos = (float(x), float(y)); ch["x"], ch["y"] = int(x), int(y)
    mi = moveinfo(x, y, ST_STAND, ch.get("dir", 0))
    p.send(0x5060006, struct.pack("<IiiI", ch["id"], ch["hp"], ch["mp"], int(ch.get("shield", 0))) + mi[:20])
    p.last_mi = bytes(mi[:25]).ljust(25, b"\0")
    for q in world.players_on(ch["map"]):
        if q is not p and ch["id"] in q.known_pc: q.send(0x50d0000, struct.pack("<I", ch["id"]) + bytes(mi[:25]).ljust(44, b"\0"))


def dash(world, p, x):
    """Charged Shock, Out of Sight: at once next to the target."""
    tx, ty = (x.x, x.y) if hasattr(x, "x") and not hasattr(x, "pos") else x.pos
    dx, dy = p.pos[0] - tx, p.pos[1] - ty; d = math.hypot(dx, dy)
    if d <= DASH_FREE: return
    place(world, p, tx + dx / d * DASH_FREE, ty + dy / d * DASH_FREE)


# ---------- chakras ("totems") ----------
def totems():
    if "totem" not in _files:
        t = _files["totem"] = {}
        p = os.path.join(DATA, "a11_totem.csv")
        if os.path.exists(p):
            for r in csv.DictReader(open(p, encoding="cp949", errors="replace")):
                n = lambda k: int(r.get(k) or 0)
                t[n("INDEX")] = dict(name=r["NAME"], rc=n("RESULTCODE_1"), args=[n("ARG_%d" % k) for k in range(1, 8)], look=n("STATUSEFFECTID"),
                                     life=n("TOTALTIME"), beat=max(200, n("FLUSHTIME")) / 1000.0, hp=n("MAXHP"))
    return _files["totem"]


LOOP_S = 6.0                                     # length of a chakra's effect scene


def call_totem(world, p, idx, x, y):
    t = totems().get(idx)
    if not t:
        log.warning("%s: unknown chakra %d", p.ch["name"], idx); return None
    now = time.monotonic(); mine = world.__dict__.setdefault("totems", [])
    mine[:] = [o for o in mine if o["owner"] is not p]           # one chakra at a time
    o = dict(t, owner=p, who=p.ch["id"], map=p.ch["map"], x=x, y=y, until=now + t["life"], at=0.0, drawn=0.0); mine.append(o)
    log.info("%s set up %s at %.1f,%.1f for %ds", p.ch["name"], t["name"], x, y, t["life"])
    return o


def totem_tick(world, now):
    from . import skilleffects as SE
    for o in list(world.__dict__.get("totems", ())):
        p = o["owner"]
        if world.players.get(o["who"]) is not p:                 # gone, or at the character select: the next character does not inherit it
            world.totems.remove(o); continue
        if now >= o["until"] or not p.in_world or p.ch["map"] != o["map"]:
            world.totems.remove(o); SE.play_effect(world, p, (_look(o["look"]), 2, 1500), o["x"], o["y"]) if p.in_world and p.ch["map"] == o["map"] else None
            continue
        if now - o["drawn"] >= LOOP_S:
            o["drawn"] = now; SE.play_effect(world, p, (_look(o["look"]), 1, int(LOOP_S * 1000)), o["x"], o["y"])
        if now < o["at"]:
            continue
        o["at"] = now + o["beat"]; r, chance, sid, ms = o["args"][0] / TILE, o["args"][1], o["args"][2], o["args"][3]
        if o["rc"] == 4000101:
            from . import party
            for q in party.near(world, p, o["x"], o["y"], r):
                if q.statuses.get(sid, 0) - now < ms / 1000.0 - 1.5: q.add_status(sid, ms)
        else:
            for m in list(world.map(o["map"]).monsters.values()):
                if not m.dead and not m.team and (m.x - o["x"]) ** 2 + (m.y - o["y"]) ** 2 <= r * r: put(world, p, m, sid, ms, chance)
            for q in SE.enemies(world, p, o["x"], o["y"], r): put(world, p, q, sid, ms, chance)


def _look(n):
    """Effect numbers tools/port_status_rules.py gave the chakras' looks."""
    return _json("totem_looks.json").get(str(n), 0)
