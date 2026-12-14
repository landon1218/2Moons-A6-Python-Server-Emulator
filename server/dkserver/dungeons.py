"""Instant Dungeons (all 13 shipped 2007 Acclaim 2Moons dungeons across 5 families).

Binary-verified wire protocol (Dekaron.exe 2007-05-21):
  Entry confirm popup (ui_dungeonrecv: "Would you like to enter the dungeon [MAPNAME]?"):
    S->C 0x526000c (FUN_0070b140): +0x00 u16 map_id, +0x02 u16 0, +0x04 u32 token
    C->S 0x526000d (FUN_0066cfd0): +0x00 u16 map_id, +0x02 u16 0, +0x04 u32 token  (Yes clicked)
    C->S 0x5260010 (FUN_0066cfd0): empty                                          (No clicked)
  Entry result / BGM / error (stringtable_dungeon.txt cate 2004):
    S->C 0x526000e (FUN_0070af80): +0x00 u16 map_id, +0x02 u8 code (0 = OK + dungeon BGM, 1..24 = error)
  HUD init (opens ui_dungeoninfownd + ui_dungeontimewnd + ui_dungeonalarmwnd):
    S->C 0x5260000 (FUN_0070ace0):
      +0x00 u32 0
      +0x04 8 x 20B timers: {u32 start_ms, u32 dur_ms, u32 0, u32 0, u8 0, u8 active, u16 0}
      +0xa4 16 x u16 counters (MAP_COUNT_0..15)
      +0xc4 u8 obj_count, u8 0, obj_count x {u16 obj_id, u8 state (0=open, 1=done), u8 0}
  Live HUD updates:
    S->C 0x5260004 (FUN_0070ade0): +0x02 u8 counter_idx, +0x04 u16 value
    S->C 0x5260005 (FUN_0070ae10): +0x02 u16 obj_id, +0x04 u8 state (0=active, 1=done)
    S->C 0x5260007 (FUN_0070aeb0): +0x04 20B timer, +0x18 u8 timer_idx
    S->C 0x5260009 (FUN_0070af10): +0x00 u16 map_id, +0x02 u16 msg_code, +0x04 u32 dur_ms (banner/sound)
    S->C 0x526000b (FUN_0070af50): empty (hide all dungeon HUD on exit)
    S->C 0x5260011 (FUN_0070bd90): empty (release UI state)
  Dungeon NPC / lever / door / altar / statue dialogs (Dungeon_*.csv + StringTable_Dungeon_01.txt):
    S->C 0x5260002 (FUN_007663a0): +0x00 u32 npc_oid, +0x04 u16 map_id, +0x06 u16 msg_idx
    C->S 0x5260003 (FUN_00793470): +0x00 u32 npc_oid, +0x04 u16 map_id, +0x06 u16 menu_idx

Supported Instant Dungeons (all 13 maps present in data/share/maplist.csv):
  1. Rookie Maze (Maps 27 North Ares, 28 North Morte)           — Lv 10+  (NPC 10 / 810)
  2. Magic Field of Crevice C/B/A/Depth (Maps 24, 30, 31, 34)   — Lv 50..105+ (NPC 1913)
  3. Treasure of Crespo C/B/A (Maps 25, 32, 33)                 — Lv 60..95+  (NPC 1208)
  4. The Temple of Nunvice C/B/A (Maps 35, 36, 37)              — Lv 45..85+  (NPC 1709)
  5. Cave of Abyss / Guardian of the Seal (Map 29)              — Lv 110+ (NPC 158)
"""
import logging
import math
import random
import struct
import time

from .gamedata import data
from .net import now_ms
from . import items as I

log = logging.getLogger("dungeons")

# NPC JobTypes handled by this module:
#   19 = Instant Dungeon entrance (Rookie Maze, Crevice, Crespo, Cave of Abyss)
#   34 = Nunvice Shrine entrance
#   31 = Interactive dungeon objects (Regena, Levers, Doors, Altars, Corpses, Statues, Stones)
#   39 = Dungeon supply depots / triggers
DUNGEON_ENTRY_JOBS = (19, 34)
DUNGEON_OBJECT_JOBS = (31, 39)
DUNGEON_NPC_JOBS = DUNGEON_ENTRY_JOBS + DUNGEON_OBJECT_JOBS


