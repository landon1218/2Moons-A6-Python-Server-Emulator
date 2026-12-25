"""Grades: the rank a character earns with Grade Points (A11 share/pc/awakening/grade.csv, gradeoption.csv -> data/a11_grade*.csv).

Grade Points come together with Purchase Points: from DK Square, its quests and the bosses of the Crespo Abyss.  ch["gp"] = points (the dungeon scripts
call them "dark points" and take 3,000 for the way into the Abyss), ch["grade"] = highest grade reached: it and what it gave stay when
points are spent.  grade.csv: a grade lasts up to its Low_Royal points and needs a level; every grade gives a skill point and stat points once,
a PK shield (Reward2) and six options (defence, HP, physical / magical / ranged attack, shield) as long as it is held.

S->C 0x50f0025 (a11ui.dll, Stats window): u32 points, u32 points of the next grade (0 = none), u32 Purchase Points, u32 shield, u32 full shield,
u16 free stat points, u16 free skill points, grade name[32], u16 grade
Other players see the grade over the name (namedisplay.py "rank"): it comes with 0x5080000 (+0x7c) and 0x5080001 (+0x62).
Monsters give points as well: monsterpoints.py."""
import csv, json, os, struct, time

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"); MOST = 2000000000; FOREVER = 20 * 86400 * 1000
_t = _st = None


def table():
    """[grade 0, 1, ..]: {name, level, upto, sp, shield, stat, opts}"""
    global _t
    if _t is None:
        n = lambda s: int(s) if s.strip().lstrip("-").isdigit() else 0
        with open(os.path.join(HERE, "a11_gradeoption.csv"), encoding="latin-1", newline="") as f:
            opt = {n(r[0]): (OPTION.get(n(r[1])), n(r[2])) for r in list(csv.reader(f))[1:] if len(r) > 2}
        with open(os.path.join(HERE, "a11_grade.csv"), encoding="latin-1", newline="") as f:
            _t = [dict(name=r[3].strip(), level=n(r[2]), upto=n(r[4]) * 10 ** 9 + n(r[5]), sp=n(r[7]), shield=n(r[8]), stat=n(r[9]),
                       opts=[opt[n(x)] for x in r[12:22] if n(x) in opt and opt[n(x)][0]]) for r in list(csv.reader(f))[1:] if len(r) > 12 and r[1].strip().isdigit()]
    return _t


OPTION = {72: "DEFENSE_MIN_ADD", 8: "HP_MAX_ADD", 33: "DAMAGE_MAXPHYSICAL_ADD", 36: "DAMAGE_MAXMAGICAL_ADD", 227: "RANGE_DAMAGE_MAXRANGECAL_ADD", 96: "SHIELD_MAX_ADD"}


def may(ch):
    """The highest grade the level allows."""
    return max(i for i, g in enumerate(table()) if g["level"] <= ch["level"])


def cap(ch):
    g = may(ch); return MOST if g == len(table()) - 1 else table()[g]["upto"]


def due(ch):
    """The grade the points are worth."""
    g = ch.get("gp", 0); t = table()
    return min(may(ch), next((i for i, r in enumerate(t) if g <= r["upto"]), len(t) - 1))


def bonus(ch):
    """(stat points, skill points) of all grades reached."""
    t = table()[:ch.get("grade", 0) + 1]; return sum(g["stat"] for g in t), sum(g["sp"] for g in t)


def statuses(ch=None):
    """The statuses (tools/port_grades.py) of this character's grade; without ch all there are."""
    global _st
    if _st is None:
        f = os.path.join(HERE, "grades.json"); _st = {int(k): v for k, v in json.load(open(f)).items()} if os.path.exists(f) else {}
    return _st.get(ch.get("grade", 0), []) if ch else {s for v in _st.values() for s in v}


def hold(p):
    """The options of the grade, as statuses without an end; once a second."""
    want = statuses(p.ch)
    if not want and not any(s in p.statuses for s in statuses()): return
    for s in [s for s in p.statuses if s in statuses() and s not in want]: p.remove_status(s)
    for s in want:
        if s not in p.statuses: p.add_status(s, FOREVER)


def name(ch): return table()[ch.get("grade", 0)]["name"]


def give(p, n, quiet=0):
    """quiet: seconds in which somebody who can get no more is told so only once."""
    ch = p.ch; have, top = ch.get("gp", 0), cap(ch); ch["gp"] = new = max(have, min(top, have + n))
    if new > have: p.sys_msg("Acquired Grade Points: [ %s ]" % format(new - have, ","))
    elif not quiet or time.monotonic() >= getattr(p, "_grade_full", 0):
        p._grade_full = time.monotonic() + quiet
        p.sys_msg("Your Level has exceeded the maximum eligibility; you cannot receive more Grade Points." if top < MOST else "You cannot receive more Grade Points.")
    check(p); show(p); p.save()


def take(p, n):
    p.ch["gp"] = max(0, p.ch.get("gp", 0) - n); show(p); p.save()


def check(p):
    """Rise as far as points and level allow."""
    from . import pcdata
    ch, g = p.ch, due(p.ch)
    if g <= ch.get("grade", 0): return
    ch["grade"] = g; ch["statpoint"] = pcdata.stat_points_left(ch); ch["skillpoint"] = pcdata.skill_points_left(ch)
    p.sys_msg("Your Grade has increased. You are a %s now." % name(ch)); show(p)
    if p.in_world: p.send_points(); p.broadcast_look()


def record(p):
    ch = p.ch; g = due(ch); t = table(); nxt = t[g]["upto"] if g < len(t) - 1 else 0
    return (struct.pack("<IIIIIHH", ch.get("gp", 0), nxt, ch.get("pp", 0), p.shield, p.shield_max(),
                                  min(65535, ch.get("statpoint", 0)), min(65535, ch.get("skillpoint", 0))) + name(ch).encode("latin-1")[:31].ljust(32, b"\0") + struct.pack("<H", ch.get("grade", 0)))


def show(p):
    p._grade_sent = record(p); p.send(0x50f0025, p._grade_sent)


def tick(p, now):
    if now < getattr(p, "_grade_at", 0): return
    p._grade_at = now + 1.0; hold(p)
    if record(p) != getattr(p, "_grade_sent", None): show(p)
