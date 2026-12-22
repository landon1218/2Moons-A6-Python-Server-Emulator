"""Random options and sockets on dropped weapons and armor ("Magic", "Noble" and "Divine Noble" items).

How the client reads an item (all checked live, 2026-12-14):
  * option = {u16 index, u8 percent}.  Index is a row of share/item/itemoption_{etc,weapon,armor}.csv and the bonus is
    MinData + (MaxData - MinData) * percent / 100, rounded down.
  * 1-2 options = Magic (light-blue name), 3 = Noble (violet), 4 = Divine Noble (yellow), in the tooltip and, with the
    client patch re/patches/ground_item_rank.py, on the ground.
  * a socket is a u16, 0 = empty.
itemweapon.csv / itemarmor.csv say what a piece can roll: MinOption<n>..MaxOption<n> is the OptionLevel range of its
n-th option, and Wear : Drop Socket <n>EA Rate is 0 where an n-th socket is not allowed.

Chances: server/gear_drops.json (percent of dropped weapons / armor).  Read again whenever the file changes, so edits
from the control panel, the drop editor or a text editor work without a restart.
"""
import json, logging, os, random

from . import items as I

log = logging.getLogger("gear")

PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "gear_drops.json"))
CHANCES = ("option_chance", "socket_chance", "both_chance")
DEFAULTS = {
    "option_chance": 12.0,          # % of dropped gear that has random options
    "socket_chance": 6.0,           # % that has empty sockets
    "both_chance": 0.8,             # % that has options and sockets (rolled first)
    "option_count": [70.0, 22.0, 7.0, 1.0],      # weights of 1, 2 (Magic), 3 (Noble), 4 (Divine Noble) options
    "socket_count": [75.0, 18.0, 5.0, 2.0],      # weights of 1..4 sockets (cut to what the item allows)
    "variants": {"copper": 1.5, "silver": 2.0, "gold": 3.0},     # chances x this for elite monsters
    "variant_chance": 3.5,          # % of monster spawns that are a variant (elite, elemental, giant ...)
    "elite_gear": {"copper": 20.0, "silver": 30.0, "gold": 45.0},    # % per piece of fortified gear an elite drops
    "elite_plus2": {"copper": 10.0, "silver": 25.0, "gold": 50.0},   # % of those pieces that are +2 instead of +1
    "elite_stones": {"copper": 40.0, "silver": 35.0, "gold": 30.0},  # % per Argate / Mavric on copper/silver/gold elites
    "variant_gem_chance": 65.0,     # % chance elemental / tiny / giant variants drop a level-scaled socket stone
    "monsters": {},                 # "monster index": {any of the three chances} instead of the values above
}
_cache = (None, None)


def clean(cfg):
    """A complete, in-range config from whatever is in `cfg`; ValueError names the first bad value."""
    if not isinstance(cfg, dict):
        raise ValueError("expected an object")

    def num(v, what, hi):
        if isinstance(v, bool) or not isinstance(v, (int, float, str)):
            raise ValueError("%s: not a number" % what)
        try:
            v = float(v)
        except ValueError:
            raise ValueError("%s: not a number" % what)
        if not 0 <= v <= hi:                                # also refuses nan
            raise ValueError("%s: must be 0..%g" % (what, hi))
        return v

    out = {k: num(cfg.get(k, DEFAULTS[k]), k, 100) for k in CHANCES + ("variant_chance", "variant_gem_chance")}
    for k in ("option_count", "socket_count"):
        w = cfg.get(k, DEFAULTS[k])
        if not isinstance(w, (list, tuple)) or len(w) != 4:
            raise ValueError("%s: needs 4 weights" % k)
        out[k] = [num(x, k, 1e6) for x in w]
        if sum(out[k]) <= 0:
            raise ValueError("%s: at least one weight must be above 0" % k)
    for k, hi in (("variants", 1000), ("elite_gear", 100), ("elite_plus2", 100), ("elite_stones", 100)):
        d = cfg.get(k, DEFAULTS[k])
        if not isinstance(d, dict):
            raise ValueError("%s: expected an object" % k)
        out[k] = {n: num(d.get(n, v), "%s.%s" % (k, n), hi) for n, v in DEFAULTS[k].items()}
    mons = cfg.get("monsters") or {}
    if not isinstance(mons, dict):
        raise ValueError("monsters: expected an object")
    out["monsters"] = {}
    for mid, o in mons.items():
        if not str(mid).isdigit() or not isinstance(o, dict):
            raise ValueError("monsters.%s: expected a monster index with chances" % mid)
        o = {k: num(o[k], "monsters.%s.%s" % (mid, k), 100) for k in CHANCES if o.get(k) not in (None, "")}
        if o:
            out["monsters"][str(int(mid))] = o
    return out


