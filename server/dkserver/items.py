"""Items: static tables (data/share/item/*.csv), the two item encodings the client uses, the bag grid and drops.

Item encodings (reversed from the client, see PROTOCOL.md "Items"):
  * stream record (LoadSuit / LoadBag entries, converter 0x4734b0 reads it, 0x4737b0 writes it), BIG-endian:
      u8 b0 (bit0 -> +0x23), u8 flags (bit0 stackable, bits1-3 option count, bits4-6 socket count, bit7 -> +0x22),
      u16 index, sockets x u16, options x {u16 id, u8 value}, [u16 stack count]
  * raw struct (0x24 bytes, the client's in-memory ITEM, LITTLE-endian), used by fixed-size messages such as
      SA_Pick 0x5020004: +0 u16 index, +4..+0xb u16 sockets[4], +0xc u16 stack count,
      +0xe + 4k {u16 option id, u8 value, pad} k<4, +0x1e u8 socket count, +0x1f u8 option count,
      +0x21 u8 stackable, +0x22 u8, +0x23 u8

Stored form (character JSON): {"i": index, "c": stack count (0 = not stackable), "s": [sockets], "o": [[id, val]]}.

Bag: 4 bags of 10 x 5 cells (ui_invenwnd.txt slotbag 319x160, 32 px cells); position byte = bag*50 + y*10 + x.
Items occupy Width x Height cells (item csv columns), anchored at their top-left cell.
"""
import csv, logging, os, random, struct

log = logging.getLogger("items")
from .paths import SHARE
BAGS, BAG_W, BAG_H = 4, 10, 5
BAG_CELLS = BAG_W * BAG_H


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


class ItemTable:
    def __init__(self):
        self.items = {}
        # exactly the tables the client loads (exe strings Item\ItemWeapon.csv etc.; item.csv / itemcostume.csv are
        # unused leftovers whose indexes collide with these)
        for fn, kind in (("itemweapon.csv", "weapon"), ("itemarmor.csv", "armor"), ("itemetc.csv", "etc"),
                         ("itemcash.csv", "cash")):
            p = os.path.join(SHARE, "item", fn)
            if not os.path.exists(p):
                continue
            with open(p, newline="", encoding="latin-1") as f:
                rd = csv.reader(f)
                h = next(rd)
                col = {k: n for n, k in enumerate(h)}
                opt_cols = [(col["Option Index %d" % k], col["Option Value %d" % k]) for k in range(1, 7)
                            if "Option Index %d" % k in col and "Option Value %d" % k in col]
                for r in rd:
                    if not r or not r[0].strip().isdigit():
                        continue
                    g = lambda k, d="": r[col[k]] if k in col and col[k] < len(r) else d
                    idx = int(r[0])
                    self.items[idx] = dict(
                        idx=idx, name=g("Name"), kind=kind, type=_i(g("Type")), code=_i(g("Code")),
                        job=g("Job"), reqlv=_i(g("ReqLv")), price=_i(g("Price")), value=_i(g("Value")),
                        w=max(1, _i(g("Width"), 1)), h=max(1, _i(g("Height"), 1)),
                        stack=_i(g("StackNumber")), auto_stack=_i(g("AutoStack")),
                        stack_min=max(1, _i(g("StackDrop_Min"), 1)),
                        stack_max=max(1, _i(g("StackDrop_Max"), 1)),
                        # fortification chain: each +N is its own item (BeforeLevelIndex / NextLevelIndex)
                        dfn=_i(g("Level 0 Defance Min")),               # armour and shields: "Def" of the tooltip (low end = high end in all of them)
                        ulv=_i(g("Level 0 Item LV")), rank=_i(g("Rank")), prev=_i(g("BeforeLevelIndex")), next=_i(g("NextLevelIndex")),
                        # socket slot eligibility (0x7905b0 / 0x65a6c0: Wear : Drop Socket 1EA..4EA Rate != 0)
                        socket_rates=(
                            _i(g("Wear : Drop Socket 1EA Rate")),
                            _i(g("Wear : Drop Socket 2EA Rate")),
                            _i(g("Wear : Drop Socket 3EA Rate")),
                            _i(g("Wear : Drop Socket 4EA Rate")),
                        ),
                        # itemcash.csv: seconds a D-shop item lasts (1296000 = 15 days), 0 = permanent
                        period=_i(g("CashItemUsePeriod")),
                        # itemcash.csv: Veteran's Amulet +0.2 EXP while worn; drop-rate bonus; EventType (Guild of Glory effect ID 1100..1120)
                        exprate=float(g("AddExpRate") or 0) if g("AddExpRate").replace(".", "", 1).isdigit() else 0.0,
                        droprate=float(g("AddDropItemRate") or 0) if g("AddDropItemRate").replace(".", "", 1).isdigit() else 0.0,
                        event_type=_i(g("EventType")),
                        # fixed options [(OPTION_CODES id, value)], see worn_options
                        opts=[(_i(r[a]), _i(r[b])) for a, b in opt_cols if b < len(r) and _i(r[a])],
                        # OptionLevel ranges its random options come from, see gearrolls.py
                        opt_ranges=[tuple(sorted((_i(g("MinOption%d" % k)), _i(g("MaxOption%d" % k))))) for k in (1, 2, 3)]
                        if _i(g("MinOption1")) else [])
        # item sets (drop tables): set index -> (total ratio, [(item index, ratio)])
        self.sets = {}
        with open(os.path.join(SHARE, "item", "itemset.csv"), newline="", encoding="latin-1") as f:
            rd = csv.reader(f)
            h = next(rd)
            for r in rd:
                if not r or not r[0].strip().isdigit():
                    continue
                total, n = _i(r[2]), _i(r[3])
                entries = []
                for k in range(n):
                    base = 4 + k * 5
                    if base + 1 < len(r) and _i(r[base]) > 0:
                        entries.append((_i(r[base]), _i(r[base + 1])))
                self.sets[int(r[0])] = (total or sum(e[1] for e in entries), entries)
        log.info("items: %d items, %d drop sets", len(self.items), len(self.sets))

    def get(self, idx):
        return self.items.get(idx)

    def find(self, q):
        if str(q).isdigit():
            return int(q) if int(q) in self.items else None
        q = q.lower()
        hits = [i for i, it in self.items.items() if it["name"].lower() == q] or \
               [i for i, it in sorted(self.items.items()) if q in it["name"].lower()]
        return hits[0] if hits else None

    def roll_set(self, set_idx):
        total, entries = self.sets.get(set_idx, (0, []))
        if not entries or total <= 0:
            return None
        r = random.randrange(total)
        for idx, ratio in entries:
            if r < ratio:
                return idx if idx in self.items else None
            r -= ratio
        return None


