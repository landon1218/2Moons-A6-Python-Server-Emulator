"""What a blow does: the damage formulas of the original servers, read out of their programs (tools in re/a9: calcasm.py, fold.py).

Two generations meet in this game, and each brought its own rules along with numbers made for them:
  A6   classes 0-5, their armour up to level 138, the monsters        re/a6ds/DS.exe  0x526f30 melee, 0x5276a0 magic, 0x528310 .. elements
  A11  classes 6-12, all armour from level 140 on                     re/a9/DS.exe    0x599660, 0x59a1d0, 0x59b6f0 .. (A9, A11's own is not to be had)

A blow has a kind (which attack value it uses) and maybe an element; both come from its ResultCode (process()).
  no element   D = ATK * (100 + pct) % - DEF + flat          then every element the attacker has on top: ATK * DAMAGERATE % + DAMAGEADD
  an element   D = magic ATK * (DAMAGERATE + pct) % + DAMAGEADD + flat          the armour does nothing, only the element's resistance
A critical hit takes the most ATK, the least DEF and D * 150 %.  Then D * (100 - resistance) %, among players * the class's PvP rate, plus the
"absolute" damage nothing stops, which the original's monsters have.  Blocking stops a blow altogether; guarding takes GUARD_EFFICIENCY %
off one that is heavy enough (DEFEATRATE_MIN % of the victim's HP).
A11 has no "- DEF": the armour takes 100 * DEF / (DEF + 125 * level) %, at most 75; its rates count in points a level.  It changed the monsters
along with the formula, to a third of the attack and 2.5 times the defence; our monster.csv has A6's scale, so whoever fights by A11's rule
meets A11's numbers: a11_monsters.json (tools/a11_monsters.py).

An A6 class that wears A11 armour has both: armour_rules.json (tools/armour_rules.py) says how much of a piece counts one by one.
Not known, so not here: A9's table for level differences, the registry setting that cuts blocking among players to a tenth."""
import json, os, random

from .gamedata import TARGET_STATUS_RC, data

ELEMENTS = {"FIRE": "res_fire", "ICE": "res_ice", "LIGHTNING": "res_light", "POISON": "res_poison", "CURSE": "res_curse", "DARK": "res_dark"}
POSITIVE = {"FIRE": "POSITIVE_FIRERESIST_ADD", "ICE": "POSITIVE_ICERESIST_ADD", "LIGHTNING": "POSITIVE_LIGHTNINHRESIST_ADD",
            "POISON": "POSITIVE_POISONRESIST_ADD", "CURSE": "POSITIVE_CURSERESIST_ADD", "DARK": "POSITIVE_DARKRESIST_ADD"}

# ---------- ResultCode -> (attack value, element) ----------
_SINGLE = {103: "range", 106: "range", 105: "magic", 203: "magic", 204: "magic", 210: "range", 211: "range", 415: "range", 601: "max"}
_ELEMENT = {112: "FIRE", 113: "ICE", 114: "LIGHTNING", 115: "POISON", 116: "CURSE", 301: "FIRE", 302: "FIRE", 303: "ICE", 304: "ICE",
            305: "LIGHTNING", 306: "LIGHTNING", 307: "POISON", 308: "POISON", 309: "CURSE", 310: "CURSE", 411: "ICE", 412: "POISON",
            413: "CURSE", 416: "FIRE", 417: "LIGHTNING", 512: "ICE"}
_MONSTER = {301: "FIRE", 303: "ICE", 305: "LIGHTNING", 311: "FIRE", 313: "ICE", 315: "LIGHTNING", 316: "LIGHTNING", 321: "FIRE", 323: "ICE",
            325: "LIGHTNING", 327: "POISON", 329: "CURSE"}      # 1 100 xxx: A6's Monster..@Area; 307, 331 .. 337 are melee


def process(rc):
    """(kind, element) of a ResultCode; anything else than an attack counts as a plain melee hit."""
    sub = rc % 100000
    if rc // 100000 == 11: return ("magic", _MONSTER[sub]) if sub in _MONSTER else ("melee", None)
    if rc // 100000 != 10: return "melee", None
    return ("magic", _ELEMENT[sub]) if sub in _ELEMENT else (_SINGLE.get(sub, "melee"), None)


