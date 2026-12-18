"""Map_96_Tower_H_Indun_02.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034cd60)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(96, 364, 209)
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
                for x in (102, 104, 105, 110, 111):
                    self.brick_create(x)
                self.spawn_group(1)
                self.spawn_group(2)
                self.put(15, 0)
                if 49 < uVar1:
                    self.spawn(5352, 169, 218)
                    return
                self.spawn(5353, 169, 218)
                return
        elif a1 == 3:
            if self.get(8) == 10:
                if self.get(10) == 10:
                    self.notice(800)
                    self.hidden_timer(3, 5)
                    self.spawn_group(16)
                    self.put(10, 11)
                    return
                if self.get(10) == 11:
                    self.brick_open(110)
                    self.put(10, 12)
                    return
            if self.get(9) == 10:
                if self.get(11) == 10:
                    self.notice(810)
                    self.hidden_timer(3, 3)
                    self.mission_done(13)
                    self.put(11, 11)
                    return
                if self.get(11) == 11:
                    if self.get(15) == 0:
                        self.exp_party(2000000)
                        self.notice(950)
                        self.brick_open(106)
                    else:
                        self.brick_open(106)
                        self.notice(1300)
                    self.notice(940)
                    self.put(11, 12)
        elif a1 == 4:
            if self.get(12) == 10:
                if self.get(0) != 0:
                    self.notice(300)
                    self.hidden_timer(4, 7)
                    self.put(13, 11)
                if self.get(0) != 0:
                    self.brick_open(111)
                    self.spawn_group(9)
                    self.put(13, 12)
                    self.put(12, 11)
                    return
        elif a1 == 5:
            if self.get(14) != 10:
                self.timer(1, 60)

    def on_kill_monster(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 5330:
            if uVar1 < 21:
                self.drop_set(3134, 0)
                self.drop_set(3134, 0)
            self.remove_all()
            self.put(9, 10)
            self.put(11, 10)
            self.stop_timer(0)
            self.timer(5, 60)
            self.hidden_timer(3, 1)
        elif a1 == 5331:
            if uVar1 < 21:
                self.drop_set(3134, 0)
            self.put(6, 10)
            self.notice(910)
            self.mission_done(11)
            self.mission_start(12)
            self.brick_open(104)
            self.spawn_group(10)
            self.spawn_group(11)
            return
        elif a1 in (5332, 5333):
            if self.get(2) < 92:
                self.add(2, 1)
            if self.get(2) == 26:
                self.spawn_group(3)
                self.spawn_group(4)
            if self.get(2) == 48:
                self.spawn_group(5)
                self.spawn_group(6)
            if self.get(2) == 70:
                self.spawn_group(7)
                self.spawn_group(8)
            if self.get(2) == 92:
                self.put(2, 93)
                self.notice(900)
                self.mission_done(10)
                self.mission_start(11)
                self.brick_open(103)
                return
        elif a1 == 5334:
            if self.get(7) < 66:
                self.add(7, 1)
            if self.get(7) == 22:
                self.spawn_group(12)
                self.spawn_group(13)
            if self.get(7) == 44:
                self.spawn_group(14)
                self.spawn_group(15)
            if self.get(7) == 66:
                self.put(7, 67)
                self.notice(930)
                self.mission_done(12)
                self.mission_start(13)
                self.brick_open(105)

    def on_npc_click(self, a1, *rest):
        if a1 == 4006:
            self.dialog(20000)
            return
        elif a1 == 4007:
            if self.get(3) != 10:
                self.dialog(12000)
                return
        elif a1 == 4106:
            if self.get(4) != 10:
                self.dialog(16000)
                return
        elif a1 == 4107:
            if self.get(8) != 10:
                self.dialog(17000)
                return
            self.dialog(15000)
            return
        elif a1 == 4111:
            if self.get(1) != 10:
                self.dialog(11000)
                return
            self.notice(500)
            return
        else:
            return
        self.dialog(15000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 16002:
            if a2 == 16001:
                if a1 == 4106:
                    if self.get(2) < 92:
                        self.notice(200)
                        return
                    if self.get(4) != 10:
                        self.put(13, 10)
                        self.put(4, 10)
                        self.put(12, 10)
                        self.hidden_timer(4, 1)
                        return
            elif a2 == 11001:
                if a1 == 4111:
                    if self.get(1) == 10:
                        self.notice(500)
                        return
                    self.timer(0, 1200)
                    self.put(1, 10)
                    self.stop_timer(2)
                    self.brick_open(101)
                    self.notice(2000)
                    for x in (102, 104, 105, 110):
                        self.brick_create(x)
                    self.spawn_group(1)
                    self.spawn_group(2)
                    self.put(15, 0)
                    if self.random(100) < 50:
                        self.spawn(5361, 169, 215)
                        self.spawn(5353, 169, 218)
                        return
                    self.spawn(5361, 169, 215)
                    self.spawn(5352, 169, 218)
                    return
            elif (a2 == 12001) and (a1 == 4007):
                self.put(3, 10)
                self.brick_open(102)
                return
        elif a2 == 17001:
            if a1 == 4107:
                if self.get(6) != 10:
                    self.notice(200)
                    return
                if self.get(8) != 10:
                    self.put(8, 10)
                    self.put(10, 10)
                    self.hidden_timer(3, 1)
        elif (a2 == 20001) and (a1 == 4006):
            if self.get(9) == 10:
                self.put(14, 10)
                self.enter(97, 219, 295)
                return
            self.notice(200)

    def on_kill_pc_by(self, *rest):
        self.add(15, 1)
