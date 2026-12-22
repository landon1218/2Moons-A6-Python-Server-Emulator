"""Consumables the A11 import brought (tools/port_items.py); the A6 client sends them as a plain CQUse_Item 0x5000002.

  Type 0 Code 24 package         every item of it                      server/data/a11_boxes.json "all"
         Code 25 box / coupon    one of its items                      "one_of" [[item, upper bound of 10000], ..]
         Code 28 powders         item/itemstatus.csv row = Value
         Code 31, 32 mix potions Value HP and MP
         Code 34 Hunting Master, 35 Growth Blessing: +10% EXP each (itembuffs.use_booster)
         Code 38, 39 megaphones  the next chat line is read by everybody
  Type 3 Code 5  teleport scroll arrange/location.csv row = Value
A box whose bounds are all 0 let the A11 player choose: here it gives an item the character can wear, else any of them."""
import collections, json, logging, os, random, time

from . import items as I

log = logging.getLogger("a11items")
PATH = os.path.join(os.path.dirname(__file__), "..", "data", "a11_boxes.json")
_BOXES = None


def boxes():
    global _BOXES
    if _BOXES is None:
        _BOXES = {}
        if os.path.exists(PATH):
            with open(PATH, encoding="utf-8") as f:
                _BOXES = {int(k): v for k, v in json.load(f).items()}
    return _BOXES


def contents(sess, idx):
    """Item ids one opened box gives."""
    b = boxes()[idx]
    if "all" in b:
        return list(b["all"])
    pool, out = [tuple(x[:2]) for x in b["one_of"]], []
    T = I.table()
    for _ in range(b["count"]):
        if not pool:
            break
        if any(p for _, p in pool):
            r = random.randrange(max(p for _, p in pool))
            out.append(next(i for i, p in pool if r < p))
        else:                                                   # a choice: no item twice
            cls = sess.ch["cls"]
            mine = [i for i, _ in pool if (T.get(i) or {}).get("job", "").replace("-", "")[cls:cls + 1] == "1"]
            i = random.choice(mine or [i for i, _ in pool])
            out.append(i); pool.remove((i, 0))
    return out


def open_box(sess, e, it, with_key=False):
    b = boxes().get(it["idx"])
    if not b:
        sess.sys_msg("%s is empty." % it["name"])
        return False
    lv = sess.ch["level"]
    if b.get("min", 0) > lv or 0 < b.get("max", 0) < lv:
        sess.sys_msg("%s is for level %d to %d." % (it["name"], b["min"], b["max"] or 250))
        return False
    if e and b.get("need", 1) > 1 and sum(x[1].get("c", 1) or 1 for x in sess.bag().entries if x[1]["i"] == it["idx"]) < b["need"]:
        sess.sys_msg("You need %d of %s." % (b["need"], it["name"]))
        return False
    from . import moreitems
    key = False if with_key else moreitems.key_for(sess, it)
    if key is None:
        sess.sys_msg("%s is locked. You need a Trieste key." % it["name"])
        return False
    give, T = [], I.table()
    for i, n in collections.Counter(contents(sess, it["idx"])).items():              # 200 potions are two stacks, not 200 items
        top = max(1, (T.get(i) or {}).get("stack") or 1) if not b.get("all") or n > 1 else 1
        while n > 0:
            give.append(I.new_item(i, min(n, top)) if n > 1 else I.new_item(i)); n -= min(n, top)
    trial = {"bag": [[p, dict(x)] for p, x in sess.ch["bag"]]}                      # does everything fit?
    trial.update({k: v for k, v in sess.ch.items() if k != "bag"})
    bag = I.Bag(trial)
    if any(bag.add(dict(g)) is None for g in give):
        sess.sys_msg("Your inventory is full: %s holds %d item(s)." % (it["name"], len(give)))
        return False

    bought = I.norm(e[1]).get("ds")                               # a D-shop box: what it holds is D-shop ware too

    def hand_over():
        if key:
            sess.take_bag_item(key[1]["i"], 1)
        if b.get("need", 1) > 1:                                # the use itself took one
            sess.take_bag_item(it["idx"], b["need"] - 1)
        for g in give:
            if bought and I.table().get(g["i"]).get("exprate"): g["ds"] = 1
            sess.give_item(g)
        sess.sys_msg("%s: %s." % (it["name"], ", ".join(I.table().get(g["i"])["name"] for g in give[:6])))
        log.info("%s opened %s -> %s", sess.ch["name"], it["name"], [g["i"] for g in give])
    sess._after_use = hand_over
    return True


def use(sess, e, it):
    """True / False = used / refused, None = not one of these items."""
    from . import moreitems
    done = moreitems.use(sess, e, it)
    if done is not None:
        return done
    k = (it["type"], it["code"])
    if k == (3, 5):
        from . import pcdata
        loc = pcdata.tables().locations.get(it["value"])
        if not loc:
            return False
        sess.warp(loc["map"], loc["x"], loc["y"])
        return True
    if it["type"] != 0 or it["kind"] not in ("etc", "cash"):
        return None
    c = it["code"]
    if c in (24, 25) or it["idx"] in boxes():
        return open_box(sess, e, it)
    if c == 28:
        return sess._use_itemstatus(it)
    if c in (31, 32) and it["value"] > 0:
        a = sess.drink(1, it["value"])
        sess._potion_ready = 0.0 if a else getattr(sess, "_potion_ready", 0.0)
        return sess.drink(2, it["value"]) or a
    if c in (34, 35):
        from . import itembuffs
        return itembuffs.use_booster(sess, it)
    if c in (38, 39):
        sess.megaphone = it["name"]
        sess.sys_msg("Megaphone ready: your next chat line is read by everybody.")
        return True
    return None


def megaphone(sess, text):
    """A chat line after using a megaphone.  True when it went out to everybody."""
    from . import moreitems
    if moreitems.rename(sess, text):
        return True
    if not getattr(sess, "megaphone", None):
        return False
    sess.megaphone = None
    sess.server.herald("{%s:} %s" % (sess.ch["name"], text.replace("{", "(").replace("}", ")")), "FFFFFF", "00E0FF")
    return True
