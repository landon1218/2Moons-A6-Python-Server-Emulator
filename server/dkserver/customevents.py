"""Custom events: one file in server/custom_events/ is one event.  Drop the file in and it is in the control panel's event section and in
`.event list`, switched off; nothing else has to be changed.  Taking the file out again removes it.

  name.py     an event with a course of its own: a class derived from Event (below).  See custom_events/README.md
  name.json   an event out of ready-made parts (rates, people, monsters, extra drops), the same fields as events.EVENT_CATALOG

The folder is looked at again whenever the panel or `.event list` asks for the events; a changed file is taken over while its event is off.
A mistake in a file never stops the server: it is logged, shown in the panel, and an event that keeps failing is switched off."""
import importlib.util, inspect, json, logging, math, os, random, struct, sys, time

from . import items as I
from . import walk as WK
from .gamedata import data

log = logging.getLogger("customevents")
FOLDER = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "custom_events"))
_gear = {}
MAX_FAILS = 10                                         # errors in a row before an event is switched off
FIELDS = {"name": "", "description": "", "start_msg": "", "stop_msg": "", "exp_mult": 1.0, "drop_mult": 1.0, "dil_mult": 1.0,
          "npcs": (), "mobs": (), "drop_chance": 0.0, "drops": ()}


# ---------- settings an admin can change in the panel ----------
class Setting:
    """kind: choice (options = [(value, label)]), number (low..high), flag, text"""
    def __init__(self, kind, label, default, help="", options=(), low=None, high=None):
        self.kind, self.label, self.default, self.help = kind, label, default, help
        self.options, self.low, self.high = [tuple(o) if isinstance(o, (list, tuple)) else (o, str(o)) for o in options], low, high

    def clean(self, v):
        """The value as the event gets it; ValueError when it is not one of this setting's."""
        if self.kind == "flag":
            return v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes", "on")
        if self.kind == "choice":
            for o, _label in self.options:
                if str(o) == str(v): return o
            raise ValueError("%s: %r is not a choice" % (self.label, v))
        if self.kind == "number":
            try: f = float(v)
            except (TypeError, ValueError): raise ValueError("%s has to be a number" % self.label)
            if not math.isfinite(f) or (self.low is not None and f < self.low) or (self.high is not None and f > self.high):
                raise ValueError("%s has to be from %s to %s" % (self.label, self.low, self.high))
            return int(round(f)) if isinstance(self.default, int) else f
        return str(v)[:200]

    def show(self, value):
        return {"kind": self.kind, "label": self.label, "help": self.help, "value": value, "default": self.default,
                "options": [{"value": v, "label": l} for v, l in self.options], "low": self.low, "high": self.high}


def choice(label, options, default, help=""): return Setting("choice", label, default, help, options=options)
def number(label, default, low, high, help=""): return Setting("number", label, default, help, low=low, high=high)
def flag(label, default=False, help=""): return Setting("flag", label, bool(default), help)
def text(label, default="", help=""): return Setting("text", label, default, help)


