"""What the client tells its server about itself (client side: a11ui/batchg.cpp).

  C->S 0x50f0030 {u32 0}    the map is loaded and the character stands on it
  C->S 0x7000002 {u16 length, u16 0, text}    "Send" in the GM announcement window (client 0x6f8aa0; opened with .announce)

A change of place (warp, dungeon door, teleporter, portal, revive) tells the server to hold back what is around (GameSession.hold_until),
because packets that arrive while the client still builds the map are lost.  With this message it ends as soon as the client is ready: at
once after a door on the same map, about 2 seconds later on another map, 10 and more where the disk is slow and the map was not open yet
(a town in its festival dress).  Only a client that never says it (without a11ui.dll) and bots are given a fixed 3 seconds: everybody was,
and what came too early was lost; a summoned creature that was announced while the map still loaded ended the client."""
import logging, struct, time
from . import roles

log = logging.getLogger("game")

ARRIVAL = 16.0          # tiles; a step reported further away than this while a map loads was made before the warp
# What a client that builds its map cannot use, and where the number of the one it is about stands in it.  Those that show somebody are given
# again when the map stands; the rest (steps, words, blows of others) is over by then.  The client's own code takes it for granted that its
# player exists: words of somebody near ended it (0x6b50e0, the speech bubble).
SHOWS = {0x5040000: 0, 0x5050000: 0, 0x5070000: 0, 0x5080000: 0, 0x5090000: 0, 0x5190000: 4, 0x5270000: 4, 0x5020000: 0, 0x5030002: 0, 0x5230003: 12}
TELLS = {0x50d0000: 0, 0x50d0003: 0, 0x50d0005: 0, 0x5080001: 0, 0x5270002: 0, 0x50f002b: 0, 0x50f002c: 0, 0x50f002d: 0, 0x6000005: 8, 0x6000007: 8, 0x6000100: 8}
SILENT, LONGEST = 3.0, 45.0      # seconds a map change is given: to a client that does not say when it is ready, and at most to one that does


def loading(p):
    """Does this player, or the owner of this creature, still look at the loading screen?  Nobody notices or harms them until the map is there
    (or until they strike: on_first_step)."""
    return time.monotonic() < getattr(getattr(p, "owner", None) or p, "hold_until", 0.0)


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

    says_loaded = False                          # this client reports when a map is loaded
    held_since = 0.0

    def hold_back(self):
        """The client is told to change its map: nothing of what is around until it is there."""
        self.held_since = time.monotonic()
        self.hold_until = self.held_since + (LONGEST if self.says_loaded else SILENT)

    def too_early(self, msg, payload):
        """Is this about somebody the client cannot know yet, because it still builds the map?"""
        at = SHOWS.get(msg, TELLS.get(msg))
        if at is None or time.monotonic() >= self.hold_until or len(payload) < at + 4: return False
        who = struct.unpack_from("<I", payload, at)[0]
        if not self.ch or who == self.ch["id"]: return False
        if msg in SHOWS: self.known.discard(who); self.known_pc.discard(who)
        return True

    def on_first_step(self):
        """A step near the place of arrival, or a blow: the map stands, whatever became of the message."""
        now = time.monotonic()
        if self.held_since + SILENT <= now < self.hold_until: self.hold_until = now

    async def on_map_loaded(self, p, f8):
        if not self.ch: return
        self.says_loaded = True
        self.hold_until = min(self.hold_until, time.monotonic())
        self.tracker_sync(force=True)
        em = getattr(self.server, "events", None)
        if em: em.on_map_loaded(self)
        self.play_revive()                       # before the first frame shows the character standing

    def stale_step(self, x, y):
        """A step the client made before it knew of the warp: it would put the character back where it came from."""
        return time.monotonic() < self.hold_until and self.dist(x, y) > ARRIVAL
