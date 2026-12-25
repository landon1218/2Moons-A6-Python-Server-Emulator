"""SQLite persistence: accounts + characters (character state stored as JSON blob).

A commit waits for the disk: 60 ms on an SSD, more on a hard disk, and the world stood still for every single one (each pick-up, sale, quest
step ... saves; measured on 2026-12-23: 30 characters online, answers after 330 ms, nearly all of it here).  So a running server
(World.tick_loop) calls defer(): statements still run at once and in order, characters wait in memory (`pending`), and flush_soon() has a
thread write and commit everything of the last second in ONE transaction.  An auction sale and the bag it goes into are therefore on
the disk both or not at all.  Tools and tests never call defer(): there every write is committed on the spot, as before.

While it runs the file is in SQLite's WAL mode: a commit only appends to 2moons.db-wal, and the thread carries that over into 2moons.db right
away (_carry_over), on a connection of its own.  With the rollback journal everybody who read something waited for the disk with it: a login
stopped the world for up to half a second.  A proper stop leaves one plain file; after a crash the -wal beside it is read at the next start."""
import atexit, contextlib, sqlite3, os, json, hashlib, logging, shutil, threading

PATH = os.path.join(os.path.dirname(__file__), "..", "data", "2moons.db")

# Character ids go on the wire as object ids, and the client keys every model it draws by object id in one table it
# shares with its own models: ids 1..0x29 are constants in the exe, and its id factory (0x409650) hands out
# 0x2a..0x5fffff for the select screen, effects and previews.  A character whose id is taken there has a name plate
# and no body (seen with id 18).  So character ids start above those ranges, above the monsters (world.MON_BASE,
# counting up from 0x10000) and below the NPCs (world.NPC_BASE 0x8000000).
CHAR_BASE = 0x4000000
WAL_MOST = 8 << 20                    # the -wal starts over once it is this big


