"""Fishing (client: GameHandler@Fishing 0x6f9xxx, Article@Fish 0x6135xx/0x6350xx, net family 0x521xxxx).

Flow (verified against the client code, see PROGRESS.md "Fishing"):
  C->S 0x5210000  cast: +0 u16 x*128, +2 u16 y*128, +4 u16 (height), +6 u16   (0x785100, after the client's own
                  checks: rod in suit 4/5, Fishing Mastery learned, fishing cell, distance, idle state)
  S->C 0x5210001  cast result (0x785540): +0 u32 start tick (client clock), +4 u16 cell attribute, +6 u8 result
                  1 = casting; else error -> stringtable_fishing 130/x via 0x784fc0:
                  2 no skill (8), 3/7 skill too low (6), 4 no rod (3), 5 too far (5), 6 not a fishing area (4),
                  8 busy (9), 9 already fishing (10), 10 mounted (16), 11 no cell (12)
  C->S 0x5210003  (empty) once a second while casting (0x795660)
  S->C 0x5210004  nothing bit -> "The fish are laughing at you" (130/7), casting ends (0x795700)
  S->C 0x5210005  a fish bit, fight starts (0x6f92c0 -> 0x6efdf0): +0 u16 fish index, +4 u32 start tick,
                  +8 0x58 schedule {u32 start, 7 x (u32 seg start, u32 seg end, u32 resist 0/1)}
  C->S 0x5210007  fight input batch (0x6ef9f0): 5 x (u32 tick, u32 reel) + u32 count; reel 0 = space/left
                  button held (pulling), 1 = released.  Sampled every 200 ms (0x6efb80 -> 0x6ef630).
  S->C 0x5210006  schedule update (0x6ef840): 0x58 schedule (server rolls segments forward, as 0x6354a0 does)
  S->C 0x5210008  fight result (0x6efc30): +0 u8 1 caught (FightingSuccess), 2 line snapped (130/0),
                  3 fish got away (130/1), 5 missed the fish (130/14)
  S->C 0x5210009  catch reward (0x75c2e0): +0 ITEM[0x24], +0x24 u8 1 -> client auto-places it + "You have caught %s"
  C->S 0x521000a  stop fishing (Esc / L / moving)  -> S->C 0x521000b (empty) ack (0x6f9980)

Fight model = client FUN_008269b0 (+ clamp 0x6351b0, verdict 0x826960), evaluated per input sample:
  pulling:      fish HP -= rod Strength; line -= fish Strength while the fish resists (red), unchanged otherwise
  not pulling:  fish HP += fish Recovery; line += rod Recovery
  fish HP < 1 -> caught; fish HP >= fish MaxHP -> got away; line <= 0 -> snapped.
Fish start at StartHP, the line at the rod's MaxHP.  Tables: fishing/fish.csv (transposed), fishing/fishingrod.csv
(rod = itemetc Value column), arrange/cell.csv (per cell attribute: casting chance, min skill, fish weights),
mapredcell/<maplist MapAttribute>.mac (u32 w, u32 h, u16 attribute per cell).
"""
import asyncio, csv, logging, os, random, struct

from .gamedata import SHARE
from .paths import ci
from .net import now_ms
from . import items as I

log = logging.getLogger("fishing")

FISHING_SKILLS = {0: 181, 1: 381, 2: 581, 3: 781, 4: 981, 5: 1181, 6: 1381, 7: 2241, 9: 1813, 10: 1581, 11: 1780, 12: 2180}   # fishingskill.csv
SAMPLE_MS = 200
FIGHT_LIMIT_MS = 90000
R_OK, R_NOSKILL, R_LOWSKILL, R_NOROD, R_FAR, R_AREA, R_BUSY, R_FISHING, R_MOUNTED = 1, 2, 3, 4, 5, 6, 8, 9, 10
F_CAUGHT, F_SNAPPED, F_ESCAPED, F_MISSED = 1, 2, 3, 5


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


def _rows(path):
    with open(path, newline="", encoding="cp949", errors="replace") as f:
        return list(csv.reader(f))


