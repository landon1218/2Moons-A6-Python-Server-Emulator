"""Quest definitions rebuilt from the client's own data.

The client ships no quest rules, only dialog and text; this module derives the rules from them:

  share/quest/questfilelist.csv   QuestIndex -> dialog file (MessageIndex, StringCode, Menu0..4 tree)
  share/quest/questtable.csv      QuestIndex -> ParentIndex (a main quest and its ordered sub quests)
  script/string/stringtable_quest*.txt   <cate> quest, code n {text}
  share/creature/npc.csv          JobType 1 entries: which NPCs offer / take each quest

Dialog message numbers used by every quest file:
  10000 offer (menus 10001 accept, 10002 decline) -> 10010 accepted / 10020 declined
  1000 / 11000 still in progress,  20000 turn in (menu 20001 = claim the reward)
  99 too many active quests, 100 / 150 level too low ("[Required Level] Level N"), 110 / 1 bag full,
  5 already completed, 200 "<COUNT1>/N name" kill counter, 201 counter finished.
"""
import csv, logging, os, re
from collections import defaultdict

log = logging.getLogger("quests")

from .paths import SHARE, SCRIPT, ci
STRINGS = os.path.join(SCRIPT, "string")

OFFER, ACCEPT, DECLINE, ACCEPTED, DECLINED = 10000, 10001, 10002, 10010, 10020
PROGRESS, PROGRESS2, TURNIN, CLAIM = 1000, 11000, 20000, 20001
TOO_MANY, LOW_LEVEL, LOW_LEVEL2, BAG_FULL, DONE = 99, 100, 150, 110, 5
MAX_ACTIVE = 20
TODAY = 210                                            # "You already performed this quest today"

_TAG = re.compile(r"<[^>]*>")
_NON_COUNT_TAG = re.compile(r"<(?!COUNT\d+>)[^>]*>")
_COUNT_RE = re.compile(r"<COUNT(\d)>\s*/\s*(\d+)\s*([^\n<.]*)")

# Exact spelling-drift / localization aliases (quest text -> monster.csv names or explicit IDs)
_MOB_EXACT = {
    "eagerhands": {1302, 2609},                       # Lv. 36 Eager Hand / Hell Curse Eager Hand
    "eagerhand": {1302, 2609},
    "pavnil": {2264, 2325},                           # Lv. 110 Favnil
    "favnil": {2264, 2325},
    "oread": {2280, 2324},                            # Lv. 117 Oread
    "illipia": {2333},                                # Lv. 125 Illipia
    "thunderball": {2057},                            # Lv. 86 Thunderbulls
    "thunderbulls": {2057},
    "eliaden": {2009},                                # Lv. 80 Eliaden
    "looper": {2281},                                 # Lv. 101 Looper
    "belita": {2282},                                 # Lv. 103 Bellita
    "bellita": {2282},
    "adonion": {2286},                                # Lv. 105 Adonion
    "giant horas": {1927},                            # Lv. 50 Giant Horace
    "giant horace": {1927},
    "mevsuta": {1801},                                # Lv. 80 Mevshuta
    "mevshuta": {1801},
    "davich": {1802, 2314},                           # Lv. 81 Davich
    "fistrom": {1921},                                # Lv. 60 Fistrom
    "tider": {1922},                                  # Lv. 65 Tider
    "esimed": {1920},                                 # Lv. 72 Esimed
    "frizkhan lord": {1926},                          # Lv. 45 Frizkhan Lord
    "succubus queen": {1928},                         # Lv. 55 Succubus Queen
    "forgery": {2025, 2312},                          # Lv. 91 Forgery
    "demon syph": {2026, 2319},                       # Lv. 92 Demon Syph
    "agacion": {2027, 2326},                          # Lv. 100 Agacion
    "baphomet": {2257, 2320},                         # Lv. 105 Deux Marble (localized as Baphomet)
    "carvin": {2252, 2316},                           # Lv. 85 Carbon (localized as Carvin)
    "tyrant rudney": {3610},                          # Lv. 152 Tyrant Rudene
    "rudney": {3610},
    "sylvan": {2031},                                 # Lv. 32 Sylvan
    "lantea": {2509},                                 # Lv. 127 Lantea
    "argama boss": {2047},                            # Fear Argama
    "dark zombie boss": {2045},                       # Lv. 14 Fear Dark Zombie Boss
    "devil worker boss": {2036},                      # Lv. 17 Fear Devil Worker Boss
    "molluck boss": {2037},                           # Lv. 15 Fear Mollusk Boss
    "cerberus boss": {2046},                          # Lv. 16 Fear Cerberus Boss
}

# Explicit objective definitions for quests whose objectives are item-based, quiz-based,
# multi-boss/localized-name, or boss-kill quests that lack <COUNT1> in the stock stringtable.
# Tuple format: (slot, count, kind, name, mobs_or_none, item_id, dil)
_EXPLICIT_OBJECTIVES = {
    # Lv 60 "A Great Evil" (Loa: Mevshuta, Braiken: Davich) + BW Secret Letter of Zodiac (1501/1511)
    581: [(1, 1, "kill", "Mevshuta", {1801}, 0, 0)],
    582: [(1, 1, "kill", "Mevshuta", {1801}, 0, 0)],
    583: [(1, 1, "kill", "Mevshuta", {1801}, 0, 0)],
    584: [(1, 1, "kill", "Mevshuta", {1801}, 0, 0)],
    585: [(1, 1, "kill", "Mevshuta", {1801}, 0, 0)],
    591: [(1, 1, "kill", "Davich", {1802, 2314}, 0, 0)],
    592: [(1, 1, "kill", "Davich", {1802, 2314}, 0, 0)],
    593: [(1, 1, "kill", "Davich", {1802, 2314}, 0, 0)],
    594: [(1, 1, "kill", "Davich", {1802, 2314}, 0, 0)],
    595: [(1, 1, "kill", "Davich", {1802, 2314}, 0, 0)],
    1501: [(1, 1, "kill", "Davich", {1802, 2314}, 0, 0)],
    1511: [(1, 1, "kill", "Mevshuta", {1801}, 0, 0)],
    # Rookie Maze / Maze of Newbies (Julian 801, Adrian 1)
    1611: [(1, 50, "kill", "Fear Argama", {2047}, 0, 0)],
    1612: [
        (1, 50, "kill", "Fear Mollusk", {2049}, 0, 0),
        (2, 1, "kill", "Mollusk Boss", {2037}, 0, 0),
    ],
    1613: [
        (1, 50, "kill", "Fear Cerberus", {2051}, 0, 0),
        (2, 1, "kill", "Cerberus Boss", {2046}, 0, 0),
    ],
    2191: [(1, 1, "kill", "Devil Worker Boss", {2036}, 0, 0)],
    2196: [(1, 1, "kill", "Cerberus Boss", {2046}, 0, 0)],
    # Chamber of Goddess bosses (Kata 601)
    721: [(1, 1, "kill", "Fistrom", {1921}, 0, 0)],
    731: [(1, 1, "kill", "Tider", {1922}, 0, 0)],
    741: [(1, 1, "kill", "Esimed", {1920}, 0, 0)],
    761: [(1, 1, "kill", "Frizkhan Lord", {1926}, 0, 0)],
    771: [(1, 1, "kill", "Giant Horace", {1927}, 0, 0)],
    781: [(1, 1, "kill", "Succubus Queen", {1928}, 0, 0)],
    # Requiem of Requies bosses
    1061: [(1, 1, "kill", "Forgery", {2025, 2312}, 0, 0)],
    1062: [(1, 1, "kill", "Demon Syph", {2026, 2319}, 0, 0)],
    1064: [(1, 1, "kill", "Agacion", {2027, 2326}, 0, 0)],
    # Python Castle / Avalon / Black Dragon bosses
    1154: [(1, 1, "kill", "Baphomet", {2257, 2320}, 0, 0)],
    1244: [(1, 1, "kill", "Favnil", {2264, 2325}, 0, 0)],
    1302: [(1, 1, "kill", "Carvin", {2252, 2316}, 0, 0)],
    1351: [
        (1, 1, "kill", "Looper", {2281}, 0, 0),
        (2, 1, "kill", "Bellita", {2282}, 0, 0),
        (3, 1, "kill", "Adonion", {2286}, 0, 0),
    ],
    1352: [(1, 1, "kill", "Oread", {2280, 2324}, 0, 0)],
    # Sword of Earth item collection quests
    1702: [(1, 1, "item", "Fortified Obsidian", set(), 6099, 0)],
    1703: [(1, 1, "item", "Blade of the Ancient", set(), 6097, 0)],
    1705: [(1, 1, "item", "Fire Crystal", set(), 6121, 500000)],
    # Fishing Exam & Grey Mullet
    2181: [(1, 3, "quiz", "Fishing Exam", set(), 0, 0)],
    2186: [(1, 5, "item", "Gray Mullet", set(), 56003, 0)],
}

