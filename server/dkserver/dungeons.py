"""Entrances of the instant dungeons and everything the world tells them; the dungeons themselves are in instances.py.

  S->C 0x526000c {u16 map, u16 0, u32 token} "enter?"   C->S 0x526000d {u16 map, u16, u32 token} yes, 0x5260010 no
  S->C 0x526000e {u16 map, u8 code}  0 fine, 2 too far, 4 error, 7 party needed, 8 no party, 11 requirements, 13 DIL, 15/16 level, 17 defenders, 18 guild master, 23 riding          0x526000b take the dungeon window away
  S->C 0x5260002 {u32 npc, u16 map, u16 message}        C->S 0x5260003 {u32 npc, u16 map, u16 answer}        0x5260011 free the talk window"""
import logging, struct, time

from . import instances as IN
from .gamedata import data

log = logging.getLogger("dungeons")
DUNGEON_ENTRY_JOBS, DUNGEON_OBJECT_JOBS = (19, 34), (31, 39)                # npc.csv JobType: entrances / everything a script answers for
DUNGEON_NPC_JOBS = DUNGEON_ENTRY_JOBS + DUNGEON_OBJECT_JOBS
STANDS_FOR = {b: a for a, b in IN.STANDINS.items()}
NO_DUNGEON, TOO_LOW, TOO_HIGH, NOT_FIT, RIDING = 4, 15, 16, 11, 23          # result codes; the client has its own order for the texts of <cate> 2004


class DungeonManager:
    def __init__(self, world): self.world, self.floors, self.open, self.clears = world, {}, set(), 0

    def new_id(self):
        m = IN.FIRST
        while m in data().maps: m += 1
        if m >= IN.LAST: raise RuntimeError("no map number left for a dungeon")
        return m

    def floor_of(self, p): return self.floors.get(p.ch["map"]) if p.ch else None

    # ---- the way in
    def request_entry_popup(self, p, m, npc_oid=0):
        p.release_dialog()
        if m not in IN.catalog(): self.refuse(p, m, NO_DUNGEON); return False
        p.send(0x526000c, struct.pack("<HHI", m, 0, npc_oid or m) + bytes(8)); p.dungeon_ask = m; return True

    def refuse(self, p, m, code): p.send(0x526000e, struct.pack("<HBx", m, code)); return False

    def cancel_entry(self, p): p.dungeon_ask = None; p.send(0x5260011, bytes(16))

    def confirm_entry(self, p, m, force=False):
        c = IN.catalog().get(m); ch = p.ch
        if not ch: return False
        if not force and getattr(p, "dungeon_ask", None) != m: return False  # nobody asked this client
        p.dungeon_ask = None
        if not c: return self.refuse(p, m, NO_DUNGEON)
        if p.dead: return self.refuse(p, m, NOT_FIT)
        if getattr(p, "riding", False) and not data().maps[m].get("vehicle"): return self.refuse(p, m, RIDING)
        if not force and not c["low"] <= ch["level"] <= c["high"]: return self.refuse(p, m, TOO_LOW if ch["level"] < c["low"] else TOO_HIGH)
        mine = sorted((d for d in self.open if d.first == m and (ch["id"] in d.people or c["kind"] != "SOLO")), key=lambda d: (ch["id"] not in d.people, d.began))
        for d in mine + [None]:
            fresh = d is None; d = d or IN.Dungeon(self, m); ok, todo = d.ask(p); free = False
            if not ok and force and fresh: ok, todo = d.ask(p, True); free = ok
            if ok: break
            if fresh:
                d.drop(); self.refuse(p, m, NOT_FIT)
                if d.missing: p.sys_msg("You must take the quest [%s] (level %d) first." % d.missing)
                [d.say(d_floor, p, a[0]) for g, a in todo if g.__name__ == "notice_to" for d_floor in [_Nowhere(m)]]; return False
        self.open.add(d); self.refuse(p, m, 0); d.go(p, todo, free)
        log.info("%s enters dungeon %d %s (%s)", ch["name"], m, c["name"], "new" if fresh else "joins"); return True

    # ---- what happens inside
    def on_object_click(self, p, npc, jt, ji):
        f = self.floor_of(p); p.release_dialog()
        if not f and npc and not p.dead: return self.world.events.custom.npc_click(p, npc)
        if f and not p.dead and not f.guide_click(p, npc): f.fire("on_npc_click", npc["idx"], pc=p, npc=npc)

    def on_dialog_menu(self, p, npc_oid, m, answer):
        f = self.floor_of(p); p.send(0x5260011, bytes(16))
        if not f and not p.dead and self.world.events.custom.npc_answer(p, m, answer): return
        npc, said = f.asked.get(p.ch["id"], (None, None)) if f else (None, None)
        if not f or said is None or p.dead: return
        if answer not in IN.menus(f.real).get(said, ()): return            # not an answer of the message that was shown
        if said == IN.GUIDE_MSG and npc and npc.get("idx") == IN.GUIDES.get(f.real): return f.guide_answer(p, answer)
        f.fire("on_npc_answer", npc["idx"] if npc else 0, answer, pc=p, npc=npc)

    def on_monster_killed(self, mp, m, killer):
        f = self.floors.get(mp.id)
        if f: f.fire("on_kill_monster", STANDS_FOR.get(m.idx, m.idx) if f.real == 64 else m.idx, pc=killer, mob=m)

    def on_brick_killed(self, mp, b, killer):
        f = self.floors.get(mp.id) or self.world.colosseum.hall(mp.id)
        if f: f.brick_broken(b, killer)

    def tick(self, now):
        for d in list(self.open):
            for f in list(d.floors.values()):
                f.tick(now)
                if f.closing:
                    for p in f.players(): d.let_out(p)
                    d.drop(); break
            else:
                if any(f.times for f in d.floors.values()): d.busy = now
                elif now - d.busy > IN.EMPTY * 2: d.drop(); continue        # a script that stopped its last clock never closes by itself
                if d.players(): d.empty = now
                elif now - d.empty > IN.EMPTY: d.drop()

    # ---- coming and going
    def may_be(self, p, m): return m in self.floors and p.ch["id"] in self.floors[m].dungeon.people

    def on_player_leave_map(self, p, old, new):
        p.__dict__.pop("dgn_wait", None); f = self.floors.get(new)
        if f: f.send_hud(p); return                                         # the client forgets clocks and goals when it loads a map, even the same one
        if old >= IN.FIRST and old != new: p.send(0x526000b, bytes(16)); p.ch.pop("dks_back", None)

    def on_player_enter(self, p): pass                                      # a character saved inside is brought out at login (square.bring_home)
    def on_player_logout(self, p): pass
    def npc_hidden(self, m, oid): return False

    def revive_point(self, p):
        """Where one gets up after a death in a dungeon"""
        f = self.floor_of(p); d = f.dungeon
        return d.out if d.info["walk"] or not f.where else (f.id,) + tuple(f.where)

    # ---- game masters and the control panel
    def exit_dungeon(self, p, msg=None):
        f = self.floor_of(p)
        if f: f.dungeon.let_out(p)
        return bool(f)

    def advance_stage(self, p):
        """The next clock of the script rings now."""
        f = self.floor_of(p)
        if not f: return "You are not inside a dungeon."
        if not f.times: return "No clock is running; %d monsters left." % f.monsters_left()
        t = min(f.times, key=lambda t: f.times[t][0]); del f.times[t]; f.show_timer(t); f.fire("on_timer", t); return "Clock %d rang; %d monsters left." % (t, f.monsters_left())

    def kill_all(self, p):
        f = self.floor_of(p)
        if not f: return "You are not inside a dungeon."
        ms = f.alive()
        for m in ms: m.oid in f.map.monsters and not m.dead and self.world._attack_monster(p, f.map, m, True, 1.0, 99)
        return "%d monsters killed." % len(ms)

    def reset_dungeon(self, m):
        ds = [d for d in self.open if m in d.maps or m in {f.id for f in d.floors.values()}]
        for d in ds: d.drop()
        return bool(ds)

    def status(self):
        active = []
        for d in self.open:
            for f in d.floors.values():
                ends = [v[0] for v in f.times.values() if v[2]]
                active.append(dict(map_id=f.id, name=data().maps[f.real]["name"], family=d.info["kind"].lower(), tier=str(f.real), stage=f.hud[0], cleared=False, players=[p.ch["name"] for p in f.players()],
                                   alive_wave_mobs=f.monsters_left(), boxes=len(f.bricks), remaining_s=int(max(0, max(ends) - time.monotonic())) if ends else 0,
                                   objectives_done=sum(v == IN.DONE for v in f.missions.values()), objectives_total=len(f.missions)))
        return dict(total_dungeons=len(IN.catalog()), total_clears=self.clears, active_count=len(active), active_runs=active,
                    catalog=[dict(map_id=m, name=c["name"], family=c["kind"].lower(), tier=str(m), rec_lv="%d-%d" % (c["low"], c["high"]), entry_npc=0) for m, c in sorted(IN.catalog().items())])


