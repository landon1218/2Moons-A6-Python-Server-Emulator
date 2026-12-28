"""Skill data from data/share/skill/<x>_<tab>_<n>_<name>.csv (one file per skill, CP949, sectioned CSV).

Sections used:
  header rows     Index, Name, MaxLevel, PCClassFlag (SWD/ARC/SOR/SUM/SEG/WAR), TypeFlag, Distance
  ComboIndex ...  ResultCode, Arg1..Arg7 per combo step (Arg3 looks like the damage bonus in %)
  LevelIndex ...  per skill level: SPCostLevelUp, PCLevel, CoolTick (ms), StartComboIndex, ResourceMP

Skill keys on the wire pack index and level into one u16: (index << 4) | (level & 0xf)  (see 0x492660 / 0x763842).
"""
import csv, glob, logging, os, re

log = logging.getLogger("skills")
from .paths import SHARE as _SHARE, ci
DIR = os.path.join(_SHARE, "skill")
CLASS_FLAG = {"SWD": 0, "ARC": 1, "SOR": 2, "SUM": 3, "SEG": 4, "WAR": 5,
              # A11 classes (tools/port_class.py; client side: re/patches/new_classes.py SKILL_FLAG)
              "ALO": 6, "DRG": 7, "BWZ": 9, "CON": 10, "RIP": 11, "HWA": 12}


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


# StyleCode names of the skill files -> the weapon style number (world.weapon_style; client parser 0x47fcb0, 25.. re/patches/new_classes.py)
STYLES = {n: i for i, n in enumerate((
    "FREE", "BAREHANDS", "SHORTSWORD", "SWORD", "LONGSWORD", "SPEAR", "POLEARM", "BOW", "CROSS_BOW", "STAFF", "DUAL", "WAND", "MACE", "AX",
    "SHIELD", "SHIELD_SHORTSWORD", "SHIELD_SWORD", "SHIELD_MACE", "SHIELD_AX", "GREAT_MACE", "GREAT_AX", "TWIN_SWORD", "BLOODWHIP",
    "FISHING_ROD", "GAUNTLET", "ALOKEN_SPEAR", "GUARDARM", "GUARDARM_SPEAR", "GUARDARM_SHORTSWORD", "DUALBLADE", "SCYTHE", "ORB",
    "GREAT_FALCHION", "KATAR", "SEALFORCE"))}


class Skill:
    __slots__ = ("idx", "name", "en_name", "file", "cls", "max_level", "kind", "distance", "levels", "combos", "rows",
                 "target", "avail", "styles", "ticks")

    def fits(self, style):
        """May it be cast with this weapon style in the hands (world.weapon_style)?"""
        return not self.styles or 0 in self.styles or style in self.styles

    def on_self(self):
        """Only ever cast on oneself: none of the Target bits for somebody else (2 friend, 4 enemy, 8 anybody, 1 anything near, 32 the fallen)."""
        t = 0
        for v in str(self.target or "").split(): t |= _i(v)
        return t == 16

    @property
    def passive(self):
        """MASTERY / PASSIVE skills only add stat options; they are never cast and never go on the quick bar."""
        return self.kind in ("MASTERY", "PASSIVE")

    def combo_index(self, level, step):
        """Row of the combo table a step of this level uses: StartComboIndex + (step - 1), at most EndComboIndex"""
        lv = self.levels[level]; i = lv["combo"] + max(0, step - 1)
        return min(i, lv["end"]) if lv.get("end") else i

    def step_of(self, level, combo):
        """The step (1, 2 ..) a 0x6040000 means.  The client sends the ComboIndex itself, the row of the combo table: Whirlwind lv2 is
        11, 12, 13, 14.  Only at level 1 is that the same as the step.  A number outside of the level's rows counts as a step."""
        lv = self.levels.get(level)
        if lv and lv["combo"] <= combo <= (lv.get("end") or lv["combo"]):
            return combo - lv["combo"] + 1
        return max(1, combo)

    def row(self, level, step):
        """The combo-table row a cast uses: StartComboIndex + (combo step - 1), clamped to EndComboIndex.
        Returns (ResultCode, [Arg1..Arg7], (ResultEffectID, ResultSceneID, ResultEffectTime)) or None."""
        lv = self.levels.get(level)
        if not lv:
            return None
        r = self.rows.get(self.combo_index(level, step))
        # steps without a result (Energy Jab's wind-up step 1, its follow-through step 3) do nothing
        return r if r and r[0] else None

    def bonus(self, level):
        """Damage multiplier for a skill hit at this skill level."""
        lv = self.levels.get(level) or self.levels.get(min(self.levels or [1]))
        args = self.combos.get(lv["combo"] if lv else 1, [])
        # Arg3 is the % bonus on melee skills (20 = Power Strike lv1); Arg4 on some ranged ones; Arg1 is an id
        pct = args[2] if len(args) > 2 and 0 < args[2] <= 300 else \
            (args[3] if len(args) > 3 and 0 < args[3] <= 300 else 20)
        return 1.0 + pct / 100.0 + 0.1 * (level - 1)


