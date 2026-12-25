"""The instant dungeons, run by their original scripts (scripts/m*.py, converted from the original server's ScriptProcess.dll).

Dungeon   one open dungeon of a group: its floors (the Tower of Spell has five maps), who has paid, where it lets people out
Floor     one map of it: every command a script may give is a method here.  What they do was read in DekaronServer.exe
          (re/a9/names.py lists the script slot of each, re/a9/dsc.py shows the original)
Brick     doors, walls and statues: objects a script opens, closes and breaks; some can be beaten down by players

Every dungeon has its own copy of its maps, numbers from FIRST on that only the server knows (square.client_map).

Chosen here, because this server has no parties or expeditions: whoever asks at the entrance joins the dungeon that is open there if its
script still lets people in (solo dungeons never), otherwise a new one opens; the 12 people of an expedition dungeon are not demanded.
A dungeon without people stays open for EMPTY seconds, so one can walk back in after a death or a lost connection."""
import csv, glob, importlib, json, logging, os, random, struct, time

from . import items as I, gearrolls as GR, skilleffects as SE, conditions as CO, variants as VR
from .gamedata import data, SHARE
from .net import now_ms

log = logging.getLogger("dungeons")
FIRST, LAST, EMPTY = 3000, 3800, 300.0
ROLL = object()                                                                 # put_monster: the variant is drawn by lot
HERE = os.path.dirname(os.path.abspath(__file__))
ST_DEAD, ST_OPEN, ST_CLOSE = 8, 0x18, 0x19
FAILED, DONE = 1, 2                                                         # marks in front of a goal: red cross, tick
TIMERS, COUNTS = 8, 16                                                      # what the client's dungeon window has
_cache = {}


def once(f):
    def g(*a):
        k = (f.__name__,) + a
        if k not in _cache: _cache[k] = f(*a)
        return _cache[k]
    return g


def rows(path):
    with open(path, newline="", encoding="latin-1") as f: return [[x.strip() for x in r] for r in csv.reader(f)]


def num(s, d=0):
    try: return int(float(s))
    except ValueError: return d


@once
def scripted():
    """Maps that have a script"""
    return {int(os.path.basename(p)[1:4]) for p in glob.glob(os.path.join(HERE, "scripts", "m[0-9]*.py"))}


@once
def catalog():
    """{first map: dict(name, kind SOLO / PARTY / TROOP, maps, out = where it lets people out, walk = a death leads out too, low, high)}"""
    out = {}; ml = {}
    with open(os.path.join(SHARE, "maplist.csv"), newline="", encoding="latin-1") as f:
        for r in csv.DictReader(f): ml[num(r["Index"], -1)] = r
    def lim(m):
        top = num(ml[m].get("LIMITLEVELMAX") or 0); return num(ml[m].get("LIMITLEVELMIN") or 1), top if 0 < top < 170 else 999       # 170 = nobody was higher in 2007
    p = os.path.join(SHARE, "dungeonlist.csv")
    for r in rows(p)[1:] if os.path.exists(p) else ():
        if len(r) < 11 or not r[1].isdigit(): continue
        m = int(r[1]); maps = [int(x) for x in r[10:10 + num(r[9], 1)]]
        if m in scripted() and m in ml: out[m] = dict(name=ml[m]["Name"], kind=r[2], maps=maps, out=(num(r[5]), num(r[6]), num(r[7])), walk=r[8] == "1", low=lim(m)[0], high=lim(m)[1])
    floors = {x for d in out.values() for x in d["maps"]}
    for m in scripted() - floors:                                           # the dungeons of 2007 that the newer list leaves out
        if m not in ml: continue
        r = ml[m]; out[m] = dict(name=r["Name"], kind="SOLO" if num(r.get("SOLODUNGEON", 0)) else "PARTY", maps=[m], out=(num(r["KickTo_Map"]), num(r["KickTo_X"]), num(r["KickTo_Y"])), walk=False, low=lim(m)[0], high=lim(m)[1])
    return out


@once
def folder(m): return next((d for d in glob.glob(os.path.join(SHARE, "map", "%02d_*" % m)) if os.path.isdir(d)), "")


@once
def groups(m):
    """{call number: [(monster, x, y, spread, count)]} of callmonster_<map>.csv"""
    out = {}
    for p in glob.glob(os.path.join(folder(m), "callmonster*.csv")) if folder(m) else ():
        for r in rows(p):
            if len(r) > 5 and r[0].isdigit() and r[1].isdigit(): out.setdefault(int(r[0]), []).append(tuple(num(x) for x in r[1:6]))
    return out


