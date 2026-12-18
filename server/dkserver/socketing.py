"""Socket fortifying (creating empty sockets) and socket stone removal.

Full 2Moons socket lifecycle (verified against Dekaron.exe):
  1. Socket Fortify (NPC job 14, NetHandler@ItemAddSocket, dispatch 0x721f60):
     Creates ONE empty socket (0x0000) on an eligible weapon/armor item (FUN_00827c90).
     Material socket stones (0..5) and Soul of Alchemist (itemcash Type 1 Code 2) are OPTIONAL
     success-rate boosters (+SocketStone_Rate=5% each, +Deka_Rate=18%).
     S->C 0x51e0000 {u32 npc} open, 0x51e0004 hide;  C->S 0x51e0003 closed
     C->S 0x51e0001 (0x7225e0 / 0x722930, 28-byte payload):
       +0x00 u32, +0x04 5 x pos material (optional stones), +0x13 u8 mat_count,
       +0x14 u8 extra_count, +0x15 pos extra (Soul of Alchemist), +0x18 pos item
     S->C 0x51e0002 (0x7218a0) +0 u8 result:
       0  = success (0x827c90 adds empty socket, 0x827bc0 deducts DIL & consumes mats/booster)
       10 = failed roll (0x827b80 pops last socket if any, 0x827bc0 deducts DIL & consumes mats/booster)
       1/2/4/5/8/9 = validation errors (nothing deducted or consumed on client)
  2. Mounting a Socket Stone into an empty socket happens in the inventory bag via C->S 0x5000000
     (CQPick_Inven -> Package::JoinItem 0x639ba0 / Bag::Change 0x617ea0): dragging a Socket Stone
     (itemetc Type 1 Code 0) onto an item with an empty socket (0) mounts it into the first 0 slot.
  3. Socket Stone Removal (NPC job 41, NetHandler@ItemRemoveStone, dispatch 0x6ff7a0):
     Removes a mounted stone from a chosen socket slot (0..3). Argates (Type 1 Code 1, +6%),
     Socket Stones (Type 1 Code 0, +3%), and Gemcraft Booster (itemcash Type 1 Code 11, +70%) are
     OPTIONAL success-rate boosters (FUN_007005a0).
     S->C 0x5320000 open, 0x5320004 hide;  C->S 0x5320003 closed
     C->S 0x5320001 (0x700222 / 0x6ff100, 24-byte payload):
       +0x00 5 x pos material, +0x0f u8 slot_idx, +0x10 u8 mat_count,
       +0x11 u8 extra_count, +0x12 pos extra, +0x15 pos item
     S->C 0x5320002 (0x6ff240) +0 u8 result:
       0  = success (0x826d50 clears slot_idx to 0 keeping empty socket; 0x826c60 deducts DIL & mats)
       11 = failed roll (0x826b50 removes slot_idx, shifts later stones left, shrinks socket count;
            0x826c60 deducts DIL & mats)
       1/2/3/4/6/7/10 = validation errors (nothing deducted or consumed on client)
"""
import csv, logging, os, random, struct

from . import items as I
from .moreitems import percent

log = logging.getLogger("socket")

MAX_SOCKETS = 4
# Client 0x4784d0 / 0x4778b0 maps item option count (+0x1f = len(item["o"])) -> CSV rank columns:
#   0 -> NORMAL, 1 -> MAGIC, 2 -> MAGIC, 3 -> NOBLE, 4 -> DIVIN
OPT_TO_RANK = ("NORMAL", "MAGIC", "MAGIC", "NOBLE", "DIVIN")

# S->C 0x51e0002 result codes (FUN_007218a0 jump table 0x721f28)
OK = 0
ERR_NO_ITEM = 1
ERR_BAD_ITEM = 2
ERR_NO_DIL = 4
ERR_BAD_CASH = 5
ERR_BAD_STONE = 8
ERR_MAX_SOCKETS = 9
FORTIFY_FAIL = 10

# S->C 0x5320002 result codes (FUN_006ff240 jump table 0x6ff770)
REM_NO_ITEM = 1
REM_NO_SOCKETS = 2
REM_BAD_SLOT = 3
REM_EMPTY_SLOT = 4
REM_BAD_CASH = 6
REM_BAD_MAT = 7
REM_ABNORMAL = 10
REMOVE_FAIL = 11

