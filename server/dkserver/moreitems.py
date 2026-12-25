"""Item uses the A6 client has no window for: it sends each of them as a plain CQUse_Item 0x5000002 (right click).

  class (Type<<8|Code)                        effect
  006-009 Regenerators, 00a Master's Mistake  non-cash versions: same as the cash ones (cashitems.py), no dialog
  005 Camouflage                              one hour without level limits on teleporters
  016 Ocarina of Eternity                     wakes the pet for good        021 Ocarina of Oblivion   pet -> its egg again
  017 New Namer Seed                          the next chat line becomes the character's name
  01d Storage Keeper's Key                    one more warehouse page (A11: a page shared by the account)
  01e Alliance of Glory                       guild mark effect, like Guild of Glory
  024 Shield potions                          give back <Value> points of the shield (shield.py)
  025 Trieste keys                            open a Trieste treasure box (which needs one)
  032-037 percent potions, cards              <Value> % of HP / MP / both
  10d Alchemist's Will                        adds a random option to the piece of gear in the FIRST CELL of the bag
  10e Alchemist's Arrangement                 takes that piece's top option off
  10f / 110 Protectors, 111 Craftsman's T.    armed by the click, used up by the next option craft / fortify
  307 Life Bead                               carried: on respawn the player gets up on the spot with <Value> % HP and MP
  900 cakes and figures                       ornament at the feet (inventory._use_ornament)

Chances and durations A11 keeps on its server are unknown; those marked OWN below are this server's own choice."""
import logging, re, struct, time

from . import items as I

log = logging.getLogger("items+")
CAMO_S = 3600                                   # OWN
OPTION_RATE = 35                                # OWN: percent, times the multiplier in the Will's name
FOREVER = 10 * 365 * 86400
REGEN = {0x006: 0, 0x008: 1, 0x007: 2, 0x009: 3}
NAME_OK = re.compile(r"[A-Za-z0-9]{3,16}$")
# Tickets, vouchers and coins whose tooltip says what they are exchanged for.  A11's exchange NPCs for them are gone from its
# client, so a right click does it: {item: (how many, [items given], DIL given)}.  20 vouchers = 1 map as in A11's quest 1792;
# the other amounts are this server's own.
SWAPS = {**{6109 + k: (20, [6115 + k], 0) for k in range(6)}, 6227: (1, [60008], 0), 6206: (1, [65156], 0), 6237: (1, [60148], 0),
         48773: (1, [], 100_000_000), 48774: (1, [], 10_000_000), 48775: (1, [], 1_000_000), 6708: (10, [6900, 8527], 0), 6709: (10, [6900, 8527], 0),
         6169: (1, "pet", 0), 6701: (1, "voucher", 0)}
VOUCHER_LEVELS = (45, 70, 95, 115, 130)                         # top level of Rabble, Common, Baron, Earl, Duke; above: Ark
# "Collect all the variants": one of each letter of DEKARON from one family -> a treasure box and its key
LETTERS = ("7-year Anniversary Coin ", "Lucky Charm [", "Parca's Letter [")
LETTER_GIFT = [6901, 8527]
KEYS = {"gold": ("gold", "platinum"), "bronze": ("bronze", "brass")}


def percent(name, default):
    """The % in a booster's name (Blacksmith's Talisman 25%), else its normal bonus."""
    m = re.search(r"(\d+)\s*%", name)
    return int(m.group(1)) if m else default


def _run(coro):
    """Drive a handler that never really waits."""
    try:
        coro.send(None)
    except StopIteration:
        pass


def target(sess):
    """(entry, item row) of the gear in the first cell of the bag, or a message and (None, None)."""
    e = sess.bag().at(0)
    t = e and I.table().get(e[1]["i"])
    if not t or t["kind"] not in ("weapon", "armor"):
        sess.sys_msg("Put the weapon or armor into the first cell of your bag, then use this again.")
        return None, None
    return e, t


def refresh(sess, e):
    """Show a changed bag item: the client is given the item anew."""
    it = dict(e[1])
    sess.swap_entry("bag", e, it)


def is_key(t):
    return bool(t) and t["type"] == 0 and t["code"] == 37


def key_for(sess, box):
    """Bag entry of a key that opens this Trieste box; False when the box needs none."""
    n = box["name"].lower()
    metal = next((m for m, b in KEYS.items() if "trieste" in n and "treasure box" in n and "pack" not in n and any(x in n for x in b)), None)
    if not metal:
        return False
    return next((e for e in sess.bag().entries if is_key(I.table().get(e[1]["i"])) and metal in I.table().get(e[1]["i"])["name"].lower()), None)


def letter_family(name):
    f = next((f for f in LETTERS if name.startswith(f)), None)
    return f if f and name[len(f):len(f) + 1] in "DEKARON" else None


