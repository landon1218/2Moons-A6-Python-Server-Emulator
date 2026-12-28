"""Character data: class tables from data/share, new-character defaults, and the binary records the
client parses on the select screen.

Records (all big-endian, read by the client's stream reader):
  LoadInfo  (msg 0x2040000)  91 bytes, starts with u16 TotalSize == 0x5b   parser 0x48b320
  LoadSuit  (msg 0x2040001)  u16 TotalSize, then items {u8 size>=3, u8 position, item bytes[size-2]}  parser 0x48cf10
  Name      (msg 0x2060002)  char[25]                                                     handler 0x630400
Each message has 8 bytes of prefix between the 16-byte header and the record (the client reads from msg+0x18).
"""
import csv, os, struct

from .paths import SHARE


def _rows_by_first_col(path):
    with open(path, newline="", encoding="latin-1") as f:
        return {r[0]: r[1:] for r in csv.reader(f) if r}


def _num(s):
    try:
        return int(s)
    except ValueError:
        return float(s)


class Tables:
    def __init__(self):
        pc = _rows_by_first_col(os.path.join(SHARE, "pc", "pcclass.csv"))
        self.classes = {}
        # columns are class ids ("class,0,1,2,3,4,5,6"): 6 = Aloken, ported from A11 (tools/port_class.py)
        for i, cid in enumerate(pc.get("class", [])):
            if not cid.strip().isdigit():
                continue
            self.classes[int(cid)] = {k: (_num(v[i]) if k not in ("name_eng", "name_kor") else v[i])
                                      for k, v in pc.items() if k != "class" and len(v) > i and v[i] != ""}
        with open(os.path.join(SHARE, "pc", "startpoint.csv"), newline="") as f:
            rd = csv.reader(f); next(rd)
            self.start = {int(r[0]): (int(r[1]), int(r[2])) for r in rd if r}
        with open(os.path.join(SHARE, "arrange", "location.csv"), newline="", encoding="latin-1") as f:
            rd = csv.reader(f); next(rd)
            self.locations = {int(r[0]): dict(name=r[1], map=int(r[2]), x=int(float(r[3])), y=int(float(r[4])),
                                              dir=int(float(r[5]))) for r in rd if r and r[0].strip().isdigit()}


TABLES = None


def tables():
    global TABLES
    if TABLES is None:
        TABLES = Tables()
    return TABLES


def max_hp(cls, level, con):
    c = tables().classes[cls]
    return int(c["HP_DEF"] + c["HP_UP"] * level + c["HP_UP_PER_CON"] * con)


def max_mp(cls, level, spr):
    c = tables().classes[cls]
    return int(c["MP_DEF"] + c["MP_UP"] * level + c["MP_UP_PER_SPR"] * spr)


def new_char(cls, start_loc=0):
    """start_loc = the town picked in the 'Select Start Area' window (create msg +0x29), as its map: 0 Braiken Castle, 7 Loa Castle.
    Each town has three places in arrange/location.csv (Braiken 1-3, Loa 7-9; three further on is where the same people return to)."""
    t = tables(); c = t.classes[cls]
    loc_i, ret_i = t.start.get(cls, (1, 4))
    town = {0: 1, 7: 7}.get(start_loc)
    if town and town + (loc_i - 1) % 3 + 3 in t.locations:
        loc_i = town + (loc_i - 1) % 3; ret_i = loc_i + 3
    loc, ret = t.locations[loc_i], t.locations[ret_i]
    ch = dict(cls=cls, level=1, exp=0, money=0, store_money=0, storage_money=0,
              str=c["STR_DEF"], dex=c["DEX_DEF"], con=c["CON_DEF"], spr=c["SPR_DEF"],
              statpoint=0, skillpoint=0, adv=0, peerage=0,
              map=loc["map"], x=loc["x"], y=loc["y"], dir=loc["dir"],
              rmap=ret["map"], rx=ret["x"], ry=ret["y"], rdir=ret["dir"],
              pk=0, chaotic=0, shield=0, flag=0, pvp=0, win=0, lose=0, draw=0, supply=0,
              skill_clear=0, stat_clear=0, suit=[], dcoin=0)
    ch["hp"] = max_hp(cls, 1, ch["con"]); ch["mp"] = max_mp(cls, 1, ch["spr"])
    ensure_char(ch)
    return ch


