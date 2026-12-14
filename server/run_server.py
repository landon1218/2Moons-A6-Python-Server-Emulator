"""2Moons local server. Start:  python run_server.py   (reads config.json)"""
import asyncio, json, logging, os, sys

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
    cfg = json.load(open(os.path.join(HERE, "config.json")))
    os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
    from dkserver import controlpanel
    log_buf = controlpanel.install_log_buffer()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(os.path.join(HERE, "logs", "server.log")),
                                  log_buf],
                        force=True)   # install_log_buffer already gave root a handler: without force
                                      # basicConfig is a no-op and nothing reaches server.log or stdout
    world = World(cfg)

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
        await asyncio.gather(s1.serve_forever(), s2.serve_forever(), s3.serve_forever(), s4.serve_forever())

    asyncio.run(go())


if __name__ == "__main__":
    main()
