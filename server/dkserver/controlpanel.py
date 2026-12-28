"""Web-based Server Control Panel (zero external dependencies, asyncio HTTP + JSON API).

Runs inside the same asyncio event loop as World (so every live mutation is thread-safe):
  Default URL: http://127.0.0.1:8080  (configurable via config.json control_panel_host/port)

Capabilities:
  - Live server log viewer with ring buffer (1500 entries), category filter (login/combat/
    economy/guild/events/chat/system/errors), level filter, text search, pause & clear.
  - Account management: Ban (with reason; immediately kicks online sessions and blocks login),
    Unban, Promote/Demote GM (live + persistent).
  - Character management (online & offline): Full Character Editor (level, EXP, STR/DEX/CON/SPR,
    stat/skill points, DIL, D-Coins, map/x/y, HP/MP), Give EXP, Give DIL (Gold), Give D-Coins,
    Give Item (with live item search), Heal, Teleport, Kick.
  - Events & Dead Front control: Seasonal switcher, promotional & rate event toggles,
    Dead Front trigger/advance/stop/schedule, global scrolling banner announcements (0x7000002).
  - Server rates control (EXP / Drop / DIL / Monster Damage) & Guild management.
"""
import asyncio
from collections import deque
import datetime
import json
import logging
import time
from urllib.parse import parse_qs, urlparse

from . import items as I
from . import logswitch, namedisplay
from . import pcdata, places
from .gamedata import data

log = logging.getLogger("panel")

CLASS_NAMES = {
    0: "Azure Knight",
    1: "Segita Hunter",
    2: "Incar Magician",
    3: "Vicious Summoner",
    4: "Segnale",
    5: "Bagi Warrior",
    6: "Aloken",
    7: "Dragon Knight",
    9: "Black Wizard",
    10: "Concerra Summoner",
    11: "Segeuriper",
    12: "Half Bagi",
}

def _classify_log(record):
    name = (record.name or "").lower()
    msg = record.getMessage().lower()
    if record.levelno >= logging.WARNING:
        return "errors"
    if "login" in name or "login " in msg or "checkout" in msg or "lock user" in msg:
        return "login"
    if "chat " in msg or "announce" in msg:
        return "chat"
    if any(k in name for k in ("event", "deadfront", "dungeon")) or any(k in msg for k in ("deadfront", "event ", "shadow akris", "dungeon")):
        return "events"
    if "guild" in name or "guild" in msg:
        return "guild"
    if any(k in name for k in ("dshop", "cash", "market", "upgrade", "socket", "inven")) or any(
        k in msg for k in ("shop ", "d-coin", "dcoin", "exchange ", "market", "fortify", "socket")
    ):
        return "economy"
    if any(k in name for k in ("skill", "combat", "servant")) or any(k in msg for k in ("killed", "died", "variant ", "pvp", "reached level")):
        return "combat"
    return "system"


class LogBuffer(logging.Handler):
    """Thread-safe ring buffer attached to the root logger for real-time Control Panel log viewing."""

    def __init__(self, maxlen=1500):
        super().__init__()
        self._buf = deque(maxlen=maxlen)
        self._seq = 0

    def emit(self, record):
        try:
            self._seq += 1
            ts = datetime.datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
            self._buf.append({
                "id": self._seq,
                "ts": ts,
                "level": record.levelname,
                "logger": record.name,
                "category": _classify_log(record),
                "message": record.getMessage(),
            })
        except Exception:
            pass

    def query(self, category="all", level="all", search="", since_id=0, limit=400):
        cat = (category or "all").lower()
        lvl = (level or "all").upper()
        q = (search or "").strip().lower()
        out = []
        for entry in list(self._buf):
            if entry["id"] <= since_id:
                continue
            if cat != "all" and entry["category"] != cat:
                continue
            if lvl != "ALL" and entry["level"] != lvl:
                continue
            if q and q not in entry["message"].lower() and q not in entry["logger"].lower():
                continue
            out.append(entry)
        if len(out) > limit:
            out = out[-limit:]
        return out, self._seq

    def clear(self):
        self._buf.clear()


