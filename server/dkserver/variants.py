"""Monster variants: elites (copper / silver / gold), elemental monsters and the size / EXP variants.

  * id     -> the badge over the name plate (client patch re/patches/monster_scale.py, BADGES[id - 1]).
  * hp / atk / def / exp / speed -> multipliers on the monster.csv row.
  * drops  -> items every kill drops (the elite's own Argate and Mavric); gear = how many pieces of fortified gear it
    can drop on top.  How often variants spawn and drop that gear: server/gear_drops.json (gearrolls.py).
  * element-> every hit is of that element (cut by the victim's resistance) and may leave its status behind.

Elemental look: S->C 0x5040000 ends in 8 status bytes (payload +0x30).  The client (0x5395d0) plays the looping body
effect modeleffect.csv (19, byte, 0, 2) on the monster for each one, so no client change is needed for these.
"""
import random

from . import gearrolls as GR
from . import items as I
from .gamedata import data

MIN_LEVEL = 15

VARIANTS = {
    "gold":   {"id": 1, "scale": 1.15, "hp": 3.5,  "atk": 2.1,  "def": 2.0,  "exp": 3.5,  "speed": 1.05, "weight": 2,
               "drops": [9902, 9906], "gear": 2},   # Gold Argate + Mavric (rolled, not guaranteed)
    "silver": {"id": 2, "scale": 1.10, "hp": 2.6,  "atk": 1.75, "def": 1.65, "exp": 2.25, "speed": 1.02, "weight": 4,
               "drops": [9903, 9905], "gear": 1},   # Silver Argate + Mavric (rolled, not guaranteed)
    "copper": {"id": 3, "scale": 1.05, "hp": 2.0,  "atk": 1.45, "def": 1.4,  "exp": 1.65, "speed": 1.0,  "weight": 6,
               "drops": [9901, 9904], "gear": 1},   # Copper Argate + Mavric (rolled, not guaranteed)
    "flame":  {"id": 4, "scale": 1.15, "hp": 2.4,  "atk": 2.1,  "def": 1.4,  "exp": 2.0,  "speed": 1.1,  "weight": 11, "element": "fire"},
    "toxic":  {"id": 5, "scale": 1.10, "hp": 2.7,  "atk": 1.7,  "def": 1.5,  "exp": 2.0,  "speed": 0.95, "weight": 11, "element": "poison"},
    "giant":  {"id": 6, "scale": 1.80, "hp": 4.5,  "atk": 2.4,  "def": 1.8,  "exp": 2.75, "speed": 0.68, "weight": 9},
    "small":  {"id": 7, "scale": 0.55, "hp": 1.35, "atk": 1.35, "def": 1.2,  "exp": 1.4,  "speed": 1.55, "weight": 10},
    "exp":    {"id": 8, "scale": 1.20, "hp": 2.2,  "atk": 1.5,  "def": 1.5,  "exp": 5.5,  "speed": 1.0,  "weight": 2,  "aura": (99,)},
    # id 9 = the Shadow Akris world boss (world.SHADOW_VARIANT_ID)
    "frost":  {"id": 10, "scale": 1.10, "hp": 2.6, "atk": 1.75, "def": 1.55, "exp": 2.0,  "speed": 0.95, "weight": 11, "element": "ice"},
    "storm":  {"id": 11, "scale": 1.10, "hp": 2.2, "atk": 1.95, "def": 1.35, "exp": 2.0,  "speed": 1.2,  "weight": 11, "element": "lightning"},
    "cursed": {"id": 12, "scale": 1.10, "hp": 2.5, "atk": 1.85, "def": 1.5,  "exp": 2.0,  "speed": 1.0,  "weight": 11, "element": "curse"},
}
DEFAULT_WEIGHT = 10

