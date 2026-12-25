"""Trans-Up (A11): the character takes another body for 90 .. 180 s, its stats rise and one more skill of the class works.

The rule is the A9 server's (DS.exe 0x5a4710, skill result 4000006 = OnAwakening; Arg1 ms, Arg2 skill, Arg3 level): debuffs end, the
statuses of transform.csv start, everybody who sees the character gets its new look.  data/transup.json comes from
tools/port_transup.py: the two hidden costumes that are the bodies (levels 1-3 and 4-5), skill -> level -> statuses, the skills that
need the state (AwakeningCheck 1 in A11's skill files).

S->C 0x50f0022  u8 transformed, u8 0, u16 n, n x u16 skill: skills the client refuses until then, u16 the own body (a11ui/transup.cpp)"""
import json
import os
import struct

TEXT = "You are not in the Trans-Up status; you cannot use the skill."
COSTUME = 11                                                         # look part of a costume
_data = None


def data():
    global _data
    if _data is None:
        p = os.path.join(os.path.dirname(__file__), "..", "data", "transup.json")
        d = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"body": [0, 0], "needs": [], "skills": {}}
        of, every = {}, set()                                        # first status of a level -> body; the second one only fills the client's rows
        for levels in d["skills"].values():
            for lv, sts in levels.items():
                of[sts[0]] = d["body"][int(lv) > 3]; every |= set(sts)
        _data = dict(d, of=of, every=every, needs=set(d["needs"]))
    return _data


def body(p):
    """The costume number of the body a character wears now, 0 = its own."""
    of = data()["of"]
    return next((of[s] for s in getattr(p, "statuses", ()) if s in of), 0)


def begin(p, skill, level, ms):
    """Skill result 4000006."""
    sts = data()["skills"].get(str(skill), {}).get(str(level)) or ()
    if not sts:
        return False
    for s in list(p.statuses):
        if s in data()["every"]:
            p.remove_status(s, quiet=True)
    p.clear_debuffs()
    for s in sts:
        p.add_status(s, ms)
    return True


def changed(p, sid):
    """A status came or went (skilleffects.py): new look for everybody when it was the Trans-Up's."""
    if sid in data()["of"] and getattr(p, "broadcast_look", None):
        p.broadcast_look(include_self=True)
        tell(p)


def tell(p):
    ids = sorted(i for i in data()["needs"] if cls_of(i) == p.ch["cls"])
    p.send(0x50f0022, struct.pack("<BBH", bool(body(p)), 0, len(ids)) + b"".join(struct.pack("<H", i) for i in ids) + struct.pack("<H", p.look_parts().get(COSTUME, 0) if body(p) else 0))


def cls_of(skill):
    from .skills import skills
    s = skills().by_idx.get(skill)
    return s.cls if s else -1


def entered(p):
    """After the world came up: the client starts with the own body."""
    tell(p)
    if body(p):
        p.broadcast_look(include_self=True)


def refuses(p, sk):
    """May the skill not be used now?"""
    return sk.idx in data()["needs"] and not body(p)
