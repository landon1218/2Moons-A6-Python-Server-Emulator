"""In-game seasonal & promotional event manager.

Controls every seasonal and promotional event shipped with the 2007 2Moons client
so administrators can turn events on/off or switch seasons manually (via GM
commands `.event ...`, Python API, or the Server Control Panel) without restarting:

  Seasonal events (switchable with set_season() or toggled individually):
    - christmas      : Snowman NPCs Burbachi (501) & Rauf (502) in Braiken & Loa,
                       Santa's Hat (3171) & Santa Girl (3193) drops (rare: 1 in 250 kills).
    - chuseok        : Harvest Moon Festival — Chuseok Rice Cake drops (3854, 3855,
                       3862..3865) and quests 10201 / 10301.
    - valentine      : Valentine's / White Day — Event Candy, Lollipop & Heart drops
                       (3856..3861).
    - halloween      : Halloween Horror Invasion — spawns Undead Zombie (2340) &
                       Horror Dead Eye/Archer (2380/2390) in hunting maps + Candy
                       (3847/3848) & Argate bonus drops.
    - thanksgiving   : Pumpkins, Grapes and Pineapples, rarely a Thanksgiving Random Box.
    Christmas, Valentine, Halloween and Thanksgiving also dress Braiken, Loa and Ardeca (seasonmaps.py, tools/season_maps.py).

  Custom events: the files in server/custom_events/ (customevents.py), kind "custom" in the lists.

  Promotional / server events:
    - akris_invasion : Official promotional Statue of Luck (2101..2107) & Golden
                       Akris (3510..3523) invasion + periodic Shadow Akris spawns.
    - celebration    : Event of Celebration (+25% EXP & Drop + Celebration Blessing
                       / Welcome items 60037 / 60038).
    - double_exp     : 2x EXP server-wide multiplier.
    - double_drop    : 2x Drop rate server-wide multiplier.
    - double_dil     : 2x DIL drop server-wide multiplier.

Server-wide notice banner packet (binary-verified in FUN_007618e0):
  S->C 0x7000002: +0x00 u16 msg_len (1..511), +0x02 u16 0, +0x04 NUL-terminated text.
  Displays the yellow system notice in chat (type 0x0b) AND the scrolling banner
  at the top of the game screen (FUN_0089fbe0).
"""
import logging
import random
import struct
import time

from .gamedata import data
from . import customevents as CE
from . import gearrolls as GR
from . import items as I
from . import variants as VR
from . import seasonmaps as SM

log = logging.getLogger("events")

EVENT_NPC_OID_BASE = 0x8F00000