def blow_of(k):
    """(kind, element, percent, points, (chance, status, ms)) of an attack of monster.csv or servant.csv.
    In place:  value 1 = area, 2 = percent, 3 = points, 4 .. 6 = status.  A projectile: 1 = its row in remote.csv, which has the ResultCode,
    2 = area, 3 = percent, 4 = points, 5 .. 7 = status; eleven rows (Barrad, Kagasel ..) lack the points, so all after is one place early."""
    if not k: return "melee", None, 0, 0, (0, 0, 0)
    rc, a = k["rc"], k["args"]
    if rc // 1000000 == 3 and a[0] > 0:
        from .skilleffects import remotes
        kind, el = process(remotes().get(a[0], {}).get("rc", 0))
        early = a[4] > 100 and not a[6]
        return kind, el, a[2], 0 if early else a[3], tuple(a[3:6] if early else a[4:7])
    if rc == TARGET_STATUS_RC: return "melee", None, 0, 0, tuple(a[0:3])                          # A11: the status comes first
    if rc // 1000000 != 1: return "melee", None, 0, 0, tuple(a[3:6])
    return (*process(rc), a[1], a[2], tuple(a[3:6]))


# ---------- dice ----------
def dice(lo, hi):
    """The original's lo + x % (hi - lo): hi itself never comes up."""
    lo, hi = int(lo), int(hi)
    return random.randrange(lo, hi) if hi > lo else lo


def chance(pct):
    return random.random() * 100 < pct


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


# ---------- A11's curves: points -> percent ----------
def armour_cut(points, level):
    return min(75.0, 100.0 * points / (points + 125.0 * max(1, level))) if points > 0 else 0.0


def monster_cut(points, level):
    return min(75.0, 100.0 * points / (points + 125.0 * (max(1, level) + 6))) if points > 0 else 0.0      # 0x8031c8


def element_cut(points, level):
    return min(85.0, 100.0 * points / (points + 20.0 * max(1, level) + 250)) if points > 0 else 0.0


def magic_cut(points, level):
    return min(85.0, 100.0 * points / (points + 50.0 * max(1, level) + 250)) if points > 0 else 0.0


class still:
    """While a blow is worked out nobody's options change: with still(a, b): .. looks them up once (skilleffects.snapshot)."""
    __slots__ = ("who",)

    def __init__(self, *who): self.who = [x for x in who if hasattr(x, "snapshot") and not x.__dict__.get("_snap")]

    def __enter__(self):
        for x in self.who: x._snap = x.snapshot()

    def __exit__(self, *_):
        for x in self.who: x._snap = None


# ---------- who is hit ----------
class Guard:
    """What stands between a blow and one's HP."""
    __slots__ = ("lo", "hi", "cut", "resist", "block", "guard", "efficiency", "stagger", "hp", "life", "anticrit", "level")

    def __init__(self, **k):
        self.lo = self.hi = 0; self.cut = self.resist = self.block = self.guard = self.efficiency = self.anticrit = 0.0
        self.stagger, self.hp, self.life, self.level = 0, 1, 1, 1
        for n, v in k.items(): setattr(self, n, v)


def monster_rates(st):
    """[block, guard, efficiency] in % and {element: resistance in %} of a monster.csv row.  The rows A11 made (or made anew) count in points
    a level: 980 guard points at level 140 are the 20 % A6's monsters have, 586 of efficiency their 70 %."""
    lv = max(1, st.get("level", 1))
    if st.get("rates", (0,))[0] != lv:
        res = {el: st.get(k, 0) for el, k in ELEMENTS.items()}
        b, g, e = st.get("block", 0), st.get("guard", 0), st.get("guard_eff", 0)
        if e > 90 or b > 6 or g > 30 or any(v > 100 for v in res.values()):
            res = {el: element_cut(v, lv) for el, v in res.items()}
            b, g, e = 100.0 * b / (50 * lv), 100.0 * g / (35 * lv), 100.0 * e / 850
            b, g, e = min(30.0, b), min(75.0, g), min(80.0, e)
        st["rates"] = (lv, [b, g, e], res)
    return st["rates"][1:]


