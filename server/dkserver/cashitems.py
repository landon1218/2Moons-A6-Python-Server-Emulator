"""D-shop item effects.

Right click on an item goes through the client's item-use router (0x78fb40): most items send CQUse_Item 0x5000002
(inventory.on_use_item -> use_cash below), but item classes (Type<<8|Code) listed in 0x78f7c0 first open a confirm
dialog (DAT_00b5ca24 vfn 0x24(kind, pos)) whose OK sends a message of its own.  All of these take the client's
wait lock 6 and only their reply frees it: an unanswered one froze every window (the 'cannot close the D-shop'
bug was the Traveler's Backpack request 0x5000008 going unanswered).  Replies are dispatched by 0x718d50.

  class  item                          request {payload}                 reply (result offset)  dialog
  0x00a  Master's Mistake (skill reset) 0x506000f {pos}                   0x5060010 (+4)         0
  0x006  Strength Regenerator           0x5060013 {u32 stat, pos}         0x5060014 {pos, pad, u32 stat, u8 result} 1
  0x008  Dexterity Regenerator          (same, stat id)                                          2
  0x007  Health Regenerator             (same)                                                   3
  0x009  Spirit Regenerator             (same)                                                   4
  0x00d  Event of Celebration Blessing  0x502000b {pos}                   0x502000c (+3)         5
  0x00e  Event of Celebration Welcome   0x502000e {pos, u32 player} (+4)  0x502000f (+3)         6
  0x00b  Forbidden Split                0x5020009 {pos item, pos split}   0x502001a (+0x16)      own window
  0x00f  Traveler's Backpack            0x5000008 {pos}                   0x5000009 (+3)         7
  0x010  Guild of Glory (mark effect)   0x900000d {pos}                   0x900000e (u32 +0)     8
  (pos = {u8 bag, u8 x, u8 y}.)  On result 0 every reply handler takes the item out of the bag itself (bag vfn 0x28
  get, vfn 0x20 remove), plays effect 13 and refreshes; the backpack reply also adds a bag page (0x827b40 ->
  bag vfn 0x74), Master's Mistake sets the count of used skill resets (DAT_00b5cd60 vfn 0x5c), a Regenerator puts that one stat
  back to the class base and returns the points (0x8278e0, stat 0..3 = STR, DEX, CON, SPR as in LoadInfo).
"""
import asyncio, logging, re, struct, time

from . import conditions as CO
from . import items as I

log = logging.getLogger("cash")

STAT_KEYS = ("str", "dex", "con", "spr")
MAX_STORAGE_PAGES = 2                           # the client shows two stash tabs


def exp_kind(name):
    """Veteran's Amulet 15 (Event) -> veteran's amulet: one kind whatever the duration, version or package is called."""
    n = re.sub(r"[(\[].*?[)\]]|\d+\s*-?\s*(days?|hours?|hr)?\b|\b[abc]\b", " ", name.lower())
    return " ".join(n.replace("special ", "").replace("limited edition", "").split())


