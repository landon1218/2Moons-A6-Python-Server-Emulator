"""Sealing accessories with Sealing Powder (NPC job 79, A11's window, client side: a11ui/seal.cpp).

  S->C 0x5480000  {u32 npc}  open the window       0x5480004  close it
  C->S 0x5480001  {u32 npc, pos item}              (pos = {u8 bag, u8 x, u8 y})
  S->C 0x5480002  {u8 result}                      0 sealed: the client takes the item off by itself, the powders and the sealed item
                                                   come with the usual bag packets, then 255: draw the bag again;
                                                   1..5: texts 350/2..6
  C->S 0x5480003  window closed

What can be sealed, into what and for how many powders: A11's item/itemchange.csv (with our item numbers, tools/port_seal.py).
A sealed accessory is a package: using it gives the accessory back (data/a11_boxes.json)."""
import csv, logging, os, struct

from . import items as I

log = logging.getLogger("seal")

SEALED, NOT_IN_BAG, NO_ITEM, BAD_ITEM, NO_POWDER, BAG_FULL = range(6)
JOB = 79
_table = None


def table():
    """{accessory: (sealed accessory, powders)}"""
    global _table
    if _table is None:
        _table = {}
        for r in csv.reader(open(os.path.join(I.SHARE, "item", "itemchange.csv"), newline="", encoding="latin-1")):
            if len(r) >= 3 and r[0].isdigit():
                _table[int(r[0])] = (int(r[1]), int(r[2]))
    return _table


def is_powder(t):
    return bool(t) and t["kind"] == "cash" and t["type"] == 1 and t["code"] == 18


class SealMixin:
    MOD_HANDLERS = {0x5480001: "on_seal", 0x5480003: "on_seal_close"}

    def open_seal(self, npc_oid):
        self.send(0x5480000, struct.pack("<I", npc_oid) + bytes(12))

    async def on_seal_close(self, p, f8):
        self.send(0x5480004, bytes(16))

    async def on_seal(self, p, f8):
        ch = self.ch
        if not ch or len(p) < 7:
            return
        answer = lambda r: self.send(0x5480002, bytes((r,)) + bytes(15))
        bag, T = self.bag(), I.table().items
        pos = self.bag_pos(p[4:7])
        e = bag.at(pos) if pos is not None else None
        if not e:
            return answer(NOT_IN_BAG)
        if e[1]["i"] not in table():
            return answer(BAD_ITEM)
        old = e[1]["i"]
        new, need = table()[old]
        use = {}                                                     # powder -> pieces; the loose ones first, then the packages
        for x in sorted((x for x in bag.entries if is_powder(T.get(x[1]["i"]))), key=lambda x: x[1].get("c") or 1):
            n = min(need - sum(use.values()), x[1].get("c") or 1)
            if n > 0:
                use[x[1]["i"]] = use.get(x[1]["i"], 0) + n
        if sum(use.values()) < need:
            return answer(NO_POWDER)
        bag.remove(e)
        if bag.free_spot(I.new_item(new)) is None:
            bag.entries.append(e)
            return answer(BAG_FULL)
        answer(SEALED)
        for i, n in use.items():
            self.take_bag_item(i, n)
        self.give_item({"i": new})
        answer(255)
        log.info("%s sealed %s with %d powders", ch["name"], T[old]["name"], need)