# Backwards-compatible alias (tests / callers checking generic failure)
FAILED = FORTIFY_FAIL

# Exact itemweapon.csv / itemarmor.csv Code -> itemsocket.csv column name
WEAPON_SOCKET_CAT = {
    0: "SHORT_SWORD", 1: "SWORD", 2: "LONG_SWORD", 3: "GREAT_SWORD",
    4: "SPEAR", 5: "POLEARM", 6: "MACE", 7: "GREAT_MACE",
    8: "AX", 9: "GREAT_AX", 10: "BOW", 11: "CROSS_BOW",
    12: "STAFF", 13: "WAND", 14: "SHIELD",
    17: "TWIN_SWORD", 18: "BLOODWHIP", 20: "GAUNTLET", 21: "GUARDARM", 22: "ALOKEN_SPEAR",
    23: "DUALBLADE", 24: "SCYTHE", 25: "ORB", 26: "GREAT_FALCHION", 27: "KATAR", 28: "SEALFORCE",
}
ARMOR_SOCKET_CAT = {
    0: "HELMET", 1: "COAT", 2: "PANTS", 3: "BOOTS", 4: "GLOVES",
}

_t = None


def tables():
    global _t
    if _t is None:
        def rows(fn):
            with open(os.path.join(I.SHARE, "item", fn), newline="", encoding="latin-1") as f:
                return list(csv.reader(f))
        add, rem, fits = {}, {}, {}
        for dst, fn in ((add, "itemaddsocket.csv"), (rem, "itemdelstone.csv")):
            r = rows(fn)
            h = r[0]
            for row in r[1:]:
                if row and row[0].strip().isdigit():
                    dst[int(row[0])] = {
                        h[k]: int(v) for k, v in enumerate(row)
                        if k and v.strip().lstrip("-").isdigit()
                    }
        r = rows("itemsocket.csv")
        cats = r[1][2:]
        for row in r[2:]:
            if row and row[0].strip().isdigit():
                fits[int(row[0])] = {c for c, v in zip(cats, row[2:]) if v.strip() == "1"}
        _t = dict(add=add, rem=rem, fits=fits)
    return _t


def socket_category(it):
    """itemsocket.csv column name for a weapon/armor metadata entry, or None."""
    if not it:
        return None
    if it["kind"] == "weapon":
        return WEAPON_SOCKET_CAT.get(it["code"])
    if it["kind"] == "armor":
        return ARMOR_SOCKET_CAT.get(it["code"])
    return None


def is_stone(it):
    """itemetc Type 1 Code 0 (0x100): Socket Stone."""
    return bool(it) and it["kind"] == "etc" and it["type"] == 1 and it["code"] == 0


def is_argate(it):
    """itemetc Type 1 Code 1 (0x101): Copper/Gold/Silver Argate."""
    return bool(it) and it["kind"] == "etc" and it["type"] == 1 and it["code"] == 1


def is_fortify_booster(it):
    """itemcash Type 1 Code 2 (0x102): Soul of Alchemist (+Deka_Rate on socket fortify, 0x790660)."""
    return bool(it) and it["kind"] in ("cash", "etc") and it["type"] == 1 and it["code"] == 2


def is_remove_booster(it):
    """itemcash Type 1 Code 11 (0x10b): Gemcraft Booster / Breath of a Mason (+Deka_Rate on stone removal)."""
    return bool(it) and it["kind"] in ("cash", "etc") and it["type"] == 1 and it["code"] == 11


def stone_fits(stone_idx, target_meta):
    """Whether socket stone `stone_idx` can be mounted on an item with metadata `target_meta`."""
    cat = socket_category(target_meta)
    if not cat:
        return False
    allowed = tables()["fits"].get(stone_idx)
    return bool(allowed and cat in allowed)


def can_add_socket(meta, cur_sockets):
    """Matches client 0x7905b0 / 0x65a6c0: Wear : Drop Socket (cur_sockets+1)EA Rate != 0."""
    if not meta or meta["kind"] not in ("weapon", "armor"):
        return False
    if cur_sockets < 0 or cur_sockets >= MAX_SOCKETS:
        return False
    rates = meta.get("socket_rates", (0, 0, 0, 0))
    return bool(rates[cur_sockets])


