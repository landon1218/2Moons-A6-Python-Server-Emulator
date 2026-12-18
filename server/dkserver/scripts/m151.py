"""Map_151_Ruins of Baz.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034e480)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.get(100) != 10:
                if self.get(90) != 100:
                    self.timer(0, 2400)
                    self.put(100, 10)
                    self.brick_open(101)
                    self.mission_start(10)
                    self.notice(2500)
                    self.notice(120)
                    self.spawn_group(1)
                    self.spawn_group(2)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5700:
            if self.count(1) < 29:
                self.add_count(1, 1)
                self.notice(300)
                return
            if self.count(1) == 29:
                self.set_count(1, 30)
                self.notice(300)
                self.notice(121)
                self.mission_done(10)
                self.mission_start(11)
                self.notice(800)
                self.spawn_group(3)
        elif a1 == 5707:
            self.mission_done(11)
            self.notice(815)
            self.notice(123)
            self.set_count(0, 2)
            self.hidden_timer(2, 5)

    def on_npc_click(self, a1, *rest):
        if a1 == 3314:
            if self.get(90) == 100:
                self.dialog(31000)
                return
            self.dialog(30000)

    def on_npc_answer(self, a1, a2, *rest):
        if (a2 != 30001) or (a1 != 3314):
            return
        iVar1 = self.get(100)
        if (iVar1 != 10) and ((iVar1 := self.get(90)), (iVar1 != 100))[-1]:
            self.stop_timer(2)
            self.put(90, 100)
            self.timer(0, 2400)
            self.put(100, 10)
            self.brick_open(101)
            self.mission_start(10)
            self.notice(2500)
            self.notice(120)
            self.spawn_group(1)
            self.spawn_group(2)
            return
        self.notice(95)


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.brick_open(102)
            self.mission_start(12)
            self.notice(122)
            self.spawn_group(4)
            self.spawn_group(5)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5701:
            if self.count(2) < 29:
                self.add_count(2, 1)
                self.notice(301)
                return
            if self.count(2) == 29:
                self.set_count(2, 30)
                self.notice(301)
                self.notice(124)
                self.mission_done(12)
                self.mission_start(13)
                self.notice(801)
                self.spawn_group(6)
        elif a1 == 5708:
            self.mission_done(13)
            self.notice(820)
            self.notice(310)
            self.set_count(0, 3)
            self.hidden_timer(2, 5)


class Stage3(Script):
    def on_timer(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 2:
            self.brick_open(103)
            self.mission_start(14)
            self.notice(125)
            self.notice(802)
            self.spawn_group(11)
            self.hidden_timer(3, 10)
            self.hidden_timer(4, 20)
            return
        if a1 == 3:
            self.remove(5702)
            return
        if a1 != 4:
            return
        if uVar1 < 25:
            self.notice(2000)
            a0 = 7
        elif uVar1 < 50:
            self.notice(2000)
            a0 = 8
        elif uVar1 < 75:
            self.notice(2000)
            a0 = 9
        else:
            if 99 < uVar1:
                self.hidden_timer(3, 10)
                self.hidden_timer(4, 30)
                return
            self.notice(2000)
            a0 = 10
        self.spawn_group(a0)
        self.hidden_timer(3, 10)
        self.hidden_timer(4, 30)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5709:
            self.remove(5702)
            self.stop_timer(3)
            self.stop_timer(4)
            self.mission_done(14)
            self.notice(821)
            self.notice(128)
            self.set_count(0, 4)
            self.hidden_timer(2, 5)


class Stage4(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.brick_open(104)
            self.notice(126)
            self.mission_start(16)
            self.notice(803)
            self.spawn_group(13)
            self.timer(3, 300)
            self.hidden_timer(4, 30)
            return
        elif a1 == 3:
            self.notice(610)
            self.monster_status(5710, 6194, 300)
            return
        elif a1 == 4:
            iVar1 = self.random(100)
            uVar3 = iVar1 + 1
            if self.count(4) != 4:
                if (iVar1 == -1) or (25 < uVar3):
                    if (uVar3 < 26) or (50 < uVar3):
                        if (uVar3 < 51) or (75 < uVar3):
                            if uVar3 < 76:
                                return
                            if 100 < uVar3:
                                return
                            if self.get(60) != 40:
                                self.spawn_group(23)
                                self.add_count(4, 1)
                                iVar1 = 40
                                self.put(60, iVar1)
                                self.hidden_timer(4, 30)
                                self.hidden_timer(5, 29)
                                return
                        elif self.get(60) != 30:
                            self.spawn_group(22)
                            self.add_count(4, 1)
                            iVar1 = 30
                            self.put(60, iVar1)
                            self.hidden_timer(4, 30)
                            self.hidden_timer(5, 29)
                            return
                    elif self.get(60) != 20:
                        self.spawn_group(21)
                        self.add_count(4, 1)
                        iVar1 = 20
                        self.put(60, iVar1)
                        self.hidden_timer(4, 30)
                        self.hidden_timer(5, 29)
                        return
                elif self.get(60) != 10:
                    self.spawn_group(20)
                    self.add_count(4, 1)
                    iVar1 = 10
                    self.put(60, iVar1)
                    self.hidden_timer(4, 30)
                    self.hidden_timer(5, 29)
                    return
                self.hidden_timer(4, 0)
                return
            self.put(60, 0)
            self.set_count(4, 0)
            self.hidden_timer(4, 0)
        elif a1 == 5:
            self.remove(5704)
            self.remove(5705)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5710:
            self.mission_done(16)
            self.stop_timer(3)
            self.stop_timer(4)
            self.notice(830)
            self.remove(5704)
            self.remove(5705)
            self.notice(130)
            self.set_count(0, 5)
            self.hidden_timer(2, 5)


class Stage5(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.brick_open(105)
            self.mission_start(17)
            self.notice(129)
            self.notice(804)
            self.spawn_group(14)
            self.hidden_timer(3, 30)
            self.put(10, 10)
            return
        elif a1 == 3:
            if self.get(10) == 10:
                self.notice(2000)
                self.notice(2200)
                self.spawn_group(15)
                self.hidden_timer(3, 25)
                self.put(10, 20)
                return
            if self.get(10) == 20:
                self.notice(2000)
                self.notice(2200)
                self.spawn_group(16)
                self.hidden_timer(3, 20)
                self.put(10, 30)
                return
            if self.get(10) == 30:
                self.notice(2000)
                self.notice(2200)
                self.spawn_group(17)
                self.hidden_timer(3, 15)
                self.put(10, 40)
                return
            if self.get(10) == 40:
                self.notice(2000)
                self.notice(2200)
                self.spawn_group(18)
                self.hidden_timer(3, 10)
                self.put(10, 50)
                return
            if self.get(10) == 50:
                self.notice(2000)
                self.notice(2200)
                self.spawn_group(19)
                return
        elif a1 == 5:
            self.put(15, 0)
            return
        elif a1 == 7:
            self.put(25, 0)
            return
        elif a1 == 8:
            self.stop_timer(0)
            self.timer(1, 60)
            self.put(100, 100)
            if self.get(50) == 0:
                self.notice(600)
                self.notice(1000)
                self.exp_by_level(1000000, 160, 5000000)
                return
            if self.get(50) != 0:
                self.notice(1300)

    def on_kill_monster(self, a1, *rest):
        if a1 == 3611:
            self.remove(5703)
            self.remove(5706)
            self.remove_all()
            self.stop_timer(2)
            self.stop_timer(3)
            self.stop_timer(5)
            self.mission_done(17)
            self.notice(831)
            self.hidden_timer(8, 6)

    def on_npc_click(self, a1, *rest):
        if a1 == 3309:
            if self.get(100) == 100:
                self.dialog(40000)
                return
            self.dialog(20000)
        elif a1 == 3311:
            if self.get(15) == 100:
                self.notice(2300)
                return
            if self.get(100) == 100:
                self.dialog(210)
                return
            self.dialog(10000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 20002:
            if (((a2 != 20001) and (a2 != 211)) and (a2 == 10001)) and (a1 == 3311):
                self.add(50, 1)
                self.timer(5, 90)
                self.put(15, 100)
                self.notice(500)
                self.remove(5703)
                self.stop_timer(3)
                self.hidden_timer(3, 30)
                self.put(10, 10)
                return
        elif (a2 == 40001) and (a1 == 3309):
            self.put(99, 100)
            self.expel()

    def on_kill_pc_by(self, *rest):
        self.add(50, 1)


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4, Stage5,)
    def can_enter(self, *rest):
        if self.get(99) == 100:
            return 0
        if self.admitted() == 0:
            uVar2 = self.fn_10164af0(150000)
            if self.money() < uVar2:
                self.notice_to(100)
                return 0
            iVar1 = self.fn_10164af0(150000)
            self.take_money(iVar1)
            self.admit()
        self.enter(151, 252, 204)
        return 1

    def on_create(self, *rest):
        self.timer(2, 60)
        self.set_count(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 60)
            self.notice(3000)
            self.remove_all()
        else:
            if a1 == 1:
                self.close()
                return
            iVar1 = self.count(0)
            piVar2 = self.fn_1022e4e0(iVar1)
            if piVar2 != 0:
                piVar2.on_timer(a1)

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
        elif iVar2 == 5:
            piVar3 = self.kid(4)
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
        elif iVar2 == 5:
            piVar3 = self.kid(4)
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
        elif iVar2 == 5:
            piVar3 = self.kid(4)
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
        elif iVar2 == 5:
            piVar3 = self.kid(4)
        else:
            return
        if piVar3 != 0:
            piVar3.on_npc_answer(*a)

    def on_kill_pc_by(self, *a):
        iVar2 = self.count(0)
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

    def fn_1022e4e0(self, a1, *rest):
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
