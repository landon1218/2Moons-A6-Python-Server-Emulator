"""The way a quest goes, step by step, as the original server's scripts have it: who says what at which point, who hands over what, which gate opens.
data/quest_steps.json (tools/port_quest_steps.py) has the scripts as a table: for the state of the quest, the person and the answer, what the script asks and what it does.
Rewards, levels, objectives and the order of the quests stay with questdata / quests.py.

The active quest keeps "s" = [main, 1, 2, 3]: main 10 = taken, 100 = everything done, others are steps in between; 1..3 are marks of the script."""
import json
import logging
import os
import random
import struct

from . import items as I, questdata as QD, square as SQ

log = logging.getLogger("quest")
PATH = os.path.join(os.path.dirname(__file__), "..", "data", "quest_steps.json")
TAKEN, DONE = 10, 100
_data = None
_waits, _opens = {}, {}


def load():
    global _data
    if _data is None:
        try:
            with open(PATH, encoding="utf-8") as f: _data = json.load(f)
        except FileNotFoundError:
            _data = {"places": {}, "closes": {}, "wants": {}, "filled": {}, "quests": {}}
    return _data


def has(q):
    return str(q.idx) in load()["quests"]


# ---------------------------------------------------------------- state
def state(p, q):
    """(main, 1, 2, 3) of this character's quest"""
    from . import quests as QM
    a = QM.qstate(p.ch)["active"].get(str(q.idx))
    if a is None: return (0, 0, 0, 0)
    s = list(a.get("s") or ([TAKEN if q.objectives else DONE, 0, 0, 0]))            # taken before the server knew the steps: nothing left to do
    if q.objectives and s[0] not in (0, DONE) and p._objectives_met(q, a): s[0] = DONE
    elif q.objectives and s[0] == DONE and not waits(q) and not p._objectives_met(q, a): s[0] = TAKEN   # the things it wants were sold or dropped
    return tuple(s)


def set_mark(p, q, k, v):
    from . import quests as QM
    a = QM.qstate(p.ch)["active"].get(str(q.idx))
    if a is not None:
        s = list(a.get("s") or [TAKEN, 0, 0, 0]); s[k] = v & 0xffff; a["s"] = s
        if k and not q.objectives and s[k] < 256: p.send(0x50f0003, struct.pack("<HBB", q.idx, k, s[k]) + bytes(12))     # the marks are the counters of the journal


def waits(q):
    """Does the script itself say at some point that the quest is done: when somebody is told something or handed something, or at a creature's death?"""
    if q.idx not in _waits: _waits[q.idx] = _ends_itself(q)
    return _waits[q.idx]


def told(p, q):
    """Has the script said so?"""
    from . import quests as QM
    a = QM.qstate(p.ch)["active"].get(str(q.idx))
    return bool(a) and (a.get("s") or (0,))[0] == DONE and has(q) and waits(q)


def _ends_itself(q):
    return any(c[0] == "set_state" and c[1] == 0 and c[2] == DONE for by in load()["quests"].get(str(q.idx), {}).values() for rows in by.values() for r in rows
               if not any(x[0] == "accept" for x in r[2]) for c in r[2])


def killed(p, idx):
    """A creature died: the few scripts that look at that themselves (the statues of Python Castle have an order), and things it leaves for a quest."""
    from . import quests as QM
    for k, (item, n, mobs, percent) in load()["wants"].items():
        if idx in mobs and p.bag().count(item) < n and random.random() * 100 < percent:
            q = QD.quests()[int(k)]
            if p.quest_status(q) in ("available", "active") and p.ch["level"] >= q.level and p.has_room_for(I.norm({"i": item})): p.give_item({"i": item}); notice(p, q, 201)
    for k in list(QM.qstate(p.ch)["active"]):
        if str(idx) in load()["quests"].get(k, {}).get("kill", ()):
            q = QD.quests()[int(k)]; st = ",".join(map(str, state(p, q)))
            for r in load()["quests"][k]["kill"][str(idx)]:
                if st in r[0]: do(p, q, r[2]); break


def filled(p, q, slot):
    """The last creature of a goal has fallen."""
    for c in load()["filled"].get(str(q.idx), {}).get(str(slot), ()):
        if c[0] == "warp" and SQ.client_map(p.ch["map"]) == load()["places"][str(c[1])][0]: continue              # never left
        do(p, q, [c])


def known(chain):
    """Some quests of the original are in no client: nobody can have done them."""
    return chain in QD.quests() or str(chain) in load()["closes"]


def was_done(p, chain):
    """Has the character finished this quest, or the last quest of this chain (the scripts note a finished chain under its own number)?"""
    from . import quests as QM
    done = QM.qstate(p.ch)["done"]; l = load()["closes"].get(str(chain))
    return chain in done or bool(l) and any(q in done for q in l)


