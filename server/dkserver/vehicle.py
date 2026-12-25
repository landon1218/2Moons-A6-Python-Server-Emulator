"""Mounts ("Vehicle", client NetHandler@Vehicle 0x70a6c0).  Mount tokens are itemetc Type 6 Code 4 (class 0x604,
e.g. 62001 Equus) worn in suit slot 6/7/19/20; vehicle/vehicle.csv gives the summon / dismiss delays.
The main-bar button (btn_vehicle, disabled in the UI file) is enabled by VehicleButtonUI once the client's vehicle
state sees a mount in the suit at login (LoadSuit).

  C->S 0x52a0000 start summoning  -> S->C 0x52a0001 {u8 result} 0: client shows the delay bar (StartDelay),
                                      1..5 errors (msg 2005/0xd, 0xb, 0xc, 0x16, 0xe); 1 = "already mounted" and the
                                      client goes into its riding state, the others put it on foot
  C->S 0x52a0002 delay finished   -> S->C 0x52a0003 {u8 result} 0: riding
  C->S 0x52a0004 start dismissing -> S->C 0x52a0005 {u32 actor, u8 result} 0: delay bar (EndDelay)
  C->S 0x52a0006 delay finished   -> S->C 0x52a0007 {u8 result} 0: on foot
  S->C 0x52a0008 {u32 actor, u8 riding}: actor->vehicle vfn 0x2c(riding) (0x5253b0): 1 = mount (model effect 36/0/1/1
        and the riding flag +0xc0), 0 = dismount puff (36/0/1/4).  Sent to the rider and everyone who sees them.
"""
import logging, struct, time

log = logging.getLogger("vehicle")

MOUNT_CLASS = 0x604
SPEED_BONUS = 1.6           # riding: run speed multiplier used by the server's own movement checks


