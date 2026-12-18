"""Deka-Pets (D-shop 'Functional' tab) — Full Native Client + Server Implementation.

Item lifecycle (item/petitem_shape.csv):
  egg (60090 Woody / 60093 Wiki / 60096 Ariel)  --right click: hatch-->  medal (60091 / 60094 / 60097, 30 days)
  medal --30 days expire-->  sleeping medal (60092 / 60095 / 60098)  --Awakening Ocarina (60089)-->  medal, 30 more days

Rules (Stringtable_PetUI.txt & Pet summoning wrong.txt):
  - One hatched pet per player (checked across suit, bag, storage, and pet_bag).
  - Hatched pet medal must be equipped in an accessory suit slot (6, 7, 19, 20) to summon.
  - Summoning / unsummoning uses the 3000ms charge-up delay bar (btn_callpet / 'T' / .pet) and official
    pet summon VFX (40,7,1,5 charge aura; 40,7,1,1 Woody/Wiki burst; 40,7,1,6 Ariel burst).
  - Moving, taking damage, dying, or unequipping the pet medal cancels the charge-up; unequipping an active
    pet despawns it immediately.
  - Pets NEVER attack; they follow their owner and gather loot matching the 10-flag filter settings.
  - DIL is always picked up directly into the player's money when AutoPick is ON (no item filter needed).
  - Quest items are NEVER picked up or stored in the pet bag.
  - Looted items go into the pet's 40-slot (10x4) PetBag FIRST, then overflow into the player's main bag.
  - Hatched/sleeping pets cannot be stored in stash, sold to NPC shops, or traded; sleeping pets cannot be
    summoned and items cannot be deposited into their bag while sleeping (withdrawing is still allowed).

Client/Server Pet Protocol (implemented in client via re/patches/pet_features.py):
  C->S 0x52e0000                       Toggle pet summon / unsummon (btn_callpet / hotkey T)
  S->C 0x52e0001 {u8 mode, u16 dur}    Start/cancel delay bar (4=summon, 5=unsummon, 0=cancel)
  C->S 0x52e0002 {u8 mode}             Delay bar finished -> spawn / despawn pet + burst VFX
  C->S 0x52e0003                       Cancel delay bar
  C->S 0x52e0004                       Request Pet UI state & 40-slot PetBag sync (btn_petmenu / hotkey Y)
  S->C 0x52e0005 {hdr 76B}             Pet UI header: portrait, name, lifetime, 10-bit flags, clear_cursor
  S->C 0x52e0009 {u8 last, u8 n, ...}  Chunked PetBag items (up to 16 items/pkt, 38B/item: x, y, raw_36)
  C->S 0x52e0006 {char name[24]}       Rename pet
  C->S 0x52e0007 {u16 flags}           Save 10-bit filter settings
  C->S 0x52e0008 {u8 x, u8 y, u8 btn}  PetBag slot click (withdraw to player bag or deposit cursor item)
"""
import logging
import struct
import time

from . import items as I

log = logging.getLogger("pets")

LIFE = 30 * 86400
OCARINA = 60089
SUMMON_DELAY_MS = 3000
SUIT_SLOTS = (6, 7, 19, 20)
NAME_MAX = 16

# egg_id -> (awake_id, asleep_id, servant_idx, default_name, portrait_idx, burst_vfx_state)
# portrait_idx matches ui_petinvenwnd.txt & com/imagetable.txt: 1=Woody(pet,6), 2=Ariel(pet,7), 3=Wiki(pet,8)
# burst_vfx_state matches PC::SetVehicleState hook: 10=charge aura(3186), 11=Woody/Wiki(3185), 12=Ariel(3187)
EGGS = {
    60090: (60091, 60092, 4901, "Woody", 1, 11),
    60093: (60094, 60095, 4902, "Wiki",  3, 11),
    60096: (60097, 60098, 4903, "Ariel", 2, 12),
}


def _a11_pets():
    """data/a11_pets.json (tools/port_pets.py): the pets of the A11 client, same fields as EGGS; portrait 0 = no picture."""
    import json, os
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "a11_pets.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return {int(k): tuple(v) for k, v in json.load(f).items()}


EGGS.update(_a11_pets())
AWAKE = {v[0]: k for k, v in EGGS.items()}
ASLEEP = {v[1]: k for k, v in EGGS.items()}

VFX_CHARGE = 10
MODE_CANCEL = 0
MODE_SUMMON = 4
MODE_UNSUMMON = 5

# 10-bit UI filter bitmask
FLAG_AUTOPICK  = 0x0001
FLAG_NORMAL    = 0x0002
FLAG_ACCESSORY = 0x0004
FLAG_MAGIC     = 0x0008
FLAG_NOBLE     = 0x0010
FLAG_DIVINE    = 0x0020
FLAG_LEGEND    = 0x0040
FLAG_ARGATE    = 0x0080
FLAG_SOCKET    = 0x0100
FLAG_ETC       = 0x0200
FLAGS_ALL      = 0x03ff