# ---------------------------------------------------------------------------
# Catalog of all 13 shipped Instant Dungeons (verified against maplist.csv,
# npc_*.csv, monster.csv, itemetc.csv, and StringTable_Dungeon_01.txt)
# ---------------------------------------------------------------------------
DUNGEON_DEFS = {
    # ---------- Family 1: Rookie Maze ----------
    27: {
        "family": "rookie_maze",
        "tier": "Ares",
        "name": "Rookie Maze (North Ares)",
        "entry_npc": 10,
        "min_lv": 1,
        "rec_lv": "10-25",
        "time_limit_s": 30 * 60,
        "entry_pos": (485, 309),
        "exit_pos": (1, 474, 149),
        "objectives": [10, 11, 12],
        "room2_pos": (348, 289),
        "room3_pos": (191, 266),
        "lever_room_pos": (87, 210),
        "boss_room_pos": (42, 188),
        "miniboss": 2045,        # Lv. 14 Fear Dark Zombie Boss
        "boss": 2046,            # Lv. 16 Fear Cerberus Boss
        "guards": [2047, 2049, 2050, 2051],
        "boxes": [2058, 2059, 2060, 2061],
        "rewards": {"exp": 15000, "dil": 25000, "dcoin": 15, "items": [(9901, 2)]},
    },
    28: {
        "family": "rookie_maze",
        "tier": "Morte",
        "name": "Rookie Maze (North Morte)",
        "entry_npc": 810,
        "min_lv": 1,
        "rec_lv": "10-25",
        "time_limit_s": 30 * 60,
        "entry_pos": (485, 309),
        "exit_pos": (8, 483, 147),
        "objectives": [10, 11, 12],
        "room2_pos": (348, 289),
        "room3_pos": (191, 266),
        "lever_room_pos": (87, 210),
        "boss_room_pos": (42, 188),
        "miniboss": 2045,
        "boss": 2046,
        "guards": [2047, 2049, 2050, 2051],
        "boxes": [2058, 2059, 2060, 2061],
        "rewards": {"exp": 15000, "dil": 25000, "dcoin": 15, "items": [(9901, 2)]},
    },

    # ---------- Family 2: Magic Field of Crevice (Wave Survival) ----------
    24: {
        "family": "crevice",
        "tier": "C",
        "name": "Magic Field of Crevice C",
        "entry_npc": 1913,
        "min_lv": 1,
        "rec_lv": "50-75",
        "time_limit_s": 45 * 60,
        "entry_pos": (139, 125),
        "exit_pos": (19, 354, 256),
        "objectives": [10, 11, 12, 13, 19],
        "arena_center": (139, 125),
        "waves": [
            ([2303, 2304, 2305], 6, "Round 1: Penril Vanguard"),
            ([2308, 2307], 6, "Round 2: Cursed Tootsie & Clay"),
            ([2310, 2311], 6, "Round 3: Swarm of the Crevice"),
            ([2314, 2307, 2308], 5, "Round 4: Mini-Boss Davich"),
            ([2312, 2310, 2311], 5, "Final Round: Boss Forgery"),
        ],
        "boss": 2312,            # Lv. 91 Forgery
        "boxes": [2291, 2292, 2293, 2294, 2295],
        "rewards": {"exp": 120000, "dil": 60000, "dcoin": 30, "items": [(6104, 2), (9901, 2)]},
    },
    30: {
        "family": "crevice",
        "tier": "B",
        "name": "Magic Field of Crevice B",
        "entry_npc": 1913,
        "min_lv": 1,
        "rec_lv": "70-95",
        "time_limit_s": 45 * 60,
        "entry_pos": (139, 125),
        "exit_pos": (19, 354, 256),
        "objectives": [10, 11, 12, 13, 19],
        "arena_center": (139, 125),
        "waves": [
            ([2251, 2252], 6, "Round 1: Styx & Carbon"),
            ([2310, 2311, 2251], 6, "Round 2: Abyssal Hunters"),
            ([2252, 2253], 6, "Round 3: Maxia Assault"),
            ([2319, 2251, 2252], 5, "Round 4: Mini-Boss Demon Syph"),
            ([2201, 2202, 2253], 5, "Final Round: Treguard & Flow"),
        ],
        "boss": 2201,            # Lv. 94 Treguard
        "boxes": [2291, 2292, 2293, 2294, 2295],
        "rewards": {"exp": 350000, "dil": 150000, "dcoin": 50, "items": [(6104, 3), (9903, 2)]},
    },
    31: {
        "family": "crevice",
        "tier": "A",
        "name": "Magic Field of Crevice A",
        "entry_npc": 1913,
        "min_lv": 1,
        "rec_lv": "90-110",
        "time_limit_s": 45 * 60,
        "entry_pos": (139, 125),
        "exit_pos": (19, 354, 256),
        "objectives": [10, 11, 12, 13, 19],
        "arena_center": (139, 125),
        "waves": [
            ([2253, 2254], 6, "Round 1: Maxia & Angelica"),
            ([2255, 2256], 6, "Round 2: Kallus & Hera"),
            ([2281, 2282], 6, "Round 3: Looper & Bellita"),
            ([2203, 2255, 2256], 5, "Round 4: Mini-Boss Desayer"),
            ([2204, 2203, 2281], 5, "Final Round: Boss Aeries"),
        ],
        "boss": 2204,            # Lv. 100 Aeries
        "boxes": [2291, 2292, 2293, 2294, 2295],
        "rewards": {"exp": 750000, "dil": 300000, "dcoin": 80, "items": [(6104, 4), (9902, 2)]},
    },
    34: {
        "family": "crevice",
        "tier": "Depth",
        "name": "Magic Field of Crevice: Depth",
        "entry_npc": 1913,
        "min_lv": 1,
        "rec_lv": "105+",
        "time_limit_s": 45 * 60,
        "entry_pos": (139, 125),
        "exit_pos": (19, 354, 256),
        "objectives": [10, 11, 12, 13, 19],
        "arena_center": (139, 125),
        "waves": [
            ([2283, 2284, 2285], 6, "Round 1: Depth Guardians"),
            ([2286, 2287], 6, "Round 2: Hatchling Swarm"),
            ([2327, 2328, 2329], 6, "Round 3: Seetooth Vanguard"),
            ([2330, 2331, 2332], 6, "Round 4: Seetooth Berserkers"),
            ([2334, 2331, 2332], 5, "Final Round: Overlord Laiden"),
        ],
        "boss": 2334,            # Lv. 85 Laiden (elite HP 1.6M)
        "boxes": [2291, 2292, 2293, 2294, 2295],
        "rewards": {"exp": 1500000, "dil": 600000, "dcoin": 120, "items": [(6104, 5), (9902, 3)]},
    },

    # ---------- Family 3: Treasure of Crespo (C / B / A) ----------
    25: {
        "family": "crespo",
        "tier": "C",
        "name": "Treasure of Crespo C",
        "entry_npc": 1208,
        "min_lv": 1,
        "rec_lv": "60-80",
        "time_limit_s": 45 * 60,
        "entry_pos": (362, 183),
        "exit_pos": (12, 82, 476),
        "objectives": [10, 11, 12, 13, 14, 15, 16],
        "zombie_mob": 2339,      # Lv. 65 Poison Zombie
        "zombie_goal": 10,
        "coffin_mobs": [2340, 2341, 2342],
        "coffin_goal": 8,
        "lupain_mob": 2512,      # Lv. 75 Dark Lupain
        "bishop_mob": 2513,      # Lv. 89 High Fallen Bishop
        "ego_mob": 2514,         # Lv. 80 Laiden Ego
        "boss": 2334,            # Lv. 85 Laiden
        "boxes": [2343, 2515, 2516],
        "rewards": {"exp": 250000, "dil": 120000, "dcoin": 40, "items": [(9901, 3), (9903, 1)]},
    },
    32: {
        "family": "crespo",
        "tier": "B",
        "name": "Treasure of Crespo B",
        "entry_npc": 1208,
        "min_lv": 1,
        "rec_lv": "80-95",
        "time_limit_s": 45 * 60,
        "entry_pos": (362, 183),
        "exit_pos": (12, 82, 476),
        "objectives": [10, 11, 12, 13, 14, 15, 16],
        "zombie_mob": 2702,      # Lv. 75 Ice Zombie
        "zombie_goal": 10,
        "coffin_mobs": [2700, 2701, 2704],
        "coffin_goal": 8,
        "lupain_mob": 2708,      # Lv. 90 Beyond Lupain
        "bishop_mob": 2709,      # Lv. 95 Jolten Fallen Bishop
        "ego_mob": 2710,         # Lv. 95 Torturous Laiden Ego
        "boss": 2711,            # Lv. 100 Torturous Laiden
        "boxes": [2343, 2515, 2516],
        "rewards": {"exp": 600000, "dil": 280000, "dcoin": 70, "items": [(9903, 3), (9902, 1)]},
    },
    33: {
        "family": "crespo",
        "tier": "A",
        "name": "Treasure of Crespo A",
        "entry_npc": 1208,
        "min_lv": 1,
        "rec_lv": "95-115",
        "time_limit_s": 45 * 60,
        "entry_pos": (362, 183),
        "exit_pos": (12, 82, 476),
        "objectives": [10, 11, 12, 13, 14, 15, 16],
        "zombie_mob": 2703,      # Lv. 80 Lightning Zombie
        "zombie_goal": 10,
        "coffin_mobs": [2704, 2705, 2703],
        "coffin_goal": 8,
        "lupain_mob": 2729,      # Lv. 105 Inferno Lupain
        "bishop_mob": 2730,      # Lv. 100 Half Fallen Bishop
        "ego_mob": 2731,         # Lv. 110 Ivid Laiden Ego
        "boss": 2732,            # Lv. 115 Ivid Laiden
        "boxes": [2343, 2515, 2516],
        "rewards": {"exp": 1200000, "dil": 550000, "dcoin": 110, "items": [(9902, 3), (6103, 1)]},
    },

    # ---------- Family 4: The Temple of Nunvice (C / B / A) ----------
    35: {
        "family": "nunvice",
        "tier": "C",
        "name": "The Temple of Nunvice C",
        "entry_npc": 1709,
        "min_lv": 1,
        "rec_lv": "45-65",
        "time_limit_s": 30 * 60,
        "entry_pos": (453, 207),
        "exit_pos": (17, 315, 355),
        "objectives": [10, 11, 12, 13, 14, 15, 16, 17],
        "spider_lord": 1401,     # Lv. 45 Spider Lord
        "spider_queen": 2802,    # Lv. 30 Spider Queen
        "egg_mob": 2800,         # Lv. 25 Spider Larva (eggs)
        "purkas_mob": 2806,      # Lv. 45 Lord Kunda
        "training_guards": [2804, 2805],
        "time_stone": 2822,      # Lv. 1 Statue of Time
        "seal_stone": 2821,      # Lv. 1 Statue of Stoppage
        "boss": 2807,            # Lv. 45 Frizkhan
        "boxes": [2815, 2816, 2818, 2819],
        "rewards": {"exp": 180000, "dil": 90000, "dcoin": 35, "items": [(6103, 1), (9901, 2)]},
    },
    36: {
        "family": "nunvice",
        "tier": "B",
        "name": "The Temple of Nunvice B",
        "entry_npc": 1709,
        "min_lv": 1,
        "rec_lv": "65-85",
        "time_limit_s": 30 * 60,
        "entry_pos": (453, 207),
        "exit_pos": (17, 315, 355),
        "objectives": [10, 11, 12, 13, 14, 15, 16, 17],
        "spider_lord": 2803,     # Lv. 40 Spider Soul
        "spider_queen": 2802,
        "egg_mob": 2801,         # Lv. 28 Spider
        "purkas_mob": 2807,      # Lv. 45 Frizkhan
        "training_guards": [2804, 2805, 2806],
        "time_stone": 2822,
        "seal_stone": 2821,
        "boss": 2824,            # Lv. 50 Wrath Vine (HP 341k)
        "boxes": [2817, 2818, 2819, 2820],
        "rewards": {"exp": 450000, "dil": 220000, "dcoin": 60, "items": [(6103, 2), (9903, 2)]},
    },
    37: {
        "family": "nunvice",
        "tier": "A",
        "name": "The Temple of Nunvice A",
        "entry_npc": 1709,
        "min_lv": 1,
        "rec_lv": "85-115",
        "time_limit_s": 30 * 60,
        "entry_pos": (453, 207),
        "exit_pos": (17, 315, 355),
        "objectives": [10, 11, 12, 13, 14, 15, 16, 17],
        "spider_lord": 2803,
        "spider_queen": 2802,
        "egg_mob": 2801,
        "purkas_mob": 2824,      # Lv. 50 Wrath Vine
        "training_guards": [2806, 2807],
        "time_stone": 2822,
        "seal_stone": 2821,
        "boss": 2808,            # Lv. 120 Catastroph (HP 2M)
        "boxes": [2817, 2818, 2819, 2820],
        "rewards": {"exp": 950000, "dil": 450000, "dcoin": 95, "items": [(6099, 1), (9902, 2)]},
    },

    # ---------- Family 5: Cave of Abyss / Guardian of the Seal ----------
    29: {
        "family": "abyss",
        "tier": "Seal",
        "name": "Cave of Abyss (Guardian of the Seal)",
        "entry_npc": 158,
        "min_lv": 1,
        "rec_lv": "110+",
        "time_limit_s": 60 * 60,
        "entry_pos": (50, 36),
        "exit_pos": (3, 460, 318),
        "objectives": [17, 10, 11, 13, 14, 18, 15, 16],
        "entrance_guards": [2604, 2606, 2607],
        "soul_mobs": [2609, 2610, 2611, 2612, 2613],
        "soul_goal": 10,
        "boss": 2601,            # Lv. 145 Ptach
        "boss_guard": 2608,      # Lv. 140 Lord of the Seal
        "boxes": [2446, 2437, 2438, 2439],
        "rewards": {"exp": 2000000, "dil": 750000, "dcoin": 150, "items": [(9902, 3), (6103, 2)]},
    },
}


# Doors are NPC models standing in the map's own collision (walking into the Cave of Abyss Sealed Gate stops at
# y 208.9, live test 2026-12-12), so "opening" one = hide the door NPC(s) for the run and carry anyone who walks
# up to the doorway through it.  family -> [(door npc indices, flag that unlocks them, destination or None)].
# None = run the door's own click handler (it warps and triggers the next room's spawns / objectives).
DOOR_RULES = {
    "abyss": [((2502, 2504), "entrance_done", (50, 235)),       # Sealed Gate
              ((2509, 2510), "tool_lever", None),               # Door of Tribulation
              ((2513, 2514), "got_key", None),                  # Door of Abyss
              ((2517,), "altar_done", None)],                   # Gate of Ptach
    "rookie_maze": [((2605, 2606), "door1", None), ((2607, 2608), "door2", None), ((2611, 2612), "door3", None)],
    "nunvice": [((2801,), "spider_lord_done", None), ((2802,), "purkas_done", None),
                ((2803,), "training_done", None)],
}
DOOR_NAMES = {(2502, 2504): "Sealed Gate", (2509, 2510): "Door of Tribulation", (2513, 2514): "Door of Abyss",
              (2517,): "Gate of Ptach", (2605, 2606): "First Door of Test", (2607, 2608): "Second Door of Test",
              (2611, 2612): "Third Door of Test", (2801,): "Underground Monastery gate",
              (2802,): "Training Ground of Space gate", (2803,): "Inner Part of Shrine gate"}
DOOR_REACH = 3.2          # tiles from the door NPC that count as walking into the doorway


def _say(sess, text):
    from .gm import _say as gm_say
    gm_say(sess, text)


def _timer_entry(start_ms, dur_ms, active=True):
    """20-byte dungeon timer struct read by ui_dungeontimewnd (FUN_00688c60 @ L591289)."""
    return struct.pack("<IIIIBBH", int(start_ms) & 0xFFFFFFFF, max(0, int(dur_ms)), 0, 0, 0, 1 if active else 0, 0)