_STATUS = None


def item_status(value):
    """item/itemstatus.csv row for an itemetc Value: {status, life, hp, mp, hp_pct, mp_pct, msg} or None."""
    global _STATUS
    if _STATUS is None:
        _STATUS = {}
        path = os.path.join(SHARE, "item", "itemstatus.csv")
        if os.path.exists(path):
            with open(path, newline="", encoding="cp949", errors="replace") as f:
                for r in csv.reader(f):
                    if not r or not r[0].strip().isdigit():
                        continue
                    g = lambda k: int(float(r[k])) if len(r) > k and r[k].strip() else 0
                    _STATUS[int(r[0])] = dict(status=g(1), life=g(6), hp=g(7), mp=g(8), hp_pct=g(9), mp_pct=g(10),
                                              msg=(r[5].strip() if len(r) > 5 else ""))
    return _STATUS.get(int(value))


TABLE = None


def table():
    global TABLE
    if TABLE is None:
        TABLE = ItemTable()
    return TABLE


_POTIONS = None


def potion_ids():
    """Every item whose use heals at once and waits for the common potion cooldown (inventory.py, cashitems.drink, moreitems.py)."""
    global _POTIONS
    if _POTIONS is None:
        _POTIONS = []
        for idx, it in sorted(table().items.items()):
            k, c = it["kind"], it["code"]
            if it["type"] != 0 or k not in ("etc", "cash") or not it["value"] > 0:
                continue
            row = item_status(it["value"]) if c == 28 or k == "etc" and c in (12, 19) or k == "cash" and c == 12 else None
            if row and (row["hp"] or row["mp"] or row["hp_pct"] or row["mp_pct"]) or \
                    c in (1, 2, 31, 32) or 0x32 <= c <= 0x37 or k == "cash" and c in (17, 18):
                _POTIONS.append(idx)
    return _POTIONS


