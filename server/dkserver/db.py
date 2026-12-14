"""SQLite persistence: accounts + characters (character state stored as JSON blob)."""
import sqlite3, os, json, hashlib, threading

PATH = os.path.join(os.path.dirname(__file__), "..", "data", "2moons.db")


class DB:
    def __init__(self, path=PATH):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.c = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.c.executescript("""
        create table if not exists accounts(id integer primary key autoincrement, name text unique collate nocase,
            pwhash text, gm integer default 0, created text default current_timestamp);
        create table if not exists characters(id integer primary key autoincrement, account_id integer,
            slot integer, name text unique collate nocase, data text, deleted integer default 0);
        create table if not exists guilds(id integer primary key autoincrement,
            name text unique collate nocase, data text);
        create table if not exists server_state(key text primary key, value text);
        """)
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
                self.c.commit()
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
        self.c.commit()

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
        self.c.commit()

    def set_gm(self, account_id, is_gm):
        with self.lock:
            self.set_role(account_id, "gm" if is_gm else "")

    def set_ban(self, account_id, banned, reason=""):
        with self.lock:
            self.c.execute("update accounts set banned=?, ban_reason=? where id=?",
                           (1 if banned else 0, str(reason or "")[:200], account_id))
            self.c.commit()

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
            d = json.loads(raw)
            d.update(id=cid, account_id=aid, slot=slot, name=name,
                     account_name=aname, gm=gm_f or "", banned=bool(ban_f))
            out.append(d)
        return out

    def chars(self, account_id):
        rows = self.c.execute("select id, slot, name, data from characters where account_id=? and deleted=0 order by slot",
                              (account_id,)).fetchall()
        return [dict(json.loads(d), id=i, slot=s, name=n) for i, s, n, d in rows]

    def char(self, char_id):
        r = self.c.execute("select id, slot, name, data, account_id from characters where id=?", (char_id,)).fetchone()
        return dict(json.loads(r[3]), id=r[0], slot=r[1], name=r[2], account_id=r[4]) if r else None

    def create_char(self, account_id, slot, name, data):
        with self.lock:
            try:
                cur = self.c.execute("insert into characters(account_id,slot,name,data) values(?,?,?,?)",
                                     (account_id, slot, name, json.dumps(data)))
                self.c.commit()
                return cur.lastrowid
            except sqlite3.IntegrityError:
                return 0

    def save_char(self, ch):
        d = {k: v for k, v in ch.items() if k not in ("id", "slot", "name", "account_id")}
        with self.lock:
            self.c.execute("update characters set data=? where id=?", (json.dumps(d), ch["id"]))
            self.c.commit()

    def delete_char(self, char_id):
        with self.lock:
            self.c.execute("update characters set deleted=1, name=name||'#del'||id where id=?", (char_id,))
            self.c.commit()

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
                self.c.commit()
                return cur.lastrowid
            except sqlite3.IntegrityError:
                return 0

    def save_guild(self, g):
        d = {k: v for k, v in g.items() if k not in ("id", "name")}
        with self.lock:
            self.c.execute("update guilds set data=? where id=?", (json.dumps(d), g["id"]))
            self.c.commit()

    def delete_guild(self, guild_id):
        with self.lock:
            self.c.execute("delete from guilds where id=?", (guild_id,))
            self.c.commit()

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
            self.c.commit()

    def all_state(self):
        rows = self.c.execute("select key, value from server_state").fetchall()
        return {k: json.loads(v) for k, v in rows}
