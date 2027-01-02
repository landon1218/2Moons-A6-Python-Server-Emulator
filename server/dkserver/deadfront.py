"""Dead Front (Maps 39..44, Chain of Fire NPCs 3103..3108) full implementation.

Binary-verified protocol (Dekaron.exe 2007):
  Advertisement popup + blinking alarm icon + sound:
    S->C 0x530001b (FUN_00701fc0, header field8 = now_ms()):
      +0x00 u32 (0 = "Waiting for Entrance", green; 1 = "Application Time", orange; 2 = "Application Wait", yellow)
      +0x04 u32 duration_ms
      Opens the small box ui_remainwartimewnd.txt, which counts down.  0x50f003e {u32 windows} closes it (a11ui/deadfront.cpp).

  Official center-screen Dead Front status notices & HUD:
    S->C 0x530000a (FUN_00702450):
      +0x00 u32 state (0 = "application has started", 1 = "application has ended", 4 = battle start + show ui_dungeoninfownd,
                       5 = "battle ended", 10 = "Those who were chosen .. please enter the Dead Front")
    S->C 0x5300014 (FUN_00702ac0, header field8 = now_ms()):
      +0x00 u32 stage, +0x04 u32 duration_ms -> opens/updates ui_dungeontimewnd countdown + sound.  Stages: 0 "Waiting to Start"
      (writes debug lines), 1 "Time Limit", 2 "Waiting for Battle" and "The final battle start in a moment", 3 "Battle Time",
      4 / 5 extra time, 6 "Waiting for End"
    S->C 0x5300009 (FUN_007022c0): +0x00 u32 cat, +0x04 u32 sub -> notice: 1, 0 "application will begin shortly"; 2, 3 "1 minute left
      until .. application ends"; 7, 1 / 3 / 4 "2 minutes / 1 minute / 30 seconds until .. battle starts"; 8, 1 "will end in 3 minutes"
    S->C 0x5300012 (FUN_00702100): clears Dead Front HUD / mode on exit

  Chain of Fire (Map 45) NPC dialogs (JobType 37 = Register, JobType 38 = Enter):
    JobType 37 -> S->C 0x5300001 {u32 map_id} (FUN_00766060 opens register confirm dialog)
      C->S 0x5300002 {u16 map_id} (lock 4) -> S->C 0x5300003 {u32 result} (FUN_00765f00, 0 = registered)
    JobType 38 -> S->C 0x5300000 {u32 map_id} (FUN_00765b70 opens enter confirm dialog)
      C->S 0x5300005 {u16 map_id} (lock 3) -> S->C 0x5300006 (FUN_00765990):
        +0x00 u32 result (0 = ok), +0x04 u8[3] ticket_bag_pos (bag, x, y -> removed by FUN_00826e30),
        +0x08 u16 map_id, +0x0a u16 x, +0x0c u16 y (warp via FUN_00511a30)
    Close dialog: C->S 0x5300015 -> S->C 0x530001a {u32 0}
"""
import logging
import math
import random
import struct
import time

from .gamedata import data
from .net import now_ms
from . import items as I
from . import variants as VR

log = logging.getLogger("deadfront")

DF_NPC_JOBS = (37, 38)
DF_ENTRY_POS = (263, 394)       # Official location.csv 11124..11134, verified walkable in dead_front_rabble.mac
DF_EXIT_POS = (45, 334, 252)    # Official location.csv 11125..11135 (Chain of Fire)

