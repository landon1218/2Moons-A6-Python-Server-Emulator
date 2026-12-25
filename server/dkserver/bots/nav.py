"""Where bots can walk, how they get from map to map, and where they hunt.

Walk grid: share/mapredcell/<maplist MapAttribute>.mac = u32 w, u32 h, u16 cell attribute per cell (512 x 512 for a
512-tile map, so one cell per tile); arrange/cell.csv column Blocked = Y marks the attributes nobody walks on (the
same rule tools/port_world.walkable uses).  Paths: a straight line when it is clear, else A* on a grid 2x coarser
than the cells (a coarse cell is open when 2 of its 4 cells are), then pulled tight with line checks on the fine grid.

Map graph (what a player can use to change maps):
  warp   arrange/warp.csv triggers: walk into location from_loc (radius rx/ry) -> C->S 0x5160000 -> to_loc
  tele   NPC teleporters (npc.csv job types gates.TRAVEL, index = arrange/teleport.csv row): units with cost / level
  gate   gates.GATES doors (npc job 96)
"""
import csv, heapq, logging, math, os, struct
from collections import OrderedDict, defaultdict

from ..gamedata import data, SHARE
from .. import pcdata, gates
from ..paths import ci

log = logging.getLogger("bots.nav")

COARSE = 2
BUDGET = 40000              # A* node expansions before giving up
NO_ROUTE_MAPS = {16, 22, 39, 40, 41, 42, 43, 44, 45}     # prison, stadium, Dead Front: never a place to travel to


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


_blocked_attrs = None


def blocked_attrs():
    global _blocked_attrs
    if _blocked_attrs is None:
        _blocked_attrs = set()
        with open(os.path.join(SHARE, "arrange", "cell.csv"), newline="", encoding="cp949", errors="replace") as f:
            rd = csv.reader(f)
            h = next(rd)
            k = h.index("Blocked") if "Blocked" in h else 2
            for r in rd:
                if r and r[0].strip().isdigit() and len(r) > k and r[k].strip().upper() == "Y":
                    _blocked_attrs.add(int(r[0]))
    return _blocked_attrs


_attr_names = None


def attr_file(map_id):
    global _attr_names
    if _attr_names is None:
        _attr_names = {}
        with open(os.path.join(SHARE, "maplist.csv"), newline="", encoding="cp949", errors="replace") as f:
            for r in csv.DictReader(f):
                if (r.get("Index") or "").strip() and r.get("MapAttribute"):
                    _attr_names[_i(r["Index"])] = r["MapAttribute"].strip()
    return _attr_names.get(map_id)


