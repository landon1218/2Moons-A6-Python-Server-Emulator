"""Map48_D_Qilue_Laina.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 103487b0)."""
from .base import Script


class Stage1(Script):
    def on_kill_monster(self, a1, *rest):
        if a1 == 3701:
            self.mission_done(10)
            self.give_bound(6143, 1)
            self.notice(200)
            self.stop_timer(0)
            self.timer(2, 60)

    def on_npc_click(self, a1, *rest):
        if a1 == 3405:
            self.dialog(10000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 == 10001:
            if a1 == 3405:
                self.dialog(20000)
        elif a2 == 20001:
            if a1 == 3405:
                self.dialog(40000)
                return
        elif a2 == 40001:
            self.expel()


class Main(Script):
    KIDS = (Stage1,)
    def can_enter(self, *rest):
        if self.count(0) != 1:
            if self.has_item(6140) < 1:
                self.notice_to(93)
                return 0
            self.take(6140, 1)
        self.enter(48, 243, 230)
        return 1

    def on_create(self, *rest):
        self.timer(1, 180)
        if self.count(3) < 10:
            self.mission_start(10)
        self.set_count(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.notice(300)
            self.timer(3, 60)
            return
        elif a1 == 1:
            self.notice(100)
            self.timer(0, 3540)
            self.spawn(3701, 247, 266)
            return
        elif a1 == 2:
            self.close()
            return
        elif a1 == 3:
            self.timer(2, 60)
            self.notice(400)
            self.remove(3701)
            self.put(10, 100)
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
