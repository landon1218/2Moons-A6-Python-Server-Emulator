"""Quests: NPC dialogs, accept / progress / turn-in, rules (level, class, quest chain, objectives, active cap) and rewards.

Definitions come from the client's data (questdata.py).  Packets (client handlers in 0x76bc10 / 0x770570):

  C->S 0x5050003 talk-menu pick of a JobType 1 entry (JobIndex = quest) -> we open that quest's dialog
  S->C 0x50f0007 {u32 npc, u16 quest, u16 message}: shows one message of the quest's dialog tree with its menus
  S->C 0x50f0006 {u16 quest, u16 message}: prints quest text as green chat notice
  C->S 0x50f0008 {u32 npc, u16 quest, u16 message}: the menu entry the player picked (builder 0x794140)
  S->C 0x50f0002 {u16 quest}: quest started (journal entry + notice)
  S->C 0x50f0003 {u16 quest, u8 counter, u8 value}: objective counter (1="<COUNT1>", 2="<COUNT2>", 3="<COUNT3>")
  S->C 0x50f0004 {u16 quest, u8 state}: 0=in progress, 1=complete ("[Complete]" in quest tree)
  S->C 0x50f0005 {u16 quest}: finished;  0x50f0009 {u16 quest}: finished-quest record (sent at login)
  C->S 0x50f0000 {u16 quest}: give up from the journal -> S->C 0x50f0001 {u16 quest, u8 0}

Character state: ch["quests"] = {
    "active": {str(quest): {"n": primary_count, "counts": {"1": c1, ...}, "npc": offer_npc}},
    "done": [quest, ...],
    "choices": {str(quest): chosen_msg},
}
"""
import logging, struct

from . import questdata as QD

log = logging.getLogger("quests")


_EXCH = None

# Fishing Exam (q=2181): 3 sequential questions -> exact correct answer menu IDs
_QUIZ_2181 = [
    (15000, 15001),  # What is casting? -> 1. The time when you are waiting to catch a fish
    (15010, 15013),  # What don't you need while fishing? -> 3. Return Scroll
    (15020, 15022),  # Right description of controls when you fight? -> 2. Press space bar or left mouse button
]
_QUIZ_2181_ANSWERS = {
    15001: (0, True),  15002: (0, False), 15003: (0, False),
    15011: (1, False), 15012: (1, False), 15013: (1, True),
    15021: (2, False), 15022: (2, True),  15023: (2, False),
}


def exchanges():
    """data/quest_exchanges.json: '[Exchange]' NPC trades the client lists as quests (see _readme there)."""
    global _EXCH
    if _EXCH is None:
        import json, os
        path = os.path.join(os.path.dirname(__file__), "..", "data", "quest_exchanges.json")
        raw = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
        _EXCH = {}
        for k, v in raw.items():
            if k.isdigit():
                if "same_as" in v:
                    v = dict(raw[v["same_as"]], name=v.get("name", ""))
                _EXCH[int(k)] = v
    return _EXCH


def qstate(ch):
    st = ch.get("quests")
    if not isinstance(st, dict) or "active" not in st:
        st = ch["quests"] = {"active": {}, "done": []}
    return st


def _prereq(q, cls=None):
    """Nearest earlier quest of the same chain (or explicit/class cross-chain prereq) that an NPC actually offers."""
    Q = QD.quests()
    if cls is not None and getattr(q, "class_prereq", None):
        cp = q.class_prereq.get(cls)
        if cp and cp in Q:
            return Q[cp]
    if q.extra_prereq and q.extra_prereq in Q:
        return Q[q.extra_prereq]
    p = q.prev
    while p is not None and p in Q and not Q[p].givers:
        p = Q[p].prev
    return Q.get(p) if p is not None else None


_variant_map = None


