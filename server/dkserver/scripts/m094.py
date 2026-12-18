"""Map_94_DarkSeal_01.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034d120)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 2:
            iVar2 = self.get(0)
            if (iVar2 != 10) and ((iVar2 := self.get(2)), (iVar2 != 100))[-1]:
                self.timer(0, 2100)
                self.brick_open(101)
                self.notice(2000)
                self.put(2, 100)
                for x in (102, 103, 104, 105, 106, 107, 108, 109, 122, 500, 600):
                    self.brick_create(x)
                self.spawn_group(1)
                self.spawn_group(21)
                return
        elif a1 == 3:
            if self.get(84) == 50:
                self.stop_timer(3)
                self.stop_timer(6)
                self.stop_timer(7)
                for a in ((3, 0), (4, 0), (8, 0), (9, 0), (21, 100)):
                    self.put(*a)
                for x in (5214, 5213, 5222, 5221, 5225, 5226, 5227, 5229, 5230, 5231):
                    self.remove(x)
                self.party_status_off(4024)
                self.party_status_off(6178)
                self.party_status_off(6177)
                self.hidden_timer(3, 3)
                self.put(84, 100)
                self.put(85, 50)
                return
            if self.get(85) == 50:
                self.brick_create(206)
                self.brick_create(207)
                self.notice(930)
                self.hidden_timer(3, 2)
                self.put(85, 100)
                self.put(86, 50)
                return
            if self.get(86) == 50:
                self.brick_open(206)
                self.brick_open(207)
                self.brick_close(106)
                self.brick_close(107)
                self.put(86, 100)
                return
        elif a1 == 4:
            iVar2 = self.get(8)
            if (iVar2 == 10) and ((iVar2 := self.get(9)), (iVar2 == 10))[-1]:
                if self.get(20) == 50:
                    self.notice(800)
                    self.hidden_timer(4, 5)
                    self.put(20, 51)
                    self.put(50, 10)
                    self.brick_create(206)
                    self.brick_create(207)
                    return
                if self.get(20) == 51:
                    for x in (106, 107, 206, 207):
                        self.brick_open(x)
                    self.spawn(5213, 148, 409)
                    if uVar1 < 35:
                        self.spawn(5231, 132, 409)
                        if 68 < uVar1:
                            self.spawn(5230, 147, 418)
                            self.put(82, 1)
                            self.spawn(5214, 148, 87)
                            if uVar1 < 35:
                                self.spawn(5225, 135, 87)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    self.put(20, 52)
                                    return
                            elif uVar1 < 69:
                                self.spawn(5226, 148, 78)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    self.put(20, 52)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(500)
                                self.brick_open(600)
                                self.put(20, 52)
                                return
                            self.spawn(5227, 148, 97)
                            self.put(81, 1)
                            self.brick_open(500)
                            self.brick_open(600)
                            self.put(20, 52)
                            return
                    else:
                        if uVar1 < 69:
                            self.spawn(5229, 148, 398)
                            if 68 < uVar1:
                                self.spawn(5230, 147, 418)
                                self.put(82, 1)
                                self.spawn(5214, 148, 87)
                                if uVar1 < 35:
                                    self.spawn(5225, 135, 87)
                                    if uVar1 < 69:
                                        self.put(81, 1)
                                        self.brick_open(500)
                                        self.brick_open(600)
                                        self.put(20, 52)
                                        return
                                elif uVar1 < 69:
                                    self.spawn(5226, 148, 78)
                                    if uVar1 < 69:
                                        self.put(81, 1)
                                        self.brick_open(500)
                                        self.brick_open(600)
                                        self.put(20, 52)
                                        return
                                    self.spawn(5227, 148, 97)
                                    self.put(81, 1)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    self.put(20, 52)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(500)
                                self.brick_open(600)
                                self.put(20, 52)
                                return
                            self.put(82, 1)
                            self.spawn(5214, 148, 87)
                            if uVar1 < 35:
                                self.spawn(5225, 135, 87)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    self.put(20, 52)
                                    return
                            elif uVar1 < 69:
                                self.spawn(5226, 148, 78)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    self.put(20, 52)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(500)
                                self.brick_open(600)
                                self.put(20, 52)
                                return
                            self.spawn(5227, 148, 97)
                            self.put(81, 1)
                            self.brick_open(500)
                            self.brick_open(600)
                            self.put(20, 52)
                            return
                        self.spawn(5230, 147, 418)
                    self.put(82, 1)
                    self.spawn(5214, 148, 87)
                    if uVar1 < 35:
                        self.spawn(5225, 135, 87)
                        if uVar1 < 69:
                            self.put(81, 1)
                            self.brick_open(500)
                            self.brick_open(600)
                            self.put(20, 52)
                            return
                    elif uVar1 < 69:
                        self.spawn(5226, 148, 78)
                        if uVar1 < 69:
                            self.put(81, 1)
                            self.brick_open(500)
                            self.brick_open(600)
                            self.put(20, 52)
                            return
                        self.spawn(5227, 148, 97)
                        self.put(81, 1)
                        self.brick_open(500)
                        self.brick_open(600)
                        self.put(20, 52)
                        return
                    self.spawn(5227, 148, 97)
                    self.put(81, 1)
                    self.brick_open(500)
                    self.brick_open(600)
                    self.put(20, 52)
                    return
            if self.get(4) == 100:
                if self.get(22) == 50:
                    self.notice(802)
                    self.put(93, 100)
                    self.hidden_timer(8, 1)
                    self.hidden_timer(4, 3)
                    self.put(22, 51)
                    return
                if self.get(22) == 51:
                    for x in (104, 105, 108, 109):
                        self.brick_open(x)
                    self.notice(920)
                    self.put(22, 52)
                    return
            iVar2 = self.get(16)
            if (iVar2 == 58) and ((iVar2 := self.get(60)), (iVar2 == 50))[-1]:
                self.notice(832)
                self.hidden_timer(4, 3)
                self.spawn_group(10)
                self.spawn_group(16)
                self.put(60, 51)
                self.put(16, 100)
                return
            if self.get(5) == 30:
                if self.get(30) == 50:
                    self.notice(810)
                    self.hidden_timer(4, 3)
                    self.spawn(5215, 153, 249)
                    self.put(30, 51)
                    return
                if self.get(30) == 51:
                    self.hidden_timer(4, 2)
                    self.put(30, 52)
                    self.put(5, 100)
                    return
            if self.get(6) == 100:
                if self.get(31) == 50:
                    self.notice(815)
                    self.put(31, 51)
                    self.hidden_timer(4, 3)
                    return
                if self.get(31) == 51:
                    self.brick_destroy(301)
                    self.put(31, 52)
                    return
            if self.get(15) == 6:
                if self.get(40) == 50:
                    self.notice(820)
                    self.hidden_timer(4, 5)
                    self.brick_create(210)
                    self.put(40, 51)
                    return
                if self.get(40) == 51:
                    self.notice(821)
                    self.hidden_timer(4, 3)
                    self.put(40, 52)
                    self.spawn(2333, 300, 248)
                    self.brick_open(110)
                    self.brick_open(210)
                    self.notice(2100)
                    return
                if self.get(40) == 52:
                    self.brick_destroy(400)
                    self.brick_open(123)
                    self.brick_open(124)
                    self.brick_open(125)
                    self.put(40, 53)
                    return
            if self.get(7) == 100:
                if self.get(41) == 50:
                    self.notice(830)
                    self.hidden_timer(4, 3)
                    self.put(41, 51)
                    return
                if self.get(41) == 51:
                    self.notice(831)
                    self.hidden_timer(4, 2)
                    self.put(41, 52)
                    return
                if self.get(41) == 53:
                    self.put(41, 54)
        elif a1 == 5:
            self.timer(1, 60)
            return
        elif a1 == 6:
            if self.get(4) == 100:
                return
            if uVar1 < 35:
                self.spawn(5225, 135, 87)
                if uVar1 < 69:
                    self.put(81, 1)
                    return
            elif uVar1 < 69:
                self.spawn(5226, 148, 78)
                if uVar1 < 69:
                    self.put(81, 1)
                    return
                self.spawn(5227, 148, 97)
                self.put(81, 1)
                return
            self.spawn(5227, 148, 97)
            self.put(81, 1)
            return
        elif a1 == 7:
            if self.get(4) == 100:
                return
            if uVar1 < 35:
                self.spawn(5229, 132, 409)
                if uVar1 < 69:
                    self.put(82, 1)
                    return
            elif uVar1 < 69:
                self.spawn(5230, 148, 398)
                if uVar1 < 69:
                    self.put(82, 1)
                    return
                self.spawn(5231, 147, 418)
                self.put(82, 1)
                return
            self.spawn(5231, 147, 418)
            self.put(82, 1)
            return
        elif a1 == 8:
            if self.get(90) == 100:
                self.spawn_group(12)
                self.hidden_timer(8, 2)
                self.put(91, 100)
                self.put(90, 200)
            if self.get(91) == 100:
                self.spawn_group(22)
                self.hidden_timer(8, 2)
                self.put(92, 100)
                self.put(91, 200)
            if self.get(92) == 100:
                self.spawn_group(32)
                self.hidden_timer(8, 1)
                self.spawn_group(42)
                self.spawn_group(52)
                self.put(92, 200)
            if self.get(93) == 100:
                self.spawn_group(9)
                self.hidden_timer(8, 1)
                self.put(93, 200)
                self.put(94, 100)
            if self.get(94) == 100:
                self.spawn_group(19)
                self.hidden_timer(8, 1)
                self.put(94, 200)
                self.put(95, 100)
            if self.get(95) == 100:
                self.spawn_group(29)
                self.hidden_timer(8, 1)
                self.put(95, 200)
                self.put(96, 100)
            if self.get(96) == 100:
                self.spawn_group(39)
                self.hidden_timer(8, 1)
                self.put(96, 200)

    def on_kill_monster(self, a1, *rest):
        if 5224 < a1:
            if a1 == 5225:
                if self.get(4) != 100:
                    self.party_status(4024, 35)
                    self.notice(96)
                    self.sub(81, 1)
                    if self.get(81) == 0:
                        self.hidden_timer(6, 30)
                        return
            elif a1 == 5226:
                if self.get(4) != 100:
                    self.party_status(6177, 35)
                    self.notice(94)
                    self.sub(81, 1)
                    if self.get(81) == 0:
                        self.hidden_timer(6, 30)
                        return
            elif a1 == 5227:
                if self.get(4) != 100:
                    self.party_status(6178, 35)
                    self.notice(95)
                    self.sub(81, 1)
                    if self.get(81) == 0:
                        self.hidden_timer(6, 30)
                        return
            elif a1 == 5228:
                if self.get(6) != 100:
                    return
                self.add(15, 1)
                if self.get(15) != 6:
                    return
                iVar2 = 40
                self.put(iVar2, 50)
                self.hidden_timer(4, 1)
            elif a1 == 5229:
                if self.get(4) != 100:
                    self.party_status(4024, 35)
                    self.notice(96)
                    self.sub(82, 1)
                    if self.get(82) == 0:
                        self.hidden_timer(7, 30)
                        return
            elif a1 == 5230:
                if self.get(4) != 100:
                    self.party_status(6177, 35)
                    self.notice(94)
                    self.sub(82, 1)
                    if self.get(82) == 0:
                        self.hidden_timer(7, 30)
                        return
            elif a1 == 5231:
                if self.get(4) != 100:
                    self.party_status(6178, 35)
                    self.notice(95)
                    self.sub(82, 1)
                    if self.get(82) == 0:
                        self.hidden_timer(7, 30)
                        return
            elif a1 in (5232, 5233, 5236):
                if self.count(4) < 79:
                    self.add_count(4, 1)
                    iVar2 = self.count(4)
                    if (((iVar2 == 10) or ((iVar2 := self.count(4)), (iVar2 == 20))[-1]) or ((iVar2 := self.count(4)), (iVar2 == 30))[-1]) or (((iVar2 := self.count(4)), ((iVar2 == 40) or ((iVar2 := self.count(4)), (iVar2 == 50))[-1]))[-1] or ((iVar2 := self.count(4)), (iVar2 == 60))[-1]):
                        self.notice(300)
                        return
                    if self.count(4) == 70:
                        self.notice(300)
                        return
                elif self.count(4) == 79:
                    self.set_count(4, 80)
                    self.notice(300)
                    self.notice(910)
                    self.mission_done(11)
                    self.fn_1021e9b0(12)
                    return
            elif a1 in (5234, 5235):
                if 57 < self.get(16):
                    return
                if self.get(16) < 57:
                    self.add(16, 1)
                    return
                if self.get(16) == 57:
                    self.put(16, 58)
                    self.notice(2500)
                    self.mission_done(13)
                    self.fn_1021e9b0(14)
                    self.hidden_timer(4, 1)
                    self.put(60, 50)
                    return
                if self.get(5) < 29:
                    self.add(5, 1)
                    if self.get(5) != 20:
                        return
                    self.brick_close(120)
                    self.brick_close(121)
                    self.brick_create(301)
                    return
                if self.get(5) != 29:
                    return
                self.put(5, 30)
                self.notice(940)
                self.mission_done(14)
                self.fn_1021e9b0(15)
                iVar2 = 30
                self.put(iVar2, 50)
                self.hidden_timer(4, 1)
                return
            elif a1 == 5237:
                self.party_status(4022, 35)
                self.notice(91)
                return
            return
        if a1 == 5224:
            self.party_status(4022, 35)
            self.notice(91)
            return
        if a1 < 5218:
            if 5215 < a1:
                if self.get(1) == 30:
                    return
                if 28 < self.get(1):
                    if self.get(1) != 29:
                        return
                    self.mission_done(10)
                    self.fn_1021e9b0(11)
                    self.notice(900)
                    self.put(1, 35)
                    self.put(90, 100)
                    self.spawn_group(2)
                    self.hidden_timer(8, 1)
                    self.brick_open(102)
                    self.brick_open(103)
                    return
                self.add(1, 1)
                return
            if a1 < 5214:
                if a1 != 5213:
                    if a1 == 2333:
                        self.put(7, 100)
                        self.put(41, 50)
                        self.hidden_timer(4, 1)
                        self.brick_open(101)
                        self.brick_open(102)
                        self.brick_open(103)
                        self.notice(1300)
                        self.mission_done(16)
                        self.stop_timer(0)
                        self.remove_all()
                        self.timer(1, 120)
                        return
                    if a1 != 5208:
                        return
                    if self.get(88) < 9:
                        self.add(88, 1)
                        return
                    if self.get(88) != 9:
                        return
                    self.put(88, 10)
                    return
                self.remove(5229)
                self.remove(5230)
                self.remove(5231)
                self.stop_timer(7)
                self.put(82, 0)
                self.add(3, 1)
                if self.get(3) == 1:
                    self.notice(970)
                    self.stop_timer(3)
                    self.put(84, 50)
                    self.timer(3, 15)
                    return
            else:
                if a1 != 5214:
                    if a1 != 5215:
                        return
                    self.put(6, 100)
                    self.put(31, 50)
                    self.brick_close(101)
                    self.hidden_timer(4, 1)
                    self.notice(950)
                    self.mission_done(15)
                    self.fn_1021e9b0(16)
                    self.brick_open(120)
                    self.brick_open(121)
                    self.brick_open(122)
                    self.brick_close(102)
                    self.brick_close(103)
                    self.spawn_group(15)
                    return
                self.remove(5225)
                self.remove(5226)
                self.remove(5227)
                self.stop_timer(6)
                self.put(81, 0)
                self.add(3, 1)
                if self.get(3) == 1:
                    self.notice(960)
                    self.stop_timer(3)
                    self.put(84, 50)
                    self.timer(3, 15)
                    return
            if self.get(3) != 2:
                return
            self.stop_timer(3)
            self.stop_timer(6)
            self.stop_timer(7)
            self.party_status_off(4024)
            self.party_status_off(6178)
            self.party_status_off(6177)
            self.put(22, 50)
            self.put(4, 100)
            self.mission_done(12)
            self.fn_1021e9b0(13)
            self.hidden_timer(4, 1)
            return
        if a1 in (5218, 5219):
            if self.count(4) < 79:
                self.add_count(4, 1)
                iVar2 = self.count(4)
                if (((iVar2 == 10) or ((iVar2 := self.count(4)), (iVar2 == 20))[-1]) or ((iVar2 := self.count(4)), (iVar2 == 30))[-1]) or (((iVar2 := self.count(4)), ((iVar2 == 40) or ((iVar2 := self.count(4)), (iVar2 == 50))[-1]))[-1] or ((iVar2 := self.count(4)), (iVar2 == 60))[-1]):
                    self.notice(300)
                    return
                if self.count(4) == 70:
                    self.notice(300)
                    return
            elif self.count(4) == 79:
                self.set_count(4, 80)
                self.notice(300)
                self.notice(910)
                self.mission_done(11)
                self.fn_1021e9b0(12)
                return
            return
        elif a1 == 5220:
            if self.get(5) < 29:
                self.add(5, 1)
                if self.get(5) != 20:
                    return
                self.brick_close(120)
                self.brick_close(121)
                self.brick_create(301)
                return
            if self.get(5) != 29:
                return
            self.put(5, 30)
            self.notice(940)
            self.mission_done(14)
            self.fn_1021e9b0(15)
            iVar2 = 30
            self.put(iVar2, 50)
            self.hidden_timer(4, 1)
            return
        elif a1 == 5221:
            self.remove(5229)
            self.remove(5230)
            self.remove(5231)
            self.stop_timer(7)
            self.put(82, 0)
            self.add(3, 1)
            if self.get(3) == 1:
                self.notice(990)
                self.stop_timer(3)
                self.put(84, 50)
                self.timer(3, 15)
                return
        elif a1 == 5222:
            self.remove(5225)
            self.remove(5226)
            self.remove(5227)
            self.stop_timer(6)
            self.put(81, 0)
            self.add(3, 1)
            if self.get(3) == 1:
                self.notice(980)
                self.stop_timer(3)
                self.put(84, 50)
                self.timer(3, 15)
                return
        elif a1 == 5223:
            if 57 < self.get(16):
                return
            if self.get(16) < 57:
                self.add(16, 1)
                return
            if self.get(16) == 57:
                self.put(16, 58)
                self.notice(2500)
                self.mission_done(13)
                self.fn_1021e9b0(14)
                self.hidden_timer(4, 1)
                self.put(60, 50)
                return
            if self.get(5) < 29:
                self.add(5, 1)
                if self.get(5) != 20:
                    return
                self.brick_close(120)
                self.brick_close(121)
                self.brick_create(301)
                return
            if self.get(5) != 29:
                return
            self.put(5, 30)
            self.notice(940)
            self.mission_done(14)
            self.fn_1021e9b0(15)
            iVar2 = 30
            self.put(iVar2, 50)
            self.hidden_timer(4, 1)
            return
        else:
            return
        if self.get(3) != 2:
            return
        self.stop_timer(3)
        self.stop_timer(6)
        self.stop_timer(7)
        self.party_status_off(4024)
        self.party_status_off(6178)
        self.party_status_off(6177)
        self.put(22, 50)
        self.put(4, 100)
        self.mission_done(12)
        self.fn_1021e9b0(13)
        self.hidden_timer(4, 1)

    def on_npc_click(self, a1, *rest):
        if a1 == 4004:
            if self.count(4) == 80:
                self.dialog(18000)
                return
            self.dialog(17000)
            return
        elif a1 == 4005:
            if self.count(4) == 80:
                self.dialog(19000)
                return
            self.dialog(17000)
            return
        elif a1 == 4100:
            if self.get(6) != 100:
                self.dialog(21000)
                return
            if self.get(7) == 100:
                self.dialog(20000)
                return
            self.dialog(12000)
            return
        elif a1 == 4102:
            if self.get(8) != 10:
                if self.count(4) == 80:
                    self.notice(2200)
                    self.dialog(10000)
                    return
                self.dialog(30000)
                return
            self.dialog(15000)
            return
        elif a1 == 4103:
            if self.get(9) != 10:
                if self.count(4) == 80:
                    self.notice(2200)
                    self.dialog(11000)
                    return
                self.dialog(30000)
                return
            self.dialog(15000)
            return
        elif a1 == 4104:
            if self.get(6) != 100:
                self.notice(250)
                return
            if self.get(6) == 100:
                self.dialog(13100)
                return
        elif a1 == 4116:
            self.dialog(18100)
            return
        elif a1 == 4117:
            self.dialog(19100)
            return
        elif a1 == 4148:
            if self.get(7) == 100:
                if self.quest_state(4261) == 1:
                    if self.get(87) == 100:
                        self.dialog(46000)
                        return
                    self.dialog(40000)
                    return
                if self.quest_state(4261) == 2:
                    if self.get(87) == 100:
                        self.dialog(42000)
                        return
                    self.dialog(40010)
        elif a1 == 4153:
            if self.get(0) != 10:
                if self.get(2) == 100:
                    self.notice(400)
                    return
                self.dialog(31000)
                return
            self.dialog(15000)

    def on_npc_answer(self, a1, a2, *rest):
        uVar1 = self.random(100)
        if a2 < 20004:
            if a2 != 20003:
                if 18001 < a2:
                    if a2 < 19102:
                        if a2 == 19101:
                            if a1 != 4117:
                                return
                            self.move(173, 406)
                            return
                        if a2 == 18101:
                            if a1 != 4116:
                                return
                            self.move(173, 90)
                            return
                        if a2 != 19001:
                            return
                        if a1 != 4005:
                            return
                        self.move(114, 408)
                        return
                    if a2 != 20001:
                        return
                    if a1 != 4100:
                        return
                    iVar2 = self.quest_state(4261)
                    if (iVar2 == 1) and ((iVar2 := self.has_item(3940)), (-1 < iVar2))[-1]:
                        self.dialog(44000)
                        return
                    self.expel()
                    return
                if a2 == 18001:
                    if a1 != 4004:
                        return
                    self.move(114, 86)
                    return
                if 12001 < a2:
                    if a2 != 13101:
                        return
                    if a1 != 4104:
                        return
                    if self.get(6) != 100:
                        self.notice(250)
                        return
                    self.move(268, 248)
                    return
                if a2 == 12001:
                    if a1 != 4100:
                        return
                    self.move(180, 248)
                    return
                if a2 == 10001:
                    if a1 != 4102:
                        return
                    if self.get(4) == 100:
                        self.dialog(15000)
                        return
                    if self.get(8) == 10:
                        return
                    if self.get(21) != 100:
                        if self.get(9) == 10:
                            self.notice(2300)
                            self.put(8, 10)
                            self.put(20, 50)
                            self.hidden_timer(4, 1)
                            return
                        self.put(8, 10)
                        self.notice(500)
                        return
                    if self.get(9) != 10:
                        self.notice(2100)
                        self.notice(500)
                        self.put(8, 10)
                        return
                    self.notice(2300)
                    self.notice(2100)
                    self.put(8, 10)
                    self.brick_destroy(106)
                    self.brick_create(206)
                    self.spawn(5221, 148, 409)
                    if uVar1 < 35:
                        self.spawn(5231, 132, 409)
                        if 68 < uVar1:
                            self.spawn(5230, 147, 418)
                            self.put(82, 1)
                            self.brick_destroy(206)
                            self.brick_destroy(107)
                            self.brick_create(207)
                            self.spawn(5222, 148, 87)
                            if uVar1 < 35:
                                self.spawn(5225, 135, 87)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                            elif uVar1 < 69:
                                self.spawn(5226, 148, 78)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(207)
                                self.brick_close(108)
                                self.brick_close(109)
                                self.brick_open(500)
                                self.brick_open(600)
                                return
                            self.spawn(5227, 148, 97)
                            self.put(81, 1)
                            self.brick_open(207)
                            self.brick_close(108)
                            self.brick_close(109)
                            self.brick_open(500)
                            self.brick_open(600)
                            return
                    else:
                        if uVar1 < 69:
                            self.spawn(5229, 148, 398)
                            if 68 < uVar1:
                                self.spawn(5230, 147, 418)
                                self.put(82, 1)
                                self.brick_destroy(206)
                                self.brick_destroy(107)
                                self.brick_create(207)
                                self.spawn(5222, 148, 87)
                                if uVar1 < 35:
                                    self.spawn(5225, 135, 87)
                                    if uVar1 < 69:
                                        self.put(81, 1)
                                        self.brick_open(207)
                                        self.brick_close(108)
                                        self.brick_close(109)
                                        self.brick_open(500)
                                        self.brick_open(600)
                                        return
                                elif uVar1 < 69:
                                    self.spawn(5226, 148, 78)
                                    if uVar1 < 69:
                                        self.put(81, 1)
                                        self.brick_open(207)
                                        self.brick_close(108)
                                        self.brick_close(109)
                                        self.brick_open(500)
                                        self.brick_open(600)
                                        return
                                    self.spawn(5227, 148, 97)
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(207)
                                self.brick_close(108)
                                self.brick_close(109)
                                self.brick_open(500)
                                self.brick_open(600)
                                return
                            self.put(82, 1)
                            self.brick_destroy(206)
                            self.brick_destroy(107)
                            self.brick_create(207)
                            self.spawn(5222, 148, 87)
                            if uVar1 < 35:
                                self.spawn(5225, 135, 87)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                            elif uVar1 < 69:
                                self.spawn(5226, 148, 78)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(207)
                                self.brick_close(108)
                                self.brick_close(109)
                                self.brick_open(500)
                                self.brick_open(600)
                                return
                            self.spawn(5227, 148, 97)
                            self.put(81, 1)
                            self.brick_open(207)
                            self.brick_close(108)
                            self.brick_close(109)
                            self.brick_open(500)
                            self.brick_open(600)
                            return
                        self.spawn(5230, 147, 418)
                    self.put(82, 1)
                    self.brick_destroy(206)
                    self.brick_destroy(107)
                    self.brick_create(207)
                else:
                    if a2 != 11001:
                        return
                    if a1 != 4103:
                        return
                    if self.get(4) == 100:
                        self.dialog(15000)
                        return
                    if self.get(9) == 10:
                        return
                    if self.get(21) != 100:
                        if self.get(8) == 10:
                            self.notice(2300)
                            self.put(9, 10)
                            self.put(20, 50)
                            self.hidden_timer(4, 1)
                            return
                        self.put(9, 10)
                        self.notice(550)
                        return
                    if self.get(8) != 10:
                        self.put(9, 10)
                        self.notice(550)
                        return
                    self.notice(2300)
                    self.notice(2100)
                    self.put(9, 10)
                    self.brick_open(106)
                    self.brick_create(206)
                    self.spawn(5221, 148, 409)
                    if uVar1 < 35:
                        self.spawn(5229, 132, 409)
                        if 68 < uVar1:
                            self.spawn(5231, 147, 418)
                            self.put(82, 1)
                            self.brick_open(206)
                            self.brick_open(107)
                            self.brick_open(207)
                            self.spawn(5222, 148, 87)
                            if uVar1 < 35:
                                self.spawn(5225, 135, 87)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                            elif uVar1 < 69:
                                self.spawn(5226, 148, 78)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(207)
                                self.brick_close(108)
                                self.brick_close(109)
                                self.brick_open(500)
                                self.brick_open(600)
                                return
                            self.spawn(5227, 148, 97)
                            self.put(81, 1)
                            self.brick_open(207)
                            self.brick_close(108)
                            self.brick_close(109)
                            self.brick_open(500)
                            self.brick_open(600)
                            return
                    else:
                        if uVar1 < 69:
                            self.spawn(5230, 148, 398)
                            if 68 < uVar1:
                                self.spawn(5231, 147, 418)
                                self.put(82, 1)
                                self.brick_open(206)
                                self.brick_open(107)
                                self.brick_open(207)
                                self.spawn(5222, 148, 87)
                                if uVar1 < 35:
                                    self.spawn(5225, 135, 87)
                                    if uVar1 < 69:
                                        self.put(81, 1)
                                        self.brick_open(207)
                                        self.brick_close(108)
                                        self.brick_close(109)
                                        self.brick_open(500)
                                        self.brick_open(600)
                                        return
                                elif uVar1 < 69:
                                    self.spawn(5226, 148, 78)
                                    if uVar1 < 69:
                                        self.put(81, 1)
                                        self.brick_open(207)
                                        self.brick_close(108)
                                        self.brick_close(109)
                                        self.brick_open(500)
                                        self.brick_open(600)
                                        return
                                    self.spawn(5227, 148, 97)
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(207)
                                self.brick_close(108)
                                self.brick_close(109)
                                self.brick_open(500)
                                self.brick_open(600)
                                return
                            self.put(82, 1)
                            self.brick_open(206)
                            self.brick_open(107)
                            self.brick_open(207)
                            self.spawn(5222, 148, 87)
                            if uVar1 < 35:
                                self.spawn(5225, 135, 87)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                            elif uVar1 < 69:
                                self.spawn(5226, 148, 78)
                                if uVar1 < 69:
                                    self.put(81, 1)
                                    self.brick_open(207)
                                    self.brick_close(108)
                                    self.brick_close(109)
                                    self.brick_open(500)
                                    self.brick_open(600)
                                    return
                                self.spawn(5227, 148, 97)
                                self.put(81, 1)
                                self.brick_open(207)
                                self.brick_close(108)
                                self.brick_close(109)
                                self.brick_open(500)
                                self.brick_open(600)
                                return
                            self.spawn(5227, 148, 97)
                            self.put(81, 1)
                            self.brick_open(207)
                            self.brick_close(108)
                            self.brick_close(109)
                            self.brick_open(500)
                            self.brick_open(600)
                            return
                        self.spawn(5231, 147, 418)
                    self.put(82, 1)
                    self.brick_open(206)
                    self.brick_open(107)
                    self.brick_open(207)
                self.spawn(5222, 148, 87)
                if uVar1 < 35:
                    self.spawn(5225, 135, 87)
                    if uVar1 < 69:
                        self.put(81, 1)
                        self.brick_open(207)
                        self.brick_close(108)
                        self.brick_close(109)
                        self.brick_open(500)
                        self.brick_open(600)
                        return
                elif uVar1 < 69:
                    self.spawn(5226, 148, 78)
                    if uVar1 < 69:
                        self.put(81, 1)
                        self.brick_open(207)
                        self.brick_close(108)
                        self.brick_close(109)
                        self.brick_open(500)
                        self.brick_open(600)
                        return
                    self.spawn(5227, 148, 97)
                    self.put(81, 1)
                    self.brick_open(207)
                    self.brick_close(108)
                    self.brick_close(109)
                    self.brick_open(500)
                    self.brick_open(600)
                    return
                self.spawn(5227, 148, 97)
                self.put(81, 1)
                self.brick_open(207)
                self.brick_close(108)
                self.brick_close(109)
                self.brick_open(500)
                self.brick_open(600)
                return
            if a1 != 4100:
                return
            if self.quest_state(4261) == 2:
                self.dialog(45000)
                return
            if self.quest_state(4261) != 1:
                self.dialog(43000)
                return
            if 1 < self.get(19):
                iVar2 = 620
                self.notice(iVar2)
                self.move(262, 119)
                return
            if self.get(19) != 1:
                if self.get(19) != 0:
                    return
                if 0 < self.has_item(3940):
                    self.brick_open(3)
                    self.put(70, 10)
                    self.take(3940, 1)
                    self.timer(5, 600)
                    self.add(19, 1)
                    self.notice(220)
                    self.stop_timer(0)
                    self.stop_timer(1)
                    self.move(262, 119)
                    return
                self.notice(210)
                return
        else:
            if a2 < 41002:
                if a2 == 41001:
                    if a1 != 4148:
                        return
                    if self.get(85) == 10:
                        return
                    self.spawn_group(14)
                    self.put(87, 100)
                    self.notice(230)
                    self.brick_open(1)
                    return
                if 40001 < a2:
                    return
                if a2 == 40001:
                    if a1 != 4148:
                        return
                    self.dialog(41000)
                    return
                if a2 == 20011:
                    return
                if a2 != 31001:
                    return
                if a1 != 4153:
                    return
                if self.get(2) == 100:
                    return
                self.timer(0, 2100)
                self.add(0, 10)
                self.stop_timer(2)
                self.put(2, 100)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105, 106, 107, 108, 109, 122, 300, 500, 600):
                    self.brick_create(x)
                self.spawn_group(1)
                self.spawn_group(21)
                return
            if 44001 < a2:
                if a2 != 44002:
                    return
                if a1 != 4100:
                    return
                self.put(100, 100)
                self.expel()
                return
            if a2 != 44001:
                if a2 == 42001:
                    if a1 != 4148:
                        return
                    if self.get(88) != 10:
                        return
                    self.move(385, 248)
                    return
                if a2 != 43001:
                    return
                if a1 != 4100:
                    return
                self.dialog(20000)
                return
            if a1 != 4100:
                return
            if self.get(19) == 0:
                if 0 < self.has_item(3940):
                    self.brick_open(3)
                    self.put(70, 10)
                    self.take(3940, 1)
                    self.timer(5, 600)
                    self.add(19, 1)
                    self.notice(220)
                    self.stop_timer(0)
                    self.stop_timer(1)
                    self.move(262, 119)
                    return
                self.notice(210)
                return
            if self.get(19) != 1:
                if self.get(19) < 2:
                    return
                iVar2 = 620
                self.notice(iVar2)
                self.move(262, 119)
                return
        self.take(3940, 1)
        self.extend_timer(5, 600)
        self.add(19, 1)
        iVar2 = 220
        self.notice(iVar2)
        self.move(262, 119)

    def fn_1021e9b0(self, a1, *rest):
        if self.count(3) < a1:
            self.mission_start(a1)


class Main(Script):
    KIDS = (Stage1,)
    def can_enter(self, *rest):
        if self.get(100) == 100:
            return 0
        if self.admitted() == 0:
            uVar2 = self.fn_10164af0(90000)
            if self.money() < uVar2:
                self.notice_to(93)
                return 0
            iVar1 = self.fn_10164af0(90000)
            self.take_money(iVar1)
            self.admit()
        if self.get(6) != 100:
            self.enter(94, 372, 247)
            return 1
        self.enter(94, 180, 248)
        return 1

    def on_create(self, *rest):
        self.timer(2, 60)
        if self.count(3) < 10:
            self.mission_start(10)
        self.set_count(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 60)
            self.remove_all()
            self.notice(3000)
        else:
            if a1 == 1:
                self.close()
                return
            if (self.count(0) == 1) and (self.kid(0) != 0):
                self.kid(0).on_timer(a1)

    def on_kill_monster(self, *a):
        if (self.count(0) == 1) and (self.kid(0) != 0):
            self.kid(0).on_kill_monster(*a)

    def on_destroy_brick(self, *a):
        if (self.count(0) == 1) and (self.kid(0) != 0):
            self.kid(0).on_destroy_brick(*a)

    def on_npc_click(self, *a):
        if (self.count(0) == 1) and (self.kid(0) != 0):
            self.kid(0).on_npc_click(*a)

    def on_npc_answer(self, *a):
        if (self.count(0) == 1) and (self.kid(0) != 0):
            self.kid(0).on_npc_answer(*a)

    def fn_10164af0(self, a1, *rest):
        if self.premium_b() == 1:
            if self.premium_a() == 1:
                return a1 - (a1 // 5)
        if self.premium_b() != 1:
            if self.premium_a() != 1:
                return a1
        return a1 - (a1 // 10)
