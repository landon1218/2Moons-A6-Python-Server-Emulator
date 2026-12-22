"""Local admin/debug console (127.0.0.1 only). One command per line; reply is the result text.

  send <msgid hex> <payload hex>     send a raw message to the (first) in-game player
  py <python expression or statement> evaluate with  world, s (first GameSession), struct  in scope
Use:  python tools/admin.py "send 05040000 ..."   or  python tools/admin.py "py s.ch['x']"
"""
import asyncio, struct, traceback, logging

log = logging.getLogger("admin")


async def serve(world, port):
    async def cb(r, w):
        try:
            while True:
                line = await r.readline()
                if not line:
                    break
                cmd = line.decode("utf-8", "replace").strip()
                try:
                    out = await run(world, cmd)
                except Exception:
                    out = traceback.format_exc()
                w.write((str(out) + "\n\x00\n").encode("utf-8", "replace"))
                await w.drain()
        finally:
            w.close()
    srv = await asyncio.start_server(cb, "127.0.0.1", port)
    log.info("admin console on 127.0.0.1:%d", port)
    return srv


async def run(world, cmd):
    # the first player with a connection (tools/bench_sellers.py and the player bots have none)
    s = next((p for p in world.players.values() if getattr(p, "w", None) is not None), None)
    verb, _, rest = cmd.partition(" ")
    if verb == "send":
        mid, _, hx = rest.partition(" ")
        s.send(int(mid, 16), bytes.fromhex(hx.replace(" ", "")))
        await s.w.drain()
        return "sent"
    if verb == "py":
        env = world.__dict__.setdefault("_admin_env", {})
        env.update(world=world, s=s, struct=struct, asyncio=asyncio)
        try:
            r = eval(rest, env)
        except SyntaxError:
            exec(rest, env); r = "ok"
        if asyncio.iscoroutine(r):
            r = await r
        if s:
            await s.w.drain()
        return repr(r)
    return "unknown command"
