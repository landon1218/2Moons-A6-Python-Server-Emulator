"""Quick storing: Ctrl + right click on a thing in the bag while the stash is open (client side: a11ui/quickstore.cpp).

  C->S 0x50f003c {u8 page, u8 x, u8 y, u8 open tab, u16 item}      the item is what the client sees there
  S->C 0x50f003d {u8 page, u8 x, u8 y, u8 piles, u16 left, u8 placed, u8 tab, u8 x, u8 y, piles * {u8 tab, u8 x, u8 y, u8 0, u16 pieces}}
       the piles have that many pieces now; the thing in the bag has `left` pieces left and went to tab, x, y when placed is 1.  Not placed
       and nothing left: it is gone from the bag.  Without pieces (gear) left is 0 and placed 1.

Only the open tab is used: first its piles of the same thing, then its first free place.  What finds no room stays where it was."""
import logging, struct

from . import items as I, pets

log = logging.getLogger("shop")
HINT = "Hold Ctrl and right-click an item in your bag to put it into the open tab of your stash."


def store(st, tab, it):
    """Puts `it` into this tab of the stash.  ([entries that grew], [position, item] or None, pieces left over); changes `it`'s pieces."""
    grown, many = [], I.max_stack(it)
    if it.get("c") and many > 1:
        for e in sorted((e for e in st.entries if st.pos_split(e[0])[0] == tab), key=lambda e: e[0]):
            there = I.norm(e[1]); n = min(many - (there.get("c") or many), it["c"]) if there["i"] == it["i"] else 0
            if n <= 0: continue
            there["c"] += n; it["c"] -= n; e[1] = there; grown.append(e)
            if not it["c"]: return grown, None, 0
    for y in range(st.H):
        for x in range(st.W):
            if st.overlaps(st.pos_join(tab, x, y), it) == []:
                e = [st.pos_join(tab, x, y), it]; st.entries.append(e)
                return grown, e, it.get("c") or 0
    return grown, None, it.get("c") or 0


class QuickStoreMixin:
    """Mixed into GameSession."""
    MOD_HANDLERS = {0x50f003c: "on_quick_store"}
    MOD_NAMES = {0x50f003c: "QUICK_STORE", 0x50f003d: "QUICK_STORED"}
    _store_told = False

    def quick_store_hint(self):
        """Once a visit to the world, when the stash is opened first."""
        if not self._store_told: self._store_told = True; self.sys_msg(HINT)

    async def on_quick_store(self, p, f8):
        if not self.ch or len(p) < 6: return
        st, tab = I.Storage(self.ch), p[3]
        if not getattr(self, "storage_open", False) or self.dead or tab >= st.PAGES: return log.info("quick store refused: no stash open")
        if self.trade_on() or (self.ch.get("market") or {}).get("open"): return self.sys_msg("You cannot store anything right now.")
        pos, bag = self.bag_pos(p), self.bag()
        e = bag.at(pos) if pos is not None else None
        if not e or I.norm(e[1])["i"] != struct.unpack_from("<H", p, 4)[0]:
            return log.info("quick store refused: %s is not there", p[:6].hex())
        it = dict(I.norm(e[1])); name = (I.table().get(it["i"]) or {"name": "it"})["name"]
        if it["i"] in pets.AWAKE or it["i"] in pets.ASLEEP: return self.sys_msg("You cannot store a hatched pet in a stash.")
        had = it.get("c") or 0
        grown, new, left = store(st, tab, it)
        if not grown and not new: return self.sys_msg("There is no room for %s in this tab of your stash." % name)
        if new or not left: bag.remove(e)
        else: e[1] = it
        self.send(0x50f003d, bytes(I.pos_split(e[0])) + struct.pack("<BHB", len(grown), left, bool(new)) + bytes(st.pos_split(new[0]) if new else 3)
                  + b"".join(bytes(st.pos_split(g[0])) + struct.pack("<BH", 0, g[1]["c"]) for g in grown) + bytes(6))
        self.save(); self.quest_sync_items()
        log.info("quick store %s: tab %d, %d piles grown, %s, %d left", name, tab, len(grown), "placed" if new else "not placed", left)
        if left and not new: self.sys_msg("There was room for %d of %d %s in this tab of your stash." % (had - left, had, name))