# 10 tiers of socket stones in itemetc.csv (Type=1 Code=0), ascending bonus value, scaled by mob level:
#   elemental damage stones (Opt 88..92), Magic Attack Pyramids (Opt 35) for tiny, Physical Attack Rhombuses (Opt 32) for giant.
VARIANT_GEMS = {
    "flame":  (6330, 6340, 6355, 6370, 6385, 6400, 6415, 6430, 6445, 6460),   # Attack Bead (+Fire)
    "frost":  (6331, 6341, 6356, 6371, 6386, 6401, 6416, 6431, 6446, 6461),   # Attack Cube (+Ice)
    "storm":  (6332, 6342, 6357, 6372, 6387, 6402, 6417, 6432, 6447, 6462),   # Attack Sphere (+Lightning)
    "toxic":  (6333, 6343, 6358, 6373, 6388, 6403, 6418, 6433, 6448, 6463),   # Attack Skull (+Poison)
    "cursed": (6334, 6344, 6359, 6374, 6389, 6404, 6419, 6434, 6449, 6464),   # Attack Crystal (+Curse)
    "small":  (6309, 6338, 6353, 6368, 6383, 6398, 6413, 6428, 6443, 6458),   # Pyramid (+Magic Attack)
    "giant":  (6307, 6337, 6352, 6367, 6382, 6397, 6412, 6427, 6442, 6457),   # Rhombus (+Physical Attack)
}

# aura  = modeleffect.csv code2 of the looping effects round the body (picked by eye in game)
# resist= status.csv / itemoption.csv code that lowers the damage
# status= status.csv row left on the victim (its icon, text and body effect), chance per hit, duration, and for the
#         damage-over-time ones the share of the hit dealt every 2 s (the table's own values are far above low levels)
ELEMENTS = {
    "fire":      {"aura": (36,), "resist": "RESIST_FIRE_ADD",      "status": 6012, "chance": 0.25, "ms": 6000, "dot": 0.30},
    "poison":    {"aura": (37,), "resist": "RESIST_POISON_ADD",    "status": 6002, "chance": 0.35, "ms": 10000, "dot": 0.20},
    "ice":       {"aura": (32,), "resist": "RESIST_ICE_ADD",       "status": 6020, "chance": 0.30, "ms": 4000},
    "lightning": {"aura": (35, 164), "resist": "RESIST_LIGHTNING_ADD", "status": 6015, "chance": 0.12, "ms": 1500},
    "curse":     {"aura": (249,), "resist": "RESIST_CURSE_ADD",     "status": 6051, "chance": 0.30, "ms": 8000},
}
RESIST_CAP = 75            # % of elemental damage gear and buffs can take off


def pick():
    """A random variant name by weight."""
    names = list(VARIANTS)
    return random.choices(names, weights=[VARIANTS[n].get("weight", DEFAULT_WEIGHT) for n in names])[0]


def eligible(idx):
    """Can this monster.csv row be a variant?  Level 15+ monsters that walk and fight, bosses and dungeon monsters
    included; starter mobs under level 15, boxes, coffins, statues and stationary objects stay normal."""
    m = data().monsters.get(idx)
    return bool(m) and m.get("level", 0) >= MIN_LEVEL and not m.get("aura") and m["run"] > 0 and (
        m["atk_max"] > 0 or any(k.get("max", 0) > 0 for k in m["kinds"]))