_a11 = None


def a11_monster(m):
    """[least DEF, most DEF, {kind: [least, most]}] of a monster in A11's own table, None if it has no such row"""
    global _a11
    if _a11 is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "a11_monsters.json")) as f: _a11 = {int(k): v for k, v in json.load(f).items()}
        except OSError: _a11 = {}
    return _a11.get(getattr(m, "idx", None))


def a11_attack(m, k, raw):
    """An attack of our table (with all that raised or lowered it since) in A11's numbers"""
    row, kind, share = a11_monster(m), k["kind"] if k else 0, (1 / 3.0, 1 / 3.0)
    base = next((b for b in (data().monsters.get(m.idx) or {}).get("kinds", ()) if b["kind"] == kind), None) if row else None
    if base and str(kind) in row[2]: share = tuple(a / float(max(1, b)) for a, b in zip(row[2][str(kind)], (base["min"], base["max"])))
    return raw[0] * share[0], max(raw) * share[1]


def a11_defence(m):
    """How much more defence it has in A11"""
    row, base = a11_monster(m), data().monsters.get(getattr(m, "idx", None)) or {}
    return row[1] / float(base["def_max"]) if row and row[1] and base.get("def_max") else 2.5


def by_a11(x):
    """Does this player, or the owner of this servant, belong to A11's classes?"""
    x = getattr(x, "owner", x)
    return hasattr(x, "a11") and x.a11()


def monster_guard(m, kind, el, a11):
    from .conditions import mod
    st = m.st; (block, guard, eff), res = monster_rates(st); G = Guard(level=st.get("level", 1), life=max(1, st["hp"]), hp=max(1, getattr(m, "hp", 1)))
    if el: G.resist = clamp(res.get(el, 0) + mod(m, "RESIST_%s_ADD" % el) + mod(m, "RESIST_ALL_ADD"), 0, 75)
    else:
        mul = max(0, 100 + mod(m, "DEFENSE_MUL")) / 100.0; add = mod(m, "DEFENSE_MIN_ADD")
        lo, hi = (max(0, (st.get(k, 0) + add) * mul) for k in ("def_min", "def_max")); hi = max(lo, hi)
        if not a11: G.lo, G.hi = int(lo), int(hi)
        elif kind == "magic": G.cut = magic_cut(mod(m, "BALANCE_MAGIC_REGIST_ADD"), G.level)
        else: G.cut = monster_cut((lo + hi) / 2 * a11_defence(m), G.level)
        if kind == "melee": G.resist = clamp(st.get("res_phys", 0) + mod(m, "RESIST_MELEE_ADD"), 0, 75)
    G.block = clamp(block + mod(m, "RATING_BLOCKING_ADD") + 2.0 * mod(m, "BALANCE_BLOCKING_ADD") / G.level, 0, 100)
    G.guard = clamp(guard + mod(m, "RATING_GUARD_ADD") + 2.0 * mod(m, "BALANCE_GUARD_ADD") / G.level, 0, 100); G.efficiency = eff
    G.stagger = st.get("stagger", 0) + mod(m, "DEFENSE_DEFEATRATE_MUL"); G.anticrit = mod(m, "RATING_CRITICAL_SUB")
    return G


def guard_of(x, kind="melee", el=None, a11=False):
    if hasattr(x, "guard_against"): return x.guard_against(kind, el)
    if getattr(x, "is_pet", False): return Guard(block=100.0)
    if hasattr(x, "mod") or not hasattr(x, "st"): return Guard(hp=x.ch["hp"], life=max(1, x.max_hp() if hasattr(x, "max_hp") else x.ch["hp"]))
    if hasattr(x, "owner") and hasattr(x, "ch"):                 # a servant: only its armour is known (servant.csv).  A siege stone has an owner too
        G = Guard(hp=max(1, x.ch["hp"]), life=max(1, x.st["hp"]), level=x.st.get("level", 1))
        if not el and not by_a11(x): G.lo, G.hi = x.st.get("def_min", 0), x.st.get("def_max", 0)
        elif not el and kind != "magic": G.cut = monster_cut((x.st.get("def_min", 0) + x.st.get("def_max", 0)) / 2, G.level)
        return G
    return monster_guard(x, kind, el, a11)


