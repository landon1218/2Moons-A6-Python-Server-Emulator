"""Quick selling: Ctrl + right click on a thing in the bag while an NPC's shop window is open (client side: a11ui/quicksell.cpp).

  C->S 0x50f003b {u8 page, u8 x, u8 y, u8 0, u16 item}     the item is what the client sees there: when the bag has changed meanwhile, nothing is sold

The way over the shop's window (0x50a0003, world.on_shop_sell_req) is as it was, and the price is the same one.  Things one would be
sorry about want the click twice: gear that was upgraded, has stones in it, is Divine or better, and what comes from the D-Shop."""
import logging, struct, time

from . import items as I, pcdata, pets
from .gamedata import data

log = logging.getLogger("shop")
AGAIN = 5.0                                              # seconds in which the second click counts
FINE = 3                                                 # colour of the name: 3 Divine, 4 Legend
HINT = "Hold Ctrl and right-click an item in your bag to sell it at once."


def worth_asking(it):
    """Why this thing is not sold with the first click, or None."""
    t = I.table().get(it["i"]) or {}
    if t.get("ulv"): return "is upgraded"
    if any(it.get("s") or ()): return "has socket stones in it"
    if t.get("kind") == "cash": return "is from the D-Shop"
    if t.get("kind") != "etc" and (t.get("rank", 0) >= FINE or len(it.get("o") or ()) >= FINE): return "is valuable"
    return None


class QuickSellMixin:
    """Mixed into GameSession."""
    MOD_HANDLERS = {0x50f003b: "on_quick_sell"}
    MOD_NAMES = {0x50f003b: "QUICK_SELL"}
    _sell_ask = None                                     # (place, item, until when): the click that waits for its second
    _sell_told = False

    def quick_sell_hint(self):
        """Once a visit to the world, when the first shop is opened."""
        if not self._sell_told: self._sell_told = True; self.sys_msg(HINT)

    async def on_quick_sell(self, p, f8):
        if not self.ch or len(p) < 6: return
        ask, self._sell_ask = self._sell_ask, None
        sh = data().shop(self.shop[1]) if self.shop else None
        if not sh or self.dead or not self.server.map(self.ch["map"]).npcs.get(self.shop[0]):
            return log.info("quick sell refused: no shop open")
        if self.trade_on() or (self.ch.get("market") or {}).get("open"): return self.sys_msg("You cannot sell anything right now.")
        pos, bag = self.bag_pos(p), self.bag()
        e = bag.at(pos) if pos is not None else None
        if not e or I.norm(e[1])["i"] != struct.unpack_from("<H", p, 4)[0]:
            return log.info("quick sell refused: %s is not there", p[:6].hex())
        it, name = I.norm(e[1]), I.name(e[1])
        if pets.is_pet_item(it["i"]): return self.sys_msg("You cannot sell a pet item to a shop.")
        gain = I.sell_price(it, sh["sell_ratio"], sh["max_sell"])
        if gain <= 0 or (I.table().get(it["i"]) or {}).get("kind") == "etc" and pets.is_quest_item(it["i"]): return self.sys_msg("The shop pays nothing for %s." % name)
        if pcdata.money_room(self.ch, gain) < gain: return self.sys_msg("You cannot sell items because you have too much DIL.")
        why, now, this = worth_asking(it), time.monotonic(), (e[0], it["i"])
        if why and not (ask and ask[0] == this and now < ask[1]):
            self._sell_ask = (this, now + AGAIN)
            return self.sys_msg("%s %s. Ctrl + right-click it once more to sell it for %s DIL." % (name, why, format(gain, ",")))
        bag.remove(e); self.send_cell_taken(e)
        self.ch["money"] = self.ch.get("money", 0) + gain
        self.save(); self.sync_money(); self.quest_sync_items()
        log.info("quick sell %s for %d", name, gain)
        self.sys_msg("Sold %s for %s DIL." % (name, format(gain, ",")))
