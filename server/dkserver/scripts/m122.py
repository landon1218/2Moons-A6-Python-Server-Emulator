"""Map_122_Under_Crespo_Indun_S.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034ede0)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.timer(0, 1200)
            self.brick_destroy(101)
            self.notice(2000)
            for x in (102, 103, 104, 105):
                self.brick_create(x)
            for a in ((5604, 384, 265), (5605, 385, 276), (5606, 374, 277), (5604, 377, 288), (5605, 373, 298), (5606, 368, 309), (5604, 363, 318),
                      (5605, 355, 325), (5606, 342, 330), (5604, 333, 332), (5605, 323, 333), (5606, 311, 341), (5604, 307, 334), (5605, 286, 391),
                      (5606, 285, 383), (5604, 294, 388), (5605, 293, 376), (5606, 301, 380), (5604, 305, 390), (5605, 405, 365), (5606, 397, 366),
                      (5604, 395, 376), (5605, 391, 360), (5606, 380, 360), (5604, 372, 354), (5605, 327, 296), (5606, 314, 282), (5604, 289, 276),
                      (5605, 277, 282), (5606, 269, 297), (5604, 305, 271), (5605, 277, 259), (5606, 266, 257), (5604, 255, 260), (5605, 245, 264),
                      (5606, 238, 276), (5604, 235, 287), (5605, 238, 298), (5606, 244, 313), (5604, 248, 324), (5605, 251, 336), (5606, 247, 349),
                      (5604, 250, 359), (5605, 240, 357), (5606, 200, 325), (5604, 201, 315), (5605, 209, 320), (5606, 218, 320), (5604, 297, 251),
                      (5605, 298, 241), (5606, 306, 226), (5604, 323, 224), (5605, 300, 216), (5606, 295, 195), (5604, 285, 181), (5605, 275, 173),
                      (5606, 266, 166), (5604, 254, 166), (5605, 251, 154), (5606, 322, 150), (5604, 317, 160), (5605, 330, 157), (5606, 264, 125),
                      (5604, 261, 134), (5605, 255, 128), (5606, 241, 132), (5604, 228, 139), (5605, 221, 149), (5606, 217, 157), (5604, 220, 164),
                      (5605, 221, 173), (5606, 225, 182), (5604, 225, 196), (5605, 229, 203), (5606, 239, 201), (5604, 247, 203), (5605, 255, 199),
                      (5606, 262, 200), (5604, 185, 196), (5605, 175, 205), (5606, 186, 207), (5604, 193, 216), (5605, 198, 227), (5606, 208, 225),
                      (5604, 218, 214), (5605, 196, 239), (5606, 187, 249), (5604, 178, 259), (5605, 168, 264), (5606, 110, 302), (5604, 117, 292),
                      (5605, 126, 292), (5606, 133, 303), (5604, 120, 306), (5605, 200, 102), (5606, 208, 114), (5604, 194, 112), (5605, 200, 119),
                      (5606, 190, 127), (5605, 180, 141)):
                self.spawn(*a)
        elif a1 == 3:
            self.stop_timer(3)
            self.timer(3, 300)
            self.put(6, 0)
            self.remove(5607)
            self.remove(5607)
            self.spawn(5607, 291, 382)
            self.spawn(5607, 119, 297)
            self.notice(200)

    def on_kill_monster(self, a1, *rest):
        if 5603 < a1:
            if a1 < 5607:
                self.add(1, 1)
                if self.get(1) == 100:
                    self.notice(900)
                    self.dark_points_give(1000)
                    self.dark_points_give2(1000)
                    self.exp_party(1500000)
            elif a1 == 5607:
                self.add(6, 1)
                if self.get(6) == 1:
                    self.stop_timer(3)
                    self.timer(3, 5)
                    return
                if self.get(6) == 2:
                    self.stop_timer(3)
                    self.add(7, 10)
                    self.notice(300)
                    self.mission_done(11)
                    self.fn_10233020(12)
                    self.exp_party(500000)
                    self.set_count(0, 2)

    def on_npc_click(self, a1, *rest):
        if a1 == 1225:
            self.dialog(40000)
            return
        elif a1 == 1226:
            self.dialog(10000)
            return
        elif a1 == 1227:
            self.dialog(11000)
            return
        elif a1 == 1228:
            self.dialog(12000)
            return
        elif a1 == 1229:
            self.dialog(13000)
            return
        elif a1 == 1230:
            self.dialog(14000)
            return
        elif a1 == 1231:
            self.dialog(15000)
            return
        elif a1 == 1232:
            self.dialog(16000)
            return
        elif a1 == 1233:
            self.dialog(17000)
            return
        elif a1 == 1234:
            self.dialog(18000)
            return
        elif a1 == 1235:
            self.dialog(19000)
            return
        elif a1 == 1236:
            self.dialog(20000)
            return
        elif a1 == 1237:
            self.dialog(30000)
            return
        elif a1 == 1238:
            self.dialog(31000)
            return
        elif a1 == 1243:
            self.dialog(21000)
            return
        elif a1 == 1244:
            self.dialog(22000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 16002:
            if a2 == 16001:
                if a1 == 1232:
                    self.move(328, 152)
                    return
            elif a2 < 13002:
                if a2 == 13001:
                    if a1 == 1229:
                        self.move(117, 311)
                        return
                else:
                    if a2 == 10001:
                        bVar2 = a1 == 1226
                    else:
                        if a2 == 11001:
                            if a1 != 1227:
                                return
                            self.move(402, 372)
                            return
                        if a2 != 12001:
                            return
                        bVar2 = a1 == 1228
                    if bVar2:
                        self.move(298, 394)
                        return
            elif a2 == 14001:
                if a1 == 1230:
                    self.move(245, 360)
                    return
            elif (a2 == 15001) and (a1 == 1231):
                self.move(117, 311)
                return
        elif a2 < 20002:
            if a2 == 20001:
                if a1 == 1236:
                    if self.get(7) == 10:
                        self.move(152, 171)
                        return
                    self.notice(400)
                    return
            elif a2 == 17001:
                if a1 == 1233:
                    self.move(246, 157)
                    return
            elif a2 == 18001:
                if a1 == 1234:
                    self.move(206, 103)
                    return
            elif (a2 == 19001) and (a1 == 1235):
                self.move(266, 129)
                return
        else:
            if a2 == 21001:
                if a1 != 1243:
                    return
                self.add_count(3, 1)
                if self.count(3) != 1:
                    self.dialog(25000)
                    return
                if self.count(4) == 0:
                    return
                self.mission_done(10)
                self.fn_10233020(11)
                self.spawn(5607, 291, 382)
                a2 = 297
                iVar1 = 119
            else:
                if a2 != 22001:
                    return
                if a1 != 1244:
                    return
                self.add_count(4, 1)
                if self.count(4) != 1:
                    self.dialog(25000)
                    return
                if self.count(3) == 0:
                    return
                self.mission_done(10)
                self.fn_10233020(11)
                self.spawn(5607, 119, 297)
                a2 = 382
                iVar1 = 291
            self.spawn(5607, iVar1, a2)
            self.timer(3, 300)

    def fn_10233020(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 == 3:
            self.notice(1000)
            self.hidden_timer(9, 10)
            return
        elif a1 == 4:
            self.timer(1, 10)
            self.remove_all()
            self.notice(3000)
            return
        elif a1 == 5:
            pass
        elif a1 == 6:
            self.brick_create(108)
            self.hidden_timer(7, 3)
            return
        elif a1 == 7:
            for x in (102, 103, 104, 105):
                self.brick_destroy(x)
            for x in (109, 110, 111, 112, 113, 114, 115, 116):
                self.brick_create(x)
            self.hidden_timer(8, 3)
            return
        elif a1 == 8:
            self.notice(1200)
            self.brick_destroy(107)
            self.brick_create(117)
            self.brick_destroy(114)
            self.spawn(5603, 106, 157)
            self.brick_destroy(100)
            self.stop_timer(0)
            self.timer(4, 900)
            return
        elif a1 == 9:
            self.brick_create(106)
            self.notice(1100)
            self.hidden_timer(5, 2)
            return
        else:
            return
        if self.get(5) != 10:
            self.brick_create(107)
            self.hidden_timer(6, 8)
            return
        self.timer(1, 90)
        self.remove_all()

    def on_kill_monster(self, a1, *rest):
        if a1 == 5600:
            self.brick_destroy(113)
            a2 = 157
            a1 = 122
            iVar1 = 5602
        elif a1 == 5601:
            self.brick_destroy(115)
            a2 = 182
            a1 = 106
            iVar1 = 5600
        elif a1 == 5602:
            self.add(4, 1)
            if self.get(4) != 4:
                return
            self.stop_timer(4)
            self.add(5, 10)
            self.hidden_timer(5, 1)
            self.notice(1300)
            self.mission_done(13)
            self.brick_destroy(118)
            self.dark_points_give(8000)
            self.dark_points_give2(1000)
            self.exp_party(2000000)
            return
        elif a1 == 5603:
            self.brick_destroy(116)
            a2 = 184
            a1 = 121
            iVar1 = 5601
        elif a1 in (5604, 5605, 5606):
            self.add(1, 1)
            iVar1 = self.get(1)
            if iVar1 == 100:
                self.notice(900)
                self.dark_points_give(1000)
                self.dark_points_give2(1000)
                self.exp_party(1500000)
                return
            return
        else:
            return
        self.spawn(iVar1, a1, a2)
        self.add(4, 1)

    def on_npc_click(self, a1, *rest):
        if a1 == 1225:
            self.dialog(40000)
            return
        elif a1 == 1226:
            self.dialog(10000)
            return
        elif a1 == 1227:
            self.dialog(11000)
            return
        elif a1 == 1228:
            self.dialog(12000)
            return
        elif a1 == 1229:
            self.dialog(13000)
            return
        elif a1 == 1230:
            self.dialog(14000)
            return
        elif a1 == 1231:
            self.dialog(15000)
            return
        elif a1 == 1232:
            self.dialog(16000)
            return
        elif a1 == 1233:
            self.dialog(17000)
            return
        elif a1 == 1234:
            self.dialog(18000)
            return
        elif a1 == 1235:
            self.dialog(19000)
            return
        elif a1 == 1236:
            self.dialog(20000)
            return
        elif a1 == 1237:
            self.dialog(30000)
            return
        elif a1 == 1238:
            self.dialog(31000)
            return
        elif a1 == 1243:
            self.dialog(21000)
            return
        elif a1 == 1244:
            self.dialog(22000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 17002:
            if a2 == 17001:
                if a1 != 1233:
                    return
                self.move(246, 157)
                return
            if a2 < 13002:
                if a2 == 13001:
                    if a1 != 1229:
                        return
                    self.move(117, 311)
                    return
                if a2 == 10001:
                    bVar2 = a1 == 1226
                else:
                    if a2 == 11001:
                        if a1 != 1227:
                            return
                        self.move(402, 372)
                        return
                    if a2 != 12001:
                        return
                    bVar2 = a1 == 1228
                if not bVar2:
                    return
                self.move(298, 394)
                return
            if a2 == 14001:
                if a1 != 1230:
                    return
                self.move(245, 360)
                return
            if a2 == 15001:
                if a1 != 1231:
                    return
                self.move(117, 311)
                return
            if a2 != 16001:
                return
            if a1 != 1232:
                return
            self.move(328, 152)
            return
        if a2 < 30002:
            if a2 != 30001:
                if a2 == 18001:
                    if a1 != 1234:
                        return
                    self.move(206, 103)
                    return
                if a2 == 19001:
                    if a1 != 1235:
                        return
                    self.move(266, 129)
                    return
                if a2 != 20001:
                    return
                if a1 != 1236:
                    return
                self.move(152, 171)
                return
            if a1 != 1237:
                return
            self.add_count(1, 1)
            if self.count(1) != 1:
                self.dialog(35000)
                return
            iVar1 = self.count(2)
        else:
            if a2 != 31001:
                if a2 != 40001:
                    return
                if self.get(5) == 10:
                    if self.has_room(6008) == 0:
                        self.notice(110)
                        return
                    self.give(6008, 5)
                self.expel()
                return
            if a1 != 1238:
                return
            self.add_count(2, 1)
            if self.count(2) != 1:
                self.dialog(35000)
                return
            iVar1 = self.count(1)
        if iVar1 != 0:
            self.mission_done(12)
            self.fn_10233020(13)
            self.hidden_timer(3, 3)

    def fn_10233020(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)


class Main(Script):
    KIDS = (Stage1, Stage2,)
    def can_enter(self, *rest):
        if self.level() < 151:
            return 0
        if self.admitted() == 0:
            if self.dark_points() < 3000:
                self.notice_to(100)
                return 0
            self.dark_points_take(3000)
            self.admit()
        self.enter(122, 410, 240)
        return 1

    def on_create(self, *rest):
        self.timer(2, 60)
        if self.count(3) < 10:
            self.mission_start(10)
        self.set_count(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 10)
            self.remove_all()
            self.notice(3000)
        else:
            if a1 == 1:
                self.close()
                return
            iVar1 = self.count(0)
            if iVar1 == 1:
                piVar2 = self.kid(0)
            else:
                if iVar1 != 2:
                    return
                piVar2 = self.kid(1)
            if piVar2 != 0:
                piVar2.on_timer(a1)

    def on_kill_monster(self, *a):
        iVar1 = self.count(0)
        if iVar1 == 1:
            piVar2 = self.kid(0)
        else:
            if iVar1 != 2:
                return
            piVar2 = self.kid(1)
        if piVar2 == 0:
            return
        piVar2.on_kill_monster(*a)

    def on_destroy_brick(self, *a):
        iVar1 = self.count(0)
        if iVar1 == 1:
            piVar2 = self.kid(0)
        else:
            if iVar1 != 2:
                return
            piVar2 = self.kid(1)
        if piVar2 == 0:
            return
        piVar2.on_destroy_brick(*a)

    def on_npc_click(self, *a):
        iVar1 = self.count(0)
        if iVar1 == 1:
            piVar2 = self.kid(0)
        else:
            if iVar1 != 2:
                return
            piVar2 = self.kid(1)
        if piVar2 == 0:
            return
        piVar2.on_npc_click(*a)

    def on_npc_answer(self, *a):
        iVar1 = self.count(0)
        if iVar1 == 1:
            piVar2 = self.kid(0)
        else:
            if iVar1 != 2:
                return
            piVar2 = self.kid(1)
        if piVar2 == 0:
            return
        piVar2.on_npc_answer(*a)
