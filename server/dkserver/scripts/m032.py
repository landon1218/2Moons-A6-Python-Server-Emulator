"""Treasure of Crespo_B.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 10344230)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 3:
            if self.count(4) == 0:
                self.add_count(4, 1)
                self.timer(0, 2700)
                self.brick_destroy(201)
                self.notice(5900)
                self.fn_1015fce0(10)
                self.set_count(0, 2)
                self.notice(2000)

    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
        elif a1 == 2402:
            if self.count(4) != 0:
                self.dialog(11004)
                return
            self.dialog(11000)
            self.notice(9000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 11001:
            if a1 == 2402:
                if self.count(4) != 0:
                    self.dialog(11004)
                    return
                self.brick_destroy(201)
                self.notice(5900)
                self.fn_1015fce0(10)
                self.set_count(0, 2)
                self.add_count(4, 1)
                self.stop_timer(3)
                self.timer(0, 2700)
                self.notice(2000)
        elif (a2 == 11002) and (a1 == 2402):
            self.dialog(11003)

    def fn_1015fce0(self, a1, *rest):
        a0 = a1
        if self.count(3) < a0:
            self.mission_start(a1)
            self.set_count(1, a0)
            self.set_count(2, 0)
            self.set_count(3, a0)
            self.set_count(7, 1)


class Stage2(Script):
    def on_kill_monster(self, a1, *rest):
        if (2699 < a1) and (a1 < 2703):
            self.add_count(2, 1)
            if 57 < self.count(2):
                self.notice(900)
                self.remove(2702)
                self.remove(2700)
                self.remove(2701)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 202:
            self.notice(5800)
            return
        if a1 != 205:
            if a1 == 207:
                self.notice(6400)
                return
            return
        self.notice(6200)

    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
            return
        elif a1 == 2402:
            self.dialog(11004)
            return
        elif a1 == 2403:
            if self.count(4) != 1:
                self.dialog(13000)
                return
            self.dialog(12000)
            self.notice(9001)
            return
        elif a1 == 2404:
            if self.count(4) != 2:
                self.dialog(15000)
                return
            self.dialog(14000)
            self.notice(9002)
            return
        elif a1 == 2405:
            if self.count(4) != 3:
                self.dialog(17000)
                return
            self.dialog(16000)
            self.notice(9003)
        elif a1 == 2406:
            self.dialog(21000)
            return
        elif a1 == 2407:
            self.dialog(23001)
            return
        elif a1 == 2411:
            self.notice(800)
            if self.count(4) != 4:
                self.dialog(19000)
                return
            if self.count(2) < 58:
                self.dialog(18000)
                return
            if 57 < self.count(2):
                self.dialog(18001)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 16002:
            if a2 == 16001:
                if a1 == 2405:
                    if self.count(4) != 3:
                        self.dialog(17000)
                        return
                    self.brick_destroy(206)
                    self.notice(6300)
                    self.add_count(4, 1)
                    self.spawn_group(3)
                    return
            elif a2 < 14002:
                if a2 == 14001:
                    if a1 == 2404:
                        if self.count(4) != 2:
                            self.dialog(15000)
                            return
                        self.brick_destroy(204)
                        self.notice(6100)
                        self.add_count(4, 1)
                        self.spawn_group(2)
                        return
                elif a2 == 12001:
                    if a1 == 2403:
                        if self.count(4) != 1:
                            self.dialog(13000)
                            return
                        self.brick_destroy(203)
                        self.notice(6000)
                        self.add_count(4, 1)
                        self.spawn_group(1)
                        return
                elif (a2 == 12002) and (a1 == 2403):
                    self.dialog(12003)
                    return
            elif (a2 == 14002) and (a1 == 2404):
                self.dialog(14003)
                return
        elif a2 == 16002:
            if a1 == 2405:
                self.dialog(16003)
        elif a2 == 18002:
            if a1 == 2411:
                self.notice(9007)
                return
        elif (a2 == 18003) and (a1 == 2411):
            if self.count(4) != 4:
                self.dialog(19000)
                return
            self.brick_destroy(208)
            self.notice(6500)
            self.add_count(4, 1)
            self.set_count(2, 0)
            self.mission_done(10)
            self.fn_1015fce0(11)
            self.set_count(0, 3)

    def fn_1015fce0(self, a1, *rest):
        a0 = a1
        if self.count(3) < a0:
            self.mission_start(a1)
            self.set_count(1, a0)
            self.set_count(2, 0)
            self.set_count(3, a0)
            self.set_count(7, 1)


class Stage3(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 < 2512:
            if a1 == 2511:
                self.notice(304)
                self.spawn_group(6)
                return
            if a1 == 2344:
                self.notice(302)
                self.spawn_group(4)
                self.spawn_group(13)
                return
            if a1 == 2510:
                self.notice(303)
                self.spawn_group(5)
                return
        elif a1 == 2703:
            self.add_count(2, 1)
            if self.count(2) < 73:
                self.notice(300)
                return
            self.set_count(2, 0)
            self.notice(301)
            self.remove(2703)
            self.brick_destroy(209)
            self.notice(6600)
            self.mission_done(11)
            self.fn_1015fce0(12)
            self.set_count(0, 4)

    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
            return
        elif a1 == 2402:
            self.dialog(11004)
            return
        elif a1 == 2403:
            self.dialog(13000)
            return
        elif a1 == 2404:
            self.dialog(15000)
            return
        elif a1 == 2405:
            self.dialog(17000)
            return
        elif a1 == 2406:
            self.dialog(21000)
            return
        elif a1 == 2407:
            self.dialog(23001)
            return
        elif a1 == 2411:
            self.dialog(19000)

    def fn_1015fce0(self, a1, *rest):
        a0 = a1
        if self.count(3) < a0:
            self.mission_start(a1)
            self.set_count(1, a0)
            self.set_count(2, 0)
            self.set_count(3, a0)
            self.set_count(7, 1)


class Stage4(Script):
    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
            return
        elif a1 == 2402:
            self.dialog(11004)
            return
        elif a1 == 2403:
            self.dialog(13000)
            return
        elif a1 == 2404:
            self.dialog(15000)
            return
        elif a1 == 2405:
            self.dialog(17000)
            return
        elif a1 == 2406:
            pass
        elif a1 == 2407:
            self.dialog(23001)
            return
        elif a1 == 2411:
            self.dialog(19000)
            return
        else:
            return
        if self.count(4) == 5:
            self.dialog(20000)
            self.notice(9004)
            return
        self.dialog(21000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 20001:
            if a1 == 2406:
                self.brick_destroy(210)
                self.notice(6700)
                self.add_count(4, 1)
                self.mission_done(12)
                self.fn_1015fce0(13)
                self.set_count(0, 5)
                self.spawn_group(7)
        elif (a2 == 20002) and (a1 == 2406):
            self.dialog(20003)

    def fn_1015fce0(self, a1, *rest):
        a0 = a1
        if self.count(3) < a0:
            self.mission_start(a1)
            self.set_count(1, a0)
            self.set_count(2, 0)
            self.set_count(3, a0)
            self.set_count(7, 1)


class Stage5(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 < 2705:
            if a1 != 2704:
                if a1 == 2345:
                    self.notice(305)
                    self.spawn_group(8)
                    return
                if a1 != 2346:
                    if a1 != 2347:
                        return
                    self.notice(307)
                    self.spawn_group(10)
                    return
                self.notice(306)
                self.spawn_group(9)
                return
        elif (a1 != 2705) and (a1 != 2707):
            return
        self.fn_10161570()

    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
            return
        elif a1 == 2402:
            self.dialog(11004)
            return
        elif a1 == 2403:
            self.dialog(13000)
            return
        elif a1 == 2404:
            self.dialog(15000)
            return
        elif a1 == 2405:
            self.dialog(17000)
            return
        elif a1 == 2406:
            self.dialog(21000)
            return
        elif a1 == 2407:
            self.dialog(23001)
            return
        elif a1 == 2411:
            self.dialog(19000)

    def fn_10161570(self, *rest):
        self.add_count(2, 1)
        if self.count(2) < 22:
            self.notice(400)
            return
        self.set_count(2, 0)
        self.notice(410)
        self.brick_destroy(211)
        self.notice(6800)
        self.mission_done(13)
        if self.count(3) < 14:
            self.mission_start(14)
            for a in ((1, 14), (2, 0), (3, 14), (7, 1)):
                self.set_count(*a)
        self.set_count(0, 6)


class Stage6(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2708:
            self.add_count(2, 1)
            if self.count(2) < 3:
                self.notice(500)
                return
            self.notice(501)
            self.notice(6900)

    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
            return
        elif a1 == 2402:
            self.dialog(11004)
            return
        elif a1 == 2403:
            self.dialog(13000)
            return
        elif a1 == 2404:
            self.dialog(15000)
            return
        elif a1 == 2405:
            self.dialog(17000)
        elif a1 == 2406:
            self.dialog(21000)
            return
        elif a1 == 2407:
            if 6 < self.count(4):
                self.dialog(23001)
                return
            if self.count(2) < 3:
                if self.get(50) == 100:
                    self.dialog(22000)
                    return
                self.notice(9005)
                self.put(50, 100)
                return
            if self.count(2) == 3:
                self.dialog(23000)
                self.notice(9009)
                self.mission_done(14)
                self.add_count(4, 1)
                self.fn_1015fce0(16)
                self.set_count(0, 8)
                self.brick_destroy(212)
                return
        elif a1 == 2411:
            self.dialog(19000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 22001:
            if a1 == 2407:
                if self.count(6) == 0:
                    self.add_count(6, 1)
                    self.spawn_group(11)
                self.move_party(187, 153)
        elif (a2 == 22002) and (a1 == 2407):
            self.dialog(22003)

    def fn_1015fce0(self, a1, *rest):
        a0 = a1
        if self.count(3) < a0:
            self.mission_start(a1)
            self.set_count(1, a0)
            self.set_count(2, 0)
            self.set_count(3, a0)
            self.set_count(7, 1)


class Stage7(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2709:
            self.notice(600)
            self.spawn(2516, 224, 94)
            self.add_count(5, 1)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 214:
            self.notice(7100)

    def on_npc_click(self, a1, *rest):
        if a1 == 2408:
            if self.count(4) < 7:
                self.dialog(25005)
                self.notice(9008)
                return
            if 7 < self.count(4):
                self.dialog(25004)
                return
            if self.count(4) == 7:
                self.dialog(25000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 25001:
            if a1 == 2408:
                if self.count(4) == 7:
                    self.brick_destroy(213)
                    self.spawn_group(12)
                    self.notice(7000)
                    self.add_count(4, 1)
        elif (a2 == 25002) and (a1 == 2408):
            self.dialog(25003)


class Stage8(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 2711:
            self.brick_destroy(216)
            self.notice(7300)
            self.mission_done(16)
            self.set_count(0, 9)
            self.notice(3000)
            self.spawn(2713, 223, 80)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 215:
            self.spawn(2711, 256, 81)
            self.notice(7200)

    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
            return
        elif a1 == 2402:
            self.dialog(11004)
            return
        elif a1 == 2403:
            self.dialog(13000)
            return
        elif a1 == 2404:
            self.dialog(15000)
            return
        elif a1 == 2405:
            self.dialog(17000)
            return
        elif a1 == 2406:
            self.dialog(21000)
            return
        elif a1 == 2407:
            self.dialog(23001)
            return
        elif a1 == 2411:
            self.dialog(19000)


class Stage9(Script):
    def on_npc_click(self, a1, *rest):
        if a1 == 2401:
            self.dialog(10000)
            return
        elif a1 == 2402:
            self.dialog(11004)
            return
        elif a1 == 2403:
            self.dialog(13000)
            return
        elif a1 == 2404:
            self.dialog(15000)
            return
        elif a1 == 2405:
            self.dialog(17000)
            return
        elif a1 == 2406:
            self.dialog(21000)
            return
        elif a1 == 2407:
            self.dialog(23001)
            return
        elif a1 == 2409:
            pass
        elif a1 == 2410:
            self.dialog(31000)
            return
        elif a1 == 2411:
            self.dialog(19000)
            return
        else:
            return
        if self.count(5) < 1:
            self.dialog(30000)
            return
        if self.count(4) == 8:
            self.dialog(29000)
            self.notice(9006)
            return
        self.dialog(32000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 31002:
            if a2 == 31001:
                if a1 == 2410:
                    self.expel()
                    return
            elif a2 == 29001:
                if a1 == 2409:
                    self.brick_destroy(217)
                    self.notice(7400)
                    self.add_count(4, 1)
                    return
            elif (a2 == 29002) and (a1 == 2409):
                self.dialog(29003)
                return
        elif (a2 == 31002) and (a1 == 2410):
            if self.count(0) == 9:
                if self.has_room(6103) == 1:
                    self.give(6103, 2)
                    self.expel()
                    return
                if self.has_room(6103) == 0:
                    self.dialog(40000)
                    return
            elif self.count(0) != 9:
                self.dialog(40001)


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4, Stage5, Stage6, Stage7, Stage8, Stage9,)
    def can_enter(self, *rest):
        if self.count(0) != 9:
            if 0 < self.count(0):
                self.enter(32, 361, 184)
                return 1
            if self.count(0) == 0:
                if 299999 < self.money():
                    self.enter(32, 361, 184)
                    return 1
                self.notice_to(93)
        return 0

    def on_create(self, *rest):
        self.take_money(300000)
        self.timer(3, 300)
        self.set_count(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 10)
            self.notice(4000)
            self.notice(5000)
            self.expel_all()
        else:
            if a1 == 1:
                self.close()
                return
            piVar2 = self.kid(6)
            if piVar2 != 0:
                piVar2.on_timer(a1)
            iVar1 = self.count(0)
            piVar2 = self.fn_1015fd40(iVar1)
            if piVar2 != 0:
                piVar2.on_timer(a1)

    def on_kill_monster(self, a1, *rest):
        piVar2 = self.kid(6)
        if piVar2 != 0:
            piVar2.on_kill_monster(a1)
        iVar1 = self.count(0)
        piVar2 = self.fn_1015fd40(iVar1)
        if piVar2 != 0:
            piVar2.on_kill_monster(a1)

    def on_destroy_brick(self, a1, *rest):
        piVar2 = self.kid(6)
        if piVar2 != 0:
            piVar2.on_destroy_brick(a1)
        iVar1 = self.count(0)
        piVar2 = self.fn_1015fd40(iVar1)
        if piVar2 != 0:
            piVar2.on_destroy_brick(a1)

    def on_npc_click(self, a1, *rest):
        piVar2 = self.kid(6)
        if piVar2 != 0:
            piVar2.on_npc_click(a1)
        iVar1 = self.count(0)
        piVar2 = self.fn_1015fd40(iVar1)
        if piVar2 != 0:
            piVar2.on_npc_click(a1)

    def on_npc_answer(self, a1, a2, *rest):
        piVar2 = self.kid(6)
        if piVar2 != 0:
            piVar2.on_npc_answer(a1, a2)
        iVar1 = self.count(0)
        piVar2 = self.fn_1015fd40(iVar1)
        if piVar2 != 0:
            piVar2.on_npc_answer(a1, a2)

    def on_level_up(self, a1, *rest):
        if a1 == 40:
            if self.has_room(62606) == 1:
                self.give(62606, 100)
            else:
                self.drop(62606, 100)
            if self.has_room(3859) == 1:
                self.give(3859, 20)
                self.dialog_to(1840)
                return
            self.drop(3859, 20)
            self.dialog_to(1840)
        else:
            if a1 == 50:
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
                    self.dialog_to(1850)
                    return
                self.drop(6116, 1)
                self.dialog_to(1850)
                return
            if a1 == 60:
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
                    self.dialog_to(1860)
                    return
                self.drop(3861, 20)
                self.dialog_to(1860)

    def fn_1015fd40(self, a1, *rest):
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
        elif a1 == 9:
            return self.kid(8)
        else:
            return self.kid(0)
