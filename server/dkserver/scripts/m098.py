"""Map_98_Tower_H_Indun_04.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034cea0)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(98, 192, 184)
        return 1

    def on_map_move(self, *rest):
        if self.get(0) != 10:
            self.timer(2, 60)
            self.mission_start(10)
            self.put(0, 10)

    def on_timer(self, a1, *rest):
        uVar1 = self.random(100)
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
                self.timer(0, 1200)
                self.put(1, 10)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105, 106, 107, 108, 109, 110, 111):
                    self.brick_create(x)
                self.put(20, 0)
                self.spawn_group(1)
                if uVar1 < 40:
                    iVar2 = 5352
                    self.spawn(iVar2, 184, 265)
                    self.spawn(5359, 238, 312)
                    return
                if (uVar1 < 40) or (79 < uVar1):
                    if (uVar1 < 80) or (90 < uVar1):
                        iVar2 = 5359
                        self.spawn(iVar2, 184, 265)
                        self.spawn(5359, 238, 312)
                        return
                    iVar2 = 5352
                else:
                    iVar2 = 5359
                self.spawn(iVar2, 184, 265)
                self.spawn(5352, 238, 312)
                return
        elif a1 == 4:
            if self.get(13) == 10:
                if self.get(18) == 10:
                    self.notice(400)
                    self.hidden_timer(4, 5)
                    self.spawn_group(2)
                    self.put(18, 11)
                if self.get(18) == 11:
                    self.brick_open(111)
                    self.put(18, 12)
                    return
            if self.get(15) == 10:
                if self.get(16) == 10:
                    self.notice(800)
                    self.hidden_timer(3, 5)
                    self.spawn_group(12)
                    self.put(16, 11)
                    return
                if self.get(16) == 11:
                    self.brick_open(110)
                    self.put(16, 12)
                    return
            if self.get(8) == 10:
                if self.get(17) == 10:
                    self.notice(810)
                    self.hidden_timer(3, 5)
                    self.put(17, 11)
                    return
                if self.get(17) == 11:
                    if self.get(20) == 0:
                        self.exp_party(2500000)
                        iVar2 = 960
                    else:
                        iVar2 = 1300
                    self.notice(iVar2)
                    self.notice(950)
                    self.brick_open(109)
                    self.put(17, 12)
        elif a1 == 3:
            if self.get(15) == 10:
                if self.get(16) == 10:
                    self.notice(800)
                    self.hidden_timer(3, 5)
                    self.spawn_group(12)
                    self.put(16, 11)
                    return
                if self.get(16) == 11:
                    self.brick_open(110)
                    self.put(16, 12)
                    return
            if self.get(8) == 10:
                if self.get(17) == 10:
                    self.notice(810)
                    self.hidden_timer(3, 5)
                    self.put(17, 11)
                    return
                if self.get(17) == 11:
                    if self.get(20) == 0:
                        self.exp_party(2500000)
                        iVar2 = 960
                    else:
                        iVar2 = 1300
                    self.notice(iVar2)
                    self.notice(950)
                    self.brick_open(109)
                    self.put(17, 12)
        elif a1 == 5:
            if self.get(19) != 10:
                self.timer(1, 60)

    def on_kill_monster(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 5339:
            if uVar1 < 21:
                self.drop_set(3136, 0)
            self.put(7, 10)
            self.notice(910)
            self.mission_done(11)
            self.mission_start(12)
            self.brick_open(103)
            self.spawn_group(3)
            return
        elif a1 == 5340:
            if uVar1 < 21:
                self.drop_set(3136, 0)
                self.drop_set(3136, 0)
            self.mission_done(13)
            self.put(8, 10)
            self.put(17, 10)
            self.stop_timer(0)
            self.timer(5, 60)
            self.hidden_timer(3, 1)
        elif a1 in (5341, 5342):
            if self.get(4) < 24:
                self.add(4, 1)
            if self.get(4) == 24:
                self.notice(940)
                self.brick_open(107)
                self.remove(5320)
                self.spawn_group(8)
                self.spawn_group(9)
                return
        elif a1 == 5343:
            if self.get(6) < 24:
                self.add(6, 1)
            if self.get(6) == 24:
                self.notice(310)
                self.put(6, 24)
                self.put(15, 10)
                self.put(16, 10)
                self.hidden_timer(3, 1)
                return
        elif a1 == 5344:
            if self.get(5) < 24:
                self.add(5, 1)
            if self.get(5) == 24:
                self.notice(940)
                self.brick_open(108)
                self.remove(5319)
                self.spawn_group(10)
                self.spawn_group(11)
                return
        elif a1 == 5345:
            if self.get(3) < 55:
                self.add(3, 1)
            if self.get(3) == 15:
                self.spawn_group(4)
            if self.get(3) == 35:
                self.spawn_group(5)
            if self.get(3) == 55:
                self.put(3, 56)
                self.mission_done(12)
                self.mission_start(13)
                self.notice(930)
                self.brick_open(106)
                return
        elif a1 == 5346:
            if self.get(2) < 20:
                self.add(2, 1)
            if self.get(2) == 20:
                self.put(2, 21)
                self.notice(900)
                self.mission_done(10)
                self.mission_start(11)
                self.brick_open(102)

    def on_npc_click(self, a1, *rest):
        if a1 == 4010:
            if self.get(11) != 10:
                self.dialog(16000)
                return
        elif a1 == 4011:
            if self.get(9) != 10:
                self.dialog(13000)
                return
        elif a1 == 4012:
            if self.get(10) != 10:
                self.dialog(12000)
                return
        elif a1 == 4013:
            if self.get(8) == 10:
                self.dialog(20000)
                return
            self.notice(200)
            return
        elif a1 == 4105:
            if self.get(14) != 10:
                if self.get(7) == 10:
                    self.dialog(17000)
                    return
                self.notice(200)
                return
        elif a1 == 4113:
            if self.get(1) != 10:
                self.dialog(11000)
                return
            self.notice(500)
            return
        else:
            return
        self.dialog(15000)

    def on_npc_answer(self, a1, a2, *rest):
        uVar1 = self.random(100)
        if a2 < 15002:
            if a2 != 15001:
                if a2 == 11001:
                    if a1 == 4113:
                        if self.get(1) == 10:
                            self.notice(500)
                            return
                        self.timer(0, 1200)
                        self.stop_timer(2)
                        self.brick_open(101)
                        self.put(1, 10)
                        self.notice(2000)
                        for x in (102, 103, 104, 105, 106, 107, 108, 109, 110, 111):
                            self.brick_create(x)
                        self.put(20, 0)
                        self.spawn_group(1)
                        if uVar1 < 40:
                            iVar2 = 5352
                            self.spawn(iVar2, 184, 265)
                            self.spawn(5359, 238, 312)
                            return
                        if (uVar1 < 40) or (79 < uVar1):
                            if (uVar1 < 80) or (90 < uVar1):
                                iVar2 = 5359
                                self.spawn(iVar2, 184, 265)
                                self.spawn(5359, 238, 312)
                                return
                            iVar2 = 5352
                        else:
                            iVar2 = 5359
                        self.spawn(iVar2, 184, 265)
                        self.spawn(5352, 238, 312)
                        return
                elif a2 == 12001:
                    if a1 == 4012:
                        self.put(10, 10)
                        self.brick_open(105)
                        return
                elif (a2 == 13001) and (a1 == 4011):
                    self.put(9, 10)
                    self.brick_open(104)
                    return
        elif a2 == 16001:
            if a1 == 4010:
                if self.get(2) < 20:
                    self.notice(200)
                    return
                if self.get(11) != 10:
                    self.put(11, 10)
                    self.put(13, 10)
                    self.put(18, 10)
                    self.hidden_timer(4, 1)
        elif a2 == 17001:
            if a1 == 4105:
                if self.get(14) != 10:
                    if self.get(7) == 10:
                        self.spawn_group(6)
                        self.spawn_group(7)
                        self.put(14, 10)
                        return
                    self.notice(200)
                    return
        elif (a2 == 20001) and (a1 == 4013):
            if self.get(8) == 10:
                self.put(19, 10)
                self.enter(99, 248, 155)
                return
            self.notice(200)

    def on_kill_pc_by(self, *rest):
        self.add(20, 1)
