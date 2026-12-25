"""In-game GM / test commands, typed in normal chat with a '.' prefix ('/' is taken by the client, '!' is shout = 0x50d0006).

  .help                     list commands
  .where                    map and position
  .tp <map> <x> <y>         teleport              !go <place>   teleport to a location.csv name (e.g. !go loa)
  .maps                     map ids with spawn files
  .spawn <monster> [n]      spawn monster(s) next to you (index or part of the name)
  .mob <name>               search monster.csv
  .kill [range]             kill every monster within range (default 10)
  .level <n>                set level n (up or down; reloads the character via Character Select)
  .exp <n>                  gain EXP
  .heal                     full HP/MP
  .god                      toggle: monsters deal no damage
  .rate <x>                 EXP multiplier for everyone
  .save                     save character now
  .names [what on|off]      what is shown over heads: level, rebirth, staff, rank ..  (namedisplay.py)
  .log [what on|off]        which lines the server writes: skills, world, inventory, quests, bots, economy, chat ..  (logswitch.py)
  .dcoin [n [char|@acct]]   show / add D-shop coins (self, a character, or every character of an account)
  .colosseum [royale | party | guild]   register for a match; without a word: who waits, which matches run; also:
             start (begin at once, bots fill up), next (ring the clock), end (call the match off), open | close, best (ranking)

Staff administration (role needed in brackets, see dkserver/roles.py):
  .who                      online players                                         [VGM]
  .kick <char> [reason]     disconnect a player                                    [VGM]
  .mute <char> [minutes]    block a player's chat and whispers (default 10 min)    [VGM]
  .unmute <char>                                                                   [VGM]
  .goto <char>              teleport to a player                                   [VGM]
  .summon <char>            teleport a player to you                               [OPR]
  .ban <char|@acct> [reason] / .unban <char|@acct>                                 [OPR]
  .notice <text>            scrolling banner to everyone                           [OPR]
  .announce [text]          the same; without text it opens the announcement window [OPR]
  .wipe [char]              empty a bag (yours without a name), online or not; equipment, stash, pet's bag and DIL stay
                            also .ci and .clearinventory                           [GM]
  .mail <char|all> [item:<id>[x<n>]] [dil:<n>] <text>   a letter from the staff  [GM]
  .role <char|@acct> <dev|gm|opr|vgm|none>   GM may hand out OPR/VGM, DEV any role [GM]
Players without a role cannot use commands; their '.' lines are normal chat.  Calls with admin=True (tools/gm.sh,
tools/gmto.sh, the control panel) skip the role check.
"""
import logging, math, random, struct, time
from .gamedata import data
from . import pcdata, roles

log = logging.getLogger("gm")

# Every command name handle() knows (role gating: roles.cmd_level).
ALL_CMDS = {"bots", "pet", "event", "events", "df", "deadfront", "dks", "colosseum", "colo", "siege", "help", "where", "tp", "go", "npc", "strip", "equipall",
            "maps", "mob", "spawn", "kill", "level", "exp", "heal", "hurt", "resync", "die", "god", "rate", "item",
            "items", "money", "dcoin", "dcoins", "drop", "dg", "dungeon", "rebirth", "shadowakris", "variant", "save",
            "learnall", "helpall", "who", "kick", "mute", "unmute", "goto", "summon", "ban", "unban", "notice", "announce", "role", "wipe", "ci", "clearinventory", "mail", "names", "log"}


def _say(sess, text):
    sess.sys_msg(text)


def _find_mon(q):
    mons = data().monsters
    if q.isdigit():
        return int(q) if int(q) in mons else None
    q = q.lower()
    exact = [i for i, m in mons.items() if m["name"].lower() == q]
    if exact:
        return exact[0]
    part = [i for i, m in mons.items() if q in m["name"].lower()]
    return part[0] if part else None


