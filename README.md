# 2Moons A6 Python Server Emulator

A Python (asyncio + SQLite) login/game server emulator for the 2Moons (Dekaron A6, "ACCLAIM-BMR") client, set up to run locally on 127.0.0.1.

It serves the A6 client with the Dekaron A11 content ported in: 12 classes (Aloken, Dragon Knight, Black Wizard,
Concerra Summoner, Segeuriper, Half Bagi beside the six A6 classes), A11 maps, quests, dungeons, items and sets,
Trans-Up, Crespo Abyss, DK Square, castle siege, parties, grades, auction house, commissions, sealing, options and
shields.  The game client is a separate download; use the client of the same release.

**Where is the client?**  The download links of client, server and modding kit stand in the first post of the
[RageZone thread](https://forum.ragezone.com/threads/release-2moons-11-class-python-server-custom-client.1280744/) (sign in there to see them).

New in 1.4.5 (2 January 2027) - update the server and the client together:

- Skill effects: 383 files that say how parts of an effect move were missing in the client. Those parts stood at the character's feet or were not seen at all: skills of all twelve classes, statuses, weapons and monsters.
  The server now also shows the picture of steps that weaken a whole area (Flame Gushing, Curse Fog, Heartache and others), of totems and of Revive.
- Spirit Emission, Barrage Hit, Vampire Touch and Carnage no longer cover half the screen with a white or blue block, and the sparks of Astral Nova are sparks and not white squares.
- Fifteen skills of the six older classes change their look at level 5 and again at level 10, as in Action 11: Energy Hammer, Mana Charge, Fireball, Burst Phoenix, Ice Spike, Cyclone Slash, Jumping Crash, Fatal Hash,
  Triangle Shot, Poison Arrow, Spirit Dagger, Infected Earth, Vicious Thorn, Blade Dance and Chain Burst. Damage and range stay as they were.
- Trans-Up skills (Pront, Retour, Droite, Gauche, Inotra, Indito, Destro, Sinist): all 48 are ready again after 0.1 seconds. Seven made their player wait 30 to 70 seconds.
  To change it yourself: column `CoolTick` (milliseconds) in the table `LevelIndex` of `share/skill/<skill>.csv`, the same in `data/share/skill/` of the client.
- Twisted Fate weapons: the glow sits on the weapon. It was a ball of fire at the feet with flashes across the screen, and seven of the weapons had none.
- Dead Front: its messages and the "Entrance Ends" window come only to players who can take part, with the right text and the right time.
- Guild masters of every class can change the emblem, also with a staff title like [DEV]. Until now the client let only Azure Knights do it.
- The guild menus work: Announcement, Set Privileges, Donate and Quit were switched off for everybody. Each tick in Set Privileges now opens exactly that one thing for a rank.
- The guild window shows the right class, rank and level of each member, for all twelve classes.
- Guild levels: 1,000 adventure points make 1 guild point; level 2 costs 300, level 3 costs 600 (`share/guild/guild.csv`). Clearing Dead Front gives adventure points, more for a higher fortress.
- "Road to Crespo" leads to Crespo and no longer to the Norak Cave (issue 31).
- 225 legendary weapons that were bound to their owner can be traded (issue 32).
- The names of far-away NPCs and monsters stay readable (issue 33).
- The titles of Treasure of Crespo and of Magic Field of Crevice: Abyss name the level that lets you in (issue 34).
- 3,203 pieces of armor and 240 accessories that an NPC took for 0 DIL have their price (issue 35).
- Awakening skill books are worth nothing at an NPC any more, where buying them for points made endless DIL. The auction house offers them for 1.5 and 3 million DIL (issue 36).

New in 1.4.4 (30 December 2026):

- Skill effects: 58 skills of the six older classes, Shadow Revenge among them, were still only heard in 1.4.3. They have their pictures now, and so do 20 effects of statuses.
- Quick storing: while your stash is open, hold Ctrl and right-click an item in your bag. It fills the piles in the open tab first, then the first free place; what finds no room stays in the bag.
  With a shop open, the same click sells as before.
- The quest window: "Commissioned Quests" and the journal are no longer empty at first when the list before them was scrolled down.
- The client no longer closes now and then while it starts ("Internal Exception Occurred").
- A Summoner's chakra goes when the Summoner leaves. It used to stay, and the next character got it.

New in 1.4.3 (29 December 2026):

- A character with a very full stash or bag can log in again. The list goes out in as many packets as it needs; before, it could be too long for one, and the client never got it.
  The stash fills only the two tabs the client shows. What an older server put into a third one comes back at the next login.
- "Barthol's Fear" (level 53) and the last quest of that chain can be accepted.
- Skill effects: 81 motions of the six older classes had none; some got theirs, the rest followed in 1.4.4. Dark Avatar and eleven others stay where they were cast instead of flying off.
- Skill icons: 16 empty ones of the Aloken. Awakening skills no longer carry the names of pets.
- Every quest title shows the level the server really asks for, `[Lv.53]`, and the details say it again. Refusals name the right level too.
- Balance (issue 23): quests of level 1 to 160 pay more DIL (408 quests), sockets cost a fifth of what they did, options a quarter, and taking a stone out always costs less than the socket.
  Gem rewards fit the level of their quest, and reward weapons have the socket their text promises.
- Legend items lie on the ground with a green name.
- An item put into the pet's bag no longer sticks to the mouse, which could close the client.

New in 1.4.2 (28 December 2026):

- Skills above level 1 do their damage again. Every level of every attack skill was checked.
- Quick selling: while a shop of an NPC is open, hold Ctrl and right-click an item in your bag. Upgraded, socketed, Divine or better gear and D-Shop items ask for a second click.
  Dropping an item on the shop's window still works.
- Dragon Knights have all 18 kinds of wings. Inferno wings and many others hang and move as they should, and the D-Shop shows how long an item really lasts.
- Equal socket stones and piles in the stash go together.
- Quests: all skill masters are in sight in the first quest, classes added later get their own rewards and exchange pages, guides say which level they want, and doors, gates and keys of the dungeons are named right.
- The pet window no longer stays open after a new login. The button for a fifth bag page, which does not exist, is gone from six windows. The price field of the personal shop takes digits only.
- Control panel: the Warp list knows 766 places on 132 maps, has a search, and warps nobody before a place is chosen.
- A character name that is taken is said to be taken.
- Player bots that had traded with each other can shop again: a trade left them with a fraction of a DIL, and every purchase failed after that.

New in 1.4.1 (25 December 2026):

- 137 quests had no dialog on Linux and could be neither taken nor handed in ("Whereabouts of Special Seasoning Sauce", "A Strange Sort of a Farmer" and others). They work now.
  Any quest text that is ever missing again is named in the log, and its quest still works.
- The client no longer closes when a town changes to or from its Christmas dress: the server waits until the client has loaded the map.
- Monsters no longer notice or hurt a player who still looks at the loading screen.
- Denebe has the right Spiders for "Spider Attack" and "Spider Meat": 115 of the plain Spider of Action 11 in the place of the Poison Spiders.
  A client older than 1.4.1 closes when it sees one.

New in 1.4.0 (24 December 2026):

- Party PvP by request: click a player and challenge them, alone or with a party. Four arenas, optional stakes (see below).
- 690 bosses, named, dungeon and event monsters give Grade Points and Purchase Points with the values of Action 11 (`rates.points`).
- The rank stands above the name (`name_display.rank`).
- A switch for every kind of log line; the noisy ones are off (`log`).

New since the first release of 22 December 2026:

- The Colosseum: Battle Royale, Party PvP and guild matches, with ranking and coin shops (see below).
- The event of the Deadlands: the Army of Destruction, three times a day. Off until you switch it on.
- No more lag with many players or bots: database writes, monsters and bots no longer hold each other up.
- Short names over heads; special monsters and +12 gear are told by colour (`name_display`).
- Bagis no longer lose normal attacks in their combo, 35 quests with dead answers and the rice cake exchange work.
- The mailbox works in both directions: letters with an item and DIL, reply, delete (`mail_fee`, `mail_tax` in `config.json`).
- Shouts: a chat line beginning with `!` reaches the whole server.
- Dropping DIL no longer shows the wrong amount, and nothing above 1,000,000,000 DIL is lost in the warehouse or the auction house.
- Item and equipment viewer in the control panel, GM commands `.wipe` and `.mail`, `.item` finds room on every bag page.
- Repaired skills and items: Dead Spark and the like burn what they touch, Ossuary of Blacksmith and others do something again.
- Castle siege: a pendant goes to the guild that did it the most damage.
- Mounts can be swapped while riding, D-Shop wings can be picked by every class, duels hit again.
- Open-world PvP: other players can be attacked with Ctrl on PvP maps. Towns and the other maps stay peaceful.

## Layout

```
Start Server.bat         starts the server on Windows (works from any folder)
start_server.sh          starts the server on Linux / macOS
Item and Mob Editor.bat  starts the item / mob drop / itemset editor (Windows)
editor/                  editor code (web UI on http://127.0.0.1:8765)
share/                   server-side game tables (maps, spawns, items, skills, quests)
script/                  client script/string tables the server reads
server/
  run_server.py          entry point
  config.json            ports, rates, GM accounts
  dkserver/              server code (includes the web control panel)
  gear_drops.json        option / socket / variant chances of dropped gear (the editor changes them too)
  custom_events/         events of your own, one file each (README there)
  data/                  quest, grade, pet, status and shop tables (the SQLite database is created here on first run)
```

## Quick start (Windows)

1. Install Python 3.8 or newer (https://www.python.org/downloads/, tick "Add python.exe to PATH").
2. Double-click `Start Server.bat` and leave its window open.
3. Start `launch.exe` in the client's folder and log in with any name and password: the account is created on the first login.

**Updating:** stop the server and keep a copy of `server/data/2moons.db` (accounts and characters). If there are files `2moons.db-wal` or `2moons.db-journal` beside it, the server was not
stopped cleanly: they belong to it, copy them too. Unpack the new server into a new folder, put
the database into its `server/data` folder and enter your own settings in the new `server/config.json` again.

`share` and `script` must sit in the root folder (beside `server`). If they are missing, the server
stops at startup and says where to put them. `data\share` + `data\script` (the client's own layout) is
also accepted, and the `DEKARON_DATA` environment variable can point at another folder holding both.

## Running

Needs Python 3.8 or newer (tested with 3.13 on Windows and 3.12 on Ubuntu). No extra packages.

**Windows:** double-click `Start Server.bat`.

**Linux:**

```sh
sudo apt install python3        # if Python is not installed yet
chmod +x start_server.sh        # once, if the execute bit was lost when copying
./start_server.sh
```

Either way you can also run `cd server` then `python3 run_server.py`.

Point the client's `data\share\loginlist.csv` and `channellist.csv` at the server's address, ports `17880`
(login) and `15005` (game). The copies in `share` already point at `127.0.0.1`.

| Port  | Service                                         |
|-------|-------------------------------------------------|
| 17880 | Login server                                    |
| 15005 | Game server                                     |
| 8080  | Web control panel: http://127.0.0.1:8080        |
| 15099 | Admin console (localhost only)                  |

Everything binds to 127.0.0.1, so only clients on the same machine can connect. To accept clients from
other machines (for example a Linux box running the server for a Windows PC running the client), set `host`
to `0.0.0.0` in `server/config.json` and point the client's `loginlist.csv` / `channellist.csv` at that IP. Accounts are created automatically on first login (`auto_create_accounts`).

## GM / staff accounts

No account has GM rights by default. To grant them, list account names in `server/config.json`:

```json
"gm_accounts": ["myaccount"],
"staff_accounts": {"myaccount": "dev"}
```

Roles, highest first: `dev`, `gm`, `opr`, `vgm`. GM commands are typed in chat starting with `.` (for example `.god`, `.spawn`, `.tp`).

## Settings in server/config.json

| Setting | Meaning |
|---------|---------|
| `rates` | EXP, drop and DIL rates; `points`: Grade and Purchase Points of monsters (`1` as in Action 11, `2` double, `0` none) |
| `max_chars_per_account` | characters per account, 6 at most (the client shows no more) |
| `auto_learn_skills` | `true`: characters learn every skill of their class and level by themselves; `false`: from skill books |
| `monster_damage_rate` | scales everything monsters do to players |
| `max_mob_aggro` | how many monsters follow one player at once |
| `mob_chase_range` | tiles between a monster and its target at which it gives up; it follows any distance from its home |
| `bots` | player bots: `enabled`, how many there are (`population`) and how many are online (`min_online` - `max_online`) |
| `voice_chat` | `{"enabled": true, "radius": 16}`: voice chat between players nearby and in a party |
| `mail_fee`, `mail_tax` | postage: DIL for each letter (1000) and percent of the DIL inside (1) |
| `events_on_start` | events that run from the start, for example `["deadland"]`; all others wait until they are switched on |
| `colosseum` | see below |
| `name_display` | what names say in the game, see below |
| `party_pvp` | see below |
| `log` | what the server log holds, see below |
| `packet_log` | `true`: every packet goes into the log, for looking for errors only: it slows a full server down |

Restart the server after a change.

### Names over heads, special monsters and +12 gear (`name_display`)

| Key | Values | Meaning |
|-----|--------|---------|
| `level` | `true` / `false` | "Lv. 50" before a player's name |
| `rebirth` | `true` / `false` | "[R2]" before it |
| `staff` | `true` / `false` | "[GM]", "[DEV]" .. before it |
| `rank` | `true` / `false` | the rank (Grade) in a line of its own above the name |
| `monster_variants` | `"colour"`, `"text"`, `"both"`, `"off"` | Gold, Silver, Copper, Fire, Poison, Giant, Small .. monsters: name in that colour, or "[Gold]" over it |
| `upgrade_colours` | `"colour"`, `"text"`, `"both"`, `"off"` | +12 gear: name in the colour of its glow, or "+12 Deep Green" written out |

Without these lines only the character name is shown and the rest is told by colour. They can also be changed while the server runs: in the control panel
(Rates tab, "Name Display") or in chat with `.names`, for example `.names level on` or `.names monster_variants text`. Both write the change into `config.json`.

### What the server log holds (`log`)

| Key | Default | Lines |
|-----|---------|-------|
| `skills` | `false` | every skill and hit |
| `world` | `false` | attacks, movement, NPC talks, portals |
| `inventory` | `false` | every item moved, picked up or used |
| `quests`, `bots`, `economy`, `chat` | `true` | quests, player bots, trades and shops, chat |
| `file` | `true` | write `server/logs/server.log` at all |
| `file_mb` | `20` | a full file is put aside, three old ones are kept |

Errors, warnings, logins, GM commands and events are always written. While the server runs: control panel (Rates tab, "Server Log") or `.log` in chat, for example `.log skills on`.
For looking for an error switch everything on for a while.

## Grade Points, Purchase Points and ranks

- Bosses, named monsters and the monsters of dungeons and events give both, 690 kinds with the values of Action 11 (`server/data/monster_points.json`: Grade Points, least and most
  Purchase Points, chance in 1/100000). Ordinary monsters give none. A party near the kill shares them.
- DK Square, some quests and the Crespo Abyss give points too.
- The rank follows the Grade Points and the level: `server/data/a11_grade.csv`. It stands in the Stats window and above the name.

## Party PvP

Click a player, open the menu with the arrow beside the name and choose **Party PvP**, below PvP. Choose arena, time and stake, then Challenge.

- Without a party it is one against one; in a party only the leader can ask or answer, and every member is asked whether to come. Up to 6 a side.
- Four arenas, 15 / 30 / 60 minutes. 30 seconds to get ready, then the wall falls. The last side standing wins; nobody gets up again.
- A stake (100 to 99,999 DIL) is paid by everybody and goes to the winners. Who leaves the match loses it. A draw gives it back.
- Player bots accept too, without a stake.

`"party_pvp": {"open": true, "stakes": true}` in `config.json` switches it, or only the stakes, off.

## Colosseum

Any town teleporter leads to the Colosseum Lobby (100 DIL). From level 76 on; people of about the same level meet each other (seven classes).

- **Lawrence**: Battle Royale, 2 to 8 players. **Leonard**: Party PvP, two parties of 2 or of 3 to 5; the leader registers. **Ferdianand**: guild match, up to 7 a side.
- The statue shows the best fighters. Matches give B Coins and P Coins for the two shops in the lobby.
- Who waits longer than `wait_s` seconds gets player bots as opponents.

`"colosseum": {"open": true, "bots": true, "wait_s": 60, "royale_least": 2, "guild_least": 3}` in `config.json` changes it; without the line these values apply.
GMs: `.colosseum` shows who waits and which matches run, `.colosseum royale` + `.colosseum start` begins one at once, `.colosseum next` rings the clock, `.colosseum open` / `close`.

## The Deadlands under attack

`.event on deadland` or the control panel (Events) switches it on. At 07:00, 14:00 and 23:00, by the clock of the PC the server runs on, 300 soldiers have to fall within half an hour;
then Antria in the Deadlands hands out the Token of Destruction for Umbar's Hangout. Hours, number and length can be changed in the panel. `.event do deadland now` begins one in a minute.

## Castle siege (Genoa)

The battle is every **Sunday at 21:00**, by the clock of the PC the server runs on.

- The master of the guild that owns the castle can announce another hour, 10 to 22, in the siege window.
- A GM can type `.siege hour 19` in chat. Either way it counts for the coming battle; after it the hour is 21 again.
- `.siege start 60` begins a battle now, for 60 minutes. At least one attacking guild has to be registered: `.siege join GUILDNAME`.
- `.siege` alone shows the owner, the attackers and when the next battle is. `.siege end` stops one.
- The usual hour (21) and day are written into `server/dkserver/siege.py`; length and costs of the battle are in `share/siege/config.csv` (`WARTIME`, in seconds).

## Web control panel

Starts with the server at http://127.0.0.1:8080: online players, characters, accounts, logs,
announcements, events, item grants and formula.ini.

## Item & mob editor

Double-click `Item and Mob Editor.bat`; it opens http://127.0.0.1:8765 in your browser. It edits
monster stats and drop slots (`share/creature/monster.csv`), itemsets (`share/item/itemset.csv`) and item
stats (`share/item/item*.csv`). A backup (`*.before_drop_editor.bak`) is written before a table is first
changed. Restart the server to load edits. The client has its own copy of these tables: copy the files you edited into the
client's `data/share` as well, so both show the same.

3D model previews need the game client's model files: set `client_data_path` in `server/config.json`
to the client's data folder, for example `"C:\\Games\\2Moons\\data"`. Textures need Pillow, which the
.bat installs on first run. Without them the editor still edits every table.