class CashItemMixin:
    MOD_HANDLERS = {0x5000008: "on_cash_backpack", 0x506000f: "on_cash_skill_reset",
                    0x5060013: "on_cash_regenerator", 0x502000b: "on_cash_celebration",
                    0x900000d: "on_cash_guild_mark", 0x5230001: "on_cash_portal",
                    0x5230005: "on_cash_portal_use", 0x5020007: "on_cash_drop",
                    0x5020009: "on_cash_degrade", 0x502000e: "on_cash_target_use",
                    0x50f0026: "on_auto_pot_cfg"}
    MOD_NAMES = {0x5000008: "CQ_USE_BACKPACK", 0x5000009: "SA_USE_BACKPACK", 0x506000f: "CQ_MASTERS_MISTAKE",
                 0x5060010: "SA_MASTERS_MISTAKE", 0x5060013: "CQ_REGENERATOR", 0x5060014: "SA_REGENERATOR",
                 0x502000b: "CQ_CELEBRATION", 0x502000c: "SA_CELEBRATION", 0x900000d: "CQ_GUILD_MARK",
                 0x900000e: "SA_GUILD_MARK", 0x5020007: "CQ_DROP_CASH_ITEM", 0x5020008: "SA_DROP_CASH_ITEM",
                 0x5020009: "CQ_DEGRADE_ITEM", 0x502001a: "SA_DEGRADE_ITEM",
                 0x502000e: "CQ_CASH_TARGET_USE", 0x502000f: "SA_CASH_TARGET_USE",
                 0x5230001: "CQ_PORTAL_CREATE", 0x5230002: "SA_PORTAL_CREATE",
                 0x5230003: "PORTAL_APPEAR", 0x5230004: "PORTAL_CLOSE",
                 0x5230005: "CQ_PORTAL_USE", 0x5230006: "SA_PORTAL_USE",
                 0x5230007: "PORTAL_VANISH", 0x50f0026: "CQ_AUTO_POT_CFG"}

    def _cash_entry(self, raw, code):
        """bag entry at pos {bag, x, y} holding a cash item of this Code (None if not)"""
        pos = self.bag_pos(raw)
        e = self.bag().at(pos) if pos is not None else None
        t = e and I.table().get(e[1]["i"])
        if not t or t["kind"] not in ("cash", "etc") or t["type"] != 0 or (code is not None and t["code"] not in code):
            return None, None
        return e, t

    def _consume(self, e):
        if e[1].get("c") and e[1]["c"] > 1:
            e[1]["c"] -= 1
        else:
            self.bag().remove(e)
        self.save()

    # ---- Traveler's Backpack ----
    async def on_cash_backpack(self, p, f8):
        ch = self.ch
        if not ch:
            return
        e, t = self._cash_entry(p, (15,))
        pages = I.bag_pages(ch)
        res = 0 if e and pages < I.BAGS else (1 if e else 3)
        if not res:
            ch["bag_pages"] = pages + 1
            self._consume(e)
        log.info("%s Traveler's Backpack -> %d (bag pages %d)", ch["name"], res, I.bag_pages(ch))
        self.send(0x5000009, bytes(p[:3]) + bytes([res]) + bytes(12))
        if not res:
            self.sys_msg("Your inventory now has %d pages (%d cells)." % (I.bag_pages(ch), I.bag_pages(ch) * 50))

    # ---- Master's Mistake ----
    async def on_cash_skill_reset(self, p, f8):
        """C->S 0x506000f (0x719190) {bag, x, y}.  The skill master resets a character's skills a limited number of times (config
        skill_reset_limit); this item takes one of those resets back ("Skill reset count will be decreased by 1").  The client
        counts too (SKILL_CLEAR_COUNT of LoadInfo) and refuses the item at 0.
        S->C 0x5060010 (0x716f80): +0 {bag, x, y}, +3 u8 the new count, +4 u8 result (0: the client removes the item)."""
        ch = self.ch
        if not ch:
            return
        pos = bytes(p[:3]).ljust(3, b"\0"); e, _t = self._cash_entry(p, (10,)); n = ch.get("skill_clear", 0)
        if not e or n <= 0:
            if e:
                self.sys_msg("Your skill master can still reset your skills.")
            return self.send(0x5060010, pos + bytes([n & 255, 3 if not e else 2]) + bytes(11))
        self._consume(e)
        ch["skill_clear"] = n - 1; self.save()
        self.send(0x5060010, pos + bytes([n - 1, 0]) + bytes(11))
        log.info("%s used a Master's Mistake: %d skill resets counted", ch["name"], n - 1)
        self.sys_msg("Your skill master can reset your skills once more.")

    # ---- Regenerators (one stat back to the class base) ----
    async def on_cash_regenerator(self, p, f8):
        from . import pcdata
        ch = self.ch
        if not ch:
            return
        stat = struct.unpack_from("<I", p, 0)[0]
        e, t = self._cash_entry(p[4:], (6, 7, 8, 9))
        res = 3
        if e and stat < 4:
            k = STAT_KEYS[stat]
            base = pcdata.base_stats(ch["cls"])[k]
            if ch[k] <= base:
                res = 1
            else:
                ch[k] = base
                ch["statpoint"] = pcdata.stat_points_left(ch)
                ch["hp"] = min(ch["hp"], self.max_hp())
                ch["mp"] = min(ch["mp"], self.max_mp())
                self._consume(e)
                res = 0
        log.info("%s regenerator %s stat %d -> %d (%d points)", ch["name"], t and t["name"], stat, res,
                 ch.get("statpoint", 0))
        # the reply has the position first and the stat second, the request the other way round (0x7171d0); echoing the request
        # crashed the client for every stat but Strength
        self.send(0x5060014, bytes(p[4:7]) + b"\0" + struct.pack("<IB", stat, res) + bytes(7))
        if res == 0:
            self.send_points()
            self.on_equipment_changed()

    # ---- Event of Celebration ----
    async def on_cash_celebration(self, p, f8):
        """C->S 0x502000b (0x7192a0), Blessing (code 13): +10% EXP for 30 minutes for the user."""
        if self.ch:
            self._celebrate(p, 0x502000c, 13, None)

    async def on_cash_target_use(self, p, f8):
        """C->S 0x502000e (0x7195a0, wait lock 6), Welcome (code 14): +0 {bag, x, y}, +4 u32 id of the selected player (with nobody
        selected the client says "Select a user to use the item first." and sends nothing).  The user and that player both get the
        blessing.  S->C 0x502000f (0x717830): frees lock 6, +0 {bag, x, y}, +3 u8 result (0: the client takes the item away)."""
        if self.ch:
            self._celebrate(p, 0x502000f, 14, struct.unpack_from("<I", p, 4)[0] if len(p) >= 8 else 0)

    def _celebrate(self, p, reply, code, target):
        ch = self.ch
        e, _t = self._cash_entry(p, (code,))
        who = [self]
        if e and target is not None:
            tgt = self.server.players.get(target)
            if not tgt or tgt is self or not tgt.ch or tgt.ch["map"] != ch["map"] or tgt.dist(*self.pos) > 20:
                e = None
                self.sys_msg("Select another player near you to welcome first.")
            else:
                who.append(tgt)
        self.send(reply, bytes(p[:3]).ljust(3, b"\0") + bytes([0 if e else 1]) + bytes(12))
        if not e:
            return
        self._consume(e)
        until = time.time() + 1800
        for q in who:
            if q.ch.get("exp_bonus_until", 0) < until:          # a longer Growth Blessing (a11items) goes on
                q.ch["exp_bonus_until"], q.ch["exp_bonus"] = until, 0.1
        if len(who) == 2:
            self.sys_msg("You welcomed %s! Both of you get +10%% EXP for 30 minutes." % who[1].ch["name"])
            who[1].sys_msg("%s welcomed you! Both of you get +10%% EXP for 30 minutes." % ch["name"])
        else:
            self.sys_msg("Blessing received: +10% EXP for 30 minutes.")

    # ---- Portal Scroll ----
    # Class 0x304 (60035 Portal Scroll 10 ...): confirm dialog 9 sends CQ 0x5230001 {u8 bag, u8 x, u8 y, u8}.
    # SA 0x5230002 (client 0x718170): frees lock 6, +3 u8 result (0 consumes scroll & shows ui_portaltimewnd.txt).
    # S->C 0x5230003 (client 0x538b50): spawns the clickable Portal world object (Portal\Portal_01.txt, keyed by
    # creature/portal.csv MapIndex in {0, 3, 6, 7}) and binds its 30-min countdown to created_ms (0x748ce0).
    # C->S 0x5230005 (client 0x7198b0 -> 0x719f00, lock 6) {u32 portal_oid}: player clicked the portal.
    # S->C 0x5230006 (client 0x7184b0): frees lock 6, +0 u16 map, +2 u16 x, +4 u16 y, +6 u8 result (0 = warp!).
    # S->C 0x5230007 (client 0x7187e0) {u32 portal_oid}: closing VFX + removes portal; 0x5230004 {u8 reason}: hides timer.
    PORTAL_RETURN_S = 30 * 60

    def portal_appear(self, prt):
        """S->C 0x5230003 (client 0x538b50): exact 45-byte payload spawning a clickable Portal object."""
        name = prt["owner_name"].encode("latin-1", "replace")[:24].ljust(25, b"\0")
        return struct.pack(
            "<IHHBBHIHH",
            prt["created_ms"] & 0xFFFFFFFF,
            int(prt["x"] * 128) & 0xFFFF,
            int(prt["y"] * 128) & 0xFFFF,
            prt.get("dir", 0) & 0xFF,
            0,
            0,
            prt["oid"],
            0,
            prt["town_map"],
        ) + name

    def _close_owner_portals(self, owner_id, reason=1):
        """Despawn any existing portals owned by owner_id before opening a new one."""
        srv = getattr(self, "server", None)
        if not srv:
            return
        closed = False
        for mp in srv.maps.values():
            oids = [oid for oid, prt in mp.portals.items() if prt["owner_id"] == owner_id]
            for oid in oids:
                mp.portals.pop(oid, None)
                closed = True
                for p in srv.players_on(mp.id):
                    if oid in getattr(p, "known", ()):
                        p.known.discard(oid)
                        p.send(0x5230007, struct.pack("<I", oid) + bytes(12))
        if closed:
            owner = srv.players.get(owner_id)
            if owner and owner.ch:
                owner.send(0x5230004, bytes([reason]) + bytes(15))

    def _prune_owner_portals(self, owner_id, keep=4):
        """Keep at most `keep` live portals per player: close the oldest beyond that."""
        srv = self.server
        mine = sorted(((prt["created_ms"], mp.id, oid) for mp in srv.maps.values()
                       for oid, prt in mp.portals.items() if prt["owner_id"] == owner_id))
        for created, _, _ in mine[:max(0, len(mine) - keep + 1)]:
            for mp in srv.maps.values():
                for oid in [o for o, q in mp.portals.items() if q["owner_id"] == owner_id and q["created_ms"] == created]:
                    mp.portals.pop(oid, None)
                    for pl in srv.players_on(mp.id):
                        if oid in getattr(pl, "known", ()):
                            pl.known.discard(oid)
                            pl.send(0x5230007, struct.pack("<I", oid) + bytes(12))

    def _spawn_world_portal(self, map_id, x, y, dest_map, dest_x, dest_y, town_map,
                            created_ms, expires_at):
        from . import pcdata
        srv = self.server
        mp = srv.map(map_id)
        oid = srv.new_oid()
        prt = {
            "oid": oid,
            "owner_id": self.ch["id"],
            "owner_name": pcdata.session_name(self),   # with its tags: the client starts the countdown only for its own name (0x538b50)
            "map": map_id,
            "x": float(x),
            "y": float(y),
            "dir": self.ch.get("dir", 0),
            "dest_map": int(dest_map),
            "dest_x": int(dest_x),
            "dest_y": int(dest_y),
            "town_map": int(town_map),
            "created_ms": int(created_ms),
            "expires_at": float(expires_at),
        }
        mp.portals[oid] = prt
        pkt = self.portal_appear(prt)
        recipients = list(srv.players_on(map_id))
        if map_id == self.ch["map"] and self not in recipients:
            recipients.append(self)
        for p in recipients:
            if p is self or p.dist(x, y) <= 46:
                if hasattr(p, "known"):
                    p.known.add(oid)
                p.send(0x5230003, pkt)
        return prt

    async def on_cash_portal(self, p, f8):
        ch = self.ch
        if not ch:
            return
        pos = self.bag_pos(p[:3])
        e = self.bag().at(pos) if pos is not None else None
        t = e and I.table().get(e[1]["i"])
        if not t or (t["type"] << 8 | t["code"]) != 0x304 or self.dead:
            return self.send(0x5230002, bytes(p[:3]) + bytes([1]) + bytes(12))
        from .gamedata import data
        from .net import now_ms
        d = data()
        towns = d.portal_towns() or {0, 3, 6, 7}
        rmap = ch.get("rmap", 0)
        town_map = rmap if rmap in towns else 0
        town_spot = d.portal_location(town_map) or (town_map, ch.get("rx", 296), ch.get("ry", 228))

        # Consume 1 portal scroll
        bag = self.bag()
        if e[1].get("c", 1) > 1:
            e[1]["c"] -= 1
        else:
            bag.remove(e)
        # several portals may be open at once (each with its own 30 min life); the Return Portal NPC takes the
        # player back to the one they last walked through (see on_cash_portal_use / world job 16)
        self._prune_owner_portals(ch["id"])
        self.send(0x5230002, bytes(p[:3]) + bytes([0]) + bytes(12))

        cur_map = ch["map"]
        px, py = float(self.pos[0]), float(self.pos[1])
        created = now_ms()
        expires = time.monotonic() + self.PORTAL_RETURN_S

        if cur_map != town_map:
            # Field/dungeon -> spawn a clickable portal beside the player that leads to the Return Portal NPC of the home town.
            # Nothing opens there: that NPC (world job 16) takes the player back to this spot.
            dest = town_spot
            until = time.time() + self.PORTAL_RETURN_S
            spot = dict(map=cur_map, x=int(px), y=int(py), until=until)
            ch["portal_back"] = [cur_map, int(px), int(py)]          # newest portal = return target until another is used
            ch["portal_back_until"] = until
            ch["portal_return"] = spot
            spots = [s for s in ch.get("portal_spots", []) if s.get("until", 0) > time.time()]
            ch["portal_spots"] = (spots + [spot])[-10:]
            prt = self._spawn_world_portal(cur_map, px + 1.5, py + 1.5, dest[0], dest[1], dest[2],
                                           town_map, created, expires)
            prt["origin"] = [cur_map, int(px), int(py)]
            prt["until_wall"] = until
        else:
            # Already in return town -> spawn portal leading to saved portal_return/portal_back (or town spawn)
            back = ch.get("portal_return")
            if back and time.time() < back["until"]:
                dest = (back["map"], back["x"], back["y"])
            elif ch.get("portal_back"):
                dest = tuple(ch["portal_back"])
            else:
                dest = town_spot
            prt = self._spawn_world_portal(cur_map, px + 1.5, py + 1.5, dest[0], dest[1], dest[2],
                                           town_map, created, expires)

        log.info("%s created portal oid=0x%x on map %d (%.1f,%.1f) -> map %d (%d,%d)",
                 ch["name"], prt["oid"], cur_map, prt["x"], prt["y"], dest[0], dest[1], dest[2])
        self.save()

    # ---- Cash item drop / degrade / target-use / portal-use (all take wait lock 6) ----
    async def on_cash_drop(self, p, f8):
        """C->S 0x5020007 (0x6fd240 / 0x71ce20, ui_dropcashitem Yes): destroys the cursor cash item.
        S->C 0x5020008 (0x6fca60): frees wait lock 6; +0 u8 result (0 deletes cursor item, 1..3 error)."""
        ch = self.ch
        if not ch:
            return
        cur = ch.get("cursor")
        if cur is None:
            return self.send(0x5020008, bytes([1]) + bytes(15))
        ch["cursor"] = None
        self.save()
        log.info("%s dropped cash item %s", ch["name"], I.name(cur))
        self.send(0x5020008, bytes([0]) + bytes(15))

    async def on_cash_degrade(self, p, f8):
        """Forbidden Split (window SeperateStoneWnd, "Dividing the Forbidden"): takes every stone out of an item, the item is lost.
        C->S 0x5020009 (0x71aa00, wait lock 6): +0 {bag, x, y} of the item, +3 {bag, x, y} of the Forbidden Split.
        S->C 0x502001a (0x71a380): frees lock 6; +4 u16[4] stone indexes, +0xc u32 how many, +0x10 / +0x13 the two positions,
        +0x16 u8 result.  On 0 the client removes both items and puts the stones into the bag itself; 1..4 show an error."""
        ch = self.ch
        if not ch:
            return
        refuse = lambda why: (log.info("%s degrade refused: %s", ch["name"], why), self.send(0x502001a, bytes(0x16) + bytes([1]) + bytes(9)))
        if len(p) < 6:
            return refuse("short request")
        bag = self.bag(); at = lambda raw: (lambda c: bag.at(c) if c is not None else None)(self.bag_pos(raw))
        e, split = at(p[0:3]), at(p[3:6])
        t = split and I.table().get(split[1]["i"])
        if not t or (t["kind"], t["type"], t["code"]) != ("cash", 0, 11):
            return refuse("no Forbidden Split at that place")
        stones = [s for s in (e and e[1].get("s") or ()) if s]
        if not stones:
            return refuse("nothing in the sockets")
        before = [[x[0], dict(x[1])] for x in ch["bag"]]
        bag.remove(e)
        if (split[1].get("c") or 1) > 1: split[1]["c"] -= 1
        else: bag.remove(split)
        if any(bag.add(I.new_item(s)) is None for s in stones):
            ch["bag"][:] = before
            return refuse("no room for the stones")
        self.save()
        log.info("%s split %s into %s", ch["name"], I.name(e[1]), stones)
        self.send(0x502001a, bytes(4) + struct.pack("<4HI", *(stones + [0] * 4)[:4], len(stones)) + bytes(p[:6]) + bytes(10))
        if hasattr(self, "quest_sync_items"):
            self.quest_sync_items()

    async def on_cash_portal_use(self, p, f8):
        """C->S 0x5230005 (0x7198b0 -> 0x719f00, wait lock 6): +0 u32 portal_oid.
        S->C 0x5230006 (0x7184b0): frees lock 6; +0 u16 map, +2 u16 x, +4 u16 y, +6 u8 result (0 = warp!)."""
        ch = self.ch
        if not ch:
            return
        if self.dead or len(p) < 4:
            return self.send(0x5230006, bytes(6) + bytes([1]) + bytes(9))
        oid = struct.unpack_from("<I", p, 0)[0]
        srv = getattr(self, "server", None)
        mp = srv and srv.map(ch["map"])
        prt = mp and mp.portals.get(oid)
        if not prt or time.monotonic() >= prt["expires_at"]:
            log.info("%s portal use oid=0x%x refused (missing/expired)", ch["name"], oid)
            return self.send(0x5230006, bytes(6) + bytes([1]) + bytes(9))
        dm, dx, dy = prt["dest_map"], prt["dest_x"], prt["dest_y"]
        if prt.get("origin"):
            # this is the portal the player last used: the town's Return Portal NPC brings them (the owner's friends as well) back here
            ch["portal_back"] = list(prt["origin"])
            ch["portal_back_until"] = prt.get("until_wall", 0)
        log.info("%s used portal oid=0x%x -> map %d (%d,%d)", ch["name"], oid, dm, dx, dy)
        self.warp(dm, dx, dy, reply=(0x5230006, struct.pack("<HHHB", dm, int(dx), int(dy), 0) + bytes(9)))
        self.save()

    # ---- Guild of Glory ----
    async def on_cash_guild_mark(self, p, f8):
        """C->S 0x0900000d (0x7193a0, lock 6): +0 {bag, x, y} of Guild of Glory item (Code=16).
        S->C 0x0900000e (0x7189e0): frees lock 6; +0 u32 result (0 ok), +4 {bag, x, y} (client removes item!).
        Applies itemcash.csv EventType (1100..1120, or 0 for 60045 Cancellation) to the guild and broadcasts
        0x11010018 + 0x5080001."""
        ch = self.ch
        if not ch:
            return
        e, t = self._cash_entry(p, (16,))
        if not e or not t:
            return self.send(0x900000e, struct.pack("<I", 3) + bytes(p[:3]) + bytes(9))
        eff_id = int(t.get("event_type", 0))
        res = self.apply_guild_mark_effect(eff_id)
        if res == 0:
            self._consume(e)
        else:
            self.sys_msg("Only a guild master can apply a Guild Mark Effect.")
        self.send(0x900000e, struct.pack("<I", res) + bytes(p[:3]) + bytes(9))

    # ---- right click (0x5000002) on a cash item: called by inventory._use_effect ----
    def use_cash(self, e, it):
        from . import pets
        ch = self.ch
        idx, code = it["idx"], it["code"]
        if pets.is_pet_item(idx) or idx == pets.OCARINA:
            return pets.use_item(self, e, it)
        if it["type"] != 0:
            return False
        if code in (1, 2, 17, 18) and it["value"] > 0:        # Health / Mana packs (Super = same, auto-used)
            return self.drink(1 if code in (1, 17) else 2, it["value"])
        if code == 32 and it["value"] > 0:                    # Super Mix Potion: restores both HP and MP
            return self.drink_mix(it["value"])
        if code == 12:                                         # Abaddon Powder, Trieste Water, Malakite, Ter Blessing
            return self._use_itemstatus(it)
        if code == 20:                                         # Storage Mastery: +1 warehouse page
            pages = I.storage_pages(ch)
            if pages >= MAX_STORAGE_PAGES:
                self.sys_msg("Your warehouse is already at its largest.")
                return False
            ch["storage_pages"] = pages + 1
            self.sys_msg("Your warehouse now has %d pages." % ch["storage_pages"])
            return True
        return False

    def exp_bonus(self):
        """EXP multiplier from worn cash items (Veteran's Amulet AddExpRate 0.2) and an Event of Celebration.
        Items of different kinds add up (amulet + lucky charm + talisman ..).  Of one kind, and of everything bought in the D-shop
        ("ds", also out of a box bought there), only the best counts."""
        best = {}
        for _, it in self.ch.get("suit", []):
            it = I.norm(it); t = I.table().get(it["i"])
            if t and t.get("exprate"):
                k = "D-shop" if it.get("ds") else exp_kind(t["name"])
                best[k] = max(best.get(k, 0.0), t["exprate"])
        b = 1.0 + sum(best.values())
        if self.ch.get("exp_bonus_until", 0) > time.time():
            b += self.ch.get("exp_bonus", 0.1)
        from . import itembuffs
        return b + itembuffs.booster_bonus(self.ch)

    def drink(self, kind, amount):
        ch, now = self.ch, time.monotonic()
        key = "hp" if kind == 1 else "mp"
        top = self.max_hp() if key == "hp" else self.max_mp()
        if ch[key] >= top or now < getattr(self, "_potion_ready", 0.0):
            return False
        self.rest_potions(now)
        ch[key] = min(top, ch[key] + int(amount * (CO.healing(self) if key == "hp" else 0 if self.mod("MP_RECOVERY_IMPOSSIBLE") else 1 + self.mod("HP_FLUCTUATE_PLUSE_MUL") / 100.0)))
        self.send_points()
        if hasattr(self, "play_model_effect"):
            self.play_model_effect(39, 21 if key == "hp" else 31)
        return True

    def drink_mix(self, amount):
        """Restore both HP and MP from a D-Shop Super Mix Potion (itemcash Type=0, Code=32)."""
        ch, now = self.ch, time.monotonic()
        top_hp, top_mp = self.max_hp(), self.max_mp()
        if (ch["hp"] >= top_hp and ch["mp"] >= top_mp) or now < getattr(self, "_potion_ready", 0.0):
            return False
        self.rest_potions(now)
        need_hp = ch["hp"] < top_hp
        need_mp = ch["mp"] < top_mp
        if need_hp:
            ch["hp"] = min(top_hp, ch["hp"] + int(amount * CO.healing(self)))
        if need_mp:
            mp_mult = 0 if self.mod("MP_RECOVERY_IMPOSSIBLE") else 1 + self.mod("HP_FLUCTUATE_PLUSE_MUL") / 100.0
            ch["mp"] = min(top_mp, ch["mp"] + int(amount * mp_mult))
        self.send_points()
        if hasattr(self, "play_model_effect"):
            if need_hp:
                self.play_model_effect(39, 21)
            if need_mp:
                self.play_model_effect(39, 31)
        return True

    async def on_auto_pot_cfg(self, p, f8):
        """C->S 0x50f0026 (a11ui/batchb.cpp): {u8 enabled, u8 hp_pct, u8 mp_pct, u8 pad} from OptionMgr."""
        if len(p) >= 3:
            self.auto_pot = (bool(p[0]), min(100, p[1]), min(100, p[2]))

    def auto_potion_tick(self, now):
        """Auto-drink ONLY D-Shop Auto Potions (itemcash Type=0, Code=17 Super HP, Code=18 Super MP,
        Code=32 Super Mix) obeying the player's Options settings (autoUsePotion, useHpPotionRatio,
        useMpPotionRatio). Normal NPC potions and non-Super D-Shop packs are never auto-drunk."""
        if self.dead or now < getattr(self, "_auto_pot_next", 0):
            return
        self._auto_pot_next = now + 1.0
        enabled, hp_pct, mp_pct = getattr(self, "auto_pot", (True, 40, 40))
        if not enabled:
            return
        ch = self.ch
        for kind, cash_code, key, top, pct in (
            (1, 17, "hp", self.max_hp(), hp_pct),
            (2, 18, "mp", self.max_mp(), mp_pct),
        ):
            if pct <= 0 or top <= 0 or ch[key] >= top * (pct / 100.0):
                continue
            # Prefer dedicated Super HP (17) / Super MP (18) first, then Super Mix (32)
            for want_code in (cash_code, 32):
                used = False
                for e in list(self.bag().entries):
                    t = I.table().get(e[1]["i"])
                    if t and t["kind"] == "cash" and t["type"] == 0 and t["code"] == want_code and t["value"] > 0 and t["reqlv"] <= ch["level"]:
                        ok = self.drink_mix(t["value"]) if want_code == 32 else self.drink(kind, t["value"])
                        if ok:
                            self.take_bag_item(e[1]["i"], 1)     # in-game removal (0x5000005)
                            used = True
                        break
                if used:
                    break
