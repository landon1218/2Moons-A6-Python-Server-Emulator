"""data/share/formula.ini: read / edit / reset, with a short description of every key (control panel editor).

File format ("key<tabs>,value" per line, LF endings, latin-1) is kept byte-for-byte except the edited values.
The game CLIENT loads every key at launch (FUN_00628130), so edits reach it only after a client restart.
Of these keys this emulator itself uses wMaxLevel and byStatPointPerLevel (see SERVER_USES).
Defaults = the untouched 2018 file, backed up as formula.ini.orig_2018.bak (max level changed to 250 on request).
"""
import os
import re

from .gamedata import SHARE

PATH = os.path.join(SHARE, "formula.ini")
DEFAULTS_PATH = PATH + ".orig_2018.bak"
DEFAULT_OVERRIDES = {"wMaxLevel": "250"}      # user's chosen default (the 2018 file had 170)

SERVER_USES = {
    "wMaxLevel": "Server: EXP gains stop here; GM .level is clamped to it.",
    "byStatPointPerLevel": "Server: stat-point budget per level (must match the client, which adds them itself).",
}

# key -> (what it does, effect of raising / lowering).  Prefix: w/by/dw/n/st = integer, f = float, b = 0/1 flag.
DESCRIPTIONS = {
    "wMaxLevel": ("Highest character level reachable from EXP.", "Higher: players can keep levelling (exp.csv has rows to 254). Lower: levelling stops sooner."),
    "wMinLevelToLoseExp": ("Characters below this level lose no EXP on death.", "Higher: more levels are protected from the death penalty. 0 = everyone can lose EXP."),
    "byStatPointPerLevel": ("Stat points granted per level up.", "Higher: stronger characters per level. Lower: fewer points to spend."),
    "wDropMaxDistance": ("Max distance (cells) from the kill at which dropped items appear.", "Higher: loot scatters further. Lower: loot lands closer to the monster."),
    "fItemRatio": ("General item-drop multiplier.", "Higher: more items drop. Lower: fewer items."),
    "fSTRDamageRatio": ("How much STR adds to physical damage.", "Higher: STR builds hit harder. Lower: STR matters less."),
    "fDEXDamageRatio": ("How much DEX adds to damage (bows/daggers).", "Higher: DEX builds hit harder. Lower: DEX matters less."),
    "fSPRDamageRatio": ("How much SPR adds to magic damage.", "Higher: casters hit harder. Lower: SPR matters less."),
    "fLEVELDamageRatio": ("How much character level adds to damage.", "Higher: level gaps matter more for damage. Lower: gear/stats matter more."),
    "fCONDefenseRatio": ("How much CON adds to defence.", "Higher: CON builds are tankier. Lower: CON matters less for defence."),
    "fLEVELDefenseRatio": ("How much character level adds to defence.", "Higher: high levels take less damage. Lower: level matters less."),
    "fPCDamageRatio": ("Global multiplier on damage dealt by players.", "Higher: players kill faster. Lower: fights take longer."),
    "fPCDefenseRatio": ("Global multiplier on player defence.", "Higher: players take less damage. Lower: players take more."),
    "byServantPCPhyDamageRate": ("Percent of physical damage a summoned servant/pet deals relative to its owner.", "Higher: stronger pets. Lower: weaker pets."),
    "byServantPCMagDamageRate": ("Percent of magic damage a summoned servant/pet deals relative to its owner.", "Higher: stronger pets. Lower: weaker pets."),
    "fMonAttDamageRatio": ("Multiplier on monster attack damage.", "Higher: monsters hit harder. Lower: monsters hit softer."),
    "fMonAttRatingRatio": ("Multiplier on monster accuracy (attack rating).", "Higher: monsters miss less. Lower: monsters miss more."),
    "fMonDefRatio": ("Multiplier on monster defence.", "Higher: monsters take less damage. Lower: monsters die faster."),
    "fMonEXPRatio": ("Multiplier on EXP from monsters.", "Higher: faster levelling. Lower: slower levelling."),
    "fMonMoneyRatio": ("Multiplier on DIL amount per drop.", "Higher: bigger DIL piles. Lower: smaller piles."),
    "fMonItemDropRatio": ("Multiplier on monster item-drop chance.", "Higher: more item drops. Lower: fewer."),
    "fMonMoneyDropRatio": ("Multiplier on the chance a monster drops DIL.", "Higher: DIL drops more often. Lower: less often."),
    "byMaxItemLevel": ("Highest item upgrade (+) level.", "Higher: items can be upgraded further. Lower: caps upgrades earlier."),
    "byHPRecoveryFactor": ("Base HP regeneration factor.", "Higher: HP regenerates faster. Lower: slower."),
    "byMPRecoveryFactor": ("Base MP regeneration factor.", "Higher: MP regenerates faster. Lower: slower."),
    "wHPFullRecoveryTime": ("Seconds to regenerate from empty to full HP while resting.", "Higher: slower full recovery. Lower: faster."),
    "wMPFullRecoveryTime": ("Seconds to regenerate from empty to full MP while resting.", "Higher: slower full recovery. Lower: faster."),
    "fSameWeaponBonus": ("Bonus for using a weapon matching the class's mastery (0.1 = +10%).", "Higher: bigger bonus. Lower: smaller bonus."),
    "byReviveHPRatio": ("Percent HP after being revived on the spot.", "Higher: revive with more HP. Lower: revive weaker."),
    "byReviveMPRatio": ("Percent MP after being revived on the spot.", "Higher: revive with more MP. Lower: less."),
    "byReviveExpCostRatio": ("Percent of the level's EXP lost when reviving on the spot.", "Higher: harsher death penalty. Lower: gentler. 0 = no loss."),
    "dwReviveTick": ("Delay (ms) before the revive option is usable.", "Higher: longer wait after dying. Lower: shorter."),
    "byRespawnHPRatio": ("Percent HP after respawning in town.", "Higher: respawn with more HP. Lower: less."),
    "byRespawnMPRatio": ("Percent MP after respawning in town.", "Higher: respawn with more MP. Lower: less."),
    "byRespawnExpCostRatio": ("Percent of the level's EXP lost when respawning in town.", "Higher: harsher penalty. Lower: gentler. 0 = no loss."),
    "stStorageCostPerUnit": ("DIL charged per item stored in the warehouse.", "Higher: storage costs more. Lower: cheaper. 0 = free."),
    "fItemSetDropRate": ("Multiplier on set-item drop chance.", "Higher: set pieces drop more. Lower: rarer."),
    "fDILDropRate": ("Multiplier on DIL drops.", "Higher: more DIL. Lower: less."),
    "fMonsterHP": ("Multiplier on monster max HP.", "Higher: tankier monsters. Lower: monsters die faster."),
    "fMonsterHPRecovery": ("Monster HP regeneration factor.", "Higher: monsters heal faster out of combat. Lower: slower."),
    "fMonsterHPDecrease": ("Rate a monster's HP is restored/reset after it leaves combat.", "Higher: faster reset. Lower: slower."),
    "dwOwnershipLifeTime": ("Milliseconds a drop is reserved for the player who earned it.", "Higher: longer loot protection. Lower: others can take it sooner."),
    "fBuyPriceRate": ("Multiplier on NPC shop buy prices.", "Higher: shop items cost more. Lower: cheaper."),
    "fSellPriceRate": ("Multiplier on what NPCs pay when you sell.", "Higher: selling earns more DIL. Lower: less."),
    "byNormalRepairPriceRate": ("Repair price percent for normally worn items.", "Higher: repairs cost more. Lower: cheaper."),
    "byDamagedRepairPriceRate": ("Repair price percent for badly damaged items.", "Higher: costlier. Lower: cheaper."),
    "byDamagedDurabilityRate": ("Durability percent under which an item counts as 'damaged'.", "Higher: items reach the damaged state sooner. Lower: later."),
    "fSkillCoolTimeRate": ("Multiplier on skill cooldowns.", "Higher: longer cooldowns. Lower: skills recharge faster."),
    "fDEXAttackRatingFactor": ("How much DEX adds to accuracy.", "Higher: DEX improves hit chance more. Lower: less."),
    "fMaxAttackProbFactor": ("Scale of the hit-chance formula.", "Higher: accuracy differences matter less. Lower: they matter more."),
    "fDefaultAttackProb": ("Base hit chance (percent) before stats.", "Higher: everyone hits more. Lower: more misses."),
    "byMinAttackProbability": ("Minimum hit chance percent.", "Higher: even weak attackers hit often. Lower: allows more misses."),
    "byMaxAttackProbability": ("Maximum hit chance percent.", "Higher: strong attackers almost never miss. Lower: always some misses."),
    "byGuardProbability": ("Percent chance to block/guard an attack.", "Higher: more blocks. Lower: fewer."),
    "byGuardEfficiency": ("Percent of damage removed by a successful guard.", "Higher: blocks absorb more. Lower: less."),
    "byMinDefeatRate": ("Minimum knock-down (defeat) chance percent.", "Higher: more knock-downs. Lower: fewer."),
    "byMaxDefeatRate": ("Maximum knock-down (defeat) chance percent.", "Higher: more knock-downs. Lower: fewer."),
    "fSTRFactorForCritical": ("How much STR adds to critical chance.", "Higher: more STR crits. Lower: fewer."),
    "fDEXFactorForCritical": ("How much DEX adds to critical chance.", "Higher: more DEX crits. Lower: fewer."),
    "fSPRFactorForCritical": ("How much SPR adds to critical chance.", "Higher: more SPR crits. Lower: fewer."),
    "fDEXEfficiencyFactor": ("DEX effectiveness factor (evasion/accuracy).", "Higher: DEX is stronger. Lower: weaker."),
    "byDeath1_Max": ("Death-penalty tier 1 limit (deaths counted for the first penalty step).", "Higher: penalty steps up later. Lower: sooner."),
    "byDeath2_Max": ("Death-penalty tier 2 limit.", "Higher: later. Lower: sooner."),
    "byDeath3_Max": ("Death-penalty tier 3 limit.", "Higher: later. Lower: sooner."),
    "bySplit1_Max": ("Damage/EXP split tier 1 limit (percent).", "Higher: wider tier. Lower: narrower."),
    "bySplit2_Max": ("Damage/EXP split tier 2 limit (percent).", "Higher: wider tier. Lower: narrower."),
    "wOnePartyExpRate": ("Total party EXP percent with 1 member.", "Higher: more EXP solo. Lower: less."),
    "wTwoPartyExpRate": ("Total party EXP percent with 2 members (shared).", "Higher: bigger party bonus. Lower: smaller."),
    "wThreePartyExpRate": ("Total party EXP percent with 3 members.", "Higher: bigger party bonus. Lower: smaller."),
    "wFourPartyExpRate": ("Total party EXP percent with 4 members.", "Higher: bigger party bonus. Lower: smaller."),
    "wFivePartyExpRate": ("Total party EXP percent with 5 members.", "Higher: bigger party bonus. Lower: smaller."),
    "wSixPartyExpRate": ("Total party EXP percent with 6 members.", "Higher: bigger party bonus. Lower: smaller."),
    "nPKDamageRate": ("Damage adjustment percent in player-vs-player fights.", "Higher: PvP hits harder. Lower/0: normal damage."),
    "nPKDefeatRate": ("Knock-down chance percent in PvP.", "Higher: more knock-downs in PvP. Lower: fewer."),
    "byPKBlockRate": ("Block-related percent in PvP.", "Higher: more blocking in PvP. Lower: less."),
    "byPKGuardRate": ("Guard efficiency percent in PvP.", "Higher: guards absorb more in PvP. Lower: less."),
    "bPKVersion": ("Enables the PK (player killing) rule set (1 = on).", "1: PK rules active. 0: off."),
    "nGuardARFactor": ("Attack-rating factor used for guard checks.", "Higher: harder to guard. Lower: easier."),
    "dwNonPKTime": ("Milliseconds of PK protection (e.g. after login/teleport).", "Higher: longer safe window. Lower: shorter."),
    "wPCRoomExpRatio": ("Extra EXP percent for PC-room (internet cafe) players.", "Higher: bigger cafe bonus. Lower: smaller."),
    "dwLosingRightTime": ("Milliseconds before kill/loot rights on a monster are lost when you stop attacking.", "Higher: rights held longer. Lower: lost sooner."),
    "nGetRightDamageRatio": ("Percent of a monster's HP you must deal to earn kill/loot rights.", "Higher: harder to claim. Lower: easier."),
    "dwFishingCastingmMinTime": ("Minimum milliseconds before a fish bites.", "Higher: slower fishing. Lower: faster."),
    "dwFishingCastingmMaxTime": ("Maximum milliseconds before a fish bites.", "Higher: slower fishing. Lower: faster."),
    "dwWinPVPPointRatio": ("PvP points gained per win (ratio).", "Higher: faster PvP ranking. Lower: slower."),
    "dwLosePVPPointRatio": ("PvP points for the loser (ratio).", "Higher: losers keep/gain more. Lower: less."),
    "dwLossPVPPointRatio": ("PvP points lost on defeat (ratio).", "Higher: harsher losses. Lower: gentler."),
    "fLimitWinPVPRatio": ("Cap on the PvP win ratio used in point maths.", "Higher: more points vs stronger foes. Lower: flatter."),
    "dwPVPReviveTick": ("Delay before reviving in PvP arenas.", "Higher: longer wait. Lower: shorter."),
    "bSiege": ("Castle siege enabled (1) or disabled (0).", "1: sieges on. 0: off."),
    "dwEntrySiegeCost": ("DIL required to register for a siege.", "Higher: costlier entry. Lower: cheaper."),
    "wAdvertiseExpRatio": ("Extra EXP percent from the in-game advertising bonus.", "Higher: bigger ad bonus. Lower: smaller."),
    "wDualWeight": ("Dual-weapon balance weight.", "Higher/lower shifts dual-wield balance."),
    "wDualSwordStatus": ("Status id applied for dual swords (data id, not a number to tune).", "Do not change unless the id changes."),
    "wDualMacStatus": ("Status id applied for dual maces (data id).", "Do not change unless the id changes."),
    "wDualAxStatus": ("Status id applied for dual axes (data id).", "Do not change unless the id changes."),
    "dwToxicPreventHalfRateTime": ("Seconds of play after which gains are halved (anti-addiction 'toxic' timer).", "Higher: later penalty. Lower: sooner."),
    "dwToxicPreventZeroRateTime": ("Seconds of play after which gains drop to zero (anti-addiction).", "Higher: later. Lower: sooner."),
    "dwSeigeNonPKTime": ("Milliseconds of PK protection during sieges.", "Higher: longer safe window. Lower: shorter."),
    "dwShoutDelay": ("Milliseconds between shouts (world chat).", "Higher: slower shout spam. Lower: faster."),
    "bCRC": ("Client data CRC check on (1) / off (0).", "1: checks on. 0: off."),
    "bShout": ("Shout chat enabled (1) / disabled (0).", "1: on. 0: off."),
}

