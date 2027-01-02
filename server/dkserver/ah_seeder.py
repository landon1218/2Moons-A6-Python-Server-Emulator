"""Server-generated Global Auction House catalog & economy pricing.

Populates SQLite `auction_listings` (with seller_id = SERVER_SELLER_ID = -1) under varied,
realistic random player names across Weapons, Armors, Accessories/Wings, and Useful Items
(Argates, Mavrics, gems, potions, scrolls, mounts, pet eggs, boxes) at balanced, level- and
upgrade-fitted DIL prices. Replenishes automatically as items are purchased and rotates a
small slice periodically so the Auction House always feels active and well-stocked.
"""
import functools
import logging
import random
import time

from . import auction as AU
from . import gearrolls as GR
from . import items as I

log = logging.getLogger("auction.seeder")

SERVER_SELLER_ID = -1
TARGET_LISTINGS = 420                     # enough for something to wear per class, part of the body and forty levels
MIN_LISTINGS = 360
CHECK_INTERVAL_S = 60.0
ROTATE_INTERVAL_S = 1800.0
ROTATE_BATCH = 20

# Realistic player names for server-generated AH sellers (never collides with real DB names)
_NAME_ROOTS = [
    "Kaelen", "Draven", "Vexara", "Lyralei", "Thorne", "Aurelia", "Mordekai", "Sylvaris",
    "Zephyra", "Grimwald", "Nyxia", "Bramwell", "Cinder", "Kovax", "Elowen", "Tiberius",
    "Faelan", "Valkor", "Soren", "Astrid", "Riven", "Malakor", "Corvus", "Seraphina",
    "Dorian", "Kieran", "Isolde", "Vespera", "Kaelith", "Fenrir", "Zarek", "Elysia",
    "Kitsune", "Ashborn", "Solstice", "Balthazar", "Cassian", "Evadne", "Garrick", "Halcyon",
    "Ignis", "Jorvik", "Kestrel", "Lucian", "Morwenna", "Nolan", "Orpheus", "Perseus",
    "Quillan", "Ronan", "Sabine", "Torin", "Ulric", "Valeria", "Wren", "Xander",
    "Ysolda", "Zoltan", "ShadowKni", "BladeDanc", "IronFist", "FrostMage", "DarkArrow",
    "HolyGuard", "Crimson", "SilverFox", "NightOwl", "StormBorn", "SunStrider", "MoonFang",
    "DuskBlade", "StarForge", "RuneSmith", "GoldHand", "SteelWind", "WildHeart", "VoidWalk",
    "Onyx", "Cobalt", "Ember", "Vortex", "Aegis", "Specter", "Tempest", "Mirage",
    "Dante", "Alaric", "Freya", "Gideon", "Helena", "Icarus", "Jareth", "Lyra",
]
_NAME_SUFFIXES = ["", "", "", "", "", "99", "07", "77", "21", "88", "X", "II", "V", "Jr", "zz", "HD"]

# Explicit market anchor prices (per single piece) for signature useful consumables/stones
_ANCHOR_PRICES = {
    9901: 45_000,     # Copper Argate
    9903: 180_000,    # Silver Argate
    9902: 550_000,    # Gold Argate
    9904: 120_000,    # Copper Mavric
    9905: 380_000,    # Silver Mavric
    9906: 850_000,    # Gold Mavric
    9907: 140_000,    # Copper Mavric variant
    9908: 400_000,    # Silver Mavric variant
    9909: 900_000,    # Gold Mavric variant
    9910: 60_000,
    9911: 220_000,
    9912: 650_000,
    9913: 300_000,
    9914: 750_000,
    4001: 600,        # Return Scroll
    7266: 1_200,      # Teleport/Return Scroll
}

# Upgrade multipliers for +0 .. +12
_ULV_MULT = {
    0: 1.0, 1: 1.35, 2: 1.80, 3: 2.50, 4: 3.60, 5: 5.20, 6: 7.80,
    7: 12.0, 8: 20.0, 9: 35.0, 10: 60.0, 11: 105.0, 12: 185.0,
}

# Signature useful item IDs always eligible in the useful pool (verified against table & shoplist)
_PREFERRED_USEFUL = [
    9901, 9902, 9903, 9904, 9905, 9906, 9907, 9908, 9909, 9910, 9911, 9912, 9913, 9914,
    3801, 3803, 3805, 3807, 3809, 3811, 3813, 3815, 3817, 3819,
    4001, 7266, 62001, 62003,
]

