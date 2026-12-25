"""What the server writes into its log (console window, logs/server.log, control panel): a switch for every kind of line.

config.json "log" (also GM command .log and the control panel, Rates; both write it back into config.json, no restart):
  "skills"     every skill cast and every hit of one
  "world"      clicks on NPCs, shops and portals, deaths, levels, warps
  "inventory"  every item moved, used, picked up; every heap of DIL
  "quests"     talks with quest NPCs, progress
  "bots"       what the player bots do
  "economy"    auction house, trades, player shops, D-Shop, mail, upgrades
  "chat"       what players write
  "file"       false = no logs/server.log at all, only the window and the control panel
  "file_mb"    a new file begins at this size, the last three are kept (server.log.1 .. .3)
Logins, events, GM commands, warnings and errors are always written.  A line that is switched off costs next to nothing."""
import json, logging, logging.handlers, os

log = logging.getLogger("world")
DEFAULT = {"skills": False, "world": False, "inventory": False, "quests": True, "bots": True, "economy": True, "chat": True, "file": True, "file_mb": 20}
KINDS = [k for k, v in DEFAULT.items() if k not in ("file", "file_mb")]
LOGGERS = {"skills": "skills", "inv": "inventory", "items": "inventory", "items+": "inventory", "quests": "quests", "quest": "quests", "commissions": "quests", "bots": "bots", "bots.nav": "bots",
           "auction": "economy", "auction.seeder": "economy", "trade": "economy", "market": "economy", "shop": "economy", "dshop": "economy", "cash": "economy", "mail": "economy", "upgrade": "economy",
           "options": "economy", "socket": "economy", "seal": "economy", "gear": "economy"}
# lines of world.py that belong elsewhere, by the start of their format; None = always written
STARTS = (("%s skill %d lv", "skills"), ("%s belt use", "inventory"), ("chat ", "chat"), ("shout ", "chat"), ("whisper ", "chat"), ("npc quest", "quests"), ("rates ", None), ("lock user", None), ("unlock char", None),
          ("char %s ready", None), ("name display", None), ("log:", None), ("all tables", None), ("saved, ", None), ("shadow akris", None))


def value(key, v):
    """v as the setting `key` stores it; ValueError when it makes no sense."""
    if key not in DEFAULT: raise ValueError("no such setting: %s" % key)
    if key == "file_mb":
        try: n = int(float(v))
        except (TypeError, ValueError): raise ValueError("file_mb is a number")
        if not 1 <= n <= 2000: raise ValueError("file_mb is 1 to 2000")
        return n
    if isinstance(v, str):
        low = v.strip().lower()
        if low not in ("on", "off", "true", "false", "1", "0", "yes", "no"): raise ValueError("%s is on or off" % key)
        return low in ("on", "true", "1", "yes")
    return bool(v)


def settings(cfg):
    """All settings, what the config leaves out or misspells as in DEFAULT."""
    out = dict(DEFAULT); given = (cfg or {}).get("log")
    for k, v in (given if isinstance(given, dict) else {}).items():
        try: out[k] = value(k, v)
        except ValueError as e: log.warning("config log: %s", e)
    return out


def kind(record):
    """The switch a line belongs to, None = it is always written."""
    if record.name == "world":
        m = record.msg if isinstance(record.msg, str) else ""
        return next((k for start, k in STARTS if m.startswith(start)), "world")
    return LOGGERS.get(record.name)


class Filter(logging.Filter):
    """In front of everything that writes: windows, file and panel show the same."""
    def __init__(self, cfg=None): super().__init__(); self.now = settings(cfg)
    def filter(self, record): return record.levelno >= logging.WARNING or self.now.get(kind(record), True)


class File(logging.handlers.RotatingFileHandler):
    """logs/server.log.  On Windows a file that another program holds open cannot be renamed: then it goes on in the same one and tries again a megabyte later."""
    def __init__(self, path, cfg=None):
        s = settings(cfg); self.on, self.limit = s["file"], s["file_mb"] << 20
        super().__init__(path, maxBytes=self.limit, backupCount=3, encoding="utf-8", delay=True)

    def emit(self, record):
        if self.on: super().emit(record)

    def doRollover(self):
        try: super().doRollover(); self.maxBytes = self.limit
        except OSError:
            self.stream = self._open(); self.maxBytes = self.stream.tell() + (1 << 20)


def setup(world, filter_, file):
    """run_server.py: what .log and the panel change."""
    world.log_filter, world.log_file = filter_, file


def change(world, new):
    """New values for some of the settings: checked first, at work at once, written into config.json."""
    from . import namedisplay
    new = {k: value(k, v) for k, v in new.items()}
    now = world.cfg["log"] = {**settings(world.cfg), **new}
    if getattr(world, "log_filter", None): world.log_filter.now = now
    f = getattr(world, "log_file", None)
    if f: f.on, f.limit = now["file"], now["file_mb"] << 20; f.maxBytes = f.limit
    namedisplay.keep(world, "log")
    log.info("log: %s", now)
    return now


def words(now): return ", ".join("%s %s" % (k, {True: "on", False: "off"}.get(v, v)) for k, v in now.items())