# ---------- item values ----------
# Ids of the item tables' "Option Index" columns: the option codes as the client registers them (0x46ea00 on:
# push name ... mov word [obj+0x100], id).
OPTION_CODES = {
    1: "STAT_STR_ADD", 2: "STAT_DEX_ADD", 3: "STAT_CON_ADD", 4: "STAT_SPR_ADD",
    8: "HP_MAX_ADD", 9: "HP_MAX_MUL", 10: "HP_RECOVERY_ADD", 11: "HP_RECOVERYRATE_MUL", 12: "HP_DECREASE_ADD",
    13: "HP_DECREASERATE_MUL", 16: "MP_MAX_ADD", 17: "MP_MAX_MUL", 18: "MP_RECOVERY_ADD", 19: "MP_RECOVERYRATE_MUL",
    20: "MP_DECREASE_ADD", 21: "MP_DECREASERATE_MUL", 24: "RESIST_FIRE_ADD", 25: "RESIST_ICE_ADD",
    26: "RESIST_LIGHTNING_ADD", 27: "RESIST_POISON_ADD", 28: "RESIST_CURSE_ADD", 29: "RESIST_MELEE_ADD",
    31: "RESIST_ALL_ADD", 32: "DAMAGE_MINPHYSICAL_ADD", 33: "DAMAGE_MAXPHYSICAL_ADD", 34: "DAMAGE_PHYSICAL_MUL",
    35: "DAMAGE_MINMAGICAL_ADD", 36: "DAMAGE_MAXMAGICAL_ADD", 37: "DAMAGE_MAGICAL_MUL", 40: "SPEED_ATTACK_MUL",
    41: "SPEED_CASTING_MUL", 42: "SPEED_COOLTIME_MUL", 43: "SPEED_MOVE_MUL", 48: "RATING_ATTACK_ADD",
    49: "RATING_CRITICAL_ADD", 50: "RATING_BLOCKING_ADD", 51: "RATING_GUARD_ADD", 52: "RATING_FISHING_CASTING_ADD",
    53: "RATING_ANTI_STATUS_ADD", 56: "DAMAGERATE_FIRE_ADD", 57: "DAMAGERATE_ICE_ADD", 58: "DAMAGERATE_LIGHTNING_ADD",
    59: "DAMAGERATE_POISON_ADD", 60: "DAMAGERATE_CURSE_ADD", 61: "DAMAGERATE_CRITICAL_ADD",
    64: "SIZEDAMAGERATE_SMALL_ADD", 65: "SIZEDAMAGERATE_NORMAL_ADD", 66: "SIZEDAMAGERATE_LARGE_ADD",
    67: "SIZEDAMAGERATE_BOSS_ADD", 68: "SIZEDAMAGERATE_UNDEAD_ADD", 72: "DEFENSE_MIN_ADD", 73: "DEFENSE_MAX_ADD",
    74: "DEFENSE_MUL", 75: "DEFENSE_DEFEATRATE_MUL", 80: "REFLECT_DAMAGEHP_MUL", 81: "REFLECT_DAMAGEHP_ADD",
    82: "REFLECT_DAMAGEMP_MUL", 83: "REFLECT_DAMAGEMP_ADD", 88: "DAMAGEADD_FIRE_ADD", 89: "DAMAGEADD_ICE_ADD",
    90: "DAMAGEADD_LIGHTNING_ADD", 91: "DAMAGEADD_POISON_ADD", 92: "DAMAGEADD_CURSE_ADD", 97: "SHIELD_MAX_MUL",
    99: "SHIELD_RECOVERYRATE_MUL", 152: "SKILL_USESKILL",
}
# the codes A11 added, read from its client (Loader\Article\Facade\Provider.cpp); 93, 187 and 327 are on its items only: what they mean
# follows from the item descriptions ("Spell Add Rate +10") and from the options of the same pieces of the other classes (dark damage, dark resistance)
OPTION_CODES.update({
    14: "HP_RECOVERY_IMPOSSIBLE", 22: "MP_DECREASE_SPENDRESOURCE", 23: "MP_RECOVERY_IMPOSSIBLE", 38: "DAMAGE_MP_ADD",
    39: "DAMAGE_OWNERSHIP", 54: "RATING_CRITICAL_SUB", 63: "DAMAGERATE_DAMAGEHP_MUL", 93: "DAMAGEADD_DARK_ADD",
    96: "SHIELD_MAX_ADD", 98: "SHIELD_RECOVERY_ADD", 104: "BEAST_HP_MAX_ADD", 105: "BEAST_HP_MAX_MUL",
    106: "BEAST_HP_RECOVERY_ADD", 107: "BEAST_HP_RECOVERY_MUL", 112: "BEAST_RATING_CRITICAL_ADD",
    113: "BEAST_RATING_BLOCKING_ADD", 114: "BEAST_RATING_GUARD_ADD", 120: "BEAST_RESIST_FIRE_ADD",
    121: "BEAST_RESIST_ICE_ADD", 122: "BEAST_RESIST_LIGHTNING_ADD", 123: "BEAST_RESIST_POISON_ADD",
    124: "BEAST_RESIST_CURSE_ADD", 125: "BEAST_RESIST_MELEE_ADD", 126: "BEAST_RESIST_RANGE_ADD",
    127: "BEAST_RESIST_MAGIC_ADD", 128: "LIBIDO_HP_MAX_ADD", 129: "LIBIDO_HP_MAX_MUL", 130: "LIBIDO_HP_RECOVERY_ADD",
    131: "LIBIDO_HP_RECOVERY_MUL", 136: "LIBIDO_RATING_CRITICAL_ADD", 137: "LIBIDO_RATING_BLOCKING_ADD",
    138: "LIBIDO_RATING_GUARD_ADD", 144: "LIBIDO_RESIST_FIRE_ADD", 145: "LIBIDO_RESIST_ICE_ADD",
    146: "LIBIDO_RESIST_LIGHTNING_ADD", 147: "LIBIDO_RESIST_POISON_ADD", 148: "LIBIDO_RESIST_CURSE_ADD",
    149: "LIBIDO_RESIST_MELEE_ADD", 150: "LIBIDO_RESIST_RANGE_ADD", 151: "LIBIDO_RESIST_MAGIC_ADD",
    153: "SKILL_USE_CHARGE_SKILL", 154: "SKILL_USE_VEHICLE", 160: "AI_PROVOKE", 161: "AI_EVADE",
    168: "KNIGHT_SPECIAL_MONSTER_TOLERANCE", 169: "KNIGHT_SPECIAL_PC_TOLERANCE", 170: "KNIGHT_SPECIAL_PC_IMPACT",
    171: "KNIGHT_SPECIAL_OTHER_DEATHBLOW", 176: "RESIST_DISTANCE_MELEEDAMAGE", 177: "RESIST_DISTANCE_RANGEDAMAGE",
    184: "KNOCKBACK_OFF", 185: "SPELL_ADD_RATE", 187: "SPELL_ADD_RATE", 193: "PC_DAMAGE_DAMAGE_ADD",
    194: "PC_DAMAGE_DAMAGE_MUL", 195: "PC_DAMAGE_ARMOR_ADD", 196: "PC_DAMAGE_ARMOR_MUL",
    197: "PC_DAMAGE_FIRERESIST_ADD", 198: "PC_DAMAGE_FIRERESIST_MUL", 199: "PC_DAMAGE_ICERESIST_ADD",
    200: "PC_DAMAGE_ICERESIST_MUL", 201: "PC_DAMAGE_CURSERESIST_ADD", 202: "PC_DAMAGE_CURSERESIST_MUL",
    203: "PC_DAMAGE_POSIONRESIST_ADD", 204: "PC_DAMAGE_POSIONRESIST_MUL", 205: "PC_DAMAGE_LIGHTINGRESIST_ADD",
    206: "PC_DAMAGE_LIGHTINGRESIST_MUL", 207: "PC_DAMAGE_ALLMAGICRESIST_ADD", 208: "PC_DAMAGE_ALLMAGICRESIST_MUL",
    209: "PC_DAMAGE_ALLPHYSICSRESIST_ADD", 210: "PC_DAMAGE_ALLPHYSICSRESIST_MUL", 211: "ACTION_DISALLOW_MOVE",
    212: "ACTION_DISALLOW_ATTACK", 213: "ACTION_DISALLOW_ITEM", 214: "ACTION_DISALLOW_TARGET", 215: "ACTION_INVISIBLE",
    216: "ACTION_FINAL_RESET_STAND", 217: "ACTION_SLEEP", 218: "ACTION_PURGE",
    219: "SPECIAL_DAMAGE_ALLSPECIALDAMAGE_ADD", 220: "SPECIAL_DAMAGE_ALLSPECIALDAMAGE_MUL",
    225: "RANGE_DAMAGE_RANGECAL_MUL", 226: "RANGE_DAMAGE_MINRANGECAL_ADD", 227: "RANGE_DAMAGE_MAXRANGECAL_ADD",
    232: "BALANCE_MARK_ADD", 233: "BALANCE_DEATHBLOW_ADD", 234: "BALANCE_BLOCKING_ADD", 235: "BALANCE_GUARD_ADD",
    236: "BALANCE_VITALITY_ADD", 237: "BALANCE_MAGIC_REGIST_ADD", 239: "POSITIVE_FIRERESIST_ADD",
    240: "POSITIVE_ICERESIST_ADD", 241: "POSITIVE_LIGHTNINHRESIST_ADD", 242: "POSITIVE_POISONRESIST_ADD",
    243: "POSITIVE_CURSERESIST_ADD", 244: "POSITIVE_ALLRESIST_ADD", 246: "NONE_RESULT_NONE",
    247: "NONE_RESULT_REMOTE_TRAP", 251: "SHARE_DAMAGE_PARTY", 256: "HP_FLUCTUATE_PLUSE_ADD",
    257: "HP_FLUCTUATE_PLUSE_MUL", 258: "HP_FLUCTUATE_REDUCE_ADD", 259: "HP_FLUCTUATE_REDUCE_MUL",
    261: "SUFFER_DAMAGE_DELETE_STATUS_RATIO", 262: "SUFFER_DAMAGE_REGRESSION_RATE", 266: "CHARGE_ACCELERATION",
    271: "STATUS_REGIST_FLAME", 272: "STATUS_REGIST_CHILL", 273: "STATUS_REGIST_SHOCK", 274: "STATUS_REGIST_POISON",
    275: "STATUS_REGIST_COURSE", 281: "MONSTER_HEAL_HP_MAX_MUL", 282: "SERVICE_IMPOSSIBLE_ARENA_MOVE",
    327: "POSITIVE_DARKRESIST_ADD",
})
_OPTIONS = None


