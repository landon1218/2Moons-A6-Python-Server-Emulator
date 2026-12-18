"""Map_64_Umbar Hiding Place.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034aec0)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.timer(0, 3600)
            self.brick_open(101)
            self.notice(2000)
            self.brick_destroy(110)
            self.brick_destroy(112)
            self.brick_destroy(113)
            for a in ((3987, 354, 234), (3986, 360, 237), (3986, 355, 242), (3988, 347, 216), (3987, 326, 211), (3988, 322, 216), (3988, 332, 215),
                      (3989, 309, 209), (3989, 302, 228), (3990, 303, 212), (3991, 298, 245), (3991, 303, 249), (3990, 302, 241), (3991, 297, 223),
                      (3988, 361, 211), (3987, 347, 210), (3987, 361, 216)):
                self.spawn(*a)

    def on_kill_monster(self, a1, *rest):
        if (3985 < a1) and (a1 < 3992):
            self.add(1, 1)
            if self.get(1) == 17:
                self.notice(900)
                self.mission_done(10)
                if self.count(3) < 12:
                    self.mission_start(12)
                    self.set_count(2, 0)
                self.brick_open(102)
                self.set_count(0, 2)
                self.set_count(0, 2)


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 == 4:
            self.notice(1000)
            return
        elif a1 == 5:
            self.brick_destroy(103)
            self.brick_destroy(104)
            self.brick_destroy(105)
            self.spawn(3992, 221, 256)
            return
        elif a1 == 6:
            self.brick_destroy(111)
            self.brick_create(112)
            self.hidden_timer(7, 5)
            return
        elif a1 == 7:
            self.brick_create(113)
            self.hidden_timer(8, 6)
            self.brick_destroy(106)
            self.brick_destroy(107)
            self.brick_destroy(108)
            return
        elif a1 == 8:
            self.spawn(3993, 208, 255)

    def on_kill_monster(self, a1, *rest):
        if a1 == 3992:
            self.notice(1200)
            self.mission_done(12)
            if self.count(3) < 13:
                self.mission_start(13)
                self.set_count(2, 0)
            self.timer(6, 1)
            self.hidden_timer(6, 1)
        elif a1 == 3993:
            self.mission_done(13)
            self.brick_open(109)
            self.notice(1300)
            self.notice(4000)
            self.stop_timer(0)
            self.timer(1, 60)

    def on_destroy_brick(self, a1, *rest):
        if a1 == 103:
            self.notice(5800)

    def on_npc_click(self, a1, *rest):
        if a1 == 3908:
            if self.get(30) == 100:
                self.dialog(19100)
                return
            self.dialog(19000)
        elif a1 == 3909:
            self.dialog(20000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 19001:
            if self.get(30) != 10:
                self.put(30, 100)
                self.brick_create(110)
                self.brick_destroy(103)
                self.brick_destroy(104)
                self.brick_destroy(105)
                self.hidden_timer(4, 5)
                self.hidden_timer(5, 9)
        elif a2 == 20001:
            self.expel()


class Main(Script):
    KIDS = (Stage1, Stage2,)
    def can_enter(self, *rest):
        if self.has_item(6236) < 1:
            self.notice_to(100)
            return 0
        self.take_ticket(6236)
        iVar1 = self.has_item(6236)
        if iVar1 != 0:
            self.take(6236, iVar1)
        self.enter(64, 355, 281)
        return 1

    def on_create(self, *rest):
        self.timer(2, 60)
        if self.count(3) < 10:
            self.mission_start(10)
            self.set_count(2, 0)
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
