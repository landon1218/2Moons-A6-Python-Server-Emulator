"""Buffs from items (food, powders, candies, baits): what an item/itemstatus.csv row really gives and for how long.

The tables alone are not enough:
  * status.csv values come in several units.  The tooltips give the scale (item -> status value -> tooltip):
      HP/MP_RECOVERY_ADD   Eel 13000 for 10 s = "1300 in 10 seconds"                    1/100 point per second
      RESIST_ALL_ADD       Argama -175 = "5%", -250 = "7%", -100 = "3%"                 35 = 1% (from 100 up; 4, 5, 8 are plain %)
      BALANCE_VITALITY_ADD Wormy Loam Cheese -125 = "critical attack power 7%"          15 = 1%        (combat.crit_power)
      BALANCE_DEATHBLOW_ADD 175 = "critical rate 3%"                                    level = 1%     (combat.crit_chance)
  * the packages of the "Great" powders share one 10 minute row, their tooltips say 60 minutes / 1 day / 7 days and
    "duration pauses between logins": those go on after a logout with the time that was left (ch["buffs"]).
  * where the tooltip names a number the table does not have, the tooltip wins (ITEM_OPTS, ROW_OPTS)."""
import logging, re, time

from . import items as I
from .skills import statuses

log = logging.getLogger("items+")
TICK_S = 2                                      # skilleffects.status_tick heals every 2 s
RESIST_UNIT = 35.0
DAY = 86400

ATK = lambda n: [("DAMAGE_PHYSICAL_MUL", n), ("DAMAGE_MAGICAL_MUL", n)]
DEF = lambda n: [("DEFENSE_MUL", n)]
VIT = [("BALANCE_VITALITY_ADD", 50)]
# item -> options its own tooltip promises
ITEM_OPTS = {**{i: DEF(15) for i in (8154, 8155, 8156)}, **{i: DEF(18) for i in (8164, 8489)},           # Great Trieste Water
             **{i: ATK(7) + DEF(12) for i in (8157, 8158, 8159)}, **{i: ATK(7) + DEF(15) for i in (8165, 8490)},  # Great Holy Ghost
             **{i: ATK(3) + DEF(15) for i in (62657, 62658, 62665)},                                     # Holy Ghost Powder
             **{i: VIT for i in (8160, 8161, 8162, 8166, 8491)}}                                         # Invigorating Powder
# itemstatus row -> options its tooltip promises
ROW_OPTS = {216: [("RESIST_POISON_ADD", 5), ("RESIST_CURSE_ADD", 5)],
            220: [("DAMAGE_MAGICAL_MUL", 7), ("DEFENSE_MUL", -5)],
            306: [("DAMAGE_MAGICAL_MUL", 5), ("DEFENSE_MUL", -7), ("PC_DAMAGE_ARMOR_MUL", -7)],
            312: [("DAMAGE_MAGICAL_MUL", 7), ("DEFENSE_MUL", -3), ("PC_DAMAGE_ARMOR_MUL", -3)]}
HOUR_PACKS = (8151, 8154, 8157, 8160)           # "Package A": 60 minutes
KEPT = 0x01C                                    # cash class of the continuous buffs: their time stops at logout


def duration_ms(it, row):
    if it["kind"] == "cash" and it["type"] == 0 and it["code"] == KEPT:
        if it["idx"] in HOUR_PACKS:
            return 3600 * 1000
        if it.get("period"):
            return it["period"] * 1000
    return row["life"] or 10000


def options(it, row):
    """[(option code, value)] in the units StatusMixin.mod() and the formulas use."""
    raw = ITEM_OPTS.get(it["idx"]) or ROW_OPTS.get(it["value"]) or statuses().by_idx.get(row["status"], {}).get("opts", ())
    phys, out = dict(raw).get("DAMAGE_PHYSICAL_MUL"), []
    for code, v in raw:
        if code == "HP_RECOVERY_ADD":
            v = round(v / 100.0 * TICK_S)
        elif code == "MP_RECOVERY_ADD":
            code, v = "ITEM_MP_TICK", round(v / 100.0 * TICK_S)
        elif code == "RESIST_ALL_ADD" and abs(v) >= 100:
            v = round(v / RESIST_UNIT)
        elif code == "RANGE_DAMAGE_RANGECAL_MUL" and phys is not None:
            v -= phys                           # bows already take DAMAGE_PHYSICAL_MUL (world.attack): not 5% twice
        if v:
            out.append((code, v))
    return out


def left_ms(sess, sid):
    return max(0, int((sess.statuses.get(sid, 0) - time.monotonic()) * 1000))


def start(sess, it, row):
    """Start the row's status on the player.  False when the same effect is already running for longer."""
    sid, ms = row["status"], duration_ms(it, row)
    if left_ms(sess, sid) > ms + 1000:
        sess.sys_msg("%s: this effect is already active and lasts longer." % it["name"])
        return False
    opts = options(it, row)
    sess.add_status(sid, ms, opts)
    if it["kind"] == "cash" and it["type"] == 0 and it["code"] == KEPT:
        sess.__dict__.setdefault("_kept_buffs", set()).add(sid)
        remember(sess)
    return True


def tick(sess):
    """Every TICK_S from status_tick: MP over time."""
    mp = sess.mod("ITEM_MP_TICK")
    if mp and not sess.dead:
        sess.ch["mp"] = max(0, min(sess.max_mp(), sess.ch["mp"] + mp))
        sess.send_points()
    if sess.__dict__.get("_kept_buffs"):
        remember(sess)


def remember(sess):
    """ch["buffs"] = [[status, seconds left, options]] of the continuous buffs; saved with the character."""
    own = sess.__dict__.get("_status_opts", {})
    keep = sess.__dict__.get("_kept_buffs", set())
    keep &= set(sess.statuses)
    sess.ch["buffs"] = [[sid, left_ms(sess, sid) // 1000, [list(o) for o in own.get(sid) or ()]] for sid in sorted(keep)]


def restore(sess):
    """After login: the continuous buffs go on with the time that was left."""
    for sid, left, opts in list(sess.ch.get("buffs") or ()):
        if left > 0:
            sess.add_status(sid, int(left) * 1000, [tuple(o) for o in opts] or None)
            sess.__dict__.setdefault("_kept_buffs", set()).add(sid)


# ---------- EXP boosters ----------
# Hunting Master (0x022) and Growth Blessing (0x023): +10% EXP each, "stackable with other EXP bonus items".  The days are in the
# name ("Growth Blessing 7 Days") or the item's period; the plain Growth Blessing says 30 days, Hunting Master does not say (it
# costs the same as the 30 day blessing, so 30 days: this server's own).
BOOSTERS = {34: "hunting_until", 35: "growth_until"}


def booster_seconds(it):
    m = re.search(r"(\d+)\s*Days?\b", it["name"])
    return int(m.group(1)) * DAY if m else it.get("period") or 30 * DAY


def use_booster(sess, it):
    key = BOOSTERS[it["code"]]
    sess.ch[key] = int(max(time.time(), sess.ch.get(key, 0)) + booster_seconds(it))
    sess.sys_msg("%s: +10%% EXP until %s." % (it["name"], time.strftime("%b %d, %H:%M", time.localtime(sess.ch[key]))))
    return True


def booster_bonus(ch):
    now = time.time()
    return sum(0.1 for k in BOOSTERS.values() if ch.get(k, 0) > now)
