"""Commission Centers (NPC job 18, JobIndex = column of share/request_quest/office_set.csv).

  S->C 0x5250000 {u32 npc}: opens the window; the client fills it from office_set.csv / quest_office.csv and its own journal
  C->S 0x5250001 {u32 npc, u16 quest}: an entry was clicked, whatever its state
  S->C 0x5250002 {u8 result}: 1 level too low, 2 not enough DIL, 4 failed (each with its notice); all results close the window
  C->S 0x5250003: close button -> S->C 0x5250004 closes it
The commission itself is a quest: its dialog (0x50f0007) offers it, takes the fee, and hands out the reward at a board that has it."""
import logging, random, struct

from . import questdata as QD

log = logging.getLogger("commissions")
JOB, LOW, POOR, FAILED = 18, 1, 2, 4
MAX, AGAIN, REFUSED, FULL = 99, 5000, 10020, 1100                           # dialog codes of all commissions
OFFER, OFFER_HIGH, REWARD, REWARD_HIGH, TAKE, TAKE_HIGH = 10000, 11000, 20000, 21000, 20001, 21001


def _high(p, q):
    """Too strong for this commission: a tenth of the EXP"""
    return bool(q.commission.get("high")) and p.ch["level"] >= q.commission["high"]


def _ready(p, q):
    a = p.quest_store()["active"].get(str(q.idx))
    return bool(a) and p._objectives_met(q, a)


def _notice(p, q, code): code in q.dialog and p.send(0x50f0006, struct.pack("<HH", q.idx, code) + bytes(12))


def at_board(board): return [q for q in QD.quests().values() if q.commission and board in q.commission["boards"]]


def open_board(p, oid, board):
    p.commission_board = (oid, board); p.send(0x5250000, struct.pack("<I", oid) + bytes(12))


def waiting(p, board):
    """Is there a reward to collect here?  (icon over the center)"""
    return any(_ready(p, q) for q in at_board(board))


def picked(p, oid, qidx):
    q, here = QD.quests().get(qidx), getattr(p, "commission_board", None)
    result = lambda n: p.send(0x5250002, struct.pack("<B", n) + bytes(15))
    if not q or not q.commission or not here or here[0] != oid or here[1] not in q.commission["boards"]: return result(FAILED)
    s = p.quest_status(q)
    if s == "active":
        if any(o.kind == "item" for o in q.objectives): p._send_quest_counters(q, p.quest_store()["active"][str(q.idx)])
        if not _ready(p, q): _notice(p, q, AGAIN); return result(3)
        say = REWARD_HIGH if _high(p, q) and REWARD_HIGH in q.dialog else REWARD
    elif s == "today": result(3); return p.sys_msg("You already performed this commission today. Please come back tomorrow.")
    elif p.ch["level"] < q.level: return result(LOW)
    elif p.ch.get("money", 0) < q.commission["price"]: return result(POOR)
    else: say = OFFER_HIGH if _high(p, q) and OFFER_HIGH in q.dialog and QD.ACCEPT in q.dialog[OFFER_HIGH][1] else OFFER
    p.send(0x5250004, bytes(16)); p.quest_npc_oid = oid; p.quest_npc = -1; p.quest_say(q, say)


def answered(p, q, msg):
    """A menu entry of a commission's dialog"""
    here = getattr(p, "commission_board", None); st = p.quest_store(); key = str(q.idx)
    if not here or here[1] not in q.commission["boards"]: return p.release_dialog()
    if msg == QD.ACCEPT and key not in st["active"]:
        price = q.commission["price"]; p.release_dialog()
        if p.quest_status(q) != "available" or p.ch["level"] < q.level: return
        if len(st["active"]) >= QD.MAX_ACTIVE: return _notice(p, q, MAX)
        if p.ch.get("money", 0) < price: return p.send(0x5250002, struct.pack("<B", POOR) + bytes(15))
        if price: p.ch["money"] -= price; p.sync_money()
        a = st["active"][key] = {"n": 0, "counts": {str(o.slot): 0 for o in q.objectives}, "npc": here[0]}
        p.send(0x50f0002, struct.pack("<H", q.idx) + bytes(14)); p._send_quest_counters(q, a)
        p.save(); p.send_quest_targets(); log.info("%s took commission %d %s for %d DIL", p.ch["name"], q.idx, q.title, price)
    elif msg == QD.DECLINE: _notice(p, q, REFUSED); p.release_dialog()
    elif msg in (TAKE, TAKE_HIGH, 11001) and _ready(p, q): finish(p, q)
    else: p.release_dialog()


def finish(p, q):
    from . import items as I
    from .pcdata import money_room
    com, high = q.commission, _high(p, q); n = 0
    exp, dil, items = q.reward_exp or 0, q.reward_dil or 0, [(i, q.reward_counts.get(i, 1)) for i in q.reward_items]
    if com.get("random"):
        n = random.choices(range(len(com["random"])), [w for w, _ in com["random"]])[0]; r = com["random"][n][1]
        exp += r.get("exp", 0); dil += r.get("dil", 0); items += [tuple(x) for x in r.get("items", ())]
    if high: exp //= 10
    if not all(p.has_room_for(I.norm({"i": i})) for i, _ in items):
        return p.quest_say(q, FULL) if FULL in q.dialog and q.dialog[FULL][1] else (_notice(p, q, 110), p.release_dialog())
    for o in q.objectives:
        if o.kind == "item": p.bag().take(o.item_id, o.count); p.send(0x5000005, struct.pack("<HHI", o.item_id, 0, o.count) + bytes(8))
    st = p.quest_store(); st["active"].pop(str(q.idx), None)
    if q.daily: st.setdefault("daily", {})[str(q.idx)] = p.quest_day()
    p.send(0x50f0005, struct.pack("<H", q.idx) + bytes(14))
    for i, c in items:
        for k in I.stacks(i, c): p.give_item({"i": i, "c": k} if k else {"i": i})
    if dil: dil = money_room(p.ch, dil); p.ch["money"] = p.ch.get("money", 0) + dil; p.send(0x5030004, struct.pack("<IB", dil, 0) + bytes(11))
    p.ch["dcoin"] = p.ch.get("dcoin", 0) + int(q.reward_dcoin)
    if exp: p.gain_exp(exp)
    p.save(); p.refresh_npc_quest_icons(); p.send_quest_targets()
    receipt = 30001 + n if com.get("random") else 31000 if high else 30000
    whole = receipt in q.dialog and (not com.get("random") or 30000 + len(com["random"]) in q.dialog)           # 5366 has none
    p.quest_say(q, receipt) if whole else p.release_dialog()
    log.info("%s finished commission %d %s: %d EXP, %d DIL, %s", p.ch["name"], q.idx, q.title, exp, dil, items)