_LINE = re.compile(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*,)(.*?)(\s*)$")


def _read_lines(path):
    with open(path, encoding="latin-1", newline="") as f:
        return f.read().splitlines(keepends=True)


def _parse(path):
    out = []
    for line in _read_lines(path):
        m = _LINE.match(line.rstrip("\r\n"))
        if m:
            out.append((m.group(2), m.group(4).strip()))
    return out


def kind(key):
    if key.startswith("f"):
        return "float"
    if key.startswith("b") and not key.startswith("by"):
        return "flag"
    return "int"


def entries():
    """[{key, value, default, type, desc, effect, server}] in file order."""
    defaults = dict(_parse(DEFAULTS_PATH)) if os.path.exists(DEFAULTS_PATH) else {}
    defaults.update(DEFAULT_OVERRIDES)
    rows = []
    for k, v in _parse(PATH):
        d, e = DESCRIPTIONS.get(k, ("(undocumented)", ""))
        rows.append(dict(key=k, value=v, default=defaults.get(k), type=kind(k), desc=d, effect=e,
                         server=SERVER_USES.get(k, "")))
    return rows


def _valid(key, val):
    val = str(val).strip()
    t = kind(key)
    if t == "float":
        float(val.rstrip("fF"))           # the 2018 file writes "1.0f" for two keys; keep that style valid
    elif t == "flag":
        if val not in ("0", "1"):
            raise ValueError("%s must be 0 or 1" % key)
    else:
        if int(val) < 0:
            raise ValueError("%s must be >= 0" % key)
    return val


def save(changes):
    """changes {key: value}: validate all, then rewrite only those values (layout untouched). Returns changed keys."""
    known = {k for k, _ in _parse(PATH)}
    clean = {}
    for k, v in changes.items():
        if k not in known:
            raise KeyError("unknown key %s" % k)
        clean[k] = _valid(k, v)
    lines, done = _read_lines(PATH), []
    for i, line in enumerate(lines):
        body = line.rstrip("\r\n")
        m = _LINE.match(body)
        if m and m.group(2) in clean and m.group(4).strip() != clean[m.group(2)]:
            lines[i] = m.group(1) + m.group(2) + m.group(3) + clean[m.group(2)] + m.group(5) + line[len(body):]
            done.append(m.group(2))
    if done:
        tmp = PATH + ".tmp"
        with open(tmp, "w", encoding="latin-1", newline="") as f:
            f.writelines(lines)
        os.replace(tmp, PATH)
    return done


def reset_defaults():
    defaults = dict(_parse(DEFAULTS_PATH))
    defaults.update(DEFAULT_OVERRIDES)
    return save({k: v for k, v in defaults.items() if k in {k2 for k2, _ in _parse(PATH)}})