def _variants(q):
    """Alternative copies of one single-step quest: same title and level, not part of a chain,
    and handed in at a common NPC, plus explicit mutually exclusive groups."""
    global _variant_map
    if _variant_map is None:
        Q = QD.quests()
        groups = {}
        for v in Q.values():
            if v.givers and v.prev is None and v.next is None and v.cls is None:
                groups.setdefault((v.title, v.level), []).append(v)
        _variant_map = {}
        for g in groups.values():
            clusters = []
            for v in g:
                hit = [c for c in clusters if any(set(v.givers) & set(w.givers) for w in c)]
                merged = [v] + [w for c in hit for w in c]
                clusters = [c for c in clusters if c not in hit] + [merged]
            for c in clusters:
                if len(c) > 1 and set.intersection(*(set(v.givers) for v in c)):
                    for v in c:
                        _variant_map[v.idx] = c
        for grp in QD._EXCLUSIVE_GROUPS:
            objs = [Q[i] for i in grp if i in Q]
            if len(objs) > 1:
                for v in objs:
                    _variant_map[v.idx] = objs
    return _variant_map.get(q.idx, [q])


def _obj_count(a, obj):
    """Read current progress for an objective from active-quest dict (backwards-compatible with legacy 'n')."""
    counts = a.get("counts")
    if isinstance(counts, dict) and str(obj.slot) in counts:
        return int(counts[str(obj.slot)])
    if obj.slot == 1:
        return int(a.get("n", 0))
    return 0


def _set_obj_count(a, obj, val):
    counts = a.setdefault("counts", {})
    counts[str(obj.slot)] = int(val)
    if obj.slot == 1:
        a["n"] = int(val)