@once
def placed_bricks(m):
    """{uid: (brick, direction, x, y, there from the start)}"""
    out = {}
    for p in glob.glob(os.path.join(folder(m), "[Bb][Rr][Ii][Cc][Kk]*.csv")) if folder(m) else ():
        for r in rows(p):
            if len(r) > 6 and r[0].isdigit() and r[1].isdigit(): out[int(r[0])] = (int(r[1]), num(r[4]), float(r[5] or 0), float(r[6] or 0), len(r) < 8 or r[7] != "0")
    return out


@once
def brick_table():
    r = rows(os.path.join(SHARE, "creature", "brick.csv")); t = {x[0]: x for x in r if x}; out = {}
    for k, i in enumerate(r[0]):
        if not i.isdigit(): continue
        g = lambda n, d=0: num(t[n][k], d) if n in t and k < len(t[n]) else d
        out[int(i)] = dict(name=t["Name"][k], level=g("Level"), hp=max(1, g("DefaultHP", 0) or g("MaxHP", 1)), most=max(1, g("MaxHP", 1)), def_min=g("Defence_Min"), def_max=g("Defence_Max"), width=g("WidthSize") / 4.0, size=(g("WidthSize"), g("HeightSize")), resist=g("PhysicalResist"), exp=0, drops=[], kinds=[])
    return out


@once
def menus(m):
    """{message: its answers} of share/dungeon/dungeon_<map>_*.csv"""
    base = os.path.join(SHARE, "dungeon"); f = next((r[1] for r in rows(os.path.join(base, "dungeonfilelist.csv")) if len(r) > 1 and r[0] == str(m)), ""); p = os.path.join(base, f)
    return {int(r[0]): {int(x) for x in r[2:] if x.isdigit()} for r in rows(p) if r and r[0].isdigit()} if f and os.path.exists(p) else {}


@once
def a11_ids(kind):
    p = os.path.join(HERE, "..", "data", "a11_idmap.json")
    return {int(a): int(b) for a, b in json.load(open(p))[kind].items()} if os.path.exists(p) else {}


STANDINS = {3990: 7562}                                # monsters of the original scripts that are something else here: 3990 (Savnock) is the Shadow Akris


def item(i): return a11_ids("items").get(i, i)
def quest(q): return a11_ids("quests").get(q, q)


class Brick:
    """Looks like a monster to the fight code, but stands still."""
    APPEAR = 0x5270000
    brick = True
    guard = False

    def __init__(self, oid, uid, idx, floor, d, x, y):
        self.oid, self.uid, self.idx, self.map, self.real = oid, uid, idx, floor.id, floor.real; self.st = brick_table()[idx]
        self.x = self.sx = x; self.y = self.sy = y; self.dir = int(d / 360 * 256) & 0xFF; self.hp = self.st["hp"]; self.state = ST_CLOSE; self.dead = False
        self.team = self.variant_id = self.corpse_at = self.respawn_at = self.next_atk = self.last_hit = self.last_move_sent = 0; self.variant = self.target = self.dest = self.last_mi = self.move_dir = self.dot_owner = None
        self.respawn_s = 1e9; self.exp_mult = self.scale = 1.0; self.moving = self.returning = False; self.statuses = {}; self.variant_drops = []; self.next_wander = 1e18; self.dest_speed = 0.0

    def info(self, ahead=0):
        from .world import moveinfo
        return moveinfo(self.x, self.y, self.state, self.dir, ahead=ahead, style=0)

    def appear(self):
        b = bytearray(0x54); struct.pack_into("<IIH", b, 0, 0, self.oid, self.idx); b[0xa:0xa + 25] = self.info(); struct.pack_into("<H", b, 0x4c, self.real); return bytes(b)

    @property
    def mode(self):
        """1 = the client lets people attack it: what is closed and can be broken."""
        return int(self.shut() and self.st["resist"] < 100)

    def sync(self):
        """0x5270002, has to follow the appearance: can be hit now, HP, MP, 16 statuses.  Without it the client never lets anybody attack the thing."""
        return struct.pack("<IBxxxif", self.oid, self.mode, self.hp, 0.0) + bytes(64)

    def shut(self): return self.state == ST_CLOSE
    def resume_move(self): return None