def option_table():
    """Random options: index -> {code, min, max, levels} from the three itemoption tables the client loads."""
    global _OPTIONS
    if _OPTIONS is None:
        _OPTIONS = {}
        for fn in ("itemoption_etc.csv", "itemoption_weapon.csv", "itemoption_armor.csv"):
            with open(os.path.join(SHARE, "item", fn), newline="", encoding="latin-1") as f:
                for r in csv.reader(f):
                    if len(r) > 5 and r[0].strip().isdigit() and r[1].strip().isdigit():
                        o = _OPTIONS.setdefault(int(r[1]), dict(code=r[2].strip(), min=_i(r[4]), max=_i(r[5]), levels=[]))
                        o["levels"].append(int(r[0]))
    return _OPTIONS


def option_bonus(idx, percent):
    """(code, bonus) of a random option; `percent` is the option's u8 on the wire."""
    o = option_table().get(idx)
    return (o["code"], o["min"] + (o["max"] - o["min"]) * percent // 100) if o else (None, 0)


STATS = ("str", "dex", "con", "spr")
SPARE_HANDS = (13, 14)                                       # weapon set 2: lies ready, counts for nothing


def options_of(it):
    """[(option code, value)] of one item: its fixed options, the stones in its sockets and its random options."""
    t, it = table(), norm(it)
    fixed = lambda i: [(OPTION_CODES.get(k), v) for k, v in (t.get(i) or {}).get("opts", ())]
    return [x for x in fixed(it["i"]) + [x for s in it["s"] if s for x in fixed(s)] + [option_bonus(*o) for o in it["o"]] if x[0]]


def requests(idx):
    """{stat: points} a weapon or a piece of armor asks for."""
    from .gamedata import data
    r = data().weapons.get(idx) or data().armors.get(idx)
    return {k: v for k, v in r["req"].items() if v} if r else {}


def fit_gear(ch, buffs=None, riding=False):
    """(worn items that count as [(position, item)], {stat: total}).  The client's rule (0x647e40, a11ui/stats.cpp): an item counts
    when its wearer has the level and the stats for it, stats being the character's own points, `buffs` ({stat: points}) and what the
    OTHER worn items give.  So one starts with the items the own points are enough for and adds what their bonuses make possible; an
    item never holds itself up."""
    t = table(); total = {k: ch.get(k, 0) + (buffs or {}).get(k, 0) for k in STATS}; out = []
    left = [(p, norm(it)) for p, it in ch.get("suit") or () if p not in SPARE_HANDS]
    left = [(p, it) for p, it in left if (t.get(it["i"]) or {}).get("reqlv", 0) <= ch.get("level", 1)]
    while True:
        fits = [all(total.get(k, 0) >= v for k, v in requests(it["i"]).items()) for _, it in left]
        new = [e for e, ok in zip(left, fits) if ok]
        if not new:
            return sorted(out, key=lambda e: e[0]), total
        left = [e for e, ok in zip(left, fits) if not ok]
        for p, it in new:
            out.append((p, it)); row = t.get(it["i"]) or {}
            if row.get("type") == 6 and row.get("code") == (1 if riding else 4):
                continue                                     # wings rest while one rides, the mount's token while one walks (0x617840)
            for code, v in options_of(it):
                if code.startswith("STAT_"):
                    total[code[5:8].lower()] += v


def worn_options(ch, buffs=None, riding=False):
    """{option code: total} of the worn items that count."""
    t, out = table(), {}
    for _, it in fit_gear(ch, buffs, riding)[0]:
        row = t.get(it["i"]) or {}
        if row.get("type") == 6 and row.get("code") == (1 if riding else 4):
            continue
        for code, v in options_of(it):
            out[code] = out.get(code, 0) + v
    return out


def new_item(idx, count=None):
    it = table().get(idx)
    stackable = bool(it and it["stack"] > 0)
    c = 0
    if stackable:
        c = max(1, min(it["stack"], count if count else 1))
    return {"i": idx, "c": c, "s": [], "o": []}


def from_hex(h):
    """Old saves stored the stream record as hex."""
    b = bytes.fromhex(h)
    flags = b[1]
    idx = struct.unpack_from(">H", b, 2)[0]
    o = 4
    ns, no, st = (flags >> 4) & 7, (flags >> 1) & 7, flags & 1
    s = [struct.unpack_from(">H", b, o + 2 * k)[0] for k in range(ns)]
    o += 2 * ns
    opts = []
    for k in range(no):
        opts.append([struct.unpack_from(">H", b, o)[0], b[o + 2]]); o += 3
    c = struct.unpack_from(">H", b, o)[0] if st else 0
    return {"i": idx, "c": c, "s": s, "o": opts}


LEGACY_ITEM_REMAP = {
    3172: 3171, 3173: 3171, 3174: 3171, 3175: 3171, 3186: 3171,
    3187: 3171, 3188: 3171, 3189: 3171, 3190: 3171, 3191: 3171, 3192: 3171,
}


def norm(it):
    if isinstance(it, str):
        it = from_hex(it)
    if isinstance(it, dict):
        if it.get("i") in LEGACY_ITEM_REMAP:
            it["i"] = LEGACY_ITEM_REMAP[it["i"]]
        if "s" not in it or "o" not in it or "c" not in it:
            # a bare {"i": idx} (older saves, GM / quest grants): fill in what the item stream needs
            it.setdefault("s", []); it.setdefault("o", []); it.setdefault("c", new_item(it["i"]).get("c", 0))
        if not it.get("c"):
            t = table().get(it["i"])
            if t and t["stack"] > 0:
                # Upgrade legacy pre-stacking saved items (e.g. Return Scrolls / Argates / Event items with c=0)
                it["c"] = 1
    return it


def stream(it):
    it = norm(it)
    st = 1 if it.get("c") else 0
    flags = st | (min(7, len(it["o"])) << 1) | (min(4, len(it["s"])) << 4)
    b = struct.pack(">BBH", 0, flags, it["i"])
    b += b"".join(struct.pack(">H", s) for s in it["s"][:4])
    b += b"".join(struct.pack(">HB", o, v) for o, v in it["o"][:4])
    if st:
        b += struct.pack(">H", it["c"])
    return b


def raw(it):
    """0x24-byte in-memory ITEM struct (little-endian)."""
    it = norm(it)
    b = bytearray(0x24)
    struct.pack_into("<H", b, 0, it["i"])
    for k, s in enumerate(it["s"][:4]):
        struct.pack_into("<H", b, 4 + 2 * k, s)
    struct.pack_into("<H", b, 0xc, it.get("c", 0))
    for k, (o, v) in enumerate(it["o"][:4]):
        struct.pack_into("<HB", b, 0xe + 4 * k, o, v)
    b[0x1e], b[0x1f] = min(4, len(it["s"])), min(4, len(it["o"]))
    b[0x21] = 1 if it.get("c") else 0
    return bytes(b)


def unit_price(it, price):
    """Price of a stack: csv Price is per StackNumber items (0x8294b0: price * count / StackNumber)."""
    it = norm(it)
    t = table().get(it["i"])
    if t and t["stack"] and it.get("c"):
        return price * it["c"] // t["stack"]
    return price


def buy_price(it, buy_ratio=10):
    t = table().get(norm(it)["i"])
    return unit_price(it, t["price"]) * buy_ratio // 10 if t else 0


def piece_price(t):
    """csv Price of one piece (Price is that of a full stack)"""
    return (t.get("price") or 0) / max(1, t.get("stack") or 1) if t else 0


def sell_price(it, sell_ratio=3, max_sell=20000):
    """Client's sell price (0x8294b0): Price (per stack) * SellRatio / 10 * itemsellprice% / 100, capped at
    MaxSellCost * itemsellprice% / 100. Sockets pick the row, the option count the grade column."""
    from .gamedata import data
    it = norm(it)
    t = table().get(it["i"])
    if not t:
        return 0
    m = data().sell_mult(len(it.get("s") or []), len(it.get("o") or []))
    return min(unit_price(it, t["price"]) * sell_ratio // 10 * m // 100, max_sell * m // 100)


def name(it):
    it = norm(it)
    t = table().get(it["i"])
    return "%s%s" % (t["name"] if t else "item#%d" % it["i"], " x%d" % it["c"] if it.get("c") else "")


def size(it):
    t = table().get(norm(it)["i"])
    return (t["w"], t["h"]) if t else (1, 1)


def max_stack(it):
    t = table().get(norm(it)["i"])
    return t["stack"] if t else 0


def auto_stack(it):
    """Client Package::FindAutoStack (0x639800): only merges when item CSV AutoStack == 1."""
    t = table().get(norm(it)["i"])
    return bool(t and t.get("auto_stack") == 1)


# ---------- bag grid ----------
def pos_split(pos):
    return pos // BAG_CELLS, (pos % BAG_CELLS) % BAG_W, (pos % BAG_CELLS) // BAG_W


def pos_join(bag, x, y):
    return bag * BAG_CELLS + y * BAG_W + x


def stacks(idx, n):
    """How many of an item go into each bag entry: [100, 20] for 120 of a 100-stack, [None] * n if it does not stack."""
    top = max_stack({"i": idx})
    if top <= 1:
        return [None] * n
    return [top] * (n // top) + ([n % top] if n % top else [])


class Bag:
    """View over ch["bag"] = [[pos, item], ...] with footprint checks."""
    KEY, PAGES, W, H = "bag", BAGS, BAG_W, BAG_H

    def __init__(self, ch, key=None):
        if key:
            self.KEY = key
        ch.setdefault(self.KEY, [])
        self.ch = ch
        ch[self.KEY] = [[p, norm(i)] for p, i in ch[self.KEY]]
        if self.KEY == "bag":
            # the client unlocks bag pages 3/4 only with Traveler's Backpacks (LoadInfo FLAG low byte = page count,
            # 2..4, see pcdata.loadinfo / cashitems); never place anything on a page the client has locked
            self.PAGES = bag_pages(ch)

    @staticmethod
    def pos_join(b, x, y):
        return pos_join(b, x, y)

    @staticmethod
    def pos_split(pos):
        return pos_split(pos)

    @property
    def entries(self):
        return self.ch[self.KEY]

    def cells(self, pos, it):
        b, x, y = self.pos_split(pos)
        w, h = size(it)
        if b >= self.PAGES or x + w > self.W or y + h > self.H:
            return None
        return {self.pos_join(b, x + dx, y + dy) for dx in range(w) for dy in range(h)}

    def at(self, cell):
        """entry whose footprint covers this cell"""
        for e in self.entries:
            c = self.cells(e[0], e[1])
            if c and cell in c:
                return e
        return None

    def overlaps(self, pos, it, ignore=None):
        cs = self.cells(pos, it)
        if cs is None:
            return None
        return [e for e in self.entries if e is not ignore and (self.cells(e[0], e[1]) or set()) & cs]

    def free_spot(self, it):
        for b in range(self.PAGES):
            for y in range(self.H):
                for x in range(self.W):
                    p = self.pos_join(b, x, y)
                    if self.overlaps(p, it) == []:
                        return p
        return None

    def merge_target(self, it):
        """Mirror client Package::FindAutoStack (0x639800): scan in (page, y, x) order and only
        merge when AutoStack == 1 and existing + incoming <= max_stack (never split across slots)."""
        cnt = it.get("c", 0)
        if not cnt or not auto_stack(it):
            return None
        m = max_stack(it)
        if m <= 1:
            return None
        for e in sorted(self.entries, key=lambda x: x[0]):
            if e[1]["i"] == it["i"] and e[1].get("c", 0) + cnt <= m:
                return e
        return None

    def add(self, it):
        """auto-place like the client (0x827870 -> 0x639800 / 0x639120): merge whole stack if it fits
        in an existing AutoStack==1 stack, otherwise place in the first free spot.
        Returns the list of (pos, item) changed, or None when it does not fit."""
        it = dict(norm(it))
        e = self.merge_target(it)
        if e is not None:
            e[1]["c"] += it["c"]
            return [e]
        p = self.free_spot(it)
        if p is None:
            return None
        e = [p, it]
        self.entries.append(e)
        return [e]

    def remove(self, e):
        self.entries.remove(e)

    def count(self, idx):
        return sum(e[1].get("c") or 1 for e in self.entries if e[1]["i"] == idx)

    def take(self, idx, n):
        """remove n of item idx (stack-aware); returns True if enough were there.  From the first cell on, like the client
        does for 0x5000005 (0x8298c0, walk 0x639660): in any other order the free cells of the two differ afterwards."""
        if self.count(idx) < n:
            return False
        for e in sorted(self.entries, key=lambda x: x[0]):
            if n <= 0:
                break
            if e[1]["i"] != idx:
                continue
            c = e[1].get("c") or 1
            if c <= n:
                self.entries.remove(e); n -= c
            else:
                e[1]["c"] -= n; n = 0
        return True


class Storage(Bag):
    """NPC warehouse, ch["storage"]. ui_storagewnd.txt: 4 tabs of a 319x319 slot with 32 px cells = 10x10. The
    LoadStorage record (0x2040003, parser 0x491810) carries one u8 position split as page = pos/100,
    y = pos%100/10, x = pos%10.  Two tabs: the client shows no more (btn_tab2 and btn_tab3 are invisible, 0x6b8900 knows btn_tab0 and
    btn_tab1).  Until 1.4.2 there were three here, and what went into the third could not be seen or taken: inventory.stow_cursor gets it back."""
    KEY, PAGES, W, H = "storage", 2, 10, 10

    @staticmethod
    def pos_join(b, x, y):
        return b * 100 + y * 10 + x

    @staticmethod
    def pos_split(pos):
        return pos // 100, pos % 10, pos % 100 // 10


class PetBag(Bag):
    """Pet inventory grid (ui_petinvenwnd.txt slotbag: 320x128 with 32x32 cells = 10x4 = 40 cells).
    Position is y * 10 + x (0..39). Automatically migrates legacy list-indexed pet_bag entries."""
    KEY, PAGES, W, H = "pet_bag", 1, 10, 4

    def __init__(self, ch, key=None):
        super().__init__(ch, key)
        self._migrate_legacy()

    @staticmethod
    def pos_join(b, x, y):
        return y * 10 + x

    @staticmethod
    def pos_split(pos):
        return 0, pos % 10, pos // 10

    def _migrate_legacy(self):
        """Ensure every stored entry occupies valid non-overlapping cells in 10x4."""
        raw = list(self.entries)
        used = set()
        valid = True
        for p, it in raw:
            if not isinstance(p, int) or p < 0 or p >= self.W * self.H:
                valid = False
                break
            cs = self.cells(p, it)
            if cs is None or (cs & used):
                valid = False
                break
            used |= cs
        if valid:
            return
        self.ch[self.KEY] = []
        for _, it in raw:
            self.add(it)


def storage_pages(ch):
    return max(1, min(Storage.PAGES, int(ch.get("storage_pages", Storage.PAGES))))


def bag_pages(ch):
    return max(2, min(BAGS, int(ch.get("bag_pages", 2))))


def no_room(ch, it):
    """Why a thing does not go into the bag: a tall one needs its cells in one piece, however many single cells are free."""
    bag, (w, h) = Bag(ch), size(it)
    free = bag.PAGES * bag.W * bag.H - len(set().union(*[bag.cells(*e) or set() for e in bag.entries]))
    t = table().get(norm(it)["i"]) or {"name": "?"}
    if free < w * h:
        return "No room for %s: all %d bag pages are full." % (t["name"], bag.PAGES)
    return "No room for %s: it needs %d x %d free cells in one piece. %d cells are free on %d pages, but none of the gaps is big enough." % (t["name"], w, h, free, bag.PAGES)


RECORD = 960                                    # bytes of one record: a packet holds 1024 with its head (16) and the character (8)


def load_records(entries):
    """u16 TotalSize (BE), then {u8 size incl. these 2 bytes, u8 position, stream item}: as many records as the things need.
    The client adds every record to what it has and counts none (0x48eaa0, 0x491810)."""
    out = [b""]
    for p, it in entries:
        s = stream(it); s = struct.pack(">BB", len(s) + 2, p) + s
        if len(out[-1]) + len(s) > RECORD - 2: out.append(b"")
        out[-1] += s
    return [struct.pack(">H", 2 + len(b)) + b for b in out]


def loadstorage_records(ch):
    """LoadStorage (0x2040003), as many messages as the things need"""
    st = Storage(ch)
    return load_records([e for e in st.entries if st.pos_split(e[0])[0] < st.PAGES])


def loadbag_records(ch):
    """LoadBag (0x2040002, parser 0x48eaa0): one message per bag, more when a bag is full of gear with stones and options"""
    Bag(ch)
    return [r for b in range(BAGS) for r in load_records([e for e in ch["bag"] if e[0] // BAG_CELLS == b])]
