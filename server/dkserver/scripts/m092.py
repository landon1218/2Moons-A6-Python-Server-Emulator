"""Map_92_Tower_Indun_04.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034cb80)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(92, 192, 184)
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
                self.put(20, 0)
                for a in ((5322, 225, 188), (5322, 232, 186), (5322, 226, 180), (5322, 229, 188), (5322, 229, 180), (5322, 229, 183),
                          (5322, 232, 183), (5322, 229, 185), (5322, 264, 185), (5322, 264, 189), (5322, 260, 188), (5322, 259, 183),
                          (5322, 259, 180), (5322, 264, 180), (5322, 264, 183), (5322, 259, 186), (5322, 225, 185), (5322, 225, 183),
                          (5322, 264, 192), (5322, 260, 192)):
                    self.spawn(*a)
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
                    self.spawn(5313, 264, 239)
                    self.put(18, 11)
                if self.get(18) == 11:
                    self.brick_open(111)
                    self.put(18, 12)
                    return
            if self.get(15) == 10:
                if self.get(16) == 10:
                    self.notice(800)
                    self.hidden_timer(3, 5)
                    self.spawn(5314, 319, 296)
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
                        self.exp_party(1500000)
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
                    self.spawn(5314, 319, 296)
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
                        self.exp_party(1500000)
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
        if a1 == 5313:
            if uVar1 < 21:
                self.drop_set(3136, 0)
            self.put(7, 10)
            self.notice(910)
            self.mission_done(11)
            self.mission_start(12)
            self.brick_open(103)
            for a in ((5321, 211, 220), (5321, 209, 222), (5321, 220, 226), (5321, 223, 224), (5321, 224, 227), (5321, 199, 222), (5321, 201, 224),
                      (5321, 213, 223), (5321, 197, 226), (5321, 201, 227), (5321, 202, 238), (5321, 201, 248), (5321, 201, 262), (5321, 202, 266),
                      (5321, 200, 235), (5321, 198, 238), (5321, 198, 246), (5321, 197, 250), (5321, 205, 262), (5321, 206, 264), (5321, 198, 283),
                      (5321, 198, 293), (5321, 212, 294), (5321, 217, 294), (5321, 217, 297), (5321, 198, 277), (5321, 202, 280), (5321, 202, 294),
                      (5321, 199, 296), (5321, 212, 298), (5321, 231, 296), (5321, 256, 297), (5321, 248, 294), (5321, 261, 293), (5321, 242, 294),
                      (5321, 257, 294), (5321, 260, 297), (5321, 230, 298), (5321, 228, 295), (5321, 244, 297)):
                self.spawn(*a)
            return
        elif a1 == 5314:
            if uVar1 < 21:
                self.drop_set(3136, 0)
                self.drop_set(3136, 0)
            self.mission_done(13)
            self.put(8, 10)
            self.put(17, 10)
            self.stop_timer(0)
            self.timer(5, 60)
            self.hidden_timer(3, 1)
        elif a1 in (5315, 5316):
            if self.get(4) < 23:
                self.add(4, 1)
                return
            if self.get(4) == 23:
                self.put(4, 24)
                self.notice(940)
                self.brick_open(107)
                self.remove(5320)
                for a in ((5318, 301, 328), (5318, 302, 327), (5318, 300, 326), (5318, 302, 326), (5318, 310, 328), (5318, 310, 328),
                          (5318, 310, 326), (5318, 311, 327), (5318, 301, 328), (5318, 302, 327), (5318, 300, 326), (5318, 302, 326),
                          (5318, 310, 328), (5318, 310, 328), (5318, 310, 326), (5318, 311, 327), (5318, 301, 328), (5318, 302, 327),
                          (5318, 300, 326), (5318, 302, 326), (5318, 310, 328), (5318, 310, 328), (5318, 310, 326), (5318, 311, 327)):
                    self.spawn(*a)
                return
        elif a1 == 5317:
            if self.get(6) < 23:
                self.add(6, 1)
            if self.get(6) == 23:
                self.notice(310)
                self.put(6, 24)
                self.put(15, 10)
                self.put(16, 10)
                self.hidden_timer(3, 1)
                return
        elif a1 == 5318:
            if self.get(5) < 23:
                self.add(5, 1)
                return
            if self.get(5) == 23:
                self.put(5, 24)
                self.notice(940)
                self.brick_open(108)
                self.remove(5319)
                for a in ((5317, 301, 265), (5317, 300, 265), (5317, 302, 264), (5317, 302, 266), (5317, 310, 266), (5317, 309, 265),
                          (5317, 311, 266), (5317, 310, 264), (5317, 301, 265), (5317, 300, 265), (5317, 302, 264), (5317, 302, 266),
                          (5317, 310, 266), (5317, 309, 265), (5317, 311, 266), (5317, 310, 264), (5317, 301, 265), (5317, 300, 265),
                          (5317, 302, 264), (5317, 302, 266), (5317, 310, 266), (5317, 309, 265), (5317, 311, 266), (5317, 310, 264)):
                    self.spawn(*a)
                return
        elif a1 == 5321:
            if self.get(3) < 39:
                self.add(3, 1)
                return
            if self.get(3) == 39:
                self.put(3, 40)
                self.mission_done(12)
                self.mission_start(13)
                self.notice(930)
                self.brick_open(106)
                return
        elif a1 == 5322:
            if self.get(2) < 19:
                self.add(2, 1)
                return
            if self.get(2) == 19:
                self.put(2, 20)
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
                        self.timer(0, 900)
                        self.stop_timer(2)
                        self.brick_open(101)
                        self.put(1, 10)
                        self.notice(2000)
                        for x in (102, 103, 104, 105, 106, 107, 108, 109, 110, 111):
                            self.brick_create(x)
                        self.put(20, 0)
                        for a in ((5322, 225, 188), (5322, 232, 186), (5322, 226, 180), (5322, 229, 188), (5322, 229, 180), (5322, 229, 183),
                                  (5322, 232, 183), (5322, 229, 185), (5322, 264, 185), (5322, 264, 189), (5322, 260, 188), (5322, 259, 183),
                                  (5322, 259, 180), (5322, 264, 180), (5322, 264, 183), (5322, 259, 186), (5322, 225, 185), (5322, 225, 183),
                                  (5322, 264, 192), (5322, 260, 192)):
                            self.spawn(*a)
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
                        for a in ((5316, 310, 309), (5316, 307, 309), (5316, 303, 310), (5316, 299, 309), (5316, 294, 309), (5316, 294, 305),
                                  (5316, 294, 285), (5316, 294, 282), (5316, 299, 282), (5316, 303, 282), (5316, 307, 282), (5316, 310, 282),
                                  (5315, 309, 285), (5315, 309, 305), (5315, 305, 285), (5315, 301, 305), (5315, 305, 306), (5315, 298, 306),
                                  (5315, 298, 285), (5315, 302, 285), (5315, 294, 301), (5315, 293, 297), (5315, 293, 293), (5315, 293, 288)):
                            self.spawn(*a)
                        self.put(14, 10)
                        return
                    self.notice(200)
                    return
        elif (a2 == 20001) and (a1 == 4013):
            if self.get(8) == 10:
                self.put(19, 10)
                self.enter(93, 248, 155)
                return
            self.notice(200)

    def on_kill_pc_by(self, *rest):
        self.add(20, 1)
