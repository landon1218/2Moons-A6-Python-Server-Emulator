"""What bots buy, sell, wear and drink.  All purchases and sales go through the NPC shop handlers
(on_shop_bulk_buy / on_shop_sell_req) with the bot standing at the shop's NPC, like a player."""
import logging, struct

from ..gamedata import data
from .. import items as I
from .. import inventory as INV

log = logging.getLogger("bots")

HP_POT, MP_POT = 1, 2
KEEP_DIL = 200                                     # never spend the last of it


def t_of(it):
    return I.table().get(I.norm(it)["i"])


def is_potion(t, code=None):
    return bool(t) and t["kind"] == "etc" and t["type"] == 0 and t["code"] in ((code,) if code else (HP_POT, MP_POT)) and t["value"] > 0


def is_ammo(t):
    return bool(t) and t["type"] == 4 and t["code"] in (15, 16)


def is_return_scroll(t):
    return bool(t) and t["kind"] == "etc" and t["type"] == 3 and t["code"] == 0 and not t["value"]


def is_quest_thing(t):
    if not t:
        return True
    c = t["type"] << 8 | t["code"]
    return t["kind"] == "etc" and (c in (0x004, 0x005, 0x000) and not is_potion(t) or t["type"] == 8) or t["kind"] == "cash"


