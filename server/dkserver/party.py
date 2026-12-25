"""Parties (A6 client, handler 0x773dd0; windows ui_partyinfo / ui_partystate / ui_partyinvitation), and who counts as a friend.

  C->S                                                  S->C
  5100001 create {u8 loot rule, pad3, name}             5100002 {u8 0, pad3, u32 id, u8 rule, pad3, name}
  5100003 invite {u8 l1, l2, l3, 0, target, inviter,    the same record to the invited one (0x75e760 asks, or answers "busy")
          party name} (no NULs)                         5100004 {u8}: 1 unknown name, 2 not the leader, 3 changing map, 4 in a party, 7 siege, 8 Dead Front
  5100005 refuse {u8 0 busy / 1 declined / 2 invitations switched off, l1, l2, 0, target, inviter} -> the inviter
  5100006 accept {inviter}                              5100007 {u8 free places, pad3, u32 leader, u32 own id, u8 rule, pad3, name}
                                                        5100008 {u8}: 0 no such party, 1 full, 2 no more members, 3 in a party, 4 dungeon, 5 siege
                                                        510000b a member {u32 id, u16 map, u16 x, u16 y, u8, pad, name[25], u8 class, u8 HP %, pad, u16 level, 8 status}
  5100009 leave                                         510000a {u8 0} the party is gone for you
  510000c loot rule {u8}                                510000c {u8}: 0 Standard, 1 Sequential, 2 Free, 3 Random
  5110000 party name char[40]                           5110000 the same
  5110002 places taken or closed {u8}                   5110002 free places {u8}
  5110003 expel {u32}, 5110004 new leader {u32}         the same to all ("has been kicked out", "became the party leader")
  5110006 where are they?                               511000a {u32 id, u16 x, u16 y, u8}
                                                        5110007 HP % {u32, u8}, 5110008 level {u32, u16}, 511000b map {u32, u16}
  511000c party chat {u32 id, u16 length, u16, text}    511000c the same
                                                        511000d {u8 kind, pad3, u32 id, u16 item}: 0 "[name] ... has been acquired", 2 nobody can take it
  50f0024 {u32 id} (a11ui.dll): "has resigned from the party", the client's own message without a packet of its own

Rules of our own (the original's are not in the files we have): the EXP of a kill times formula.ini's wTwoPartyExpRate .. goes to the
living members within RANGE by level; DIL is split evenly among them except under "Free"; "Standard" and "Free": who picks an item up
keeps it, "Sequential": in turn, "Random": by lot; quest hunts count for everybody near; a leader who leaves dissolves the party,
one who loses the connection hands it on."""
import logging, random, struct, time

from . import items as I

log = logging.getLogger("party")
MOST, RANGE, ASK = 6, 40.0, 60.0                                      # members, tiles, seconds an invitation is good for
STANDARD, SEQUENTIAL, FREE, RANDOM = range(4)
NO_USER, NOT_LEADER, MOVING, TAKEN, SIEGE, FRONT = 1, 2, 3, 4, 7, 8     # 5100004
GONE, FULL, CLOSED, ALREADY = 0, 1, 2, 3                              # 5100008


def of(p):
    return getattr(p, "party", None)


def members(p):
    g = of(p)
    return [q for q in g.members if q.ch] if g else [p]


def same(a, b):
    """Same party, or the same army in a DK Square battle."""
    if a is b:
        return True
    ar, br = getattr(a, "arena", None), getattr(b, "arena", None)
    if ar or br:                                                      # in a battle only the army counts
        return bool(ar and ar is br and ar.team(a) == ar.team(b))
    return of(a) is not None and of(a) is of(b)


def near(world, p, x, y, r):
    """The living party members (always p first when in reach) on p's map within r tiles of x, y."""
    return [q for q in dict.fromkeys([p] + members(p)) if q.in_world and not q.dead and q.ch["map"] == p.ch["map"]
            and (q is p or same(p, q)) and (q.pos[0] - x) ** 2 + (q.pos[1] - y) ** 2 <= r * r]