RANK_FLAGS = (FLAG_NORMAL, FLAG_MAGIC, FLAG_NOBLE, FLAG_DIVINE, FLAG_LEGEND)
RANKS = ("normal", "magic", "noble", "divine", "legend")
RANK_TO_FLAG = dict(zip(RANKS, RANK_FLAGS))

DEFAULT = {
    "flags": FLAGS_ALL,
    "ignore": [],
    "radius": 8,
}

FOLLOW = 2.0
PICK_REACH = 1.2
PET_BAG_CELLS = 40


# ---------- item classification ----------
def is_pet_item(idx):
    return idx in EGGS or idx in AWAKE or idx in ASLEEP


def is_quest_item(idx):
    """Quest drops/items in itemetc.csv (Type=0, Code=4 or 5): never picked up or stored in pet bag."""
    t = I.table().get(idx)
    return bool(t and t.get("type") == 0 and t.get("code") in (4, 5))


def is_argate(idx):
    """Fortifying stones (9901 Copper / 9902 Gold / 9903 Silver Argate): Type=1, Code=1."""
    t = I.table().get(idx)
    return bool(t and t.get("type") == 1 and t.get("code") == 1)


def is_socket_stone(idx):
    """Socket stones (itemetc Type=1, Code=0)."""
    t = I.table().get(idx)
    return bool(t and t.get("type") == 1 and t.get("code") == 0)


def is_accessory(idx):
    """Rings / necklaces / earrings (itemetc Type=2)."""
    t = I.table().get(idx)
    return bool(t and t.get("type") == 2)


# ---------- settings & lookup ----------
def settings(ch):
    """Return ch['pet'] normalized with 10-bit 'flags' (migrating any legacy keys cleanly)."""
    pet = ch.setdefault("pet", {})
    if "flags" not in pet:
        fl = FLAGS_ALL
        if pet.get("equip") is False:
            fl &= ~(FLAG_NORMAL | FLAG_MAGIC | FLAG_NOBLE | FLAG_DIVINE | FLAG_LEGEND | FLAG_ACCESSORY)
        elif "ranks" in pet:
            for r, bit in RANK_TO_FLAG.items():
                if r not in pet["ranks"]:
                    fl &= ~bit
        if pet.get("etc") is False:
            fl &= ~(FLAG_ARGATE | FLAG_SOCKET | FLAG_ETC)
        pet["flags"] = fl
    else:
        pet["flags"] = int(pet["flags"]) & FLAGS_ALL
    pet.setdefault("ignore", [])
    pet.setdefault("radius", DEFAULT["radius"])
    return pet


def pet_name(it):
    egg = AWAKE.get(it["i"]) or ASLEEP.get(it["i"]) or it["i"]
    return it.get("pn") or EGGS.get(egg, (0, 0, 0, "Pet", 0, 11))[3]


def rename(sess, text):
    """Give the pet the player wears (or carries) a name: it is kept in that medal, so every pet has its own.  -> the name or None"""
    owned = owned_pet(sess.ch)
    name = "".join(c for c in text.strip() if 32 <= ord(c) < 127 and c not in "<>")[:NAME_MAX].strip()      # <..> is markup over a head
    if not owned or not name:
        return None
    owned[1][1]["pn"] = name
    worn = equipped_awake_pet(sess.ch)
    if pet_of(sess) and worn:                       # everyone sees it come back under its new name
        despawn(sess)
        spawn(sess, worn)
    sess.save()
    send_pet_ui(sess)
    log.info("%s named the pet %s", sess.ch["name"], name)
    return name


def pet_portrait(it):
    egg = AWAKE.get(it["i"]) or ASLEEP.get(it["i"])
    return EGGS[egg][4] if egg in EGGS else 0


def pet_burst_vfx(it):
    egg = AWAKE.get(it["i"]) or ASLEEP.get(it["i"])
    return EGGS[egg][5] if egg in EGGS else 11


def find_pets(ch, which):
    """[(where, entry)] for worn ('suit') and carried ('bag') items in `which`."""
    out = []
    for where in ("suit", "bag"):
        for e in ch.get(where, []):
            if I.norm(e[1])["i"] in which:
                out.append((where, e))
    return out


def owns_hatched_pet(ch):
    """Check suit, bag, storage, and pet_bag for any awake or sleeping pet medal."""
    all_hatched = set(AWAKE) | set(ASLEEP)
    for key in ("suit", "bag", "storage", "pet_bag"):
        for _, it in ch.get(key, []):
            if I.norm(it)["i"] in all_hatched:
                return True
    return False


