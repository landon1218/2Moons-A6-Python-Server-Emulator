"""Locates the game data folders (share/ and script/) relative to this install, so the server runs
from any folder on any PC.

Searched in order (the first folder holding both share/ and script/ wins):
  <server root>/            e.g. "2Moons A6 Server Python/share", ".../script"
  <server root>/data/       client-style layout: ".../data/share", ".../data/script"
  server/                   next to run_server.py
  server/data/
<server root> is the folder that contains server/. Set DEKARON_DATA to point somewhere else."""
import os

SERVER_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.dirname(SERVER_DIR)


def _candidates():
    env = os.environ.get("DEKARON_DATA")
    if env:
        yield os.path.abspath(env)
    for base in (ROOT_DIR, SERVER_DIR):
        yield base
        yield os.path.join(base, "data")


def _find():
    for d in _candidates():
        if os.path.isdir(os.path.join(d, "share")) and os.path.isdir(os.path.join(d, "script")):
            return d
    return None


DATA_DIR = _find()
# When nothing is found, still point at the expected place so imports work; run_server.check_data()
# stops the server with a clear message before anything reads from it.
_base = DATA_DIR or ROOT_DIR
SHARE = os.path.join(_base, "share")
SCRIPT = os.path.join(_base, "script")


def missing_message():
    return ("\n"
            "  The game data folders 'share' and 'script' were not found.\n"
            "  Copy them (from the client's data folder) into the server's root directory:\n\n"
            "    %s\n"
            "    %s\n\n"
            "  then start the server again.\n" % (os.path.join(ROOT_DIR, "share"), os.path.join(ROOT_DIR, "script")))