def _name(p):
    from . import pcdata
    return pcdata.session_name(p).encode("latin-1", "replace")[:24]


def _bare(s):
    from . import pcdata
    return pcdata.strip_tag(bytes(s).split(b"\0")[0].decode("latin-1", "replace")).strip().lower()


def _hp(p):
    return max(0 if p.ch["hp"] <= 0 else 1, min(100, p.ch["hp"] * 100 // max(1, p.max_hp())))


def _xy(p):
    return struct.pack("<HHB", int(p.pos[0] * 128) & 0xFFFF, int(p.pos[1] * 128) & 0xFFFF, 0)


def _map(p):
    from .square import client_map
    return client_map(p.ch["map"])


class Party:
    def __init__(self, leader, name, rule):
        self.leader, self.name, self.rule, self.members, self.closed, self.turn, self.told = leader, name, rule, [leader], 0, 0, {}
        leader.party = self

    def send(self, msg, payload, but=None):
        for q in self.members:
            if q is not but: q.send(msg, payload)

    def free(self):
        return max(0, MOST - len(self.members) - self.closed)

    def record(self, q):
        self.told[q.ch["id"]] = (_hp(q), q.ch["level"], _map(q))
        return (struct.pack("<IH", q.ch["id"], _map(q)) + _xy(q) + b"\0" + _name(q).ljust(25, b"\0") +
                struct.pack("<BBBH", q.ch["cls"], _hp(q), 0, q.ch["level"]) + bytes(8))

    def add(self, q):
        q.party = self; self.members.append(q)
        q.send(0x5100007, struct.pack("<B3xIIB3x", self.free(), self.leader.ch["id"], q.ch["id"], self.rule) + self.name + b"\0")
        new = self.record(q)
        ordered = [self.leader, q] + [m for m in self.members if m is not self.leader and m is not q]
        for m in ordered:
            q.send(0x510000b, new if m is q else self.record(m))
            if m is not q: m.send(0x510000b, new)
        log.info("%s joined the party of %s (%d)", q.ch["name"], self.leader.ch["name"], len(self.members))

    def drop(self, q, msg):
        """One member less; msg tells the others."""
        self.members.remove(q); q.party = None
        for m in self.members: m.send(msg, struct.pack("<I", q.ch["id"]))
        if len(self.members) < 2 and self.leader is q or not self.members:
            return self.end()
        if self.leader is q:
            self.lead(self.members[0])

    def lead(self, q):
        self.leader = q; self.send(0x5110004, struct.pack("<I", q.ch["id"]))

    def end(self):
        for m in self.members: m.party = None; m.send(0x510000a, bytes(4))
        self.members = []

    def tick(self):
        """Changes of HP, level, map and place since the last look."""
        for q in self.members:
            if not q.ch or not q.in_world: continue
            i = struct.pack("<I", q.ch["id"]); now = (_hp(q), q.ch["level"], _map(q)); old = self.told.get(q.ch["id"]); self.told[q.ch["id"]] = now
            if old and now != old:
                if now[0] != old[0]: self.send(0x5110007, i + bytes([now[0]]))
                if now[1] != old[1]: self.send(0x5110008, i + struct.pack("<H", now[1]))
                if now[2] != old[2]: self.send(0x511000b, i + struct.pack("<H", now[2]))


def tick(world, now):
    if now < world.__dict__.get("_party_at", 0): return
    world._party_at = now + 1.0
    for g in {id(p.party): p.party for p in world.players.values() if of(p)}.values(): g.tick()


def gone(p):
    """Logged out, or back at the character select."""
    g = of(p); p.__dict__.pop("party_ask", None)
    if g: g.drop(p, 0x50f0024)


# ---------- shares ----------
def hunters(world, p, m):
    """Who has a part in the kill of m by p."""
    return near(world, p, m.x, m.y, RANGE) or [p]


def rate(n):
    from .gamedata import read_formula, _i
    return _i(read_formula().get("w%sPartyExpRate" % ("One", "Two", "Three", "Four", "Five", "Six")[n - 1]), 100) / 100.0


def share_exp(world, p, m, exp):
    """exp(q) = the EXP q alone would get."""
    who = hunters(world, p, m)
    if len(who) < 2: return p.gain_exp(exp(p))
    levels = sum(q.ch["level"] for q in who); r = rate(min(MOST, len(who)))
    for q in who: q.gain_exp(int(exp(q) * r * q.ch["level"] / levels))


def _tell_item(g, q, it):
    g.send(0x511000d, struct.pack("<B3xIH", 0, q.ch["id"], I.norm(it)["i"]) + bytes(2), but=q)


def take_item(world, p, gid, g):
    """A member picks up loot of a monster; False = there is nothing to share, the usual way."""
    pt = of(p)
    if not pt or g.get("owner") is not None: return False
    who = near(world, p, p.pos[0], p.pos[1], RANGE); it = g["item"]
    if pt.rule in (SEQUENTIAL, RANDOM) and len(who) > 1:
        order = [q for q in pt.members if q in who]
        if pt.rule == RANDOM: random.shuffle(order)
        else: order = order[pt.turn % len(order):] + order[:pt.turn % len(order)]
    else: order = [p]
    for q in order:
        if q.give_item(it, quiet_fail=True):
            if pt.rule == SEQUENTIAL: pt.turn = [m for m in pt.members if m in who].index(q) + 1
            world.ground_remove(p.ch["map"], gid); _tell_item(pt, q, it); return True
    p.send_pick_result(it, 7 if len(order) > 1 else 4)
    return True


def take_money(world, p, n):
    """DIL from the ground: the near members share it."""
    pt = of(p); who = near(world, p, p.pos[0], p.pos[1], RANGE) if pt and pt.rule != FREE else [p]
    each, rest = divmod(n, len(who))
    for q in who:
        part = each + (rest if q is p else 0)
        if part: q.add_money(part)


# ---------- requests ----------
class PartyMixin:
    MOD_HANDLERS = {0x5100001: "on_party_create", 0x5100003: "on_party_invite", 0x5100005: "on_party_refuse", 0x5100006: "on_party_accept",
                    0x5100009: "on_party_leave", 0x510000c: "on_party_rule", 0x5110000: "on_party_name", 0x5110002: "on_party_places",
                    0x5110003: "on_party_expel", 0x5110004: "on_party_lead", 0x5110006: "on_party_where", 0x511000c: "on_party_chat"}
    party = None

    def party_found(self, name, rule=0):
        g = Party(self, name[:39] or _name(self), rule if rule in range(4) else 0)
        self.send(0x5100002, struct.pack("<B3xIB3x", 0, self.ch["id"], g.rule) + g.name + b"\0")
        self.send(0x510000b, g.record(self))
        return g

    def _leads(self):
        return bool(self.ch and self.party and self.party.leader is self)

    def _party_member(self, p):
        i = struct.unpack_from("<I", p, 0)[0]
        return next((q for q in self.party.members if q.ch["id"] == i and q is not self), None)

    async def on_party_create(self, p, f8):
        if self.ch and not self.party and len(p) > 4: self.party_found(bytes(p[4:44]).split(b"\0")[0], p[0])

    async def on_party_invite(self, p, f8):
        if not self.ch or len(p) < 5: return
        a, b, c = p[0], p[1], p[2]; me = self.ch["name"].lower(); fail = lambda n: self.send(0x5100004, bytes([n, 0, 0, 0]))
        names = [_bare(p[4:4 + a]), _bare(p[4 + a:4 + a + b])]; who = next((n for n in names if n and n != me), "")
        q = next((s for s in self.server.players.values() if s.ch and s.ch["name"].lower() == who), None)
        if not q or q is self or q.left: return fail(NO_USER)
        if self.party and not self._leads(): return fail(NOT_LEADER)
        if not q.in_world or time.monotonic() < q.hold_until: return fail(MOVING)
        if q.party: return fail(TAKEN)
        if getattr(self, "arena", None) or getattr(q, "arena", None): return fail(FRONT)
        if self.party and not self.party.free(): return self.send(0x5100008, bytes([FULL, 0, 0, 0]))
        name = self.party.name if self.party else (bytes(p[4 + a + b:4 + a + b + c]).split(b"\0")[0][:39] or _name(self)); t, s = _name(q), _name(self)
        q.party_ask = (self.ch["id"], time.monotonic() + ASK, name)
        q.send(0x5100003, bytes([len(t), len(s), len(name), 0]) + t + s + name)
        log.info("%s invites %s to the party", self.ch["name"], q.ch["name"])

    def _asked(self):
        """The session that invited this one, while the invitation is good."""
        ask = self.__dict__.pop("party_ask", None)
        return (self.server.players.get(ask[0]), ask[2]) if ask and time.monotonic() < ask[1] else (None, b"")

    async def on_party_refuse(self, p, f8):
        s, _ = self._asked() if self.ch else (None, b"")
        if s and s.ch:
            t, n = _name(self), _name(s); s.send(0x5100005, bytes([p[0] if p and p[0] < 3 else 1, len(t), len(n), 0]) + t + n)

    async def on_party_accept(self, p, f8):
        if not self.ch: return
        s, name = self._asked(); fail = lambda n: self.send(0x5100008, bytes([n, 0, 0, 0]))
        if self.party: return fail(ALREADY)
        if not s or not s.ch or s.left or s.party and s.party.leader is not s: return fail(GONE)
        if getattr(self, "arena", None) or getattr(s, "arena", None): return fail(CLOSED)
        g = s.party or s.party_found(name)
        if not g.free(): return fail(FULL if not g.closed else CLOSED)
        g.add(self)

    async def on_party_leave(self, p, f8):
        g = self.party
        if not self.ch or not g: return
        if g.leader is self: return g.end()
        g.drop(self, 0x50f0024); self.send(0x510000a, bytes(4))

    async def on_party_rule(self, p, f8):
        if self._leads() and p and p[0] < 4: self.party.rule = p[0]; self.party.turn = 0; self.party.send(0x510000c, bytes([p[0], 0, 0, 0]))

    async def on_party_name(self, p, f8):
        n = bytes(p[:39]).split(b"\0")[0]
        if self._leads() and n: self.party.name = n; self.party.send(0x5110000, n.ljust(40, b"\0"))

    async def on_party_places(self, p, f8):
        if self._leads() and p:
            g = self.party; g.closed = max(0, min(MOST, p[0]) - len(g.members)); g.send(0x5110002, bytes([g.free(), 0, 0, 0]))

    async def on_party_expel(self, p, f8):
        q = self._leads() and len(p) >= 4 and self._party_member(p)
        if q: q.send(0x5110003, struct.pack("<I", q.ch["id"])); self.party.drop(q, 0x5110003)

    async def on_party_lead(self, p, f8):
        q = self._leads() and len(p) >= 4 and self._party_member(p)
        if q: self.party.lead(q)

    async def on_party_where(self, p, f8):
        if self.ch and self.party:
            for q in self.party.members:
                if q is not self and q.ch["map"] == self.ch["map"]: self.send(0x511000a, struct.pack("<I", q.ch["id"]) + _xy(q) + bytes(3))

    async def on_party_chat(self, p, f8):
        if not self.ch or len(p) < 9: return
        from . import gm
        n = struct.unpack_from("<H", p, 4)[0]; t = bytes(p[8:8 + n]).split(b"\0")[0][:250]
        if not self.party or not t or gm.handle(self, t.decode("latin-1", "replace")): return
        if gm.muted_for(self): return self.sys_msg("You are muted for %d more minute(s)." % (gm.muted_for(self) // 60 + 1))
        self.party.send(0x511000c, struct.pack("<IHH", self.ch["id"], len(t) + 1, 0) + t + b"\0")