# ---------- stat / skill points ----------
# Points granted per level gained (level 1 has none). The client adds the same amounts by itself when it levels
# up from an 0x5090004 EXP message, so these must match the client or the stat window and the server disagree.
STAT_PER_LEVEL = 5          # fallback; the live value is formula.ini byStatPointPerLevel (the client reads it)
SKILL_PER_LEVEL = 1


def stat_per_level():
    from .gamedata import read_formula
    try:
        return int(read_formula().get("byStatPointPerLevel", STAT_PER_LEVEL))
    except ValueError:
        return STAT_PER_LEVEL

# The one skill per class whose level-1 row in data/share/skill/*.csv costs 0 SP at PC level 1
# (found by scanning every skill file): it is granted at creation like the original servers did.
STARTER_SKILLS = {0: 144,    # Azure Knight     k_3_3_powerstrike.csv   Power Strike
                  1: 212,    # Segita Hunter    a_1_1_windshaft.csv     Wind Shaft
                  2: 402,    # Incar Magician   m_1_1_energyjap.csv     Energy Jab
                  3: 736,    # Vicious Summoner s_4_1_crosshack.csv     Cross Hack
                  4: 926,    # Segnale          h_3_1_ruinsskull.csv    Ruins Skull
                  5: 1001,   # Bagi Warrior     b_1_1_wildbash.csv      Wild Bash
                  6: 1202,   # Aloken           l_1_1_thrust.csv        Thrust (ported from A11, as all below)
                  7: 2202,   # Dragon Knight    k2_1_2_powerseal.csv    Power Seal
                  9: 1801,   # Black Wizard     m2_1_1_energyshot.csv   Energy Shot
                  10: 1536,  # Concerra         s2_4_1_crosshack.csv    Cross Hack
                  11: 1722,  # Segeuriper       h2_3_1_ruinsicle.csv    Ruin Sickle
                  12: 2001}  # Half Bagi        b2_1_1_bash.csv         Bash


# ---------- starting equipment ----------
# Equipment slot positions = the suititem_N controls of data/script/ui/game2/ui_invenwnd.txt:
#   4 / 5   tall slots left / right of the body  -> weapon / shield
#   8 / 9 / 10 centre column                     -> helmet / armor / pants
#   11 / 12 lower left / right                   -> gloves / boots
#   0-3, 6, 7, 19, 20 small slots (rings, necklace, ...)
POS_WEAPON, POS_SHIELD, POS_HELMET, POS_ARMOR, POS_PANTS, POS_GLOVES, POS_BOOTS = 4, 5, 8, 9, 10, 11, 12

# Starting weapon per class = the level-1 (or lowest) weapon of that class in item/itemweapon.csv, which are
# also the first entries of the class weapon shops in item/shopset.csv.
STARTER_WEAPON = {0: 2421,   # Azure Knight      Short Sword
                  1: 2871,   # Segita Hunter     Short Bow
                  2: 2971,   # Incar Magician    Ancient Wand
                  3: 2401,   # Vicious Summoner  Shave Dagger (all classes, Lv1). Its own Thorson Fatar 2521
                             #   needs Lv2 + STR 5 and a new Summoner has STR 4, so it could not be used.
                  4: 3121,   # Segnale           Elai
                  5: 3201,   # Bagi Warrior      Iron Knuckle
                  6: 33190,  # Aloken            (AL) Short Spear, A11 45338 (ids from server/data/a11_idmap.json)
                  7: 34080,  # Dragon Knight     Crusher [DK]
                  9: 35192,  # Black Wizard      (WZ) Marmon
                  10: 36089, # Concerra          (CS) Dual Blades
                  11: 37007, # Segeuriper        Scythe [SR]
                  12: 37925} # Half Bagi         (HB) Keltis

# Ammunition pairs with the main-hand weapon in suit position 5. Bow = itemweapon Code 10,
# Arrow = itemetc Type 4 Code 15 (the crossbow's Bolt is Code 16 and is not the Hunter's bow ammo).
STARTER_OFFHAND = {1: (3772, 600)}       # Segita Hunter: Arrow (Large Case) x600, with Short Bow