class DungeonRun:
    """Live state for a single active dungeon map instance."""

    def __init__(self, map_id, cfg):
        self.map_id = map_id
        self.cfg = cfg
        self.family = cfg["family"]
        self.started_at = time.monotonic()
        self.start_ms = now_ms()
        self.expires_at = self.started_at + cfg["time_limit_s"]
        self.close_at = 0.0           # countdown after clear before auto-exit
        self.stage = 0                # current progression stage
        self.flags = set()            # puzzle triggers / unlocked doors / claimed items
        self.counters = [0] * 16      # MAP_COUNT_0..15 synced via 0x5260004
        self.objectives = {oid: 0 for oid in cfg["objectives"]}  # obj_id -> 0(active)/1(done)
        self.participants = set()     # char_ids that entered
        self.spawned_mobs = set()     # dynamic monster oids spawned by this run
        self.wave_mobs = set()        # current wave / encounter monster oids
        self.boss_oid = None
        self.boxes = set()            # reward treasure box oids
        self.cleared = False
        self.rewarded = set()         # char_ids that received clear rewards
        self.auto_start_at = 0.0      # for Crevice auto-start if Regena not clicked
        self.next_wave_at = 0.0       # short breathing pause between waves
        self.kills = 0                # stage kill counter
        self.opened_doors = set()     # DOOR_RULES keys already opened (door NPCs hidden, walk-through active)
        self.hidden_npcs = set()      # npc oids not shown on this run's map any more (opened doors)

    def remaining_ms(self, now=None):
        now = time.monotonic() if now is None else now
        target = self.close_at if self.close_at > 0 else self.expires_at
        return max(0, int((target - now) * 1000))