# Exact (offer_npcs, turnin_npcs) for every multi-giver quest where one NPC offers and another receives.
# Quests with twin-city equivalent NPCs (Rodbal 148 & Bilardo 744) accept & turn in at either NPC.
_EXPLICIT_ROLES = {
    111: ({301}, {601}),                   # Noire -> Kata
    113: ({601}, {301}),                   # Kata -> Noire
    121: ({202}, {714}),                   # Aaron -> Sonia
    141: ({714}, {202}),                   # Sonia -> Aaron (Plague Brew)
    142: ({202}, {714}),                   # Aaron -> Sonia
    151: ({714}, {202}),                   # Sonia -> Aaron (real Marrowtar)
    206: ({301}, {302}),                   # Noire -> Asray
    209: ({305}, {301}),                   # Agatha -> Noire
    211: ({103}, {502}),                   # Zarzamus -> Rauf
    471: ({303}, {608}),                   # Geoffery -> Conrad
    512: ({1001}, {501}),                  # Barthol -> Burbachi
    572: ({1501}, {701}),                  # Silvester -> Delkador
    573: ({701}, {1501}),                  # Delkador -> Silvester
    681: ({1103}, {101}),                  # Oscar -> Berks
    691: ({1105}, {114}),                  # Andrew -> Luxy
    692: ({114}, {116}),                   # Luxy -> Yauze
    701: ({1104}, {302}),                  # Jackson -> Asray
    702: ({302}, {1104}),                  # Asray -> Jackson
    711: ({1101}, {1102}),                 # Buravo Lander -> Baron
    922: ({1204}, {604}),                  # Guiness -> Assam
    923: ({604}, {1204}),                  # Assam -> Guiness
    932: ({1206}, {202}),                  # Cooper -> Aaron
    962: ({1206}, {122}),                  # Cooper -> Alley
    963: ({122}, {1206}),                  # Alley -> Cooper
    964: ({1206}, {202}),                  # Cooper -> Aaron
    971: ({605}, {1201, 1206}),            # Tinto -> Gorraine/Cooper
    972: ({1201}, {605}),                  # Gorraine -> Tinto
    991: ({119}, {1302}),                  # Britten -> Hamon
    1011: ({1308}, {1302}),                # Boses -> Hamon
    1036: ({136}, {201}),                  # Orpheus -> Manthalena
    1063: ({1302}, {1203}),                # Hamon -> Varula
    1064: ({1203}, {1203, 1702}),          # Varula -> Varula/Verdi
    1072: ({2}, {3}),                      # Alexis -> Benjamin
    1073: ({3}, {4}),                      # Benjamin -> Bernard
    1081: ({4}, {5}),                      # Bernard -> Charles
    1082: ({5}, {6}),                      # Charles -> Daniel
    1083: ({6}, {7}),                      # Daniel -> Dennis
    1091: ({7}, {8}),                      # Dennis -> Gabriel
    1092: ({8}, {9}),                      # Gabriel -> Gustav
    1102: ({802}, {803}),                  # Rick -> Marcelle
    1103: ({803}, {804}),                  # Marcelle -> Paul
    1111: ({804}, {805}),                  # Paul -> Phillippe
    1112: ({805}, {806}),                  # Phillippe -> Raymond
    1113: ({806}, {807}),                  # Raymond -> Tristan
    1121: ({807}, {808}),                  # Tristan -> Vincent
    1122: ({808}, {809}),                  # Vincent -> Xavier
    1151: ({1302}, {1311}),                # Hamon -> Carlyle
    1152: ({1311}, {1311}),                # Carlyle -> Carlyle (Python Gate is portal)
    1153: ({1311}, {1901, 1903}),          # Carlyle -> Python/Hell Gate
    1154: ({1901, 1903}, {1907}),          # Gate -> Sumatra Choi
    1243: ({1801}, {1802}),                # Molokai -> Thuban
    1301: ({1102}, {1707}),                # Baron -> Bingo
    1302: ({1707}, {1707}),                # Bingo -> Bingo (kill Carvin)
    1351: ({2003}, {2003, 2006}),          # Ithis -> Ithis/Fire Pot
    1361: ({1706}, {1707}),                # Lorca -> Bingo
    1363: ({1706}, {1701}),                # Lorca -> Gregory
    1364: ({1701}, {1707}),                # Gregory -> Bingo
    1371: ({1707}, {1307}),                # Bingo -> Lassaron
    1373: ({1307}, {1102}),                # Lassaron -> Baron
    1381: ({1801}, {1701}),                # Molokai -> Gregory
    1383: ({1701}, {1801}),                # Gregory -> Molokai
    1701: ({1307}, {160}),                 # Lassaron -> Ishtar
    1702: ({160}, {160}),                  # Ishtar -> Ishtar (Sand Piles are interaction objects)
    1704: ({160}, {113}),                  # Ishtar -> Axion
    1705: ({113}, {113}),                  # Axion -> Axion
    1706: ({113}, {1307}),                 # Axion -> Lassaron
    2021: ({115}, {304}),                  # Holde -> Jericho
    2031: ({715}, {302}),                  # Gerrard -> Asray
    2041: ({305}, {501}),                  # Agatha -> Burbachi
    2051: ({120}, {1}),                    # Bebero -> Adrian (kill + deliver)
    2061: ({713}, {801}),                  # Pablos -> Julian (kill + deliver)
    2071: ({701}, {1001}),                 # Delkador -> Barthol
    2081: ({304}, {3103}),                 # Jericho -> Dupre
    2082: ({3103}, {3101}),                # Dupre -> Hermas (kill Opucus + report)
    2091: ({143}, {120}),                  # Carmen -> Bebero
    2096: ({715}, {713}),                  # Gerrard -> Pablos
    2181: ({148, 744}, {148, 744}),        # Fishing Exam (Braiken/Loa)
    2186: ({148, 744}, {148, 744}),        # Grey Mullet (Braiken/Loa)
    2201: ({813}, {735}),                  # Koerth -> Esteban
    2203: ({735}, {813}),                  # Esteban -> Koerth
    2211: ({813}, {811}),                  # Koerth -> Mystra
    2212: ({811}, {143}),                  # Mystra -> Carmen
    2214: ({143}, {811}),                  # Carmen -> Mystra
}