_LOG_BUFFER = None


def install_log_buffer():
    global _LOG_BUFFER
    if _LOG_BUFFER is None:
        _LOG_BUFFER = LogBuffer()
        root = logging.getLogger()
        if _LOG_BUFFER not in root.handlers:
            root.addHandler(_LOG_BUFFER)
    return _LOG_BUFFER


class ControlPanelAPI:
    """Core logic behind the REST endpoints — cleanly testable directly or over HTTP."""

    def __init__(self, world, log_buffer=None):
        self.world = world
        self.started_at = time.time()
        self.logs = log_buffer or install_log_buffer()

    def _kick_account(self, account_id, reason="Disconnected by administrator."):
        kicked = 0
        for p in list(self.world.players.values()):
            if getattr(p, "account_id", None) == account_id or (p.ch and p.ch.get("account_id") == account_id):
                kicked += self._kick_session(p, reason)
        return kicked

    def _kick_session(self, sess, reason="Disconnected by administrator."):
        try:
            if sess.ch:
                sess.sys_msg(reason)
                sess.save()
        except Exception:
            pass
        try:
            if getattr(sess, "w", None) is not None:
                sess.hang_up() if hasattr(sess, "hang_up") else sess.w.close()
        except Exception:
            pass
        if sess.ch and self.world.players.get(sess.ch["id"]) is sess:
            del self.world.players[sess.ch["id"]]
        return 1

    def get_status(self):
        online = [p for p in self.world.players.values() if p.ch and p.in_world]
        ev = getattr(self.world, "events", None)
        df = getattr(self.world, "deadfront", None)
        dg = getattr(self.world, "dungeons", None)
        return {
            "server_name": self.world.cfg.get("server_name", "2Moons Local"),
            "uptime_s": int(time.time() - self.started_at),
            "online_count": len(online),
            "account_count": len(self.world.db.accounts()),
            "character_count": len(self.world.db.all_chars()),
            "guild_count": len(self.world.db.guilds()),
            "loaded_maps": sorted(self.world.maps.keys()),
            "rates": {
                "exp": self.world.exp_rate,
                "drop": self.world.drop_rate,
                "dil": self.world.dil_rate,
                "dmg": self.world.dmg_rate,
                "points": getattr(self.world, "points_rate", 1.0),
                "effective_exp": round(self.world.effective_exp_rate(), 3),
                "effective_drop": round(self.world.effective_drop_rate(), 3),
                "effective_dil": round(self.world.effective_dil_rate(), 3),
            },
            "names": namedisplay.settings(self.world),
            "log": logswitch.settings(self.world.cfg),
            "season": ev.current_season() if ev else None,
            "active_events": sorted(ev.active) if ev else [],
            "deadfront": df.status() if df else None,
            "dungeons": dg.status() if dg else None,
        }

    def get_accounts(self):
        online_aids = {
            getattr(p, "account_id", None) or (p.ch.get("account_id") if p.ch else None)
            for p in self.world.players.values() if p.ch
        }
        accs = self.world.db.accounts()
        for a in accs:
            a["online"] = a["id"] in online_aids
        return {"accounts": accs}

    def get_characters(self):
        online = {p.ch["id"]: p for p in self.world.players.values() if p.ch}
        guilds = {g["id"]: g["name"] for g in self.world.db.guilds()}
        chars = self.world.db.all_chars()
        out = []
        for c in chars:
            sess = online.get(c["id"])
            live = sess.ch if sess else c
            pcdata.ensure_char(live)
            gid = live.get("guild_id")
            out.append({
                "id": c["id"],
                "account_id": c["account_id"],
                "account_name": c["account_name"],
                "name": c["name"],
                "online": sess is not None,
                "gm": c["gm"],
                "banned": c["banned"],
                "cls": live.get("cls", 0),
                "class_name": CLASS_NAMES.get(live.get("cls", 0), str(live.get("cls", 0))),
                "level": live.get("level", 1),
                "exp": live.get("exp", 0),
                "money": live.get("money", 0),
                "dcoin": live.get("dcoin", 0),
                "map": live.get("map", 0),
                "x": int(sess.pos[0]) if sess else int(live.get("x", 0)),
                "y": int(sess.pos[1]) if sess else int(live.get("y", 0)),
                "hp": live.get("hp", 0),
                "mp": live.get("mp", 0),
                "str": live.get("str", 0),
                "dex": live.get("dex", 0),
                "con": live.get("con", 0),
                "spr": live.get("spr", 0),
                "statpoint": live.get("statpoint", 0),
                "skillpoint": live.get("skillpoint", 0),
                "guild_name": guilds.get(gid, ""),
            })
        out.sort(key=lambda r: (not r["online"], r["id"]))
        return {"characters": out}

    def set_ban(self, account_id, banned, reason=""):
        self.world.db.set_ban(account_id, banned, reason)
        kicked = self._kick_account(account_id, "Account banned: %s" % (reason or "No reason given")) if banned else 0
        log.warning("panel: account %d %s (reason=%r, kicked=%d)",
                    account_id, "BANNED" if banned else "UNBANNED", reason, kicked)
        return {"ok": True, "account_id": account_id, "banned": bool(banned), "kicked": kicked}

    def set_gm(self, account_id, is_gm):
        r = self.set_role(account_id, "gm" if is_gm else "")
        r["gm"] = bool(is_gm)                    # legacy endpoint answers with a bool
        return r

    def set_role(self, account_id, role):
        """Staff role (dkserver/roles.py): '', 'vgm', 'opr', 'gm' or 'dev'.  Online characters get the new name tag
        the next time they enter the world (the client keeps the name it logged in with)."""
        from . import roles
        role = roles.norm(role)
        self.world.db.set_role(account_id, role)
        for p in self.world.players.values():
            if getattr(p, "account_id", None) == account_id or (p.ch and p.ch.get("account_id") == account_id):
                p.gm = role
                p.sys_msg("Your account role is now %s (re-enter the world to update your name tag)." % roles.title(role))
        log.info("panel: account %d role -> %r", account_id, role)
        return {"ok": True, "account_id": account_id, "gm": role, "role": role}

    def edit_character(self, char_id, body):
        sess = self.world.players.get(char_id)
        ch = sess.ch if sess else self.world.db.char(char_id)
        if not ch:
            return {"ok": False, "error": "Character not found"}
        old_map, old_x, old_y = ch.get("map", 0), ch.get("x", 0), ch.get("y", 0)
        old_level = ch.get("level", 1)
        int_fields = ("level", "exp", "money", "dcoin", "str", "dex", "con", "spr",
                      "statpoint", "skillpoint", "hp", "mp", "map", "x", "y")
        for f in int_fields:
            if f in body and body[f] is not None and str(body[f]).strip() != "":
                val = int(body[f])
                if f == "level":
                    val = max(1, min(255, val))
                elif f == "money":
                    val = max(0, min(pcdata.MAX_MONEY, val))      # the client's cap (1e9)
                elif f in ("exp", "dcoin", "statpoint", "skillpoint"):
                    val = max(0, val)
                elif f in ("str", "dex", "con", "spr", "hp", "mp"):
                    val = max(1, val)
                ch[f] = val
        if sess:
            ch["hp"] = min(ch["hp"], sess.max_hp())
            ch["mp"] = min(ch["mp"], sess.max_mp())
            sess.send_points()
            sess.sync_money()
            if hasattr(sess, "send_dcoin"):
                sess.send_dcoin()
            if (ch["map"], ch["x"], ch["y"]) != (old_map, old_x, old_y):
                sess.warp(ch["map"], ch["x"], ch["y"])
            sess.sys_msg("Your character was updated by an administrator.")
            if ch["level"] != old_level:            # the client can't change its level in game: reload it
                sess.set_level(ch["level"])
        self.world.db.save_char(ch)
        log.info("panel: edited character %s (id=%d, online=%s)", ch["name"], char_id, sess is not None)
        return {"ok": True, "id": char_id, "name": ch["name"], "online": sess is not None}

    def character_items(self, char_id):
        """Item viewer: equipment, bag, stash and pet's bag of one character, online or not (charitems.view)."""
        from . import charitems
        sess = self.world.players.get(char_id)
        ch = sess.ch if sess else self.world.db.char(char_id)
        if not ch:
            return {"ok": False, "error": "Character not found"}
        return dict(charitems.view(ch), ok=True, id=char_id, online=sess is not None)

    def character_action(self, char_id, body):
        action = str(body.get("action", "")).lower().strip()
        sess = self.world.players.get(char_id)
        ch = sess.ch if sess else self.world.db.char(char_id)
        if not ch:
            return {"ok": False, "error": "Character not found"}
        if action == "give_exp":
            amt = max(0, int(body.get("amount", 0)))
            if sess:
                sess.gain_exp(amt)
            else:
                ch["exp"] = ch.get("exp", 0) + amt
                ex = data().exp_next
                while ch["exp"] >= ex.get(ch["level"], 1 << 62):
                    ch["exp"] -= ex[ch["level"]]
                    ch["level"] += 1
                pcdata.ensure_char(ch)
            self.world.db.save_char(ch)
            log.info("panel: gave %d EXP to %s (lv=%d)", amt, ch["name"], ch["level"])
            return {"ok": True, "message": "Gave %d EXP to %s (Lv.%d)" % (amt, ch["name"], ch["level"])}
        if action == "give_money":
            amt = int(body.get("amount", 0))
            if sess:
                sess.add_money(amt)
            else:
                from .pcdata import MAX_MONEY
                ch["money"] = max(0, min(MAX_MONEY, ch.get("money", 0) + amt))
            self.world.db.save_char(ch)
            log.info("panel: gave %+d DIL to %s (total=%d)", amt, ch["name"], ch["money"])
            return {"ok": True, "message": "DIL %+d for %s (now %d)" % (amt, ch["name"], ch["money"])}
        if action == "give_dcoin":
            amt = int(body.get("amount", 0))
            ch["dcoin"] = max(0, ch.get("dcoin", 0) + amt)
            self.world.db.save_char(ch)
            if sess and hasattr(sess, "send_dcoin"):
                sess.send_dcoin()
                sess.sys_msg("You received %+d D-Coins (total: %d)." % (amt, ch["dcoin"]))
            log.info("panel: gave %+d D-Coins to %s (total=%d)", amt, ch["name"], ch["dcoin"])
            return {"ok": True, "message": "D-Coins %+d for %s (now %d)" % (amt, ch["name"], ch["dcoin"])}
        if action == "give_item":
            q = str(body.get("item", "")).strip()
            count = int(body.get("count", 1) or 1)
            idx = int(q) if q.isdigit() and I.table().get(int(q)) else I.table().find(q)
            if idx is None or not I.table().get(idx):
                return {"ok": False, "error": "Item not found: %r" % q}
            t = I.table().get(idx)
            it = I.new_item(idx, count if t["stack"] else None)
            if sess:
                ok = sess.give_item(it)
            else:
                ok = I.Bag(ch).add(it) is not None
                if ok:
                    self.world.db.save_char(ch)
            if not ok:
                return {"ok": False, "error": "%s: %s" % (ch["name"], I.no_room(ch, it))}
            log.info("panel: gave %s x%d to %s", t["name"], count, ch["name"])
            return {"ok": True, "message": "Gave %s to %s" % (t["name"], ch["name"])}
        if action == "heal":
            if not sess:
                return {"ok": False, "error": "Character is offline"}
            sess.dead = False
            ch["hp"], ch["mp"] = sess.max_hp(), sess.max_mp()
            sess.send_points()
            sess.sys_msg("You have been healed by an administrator.")
            return {"ok": True, "message": "Healed %s" % ch["name"]}
        if action == "teleport":
            if any(str(body.get(k, "")).strip() == "" for k in ("map", "x", "y")):
                return {"ok": False, "error": "Choose a location first"}
            mp, x, y = int(body["map"]), int(body["x"]), int(body["y"])
            if mp not in data().maps:
                return {"ok": False, "error": "There is no map %d" % mp}
            if sess:
                sess.warp(mp, x, y)
            else:
                ch["map"], ch["x"], ch["y"] = mp, x, y
                self.world.db.save_char(ch)
            log.info("panel: teleported %s to map %d (%d,%d)", ch["name"], mp, x, y)
            return {"ok": True, "message": "Teleported %s to map %d (%d,%d)" % (ch["name"], mp, x, y)}
        if action == "kick":
            if not sess:
                return {"ok": False, "error": "Character is offline"}
            self._kick_session(sess, body.get("reason") or "Kicked by administrator.")
            log.warning("panel: kicked %s", ch["name"])
            return {"ok": True, "message": "Kicked %s" % ch["name"]}
        return {"ok": False, "error": "Unknown action: %r" % action}

    def set_rates(self, body):
        if "exp" in body:
            self.world.exp_rate = max(0.1, float(body["exp"]))
        if "drop" in body:
            self.world.drop_rate = max(0.1, float(body["drop"]))
        if "dil" in body:
            self.world.dil_rate = max(0.1, float(body["dil"]))
        if "dmg" in body:
            self.world.dmg_rate = max(0.05, float(body["dmg"]))
        if "points" in body:
            self.world.points_rate = max(0.0, float(body["points"]))
        log.info("panel: rates updated exp=%g drop=%g dil=%g dmg=%g points=%g",
                 self.world.exp_rate, self.world.drop_rate, self.world.dil_rate, self.world.dmg_rate, getattr(self.world, "points_rate", 1.0))
        return {"ok": True, "rates": self.get_status()["rates"]}

    def set_names(self, body):
        try: return {"ok": True, "names": namedisplay.change(self.world, dict(body))}
        except ValueError as e: return {"ok": False, "error": str(e)}

    def set_log(self, body):
        try: return {"ok": True, "log": logswitch.change(self.world, dict(body))}
        except ValueError as e: return {"ok": False, "error": str(e)}

    def announce(self, text):
        text = str(text or "").strip()
        if not text:
            return {"ok": False, "error": "Empty announcement"}
        self.world.announce_banner(text)
        log.info("panel: global banner: %s", text)
        return {"ok": True, "message": "Announcement broadcast to all online players."}

    def get_gear(self):
        """Gear Drops tab: the settings of gearrolls.py and the names of the monsters with their own chances."""
        from . import gearrolls
        from .gamedata import data
        cfg = gearrolls.config()
        return {"ok": True, "config": cfg, "path": gearrolls.PATH,
                "names": {m: (data().monsters.get(int(m)) or {}).get("name", "?") for m in cfg["monsters"]}}

    def search_monsters(self, q, limit=25):
        from .gamedata import data
        q = (q or "").strip().lower()
        mons = data().monsters
        hits = [mons[int(q)]] if q.isdigit() and int(q) in mons else []
        hits += [m for m in mons.values() if q in m["name"].lower() and m not in hits]
        return [{"id": m["idx"], "name": m["name"], "level": m["level"]} for m in hits[:limit]]

    def search_items(self, q, limit=25):
        q = (q or "").strip().lower()
        tbl = I.table().items
        hits = []
        if q.isdigit() and int(q) in tbl:
            t = tbl[int(q)]
            hits.append({"id": int(q), "name": t["name"], "reqlv": t["reqlv"], "stack": t["stack"]})
        for idx, t in tbl.items():
            if len(hits) >= limit:
                break
            if not q or q in t["name"].lower():
                if not any(h["id"] == idx for h in hits):
                    hits.append({"id": idx, "name": t["name"], "reqlv": t["reqlv"], "stack": t["stack"]})
        return {"items": hits}

    def get_guilds(self):
        return {"guilds": self.world.db.guilds()}

    def disband_guild(self, guild_id):
        g = self.world.db.guild(guild_id)
        if not g:
            return {"ok": False, "error": "Guild not found"}
        for m in g.get("members", []):
            # guild member records are {"id", "name", "rank", ...} (see guild.new_guild_record)
            cid = m.get("id", m.get("cid"))
            if cid is None:
                continue
            p = self.world.players.get(cid)
            if p and p.ch:
                p.ch["guild_id"] = 0
                p.save()
                p.send(0x09010001, bytes(16))      # SN_GUILD_DISBANDED: client drops the guild UI
                p.broadcast_look()
                p.sys_msg("Guild [%s] has been disbanded by an administrator." % g["name"])
            else:
                c = self.world.db.char(cid)
                if c and c.get("guild_id") == guild_id:
                    c["guild_id"] = 0
                    self.world.db.save_char(c)
        self.world.db.delete_guild(guild_id)
        log.warning("panel: disbanded guild %s (id=%d)", g["name"], guild_id)
        return {"ok": True, "message": "Disbanded guild %s" % g["name"]}

    # ---------- HTTP request dispatch ----------
    def handle_request(self, method, raw_path, body_bytes):
        parsed = urlparse(raw_path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        body = {}
        if body_bytes:
            try:
                body = json.loads(body_bytes.decode("utf-8", "replace"))
            except Exception:
                return 400, "application/json", json.dumps({"ok": False, "error": "Invalid JSON"}).encode()

        if method == "GET" and path in ("/", "/index.html"):
            from .controlpanel_ui import PANEL_HTML
            return 200, "text/html; charset=utf-8", PANEL_HTML.encode("utf-8")

        if method == "GET" and path == "/api/status":
            return 200, "application/json", json.dumps(self.get_status()).encode()

        if method == "GET" and path == "/api/places":                        # asked for once, when the page opens
            return 200, "application/json", json.dumps({"places": [{k: p[k] for k in ("label", "map", "x", "y")} for p in places.places()]}).encode()

        if method == "GET" and path == "/api/logs":
            cat = qs.get("category", ["all"])[0]
            lvl = qs.get("level", ["all"])[0]
            search = qs.get("search", [""])[0]
            since = int(qs.get("since", ["0"])[0] or 0)
            limit = min(1000, max(10, int(qs.get("limit", ["400"])[0] or 400)))
            rows, latest = self.logs.query(cat, lvl, search, since, limit)
            return 200, "application/json", json.dumps({"logs": rows, "latest_id": latest}).encode()

        if method == "POST" and path == "/api/logs/clear":
            self.logs.clear()
            return 200, "application/json", json.dumps({"ok": True}).encode()

        if method == "GET" and path == "/api/accounts":
            return 200, "application/json", json.dumps(self.get_accounts()).encode()

        if method == "GET" and path == "/api/characters":
            return 200, "application/json", json.dumps(self.get_characters()).encode()

        if method == "GET" and path == "/api/monsters/search":
            return 200, "application/json", json.dumps(self.search_monsters(qs.get("q", [""])[0])).encode()

        if method == "GET" and path == "/api/items/search":
            q = qs.get("q", [""])[0]
            return 200, "application/json", json.dumps(self.search_items(q)).encode()

        if method == "GET" and path == "/api/events":
            ev = self.world.events
            return 200, "application/json", json.dumps({
                "season": ev.current_season(),
                "events": ev.status_list(),
                "folder": ev.custom.folder,
                "broken": {n: e for n, e in ev.custom.errors.items() if not any(d["file"] == n for d in ev.custom.events.values())},
            }).encode()

        if method == "POST" and path == "/api/events/settings":
            ok, msg = self.world.events.custom.configure(str(body.get("key", "")), body.get("values"))
            return 200 if ok else 400, "application/json", json.dumps({"ok": ok, "message": msg, "error": msg}).encode()

        if method == "POST" and path == "/api/events/action":
            ok, msg = self.world.events.custom.act(str(body.get("key", "")), str(body.get("action", "")))
            return 200 if ok else 400, "application/json", json.dumps({"ok": ok, "message": msg, "error": msg}).encode()

        if method == "POST" and path == "/api/events/toggle":
            key = str(body.get("key", ""))
            enable = bool(body.get("active", True))
            ok, msg = self.world.events.enable(key) if enable else self.world.events.disable(key)
            return 200, "application/json", json.dumps({"ok": ok, "message": msg}).encode()

        if method == "POST" and path == "/api/events/season":
            ok, msg = self.world.events.set_season(body.get("season", "none"))
            return 200, "application/json", json.dumps({"ok": ok, "message": msg}).encode()

        if method == "GET" and path == "/api/deadfront":
            return 200, "application/json", json.dumps(self.world.deadfront.status()).encode()

        if method == "POST" and path == "/api/deadfront/action":
            act = str(body.get("action", "")).lower()
            df = self.world.deadfront
            if act == "start":
                from . import deadfront as DF
                pm = {"announce": DF.PHASE_ANNOUNCE, "register": DF.PHASE_REGISTER, "enter": DF.PHASE_ENTER}
                ok, msg = df.start(phase=pm.get(str(body.get("phase", "announce")).lower(), DF.PHASE_ANNOUNCE))
            elif act == "advance":
                ok, msg = df.advance()
            elif act == "stop":
                ok, msg = df.stop(cancelled=bool(body.get("cancelled", True)))
            elif act == "schedule":
                mins = df.set_schedule(int(body.get("minutes", 0)))
                ok, msg = True, ("Scheduled every %d min" % mins) if mins else "Auto-schedule disabled"
            else:
                ok, msg = False, "Unknown Dead Front action"
            return 200, "application/json", json.dumps({"ok": ok, "message": msg, "status": df.status()}).encode()

        if method == "GET" and path == "/api/gear":
            return 200, "application/json", json.dumps(self.get_gear()).encode()

        if method == "POST" and path == "/api/gear":
            from . import gearrolls
            try:
                gearrolls.save(gearrolls.DEFAULTS if body.get("reset") else body.get("config", {}))
            except ValueError as e:
                return 400, "application/json", json.dumps({"ok": False, "error": str(e)}).encode()
            log.info("panel: gear_drops.json %s", "reset" if body.get("reset") else "saved")
            return 200, "application/json", json.dumps(self.get_gear()).encode()

        if method == "GET" and path == "/api/formula":
            from . import formula
            return 200, "application/json", json.dumps({"ok": True, "entries": formula.entries()}).encode()

        if method == "POST" and path in ("/api/formula", "/api/formula/reset"):
            from . import formula
            try:
                done = formula.reset_defaults() if path.endswith("reset") else formula.save(body.get("changes", {}))
            except (KeyError, ValueError) as e:
                return 400, "application/json", json.dumps({"ok": False, "error": str(e)}).encode()
            log.info("panel: formula.ini %s: %s", "reset" if path.endswith("reset") else "saved", ", ".join(done) or "no changes")
            return 200, "application/json", json.dumps({"ok": True, "changed": done, "entries": formula.entries()}).encode()

        if method == "POST" and path == "/api/rates":
            return 200, "application/json", json.dumps(self.set_rates(body)).encode()

        if method == "POST" and path == "/api/names":
            return 200, "application/json", json.dumps(self.set_names(body)).encode()
        if method == "POST" and path == "/api/log":
            return 200, "application/json", json.dumps(self.set_log(body)).encode()
        if method == "POST" and path == "/api/announce":
            return 200, "application/json", json.dumps(self.announce(body.get("text", ""))).encode()

        if method == "GET" and path == "/api/guilds":
            return 200, "application/json", json.dumps(self.get_guilds()).encode()

        parts = [p for p in path.split("/") if p]
        if method == "POST" and len(parts) == 4 and parts[0] == "api" and parts[1] == "account" and parts[2].isdigit():
            aid = int(parts[2])
            if parts[3] == "ban":
                return 200, "application/json", json.dumps(self.set_ban(aid, bool(body.get("banned", True)), body.get("reason", ""))).encode()
            if parts[3] == "gm":
                return 200, "application/json", json.dumps(self.set_gm(aid, bool(body.get("gm", True)))).encode()
            if parts[3] == "role":
                return 200, "application/json", json.dumps(self.set_role(aid, body.get("role", ""))).encode()

        if method == "POST" and len(parts) == 3 and parts[0] == "api" and parts[1] == "character" and parts[2].isdigit():
            return 200, "application/json", json.dumps(self.edit_character(int(parts[2]), body)).encode()

        if method == "GET" and len(parts) == 4 and parts[0] == "api" and parts[1] == "character" and parts[2].isdigit() and parts[3] == "items":
            return 200, "application/json", json.dumps(self.character_items(int(parts[2]))).encode()

        if method == "POST" and len(parts) == 4 and parts[0] == "api" and parts[1] == "character" and parts[2].isdigit() and parts[3] == "action":
            return 200, "application/json", json.dumps(self.character_action(int(parts[2]), body)).encode()

        if method == "POST" and len(parts) == 4 and parts[0] == "api" and parts[1] == "guild" and parts[2].isdigit() and parts[3] == "disband":
            return 200, "application/json", json.dumps(self.disband_guild(int(parts[2]))).encode()

        # Dungeon controls
        if method == "GET" and path == "/api/dungeons":
            dg = getattr(self.world, "dungeons", None)
            return 200, "application/json", json.dumps(dg.status() if dg else {"active_runs": [], "catalog": []}).encode()

        if method == "POST" and path == "/api/dungeons/reset":
            dg = getattr(self.world, "dungeons", None)
            if not dg:
                return 404, "application/json", json.dumps({"ok": False, "error": "Dungeons not enabled"}).encode()
            mid = int(body.get("map_id", 0))
            return 200, "application/json", json.dumps({"ok": dg.reset_dungeon(mid), "dungeons": dg.status()}).encode()

        return 404, "application/json", json.dumps({"ok": False, "error": "Not found: %s" % path}).encode()


async def _handle_http(api, reader, writer):
    try:
        req_line = await asyncio.wait_for(reader.readline(), timeout=10.0)
        if not req_line:
            return
        parts = req_line.decode("latin-1", "replace").strip().split(" ")
        if len(parts) < 2:
            return
        method, raw_path = parts[0].upper(), parts[1]
        content_len = 0
        while True:
            hdr = await asyncio.wait_for(reader.readline(), timeout=10.0)
            if not hdr or hdr in (b"\r\n", b"\n"):
                break
            k, _, v = hdr.decode("latin-1", "replace").partition(":")
            if k.strip().lower() == "content-length":
                try:
                    content_len = min(1_000_000, max(0, int(v.strip())))
                except ValueError:
                    content_len = 0
        body = await asyncio.wait_for(reader.readexactly(content_len), timeout=10.0) if content_len else b""
        status, ctype, payload = api.handle_request(method, raw_path, body)
        reason = {200: "OK", 400: "Bad Request", 404: "Not Found", 500: "Internal Server Error"}.get(status, "OK")
        header = (
            f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: {ctype}\r\n"
            f"Content-Length: {len(payload)}\r\n"
            f"Cache-Control: no-store\r\n"
            f"Connection: close\r\n\r\n"
        ).encode("latin-1")
        writer.write(header + payload)
        await writer.drain()
    except Exception as exc:
        log.exception("control panel http error")
        try:
            err_body = json.dumps({"ok": False, "error": str(exc)}).encode("utf-8")
            hdr = (
                f"HTTP/1.1 500 Internal Server Error\r\n"
                f"Content-Type: application/json\r\n"
                f"Content-Length: {len(err_body)}\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("latin-1")
            writer.write(hdr + err_body)
            await writer.drain()
        except Exception:
            pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def serve(world, host="127.0.0.1", port=8080, log_buffer=None):
    api = ControlPanelAPI(world, log_buffer=log_buffer)
    srv = await asyncio.start_server(lambda r, w: _handle_http(api, r, w), host, port)
    actual_port = srv.sockets[0].getsockname()[1] if srv.sockets else port
    log.info("Server Control Panel running at http://%s:%d", host, actual_port)
    return srv, api
