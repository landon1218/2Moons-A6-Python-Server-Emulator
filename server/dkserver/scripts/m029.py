"""Guardian of The Seal.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 10345690)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 1:
            self.add(1, 100)
            self.fn_10168950()

    def on_npc_click(self, a1, *rest):
        if a1 == 2501:
            if self.get(1) < 100:
                self.fn_10168950()
                self.set_count(0, 1)
                self.mission_done(17)
                return
            self.move_party(50, 45)
            self.mission_done(17)
            self.set_count(0, 1)

    def fn_10168950(self, *rest):
        self.timer(0, 3600)
        self.move_party(50, 45)
        self.set_count(7, 1)
        self.notice(2000)
        self.notice(4000)
        self.mission_start(10)
        self.mission_start(12)
        self.stop_timer(1)


class Stage2(Script):
    def on_kill_monster(self, a1, *rest):
        if (2603 < a1) and (a1 < 2609):
            if self.count(2) < 50:
                self.add_count(2, 1)
                self.notice(1900)
                if 49 < self.count(2):
                    self.notice(1001)
                    self.notice(3003)
                    self.mission_done(10)
                    self.mission_start(20)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 304:
            self.move_party(50, 152)
            self.notice(3100)
            for a in ((2608, 50, 207), (2607, 46, 205), (2607, 53, 205), (2606, 42, 203), (2606, 57, 203), (2605, 46, 198), (2605, 53, 198),
                      (2605, 41, 181), (2605, 58, 181), (2604, 47, 176), (2604, 53, 176), (2607, 50, 179), (2606, 44, 174), (2606, 55, 174),
                      (2606, 43, 185), (2606, 56, 185), (2607, 39, 184), (2607, 61, 185)):
                self.spawn(*a)
            self.mission_done(12)

    def on_npc_click(self, a1, *rest):
        if a1 == 2502:
            if self.count(2) < 50:
                self.dialog(13000)
                return
            self.move(49, 227)
            self.notice(3000)
            self.set_count(1, 1)
        else:
            if a1 == 2503:
                self.move(98, 404)
                self.notice(3007)
                self.set_count(0, 2)
                self.set_count(2, 0)
                self.notice(1002)
                self.notice(2010)
                self.notice(2001)
                self.dialog(41000)
                self.mission_start(19)
                self.mission_start(14)
                self.mission_done(20)
                for a in ((2609, 152, 406), (2609, 152, 403), (2610, 154, 405), (2610, 154, 404), (2611, 151, 409), (2611, 151, 400),
                          (2609, 166, 411), (2609, 166, 410), (2610, 168, 412), (2610, 168, 409), (2611, 170, 412), (2611, 170, 410),
                          (2609, 164, 398), (2609, 164, 396), (2610, 166, 398), (2610, 166, 395), (2611, 168, 397), (2611, 168, 396),
                          (2609, 186, 406), (2609, 186, 404), (2610, 187, 407), (2610, 187, 403), (2611, 189, 406), (2611, 189, 404),
                          (2609, 216, 406), (2609, 216, 402), (2610, 218, 405), (2610, 218, 404), (2611, 220, 407), (2611, 220, 402),
                          (2609, 228, 424), (2609, 230, 424), (2610, 226, 427), (2610, 231, 426), (2611, 227, 428), (2611, 230, 428),
                          (2609, 226, 450), (2609, 231, 450), (2610, 226, 452), (2610, 231, 452), (2611, 227, 453), (2611, 230, 453),
                          (2611, 228, 452), (2609, 220, 439), (2609, 222, 440), (2609, 236, 440), (2609, 237, 439), (2610, 218, 441),
                          (2610, 222, 443), (2610, 236, 442), (2610, 240, 440), (2611, 219, 442), (2611, 240, 443)):
                    self.spawn(*a)
                return
            if a1 == 2504:
                self.move(49, 207)
                self.notice(3000)

    def on_npc_answer(self, a1, a2, *rest):
        if (a2 == 12001) and (a1 == 2502):
            self.move(49, 227)
            self.notice(3000)
            self.set_count(1, 1)


class Stage3(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 in (2609, 2610, 2611):
            if self.count(2) < 50:
                if self.count(2) < 49:
                    self.add_count(2, 1)
                    self.notice(1901)
                    return
                if self.count(2) == 49:
                    self.set_count(2, 50)
                    self.notice(1901)
                    self.mission_done(19)
                    self.notice(1007)
        elif a1 in (2612, 2613):
            self.set_count(3, 2)
            self.notice(1003)

    def on_npc_click(self, a1, *rest):
        if a1 == 2502:
            self.move(49, 227)
            return
        elif a1 == 2503:
            self.move(98, 404)
            self.notice(1002)
            self.dialog(41000)
            return
        elif a1 == 2505:
            if self.count(2) < 100:
                if 49 < self.count(2):
                    self.dialog(14000)
                    return
                self.dialog(43000)
                return
            a1 = 476
            iVar1 = 229
        elif a1 == 2507:
            if self.count(3) < 2:
                self.dialog(46000)
                self.notice(3102)
                return
            a1 = 454
            iVar1 = 229
        elif a1 == 2508:
            if 0 < self.count(4):
                self.dialog(16000)
                return
            self.dialog(15000)
            return
        elif a1 == 2509:
            if self.count(0) == 2:
                if self.count(3) < 2:
                    self.dialog(18000)
                    self.notice(1006)
                    self.mission_start(11)
                    return
                self.set_count(0, 3)
                self.notice(1400)
                self.mission_remove(14)
                self.mission_start(13)
                self.mission_start(14)
                self.set_count(2, 0)
                self.set_count(3, 0)
                self.set_count(4, 0)
                self.notice(2011)
                self.notice(2002)
                self.move(249, 390)
                for a in ((2614, 248, 350), (2615, 247, 349), (2615, 250, 349), (2616, 248, 347), (2614, 272, 347), (2615, 275, 348),
                          (2615, 275, 345), (2616, 276, 346), (2614, 304, 346), (2615, 307, 348), (2615, 307, 345), (2616, 308, 347),
                          (2614, 308, 366), (2615, 306, 367), (2615, 310, 367), (2616, 307, 368), (2616, 309, 368), (2614, 307, 388),
                          (2615, 304, 388), (2615, 308, 390), (2616, 304, 390), (2616, 306, 391), (2614, 322, 385), (2615, 323, 387),
                          (2615, 325, 385), (2616, 325, 387), (2614, 343, 399), (2615, 341, 400), (2615, 345, 400), (2616, 343, 401),
                          (2616, 355, 424), (2615, 354, 425), (2615, 354, 422), (2614, 352, 424), (2614, 377, 423), (2615, 380, 425),
                          (2615, 380, 421), (2616, 380, 424), (2616, 380, 423), (2614, 290, 417), (2615, 286, 417), (2615, 292, 421),
                          (2616, 288, 419), (2616, 289, 420)):
                    self.spawn(*a)
                return
            a1 = 390
            iVar1 = 249
        else:
            return
        self.move(iVar1, a1)
        self.notice(3000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 14001:
            if a1 == 2505:
                if self.count(2) < 50:
                    self.dialog(42000)
                if 49 < self.count(2):
                    self.set_count(2, 100)
                    self.move(229, 476)
                    for a in ((2610, 225, 485), (2610, 232, 485), (2610, 234, 484), (2610, 222, 484), (2611, 227, 484), (2611, 230, 484),
                              (2609, 223, 478), (2609, 234, 478), (2609, 234, 476), (2609, 223, 476)):
                        self.spawn(*a)
        elif (a2 == 15001) and (a1 == 2508):
            if self.random(100) < 30:
                self.set_count(3, 2)
                self.set_count(4, 1)
                self.notice(3001)
                self.mission_done(11)
                self.notice(1003)
                return
            if self.random(100) < 30:
                iVar2 = 2612
            else:
                iVar2 = 2613
            self.spawn(iVar2, 228, 476)
            self.notice(1004)
            self.notice(3001)
            self.set_count(3, 1)
            self.set_count(4, 1)
            self.mission_done(11)


class Stage4(Script):
    def on_timer(self, a1, *rest):
        if a1 == 3:
            if 0 < self.count(3):
                if 0 < self.count(2):
                    self.sub_count(2, 1)
                    self.notice(1200)
            self.timer(3, 30)

    def on_kill_monster(self, a1, *rest):
        if (2613 < a1) and (a1 < 2617):
            if self.count(2) < 50:
                if 0 < self.count(3):
                    self.add_count(2, 1)
                    self.notice(1010)

    def on_npc_click(self, a1, *rest):
        if a1 == 2502:
            self.move(49, 227)
            return
        elif a1 == 2503:
            self.move(98, 404)
            self.notice(1002)
            self.dialog(41000)
            return
        elif a1 == 2505:
            a1 = 476
            iVar1 = 229
        elif a1 == 2507:
            a1 = 454
            iVar1 = 229
        elif a1 == 2509:
            a1 = 390
            iVar1 = 249
        elif a1 == 2510:
            a1 = 405
            iVar1 = 229
        elif a1 == 2511:
            if self.count(8) == 0:
                if self.count(5) != 2:
                    self.dialog(22000)
                    return
            elif self.count(5) != 1:
                self.dialog(20000)
                self.set_count(5, 1)
                return
            self.dialog(21000)
            return
        elif a1 == 2512:
            if self.count(8) == 1:
                if self.count(6) != 2:
                    self.dialog(23000)
                    return
            elif self.count(6) != 1:
                self.dialog(20000)
                self.set_count(6, 1)
                return
            self.dialog(21000)
            return
        elif a1 == 2513:
            if self.count(0) < 4:
                if self.count(3) < 1:
                    self.dialog(25000)
                    self.notice(1005)
                    return
                if self.has_item(6086) != 0:
                    self.take(6086, 1)
                    for a in ((0, 4), (5, 0), (6, 0), (3, 0)):
                        self.set_count(*a)
                    for x in (1300, 2012, 2003, 3000):
                        self.notice(x)
                    self.mission_done(13)
                    self.move(348, 346)
                    for a in ((2618, 362, 348), (2618, 362, 345), (2618, 378, 348), (2618, 378, 346), (2618, 397, 348), (2618, 397, 346),
                              (2618, 418, 348), (2618, 418, 346), (2618, 439, 348), (2618, 439, 347), (2617, 364, 348), (2617, 364, 346),
                              (2617, 364, 345), (2617, 381, 348), (2617, 380, 347), (2617, 380, 346), (2617, 400, 348), (2617, 400, 347),
                              (2617, 400, 346), (2617, 420, 349), (2617, 420, 346), (2617, 420, 345), (2617, 441, 351), (2617, 441, 343),
                              (2617, 434, 352), (2617, 434, 342), (2617, 370, 347), (2617, 388, 347), (2617, 409, 347), (2617, 434, 347),
                              (2617, 370, 346), (2617, 387, 346), (2617, 408, 346), (2619, 442, 328), (2619, 442, 308), (2619, 441, 284),
                              (2619, 427, 271), (2619, 402, 271), (2621, 400, 273), (2621, 400, 270), (2621, 426, 273), (2621, 426, 269),
                              (2621, 439, 281), (2621, 447, 282), (2621, 438, 306), (2621, 446, 305), (2621, 439, 326), (2621, 448, 326),
                              (2621, 439, 339), (2621, 447, 341)):
                        self.spawn(*a)
                    return
                self.dialog(24000)
                return
            a1 = 346
            iVar1 = 348
        else:
            return
        self.move(iVar1, a1)
        self.notice(3007)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 22001:
            if a1 != 2511:
                return
            if self.get(1) == 100:
                return
            if self.exchange(6086, 6087) == 1:
                self.give(6086, 1)
                self.give(6087, 1)
                self.put(1, 100)
                self.set_count(3, 1)
                self.timer(3, 30)
                self.notice(1011)
                self.set_count(4, 0)
                self.set_count(5, 2)
                self.mission_done(14)
                self.mission_start(18)
                self.mission_start(15)
                for a in ((2614, 291, 415), (2615, 280, 417), (2615, 296, 425), (2615, 283, 423), (2615, 290, 427), (2616, 286, 414),
                          (2616, 296, 420), (2616, 300, 399), (2616, 308, 379), (2616, 307, 362), (2616, 314, 346), (2614, 311, 346),
                          (2614, 308, 366), (2614, 308, 383), (2614, 297, 403), (2615, 297, 399), (2615, 301, 401), (2615, 305, 381),
                          (2615, 310, 381), (2615, 306, 363), (2615, 310, 364), (2615, 313, 344)):
                    self.spawn(*a)
                return
        else:
            if a2 != 23001:
                return
            if a1 != 2512:
                return
            if self.get(2) == 100:
                return
            if self.exchange(6086, 6087) == 1:
                self.give(6086, 1)
                self.give(6087, 1)
                self.put(2, 100)
                self.set_count(3, 1)
                self.timer(3, 30)
                self.notice(1011)
                self.set_count(4, 0)
                self.set_count(6, 2)
                self.mission_done(14)
                self.mission_start(18)
                self.mission_start(15)
                for a in ((2614, 321, 347), (2615, 323, 348), (2615, 323, 345), (2616, 324, 347), (2614, 308, 357), (2615, 306, 356),
                          (2615, 310, 356), (2616, 308, 355), (2614, 317, 382), (2615, 314, 383), (2615, 316, 379), (2616, 315, 381),
                          (2614, 342, 396), (2615, 338, 396), (2615, 342, 393), (2616, 340, 395), (2614, 349, 423), (2615, 347, 425),
                          (2615, 347, 422), (2616, 346, 423), (2614, 378, 424), (2615, 381, 429), (2615, 381, 418), (2616, 386, 427),
                          (2616, 386, 420), (2615, 377, 426), (2615, 377, 421)):
                    self.spawn(*a)
                return
        self.dialog(47000)


class Stage5(Script):
    def on_timer(self, a1, *rest):
        if a1 == 3:
            if 0 < self.count(2):
                self.sub_count(2, 1)
                self.notice(1200)
            self.timer(3, 30)

    def on_kill_monster(self, a1, *rest):
        if (2616 < a1) and (a1 < 2622):
            if self.count(2) < 50:
                if self.count(6) == 100:
                    self.add_count(2, 2)
                    self.notice(1012)
                    return
                if self.count(6) < 100:
                    self.add_count(2, 1)
                    self.notice(1010)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 301:
            self.move_party(332, 272)
            self.notice(2005)
        else:
            if a1 == 302:
                self.move_party(354, 272)
                self.notice(3100)
                self.spawn(2621, 345, 274)
                self.spawn(2621, 345, 269)
                self.spawn(2619, 349, 272)
                return
            if a1 == 303:
                self.move_party(378, 272)
                self.notice(3100)
                self.spawn(2619, 375, 272)
                self.spawn(2621, 369, 273)
                self.spawn(2621, 369, 270)

    def on_npc_click(self, a1, *rest):
        if a1 == 2502:
            self.move(49, 227)
            return
        elif a1 == 2503:
            self.move(98, 404)
            self.notice(1002)
            self.dialog(41000)
            return
        elif a1 == 2505:
            self.notice(3007)
            self.move(229, 476)
            return
        elif a1 == 2507:
            self.notice(3007)
            self.move(229, 454)
            return
        elif a1 == 2509:
            self.move(249, 390)
            return
        elif a1 == 2513:
            self.notice(3007)
            self.move(348, 346)
            return
        elif a1 == 2514:
            self.notice(3007)
            self.move(308, 346)
            return
        elif a1 == 2515:
            pass
        elif a1 == 2516:
            iVar1 = self.count(0)
            if (iVar1 < 5) and ((iVar1 := self.count(3)), (iVar1 != 1))[-1]:
                self.dialog(28000)
                return
            self.dialog(29000)
            return
        elif a1 == 2517:
            if 4 < self.count(0):
                self.move(10, 10)
                return
            if 0 < self.count(3):
                self.move(301, 71)
                self.set_count(0, 5)
                self.notice(2013)
                self.notice(2004)
                return
            self.dialog(31000)
            return
        else:
            return
        if 0 < self.count(4):
            self.dialog(27000)
            return
        if self.count(2) < 31:
            self.dialog(26000)
            self.set_count(6, 100)
            self.notice(3101)
            return
        self.dialog(44000)

    def on_npc_answer(self, a1, a2, *rest):
        if (a2 == 28001) and (a1 == 2516):
            if self.count(2) < 50:
                self.dialog(45000)
                return
            if self.has_item(6087) == 0:
                self.dialog(30000)
                return
            self.take(6087, 1)
            self.notice(1008)
            self.notice(3004)
            self.set_count(3, 1)
            self.stop_timer(3)
            self.mission_done(18)
            self.mission_done(15)
            self.mission_start(16)


class Stage6(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2601:
            self.remove(2602)
            self.remove(2603)
            self.dialog(40000)
            self.notice(2014)
            self.notice(3006)
            self.notice(4001)
            self.put(100, 100)
            self.stop_timer(0)
            self.timer(5, 60)
            self.mission_done(16)

    def on_npc_click(self, a1, *rest):
        if a1 == 2502:
            self.move(49, 227)
            return
        elif a1 == 2503:
            self.move(98, 404)
            self.notice(1002)
            self.dialog(41000)
            return
        elif a1 == 2505:
            self.notice(3007)
            self.move(229, 476)
            return
        elif a1 == 2507:
            self.notice(3007)
            self.move(229, 454)
            return
        elif a1 == 2509:
            self.move(249, 390)
            return
        elif a1 == 2513:
            self.notice(3007)
            self.move(348, 346)
            return
        elif a1 == 2514:
            self.notice(3007)
            self.move(308, 346)
            return
        elif a1 in (2517, 2519):
            self.move(301, 71)
            return
        elif a1 == 2518:
            pass
        elif a1 == 2521:
            self.dialog(91)
            return
        else:
            return
        if 0 < self.count(1):
            self.spawn(2601, 251, 72)
            self.put(100, 1)
            self.move(269, 72)
            self.set_count(1, 0)
            return
        self.move(269, 72)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 100:
            if a1 == 2521:
                if self.info_b0() == 0:
                    self.notice(400)
                    return
                if self.get(100) == 100:
                    if self.get(110) == 100:
                        self.dialog(110)
                        return
                    self.siege_04()
                    self.notice(300)
                    self.put(110, 100)
                    return
                if self.get(100) != 100:
                    self.dialog(120)
                    return
        elif a2 == 200:
            if a1 == 2521:
                if self.get(110) == 100:
                    self.expel()
                    return
                if self.get(110) != 100:
                    self.dialog(220)
        elif a2 == 221:
            if a1 == 2521:
                self.expel()


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4, Stage5, Stage6,)
    def can_enter(self, *rest):
        if self.has_item(6086) < 1:
            if self.has_item(6087) < 1:
                if self.has_item(6095) < 1:
                    self.enter(29, 50, 26)
                    return 1
        return 0

    def on_create(self, *rest):
        self.timer(1, 300)
        self.notice(1000)
        self.mission_start(17)
        a0 = self.random(2)
        self.set_count(8, a0)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.notice(3001)
            self.notice(3005)
            self.notice(4002)
            self.stop_timer(0)
            self.remove_all()
            self.timer(5, 60)
        else:
            if a1 == 5:
                self.close()
                return
            iVar1 = self.count(0)
            piVar2 = self.fn_10168060(iVar1)
            if piVar2 != 0:
                piVar2.on_timer(a1)

    def on_kill_monster(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(1)
        elif iVar2 == 2:
            piVar3 = self.kid(2)
        elif iVar2 == 3:
            piVar3 = self.kid(3)
        elif iVar2 == 4:
            piVar3 = self.kid(4)
        elif iVar2 == 5:
            piVar3 = self.kid(5)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_kill_monster(*a)

    def on_destroy_brick(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(1)
        elif iVar2 == 2:
            piVar3 = self.kid(2)
        elif iVar2 == 3:
            piVar3 = self.kid(3)
        elif iVar2 == 4:
            piVar3 = self.kid(4)
        elif iVar2 == 5:
            piVar3 = self.kid(5)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_destroy_brick(*a)

    def on_npc_click(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(1)
        elif iVar2 == 2:
            piVar3 = self.kid(2)
        elif iVar2 == 3:
            piVar3 = self.kid(3)
        elif iVar2 == 4:
            piVar3 = self.kid(4)
        elif iVar2 == 5:
            piVar3 = self.kid(5)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_npc_click(*a)

    def on_npc_answer(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(1)
        elif iVar2 == 2:
            piVar3 = self.kid(2)
        elif iVar2 == 3:
            piVar3 = self.kid(3)
        elif iVar2 == 4:
            piVar3 = self.kid(4)
        elif iVar2 == 5:
            piVar3 = self.kid(5)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_npc_answer(*a)

    def on_leave_guild_master(self, *a):
        if self.get(100) != 100:
            for x in (3001, 3005, 4002, 500):
                self.notice(x)
            self.stop_timer(0)
            self.stop_timer(3)
            self.remove_all()
            self.timer(5, 60)
            iVar1 = self.count(0)
            piVar2 = self.fn_10168060(iVar1)
            if piVar2 != 0:
                piVar2.on_leave_guild_master(*a)

    def fn_10168060(self, a1, *rest):
        if a1 == 1:
            return self.kid(1)
        elif a1 == 2:
            return self.kid(2)
        elif a1 == 3:
            return self.kid(3)
        elif a1 == 4:
            return self.kid(4)
        elif a1 == 5:
            return self.kid(5)
        else:
            return self.kid(0)
