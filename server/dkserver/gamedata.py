"""Static game data from data/share: monsters, per-map spawns and NPCs, exp table, map list."""
from collections import defaultdict
import time, csv, os, glob, logging, threading

log = logging.getLogger("data")
from .paths import SHARE


def _f(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


def _path(rel):
    """maplist.csv holds paths like ..\\Share\\Map\\01_North_Ares\\MON_x.csv (case differs from disk on purpose:
    Windows is case-insensitive, but resolve it explicitly so this also works elsewhere)."""
    if not rel:
        return None
    parts = rel.replace("\\", "/").split("/")
    p = os.path.dirname(SHARE.rstrip("/\\"))
    for part in parts[1:]:
        if not os.path.isdir(p):
            return None
        m = [e for e in os.listdir(p) if e.lower() == part.lower()]
        if not m:
            return None
        p = os.path.join(p, m[0])
    return p


_formula = [0.0, None, {}]           # looked at last, its (time, size), what it says


def read_formula(path=None):
    """The rules of formula.ini.  Many blows and every kill ask for one: the file is looked at again every 2 seconds at most."""
    if path: return _read_formula(path)
    now = time.monotonic()
    if now >= _formula[0] + 2 or not _formula[2]:
        p = os.path.join(SHARE, "formula.ini"); _formula[0] = now
        try: st = os.stat(p); sig = (p, st.st_mtime_ns, st.st_size)
        except OSError: sig = (p,)
        if sig != _formula[1]: _formula[1:] = [sig, _read_formula(p)]
    return _formula[2]


def _read_formula(path):
    """share/formula.ini ("key<tabs>,value" per line, the client reads it too: FUN_00628130) -> {key: str}."""
    out = {}
    try:
        with open(path, encoding="latin-1") as f:
            for line in f:
                if "," in line:
                    k, v = line.split(",", 1)
                    if k.strip():
                        out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def max_level():
    """formula.ini wMaxLevel: the client stops levelling from EXP here (FUN_0061b5f0)."""
    return _i(read_formula().get("wMaxLevel"), 170) or 170


AURA_RC = 1100342            # A11: a status on every player around the monster
TARGET_STATUS_RC = 1100341   # A11: a status on the one it hits; ResultValue 1 chance %, 2 status, 3 ms


def monster_row(idx, r):
    """What the server needs of a monster.csv row."""
    m = dict(
        idx=idx, name=r["Name"], level=_i(r["Level"]), hp=max(1, _i(r["MaxHP"])),
        hp_regen=_i(r["HPRecovery"]), def_min=_i(r["Defence_Min"]), def_max=_i(r["Defence_Max"]),
        walk=_f(r["WalkSpeed"], 1.0), run=_f(r["RunSpeed"], 3.0), width=_f(r.get("Width"), 0.0), exp=_i(r["Exp"]),
        money_min=_i(r["Money_Min"]), money_max=_i(r["Money_Max"]), money_rate=_i(r["Money_Rate"]),
        ai=_i(r["AIKey"]), atk_min=_i(r["AttackDamage_Min_Melee"]), atk_max=_i(r["AttackDamage_Max_Melee"]),
        res_light=_i(r.get("LightResist")), res_fire=_i(r.get("FireResist")), res_ice=_i(r.get("IceResist")),
        res_poison=_i(r.get("PoisonResist")), res_curse=_i(r.get("CurseResist")),
        res_phys=_i(r.get("PhysicalResist")), block=_i(r.get("BlockRate")), guard=_i(r.get("GuardRate")), guard_eff=_i(r.get("GuardEfficiency")),
        stagger=_i(r.get("DefeatDamage_Min")), material=_i(r.get("Material"), 20),
        atk_range=max(1, _i(r["CellRange_Melee"], 2)), atk_delay=max(800, _i(r["AttackDelay_Melee"], 2000)))
    # every attack kind; its index is also the ATTACK action index in the monster's .act file
    kinds = []
    for k, sfx in enumerate(("Melee", "Power_Melee", "Special_Melee", "Range", "Power_Range",
                             "Special__Range", "Heal")):
        hi = _i(r.get("AttackDamage_Max_" + sfx))
        if hi <= 0:
            continue
        kinds.append(dict(kind=k, ranged=3 <= k <= 5, heal=k == 6,
                          min=_i(r.get("AttackDamage_Min_" + sfx)), max=hi,
                          abs=(_i(r.get("AbsoluteDamage_Min_" + sfx)), _i(r.get("AbsoluteDamage_Max_" + sfx))),      # nothing stops this part
                          cells=max(1, _i(r.get("CellRange_" + sfx), 2)),
                          delay=max(800, _i(r.get("AttackDelay_" + sfx), 2000)),
                          rc=_i(r.get("ResultCode_" + sfx)),
                          args=[_i(r.get("ResultValue_%s_%d" % (sfx, j))) for j in range(1, 8)]))
    m["kinds"] = kinds
    # A11's "status around itself" objects (ResultCode 1100342, Rank 5 there: the A Traps of Dravis Underpass, Mana Mons,
    # Ardeca's reshield): ResultValue 1 radius (1/128 tile), 2 chance %, 3 status.csv index, 4 ms, every AttackDelay.
    # They never fight: no target, no swing, no damage (they used to hit for 0-1 and replay their effect on the player).
    if _i(r.get("ResultCode_Melee")) == AURA_RC:
        a = [_i(r.get("ResultValue_Melee_%d" % j)) for j in range(1, 5)]
        m["aura"] = dict(radius=max(1.0, a[0] / 128.0), chance=a[1] or 100, status=a[2], ms=a[3] or 3000,
                         delay=max(800, _i(r.get("AttackDelay_Melee"), 2000)) / 1000.0)
    m["max_sets"] = _i(r.get("MaxItemSet"), 1)
    m["drops"] = [(_i(r.get("ItemSetIndex_%d" % k)), _i(r.get("ItemSetDropRatio_%d" % k)))
                                   for k in range(1, 16) if _i(r.get("ItemSetIndex_%d" % k)) > 0
                                   and _i(r.get("ItemSetDropRatio_%d" % k)) > 0]
    return m


class GameData:
    def __init__(self):
        self.monsters = {}
        with open(os.path.join(SHARE, "creature", "monster.csv"), newline="", encoding="latin-1") as f:
            for r in csv.DictReader(f):
                idx = _i(r.get("Index"), -1)
                if idx < 0:
                    continue
                self.monsters[idx] = monster_row(idx, r)
        # creature/sentry.csv: the guards of Genoa Castle (siege.py), one column each
        self.sentries = {}
        p_g = os.path.join(SHARE, "creature", "sentry.csv")
        if os.path.exists(p_g):
            with open(p_g, newline="", encoding="latin-1") as f:
                rows = [r for r in csv.reader(f) if r]
            for k, i in enumerate(rows[0]):
                if i.isdigit():
                    g = defaultdict(str, {r[0]: r[k] for r in rows if k < len(r)})
                    self.sentries[int(i)] = dict(monster_row(int(i), g), explore=0, sight=14, pursuit=14, stand_ms=2000, move_ms=2000, call=4, aggressive=True)
        # ai/info.csv (keyed by monster index): wander radius, sight, pursuit range, idle timings (ms)
        # ai/patterninfo.csv: AIKey 1 Positive_Attack (aggressive), 2 Negative_Attack (fights back), 3 Range_Attack,
        # 4 NegativeCall_Attack (fights back + calls nearby allies)
        ai = {}
        p_ai = os.path.join(SHARE, "ai", "info.csv")
        if os.path.exists(p_ai):
            with open(p_ai, newline="", encoding="latin-1") as f:
                for r in csv.DictReader(f):
                    k = _i(r.get("DwInfoIndex"), -1)
                    if k >= 0:
                        ai[k] = dict(explore=_f(r.get("DwExploreRange"), 4), sight=_f(r.get("DwSight"), 8),
                                     pursuit=_f(r.get("DwPersuitRange"), 20), stand_ms=_i(r.get("DwExploreStandDelay"), 2000),
                                     move_ms=_i(r.get("DwExploreMoveDelay"), 2000), call=_f(r.get("dwCallTeamCell"), 4))
        for idx, m in self.monsters.items():
            m.update(ai.get(idx, dict(explore=4, sight=8, pursuit=20, stand_ms=2000, move_ms=2000, call=4)))
            m["aggressive"] = m["ai"] in (1, 3, 5, 6, 8, 9, 20, 21, 22, 23)
            if m["aggressive"] and m.get("sight", 0) <= 0:
                m["sight"] = 8.0
        # exp.csv: level -> exp needed to reach the next level (the client keeps exp per level, carrying the rest)
        self.exp_next = {}
        with open(os.path.join(SHARE, "pc", "exp.csv"), newline="") as f:
            rd = csv.reader(f); next(rd)
            for r in rd:
                if r and r[0].strip().isdigit():
                    self.exp_next[int(r[0])] = _i(r[1])
        # weapons: item/itemweapon.csv (index -> attack ranges and requirements at upgrade level 0)
        self.weapons = {}
        with open(os.path.join(SHARE, "item", "itemweapon.csv"), newline="", encoding="latin-1") as f:
            rd = csv.reader(f); h = next(rd)
            for r in rd:
                d = dict(zip(h, r)); idx = _i(r[0] if r else "", -1)
                if idx < 0:
                    continue
                self.weapons[idx] = dict(name=d.get("Name", ""), reqlv=_i(d.get("ReqLv")), code=_i(d.get("Code")),
                                         range=_i(d.get("Wear : Range")),
                                         melee=(_i(d.get("Level 0 Melee Min Attack")), _i(d.get("Level 0 Melee Max Attack"))), block=_i(d.get("Level 0 Blocking Rate")),
                                         magic=(_i(d.get("Level 0 Magic Min Attack")), _i(d.get("Level 0 Magic Max Attack"))),
                                         req=dict(str=_i(d.get("Level 0 Str Request")), dex=_i(d.get("Level 0 Dex Request")),
                                                  spr=_i(d.get("Level 0 Spr Request"))))
        # armor: item/itemarmor.csv requirements (the client's auto-equip / wear check compares them to the stats)
        self.armors = {}
        with open(os.path.join(SHARE, "item", "itemarmor.csv"), newline="", encoding="latin-1") as f:
            rd = csv.reader(f); h = next(rd)
            for r in rd:
                d = dict(zip(h, r)); idx = _i(r[0] if r else "", -1)
                if idx >= 0:
                    self.armors[idx] = dict(reqlv=_i(d.get("ReqLv")),
                                            req=dict(str=_i(d.get("Level 0 Str Request")), dex=_i(d.get("Level 0 Dex Request")),
                                                     spr=_i(d.get("Level 0 Spr Request"))))
        self.maps = {}
        with open(os.path.join(SHARE, "server", "maplist.csv"), newline="", encoding="latin-1") as f:
            for r in csv.DictReader(f):
                mi = _i(r["MapIndex"], -1)
                if mi >= 0:
                    self.maps[mi] = dict(mon=_path(r["MonsterLocatePath"]), npc=_path(r["NPCLocatePath"]),
                                         ret=(_i(r["RetMapIndex"]), _i(r["RetX"]), _i(r["RetY"])),
                                         # PVP is allowed on IsPvP maps that are not a PeaceZone (towns)
                                         pvp=_i(r.get("IsPvP")) == 1 and _i(r.get("PeaceZone")) == 0,
                                         dungeon=_i(r.get("IS_DUNGEON")), vehicle=_i(r.get("IsVehicle")),
                                         pet=_i(r.get("IsPet")), name=r.get("Name", ""))
        # flags (and newer dungeon maps 30..37 missing from server/maplist.csv) live in share/maplist.csv
        with open(os.path.join(SHARE, "maplist.csv"), newline="", encoding="latin-1") as f:
            for r in csv.DictReader(f):
                mi = _i(r.get("Index"), -1)
                if mi in self.maps:
                    self.maps[mi].update(name=r.get("Name", ""), dungeon=_i(r.get("IS_DUNGEON")),
                                         vehicle=_i(r.get("IsVehicle")), pet=_i(r.get("IsPet")),
                                         pvp=_i(r.get("IsPvP")) == 1 and _i(r.get("PeaceZone")) == 0)
                    # share/maplist.csv has the authoritative dungeon paths (server/maplist.csv points 27/28 at 26_aquarius)
                    if r.get("MonsterLocatePath") and (_i(r.get("IS_DUNGEON")) == 1 or not self.maps[mi].get("mon")):
                        self.maps[mi]["mon"] = _path(r.get("MonsterLocatePath"))
                    if r.get("NPCLocatePath") and (_i(r.get("IS_DUNGEON")) == 1 or not self.maps[mi].get("npc")):
                        self.maps[mi]["npc"] = _path(r.get("NPCLocatePath"))
                elif mi >= 0:
                    self.maps[mi] = dict(mon=_path(r.get("MonsterLocatePath")), npc=_path(r.get("NPCLocatePath")),
                                         ret=(0, 232, 158),
                                         pvp=_i(r.get("IsPvP")) == 1 and _i(r.get("PeaceZone")) == 0,
                                         dungeon=_i(r.get("IS_DUNGEON")), vehicle=_i(r.get("IsVehicle")),
                                         pet=_i(r.get("IsPet")), name=r.get("Name", ""))
        log.info("game data: %d monsters, %d maps, exp table to level %d",
                 len(self.monsters), len(self.maps), max(self.exp_next or [0]))

    def spawns(self, map_id):
        """MON_*.csv rows: monster index, respawn seconds, x, y (tiles)."""
        p = self.maps.get(map_id, {}).get("mon")
        out = []
        if p and os.path.exists(p):
            with open(p, newline="", encoding="latin-1") as f:
                for r in csv.reader(f):
                    if len(r) >= 4 and r[0].strip().isdigit():
                        idx = int(r[0])
                        if idx in self.monsters:
                            out.append((idx, max(5, _i(r[1], 30)), _f(r[2]), _f(r[3])))
        return out

    def portal_location(self, map_id):
        """arrange/portallocation.csv: MapIndex -> (map, x, y) of that town's Return Portal NPC."""
        if not hasattr(self, "_portal_loc"):
            self._portal_loc = {}
            with open(os.path.join(SHARE, "arrange", "portallocation.csv"), newline="", encoding="latin-1") as f:
                for r in csv.reader(f):
                    if r and r[0].isdigit():
                        self._portal_loc[int(r[0])] = (int(r[0]), int(r[1]), int(r[2]))
        return self._portal_loc.get(map_id)

    def portal_towns(self):
        """creature/portal.csv: set of valid town MapIndex values that have a Portal_01 mesh."""
        if not hasattr(self, "_portal_towns"):
            self._portal_towns = set()
            p = os.path.join(SHARE, "creature", "portal.csv")
            if os.path.exists(p):
                with open(p, newline="", encoding="latin-1") as f:
                    for r in csv.reader(f):
                        if r and r[0].strip().isdigit():
                            self._portal_towns.add(int(r[0]))
        return self._portal_towns

    def warps(self):
        """arrange/warp.csv: WarpIndex -> {from_loc, rx, ry, to_loc, siege, dungeon}."""
        if not hasattr(self, "_warps"):
            self._warps = {}
            p = os.path.join(SHARE, "arrange", "warp.csv")
            if os.path.exists(p):
                with open(p, newline="", encoding="latin-1") as f:
                    for r in csv.reader(f):
                        if len(r) >= 7 and r[0].strip().isdigit():
                            self._warps[int(r[0])] = {
                                "from_loc": int(r[1]),
                                "rx": int(r[2]),
                                "ry": int(r[3]),
                                "to_loc": int(r[4]),
                                "siege": int(r[5]),
                                "dungeon": int(r[6]),
                            }
        return self._warps

    def npc_jobs(self, idx):
        """creature/npc.csv: the NPC's menu = JobCount x (JobType, JobIndex). JobType 0 = shop (JobIndex = shop.csv
        column), 1 = quest, 7 = skill master ... (the talk reply 0x5050002 lists indices into this list)."""
        if not hasattr(self, "_npc_jobs"):
            self._npc_jobs = {}
            with open(os.path.join(SHARE, "creature", "npc.csv"), newline="", encoding="latin-1") as f:
                rd = csv.reader(f); h = next(rd)
                for r in rd:
                    d = dict(zip(h, r)); i = _i(r[0] if r else "", -1)
                    if i < 0:
                        continue
                    n = _i(d.get("JobCount"))
                    self._npc_jobs[i] = dict(name=d.get("Name", ""), jobs=[(_i(d.get("JobType%d" % k)), _i(d.get("JobIndex%d" % k)))
                                                                        for k in range(1, n + 1)])
        return self._npc_jobs.get(idx, dict(name="", jobs=[]))

    def shop(self, idx):
        """item/shop.csv + shopset.csv, both transposed (one column per shop / set). A shop has TabCount tabs; tab t
        lists SetCount_t sets (SetIndex_t_k = shopset.csv column) whose entries are ItemIndex/StackCount/PosX/PosY.
        Returns {sell_ratio, max_sell, tabs: [{buy_ratio, items: [{i, stack, x, y}]}]} or None."""
        if not hasattr(self, "_shops"):
            def cols(fn):
                with open(os.path.join(SHARE, "item", fn), newline="", encoding="latin-1") as f:
                    rows = [r for r in csv.reader(f) if r]
                return {_i(v): [(r[0], r[c] if c < len(r) else "") for r in rows] for c, v in enumerate(rows[0]) if c}
            sets = {}
            for sid, col in cols("shopset.csv").items():
                items, cur = [], None
                for k, v in col:
                    if k == "ItemIndex":
                        cur = dict(i=_i(v), stack=0, x=0, y=0); items.append(cur)
                    elif cur and k in ("StackCount", "PosX", "PosY"):
                        cur[{"StackCount": "stack", "PosX": "x", "PosY": "y"}[k]] = _i(v)
                sets[sid] = [it for it in items if it["i"] > 0]
            self._shops = {}
            for sid, col in cols("shop.csv").items():
                d = dict(col)
                tabs = []
                for t in range(1, _i(d.get("TabCount")) + 1):
                    items = []
                    for k in range(1, _i(d.get("SetCount_%d" % t)) + 1):
                        items += sets.get(_i(d.get("SetIndex_%d_%d" % (t, k))), [])
                    tabs.append(dict(buy_ratio=_i(d.get("BuyRatio_%d" % t), 10), items=items))
                self._shops[sid] = dict(sell_ratio=_i(d.get("SellRatio"), 3), max_sell=_i(d.get("MaxSellCost")), tabs=tabs)
        return self._shops.get(idx)

    def exchange(self, idx):
        """item/exchange.csv (transposed, one column per exchange): PriceItemIndex, then TotalCount entries of
        GiveItemIndex/GiveItemCount/TakeItemIndex/PriceCount. Returns {price_item, entries: [...]} or None."""
        if not hasattr(self, "_exch"):
            self._exch = {}
            with open(os.path.join(SHARE, "item", "exchange.csv"), newline="", encoding="latin-1") as f:
                rows = [r for r in csv.reader(f) if r]
            for c, v in enumerate(rows[0]):
                if not c:
                    continue
                d = dict(price_item=0, entries=[]); cur = None
                for r in rows[1:]:
                    k, val = r[0], (r[c] if c < len(r) else "")
                    if k == "PriceItemIndex":
                        d["price_item"] = _i(val)
                    elif k == "GiveItemIndex":
                        cur = dict(give=_i(val), count=1, take=0, price=0); d["entries"].append(cur)
                    elif cur and k == "GiveItemCount":
                        cur["count"] = _i(val)
                    elif cur and k == "TakeItemIndex":
                        cur["take"] = _i(val)
                    elif cur and k == "PriceCount":
                        cur["price"] = _i(val)
                d["entries"] = [e for e in d["entries"] if e["give"]]
                self._exch[_i(v)] = d
        return self._exch.get(idx)

    def teleport(self, fly):
        """arrange/teleport.csv row `fly`: UnitIndex_k -> (LocationIndex, String, Cost, Level)."""
        if not hasattr(self, "_tele"):
            self._tele = {}
            with open(os.path.join(SHARE, "arrange", "teleport.csv"), newline="", encoding="latin-1") as f:
                rd = csv.reader(f); h = next(rd)
                for r in rd:
                    d = dict(zip(h, r)); i = _i(r[0] if r else "", -1)
                    if i < 0:
                        continue
                    units = {}
                    for k in range(1, 10):
                        u = _i(d.get("UnitIndex_%d" % k))
                        if u and _i(d.get("LocationIndex_%d" % k)):
                            units[u] = dict(loc=_i(d.get("LocationIndex_%d" % k)), cost=_i(d.get("Cost_%d" % k)),
                                            level=_i(d.get("Level_%d" % k)))
                    self._tele[i] = units
        return self._tele.get(fly, {})

    def sell_mult(self, sockets, grade):
        """item/itemsellprice.csv: percent by socket count (row) and grade (NORMAL, MAGIC1, MAGIC2, NORBLE, DIVINE,
        LEGEND = option count 0..5)."""
        if not hasattr(self, "_sellp"):
            with open(os.path.join(SHARE, "item", "itemsellprice.csv"), newline="", encoding="latin-1") as f:
                rows = [r for r in csv.reader(f) if r][1:]
            self._sellp = {_i(r[0]): [_i(v, 100) for v in r[1:7]] for r in rows}
        row = self._sellp.get(sockets) or self._sellp.get(0) or [100] * 6
        return row[min(max(grade, 0), 5)]

    def npcs(self, map_id):
        """NPC_*.csv is transposed: first column is the field name, one column per NPC."""
        p = self.maps.get(map_id, {}).get("npc")
        out = []
        if p and os.path.exists(p):
            with open(p, newline="", encoding="latin-1") as f:
                rows = {r[0].strip().lower(): r[1:] for r in csv.reader(f) if r}
            idx = rows.get("npcindex", [])
            self.npc_jobs(0)                             # loads npc.csv
            for i, v in enumerate(idx):
                if not v.strip() or _i(v) not in self._npc_jobs:      # A11 maps place a few NPCs without a table row
                    continue
                g = lambda k: rows.get(k, [""] * len(idx))[i] if i < len(rows.get(k, [])) else ""
                out.append(dict(idx=_i(v), dir=_i(g("direction")), x=_f(g("location_x")), y=_f(g("location_y"))))
        return out


DATA = None


def data():
    global DATA
    if DATA is None:
        DATA = GameData()
    return DATA


_ACTIONS = None
_ACTIONS_LOCK = threading.Lock()
_SND_CATE1 = None


def snd_cate1_ids():
    """Effect IDs present in <cate> 1 of data/property/effect/effectscene.snd.txt (monster attack sounds)."""
    global _SND_CATE1
    if _SND_CATE1 is None:
        import re
        _SND_CATE1 = set()
        data_root = os.path.dirname(SHARE.rstrip("/\\"))
        p = os.path.join(data_root, "property", "effect", "effectscene.snd.txt")
        if os.path.exists(p):
            try:
                t = open(p, encoding="latin-1", errors="replace").read()
                for cm in re.finditer(r"<cate>\s*1\b[^\n]*\n(.*?)</cate>", t, re.S):
                    for em in re.finditer(r"<effect>\s*id\s+(\d+)\b", cm.group(1)):
                        _SND_CATE1.add(int(em.group(1)))
            except OSError:
                pass
    return _SND_CATE1


def _load_actions():
    """The action tables of all monsters: 3 s of reading (14 s from a cold disk).  run_server.py starts it with the server; before that the
    first blow of the first monster after a start did it, and the whole world stood still for that long."""
    global _ACTIONS
    if _ACTIONS is None:
        with _ACTIONS_LOCK:
            if _ACTIONS is None: _ACTIONS = _read_actions()
    return _ACTIONS


def _read_actions():
    found = {}
    data_root = os.path.dirname(SHARE.rstrip("/\\"))
    anim_root = os.path.join(data_root, "anim")
    act_root = os.path.join(SHARE, "action")

    def _parse_act(path):
        rows = {}
        with open(path, encoding="cp949", errors="replace") as fh:
            for r in csv.reader(fh):
                if len(r) > 6 and r[0].strip() == "0" and r[2].strip().isdigit():
                    act = r[1].strip().upper()
                    mot = int(r[2])
                    sec = _f(r[6], 0.0)
                    anim = r[3].strip().replace("/", "\\").lstrip("\\")
                    has_anim = bool(anim) and os.path.exists(os.path.join(anim_root, anim))
                    eff = _i(r[13], 0) if len(r) > 13 else 0
                    rows[(act, mot)] = (sec, has_anim, eff)
        return rows

    # 1. Load in exact client order from data/share/action/list.csv so duplicate .act.<id>.csv files
    #    match the exact action table Dekaron.exe loads (prevents ATTACK motion mismatch / T-poses).
    list_csv = os.path.join(act_root, "list.csv")
    if os.path.exists(list_csv):
        try:
            with open(list_csv, encoding="cp949", errors="replace") as lf:
                for line in lf:
                    rel = line.strip()
                    if not rel or not rel.lower().startswith("monster\\"):
                        continue
                    parts = rel.rsplit(".", 2)
                    if len(parts) < 3 or not parts[-2].isdigit():
                        continue
                    path = os.path.join(act_root, rel.replace("\\", os.sep))
                    if not os.path.exists(path):
                        continue
                    try:
                        found[int(parts[-2])] = _parse_act(path)
                    except (ValueError, OSError):
                        log.warning("bad action table %s", path)
        except OSError:
            pass

    # 2. Fallback for any sentry or unlisted monster action tables
    for path in glob.glob(os.path.join(act_root, "monster", "*.act.*.csv")) + glob.glob(os.path.join(act_root, "sentry", "*.act.*.csv")):
        try:
            i = int(path.rsplit(".", 2)[-2])
            if i not in found:
                found[i] = _parse_act(path)
        except (ValueError, OSError):
            log.warning("bad action table %s", path)
    return found


def warm():
    """Read in the background what would otherwise stop the world when it is first needed."""
    def work():
        _load_actions()
        snd_cate1_ids()
    threading.Thread(target=work, name="warm", daemon=True).start()


def monster_action_s(idx, action, motion=0):
    """Animation length (seconds) of a monster action from data/share/action/monster/<name>.act.<idx>.csv
    (Style,Action,Index,Animation,...,TimeLength). Monsters only have Style 0 there; None if unknown."""
    rows = _load_actions().get(idx, {})
    ent = rows.get((action, motion)) or rows.get((action, 0))
    return (ent[0] or None) if ent else None


def monster_attack_info(idx, want_motion=0):
    """Resolve a monster's ATTACK motion to a valid index whose .anim exists on disk so the client never T-poses.

    Returns (valid_combo, time_length_s, has_snd_effect).
      - Prefers want_motion if present with an existing .anim file.
      - Otherwise maps melee (0..2) to lowest valid ATTACK motion and ranged (3..5) to highest valid ATTACK motion
        (e.g. Lost Soul Magician 121 only has [4, 5, 6]; Lost Soul Hunter 122 only has [4, 5]).
      - has_snd_effect is True if that .act row's Effect column points to a <cate> 1 sound scene in effectscene.snd.txt.
    """
    rows = _load_actions().get(idx, {})
    attacks = {m: info for (a, m), info in rows.items() if a == "ATTACK"}
    if not attacks:
        return (want_motion, None, False)
    valid = {m: info for m, info in attacks.items() if info[1]}
    pool = valid if valid else attacks
    if want_motion in pool:
        chosen = want_motion
    else:
        keys = sorted(pool)
        if want_motion >= 3:
            # Prefer a ranged motion >= 3 if any exist, else cycle across available motions
            ranged = [k for k in keys if k >= 3]
            chosen = ranged[want_motion % len(ranged)] if ranged else keys[want_motion % len(keys)]
        else:
            chosen = keys[want_motion % len(keys)]
    sec, _, eff = pool[chosen]
    has_snd = bool(eff) and (eff in snd_cate1_ids())
    return (chosen, sec if sec > 0 else None, has_snd)