def item_bytes(index, stack=None):
    """Stored item (see items.py): {"i": index, "c": stack count, "s": sockets, "o": options}."""
    from . import items
    return items.new_item(index, stack)


# Items every character starts with in the bag (index, count): HP / MP potions from item/itemetc.csv.
STARTER_BAG = [(3801, 10), (3802, 10)]   # Health Potion x10, Mana Potion x10
CLASS_STARTER_BAG = {1: [(2401, 1)]}     # Segita Hunter: level-1 Shave Dagger, left in the bag


def base_stats(cls):
    c = tables().classes[cls]
    return dict(str=c["STR_DEF"], dex=c["DEX_DEF"], con=c["CON_DEF"], spr=c["SPR_DEF"])


def grade_points(ch):
    """(stat points, skill points) the grades gave (grades.py)"""
    from . import grades
    return grades.bonus(ch) if ch.get("grade") else (0, 0)


def stat_points_left(ch):
    """Derived, so it can never drift: everything earned by levelling minus what is already in the stats."""
    spent = sum(ch[k] - v for k, v in base_stats(ch["cls"]).items())
    return max(0, (ch["level"] - 1) * stat_per_level() + ch.get("bonus_statpoint", 0) + grade_points(ch)[0] - spent)


def skill_points_left(ch):
    spent = ch.get("skill_spent", 0)
    return max(0, (ch["level"] - 1) * SKILL_PER_LEVEL + ch.get("bonus_skillpoint", 0) + grade_points(ch)[1] - spent)


