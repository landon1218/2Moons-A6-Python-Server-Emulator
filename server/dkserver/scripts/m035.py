"""A Secret of Nunbais Shrine.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 103472d0)."""
from .base import Script


class Stage1(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2803:
            self.notice(12000)
            self.add_count(1, 1)
            self.mission_done(11)
            if self.count(3) < 12:
                self.mission_start(12)

    def on_npc_click(self, a1, *rest):
        if a1 == 2800:
            iVar1 = self.quest_state(1702)
            if (((iVar1 == 1) and ((iVar1 := self.has_item(6100)), (0 < iVar1))[-1]) and ((iVar1 := self.has_item(6101)), (0 < iVar1))[-1]) and ((iVar1 := self.has_item(6102)), (0 < iVar1))[-1]:
                self.dialog(10010)
                return
            self.dialog(10000)
            return
        elif a1 == 2801:
            if self.count(1) == 0:
                if self.get(90) == 100:
                    self.dialog(800)
                    return
                self.dialog(14000)
                return
            if 0 < self.count(1):
                self.dialog(13000)
                return
        elif a1 == 2802:
            if self.count(1) < 2:
                self.dialog(27000)
                return
            if 1 < self.count(1):
                self.dialog(26000)
                return
        elif a1 == 2803:
            if self.count(1) < 3:
                if self.get(90) != 100:
                    self.dialog(39000)
                    return
                if self.has_quest(1702) != 1:
                    return
                if self.has_item(6100) < 1:
                    return
                if self.has_item(6101) < 1:
                    return
                iVar1 = self.has_item(6102)
                bVar2 = 0
                iVar1 = iVar1 + -1
            else:
                iVar1 = self.count(1)
                bVar2 = 0
                iVar1 = iVar1 + -3
            if bVar2 == (iVar1 < 0):
                self.dialog(40000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 26002:
            if a2 == 26001:
                if a1 == 2802:
                    if self.count(1) == 2:
                        self.mission_done(13)
                        if self.count(3) < 14:
                            self.mission_start(14)
                        self.move(287, 258)
                        self.set_count(0, 3)
                        for a in ((2812, 344, 234), (2804, 340, 238), (2804, 352, 240), (2805, 354, 228), (2805, 338, 228), (2805, 346, 252),
                                  (2805, 328, 262), (2805, 320, 262)):
                            self.spawn(*a)
                        return
                    if 2 < self.count(1):
                        self.move(287, 258)
                        self.set_count(0, 3)
                        return
            elif a2 < 13002:
                if a2 == 13001:
                    if a1 == 2801:
                        if self.count(13) == 1:
                            self.move(290, 150)
                            self.set_count(0, 2)
                            return
                        if self.count(1) == 1:
                            for a in ((2800, 290, 142), (2800, 290, 110), (2800, 318, 146), (2800, 317, 117), (2800, 309, 67), (2800, 285, 65),
                                      (2800, 392, 74), (2800, 378, 69), (2800, 352, 179), (2800, 339, 179), (2801, 290, 91), (2801, 283, 64),
                                      (2801, 310, 62), (2801, 308, 89), (2801, 318, 90), (2801, 346, 74), (2801, 349, 100), (2801, 345, 141),
                                      (2801, 314, 120), (2801, 317, 148), (2801, 353, 184), (2801, 341, 187), (2802, 285, 58), (2802, 309, 63),
                                      (2802, 318, 145), (2802, 318, 118), (2803, 245, 125), (2803, 243, 120), (2803, 345, 180), (2804, 404, 120),
                                      (2804, 431, 67), (2804, 421, 66), (2804, 433, 82), (2804, 425, 80), (2804, 390, 45), (2804, 389, 38),
                                      (2805, 284, 122), (2805, 289, 100), (2805, 327, 90), (2805, 346, 88), (2805, 346, 65), (2805, 346, 50),
                                      (2805, 346, 112), (2805, 346, 130), (2805, 360, 100), (2805, 376, 105), (2805, 382, 123), (2805, 409, 132),
                                      (2805, 398, 131), (2805, 398, 115), (2805, 409, 115), (2805, 399, 118), (2805, 378, 73), (2805, 403, 74),
                                      (2805, 418, 79), (2805, 418, 71), (2805, 389, 54), (2805, 374, 54), (2805, 375, 29), (2805, 392, 30),
                                      (2806, 428, 73), (2823, 240, 123)):
                                self.spawn(*a)
                            self.move(290, 150)
                            self.set_count(0, 2)
                            self.set_count(13, 1)
                            return
                elif a2 == 10001:
                    if a1 == 2800:
                        if self.get(1) < 100:
                            if self.get(1) < 100:
                                if self.quest_state(1702) == 1:
                                    if 0 < self.has_item(6100):
                                        if 0 < self.has_item(6101):
                                            if 0 < self.has_item(6102):
                                                self.move(442, 205)
                                                self.mission_done(10)
                                                self.set_count(0, 1)
                                                self.fn_10179020(18)
                                                self.put(90, 100)
                                                self.stop_timer(1)
                                                self.timer(0, 1800)
                                                self.notice(2003)
                                                return
                                self.move(442, 205)
                                self.mission_done(10)
                                self.set_count(0, 1)
                                self.fn_10179020(11)
                                for a in ((2803, 293, 205), (2805, 270, 208), (2805, 288, 188), (2805, 290, 209), (2805, 288, 228), (2805, 330, 205),
                                          (2805, 354, 206), (2805, 365, 206), (2805, 376, 206), (2800, 436, 205), (2800, 430, 205), (2800, 421, 204),
                                          (2800, 414, 205), (2800, 409, 209), (2800, 400, 210), (2800, 389, 206), (2800, 277, 199), (2800, 280, 218),
                                          (2800, 296, 219), (2801, 274, 210), (2801, 296, 192), (2801, 306, 205), (2801, 391, 206), (2801, 404, 210),
                                          (2801, 419, 203)):
                                    self.spawn(*a)
                                self.stop_timer(1)
                                self.timer(0, 1800)
                                self.notice(2003)
                                self.add(1, 101)
                                return
                            self.dialog(11000)
                            return
                elif (a2 == 10002) and (a1 == 2800):
                    self.dialog(11000)
                    return
            elif (a2 == 13002) and (a1 == 2801):
                self.dialog(15000)
                return
        elif a2 == 26002:
            if a1 == 2802:
                self.dialog(28000)
        elif a2 == 40001:
            if a1 == 2803:
                if self.get(90) == 100:
                    if self.quest_state(1702) == 1:
                        if 0 < self.has_item(6100):
                            if 0 < self.has_item(6101):
                                if 0 < self.has_item(6102):
                                    self.mission_done(18)
                                    uVar3 = 19
                                    self.fn_10179020(uVar3)
                                    self.move(233, 207)
                                    self.set_count(0, 4)
                                    self.set_count(8, 1)
                                    for a in ((2804, 132, 196), (2804, 134, 217), (2804, 221, 160), (2804, 221, 254), (2804, 221, 208),
                                              (2805, 148, 215), (2805, 149, 198), (2805, 166, 208), (2805, 185, 208), (2805, 200, 208),
                                              (2805, 223, 195), (2805, 230, 220), (2805, 225, 237), (2805, 225, 253), (2805, 224, 178),
                                              (2805, 227, 160), (2807, 140, 201), (2807, 145, 220)):
                                        self.spawn(*a)
                                    return
                else:
                    if self.count(8) == 0:
                        self.mission_done(15)
                        uVar3 = 16
                        self.fn_10179020(uVar3)
                        self.move(233, 207)
                        self.set_count(0, 4)
                        self.set_count(8, 1)
                        for a in ((2804, 132, 196), (2804, 134, 217), (2804, 221, 160), (2804, 221, 254), (2804, 221, 208), (2805, 148, 215),
                                  (2805, 149, 198), (2805, 166, 208), (2805, 185, 208), (2805, 200, 208), (2805, 223, 195), (2805, 230, 220),
                                  (2805, 225, 237), (2805, 225, 253), (2805, 224, 178), (2805, 227, 160), (2807, 140, 201), (2807, 145, 220)):
                            self.spawn(*a)
                        return
                    if 0 < self.count(8):
                        self.move(233, 207)
                        self.set_count(0, 4)
                        return
        elif (a2 == 40002) and (a1 == 2803):
            self.dialog(41000)

    def fn_10179020(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)


class Stage2(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2802:
            self.add_count(2, 1)
            self.notice(300)
            if self.count(2) == 4:
                self.notice(3000)
                return
        elif a1 == 2804:
            self.add_count(3, 1)
            if self.count(3) == 1:
                self.notice(3100)
                return
        elif a1 == 2806:
            self.notice(3200)
            self.mission_done(12)
            if self.count(3) < 13:
                self.mission_start(13)
            self.add_count(1, 1)
            return
        elif a1 == 2811:
            self.add_count(5, 1)
            self.notice(5000)

    def on_destroy_brick(self, a1, *rest):
        if a1 in (307, 308, 309, 310, 311, 312, 313, 314):
            self.notice(2000)

    def on_npc_click(self, a1, *rest):
        if a1 == 2805:
            if self.count(2) < 4:
                self.dialog(18000)
                return
            if 3 < self.count(2):
                self.dialog(17000)
                return
        elif a1 == 2806:
            self.dialog(16000)
            return
        elif a1 == 2807:
            if self.count(3) < 1:
                self.dialog(20000)
                return
            if 0 < self.count(3):
                self.dialog(21000)
                return
        elif a1 == 2808:
            if self.count(1) < 2:
                self.dialog(21200)
                return
            if 1 < self.count(1):
                self.dialog(21100)
                return
        elif a1 == 2809:
            if self.count(1) < 2:
                self.dialog(23000)
                return
            if 1 < self.count(1):
                self.dialog(24000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 21003:
            if a2 == 21002:
                if a1 == 2807:
                    self.dialog(22000)
                    return
            elif a2 < 17002:
                if a2 == 17001:
                    if a1 == 2805:
                        self.move(345, 181)
                        return
                elif a2 == 16001:
                    if a1 == 2806:
                        self.move(345, 148)
                        return
                elif (a2 == 16002) and (a1 == 2806):
                    self.dialog(16100)
                    return
            elif a2 == 17002:
                if a1 == 2805:
                    self.dialog(19000)
                    return
            elif (a2 == 21001) and (a1 == 2807):
                self.move(370, 42)
                return
        elif a2 < 24002:
            if a2 == 24001:
                if a1 == 2809:
                    self.move(287, 183)
                    self.set_count(0, 1)
                    return
            elif (a2 == 21101) and (a1 == 2808):
                self.move(348, 42)
                return
        elif (a2 == 24002) and (a1 == 2809):
            self.dialog(25000)


class Stage3(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2810:
            self.mission_done(14)
            self.fn_10179020(15)
            self.add_count(1, 1)
            return
        elif a1 == 2812:
            self.add_count(5, 1)
            self.notice(5001)
            return
        elif a1 == 2815:
            self.notice(3300)
            iVar1 = 301
        elif a1 == 2816:
            self.notice(3400)
            iVar1 = 302
        elif a1 == 2817:
            self.add_count(4, 1)
            self.notice(400)
            if self.count(4) != 2:
                return
            if self.count(1) < 2:
                return
            self.notice(3500)
            iVar1 = 303
            self.brick_open(iVar1)
            self.notice(2001)
            self.add_count(1, 1)
            return
        elif a1 == 2818:
            self.notice(3600)
            iVar1 = 304
        elif a1 == 2819:
            self.notice(3700)
            iVar1 = 305
        elif a1 == 2820:
            self.add_count(10, 1)
            self.notice(500)
            if self.count(10) != 2:
                return
            if self.count(1) < 2:
                return
            self.notice(3800)
            iVar1 = 306
            self.brick_open(iVar1)
            self.notice(2001)
            self.add_count(1, 1)
            return
        else:
            return
        self.brick_open(iVar1)
        self.notice(2001)

    def on_npc_click(self, a1, *rest):
        if a1 == 2810:
            if self.count(6) == 1:
                self.dialog(29000)
                return
            if self.count(6) == 2:
                self.dialog(30000)
                return
            if self.count(6) == 3:
                self.dialog(31000)
                return
            if self.count(6) == 4:
                self.dialog(32000)
                return
            if self.count(6) == 5:
                self.dialog(33000)
        elif a1 == 2811:
            if self.count(1) < 3:
                self.dialog(37000)
                return
            if 2 < self.count(1):
                self.dialog(36000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 32002:
            if a2 != 32001:
                if a2 < 30003:
                    if a2 != 30002:
                        if a2 == 29001:
                            if a1 != 2810:
                                return
                            if self.count(9) == 0:
                                for a in ((2810, 264, 346), (2814, 384, 332), (2814, 256, 398), (2814, 388, 397), (2814, 324, 436)):
                                    self.spawn(*a)
                                iVar1 = 388
                                self.spawn(2806, iVar1, 340)
                                iVar1 = 404
                                self.spawn(2806, 388, iVar1)
                                iVar1 = 260
                                self.spawn(2807, iVar1, 404)
                                a2 = 436
                                iVar1 = 323
                                self.spawn(2807, iVar1, a2)
                                self.set_count(9, 1)
                                self.move(324, 341)
                                return
                        else:
                            if a2 == 29002:
                                if a1 != 2810:
                                    return
                                self.dialog(34000)
                                return
                            if a2 != 30001:
                                return
                            if a1 != 2810:
                                return
                            if self.count(9) == 0:
                                for a in ((2814, 264, 346), (2810, 384, 332), (2814, 256, 398), (2814, 388, 397), (2814, 324, 436)):
                                    self.spawn(*a)
                                iVar1 = 260
                                self.spawn(2806, iVar1, 340)
                                iVar1 = 404
                                self.spawn(2806, 388, iVar1)
                                iVar1 = 260
                                self.spawn(2807, iVar1, 404)
                                a2 = 436
                                iVar1 = 323
                                self.spawn(2807, iVar1, a2)
                                self.set_count(9, 1)
                                self.move(324, 341)
                                return
                        if self.count(9) != 1:
                            self.dialog(34000)
                            return
                        self.move(324, 341)
                        return
                else:
                    if a2 == 31001:
                        if a1 != 2810:
                            return
                        if self.count(9) != 0:
                            if self.count(9) != 1:
                                self.dialog(34000)
                                return
                            self.move(324, 341)
                            return
                        for a in ((2814, 264, 346), (2814, 384, 332), (2810, 256, 398), (2814, 388, 397), (2814, 324, 436), (2806, 260, 340),
                                  (2806, 388, 340)):
                            self.spawn(*a)
                        iVar1 = 388
                        self.spawn(2807, iVar1, 404)
                        a2 = 436
                        iVar1 = 323
                        self.spawn(2807, iVar1, a2)
                        self.set_count(9, 1)
                        self.move(324, 341)
                        return
                    if a2 != 31002:
                        return
                if a1 != 2810:
                    return
                self.dialog(34000)
                return
            if a1 != 2810:
                return
            if self.count(9) != 0:
                if self.count(9) != 1:
                    self.dialog(34000)
                    return
                self.move(324, 341)
                return
            for a in ((2814, 264, 346), (2814, 384, 332), (2814, 256, 398), (2810, 388, 397), (2814, 324, 436), (2806, 260, 340)):
                self.spawn(*a)
            iVar1 = 340
            self.spawn(2806, 388, iVar1)
            iVar1 = 260
            self.spawn(2807, iVar1, 404)
            a2 = 436
            iVar1 = 323
        else:
            if 33002 < a2:
                if a2 == 36001:
                    if a1 != 2811:
                        return
                    iVar1 = self.count(4)
                    if (iVar1 == 2) and ((iVar1 := self.count(10)), (iVar1 == 2))[-1]:
                        if self.count(8) == 0:
                            self.move(287, 232)
                            self.set_count(0, 1)
                            return
                        if 0 < self.count(8):
                            self.move(287, 232)
                            self.set_count(0, 1)
                            return
                    iVar1 = self.count(4)
                    if (iVar1 == 2) and ((iVar1 := self.count(10)), (iVar1 == 2))[-1]:
                        return
                    self.dialog(37000)
                    return
                if a2 != 36002:
                    return
                if a1 != 2811:
                    return
                self.dialog(38000)
                return
            if (a2 == 33002) or (a2 == 32002):
                if a1 != 2810:
                    return
                self.dialog(34000)
                return
            if a2 != 33001:
                return
            if a1 != 2810:
                return
            if self.count(9) != 0:
                if self.count(9) != 1:
                    self.dialog(34000)
                    return
                self.move(324, 341)
                return
            for a in ((2814, 264, 346), (2814, 384, 332), (2814, 256, 398), (2814, 388, 397), (2810, 324, 436), (2806, 260, 340), (2806, 388, 340),
                      (2807, 388, 404)):
                self.spawn(*a)
            a2 = 404
            iVar1 = 260
        self.spawn(2807, iVar1, a2)
        self.set_count(9, 1)
        self.move(324, 341)

    def fn_10179020(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)


class Stage4(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2808:
            if self.quest_state(1702) == 1:
                self.mission_done(19)
                self.spawn(2825, 142, 208)
                self.notice(6200)
                self.stop_timer(3)
                self.timer(2, 60)
                return
            self.spawn(2825, 142, 208)
            self.notice(6200)
            self.stop_timer(3)
            self.timer(2, 120)
            return
        elif a1 == 2821:
            self.spawn_area(2807, 222, 160, 5, 3)
            iVar1 = 197
        elif a1 == 2822:
            self.spawn_area(2807, 222, 255, 5, 3)
            iVar1 = 218
        elif a1 == 2824:
            iVar1 = self.has_room(64606)
            if iVar1 == 1:
                self.give(64606, 1)
                self.notice(6000)
                self.stop_timer(3)
                self.timer(2, 60)
                return
            self.drop(64606, 1)
            self.notice(6100)
            return
        elif a1 == 2825:
            self.drop(6099, 1)
            return
        else:
            return
        self.spawn_area(2807, 224, iVar1, 8, 3)
        self.add_count(7, 1)
        self.notice(600)
        if self.count(7) == 2:
            self.notice(700)
            self.fn_10179020(17)
            self.mission_done(16)

    def on_npc_click(self, a1, *rest):
        if a1 != 2804:
            if a1 != 2812:
                if a1 != 2813:
                    return
                self.dialog(42900)
                return
            if self.count(7) == 2:
                self.dialog(42200)
                return
            if self.count(7) < 2:
                if self.count(5) < 2:
                    self.dialog(42000)
                    return
                if self.count(5) < 2:
                    return
                self.dialog(42100)
                return
            if self.count(7) < 3:
                return
            self.dialog(43100)
            return
        if self.get(90) == 100:
            iVar1 = self.has_item(6100)
            if ((iVar1 != 0) and ((iVar1 := self.has_item(6101)), (iVar1 != 0))[-1]) and ((iVar1 := self.has_item(6102)), (iVar1 != 0))[-1]:
                if self.has_item(6100) < 1:
                    return
                if self.has_item(6101) < 1:
                    return
                if self.has_item(6102) < 1:
                    return
                if self.count(11) != 0:
                    return
                self.dialog(42600)
                return
        else:
            if self.count(7) < 2:
                self.dialog(42500)
                return
            if self.count(7) < 2:
                return
            iVar1 = self.has_item(6100)
            if ((0 < iVar1) and ((iVar1 := self.has_item(6101)), (0 < iVar1))[-1]) and ((iVar1 := self.has_item(6102)), (0 < iVar1))[-1]:
                if self.count(11) != 0:
                    return
                self.dialog(42600)
                return
        self.dialog(42700)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 42203:
            if a2 == 42202:
                if a1 == 2812:
                    self.dialog(42300)
                    return
            elif a2 == 42001:
                if a1 == 2812:
                    self.dialog(42003)
                    return
            elif a2 == 42002:
                if a1 == 2812:
                    self.dialog(42004)
                    return
            elif a2 == 42101:
                if a1 == 2812:
                    if self.count(8) == 1:
                        self.spawn(2821, 224, 155)
                        self.spawn(2822, 224, 260)
                        self.dialog(42103)
                        self.set_count(8, 2)
                    if self.count(8) == 2:
                        self.dialog(43200)
                        return
            elif a2 == 42102:
                if a1 == 2812:
                    self.dialog(42104)
                    return
            elif a2 == 42201:
                if a1 == 2812:
                    iVar1 = self.count(11)
                    if (iVar1 < 1) and ((iVar1 := self.count(11)), (iVar1 != 0))[-1]:
                        self.dialog(42301)
                        self.notice(5100)
                        return
                    self.add_count(7, 1)
                    self.notice(9000)
                    self.mission_done(17)
                    self.stop_timer(0)
                    self.stop_timer(3)
                    self.timer(2, 60)
                    self.exp(50000)
                    return
        elif a2 < 42902:
            if a2 == 42901:
                if a1 == 2813:
                    self.set_count(0, 1)
                    self.move(263, 208)
                    return
            elif a2 == 42601:
                if a1 == 2804:
                    if self.has_quest(1702) == 1:
                        self.take(6100, 1)
                        self.take(6101, 1)
                        self.take(6102, 1)
                        self.set_count(11, 1)
                        iVar1 = 2808
                    else:
                        if self.has_quest(1702) != 0:
                            return
                        self.take(6100, 1)
                        self.take(6101, 1)
                        self.take(6102, 1)
                        self.set_count(11, 1)
                        iVar1 = 2824
                    self.spawn(iVar1, 139, 207)
                    self.notice(8000)
                    self.stop_timer(0)
                    self.stop_timer(2)
                    self.timer(3, 600)
                    return
            elif (a2 == 42602) and (a1 == 2804):
                self.dialog(42800)
                return
        elif (a2 == 42902) and (a1 == 2813):
            self.dialog(43000)

    def fn_10179020(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4,)
    def can_enter(self, *rest):
        if self.admitted() == 0:
            if self.money() < 10000:
                self.notice_to(93)
                return 0
            self.take_money(10000)
            self.admit()
        self.enter(35, 475, 208)
        return 1

    def on_create(self, *rest):
        iVar1 = self.random(4)
        self.timer(1, 30)
        self.set_count(6, iVar1 + 1)
        if self.count(3) < 10:
            self.mission_start(10)
        self.set_count(0, 1)
        self.set_count(8, 0)
        self.set_count(9, 0)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.notice(7000)
            self.timer(2, 10)
            return
        elif a1 == 1:
            self.timer(0, 1800)
            return
        elif a1 == 2:
            self.close()
            return
        elif a1 == 3:
            self.timer(2, 20)
            self.notice(20)
            self.notice(8000)
            return
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            return
        if piVar3 != 0:
            piVar3.on_timer(a1)

    def on_kill_monster(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            return
        if piVar3 != 0:
            piVar3.on_kill_monster(*a)

    def on_destroy_brick(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            return
        if piVar3 != 0:
            piVar3.on_destroy_brick(*a)

    def on_npc_click(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            return
        if piVar3 != 0:
            piVar3.on_npc_click(*a)

    def on_npc_answer(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            return
        if piVar3 != 0:
            piVar3.on_npc_answer(*a)

    def on_level_up(self, a1, *rest):
        if a1 == 4:
            if self.char_class() == 0:
                self.dialog_to(1001)
                return
            if self.char_class() == 1:
                self.dialog_to(1101)
                return
            if self.char_class() == 2:
                self.dialog_to(1201)
                return
            if self.char_class() == 3:
                self.dialog_to(1301)
                return
            if self.char_class() == 4:
                self.dialog_to(1401)
                return
            if self.char_class() == 5:
                self.dialog_to(1501)
                return
            if self.char_class() == 6:
                self.dialog_to(1601)
                return
        elif a1 == 7:
            if self.char_class() == 0:
                self.dialog_to(1002)
                return
            if self.char_class() == 1:
                self.dialog_to(1102)
                return
            if self.char_class() == 2:
                self.dialog_to(1202)
                return
            if self.char_class() == 3:
                self.dialog_to(1302)
                return
            if self.char_class() == 4:
                self.dialog_to(1402)
                return
            if self.char_class() == 5:
                self.dialog_to(1502)
                return
            if self.char_class() == 6:
                self.dialog_to(1602)
                return
        elif a1 == 10:
            if self.char_class() == 0:
                if self.has_room(3856) == 0:
                    self.drop(3856, 20)
                    self.dialog_to(1003)
                    return
                if self.has_room(3856) != 1:
                    return
                self.give(3856, 20)
                self.dialog_to(1003)
                return
            if self.char_class() == 1:
                if self.has_room(3856) == 0:
                    self.drop(3856, 20)
                    self.dialog_to(1103)
                    return
                if self.has_room(3856) != 1:
                    return
                self.give(3856, 20)
                self.dialog_to(1103)
                return
            if self.char_class() == 2:
                if self.has_room(3856) == 0:
                    self.drop(3856, 20)
                    self.dialog_to(1203)
                    return
                if self.has_room(3856) != 1:
                    return
                self.give(3856, 20)
                self.dialog_to(1203)
                return
            if self.char_class() == 3:
                if self.has_room(3856) == 0:
                    self.drop(3856, 20)
                    self.dialog_to(1303)
                    return
                if self.has_room(3856) != 1:
                    return
                self.give(3856, 20)
                self.dialog_to(1303)
                return
            if self.char_class() == 4:
                if self.has_room(3856) == 0:
                    self.drop(3856, 20)
                    self.dialog_to(1403)
                    return
                if self.has_room(3856) != 1:
                    return
                self.give(3856, 20)
                self.dialog_to(1403)
                return
            if self.char_class() == 5:
                if self.has_room(3856) == 0:
                    self.drop(3856, 20)
                    self.dialog_to(1503)
                    return
                if self.has_room(3856) != 1:
                    return
                self.give(3856, 20)
                self.dialog_to(1503)
                return
            if self.char_class() == 6:
                if self.has_room(3856) == 0:
                    self.drop(3856, 20)
                    self.dialog_to(1603)
                    return
                if self.has_room(3856) != 1:
                    return
                self.give(3856, 20)
                self.dialog_to(1603)
                return
        elif a1 == 16:
            if self.char_class() == 0:
                self.dialog_to(1004)
                return
            if self.char_class() == 1:
                self.dialog_to(1104)
                return
            if self.char_class() == 2:
                self.dialog_to(1204)
                return
            if self.char_class() == 3:
                self.dialog_to(1304)
                return
            if self.char_class() == 4:
                self.dialog_to(1404)
                return
            if self.char_class() == 5:
                self.dialog_to(1504)
                return
            if self.char_class() == 6:
                self.dialog_to(1604)
                return
        elif a1 == 20:
            if self.has_room(62605) == 1:
                self.give(62605, 50)
            else:
                self.drop(62605, 50)
            if self.has_room(3858) == 1:
                self.give(3858, 20)
                iVar2 = 1810
            else:
                self.drop(3858, 20)
                iVar2 = 1810
            self.dialog_to(iVar2)
            iVar2 = self.count(0)
            if iVar2 == 1:
                piVar3 = self.kid(0)
            elif iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                return
            if piVar3 != 0:
                piVar3.on_level_up(a1)
            return
        elif a1 == 22:
            if self.char_class() == 0:
                self.dialog_to(1005)
                return
            if self.char_class() == 1:
                self.dialog_to(1105)
                return
            if self.char_class() == 2:
                self.dialog_to(1205)
                return
            if self.char_class() == 3:
                self.dialog_to(1305)
                return
            if self.char_class() == 4:
                self.dialog_to(1405)
                return
            if self.char_class() == 5:
                self.dialog_to(1505)
                return
            if self.char_class() == 6:
                self.dialog_to(1605)
                return
        elif a1 == 28:
            if self.char_class() == 0:
                self.dialog_to(1006)
                return
            if self.char_class() == 1:
                self.dialog_to(1106)
                return
            if self.char_class() == 2:
                self.dialog_to(1206)
                return
            if self.char_class() == 3:
                self.dialog_to(1306)
                return
            if self.char_class() == 4:
                self.dialog_to(1406)
                return
            if self.char_class() == 5:
                self.dialog_to(1506)
                return
            if self.char_class() == 6:
                self.dialog_to(1606)
                return
        elif a1 == 30:
            if self.has_room(6115) == 1:
                self.give(6115, 1)
            else:
                self.drop(6115, 1)
            if self.has_room(6115) == 1:
                self.give(6115, 1)
            else:
                self.drop(6115, 1)
            if self.has_room(6115) == 1:
                self.give(6115, 1)
            else:
                self.drop(6115, 1)
            if self.has_room(6115) == 1:
                self.give(3857, 20)
                iVar2 = 1820
            else:
                self.drop(3857, 20)
                iVar2 = 1820
            self.dialog_to(iVar2)
            iVar2 = self.count(0)
            if iVar2 == 1:
                piVar3 = self.kid(0)
            elif iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                return
            if piVar3 != 0:
                piVar3.on_level_up(a1)
            return
        elif a1 == 40:
            if self.has_room(62606) == 1:
                self.give(62606, 100)
            else:
                self.drop(62606, 100)
            if self.has_room(3859) == 1:
                self.give(3859, 20)
                iVar2 = 1840
            else:
                self.drop(3859, 20)
                iVar2 = 1840
            self.dialog_to(iVar2)
            iVar2 = self.count(0)
            if iVar2 == 1:
                piVar3 = self.kid(0)
            elif iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                return
            if piVar3 != 0:
                piVar3.on_level_up(a1)
            return
        elif a1 == 50:
            if self.has_room(62608) == 1:
                self.give(62608, 10)
            else:
                self.drop(62608, 10)
            if self.has_room(6116) == 1:
                self.give(6116, 1)
            else:
                self.drop(6116, 1)
            if self.has_room(6116) == 1:
                self.give(6116, 1)
            else:
                self.drop(6116, 1)
            if self.has_room(6116) == 1:
                self.give(6116, 1)
                iVar2 = 1850
            else:
                self.drop(6116, 1)
                iVar2 = 1850
            self.dialog_to(iVar2)
            iVar2 = self.count(0)
            if iVar2 == 1:
                piVar3 = self.kid(0)
            elif iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                return
            if piVar3 != 0:
                piVar3.on_level_up(a1)
            return
        elif a1 == 60:
            if self.has_room(62608) == 1:
                self.give(62607, 100)
            else:
                self.drop(62607, 100)
            if self.has_room(6150) == 1:
                self.give(6150, 1)
            else:
                self.drop(6150, 1)
            if self.has_room(3860) == 1:
                self.give(3860, 20)
            else:
                self.drop(3860, 20)
            if self.has_room(3861) == 1:
                self.give(3861, 20)
            else:
                self.drop(3861, 20)
            iVar2 = 1860
            self.dialog_to(iVar2)
        iVar2 = self.count(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            return
        if piVar3 != 0:
            piVar3.on_level_up(a1)
