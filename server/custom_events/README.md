# Custom events

One file in this folder is one event. Put it here and it appears in the control panel (Events, "Custom Events") and in `.event list`,
switched off. Nothing has to be registered and the server does not have to be restarted. To remove an event, switch it off and delete its file.
The file's name is its key (letters, digits, `_`); files that start with `_` are ignored.

Event files are programs and run with the server's rights. Only install files from people you trust.

| file | what it is |
|---|---|
| `deadland.py` | the original's event of the Deadlands: three times a day 300 soldiers of the Army of Destruction have to fall within half an hour, then Antria hands out the Token for Umbar's Hangout |
| `town_siege.py` | waves of raiders, a level 150 warlord with guards and totems, treasure chests |
| `starfall.py` | stars fall on hunting grounds: guardians, a core to break, a shower of loot |
| `festival_weekend.json` | better rates and extra drops, the shortest kind of event |

In game: `.event on KEY`, `.event off KEY`, `.event set KEY SETTING VALUE`, `.event do KEY ACTION`.
To switch one on with the server: `"events_on_start": ["starfall"]` in `config.json`.

## The simple kind: `name.json`

| field | meaning |
|---|---|
| `name`, `description` | shown in the panel |
| `start_msg`, `stop_msg` | heralded to everybody; `{braces}` = highlighted |
| `exp_mult`, `drop_mult`, `dil_mult` | 1.0 = unchanged |
| `npcs` | `[[map, npc.csv index, x, y, direction], ..]` |
| `mobs` | `[[map, monster.csv index, how many], ..]`, spread over the map, back 3 minutes after they were killed |
| `drops`, `drop_chance` | item numbers, one of which any monster drops at this chance (0.02 = one kill in fifty) |

Fields that begin with `_` are notes.

## The other kind: `name.py`

One class derived from `Event`. The fields above may be set in it as well.

```python
from dkserver import customevents as CE

class GoldenSpider(CE.Event):
    name = "The Golden Spider"
    description = "A golden spider hides near Loa Castle."
    settings = {"pause": CE.number("Minutes between two", 30, 1, 600),
                "hp": CE.choice("How tough", [(5000, "Easy"), (50000, "Hard")], 5000),
                "tell": CE.flag("Say where it is", True)}
    actions = {"now": "Send one now"}

    def on_start(self): self.spider, self.next = None, 0

    def on_tick(self, now):                                     # every `every` seconds (1.0)
        if self.spider is None and now >= self.next:
            x, y = self.spot(7, 256, 120, 0, 20)                # somewhere to stand, up to 20 tiles from there
            self.spider = self.spawn(7, 102, x, y, variant="gold", hp=self.cfg["hp"])
            self.herald("{A golden spider} was seen at Loa Castle" + (" near %d, %d!" % (x, y) if self.cfg["tell"] else "!"))

    def on_monster_killed(self, mp, m, killer):
        if m is self.spider:
            self.drop(m.map, m.x, m.y, 9902, 3)                 # three Gold Argates
            self.drop_dil(m.map, m.x, m.y, 100000)
            self.spider, self.next = None, CE.time.monotonic() + self.cfg["pause"] * 60

    def on_action(self, name): self.next = 0; return "It is on its way."
    def status(self): return "alive" if self.spider else "waiting"
```

**Hooks**: `setup` (file loaded), `on_start`, `on_stop`, `on_tick(now)`, `on_monster_killed(map, monster, killer)`, `on_player_enter(p)` (login),
`on_map_enter(p)`, `on_map_load(map)`, `on_action(name)`, `on_settings()`, `status()`, `foes(map_id)` (monsters player bots should help to fight), `on_npc_click(p, npc)` (True = this event talks), `on_npc_answer(p, npc, answer)`.

**Tools**: `self.cfg[..]` settings, `self.herald(text)`, `self.tell(map, text)`, `self.countdown(map, seconds)` (the client's Time Limit window), `self.players(map)`, `self.notice(text_map, code, maps)` (a text of the client's own with banner and sound), `self.talk(p, npc, text_map, code)` (an NPC's window), `self.spawn(map, index, x, y, ..)`,
`self.march(monster, points)`, `self.remove(monsters)`, `self.spot(map, x, y, near, far)`, `self.drop(map, x, y, item, count)`, `self.drop_dil(..)`,
`self.random_gear(low, high, (plus, plus))`, `self.finish()` (switches the event off), `self.world` (everything else).
`spawn` takes stats that replace the table's (`hp`, `aggressive`, `sight`, `attack=1.5`, `aura=..`, `keeps_wounds=True` ..).

What `spawn` made is taken away when the event ends. A mistake in a file is shown in the panel and never stops the server; an event that fails ten
times in a row is switched off. A changed file is taken over as soon as its event is off.

Try an event without a client: `python tools/event_sim.py KEY [seconds] [bots] [level] [setting=value ..] [do=action@second ..]`