def equipped_pet(ch, which=None):
    """Return (suit_pos, entry) for a pet medal equipped in accessory suit slots (6, 7, 19, 20), else None."""
    which = which if which is not None else (set(AWAKE) | set(ASLEEP))
    for e in ch.get("suit", []):
        if e[0] in SUIT_SLOTS and I.norm(e[1])["i"] in which:
            return e[0], e
    return None


def equipped_awake_pet(ch):
    """Return the item dict of the currently equipped awake pet medal, or None."""
    eq = equipped_pet(ch, AWAKE)
    return eq[1][1] if eq else None


def owned_pet(ch):
    """Return (where, entry, is_awake) preferring equipped medal first, then carried in bag."""
    eq = equipped_pet(ch)
    if eq:
        it = eq[1][1]
        return ("suit", eq[1], it["i"] in AWAKE)
    for which, awake in ((AWAKE, True), (ASLEEP, False)):
        found = find_pets(ch, which)
        if found:
            return (found[0][0], found[0][1], awake)
    return None


def active_pet(ch):
    """Backwards-compatible helper: returns equipped awake pet item dict (must be equipped!)."""
    return equipped_awake_pet(ch)


def format_life(it, is_awake):
    if not it:
        return "00 Day(s) 00 Hour(s)"
    if not is_awake:
        return "Sleeping"
    x = it.get("x")
    if not x:
        return "30 Day(s) 00 Hour(s)"
    rem = max(0, int(x - time.time()))
    days = rem // 86400
    hours = (rem % 86400) // 3600
    return "%02d Day(s) %02d Hour(s)" % (days, hours)


# ---------- item uses (egg hatch / ocarina wake / right-click medal) ----------
def use_item(sess, e, t):
    """True = consumed / handled ok. Egg: hatch. Ocarina: wake a sleeping pet."""
    ch = sess.ch
    idx = e[1]["i"]
    if idx in EGGS:
        if sess.dead:
            sess.sys_msg("You cannot hatch a pet when you are dead.")
            return False
        if owns_hatched_pet(ch):
            sess.sys_msg("You already own a pet.")
            return False
        awake, _, _, name, _, _ = EGGS[idx]
        new = {"i": awake, "x": int(time.time()) + LIFE, "pn": name}

        def hatch():
            if sess.give_item(new, quiet_fail=True):
                sess.sys_msg("%s has hatched! Equip the medal in an accessory slot and click the Pet button "
                             "(or press T) to summon it." % name)
            else:
                I.PetBag(ch).add(dict(new))
                sess.save()
                sess.sys_msg("%s has hatched, but your bag is full — open the Pet Bag (Y) to take it." % name)
            send_pet_ui(sess)
            log.info("%s hatched %s", ch["name"], name)
        sess._after_use = hatch
        return True

    if idx == OCARINA:
        sleeping = find_pets(ch, ASLEEP)
        if not sleeping:
            sess.sys_msg("You do not own a sleeping pet." if not find_pets(ch, AWAKE) else
                         "Your pet is already awake.")
            return False
        where, pe = sleeping[0]
        egg = ASLEEP[pe[1]["i"]]
        name = pe[1].get("pn") or EGGS[egg][3]
        new = {"i": EGGS[egg][0], "x": int(time.time()) + LIFE, "pn": name}

        def wake():
            sess.swap_entry(where, pe, new)
            sess.sys_msg("%s woke up and will stay with you for 30 more days." % name)
            send_pet_ui(sess)
            log.info("%s woke %s", ch["name"], name)
        sess._after_use = wake
        return True

    if idx in ASLEEP:
        sess.sys_msg("You cannot summon a pet that is sleeping. Use an Ocarina of Awakening to wake it.")
        return False
    if idx in AWAKE:
        start_toggle(sess)
        return False
    return False


def expire(sess):
    """Called by dshop.expire_items: an awake pet whose 30 days ran out falls asleep."""
    now = time.time()
    changed = []
    for where, e in find_pets(sess.ch, AWAKE):
        x = e[1].get("x")
        if x and x <= now:
            egg = AWAKE[e[1]["i"]]
            new = {"i": EGGS[egg][1], "pn": e[1].get("pn")}
            sess.swap_entry(where, e, new)
            changed.append(pet_name(e[1]))
    if changed:
        cancel_delay(sess)
        despawn(sess)
        sess._pet_out = False
        for n in changed:
            sess.sys_msg("%s has fallen into a deep sleep. Use an Ocarina of Awakening to wake it." % n)
        send_pet_ui(sess)
    return bool(changed)


# ---------- VFX & delay bar ----------
def broadcast_vfx(sess, vfx_state):
    """Broadcast S->C 0x52a0008 {cid, vfx_state} to trigger patched PC::SetVehicleState pet VFX."""
    pl = struct.pack("<IB", sess.ch["id"], vfx_state) + bytes(11)
    for q in sess.server.players_on(sess.ch["map"]):
        if q is sess or sess.ch["id"] in getattr(q, "known_pc", ()):
            q.send(0x52a0008, pl)