class FishData:
    def __init__(self):
        d = os.path.join(SHARE, "fishing")
        # fish.csv is transposed: first column = field name, other columns = fish
        cols = {}
        for r in _rows(os.path.join(d, "fish.csv")):
            if r and r[0].strip():
                cols[r[0].strip()] = r[1:]
        self.fish = {}
        for k, idx in enumerate(cols.get("Index", [])):
            if not idx.strip():
                continue
            g = lambda name: _i((cols.get(name) or [])[k] if k < len(cols.get(name) or []) else 0)
            sets = [(g("ItemSetIndex_%d" % n), g("ItemSetDropRatio_%d" % n)) for n in range(1, 16)]
            self.fish[_i(idx)] = dict(
                rank=g("Rank"), exp=g("Exp"), max_hp=g("MaxHP"), start_hp=g("StartHP"), recovery=g("Recovery"),
                strength=g("Strength"), resist_ratio=g("ResistRatio"), resist_min=g("ResistTimeMin"),
                resist_max=g("ResistTimeMax"), delay_min=g("DelayTimeMin"), delay_max=g("DelayTimeMax"),
                sets=[(s, r) for s, r in sets if s > 0 and r > 0])
        self.rods = {}
        rr = _rows(os.path.join(d, "fishingrod.csv"))
        h = rr[0]
        for r in rr[1:]:
            if r and r[0].strip():
                x = dict(zip(h, r))
                self.rods[_i(x["Index"])] = dict(name=x.get("Name", ""), max_hp=_i(x["MaxHP"]),
                                                 recovery=_i(x["Recovery"]), strength=_i(x["Strength"]),
                                                 req_lv=_i(x["RequirePCLevel"]), req_skill=_i(x["RequireFishSkillLevel"]))
        self.cells = {}
        cr = _rows(os.path.join(SHARE, "arrange", "cell.csv"))
        h = cr[0]
        for r in cr[1:]:
            if not r or not r[0].strip():
                continue
            x = dict(zip(h, r))
            if x.get("Fishing", "N").strip().upper() != "Y":
                continue
            fish = [(_i(x.get("FishIndex_%d" % n)), _i(x.get("FishRatio_%d" % n))) for n in range(1, 11)]
            self.cells[_i(x["Cell_Index"])] = dict(min_skill=_i(x["FishSkillLevelMin"]),
                                                   casting=_i(x["FishingCasting"]),
                                                   fish=[(f, w) for f, w in fish if f > 0 and w > 0])
        self.map_attr = {}
        for r in csv.DictReader(open(os.path.join(SHARE, "maplist.csv"), newline="", encoding="cp949",
                                     errors="replace")):
            if r.get("Index", "").strip() and r.get("MapAttribute"):
                self.map_attr[_i(r["Index"])] = r["MapAttribute"].strip()
        self._grids = {}

    def grid(self, map_id):
        if map_id not in self._grids:
            g = None
            name = self.map_attr.get(map_id)
            if name:
                p = ci(os.path.join(SHARE, "mapredcell", name))
                if os.path.exists(p):
                    b = open(p, "rb").read()
                    w, h = struct.unpack_from("<II", b, 0)
                    if len(b) >= 8 + 2 * w * h:
                        g = (w, h, b)
            self._grids[map_id] = g
        return self._grids[map_id]

    def cell_attr(self, map_id, x, y):
        g = self.grid(map_id)
        if not g:
            return 0
        w, h, b = g
        x, y = int(x), int(y)
        if not (0 <= x < w and 0 <= y < h):
            return 0
        return struct.unpack_from("<H", b, 8 + 2 * (y * w + x))[0]


_DATA = None


def data():
    global _DATA
    if _DATA is None:
        _DATA = FishData()
    return _DATA


def _formula_int(key, default):
    from .gamedata import read_formula
    try:
        return int(read_formula().get(key, default))
    except (TypeError, ValueError):
        return default


def _rand(a, b):
    """The client's RNG range call (DAT_00b5d0e8 vt+0x10): only used when a < b."""
    return random.randint(a, b) if a < b else a


def new_schedule(fish, start):
    """0x635370: first a calm segment of DelayTime, then 6 more; after a calm one the fish resists with
    ResistRatio/100000 chance (ResistTime long), after a resist it calms down for DelayTime."""
    segs = [[start, start + _rand(fish["delay_min"], fish["delay_max"]), 0]]
    _extend(segs, fish)
    return segs


def _extend(segs, fish):
    while len(segs) < 7:
        prev = segs[-1]
        if prev[2] == 0 and random.randrange(100000) < fish["resist_ratio"]:
            segs.append([prev[1], prev[1] + _rand(fish["resist_min"], fish["resist_max"]), 1])
        elif prev[2] == 0:
            segs.append([prev[1], prev[1] + _rand(fish["resist_min"], fish["resist_max"]), 0])
        else:
            segs.append([prev[1], prev[1] + _rand(fish["delay_min"], fish["delay_max"]), 0])


def pack_schedule(start, segs):
    b = struct.pack("<I", start & 0xFFFFFFFF)
    for s in segs[:7]:
        b += struct.pack("<III", s[0] & 0xFFFFFFFF, s[1] & 0xFFFFFFFF, s[2])
    return b


