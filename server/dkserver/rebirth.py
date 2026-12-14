"""Rebirth system (Infinite Game Replayability).

Once a character reaches formula.ini wMaxLevel (e.g. 250), they can talk to the
Rebirth Master NPC (index 3500) in Braiken Castle or Loa Castle and pick:
  - JobType 45: [Rebirth] Rebirth at max level.
  - JobType 46: [Rebirth Info] Check rebirth status.

Rebirth effects:
  - Requires ch["level"] >= gamedata.max_level()
  - Increments ch["rebirth"] (shown as a [R#] prefix on the character's name)
  - Resets level -> 1, exp -> 0
  - Keeps ALL allocated stats (str/dex/con/spr) and preserves total stat-point
    budget in ch["bonus_statpoint"] so leveling from 1 again grants fresh stat
    points infinitely (and even a Stat Reset preserves all prior rebirth points)
  - Resets all skills back to the class starter skill at Lv. 1 (0 SP at Lv. 1)
  - Grants rewards:
      * +REBIRTH_BONUS_STATS bonus stat points
      * REBIRTH_DIL_BASE * min(rebirth, 10) DIL (clamped to MAX_MONEY)
      * +REBIRTH_DCOINS D-Shop coins
      * REBIRTH_REWARD_ITEM (Gold Argate, index 9902) x1 in bag if space
  - Broadcasts a world announcement and reloads the character so the client
    updates its level, skills, and [R#] name prefix cleanly.
"""
import logging
from . import pcdata, items as I
from .gamedata import max_level

log = logging.getLogger("rebirth")

REBIRTH_NPC_INDEX = 3500
REBIRTH_JOB_DO = 45
REBIRTH_JOB_INFO = 46
REBIRTH_NPC_JOBS = (REBIRTH_JOB_DO, REBIRTH_JOB_INFO)

REBIRTH_BONUS_STATS = 25
REBIRTH_DIL_BASE = 1_000_000
REBIRTH_DCOINS = 500
REBIRTH_REWARD_ITEM = 9902  # Gold Argate


def rebirth_reward_dil(rebirth_level):
    return REBIRTH_DIL_BASE * max(1, min(int(rebirth_level), 10))


def _clear_skills_for_rebirth(ch):
    """Reset skills back to level-1 state (starter skill only, 0 SP spent)."""
    starter = pcdata.STARTER_SKILLS.get(ch["cls"])
    ch["skills"] = [[starter, 1]] if starter else []
    ch["skill_slots"] = [[0, starter]] if starter else []
    ch["skill_spent"] = 0
    ch["bonus_skillpoint"] = 0
    ch["skillpoint"] = 0


def perform_rebirth(session, force=False):
    """Execute Rebirth for `session`. Returns (ok: bool, msg: str)."""
    ch = session.ch
    if not ch:
        return False, "No active character."
    req_lv = max_level()
    if not force and ch.get("level", 1) < req_lv:
        msg = (f"You must reach Lv. {req_lv} to Rebirth "
               f"(currently Lv. {ch.get('level', 1)}).")
        session.sys_msg(msg)
        return False, msg

    old_lv = int(ch.get("level", 1))
    new_r = int(ch.get("rebirth", 0)) + 1

    # Preserve every stat point earned so far (allocated + unspent), then add bonus!
    base = pcdata.base_stats(ch["cls"])
    spent = sum(max(0, int(ch.get(k, v)) - v) for k, v in base.items())
    old_earned = (old_lv - 1) * pcdata.stat_per_level() + int(ch.get("bonus_statpoint", 0))
    kept_budget = max(spent, old_earned)

    ch["rebirth"] = new_r
    ch["level"] = 1
    ch["exp"] = 0
    ch["bonus_statpoint"] = kept_budget + REBIRTH_BONUS_STATS

    # Reset skills completely (and clear live cooldowns/buffs)
    _clear_skills_for_rebirth(ch)
    if hasattr(session, "skill_cd"):
        session.skill_cd.clear()
    if hasattr(session, "buffs"):
        session.buffs.clear()

    # Grant rewards
    dil_want = rebirth_reward_dil(new_r)
    dil_gain = pcdata.money_room(ch, dil_want)
    ch["money"] = ch.get("money", 0) + dil_gain
    ch["dcoin"] = ch.get("dcoin", 0) + REBIRTH_DCOINS

    item_note = ""
    if I.table().get(REBIRTH_REWARD_ITEM):
        placed = session.place_item(I.new_item(REBIRTH_REWARD_ITEM, 1))
        if placed:
            item_note = ", 1x Gold Argate"
        else:
            item_note = " (bag full: Gold Argate skipped)"

    pcdata.ensure_char(ch)
    ch["hp"] = session.max_hp()
    ch["mp"] = session.max_mp()
    session.save()

    if hasattr(session, "notify_guild_update"):
        try:
            session.notify_guild_update()
        except Exception:
            pass

    new_display = pcdata.char_shown_name(ch, getattr(session, "gm", False))
    log.info("%s completed Rebirth #%d (kept %d stat budget + %d bonus, +%d DIL, +%d D-Coins)",
             ch["name"], new_r, kept_budget, REBIRTH_BONUS_STATS, dil_gain, REBIRTH_DCOINS)

    if hasattr(session.server, "announce"):
        session.server.announce(f"{new_display} has achieved Rebirth {new_r}!")

    note = (f"Rebirth {new_r} complete! Reset to Lv. 1, kept all stats, skills reset. "
            f"Rewards: +{REBIRTH_BONUS_STATS} stat pts, +{dil_gain:,} DIL, "
            f"+{REBIRTH_DCOINS} D-Coins{item_note}. Select your character to continue.")
    session.reload_character(note)
    return True, note


def open_rebirth_job(session, jt, ji=0):
    """Handle NPC JobType 45 (Rebirth) and 46 (Rebirth Info)."""
    session.release_dialog()
    ch = session.ch
    if not ch:
        return
    if jt == REBIRTH_JOB_INFO:
        r = int(ch.get("rebirth", 0))
        req_lv = max_level()
        next_r = r + 1
        next_dil = rebirth_reward_dil(next_r)
        kept = int(ch.get("bonus_statpoint", 0))
        session.sys_msg(
            f"Rebirth Rank: {r} | Kept Bonus Stats: {kept} | Required Level: Lv. {req_lv}\n"
            f"Next Rebirth (#{next_r}) Rewards: +{REBIRTH_BONUS_STATS} stat pts, "
            f"+{next_dil:,} DIL, +{REBIRTH_DCOINS} D-Coins, 1x Gold Argate. "
            f"Keeps all stats, resets level to 1 and resets skills."
        )
        return
    if jt == REBIRTH_JOB_DO:
        perform_rebirth(session, force=False)