# Braiken & Loa First Assignment (1801..1831, 1901..1931): starter NPC offers, all 12 Skill Masters turn in
# Class IDs: 0=AK, 1=SH, 2=IM, 3=VS, 4=SG, 5=BW, 6=Aloken, 7=Dragon Knight, 9=Black Wizard, 10=Concerra, 11=Segeuriper, 12=Half Bagi
_BRAIKEN_CLASS_MASTER = {
    0: 125,   # Duncan (Knight)
    1: 126,   # Tanesia (Hunter)
    2: 116,   # Yauze (Magician)
    3: 127,   # Ingrim (Summoner)
    4: 139,   # Amie (Segnale)
    5: 155,   # Virakocha (Bagi Warrior)
    6: 164,   # Maia (Aloken)
    7: 190,   # Draco (Dragon Knight)
    9: 184,   # Luca (Black Wizard)
    10: 178,  # Kira (Concerra)
    11: 181,  # Leslie (Segeuriper)
    12: 187,  # Eras (Half Bagi)
}
_LOA_CLASS_MASTER = {
    0: 724,   # Judene (Knight)
    1: 725,   # Bruna (Hunter)
    2: 716,   # Eloi (Magician)
    3: 726,   # Giovanni (Summoner)
    4: 738,   # Valerie (Segnale)
    5: 751,   # Natos (Bagi Warrior)
    6: 759,   # Ainu (Aloken)
    7: 781,   # Vaelor (Dragon Knight)
    9: 775,   # Krief (Black Wizard)
    10: 769,  # Cleta (Concerra)
    11: 772,  # Leford (Segeuriper)
    12: 778,  # Lian (Half Bagi)
}
_BRAIKEN_MASTERS = set(_BRAIKEN_CLASS_MASTER.values())
_LOA_MASTERS = set(_LOA_CLASS_MASTER.values())
FIRST_ASSIGNMENT_PAGE = {
    0: 20000, 1: 21000, 2: 22000, 3: 23000, 4: 24000, 5: 25000,
    6: 26000, 7: 27000, 9: 28000, 10: 29000, 11: 30000, 12: 31000,
}

# Cross-chain prerequisites (quest -> required completed quest)
_EXTRA_PREREQ = {
    141: 121,    # Marrowtar (poison branch) follows The Bonereaver's Lament (truth choice)
    151: 121,    # Marrowtar (cure branch) follows The Bonereaver's Lament (lie choice)
    551: 142,    # The Malady follows Sonia's Secret (poison branch)
    561: 151,    # A Bone To Pick follows Marrowtar (cure branch)
    # Braiken Gates (1071..1073 -> 1081..1083 -> 1091..1092) & Loa Gates (1101..1103 -> 1111..1113 -> 1121..1122)
    1081: 1073,
    1091: 1083,
    1111: 1103,
    1121: 1113,
    # Starter chains follow-ups: Carmen -> Bebero -> Adrian (Braiken) & Gerrard -> Pablos -> Julian (Loa)
    2051: 2091,
    2061: 2096,
    # Fishing Exam -> Grey Mullet
    2186: 2181,
}
# Per-class starter progression: Spider/Mofa Hunt -> Holde's Keys / Repair Request -> Merchants of Braiken/Loa
for _c in range(6):
    _EXTRA_PREREQ[1941 + _c * 5] = 1842 + _c * 5   # Holde's Keys requires Spider Hunt
    _EXTRA_PREREQ[2121 + _c * 5] = 1941 + _c * 5   # Merchants of Braiken requires Holde's Keys
    _EXTRA_PREREQ[1971 + _c * 5] = 1872 + _c * 5   # Repair Request requires Mofa Hunt
    _EXTRA_PREREQ[2151 + _c * 5] = 1971 + _c * 5   # Merchants of Loa requires Repair Request

# Class-dependent cross-chain prerequisites: quest -> {cls: required_quest}
_CLASS_PREREQ = {
    2091: {c: 2124 + c * 5 for c in range(6)},     # Carmen's Reports requires class's Carmen the Alchemist
    2096: {c: 2154 + c * 5 for c in range(6)},     # Gerrard's Demanding Request requires class's Gerrard the Stash Holder
}

# Braiken & Loa First Assignment quest IDs (turn in ONLY at player's own class Skill Master)
BRAIKEN_FIRST_ASSIGNMENT = frozenset(1801 + k * 5 for k in range(7))
LOA_FIRST_ASSIGNMENT = frozenset(1901 + k * 5 for k in range(7))

# Explicit turn-in menus under 20000 that mean "decline / come back later", NOT claim reward
_DECLINE_TURNIN = {
    1364: frozenset({20002}),
    1381: frozenset({20002}),
}

_CLASS_PREFIXES = (
    ("azure knight", 0),
    ("segita hunter", 1),
    ("segita killer", 1),
    ("incar magician", 2),
    ("vicious summoner", 3),
    ("segnale", 4),
    ("bagi warrior", 5),
)

# Mutually exclusive quest groups (taking/finishing one retires the others)
_EXCLUSIVE_GROUPS = [
    (373, 953, 1493),      # Deprecated Loa "Introduction Letter" copies on Julian (801)
    (141, 151),            # Blood of the Abyss branches on Sonia (714)
]

# Standalone quests that share a parent in questtable.csv but are NOT sequential steps
_UNLINK_PARENTS = {2100, 2110}   # Master's Advice (1 per class Skill Master)


def plain(text):
    return _TAG.sub("", text or "").strip()


def _quest_string_files():
    """Exact QUEST stringtable files listed in script/string/list.txt (matching Dekaron.exe's loader)."""
    lst = os.path.join(STRINGS, "list.txt")
    if os.path.exists(lst):
        out = []
        with open(lst, encoding="latin-1") as f:
            for raw in f:
                s = raw.strip()
                if s.upper().startswith("QUEST,"):
                    rel = s.split(",", 1)[1].strip().replace("\\", os.sep).replace("/", os.sep)
                    fp = ci(os.path.join(SCRIPT, rel))        # the list says String/Stringtable_quest16.txt, the disk string/stringtable_quest16.txt
                    if os.path.exists(fp):
                        out.append(fp)
                    else:
                        log.error("quest texts missing: list.txt names %s, which is not there; its quests have no dialogs", rel)
        if out:
            return out
    return [os.path.join(STRINGS, fn) for fn in sorted(os.listdir(STRINGS))
            if fn.lower().startswith(("stringtable_quest", "stringtable_request")) and fn.lower().endswith(".txt")]


