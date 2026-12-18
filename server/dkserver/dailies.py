"""Daily quests of the Cursed Maze (map 21) that are little games.  Dialogs are A11's, chances and rewards those of the
original server's scripts (re/a9/games.py).  quests.py hands every dialog of these quests over (GAMES) and tells the races about kills.

  4151, 4186          the Beggar takes the change out of your pocket and gives a letter / an empty bottle for it
  4141, 4143, 4181    Ranto's drinking games: 11 glasses win, 6 to 10 give a small reward, below that nothing
  4153, 4155, 4157    Polon's challenges: every Gold Aeries you kill scores for you or for him; each one needs the letter won in the one before"""
import random, struct

from . import questdata as QD

ACCEPT, DECLINE = QD.ACCEPT, QD.DECLINE


def _say(p, q, m): p.quest_say(q, m)
def _note(p, q, m): p.send(0x50f0006, struct.pack("<HH", q.idx, m) + bytes(12))


def _take(p, item):
    """One `item` out of the bag; False when there is none."""
    if p.bag().count(item) < 1: return False
    p.bag().take(item, 1); p.send(0x5000005, struct.pack("<HHI", item, 0, 1) + bytes(8))
    return True


def _room(p, gives):
    from . import items as I
    return all(p.has_room_for(I.norm({"i": i})) for i in gives)


def _close(p, q):
    """Over for today: out of the journal."""
    st = p.quest_store(); st["active"].pop(str(q.idx), None); st.setdefault("daily", {})[str(q.idx)] = p.quest_day()
    p.send(0x50f0005, struct.pack("<H", q.idx) + bytes(14)); p.save(); p.refresh_npc_quest_icons(); p.send_quest_targets()


def _pay(p, exp=0, dil=0, gives=None):
    from . import items as I
    from .pcdata import money_room
    for i, n in (gives or {}).items():
        for c in I.stacks(i, n): p.give_item({"i": i, "c": c} if c else {"i": i})
    if dil:
        dil = money_room(p.ch, dil); p.ch["money"] = p.ch.get("money", 0) + dil; p.send(0x5030004, struct.pack("<IB", dil, 0) + bytes(11))
    if exp: p.gain_exp(exp)


class Beggar:
    LUCK = (30, 40, 21, 9)                                                  # how likely he takes the 1st, 2nd, .. amount; the rest: 4151 gives the letter for nothing
    """amounts: {dil: (what he says, chat line)}; gift: the item; broke: what he says when you have less than he wants"""
    def __init__(self, gift, amounts, broke): self.gift, self.amounts, self.broke = gift, amounts, broke

    def open(self, p, q): _say(p, q, QD.OFFER)

    def pick(self, p, q, msg):
        if msg == ACCEPT: return _say(p, q, 10010)
        if msg == DECLINE: return _say(p, q, 10020)
        if msg != 10011: return _say(p, q, QD.TURNIN) if msg in [m + 1 for m, _ in self.amounts.values()] else p.release_dialog()
        if not _room(p, [self.gift]): return _note(p, q, QD.LOW_LEVEL) or p.release_dialog()               # 100: the inventory is full
        k = random.choices(range(4), self.LUCK)[0]; d = list(self.amounts)[k] if k < len(self.amounts) else 0; say = 21000
        if d > p.ch.get("money", 0): return _say(p, q, self.broke)
        if d:
            say, line = self.amounts[d]
            p.ch["money"] -= d; p.sync_money()
            if line: _note(p, q, line)
        _pay(p, gives={self.gift: 1}); p.ch["dcoin"] = p.ch.get("dcoin", 0) + 25; _close(p, q); _say(p, q, say)


class Drinking:
    """ticket: the empty bottle that lets one play; small / big: rewards (exp, dil, {item: n}) for 6..10 and for 11 glasses"""
    GOAL, LEAST = 11, 6

    def __init__(self, ticket, small, big, hold): self.ticket, self.small, self.big, self.hold = ticket, small, big, hold      # hold: how likely you stand the 1st, the next five, the last five glasses

    def open(self, p, q):
        a = p.quest_store()["active"].get(str(q.idx))
        _say(p, q, QD.OFFER if not a else 12000 if a["n"] else 11000)

    def pick(self, p, q, msg):
        st = p.quest_store(); a = st["active"].get(str(q.idx))
        if msg == ACCEPT and not a:
            if p.quest_status(q) == "today": return p.quest_not_today(q)
            if not _take(p, self.ticket): return _say(p, q, 17000)
            st["active"][str(q.idx)] = {"n": 0, "counts": {"1": 0}, "npc": getattr(p, "quest_npc", -1)}
            p.send(0x50f0002, struct.pack("<H", q.idx) + bytes(14)); p.save(); return _say(p, q, 11000)
        if msg == DECLINE: return _say(p, q, 10020)
        if not a: return p.release_dialog()
        if msg in (11001, 12001):
            if random.random() >= self.hold[0 if not a["n"] else 1 if a["n"] < self.LEAST else 2]: return _say(p, q, 30000)
            a["n"] += 1; a["counts"]["1"] = a["n"]; p.send(0x50f0003, struct.pack("<HBB", q.idx, 1, a["n"]) + bytes(12)); _note(p, q, 200)
            return self.over(p, q, a) if a["n"] >= self.GOAL else _say(p, q, 12000)
        if msg == 11002: _say(p, q, 35000); return _close(p, q)
        if msg == 30001: return self.over(p, q, a)
        p.release_dialog()

    def over(self, p, q, a):
        n = a["n"]; won = self.big if n >= self.GOAL else self.small if n >= self.LEAST else None
        if won and not _room(p, won[2]): return _note(p, q, QD.LOW_LEVEL) or p.release_dialog()
        _say(p, q, 20000 if won else 21000 if n else 22000)                 # before the quest (and its counter) leaves the journal
        if won:
            if n >= self.GOAL: _note(p, q, 300)
            _pay(p, *won); p.ch["dcoin"] = p.ch.get("dcoin", 0) + 25
        _close(p, q)