class QuestMixin:
    MOD_HANDLERS = {0x50f0008: "on_quest_dialog", 0x50f0000: "on_quest_giveup"}

    # ---------- rules ----------
    def _class_ok(self, q):
        if q.cls is None:
            return True
        return self.ch.get("cls", 0) in q.cls

    def _branch_blocked(self, q):
        """Enforce branching choices (e.g. q=121 -> 141 if truth, 151 if lie) and deprecated duplicates."""
        st = qstate(self.ch)
        choices = st.get("choices", {})
        if q.idx == 141 and choices.get("121") == 20002:
            return True
        if q.idx == 151 and choices.get("121") == 20001:
            return True
        # For deprecated Loa intro copies (373, 953, 1493) on Julian, only offer canonical 373
        if q.idx in (953, 1493) and str(q.idx) not in st["active"]:
            return True
        return False

    def _turnin_ok(self, q, npc_idx):
        if npc_idx not in q.turnin_npcs:
            return False
        cls = self.ch.get("cls", 0)
        if q.idx in QD.BRAIKEN_FIRST_ASSIGNMENT:
            return 0 <= cls < len(QD._BRAIKEN_CLASS_MASTER) and npc_idx == QD._BRAIKEN_CLASS_MASTER[cls]
        if q.idx in QD.LOA_FIRST_ASSIGNMENT:
            return 0 <= cls < len(QD._LOA_CLASS_MASTER) and npc_idx == QD._LOA_CLASS_MASTER[cls]
        return True

    def quest_status(self, q):
        st = qstate(self.ch)
        if q.idx in st["done"]:
            return "done"
        if str(q.idx) in st["active"]:
            return "active"
        if not self._class_ok(q) or self._branch_blocked(q):
            return "locked"
        pre = _prereq(q, self.ch.get("cls", 0))
        if pre and pre.idx not in st["done"]:
            return "locked"
        return "available"

    def _objectives_met(self, q, a):
        """True iff EVERY objective of quest q is 100% satisfied."""
        if not q.objectives:
            return True
        bag = None
        for obj in q.objectives:
            if obj.kind == "kill":
                if _obj_count(a, obj) < obj.count:
                    return False
            elif obj.kind == "item":
                if bag is None:
                    bag = self.bag()
                if bag.count(obj.item_id) < obj.count:
                    return False
                if obj.dil and self.ch.get("money", 0) < obj.dil:
                    return False
            elif obj.kind == "quiz":
                if not a.get("quiz_passed"):
                    return False
        return True

    def quest_ready(self, q, npc_idx):
        """Can this active quest be turned in at this NPC right now?"""
        a = qstate(self.ch)["active"].get(str(q.idx))
        if not a:
            return False
        if not self._turnin_ok(q, npc_idx):
            return False
        return self._objectives_met(q, a)

    def quest_visible(self, q, npc_idx):
        """Should this quest's entry be in this NPC's talk menu?"""
        if not self._class_ok(q):
            return False
        if q.is_info:
            return npc_idx in q.offer_npcs
        s = self.quest_status(q)
        if s == "active":
            if q.idx in QD.BRAIKEN_FIRST_ASSIGNMENT or q.idx in QD.LOA_FIRST_ASSIGNMENT:
                return npc_idx in q.offer_npcs or self._turnin_ok(q, npc_idx)
            return npc_idx in q.givers
        if self._branch_blocked(q):
            return False
        sib = _variants(q)
        if s == "available" and len(sib) > 1:
            st = qstate(self.ch)
            if any(v.idx in st["done"] or str(v.idx) in st["active"] for v in sib if v is not q):
                return False
            if all(npc_idx in v.givers for v in sib) and npc_idx not in q.offer_npcs:
                return False
        pre = _prereq(q, self.ch.get("cls", 0))
        if s == "locked":
            # Never show a quest before its prerequisite is completed!
            # Only fallback if the prerequisite's turn-in NPC does not list `pre` in its own npc.csv jobs (e.g. q=207->208 on Agatha).
            return bool(pre and npc_idx not in pre.givers and self.quest_status(pre) == "active" and self.quest_ready(pre, npc_idx))
        if s != "available":
            return False
        if npc_idx not in q.offer_npcs:
            return False
        return self.ch["level"] >= q.level - 5

    # ---------- counter / progress packet helpers ----------
    def _send_quest_counters(self, q, a):
        """Send 0x50f0003 for every objective slot (1=<COUNT1>, 2=<COUNT2>, 3=<COUNT3>)
        and 0x50f0004 state=1 when all objectives are complete."""
        if not q.objectives:
            return
        bag = None
        for obj in q.objectives:
            if obj.kind == "item":
                if bag is None:
                    bag = self.bag()
                val = min(obj.count, bag.count(obj.item_id))
                _set_obj_count(a, obj, val)
            else:
                val = _obj_count(a, obj)
            self.send(0x50f0003, struct.pack("<HBB", q.idx, obj.slot, min(255, val)) + bytes(12))
        if self._objectives_met(q, a):
            self.send(0x50f0004, struct.pack("<HB", q.idx, 1) + bytes(13))

    def _notify_objective(self, q, obj, cur, all_done=False):
        """Notify the player on-screen / in green system chat (S->C 0x50f0006, client 0x76bc10 -> 0x764810)
        whenever a quest objective updates or completes. Must be sent AFTER 0x50f0003 so <COUNT1..3> is current."""
        if cur >= obj.count:
            if obj.progress_code is not None:
                self.send(0x50f0006, struct.pack("<HH", q.idx, obj.progress_code) + bytes(12))
            if obj.done_code is not None:
                self.send(0x50f0006, struct.pack("<HH", q.idx, obj.done_code) + bytes(12))
            elif obj.progress_code is None:
                self.sys_msg("[%s] %s complete (%d/%d)." % (q.title, obj.name or "Objective", cur, obj.count))
            if all_done and q.complete_code is not None:
                self.send(0x50f0006, struct.pack("<HH", q.idx, q.complete_code) + bytes(12))
        else:
            if obj.progress_code is not None:
                self.send(0x50f0006, struct.pack("<HH", q.idx, obj.progress_code) + bytes(12))
            else:
                self.sys_msg("[%s] %s: %d/%d" % (q.title, obj.name or "Objective", cur, obj.count))

    def quest_sync_items(self):
        """Refresh counters for any active item-collection quests (called on item pickup/bag change)."""
        if not self.ch:
            return
        st = qstate(self.ch)
        Q = QD.quests()
        bag = None
        for k, a in st["active"].items():
            q = Q.get(int(k))
            if not q or not any(o.kind == "item" for o in q.objectives):
                continue
            if bag is None:
                bag = self.bag()
            increased = []
            for obj in q.objectives:
                if obj.kind == "item":
                    prev = _obj_count(a, obj)
                    val = min(obj.count, bag.count(obj.item_id))
                    _set_obj_count(a, obj, val)
                    self.send(0x50f0003, struct.pack("<HBB", q.idx, obj.slot, min(255, val)) + bytes(12))
                    if val > prev:
                        increased.append((obj, val))
                else:
                    val = _obj_count(a, obj)
                    self.send(0x50f0003, struct.pack("<HBB", q.idx, obj.slot, min(255, val)) + bytes(12))
            all_done = self._objectives_met(q, a)
            if all_done:
                self.send(0x50f0004, struct.pack("<HB", q.idx, 1) + bytes(13))
            for obj, val in increased:
                self._notify_objective(q, obj, val, all_done=all_done)
        self.send_quest_targets()

    # ---------- dialog ----------
    def quest_say(self, q, msg):
        """Show one dialog message.  0x50f0007 {u32 npc oid, u16 quest, u16 message} (client 0x76c340) opens
        the NPC conversation window with the text and its menus and switches the client to Talk State.
        0x50f0006 {u16 quest, u16 message} (0x76bc10) only prints the text as a green chat notice."""
        if msg is None:
            return
        oid = getattr(self, "quest_npc_oid", 0)
        if oid:
            self.send(0x50f0007, struct.pack("<IHH", oid, q.idx, msg) + bytes(8))
        else:
            self.send(0x50f0006, struct.pack("<HH", q.idx, msg) + bytes(12))

    def quest_open(self, npc, qidx):
        """Talk-menu pick of a quest entry: pick the message that fits the player's state."""
        Q = QD.quests()
        q = Q.get(qidx)
        if not q:
            log.info("quest %d has no dialog data", qidx)
            return
        ni = npc["idx"] if npc else -1
        if npc and npc.get("oid"):
            self.quest_npc_oid = npc["oid"]
        ex = exchanges().get(qidx)
        if ex:
            self.quest_npc = ni
            low = self.ch["level"] < ex.get("level", 0)
            return self.quest_say(q, ex.get("low_level") if low else ex.get("offer", QD.OFFER))
        if q.is_info:
            self.quest_npc = ni
            return self.quest_say(q, q.msg(QD.OFFER, QD.PROGRESS, QD.PROGRESS2))
        s = self.quest_status(q)
        pre = _prereq(q, self.ch.get("cls", 0))
        if s == "locked" and pre and self.quest_status(pre) == "active" and self.quest_ready(pre, ni):
            q, s = pre, "active"                     # finishing the previous step at this NPC
        st = qstate(self.ch)
        if s == "active":
            a = st["active"].get(str(q.idx))
            if a and any(o.kind == "item" for o in q.objectives):
                self._send_quest_counters(q, a)
        if s == "done":
            msg = q.msg(QD.DONE, QD.PROGRESS)
        elif s == "active":
            msg = q.msg(QD.TURNIN) if self.quest_ready(q, ni) else q.msg(QD.PROGRESS2, QD.PROGRESS)
        elif s == "locked":
            msg = q.msg(QD.LOW_LEVEL2, QD.LOW_LEVEL)
        elif self.ch["level"] < q.level:
            msg = q.msg(QD.LOW_LEVEL2, QD.LOW_LEVEL, QD.PROGRESS)
        elif len(st["active"]) >= QD.MAX_ACTIVE:
            msg = q.msg(QD.TOO_MANY)
        elif ni >= 0 and ni not in q.offer_npcs:
            msg = q.msg(QD.PROGRESS2, QD.PROGRESS)
        else:
            msg = q.msg(QD.OFFER)
        log.info("%s quest %d (%s) at npc %s: %s -> msg %s", self.ch["name"], q.idx, q.title, ni, s, msg)
        self.quest_npc = ni
        if npc and npc.get("oid"):
            self.quest_npc_oid = npc["oid"]
        self.quest_say(q, msg)

    def _handle_info_dialog(self, q, msg):
        """Navigate pure info/advice/guide dialogs (Master's Advice, How to play 2Moons, etc.) without accepting."""
        if q.parent in QD._UNLINK_PARENTS:
            lv = self.ch.get("level", 1)
            if msg == 10001:
                pick = 11000 if lv < 5 else (11100 if lv < 10 else (11200 if lv < 20 else 11300))
                return self.quest_say(q, q.msg(pick, 11000))
            if msg == 10002:
                pick = 12000 if lv < 5 else (13000 if lv < 7 else (15000 if lv < 12 else 16000))
                return self.quest_say(q, q.msg(pick, 12000))
            if msg in (11001, 11101, 11201, 11301, 12002, 13002, 13102, 14002, 15002, 16002, 17002, 18002, 19001):
                return self.quest_say(q, q.msg(QD.OFFER))
            if msg == 13001:
                return self.quest_say(q, q.msg(13100, 20000))
            if msg in (12001, 13101, 14001, 15001, 16001, 17001, 18001,
                       11002, 11102, 11202, 11302, 12003, 13003, 19002):
                return self.quest_say(q, q.msg(20000))
        if msg in q.dialog and q.dialog[msg][1]:
            return self.quest_say(q, msg)
        self.release_dialog()

    def _handle_quiz_2181(self, q, msg, a):
        """Interactive 3-question Fishing Exam (q=2181): require 3 correct answers in a row."""
        if msg == 10011:
            a["quiz_step"] = 0
            a["quiz_passed"] = False
            _set_obj_count(a, q.objectives[0], 0)
            self._send_quest_counters(q, a)
            return self.quest_say(q, _QUIZ_2181[0][0])
        if msg in _QUIZ_2181_ANSWERS:
            step, correct = _QUIZ_2181_ANSWERS[msg]
            if not correct:
                a["quiz_step"] = 0
                a["quiz_passed"] = False
                _set_obj_count(a, q.objectives[0], 0)
                self._send_quest_counters(q, a)
                self.save()
                return self.quest_say(q, q.msg(19000))
            nxt = step + 1
            _set_obj_count(a, q.objectives[0], nxt)
            if nxt >= len(_QUIZ_2181):
                a["quiz_passed"] = True
                self._send_quest_counters(q, a)
                self.save()
                return self.quest_say(q, q.msg(QD.TURNIN))
            a["quiz_step"] = nxt
            self._send_quest_counters(q, a)
            self.save()
            return self.quest_say(q, _QUIZ_2181[nxt][0])
        return None

    async def on_quest_dialog(self, p, f8):
        if not self.ch:
            return
        _npc, qidx, msg = struct.unpack_from("<IHH", p, 0)
        if _npc:
            self.quest_npc_oid = _npc
        q = QD.quests().get(qidx)
        if not q:
            return
        ni = getattr(self, "quest_npc", -1)
        log.info("%s quest %d dialog pick %d", self.ch["name"], qidx, msg)
        if qidx in exchanges():
            return self.exchange_pick(q, exchanges()[qidx], msg)
        if q.is_info:
            return self._handle_info_dialog(q, msg)
        st = qstate(self.ch)
        if msg == QD.ACCEPT:
            if (self.quest_status(q) != "available"
                    or self.ch["level"] < q.level
                    or (ni >= 0 and ni not in q.offer_npcs)):
                return self.quest_open(None if ni < 0 else {"idx": ni}, qidx)
            if len(st["active"]) >= QD.MAX_ACTIVE:
                return self.quest_say(q, q.msg(QD.TOO_MANY))
            counts = {str(o.slot): 0 for o in q.objectives}
            a = st["active"][str(q.idx)] = {"n": 0, "counts": counts, "npc": ni}
            self.send(0x50f0002, struct.pack("<H", q.idx) + bytes(14))
            self._send_quest_counters(q, a)
            self.save()
            self.send_quest_targets()
            log.info("%s accepted quest %d %s", self.ch["name"], q.idx, q.title)
            self.quest_say(q, q.msg(QD.ACCEPTED))
        elif msg == QD.DECLINE:
            self.quest_say(q, q.msg(QD.DECLINED))
        elif q.idx == 2181 and self.quest_status(q) == "active" and (msg == 10011 or msg in _QUIZ_2181_ANSWERS):
            self._handle_quiz_2181(q, msg, st["active"][str(q.idx)])
        elif msg in q.decline_turnin:
            if hasattr(self, "release_dialog"):
                self.release_dialog()
        elif (msg == QD.CLAIM
              or (q.idx == 121 and msg == 20002)
              or (QD.TURNIN in q.dialog and msg in q.dialog[QD.TURNIN][1])):
            if self.quest_status(q) == "active" and self.quest_ready(q, ni):
                if q.idx == 121:
                    st.setdefault("choices", {})["121"] = msg
                self.quest_finish(q, choice_msg=msg)
            elif self.quest_status(q) == "active":
                log.info("%s quest %d claim refused (objectives unmet or wrong npc %s)", self.ch["name"], q.idx, ni)
                self.quest_say(q, q.msg(QD.PROGRESS2, QD.PROGRESS))
        elif msg in q.dialog and q.dialog[msg][1]:
            self.quest_say(q, msg)                  # a branch with its own menu
        elif hasattr(self, "release_dialog"):
            self.release_dialog()

    def exchange_pick(self, q, ex, msg):
        """A menu pick inside an '[Exchange]' dialog: trade, decline, or open the picked branch."""
        from . import items as I
        if self.ch["level"] < ex.get("level", 0):
            return self.quest_say(q, ex.get("low_level"))
        opt = ex.get("options", {}).get(str(msg))
        if opt is None:
            dec = ex.get("decline", {}).get(str(msg))
            if dec:
                return self.quest_say(q, dec)
            if msg in q.dialog:
                # Menu-choice nodes like 11001 ("Equus Upgrade") point to their single child dialog (11100 confirm text)
                children = q.dialog[msg][1]
                if len(children) == 1 and children[0] in q.dialog and q.dialog[children[0]][1]:
                    return self.quest_say(q, children[0])
                return self.quest_say(q, msg)        # a branch ("Equus Upgrade" -> its confirm text)
            if hasattr(self, "release_dialog"):
                return self.release_dialog()
            return
        bag = self.bag()
        need = {int(k): v for k, v in opt.get("need", {}).items()}
        anyof = [i for i in opt.get("need_any", []) if bag.count(i)]
        if any(bag.count(i) < n for i, n in need.items()) or (opt.get("need_any") and not anyof):
            return self.quest_say(q, opt.get("lack"))
        give = [I.norm({"i": int(k), "c": v if I.max_stack({"i": int(k)}) > 1 else None})
                for k, v in opt.get("give", {}).items()]
        import copy
        snapshot = copy.deepcopy(self.ch["bag"])
        for i, n in need.items():
            bag.take(i, n)
        if anyof:
            bag.take(anyof[0], 1)
        if not all(bag.free_spot(I.new_item(it["i"])) is not None for it in give):
            self.ch["bag"] = snapshot                # no room for the reward: keep the price
            return self.quest_say(q, opt.get("full"))
        # the client does not remove quest prices by itself: 0x5000005 takes them out of its bag
        for i, n in need.items():
            self.send(0x5000005, struct.pack("<HHI", i, 0, n) + bytes(8))
        if anyof:
            self.send(0x5000005, struct.pack("<HHI", anyof[0], 0, 1) + bytes(8))
        for it in give:
            self.give_item(it)
        if opt.get("exp_pct"):
            from .gamedata import data
            self.gain_exp(int(data().exp_next.get(self.ch["level"], 0) * opt["exp_pct"] / 100))
        self.save()
        log.info("%s exchange %d (%s) option %d done: -%s +%s", self.ch["name"], q.idx, ex.get("name"), msg,
                 need, [g["i"] for g in give])
        if opt.get("notice"):
            self.send(0x50f0006, struct.pack("<HH", q.idx, opt["notice"]) + bytes(12))   # green chat line
        if opt.get("ok"):
            self.quest_say(q, opt["ok"])
        else:
            self.release_dialog()

    async def on_quest_giveup(self, p, f8):
        if not self.ch:
            return
        qidx = struct.unpack_from("<H", p, 0)[0]
        if qstate(self.ch)["active"].pop(str(qidx), None) is not None:
            self.save()
            log.info("%s gave up quest %d", self.ch["name"], qidx)
        self.send(0x50f0001, struct.pack("<HB", qidx, 0) + bytes(13))
        self.send_quest_targets()

    # ---------- progress ----------
    def quest_kill(self, m):
        st = qstate(self.ch)
        Q = QD.quests()
        dirty = False
        for k, a in st["active"].items():
            q = Q.get(int(k))
            if not q or not q.objectives:
                continue
            updated = []
            for obj in q.objectives:
                if obj.kind == "kill" and m.idx in obj.mobs:
                    cur = _obj_count(a, obj)
                    if cur < obj.count:
                        cur += 1
                        _set_obj_count(a, obj, cur)
                        self.send(0x50f0003, struct.pack("<HBB", q.idx, obj.slot, min(255, cur)) + bytes(12))
                        updated.append((obj, cur))
                        dirty = True
            if updated:
                all_done = self._objectives_met(q, a)
                if all_done:
                    self.send(0x50f0004, struct.pack("<HB", q.idx, 1) + bytes(13))
                    log.info("%s quest %d objective complete", self.ch["name"], q.idx)
                for obj, cur in updated:
                    self._notify_objective(q, obj, cur, all_done=all_done)
        if dirty:
            self.save()
            self.send_quest_targets()

    def quest_rewards(self, q, choice_msg=None):
        from .gamedata import data
        lv = max(1, min(self.ch["level"], q.level))
        need = data().exp_next.get(lv, 1000)
        exp = q.reward_exp if getattr(q, "reward_exp", None) is not None else int(need * (0.12 if q.objectives else 0.05))
        dil = q.reward_dil if getattr(q, "reward_dil", None) is not None else 150 * q.level
        items = list(q.reward_items)
        cls = self.ch.get("cls", 0)
        for iid in getattr(q, "class_rewards", {}).get(cls, ()):
            if iid not in items:
                items.append(iid)
        choices = getattr(q, "choice_rewards", {})
        if choice_msg is not None and choice_msg in choices:
            for iid in choices[choice_msg]:
                if iid not in items:
                    items.append(iid)
        return exp, dil, items

    def refresh_npc_quest_icons(self):
        """Push fresh S->C 0x5050006 quest-icon flags for nearby NPCs so newly unlocked quests appear immediately."""
        srv = getattr(self, "server", None)
        if not srv or not self.ch:
            return
        mp = srv.maps.get(self.ch.get("map"))
        if not mp:
            return
        for oid, n in mp.npcs.items():
            if oid in getattr(self, "known_npc", ()) or oid == getattr(self, "quest_npc_oid", 0):
                has_q = 1 if self.npc_has_quest(n["idx"]) else 0
                self.send(0x5050006, struct.pack("<II", oid, has_q) + bytes(12))

    def quest_finish(self, q, choice_msg=None):
        exp, dil, items = self.quest_rewards(q, choice_msg=choice_msg)
        from . import items as I
        if items and not all(self.has_room_for(I.norm({"i": i})) for i in items):
            return self.quest_say(q, q.msg(QD.BAG_FULL, 1))
        # Consume required quest items / DIL if any
        item_objs = [o for o in q.objectives if o.kind == "item"]
        if item_objs:
            bag = self.bag()
            for obj in item_objs:
                if bag.count(obj.item_id) < obj.count or (obj.dil and self.ch.get("money", 0) < obj.dil):
                    return self.quest_say(q, q.msg(QD.PROGRESS2, QD.PROGRESS))
            for obj in item_objs:
                bag.take(obj.item_id, obj.count)
                self.send(0x5000005, struct.pack("<HHI", obj.item_id, 0, obj.count) + bytes(8))
                if obj.dil:
                    self.ch["money"] = max(0, self.ch.get("money", 0) - obj.dil)
        st = qstate(self.ch)
        st["active"].pop(str(q.idx), None)
        if q.idx not in st["done"]:
            st["done"].append(q.idx)
        self.send(0x50f0005, struct.pack("<H", q.idx) + bytes(14))
        ch = self.ch
        from .pcdata import money_room
        dil = money_room(ch, dil)
        ch["money"] = ch.get("money", 0) + dil
        ch["dcoin"] = ch.get("dcoin", 0) + int(getattr(q, "reward_dcoin", 25))  # server-configured D-coins (default 25)
        for i in items:
            self.give_item({"i": i})
        # SA_Pick_Money (0x5030004 {u32 amount, u8 0}): the client adds the DIL and prints the notice
        self.send(0x5030004, struct.pack("<IB", dil, 0) + bytes(11))
        self.gain_exp(exp)
        self.save()
        self.refresh_npc_quest_icons()
        self.send_quest_targets()
        log.info("%s finished quest %d %s (choice=%s): +%d exp +%d dil items %s",
                 ch["name"], q.idx, q.title, choice_msg, exp, dil, items)
        if 21000 in q.dialog:
            self.quest_say(q, 21000)
        elif hasattr(self, "release_dialog"):
            self.release_dialog()

    def has_room_for(self, it):
        try:
            return self.bag().free_spot(it) is not None
        except Exception:
            return True

    def send_quest_state(self):
        """After world entry: push active quest-target mob ids for overhead [!] QUEST markers.
        Active/finished quests themselves are loaded silently during LOCK via 0x2040011/0x2040012
        (sending 0x50f0002 post-login popped open the Quest window on every login)."""
        st = qstate(self.ch)
        Q = QD.quests()
        for k in [k for k in st["active"] if int(k) in exchanges() or (int(k) in Q and Q[int(k)].is_info)]:
            st["active"].pop(k)
        self.send_quest_targets(force=True)

    def active_quest_target_mobs(self):
        """Sorted list of unique monster indices still needed by this player's incomplete quests."""
        if not self.ch:
            return []
        st = qstate(self.ch)
        Q = QD.quests()
        mobs = set()
        bag = None
        for k, a in st["active"].items():
            q = Q.get(int(k))
            if not q or not q.objectives:
                continue
            for obj in q.objectives:
                if not obj.mobs:
                    continue
                if obj.kind == "kill":
                    if _obj_count(a, obj) < obj.count:
                        mobs.update(obj.mobs)
                elif obj.kind == "item":
                    if bag is None:
                        bag = self.bag()
                    if bag.count(obj.item_id) < obj.count:
                        mobs.update(obj.mobs)
        return sorted(m for m in mobs if 0 < m <= 0xFFFF)[:30]

    def send_quest_targets(self, force=False):
        """Send active quest-target monster indices to client (re/patches/nameplate_mods.py, Mod 9).
        Uses tagged 0x5090004: +0 u32 0, +4 u32 'QSTM', +8 u8 count, +9 u8 0, +10 count x u16 mon_idx."""
        if not self.ch:
            return
        mobs = self.active_quest_target_mobs()
        if not force and mobs == getattr(self, "_last_quest_targets", None):
            return
        self._last_quest_targets = mobs
        body = struct.pack("<IIBB", 0, 0x4D545351, len(mobs), 0)
        body += b"".join(struct.pack("<H", m) for m in mobs)
        if len(body) < 16:
            body = body.ljust(16, b"\0")
        self.send(0x5090004, body)

    def npc_has_quest(self, npc_idx):
        from .gamedata import data
        for jt, ji in data().npc_jobs(npc_idx)["jobs"]:
            q = QD.quests().get(ji) if jt == 1 else None
            if q and self.quest_visible(q, npc_idx):
                return True
        return False
