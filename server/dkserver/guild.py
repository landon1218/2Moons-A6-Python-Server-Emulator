"""Full Guild system: creation, disband, emblems/icons, Guild of Glory mark effects,
ranks/permissions, invites, kick/leave, master delegation, notice, guild chat/whisper,
advancement point donation, and guild level-up (2007 Dekaron.exe protocol).

All packet offsets verified directly against bin/Dekaron.exe (FUN_00733420 & 0x72dc10..0x737bc0).
Guild configuration loaded from data/share/guild/guild.csv.
"""
import csv, logging, os, struct

from . import items as I
from .pcdata import shown_name, strip_tag

log = logging.getLogger("guild")

_CFG = None
DEFAULT_RANKS = [
    {"id": 0, "name": "Guild Master", "perms": 0xFFFFFFFF, "enabled": 1},
    {"id": 1, "name": "Sub Master",   "perms": 0x000000FF, "enabled": 1},
    {"id": 2, "name": "Officer",      "perms": 0x00000000, "enabled": 1},
    {"id": 3, "name": "Knight",       "perms": 0x00000000, "enabled": 1},
    {"id": 4, "name": "Veteran",      "perms": 0x00000000, "enabled": 1},
    {"id": 5, "name": "Guard",        "perms": 0x00000000, "enabled": 1},
    {"id": 6, "name": "Soldier",      "perms": 0x00000000, "enabled": 1},
    {"id": 7, "name": "Scout",        "perms": 0x00000000, "enabled": 1},
    {"id": 8, "name": "Recruit",      "perms": 0x00000000, "enabled": 1},
    {"id": 9, "name": "Member",       "perms": 0x00000000, "enabled": 1},
]

# Guild NPC JobTypes (npc.csv) -> S->C open opcodes (FUN_00733420)
NPC_JOB_CREATE     = 8    # S->C 0x09000004 (ui_nameInputWnd.txt)
NPC_JOB_DISBAND    = 9    # S->C 0x0900000a (ui_disbandguild.txt; verified live)
NPC_JOB_EMBLEM     = 10   # S->C 0x09000007 (ui_createmarkwnd.txt; verified live)
NPC_JOB_DEL_EFFECT = 17   # S->C 0x09000011 (ui_delguildmarkeffect.txt)
NPC_JOB_LEVEL_UP   = 20   # S->C 0x09030004 (Guild Level/Adv window)
GUILD_NPC_JOBS = (NPC_JOB_CREATE, NPC_JOB_DISBAND, NPC_JOB_EMBLEM, NPC_JOB_DEL_EFFECT, NPC_JOB_LEVEL_UP)


def guild_cfg():
    global _CFG
    if _CFG is None:
        cfg = {
            "MONEY": 1000000, "ADV": 0, "LEVEL": 50, "PEERAGE": 0,
            "MARKDIL": 100000, "LEVELSTEPONE": 1, "LEVELSTEPTWO": 300,
            "LEVELSTEPTTHREE": 600, "ADVPOINTRATIO": 1000,
        }
        p = os.path.join(I.SHARE, "guild", "guild.csv")
        if os.path.exists(p):
            with open(p, newline="", encoding="latin-1") as f:
                for r in csv.reader(f):
                    if len(r) >= 2 and r[0].strip() and r[1].strip().isdigit():
                        cfg[r[0].strip().upper()] = int(r[1].strip())
        _CFG = cfg
    return _CFG


def _sn(sess):
    """Name of an online session as the client knows it (GM/rebirth tags, pcdata.shown_name)."""
    from .pcdata import session_name
    return session_name(sess)


def _mn(m):
    """Client-visible name of a guild member record (m["gm"]/m["rebirth"] refreshed on login/join)."""
    return shown_name(m.get("name") or "", bool(m.get("gm")), m.get("rebirth", 0))


def _cname(b, off, maxlen):
    """Character name sent by the client, with any authority tag stripped."""
    return strip_tag(_cstr(b, off, maxlen))


def _cstr(b, off, maxlen):
    raw = b[off:off + maxlen]
    nul = raw.find(b"\0")
    if nul != -1:
        raw = raw[:nul]
    return raw.decode("latin-1", "replace").strip()


def _enc(s, size):
    raw = (s or "").encode("latin-1", "replace")[:max(0, size - 1)]
    return raw.ljust(size, b"\0")


def _new_guild_data(master_ch):
    return {
        "master": master_ch["id"],
        "level": 1,
        "points": 0,
        "notice": "",
        "mark_bg": 0,
        "mark_icon": 0,
        "mark_effect": 0,
        "ranks": [dict(r) for r in DEFAULT_RANKS],
        "members": [
            {"id": master_ch["id"], "name": master_ch["name"], "rank": 0,
             "cls": master_ch.get("cls", 0), "level": master_ch.get("level", 1)}
        ],
    }


def _find_member(g, char_id=None, name=None):
    nl = name.lower() if name else None
    for m in g.get("members", []):
        if char_id is not None and m["id"] == char_id:
            return m
        if nl is not None and m["name"].lower() == nl:
            return m
    return None