def _strings():
    """{quest: {code: text}} from every QUEST stringtable the client loads via list.txt."""
    out = defaultdict(dict)
    for fp in _quest_string_files():
        cate = code = None
        buf = None
        with open(fp, encoding="latin-1") as f:
            for raw in f:
                line = raw.rstrip("\r\n")
                if buf is not None:
                    if line.strip() == "}":
                        out[cate][code] = "\n".join(buf).strip("\n")
                        buf = None
                    else:
                        buf.append(line)
                    continue
                m = re.match(r"\s*<cate>\s*(\d+)", line)
                if m:
                    cate = int(m.group(1))
                    continue
                m = re.match(r"\s*code\s*(\d+)", line)
                if m:
                    code = int(m.group(1))
                    continue
                if line.strip() == "{" and cate is not None and code is not None:
                    buf = []
    return out


_LOW_LEVEL_HINTS = (
    "level", "req.", "ready", "strong", "experience", "qualif",
    "weak", "early", "underpowered", "too low", "come back later", "death wish",
    "trustworthy",
)
_INV_HINTS = ("inventory", "bag", "space", "room", "empty", "slot")


def _attach_string_meta(quests, strings):
    """Record which dialog message IDs actually exist in the client's loaded QUEST stringtables,
    and classify low-level / bag-full / in-progress messages so the server never sends a missing code."""
    for q in quests.values():
        s = strings.get(q.idx, {})
        q.valid_codes = frozenset(mid for mid, (sc, _m) in q.dialog.items() if sc in s)
        # Low-level dialog/notice: prefer 1000 (NPC dialog) if its text is about level/readiness,
        # then 100 / 150 only if present and not an inventory-full or kill-counter string.
        low = None
        if 1000 in q.valid_codes:
            t = plain(s.get(q.dialog[1000][0], "")).lower()
            if any(h in t for h in _LOW_LEVEL_HINTS) and not any(h in t for h in _INV_HINTS):
                low = 1000
        if low is None:
            for cand in (100, 150):
                if cand in q.valid_codes:
                    t = plain(s.get(q.dialog[cand][0], "")).lower()
                    if not any(h in t for h in _INV_HINTS) and "<count" not in t and "not have" not in t and "dil" not in t:
                        low = cand
                        break
        q.low_level_msg = low
        # Bag-full dialog/notice: prefer 1100 (NPC dialog), then 110, then 100 if inventory-related.
        bf = None
        if 1100 in q.valid_codes:
            t = plain(s.get(q.dialog[1100][0], "")).lower()
            if any(h in t for h in _INV_HINTS):
                bf = 1100
        if bf is None and 110 in q.valid_codes:
            bf = 110
        if bf is None and 100 in q.valid_codes:
            t = plain(s.get(q.dialog[100][0], "")).lower()
            if any(h in t for h in _INV_HINTS):
                bf = 100
        q.bag_full_msg = bf
        # In-progress reminder: prefer 11000, else 1000 only if 1000 isn't the low-level rejection.
        if PROGRESS2 in q.valid_codes:
            q.progress_msg = PROGRESS2
        elif PROGRESS in q.valid_codes and q.low_level_msg != PROGRESS:
            q.progress_msg = PROGRESS
        else:
            q.progress_msg = None
        # The Elonohm quests count on by one: 10100 accepted, 10200 declined, 10300 level too low, 20000 "what are you still doing here?", 30000 done.
        if q.dialog.get(30000, (0, ()))[1] and TURNIN in q.dialog and not q.dialog[TURNIN][1]:
            q.turnin_msg, q.progress_msg = 30000, TURNIN if TURNIN in q.valid_codes else q.progress_msg
            if 10300 in q.valid_codes: q.low_level_msg = 10300


def _dialog(path):
    tree = {}
    with open(path, newline="", encoding="latin-1") as f:
        for r in csv.reader(f):
            if len(r) >= 7 and r[0].strip().isdigit():
                tree[int(r[0])] = (int(r[1] or 0), [int(x) for x in r[2:] if x.strip().isdigit() and int(x)])
    return tree


class Objective:
    __slots__ = ("slot", "count", "kind", "name", "mobs", "item_id", "dil",
                 "progress_code", "done_code", "chance")

    def __init__(self, slot, count, kind, name="", mobs=None, item_id=0, dil=0,
                 progress_code=None, done_code=None):
        self.slot = slot           # 1..3 matching <COUNT1>..<COUNT3>
        self.count = count
        self.kind = kind           # "kill", "item", "quiz"
        self.name = name
        self.mobs = set(mobs or ())
        self.item_id = item_id
        self.dil = dil
        self.chance = 1.0          # kill objectives: how likely a kill counts ("collect 5 of what they carry")
        self.progress_code = progress_code  # 0x50f0006 MessageIndex (e.g. 200 "<COUNT1>/10 Spiders")
        self.done_code = done_code          # 0x50f0006 MessageIndex (e.g. 201 "[message]Congratulations...")

    def __repr__(self):
        return "<Obj slot=%d %s x%d %r mobs=%d item=%d dil=%d prog=%s done=%s>" % (
            self.slot, self.kind, self.count, self.name, len(self.mobs), self.item_id, self.dil,
            self.progress_code, self.done_code)


def _follow():
    """{quest: {answer: page it opens}}: the quest files list pages and answers, which page follows an answer was in the original server's scripts."""
    out = {}
    for quests, m in ((range(1841, 1897, 5), {10011: 10100, 10012: 10200, 10101: 10200, 10201: 10100}),      # Qualification Test: "What is A Type?", "What is B Type?"
                      (range(1842, 1898, 5), {10011: 10100, 10101: 10110, 10111: 10120}),                       # Spider Hunt, Mofa Hunt: levels and stat points
                      ((502, 2082) + tuple(range(2122, 2178, 5)), {10011: 10100}),
                      ((581, 582, 583, 584, 585, 591, 592, 593, 594, 595, 1501, 1511), {10011: 10100}),         # "reading the letter"
                      ((971, 1041, 1051), {15101: 15110}), ((1701,), {10011: 11000}), ((1702,), {10003: 45000}),
                      ((1071, 1101), {10011: 10100, 10012: 10200, 10201: 10210, 10211: 10220, 10221: 10230}),   # the training centres: skills, sockets, parties
                      ((1081, 1111), {10011: 10100, 10101: 10110, 10102: 10120, 10103: 10130}),
                      ((1091, 1121), {10011: 10100, 10101: 10110, 10111: 10120, 10121: 10130})):
        for k in quests: out[k] = m
    return out


FOLLOW = _follow()