class Race:
    """you, he: counter slots; goal; odds: [(how likely, whose, points)] of one Gold Aeries; then"""
    def __init__(self, ticket, you, he, goal, odds, line, won, lost, win, lose, then=None):
        self.ticket, self.you, self.he, self.goal, self.odds, self.line, self.then = ticket, str(you), str(he), goal, odds, line, then
        self.won, self.lost, self.win, self.lose = won, lost, win, lose     # chat lines, then rewards

    def open(self, p, q):
        a = p.quest_store()["active"].get(str(q.idx))
        if not a: return _say(p, q, QD.OFFER)
        c = a["counts"]
        if max(c.values()) < self.goal: return _say(p, q, QD.PROGRESS2)
        good = c[self.you] >= self.goal; pay = self.win if good else self.lose
        if not _room(p, pay[2]): return _note(p, q, QD.LOW_LEVEL) or p.release_dialog()
        _say(p, q, 21000 if good else 20000); _pay(p, *pay); p.ch["dcoin"] = p.ch.get("dcoin", 0) + 25; _close(p, q)

    def pick(self, p, q, msg):
        st = p.quest_store()
        if msg == 21001 and self.then: return p.quest_open({"idx": getattr(p, "quest_npc", -1)}, self.then)      # on to the next challenge
        if msg == DECLINE: return _say(p, q, 10020)
        if msg != ACCEPT or str(q.idx) in st["active"]: return p.release_dialog()
        if p.quest_status(q) == "today": return p.quest_not_today(q)
        if len(st["active"]) >= QD.MAX_ACTIVE: return _say(p, q, QD.TOO_MANY)
        if not _take(p, self.ticket): return _say(p, q, 13000)
        st["active"][str(q.idx)] = {"n": 0, "counts": {"1": 0, "2": 0}, "npc": getattr(p, "quest_npc", -1)}
        p.send(0x50f0002, struct.pack("<H", q.idx) + bytes(14)); p.save(); p.send_quest_targets(); _say(p, q, 10010)

    def score(self, p, q, a):
        c = a["counts"]
        if max(c.values()) >= self.goal: return
        _w, who, n = random.choices(self.odds, [o[0] for o in self.odds])[0]
        if not n: return
        slot = self.you if who == YOU else self.he
        c[slot] = min(self.goal, c[slot] + n); a["n"] = c["1"]
        for s in ("1", "2"): p.send(0x50f0003, struct.pack("<HBB", q.idx, int(s), c[s]) + bytes(12))
        _note(p, q, self.line)
        if c[slot] >= self.goal:
            _note(p, q, self.won if slot == self.you else self.lost)
            p.send(0x50f0004, struct.pack("<HB", q.idx, 1) + bytes(13)); p.send_quest_targets()
        p.save()


WINE, LETTERS, COUPON, SLIP = 3919, (3929, 3930, 3931), 6701, 3945
YOU, HE = 0, 1
GAMES = {
    4151: Beggar(LETTERS[0], {1000: (12000, 0), 5000: (13000, 0), 10000: (14000, 0)}, 16000),
    4186: Beggar(3942, {1000: (12000, 202), 2000: (13000, 203), 5000: (14000, 204), 10000: (15000, 205)}, 16000),
    4141: Drinking(3942, (500000, 0, {3943: 1}), (1000000, 0, {3943: 1, WINE: 1}), (.60, 1.0, .51)),
    4143: Drinking(3943, (500000, 0, {3944: 1, WINE: 1}), (1000000, 0, {3944: 1, COUPON: 1}), (.60, .91, .61)),
    4181: Drinking(3944, (500000, 200000, {WINE: 1}), (1000000, 500000, {COUPON: 1}), (.40, .51, .51)),
    4153: Race(LETTERS[0], 2, 1, 100, [(28.7, HE, 1), (7.5, HE, 5), (7.2, HE, 10), (12.3, YOU, 1), (17.5, YOU, 5), (16.8, YOU, 10), (10, YOU, 0)],
               207, 200, 201, (1000000, 0, {LETTERS[1]: 1}), (10000, 0, {COUPON: 1}), 4155),
    4155: Race(LETTERS[1], 2, 1, 20, [(61, HE, 1), (39, YOU, 1)], 202, 201, 200, (1500000, 0, {LETTERS[2]: 1}), (20000, 0, {SLIP: 1}), 4157),
    4157: Race(LETTERS[2], 1, 2, 5, [(31, YOU, 1), (69, HE, 1)], 202, 201, 200, (2000000, 500000, {COUPON: 5}), (50000, 0, {COUPON: 1, SLIP: 1})),
}
PREY = {5206}                                                               # Gold Aeries


def game(qidx): return GAMES.get(qidx)


def killed(p, idx):
    if idx not in PREY: return
    for k, a in list(p.quest_store()["active"].items()):
        g = GAMES.get(int(k))
        if isinstance(g, Race): g.score(p, QD.quests()[int(k)], a)


def prey(active):
    """Creatures to mark for the races that are running."""
    return PREY if any(isinstance(GAMES.get(int(k)), Race) and max(a["counts"].values()) < GAMES[int(k)].goal for k, a in active.items()) else set()
