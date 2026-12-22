"""The three towns in the dress of a festival (built by tools/season_maps.py, put on by a11ui/season.cpp).

  S->C 0x50f0032 {u8 n, n x {u16 map, char files[40], char light[40]}}     before the client loads its map, and when a festival begins or ends

A town keeps its number, so portals, NPCs, monsters, quests and pictures are the same in every dress; what blocks the way is the same, too
(server and client go on using the town's own cell file).  Whoever stands in a town when its dress changes is put back on the same spot,
which makes the client build the map anew."""
import logging, struct

log = logging.getLogger("events")

TOWNS = {0: "braiken", 7: "loa", 150: "ardeca"}
LOOKS = {"halloween": "halloween", "christmas": "christmas", "valentine": "valentine", "thanksgiving": "thanksgiving", "chuseok": "thanksgiving"}


def files(town, look): return "fest_%s_%s" % (town, look)


def look(world):
    """The festival the towns are dressed for: of several the one that was switched on last; None on an ordinary day."""
    em = getattr(world, "events", None)
    return next((LOOKS[k] for k in reversed(em.festivals) if k in em.active), None) if em else None


def packet(now):
    out = bytes([len(TOWNS)])
    for m, town in TOWNS.items():
        f = files(town, now) if now else ""
        out += struct.pack("<H40s40s", m, f.encode(), ("light_%s.txt" % f).encode() if f else b"")
    return out


def tell(sess):
    sess.send(0x50f0032, packet(look(sess.server)))


def changed(world, before):
    """A festival was switched on or off."""
    now = look(world)
    if now == before: return
    log.info("the towns are dressed for: %s", now or "every day")
    for p in list(getattr(world, "players", {}).values()):
        if getattr(p, "is_bot", False) or not p.ch: continue
        try:
            tell(p)
            if p.ch["map"] in TOWNS and getattr(p, "in_world", False) and p.ch["hp"] > 0: p.warp(p.ch["map"], *p.pos)
        except Exception:
            log.exception("new dress of the town for %s", p.ch["name"])