def _yes(p, what, args, least):
    from . import quests as QM
    bag = p.bag()
    if what == "has_item": return bag.count(args[0]) >= least
    if what == "Item_34": return bag.count(args[0]) >= args[1]
    if what in ("has_room", "exchange", "item_0c"): return all(p.has_room_for(I.norm({"i": i})) for i in args)
    if what == "money": return p.ch.get("money", 0) >= least
    if what in ("had_quest", "has_quest"): return str(args[0]) in QM.qstate(p.ch)["active"]
    if what == "met": return p._objectives_met(QD.quests()[args[0]], QM.qstate(p.ch)["active"].get(str(args[0])) or {})
    if what == "quest_done": return was_done(p, args[0])
    if what == "quest_state": return p.quest_status(QD.quests()[args[0]]) in ("available", "active") if args[0] in QD.quests() else False
    if what == "too_many": return len(QM.qstate(p.ch)["active"]) < QD.MAX_ACTIVE
    if what == "no_crime": return not p.ch.get("pk", 0)
    return False


def row(p, q, npc, msg, st=None):
    """What the script does now: [[command, arguments..], ..], or None when it has nothing for this."""
    rows = load()["quests"].get(str(q.idx), {}).get(str(npc), {}).get(str(msg))
    if not rows: return None
    st = ",".join(map(str, st or state(p, q))); ok = lambda r: all(w == "quest_done" and not known(a[0]) or _yes(p, w, a, n) == bool(y) for w, a, n, y in r[1])
    for r in rows:
        if st in r[0] and ok(r): return r[2]
    if msg:                                                                        # answers hardly ever look at the state: the text that offers them does
        main = st.split(",")[0]
        for r in sorted(rows, key=lambda r: not any(s.split(",")[0] == main for s in r[0])):
            if ok(r): return r[2]
    return None


def says(p, q, npc):
    """The message this person speaks with now: (quest, message) or None"""
    for c in row(p, q, npc, 0) or ():
        if c[0] == "say":
            k, m = (c[1], c[2]) if len(c) > 2 else (q.idx, c[1]); t = QD.quests().get(k)
            if t and t.has_text(m): return t, m
    return None


def free(q):
    """A conversation that never becomes a quest of the journal (exchanges, donations)"""
    return not any(c[0] in ("accept", "finish") for by in load()["quests"][str(q.idx)].values() for rows in by.values() for r in rows for c in r[2])


def opens(q):
    """What has to be done before somebody offers the quest: [[chain, ..], ..], one of these is enough; None: nothing"""
    if q.idx not in _opens:
        ways = []
        for n, by in load()["quests"][str(q.idx)].items():
            for r in by.get("0", ()):
                if n == "kill" or "0,0,0,0" not in r[0] or ["had_quest", [q.idx], 1, 1] in r[1]: continue
                todo, seen = [c[1] for c in r[2] if c[0] == "say" and len(c) == 2], set()
                while todo:
                    t = todo.pop()
                    if t in seen or t not in q.dialog: continue
                    seen.add(t)
                    for m in q.dialog[t][1]:
                        if takes(q, n, m): ways.append([a[0] for w, a, _l, y in r[1] if w == "quest_done" and y and known(a[0]) and q.idx not in load()["closes"].get(str(a[0]), [a[0]])]); todo.clear(); break
                        todo += [c[1] for x in by.get(str(m), ()) for c in x[2] if c[0] == "say" and len(c) == 2]
        _opens[q.idx] = None if not ways or [] in ways else ways
    return _opens[q.idx]


def is_open(p, q):
    w = opens(q)
    return w is None or any(all(was_done(p, c) for c in way) for way in w)


def ends(q, npc, msg):
    """Is this the answer that hands the quest in?"""
    return any(c[0] == "finish" for r in load()["quests"].get(str(q.idx), {}).get(str(npc), {}).get(str(msg), ()) for c in r[2])


def takes(q, npc, msg):
    """Is this the answer that takes the quest?"""
    return any(c[0] == "accept" for r in load()["quests"].get(str(q.idx), {}).get(str(npc), {}).get(str(msg), ()) for c in r[2])


def ready(p, q, npc):
    """Can the quest be handed in to this person now: do they speak words that lead to the answer that ends it?"""
    return leads(p, q, npc, ends)


def leads(p, q, npc, to):
    """Do the words this person speaks now lead to an answer that takes (to=takes) or ends (to=ends) the quest?"""
    s = says(p, q, npc); todo, seen = [s[1]] if s and s[0] is q else [], set()
    while todo:
        t = todo.pop()
        if t in seen or t not in q.dialog: continue
        seen.add(t)
        for m in q.dialog[t][1]:
            if to(q, npc, m): return True
            todo += [c[1] for c in row(p, q, npc, m) or () if c[0] == "say" and len(c) == 2]
    return False