class Quest:
    __slots__ = ("turnin_msg", "idx", "parent", "title", "level", "dialog", "givers",
                 "offer_npcs", "turnin_npcs", "cls", "is_info",
                 "objectives", "kill_count", "kill_name", "mobs",
                 "reward_exp", "reward_dil", "reward_dcoin",
                 "reward_items", "reward_counts", "random_rewards", "class_rewards", "choice_rewards", "choose", "reward_sockets", "reward_points", "decline_turnin",
                 "prev", "next", "extra_prereq", "class_prereq", "complete_code", "daily", "commission",
                 "valid_codes", "low_level_msg", "bag_full_msg", "progress_msg")

    def __init__(self, idx):
        self.idx, self.parent, self.title, self.level = idx, idx, "", 1
        self.dialog, self.givers = {}, []
        self.offer_npcs, self.turnin_npcs = set(), set()
        self.cls = None            # None = all classes, else frozenset of class ints (0..5)
        self.is_info = False       # True for non-quest info/advice/gate dialogs (no 20001 turn-in)
        self.objectives = []
        self.kill_count, self.kill_name, self.mobs = 0, "", set()
        self.reward_exp = None     # Optional explicit EXP override from server/data/quests.json
        self.reward_dil = None     # Optional explicit DIL override from server/data/quests.json
        self.reward_dcoin = 25     # D-shop coins granted on completion (default 25)
        self.reward_items = []
        self.reward_counts = {}    # {item_id: how many} where it is more than one
        self.random_rewards = []   # [[weight, item_id, how many], ..]: one of them on top
        self.class_rewards = {}    # {cls_int: [item_id, ...]}
        self.choice_rewards = {}   # {turnin_menu_msg: [item_id, ...]}
        self.reward_points = 0     # rank and purchase points (DK Square)
        self.reward_sockets = {}   # {item_id: empty sockets it comes with}
        self.choose = {}           # {cls_int or "*": (message that asks, {menu_msg: (item_id, how many)})}: asked after the turn-in
        self.decline_turnin = frozenset()
        self.prev, self.next = None, None
        self.extra_prereq = None
        self.class_prereq = {}     # {cls_int: prereq_qid}
        self.commission = None     # {"price", "boards", "random", "high"}: from a Commission Center (commissions.py)
        self.daily = False         # can be done again the next day (A11 quest type 4)
        self.complete_code = None  # optional 0x50f0006 MessageIndex when all multi-objectives complete
        self.valid_codes = None    # frozenset of MessageIndex with text in client stringtables (None for synthetic tests)
        self.low_level_msg = None
        self.bag_full_msg = None
        self.progress_msg = None
        self.turnin_msg = TURNIN

    def follow(self, m):
        """The page the answer m opens, None = the talk ends."""
        to = FOLLOW.get(self.idx, {}).get(m); c = self.dialog.get(m, (0, ()))[1]
        if to is None and len(c) == 1 and any(m in ms for _t, ms in self.dialog.values()): to = c[0]      # newer files say it themselves
        return to if to is not None and self.has_text(to) else None

    def has_text(self, mid):
        """True iff mid exists in this quest's dialog AND has a string in the client's loaded stringtables."""
        if mid not in self.dialog:
            return False
        if self.valid_codes is None:
            return True
        return mid in self.valid_codes

    def msg(self, *wanted):
        """The first of these message numbers the quest's dialog defines AND has a valid client string for."""
        for w in wanted:
            if self.has_text(w):
                return w
        return None

    def __repr__(self):
        return "<Quest %d %r lv%d cls=%s objs=%d offer=%s turnin=%s prev=%s>" % (
            self.idx, self.title, self.level, self.cls, len(self.objectives),
            sorted(self.offer_npcs), sorted(self.turnin_npcs), self.prev)


def _strip_lv(name):
    """Strip 'Lv. 12 ' prefix from monster names in monster.csv."""
    return re.sub(r"^lv\.?\s*\d+\s+", "", name.strip().lower())


def _monster_index(name, monsters):
    """Monster indices whose name matches a quest's plain-English target ('lizardmen', 'Spider Larvas')."""
    raw = name.lower().strip(" .,:;!")
    if raw in _MOB_EXACT:
        return set(_MOB_EXACT[raw])
    want = re.sub(r"\bboss\b", "", raw).strip(" .!")
    if want in _MOB_EXACT:
        return set(_MOB_EXACT[want])
    stems = {want}
    for a, b in (("men", "man"), ("ies", "y"), ("i", "us"), ("es", ""), ("s", ""), ("cs", "k"), ("ks", "k")):
        if want.endswith(a):
            stems.add(want[: -len(a)] + b)
    for s in list(stems):
        if s in _MOB_EXACT:
            return set(_MOB_EXACT[s])
    squash = lambda t: re.sub(r"[^a-z]", "", t).replace("cs", "k").replace("ck", "k").replace("c", "k")
    sq = {squash(s) for s in stems if len(squash(s)) >= 4}
    # Pass 1: exact monster name (after stripping "Lv. N ") or suffix match
    exact_hits = set()
    broad_hits = set()
    for i, m in monsters.items():
        mn = _strip_lv(m["name"])
        words = mn.split()
        if mn in stems or squash(mn) in sq:
            exact_hits.add(i)
        if mn in stems or any(s == mn or s in words or mn.endswith(" " + s) for s in stems) \
                or squash(mn) in sq or (words and squash(words[-1]) in sq):
            broad_hits.add(i)
    # Prefer exact matches when targeting a base mob like "Spider" so "Spider Larva" doesn't count for "Spiders"
    hits = exact_hits if (exact_hits and "boss" not in raw) else broad_hits
    if not hits:
        import difflib
        names = {}
        for i, m in monsters.items():
            mn = _strip_lv(m["name"])
            for w in [mn] + mn.split():
                names.setdefault(w, set()).add(i)
        for s in stems:
            for w in difflib.get_close_matches(s, list(names), n=3, cutoff=0.8):
                hits |= names[w]
    if "boss" in raw:
        bosses = {i for i in broad_hits if "boss" in monsters[i]["name"].lower() or monsters[i].get("boss")}
        hits = bosses or hits
    return hits


_STOP_WORDS = {
    "Heart", "Soul", "Dark", "Stone", "Tyrant", "Blood", "Feather", "Feathers",
    "Dust", "Dusts", "Light", "Fistful", "Bone", "Bones", "Journal", "Journals",
    "Scale", "Scales", "Piece", "Contract", "Abaddon", "From", "The", "Of",
}


def _match_mobs_for_target(target_name, monsters):
    mobs = _monster_index(target_name, monsters)
    if mobs:
        return mobs
    # Collection targets embed the monster's name: "feathers of Eliaden", "Pavnil's blood",
    # "fistful of Thunderball's light dusts", "Heart of Soul from Magimata"
    for w in reversed(re.findall(r"[A-Za-z']+", target_name)):
        base = re.sub(r"'s$", "", w)
        if len(base) < 4 or base.capitalize() in _STOP_WORDS:
            continue
        mobs = _monster_index(base, monsters)
        if mobs:
            return mobs
    return set()