# ---------- the blow ----------
class Hit:
    __slots__ = ("dmg", "crit", "blocked", "guarded")

    def __init__(self, dmg=0, crit=False, blocked=False, guarded=False):
        self.dmg, self.crit, self.blocked, self.guarded = dmg, crit, blocked, guarded

    def __iter__(self): return iter((self.dmg, self.crit))


def strike(atk, G, kind="melee", el=None, pct=0, flat=0, crit=0.0, power=150.0, own=None, extra=(0, 0), pvp=None, resists=None, a11=False, mult=1.0):
    """One blow.  atk = (least, most), G = Guard of the victim, crit = chance in %, power = critical damage in %,
    own = {element: (DAMAGERATE, DAMAGEADD)} of the attacker, resists(element) = the victim's resistance in %, pvp = (physical, magical) rate in %."""
    if chance(G.block): return Hit(blocked=True)
    # A6 rolls 0..99 <= rate, so there is always one chance in a hundred; A11 is exact
    rate = clamp(crit - G.anticrit, 0, 100); is_crit = chance(rate) if a11 else dice(0, 100) <= rate
    a = max(atk) if is_crit else dice(*atk); own = own or {}; rest = 0.0
    more = max(extra) if is_crit else dice(*extra)
    if el:
        r, add = own.get(el, (0, 0)); d = a * (r + pct) / 100.0 + add + flat
    else:
        d = (a * (100 + pct) / 100.0 - (G.lo if is_crit else dice(G.lo, G.hi)) + flat) * (100 - G.cut) / 100.0
        if kind != "magic" and resists:
            for e, (r, add) in own.items():
                if r > 0 or add > 0: rest += max(0.0, a * max(0, r) / 100.0 + max(0, add)) * (100 - clamp(resists(e), 0, 100)) / 100.0
    if is_crit: d = d * power / 100.0
    d = max(0.0, d * (100 - G.resist) / 100.0)
    if pvp:
        d *= pvp[1 if el or kind == "magic" else 0] / 100.0; rest *= pvp[1] / 100.0
    d = max(1, int((d + rest + more) * mult))
    guarded = guards(d, G, bool(pvp))
    if guarded: d = max(1, int(d * (100 - G.efficiency) / 100.0))
    return Hit(d, is_crit, False, guarded)


def guards(d, G, pvp=False):
    """Is a blow of d guarded?  Only one that would stagger (0x534db0), and none that kills; players against each other half as often (formula.ini
    nPKDefeatRate, byPKGuardRate)."""
    if d >= G.hp or G.guard <= 0: return False
    pct, rate = 100.0 * d / max(1, G.life), G.guard
    if pvp: pct, rate = pct * 0.5, rate * 0.5
    return pct >= G.stagger and chance(rate)


# ---------- a player ----------
A11_POINTS = {"STR": 1.4, "DEX": 2.0, "SPR": 1.5}              # critical points of a stat point, all classes
# pcclass.csv of A11, rows our file does not have.  Block points per STR, magic resistance per level, miss: level and addition
BLOCK_STR = {6: 0.6, 7: 0.6, 9: 0.4, 10: 0.4, 11: 0.8, 12: 0.6}
MAGIC_LEVEL = {6: 11, 7: 12, 9: 9, 10: 7, 11: 7, 12: 12}
MISS = {6: (11, 350), 7: (11, 350), 9: (9, 300), 10: (12, 300), 11: (11, 300), 12: (11, 350)}
# where the A6 server's own pcclass.csv differs from the client's, which is the one in data/share
SERVER_FACTOR = {(1, "BLOCKDEX_FACTOR"): 0.01, (2, "GUARDDEX_FACTOR"): 0.01}
CRIT_STAT = {"melee": ("str", 0.04), "range": ("dex", 0.036), "magic": ("spr", 0.035)}       # formula.ini: % a stat point, A6
_rules = None