def _swap(sess, it):
    import random
    from . import pets
    T, bag = I.table(), sess.bag(); fam = letter_family(it["name"])
    if fam:
        take, missing = [], []
        for ch in "DEKARON":
            hit = next((e[1]["i"] for e in bag.entries if T.get(e[1]["i"])["name"].startswith(fam + ch)), None)
            (take if hit else missing).append(hit or ch)
        if missing:
            sess.sys_msg("Collect the whole word DEKARON. Missing: %s." % ", ".join(missing))
            return False
        cost, give, dil = [(i, 1) for i in take], LETTER_GIFT, 0
    else:
        n, give, dil = SWAPS[it["idx"]]; have = sum(e[1].get("c", 1) or 1 for e in bag.entries if e[1]["i"] == it["idx"])
        if have < n:
            sess.sys_msg("You need %d of %s, you have %d." % (n, it["name"], have))
            return False
        if give == "pet":
            give = [random.choice(list(pets.EGGS))]
        elif give == "voucher":
            give = [6109 + next((k for k, top in enumerate(VOUCHER_LEVELS) if sess.ch["level"] <= top), 5)]
        cost = [(it["idx"], n)]
    from .pcdata import money_room
    if dil and money_room(sess.ch, dil) < dil:
        sess.sys_msg("You cannot carry that much more DIL.")
        return False
    if len(bag.entries) + len(give) > I.bag_pages(sess.ch) * 50:
        sess.sys_msg("Your inventory is full.")
        return False

    def done():
        for i, n in cost:                                       # the click itself took one
            n -= i == it["idx"]
            if n > 0:
                sess.take_bag_item(i, n)
        for g in give:
            sess.give_item(I.new_item(g))
        if dil:
            sess.add_money(dil)
        sess.sys_msg("%s: %s." % (it["name"], ", ".join([T.get(g)["name"] for g in give] + (["{:,} DIL".format(dil)] if dil else []))))
    sess._after_use = done
    return True