# ---------- the event ----------
class Event:
    """Base of the events in custom_events/*.py.  The fields of FIELDS may be set too: they work as in the built-in events."""
    name = ""
    description = ""
    author = ""
    version = ""
    start_msg = stop_msg = ""                          # heralded when it is switched on / off; {braces} = the strong colour
    exp_mult = drop_mult = dil_mult = 1.0
    npcs = mobs = drops = ()
    drop_chance = 0.0
    settings = {}                                      # name -> choice(..) / number(..) / flag(..) / text(..)
    actions = {}                                       # name -> label of a button in the panel, shown while the event is on
    every = 1.0                                        # seconds between two on_tick

    def __init__(self, world, key):
        self.world, self.key = world, key
        self.cfg = {k: s.default for k, s in self.settings.items()}
        self.spawned = {}                              # oid -> monster, everything of spawn() that is still there
        self.routes = {}                               # oid -> [points, speed] of march()
        self.over = False
        self.clock = (None, 0.0)                       # countdown(): map, time.monotonic() of its end
        self.watching = {}                             # character id -> (session, end) of those who see it
        self.setup()

    # hooks, all optional
    def setup(self): pass                              # once, when the file is loaded
    def on_start(self): pass
    def on_stop(self): pass                            # what spawn() made is taken away afterwards
    def on_tick(self, now): pass                       # now = time.monotonic()
    def on_monster_killed(self, mp, m, killer): pass   # any monster on the server; killer is a player's session
    def on_player_enter(self, p): pass                 # somebody logged in
    def on_map_enter(self, p): pass                    # .. or came to another map (p.ch["map"]); after a login too
    def on_map_load(self, mp): pass
    def on_action(self, name): return ""               # a button of `actions`; the text is shown to the admin
    def on_settings(self): pass                        # settings were changed while the event is on
    def status(self): return ""                        # a line for the panel
    def foes(self, map_id): return []                  # monsters of this event everybody on that map should fight: player bots join in
    def on_npc_click(self, p, npc): return False       # somebody talks to an NPC with a job of dungeon scripts (31, 39); True = it is this event's
    def on_npc_answer(self, p, npc, answer): pass      # an answer of the menu that talk() showed

    # what an event can do
    def herald(self, text): self.world.herald(text)

    def tell(self, map_id, text):
        """A line in the chat of everybody on that map."""
        for p in self.players(map_id): p.sys_msg(text)

    def notice(self, text_map, code, maps=None):
        """A message of the client's own texts (category DUNGEON, `text_map` = its number), banner and sound included, for everybody
        on these maps (None = everywhere)."""
        for p in self.players():
            if maps is None or p.ch["map"] in maps: self.notice_to(p, text_map, code)

    @staticmethod
    def notice_to(p, text_map, code): p.send(0x5260001, struct.pack("<HH", text_map, code) + bytes(12))

    def talk(self, p, npc, text_map, code):
        """An NPC's window with a text of that category; its answers (share/dungeon/dungeon_<map>_*.csv) come to on_npc_answer."""
        p.event_talk = (self.key, npc, text_map, code)
        p.send(0x5260002, struct.pack("<IHH", npc["oid"], text_map, code) + bytes(8))

    def players(self, map_id=None):
        if map_id is not None: return [p for p in self.world.players_on(map_id) if p.ch and p.in_world]
        return [p for p in self.world.players.values() if p.ch and p.in_world]

    def countdown(self, map_id, seconds):
        """The client's own "Time Limit" window for everybody on that map, who comes later included; 0 seconds takes it away."""
        self.clock = (map_id, time.monotonic() + seconds) if seconds > 0 else (None, 0.0)
        self._clock(time.monotonic())

    def finish(self):
        """The event is done: it is switched off after this hook."""
        self.over = True

    def spawn(self, map_id, idx, x, y, respawn=None, variant=None, **stats):
        """A monster of this event (monster.csv index).  respawn = seconds, None = it stays dead.  stats replace those of the table:
        hp, atk_min, atk_max, aggressive, sight, pursuit, explore, run, walk, exp, aura .. ; attack=1.5 multiplies all its blows."""
        from .world import Monster
        base = data().monsters.get(idx)
        if not base: raise ValueError("no monster %r in monster.csv" % (idx,))
        m = Monster(self.world.new_oid(), idx, map_id, x, y, respawn or 10 ** 9, variant)
        if stats:
            force, st = stats.pop("attack", 1.0), dict(m.st)
            st.update(stats)
            if force != 1.0:
                st["atk_min"], st["atk_max"] = int(st["atk_min"] * force), int(st["atk_max"] * force)
                st["kinds"] = [dict(k, min=int(k["min"] * force), max=int(k["max"] * force)) for k in st.get("kinds") or ()]
            m.st, m.hp = st, st["hp"]
        self.world.map(map_id).monsters[m.oid] = m
        if respawn is None: self.spawned[m.oid] = m
        return m

    def remove(self, monsters):
        """Takes monsters of this event off the map, dead or alive."""
        gone = {}
        for m in list(monsters):
            self.spawned.pop(m.oid, None)
            mp = self.world.maps.get(m.map)
            if mp and mp.monsters.pop(m.oid, None): gone.setdefault(m.map, []).append(m.oid)
        for map_id, oids in gone.items(): self.world.despawn(map_id, oids)

    def drop(self, map_id, x, y, idx, count=None, spread=1.0, owner=None):
        """An item on the ground (rolled like a monster's: options, sockets).  False when there is no such item."""
        from . import gearrolls as GR
        t = I.table().get(idx)
        if not t: return False
        a, d = random.uniform(0, 2 * math.pi), random.uniform(0, spread)
        self.world.drop_item(map_id, x + d * math.cos(a), y + d * math.sin(a), GR.roll(idx, (count or 1) if t["stack"] else None), owner=owner)
        return True

    def drop_dil(self, map_id, x, y, amount, spread=1.0, owner=None):
        a, d = random.uniform(0, 2 * math.pi), random.uniform(0, spread)
        self.world.drop_money(map_id, x + d * math.cos(a), y + d * math.sin(a), amount, owner=owner)

    def spot(self, map_id, x, y, near=0.0, far=8.0, tries=40):
        """A place to stand on, near..far tiles from (x, y) and in plain sight of it; (x, y) itself when there is none."""
        g = WK.grid(map_id)
        for _ in range(tries):
            a, d = random.uniform(0, 2 * math.pi), math.sqrt(random.uniform(near * near, far * far))
            px, py = x + d * math.cos(a), y + d * math.sin(a)
            if not g.known or g.walkable(px, py) and g.line_clear(x, y, px, py): return px, py
        return x, y

    def march(self, m, points, speed=None, spread=0.0):
        """Sends a monster of this event along these points.  On the way it goes for whoever comes into its sight; when that is over it
        walks on from where it stands.  spread = how far off the points it may walk, so that a troop does not walk in one line."""
        g, a, d = WK.grid(m.map), random.uniform(0, 2 * math.pi), random.uniform(0, spread)
        way, last = [], None
        for x, y in points:
            p = (x + d * math.cos(a), y + d * math.sin(a))
            if g.known and not (g.walkable(*p) and (last is None or g.line_clear(*last, *p))): p = (x, y)
            way.append(p); last = p
        self.routes[m.oid] = [way, speed or m.st["run"]]

    def random_gear(self, low=1, high=100, plus=(0, 6)):
        """The number of a weapon or a piece of armour for a level from low to high, upgraded plus[0]..plus[1] times."""
        key = tuple(plus)
        if key not in _gear:
            from . import ah_seeder as AHS
            pools, T = AHS._pools(), I.table()
            _gear[key] = [[i for band in pools[k].values() for i in band if key[0] <= T.get(i)["ulv"] <= key[1]] for k in ("weapons", "armors")]
        T = I.table()
        for pool in random.sample(_gear[key], 2) + [sum(_gear[key], [])]:
            fit = [i for i in random.sample(pool, min(len(pool), 1500)) if low <= T.get(i)["reqlv"] <= high]
            if fit: return random.choice(fit)
        return None

    # ---------- run by the manager ----------
    def _clock(self, now):
        """0x5300014 {u32 1, u32 ms}: the window of Dead Front, which counts down by itself on any map; 0 ms closes it."""
        from .net import now_ms
        map_id, end = self.clock
        here = {p.ch["id"]: p for p in self.players(map_id) if not getattr(p, "is_bot", False)} if map_id is not None and end > now else {}
        for cid, (p, _e) in list(self.watching.items()):
            if here.get(cid) is p: continue
            del self.watching[cid]
            if p.ch and p.in_world: p.send(0x5300014, struct.pack("<II8x", 1, 0), field8=now_ms())
        for cid, p in here.items():
            if self.watching.get(cid, (None, 0))[1] != end:
                self.watching[cid] = (p, end)
                p.send(0x5300014, struct.pack("<II8x", 1, int((end - now) * 1000)), field8=now_ms())

    def _march(self, now):
        """The next leg for everybody on a march who stands about."""
        from .world import ST_MOVE, dir_byte
        looked = 0
        for oid, (way, speed) in list(self.routes.items()):
            m = self.spawned.get(oid)
            if m is None or m.dead: del self.routes[oid]; continue
            if m.target or m.returning: continue
            m.sx, m.sy = m.x, m.y                      # it comes back to here after a chase, not to where it set out
            if m.dest: continue
            if math.dist((m.x, m.y), way[-1]) < 2.0: del self.routes[oid]; continue
            g = WK.grid(m.map)
            near = min(range(len(way)), key=lambda i: math.dist((m.x, m.y), way[i]))
            legs = next((way[i:] for i in range(min(near + 2, len(way) - 1), near - 1, -1)
                         if math.dist((m.x, m.y), way[i]) > 0.6 and (not g.known or g.line_clear(m.x, m.y, *way[i]))), None)
            if legs is None:
                if looked >= 3: continue
                looked += 1
                k = min(near + 1, len(way) - 1)
                back = g.path(m.x, m.y, *way[k], WK.HOME_BUDGET)
                if not back: del self.routes[oid]; continue
                legs = list(back) + way[k + 1:]
            m.way, m.dest, m.dest_speed = WK.Way(way[-1], legs[1:], 0), legs[0], speed
            m.dir, m.moving, m.ahead, m.next_wander = dir_byte(legs[0][0] - m.x, legs[0][1] - m.y), True, 0.0, now + 5
            m.last_move_sent = now
            self.world.monster_move(self.world.map(m.map), m, m.x, m.y, ST_MOVE, speed=speed, run=1, ahead=0)

    def _sweep(self):
        """Forgets the dead whose bodies are gone."""
        for m in [m for m in self.spawned.values() if m.dead and not m.corpse_at]:
            self.spawned.pop(m.oid, None)
            mp = self.world.maps.get(m.map)
            if mp: mp.monsters.pop(m.oid, None)