_POOLS = None
_GROUPS = {}


def random_seller_name(avoid=()):
    """Generate a realistic random player name (<= 16 chars) not in `avoid`."""
    avoid_l = {str(a).lower() for a in avoid}
    for _ in range(40):
        nm = (random.choice(_NAME_ROOTS) + random.choice(_NAME_SUFFIXES))[:16]
        if nm.lower() not in avoid_l:
            return nm
    return f"Trader{random.randint(100, 9999)}"


def _nice_round(val):
    """Round DIL prices cleanly so they look like realistic player listings."""
    val = int(max(500, min(1_500_000_000, val)))
    if val < 5_000:
        return max(500, round(val / 100) * 100)
    if val < 50_000:
        return round(val / 500) * 500
    if val < 500_000:
        return round(val / 1_000) * 1_000
    if val < 5_000_000:
        return round(val / 5_000) * 5_000
    if val < 50_000_000:
        return round(val / 25_000) * 25_000
    return round(val / 100_000) * 100_000


def _level_gear_base(reqlv):
    """Smooth level-based market value curve for weapons/armors/accessories."""
    lv = max(1, int(reqlv or 1))
    if lv <= 20:
        return 2_000 + lv * 350
    if lv <= 60:
        return 9_000 + (lv - 20) * 1_400
    if lv <= 100:
        return 65_000 + (lv - 60) * 4_500
    if lv <= 140:
        return 245_000 + (lv - 100) * 14_000
    if lv <= 170:
        return 805_000 + (lv - 140) * 45_000
    return 2_155_000 + (lv - 170) * 120_000


@functools.lru_cache(None)
def _books():
    """{awakening skill book: DIL}.  They are bought for points or coins and no NPC pays for them: their Price is 0."""
    import json, os
    with open(os.path.join(os.path.dirname(__file__), "..", "data", "special_shops.json"), encoding="utf-8") as f:
        s = json.load(f)
    pts = dict(s["points"].get("39", {}).get("price", {}), **{i: 0 for i in s["exchange"].get("45", {}) if i not in s["points"].get("39", {}).get("price", {})})
    T = I.table()
    return {int(i): 1_500_000 if p == 5000 else 3_000_000 for i, p in pts.items() if (T.get(int(i)) or {}).get("kind") == "etc" and T.get(int(i)).get("type") == 3}


