"""Voice chat: hands on what the clients record (client side: a11ui/voice.cpp; option window, tab Sound).

  C->S 0x50f0033 {u8 flags, u8 to, u16 number, s16 value, u8 index, u8 0, 320 bytes}    40 ms of speech: 16 kHz mono, IMA ADPCM (4 bits a sample)
                  flags: 1 the last piece of what is said;  to: 0 near and party, 1 party, 2 near
  C->S 0x50f0034 {u8 on}                                                                the player has voice chat switched on / off
  S->C 0x50f0033 {u32 who, u8 loudness, u8 flags, u16 number, the same 324 bytes}       flags: 1 the last piece, 2 from the party
  S->C 0x50f0035 {u32 who, u8 talking}                                                  somebody in sight or in the party talks to others: only the speaker sign

Near: full loudness up to FULL tiles, quieter with the distance, nothing beyond "radius".  The party hears each other anywhere, always at full
loudness.  config.json "voice_chat": {"enabled": true, "radius": 16}.  Nothing is stored; a muted player (.mute) is not heard."""
import logging, struct, time

from . import party as PA

log = logging.getLogger("voice")
VOICE, LISTEN, TALKS = 0x50f0033, 0x50f0034, 0x50f0035
SOUND = 324                                      # state of the decoder (4) and samples (320)
SIZE = 4 + SOUND
LAST, PARTY = 1, 2                               # flags
BOTH, ONLY_PARTY, ONLY_NEAR = 0, 1, 2
FULL, RADIUS = 3.0, 16.0                         # tiles
RATE, BURST = 30.0, 40.0                         # pieces a second one client may send (it makes 25), and at once after a pause of the connection
AGAIN = 1.0                                      # seconds; the sign is renewed as long as somebody talks


def settings(world):
    c = world.cfg.get("voice_chat") or {}
    return bool(c.get("enabled", True)), max(FULL + 1, min(60.0, float(c.get("radius", RADIUS))))


def here(p):
    """Where a player is now: a walk is reported where it starts."""
    from .world import mi_position, ST_MOVE
    mi = getattr(p, "last_mi", None)
    return mi_position(mi) if mi and mi[11] == ST_MOVE else p.pos


def loudness(d, radius):
    """0 .. 255 at a distance of d tiles."""
    if d >= radius: return 0
    return 255 if d <= FULL else max(1, int(255 * ((radius - d) / (radius - FULL)) ** 1.6))


def listeners(world, p, to, radius):
    """-> [(session, loudness, from the party)]: everybody else with a client who gets the voice (loudness 0: sees only that p talks)."""
    from .world import VIEW
    now = time.monotonic(); mates = [q for q in PA.members(p) if q is not p] if to != ONLY_NEAR else []; out = []; x, y = here(p)
    for q in world.players.values():
        if q is p or q.w is None or not q.ch or not q.in_world or now < q.hold_until: continue
        if q in mates:
            out.append((q, 255 if q.voice_on else 0, True)); continue
        if q.ch["map"] != p.ch["map"]: continue
        a, b = here(q); d = ((a - x) ** 2 + (b - y) ** 2) ** .5
        if d <= VIEW: out.append((q, loudness(d, radius) if q.voice_on and to != ONLY_PARTY else 0, False))
    return out


class VoiceMixin:
    """Mixed into GameSession."""
    MOD_HANDLERS = {VOICE: "on_voice", LISTEN: "on_voice_state"}
    MOD_NAMES = {VOICE: "VOICE", LISTEN: "VOICE_STATE", TALKS: "VOICE_TALKS"}
    voice_on = False                             # hears others
    _voice_left, _voice_at, _voice_sign, _voice_told = BURST, 0.0, None, 0.0

    async def on_voice_state(self, p, f8):
        self.voice_on = bool(p[:1] == b"\1")
        if self.voice_on and not settings(self.server)[0]: self.sys_msg("Voice chat is switched off on this server.")

    def _voice_allowed(self, now):
        from . import gm
        self._voice_left = min(BURST, self._voice_left + (now - self._voice_at) * RATE); self._voice_at = now
        if self._voice_left < 1: return False
        self._voice_left -= 1
        if not gm.muted_for(self): return True
        if now - self._voice_told > 20:
            self._voice_told = now; self.sys_msg("You are muted for %d more minute(s)." % (gm.muted_for(self) // 60 + 1))
        return False

    async def on_voice(self, p, f8):
        now = time.monotonic(); on, radius = settings(self.server)
        if not on or not self.ch or not self.in_world or now < self.hold_until or len(p) < SIZE or not self._voice_allowed(now): return
        flags, to, number = struct.unpack_from("<BBH", p, 0); last = flags & LAST; who = struct.pack("<I", self.ch["id"]); sound = bytes(p[4:SIZE])
        seen, told = self._voice_sign or ({}, 0.0); again = now - told >= AGAIN; new = {}
        for q, loud, mate in listeners(self.server, self, to, radius):
            if loud: q.send(VOICE, who + struct.pack("<BBH", loud, last | (PARTY if mate else 0), number) + sound, quiet=True)
            elif not last:
                if again or q not in seen: q.send(TALKS, who + b"\1\0\0\0")
                new[q] = True
        for q in seen:
            if q not in new and not q.closed: q.send(TALKS, who + bytes(4))
        self._voice_sign = None if last else (new, now if again else told)