class Files:
    """The files of custom_events/ and the events made from them, for events.EventManager."""

    def __init__(self, manager, folder=None):
        self.manager, self.world, self.folder = manager, manager.world, folder or FOLDER
        self.events = {}                               # key -> catalogue entry (events.EVENT_CATALOG), "object" = the Event or None
        self.seen = {}                                 # path -> its (time, size) when it was read
        self.errors = {}                               # file name -> what is wrong with it
        self.fails = {}                                # key -> errors in a row
        self.next = {}                                 # key -> time of the next on_tick
        self.scan()

    # ---------- loading ----------
    def scan(self):
        """Takes over new, changed and removed files.  The event of a changed or removed file has to be off."""
        try: names = sorted(os.listdir(self.folder))
        except OSError: names = []
        here = {}
        for n in names:
            stem, ext = os.path.splitext(n)
            if ext.lower() in (".py", ".json") and stem.replace("_", "").isalnum() and not n.startswith("_"): here[n] = os.path.join(self.folder, n)
        for n in [n for n in self.seen if n not in here]:
            key = os.path.splitext(n)[0].lower()
            if key in self.manager.active: continue
            del self.seen[n]; self.errors.pop(n, None)
            if self.events.get(key, {}).get("file") == n: del self.events[key]; log.info("custom event %s removed", n)
        for n, path in here.items():
            try: st = os.stat(path)
            except OSError: continue
            sign, key = (st.st_mtime_ns, st.st_size), os.path.splitext(n)[0].lower()
            if self.seen.get(n) == sign or key in self.manager.active: continue
            self.seen[n] = sign; self.errors.pop(n, None)
            try:
                if key in self.manager.builtin or self.events.get(key, {}).get("file", n) != n: raise ValueError("there is an event %r already" % key)
                self.events[key] = dict(self._json(path) if n.lower().endswith(".json") else self._python(path, key), kind="custom", file=n)
                self.fails[key] = 0
                log.info("custom event %s loaded: %s", n, self.events[key]["name"])
            except Exception as e:
                if self.events.get(key, {}).get("file") == n: del self.events[key]
                self.errors[n] = "%s: %s" % (type(e).__name__, e)
                log.exception("custom event %s", n)

    def _json(self, path):
        with open(path, encoding="utf-8-sig") as f: d = json.load(f)
        if not isinstance(d, dict): raise ValueError("the file has to be one {object}")
        odd = sorted(k for k in d if k not in FIELDS and not k.startswith("_"))
        if odd: raise ValueError("unknown fields: " + ", ".join(odd))
        return self._checked({k: d.get(k, v) for k, v in FIELDS.items()}, None)

    def _python(self, path, key):
        name = "dkserver_custom_event_" + key
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        found = [c for c in vars(mod).values() if inspect.isclass(c) and issubclass(c, Event) and c is not Event and c.__module__ == name]
        if len(found) != 1: raise ValueError("the file has to define one class derived from Event (it has %d)" % len(found))
        ev = found[0](self.world, key)
        for k, v in (self.world.db.get_state("event_settings", {}) or {}).get(key, {}).items():
            try: ev.cfg[k] = ev.settings[k].clean(v)
            except (KeyError, ValueError): pass        # a setting the file no longer has
        return self._checked({k: getattr(ev, k) for k in FIELDS}, ev)

    @staticmethod
    def _checked(d, ev):
        if not str(d["name"]).strip(): raise ValueError("the event has no name")
        for k in ("exp_mult", "drop_mult", "dil_mult"):
            d[k] = float(d[k])
            if not 0 <= d[k] <= 100: raise ValueError("%s has to be from 0 to 100" % k)
        d["drop_chance"] = float(d["drop_chance"])
        for k, n in (("npcs", 5), ("mobs", 3)):
            d[k] = [tuple(r) for r in d[k]]
            if any(len(r) != n for r in d[k]): raise ValueError("%s: every row has %d numbers" % (k, n))
        d["drops"] = [int(i) for i in d["drops"]]
        gone = [i for i in d["drops"] if not I.table().get(i)] + [r[1] for r in d["mobs"] if r[1] not in data().monsters]
        if gone: raise ValueError("no such item or monster: %s" % ", ".join(map(str, gone)))
        d["object"] = ev
        return d

    # ---------- running ----------
    def call(self, key, hook, *args):
        """One hook of an event; an error in it stays in it."""
        ev = self.events.get(key, {}).get("object")
        if ev is None: return None
        try:
            out = getattr(ev, hook)(*args)
            self.fails[key] = 0
            return out
        except Exception as e:
            self.fails[key] = self.fails.get(key, 0) + 1
            self.errors[self.events[key]["file"]] = "%s in %s: %s" % (type(e).__name__, hook, e)
            log.exception("custom event %s, %s", key, hook)
            if self.fails[key] >= MAX_FAILS and hook != "on_stop": ev.over = True
            return None

    def start(self, key):
        ev = self.events.get(key, {}).get("object")
        if ev is None: return
        ev.over, self.fails[key], self.next[key] = False, 0, 0.0
        self.errors.pop(self.events[key]["file"], None)
        self.call(key, "on_start")

    def stop(self, key):
        ev = self.events.get(key, {}).get("object")
        if ev is None: return
        self.call(key, "on_stop")
        ev.countdown(None, 0)
        ev.remove(ev.spawned.values())
        ev.spawned.clear(); ev.routes.clear()

    def running(self): return [k for k in self.events if k in self.manager.active and self.events[k]["object"]]

    def tell_all(self, hook, *args):
        for k in self.running(): self.call(k, hook, *args)

    # ---------- NPCs that talk for an event (dungeons.py) ----------
    def npc_click(self, p, npc):
        p.event_talk = None
        return any(self.call(k, "on_npc_click", p, npc) for k in self.running())

    def npc_answer(self, p, text_map, answer):
        """True when the window that was answered belongs to an event."""
        from . import instances as IN
        said, p.event_talk = getattr(p, "event_talk", None), None
        if not said: return False
        key, npc, where, code = said
        if key in self.manager.active and where == text_map and answer in IN.menus(where).get(code, ()): self.call(key, "on_npc_answer", p, npc, answer)
        return True

    def tick(self, now):
        for k in self.running():
            ev = self.events[k]["object"]
            if ev.routes: self.call(k, "_march", now)
            if now >= self.next.get(k, 0):
                self.next[k] = now + max(0.0, ev.every - 0.05)
                ev._sweep()
                ev._clock(now)
                self.call(k, "on_tick", now)
            if ev.over:
                log.info("custom event %s is over", k)
                self.manager.disable(k)

    # ---------- the panel ----------
    def show(self, key):
        """What the panel gets on top of the fields every event has."""
        d = self.events[key]; ev = d["object"]
        out = {"file": d["file"], "error": self.errors.get(d["file"], ""), "settings": {}, "actions": {}, "status": "", "author": "", "version": ""}
        if ev is not None:
            out.update(author=ev.author, version=ev.version, actions=dict(ev.actions), settings={k: s.show(ev.cfg[k]) for k, s in ev.settings.items()})
            if key in self.manager.active: out["status"] = self.call(key, "status") or ""
        return out

    def configure(self, key, values):
        ev = self.events.get(key, {}).get("object")
        if ev is None or not isinstance(values, dict): return False, "This event has no settings."
        try: new = {k: ev.settings[k].clean(v) for k, v in values.items()}
        except KeyError as e: return False, "Unknown setting %s" % e
        except ValueError as e: return False, str(e)
        ev.cfg.update(new)
        kept = self.world.db.get_state("event_settings", {}) or {}
        kept[key] = dict(ev.cfg)
        self.world.db.set_state("event_settings", kept)
        if key in self.manager.active: self.call(key, "on_settings")
        return True, "Settings of %s saved." % self.events[key]["name"]

    def act(self, key, name):
        ev = self.events.get(key, {}).get("object")
        if ev is None or name not in ev.actions: return False, "Unknown action."
        if key not in self.manager.active: return False, "The event is off."
        before = self.fails.get(key, 0)
        said = self.call(key, "on_action", name)
        if self.fails.get(key, 0) > before: return False, self.errors.get(self.events[key]["file"], "The action failed.")
        return True, said or "%s: %s" % (self.events[key]["name"], ev.actions[name])
