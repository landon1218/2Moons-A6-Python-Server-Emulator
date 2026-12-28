"""Where a character can be sent to: the places of share/arrange/location.csv with their part of the map and the portals that stand there.

  Castor Cave · Right · from North Morte (Map 10: 443,264)"""
from . import pcdata
from .gamedata import data

SIDE = 512                                                                        # a map is 512 x 512; small x is left and small y is up, as on the map in the game
_all = None


def region(x, y):
    third = lambda v: min(2, max(0, int(v * 3 // SIDE)))
    up, left = ("Top", "", "Bottom")[third(y)], ("left", "", "right")[third(x)]
    return " ".join(w for w in (up, left) if w).capitalize() or "Center"


def places():
    """[{name, region, ways, map, x, y, label}] sorted by name, map, x, y.  Entries with the same map and spot are one."""
    global _all
    if _all is None:
        L, maps, by = pcdata.tables().locations, data().maps, {}
        name = lambda l: (l["name"] or "").strip() or (maps[l["map"]].get("name") or "").strip() or "Map %d" % l["map"]
        ok = lambda l: bool(l) and l["map"] in maps and l["x"] > 0 and l["y"] > 0
        for i in sorted(L):
            l = L[i]
            if ok(l): by.setdefault((l["map"], l["x"], l["y"]), dict(name=name(l), map=l["map"], x=l["x"], y=l["y"], ways=[]))
        for w in data().warps().values():
            a, b = L.get(w["from_loc"]), L.get(w["to_loc"])
            if not ok(a) or not ok(b) or a["map"] == b["map"]: continue
            for l, way in ((a, "to " + name(b)), (b, "from " + name(a))):
                ways = by[l["map"], l["x"], l["y"]]["ways"]
                if way not in ways: ways.append(way)
        _all = sorted(by.values(), key=lambda p: (p["name"].lower(), p["map"], p["x"], p["y"]))
        for p in _all:
            p["region"] = region(p["x"], p["y"]); p["ways"].sort(key=lambda s: (not s.startswith("to "), s))
            p["label"] = " · ".join([p["name"], p["region"]] + p["ways"]) + " (Map %d: %d,%d)" % (p["map"], p["x"], p["y"])
    return _all
