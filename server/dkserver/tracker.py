"""The quest tracker: up to six quests whose objectives stay on the screen (client side: a11ui/tracker.cpp, A11's ui_questassist window).

  C->S 0x50f0031 {u16 quest, u8 how}      how: 0 off, 1 on, 2 the other way round (a double click on its name in the quest window)
  S->C 0x50f002e {u8 n, u8 1 = open the tracker if it is switched off, n x {u16 quest, u8 1 = ready to hand in, u8 lines, str title, lines x {u8 done, str}}}
       str: u8 length, text.  The whole tracker, whenever something in it changed.

Which quests are followed is kept with the character: ch["quests"]["tracked"]."""
import struct
from . import questdata as QD

MOST = 6
OFF, ON, OTHER = 0, 1, 2


def _str(t, most=100):
    b = t.encode("cp949", "replace")[:most]
    return struct.pack("<B", len(b)) + b


def _npc(p, q):
    """Name of the person to hand the quest in to: this class's own, who takes it now, someone on this map before others."""
    from .gamedata import data
    mp = getattr(getattr(p, "server", None), "maps", {}).get(p.ch.get("map")); here = {n["idx"] for n in mp.npcs.values()} if mp else ()
    who = [n for n in q.turnin_npcs if p._turnin_ok(q, n)] or list(q.turnin_npcs or q.offer_npcs or ())
    for n in sorted(who, key=lambda n: (not p.quest_ready(q, n), n not in here, n)):
        name = data().npc_jobs(n).get("name")
        if name: return name
    return ""


def lines(p, q, a):
    """(ready to hand in, [(done, text), ..]) of a quest under way"""
    from . import quests as Q
    out, bag = [], None
    for o in q.objectives:
        if o.kind == "item":
            bag = bag or p.bag(); have = min(o.count, bag.count(o.item_id))
        else:
            have = min(o.count, Q._obj_count(a, o))
        name = o.name or "Objective"; out.append((have >= o.count, "%s %d/%d" % (name[:1].upper() + name[1:], have, o.count)))
        if o.dil: out.append((p.ch.get("money", 0) >= o.dil, "%s DIL" % format(o.dil, ",")))
    if not out and str(q.idx) in Q.QT.load().get("wants", {}):                     # a thing the script asks for
        from . import items as I
        item, n = Q.QT.load()["wants"][str(q.idx)][:2]; t = I.table().get(item); have = min(n, p.bag().count(item))
        if t: out.append((have >= n, "%s %d/%d" % (t["name"], have, n)))
    ready = p._objectives_met(q, a) and all(d for d, _ in out); who = _npc(p, q)
    if who and ready: out.append((False, ("Return to %s" if out else "Speak with %s") % who))
    return ready, out


class TrackerMixin:
    """Mixed into GameSession."""
    MOD_HANDLERS = {0x50f0031: "on_track"}
    MOD_NAMES = {0x50f0031: "QUEST_TRACK", 0x50f002e: "QUEST_TRACKER"}

    def tracked(self):
        """The followed quests that are still under way, in the order they were chosen."""
        from .quests import qstate
        st = qstate(self.ch); Q = QD.quests()
        return [i for i in st.get("tracked", ()) if str(i) in st["active"] and i in Q][:MOST]

    async def on_track(self, p, f8):
        from .quests import qstate
        if not self.ch or len(p) < 3: return
        idx, how = struct.unpack_from("<HB", p, 0); st = qstate(self.ch); now = self.tracked()
        on = idx not in now if how == OTHER else how == ON
        if on and idx not in now:
            if str(idx) not in st["active"] or idx not in QD.quests(): return
            if len(now) >= MOST: return self.sys_msg("The quest tracker is full: it follows up to %d quests." % MOST)
            now.append(idx)
        elif not on and idx in now:
            now.remove(idx)
        st["tracked"] = now; self.save(); self.tracker_sync(force=True, show=on)

    def tracker_sync(self, force=False, show=False):
        """S->C 0x50f002e when the tracker's contents are not what the client has."""
        if not self.ch: return
        from .quests import qstate
        st = qstate(self.ch); Q = QD.quests(); body = b""; ids = self.tracked()
        for i in ids:
            ready, out = lines(self, Q[i], st["active"][str(i)])
            body += struct.pack("<HBB", i, ready, len(out)) + _str(Q[i].title) + b"".join(struct.pack("<B", d) + _str(t) for d, t in out)
        if not force and body == getattr(self, "_last_tracker", b""): return
        self._last_tracker = body
        self.send(0x50f002e, (struct.pack("<BB", len(ids), show) + body).ljust(16, b"\0"))