def gem_for(variant, level):
    """Socket stone index for an elemental / small / giant variant scaled to the mob's level (10 tiers)."""
    tiers = VARIANT_GEMS.get(variant)
    if not tiers:
        return None
    tier = min(len(tiers) - 1, max(0, (int(level) - 1) // 18))
    return tiers[tier]


def roll_variant_drops(variant, level, rate=1.0):
    """Extra non-gear drops from a killed variant:
      - copper / silver / gold: each Argate & Mavric rolled against elite_stones[variant] (NOT guaranteed).
      - flame / frost / storm / toxic / cursed / small / giant: high chance to drop a level-scaled socket stone
        (elemental damage gem for elementals, Pyramid for tiny/small, Rhombus for giant)."""
    if not variant or variant not in VARIANTS:
        return []
    cfg, out = GR.config(), []
    drops = VARIANTS[variant].get("drops")
    if drops:
        chance = min(85.0, cfg["elite_stones"].get(variant, 35.0) * rate)
        for idx in drops:
            if random.random() * 100 < chance:
                out.append(idx)
    gem = gem_for(variant, level)
    if gem and random.random() * 100 < min(95.0, cfg["variant_gem_chance"] * rate):
        out.append(gem)
    return out


def roll(idx):
    """Every spawn of monster `idx` asks here: the name of the variant that takes its place, or None for the ordinary one.
    A variant keeps the monster's index, so quests, commissions, dungeon scripts and drops take it for the monster it replaced."""
    return pick() if random.random() * 100 < GR.config()["variant_chance"] and eligible(idx) else None


def element(variant):
    return ELEMENTS.get(VARIANTS.get(variant, {}).get("element"))


def aura(variant):
    """The 8 status bytes of the spawn packet."""
    e = element(variant)
    return bytes(e["aura"] if e else VARIANTS.get(variant, {}).get("aura", ())).ljust(8, b"\0")


def elemental_damage(el, victim, dmg):
    """Damage of element `el` after the victim's resistance (the elite's own rule, on top of combat.py)."""
    resist = getattr(victim, "resist", None)              # servants have none
    if not dmg or not resist:
        return dmg
    return max(1, int(dmg * (100 - min(RESIST_CAP, resist(el["resist"]))) / 100.0))


def leave_status(el, victim, dmg):
    """Maybe leave the element's status on a player that was hit for `dmg`."""
    add = getattr(victim, "add_status", None)
    if not add or dmg <= 0 or random.random() >= el["chance"]:
        return False
    opts = [("HP_DECREASE_ADD", max(1, int(dmg * el["dot"])))] if el.get("dot") else None
    add(el["status"], el["ms"], opts)
    return True


# ---------- elite gear ----------
CLASSES = (0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12)      # job bits that are a class (8 is none)
LEVELS_BELOW, LEVELS_ABOVE = 12, 2      # gear whose required level is within this of the monster's level
_pool = None


def _plus(t, base, n):
    """The +n item of a base item's fortification chain, or None when the chain leads to something else.
    Names: "(AK) Short Sword +1"."""
    it = base
    for _ in range(n):
        it = t.get(it["next"]) if it and it["next"] else None
    return it if it and "".join(it["name"].replace("+%d" % n, "", 1).split()) == "".join(base["name"].split()) else None


def gear_pool():
    """class -> [(required level, +1 index, +2 index)] for every base weapon / armor piece of that class."""
    global _pool
    if _pool is None:
        t = I.table()
        _pool = {c: [] for c in CLASSES}
        for it in t.items.values():
            if it["kind"] not in ("weapon", "armor") or it["prev"] or it["ulv"] or not it["next"] or "(Test)" in it["name"] or it["idx"] == 3171:
                continue
            p1, p2 = _plus(t, it, 1), _plus(t, it, 2)
            if not p1 or not p2:
                continue
            job = it["job"].replace("-", "")
            for c in CLASSES:
                if job[c:c + 1] == "1":
                    _pool[c].append((it["reqlv"], p1["idx"], p2["idx"]))
        for rows in _pool.values():
            rows.sort()
    return _pool


def roll_gear(variant, level, rate=1.0):
    """Item indexes of the fortified gear an elite of `level` drops: each piece is for a random class, near the
    monster's level, +1 or (rarer) +2."""
    cfg, out = GR.config(), []
    for _ in range(VARIANTS.get(variant, {}).get("gear", 0)):
        if random.random() * 100 >= cfg["elite_gear"][variant] * rate:
            continue
        rows = gear_pool()[random.choice(CLASSES)]
        near = [r for r in rows if level - LEVELS_BELOW <= r[0] <= level + LEVELS_ABOVE]
        if not near:                                   # between two tiers, or above the last one: the best below it
            below = [r for r in rows if r[0] <= level]
            near = [r for r in below if r[0] >= below[-1][0] - LEVELS_BELOW] if below else rows[:1]
        if near:
            out.append(random.choice(near)[2 if random.random() * 100 < cfg["elite_plus2"][variant] else 1])
    return out