def _apply_class_and_roles(quests):
    """Assign exact class restrictions and offer/turn-in NPC sets for all class chains & multi-giver quests."""
    # 1. Six-class Braiken/Loa starter combat chains (1841..1897)
    for base, masters in ((1840, _BRAIKEN_CLASS_MASTER), (1870, _LOA_CLASS_MASTER)):
        for c in range(6):
            for step in (1, 2):
                qid = base + c * 5 + step
                if qid in quests:
                    quests[qid].cls = frozenset({c})

    # 2. Six-class Lv 5 Lost Stash Key (Skill Master -> Holde 115) & Broken Sword (Skill Master -> Pablos 713)
    for base, masters, receiver in (
        (1941, _BRAIKEN_CLASS_MASTER, 115),
        (1971, _LOA_CLASS_MASTER, 713),
    ):
        for c in range(6):
            sm_npc = masters[c]
            qid = base + c * 5
            if qid in quests:
                q = quests[qid]
                q.cls = frozenset({c})
                q.offer_npcs = {sm_npc}
                q.turnin_npcs = {receiver}

    # 3. Six-class Lv 5 Merchants of Braiken (2121..2149) & Merchants of Loa (2151..2179)
    # Braiken: Holde(115) -> Weapon -> Armor -> Axion(113) -> Carmen(143)
    braiken_merchants = [
        (128, 114),  # 0 AK: Alice -> Luxy
        (129, 122),  # 1 SH: Bella -> Alley
        (130, 124),  # 2 IM: Celestene -> Dorothy
        (131, 123),  # 3 VS: Daisy -> Nicole
        (140, 141),  # 4 SG: Sabine -> Beatrix
        (153, 154),  # 5 BW: Tatiana -> Naste
    ]
    for c, (wpn, arm) in enumerate(braiken_merchants):
        b = 2120 + c * 5
        roles = {
            b + 1: ({115}, {wpn}),
            b + 2: ({wpn}, {arm}),
            b + 3: ({arm}, {113}),
            b + 4: ({113}, {143}),
        }
        for qid, (off, ti) in roles.items():
            if qid in quests:
                quests[qid].cls = frozenset({c})
                quests[qid].offer_npcs = set(off)
                quests[qid].turnin_npcs = set(ti)

    # Loa: Pablos(713) -> Weapon -> Armor -> Isadora(741) -> Gerrard(715)
    loa_merchants = [
        (714, 730),  # 0 AK: Sonia -> Hestia
        (721, 727),  # 1 SH: Audrey -> Emily
        (722, 728),  # 2 IM: Katie -> Florence
        (723, 729),  # 3 VS: Isabelle -> Gemma
        (739, 740),  # 4 SG: Anais -> Damien
        (749, 750),  # 5 BW: Kilu -> Poia
    ]
    for c, (wpn, arm) in enumerate(loa_merchants):
        b = 2150 + c * 5
        roles = {
            b + 1: ({713}, {wpn}),
            b + 2: ({wpn}, {arm}),
            b + 3: ({arm}, {741}),
            b + 4: ({741}, {715}),
        }
        for qid, (off, ti) in roles.items():
            if qid in quests:
                quests[qid].cls = frozenset({c})
                quests[qid].offer_npcs = set(off)
                quests[qid].turnin_npcs = set(ti)

    # 4. Lv 60 "A Great Evil" (581..585 Delkador, 591..595 Berks): 5 classes 0..4; BW uses 1501 (Berks) & 1511 (Delkador)
    for base in (581, 591):
        for c in range(5):
            qid = base + c
            if qid in quests:
                quests[qid].cls = frozenset({c})
    for qid in (1501, 1511):
        if qid in quests:
            quests[qid].cls = frozenset({5})
            quests[qid].level = max(quests[qid].level, 60)

    # Orphaned legacy steps whose starter/turn-in NPC was removed from npc.csv when Acclaim replaced the chain
    for qid in (53, 163, 164, 373, 953, 1493):
        if qid in quests:
            quests[qid].offer_npcs = set()
            quests[qid].turnin_npcs = set()

    # 5. Master's Advice (2101..2106 Braiken, 2111..2116 Loa): class-specific NPC info dialogs
    for base in (2101, 2111):
        for c in range(6):
            qid = base + c
            if qid in quests:
                quests[qid].cls = frozenset({c})

    # 6. First Assignment (1801..1831 Braiken, 1901..1931 Loa): starter guard offers, Skill Masters turn in
    for base, masters in ((1801, _BRAIKEN_MASTERS), (1901, _LOA_MASTERS)):
        for k in range(7):
            qid = base + k * 5
            if qid in quests:
                q = quests[qid]
                starters = set(q.givers) - masters
                if starters:
                    q.offer_npcs = starters
                    q.turnin_npcs = set(masters) & set(q.givers)

    # 7. Explicit multi-giver offer/turn-in roles
    for qid, (off, ti) in _EXPLICIT_ROLES.items():
        if qid in quests:
            quests[qid].offer_npcs = set(off)
            quests[qid].turnin_npcs = set(ti)

    # 8. Default for all other quests: all givers can offer; turn-in is next step's givers if chained, else all givers
    orphaned = {53, 163, 164, 373, 953, 1493}
    for q in quests.values():
        if q.idx in orphaned:
            continue
        if not q.offer_npcs:
            q.offer_npcs = set(q.givers)
        if not q.turnin_npcs:
            nxt = quests.get(q.next) if q.next else None
            if not q.objectives and nxt and nxt.givers:
                q.turnin_npcs = set(nxt.givers) & set(q.givers) or set(nxt.givers)
            else:
                q.turnin_npcs = set(q.givers)


_NOTICE_ERR_PHRASES = (
    "level is too low", "inventory is full", "cannot receive", "cannot start",
    "not enough dil", "need some more dil", "maximum number", "cannot warp",
    "do not have", "rid of something", "cannot continue", "offerings are not free",
    "need to destroy", "grounded on this quest", "not ready", "level up",
    "manage inventory", "make room", "cash alert", "too many", "cannot complete",
    "cannot execute", "cannot handle", "no bottle", "received experienced",
)


def _is_notice_err(txt):
    tl = txt.lower()
    return any(p in tl for p in _NOTICE_ERR_PHRASES)


def _attach_notice_codes(q, s):
    """Attach exact client-verified MessageIndex codes (sent via S->C 0x50f0006, handler 0x76bc10)
    for per-objective progress ('<COUNTn>/N ...') and completion ('[message]Congratulations...')."""
    dlg_txt = {}
    for midx, entry in q.dialog.items():
        if not (20 <= midx < 1000) or midx == 99:
            continue
        sc = entry[0] if isinstance(entry, (tuple, list)) and entry else midx
        t = " ".join((s.get(sc, "") or "").strip().split())
        if t:
            dlg_txt[midx] = t

    used = set()
    for obj in q.objectives:
        tag = "<COUNT%d>" % obj.slot
        cands = [(m, t) for m, t in sorted(dlg_txt.items()) if tag in t and not _is_notice_err(t)]
        if len(cands) > 1:
            nm = (obj.name.lower().split()[-1].rstrip("s") if obj.name else "")
            hit = [c for c in cands if nm and nm in c[1].lower()]
            cands = hit if hit else sorted(cands, key=lambda c: (0 if c[0] >= 200 else 1, c[0]))
        elif not cands and obj.slot > 1 and obj.name:
            nm = obj.name.lower().split()[-1].rstrip("s")
            cands = [(m, t) for m, t in sorted(dlg_txt.items())
                     if "<COUNT" in t and m not in used and nm and nm in t.lower() and not _is_notice_err(t)]
        if cands:
            pm = cands[0][0]
            obj.progress_code = pm
            used.add(pm)
            if (pm + 1) in dlg_txt and "<COUNT" not in dlg_txt[pm + 1] and not _is_notice_err(dlg_txt[pm + 1]):
                obj.done_code = pm + 1
                used.add(pm + 1)

    if len(q.objectives) == 1 and q.objectives[0].done_code is None:
        rem = [(m, t) for m, t in sorted(dlg_txt.items())
               if m not in used and "<COUNT" not in t and not _is_notice_err(t)]
        if rem:
            rem.sort(key=lambda c: (0 if c[0] == 201 else (1 if c[0] == 102 else 2), c[0]))
            q.objectives[0].done_code = rem[0][0]
            used.add(rem[0][0])

    if len(q.objectives) > 1:
        rem = [(m, t) for m, t in sorted(dlg_txt.items())
               if m not in used and "<COUNT" not in t and not _is_notice_err(t)]
        if rem:
            q.complete_code = rem[-1][0]


