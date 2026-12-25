"""What names say: over heads, on the ground and in item descriptions (client side: a11ui/names.cpp).

  S->C 0x50f0036 {u8 shows}     on entering the world, and to everybody when the setting is changed

  S->C 0x50f003a {u8 first, u8 n, n x (u8 length, name)}     names of the grades, once a session, when "rank" is shown

config.json "name_display" (also GM command .names and the control panel; both write it back into config.json):
  "level"             true = "Lv. 50" before a player's name
  "rebirth"           true = "[R2]" before it
  "staff"             true = "[GM]" / "[DEV]" / "[OPR]" / "[VGM]" before it
  "rank"              true = the grade reached with Grade Points on a line of its own over the name (grades.py), none for who has no grade yet
  "monster_variants"  "colour" = the name of a Gold, Fire, Giant .. monster in that colour, "text" = "[Gold]" over the name as before, "both", "off"
  "upgrade_colours"   "colour" = the name of +12 gear in the colour of its glow, "text" = "+12 Deep Green" as before, "both", "off"

Only the look changes: the character name the client logs in with keeps its tags, because the client takes a GM's rights from it."""
import json, logging, os, re, struct

log = logging.getLogger("world")

PACKET, RANKS = 0x50f0036, 0x50f003a
SWITCHES = {"level": 1, "staff": 2, "rebirth": 4, "rank": 128}                      # the bits of a11ui/names.cpp
KINDS = {"monster_variants": (8, 16), "upgrade_colours": (32, 64)}     # (in words, as a colour)
MODES = {"off": (0, 0), "text": (1, 0), "colour": (0, 1), "both": (1, 1)}
DEFAULT = {"level": False, "rebirth": False, "staff": False, "rank": True, "monster_variants": "colour", "upgrade_colours": "colour"}
COLOURS = ("Deep Green", "Ocean Blue", "Gemstone Red", "Royal Purple", "Diamond White", "RGB")        # tools/build_upgrades.py COLOURS
_WORD = re.compile(r"(\+12) (?:%s)\b" % "|".join(COLOURS))


def value(key, v):
    """v as the setting `key` stores it; ValueError when it makes no sense."""
    if key in SWITCHES:
        if isinstance(v, str):
            low = v.strip().lower()
            if low not in ("on", "off", "true", "false", "1", "0", "yes", "no"): raise ValueError("%s is on or off" % key)
            return low in ("on", "true", "1", "yes")
        return bool(v)
    if key in KINDS:
        low = {"color": "colour", "true": "colour", "false": "off"}.get(str(v).strip().lower(), str(v).strip().lower())
        if low not in MODES: raise ValueError("%s is one of: %s" % (key, ", ".join(MODES)))
        return low
    raise ValueError("no such setting: %s" % key)


def settings(world):
    """All settings, what the config leaves out or misspells as in DEFAULT."""
    out = dict(DEFAULT)
    given = (getattr(world, "cfg", None) or {}).get("name_display")
    for k, v in (given if isinstance(given, dict) else {}).items():
        try: out[k] = value(k, v)
        except ValueError as e: log.warning("config name_display: %s", e)
    return out


def bits(world):
    s = settings(world)
    n = sum(b for k, b in SWITCHES.items() if s[k])
    for k, (word, colour) in KINDS.items():
        w, c = MODES[s[k]]
        n |= word * w | colour * c
    return n


def tell(sess):
    n = bits(sess.server)
    if n & SWITCHES["rank"] and not getattr(sess, "_ranks_told", False):
        sess._ranks_told = True
        for p in rank_names(): sess.send(RANKS, p)
    sess.send(PACKET, struct.pack("<B", n) + bytes(15))


def rank_names():
    """The packets with the names of all grades; grade 0 has none."""
    from . import grades
    names = [b""] + [g["name"].encode("latin-1", "replace")[:31] for g in grades.table()[1:]]
    return [struct.pack("<BB", k, len(names[k:k + 25])) + b"".join(bytes([len(n)]) + n for n in names[k:k + 25]) for k in range(0, min(len(names), 250), 25)]


def change(world, new):
    """New values for some of the settings: checked first, then shown to everybody and written into config.json."""
    new = {k: value(k, v) for k, v in new.items()}
    world.cfg["name_display"] = {**settings(world), **new}
    for p in list(world.players.values()):
        if getattr(p, "is_bot", False) or not p.ch or not getattr(p, "in_world", False): continue
        try: tell(p)
        except Exception: log.exception("name display for %s", p.ch["name"])
    keep(world)
    log.info("name display: %s", world.cfg["name_display"])
    return world.cfg["name_display"]


def keep(world, key="name_display"):
    """Writes one block of the settings into config.json."""
    path = getattr(world, "cfg_path", None)
    if not path: return
    try:
        with open(path, encoding="utf-8") as f: cfg = json.load(f)
        cfg[key] = world.cfg[key]
        with open(path + ".new", "w", encoding="utf-8") as f: json.dump(cfg, f, indent=2, ensure_ascii=False); f.write("\n")
        os.replace(path + ".new", path)
    except (OSError, ValueError): log.exception("config.json could not be written")


def plain(world, text):
    """A line for the chat: without the word for the glow of +12 gear when the client does not write it either."""
    return _WORD.sub(r"\1", text) if "+12 " in text and not bits(world) & KINDS["upgrade_colours"][0] else text
