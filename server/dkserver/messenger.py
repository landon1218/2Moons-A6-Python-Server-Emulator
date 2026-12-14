"""Messenger / friend list (client NetHandler@Messenger 0x7272c0, UIHandler@Messenger vtable 0x9ee7ec).

Friends are stored per character in ch["friends"] = [{"id", "name", "gm"}] (max 30, the client's own limit in
FUN_00827da0). Friendship is mutual: an accepted request adds each to the other's list, a delete removes both.
All names sent to the client are the names it knows (GM characters carry "[GM]", pcdata.shown_name); names it
sends are stripped of that tag.  Offsets below are body offsets (packet + 0x10).

C->S
  0x14000001  messenger login, sent once after entering the world (36 bytes, only +0x20/+0x21 meaningful)
              -> the friend list (0xa020006 with the silent flag) + "has connected" (0xa000000) to online friends
  0xa020000   friend request: +0x1c name[25]  (target bar "Friend" button, UI slot 38)
  0xa020003   request popup "Yes": +0x1c requester name[25], +0x35 u8 (not an accept flag)   (UI slot 39)
  0xa020005   request popup "No": +0x1c requester name[25]                              (UI slot 42)
  0xa020007   delete friend: +0x1c name[25]                                               (UI slot 40)
  0x14010006  Talk: +0 own name[25], +0x1c target name[25] (UI slot 43): opens the chat window client-side
  0x14010001  chat line (0x134 body): +0 sender name[25], +0x1c target name[25], +0x35 text
  0x14010005  (empty, UI slot 41) - logged
  0x14000002  +0x22 name[25] (UI slot 36) - logged
S->C
  0xa020000   friend request popup to the target: +0 requester name[25]            (0x7262d0)
  0xa020001   request result to the requester: +0x1c u8, +0x1d name[25]  (0x726460)
              0 "request sent" (1006/23), 1 user not found (24), 2 already a friend (25), 3 own list full (26),
              4 target's list full (27), 5 server error (28)
  0xa020004   answer result to the requester: +0x1c u8 (0x725f10): 0 declined (29), 1 user does not exist (30),
              2 failed (31), 3 list full (26), 4 target list full (32), 5 busy (38), 6 doesn't accept (39), 7 (33)
  0xa020006   add entry (0x726a10): +0x1c u8 class (icon), +0x1e u16 map, +0x20 u8 level, +0x21 u8 online,
              +0x22 name[25], +0x37 u8 1 = silent (re/patches/messenger_silent_add.py; else "Added to friend list")
  0xa020008   delete result (0x7266b0): +0x1c u8 0 deleted (34) / 1 not a friend (35) / 2 error (36), +0x1d name
  0xa000000   friend connected (0x726c20): +0x1c name[25], +0x35 u8 class, +0x36 u16, +0x38 u8, +0x39 u8 (1006/45)
  0x14010001  chat line to the target, same layout as the request (0x726e90)
  0x14010006  "<name> does not accept any requests." (1006/42): +0 name[25]   (0x727170)
"""
import logging, struct

from .pcdata import shown_name, strip_tag

log = logging.getLogger("messenger")

MAX_FRIENDS = 30


def _enc(s, size):
    b = (s or "").encode("latin-1", "replace")[:size - 1]
    return b + bytes(size - len(b))


def _cstr(p, off, maxlen):
    raw = bytes(p[off:off + maxlen]).split(b"\0", 1)[0]
    return raw.decode("latin-1", "replace").strip()


def _cname(p, off):
    return strip_tag(_cstr(p, off, 25))