def effect(f):
    """Commands that change something: while can_enter is asked they wait until it has said yes."""
    def g(self, *a):
        if self.asking is not None: self.asking.append((f, a)); return 1
        return f(self, *a)
    g.__name__ = f.__name__; return g


# The entrance NPC of a dungeon whose later stages no longer answer him (Cave of Abyss: Gibeon starts the test in stage 1 only).
# Who dies there gets up at the entrance (DungeonManager.revive_point) and was locked out behind the doors the script had opened
# for the party.  Once the script has moved the party past the entrance, talking to him offers the way back to the party's last
# place (the last script move: Floor.checkpoint) or the way out.  Texts: stringtable_dungeon_01.txt <cate> map, menus:
# share/dungeon/Dungeon_<map>_*.csv (tools/dungeon_guides.py adds both).
GUIDES = {27: 2601, 28: 2601, 29: 2501}
# Numbers no dungeon file uses: 32000..32002 are the third test's door in the Rookie Maze, which then led back to the last checkpoint.
GUIDE_MSG, GUIDE_BACK, GUIDE_OUT = 64900, 64901, 64902


# Crespo Abyss wants both Shield Protectors dead within 5 seconds, 190 tiles apart: meant for two groups.  Who is there alone gets the time to walk over.
ABYSS, ALONE = (76, 85, 86, 87), {(3, 5): 120}