class WalkGrid:
    """walk[y * w + x] = 1 where a character can stand.  Coordinates in tiles (floats); cells = tiles * scale."""

    def __init__(self, map_id):
        self.map_id = map_id
        self.w = self.h = 0
        self.walk = None
        self.scale = 1.0
        self._paths, self._border = OrderedDict(), {}
        name = attr_file(map_id)
        p = ci(os.path.join(SHARE, "mapredcell", name)) if name else None
        if p and os.path.exists(p):
            b = open(p, "rb").read()
            w, h = struct.unpack_from("<II", b, 0)
            if w and h and len(b) >= 8 + 2 * w * h:
                bad = blocked_attrs()
                attrs = struct.unpack_from("<%dH" % (w * h), b, 8)
                free = bytearray(b"\1") * 65536
                for a in bad: free[a] = 0
                self.walk = bytearray(map(free.__getitem__, attrs))
                self.w, self.h, self.scale = w, h, w / 512.0
                cw, chh = (w + COARSE - 1) // COARSE, (h + COARSE - 1) // COARSE
                cg, half = bytearray(), bytes(int(n * 2 >= COARSE * COARSE) for n in range(256))      # open: at least half of its cells are
                for y in range(0, h, COARSE):       # a row of numbers added up as one long number
                    rows = [self.walk[r * w + x:(r + 1) * w:COARSE].ljust(cw, b"\0") for r in range(y, min(h, y + COARSE)) for x in range(COARSE)]
                    cg += sum(int.from_bytes(r, "little") for r in rows).to_bytes(cw, "little").translate(half)
                self.cw, self.ch_, self.coarse = cw, chh, cg

    @property
    def known(self):
        return self.walk is not None

    def cell(self, x, y):
        return int(x * self.scale), int(y * self.scale)

    def walkable(self, x, y):
        if self.walk is None:
            return True
        cx, cy = self.cell(x, y)
        return 0 <= cx < self.w and 0 <= cy < self.h and self.walk[cy * self.w + cx] == 1

    def nearest_walkable(self, x, y, r=10):
        """(x, y) itself when walkable, else the closest walkable tile centre within r tiles, else None."""
        if self.walkable(x, y):
            return (x, y)
        best = None
        for d in range(1, r + 1):
            for dx in range(-d, d + 1):
                for dy in (-d, d) if abs(dx) != d else range(-d, d + 1):
                    tx, ty = int(x) + dx + 0.5, int(y) + dy + 0.5
                    if self.walkable(tx, ty):
                        dd = (tx - x) ** 2 + (ty - y) ** 2
                        if best is None or dd < best[0]:
                            best = (dd, (tx, ty))
            if best:
                return best[1]
        return None

    def line_clear(self, x0, y0, x1, y1):
        if self.walk is None:
            return True
        dx, dy, walk, w, h, s = x1 - x0, y1 - y0, self.walk, self.w, self.h, self.scale
        n = max(1, int(math.hypot(dx, dy) * 2.5))
        for k in range(n + 1):                      # walkable(), written out: this runs some ten thousand times a second
            t = k / n
            cx, cy = int((x0 + dx * t) * s), int((y0 + dy * t) * s)
            if not (0 <= cx < w and 0 <= cy < h and walk[cy * w + cx] == 1):
                return False
        return True

    def path(self, x0, y0, x1, y1, budget=BUDGET):
        """Waypoints from (x0, y0) to (x1, y1) (the start excluded), or None when there is no way."""
        if self.walk is None or self.line_clear(x0, y0, x1, y1):
            return [(x1, y1)]
        s = self.nearest_walkable(x0, y0, 6)
        g = self.nearest_walkable(x1, y1, 10)
        if not s or not g:
            return None
        key = self._key(s, g, budget)
        if key in self._paths:
            self._paths.move_to_end(key)
            raw = self._paths[key]
        else:
            raw = self._keep(key, self._astar(key[0], key[1], self._open, budget))
        if raw is None:
            return None
        pts = [s] + [self._coarse_pt(cx, cy) for cx, cy in raw[1:-1]] + [g]
        out = self._pull(pts)
        fixed, prev = [], s                         # coarse cells may cut a corner of the fine grid: repair those legs
        for p in out:
            if not self.line_clear(prev[0], prev[1], p[0], p[1]):
                fine = self._astar(self.cell(*prev), self.cell(*p), self._fopen, BUDGET // 2)
                if fine:
                    k1 = 1.0 / self.scale
                    fixed += self._pull([prev] + [((cx + 0.5) * k1, (cy + 0.5) * k1) for cx, cy in fine[1:-1]] + [p])[:-1]
            fixed.append(p)
            prev = p
        out = fixed
        if (x1, y1) != g and self.line_clear(g[0], g[1], x1, y1):
            out.append((x1, y1))
        return out

    def _pull(self, pts):
        """string pulling: from each point straight to the furthest one still in sight"""
        out, cur, i = [], pts[0], 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not self.line_clear(cur[0], cur[1], pts[j][0], pts[j][1]):
                j -= 1
            cur = pts[j]
            out.append(cur)
            i = j
        return out

    def _coarse_pt(self, cx, cy):
        """centre of a walkable cell inside coarse cell (cx, cy) (its own centre is a corner of 4 cells)"""
        best = None
        for dy in range(COARSE):
            for dx in range(COARSE):
                x, y = cx * COARSE + dx, cy * COARSE + dy
                if self._fopen(x, y):
                    d = abs(dx - (COARSE - 1) / 2) + abs(dy - (COARSE - 1) / 2)
                    if best is None or d < best[0]:
                        best = (d, x, y)
        x, y = (best[1], best[2]) if best else (cx * COARSE, cy * COARSE)
        return ((x + 0.5) / self.scale, (y + 0.5) / self.scale)

    def _fopen(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.walk[y * self.w + x] == 1

    def _open(self, cx, cy):
        return 0 <= cx < self.cw and 0 <= cy < self.ch_ and self.coarse[cy * self.cw + cx] == 1

    def _astar(self, s, g, is_open, budget):
        """The cells from s to g, or None.  is_open: self._open (coarse cells) or self._fopen (all cells)."""
        look = self._look(s, g, is_open, budget)
        while True:
            try: next(look)
            except StopIteration as e: return e.value

    def _look(self, s, g, is_open, budget, rest=0):
        """The search itself: a generator that stops for a moment every `rest` cells (find()), its value is the way.
        A cell is one number, x * H + y, in a copy of the grid with a closed border: no tuples and no calls for each of them."""
        if not is_open(*s):
            s = self._near_open(s, is_open)
        if not is_open(*g):
            g = self._near_open(g, is_open)
        if s is None or g is None:
            return None
        if s == g:
            return [s, g]
        T, H = self._bordered(is_open == self._open)
        gx, gy = g[0] + 1, g[1] + 1
        start, goal = (s[0] + 1) * H + s[1] + 1, gx * H + gy
        push, pop, far = heapq.heappush, heapq.heappop, 1e18
        ax, ay = abs(s[0] - g[0]), abs(s[1] - g[1])
        openq = [((ax if ax > ay else ay) + 0.414 * (ay if ax > ay else ax), 0.0, start)]
        came, cost = {start: None}, {start: 0.0}
        n = 0
        while openq:
            _f, c, cur = pop(openq)
            if cur == goal:
                out = []
                while cur is not None:
                    out.append((cur // H - 1, cur % H - 1))
                    cur = came[cur]
                return out[::-1]
            if c > cost[cur]:
                continue
            n += 1
            if n > budget:
                return None
            if rest and not n % rest:
                yield
            x, y = divmod(cur, H)
            right, left, down, up = T[cur + H], T[cur - H], T[cur + 1], T[cur - 1]
            c1, c2 = c + 1, c + 1.414
            for ok, to, nc, nx, ny in ((right, cur + H, c1, x + 1, y), (left, cur - H, c1, x - 1, y), (down, cur + 1, c1, x, y + 1), (up, cur - 1, c1, x, y - 1),
                                       (right and down, cur + H + 1, c2, x + 1, y + 1), (right and up, cur + H - 1, c2, x + 1, y - 1),
                                       (left and down, cur - H + 1, c2, x - 1, y + 1), (left and up, cur - H - 1, c2, x - 1, y - 1)):      # no cutting corners
                if ok and T[to] and nc < cost.get(to, far):
                    cost[to] = nc
                    came[to] = cur
                    ax, ay = abs(nx - gx), abs(ny - gy)
                    push(openq, (nc + ((ax if ax > ay else ay) + 0.414 * (ay if ax > ay else ax)), nc, to))
        return None

    def _bordered(self, coarse):
        """(the grid column by column with a closed border, the height of such a column)"""
        have = self._border.get(coarse)
        if not have:
            g, w, h = (self.coarse, self.cw, self.ch_) if coarse else (self.walk, self.w, self.h)
            have = self._border[coarse] = (bytes(h + 2) + b"".join(b"\0" + bytes(g[x::w]) + b"\0" for x in range(w)) + bytes(h + 2), h + 2)
        return have

    async def find(self, x0, y0, x1, y1, turn, budget=BUDGET):
        """Looks for a long way in small steps, awaiting turn() between them; path() then has it ready."""
        if self.walk is None or math.hypot(x1 - x0, y1 - y0) < 12 or self.line_clear(x0, y0, x1, y1): return
        s, g = self.nearest_walkable(x0, y0, 6), self.nearest_walkable(x1, y1, 10)
        if not s or not g: return
        key = self._key(s, g, budget)
        if key in self._paths: return
        look = self._look(key[0], key[1], self._open, budget, 200)
        while True:
            try: next(look)
            except StopIteration as e: return self._keep(key, e.value)
            await turn()

    def _key(self, s, g, budget):
        return ((int(s[0] * self.scale) // COARSE, int(s[1] * self.scale) // COARSE), (int(g[0] * self.scale) // COARSE, int(g[1] * self.scale) // COARSE), budget)

    def _keep(self, key, raw):
        self._paths[key] = raw
        if len(self._paths) > 400:
            self._paths.popitem(last=False)
        return raw

    def _near_open(self, c, is_open, r=6):
        for d in range(1, r + 1):
            for dx in range(-d, d + 1):
                for dy in range(-d, d + 1):
                    if is_open(c[0] + dx, c[1] + dy):
                        return (c[0] + dx, c[1] + dy)
        return None


class Walled(WalkGrid):
    """The private copy of a map with walls that come and go (colosseum.py): the map's grid without the tiles they stand on."""
    def __init__(self, base):
        self.__dict__.update(base.__dict__); self.base = base; self.walk, self.coarse = bytearray(base.walk), bytearray(base.coarse); self._paths, self._border = OrderedDict(), {}

    def wall(self, x, y, up, r=1):
        """A wall around (x, y) is there now, or no longer."""
        (x0, y0), (x1, y1) = self.cell(x - r, y - r), self.cell(x + r, y + r); w = self.w
        for cy in range(y0, y1):
            for cx in range(x0, x1): self.walk[cy * w + cx] = 0 if up else self.base.walk[cy * w + cx]
        for gy in range(y0 // COARSE, (y1 - 1) // COARSE + 1):
            for gx in range(x0 // COARSE, (x1 - 1) // COARSE + 1):
                n = sum(self.walk[(gy * COARSE + j) * w + gx * COARSE + i] == 1 for j in range(COARSE) for i in range(COARSE)); self.coarse[gy * self.cw + gx] = int(n * 2 >= COARSE * COARSE)
        self._paths.clear(); self._border.clear()


_grids, walled = {}, {}


def grid(map_id):
    if map_id >= 2000:                              # the private copy of a map: its own walls, else like the map itself
        if map_id in walled: return walled[map_id]
        from ..square import client_map
        map_id = client_map(map_id)
    if map_id not in _grids:
        try:
            _grids[map_id] = WalkGrid(map_id)
        except Exception:
            log.exception("walk grid of map %s", map_id)
            g = WalkGrid.__new__(WalkGrid)
            g.map_id, g.walk, g.w, g.h, g.scale, g._paths, g._border = map_id, None, 0, 0, 1.0, OrderedDict(), {}
            _grids[map_id] = g
    return _grids[map_id]


# ---------------------------------------------------------------- map graph
class Edge:
    __slots__ = ("src", "dst", "kind", "at", "to", "warp", "npc", "fly", "unit", "cost", "level")

    def __init__(self, src, dst, kind, at, to, **k):
        self.src, self.dst, self.kind, self.at, self.to = src, dst, kind, at, to
        self.warp, self.npc, self.fly, self.unit = k.get("warp"), k.get("npc"), k.get("fly"), k.get("unit")
        self.cost, self.level = k.get("cost", 0), k.get("level", 0)

    def __repr__(self):
        return "<%s %d->%d at %s>" % (self.kind, self.src, self.dst, self.at)


_edges = None


def usable_map(m):
    from .. import square as SQ, siege as SG
    info = data().maps.get(m)
    return bool(info) and not info.get("dungeon") and m not in NO_ROUTE_MAPS and m < SQ.INSTANCE and m != SG.MAP


def edges():
    """{map: [Edge, ..]} of every way out of a map."""
    global _edges
    if _edges is not None:
        return _edges
    out = defaultdict(list)
    locs = pcdata.tables().locations
    for wid, w in data().warps().items():
        a, b = locs.get(w["from_loc"]), locs.get(w["to_loc"])
        if not a or not b or w.get("siege") or w.get("dungeon") or a["map"] == b["map"] or not (a["x"] or a["y"]):
            continue
        if usable_map(a["map"]) and usable_map(b["map"]):
            out[a["map"]].append(Edge(a["map"], b["map"], "warp", (a["x"], a["y"]), (b["x"], b["y"]), warp=wid))
    for m in list(data().maps):
        if not usable_map(m):
            continue
        try:
            npcs = data().npcs(m)
        except Exception:
            continue
        for n in npcs:
            for jt, ji in data().npc_jobs(n["idx"])["jobs"]:
                if jt in gates.TRAVEL:
                    for unit, u in data().teleport(ji).items():
                        loc = locs.get(u["loc"])
                        if loc and usable_map(loc["map"]) and loc["map"] != m:
                            out[m].append(Edge(m, loc["map"], "tele", (n["x"], n["y"]), (loc["x"], loc["y"]),
                                               npc=n["idx"], fly=ji, unit=unit, cost=u["cost"], level=u["level"]))
                elif jt == gates.JOB:
                    to = gates.GATES.get((m, n["idx"]))
                    if to and to[0][0] != m and usable_map(to[0][0]):
                        out[m].append(Edge(m, to[0][0], "gate", (n["x"], n["y"]), (to[0][1], to[0][2]), npc=n["idx"]))
    _edges = dict(out)
    log.info("bot map graph: %d maps with exits, %d edges", len(_edges), sum(len(v) for v in _edges.values()))
    return _edges


def route(src, dst, level=999, money=10 ** 12, banned=()):
    """Fewest-hop list of Edges from map src to map dst (teleporters the character may use), [] if src == dst,
    None when there is no way."""
    if src == dst:
        return []
    E = edges()
    prev = {src: None}
    q = [(0, 0, src)]
    seq = 0
    while q:
        c, _s, m = heapq.heappop(q)
        if m == dst:
            out = []
            while prev[m] is not None:
                e = prev[m]
                out.append(e)
                m = e.src
            return out[::-1]
        for e in E.get(m, ()):
            if e.dst in prev or (e.src, e.dst, e.kind, e.at) in banned:
                continue
            if e.kind == "tele" and (e.level > level or e.cost > money):
                continue
            prev[e.dst] = e
            seq += 1
            heapq.heappush(q, (c + 1, seq, e.dst))
    return None


def reachable(src, level=999, money=10 ** 12, max_hops=4):
    """{map: hops} reachable from src."""
    E = edges()
    seen = {src: 0}
    frontier = [src]
    for hop in range(1, max_hops + 1):
        nxt = []
        for m in frontier:
            for e in E.get(m, ()):
                if e.dst in seen or (e.kind == "tele" and (e.level > level or e.cost > money)):
                    continue
                seen[e.dst] = hop
                nxt.append(e.dst)
        frontier = nxt
    return seen


# ---------------------------------------------------------------- hunting grounds
class Ground:
    __slots__ = ("map", "mob", "level", "x", "y", "n", "aggressive", "name", "pvp")

    def __repr__(self):
        return "<ground map %d %s lv%d (%d,%d) x%d>" % (self.map, self.name, self.level, self.x, self.y, self.n)


_grounds = None


def grounds():
    """Every group of 3+ spawn points of one monster within a 48-tile square, on maps a bot may travel to."""
    global _grounds
    if _grounds is not None:
        return _grounds
    out = []
    mons = data().monsters
    for m, info in data().maps.items():
        if not usable_map(m):
            continue
        try:
            spawns = data().spawns(m)
        except Exception:
            continue
        buckets = defaultdict(list)
        for idx, _rs, x, y in spawns:
            st = mons.get(idx)
            if not st or st.get("aura") or not st.get("exp") or st.get("level", 0) <= 0:
                continue
            buckets[(idx, int(x) // 48, int(y) // 48)].append((x, y))
        for (idx, _bx, _by), pts in buckets.items():
            if len(pts) < 3:
                continue
            st = mons[idx]
            gr = Ground()
            gr.map, gr.mob, gr.level, gr.n = m, idx, int(st["level"]), len(pts)
            cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            near = min(pts, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
            gr.x, gr.y = near                       # snapped to the walk grid when a bot goes there
            gr.aggressive = bool(st.get("aggressive"))
            gr.name = st.get("name", "")
            gr.pvp = bool(info.get("pvp"))
            out.append(gr)
    _grounds = out
    log.info("bot hunting grounds: %d", len(out))
    return out


def town_of(ch):
    """The bot's home town map: its return point's map (Braiken 0 or Loa 7 for new characters)."""
    return ch.get("rmap", 0)


def npcs_with_job(map_id, want):
    """[(npc dict, job position k, job type, job index)] of NPCs on a map whose jobs pass want(jt, ji)."""
    out = []
    try:
        npcs = data().npcs(map_id)
    except Exception:
        return out
    for n in npcs:
        for k, (jt, ji) in enumerate(data().npc_jobs(n["idx"])["jobs"]):
            if want(jt, ji):
                out.append((n, k, jt, ji))
    return out