def fit_price(it, variance=True):
    """Compute a fitting Auction House DIL price for any item dict (accounts for level, upgrade, options, sockets, stack)."""
    it = I.norm(it)
    t = I.table().get(it["i"])
    if not t:
        return 5_000
    cnt = max(1, int(it.get("c") or 1))
    idx = t["idx"]
    name_l = t.get("name", "").lower()
    ulv = int(t.get("ulv") or 0)
    npc = max(0, I.piece_price(t))
    reqlv = int(t.get("reqlv") or 0)

    if idx in _ANCHOR_PRICES:
        unit = _ANCHOR_PRICES[idx]
    elif idx in _books():
        unit = _books()[idx]
    elif t["kind"] in ("weapon", "armor"):
        base = max(_level_gear_base(reqlv), int(npc * 2.2))
        if t["kind"] == "weapon":
            base = int(base * 1.20)
        mult = _ULV_MULT.get(ulv, 1.0 + ulv * 15.0)
        opts = len(it.get("o") or ())
        socks = len(it.get("s") or ())
        opt_mult = 1.0 + 0.30 * opts + (0.45 if opts == 3 else (1.10 if opts >= 4 else 0.0))
        sock_mult = 1.0 + 0.35 * socks
        unit = int(base * mult * opt_mult * sock_mult)
    elif t["kind"] == "etc" and (t.get("type") == 6 or AU.categories().get(idx, (0,))[0] == 4
                                 or any(w in name_l for w in ("ring", "necklace", "bracelet", "earring", "wing"))):
        # Accessories (rings, necklaces, bracelets, belts, earrings) & Wings
        if t.get("code") == 1 or "wing" in name_l:
            base = max(120_000, _level_gear_base(max(20, reqlv)) * 2.4)
        else:
            base = max(_level_gear_base(max(15, reqlv)) * 1.15, int(npc * 2.5))
        mult = _ULV_MULT.get(ulv, 1.0 + ulv * 15.0)
        unit = int(base * mult)
    elif "argate" in name_l:
        unit = 500_000 if "gold" in name_l else (180_000 if "silver" in name_l else 45_000)
    elif "mavric" in name_l:
        unit = 850_000 if "gold" in name_l else (380_000 if "silver" in name_l else 120_000)
    elif any(w in name_l for w in ("ruby", "sapphire", "emerald", "topaz", "diamond", "pyramid", "rhombus", "obsidian", "crystal", "gem", "stone")):
        unit = max(15_000, int(npc * 3.0), _level_gear_base(max(15, reqlv)) // 3)
    elif any(w in name_l for w in ("box", "egg", "mount", "equus", "sylphid", "tiger", "token", "booster")):
        unit = max(150_000, int(npc * 2.0), _level_gear_base(max(30, reqlv)))
    elif any(w in name_l for w in ("potion", "scroll", "candy", "lollipop", "food", "bread", "wine", "juice", "rod")):
        unit = max(200, int(npc * 1.4)) if npc > 0 else 2_500
    else:
        unit = max(2_500, int(npc * 2.0), _level_gear_base(reqlv) // 2 if reqlv > 0 else 5_000)

    total = unit * cnt
    if variance:
        total = int(total * random.uniform(0.85, 1.18))
    return _nice_round(total)


def _is_clean_item(t):
    """Filter out debug/test/broken/hatched-pet/unsearchable items."""
    nm = (t.get("name") or "").strip()
    if not nm or len(nm) < 2:
        return False
    low = nm.lower()
    if any(bad in low for bad in ("[?]", "(test)", "test_", "gm_", "gm ", "debug", "dummy", "unused", "none", "china")):
        return False
    if any(ord(ch) > 126 for ch in nm):
        return False
    from . import pets
    if t["idx"] in pets.AWAKE or t["idx"] in pets.ASLEEP:
        return False
    return True


def _pools():
    """Build and cache categorized item index pools from I.table() intersected with shoplist.csv."""
    global _POOLS
    if _POOLS is not None:
        return _POOLS
    tbl = I.table()
    cats = AU.categories()
    weapons_by_band = {0: [], 1: [], 2: [], 3: [], 4: []}     # Lv 1..40, 41..80, 81..120, 121..160, 161+
    armors_by_band = {0: [], 1: [], 2: [], 3: [], 4: []}
    accessories = []
    wings = []
    gems = []
    consumables = []
    preferred_useful = []

    band = _band
    for idx, path in cats.items():
        t = tbl.get(idx)
        if not t or not _is_clean_item(t):
            continue
        top = path[0]
        kind = t["kind"]
        ulv = int(t.get("ulv") or 0)
        lv = int(t.get("reqlv") or 0)
        if ulv > 9: continue                                  # +10 to +12 are made by fortifying, nobody sells them for the server
        if top == 1 and kind == "weapon":
            # Prefer clean base+upgraded weapons; exclude ammo (type 4 code 15/16)
            if not (t.get("type") == 4 and t.get("code") in (15, 16)):
                weapons_by_band[band(lv)].append(idx)
        elif top == 2 and kind == "armor":
            armors_by_band[band(lv)].append(idx)
        elif top == 2 and kind == "etc" and t.get("type") == 6:
            wings.append(idx)
        elif top == 4 and kind == "etc":
            accessories.append(idx)
        elif top == 3 and kind == "etc":
            gems.append(idx)
        elif top in (5, 6) and kind == "etc":
            consumables.append(idx)

    for idx in _PREFERRED_USEFUL:
        if idx in cats and idx in tbl.items and _is_clean_item(tbl.items[idx]):
            preferred_useful.append(idx)

    _POOLS = {
        "weapons": weapons_by_band,
        "armors": armors_by_band,
        "accessories": accessories,
        "wings": wings,
        "gems": gems,
        "consumables": consumables,
        "preferred_useful": preferred_useful,
    }
    return _POOLS


def _classes(t):
    """The classes that can wear an item: place n of "1000-0000-.." is class n."""
    return [n for n, c in enumerate((t.get("job") or "").replace("-", "")) if c == "1"]


def _groups(pool_by_band):
    """{(class, level band): [item, ..]} of a weapon or armor pool"""
    key = id(pool_by_band)
    if key not in _GROUPS:
        out = {}; tbl = I.table()
        for b, cand in pool_by_band.items():
            for idx in cand:
                for c in _classes(tbl.get(idx)):
                    out.setdefault((c, b), []).append(idx)
        _GROUPS[key] = out
    return _GROUPS[key]


def _pick_gear(pool_by_band, have=None):
    """Pick a weapon or armor for the class and level band the house has least of (have: counts, kept up to date here), with a
    realistic upgrade (+0..+9) and rolled options/sockets."""
    groups = _groups(pool_by_band)
    if not groups:
        return None
    have = {} if have is None else have
    least = min(have.get(g, 0) for g in groups)
    g = random.choice([g for g in groups if have.get(g, 0) == least])
    # Bias toward lower-to-mid upgrade levels (+0..+6) with occasional exciting +7..+9 pieces
    cand = groups[g]
    tbl = I.table()
    # Sample up to 16 candidates to bias upgrade distribution realistically
    sample = random.sample(cand, min(16, len(cand)))
    want_hi = random.random() < 0.28
    chosen = None
    for idx in sample:
        u = int(tbl.get(idx).get("ulv") or 0)
        if want_hi and u >= 4:
            chosen = idx
            break
        if not want_hi and u <= 4:
            chosen = idx
            break
    if chosen is None:
        chosen = sample[0]
    for c in _classes(tbl.get(chosen)):
        have[(c, g[1])] = have.get((c, g[1]), 0) + 1

    it = I.new_item(chosen, 1)
    # Roll realistic options / sockets on ~55% of AH gear so listings feel genuinely player-farmed!
    r = random.random()
    opts = 0
    socks = 0
    if r < 0.20:
        opts = random.choices((1, 2, 3, 4), weights=(50, 30, 15, 5))[0]
        socks = random.choices((1, 2, 3, 4), weights=(55, 28, 12, 5))[0]
    elif r < 0.45:
        opts = random.choices((1, 2, 3, 4), weights=(55, 28, 13, 4))[0]
    elif r < 0.58:
        socks = random.choices((1, 2, 3, 4), weights=(60, 25, 10, 5))[0]
    if opts or socks:
        GR.enchant(it, options=opts, sockets=socks)
    return it


def _pick_accessory(pools):
    if pools["wings"] and random.random() < 0.22:
        idx = random.choice(pools["wings"])
    elif pools["accessories"]:
        idx = random.choice(pools["accessories"])
    else:
        return None
    return I.new_item(idx, 1)


def _pick_useful(pools):
    r = random.random()
    if r < 0.42 and pools["preferred_useful"]:
        idx = random.choice(pools["preferred_useful"])
    elif r < 0.72 and pools["gems"]:
        idx = random.choice(pools["gems"])
    elif pools["consumables"]:
        idx = random.choice(pools["consumables"])
    else:
        return None
    t = I.table().get(idx)
    if not t:
        return None
    max_s = max(1, int(t.get("stack") or 1))
    if max_s > 1:
        nm = t.get("name", "").lower()
        if "potion" in nm:
            cnt = min(max_s, random.choice((10, 20, 25, 50, 100)))
        elif "argate" in nm or "mavric" in nm:
            cnt = min(max_s, random.choice((1, 2, 3, 5, 10)))
        elif "scroll" in nm:
            cnt = min(max_s, random.choice((5, 10, 20)))
        else:
            cnt = min(max_s, random.choice((1, 2, 3, 5)))
    else:
        cnt = 1
    return I.new_item(idx, cnt)


def _generate_one(bucket, pools, have=None):
    have = have if have is not None else {}
    if bucket == "weapon":
        return _pick_gear(pools["weapons"], have.setdefault("weapon", {}))
    if bucket == "armor":
        return _pick_gear(pools["armors"], have.setdefault("armor", {}))
    if bucket == "accessory":
        return _pick_accessory(pools)
    return _pick_useful(pools)


def _band(lv):
    return 0 if lv <= 40 else 1 if lv <= 80 else 2 if lv <= 120 else 3 if lv <= 160 else 4


def _stock(existing):
    """What the house has per class and level band: {"weapon"/"armor": {(class, band): n}}"""
    out = {"weapon": {}, "armor": {}}
    for rec in existing:
        t = I.table().get(I.norm(rec["item"])["i"])
        if t and t["kind"] in out:
            for c in _classes(t):
                g = (c, _band(int(t.get("reqlv") or 0))); out[t["kind"]][g] = out[t["kind"]].get(g, 0) + 1
    return out


def _real_char_names(db):
    try:
        return {r[0] for r in db.c.execute("SELECT name FROM characters").fetchall()}
    except Exception:
        return set()


def _bucket_of(it):
    cats = AU.categories()
    path = cats.get(I.norm(it)["i"], ())
    if not path:
        return "useful"
    top = path[0]
    if top == 1:
        return "weapon"
    if top == 2:
        t = I.table().get(I.norm(it)["i"])
        return "accessory" if (t and t["kind"] == "etc") else "armor"
    if top == 4:
        return "accessory"
    return "useful"


def reprice(db):
    """Server listings whose price no longer fits (item prices or stack sizes were edited) get a new one."""
    n = 0
    for rec in db.ah_list(SERVER_SELLER_ID):
        fit = fit_price(rec["item"], variance=False)
        if not fit / 2 <= rec["price"] <= fit * 2:
            with db.lock:
                db.c.execute("UPDATE auction_listings SET price=? WHERE id=?", (fit_price(rec["item"]), rec["id"])); db.commit()
            n += 1
    if n:
        log.info("Auction House: %d server listings repriced", n)
    return n


def ensure_seeded(world, target=TARGET_LISTINGS):
    """Populate server-generated Auction House listings up to `target` across all 4 buckets."""
    db = getattr(world, "db", None)
    if not db or not hasattr(db, "ah_list"):
        return 0
    existing = db.ah_list(SERVER_SELLER_ID)
    if len(existing) >= target:
        return 0
    pools = _pools()
    avoid = _real_char_names(db)

    # Target category distribution: 30% weapons, 30% armor, 20% accessories/wings, 20% useful items
    quotas = {
        "weapon": int(target * 0.30),
        "armor": int(target * 0.30),
        "accessory": int(target * 0.20),
        "useful": target - int(target * 0.30) * 2 - int(target * 0.20),
    }
    have = {"weapon": 0, "armor": 0, "accessory": 0, "useful": 0}
    for rec in existing:
        have[_bucket_of(rec["item"])] += 1

    need_buckets = []
    for b, q in quotas.items():
        diff = max(0, q - have[b])
        need_buckets.extend([b] * diff)
    # Fill any remainder randomly
    while len(existing) + len(need_buckets) < target:
        need_buckets.append(random.choice(("weapon", "armor", "accessory", "useful")))
    random.shuffle(need_buckets)

    added = 0
    now = time.time()
    stock, rows = _stock(existing), []
    for i, bucket in enumerate(need_buckets):
        it = _generate_one(bucket, pools, stock)
        if not it:
            continue
        price = fit_price(it, variance=True)
        seller = random_seller_name(avoid)
        # Spread timestamps across the past few hours so date-sort looks natural
        ts = now - random.uniform(60.0, 21600.0)
        rows.append((SERVER_SELLER_ID, seller, price, it, ts))
        added += 1
    db.ah_add_many(rows)
    if added:
        log.info("Auction House seeded +%d server listings (total server stock: %d)", added, len(existing) + added)
    return added


def tick(world, now_mono):
    """Periodic maintenance called from World.tick(): replenish stock and rotate a few stale listings."""
    db = getattr(world, "db", None)
    if not db or not hasattr(db, "ah_list"):
        return
    if getattr(world, "cfg", {}).get("seed_auction") is False:
        return
    next_chk = getattr(world, "_ah_next_check", 0.0)
    if now_mono < next_chk:
        return
    world._ah_next_check = now_mono + CHECK_INTERVAL_S

    existing = db.ah_list(SERVER_SELLER_ID)
    # Periodic rotation so the market stays fresh
    next_rot = getattr(world, "_ah_next_rotate", 0.0)
    if next_rot == 0.0:
        world._ah_next_rotate = now_mono + ROTATE_INTERVAL_S
    elif now_mono >= next_rot and existing:
        world._ah_next_rotate = now_mono + ROTATE_INTERVAL_S
        oldest = sorted(existing, key=lambda r: r["t"])[:ROTATE_BATCH]
        for rec in oldest:
            db.ah_remove(rec["id"])
        existing = existing[len(oldest):]

    if len(existing) < MIN_LISTINGS:
        ensure_seeded(world, TARGET_LISTINGS)