def armour_rules():
    global _rules
    if _rules is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "armour_rules.json")) as f: r = json.load(f)
        except OSError: r = {}
        _rules = ({int(k): v for k, v in r.get("armour", {}).items()}, frozenset(r.get("status", ())))
    return _rules


# A11's share/combo/combo.csv: how far (tiles) each swing of a combo reaches round its target, 0 = only the target (ResultCode 1000201, Arg0 / 128).
# Only the classes A11 brought; the old ones swing by A6's table, which has no such swings.  (class, weapon style): swing 0..4
SWEEPS = {(6, 25): (0, 0, 0, 2, 2), (6, 27): (0, 0, 2, 2, 2), (7, 34): (1, 1, 1, 1, 1), (9, 31): (1, 1, 1, 1, 1),
          (10, 29): (0, 0, 1, 2, 2), (11, 30): (1, 1, 1, 2, 2), (12, 32): (2, 2, 0, 0, 2)}


def sweep_radius(cls, style, swing):
    row = SWEEPS.get((cls, style)); return float(row[swing]) if row and 0 <= swing < len(row) else 0.0


_pcrate = None


def pc_rate(sk, level, step):
    """% of a skill's damage that players take, for A11's classes (A9 0x599dfc); None = the class's rate"""
    global _pcrate
    if _pcrate is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "a11_pcrate.json")) as f: _pcrate = json.load(f)
        except OSError: _pcrate = {}
    v = _pcrate.get(sk.file)
    return v.get(str(sk.combo_index(level, step))) if isinstance(v, dict) else v


_shares = None


def shares():
    """{skill file: {combo number: number of blows its damage is split into}}"""
    global _shares
    if _shares is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "blow_shares.json")) as f: _shares = json.load(f)
        except OSError: _shares = {}
    return _shares


def share(sk, level, step):
    """The part of its damage a step deals.  At higher levels some skills strike two to three times where they used to strike once (A11's look,
    tools/fix_145_skills.py); each blow is worked out like the one of old and counts for a half or a third (blow_shares.json)."""
    return 1.0 / shares().get(sk.file, {}).get(str(sk.combo_index(level, step)), 1)


