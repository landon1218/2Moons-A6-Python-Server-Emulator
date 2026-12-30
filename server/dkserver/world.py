"""World state + game-server session.

Enter-game flow (client command queue built by FUN_004f7660 when "Connect" is pressed):
  login conn : CHECKOUT 0x3010000 -> 0x3010001                      (login.py on_checkout)
               CHANGESTATE(game conn), DISCONNECT login, CONNECT channellist.csv ip:port
  game conn  : handshake 0x20080/81/82 (net.py)
               LOCK 0x4000000 -> 0x4000002 LOCKACKSTART, PC records (0x2040000 LoadInfo, 0x2040001 LoadSuit,
                                 0x2060002 name), 0x4000003 LOCKACKEND        (this file, on_lock)
               WAITENTER: waits for 0x50d0007 (enter OK) -> client sends 0x9020000, preloads the map,
                          switches to SceneGame2.  (0x4000008 instead = "waiting in queue" window)

In game (see PROTOCOL.md "In-game"):
  * Every MoveInfo carries a timestamp on the CLIENT clock (== our now_ms(), synced by the handshake).
    The client queues it on the actor's timeline; a wrong clock = the update never plays.
  * Monsters: 0x5040000 appear; 0x50d0000 move/stand/attack; 0x6000100 damage (target MoveInfo: only STAND/MOVE fit, see
    DAMAGE_MI_SAFE / continue_mi);
    0x6000005 kill (state 8 = DEAD -> death anim). Send movement only when its state/destination changes:
    repeatedly restarting the same MoveInfo prevents the client's animation from advancing.
  * EXP: 0x5090004 +0x10 u32 gained -> the client adds it and levels up by itself (pc/exp.csv); we mirror it.
"""
import asyncio, logging, math, random, struct, time
from .net import Session, now_ms
from .proto import cstr
from . import pcdata
from .gamedata import data, monster_action_s, monster_attack_info
from . import gamedata as GD
from . import items as I
from . import moreitems
from .inventory import InventoryMixin, stow_cursor
from . import skilleffects as SE
from . import transup as TU
from . import conditions as CO
from . import combat as CB
from . import party as PA
from . import duel as DU
from . import grades as GRD
from . import shield as SH
from . import quests as QM
from . import questdata as QD
from . import upgrade as UP
from . import options as OP
from . import seal as SL
from . import socketing as SK
from . import dshop as DS
from . import market as MK
from . import trade as TRD
from .quicksell import QuickSellMixin
from .quickstore import QuickStoreMixin
from . import vehicle as VH
from . import walk as WK
from . import pets as PT
from . import guild as GL
from . import servants as SV
from . import cashitems as CI
from . import events as EV
from . import seasonmaps, clientsync as CSY
from . import deadfront as DF
from . import dungeons as DG
from . import messenger as MSN
from . import fishing as FS
from . import gates
from . import rebirth as RB, auction as AH, mail as ML, square as SQ, specialshop as SP, siege as SG, colosseum as CL, partypvp as PP
from . import variants as VR
from . import namedisplay as ND, monsterpoints as MPT
from .clientsync import ClientSyncMixin
from .voice import VoiceMixin
from . import gearrolls as GR
from .variants import VARIANTS

# ---------- animation style learned from the client ----------
# The client picks a character's animation Style (MoveInfo +0x0a, look_record +0x30) from its weapons itself and reports it in every
# MOVE.  The server needs it for pc_appear before that player has moved (login, warp) and after a change of weapons.  These are the
# answers of the client's own GetStyle (0x61afa0) for every weapon code, printed by tools/style_table.py; 1 = bare hands.
STYLE_LONE = {0: 2, 1: 3, 2: 4, 3: 4, 4: 5, 5: 6, 6: 12, 7: 19, 8: 13, 9: 20, 10: 7, 11: 8, 12: 9, 13: 11, 14: 14, 17: 21, 18: 22, 19: 23,
              20: 24, 21: 26, 22: 25, 23: 29, 24: 30, 25: 31, 26: 32, 27: 33, 28: 34}
STYLE_PAIR = {(0, 14): 15, (1, 14): 16, (6, 14): 17, (8, 14): 18, (21, 22): 27, (0, 21): 28,
              **{(a, b): 10 for a in (1, 6, 8) for b in (1, 6, 8)}}


def weapon_style(codes):
    """Style of the weapon codes (itemweapon Code) in the hands; arrows and bolts do not count."""
    codes = sorted(c for c in codes if c not in (15, 16))
    return STYLE_PAIR.get(tuple(codes), 1) if len(codes) == 2 else STYLE_LONE.get(codes[0], 1) if codes else 1

log = logging.getLogger("world")
NO_LABEL_JOBS = {12}   # npc.csv job types the client has no menu text for ("200, 12" on 16 merchants) and that do nothing

ST_STAND, ST_MOVE, ST_ATTACK, ST_DEFEAT, ST_DEAD, ST_REVIVE = 1, 2, 6, 7, 8, 11
CHARGED = 1212           # C'est La Vie: not again for 40 seconds (SKILL_USE_CHARGE_SKILL)
ST_SKILL = 10           # Skill@State@Action (factory 0x5f6xxx registers id 10)
VIEW = 32.0          # tiles: monsters/NPCs within this distance are sent to the client
SAVE_EVERY = 1.0     # seconds between two commits of everything that was saved meanwhile (db.py)
NEXT = 0.19          # seconds: a walk that ends sooner than this ends before the next tick
MON_STYLE = 0        # MoveInfo +0x0a animation style for monsters (see moveinfo)
MON_BASE = 0x10000   # object ids for monsters (player ids are db ids, from db.CHAR_BASE)
NPC_BASE = 0x8000000

SHADOW_VARIANT_ID = 9
SHADOW_AKRIS_IDX = 3990
SHADOW_AKRIS_SCALE = 2.1


def moveinfo(x, y, st, d=0, ahead=60, speed=0.0, run=0, action_ms=None, style=1, combo=0, flags=0):
    """Return a 25-byte buffer containing a state-specific MoveInfo.

    The common 12-byte prefix is time, x/y*128, direction, flags and state. The
    suffix is NOT interchangeable between states (original-client action methods):
      * MOVE (0x5446b0): direction/run at 12/13 and movement speed*128 at 14.
      * ATTACK (0x544a90): animation rate*128 at 12, combo at 14, end time at 15.
      * DEFEAT (0x544e30): three action bytes at 12, animation rate*128 at 15,
        and end time at 17.
      * REVIVE (0x544c50): u8 variant at 12 (2 = the alternate REVIVE motion 1), end time at 13.

    +0x0a is the animation STYLE: with the action and motion index it selects a row of the actor's
    data/share/action/*.act.<idx>.csv. Every monster table has Style 0 only; players use 1 (weapon styles).
    Style 1 on a monster found no animation: no walk cycle (monsters glided/teleported), no swing, no death.

    Timed actions need both a nonzero rate and a real end timestamp. Sending the
    MOVE suffix for attacks/hits leaves those fields zero and wedges the client's
    action timeline. `action_ms` defaults to a short normal attack/hit reaction.
    """
    t = (now_ms() + ahead) & 0xFFFFFFFF
    b = struct.pack("<IHHBBBB", t, int(x * 128) & 0xFFFF, int(y * 128) & 0xFFFF, d & 0xFF, flags & 0xFF, style & 0xFF, st)
    if st in (ST_ATTACK, ST_DEFEAT):
        duration = (600 if st == ST_ATTACK else 350) if action_ms is None else max(1, int(action_ms))
        end = (t + duration) & 0xFFFFFFFF
        rate = max(1, min(0xFFFF, int(round((speed or 1.0) * 128))))
        if st == ST_ATTACK:
            b += struct.pack("<HBI", rate, combo & 0xFF, end)   # 19 bytes; combo = ATTACK action index
        else:
            b += bytes(3) + struct.pack("<HI", rate, end)  # 21 bytes
    elif st == ST_REVIVE:
        end = (t + (3000 if action_ms is None else max(1, int(action_ms)))) & 0xFFFFFFFF
        b += struct.pack("<BI", 0, end)                   # 17 bytes
    else:
        b += struct.pack("<BBH", d & 0xFF, run, int(speed * 128) & 0xFFFF)
    return b + bytes(25 - len(b))


# 0x6000100 (damage) carries only the first 20 bytes of the target's MoveInfo, and the client (0x535b40)
# applies it to the target like a move. Verified live with Frida (2026-12-07):
#   * local player target: bytes 0..19 arrive, byte 20+ is client stack garbage;
#   * monster target: only bytes 0..16 survive (17/18 come back changed).
# DEFEAT keeps its end time at +0x11..+0x14 and ATTACK at +0x0f..+0x12, so both get a garbage end time:
# every hit queued a "hit reaction" lasting ~ -134,217,378 ms, which froze the victim's action timeline
# (the player could not move; monsters stood still while still dealing damage). STAND (12 bytes) and
# MOVE (16 bytes) are the only states that fit. DEFEAT sent through 0x50d0000 is ignored by the client,
# so there is no separate hit flinch: the damage MoveInfo just continues what the target was doing
# (see continue_mi).
DAMAGE_MI_SAFE = (ST_STAND, ST_MOVE)


def mi_position(mi, now=None, cap_s=10.0):
    """Where an actor is now according to its MoveInfo: MOVE starts at (x, y) and walks along heading +0x0c
    at speed +0x0e (client 0x5446b0); any other state stays at (x, y)."""
    t0, x0, y0 = struct.unpack_from("<IHH", mi, 0)
    x, y = x0 / 128.0, y0 / 128.0
    if mi[11] != ST_MOVE:
        return x, y
    age = ((now_ms() if now is None else now) - t0) & 0xFFFFFFFF
    el = 0.0 if age & 0x80000000 else min(cap_s, age / 1000.0)
    dist = struct.unpack_from("<H", mi, 14)[0] / 128.0 * el
    a = mi[12] / 256.0 * 2 * math.pi                  # inverse of dir_byte: atan2(-dx, -dy)
    return x - math.sin(a) * dist, y - math.cos(a) * dist


def continue_mi(last, x, y, d=0, ahead=60, extrapolate=False, style=1):
    """20-byte damage MoveInfo that keeps the target doing what it was doing.

    `last` = the target's last 25-byte MoveInfo (client clock) or None; (x, y) = its current position.
      MOVE   -> the same heading/run/speed re-started from the current position: a chase/run goes on.
                extrapolate=True (players): the server only knows where the move started, so the
                current position is start + heading * speed * elapsed.
      ATTACK -> STAND stamped at the swing's end time (the client clamps it to now+300 ms), so the swing
                animation plays out instead of being cut off by the hit.
      other  -> STAND where it is."""
    now = now_ms()
    if last and len(last) >= 19:
        st = last[11]
        if st == ST_MOVE:
            speed = struct.unpack_from("<H", last, 14)[0] / 128.0
            if extrapolate:
                x, y = mi_position(last, now)
            return moveinfo(x, y, ST_MOVE, last[12], ahead=ahead, speed=speed, run=last[13], style=last[10])[:20]
        if st == ST_ATTACK:
            end = struct.unpack_from("<I", last, 15)[0]
            if 0 < (end - now) & 0xFFFFFFFF < 5000:
                return moveinfo(x, y, ST_STAND, last[8], ahead=((end - now) & 0xFFFFFFFF), style=last[10])[:20]
    return moveinfo(x, y, ST_STAND, d, ahead=ahead, style=last[10] if last else style)[:20]


def dir_byte(dx, dy):
    """Heading byte from a movement vector (derived from client move packets: atan2(-dx, -dy))."""
    return int(round(math.atan2(-dx, -dy) / (2 * math.pi) * 256)) & 0xFF


DCOIN_KILL_MAX_BELOW = 8          # 1 D-coin per kill unless the mob is 9+ levels below (green name)


HP_TOP = 2_000_000_000            # HP and MP travel as i32


HUNTERS = {}           # character or servant id -> the monsters after it (kept by Monster.target)
SLICE = 0.004          # seconds the world computes at a stretch before it looks at the network again (World.tick_loop)


class Monster:
    APPEAR = 0x5040000
    brick = False                  # doors and walls of dungeons (instances.Brick)
    guard = False                  # guards of Genoa Castle (siege.py)
    __slots__ = ("oid", "idx", "st", "variant", "variant_id", "scale", "map", "x", "y", "sx", "sy", "hp", "dead",
                 "respawn_s", "respawn_at", "_target", "next_atk", "atk_end", "last_move_sent", "last_pace", "dir",
                 "moving", "known", "last_hit", "dest", "next_wander", "variant_drops", "exp_mult", "last_mi",
                 "corpse_at", "dest_speed", "returning", "move_dir", "statuses", "dot_owner", "team", "_next_dot",
                 "slept", "stacks", "way", "stuck", "ahead")

    def __init__(self, oid, idx, map_id, x, y, respawn_s, variant=None):
        self.oid, self.idx, self.map = oid, idx, map_id
        base = data().monsters.get(idx) or data().sentries[idx]
        self.variant = variant
        self.variant_id = 0
        self.scale = 1.0
        self.variant_drops = []
        self.exp_mult = 1.0
        if variant and variant in VARIANTS:
            v = VARIANTS[variant]
            self.variant_id = v["id"]
            self.scale = float(v.get("scale", 1.0))
            self.variant_drops = list(v.get("drops", []))
            self.exp_mult = v["exp"]
            st = dict(base)
            st["hp"] = min(HP_TOP, max(1, int(base["hp"] * v["hp"])))
            st["atk_min"] = max(1, int(base["atk_min"] * v["atk"]))
            st["atk_max"] = max(st["atk_min"], int(base["atk_max"] * v["atk"]))
            if base.get("kinds"):
                st["kinds"] = [dict(k, min=max(1, int(k["min"] * v["atk"])) if k.get("min") else 0, abs=[int(a * v["atk"]) for a in k.get("abs", (0, 0))],
                                    max=max(1, int(k["max"] * v["atk"])) if k.get("max") else 0) for k in base["kinds"]]
            st["def_min"] = int(base["def_min"] * v.get("def", 1.0))
            st["def_max"] = int(base["def_max"] * v.get("def", 1.0))
            st["run"] = base["run"] * v.get("speed", 1.0)
            st["walk"] = base["walk"] * v.get("speed", 1.0)
            self.st = st
        else:
            self.st = base
        self.x, self.y, self.sx, self.sy = x, y, x, y
        self.hp = self.st["hp"]
        self.dead = False
        self.respawn_s, self.respawn_at = respawn_s, 0
        self.target = None
        self.next_atk = 0
        self.atk_end = 0.0
        self.last_move_sent = 0
        self.last_pace = 1.0
        self.dir = random.randrange(256)
        self.moving = False
        self.last_hit = 0
        self.dest = None
        self.way = None              # walk.Way round an obstacle
        self.stuck = 0.0             # since when it cannot reach its target
        self.ahead = 0.0             # seconds of the next tick the queued action has walked already
        self.next_wander = time.monotonic() + random.uniform(1, 8)
        self.last_mi = None          # last MoveInfo queued on the client (25 bytes); see continue_mi
        self.corpse_at = 0           # monotonic time to remove the corpse from clients
        self.dest_speed = 0.0        # speed of the current wander / walk-home errand
        self.returning = False       # lost its target: walking back to the spawn point, ignores players
        self.move_dir = None         # heading of the MOVE currently playing on the client
        self.statuses = {}           # debuffs from skills (conditions.put_monster)
        self.dot_owner = None
        self.stacks = None
        self._next_dot = 0.0         # next poison / bleed tick
        self.slept = {}              # status -> when it put the monster to sleep (conditions.slept)
        self.team = 0                # guard stones of the DK Square: the army they belong to (square.py); they never act

    @property
    def target(self):
        """Who it is after (a character or servant id) or None."""
        return self._target

    @target.setter
    def target(self, cid):
        old = getattr(self, "_target", None)
        if old:
            pack = HUNTERS.get(old)
            if pack: pack.discard(self)
            if not pack: HUNTERS.pop(old, None)
        self._target = cid
        if cid: HUNTERS.setdefault(cid, set()).add(self)

    def appear(self):
        # payload +0x06 (u16): variant_id (1..9); +0x0c (f32): engine field (must stay 0.0);
        # +0x10..+0x28: MoveInfo (25B, padded to 28B); +0x2c (f32): visual scale; +0x30..+0x37: 8 body effects (variants.aura)
        return struct.pack("<IHHif", self.oid, self.idx, self.variant_id & 0xFFFF, self.hp, 0.0) + \
            moveinfo(self.x, self.y, ST_STAND, self.dir, ahead=0, style=MON_STYLE)[:12] + \
            bytes(16) + struct.pack("<f", float(self.scale)) + VR.aura(self.variant)

    def resume_move(self):
        """0x50d0000 payload that continues a walk / chase / leash run for a client that only now got the spawn
        (or None when the monster stands). The spawn record places the actor STANDING; without this the new
        viewer saw it frozen while the server kept moving it, and the next action (STAND at the destination,
        or a re-steer) snapped it across the gap: "mobs teleport when they come into view"."""
        if self.dead or not self.moving or not self.last_mi or self.last_mi[11] != ST_MOVE:
            return None
        speed = struct.unpack_from("<H", self.last_mi, 14)[0] / 128.0
        # wander / leash runs go straight to m.dest along m.dir; a chase updates m.dir every AI tick.
        # ahead=50 ensures ST_MOVE sorts strictly after MON_APPEAR's ST_STAND (ahead=0) on the timeline.
        mi = moveinfo(self.x, self.y, ST_MOVE, self.dir, ahead=50, speed=speed, run=self.last_mi[13], style=MON_STYLE)
        return struct.pack("<I", self.oid) + mi + bytes(3)


class MapState:
    def __init__(self, world, map_id):
        self.id = map_id
        self.awake = False        # a player was here at the last tick
        self.zones = None         # during a tick: {square of VIEW tiles: the players who may be near somebody in it} (World.zones)
        self.monsters = {}
        self.npcs = {}
        self.ground = {}          # oid -> dict(kind="item"|"money", item / amount, x, y, expires, owner, dropped_at)
        self.portals = {}         # oid -> dict(oid, owner_id, owner_name, map, x, y, dir, dest_map, dest_x, dest_y, town_map, created_ms, expires_at)
        self.spawn_points = data().spawns(map_id)
        for i, (idx, rs, x, y) in enumerate(self.spawn_points):
            variant = VR.roll(idx)
            m = Monster(world.new_oid(), idx, map_id, x, y, rs, variant)
            self.monsters[m.oid] = m
            if variant:
                log.info("map %d: variant %s monster idx=%d at (%.1f,%.1f)", map_id, variant, idx, x, y)
        for i, n in enumerate(data().npcs(map_id)):
            oid = NPC_BASE + map_id * 0x1000 + i
            self.npcs[oid] = dict(n, oid=oid)
        log.info("map %d: %d monsters, %d npcs", map_id, len(self.monsters), len(self.npcs))


# Client CNormalAttack::Execute (0x4ee6e0 -> 0x51f200 -> 0x51f4a0 -> 0x51f2c0 -> 0x51f510)
# treats a target as in range when dist < weapon_range + actor_width + 1.0f (DAT_0099d040 = 1.0f).
# Monsters copy monster.csv column 187 (Width, 0..4) into actor state +0x38 (0x5152e0 -> 0x522920);
# PCs keep 0.0f (0x527ef0). The client then plays ~261 ms of bow draw wind-up (0x508450) before
# sending 0x6020001 (0x5177c0) without re-checking distance, during which a moving target can move
# further away on the server's 200 ms tick.
TARGET_HIT_PAD = 1.0
ATTACK_WINDUP_SLACK = 1.5


def attack_max_range(reach, target=None):
    st = getattr(target, "st", None)
    width = st.get("width", 0.0) if isinstance(st, dict) else 0.0
    return max(reach, 12) + width + TARGET_HIT_PAD + ATTACK_WINDUP_SLACK


