"""What a character owns, for the staff: the control panel's item viewer and the GM command .wipe.

view(ch) lists the equipment, the bag, the stash and the pet's bag with readable names; wipe(world, cid) empties the bag and leaves
everything else (equipment with the quick belt, stash, pet's bag, DIL).  Wiped things are written to logs/wiped_items.jsonl."""
import copy, json, logging, os, time

from . import items as I, socketing as SK
from .paths import SERVER_DIR

log = logging.getLogger("items")
WIPED = os.path.join(SERVER_DIR, "logs", "wiped_items.jsonl")
# suit positions as the client numbers them (inventory.suit_accepts)
SLOTS = {4: "Right hand", 5: "Left hand", 13: "Weapon set 2, right", 14: "Weapon set 2, left", 8: "Helmet", 9: "Armor", 11: "Gloves",
         10: "Pants", 12: "Boots", 18: "Costume", 0: "Accessory 1", 1: "Accessory 2", 2: "Accessory 3", 3: "Accessory 4", 6: "Wings / pet / amulet 1",
         7: "Wings / pet / amulet 2", 19: "Wings / pet / amulet 3", 20: "Wings / pet / amulet 4", 15: "Belt 1", 16: "Belt 2", 17: "Belt 3"}
ORDER = {p: n for n, p in enumerate(SLOTS)}


def _option(o):
    code, n = I.option_bonus(o[0], o[1])
    if not code:
        return "Option %d" % o[0]
    words = code.replace("_ADD", "").replace("_MUL", " %").replace("_", " ").lower()
    return "%s %+d" % (words[:1].upper() + words[1:], n)


def describe(it):
    it = I.norm(copy.deepcopy(it))
    t = I.table().get(it["i"]) or {}
    w, h = I.size(it)
    return {"id": it["i"], "name": t.get("name") or "Unknown item %d" % it["i"], "count": it.get("c") or 0, "w": w, "h": h,
            "level": t.get("reqlv", 0), "kind": t.get("kind", "?"), "grade": SK.OPT_TO_RANK[min(len(it["o"]), 4)],
            "sockets": [(I.table().get(s) or {}).get("name", "Item %d" % s) if s else "" for s in it["s"]],
            "options": [_option(o) for o in it["o"]]}


def _grid(bag):
    out = []
    for pos, it in sorted(bag.entries, key=lambda e: e[0]):
        page, x, y = bag.pos_split(pos)
        out.append(dict(describe(it), page=page, x=x, y=y))
    return {"pages": max([bag.PAGES] + [e["page"] + 1 for e in out]), "w": bag.W, "h": bag.H, "items": out}


def view(ch):
    """Everything on one character.  Works on a copy: looking changes nothing."""
    ch = {k: copy.deepcopy(ch[k]) for k in ("name", "money", "storage_money", "bag_pages", "suit", "bag", "storage", "pet_bag", "cursor") if k in ch}
    worn = [dict(describe(it), pos=p, slot=SLOTS.get(p, "Slot %d" % p)) for p, it in ch.get("suit", [])]
    worn.sort(key=lambda e: ORDER.get(e["pos"], 99))
    return {"name": ch.get("name"), "money": ch.get("money", 0), "storage_money": ch.get("storage_money", 0), "equipment": worn,
            "cursor": describe(ch["cursor"]) if ch.get("cursor") else None,
            "bag": _grid(I.Bag(ch)), "storage": _grid(I.Storage(ch)), "pet_bag": _grid(I.PetBag(ch))}


def wipe(world, cid, by="?"):
    """Empties the bag of a character, online or not.  Returns (name, number of things) or None when there is no such character."""
    sess = world.players.get(cid)
    ch = sess.ch if sess else world.db.char(cid)
    if not ch:
        return None
    if sess and getattr(sess, "trade", None):
        sess.trade_drop()
    gone = [copy.deepcopy(e) for e in I.Bag(ch).entries]
    held = ch.get("cursor")
    if not gone and not held:
        return ch["name"], 0
    os.makedirs(os.path.dirname(WIPED), exist_ok=True)
    with open(WIPED, "a", encoding="utf-8") as f:                               # written first: nothing is lost without a trace
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "by": by, "char": ch["id"], "name": ch["name"], "bag": gone, "cursor": held}) + "\n")
        f.flush(); os.fsync(f.fileno())
    ch["bag"], ch["cursor"] = [], None
    world.db.save_char(ch)
    if sess:
        for e in gone:
            sess.send_cell_taken(e)
        if held:
            sess.send(0x5020008, bytes(16))                                     # the thing on the cursor goes (0x6fca60)
        if hasattr(sess, "quest_sync_items"):
            sess.quest_sync_items()
    log.warning("%s wiped the inventory of %s (%d things)", by, ch["name"], len(gone) + bool(held))
    return ch["name"], len(gone) + bool(held)