# ---------------------------------------------------------------- doing
def notice(p, q, n):
    if q.has_text(n): p.send(0x50f0006, struct.pack("<HH", q.idx, n) + bytes(12))
    elif n in NOTICES: p.sys_msg(NOTICES[n])


NOTICES = {99: "You cannot take on any more quests.", 110: "There is no room for this in your bag."}        # for quests that were left without the text


def too_low(p, q, cmds=None):
    """A guide who only lets characters of some level pass (Lorca: 77): the message that says so, None for everybody else.
    Without cmds: does this guide lead anywhere at all?"""
    if not q.is_info or p.ch["level"] >= q.level: return None
    if cmds is None: cmds = [c for by in load()["quests"].get(str(q.idx), {}).values() for rows in by.values() for r in rows for c in r[2]]
    return next((m for m in (1000, 100) if q.has_text(m)), 0) if any(c[0] == "warp" for c in cmds) else None


def do(p, q, cmds, skip=()):
    """Carry the commands out.  Says whether a text or a journey ended the conversation."""
    from . import quests as QM, specialshop
    Q = QD.quests(); bag = p.bag(); over = False; dirty = False; cmds = list(cmds)
    for i, c in enumerate(cmds):
        if c[0] == "luck": cmds[i:i + 1] = random.choices([x[1] for x in c[1]], [x[0] for x in c[1]])[0]
    for c in cmds:
        n = c[0]
        if n in skip: continue
        if n == "set_state": set_mark(p, q, c[1], c[2]); dirty = True
        elif n in ("add_state", "sub_state"):
            s = state(p, q); set_mark(p, q, c[1], s[c[1]] + (c[2] if n == "add_state" else -c[2])); dirty = True
        elif n == "give":
            for k in I.stacks(c[1], c[2]): p.give_item({"i": c[1], "c": k} if k else {"i": c[1]})
        elif n == "take":
            k = min(c[2], bag.count(c[1]))
            if k: bag.take(c[1], k); p.send(0x5000005, struct.pack("<HHI", c[1], 0, k) + bytes(8)); dirty = True
        elif n == "take_money":
            p.ch["money"] = max(0, p.ch.get("money", 0) - c[1]); p.sync_money(); dirty = True
        elif n == "Info_78": p.ch["pk"] = max(0, p.ch.get("pk", 0) - c[1]); dirty = True
        elif n == "exp": p.gain_exp(c[1])
        elif n == "spawn": p.quest_monster(*c[1:])
        elif n == "Info_84": specialshop.contribute(p, c[1])
        elif n in ("Server_08", "temple"): temple(p, c[1] if n == "Server_08" else 0)
        elif n == "notice": notice(p, q, c[1])
    if dirty: p.save()
    if state(p, q)[0] == DONE and any(c[0] == "set_state" and c[1] == 0 and c[2] == DONE for c in cmds):
        p.send(0x50f0004, struct.pack("<HB", q.idx, 1) + bytes(13)); p.refresh_npc_quest_icons(); p.send_quest_targets()
    for c in cmds:
        if c[0] == "warp" and "warp" not in skip:
            to = load()["places"].get(str(c[1]))
            if to: p.release_dialog(); p.pass_gate(*to); return True
        elif c[0] == "say" and "say" not in skip:
            t, m = (Q.get(c[1]), c[2]) if len(c) > 2 else (q, c[1])
            if not t or not t.has_text(m): continue
            over = True
            if t is not q and takes(t, getattr(p, "quest_npc", -1), QD.ACCEPT) and m == QD.OFFER: p.quest_open({"idx": p.quest_npc}, t.idx)      # the next quest, if it can be taken
            else: p.quest_say(t, m)
    return over


TEMPLE = 100000                                                                   # supplies the Temple of Hope is built of


def temple(p, n):
    """n supplies for the Temple of Hope; everybody on the server builds the same one"""
    db = p.server.db; was = int(db.get_state("temple_of_hope") or 0); now = min(TEMPLE, was + n)
    if n and now != was:
        db.set_state("temple_of_hope", now)
        if now == TEMPLE: p.server.announce("The Temple of Hope in North Morte has been completed. Thank you all for your donations!")
    p.sys_msg("The Temple of Hope is %.1f%% complete (%s of %s supplies)." % (100 * now / TEMPLE, format(now, ","), format(TEMPLE, ",")))


def may_answer(p, q, msg):
    """The answer has to belong to the text on the screen."""
    shown = getattr(p, "quest_shown", None)
    return bool(shown) and shown[0] == q.idx and shown[1] in q.dialog and msg in q.dialog[shown[1]][1]