def use(sess, e, it):
    """True used, False refused, None not one of these."""
    ch, c, kind = sess.ch, it["type"] << 8 | it["code"], it["kind"]
    if kind not in ("etc", "cash"):
        return None
    if it["idx"] in SWAPS or letter_family(it["name"]):
        return _swap(sess, it)
    if kind == "etc" and e and c in REGEN:
        _run(sess.on_cash_regenerator(struct.pack("<I", REGEN[c]) + I_pos(e) + bytes(8), 0))
        return False                                            # answered: the reply took the item itself
    if kind == "etc" and e and c == 0x00a:
        _run(sess.on_cash_skill_reset(I_pos(e) + bytes(12), 0))
        return False
    if c == 0x013 and kind == "cash":                           # Gold Bait: an itemstatus row like the other baits
        return sess._use_itemstatus(it)
    if c in (0x004, 0x005) and "camouflage" in it["name"].lower() and kind == "cash":      # 005 also holds the Blue Gem (machine fuel)
        ch["camo_until"] = max(time.time(), ch.get("camo_until", 0)) + CAMO_S
        sess.sys_msg("Camouflage: your level is hidden. Teleporters let you go anywhere until %s." % time.strftime("%H:%M", time.localtime(ch["camo_until"])))
        return True
    if c in (0x016, 0x021) and kind in ("cash", "etc"):
        return _pet(sess, c)
    if c == 0x017:
        if sess.current_guild():
            sess.sys_msg("Leave your guild first: its list keeps the old name.")
            return False
        sess.rename_item = it["idx"]
        sess.sys_msg("Type the new name in the chat (3 to 16 letters and digits). Type 'no' to keep the old one.")
        return False                                            # taken when the name is accepted
    if c == 0x01d:
        pages = I.storage_pages(ch)
        from .cashitems import MAX_STORAGE_PAGES
        if pages >= MAX_STORAGE_PAGES:
            sess.sys_msg("Your warehouse is already at its largest.")
            return False
        ch["storage_pages"] = pages + 1
        sess.sys_msg("Your warehouse now has %d pages." % ch["storage_pages"])
        return True
    if c == 0x01e:
        res = sess.apply_guild_mark_effect(int(it.get("event_type", 0)))
        if res:
            sess.sys_msg("Only a guild master can use this.")
        return not res
    if c == 0x024 and it["value"] > 0:
        got = sess.shield_heal(it["value"])
        sess.sys_msg("%s: %d points of shield." % (it["name"], got) if got else "Your shield is full already.")
        return bool(got)
    if c == 0x025:
        for b in sess.bag().entries:
            t = I.table().get(b[1]["i"])
            if t and key_for(sess, t):
                from . import a11items
                if a11items.open_box(sess, b, t, with_key=True):
                    give = sess._after_use

                    def both(idx=t["idx"]):
                        sess.take_bag_item(idx, 1); give()
                    sess._after_use = both
                    return True
                return False
        sess.sys_msg("You carry no treasure box this key fits.")
        return False
    if 0x032 <= c <= 0x037 and it["value"] > 0:
        hp, mp = c in (0x032, 0x034, 0x035, 0x037), c in (0x033, 0x034, 0x036, 0x037)
        now = time.monotonic()
        if now < getattr(sess, "_potion_ready", 0.0) or not (hp and ch["hp"] < sess.max_hp() or mp and ch["mp"] < sess.max_mp()):
            return False
        sess.rest_potions(now)
        for k, on, top in (("hp", hp, sess.max_hp()), ("mp", mp, sess.max_mp())):
            if on:
                ch[k] = min(top, ch[k] + top * it["value"] // 100)
        sess.send_points()
        return True
    if kind == "cash" and c == 0x10d:
        return _craft(sess, it)
    if kind == "cash" and c == 0x10e:
        g, t = target(sess)
        if not g:
            return False
        if not g[1].get("o"):
            sess.sys_msg("%s has no option to remove." % t["name"])
            return False

        def off():
            g[1]["o"] = list(g[1]["o"])[1:]
            refresh(sess, g); sess.sys_msg("The top option of %s is gone." % t["name"])
        sess._after_use = off
        return True
    if kind == "cash" and c in (0x10f, 0x110, 0x111):
        what = {0x10f: "option_safe", 0x110: "fortify_safe", 0x111: "accessory_bonus"}[c]
        if ch.get(what):
            sess.sys_msg("One of these is already waiting for your next attempt.")
            return False
        ch[what] = percent(it["name"], 18) if c == 0x111 else 1
        sess.sys_msg({0x10f: "Your next option craft keeps the old options if it fails.",
                      0x110: "Your next fortify cannot destroy the item.",
                      0x111: "Your next accessory fortify has +%d%% chance." % ch[what]}[c])
        return True
    if c == 0x307:
        sess.sys_msg("Just carry it: when you fall, it lets you get up on the spot.")
        return False
    if c == 0x900:
        return sess._use_ornament(it)
    return None


def I_pos(e):
    return bytes(I.pos_split(e[0]))


def _craft(sess, it):
    import random
    from . import gearrolls
    g, t = target(sess)
    if not g:
        return False
    have = list(g[1].get("o") or ())
    if len(have) >= 4 or not gearrolls.can_roll(t):
        sess.sys_msg("%s cannot take another option." % t["name"])
        return False
    m = re.search(r"(?:x\s?(\d)|(\d)\s?x)\b", it["name"], re.I)
    rate = min(95, OPTION_RATE * int(next(x for x in m.groups() if x)) if m else OPTION_RATE * 2)
    ok = random.uniform(0, 100) < rate
    safe = sess.ch.pop("option_safe", None)

    def done():
        if ok:
            g[1]["o"] = have + gearrolls.roll_options(t, 1)
            msg = "%s: a new option appears (%d%%)." % (t["name"], rate)
        elif have and not safe:
            g[1]["o"] = have[:-1]; msg = "The craft failed (%d%%): %s lost an option." % (rate, t["name"])
        else:
            msg = "The craft failed (%d%%)." % rate
        refresh(sess, g); sess.sys_msg(msg)
        log.info("%s option craft on %s: %s %s", sess.ch["name"], t["name"], rate, ok)
    sess._after_use = done
    return True


def _pet(sess, c):
    from . import pets
    asleep = pets.find_pets(sess.ch, pets.ASLEEP)
    found = asleep or pets.find_pets(sess.ch, pets.AWAKE)
    if not found:
        sess.sys_msg("You have no pet.")
        return False
    where, pe = found[0]
    egg = (pets.ASLEEP if asleep else pets.AWAKE)[pe[1]["i"]]
    name = pe[1].get("pn") or pets.EGGS[egg][3]
    new = {"i": pets.EGGS[egg][0], "x": int(time.time()) + FOREVER, "pn": name} if c == 0x016 else I.new_item(egg)

    def swap():
        if c == 0x021:
            pets.despawn(sess); sess._pet_out = False
        sess.swap_entry(where, pe, new)
        sess.sys_msg("%s will never fall asleep again." % name if c == 0x016 else "%s forgot everything and is an egg again." % name)
        pets.send_pet_ui(sess)
    sess._after_use = swap
    return True


def rename(sess, text):
    """A chat line after a New Namer Seed.  True when it was taken as the name."""
    idx = getattr(sess, "rename_item", None)
    if not idx:
        return False
    sess.rename_item = None
    new = text.strip()
    if new.lower() == "no":
        sess.sys_msg("You keep your name.")
        return True
    if not NAME_OK.match(new):
        sess.sys_msg("A name has 3 to 16 letters and digits. Use the seed again.")
        return True
    if not any(e[1]["i"] == idx for e in sess.bag().entries):
        return True
    if not sess.server.db.rename_char(sess.ch["id"], new):
        sess.sys_msg("This name is taken. Use the seed again.")
        return True
    sess.take_bag_item(idx, 1)
    log.info("%s is now %s", sess.ch["name"], new)
    sess.ch["name"] = new
    sess.reload_character("Your name is now %s. Select your character again." % new)
    return True


def life_bead(sess):
    """On respawn: the percent of a carried Life Bead (it is used up), or 0."""
    for e in sess.bag().entries:
        t = I.table().get(e[1]["i"])
        if t and t["kind"] == "cash" and (t["type"], t["code"]) == (3, 7) and t["value"] > 0:
            sess.take_bag_item(t["idx"], 1)
            sess.sys_msg("%s: you get up on the spot." % t["name"])
            return min(100, t["value"])
    return 0