def send_delay(sess, mode, duration_ms=SUMMON_DELAY_MS):
    """Send S->C 0x52e0001 {u8 mode, u16 duration_ms} to start/cancel client delay bar."""
    sess.send(0x52e0001, struct.pack("<BH", mode, duration_ms) + bytes(13))


def cancel_delay(sess):
    """Cancel any in-progress pet summon/unsummon charge-up cleanly."""
    if getattr(sess, "_pet_delay", None) is not None:
        sess._pet_delay = None
        send_delay(sess, MODE_CANCEL, 0)
        return True
    return False


def start_toggle(sess):
    """Start the 3000ms charge-up bar to summon or unsummon the equipped pet."""
    ch = sess.ch
    if not ch:
        return False
    if sess.dead:
        sess.sys_msg("You cannot summon or unsummon a pet while dead.")
        return False
    if getattr(sess, "_pet_delay", None) is not None:
        sess.sys_msg("You cannot summon or unsummon while doing other activities.")
        return False
    eq = equipped_pet(ch)
    if not eq:
        if find_pets(ch, AWAKE) or find_pets(ch, ASLEEP):
            sess.sys_msg("A pet item has not been equipped. Equip your pet medal in an accessory slot first.")
        else:
            sess.sys_msg("A pet item has not been equipped.")
        return False
    it = eq[1][1]
    if it["i"] in ASLEEP:
        sess.sys_msg("You cannot summon a pet that is sleeping.")
        return False
    currently_out = bool(pet_of(sess)) or bool(getattr(sess, "_pet_out", False))
    mode = MODE_UNSUMMON if currently_out else MODE_SUMMON
    sess._pet_delay = (mode, time.monotonic() + (SUMMON_DELAY_MS / 1000.0) - 0.5)
    send_delay(sess, mode, SUMMON_DELAY_MS)
    broadcast_vfx(sess, VFX_CHARGE)
    log.info("%s started pet %s charge-up (%s)", ch["name"],
             "unsummon" if mode == MODE_UNSUMMON else "summon", pet_name(it))
    return True


def complete_delay(sess, mode):
    """Finish pet summon / unsummon when client delay bar reaches 100%."""
    ch = sess.ch
    cur = getattr(sess, "_pet_delay", None)
    sess._pet_delay = None
    if not ch or sess.dead or not cur or cur[0] != mode:
        return False
    eq = equipped_pet(ch, AWAKE)
    if mode == MODE_SUMMON:
        if not eq:
            sess.sys_msg("A pet item has not been equipped.")
            return False
        it = eq[1][1]
        sess._pet_out = True
        if not pet_of(sess):
            spawn(sess, it)
        broadcast_vfx(sess, pet_burst_vfx(it))
        send_pet_ui(sess)
        return True
    if mode == MODE_UNSUMMON:
        vfx = pet_burst_vfx(eq[1][1]) if eq else 11
        sess._pet_out = False
        despawn(sess)
        broadcast_vfx(sess, vfx)
        send_pet_ui(sess)
        return True
    return False


def on_equipment_changed(sess):
    """Called whenever ch['suit'] changes: cancel charge-up & despawn pet if medal unequipped."""
    ch = sess.ch
    if not ch:
        return
    it = equipped_awake_pet(ch)
    if not it:
        cancel_delay(sess)
        if pet_of(sess) or getattr(sess, "_pet_out", False):
            sess._pet_out = False
            despawn(sess)
            broadcast_vfx(sess, 11)
    else:
        p = pet_of(sess)
        if p and not _is(p, it):
            despawn(sess)
            spawn(sess, it)
    if getattr(sess, "_pet_ui_opened", False):
        send_pet_ui(sess)