class DB:
    def __init__(self, path=PATH):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path, self.wal = path, False
        self.c = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.RLock()
        self.deferred = False            # defer(): commits are left to flush_soon() / flush()
        self.pending = {}                # character id -> its JSON, not written yet
        self.writing = {}                # what the thread is writing now
        self._work = threading.Event()
        self.c.executescript("""
        create table if not exists accounts(id integer primary key autoincrement, name text unique collate nocase,
            pwhash text, gm integer default 0, created text default current_timestamp);
        create table if not exists characters(id integer primary key autoincrement, account_id integer,
            slot integer, name text unique collate nocase, data text, deleted integer default 0);
        create table if not exists guilds(id integer primary key autoincrement,
            name text unique collate nocase, data text);
        create table if not exists server_state(key text primary key, value text);
        create table if not exists auction_listings(
            id integer primary key autoincrement,
            seller_id integer not null,
            seller_name text not null,
            price integer not null,
            item_json text not null,
            created_at real not null
        );
        create table if not exists auction_payouts(
            id integer primary key autoincrement,
            seller_id integer not null,
            amount integer not null,
            item_name text not null,
            buyer_name text not null,
            created_at real not null
        );
        """)
        from . import mail
        self.c.executescript(mail.SCHEMA)
        # Safe schema migration for account ban columns on existing DBs
        cols = {r[1] for r in self.c.execute("pragma table_info(accounts)").fetchall()}
        if "banned" not in cols:
            self.c.execute("alter table accounts add column banned integer default 0")
        if "ban_reason" not in cols:
            self.c.execute("alter table accounts add column ban_reason text default ''")
        if "role" not in cols:                      # staff role (dkserver/roles.py); legacy gm=1 -> 'gm'
            self.c.execute("alter table accounts add column role text default ''")
            self.c.execute("update accounts set role='gm' where gm=1")
        self.c.commit()
        self._move_char_ids(path)

    def _move_char_ids(self, path):
        """One-time: characters numbered from 1 move to CHAR_BASE + id, with the guild and friend lists that name
        them (see CHAR_BASE).  New characters continue from there."""
        old = [r[0] for r in self.c.execute("select id from characters where id<?", (CHAR_BASE,))]
        if old and os.path.exists(path):
            bak = path + ".before_char_ids.bak"
            if not os.path.exists(bak):
                shutil.copy2(path, bak)
        new = lambda i: i + CHAR_BASE if isinstance(i, int) and 0 < i < CHAR_BASE else i
        with self.c:
            for cid, raw in self.c.execute("select id, data from characters").fetchall() if old else ():
                d = json.loads(raw)
                for f in d.get("friends") or ():
                    if isinstance(f, dict) and "id" in f:
                        f["id"] = new(f["id"])
                self.c.execute("update characters set id=?, data=? where id=?", (new(cid), json.dumps(d), cid))
            for gid, raw in self.c.execute("select id, data from guilds").fetchall() if old else ():
                g = json.loads(raw)
                g["master"] = new(g.get("master"))
                for m in g.get("members") or ():
                    m["id"] = new(m["id"])
                self.c.execute("update guilds set data=? where id=?", (json.dumps(g), gid))
            seq = self.c.execute("select seq from sqlite_sequence where name='characters'").fetchone()
            if seq is None:
                self.c.execute("insert into sqlite_sequence(name,seq) values('characters',?)", (CHAR_BASE,))
            elif seq[0] < CHAR_BASE:
                self.c.execute("update sqlite_sequence set seq=? where name='characters'", (CHAR_BASE + seq[0],))

    # ---------- commits (see the top of this file) ----------
    def commit(self):
        """Called with the lock held, after a write."""
        if not self.deferred: self.c.commit()

    def defer(self):
        if self.deferred: return
        self.deferred = True
        self.c.commit()
        self.wal = self.c.execute("pragma journal_mode=wal").fetchone()[0].lower() == "wal"        # not on a network drive: then commits block as before
        if self.wal: self.c.execute("pragma synchronous=normal"); self.c.execute("pragma wal_autocheckpoint=0")
        atexit.register(self.close)
        self._thread = threading.Thread(target=self._writer, name="db", daemon=True); self._thread.start()

    def flush_soon(self):
        """From the world's loop, between two handlers: what one handler changed is never torn apart."""
        if self._work.is_set() or not (self.pending or self.writing or self.c.in_transaction): return
        self.writing, self.pending = {**self.writing, **self.pending}, {}        # writing: only after a failure
        self._work.set()

    def _carry_over(self, disk):
        """From the -wal into 2moons.db, both synced.  Nobody waits for this."""
        disk.execute("pragma wal_checkpoint(passive)").fetchone()

    @staticmethod
    def _hold(keep, on=True):
        """While `keep` reads the newest state, the next commit goes behind it in the -wal.  Otherwise it would start the -wal over, now that all of it
        has been carried over, and that waits for the disk: a login did, for a quarter of a second."""
        if keep.in_transaction: keep.execute("rollback")
        if on: keep.execute("begin"); keep.execute("select count(*) from server_state").fetchone()

    def _start_over(self, disk, keep):
        """The -wal has grown: a small write of the thread's own starts it again, so that the waiting happens here."""
        with self.lock:                                           # nobody is between reading and writing now
            if self.c.in_transaction: return                      # something waits for the next commit: next time
            self._hold(keep, False)
            try: disk.execute("insert or replace into server_state(key,value) values('wal_started','1')")
            except sqlite3.OperationalError: pass
            self._hold(keep)

    def _writer(self):
        disk, keep = (sqlite3.connect(self.path, isolation_level=None, timeout=0.2) for _ in range(2)) if self.wal else (None, None)
        while self.deferred:
            self._work.wait()
            try:
                with self.lock: self._write()
                if disk:
                    self._hold(keep); self._carry_over(disk)
                    if os.path.getsize(self.path + "-wal") > WAL_MOST: self._start_over(disk, keep)
            except sqlite3.ProgrammingError: break                # the database was closed
            except Exception:                                     # disk full, file locked by a copy program: again with the next lot
                logging.getLogger("db").exception("saving")
            self._work.clear()
        if disk: disk.close(); keep.close()

    def _write(self):
        rows = self.writing
        if rows: self.c.executemany("update characters set data=? where id=?", [(d, i) for i, d in rows.items()])
        self.c.commit()
        self.writing = {}

    def flush(self):
        """Everything to the disk now (stop of the server)."""
        with self.lock:
            self.writing = {**self.writing, **self.pending}; self.pending = {}
            self._write()

    def close(self):
        """The last flush; afterwards writes are committed on the spot again."""
        if not self.deferred: return
        try: self.flush()
        except sqlite3.ProgrammingError: pass                     # closed already
        except Exception: logging.getLogger("db").exception("last save")
        self.deferred = False; self._work.set()
        if threading.current_thread() is not self._thread: self._thread.join(20)
        if self.wal:
            try:
                with self.lock: self.c.execute("pragma journal_mode=delete"); self.c.execute("pragma synchronous=full")
                self.wal = False
            except sqlite3.Error: pass                            # somebody else has the file open: it stays as it is, which is no harm

    @contextlib.contextmanager
    def together(self):
        """with db.together(): several statements that count all or, after an exception, not at all."""
        with self.lock:
            if not self.c.in_transaction: self.c.execute("begin")
            self.c.execute("savepoint together")
            waiting = dict(self.pending), dict(self.writing)
            try: yield
            except BaseException:
                self.pending, self.writing = waiting
                self.c.execute("rollback to together"); self.c.execute("release together"); self.commit()
                raise
            self.c.execute("release together"); self.commit()

    def _data(self, cid, raw):
        """The newest JSON of a character: the one still waiting, or the one from the file."""
        return self.pending.get(cid) or self.writing.get(cid) or raw

    @staticmethod
    def _h(pw):
        return hashlib.sha256(("2moons:" + pw).encode()).hexdigest()

    def login(self, name, pw, auto_create=True, gm_names=(), staff=None):
        """returns (account_id, error) ; error 0 = ok, 1 = not found, 2 = bad pw, 4 = banned"""
        with self.lock:
            row = self.c.execute("select id, pwhash, banned from accounts where name=?", (name,)).fetchone()
            if row is None:
                if not auto_create:
                    return 0, 1
                cur = self.c.execute("insert into accounts(name,pwhash,gm) values(?,?,?)",
                                     (name, self._h(pw), 1 if name.lower() in gm_names else 0))
                self.commit()
                self._config_role(cur.lastrowid, name, gm_names, staff)
                return cur.lastrowid, 0
            if row[1] != self._h(pw):
                return 0, 2
            if row[2]:
                return 0, 4
            self._config_role(row[0], name, gm_names, staff)
            return row[0], 0

    def _config_role(self, account_id, name, gm_names=(), staff=None):
        """config staff_accounts {name: role} sets the role; gm_accounts gives 'gm' to accounts without one."""
        from . import roles
        want = roles.norm((staff or {}).get(name.lower(), ""))
        cur = self.get_role(account_id)
        if want and want != cur:
            self.c.execute("update accounts set role=?, gm=1 where id=?", (want, account_id))
        elif not cur and name.lower() in gm_names:
            self.c.execute("update accounts set role='gm', gm=1 where id=?", (account_id,))
        self.commit()

    def is_gm(self, account_id):
        r = self.c.execute("select gm from accounts where id=?", (account_id,)).fetchone()
        return bool(r and r[0])

    def get_role(self, account_id):
        """Staff role of an account ('' = player); see dkserver/roles.py."""
        from . import roles
        r = self.c.execute("select role, gm from accounts where id=?", (account_id,)).fetchone()
        if not r:
            return ""
        return roles.norm(r[0]) or ("gm" if r[1] else "")

    def set_role(self, account_id, role):
        from . import roles
        role = roles.norm(role)
        self.c.execute("update accounts set role=?, gm=? where id=?", (role, 1 if role else 0, account_id))
        self.commit()

    def set_gm(self, account_id, is_gm):
        with self.lock:
            self.set_role(account_id, "gm" if is_gm else "")

    def set_ban(self, account_id, banned, reason=""):
        with self.lock:
            self.c.execute("update accounts set banned=?, ban_reason=? where id=?",
                           (1 if banned else 0, str(reason or "")[:200], account_id))
            self.commit()

    def accounts(self):
        rows = self.c.execute(
            "select a.id, a.name, a.gm, a.banned, a.ban_reason, a.created, "
            "(select count(*) from characters c where c.account_id=a.id and c.deleted=0), a.role "
            "from accounts a order by a.id"
        ).fetchall()
        from . import roles
        return [
            {"id": r[0], "name": r[1], "gm": roles.norm(r[7]) or ("gm" if r[2] else ""), "banned": bool(r[3]),
             "ban_reason": r[4] or "", "created": r[5] or "", "char_count": r[6]}
            for r in rows
        ]

    def all_chars(self):
        rows = self.c.execute(
            "select c.id, c.account_id, c.slot, c.name, c.data, a.name, coalesce(nullif(a.role,''), "
            "case when a.gm then 'gm' else '' end), a.banned "
            "from characters c join accounts a on a.id=c.account_id "
            "where c.deleted=0 order by c.id"
        ).fetchall()
        out = []
        for cid, aid, slot, name, raw, aname, gm_f, ban_f in rows:
            d = json.loads(self._data(cid, raw))
            d.update(id=cid, account_id=aid, slot=slot, name=name,
                     account_name=aname, gm=gm_f or "", banned=bool(ban_f))
            out.append(d)
        return out

    def chars(self, account_id):
        rows = self.c.execute("select id, slot, name, data from characters where account_id=? and deleted=0 order by slot",
                              (account_id,)).fetchall()
        return [dict(json.loads(self._data(i, d)), id=i, slot=s, name=n) for i, s, n, d in rows]

    def char(self, char_id):
        r = self.c.execute("select id, slot, name, data, account_id from characters where id=?", (char_id,)).fetchone()
        return dict(json.loads(self._data(char_id, r[3])), id=r[0], slot=r[1], name=r[2], account_id=r[4]) if r else None

    def create_char(self, account_id, slot, name, data):
        with self.lock:
            try:
                cur = self.c.execute("insert into characters(account_id,slot,name,data) values(?,?,?,?)",
                                     (account_id, slot, name, json.dumps(data)))
                self.commit()
                return cur.lastrowid
            except sqlite3.IntegrityError:
                return 0

    def save_char(self, ch):
        d = json.dumps({k: v for k, v in ch.items() if k not in ("id", "slot", "name", "account_id")})
        if self.deferred:
            self.pending[ch["id"]] = d
            return
        with self.lock:
            self.c.execute("update characters set data=? where id=?", (d, ch["id"]))
            self.commit()

    def save_char_now(self, ch):
        """Inside together(): the row itself, so that it counts with the other statements."""
        self.pending.pop(ch["id"], None); self.writing.pop(ch["id"], None)
        self.c.execute("update characters set data=? where id=?", (json.dumps({k: v for k, v in ch.items() if k not in ("id", "slot", "name", "account_id")}), ch["id"]))

    def rename_char(self, char_id, name):
        with self.lock:
            if self.c.execute("select 1 from characters where lower(name)=lower(?) and id<>?", (name, char_id)).fetchone():
                return False
            try:
                self.c.execute("update characters set name=? where id=?", (name, char_id))
                self.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    def delete_char(self, char_id):
        with self.lock:
            self.c.execute("update characters set deleted=1, name=name||'#del'||id where id=?", (char_id,))
            self.commit()

    def guilds(self):
        rows = self.c.execute("select id, name, data from guilds order by id").fetchall()
        return [dict(json.loads(d), id=i, name=n) for i, n, d in rows]

    def guild(self, guild_id):
        r = self.c.execute("select id, name, data from guilds where id=?", (guild_id,)).fetchone()
        return dict(json.loads(r[2]), id=r[0], name=r[1]) if r else None

    def guild_by_name(self, name):
        r = self.c.execute("select id, name, data from guilds where name=?", (name,)).fetchone()
        return dict(json.loads(r[2]), id=r[0], name=r[1]) if r else None

    def create_guild(self, name, data):
        with self.lock:
            try:
                cur = self.c.execute("insert into guilds(name, data) values(?,?)", (name, json.dumps(data)))
                self.commit()
                return cur.lastrowid
            except sqlite3.IntegrityError:
                return 0

    def save_guild(self, g):
        d = {k: v for k, v in g.items() if k not in ("id", "name")}
        with self.lock:
            self.c.execute("update guilds set data=? where id=?", (json.dumps(d), g["id"]))
            self.commit()

    def delete_guild(self, guild_id):
        with self.lock:
            self.c.execute("delete from guilds where id=?", (guild_id,))
            self.commit()

    def get_state(self, key, default=None):
        r = self.c.execute("select value from server_state where key=?", (key,)).fetchone()
        return json.loads(r[0]) if r else default

    def set_state(self, key, value):
        with self.lock:
            self.c.execute(
                "insert into server_state(key, value) values(?, ?) "
                "on conflict(key) do update set value=excluded.value",
                (key, json.dumps(value)),
            )
            self.commit()

    def all_state(self):
        rows = self.c.execute("select key, value from server_state").fetchall()
        return {k: json.loads(v) for k, v in rows}

    # ---------- global auction house persistence ----------
    def ah_list(self, seller_id=None):
        if seller_id is None:
            rows = self.c.execute(
                "select id, seller_id, seller_name, price, item_json, created_at from auction_listings order by id"
            ).fetchall()
        else:
            rows = self.c.execute(
                "select id, seller_id, seller_name, price, item_json, created_at from auction_listings where seller_id=? order by id",
                (seller_id,),
            ).fetchall()
        return [
            {"id": r[0], "seller_id": r[1], "seller_name": r[2], "price": r[3],
             "item": json.loads(r[4]), "t": r[5]}
            for r in rows
        ]

    def ah_get(self, listing_id):
        r = self.c.execute(
            "select id, seller_id, seller_name, price, item_json, created_at from auction_listings where id=?",
            (listing_id,),
        ).fetchone()
        if not r:
            return None
        return {"id": r[0], "seller_id": r[1], "seller_name": r[2], "price": r[3],
                "item": json.loads(r[4]), "t": r[5]}

    def ah_add(self, seller_id, seller_name, price, item, created_at):
        with self.lock:
            cur = self.c.execute(
                "insert into auction_listings(seller_id, seller_name, price, item_json, created_at) values(?,?,?,?,?)",
                (int(seller_id), str(seller_name), int(price), json.dumps(item), float(created_at)),
            )
            self.commit()
            return cur.lastrowid

    def ah_add_many(self, rows):
        """[(seller id, seller name, price, item, created at), ..] in one go"""
        with self.lock:
            self.c.executemany("insert into auction_listings(seller_id, seller_name, price, item_json, created_at) values(?,?,?,?,?)",
                               [(int(s), str(n), int(p), json.dumps(it), float(t)) for s, n, p, it, t in rows])
            self.commit()

    def ah_remove(self, listing_id):
        with self.lock:
            cur = self.c.execute("delete from auction_listings where id=?", (int(listing_id),))
            self.commit()
            return cur.rowcount > 0

    def ah_add_payout(self, seller_id, amount, item_name, buyer_name, created_at):
        with self.lock:
            self.c.execute(
                "insert into auction_payouts(seller_id, amount, item_name, buyer_name, created_at) values(?,?,?,?,?)",
                (int(seller_id), int(amount), str(item_name), str(buyer_name), float(created_at)),
            )
            self.commit()

    def ah_take_payouts(self, seller_id):
        with self.lock:
            rows = self.c.execute(
                "select id, amount, item_name, buyer_name, created_at from auction_payouts where seller_id=? order by id",
                (int(seller_id),),
            ).fetchall()
            if rows:
                self.c.execute("delete from auction_payouts where seller_id=?", (int(seller_id),))
                self.commit()
        return [{"id": r[0], "amount": r[1], "item_name": r[2], "buyer_name": r[3], "t": r[4]} for r in rows]