def _norm_ranks(g):
    ranks = g.get("ranks") or []
    out = []
    for i in range(10):
        r = ranks[i] if i < len(ranks) else DEFAULT_RANKS[i]
        out.append({
            "id": i,
            "name": str(r.get("name", DEFAULT_RANKS[i]["name"]))[:32],
            "perms": int(r.get("perms", DEFAULT_RANKS[i]["perms"])) & 0xFFFFFFFF,
            "enabled": 1 if r.get("enabled", 1) else 0,
        })
    g["ranks"] = out
    return out


def _has_perm(g, member, bit=0):
    if not member:
        return False
    if member["rank"] == 0 or member["id"] == g.get("master"):
        return True
    ranks = _norm_ranks(g)
    r = ranks[member["rank"]] if 0 <= member["rank"] < 10 else None
    if not r:
        return False
    return bool(r["perms"] & bit) if bit else bool(r["perms"])


# ---- packet builders (all offsets verified against FUN_00733420) ----

def pkt_guild_info(g):
    """S->C 0x11000005 (FUN_007306b0): full guild info + mark_bg/mark_icon/mark_effect."""
    body = bytearray(0x240)
    body[0x08:0x208] = _enc(g.get("notice", ""), 0x200)
    body[0x208:0x229] = _enc(g.get("name", ""), 0x21)
    struct.pack_into("<HIHHH", body, 0x22a,
                     int(g.get("level", 1)) & 0xFFFF,
                     int(g.get("points", 0)) & 0xFFFFFFFF,
                     int(g.get("mark_bg", 0)) & 0xFFFF,
                     int(g.get("mark_icon", 0)) & 0xFFFF,
                     int(g.get("mark_effect", 0)) & 0xFFFF)
    struct.pack_into("<I", body, 0x23c, int(g.get("id", 0)) & 0xFFFFFFFF)
    return bytes(body)


def pkt_guild_ranks(g):
    """S->C 0x11000006 (FUN_00733230): 10 rank entries x 39 bytes starting at +0x08."""
    parts = [bytes(8)]
    for i, r in enumerate(_norm_ranks(g)):
        parts.append(struct.pack("<BBI", r["enabled"], i, r["perms"]) + _enc(r["name"], 33))
    return b"".join(parts)


def pkt_guild_members(g):
    """S->C 0x11000007 (FUN_007308e0): CReader stream starting at +0x08:
    u16 hdr(0), u8 count, then per member: u8 (2+len(name)), u8 rank_id, bytes name."""
    members = g.get("members", [])[:255]
    out = bytearray(bytes(8) + struct.pack("<HB", 0, len(members)))
    for m in members:
        nb = _mn(m).encode("latin-1", "replace")[:24]
        out.append(len(nb) + 2)
        out.append(int(m.get("rank", 9)) & 0xFF)
        out.extend(nb)
    return bytes(out)


def pkt_member_status(name, map_id, lv, cls):
    """S->C 0x11030003 (login) / 0x11030005 (silent info update): +0x08 map, +0x0a lv, +0x0e cls, +0x12 name[25]."""
    body = bytearray(0x2c)
    struct.pack_into("<H", body, 0x08, int(map_id) & 0xFFFF)
    body[0x0a] = int(lv) & 0xFF
    body[0x0e] = int(cls) & 0xFF
    body[0x12:0x2b] = _enc(name, 25)
    return bytes(body)


def pkt_member_offline(name):
    """S->C 0x11030006 (FUN_00730470): +0x08 char name[25]."""
    return bytes(8) + _enc(name, 25) + bytes(3)


def pkt_mark_effect(eff_id):
    """S->C 0x11010018 (FUN_00733420): +0x08 u16 mark_effect (EventType 1100..1120 or 0)."""
    return bytes(8) + struct.pack("<H", int(eff_id) & 0xFFFF) + bytes(6)


def pkt_mark_change(mark_bg, mark_icon):
    """S->C 0x11010008 (FUN_00731220): +0x08 u16 mark_bg, +0x0a u16 mark_icon."""
    return bytes(8) + struct.pack("<HH", int(mark_bg) & 0xFFFF, int(mark_icon) & 0xFFFF) + bytes(4)