QUESTS_JSON = os.path.join(os.path.dirname(__file__), "..", "data", "quests.json")


def load_from_json(path=QUESTS_JSON):
    """Load unified, server-authoritative quest definitions from server/data/quests.json."""
    import json
    raw = json.load(open(path, encoding="utf-8"))
    quests = {}
    for k, v in raw.get("quests", {}).items():
        qid = int(v.get("id", k))
        q = Quest(qid)
        q.parent = int(v.get("parent", qid))
        q.title = v.get("title", f"Quest {qid}")
        q.level = int(v.get("level", 1))
        q.cls = frozenset(int(c) for c in v["classes"]) if v.get("classes") is not None else None
        q.is_info = bool(v.get("is_info", False))
        q.daily = bool(v.get("daily", False))
        q.commission = v.get("commission")
        q.prev = int(v["prev"]) if v.get("prev") is not None else None
        q.next = int(v["next"]) if v.get("next") is not None else None
        q.extra_prereq = int(v["extra_prereq"]) if v.get("extra_prereq") is not None else None
        q.class_prereq = {int(ck): int(cv) for ck, cv in (v.get("class_prereq") or {}).items()}
        q.givers = [int(n) for n in (v.get("givers") or [])]
        q.offer_npcs = {int(n) for n in (v.get("offer_npcs") or [])}
        q.turnin_npcs = {int(n) for n in (v.get("turnin_npcs") or [])}
        q.decline_turnin = frozenset(int(m) for m in (v.get("decline_turnin") or []))
        q.complete_code = int(v["complete_code"]) if v.get("complete_code") is not None else None
        for od in v.get("objectives") or []:
            obj = Objective(
                int(od["slot"]),
                int(od["count"]),
                od.get("kind", "kill"),
                od.get("name", ""),
                {int(m) for m in (od.get("mobs") or [])},
                int(od.get("item_id", 0)),
                int(od.get("dil", 0)),
            )
            obj.progress_code = int(od["progress_code"]) if od.get("progress_code") is not None else None
            obj.done_code = int(od["done_code"]) if od.get("done_code") is not None else None
            obj.chance = float(od.get("chance", 1.0))
            q.objectives.append(obj)
        kill_objs = [o for o in q.objectives if o.kind == "kill"]
        if kill_objs:
            q.kill_count = kill_objs[0].count
            q.kill_name = kill_objs[0].name
            q.mobs = set().union(*(o.mobs for o in kill_objs))
        rew = v.get("rewards") or {}
        q.reward_exp = int(rew["exp"]) if rew.get("exp") is not None else None
        q.reward_dil = int(rew["dil"]) if rew.get("dil") is not None else None
        q.reward_dcoin = int(rew.get("dcoin", 25)) if rew.get("dcoin") is not None else 25
        for i in rew.get("items") or []:                         # item id, or [item id, how many]
            i, n = i if isinstance(i, list) else (i, 1)
            q.reward_items.append(int(i))
            if int(n) > 1:
                q.reward_counts[int(i)] = int(n)
        q.reward_points = int(rew.get("points", 0))
        q.reward_sockets = {int(i): int(n) for i, n in (rew.get("sockets") or {}).items()}
        q.random_rewards = [[float(w), int(i), int(n)] for w, i, n in rew.get("random") or []]
        q.class_rewards = {int(ck): [int(i) for i in cv] for ck, cv in (rew.get("class_items") or {}).items()}
        q.choice_rewards = {int(ck): [int(i) for i in cv] for ck, cv in (rew.get("choice_items") or {}).items()}
        q.choose = {ck if ck == "*" else int(ck): (int(ask), {int(m): (int(i), int(n)) for m, i, n in menus})
                    for ck, (ask, menus) in (rew.get("choose") or {}).items()}
        q.dialog = {int(dk): (int(dv[0]), [int(m) for m in dv[1]]) for dk, dv in (v.get("dialog") or {}).items()}
        quests[qid] = q
    _attach_string_meta(quests, _strings())
    return quests


