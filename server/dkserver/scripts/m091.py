"""Map_91_Tower_Indun_03.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034cae0)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(91, 219, 295)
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
                self.timer(0, 900)
                self.put(1, 10)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105, 106, 107, 108, 109, 110, 111):
                    self.brick_create(x)
                for a in ((5312, 256, 314), (5312, 250, 327), (5312, 250, 314), (5312, 252, 330), (5312, 247, 332), (5312, 252, 317),
                          (5312, 249, 302), (5312, 248, 307), (5312, 250, 294), (5312, 253, 302), (5312, 252, 291), (5312, 255, 297)):
                    self.spawn(*a)
                self.put(13, 0)
                if uVar1 < 50:
                    self.spawn(5355, 292, 367)
                    return
                self.spawn(5352, 292, 367)
                return
        elif a1 == 3:
            self.notice(300)
            return
        elif a1 == 4:
            for a in ((5311, 255, 265), (5311, 256, 250), (5311, 286, 265), (5311, 286, 250)):
                self.spawn(*a)
            self.add(4, 4)
            if 23 < self.get(4):
                self.notice(3000)
                self.mission_fail(14)
                self.mission_fail(15)
                self.put(12, 10)
                self.stop_timer(0)
                self.timer(1, 30)
                self.remove_all()
                return
            self.hidden_timer(4, 8)
            return
        elif a1 == 6:
            self.spawn(5309, 278, 177)
            self.notice(800)
            self.hidden_timer(3, 3)
        elif a1 == 7:
            if self.get(13) == 0:
                self.exp_party(1500000)
                self.notice(960)
                return
            self.notice(1300)
            return
        elif a1 == 8:
            if self.get(11) != 10:
                self.timer(1, 60)

    def on_kill_monster(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 5309:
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
        elif a1 == 5310:
            self.add(3, 1)
            self.fn_102170a0()
            return
        elif a1 == 5311:
            self.sub(4, 1)
            return
        elif a1 == 5312:
            self.add(2, 1)
            self.fn_102170a0()
            return
        elif a1 == 5350:
            if self.get(8) < 4:
                self.add(8, 1)
            if self.get(8) == 4:
                self.hidden_timer(5, 5)
            self.players_status(6169, 8)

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
                self.timer(0, 900)
                self.put(1, 10)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105, 106, 107, 108, 109, 110, 111):
                    self.brick_create(x)
                self.put(13, 0)
                for a in ((5312, 256, 314), (5312, 250, 327), (5312, 250, 314), (5312, 252, 330), (5312, 247, 332), (5312, 252, 317),
                          (5312, 249, 302), (5312, 248, 307), (5312, 250, 294), (5312, 253, 302), (5312, 252, 291), (5312, 255, 297)):
                    self.spawn(*a)
                if uVar1 < 50:
                    self.spawn(5355, 292, 367)
                    return
                self.spawn(5352, 292, 367)
        elif (a2 == 20001) and (a1 == 4009):
            self.put(11, 10)
            self.enter(92, 195, 184)

    def on_kill_pc_by(self, *rest):
        self.add(13, 1)

    def fn_102170a0(self, *rest):
        if self.get(10) == 0:
            if self.get(2) == 12:
                self.notice(900)
                self.mission_done(10)
                self.mission_start(11)
                self.brick_open(102)
                for a in ((5310, 272, 351), (5310, 262, 343), (5310, 262, 345), (5310, 281, 344), (5310, 281, 341), (5310, 273, 349),
                          (5310, 291, 352), (5310, 312, 348), (5310, 291, 348), (5310, 303, 345), (5310, 309, 347), (5310, 301, 341),
                          (5312, 269, 351), (5312, 265, 342), (5312, 261, 341), (5312, 259, 344), (5312, 278, 344), (5312, 278, 341),
                          (5312, 268, 347), (5312, 272, 346), (5312, 288, 348), (5312, 287, 351), (5312, 292, 350), (5312, 298, 342),
                          (5312, 310, 349), (5312, 312, 346), (5312, 302, 343), (5312, 299, 346)):
                    self.spawn(*a)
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
                    for a in ((5310, 321, 303), (5310, 327, 302), (5310, 331, 305), (5310, 324, 305), (5310, 321, 287), (5310, 330, 289),
                              (5310, 327, 287), (5310, 324, 289), (5310, 322, 272), (5310, 325, 270), (5310, 330, 270), (5310, 328, 273),
                              (5310, 322, 257), (5310, 326, 255), (5310, 328, 257), (5310, 330, 255), (5356, 323, 312), (5356, 329, 312),
                              (5356, 323, 296), (5356, 329, 296), (5356, 323, 280), (5356, 329, 280), (5356, 329, 264), (5356, 323, 264)):
                        self.spawn(*a)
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
                for a in ((5312, 318, 231), (5312, 321, 228), (5312, 317, 227), (5312, 304, 226), (5312, 288, 231), (5312, 305, 231),
                          (5312, 288, 227), (5312, 308, 228), (5312, 277, 231), (5312, 288, 220), (5312, 292, 220), (5312, 294, 217),
                          (5312, 276, 218), (5312, 274, 214), (5312, 279, 228), (5312, 274, 227), (5312, 261, 226), (5312, 247, 231),
                          (5312, 264, 222), (5312, 247, 219), (5312, 252, 229), (5312, 245, 215), (5312, 249, 215), (5312, 263, 219),
                          (5310, 316, 231), (5310, 291, 230), (5310, 319, 229), (5310, 301, 230), (5310, 300, 227), (5310, 292, 226),
                          (5310, 278, 214), (5310, 272, 218), (5310, 274, 230), (5310, 278, 225), (5310, 290, 218), (5310, 290, 216),
                          (5310, 266, 225), (5310, 247, 227), (5310, 260, 222), (5310, 251, 226), (5310, 252, 218), (5310, 244, 218)):
                    self.spawn(*a)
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
