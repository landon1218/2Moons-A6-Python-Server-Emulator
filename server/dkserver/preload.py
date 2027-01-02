"""Reads every table before the server takes connections.

Each module reads its tables when they are first needed.  That used to be the moment the first player entered: the server stood still for one and
a half seconds on a fast PC and much longer from a cold disk, and the client gave up on it (reported on 2026-12-21: the first login after a start
was thrown back to the character selection, the second one worked)."""
import importlib, logging, time

log = logging.getLogger("world")

TABLES = [("gamedata", "data warps snd_cate1_ids _load_actions shop exchange teleport npc_jobs"), ("pcdata", "tables"), ("items", "table item_status potion_ids option_table"), ("options", "table"),
          ("skills", "skills statuses"), ("skilleffects", "remotes spells"), ("combat", "armour_rules shares"), ("questdata", "quests"), ("quests", "exchanges"), ("queststeps", "load"),
          ("grades", "table statuses"), ("gearrolls", "config option_levels"), ("variants", "gear_pool"), ("servants", "servant_data"), ("transup", "data"), ("upgrade", "table"),
          ("seal", "table"), ("socketing", "tables"), ("specialshop", "table"), ("fishing", "data"), ("dshop", "prices"), ("guild", "guild_cfg"), ("a11items", "boxes"),
          ("auction", "categories"), ("monsterpoints", "table"), ("partypvp", "arenas"), ("places", "places")]
ARGS = {"item_status": (0,), "shop": (0,), "exchange": (0,), "teleport": (0,), "npc_jobs": (0,)}


def run(world):
    t = time.monotonic()
    for mod, names in TABLES:
        m = importlib.import_module("." + mod, __package__)
        for n in names.split():
            try:
                f = getattr(m, n, None) or getattr(m.data(), n)
                f(*ARGS.get(n, ()))
            except Exception:                                                # it will say so again when somebody needs it
                log.exception("preload %s.%s", mod, n)
    for map_id in start_maps(world):
        try: world.map(map_id)
        except Exception: log.exception("preload map %s", map_id)
    if (world.cfg.get("bots") or {}).get("enabled"):
        from .bots import nav
        for map_id in nav.edges(): nav.grid(map_id)                          # half a second each on the big maps (3, 6): not when the first bot arrives there
        nav.grounds()
    log.info("all tables read in %.1f s", time.monotonic() - t)


def start_maps(world):
    """The maps players log in to: the two start towns and the ten where most characters stand (bots have accounts of their own, bot_...)."""
    import collections
    from . import gamedata, square
    known = gamedata.data().maps
    at = collections.Counter(c.get("map") for c in world.db.all_chars() if not str(c.get("account_name", "")).startswith("bot_"))
    return sorted(m for m in {0, 7} | {m for m, _ in at.most_common(10)} if m in known and m < square.INSTANCE)