class World(SV.ServantWorldMixin):
    shield_all = False                   # monsters go straight for the HP; only PvP hits the shield (config "shield_vs_monsters", shield.py)
    max_mob_aggro = 6                    # default max monsters that can follow one player at once (config "max_mob_aggro" + AI_PROVOKE)
    mob_chase_range = 45.0               # tiles between a monster and its target at which it gives up (config "mob_chase_range")
    def __init__(self, cfg):
        from .db import DB
        self.cfg = cfg
        self.db = DB(cfg["db_path"]) if cfg.get("db_path") else DB()
        self.pending_logins = {}     # user(lower) -> account id      (set by login)
        self.pending_checkout = {}   # account id -> character id     (set by CHECKOUT)
        self.players = {}            # char id -> GameSession
        self.servants = {}           # object id -> servants.Servant (summons)
        self.active_remotes = {}     # remote projectile oid -> (map_id, created_at)
        self.maps = {}
        self._oid = MON_BASE
        rates = cfg.get("rates", {})
        self.exp_rate = float(cfg.get("exp_rate", rates.get("exp", 1.0)))
        self.drop_rate = float(rates.get("drop", 1.0))
        self.dil_rate = float(rates.get("dil", 1.0))
        self.points_rate = float(rates.get("points", 1.0))      # Grade and Purchase Points of monsters (monsterpoints.py)
        self.dmg_rate = float(cfg.get("monster_damage_rate", 1.0))
        self.shield_all = bool(cfg.get("shield_vs_monsters", False))     # true = monsters hit the shield too, not only players (shield.py)
        self.max_mob_aggro = max(1, int(cfg.get("max_mob_aggro", 6)))
        self.mob_chase_range = max(5.0, float(cfg.get("mob_chase_range", 45)))
        # The advertisement EXP bonus is a client feature (formula.ini wAdvertiseExpRatio); the server adds none.
        self.advertising_active = False
        self.shadow_akris = None          # dict(map_id, monster, spawn_at) or None
        self._shadow_next = time.monotonic() + 300.0  # first natural Shadow Akris after 5 min
        self.events = EV.EventManager(self)
        self.deadfront = DF.DeadFrontManager(self)
        self.dungeons = DG.DungeonManager(self)
        self.square = SQ.Square(self)
        self.colosseum = CL.Colosseum(self)
        self.party_pvp = PP.PartyPvp(self)
        self.siege = SG.Siege(self)
        data()
        if cfg.get("seed_auction", True):
            from . import ah_seeder as AHS
            AHS.ensure_seeded(self)
            if hasattr(self.db, "ah_list"):
                AHS.reprice(self.db)
        log.info("rates exp=%s drop=%s dil=%s monster damage=%s, events on: %s",
                 self.exp_rate, self.drop_rate, self.dil_rate, self.dmg_rate, sorted(self.events.active) or "none")

    def new_oid(self):
        self._oid += 1
        return self._oid

    def advertising_exp(self):
        """Kept for callers: the advertisement bonus is client-side only, the server multiplier is always 1."""
        return 1.0

    def effective_exp_rate(self):
        ev = getattr(self, "events", None)
        em = ev.multipliers()[0] if ev else 1.0
        return self.exp_rate * em

    def effective_drop_rate(self):
        ev = getattr(self, "events", None)
        dm = ev.multipliers()[1] if ev else 1.0
        return self.drop_rate * dm

    def effective_dil_rate(self):
        ev = getattr(self, "events", None)
        mm = ev.multipliers()[2] if ev else 1.0
        return self.dil_rate * mm

    def map(self, map_id):
        if map_id not in self.maps:
            mp = MapState(self, map_id)
            self.maps[map_id] = mp
            ev = getattr(self, "events", None)
            if ev:
                ev.on_map_load(mp)
            if map_id == SG.MAP:
                self.siege.furnish(mp)
        return self.maps[map_id]

    def players_on(self, map_id):
        return [p for p in self.players.values() if p.ch and p.in_world and p.ch["map"] == map_id]

    def viewers_on(self, map_id):
        """The players with a client that shows them the map (a bot looks at the world itself, it draws nothing)."""
        return [p for p in self.players.values() if not getattr(p, "is_bot", False) and p.ch and p.in_world and p.ch["map"] == map_id]

    @staticmethod
    def zones(players):
        """{(x, y) of a square of VIEW tiles: the living players in it and in the eight around it}"""
        out = {}
        for p in players:
            if p.dead: continue
            cx, cy = int(p.pos[0] // VIEW), int(p.pos[1] // VIEW)
            for k in ((cx - 1, cy - 1), (cx, cy - 1), (cx + 1, cy - 1), (cx - 1, cy), (cx, cy), (cx + 1, cy), (cx - 1, cy + 1), (cx, cy + 1), (cx + 1, cy + 1)):
                if k in out: out[k].append(p)
                else: out[k] = [p]
        return out

    def near(self, mp, x, y):
        """The living players within sight of a place."""
        who = self.players_on(mp.id) if mp.zones is None else mp.zones.get((int(x // VIEW), int(y // VIEW)), ())
        return [p for p in who if not p.dead and p.dist(x, y) <= VIEW] if who else []

    def hunted_by(self, mp, cid):
        """The living monsters of a map that are after a character."""
        pack = HUNTERS.get(cid)
        if not pack: return []
        for m in [m for m in pack if m.map == mp.id and mp.monsters.get(m.oid) is not m]: pack.discard(m)       # taken off the map with a target
        return [m for m in pack if not m.dead and m.map == mp.id]

    def broadcast(self, map_id, msg, payload, x=None, y=None):
        for p in self.players_on(map_id):
            if x is None or p.dist(x, y) <= VIEW + 8:
                p.send(msg, payload)

    def monster_broadcast(self, mp, m, msg, payload):
        """Send an actor update to everyone who can see it or already received its spawn.

        Keeping known actors in the recipient set is important for kill packets: a client that
        fought a monster must see its death even if server/client positions have drifted apart.
        """
        for p in self.viewers_on(mp.id):
            if m.oid in getattr(p, "known", ()) or p.dist(m.x, m.y) <= VIEW + 8:
                p.send(msg, payload)

    # Weapon itemweapon.csv Code -> soundscript.csv (code1=5) hit-FX code2 (FUN_00548250 -> FUN_004dd150(5, hit_fx, mat))
    WEAPON_HIT_FX = {
        0: 2, 1: 3, 2: 4, 4: 4, 5: 9, 6: 6, 7: 7, 8: 8, 9: 9,
        10: 16, 11: 16, 12: 13, 13: 12, 14: 6, 17: 3, 18: 46,
        20: 50, 21: 6, 22: 4, 23: 3, 24: 9, 25: 12, 26: 4, 27: 50, 28: 4,
    }

    def attacker_hit_fx(self, attacker):
        """Return soundscript.csv code1=5 code2 for the attacker's equipped weapon (fallback 50 = fist)."""
        w = attacker.weapon() if attacker and hasattr(attacker, "weapon") else None
        if not w:
            return 50
        return self.WEAPON_HIT_FX.get(w.get("code"), 3)

    def play_actor_effect(self, map_id, oid, x, y, code1, code2, code3=0, code4=0):
        """S->C 0x50f0028 (a11ui/batche.cpp): trigger FUN_004dd070(code1, code2, code3, code4, oid) on nearby clients."""
        pl = struct.pack("<IHHHH", oid & 0xFFFFFFFF, code1 & 0xFFFF, code2 & 0xFFFF, code3 & 0xFFFF, code4 & 0xFFFF)
        self.broadcast(map_id, 0x50f0028, pl, x, y)

    def monster_move(self, mp, m, x, y, st, speed=0.0, run=0, ahead=None, action_ms=None, combo=0):
        """Queue one action on the client's timeline; do not call this every simulation tick.

        MOVE semantics (client 0x5446b0): the actor is placed at (x, y) and then walks along heading +0x0c
        at speed +0x0e until the next action. So (x, y) MUST be the monster's current position, never the
        destination (that made monsters teleport to the goal and slide past it)."""
        d = m.dir
        has_snd = True
        if ahead is None:
            ahead = 0 if st == ST_ATTACK else 60
        if st == ST_ATTACK:
            combo, sec, has_snd = monster_attack_info(m.idx, combo)
            if action_ms is None and sec:
                action_ms = max(400, int(sec * 1000))
            m.atk_end = time.monotonic() + max(0.4, (action_ms / 1000.0) if action_ms else (sec or 0.8))
        # flags bit 0 signals combat stand (STAND 1 cstand.anim) to a11ui/batchf.cpp FUN_005444b0 detour
        flags = 1 if (st == ST_STAND and getattr(m, "target", None)) else 0
        mi = moveinfo(x, y, st, d, ahead=ahead, speed=speed, run=run, action_ms=action_ms, style=MON_STYLE,
                      combo=combo if st == ST_ATTACK else 0, flags=flags)
        m.last_mi = mi
        m.move_dir = (d & 0xFF) if st == ST_MOVE else None
        # Payload bytes +29..+31 (pkt +0x2d..+0x2f) are unused alignment padding; when a monster's ATTACK .act
        # row lacks a <cate> 1 sound scene, carry (1, m.idx) so a11ui/batche.cpp triggers soundscript (0,2,1,m.idx).
        tail = struct.pack("<BH", 1, m.idx & 0xFFFF) if (st == ST_ATTACK and not has_snd) else bytes(3)
        self.monster_broadcast(mp, m, 0x50d0000, struct.pack("<I", m.oid) + mi + tail)

    def combat_broadcast(self, map_id, attacker, target, msg, payload, x, y):
        """Deliver combat to participants and observers who know either actor."""
        for p in self.viewers_on(map_id):
            known = getattr(p, "known", ())
            if (p.ch["id"] in (attacker, target) or attacker in known or target in known
                    or p.dist(x, y) <= VIEW + 8):
                p.send(msg, payload)

    def announce(self, text, kind=0):
        """System announcement to all players: a green [Sys] chat line each (GameSession.sys_msg)."""
        for p in list(self.players.values()):
            if p.ch and p.in_world:
                p.sys_msg(text)

    def announce_banner(self, text):
        """Send official global server notice banner (S->C 0x7000002, FUN_007618e0) to all online players."""
        payload = EV.pack_banner(text)
        for p in list(self.players.values()):
            if p.ch and p.in_world:
                p.send(0x7000002, payload)

    def herald(self, text, base="FFE066", strong="FF8C00"):
        """News of the world (events, Shadow Akris, megaphones): a coloured chat line for everybody and no window; the notice
        window (announce_banner) is for what a GM or admin announces.  {braces} = the strong colour."""
        out, on = [], False
        for line in chat_wrap(ND.plain(self, text).replace("<", "(").replace(">", ")"), CHAT_LINE):
            out.append("<color=%s>" % (strong if on else base) + line.replace("{", "<color=%s>" % strong).replace("}", "<color=%s>" % base))
            on = line.rfind("{") > line.rfind("}") or on and "}" not in line
        for p in list(self.players.values()):
            if p.ch and p.in_world:
                for line in out:
                    p.send(0x7000002, EV.pack_banner(line, GameSession.SYS_LINE_TYPE))

    # ---------- Shadow Akris ----------
    AKRIS_IDX_BASE = 3510    # akris level 5
    AKRIS_LEVEL_STEP = 5     # one akris index per 5 levels

    def akris_idx_for_level(self, level):
        step = (level - 5) // self.AKRIS_LEVEL_STEP
        return self.AKRIS_IDX_BASE + max(0, min(step, 13))

    def map_general_level(self, mp):
        """Return the median (general) monster level of a map, falling back to 10."""
        levels = []
        mons = data().monsters
        for idx, _rs, _x, _y in mp.spawn_points:
            st = mons.get(idx)
            if st and st.get("level", 0) > 0:
                levels.append(int(st["level"]))
        if not levels:
            return 10
        levels.sort()
        return levels[len(levels) // 2]

    def spawn_shadow_akris(self, now, map_id=None, pos=None):
        """Spawn a giant dark Shadow Akris (idx 3990, 3.5x scale) scaled to the map's
        general mob level. Announces the map name (never coordinates) via banner + chat."""
        if map_id is not None:
            mp = self.map(map_id)
        else:
            # Never auto-spawn Shadow Akris in the castle towns (0 Braiken, 7 Loa), the Braiken prison (16),
            # Undo Stadium (22), instance dungeons or Dead Front (39..45).  Before this it appeared in
            # Braiken Castle at Lv2 (the town's few spawn points are Lv2 critters).
            excluded = {0, 7, 16, 22, 39, 40, 41, 42, 43, 44, 45}
            maps_with_players = [
                (mp.id, mp) for mp in self.maps.values()
                if self.players_on(mp.id) and mp.spawn_points
                and mp.id not in excluded
                and not data().maps.get(mp.id, {}).get("dungeon")
            ]
            if not maps_with_players:
                return None
            map_id, mp = random.choice(maps_with_players)
        gen_level = self.map_general_level(mp)
        ref_idx = self.akris_idx_for_level(gen_level)
        ref = data().monsters.get(ref_idx) or data().monsters[SHADOW_AKRIS_IDX]
        # Scale beyond level 70 (highest stock Akris) smoothly for high-level maps (e.g. Space Pilgrimage)
        hi_scale = max(1.0, (gen_level / max(1, ref["level"])) ** 1.35)
        if pos is not None:
            sx, sy = float(pos[0]), float(pos[1])
        elif mp.spawn_points:
            sx, sy = random.choice(mp.spawn_points)[2:4]
        else:
            sx, sy = 250.0, 250.0
        idx = SHADOW_AKRIS_IDX if SHADOW_AKRIS_IDX in data().monsters else ref_idx
        base = data().monsters[idx]
        st = dict(base)
        st["level"] = gen_level
        st["hp"] = max(100, int(ref["hp"] * hi_scale * 4.0))
        st["atk_min"] = max(10, int(ref["atk_min"] * hi_scale * 3.0))
        st["atk_max"] = max(st["atk_min"], int(ref["atk_max"] * hi_scale * 3.2))
        st["def_min"], st["def_max"] = int(ref["def_min"] * hi_scale * 1.5), int(ref["def_max"] * hi_scale * 1.5)
        st["exp"] = max(100, int(ref["exp"] * hi_scale * 6.0))
        # Scale attack kinds to match Shadow Akris power
        if ref.get("kinds"):
            st["kinds"] = [dict(k, min=max(10, int(k["min"] * hi_scale * 3.0)), abs=[int(v * hi_scale * 3.0) for v in k.get("abs", (0, 0))],
                                max=max(10, int(k["max"] * hi_scale * 3.2))) for k in ref["kinds"]]
        m = Monster(self.new_oid(), idx, map_id, sx, sy, 999999)
        m.st = st
        m.hp = st["hp"]
        m.variant = "shadow"
        m.variant_id = SHADOW_VARIANT_ID
        m.scale = SHADOW_AKRIS_SCALE
        m.variant_drops = [9902, 9906]  # Gold Argate + Gold Mavric
        mp.monsters[m.oid] = m
        self.shadow_akris = {"map_id": map_id, "monster": m, "spawn_at": now}
        map_name = data().maps.get(map_id, {}).get("name") or f"Map {map_id}"
        self.herald("The air turns cold and the light fades .. a {Shadow Akris (Lv.%d)} has crept out of the dark in {%s}! "
                    "Hunt it down for its Gold Argate and Gold Mavric before it slips away." % (gen_level, map_name), "C8A0FF", "FF4060")
        log.info("shadow akris spawned on %s (map %d) idx=%d level=%d hp=%d atk=%d..%d",
                 map_name, map_id, idx, gen_level, st["hp"], st["atk_min"], st["atk_max"])
        return m

    def check_shadow_akris(self, now):
        if self.shadow_akris is None:
            if now >= self._shadow_next:
                if self.spawn_shadow_akris(now) is not None:
                    self._shadow_next = now + random.uniform(900, 1800)
                else:
                    self._shadow_next = now + 120.0
            return
        sa = self.shadow_akris
        m = sa["monster"]
        mp = self.map(sa["map_id"])
        if m.oid not in mp.monsters:
            self.herald("The shadows lift: the {Shadow Akris} is gone.", "C8A0FF", "FF4060")
            self.shadow_akris = None
            self._shadow_next = now + random.uniform(900, 1800)

    async def tick_loop(self):
        last = saved = time.monotonic()
        GD.warm()
        self.db.defer()                                # commits no longer hold up the world (db.py)
        while True:
            await asyncio.sleep(0.2)
            now = time.monotonic()
            if now - last > 1.0:
                log.warning("the world stood still for %.1f s", now - last)
            dt = min(now - last, 1.5); last = now      # the clients walk on while a tick is late: keep up with them
            try:
                tick, busy, slept = self.steps(now, dt), time.perf_counter() + SLICE, None
                while True:
                    tick.send(slept); slept = None
                    if time.perf_counter() >= busy:    # everybody else's packets first, then on with it
                        await asyncio.sleep(0)
                        busy, slept = time.perf_counter() + SLICE, True
            except StopIteration:
                pass
            except Exception:
                log.exception("tick")
            if now >= saved + SAVE_EVERY:
                saved = now
                self.db.flush_soon()

    def expire_portals(self, now):
        """Close timed-out D-shop portals: 0x5230007 plays the closing VFX on clients, 0x5230004 hides owner timer."""
        for mp in self.maps.values():
            dead = [oid for oid, prt in mp.portals.items() if now >= prt["expires_at"]]
            for oid in dead:
                prt = mp.portals.pop(oid, None)
                if not prt:
                    continue
                for p in self.players_on(mp.id):
                    if oid in getattr(p, "known", ()):
                        p.known.discard(oid)
                        p.send(0x5230007, struct.pack("<I", oid) + bytes(12))
                owner = self.players.get(prt["owner_id"])
                if owner and owner.ch and not any(
                        q["owner_id"] == prt["owner_id"]
                        for m2 in self.maps.values() for q in m2.portals.values()):
                    owner.send(0x5230004, bytes([0]) + bytes(15))     # hide the timer when no portal is left

    def tick(self, now, dt):
        """One whole tick at a stretch."""
        for _ in self.steps(now, dt): pass

    def steps(self, now, dt):
        """The tick in pieces: a generator that can be left alone for a moment at every yield, which returns True when that happened (other
        code ran meanwhile, so whoever stands where is looked up again)."""
        self.check_shadow_akris(now)
        df = getattr(self, "deadfront", None)
        if df:
            df.tick(now)
        dg = getattr(self, "dungeons", None)
        if dg:
            dg.tick(now)
        self.events.tick(now)
        self.square.tick(now)
        self.colosseum.tick(now)
        self.party_pvp.tick(now)
        self.siege.tick(now)
        ML.tick(self, now)
        DU.tick(self, now)
        self.expire_portals(now)
        from . import ah_seeder as AHS
        AHS.tick(self, now)
        for p in list(self.players.values()):
            if p.ch and p.in_world:
                try: p.tick(now)
                except Exception: log.exception("tick of %s", p.ch["name"])        # does not cost the others theirs
                yield
        PA.tick(self, now)
        self.servant_tick(now, dt)
        if self.__dict__.get("totems"): CO.totem_tick(self, now)
        yield
        here = self.by_map()
        for mp in list(self.maps.values()):
            if mp.id not in here:
                if mp.awake:                              # the last player has left: whatever followed is at home when somebody comes back
                    mp.awake = False
                    for m in mp.monsters.values():
                        if not m.dead and not m.brick and (m.target or m.returning): self.monster_reset(mp, m); self.monster_home(mp, m, now)
                continue
            mp.awake = True
            for gid, g in list(mp.ground.items()):
                if now >= g["expires"]:
                    del mp.ground[gid]
                    self.despawn(mp.id, [gid])
            zones, n = self.zones(here[mp.id]), 0
            mp.zones = zones
            for oid, m in list(mp.monsters.items()):
                if not m.dead and not m.target and m.dest is None and not m.statuses and (int(m.x // VIEW), int(m.y // VIEW)) not in zones:
                    if m.hp >= m.st["hp"] and not m.guard: continue       # nobody near, nothing to do: most of them, most of the time
                n += 1
                if not n & 15:
                    mp.zones = None
                    if (yield): zones = self.zones(self.players_on(mp.id))
                    mp.zones = zones
                    if mp.monsters.get(oid) is not m: continue            # gone meanwhile
                try:
                    self.monster_tick(mp, m, now, dt)
                except Exception:                         # one that goes wrong does not stop all the others
                    log.exception("monster %d on map %d", m.idx, mp.id)
            mp.zones = None
            if (yield): here = self.by_map()

    def by_map(self):
        """{map: the players on it}"""
        out = {}
        for p in self.players.values():
            if p.ch and p.in_world: out.setdefault(p.ch["map"], []).append(p)
        return out

    def monster_tick(self, mp, m, now, dt):
        if m.dead:
            if m.corpse_at and now >= m.corpse_at:
                m.corpse_at = 0
                self.despawn(mp.id, [m.oid])      # corpse fades after the death animation
            if now >= m.respawn_at:
                self.respawn(mp, m)
            return
        SE.monster_status_tick(self, mp, m, now)
        if m.dead or m.team or m.brick:
            return
        if m.statuses and CO.held(m) and CO.unarmed(m):
            return                              # stunned / asleep: no move, no attack
        if m.st.get("aura"):
            self.monster_aura(mp, m, now)         # a trap / totem: never targets, walks or swings
            return
        if m.target:
            self.monster_ai(mp, m, now, dt)
            return
        if m.guard:
            self.siege.prey(mp, m, now)            # castle guards stay at their post
            return
        if m.hp < m.st["hp"] and now - m.last_hit > 8 and not m.st.get("keeps_wounds"):
            m.hp = m.st["hp"]
        self.monster_idle(mp, m, now, dt)

    # ---------- ground items / money ----------
    GROUND_TTL = 120.0
    # Player-dropped items are only pickable by the dropper during this grace period (seconds);
    # monster loot is free-for-all from the moment it drops.
    GRACE_PERIOD = 60.0

    def _ground_add(self, map_id, g):
        g["oid"] = self.new_oid()
        g["expires"] = time.monotonic() + self.GROUND_TTL
        g["dropped_at"] = time.monotonic()
        g.setdefault("owner", None)
        self.map(map_id).ground[g["oid"]] = g
        for p in self.players_on(map_id):
            if p.dist(g["x"], g["y"]) <= VIEW:
                p.known.add(g["oid"])
                p.send_ground(g)
        return g

    def drop_item(self, map_id, x, y, it, owner=None):
        import random as R
        return self._ground_add(map_id, dict(kind="item", item=I.norm(it), x=x + R.uniform(-1, 1), y=y + R.uniform(-1, 1),
                                              owner=owner))

    def drop_money(self, map_id, x, y, amount, owner=None):
        import random as R
        return self._ground_add(map_id, dict(kind="money", amount=int(amount), x=x + R.uniform(-1, 1),
                                              y=y + R.uniform(-1, 1), owner=owner))

    def ground_get(self, map_id, gid):
        return self.map(map_id).ground.get(gid)

    def ground_remove(self, map_id, gid):
        self.map(map_id).ground.pop(gid, None)
        self.despawn(map_id, [gid])

    def despawn(self, map_id, oids):
        """0x50d0005 (client 0x53a420 -> 0x53a220): payload = u32 object ids; each listed actor (monster corpse,
        ground item / money, NPC, player) is removed from the client's actor table. Only sent to clients that
        were shown the object."""
        for p in self.players_on(map_id):
            known = getattr(p, "known", set())
            mine = [o for o in oids if o in known]
            if mine:
                known.difference_update(mine)
                p.send(0x50d0005, b"".join(struct.pack("<I", o) for o in mine))

    def monster_drops(self, mp, m, killer):
        """monster.csv: Money_Rate / 100000 chance of Money_Min..Max DIL; ItemSetIndex_k with ItemSetDropRatio_k / 100000
        chance each, item picked inside item/itemset.csv by weight. Rates from config.json "rates" + active events."""
        st = m.st
        drop_rate = self.effective_drop_rate()
        dil_rate = self.effective_dil_rate()
        if st.get("money_rate") and random.random() < min(1.0, st["money_rate"] / 100000.0 * drop_rate):
            amt = int(random.randint(st["money_min"], max(st["money_min"], st["money_max"])) * dil_rate)
            if amt > 0:
                self.drop_money(mp.id, m.x, m.y, amt, owner=None)   # free-for-all loot
        n = 0
        for set_idx, ratio in st.get("drops", []):
            if n >= max(1, st.get("max_sets", 1)):
                break
            if random.random() < min(1.0, ratio / 100000.0 * drop_rate):
                idx = I.table().roll_set(set_idx)
                if idx:
                    t = I.table().get(idx)
                    cnt = random.randint(t["stack_min"], max(t["stack_min"], t["stack_max"])) if t["stack"] else None
                    self.drop_item(mp.id, m.x, m.y, GR.roll(idx, cnt, m.idx, m.variant), owner=None)   # free-for-all loot
                    n += 1

    # ---------- monsters ----------
    def respawn(self, mp, m):
        """A respawn is a new object id at the spawn point (the corpse was despawned with 0x50d0005)."""
        del mp.monsters[m.oid]
        self.despawn(mp.id, [m.oid])
        n = Monster(self.new_oid(), m.idx, mp.id, m.sx, m.sy, m.respawn_s, VR.roll(m.idx))
        mp.monsters[n.oid] = n

    def max_aggro_for(self, p):
        """Max monsters that can target/follow `p` simultaneously (config max_mob_aggro + AI_PROVOKE buffs)."""
        bonus = max(0, int(p.mod("AI_PROVOKE"))) if hasattr(p, "mod") else 0
        return max(1, self.max_mob_aggro + bonus)

    def aggro_count(self, mp, cid):
        """How many monsters follow a player.  One that has found no way to them for a while (behind a wall) takes nobody's place."""
        now = time.monotonic()
        return sum(1 for mon in self.hunted_by(mp, cid) if not (mon.stuck and now - mon.stuck > 5))

    def monster_ai(self, mp, m, now, dt):
        p = self.players.get(m.target) or self.servants.get(m.target)
        if not p or not p.in_world or p.ch["map"] != mp.id or p.dead:
            self.monster_reset(mp, m)
            return
        if m.moving:                                  # first catch up with what the clients have shown since the last tick
            self.monster_step(m, (m.dest_speed or m.st["run"]) * max(0.0, dt - m.ahead))
        m.ahead = 0.0
        px, py = p.pos
        dx, dy = px - m.x, py - m.y
        d = math.hypot(dx, dy)
        # A monster follows until its target is too far away, on another map, dead or gone, however far that leads from where it
        # lives, so that a group can be gathered (user, 2026-12-22).  Only the guards of Genoa Castle go back to their post.
        if d > self.mob_chase_range or m.guard and math.hypot(m.x - m.sx, m.y - m.sy) > max(40.0, m.st.get("pursuit", 20) * 2.0):
            self.monster_reset(mp, m)
            return
        if now < m.atk_end:
            return                                    # let the current attack swing finish without resetting it
        kinds = m.st.get("kinds") or []
        melee_k = [k for k in kinds if not self.mob_projectile(k) and not k["heal"]]
        far_k = [k for k in kinds if self.mob_projectile(k)]
        melee_reach = (melee_k[0]["cells"] if melee_k else m.st["atk_range"]) * 0.5 + 0.8
        far_reach = min(8.0, max(k["cells"] for k in far_k) * 0.5) if far_k else 0
        # ranged-only monsters (archers, bishops) keep their distance instead of walking into melee
        reach = far_reach if far_k and not melee_k else melee_reach
        if d > reach:
            pace = CO.pace(m) if m.statuses and not CO.held(m) else 0.0 if m.statuses else 1.0      # slowed, frozen to the spot
            if not pace:
                if m.moving: m.moving = False; self.monster_move(mp, m, m.x, m.y, ST_STAND)
                return
            self.monster_chase(mp, m, px, py, reach * 0.7, m.st["run"] * pace, now)
            return
        m.dest, m.stuck = None, 0.0
        attack_now = now >= m.next_atk and not (m.statuses and CO.unarmed(m))
        if m.moving:
            m.moving = False
            if not attack_now:                    # the swing itself stops the walk
                self.monster_move(mp, m, m.x, m.y, ST_STAND)
        if attack_now:
            k = self.mob_pick_attack(m, d, melee_reach, far_reach, melee_k, far_k)
            delay_s = (k["delay"] if k else m.st["atk_delay"]) / 1000.0 * (CO.haste(m) if m.statuses else 1)
            m.dir = dir_byte(dx, dy)
            # Damage carries the VICTIM's hit reaction. The attacker needs its own action (ATTACK index = kind).
            self.monster_move(mp, m, m.x, m.y, ST_ATTACK, combo=k["kind"] if k else 0, ahead=0)
            # monster.csv Attack2..6 often list delay=800ms (post-swing pause, not full cycle);
            # wait at least 0.65s after atk_end so the swing finishes cleanly and settles into combat stand.
            m.next_atk = max(m.atk_end + 0.65, now + delay_s)
            if k and k["heal"]:
                m.hp = min(m.st["hp"], m.hp + random.randint(k["min"], max(k["min"], k["max"])))
                return
            lo, hi = (k["min"], k["max"]) if k else (m.st["atk_min"], m.st["atk_max"])
            # (an elite's own strength is in its numbers already, see Monster)
            mult = CO.force(m, bool(k and self.mob_projectile(k))) if m.statuses else 1.0
            raw = (int(lo * mult), int(max(lo, hi) * mult))
            if k and self.mob_projectile(k):
                self.mob_shoot(mp, m, p, k, raw)
            elif k and k["rc"] // 100000 in (10, 11) and k["args"][0] > 0 and (k["rc"] // 100) % 10 >= 2:
                # area swing (ResultCode 10/11 xx2..5yy, ResultValue_1 = radius in 1/128 tiles) round the monster
                r = max(1.5, k["args"][0] / 128.0)
                for q in list(self.players_on(mp.id)):
                    if not q.dead and q.dist(m.x, m.y) <= r:
                        self.mob_hit_player(mp, m, q, raw, now, k)
            else:
                self.mob_hit_player(mp, m, p, raw, now, k)

    def monster_chase(self, mp, m, px, py, stop, speed, now):
        """One tick of the way to (px, py), ending `stop` tiles before it, round obstacles (walk.py).

        After every tick (m.x, m.y) is where the clients draw the monster.  So a chase starts with the MOVE alone, and what comes
        next on the way, the corner or the end, is queued with the moment the monster gets there: a tick later the clients would
        have walked it past that point and would have to pull it back."""
        to = WK.steer(mp.id, m, px, py, now)
        if to is None:                                # no way there: it waits for one
            if m.moving:
                m.moving = False
                self.monster_move(mp, m, m.x, m.y, ST_STAND)
            m.stuck = m.stuck or now
            return
        m.stuck = 0.0
        x, y, last = to
        d = math.hypot(x - m.x, y - m.y)
        if last and d > stop:                         # the point on the line where it stands still
            x, y = x - (x - m.x) / d * stop, y - (y - m.y) / d * stop
            d -= stop
        elif last:
            x, y, d = m.x, m.y, 0.0
        if d <= speed * NEXT and (last or m.way and len(m.way.points) > 1):
            eta = d / speed
            if d > 0.01: m.dir = dir_byte(x - m.x, y - m.y)
            m.x, m.y = x, y
            if last:
                m.moving, m.dest = False, None
                self.monster_move(mp, m, x, y, ST_STAND, ahead=int(eta * 1000))
                return
            m.way.points.pop(0)
            x, y = m.way.points[0]
            m.ahead = eta
            turn = True
        else:
            turn = False
        m.dir = dir_byte(x - m.x, y - m.y)
        m.dest = (x, y)
        # Re-steer when the heading drifts (> ~5.6 deg) or the speed changes.
        turned = m.move_dir is None or abs(((m.dir - m.move_dir + 128) & 0xFF) - 128) >= 4
        pace = speed / max(0.01, m.st["run"])
        if not m.moving or turn or abs(pace - m.last_pace) > 0.05 or (turned and now - m.last_move_sent >= 0.35):
            m.moving = True
            m.last_move_sent = now
            m.last_pace = pace
            m.dest_speed = speed
            self.monster_move(mp, m, m.x, m.y, ST_MOVE, speed=speed, run=1, ahead=int(m.ahead * 1000))

    @staticmethod
    def monster_step(m, length):
        """Walk m on towards m.dest; True when it got there."""
        if not m.dest:
            return True
        dx, dy = m.dest[0] - m.x, m.dest[1] - m.y
        d = math.hypot(dx, dy)
        if d <= length:
            m.x, m.y = m.dest
            return True
        m.x += dx / d * length; m.y += dy / d * length
        return False

    @staticmethod
    def mob_projectile(k):
        """monster.csv ResultCode 3xxxxxx = a remote.csv projectile (ResultValue_1), on any attack kind."""
        return k["rc"] // 1000000 == 3 and k["args"][0] > 0

    def mob_pick_attack(self, m, d, melee_reach, far_reach, melee_k, far_k):
        heal = [k for k in (m.st.get("kinds") or []) if k["heal"]]
        if heal and m.hp < m.st["hp"] * 0.4 and random.random() < 0.3:
            return heal[0]
        usable = [k for k in melee_k if d <= melee_reach + 0.3] + [k for k in far_k if d <= far_reach + 0.5]
        if not usable:
            return None
        # plain attacks most of the time, power / special ones now and then
        w = [6 if k["kind"] in (0, 3) else 3 if k["kind"] in (1, 4) else 2 for k in usable]
        return random.choices(usable, weights=w)[0]

    def mob_damage(self, p, raw, k=None, m=None):
        """What a blow of a monster (raw = its attack, (least, most) or one number) does to a player or servant; 0 = blocked."""
        if p.god or time.monotonic() < getattr(p, "shelter", 0) or CSY.loading(p): return 0      # Recall: 3 seconds out of harm's way
        lo, hi = raw if isinstance(raw, (tuple, list)) else (raw, raw)
        h = CB.monster_hit(m, p, k, (lo, hi), mult=self.dmg_rate)
        return CO.taken(p, h.dmg, bool(k and self.mob_projectile(k))) if h.dmg else 0

    def mob_hit_player(self, mp, m, p, raw, now=None, k=None):
        if m.dead or p.dead or not p.in_world or p.ch["map"] != mp.id or CSY.loading(p):
            return
        # debuff riders (ResultValue_4 chance %, _5 status.csv index, _6 ms), e.g. Fistrom's poison 6013;
        # A11's 1100341 puts them first (_1 chance, _2 status, _3 ms): Arrogant Agama, Exhausted Hatchling
        if k and hasattr(p, "mod"):
            chance, sid, ms = CB.blow_of(k)[4]
            if sid:
                CO.put(self, m, p, sid, ms or 3000, chance)
        px, py = p.pos
        dmg = self.mob_damage(p, raw, k, m)
        el = VR.element(m.variant)
        if el:                                            # flame / toxic / frost ...: an elemental hit
            dmg = VR.elemental_damage(el, p, dmg)
        through = p.shield_hit(dmg) if self.shield_all and hasattr(p, "shield_hit") else dmg
        p.ch["hp"] = max(0, p.ch["hp"] - through)
        p.last_combat = now or time.monotonic()
        if dmg and p.ch["hp"] > 0:
            SE.spell_on_hurt(self, p)                     # Aloken defence spells (Decrease Damage, ...)
            CO.struck(self, m, p, dmg)                    # wakes sleepers, reflects
            if el:
                VR.leave_status(el, p, dmg)
        style = getattr(p, "style", 1)
        if p.ch["hp"] <= 0:
            if style == 1:
                self.send_kill(mp.id, m.oid, p.ch["id"], dmg, px, py)
            p.die()
            self.monster_reset(mp, m)
        else:
            self.send_damage(mp.id, m.oid, p.ch["id"], dmg, p.ch["hp"], px, py, mp_left=p.ch["mp"],
                             mi=continue_mi(p.last_mi, px, py, p.ch.get("dir", 0), extrapolate=True, style=style))

    def mob_shoot(self, mp, m, p, k, raw):
        """Ranged / magic monster attack: the projectile flies from the monster, damage lands on arrival;
        ResultCode 3000005 (and a ResultValue_2 radius) also hits players around the target."""
        rid = k["args"][0]
        delay = SE.launch_remote_from(self, mp.id, m.oid, m.x, m.y, rid, p) if rid in SE.remotes() else 0.2
        area = k["rc"] % 100 >= 5 and k["args"][1] > 0
        radius = max(1.5, k["args"][1] / 128.0) if area else 0

        def land():
            if m.dead:
                return
            if not area:
                return self.mob_hit_player(mp, m, p, raw, None, k)
            cx, cy = p.pos
            for q in list(self.players_on(mp.id)):
                if not q.dead and q.dist(cx, cy) <= radius:
                    self.mob_hit_player(mp, m, q, raw, None, k)
        SE._later(delay, land)

    def monster_aura(self, mp, m, now):
        """A11 status objects (gamedata AURA_RC): every `delay` s each player within `radius` gets the status at `chance` %.
        A status this server's status.csv lacks does nothing (CO.put refuses it)."""
        a = m.st["aura"]
        m.target = None
        if now < m.next_atk:
            return
        m.next_atk = now + a["delay"]
        if not a["status"]:
            return
        for p in self.near(mp, m.x, m.y) if a["radius"] <= VIEW else self.players_on(mp.id):
            if not p.dead and p.in_world and p.dist(m.x, m.y) <= a["radius"]:
                CO.put(self, m, p, a["status"], a["ms"], a["chance"])

    def monster_idle(self, mp, m, now, dt):
        """Wander inside ai/info.csv DwExploreRange of the spawn point at walk speed; aggressive monsters (AIKey 1/3)
        pick up a player within DwSight."""
        near = self.near(mp, m.x, m.y)
        # Idle monsters sleep while nobody is near, but an errand already playing on clients (wander / leash
        # run) must finish: clients keep walking a MOVE until the next action, so pausing it here let them
        # walk the monster past its goal and the later STAND snapped it back.
        if not near and not m.dest:
            return
        if m.returning and not any(p.dist(m.x, m.y) <= VIEW + 8 for p in self.players_on(mp.id)):
            return self.monster_home(mp, m, now)        # nobody sees it: no need to walk all the way
        speed = m.dest_speed or m.st["walk"]
        if m.dest and speed <= 0:                     # a statue pushed about by a skill has no legs to walk back on
            m.dest = m.way = None
            m.moving = m.returning = False
        if m.dest:
            self.monster_step(m, speed * max(0.0, dt - m.ahead))
        m.ahead = 0.0
        if m.st.get("aggressive") and not m.returning:
            for p in near:
                if p.dist(m.x, m.y) <= m.st["sight"] and not p.god_hidden() and not CSY.loading(p) and p.ch["level"] >= m.st.get("spares", 0):
                    n = self.aggro_count(mp, p.ch["id"])
                    if n >= self.max_mob_aggro and n >= self.max_aggro_for(p):
                        continue
                    m.target = p.ch["id"]
                    m.dest = None
                    m.moving = False
                    m.next_atk = now + 0.8
                    return
        if m.dest:
            eta = math.hypot(m.dest[0] - m.x, m.dest[1] - m.y) / speed
            if eta <= NEXT:                           # there before the next tick: queue what follows for that moment
                m.x, m.y = m.dest
                if m.way and m.way.points:            # the next leg round an obstacle
                    m.dest, m.ahead = m.way.points.pop(0), eta
                    m.dir = dir_byte(m.dest[0] - m.x, m.dest[1] - m.y)
                    self.monster_move(mp, m, m.x, m.y, ST_MOVE, speed=speed, run=int(m.returning or speed > m.st["walk"] * 1.3),
                                      ahead=int(eta * 1000))
                    return
                m.dest = m.way = None
                m.moving = False
                if m.returning:
                    m.returning = False
                    if not m.st.get("keeps_wounds"): m.hp = m.st["hp"]
                m.next_wander = now + m.st["stand_ms"] / 1000.0 * random.uniform(1.0, 3.0)
                self.monster_move(mp, m, m.x, m.y, ST_STAND, ahead=int(eta * 1000))
                return
            # The destination was sent when wandering began. Re-sending it here would restart
            # the client's walk animation five times per second.
            return
        if now >= m.next_wander:
            r = max(1.0, m.st["explore"])
            ang = random.uniform(0, 2 * math.pi); dist = random.uniform(r * 0.3, r)
            tx, ty = m.sx + math.cos(ang) * dist, m.sy + math.sin(ang) * dist
            if math.hypot(tx - m.x, ty - m.y) < 0.5 or not WK.free(mp.id, m, tx, ty):
                m.next_wander = now + 2
                return
            m.dest = (tx, ty)
            m.dest_speed = m.st["walk"]
            m.dir = dir_byte(tx - m.x, ty - m.y)
            m.moving = True
            m.last_move_sent = now
            self.monster_move(mp, m, m.x, m.y, ST_MOVE, speed=m.st["walk"], run=0, ahead=0)

    def monster_home(self, mp, m, now):
        """Back at its place at once, for when no player is near.  Clients keep everything they were ever told of, so they are
        told to forget it where it was; whoever comes to its place is shown it anew."""
        self.despawn(mp.id, [m.oid])
        m.x, m.y, m.dest, m.way, m.last_mi = m.sx, m.sy, None, None, None
        m.moving = m.returning = False; m.ahead = 0.0; m.next_wander = now + random.uniform(1, 8)
        if not m.st.get("keeps_wounds"): m.hp = m.st["hp"]

    def monster_reset(self, mp, m):
        """Lose the target and run back to the spawn point (full HP on arrival); no teleport in front of players."""
        m.target, m.stuck = None, 0.0
        if not m.st.get("keeps_wounds"): m.hp = m.st["hp"]             # the bosses of custom events do not start afresh
        dx, dy = m.sx - m.x, m.sy - m.y
        m.ahead = 0.0
        if math.hypot(dx, dy) < 0.5:
            m.moving, m.dest, m.returning = False, None, False
            self.monster_move(mp, m, m.x, m.y, ST_STAND)
            return
        m.dest, m.dest_speed, m.returning, m.moving = WK.home(mp.id, m, m.sx, m.sy, time.monotonic()), m.st["run"], True, True
        m.dir = dir_byte(m.dest[0] - m.x, m.dest[1] - m.y)
        m.last_move_sent = time.monotonic()
        self.monster_move(mp, m, m.x, m.y, ST_MOVE, speed=m.st["run"], run=1, ahead=0)

    def send_damage(self, map_id, attacker, target, dmg, hp_left, x, y, st=ST_STAND, mp_left=0, result=0,
                    d=0, mi=None, with_mi=False, hit_fx=0, dmg_kind=0):
        """A hit: damage number, target HP bar (and the victim's own HP/MP when it is the local player).

        Default 0x6000007 (handler 0x5361a0, patched at 0x536229), 0x24 bytes: +0x10 u32 0, +0x14 attacker,
        +0x18 target, +0x1c i32 damage, +0x20 0, +0x24 i32 HP left, +0x28 i32 MP left, +0x2c u8 hit_fx,
        +0x2d u8 dmg_kind (0 normal, 1 crit, 3 DoT/gray), +0x2e u16 0, +0x30 u32 shield.
        It carries no MoveInfo, so it leaves the target's action timeline alone.

        0x6000100 (with_mi=True, handler 0x535b40) adds the target's MoveInfo at +0x32, and applying ANY MoveInfo
        clears the actor's whole action list first (0x52a710), so every hit cut the victim's swing and
        restarted it: monsters and players alike "replayed" attacks halfway (user reports 2026-12-08)."""
        shield = getattr(self.players.get(target), "shield", 0)
        if not with_mi:
            pl = struct.pack("<IIIiIiiBBHI", 0, attacker, target, dmg, 0, hp_left, mp_left,
                             hit_fx & 0xFF, dmg_kind & 0xFF, 0, shield)
            self.combat_broadcast(map_id, attacker, target, 0x6000007, pl, x, y)
            return
        mi = (mi or moveinfo(x, y, st, d))[:20]
        if mi[11] not in DAMAGE_MI_SAFE:
            raise ValueError("state %d does not fit the 20-byte damage MoveInfo" % mi[11])
        pl = struct.pack("<IIIiiiI4xBB", result, attacker, target, dmg, hp_left, mp_left, shield, 0, 0) + mi
        self.combat_broadcast(map_id, attacker, target, 0x6000100, pl, x, y)

    def send_kill(self, map_id, killer, victim, dmg, x, y, window=0, style=1, dmg_kind=0, hit_fx=0xFF, material=0):
        """0x6000005 kill (handler 0x535e50): +0x10 u32 ?, +0x14 killer, +0x18 victim, +0x1c damage, +0x20 u8 dmg_kind,
        +0x21 victim MoveInfo (state DEAD), +0x34 u8 window kind: when the victim is the local player,
        0 -> event 0x50030006(0) -> DeathWnd ShowUI (the revive window, button btn_rebirth -> C->S 0x5060007).
        Unused padding +0x35/+0x36 (payload +0x25/+0x26) carry hit_fx & target material for a11ui/batche.cpp."""
        pl = (struct.pack("<IIIIB", 0, killer, victim, dmg, dmg_kind & 0xFF)
              + moveinfo(x, y, ST_DEAD, style=style)[:19]
              + bytes([window & 0xFF, hit_fx & 0xFF, material & 0xFF]))
        pl += bytes(0x30 - len(pl))
        self.combat_broadcast(map_id, killer, victim, 0x6000005, pl, x, y)

    def player_basic_remote(self, p, target_oid, target, force, mult, reach, add):
        """Launch a Hunter's normal bow/crossbow shot, then resolve the hit on arrival.

        remote.csv row 1 is the basic arrow and row 3 the basic bolt. Only the client's normal
        attack request uses this path; skill projectiles already carry their own remote row."""
        w = p.weapon() if p.ch["cls"] == 1 else None
        rid = {10: 1, 11: 3}.get(w.get("code")) if w else None
        if rid is None:
            return False
        if not p.consume_ammo(w):
            return True                         # a ranged weapon without valid ammunition cannot hit in melee
        map_id = p.ch["map"]
        delay = SE.launch_remote(self, p, rid, target)

        def land():
            # Re-run target/PVP/death checks; another attack may have killed the target
            # while this projectile was in flight. Skip the launch-range check because the
            # arrow was already fired and consumed and either actor may move during flight.
            if p.ch is not None and p.in_world and p.ch["map"] == map_id and not p.dead:
                self.player_attack(p, target_oid, force=force, mult=mult, reach=reach, add=add, check_range=False)
        SE._later(delay, land)
        return True

    def sweep(self, p, mp, x, y, radius, main, mult, reach):
        """The others an area swing reaches: everybody within `radius` tiles of its target, as many as there are, each with a
        blow of its own (A9 0x5a9960, search 0x5881c0).  A spell that fires on a hit has had its chance with the target's."""
        was, p.__dict__["_in_spell"] = p.__dict__.get("_in_spell", False), True
        try:
            for o in list(mp.monsters.values()):
                if o.oid != main and not o.dead and math.hypot(o.x - x, o.y - y) <= radius: self._attack_monster(p, mp, o, False, mult, reach)
            for q in SE.enemies(self, p, x, y, radius):
                if q.ch["id"] != main: self._attack_player(p, q, False, mult)
        finally:
            p.__dict__["_in_spell"] = was

    def player_attack(self, p, target_oid, force=False, mult=1.0, reach=12, add=0, auto=False, check_range=True, blow=None, sweep=0.0):
        """Attack a monster or another player (PVP). `p` is the attacker GameSession; blow = (kind, element, percent[, rate
        against players]) of a skill (combat.process, pc_rate), None = a swing of the weapon; sweep = its area (combat.sweep_radius)."""
        mp = self.map(p.ch["map"])
        m = mp.monsters.get(target_oid)
        if m:
            p.last_target = target_oid
            if m.dead:
                return
            if check_range and not force and p.dist(m.x, m.y) > attack_max_range(reach, m):
                return
            if auto and self.player_basic_remote(p, target_oid, m, force, mult, reach, add):
                return
            self._attack_monster(p, mp, m, force, mult, reach, add=add, blow=blow)
            if sweep: self.sweep(p, mp, m.x, m.y, sweep, target_oid, mult, reach)
            return
        # PVP: target another player in the same map
        tp = self.players.get(target_oid)
        if tp is p or not tp or tp.dead or tp.ch["map"] != p.ch["map"]:
            return
        if check_range and not force and p.dist(tp.pos[0], tp.pos[1]) > attack_max_range(reach, tp):
            return
        duel = DU.fighting(p, tp)
        if not force and not p.arena and not duel and PA.same(p, tp):
            return                                # party members do not hurt each other
        foe = duel or SQ.foes(p, tp)              # a duel: anywhere; DK Square: the other army, nobody else; None = the map's own rule
        if foe is False or foe is None and not data().maps.get(p.ch["map"], {}).get("pvp") and not force:
            return                                # towns / peace zones: no PVP (any level may fight elsewhere)
        if auto and self.player_basic_remote(p, target_oid, tp, force, mult, reach, add):
            return
        x, y = tp.pos
        self._attack_player(p, tp, force, mult, add=add, blow=blow)
        if sweep: self.sweep(p, mp, x, y, sweep, target_oid, mult, reach)

    def _attack_monster(self, p, mp, m, force, mult, reach, add=0, fixed=None, attacker_id=None, aggro_id=None, blow=None):
        """add = a skill's flat bonus damage (combo-table Arg3), fixed = exact damage (poison ticks), blow as in player_attack."""
        if m.team and not p.may_hit_guard(m):
            return
        if (m.guard or m.brick and mp.id == SG.MAP) and not self.siege.may_hit(p, m):
            return                                # Genoa Castle: gates, pendants and guards
        if m.brick and not force:                 # doors and walls: an open one is not there, most cannot be broken
            if not m.shut() or m.st["resist"] >= 100:
                return
            mult *= (100 - m.st["resist"]) / 100
        now = time.monotonic()
        ch = p.ch
        if fixed is None:
            kind, el, pct = (blow or (None, None, 0))[:3]
            dmg, crit = p.hit(m, kind, el, pct, add, mult=mult)
            if dmg and m.statuses: dmg = CO.taken(m, dmg)
        else:
            dmg, crit = max(0, int(fixed)), False
        if fixed is None: CO.reveal(p) if CO.hidden(p) else None
        dmg_kind = (0 if attacker_id else 3) if fixed is not None else (1 if crit else 0)     # a summoned creature's blow: red, as its owner's
        if force:
            dmg = m.hp
        dmg = int(dmg)
        m.hp = max(0, m.hp - dmg)
        m.last_hit = now
        p.last_combat = now
        if m.brick and mp.id == SG.MAP: self.siege.hit(m, p, dmg)
        if fixed is None and not force and attacker_id is None:
            if self.servants: self.servant_assist(p, m)
            SE.spell_on_hit(self, p, mp, m)               # Aloken attack spells (Increase Range, ...)
            if m.statuses and dmg: CO.struck(self, p, m, dmg)
        if m.hp <= 0:
            m.dead = True
            m.target = None
            m.dest = None
            m.moving = False
            m.respawn_at = now + m.respawn_s
            m.corpse_at = now + 6.0
            self.send_kill(mp.id, attacker_id or ch["id"], m.oid, dmg, m.x, m.y, style=MON_STYLE, dmg_kind=dmg_kind,
                           hit_fx=self.attacker_hit_fx(p) if fixed is None else 0xFF,
                           material=m.st.get("material", 20))
            if m.team:
                return p.arena.guard_down(m)
            if m.guard:
                return self.siege.guard_down(m)
            if m.brick and mp.id == SG.MAP:
                return self.siege.down(m, p)
            if m.brick:
                return self.dungeons.on_brick_killed(mp, m, p)
            PA.share_exp(self, p, m, lambda q: int(m.st["exp"] * self.effective_exp_rate() * self.advertising_exp() * m.exp_mult * q.exp_bonus()))
            try: MPT.award(self, p, m)
            except Exception: log.exception("points")
            try:
                self.monster_drops(mp, m, p.ch["id"])
                ev = getattr(self, "events", None)
                if ev:
                    ev.on_monster_killed(mp, m, p)
            except Exception:
                log.exception("drops")
            try:
                df = getattr(self, "deadfront", None)
                if df:
                    df.on_monster_killed(mp, m, p)
            except Exception:
                log.exception("deadfront kill hook")
            try:
                dg = getattr(self, "dungeons", None)
                if dg:
                    dg.on_monster_killed(mp, m, p)
            except Exception:
                log.exception("dungeons kill hook")
            # variant bonus drops (rolled Argates/Mavrics on elites, level-scaled socket gems on elemental/size variants)
            if m.variant:
                rate = self.effective_drop_rate()
                v_drops = VR.roll_variant_drops(m.variant, m.st["level"], rate)
                for drop_idx in v_drops:
                    self.drop_item(mp.id, m.x + random.uniform(-0.8, 0.8), m.y + random.uniform(-0.8, 0.8),
                                   I.new_item(drop_idx), owner=None)
                gear = VR.roll_gear(m.variant, m.st["level"], rate)     # +1 / +2 pieces on elites
                for drop_idx in gear:
                    self.drop_item(mp.id, m.x, m.y, GR.roll(drop_idx, None, m.idx, m.variant), owner=None)
                if v_drops or gear:
                    log.info("%s killed variant %s %s, dropped %s", ch["name"], m.variant, m.st["name"], v_drops + gear)
            # Shadow Akris defeated
            if self.shadow_akris and self.shadow_akris["monster"].oid == m.oid:
                self.herald("The shadows lift: {%s} has slain the {Shadow Akris}!" % ch["name"], "C8A0FF", "FF4060")
                ch["dcoin"] = ch.get("dcoin", 0) + 500
                self.shadow_akris = None
                self._shadow_next = now + random.uniform(600, 1800)
            for q in PA.hunters(self, p, m):
                q.on_monster_killed(m)       # quest hunts: the party members nearby as well
                if hasattr(q, "quest_drop_items_for"):
                    for q_iid in q.quest_drop_items_for(m):
                        self.drop_item(mp.id, m.x + random.uniform(-0.6, 0.6), m.y + random.uniform(-0.6, 0.6),
                                       I.new_item(q_iid, 1), owner=q.ch["id"])
            # D-shop coin: 1 coin silently for mobs around player level or higher (white/red name, not green).
            # The client turns a mob name green at 9+ levels below the player (checked live: -8 white, -9 green).
            if m.st["level"] >= ch["level"] - DCOIN_KILL_MAX_BELOW:
                ch["dcoin"] = ch.get("dcoin", 0) + 1
        else:
            m.returning = False
            if aggro_id or not m.target:
                want = aggro_id or ch["id"]
                if m.target != want:
                    tp = self.players.get(want)
                    if not tp or self.aggro_count(mp, want) < self.max_aggro_for(tp):
                        m.target = want
                        m.dest = None
                        m.moving = False
                        m.next_atk = now + 0.6
            # Keep the monster's current chase / swing going (see continue_mi); never a hit reaction.
            self.send_damage(mp.id, attacker_id or ch["id"], m.oid, dmg, m.hp, m.x, m.y,
                             mi=continue_mi(m.last_mi, m.x, m.y, m.dir, style=MON_STYLE),
                             hit_fx=self.attacker_hit_fx(p) if fixed is None else 0, dmg_kind=dmg_kind)

    def _attack_player(self, p, tp, force, mult, add=0, blow=None):
        now = time.monotonic()
        kind, el, pct, rate = tuple(blow or (None, None, 0)) + (None,) * (1 if not blow or len(blow) < 4 else 0)
        dmg, crit = p.hit(tp, kind, el, pct, add, pvp=True, mult=mult, pcrate=rate)        # 0 = blocked or missed
        dmg_kind = 1 if crit else 0
        if force:
            dmg = tp.ch["hp"]
        elif tp.god or time.monotonic() < getattr(tp, "shelter", 0) or CSY.loading(tp):
            dmg = 0
        elif dmg:
            far = (kind or p.basic_kind()) != "melee"
            dmg = CO.taken(tp, max(1, int(dmg * (1 - min(90, getattr(tp, "pk_resist", 0)) / 100.0))), far, pvp=True)    # A11: PK / PvP tolerance
        through = dmg if force else tp.shield_hit(dmg)
        tp.ch["hp"] = max(0, tp.ch["hp"] - through)
        tp.last_combat = now
        p.last_combat = now
        tp.__dict__.setdefault("_fought", {})[p.ch["id"]] = now; p.__dict__.setdefault("_fought", {})[tp.ch["id"]] = now
        if CO.hidden(p): CO.reveal(p)
        if tp.ch["hp"] > 0: CO.struck(self, p, tp, dmg)
        tx, ty = tp.pos
        self.send_damage(tp.ch["map"], p.ch["id"], tp.ch["id"], dmg, tp.ch["hp"], tx, ty, mp_left=tp.ch["mp"],
                         mi=continue_mi(tp.last_mi, tx, ty, tp.ch.get("dir", 0), extrapolate=True),
                         hit_fx=self.attacker_hit_fx(p), dmg_kind=dmg_kind)
        if tp.ch["hp"] <= 0 and DU.fighting(p, tp):
            tp.duel_fall(p)                                       # down, not dead: no revive window, no reward
            return self.send_kill(tp.ch["map"], p.ch["id"], tp.ch["id"], dmg, tx, ty, window=1, dmg_kind=dmg_kind,
                                  hit_fx=self.attacker_hit_fx(p), material=20)
        if tp.ch["hp"] <= 0:
            tp.die()
            self.send_kill(tp.ch["map"], p.ch["id"], tp.ch["id"], dmg, tx, ty, window=int(bool(tp.arena and tp.arena.colosseum)), dmg_kind=dmg_kind,
                           hit_fx=self.attacker_hit_fx(p), material=20)
            log.info("%s killed player %s (PVP)", p.ch["name"], tp.ch["name"])
            if p.arena and not p.arena.killed(p, tp):
                return                                    # the same victim again within a minute
            # D-shop coin: 100 coins for a PVP kill
            p.ch["dcoin"] = p.ch.get("dcoin", 0) + 100


# The chat box breaks a line at 306 pixels, also inside a word.  Colour tags do not count (a11ui/announce.cpp); behind the
# [Sys] prefix 230 are left.  Tahoma 11 widths of the characters 32..126, one hex digit each.
CHAT_FONT = "34486b72446844446666666666448885a7677667745658786876677a666444866665664662352866664546686655458"
CHAT_FIRST, CHAT_LINE = 230, 300


def chat_wrap(text, first=CHAT_FIRST):
    """The text in pieces that end between words and fit one chat line each."""
    px = lambda t: sum(int(CHAT_FONT[ord(c) - 32], 16) if 32 <= ord(c) < 127 else 6 for c in t if c not in "{}")   # braces: World.herald
    out = [""]
    for word in text.split():
        cand = (out[-1] + " " + word).strip()
        if out[-1] and px(cand) > (first if len(out) == 1 else CHAT_LINE):
            out.append(word)
        else:
            out[-1] = cand
    return [l for l in out if l]


# A11's own spelling


class GameSession(CB.CombatMixin, ClientSyncMixin, VoiceMixin, DU.DuelMixin, SH.ShieldMixin, PA.PartyMixin, FS.FishingMixin, MSN.MessengerMixin, SV.ServantSessionMixin, CI.CashItemMixin, SE.StatusMixin, QM.QuestMixin, UP.UpgradeMixin, OP.OptionMixin, SL.SealMixin, SK.SocketMixin, DS.DShopMixin, QuickSellMixin, QuickStoreMixin, MK.MarketMixin, TRD.TradeMixin, AH.AuctionMixin, ML.MailMixin, VH.VehicleMixin, PT.PetMixin, GL.GuildMixin, SQ.SquareMixin, CL.ColosseumMixin, PP.PartyPvpMixin, SG.SiegeMixin, DF.DeadFrontMixin, DG.DungeonMixin, InventoryMixin, Session):
    server_name = "game"
    entered_at = siege_seen = 0.0  # when the last map was entered, and for which of them siege.py has told the pendants' owners
    HANDLERS = {0x4000000: "on_lock", 0x4000006: "on_unlock", 0x9020000: "on_enter_ready", 0x50d0000: "on_move",
                0x6000000: "on_attack", 0x600000c: "on_servant_hit", 0x5060007: "on_respawn_req", 0x50d0003: "on_chat", 0x50d0006: "on_shout", 0x50d0002: "on_sector", 0x5060000: "on_whisper",
                0x5060011: "on_stat_apply", 0x5060002: "on_stat_up", 0x6040000: "on_skill",
                0x5150008: "on_skill_cast", 0x515000a: "on_skill_step",
                0x5150002: "on_skill_levelup", 0x5150004: "on_skill_slot_set", 0x5150006: "on_skill_slot_clear",
                0x5050005: "on_npc_quest", 0x5050001: "on_npc_talk", 0x5050003: "on_npc_job", 0x515000f: "on_skill_reset", 0x506000d: "on_stat_reset", 0x5160000: "on_warp_trigger", 0x5170001: "on_teleport_pick", 0x52c0001: "on_exchange_req", 0x52c0005: "on_exchange_req", 0x52c0003: "on_exchange_close",
                0x5050007: "on_talk_close", 0x5280008: "on_dialog_close_528", 0x5300015: "on_dialog_close_530",
                
                0x5300002: "on_dialog_530_act", 0x5300005: "on_dialog_530_warp",
                0xf020007: "on_dialog_close_f02_7", 0xf02000a: "on_dialog_close_f02_a",
                0xf02000d: "on_dialog_close_f02_d", 0xf020010: "on_dialog_close_f02_10",
                0x50d0001: "on_click", 0x50d0004: "on_click", 0x5330000: "on_ping", 0x5180004: "on_status_frame",
                0x50a0001: "on_shop_buy_req", 0x50a0003: "on_shop_sell_req", 0x50a0005: "on_shop_close_req",
                0x10000001: "on_shop_special_buy",
                0x0c000000: "on_mail_list", 0x0c000003: "on_mail_count",
                0x0c000005: "on_mail_read", 0x0c000007: "on_mail_get_item",
                0x0c000009: "on_mail_get_money", 0x0c00000b: "on_mail_delete",
                0x51f0000: "on_mail_ready", 0x51f0001: "on_mail_close", 0x51f0010: "on_mail_send",
                0x50a0007: "on_shop_bulk_buy", 0x6020001: "on_action_target", 0x5120003: "on_remote_delete",
                0x6020002: "on_remote_contact", 0x509000a: "on_stat_req",
                0x509000b: "on_stat_resp", 0x5010000: "on_inven_req", 0x5010002: "on_inven_action",
                0x51b0000: "on_agency_51b_0", 0x51b0002: "on_agency_51b_2", 0x51b0004: "on_agency_51b_4",
                0x51b0006: "on_agency_51b_6", 0x51b000e: "on_agency_51b_e",
                0x3020004: "on_check_302_4", 0x3020006: "on_check_302_6", 0x3020008: "on_check_302_8"}
    NAMES = {0x4000000: "LOCK_REQ", 0x4000002: "LOCK_ACK_START", 0x4000003: "LOCK_ACK_END",
             0x4000006: "UNLOCK_REQ", 0x4000007: "UNLOCK_ACK",
             0x2040000: "PC_INFO", 0x2040001: "PC_SUIT", 0x2060002: "PC_NAME", 0x50d0007: "ENTER_OK",
             0x9020000: "ENTER_READY", 0x20081: "HANDSHAKE_REPLY", 0x20005: "ACK", 0x20084: "PONG",
             0x5040000: "MON_APPEAR", 0x5050000: "NPC_APPEAR", 0x5050005: "NPC_QUEST_REQ", 0x5050006: "NPC_QUEST_ACK",
             0x6000000: "ATTACK", 0x6000100: "DAMAGE", 0x6000007: "HIT", 0x6000005: "KILL",
             0x5090004: "EXP_GAIN", 0x5160000: "WARP_REQ", 0x5160001: "WARP_ACK", 0x5280004: "WARP", 0x50d0000: "MOVE", 0x204000f: "PC_SKILLS",
             0x2040010: "PC_SKILLSLOT", 0x5060011: "STAT_APPLY", 0x5060012: "STAT_APPLY_ACK",
             0x5060002: "STAT_UP", 0x5060003: "STAT_UP_ACK", 0x6040000: "SKILL_RESULT",
             0x50d0001: "CLICK", 0x50d0004: "CLICK2", 0x5330000: "PING",
             0x50a0001: "SHOP_BUY", 0x50a0003: "SHOP_SELL", 0x50a0005: "SHOP_0005",
             0x50a0007: "SHOP_BULK_BUY", 0x50a0000: "SHOP_OPEN", 0x50a0002: "SHOP_BUY_ACK", 0x50a0004: "SHOP_SELL_ACK", 0x5050003: "NPC_JOB", 0x6020001: "ACTION_TARGET", 0x5120003: "REMOTE_DELETE", 0x6020002: "REMOTE_CONTACT", 0x509000a: "STAT_REQ",
             0x509000b: "STAT_RESP", 0x5010000: "INVEN_REQ", 0x5010002: "INVEN_ACTION",
             0x5100001: "PARTY_CREATE", 0x5100003: "PARTY_INVITE", 0x5100005: "PARTY_REFUSE",
             0x5100006: "PARTY_ACCEPT", 0x5100009: "PARTY_LEAVE", 0x510000c: "PARTY_RULE"}

    ch = None
    in_world = False
    left = False                                             # went back to the character select or logged out
    dead = False
    pos = (0.0, 0.0)
    last_combat = 0.0
    next_regen = 0.0
    last_save = 0.0
    hold_until = 0.0
    pending_revive = False
    shop = None
    teleport_npc = None
    exchange_npc = None
    god = False
    last_mi = None          # last MoveInfo the client reported for this player (25 bytes, client clock)

    def god_hidden(self):
        """Monsters do not notice them, strangers do not see them (Invisible Shadow, spectators)."""
        return CO.hidden(self) or bool(SG.watching(self))

    def revive_seen(self):
        """others see the body get up"""
        mi = moveinfo(self.pos[0], self.pos[1], ST_REVIVE, self.ch.get("dir", 0)); self.last_mi = None
        for q in self.server.players_on(self.ch["map"]):
            if q is not self and self.ch["id"] in q.known_pc: q.send(0x50d0000, struct.pack("<I", self.ch["id"]) + bytes(mi).ljust(44, b"\0"))

    def offer_revive(self, by, sk):
        """Recover, Revive: a healer lifts a fallen player where they lie (A9 Revive@Single@Heal: 30 % of HP, MP and shield)."""
        if not self.dead or self.ch["map"] != by.ch["map"]:
            return
        if self.arena and not PA.same(self, by): return by.sys_msg("You cannot revive an enemy.")
        if self.arena and self.arena.colosseum: return by.sys_msg("Nobody gets up again in the Colosseum.")
        self.dead = False; ch = self.ch
        ch["hp"], ch["mp"] = max(1, self.max_hp() * 3 // 10), self.max_mp() * 3 // 10
        self.shield = max(self.shield, self.shield_max() * 3 // 10)
        ch["x"], ch["y"] = int(self.pos[0]), int(self.pos[1])
        self.send_revive(ST_REVIVE); self.send_points(); self.revive_seen()
        self.sys_msg("%s brought you back." % by.ch["name"]); log.info("%s revived %s", by.ch["name"], ch["name"])

    def dist(self, x, y):
        return math.hypot(self.pos[0] - x, self.pos[1] - y)

    # ---------- stats (pc/pcclass.csv) ----------
    def cls(self):
        return pcdata.tables().classes[self.ch["cls"]]

    def weapon(self):
        """The equipped weapon's itemweapon.csv row (suit position 4, or 5 if slot 4 holds ammo/shield),
        or None if the character cannot use it (level / STR / DEX / SPR requirement not met)."""
        fit = dict(self.fit_gear())
        for pos in (pcdata.POS_WEAPON, pcdata.POS_SHIELD):
            w = data().weapons.get(fit[pos]["i"]) if pos in fit else None
            if w:
                return w
        return None

    NO_STATS = "You do not have the stats for this."

    def unfit_weapon(self):
        """The weapon in hand the character lacks the stats (or the level) for, since the gear that raised them came off or a
        buff ended: nobody attacks with it."""
        from . import items as I
        fit = dict(self.fit_gear())
        for pos, it in self.ch.get("suit") or ():
            w = data().weapons.get(I.norm(it)["i"]) if pos in (pcdata.POS_WEAPON, pcdata.POS_SHIELD) and pos not in fit else None
            if w and w["code"] != 14:                                        # a shield only stops protecting
                return w
        return None

    def send_strikes(self):
        """S->C 0x50f0021 {u16 n, n x u16 skill}: the class's skills that are attacks; the client casts none of them with a weapon
        its wearer lacks the stats for (a11ui/stats.cpp)."""
        from .skills import skills
        ids = sorted(i for i, sk in skills().by_idx.items() if sk.cls == self.ch["cls"] and SE.strikes(sk))[:500]
        self.send(0x50f0021, struct.pack("<H", len(ids)) + b"".join(struct.pack("<H", i) for i in ids))

    def may_strike(self, quiet=False):
        """Refuses an attack with such a weapon and says why (the client's own attacks stop before they start: a11ui/stats.cpp)."""
        if self.statuses and CO.unarmed(self):
            return False
        if not self.unfit_weapon():
            return True
        now = time.monotonic()
        if not quiet and now - getattr(self, "_no_stats_at", -9) > 2:
            self._no_stats_at = now
            self.sys_msg(self.NO_STATS)
        return False

    def stat(self, k):
        """str / dex / con / spr with what worn gear and its socket stones add."""
        return self.ch[k] + self.mod("STAT_%s_ADD" % k.upper())

    def max_hp(self):
        hp = pcdata.max_hp(self.ch["cls"], self.ch["level"], self.stat("con")) * (1 + self.mod("HP_MAX_MUL") / 100.0)
        return min(HP_TOP, max(1, int(hp + self.mod("HP_MAX_ADD"))))          # percent first, then the flat points: client 0x64f170

    def max_mp(self):
        mp = pcdata.max_mp(self.ch["cls"], self.ch["level"], self.stat("spr")) * (1 + self.mod("MP_MAX_MUL") / 100.0)
        return min(HP_TOP, max(0, int(mp + self.mod("MP_MAX_ADD"))))

    # ---------- per-tick ----------
    def tick(self, now):
        if now < self.hold_until:
            return
        if now >= getattr(self, "next_expire_check", 0):
            self.next_expire_check = now + 60          # time-limited D-shop items (dshop.expire_items)
            self.expire_items()
        if self.last_mi and self.last_mi[11] == ST_MOVE:
            self.pos = mi_position(self.last_mi)       # client MOVE x/y is where the run STARTED
        mp = self.server.map(self.ch["map"])
        (x, y), known = self.pos, self.known
        for m in [m for oid, m in mp.monsters.items() if oid not in known and not m.dead and -VIEW <= m.x - x <= VIEW and -VIEW <= m.y - y <= VIEW]:
            if self.dist(m.x, m.y) <= VIEW:
                self.known.add(m.oid)
                self.send(m.APPEAR, m.appear()); CO.show_all(self.server, m, self)
                if m.st["hp"] != (data().monsters.get(m.idx) or m.st)["hp"]:      # the client's bar goes by its own table (a11ui/monhp.cpp)
                    self.send(0x50f002b, struct.pack("<IIII", m.oid, m.st["hp"], max(0, m.hp), 0))
                seen = self.__dict__.setdefault("kinds_seen", set())
                if m.idx not in seen and not m.brick:      # let it load the kind's animations now (a11ui/animload.cpp keeps 48 kinds; gates and bars have none: it crashed)
                    if len(seen) >= 40: seen.clear()
                    seen.add(m.idx)
                    self.send(0x50f002c, struct.pack("<IIII", m.oid, 0, 0, 0))
                if m.brick: self.send(0x5270002, m.sync())
                resume = m.resume_move()
                if resume:
                    self.send(0x50d0000, resume)
        for sv in self.server.servants.values():
            if sv.oid not in self.known and not sv.dead and sv.ch["map"] == mp.id and self.dist(sv.x, sv.y) <= VIEW:
                self.known.add(sv.oid)
                self.send(0x5190000, sv.appear())
        for gid, g in mp.ground.items():
            if gid not in self.known and self.dist(g["x"], g["y"]) <= VIEW:
                self.known.add(gid)
                self.send_ground(g)
        dg = getattr(self.server, "dungeons", None)
        for oid, n in mp.npcs.items():
            if oid not in self.known and self.dist(n["x"], n["y"]) <= VIEW + 10:
                if dg and dg.npc_hidden(mp.id, oid):        # opened dungeon door
                    continue
                self.known.add(oid)
                self.send(0x5050000, struct.pack("<IHHHBB", oid, n["idx"], int(n["x"] * 128) & 0xFFFF,
                                                 int(n["y"] * 128) & 0xFFFF, int(n["dir"] / 360 * 256) & 0xFF, 0) +
                          bytes([n.get("juto", 0), 0, 0, 0]))       # +0xc: the state of Juto (siege.py)
        for oid, prt in mp.portals.items():
            if oid not in self.known and self.dist(prt["x"], prt["y"]) <= VIEW + 10:
                self.known.add(oid)
                self.send(0x5230003, self.portal_appear(prt))
        self.pc_view_tick(mp)
        from . import pets
        pets.tick(self, now)
        self.auto_potion_tick(now)
        self.status_tick(now)
        self.duel_tick(now)
        GRD.tick(self, now)
        with CB.still(self):                                # nobody's options change from here on: look them up once
            self.recover(now)
        if now - self.last_save > 30:
            self.last_save = now
            self.server.db.save_char(self.ch)

    def recover(self, now):
        """Shield, HP and MP come back."""
        self.shield_tick(now)
        if not self.dead and now >= self.next_regen:
            self.next_regen = now + 3
            hp, mpp = self.ch["hp"], self.ch["mp"]
            if now - self.last_combat > 5:
                more = CO.healing(self)                                              # "+ n% HP/MP Recovery"
                self.ch["hp"] = min(self.max_hp(), self.ch["hp"] + int(max(1, self.max_hp() / 20) * more))
                if not self.mod("MP_RECOVERY_IMPOSSIBLE"):
                    self.ch["mp"] = min(self.max_mp(), self.ch["mp"] + max(1, int(self.max_mp() / 20 * more * max(0, 1 + self.mod("MP_RECOVERYRATE_MUL") / 100.0))))
            # MP_RECOVERY_ADD (Healing Mastery "raises mana regeneration", 50..250): /10 MP every 3 s, in combat too
            extra = int(sum(v for c, v in self.passive_opts() if c == "MP_RECOVERY_ADD") / 10)
            if extra > 0 and not self.mod("MP_RECOVERY_IMPOSSIBLE"):
                self.ch["mp"] = min(self.max_mp(), self.ch["mp"] + extra)
            if (hp, mpp) != (self.ch["hp"], self.ch["mp"]):
                self.send_points()

    def send_ground(self, g):
        """0x5020000 item / 0x5030002 money appear: +0 u32 id, +4 u16 x*128, +6 u16 y*128, +8 u8, +0xa u16 item index,
        +0xc u32 amount (money), or for an item +0xe u8 sockets, +0xf u8 options (5 = a Legend piece): the stock client ignores those
        two, re/patches/ground_item_rank.py colours the name with them. Header field8 = client clock."""
        xy = struct.pack("<HHBB", int(g["x"] * 128) & 0xFFFF, int(g["y"] * 128) & 0xFFFF, 0, 0)
        if g["kind"] == "item":
            it = I.norm(g["item"]); legend = (I.table().get(it["i"]) or {}).get("rank") == 3
            self.send(0x5020000, struct.pack("<I", g["oid"]) + xy +
                      struct.pack("<HHBB", it["i"], 0, min(4, len(it["s"])), 5 if legend else min(4, len(it["o"]))) + bytes(14),
                      field8=now_ms())
        else:
            self.send(0x5030002, struct.pack("<I", g["oid"]) + xy + struct.pack("<HI", 0, g["amount"]) + bytes(16),
                      field8=now_ms())

    def on_monster_killed(self, m):
        """hook for quests (kill counters). Called when this character kills monster m."""
        if self.ch:
            self.quest_kill(m)

    def send_points(self):
        """0x5090003 ChangePoint (FUN_00537400): +0x10 id, +0x14 HP, +0x18 MP, +0x1c shield, +0x22 u8."""
        self.send(0x5090003, struct.pack("<IiiI", self.ch["id"], self.ch["hp"], self.ch["mp"], self.shield) + bytes(4))

    def gain_exp(self, n):
        if n <= 0:
            return
        ch = self.ch
        # The client (FUN_0061b5f0) does exp(u32) += gain, then levels while exp >= exp.csv need and
        # level < formula.ini wMaxLevel.  Sending 4.29e9 chunks wrapped that u32 (a .level 150 from 20 ended at
        # the wrong level), so every packet carries at most what the current level still needs: one level per
        # packet, exp never above need (< 2^32).  At wMaxLevel the bar stops just short of 100%, like the client.
        from .gamedata import max_level
        cap = max_level()
        ex = data().exp_next
        left, leveled = n, False
        while left > 0:
            need = ex.get(ch["level"])
            if need is None or ch["level"] >= cap:
                part = min(left, max(0, (need or 1) - 1 - ch["exp"]))
                if part:
                    self.send(0x5090004, struct.pack("<I", part) + bytes(12))
                    ch["exp"] += part
                break
            part = min(left, need - ch["exp"])
            if part > 0:
                self.send(0x5090004, struct.pack("<I", part) + bytes(12))
                ch["exp"] += part
                left -= part
            if ch["exp"] >= need:
                ch["exp"] -= need
                ch["level"] += 1
                leveled = True
        if leveled:
            # the client raises its own level/max HP and adds the stat/skill points itself; mirror the points
            pcdata.ensure_char(ch)
            ch["hp"], ch["mp"] = self.max_hp(), self.max_mp()
            self.send_points()
            log.info("%s reached level %d", ch["name"], ch["level"])
            # 0x5090001 {u32 actor id} (handler 0x537140 -> 0x53a7e0): posts CActorLevelUpMsg = the level-up
            # flare + sound on that PC, for us and for everyone who sees us (never send a monster id: crash)
            self.server.combat_broadcast(ch["map"], ch["id"], 0, 0x5090001, struct.pack("<I", ch["id"]) + bytes(12),
                                         *self.pos)
            self.server.db.save_char(ch)
            self.auto_unlock_skills(ch)
            self.notify_guild_update()
            self.broadcast_look()
            self.refresh_npc_quest_icons()
            self.send_quest_notice()

    # re/patches/level_reload.py: 0x5090004 {u32 0, u32 RELOAD_MAGIC} makes the client run its "Choose
    # Character" action, i.e. a full reload of the character from the server's records.
    RELOAD_MAGIC = 0x43444C52

    def reload_character(self, note=None):
        """Save and send the client to Character Select so it reloads level/stats/skills (the client has no
        packet that lowers its level in game).  The player picks the character again to continue."""
        if note:
            self.sys_msg(note)
        self.save()
        self.send(0x5090004, struct.pack("<II", 0, self.RELOAD_MAGIC) + bytes(8))

    def set_level(self, target):
        """GM/rebirth: set the level directly (any direction, up to exp.csv's last row), keep the
        character consistent, then reload the client.  Returns the level set."""
        ch = self.ch
        ex = data().exp_next
        from .gamedata import max_level
        target = max(1, min(int(target), max(ex) if ex else 250, max_level()))   # formula.ini wMaxLevel
        ch["level"], ch["exp"] = target, 0
        base = pcdata.base_stats(ch["cls"])
        earned = (target - 1) * pcdata.stat_per_level() + ch.get("bonus_statpoint", 0) + pcdata.grade_points(ch)[0]
        if sum(ch[k] - v for k, v in base.items()) > earned:      # over budget after a decrease: refund all
            ch.update(base)
        pcdata.ensure_char(ch)
        ch["hp"], ch["mp"] = self.max_hp(), self.max_mp()
        log.info("%s level set to %d", ch["name"], target)
        self.reload_character("Level set to %d. Reloading your character - select it again to continue." % target)
        return target

    def auto_unlock_skills(self, ch, send=True):
        """Grant (at skill level 1) every skill of this class whose level-1 PC level is reached and whose
        prerequisites are known at the required level -- replaces buying skill books from the teachers.
        Called at login (before LoadSkill, send=False), on level up and after a skill level-up (prerequisites).
        Free on both sides: tools/patch_skill_free_unlock.py sets every level-1 SPCostLevelUp to 0, because the
        client subtracts that cost itself on 0x5150001 and its SP can not be corrected mid-session.
        Off unless config.json "auto_learn_skills": true."""
        if not self.server.cfg.get("auto_learn_skills", False):
            return []
        from .skills import skills
        skdata = skills()
        known = {s[0]: s[1] for s in ch.get("skills", [])}
        new_skills = []
        tree = skdata.tree_files()           # skills on the client's skill-window tree (SkillTable.csv)
        cands = sorted((sk for sk in skdata.by_idx.values()
                        if sk.cls == ch["cls"] and sk.file.lower() in tree and sk.idx not in known and sk.idx not in FS.FISHING_SKILLS.values()
                        and sk.levels.get(1)),
                       key=lambda sk: sk.levels[1]["pclv"])
        changed = True
        while changed:                      # prerequisites first: the client refuses a skill whose req is unknown
            changed = False
            for sk in cands:
                if sk.idx in known:
                    continue
                row = sk.levels[1]
                if ch["level"] < row["pclv"] or row["sp"] > 0:
                    continue
                if any(known.get(r, 0) < l for r, l in row.get("req", [])):
                    continue
                ch["skills"].append([sk.idx, 1])
                known[sk.idx] = 1
                new_skills.append(sk.idx)
                changed = True
                log.info("%s auto-unlocked %s at PC level %d", ch["name"], sk.file, ch["level"])
        if send:
            for idx in new_skills:
                self.send(0x5150001, struct.pack("<H", (idx << 4) | 1) + bytes(14))
        if new_skills:
            if send:
                self.sys_msg("New skill%s unlocked: %s" % ("s" if len(new_skills) > 1 else "", ", ".join(
                    getattr(skdata.by_idx[i], "en_name", "") or skdata.by_idx[i].file[6:-4] for i in new_skills)))
            self.server.db.save_char(ch)
        return new_skills

    def portal_return_target(self):
        """Where the town's Return Portal NPC (job 16) sends the player:
        1. the spot of the portal they last used (cash Portal Scroll, while that portal is alive), else
        2. the newest still-alive cash portal spot, else
        3. the spot an etc Portal Scroll was read at (one use: consumed here)."""
        ch, now = self.ch, time.time()
        back, until = ch.get("portal_back"), ch.get("portal_back_until")
        spots = [s for s in ch.get("portal_spots", []) if s.get("until", 0) > now]
        ch["portal_spots"] = spots
        if back and until and until > now:
            return tuple(back)
        if spots:
            s = spots[-1]
            return (s["map"], s["x"], s["y"])
        if back and not until:                 # etc Portal Scroll: single use
            ch.pop("portal_back", None)
            return tuple(back)
        ch.pop("portal_back", None)
        ch.pop("portal_back_until", None)
        return None

    def die(self):
        self.trade_drop()
        self.duel_leave()
        self.get_off()                         # the client ends its own ride when its player falls (0x535e50)
        self.dead = True
        self.fell_at = time.monotonic()
        PT.cancel_delay(self)
        PT.despawn(self)
        self._pet_out = False
        log.info("%s died", self.ch["name"])
        # the revive window is opened by the 0x6000005 kill packet (send_kill); its button sends 0x5060007

    def warp(self, map_id, x, y, reply=None):
        """0x5280004: +0 u8, +4 u32 exp, +8 HP, +0xc MP, +0x10 u32 shield, +0x14 u16, +0x16 u16 map, +0x18 x, +0x1a y.
        reply = (message, payload) of another packet that makes the client change its map"""
        ch = self.ch
        old_map = ch["map"]
        if map_id >= SQ.INSTANCE and not (self.arena and self.arena.map == map_id) and not self.server.dungeons.may_be(self, map_id):
            map_id, x, y = self.town()                    # a portal back into a battle that is over
        if map_id == SG.MAP and self.server.siege.closed_for(self):
            map_id, x, y = self.town(); reply = None      # nobody else enters the castle during its siege
        self.server.square.moved(self, map_id)
        if map_id != old_map: self.duel_leave()
        PT.cancel_delay(self)
        self.fishing_cancel()
        self.trade_drop()
        self.shut_shop_search()
        ch["map"], ch["x"], ch["y"] = map_id, int(x), int(y)
        if map_id != old_map: CO.left_map(self)
        self.pos = (float(x), float(y))
        self.last_mi = None
        self.known = set()
        self.known_pc = set()
        self.forget_me_for_viewers()
        self.hold_back()                              # map reload on the client
        self.send(*(reply or (0x5280004, struct.pack("<B3xIiiIHHHH", 0, ch["exp"], ch["hp"], ch["mp"], self.shield, 0, SQ.client_map(map_id), int(x), int(y)))))
        df = getattr(getattr(self, "server", None), "deadfront", None)
        if df:
            df.on_player_leave_map(self, old_map, map_id)
        dg = getattr(getattr(self, "server", None), "dungeons", None)
        if dg:
            dg.on_player_leave_map(self, old_map, map_id)
        self.notify_guild_update()

    # ---------- other players ----------
    def forget_me_for_viewers(self):
        """Before any warp/teleport: every client that shows us drops our actor (0x50d0005); their pc_view_tick
        re-sends it at the new spot once our map load (hold_until) is over.  Without this a same-map warp left
        other clients showing us frozen at the old position (players looked invisible / out of sync)."""
        cid = self.ch["id"]
        me = struct.pack("<I", cid)
        server = getattr(self, "server", None)
        if server and getattr(server, "servants", None):
            server.servant_carry(self)                    # a summoned creature comes along
        for q in list(server.players.values() if server else ()):
            if q is not self and cid in getattr(q, "known_pc", ()):
                q.known_pc.discard(cid)
                q.known.discard(cid)
                q.send(0x50d0005, me)

    def pc_appear(self):
        """The three-packet PC enter the client buffers and builds on the last one (client 0x53bb50 -> 0x53b740).
        Payload offsets (header excluded):
          0x5080000: +0 u32 id, +4..+0x2f look block (+0x2e u8 CLASS, used to pick the model), +0x30 u8, +0x31 u8,
                     +0x32 u8, +0x34/+0x36/+0x38 u16, +0x3a/+0x3b/+0x3c u8, +0x3d char[33] (title), +0x60 char[25] NAME
          0x5090000: +0 u32 id, +4/+8/+0xc u32, +0x10 u32, +0x14..+0x1b u8[8] status effect ids
          0x5070000: +0 u32 id, +4 MoveInfo (25 bytes), +0x20 char[] guild (optional)
        Verified with Frida: the actor registry add (0x53b94d) returns 1."""
        ch = self.ch
        name = pcdata.session_name(self).encode("latin-1", "replace")[:24]
        a = bytearray((self.look_record() + name.ljust(25, b"\0")).ljust(0x80, b"\0"))
        # Unused padding +0x7a..+0x7b carries u16 player level for nameplate_mods.py (Mod 6), +0x7c u16 grade for a11ui/names.cpp
        struct.pack_into("<HH", a, 0x7a, max(1, min(int(ch.get("level", 1)), 0xFFFF)), ch.get("grade", 0))
        b = struct.pack("<I", ch["id"]) + bytes(0x1c)
        x, y = self.pos
        mi = self.last_mi if self.last_mi and len(self.last_mi) == 25 and self.last_mi[11] != ST_SKILL else moveinfo(x, y, ST_STAND, ch.get("dir", 0))
        # +0x20: market (player shop) title, shown over a seller in MoveInfo state 0x11 (OPENMARKET)
        title = self.market_title().encode("latin-1", "replace")[:24]
        c = struct.pack("<I", ch["id"]) + mi + bytes(3) + title.ljust(0x20, bytes(1))
        return ((0x5080000, bytes(a)), (0x5090000, b), (0x5070000, c))

    def look_record(self):
        """The 0x60-byte look record shared by the PC enter (0x5080000) and the PC look change (0x5080001, client
        0x537720): +0 u32 id, +4 22 x u16 look parts (+0x2e u8 class), +0x30 u8 style (= MoveInfo +0x0a, the
        Style::Provider byte), +0x31 u8, +0x32 u8 aura flag (1 = effect 0x23/3), +0x34 u16 mark_bg,
        +0x36 u16 mark_icon, +0x38 u16 mark_effect (1100..1120 or 0), +0x3a u8 guild_rank, +0x3b u8 guild_level,
        +0x3c u8 RIDING PART (look +0x76: 7..10 = vehicle part), +0x3d char[33] guild_name."""
        ch = self.ch
        look = bytearray(44)
        for idx, item in GameSession.look_parts(self).items():
            struct.pack_into("<H", look, 2 * idx, item)
        look[0x2a] = ch["cls"] & 0xFF
        part = self.riding_part()
        if part:
            struct.pack_into("<H", look, 2 * part, self.mount_item()["i"])
        style = self.expected_style()
        m_bg, m_icon, m_eff, g_rank, g_lv, g_name = (
            self.guild_look_fields() if hasattr(self, "guild_look_fields") else (0, 0, 0, 0, 0, "")
        )
        gname_b = g_name.encode("latin-1", "replace")[:32].ljust(33, b"\0")
        a = (struct.pack("<I", ch["id"]) + bytes(look) + bytes([style, 0, 0, 0])
             + struct.pack("<HHHBBB", m_bg, m_icon, m_eff, g_rank, g_lv, part) + gname_b)
        return a.ljust(0x60, b"\0")

    # Look part index for each suit position, read from the client's own look struct (PC info +0x1a, built from
    # LoadSuit; Frida on 0x526700, 2026-12-12): helmet..boots 8..12 -> 2..6, pos 6 -> 7, pet 7 -> 8, 19 -> 9,
    # 20 -> 10, costume 18 -> 11.  Parts 0/1 are the left/right hand.  Accessories (0-3), the second weapon set
    # (13/14) and potion slots (15-17) are not part of the look.
    LOOK_POS = {8: 2, 9: 3, 10: 4, 11: 5, 12: 6, 6: 7, 7: 8, 19: 9, 20: 10, 18: 11}
    # The hands follow the client's own rule (Frida on 0x5272b0, 2026-12-17): bow, shield and bolts go left, arrows and crossbow right;
    # two other weapons lie slot 4 left / slot 5 right, a single one is always right, whichever slot it is in.  The client draws the
    # second half of twin swords, gauntlets, dual blades, orbs and katars from the RIGHT part only.
    LEFT_HAND_CODES = (10, 14, 16)      # bow, shield, bolts

    def look_parts(self):
        """{look part index: item index} for the PC look record other clients build our model from."""
        out, hands = {}, []
        for pos, it in sorted(((p, i) for p, i in self.ch.get("suit", [])), key=lambda e: e[0]):
            idx = it.get("i", 0) if isinstance(it, dict) else 0
            if not idx:
                continue
            if pos in GameSession.LOOK_POS:
                out[GameSession.LOOK_POS[pos]] = idx
            elif pos in (4, 5):
                if (I.table().get(idx) or {}).get("code") in GameSession.LEFT_HAND_CODES:
                    out[0] = idx
                else:
                    hands.append(idx)
        if hands:
            out[1] = hands[-1]
        if len(hands) == 2:
            out[0] = hands[0]
        body = TU.body(self)
        if body:
            out[TU.COSTUME] = body                           # the Trans-Up's body covers armour and costume
        return out

    def expected_style(self):
        """Return the valid animation Style byte (+0x30 in look_record / +0x0a in MoveInfo) for this character.
        Never returns style 23 (fishing rod pose) unless a fishing rod is actually equipped in suit slot 4/5."""
        if hasattr(self, "fishing_rod") and self.fishing_rod():
            return 23
        if self.last_mi and len(self.last_mi) == 25:
            st = self.last_mi[10]
            if st != 23 and st != 0:
                return st
        return self.held_style()

    def held_style(self):
        """Style of the weapons in the hands (weapon_style)."""
        worn = [I.table().get(it.get("i", 0)) for pos, it in self.ch.get("suit", []) if pos in (4, 5) and isinstance(it, dict)]
        return weapon_style(t.get("code", -1) for t in worn if t and t.get("type") == 4)

    def broadcast_look(self, include_self=False):
        """Send S->C 0x5080001 look_record() to viewers (and optionally self for mount/guild changes).
        Defaults to include_self=False so 0x5080001 never clobbers the local player's active weapon pose."""
        if not self.ch:
            return
        # Append u16 level at +0x60 for nameplate_mods.py (Mod 6: live remote level updates), u16 grade at +0x62 for a11ui/names.cpp
        rec = self.look_record() + struct.pack("<HH", max(1, min(int(self.ch.get("level", 1)), 0xFFFF)), self.ch.get("grade", 0))
        for q in self.server.players_on(self.ch["map"]):
            if (include_self and q is self) or (q is not self and self.ch["id"] in getattr(q, "known_pc", ())):
                q.send(0x5080001, rec)

    def pc_view_tick(self, mp):
        """Show the players near me, forget the ones that left (0x50d0005)."""
        gone = []
        for oid in list(self.known_pc):
            q = self.server.players.get(oid)
            if not q or not q.in_world or q.ch["map"] != mp.id or self.dist(*q.pos) > VIEW + 4:
                gone.append(oid)
        if gone:
            self.known_pc.difference_update(gone)
            self.known.difference_update(gone)
            self.send(0x50d0005, b"".join(struct.pack("<I", o) for o in gone))
        if self.dead and not self.in_world:
            return
        for q in self.server.players_on(mp.id):
            if (q is self or q.ch["id"] in self.known_pc or not CO.sees(self, q) or self.dist(*q.pos) > VIEW
                    or time.monotonic() < q.hold_until):          # still loading a warp: shown once it's there
                continue
            self.known_pc.add(q.ch["id"])
            self.known.add(q.ch["id"])
            for msg, pl in q.pc_appear():
                self.send(msg, pl)
            CO.show_all(self.server, q, self)
            if getattr(q, "riding", False):
                self.send(0x52a0008, struct.pack("<IB", q.ch["id"], 1) + bytes(11))

    # ---------- handlers ----------
    async def on_move(self, p, f8):
        """0x50d0000 (size 0x30): +0 u32 object id, +4 MoveInfo{u32 time, u16 x*128, u16 y*128, u8 dir, u8, u8, u8 st}"""
        oid, t, x, y, d = struct.unpack_from("<IIHHB", p, 0)
        if self.ch and oid == self.ch["id"]:
            ox, oy = self.pos
            nx, ny = x / 128.0, y / 128.0
            if self.stale_step(nx, ny):
                return
            self.on_first_step()
            if (nx - ox) ** 2 + (ny - oy) ** 2 > 0.04:
                PT.cancel_delay(self)
            self.ch["x"], self.ch["y"], self.ch["dir"] = x // 128, y // 128, d
            self.pos = (nx, ny)
            self.last_mi = bytes(p[4:29])
            for q in self.server.players_on(self.ch["map"]):
                if q is not self and self.ch["id"] in getattr(q, "known_pc", ()):
                    q.send(0x50d0000, bytes(p))
        elif self.ch:
            sv = self.own_servant(oid)
            if sv:
                self.servant_client_move(sv, p)

    async def on_chat(self, p, f8):
        """0x50d0003 C->S: +0 u32 speaker id, +4 u16 length incl. NUL, +6 u16 ?, +8 text.
        S->C is the same record (handler 0x7621c0 shows "<name of actor +0x10> : text")."""
        oid, n, kind = struct.unpack_from("<IHH", p, 0)
        text = p[8:8 + n].split(b"\0")[0].decode("latin-1", "replace")
        if not self.ch:
            return
        log.info("chat %s: %s", self.ch["name"], text)
        from . import gm
        if gm.handle(self, text):
            return
        if gm.muted_for(self):
            return self.sys_msg("You are muted for %d more minute(s)." % (gm.muted_for(self) // 60 + 1))
        from . import a11items
        if a11items.megaphone(self, text):
            return
        t = text.encode("latin-1", "replace")
        self.server.broadcast(self.ch["map"], 0x50d0003, struct.pack("<IHH", self.ch["id"], len(t) + 1, kind) + t + b"\0")

    async def on_sector(self, p, f8):
        """0x50d0002 C->S {u32 actor, u16 sector}: somebody crossed the border of a sector of the client's map (0x53ed60, 0x549110).  What is
        seen goes by distance here, there is nothing to answer."""

    SHOUT_DELAY = 10.0          # seconds; the client has the same (0x763130)

    async def on_shout(self, p, f8):
        """0x50d0006 C->S, a chat line beginning with '!': +0 u8 length of the name, +1 u8 length of the text, +4 name, text (no NULs, 0x765160).
        S->C is the same record (0x761b80): "name : text" in the colour of shouts, for everybody in the world."""
        if not self.ch or len(p) < 4 or not getattr(self, "in_world", False):
            return
        text = bytes(p[4 + p[0]:4 + p[0] + p[1]]).split(b"\0")[0].strip()
        if not text:
            return
        from . import gm
        if gm.muted_for(self):
            return self.sys_msg("You are muted for %d more minute(s)." % (gm.muted_for(self) // 60 + 1))
        now = time.monotonic()
        if now - getattr(self, "shouted", -1e9) < self.SHOUT_DELAY - 1:
            return self.sys_msg("You can shout again in %d seconds." % max(1, round(self.SHOUT_DELAY - now + self.shouted)))
        self.shouted = now
        name = pcdata.session_name(self).encode("latin-1", "replace")[:24]; text = text[:250 - len(name)]
        log.info("shout %s: %s", self.ch["name"], text.decode("latin-1"))
        rec = bytes([len(name), len(text), 0, 0]) + name + text
        for q in list(self.server.players.values()):
            if q.ch and getattr(q, "in_world", False):
                q.send(0x50d0006, rec)

    async def on_whisper(self, p, f8):
        """0x5060000 C->S whisper ("Name text): +0 u8 sender len, +1 u8 target len, +2 u8 text len, +3 u8 (unused),
        +4 sender, target, text (no NULs).  S->C 0x5060000 is the same record (handler 0x761e20 shows it in the
        target's chat); 0x5060001 (no fields read, 0x7617f0) = "Cannot send the whisper." to the sender."""
        if not self.ch or len(p) < 4:
            return
        ls, lt, lx = p[0], p[1], p[2]
        tname = bytes(p[4 + ls:4 + ls + lt]).decode("latin-1", "replace")
        text = bytes(p[4 + ls + lt:4 + ls + lt + lx]).decode("latin-1", "replace")
        from . import gm
        if gm.muted_for(self):
            return self.sys_msg("You are muted for %d more minute(s)." % (gm.muted_for(self) // 60 + 1))
        tn = pcdata.strip_tag(tname).lower()
        target = next((s for s in self.server.players.values()
                       if s.ch and getattr(s, "in_world", False) and s.ch["name"].lower() == tn), None)
        if not target:
            log.info("whisper %s -> %s failed (offline): %s", self.ch["name"], tname, text)
            return self.send(0x5060001, bytes(4))
        sb = pcdata.session_name(self).encode("latin-1", "replace")[:24]
        tb = pcdata.session_name(target).encode("latin-1", "replace")[:24]
        xb = text.encode("latin-1", "replace")[:250]
        target.send(0x5060000, bytes([len(sb), len(tb), len(xb), 0]) + sb + tb + xb)
        log.info("whisper %s -> %s: %s", self.ch["name"], target.ch["name"], text)

    async def on_attack(self, p, f8):
        """0x6000000 (size 0x20): +0 attacker, +4 target, +8 u16 motion, +0xa u8 weapon style, +0xb u8 number of the swing in the combo (0..4)."""
        att, tgt = struct.unpack_from("<II", p, 0)
        if self.ch and not self.dead and att == self.ch["id"] and self.may_strike():
            self.on_first_step()
            self.server.player_attack(self, tgt, auto=True, sweep=CB.sweep_radius(self.ch["cls"], self.held_style(), p[11]) if len(p) > 11 else 0.0)

    STAT_KEYS = ("str", "dex", "con", "spr")

    def _apply_stats(self, adds):
        """adds = [str, dex, con, spr]; returns True when the server accepted them."""
        ch = self.ch
        pcdata.ensure_char(ch)
        total = sum(adds)
        if any(a < 0 for a in adds) or total <= 0 or total > ch["statpoint"]:
            log.warning("%s stat request %s rejected (has %d points)", ch["name"], adds, ch["statpoint"])
            return False
        for k, a in zip(self.STAT_KEYS, adds):
            ch[k] += a
        pcdata.ensure_char(ch)
        # CON/SPR raise max HP/MP; keep the current values inside the new caps
        ch["hp"] = min(ch["hp"], self.max_hp()); ch["mp"] = min(ch["mp"], self.max_mp())
        log.info("%s stats -> STR %d DEX %d CON %d SPR %d, %d points left, atk %.0f def %.0f maxHP %d maxMP %d",
                 ch["name"], ch["str"], ch["dex"], ch["con"], ch["spr"], ch["statpoint"], self.attack(),
                 self.defense(), self.max_hp(), self.max_mp())
        self.server.db.save_char(ch)
        return True

    async def on_stat_apply(self, p, f8):
        """0x5060011 (stat window 'Apply', builder 0x746fe0 called from 0x6e4ef0):
        +0 u16 STR, +2 u16 DEX, +4 u16 CON, +6 u16 SPR to add.
        Reply 0x5060012 (handler 0x746b80): +0 u8 result; 0 -> the window commits the pending points to the
        local character itself (0x7479e0: STR/DEX/CON/SPR += pending, STATPOINT -= total)."""
        if not self.ch:
            return
        adds = list(struct.unpack_from("<HHHH", p, 0))
        ok = self._apply_stats(adds)
        self.send(0x5060012, bytes([0 if ok else 1]) + bytes(15))

    async def on_stat_up(self, p, f8):
        """0x5060002 (+1 buttons on the status window, builders 0x746de0..0x746f60): +0 u32 stat 0..3
        (STR/DEX/CON/SPR). Reply 0x5060003: +0 i32 result, 0 -> client applies +1 itself."""
        if not self.ch:
            return
        k = struct.unpack_from("<I", p, 0)[0]
        adds = [0, 0, 0, 0]
        ok = False
        if k < 4:
            adds[k] = 1
            ok = self._apply_stats(adds)
        self.send(0x5060003, struct.pack("<i", 0 if ok else -1) + bytes(12))

    skill_target = cast_started = 0

    async def on_skill_slot_set(self, p, f8):
        """0x5150004 C->S (sender 0x75fd10, drag from the skill window onto the quick bar):
        +0 u16 skill key (index<<4 | level), +2 u8 bar page (0..2), +3 u8 slot (0..9). The client waits for 0x5150005
        (+0 u8 result, 0 = ok -> it places the icon; handler 0x752c00). Saved position = page*10 + slot,
        matching a11ui/batchf.cpp 3-row x 10-slot QuickSlot encoding."""
        ch = self.ch
        key, page, slot = struct.unpack_from("<HBB", p, 0)
        idx = key >> 4
        pos = page * 10 + slot
        from .skills import skills
        sk = skills().by_idx.get(idx)
        # passive / mastery skills only give stats: the client lets them be dragged, the server refuses
        # (0x5150005 result 1 -> message 0x3c001b and no icon)
        ok = ch is not None and page < 3 and slot < 10 and any(s[0] == idx for s in ch.get("skills", [])) \
            and not (sk and sk.passive)
        if ok:
            slots = [sl for sl in ch.setdefault("skill_slots", []) if sl[0] != pos]
            slots.append([pos, idx])
            ch["skill_slots"] = slots
            self.server.db.save_char(ch)
        log.info("skill slot set idx=%d page=%d slot=%d -> %s", idx, page, slot, "ok" if ok else "refused")
        self.send(0x5150005, struct.pack("<B", 0 if ok else 1) + bytes(15))

    async def on_skill_slot_clear(self, p, f8):
        """0x5150006 C->S: +0 u8 bar page (0..2), +1 u8 slot (0..9) (icon dragged off the bar). Reply 0x5150007 +0 u8 result
        (1 = error message, otherwise the client removes the icon; handler 0x752d30)."""
        ch = self.ch
        page, slot = struct.unpack_from("<BB", p, 0)
        if ch:
            pos = page * 10 + slot
            ch["skill_slots"] = [sl for sl in ch.get("skill_slots", []) if sl[0] != pos]
            self.server.db.save_char(ch)
        self.send(0x5150007, bytes(16))

    async def on_skill_levelup(self, p, f8):
        """0x5150002 (skill window '+' then Confirm; live: 90 00 01 00 for Power Strike lv1->2):
        +0 u16 skill index, +2 u16 (1).
        Replies (dispatcher 0x753ba0): 0x5150001 +0 u16 key  = a NEW skill was learned (tree vt+0x18, 0x753220)
                                       0x5150003 +0 u8 result, +2 u16 INDEX = level up (0 ok, tree vt+0x1c, 0x7533d0)
        key = index<<4 | new level."""
        from .skills import skills
        ch = self.ch
        if not ch:
            return
        idx = struct.unpack_from("<H", p, 0)[0]
        sk = skills().by_idx.get(idx)
        pcdata.ensure_char(ch)
        cur = next((s for s in ch["skills"] if s[0] == idx), None)
        lvl = (cur[1] if cur else 0) + 1
        row = sk.levels.get(lvl) if sk else None
        err = None
        if not sk or sk.cls != ch["cls"]:
            err = "not your class"
        elif not row or lvl > sk.max_level:
            err = "max level"
        elif ch["level"] < row["pclv"]:
            err = "needs PC level %d" % row["pclv"]
        elif row["sp"] > ch["skillpoint"]:
            err = "needs %d SP" % row["sp"]
        if err:
            log.info("%s skill %d -> lv%d refused: %s", ch["name"], idx, lvl, err)
            self.send(0x5150003, struct.pack("<BxH", 1, idx) + bytes(12))
            return
        ch["skill_spent"] = ch.get("skill_spent", 0) + row["sp"]
        if cur:
            cur[1] = lvl
            # bare INDEX here: the client looks the skill up by index and adds +1 itself (0x63e660);
            # a packed key made that lookup return NULL and crashed the client at 0x753507
            self.send(0x5150003, struct.pack("<BxH", 0, idx) + bytes(12))
        else:
            ch["skills"].append([idx, lvl])
            self.send(0x5150001, struct.pack("<H", (idx << 4) | lvl) + bytes(14))
        pcdata.ensure_char(ch)
        log.info("%s learned %s lv%d (%d SP), %d SP left", ch["name"], sk.file, lvl, row["sp"], ch["skillpoint"])
        self.server.db.save_char(ch)
        self.auto_unlock_skills(ch)            # skills that needed this one at this level

    async def on_skill_cast(self, p, f8):
        """0x5150008 skill cast start (live capture, Power Strike on a Spider):
        01 09 | 01 00 | 00 00 | 28 02 01 00 | a7 72 8b 4e | b4 99 00 bf 08 9d
        +0 u16 skill key (index<<4 | level), +2 u8 ?, +3 u8, +4 u16, +6 u32 TARGET id, +0xa u16 x*128, +0xc u16 y*128."""
        key, tgt = struct.unpack_from("<H", p, 0)[0], struct.unpack_from("<I", p, 6)[0]
        self.skill_target, self.cast_started = tgt, key >> 4
        log.debug("skill cast key %04x target %08x", key, tgt)
        if self.ch and len(p) >= 0xe:
            x, y = struct.unpack_from("<HH", p, 0xa)
            self.skill_motion(key, x, y, tgt)

    def skill_motion(self, key, x, y, tgt=0):
        """The caster's client plays a skill without sending any MoveInfo (only 0x5150008 / 0x515000a /
        0x6040000), so (1) its last MOVE stayed 'running' here -- tick() extrapolated it for up to 10 s and the
        server position drifted ~45 tiles (others then lost sight of the player) -- and (2) the other clients
        kept the caster running and never saw the skill.  Pin the position and relay the skill as a MoveInfo
        in action state 10 (Skill@State@Action, registered as 10 in 0x5f6xxx; layout read live from the
        caster's own actor 2026-12-12: +0xc u16 skill index, +0xe u8 level, +0xf u32 2, +0x13 u8 1)."""
        if not x or not y:
            return
        ch = self.ch
        nx, ny = x / 128.0, y / 128.0
        d = ch.get("dir", 0)
        mp = self.server.map(ch["map"])
        t = mp.monsters.get(tgt) or self.server.players.get(tgt)
        if t is not None and t is not self:
            tx, ty = (t.x, t.y) if hasattr(t, "x") else t.pos
            if (tx - nx) ** 2 + (ty - ny) ** 2 > 0.01:
                d = dir_byte(tx - nx, ty - ny)
        style = self.last_mi[10] if self.last_mi else 0x14
        mi = struct.pack("<IHHBBBBHBIB", (now_ms() + 60) & 0xFFFFFFFF, x & 0xFFFF, y & 0xFFFF, d & 0xFF, 0,
                         style, ST_SKILL, (key >> 4) & 0xFFFF, key & 0xF, 2, 1)
        self.pos = (nx, ny)
        ch["x"], ch["y"], ch["dir"] = int(nx), int(ny), d
        self.last_mi = mi + bytes(25 - len(mi)) if len(mi) < 25 else mi[:25]
        pl = struct.pack("<I", ch["id"]) + mi + bytes(28 - len(mi))
        for q in self.server.players_on(ch["map"]):
            if q is not self and ch["id"] in getattr(q, "known_pc", ()):
                q.send(0x50d0000, pl)

    async def on_skill_step(self, p, f8):
        """0x515000a combo step: +0 u16 key, +2 u8 step, +3 u8, +4 u16 x*128, +6 u16 y*128.
        Only keeps the caster's position current (leaps / dashes move it during the skill)."""
        if not self.ch or len(p) < 8:
            return
        x, y = struct.unpack_from("<HH", p, 4)
        if x and y:
            self.pos = (x / 128.0, y / 128.0)
            self.ch["x"], self.ch["y"] = x // 128, y // 128
            if self.last_mi and self.last_mi[11] == ST_SKILL:
                self.last_mi = self.last_mi[:4] + struct.pack("<HH", x, y) + self.last_mi[8:]

    async def on_skill(self, p, f8):
        """0x6040000 [SKILLACTION][SENDRESULT] (builder 0x763842) = the skill's hit lands, size 0x24:
        +0 u32 caster id, +4 u16 skill key (index<<4 | level), +6 u8 ComboIndex (the row, not the step: skills.step_of),
        +7..+0xb u8, +0xc u16 x, +0xe u16 y.  The target is the one from the preceding 0x5150008 cast."""
        from .skills import skills
        ch = self.ch
        if not ch or self.dead:
            return
        self.on_first_step()
        _caster, key, combo = struct.unpack_from("<IHB", p, 0)
        tgt = self.skill_target
        idx, lvl = key >> 4, key & 0xF
        known = {s[0]: s[1] for s in ch.get("skills", [])}
        sk = skills().by_idx.get(idx)
        log.info("%s skill %d lv%d (%s) -> target %08x combo %d raw %s", ch["name"], idx, lvl,
                 sk.file if sk else "?", tgt, combo, p[:0x24].hex())
        if not sk or idx not in known:
            return
        step = sk.step_of(lvl if lvl in sk.levels else known[idx], combo)
        lvl = known[idx]
        if sk.passive or SE.strikes(sk) and not self.may_strike():
            return
        if TU.refuses(self, sk):
            if step <= 1: self.sys_msg(TU.TEXT)
            return
        now = time.monotonic()
        cur = getattr(self, "casting", None)
        # The first step of a cast pays for it; the others (Whirlwind has four) belong to it and must not be refused by the cooldown
        # it started.  A cast that was refused stays refused: its other steps do nothing either.
        first = step <= 1 or not cur or cur[0] != idx or now - cur[1] > 15 or not cur[2] and self.cast_started == idx
        self.cast_started = 0
        # A status of the skill itself must not stop its own next steps (Rapid Fire: "no other skills" while the arrows fly)
        if self.statuses and ((CO.speechless(self) if first else CO.stunned(self)) or self.mod("SKILL_USE_CHARGE_SKILL") and idx == CHARGED):
            if first: self.casting = (idx, now, False)
            return
        if not first and not cur[2]:
            return
        cd = self.__dict__.setdefault("cooldowns", {})
        lv = sk.levels.get(lvl, {})
        if first:
            self.casting = (idx, now, False)
            if now < cd.get(idx, 0) - 0.3:
                return
            cost = lv.get("mp", 0)
            if cost:                                  # Scroll of Wisdom 25%; Anima's Secret Remedy 100% = "only 1 MP"
                cost = max(1, cost * (100 - min(100, self.mod("MP_DECREASE_SPENDRESOURCE"))) // 100)
            if ch["mp"] < cost:
                return
            cd[idx] = now + lv.get("cool", 0) / 1000.0
            self.casting = (idx, now, True)
            if SE.strikes(sk) and CO.hidden(self): CO.reveal(self)
            if not any(r and r[0] == 6100001 for r in (sk.row(lvl, 1), sk.row(lvl, 2))): self.last_cast = idx
            ch["mp"] -= cost
            self.send_points()
        x, y = struct.unpack_from("<HH", p, 0xc)
        cx, cy = (x / 128.0, y / 128.0) if x and y else self.pos
        heading = p[0xb] if len(p) > 0xb else ch.get("dir", 0)
        # leap skills: +0xc/+0xe is the TAKE-OFF point; the hit lands where the jump ends, which is
        # LEAP[idx] tiles along the heading byte at +0xb (Jumping Crash: the next 0x515000a reports the
        # caster ~1.8 tiles ahead, same heading)
        if idx in SE.LEAP and len(p) > 0xb:
            lx, ly = self.leap_landing(sk, idx, tgt, cx, cy, heading)
            # Align heading with actual jump direction (take-off -> landing) so ground FX rotates in front of caster
            if math.hypot(lx - cx, ly - cy) > 0.05:
                heading = dir_byte(lx - cx, ly - cy)
            cx, cy = lx, ly
        if tgt in self.server.map(ch["map"]).monsters:
            self.last_target = tgt
        SE.apply(self.server, self, sk, lvl, step, tgt, cx, cy, heading=heading)

    def skill_ready(self, idx):
        """Forget the cooldown of a skill, here and on the client's quick bar (0x50f0023, a11ui/transup.cpp)."""
        if idx and self.__dict__.setdefault("cooldowns", {}).pop(idx, 0) > time.monotonic():
            self.send(0x50f0023, struct.pack("<H", idx) + bytes(14))

    def leap_landing(self, sk, idx, tgt, x, y, heading):
        """Where a leap skill lands.  The cast packet is sent when the key is pressed, from where the caster
        stands then; with a target beyond the skill's range the client first runs up to range and only then
        jumps LEAP tiles, so the landing is measured from the range point in front of the target, not from
        the packet's position (which put the crack behind the player)."""
        leap = SE.LEAP[idx]
        mp = self.server.map(self.ch["map"])
        t = mp.monsters.get(tgt) or self.server.players.get(tgt)
        if t is not None and getattr(t, "ch", {"map": mp.id})["map"] == mp.id:
            tx, ty = (t.x, t.y) if hasattr(t, "x") else t.pos
            dx, dy = tx - x, ty - y
            d = math.hypot(dx, dy)
            if d > 0.05:
                ux, uy = dx / d, dy / d
                start = max(0.0, d - max(1.0, float(sk.distance or 4)))   # how far it runs before jumping
                go = start + min(leap, d - start)
                return x + ux * go, y + uy * go
        ang = heading / 256.0 * 2 * math.pi              # no target: LEAP tiles along the heading byte
        return x - math.sin(ang) * leap, y - math.cos(ang) * leap

    async def on_respawn_req(self, p, f8):
        """0x5060007: respawn button -> revive at the map's return point with full HP."""
        ch = self.ch
        if not ch or not self.dead or self.arena and self.arena.colosseum:
            return                                    # a second click on Accept while the map loads; the Colosseum has its own way out
        self.dead = False
        ch["hp"], ch["mp"] = self.max_hp(), self.max_mp(); self.shield = self.shield_max()
        rmap, rx, ry = ch.get("rmap", 0), ch.get("rx", 232), ch.get("ry", 158)
        # Inside an Instant Dungeon, revive safely at the dungeon entrance so the active run continues
        if self.server.dungeons.floor_of(self):
            rmap, rx, ry = self.server.dungeons.revive_point(self)
        if self.arena:                                # DK Square: get up at the own army's camp
            rmap, rx, ry = self.server.square.revive_point(self)
        if ch["map"] == SG.MAP and self.server.siege.on and self.server.siege.side(self):
            rmap, rx, ry = self.server.siege.revive(self)
        bead = None if self.arena else moreitems.life_bead(self)
        if bead:                                      # A11 Life Bead: get up where one fell
            rmap, rx, ry = ch["map"], self.pos[0], self.pos[1]
            ch["hp"], ch["mp"] = max(1, self.max_hp() * bead // 100), self.max_mp() * bead // 100
            self.shield = self.shield_max() * bead // 100
        # 0x5060006 revive (FUN_00537180 -> event 0x50030005 "UserPC Revive Message" -> DeathWnd HideUI):
        # +0x10 id, +0x14 HP, +0x18 MP, +0x1c u32, +0x20 MoveInfo (20 bytes). The MoveInfo is applied to the
        # actor like a move (it also places it), and state REVIVE (0x544c50) plays the getting-up motion.
        if rmap == ch["map"]:
            # same map: no reload, the revive MoveInfo moves the body to the return point and plays REVIVE
            ch["x"], ch["y"] = int(rx), int(ry)
            self.pos = (float(rx), float(ry))
            self.send_revive(ST_REVIVE)
        else:
            # other map: the loading screen would hide the animation, so clear the death window now and
            # play REVIVE once the client has loaded the map (its first NPC-quest burst, see on_npc_quest)
            self.warp(rmap, rx, ry)
            self.send_revive(ST_STAND)
            self.pending_revive = True

    def play_revive(self):
        """The getting-up motion that waited for the new map (on_map_loaded; without the client DLL the first NPC request)."""
        if self.pending_revive:
            self.pending_revive = False
            self.send_revive(ST_REVIVE)

    def send_revive(self, st):
        ch = self.ch
        self.send(0x5060006, struct.pack("<IiiI", ch["id"], ch["hp"], ch["mp"], self.shield)
                  + moveinfo(ch["x"], ch["y"], st, ch.get("dir", 0))[:20])

    async def on_lock(self, p, f8):
        """0x4000000 (FUN_0050b680), payload:
        +0x00 u32 Session Server ID  (login reply +0x18)
        +0x04 u32 SerialKey          (login reply +0x10 = our account id)
        +0x08 char[15] User NO       (login reply +0x1c = our user name)
        +0x17 char[25] client build tag ("ACCLAIM-BMR", from DAT_00b5cc58) -- NOT the character name;
                       the character is the one named in the preceding CHECKOUT on the login server."""
        sess, serial = struct.unpack_from("<II", p, 0)
        user, build = cstr(p[8:0x17]), cstr(p[0x17:0x30])
        acc = self.server.pending_logins.get(user.lower())
        ch = None
        if acc == serial:
            cid = self.server.pending_checkout.get(acc)
            ch = self.server.db.char(cid) if cid else None
        log.info("lock user=%r serial=%d sess=%d build=%r -> char %s", user, serial, sess, build, ch and ch["id"])
        if not ch:
            # 0x4000002 with result != 0: client shows error 500/-result and aborts
            self.send(0x4000002, struct.pack("<i", -1) + b"\0" * 12)
            return
        SQ.bring_home(ch)                             # saved in the middle of a DK Square battle
        self.server.siege.bring_home(ch)
        self.ch, self.account_id = ch, acc
        self.gm = self.server.db.get_role(acc) if acc else ""   # staff role (roles.py), "" = player
        stow_cursor(ch)
        ch["hp"] = min(max(1, ch["hp"]), self.max_hp()); ch["mp"] = min(ch["mp"], self.max_mp())
        self.shield_login()
        self.pos = (float(ch["x"]), float(ch["y"]))
        self.known = set()
        self.known_pc = set()
        self.server.players[ch["id"]] = self
        pre = struct.pack("<II", ch["id"], ch["slot"])
        # LOCKACKSTART (FUN_0050b530): +0 i32 result, +4/+5/+6 u8 flags -> state+0x79/+0x7b/+0x7a
        # +4 = 1: players may be attacked (0x549530, Ctrl held), +6 = 1: but not where maplist.csv says PeaceZone 1 (0x72b8c0; 0 = nowhere)
        # +5 = 1 enables the D-shop button (btn_cash reads state+0x7b via FUN_004dcb30)
        self.send(0x4000002, struct.pack("<i", 0) + bytes([1, 1, 1, 0]) + b"\0" * 8)
        # LoadInfo creates the local player object (state+0xbc); the other records apply to it
        self.send(0x2040000, pre + pcdata.loadinfo(ch))
        self.send(0x2040001, pre + pcdata.loadsuit(ch))
        self.send_bag(pre)
        self.server.db.save_char(ch)          # keep migrations (starter skill / weapon) from loadinfo()
        # auto-grant every skill this class/level qualifies for (replaces skill books); before LoadSkill so they
        # arrive in the record instead of as 0x5150001 while the client is still loading
        self.auto_unlock_skills(ch, send=False)
        # learned skills (LoadSkill, parser 0x492660) and their quick-bar slots (LoadSkillSlot, 0x492cf0)
        self.send(0x204000f, pre + pcdata.skill_rec(ch))
        self.send(0x2040010, pre + pcdata.skillslot_rec(ch))
        # active & finished quests loaded silently during LOCK (LoadQuestDoing 0x4933f0 / LoadQuestDone 0x493de0)
        # sending 0x50f0002 after world entry opened the Quest window on every login (0x76fdf0 -> vt+0x38)
        self.send(0x2040011, pre + pcdata.quest_doing_rec(ch, self))
        for qrec in pcdata.quest_done_recs(ch):
            self.send(0x2040012, pre + qrec)
        self.client_name = pcdata.char_shown_name(ch, self.gm)     # fixed for this session (pcdata.session_name)
        self.send(0x2060002, pre + pcdata.name_rec(self.client_name))
        # LOCKACKEND (FUN_0050b5d0): +0 u32 -> player+0xb0 (object id), +4 u8 flag -> state+0x7c
        self.send(0x4000003, struct.pack("<I", ch["id"]) + bytes([0, 0, 0, 0]) + b"\0" * 8)
        # WAITENTER starts after LOCK finishes; give the client a moment to reach it.
        await asyncio.sleep(0.5)
        seasonmaps.tell(self)                 # before the client loads the map
        ND.tell(self)
        self.send(0x50d0007, b"\0" * 16)

    async def on_unlock(self, p, f8):
        """0x4000006 (UNLOCKCMD_Start) on in-game Logout or Choose Character -> 0x4000007 (FUN_0050a370).
        Saves character immediately and replies 0x4000007 so client exits cleanly without a 20s timeout black screen."""
        if self.ch:
            self.save()
            log.info("unlock char %s (id=%d) -> 0x4000007", self.ch["name"], self.ch["id"])
            PA.gone(self)
        self.send(0x4000007, bytes(16))
        self.left = True

    def send(self, msg_id, *a, **k):
        """Nothing more about the world once the character has left it: the client has thrown its world away by then, and a
        buff that ran out in that second (0x5180001) made it read a null pointer (0x744c47)."""
        if self.left and msg_id >> 16 != 2:
            return
        if self.hold_until and a and self.too_early(msg_id, a[0]):
            return
        super().send(msg_id, *a, **k)

    async def on_enter_ready(self, p, f8):
        log.info("char %s ready to enter map %s at (%s,%s)", self.ch and self.ch["name"],
                 self.ch and self.ch["map"], self.ch and self.ch["x"], self.ch and self.ch["y"])
        if self.ch:
            # objects are sent by tick() once the client has had time to load the map
            await asyncio.sleep(2.0)
            self.in_world = True
            self.entered_at = time.monotonic()
            if not getattr(self, "_quests_sent", False):
                self._quests_sent = True
                from . import itembuffs
                itembuffs.restore(self)               # powders whose time stopped at the logout
                self.send_quest_state()
                self.send_strikes()
                self.send_potion_ids()
                self.send_guild_login()
                if hasattr(self, "deliver_auction_payouts"):
                    self.deliver_auction_payouts()
                if ML.counts(self.server.db, self.ch["id"])[1]:
                    self.mail_notice()
                self.server.events.on_player_enter(self)
                self.server.deadfront.on_player_enter(self)
                self.server.square.welcome(self)
                self.server.colosseum.welcome(self)
                self.server.party_pvp.welcome(self)
                self.server.siege.welcome(self)
                dg = getattr(self.server, "dungeons", None)
                if dg:
                    dg.on_player_enter(self)
            self.server.events.on_map_enter(self)
            TU.entered(self)
            GRD.check(self)
            GRD.show(self)

    async def on_npc_talk(self, p, f8):
        """0x5050001 C->S (0x4f12xx, clicking an NPC): +0 u32 npc id. Reply 0x5050002 (handler 0x76d080):
        +0 u32 npc id, +4 u8 n, +5 n x u8 = indices into the NPC's npc.csv job list; the client builds the talk
        menu from them (shop, quests, teleport, skill master ...). Unanswered, clicking an NPC did nothing."""
        if not self.ch:
            return
        oid = struct.unpack_from("<I", p, 0)[0]
        n = self.server.map(self.ch["map"]).npcs.get(oid)
        jobs = data().npc_jobs(n["idx"])["jobs"] if n else []
        self.talk_npc = n
        # quest entries only when that quest can be taken, followed or handed in here (quests.quest_visible)
        Q = QD.quests()
        show = [k for k, (jt, ji) in enumerate(jobs)
                if jt not in NO_LABEL_JOBS and (jt != 1 or ji in Q and self.quest_visible(Q[ji], n["idx"]))]
        log.info("npc talk %08x idx=%s jobs=%s shown=%s", oid, n and n["idx"], jobs, show)
        self.send(0x5050002, struct.pack("<IB", oid, len(show)) + bytes(show))

    async def on_npc_quest(self, p, f8):
        """0x5050005 C->S: +0 u32 npc id. Client asks for the NPC's quest icon; reply 0x5050006."""
        if not self.ch:
            return
        self.play_revive()                            # map finished loading after a respawn warp
        npc_oid = struct.unpack_from("<I", p, 0)[0]
        mp = self.server.map(self.ch["map"])
        n = mp.npcs.get(npc_oid)
        log.info("npc quest req npc=%08x present=%s", npc_oid, n is not None)
        # 0x5050006 reply: echo the npc id + a quest-icon flag (0 = none, 1 = has quest)
        has_quest = 1 if n and self.ch and self.npc_has_quest(n["idx"]) else 0
        self.send(0x5050006, struct.pack("<II", npc_oid, has_quest) + bytes(12))

    async def on_click(self, p, f8):
        """0x50d0001/0x50d0004 C->S: click/interaction action, +0 u32 target oid or encoded data."""
        if not self.ch:
            return
        target = struct.unpack_from("<I", p, 0)[0]
        log.info("click target=%08x", target)
        mp = self.server.map(self.ch["map"])
        # If it's an NPC in range, acknowledge with quest icon
        n = mp.npcs.get(target)
        if n:
            self.send(0x5050006, struct.pack("<II", target, 1 if n.get("quest") else 0) + bytes(12))
        # Route monster clicks through the normal range/death checks and combat pipeline.
        if target in mp.monsters and self.may_strike(quiet=True):
            self.server.player_attack(self, target)

    async def on_status_frame(self, p, f8):
        """0x5180004 C->S (0x7456e0, no payload), every frame: one of my statuses is past the end given in 0x5180000."""
        if self.ch: self.drop_over()

    def play_model_effect(self, code1, code2, code3=0, code4=0):
        """Play a ModelEffect/SoundScript effect on this character for self and nearby viewers (S->C 0x50f0028)."""
        if not self.ch:
            return
        pl = struct.pack("<IHHHH", self.ch["id"] & 0xFFFFFFFF, code1 & 0xFFFF, code2 & 0xFFFF, code3 & 0xFFFF, code4 & 0xFFFF)
        srv = getattr(self, "server", None)
        if srv and hasattr(srv, "players_on"):
            x, y = self.pos
            sent_self = False
            for q in srv.players_on(self.ch["map"]):
                if q is self or q.dist(x, y) <= VIEW + 8:
                    q.send(0x50f0028, pl)
                    if q is self:
                        sent_self = True
            if not sent_self:
                self.send(0x50f0028, pl)
        else:
            self.send(0x50f0028, pl)

    async def on_ping(self, p, f8):
        """0x5330000 C->S: keepalive/latency ping -> S->C 0x5330001 (FUN_00701600: byte 0 in 1..3 = healthy)."""
        self.send(0x5330001, bytes([1]) + bytes(15))

    # ---- mailbox (NPC job 15): mail.py; the window's own messages are here
    async def on_mail_ready(self, p, f8):
        """C->S 0x51f0000 (0x793720, no wait lock): sent by mail dialog controller; must NOT close the window."""
        log.debug("mail dialog ready (%x)", len(p))

    async def on_mail_close(self, p, f8):
        """C->S 0x51f0001 (0x793770, wait lock 4, triggered by letterbox btn_close / Esc):
        S->C 0x51f0002 (0x7673e0) frees lock 4, closes NPC dialog, hides letterbox + letterread, Play State 0."""
        log.info("mail state closed (%x)", len(p))
        self.send(0x51f0002, bytes(16))

    # ---- closing windows.  Every NPC request (talk-menu pick, close button ...) sets the client's global
    # "waiting for the server" lock (DAT_00b5cf70 flag 4, set in the 0x7934e0-style senders); only a server
    # reply clears it.  An unanswered close therefore left that window AND every later NPC window stuck open.
    def release_dialog(self):
        """S->C 0x5050008 (0x76d9b8): clear the lock, close the NPC dialog window, back to Play State."""
        self.quest_shown = (0, 0)
        self.send(0x5050008, bytes(16))

    async def on_talk_close(self, p, f8):
        """C->S 0x5050007 (empty): the conversation / quest dialog window's close button or Esc."""
        self.talk_npc = None
        self.teleport_npc = None
        self.release_dialog()

    async def on_dialog_close_528(self, p, f8):
        """C->S 0x5280008 (0x793b90): close of the 0x528 dialog -> S->C 0x5280009 (0x769d1a) closes it."""
        self.send(0x5280009, bytes(16))

    async def on_dialog_close_530(self, p, f8):
        """C->S 0x5300015 (0x793220): close of the 0x530 dialog -> S->C 0x530001a {u32 0} (0x766248) closes it."""
        self.send(0x530001a, bytes(16))

    async def on_dialog_close_f02_7(self, p, f8):
        """C->S 0xf020007 -> S->C 0xf020008 (0x768270): frees lock 4, closes dialog, Play State 0."""
        self.send(0xf020008, bytes(16))

    async def on_dialog_close_f02_a(self, p, f8):
        """C->S 0xf02000a -> S->C 0xf02000b (0x767c00): frees lock 4, closes dialog, Play State 0."""
        self.send(0xf02000b, bytes(16))

    async def on_dialog_close_f02_d(self, p, f8):
        """C->S 0xf02000d -> S->C 0xf02000e (0x76a270): frees lock 4, closes dialog, Play State 0."""
        self.send(0xf02000e, bytes(16))

    async def on_dialog_close_f02_10(self, p, f8):
        """C->S 0xf020010 -> S->C 0xf020011 (0x7688b0): frees lock 4, closes dialog, Play State 0."""
        self.send(0xf020011, bytes(16))

    # 0x10000002 results (0x755d70 jump table): 0 ok, 0xb "Inventory is full" (110/10), 0xe "Niete users cannot
    # use this" (110/128), 0x10 "Insufficient DIL" (110/87), anything else "Purchase failed" (110/88).
    SPECIAL_OK, SPECIAL_FULL, SPECIAL_NO_MONEY, SPECIAL_FAIL = 0, 0xB, 0x10, 0x11

    async def on_shop_special_buy(self, p, f8):
        """C->S 0x10000001 (0x756380, lock 0): the shop window uses it instead of 0x50a0001 when the item's table
        entry has +0x120 set (mount tokens, e.g. Jundo's shop 29). Same body as 0x50a0001: +0 u32 npc id,
        +4 u16 shop index, +6 u8 tab, +7 u8 x, +8 u8 y, +9 u8 count.
        S->C 0x10000002 (0x755d70, frees lock 0): +0x00 raw item[0x24], +0x24 3x u32 (passed to the new item's
        vfn 0x78; 0 for shop items), +0x30 u32 money left, +0x34 u32 result, +0x38 u8 0 = item on cursor /
        1 = auto-placed in the inventory (0x829380)."""
        if not self.ch:
            return
        oid, sid, tab, x, y, cnt = struct.unpack_from("<IHBBBB", p, 0)
        log.info("shop special buy npc=%08x shop=%d tab=%d pos=%d,%d n=%d", oid, sid, tab, x, y, cnt)
        sh = data().shop(sid)
        ent = None
        if sh and self.shop and self.shop[1] == sid and tab < len(sh["tabs"]):
            ent = next((e for e in sh["tabs"][tab]["items"] if (e["x"], e["y"]) == (x, y)), None)
        t = ent and I.table().get(ent["i"])
        if not t:
            return self.send_special_buy(self.SPECIAL_FAIL)
        it = I.new_item(ent["i"], max(1, ent["stack"]) * max(1, cnt))
        deal = SP.Deal(self, sid, tab, it, sh["tabs"][tab]["buy_ratio"])
        if deal.why:
            return self.send_special_buy(self.SPECIAL_FAIL)
        if deal.short():
            return self.send_special_buy(self.SPECIAL_NO_MONEY)
        if not self.place_item(it):
            return self.send_special_buy(self.SPECIAL_FULL)
        deal.pay()
        self.save()
        log.info("%s bought %s (%d) for %d DIL %s", self.ch["name"], t.get("name"), ent["i"], deal.dil, deal.coins)
        self.send_special_buy(self.SPECIAL_OK, it)
        deal.tell()

    def send_special_buy(self, result, it=None):
        self.send(0x10000002, (I.raw(it) if it else bytes(0x24)) + bytes(12)
                  + struct.pack("<IIB", self.ch.get("money", 0), result, 1) + bytes(3))

    async def on_agency_51b_0(self, p, f8):
        """C->S 0x51b0000 (lock 0) -> S->C 0x51b0001 (0x73adc0: frees lock 0)."""
        self.send(0x51b0001, bytes(16))

    async def on_agency_51b_2(self, p, f8):
        """C->S 0x51b0002 (lock 0) -> S->C 0x51b0003 (0x73ae50: frees lock 0, +0 u8 error)."""
        self.send(0x51b0003, bytes([4]) + bytes(15))

    async def on_agency_51b_4(self, p, f8):
        """C->S 0x51b0004 (lock 0) -> S->C 0x51b0005 (0x73b070: frees lock 0, +0 u8 error)."""
        self.send(0x51b0005, bytes([5]) + bytes(15))

    async def on_agency_51b_6(self, p, f8):
        """C->S 0x51b0006 (lock 0) -> S->C 0x51b0007 (0x73b2d0: frees lock 0, +8 u8 error)."""
        self.send(0x51b0007, bytes(8) + bytes([1]) + bytes(7))

    async def on_agency_51b_e(self, p, f8):
        """C->S 0x51b000e (lock 0) -> S->C 0x51b000f (0x73ae00: frees lock 0)."""
        self.send(0x51b000f, bytes(16))

    async def on_check_302_4(self, p, f8):
        """C->S 0x3020004 (0x6fada0, lock 8) -> S->C 0x3020005 (0x6fa2a0: frees lock 8)."""
        self.send(0x3020005, struct.pack("<i", -1) + bytes(12))

    async def on_check_302_6(self, p, f8):
        """C->S 0x3020006 (0x6fab60, lock 8) -> S->C 0x3020007 (0x6fa420: frees lock 8)."""
        self.send(0x3020007, struct.pack("<i", -1) + bytes(12))

    async def on_check_302_8(self, p, f8):
        """C->S 0x3020008 (0x6fac60, lock 8) -> S->C 0x3020009 (0x6fa360: frees lock 8)."""
        self.send(0x3020009, struct.pack("<i", -1) + bytes(12))

    async def on_npc_job(self, p, f8):
        """0x5050003 C->S (talk-menu entry picked): +0 u32 npc id, +4 u8 index into the NPC's npc.csv job list.
        JobType 0 = shop (JobIndex = shop.csv column): reply 0x50a0000 (handler 0x7550f0) +0 u32 npc id,
        +4 u16 shop index, +6 u8 result (0 opens the shop window, which fills itself from shop.csv)."""
        if not self.ch:
            return
        oid, k = struct.unpack_from("<IB", p, 0)
        n = self.server.map(self.ch["map"]).npcs.get(oid)
        jobs = data().npc_jobs(n["idx"])["jobs"] if n else []
        if k >= len(jobs):
            log.info("npc job %08x #%d: no such job", oid, k)
            self.release_dialog()
            return
        jt, ji = jobs[k]
        log.info("npc job %08x #%d type=%d index=%d", oid, k, jt, ji)
        self.talk_npc = n
        if jt in (0, SG.JOB_GUARDS):             # 33 = the guards for Genoa Castle
            self.shop = (oid, ji)
            self.send(0x50a0000, struct.pack("<IHB", oid, ji, 0) + bytes(9))
            self.quick_sell_hint()
        elif jt == QM.commissions.JOB:
            QM.commissions.open_board(self, oid, ji)
        elif jt in SP.JOBS:
            SP.open_shop(self, oid, jt, ji)      # [Contribution Shop 51, Coin Shop 83 / 84] (specialshop.py)
        elif jt == 35:
            # Trade Center: 0x52c0000 (0x708140) +0 u32 npc id, +4 u16 exchange.csv column; the client lists it
            self.exchange_npc = (oid, ji)
            self.send(0x52c0000, struct.pack("<IH", oid, ji) + bytes(10))
        elif jt == gates.JOB or jt in gates.OBJECTS and self.ch["map"] < DG.IN.FIRST:
            self.release_dialog()
            if jt in gates.OBJECTS and self.server.events.custom.npc_click(self, n): return      # speaks for a custom event
            to = gates.target(self.ch["map"], n["idx"], self.pos)
            if to: self.warp(*to); self.save()
            else: self.sys_msg("Nothing happens.")
        elif jt in gates.TRAVEL:                  # 47-49, 86, 87: the new lands (tools/port_world.py TRAVEL, tools/port_links.py)
            # teleporter: 0x5170000 (0x76b320 'Teleport SN_Open') +0 u16 npc index, +2 u16 fly index = arrange/
            # teleport.csv row, +4 u8; the client lists that row's destinations itself.
            self.teleport_npc = (oid, ji)
            self.send(0x5170000, struct.pack("<HHB", n["idx"], ji, 0) + bytes(11))
        elif jt == 4:
            # [Return] Set return location: JobIndex = arrange/location.csv row. Reply 0x506000a (0x766ff0)
            # +0 u16 location index: "Modify return location [name]" (does not close ui_dialog itself).
            loc = pcdata.tables().locations.get(ji)
            if loc:
                self.ch.update(rmap=loc["map"], rx=loc["x"], ry=loc["y"])
                self.save()
            log.info("return point -> %s", loc)
            if loc:
                self.send(0x506000a, struct.pack("<H", ji) + bytes(14))
            self.release_dialog()
        elif jt == 7:
            # [Skill Reset]: close ui_dialog first, then 0x515000e (0x752ae0) opens confirm dialog:
            # +4 u32 DIL it costs (free here), +8 u8 resets left. Its OK sends 0x515000f.
            self.release_dialog()
            self.send(0x515000e, struct.pack("<IIB", 0, 0, self.skill_resets_left()) + bytes(7))
        elif jt == 13:
            # [Stat Reset]: close ui_dialog first, then 0x506000c (0x746440) opens confirm dialog: +4 u32 DIL,
            # +8 u8 must be 0 (0x674fb0 says "Cannot be reset anymore" for >= 1). OK sends 0x506000d.
            self.release_dialog()
            self.send(0x506000c, struct.pack("<IIB", 0, 0, 0) + bytes(7))
        elif jt == 15:
            # [Mail]: 0x51f0000 (0x767450 'Mail SN_Open') +0 u32 npc index; client opens letterbox (state 10)
            self.send(0x51f0000, struct.pack("<I", n["idx"]) + bytes(12))
        elif jt == 42:
            # [Move] Teleport to Space of Pilgrimage: JobIndex = arrange/location.csv row
            self.release_dialog(); loc = pcdata.tables().locations.get(ji)
            if loc: self.warp(loc["map"], loc["x"], loc["y"]); self.save()
        elif jt == 16:
            # [Portal] Return Portal: back to where the Portal Scroll was read (inventory._use_effect)
            self.release_dialog()
            back = self.portal_return_target()
            if back:
                self.warp(*back)
                self.save()
            else:
                self.sys_msg("There is no portal location to return to.")
        elif jt == 3:
            # warehouse: 0x50b0000 opens 'show_storagewnd'; its contents came with LoadStorage at login
            self.open_storage()
        elif jt == 1:
            self.quest_open(n, ji)
        elif jt == 11:
            self.open_upgrade(oid)               # [Fortify] blacksmith window (upgrade.py)
        elif jt == 14:
            self.open_socket(oid)                # [Socket Fortify] insert socket stones (socketing.py)
        elif jt == 41:
            self.open_stone_removal(oid)         # [Socket Stone Removal]
        elif jt == 44:
            self.open_options(oid)               # [Option Creation/Removal] (options.py)
        elif jt == SL.JOB:
            self.open_seal(oid)                  # [Seal Item] (seal.py)
        elif jt in GL.GUILD_NPC_JOBS:
            self.open_guild_job(jt)              # [Create/Disband/Emblem/DelEffect/LevelUp Guild] (guild.py)
        elif jt in DF.DF_NPC_JOBS:
            self.open_deadfront_job(jt, ji)      # [Dead Front Register 37 / Enter 38] (deadfront.py)
        elif jt in (SQ.JOB_ENTER, SQ.JOB_STONE, SQ.JOB_LEAVE) or jt == SQ.JOB_WARP and n["idx"] in SQ.WARP_STONES:
            self.open_square_job(n, jt)          # [DK Square 60-62, warp stones of the battlefield] (square.py)
        elif jt in CL.JOBS or jt == CL.JOB_BEST:
            self.release_dialog(); self.server.colosseum.job(self, jt)      # [Colosseum 81, 82, 88, 89] (colosseum.py)
        elif jt in SG.JOBS:
            self.open_siege_job(n, jt)           # [Siege 21-30, 32, observers 36 / 40] (siege.py)
        elif jt in DG.DUNGEON_NPC_JOBS:
            self.open_dungeon_job(n, jt, ji)     # [Instant Dungeons Entry 19/34 & Objects 31/39] (dungeons.py)
        elif jt == AH.NPC_JOB:
            self.open_shop_search()              # [Search Shop 59] (auction.py)
        elif jt in RB.REBIRTH_NPC_JOBS:
            RB.open_rebirth_job(self, jt, ji)    # [Rebirth 45 / Rebirth Info 46] (rebirth.py)
        else:
            # unknown to this server ... say so instead of leaving the click dead
            from .gm import _say
            _say(self, "This service is not available yet.")
            self.release_dialog()           # free the client's request lock or every later NPC click is dead
            log.warning("npc job type %d (index %d) not implemented", jt, ji)

    def skill_resets_left(self):
        """config skill_reset_limit (1 as in the original game, 0 = no limit); a Master's Mistake takes one used reset back"""
        limit = int(self.server.cfg.get("skill_reset_limit", 1))
        return min(99, max(0, limit - self.ch.get("skill_clear", 0))) if limit else 99

    async def on_skill_reset(self, p, f8):
        """0x515000f C->S (skill reset confirmed). Every skill goes back to level 1 and the SP are refunded.
        Reply 0x5150010 (0x752e50): +0 u32 DIL now, +4 u8 result (0 ok -> the client rebuilds its skill
        tree, 0x8292a0; 1 'cannot be reset anymore', 2 'no skill to reset', 3 'cannot reset')."""
        ch = self.ch
        if not ch:
            return
        if not ch.get("skill_spent") and all(l <= 1 for _, l in ch.get("skills", [])):
            return self.send(0x5150010, struct.pack("<IB", ch.get("money", 0), 2) + bytes(11))
        if not self.skill_resets_left():
            self.sys_msg("Your skills were already reset. A Master's Mistake gives you another chance.")
            return self.send(0x5150010, struct.pack("<IB", ch.get("money", 0), 1) + bytes(11))
        self.reset_skills()
        log.info("%s skill reset -> %d SP", ch["name"], ch["skillpoint"])
        # 0x5150010 +0 u32 = DIL after the reset (the dialog's "Required DIL"; resets are free here). The client
        # rebuilds its tree from the 0x5150001 re-learns but charges their level-1 SP, which auto-unlocked skills
        # do not cost here.
        self.send(0x5150010, struct.pack("<IB", ch.get("money", 0), 0) + bytes(11))
        for idx, lvl in ch["skills"]:
            self.send(0x5150001, struct.pack("<H", (idx << 4) | lvl) + bytes(14))
        # No packet sets the client's SP mid-session (LoadInfo is ignored after login), so its window shows the
        # level total minus those level-1 costs until the next login; the server's count stays authoritative.
        self.sys_msg("Skills reset: %d skill points available (shown after re-login)." % ch["skillpoint"])

    def reset_skills(self):
        """every skill back to level 1, SP refunded (NPC reset job 7)"""
        ch = self.ch
        from .skills import skills
        sk = skills().by_idx
        lv1 = lambda i: (sk[i].levels.get(1) or {}) if i in sk else {}
        # prerequisites first (LevelIndex Index/Level columns): the client refuses a re-learn whose required
        # skill it does not know yet
        todo, order = sorted(i for i, _ in ch.get("skills", [])), []
        while todo:
            ready = [i for i in todo if all(r in order or r not in todo for r, _ in lv1(i).get("req", []))] or todo[:1]
            order += ready
            todo = [i for i in todo if i not in ready]
        ch["skills"] = [[i, 1] for i in order]
        # the bar stays: every skill on it is still known (a11ui/hotbar.cpp keeps it, the old client emptied its own)
        ch["skill_spent"] = 0
        ch["skillpoint"] = pcdata.skill_points_left(ch)
        ch["skill_clear"] = ch.get("skill_clear", 0) + 1
        self.save()

    async def on_stat_reset(self, p, f8):
        """0x506000d C->S (stat reset confirmed, no payload). Reply 0x506000e (0x7467c0) +4 u8 result: 0 'Stat points
        have been reset' (the client puts the class base stats back and returns the points itself, 0x828630),
        1 'cannot be reset anymore', 3 'take off all equipments', else 'cannot reset'."""
        ch = self.ch
        if not ch:
            return
        if ch.get("suit"):                  # result 3 = "Please take off all equipments to reset."
            return self.send(0x506000e, struct.pack("<IB", 0, 3) + bytes(11))
        ch.update(pcdata.base_stats(ch["cls"]))
        ch["statpoint"] = pcdata.stat_points_left(ch)
        ch["stat_clear"] = ch.get("stat_clear", 0) + 1
        ch["hp"] = min(ch["hp"], self.max_hp()); ch["mp"] = min(ch["mp"], self.max_mp())
        self.save()
        log.info("%s stat reset -> %d points", ch["name"], ch["statpoint"])
        self.send(0x506000e, struct.pack("<IB", 0, 0) + bytes(11))

    def sync_money(self):
        """Set the client's DIL to ch["money"]: a bulk-buy reply 0x50a0008 with result 0 and count 0 runs only the
        money setter (0x829320) and the UI refresh of handler 0x7556b0."""
        self.send(0x50a0008, struct.pack("<IBB", self.ch.get("money", 0), 0, 0) + bytes(0x24) + bytes(6))

    # chat line type 12: raw markup, base colour 00FF00 = the client's own system-message green, all tabs
    # (re/patches/sys_chat.py + sys_chat_color.py).  The "[Sys] Server:" prefix gets its own colour.
    SYS_LINE_TYPE = 12
    SYS_PREFIX = "<color=FFC800>[Sys] Server:<color=00FF00> "   # nested open tag: "</color>" did not return to green

    def sys_msg(self, text):
        """A green "[Sys] ..." line in this player's chat box only (0x7000002 with a line type, no banner, no
        speaker name or speech bubble; re/patches/sys_chat.py)."""
        for line in ND.plain(self.server, str(text)).split("\n"):
            # the line is raw markup: neutralise tag brackets in the text itself
            for k, part in enumerate(chat_wrap(line.replace("<", "(").replace(">", ")"))):
                self.send(0x7000002, EV.pack_banner((self.SYS_PREFIX if not k else "") + part, self.SYS_LINE_TYPE))

    async def on_warp_trigger(self, p, f8):
        """0x5160000 C->S (client 0x53bd50 when walking into an arrange/warp.csv trigger): +0 u16 WarpIndex.
        Always replies 0x5160001 (client 0x537290 -> 0x53ac00): frees DAT_00b5cc70 lock;
        +0 u32 result (0 ok -> warp to +4 u16 map, +6 u16 x, +8 u16 y; 1 error message; 2 silent refuse)."""
        if not self.ch:
            return
        if self.dead or len(p) < 2:
            return self.send(0x5160001, struct.pack("<IHHH6x", 2, 0, 0, 0))
        warp_id = struct.unpack_from("<H", p, 0)[0]
        w = data().warps().get(warp_id)
        locs = pcdata.tables().locations
        from_loc = w and locs.get(w["from_loc"])
        to_loc = w and locs.get(w["to_loc"])
        if w and to_loc and from_loc and self.ch["map"] >= SQ.INSTANCE and from_loc["map"] == SQ.client_map(self.ch["map"]):
            f = self.server.dungeons.floor_of(self); to = to_loc["map"]      # a copy of a map: its portals lead to the same copy, or to another floor of this dungeon
            self.send(0x5160001, struct.pack("<IHHH6x", 2, 0, 0, 0))
            if f and to in f.dungeon.info["maps"]: f.dungeon.floor(to).bring(self, to_loc["x"], to_loc["y"])
            else: self.warp(self.ch["map"] if to == from_loc["map"] else to, to_loc["x"], to_loc["y"])
            self.save(); return
        if not w or not to_loc or (from_loc and from_loc["map"] != self.ch["map"]):
            log.info("%s warp trigger %d refused (map=%s from=%s to=%s)",
                     self.ch["name"], warp_id, self.ch["map"], from_loc and from_loc["map"], to_loc)
            return self.send(0x5160001, struct.pack("<IHHH6x", 2, 0, 0, 0))
        ch = self.ch
        ch["map"], ch["x"], ch["y"] = to_loc["map"], int(to_loc["x"]), int(to_loc["y"])
        self.pos = (float(to_loc["x"]), float(to_loc["y"]))
        self.last_mi = None
        self.forget_me_for_viewers()
        self.known = set()
        self.known_pc = set()
        self.hold_back()
        self.save()
        log.info("%s warp trigger %d -> map %d (%d,%d) %s",
                 ch["name"], warp_id, to_loc["map"], int(to_loc["x"]), int(to_loc["y"]), to_loc.get("name", ""))
        self.send(0x5160001, struct.pack("<IHHH6x", 0, to_loc["map"], int(to_loc["x"]), int(to_loc["y"])))

    def quest_monster(self, idx, x, y):
        """A creature a quest calls up, once per map."""
        mp = self.server.map(self.ch["map"])
        if idx in data().monsters and not any(m.idx == idx and not m.dead for m in mp.monsters.values()):
            m = Monster(self.server.new_oid(), idx, mp.id, x + 0.5, y + 0.5, 1e9, VR.roll(idx)); mp.monsters[m.oid] = m

    def pass_gate(self, m, x, y):
        """Through a gate or ferry of a quest script.  In a copy of a map (a dungeon) it leads to the same copy, or to another floor."""
        here = self.ch["map"]
        if here >= SQ.INSTANCE:
            f = self.server.dungeons.floor_of(self)
            if f and m in f.dungeon.info["maps"] and m != SQ.client_map(here): f.dungeon.floor(m).bring(self, x, y); return self.save()
            if m == SQ.client_map(here): m = here
        self.warp(m, x, y); self.save()

    async def on_teleport_pick(self, p, f8):
        """0x5170001 C->S (0x793fd0, acquires wait lock 3): +0 u16 npc index, +2 u16 fly index, +4 u8 UnitIndex.
        Always replies 0x5170002 (0x76b000, releases wait lock 3): +0 u32 result (0 ok, 1 low level, 2 low DIL,
        3 failed), +4 u16 map, +6 u16 x, +8 u16 y, +0xc u32 cost (subtracted via 0x8275e0 on result 0)."""
        if not self.ch:
            return
        fail = lambda code: (self.send(0x5170002, struct.pack("<IHHH2xI", code, 0, 0, 0, 0)), self.release_dialog())
        if not self.teleport_npc or len(p) < 5:
            fail(3)
            return
        npc_idx, fly, unit = struct.unpack_from("<HHB", p, 0)
        u = data().teleport(self.teleport_npc[1]).get(unit) if fly == self.teleport_npc[1] else None
        loc = u and pcdata.tables().locations.get(u["loc"])
        log.info("teleport fly=%d unit=%d -> %s %s", fly, unit, u, loc and loc["name"])
        if not loc:
            self.teleport_npc = None
            fail(3)
            return
        if self.ch["level"] < u["level"] and self.ch.get("camo_until", 0) < time.time():
            self.teleport_npc = None
            self.sys_msg("You must be level %d to go there." % u["level"])
            fail(1)
            return
        if self.ch.get("money", 0) < u["cost"]:
            self.teleport_npc = None
            self.sys_msg("You need %d DIL to go there." % u["cost"])
            fail(2)
            return
        ch = self.ch
        ch["money"] -= u["cost"]
        ch["map"], ch["x"], ch["y"] = loc["map"], int(loc["x"]), int(loc["y"])
        self.pos = (float(loc["x"]), float(loc["y"]))
        self.last_mi = None
        self.forget_me_for_viewers()
        self.known = set()
        self.known_pc = set()
        self.hold_back()
        self.teleport_npc = None
        self.save()
        self.release_dialog()
        self.send(0x5170002, struct.pack("<IHHH2xI", 0, loc["map"], int(loc["x"]), int(loc["y"]), u["cost"]))

    async def on_exchange_req(self, p, f8):
        """0x52c0005 / 0x52c0001 C->S (0x708240): +0 u32 npc id, +4 u16 exchange index, +6 u16 entry. Reply 0x52c0002
        (0x708420): +0 raw item given, +0x24 u16 price item index, +0x26 u16 price count, +0x28 u8 result (0 ok).
        On 0 the client removes the price items itself (0x8298c0) and places the item into a free bag spot first,
        merging into a stack only when that fails (0x826f40) -- mirrored here.
        An entry with a TakeItemIndex also costs that item: the client looks it up in the bag and asks with 0x52c0005, +8 pos3
        of it.  Reply 0x52c0006 (0x708710): the same, +0x28 pos3, +0x2b u8 result (6 = not there, 7 = not enough, 2 = no room);
        the client deletes the item at pos3 and puts the new one in its place (0x826fe0, 0x826fa0)."""
        if not self.ch:
            return
        oid, xi, k = struct.unpack_from("<IHH", p, 0)
        ex = data().exchange(xi) if self.exchange_npc and self.exchange_npc[1] == xi else None
        e = ex["entries"][k] if ex and k < len(ex["entries"]) else None
        log.info("exchange %d entry %d -> %s", xi, k, e)
        fail = lambda: self.send(0x52c0002, bytes(0x24) + struct.pack("<HHB", 0, 0, 1) + bytes(7))
        if not e or not I.table().get(e["give"]):
            return fail()
        bag = self.bag()
        if e["take"]:
            spot = bytes(p[8:11]).ljust(3, b"\0"); cell = bag.pos_join(*spot); mine = bag.at(cell)
            fail = lambda why=1: self.send(0x52c0006, bytes(0x24) + struct.pack("<HH", 0, 0) + spot + bytes([why]))
            if not mine or mine[1]["i"] != e["take"]:
                return fail(6)
            if bag.count(ex["price_item"]) < e["price"]:
                return fail(7)
            it = I.new_item(e["give"], e["count"])
            mine[1] = dict(it); bag.take(ex["price_item"], e["price"])
            self.save()
            return self.send(0x52c0006, I.raw(it) + struct.pack("<HH", ex["price_item"], e["price"]) + spot + b"\0")
        if bag.count(ex["price_item"]) < e["price"]:
            self.sys_msg("You need %d %s." % (e["price"], (I.table().get(ex["price_item"]) or {}).get("name", "tokens")))
            return fail()
        it = I.new_item(e["give"], e["count"])
        import copy
        snap = copy.deepcopy(self.ch["bag"])
        bag.take(ex["price_item"], e["price"])
        spot = bag.free_spot(it)
        if spot is not None:
            bag.entries.append([spot, dict(it)])
        elif bag.add(dict(it)) is None:
            self.ch["bag"] = snap
            return fail()
        self.save()
        self.send(0x52c0002, I.raw(it) + struct.pack("<HHB", ex["price_item"], e["price"], 0) + bytes(7))

    async def on_exchange_close(self, p, f8):
        """0x52c0003 -> S->C 0x52c0004 (dispatch 0x708a20 case 4): hides the Trade Center window, Play State."""
        self.exchange_npc = None
        self.send(0x52c0004, bytes(16))

    SHOP_OK, SHOP_FULL, SHOP_NO_MONEY, SHOP_FAIL = 0, 2, 3, 1

    async def on_shop_buy_req(self, p, f8):
        """0x50a0001 C->S SA_BUY request (0x756440): +0 u32 npc id, +4 u16 shop index, +6 u8 tab, +7 u8 x, +8 u8 y
        of the item in the tab's grid, +9 u8 count. Reply 0x50a0002 (0x755340): +0 u32 money left, +4 u8 result
        (0 ok, 3 'not enough DIL', 2 'inventory full', else generic), +5 u8 0 cursor / 1 auto-place, +8 raw item."""
        if not self.ch:
            return
        oid, sid, tab, x, y, cnt = struct.unpack_from("<IHBBBB", p, 0)
        log.info("shop buy npc=%08x shop=%d tab=%d pos=%d,%d n=%d", oid, sid, tab, x, y, cnt)
        sh = data().shop(sid)
        ent = None
        if sh and self.shop and self.shop[1] == sid and tab < len(sh["tabs"]):
            ent = next((e for e in sh["tabs"][tab]["items"] if (e["x"], e["y"]) == (x, y)), None)
        t = ent and I.table().get(ent["i"])
        if not t:
            return self.send_shop_buy(self.SHOP_FAIL)
        it = I.new_item(ent["i"], max(1, ent["stack"]) * max(1, cnt))
        deal = SP.Deal(self, sid, tab, it, sh["tabs"][tab]["buy_ratio"])
        if deal.why:
            return self.send_shop_buy(self.SHOP_FAIL)
        if deal.short():
            return self.send_shop_buy(self.SHOP_NO_MONEY)
        if not self.place_item(it):
            return self.send_shop_buy(self.SHOP_FULL)
        before = self.ch.get("money", 0); deal.pay(); self.server.siege.tax(before - self.ch.get("money", 0))
        self.save()
        self.send_shop_buy(self.SHOP_OK, it)
        deal.tell()

    def send_shop_buy(self, result, it=None):
        self.send(0x50a0002, struct.pack("<IBB", self.ch.get("money", 0), result, 1) + bytes(2)
                  + (I.raw(it) if it else bytes(0x24)))

    async def on_shop_sell_req(self, p, f8):
        """0x50a0003 C->S sell (0x7565d0, item dropped from the cursor onto the shop + 'Yes'): +0 u32 npc id, +4 u16
        shop index; the item is the one on the cursor. Reply 0x50a0004 (0x755a00): +0 u8 result; on 0 the client
        computes the price itself (0x8294b0, mirrored by items.sell_price), adds it and clears the cursor."""
        if not self.ch:
            return
        oid, sid = struct.unpack_from("<IH", p, 0)
        sh = data().shop(sid)
        cur = self.ch.get("cursor")
        from . import pets
        if cur and pets.is_pet_item(I.norm(cur)["i"]):
            self.sys_msg("You cannot sell a pet item to a shop.")
            return self.send(0x50a0004, bytes([1]) + bytes(15))
        if not sh or not cur or not self.shop or self.shop[1] != sid:
            log.info("shop sell refused shop=%d cursor=%s", sid, cur and I.name(cur))
            return self.send(0x50a0004, bytes([1]) + bytes(15))
        gain = I.sell_price(cur, sh["sell_ratio"], sh["max_sell"])
        if pcdata.money_room(self.ch, gain) < gain:
            self.sys_msg("You cannot sell items because you have too much DIL.")
            return self.send(0x50a0004, bytes([1]) + bytes(15))
        log.info("shop sell %s for %d", I.name(cur), gain)
        self.ch["cursor"] = None
        self.ch["money"] = self.ch.get("money", 0) + gain
        self.save()
        self.send(0x50a0004, bytes([0]) + bytes(15))

    async def on_shop_close_req(self, p, f8):
        """0x50a0005 C->S (0x756660, empty): the shop's close button.  Reply 0x50a0006 (0x755c90 '>>>>> Shop
        Close') closes the window and clears the request lock; unanswered, the shop could not be closed."""
        log.info("shop close")
        self.shop = None
        self.send(0x50a0006, bytes(16))

    async def on_shop_bulk_buy(self, p, f8):
        """0x50a0007 C->S bulk buy (0x756500): same body as SA_BUY, +9 u8 count = how many separate items.
        Reply 0x50a0008 (0x7556b0): +0 u32 money left, +4 u8 result (0 ok, 2 'not enough DIL', 1 'inventory full',
        else generic), +6 raw item, +0x2a u8 count (the client auto-places the item that many times)."""
        if not self.ch:
            return
        oid, sid, tab, x, y, cnt = struct.unpack_from("<IHBBBB", p, 0)
        sh = data().shop(sid)
        ent = None
        if sh and self.shop and self.shop[1] == sid and tab < len(sh["tabs"]):
            ent = next((e for e in sh["tabs"][tab]["items"] if (e["x"], e["y"]) == (x, y)), None)
        log.info("shop bulk buy shop=%d tab=%d pos=%d,%d n=%d -> %s", sid, tab, x, y, cnt, ent)
        res = lambda r, it=None, n=0: self.send(0x50a0008, struct.pack("<IBB", self.ch.get("money", 0), r, 0)
                                                 + (I.raw(it) if it else bytes(0x24)) + bytes([n]) + bytes(5))
        if not ent or not I.table().get(ent["i"]) or cnt < 1:
            return res(3)
        it = I.new_item(ent["i"], max(1, ent["stack"]))
        deal = SP.Deal(self, sid, tab, it, sh["tabs"][tab]["buy_ratio"], cnt)
        if deal.why:
            return res(3)
        if deal.short():
            return res(2)
        import copy
        snap = copy.deepcopy((self.ch.get("bag"), self.ch.get("suit")))
        for _ in range(cnt):
            if not self.place_item(dict(it)):
                self.ch["bag"], self.ch["suit"] = snap
                self.save()
                return res(1)
        before = self.ch.get("money", 0); deal.pay(); self.server.siege.tax(before - self.ch.get("money", 0))
        self.save()
        res(0, it, cnt)
        deal.tell()

    async def on_suit_change(self, p, f8):
        """0x50c0000 C->S: suit/equipment change."""
        if not self.ch:
            return
        log.info("suit change req")

    async def on_suit_swap(self, p, f8):
        """0x50c0002 C->S: suit/equipment swap."""
        if not self.ch:
            return
        log.info("suit swap req")

    async def on_action_target(self, p, f8):
        """0x6020001 C->S normal ranged attack (builders 0x5325f0 / 0x5326b0).

        +0 u32 attacker, +4 u32 target kind (1 = monster), +8 u32 target,
        +0xc u8 action. Unlike melee's 0x6000000, Hunters use this request for
        ordinary bow/crossbow auto-attacks."""
        if not self.ch or self.dead or len(p) < 13:
            return
        att, kind, tgt = struct.unpack_from("<III", p, 0)
        if att == self.ch["id"] and self.may_strike():
            # Bows/crossbows have Wear : Range = 14 in itemweapon.csv; player_attack adds
            # the client's target radius (monster.csv Width + 1.0) and draw wind-up slack.
            w = self.weapon() if hasattr(self, "weapon") else None
            reach = (w.get("range") if w else 0) or 14
            self.server.player_attack(self, tgt, reach=reach, auto=True)

    async def on_remote_delete(self, p, f8):
        """0x5120003 C->S: client asks to delete a finished/timed-out remote projectile actor."""
        if not self.ch or len(p) < 4:
            return
        oid = struct.unpack_from("<I", p, 0)[0]
        if hasattr(self.server, "active_remotes") and oid in self.server.active_remotes:
            self.send(0x50d0005, struct.pack("<I", oid))

    async def on_remote_contact(self, p, f8):
        """0x6020002 C->S: client projectile contact notification ({u32 remote, u32 target, u32})."""
        return

    async def on_stat_req(self, p, f8):
        """0x509000a C->S: stat request."""
        if not self.ch:
            return
        log.info("stat req")

    async def on_stat_resp(self, p, f8):
        """0x509000b C->S: stat response."""
        if not self.ch:
            return
        log.info("stat resp")

    async def on_inven_req(self, p, f8):
        """C->S 0x5010000 (0x704e60 / 0x760260, acquires wait lock 0): +0 u32 suit belt slot (15..17).
        S->C 0x5010001 (0x75f250): frees wait lock 0; +0 u32 kind (0 = consume belt slot +4 u32, 2 = refused)."""
        if not self.ch:
            return
        slot = struct.unpack_from("<I", p, 0)[0] if len(p) >= 4 else 0
        e = self.suit_get(slot) if slot in (15, 16, 17) else None
        it = e and I.table().get(e[1]["i"])
        self._use_entry, self._after_use = e, None
        ok = bool(it) and not self.dead and self._use_effect(it)
        log.info("%s belt use slot=%d -> %s %s", self.ch["name"], slot, it and it["name"], "ok" if ok else "refused")
        if ok:
            if e[1].get("c") and e[1]["c"] > 1:
                e[1]["c"] -= 1
            elif e in self.ch["suit"]:
                self.ch["suit"].remove(e)
            self.save()
            self.send(0x5010001, struct.pack("<II", 0, slot) + bytes(8))
            if self._after_use:
                self._after_use()
                self._after_use = None
        else:
            self.send(0x5010001, struct.pack("<II", 2, slot) + bytes(8))

    async def on_inven_action(self, p, f8):
        """C->S 0x5010002 (0x760890) -> S->C 0x5010003 (0x75f480): frees wait lock 0."""
        if not self.ch:
            return
        log.info("inven action")
        self.send(0x5010003, struct.pack("<I", 2) + bytes(12))

    async def on_close(self):
        self.trade_drop()
        if self.ch: self.duel_leave()
        PA.gone(self)
        self.fishing_cancel()
        PT.despawn(self)
        self.notify_guild_logout()
        try:
            self.notify_friends_logout()
        except Exception:
            log.exception("messenger logout")
        if self.ch and (self.ch.get("market") or {}).get("open"):
            try:
                self.market_close(notify=False)
            except Exception:
                log.exception("market close on logout")
        if self.ch and getattr(self.server, "square", None):
            try:
                self.server.party_pvp.gone(self)
                self.server.colosseum.gone(self)
                self.server.square.gone(self)
            except Exception:
                log.exception("square logout cleanup")
        dg = getattr(getattr(self, "server", None), "dungeons", None)
        if dg and self.ch:
            try:
                dg.on_player_logout(self)
            except Exception:
                log.exception("dungeon logout cleanup")
        if self.ch:
            try:
                self.server.db.save_char(self.ch)
            except Exception:
                log.exception("save on close")
        if self.ch and self.server.players.get(self.ch["id"]) is self:
            del self.server.players[self.ch["id"]]


def _merge_handlers(cls):
    h, n = {}, {}
    for base in reversed(cls.__mro__):
        h.update(getattr(base, "MOD_HANDLERS", {}) or {})
        n.update(getattr(base, "MOD_NAMES", {}) or {})
    h.update(cls.__dict__.get("HANDLERS", {}))
    n.update(cls.__dict__.get("NAMES", {}))
    cls.HANDLERS, cls.NAMES = h, n


_merge_handlers(GameSession)
