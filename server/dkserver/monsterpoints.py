"""Grade Points and Purchase Points for killing monsters (data/monster_points.json, made by tools/port_points.py).

The original's rule (DekaronServer, Perform/Grade/GiveMonoGradeExp.cpp and ShareGradeExp.cpp): every member of the party near the kill gets
the same share of the monster's points; Purchase Points come with the monster's chance, divided by the number of people as well, and are drawn
between its lowest and highest value.  In A11's table 690 monsters give points: bosses, named monsters, dungeon and event monsters.
The ordinary ones of the fields give none.

config.json "rates": {"points": 1.0} multiplies both kinds, 0 switches them off (also in the control panel, Rates)."""
import json, logging, os, random

from . import party as PA

log = logging.getLogger("world")
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "monster_points.json")
WHOLE = 100000                                                    # P_point_Rate of 100 %
_t = None


def table():
    """{monster: (Grade Points, least, most Purchase Points, chance)}"""
    global _t
    if _t is None:
        with open(PATH, encoding="utf-8") as f: _t = {int(i): tuple(v) for i, v in json.load(f).items()}
    return _t


def share(row, people, rate=1.0, draw=random.random):
    """(Grade Points, Purchase Points) one of `people` gets."""
    gp, low, high, chance = row
    pp = low + int((max(low, high) - low + 1) * draw()) if high and draw() * WHOLE * people < chance else 0
    return int(gp // people * rate), int(max(pp, 1) * rate) if pp else 0


def award(world, p, m):
    """m was killed by p."""
    row, rate = table().get(m.idx), getattr(world, "points_rate", 1.0)
    if not row or rate <= 0: return
    from . import grades, specialshop
    who = PA.hunters(world, p, m)
    for q in who:
        gp, pp = share(row, len(who), rate)
        if pp: specialshop.earn(q, pp, grade=False)
        if gp: grades.give(q, gp, quiet=60)
    log.info("%s killed %s: points for %d", p.ch["name"], m.st["name"], len(who))
