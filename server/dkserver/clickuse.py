"""A right click on a thing that has no use of its own (inventory.on_use_item): gear is put on, everything else says what it is for.

The A6 client sends CQUse_Item for every thing in the bag and shows nothing when the server refuses, so a click that did nothing
looked like a broken item.  wear() swaps with what is worn; the client only knows "take this cell away" and "here is a thing" (which it
puts on when the place is free), so that is how it is told."""
import logging, struct

from . import items as I

log = logging.getLogger("inv")

WORN = (2, 5, 6)                                                                # jewellery, armor and costumes, wings / mounts / amulets
HANDS = (0x40f, 0x410, 0x413, 0x41e, 0x41f)                                     # arrows, bolts, fishing rods
COSTUME = 0x50a
FORTIFY = "%s is used in the fortify window of a Blacksmith."
SOCKET = "%s is used in the socket window of a Blacksmith."
HINTS = {0x004: "%s is a quest item. Take it to the one who asked for it.", 0x005: "%s is for a quest or an exchange. Take it to the one who wants it.",
         0x100: "Pick %s up and drop it on gear in your bag that has an empty socket.", 0x101: FORTIFY, 0x102: SOCKET, 0x10b: SOCKET,
         0x10c: "%s is used to create options on gear, in the option window of a Blacksmith.", 0x112: "%s is used in the sealing window.",
         0x103: "%s is a pass for watching a battle. Talk to the observer NPC.", 0x10a: "%s is a pass for watching a battle. Talk to the observer NPC.",
         0x006: "You have no strength points to take back.", 0x007: "You have no health points to take back.",
         0x008: "You have no dexterity points to take back.", 0x009: "You have no spirit points to take back."}


def cls(t):
    return (t.get("type") or 0) << 8 | (t.get("code") or 0)


def wearable(t):
    from . import pets
    return t["kind"] in ("weapon", "armor") or (t["kind"] in ("etc", "cash") and not pets.is_pet_item(t["idx"]) and not t["name"].startswith("[?]")
                                                and (t["type"] in WORN or cls(t) in HANDS))


def why_not(sess, t):
    """What keeps this character from wearing it, or None."""
    ch, bits = sess.ch, (t.get("job") or "").replace("-", "")
    if ch["cls"] >= len(bits) or bits[ch["cls"]] != "1":
        return "%s is not for your class." % t["name"]
    if ch["level"] < t.get("reqlv", 0):
        return "%s requires level %d." % (t["name"], t["reqlv"])
    names = {"str": "strength", "dex": "dexterity", "con": "health", "spr": "spirit"}
    need = [(names.get(s, s), v) for s, v in I.requests(t["idx"]).items() if sess.stat(s) < v]
    return "%s requires %s." % (t["name"], " and ".join("%d %s" % (v, s) for s, v in need)) if need else None


def wear(sess, e, t):
    """Put the bag entry on; what was worn there goes into the bag."""
    from .inventory import AUTO_EQUIP_ORDER
    it, why = e[1], why_not(sess, t)
    if why:
        sess.sys_msg(why)
        return False
    if cls(t) == COSTUME:
        sess.sys_msg("Pick %s up and drop it on the costume slot." % t["name"])
        return False
    if sess.auto_equip_pos(it) is not None:
        sess.swap_entry("bag", e, it)
        return True
    ch = sess.ch
    for places in [(p,) for p in AUTO_EQUIP_ORDER] + [(4, 5)]:                  # every place is taken: the first that will do, or both hands
        off = [x for x in ch["suit"] if x[0] in places]
        if len(off) < len(places):
            continue
        trial = dict(ch, bag=[list(x) for x in ch["bag"] if x[0] != e[0]])      # would it all fit?
        keep, ch["suit"] = ch["suit"], [x for x in ch["suit"] if x[0] not in places]
        fits = sess.auto_equip_pos(it) in places and all(I.Bag(trial).add(dict(I.norm(x[1]))) is not None for x in off)
        ch["suit"] = keep
        if not fits:
            continue
        sess.take_entry("bag", e)
        for x in off:
            sess.before_suit_leaves(x[0])
            ch["suit"].remove(x); sess.send(0x509000d, struct.pack("<I", x[0]) + bytes(12)); sess.put_in_bag(x[1])
        sess.give_item(it, quiet_fail=True)
        log.info("%s changed %s for %s", ch["name"], ", ".join(I.name(x[1]) for x in off), I.name(it))
        return True
    sess.sys_msg("%s does not go with what you are wearing, or your bag has no room for what you take off." % t["name"])
    return False


def hint(sess, t):
    """What a thing is for, when a click on it did nothing."""
    if t["name"].startswith("[?]"):
        sess.sys_msg("%s has no use on this server yet." % t["name"][3:].strip())
        return
    text = HINTS.get(cls(t)) if t["kind"] in ("etc", "cash") else None
    if text:
        sess.sys_msg(text % t["name"] if "%s" in text else text)