def _dcoin(sess, a):
    """.dcoin                     show your D-coins
       .dcoin <n>                 add n D-coins to yourself (negative takes them away)
       .dcoin <n> <character>     add to that character (online or offline)
       .dcoin <n> @<account>      add to every character of that login account"""
    w = sess.server
    if not a:
        return _say(sess, "D-coins: %d" % sess.ch.get("dcoin", 0))
    try:
        n = int(a[0])
    except ValueError:
        return _say(sess, "dcoin needs an integer amount")
    n = max(-pcdata.MAX_DCOIN, min(pcdata.MAX_DCOIN, n))
    online = {p.ch["id"]: p for p in w.players.values() if p.ch}
    if len(a) == 1:
        targets = [sess.ch["id"]]
    elif a[1].startswith("@"):
        r = w.db.c.execute("select id from accounts where lower(name)=?", (a[1][1:].lower(),)).fetchone()
        if not r:
            return _say(sess, "no account %r" % a[1][1:])
        targets = [c["id"] for c in w.db.chars(r[0])]
    else:
        q = pcdata.strip_tag(" ".join(a[1:])).lower()
        r = w.db.c.execute("select id from characters where lower(name)=? and deleted=0", (q,)).fetchone()
        if not r:
            return _say(sess, "no character %r" % q)
        targets = [r[0]]
    done = []
    for cid in targets:
        p = online.get(cid)
        ch = p.ch if p else w.db.char(cid)
        before = max(0, min(pcdata.MAX_DCOIN, int(ch.get("dcoin", 0) or 0)))
        ch["dcoin"] = max(0, min(pcdata.MAX_DCOIN, before + n))
        w.db.save_char(ch)
        if p:
            p.send_dcoin()                      # open D-shop windows refresh their balance
        done.append("%s=%d" % (ch["name"], ch["dcoin"]))
    _say(sess, "D-coins %+d (cap %s): %s" % (n, format(pcdata.MAX_DCOIN, ","), ", ".join(done)))


def muted_for(sess):
    """Seconds of mute left for a session's character (0 = may talk)."""
    ch = getattr(sess, "ch", None) or {}
    return max(0, int(ch.get("muted_until", 0) - time.time()))


def _online(w, q):
    q = pcdata.strip_tag(q).lower()
    return next((p for p in w.players.values() if p.ch and p.ch["name"].lower() == q), None)


def _account_of(w, q):
    """(account_id, label) for '@account' or a character name (online or offline)."""
    if q.startswith("@"):
        r = w.db.c.execute("select id, name from accounts where lower(name)=?", (q[1:].lower(),)).fetchone()
        return (r[0], "@" + r[1]) if r else (None, q)
    n = pcdata.strip_tag(q).lower()
    r = w.db.c.execute("select account_id, name from characters where lower(name)=? and deleted=0", (n,)).fetchone()
    return (r[0], r[1]) if r else (None, q)


def _outranks(sess, target_role):
    """Staff may act on players and on lower roles; DEV may act on anyone."""
    me = roles.level(getattr(sess, "gm", ""))
    return me >= 4 or me > roles.level(target_role)


def _kick(p, reason):
    try:
        p.sys_msg(reason)
        p.save()
    except Exception:
        pass
    if getattr(p, "is_bot", False):       # a player bot has no connection: its manager logs it out
        import asyncio
        asyncio.get_event_loop().create_task(p.manager.logout(p.ch["id"], quiet=True))
        return
    try:
        p.hang_up() if hasattr(p, "hang_up") else p.w.close()       # the session's on_close removes it from the world
    except Exception:
        pass


