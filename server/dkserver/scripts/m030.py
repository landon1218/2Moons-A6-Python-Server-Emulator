"""Infinite Hunt_B.  Made by re/a9/convert.py from the original server script (ScriptProcess.dll, class 10346690)."""
from .base import Script


class Stage1(Script):
    def on_timer(self, a1, *rest):
        if a1 == 1:
            if self.count(0) == 0:
                self.priv_88()

    def on_npc_click(self, a1, *rest):
        if a1 == 2301:
            self.dialog(10000)

    def priv_84(self, *rest):
        return 0

    def priv_88(self, *rest):
        self.set_count(0, 10)
        self.set_count(6, 1)
        self.timer(2, 240)
        self.notice(1000)
        self.notice(2000)
        self.notice(3000)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(2, 0)
        self.set_count(3, 1)
        self.fn_10172170()
        self.fn_101721e0(1)
        self.mission_start(10)

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_101721e0(self, *rest):
        pass


class Stage2(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 60:
                self.mission_fail(10)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and (a1 == 2348):
            self.add_count(1, 1)
            self.fn_101733b0()

    def priv_84(self, a1, *rest):
        if (a1 % 3) == 0:
            self.spawn(2348, 150, 150)
            return 1
        return 0

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(1)
        self.fn_10172200()
        self.set_count(6, 2)
        self.timer(2, 240)
        self.notice(1001)
        self.notice(2001)
        self.notice(3001)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(2)
        self.fn_10172170()
        self.mission_start(11)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_101733b0(self, *rest):
        if 59 < self.count(1):
            self.fn_101721f0(1)
            self.fn_10172200()
            self.mission_done(10)
            self.remove_all()
            for x in (1115, 2115, 3115, 2215):
                self.notice(x)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(12000)


class Stage3(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 120:
                self.mission_fail(11)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and (((a1 == 2349) or (a1 == 2375)) or (a1 == 2348)):
            self.add_count(1, 1)
            self.fn_101736e0()

    def priv_84(self, a1, *rest):
        uVar1 = 0
        if (a1 % 3) == 0:
            self.spawn(2349, 150, 150)
            uVar1 = 1
            if 3 < a1:
                self.spawn(2375, 105, 105)
                uVar1 = 2
        return uVar1

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(2)
        self.fn_10172200()
        self.set_count(6, 3)
        self.timer(2, 240)
        self.notice(1002)
        self.notice(2002)
        self.notice(3002)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(3)
        self.fn_10172170()
        self.mission_start(12)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_101736e0(self, *rest):
        if 119 < self.count(1):
            self.fn_101721f0(2)
            self.fn_10172200()
            self.mission_done(11)
            self.remove_all()
            for x in (1116, 2116, 3116, 2216):
                self.notice(x)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(26000)


class Stage4(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(12)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2350) or (a1 == 2351)) or (a1 == 2376)) or ((a1 == 2401) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_10173a70()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2350, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2376, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (6 < a1):
            self.spawn(2401, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2351, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(3)
        self.fn_10172200()
        self.set_count(6, 4)
        self.timer(2, 240)
        self.notice(1003)
        self.notice(2003)
        self.notice(3003)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(4)
        self.fn_10172170()
        self.mission_start(13)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_10173a70(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(3)
            self.fn_10172200()
            self.mission_done(12)
            self.remove_all()
            for x in (1117, 2117, 3117, 2217):
                self.notice(x)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(44000)


class Stage5(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(13)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2352) or (a1 == 2354)) or (a1 == 2378)) or ((a1 == 2402) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_10173e00()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2352, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2378, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (6 < a1):
            self.spawn(2402, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2354, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(4)
        self.fn_10172200()
        self.set_count(6, 5)
        self.timer(2, 240)
        self.notice(1004)
        self.notice(2004)
        self.notice(3004)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(5)
        self.fn_10172170()
        self.mission_start(14)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_10173e00(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(4)
            self.fn_10172200()
            self.mission_done(13)
            self.remove_all()
            for x in (1118, 2118, 3118, 2218):
                self.notice(x)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(48000)


class Stage6(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(14)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2357) or (a1 == 2355)) or (a1 == 2380)) or ((a1 == 2404) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_10174190()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2357, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2380, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (6 < a1):
            self.spawn(2404, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2355, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(5)
        self.fn_10172200()
        self.set_count(6, 6)
        self.timer(2, 240)
        self.notice(1005)
        self.notice(2005)
        self.notice(3005)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(6)
        self.fn_10172170()
        self.mission_start(15)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_10174190(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(5)
            self.fn_10172200()
            self.mission_done(14)
            self.remove_all()
            for x in (1119, 2119, 3119, 2219):
                self.notice(x)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(56000)


class Stage7(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(15)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2359) or (a1 == 2358)) or (a1 == 2382)) or ((a1 == 2406) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_10174520()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2359, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2382, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (7 < a1):
            self.spawn(2406, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2358, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(6)
        self.fn_10172200()
        self.set_count(6, 7)
        self.timer(2, 240)
        self.notice(1006)
        self.notice(2006)
        self.notice(3006)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(7)
        self.fn_10172170()
        self.mission_start(16)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_10174520(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(6)
            self.fn_10172200()
            self.mission_done(15)
            self.remove_all()
            for x in (1120, 2120, 3120, 2220):
                self.notice(x)
            self.spawn(2763, 125, 125)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(62000)


class Stage8(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(16)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2360) or (a1 == 2361)) or (a1 == 2388)) or ((a1 == 2408) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_101748d0()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2360, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2388, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (6 < a1):
            self.spawn(2408, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2361, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(7)
        self.fn_10172200()
        self.set_count(6, 8)
        self.timer(2, 240)
        self.notice(1007)
        self.notice(2007)
        self.notice(3007)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(8)
        self.fn_10172170()
        self.mission_start(17)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_101748d0(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(7)
            self.fn_10172200()
            self.mission_done(16)
            self.remove_all()
            for x in (1121, 2121, 3121, 2221):
                self.notice(x)
            self.spawn(2764, 125, 125)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(70000)


class Stage9(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(17)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2362) or (a1 == 2363)) or (a1 == 2390)) or ((a1 == 2414) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_10174c80()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2362, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2390, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (6 < a1):
            self.spawn(2414, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2363, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(8)
        self.fn_10172200()
        self.set_count(6, 9)
        self.timer(2, 240)
        self.notice(1008)
        self.notice(2008)
        self.notice(3008)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(9)
        self.fn_10172170()
        self.mission_start(18)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_10174c80(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(8)
            self.fn_10172200()
            self.mission_done(17)
            self.remove_all()
            for x in (1122, 2122, 3122, 2222):
                self.notice(x)
            self.spawn(2765, 125, 125)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(80000)


class Stage10(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(18)
                self.set_count(3, 0)
                self.timer(5, 5)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.timer(5, 5)
        elif a1 == 5:
            self.priv_88()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2368) or (a1 == 2364)) or (a1 == 2391)) or ((a1 == 2416) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_10175030()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2368, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2391, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (6 < a1):
            self.spawn(2416, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2364, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def priv_88(self, *rest):
        self.set_count(1, 0)
        self.set_count(2, 0)
        self.set_count(4, 0)
        self.fn_101721f0(9)
        self.fn_10172200()
        self.set_count(6, 10)
        self.timer(2, 240)
        self.notice(1009)
        self.notice(2009)
        self.notice(3009)
        self.timer(7, 1)
        self.set_count(5, 1)
        self.set_count(3, 1)
        self.fn_101721e0(10)
        self.fn_10172170()
        self.mission_start(19)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_101721e0(self, *rest):
        pass

    def fn_10172170(self, *rest):
        iVar1 = self.random(3)
        if iVar1 == 0:
            self.spawn(2447, 128, 128)
        else:
            if iVar1 == 1:
                self.spawn(2448, 128, 128)
                return
            if iVar1 == 2:
                self.spawn(2451, 128, 128)

    def fn_10175030(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(9)
            self.fn_10172200()
            self.mission_done(18)
            self.remove_all()
            for x in (1123, 2123, 3123, 2223):
                self.notice(x)
            self.spawn(2766, 125, 125)
            self.add_count(7, 1)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.exp_party(96000)


class Stage11(Script):
    def on_timer(self, a1, *rest):
        if a1 == 2:
            if self.count(1) < 220:
                self.mission_fail(19)
                self.set_count(3, 0)
                self.timer(6, 300)
                for x in (1109, 2109, 3109, 2209):
                    self.notice(x)
                return
            self.remove_all()
            self.fn_10175360()

    def on_kill_monster(self, a1, *rest):
        if (self.count(3) != 0) and ((((a1 == 2372) or (a1 == 2373)) or (a1 == 2400)) or ((a1 == 2417) or (a1 == 2348))):
            self.add_count(1, 1)
            self.fn_10175440()

    def priv_84(self, a1, *rest):
        iVar2 = 0
        if (a1 % 3) == 0:
            self.spawn(2372, 150, 150)
            iVar2 = 1
            if 3 < a1:
                self.spawn(2400, 150, 105)
                iVar2 = 2
        uVar1 = a1 & 2147483651
        bVar3 = uVar1 == 0
        if uVar1 < 0:
            bVar3 = ((uVar1 - 1) | -4) == -1
        if bVar3 and (6 < a1):
            self.spawn(2417, 105, 150)
            iVar2 = iVar2 + 1
        if (a1 % 3) == 0:
            self.spawn(2373, 105, 105)
            iVar2 = iVar2 + 1
        return iVar2

    def fn_10175440(self, *rest):
        if 219 < self.count(1):
            self.fn_101721f0(9)
            self.fn_10172200()
            self.mission_done(19)
            self.remove_all()
            self.spawn(2767, 125, 125)
            self.add_count(7, 1)
            if self.count(7) < 10:
                for x in (1124, 2124, 3124, 2224):
                    self.notice(x)
            else:
                for x in (1125, 2125, 3125, 2225):
                    self.notice(x)
                self.spawn(2768, 128, 128)
            self.set_count(3, 0)
            self.set_count(5, 0)
            self.stop_timer(0)
            self.stop_timer(2)
            self.fn_10175360()
            self.exp_party(120000)

    def fn_101721f0(self, *rest):
        pass

    def fn_10172200(self, *rest):
        for x in (2447, 2448, 2449, 2450, 2451):
            self.remove(x)

    def fn_10175360(self, *rest):
        for a in ((1, 0), (2, 0), (4, 0), (6, 11)):
            self.set_count(*a)
        self.fn_101721f0(10)
        self.fn_10172200()
        self.notice(1102)
        self.notice(2102)
        self.timer(6, 300)


class Main(Script):
    KIDS = (Stage1, Stage2, Stage3, Stage4, Stage5, Stage6, Stage7, Stage8, Stage9, Stage10, Stage11,)
    def can_enter(self, *rest):
        if self.count(7) == 10:
            return 0
        if self.admitted() == 0:
            uVar2 = self.fn_10164af0(75000)
            if self.money() < uVar2:
                self.notice_to(93)
                return 0
            iVar1 = self.fn_10164af0(75000)
            self.take_money(iVar1)
            self.admit()
        self.enter(30, 130, 130)
        return 1

    def on_create(self, *rest):
        self.timer(0, 2700)
        self.timer(1, 300)
        self.notice(1100)
        self.notice(2100)
        self.notice(3100)
        self.dialog(30000)

    def on_timer(self, a1, *rest):
        iVar1 = self.count(6)
        self.count(7)
        if (iVar1 < 0) or (10 < iVar1):
            piVar3 = 0
        else:
            piVar3 = self.kid(iVar1)
        if a1 == 0:
            self.notice(1101)
            self.notice(2101)
            self.notice(3101)
            self.timer(6, 300)
            self.set_count(5, 0)
            self.set_count(6, 0)
            self.set_count(7, 0)
            return
        elif a1 == 4:
            self.set_count(5, 1)
            self.timer(7, 1)
            return
        elif a1 == 6:
            self.close()
            return
        elif a1 == 7:
            if self.count(5) != 0:
                self.timer(7, 1)
                iVar2 = self.count(4)
                iVar2 = iVar2 + 1
                if 5999 < iVar2:
                    iVar2 = 0
                self.set_count(4, iVar2)
                if (piVar3 != 0) and ((iVar2 := piVar3.priv_84(iVar2)), (0 < iVar2))[-1]:
                    self.add_count(2, iVar2)
                    iVar1 = self.fn_10172480(iVar1)
                    if iVar1 <= self.count(2):
                        self.set_count(5, 0)
                iVar1 = self.monsters_left()
                if 49 < iVar1:
                    self.notice(1101)
                    self.notice(2101)
                    self.notice(3101)
                    self.remove_all()
                    self.stop_timer(0)
                    self.stop_timer(2)
                    self.timer(6, 300)
                    for a in ((3, 0), (5, 0), (6, 0), (7, 0)):
                        self.set_count(*a)
                    return
                if 44 < iVar1:
                    self.notice(1108)
                    self.notice(2108)
                    self.notice(3108)
                    return
                if 39 < iVar1:
                    self.notice(1107)
                    self.notice(2107)
                    self.notice(3107)
                    return
                if 29 < iVar1:
                    self.notice(1106)
                    self.notice(2106)
                    self.notice(3106)
                    return
        elif piVar3 != 0:
            piVar3.on_timer(a1)

    def on_kill_monster(self, a1, *rest):
        iVar2 = self.count(6)
        self.count(7)
        if ((-1 < iVar2) and (iVar2 < 11)) and ((piVar1 := self.kid(iVar2)), (piVar1 != 0))[-1]:
            piVar1.on_kill_monster(a1)
            self.fn_10172240(a1)

    def on_npc_click(self, a1, *rest):
        if a1 == 2301:
            if self.count(0) == 0:
                self.dialog(10000)
                return
            if self.count(0) == 10:
                if self.count(7) != 10:
                    self.dialog(20000)
                    return
                if self.count(7) == 10:
                    self.dialog(40000)

    def on_npc_answer(self, *a):
        a1, a2 = a[:2]
        if a1 == 2301:
            if a2 < 40002:
                if a2 == 40001:
                    self.expel()
                    return
                if a2 == 10001:
                    if self.count(0) != 0:
                        self.notice(1105)
                        return
                    self.stop_timer(1)
                    self.set_count(0, 10)
                    if self.kid(0) != 0:
                        self.kid(0).priv_88(*a)
                        return
                elif a2 == 20001:
                    self.expel()
                    return
            elif a2 == 40002:
                if self.count(6) == 11:
                    if self.has_room(6104) == 1:
                        self.give(6104, 2)
                        self.expel()
                        return
                    if self.has_room(6104) == 0:
                        self.dialog(40010)
                        return
                elif self.count(6) != 11:
                    self.dialog(41000)

    def fn_10172240(self, a1, *rest):
        if a1 == 2447:
            uVar1 = 0
        elif a1 == 2448:
            uVar1 = 1
        elif a1 == 2449:
            uVar1 = 2
        elif a1 == 2450:
            uVar1 = 3
        elif a1 == 2451:
            uVar1 = self.random(4)
            if 3 < uVar1:
                return
        else:
            return
        if uVar1 == 0:
            self.set_count(5, 0)
            self.timer(4, 10)
            self.extend_timer(0, 10)
            self.extend_timer(2, 10)
            self.notice(1111)
            self.notice(2111)
            return
        elif uVar1 == 1:
            self.extend_timer(0, 30)
            self.extend_timer(2, 30)
            self.notice(1112)
            self.notice(2112)
            return
        elif uVar1 == 2:
            self.shorten_timer(2, 10)
            self.notice(1113)
            self.notice(2113)
            return
        elif uVar1 == 3:
            for a in ((2348, 105, 150), (2348, 105, 150), (2348, 105, 150), (2348, 105, 150), (2348, 105, 150), (2348, 105, 150), (2348, 105, 150),
                      (2348, 105, 150), (2348, 105, 150), (2348, 105, 150)):
                self.spawn(*a)
            self.notice(1114)
            self.notice(2114)

    def fn_10172480(self, *rest):
        if self == 1:
            return 60
        elif self == 2:
            return 120
        elif self in (3, 4, 5, 6, 7, 8, 9, 10):
            return 220
        else:
            return 10

    def fn_10164af0(self, a1, *rest):
        if self.premium_b() == 1:
            if self.premium_a() == 1:
                return a1 - (a1 // 5)
        if self.premium_b() != 1:
            if self.premium_a() != 1:
                return a1
        return a1 - (a1 // 10)
