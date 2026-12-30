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
    "daily": {str(quest): "YYYY-MM-DD"},          # quests that can be done once a day: the last day
    "choices": {str(quest): chosen_msg},
}
"""
import logging, random, struct, time

from . import commissions, dailies, questdata as QD, specialshop, square
from . import queststeps as QT
from .tracker import TrackerMixin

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


def today():
    return time.strftime("%Y-%m-%d")


def was_done(st, idx):
    """Finished at least once (daily quests never enter "done")."""
    return idx in st["done"] or str(idx) in st.get("daily", ())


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


NOTICE = 100                                             # lines in the Quest Notice Window


class QuestMixin(TrackerMixin):
    MOD_HANDLERS = {0x50f0008: "on_quest_dialog", 0x50f0000: "on_quest_giveup", 0x5250001: "on_commission_pick", 0x5250003: "on_commission_close"}

    async def on_commission_pick(self, p, f8):
        if self.ch: commissions.picked(self, *struct.unpack_from("<IH", p, 0))

    async def on_commission_close(self, p, f8):
        self.send(0x5250004, bytes(16)); self.release_dialog()

    # ---------- rules ----------
    def quest_store(self): return qstate(self.ch)
    def quest_day(self): return today()

    def quest_not_today(self, q):
        self.release_dialog()
        if q.has_text(QD.TODAY):
            return self.send(0x50f0006, struct.pack("<HH", q.idx, QD.TODAY) + bytes(12))
        return self.sys_msg("You already performed this quest today. Please come back tomorrow.")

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
            return npc_idx == QD._BRAIKEN_CLASS_MASTER.get(cls)
        if q.idx in QD.LOA_FIRST_ASSIGNMENT:
            return npc_idx == QD._LOA_CLASS_MASTER.get(cls)
        return True

    def _turnin_page(self, q):
        """Which turn-in message page to show for quest q (First Assignment has one page per class)."""
        if q.idx in QD.BRAIKEN_FIRST_ASSIGNMENT or q.idx in QD.LOA_FIRST_ASSIGNMENT:
            p = QD.FIRST_ASSIGNMENT_PAGE.get(self.ch.get("cls", 0), QD.TURNIN)
            if q.has_text(p):
                return p
        return q.msg(q.turnin_msg)

    def quest_status(self, q):
        st = qstate(self.ch)
        if q.idx in st["done"] and not q.daily:
            return "done"
        if str(q.idx) in st["active"]:
            return "active"
        if q.daily and st.get("daily", {}).get(str(q.idx)) == today():
            return "today"
        if not self._class_ok(q) or self._branch_blocked(q):
            return "locked"
        pre = _prereq(q, self.ch.get("cls", 0))
        if pre and not was_done(st, pre.idx):
            return "locked"
        if QT.has(q) and not QT.is_open(self, q):
            return "locked"
        return "available"

    def _objectives_met(self, q, a):
        """True iff EVERY objective of quest q is 100% satisfied."""
        if not q.objectives or QT.told(self, q):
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
        if QT.has(q):
            return QT.ready(self, q, npc_idx)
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
        if s not in ("available", "today"):           # done today: the NPC says so when asked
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
        self.tracker_sync()

    def _notify_objective(self, q, obj, cur, all_done=False):
        """Notify the player on-screen / in green system chat (S->C 0x50f0006, client 0x76bc10 -> 0x764810)
        whenever a quest objective updates or completes. Must be sent AFTER 0x50f0003 so <COUNT1..3> is current."""
        has_prog = obj.progress_code is not None and q.has_text(obj.progress_code)
        has_done = obj.done_code is not None and q.has_text(obj.done_code)
        if cur >= obj.count:
            if has_prog:
                self.send(0x50f0006, struct.pack("<HH", q.idx, obj.progress_code) + bytes(12))
            if has_done:
                self.send(0x50f0006, struct.pack("<HH", q.idx, obj.done_code) + bytes(12))
            elif not has_prog:
                self.sys_msg("%s: %s complete (%d/%d)." % (q.title, obj.name or "Objective", cur, obj.count))
            if all_done and q.complete_code is not None and q.has_text(q.complete_code):
                self.send(0x50f0006, struct.pack("<HH", q.idx, q.complete_code) + bytes(12))
        else:
            if has_prog:
                self.send(0x50f0006, struct.pack("<HH", q.idx, obj.progress_code) + bytes(12))
            else:
                self.sys_msg("%s: %s %d/%d" % (q.title, obj.name or "Objective", cur, obj.count))

    def quest_sync_items(self):
        """Refresh counters for any active item-collection quests (called on item pickup/bag change)."""
        if not self.ch:
            return
        st = qstate(self.ch)
        Q = QD.quests()
        bag = None
        full = []
        any_changed = False
        for k, a in st["active"].items():
            q = Q.get(int(k))
            if not q or not any(o.kind == "item" for o in q.objectives):
                continue
            if bag is None:
                bag = self.bag()
            was_done_before = self._objectives_met(q, a)
            changed = False
            increased = []
            for obj in q.objectives:
                if obj.kind == "item":
                    prev = _obj_count(a, obj)
                    val = min(obj.count, bag.count(obj.item_id))
                    if val != prev:
                        changed = True
                        any_changed = True
                        _set_obj_count(a, obj, val)
                        if val > prev:
                            increased.append((obj, val))
            if not changed:
                continue
            for obj in q.objectives:
                val = _obj_count(a, obj)
                self.send(0x50f0003, struct.pack("<HBB", q.idx, obj.slot, min(255, val)) + bytes(12))
            all_done = self._objectives_met(q, a)
            if all_done:
                self.send(0x50f0004, struct.pack("<HB", q.idx, 1) + bytes(13))
            elif was_done_before:
                self.send(0x50f0004, struct.pack("<HB", q.idx, 0) + bytes(13))
            for obj, val in increased:
                self._notify_objective(q, obj, val, all_done=all_done)
                if val == obj.count and QT.has(q):
                    full.append((q, obj.slot))
        if any_changed:
            self.save()
        self.send_quest_targets()
        for q, slot in full:
            QT.filled(self, q, slot)

    # ---------- dialog ----------
    def quest_say(self, q, msg, fallback=None):
        """Show one dialog message.  0x50f0007 {u32 npc oid, u16 quest, u16 message} (client 0x76c340) opens
        the NPC conversation window with the text and its menus and switches the client to Talk State.
        0x50f0006 {u16 quest, u16 message} (0x76bc10) only prints the text as a green chat notice."""
        if msg is None:
            if fallback:
                self.sys_msg(fallback)
            if hasattr(self, "release_dialog"):
                self.release_dialog()
            return
        msg = self.own_page(q, msg)
        if not q.has_text(msg):
            log.warning("quest %d (%s) msg %s has no client string; suppressing numeric dialog", q.idx, q.title, msg)
            if fallback:
                self.sys_msg(fallback)
            if hasattr(self, "release_dialog"):
                self.release_dialog()
            return
        self.quest_shown = (q.idx, msg)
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
            if low and not ex.get("low_level"):
                self.release_dialog()
                return self.sys_msg("%s is for level %d and up." % (q.title, ex["level"]))
            return self.quest_say(q, ex.get("low_level") if low else self._exchange_page(ex, "offer", ex.get("offer", QD.OFFER)))
        told = QT.says(self, q, ni) if QT.has(q) else None
        if QT.has(q) and ni >= 0 and not told and (q.is_info or QT.free(q)):      # the script has no word for this character (prison: still points to sit out; wings: never had any)
            QT.do(self, q, QT.row(self, q, ni, 0) or (), skip=("warp",)); self.release_dialog()
            return self.sys_msg("%s is not for you at the moment." % q.title)
        if q.is_info:
            self.quest_npc = ni
            if QT.has(q) and QT.too_low(self, q) is not None:
                return self.quest_too_low(q)
            return self.quest_say(*(told or (q, q.msg(QD.OFFER, QD.PROGRESS, QD.PROGRESS2))))
        s = self.quest_status(q)
        pre = _prereq(q, self.ch.get("cls", 0))
        if s == "locked" and pre and self.quest_status(pre) == "active" and self.quest_ready(pre, ni):
            q, s = pre, "active"                     # finishing the previous step at this NPC
        st = qstate(self.ch)
        if s == "active":
            a = st["active"].get(str(q.idx))
            if a and any(o.kind == "item" for o in q.objectives):
                self._send_quest_counters(q, a)
        if s == "today":
            return self.quest_not_today(q)
        fallback = None
        if s == "done":
            msg = q.msg(QD.DONE)
            fallback = "%s: You have already completed this quest." % q.title
        elif s == "active":
            if self.quest_ready(q, ni):
                msg = self._turnin_page(q)
                fallback = "%s: Ready to turn in." % q.title
            else:
                msg = q.progress_msg if q.progress_msg is not None else q.msg(QD.PROGRESS2, QD.PROGRESS)
                fallback = "%s: This quest is still in progress." % q.title
        elif s == "locked":
            msg = q.low_level_msg if self.ch["level"] < q.level else None
            fallback = "%s: Requires Level %d." % (q.title, q.level) if self.ch["level"] < q.level else "%s: Complete the previous quest first." % q.title
        elif self.ch["level"] < q.level:
            msg = q.low_level_msg if q.low_level_msg is not None else q.msg(QD.LOW_LEVEL, QD.LOW_LEVEL2, QD.PROGRESS)
            fallback = "%s: Requires Level %d." % (q.title, q.level)
        elif len(st["active"]) >= QD.MAX_ACTIVE:
            msg = q.msg(QD.TOO_MANY)
            fallback = "Maximum number of active quests (20) reached."
        elif ni >= 0 and ni not in q.offer_npcs:
            msg = q.progress_msg if q.progress_msg is not None else q.msg(QD.PROGRESS2, QD.PROGRESS)
            fallback = "%s: Speak with the quest giver to begin this quest." % q.title
        else:
            msg = q.msg(QD.OFFER)
        if told and (s == "active" or s == "available" and msg == QD.OFFER):
            self.quest_npc = ni                          # what the original script lets this person say at this point
            log.info("%s quest %d (%s) at npc %s: %s -> %d:%d (script)", self.ch["name"], q.idx, q.title, ni, s, told[0].idx, told[1])
            if s == "active":
                QT.do(self, q, QT.row(self, q, ni, 0), skip=("say", "warp"))
            return self.quest_say(*told)
        if dailies.game(qidx) and s in ("active", "available") and self.ch["level"] >= q.level:
            self.quest_npc = ni
            return dailies.game(qidx).open(self, q)
        log.info("%s quest %d (%s) at npc %s: %s -> msg %s", self.ch["name"], q.idx, q.title, ni, s, msg)
        self.quest_npc = ni
        if npc and npc.get("oid"):
            self.quest_npc_oid = npc["oid"]
        if msg is None and ni >= 0 and self.quest_without_words(q, s, ni):
            return
        self.quest_say(q, msg, fallback=fallback or "%s: Come back later." % q.title)

    def quest_without_words(self, q, s, npc):
        """The page that offers a quest or takes it back has no text: it is taken or handed in right away, so that a text that is missing
        never stops a quest.  Should not happen: questdata names the file that is missing when the server starts."""
        ready = s == "active" and self.quest_ready(q, npc)
        if not (ready or s == "available" and npc in q.offer_npcs and self.ch["level"] >= q.level and len(qstate(self.ch)["active"]) < QD.MAX_ACTIVE):
            return False
        log.error("quest %d (%s) has no text for this page: %s without a dialog", q.idx, q.title, "handed in" if ready else "taken")
        if ready:
            pick = self.quest_choice(q); self.quest_finish(q, choice_msg=sorted(pick[1])[0] if pick else QD.CLAIM)
        else:
            self.quest_take(q, npc)
        done = str(q.idx) not in qstate(self.ch)["active"] if ready else str(q.idx) in qstate(self.ch)["active"]
        if done: self.sys_msg("%s: %s." % (q.title, "Quest complete" if ready else "Quest accepted"))
        self.release_dialog()
        return True

    def quest_take(self, q, npc):
        """The quest goes into the journal."""
        a = qstate(self.ch)["active"][str(q.idx)] = {"n": 0, "counts": {str(o.slot): 0 for o in q.objectives}, "npc": npc}
        self.send(0x50f0002, struct.pack("<H", q.idx) + bytes(14))
        self._send_quest_counters(q, a)
        self.save()
        self.send_quest_targets()
        log.info("%s accepted quest %d %s", self.ch["name"], q.idx, q.title)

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
        if q.follow(msg): return self.quest_say(q, q.follow(msg))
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
        if qidx in square.COMMANDERS:
            return square.commander(self, q, msg)
        if QT.has(q):
            if not QT.may_answer(self, q, msg):           # an answer to a page that is not open (any more)
                return self.quest_open({"idx": ni}, qidx) if ni >= 0 else self.release_dialog()
            if self.quest_step(q, ni, msg):
                return
        if q.is_info:
            return self._handle_info_dialog(q, msg)
        if q.commission:
            return commissions.answered(self, q, msg)
        if dailies.game(qidx):
            if self.quest_status(q) in ("active", "available", "today") and self.ch["level"] >= q.level and (ni < 0 or ni in q.givers):
                return dailies.game(qidx).pick(self, q, msg)
            return self.release_dialog()
        st = qstate(self.ch)
        if msg == QD.ACCEPT:
            if (self.quest_status(q) != "available"
                    or self.ch["level"] < q.level
                    or (ni >= 0 and ni not in q.offer_npcs)):
                return self.quest_open(None if ni < 0 else {"idx": ni}, qidx)
            if len(st["active"]) >= QD.MAX_ACTIVE:
                return self.quest_say(q, q.msg(QD.TOO_MANY))
            self.quest_take(q, ni)
            self.quest_say(q, q.msg(QD.ACCEPTED, q.follow(QD.ACCEPT), *([10100] if q.turnin_msg != QD.TURNIN else [])))
        elif msg == QD.DECLINE:
            self.quest_say(q, q.msg(QD.DECLINED, *([10200] if q.turnin_msg != QD.TURNIN else [])))
        elif q.idx == 2181 and self.quest_status(q) == "active" and (msg == 10011 or msg in _QUIZ_2181_ANSWERS):
            self._handle_quiz_2181(q, msg, st["active"][str(q.idx)])
        elif msg in q.decline_turnin:
            if hasattr(self, "release_dialog"):
                self.release_dialog()
        elif (msg == QD.CLAIM
              or (q.idx == 121 and msg == 20002)
              or (q.turnin_msg in q.dialog and msg in q.dialog[q.turnin_msg][1])
              or ((q.idx in QD.BRAIKEN_FIRST_ASSIGNMENT or q.idx in QD.LOA_FIRST_ASSIGNMENT)
                  and self._turnin_page(q) in q.dialog and msg in q.dialog[self._turnin_page(q)][1])
              or msg in (self.quest_choice(q) or (0, ()))[1]):
            if self.quest_status(q) == "active" and self.quest_ready(q, ni):
                pick = self.quest_choice(q)
                if pick and msg not in pick[1]:
                    return self.quest_say(q, pick[0])   # "Please select one of the following items:"
                if q.idx == 121:
                    st.setdefault("choices", {})["121"] = msg
                self.quest_finish(q, choice_msg=msg)
            elif self.quest_status(q) == "active":
                log.info("%s quest %d claim refused (objectives unmet or wrong npc %s)", self.ch["name"], q.idx, ni)
                pmsg = q.progress_msg if q.progress_msg is not None else q.msg(QD.PROGRESS2, QD.PROGRESS)
                self.quest_say(q, pmsg, fallback="%s: This quest is still in progress." % q.title)
        elif q.follow(msg):
            self.quest_say(q, q.follow(msg))        # an answer that has something to tell: "What is A Type?"
        elif msg in q.dialog and q.dialog[msg][1]:
            self.quest_say(q, msg)                  # a branch with its own menu
        elif hasattr(self, "release_dialog"):
            self.release_dialog()

    def _exchange_page(self, ex, key, default=None):
        """by_class: {"offer" or a picked message: {class: [[level, message], ..]}} = which menu this character sees
        (the last one whose level it has)."""
        pages = ex.get("by_class", {}).get(key)
        if pages is None:
            return default
        mine = pages.get(str(self.ch.get("cls", 0)), [])
        fit = [m for lv, m in mine if self.ch["level"] >= lv] or [m for _lv, m in mine[:1]]
        return fit[-1] if fit else None

    def exchange_pick(self, q, ex, msg):
        """A menu pick inside an '[Exchange]' dialog: trade, decline, or open the picked branch."""
        from . import items as I
        if self.ch["level"] < ex.get("level", 0):
            return self.quest_say(q, ex.get("low_level"))
        opt = ex.get("options", {}).get(str(msg))
        if opt is None:
            if str(msg) in ex.get("by_class", {}):
                page = self._exchange_page(ex, str(msg))
                if page is None:
                    self.release_dialog()
                    return self.sys_msg("%s: There is nothing for your class here." % q.title)
                return self.quest_say(q, page)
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
        if any(bag.count(i) < n for i, n in need.items()) and opt.get("need_or"):      # another price that also does
            need = {int(k): v for k, v in opt["need_or"].items()}
        anyof = [i for i in opt.get("need_any", []) if bag.count(i)]
        used = qstate(self.ch).setdefault("once", [])
        if (any(bag.count(i) < n for i, n in need.items()) or (opt.get("need_any") and not anyof)
                or self.ch.get("money", 0) < opt.get("need_dil", 0) or opt.get("level", 0) > self.ch["level"]):
            if not opt.get("lack"):
                self.sys_msg("You do not have what this needs: %s." % ", ".join(
                    ["%d %s" % (n, I.table().get(i)["name"]) for i, n in need.items()]
                    + (["%s DIL" % format(opt["need_dil"], ",")] if opt.get("need_dil") else [])
                    + (["level %d" % opt["level"]] if opt.get("level") else [])))
                return self.release_dialog()
            return self.quest_say(q, opt.get("lack"))
        if opt.get("quest") and opt["quest"] not in qstate(self.ch)["done"]:
            if opt.get("no_quest"):
                return self.quest_say(q, opt["no_quest"])
            self.sys_msg("Finish the quest '%s' first." % (QD.quests().get(opt["quest"]) or q).title)
            return self.release_dialog()
        if opt.get("once") and "%d:%d" % (q.idx, msg) in used:
            return self.quest_say(q, opt["once"])
        if opt.get("random"):                        # [[weight, {fields that replace / add to this option's}], ..]
            import random
            opt = dict(opt, **random.choices([o for _w, o in opt["random"]], [w for w, _o in opt["random"]])[0])
        give = [I.norm({"i": int(k), "c": n}) for k, v in opt.get("give", {}).items() for n in I.stacks(int(k), v)]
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
        if opt.get("need_dil") or opt.get("dil"):
            self.ch["money"] = self.ch.get("money", 0) - opt.get("need_dil", 0)
            if opt.get("need_dil"):
                self.sync_money()
            if opt.get("dil"):
                from .pcdata import money_room
                got = money_room(self.ch, opt["dil"]); self.ch["money"] += got
                self.send(0x5030004, struct.pack("<IB", got, 0) + bytes(11))
        if opt.get("exp"):
            self.gain_exp(int(opt["exp"]))
        if opt.get("once"):
            used.append("%d:%d" % (q.idx, msg))
        if opt.get("exp_pct"):
            from .gamedata import data
            self.gain_exp(int(data().exp_next.get(self.ch["level"], 0) * opt["exp_pct"] / 100))
        self.save()
        log.info("%s exchange %d (%s) option %d done: -%s +%s", self.ch["name"], q.idx, ex.get("name"), msg,
                 need, [g["i"] for g in give])
        if opt.get("notice"):
            self.send(0x50f0006, struct.pack("<HH", q.idx, opt["notice"]) + bytes(12))   # green chat line
        to = opt.get("warp") or opt.get("warp_by_npc", {}).get(str(getattr(self, "quest_npc", -1)))
        if to:
            self.release_dialog()
            return self.warp(*to)
        if opt.get("ok"):
            self.quest_say(q, opt["ok"])
        else:
            self.release_dialog()

    def quest_too_low(self, q):
        """The way this guide knows is for a higher level."""
        m = QT.too_low(self, q); fallback = "%s is for level %d and up." % (q.title, q.level)
        return self.quest_say(q, m or None, fallback=fallback)

    def quest_step(self, q, npc, msg):
        """An answer in a quest whose original script we have (queststeps.py).  False: let the general rules decide."""
        cmds = QT.row(self, q, npc, msg)
        if cmds is None or not QT.may_answer(self, q, msg):
            return False
        self.quest_shown = (q.idx, 0)                    # an answer counts once
        names = {c[0] for c in cmds}; st = qstate(self.ch); s = self.quest_status(q)
        if "accept" in names or QT.takes(q, npc, msg):
            if s == "active":                            # asked again what the quest is about
                if not QT.do(self, q, [c for c in cmds if c[0] in ("say", "notice")]): self.release_dialog()
                return True
            if s != "available" or self.ch["level"] < q.level:
                self.quest_open({"idx": npc}, q.idx); return True
            if "accept" in names:
                a = st["active"][str(q.idx)] = {"n": 0, "counts": {str(o.slot): 0 for o in q.objectives}, "npc": npc, "s": [QT.TAKEN if q.objectives or QT.waits(q) else QT.DONE, 0, 0, 0]}
                self.send(0x50f0002, struct.pack("<H", q.idx) + bytes(14))
                self._send_quest_counters(q, a)
                log.info("%s accepted quest %d %s", self.ch["name"], q.idx, q.title)
            over = QT.do(self, q, cmds)
            self.save(); self.send_quest_targets()
            if not over: self.release_dialog()
            return True
        if QT.ends(q, npc, msg):
            if s != "active" or not QT.ready(self, q, npc):
                self.quest_open({"idx": npc}, q.idx); return True
            if "finish" not in names:                    # no room for what one gets
                if not QT.do(self, q, cmds): self.release_dialog()
                return True
            pick = self.quest_choice(q)
            if pick and msg not in pick[1]:
                self.quest_say(q, pick[0]); return True
            self.quest_finish(q, choice_msg=msg)
            if str(q.idx) in st["active"]: return True                                  # no room
            mine = {o.item_id for o in q.objectives if o.kind == "item"}                # quest_finish took these
            if not QT.do(self, q, [c for c in cmds if not (c[0] == "take" and c[1] in mine)], skip=("set_state", "add_state", "sub_state", "give")): self.release_dialog()
            return True
        if QT.free(q) and (s != "available" or self.ch["level"] < q.level):
            self.quest_open({"idx": npc}, q.idx); return True
        if not q.is_info and not QT.free(q) and s != "active" and names - {"say", "notice"}:
            return False
        if QT.too_low(self, q, cmds) is not None:
            self.quest_too_low(q); return True
        if not QT.do(self, q, cmds): self.release_dialog()
        return True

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
        dailies.killed(self, m.idx)
        QT.killed(self, m.idx)
        st = qstate(self.ch)
        Q = QD.quests()
        dirty = False; full = []
        for k, a in st["active"].items():
            q = Q.get(int(k))
            if not q or not q.objectives:
                continue
            updated = []
            for obj in q.objectives:
                if obj.kind == "kill" and m.idx in obj.mobs and (obj.chance >= 1 or random.random() < obj.chance):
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
                    if cur == obj.count and QT.has(q):
                        full.append((q, obj.slot))
        if dirty:
            self.save()
            self.send_quest_targets()
        for q, slot in full:
            QT.filled(self, q, slot)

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
        pick = self.quest_choice(q)
        if pick and choice_msg in pick[1]:
            items.append(pick[1][choice_msg][0])
        return exp, dil, items

    def quest_choice(self, q):
        """(message that asks, {menu: (item, how many)}) when this character picks one of several rewards."""
        return q.choose.get(self.ch.get("cls", 0)) or q.choose.get("*")

    def own_page(self, q, msg):
        """A6 turn-ins keep one page per class (20000 Azure Knight, 21000 Segita Hunter, ..) listing that class's
        rewards; the client shows whatever page it is told.  Where msg is one class's page, show this class's own."""
        pick = self.quest_choice(q)
        if pick and pick[0] != msg and any(ask == msg for ask, _m in q.choose.values()):
            return pick[0]
        return msg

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
        counts = dict(getattr(q, "reward_counts", {}))
        pick = self.quest_choice(q)
        if pick and choice_msg in pick[1]:
            counts[pick[1][choice_msg][0]] = pick[1][choice_msg][1]
        if q.random_rewards:                                     # [[weight, item, how many], ..]: one of them
            _w, i, n = random.choices(q.random_rewards, [r[0] for r in q.random_rewards])[0]
            items = items + [i]; counts[i] = n
        from . import items as I
        if items and not all(self.has_room_for(I.norm({"i": i})) for i in items):
            bf = q.bag_full_msg if q.bag_full_msg is not None else q.msg(1100, QD.BAG_FULL, 1)
            return self.quest_say(q, bf, fallback="Your inventory is full. Please make room to receive the quest reward.")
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
        if q.daily:
            st.setdefault("daily", {})[str(q.idx)] = today()
        elif q.idx not in st["done"]:
            st["done"].append(q.idx)
        self.send(0x50f0005, struct.pack("<H", q.idx) + bytes(14))
        ch = self.ch
        from .pcdata import money_room
        dil = money_room(ch, dil)
        ch["money"] = ch.get("money", 0) + dil
        ch["dcoin"] = ch.get("dcoin", 0) + int(getattr(q, "reward_dcoin", 25))  # server-configured D-coins (default 25)
        for i in items:
            for n in I.stacks(i, counts.get(i, 1)):
                self.give_item(dict({"i": i}, **({"c": n} if n else {}), **({"s": [0] * q.reward_sockets[i]} if i in q.reward_sockets else {})))
        # SA_Pick_Money (0x5030004 {u32 amount, u8 0}): the client adds the DIL and prints the notice
        self.send(0x5030004, struct.pack("<IB", dil, 0) + bytes(11))
        self.gain_exp(exp)
        if q.reward_points:
            specialshop.earn(self, q.reward_points)
        self.save()
        self.refresh_npc_quest_icons()
        self.send_quest_targets()
        log.info("%s finished quest %d %s (choice=%s): +%d exp +%d dil items %s",
                 ch["name"], q.idx, q.title, choice_msg, exp, dil, items)
        # Only show 21000 as a post-turnin epilogue when it actually has text and is NOT a per-class turn-in page
        # (per-class turn-ins define 22000+ as well, e.g. First Assignment 20000=AK, 21000=SH, 22000=IM...).
        if (21000 in q.dialog and 22000 not in q.dialog and not q.choose
                and q.idx not in QD.BRAIKEN_FIRST_ASSIGNMENT and q.idx not in QD.LOA_FIRST_ASSIGNMENT
                and q.has_text(21000)):
            self.quest_say(q, 21000)
        elif choice_msg and q.follow(choice_msg):
            self.quest_say(q, q.follow(choice_msg))      # "So, you mentioned a reward?"
        elif hasattr(self, "release_dialog"):
            self.release_dialog()

    def open_quests(self):
        """Quests this character can take right now, the highest level first (exchanges, commissions and mere talk are none)."""
        ex = exchanges(); lv = self.ch["level"]
        out = [q for q in QD.quests().values() if not q.is_info and not q.commission and q.idx not in ex and q.idx not in square.COMMANDERS and lv >= q.level and q.offer_npcs
               and self.quest_status(q) == "available" and any(self.quest_visible(q, n) for n in q.offer_npcs)]
        return sorted(out, key=lambda q: (-q.level, q.idx))

    def send_quest_notice(self, force=False):
        """S->C 0x50f0020 {u16 n, n x u16 quest}: the lines of the Quest Notice Window, the green "!" (a11ui/notice.cpp)."""
        if not self.ch:
            return
        ids = [q.idx for q in self.open_quests()[:NOTICE]]
        if not force and ids == getattr(self, "_last_notice", None):
            return
        self._last_notice = ids
        self.send(0x50f0020, struct.pack("<H", len(ids)) + b"".join(struct.pack("<H", i) for i in ids))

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
        self.send_quest_notice(force=True)

    def quest_drop_items_for(self, m):
        """Return list of quest item IDs this player should see drop on the ground when monster m dies."""
        if not self.ch:
            return []
        st = qstate(self.ch)
        Q = QD.quests()
        bag = None
        drops = []
        for k, a in st["active"].items():
            q = Q.get(int(k))
            if not q or not q.objectives:
                continue
            for obj in q.objectives:
                if obj.kind == "item" and obj.item_id > 0 and m.idx in obj.mobs:
                    if bag is None:
                        bag = self.bag()
                    if bag.count(obj.item_id) < obj.count:
                        if obj.chance >= 1.0 or random.random() < obj.chance:
                            drops.append(obj.item_id)
        return drops

    def active_quest_target_mobs(self):
        """Sorted list of unique monster indices still needed by this player's incomplete quests."""
        if not self.ch:
            return []
        st = qstate(self.ch)
        Q = QD.quests()
        mobs = set(dailies.prey(st["active"]))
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
        # Also mark mobs for active quest_steps "wants" drop triggers (e.g. scripted quest items)
        for k, (item, n, wmobs, _pct) in QT.load().get("wants", {}).items():
            if k in st["active"]:
                if bag is None:
                    bag = self.bag()
                if bag.count(item) < n:
                    mobs.update(wmobs)
        return sorted(m for m in mobs if 0 < m <= 0xFFFF)[:250]

    def send_quest_targets(self, force=False):
        """Send active quest-target monster indices to client (re/patches/nameplate_mods.py, Mod 9).
        Uses tagged 0x5090004: +0 u32 0, +4 u32 'QSTM', +8 u8 count, +9 u8 0, +10 count x u16 mon_idx."""
        if not self.ch:
            return
        self.send_quest_notice()                         # whatever changes the targets may open or close quests
        self.tracker_sync()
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
            if jt == commissions.JOB and commissions.waiting(self, ji):
                return True
            q = QD.quests().get(ji) if jt == 1 else None
            if q and self.quest_visible(q, npc_idx) and (q.is_info or self.quest_status(q) != "today"):
                return True
        return False