class CombatMixin:
    """The fighting values of a GameSession.  Needs ch, cls(), stat(), mod(), gear_opts(), fit_gear(), statuses, weapon()."""

    # the attack value of a class's own skills; a swing of the weapon is something else: basic_kind()
    PRIMARY = {0: "melee", 1: "range", 2: "magic", 3: "melee", 4: "magic", 5: "melee", 9: "magic"}

    def factor(self, name):
        return SERVER_FACTOR.get((self.ch["cls"], name)) or self.cls()[name]

    def a11(self):
        return self.ch["cls"] > 5

    def main_kind(self):
        return self.PRIMARY.get(self.ch["cls"], "melee")

    def basic_kind(self):
        """An ordinary attack (share/combo/combo.csv of the A6 server and of A11): bows and the Segnale's whip shoot, everybody else swings, mages
        and wizards with their staff as well."""
        w = self.weapon() if self.ch["cls"] == 1 else None
        return "range" if self.ch["cls"] == 4 or w and w.get("code") in (10, 11) else "melee"

    def attack_base(self, kind=None):
        """Attack of level and stats, what the Stats window shows without a weapon (verified live: STR 6 Lv3 -> Atk 30, SPR 2 Lv3 -> 10)."""
        c, lv, kind = self.cls(), self.ch["level"], kind or self.main_kind()
        s, r = {"range": ("dex", "RANGE"), "magic": ("spr", "MAGIC")}.get(kind, ("str", "MELEE"))
        return max(1.0, self.stat(s) * c["%s_%sDAMAGE_RATIO" % (s.upper(), r)] + lv * c["LEVEL_%sDAMAGE_RATIO" % r])

    def attack_range(self, kind=None):
        """(least, most) of one swing: (level + stats + weapon) * (1 + the percent options), then the flat ones."""
        kind = kind or self.main_kind()
        base, w, magic = self.attack_base(kind), self.weapon(), kind == "magic"
        lo, hi = (w["magic"] if magic else w["melee"]) if w else (0, 0); more = 1.0
        off = None if magic or not w else self.second_weapon(w)
        if off:                                                  # two weapons: each swing is one of them, 15 % harder (formula.ini wDualWeight)
            if random.random() < 0.5: lo, hi = off["melee"]
            more = 1.15
        mul = self.mod("DAMAGE_MAGICAL_MUL" if magic else "DAMAGE_PHYSICAL_MUL")
        low = self.mod("DAMAGE_MINMAGICAL_ADD" if magic else "DAMAGE_MINPHYSICAL_ADD"); high = self.mod("DAMAGE_MAXMAGICAL_ADD" if magic else "DAMAGE_MAXPHYSICAL_ADD")
        if kind == "range": mul += self.mod("RANGE_DAMAGE_RANGECAL_MUL"); low += self.mod("RANGE_DAMAGE_MINRANGECAL_ADD")      # A11: bow / crossbow damage
        f = max(0.0, 1 + mul / 100.0)
        a, b = ((base + lo) * f + low) * more, ((base + max(lo, hi)) * f + low + high) * more
        return max(1, int(a)), max(1, int(a), int(b))

    def second_weapon(self, w):
        """The weapon in the other hand, if there is one."""
        from . import pcdata
        fit = dict(self.fit_gear())
        if pcdata.POS_WEAPON not in fit or pcdata.POS_SHIELD not in fit: return None
        o = data().weapons.get(fit[pcdata.POS_SHIELD]["i"])
        return o if o and o["code"] not in (10, 11, 14) and o["melee"][1] > 1 else None

    def attack(self, kind=None):
        return dice(*self.attack_range(kind))

    def elements(self):
        """{element: (percent of the attack, points)} that go with every weapon hit"""
        out = {}
        for el in ELEMENTS:
            r, add = clamp(self.mod("DAMAGERATE_%s_ADD" % el), 0, 250), self.mod("DAMAGEADD_%s_ADD" % el)
            if r or add: out[el] = (r, max(0, add))
        return out

    # ---- armour ----
    def armour(self):
        """((least, most) taken off one by one, points for the curve)"""
        from . import items as I
        c, lv, T, (split, big) = self.cls(), self.ch["level"], I.table(), armour_rules()
        one, curve = self.stat("con") * c["CON_DEFENSE_RATIO"] + lv * c["LEVEL_DEFENSE_RATIO"], 0.0
        for _, it in self.fit_gear():
            i = I.norm(it)["i"]; d = (T.get(i) or {}).get("dfn", 0)
            if d: k = split.get(i, d); one += k; curve += d - k
        low, high = self.mod("DEFENSE_MIN_ADD"), self.mod("DEFENSE_MAX_ADD")
        a, b = self.big_defence(big); low -= a; high -= b; curve += a + b / 2.0
        mul = max(0.0, 1 + self.mod("DEFENSE_MUL") / 100.0)
        if self.a11(): return (0, 0), max(0.0, (one + low + high / 2.0 + curve) * mul)
        lo = max(0, int((one + low) * mul))
        return (lo, max(lo, int((one + low + high) * mul))), max(0.0, curve * mul)

    def big_defence(self, big):
        """(DEFENSE_MIN_ADD, DEFENSE_MAX_ADD) that come from A11's statuses and its Hellion passives, whose points are for the curve"""
        from .skilleffects import statuses
        from . import conditions as CO
        lo, hi = getattr(self, "hellion_defence", lambda: 0)(), 0
        for sid in self.statuses:
            if sid in big:
                for code, v in statuses().by_idx.get(sid, {}).get("opts", ()):
                    if code == "DEFENSE_MIN_ADD": lo += v * CO.stacks(self, sid)
                    elif code == "DEFENSE_MAX_ADD": hi += v * CO.stacks(self, sid)
        return lo, hi

    def defense(self):
        """All of it, as the Stats window counts"""
        (lo, _), curve = self.armour()
        return lo + int(curve)

    def resist(self, code):
        """Resistance in %, RESIST_<element>_ADD + RESIST_ALL_ADD (at most 75) and what A11's points (POSITIVE_..) make at this level."""
        el = code[7:-4]; pts = self.mod(POSITIVE[el]) + self.mod("POSITIVE_ALLRESIST_ADD") if el in POSITIVE else 0
        return min(85.0, clamp(self.mod(code) + self.mod("RESIST_ALL_ADD"), 0, 75) + element_cut(pts, self.ch["level"]))

    def element_resist(self, el):
        return self.resist("RESIST_%s_ADD" % el)

    def magic_resist(self):
        """% off a spell without element"""
        lv = self.ch["level"]
        return magic_cut(lv * MAGIC_LEVEL.get(self.ch["cls"], 0) + max(0, self.mod("BALANCE_MAGIC_REGIST_ADD")), lv)

    # ---- rates, all in % ----
    def rate(self, code):
        """RATING_CRITICAL_ADD, RATING_BLOCKING_ADD, RATING_GUARD_ADD: whole percents wherever they come from."""
        return float(self.mod(code))

    def crit_chance(self, kind=None):
        lv, pts, kind = self.ch["level"], self.mod("BALANCE_DEATHBLOW_ADD"), kind or self.main_kind()
        if self.a11(): own = 0; pts += sum(self.stat(k.lower()) * f for k, f in A11_POINTS.items())
        else: k, f = CRIT_STAT.get(kind, CRIT_STAT["melee"]); own = int(self.stat(k) * f)
        return clamp(own + pts / float(max(1, lv)) + self.rate("RATING_CRITICAL_ADD"), 0, 75)

    def crit_power(self):
        """Damage of a critical hit in %: 150, and A11's Vitality (15 points = 1 %)."""
        return clamp(150 + self.mod("DAMAGERATE_CRITICAL_ADD") + self.mod("BALANCE_VITALITY_ADD") / 15.0, 0, 300 if self.a11() else 250)

    def block_rate(self):
        """Weapon and shield bring theirs along (itemweapon.csv), the rest is DEX (and STR for A11's classes)."""
        from . import pcdata
        c, lv = self.cls(), max(1, self.ch["level"]); pts, own = self.mod("BALANCE_BLOCKING_ADD"), 0
        if self.a11(): pts += self.stat("dex") * self.factor("BLOCKDEX_FACTOR") + self.stat("str") * BLOCK_STR.get(self.ch["cls"], 0)
        else: own = int(self.stat("dex") * self.factor("BLOCKDEX_FACTOR"))
        gear = sum((data().weapons.get(it["i"]) or {}).get("block", 0) for pos, it in self.fit_gear() if pos in (pcdata.POS_WEAPON, pcdata.POS_SHIELD))
        return clamp(own + gear + 2.0 * pts / lv + self.rate("RATING_BLOCKING_ADD"), 0, c["BLOCKRATE_MAX"])

    def guard_rate(self):
        c, lv = self.cls(), max(1, self.ch["level"]); pts, own = self.mod("BALANCE_GUARD_ADD"), c["GUARD_RATE"]
        if self.a11(): pts += self.stat("dex") * self.factor("GUARDDEX_FACTOR")
        else: own += int(self.stat("dex") * self.factor("GUARDDEX_FACTOR"))
        return clamp(own + 2.0 * pts / lv + self.rate("RATING_GUARD_ADD"), 0, c["GUARDRATE_MAX"])

    def guard_efficiency(self):
        return clamp(self.cls()["GUARD_EFFICIENCY"] + self.mod("BALANCE_VITALITY_ADD") / 12.5, 0, 90 if not self.a11() else 80)

    def miss_rate(self):
        """A11's classes miss now and then; "Hit" (BALANCE_MARK_ADD) is against it.  A6 has no such thing."""
        if self.ch["cls"] not in MISS: return 0.0
        lv, (a, b) = max(1, self.ch["level"]), MISS[self.ch["cls"]]
        return max(0.0, 100.0 * lv / (a * lv + b) - (1.5 * lv + self.mod("BALANCE_MARK_ADD")) / lv)

    def guard_against(self, kind, el):
        (lo, hi), curve = self.armour(); lv = self.ch["level"]; G = Guard(level=lv, hp=max(1, self.ch["hp"]), life=max(1, self.max_hp()))
        if el: G.resist = self.element_resist(el)
        else:
            G.lo, G.hi = lo, hi
            G.cut = armour_cut(curve, lv) if kind != "magic" or not self.a11() else 0.0
            G.resist = clamp(self.mod("RESIST_MELEE_ADD"), 0, 75) if kind == "melee" else self.magic_resist() if kind == "magic" else 0.0
        G.block, G.guard, G.efficiency = self.block_rate(), self.guard_rate(), self.guard_efficiency()
        G.stagger = self.cls()["DEFEATRATE_MIN"] + self.mod("DEFENSE_DEFEATRATE_MUL"); G.anticrit = self.mod("RATING_CRITICAL_SUB")
        return G

    def hit(self, x, kind=None, el=None, pct=0, flat=0, pvp=False, mult=1.0, pcrate=None):
        """This player's blow on x -> Hit.  pcrate = the skill's own rate against players, see pc_rate()"""
        with still(self, x): return self._hit(x, kind, el, pct, flat, pvp, mult, pcrate)

    def _hit(self, x, kind, el, pct, flat, pvp, mult, pcrate):
        kind = kind or self.basic_kind()
        if kind == "max": kind = max("melee", "magic", key=lambda n: self.attack_range(n)[1])
        G = guard_of(x, kind, el, self.a11()); c = self.cls()
        if self.a11() and chance(self.miss_rate()): return Hit(blocked=True)
        if pvp: G.hp += max(0, getattr(x, "shield", 0))
        res = (lambda e: x.element_resist(e)) if hasattr(x, "element_resist") else (lambda e: monster_rates(x.st)[1].get(e, 0)) if hasattr(x, "st") else (lambda e: 0)
        h = strike(self.attack_range(kind), G, kind, el, pct, flat, self.crit_chance(kind), self.crit_power(), self.elements(),
                   pvp=None if not pvp else (pcrate, pcrate) if pcrate is not None else (c["PC_PHYSICAL_DAMAGERATE"], c["PC_MAGICAL_DAMAGERATE"]), resists=res, a11=self.a11(), mult=mult)
        if pvp and h.dmg: h.dmg = max(1, int(square(self, x, h.dmg)))
        return h


