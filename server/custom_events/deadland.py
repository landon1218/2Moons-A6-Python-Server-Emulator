"""The Deadlands under attack: the event of the original game in the Deadlands (map 63), after the script of the A11 server (ScriptProcess.dll,
class Map_63).  Three times a day the Army of Destruction takes the place of the monsters there.  300 of its soldiers have to fall within half an
hour; then Antria hands out the Token of Destruction, the only way into Umbar's Hangout, for another half hour."""
import datetime, math, time

from dkserver import customevents as CE
from dkserver import instances as IN
from dkserver import items as I
from dkserver import variants as VR
from dkserver.gamedata import data

MAP, ANTRIA, TOKEN = 63, 3911, 6236
TOWNS = (0, 7, 45, 46, 47, 150)                                   # who else hears of it: the original's maps, and Ardeca
SAVNOCK = IN.STANDINS[3990]
GOAL, STEPS = 300, {50: 410, 100: 420, 150: 430, 200: 440, 250: 450, 300: 460}          # soldiers down -> message
LEFT = ((1200, 1300), (600, 1400), (60, 1500))                    # seconds left of the fight -> message
REST, WARNING, FIGHT, WON, REWARD = "rest", "warning", "fight", "won", "reward"

# soldiers and where they stand, as in the original (3990 is the Shadow Akris on this server: another Savnock takes its place)
ARMY = {
    3986: """320,101 320,122 357,101 375,43 359,34 380,25 462,137 479,113 457,65 491,99 393,131 395,123 436,37 434,25 392,57 397,83 109,41 114,47 167,42 159,45
        180,61 208,44 263,66 181,148 176,155 201,154 171,173 176,182 233,168 235,195 226,200 345,182 359,238 364,208 279,179 303,239 265,108 433,84 453,138
        457,112 272,112 329,172 315,176 375,225 278,227""",
    3987: """51,470 142,467 150,486 39,285 86,272 137,264 152,285 177,317 195,305 185,300 147,318 170,402 283,443 301,445 313,408 315,424 317,459 424,446 40,437
        118,446 119,437 101,482 111,471 150,440 51,272 109,281 232,286 162,218 286,373 346,378 359,377 408,464 393,443 429,436 449,435 457,428 438,469 339,276
        348,286 388,314 420,359 456,359 486,362 485,319 422,302 438,297 427,276 389,360 325,352 153,347 80,337 452,157 446,141 468,155 490,116 494,77 477,69
        484,69 494,105 396,143 383,151 418,24 422,38 406,87 437,77 379,55 165,441 187,444 181,473 184,486 123,349 387,397 456,279 465,341 425,29 471,112
        461,74 295,350 461,92 462,100 359,40 380,35 357,87 333,111 335,182 369,205 369,237 291,41 249,45 472,87 269,403 252,419 123,401 86,446 83,409 92,322
        99,376""",
    3988: """141,488 139,449 149,290 191,304 287,449 294,438 313,417 330,415 331,431 403,467 428,466 290,344 293,308 288,303 115,433 106,467 85,276 297,341 235,279
        205,242 161,211 361,390 346,398 360,410 371,446 365,440 390,404 393,390 395,438 423,432 454,441 357,282 345,293 446,361 472,316 422,315 433,318
        475,281 470,295 465,371 437,373 391,353 382,318 360,339 365,18 361,21 463,157 447,157 481,62 488,124 494,121 491,81 466,145 457,148 463,114 467,81
        392,150 381,144 418,34 435,18 430,39 386,52 396,91 433,74 189,479 390,433 385,351 319,348 471,96 478,81 480,99 379,132 382,128 376,20 360,93 251,299
        259,295 430,336 434,345 367,332 318,355 412,359 387,321 204,246 344,176 371,212 367,243 339,215 328,214 339,239 326,237 280,41 287,39 252,40 258,44
        182,436 39,443 53,474""",
    3989: """292,452 333,420 323,454 420,450 437,462 362,385 345,389 357,403 345,445 453,422 452,458 457,454 338,282 354,277 386,279 388,284 416,369 477,356
        486,352 465,289 442,288 425,287 486,299 475,370 431,373 21,50 50,56 48,29 50,51 70,77 73,85 127,152 130,147 70,127 83,128 350,429 340,450 477,306
        451,282 470,344 104,125 100,128 128,111 131,117 98,92 100,98 126,88 158,100 163,106 322,428""",
    SAVNOCK: """456,331 487,286 275,81 275,189 120,43 152,41 80,55 300,64 216,63 119,64 29,56 52,35 33,38 66,81 168,153 180,174 228,138 229,190 200,196 328,180
        339,169 271,219 302,207 335,211 332,243 297,235 119,145 78,122 167,97 203,106 267,117 108,130 230,163 231,101 135,112 93,95 132,88 191,192 213,205
        211,158 307,203 262,60 221,66 169,66""",
    3991: """61,435 50,445 55,446 67,438 62,466 69,465 69,475 62,477 81,447 127,475 134,484 135,434 148,474 155,446 39,278 45,272 50,293 56,278 64,281 48,287
        93,292 99,272 88,288 104,276 78,283 130,272 132,284 137,269 150,267 138,287 190,311 179,308 183,295 180,322 184,327 167,341 152,328 160,332 135,334
        167,346 142,329 147,345 87,311 78,313 83,320 80,328 88,341 107,337 100,341 124,362 149,383 120,356 87,415 90,385 89,376 146,388 120,406 194,379
        195,371 106,435 101,441 109,446 94,476 94,470 110,483 144,432 134,445 102,285 146,269 190,318 167,409 267,394 235,415 241,410 287,383 351,374 320,406
        283,436 420,418 425,416 451,411 456,407 328,290 335,292 448,354 449,331 479,325 420,279 203,413 259,82 86,65 91,60 198,42 201,45 298,71 302,74 269,62
        207,99 228,63 263,87 163,62 126,63 132,67 24,34 31,29 213,151 227,168 193,200 208,205 231,129 309,173 282,221 299,200 239,108 175,454 183,452 172,434
        172,486 165,481 173,469 251,425 295,376 184,98 417,305 269,140 238,96 223,132 266,151 270,174""",
}


