"""Infinite Hunt_S.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 10347590)."""
from .base import Script

T_10347378 = (3501, 2755, 2750, 2754, 2759, 2756, 2750, 2751, 2755, 2760, 2757, 2751, 2752, 3501, 2761, 2758, 2752, 2753, 2756, 2762, 2754, 2753, 2758, 2757, 2759, 2755, 2754, 2757, 2758, 2760, 3501, 2755, 2756, 2750, 2761, 2756, 3501, 2751, 2753, 2762, 2757, 2756, 2752, 2754, 2759, 2758, 2757, 2753, 2755, 2760, 2750, 2758, 2754, 3501, 2761, 2751, 2750, 2755, 2756, 2762, 2752, 2751, 3501, 2757, 2759, 2753, 2752, 2756, 2758, 2760, 2754, 2753, 2757, 2752, 2761, 2755, 2754, 2758, 2753, 2762)


class Stage1(Script):
    def on_kill_monster(self, a1, *rest):
        if ((2739 < a1) and (a1 < 2764)) or (a1 == 3501):
            self.add_count(2, 1)
            self.notice(5000)
            self.put(5, 10)
            iVar1 = self.count(1)
            if ((iVar1 == 5) and ((iVar1 := self.count(2)), (iVar1 == 5))[-1]) and ((iVar1 := self.count(3)), (iVar1 == 0))[-1]:
                self.mission_done(10)
                self.stop_timer(0)
                self.stop_timer(2)
                self.set_count(3, 2)
                self.timer(4, 300)
                self.notice(4000)
                iVar1 = 2775
                while True:
                    iVar2 = self.random(10)
                    iVar3 = self.random(10)
                    self.spawn(iVar1, iVar2 + 250, iVar3 + 250)
                    iVar1 = iVar1 + 1
                    if not (iVar1 < 2781): break

    def on_npc_click(self, a1, *rest):
        if a1 == 2302:
            if self.count(0) == 0:
                self.dialog(10000)
            if self.count(0) == 1:
                if self.count(3) == 2:
                    self.dialog(40000)
                    return
                self.dialog(11000)

    def on_npc_answer(self, a1, a2, *rest):
        if a1 == 2302:
            if a2 < 11003:
                if a2 == 11002:
                    iVar1 = self.get(5)
                    if ((iVar1 == 10) and ((iVar1 := self.count(1)), (iVar1 != 5))[-1]) and ((iVar1 := self.count(2)), (iVar1 != 5))[-1]:
                        if 0 < self.has_item(6231):
                            self.take(6231, 1)
                            self.stop_timer(2)
                            self.timer(2, 7)
                            self.stop_timer(3)
                            self.timer(3, 1)
                            self.put(5, 0)
                            return
                        self.notice(100)
                        return
                    self.notice(110)
                    return
                if a2 == 10001:
                    self.stop_timer(1)
                    self.timer(1, 0)
                    return
                if a2 != 11001:
                    return
            elif a2 != 40001:
                if a2 != 40002:
                    return
                if self.count(3) != 2:
                    if self.count(3) == 2:
                        return
                    self.dialog(41000)
                    return
                if self.has_room(6104) == 1:
                    self.give(6104, 4)
                    self.expel()
                    return
                if self.has_room(6104) != 0:
                    return
                self.dialog(40010)
                return
            self.expel()

    def priv_84(self, *rest):
        uVar2 = self.count(4)
        iVar3 = self.count(1)
        sVar1 = T_10347378[iVar3 + (uVar2 * 5)]
        if sVar1 != 2762:
            self.timer(2, 300)
            self.timer(3, 295)
        self.spawn(sVar1, 256, 205)
        self.add_count(1, 1)


class Main(Script):
    KIDS = (Stage1,)
    def can_enter(self, *rest):
        iVar1 = self.level()
        if (114 < iVar1) and ((iVar1 := self.count(3)), (iVar1 != 2))[-1]:
            if self.admitted() == 0:
                uVar2 = self.fn_10164af0(100000)
                if self.money() < uVar2:
                    self.notice_to(93)
                    return 0
                iVar1 = self.fn_10164af0(100000)
                self.take_money(iVar1)
                self.admit()
            self.enter(34, 255, 319)
            return 1
        return 0

    def on_create(self, *rest):
        self.timer(0, 1800)
        self.timer(1, 60)
        for a in ((0, 0), (1, 0), (2, 0), (3, 0)):
            self.set_count(*a)
        a0 = self.random(16)
        self.set_count(4, a0)
        self.dialog(30000)

    def on_timer(self, *a):
        a1, = a[:1]
        piVar1 = self.kid(0)
        if a1 == 0:
            self.notice(3000)
            self.timer(4, 300)
            self.set_count(3, 1)
            self.remove_all()
            return
        elif a1 == 1:
            self.mission_start(10)
            self.set_count(0, 1)
            self.timer(2, 0)
            self.notice(2000)
            return
        elif a1 == 2:
            if self.count(1) != 0:
                self.notice(2100)
            if (self.count(1) < 5) and (piVar1 != 0):
                piVar1.priv_84(*a)
                return
        elif a1 == 3:
            self.notice(1000)
            return
        elif a1 == 4:
            self.close()

    def on_kill_monster(self, *a):
        if self.kid(0) != 0:
            self.kid(0).on_kill_monster(*a)

    def on_npc_click(self, *a):
        if self.kid(0) != 0:
            self.kid(0).on_npc_click(*a)

    def on_npc_answer(self, *a):
        if self.kid(0) != 0:
            self.kid(0).on_npc_answer(*a)

    def fn_10164af0(self, a1, *rest):
        if self.premium_b() == 1:
            if self.premium_a() == 1:
                return a1 - (a1 // 5)
        if self.premium_b() != 1:
            if self.premium_a() != 1:
                return a1
        return a1 - (a1 // 10)