class MessengerMixin:
    MOD_HANDLERS = {
        0x14000001: "on_msn_login",
        0x14000002: "on_msn_misc",
        0x14010001: "on_msn_chat",
        0x14010005: "on_msn_misc",
        0x14010006: "on_msn_talk",
        0x0a020000: "on_friend_request",
        0x0a020003: "on_friend_answer",
        0x0a020005: "on_friend_cancel",
        0x0a020007: "on_friend_delete",
    }
    MOD_NAMES = {
        0x14000001: "CQ_MSN_LOGIN", 0x14000002: "CQ_MSN_14000002", 0x14010001: "MSN_CHAT",
        0x14010005: "CQ_MSN_14010005", 0x14010006: "CQ_MSN_TALK",
        0x0a020000: "FRIEND_REQUEST", 0x0a020001: "SA_FRIEND_REQUEST", 0x0a020003: "CQ_FRIEND_ANSWER",
        0x0a020004: "SA_FRIEND_ANSWER", 0x0a020005: "CQ_FRIEND_0A020005", 0x0a020006: "SN_FRIEND_ADD",
        0x0a020007: "CQ_FRIEND_DELETE", 0x0a020008: "SA_FRIEND_DELETE", 0x0a000000: "SN_FRIEND_CONNECT",
    }

    # ---- helpers ----
    def friends(self):
        return self.ch.setdefault("friends", [])

    def _msn_online(self, name):
        nl = strip_tag(name).lower()
        for s in list(self.server.players.values()):
            if s.ch and getattr(s, "in_world", False) and s.ch["name"].lower() == nl:
                return s
        return None

    def _msn_char_by_name(self, name):
        nl = strip_tag(name).lower()
        for c in self.server.db.all_chars():
            if c["name"].lower() == nl:
                return c
        return None

    @staticmethod
    def _msn_shown(sess):
        from .pcdata import session_name
        return session_name(sess)

    def _msn_entry(self, f, silent):
        """0xa020006 body for friend record f (online session looked up for class/map/level)."""
        s = self.server.players.get(f["id"])
        on = bool(s and s.ch and getattr(s, "in_world", False))
        if on:
            cls, mp, lv, gm, rb = (s.ch.get("cls", 0), s.ch.get("map", 0), s.ch.get("level", 1),
                                   getattr(s, "gm", False), s.ch.get("rebirth", 0))
        else:
            c = self.server.db.char(f["id"]) or {}
            cls, mp, lv, gm, rb = (c.get("cls", f.get("cls", 0)), c.get("map", 0), c.get("level", 1),
                                   f.get("gm", False), c.get("rebirth", f.get("rebirth", 0)))
        b = bytearray(0x38)
        b[0x1c] = int(cls) & 0xFF
        struct.pack_into("<H", b, 0x1e, int(mp) & 0xFFFF)
        b[0x20] = min(int(lv), 255)
        b[0x21] = 1 if on else 0
        # name[25] would run to +0x3b but the body is 0x38 bytes: +0x22..+0x36 holds up to 20 chars + NUL and
        # +0x37 (the name's 22nd byte, never reached by a NUL-terminated name) is the silent flag.
        b[0x22:0x37] = _enc(shown_name(f["name"], gm, rb), 21)
        b[0x37] = 1 if silent else 0
        return bytes(b)

    def _msn_add(self, other_sess, silent=False):
        """put other_sess's character on my list (DB) and tell my client."""
        lst = self.friends()
        oc = other_sess.ch
        if not any(f["id"] == oc["id"] for f in lst):
            lst.append({"id": oc["id"], "name": oc["name"], "gm": bool(getattr(other_sess, "gm", False)),
                        "cls": oc.get("cls", 0)})
            self.save()
        f = next(f for f in lst if f["id"] == oc["id"])
        self.send(0x0a020006, self._msn_entry(f, silent))

    # ---- login / logout ----
    async def on_msn_login(self, p, f8):
        if not self.ch:
            return
        self.send_friend_list()

    def send_friend_list(self):
        lst = self.friends()
        for f in lst[:MAX_FRIENDS]:
            self.send(0x0a020006, self._msn_entry(f, True))
        me = self._msn_shown(self)
        for f in lst:
            s = self.server.players.get(f["id"])
            if s and s.ch and getattr(s, "in_world", False) and any(x["id"] == self.ch["id"] for x in s.friends()):
                b = bytearray(0x3c)
                b[0x1c:0x35] = _enc(me, 25)
                b[0x35] = int(self.ch.get("cls", 0)) & 0xFF
                struct.pack_into("<H", b, 0x36, int(self.ch.get("map", 0)) & 0xFFFF)
                b[0x38] = min(int(self.ch.get("level", 1)), 255)
                b[0x39] = 1
                s.send(0x0a000000, bytes(b))
        log.info("%s messenger login: %d friends", self.ch["name"], len(lst))

    def notify_friends_logout(self):
        """0xa020002 status update (0x725de0: +0 name[25], +0x1c u8 class, +0x1e u16 map, +0x20 u8 level,
        +0x21 u8 online) with online = 0 to every online friend."""
        if not self.ch:
            return
        me = self._msn_shown(self)
        for f in self.ch.get("friends") or []:
            s = self.server.players.get(f["id"])
            if s and s is not self and s.ch and getattr(s, "in_world", False):
                b = bytearray(0x38)
                b[0:25] = _enc(me, 25)
                b[0x1c] = int(self.ch.get("cls", 0)) & 0xFF
                struct.pack_into("<H", b, 0x1e, int(self.ch.get("map", 0)) & 0xFFFF)
                b[0x20] = min(int(self.ch.get("level", 1)), 255)
                s.send(0x0a020002, bytes(b))

    # ---- requests ----
    async def on_friend_request(self, p, f8):
        if not self.ch or len(p) < 0x35:
            return
        name = _cname(p, 0x1c)
        target = self._msn_online(name)

        def res(code):
            self.send(0x0a020001, bytes(0x1c) + bytes([code]) + _enc(name, 25) + bytes(2))
        if not target or target is self:
            return res(1)
        if any(f["id"] == target.ch["id"] for f in self.friends()):
            return res(2)
        if len(self.friends()) >= MAX_FRIENDS:
            return res(3)
        if len(target.friends()) >= MAX_FRIENDS:
            return res(4)
        if target.ch.get("msn_decline"):
            return self.send(0x14010006, _enc(self._msn_shown(target), 25) + bytes(0x1f))
        pend = target.__dict__.setdefault("_friend_offers", {})
        pend[self.ch["id"]] = self.ch["name"].lower()
        target.send(0x0a020000, _enc(self._msn_shown(self), 25) + bytes(0x38 - 25))
        res(0)
        log.info("%s sent a friend request to %s", self.ch["name"], target.ch["name"])

    def _take_offer(self, requester_name):
        pend = self.__dict__.get("_friend_offers") or {}
        nl = strip_tag(requester_name).lower()
        rid = next((cid for cid, n in pend.items() if n == nl), None)
        if rid is not None:
            del pend[rid]
        return rid

    async def on_friend_answer(self, p, f8):
        if not self.ch or len(p) < 0x36:
            return
        name = _cname(p, 0x1c)
        # verified live: the popup's Yes sends 0xa020003, No sends 0xa020005; +0x35 is not an accept flag
        log.info("%s friend answer yes name=%s +0x35=%d", self.ch["name"], name, p[0x35])
        accept = True
        rid = self._take_offer(name)
        req = self.server.players.get(rid) if rid is not None else None
        if not req or not req.ch:
            log.info("%s answered a friend request from %s (gone)", self.ch["name"], name)
            return
        if not accept:
            req.send(0x0a020004, bytes(0x1c) + bytes([0]) + bytes(0x1b))
            log.info("%s declined %s's friend request", self.ch["name"], req.ch["name"])
            return
        if len(self.friends()) >= MAX_FRIENDS or len(req.friends()) >= MAX_FRIENDS:
            req.send(0x0a020004, bytes(0x1c) + bytes([4]) + bytes(0x1b))
            return
        req._msn_add(self)
        self._msn_add(req)
        log.info("%s and %s are now friends", req.ch["name"], self.ch["name"])

    async def on_friend_cancel(self, p, f8):
        if not self.ch:
            return
        name = _cname(p, 0x1c)
        log.info("%s declined the friend request from %s", self.ch["name"], name)
        rid = self._take_offer(name)
        req = self.server.players.get(rid) if rid is not None else None
        if req and req.ch:
            req.send(0x0a020004, bytes(0x1c) + bytes([0]) + bytes(0x1b))

    async def on_friend_delete(self, p, f8):
        if not self.ch:
            return
        name = _cname(p, 0x1c)
        lst = self.friends()
        f = next((x for x in lst if x["name"].lower() == name.lower()), None)
        shown = shown_name(f["name"], f.get("gm"), f.get("rebirth", 0)) if f else name
        if not f:
            return self.send(0x0a020008, bytes(0x1c) + bytes([1]) + _enc(shown, 25) + bytes(2))
        lst.remove(f)
        self.save()
        self.send(0x0a020008, bytes(0x1c) + bytes([0]) + _enc(shown, 25) + bytes(2))
        # mutual: drop me from their list too (online client gets the same notice, offline record is edited)
        other = self.server.players.get(f["id"])
        if other and other.ch:
            ol = other.friends()
            mine = next((x for x in ol if x["id"] == self.ch["id"]), None)
            if mine:
                ol.remove(mine)
                other.save()
                other.send(0x0a020008, bytes(0x1c) + bytes([0]) + _enc(self._msn_shown(self), 25) + bytes(2))
        else:
            oc = self.server.db.char(f["id"])
            if oc and oc.get("friends"):
                oc["friends"] = [x for x in oc["friends"] if x["id"] != self.ch["id"]]
                self.server.db.save_char(oc)
        log.info("%s removed %s from friends", self.ch["name"], f["name"])

    # ---- chat ----
    async def on_msn_talk(self, p, f8):
        if not self.ch:
            return
        log.info("%s messenger talk -> %s", self.ch["name"], _cname(p, 0x1c))

    async def on_msn_chat(self, p, f8):
        if not self.ch or len(p) < 0x36:
            return
        tname = _cname(p, 0x1c)
        text = _cstr(p, 0x35, 0x100)
        target = self._msn_online(tname)
        if not target or not any(f["id"] == target.ch["id"] for f in self.friends()):
            return
        if target.ch.get("msn_decline"):
            return self.send(0x14010006, _enc(self._msn_shown(target), 25) + bytes(0x1f))
        out = bytearray(0x134)
        out[0:25] = _enc(self._msn_shown(self), 25)
        out[0x1c:0x35] = _enc(self._msn_shown(target), 25)
        out[0x35:0x134] = _enc(text, 0x134 - 0x35)
        target.send(0x14010001, bytes(out))
        log.info("msn %s -> %s: %s", self.ch["name"], target.ch["name"], text)

    async def on_msn_misc(self, p, f8):
        if not self.ch:
            return
        log.info("%s messenger misc %s", self.ch["name"], bytes(p[:0x40]).hex())