def row_for(table, meta):
    t = tables()[table]
    lv = min(max(0, meta.get("reqlv", 0)), max(t))
    return t.get(lv) or {}


def cost(table, meta, opt_count=0):
    """(DIL, base success %) matching client 0x4784d0 / 0x4778b0 / 0x722200 / 0x722b00 / 0x7005a0."""
    row = row_for(table, meta)
    rk = OPT_TO_RANK[min(4, max(0, int(opt_count)))]
    dil = row.get(rk) if table == "add" else row.get(rk + "_DIL")
    return int(dil or 0), int(row.get(rk + "_Rate", 100))


def _consume(bag, entry):
    if entry[1].get("c", 0) > 1:
        entry[1]["c"] -= 1
    else:
        bag.remove(entry)


class SocketMixin:
    MOD_HANDLERS = {0x51e0001: "on_socket_add", 0x51e0003: "on_socket_close",
                    0x5320001: "on_stone_remove", 0x5320003: "on_stone_close"}

    def open_socket(self, npc_oid):
        self.send(0x51e0000, struct.pack("<I", npc_oid) + bytes(12))

    def open_stone_removal(self, npc_oid):
        self.send(0x5320000, struct.pack("<I", npc_oid) + bytes(12))

    async def on_socket_close(self, p, f8):
        self.send(0x51e0004, bytes(16))

    async def on_stone_close(self, p, f8):
        self.send(0x5320004, bytes(16))

    def _entry(self, bag, raw3):
        if len(raw3) < 3:
            return None
        pos = self.bag_pos(raw3)
        return bag.at(pos) if pos is not None else None

    def _finish(self, msg, result):
        self.send(msg, bytes([result]) + bytes(15))
        self.save()

    async def on_socket_add(self, p, f8):
        ch = self.ch
        if not ch:
            return
        if len(p) < 0x1b:
            return self._finish(0x51e0002, ERR_NO_ITEM)
        T = I.table().items
        bag = self.bag()
        e_it = self._entry(bag, p[0x18:0x1b])
        if not e_it:
            return self._finish(0x51e0002, ERR_NO_ITEM)
        it = T.get(e_it[1]["i"])
        if not it or it["kind"] not in ("weapon", "armor"):
            return self._finish(0x51e0002, ERR_BAD_ITEM)
        held = e_it[1].setdefault("s", [])
        if not can_add_socket(it, len(held)):
            err = ERR_MAX_SOCKETS if len(held) > 0 else ERR_BAD_ITEM
            return self._finish(0x51e0002, err)

        # Optional bonus Socket Stones (0..5)
        n = min(5, p[0x13])
        stones = []
        seen_pos = {e_it[0]}
        for k in range(n):
            e = self._entry(bag, p[4 + 3 * k: 7 + 3 * k])
            if not e or e[0] in seen_pos or not is_stone(T.get(e[1]["i"])):
                return self._finish(0x51e0002, ERR_BAD_STONE)
            seen_pos.add(e[0])
            stones.append(e)

        # Optional Deka cash booster (Soul of Alchemist, Type 1 Code 2)
        extra = None
        if p[0x14]:
            extra = self._entry(bag, p[0x15:0x18])
            if not extra or extra[0] in seen_pos or not is_fortify_booster(T.get(extra[1]["i"])):
                return self._finish(0x51e0002, ERR_BAD_CASH)

        opt_cnt = len(e_it[1].get("o", []))
        dil, base_rate = cost("add", it, opt_cnt)
        if ch.get("money", 0) < dil:
            return self._finish(0x51e0002, ERR_NO_DIL)

        row = row_for("add", it)
        stone_bonus = int(row.get("SocketStone_Rate", 5)) * len(stones)
        deka_bonus = percent(T.get(extra[1]["i"])["name"], int(row.get("Deka_Rate", 18))) if extra else 0
        rate = min(100, base_rate + stone_bonus + deka_bonus)

        ch["money"] -= dil
        for e in stones:
            _consume(bag, e)
        if extra:
            _consume(bag, extra)

        ok = rate >= 100 or random.uniform(0, 100) < rate
        if ok:
            held.append(0)
        elif held:
            held.pop()

        log.info("%s socket fortify %s (opts=%d, stones=%d, boost=%d): %d%% -> %s, sockets=%s",
                 ch["name"], it["name"], opt_cnt, len(stones), deka_bonus, rate,
                 "ok" if ok else "failed", held)
        # Client 0x7218a0 updates item sockets (0x827c90 / 0x827b80) AND deducts DIL + consumes
        # stones & booster (0x827bc0) on BOTH case 0 (OK) and case 10 (FORTIFY_FAIL).
        self._finish(0x51e0002, OK if ok else FORTIFY_FAIL)

    async def on_stone_remove(self, p, f8):
        ch = self.ch
        if not ch:
            return
        if len(p) < 0x18:
            return self._finish(0x5320002, REM_NO_ITEM)
        T = I.table().items
        bag = self.bag()
        e_it = self._entry(bag, p[0x15:0x18])
        if not e_it:
            return self._finish(0x5320002, REM_NO_ITEM)
        it = T.get(e_it[1]["i"])
        if not it or it["kind"] not in ("weapon", "armor"):
            return self._finish(0x5320002, REM_ABNORMAL)
        held = e_it[1].setdefault("s", [])
        if not held:
            return self._finish(0x5320002, REM_NO_SOCKETS)
        slot_idx = p[0x0f]
        if slot_idx >= len(held):
            return self._finish(0x5320002, REM_BAD_SLOT)
        if held[slot_idx] == 0:
            return self._finish(0x5320002, REM_EMPTY_SLOT)

        # Optional materials (0..5): Argates (+6%) or Socket Stones (+3%)
        n = min(5, p[0x10])
        mats = []
        agates = 0
        stones = 0
        seen_pos = {e_it[0]}
        for k in range(n):
            e = self._entry(bag, p[3 * k: 3 * k + 3])
            meta = e and T.get(e[1]["i"])
            if not e or e[0] in seen_pos or not (is_argate(meta) or is_stone(meta)):
                return self._finish(0x5320002, REM_BAD_MAT)
            seen_pos.add(e[0])
            mats.append(e)
            if is_argate(meta):
                agates += 1
            else:
                stones += 1

        # Optional Deka cash booster (Gemcraft Booster, Type 1 Code 11)
        extra = None
        if p[0x11]:
            extra = self._entry(bag, p[0x12:0x15])
            if not extra or extra[0] in seen_pos or not is_remove_booster(T.get(extra[1]["i"])):
                return self._finish(0x5320002, REM_BAD_CASH)

        opt_cnt = len(e_it[1].get("o", []))
        dil, base_rate = cost("rem", it, opt_cnt)
        if ch.get("money", 0) < dil:
            return self._finish(0x5320002, REM_ABNORMAL)

        row = row_for("rem", it)
        mat_bonus = agates * int(row.get("Agate_Rate", 6)) + stones * int(row.get("SocketStone_Rate", 3))
        deka_bonus = percent(T.get(extra[1]["i"])["name"], int(row.get("Deka_Rate", 70))) if extra else 0
        rate = min(100, base_rate + mat_bonus + deka_bonus)

        ch["money"] -= dil
        for e in mats:
            _consume(bag, e)
        if extra:
            _consume(bag, extra)

        ok = rate >= 100 or random.uniform(0, 100) < rate
        if ok:
            # Matches client 0x826d50: clears the stone in slot_idx, keeping the empty socket
            held[slot_idx] = 0
        else:
            # Matches client 0x826b50: removes slot_idx, shifts later stones left, decrements count
            del held[slot_idx]

        log.info("%s stone removal %s slot=%d (agates=%d, stones=%d, boost=%d): %d%% -> %s, sockets=%s",
                 ch["name"], it["name"], slot_idx, agates, stones, deka_bonus, rate,
                 "ok" if ok else "failed", held)
        # Client 0x6ff240 updates item (0x826d50 / 0x826b50) AND deducts DIL + consumes mats/booster
        # (0x826c60) on BOTH case 0 (OK) and case 11 (REMOVE_FAIL).
        self._finish(0x5320002, OK if ok else REMOVE_FAIL)