class DungeonManager:
    """Attached to World as world.dungeons; orchestrates all 13 Instant Dungeons."""

    def __init__(self, world):
        self.world = world
        self.runs = {}                # map_id -> DungeonRun
        self.pending_entry = {}       # char_id -> (map_id, token)
        self.total_clears = 0

    # ---------- packet helpers ----------
    def _send_hud_init(self, sess, run):
        """S->C 0x5260000 (FUN_0070ace0): initializes ui_dungeoninfownd + ui_dungeontimewnd."""
        rem_ms = run.remaining_ms()
        t_idx = 1 if run.close_at > 0 else 0
        timers = b""
        for i in range(8):
            if i == t_idx and rem_ms > 0:
                timers += _timer_entry(now_ms(), rem_ms, active=True)
            else:
                timers += _timer_entry(0, 0, active=False)
        cnts = struct.pack("<16H", *(min(0xFFFF, max(0, int(c))) for c in run.counters[:16]))
        objs = list(run.objectives.items())
        obj_bytes = b"".join(struct.pack("<HBB", oid, st & 0xFF, 0) for oid, st in objs)
        payload = bytes(4) + timers + cnts + struct.pack("<BB", len(objs), 0) + obj_bytes
        sess.send(0x5260000, payload)

    def _send_counter(self, map_id, idx, val):
        """S->C 0x5260004 (FUN_0070ade0): updates MAP_COUNT_<idx>."""
        run = self.runs.get(map_id)
        if run and 0 <= idx < 16:
            run.counters[idx] = max(0, int(val))
        pkt = struct.pack("<HBxH", 0, idx & 0xFF, min(0xFFFF, max(0, int(val))))
        for p in self.world.players_on(map_id):
            p.send(0x5260004, pkt)

    def _set_objective(self, run, obj_id, state=1):
        """S->C 0x5260005 (FUN_0070ae10): marks dungeon objective active(0) or completed(1)."""
        run.objectives[obj_id] = state
        pkt = struct.pack("<HHBx", 0, obj_id, state & 0xFF)
        for p in self.world.players_on(run.map_id):
            p.send(0x5260005, pkt)

    def _send_timer(self, map_id, timer_idx, dur_ms, active=True):
        """S->C 0x5260007 (FUN_0070aeb0): updates a single countdown timer slot."""
        pkt = bytes(4) + _timer_entry(now_ms(), dur_ms, active=active) + struct.pack("<B3x", timer_idx & 0xFF)
        for p in self.world.players_on(map_id):
            p.send(0x5260007, pkt)

    def _send_notice(self, map_id, msg_idx, dur_ms=4000):
        """S->C 0x5260009 (FUN_0070af10): displays official StringTable_Dungeon_01 banner + sound."""
        pkt = struct.pack("<HHI", map_id, msg_idx, dur_ms)
        for p in self.world.players_on(map_id):
            p.send(0x5260009, pkt)

    def _send_dialog(self, sess, npc_oid, map_id, msg_idx):
        """S->C 0x5260002 (FUN_007663a0): opens official Dungeon NPC/object dialog."""
        sess.send(0x5260002, struct.pack("<IHH", npc_oid, map_id, msg_idx))

    def _broadcast_chat(self, map_id, text):
        for p in self.world.players_on(map_id):
            _say(p, text)

    def _clear_hud(self, sess):
        """S->C 0x526000b (FUN_0070af50): hides all dungeon HUD windows cleanly."""
        sess.send(0x526000b, bytes(16))

    # ---------- monster & treasure spawning ----------
    def _spawn_mob(self, run, mon_idx, x, y, track_wave=True, is_boss=False, is_box=False):
        """Spawn a one-shot dungeon monster or treasure box on run.map_id."""
        if mon_idx not in data().monsters:
            log.warning("dungeon %d: unknown monster %d", run.map_id, mon_idx)
            return None
        from .world import Monster
        mp = self.world.map(run.map_id)
        oid = self.world.new_oid()
        m = Monster(oid, mon_idx, run.map_id, float(x), float(y), respawn_s=999999)
        mp.monsters[oid] = m
        run.spawned_mobs.add(oid)
        if track_wave:
            run.wave_mobs.add(oid)
        if is_boss:
            run.boss_oid = oid
        if is_box:
            run.boxes.add(oid)
        return m

    def _spawn_group(self, run, mon_ids, cx, cy, count, radius=6.0, track_wave=True):
        """Spawn `count` monsters in a neat ring around (cx, cy)."""
        spawned = []
        for i in range(count):
            ang = (2.0 * math.pi * i) / max(1, count) + random.uniform(-0.2, 0.2)
            r = random.uniform(max(1.5, radius * 0.45), radius)
            mid = mon_ids[i % len(mon_ids)]
            m = self._spawn_mob(run, mid, cx + math.cos(ang) * r, cy + math.sin(ang) * r, track_wave=track_wave)
            if m:
                spawned.append(m)
        return spawned

    def _spawn_boxes(self, run, cx, cy, count=4):
        """Spawn destructible dungeon treasure boxes around (cx, cy)."""
        box_ids = run.cfg.get("boxes") or [2058]
        for i in range(count):
            ang = (2.0 * math.pi * i) / max(1, count)
            bx = cx + math.cos(ang) * 4.0
            by = cy + math.sin(ang) * 4.0
            self._spawn_mob(run, box_ids[i % len(box_ids)], bx, by, track_wave=False, is_box=True)

    def _despawn_run_mobs(self, run):
        mp = self.world.map(run.map_id)
        dead_oids = []
        for oid in list(run.spawned_mobs):
            if oid in mp.monsters:
                del mp.monsters[oid]
                dead_oids.append(oid)
        run.spawned_mobs.clear()
        run.wave_mobs.clear()
        run.boxes.clear()
        run.boss_oid = None
        if dead_oids:
            self.world.despawn(run.map_id, dead_oids)

    def _reset_static_mobs(self, map_id):
        """Ensure any static MON_*.csv monsters killed in an earlier run are alive for a new run."""
        mp = self.world.map(map_id)
        for m in list(mp.monsters.values()):
            if m.dead:
                self.world.respawn(mp, m)

    def _warp_party_inside(self, run, x, y, caller=None):
        """Move players on run.map_id (or caller) to a new room within the same dungeon."""
        targets = self.world.players_on(run.map_id)
        if not targets and caller is not None:
            targets = [caller]
        for p in targets:
            p.warp(run.map_id, x, y)
            # re-sync HUD after same-map reload
            self._send_hud_init(p, run)

    # ---------- entry / exit lifecycle ----------
    def request_entry_popup(self, sess, map_id, npc_oid=0):
        """JobType 19 / 34 clicked on entrance NPC: open official ui_dungeonrecv confirmation."""
        if map_id not in DUNGEON_DEFS:
            _say(sess, f"Dungeon {map_id} is not available.")
            sess.release_dialog()
            return False
        token = npc_oid or map_id
        self.pending_entry[sess.ch["id"]] = (map_id, token)
        sess.release_dialog()
        sess.send(0x526000c, struct.pack("<H2xI", map_id, token))
        return True

    def cancel_entry(self, sess):
        """C->S 0x5260010: player clicked No on ui_dungeonrecv."""
        if sess.ch:
            self.pending_entry.pop(sess.ch["id"], None)
        sess.send(0x5260011, bytes(16))

    def confirm_entry(self, sess, map_id, force=False):
        """C->S 0x526000d (or GM .dg enter): validate and warp player into the dungeon."""
        ch = sess.ch
        if not ch:
            return False
        self.pending_entry.pop(ch["id"], None)
        cfg = DUNGEON_DEFS.get(map_id)
        if not cfg:
            sess.send(0x526000e, struct.pack("<HBx", map_id, 3))
            return False
        if not force and ch.get("level", 1) < cfg["min_lv"]:
            sess.send(0x526000e, struct.pack("<HBx", map_id, 15))
            _say(sess, f"You must be at least level {cfg['min_lv']} to enter {cfg['name']}.")
            return False

        # Start fresh run if none exists or previous one already ended
        run = self.runs.get(map_id)
        if run is None or (run.cleared and not self.world.players_on(map_id)):
            if run is not None:
                self._despawn_run_mobs(run)
            self._reset_static_mobs(map_id)
            run = DungeonRun(map_id, cfg)
            self.runs[map_id] = run
            self._on_run_created(run)

        run.participants.add(ch["id"])
        sess.send(0x526000e, struct.pack("<HBx", map_id, 0))
        ex, ey = cfg["entry_pos"]
        sess.warp(map_id, ex, ey)
        self._send_hud_init(sess, run)
        _say(sess, f"[Dungeon] Entered {cfg['name']} (Rec. Lv {cfg['rec_lv']}). Time limit: {cfg['time_limit_s'] // 60} min.")
        self._announce_entry_hint(sess, run)
        log.info("dungeon enter: %s -> map %d (%s)", ch["name"], map_id, cfg["name"])
        return True

    def _on_run_created(self, run):
        """Initial setup when a fresh dungeon run begins."""
        if run.family == "crevice":
            # Auto-start Round 1 in 20s if player doesn't talk to Regena immediately
            run.auto_start_at = time.monotonic() + 20.0
        elif run.family == "rookie_maze":
            # Stage 0 starts immediately in Room 1
            run.stage = 0
        elif run.family == "crespo":
            run.stage = 0
        elif run.family == "nunvice":
            run.stage = 0
        elif run.family == "abyss":
            run.stage = 0

    def _announce_entry_hint(self, sess, run):
        if run.family == "crevice":
            _say(sess, "[Dungeon] Talk to Regena to start Round 1 immediately (or wait 20 seconds).")
        elif run.family == "crespo":
            _say(sess, "[Dungeon] Talk to Regena or pull the hidden Lever (370, 188) to open the first gate!")
        elif run.family == "rookie_maze":
            _say(sess, "[Dungeon] Talk to Gardin, clear Room 1 (6 Fear monsters) or pull Lever (412, 215) to unlock the First Door of Test!")
        elif run.family == "nunvice":
            _say(sess, "[Dungeon] Talk to Regena to summon the Lobby Guardians and begin Nunvice Shrine!")
        elif run.family == "abyss":
            _say(sess, "[Dungeon] Talk to Gibeon to begin the Trial of the Seal!")

    def on_player_enter(self, sess):
        """Called on login / enter_ready if character is already on a dungeon map."""
        ch = sess.ch
        if not ch:
            return
        mid = ch["map"]
        if mid not in DUNGEON_DEFS:
            return
        run = self.runs.get(mid)
        if run is None:
            run = DungeonRun(mid, DUNGEON_DEFS[mid])
            self.runs[mid] = run
            self._on_run_created(run)
        run.participants.add(ch["id"])
        sess.send(0x526000e, struct.pack("<HBx", mid, 0))
        self._send_hud_init(sess, run)

    def exit_dungeon(self, sess, msg=None):
        """Exit current dungeon cleanly back to its overworld entrance NPC."""
        ch = sess.ch
        if not ch or ch["map"] not in DUNGEON_DEFS:
            return False
        mid = ch["map"]
        cfg = DUNGEON_DEFS[mid]
        self._clear_hud(sess)
        if msg:
            _say(sess, msg)
        em, ex, ey = cfg["exit_pos"]
        sess.warp(em, ex, ey)
        self._cleanup_if_empty(mid)
        return True

    def on_player_leave_map(self, sess, old_map, new_map):
        if old_map in DUNGEON_DEFS and old_map != new_map:
            self._clear_hud(sess)
            self._cleanup_if_empty(old_map)

    def on_player_logout(self, sess):
        ch = sess.ch
        if not ch or ch["map"] not in DUNGEON_DEFS:
            return
        mid = ch["map"]
        # Move player safely to exit point on disconnect so they never log back into an expired run
        em, ex, ey = DUNGEON_DEFS[mid]["exit_pos"]
        ch["map"], ch["x"], ch["y"] = em, int(ex), int(ey)
        self._cleanup_if_empty(mid, excluding=sess)

    def _cleanup_if_empty(self, map_id, excluding=None):
        run = self.runs.get(map_id)
        if not run:
            return
        alive_players = [p for p in self.world.players_on(map_id) if p is not excluding]
        if not alive_players:
            self._despawn_run_mobs(run)
            del self.runs[map_id]
            log.info("dungeon %d empty -> cleaned up instance", map_id)

    def reset_dungeon(self, map_id):
        """Force-reset an active dungeon (evicting any players back to exit)."""
        run = self.runs.get(map_id)
        if not run:
            return False
        for p in list(self.world.players_on(map_id)):
            self.exit_dungeon(p, "[Dungeon] Instance was reset by an administrator.")
        if map_id in self.runs:
            self._despawn_run_mobs(self.runs[map_id])
            del self.runs[map_id]
        return True

    # ---------- reward & clear logic ----------
    def _complete_dungeon(self, run, boss_pos=None):
        """Award clear rewards, spawn treasure chests, and set 60s loot countdown."""
        if run.cleared:
            return
        run.cleared = True
        self.total_clears += 1
        run.close_at = time.monotonic() + 60.0
        for oid in list(run.objectives):
            self._set_objective(run, oid, 1)

        bx, by = boss_pos or run.cfg["entry_pos"]
        self._spawn_boxes(run, bx, by, count=5)
        self._send_timer(run.map_id, 1, 60_000, active=True)

        rew = run.cfg["rewards"]
        players = self.world.players_on(run.map_id)
        for p in players:
            if not p.ch or p.ch["id"] in run.rewarded:
                continue
            run.rewarded.add(p.ch["id"])
            p.gain_exp(rew["exp"])
            p.add_money(rew["dil"])
            p.ch["dcoin"] = p.ch.get("dcoin", 0) + rew["dcoin"]
            item_names = []
            for item_idx, cnt in rew.get("items", []):
                for _ in range(cnt):
                    p.give_item(I.new_item(item_idx))
                t = I.table().get(item_idx)
                item_names.append(f"{t['name'] if t else item_idx} x{cnt}")
            p.save()
            bonus = (", " + ", ".join(item_names)) if item_names else ""
            _say(p, f"[Dungeon CLEAR!] {run.cfg['name']} conquered! Reward: +{rew['exp']:,} EXP, +{rew['dil']:,} DIL, +{rew['dcoin']} D-Coins{bonus}!")
            _say(p, "[Dungeon] Break the Treasure Boxes for extra loot! You will return to the entrance in 60s (or talk to Regena to exit now).")

        # Family-specific celebration effect/sound notice
        if run.family == "crespo":
            self._send_notice(run.map_id, 3000, 4000)
        elif run.family == "nunvice":
            self._send_notice(run.map_id, 9000, 4000)
        elif run.family == "crevice":
            self._send_notice(run.map_id, 3100, 4000)
        elif run.family == "abyss":
            self._send_notice(run.map_id, 4000, 4000)
        log.info("dungeon CLEAR: map %d (%s), %d players rewarded", run.map_id, run.cfg["name"], len(players))

    def _award_box_loot(self, run, m, killer):
        """Bonus DIL + random Argate/Gem/Potion drop when breaking a dungeon Treasure Box."""
        tier_mult = {"Ares": 1, "Morte": 1, "C": 2, "B": 4, "A": 7, "Depth": 10, "Seal": 12}.get(run.cfg["tier"], 2)
        dil = random.randint(2500, 7500) * tier_mult
        self.world.drop_money(run.map_id, m.x, m.y, dil)
        roll = random.random()
        if roll < 0.35:
            stone = 9902 if tier_mult >= 7 else (9903 if tier_mult >= 4 else 9901)
            self.world.drop_item(run.map_id, m.x, m.y, I.new_item(stone), owner=None)
        elif roll < 0.70 and run.family == "crevice":
            self.world.drop_item(run.map_id, m.x, m.y, I.new_item(6104), owner=None)
        elif roll < 0.70 and run.family == "nunvice":
            self.world.drop_item(run.map_id, m.x, m.y, I.new_item(6103), owner=None)
        elif killer and killer.ch:
            # extra HP/MP potion or Copper Argate
            self.world.drop_item(run.map_id, m.x, m.y, I.new_item(9901), owner=None)

    # ---------- family-specific wave & stage helpers ----------
    def _crevice_start_round(self, run, round_idx):
        waves = run.cfg["waves"]
        if round_idx >= len(waves):
            self._complete_dungeon(run, run.cfg["arena_center"])
            return
        run.stage = round_idx + 1
        run.auto_start_at = 0.0
        run.next_wave_at = 0.0
        mobs, cnt, title = waves[round_idx]
        cx, cy = run.cfg["arena_center"]
        self._send_counter(run.map_id, 6, run.stage)
        # Spawn wave mobs; on final round ensure boss is marked
        if round_idx == len(waves) - 1:
            self._spawn_mob(run, run.cfg["boss"], cx + 6, cy, track_wave=True, is_boss=True)
            self._spawn_group(run, mobs[1:] or mobs, cx, cy, max(1, cnt - 1), radius=9.0, track_wave=True)
        else:
            self._spawn_group(run, mobs, cx, cy, cnt, radius=9.0, track_wave=True)
        self._send_notice(run.map_id, 1000 if round_idx == 0 else 2100, 3500)
        self._broadcast_chat(run.map_id, f"[Crevice {run.cfg['tier']}] {title} ({len(run.wave_mobs)} monsters summoned)!")

    # ---------- NPC / interactive object dispatch (JobType 31 & 39) ----------
    def on_object_click(self, sess, npc, jt, ji):
        """Player clicked a dungeon NPC / Lever / Door / Altar / Corpse / Statue (JobType 31/39)."""
        ch = sess.ch
        if not ch:
            return
        mid = ch["map"]
        run = self.runs.get(mid)
        if run is None and mid in DUNGEON_DEFS:
            run = DungeonRun(mid, DUNGEON_DEFS[mid])
            self.runs[mid] = run
            self._on_run_created(run)
        if run is None:
            sess.release_dialog()
            _say(sess, "This dungeon object is inactive outside an instance.")
            return

        sess.release_dialog()
        nidx = npc["idx"]
        oid = npc["oid"]
        fam = run.family
        if fam == "crevice":
            self._click_crevice(sess, run, nidx, oid)
        elif fam == "crespo":
            self._click_crespo(sess, run, nidx, oid)
        elif fam == "rookie_maze":
            self._click_rookie_maze(sess, run, nidx, oid)
        elif fam == "nunvice":
            self._click_nunvice(sess, run, nidx, oid)
        elif fam == "abyss":
            self._click_abyss(sess, run, nidx, oid)

    def on_dialog_menu(self, sess, npc_oid, map_id, menu_idx):
        """C->S 0x5260003: player clicked a menu button inside a 0x5260002 dungeon dialog."""
        ch = sess.ch
        if not ch:
            return
        run = self.runs.get(ch["map"])
        # Release UI state cleanly first
        sess.send(0x5260011, bytes(16))
        if not run:
            return
        fam = run.family
        if fam == "crevice":
            if menu_idx == 10001 and run.stage == 0:
                self._crevice_start_round(run, 0)
            elif menu_idx in (20001, 40002):
                if run.cleared and f"stone_{ch['id']}" not in run.flags:
                    run.flags.add(f"stone_{ch['id']}")
                    sess.give_item(I.new_item(6104))
                self.exit_dungeon(sess, "[Crevice] You have exited Magic Field of Crevice.")
        elif fam == "crespo":
            self._menu_crespo(sess, run, npc_oid, menu_idx)
        elif fam == "rookie_maze":
            self._menu_rookie_maze(sess, run, npc_oid, menu_idx)
        elif fam == "nunvice":
            self._menu_nunvice(sess, run, npc_oid, menu_idx)
        elif fam == "abyss":
            self._menu_abyss(sess, run, npc_oid, menu_idx)

    # ---------- Family 2: Magic Field of Crevice interactions ----------
    def _click_crevice(self, sess, run, nidx, oid):
        if run.cleared:
            self._send_dialog(sess, oid, run.map_id, 40000)
        elif run.stage == 0:
            self._send_dialog(sess, oid, run.map_id, 10000)
        else:
            self._send_dialog(sess, oid, run.map_id, 20000)

    # ---------- Family 3: Treasure of Crespo interactions ----------
    def _click_crespo(self, sess, run, nidx, oid):
        if nidx == 2401:  # Regena (entrance)
            self._send_dialog(sess, oid, run.map_id, 10000)
            _say(sess, "[Crespo] Pull Lever (370, 188) to open the first gate. Type .dg exit anytime to leave.")
        elif nidx == 2402:  # Lever 1 (370, 188) -> opens gate 1 & spawns Poison Zombies
            if "lever1" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 13000)
            else:
                self._send_dialog(sess, oid, run.map_id, 11000)
        elif nidx == 2403:  # Lever 2 (344, 258)
            if "lever2" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 13000)
            elif "zombies_done" not in run.flags:
                _say(sess, f"[Crespo] Clear Poison Zombies first ({run.counters[2]}/{run.cfg['zombie_goal']})!")
            else:
                self._send_dialog(sess, oid, run.map_id, 12000)
        elif nidx == 2404:  # Lever 3 (351, 293)
            if "lever3" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 15000)
            else:
                self._send_dialog(sess, oid, run.map_id, 14000)
        elif nidx == 2405:  # Lever 4 (351, 318) -> summons Coffin wave
            if "lever4" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 17000)
            else:
                self._send_dialog(sess, oid, run.map_id, 16000)
        elif nidx == 2411:  # Corpse (316, 331) -> Thief's Will
            if "corpse" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 19000)
            else:
                run.flags.add("corpse")
                self._send_dialog(sess, oid, run.map_id, 18000)
                self._send_notice(run.map_id, 800, 3500)
                _say(sess, "[Crespo] You read the Thief's Will! Pull Lever (209, 435) after defeating the Coffin Monsters to warp to the Altar!")
        elif nidx == 2406:  # Lever 5 (209, 435) -> warp to Altar room
            if "coffins_done" not in run.flags:
                _say(sess, f"[Crespo] Defeat the Coffin Monsters first ({run.counters[2]}/{run.cfg['coffin_goal']})!")
            else:
                self._send_dialog(sess, oid, run.map_id, 20000)
        elif nidx == 2407:  # Altar (253, 197) -> Ritual of Dark Lupain
            if "lupains_done" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 23000)
                self._send_notice(run.map_id, 6900, 3500)
                run.flags.add("altar_opened")
                self._set_objective(run, 14, 1)
                _say(sess, "[Crespo] The Altar accepts Dark Lupain's blood! Pull Lever (253, 242) to summon High Fallen Bishop!")
            elif "lupains_spawned" not in run.flags:
                run.flags.add("lupains_spawned")
                run.kills = 0
                self._send_counter(run.map_id, 2, 0)
                self._send_dialog(sess, oid, run.map_id, 22000)
                self._spawn_group(run, [run.cfg["lupain_mob"]], 253, 212, 4, radius=7.0)
                _say(sess, "[Crespo] Ritual of the Altar begun! 4 Lupains have been summoned around the Altar!")
            else:
                _say(sess, f"[Crespo] Kill all 4 Lupains first ({run.kills}/4)!")
        elif nidx == 2408:  # Lever 6 (253, 242) -> summons High Fallen Bishop
            if "lupains_done" not in run.flags:
                _say(sess, "[Crespo] Complete the Ritual of the Altar (kill 4 Lupains) first!")
            elif "bishop_spawned" not in run.flags:
                run.flags.add("bishop_spawned")
                self._send_dialog(sess, oid, run.map_id, 25000)
                self._spawn_mob(run, run.cfg["bishop_mob"], 253, 230, track_wave=True)
                self._broadcast_chat(run.map_id, "[Crespo] High Fallen Bishop has appeared! Defeat it to obtain the secret of the Treasure Chamber!")
            elif "bishop_done" in run.flags:
                self._warp_party_inside(run, 218, 92, caller=sess)
                _say(sess, "[Crespo] Warped to the Chamber of Treasure entrance! Pull Lever (218, 85) to face Laiden!")
            else:
                _say(sess, "[Crespo] Defeat the High Fallen Bishop first!")
        elif nidx == 2409:  # Lever 7 (218, 85) -> Chamber of Treasure + Final Boss Laiden
            if "bishop_done" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 30000)
            elif "boss_spawned" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 32000)
            else:
                self._send_dialog(sess, oid, run.map_id, 29000)
        elif nidx == 2410:  # Regena (180, 80, exit)
            self._send_dialog(sess, oid, run.map_id, 31000)
            self.exit_dungeon(sess, "[Crespo] Regena guides you safely back to Crespo.")

    def _menu_crespo(self, sess, run, npc_oid, menu_idx):
        if menu_idx in (11001, 11002, 11003) and "lever1" not in run.flags:
            run.flags.add("lever1")
            run.stage = 1
            run.kills = 0
            self._set_objective(run, 10, 1)
            self._send_counter(run.map_id, 2, 0)
            self._send_notice(run.map_id, 5800, 3500)
            self._spawn_group(run, [run.cfg["zombie_mob"]], 350, 235, run.cfg["zombie_goal"], radius=10.0)
            self._warp_party_inside(run, 358, 225, caller=sess)
            self._broadcast_chat(run.map_id, f"[Crespo] First gate destroyed! Defeat {run.cfg['zombie_goal']} Poison Zombies in the Coffin Hall!")
        elif menu_idx in (12001, 12002, 12003) and "lever2" not in run.flags:
            run.flags.add("lever2")
            self._send_notice(run.map_id, 5900, 3500)
            self._warp_party_inside(run, 351, 286, caller=sess)
            self._broadcast_chat(run.map_id, "[Crespo] Steel gate destroyed! Advance to the next lever.")
        elif menu_idx in (14001, 14002, 14003) and "lever3" not in run.flags:
            run.flags.add("lever3")
            self._send_notice(run.map_id, 6000, 3500)
            self._warp_party_inside(run, 351, 312, caller=sess)
        elif menu_idx in (16001, 16002, 16003) and "lever4" not in run.flags:
            run.flags.add("lever4")
            run.stage = 2
            run.kills = 0
            self._send_counter(run.map_id, 2, 0)
            self._send_notice(run.map_id, 6100, 3500)
            self._spawn_group(run, run.cfg["coffin_mobs"], 315, 340, run.cfg["coffin_goal"], radius=10.0)
            self._broadcast_chat(run.map_id, f"[Crespo] The coffins burst open! Defeat {run.cfg['coffin_goal']} Coffin Monsters!")
        elif menu_idx in (20001, 20002, 20003) and "lever5" not in run.flags:
            run.flags.add("lever5")
            run.stage = 3
            self._set_objective(run, 12, 1)
            self._send_notice(run.map_id, 6500, 3500)
            self._warp_party_inside(run, 253, 204, caller=sess)
            self._broadcast_chat(run.map_id, "[Crespo] Warped to the Altar Room! Inspect the Altar (253, 197) to start the Ritual!")
        elif menu_idx in (29001, 29002, 29003) and "boss_spawned" not in run.flags:
            run.flags.add("boss_spawned")
            run.stage = 5
            self._send_notice(run.map_id, 7400, 4000)
            self._spawn_mob(run, run.cfg["boss"], 195, 85, track_wave=True, is_boss=True)
            self._spawn_group(run, [run.cfg["ego_mob"]], 198, 85, 2, radius=5.0, track_wave=True)
            self._warp_party_inside(run, 208, 85, caller=sess)
            self._broadcast_chat(run.map_id, f"[Crespo] The Chamber of Treasure opens! Final Boss {data().monsters[run.cfg['boss']]['name']} awaits!")

    # ---------- Family 1: Rookie Maze interactions ----------
    def _click_rookie_maze(self, sess, run, nidx, oid):
        if nidx == 2601:  # Gardin (entrance)
            if run.cleared:
                self.exit_dungeon(sess, "[Rookie Maze] Gardin congratulates you and returns you to the field!")
            else:
                self._send_dialog(sess, oid, run.map_id, 10000)
                _say(sess, "[Rookie Maze] Pull Lever (412, 215) to unlock the First Door of Test!")
        elif nidx == 2613:  # Lever 1 (412, 215)
            run.flags.add("door1")
            self._set_objective(run, 10, 1)
            self._broadcast_chat(run.map_id, "[Rookie Maze] Lever 1 activated! The First Door of Test (395, 279) is now open!")
        elif nidx in (2605, 2606):  # First Door of Test
            if "door1" not in run.flags:
                _say(sess, "[Rookie Maze] The First Door of Test is locked! Pull Lever (412, 215) or clear 6 Room 1 monsters first.")
            else:
                self._warp_party_inside(run, *run.cfg["room2_pos"], caller=sess)
                if "miniboss_spawned" not in run.flags:
                    run.flags.add("miniboss_spawned")
                    run.stage = 1
                    self._spawn_mob(run, run.cfg["miniboss"], 325, 275, track_wave=True)
                    self._spawn_group(run, run.cfg["guards"], 325, 275, 4, radius=7.0)
                    self._broadcast_chat(run.map_id, "[Rookie Maze] Room 2 entered! Defeat Fear Dark Zombie Boss and pull Lever (299, 206)!")
        elif nidx == 2602:  # Alexis (Room 2)
            _say(sess, "[Rookie Maze] Alexis: Defeat the Fear Dark Zombie Boss and pull Lever (299, 206) to unlock the Second Door!")
        elif nidx == 2614:  # Lever 2 (299, 206)
            run.flags.add("door2")
            self._set_objective(run, 11, 1)
            self._broadcast_chat(run.map_id, "[Rookie Maze] Lever 2 activated! The Second Door of Test (240, 273) is now open!")
        elif nidx in (2607, 2608):  # Second Door of Test
            if "door2" not in run.flags:
                _say(sess, "[Rookie Maze] The Second Door of Test is locked! Pull Lever (299, 206) first.")
            else:
                self._warp_party_inside(run, *run.cfg["room3_pos"], caller=sess)
                self._broadcast_chat(run.map_id, "[Rookie Maze] Room 3 entered! Pull Lever (154, 186) to unlock the Third Door of Test!")
        elif nidx == 2603:  # Benjamin (Room 3)
            _say(sess, "[Rookie Maze] Benjamin: Pull Lever (154, 186) to unlock the final Boss Chamber!")
        elif nidx == 2609:  # Lever Room Entrance
            self._warp_party_inside(run, *run.cfg["lever_room_pos"], caller=sess)
        elif nidx == 2610:  # Lever Room Exit
            self._warp_party_inside(run, *run.cfg["room3_pos"], caller=sess)
        elif nidx == 2615:  # Lever 3 (154, 186)
            run.flags.add("door3")
            self._broadcast_chat(run.map_id, "[Rookie Maze] Lever 3 activated! The Third Door of Test (16, 268) is now open!")
        elif nidx in (2611, 2612):  # Third Door of Test -> Final Boss!
            if "door3" not in run.flags:
                _say(sess, "[Rookie Maze] The Third Door of Test is locked! Pull Lever (154, 186) first.")
            else:
                self._warp_party_inside(run, *run.cfg["boss_room_pos"], caller=sess)
                if "boss_spawned" not in run.flags:
                    run.flags.add("boss_spawned")
                    run.stage = 2
                    self._spawn_mob(run, run.cfg["boss"], 36, 198, track_wave=True, is_boss=True)
                    self._spawn_group(run, run.cfg["guards"], 38, 198, 3, radius=6.0)
                    self._broadcast_chat(run.map_id, "[Rookie Maze] Final Boss Fear Cerberus Boss has appeared! Defeat it to conquer the maze!")
        elif nidx == 2604:  # Bernard (boss room exit)
            if run.cleared:
                self.exit_dungeon(sess, "[Rookie Maze] Bernard salutes your victory and returns you outside!")
            else:
                _say(sess, "[Rookie Maze] Bernard: Defeat Fear Cerberus Boss first to claim your reward!")

    def _menu_rookie_maze(self, sess, run, npc_oid, menu_idx):
        # Accept starting / closing Rookie Maze dialog
        if menu_idx == 10001:
            _say(sess, "[Rookie Maze] Begin the test! Clear the monsters and activate the 3 levers to reach the Final Boss.")

    # ---------- Family 4: The Temple of Nunvice interactions ----------
    def _click_nunvice(self, sess, run, nidx, oid):
        if nidx == 2800:  # Regena (entrance 453, 207)
            if run.cleared:
                self.exit_dungeon(sess, "[Nunvice] Regena guides you back to Requies Beach.")
            else:
                self._send_dialog(sess, oid, run.map_id, 10000)
                if "started" not in run.flags:
                    self._nunvice_start(run)
        elif nidx == 2801:  # Underground Monastery (290, 180)
            if "spider_lord_done" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 15000)
            else:
                self._warp_party_inside(run, 290, 150, caller=sess)
                if "monastery_spawned" not in run.flags:
                    run.flags.add("monastery_spawned")
                    self._spawn_mob(run, run.cfg["spider_queen"], 315, 140, track_wave=True)
                    self._spawn_group(run, [run.cfg["egg_mob"]], 315, 140, 4, radius=7.0, track_wave=True)
                    self._broadcast_chat(run.map_id, "[Nunvice] Underground Monastery entered! Destroy Spider Queen & 4 Eggs, then enter the Laboratory!")
        elif nidx == 2805:  # Sacrifice Chamber (346, 151)
            self._warp_party_inside(run, 346, 165, caller=sess)
        elif nidx == 2806:  # Sacrifice Chamber Exit
            self._warp_party_inside(run, 330, 150, caller=sess)
        elif nidx == 2807:  # Laboratory (353, 42)
            self._warp_party_inside(run, 360, 42, caller=sess)
            if "purkas_spawned" not in run.flags:
                run.flags.add("purkas_spawned")
                self._spawn_mob(run, run.cfg["purkas_mob"], 365, 50, track_wave=True)
                self._broadcast_chat(run.map_id, "[Nunvice] Laboratory entered! Defeat the guardian Purkas to unlock the Training Ground of Space!")
        elif nidx in (2808, 2809):  # Laboratory Exit / Monastery To Lobby
            self._warp_party_inside(run, 290, 186, caller=sess)
        elif nidx == 2802:  # Training Ground of Space (288, 235)
            if "purkas_done" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 27000)
            else:
                self._warp_party_inside(run, 288, 258, caller=sess)
                self._broadcast_chat(run.map_id, "[Nunvice] Examine the Training Stone (288, 268) to begin the trial!")
        elif nidx == 2810:  # Training Stone (288, 268)
            if "training_done" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 36000)
            elif "training_spawned" not in run.flags:
                run.flags.add("training_spawned")
                self._spawn_mob(run, run.cfg["time_stone"], 288, 276, track_wave=True)
                self._spawn_group(run, run.cfg["training_guards"], 288, 276, 4, radius=6.0, track_wave=True)
                self._broadcast_chat(run.map_id, "[Nunvice] Training Stone of Time & Guardians summoned! Destroy the Statue of Time!")
            else:
                _say(sess, "[Nunvice] Destroy the Statue of Time to complete your training!")
        elif nidx == 2811:  # Training Ground To Lobby
            self._warp_party_inside(run, 288, 228, caller=sess)
        elif nidx == 2803:  # Inner Part of Shrine (261, 208)
            if "training_done" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 39000)
            else:
                self._warp_party_inside(run, 230, 208, caller=sess)
                self._broadcast_chat(run.map_id, "[Nunvice] Inner Sanctum reached! Examine the Sealed Statue of Goddess (213, 208)!")
        elif nidx == 2813:  # Inner Part To Lobby
            self._warp_party_inside(run, 268, 208, caller=sess)
        elif nidx == 2812:  # Sealed Statue of Goddess (213, 208)
            if "boss_spawned" not in run.flags:
                run.flags.add("boss_spawned")
                self._set_objective(run, 15, 1)
                self._send_notice(run.map_id, 700, 3500)
                self._spawn_mob(run, run.cfg["seal_stone"], 155, 208, track_wave=True)
                self._spawn_mob(run, run.cfg["boss"], 140, 208, track_wave=True, is_boss=True)
                self._broadcast_chat(run.map_id, f"[Nunvice] The seal breaks! Destroy the Stone of Seal and defeat {data().monsters[run.cfg['boss']]['name']} near the Throne!")
            else:
                self._send_dialog(sess, oid, run.map_id, 43000)
        elif nidx == 2804:  # Throne of Goddess (129, 208)
            if run.cleared:
                self._send_dialog(sess, oid, run.map_id, 43100)
                self.exit_dungeon(sess, "[Nunvice] The Goddess's blessing returns you safely to Requies Beach!")
            elif "boss_done" in run.flags:
                self._complete_dungeon(run, (135, 208))
            else:
                _say(sess, "[Nunvice] Defeat the guardian of the Inner Sanctum first to claim the Goddess's reward!")

    def _nunvice_start(self, run):
        run.flags.add("started")
        run.stage = 1
        self._set_objective(run, 10, 1)
        self._send_notice(run.map_id, 8000, 3500)
        self._spawn_mob(run, run.cfg["spider_lord"], 324, 208, track_wave=True)
        self._spawn_group(run, [run.cfg["egg_mob"]], 324, 208, 4, radius=8.0, track_wave=True)
        self._broadcast_chat(run.map_id, "[Nunvice] Big Spider Lord has appeared in the Lobby (324, 208)! Defeat it to open the Underground Monastery!")

    def _menu_nunvice(self, sess, run, npc_oid, menu_idx):
        if menu_idx == 10001 and "started" not in run.flags:
            self._nunvice_start(run)
        elif menu_idx == 10002:
            self.exit_dungeon(sess, "[Nunvice] You leave the Temple of Nunvice.")

    # ---------- Family 5: Cave of Abyss / Guardian of the Seal interactions ----------
    def _click_abyss(self, sess, run, nidx, oid):
        if nidx == 2501:  # Gibeon (50, 36)
            if run.cleared:
                self.exit_dungeon(sess, "[Cave of Abyss] Gibeon returns you to Deneb with honor!")
            elif "started" not in run.flags:
                run.flags.add("started")
                run.stage = 1
                self._set_objective(run, 17, 1)
                self._spawn_group(run, run.cfg["entrance_guards"], 50, 120, 6, radius=10.0, track_wave=True)
                self._broadcast_chat(run.map_id, "[Cave of Abyss] Trial of the Seal begun! Defeat the 6 defiled guardians ahead to open the Sealed Gate (50, 210)!")
            else:
                _say(sess, "[Cave of Abyss] Proceed north to the Sealed Gate (50, 210)! Use .dg exit to leave anytime.")
        elif nidx in (2502, 2504):  # Sealed Gate (50, 210)
            if "entrance_done" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 13000)
            else:
                self._send_dialog(sess, oid, run.map_id, 12000)
        elif nidx == 2503:  # Cave of Abyss Gate (50, 245) -> warp to Tool Hall
            self._warp_party_inside(run, 229, 450, caller=sess)
            self._broadcast_chat(run.map_id, "[Cave of Abyss] Entered Tool Hall! Operate Lever (229, 486) to open the Door of Tribulation!")
        elif nidx in (2505, 2507):  # Door of Tools
            self._warp_party_inside(run, 229, 478, caller=sess)
        elif nidx == 2508:  # Lever (229, 486)
            if "tool_lever" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 16000)
            else:
                self._send_dialog(sess, oid, run.map_id, 15000)
        elif nidx in (2509, 2510):  # Door of Tribulation
            if "tool_lever" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 18000)
            else:
                self._warp_party_inside(run, 270, 415, caller=sess)
                self._broadcast_chat(run.map_id, "[Cave of Abyss] Inspect the Box of Tribulation (288, 422) to obtain the Key of Abyss & Stone of Tribulation!")
        elif nidx in (2511, 2512):  # Box of Tribulation
            if "got_key" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 21000)
            else:
                self._send_dialog(sess, oid, run.map_id, 22000)
        elif nidx in (2513, 2514):  # Door of Abyss (330, 347)
            if "got_key" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 25000)
            else:
                self._set_objective(run, 13, 1)
                self._warp_party_inside(run, 360, 347, caller=sess)
                self._broadcast_chat(run.map_id, "[Cave of Abyss] Door of Abyss opened! Pull Soul's Lever (443, 346) to gather souls!")
        elif nidx == 2515:  # Soul's Lever (443, 346)
            if "souls_spawned" not in run.flags:
                run.flags.add("souls_spawned")
                run.kills = 0
                self._send_counter(run.map_id, 2, 0)
                self._send_dialog(sess, oid, run.map_id, 26000)
                self._spawn_group(run, run.cfg["soul_mobs"], 405, 340, run.cfg["soul_goal"], radius=14.0, track_wave=True)
                self._broadcast_chat(run.map_id, f"[Cave of Abyss] Defeat {run.cfg['soul_goal']} Hell Guardians to fill the Stone of Tribulation!")
            else:
                _say(sess, f"[Cave of Abyss] Souls collected: {run.kills}/{run.cfg['soul_goal']}. Offer the filled stone at the Altar (312, 272)!")
        elif nidx == 2516:  # Altar of Tribulation (312, 272)
            if "got_key" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 30000)
            elif "souls_done" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 45000)
            elif "altar_done" in run.flags:
                self._send_dialog(sess, oid, run.map_id, 29000)
            else:
                self._send_dialog(sess, oid, run.map_id, 28000)
        elif nidx == 2517:  # Gate of Ptach (316, 216) -> Ptach's Sanctum!
            if "altar_done" not in run.flags:
                self._send_dialog(sess, oid, run.map_id, 31000)
            else:
                self._warp_party_inside(run, 287, 92, caller=sess)
                if "boss_spawned" not in run.flags:
                    run.flags.add("boss_spawned")
                    self._spawn_mob(run, run.cfg["boss"], 287, 115, track_wave=True, is_boss=True)
                    self._spawn_mob(run, run.cfg["boss_guard"], 280, 115, track_wave=True)
                    self._broadcast_chat(run.map_id, "[Cave of Abyss] Final Boss Ptach (Lv. 145) & Lord of the Seal have awakened!")
        elif nidx in (2518, 2519, 2520):  # Door of Ptach / Exit
            if run.cleared:
                self.exit_dungeon(sess, "[Cave of Abyss] You exit the Cave of Abyss victorious!")
            else:
                _say(sess, "[Cave of Abyss] Defeat Ptach first to open the exit door!")

    def _menu_abyss(self, sess, run, npc_oid, menu_idx):
        if menu_idx == 12001:
            self._warp_party_inside(run, 50, 235, caller=sess)
        elif menu_idx == 15001:
            run.flags.add("tool_lever")
            self._set_objective(run, 11, 1)
            self._broadcast_chat(run.map_id, "[Cave of Abyss] Door of Tribulation (237, 405) unlocked!")
        elif menu_idx in (22001, 23001):
            run.flags.add("got_key")
            self._set_objective(run, 14, 1)
            sess.give_item(I.new_item(6086))  # Key of Abyss
            self._broadcast_chat(run.map_id, "[Cave of Abyss] Obtained Key of Abyss & Stone of Tribulation! Open the Door of Abyss (330, 347)!")
        elif menu_idx == 28001:
            run.flags.add("altar_done")
            self._set_objective(run, 15, 1)
            self._broadcast_chat(run.map_id, "[Cave of Abyss] The Stone of Tribulation opens the Gate of Ptach (316, 216)!")

    # ---------- monster kill hook ----------
    def on_monster_killed(self, mp, m, killer):
        """Called by World whenever a monster dies on any map."""
        run = self.runs.get(mp.id)
        if not run:
            return
        run.wave_mobs.discard(m.oid)
        run.spawned_mobs.discard(m.oid)

        # Treasure box destroyed -> bonus loot!
        if m.oid in run.boxes:
            run.boxes.discard(m.oid)
            self._award_box_loot(run, m, killer)
            return

        if run.cleared:
            return

        fam = run.family
        # Final boss killed (universal check)
        if m.oid == run.boss_oid or m.idx == run.cfg.get("boss"):
            if fam == "nunvice":
                run.flags.add("boss_done")
                self._set_objective(run, 16, 1)
            self._complete_dungeon(run, (m.x, m.y))
            return

        if fam == "crevice":
            if run.stage > 0 and not run.wave_mobs:
                obj_idx = run.cfg["objectives"][min(run.stage - 1, len(run.cfg["objectives"]) - 1)]
                self._set_objective(run, obj_idx, 1)
                if run.stage >= len(run.cfg["waves"]):
                    self._complete_dungeon(run, run.cfg["arena_center"])
                else:
                    run.next_wave_at = time.monotonic() + 3.0
                    self._broadcast_chat(run.map_id, f"[Crevice {run.cfg['tier']}] Round {run.stage} cleared! Next round in 3 seconds...")

        elif fam == "crespo":
            if run.stage == 1 and "zombies_done" not in run.flags:
                run.kills += 1
                self._send_counter(run.map_id, 2, run.kills)
                if run.kills >= run.cfg["zombie_goal"] or not run.wave_mobs:
                    run.flags.add("zombies_done")
                    self._set_objective(run, 11, 1)
                    self._send_notice(run.map_id, 6600, 3500)
                    self._broadcast_chat(run.map_id, "[Crespo] Poison Zombies cleared! Pull Lever (344, 258) to proceed!")
            elif run.stage == 2 and "coffins_done" not in run.flags:
                run.kills += 1
                self._send_counter(run.map_id, 2, run.kills)
                if run.kills >= run.cfg["coffin_goal"] or not run.wave_mobs:
                    run.flags.add("coffins_done")
                    self._set_objective(run, 13, 1)
                    self._send_notice(run.map_id, 6800, 3500)
                    self._broadcast_chat(run.map_id, "[Crespo] Coffin Monsters cleared! Inspect the Corpse (316, 331) or pull Lever (209, 435) to warp to the Altar!")
            elif "lupains_spawned" in run.flags and "lupains_done" not in run.flags and m.idx == run.cfg["lupain_mob"]:
                run.kills += 1
                self._send_counter(run.map_id, 2, run.kills)
                if run.kills >= 4 or not run.wave_mobs:
                    run.flags.add("lupains_done")
                    self._set_objective(run, 14, 1)
                    self._send_notice(run.map_id, 6900, 3500)
                    self._broadcast_chat(run.map_id, "[Crespo] All 4 Dark Lupains defeated! Pull Lever (253, 242) to face the High Fallen Bishop!")
            elif m.idx == run.cfg["bishop_mob"] and "bishop_done" not in run.flags:
                run.flags.add("bishop_done")
                self._set_objective(run, 15, 1)
                self._send_notice(run.map_id, 600, 3500)
                self._broadcast_chat(run.map_id, "[Crespo] High Fallen Bishop defeated! Click Lever (253, 242) to warp to the Chamber of Treasure, then pull Lever (218, 85)!")

        elif fam == "rookie_maze":
            if run.stage == 0 and "door1" not in run.flags:
                run.kills += 1
                if run.kills >= 6:
                    run.flags.add("door1")
                    self._set_objective(run, 10, 1)
                    self._broadcast_chat(run.map_id, "[Rookie Maze] Room 1 monsters cleared! The First Door of Test (395, 279) is now open!")
            elif m.idx == run.cfg["miniboss"] and "door2" not in run.flags:
                run.flags.add("door2")
                self._set_objective(run, 11, 1)
                self._broadcast_chat(run.map_id, "[Rookie Maze] Fear Dark Zombie Boss defeated! The Second Door of Test (240, 273) is now open!")

        elif fam == "nunvice":
            if m.idx == run.cfg["spider_lord"] and "spider_lord_done" not in run.flags:
                run.flags.add("spider_lord_done")
                self._set_objective(run, 11, 1)
                self._broadcast_chat(run.map_id, "[Nunvice] Big Spider Lord defeated! Enter the Underground Monastery (290, 180)!")
            elif m.idx == run.cfg["spider_queen"] and "eggs_done" not in run.flags:
                run.flags.add("eggs_done")
                self._send_notice(run.map_id, 3100, 3500)
                if killer and killer.ch:
                    killer.give_item(I.new_item(6100))  # Relic[Fang]
                self._broadcast_chat(run.map_id, "[Nunvice] Spider Queen defeated & Sign of Vassago engraved! Enter the Laboratory (353, 42)!")
            elif m.idx == run.cfg["purkas_mob"] and "purkas_done" not in run.flags:
                run.flags.add("purkas_done")
                self._set_objective(run, 12, 1)
                self._send_notice(run.map_id, 3200, 3500)
                if killer and killer.ch:
                    killer.give_item(I.new_item(6101))  # Relic[Thread]
                self._broadcast_chat(run.map_id, "[Nunvice] Purkas defeated! Return to Lobby and enter Training Ground of Space (288, 235)!")
            elif m.idx == run.cfg["time_stone"] and "training_done" not in run.flags:
                run.flags.add("training_done")
                self._set_objective(run, 13, 1)
                self._set_objective(run, 14, 1)
                self._send_notice(run.map_id, 400, 3500)
                if killer and killer.ch:
                    killer.give_item(I.new_item(6102))  # Relic[Gem]
                self._broadcast_chat(run.map_id, "[Nunvice] Training Stone of Time destroyed! Return to Lobby and enter the Inner Part of Shrine (261, 208)!")

        elif fam == "abyss":
            if run.stage == 1 and "entrance_done" not in run.flags and not run.wave_mobs:
                run.flags.add("entrance_done")
                self._set_objective(run, 10, 1)
                self._broadcast_chat(run.map_id, "[Cave of Abyss] Entrance guardians defeated! Click the Sealed Gate (50, 210) to advance!")
            elif "souls_spawned" in run.flags and "souls_done" not in run.flags:
                run.kills += 1
                self._send_counter(run.map_id, 2, run.kills)
                if run.kills >= run.cfg["soul_goal"] or not run.wave_mobs:
                    run.flags.add("souls_done")
                    self._set_objective(run, 18, 1)
                    self._broadcast_chat(run.map_id, "[Cave of Abyss] 50 souls sealed in the Stone of Tribulation! Offer it at the Altar (312, 272)!")

    # ---------- GM / testing helpers ----------
    def advance_stage(self, sess):
        """GM helper (.dg next): unlocks the next puzzle step / wave in the current dungeon."""
        ch = sess.ch
        if not ch or ch["map"] not in self.runs:
            return "You are not inside an active dungeon."
        run = self.runs[ch["map"]]
        if run.cleared:
            return "This dungeon is already cleared."
        fam = run.family
        if fam == "crevice":
            self._crevice_start_round(run, run.stage)
            return f"Started Round {run.stage} of {run.cfg['name']}."
        if fam == "crespo":
            if "lever1" not in run.flags:
                self._menu_crespo(sess, run, 0, 11001)
                return "Crespo Stage 1: Gate 1 opened & Poison Zombies summoned."
            if "zombies_done" not in run.flags:
                run.flags.add("zombies_done")
                self._set_objective(run, 11, 1)
                return "Crespo Stage 2: Poison Zombies marked done; Lever 2 unlocked."
            if "coffins_done" not in run.flags:
                run.flags.update(("lever2", "lever3", "lever4", "coffins_done"))
                self._set_objective(run, 13, 1)
                return "Crespo Stage 3: Coffins cleared; Lever 5 (Altar warp) unlocked."
            if "lupains_done" not in run.flags:
                run.flags.update(("lever5", "lupains_spawned", "lupains_done", "altar_opened"))
                self._set_objective(run, 12, 1)
                self._set_objective(run, 14, 1)
                return "Crespo Stage 4: Ritual of Altar completed; High Fallen Bishop ready."
            if "bishop_done" not in run.flags:
                run.flags.update(("bishop_spawned", "bishop_done"))
                self._set_objective(run, 15, 1)
                return "Crespo Stage 5: High Fallen Bishop cleared; Chamber of Treasure unlocked."
            self._menu_crespo(sess, run, 0, 29001)
            return "Crespo Final Stage: Laiden summoned in Chamber of Treasure!"
        if fam == "rookie_maze":
            if "door1" not in run.flags:
                run.flags.add("door1"); self._set_objective(run, 10, 1)
                return "Rookie Maze: First Door of Test unlocked."
            if "door2" not in run.flags:
                run.flags.add("door2"); self._set_objective(run, 11, 1)
                return "Rookie Maze: Second Door of Test unlocked."
            run.flags.add("door3")
            return "Rookie Maze: Third Door of Test unlocked — enter Boss Chamber!"
        if fam == "nunvice":
            if "started" not in run.flags:
                self._nunvice_start(run)
                return "Nunvice: Lobby guardians & Big Spider Lord summoned."
            if "spider_lord_done" not in run.flags:
                run.flags.add("spider_lord_done"); self._set_objective(run, 11, 1)
                return "Nunvice: Underground Monastery unlocked."
            if "purkas_done" not in run.flags:
                run.flags.update(("eggs_done", "purkas_done")); self._set_objective(run, 12, 1)
                return "Nunvice: Training Ground of Space unlocked."
            if "training_done" not in run.flags:
                run.flags.add("training_done"); self._set_objective(run, 13, 1); self._set_objective(run, 14, 1)
                return "Nunvice: Inner Sanctum unlocked."
            return self.summon_boss(sess)
        if fam == "abyss":
            if "entrance_done" not in run.flags:
                run.flags.update(("started", "entrance_done")); self._set_objective(run, 17, 1); self._set_objective(run, 10, 1)
                return "Cave of Abyss: Sealed Gate unlocked."
            if "altar_done" not in run.flags:
                run.flags.update(("tool_lever", "got_key", "souls_spawned", "souls_done", "altar_done"))
                for o in (11, 13, 14, 18, 15):
                    self._set_objective(run, o, 1)
                return "Cave of Abyss: Gate of Ptach unlocked!"
            return self.summon_boss(sess)
        return "Advanced."

    def summon_boss(self, sess):
        """GM helper (.dg boss): summons the current dungeon's final boss right in front of the player."""
        ch = sess.ch
        if not ch or ch["map"] not in self.runs:
            return "You are not inside an active dungeon."
        run = self.runs[ch["map"]]
        px, py = sess.pos
        m = self._spawn_mob(run, run.cfg["boss"], px + 4.0, py, track_wave=True, is_boss=True)
        if not m:
            return "Failed to summon boss."
        run.flags.add("boss_spawned")
        self._broadcast_chat(run.map_id, f"[Dungeon] Final Boss {m.st['name']} has been summoned!")
        return f"Summoned {m.st['name']} (oid {m.oid:08x}) near you."

    # ---------- periodic tick ----------
    # ---------- doors ----------
    def npc_hidden(self, map_id, oid):
        run = self.runs.get(map_id)
        return bool(run and oid in run.hidden_npcs)

    def _door_tick(self, run, players, now):
        """Open doors whose unlock flag is set (hide the door NPCs everywhere on the map) and carry players who
        walk up to an opened doorway through it."""
        rules = DOOR_RULES.get(run.family)
        if not rules:
            return
        mp = self.world.map(run.map_id)
        for key, flag, dest in rules:
            if flag not in run.flags:
                continue
            doors = [(oid, n) for oid, n in mp.npcs.items() if n["idx"] in key]
            if key not in run.opened_doors:
                run.opened_doors.add(key)
                for oid, _n in doors:
                    run.hidden_npcs.add(oid)
                    for p in players:
                        p.send(0x50d0005, struct.pack("<I", oid))
                self._broadcast_chat(run.map_id, f"[Dungeon] The {DOOR_NAMES.get(key, 'door')} is open! Walk through it.")
                log.info("run %d: door %s opened (%s)", run.map_id, key, flag)
            for p in players:
                if p.dead or now < getattr(p, "door_cooldown", 0) or now < getattr(p, "hold_until", 0):
                    continue
                px, py = p.pos
                for oid, n in doors:
                    if (px - n["x"]) ** 2 + (py - n["y"]) ** 2 <= DOOR_REACH ** 2:
                        p.door_cooldown = now + 4.0
                        if dest:
                            p.warp(run.map_id, *dest)
                            self._send_hud_init(p, run)
                        else:
                            self._click_door(p, run, n["idx"], oid)
                        break

    def _click_door(self, sess, run, nidx, oid):
        fam = run.family
        if fam == "abyss":
            self._click_abyss(sess, run, nidx, oid)
        elif fam == "rookie_maze":
            self._click_rookie_maze(sess, run, nidx, oid)
        elif fam == "nunvice":
            self._click_nunvice(sess, run, nidx, oid)

    def tick(self, now):
        for mid, run in list(self.runs.items()):
            players = self.world.players_on(mid)
            if not players:
                if now - run.started_at > 15.0:
                    self._despawn_run_mobs(run)
                    del self.runs[mid]
                continue
            self._door_tick(run, players, now)

            # Crevice auto-start or inter-wave spawn
            if run.family == "crevice" and not run.cleared:
                if run.auto_start_at > 0 and now >= run.auto_start_at and run.stage == 0:
                    self._crevice_start_round(run, 0)
                elif run.next_wave_at > 0 and now >= run.next_wave_at:
                    self._crevice_start_round(run, run.stage)

            # Clear loot timer expired -> exit players safely
            if run.close_at > 0 and now >= run.close_at:
                for p in list(players):
                    self.exit_dungeon(p, f"[Dungeon] {run.cfg['name']} has closed. Thanks for playing!")
                continue

            # Overall time limit expired
            if not run.cleared and now >= run.expires_at:
                for p in list(players):
                    self.exit_dungeon(p, f"[Dungeon] Time limit expired for {run.cfg['name']}!")

    # ---------- Control Panel / GM status ----------
    def status(self):
        active = []
        for mid, run in sorted(self.runs.items()):
            players = self.world.players_on(mid)
            active.append({
                "map_id": mid,
                "name": run.cfg["name"],
                "family": run.family,
                "tier": run.cfg["tier"],
                "stage": run.stage,
                "cleared": run.cleared,
                "players": [p.ch["name"] for p in players if p.ch],
                "alive_wave_mobs": len(run.wave_mobs),
                "boxes": len(run.boxes),
                "remaining_s": int(run.remaining_ms() / 1000),
                "objectives_done": sum(1 for v in run.objectives.values() if v),
                "objectives_total": len(run.objectives),
            })
        return {
            "total_dungeons": len(DUNGEON_DEFS),
            "total_clears": self.total_clears,
            "active_count": len(active),
            "active_runs": active,
            "catalog": [
                {"map_id": mid, "name": c["name"], "family": c["family"], "tier": c["tier"],
                 "rec_lv": c["rec_lv"], "entry_npc": c["entry_npc"]}
                for mid, c in sorted(DUNGEON_DEFS.items())
            ],
        }