def load_from_csv():
    from .gamedata import data
    d = data()
    strings = _strings()
    quests = {}
    with open(os.path.join(SHARE, "quest", "questfilelist.csv"), newline="", encoding="latin-1") as f:
        for r in csv.reader(f):
            if len(r) >= 2 and r[0].strip().isdigit():
                p = os.path.join(SHARE, "quest", r[1].strip().lower())
                if not os.path.exists(p):
                    continue
                q = quests[int(r[0])] = Quest(int(r[0]))
                q.dialog = _dialog(p)
    with open(os.path.join(SHARE, "quest", "questtable.csv"), newline="", encoding="latin-1") as f:
        for r in csv.reader(f):
            if len(r) >= 2 and r[0].strip().isdigit() and int(r[0]) in quests:
                quests[int(r[0])].parent = int(r[1] or r[0])
    d.npc_jobs(0)
    for npc, v in d._npc_jobs.items():
        for jt, ji in v["jobs"]:
            if jt == 1 and ji in quests:
                quests[ji].givers.append(npc)
    items_by_name = {}
    items_by_cls_name = {}
    _CLS_TAG = {"ak": 0, "sh": 1, "im": 2, "vs": 3, "sg": 4, "bw": 5}
    from . import items as I
    for i, it in I.table().items.items():
        nm = (it.get("name") or "").strip()
        if not nm:
            continue
        low = nm.lower()
        items_by_name.setdefault(low, i)
        # Weapons & armors in item*.csv carry class tags like "(AK) Evil Blade" or "(IM) Vice Tooth"
        m_tag = re.match(r"^\((ak|sh|im|vs|sg|bw)\)\s+(.+)$", low)
        if m_tag:
            ctag, bare = _CLS_TAG[m_tag.group(1)], m_tag.group(2).strip()
            items_by_cls_name.setdefault((ctag, bare), i)
            items_by_name.setdefault(bare, i)
    for q in quests.values():
        s = strings.get(q.idx, {})
        q.title = plain(s.get(11, "")) or "[Lv.1] Quest %d" % q.idx
        # Info / guide / advice / gate dialogs lack a CLAIM (20001) turn-in or have no QuestBookCode (12)
        q.is_info = (
            (CLAIM not in q.dialog and TURNIN not in q.dialog)
            or (q.parent in _UNLINK_PARENTS)
            or (12 not in s)
        )
        own = re.match(r"\[Lv\.(\d+)\]", q.title)          # "[Lv.32] Cry of the Echidna"
        for c in (11,) if own else (150, 100, 1000):
            m = own or re.search(r"Level\s*(\d+)", plain(s.get(c, "")), re.I)
            if m:
                q.level = int(m.group(1))
                break
        else:
            m = re.search(r"\[Lv\.?\s*(\d+)\]", plain(strings.get(q.parent, {}).get(1, "")), re.I)
            if m:
                q.level = int(m.group(1))
            else:
                m = re.search(r"\[Lv\.?\s*(\d+)\]", plain(s.get(12, "")), re.I)
                if m:
                    q.level = int(m.group(1))
        # Parse objectives: explicit overrides first, otherwise extract ALL <COUNT1..3> from raw s[12] & s[200]
        if q.idx in _EXPLICIT_OBJECTIVES:
            for slot, cnt, kind, name, mobs, iid, dil in _EXPLICIT_OBJECTIVES[q.idx]:
                q.objectives.append(Objective(slot, cnt, kind, name, mobs, iid, dil))
        else:
            found = {}
            for src_txt in (s.get(12, ""), s.get(200, "")):
                if not src_txt:
                    continue
                cleaned = _NON_COUNT_TAG.sub("", src_txt)
                for m in _COUNT_RE.finditer(cleaned):
                    slot = int(m.group(1))
                    cnt = int(m.group(2))
                    name = m.group(3).strip(" .,:;!")
                    if slot not in found or (not found[slot][1] and name):
                        found[slot] = (cnt, name)
            for slot in sorted(found):
                cnt, name = found[slot]
                mobs = _match_mobs_for_target(name, d.monsters)
                q.objectives.append(Objective(slot, cnt, "kill", name, mobs))
        # Map native 0x50f0006 progress / completion notice MessageIndex codes from q.dialog + stringtable
        if q.objectives:
            _attach_notice_codes(q, s)
        # Backwards-compatible convenience fields from primary kill objective
        kill_objs = [o for o in q.objectives if o.kind == "kill"]
        if kill_objs:
            q.kill_count = kill_objs[0].count
            q.kill_name = kill_objs[0].name
            q.mobs = set().union(*(o.mobs for o in kill_objs))
        det = s.get(12, "")
        q.decline_turnin = _DECLINE_TURNIN.get(q.idx, frozenset())
        req_item_ids = {o.item_id for o in q.objectives if o.item_id}
        # Parse turn-in choice rewards from dialog[20000] menus (e.g. 20001..20005 skillbooks / rings / necklaces)
        if TURNIN in q.dialog:
            t_menus = q.dialog[TURNIN][1]
            multi = len([m for m in t_menus if m not in q.decline_turnin]) > 1
            for m_id in t_menus:
                if m_id in q.decline_turnin:
                    continue
                sc = q.dialog.get(m_id, (m_id,))[0]
                mtxt = plain(s.get(sc, "")).replace("\n", " ").strip()
                if not mtxt:
                    continue
                # Strip stat notes in parentheses like "Pristine Gold Ring (Physical attack power increased)"
                cand = re.sub(r"\([^)]*\)", "", mtxt).strip(" .,!?")
                it = items_by_name.get(cand.lower())
                if not it and multi:
                    # Only scan conversational text ("I'll take the Bone Gold Ring.") on true multi-choice turn-ins
                    low = cand.lower()
                    best = None
                    for nm, iid in items_by_name.items():
                        if iid in req_item_ids:
                            continue
                        if len(nm) >= 5 and nm in low:
                            if best is None or len(nm) > len(best[0]):
                                best = (nm, iid)
                    if best:
                        it = best[1]
                if it and it not in req_item_ids:
                    q.choice_rewards[m_id] = [it]
        # Parse class-specific & fixed rewards from Reward/Rewards section in code 12
        plain_det = plain(det)
        rew_m = re.search(r"(?m)^\s*Rewards?\s*:?\s*$(.*)", plain_det, re.S)
        if rew_m:
            rew_txt = rew_m.group(1)
            # Stop before Details if Rewards appeared before Details
            rew_txt = re.split(r"(?m)^\s*Details\s*$", rew_txt, maxsplit=1)[0]
            in_select_block = False
            for raw_line in rew_txt.splitlines():
                ln = raw_line.strip()
                if not ln:
                    continue
                low = ln.lower()
                if "select one" in low:
                    in_select_block = True
                    continue
                # Class-prefixed reward line: "Azure Knight: Evil Blade" (or "Bagi Warrior: Bagi Warrior: Leo Armor")
                matched_cls = None
                for pref, cid in _CLASS_PREFIXES:
                    if low.startswith(pref):
                        rest = ln[len(pref):].lstrip(" :-")
                        if rest.lower().startswith(pref):
                            rest = rest[len(pref):].lstrip(" :-")
                        matched_cls = (cid, rest)
                        break
                if matched_cls is not None:
                    cid, rest = matched_cls
                    if "select one" in rest.lower():
                        in_select_block = True
                        continue
                    key = rest.strip(" .,").lower()
                    it = items_by_cls_name.get((cid, key)) or items_by_name.get(key)
                    if it and it not in req_item_ids:
                        q.class_rewards.setdefault(cid, []).append(it)
                    continue
                if in_select_block or q.choice_rewards:
                    continue
                # Comma-separated fixed items like "Fishing Mastery, Nibbler Fishing Rod"
                for seg in [ln] + [p.strip() for p in ln.split(",")]:
                    it = items_by_name.get(seg.strip(" .,").lower())
                    if it and it not in req_item_ids and it not in q.reward_items:
                        q.reward_items.append(it)
        if q.idx in _EXTRA_PREREQ:
            q.extra_prereq = _EXTRA_PREREQ[q.idx]
        if q.idx in _CLASS_PREREQ:
            q.class_prereq = dict(_CLASS_PREREQ[q.idx])
    # Sub-quests of one main quest run in index order: each needs the one before it
    chains = defaultdict(list)
    for q in quests.values():
        if q.parent not in _UNLINK_PARENTS:
            chains[q.parent].append(q.idx)
    for kids in chains.values():
        kids.sort()
        for a, b in zip(kids, kids[1:]):
            quests[b].prev, quests[a].next = a, b
    _apply_class_and_roles(quests)
    _attach_string_meta(quests, strings)
    return quests


def load():
    if os.path.exists(QUESTS_JSON):
        q = load_from_json(QUESTS_JSON)
        log.info("loaded %d quests from unified %s", len(q), QUESTS_JSON)
        return q
    return load_from_csv()


_cache = None


def reload_quests():
    global _cache
    _cache = None
    return quests()


def quests():
    global _cache
    if _cache is None:
        _cache = load()
        log.info("loaded %d quests (%d offered by NPCs)", len(_cache), sum(1 for q in _cache.values() if q.givers))
        mute = sorted(q.idx for q in _cache.values() if q.givers and not q.valid_codes)
        if mute: log.error("%d quests offered by NPCs have no texts at all: %s", len(mute), mute[:40])
    return _cache