def seg_index(segs, tick):
    for i, s in enumerate(segs):
        if s[0] <= tick < s[1]:
            return i
    return -1


class Fight:
    def __init__(self, fish_idx, fish, rod, start):
        self.fish_idx, self.fish, self.rod, self.start = fish_idx, fish, rod, start
        self.segs = new_schedule(fish, start)
        self.hp = fish["start_hp"]
        self.line = rod["max_hp"]
        self.last_tick = start

    def step(self, tick, reel):
        """One 200 ms sample; returns 0 (go on) or a 0x5210008 result."""
        i = seg_index(self.segs, tick)
        if i < 0:
            return 0
        resist = self.segs[i][2] == 1
        pulling = reel == 0
        if pulling:
            self.hp -= self.rod["strength"]
            if resist:
                self.line -= self.fish["strength"]
        else:
            self.hp += self.fish["recovery"]
            self.line += self.rod["recovery"]
        self.hp = max(0, min(self.hp, self.fish["max_hp"]))
        self.line = max(0, min(self.line, self.rod["max_hp"]))
        if self.hp < 1:
            return F_CAUGHT
        if self.hp >= self.fish["max_hp"]:
            return F_ESCAPED
        if self.line <= 0:
            return F_SNAPPED
        return 0

    def roll_forward(self, tick):
        """0x6354a0: once the fight is in segment >= 2, drop the old ones and roll new segments at the end.
        Returns True when the schedule changed (send 0x5210006)."""
        i = seg_index(self.segs, tick)
        if i < 2:
            return False
        self.segs = self.segs[i:]
        _extend(self.segs, self.fish)
        return True