def _load(path):
    rows = list(csv.reader(open(path, encoding="cp949", errors="replace")))
    head = {r[0]: r[1:] for r in rows[:30] if r}
    if "Index" not in head:
        return None
    s = Skill()
    s.idx = _i(head["Index"][0], -1)
    s.name = head.get("Name", [""])[0]
    s.file = os.path.basename(path)
    s.cls = CLASS_FLAG.get(head.get("PCClassFlag", [""])[0].strip().upper(), -1)
    s.max_level = _i(head.get("MaxLevel", ["1"])[0], 1)
    s.kind = head.get("TypeFlag", [""])[0]
    s.distance = _i(head.get("Distance", ["3"])[0], 3)
    s.target = head.get("Target", [""])[0].strip()
    s.avail = _i(head.get("AvailFlag", ["1"])[0], 1)
    s.levels, s.combos, s.rows, s.styles, s.ticks = {}, {}, {}, set(), {}
    last = None
    sec = None
    for r in rows:
        if not r:
            continue
        if not r[0]:
            # extra option rows of a multi-option level: ",,,,OptionIndex,OptionCode,OptionValue"
            if sec == "LevelIndex" and last and len(r) > 6 and r[5] not in ("", "-", "NONE"):
                last["opts"].append((r[5].strip(), _i(r[6])))
            continue
        if r[0] in ("ComboIndex", "LevelIndex"):
            sec = r[0]; continue
        if not r[0].isdigit():
            if r[0] not in ("-",):
                sec = None if r[0] not in ("Combo",) else sec
            continue
        if sec == "ComboIndex" and len(r) > 15:
            if int(r[0]) not in s.rows:      # the first ComboIndex table is the combo table; a later one is styles
                s.combos[int(r[0])] = [_i(a) for a in r[9:16]]
                s.ticks[int(r[0])] = _i(r[4])    # ms this step plays
                if len(r) > 20 and r[20].strip() in STYLES: s.styles.add(STYLES[r[20].strip()])
                s.rows[int(r[0])] = (_i(r[8]), [_i(a) for a in r[9:16]],
                                     tuple(_i(r[k]) if len(r) > k else 0 for k in (16, 17, 18)))
        elif sec == "LevelIndex" and len(r) > 16 and int(r[0]) > 0:
            last = s.levels[int(r[0])] = dict(
                                       sp=_i(r[1]), pclv=_i(r[2]), cool=_i(r[12]), combo=_i(r[13], 1),
                                       end=_i(r[14]), mp=_i(r[16]), hp=_i(r[15]),
                                       opts=[(r[5].strip(), _i(r[6]))] if r[5] not in ("", "-", "NONE") else [],
                                       req=[(_i(r[9]), _i(r[10]))] if _i(r[7]) > 0 and _i(r[9]) > 0 else [])
    return s