def config():
    """The current settings (defaults when the file is missing; the last good ones when it does not parse)."""
    global _cache
    try:
        stamp = os.stat(PATH).st_mtime_ns
    except OSError:
        stamp = 0
    if _cache[0] != stamp or _cache[1] is None:
        cfg = _cache[1] or clean({})
        try:
            if stamp:
                with open(PATH, encoding="utf-8") as f:
                    cfg = clean(json.load(f))
            else:
                cfg = clean({})
        except (OSError, ValueError) as e:
            log.error("%s: %s (keeping the previous values)", PATH, e)
        _cache = (stamp, cfg)
    return _cache[1]


def save(cfg):
    """Validate and write the settings; returns them."""
    global _cache
    cfg = clean(cfg)
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=1)
    os.replace(tmp, PATH)
    _cache = (os.stat(PATH).st_mtime_ns, cfg)     # two saves within one clock tick have the same time stamp
    return cfg


def set_monster(mon_idx, chances):
    """Per-monster chances ({} or all blank = back to the global ones)."""
    cfg = json.loads(json.dumps(config()))
    cfg["monsters"][str(int(mon_idx))] = chances
    return save(cfg)


def chances(mon_idx=None, variant=None):
    """(both, option, socket) in % for a drop of this monster."""
    cfg = config()
    own = cfg["monsters"].get(str(mon_idx), {})
    mul = cfg["variants"].get(variant, 1.0) if variant else 1.0
    return tuple(min(100.0, own.get(k, cfg[k]) * mul) for k in ("both_chance", "option_chance", "socket_chance"))


# ---------- rolling ----------
_levels = None      # option level -> [(index, code)]
_ranges = None      # (kind, code) -> [(required level, ranges)] of the pieces that have option ranges


def option_levels():
    global _levels
    if _levels is None:
        _levels = {}
        for idx, o in I.option_table().items():
            for lv in o["levels"]:
                _levels.setdefault(lv, []).append((idx, o["code"]))
    return _levels


def _usable(ranges):
    lv = option_levels()
    return bool(ranges) and all(any(k in lv for k in range(a, b + 1)) for a, b in ranges)


def option_ranges(t):
    """The three OptionLevel ranges of an item.  Pieces without usable ones (a few named sets, some Aloken gear) take
    those of the same kind of piece with the nearest required level."""
    global _ranges
    if _usable(t["opt_ranges"]):
        return t["opt_ranges"]
    if _ranges is None:
        _ranges = {}
        for x in I.table().items.values():
            if x["kind"] in ("weapon", "armor") and _usable(x["opt_ranges"]):
                _ranges.setdefault((x["kind"], x["code"]), []).append((x["reqlv"], x["opt_ranges"]))
    near = _ranges.get((t["kind"], t["code"])) or _ranges.get((t["kind"], 0)) or ()
    return min(near, key=lambda r: abs(r[0] - t["reqlv"]))[1] if near else ()


def can_roll(t):
    return bool(t) and t["kind"] in ("weapon", "armor") and not t["stack"]


def roll_options(t, n):
    """n random options [[index, percent]], each with a different bonus where the tables allow it."""
    out, used, ranges, lv = [], set(), option_ranges(t), option_levels()
    for k in range(n if ranges else 0):
        a, b = ranges[min(k, len(ranges) - 1)]
        rows = lv[random.choice([x for x in range(a, b + 1) if x in lv])]
        rows = [r for r in rows if r[1] not in used] or rows
        idx, code = random.choice(rows)
        used.add(code)
        out.append([idx, random.randint(0, 100)])
    return out


def max_sockets(t):
    n = 0
    for r in t["socket_rates"]:
        if not r:
            break
        n += 1
    return n


def enchant(it, options=0, sockets=0):
    """Give an item dict `options` random options and up to `sockets` empty sockets."""
    t = I.table().get(it["i"])
    if can_roll(t):
        if options:
            it["o"] = roll_options(t, min(4, options))
        if sockets:
            it["s"] = [0] * min(sockets, max_sockets(t))
    return it


def roll(idx, count=None, mon_idx=None, variant=None):
    """A dropped item: new_item(), and for weapons / armor maybe options and / or sockets."""
    it = I.new_item(idx, count)
    if not can_roll(I.table().get(idx)):
        return it
    both, opt, sock = chances(mon_idx, variant)
    r = random.random() * 100
    want_o = r < both + opt
    want_s = r < both or both + opt <= r < both + opt + sock
    cfg = config()
    pick = lambda key: random.choices((1, 2, 3, 4), weights=cfg[key])[0]
    if want_o or want_s:
        enchant(it, pick("option_count") if want_o else 0, pick("socket_count") if want_s else 0)
    return it
