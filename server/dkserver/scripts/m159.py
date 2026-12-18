"""Map_159_Elonohm.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034fec0)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 2:
            self.brick_open(101)
            self.notice(5010)
            self.spawn_group(2)
            self.spawn_group(3)
            self.spawn_group(4)
            self.hidden_timer(4, 5)
            return
        if a1 != 4:
            return
        if uVar1 < 51:
            self.spawn_group(5)
            a1 = 10
        else:
            if (uVar1 < 51) or (99 < uVar1):
                self.notice(4030)
                return
            self.spawn_group(6)
            a1 = 20
        self.put(22, a1)
        self.notice(4030)

    def on_kill_monster(self, a1, *rest):
        if a1 == 6100:
            if self.get(3) == 0:
                self.notice(1000)
                self.mission_done(10)
                self.mission_start(11)
                self.add(3, 1)
                self.timer(0, 2400)
                return
            if self.get(3) == 1:
                self.mission_done(11)
                self.mission_start(12)
                self.notice(4001)
                self.put(3, 2)
                self.hidden_timer(2, 3)
                return
        elif a1 in (6101, 6102):
            if self.get(5) < 2:
                self.add(5, 1)
                return
            if self.get(5) == 2:
                self.notice(4031)
                self.mission_done(12)
                self.mission_start(13)
                self.put(5, 100)
                self.put(0, 2)
                if self.get(22) == 10:
                    self.hidden_timer(2, 15)
                    return
                if self.get(22) == 20:
                    self.hidden_timer(2, 10)
        elif a1 in (6104, 6105, 6106, 6107):
            if self.get(4) < 5:
                self.notice(4010)
                self.notice(4011)
                self.add(4, 1)
                return
            if self.get(4) == 5:
                self.notice(4020)
                self.spawn_around(6103, 5, 2)
                self.put(4, 0)


class Stage2(Script):
    def on_timer(self, a1, *rest):
        uVar1 = self.random(100)
        uVar2 = self.random(1000)
        if a1 == 2:
            self.brick_open(102)
            self.notice(5025)
            self.notice(5020)
            return
        elif a1 == 3:
            if self.get(16) == 10:
                self.notice(3010)
                self.spawn_group(11)
                self.hidden_timer(4, 30)
                return
            if self.get(16) == 20:
                for x in (303, 304, 305, 306):
                    self.brick_open(x)
                self.notice(3020)
                self.spawn_group(12)
                self.hidden_timer(4, 30)
                return
            if self.get(16) == 30:
                self.notice(3030)
                self.hidden_timer(5, 10)
                self.hidden_timer(4, 50)
                return
            if self.get(16) == 40:
                self.notice(3040)
                self.hidden_timer(4, 28)
                return
        elif a1 == 4:
            if self.get(16) == 10:
                self.notice(4040)
                self.spawn_group(10)
                self.hidden_timer(4, 30)
                return
            if self.get(16) != 20:
                if self.get(16) == 30:
                    if self.get(25) == 10:
                        self.spawn_group(21)
                    if self.get(26) == 10:
                        self.spawn_group(22)
                    if self.get(27) == 10:
                        self.spawn_group(23)
                    if self.get(28) == 10:
                        self.spawn_group(24)
                    uVar1 = self.get(29)
                    if uVar1 < 4:
                        self.hidden_timer(7, 10)
                    self.notice(4055)
                    self.spawn_group(20)
                    self.put(38, 0)
                    self.hidden_timer(9, 0)
                    self.hidden_timer(4, 60)
                    return
                if self.get(16) != 40:
                    return
                if uVar2 < 126:
                    self.spawn_group(52)
                    iVar4 = 10
                elif (uVar2 < 126) or (250 < uVar2):
                    if (uVar2 < 251) or (375 < uVar2):
                        if (uVar2 < 376) or (500 < uVar2):
                            if (uVar2 < 501) or (625 < uVar2):
                                if (uVar2 < 626) or (750 < uVar2):
                                    if (uVar2 < 751) or (875 < uVar2):
                                        if (uVar2 < 876) or (999 < uVar2):
                                            self.notice(4065)
                                            self.hidden_timer(6, 17)
                                            self.hidden_timer(9, 19)
                                            self.hidden_timer(5, 2)
                                            return
                                        self.spawn_group(59)
                                        iVar4 = 80
                                    else:
                                        self.spawn_group(58)
                                        iVar4 = 70
                                else:
                                    self.spawn_group(57)
                                    iVar4 = 60
                            else:
                                self.spawn_group(56)
                                iVar4 = 50
                        else:
                            self.spawn_group(55)
                            iVar4 = 40
                    else:
                        self.spawn_group(54)
                        iVar4 = 30
                else:
                    self.spawn_group(53)
                    iVar4 = 20
                self.put(30, iVar4)
                self.notice(4065)
                self.hidden_timer(6, 17)
                self.hidden_timer(9, 19)
                self.hidden_timer(5, 2)
                return
            if uVar1 < 34:
                self.spawn_group(13)
                iVar4 = 14
            else:
                if (uVar1 < 34) or (66 < uVar1):
                    if (uVar1 < 67) or (99 < uVar1):
                        self.notice(4050)
                        self.put(38, 0)
                        self.hidden_timer(9, 0)
                        self.hidden_timer(4, 40)
                        return
                    iVar4 = 13
                else:
                    iVar4 = 14
                self.spawn_group(iVar4)
                iVar4 = 15
            self.spawn_group(iVar4)
            self.notice(4050)
            self.put(38, 0)
            self.hidden_timer(9, 0)
            self.hidden_timer(4, 40)
            return
        elif a1 == 5:
            if self.get(16) != 30:
                if self.get(16) != 40:
                    return
                if self.get(30) == 10:
                    self.spawn_group(26)
                    return
                if self.get(30) == 20:
                    self.spawn_group(27)
                    return
                if self.get(30) == 30:
                    self.spawn_group(28)
                    return
                if self.get(30) == 40:
                    self.spawn_group(29)
                    return
                if self.get(30) == 50:
                    self.spawn_group(48)
                    return
                if self.get(30) == 60:
                    self.spawn_group(49)
                    return
                if self.get(30) != 70:
                    if self.get(30) != 80:
                        return
                    self.spawn_group(51)
                    return
                self.spawn_group(50)
                return
            if uVar1 < 51:
                self.spawn_area(6112, 215, 103, 6, 1)
                self.spawn_area(6112, 215, 136, 6, 1)
                self.spawn_area(6112, 249, 136, 6, 1)
                a2 = 104
                iVar4 = 249
            else:
                if (uVar1 < 51) or (99 < uVar1):
                    self.hidden_timer(5, 20)
                    return
                self.spawn_area(6112, 216, 119, 6, 1)
                self.spawn_area(6112, 232, 103, 6, 1)
                self.spawn_area(6112, 248, 120, 6, 1)
                a2 = 136
                iVar4 = 231
            self.spawn_area(6112, iVar4, a2, 6, 1)
            self.hidden_timer(5, 20)
            return
        elif a1 == 6:
            if self.get(16) == 40:
                self.remove(6114)
                self.put(30, 0)
                self.hidden_timer(4, 28)
                return
        elif a1 == 7:
            if self.get(16) != 30:
                return
            uVar3 = self.fn_102413e0()
            if uVar3 == 25:
                self.add(29, 1)
                iVar4 = 303
            elif uVar3 == 26:
                self.add(29, 1)
                iVar4 = 304
            elif uVar3 == 27:
                self.add(29, 1)
                iVar4 = 305
            elif uVar3 == 28:
                self.add(29, 1)
                iVar4 = 306
            else:
                self.notice(4060)
                return
            self.brick_destroy(iVar4)
            self.notice(4060)
            return
        elif a1 == 8:
            if self.get(11) == 10:
                self.notice(4110)
                self.brick_open(201)
                iVar4 = 18
            elif self.get(11) == 20:
                self.notice(4220)
                self.brick_open(202)
                self.spawn_group(19)
                iVar4 = 19
            elif self.get(11) == 30:
                self.notice(4330)
                self.brick_open(203)
                self.spawn_group(25)
                iVar4 = 20
            else:
                if self.get(11) != 40:
                    return
                self.notice(4440)
                self.brick_open(204)
                iVar4 = 21
            self.put(iVar4, 100)
            self.notice(2010)
            self.exp_party(1500000)
            return
        elif a1 == 9:
            if self.get(16) < 40:
                if self.get(38) == 0:
                    self.notice(4015)
                    self.put(38, 10)
                    self.hidden_timer(9, 2)
                    return
                if self.get(38) == 10:
                    self.notice(4015)
                    return
            elif self.get(16) == 40:
                if self.info_b4(6232, 4) == 1:
                    self.notice(4066)
                else:
                    self.notice(4067)
                    self.monster_status(6130, 6228, 2)
                self.hidden_timer(6, 1)

    def on_kill_monster(self, a1, *rest):
        if a1 in (6104, 6105, 6106, 6107):
            if self.get(4) < 5:
                self.notice(4010)
                self.notice(4011)
                self.add(4, 1)
                return
            if self.get(4) == 5:
                self.notice(4020)
                self.spawn_around(6103, 5, 2)
                self.put(4, 0)
            return
        elif a1 == 6129:
            self.mission_remove(17)
            self.mission_start(18)
            self.notice(3300)
            self.remove(6112)
            self.remove(6113)
            self.remove(6127)
            for x in (9, 4, 5, 6):
                self.stop_timer(x)
            iVar2 = 30
        elif a1 == 6130:
            self.mission_done(18)
            self.notice(3400)
            self.remove(6114)
            self.remove(6115)
            self.stop_timer(9)
            self.stop_timer(4)
            self.stop_timer(6)
            iVar2 = 40
        else:
            return
        self.put(11, iVar2)
        self.hidden_timer(8, 7)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 301:
            self.mission_remove(15)
            self.mission_start(16)
            self.brick_open(301)
            self.notice(3100)
            self.stop_timer(4)
            self.remove(6108)
            self.remove(6109)
            a1 = 10
        else:
            if a1 != 302:
                return
            self.mission_remove(16)
            self.mission_start(17)
            self.notice(3200)
            self.brick_open(302)
            self.remove(6110)
            self.remove(6134)
            self.stop_timer(4)
            self.stop_timer(9)
            a1 = 20
        self.put(11, a1)
        self.hidden_timer(8, 7)

    def on_npc_click(self, a1, *rest):
        if a1 == 4200:
            if self.get(21) == 100:
                self.dialog(10010)
                return
            if self.get(18) != 0:
                self.dialog(10005)
                return
            self.dialog(10000)
            return
        elif a1 == 4201:
            if self.get(18) != 100:
                self.dialog(10100)
                return
            self.notice_to(4500)
            return
        elif a1 == 4202:
            if self.get(19) != 100:
                self.dialog(10200)
                return
            self.notice_to(4500)
            return
        elif a1 == 4203:
            if self.get(20) != 100:
                self.dialog(10300)
                return
            self.notice_to(4500)
            return
        elif a1 == 4204:
            if self.get(21) != 100:
                self.dialog(10400)
                return
            self.notice_to(4500)
            return
        elif a1 == 4205:
            if self.get(18) == 100:
                self.dialog(11000)
                return
        elif a1 == 4206:
            if self.get(19) == 100:
                self.dialog(12000)
                return
        elif a1 == 4207:
            if self.get(20) == 100:
                self.dialog(13000)
                return
        elif a1 == 4208:
            if self.get(21) == 100:
                self.dialog(14000)
                return
        else:
            return
        self.dialog(20000)

    def on_npc_answer(self, a1, a2, *rest):
        self.random(100)
        if a2 < 10411:
            if a2 == 10410:
                if a1 == 4204:
                    if self.get(20) != 100:
                        self.notice_to(4005)
                        return
                    if self.get(15) == 40:
                        self.move(237, 423)
                        return
                    self.notice(4400)
                    self.move(237, 423)
                    self.put(16, 40)
                    iVar1 = 40
                    self.put(15, iVar1)
                    self.hidden_timer(3, 0)
                    return
            elif a2 < 10111:
                if a2 == 10110:
                    if a1 == 4201:
                        if self.get(17) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 10:
                            self.move(365, 440)
                            return
                        self.notice(4100)
                        self.move(365, 440)
                        self.put(16, 10)
                        iVar1 = 10
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
                elif a2 == 10001:
                    if a1 == 4200:
                        if self.get(17) == 100:
                            self.notice_to(5110)
                            return
                        self.notice(5100)
                        self.mission_remove(13)
                        self.mission_start(14)
                        self.mission_start(15)
                        self.put(17, 100)
                        return
                elif ((a2 != 10006) and (a2 == 10011)) and (a1 == 4200):
                    if self.get(15) == 100:
                        self.notice_to(5040)
                        return
                    self.mission_done(14)
                    self.mission_remove(18)
                    self.mission_start(19)
                    self.brick_open(103)
                    self.notice(5030)
                    self.notice(5035)
                    self.put(0, 3)
                    self.put(15, 100)
                    self.hidden_timer(4, 5)
                    return
            elif a2 == 10210:
                if a1 == 4202:
                    if self.get(18) != 100:
                        self.notice_to(4005)
                        return
                    if self.get(15) == 20:
                        self.move(398, 104)
                        return
                    self.notice(4200)
                    self.move(398, 104)
                    self.put(16, 20)
                    iVar1 = 20
                    self.put(15, iVar1)
                    self.hidden_timer(3, 0)
                    return
            elif (a2 == 10310) and (a1 == 4203):
                if self.get(19) != 100:
                    self.notice_to(4005)
                    return
                if self.get(15) == 30:
                    self.move(252, 119)
                    return
                self.notice(4300)
                self.move(252, 119)
                self.put(16, 30)
                iVar1 = 30
                self.put(15, iVar1)
                self.hidden_timer(3, 0)
                return
        elif a2 < 13002:
            if a2 == 13001:
                if a1 == 4207:
                    self.notice_to(5400)
                    self.move(294, 236)
                    return
            elif a2 == 11001:
                if a1 == 4205:
                    self.notice_to(5200)
                    self.move(330, 291)
                    return
            elif (a2 == 12001) and (a1 == 4206):
                self.notice_to(5300)
                self.move(330, 236)
                return
        elif (a2 == 14001) and (a1 == 4208):
            if self.has_room(6729) == 0:
                self.notice_to(500)
                return
            self.give(6729, 1)
            self.notice_to(5800)
            self.move(294, 291)

    def on_kill_pc_by(self, *rest):
        self.add(39, 1)

    def fn_102413e0(self):
        free = [k for k in (25, 26, 27, 28) if self.get(k) == 0]              # one of the portals that were not used yet
        if not free: return 25
        k = free[self.random(len(free))]; self.put(k, 10)
        return k


class Stage3(Script):
    def on_timer(self, a1, *rest):
        self.random(100)
        if a1 == 4:
            for x in (30, 31, 32, 33, 35):
                self.spawn_group(x)
        else:
            if a1 == 8:
                self.notice(4070)
                self.put(0, 4)
                self.put(12, 100)
                return
            if a1 == 9:
                if self.get(6) == 100:
                    self.brick_destroy(501)
                    self.put(6, 200)
                    self.hidden_timer(9, 2)
                    return
                if self.get(6) == 200:
                    self.brick_destroy(401)
                    self.spawn_group(34)

    def on_kill_monster(self, a1, *rest):
        if a1 in (6104, 6105, 6106, 6107):
            if self.get(4) < 5:
                self.notice(4010)
                self.notice(4011)
                self.add(4, 1)
                return
            if self.get(4) == 5:
                self.notice(4020)
                self.spawn_around(6103, 5, 2)
                self.put(4, 0)
        elif a1 in (6118, 6136):
            if self.count(1) < 59:
                self.add_count(1, 1)
                self.notice(4002)
                return
            if self.count(1) == 59:
                if self.count(2) == 4:
                    self.mission_done(19)
                    self.mission_start(20)
                    self.notice(4004)
                    self.notice(3050)
                    self.set_count(1, 60)
                    self.put(6, 100)
                    self.hidden_timer(9, 5)
                    return
                self.set_count(1, 60)
                self.notice(4002)
                return
        elif a1 == 6133:
            self.mission_done(20)
            self.mission_start(21)
            self.notice(3500)
            self.hidden_timer(8, 8)
            return
        elif a1 == 6135:
            if self.count(2) < 3:
                self.add_count(2, 1)
                self.notice(4003)
                return
            if self.count(2) == 3:
                if self.count(1) == 60:
                    self.mission_done(19)
                    self.mission_start(20)
                    self.notice(4004)
                    self.notice(3050)
                    self.set_count(2, 4)
                    self.put(6, 100)
                    self.hidden_timer(9, 10)
                    return
                self.set_count(2, 4)
                self.notice(4003)

    def on_npc_click(self, a1, *rest):
        if a1 == 4200:
            if self.get(21) != 100:
                return
            self.dialog(10010)
            return
        elif a1 == 4201:
            if self.get(18) != 100:
                self.dialog(10100)
                return
        elif a1 == 4202:
            if self.get(19) != 100:
                self.dialog(10200)
                return
        elif a1 == 4203:
            if self.get(20) != 100:
                self.dialog(10300)
                return
        elif a1 == 4204:
            if self.get(21) != 100:
                self.dialog(10400)
                return
        elif a1 == 4205:
            if self.get(18) == 100:
                self.dialog(11000)
                return
            self.dialog(20000)
            return
        elif a1 == 4206:
            if self.get(19) == 100:
                self.dialog(12000)
                return
            self.dialog(20000)
            return
        elif a1 == 4207:
            if self.get(20) == 100:
                self.dialog(13000)
                return
            self.dialog(20000)
            return
        elif a1 == 4208:
            if self.get(21) == 100:
                self.dialog(14000)
                return
            self.dialog(20000)
            return
        elif a1 == 4209:
            if self.get(12) == 100:
                self.dialog(30000)
                return
            self.dialog(31000)
            return
        else:
            return
        self.notice_to(4500)

    def on_npc_answer(self, a1, a2, *rest):
        self.random(100)
        if a2 < 11002:
            if a2 == 11001:
                if a1 == 4205:
                    self.notice_to(5200)
                    self.move(330, 291)
                    return
            else:
                if 10210 < a2:
                    if a2 == 10310:
                        if a1 != 4203:
                            return
                        if self.get(19) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 30:
                            self.move(252, 119)
                            return
                        self.notice(4300)
                        self.move(252, 119)
                        self.put(16, 30)
                        iVar1 = 30
                    else:
                        if a2 != 10410:
                            return
                        if a1 != 4204:
                            return
                        if self.get(20) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 40:
                            self.move(237, 423)
                            return
                        self.notice(4400)
                        self.move(237, 423)
                        self.put(16, 40)
                        iVar1 = 40
                    self.put(15, iVar1)
                    self.hidden_timer(3, 0)
                    return
                if a2 == 10210:
                    if a1 == 4202:
                        if self.get(18) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 20:
                            self.move(398, 104)
                            return
                        self.notice(4200)
                        self.move(398, 104)
                        self.put(16, 20)
                        iVar1 = 20
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
                elif a2 != 10006:
                    if a2 == 10011:
                        if (a1 == 4200) and ((iVar1 := self.get(15)), (iVar1 == 100))[-1]:
                            self.notice(5040)
                            return
                    elif (a2 == 10110) and (a1 == 4201):
                        if self.get(17) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 10:
                            self.move(365, 440)
                            return
                        self.notice(4100)
                        self.move(365, 440)
                        self.put(16, 10)
                        iVar1 = 10
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
        elif a2 < 20002:
            if a2 != 20001:
                if a2 == 12001:
                    if a1 == 4206:
                        self.notice_to(5300)
                        self.move(330, 236)
                        return
                elif a2 == 13001:
                    if a1 == 4207:
                        self.notice_to(5400)
                        self.move(294, 236)
                        return
                elif (a2 == 14001) and (a1 == 4208):
                    if self.has_room(6729) != 0:
                        self.give(6729, 1)
                        self.notice_to(5800)
                        self.move(294, 291)
                        return
                    self.notice_to(500)
                    return
        elif (a2 == 30001) and (a1 == 4209):
            self.move(39, 254)
            self.notice_to(5500)

    def on_kill_pc_by(self, *rest):
        self.add(39, 1)


class Stage4(Script):
    def on_timer(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 2:
            self.notice(4080)
            self.spawn_group(36)
            self.hidden_timer(4, 60)
            self.hidden_timer(5, 120)
            return
        elif a1 == 4:
            if uVar1 < 51:
                for a in ((6117, 38, 371, 4, 1), (6117, 38, 390, 4, 1), (6117, 38, 410, 4, 1), (6117, 48, 380, 4, 1), (6117, 48, 400, 4, 1),
                          (6117, 59, 371, 4, 1), (6117, 59, 390, 4, 1), (6117, 59, 410, 4, 1), (6117, 68, 400, 4, 1), (6117, 68, 379, 4, 1),
                          (6117, 79, 371, 4, 1), (6117, 79, 389, 4, 1), (6117, 79, 409, 4, 1), (6117, 89, 378, 4, 1)):
                    self.spawn_area(*a)
                iVar2 = 399
            else:
                if (uVar1 < 51) or (99 < uVar1):
                    self.hidden_timer(6, 8)
                    return
                for a in ((6117, 38, 380, 4, 1), (6117, 38, 400, 4, 1), (6117, 38, 371, 4, 1), (6117, 48, 390, 4, 1), (6117, 48, 410, 4, 1),
                          (6117, 59, 380, 4, 1), (6117, 59, 400, 4, 1), (6117, 59, 371, 4, 1), (6117, 68, 389, 4, 1), (6117, 68, 409, 4, 1),
                          (6117, 79, 379, 4, 1), (6117, 79, 400, 4, 1), (6117, 79, 371, 4, 1), (6117, 89, 389, 4, 1)):
                    self.spawn_area(*a)
                iVar2 = 409
            self.spawn_area(6117, 89, iVar2, 4, 1)
            self.hidden_timer(6, 8)
            return
        elif a1 == 5:
            for a in ((6117, 38, 371, 4, 1), (6117, 38, 390, 4, 1), (6117, 38, 410, 4, 1), (6117, 48, 380, 4, 1), (6117, 48, 400, 4, 1),
                      (6117, 59, 371, 4, 1), (6117, 59, 390, 4, 1), (6117, 59, 410, 4, 1), (6117, 68, 400, 4, 1), (6117, 68, 379, 4, 1),
                      (6117, 79, 371, 4, 1), (6117, 79, 389, 4, 1), (6117, 79, 409, 4, 1), (6117, 89, 378, 4, 1), (6117, 89, 399, 4, 1),
                      (6117, 38, 380, 4, 1), (6117, 38, 400, 4, 1), (6117, 38, 371, 4, 1), (6117, 48, 390, 4, 1), (6117, 48, 410, 4, 1),
                      (6117, 59, 380, 4, 1), (6117, 59, 400, 4, 1), (6117, 59, 371, 4, 1), (6117, 68, 389, 4, 1), (6117, 68, 409, 4, 1),
                      (6117, 79, 379, 4, 1), (6117, 79, 400, 4, 1), (6117, 79, 371, 4, 1), (6117, 89, 389, 4, 1), (6117, 89, 409, 4, 1)):
                self.spawn_area(*a)
            if self.count(10) == 0:
                self.stop_timer(4)
                self.stop_timer(6)
                self.set_count(10, 100)
                return
        elif a1 == 6:
            self.remove(6117)
            self.hidden_timer(4, 2)
            return
        elif a1 == 8:
            if self.get(35) == 0:
                self.notice(3600)
                self.put(35, 10)
                self.hidden_timer(8, 7)
                return
            if self.get(35) == 10:
                self.timer(1, 120)
                self.put(35, 20)
                self.put(13, 100)
                self.put(31, 200)

    def on_kill_monster(self, a1, *rest):
        if 6103 < a1:
            if a1 < 6108:
                if self.get(4) < 5:
                    self.notice(4010)
                    self.notice(4011)
                    self.add(4, 1)
                    return
                if self.get(4) == 5:
                    self.notice(4020)
                    self.spawn_around(6103, 5, 2)
                    self.put(4, 0)
            elif a1 == 6131:
                if self.get(39) == 0:
                    self.notice(1030)
                    self.exp_party(2500000)
                self.notice(1010)
                self.mission_done(21)
                self.remove(6117)
                for x in (0, 4, 6, 5):
                    self.stop_timer(x)
                self.hidden_timer(8, 4)

    def on_npc_click(self, a1, *rest):
        if a1 == 4200:
            if self.get(21) != 100:
                return
            self.dialog(10010)
            return
        elif a1 == 4201:
            if self.get(18) != 100:
                self.dialog(10100)
                return
        elif a1 == 4202:
            if self.get(19) != 100:
                self.dialog(10200)
                return
        elif a1 == 4203:
            if self.get(20) != 100:
                self.dialog(10300)
                return
        elif a1 == 4204:
            if self.get(21) != 100:
                self.dialog(10400)
                return
        elif a1 == 4205:
            if self.get(18) == 100:
                self.dialog(11000)
                return
            self.dialog(20000)
            return
        elif a1 == 4206:
            if self.get(19) == 100:
                self.dialog(12000)
                return
            self.dialog(20000)
            return
        elif a1 == 4207:
            if self.get(20) == 100:
                self.dialog(13000)
                return
            self.dialog(20000)
            return
        elif a1 == 4208:
            if self.get(21) == 100:
                self.dialog(14000)
                return
            self.dialog(20000)
            return
        elif a1 == 4209:
            if self.get(12) == 100:
                self.dialog(30000)
                return
            self.dialog(31000)
            return
        elif a1 == 4210:
            if self.get(31) == 100:
                self.dialog(41000)
                return
            self.dialog(40000)
            return
        elif a1 == 4211:
            if self.get(31) == 100:
                self.dialog(51000)
                return
            if self.get(13) == 100:
                self.dialog(60000)
                return
            if self.get(14) == 100:
                self.dialog(61000)
                return
            self.dialog(50000)
            return
        else:
            return
        self.notice_to(4500)

    def on_npc_answer(self, a1, a2, *rest):
        self.random(100)
        if a2 < 20002:
            if a2 != 20001:
                if a2 < 10411:
                    if a2 == 10410:
                        if a1 == 4204:
                            if self.get(20) != 100:
                                self.notice_to(4005)
                                return
                            if self.get(15) == 40:
                                self.move(237, 423)
                                return
                            self.notice(4400)
                            self.move(237, 423)
                            self.put(16, 40)
                            iVar1 = 40
                            self.put(15, iVar1)
                            self.hidden_timer(3, 0)
                            return
                    elif a2 < 10111:
                        if a2 == 10110:
                            if a1 == 4201:
                                if self.get(17) != 100:
                                    self.notice_to(4005)
                                    return
                                if self.get(15) == 10:
                                    self.move(365, 440)
                                    return
                                self.notice(4100)
                                self.move(365, 440)
                                self.put(16, 10)
                                iVar1 = 10
                                self.put(15, iVar1)
                                self.hidden_timer(3, 0)
                                return
                        elif (((a2 != 10006) and (a2 == 10011)) and (a1 == 4200)) and ((iVar1 := self.get(15)), (iVar1 == 100))[-1]:
                            self.notice(5040)
                            return
                    elif a2 == 10210:
                        if a1 == 4202:
                            if self.get(18) != 100:
                                self.notice_to(4005)
                                return
                            if self.get(15) == 20:
                                self.move(398, 104)
                                return
                            self.notice(4200)
                            self.move(398, 104)
                            self.put(16, 20)
                            iVar1 = 20
                            self.put(15, iVar1)
                            self.hidden_timer(3, 0)
                            return
                    elif (a2 == 10310) and (a1 == 4203):
                        if self.get(19) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 30:
                            self.move(252, 119)
                            return
                        self.notice(4300)
                        self.move(252, 119)
                        self.put(16, 30)
                        iVar1 = 30
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
                elif a2 < 13002:
                    if a2 == 13001:
                        if a1 == 4207:
                            self.notice_to(5400)
                            self.move(294, 236)
                            return
                    elif a2 == 11001:
                        if a1 == 4205:
                            self.notice_to(5200)
                            self.move(330, 291)
                            return
                    elif (a2 == 12001) and (a1 == 4206):
                        self.notice_to(5300)
                        self.move(330, 236)
                        return
                elif (a2 == 14001) and (a1 == 4208):
                    if self.has_room(6729) != 0:
                        self.give(6729, 1)
                        self.notice_to(5800)
                        self.move(294, 291)
                        return
                    self.notice_to(500)
                    return
        elif a2 < 50002:
            if a2 == 50001:
                if a1 == 4211:
                    if self.get(31) != 100:
                        self.brick_destroy(502)
                        self.notice(3060)
                        self.put(31, 100)
                        self.hidden_timer(2, 4)
                        return
                    self.notice_to(3065)
                    return
            elif a2 < 40002:
                if a2 == 40001:
                    if a1 == 4210:
                        if self.get(13) == 0:
                            self.notice_to(5600)
                        self.move(68, 388)
                        return
                elif (a2 == 30001) and (a1 == 4209):
                    self.move(39, 254)
                    self.notice_to(5500)
                    return
        else:
            if a2 < 60003:
                if a2 != 60002:
                    if a2 == 51001:
                        return
                    if a2 != 60001:
                        return
                    if a1 != 4211:
                        return
                    if self.get(32) != 0:
                        if self.get(32) != 100:
                            return
                        self.notice_to(5700)
                        self.move(79, 82)
                        return
                    if self.has_item(6726) != 0:
                        self.mission_start(22)
                        self.take(6726, 1)
                        self.timer(0, 1200)
                        self.stop_timer(1)
                        self.notice(1000)
                        self.notice_to(5700)
                        self.move_party(79, 82)
                        self.put(0, 5)
                        self.put(32, 100)
                        self.hidden_timer(2, 5)
                        return
                    self.notice_to(200)
                    return
            elif a2 != 61001:
                return
            self.expel()

    def on_kill_pc_by(self, *rest):
        self.add(39, 1)


class Stage5(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.get(24) == 0:
                self.notice(3070)
                self.put(24, 100)
                self.hidden_timer(2, 7)
                return
            if self.get(24) == 100:
                self.brick_open(503)
                self.put(10, 0)
                self.hidden_timer(4, 8)
                return
        elif a1 == 4:
            if self.get(10) == 0:
                self.brick_close(503)
                self.notice(4600)
                self.spawn_group(37)
                return
            if self.get(10) == 10:
                self.notice(4602)
                self.spawn_group(38)
                return
            if self.get(10) == 20:
                self.notice(4602)
                self.spawn_group(39)
                return
            if self.get(33) == 15:
                self.notice(4610)
                self.spawn_group(40)
                self.put(33, 20)
                return
            if self.get(33) == 25:
                self.notice(4710)
                self.spawn_group(41)
                self.put(33, 30)
                return
            if self.get(37) == 10:
                self.spawn_group(52)
                self.put(37, 20)
                self.hidden_timer(4, 30)
                return
            if self.get(37) == 20:
                self.spawn_group(42)
                self.put(37, 30)
                self.hidden_timer(4, 40)
                return
            if self.get(37) == 30:
                self.spawn_group(52)
                self.put(37, 40)
                return
        elif a1 == 5:
            if self.get(36) == 0:
                self.brick_destroy(403)
                self.spawn_group(42)
                self.spawn_group(47)
                self.put(36, 10)
                self.put(37, 10)
                self.hidden_timer(5, 20)
                self.hidden_timer(4, 30)
                return
            if self.get(36) == 10:
                self.spawn_group(43)
                self.spawn_group(44)
                self.spawn_group(45)
                self.hidden_timer(6, 10)
                return
        elif a1 == 6:
            self.remove(43)
            self.remove(44)
            self.remove(45)
            self.hidden_timer(5, 20)
            return
        elif a1 == 8:
            if self.get(34) == 0:
                self.notice(3700)
                self.put(14, 100)
                self.put(34, 10)
                self.hidden_timer(8, 6)
                return
            if self.get(34) == 10:
                self.dungeon_cc()
                self.put(34, 20)
                self.hidden_timer(8, 2)
                return
            if self.get(34) == 20:
                self.notice(1035)
                self.dungeon_c8(67, 464)
                self.timer(1, 120)
                self.put(34, 100)
        elif a1 == 9:
            if self.get(33) == 0:
                self.brick_destroy(503)
                self.notice(4700)
                self.notice(3075)
                self.put(33, 5)
                self.hidden_timer(9, 3)
                return
            if self.get(33) == 5:
                self.brick_create(504)
                self.put(33, 10)
                self.hidden_timer(9, 2)
                return
            if self.get(33) == 10:
                self.brick_open(504)
                self.notice(3080)
                self.put(33, 15)
                self.hidden_timer(4, 5)
                self.hidden_timer(9, 7)
                return
            if self.get(33) == 20:
                self.brick_destroy(504)
                self.notice(3090)
                self.put(33, 25)
                self.hidden_timer(4, 6)
                self.hidden_timer(5, 7)

    def on_kill_monster(self, a1, *rest):
        if self.get(10) == 0:
            if ((a1 == 6119) or (a1 == 6137)) or (a1 == 6139):
                if self.get(7) < 2:
                    self.add(7, 1)
                    return
                if self.get(7) == 2:
                    self.notice(4601)
                    self.put(10, 10)
                    self.put(8, 0)
                    self.put(9, 0)
                    self.hidden_timer(4, 7)
                    return
            return
        if self.get(10) == 10:
            if a1 in (6119, 6120, 6122, 6137, 6139):
                if self.get(8) < 4:
                    self.add(8, 1)
                    return
                if self.get(8) != 4:
                    return
                self.notice(4601)
                self.put(10, 20)
                self.put(9, 0)
                self.hidden_timer(4, 7)
                return
            else:
                return
        if self.get(10) == 20:
            if a1 in (6119, 6120, 6121, 6122, 6137, 6138, 6139):
                if self.get(9) < 6:
                    self.add(9, 1)
                    return
                if self.get(9) != 6:
                    return
                self.mission_done(22)
                self.mission_start(23)
                self.notice(4601)
                self.put(10, 30)
                self.put(33, 0)
                self.hidden_timer(9, 7)
                return
            else:
                return
        if a1 < 6104:
            return
        if a1 < 6108:
            if self.get(4) < 5:
                self.notice(4010)
                self.notice(4011)
                self.add(4, 1)
                return
            if self.get(4) != 5:
                return
            self.notice(4020)
            self.spawn_around(6103, 5, 2)
            self.put(4, 0)
            return
        if a1 != 6132:
            return
        if self.get(39) == 0:
            self.notice(1030)
            iVar1 = 5000000
        else:
            if self.get(39) == 0:
                self.mission_done(23)
                for x in (6140, 6128, 6125, 6126, 6127, 6128):
                    self.remove(x)
                for x in (0, 4, 5, 6):
                    self.stop_timer(x)
                self.put(13, 200)
                self.hidden_timer(8, 4)
                return
            self.notice(1010)
            iVar1 = 2500000
        self.exp_party(iVar1)
        self.mission_done(23)
        for x in (6140, 6128, 6125, 6126, 6127, 6128):
            self.remove(x)
        for x in (0, 4, 5, 6):
            self.stop_timer(x)
        self.put(13, 200)
        self.hidden_timer(8, 4)

    def on_npc_click(self, a1, *rest):
        if a1 == 4200:
            if self.get(21) != 100:
                return
            self.dialog(10010)
            return
        elif a1 == 4201:
            if self.get(18) != 100:
                self.dialog(10100)
                return
        elif a1 == 4202:
            if self.get(19) != 100:
                self.dialog(10200)
                return
        elif a1 == 4203:
            if self.get(20) != 100:
                self.dialog(10300)
                return
        elif a1 == 4204:
            if self.get(21) != 100:
                self.dialog(10400)
                return
        elif a1 == 4205:
            if self.get(18) == 100:
                self.dialog(11000)
                return
            self.dialog(20000)
            return
        elif a1 == 4206:
            if self.get(19) == 100:
                self.dialog(12000)
                return
            self.dialog(20000)
            return
        elif a1 == 4207:
            if self.get(20) == 100:
                self.dialog(13000)
                return
            self.dialog(20000)
            return
        elif a1 == 4208:
            if self.get(21) == 100:
                self.dialog(14000)
                return
            self.dialog(20000)
            return
        elif a1 == 4209:
            if self.get(12) == 100:
                self.dialog(30000)
                return
            self.dialog(31000)
            return
        elif a1 == 4210:
            if self.get(31) == 100:
                self.dialog(41000)
                return
            self.dialog(40000)
            return
        elif a1 == 4211:
            if self.get(31) == 100:
                self.dialog(51000)
                return
            if self.get(13) == 100:
                self.dialog(60000)
                return
            if self.get(14) == 100:
                self.dialog(61000)
                return
            self.dialog(50000)
            return
        else:
            return
        self.notice_to(4500)

    def on_npc_answer(self, a1, a2, *rest):
        self.random(100)
        if a2 < 14002:
            if a2 == 14001:
                if a1 == 4208:
                    if self.has_room(6729) != 0:
                        self.give(6729, 1)
                        self.notice_to(5800)
                        self.move(294, 291)
                        return
                    self.notice_to(500)
                    return
            elif a2 < 10311:
                if a2 == 10310:
                    if a1 == 4203:
                        if self.get(19) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 30:
                            self.move(252, 119)
                            return
                        self.notice(4300)
                        self.move(252, 119)
                        self.put(16, 30)
                        iVar1 = 30
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
                elif a2 == 10011:
                    if (a1 == 4200) and ((iVar1 := self.get(15)), (iVar1 == 100))[-1]:
                        self.notice(5040)
                        return
                elif a2 == 10110:
                    if a1 == 4201:
                        if self.get(17) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 10:
                            self.move(365, 440)
                            return
                        self.notice(4100)
                        self.move(365, 440)
                        self.put(16, 10)
                        iVar1 = 10
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
                elif a2 == 10210:
                    if a1 == 4202:
                        if self.get(18) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 20:
                            self.move(398, 104)
                            return
                        self.notice(4200)
                        self.move(398, 104)
                        self.put(16, 20)
                        iVar1 = 20
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
            elif a2 < 12002:
                if a2 == 12001:
                    if a1 == 4206:
                        self.notice_to(5300)
                        self.move(330, 236)
                        return
                elif a2 == 10410:
                    if a1 == 4204:
                        if self.get(20) != 100:
                            self.notice_to(4005)
                            return
                        if self.get(15) == 40:
                            self.move(237, 423)
                            return
                        self.notice(4400)
                        self.move(237, 423)
                        self.put(16, 40)
                        iVar1 = 40
                        self.put(15, iVar1)
                        self.hidden_timer(3, 0)
                        return
                elif (a2 == 11001) and (a1 == 4205):
                    self.notice_to(5200)
                    self.move(330, 291)
                    return
            elif (a2 == 13001) and (a1 == 4207):
                self.notice_to(5400)
                self.move(294, 236)
                return
        elif a2 < 41002:
            if a2 != 41001:
                if a2 < 31002:
                    if (((a2 != 31001) and (a2 != 20001)) and (a2 == 30001)) and (a1 == 4209):
                        self.move(39, 254)
                        self.notice_to(5500)
                        return
                elif (a2 == 40001) and (a1 == 4210):
                    if self.get(13) == 0:
                        self.notice_to(5600)
                    self.move(68, 388)
                    return
        else:
            if a2 < 60003:
                if a2 != 60002:
                    if a2 == 51001:
                        return
                    if a2 != 60001:
                        return
                    if a1 != 4211:
                        return
                    if self.get(32) != 100:
                        return
                    self.notice_to(5700)
                    self.move(79, 82)
                    return
            elif a2 != 61001:
                return
            self.expel()
            self.put(2, 100)

    def on_kill_pc_by(self, *rest):
        self.add(39, 1)


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4, Stage5,)
    def can_enter(self, *rest):
        if self.admitted() == 0:
            uVar2 = self.fn_10164af0(200000)
            if self.money() < uVar2:
                self.notice_to(100)
                return 0
            iVar1 = self.fn_10164af0(200000)
            self.take_money(iVar1)
            self.admit()
        self.enter(159, 482, 430)
        return 1

    def on_create(self, *rest):
        self.put(0, 1)
        self.mission_start(10)
        self.spawn_group(1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 10)
            self.notice(1020)
            self.remove_all()
        else:
            if a1 == 1:
                self.close()
                return
            iVar1 = self.get(0)
            piVar2 = self.fn_102403a0(iVar1)
            if piVar2 != 0:
                piVar2.on_timer(a1)

    def on_kill_monster(self, *a):
        iVar2 = self.get(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        elif iVar2 == 5:
            piVar3 = self.kid(4)
        else:
            return
        if piVar3 != 0:
            piVar3.on_kill_monster(*a)

    def on_destroy_brick(self, *a):
        iVar2 = self.get(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        elif iVar2 == 5:
            piVar3 = self.kid(4)
        else:
            return
        if piVar3 != 0:
            piVar3.on_destroy_brick(*a)

    def on_npc_click(self, *a):
        iVar2 = self.get(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        elif iVar2 == 5:
            piVar3 = self.kid(4)
        else:
            return
        if piVar3 != 0:
            piVar3.on_npc_click(*a)

    def on_npc_answer(self, *a):
        iVar2 = self.get(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        elif iVar2 == 5:
            piVar3 = self.kid(4)
        else:
            return
        if piVar3 != 0:
            piVar3.on_npc_answer(*a)

    def on_kill_pc_by(self, *a):
        iVar2 = self.get(0)
        if iVar2 == 1:
            piVar3 = self.kid(0)
        elif iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        elif iVar2 == 5:
            piVar3 = self.kid(4)
        else:
            return
        if piVar3 != 0:
            piVar3.on_kill_pc_by(*a)

    def on_delete_status(self, a1, *rest):
        if a1 == 6233:
            self.spawn_at_actor(6141)

    def fn_102403a0(self, a1, *rest):
        if a1 == 1:
            return self.kid(0)
        elif a1 == 2:
            return self.kid(1)
        elif a1 == 3:
            return self.kid(2)
        elif a1 == 4:
            return self.kid(3)
        elif a1 == 5:
            return self.kid(4)
        else:
            return 0

    def fn_10164af0(self, a1, *rest):
        if self.premium_b() == 1:
            if self.premium_a() == 1:
                return a1 - (a1 // 5)
        if self.premium_b() != 1:
            if self.premium_a() != 1:
                return a1
        return a1 - (a1 // 10)
