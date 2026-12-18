"""Map_93_Tower_Indun_05.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034cc20)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(93, 248, 162)
        return 1

    def on_map_move(self, *rest):
        if self.get(0) != 10:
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
                self.timer(0, 600)
                self.put(1, 10)
                self.brick_open(101)
                self.notice(2000)
                self.notice(950)
                for x in (100, 101, 102, 103, 104, 105):
                    self.brick_create(x)
                self.put(7, 0)
                for a in ((5324, 246, 234), (5324, 247, 243), (5324, 243, 235), (5324, 252, 243), (5324, 249, 243), (5324, 243, 243),
                          (5324, 249, 235), (5324, 243, 224), (5324, 249, 225), (5324, 246, 225), (5324, 253, 234), (5324, 252, 224),
                          (5324, 252, 212), (5324, 243, 212), (5324, 246, 212), (5324, 250, 212), (5324, 243, 201), (5324, 247, 201),
                          (5324, 249, 201), (5324, 252, 201)):
                    self.spawn(*a)
                return
        elif a1 == 3:
            self.brick_destroy(103)
            self.mission_start(11)
            return
        elif a1 == 4:
            self.notice(800)
            return
        elif a1 == 6:
            self.spawn(5325, 248, 308)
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
        if a1 == 5323:
            if self.get(4) == 19:
                self.mission_done(12)
                self.mission_start(13)
                self.brick_destroy(100)
                self.brick_create(107)
                self.notice(310)
                self.hidden_timer(8, 3)
                self.hidden_timer(4, 2)
                self.hidden_timer(6, 6)
                return
            if self.get(4) < 20:
                self.add(4, 1)
        elif a1 == 5324:
            if self.get(2) == 19:
                self.mission_done(10)
                self.mission_start(11)
                self.brick_destroy(102)
                self.hidden_timer(3, 3)
                return
            uVar1 = self.get(2)
            if uVar1 < 20:
                self.add(2, 1)
                return
        elif a1 == 5325:
            self.stop_timer(0)
            self.timer(1, 60)
            if self.get(5) == 10:
                if self.get(7) == 0:
                    if uVar1 < 21:
                        self.drop_set(3137, 0)
                        self.drop_set(3137, 0)
                    self.exp_party(2000000)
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
                        self.timer(0, 600)
                        self.put(1, 10)
                        self.brick_open(101)
                        self.notice(950)
                        self.notice(2000)
                        for x in (100, 101, 102, 103, 104):
                            self.brick_create(x)
                        self.stop_timer(2)
                        self.put(7, 0)
                        for a in ((5324, 246, 234), (5324, 247, 243), (5324, 243, 235), (5324, 252, 243), (5324, 249, 243), (5324, 243, 243),
                                  (5324, 249, 235), (5324, 243, 224), (5324, 249, 225), (5324, 246, 225), (5324, 253, 234), (5324, 252, 224),
                                  (5324, 252, 212), (5324, 243, 212), (5324, 246, 212), (5324, 250, 212), (5324, 243, 201), (5324, 247, 201),
                                  (5324, 249, 201), (5324, 252, 201)):
                            self.spawn(*a)
                        return
                elif a2 == 12001:
                    if self.get(3) != 10:
                        self.put(3, 10)
                        self.notice(960)
                        for a in ((5323, 230, 293), (5323, 234, 293), (5323, 238, 293), (5323, 241, 293), (5323, 246, 293), (5323, 249, 293),
                                  (5323, 253, 293), (5323, 257, 293), (5323, 262, 293), (5323, 265, 294), (5323, 231, 276), (5323, 235, 276),
                                  (5323, 239, 275), (5323, 241, 275), (5323, 245, 276), (5323, 250, 275), (5323, 254, 275), (5323, 257, 276),
                                  (5323, 261, 276), (5323, 265, 276)):
                            self.spawn(*a)
                        return
        elif a2 == 20001:
            if self.get(6) == 10:
                self.expel()

    def on_kill_pc_by(self, *rest):
        self.add(7, 1)