# ---------- Pet UI state sync ----------
def send_pet_ui(sess, clear_cursor=False):
    """Send S->C 0x52e0005 (header) + chunked S->C 0x52e0009 (40-slot PetBag items)."""
    ch = sess.ch
    if not ch:
        return
    pet = settings(ch)
    owned = owned_pet(ch)
    if owned:
        _, entry, is_awake = owned
        it = entry[1]
        has_pet = 1 if is_awake else 2
        portrait = pet_portrait(it)
        name_s = pet_name(it)
        life_s = format_life(it, is_awake)
    else:
        has_pet = 0
        portrait = 0
        name_s = "No Pet"
        life_s = "00 Day(s) 00 Hour(s)"
    summoned = 1 if (pet_of(sess) or getattr(sess, "_pet_out", False)) else 0
    flags = int(pet["flags"]) & FLAGS_ALL

    pb = I.PetBag(ch)
    entries = list(pb.entries)[:PET_BAG_CELLS]
    name_b = name_s.encode("latin-1", "replace")[:23].ljust(24, b"\x00")
    life_b = life_s.encode("latin-1", "replace")[:27].ljust(28, b"\x00")

    hdr = struct.pack("<BBBBHH", has_pet, portrait, summoned, 1 if clear_cursor else 0, flags, len(entries))
    sess.send(0x52e0005, hdr + name_b + life_b)

    # Chunk items into packets <= 16 items each (16 + 2 + 16*38 = 626 bytes < 1024B client pkt limit)
    CHUNK = 16
    if entries:
        for i in range(0, len(entries), CHUNK):
            batch = entries[i:i + CHUNK]
            is_last = 1 if (i + CHUNK >= len(entries)) else 0
            body = bytearray(struct.pack("<BB", is_last, len(batch)))
            for pos, item in batch:
                _, x, y = pb.pos_split(pos)
                body.extend(struct.pack("<BB", x, y))
                body.extend(I.raw(item))
            sess.send(0x52e0009, bytes(body))


# ---------- the pet actor ----------
def _servant_cls():
    from .servants import Servant

    class Pet(Servant):
        is_pet = True

        def __init__(self, world, owner, idx, oid, name):
            super().__init__(world, owner, idx, oid)
            self.ch["name"] = name
            self.loot = None

        def defense(self):
            return 1e9

        def appear(self):
            # 0x5190000 +0 = owner id. The client (FUN_00539920) opens the attack-servant HUD (bottom right:
            # HP bar + attack/follow commands of the Vicious Summoner's servants) when the owner is the local
            # player. Loot pets are not combat servants: send owner 0 so they appear as plain actors, no HUD.
            # +60: the name this pet was given; the client itself only knows the one of servant.csv (a11ui/pets.cpp).
            pkt = bytearray(super().appear())
            pkt[0:4] = bytes(4)
            return bytes(pkt) + self.ch["name"].encode("latin-1", "replace")[:NAME_MAX].ljust(24, b"\0")

    return Pet


def pet_of(sess):
    p = getattr(sess, "pet_actor", None)
    return p if p and p.oid in sess.server.servants else None


def _is(p, it):
    """Does the actor show this medal?  Two pets of one kind differ by their names."""
    return p.idx == EGGS[AWAKE[it["i"]]][2] and p.ch["name"] == pet_name(it)


def despawn(sess):
    p = pet_of(sess)
    if p:
        sess.server.servant_remove(p)
    sess.pet_actor = None


def spawn(sess, it):
    w = sess.server
    egg = AWAKE[it["i"]]
    Pet = _servant_cls()
    p = Pet(w, sess, EGGS[egg][2], w.new_oid(), pet_name(it))
    w.servants[p.oid] = p
    sess.pet_actor = p
    for q in w.players_on(sess.ch["map"]):
        if q.dist(p.x, p.y) <= 40:
            q.known.add(p.oid)
            q.send(0x5190000, p.appear())
    log.info("%s's pet %s out (%d)", sess.ch["name"], p.ch["name"], p.oid)


def tick(sess, now):
    """Keep an actively summoned pet in step with map warps, death, and equipment."""
    ch = sess.ch
    it = equipped_awake_pet(ch)
    p = pet_of(sess)
    if sess.dead:
        cancel_delay(sess)
        if p:
            despawn(sess)
        sess._pet_out = False
        return
    want = bool(it) and bool(getattr(sess, "_pet_out", False)) and sess.in_world
    if p and (not want or p.ch["map"] != ch["map"] or not _is(p, it)):
        despawn(sess)
        p = None
    # After a map warp while summoned, wait briefly for client map load to settle before re-appearing
    if want and not p and now >= max(getattr(sess, "_pet_respawn", 0), getattr(sess, "entered_at", 0) + 3):
        sess._pet_respawn = now + 3
        spawn(sess, it)


