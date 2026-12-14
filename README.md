# 2Moons A6 Python Server Emulator

A Python (asyncio + SQLite) login/game server emulator for the 2Moons (Dekaron A6, "ACCLAIM-BMR") client, set up to run locally on 127.0.0.1.

## Layout

```
Start Server.bat         starts the server (works from any folder)
Item and Mob Editor.bat  starts the item / mob drop / itemset editor
editor/                  editor code (web UI on http://127.0.0.1:8765)
share/                   server-side game tables (maps, spawns, items, skills, quests)
script/                  client script/string tables the server reads
server/
  run_server.py          entry point
  config.json            ports, rates, GM accounts
  dkserver/              server code (includes the web control panel)
  data/                  quest tables (the SQLite database is created here on first run)
```

`share` and `script` must sit in the root folder (beside `server`). If they are missing, the server
stops at startup and says where to put them. `data\share` + `data\script` (the client's own layout) is
also accepted, and the `DEKARON_DATA` environment variable can point at another folder holding both.

## Running

1. Install Python 3 (tested with 3.13; no extra packages needed).
2. Double-click `Start Server.bat` (or `cd server` then `python run_server.py`).
3. Point the client's `data\share\loginlist.csv` and `channellist.csv` at `127.0.0.1`, ports `17880` (login) and `15005` (game). The copies in `share` already have these entries.

| Port  | Service                                         |
|-------|-------------------------------------------------|
| 17880 | Login server                                    |
| 15005 | Game server                                     |
| 8080  | Web control panel: http://127.0.0.1:8080        |
| 15099 | Admin console (localhost only)                  |

Everything binds to 127.0.0.1. Accounts are created automatically on first login (`auto_create_accounts`).

## GM / staff accounts

No account has GM rights by default. To grant them, list account names in `server/config.json`:

```json
"gm_accounts": ["myaccount"],
"staff_accounts": {"myaccount": "dev"}
```

Roles, highest first: `dev`, `gm`, `opr`, `vgm`. GM commands are typed in chat starting with `.` (for example `.god`, `.spawn`, `.tp`).

The game client itself is not included.

## Web control panel

Starts with the server at http://127.0.0.1:8080: online players, characters, accounts, logs,
announcements, events, item grants and formula.ini.

## Item & mob editor

Double-click `Item and Mob Editor.bat`; it opens http://127.0.0.1:8765 in your browser. It edits
monster stats and drop slots (`share/creature/monster.csv`), itemsets (`share/item/itemset.csv`) and item
stats (`share/item/item*.csv`). A backup (`*.before_drop_editor.bak`) is written before a table is first
changed. Restart the server to load edits. Copy edited tables that the client also reads into the
client's `data/share` as well.

3D model previews need the game client's model files. Set `client_data_path` in `server/config.json`
to the client's data folder, for example `"C:\\Games\\2Moons\\data"`. Textures need Pillow, which the
.bat installs on first run. Without them the editor still edits every table.

