"""Mailboxes: letters with an item and DIL between characters, online or not (NPC job 15 opens the box).

The client's own part (it reads; the window that writes comes from bin/a11ui.dll):
  C->S 0x0c000000 list   -> S->C 0x0c000001 {i32 result, u16 letters, u16 unread, u16 letters in all (10 and more: "full"), u8 append}
                            then one 0x2070002 per letter (record() below, the client's LoadMailList 0x494d40), then 0x0c000002
  C->S 0x0c000003 count  -> S->C 0x0c000004 {i32 result, u16 letters, u16 unread}; unread letters bring up the notice at the edge
  C->S 05 read, 07 take the item, 09 take the DIL, 0b delete {char number[19]}  -> S->C 06, 08, 0a, 0c {char number[19], u8, i32 result}
     07: the client puts the item into the first free place of its bag itself; 09: it adds the DIL itself
Ours:
  C->S 0x51f0010 {char to[25], char title[51], u8 page, u8 x, u8 y (0xff: no item), u8, u32 dil, u16 n, char text[n]}  send
  S->C 0x51f0011 {u8 sent, char why[..]}
  S->C 0x51f0012 {u32 postage, u32 percent of the DIL, u8 n, n x {char name[25]}}   friends to choose from, before each list

A letter and what it takes from (or gives to) a character are written in one transaction, so nothing is lost or doubled when the
server stops in between."""
import json, logging, struct, time

from . import items as I, pcdata

log = logging.getLogger("mail")

NAME, TITLE, TEXT = 24, 50, 500                                                 # what the client's record holds
SHOWN = 10                                                                      # letters its box takes
MAX_LETTERS = 50                                                                # of one character; more are refused (not what comes back)
DAY = 86400
KEEP = 30 * DAY                                                                 # then an attachment goes back, a letter without one is thrown away
BOT_KEEP = 3600                                                                 # a player bot (accounts bot_NNNN) does not empty its box
SWEEP = 60
FEE, TAX = 1000, 1                                                              # DIL per letter, percent of the DIL inside (config mail_fee, mail_tax)
OK, NOT_FOUND, HAS_ITEM, HAS_DIL, NOTHING_IN, NO_ROOM = 0, -3, -101, -102, -101, -102
SCHEMA = """create table if not exists mail(id integer primary key autoincrement, to_id integer not null, from_id integer not null default 0,
    sender text not null, title text not null, body text not null, item_json text, money integer not null default 0, seen integer not null default 0,
    returned integer not null default 0, sent real not null, until real not null);
    create index if not exists mail_to on mail(to_id);"""
COLS = "id, to_id, from_id, sender, title, body, item_json, money, seen, returned, sent, until"


# ---------- storage (DB.lock is held for each whole step) ----------
def _row(r):
    m = dict(zip(COLS.split(", "), r)); m["item"] = json.loads(m.pop("item_json")) if m["item_json"] else None; return m


def letters(db, cid):
    return [_row(r) for r in db.c.execute("select %s from mail where to_id=? order by id desc" % COLS, (cid,))]


def get(db, mid, cid):
    r = db.c.execute("select %s from mail where id=? and to_id=?" % COLS, (mid, cid)).fetchone(); return _row(r) if r else None


def counts(db, cid):
    n, seen = db.c.execute("select count(*), coalesce(sum(seen),0) from mail where to_id=?", (cid,)).fetchone(); return n, n - seen


def _save_char(db, ch):
    db.c.execute("update characters set data=? where id=?", (json.dumps({k: v for k, v in ch.items() if k not in ("id", "slot", "name", "account_id")}), ch["id"]))


def post(db, to_id, sender, title, body, item=None, money=0, from_id=0, keep=KEEP, payer=None, returned=0):
    """Put a letter into a box.  payer: the character dict whose changed bag and DIL are saved with it."""
    now = time.time()
    with db.lock, db.c:
        cur = db.c.execute("insert into mail(to_id, from_id, sender, title, body, item_json, money, returned, sent, until) values(?,?,?,?,?,?,?,?,?,?)",
                           (to_id, from_id, clean(sender, NAME) or "?", clean(title, TITLE), clean(body, TEXT, True), json.dumps(item) if item else None, int(money), returned, now, now + keep))
        if payer: _save_char(db, payer)
    return cur.lastrowid


def _change(db, sql, args, ch=None):
    with db.lock, db.c:
        n = db.c.execute(sql, args).rowcount
        if n and ch: _save_char(db, ch)
    return n > 0


