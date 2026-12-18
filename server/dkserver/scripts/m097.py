"""Map_97_Tower_H_Indun_03.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034ce00)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(97, 219, 295)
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
                self.put(13, 0)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105, 106, 107, 108, 109, 110, 111):
                    self.brick_create(x)
                self.spawn_group(1)
                if 49 < uVar1:
                    self.spawn(5352, 292, 367)
                    return
                self.spawn(5355, 292, 367)
                return
        elif a1 == 3:
            self.notice(300)
            return
        elif a1 == 4:
            for a in ((5337, 255, 265), (5337, 256, 250), (5337, 286, 265), (5337, 286, 250)):
                self.spawn(*a)
            self.add(4, 4)
            if self.get(4) < 24:
                self.hidden_timer(4, 8)
                return
            self.notice(3000)
            self.mission_fail(14)
            self.mission_fail(15)
            self.put(12, 10)
            self.stop_timer(0)
            self.timer(1, 30)
            self.remove_all()
            return
        elif a1 == 5:
            for a in ((5350, 261, 163), (5350, 291, 162), (5350, 262, 194), (5350, 291, 193)):
                self.spawn(*a)
            self.put(8, 0)
            return
        elif a1 == 6:
            self.spawn_group(9)
            self.notice(800)
            self.hidden_timer(3, 3)
        elif a1 == 7:
            if self.get(13) != 0:
                self.notice(1300)
                return
            self.exp_party(2500000)
            self.notice(960)
            return
        elif a1 == 8:
            if self.get(11) != 10:
                self.timer(1, 60)

    def on_kill_monster(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 5335:
            self.mission_done(16)
            self.notice(810)
            self.put(9, 10)
            self.brick_open(108)
            self.stop_timer(0)
            self.timer(8, 60)
            self.notice(950)
            self.hidden_timer(7, 3)
            if uVar1 < 21:
                self.drop_set(3135, 0)
                self.drop_set(3135, 0)
        elif a1 == 5336:
            self.add(3, 1)
            self.fn_1021cb70()
            return
        elif a1 == 5337:
            self.sub(4, 1)
            return
        elif a1 == 5338:
            self.add(2, 1)
            self.fn_1021cb70()
            return
        elif a1 == 5350:
            if self.get(8) < 4:
                self.add(8, 1)
            if self.get(8) == 4:
                self.hidden_timer(5, 5)
            self.players_status(6169, 6)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 109:
            if self.get(12) == 10:
                return
            iVar1 = 5
        elif a1 == 110:
            if self.get(12) == 10:
                return
            iVar1 = 6
        else:
            if a1 != 111:
                iVar1 = self.get(14)
                if (((iVar1 != 100) and ((iVar1 := self.get(5)), (iVar1 == 10))[-1]) and ((iVar1 := self.get(6)), (iVar1 == 10))[-1]) and ((iVar1 := self.get(7)), (iVar1 == 10))[-1]:
                    self.stop_timer(4)
                    self.brick_destroy(107)
                    self.mission_done(14)
                    self.mission_done(15)
                    self.mission_start(16)
                    self.notice(940)
                    self.timer(6, 10)
                    self.put(14, 100)
                return
            if self.get(12) == 10:
                return
            iVar1 = 7
        self.put(iVar1, 10)
        iVar1 = self.get(14)
        if (((iVar1 != 100) and ((iVar1 := self.get(5)), (iVar1 == 10))[-1]) and ((iVar1 := self.get(6)), (iVar1 == 10))[-1]) and ((iVar1 := self.get(7)), (iVar1 == 10))[-1]:
            self.stop_timer(4)
            self.brick_destroy(107)
            self.mission_done(14)
            self.mission_done(15)
            self.mission_start(16)
            self.notice(940)
            self.timer(6, 10)
            self.put(14, 100)

    def on_npc_click(self, a1, *rest):
        if a1 == 4009:
            if self.get(9) == 10:
                self.dialog(20000)
                return
            self.notice(200)
        elif a1 == 4112:
            if self.get(1) == 10:
                self.notice(500)
                return
            self.dialog(11000)

    def on_npc_answer(self, a1, a2, *rest):
        uVar1 = self.random(100)
        if a2 == 11001:
            if a1 == 4112:
                if self.get(1) == 10:
                    self.notice(500)
                    return
                self.stop_timer(2)
                self.timer(0, 1200)
                self.put(1, 10)
                self.put(13, 0)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105, 106, 107, 108, 109, 110, 111):
                    self.brick_create(x)
                self.spawn_group(1)
                if uVar1 < 50:
                    self.spawn(5355, 292, 367)
                    return
                self.spawn(5352, 292, 367)
        elif (a2 == 20001) and (a1 == 4009):
            self.put(11, 10)
            self.enter(98, 195, 184)

    def on_kill_pc_by(self, *rest):
        self.add(13, 1)

    def fn_1021cb70(self, *rest):
        if self.get(10) == 0:
            if self.get(2) == 12:
                self.notice(900)
                self.mission_done(10)
                self.mission_start(11)
                self.brick_open(102)
                self.spawn_group(2)
                self.spawn_group(3)
                self.put(2, 0)
                self.put(3, 0)
                self.put(10, 10)
                return
        elif self.get(10) == 10:
            if self.get(2) == 16:
                if self.get(3) == 12:
                    self.notice(910)
                    self.mission_done(11)
                    self.mission_start(12)
                    self.brick_open(104)
                    self.spawn_group(4)
                    self.spawn_group(5)
                    self.put(2, 0)
                    self.put(3, 0)
                    self.put(10, 20)
                    return
        elif self.get(10) == 20:
            if self.get(3) == 16:
                self.notice(920)
                self.mission_done(12)
                self.mission_start(13)
                self.brick_open(105)
                self.spawn_group(6)
                self.spawn_group(7)
                self.spawn_group(8)
                self.put(2, 0)
                self.put(3, 0)
                self.put(10, 30)
                return
        elif self.get(10) == 30:
            if self.get(2) == 24:
                if self.get(3) == 18:
                    self.notice(930)
                    self.mission_done(13)
                    self.mission_start(14)
                    self.mission_start(15)
                    self.brick_open(106)
                    self.hidden_timer(4, 3)
                    self.put(2, 0)
                    self.put(3, 0)
                    self.put(10, 40)
