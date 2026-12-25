"""2Moons local server. Start:  python run_server.py   (reads config.json)"""
import asyncio, gc, json, logging, logging.handlers, os, queue, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dkserver import paths
if paths.DATA_DIR is None:            # share/ + script/ missing: say where they go instead of crashing later
    print(paths.missing_message())
    sys.exit(2)
from dkserver import net
from dkserver.login import LoginSession
from dkserver.world import World, GameSession


def main():
    cfg_path = os.path.join(HERE, "config.json")
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
    from dkserver import controlpanel
    log_buf = controlpanel.install_log_buffer()
    # A thread writes the log: a slow disk or a console window somebody marks text in must not stop the world.
    lines = queue.SimpleQueue()
    fmt = logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s")
    from dkserver import logswitch         # config "log": which kinds of lines are written
    out = [logging.StreamHandler(sys.stdout), logswitch.File(os.path.join(HERE, "logs", "server.log"), cfg), log_buf]
    for h in out[:2]: h.setFormatter(fmt)
    writer = logging.handlers.QueueListener(lines, *out)
    first = logging.handlers.QueueHandler(lines); which = logswitch.Filter(cfg); first.addFilter(which); first.setFormatter(logging.Formatter("%(message)s"))          # or basicConfig puts "INFO:name:" before every line
    logging.basicConfig(level=logging.INFO, handlers=[first], force=True)      # force: root has log_buf already
    writer.start()
    net.LOG_PACKETS = bool(cfg.get("packet_log", False))
    if os.name == "nt":                   # a busy computer must not make the world stutter: priority "above normal"
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x8000)          # -1: this process
    world = World(cfg)
    world.cfg_path = cfg_path             # settings changed in the game or the control panel are written back (namedisplay.py)
    logswitch.setup(world, which, out[1])
    from dkserver import preload
    preload.run(world)                    # before the ports open: the first player must not wait for the tables
    gc.collect(); gc.freeze()             # the tables stay for good: the garbage collector need not go through them again and again
    gc.set_threshold(20000, 20, 50)

    async def go():
        s1 = await net.serve(LoginSession, cfg["host"], cfg["login_port"], world)
        s2 = await net.serve(GameSession, cfg["host"], cfg["game_port"], world)
        from dkserver import admin
        s3 = await admin.serve(world, cfg.get("admin_port", 15099))
        s4, _ = await controlpanel.serve(
            world,
            cfg.get("control_panel_host", "127.0.0.1"),
            cfg.get("control_panel_port", 8080),
            log_buffer=log_buf,
        )
        asyncio.get_running_loop().create_task(world.tick_loop())
        if (cfg.get("bots") or {}).get("enabled"):     # player bots (dkserver/bots, BOTS.md)
            from dkserver.bots import BotManager
            world.bots = BotManager(world)
            world.bots.start()
        await asyncio.gather(s1.serve_forever(), s2.serve_forever(), s3.serve_forever(), s4.serve_forever())

    if os.name == "nt":
        on_window_closed(world)
        import signal; signal.signal(signal.SIGBREAK, lambda *a: signal.raise_signal(signal.SIGINT))      # Ctrl+Break ends it like Ctrl+C: saved
    try: asyncio.run(go())
    except KeyboardInterrupt: pass
    finally:
        save_all(world)
        logging.getLogger("world").info("saved, the server ends")
        writer.stop()


def save_all(world):
    """Everybody who is still in the world, and what the database has not written yet."""
    for p in list(world.players.values()):
        try:
            if p.ch: world.db.save_char(p.ch)
        except Exception: logging.getLogger("world").exception("last save of %s", p.ch.get("name"))
    world.db.close()


def on_window_closed(world):
    """Windows ends the program a few seconds after somebody closes its window: long enough to save."""
    import ctypes

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
    def closing(event):
        if event in (2, 5, 6): save_all(world)              # window closed, user signs out, PC shuts down
        return 0
    on_window_closed.keep = closing
    ctypes.windll.kernel32.SetConsoleCtrlHandler(closing, 1)


if __name__ == "__main__":
    main()
