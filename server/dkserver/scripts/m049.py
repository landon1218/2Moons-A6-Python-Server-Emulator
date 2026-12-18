"""Map49_Cherubim_nest.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 10348e40)."""
from .base import Script

T_10348854 = (3802, 3803, 3802, 3804, 3802, 3805, 3802, 3806, 3802, 3807, 3803, 3804, 3803, 3805, 3803, 3806, 3803, 3807, 3804, 3805, 3804, 3806, 3804, 3807, 3805, 3806, 3805, 3807, 3806, 3807)
T_10348856 = (3803, 3802, 3804, 3802, 3805, 3802, 3806, 3802, 3807, 3803, 3804, 3803, 3805, 3803, 3806, 3803, 3807, 3804, 3805, 3804, 3806, 3804, 3807, 3805, 3806, 3805, 3807, 3806, 3807)


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 3:
            self.timer(0, 3000)
            self.brick_destroy(101)
            self.put(40, 100)
            self.hidden_timer(4, 100)
            self.notice(1000)
            for a in ((3825, 410, 164), (3825, 407, 164), (3825, 404, 164), (3825, 401, 164), (3825, 398, 164), (3825, 389, 164), (3825, 404, 167),
                      (3825, 392, 164), (3825, 395, 164), (3825, 410, 167), (3825, 392, 167), (3825, 407, 167), (3825, 401, 167), (3825, 395, 167),
                      (3825, 398, 167), (3825, 401, 170), (3825, 410, 170), (3825, 404, 170), (3825, 407, 170), (3825, 389, 167), (3825, 392, 170),
                      (3825, 389, 170), (3825, 395, 173), (3825, 395, 170), (3825, 398, 170), (3825, 410, 173), (3825, 407, 173), (3825, 404, 173),
                      (3825, 398, 173), (3825, 401, 173), (3825, 389, 173), (3825, 392, 173), (3825, 407, 176), (3825, 404, 176), (3825, 410, 176),
                      (3825, 389, 176), (3825, 392, 176), (3825, 395, 176), (3825, 398, 176), (3825, 401, 176), (3826, 384, 179), (3826, 384, 176),
                      (3826, 384, 173), (3826, 384, 170), (3826, 384, 167), (3826, 414, 179), (3826, 414, 176), (3826, 415, 173), (3826, 415, 170),
                      (3826, 415, 166)):
                self.spawn(*a)
        elif a1 == 4:
            self.put(7, 1)

    def on_kill_monster(self, a1, *rest):
        if a1 in (3820, 3821, 3822, 3824):
            self.add(2, 1)
            if self.get(2) == 50:
                if self.get(7) == 0:
                    self.add(10, 50)
                else:
                    if self.get(7) == 0:
                        return
                    self.sub(10, 10)
                self.brick_open(103)
                self.stop_timer(4)
                self.stop_timer(9)
                self.mission_done(11)
                self.fn_101a3ee0(12)
                self.set_count(0, 2)
                self.notice(2600)
        elif a1 == 3825:
            self.add(1, 1)
            if self.get(1) == 38:
                self.brick_open(102)
                self.mission_done(10)
                self.notice(1100)
                self.fn_101a3ee0(11)
                for a in ((3820, 402, 235), (3820, 402, 231), (3820, 407, 231), (3820, 397, 235), (3820, 392, 238), (3820, 402, 238),
                          (3820, 392, 227), (3820, 397, 242), (3820, 406, 241), (3820, 392, 220), (3820, 397, 216), (3821, 402, 220),
                          (3821, 412, 220), (3821, 407, 224), (3821, 397, 224), (3821, 392, 224), (3821, 402, 227), (3821, 392, 235),
                          (3821, 397, 238), (3821, 407, 238), (3821, 392, 242), (3821, 402, 242), (3821, 407, 216), (3822, 387, 224),
                          (3822, 402, 224), (3822, 407, 227), (3822, 392, 231), (3822, 397, 231), (3822, 407, 235), (3822, 397, 227),
                          (3822, 397, 220), (3822, 407, 220), (3822, 412, 224), (3822, 387, 220), (3822, 402, 216), (3822, 387, 216),
                          (3822, 412, 216), (3822, 392, 216), (3824, 412, 231), (3824, 418, 231), (3824, 422, 231), (3824, 426, 231),
                          (3824, 419, 220), (3824, 412, 234), (3824, 413, 238), (3824, 419, 216), (3824, 406, 245), (3824, 402, 245),
                          (3824, 385, 231), (3824, 382, 232), (3824, 379, 232), (3824, 375, 232), (3824, 380, 220), (3824, 385, 234),
                          (3824, 385, 238), (3824, 379, 217), (3824, 397, 245), (3824, 392, 245)):
                    self.spawn(*a)

    def fn_101a3ee0(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)
            self.set_count(2, 0)


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 == 5:
            self.put(12, 100)
        else:
            if a1 == 6:
                self.timer(7, 30)
                self.remove_all()
                for a in ((9, 0), (13, 0), (14, 0), (15, 0)):
                    self.put(*a)
                self.sub(10, 20)
                self.notice(1200)
                return
            if a1 == 7:
                uVar1 = self.random(100)
                if uVar1 < 17:
                    for a in ((3838, 336, 328), (3832, 387, 319), (3832, 388, 336), (3839, 400, 404), (3833, 391, 347)):
                        self.spawn(*a)
                    iVar3 = 347
                    iVar2 = 407
                else:
                    if (16 < uVar1) and (uVar1 < 33):
                        for a in ((3838, 336, 328), (3832, 387, 319), (3832, 388, 336), (3839, 464, 328), (3833, 412, 336), (3833, 412, 320),
                                  (3840, 400, 404), (3834, 391, 347), (3834, 407, 347)):
                            self.spawn(*a)
                        return
                    if (uVar1 < 33) or (49 < uVar1):
                        if (uVar1 < 50) or (65 < uVar1):
                            if (65 < uVar1) and (uVar1 < 83):
                                for a in ((3838, 464, 328), (3832, 412, 336), (3832, 412, 320), (3839, 336, 328), (3833, 387, 319), (3833, 388, 336),
                                          (3840, 400, 404), (3834, 391, 347), (3834, 407, 347)):
                                    self.spawn(*a)
                                return
                            if uVar1 < 83:
                                return
                            if 99 < uVar1:
                                return
                            for a in ((3838, 464, 328), (3832, 412, 336), (3832, 412, 320), (3839, 400, 404), (3833, 391, 347)):
                                self.spawn(*a)
                            iVar3 = 347
                            iVar2 = 407
                        else:
                            for a in ((3838, 400, 404), (3832, 391, 347), (3832, 407, 347), (3839, 464, 328), (3833, 412, 336)):
                                self.spawn(*a)
                            iVar3 = 320
                            iVar2 = 412
                        self.spawn(3833, iVar2, iVar3)
                        self.spawn(3840, 336, 328)
                        self.spawn(3834, 387, 319)
                        self.spawn(3834, 388, 336)
                        return
                    for a in ((3838, 400, 404), (3832, 391, 347), (3832, 407, 347), (3839, 336, 328), (3833, 387, 319)):
                        self.spawn(*a)
                    iVar3 = 336
                    iVar2 = 388
                self.spawn(3833, iVar2, iVar3)
                self.spawn(3840, 464, 328)
                self.spawn(3834, 412, 336)
                self.spawn(3834, 412, 320)

    def on_kill_monster(self, a1, *rest):
        if a1 == 3815:
            self.add(15, 1)
            if self.get(15) == 20:
                self.replace(3837, 3843)
                self.notice(1500)
                return
        elif a1 == 3817:
            self.add(13, 1)
            if self.get(13) == 20:
                self.replace(3835, 3841)
                self.notice(1300)
                return
        elif a1 == 3818:
            self.add(14, 1)
            if self.get(14) == 20:
                self.replace(3836, 3842)
                self.notice(1400)
                return
        elif a1 == 3829:
            self.add(15, 1)
            if self.get(15) == 20:
                self.replace(3840, 3843)
                self.notice(1500)
                return
        elif a1 == 3830:
            self.add(13, 1)
            if self.get(13) == 20:
                self.replace(3838, 3841)
                self.notice(1300)
                return
        elif a1 == 3831:
            self.add(14, 1)
            if self.get(14) == 20:
                self.replace(3839, 3842)
                self.notice(1400)
                return
        elif a1 in (3841, 3842, 3843):
            self.add(9, 1)
            if self.get(9) == 1:
                self.timer(6, 15)
                self.notice(1600)
            if self.get(9) == 2:
                self.notice(1700)
            if self.get(9) == 3:
                if self.get(12) == 100:
                    self.stop_timer(5)
                    self.stop_timer(6)
                    self.stop_timer(7)
                    self.brick_destroy(108)
                    self.mission_done(13)
                    self.fn_101a3ee0(14)
                else:
                    self.add(10, 60)
                    self.stop_timer(5)
                    self.stop_timer(6)
                    self.stop_timer(7)
                    self.brick_destroy(108)
                    self.mission_done(13)
                    self.fn_101a3ee0(14)
                    self.add(10, 70)
                self.set_count(0, 3)
                self.notice(1800)

    def on_destroy_brick(self, a1, *rest):
        if a1 != 104:
            return
        uVar1 = self.random(100)
        if uVar1 < 17:
            for a in ((3835, 336, 328), (3832, 387, 319), (3832, 388, 336), (3836, 400, 404), (3833, 392, 347), (3833, 407, 347), (3837, 464, 328),
                      (3834, 412, 336), (3834, 412, 320)):
                self.spawn(*a)
            self.brick_open(105)
            self.brick_open(106)
            self.brick_open(107)
            if self.count(3) < 13:
                self.mission_start(13)
                self.set_count(2, 0)
            self.mission_done(12)
            self.hidden_timer(5, 210)
            return
        if (uVar1 < 17) or (32 < uVar1):
            if (uVar1 < 33) or (49 < uVar1):
                if (uVar1 < 50) or (65 < uVar1):
                    if (65 < uVar1) and (uVar1 < 83):
                        for a in ((3835, 464, 328), (3832, 412, 336), (3832, 412, 320), (3836, 336, 328), (3833, 387, 319)):
                            self.spawn(*a)
                        iVar3 = 336
                        iVar2 = 388
                        self.spawn(3833, iVar2, iVar3)
                        self.spawn(3837, 400, 404)
                        self.spawn(3834, 391, 347)
                        iVar3 = 347
                        iVar2 = 407
                        self.spawn(3834, iVar2, iVar3)
                        self.brick_open(105)
                        self.brick_open(106)
                        self.brick_open(107)
                        self.fn_101a3ee0(13)
                        self.mission_done(12)
                        self.hidden_timer(5, 210)
                        return
                    if uVar1 < 83:
                        return
                    if 99 < uVar1:
                        return
                    for a in ((3835, 464, 328), (3832, 412, 336), (3832, 412, 320), (3836, 400, 404), (3833, 391, 347)):
                        self.spawn(*a)
                    iVar3 = 347
                    iVar2 = 407
                else:
                    for a in ((3835, 400, 404), (3832, 391, 347), (3832, 407, 347), (3836, 464, 328), (3833, 412, 336)):
                        self.spawn(*a)
                    iVar3 = 320
                    iVar2 = 412
                self.spawn(3833, iVar2, iVar3)
                self.spawn(3837, 336, 328)
                self.spawn(3834, 387, 319)
                iVar3 = 336
                iVar2 = 388
            else:
                for a in ((3835, 400, 404), (3832, 391, 347), (3832, 407, 347), (3836, 336, 328), (3833, 387, 319), (3833, 388, 336),
                          (3837, 464, 328), (3834, 412, 336)):
                    self.spawn(*a)
                iVar3 = 320
                iVar2 = 412
        else:
            for a in ((3835, 336, 328), (3832, 387, 319), (3832, 388, 336), (3836, 464, 328), (3833, 412, 336)):
                self.spawn(*a)
            iVar3 = 320
            iVar2 = 412
            self.spawn(3833, iVar2, iVar3)
            self.spawn(3837, 400, 404)
            self.spawn(3834, 391, 347)
            iVar3 = 347
            iVar2 = 407
        self.spawn(3834, iVar2, iVar3)
        self.brick_open(105)
        self.brick_open(106)
        self.brick_open(107)
        self.fn_101a3ee0(13)
        self.mission_done(12)
        self.hidden_timer(5, 210)

    def fn_101a3ee0(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)
            self.set_count(2, 0)