# DK Square's own options, in the order the original takes them off (0x517b00)
_SQUARE = ("FIRERESIST", "ICERESIST", "CURSERESIST", "POSIONRESIST", "LIGHTINGRESIST", "ALLMAGICRESIST", "ALLPHYSICSRESIST")


def square(a, v, d):
    for n in _SQUARE: d -= d * v.mod("PC_DAMAGE_%s_MUL" % n) / 100.0 + v.mod("PC_DAMAGE_%s_ADD" % n)
    d += d * a.mod("PC_DAMAGE_DAMAGE_MUL") / 100.0 + a.mod("PC_DAMAGE_DAMAGE_ADD")
    return d - d * v.mod("PC_DAMAGE_ARMOR_MUL") / 100.0 - v.mod("PC_DAMAGE_ARMOR_ADD")


def monster_hit(m, x, k, raw, mult=1.0, a11=False):
    """A blow of a monster or servant -> Hit.  k = its row (None: a plain swing), raw = (least, most) attack, a11 = a servant of an A11 class"""
    from .conditions import mod
    kind, el, pct, flat, _ = blow_of(k); own = {}
    if getattr(m, "statuses", None) and kind != "magic":
        own = {e: (max(0, mod(m, "DAMAGERATE_%s_ADD" % e)), max(0, mod(m, "DAMAGEADD_%s_ADD" % e))) for e in ELEMENTS}
    if by_a11(x) and not hasattr(m, "owner"): raw = a11_attack(m, k, raw)
    with still(x):
        return strike((raw[0], max(raw)), guard_of(x, kind, el, a11), kind, el, pct, flat, max(0, mod(m, "RATING_CRITICAL_ADD")), 150.0, own,
                      (k or {}).get("abs", (0, 0)), resists=getattr(x, "element_resist", None) or (lambda e: 0), mult=mult)