class _Nowhere:
    """A dungeon that did not open: only its number is needed, for the text why"""
    id = -1

    def __init__(self, real): self.real = real


class DungeonMixin:
    """Mixed into GameSession."""
    MOD_HANDLERS = {0x5260003: "on_dungeon_dialog_menu", 0x526000d: "on_dungeon_enter_confirm", 0x5260010: "on_dungeon_enter_cancel"}
    MOD_NAMES = {0x5260000: "DUNGEON_INIT_HUD", 0x5260001: "DUNGEON_MESSAGE", 0x5260002: "DUNGEON_DIALOG", 0x5260003: "DUNGEON_DIALOG_PICK", 0x5260004: "DUNGEON_COUNTER", 0x5260005: "DUNGEON_OBJECTIVE",
                 0x5260006: "DUNGEON_OBJECTIVE_OFF", 0x5260007: "DUNGEON_TIMER", 0x5260009: "DUNGEON_NOTICE", 0x526000b: "DUNGEON_EXIT_HUD", 0x526000c: "DUNGEON_ENTER_POPUP", 0x526000d: "DUNGEON_ENTER_YES",
                 0x526000e: "DUNGEON_ENTER_RESULT", 0x5260010: "DUNGEON_ENTER_NO", 0x5260011: "DUNGEON_UI_RELEASE", 0x5270000: "BRICK_APPEAR", 0x5270004: "BRICK_STATE"}

    def open_dungeon_job(self, npc, jt, ji):
        dg = self.server.dungeons
        if jt in DUNGEON_ENTRY_JOBS: dg.request_entry_popup(self, ji, npc["oid"] if npc else 0)
        else: dg.on_object_click(self, npc, jt, ji)

    async def on_dungeon_enter_confirm(self, p, f8):
        if self.ch and len(p) >= 2: self.server.dungeons.confirm_entry(self, struct.unpack_from("<H", p, 0)[0])

    async def on_dungeon_enter_cancel(self, p, f8): self.server.dungeons.cancel_entry(self)

    async def on_dungeon_dialog_menu(self, p, f8):
        if not self.ch or len(p) < 8: return
        npc_oid, m, answer = struct.unpack_from("<IHH", p, 0)
        if getattr(self, "arena", None) and not self.arena.colosseum: return self.server.square.warp_choice(self, npc_oid, answer)      # DK Square: warp stone
        self.server.dungeons.on_dialog_menu(self, npc_oid, m, answer)
