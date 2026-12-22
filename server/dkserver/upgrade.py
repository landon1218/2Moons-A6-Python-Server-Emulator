"""Item fortification at the blacksmith (NPC job 11).

Client (NetHandler@Upgrade, dispatch 0x72ce30):
  S->C 0x51c0000  show the fortify window (+0 u32 npc id)       0x51c0004  hide it
  C->S 0x51c0001  (builder 0x72d470) +0 u32 npc, +4 pos item, +7 pos stone, +0xa pos extra, +0xd u8 has extra
                  (pos = the usual 3-byte {u8 bag, u8 x, u8 y})
  C->S 0x51c0003  window closed
  S->C 0x51c0002  (handler 0x72ca80) +0 u32 DIL now, +4 u16 item index after, +6 u8 result:
                  0 success: the item becomes +4 and the stone is used up      (message 1001/6)
                  5 failed, item and stone destroyed                            (1001/7)
                  6 failed, stone used, item walks BeforeLevelIndex back to +0  (1001/12)
                  7 not enough DIL (1001/3), anything else = "failed" with nothing changed (1001/11)

Rules come from item/itemupgrade.csv: one row per category (= the item's Code, in file order) and current
level 0..11: the stone needed (9901 Copper / 9903 Silver / 9902 Gold Argate), DIL cost, success %, and the
penalty on failure (BACK_TO_ZERO or ALLITEM_DESTRUCT).  Each +N is its own item (NextLevelIndex), up to +12.
+10 to +12 are made by tools/build_upgrades.py: +12 is one item for each colour of its glow, NextLevelIndex of the +11 is the first
of them, and every colour is equally likely (a11ui/glow.cpp draws them).
"""
import csv, logging, os, random, struct

from . import items as I
from .socketing import socket_category

log = logging.getLogger("upgrade")

OK, DESTROYED, TO_ZERO, NO_DIL, FAILED = 0, 5, 6, 7, 1

_table = None


def table():
    """{(kind, code, level): dict(stone, cost, rate, penalty)}"""
    global _table
    if _table is None:
        _table = {}
        p = os.path.join(I.SHARE, "item", "itemupgrade.csv")
        rows = list(csv.reader(open(p, newline="", encoding="latin-1")))
        for r in rows[1:]:
            if len(r) < 6 or not r[0].strip() or not r[1].strip().isdigit():
                continue
            _table[(r[0], int(r[1]))] = dict(stone=int(r[2]), cost=int(r[3]), rate=int(r[4]), penalty=r[5].strip())
    return _table


def category(it):
    """itemupgrade.csv category of an item (weapons and armor have the same names there as in itemsocket.csv)."""
    if it["kind"] == "etc":
        tc = (it.get("type"), it.get("code"))
        if tc == (2, 0):
            return "NECKLACE"
        if tc == (2, 3):
            return "RING"
        if tc == (6, 1):
            return "WING"
        return None
    return socket_category(it)


def rule(it):
    cat = category(it)
    return table().get((cat, it.get("ulv", 0))) if cat else None


def next_level(it):
    """The item a successful upgrade makes of it, for the last step one of the colours."""
    T = I.table().items; first = it["next"]; n = 1
    while T.get(first + n, {}).get("prev") == it["idx"] and T[first + n]["ulv"] == T[first]["ulv"]: n += 1
    return first + random.randrange(n)


class UpgradeMixin:
    MOD_HANDLERS = {0x51c0001: "on_upgrade", 0x51c0003: "on_upgrade_close"}

    def open_upgrade(self, npc_oid):
        self.send(0x51c0000, struct.pack("<I", npc_oid) + bytes(12))

    async def on_upgrade_close(self, p, f8):
        self.send(0x51c0004, bytes(16))

    def _upgrade_reply(self, result, item_idx=0):
        self.send(0x51c0002, struct.pack("<IHB", self.ch.get("money", 0), item_idx, result) + bytes(9))

    async def on_upgrade(self, p, f8):
        ch = self.ch
        if not ch:
            return
        bag = self.bag()
        ip, sp = self.bag_pos(p[4:7]), self.bag_pos(p[7:10])
        e_it, e_st = (bag.at(ip) if ip is not None else None), (bag.at(sp) if sp is not None else None)
        T = I.table().items
        it = e_it and T.get(e_it[1]["i"])
        st = e_st and T.get(e_st[1]["i"])
        r = it and rule(it)
        log.info("%s fortify %s with %s: rule %s", ch["name"], it and it["name"], st and st["name"], r)
        if not (it and st and r and it.get("next")) or st["idx"] != r["stone"]:
            return self._upgrade_reply(FAILED, e_it[1]["i"] if e_it else 0)
        if ch.get("money", 0) < r["cost"]:
            return self._upgrade_reply(NO_DIL, e_it[1]["i"])
        # second slot of the window: a Blacksmith's Talisman (itemcash class 0x101)
        from . import moreitems
        xp = self.bag_pos(p[10:13]) if len(p) > 13 and p[13] else None
        e_x = bag.at(xp) if xp is not None else None
        tx = e_x and T.get(e_x[1]["i"])
        bonus = moreitems.percent(tx["name"], 18) if tx and (tx["kind"], tx["type"], tx["code"]) == ("cash", 1, 1) else 0
        if it["kind"] == "etc" and ch.get("accessory_bonus"):
            bonus += ch.pop("accessory_bonus")                  # Craftsman's Talisman
        ch["money"] -= r["cost"]
        # the stone (and the talisman) is used whatever happens
        if bonus and e_x and tx:
            if e_x[1].get("c", 1) > 1:
                e_x[1]["c"] -= 1
            else:
                bag.remove(e_x)
        if e_st[1].get("c", 1) > 1:
            e_st[1]["c"] -= 1
        else:
            bag.remove(e_st)
        rate = bonus + r["rate"] * float(getattr(getattr(self, "server", None), "upgrade_rate", 1.0))
        if random.uniform(0, 100) < rate:
            e_it[1]["i"] = next_level(it)
            result, idx = OK, e_it[1]["i"]
        elif r["penalty"] == "ALLITEM_DESTRUCT" and not ch.pop("fortify_safe", None):
            bag.remove(e_it)
            result, idx = DESTROYED, 0
        else:
            base = it
            for _ in range(12):
                if base.get("prev") not in T:             # 0, or a number A11 mistyped (the Billion Cecils)
                    break
                base = T[base["prev"]]
            e_it[1]["i"] = base["idx"]
            result, idx = TO_ZERO, base["idx"]
        log.info("%s fortify %s (+%d, %d%%) -> result %d item %s", ch["name"], it["name"], it.get("ulv", 0),
                 rate, result, T[idx]["name"] if idx else "-")
        self.save()
        self._upgrade_reply(result, idx)