def _staff(sess, cmd, a):
    """Staff administration commands; returns False for other commands."""
    w = sess.server
    if cmd == "who":
        ps = sorted((p for p in w.players.values() if p.ch), key=lambda p: p.ch["name"].lower())
        rows = ["%s%s(L%d m%d)" % (roles.tag(getattr(p, "gm", "")), p.ch["name"], p.ch["level"], p.ch["map"]) for p in ps]
        for i in range(0, max(1, len(rows)), 8):
            _say(sess, ("%d online: " % len(rows) if i == 0 else "") + ", ".join(rows[i:i + 8]))
    elif cmd in ("kick", "mute", "unmute", "goto", "summon"):
        t = _online(w, a[0])
        if not t:
            _say(sess, "%s is not online" % a[0])
            return True
        if cmd in ("kick", "mute") and not _outranks(sess, getattr(t, "gm", "")):
            _say(sess, "you cannot %s %s (%s)" % (cmd, t.ch["name"], roles.title(getattr(t, "gm", ""))))
            return True
        if cmd == "kick":
            _kick(t, " ".join(a[1:]) or "Kicked by %s." % sess.ch["name"])
            _say(sess, "kicked %s" % t.ch["name"])
        elif cmd == "mute":
            mins = max(1, int(a[1])) if len(a) > 1 else 10
            t.ch["muted_until"] = time.time() + mins * 60
            w.db.save_char(t.ch)
            t.sys_msg("You have been muted for %d minutes." % mins)
            _say(sess, "muted %s for %d min" % (t.ch["name"], mins))
        elif cmd == "unmute":
            t.ch.pop("muted_until", None)
            w.db.save_char(t.ch)
            t.sys_msg("You can chat again.")
            _say(sess, "unmuted %s" % t.ch["name"])
        elif cmd == "goto":
            sess.warp(t.ch["map"], t.pos[0] + 1, t.pos[1] + 1)
        else:
            t.warp(sess.ch["map"], sess.pos[0] + 1, sess.pos[1] + 1)
            t.sys_msg("You were summoned by %s." % sess.ch["name"])
            _say(sess, "summoned %s" % t.ch["name"])
    elif cmd in ("ban", "unban"):
        aid, label = _account_of(w, a[0])
        if aid is None:
            _say(sess, "no character or account %r" % a[0])
            return True
        if cmd == "ban":
            if not _outranks(sess, w.db.get_role(aid)):
                _say(sess, "you cannot ban %s" % label)
                return True
            reason = " ".join(a[1:]) or "Banned by %s" % sess.ch["name"]
            w.db.set_ban(aid, True, reason)
            for p in list(w.players.values()):
                if getattr(p, "account_id", None) == aid or (p.ch and p.ch.get("account_id") == aid):
                    _kick(p, "Account banned: %s" % reason)
            _say(sess, "banned %s (%s)" % (label, reason))
        else:
            w.db.set_ban(aid, False, "")
            _say(sess, "unbanned %s" % label)
    elif cmd == "mail":                          # .mail <char|all> [item:<id>[x<n>]] [dil:<n>] <text>
        from . import items as I, mail as ML
        item, dil, words = None, 0, list(a[1:])
        try:
            while words and words[0].lower().startswith(("item:", "dil:")):
                k, v = words.pop(0).lower().split(":", 1)
                if k == "dil": dil = max(0, min(pcdata.MAX_MONEY, int(v)))
                else:
                    i, _, n = v.partition("x")
                    if not I.table().get(int(i)): raise ValueError
                    item = I.new_item(int(i), int(n) if n else None)
        except (ValueError, KeyError):
            _say(sess, "That is not an item or an amount."); return True
        if not a or not (words or item or dil):
            _say(sess, "Usage: .mail <character|all> [item:<id>[x<n>]] [dil:<n>] <text>"); return True
        w, who = sess.server, a[0].lower()
        ids = [r[0] for r in w.db.c.execute("select c.id from characters c join accounts a on a.id=c.account_id where c.deleted=0 and "
                                            + ("a.name not like 'bot!_%' escape '!'" if who == "all" else "lower(c.name)=?"), () if who == "all" else (who,))]
        for cid in ids:
            ML.post(w.db, cid, "2Moons", "A letter from the staff", " ".join(words), dict(item) if item else None, dil); ML.announce(w, cid)
        _say(sess, "Mail sent to %d character%s." % (len(ids), "s"[:len(ids) != 1]) if ids else "There is no character called %s." % a[0])
        log.warning("%s mailed %s: item %s, %d DIL", sess.ch["name"], a[0], item and I.name(item), dil)
    elif cmd in ("wipe", "ci", "clearinventory"):
        from . import charitems
        n = pcdata.strip_tag(a[0]).lower() if a else sess.ch["name"].lower()
        r = w.db.c.execute("select id, name, account_id from characters where lower(name)=? and deleted=0", (n,)).fetchone()
        if not r:
            _say(sess, "no character %r" % n)
        elif r[0] != sess.ch["id"] and not _outranks(sess, w.db.get_role(r[2])):
            _say(sess, "you cannot wipe %s" % r[1])
        else:
            name, count = charitems.wipe(w, r[0], by=sess.ch["name"])
            t = w.players.get(r[0])
            if count and t and t is not sess:
                t.sys_msg("Your inventory was emptied by %s." % sess.ch["name"])
            _say(sess, "%s: %d item%s removed from the bag, equipment kept" % (name, count, "" if count == 1 else "s"))
    elif cmd == "names":                                     # .names            .names level on            .names monster_variants text
        from . import namedisplay as ND
        try:
            now = ND.change(w, {a[0].lower(): a[1]}) if len(a) > 1 else ND.settings(w)
            _say(sess, "Names show: " + ", ".join("%s %s" % (k, {True: "on", False: "off"}.get(v, v)) for k, v in now.items()))
        except ValueError as e:
            _say(sess, "%s" % e)
    elif cmd == "log":                                       # .log            .log skills on            .log file_mb 50
        from . import logswitch as LS
        try: _say(sess, "Log: " + LS.words(LS.change(w, {a[0].lower(): a[1]}) if len(a) > 1 else LS.settings(w.cfg)))
        except ValueError as e: _say(sess, "%s" % e)
    elif cmd in ("notice", "announce"):
        if a:
            w.announce_banner(" ".join(a))
        elif cmd == "announce":
            sess.send(0x50f0029, bytes(16))                  # a11ui/announce.cpp: the client's GM announcement window
    elif cmd == "role":
        aid, label = _account_of(w, a[0])
        if aid is None:
            _say(sess, "no character or account %r" % a[0])
            return True
        clear = a[1].lower() in ("none", "player", "-")
        new = "" if clear else roles.norm(a[1])
        if not clear and not new:
            _say(sess, "roles: dev gm opr vgm none")
            return True
        by = getattr(sess, "gm", "")
        if not roles.can_assign(by, new) or not _outranks(sess, w.db.get_role(aid)):
            _say(sess, "%s cannot set that role" % roles.title(by))
            return True
        w.db.set_role(aid, new)
        for p in w.players.values():
            if getattr(p, "account_id", None) == aid or (p.ch and p.ch.get("account_id") == aid):
                p.gm = new
                p.sys_msg("Your role is now %s. Re-enter the world to update your name tag." % roles.title(new))
        _say(sess, "%s -> %s" % (label, roles.title(new)))
    else:
        return False
    return True