class Floor:
    def __init__(self, dungeon, real, vid):
        self.dungeon, self.real, self.id = dungeon, real, vid; self.world = dungeon.world; self.vars, self.hud = {}, [0] * COUNTS; self.times, self.missions = {}, {}; self.bricks = {}
        self.pc = self.npc = self.mob = self.asking = None; self.forced = self.started = self.closing = False; self.where = None; self.seen = {}; self.asked = {}
        self.checkpoint = None                                              # (x, y) of the script's last move: where the party is
        data().maps[vid] = dict(data().maps[real], real=real); self.map = self.world.map(vid)
        for uid, b in placed_bricks(real).items():
            if b[4]: self.brick_create(uid)
        self.script = importlib.import_module(".scripts.m%03d" % real, __package__).Main(self)

    # ---- events
    def fire(self, event, *a, pc=None, npc=None, mob=None):
        was = self.pc, self.npc, self.mob; self.pc, self.npc, self.mob = pc, npc, mob
        try: return getattr(self.script, event)(*a)
        except Exception: log.exception("map %d: %s%s", self.real, event, a)
        finally: self.pc, self.npc, self.mob = was

    def players(self): return self.world.players_on(self.id)

    def tick(self, now):
        for p in self.players():
            if now >= p.hold_until: self.flush(p)
            c = p.ch["id"]; new = (p.ch["level"], set(p.statuses), p.dead); old = self.seen.get(c, new); self.seen[c] = new
            if new[2] and not old[2]: self.fire("on_kill_pc_by", 0, pc=p)
            for lv in range(old[0] + 1, new[0] + 1): self.fire("on_level_up", lv, pc=p)
            for s in old[1] - new[1]: self.fire("on_delete_status", s, pc=p)
        for t in sorted((t for t, v in self.times.items() if v[0] <= now), key=lambda t: self.times[t][0]):
            if self.times.get(t, (now + 1,))[0] <= now and not self.closing: del self.times[t]; self.fire("on_timer", t)
        for m in [m for m in self.map.monsters.values() if m.dead and not m.corpse_at and m.respawn_s > 1e5]: self.drop_out(m)

    # ---- packets: a client that is still loading the map gets them afterwards
    def tell(self, p, op, b):
        if time.monotonic() < p.hold_until: p.__dict__.setdefault("dgn_wait", []).append((self.id, op, b))
        else: self.flush(p); p.send(op, b)

    def flush(self, p):
        wait = p.__dict__.pop("dgn_wait", None)
        for f, op, b in wait or (): f == self.id and p.send(op, b)

    def all(self, op, b):
        for p in self.players(): self.tell(p, op, b)

    def timer_entry(self, t):
        v = self.times.get(t); left = int((v[0] - time.monotonic()) * 1000) if v and v[2] else 0
        return struct.pack("<IIIIBBH", now_ms() & 0xFFFFFFFF, max(0, left), 0, 0, 0, int(left > 0), 0)

    def send_hud(self, p):
        m = list(self.missions.items())[:COUNTS]
        self.tell(p, 0x5260000, struct.pack("<I", self.real) + b"".join(self.timer_entry(t) for t in range(TIMERS)) + struct.pack("<16H", *self.hud) + struct.pack("<BB", len(m), 0) + b"".join(struct.pack("<HBB", n, s, 0) for n, s in m))

    # ---- numbers of the script
    def get(self, n): return self.vars.get(n, 0)
    def put(self, n, v): self.vars[n] = min(2000000000, max(0, int(v)))
    def add(self, n, v): self.put(n, self.get(n) + v)
    def sub(self, n, v): self.put(n, self.get(n) - v)
    def count(self, k): return self.hud[k]
    def add_count(self, k, v): self.set_count(k, self.hud[k] + v)
    def sub_count(self, k, v): self.set_count(k, self.hud[k] - v)
    def random(self, n): return random.randrange(n) if n > 0 else 0

    def set_count(self, k, v):
        self.hud[k] = min(10000, max(0, int(v))); self.all(0x5260004, struct.pack("<HBxH", 0, k, self.hud[k]) + bytes(2))

    # ---- time
    def timer(self, t, sec, show=True):
        if t in self.times: return 0
        if self.real in ABYSS and len(self.players()) < 2: sec = ALONE.get((t, sec), sec)
        self.times[t] = (time.monotonic() + sec, sec, show)
        if show: self.show_timer(t)
        return 1

    def hidden_timer(self, t, sec): return self.timer(t, sec, False)
    def extend_timer(self, t, sec): return self.shift(t, sec)
    def shorten_timer(self, t, sec): return self.shift(t, -sec)

    def shift(self, t, sec):
        v = self.times.get(t)
        if not v: return 0
        self.times[t] = (max(time.monotonic(), v[0] + sec), v[1], v[2])
        if v[2]: self.show_timer(t)
        return 1

    def stop_timer(self, t):
        v = self.times.pop(t, None)
        if v and v[2] and t < TIMERS: self.show_timer(t)

    def show_timer(self, t):
        if t < TIMERS: self.all(0x5260007, bytes(4) + self.timer_entry(t) + struct.pack("<B3x", t))

    # ---- words
    def notice(self, code): self.all(0x5260001, struct.pack("<HH", self.real, code) + bytes(12))
    notice_party = notice

    @effect
    def notice_to(self, code):
        if self.pc: self.dungeon.say(self, self.pc, code)

    @effect
    def dialog(self, code):
        if not self.pc: return
        self.asked[self.pc.ch["id"]] = (self.npc, code); self.tell(self.pc, 0x5260002, struct.pack("<IHH", self.npc["oid"] if self.npc else 0, self.real, code) + bytes(8))

    dialog_to = dialog

    # ---- ways
    @effect
    def enter(self, m, x, y):
        p = self.pc; f = self.dungeon.floor(m)
        if not p or not f: log.warning("no way to map %s", m); return 0
        f.where = (x, y); f.bring(p, x, y)
        if f.started: f is not self and f.fire("on_map_move", pc=p)
        elif f.real == self.dungeon.maps[0]: f.started = True; f.fire("on_create", pc=p)
        else: f.started = True; f.fire("on_map_move", pc=p)
        return 1

    def bring(self, p, x, y):
        if "dks_back" not in p.ch or p.ch["map"] < FIRST: p.ch["dks_back"] = list(self.dungeon.out)
        self.dungeon.people.add(p.ch["id"]); self.seen.pop(p.ch["id"], None); p.warp(self.id, x, y)

    @effect
    def move(self, x, y):
        if self.pc: self.checkpoint = (x, y); self.bring(self.pc, x, y)

    def move_party(self, x, y):
        self.checkpoint = (x, y)
        for p in self.players(): self.bring(p, x, y)

    # ---- the entrance guide (GUIDES)
    def guide_click(self, p, npc):
        """True when the click was the guide's: his choices instead of the script."""
        if GUIDES.get(self.real) != npc.get("idx") or not self.checkpoint or self.closing: return False
        was = self.pc, self.npc; self.pc, self.npc = p, npc
        try: self.dialog(GUIDE_MSG)
        finally: self.pc, self.npc = was
        return True

    def guide_answer(self, p, answer):
        if answer == GUIDE_BACK and self.checkpoint: self.bring(p, *self.checkpoint)
        elif answer == GUIDE_OUT: self.dungeon.let_out(p)

    move_troop = move_party

    def expel(self):
        if self.pc: self.dungeon.let_out(self.pc)

    def expel_all(self): return 0                                           # does nothing in the original either
    def close(self): self.closing = True
    def admitted(self): return int(bool(self.pc) and self.pc.ch["id"] in self.dungeon.paid)

    @effect
    def admit(self): self.pc and self.dungeon.paid.add(self.pc.ch["id"])

    def lift_penalty(self, *a): return 0

    def dungeon_cc(self):                                                   # Ellonom: everyone falls asleep ..
        for p in self.players(): p.ch["hp"] = max(1, p.ch["hp"] // 10); p.send_points()

    def dungeon_c8(self, x, y):                                             # .. and wakes up elsewhere
        for p in self.players():
            if p.dead: p.dead = False; p.send_revive(11)
            p.ch["hp"], p.ch["mp"] = p.max_hp(), p.max_mp(); self.bring(p, x, y)

    # ---- monsters
    def put_monster(self, idx, x, y, variant=ROLL):
        from .world import Monster
        idx = STANDINS.get(idx, idx)
        if idx not in data().monsters: log.warning("map %d: no monster %d", self.real, idx); return None
        m = Monster(self.world.new_oid(), idx, self.id, float(min(511, max(0, x))), float(min(511, max(0, y))), 1e9, VR.roll(idx) if variant is ROLL else variant); self.map.monsters[m.oid] = m; return m

    def spawn(self, idx, x, y): return int(bool(self.put_monster(idx, x + 0.5, y + 0.5)))

    def spawn_area(self, idx, x, y, size, n):
        for _ in range(n): self.put_monster(idx, x - size // 2 + self.random(size) + random.random(), y - size // 2 + self.random(size) + random.random())

    def spot(self):
        a = self.mob or self.npc or self.pc
        return None if a is None else (a["x"], a["y"]) if isinstance(a, dict) else (a.x, a.y) if hasattr(a, "x") else a.pos

    def spawn_around(self, idx, n, r):
        s = self.spot()
        if s: self.spawn_area(idx, int(s[0]), int(s[1]), 2 * r + 1, n)

    def spawn_at_actor(self, idx):
        s = self.spot()
        if s: self.put_monster(idx, *s)

    def spawn_group(self, g):
        for idx, x, y, size, n in groups(self.real).get(g, ()): self.spawn_area(idx, x, y, size, max(1, n))
        if g not in groups(self.real): log.warning("map %d: no group %d", self.real, g)

    def alive(self, idx=None): return [m for m in list(self.map.monsters.values()) if not m.dead and not getattr(m, "brick", 0) and idx in (None, m.idx)]
    def monsters_left(self): return len(self.alive())
    def drop_out(self, m): self.map.monsters.pop(m.oid, None); self.world.despawn(self.id, [m.oid])

    def remove(self, idx):
        for m in self.alive(idx): self.drop_out(m)

    def remove_all(self):
        for m in self.alive(): self.drop_out(m)

    def replace(self, a, b):
        for m in self.alive(a): self.drop_out(m); self.put_monster(b, m.x, m.y, m.variant if VR.eligible(b) else None)      # the next shape of a boss: the same variant

    def field_replace(self, real, a, b):
        from .world import Monster
        mp = self.world.map(real)
        for m in [m for m in mp.monsters.values() if m.idx == a]:
            if b in data().monsters: del mp.monsters[m.oid]; self.world.despawn(real, [m.oid]); n = Monster(self.world.new_oid(), b, real, m.sx, m.sy, m.respawn_s, VR.roll(b)); mp.monsters[n.oid] = n

    def monster_status(self, idx, status, sec):
        for m in self.alive(idx): CO.put_monster(self.world, m, status, sec * 1000)

    # ---- doors and walls
    def brick_create(self, uid):
        b = placed_bricks(self.real).get(uid)
        if not b or uid in self.bricks: return 0
        if b[0] not in brick_table(): log.warning("map %d: no brick %d", self.real, b[0]); return 0
        o = Brick(self.world.new_oid(), uid, b[0], self, b[1], b[2], b[3]); self.bricks[uid] = o; self.map.monsters[o.oid] = o; return 1

    def brick_state(self, uid, st):
        o = self.bricks.get(uid)
        if not o or o.dead or o.state == st: return 0
        o.state = st; pkt = struct.pack("<I", o.oid) + o.info(60) + bytes(3)
        for p in self.players():
            if o.oid in p.known: p.send(0x5270004, pkt); o.mode and p.send(0x5270003, struct.pack("<IB", o.oid, 1) + bytes(3))       # closed again: the client forbids attacks on what opened and never allows them again by itself
        return 1

    def brick_open(self, uid): return self.brick_state(uid, ST_OPEN)
    def brick_close(self, uid): return self.brick_state(uid, ST_CLOSE)

    def brick_destroy(self, uid):
        o = self.bricks.get(uid)
        if not self.brick_state(uid, ST_DEAD): return 0
        o.dead = True; o.hp = 0; o.corpse_at = time.monotonic() + 6; o.respawn_at = 1e18; del self.bricks[uid]; return 1

    def brick_broken(self, o, killer): o.state = ST_DEAD; self.bricks.pop(o.uid, None); self.fire("on_destroy_brick", o.uid, pc=killer, mob=o)

    # ---- goals
    def mission(self, n, st):
        self.missions[n] = st; self.all(0x5260005, struct.pack("<HHBx", 0, n, st) + bytes(2))

    def mission_start(self, n):
        if len(self.missions) < COUNTS and n not in self.missions: self.mission(n, 0)

    def mission_done(self, n): n in self.missions and self.mission(n, DONE)
    def mission_fail(self, n): n in self.missions and self.mission(n, FAILED)

    def mission_remove(self, n):
        if self.missions.pop(n, None) is not None: self.all(0x5260006, struct.pack("<HH", self.real, n) + bytes(4))

    # ---- things
    def has_item(self, i): return max(self.pc.bag().count(item(i)), int(self.forced)) if self.pc else 0
    def wears(self, i): return int(bool(self.pc) and any(e[1]["i"] == item(i) for e in self.pc.ch["suit"]))

    def has_room(self, i):
        if not self.pc or not I.table().get(item(i)): return 0
        it = I.new_item(item(i)); b = self.pc.bag(); return int(b.merge_target(it) is not None or b.free_spot(it) is not None)

    def pieces(self, i, n):
        t = I.table().get(item(i))
        if not t: log.warning("map %d: no item %d", self.real, i); return
        while n > 0: it = I.new_item(item(i), n); yield it; n -= max(1, it["c"])

    def give(self, i, n=1):
        for it in self.pieces(i, n):
            if self.pc and not self.pc.give_item(it, quiet_fail=True): self.world.drop_item(self.id, *self.pc.pos, it, owner=self.pc.ch["id"])
        return 1

    give_bound = give

    @effect
    def take(self, i, n=1):
        n = min(n, 0 if self.forced else self.has_item(i))
        return int(n > 0 and bool(self.pc.take_bag_item(item(i), n)))

    @effect
    def take_ticket(self, i): return self.take(i, 1)

    def exchange(self, a, b):
        if not self.has_item(a): return 0
        self.take(a, 1); self.give(b, 1); return 1

    def drop(self, i, n=1):
        s = self.spot()
        if s: self.drop_at(i, *s, n=n)

    def drop_at(self, i, x, y, n=1):
        for it in self.pieces(i, n): self.world.drop_item(self.id, x, y, it)

    def drop_set(self, s, *a):
        idx = I.table().roll_set(s); at = self.spot()
        if idx and at: self.world.drop_item(self.id, *at, GR.roll(idx, None, self.mob.idx if self.mob else 0, self.mob.variant if self.mob else None))
        elif not idx: log.warning("map %d: item set %d is empty", self.real, s)

    def money(self): return 2000000000 if self.forced else self.pc.ch.get("money", 0) if self.pc else 0

    @effect
    def take_money(self, n):
        if self.pc and n > 0 and not self.forced: self.pc.add_money(-n)

    # ---- people
    def char_class(self):
        """The scripts know the first seven classes.  At the altar of the awakening (map 66) the later ones meet the entity of the class they are made after."""
        c = self.pc.ch["cls"] if self.pc else 0
        return {7: 0, 9: 2, 10: 3, 11: 4, 12: 5}.get(c, c) if self.real == 66 else c
    def level(self): return 999 if self.forced else self.pc.ch["level"] if self.pc else 0
    def exp(self, n): self.pc and self.pc.gain_exp(int(n * self.world.effective_exp_rate()))

    def exp_all(self, n):
        for p in self.players(): p.gain_exp(int(n * self.world.effective_exp_rate()))

    exp_party = exp_all

    def exp_by_level(self, low, level, high):
        for p in self.players(): p.gain_exp(int((low if p.ch["level"] < level else high) * self.world.effective_exp_rate()))

    def points_party(self, n):                                              # adventure points
        for p in self.players(): p.ch["adv"] = min(2000000000, p.ch.get("adv", 0) + n)

    def premium_a(self): return 0                                           # price discounts of a paid subscription
    premium_b = info_10 = premium_a
    def info_b0(self): return self.world.siege.may_begin_abyss(self.pc) if self.pc else 0      # the master of a guild?
    def siege_04(self): return int(bool(self.pc) and self.world.siege.passed(self.pc) == 0)      # the Seal Ritual is done (siege.py)

    def info_b4(self, status, n):                                           # so many people under this status
        ps = self.players(); return int(sum(status in p.statuses for p in ps) >= max(1, min(n, len(ps))))

    def players_status(self, status, sec):
        for p in self.players(): p.add_status(status, sec * 1000)

    party_status = players_status

    def party_status_off(self, status):
        for p in self.players(): p.remove_status(status)

    def quest_state(self, q):
        """0 finished, 1 in progress, 2 goal reached, 3 never taken"""
        if not self.pc: return 3
        from . import quests as Q, questdata as QD
        st = Q.qstate(self.pc.ch); q = quest(q) if quest(q) in QD.quests() else quest(q + 1)         # the scripts also name the entry before a quest (its title)
        if str(q) not in st["active"]: return 0 if Q.was_done(st, q) else 3
        d = QD.quests().get(q); return 2 if d and self.pc._objectives_met(d, st["active"][str(q)]) else 1

    def has_quest(self, q): return int(self.quest_state(q) in (1, 2))
    def quest_done(self, q): return int(self.quest_state(q) == 0)
    def had_quest(self, q):
        from . import questdata as QD
        ok = self.forced or self.quest_state(q) != 3; d = QD.quests().get(quest(q))
        if not ok and d: self.dungeon.missing = (d.title, d.level)
        return int(ok)
    def dark_points(self): return 2000000000 if self.forced else self.pc.ch.get("gp", 0) if self.pc else 0                  # Grade Points

    def dark_points_give(self, n):
        from . import grades
        if self.pc: grades.give(self.pc, n)

    def dark_points_give2(self, n):                                           # Purchase Points
        from . import specialshop
        if self.pc: specialshop.earn(self.pc, n, grade=False)

    @effect
    def dark_points_take(self, n):
        from . import grades
        if self.pc and not self.forced: grades.take(self.pc, n)


class Dungeon:
    def __init__(self, manager, m):
        self.manager, self.world, self.first = manager, manager.world, m; c = catalog()[m]
        self.info, self.maps, self.out = c, c["maps"], c["out"]; self.floors, self.paid, self.people, self.missing = {}, set(), set(), None; self.empty = self.busy = self.began = time.monotonic(); self.floor(m)

    def floor(self, real):
        if real not in self.floors and real in self.maps and real in scripted():
            f = self.floors[real] = Floor(self, real, self.manager.new_id()); self.manager.floors[f.id] = f
        return self.floors.get(real)

    def ask(self, p, forced=False):
        """Does the script let this character in?  -> (yes / no, what it wants to do then: pay, let in, or say why not)"""
        f = self.floor(self.first); f.asking = []; f.forced = forced
        try: ok = f.fire("can_enter", pc=p); todo = f.asking
        finally: f.asking = None; f.forced = False
        return bool(ok) and any(g.__name__ == "enter" for g, _ in todo), todo

    def go(self, p, todo, forced=False):
        f = self.floor(self.first); was = f.pc; f.pc = p; f.forced = forced
        try:
            for g, a in todo: g(f, *a)
        finally: f.pc = was; f.forced = False

    def say(self, f, p, code): f.tell(p, 0x5260001, struct.pack("<HH", f.real, code) + bytes(12)) if p.ch["map"] == f.id else p.send(0x5260001, struct.pack("<HH", f.real, code) + bytes(12))
    def players(self): return [p for f in self.floors.values() for p in f.players()]

    def let_out(self, p):
        m, x, y = self.out; p.warp(m, x, y)

    def drop(self):
        for p in self.players(): self.let_out(p)
        for f in self.floors.values(): self.manager.floors.pop(f.id, None); self.world.maps.pop(f.id, None); data().maps.pop(f.id, None)
        self.floors = {}; self.manager.open.discard(self)