def gear_score(t, it=None):
    """How good a piece of gear is, for comparing two of one slot: level, upgrade (+ulv), options, sockets, then price."""
    if not t:
        return -1
    score = t.get("reqlv", 0) * 1000 + int(t.get("ulv") or 0) * 2500 + min(999, t.get("price", 0) // 50)
    if it is not None:
        n = I.norm(it)
        score += len(n.get("o") or ()) * 600 + len(n.get("s") or ()) * 400
    return score


def count(bot, pred):
    return sum(e[1].get("c") or 1 for e in bot.bag().entries if pred(t_of(e[1])))


def potions(bot, code=HP_POT):
    return count(bot, lambda t: is_potion(t, code))


# ---------------------------------------------------------------- equipment
def slot_for(bot, it):
    """Where this item would be worn (occupied or not), or None if the bot cannot wear it."""
    if not bot.can_wear(it):
        return None
    t = t_of(it)
    if not t or t["kind"] not in ("weapon", "armor") or is_ammo(t):
        return None
    for pos in INV.AUTO_EQUIP_ORDER:
        if pos in (6, 7, 19, 20):
            continue                                       # wings, mounts and pets are not for bots
        if bot.suit_accepts(pos, it, allow_occupied=True):
            return pos
    return None


def better(bot, it):
    """(position, worn entry or None) when `it` is better than what the bot wears there, else None."""
    pos = slot_for(bot, it)
    if pos is None:
        return None
    worn = bot.suit_get(pos)
    if worn and gear_score(t_of(worn[1]), worn[1]) >= gear_score(t_of(it), it):
        return None
    if pos in (4, 5) and bot.PRIMARY.get(bot.ch["cls"]) == "range":
        t = t_of(it)
        if worn and t_of(worn[1]) and t_of(worn[1])["code"] != t["code"]:
            return None                                    # a hunter keeps the weapon its ammunition fits
    return pos, worn


def equip(bot, e):
    """Wear bag entry e in place of whatever is worn there (that goes into the bag).  True when done."""
    b = better(bot, e[1])
    if not b:
        return False
    pos, worn = b
    bag = bot.bag()
    if e not in bag.entries:
        return False
    bag.remove(e)
    if worn:
        bot.ch["suit"].remove(worn)
        if bag.add(worn[1]) is None:                       # no room for the old one: undo
            bot.ch["suit"].append(worn)
            bag.entries.append(e)
            return False
    bot.ch["suit"].append([pos, e[1]])
    bot.save()
    bot.on_equipment_changed()
    log.info("bot %s wears %s at %d (was %s)", bot.ch["name"], I.name(e[1]), pos, worn and I.name(worn[1]))
    return True


def wear_best(bot):
    """Put on every better piece the bag holds; returns how many."""
    n = 0
    for e in list(bot.bag().entries):
        if better(bot, e[1]) and equip(bot, e):
            n += 1
    return n


# ---------------------------------------------------------------- NPC shops
def shops(world, map_id):
    """[(npc oid, npc dict, shop index, shop)] of the NPC shops on a map."""
    cache = world.__dict__.setdefault("_bot_shops", {})
    if map_id not in cache:
        out = []
        for oid, n in world.map(map_id).npcs.items():
            for jt, ji in data().npc_jobs(n["idx"])["jobs"]:
                sh = data().shop(ji) if jt == 0 else None
                if sh and sh.get("tabs"):
                    out.append((oid, n, ji, sh))
        cache[map_id] = out
    return cache[map_id]


def offers(world, map_id, pred):
    """[(price, oid, npc, sid, tab, entry, t)] of shop entries on the map whose item passes pred(t), cheapest first."""
    out = []
    for oid, n, sid, sh in shops(world, map_id):
        for k, tab in enumerate(sh["tabs"]):
            for ent in tab["items"]:
                t = I.table().get(ent["i"])
                if t and pred(t):
                    it = I.new_item(ent["i"], max(1, ent["stack"]))
                    out.append((I.buy_price(it, tab["buy_ratio"]), oid, n, sid, k, ent, t))
    out.sort(key=lambda o: o[0])
    return out


async def buy(bot, offer, n):
    """Buy n pieces of a shop entry (the bot stands at the NPC).  True on success."""
    price, oid, npc, sid, tab, ent, t = offer
    n = max(1, min(n, 40))
    bot.shop = (oid, sid)
    bot.inbox.clear()
    await bot.on_shop_bulk_buy(struct.pack("<IHBBBB", oid, sid, tab, ent["x"], ent["y"], n), 0)
    r = bot.take(0x50a0008)
    ok = bool(r) and r[4] == 0
    bot.shop = None
    if ok:
        log.info("bot %s bought %d x %s for %d DIL", bot.ch["name"], n, t["name"], price * n)
    return ok


async def sell(bot, oid, sid, e):
    if not bot.to_cursor(e):
        return 0
    before = bot.ch.get("money", 0)
    bot.shop = (oid, sid)
    bot.inbox.clear()
    await bot.on_shop_sell_req(struct.pack("<IH", oid, sid), 0)
    r = bot.take(0x50a0004)
    bot.shop = None
    if not r or r[0] != 0:
        bot.cursor_back()
        return 0
    return bot.ch.get("money", 0) - before


def junk(bot, keep_for_market=()):
    """Bag entries a bot sells to an NPC: everything but potions, ammunition, return scrolls, quest things, gear it
    should wear and what it keeps for its own shop."""
    from ..quests import qstate
    from ..questdata import quests
    want = set()
    for k in qstate(bot.ch)["active"]:
        q = quests().get(int(k))
        for o in (q.objectives if q else ()):
            if o.kind == "item":
                want.add(o.item_id)
    out = []
    for e in bot.bag().entries:
        t = t_of(e[1])
        if (not t or is_potion(t) or is_ammo(t) or is_return_scroll(t) or is_quest_thing(t) or t["idx"] in want
                or e[0] in keep_for_market or id(e) in keep_for_market or better(bot, e[1])):
            continue
        out.append(e)
    return out


def potion_tier(bot, offers_):
    """The potion a bot of this level buys: the biggest that heals at most ~45% of its HP, else the smallest."""
    top = bot.max_hp()
    fit = [o for o in offers_ if o[6]["value"] <= max(60, top * 0.45) and o[6]["reqlv"] <= bot.ch["level"]]
    return max(fit, key=lambda o: o[6]["value"]) if fit else (offers_[0] if offers_ else None)


def drink(bot, code=HP_POT):
    """Drink the best potion of a kind from the bag (1 s cooldown like the client).  True when one was used."""
    best = None
    for e in bot.bag().entries:
        t = t_of(e[1])
        if is_potion(t, code) and t["reqlv"] <= bot.ch["level"] and (best is None or t["value"] > best[0]):
            best = (t["value"], e)
    return bool(best) and bot.use_entry(best[1])