# ---------- loot AI (never attacks; PetBag first, then player bag overflow) ----------
def ai(world, p, now, dt):
    """servant_tick hook for pets: follow owner and gather wanted loot (never attacks)."""
    from .world import ST_STAND
    o = p.owner
    mp = world.map(p.ch["map"])
    ch = o.ch
    pet = settings(ch)
    od = p.dist(*o.pos)
    if od > 30:
        p.x, p.y = o.pos[0] + 1.0, o.pos[1]
        p.loot = None
        p.moving = False
        world.monster_move(mp, p, p.x, p.y, ST_STAND)
        return
    g = mp.ground.get(p.loot) if p.loot else None
    if g is None or not wants(pet, g, o):
        p.loot = None
        g = None
        if (pet["flags"] & FLAG_AUTOPICK) and now >= getattr(p, "_next_scan", 0):
            p._next_scan = now + 0.4
            best = None
            for gid, cand in mp.ground.items():
                d = o.dist(cand["x"], cand["y"])
                if d <= pet["radius"] and wants(pet, cand, o) and (best is None or d < best[0]):
                    best = (d, gid, cand)
            if best:
                p.loot, g = best[1], best[2]
    if g is not None:
        tx, ty = g["x"], g["y"]
        d = p.dist(tx, ty)
        if d <= PICK_REACH:
            _pick(world, o, p, mp, p.loot, g)
            p.loot = None
            return
        _step(world, mp, p, tx, ty, d, p.st["run"] * 1.5, now, dt, stop=0.3)
        return
    if od > FOLLOW + 1.0:
        _step(world, mp, p, o.pos[0], o.pos[1], od, p.st["run"] * 1.2, now, dt, stop=FOLLOW)
    elif p.moving:
        p.moving = False
        world.monster_move(mp, p, p.x, p.y, ST_STAND)


def _step(world, mp, p, tx, ty, d, speed, now, dt, stop):
    from .world import ST_MOVE, dir_byte
    dx, dy = tx - p.x, ty - p.y
    step = min(max(0.0, d - stop), speed * dt)
    p.x += dx / d * step
    p.y += dy / d * step
    p.dir = dir_byte(dx, dy)
    turned = p.move_dir is None or abs(((p.dir - p.move_dir + 128) & 0xFF) - 128) >= 6
    if not p.moving or (turned and now - p.last_move_sent >= 0.4):
        p.moving = True
        p.last_move_sent = now
        world.monster_move(mp, p, p.x, p.y, ST_MOVE, speed=speed, run=1)


def wants(pet, g, owner):
    """Exact 10-flag filter matching ui_petinvenwnd.txt:
      - AutoPick OFF -> pick up nothing.
      - DIL -> ALWAYS picked up when AutoPick ON.
      - Quest items -> NEVER picked up.
      - Equipment (weapons/armors) -> Normal/Magic/Noble/Divine/Legend by rank (0..4).
      - Accessories (Type=2) -> FLAG_ACCESSORY.
      - Argates (Type=1, Code=1) -> FLAG_ARGATE.
      - Socket Stones (Type=1, Code=0) -> FLAG_SOCKET.
      - Misc/Etc -> FLAG_ETC.
    """
    flags = int(pet.get("flags", FLAGS_ALL))
    if not (flags & FLAG_AUTOPICK):
        return False
    if g.get("owner") not in (None, owner.ch["id"]) and \
            time.monotonic() - g.get("dropped_at", 0) < owner.server.GRACE_PERIOD:
        return False
    if g["kind"] == "money":
        return pet.get("money") is not False
    idx = I.norm(g["item"])["i"]
    if is_quest_item(idx) or is_pet_item(idx):
        return False
    t = I.table().get(idx) or {}
    if t.get("kind") in ("weapon", "armor"):
        r = min(4, max(0, int(t.get("rank") or 0)))
        if not (flags & RANK_FLAGS[r]):
            return False
    elif is_accessory(idx):
        if not (flags & FLAG_ACCESSORY):
            return False
    elif is_argate(idx):
        if not (flags & FLAG_ARGATE):
            return False
    elif is_socket_stone(idx):
        if not (flags & FLAG_SOCKET):
            return False
    else:
        if not (flags & FLAG_ETC):
            return False
    name = (t.get("name") or "").lower()
    return not any(w in name for w in pet.get("ignore", []))


def _pick(world, o, p, mp, gid, g):
    """Loot into PetBag FIRST, then overflow into player's main bag SECOND (DIL -> player money)."""
    ch = o.ch
    if g["kind"] == "money":
        world.ground_remove(ch["map"], gid)
        o.add_money(g["amount"])
        return
    item = I.norm(dict(g["item"]))
    if is_quest_item(item["i"]) or is_pet_item(item["i"]):
        return
    pb = I.PetBag(ch)
    if pb.add(dict(item)) is not None:
        world.ground_remove(ch["map"], gid)
        o.save()
        if getattr(o, "_pet_ui_opened", False):
            send_pet_ui(o)
        o.sys_msg("%s picked up %s (stored in Pet Bag)." % (p.ch["name"], I.name(item)))
        return
    if o.give_item(dict(item), quiet_fail=True):
        world.ground_remove(ch["map"], gid)
        return
    if now_full_warned(o):
        o.sys_msg("%s's bag and your inventory are full." % p.ch["name"])


def now_full_warned(o):
    t = time.monotonic()
    if t >= getattr(o, "_pet_full_msg", 0):
        o._pet_full_msg = t + 30
        return True
    return False


