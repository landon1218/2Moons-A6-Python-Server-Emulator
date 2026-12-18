"""Map_99_Tower_H_Indun_05.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034cf40)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(99, 248, 162)
        return 1

    def on_map_move(self, *rest):
        if self.get(0) != 10:
            self.timer(2, 60)
            self.mission_start(10)
            self.put(0, 10)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 120)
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
                self.notice(950)
                for x in (100, 101, 102, 103, 104, 105):
                    self.brick_create(x)
                self.spawn_group(1)
                self.put(7, 0)
                return
        elif a1 == 3:
            self.brick_destroy(103)
            self.mission_start(11)
            return
        elif a1 == 4:
            self.notice(800)
            return
        elif a1 == 6:
            self.spawn_group(3)
            self.brick_destroy(107)
            self.put(5, 10)
            return
        elif a1 == 7:
            self.notice(810)
        elif a1 == 8:
            self.brick_open(105)
            self.brick_create(106)

    def on_kill_monster(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 5347:
            if self.get(4) < 20:
                self.add(4, 1)
            if self.get(4) == 20:
                self.mission_done(12)
                self.mission_start(13)
                self.brick_destroy(100)
                self.brick_create(107)
                self.notice(310)
                self.hidden_timer(8, 3)
                self.hidden_timer(4, 2)
                self.hidden_timer(6, 6)
                return
        elif a1 == 5348:
            uVar1 = self.get(2)
            if uVar1 < 20:
                self.add(2, 1)
            if self.get(2) == 20:
                self.mission_done(10)
                self.mission_start(11)
                self.brick_destroy(102)
                self.hidden_timer(3, 3)
                return
        elif a1 == 5349:
            self.stop_timer(0)
            self.timer(1, 60)
            if self.get(5) == 10:
                if self.get(7) == 0:
                    if uVar1 < 21:
                        self.drop_set(3137, 0)
                        self.drop_set(3137, 0)
                    self.exp_party(3000000)
                    self.notice(970)
                    self.mission_done(13)
                    self.brick_open(104)
                    self.notice(920)
                    self.hidden_timer(7, 2)
                    self.put(6, 10)
                    return
                if uVar1 < 21:
                    self.drop_set(3137, 0)
                    self.drop_set(3137, 0)
                self.mission_done(13)
                self.brick_open(104)
                self.notice(1300)
                self.notice(920)
                self.hidden_timer(7, 2)
                self.put(6, 10)
                return
        elif a1 == 5370:
            self.points_party(5000)
            if self.get(8) < 8:
                self.add(8, 1)
            if self.get(8) == 8:
                self.spawn_group(4)
                self.put(8, 0)

    def on_npc_click(self, a1, *rest):
        if a1 == 4015:
            if self.get(6) == 10:
                self.dialog(20000)
                return
            self.notice(200)
        else:
            if a1 == 4114:
                if self.get(1) == 10:
                    self.notice(500)
                    return
                self.dialog(11000)
                return
            if a1 == 4115:
                if self.get(3) == 10:
                    self.dialog(15000)
                    return
                self.dialog(12000)
                self.mission_done(11)
                self.mission_start(12)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 15002:
            if a2 != 15001:
                if a2 == 11001:
                    if self.get(1) != 10:
                        self.timer(0, 900)
                        self.put(1, 10)
                        self.brick_open(101)
                        self.notice(950)
                        self.notice(2000)
                        for x in (100, 101, 102, 103, 104):
                            self.brick_create(x)
                        self.stop_timer(2)
                        self.put(7, 0)
                        self.spawn_group(1)
                        return
                elif a2 == 12001:
                    if self.get(3) != 10:
                        self.put(3, 10)
                        self.notice(960)
                        self.spawn_group(2)
                        return
        elif a2 == 20001:
            if self.get(6) == 10:
                if self.has_room(3947) == 0:
                    self.notice(300)
                    return
                self.expel()

    def on_kill_pc_by(self, *rest):
        self.add(7, 1)
