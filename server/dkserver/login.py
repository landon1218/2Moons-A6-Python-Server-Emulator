"""Login server session (category 0x03 messages)."""
import logging, struct
from .net import Session
from .proto import cstr, fixstr
from . import pcdata

log = logging.getLogger("login")


MOST_CHARS = 6      # character_list_btn_0 - _5: the character window has no more


def most_chars(cfg):
    """config.json "max_chars_per_account", as many as the client can show"""
    try: n = int(cfg.get("max_chars_per_account", cfg.get("max_chars", 5)))
    except (TypeError, ValueError): n = 5
    return max(1, min(MOST_CHARS, n))


class LoginSession(Session):
    server_name = "login"
    HANDLERS = {0x3000000: "on_login", 0x3000004: "on_login", 0x3000005: "on_login",
                0x3000006: "on_login", 0x3000007: "on_login", 0x3000008: "on_login",
                0x3000002: "on_logout", 0x2060000: "on_pclist",
                0x3020000: "on_create", 0x3020002: "on_delete",
                0x3010000: "on_checkout", 0x3010002: "on_checkin"}
    NAMES = {0x3000000: "LOGIN_REQ", 0x3000007: "LOGIN_REQ3", 0x3000001: "LOGIN_ACK",
             0x3000002: "LOGOUT_REQ", 0x3000003: "LOGOUT_ACK",
             0x2060000: "PCLIST_REQ", 0x2060001: "PCLIST_END", 0x2040000: "PC_INFO", 0x2040001: "PC_SUIT", 0x2060002: "PC_NAME", 0x2060003: "PCLIST_SHOW",
             0x3020000: "CREATE_REQ", 0x3020001: "CREATE_ACK", 0x3020002: "DELETE_REQ", 0x3020003: "DELETE_ACK",
             0x3010000: "CHECKOUT_REQ", 0x3010001: "CHECKOUT_ACK",
             0x3010002: "CHECKIN_REQ", 0x3010003: "CHECKIN_ACK",
             0x20081: "HANDSHAKE_REPLY", 0x20005: "ACK"}
    # (user offset, user len, pw offset, pw len) within the payload, per request id
    LAYOUT = {0x3000000: (0, 17, 17, 17), 0x3000004: (0, 17, 17, 65), 0x3000005: (0, 65, 65, 65),
              0x3000006: (0, 129, 129, 65), 0x3000007: (0, 33, 33, 65), 0x3000008: (0, 33, 33, 65)}

    async def on_login(self, p, f8, msg_id=None):
        uo, ul, po, pl = self.LAYOUT.get(self.cur_id, (0, 17, 17, 17))
        user, pw = cstr(p[uo:uo + ul]), cstr(p[po:po + pl])
        cfg = self.server.cfg
        acc, err = self.server.db.login(user, pw, cfg.get("auto_create_accounts", True), [g.lower() for g in cfg.get("gm_accounts", [])],
                                           {k.lower(): v for k, v in cfg.get("staff_accounts", {}).items()})
        log.info("login user=%r -> account %d err %d", user, acc, err)
        self.account_id, self.user = acc, user
        self.gm = self.server.db.get_role(acc) if acc else ""   # staff role (roles.py), "" = player
        if err == 0:
            self.server.pending_logins[user.lower()] = acc
        # 0x3000001: +0x10 account id, +0x14 result (0 ok), +0x18 u32, +0x1c name string, +0x2b flag
        body = struct.pack("<III", acc, err, 0) + fixstr(user, 15) + b"\x01" + b"\0" * 4
        self.send(0x3000001, body)

    def _prefix(self, ch):
        # 8 bytes between header and record (client reads records at msg+0x18); char id + slot
        return struct.pack("<II", ch["id"], ch["slot"])

    async def on_pclist(self, p, f8):
        """0x2060000 request pc list -> per char: 0x2040000 LoadInfo, 0x2040001 LoadSuit, 0x2060002 name; then 0x2060001"""
        chars = self.server.db.chars(getattr(self, "account_id", 0))
        for ch in chars:
            pre = self._prefix(ch)
            try:                    # build all three records first: a char that can't be packed is skipped,
                recs = (pcdata.loadinfo(ch), pcdata.loadsuit(ch),     # never allowed to cut off PCLIST_END
                        pcdata.name_rec(pcdata.char_shown_name(ch, getattr(self, "gm", False))))
            except Exception:
                log.exception("pclist: can't pack char %s (id %s), skipped", ch.get("name"), ch.get("id"))
                continue
            self.send(0x2040000, pre + recs[0])
            self.send(0x2040001, pre + recs[1])
            self.send(0x2060002, pre + recs[2])
        self.send(0x2060001, b"")
        self.send(0x2060003, b"")   # "show list" trigger: builds character_list_btn N from received PCs
        log.info("pclist account %s -> %d chars", getattr(self, "account_id", 0), len(chars))

    async def on_create(self, p, f8):
        """0x3020000: +0x10 name char[25], +0x29 u8 start town (its map: 0 Braiken, 7 Loa), +0x2a u8 class -> 0x3020001 (+0x10 i32 result, <0 = error)"""
        name, start, cls = cstr(p[0:25]), p[25], p[26]
        acc = getattr(self, "account_id", 0)
        chars = self.server.db.chars(acc)
        err = 0
        if not acc: err = -1
        elif cls not in pcdata.tables().classes: err = -1      # the columns of pc/pcclass.csv
        elif len(chars) >= most_chars(self.server.cfg): err = -3
        elif not (2 <= len(name) <= 16) or not all(c.isalnum() for c in name): err = -2
        else:
            slot = min(set(range(8)) - {c["slot"] for c in chars})
            cid = self.server.db.create_char(acc, slot, name, pcdata.new_char(cls, start))
            if not cid: err = -11  # name taken (the client: -2 naming rules, -3 too many characters, -11 name in use, -12 banned word)
        log.info("create char %r class %d start %d -> %d", name, cls, start, err)
        self.send(0x3020001, struct.pack("<i", err) + b"\0" * 12)

    async def on_delete(self, p, f8):
        """0x3020002: +0x10 name -> 0x3020003 (+0x10 i32 result)"""
        name = pcdata.strip_tag(cstr(p[0:25]))
        ch = next((c for c in self.server.db.chars(getattr(self, "account_id", 0)) if c["name"].lower() == name.lower()), None)
        if ch: self.server.db.delete_char(ch["id"])
        log.info("delete char %r -> %s", name, bool(ch))
        self.send(0x3020003, struct.pack("<i", 0 if ch else -1) + b"\0" * 12)

    async def on_checkout(self, p, f8):
        """0x3010000 "Connect" button: +0x10 char[25] name -> 0x3010001.
        Reply (FUN_0050be20): +0x10 i32 result (0 OK; else error 400/-result); +0x14 char[8] server-group string,
        compared with the client's CONNECTION table current string ("NODATA") -- must match, else the client
        reconnects to the login server with error 400/5 or 400/6; +0x1c u32 (only used on that mismatch path).
        After OK the client drops this connection and connects to the channellist.csv game server, then sends LOCK."""
        name = pcdata.strip_tag(cstr(p[0:25]))
        acc = getattr(self, "account_id", 0)
        ch = next((c for c in self.server.db.chars(acc) if c["name"].lower() == name.lower()), None)
        err = 0 if ch else -1
        if ch:
            self.server.pending_checkout[acc] = ch["id"]
        log.info("checkout account %s char %r -> %d", acc, name, err)
        # the client's CONNECTION table holds "NODATA" (read live at mgr+0x1c); anything else = server transfer
        self.send(0x3010001, struct.pack("<i", err) + b"NODATA\0\0" + struct.pack("<I", 0) + b"\0" * 12)

    async def on_checkin(self, p, f8):
        """0x3010002 (FUN_00509b20) Choose Character / return from Game Server to Login Server:
        +0x10 u32 serial_key (account_id), +0x14 u32 session_server_id,
        +0x18 char[25] char_name, +0x31 char[15] char_no/user.
        Reply 0x3010003 (FUN_00509a30): +0x10 i32 result (0 OK -> client proceeds straight to PCLIST/CharSelect)."""
        serial = struct.unpack_from("<I", p, 0)[0] if len(p) >= 4 else 0
        char_name = pcdata.strip_tag(cstr(p[8:0x21])) if len(p) >= 0x21 else ""
        user_hint = cstr(p[0x21:0x30]) if len(p) >= 0x30 else ""
        acc_row = None
        accounts = self.server.db.accounts()
        if serial:
            acc_row = next((a for a in accounts if a["id"] == serial and not a["banned"]), None)
        if acc_row is None and char_name:
            ch_row = next((c for c in self.server.db.all_chars()
                           if c["name"].lower() == char_name.lower() and not c["banned"]), None)
            if ch_row:
                acc_row = next((a for a in accounts if a["id"] == ch_row["account_id"] and not a["banned"]), None)
        if acc_row is None and user_hint:
            acc_row = next((a for a in accounts if a["name"].lower() == user_hint.lower() and not a["banned"]), None)
        if acc_row:
            self.account_id = acc_row["id"]
            self.user = acc_row["name"]
            self.gm = self.server.db.get_role(acc_row["id"])
            self.server.pending_logins[self.user.lower()] = self.account_id
            err = 0
        else:
            err = -1
        log.info("checkin serial=%d char=%r -> account %s err %d", serial, char_name, getattr(self, "account_id", 0), err)
        self.send(0x3010003, struct.pack("<i", err) + b"\0" * 12)

    async def on_logout(self, p, f8):
        """0x3000002 (LOGOUTCMD_Start) -> 0x3000003 (FUN_00509820): +0x10 i32 result (0 OK -> immediate return to Login screen)."""
        acc = getattr(self, "account_id", 0)
        if acc:
            self.server.pending_checkout.pop(acc, None)
        log.info("logout account=%s user=%r -> 0", acc, getattr(self, "user", ""))
        self.account_id = 0
        self.send(0x3000003, struct.pack("<i", 0) + b"\0" * 12)

    async def dispatch(self, msg_id, seq, f8, payload):
        self.cur_id = msg_id
        await super().dispatch(msg_id, seq, f8, payload)
