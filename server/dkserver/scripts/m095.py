"""Map_95_Tower_H_Indun_01.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034ccc0)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        if self.admitted() == 0:
            uVar2 = self.fn_10164af0(200000)
            if self.money() < uVar2:
                self.notice_to(100)
                return 0
            iVar1 = self.fn_10164af0(200000)
            self.take_money(iVar1)
            self.admit()
        self.enter(95, 312, 190)
        return 1

    def on_create(self, *rest):
        self.timer(2, 60)
        self.mission_start(10)
        self.put(0, 10)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 60)
            self.remove_all()
            self.notice(3000)
            return
        elif a1 == 1:
            self.close()
            return
        elif a1 == 2:
            if self.get(1) != 10:
                self.timer(0, 900)
                self.put(1, 10)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105):
                    self.brick_create(x)
                self.put(10, 0)
                self.spawn_group(1)
                return
        elif a1 == 3:
            if self.get(6) == 10:
                if self.get(7) == 10:
                    self.notice(310)
                    self.notice(800)
                    self.hidden_timer(3, 5)
                    self.spawn_group(9)
                    self.put(7, 11)
                    return
                if self.get(7) == 11:
                    self.brick_open(106)
                    self.put(7, 12)
                    return
            if self.get(3) == 10:
                if self.get(8) == 10:
                    self.notice(810)
                    self.hidden_timer(3, 7)
                    self.put(8, 11)
                    return
                if self.get(8) == 11:
                    if self.get(10) == 0:
                        self.exp_party(1500000)
                        iVar1 = 930
                    else:
                        iVar1 = 1300
                    self.notice(iVar1)
                    self.notice(920)
                    self.brick_open(105)
                    self.put(8, 12)
        elif a1 == 4:
            if self.get(9) != 10:
                self.timer(1, 60)

    def on_kill_monster(self, a1, *rest):
        uVar1 = self.random(100)
        if 5325 < a1:
            if a1 < 5328:
                uVar1 = self.get(2)
                if uVar1 < 120:
                    self.add(2, 1)
                if self.get(2) == 15:
                    self.spawn_group(2)
                if self.get(2) == 30:
                    self.spawn_group(3)
                if self.get(2) == 45:
                    self.spawn_group(4)
                if self.get(2) == 75:
                    self.spawn_group(6)
                if self.get(2) == 90:
                    self.spawn_group(7)
                if self.get(2) == 105:
                    self.spawn_group(8)
                if self.get(2) == 120:
                    self.put(2, 121)
                    self.notice(900)
                    self.mission_done(11)
                    self.mission_start(12)
                    self.brick_open(103)
            elif a1 == 5329:
                if uVar1 < 21:
                    self.drop_set(3133, 0)
                    self.drop_set(3133, 0)
                self.put(3, 10)
                self.put(8, 10)
                self.hidden_timer(3, 1)
                self.mission_done(12)
                self.stop_timer(0)
                self.timer(4, 180)

    def on_npc_click(self, a1, *rest):
        if a1 == 4002:
            pass
        elif a1 == 4003:
            self.dialog(20000)
            return
        elif a1 == 4110:
            if self.get(1) != 10:
                self.dialog(11000)
                return
            self.notice(500)
            return
        elif a1 == 4138:
            if self.get(6) != 10:
                self.dialog(13000)
                return
            self.dialog(15000)
            return
        else:
            return
        if self.get(5) != 10:
            self.dialog(10000)
            return
        self.dialog(15000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 13002:
            if a2 == 13001:
                if a1 == 4138:
                    if self.get(6) != 10:
                        if 106 < self.get(2):
                            self.put(6, 10)
                            self.put(7, 10)
                            self.hidden_timer(3, 1)
                            return
                        self.notice(200)
                        return
            elif a2 == 10001:
                if a1 == 4002:
                    if self.get(5) != 10:
                        self.put(5, 10)
                        self.brick_open(102)
                        self.notice(910)
                        self.mission_done(10)
                        self.mission_start(11)
                        self.spawn_group(5)
                        return
            elif (a2 == 11001) and (a1 == 4110):
                if self.get(1) == 10:
                    self.notice(500)
                    return
                self.timer(0, 900)
                self.put(1, 10)
                self.stop_timer(2)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105):
                    self.brick_create(x)
                self.put(10, 0)
                self.spawn_group(1)
                return
        elif (a2 == 20001) and (a1 == 4003):
            if self.get(3) != 10:
                self.notice(200)
                return
            self.put(9, 10)
            self.enter(96, 364, 209)

    def on_kill_pc_by(self, *rest):
        self.add(10, 1)

    def fn_10164af0(self, a1, *rest):
        if self.premium_b() == 1:
            if self.premium_a() == 1:
                return a1 - (a1 // 5)
        if self.premium_b() != 1:
            if self.premium_a() != 1:
                return a1
        return a1 - (a1 // 10)