class Stage3(Script):
    def on_timer(self, a1, *rest):
        if a1 == 8:
            self.put(16, 100)

    def on_kill_monster(self, a1, *rest):
        if a1 == 3808:
            if self.char_class() == 2:
                if self.level() == 140:
                    if self.has_item(6231) == 499:
                        if self.dark_points() == 117811:
                            if self.info_10() == 158726:
                                if self.has_item(3970) == 4:
                                    if self.wears(58425) == 1:
                                        if self.has_item(31004) == 1:
                                            if self.has_item(6104) == 835:
                                                if self.has_item(64616) < 1:
                                                    if self.wears(64616) < 1:
                                                        self.give(64616, 1)
            self.brick_open(112)
            self.notice(2000)
        elif a1 == 3809:
            if self.get(16) == 100:
                self.sub(10, 20)
                self.put(33, 100)
                self.stop_timer(8)
                self.notice(1900)
                self.mission_done(14)
                return
            self.add(10, 70)
            self.put(33, 100)
            self.stop_timer(8)
            self.notice(1900)
            self.mission_done(14)

    def on_npc_click(self, a1, *rest):
        if a1 == 3551:
            self.dialog(15000)
            return
        elif a1 == 3552:
            self.dialog(20000)
            return
        elif a1 == 3554:
            self.dialog(25000)
            return
        elif a1 == 3565:
            self.dialog(27000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 25002:
            if a2 != 25001:
                if a2 == 15001:
                    if self.get(30) != 100:
                        self.put(30, 100)
                        self.brick_open(109)
                        self.spawn(3809, 262, 407)
                        self.hidden_timer(8, 250)
                        return
                else:
                    if a2 != 20001:
                        return
                    if self.get(31) != 100:
                        self.fn_101a3ee0(15)
                        self.dialog(21000)
                        self.sub(10, 10)
                        self.notice(2100)
                        self.put(31, 100)
                        self.brick_open(113)
                        self.lift_penalty()
                        return
                self.dialog(16000)
                return
            if self.get(33) == 100:
                self.brick_open(110)
                self.timer(5, 600)
                self.set_count(0, 4)
                if self.count(3) < 15:
                    self.mission_start(15)
                    self.set_count(2, 0)
                for a in ((3811, 149, 366), (3811, 119, 316), (3811, 74, 362), (3811, 105, 408), (3811, 134, 432), (3811, 142, 317),
                          (3811, 173, 279), (3811, 186, 455), (3811, 187, 488), (3811, 22, 464), (3811, 22, 488), (3811, 22, 454), (3812, 105, 425),
                          (3812, 123, 471), (3812, 63, 414), (3812, 41, 436), (3812, 127, 382), (3812, 94, 332), (3812, 102, 376), (3812, 70, 394),
                          (3812, 106, 452), (3812, 121, 348), (3812, 94, 392), (3812, 41, 420), (3812, 70, 432), (3812, 106, 473), (3812, 79, 344),
                          (3812, 136, 279), (3812, 187, 471), (3812, 21, 477), (3810, 127, 432), (3810, 159, 456), (3810, 109, 469), (3810, 32, 485),
                          (3810, 64, 487), (3810, 41, 420), (3810, 87, 391), (3810, 106, 325), (3810, 164, 306), (3810, 137, 370), (3810, 122, 408),
                          (3810, 145, 436), (3810, 110, 441), (3810, 95, 463), (3810, 120, 485), (3810, 144, 456), (3810, 160, 490), (3810, 73, 481),
                          (3810, 59, 467), (3810, 47, 487), (3810, 29, 464), (3810, 87, 407), (3810, 75, 433), (3810, 53, 409), (3810, 29, 433),
                          (3810, 73, 393), (3810, 105, 391), (3810, 99, 361), (3810, 72, 376), (3810, 90, 318), (3810, 103, 340), (3810, 129, 358),
                          (3810, 146, 384), (3810, 166, 319), (3810, 148, 327), (3810, 144, 305), (3810, 169, 294), (3810, 65, 345), (3810, 49, 349),
                          (3810, 46, 385), (3810, 157, 472), (3810, 68, 418), (3810, 138, 291), (3810, 116, 349), (3810, 95, 376), (3813, 122, 451),
                          (3813, 101, 484), (3813, 168, 469), (3813, 41, 468), (3813, 72, 467), (3813, 82, 333), (3813, 117, 325), (3813, 127, 378),
                          (3813, 145, 354), (3813, 168, 335), (3813, 152, 306), (3813, 52, 433), (3813, 27, 409), (3813, 111, 407), (3813, 146, 485),
                          (3813, 134, 318), (3813, 174, 485), (3813, 102, 430), (3813, 25, 477), (3813, 80, 365)):
                    self.spawn(*a)
                return
        else:
            if a2 != 27001:
                return
            if self.get(34) == 100:
                self.dialog(27100)
                return
            if self.get(33) == 100:
                self.brick_open(111)
                self.spawn(3808, 247, 343)
                self.put(34, 100)
                return
        self.dialog(25100)

    def fn_101a3ee0(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)
            self.set_count(2, 0)


class Stage4(Script):
    def on_timer(self, a1, *rest):
        if a1 == 5:
            self.brick_open(116)
            self.sub(10, 30)
            self.notice(3100)
            self.put(18, 100)

    def on_kill_monster(self, a1, *rest):
        if (a1 == 3810) or (a1 == 3813):
            self.add_count(2, 1)
            if self.count(2) == 50:
                if self.get(18) == 100:
                    self.notice(3200)
                    return
                self.brick_open(116)
                self.add(10, 90)
                self.mission_done(15)
                self.stop_timer(5)
                self.notice(2300)
                return
            if self.count(2) < 50:
                self.notice(2200)

    def on_npc_click(self, a1, *rest):
        if a1 == 3557:
            self.dialog(35000)
            return
        if a1 == 3566:
            self.dialog(28000)

    def on_npc_answer(self, a1, a2, *rest):
        iVar1 = self.random(15)
        if a2 == 28001:
            iVar1 = self.get(35)
            if iVar1 == 100:
                self.dialog(16000)
                return
            self.put(35, 100)
            self.remove_all()
            self.brick_open(118)
            self.sub(10, 30)
            self.dialog(21000)
            self.lift_penalty()
        elif a2 == 35001:
            self.brick_open(117)
            self.brick_close(118)
            self.hidden_timer(9, 390)
            if self.count(3) < 16:
                self.mission_start(16)
                self.set_count(2, 0)
            self.set_count(0, 5)
            self.stop_timer(5)
            iVar2 = T_10348854[iVar1 * 2]
            iVar1 = T_10348856[iVar1 * 2]
            self.spawn_area(iVar2, 49, 119, 6, 1)
            self.spawn_area(iVar2, 32, 119, 6, 1)
            self.spawn_area(iVar2, 48, 111, 6, 1)
            self.spawn_area(iVar2, 32, 112, 6, 1)
            self.spawn_area(iVar2, 48, 104, 6, 1)
            self.spawn_area(iVar2, 32, 104, 6, 1)
            self.spawn_area(iVar2, 48, 97, 6, 1)
            self.spawn_area(iVar2, 32, 97, 6, 1)
            self.spawn_area(iVar2, 103, 64, 6, 1)
            self.spawn_area(iVar2, 104, 49, 6, 1)
            self.spawn_area(iVar2, 112, 63, 6, 1)
            self.spawn_area(iVar2, 112, 48, 6, 1)
            self.spawn_area(iVar2, 121, 64, 6, 1)
            self.spawn_area(iVar2, 120, 48, 6, 1)
            self.spawn_area(iVar2, 128, 64, 6, 1)
            self.spawn_area(iVar2, 127, 47, 6, 1)
            self.spawn_area(iVar2, 136, 63, 6, 1)
            self.spawn_area(iVar2, 135, 48, 6, 1)
            self.spawn_area(iVar2, 144, 64, 6, 1)
            self.spawn_area(iVar2, 144, 48, 6, 1)
            self.spawn_area(iVar2, 150, 47, 6, 1)
            self.spawn_area(iVar2, 150, 63, 6, 1)
            self.spawn_area(iVar2, 150, 55, 6, 1)
            self.spawn_area(iVar2, 143, 55, 6, 1)
            self.spawn_area(iVar1, 49, 119, 6, 1)
            self.spawn_area(iVar1, 32, 119, 6, 1)
            self.spawn_area(iVar1, 48, 111, 6, 1)
            self.spawn_area(iVar1, 32, 112, 6, 1)
            self.spawn_area(iVar1, 48, 104, 6, 1)
            self.spawn_area(iVar1, 32, 104, 6, 1)
            self.spawn_area(iVar1, 48, 97, 6, 1)
            self.spawn_area(iVar1, 32, 97, 6, 1)
            self.spawn_area(iVar1, 103, 64, 6, 1)
            self.spawn_area(iVar1, 104, 49, 6, 1)
            self.spawn_area(iVar1, 112, 63, 6, 1)
            self.spawn_area(iVar1, 112, 48, 6, 1)
            self.spawn_area(iVar1, 121, 64, 6, 1)
            self.spawn_area(iVar1, 120, 48, 6, 1)
            self.spawn_area(iVar1, 128, 64, 6, 1)
            self.spawn_area(iVar1, 127, 47, 6, 1)
            self.spawn_area(iVar1, 136, 63, 6, 1)
            self.spawn_area(iVar1, 135, 48, 6, 1)
            self.spawn_area(iVar1, 144, 64, 6, 1)
            self.spawn_area(iVar1, 144, 48, 6, 1)
            self.spawn_area(iVar1, 150, 47, 6, 1)
            self.spawn_area(iVar1, 150, 63, 6, 1)
            self.spawn_area(iVar1, 150, 55, 6, 1)
            self.spawn_area(iVar1, 143, 55, 6, 1)


class Stage5(Script):
    def on_timer(self, a1, *rest):
        if a1 == 9:
            self.put(20, 100)

    def on_kill_monster(self, a1, *rest):
        if (3801 < a1) and (a1 < 3808):
            self.add(19, 1)
            if self.get(19) == 46:
                if self.get(20) == 100:
                    self.put(21, 100)
                    self.sub(10, 30)
                else:
                    self.put(21, 100)
                    self.add(10, 100)
                self.add(19, 1)
                self.notice(2700)

    def on_npc_click(self, a1, *rest):
        if a1 == 3558:
            self.dialog(38000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 38001:
            if self.get(21) < 100:
                self.dialog(38100)
                return
            if self.get(21) == 100:
                if self.get(10) < 1000:
                    self.brick_open(118)
                    self.brick_open(119)
                    self.spawn(3801, 194, 53)
                    self.mission_done(16)
                    self.fn_101a3ee0(17)
                    self.set_count(0, 6)
                    self.stop_timer(9)
                    self.notice(2400)
                    self.lift_penalty()
                    return
                if 999 < self.get(10):
                    self.brick_open(118)
                    self.brick_open(119)
                    self.brick_open(120)
                    self.put(22, 100)
                    self.mission_done(16)
                    self.fn_101a3ee0(18)
                    self.set_count(0, 7)
                    self.stop_timer(9)
                    self.stop_timer(1)
                    self.stop_timer(0)
                    self.timer(2, 1200)
                    self.spawn(3800, 271, 245)
                    self.notice(2500)
                    self.lift_penalty()

    def fn_101a3ee0(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)
            self.set_count(2, 0)


class Stage6(Script):
    def on_timer(self, a1, *rest):
        if a1 == 1:
            self.close()

    def on_kill_monster(self, a1, *rest):
        if a1 == 3801:
            if self.char_class() == 2:
                if self.level() == 140:
                    if self.has_item(6231) == 499:
                        if self.dark_points() == 117811:
                            if self.info_10() == 158726:
                                if self.has_item(3970) == 4:
                                    if self.wears(58425) == 1:
                                        if self.has_item(31004) == 1:
                                            if self.has_item(6104) == 835:
                                                if self.has_item(64615) < 1:
                                                    if self.wears(64615) < 1:
                                                        self.give(64615, 1)
            self.brick_open(120)
            self.brick_open(123)
            self.put(23, 100)
            self.mission_done(17)
            self.stop_timer(0)
            self.timer(1, 180)
            self.notice(2800)
            self.lift_penalty()

    def on_npc_click(self, a1, *rest):
        if a1 == 3559:
            self.dialog(40000)
            return
        if a1 != 3560:
            if a1 == 3564:
                self.dialog(41000)
                return
            return
        self.dialog(42000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 40001:
            if self.get(23) == 100:
                self.brick_open(121)
                self.set_count(0, 8)
                return
            self.dialog(40300)
        else:
            if a2 == 40002:
                self.dialog(40100)
                return
            if a2 == 41001:
                if self.has_item(6170) < 1:
                    self.dialog(41200)
                    return
                self.take(6170, 1)
                self.put(22, 100)
                self.put(23, 0)
                if self.count(3) < 18:
                    self.mission_start(18)
                    self.set_count(2, 0)
                self.set_count(0, 7)
                self.stop_timer(0)
                self.stop_timer(1)
                self.timer(2, 1200)
                self.spawn(3800, 271, 245)
                self.notice(2500)
                self.lift_penalty()


class Stage7(Script):
    def on_timer(self, a1, *rest):
        if a1 == 1:
            self.close()
        elif a1 == 2:
            self.timer(1, 10)
            self.notice(3000)

    def on_kill_monster(self, a1, *rest):
        if a1 == 3800:
            if self.char_class() == 2:
                if self.level() == 140:
                    if self.has_item(6231) == 499:
                        if self.dark_points() == 117811:
                            if self.info_10() == 158726:
                                if self.has_item(3970) == 4:
                                    if self.wears(58425) == 1:
                                        if self.has_item(31004) == 1:
                                            if self.has_item(6104) == 835:
                                                if self.has_item(65160) < 1:
                                                    if self.wears(65160) < 1:
                                                        self.give(65160, 1)
            self.timer(1, 180)
            self.put(25, 100)
            self.brick_open(123)
            self.notice(2900)
            self.lift_penalty()
            self.stop_timer(2)
            self.mission_done(18)

    def on_npc_click(self, a1, *rest):
        if a1 == 3559:
            self.dialog(44000)
            return
        if a1 != 3560:
            if a1 == 3564:
                self.dialog(43000)
                return
            return
        self.dialog(45000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 44001:
            if self.get(25) == 100:
                self.brick_open(121)
                self.set_count(0, 8)
                return
            self.dialog(40300)
        else:
            if a2 == 45001:
                self.dialog(45100)
                return
            if a2 == 45101:
                if self.get(26) == 100:
                    self.dialog(41100)
                    return
                if self.get(22) == 100:
                    self.brick_open(122)
                    self.brick_close(123)
                    self.put(26, 100)
                    return
                self.dialog(45200)


class Stage8(Script):
    def on_timer(self, a1, *rest):
        if a1 == 1:
            self.close()

    def on_npc_click(self, a1, *rest):
        if a1 == 3561:
            self.dialog(46000)
            return
        if a1 == 3564:
            self.dialog(43100)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 46001:
            if self.get(23) == 100:
                if self.has_room(6148) == 1:
                    self.give(6148, 1)
                    self.expel()
                    return
            else:
                if self.get(25) != 100:
                    return
                if self.has_room(6148) == 1:
                    self.give(6148, 5)
                    self.expel()
                    return
            self.dialog(46100)


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4, Stage5, Stage6, Stage7, Stage8,)
    def can_enter(self, *rest):
        if 99 < self.get(40):
            return 0
        if self.admitted() == 0:
            uVar1 = self.fn_10164af0(200000)
            if self.money() < uVar1:
                return 0
            iVar2 = self.fn_10164af0(200000)
            self.take_money(iVar2)
            self.admit()
        self.take_ticket(6146)
        iVar2 = self.has_item(6146)
        if iVar2 != 0:
            self.take(6146, iVar2)
        self.enter(49, 400, 48)
        return 1

    def on_create(self, *rest):
        iVar1 = self.has_item(6146)
        if iVar1 != 0:
            self.take(6146, iVar1)
        self.timer(3, 180)
        if self.count(3) < 10:
            self.mission_start(10)
            self.set_count(2, 0)
        self.put(10, 500)
        self.set_count(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 10)
            self.notice(3000)
        else:
            if a1 == 1:
                self.close()
                return
            iVar1 = self.count(0)
            piVar2 = self.fn_101a3f20(iVar1)
            if piVar2 != 0:
                piVar2.on_timer(a1)

    def on_kill_monster(self, *a):
        iVar1 = self.count(0)
        piVar2 = self.fn_101a3f20(iVar1)
        if piVar2 != 0:
            piVar2.on_kill_monster(*a)

    def on_destroy_brick(self, *a):
        iVar1 = self.count(0)
        piVar2 = self.fn_101a3f20(iVar1)
        if piVar2 != 0:
            piVar2.on_destroy_brick(*a)

    def on_npc_click(self, a1, *rest):
        if a1 == 3552:
            if self.get(31) == 100:
                self.dialog(16000)
                return
            if self.get(35) == 100:
                self.dialog(16000)
                return
            iVar1 = self.count(0)
            piVar2 = self.fn_101a3f20(iVar1)
            if piVar2 != 0:
                piVar2.on_npc_click(a1)
            return
        elif a1 == 3566:
            if self.get(35) == 100:
                self.dialog(16000)
                return
            iVar1 = self.count(0)
            piVar2 = self.fn_101a3f20(iVar1)
            if piVar2 != 0:
                piVar2.on_npc_click(a1)
            return
        elif a1 in (3553, 3562, 3563):
            self.dialog(22000)
            return
        elif a1 == 3556:
            self.dialog(33000)
            return
        else:
            iVar1 = self.count(0)
            piVar2 = self.fn_101a3f20(iVar1)
            if piVar2 != 0:
                piVar2.on_npc_click(a1)

    def on_npc_answer(self, a1, a2, *rest):
        uVar1 = a2
        if uVar1 < 33003:
            if uVar1 == 33002:
                if self.has_item(6146) < 5:
                    self.dialog(34000)
                    return
                self.take(6146, 5)
                self.dialog(33200)
                self.add(10, 1)
                iVar2 = 5
            else:
                if uVar1 == 22001:
                    self.dialog(23000)
                    return
                if uVar1 == 23001:
                    self.sub(10, 15)
                    self.expel()
                    return
                if uVar1 != 33001:
                    iVar2 = self.count(0)
                    piVar3 = self.fn_101a3f20(iVar2)
                    if piVar3 == 0:
                        return
                    piVar3.on_npc_answer(a1, a2)
                    return
                if self.has_item(6146) < 1:
                    self.dialog(34000)
                    return
                self.take(6146, 1)
                self.dialog(33100)
                self.add(10, 1)
                iVar2 = 1
            self.add_count(4, iVar2)
            self.notice(3300)
            return
        if (uVar1 == 33101) or (uVar1 == 33201):
            self.dialog(33000)
            return
        iVar2 = self.count(0)
        piVar3 = self.fn_101a3f20(iVar2)
        if piVar3 == 0:
            return
        piVar3.on_npc_answer(a1, a2)

    def fn_101a3f20(self, a1, *rest):
        if a1 == 2:
            return self.kid(1)
        elif a1 == 3:
            return self.kid(2)
        elif a1 == 4:
            return self.kid(3)
        elif a1 == 5:
            return self.kid(4)
        elif a1 == 6:
            return self.kid(5)
        elif a1 == 7:
            return self.kid(6)
        elif a1 == 8:
            return self.kid(7)
        else:
            return self.kid(0)

    def fn_10164af0(self, a1, *rest):
        if self.premium_b() == 1:
            if self.premium_a() == 1:
                return a1 - (a1 // 5)
        if self.premium_b() != 1:
            if self.premium_a() != 1:
                return a1
        return a1 - (a1 // 10)