# adv_reward: adventure points, the row AdvRatio of share/partywar/result.csv (tiers 6 and 7: of A11's table); how the old
# server multiplied it is not known, here every winner of a cleared fortress gets it once.  Guilds need them (guild.py, donate).
# All 6 tiers verified against npc.csv (3103..3108), itemetc.csv (6115..6120), monster.csv (3000..3323)
TIERS = {
    39: {"tier": 0, "name": "Rabble", "npc": 3103, "ticket": 6115, "min_lv": 21,  "max_lv": 45,
         "mon_base": 3000, "box_base": 3300, "exp_reward": 50000,   "dil_reward": 25000,  "dcoin_reward": 25, "adv_reward": 4351},
    40: {"tier": 1, "name": "Common", "npc": 3104, "ticket": 6116, "min_lv": 46,  "max_lv": 70,
         "mon_base": 3050, "box_base": 3304, "exp_reward": 150000,  "dil_reward": 50000,  "dcoin_reward": 40, "adv_reward": 26181},
    41: {"tier": 2, "name": "Baron",  "npc": 3105, "ticket": 6117, "min_lv": 71,  "max_lv": 95,
         "mon_base": 3100, "box_base": 3308, "exp_reward": 350000,  "dil_reward": 100000, "dcoin_reward": 60, "adv_reward": 71749},
    42: {"tier": 3, "name": "Earl",   "npc": 3106, "ticket": 6118, "min_lv": 96,  "max_lv": 115,
         "mon_base": 3150, "box_base": 3312, "exp_reward": 750000,  "dil_reward": 200000, "dcoin_reward": 80, "adv_reward": 167517},
    43: {"tier": 4, "name": "Duke",   "npc": 3107, "ticket": 6119, "min_lv": 116, "max_lv": 130,
         "mon_base": 3200, "box_base": 3316, "exp_reward": 1500000, "dil_reward": 350000, "dcoin_reward": 100, "adv_reward": 273089},
    44: {"tier": 5, "name": "Arc",    "npc": 3108, "ticket": 6120, "min_lv": 131, "max_lv": 255,
         "mon_base": 3250, "box_base": 3320, "exp_reward": 3000000, "dil_reward": 500000, "dcoin_reward": 150, "adv_reward": 346249},
    # A11: two more tiers (npc.csv 3109/3110, tickets 6221/6731, same creature order from another base, same map geometry;
    # rewards and treasure box numbers continue the pattern above)
    60: {"tier": 6, "name": "Doom",   "npc": 3109, "ticket": 6221, "min_lv": 151, "max_lv": 255,
         "mon_base": 5000, "box_base": 3324, "exp_reward": 5000000, "dil_reward": 750000, "dcoin_reward": 200, "adv_reward": 425470},
    160: {"tier": 7, "name": "Hell",  "npc": 3110, "ticket": 6731, "min_lv": 166, "max_lv": 255,
          "mon_base": 6142, "box_base": 3328, "exp_reward": 8000000, "dil_reward": 1000000, "dcoin_reward": 250, "adv_reward": 553111},
}
# A11's second set of the same eight fortresses (DK_Chain of Fire, map 84)
TIERS.update({m: dict(TIERS[t], npc=n, name="DK " + TIERS[t]["name"]) for m, t, n in (
    (77, 39, 3123), (78, 40, 3124), (79, 41, 3125), (80, 42, 3126), (81, 43, 3127), (82, 44, 3128), (83, 60, 3129), (161, 160, 3130))})

# Verified connected walkable waypoints from (263, 394) straight down the Dead Front fortress bridge
WAVE_DEFS = [
    # (title, offsets_from_mon_base, [(x, y), ...])
    ("Wave 1: Valley Vanguard",    [0, 1, 2, 3, 4, 5, 6, 7],        [(248, 395), (230, 392)]),
    ("Wave 2: Fortress Bridge",    [10, 11, 12, 13, 14, 15, 24, 25], [(210, 392), (190, 392)]),
    ("Wave 3: Semi-Boss Las Alhage", [16, 26, 27, 28],              [(170, 392)]),
    ("Wave 4: Inner Fortress",     [17, 18, 19, 20, 21, 22, 29, 30], [(140, 392), (120, 392)]),
    ("Wave 5: Final Boss Oppucus", [23, 31, 32],                    [(140, 392)]),
]

# Phase durations (seconds) — sensible defaults, can be overridden via config or start()
DEFAULT_DURATIONS = {
    "announce": 120,    # 2 min pre-warning alarm popup + sound
    "register": 180,    # 3 min registration window
    "enter":    120,    # 2 min entry window
    "reward":   60,     # 1 min treasure box looting before warp back to Chain of Fire
}
BATTLE_S = 25 * 60      # all waves together

PHASE_IDLE = "IDLE"
PHASE_ANNOUNCE = "ANNOUNCE"
PHASE_REGISTER = "REGISTER"
PHASE_ENTER = "ENTER"
PHASE_RUNNING = "RUNNING"
PHASE_REWARD = "REWARD"

ALARM_MODE_FOR_PHASE = {PHASE_ANNOUNCE: 2, PHASE_REGISTER: 1, PHASE_ENTER: 0}      # "Application Wait", "Application Time", "Waiting for Entrance"
# notices of 0x5300009 that come when so many seconds of a phase are left
LATE_NOTICES = {PHASE_REGISTER: ((60, 2, 3),), PHASE_ENTER: ((60, 7, 3), (30, 7, 4)), PHASE_RUNNING: ((180, 8, 1),)}
# Who hears of Dead Front: everybody in the two Chains of Fire and in the fortresses, and whoever has applied
NOTICE_MAPS = {45, 84} | set(TIERS)


