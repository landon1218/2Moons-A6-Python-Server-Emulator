"""The dungeons that are newer than the original server files we have: Favnil's Nest, Python Donjon, Elleghos, Dravice Secret Passageway,
Umbar's Counterattack and the two later Infinite Battles.

A11's client holds their maps, people, doors, creature groups, warp points (arrange/location.csv) and answer lists, but neither their scripts nor
their texts.  So the way through the rooms follows those files; the words, the numbers of creatures and the time limits are our own.

A dungeon here is a list of stages.  A stage is over when its creatures are dead and, if it has one, its lever or person was used (use).
tools/port_dungeons.py (stage own) writes TEXT and ASK into the client's tables."""
import random

from .base import Script

GOLD = "<color=fdb602>%s</color>"
LATER, LEAVE, NOT_YET, ASK_LEAVE = 9001, 9011, 9000, 9010


class Stage:
    def __init__(self, goal, groups=(), spawn=(), open=(), use=None, free=False, say=None):
        """goal text, groups of callmonster_<map>.csv, (monster, x, y) .., doors that open at its end, the npc to use, usable while creatures live, what is said at the start"""
        self.goal, self.groups, self.spawn, self.open, self.use, self.free, self.say = goal, groups, spawn, open, use, free, say


class Staged(Script):
    MAP, ENTRY, LIMIT, EXP = 0, (256, 256), 2400, 0
    STAGES, GATES, EXITS = (), {}, ()                                       # GATES {npc: (first stage it works in, x, y)}
    TITLE = AIM = ""
    LABEL, MORE, ANSWERS = {}, {}, {}                                       # menu words of the npcs; further texts; {message: answers}

    @classmethod
    def texts(cls):
        t = {1: cls.TITLE, 2: cls.AIM, 3: "%d minutes" % (cls.LIMIT // 60), 30: GOLD % "Dungeon Time Limit: ", 31: GOLD % "Dungeon closes in: ", 32: GOLD % "Dungeon starts in: ",
             900: "[message] The way is open.", 1300: "<effectui>2026,1,4000,1@<effectsound>22,1003,25,4", 2000: "<effectui>2023,1,3000,1@<sound>0,3004", 3000: "<effectui>2019,1,3000,1@<sound>1,3004",
             NOT_YET: "Nothing happens.\nThere is still something left to do before this.", LATER: "I will come back later.", ASK_LEAVE: "Do you want to leave this place?", LEAVE: "Yes, take me back."}
        for n, s in enumerate(cls.STAGES):
            t[10 + n] = s.goal
            if s.say: t[100 + n] = "[message] " + s.say
        return {**t, **cls.LABEL, **cls.MORE}

    @classmethod
    def asks(cls): return {NOT_YET: (LATER,), ASK_LEAVE: (LEAVE, LATER), **cls.ANSWERS}

    def __init__(self, run): super().__init__(run); self.n, self.won, self.over = -1, False, False

    # ---- events
    def can_enter(self, *a):
        if self.over: return 0
        self.enter(self.MAP, *self.ENTRY); return 1

    def on_create(self, *a): self.timer(2, 10); self.prepare()
    def prepare(self): pass
    def ring(self, t): pass                                                 # clocks 3.. of a single dungeon

    def on_timer(self, t, *a):
        if t == 2: self.timer(0, self.LIMIT); self.notice(2000); self.begin(0)
        elif t == 0: self.end(False)
        elif t == 1: self.close()
        elif not self.over or t > 10: self.ring(t)

    def begin(self, n):
        self.n = n; s = self.STAGES[n]; self.mission_start(10 + n); self.set_count(0, n + 1)
        if s.say: self.notice(100 + n)
        for g in s.groups: self.spawn_group(g)
        for a in s.spawn: self.spawn(*a)
        self.enter_stage(n)

    def enter_stage(self, n): pass
    def left_stage(self, n): pass

    def finish(self):
        s = self.STAGES[self.n]; self.mission_done(10 + self.n)
        for b in s.open: self.brick_open(b)
        if s.open: self.notice(900)
        self.left_stage(self.n)
        if self.n + 1 < len(self.STAGES): self.begin(self.n + 1)
        else: self.end(True)

    def end(self, won):
        if self.over: return
        self.over, self.won = True, won; self.stop_timer(0)
        for t in range(3, 8): self.stop_timer(t)
        if won: self.notice(1300); self.exp_party(self.EXP); self.timer(1, 120); self.reward()
        else: self.mission_fail(10 + self.n); self.notice(3000); self.remove_all(); self.timer(1, 30)

    def reward(self): pass

    def on_kill_monster(self, idx, *a):
        if 0 <= self.n and not self.over and not self.monsters_left() and not self.STAGES[self.n].use: self.finish()

    def on_npc_click(self, i, *a):
        if i in self.EXITS: self.dialog(ASK_LEAVE); return
        if self.n < 0: self.dialog(NOT_YET); return
        s = self.STAGES[self.n]
        if i == s.use and not self.over: self.dialog(NOT_YET) if self.monsters_left() and not s.free else self.used(i); return
        if i in self.GATES:
            first, x, y = self.GATES[i]
            if self.n >= first: self.go(x, y)
            else: self.dialog(NOT_YET)
            return
        self.touched(i)

    def go(self, x, y): self.run.where = (x, y); self.move(x, y)
    def used(self, i): self.finish(); i in self.GATES and self.go(*self.GATES[i][1:])
    def touched(self, i): self.dialog(NOT_YET)

    def on_npc_answer(self, i, answer, *a):
        if answer == LEAVE and i in self.EXITS: self.expel()
        elif answer != LATER: self.answered(i, answer)

    def answered(self, i, answer): pass


class Favnil(Staged):
    MAP, ENTRY, LIMIT, EXP, TITLE, AIM = 176, (400, 178), 3000, 3000000, "Favnil's Nest", "Find a way into the nest and defeat\nthe dragon Favnil."
    EXITS = (5279, 5276); GATES = {5268: (3, 124, 69), 5270: (5, 124, 437), 5271: (5, 264, 226), 5272: (7, 210, 274), 5269: (7, 209, 238)}
    STAGES = (Stage("Pull the starting lever.", use=5267, open=(101,)),
              Stage("Defeat the creatures on the way.", groups=(1, 2, 3, 4), open=(102,)),
              Stage("Defeat the Lizard King.", spawn=((5159, 275, 247),), open=(111,), say="The Lizard King blocks the way to the magic stones."),
              Stage("North cave: kill the tamed creatures.", groups=(5, 6, 7), open=(106,), say="The northern magic stone begins to glow."),
              Stage("North cave: kill Captain Desayer.", spawn=((5160, 62, 90),), open=(107, 114, 113), say="Captain Desayer: Who let you in here?"),
              Stage("South cave: kill the fire creatures.", groups=(8, 9, 10), open=(104,), say="The southern magic stone begins to glow."),
              Stage("South cave: kill Heinous Atar.", spawn=((5161, 62, 418),), open=(105, 115, 103, 108, 112), say="Atar: You will burn like all the others!"),
              Stage("Speak to Ryder Quartermain.", use=5277, say="All magic stones lead to the central hall now."),
              Stage("Wake and defeat Favnil.", use=5278, open=(110,)))
    LABEL = {7000: "Pull the lever.", 7001: "Touch the magic stone.", 7002: "Touch the magic stone.", 7003: "Touch the magic stone.", 7004: "Touch the magic stone.", 7005: "Touch the magic stone.", 7006: "Converse.",
             7007: "Converse.", 7008: "Touch the magic stone.", 15530: "Converse."}
    MORE = {10100: "Ryder Quartermain:\nSo you made it through both caves. Favnil sleeps\nbehind this hall, and the old stone in there is\nall that keeps the beast asleep.\nOnce you touch it there is no way back.", 10101: "We are ready.",
            14200: "The stone is warm, and something breathes\nbelow it. Whom do you want to wake?", 14201: "Favnil (Lv. 185)", 14202: "Favnil in rage (Lv. 195)",
            200: "[message] The ground trembles. Favnil has awoken!", 14300: "Favnil is awake. The stone is cold now."}
    ANSWERS = {10100: (10101, LATER), 14200: (14201, 14202, LATER), 14300: (LATER,)}

    def used(self, i):
        if i == 5277: self.dialog(10100)
        elif i == 5278: self.dialog(14300 if self.get(1) else 14200)
        else: super().used(i)

    def touched(self, i): self.dialog(10100 if i == 5277 else NOT_YET)

    def answered(self, i, answer):
        if i == 5277 and answer == 10101 and self.n == 7: self.finish()
        elif i == 5278 and answer in (14201, 14202) and self.n == 8 and not self.get(1): self.put(1, 1); self.notice(200); self.spawn(5162 if answer == 14201 else 5163, 140, 247)

    def on_kill_monster(self, idx, *a):
        if idx in (5162, 5163) and self.n == 8: self.finish()
        else: super().on_kill_monster(idx, *a)


class Python(Staged):
    MAP, ENTRY, LIMIT, EXP, TITLE, AIM = 177, (467, 143), 3600, 800000, "Python Donjon", "Free the prisoners and defeat Deux Marble,\nthe lord of the castle."
    EXITS = (5279, 5241); CELLS = {5253: 117, 5254: 118, 5255: 119, 5256: 110, 5257: 111, 5258: 112, 5259: 113, 5260: 114}; ROOMS = {5242: (105, 2), 5243: (106, 4), 5244: (107, 6), 5245: (108, 8)}
    GATES = {5239: (2, 375, 199), 5262: (2, 377, 160), 5246: (3, 375, 330), 5261: (3, 375, 294), 5274: (4, 381, 128), 5238: (4, 216, 128), 5247: (5, 105, 207), 5248: (6, 215, 255), 5249: (7, 253, 376),
             5250: (9, 109, 375), 5251: (10, 381, 128), 5237: (10, 352, 127), 5240: (10, 282, 128)}
    STAGES = (Stage("Defeat the gatekeepers and the guards.", groups=(10, 14), open=(102, 103)),
              Stage("Defeat the guards behind the stairs.", groups=(15,), open=(104,)),
              Stage("Defeat the escort in the four lounges.", use=0, say="The door to the escort lounge is open."),
              Stage("Defeat Gersmark in the practice room.", groups=(16,), spawn=((5127, 374, 353),), open=(109, 121), say="Gersmark: Is there anyone left for me to train with?"),
              Stage("Break through the first passage.", groups=(11,), say="The gate of the underground prison in the great hall is open."),
              Stage("Break through the second passage.", groups=(12,)),
              Stage("Break through the third passage.", groups=(13,)),
              Stage("Defeat the wardens at the cells.", groups=(17,), open=tuple(CELLS.values())),
              Stage("Free the eight prisoners.", use=0),
              Stage("Defeat Victor Gordon.", spawn=((5132, 103, 378),), open=(115, 120), say="Victor Gordon: My instruments have been waiting for you!"),
              Stage("Defeat Deux Marble.", use=0, say="The door to the lord of the castle is open."))
    LABEL = {15100: "Open the door.", 15110: "Open the gate.", 15120: "Open the door.", 15130: "Open the door.", 15140: "Converse.", 15200: "Use the keyhole.", 15210: "Use the keyhole.", 15220: "Use the keyhole.", 15230: "Use the keyhole.",
             15240: "Open the door.", 15300: "Open the door.", 15310: "Open the door.", 15320: "Open the door.", 15400: "Open the door.", 15410: "Touch the stone.", 15430: "Touch the stone.", 15440: "Free the prisoner.", 15450: "Free the prisoner.",
             15460: "Free the prisoner.", 15470: "Free the prisoner.", 15480: "Free the prisoner.", 15490: "Free the prisoner.", 15500: "Free the prisoner.", 15510: "Open the door.", 15520: "Open the door.", 15530: "Converse."}
    MORE = {200: "[message] Prisoner: Thank you! I had given up all hope.", 210: "[message] The escort storms out of the lounge!", 220: "[message] Deux Marble: You have caused enough trouble in my house!"}

    def on_npc_click(self, i, *a):
        if i in self.ROOMS and self.n == 2:
            door, group = self.ROOMS[i]
            if not self.get(door): self.put(door, 1); self.add(1, 1); self.notice(210); self.brick_open(door); self.spawn_group(group); self.add(4, 1); self.hidden_timer(3 + self.get(1), 25); self.put(40 + self.get(1), group + 1)
        elif i in self.CELLS and self.n == 8:
            if not self.get(i): self.put(i, 1); self.notice(200); self.add(2, 1); self.set_count(1, self.get(2))
            if self.get(2) == len(self.CELLS): self.finish()
        elif i == 5237 and self.n == 10 and not self.over:
            if not self.get(3): self.put(3, 1); self.notice(220); self.spawn(5110 if self.level() <= 130 else 5111, 318, 128)
            self.go(352, 127)
        elif i == 5240 and not self.won: self.dialog(NOT_YET)
        else: super().on_npc_click(i, *a)

    def prepare(self): self.hidden_timer(8, 10)

    def enter_stage(self, n):
        if n == 2: self.hidden_timer(3, 5)

    def ring(self, t):                                                      # 8: the gate of the hall; 3: the escort in the corridor; 4 ..: the second half of a lounge comes 25 s later
        if t == 8: self.brick_open(101); return
        if self.n != 2: return
        if t == 3: self.spawn_group(1)
        else: self.spawn_group(self.get(37 + t)); self.sub(4, 1)

    def on_kill_monster(self, idx, *a):
        if self.n == 2: self.get(1) == len(self.ROOMS) and not self.get(4) and not self.monsters_left() and self.finish()
        elif self.n == 10: idx in (5110, 5111) and self.finish()
        elif self.n != 8: super().on_kill_monster(idx, *a)


class Elleghos(Staged):
    MAP, ENTRY, LIMIT, EXP, TITLE, AIM = 180, (404, 136), 2700, 2000000, "Elleghos", "Break the spell of the four sisters."
    EXITS = (5279, 5265); TRIOS = tuple(range(5, 14))
    STAGES = (Stage("Pull the starting lever.", use=5263, open=(101,)),
              Stage("Defeat the garrison of Elleghos.", groups=(1, 2, 3, 4), say="The garrison has heard you."),
              Stage("Pull the lever of the middle gate.", use=5275, open=(102,)),
              Stage("Defeat your own shadows.", open=(103,), say="Shadows take the shape of those who enter."),
              Stage("Defeat the possessed warriors.", groups=(14, 15, 16, 17), say="The hallway leads into the waiting room."),
              Stage("Speak to Indra and defeat a sister.", use=5264, open=(301,), say="Only the chamber of the sisters is left."))
    LABEL = {5: "Pull the lever.", 6: "Converse.", 15530: "Converse."}
    MORE = {20000: "Explorer Indra:\nFour sisters rule this place, and only one of\nthem can be called at a time.\nWhose name shall I read from the stone?", 20001: "Ilias (Lv. 150)", 20002: "Irias (Lv. 165)", 20003: "Sellias (Lv. 180)", 20004: "Mellias (Lv. 195)",
            20010: "Explorer Indra:\nShe is here! Do not turn your back on her.", 200: "[message] A sister of Elleghos has appeared!", 210: "[message] The sister calls her shadows!", 220: "[message] You will be taken further in a moment."}
    ANSWERS = {20000: (20001, 20002, 20003, 20004, LATER), 20010: (LATER,)}

    def trio(self): self.spawn_group(random.choice(self.TRIOS)); self.add(1, 1)

    def enter_stage(self, n):
        if n == 3: self.trio()
        if n == 4: self.notice(220); self.hidden_timer(3, 8)
        if n == 5: self.notice(220); self.hidden_timer(4, 8)

    def ring(self, t):
        if t in (3, 4): x, y = (81, 431) if t == 3 else (361, 407); self.run.where = (x, y); self.move_party(x, y)
        elif t == 5 and self.get(2): self.notice(210); self.spawn_group(29 + self.get(2))

    def on_kill_monster(self, idx, *a):
        if self.n == 3 and not self.monsters_left() and self.get(1) < 3: self.trio()
        elif self.n == 5: idx in (3749, 3750, 3751, 3752) and self.finish()
        else: super().on_kill_monster(idx, *a)

    def used(self, i): self.dialog(20010 if self.get(2) else 20000) if i == 5264 else super().used(i)

    def on_npc_click(self, i, *a): self.dialog(20010) if i == 5264 and self.get(2) else super().on_npc_click(i, *a)

    def answered(self, i, answer):
        k = answer - 20000
        if i == 5264 and 1 <= k <= 4 and self.n == 5 and not self.get(2): self.put(2, k); self.notice(200); self.spawn_group(17 + k); self.spawn_group(20 + 2 * k); self.hidden_timer(5, 90)


SIGNS = ("tear", "scale", "horn", "claw")
ORDERS = [(a, b, c, d) for a in range(4) for b in range(4) for c in range(4) for d in range(4) if len({a, b, c, d}) == 4]


class Dravice(Staged):
    MAP, ENTRY, LIMIT, EXP, TITLE, AIM = 181, (361, 372), 3600, 3000000, "Dravice Secret Passageway", "Find the way through the secret passage\nbelow Dravice."
    EXITS = (5291,); CHESTS = (5298, 5299, 5300, 5301); HOLES = (5286, 5287, 5288, 5289)
    GATES = {5281: (3, 264, 350), 5283: (4, 168, 307), 5282: (4, 316, 289), 5284: (6, 260, 248), 5290: (7, 316, 180), 5293: (8, 343, 112)}
    STAGES = (Stage("Examine the strange Maneuver.", use=5280, say="There is something standing in the dark ..."),
              Stage("Defeat the Maneuver.", spawn=((7415, 358, 344),), open=(103, 104)),
              Stage("Defeat the scouts and guards.", groups=(139, 140), say="Dravice Guard: Intruders! Sound the alarm!"),
              Stage("Break the stone thrower and its crew.", groups=(133,), open=(117,), say="Something big blocks the western tunnel."),
              Stage("Defeat the guards of the dragon hall.", groups=(1, 2, 3, 4), spawn=((7412, 229, 290),)),
              Stage("Solve the Dragon Statue's riddle.", use=0, say="The eyes of the Dragon Statue begin to glow."),
              Stage("Find the rusty door in the maze.", use=5290, free=True, say="A wall has moved. Behind it lies a maze."),
              Stage("Defeat the guardian behind the wall.", use=5292, open=(304,)),
              Stage("Pass the test of will.", use=5294, say="The Door of Will has opened."))
    LABEL = {10001: "Examine.", 10002: "Open the passage.", 10003: "Open the door.", 10004: "Open the passage.", 10005: "Open the passage.", 10006: "Read the writing.", 10007: "Reach into the hole.", 10008: "Reach into the hole.",
             10009: "Reach into the hole.", 10010: "Reach into the hole.", 10011: "Open the door.", 10012: "Converse.", 10013: "Break through the wall.", 10014: "Open the door.", 10015: "Touch the orb.", 10016: "Open the chest."}
    MORE = {**{20000 + k: "The writing on the statue says:\n" + GOLD % ("First the %s, then the %s," % tuple(SIGNS[x] for x in o[:2])) + "\n" + GOLD % ("then the %s, and the %s at last." % tuple(SIGNS[x] for x in o[2:])) for k, o in enumerate(ORDERS)},
            **{20100 + k: "A %s is carved above this hole.\nDo you want to reach into it?" % s for k, s in enumerate(SIGNS)}, 20110: "Reach into it.", 200: "[message] Something clicks inside the wall.", 210: "[message] That was the wrong hole. The guards are coming!",
            220: "[message] The guardian of the passage awakes!", 230: "[message] Dark hands reach out of the floor!", 240: "[message] The orb tests your will!", 250: "[message] The chest is empty.", 20200: "The writing does not make sense yet.", 20210: "The chest is locked by a seal. It will only open\nonce the test of will has been passed."}
    ANSWERS = {**{20000 + k: (LATER,) for k in range(24)}, **{20100 + k: (20110, LATER) for k in range(4)}, 20200: (LATER,), 20210: (LATER,)}

    def prepare(self):
        for i in range(7420, 7425): self.remove(i)                          # they belong to the test of will
        self.brick_open(101); self.order = random.randrange(24); self.signs = random.sample(range(4), 4)

    def enter_stage(self, n):
        if n == 1: self.brick_destroy(102)
        if n == 5:
            for k in range(4): self.brick_create(118 + 4 * k + k); self.brick_create(134 + 4 * self.signs[k] + k)
        if n == 6: self.maze()

    def maze(self):
        """Walls between the 8 x 8 rooms: every room can be reached in exactly one way, then a few walls less"""
        walls = {}
        for uid in range(184, 304):
            b = self.placed(uid)
            if not b: continue
            x, y = b[2], b[3]                                               # rooms are 8 x 8 tiles, the first one has its middle at (308, 196)
            if abs(x % 8 - 4) < 1: a = round((x - 308) / 8), round((y - 200) / 8); c = a[0], a[1] + 1
            else: a = round((x - 312) / 8), round((y - 196) / 8); c = a[0] + 1, a[1]
            if max(*a, *c) < 8 and min(*a, *c) >= 0: walls[uid] = (a, c)
        seen, way, todo = {(0, 7)}, set(), [(0, 7)]
        while todo:
            r = todo[-1]; nx = [(u, c if a == r else a) for u, (a, c) in walls.items() if r in (a, c) and (c if a == r else a) not in seen]
            if not nx: todo.pop(); continue
            u, q = random.choice(nx); seen.add(q); way.add(u); todo.append(q)
        for u in walls:
            if u not in way and random.random() > 0.15: self.brick_create(u)
        for g in random.sample(range(5, 69), 22): self.spawn_group(g)
        for g in random.sample(range(69, 133), 6): self.spawn_group(g)

    def placed(self, uid):
        from ..instances import placed_bricks
        return placed_bricks(self.MAP).get(uid)

    def left_stage(self, n):
        if n == 6: self.remove_all()

    def used(self, i):
        if i == 5292:
            if not self.get(2):
                self.put(2, 1); self.notice(220)
                for b in (151, 306, 305): self.brick_destroy(b)
                self.spawn(random.choice((7416, 7418)), 233, 152); self.spawn_group(134); self.hidden_timer(3, 60); self.hidden_timer(4, 120)
            self.go(246, 152)
        elif i == 5294:
            if not self.get(3):
                self.put(3, 1); self.notice(240); self.spawn(7419, 343, 96)
                for a in ((7420, 350, 87), (7421, 338, 85), (7422, 332, 98), (7423, 352, 101), (7424, 342, 106)): self.spawn(*a)
        else: super().used(i)

    def ring(self, t):
        if t in (3, 4) and self.n == 7: self.notice(230); self.spawn_group(134 + t)

    def on_kill_monster(self, idx, *a):
        if self.n == 7: idx in (7416, 7418) and (self.remove(7417), self.finish())
        elif self.n == 8: self.get(3) and not self.monsters_left() and self.finish()
        elif self.n != 5: super().on_kill_monster(idx, *a)

    def on_npc_click(self, i, *a):
        if i == 5285: self.dialog(20000 + self.order if self.n == 5 else 20200)
        elif i in self.HOLES and self.n == 5: self.dialog(20100 + self.signs[self.HOLES.index(i)])
        elif i in self.CHESTS:
            if not self.won: self.dialog(20210)
            elif self.get(i): self.notice(250)
            else: self.put(i, 1); self.drop_set(3133 + self.random(5))
        elif i == 5294 and self.won: self.go(236, 146)
        elif i == 5292 and self.n == 7 and self.get(2): self.go(246, 152)
        else: super().on_npc_click(i, *a)

    def answered(self, i, answer):
        if i not in self.HOLES or answer != 20110 or self.n != 5: return
        if self.signs[self.HOLES.index(i)] != ORDERS[self.order][self.get(1)]: self.put(1, 0); self.notice(210); self.spawn_group(1 + self.random(4)); return
        self.add(1, 1); self.notice(200)
        if self.get(1) == 4: self.finish()


class Umbar(Staged):
    MAP, ENTRY, LIMIT, EXP, TITLE, AIM = 190, (41, 372), 1800, 2000000, "Umbar's Counterattack", "Protect Capelia from Umbar's creatures."
    STAGES = (Stage("Speak to Capelia.", use=5344), Stage("Defeat the Hungry Bereths.", groups=(1,), say="Capelia: They are coming! Stay close to me!"),
              Stage("Defeat the Famished Bereths.", groups=(2,), say="Capelia: There are more of them behind the houses!"), Stage("Defeat Destroyer Umbar.", groups=(3,), say="Umbar: This village will burn, and you with it!"))
    LABEL = {10000: "Converse."}
    MORE = {11000: "Capelia:\nUmbar has found out who gave you his secrets.\nHis creatures are on their way to this village.\nWill you stand by me?", 11001: "We will protect you.", 20000: "Capelia:\nThis is no time to talk. Watch out!", 30000: "Capelia:\nIt is over, and I am still alive. I will never\nforget this. Shall I show you the way back?"}
    ANSWERS = {11000: (11001, LATER), 20000: (LATER,), 30000: (LEAVE, LATER)}

    def on_npc_click(self, i, *a): self.dialog(30000 if self.over else 11000 if self.n == 0 else 20000 if self.n > 0 else NOT_YET)

    def on_npc_answer(self, i, answer, *a):
        if answer == 11001 and self.n == 0: self.finish()
        elif answer == LEAVE and self.over: self.expel()


class Infinite(Staged):
    """Four halls behind four gates, the last one is the arena at the southern end"""
    ENTRY, LIMIT, AIM = (240, 160), 1800, "Fight your way through four waves\nto the far end."
    EXITS = (5356,); LABEL = {10001: "Converse.", 10011: "Converse."}
    MORE = {11000: "Hapi:\nFour gates, four waves, and each one is worse\nthan the last. Nobody has asked for their money\nback so far. Shall I open the first gate?", 11001: "Open it!"}
    ANSWERS = {11000: (11001, LATER)}
    STAGES = (Stage("Speak to Hapi.", use=5355, open=(101,)), Stage("Defeat the first wave.", groups=(1,), open=(102,), say="The first wave has begun!"), Stage("Defeat the second wave.", groups=(2,), open=(103,), say="The second wave has begun!"),
              Stage("Defeat the third wave.", groups=(3,), open=(104,), say="The third wave has begun!"), Stage("Defeat the last wave.", groups=(4,), say="The last wave has begun!"))

    def used(self, i): self.dialog(11000)

    def answered(self, i, answer):
        if answer == 11001 and self.n == 0: self.finish()


class Battlefield(Infinite): MAP, EXP, TITLE = 534, 2000000, "Battlefield [Infinite Battle 2]"
class Fight(Infinite): MAP, EXP, TITLE = 535, 5000000, "Fight [Infinite Fight 2]"


class IceCastle(Staged):
    """The Ice Castle of Hoarfrost Vale, eight ranks of one raid.  It was built for four groups that start in its four corners; here a group starts in
    a corner drawn by lot, fights through that half of the castle and meets Karke in the middle.  Creature n of a rank is BASE + n."""
    RANK, BASE, STONE, KEY = "", 6500, 5172, 0                                      # STONE: the rank's first lever; the others follow
    LIMIT, AIM = 4500, "Fight your way to the heart of the castle\nand defeat Karke."
    WAYS = (((46, 195), 101, (1, 2), 105, (13, 14), 109, (25, 26), 113, 0), ((466, 195), 102, (4, 5), 106, (16, 17), 110, (28, 29), 114, 0),      # entry, doors and groups of the outer rooms, half
            ((45, 298), 103, (7, 8), 107, (19, 20), 111, (31, 32), 115, 1), ((465, 303), 104, (10, 11), 108, (22, 23), 112, (34, 35), 116, 1))
    HALVES = (dict(hall=(37, 38, 39), doors=(117, 118), west=((47, 48, 49), 121, (67, 68, 69), 0), east=((57, 58, 59), 122, (77, 78, 79), 1), main=2, gate=(129, 125), boss=(87, 88, 89), out=127),
              dict(hall=(42, 43, 44), doors=(119, 120), west=((52, 53, 54), 123, (72, 73, 74), 3), east=((62, 63, 64), 124, (82, 83, 84), 4), main=5, gate=(130, 126), boss=(92, 93, 94), out=128))

    @classmethod
    def way(cls, k):
        _, first, wolves, d1, fairies, d2, aril, d3, half = cls.WAYS[k]; h = cls.HALVES[half]; st = cls.STONE
        return (Stage("Defeat the wolves in the guard rooms.", groups=wolves, open=(d1,), say="Karke: More fools who walk into my castle. Wolves, tear them apart!"), Stage("Defeat the winter fairies.", groups=fairies, open=(d2,)),
                Stage("Defeat Aril.", groups=aril, open=(d3,), say="Aril: Nobody passes the outer wall!"), Stage("Clear the great hall.", groups=h["hall"], open=h["doors"]),
                Stage("Clear the west corridor.", groups=h["west"][0], open=(h["west"][1],)), Stage("Clear the west tower and pull its lever.", groups=h["west"][2], use=st + h["west"][3]),
                Stage("Clear the east corridor.", groups=h["east"][0], open=(h["east"][1],)), Stage("Clear the east tower and pull its lever.", groups=h["east"][2], use=st + h["east"][3]),
                Stage("Pull the lever in the great hall.", use=st + h["main"], open=h["gate"], say="Both towers are yours. The lever in the great hall can be moved now."),
                Stage("Defeat Qusil.", groups=h["boss"], open=(h["out"],), say="Qusil: You will never see my master!"),
                Stage("Touch the statue in the castle's heart.", use=st + 6, say="The way to the heart of the castle is open."),
                Stage("Defeat Karke.", spawn=((cls.BASE + 67, 240, 254),) + tuple((cls.BASE + n, x, y) for n, x, y in ((50, 228, 250), (50, 228, 272), (57, 250, 244), (57, 262, 280), (56, 236, 284), (56, 270, 254))), say="Karke: Enough! I will freeze you with my own hands!"))

    @classmethod
    def texts(cls): return {**super().texts(), 93: "[message] You need a Castle Key [%s]." % cls.RANK}

    def can_enter(self, *a):
        """The key opens the castle once; whoever paid may come back as long as it is open"""
        if self.over: return 0
        if not self.admitted():
            if not self.has_item(self.KEY): self.notice_to(93); return 0
            self.take(self.KEY); self.admit()
        return super().can_enter(*a)

    def on_npc_click(self, i, *a):
        if i == self.STONE + 6 and self.over: self.dialog(ASK_LEAVE)
        else: super().on_npc_click(i, *a)

    def end(self, won): self.EXITS = (self.STONE + 6,); super().end(won)

    def __init__(self, run):
        from ..gamedata import data
        super().__init__(run); k = random.randrange(4); self.EXP = 10 * data().monsters[self.BASE + 67]["exp"]; self.ENTRY, self.DOORS = self.WAYS[k][0], [self.WAYS[k][1]]; self.STAGES = self.way(k)
        half = self.WAYS[k][-1]; self.walls = {b for s in self.STAGES for b in s.open} | {self.WAYS[k][1], self.WAYS[k ^ 1][7]}         # the last one shuts the other group's wing

    def prepare(self):
        for b in self.walls: self.brick_create(b)

    def enter_stage(self, n):
        if n == 0: self.brick_open(self.DOORS[0])

    def reward(self):
        for k in range(6): self.spawn(self.BASE + 73 + k, 232 + 6 * k, 290)


def castle(m, k, rank):
    base = 6500 + 100 * k; stone = 5172 + 8 * k; c = type("IceCastle" + rank, (IceCastle,), dict(MAP=m, BASE=base, STONE=stone, RANK=rank, KEY=7226 if not k else 6732 + k, TITLE="Ice Castle [%s]" % rank))
    c.STAGES = c.way(0); c.LABEL = {**{n: "Pull the lever." for n in (10001, 10006, 10011, 10015, 10020, 10025)}, 10029: "Touch the statue."}; return c


CASTLES = tuple(castle(167 + k, k, r) for k, r in enumerate(("Core", "Fear", "Baron", "Earl", "Duke", "Arc", "Doom", "Hell")))
ALL = {c.MAP: c for c in CASTLES + (Favnil, Python, Elleghos, Dravice, Umbar, Battlefield, Fight)}

# creatures A11 gives no groups for: {map: {group: [(monster, how many, x0, y0, x1, y1)]}}; tools/port_dungeons.py puts them on free ground
GROUPS = {
    177: {14: [(5129, 7, 396, 92, 414, 112), (5129, 7, 396, 145, 414, 164)], 15: [(5130, 6, 368, 86, 386, 118), (5130, 6, 368, 136, 386, 166)], 16: [(5124, 2, 348, 346, 402, 358), (5125, 2, 348, 346, 402, 358), (5126, 2, 348, 346, 402, 358)],
          17: [(5131, 14, 136, 371, 236, 380)]},                            # 1 .. 13 are A11's: the escort's ambushes, the gatekeepers and the three passages of the prison
    190: {1: [(7564, 3, 32, 384, 54, 410)], 2: [(7565, 3, 32, 345, 54, 365)], 3: [(7566, 1, 38, 392, 48, 402)]},
    534: {1: [(8326, 4, 232, 200, 248, 244), (8327, 4, 232, 200, 248, 244), (8328, 4, 232, 200, 248, 244), (8329, 4, 232, 200, 248, 244), (8330, 1, 236, 238, 244, 244)],
          2: [(8331, 4, 232, 256, 248, 305), (8332, 4, 232, 256, 248, 305), (8333, 4, 232, 256, 248, 305), (8334, 4, 232, 256, 248, 305), (8335, 1, 236, 298, 244, 305)],
          3: [(i, 3, 232, 318, 248, 360) for i in range(8336, 8342)] + [(8342, 1, 236, 354, 244, 360)], 4: [(i, 3, 215, 380, 265, 420) for i in range(8343, 8349)] + [(8349, 1, 234, 400, 246, 410)]},
    535: {1: [(8302, 5, 232, 200, 248, 244), (8304, 5, 232, 200, 248, 244), (8305, 5, 232, 200, 248, 244), (8307, 3, 234, 236, 246, 244)], 2: [(8306, 8, 232, 256, 248, 305), (8308, 8, 232, 256, 248, 305), (8301, 1, 236, 298, 244, 305)],
          3: [(8309, 8, 232, 318, 248, 360), (8310, 8, 232, 318, 248, 360), (8312, 1, 236, 352, 244, 360)], 4: [(8311, 10, 215, 380, 265, 420), (8309, 8, 215, 380, 265, 420), (8313, 1, 234, 400, 246, 410)]}}
# {map: (least level, where it lets people out, alone)}: the place in front of the entrance
DOORS = {176: (165, (18, 419, 76), 0), 177: (105, (19, 468, 255), 0), 180: (140, (47, 391, 370), 0), 181: (160, (158, 331, 436), 0), 190: (150, (63, 51, 360), 1), 534: (150, (63, 55, 384), 0), 535: (170, (63, 55, 384), 0),
         167: (176, (166, 229, 164), 0), 168: (21, (166, 136, 279), 0), 169: (71, (166, 150, 376), 0), 170: (91, (166, 266, 175), 0), 171: (111, (166, 365, 321), 0), 172: (131, (166, 216, 417), 0),
         173: (151, (166, 316, 229), 0), 174: (166, (166, 288, 395), 0)}
HIGHEST = {168: 70, 169: 90, 170: 110, 171: 130, 172: 150, 173: 165}        # what the commanders of the Ice Castles say
