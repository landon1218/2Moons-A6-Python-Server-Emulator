"""Bot names and the little they say."""
import random

_A = ["Ar", "Bel", "Cor", "Dra", "El", "Fen", "Gal", "Hal", "Is", "Jor", "Kal", "Lor", "Mar", "Nor", "Or", "Per", "Quin",
      "Ral", "Sar", "Tor", "Ul", "Val", "Wen", "Xan", "Yor", "Zel", "Ash", "Bran", "Cael", "Dun", "Eir", "Fae", "Gor",
      "Hel", "Ira", "Kae", "Lys", "Mor", "Nyx", "Ryn", "Syl", "Thal", "Vex", "Wyr"]
_B = ["an", "ia", "or", "en", "is", "ar", "eth", "wyn", "ius", "ra", "on", "el", "ix", "us", "a", "yn", "ith", "os",
      "ae", "orn", "ic", "ys", "ane", "ric", "dor", "mir", "ven", "las", "rin", "zar"]
_C = ["", "", "", "", "x", "z", "99", "07", "Pro", "DK", "1", "2", "3", "_", "o", "ii"]


def make_name(rnd=random):
    n = rnd.choice(_A) + rnd.choice(_B)
    if rnd.random() < 0.35:
        n += rnd.choice(_B)
    tail = rnd.choice(_C)
    if tail == "_":
        tail = ""
    n = (n + tail)[:14]
    return n if n.isalnum() and len(n) >= 3 else n.replace("_", "") + "a"


HELLO = ["hi all", "hey", "yo", "gl hunting everyone", "back again", "hello :)", "anyone want to party?", "morning",
         "lets go", "time to grind"]
DIED = ["ugh", "lol died", "rip", "that hurt", "oops", "lag...", "these mobs hit hard"]
LEVEL = ["ding!", "level up :)", "finally", "ding", "lvl %d!"]
BYE = ["gtg", "bye all", "cya", "off for now", "night"]
REPLY = ["hi", "hey :)", "sup", "busy hunting", "?", "hello", "brb", "yes?", "lol", "ok"]


def hello(brain):
    if brain.p.get("chatty", 0.3) > random.random():
        brain.bot.say(random.choice(HELLO))


def died(brain):
    if brain.p.get("chatty", 0.3) > random.random():
        brain.bot.say(random.choice(DIED))


def leveled(bot, level):
    line = random.choice(LEVEL)
    bot.say(line % level if "%d" in line else line)


def bye(bot):
    bot.say(random.choice(BYE))


# what somebody wants, by the words used -> an answer (party, trade, where, level and duel are answered by social.py)
WORDS = (("party", ("party", "pt?", " pt", "inv", "group up", "team")), ("trade", ("trade", "sell", "buy", "wts", "wtb", "wtt")),
         ("where", ("where", "wya", "location")), ("level", ("what lvl", "what level", "your lvl", "your level", "lvl?", "level?")), ("duel", ("duel", "pvp", "1v1")),
         ("bye", ("bye", "cya", "gtg", "see you", "good night")), ("thanks", ("thx", "thanks", "thank you", "ty")),
         ("how", ("how are", "how r", "hows it", "how's it", "wyd", "what are you doing", "sup")), ("bot", ("bot", "real person", "are you real", "npc")),
         ("hello", ("hello", "hi", "hey", "yo", "morning", "hola", "greetings")))
ANSWERS = {"bye": ("cya", "bye", "see you"), "thanks": ("np", "anytime", ":)"), "how": ("just hunting", "good, you?", "grinding levels", "fine, a bit tired"),
           "bot": ("yep, one of the server's bots :)", "beep boop, a bot, but a friendly one"), "hello": ("hi", "hey :)", "hello", "yo"), None: REPLY}


def kind(text):
    """The first of WORDS a line is about (short words only as whole words), or None."""
    import re
    t = " %s " % text.lower()
    return next((k for k, ws in WORDS if any(w in t if len(w) > 4 or not w.isalpha() else re.search(r"\b%s\b" % re.escape(w), t) for w in ws)), None)


def answer(k):
    return random.choice(ANSWERS.get(k) or REPLY)


def reply(bot):
    return random.choice(REPLY)
