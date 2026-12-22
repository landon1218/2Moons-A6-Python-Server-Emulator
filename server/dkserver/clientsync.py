"""What the client tells its server about itself (client side: a11ui/batchg.cpp).

  C->S 0x50f0030 {u32 0}    the map is loaded and the character stands on it
  C->S 0x7000002 {u16 length, u16 0, text}    "Send" in the GM announcement window (client 0x6f8aa0; opened with .announce)

A change of place (warp, dungeon door, teleporter, portal, revive) tells the server to hold back what is around for up to 3 seconds
(GameSession.hold_until), because packets that arrive while the client still builds the map are lost.  With this message it ends as
soon as the client is ready: at once after a door on the same map, about 2 seconds later on another map."""
import logging, time
from . import roles

log = logging.getLogger("game")

ARRIVAL = 16.0          # tiles; a step reported further away than this while a map loads was made before the warp


class ClientSyncMixin:
    """Mixed into GameSession."""
    MOD_HANDLERS = {0x50f0030: "on_map_loaded", 0x7000002: "on_gm_announce"}
    MOD_NAMES = {0x50f0030: "MAP_LOADED", 0x7000002: "GM_ANNOUNCE"}

    async def on_gm_announce(self, p, f8):
        text = bytes(p[4:]).split(b"\0")[0].decode("latin-1").strip()[:200]
        if not self.ch or not text: return
        if not roles.can(getattr(self, "gm", ""), "announce"):
            return log.warning("%s sent an announcement without the right to", self.ch["name"])
        log.info("%s announces: %s", self.ch["name"], text)
        self.server.announce_banner(text)

    async def on_map_loaded(self, p, f8):
        if not self.ch: return
        self.hold_until = min(self.hold_until, time.monotonic())
        self.tracker_sync(force=True)
        em = getattr(self.server, "events", None)
        if em: em.on_map_loaded(self)
        self.play_revive()                       # before the first frame shows the character standing

    def stale_step(self, x, y):
        """A step the client made before it knew of the warp: it would put the character back where it came from."""
        return time.monotonic() < self.hold_until and self.dist(x, y) > ARRIVAL