class GuildMixin:
    MOD_HANDLERS = {
        0x09000000: "on_guild_create",
        0x09000005: "on_guild_close_create",
        0x09000008: "on_guild_close_emblem",
        0x0900000b: "on_guild_close_disband",
        0x0900000f: "on_guild_del_mark_effect",
        0x09000012: "on_guild_close_del_effect",
        0x09020001: "on_guild_invite",
        0x09020004: "on_guild_invite_answer",
        0x09030000: "on_guild_adv_donate",
        0x09030002: "on_guild_level_up",
        0x09030005: "on_guild_close_level",
        0x11010000: "on_guild_disband",
        0x11010003: "on_guild_notice",
        0x11010006: "on_guild_emblem",
        0x11010009: "on_guild_rank_name",
        0x1101000c: "on_guild_rank_perm",
        0x1101000f: "on_guild_rank_both",
        0x11020005: "on_guild_leave",
        0x11020007: "on_guild_kick",
        0x11020009: "on_guild_member_rank",
        0x1102000c: "on_guild_delegate",
        0x11030000: "on_guild_chat",
        0x11030001: "on_guild_whisper",
        0x11030003: "on_guild_status_req",
        0x11030004: "on_guild_status_req",
        0x11030005: "on_guild_status_req",
        0x11030007: "on_guild_notice_chat",
    }

    MOD_NAMES = {
        0x09000000: "CQ_GUILD_CREATE",      0x09000001: "SA_GUILD_CREATE",
        0x09000004: "SN_GUILD_OPEN_CREATE", 0x09000005: "CQ_GUILD_CLOSE_CREATE",
        0x09000006: "SA_GUILD_CLOSE_CREATE", 0x09000007: "SN_GUILD_OPEN_EMBLEM",
        0x09000008: "CQ_GUILD_CLOSE_EMBLEM", 0x09000009: "SA_GUILD_CLOSE_EMBLEM",
        0x0900000a: "SN_GUILD_OPEN_DISBAND", 0x0900000b: "CQ_GUILD_CLOSE_DISBAND",
        0x0900000c: "SA_GUILD_CLOSE_DISBAND", 0x0900000f: "CQ_GUILD_DEL_EFFECT",
        0x09000010: "SA_GUILD_DEL_EFFECT",  0x09000011: "SN_GUILD_OPEN_DEL_EFFECT",
        0x09000012: "CQ_GUILD_CLOSE_DEL_EFFECT", 0x09000013: "SA_GUILD_CLOSE_DEL_EFFECT",
        0x09010000: "SN_GUILD_KICKED",      0x09010001: "SN_GUILD_DISBANDED",
        0x09020001: "CQ_GUILD_INVITE",      0x09020002: "SA_GUILD_INVITE",
        0x09020003: "SN_GUILD_INVITE_OFFER", 0x09020004: "GUILD_INVITE_ANSWER",
        0x09030000: "CQ_GUILD_ADV_DONATE",  0x09030001: "SA_GUILD_ADV_DONATE",
        0x09030002: "CQ_GUILD_LEVEL_UP",    0x09030003: "SA_GUILD_LEVEL_UP",
        0x09030004: "SN_GUILD_OPEN_LEVEL",  0x09030005: "CQ_GUILD_CLOSE_LEVEL",
        0x09030006: "SA_GUILD_CLOSE_LEVEL",
        0x11000005: "SN_GUILD_INFO",        0x11000006: "SN_GUILD_RANKS",
        0x11000007: "SN_GUILD_MEMBERS",     0x11000008: "SN_GUILD_REFRESH",
        0x11010000: "CQ_GUILD_DISBAND",     0x11010001: "SA_GUILD_DISBAND",
        0x11010003: "CQ_GUILD_NOTICE",      0x11010004: "SA_GUILD_NOTICE",
        0x11010005: "SN_GUILD_NOTICE",      0x11010006: "CQ_GUILD_EMBLEM",
        0x11010007: "SA_GUILD_EMBLEM",      0x11010008: "SN_GUILD_EMBLEM",
        0x11010009: "CQ_GUILD_RANK_NAME",   0x1101000a: "SA_GUILD_RANK_NAME",
        0x1101000b: "SN_GUILD_RANK_NAME",   0x1101000c: "CQ_GUILD_RANK_PERM",
        0x1101000d: "SA_GUILD_RANK_PERM",   0x1101000f: "CQ_GUILD_RANK_BOTH",
        0x11010010: "SA_GUILD_RANK_BOTH",   0x11010011: "SN_GUILD_RANK_BOTH",
        0x11010018: "SN_GUILD_MARK_EFFECT",
        0x11020000: "SN_GUILD_MEMBER_EVT",  0x11020005: "CQ_GUILD_LEAVE",
        0x11020006: "SA_GUILD_LEAVE",       0x11020007: "CQ_GUILD_KICK",
        0x11020008: "SA_GUILD_KICK",        0x11020009: "CQ_GUILD_MEMBER_RANK",
        0x1102000a: "SA_GUILD_MEMBER_RANK", 0x1102000b: "SN_GUILD_MEMBER_RANK",
        0x1102000c: "CQ_GUILD_DELEGATE",    0x1102000d: "SA_GUILD_DELEGATE",
        0x11030000: "GUILD_CHAT",           0x11030001: "GUILD_WHISPER",
        0x11030003: "GUILD_MEMBER_LOGIN",   0x11030005: "GUILD_MEMBER_STATUS",
        0x11030006: "GUILD_MEMBER_OFFLINE", 0x11030007: "GUILD_NOTICE_CHAT",
    }

    # ---- helpers ----
    def current_guild(self):
        ch = self.ch
        if not ch:
            return None
        gid = ch.get("guild_id")
        if not gid:
            return None
        g = self.server.db.guild(gid)
        if not g or not _find_member(g, char_id=ch["id"]):
            ch["guild_id"] = 0
            self.save()
            return None
        return g

    def guild_look_fields(self):
        """Returns (mark_bg, mark_icon, mark_effect, rank, level, guild_name_str) for look_record()."""
        g = self.current_guild()
        if not g:
            return (0, 0, 0, 0, 0, "")
        m = _find_member(g, char_id=self.ch["id"])
        return (
            int(g.get("mark_bg", 0)) & 0xFFFF,
            int(g.get("mark_icon", 0)) & 0xFFFF,
            int(g.get("mark_effect", 0)) & 0xFFFF,
            int(m["rank"] if m else 9) & 0xFF,
            int(g.get("level", 1)) & 0xFF,
            g.get("name", ""),
        )

    def _guild_online_sessions(self, guild_id):
        out = []
        for s in list(self.server.players.values()):
            if s.ch and s.in_world and s.ch.get("guild_id") == guild_id:
                out.append(s)
        return out

    def _guild_broadcast(self, guild_id, msg, payload, exclude=None):
        for s in self._guild_online_sessions(guild_id):
            if exclude is not None and s is exclude:
                continue
            s.send(msg, payload)

    def _broadcast_guild_looks(self, guild_id):
        for s in self._guild_online_sessions(guild_id):
            s.broadcast_look()

    def send_guild_state(self, g):
        """Send complete guild state to this session (0x11000005, 6, 7, online statuses, 8)."""
        self.send(0x11000005, pkt_guild_info(g))
        self.send(0x11000006, pkt_guild_ranks(g))
        self.send(0x11000007, pkt_guild_members(g))
        for s in self._guild_online_sessions(g["id"]):
            self.send(0x11030005, pkt_member_status(_sn(s), s.ch["map"], s.ch["level"], s.ch["cls"]))
        self.send(0x11000008, bytes(16))

    def send_guild_login(self):
        """Called from on_enter_ready when a character enters the world."""
        g = self.current_guild()
        if not g:
            return
        m = _find_member(g, char_id=self.ch["id"])
        gm = bool(getattr(self, "gm", False))
        rb = int(self.ch.get("rebirth", 0))
        if m and (m.get("level") != self.ch["level"] or m.get("name") != self.ch["name"]
                  or bool(m.get("gm")) != gm or int(m.get("rebirth", 0)) != rb):
            m["level"] = self.ch["level"]
            m["name"] = self.ch["name"]
            m["gm"] = gm
            m["rebirth"] = rb
            self.server.db.save_guild(g)
        self.send_guild_state(g)
        self._guild_broadcast(g["id"], 0x11030003,
                              pkt_member_status(_sn(self), self.ch["map"], self.ch["level"], self.ch["cls"]),
                              exclude=self)

    def notify_guild_logout(self):
        """Called from on_close when a player disconnects."""
        ch = self.ch
        if not ch or not ch.get("guild_id"):
            return
        self._guild_broadcast(ch["guild_id"], 0x11030006, pkt_member_offline(_sn(self)), exclude=self)

    def notify_guild_update(self):
        """Called on map change or level up to refresh online guild member info."""
        ch = self.ch
        if not ch or not ch.get("guild_id"):
            return
        g = self.current_guild()
        if g:
            m = _find_member(g, char_id=ch["id"])
            if m and (m.get("level") != ch["level"] or int(m.get("rebirth", 0)) != int(ch.get("rebirth", 0))):
                m["level"] = ch["level"]
                m["rebirth"] = int(ch.get("rebirth", 0))
                self.server.db.save_guild(g)
        self._guild_broadcast(ch["guild_id"], 0x11030005,
                              pkt_member_status(_sn(self), ch["map"], ch["level"], ch["cls"]))

    def apply_guild_mark_effect(self, eff_id):
        """Apply (or clear if 0) a Guild of Glory adornment effect ID (EventType 1100..1120 or 0)."""
        g = self.current_guild()
        if not g:
            return 1
        m = _find_member(g, char_id=self.ch["id"])
        if not m:
            return 2
        if m["rank"] != 0 and g.get("master") != self.ch["id"]:
            return 3
        g["mark_effect"] = int(eff_id) & 0xFFFF
        self.server.db.save_guild(g)
        self._guild_broadcast(g["id"], 0x11010018, pkt_mark_effect(g["mark_effect"]))
        self._broadcast_guild_looks(g["id"])
        log.info("%s set guild '%s' mark_effect -> %d", self.ch["name"], g["name"], g["mark_effect"])
        return 0

    # ---- NPC job openers (Blake #135, Cain #734) ----
    def open_guild_job(self, jt):
        self.release_dialog()
        if jt == NPC_JOB_CREATE:
            self.send(0x09000004, bytes(16))
        elif jt == NPC_JOB_DISBAND:
            self.send(0x0900000a, bytes(16))
        elif jt == NPC_JOB_EMBLEM:
            self.send(0x09000007, bytes(16))
        elif jt == NPC_JOB_DEL_EFFECT:
            self.send(0x09000011, bytes(16))
        elif jt == NPC_JOB_LEVEL_UP:
            g = self.current_guild()
            if not g:
                # result 1 = not in guild (FUN_0072f7d0: +0x04 u16 lv, +0x08 u32 pts, +0x0c u8 res)
                self.send(0x09030004, struct.pack("<IH2xIB", 0, 0, 0, 1) + bytes(3))
                return
            m = _find_member(g, char_id=self.ch["id"])
            if not _has_perm(g, m):
                self.send(0x09030004, struct.pack("<IH2xIB", 0, 0, 0, 2) + bytes(3))
                return
            # +0x04 u16 level, +0x08 u32 points, +0x0c u8 result=0
            self.send(0x09030004, struct.pack("<IH2xIB", 0, int(g.get("level", 1)) & 0xFFFF,
                                              int(g.get("points", 0)) & 0xFFFFFFFF, 0) + bytes(3))

    # ---- window close acks (free wait lock 5) ----
    async def on_guild_close_create(self, p, f8):
        self.send(0x09000006, bytes(16))

    async def on_guild_close_disband(self, p, f8):
        self.send(0x0900000c, bytes(16))

    async def on_guild_close_emblem(self, p, f8):
        self.send(0x09000009, bytes(16))

    async def on_guild_close_del_effect(self, p, f8):
        self.send(0x09000013, bytes(16))

    async def on_guild_close_level(self, p, f8):
        self.send(0x09030006, bytes(16))

    # ---- create guild (C->S 0x09000000 -> S->C 0x09000001) ----
    async def on_guild_create(self, p, f8):
        ch = self.ch
        if not ch:
            return
        name = _cstr(p, 0, 33)
        cfg = guild_cfg()
        cost = cfg["MONEY"]
        req_lv = cfg["LEVEL"]
        res = 0
        if self.current_guild():
            res = 1
        elif ch.get("money", 0) < cost:
            res = 2
        elif ch.get("level", 1) < req_lv:
            res = 4
        elif not name or len(name) < 2 or len(name) > 24:
            res = 7
        elif self.server.db.guild_by_name(name):
            res = 6

        if res != 0:
            self.send(0x09000001, struct.pack("<IIB", 0, 0, res) + bytes(7))
            return

        gdata = _new_guild_data(ch)
        gdata["members"][0]["gm"] = bool(getattr(self, "gm", False))
        gid = self.server.db.create_guild(name, gdata)
        if not gid:
            self.send(0x09000001, struct.pack("<IIB", 0, 0, 6) + bytes(7))
            return

        ch["money"] -= cost
        ch["guild_id"] = gid
        self.save()
        g = self.server.db.guild(gid)
        log.info("%s created guild '%s' (id=%d, cost=%d DIL)", ch["name"], name, gid, cost)
        # S->C 0x09000001: +0x00 u32 cost_dil (deducted by client FUN_008275e0), +0x08 u8 res=0
        self.send(0x09000001, struct.pack("<IIB", cost, 0, 0) + bytes(7))
        self.send_guild_state(g)
        self.broadcast_look()

    # ---- disband guild (C->S 0x11010000 -> S->C 0x11010001) ----
    async def on_guild_disband(self, p, f8):
        ch = self.ch
        if not ch:
            return
        g = self.current_guild()
        if not g:
            self.send(0x11010001, bytes(8) + struct.pack("<I", 1) + bytes(4))
            return
        if g.get("master") != ch["id"]:
            self.send(0x11010001, bytes(8) + struct.pack("<I", 2) + bytes(4))
            return
        gid = g["id"]
        gname = g["name"]
        online = self._guild_online_sessions(gid)
        # Clear guild_id on all members (both online and offline DB records)
        for m in g.get("members", []):
            s = self.server.players.get(m["id"])
            if s and s.ch:
                s.ch["guild_id"] = 0
                s.save()
            else:
                off_ch = self.server.db.char(m["id"])
                if off_ch and off_ch.get("guild_id") == gid:
                    off_ch["guild_id"] = 0
                    self.server.db.save_char(off_ch)
        self.server.db.delete_guild(gid)
        log.info("%s disbanded guild '%s' (id=%d)", ch["name"], gname, gid)
        self.send(0x11010001, bytes(8) + struct.pack("<I", 0) + bytes(4))
        for s in online:
            if s is not self:
                s.send(0x09010001, bytes(16))
            s.broadcast_look()

    # ---- delete Guild of Glory emblem effect via NPC job 17 (C->S 0x0900000f -> S->C 0x09000010) ----
    async def on_guild_del_mark_effect(self, p, f8):
        ch = self.ch
        if not ch:
            return
        g = self.current_guild()
        if not g:
            return self.send(0x09000010, struct.pack("<I", 1) + bytes(12))
        if not g.get("mark_effect"):
            return self.send(0x09000010, struct.pack("<I", 4) + bytes(12))
        res = self.apply_guild_mark_effect(0)
        self.send(0x09000010, struct.pack("<I", res) + bytes(12))

    # ---- emblem / icon change (C->S 0x11010006 -> S->C 0x11010007 + 0x11010008 + 0x5080001) ----
    async def on_guild_emblem(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 12:
            return
        mark_bg, mark_icon = struct.unpack_from("<HH", p, 8)
        g = self.current_guild()
        cost = guild_cfg()["MARKDIL"]
        if not g:
            return self.send(0x11010007, bytes(8) + struct.pack("<IIB", 0, 0, 3) + bytes(3))
        m = _find_member(g, char_id=ch["id"])
        if not _has_perm(g, m):
            return self.send(0x11010007, bytes(8) + struct.pack("<IIB", 0, 0, 4) + bytes(3))
        if ch.get("money", 0) < cost:
            return self.send(0x11010007, bytes(8) + struct.pack("<IIB", 0, 0, 1) + bytes(3))
        ch["money"] -= cost
        self.save()
        g["mark_bg"] = mark_bg
        g["mark_icon"] = mark_icon
        self.server.db.save_guild(g)
        log.info("%s changed guild '%s' emblem -> bg=%d icon=%d (cost=%d DIL)",
                 ch["name"], g["name"], mark_bg, mark_icon, cost)
        # S->C 0x11010007: +0x08 u32 cost_dil, +0x10 u8 result=0
        self.send(0x11010007, bytes(8) + struct.pack("<IIB", cost, 0, 0) + bytes(3))
        self._guild_broadcast(g["id"], 0x11010008, pkt_mark_change(mark_bg, mark_icon))
        self._broadcast_guild_looks(g["id"])

    # ---- notice (C->S 0x11010003 -> S->C 0x11010004 + 0x11010005) ----
    async def on_guild_notice(self, p, f8):
        ch = self.ch
        if not ch:
            return
        g = self.current_guild()
        if not g:
            return self.send(0x11010004, bytes(8) + bytes([1]) + bytes(7))
        m = _find_member(g, char_id=ch["id"])
        if not _has_perm(g, m):
            return self.send(0x11010004, bytes(8) + bytes([2]) + bytes(7))
        notice = _cstr(p, 8, 512)
        g["notice"] = notice
        self.server.db.save_guild(g)
        self.send(0x11010004, bytes(8) + bytes([0]) + bytes(7))
        self._guild_broadcast(g["id"], 0x11010005, bytes(8) + _enc(notice, 512))

    # ---- rank name / permissions (0x11010009, 0x1101000c, 0x1101000f) ----
    async def on_guild_rank_name(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 10:
            return
        g = self.current_guild()
        if not g:
            return self.send(0x1101000a, bytes(8) + struct.pack("<I", 1) + bytes(4))
        if g.get("master") != ch["id"]:
            return self.send(0x1101000a, bytes(8) + struct.pack("<I", 3) + bytes(4))
        rid = p[8]
        rname = _cstr(p, 9, 33)
        if rid >= 10 or not rname:
            return self.send(0x1101000a, bytes(8) + struct.pack("<I", 4) + bytes(4))
        ranks = _norm_ranks(g)
        ranks[rid]["name"] = rname
        self.server.db.save_guild(g)
        self.send(0x1101000a, bytes(8) + struct.pack("<I", 0) + bytes(4))
        self._guild_broadcast(g["id"], 0x1101000b, bytes(8) + bytes([rid]) + _enc(rname, 33))

    async def on_guild_rank_perm(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 16:
            return
        g = self.current_guild()
        if not g:
            return self.send(0x1101000d, bytes(8) + struct.pack("<I", 1) + bytes(4))
        if g.get("master") != ch["id"]:
            return self.send(0x1101000d, bytes(8) + struct.pack("<I", 3) + bytes(4))
        rid = p[8]
        perms = struct.unpack_from("<I", p, 12)[0]
        if rid == 0 or rid >= 10:
            return self.send(0x1101000d, bytes(8) + struct.pack("<I", 4) + bytes(4))
        ranks = _norm_ranks(g)
        ranks[rid]["perms"] = perms
        self.server.db.save_guild(g)
        self.send(0x1101000d, bytes(8) + struct.pack("<I", 0) + bytes(4))
        bcast = bytes(8) + bytes([rid, 0, 0, 0]) + struct.pack("<I", perms) + _enc(ranks[rid]["name"], 33)
        self._guild_broadcast(g["id"], 0x11010011, bcast)

    async def on_guild_rank_both(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 0x30:
            return
        g = self.current_guild()
        if not g:
            return self.send(0x11010010, bytes(8) + struct.pack("<I", 1) + bytes(4))
        if g.get("master") != ch["id"]:
            return self.send(0x11010010, bytes(8) + struct.pack("<I", 3) + bytes(4))
        rid = p[8]
        rname = _cstr(p, 9, 33)
        perms = struct.unpack_from("<I", p, 0x2c)[0]
        if rid >= 10 or not rname:
            return self.send(0x11010010, bytes(8) + struct.pack("<I", 5) + bytes(4))
        ranks = _norm_ranks(g)
        ranks[rid]["name"] = rname
        if rid != 0:
            ranks[rid]["perms"] = perms
        self.server.db.save_guild(g)
        self.send(0x11010010, bytes(8) + struct.pack("<I", 0) + bytes(4))
        bcast = bytes(8) + bytes([rid, 0, 0, 0]) + struct.pack("<I", ranks[rid]["perms"]) + _enc(rname, 33)
        self._guild_broadcast(g["id"], 0x11010011, bcast)

    # ---- invite / answer (0x09020001 -> 0x09020002 / 0x09020003; 0x09020004) ----
    async def on_guild_invite(self, p, f8):
        ch = self.ch
        if not ch:
            return
        tname = _cname(p, 0, 25)
        g = self.current_guild()
        if not g:
            return self.send(0x09020002, bytes([1]) + bytes(15))
        m = _find_member(g, char_id=ch["id"])
        if not _has_perm(g, m):
            return self.send(0x09020002, bytes([2]) + bytes(15))
        target = next((s for s in self.server.players.values()
                       if s.ch and s.in_world and s.ch["name"].lower() == tname.lower()), None)
        if not target or target is self:
            return self.send(0x09020002, bytes([3]) + bytes(15))
        if target.current_guild():
            return self.send(0x09020002, bytes([4]) + bytes(15))
        target._guild_invite = (g["id"], ch["id"], ch["name"])
        self.send(0x09020002, bytes([0]) + bytes(15))
        target.send(0x09020003, _enc(g["name"], 33) + _enc(_sn(self), 25) + bytes(6))

    async def on_guild_invite_answer(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 0x3b:
            return
        gname = _cstr(p, 0, 33)
        inviter_name = _cname(p, 0x21, 25)
        ans = p[0x3a]   # 1 = accept, 0 = reject (FUN_0072fa00)
        pending = getattr(self, "_guild_invite", None)
        self._guild_invite = None
        inviter = next((s for s in self.server.players.values()
                        if s.ch and s.in_world and s.ch["name"].lower() == inviter_name.lower()), None)
        if inviter:
            reply = bytearray(0x3c)
            reply[0:33] = _enc(gname, 33)
            reply[0x21:0x3a] = _enc(_sn(self), 25)
            reply[0x3a] = ans
            inviter.send(0x09020004, bytes(reply))
        if ans != 1 or not pending:
            return
        gid = pending[0]
        g = self.server.db.guild(gid)
        if not g or self.current_guild():
            return
        if not _find_member(g, char_id=ch["id"]):
            g["members"].append({
                "id": ch["id"], "name": ch["name"], "rank": 9, "gm": bool(getattr(self, "gm", False)),
                "cls": ch.get("cls", 0), "level": ch.get("level", 1),
            })
            self.server.db.save_guild(g)
        ch["guild_id"] = gid
        self.save()
        log.info("%s joined guild '%s' (id=%d)", ch["name"], g["name"], gid)
        # Notify existing members, then send full state to joiner + update looks
        join_evt = bytes(8) + _enc(_sn(self), 25) + bytes([0]) + bytes(6)
        self._guild_broadcast(gid, 0x11020000, join_evt, exclude=self)
        self._guild_broadcast(gid, 0x11030005,
                              pkt_member_status(_sn(self), ch["map"], ch["level"], ch["cls"]),
                              exclude=self)
        self.send_guild_state(g)
        self.broadcast_look()

    # ---- leave / kick / member rank / delegate ----
    async def on_guild_leave(self, p, f8):
        ch = self.ch
        if not ch:
            return
        g = self.current_guild()
        if not g:
            return self.send(0x11020006, bytes(8) + struct.pack("<I", 1) + bytes(4))
        if g.get("master") == ch["id"]:
            return self.send(0x11020006, bytes(8) + struct.pack("<I", 2) + bytes(4))
        g["members"] = [m for m in g["members"] if m["id"] != ch["id"]]
        self.server.db.save_guild(g)
        ch["guild_id"] = 0
        self.save()
        log.info("%s left guild '%s'", ch["name"], g["name"])
        self.send(0x11020006, bytes(8) + struct.pack("<I", 0) + bytes(4))
        leave_evt = bytes(8) + _enc(_sn(self), 25) + bytes([1]) + bytes(6)
        self._guild_broadcast(g["id"], 0x11020000, leave_evt, exclude=self)
        self.broadcast_look()

    async def on_guild_kick(self, p, f8):
        ch = self.ch
        if not ch:
            return
        tname = _cname(p, 8, 25)
        g = self.current_guild()
        if not g:
            return self.send(0x11020008, bytes(0x24) + struct.pack("<I", 1))
        me = _find_member(g, char_id=ch["id"])
        if not _has_perm(g, me):
            return self.send(0x11020008, bytes(0x24) + struct.pack("<I", 2))
        tm = _find_member(g, name=tname)
        if not tm:
            return self.send(0x11020008, bytes(0x24) + struct.pack("<I", 3))
        if tm["id"] == g.get("master") or tm["id"] == ch["id"]:
            return self.send(0x11020008, bytes(0x24) + struct.pack("<I", 4))
        g["members"] = [m for m in g["members"] if m["id"] != tm["id"]]
        self.server.db.save_guild(g)
        ts = self.server.players.get(tm["id"])
        if ts and ts.ch:
            ts.ch["guild_id"] = 0
            ts.save()
        else:
            off_ch = self.server.db.char(tm["id"])
            if off_ch:
                off_ch["guild_id"] = 0
                self.server.db.save_char(off_ch)
        log.info("%s kicked %s from guild '%s'", ch["name"], tm["name"], g["name"])
        self.send(0x11020008, bytes(0x24) + struct.pack("<I", 0))
        kick_evt = bytes(8) + _enc(_mn(tm), 25) + bytes([2]) + bytes(6)
        self._guild_broadcast(g["id"], 0x11020000, kick_evt)
        if ts and ts.in_world:
            ts.send(0x09010000, bytes([1]) + bytes(15))
            ts.broadcast_look()

    async def on_guild_member_rank(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 10:
            return
        rid = p[8]
        tname = _cname(p, 9, 25)
        g = self.current_guild()
        if not g:
            return self.send(0x1102000a, bytes(8) + struct.pack("<I", 1) + bytes(4))
        if g.get("master") != ch["id"]:
            return self.send(0x1102000a, bytes(8) + struct.pack("<I", 3) + bytes(4))
        tm = _find_member(g, name=tname)
        if not tm or rid == 0 or rid >= 10 or tm["id"] == g.get("master"):
            return self.send(0x1102000a, bytes(8) + struct.pack("<I", 4) + bytes(4))
        tm["rank"] = rid
        self.server.db.save_guild(g)
        self.send(0x1102000a, bytes(8) + struct.pack("<I", 0) + bytes(4))
        self._guild_broadcast(g["id"], 0x1102000b, bytes(8) + bytes([rid]) + _enc(_mn(tm), 25))
        ts = self.server.players.get(tm["id"])
        if ts and ts.in_world:
            ts.broadcast_look()

    async def on_guild_delegate(self, p, f8):
        ch = self.ch
        if not ch:
            return
        tname = _cname(p, 8, 25)
        g = self.current_guild()
        if not g:
            return self.send(0x1102000d, bytes(8) + struct.pack("<I", 1) + bytes(4))
        if g.get("master") != ch["id"]:
            return self.send(0x1102000d, bytes(8) + struct.pack("<I", 3) + bytes(4))
        tm = _find_member(g, name=tname)
        me = _find_member(g, char_id=ch["id"])
        if not tm or tm["id"] == ch["id"]:
            return self.send(0x1102000d, bytes(8) + struct.pack("<I", 4) + bytes(4))
        g["master"] = tm["id"]
        tm["rank"] = 0
        if me:
            me["rank"] = 1
        self.server.db.save_guild(g)
        log.info("%s delegated master of '%s' to %s", ch["name"], g["name"], tm["name"])
        self.send(0x1102000d, bytes(8) + struct.pack("<I", 0) + bytes(4))
        self._guild_broadcast(g["id"], 0x1102000b, bytes(8) + bytes([0]) + _enc(_mn(tm), 25))
        self._guild_broadcast(g["id"], 0x1102000b, bytes(8) + bytes([1]) + _enc(_sn(self), 25))
        self._broadcast_guild_looks(g["id"])

    # ---- guild chat & whisper (0x11030000, 0x11030007, 0x11030001) ----
    async def on_guild_chat(self, p, f8):
        g = self.current_guild()
        if not g:
            return
        msg = _cstr(p, 0x21, 256)
        if not msg:
            return
        out = bytes(8) + _enc(_sn(self), 25) + _enc(msg, 256)
        self._guild_broadcast(g["id"], 0x11030000, out)

    async def on_guild_notice_chat(self, p, f8):
        g = self.current_guild()
        if not g:
            return
        msg = _cstr(p, 0x21, 256)
        if not msg:
            return
        out = bytes(8) + _enc(_sn(self), 25) + _enc(msg, 256)
        self._guild_broadcast(g["id"], 0x11030007, out)

    async def on_guild_whisper(self, p, f8):
        g = self.current_guild()
        if not g or len(p) < 0x15a:
            return
        tname = _cname(p, 0x08, 25)
        msg = _cstr(p, 0x21, 256)
        if not tname or not msg:
            return
        target = next((s for s in self._guild_online_sessions(g["id"])
                       if s.ch["name"].lower() == tname.lower()), None)
        if target:
            out = bytearray(0x15c)
            out[0x08:0x21] = _enc(_sn(target), 25)
            out[0x21:0x121] = _enc(msg, 256)
            out[0x141:0x15a] = _enc(_sn(self), 25)
            target.send(0x11030001, bytes(out))

    async def on_guild_status_req(self, p, f8):
        g = self.current_guild()
        if not g:
            return
        for s in self._guild_online_sessions(g["id"]):
            self.send(0x11030005, pkt_member_status(_sn(s), s.ch["map"], s.ch["level"], s.ch["cls"]))

    # ---- advancement points donate & guild level up (0x09030000, 0x09030002) ----
    async def on_guild_adv_donate(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 4:
            return
        pts = struct.unpack_from("<I", p, 0)[0]
        g = self.current_guild()
        if not g:
            return self.send(0x09030001, struct.pack("<iII", -31, 0, 0) + bytes(4))
        if pts == 0:
            return self.send(0x09030001, struct.pack("<iII", -32, 0, 0) + bytes(4))
        g["points"] = int(g.get("points", 0)) + pts
        self.server.db.save_guild(g)
        self.send(0x09030001, struct.pack("<iII", 0, 0, pts) + bytes(4))
        self._guild_broadcast(g["id"], 0x11000005, pkt_guild_info(g))
        self._guild_broadcast(g["id"], 0x11000008, bytes(16))

    async def on_guild_level_up(self, p, f8):
        ch = self.ch
        if not ch:
            return
        g = self.current_guild()
        if not g:
            return self.send(0x09030003, struct.pack("<i", -31) + bytes(12))
        if g.get("master") != ch["id"]:
            return self.send(0x09030003, struct.pack("<i", -301) + bytes(12))
        lv = int(g.get("level", 1))
        if lv >= 3:
            return self.send(0x09030003, struct.pack("<i", -302) + bytes(12))
        cfg = guild_cfg()
        need = cfg["LEVELSTEPTWO"] if lv == 1 else cfg["LEVELSTEPTTHREE"]
        if int(g.get("points", 0)) < need:
            return self.send(0x09030003, struct.pack("<i", -303) + bytes(12))
        g["level"] = lv + 1
        self.server.db.save_guild(g)
        log.info("%s leveled guild '%s' to level %d", ch["name"], g["name"], g["level"])
        self.send(0x09030003, struct.pack("<i", 0) + bytes(12))
        self._guild_broadcast(g["id"], 0x11000005, pkt_guild_info(g))
        self._guild_broadcast(g["id"], 0x11000008, bytes(16))
        self._broadcast_guild_looks(g["id"])
