"""Bots doing quests the way a player does: talk to the NPC (on_npc_job, the quest entry of its menu), read the page
the server shows (0x50f0007 {u32 npc, u16 quest, u16 message}, or 0x50f0006 as a chat notice) and answer it with one
of that page's menu entries (on_quest_dialog), until the dialog closes.

Answers, best first: Accept (10001), Claim (20001), a reward pick (quest_choice), the turn-in page's entries, anything
else but Decline (10002) and the quest's decline entries.  Hunting the targets is the normal hunt: the brain prefers
grounds and monsters of active quests (active_quest_target_mobs); kills and picked-up items count by themselves.
"""
import logging, random, struct, time

from ..gamedata import data
from .. import questdata as QD
from ..quests import qstate, exchanges

log = logging.getLogger("bots")

MAX_ACTIVE = 4
GIVE_UP_S = 3 * 3600             # a quest a bot could not finish in its play time this long is given up


class Questing:
    def __init__(self, mgr):
        self.mgr = mgr
        self.world = mgr.world

    def npcs_here(self, bot):
        """{npc idx: (oid, npc)} on the bot's map"""
        return {n["idx"]: (oid, n) for oid, n in self.world.map(bot.ch["map"]).npcs.items()}

    async def town(self, brain):
        b = brain.bot
        if not brain.p.get("quester", True):
            return
        here = self.npcs_here(b)
        st = qstate(b.ch)
        Q = QD.quests()
        # hand in what is finished
        for k in list(st["active"]):
            q = Q.get(int(k))
            if not q:
                continue
            for idx in q.turnin_npcs:
                if idx in here and b.quest_ready(q, idx):
                    if await self.talk(brain, q, *here[idx], want="claim"):
                        self.mgr.stats["quests"] += 1
                    break
        self.give_up_old(b)
        # take new ones
        if len(st["active"]) >= MAX_ACTIVE:
            return
        taken = 0
        for q in b.open_quests():
            if len(st["active"]) >= MAX_ACTIVE or taken >= 2:
                break
            if q.idx in exchanges() or q.daily or not self.doable(q):
                continue
            giver = next((idx for idx in q.offer_npcs if idx in here and b.quest_visible(q, idx)), None)
            if giver is None:
                continue
            if await self.talk(brain, q, *here[giver], want="accept") and str(q.idx) in st["active"]:
                st["active"][str(q.idx)]["bot_t"] = int(time.time())
                b.save()
                taken += 1

    @staticmethod
    def doable(q):
        """Kill / collect quests whose targets live somewhere, and talk quests: no quizzes."""
        if any(o.kind == "quiz" for o in q.objectives):
            return False
        return all(o.mobs for o in q.objectives if o.kind in ("kill", "item"))

    def give_up_old(self, b):
        st = qstate(b.ch)
        now = time.time()
        for k, a in list(st["active"].items()):
            if a.get("bot_t") and now - a["bot_t"] > GIVE_UP_S:
                st["active"].pop(k, None)
                b.save()
                log.info("bot %s gave up quest %s", b.ch["name"], k)

    async def talk(self, brain, q, oid, npc, want):
        b = brain.bot
        jobs = data().npc_jobs(npc["idx"])["jobs"]
        k = next((k for k, (jt, ji) in enumerate(jobs) if jt == 1 and ji == q.idx), None)
        if k is None:
            return False
        if not await brain.visit(npc):
            return False
        b.inbox.clear()
        await b.on_npc_job(struct.pack("<IB", oid, k), 0)
        seen = set()
        done = False
        for _ in range(10):
            page = b.take(0x50f0007)
            if page:
                _oid, qidx, msg = struct.unpack_from("<IHH", page, 0)
            else:
                page = b.take(0x50f0006)
                if not page:
                    break
                qidx, msg = struct.unpack_from("<HH", page, 0)
            qq = QD.quests().get(qidx)
            if not qq or (qidx, msg) in seen:
                break
            seen.add((qidx, msg))
            pick = self.answer(b, qq, msg)
            if pick is None:
                break
            before_active = str(qq.idx) in qstate(b.ch)["active"]
            await b.on_quest_dialog(struct.pack("<IHH", oid, qidx, pick), 0)
            now_active = str(qq.idx) in qstate(b.ch)["active"]
            if want == "accept" and now_active and not before_active:
                done = True
                log.info("bot %s took quest %d %s", b.ch["name"], qq.idx, qq.title)
            if want == "claim" and before_active and not now_active:
                done = True
                log.info("bot %s finished quest %d %s", b.ch["name"], qq.idx, qq.title)
            await brain.sleep(random.uniform(0.4, 1.2))       # reading
        b.release_dialog()
        return done

    @staticmethod
    def answer(b, q, msg):
        """The menu entry a player would pick on page `msg` of quest q, or None when the page has none."""
        page = q.dialog.get(msg)
        menu = list(page[1]) if page and len(page) > 1 and page[1] else []
        if not menu:
            return None
        skip = {QD.DECLINE} | set(q.decline_turnin)
        for want in (QD.ACCEPT, QD.CLAIM):
            if want in menu:
                return want
        pick = b.quest_choice(q)
        if pick:
            opts = [m for m in menu if m in pick[1]]
            if opts:
                return random.choice(opts)
        turn = q.dialog.get(QD.TURNIN)
        if turn and len(turn) > 1:
            opts = [m for m in menu if m in turn[1] and m not in skip]
            if opts:
                return opts[0]
        opts = [m for m in menu if m not in skip]
        return opts[0] if opts else None