# ---------- GameSession Mixin (client 0x52e0000..0x52e0008 handlers) ----------
class PetMixin:
    MOD_HANDLERS = {
        0x52e0000: "on_pet_toggle",
        0x52e0002: "on_pet_delay_done",
        0x52e0003: "on_pet_delay_cancel",
        0x52e0004: "on_pet_ui_req",
        0x52e0006: "on_pet_rename",
        0x52e0007: "on_pet_set_flags",
        0x52e0008: "on_pet_slot_click",
    }
    MOD_NAMES = {
        0x52e0000: "CQ_PET_TOGGLE",
        0x52e0001: "SA_PET_DELAY",
        0x52e0002: "CQ_PET_DELAY_DONE",
        0x52e0003: "CQ_PET_DELAY_CANCEL",
        0x52e0004: "CQ_PET_UI_REQ",
        0x52e0005: "SA_PET_UI_HDR",
        0x52e0006: "CQ_PET_RENAME",
        0x52e0007: "CQ_PET_SET_FLAGS",
        0x52e0008: "CQ_PET_SLOT_CLICK",
        0x52e0009: "SA_PET_UI_ITEMS",
    }

    async def on_pet_toggle(self, p, f8):
        if self.ch:
            start_toggle(self)

    async def on_pet_delay_done(self, p, f8):
        if self.ch and len(p) >= 1:
            complete_delay(self, p[0])

    async def on_pet_delay_cancel(self, p, f8):
        if self.ch:
            cancel_delay(self)

    async def on_pet_ui_req(self, p, f8):
        if not self.ch:
            return
        self._pet_ui_opened = True
        send_pet_ui(self)

    async def on_pet_rename(self, p, f8):
        if not self.ch:
            return
        if getattr(self, "_pet_delay", None) is not None:
            self.sys_msg("You cannot set a name while summoning a pet.")
            return
        if not owned_pet(self.ch):
            self.sys_msg("You do not own a hatched pet item.")
            return
        name = rename(self, bytes(p[:24]).split(b"\x00", 1)[0].decode("latin-1", "replace"))
        self.sys_msg("Your pet is now named %s." % name if name else "Please enter a valid pet name.")

    async def on_pet_set_flags(self, p, f8):
        if not self.ch or len(p) < 2:
            return
        fl = struct.unpack_from("<H", p, 0)[0] & FLAGS_ALL
        pet = settings(self.ch)
        pet["flags"] = fl
        self.save()
        self.sys_msg("Pet loot settings saved.")
        send_pet_ui(self)

    async def on_pet_slot_click(self, p, f8):
        """Handle clicking or dropping onto a cell (x, y) of slotbag in ui_petinvenwnd.txt."""
        if not self.ch or len(p) < 3:
            return
        x, y, btn = p[0], p[1], p[2]
        if x >= I.PetBag.W or y >= I.PetBag.H:
            return
        ch = self.ch
        pb = I.PetBag(ch)
        cur = ch.get("cursor")
        if cur:
            owned = owned_pet(ch)
            if not owned:
                self.sys_msg("You do not own a hatched pet item.")
                return
            if not owned[2]:
                self.sys_msg("You cannot store items while the pet is sleeping.")
                return
            ci = I.norm(cur)["i"]
            if is_pet_item(ci) or is_quest_item(ci):
                self.sys_msg("Quest items and pet items cannot be stored in the pet inventory.")
                return
            pos = pb.pos_join(0, x, y)
            placed = False
            if btn == 3 and pb.overlaps(pos, cur) == []:
                pb.entries.append([pos, I.norm(dict(cur))])
                placed = True
            elif pb.add(dict(cur)) is not None:
                placed = True
            if not placed:
                self.sys_msg("Pet inventory is full.")
                return
            ch["cursor"] = None
            self.save()
            send_pet_ui(self, clear_cursor=True)
            return

        # Empty cursor -> withdraw clicked item from PetBag into player's main bag
        pos = pb.pos_join(0, x, y)
        e = pb.at(pos)
        if not e:
            return
        if not self.give_item(dict(e[1]), quiet_fail=True):
            self.sys_msg("Your inventory is full.")
            return
        pb.remove(e)
        self.save()
        send_pet_ui(self)


