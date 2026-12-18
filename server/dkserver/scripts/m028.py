"""A Maze of The Conscript_Morte.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 10345e10)."""
from .base import Script


class Stage1(Script):
    def on_npc_click(self, a1, *rest):
        if a1 == 2601:
            if self.has_quest(2191) != 1:
                if self.has_quest(2196) != 1:
                    if self.quest_done(2190) != 1:
                        if self.quest_done(2195) != 1:
                            self.dialog(12000)
                            return
                    self.dialog(11000)
                    return
            self.dialog(10000)

    def on_npc_answer(self, a1, a2, *rest):
        if 10501 < a2:
            if a2 < 11102:
                if a2 == 11101:
                    self.close()
                    return
                if a2 == 11001:
                    self.move(494, 288)
                    self.set_count(0, 2)
                    self.mission_done(10)
                    self.mission_start(11)
                    self.notice(5100)
                    self.add_count(1, 1)
                    self.stop_timer(1)
                    self.timer(0, 1800)
                    return
                if a2 == 11002:
                    self.dialog(11100)
                    return
            elif a2 == 12001:
                self.dialog(12100)
            elif a2 == 12101:
                self.close()
                return
            return
        if a2 != 10501:
            if a2 < 10202:
                if a2 == 10201:
                    self.move(317, 288)
                    self.set_count(0, 3)
                    self.mission_done(10)
                    self.mission_start(16)
                    self.notice(5100)
                    self.set_count(1, 11)
                    self.stop_timer(1)
                    self.timer(0, 1380)
                    return
                if a2 == 10001:
                    if self.has_item(6129) == 0:
                        self.dialog(10100)
                        return
                    if self.has_item(6130) != 0:
                        if self.has_item(6131) != 0:
                            self.dialog(10400)
                            return
                        self.dialog(10300)
                        return
                    self.dialog(10200)
                    return
                if a2 == 10002:
                    self.dialog(10500)
                    return
                if a2 != 10101:
                    return
                self.move(494, 288)
                self.set_count(0, 2)
                self.mission_done(10)
                self.mission_start(11)
                self.notice(5100)
                self.set_count(1, 1)
                self.stop_timer(1)
                self.timer(0, 1800)
                return
            if a2 == 10301:
                self.move(166, 285)
                self.set_count(0, 4)
                self.mission_done(10)
                self.mission_start(21)
                self.notice(5100)
                self.set_count(1, 21)
                self.stop_timer(1)
                self.timer(0, 840)
                return
            if a2 != 10401:
                return
        self.close()


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 != 0:
            if a1 == 2:
                self.close()
                return
            if a1 != 5:
                return
        self.timer(2, 10)
        self.notice(9000)

    def on_kill_monster(self, a1, *rest):
        if a1 == 2059:
            self.add_count(1, 1)
        elif a1 == 2064:
            if self.count(2) < 9:
                self.add_count(2, 1)
                return
            if self.count(2) == 9:
                self.notice(6000)
                self.spawn(2059, 351, 286)
                self.add_count(1, 1)
                self.set_count(2, 0)
                self.stop_timer(5)
                self.mission_done(14)
                self.mission_start(15)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 36400:
            self.notice(5200)
            self.add_count(1, 1)
            self.mission_done(11)
            self.mission_start(12)

    def on_npc_click(self, a1, *rest):
        if a1 == 2602:
            if self.count(1) < 5:
                self.dialog(15000)
                return
            if self.count(1) == 5:
                self.dialog(16100)
                return
            if self.count(1) == 6:
                if self.has_quest(2191) != 1:
                    if self.has_quest(2196) != 1:
                        self.dialog(18000)
                        return
                if self.has_room(6129) == 0:
                    self.dialog(17000)
                    return
                self.dialog(16000)
                self.give(6129, 1)
                self.add_count(1, 2)
                self.mission_done(15)
                self.exp(800)
                return
            if 7 < self.count(1):
                if self.has_item(6130) == 0:
                    self.dialog(18000)
                    return
                if self.has_item(6131) == 0:
                    self.dialog(19000)
                    return
                self.dialog(20000)
        else:
            if a1 == 2605:
                self.dialog(14000)
                return
            if a1 == 2613:
                self.dialog(13000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 15002:
            if a2 != 15001:
                if a2 < 13302:
                    if a2 == 13001:
                        if self.count(1) < 2:
                            self.dialog(13300)
                            return
                        if self.count(1) == 2:
                            self.brick_destroy(36402)
                            self.add_count(1, 1)
                            self.mission_done(12)
                            self.mission_start(13)
                            self.notice(5300)
                            self.dialog(13100)
                            return
                        if 2 < self.count(1):
                            self.dialog(13400)
                            return
                    elif a2 == 13002:
                        self.dialog(13200)
                        return
                elif (a2 != 13401) and (a2 == 14001):
                    self.move(372, 288)
                    self.timer(5, 90)
                    self.notice(5400)
                    self.add_count(1, 1)
                    self.mission_done(13)
                    self.mission_start(14)
                    return
        elif a2 < 17002:
            if a2 == 16001:
                if self.has_item(6130) == 0:
                    self.dialog(18000)
                    return
                if self.has_item(6131) == 0:
                    self.dialog(19000)
                    return
                self.dialog(20000)
                return
            elif a2 == 16101:
                self.dialog(16200)
                return
            elif a2 == 16102:
                iVar1 = self.has_quest(2191)
                if (iVar1 != 1) and ((iVar1 := self.has_quest(2196)), (iVar1 != 1))[-1]:
                    self.dialog(18000)
                    return
                if self.has_room(6129) == 0:
                    self.dialog(17000)
                    return
                self.dialog(16000)
                self.give(6129, 1)
                self.add_count(1, 2)
                self.exp(800)
                return
        elif a2 == 18001:
            self.move(317, 288)
            self.set_count(0, 3)
            self.mission_done(15)
            self.mission_start(16)
            self.notice(5100)
            self.set_count(1, 11)
        else:
            if a2 == 19001:
                self.move(166, 284)
                self.set_count(0, 4)
                self.mission_done(15)
                self.mission_start(21)
                self.notice(5100)
                self.set_count(1, 21)
                return
            if a2 == 20001:
                self.close()


class Stage3(Script):
    def on_timer(self, a1, *rest):
        if a1 == 4:
            if 0 < self.count(2):
                self.timer(4, 20)
                self.set_count(2, 0)
                self.spawn(2065, 199, 275)
                return
            self.timer(4, 20)

    def on_kill_monster(self, a1, *rest):
        if a1 < 2066:
            if a1 == 2065:
                self.add_count(2, 1)
                return
            if a1 == 2037:
                self.notice(8000)
                self.add_count(1, 1)
                self.stop_timer(4)
                self.mission_done(19)
                self.mission_start(20)
                return
            if a1 == 2045:
                self.add_count(1, 1)
                return
        elif (2436 < a1) and (a1 < 2443):
            self.add_count(1, 1)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 36401:
            for a in ((2045, 300, 211), (2065, 303, 209), (2065, 303, 213), (2065, 309, 208), (2065, 312, 213), (2065, 307, 213)):
                self.spawn(*a)
            self.notice(5200)
            self.add_count(1, 1)
            self.mission_done(16)
            self.mission_start(17)

    def on_npc_click(self, a1, *rest):
        if a1 != 2603:
            if a1 == 2607:
                self.dialog(22000)
                return
            if a1 != 2614:
                return
            self.dialog(21000)
            return
        if self.count(1) < 16:
            self.dialog(23000)
            return
        if self.count(1) == 16:
            iVar1 = self.has_quest(2191)
            if (iVar1 == 1) or ((iVar1 := self.has_quest(2196)), (iVar1 == 1))[-1]:
                if self.has_room(6130) == 0:
                    self.dialog(24200)
                    return
                self.dialog(25000)
                self.give(6130, 1)
                iVar1 = 1
            else:
                self.dialog(26000)
                iVar1 = 2
            self.add_count(1, iVar1)
            self.exp(1000)
            return
        if self.count(1) == 17:
            if self.has_room(60055) != 0:
                self.dialog(24000)
                self.give(60055, 30)
                self.add_count(1, 1)
                return
            self.dialog(24100)
            return
        if self.count(1) < 18:
            return
        if self.has_item(6131) != 0:
            self.dialog(25200)
            return
        self.dialog(25100)

    def on_npc_answer(self, a1, a2, *rest):
        uVar1 = a2
        uVar3 = uVar1
        if uVar1 < 24002:
            if uVar1 == 24001:
                if self.has_item(6131) == 0:
                    return self.dialog(25100)
                return self.dialog(25200)
            if 21401 < uVar1:
                if uVar1 != 22001:
                    return uVar1 - 22002
                self.move(210, 284)
                self.notice(7000)
                self.add_count(1, 1)
                self.set_count(2, 0)
                self.timer(4, 15)
                self.spawn(2037, 195, 270)
                self.spawn(2065, 199, 275)
                self.mission_done(18)
                uVar3 = self.mission_start(19)
                return uVar3
            if (((uVar1 != 21401) and (uVar1 < 21202)) and (uVar1 != 21201)) and ((uVar3 := uVar1 - 21001), ((uVar1 - 21001) == 0))[-1]:
                if self.count(1) < 13:
                    return self.dialog(21300)
                if self.count(1) == 13:
                    self.brick_destroy(36403)
                    self.add_count(1, 1)
                    self.mission_done(17)
                    self.mission_start(18)
                    self.notice(5300)
                    return self.dialog(21100)
                if 13 < self.count(1):
                    return self.dialog(21400)
        elif uVar1 < 25202:
            if uVar1 == 25201:
                return self.close()
            if uVar1 < 25002:
                if uVar1 == 25001:
                    if self.has_room(60055) == 0:
                        return self.dialog(24100)
                    self.dialog(24000)
                    self.add_count(1, 1)
                    return self.give(62605, 50)
                uVar3 = 0
                if (uVar1 != 24101) and ((uVar3 := uVar1 - 24102), ((uVar1 - 24102) == 0))[-1]:
                    if self.has_item(6131) == 0:
                        return self.dialog(25100)
                    return self.dialog(25200)
            elif uVar1 == 25101:
                self.move(166, 285)
                self.set_count(0, 4)
                self.mission_done(20)
                self.mission_start(21)
                self.notice(5100)
                self.set_count(1, 21)
                return self.set_count(2, 0)
        elif uVar1 == 26001:
            uVar3 = self.dialog(25100)
        else:
            if uVar1 == 26002:
                return self.dialog(27000)
            uVar3 = uVar1 - 27001
            if uVar3 == 0:
                uVar3 = self.close()
                return uVar3
        return uVar3


class Stage4(Script):
    def on_timer(self, a1, *rest):
        if a1 == 4:
            if self.count(2) == 1:
                self.add_count(2, 1)
                self.timer(4, 15)
                self.spawn(2066, 32, 212)
                return
            if self.count(2) == 2:
                self.add_count(2, 1)
                self.timer(4, 10)
                self.spawn(2066, 21, 208)
                return
            if self.count(2) == 3:
                self.add_count(2, 1)
                self.timer(4, 15)
                self.spawn(2066, 25, 207)
                return
            if self.count(2) == 4:
                self.add_count(2, 1)
                self.timer(4, 10)
                self.spawn(2066, 26, 216)
                return
            if self.count(2) == 5:
                self.add_count(2, 1)
                self.timer(4, 15)
                self.spawn(2066, 29, 197)
                return
            if self.count(2) == 6:
                self.add_count(2, 1)
                self.stop_timer(4)
                self.spawn(2066, 23, 219)

    def on_kill_monster(self, a1, *rest):
        if a1 == 2036:
            self.spawn(2063, 27, 203)
            self.spawn(2062, 30, 200)
            self.spawn(2062, 25, 200)
            self.notice(8000)
            self.stop_timer(4)
            self.stop_timer(0)
            self.timer(2, 300)
            self.add_count(1, 1)
            self.mission_done(24)
            self.mission_start(25)
            return
        elif a1 in (2046, 2065):
            if self.count(2) < 5:
                self.add_count(2, 1)
                return
            if self.count(2) == 5:
                self.notice(6000)
                self.add_count(1, 1)
                self.set_count(2, 0)
                self.brick_destroy(36404)
                self.mission_done(22)
                self.mission_start(23)
                return
        elif a1 == 2063:
            self.add_count(1, 1)
            for a in ((3803, 1), (3803, 1), (3803, 1), (3804, 1), (3804, 1)):
                self.drop(*a)
        elif a1 == 2062:
            for a in ((3803, 1), (3803, 1), (3803, 1), (3804, 1), (3804, 1)):
                self.drop(*a)

    def on_npc_click(self, a1, *rest):
        if a1 == 2604:
            if self.count(1) < 27:
                self.dialog(33000)
                return
            if self.count(1) == 27:
                self.dialog(34000)
                return
            if self.count(1) == 28:
                iVar1 = self.has_quest(2191)
                if (iVar1 == 1) or ((iVar1 := self.has_quest(2196)), (iVar1 == 1))[-1]:
                    if self.has_room(6131) == 0:
                        self.dialog(35200)
                        return
                    self.dialog(35000)
                    self.give(6131, 1)
                else:
                    self.dialog(35100)
                self.add_count(1, 2)
                self.mission_done(25)
                self.exp(1500)
                return
            if 28 < self.count(1):
                self.dialog(35100)
        elif a1 == 2609:
            self.dialog(28000)
            return
        elif a1 == 2610:
            if self.count(1) < 24:
                self.dialog(31000)
                return
            self.dialog(30000)
            return
        elif a1 == 2611:
            self.dialog(32000)
            return
        elif a1 == 2615:
            if self.count(1) < 22:
                self.dialog(29300)
                return
            if self.count(1) == 22:
                self.dialog(29000)
                return
            if 22 < self.count(1):
                self.dialog(29400)

    def on_npc_answer(self, a1, a2, *rest):
        uVar1 = a2
        if uVar1 < 30002:
            if uVar1 == 30001:
                iVar2 = self.count(1)
                a1 = 223
                a0 = 87
                if iVar2 == 24:
                    self.move(87, 223)
                    iVar2 = 5300
                    self.notice(iVar2)
                    return self.add_count(1, 1)
            else:
                if 29101 < uVar1:
                    if uVar1 == 29201:
                        return 0
                    return uVar1 - 29301
                if uVar1 == 29101:
                    return 29101
                if uVar1 != 28001:
                    if uVar1 == 28002:
                        return 0
                    if (uVar1 - 29001) != 0:
                        return uVar1 - 29001
                    for a in ((2046, 132, 190), (2065, 140, 190), (2065, 143, 188), (2065, 134, 188), (2065, 139, 190), (2065, 140, 192)):
                        self.spawn(*a)
                    self.dialog(29100)
                    self.notice(5400)
                    self.add_count(1, 1)
                    self.mission_done(21)
                    return self.mission_start(22)
                iVar2 = self.count(1)
                a1 = 192
                a0 = 87
                if iVar2 == 21:
                    self.move(87, 192)
                    iVar2 = 5200
                    self.notice(iVar2)
                    return self.add_count(1, 1)
        else:
            if 34001 < uVar1:
                if uVar1 == 34002:
                    iVar2 = self.has_quest(2191)
                    if (iVar2 == 1) or ((iVar2 := self.has_quest(2196)), (iVar2 == 1))[-1]:
                        if self.has_room(6131) == 0:
                            return self.dialog(35200)
                        self.dialog(35000)
                        self.give(6131, 1)
                    else:
                        self.dialog(35100)
                    self.add_count(1, 2)
                    self.mission_done(25)
                    return self.exp(1500)
                if uVar1 == 35001:
                    return self.dialog(35100)
                if (uVar1 - 35101) != 0:
                    return uVar1 - 35101
                return self.close()
            if uVar1 == 34001:
                return self.dialog(34100)
            if uVar1 == 31001:
                return 0
            if (uVar1 - 32001) != 0:
                return uVar1 - 32001
            if self.count(1) == 25:
                self.remove(2048)
                self.remove(2051)
                self.move(16, 237)
                self.notice(7000)
                self.add_count(1, 1)
                self.set_count(2, 1)
                self.timer(4, 20)
                self.spawn(2036, 30, 197)
                self.spawn(2066, 32, 212)
                self.spawn(2066, 21, 208)
                self.mission_done(23)
                return self.mission_start(24)
            a1 = 237
            a0 = 16
        return self.move(a0, a1)


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4,)
    def can_enter(self, *rest):
        if self.count(5) == 1:
            return 0
        self.enter(28, 485, 312)
        return 1

    def on_create(self, *rest):
        self.timer(1, 300)
        self.set_count(5, 1)
        self.mission_start(10)
        self.notice(2000)
        self.notice(5000)

    def on_timer(self, a1, *rest):
        if a1 < 2:
            self.timer(2, 10)
            self.notice(9000)
            return
        if a1 != 2:
            iVar2 = self.count(0)
            if iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                piVar3 = self.kid(0)
            if piVar3 != 0:
                piVar3.on_timer(a1)
            return
        self.close()

    def on_kill_monster(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_kill_monster(*a)

    def on_destroy_brick(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_destroy_brick(*a)

    def on_npc_click(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_npc_click(*a)

    def on_npc_answer(self, *a):
        iVar2 = self.count(0)
        if iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            piVar3 = self.kid(0)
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
            if iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                piVar3 = self.kid(0)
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
            if iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                piVar3 = self.kid(0)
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
            if iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                piVar3 = self.kid(0)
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
            if iVar2 == 2:
                piVar3 = self.kid(1)
            elif iVar2 == 3:
                piVar3 = self.kid(2)
            elif iVar2 == 4:
                piVar3 = self.kid(3)
            else:
                piVar3 = self.kid(0)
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
        if iVar2 == 2:
            piVar3 = self.kid(1)
        elif iVar2 == 3:
            piVar3 = self.kid(2)
        elif iVar2 == 4:
            piVar3 = self.kid(3)
        else:
            piVar3 = self.kid(0)
        if piVar3 != 0:
            piVar3.on_level_up(a1)
