"""Map_130_Castor_01_Boss_01.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034d440)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        self.enter(130, 239, 289)
        return 1

    def on_create(self, *rest):
        self.timer(2, 10)
        self.field_replace(10, 5560, 5540)
        self.put(0, 10)

    def on_timer(self, a1, *rest):
        uVar1 = self.random(100)
        if a1 == 0:
            self.timer(1, 10)
            self.remove_all()
            self.notice(3000)
            return
        elif a1 == 1:
            self.close()
            return
        elif a1 == 2:
            self.timer(0, 300)
            self.put(1, 10)
            self.notice(2000)
            self.put(2, 10)
            self.put(4, 500)
            self.hidden_timer(3, 1)
            return
        elif a1 == 4:
            if uVar1 < 51:
                self.spawn_group(5)
                self.hidden_timer(4, 30)
            elif uVar1 < 101:
                self.spawn_group(6)
                self.hidden_timer(4, 30)
                return
        elif a1 == 5:
            if self.get(3) == 100:
                if self.get(11) == 100:
                    if self.get(5) == 500:
                        self.notice(810)
                        self.hidden_timer(3, 3)
                        self.put(5, 510)
                    if self.get(5) != 510:
                        return
                    iVar2 = 10
                elif self.get(13) == 100:
                    if self.get(5) == 500:
                        self.notice(820)
                        self.hidden_timer(3, 3)
                        self.put(5, 510)
                    if self.get(5) != 510:
                        return
                    iVar2 = 12
                else:
                    if self.get(12) != 100:
                        return
                    if self.get(5) == 500:
                        self.notice(830)
                        self.hidden_timer(3, 3)
                        self.put(5, 510)
                    if self.get(5) != 510:
                        return
                    iVar2 = 13
                self.mission_done(iVar2)
                self.notice(1300)
                self.put(5, 520)
        elif a1 == 6:
            if self.get(6) == 0:
                self.spawn_group(7)
                self.put(6, 4)
                return
            if self.get(2) == 10:
                if uVar1 < 26:
                    if self.get(4) == 500:
                        self.mission_start(10)
                        self.put(11, 100)
                        self.hidden_timer(3, 3)
                        self.notice(800)
                        self.put(4, 510)
                    if self.get(4) == 510:
                        self.notice(310)
                        self.spawn_group(1)
                        self.hidden_timer(4, 60)
                        self.put(4, 520)
                        return
                elif (uVar1 < 26) or (50 < uVar1):
                    if (uVar1 < 51) or (75 < uVar1):
                        if (75 < uVar1) and (uVar1 < 101):
                            if self.get(4) == 500:
                                self.mission_start(13)
                                self.put(12, 100)
                                self.put(6, 0)
                                self.hidden_timer(3, 3)
                                self.notice(802)
                                self.put(4, 510)
                            if self.get(4) == 510:
                                self.notice(340)
                                self.spawn_group(4)
                                self.put(6, 0)
                                self.hidden_timer(6, 60)
                                self.put(4, 520)
                                return
                    else:
                        if self.get(4) == 500:
                            self.mission_start(12)
                            self.put(13, 100)
                            self.hidden_timer(3, 3)
                            self.notice(801)
                            self.put(4, 510)
                        if self.get(4) == 510:
                            self.notice(330)
                            self.spawn_group(3)
                            self.put(4, 520)
                            return
                elif self.get(4) == 500:
                    self.mission_start(11)
                    self.put(14, 100)
                    self.notice(320)
                    self.spawn_group(2)
                    self.put(4, 510)
                    return
        elif a1 == 3:
            if self.get(2) == 10:
                if uVar1 < 26:
                    if self.get(4) == 500:
                        self.mission_start(10)
                        self.put(11, 100)
                        self.hidden_timer(3, 3)
                        self.notice(800)
                        self.put(4, 510)
                    if self.get(4) == 510:
                        self.notice(310)
                        self.spawn_group(1)
                        self.hidden_timer(4, 60)
                        self.put(4, 520)
                        return
                elif (uVar1 < 26) or (50 < uVar1):
                    if (uVar1 < 51) or (75 < uVar1):
                        if (75 < uVar1) and (uVar1 < 101):
                            if self.get(4) == 500:
                                self.mission_start(13)
                                self.put(12, 100)
                                self.put(6, 0)
                                self.hidden_timer(3, 3)
                                self.notice(802)
                                self.put(4, 510)
                            if self.get(4) == 510:
                                self.notice(340)
                                self.spawn_group(4)
                                self.put(6, 0)
                                self.hidden_timer(6, 60)
                                self.put(4, 520)
                                return
                    else:
                        if self.get(4) == 500:
                            self.mission_start(12)
                            self.put(13, 100)
                            self.hidden_timer(3, 3)
                            self.notice(801)
                            self.put(4, 510)
                        if self.get(4) == 510:
                            self.notice(330)
                            self.spawn_group(3)
                            self.put(4, 520)
                            return
                elif self.get(4) == 500:
                    self.mission_start(11)
                    self.put(14, 100)
                    self.notice(320)
                    self.spawn_group(2)
                    self.put(4, 510)

    def on_kill_monster(self, a1, *rest):
        if a1 in (5500, 5502, 5503):
            self.put(3, 100)
            self.put(5, 500)
            self.hidden_timer(5, 1)
            self.stop_timer(0)
            self.timer(1, 20)
            return
        elif a1 == 5501:
            self.mission_done(11)
            self.notice(1300)
            self.put(3, 100)
            self.stop_timer(0)
            self.timer(1, 20)
            return
        elif a1 == 5509:
            self.sub(6, 1)
            if self.get(6) == 0:
                self.hidden_timer(6, 60)

    def on_npc_click(self, a1, *rest):
        if a1 == 1031:
            if self.get(3) == 100:
                self.dialog(10000)
                return
            self.dialog(20000)

    def on_npc_answer(self, a1, a2, *rest):
        if (a2 == 10001) and (a1 == 1031):
            if self.get(3) != 100:
                self.dialog(20000)
                return
            self.expel()

    def on_suicidal_monster(self, a1, *rest):
        if a1 == 5509:
            self.sub(6, 1)
            if self.get(6) == 0:
                self.hidden_timer(6, 60)