# Catalog of all seasonal & promotional events verified against data/share/
EVENT_CATALOG = {
    "christmas": {
        "name": "Christmas / Winter Snow Festival",
        "kind": "seasonal",
        "description": "Spawns Snowman NPCs Burbachi (501) & Rauf (502) in Braiken & Loa; monsters drop Santa's Hats & Santa Girl items.",
        "start_msg": "[Event] Winter Snow Festival has begun! Visit Snowmen Burbachi & Rauf in Braiken and Loa Castle, and hunt monsters for Santa's Hats!",
        "stop_msg": "[Event] The Winter Snow Festival has ended. Thank you for celebrating!",
        "exp_mult": 1.0,
        "drop_mult": 1.0,
        "dil_mult": 1.0,
        "npcs": [
            # (map_id, npc_idx, x, y, direction)
            (0, 501, 261.0, 240.0, 0),   # Braiken Castle: Burbachi
            (0, 502, 266.0, 240.0, 0),   # Braiken Castle: Rauf
            (7, 501, 248.0, 248.0, 0),   # Loa Castle: Burbachi
            (7, 502, 253.0, 248.0, 0),   # Loa Castle: Rauf
        ],
        "mobs": [],
        "drop_chance": 0.004,                  # one gift in 250 kills
        "drops": [3171, 3193],
    },
    "chuseok": {
        "name": "Chuseok / Harvest Moon Festival",
        "kind": "seasonal",
        "description": "Monsters drop Chuseok Rice Cakes (3854, 3855, 3862-3865). Quests 10201 (Braiken) & 10301 (Loa) celebrate the harvest.",
        "start_msg": "[Event] Chuseok Harvest Moon Festival has begun! Hunt monsters to collect festive Rice Cakes!",
        "stop_msg": "[Event] The Chuseok Harvest Moon Festival has ended.",
        "exp_mult": 1.0,
        "drop_mult": 1.0,
        "dil_mult": 1.0,
        "npcs": [],
        "mobs": [],
        "drop_chance": 0.20,
        "drops": [3854, 3855, 3862, 3863, 3864, 3865],
    },
    "valentine": {
        "name": "Valentine's / White Day Candy Festival",
        "kind": "seasonal",
        "description": "Monsters drop Event Candies, Lollipops & Hearts (3856-3861).",
        "start_msg": "[Event] Valentine's & White Day Candy Festival has begun! Hunt monsters for Event Candies, Lollipops, and Hearts!",
        "stop_msg": "[Event] The Valentine's & White Day Candy Festival has ended.",
        "exp_mult": 1.0,
        "drop_mult": 1.0,
        "dil_mult": 1.0,
        "npcs": [],
        "mobs": [],
        "drop_chance": 0.20,
        "drops": [3856, 3857, 3858, 3859, 3860, 3861],
    },
    "halloween": {
        "name": "Halloween Horror Invasion",
        "kind": "seasonal",
        "description": "Spawns Undead Zombies (2340) & Horror Invaders (2380/2390) in hunting fields; monsters drop Halloween Candy & Argates.",
        "start_msg": "[Event] Halloween Horror Invasion has begun! Undead & Horror creatures roam the fields bearing Candy and Argates!",
        "stop_msg": "[Event] The Halloween Horror Invasion has ended.",
        "exp_mult": 1.0,
        "drop_mult": 1.0,
        "dil_mult": 1.0,
        "npcs": [],
        # (map_id, monster_idx, count)
        "mobs": [
            (1, 2340, 4),   # North Ares: Undead Zombie
            (2, 2340, 4),   # Denebe: Undead Zombie
            (6, 2380, 3),   # Heiharp: Horror Dead Eye
            (11, 2390, 3),  # Crespo: Horror Gielogun Archer
        ],
        "drop_chance": 0.18,
        "drops": [3847, 3848, 9901, 9903],
    },
    "thanksgiving": {
        "name": "Thanksgiving Harvest Feast",
        "kind": "seasonal",
        "description": "The three towns celebrate the harvest. Monsters drop Pumpkins, Grapes and Pineapples, rarely a Thanksgiving Random Box.",
        "start_msg": "[Event] The Thanksgiving Harvest Feast has begun! The towns are decked out for the harvest, and monsters carry Pumpkins, fruit and Thanksgiving Boxes!",
        "stop_msg": "[Event] The Thanksgiving Harvest Feast is over. Thank you for celebrating with us!",
        "exp_mult": 1.0,
        "drop_mult": 1.0,
        "dil_mult": 1.0,
        "npcs": [],
        "mobs": [],
        "drop_chance": 0.18,
        "drops": [3871] * 24 + [56608] * 12 + [56609] * 12 + [63729, 63730],   # one box in about 140 kills
    },
    "akris_invasion": {
        "name": "Golden Akris & Statue of Luck Promotion",
        "kind": "promo",
        "description": "Promotional invasion: spawns Statues of Luck (2101-2107), level-matched Akris (3510-3523), and periodic Shadow Akris with bonus Argates & D-coins.",
        "start_msg": "[Event] Golden Akris & Statue of Luck Invasion has begun! Hunt Statues of Luck and Akris across Trieste for Argates and D-coins!",
        "stop_msg": "[Event] The Golden Akris & Statue of Luck Invasion has ended.",
        "exp_mult": 1.0,
        "drop_mult": 1.0,
        "dil_mult": 1.0,
        "npcs": [],
        "mobs": [
            (1, 2101, 4), (1, 3510, 3),  # North Ares: Statue of Luck + Lv.5 Akris
            (2, 2102, 4), (2, 3512, 3),  # Denebe: Statue of Luck + Lv.15 Akris
            (3, 2103, 3), (3, 3514, 3),  # Norak Cave: Statue of Luck + Lv.25 Akris
            (6, 2104, 3), (6, 3517, 3),  # Heiharp: Statue of Luck + Lv.40 Akris
            (11, 2105, 3), (11, 3520, 3),  # Crespo: Statue of Luck + Lv.55 Akris
        ],
        "drop_chance": 0.08,
        "drops": [9901, 9903, 9902],
    },
    "celebration": {
        "name": "Event of Celebration (+25% EXP & Drop)",
        "kind": "promo",
        "description": "Promotional celebration: +25% EXP and +25% Drop rate server-wide, plus bonus Celebration Blessing/Welcome drops (60037/60038).",
        "start_msg": "[Event] Event of Celebration is now LIVE! Enjoy +25% EXP and +25% Drop rates across all maps!",
        "stop_msg": "[Event] The Event of Celebration has ended.",
        "exp_mult": 1.25,
        "drop_mult": 1.25,
        "dil_mult": 1.0,
        "npcs": [],
        "mobs": [],
        "drop_chance": 0.05,
        "drops": [60037, 60038],
    },
    "double_exp": {
        "name": "2x EXP Event",
        "kind": "promo",
        "description": "Doubles all monster EXP gained across the entire server.",
        "start_msg": "[Event] 2x EXP Event is now ACTIVE! Gain double experience from all monsters!",
        "stop_msg": "[Event] The 2x EXP Event has ended.",
        "exp_mult": 2.0,
        "drop_mult": 1.0,
        "dil_mult": 1.0,
        "npcs": [],
        "mobs": [],
        "drop_chance": 0.0,
        "drops": [],
    },
    "double_drop": {
        "name": "2x Drop Rate Event",
        "kind": "promo",
        "description": "Doubles monster item drop rates across the entire server.",
        "start_msg": "[Event] 2x Drop Rate Event is now ACTIVE!",
        "stop_msg": "[Event] The 2x Drop Rate Event has ended.",
        "exp_mult": 1.0,
        "drop_mult": 2.0,
        "dil_mult": 1.0,
        "npcs": [],
        "mobs": [],
        "drop_chance": 0.0,
        "drops": [],
    },
    "double_dil": {
        "name": "2x DIL Event",
        "kind": "promo",
        "description": "Doubles DIL dropped by monsters across the entire server.",
        "start_msg": "[Event] 2x DIL Event is now ACTIVE!",
        "stop_msg": "[Event] The 2x DIL Event has ended.",
        "exp_mult": 1.0,
        "drop_mult": 1.0,
        "dil_mult": 2.0,
        "npcs": [],
        "mobs": [],
        "drop_chance": 0.0,
        "drops": [],
    },
}