def handle(sess, text, admin=False):
    """Returns True if the chat line was a command.  admin=True (server tools) skips the staff role check."""
    if not text or text[0] not in "!.":
        return False
    parts = text[1:].split()
    if not parts:
        return False
    cmd, a = parts[0].lower(), parts[1:]
    w, ch = sess.server, sess.ch
    if not admin:
        role = getattr(sess, "gm", "")
        if not roles.level(role):
            return False                          # players: '.'/'!' lines are ordinary chat
        if cmd in ALL_CMDS and not roles.can(role, cmd):
            need = {1: "vgm", 2: "opr", 3: "gm", 4: "dev"}[roles.cmd_level(cmd)]
            _say(sess, ".%s needs %s or higher (you are %s)" % (cmd, roles.title(need), roles.title(role)))
            return True
    if cmd == "pet":
        from . import pets
        pets.command(sess, a, _say)
        return True
    if cmd in ("event", "events"):
        from . import events
        events.command(sess, a, _say)
        return True
    if cmd in ("df", "deadfront"):
        from . import deadfront
        deadfront.command(sess, a, _say)
        return True
    if cmd == "siege":
        from . import siege
        _say(sess, siege.command(sess, a))
        return True
    if cmd in ("colosseum", "colo"):
        from . import colosseum
        _say(sess, colosseum.command(sess, a))
        return True
    if cmd == "dks":
        from . import square
        _say(sess, square.command(sess, a))
        return True
    if cmd == "bots":
        from . import bots
        for line in bots.command(w, a).split("\n"):
            _say(sess, line)
        return True
    try:
        if _staff(sess, cmd, a):
            return True
        if cmd == "help":
            role = "dev" if admin else getattr(sess, "gm", "")
            _say(sess, "%s commands: %s" % (roles.title(role), " ".join(
                "." + c for c in sorted(ALL_CMDS) if roles.can(role, c))))
        elif cmd == "helpall":
            _say(sess, "!where !tp map x y !go place !maps !spawn mob [n] [still|aggro|tank], !npc name|idx, !strip, !equipall !mob name !kill [r] !level n !exp n "
                       "!heal !hurt n !die !god !rate x !save !item name [n] !items q !money n !dcoin [n [char|@account]] !drop name !event !df !dks !colosseum [royale|party|guild|start|next|end|open|close|best]")
        elif cmd == "where":
            _say(sess, "map %d  x %.1f  y %.1f  lvl %d  exp %d" % (ch["map"], sess.pos[0], sess.pos[1], ch["level"], ch["exp"]))
        elif cmd == "tp":
            mp, x, y = int(a[0]), float(a[1]), float(a[2])
            sess.warp(mp, x, y)
        elif cmd == "go":
            q = " ".join(a).lower()
            locs = pcdata.tables().locations
            hit = [l for l in locs.values() if q in l["name"].lower()]
            if not hit:
                _say(sess, "no place matching %r. Places: %s" % (q, ", ".join(sorted({l["name"] for l in locs.values()}))[:400]))
            else:
                l = hit[0]
                sess.warp(l["map"], l["x"], l["y"])
        elif cmd == "npc":
            # !npc name|idx: warp next to the first NPC that matches (any loaded map)
            q = " ".join(a).lower()
            from .gamedata import data as gd
            d = gd()
            hit = None
            for m in sorted(d.maps):
                for n in d.npcs(m):
                    nm = d.npc_jobs(n["idx"])["name"].lower()
                    if q == str(n["idx"]) or (q and q in nm):
                        hit = (m, n, nm)
                        break
                if hit:
                    break
            if not hit:
                _say(sess, "no npc matching %r" % q)
            else:
                m, n, nm = hit
                _say(sess, "-> %s (npc %d) map %d %.0f,%.0f" % (nm, n["idx"], m, n["x"], n["y"]))
                sess.warp(m, n["x"] + 2, n["y"] + 2)
        elif cmd == "strip":
            left = sess.undress()
            _say(sess, "unequipped" + ("; no room in the bag for %d more" % len(left) if left else ""))
        elif cmd == "equipall":
            # !equipall: wear every bag item that fits a free equipment slot
            from . import items as I
            ch = sess.ch
            bag, n = I.Bag(ch), 0
            for e in list(bag.entries):
                if sess.auto_equip_pos(e[1]) is not None:
                    sess.swap_entry("bag", e, e[1]); n += 1      # handed over anew, the client puts it on like a picked up thing
            _say(sess, "equipped %d items" % n)
        elif cmd == "maps":
            _say(sess, "maps: " + " ".join(str(m) for m, v in sorted(data().maps.items()) if v["mon"]))
        elif cmd == "mob":
            q = " ".join(a).lower()
            hits = [(i, m) for i, m in data().monsters.items() if q in m["name"].lower()][:12]
            _say(sess, " | ".join("%d %s L%d" % (i, m["name"], m["level"]) for i, m in hits) or "none")
        elif cmd == "spawn":
            idx = _find_mon(a[0])
            if idx is None:
                _say(sess, "unknown monster %r" % a[0]); return True
            n = min(int(a[1]) if len(a) > 1 else 1, 30)
            from .world import Monster
            mp = w.map(ch["map"])
            for i in range(n):
                ang = random.uniform(0, 2 * math.pi); r = random.uniform(2, 4)
                m = Monster(w.new_oid(), idx, ch["map"], sess.pos[0] + r * math.cos(ang), sess.pos[1] + r * math.sin(ang), 30)
                m.respawn_s = 10 ** 9          # GM spawns do not respawn
                if "still" in a[2:]:
                    m.next_wander = float("inf")   # test dummy: never wanders
                if "tank" in a[2:]:
                    m.hp = 10 ** 8                 # test dummy: practically unkillable
                if "aggro" in a[2:]:
                    m.target = ch["id"]            # attacks the GM right away
                mp.monsters[m.oid] = m
            _say(sess, "spawned %d x %s" % (n, data().monsters[idx]["name"]))
        elif cmd == "kill":
            r = float(a[0]) if a else 10
            mp = w.map(ch["map"]); n = 0
            for m in list(mp.monsters.values()):
                if not m.dead and math.hypot(m.x - sess.pos[0], m.y - sess.pos[1]) <= r:
                    m.hp = 1
                    w.player_attack(sess, m.oid, force=True); n += 1
            _say(sess, "killed %d" % n)
        elif cmd == "level":
            # any direction: the server sets it and the client reloads the character (re/patches/level_reload.py)
            sess.set_level(int(a[0]))
        elif cmd == "exp":
            sess.gain_exp(int(a[0]))
        elif cmd == "heal":
            sess.dead = False
            ch["hp"], ch["mp"] = sess.max_hp(), sess.max_mp()
            sess.send_points()
        elif cmd == "hurt":
            n = int(a[0]) if a else 100
            ch["hp"] = max(1, ch["hp"] - n); ch["mp"] = max(0, ch["mp"] - n)
            sess.send_points()
        elif cmd == "resync":
            sess.reload_character("Reloading your character: select it again to continue.")
        elif cmd == "die":
            ch["hp"] = 0
            x, y = sess.pos
            w.send_kill(ch["map"], ch["id"], ch["id"], 1, x, y)
            sess.die()
        elif cmd == "god":
            sess.god = not sess.god
            _say(sess, "god mode %s" % ("on" if sess.god else "off"))
        elif cmd == "rate":
            w.exp_rate = float(a[0])
            _say(sess, "exp rate x%g" % w.exp_rate)
        elif cmd == "item":
            from . import items as I
            n = int(a[-1]) if len(a) > 1 and a[-1].isdigit() else None
            q = " ".join(a[:-1] if n is not None else a)
            idx = I.table().find(q)
            if idx is None:
                _say(sess, "no item %r" % q); return True
            it = I.new_item(idx, n)
            _say(sess, "got %s" % I.table().get(idx)["name"] if sess.give_item(it) else I.no_room(ch, it))
        elif cmd == "items":
            from . import items as I
            q = " ".join(a).lower()
            hits = [(i, t) for i, t in sorted(I.table().items.items()) if q in t["name"].lower()][:10]
            _say(sess, " | ".join("%d %s L%d" % (i, t["name"].replace("+12 ", "+12: "), t["reqlv"]) for i, t in hits) or "none")   # ": " keeps the word for the glow
        elif cmd == "money":
            n = max(-pcdata.MAX_MONEY, min(pcdata.MAX_MONEY, int(a[0])))
            sess.add_money(n)
        elif cmd in ("dcoin", "dcoins"):
            _dcoin(sess, a)
        elif cmd == "drop":
            from . import items as I
            idx = I.table().find(" ".join(a))
            w.drop_item(ch["map"], sess.pos[0] + 1, sess.pos[1], I.new_item(idx))
        elif cmd in ("dg", "dungeon"):
            dg = getattr(w, "dungeons", None)
            if not dg:
                _say(sess, "dungeons module not loaded"); return True
            sub = a[0].lower() if a else "status"
            if sub == "list":
                parts = [f"{c['map_id']}:{c['name']}({c['rec_lv']})" for c in dg.status()["catalog"]]
                for i in range(0, len(parts), 4):
                    _say(sess, " | ".join(parts[i:i+4]))
            elif sub == "enter" and len(a) >= 2:
                mid = int(a[1])
                if not dg.confirm_entry(sess, mid, force=True):
                    _say(sess, f"unknown dungeon map {mid}")
            elif sub == "exit":
                if not dg.exit_dungeon(sess, "[Dungeon] Exited dungeon."):
                    _say(sess, "not in a dungeon")
            elif sub == "next":
                _say(sess, dg.advance_stage(sess))
            elif sub == "kill":
                _say(sess, dg.kill_all(sess))
            elif sub == "reset" and len(a) >= 2:
                ok = dg.reset_dungeon(int(a[1]))
                _say(sess, "dungeon reset" if ok else "no active run on that map")
            else:
                st = dg.status()
                if not st["active_runs"]:
                    _say(sess, f"dungeons: 0 active / {st['total_dungeons']} available (clears: {st['total_clears']}). Use !dg list | enter <id> | next | kill | exit")
                else:
                    for r in st["active_runs"]:
                        _say(sess, f"#{r['map_id']} {r['name']} stg={r['stage']} mobs={r['alive_wave_mobs']} obj={r['objectives_done']}/{r['objectives_total']} rem={r['remaining_s']}s")
        elif cmd == "rebirth":
            from . import rebirth as RB
            if a and a[0].lower() == "force":
                RB.perform_rebirth(sess, force=True)
            elif a:
                ch["rebirth"] = max(0, int(a[0]))
                sess.reload_character(f"Rebirth rank set to {ch['rebirth']}. Select your character again.")
            else:
                RB.perform_rebirth(sess, force=False)
        elif cmd == "shadowakris":
            import time
            here = bool(a and a[0].lower() == "here")
            mid = ch["map"] if (here or not a) else int(a[0])
            pos = (sess.pos[0] + 4.0, sess.pos[1] - 4.0) if here else None
            m = w.spawn_shadow_akris(time.monotonic(), map_id=mid, pos=pos)
            if m:
                sess.pc_view_tick(w.map(ch["map"]))
                _say(sess, f"Spawned Shadow Akris Lv.{m.st['level']} HP={m.hp} at ({m.x:.1f},{m.y:.1f})")
            else:
                _say(sess, "Could not spawn Shadow Akris")
        elif cmd == "variant":
            from .world import Monster, VARIANTS
            vtype = a[0].lower() if a else "giant"
            if vtype not in VARIANTS:
                _say(sess, f"unknown variant '{vtype}', valid: {', '.join(VARIANTS)}")
            else:
                mp = w.map(ch["map"])
                idx = int(a[1]) if len(a) >= 2 else (mp.spawn_points[0][0] if mp.spawn_points else 801)
                m = Monster(w.new_oid(), idx, ch["map"], sess.pos[0] - 4.0, sess.pos[1] - 3.0, 60, variant=vtype)
                mp.monsters[m.oid] = m
                sess.pc_view_tick(mp)
                _say(sess, f"Spawned {vtype} {m.st['name']} (scale={m.scale}x, HP={m.hp})")
        elif cmd == "save":
            w.db.save_char(ch); _say(sess, "saved")
        elif cmd == "learnall":
            # test helper: every skill of the class on the skill tree whose level-1 PC level is reached, at level 1
            # (prerequisites ignored, no SP spent), then reload the character so the client loads the skill list
            from .skills import skills
            sk = skills()
            tree = sk.tree_files()
            known = {s[0] for s in ch.get("skills", [])}
            new = [s.idx for s in sk.by_idx.values() if s.cls == ch["cls"] and s.file.lower() in tree
                   and s.idx not in known and s.levels.get(1) and s.levels[1]["pclv"] <= ch["level"]]
            ch.setdefault("skills", []).extend([i, 1] for i in new)
            sess.reload_character("Learned %d skills. Select your character again." % len(new))
        else:
            return False
    except (IndexError, ValueError):
        _say(sess, "bad arguments, see !help")
    return True
