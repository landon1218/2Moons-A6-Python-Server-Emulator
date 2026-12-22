# 2Moons A6 Python Server Emulator

A Python (asyncio + SQLite) login/game server emulator for the 2Moons (Dekaron A6, "ACCLAIM-BMR") client, set up to run locally on 127.0.0.1.

It serves the A6 client with the Dekaron A11 content ported in: 12 classes (Aloken, Dragon Knight, Black Wizard,
Concerra Summoner, Segeuriper, Half Bagi beside the six A6 classes), A11 maps, quests, dungeons, items and sets,
Trans-Up, Crespo Abyss, DK Square, castle siege, parties, grades, auction house, commissions, sealing, options and
shields.  The client side of that (A11 windows in `a11ui.dll`, the patched `Dekaron.exe`, the client data) is in the
full game package, not in this repository.

New since 17 December 2026:

- Damage, block, critical hits and resistances follow the original servers' formulas; worn armour counts.
- Monsters can be gathered: they follow their target until it is too far away or changes maps. The normal swings of the A11 classes hit everything near.
- Upgrades to +12, towns in festival dress, custom events, voice chat, duels, a quest tracker, missing summons.
- Player bots that level, trade, chat and join parties and guilds (`bots` in `config.json`).
- The first login after a server start no longer throws the player out: all tables are read before the ports open.

An older client can log in, but +10 to +12 items, the festival towns, the quest tracker, voice chat and the new summons need the files of the
full game package.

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

### Full game package (zip)

The zip holds the game and the server in one folder:

```
2Moons/
  launch.exe             starts the game (bin\Dekaron.exe sel0)
  bin/                   the patched Dekaron.exe, a11ui.dll (A11 windows), sound DLLs, settings
  data/                  the client's data; its share/ and script/ are the tables the server reads too
  server/, editor/       as above
  Start Server.bat, Item and Mob Editor.bat, start_server.sh
```

1. Install Python 3.8 or newer (https://www.python.org/downloads/, tick "Add python.exe to PATH").
2. Double-click `Start Server.bat` and leave its window open.
3. Start `launch.exe` (Windows asks for administrator rights: the game needs them; if nothing happens, right-click
   `launch.exe` -> Run as administrator).
4. Log in with any name and password: the account is created on first login.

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
| `rates` | EXP, drop and DIL rates |
| `max_chars_per_account` | characters per account, 6 at most (the client shows no more) |
| `auto_learn_skills` | `true`: characters learn every skill of their class and level by themselves; `false`: from skill books |
| `monster_damage_rate` | scales everything monsters do to players |
| `max_mob_aggro` | how many monsters follow one player at once |
| `mob_chase_range` | tiles between a monster and its target at which it gives up; it follows any distance from its home |
| `bots` | player bots: `enabled`, how many there are (`population`) and how many are online (`min_online` - `max_online`) |
| `voice_chat` | `{"enabled": true, "radius": 16}`: voice chat between players nearby and in a party (needs the client of the full game package) |

Restart the server after a change.

## Castle siege (Genoa)

The battle is every **Sunday at 21:00**, by the clock of the PC the server runs on.

- The master of the guild that owns the castle can announce another hour, 10 to 22, in the siege window.
- A GM can type `.siege hour 19` in chat. Either way it counts for the coming battle; after it the hour is 21 again.
- `.siege start 60` begins a battle now, for 60 minutes. At least one attacking guild has to be registered: `.siege join GUILDNAME`.
- `.siege` alone shows the owner, the attackers and when the next battle is. `.siege end` stops one.
- The usual hour (21) and day are written into `server/dkserver/siege.py`; length and costs of the battle are in `share/siege/config.csv` (`WARTIME`, in seconds).

The game client is not in this repository (see "Full game package" above).

## Web control panel

Starts with the server at http://127.0.0.1:8080: online players, characters, accounts, logs,
announcements, events, item grants and formula.ini.

## Item & mob editor

Double-click `Item and Mob Editor.bat`; it opens http://127.0.0.1:8765 in your browser. It edits
monster stats and drop slots (`share/creature/monster.csv`), itemsets (`share/item/itemset.csv`) and item
stats (`share/item/item*.csv`). A backup (`*.before_drop_editor.bak`) is written before a table is first
changed. Restart the server to load edits. In the full game package the editor works on the client's
`data/share` directly, so client and server stay the same; with a separate server copy, copy edited tables that the
client also reads into the client's `data/share` as well.

3D model previews need the game client's model files (found by themselves in the full game package). Otherwise set `client_data_path` in `server/config.json`
to the client's data folder, for example `"C:\\Games\\2Moons\\data"`. Textures need Pillow, which the
.bat installs on first run. Without them the editor still edits every table.

