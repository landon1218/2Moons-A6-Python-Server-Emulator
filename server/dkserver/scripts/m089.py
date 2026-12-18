"""Map_89_Tower_Indun_01.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 1034c9a0)."""
from .base import Script


class Main(Script):
    def can_enter(self, *rest):
        if self.admitted() == 0:
            uVar2 = self.fn_10164af0(200000)
            if self.money() < uVar2:
                self.notice_to(100)
                return 0
            iVar1 = self.fn_10164af0(200000)
            self.take_money(iVar1)
            self.admit()
        self.enter(89, 312, 190)
        return 1

    def on_create(self, *rest):
        self.timer(2, 60)
        self.mission_start(10)
        self.put(0, 10)

    def on_timer(self, a1, *rest):
        if a1 == 0:
            self.timer(1, 60)
            self.remove_all()
            self.notice(3000)
            return
        elif a1 == 1:
            self.close()
            return
        elif a1 == 2:
            if self.get(1) != 10:
                self.timer(0, 600)
                self.put(1, 10)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105):
                    self.brick_create(x)
                self.put(10, 0)
                for a in ((5300, 180, 259), (5300, 192, 248), (5300, 189, 246), (5300, 198, 216), (5300, 186, 260), (5300, 197, 210),
                          (5300, 189, 269), (5300, 184, 264), (5300, 219, 214), (5300, 190, 235), (5300, 216, 210), (5300, 189, 251),
                          (5300, 191, 229), (5300, 193, 232), (5300, 221, 208), (5300, 193, 214), (5300, 190, 292), (5300, 231, 306),
                          (5300, 221, 320), (5300, 191, 297), (5300, 189, 283), (5300, 190, 279), (5300, 188, 297), (5300, 193, 282),
                          (5300, 194, 308), (5300, 211, 308), (5300, 228, 304), (5300, 221, 316), (5300, 213, 304), (5300, 196, 312),
                          (5300, 210, 304), (5300, 191, 311), (5301, 248, 315), (5301, 252, 315), (5301, 261, 307), (5301, 267, 304),
                          (5301, 264, 303), (5301, 280, 312), (5301, 252, 312), (5301, 290, 305), (5301, 299, 312), (5301, 296, 308),
                          (5301, 269, 320), (5301, 280, 308), (5301, 272, 321), (5301, 300, 308), (5301, 284, 309), (5301, 273, 319),
                          (5301, 300, 217), (5301, 308, 274), (5301, 305, 257), (5301, 304, 277), (5301, 300, 248), (5301, 299, 254),
                          (5301, 300, 286), (5301, 297, 287), (5301, 302, 260), (5301, 303, 273), (5301, 305, 232), (5301, 301, 235),
                          (5301, 304, 221), (5301, 304, 241), (5301, 298, 220), (5301, 298, 292)):
                    self.spawn(*a)
                return
        elif a1 == 3:
            if self.get(6) == 10:
                if self.get(7) == 10:
                    self.notice(310)
                    self.notice(800)
                    self.hidden_timer(3, 5)
                    self.spawn(5303, 243, 275)
                    self.put(7, 11)
                    return
                if self.get(7) == 11:
                    self.brick_open(106)
                    self.put(7, 12)
                    return
            if self.get(3) == 10:
                if self.get(8) == 10:
                    self.notice(810)
                    self.hidden_timer(3, 7)
                    self.put(8, 11)
                    return
                if self.get(8) == 11:
                    if self.get(10) == 0:
                        self.exp_party(500000)
                        iVar1 = 930
                    else:
                        iVar1 = 1300
                    self.notice(iVar1)
                    self.notice(920)
                    self.brick_open(105)
                    self.put(8, 12)
        elif a1 == 4:
            if self.get(9) != 10:
                self.timer(1, 60)

    def on_kill_monster(self, a1, *rest):
        uVar1 = self.random(100)
        if 5299 < a1:
            if a1 < 5302:
                uVar1 = self.get(2)
                if uVar1 < 106:
                    self.add(2, 1)
                    return
                if self.get(2) == 106:
                    self.put(2, 107)
                    self.notice(900)
                    self.mission_done(11)
                    self.mission_start(12)
                    self.brick_open(103)
            elif a1 == 5303:
                if uVar1 < 21:
                    self.drop_set(3133, 0)
                    self.drop_set(3133, 0)
                self.put(3, 10)
                self.put(8, 10)
                self.hidden_timer(3, 1)
                self.mission_done(12)
                self.stop_timer(0)
                self.timer(4, 180)

    def on_npc_click(self, a1, *rest):
        if a1 == 4002:
            pass
        elif a1 == 4003:
            self.dialog(20000)
            return
        elif a1 == 4110:
            if self.get(1) != 10:
                self.dialog(11000)
                return
            self.notice(500)
            return
        elif a1 == 4138:
            if self.get(6) != 10:
                self.dialog(13000)
                return
            self.dialog(15000)
            return
        else:
            return
        if self.get(5) != 10:
            self.dialog(10000)
            return
        self.dialog(15000)

    def on_npc_answer(self, a1, a2, *rest):
        if a2 < 13002:
            if a2 == 13001:
                if a1 == 4138:
                    if self.get(6) != 10:
                        if 106 < self.get(2):
                            self.put(6, 10)
                            self.put(7, 10)
                            self.hidden_timer(3, 1)
                            return
                        self.notice(200)
                        return
            elif a2 == 10001:
                if a1 == 4002:
                    if self.get(5) != 10:
                        self.put(5, 10)
                        self.brick_open(102)
                        self.notice(910)
                        self.mission_done(10)
                        self.mission_start(11)
                        for a in ((5300, 244, 235), (5300, 257, 230), (5300, 247, 236), (5300, 235, 229), (5300, 237, 228), (5300, 251, 229),
                                  (5300, 212, 236), (5300, 219, 256), (5300, 213, 270), (5300, 214, 255), (5300, 215, 236), (5300, 210, 273),
                                  (5300, 263, 294), (5300, 235, 295), (5300, 240, 291), (5300, 219, 291), (5300, 259, 295), (5300, 220, 288),
                                  (5300, 276, 283), (5300, 281, 284), (5300, 278, 252), (5300, 273, 265), (5300, 280, 247), (5300, 275, 268),
                                  (5300, 239, 230), (5300, 236, 232), (5300, 253, 231), (5300, 245, 234), (5300, 256, 229), (5300, 247, 235),
                                  (5301, 210, 269), (5301, 215, 258), (5301, 214, 239), (5301, 218, 238), (5301, 212, 273), (5301, 217, 254),
                                  (5301, 215, 288), (5301, 236, 292), (5301, 258, 293), (5301, 240, 296), (5301, 261, 291), (5301, 214, 292),
                                  (5301, 277, 266), (5301, 278, 286), (5301, 272, 269), (5301, 280, 252), (5301, 280, 281), (5301, 276, 249)):
                            self.spawn(*a)
                        return
            elif (a2 == 11001) and (a1 == 4110):
                if self.get(1) == 10:
                    self.notice(500)
                    return
                self.timer(0, 600)
                self.put(1, 10)
                self.stop_timer(2)
                self.brick_open(101)
                self.notice(2000)
                for x in (102, 103, 104, 105):
                    self.brick_create(x)
                self.put(10, 0)
                for a in ((5300, 180, 259), (5300, 192, 248), (5300, 189, 246), (5300, 198, 216), (5300, 186, 260), (5300, 197, 210),
                          (5300, 189, 269), (5300, 184, 264), (5300, 219, 214), (5300, 190, 235), (5300, 216, 210), (5300, 189, 251),
                          (5300, 191, 229), (5300, 193, 232), (5300, 221, 208), (5300, 193, 214), (5300, 190, 292), (5300, 231, 306),
                          (5300, 221, 320), (5300, 191, 297), (5300, 189, 283), (5300, 190, 279), (5300, 188, 297), (5300, 193, 282),
                          (5300, 194, 308), (5300, 211, 308), (5300, 228, 304), (5300, 221, 316), (5300, 213, 304), (5300, 196, 312),
                          (5300, 210, 304), (5300, 191, 311), (5301, 248, 315), (5301, 252, 315), (5301, 261, 307), (5301, 267, 304),
                          (5301, 264, 303), (5301, 280, 312), (5301, 252, 312), (5301, 290, 305), (5301, 299, 312), (5301, 296, 308),
                          (5301, 269, 320), (5301, 280, 308), (5301, 272, 321), (5301, 300, 308), (5301, 284, 309), (5301, 273, 319),
                          (5301, 300, 217), (5301, 308, 274), (5301, 305, 257), (5301, 304, 277), (5301, 300, 248), (5301, 299, 254),
                          (5301, 300, 286), (5301, 297, 287), (5301, 302, 260), (5301, 303, 273), (5301, 305, 232), (5301, 301, 235),
                          (5301, 304, 221), (5301, 304, 241), (5301, 298, 220), (5301, 298, 292)):
                    self.spawn(*a)
                return
        elif (a2 == 20001) and (a1 == 4003):
            if self.get(3) != 10:
                self.notice(200)
                return
            self.put(9, 10)
            self.enter(90, 364, 209)

    def on_kill_pc_by(self, *rest):
        self.add(10, 1)

    def fn_10164af0(self, a1, *rest):
        if self.premium_b() == 1:
            if self.premium_a() == 1:
                return a1 - (a1 // 5)
        if self.premium_b() != 1:
            if self.premium_a() != 1:
                return a1
        return a1 - (a1 // 10)