# ---------------------------------------------------------------- is the table good for anything
def trial(idx, table):
    """None when a character can go through this quest from the first word to the last with the table, else what is wrong.  Talk without a quest needs only that each person says something."""
    global _data
    from . import quests as QM
    from .gamedata import data
    keep, _data = _data, table; q = QD.quests()[idx]; _waits.clear(); _opens.clear()
    try:
        people = {n for n in q.givers}
        if q.is_info or free(q):
            return "it has goals, but nobody can take it" if q.objectives and not q.is_info else None       # 511 and 513 had only the answer "no" until 1.4.3
        p = Dummy(q); start = None
        for n in sorted(people):
            if any(takes(q, n, m) for t in q.dialog.values() for m in t[1]): start = n; break
        if start is None: return "nobody offers it"
        m = next(m for t in sorted(q.dialog) for m in q.dialog[t][1] if takes(q, start, m)); p.take(q, start, m)
        seen = set()
        for _turn in range(40):
            for n in sorted(people):
                if ready(p, q, n): return None
            here = (state(p, q), tuple(sorted((i, p.n[i]) for i in p.n)))
            if here in seen:
                a = QM.qstate(p.ch)["active"][str(idx)]
                if q.objectives and not p._objectives_met(q, a): p.hunt(q); continue
                st = ",".join(map(str, state(p, q))); dead = next((r[2] for rows in table["quests"][str(idx)].get("kill", {}).values() for r in rows if st in r[0]), None)
                if dead: p.act(q, dead); continue
                lack = [a for n in people for rows in table["quests"][str(idx)].get(str(n), {}).values() for r in rows for w, a, _l, y in r[1] if w in ("has_item", "Item_34") and y and not p.n.get(a[0])]
                if lack and not p.found: p.found = True; p.n.update({a[0]: 5 for a in lack}); seen.clear(); continue             # things that fall from creatures
                return "stuck at %s" % (here[0],)
            seen.add(here)
            for n in sorted(people):                                               # talk to everybody, give every answer once
                s = says(p, q, n)
                if not s or s[0] is not q: continue
                todo, told = [s[1]], set()
                while todo:
                    t = todo.pop()
                    if t in told: continue
                    told.add(t)
                    for m in q.dialog[t][1]:
                        c = row(p, q, n, m)
                        if not c or any(x[0] in ("accept", "finish") for x in c): continue
                        p.act(q, c); todo += [x[1] for x in c if x[0] == "say" and len(x) == 2 and x[1] in q.dialog]
        return "never ends"
    finally:
        _data = keep; _waits.clear(); _opens.clear()


class Dummy:
    """Somebody to try a quest on: plenty of money and room"""
    def __init__(self, q):
        from . import quests as QM
        self.found = False; self.ch = {"quests": {"active": {}, "done": []}, "money": 10 ** 9, "level": 255, "cls": 0, "bag": []}; self.n = {}; self.QM = QM
        for n in [v for k, v in load()["quests"][str(q.idx)].items() if k != "kill"]:                            # what the script wants to have been done before
            for rows in n.values():
                for r in rows:
                    for w, a, _l, y in r[1]:
                        if w == "quest_done" and y and a[0] != q.idx and q.idx not in load()["closes"].get(str(a[0]), ()): self.ch["quests"]["done"].append(a[0])

    def bag(self): return self
    def count(self, i): return self.n.get(i, 0)
    def has_room_for(self, _it): return True
    def send(self, *_a): pass
    def quest_status(self, q): return "active" if str(q.idx) in self.ch["quests"]["active"] else "available"
    def _objectives_met(self, q, a): return bool(a.get("met")) or not q.objectives
    def hunt(self, q):
        self.ch["quests"]["active"][str(q.idx)]["met"] = True
        for o in q.objectives:
            if o.kind == "item": self.n[o.item_id] = max(self.n.get(o.item_id, 0), o.count)

    def take(self, q, npc, m):
        self.ch["quests"]["active"][str(q.idx)] = {"s": [TAKEN, 0, 0, 0]}
        c = next((r[2] for r in load()["quests"][str(q.idx)][str(npc)][str(m)] if any(x[0] == "accept" for x in r[2]) and all(_yes(self, w, a, n) == bool(y) for w, a, n, y in r[1])), None) or [["accept"]]
        self.act(q, c)

    def act(self, q, cmds):
        for c in cmds:
            if c[0] == "set_state": set_mark(self, q, c[1], c[2])
            elif c[0] in ("add_state", "sub_state"): set_mark(self, q, c[1], state(self, q)[c[1]] + (c[2] if c[0] == "add_state" else -c[2]))
            elif c[0] == "give": self.n[c[1]] = self.n.get(c[1], 0) + c[2]
            elif c[0] == "take": self.n[c[1]] = max(0, self.n.get(c[1], 0) - c[2])
