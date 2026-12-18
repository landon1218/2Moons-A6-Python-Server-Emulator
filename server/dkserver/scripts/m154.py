"""Map_154_Event_Draco.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034f9c0)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        if self.get(2) != 100:
            if self.get(0) != 0:
                self.enter(154, 256, 256)
                return 1
            if self.get(0) == 0:
                iVar1 = self.has_item(1300011)
                if (((iVar1 == 0) and ((iVar1 := self.has_item(1300018)), (iVar1 == 0))[-1]) and ((iVar1 := self.has_item(171039)), (iVar1 == 0))[-1]) and ((iVar1 := self.has_item(1300031)), (iVar1 == 0))[-1]:
                    return 0
                self.enter(154, 256, 256)
                return 1
        return 0

    def on_create(self, *rest):
        if self.has_item(1300011) < 1:
            if self.has_item(1300018) < 1:
                if self.has_item(171039) < 1:
                    if self.has_item(1300031) < 1:
                        self.timer(2, 30)
                        self.put(1, 0)
                        self.put(0, 1)
                        return
                    iVar1 = 1300031
                else:
                    iVar1 = 171039
            else:
                iVar1 = 1300018
        else:
            iVar1 = 1300011
        self.take(iVar1, 1)
        self.timer(2, 30)
        self.put(1, 0)
        self.put(0, 1)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.mission_done(10)
            self.notice(1300)
            self.notice(300)
            self.stop_timer(3)
            self.remove_all()
            self.exp_party(1500000)
            self.put(1, 100)
            self.timer(1, 60)
            return
        elif a1 == 1:
            self.close()
            return
        elif a1 == 2:
            self.timer(0, 300)
            self.mission_start(10)
            self.notice(2500)
            for x in (1, 2, 3, 4, 5, 6):
                self.spawn_group(x)
            self.notice(230)
            self.put(1, 10)
            self.hidden_timer(3, 30)
            return
        elif a1 == 3:
            for x in (1, 2, 3, 4, 5, 6):
                self.spawn_group(x)
            self.notice(230)
            self.hidden_timer(4, 1)
            self.hidden_timer(3, 30)
            return
        elif a1 == 4:
            pass
        else:
            return
        iVar1 = self.monsters_left()
        if 99 < iVar1:
            for x in (1101, 2101, 3101, 300):
                self.notice(x)
            self.remove_all()
            self.stop_timer(0)
            self.stop_timer(3)
            self.put(1, 90)
            self.timer(1, 60)
            return
        if iVar1 < 80:
            if 89 < iVar1:
                self.notice(1107)
                self.notice(2107)
                iVar1 = 3107
                self.notice(iVar1)
                self.hidden_timer(4, 1)
                return
            if 94 < iVar1:
                self.notice(1108)
                self.notice(2108)
                iVar1 = 3108
                self.notice(iVar1)
                self.hidden_timer(4, 1)
                return
        else:
            self.notice(1106)
            self.notice(2106)
            iVar1 = 3106
            self.notice(iVar1)
        self.hidden_timer(4, 1)

    def on_npc_click(self, a1, *rest):
        if a1 == 4159:
            if self.get(1) == 0:
                self.dialog(30000)
                return
            if self.get(1) == 90:
                self.dialog(20010)
                return
            if self.get(1) == 10:
                self.dialog(20000)
                return
            if self.get(1) == 100:
                self.dialog(40000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 30002:
            if (((a2 != 30001) and (a2 != 20001)) and (a2 == 20011)) and (a1 == 4159):
                self.expel()
                return
        elif (a2 == 40001) and (a1 == 4159):
            self.put(2, 100)
            self.expel()