class DungeonMixin:
    """Mixed into GameSession: handles C->S 0x5260003 / 0x526000d / 0x5260010 and JobType 19/31/34/39."""

    MOD_HANDLERS = {
        0x5260003: "on_dungeon_dialog_menu",
        0x526000d: "on_dungeon_enter_confirm",
        0x5260010: "on_dungeon_enter_cancel",
    }
    MOD_NAMES = {
        0x5260000: "DUNGEON_INIT_HUD",
        0x5260002: "DUNGEON_DIALOG",
        0x5260003: "DUNGEON_DIALOG_PICK",
        0x5260004: "DUNGEON_COUNTER",
        0x5260005: "DUNGEON_OBJECTIVE",
        0x5260007: "DUNGEON_TIMER",
        0x5260009: "DUNGEON_NOTICE",
        0x526000b: "DUNGEON_EXIT_HUD",
        0x526000c: "DUNGEON_ENTER_POPUP",
        0x526000d: "DUNGEON_ENTER_YES",
        0x526000e: "DUNGEON_ENTER_RESULT",
        0x5260010: "DUNGEON_ENTER_NO",
        0x5260011: "DUNGEON_UI_RELEASE",
    }

    def open_dungeon_job(self, npc, jt, ji):
        dg = getattr(getattr(self, "server", None), "dungeons", None)
        if not dg:
            self.release_dialog()
            return
        if jt in DUNGEON_ENTRY_JOBS:
            dg.request_entry_popup(self, ji, npc_oid=npc["oid"] if npc else 0)
        elif jt in DUNGEON_OBJECT_JOBS:
            dg.on_object_click(self, npc, jt, ji)
        else:
            self.release_dialog()

    async def on_dungeon_enter_confirm(self, p, f8):
        """C->S 0x526000d: {u16 map_id, u16 pad, u32 token}."""
        if not self.ch or len(p) < 2:
            return
        map_id = struct.unpack_from("<H", p, 0)[0]
        dg = getattr(getattr(self, "server", None), "dungeons", None)
        if dg:
            dg.confirm_entry(self, map_id)

    async def on_dungeon_enter_cancel(self, p, f8):
        """C->S 0x5260010: empty."""
        dg = getattr(getattr(self, "server", None), "dungeons", None)
        if dg:
            dg.cancel_entry(self)
        else:
            self.send(0x5260011, bytes(16))

    async def on_dungeon_dialog_menu(self, p, f8):
        """C->S 0x5260003: {u32 npc_oid, u16 map_id, u16 menu_idx}."""
        if not self.ch or len(p) < 8:
            return
        npc_oid, map_id, menu_idx = struct.unpack_from("<IHH", p, 0)
        dg = getattr(getattr(self, "server", None), "dungeons", None)
        if dg:
            dg.on_dialog_menu(self, npc_oid, map_id, menu_idx)
