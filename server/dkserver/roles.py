"""Staff roles: name tags, permission levels and which chat commands each role may use.

  role   tag     level  meaning
  dev    [DEV]   4      Developer: every command, including the development tools (DEV_ONLY)
  gm     [GM]    3      Game Master: every command except the development tools; player administration
  opr    [OPR]   2      Operator: limited GM functionality, mainly player administration (kick/mute/ban/summon)
  vgm    [VGM]   1      Volunteer GM: limited commands (info, movement, kick/mute)
  ""     -       0      player: no commands

An account's role is stored in accounts.role (db.get_role/set_role); accounts.gm stays 1 for any staff role.
The client derives its own authority from the name tag (CHECKOUT reply handler 0x50be20): "[GM]" -> 2, "[DEV]" -> 3,
other tags -> 0, so only GM and DEV characters get the client's built-in GM features (map click teleport).
Name tag colors are drawn by the client (re/patches/name_prefix_colors.py).
"""

ROLES = {
    "dev": (4, "[DEV]", "Developer"),
    "gm":  (3, "[GM]",  "Game Master"),
    "opr": (2, "[OPR]", "Operator"),
    "vgm": (1, "[VGM]", "Volunteer GM"),
}
ALL_TAGS = tuple(r[1] for r in ROLES.values()) + ("[DEKARON]",)

# Minimum level per command (aliases share an entry).  Commands not listed need GM (3).
VGM_CMDS = {"help", "where", "who", "go", "tp", "npc", "maps", "mob", "items", "heal", "save",
            "kick", "mute", "unmute", "goto"}
OPR_CMDS = {"ban", "unban", "summon", "notice", "announce"}
DEV_ONLY = {"rate", "learnall", "variant", "shadowakris", "hurt", "die", "resync"}


def norm(role):
    """Accepts a role string, True/1 (legacy gm flag -> 'gm') or a falsy value ('')."""
    if role is True or role == 1:
        return "gm"
    if not role:
        return ""
    r = str(role).strip().lower().strip("[]")
    return r if r in ROLES else ""


def level(role):
    r = norm(role)
    return ROLES[r][0] if r else 0


def tag(role):
    r = norm(role)
    return ROLES[r][1] if r else ""


def title(role):
    r = norm(role)
    return ROLES[r][2] if r else "Player"


def cmd_level(cmd):
    if cmd in VGM_CMDS:
        return 1
    if cmd in OPR_CMDS:
        return 2
    if cmd in DEV_ONLY:
        return 4
    return 3


def can(role, cmd):
    lv = level(role)
    return lv > 0 and lv >= cmd_level(cmd)


def can_assign(by_role, new_role):
    """DEV can hand out any role; GM can hand out OPR/VGM (or remove them); others none."""
    by, new = level(by_role), level(new_role)
    if by >= 4:
        return True
    return by >= 3 and new <= 2