def ensure_char(ch):
    """Fill fields added after a character was created (old saves) and refresh the derived point counters."""
    ch.setdefault("rebirth", 0)
    for k in ("money", "store_money", "storage_money"):                     # bots that traded with each other had 62131.0 DIL until 1.4.2 and could buy nothing
        if isinstance(ch.get(k), float): ch[k] = int(ch[k])
    if "dark" in ch: ch["gp"] = ch.get("gp", 0) + ch.pop("dark")           # the Grade Points' old name
    ch.setdefault("skills", [])          # [[skill index, level], ...]
    ch.setdefault("skill_slots", [])     # [[quick-slot position, skill index], ...]
    ch.setdefault("skill_spent", 0)
    starter = STARTER_SKILLS.get(ch["cls"])
    if starter and not any(s[0] == starter for s in ch["skills"]):
        ch["skills"].insert(0, [starter, 1])
        if not any(sl[1] == starter for sl in ch["skill_slots"]):
            ch["skill_slots"].append([0, starter])
    if not ch.get("bar_low"):
        # the skill bar's page 1 used to be its top row and is the lowest one now: a bar arranged from the bottom up keeps its look
        ch["bar_low"] = 1
        rows = {sl[0] // 10 for sl in ch["skill_slots"]}
        if 2 in rows and 0 not in rows:
            ch["skill_slots"] = [[(2 - p // 10) * 10 + p % 10, i] for p, i in ch["skill_slots"]]
    if not ch.get("starter_gear"):
        ch["starter_gear"] = 1
        ch.setdefault("suit", [])
        w = STARTER_WEAPON.get(ch["cls"])
        if w and not any(p == POS_WEAPON for p, _ in ch["suit"]):
            ch["suit"].append([POS_WEAPON, item_bytes(w)])
        offhand = STARTER_OFFHAND.get(ch["cls"])
        if offhand and not any(p == POS_SHIELD for p, _ in ch["suit"]):
            ch["suit"].append([POS_SHIELD, item_bytes(*offhand)])
    from . import items
    ch["suit"] = [[p, items.norm(i)] for p, i in ch.get("suit", [])]
    ch.setdefault("bag", [])
    ch["bag"] = [[p, items.norm(i)] for p, i in ch["bag"]]
    ch.setdefault("cursor", None)
    if not ch.get("starter_bag"):
        ch["starter_bag"] = 1
        bag = items.Bag(ch)
        for idx, n in STARTER_BAG + CLASS_STARTER_BAG.get(ch["cls"], []):
            if items.table().get(idx):
                bag.add(items.new_item(idx, n))
    ch["statpoint"] = stat_points_left(ch)
    ch["skillpoint"] = skill_points_left(ch)
    return ch


def skill_rec(ch):
    """LoadSkill (msg 0x204000f, parser 0x492660): u16 TotalSize, u8 count, count x {u16 Index, u8 Level}.
    TotalSize is big-endian (parser swaps it) but the entries are read raw = LITTLE-endian (verified live)."""
    body = b"".join(struct.pack("<HB", i, lv) for i, lv in ch.get("skills", []))
    return struct.pack(">HB", 3 + len(body), len(ch.get("skills", []))) + body


def skillslot_rec(ch):
    """LoadSkillSlot (msg 0x2040010, parser 0x492cf0): u16 TotalSize, u8 count, count x {u8 position, u16 wIndex} (entries little-endian)."""
    body = b"".join(struct.pack("<BH", pos, i) for pos, i in ch.get("skill_slots", []))
    return struct.pack(">HB", 3 + len(body), len(ch.get("skill_slots", []))) + body


def quest_doing_rec(ch, session=None):
    """LoadQuestDoing (msg 0x2040011, parser 0x4933f0): u16 TotalSize BE, u16 count BE,
    count x {u16 wQuestIndex BE, u8 count0, u8 count1, u8 count2, u8 count3, u32 Time}.
    count0 > 0x80 sets the quest's Complete flag (0x49360b); count1..3 populate <COUNT1>..<COUNT3>.
    Sent during LOCK so active quests load silently without opening the Quest window."""
    from . import quests as QMOD, questdata as QD
    st = QMOD.qstate(ch)
    Q = QD.quests()
    ex = QMOD.exchanges()
    for k in [k for k in st["active"] if int(k) in ex or (int(k) in Q and Q[int(k)].is_info)]:
        st["active"].pop(k)
    entries = []
    for k, a in st["active"].items():
        q = Q.get(int(k))
        if not q:
            continue
        counts = a.get("counts") if isinstance(a.get("counts"), dict) else {}
        c1 = min(255, int(counts.get("1", a.get("n", 0))))
        c2 = min(255, int(counts.get("2", 0)))
        c3 = min(255, int(counts.get("3", 0)))
        done = False
        if q.objectives:
            if session is not None and hasattr(session, "_objectives_met"):
                done = session._objectives_met(q, a)
            else:
                done = all(
                    (QMOD._obj_count(a, o) >= o.count if o.kind == "kill"
                     else (bool(a.get("quiz_passed")) if o.kind == "quiz" else False))
                    for o in q.objectives
                )
        c0 = 0x81 if done else 0
        entries.append(struct.pack(">HBBBBI", q.idx, c0, c1, c2, c3, 0))
    body = b"".join(entries)
    return struct.pack(">HH", 4 + len(body), len(entries)) + body


def quest_done_recs(ch, chunk_size=450):
    """LoadQuestDone (msg 0x2040012, parser 0x493de0): u16 TotalSize BE, u16 count BE, count x u16 wQuestIndex BE.
    Chunked to stay under the 0x400-byte packet limit."""
    from . import quests as QMOD
    done = []
    seen = set()
    for i in QMOD.qstate(ch).get("done", []):
        qi = int(i)
        if 0 < qi <= 0xFFFF and qi not in seen:
            seen.add(qi)
            done.append(qi)
    if not done:
        return [struct.pack(">HH", 4, 0)]
    recs = []
    for off in range(0, len(done), chunk_size):
        chunk = done[off:off + chunk_size]
        body = b"".join(struct.pack(">H", qi) for qi in chunk)
        recs.append(struct.pack(">HH", 4 + len(body), len(chunk)) + body)
    return recs


def bag_flag(ch):
    """LoadInfo FLAG: the client (0x631240) takes its low byte as the bag page count (2..4; else 2). Each
    Traveler's Backpack adds a page (cashitems.on_cash_backpack)."""
    from .items import bag_pages
    return (ch.get("flag", 0) & ~0xFF) | bag_pages(ch)


# Dil cap = the client's: it shows at most 1,000,000,000 (magenta = full) and IGNORES a 0x5030004 gain that
# would pass it (a GM ".money" of 2e9 showed 0 in the bag while the server held 2e9 -> could still buy).
# Values past 2^32 also made LoadInfo's struct.pack throw and cut off the character list.
MAX_MONEY = 1000000000
MAX_DCOIN = 1000000000


def clamp_money(ch):
    for k in ("money", "store_money", "storage_money"):
        ch[k] = max(0, min(int(ch.get(k, 0) or 0), MAX_MONEY))
    if "dcoin" in ch:
        ch["dcoin"] = max(0, min(int(ch.get("dcoin", 0) or 0), MAX_DCOIN))


def money_room(ch, n):
    """Amount of n Dil that still fits under MAX_MONEY (never negative)."""
    return max(0, min(int(n), MAX_MONEY - int(ch.get("money", 0) or 0)))


def loadinfo(ch):
    ensure_char(ch)
    clamp_money(ch)
    ch["exp"] = max(0, min(int(ch.get("exp", 0)), 0xFFFFFFFF))
    u16 = lambda v: max(0, min(int(v or 0), 0xFFFF))
    b = struct.pack(">H6I2I4H6H3H5B2H3I3HI",
                    0x5b, ch["adv"], ch["peerage"], ch["exp"], ch["money"], ch["store_money"], ch["storage_money"],
                    ch["hp"], ch["mp"],
                    u16(ch["str"]), u16(ch["dex"]), u16(ch["con"]), u16(ch["spr"]),
                    ch["x"], ch["y"], ch["rx"], ch["ry"], ch["map"], ch["rmap"],
                    u16(ch["statpoint"]), u16(ch["skillpoint"]), ch["level"],
                    ch["cls"], ch["dir"] & 0xff, ch["rdir"] & 0xff, min(255, ch["skill_clear"]), min(255, ch["stat_clear"]),
                    ch["pk"], ch["chaotic"], ch["shield"], bag_flag(ch), ch["pvp"],
                    ch["win"], ch["lose"], ch["draw"], ch["supply"])
    assert len(b) == 0x5b, len(b)
    return b


def loadsuit(ch):
    from . import items as I
    body = b"".join(struct.pack(">BB", len(it) + 2, pos) + it for pos, it in
                    ((p, I.stream(i)) for p, i in ch.get("suit", [])))
    return struct.pack(">H", 2 + len(body)) + body


def name_rec(name):
    return name.encode("latin-1")[:24].ljust(25, b"\0")


# The client derives its authority level from the character name it connects with (CHECKOUT reply handler
# 0x50be20): "[GM]" -> 2, "[DEV]" -> 3, "[DEKARON]" -> 4, else 0.  Authority 2..4 unlocks the built-in GM
# features, e.g. clicking the map runs the console command "setposition x y" (0x6d1b70).  Staff characters are
# therefore shown to the client with their role tag ([DEV]/[GM]/[OPR]/[VGM], dkserver/roles.py); the server strips
# tags from names the client sends back.  Tags are sent without spaces ("[GM][R2]Name"): the overhead nameplate
# (re/patches/name_prefix_colors.py) shows them spaced and colored ("[GM] [R2] Name").
GM_TAG = "[GM]"


def rebirth_tag(rebirth):
    r = int(rebirth or 0)
    return f"[R{r}]" if r > 0 else ""


def shown_name(name, gm=False, rebirth=0):
    """gm: a role ('dev'/'gm'/'opr'/'vgm'/''), or a bool for the legacy GM flag."""
    from . import roles
    base = strip_tag(name or "")
    return f"{roles.tag(gm)}{rebirth_tag(rebirth)}{base}"


def session_name(sess):
    """The name a session's own client logged in with (sent once by 0x2060002, set as sess.client_name).  Every
    packet that names this player for other clients must use it: the client cannot rename itself mid-session, so a
    rebirth/role change shows up only after the player re-enters the world (rebirth reloads the character anyway).
    Falls back to the current tags before the session is in the world."""
    n = getattr(sess, "client_name", None)
    return n if n else char_shown_name(sess.ch, getattr(sess, "gm", False))


def char_shown_name(ch, gm=False):
    return shown_name(ch.get("name", ""), gm, ch.get("rebirth", 0))


def strip_tag(name):
    import re
    s = name or ""
    while True:
        prev = s
        from .roles import ALL_TAGS
        s = s.lstrip()
        for t in ALL_TAGS:
            if s.upper().startswith(t):
                s = s[len(t):]
        m = re.match(r"^\s*\[R\d+\]\s*", s, re.IGNORECASE)
        if m:
            s = s[m.end():]
        if s == prev:
            return s