class DeadFrontManager:
    """Attached to World as world.deadfront; drives alarm popups, registration, entry, waves & rewards."""

    def __init__(self, world):
        self.world = world
        self.phase = PHASE_IDLE
        self.phase_started = 0.0
        self.phase_ends = 0.0
        self.durations = dict(DEFAULT_DURATIONS)
        self.said = set()       # late notices of this phase
        # char_id -> map_id (registered tier)
        self.registered = {}
        # map_id -> dict(wave=int, mobs=set(oid), boxes=set(oid), cleared=bool, participants=set(char_id), reward_ends=float)
        self.runs = {}
        # Auto-schedule interval in minutes (0 = manual trigger only)
        saved_sched = self.world.db.get_state("df_schedule_minutes", None)
        if saved_sched is None:
            saved_sched = int(self.world.cfg.get("deadfront_schedule_minutes", 240))
        self.schedule_minutes = max(0, int(saved_sched))
        self.next_auto_at = (time.monotonic() + self.schedule_minutes * 60.0) if self.schedule_minutes > 0 else 0.0

    # ---------- packet helpers ----------
    def _send_alarm(self, sess, phase_mode, dur_ms):
        """S->C 0x530001b (FUN_00701fc0): Dead Front popup window + blinking icon + sound."""
        sess.send(0x530001b, struct.pack("<II", phase_mode, max(0, int(dur_ms))) + bytes(8), field8=now_ms())
        sess.df_box = True

    def hears(self, p):
        return p.ch["map"] in NOTICE_MAPS or p.ch["id"] in self.registered

    def listeners(self):
        return [p for p in list(self.world.players.values()) if p.ch and p.in_world and self.hears(p)]

    def _close_box(self, sess, windows=1):
        if windows != 1 or getattr(sess, "df_box", False):
            sess.send(0x50f003e, struct.pack("<I", windows) + bytes(12))
        sess.df_box = False

    def _broadcast_alarm(self, dur_s):
        for p in self.listeners():
            self._send_alarm(p, ALARM_MODE_FOR_PHASE[self.phase], dur_s * 1000)

    def _send_state_notice(self, sess, state):
        """S->C 0x530000a (FUN_00702450): center-screen Dead Front state notice + sound/HUD."""
        sess.send(0x530000a, struct.pack("<I", state) + bytes(12))

    def _broadcast_state_notice(self, state, map_id=None):
        for p in self.world.players_on(map_id) if map_id is not None else self.listeners():
            self._send_state_notice(p, state)

    def _send_timer(self, sess, stage, dur_ms):
        """S->C 0x5300014 (FUN_00702ac0): Dead Front countdown timer (ui_dungeontimewnd) + sound."""
        sess.send(0x5300014, struct.pack("<II", stage, max(0, int(dur_ms))) + bytes(8), field8=now_ms())

    def _broadcast_timer(self, map_id, stage, dur_ms):
        for p in self.world.players_on(map_id):
            self._send_timer(p, stage, dur_ms)

    def _notice(self, cat, sub):
        """S->C 0x5300009 (FUN_007022c0)"""
        for p in self.listeners():
            p.send(0x5300009, struct.pack("<II", cat, sub) + bytes(8))

    def _clear_hud(self, sess):
        """S->C 0x5300012 (FUN_00702100): exits Dead Front mode & hides Dead Front HUD."""
        sess.send(0x5300012, bytes(16))

    # ---------- status / schedule ----------
    def remaining_s(self, now=None):
        if self.phase == PHASE_IDLE:
            return 0.0
        now = time.monotonic() if now is None else now
        return max(0.0, self.phase_ends - now)

    def set_schedule(self, minutes):
        self.schedule_minutes = max(0, int(minutes))
        self.world.db.set_state("df_schedule_minutes", self.schedule_minutes)
        self.next_auto_at = (time.monotonic() + self.schedule_minutes * 60.0) if self.schedule_minutes > 0 else 0.0
        return self.schedule_minutes

    def status(self):
        return {
            "phase": self.phase,
            "remaining_s": round(self.remaining_s(), 1),
            "schedule_minutes": self.schedule_minutes,
            "registered_count": len(self.registered),
            "registered_by_tier": {
                TIERS[mid]["name"]: sum(1 for m in self.registered.values() if m == mid)
                for mid in sorted(TIERS)
            },
            "active_runs": {
                str(mid): {
                    "tier": TIERS[mid]["name"],
                    "wave": r["wave"] + 1,
                    "total_waves": len(WAVE_DEFS),
                    "mobs_left": len(r["mobs"]),
                    "boxes_left": len(r["boxes"]),
                    "cleared": r["cleared"],
                    "players": len(self.world.players_on(mid)),
                }
                for mid, r in self.runs.items()
            },
        }

    # ---------- lifecycle triggers ----------
    def start(self, phase=PHASE_ANNOUNCE, announce_s=None, register_s=None, enter_s=None, reward_s=None):
        """Start a Dead Front cycle (from ANNOUNCE by default, broadcasting popup+sound to all players)."""
        if announce_s is not None:
            self.durations["announce"] = max(5, int(announce_s))
        if register_s is not None:
            self.durations["register"] = max(5, int(register_s))
        if enter_s is not None:
            self.durations["enter"] = max(5, int(enter_s))
        if reward_s is not None:
            self.durations["reward"] = max(5, int(reward_s))
        self._cleanup_all_runs(warp_out=False)
        self.registered.clear()
        self._enter_phase(phase)
        return True, "Dead Front started (phase=%s, %ds)." % (self.phase, int(self.remaining_s()))

    def advance(self):
        """Immediately advance Dead Front to the next phase."""
        order = [PHASE_IDLE, PHASE_ANNOUNCE, PHASE_REGISTER, PHASE_ENTER, PHASE_RUNNING, PHASE_REWARD]
        if self.phase == PHASE_IDLE:
            return self.start(PHASE_ANNOUNCE)
        if self.phase == PHASE_ANNOUNCE:
            self._enter_phase(PHASE_REGISTER)
        elif self.phase == PHASE_REGISTER:
            self._enter_phase(PHASE_ENTER)
        elif self.phase == PHASE_ENTER:
            self._enter_phase(PHASE_RUNNING)
        elif self.phase == PHASE_RUNNING:
            # Advance wave on all active runs; if all cleared, finish
            any_advanced = False
            for mid, run in list(self.runs.items()):
                if not run["cleared"]:
                    self._clear_run_mobs(mid, run)
                    self._advance_wave(mid, run)
                    any_advanced = True
            if not any_advanced:
                self._enter_phase(PHASE_REWARD)
        elif self.phase == PHASE_REWARD:
            self.stop(cancelled=False)
        return True, "Dead Front advanced to %s." % self.phase

    def stop(self, cancelled=True):
        """Stop Dead Front immediately, despawn wave mobs/boxes, clear HUDs & warp players out."""
        was_active = self.phase != PHASE_IDLE
        heard = self.listeners() if was_active else []
        self._cleanup_all_runs(warp_out=True)
        self.registered.clear()
        self.phase = PHASE_IDLE
        self.phase_started = 0.0
        self.phase_ends = 0.0
        if self.schedule_minutes > 0:
            self.next_auto_at = time.monotonic() + self.schedule_minutes * 60.0
        for p in list(self.world.players.values()):
            self._close_box(p)
        for p in heard:
            if cancelled:
                p.sys_msg("Dead Front was called off.")
            else:
                self._send_state_notice(p, 5)
        log.info("deadfront stopped (cancelled=%s)", cancelled)
        return True, "Dead Front stopped."

    def _enter_phase(self, phase):
        now = time.monotonic()
        self.phase = phase
        self.phase_started = now
        self.said = set()
        if phase == PHASE_ANNOUNCE:
            dur = self.durations["announce"]
            self.phase_ends = now + dur
            self._broadcast_alarm(dur)
            self._notice(1, 0)
        elif phase == PHASE_REGISTER:
            dur = self.durations["register"]
            self.phase_ends = now + dur
            self._broadcast_alarm(dur)
            self._broadcast_state_notice(0)
        elif phase == PHASE_ENTER:
            dur = self.durations["enter"]
            self.phase_ends = now + dur
            self._broadcast_alarm(dur)
            self._broadcast_state_notice(1)
            for p in self.listeners():
                if p.ch["id"] in self.registered:
                    self._send_state_notice(p, 10)
        elif phase == PHASE_RUNNING:
            # Start waves on every Dead Front tier map that currently has players inside
            active_maps = [mid for mid in sorted(TIERS) if self.world.players_on(mid)]
            if not active_maps:
                log.info("deadfront RUNNING skipped: no players entered any tier")
                self.stop(cancelled=True)
                return
            self.phase_ends = now + BATTLE_S
            for p in list(self.world.players.values()):
                self._close_box(p)
            for mid in active_maps:
                self._start_tier_run(mid)
        elif phase == PHASE_REWARD:
            dur = self.durations["reward"]
            self.phase_ends = now + dur
            for mid in list(self.runs):
                self._broadcast_timer(mid, 6, dur * 1000)
        log.info("deadfront phase -> %s (dur=%.0fs)", self.phase, self.remaining_s(now))

    # ---------- waves & monsters ----------
    def _start_tier_run(self, map_id):
        run = {
            "wave": 0,
            "mobs": set(),
            "boxes": set(),
            "cleared": False,
            "participants": {p.ch["id"] for p in self.world.players_on(map_id)},
        }
        self.runs[map_id] = run
        self._broadcast_state_notice(4, map_id=map_id)
        self._spawn_wave(map_id, run, 0)

    def _spawn_wave(self, map_id, run, wave_idx):
        from .world import Monster
        tier = TIERS[map_id]
        mp = self.world.map(map_id)
        title, offsets, spots = WAVE_DEFS[wave_idx]
        run["wave"] = wave_idx
        run["mobs"].clear()
        mons_table = data().monsters
        base = tier["mon_base"]
        for i, off in enumerate(offsets):
            midx = base + off
            if midx not in mons_table:
                midx = base
            bx, by = spots[i % len(spots)]
            ang = (i / max(1, len(offsets))) * 2 * math.pi
            sx = bx + math.cos(ang) * 2.5
            sy = by + math.sin(ang) * 2.5
            m = Monster(self.world.new_oid(), midx, map_id, sx, sy, 10 ** 9, VR.roll(midx))
            mp.monsters[m.oid] = m
            run["mobs"].add(m.oid)
        for p in self.world.players_on(map_id):
            self._show_battle(p, run, new=True)
        msg = "[Dead Front - %s] %s has appeared! (%d monsters)" % (tier["name"], title, len(run["mobs"]))
        for p in self.world.players_on(map_id):
            p.sys_msg(msg)
        log.info("deadfront map %d (%s) spawned wave %d (%d mobs)", map_id, tier["name"], wave_idx + 1, len(run["mobs"]))

    def _show_battle(self, sess, run, new=False):
        """the clock of the battle: what is left for all waves together, "Battle Time" from the final boss on"""
        last, left = run["wave"] == len(WAVE_DEFS) - 1, self.remaining_s() * 1000
        if last and new:
            self._send_timer(sess, 2, left)               # "The final battle start in a moment."
        if new and run["wave"] == 0 or last or not new:
            self._send_timer(sess, 3 if last else 1, left)

    def _clear_run_mobs(self, map_id, run):
        mp = self.world.maps.get(map_id)
        if not mp:
            run["mobs"].clear()
            return
        gone = []
        for oid in list(run["mobs"]):
            if oid in mp.monsters:
                del mp.monsters[oid]
                gone.append(oid)
        run["mobs"].clear()
        if gone:
            self.world.despawn(map_id, gone)

    def _advance_wave(self, map_id, run):
        next_wave = run["wave"] + 1
        if next_wave < len(WAVE_DEFS):
            self._spawn_wave(map_id, run, next_wave)
            return
        # Final Boss (Oppucus) defeated -> VICTORY + Treasure Boxes + Rewards!
        run["cleared"] = True
        tier = TIERS[map_id]
        self._spawn_treasure_boxes(map_id, run)
        winners = self.world.players_on(map_id)
        names = []
        for p in winners:
            p.gain_exp(tier["exp_reward"])
            p.add_money(tier["dil_reward"])
            p.ch["dcoin"] = p.ch.get("dcoin", 0) + tier["dcoin_reward"]
            p.gain_adventure_points(tier["adv_reward"])
            p.save()
            p.sys_msg("Dead Front [%s] CLEARED! Reward: +%d EXP, +%d DIL, +%d D-coins! Open the Treasure Boxes!"
                      % (tier["name"], tier["exp_reward"], tier["dil_reward"], tier["dcoin_reward"]))
            names.append(p.ch["name"])
        # If every active tier run is cleared, move to REWARD countdown
        if all(r["cleared"] for r in self.runs.values()):
            self._enter_phase(PHASE_REWARD)

    def _spawn_treasure_boxes(self, map_id, run):
        from .world import Monster
        tier = TIERS[map_id]
        mp = self.world.map(map_id)
        mons_table = data().monsters
        for k in range(4):
            bidx = tier["box_base"] + k
            if bidx not in mons_table:
                continue
            bx = 140.0 + (k - 1.5) * 3.0
            by = 392.0 + (1.5 if k % 2 == 0 else -1.5)
            m = Monster(self.world.new_oid(), bidx, map_id, bx, by, 10 ** 9)
            mp.monsters[m.oid] = m
            run["boxes"].add(m.oid)
        log.info("deadfront map %d spawned %d treasure boxes", map_id, len(run["boxes"]))

    def _cleanup_all_runs(self, warp_out=True):
        for map_id, run in list(self.runs.items()):
            mp = self.world.maps.get(map_id)
            if mp:
                gone = []
                for oid in list(run["mobs"]) + list(run["boxes"]):
                    if oid in mp.monsters:
                        del mp.monsters[oid]
                        gone.append(oid)
                if gone:
                    self.world.despawn(map_id, gone)
            if warp_out:
                for p in list(self.world.players_on(map_id)):
                    self._clear_hud(p)
                    p.warp(*DF_EXIT_POS)
        self.runs.clear()

    # ---------- world tick / kill / login / map-change hooks ----------
    def tick(self, now):
        if self.phase == PHASE_IDLE:
            if self.schedule_minutes > 0 and self.next_auto_at and now >= self.next_auto_at:
                # Only auto-start if at least one player is online
                if any(p.ch and p.in_world for p in self.world.players.values()):
                    self.start(PHASE_ANNOUNCE)
                else:
                    self.next_auto_at = now + 60.0
            return
        for left, cat, sub in LATE_NOTICES.get(self.phase, ()):
            if now >= self.phase_ends - left and (cat, sub) not in self.said:
                self.said.add((cat, sub))
                if self.phase_ends - self.phase_started > left + 5:
                    self._notice(cat, sub)
        if now >= self.phase_ends:
            if self.phase == PHASE_ANNOUNCE:
                self._enter_phase(PHASE_REGISTER)
            elif self.phase == PHASE_REGISTER:
                self._enter_phase(PHASE_ENTER)
            elif self.phase == PHASE_ENTER:
                self._enter_phase(PHASE_RUNNING)
            elif self.phase == PHASE_RUNNING:
                self.stop(cancelled=False)
            elif self.phase == PHASE_REWARD:
                self.stop(cancelled=False)

    def on_monster_killed(self, mp, m, killer_sess):
        run = self.runs.get(mp.id)
        if not run:
            return
        if m.oid in run["boxes"]:
            run["boxes"].discard(m.oid)
            # Guaranteed bonus loot from Dead Front Treasure Boxes!
            bonus = random.choice([9901, 9903, 9902])
            if I.table().get(bonus):
                self.world.drop_item(mp.id, m.x, m.y, I.new_item(bonus), owner=None)
            self.world.drop_money(mp.id, m.x, m.y, TIERS[mp.id]["dil_reward"] // 4, owner=None)
            return
        if m.oid in run["mobs"]:
            run["mobs"].discard(m.oid)
            if not run["mobs"] and not run["cleared"]:
                self._advance_wave(mp.id, run)

    def on_player_enter(self, sess):
        """Somebody stands on a map: the box of the phase where one hears of Dead Front, nothing elsewhere."""
        mode = ALARM_MODE_FOR_PHASE.get(self.phase)
        rem_ms = int(self.remaining_s() * 1000)
        if mode is not None and rem_ms > 0 and self.hears(sess):
            self._send_alarm(sess, mode, rem_ms)
        else:
            self._close_box(sess)
        run = self.runs.get(sess.ch["map"]) if sess.ch else None
        if run and self.phase == PHASE_RUNNING:
            self._show_battle(sess, run)
        elif run and self.phase == PHASE_REWARD:
            self._send_timer(sess, 6, rem_ms)
        # If player logged into a Dead Front map while no run is active, move them safely to Chain of Fire
        if sess.ch and sess.ch["map"] in TIERS and sess.ch["map"] not in self.runs and self.phase not in (PHASE_ENTER, PHASE_RUNNING, PHASE_REWARD):
            self._clear_hud(sess)
            sess.warp(*DF_EXIT_POS)

    def on_player_leave_map(self, sess, old_map, new_map):
        if old_map in TIERS and new_map not in TIERS:
            self._clear_hud(sess)
            self._close_box(sess, 3)

    # ---------- ticket helpers ----------
    def find_ticket(self, sess, tier_map_id):
        """Return (slot_int, entry) for the player's Map of Fortress ticket, or (None, None)."""
        tier = TIERS.get(tier_map_id)
        if not tier:
            return None, None
        tidx = tier["ticket"]
        for e in sess.bag().entries:
            if e[1]["i"] == tidx:
                return e[0], e
        return None, None


class DeadFrontMixin:
    """Session-level Dead Front NPC job and 0x530xxxx handlers."""

    def open_deadfront_job(self, jt, ji):
        """Chain of Fire NPC jobs: 37 = Register (0x5300001), 38 = Enter (0x5300000)."""
        if ji not in TIERS:
            self.release_dialog()
            return
        if jt == 37:
            # S->C 0x5300001 (FUN_00766060): opens Register confirm dialog
            self.send(0x5300001, struct.pack("<I", ji) + bytes(12))
        elif jt == 38:
            # S->C 0x5300000 (FUN_00765b70): opens Enter confirm dialog
            self.send(0x5300000, struct.pack("<I", ji) + bytes(12))

    async def on_dialog_530_act(self, p, f8):
        """C->S 0x5300002 (FUN_00793310, lock 4): Register for Dead Front {u16 map_id}.
        Reply S->C 0x5300003 (FUN_00765f00): frees lock 4, closes dialog, Play State 0; +0 u32 result (0 = ok)."""
        if not self.ch:
            return
        map_id = struct.unpack_from("<H", p, 0)[0] if len(p) >= 2 else 0
        df = getattr(getattr(self, "server", None), "deadfront", None)
        tier = TIERS.get(map_id)
        if not df or not tier:
            return self.send(0x5300003, struct.pack("<I", 10) + bytes(12))
        if df.phase not in (PHASE_REGISTER, PHASE_ENTER):
            self.sys_msg("Dead Front registration is not open right now (phase: %s)." % df.phase)
            return self.send(0x5300003, struct.pack("<I", 5) + bytes(12))
        lv = self.ch["level"]
        if not (tier["min_lv"] <= lv <= tier["max_lv"]):
            self.sys_msg("Dead Front [%s] requires level %d-%d." % (tier["name"], tier["min_lv"], tier["max_lv"]))
            return self.send(0x5300003, struct.pack("<I", 3) + bytes(12))
        slot, _ent = df.find_ticket(self, map_id)
        if slot is None:
            tname = (I.table().get(tier["ticket"]) or {}).get("name", "Map of Fortress")
            self.sys_msg("You need %s in your inventory to register." % tname)
            return self.send(0x5300003, struct.pack("<I", 2) + bytes(12))
        if df.registered.get(self.ch["id"]) == map_id:
            return self.send(0x5300003, struct.pack("<I", 6) + bytes(12))
        df.registered[self.ch["id"]] = map_id
        log.info("%s registered for Dead Front %s (map %d)", self.ch["name"], tier["name"], map_id)
        self.sys_msg("Registered for Dead Front [%s]!" % tier["name"])
        self.send(0x5300003, struct.pack("<I", 0) + bytes(12))

    async def on_dialog_530_warp(self, p, f8):
        """C->S 0x5300005 (FUN_007931b0, lock 3): Enter Dead Front {u16 map_id}.
        Reply S->C 0x5300006 (FUN_00765990): frees lock 3;
          +0 u32 result (0 ok), +4 u8[3] ticket (bag,x,y), +8 u16 map_id, +10 u16 x, +12 u16 y."""
        if not self.ch:
            return
        map_id = struct.unpack_from("<H", p, 0)[0] if len(p) >= 2 else 0
        df = getattr(getattr(self, "server", None), "deadfront", None)
        tier = TIERS.get(map_id)
        if not df or not tier:
            return self.send(0x5300006, struct.pack("<I", 1) + bytes(12))
        if df.phase != PHASE_ENTER:
            self.sys_msg("Dead Front entry is only open during the ENTRY phase (current: %s)." % df.phase)
            return self.send(0x5300006, struct.pack("<I", 2) + bytes(12))
        lv = self.ch["level"]
        if not (tier["min_lv"] <= lv <= tier["max_lv"]):
            self.sys_msg("Dead Front [%s] requires level %d-%d." % (tier["name"], tier["min_lv"], tier["max_lv"]))
            return self.send(0x5300006, struct.pack("<I", 3) + bytes(12))
        # Require registration for this tier (or auto-register if they have the ticket and aren't registered elsewhere)
        reg = df.registered.get(self.ch["id"])
        if reg is not None and reg != map_id:
            self.sys_msg("You are registered for Dead Front [%s], not [%s]." % (TIERS[reg]["name"], tier["name"]))
            return self.send(0x5300006, struct.pack("<I", 4) + bytes(12))
        slot, ent = df.find_ticket(self, map_id)
        if slot is None or ent is None:
            tname = (I.table().get(tier["ticket"]) or {}).get("name", "Map of Fortress")
            self.sys_msg("You need %s in your inventory to enter." % tname)
            return self.send(0x5300006, struct.pack("<I", 5) + bytes(12))
        # Consume 1 ticket from bag
        bag = self.bag()
        if ent[1].get("c") and ent[1]["c"] > 1:
            ent[1]["c"] -= 1
        else:
            bag.remove(ent)
        b_page, b_x, b_y = I.pos_split(slot)
        tx, ty = DF_ENTRY_POS
        ch = self.ch
        ch["map"], ch["x"], ch["y"] = map_id, tx, ty
        self.pos = (float(tx), float(ty))
        self.last_mi = None
        self.known = set()
        self.known_pc = set()
        self.hold_back()
        self.save()
        df.registered[ch["id"]] = map_id
        log.info("%s entered Dead Front [%s] (map %d) consuming ticket at (%d,%d,%d)",
                 ch["name"], tier["name"], map_id, b_page, b_x, b_y)
        self.send(0x5300006, struct.pack("<IBBBxHHH2x", 0, b_page, b_x, b_y, map_id, tx, ty))
        self.notify_guild_update()


def command(sess, args, say):
    """GM command handler for `.df` / `!df`:
      .df status
      .df start [announce|register|enter]
      .df next
      .df stop
      .df ticket [rabble|common|baron|earl|duke|arc|39..44]
      .df go           (warp directly to Chain of Fire NPCs)
      .df schedule <minutes|off>
    """
    df = sess.server.deadfront
    if not args or args[0].lower() == "status":
        st = df.status()
        lines = [
            "Dead Front: phase=%s remaining=%.0fs schedule=%s registered=%d" % (
                st["phase"], st["remaining_s"],
                ("%dm" % st["schedule_minutes"]) if st["schedule_minutes"] else "manual",
                st["registered_count"],
            )
        ]
        for mid, r in st["active_runs"].items():
            lines.append("  [%s] wave %d/%d mobs=%d boxes=%d players=%d cleared=%s" % (
                r["tier"], r["wave"], r["total_waves"], r["mobs_left"], r["boxes_left"], r["players"], r["cleared"]
            ))
        say(sess, "\n".join(lines))
        return
    sub = args[0].lower()
    if sub == "start":
        phase = PHASE_ANNOUNCE
        if len(args) >= 2:
            pm = {"announce": PHASE_ANNOUNCE, "register": PHASE_REGISTER, "enter": PHASE_ENTER}
            phase = pm.get(args[1].lower(), PHASE_ANNOUNCE)
        _ok, msg = df.start(phase=phase)
        say(sess, msg)
    elif sub in ("next", "advance"):
        _ok, msg = df.advance()
        say(sess, msg)
    elif sub in ("stop", "cancel", "end"):
        _ok, msg = df.stop(cancelled=(sub != "end"))
        say(sess, msg)
    elif sub == "go":
        sess.warp(*DF_EXIT_POS)
        say(sess, "Warped to Chain of Fire (map 45, 334, 252).")
    elif sub == "ticket":
        q = args[1].lower() if len(args) >= 2 else None
        mid = None
        if q is None:
            lv = sess.ch["level"]
            for m, t in sorted(TIERS.items()):
                if t["min_lv"] <= lv <= t["max_lv"]:
                    mid = m
                    break
            mid = mid or 39
        elif q.isdigit() and int(q) in TIERS:
            mid = int(q)
        else:
            for m, t in TIERS.items():
                if t["name"].lower().startswith(q):
                    mid = m
                    break
        if mid is None:
            say(sess, "Unknown tier %r. Use rabble/common/baron/earl/duke/arc or 39..44." % q)
            return
        tidx = TIERS[mid]["ticket"]
        ok = sess.give_item(I.new_item(tidx))
        tname = (I.table().get(tidx) or {}).get("name", str(tidx))
        say(sess, "%s %s" % ("Gave" if ok else "Bag full:", tname))
    elif sub == "schedule" and len(args) >= 2:
        val = 0 if args[1].lower() in ("off", "none", "0") else max(1, int(args[1]))
        df.set_schedule(val)
        say(sess, "Dead Front auto-schedule: %s" % (("every %d min" % val) if val else "off (manual only)"))
    else:
        say(sess, "Usage: .df status | start [announce|register|enter] | next | stop | ticket [tier] | go | schedule <min|off>")
