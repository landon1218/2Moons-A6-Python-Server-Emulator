"""Inventory / equipment / cursor handlers (GameSession mixin).

The client uses a cursor model: every move is "pick X" with the cursor either empty (take X into the cursor) or holding an
item (put it at X, swapping with what was there). Each request takes the client's global wait lock (DAT_00b5cf70) and only
the reply releases it -- an unanswered request froze the inventory window (could not close it, unequip or switch weapon sets).
The client performs the swap itself on result 0, so the server mirrors the same logic in ch["bag"], ch["suit"], ch["cursor"].

  C->S 0x5000000 CQPick_Inven  +0 pos struct (3 bytes), +4 u16 stack count, +6 u8 1=whole item / 0=split stack
       S->C 0x5000001 SA_Change +0 u8 result (0 ok), +1 u8 kind (5 = stack split)
  C->S 0x50c0000 CQPick_Suit   +0 u32 suit position        S->C 0x50c0001 +0 u8 result
  C->S 0x50c0002 CQSwap_Weapon (no payload)                 S->C 0x50c0003 +0 u8 ?, +1 u8 result
  C->S 0x5020001 CQDrop_Item   +0 u32, +4 u16 (ground pos)  S->C 0x5020002 +0 u8 result
  C->S 0x5020003 CQPick_Item   +0 u32 ground id, +4 u8      S->C 0x5020004 +0 raw item(0x24), +0x24 12 bytes,
                                                                   +0x30 u8 0=cursor 1=auto-bag, +0x31 u8 result
  C->S 0x5030000 CQDrop_Money  +0 u32, +4 u16, +8 u32 amount  S->C 0x5030001 +0 u32 DIL LEFT (the client sets it), +4 u8 result
  C->S 0x5030003 CQPick_Money  +0 u32 ground id             S->C 0x5030004 +0 u32 amount, +4 u8 result
(payload offsets; see PROTOCOL.md "Items" and re/specs/inventory.md, drops.md)
"""
import logging, os, struct, time
from . import conditions as CO
from . import items as I
from . import party as PA

log = logging.getLogger("inv")

# SA_Pick 0x5020004 result codes (jump table 0x75a784 -> string table 110 = stringtable_message.txt):
#   0 " has been acquired."  1 "cannot pick up items when dead"  2 "Item does not exist."
#   3 "Item has been appointed to another user."  4 / 7 "Inventory is full."  5 silent  6 / 9 / 8 other (70.x strings)
PICK_OK, PICK_DEAD, PICK_GONE, PICK_OWNED, PICK_FULL = 0, 1, 2, 3, 4
# SA_Pick money 0x5030004: 0 "DIL acquired", 1 dead, 2 "DIL doesn't exist", 3 owned by another user (codes 15..18)
MONEY_GONE = 2

# Client auto-place (0x827870) tries the equipment first: it walks the suit slots in this order and takes the
# first one that is enabled, empty, wearable (0x647e40) and accepts the item (per-slot vt+0xc). Slots 13-18 are
# disabled for it (second weapon set, potion quick slots, cash hat). Item class = Type (+4) and Type<<8|Code (+8).
AUTO_EQUIP_ORDER = list(range(0, 13)) + [19, 20]
# Client Suit::CreateSlot (0x63ab80) + itemarmor.csv:
#   8 = 0x500 Helmet, 9 = 0x501 Armor, 10 = 0x502 Pants, 11 = 0x504 Gloves, 12 = 0x503 Boots
ARMOR_SLOT = {0x500: 8, 0x501: 9, 0x502: 10, 0x504: 11, 0x503: 12}
BELT_CLASSES = (0x001, 0x002, 0x003, 0x00c, 0x011, 0x012, 0x800, 0x900)  # 0x654e10
_ONE_HAND = (0x401, 0x406, 0x408, 0x40e)     # sword, club, axe, shield: may be paired (0x648210)


def _pair_half(a, b):
    # A11 types (re/patches/new_classes.py HAND_PAIR): spear only with guardarm, guardarm with spear / short sword
    if a == 0x416:
        return b == 0x415
    if a == 0x415:
        return b in (0x416, 0x400)
    if 0x417 <= a <= 0x41c:                     # dual blades, scythe, orb, great falchion, katar, sealforce: alone
        return False
    if a == 0x400 and b == 0x415:
        return True
    if a in (0x401, 0x406, 0x408, 0x40e):
        return b in _ONE_HAND
    if a in (0x40a, 0x40f):
        return {0x40a: 0x40f, 0x40f: 0x40a}[a] == b
    if a in (0x40b, 0x410):
        return {0x40b: 0x410, 0x410: 0x40b}[a] == b
    return a not in (0x400, 0x402, 0x403, 0x404, 0x405, 0x407, 0x409, 0x40c, 0x40d, 0x411, 0x412, 0x413, 0x414)


def dual_ok(a, b):
    """0x6477c0: two weapon classes may share the hands only if each accepts the other."""
    return _pair_half(a, b) and _pair_half(b, a)

# weapon set 2 positions (swapped with 4 / 5 by CQSwap_Weapon); confirmed in re/specs/inventory.md
SWAP_PAIRS = ((4, 13), (5, 14))