class Deadland(CE.Event):
    name = "The Deadlands under Attack"
    version = "1.0"
    description = ("Three times a day the Army of Destruction storms the Deadlands (level 145+). Defeat 300 of its soldiers within 30 minutes and "
                   "Antria there gives everybody a Token of Destruction, the ticket to Umbar's Hangout.")
    settings = {
        "hours": CE.text("Times", "07:00, 14:00, 23:00", "Clock of the server, with commas between them. The army comes five minutes after the first message."),
        "warning": CE.number("Warning (minutes)", 5, 1, 30),
        "minutes": CE.number("Time for the fight (minutes)", 30, 5, 120),
        "goal": CE.number("Soldiers to defeat", GOAL, 10, 460),
        "token_minutes": CE.number("Tokens are handed out for (minutes)", 30, 5, 240),
        "token_hours": CE.number("A token lasts (hours)", 24, 0, 720, "0 = for good"),
    }
    town = {"map": MAP, "square": (60, 400)}                      # where tools/event_sim.py puts its bots
    actions = {"now": "Start now (one minute)", "win": "End the fight: won", "lose": "End the fight: lost"}

    # ---------- course ----------
    def setup(self): self.phase, self.until, self.kills, self.aside, self.said, self.last = REST, 0.0, 0, [], set(), None

    def on_start(self): self.setup(); self.last = self.minute()

    def on_stop(self):
        self.phase = REST
        self.countdown(None, 0); self.army_leaves()

    @staticmethod
    def minute(): return datetime.datetime.now().replace(second=0, microsecond=0)

    def times(self):
        out = set()
        for t in self.cfg["hours"].replace(";", ",").split(","):
            h, _, m = t.strip().partition(":")
            if h.isdigit() and int(h) < 24 and (m or "0").isdigit() and int(m or 0) < 60: out.add((int(h), int(m or 0)))
        return sorted(out)

    def next_time(self):
        now = datetime.datetime.now()
        days = [now.replace(hour=h, minute=m, second=0, microsecond=0) + datetime.timedelta(days=d) for d in (0, 1) for h, m in self.times()]
        return min((d for d in days if d > now), default=None)

    def go(self, phase, seconds, clock=True):
        self.phase, self.until, self.said = phase, time.monotonic() + seconds, set()
        self.countdown(MAP if clock else None, seconds if clock else 0)

    def on_tick(self, now):
        left, minute = self.until - now, self.minute()
        if self.phase == REST:
            came, self.last = self.last != minute and (minute.hour, minute.minute) in self.times(), minute
            if came: self.warn(self.cfg["warning"] * 60)
        elif self.phase == WARNING:
            if left <= 60 and "minute" not in self.said and self.cfg["warning"] > 1: self.said.add("minute"); self.notice(MAP, 120, TOWNS + (MAP,))
            if left <= 0: self.attack()
        elif self.phase == FIGHT:
            code = next((c for s, c in reversed(LEFT) if left <= s < self.cfg["minutes"] * 60), None)
            if code and code not in self.said: self.said.add(code); self.notice(MAP, code, (MAP,))
            if left <= 0: self.lost()
        elif self.phase == WON:
            if left <= 0: self.army_leaves(); self.notice(MAP, 1600, (MAP,)); self.go(REWARD, max(1, self.rewards_until - now))
        elif self.phase == REWARD and left <= 0:
            self.notice(MAP, 1200, (MAP,)); self.go(REST, 0, False)

    def warn(self, seconds):
        self.go(WARNING, seconds)
        self.notice(MAP, 100 if seconds > 60 else 120, TOWNS + (MAP,))
        self.herald("{[Deadlands]} The Army of Destruction marches on {the Deadlands}! It will be there in {%d minute%s}." % (seconds // 60, "s" * (seconds > 60)))

    def attack(self):
        self.kills = 0
        self.monsters_leave()
        mp = self.world.map(MAP)
        for idx, spots in ARMY.items():
            for w in spots.split(): self.spawn(MAP, idx, *self.ground(*map(int, w.split(","))))
        self.go(FIGHT, self.cfg["minutes"] * 60)
        self.notice(MAP, 400, TOWNS + (MAP,))
        CE.log.info("deadland: %d soldiers on map %d", len(self.spawned), mp.id)

    @staticmethod
    def ground(x, y):
        """The middle of that tile, or of the nearest one that is not inside a rock."""
        g = CE.WK.grid(MAP)
        for r in range(8 if g.known else 0):
            for dx, dy in sorted(((a, b) for a in range(-r, r + 1) for b in range(-r, r + 1) if max(abs(a), abs(b)) == r), key=lambda d: math.hypot(*d)):
                if g.walkable(x + dx + 0.5, y + dy + 0.5): return x + dx + 0.5, y + dy + 0.5
        return x + 0.5, y + 0.5

    def won(self):
        """Ten more minutes with what is left of the army, and half an hour in which Antria has tokens."""
        self.rewards_until = time.monotonic() + self.cfg["token_minutes"] * 60
        self.go(WON, min(600, self.cfg["token_minutes"] * 60))
        self.notice(MAP, 700, (MAP,)); self.notice(MAP, 1000, (MAP,))
        self.herald("{[Deadlands]} The Army of Destruction is beaten! {Antria} in the Deadlands has a {Token of Destruction} for everybody "
                    "for the next {%d minutes}." % self.cfg["token_minutes"])

    def lost(self):
        self.army_leaves()
        self.notice(MAP, 600, (MAP,)); self.notice(MAP, 1100, (MAP,)); self.go(REST, 0, False)

    # ---------- the monsters of the map ----------
    def monsters_leave(self):
        """What lives there by itself makes room; it is back after the event."""
        mp, others = self.world.map(MAP), {o for l in self.world.events._mob_oids.values() for _m, o in l}
        mine = [m for m in mp.monsters.values() if m.respawn_s < 10 ** 8 and m.oid not in others]
        for m in mine: del mp.monsters[m.oid]
        self.aside += [(m.idx, m.sx, m.sy, m.respawn_s) for m in mine]
        self.world.despawn(MAP, [m.oid for m in mine])

    def army_leaves(self):
        from dkserver.world import Monster
        self.remove(self.spawned.values())
        mp, back, self.aside = self.world.map(MAP), self.aside, []
        for idx, x, y, wait in back:
            m = Monster(self.world.new_oid(), idx, MAP, x, y, wait, VR.roll(idx)); mp.monsters[m.oid] = m

    def on_monster_killed(self, mp, m, killer):
        if self.phase != FIGHT or m.oid not in self.spawned: return
        self.kills += 1
        code = {round(k * self.cfg["goal"] / GOAL): c for k, c in STEPS.items()}.get(self.kills)
        if code: self.notice(MAP, code, (MAP,))
        if self.kills >= self.cfg["goal"]: self.won()

    def foes(self, map_id): return [m for m in self.spawned.values() if not m.dead] if map_id == MAP and self.phase in (FIGHT, WON) else []

    # ---------- Antria ----------
    def on_npc_click(self, p, npc):
        if npc["idx"] != ANTRIA or p.ch["map"] != MAP: return False
        self.talk(p, npc, MAP, 12000 if self.phase in (WON, REWARD) else 10000)
        return True

    def on_npc_answer(self, p, npc, answer):
        if answer == 10001: return self.talk(p, npc, MAP, 11000)
        if answer != 12001 or self.phase not in (WON, REWARD): return
        if any(e[1]["i"] == TOKEN for e in p.ch["bag"]): return self.talk(p, npc, MAP, 15000)
        token = I.new_item(TOKEN)
        if self.cfg["token_hours"]: token["x"] = int(time.time() + self.cfg["token_hours"] * 3600)
        if not p.give_item(token, quiet_fail=True): self.notice_to(p, MAP, 110); return self.talk(p, npc, MAP, 800)
        CE.log.info("deadland: %s got a token", p.ch["name"])
        self.talk(p, npc, MAP, 13000)

    # ---------- the panel ----------
    def on_action(self, name):
        if name == "now":
            if self.phase != REST: return "It is under way."
            self.warn(60); return "The army comes in one minute."
        if self.phase != FIGHT: return "There is no fight."
        self.won() if name == "win" else self.lost()
        return "Done."

    def status(self):
        left = "%d:%02d" % divmod(max(0, int(self.until - time.monotonic())), 60)
        if self.phase == FIGHT: return "Fight: %d of %d soldiers down, %s left" % (self.kills, self.cfg["goal"], left)
        if self.phase != REST: return {WARNING: "The army is on its way", WON: "Won, the rest of the army is still there", REWARD: "Won, Antria has tokens"}[self.phase] + ", " + left
        t = self.next_time()
        return "Next attack: " + (t.strftime("%d %b %H:%M") if t else "never (no valid times)")