def sweep(db, now=None):
    """What nobody took: attachments go back to the sender once, letters without any are thrown away.  -> characters whose box changed"""
    now, out = now or time.time(), set()
    for r in db.c.execute("select %s from mail where until<? limit 200" % COLS, (now,)).fetchall():
        m = _row(r)
        if not m["item"] and not m["money"]:
            _change(db, "delete from mail where id=?", (m["id"],)); out.add(m["to_id"]); continue
        back = db.c.execute("select 1 from characters where id=? and deleted=0", (m["from_id"],)).fetchone() if m["from_id"] and not m["returned"] else None
        if back:
            to = db.c.execute("select name from characters where id=?", (m["to_id"],)).fetchone(); out |= {m["to_id"], m["from_id"]}
            _change(db, "update mail set to_id=?, from_id=0, sender=?, title=?, seen=0, returned=1, sent=?, until=? where id=?",
                    (m["from_id"], clean((to or ["?"])[0].split("#")[0], NAME), clean("Returned: " + m["title"], TITLE), now, now + KEEP, m["id"]))
        else:
            _change(db, "update mail set until=? where id=?", (now + KEEP, m["id"]))    # never throw goods away
    return out


# ---------- the client's format ----------
def clean(s, n, lines=False):
    """what the client can show: one byte a character, no control characters, no tags, n at most"""
    s = "".join(c for c in str(s or "").replace("\r\n", "\n").replace("<", "(").replace(">", ")") if c >= " " or lines and c == "\n")
    return s.encode("cp1252", "replace")[:n].decode("cp1252", "replace").strip()


def number(mid): return b"%018d" % mid


