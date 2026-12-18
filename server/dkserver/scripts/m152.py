"""Map_152_Ruins of Rudni.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034f740)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.get(100) != 10:
                if self.get(90) != 100:
                    self.timer(0, 2400)
                    self.put(100, 10)
                    self.brick_close(101)
                    self.notice(310)
                    self.hidden_timer(3, 12)
                    self.hidden_timer(4, 14)
        else:
            if a1 == 3:
                self.brick_destroy(101)
                self.notice(2500)
                self.mission_start(10)
                return
            if a1 == 4:
                self.add(1, 1)
                self.spawn_group(1)
                self.notice(120)
                if self.get(1) != 3:
                    self.hidden_timer(4, 10)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5750:
            if self.count(1) < 59:
                self.add_count(1, 1)
                self.notice(300)
                return
            if self.count(1) == 59:
                self.set_count(1, 60)
                self.notice(300)
                self.notice(121)
                self.brick_open(102)
                self.mission_done(10)
                self.mission_start(11)
                self.notice(800)
                self.spawn_group(2)
        elif a1 == 5755:
            self.mission_done(11)
            self.notice(810)
            self.notice(123)
            self.set_count(0, 2)
            self.hidden_timer(2, 5)

    def on_npc_click(self, a1, *rest):
        if a1 == 3313:
            if self.get(90) == 100:
                self.dialog(31000)
                return
            self.dialog(30000)

    def on_npc_answer(self, a1, a2, *rest):
        if (a2 != 30001) or (a1 != 3313):
            return
        iVar1 = self.get(90)
        if (iVar1 != 100) and ((iVar1 := self.get(100)), (iVar1 != 10))[-1]:
            self.stop_timer(2)
            self.put(90, 100)
            self.timer(0, 2400)
            self.put(100, 10)
            self.brick_close(101)
            self.notice(310)
            self.hidden_timer(3, 12)
            self.hidden_timer(4, 14)
            return
        self.notice(95)


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.brick_open(103)
            self.mission_start(12)
            self.notice(122)
            self.spawn_group(3)
            self.spawn_group(4)
            self.spawn_group(5)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5751:
            if self.count(2) < 39:
                self.add_count(2, 1)
                self.notice(301)
                return
            if self.count(2) == 39:
                self.set_count(2, 40)
                self.notice(301)
                self.notice(124)
                self.mission_done(12)
                self.mission_start(13)
                self.notice(801)
                self.spawn_group(6)
        else:
            if a1 == 5752:
                self.notice(610)
                self.players_status(6198, 180)
                return
            if a1 == 5756:
                self.mission_done(13)
                self.notice(815)
                self.set_count(0, 3)
                self.hidden_timer(2, 5)


class Stage3(Script):
    def on_timer(self, a1, *rest):
        self.random(100)
        if a1 == 2:
            self.brick_open(104)
            self.mission_start(14)
            self.notice(125)
            self.spawn_group(8)
            self.spawn_group(7)
        else:
            if a1 == 3:
                self.notice(1000)
                self.spawn_group(10)
                self.hidden_timer(3, 60)
                self.hidden_timer(4, 30)
                return
            if a1 == 4:
                self.remove(5754)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5757:
            self.remove(5754)
            self.mission_done(15)
            self.notice(820)
            self.stop_timer(3)
            self.stop_timer(4)
            self.set_count(0, 4)
            self.hidden_timer(2, 5)
        elif a1 == 5761:
            if self.count(3) < 19:
                self.add_count(3, 1)
                self.notice(302)
                return
            if self.count(3) == 19:
                self.set_count(3, 20)
                self.notice(302)
                self.notice(126)
                self.mission_done(14)
                self.mission_start(15)
                self.notice(802)
                self.spawn_group(9)
                self.hidden_timer(3, 60)


class Stage4(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.brick_open(105)
            self.notice(127)
            self.mission_start(16)
            self.hidden_timer(3, 30)
        elif a1 == 3:
            self.spawn_group(11)
            self.notice(803)
            self.notice(128)

    def on_kill_monster(self, a1, *rest):
        if a1 == 5758:
            self.mission_done(16)
            self.notice(821)
            self.set_count(0, 5)
            self.hidden_timer(2, 5)


class Stage5(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.brick_open(106)
            self.mission_start(17)
            self.notice(129)
            self.hidden_timer(3, 30)
            return
        elif a1 == 3:
            self.notice(804)
            self.notice(130)
            self.spawn_group(12)
            self.hidden_timer(4, 50)
            self.hidden_timer(7, 35)
            self.put(5, 10)
            self.put(10, 10)
            return
        elif a1 == 4:
            if self.get(5) == 10:
                self.notice(2000)
                self.notice(2200)
                self.remove(5760)
                self.spawn_group(13)
                self.hidden_timer(5, 11)
                self.put(5, 20)
                return
            if self.get(5) == 20:
                self.notice(2000)
                self.notice(2200)
                self.remove(5760)
                self.spawn_group(14)
                self.hidden_timer(5, 11)
                self.put(5, 30)
                return
            if self.get(5) == 30:
                self.notice(2000)
                self.notice(2200)
                self.remove(5760)
                self.spawn_group(13)
                self.hidden_timer(5, 11)
                self.put(5, 40)
                return
            if self.get(5) == 40:
                self.notice(2000)
                self.notice(2200)
                self.remove(5760)
                self.spawn_group(15)
                self.hidden_timer(5, 11)
                self.put(5, 10)
                return
        elif a1 == 5:
            self.remove(5759)
            self.hidden_timer(4, 50)
            self.hidden_timer(7, 35)
            return
        elif a1 == 6:
            self.brick_open(107)
            self.stop_timer(0)
            self.timer(1, 60)
            self.put(100, 100)
            if self.get(50) == 0:
                self.notice(600)
                self.notice(2100)
                self.exp_by_level(1000000, 160, 5000000)
                return
            if self.get(50) != 0:
                self.notice(1300)
                return
        elif a1 == 7:
            if self.get(10) == 10:
                self.spawn_group(16)
                self.put(10, 20)
                return
            if self.get(10) == 20:
                self.spawn_group(17)
                self.put(10, 30)
                return
            if self.get(10) == 30:
                self.spawn_group(16)
                self.put(10, 40)
                return
            if self.get(10) == 40:
                self.spawn_group(18)
                self.put(10, 10)

    def on_kill_monster(self, a1, *rest):
        if a1 == 3610:
            self.mission_done(17)
            self.notice(830)
            self.remove_all()
            self.stop_timer(4)
            self.stop_timer(5)
            self.stop_timer(7)
            self.hidden_timer(6, 7)

    def on_npc_click(self, a1, *rest):
        if a1 == 3310:
            self.dialog(40000)

    def on_npc_answer(self, a1, a2, *rest):
        if ((a2 == 40001) or (a2 == 40011)) and (a1 == 3310):
            self.expel()
            self.put(99, 100)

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
        self.enter(152, 473, 255)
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
            piVar2 = self.fn_10239670(iVar1)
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

    def fn_10239670(self, a1, *rest):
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