class VehicleMixin:
    MOD_HANDLERS = {0x52a0000: "on_vehicle_summon", 0x52a0002: "on_vehicle_summoned",
                    0x52a0004: "on_vehicle_dismiss", 0x52a0006: "on_vehicle_dismissed"}

    def mount_item(self):
        for pos, it in self.ch.get("suit", []):
            if pos in self.PART_OF_SLOT and self.item_class(it)[1] == MOUNT_CLASS:
                return it
        return None

    # suit slot of the mount -> look part / riding part (client Vehicle::Manager::Start 0x612f10)
    PART_OF_SLOT = {6: 7, 7: 8, 19: 9, 20: 10}

    def mount_slot(self):
        for pos, it in self.ch.get("suit", []):
            if pos in self.PART_OF_SLOT and self.item_class(it)[1] == MOUNT_CLASS:
                return pos
        return None

    def riding_part(self):
        """look +0x76 while riding (0 on foot)"""
        if not getattr(self, "riding", False):
            return 0
        return self.PART_OF_SLOT.get(self.mount_slot(), 0)

    def _vehicle_look(self):
        """0x5080001 PC look change (client 0x537720) to the rider and everyone who sees them: its +0x3c riding
        part is what makes the client attach the mount model (look +0x76 -> 0x526cb0).  The rider's own client
        only takes +0x30 style, +0x32 aura, +0x3a/+0x3b and +0x3c from it; viewers also take the look parts."""
        rec = self.look_record()
        for q in self.server.players_on(self.ch["map"]):
            if q is self or self.ch["id"] in getattr(q, "known_pc", ()):
                q.send(0x5080001, rec)

    def _vehicle_reply(self, msg, payload):
        self.send(msg, payload + bytes(16 - len(payload)))

    def _vehicle_refresh(self, state=None):
        """0x52a0008 {actor, u8 state} -> PC info vfn 0x2c (0x5253b0): 0 = dismount puff (effect 36/0/1/4),
        1 = summon light (36/0/1/1, the ring) and flag +0xc0 = 1, any other value is stored in +0xc0 as is.
        The mount-model attach (0x526cb0, runs when the PC's active part +0x76 is a vehicle slot 7..10) plays
        the 'mount appears' effect when +0xc0 == 2 and clears it: 2 = mounted."""
        if state is None:
            state = 2 if getattr(self, "riding", False) else 0
        pl = struct.pack("<IB", self.ch["id"], state) + bytes(11)
        for q in self.server.players_on(self.ch["map"]):
            if q is self or self.ch["id"] in getattr(q, "known_pc", ()):
                q.send(0x52a0008, pl)

    def get_off(self, pos=None):
        """Off the mount at once, on both sides, also in the middle of summoning or dismissing it.  With pos: only if that is
        the suit slot of the mount.  To be called BEFORE the token leaves the suit.  0x52a0007 {0} (0x70a5a0) closes the delay
        bar and ends the ride whatever state the client is in."""
        if not (getattr(self, "riding", False) or getattr(self, "vehicle_state", None)):
            return False
        if pos is not None and pos != self.mount_slot():
            return False
        self.vehicle_state, self.riding, self.got_off_at = None, False, time.monotonic()
        log.info("%s is taken off the mount", self.ch["name"])
        self._vehicle_reply(0x52a0007, bytes([0]))
        self._vehicle_refresh()
        self._vehicle_look()
        return True

    def mount_held(self, pos):
        """True: the client would refuse to let go of the token in suit slot pos now, so a click on it has to fail here too.
        Its check (0x64d900) reads a copy of the ride state (PC part +0xa1c, item +0xa28) that is renewed one picture after
        0x52a0007 (0x64d6d0): a 0x50c0001 {0} that comes in together with it is still refused there, and the two inventories
        part.  So a click on the ridden mount only gets the rider off.  The client asks again after it has read that answer,
        and then its copy is up to date."""
        if pos != self.mount_slot():
            return False
        if self.get_off(pos):
            self.sys_msg("You get off your mount.  Click it again to take the token.")
        elif time.monotonic() - getattr(self, "got_off_at", -9) > 1:
            return False
        self.got_off_at = -9
        return True

    async def on_vehicle_summon(self, p, f8):
        ch = self.ch
        if not ch:
            return
        from .gamedata import data
        res = 0
        if self.dead:
            res = 5                                  # not 1: "already mounted" also puts the client into the riding state (0x70a350)
        elif not self.mount_item():
            res = 2
        elif data().maps.get(ch["map"], {}).get("vehicle") == 0 and data().maps.get(ch["map"], {}).get("dungeon"):
            res = 3                                  # IsVehicle=0 dungeons
        self.vehicle_state = "summoning" if not res else None
        log.info("%s summons mount %s -> %d", ch["name"], self.mount_item() and self.mount_item()["i"], res)
        self._vehicle_reply(0x52a0001, bytes([res]))
        if not res:
            self._vehicle_refresh(1)                # summon light while the delay bar runs

    async def on_vehicle_summoned(self, p, f8):
        if not self.ch:
            return
        ok = getattr(self, "vehicle_state", None) == "summoning" and self.mount_item() and not self.dead
        self.vehicle_state = "riding" if ok else None
        self.riding = bool(ok)
        self._vehicle_reply(0x52a0003, bytes([0 if ok else 1]))
        if ok:
            self._vehicle_refresh()
            self._vehicle_look()

    async def on_vehicle_dismiss(self, p, f8):
        if not self.ch:
            return
        ok = getattr(self, "vehicle_state", None) == "riding"
        if ok:
            self.vehicle_state = "dismissing"
        self._vehicle_reply(0x52a0005, struct.pack("<IB", self.ch["id"], 0 if ok else 1))
        if not ok:
            self._vehicle_reply(0x52a0007, bytes([0]))   # the client believes it rides: the refusal alone would leave it at that

    async def on_vehicle_dismissed(self, p, f8):
        if not self.ch:
            return
        self.vehicle_state = None
        self.riding = False
        self.got_off_at = time.monotonic()
        self._vehicle_reply(0x52a0007, bytes([0]))
        self._vehicle_refresh()
        self._vehicle_look()
