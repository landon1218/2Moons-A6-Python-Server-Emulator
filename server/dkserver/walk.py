"""How monsters, servants and pets get round what stands in the way.

The client stops an actor at the cells nobody walks on (arrange/cell.csv Blocked).  The server used to walk a chasing monster straight
through: on the screen it stood behind the rock, then its first blow, which is sent with the place the server has it at, put it next to the
player.  Now it walks the same ground the client lets it walk on (the grid and the path search are the bots', bots/nav.py)."""
import math

BUDGET, HOME_BUDGET = 1500, 4000            # path search: cells looked at before giving up (about 5 us each)
SEARCHES = 6                                # per tick of the world
AGAIN = 0.8                                 # seconds a found way is kept while the player moves about
_tick = [0.0, 0]


def grid(map_id):
    from .bots import nav
    from .square import client_map
    return nav.grid(client_map(map_id))


class Way:
    __slots__ = ("goal", "points", "until")

    def __init__(self, goal, points, until): self.goal, self.points, self.until = goal, points, until


def search(g, m, tx, ty, now, budget=BUDGET):
    """The points to walk to one after the other, [] when there is no way, None when this tick has searched enough."""
    if _tick[0] != now: _tick[:] = [now, 0]
    if _tick[1] >= SEARCHES: return None
    _tick[1] += 1
    return g.path(m.x, m.y, tx, ty, budget) or []


def steer(map_id, m, tx, ty, now):
    """Where m has to walk to now to get to (tx, ty): (x, y, is this the goal itself), or None when it cannot get there."""
    g = grid(map_id); w = getattr(m, "way", None)
    if not g.known or g.line_clear(m.x, m.y, tx, ty) or not g.walkable(m.x, m.y):
        m.way = None
        return tx, ty, True
    if w is None or now >= w.until or math.dist(w.goal, (tx, ty)) > 2.0 or (not w.points and now >= w.until):
        found = search(g, m, tx, ty, now)
        if found is not None: w = m.way = Way((tx, ty), found, now + AGAIN * (1 if found else 2))
    while w and len(w.points) > 1 and math.dist(w.points[0], (m.x, m.y)) < 0.1: w.points.pop(0)
    if not w or not w.points: return None
    x, y = w.points[0]
    return x, y, False


def home(map_id, m, tx, ty, now):
    """The legs of a longer walk the server plans once (back to the spawn point): the first is returned, the others wait in m.way."""
    g = grid(map_id); m.way = None
    if not g.known or not g.walkable(m.x, m.y) or g.line_clear(m.x, m.y, tx, ty): return tx, ty
    pts = search(g, m, tx, ty, now, HOME_BUDGET)
    if not pts: return tx, ty
    m.way = Way((tx, ty), pts[1:], 0)
    return pts[0]


def free(map_id, m, x, y):
    """May an idle monster stroll from where it stands to (x, y)?  One that stands on blocked ground may go anywhere, as before."""
    g = grid(map_id)
    return not g.known or not g.walkable(m.x, m.y) or g.line_clear(m.x, m.y, x, y)