SEASONAL_KEYS = tuple(k for k, v in EVENT_CATALOG.items() if v["kind"] == "seasonal")


def pack_banner(text, line_type=0):
    """Build payload for S->C 0x7000002 (FUN_007618e0):
    +0x00 u16 msg_len (1..511), +0x02 u16 line type, +0x04 NUL-terminated text.
    line_type 0 = original notice (yellow chat line + scrolling banner). Non-zero (re/patches/sys_chat.py) = only a
    chat line of that type/colour, no banner (9 = green, used by GameSession.sys_msg)."""
    b = text.encode("latin-1", "replace")[:500]
    if not b:
        b = b" "
    return struct.pack("<HH", len(b) + 1, line_type) + b + b"\0"


class EventManager:
    """Attached to World as world.events; persists active events in DB server_state."""

    def __init__(self, world):
        self.world = world
        self.active = set()
        self.festivals = []   # seasonal events in the order they were switched on: the last one dresses the towns (seasonmaps.py)
        self._npc_oids = {}   # event_key -> [(map_id, oid), ...]
        self._mob_oids = {}   # event_key -> [(map_id, oid), ...]
        self._next_npc_oid = EVENT_NPC_OID_BASE
        self.builtin = EVENT_CATALOG
        self.custom = CE.Files(self)
        self._load_state()

    def entry(self, key):
        """The catalogue entry of a built-in or custom event, None when there is no such event."""
        return EVENT_CATALOG.get(key) or self.custom.events.get(key)

    def entries(self):
        return dict(EVENT_CATALOG, **self.custom.events)

    def _load_state(self):
        """Every event starts OFF at server start (user rule: 1x rates, no events until an admin turns them on).
        config.json "events_on_start": [keys] may list events to enable at startup."""
        self.active = {k for k in self.world.cfg.get("events_on_start", []) if self.entry(k)}
        self.festivals = [k for k in self.world.cfg.get("events_on_start", []) if k in self.active and k in SM.LOOKS]
        self.world.db.set_state("active_events", sorted(self.active))
        for k in self.active: self.custom.start(k)

    def _save_state(self):
        self.world.db.set_state("active_events", sorted(self.active))

    def is_active(self, key):
        return key in self.active

    def current_season(self):
        for k in SEASONAL_KEYS:
            if k in self.active:
                return k
        return None

    def multipliers(self):
        """Return (exp_mult, drop_mult, dil_mult) from all currently active events."""
        em, dm, mm = 1.0, 1.0, 1.0
        for k in self.active:
            ev = self.entry(k)
            if not ev:
                continue
            em *= ev["exp_mult"]
            dm *= ev["drop_mult"]
            mm *= ev["dil_mult"]
        return em, dm, mm

    def status_list(self):
        """Structured list of all events for GM / Control Panel / API."""
        out = []
        self.custom.scan()
        for key, ev in self.entries().items():
            out.append({
                "key": key,
                "name": ev["name"],
                "kind": ev["kind"],
                "description": ev["description"],
                "active": key in self.active,
                "exp_mult": ev["exp_mult"],
                "drop_mult": ev["drop_mult"],
                "dil_mult": ev["dil_mult"],
                "spawned_npcs": len(self._npc_oids.get(key, [])),
                "spawned_mobs": len(self._mob_oids.get(key, [])),
            })
            if ev["kind"] == "custom":
                out[-1].update(self.custom.show(key))
        return out

    def enable(self, key, announce=True):
        key = key.lower().strip()
        self.custom.scan()
        ev = self.entry(key)
        if not ev:
            return False, "Unknown event: %r" % key
        if key in self.active:
            return True, "%s is already active." % ev["name"]
        dress = SM.look(self.world)
        self.active.add(key)
        self.festivals = [k for k in self.festivals if k != key] + [key] * (key in SM.LOOKS)
        self._save_state()
        for mp in list(self.world.maps.values()):
            self._spawn_event_on_map(key, mp)
        if announce and ev.get("start_msg"):
            self.world.herald(ev["start_msg"].replace("[Event]", "{[Event]}", 1))
        self.custom.start(key)
        SM.changed(self.world, dress)
        log.info("event enabled: %s", key)
        return True, "Enabled event: %s" % ev["name"]

    def disable(self, key, announce=True):
        key = key.lower().strip()
        ev = self.entry(key)
        if not ev:
            return False, "Unknown event: %r" % key
        if key not in self.active:
            return True, "%s is already off." % ev["name"]
        self.custom.stop(key)
        dress = SM.look(self.world)
        self.active.discard(key)
        self._save_state()
        self._despawn_event(key)
        # If akris_invasion turned off, also clear active shadow akris cleanly
        if key == "akris_invasion" and self.world.shadow_akris:
            sa = self.world.shadow_akris
            mp = self.world.maps.get(sa["map_id"])
            if mp:
                m = sa["monster"]
                mp.monsters.pop(m.oid, None)
                self.world.despawn(mp.id, [m.oid])
            self.world.shadow_akris = None
        if announce and ev.get("stop_msg"):
            self.world.herald(ev["stop_msg"].replace("[Event]", "{[Event]}", 1))
        SM.changed(self.world, dress)
        log.info("event disabled: %s", key)
        return True, "Disabled event: %s" % ev["name"]

    def set_season(self, season, announce=True):
        """Switch the active seasonal event (christmas|chuseok|valentine|halloween|thanksgiving|none)."""
        s = (season or "none").lower().strip()
        if s in ("none", "off", "clear", ""):
            turned_off = []
            for k in SEASONAL_KEYS:
                if k in self.active:
                    self.disable(k, announce=announce)
                    turned_off.append(k)
            return True, "Seasonal events disabled (%s)." % (", ".join(turned_off) or "none were active")
        if s not in SEASONAL_KEYS:
            return False, "Unknown season %r. Valid: %s, none" % (s, ", ".join(SEASONAL_KEYS))
        for k in SEASONAL_KEYS:
            if k != s and k in self.active:
                self.disable(k, announce=False)
        return self.enable(s, announce=announce)

    # ---------- dynamic map spawns / despawns ----------
    def on_map_load(self, mp):
        """Called from World.map() when a map is instantiated."""
        for key in list(self.active):
            self._spawn_event_on_map(key, mp)
        self.custom.tell_all("on_map_load", mp)

    def tick(self, now):
        self.custom.tick(now)

    def _spawn_event_on_map(self, key, mp):
        ev = self.entry(key)
        if not ev:
            return
        from .world import Monster

        # 1. Event NPCs
        existing_npcs = {(mid, mp.npcs[oid]["idx"]) for mid, oid in self._npc_oids.get(key, [])
                         if mid == mp.id and oid in mp.npcs}
        for map_id, npc_idx, x, y, direction in ev.get("npcs", ()):
            if map_id != mp.id or (map_id, npc_idx) in existing_npcs:
                continue
            self._next_npc_oid += 1
            oid = self._next_npc_oid
            n = {"oid": oid, "idx": npc_idx, "x": x, "y": y, "dir": direction}
            mp.npcs[oid] = n
            self._npc_oids.setdefault(key, []).append((map_id, oid))
            log.info("event %s spawned NPC %d oid=%08x on map %d (%.1f,%.1f)", key, npc_idx, oid, map_id, x, y)

        # 2. Event Monsters (placed near valid spawn points on the map so they are always walkable)
        if any(mid == mp.id for mid, _ in self._mob_oids.get(key, [])):
            return
        mons_table = data().monsters
        for map_id, mon_idx, count in ev.get("mobs", ()):
            if map_id != mp.id or mon_idx not in mons_table:
                continue
            pts = mp.spawn_points
            for i in range(count):
                if pts:
                    _idx, _rs, bx, by = pts[(i * max(1, len(pts) // max(1, count))) % len(pts)]
                    sx = bx + random.uniform(-2.0, 2.0)
                    sy = by + random.uniform(-2.0, 2.0)
                else:
                    sx, sy = 250.0 + i * 3.0, 250.0
                m = Monster(self.world.new_oid(), mon_idx, map_id, sx, sy, 180, VR.roll(mon_idx))
                mp.monsters[m.oid] = m
                self._mob_oids.setdefault(key, []).append((map_id, m.oid))
            log.info("event %s spawned %d x monster %d on map %d", key, count, mon_idx, map_id)

    def _despawn_event(self, key):
        for map_id, oid in self._npc_oids.pop(key, []):
            mp = self.world.maps.get(map_id)
            if mp and oid in mp.npcs:
                del mp.npcs[oid]
                self.world.despawn(map_id, [oid])
        for map_id, oid in self._mob_oids.pop(key, []):
            mp = self.world.maps.get(map_id)
            if mp and oid in mp.monsters:
                del mp.monsters[oid]
                self.world.despawn(map_id, [oid])

    # ---------- monster kill drops & player login notification ----------
    def on_monster_killed(self, mp, m, killer_sess):
        """Inject bonus seasonal/promotional event drops when a monster dies."""
        itbl = I.table()
        # Extra reward when killing promotional Statue of Luck (2101..2107) or Akris (3510..3523)
        if "akris_invasion" in self.active and (2101 <= m.idx <= 2107 or 3510 <= m.idx <= 3523):
            bonus_idx = random.choice([9901, 9903, 9902])
            if itbl.get(bonus_idx):
                self.world.drop_item(mp.id, m.x, m.y, I.new_item(bonus_idx), owner=None)
            if killer_sess and killer_sess.ch:
                killer_sess.ch["dcoin"] = killer_sess.ch.get("dcoin", 0) + 10
        self.custom.tell_all("on_monster_killed", mp, m, killer_sess)
        for key in list(self.active):
            ev = self.entry(key)
            if not ev or not ev["drops"] or ev["drop_chance"] <= 0:
                continue
            if random.random() < min(1.0, ev["drop_chance"] * self.world.effective_drop_rate() / max(1.0, self.world.drop_rate)):
                idx = random.choice(ev["drops"])
                t = itbl.get(idx)
                if t:
                    cnt = 1 if t["stack"] else None
                    self.world.drop_item(mp.id, m.x, m.y, GR.roll(idx, cnt, m.idx, m.variant), owner=None)

    def on_player_enter(self, sess):
        """Inform joining players of active seasonal / promo events."""
        names = [self.entry(k)["name"] for k in sorted(self.active) if self.entry(k)]
        if names:
            sess.sys_msg("Active Events: " + ", ".join(names))
        self.custom.tell_all("on_player_enter", sess)

    def on_map_enter(self, sess):
        self.custom.tell_all("on_map_enter", sess)

    def on_map_loaded(self, sess):
        """The client has built its map: windows that were open before are gone."""
        for k in self.custom.running(): self.custom.events[k]["object"].watching.pop(sess.ch["id"], None)

    def raiders(self, map_id):
        """The monsters of events on a map that everybody there should fight (bots/brain.py joins in), [] when there are none."""
        out = []
        for k in self.custom.running():
            out += self.custom.call(k, "foes", map_id) or []
        return out


def command(sess, args, say):
    """GM command handler for `.event` / `!event`:
      .event list
      .event on <key>
      .event off <key>
      .event season <christmas|chuseok|valentine|halloween|thanksgiving|none>
      .event set <key> <setting> <value>     settings of a custom event
      .event do <key> <action>               its buttons
      .event announce <message>
    """
    em = sess.server.events
    if not args or args[0].lower() in ("list", "status"):
        lines = ["Events (season=%s):" % (em.current_season() or "none")]
        for e in em.status_list():
            lines.append("  [%s] %s (%s) - %s" % ("ON " if e["active"] else "OFF", e["key"], e["kind"], e["name"]))
        say(sess, "\n".join(lines))
        return
    sub = args[0].lower()
    if sub in ("on", "start", "enable") and len(args) >= 2:
        _ok, msg = em.enable(args[1])
        say(sess, msg)
    elif sub in ("off", "stop", "disable") and len(args) >= 2:
        _ok, msg = em.disable(args[1])
        say(sess, msg)
    elif sub == "season" and len(args) >= 2:
        _ok, msg = em.set_season(args[1])
        say(sess, msg)
    elif sub == "set" and len(args) >= 4:
        _ok, msg = em.custom.configure(args[1].lower(), {args[2]: " ".join(args[3:])})
        say(sess, msg)
    elif sub == "do" and len(args) >= 3:
        _ok, msg = em.custom.act(args[1].lower(), args[2])
        say(sess, msg)
    elif sub in ("announce", "banner", "notice") and len(args) >= 2:
        text = " ".join(args[1:])
        sess.server.announce_banner(text)
        say(sess, "Banner sent: %s" % text)
    else:
        say(sess, "Usage: .event list | on <key> | off <key> | season <christmas|chuseok|valentine|halloween|thanksgiving|none> | set <key> <setting> <value> | "
                  "do <key> <action> | announce <msg>")