class FishingMixin:
    MOD_HANDLERS = {
        0x5210000: "on_fish_cast",
        0x5210003: "on_fish_casting_tick",
        0x5210007: "on_fish_control",
        0x521000a: "on_fish_stop",
    }
    MOD_NAMES = {
        0x5210000: "CQ_FISH_CAST", 0x5210001: "SA_FISH_CAST", 0x5210003: "CQ_FISH_CASTING",
        0x5210004: "SN_FISH_NOBITE", 0x5210005: "SN_FISH_FIGHT", 0x5210006: "SN_FISH_SCHEDULE",
        0x5210007: "CQ_FISH_CONTROL", 0x5210008: "SN_FISH_RESULT", 0x5210009: "SN_FISH_ITEM",
        0x521000a: "CQ_FISH_STOP", 0x521000b: "SA_FISH_STOP",
    }

    # ---- helpers ----
    def fishing_skill_level(self):
        sk = FISHING_SKILLS.get(int(self.ch.get("cls", 0)))
        for e in self.ch.get("skills") or []:
            if e[0] == sk:
                return int(e[1])
        return 0

    def fishing_rod(self):
        for e in self.ch.get("suit") or []:
            if e[0] in (4, 5):
                t = I.table().get(e[1]["i"]) or {}
                if t.get("type") == 4 and t.get("code") == 19:
                    return data().rods.get(int(t.get("value", 0)))
        return None

    def _fish_reset(self):
        st = getattr(self, "_fish", None)
        if st and st.get("timer"):
            st["timer"].cancel()
        self._fish = None

    def fishing_cancel(self):
        """Drop any fishing state server-side (warp, logout)."""
        self._fish_reset()

    def _fish_reply(self, result, attr=0, tick=0):
        self.send(0x5210001, struct.pack("<IHBB", tick & 0xFFFFFFFF, attr & 0xFFFF, result, 0))

    # ---- casting ----
    async def on_fish_cast(self, p, f8):
        if not self.ch or len(p) < 6:
            return
        x, y = struct.unpack_from("<HH", p, 0)
        x, y = x / 128.0, y / 128.0
        D = data()
        if getattr(self, "_fish", None):
            return self._fish_reply(R_FISHING)
        if getattr(self, "riding", False):
            return self._fish_reply(R_MOUNTED)
        rod = self.fishing_rod()
        if not rod:
            return self._fish_reply(R_NOROD)
        lv = self.fishing_skill_level()
        if lv <= 0:
            return self._fish_reply(R_NOSKILL)
        if lv < rod["req_skill"]:
            return self._fish_reply(7)
        attr = D.cell_attr(self.ch["map"], x, y)
        cell = D.cells.get(attr)
        if not cell or not cell["fish"]:
            return self._fish_reply(R_AREA)
        if lv < cell["min_skill"]:
            return self._fish_reply(R_LOWSKILL)
        px, py = self.pos
        if (px - x) ** 2 + (py - y) ** 2 > 12 ** 2:
            return self._fish_reply(R_FAR)
        start = now_ms()
        self._fish = {"attr": attr, "rod": rod, "fight": None, "timer": None, "start": start}
        self._fish_reply(R_OK, attr, start)
        lo, hi = _formula_int("dwFishingCastingmMinTime", 5000), _formula_int("dwFishingCastingmMaxTime", 10000)
        wait = _rand(lo, max(lo, hi - 700)) / 1000.0
        chance = cell["casting"]
        if hasattr(self, "mod"):           # bait statuses (itemstatus 1-5 -> status 6300-6304): +N % casting
            chance += int(self.mod("RATING_FISHING_CASTING_ADD")) * 1000
        bite = random.randrange(100000) < chance
        loop = asyncio.get_event_loop()
        self._fish["timer"] = loop.call_later(wait, self._fish_bite if bite else self._fish_nobite)
        log.info("%s casts at (%.1f,%.1f) cell %d rod %s skill %d -> %s in %.1fs", self.ch["name"], x, y, attr,
                 rod["name"], lv, "bite" if bite else "nothing", wait)

    async def on_fish_casting_tick(self, p, f8):
        pass        # client heartbeat while casting; the bite is timed server-side

    def _fish_nobite(self):
        if getattr(self, "_fish", None) and not self._fish.get("fight"):
            self._fish = None
            self.send(0x5210004, b"")

    def _fish_bite(self):
        st = getattr(self, "_fish", None)
        if not st or st.get("fight") or not self.ch:
            return
        cell = data().cells.get(st["attr"])
        tot = sum(w for _, w in cell["fish"])
        r, fidx = random.randrange(max(1, tot)), cell["fish"][0][0]
        for f, w in cell["fish"]:
            if r < w:
                fidx = f
                break
            r -= w
        fish = data().fish.get(fidx)
        if not fish:
            self._fish = None
            return self.send(0x5210004, b"")
        start = now_ms()
        fight = st["fight"] = Fight(fidx, fish, st["rod"], start)
        st["timer"] = asyncio.get_event_loop().call_later(FIGHT_LIMIT_MS / 1000.0, self._fish_timeout)
        self.send(0x5210005, struct.pack("<HHI", fidx, 0, start & 0xFFFFFFFF) + pack_schedule(start, fight.segs))
        log.info("%s: fish %d bites (hp %d/%d, line %d)", self.ch["name"], fidx, fight.hp, fish["max_hp"], fight.line)

    def _fish_timeout(self):
        st = getattr(self, "_fish", None)
        if st and st.get("fight"):
            self._fish_end(F_MISSED)

    # ---- fighting ----
    async def on_fish_control(self, p, f8):
        st = getattr(self, "_fish", None)
        if not st or not st.get("fight") or len(p) < 0x2c:
            return
        fight = st["fight"]
        n = min(5, struct.unpack_from("<I", p, 0x28)[0])
        for k in range(n):
            tick, reel = struct.unpack_from("<II", p, 8 * k)
            if tick <= fight.last_tick and k:
                continue
            fight.last_tick = tick
            res = fight.step(tick, reel)
            if res:
                return self._fish_end(res)
        if fight.roll_forward(fight.last_tick):
            self.send(0x5210006, pack_schedule(fight.segs[0][0], fight.segs))

    def _fish_end(self, result):
        st = getattr(self, "_fish", None)
        if not st:
            return
        fight = st.get("fight")
        self._fish_reset()
        self.send(0x5210008, bytes([result]) + bytes(3))
        log.info("%s fishing result %d (fish %s)", self.ch["name"], result, fight and fight.fish_idx)
        if result == F_CAUGHT and fight:
            self._fish_reward(fight)

    def _fish_reward(self, fight):
        fish = fight.fish
        idx = None
        if fish["sets"]:
            tot = sum(r for _, r in fish["sets"])
            r = random.randrange(max(tot, 100000))
            for s, w in fish["sets"]:
                if r < w:
                    idx = I.table().roll_set(s)
                    break
                r -= w
        if idx:
            it = I.new_item(idx)
            if self.place_item(it):
                self.send(0x5210009, I.raw(it) + bytes([1]) + bytes(3))
            else:
                self.sys_msg("Your inventory is full.")
        if fish["exp"]:
            self.gain_exp(fish["exp"])
        self.ch["dcoin"] = self.ch.get("dcoin", 0) + 2        # catching a fish earns 2 D-Shop coins
        self.save()
        if hasattr(self, "quest_sync_items"):
            try:
                self.quest_sync_items()
            except Exception:
                log.exception("quest sync after fishing")

    async def on_fish_stop(self, p, f8):
        self._fish_reset()
        self.send(0x521000b, b"")
