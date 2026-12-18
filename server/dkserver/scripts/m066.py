"""Map_66_Awaken.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034baa0)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            self.timer(0, 1800)
            self.brick_open(101)
            self.notice(2000)
            for a in ((5050, 252, 83), (5050, 253, 112), (5051, 255, 113), (5050, 251, 144), (5052, 257, 144), (5051, 253, 176), (5052, 255, 176),
                      (5050, 257, 82), (5051, 255, 208), (5051, 256, 209), (5051, 256, 240), (5052, 256, 242), (5050, 255, 272), (5052, 258, 273),
                      (5051, 255, 304), (5052, 257, 304), (5050, 256, 336), (5050, 257, 336), (5051, 256, 368), (5051, 257, 368), (5052, 256, 399),
                      (5050, 258, 399), (5050, 252, 420), (5050, 261, 422), (5050, 256, 430)):
                self.spawn(*a)

    def on_kill_monster(self, a1, *rest):
        if (5049 < a1) and (a1 < 5053):
            self.add(1, 1)
            if self.get(1) == 25:
                self.notice(900)
                self.mission_done(10)
                if self.count(3) < 11:
                    self.mission_start(11)
                    self.set_count(2, 0)
                self.set_count(0, 2)
                self.set_count(0, 2)


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 == 3:
            self.spawn(5053, 256, 479)
            return
        elif a1 == 4:
            self.spawn(5054, 256, 479)
            return
        elif a1 == 5:
            self.spawn(5057, 256, 479)
            return
        elif a1 == 6:
            self.spawn(5056, 256, 479)
            return
        elif a1 == 7:
            self.spawn(5055, 256, 479)
            return
        elif a1 == 8:
            self.spawn(5058, 256, 479)
            return
        elif a1 == 9:
            self.spawn(5059, 256, 479)

    def on_kill_monster(self, a1, *rest):
        if a1 in (5053, 5054, 5055, 5056, 5057, 5058, 5059):
            self.timer(1, 20)
            self.mission_done(11)
            self.notice(1300)
            self.stop_timer(0)

    def on_npc_click(self, a1, *rest):
        if a1 != 901:
            return
        if self.char_class() == 0:
            if self.get(30) != 100:
                self.dialog(12000)
                return
        elif self.char_class() == 1:
            if self.get(30) != 100:
                self.dialog(13000)
                return
        elif self.char_class() == 2:
            if self.get(30) != 100:
                self.dialog(14000)
                return
        elif self.char_class() == 3:
            if self.get(30) != 100:
                self.dialog(15000)
                return
        elif self.char_class() == 4:
            if self.get(30) != 100:
                self.dialog(16000)
                return
        else:
            if self.char_class() != 5:
                if self.char_class() == 6:
                    if self.get(30) == 100:
                        self.dialog(19100)
                        return
                    self.dialog(18000)
                return
            if self.get(30) != 100:
                self.dialog(17000)
                return
        self.dialog(19100)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 15002:
            if a2 == 15001:
                if self.get(30) != 10:
                    self.put(30, 100)
                    self.notice(1000)
                    self.hidden_timer(6, 5)
                    return
            elif a2 == 12001:
                if self.get(30) != 10:
                    self.put(30, 100)
                    self.notice(1000)
                    self.hidden_timer(3, 5)
                    return
            elif a2 == 13001:
                if self.get(30) != 10:
                    self.put(30, 100)
                    self.notice(1000)
                    self.hidden_timer(4, 5)
                    return
            elif a2 == 14001:
                if self.get(30) != 10:
                    self.put(30, 100)
                    self.notice(1000)
                    self.hidden_timer(5, 5)
                    return
        elif a2 == 16001:
            if self.get(30) != 10:
                self.put(30, 100)
                self.notice(1000)
                self.hidden_timer(7, 5)
        elif a2 == 17001:
            if self.get(30) != 10:
                self.put(30, 100)
                self.notice(1000)
                self.hidden_timer(8, 5)
                return
        elif a2 == 18001:
            if self.get(30) != 10:
                self.put(30, 100)
                self.notice(1000)
                self.hidden_timer(9, 5)


class Main(Script):
    KIDS = (Stage1, Stage2,)
    def can_enter(self, *rest):
        iVar1 = self.had_quest(3456)
        if iVar1 == 0:
            return iVar1
        self.enter(66, 255, 47)
        return 1

    def on_create(self, *rest):
        self.timer(2, 20)
        if self.count(3) < 10:
            self.mission_start(10)
            self.set_count(2, 0)
        self.set_count(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 20)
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