# ---------- chat commands (synced 1:1 with UI flags & PetBag) ----------
def pet_bag_cmd(sess, a, say):
    ch = sess.ch
    pb = I.PetBag(ch)
    if not a:
        if not pb.entries:
            return say(sess, "The pet's bag is empty.")
        return say(sess, "Pet bag (%d/%d): %s  |  .pet bag take  /  .pet bag put <name>" %
                   (len(pb.entries), PET_BAG_CELLS,
                    ", ".join("%s%s" % (I.name(i), " x%d" % i["c"] if i.get("c", 0) > 1 else "")
                              for _, i in pb.entries)))
    if a[0] == "take":
        moved = 0
        for e in list(pb.entries):
            if sess.give_item(dict(e[1]), quiet_fail=True):
                pb.remove(e)
                moved += 1
        sess.save()
        send_pet_ui(sess)
        return say(sess, "Took %d item(s) from the pet%s." % (moved, "; your bag is full" if pb.entries else ""))
    if a[0] == "put" and len(a) >= 2:
        owned = owned_pet(ch)
        if not owned or not owned[2]:
            return say(sess, "You cannot store items while the pet is sleeping or unhatched.")
        w = " ".join(a[1:]).lower()
        for e in list(sess.bag().entries):
            ci = e[1]["i"]
            t = I.table().get(ci) or {}
            if w in (t.get("name") or "").lower() and not is_pet_item(ci) and not is_quest_item(ci):
                item = dict(e[1])
                if pb.add(dict(item)) is None:
                    return say(sess, "The pet's bag is full.")
                sess.take_bag_item(ci, e[1].get("c") or 1)
                sess.save()
                send_pet_ui(sess)
                return say(sess, "The pet now carries %s." % I.name(item))
        return say(sess, "No %r in your bag (pet/quest items cannot be stored)." % w)
    say(sess, ".pet bag | .pet bag take | .pet bag put <name>")


def command(sess, a, say):
    from .gm import _say
    say = say or _say
    ch = sess.ch
    pet = settings(ch)
    owned = owned_pet(ch)
    it = owned[1][1] if owned else None
    if not a:
        start_toggle(sess)
        return
    if a[0] == "loot" and len(a) >= 3:
        on = a[2] in ("on", "1", "yes")
        target_map = {
            "auto": FLAG_AUTOPICK, "on": FLAG_AUTOPICK,
            "equip": FLAG_NORMAL | FLAG_MAGIC | FLAG_NOBLE | FLAG_DIVINE | FLAG_LEGEND | FLAG_ACCESSORY,
            "accessory": FLAG_ACCESSORY, "argate": FLAG_ARGATE, "socket": FLAG_SOCKET,
            "etc": FLAG_ETC, "all": FLAGS_ALL,
        }
        mask = target_map.get(a[1])
        if mask is not None:
            pet["flags"] = (pet["flags"] | mask) if on else (pet["flags"] & ~mask)
            say(sess, "Pet loot %s: %s" % (a[1], "on" if on else "off"))
            send_pet_ui(sess)
    elif a[0] == "rank" and len(a) >= 3 and a[1] in RANKS + ("all",):
        on = a[2] in ("on", "1", "yes")
        mask = sum(RANK_FLAGS) if a[1] == "all" else RANK_TO_FLAG[a[1]]
        pet["flags"] = (pet["flags"] | mask) if on else (pet["flags"] & ~mask)
        enabled = [r for r in RANKS if pet["flags"] & RANK_TO_FLAG[r]]
        say(sess, "Pet picks up equipment grades: %s" % (", ".join(enabled) or "none"))
        send_pet_ui(sess)
    elif a[0] in ("ignore", "unignore") and len(a) >= 2:
        w = " ".join(a[1:]).lower()
        if a[0] == "ignore" and w not in pet["ignore"]:
            pet["ignore"].append(w)
        elif a[0] == "unignore" and w in pet["ignore"]:
            pet["ignore"].remove(w)
        say(sess, "Pet ignores: %s" % (", ".join(pet["ignore"]) or "nothing"))
    elif a[0] == "radius" and len(a) >= 2 and a[1].isdigit():
        pet["radius"] = max(2, min(12, int(a[1])))
        say(sess, "Pet radius: %d" % pet["radius"])
    elif a[0] == "name" and len(a) >= 2 and it:
        name = rename(sess, " ".join(a[1:]))
        say(sess, "Your pet is now called %s." % name if name else "Please enter a valid pet name.")
    elif a[0] == "bag":
        return pet_bag_cmd(sess, a[1:], say)
    else:
        fl = pet["flags"]
        life = format_life(it, owned[2]) if owned else "-"
        grades = ",".join(r for r in RANKS if fl & RANK_TO_FLAG[r]) or "none"
        say(sess, "%s (%s) | life %s | autopick=%s grades=%s acc=%s argate=%s socket=%s etc=%s | bag %d/%d\n"
                  "Click Pet Face (T) to summon/unsummon, Pet Bag (Y) to open Pet UI, or use .pet commands."
            % (pet_name(it) if it else "No pet",
               "summoned" if pet_of(sess) else ("sleeping" if (owned and not owned[2]) else "idle"),
               life, bool(fl & FLAG_AUTOPICK), grades, bool(fl & FLAG_ACCESSORY),
               bool(fl & FLAG_ARGATE), bool(fl & FLAG_SOCKET), bool(fl & FLAG_ETC),
               len(I.PetBag(ch).entries), PET_BAG_CELLS))
    sess.save()