def record(m, now=None):
    def text(s, n, lines=False):
        b = clean(s, n, lines).encode("cp1252", "replace") or b" "; return struct.pack(">H", len(b)) + b
    left = max(1, int(m["until"] - (now or time.time())) // 60)                 # minutes
    b = number(m["id"]) + bytes([0 if m["from_id"] else 1, m["seen"]]) + text(m["sender"], NAME) + text(m["title"], TITLE) + text(m["body"], TEXT, True) + struct.pack(">I", left)
    if m["item"]:
        s = I.stream(dict(m["item"])); b += bytes([len(s)]) + s + bytes(16) + bytes(12)         # (its serial number and time limit)
    else:
        b += b"\0"
    b += struct.pack(">I", m["money"])
    return struct.pack(">H", 2 + len(b)) + b


def fee(cfg, money):
    return int(cfg.get("mail_fee", FEE)) + int(money) * int(cfg.get("mail_tax", TAX)) // 100


def announce(world, cid):
    s = world.players.get(cid)
    if s and s.ch and s.in_world: s.mail_notice()


def tick(world, now):
    if now < getattr(world, "_mail_next", 0): return
    world._mail_next = now + SWEEP
    for cid in sweep(world.db): announce(world, cid)


# ---------- a player's side ----------
class MailMixin:
    _mail_sent = 0.0

    def _mail_id(self, p):
        b = bytes(p[:18]); return int(b) if len(b) == 18 and b.isdigit() else 0

    def _mail_reply(self, msg, p, res):
        self.send(msg, bytes(p[:18]).ljust(20, b"\0") + struct.pack("<i", res) + bytes(8))

    def mail_notice(self, say=True):
        """the letters waiting; the client shows a notice when some are unread"""
        n, unread = counts(self.server.db, self.ch["id"])
        self.send(0x0c000004, struct.pack("<iHH", 0, n, unread) + bytes(8))
        if unread and say: self.sys_msg("You have %d unread letter%s. A mailbox holds %s." % (unread, "s"[:unread > 1], "them" if unread > 1 else "it"))

    async def on_mail_list(self, p, f8):
        if not self.ch: return
        db, cid = self.server.db, self.ch["id"]; n, unread = counts(db, cid); now = time.time(); cfg = self.server.cfg
        names = [clean(pcdata.strip_tag(f["name"]), NAME).encode("cp1252", "replace") for f in self.ch.get("friends") or ()][:30]
        self.send(0x51f0012, struct.pack("<IIB", fee(cfg, 0), int(cfg.get("mail_tax", TAX)), len(names)) + b"".join(x.ljust(25, b"\0") for x in names))
        self.send(0x0c000001, struct.pack("<iHHHB", 0, n, unread, n, 0) + bytes(5))
        for m in letters(db, cid)[:SHOWN]: self.send(0x2070002, bytes(8) + record(m, now))
        self.send(0x0c000002, b"")

    async def on_mail_count(self, p, f8):
        if self.ch: self.mail_notice(say=False)

    async def on_mail_read(self, p, f8):
        if not self.ch: return
        m = get(self.server.db, self._mail_id(p), self.ch["id"])
        if m and not m["seen"]: _change(self.server.db, "update mail set seen=1 where id=?", (m["id"],))
        self._mail_reply(0x0c000006, p, OK if m else NOT_FOUND)

    async def on_mail_get_item(self, p, f8):
        if not self.ch: return
        db, ch = self.server.db, self.ch; m = get(db, self._mail_id(p), ch["id"])
        if not m or not m["item"]: return self._mail_reply(0x0c000008, p, NOTHING_IN if m else NOT_FOUND)
        if self.trade_busy(): self.sys_msg("Finish your trade first."); return self._mail_reply(0x0c000008, p, NO_ROOM)
        it, before = I.norm(dict(m["item"])), [list(e) for e in ch["bag"]]
        if self.bag().add(it) is None:
            self.sys_msg(I.no_room(ch, it)); return self._mail_reply(0x0c000008, p, NO_ROOM)
        if not _change(db, "update mail set item_json=null, seen=1 where id=? and item_json is not null", (m["id"],), ch):
            ch["bag"][:] = before; return self._mail_reply(0x0c000008, p, NOTHING_IN)
        self._mail_reply(0x0c000008, p, OK); log.info("%s took %s out of letter %d", ch["name"], I.name(it), m["id"])

    async def on_mail_get_money(self, p, f8):
        if not self.ch: return
        db, ch = self.server.db, self.ch; m = get(db, self._mail_id(p), ch["id"])
        if not m or not m["money"]: return self._mail_reply(0x0c00000a, p, NOTHING_IN if m else NOT_FOUND)
        if pcdata.money_room(ch, m["money"]) < m["money"]: return self._mail_reply(0x0c00000a, p, NO_ROOM)       # "more than 1,000,000,000 DIL"
        ch["money"] = ch.get("money", 0) + m["money"]
        if not _change(db, "update mail set money=0, seen=1 where id=? and money>0", (m["id"],), ch):
            ch["money"] -= m["money"]; return self._mail_reply(0x0c00000a, p, NOTHING_IN)
        self._mail_reply(0x0c00000a, p, OK); log.info("%s took %d DIL out of letter %d", ch["name"], m["money"], m["id"])

    async def on_mail_delete(self, p, f8):
        if not self.ch: return
        m = get(self.server.db, self._mail_id(p), self.ch["id"]); res = NOT_FOUND if not m else HAS_ITEM if m["item"] else HAS_DIL if m["money"] else OK
        if not res: _change(self.server.db, "delete from mail where id=? and item_json is null and money=0", (m["id"],))
        self._mail_reply(0x0c00000c, p, res)

    # ---- writing ----
    def mail_send(self, to, title, body, money=0, cell=None):
        """-> what is wrong with it, or None when it is on its way.  cell: (page, x, y) of the item in the bag"""
        from .trade import tradable
        ch, db, now = self.ch, self.server.db, time.time(); to = pcdata.strip_tag(clean(to, NAME)); title, body = clean(title, TITLE), clean(body, TEXT, True)
        if self.dead or self.trade_busy() or (ch.get("market") or {}).get("open"): return "You cannot send mail right now."
        if not to: return "Write who the letter is for."
        if now - self._mail_sent < 2: return "Wait a moment before you send the next letter."
        r = db.c.execute("select c.id, c.name, a.name from characters c join accounts a on a.id=c.account_id where c.name=? collate nocase and c.deleted=0", (to,)).fetchone()
        if not r: return "There is no character called %s." % to
        if r[0] == ch["id"]: return "You cannot send mail to yourself."
        if counts(db, r[0])[0] >= MAX_LETTERS: return "%s's mailbox is full." % r[1]
        if not 0 <= money <= pcdata.MAX_MONEY: return "That is not an amount of DIL you can send."
        cost = fee(self.server.cfg, money); e = None
        if ch.get("money", 0) < money + cost: return "You need %s DIL: %s for the letter and %s postage." % (format(money + cost, ","), format(money, ","), format(cost, ","))
        if cell is not None:
            b, x, y = cell; e = self.bag().at(I.pos_join(b, x, y)) if b < I.BAGS and x < I.BAG_W and y < I.BAG_H else None
            if not e: return "That item is not in your bag any more."
            why = tradable(e[1])
            if why: return "%s cannot be sent: it is %s." % (I.name(e[1]), "bound to you" if why == 1 else "a quest item")
        if not (title or body or e or money): return "The letter is empty."
        before = [list(x) for x in ch["bag"]], ch["money"]
        if e: self.bag().remove(e)
        ch["money"] -= money + cost
        try: mid = post(db, r[0], ch["name"], title or "(no title)", body, I.norm(dict(e[1])) if e else None, money, ch["id"], BOT_KEEP if r[2].startswith("bot_") else KEEP, ch)
        except Exception:                                                       # nothing was written: nothing is taken either
            ch["bag"][:], ch["money"] = before; log.exception("letter from %s", ch["name"]); return "Your letter could not be sent. Try again later."
        self._mail_sent = now
        if e: self.send_cell_taken(e)
        self.sync_money(); announce(self.server, r[0])
        log.info("%s sent letter %d to %s: %s, %d DIL (%d postage)", ch["name"], mid, r[1], I.name(e[1]) if e else "no item", money, cost)
        self.sys_msg("Your letter to %s has been sent. Postage: %s DIL." % (r[1], format(cost, ",")))
        return None

    async def on_mail_send(self, p, f8):
        if not self.ch or len(p) < 86: return
        z = lambda a, n: bytes(p[a:a + n]).split(b"\0")[0].decode("cp1252", "replace")
        b, x, y = p[76:79]; money, n = struct.unpack_from("<IH", p, 80)
        why = self.mail_send(z(0, 25), z(25, 51), z(86, n), money, None if b == 0xff else (b, x, y))
        if why: self.sys_msg(why)
        self.send(0x51f0011, bytes([0 if why else 1]) + (why or "").encode("cp1252", "replace")[:120] + b"\0")