class SkillData:
    def __init__(self):
        self.by_idx = {}
        self._tree = None
        for p in glob.glob(os.path.join(DIR, "*.csv")):
            if not re.match(r"[a-z]\d?_", os.path.basename(p).lower()):     # k_.. and the A11 classes' k2_..
                continue
            try:
                s = _load(p)
            except Exception:
                log.exception("skill file %s", p)
                continue
            if s and s.idx > 0:
                old = self.by_idx.get(s.idx)
                # two files with one Index (A11 ships old copies, e.g. l_2_1_ and l_3_1_spellmastery): keep the
                # one the skill window lists
                if old and old.file.lower() in self.tree_files() and s.file.lower() not in self.tree_files():
                    continue
                self.by_idx[s.idx] = s
        # English names (data/share/string/skillname.csv: index,name), used in server messages
        names = os.path.join(DIR, "..", "string", "skillname.csv")
        if os.path.exists(names):
            for r in csv.reader(open(names, encoding="cp949", errors="replace")):
                if len(r) >= 2 and r[0].isdigit() and int(r[0]) in self.by_idx:
                    self.by_idx[int(r[0])].en_name = r[1].strip()
        log.info("skills: %d loaded", len(self.by_idx))
        self._tree = None

    def tree_files(self):
        """Lower-case file names of the skills listed in SkillTable.csv (the client's skill-window tree)."""
        if self._tree is None:
            self._tree = set()
            p = ci(os.path.join(DIR, "SkillTable.csv"))
            if os.path.exists(p):
                for r in csv.reader(open(p, encoding="cp949", errors="replace")):
                    self._tree.update(c.strip().lower() for c in r if c.strip().lower().endswith(".csv"))
        return self._tree


SKILLS = None


def skills():
    global SKILLS
    if SKILLS is None:
        SKILLS = SkillData()
    return SKILLS


def percent(code, v):
    """A11 counts resistances in points, 35 = 1 % (its tooltips: -175 = "5%", -250 = "7%"), A6 in percent."""
    return round(v / 35.0) if code.startswith("RESIST_") and abs(v) >= 100 else v


class StatusData:
    """data/share/skill/status.csv: Index, Description, IconIndex, OptionCount, Option0..2 code/value, SendToOthers.
    A status is what a buff/debuff puts on an actor; its options are the stat changes while it lasts."""
    def __init__(self):
        self.by_idx = {}
        p = os.path.join(DIR, "status.csv")
        for r in csv.reader(open(p, encoding="cp949", errors="replace")):
            if not r or not r[0].isdigit():
                continue
            opts = [(r[k].strip(), percent(r[k].strip(), _i(r[k + 1]))) for k in (4, 6, 8) if len(r) > k + 1 and r[k].strip() not in ("", "NONE")]
            self.by_idx[int(r[0])] = dict(icon=_i(r[2]), opts=opts, others=_i(r[10]) if len(r) > 10 else 0)
        # statuses ported from A11 (tools/port_class.py merge_statuses): the client row holds at most three codes
        # the A6 exe knows; the full option list (stuns, damage-taken cuts, ...) is in server/data/a11_status.json
        side = os.path.join(os.path.dirname(__file__), "..", "data", "a11_status.json")
        if os.path.exists(side):
            import json
            for sid, d in json.load(open(side, encoding="utf-8")).items():
                st = self.by_idx.get(int(sid))
                if st is not None and d.get("client"):           # shows the client what did not fit in the main status
                    st["opts"] = []
                elif st is not None:
                    have = {c for c, v in st["opts"]}
                    st["opts"] = st["opts"] + [(c, percent(c, v)) for c, v in d["opts"] if c not in have]


_status = None


def statuses():
    global _status
    if _status is None:
        _status = StatusData()
    return _status