def stow_cursor(ch):
    """The client logs in with an empty cursor: what it still held at logout goes back into the bag, else into the stash.  With both
    full it waits in ch["left_over"] for the next login; before 1.4.2 it was gone.  Returns what was put away: [(item, "bag" / "stash")]."""
    wait, put, left = ch.pop("left_over", []) + ([ch["cursor"]] if ch.get("cursor") else []), [], []
    ch["cursor"] = None
    end = I.Storage.PAGES * I.Storage.W * I.Storage.H; lost = [it for p, it in ch.get("storage", []) if p >= end]     # the tab nobody can open
    if lost: ch["storage"] = [e for e in ch["storage"] if e[0] < end]
    bag, stash = ("bag", I.Bag), ("stash", I.Storage)
    for n, it in enumerate(lost + wait):
        where = next((w for w, grid in ((stash, bag) if n < len(lost) else (bag, stash)) if grid(ch).add(it) is not None), None)
        put.append((it, where)) if where else left.append(it)
    if left:
        ch["left_over"] = left
        log.warning("%s: no room for %s, kept for the next login", ch.get("name"), ", ".join(I.name(i) for i in left))
    return put


class InventoryMixin:
    MOD_HANDLERS = {0x5000000: "on_pick_inven", 0x50c0000: "on_pick_suit", 0x50c0002: "on_swap_weapon",
                    0x5020001: "on_drop_item", 0x5020003: "on_pick_item", 0x5030000: "on_drop_money",
                    0x5030003: "on_pick_money", 0x5000002: "on_use_item", 0x50b0001: "on_storage_change",
                    0x50b0003: "on_storage_save_money", 0x50b0005: "on_storage_load_money", 0x50b0007: "on_storage_close"}
    MOD_NAMES = {0x5000000: "CQ_PICK_INVEN", 0x5000001: "SA_BAG_CHANGE", 0x50c0000: "CQ_PICK_SUIT",
                 0x50c0001: "SA_SUIT_CHANGE", 0x50c0002: "CQ_SWAP_WEAPON", 0x50c0003: "SA_SWAP_WEAPON",
                 0x5020001: "CQ_DROP_ITEM", 0x5020002: "SA_DROP_ITEM", 0x5020003: "CQ_PICK_ITEM",
                 0x5020004: "SA_PICK_ITEM", 0x5030000: "CQ_DROP_MONEY", 0x5030001: "SA_DROP_MONEY",
                 0x5030003: "CQ_PICK_MONEY", 0x5000002: "CQ_USE_ITEM", 0x5000003: "SA_USE_ITEM", 0x5030004: "SA_PICK_MONEY", 0x5020000: "GROUND_ITEM",
                 0x5030002: "GROUND_MONEY", 0x2040002: "PC_BAG", 0x2040003: "PC_STORAGE", 0x50b0000: "STORAGE_OPEN",
                 0x50b0001: "CQ_STORAGE_CHANGE", 0x50b0002: "SA_STORAGE_CHANGE", 0x50b0003: "CQ_STORAGE_SAVEMONEY",
                 0x50b0004: "SA_STORAGE_SAVEMONEY", 0x50b0005: "CQ_STORAGE_LOADMONEY", 0x50b0006: "SA_STORAGE_LOADMONEY",
                 0x50b0007: "CQ_STORAGE_CLOSE", 0x50b0008: "SA_STORAGE_CLOSE"}

    # ---------- helpers ----------
    def bag(self):
        return I.Bag(self.ch)

    def suit_get(self, pos):
        for e in self.ch["suit"]:
            if e[0] == pos:
                return e
        return None

    def bag_pos(self, p):
        """The 3-byte position struct of CQPick_Inven = {u8 bag, u8 x, u8 y} (live: sword put at bag 0 x 5 y 0 ->
        00 05 00); for a placement it is the top-left (anchor) cell of the cursor item."""
        b, x, y = p[0], p[1], p[2]
        if b >= I.BAGS or x >= I.BAG_W or y >= I.BAG_H:
            return None
        return I.pos_join(b, x, y)

    def save(self):
        self.server.db.save_char(self.ch)

    # ---------- bag ----------
    async def on_pick_inven(self, p, f8):
        ch = self.ch
        if not ch:
            return
        cnt, whole = struct.unpack_from("<HB", p, 4)
        pos = self.bag_pos(p)
        log.info("%s CQPick_Inven raw=%s pos=%s count=%d whole=%d cursor=%s", ch["name"], p[:8].hex(), pos, cnt, whole,
                 ch.get("cursor") and I.name(ch["cursor"]))
        ok, kind = self._bag_pick(pos, cnt, whole)
        self.send(0x5000001, bytes([0 if ok else 1, kind]) + bytes(14))
        if ok:
            self.save()

    def _bag_pick(self, pos, cnt, whole, bag=None):
        is_main_bag = bag is None
        ch, bag = self.ch, bag or self.bag()
        if pos is None:
            return False, 0
        cur = ch.get("cursor")
        if cur is None:
            e = bag.at(pos)
            if not e:
                return False, 0
            if not whole and e[1].get("c") and 0 < cnt < e[1]["c"]:
                e[1]["c"] -= cnt
                ch["cursor"] = dict(e[1], c=cnt)
                return True, 5
            bag.remove(e)
            ch["cursor"] = e[1]
            return True, 0
        hits = bag.overlaps(pos, cur)
        if hits is None:
            return False, 0
        if not hits:
            bag.entries.append([pos, cur]); ch["cursor"] = None
            return True, 0
        if len(hits) == 1:
            e = hits[0]
            e[1] = I.norm(e[1]); cur = I.norm(cur)
            # Two piles of the same thing become one, socket stones too (a11ui/stacks.cpp: the client alone never put stones together,
            # and in the stash no piles at all)
            if e[1]["i"] == cur["i"] and cur.get("c") and e[1].get("c") and I.max_stack(cur) > 1:
                n = max(0, min(I.max_stack(cur) - e[1]["c"], cur["c"]))
                e[1]["c"] += n; cur["c"] -= n
                if cur["c"] <= 0:
                    ch["cursor"] = None
                return True, 0
            # Client Package::CheckPut (0x639930) + JoinItem (0x639ba0) + Bag::Change (0x617ea0):
            # dropping a Socket Stone (0x100) onto an item in the inventory bag mounts it into the
            # first empty socket (0) if itemsocket.csv allows it, and NEVER swaps it with another item.  In the stash
            # (Storage::Change 0x616380) nothing happens at all.
            from . import socketing as SK
            T = I.table().items
            if SK.is_stone(T.get(cur["i"])):
                if is_main_bag:
                    held = e[1].get("s") or []
                    if 0 in held and SK.stone_fits(cur["i"], T.get(e[1]["i"])):
                        held[held.index(0)] = cur["i"]
                        if (cur.get("c") or 1) > 1: cur["c"] -= 1             # one of the pile; the others stay on the cursor (a11ui/stacks.cpp)
                        else: ch["cursor"] = None
                        log.info("%s mounted %s into %s -> sockets=%s",
                                 ch["name"], I.name(cur), I.name(e[1]), held)
                        return True, 0
                return False, 0
            bag.remove(e)
            bag.entries.append([pos, cur]); ch["cursor"] = e[1]
            return True, 0
        return False, 0

    # ---------- NPC storage (warehouse, npc.csv JobType 3) ----------
    # Group 0x50b (handler 0x757b20, window 'show_storagewnd'). Every request takes the client's wait lock and
    # its reply's +0 u8 result releases it; on 0 the client applies the change itself (cursor<->grid move,
    # 0x829730 / 0x8296d0 for the DIL), so the server only keeps the same model and refuses what does not fit.
    def open_storage(self):
        self.storage_open = True
        self.send(0x50b0000, bytes(16))
        self.quick_store_hint()

    async def on_storage_change(self, p, f8):
        """0x50b0001 CQ_Change (0x757dd0): +0 {u8 page, u8 x, u8 y}; picks the item there onto the cursor or
        drops the cursor item there (swap/merge like the bag). Reply 0x50b0002 (0x757520) +0 u8 result."""
        if not self.ch:
            return
        b, x, y = p[0], p[1], p[2]
        st = I.Storage(self.ch)
        pos = st.pos_join(b, x, y) if b < st.PAGES and x < st.W and y < st.H else None
        ok = getattr(self, "storage_open", False) and pos is not None
        cur = self.ch.get("cursor")
        if ok and cur:
            from . import pets
            ci = I.norm(cur)["i"]
            if ci in pets.AWAKE or ci in pets.ASLEEP:
                self.sys_msg("You cannot store a hatched pet in a stash.")
                ok = False
        if ok:
            ok, _ = self._bag_pick(pos, 0, 1, st)
        log.info("%s storage change page=%d x=%d y=%d -> %s", self.ch["name"], b, x, y, ok)
        self.send(0x50b0002, bytes([0 if ok else 1]) + bytes(15))
        if ok:
            self.save()
            if hasattr(self, "quest_sync_items"):
                self.quest_sync_items()

    def _storage_money(self, p, deposit):
        amt = struct.unpack_from("<I", p, 0)[0]
        ch = self.ch
        src, dst = ("money", "storage_money") if deposit else ("storage_money", "money")
        from .pcdata import MAX_MONEY
        # 0x757240 / 0x756fc0: 0 ok, 1 "Failed to ..", deposit 2 "Not enough DIL to deposit", 3 "Maximum amount ..", withdraw 2 "cannot be more than 1,000,000,000 DIL"
        ok, why = getattr(self, "storage_open", False) and 0 < amt <= ch.get(src, 0), 1
        if ok and ch.get(dst, 0) + amt > MAX_MONEY: ok, why = False, 3 if deposit else 2      # the rest would be cut off at the next login
        elif not ok and deposit and amt > ch.get(src, 0): why = 2
        if ok:
            ch[src] -= amt
            ch[dst] = ch.get(dst, 0) + amt
            self.save()
        log.info("%s storage %s %d -> %s (bag %d, storage %d)", ch["name"], "save" if deposit else "load", amt, ok,
                 ch.get("money", 0), ch.get("storage_money", 0))
        return bytes([0 if ok else why]) + bytes(15)

    async def on_storage_save_money(self, p, f8):
        """0x50b0003 CQ_SaveMoney (0x7582a0): +0 u32 DIL into the warehouse. Reply 0x50b0004 (0x757240) +0 u8."""
        if self.ch:
            self.send(0x50b0004, self._storage_money(p, True))

    async def on_storage_load_money(self, p, f8):
        """0x50b0005 CQ_LOADMONEY (0x757e90): +0 u32 DIL out of the warehouse. Reply 0x50b0006 (0x756fc0)."""
        if self.ch:
            self.send(0x50b0006, self._storage_money(p, False))

    async def on_storage_close(self, p, f8):
        """0x50b0007 CQ_Close (0x757f30): reply 0x50b0008 (0x756f60) closes the window and frees the lock."""
        self.storage_open = False
        self.send(0x50b0008, bytes(16))

    # ---------- use (potions, scrolls) ----------
    # One rest for everything that heals (potion_ids).  The client's own item cooldown starts with 0x5020006; a11ui/cooldown.cpp
    # draws it on the potions of the bag and the belt and uses none of them until it is over.
    POTION_COOLDOWN = 1.0

    def rest_potions(self, now):
        """A potion was drunk.  S->C 0x5020006 (client 0x75abc0): +0 u32 ms, +4 u8 group (0 = Health / Mana potions)."""
        self._potion_ready = now + self.POTION_COOLDOWN
        self.send(0x5020006, struct.pack("<IB", int(self.POTION_COOLDOWN * 1000), 0) + bytes(11))

    def send_potion_ids(self):
        """S->C 0x50f0027 {u16 n, n x u16 item, ascending}: what rests with the potions (a11ui/cooldown.cpp)."""
        ids = I.potion_ids()
        self.send(0x50f0027, struct.pack("<H%dH" % len(ids), len(ids), *ids))

    USE_FAIL = 1        # any non-zero result just releases the client's wait lock ('=' prints a message)

    async def on_use_item(self, p, f8):
        """C->S 0x5000002 CQUse_Item (builder 0x78fe70, right click / hotbar): +0 pos struct {u8 bag, u8 x, u8 y}.
        S->C 0x5000003 SA_Use (handler 0x75b7c0): +0 u8 result. On 0 the client takes one off the stack itself
        (removing the item at 0), plays the use sound and releases its wait lock (DAT_00b5cf70)."""
        ch = self.ch
        if not ch:
            return
        pos = self.bag_pos(p)
        e = self.bag().at(pos) if pos is not None else None
        it = e and I.table().get(e[1]["i"])
        self._use_entry, self._after_use = e, None
        from . import clickuse
        if it and clickuse.wearable(it) and not self.dead:                       # gear: a click puts it on
            self.send(0x5000003, bytes([self.USE_FAIL]) + bytes(15))            # (nothing is used up; this frees the client's wait lock)
            ok = clickuse.wear(self, e, it)
            log.info("%s CQUse_Item raw=%s -> %s %s", ch["name"], p[:4].hex(), it["name"], "put on" if ok else "not put on")
            return
        ok = bool(it) and not self.dead and not (self.statuses and CO.handless(self)) and self._level_ok(it) and self._use_effect(it)
        log.info("%s CQUse_Item raw=%s -> %s %s", ch["name"], p[:4].hex(), it and it["name"], "ok" if ok else "refused")
        self.send(0x5000003, bytes([0 if ok else self.USE_FAIL]) + bytes(15))
        if not ok:
            if it and not self.dead:
                clickuse.hint(self, it)
            return
        if e[1].get("c") and e[1]["c"] > 1:
            e[1]["c"] -= 1
        elif e in self.bag().entries:
            self.bag().remove(e)
        self.save()
        if self._after_use:
            self._after_use()
            self._after_use = None

    def _level_ok(self, it):
        """The "Required Level" of the tooltip.  The client does not check it for a right click.  Skill books ask for the
        level of their skill instead (_learn_from_book)."""
        if it["reqlv"] <= self.ch["level"] or (it["type"], it["code"]) == (3, 2):
            return True
        self.sys_msg("%s requires level %d." % (it["name"], it["reqlv"]))
        return False

    def _use_effect(self, it):
        """itemetc.csv: Quality 37/38 = potions (Code 1 HP, 2 MP, Value = amount restored);
        Type 3 Code 0 = scrolls (Value 0 = return point, else arrange/location.csv index)."""
        ch, now = self.ch, time.monotonic()
        from . import a11items
        done = a11items.use(self, getattr(self, "_use_entry", None), it)
        if done is not None:
            return done
        if it["kind"] == "etc" and it["code"] in (1, 2) and it["value"] > 0 and it["type"] == 0:
            key = "hp" if it["code"] == 1 else "mp"
            top = self.max_hp() if key == "hp" else self.max_mp()
            if ch[key] >= top or now < getattr(self, "_potion_ready", 0.0):
                return False
            self.rest_potions(now)
            ch[key] = min(top, ch[key] + it["value"])
            self.send_points()
            if hasattr(self, "play_model_effect"):
                self.play_model_effect(39, 21 if key == "hp" else 31)
            return True
        if it["kind"] == "etc" and it["type"] == 3 and it["code"] == 0:
            from . import pcdata
            loc = pcdata.tables().locations.get(it["value"]) if it["value"] else None
            if loc:
                self.warp(loc["map"], loc["x"], loc["y"])
            else:
                self.warp(ch.get("rmap", 0), ch.get("rx", 232), ch.get("ry", 158))
            return True
        if it["kind"] == "etc" and it["type"] == 3 and it["code"] == 2:
            return self._learn_from_book(it)
        if it["kind"] == "etc" and it["type"] == 7 and getattr(self, "_use_entry", None):
            return self.server.siege.place(self, self._use_entry[1]["i"])        # a guard for Genoa Castle (siege.py)
        if it["type"] == 3 and it["code"] == 4:
            # Portal Scroll: remember this spot (the town's Return Portal NPC, job 16, brings you back) and go to
            # the Return Portal of your return town (arrange/portallocation.csv)
            from .gamedata import data
            if ch["map"] == ch.get("rmap", 0):
                return False
            ch["portal_back"] = [ch["map"], int(self.pos[0]), int(self.pos[1])]
            ch.pop("portal_back_until", None)            # single-use return (world.portal_return_target)
            spot = data().portal_location(ch.get("rmap", 0))
            self.warp(*(spot or (ch.get("rmap", 0), ch.get("rx", 232), ch.get("ry", 158))))
            return True
        if it["kind"] == "etc" and it["type"] == 0 and it["code"] in (12, 19):
            return self._use_itemstatus(it)
        if it["kind"] == "etc" and it["type"] == 9:
            return self._use_ornament(it)
        if it["kind"] == "cash":
            return self.use_cash(self._use_entry, it)        # cashitems.CashItemMixin
        return False

    def _use_ornament(self, it):
        """Ornament items (itemetc Type 9, creature/ornament.csv: Santa Girl 3193 = 15 s): the item becomes a
        decoration at the user's feet for KeepEffectTime seconds.  S->C 0x52f0002 (client 0x538d90 "New Enter :
        Ornament Item"): +0 u32 oid, +4 owner name[25], +0x1e u16 x*128, +0x20 u16 y*128, +0x22 u16 0,
        +0x24 u16 item index, +0x28 u32 created tick; 0x52f0003 {u32 oid} removes it (DAT_00b5cd1c vt+8)."""
        import asyncio
        from .gamedata import SHARE
        from .net import now_ms
        from . import pcdata
        keep = 0
        try:
            for r in open(os.path.join(SHARE, "creature", "ornament.csv"), encoding="latin-1"):
                f = r.strip().split(",")
                if f and f[0] == str(it["idx"]) and len(f) > 2:
                    keep = int(f[2])
        except (OSError, ValueError):
            pass
        if not keep:
            # 0x52f0002 for an item without a row ("pFlyWeight == NULL") kills every client that sees it
            log.error("ornament %d %s has no row in creature/ornament.csv", it["idx"], it["name"])
            return False
        srv, ch = self.server, self.ch
        oid = srv.new_oid()
        x, y = self.pos
        name = pcdata.session_name(self).encode("latin-1", "replace")[:24]
        body = bytearray(0x2c)
        struct.pack_into("<I", body, 0, oid)
        body[4:4 + len(name)] = name
        struct.pack_into("<HHHH", body, 0x1e, int(x * 128) & 0xFFFF, int(y * 128) & 0xFFFF, 0, it["idx"])
        struct.pack_into("<I", body, 0x28, now_ms() & 0xFFFFFFFF)
        mp_id = ch["map"]
        srv.broadcast(mp_id, 0x52f0002, bytes(body), x, y)
        asyncio.get_event_loop().call_later(keep, lambda: srv.broadcast(mp_id, 0x52f0003, struct.pack("<I", oid)))
        log.info("%s placed ornament %s (oid %x) for %ds", ch["name"], it["name"], oid, keep)
        return True

    def _use_itemstatus(self, it):
        """Consumables driven by item/itemstatus.csv (row = itemetc Value): fish and food (Code 12) restore
        Hp/Mp flat + HPRatio/MPRatio %, baits (Code 19) and some food start StatusIndex for LifeTime ms
        (baits: RATING_FISHING_CASTING_ADD, read by fishing.py)."""
        row = I.item_status(it["value"])
        if not row:
            return False
        ch, now = self.ch, time.monotonic()
        heals = row["hp"] or row["mp"] or row["hp_pct"] or row["mp_pct"]
        from . import itembuffs
        if heals:
            if now < getattr(self, "_potion_ready", 0.0):
                return False
            mh, mm = self.max_hp(), self.max_mp()
            if ch["hp"] >= mh and ch["mp"] >= mm and not row["status"]:
                return False
            self.rest_potions(now)
            dh = row["hp"] + mh * row["hp_pct"] // 100
            dm = row["mp"] + mm * row["mp_pct"] // 100
            CO.heal(self, dh, dm)
            self.send_points()
            if hasattr(self, "play_model_effect"):
                if dh > 0:
                    self.play_model_effect(39, 21)
                if dm > 0:
                    self.play_model_effect(39, 31)
        if row["status"]:
            if not itembuffs.start(self, it, row) and not heals:
                return False
            self._provoke(self.mod("AI_PROVOKE"))
        return True                     # the client prints NotifyMessage itself

    def _provoke(self, n):
        """Steamed Bass (status option AI_PROVOKE n): the n nearest monsters in sight turn on the player."""
        mp = self.server.maps.get(self.ch["map"]) if n > 0 else None
        mons = [m for m in (mp.monsters.values() if mp else ()) if not m.dead and m.target is None and self.dist(m.x, m.y) <= 20]
        for m in sorted(mons, key=lambda m: self.dist(m.x, m.y))[:n]:
            m.target, m.dest, m.moving, m.next_atk = self.ch["id"], None, False, time.monotonic() + 0.8

    def _learn_from_book(self, it):
        """Skill book (itemetc Type 3 Code 2, Value = skill index; sold by the skill masters, shops 8-11/22/25):
        teaches the skill at level 1.  Same rules as a new skill in the skill window (world.on_skill_levelup):
        own class, PC level, prerequisite skills, level-1 SP (the client deducts that SP itself on 0x5150001)."""
        from .skills import skills
        from . import pcdata
        ch = self.ch
        sk = skills().by_idx.get(it["value"])
        pcdata.ensure_char(ch)
        row = sk.levels.get(1) if sk else None
        known = {s[0]: s[1] for s in ch.get("skills", [])}
        err = None
        if not sk or not row:
            err = "no such skill"
        elif sk.cls != ch["cls"]:
            err = "not your class"
        elif sk.idx in known:
            err = "already known"
        elif ch["level"] < row["pclv"]:
            err = "needs PC level %d" % row["pclv"]
        elif row["sp"] > ch.get("skillpoint", 0):
            err = "needs %d SP" % row["sp"]
        else:
            miss = [(r, l) for r, l in row.get("req", []) if known.get(r, 0) < l]
            if miss:
                req = skills().by_idx.get(miss[0][0])
                err = "needs %s lv%d" % (req.name if req and hasattr(req, "name") else miss[0][0], miss[0][1])
        if err:
            log.info("%s skill book %s refused: %s", ch["name"], it["name"], err)
            self.sys_msg("Cannot learn %s: %s." % (it["name"], err))
            return False
        ch["skills"].append([sk.idx, 1])
        ch["skill_spent"] = ch.get("skill_spent", 0) + row["sp"]
        pcdata.ensure_char(ch)
        self.send(0x5150001, struct.pack("<H", (sk.idx << 4) | 1) + bytes(14))
        log.info("%s learned %s from a skill book (%d SP), %d SP left", ch["name"], sk.file, row["sp"],
                 ch.get("skillpoint", 0))
        return True

    # ---------- suit ----------
    async def on_pick_suit(self, p, f8):
        ch = self.ch
        if not ch:
            return
        pos = struct.unpack_from("<I", p, 0)[0]
        cur = ch.get("cursor")
        e = self.suit_get(pos)
        log.info("%s CQPick_Suit raw=%s pos=%d slot=%s cursor=%s", ch["name"], p[:8].hex(), pos,
                 e and I.name(e[1]), cur and I.name(cur))
        ok = True
        if cur is None and e is None:
            ok = False
        elif cur is not None and (not self.can_wear(cur) or not self.suit_accepts(pos, cur, allow_occupied=True)):
            ok = False
        elif e is not None and hasattr(self, "mount_held") and self.mount_held(pos):
            ok = False                                                                          # it is being ridden
        elif cur is not None and e is not None and pos in (4, 5) and e[1]["i"] == cur["i"] and cur.get("c") and e[1].get("c") is not None:
            # Mirror client 0x655550: merge matching stackable ammo in hand slots.
            room = I.max_stack(cur) - e[1]["c"]
            n = min(max(0, room), cur["c"])
            e[1]["c"] += n
            cur["c"] -= n
            if cur["c"] <= 0:
                ch["cursor"] = None
        else:
            if e:
                ch["suit"].remove(e)
            if cur is not None:
                ch["suit"].append([pos, cur])
            ch["cursor"] = e[1] if e else None
        self.send(0x50c0001, bytes([0 if ok else 1]) + bytes(15))
        if ok:
            self.save()
            self.on_equipment_changed()

    async def on_swap_weapon(self, p, f8):
        ch = self.ch
        if not ch:
            return
        ch["weapon_set"] = 1 - ch.get("weapon_set", 0)
        for a, b in SWAP_PAIRS:
            ea, eb = self.suit_get(a), self.suit_get(b)
            if ea:
                ea[0] = b
            if eb:
                eb[0] = a
        log.info("%s CQSwap_Weapon raw=%s -> set %d", ch["name"], p[:8].hex(), ch["weapon_set"])
        self.send(0x50c0003, bytes([0, 0]) + bytes(14))
        self.save()
        self.on_equipment_changed()

    def on_equipment_changed(self):
        """hook: stats and equipped-item state (weapon damage is read on each swing from ch['suit'])."""
        from . import pets
        pets.on_equipment_changed(self)
        if hasattr(self, "last_mi"):
            self.last_mi = None
        if hasattr(self, "send_points") and self.ch.get("hp") is not None and (                # gear raised max HP / MP
                self.ch["hp"] > self.max_hp() or self.ch["mp"] > self.max_mp()):
            self.ch["hp"], self.ch["mp"] = min(self.ch["hp"], self.max_hp()), min(self.ch["mp"], self.max_mp())
            self.send_points()
        if hasattr(self, "broadcast_look"):
            self.broadcast_look(include_self=False)  # viewers see new gear; never clobber local PC weapon pose

    def consume_ammo(self, weapon):
        """Consume one equipped arrow/bolt for a normal ranged attack.

        S->C 0x50c0004 (handler 0x75c210) with a first u32 other than 1 calls the
        client's 0x829a20: validate the weapon/ammunition classes in either hand
        (slots 4/5), decrement the suit stack, and reload the same ammunition
        class from the bag at zero. Mirror those changes here."""
        from . import pcdata
        ammo_code = {10: 15, 11: 16}.get(weapon.get("code"))
        if ammo_code is None:
            return False
        ammo_pos, e = None, None
        for pos in (pcdata.POS_SHIELD, pcdata.POS_WEAPON):
            cand = self.suit_get(pos)
            it = cand and I.table().get(cand[1]["i"])
            if cand and it and it["type"] == 4 and it["code"] == ammo_code and cand[1].get("c", 0) >= 1:
                ammo_pos, e = pos, cand
                break
        if not e:
            return False
        e[1]["c"] -= 1
        if not e[1]["c"]:
            self.ch["suit"].remove(e)
            replacement = next((b for b in sorted(self.bag().entries, key=lambda x: x[0])
                                if (t := I.table().get(b[1]["i"])) and t["type"] == 4
                                and t["code"] == ammo_code and b[1].get("c", 0) > 0), None)
            if replacement:
                self.bag().remove(replacement)
                self.ch["suit"].append([ammo_pos, replacement[1]])
        self.send(0x50c0004, struct.pack("<I", 0) + bytes(12))
        self.save()
        return True

    # ---------- ground ----------
    async def on_drop_item(self, p, f8):
        ch = self.ch
        if not ch:
            return
        cur = ch.get("cursor")
        log.info("%s CQDrop_Item raw=%s cursor=%s", ch["name"], p[:8].hex(), cur and I.name(cur))
        if cur is None:
            self.send(0x5020002, bytes([1]) + bytes(15))
            return
        ch["cursor"] = None
        self.send(0x5020002, bytes([0]) + bytes(15))
        self.server.drop_item(ch["map"], self.pos[0], self.pos[1], cur, owner=ch["id"])
        self.save()
        if hasattr(self, "quest_sync_items"):
            self.quest_sync_items()

    async def on_pick_item(self, p, f8):
        ch = self.ch
        if not ch:
            return
        gid, flag = struct.unpack_from("<IB", p, 0)
        g = self.server.ground_get(ch["map"], gid)
        log.info("%s CQPick_Item raw=%s ground=%s", ch["name"], p[:8].hex(), g and g.get("item") and I.name(g["item"]))
        if not g or g["kind"] != "item" or self.dist(g["x"], g["y"]) > 6:
            self.send_pick_result(None, PICK_GONE)
            return
        owner = g.get("owner")
        if owner is not None and owner != ch["id"]:
            # player drop: grace period reserved for the dropper, then free-for-all
            if time.monotonic() - g.get("dropped_at", 0) < self.server.GRACE_PERIOD:
                self.send_pick_result(None, PICK_OWNED)
                return
        it = g["item"]
        if PA.take_item(self.server, self, gid, g):              # the party's loot rule
            return
        if self.give_item(it, quiet_fail=True):
            self.server.ground_remove(ch["map"], gid)
        else:
            self.send_pick_result(it, PICK_FULL)

    def send_pick_result(self, it, result, dest=1):
        """0x5020004 SA_Pick: +0 raw item, +0x24 12 bytes, +0x30 u8 destination (0 cursor, 1 auto bag), +0x31 u8 result."""
        body = (I.raw(it) if it else bytes(0x24)) + bytes(12) + bytes([dest, result])
        self.send(0x5020004, body + bytes(2))

    def item_class(self, it):
        t = I.table().get(I.norm(it)["i"])
        if not t or t["kind"] not in ("weapon", "armor", "etc", "cash"):
            return None, None
        return t["type"], (t["type"] << 8) | t["code"]

    def can_wear(self, it):
        """0x647e40: class bit (0x80000000 >> cls) of the item's Job mask, ReqLv, and weapon/armor stat requests, which the
        stats have to meet with everything that raises them (worn gear, stones, buffs)."""
        ch, t = self.ch, I.table().get(I.norm(it)["i"])
        if not t:
            return False
        bits = (t.get("job") or "").replace("-", "")
        k = ch["cls"]
        if k < 0 or k >= len(bits) or bits[k] != "1" or ch["level"] < t.get("reqlv", 0):
            return False
        have = self.stat if hasattr(self, "stat") else lambda s: ch.get(s, 0)
        return all(have(s) >= v for s, v in I.requests(t["idx"]).items())

    def suit_accepts(self, pos, it, allow_occupied=False):
        """The per-slot test of the client's suit slots (0x63ab80 + slot vt+0xc)."""
        typ, cls = self.item_class(it)
        if typ is None or (not allow_occupied and self.suit_get(pos)):
            return False
        cls_at = lambda p: self.suit_get(p) and self.item_class(self.suit_get(p)[1])[1]
        if pos in (0, 1, 2, 3):                                  # necklaces / rings / earrings (0x656630)
            return typ == 2 and not (cls == 0x205 and any(cls_at(p) == 0x205 for p in (0, 1, 2, 3) if p != pos))
        if pos in (4, 5):                                        # hands (0x6553e0)
            if typ != 4:
                return False
            other = self.suit_get(9 - pos)
            if not other:
                return cls not in (0x40f, 0x410)
            return dual_ok(cls, self.item_class(other[1])[1])
        if pos in (6, 7, 19, 20):                                # wings / mount tokens / pets (0x655710 / 0x655890)
            from . import pets
            if I.norm(it)["i"] in pets.EGGS:
                return False                                     # unhatched pet eggs must be hatched from bag, not equipped
            return typ == 6 and not (cls in (0x601, 0x604, 0x605) and any(cls_at(p) == cls for p in (6, 7, 19, 20) if p != pos))
        if pos in (13, 14):                                      # weapon set 2 (0x655030)
            return typ == 4
        if pos in (15, 16, 17):                                  # quick belt potions (0x654e10)
            return cls in BELT_CLASSES
        if pos == 18:                                            # costume (0x654c10)
            return cls == 0x50a
        return ARMOR_SLOT.get(cls) == pos

    def auto_equip_pos(self, it):
        if not self.can_wear(it):
            return None
        for pos in AUTO_EQUIP_ORDER:
            if self.suit_accepts(pos, it):
                return pos
        return None

    def place_item(self, it):
        """Put an item where the client's auto-place (0x827870, also used by a shop purchase 0x829380) puts it --
        an empty equipment slot the character can wear it in, else the bag. Saves; False when nothing fits."""
        it = I.norm(it)
        pos = self.auto_equip_pos(it)
        if pos is not None:
            self.ch["suit"].append([pos, dict(it)])
            self.save()
            self.on_equipment_changed()
            return True
        if self.bag().add(dict(it)) is None:
            return False
        self.save()
        return True

    def give_item(self, it, quiet_fail=False):
        """place_item + tell the client (SA_Pick dest=1).  A bare {"i": idx[, "c": n]} is completed first."""
        it = I.norm(it)
        if "s" not in it or "o" not in it:
            it = dict(I.new_item(it["i"], it.get("c")), **{k: v for k, v in it.items() if k != "c" or v})
        if not self.place_item(it):
            if not quiet_fail:
                self.send_pick_result(it, PICK_FULL)
            return False
        self.send_pick_result(it, 0, dest=1)
        if hasattr(self, "quest_sync_items"):
            self.quest_sync_items()
        return True

    # In game the client never re-reads LoadSuit / LoadBag / LoadStorage (0x204000x are handled only by the
    # LOCK-phase table 0x50b8c0).  These are the in-game primitives:
    #   add:    SA_Pick 0x5020004 dest=1 (give_item; auto-place like the client)
    #   remove: 0x5000005 (0x759fe0 -> 0x8298c0) {u16 item index, u16, u32 count}: takes that many of the item out of
    #           the client's bag ("Item(s) has been taken away."). (0x5000004 = 0x75bcc0 is the opposite: {u8 page, u8 x, u8 y,
    #           u8, raw item} puts this item into this cell, send_cell_put);  0x509000d (0x759910) {u32 suit position}: the
    #           item worn there is dropped from the equipment.
    def take_bag_item(self, idx, count=1, server_side=True):
        """server_side=False: the server's bag was already changed, only tell the client"""
        if server_side and not self.bag().take(idx, count):
            return False
        self.send(0x5000005, struct.pack("<HHI", idx, 0, count) + bytes(8))
        self.save()
        if hasattr(self, "quest_sync_items"):
            self.quest_sync_items()
        return True

    def before_suit_leaves(self, pos):
        """whoever sits on the mount worn there gets off first (vehicle.get_off)"""
        if hasattr(self, "get_off"):
            self.get_off(pos)

    def take_suit_item(self, pos):
        e = self.suit_get(pos)
        if not e:
            return False
        self.before_suit_leaves(pos)
        self.ch["suit"].remove(e)
        self.send(0x509000d, struct.pack("<I", pos) + bytes(12))
        self.save()
        self.on_equipment_changed()
        return True

    def take_entry(self, where, e):
        """remove one bag / suit entry on both sides"""
        if where == "suit":
            return self.take_suit_item(e[0])
        bag = self.bag()
        mine = next((x for x in bag.entries if x[0] == e[0] and x[1]["i"] == e[1]["i"]), None)
        if not mine:
            return False
        bag.remove(mine); self.send_cell_taken(mine)
        self.save()
        if hasattr(self, "quest_sync_items"):
            self.quest_sync_items()
        return True

    def send_cell_taken(self, e):
        """0x50f002a (a11ui.dll): this very thing leaves the client's bag.  0x5000005 takes the first of its kind, which is the
        wrong one when there are two (rings with other options, say)."""
        self.send(0x50f002a, bytes(I.pos_split(e[0])) + bytes(13))

    def send_cell_put(self, e):
        """0x5000004 (0x75bcc0): the client builds this thing and puts it into this very cell of its bag."""
        self.send(0x5000004, bytes(I.pos_split(e[0])) + b"\0" + I.raw(e[1]))

    def put_in_bag(self, it):
        """Into a free place of the bag, on both sides, and never onto the body as give_item does.  False = no room."""
        bag = self.bag()
        pos = bag.free_spot(it)
        if pos is None:
            return False
        e = [pos, dict(I.norm(it))]
        bag.entries.append(e); self.send_cell_put(e)
        return True

    def undress(self):
        """Everything worn goes into the bag, on both sides; returns what found no room."""
        for e in list(self.ch.get("suit", [])):
            if self.put_in_bag(e[1]):
                self.before_suit_leaves(e[0])
                self.ch["suit"].remove(e)
                self.send(0x509000d, struct.pack("<I", e[0]) + bytes(12))
        self.save()
        self.on_equipment_changed()
        return self.ch["suit"]

    def swap_entry(self, where, e, new):
        """replace an item (pet hatching / sleeping / waking): take it away, then hand over the new one"""
        self.take_entry(where, e)
        return self.give_item(new, quiet_fail=True)

    async def on_drop_money(self, p, f8):
        ch = self.ch
        if not ch:
            return
        amount = struct.unpack_from("<I", p, 8)[0]
        log.info("%s CQDrop_Money raw=%s amount=%d", ch["name"], p[:12].hex(), amount)
        if amount <= 0 or amount > ch["money"]:
            self.send(0x5030001, struct.pack("<IB", ch["money"], 1) + bytes(11))
            return
        ch["money"] -= amount
        # 0x75b250: the client takes this as what is LEFT, and says "old - left" was dropped.  With the dropped amount in it the inventory showed that.
        self.send(0x5030001, struct.pack("<IB", ch["money"], 0) + bytes(11))
        self.server.drop_money(ch["map"], self.pos[0], self.pos[1], amount, owner=ch["id"])
        self.save()

    async def on_pick_money(self, p, f8):
        ch = self.ch
        if not ch:
            return
        gid = struct.unpack_from("<I", p, 0)[0]
        g = self.server.ground_get(ch["map"], gid)
        log.info("%s CQPick_Money id=%08x ground=%s", ch["name"], gid, g)
        if not g or g["kind"] != "money" or self.dist(g["x"], g["y"]) > 6:
            self.send(0x5030004, struct.pack("<IB", 0, MONEY_GONE) + bytes(11))
            return
        owner = g.get("owner")
        if owner is not None and owner != ch["id"]:
            if time.monotonic() - g.get("dropped_at", 0) < self.server.GRACE_PERIOD:
                self.send(0x5030004, struct.pack("<IB", 0, PICK_OWNED) + bytes(11))
                return
        self.server.ground_remove(ch["map"], gid)
        if owner is None: PA.take_money(self.server, self, g["amount"])
        else: self.add_money(g["amount"])

    def add_money(self, n):
        """SA_Pick money (0x5030004) doubles as 'you received n DIL' (client adds it and prints '[n DIL]')."""
        from .pcdata import money_room, MAX_MONEY
        if n > 0:
            n = money_room(self.ch, n)
            if n <= 0:
                self.sys_msg("You cannot carry more than %s DIL." % format(MAX_MONEY, ","))
                return 0
        self.ch["money"] = max(0, self.ch.get("money", 0) + n)
        if n > 0:
            self.send(0x5030004, struct.pack("<IB", n, 0) + bytes(11))   # "DIL acquired" + client add
        else:
            self.sync_money()                                           # removal: set the absolute value
        self.save()
        return n

    def resync_items(self):
        """Make the client's bag the same as the server's: every cell is emptied, then filled again."""
        for page in range(I.bag_pages(self.ch)):
            for n in range(I.BAG_CELLS):
                self.send(0x50f002a, bytes((page, n % I.BAG_W, n // I.BAG_W)) + bytes(13))
        for e in self.bag().entries:
            self.send_cell_put(e)

    def send_bag(self, pre):
        for rec in I.loadbag_records(self.ch):
            self.send(0x2040002, pre + rec)
        for rec in I.loadstorage_records(self.ch):
            self.send(0x2040003, pre + rec)
