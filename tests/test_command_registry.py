"""What the bot registers with Discord: valid, complete, and with the admin commands in the admin server only.

These tests import bot.py in a separate process (the way Discord's command sync sees it), because a bad
description (over 100 characters) makes the WHOLE sync fail and leaves every command stale.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRELUDE = ("import sys, json, logging, asyncio\nlogging.disable(logging.CRITICAL)\nsys.argv = ['bot.py']\n"
           "import bot as b\nimport discord\n")

ADMIN_COMMANDS = {
    "setauditchannel", "clearauditchannel", "showauditconfig", "botservers", "resetcorruption", "resynccommands",
    "askfeedback",
}
# open to everyone in every server (they act on all servers, so each use is logged with who ran it)
MAINTENANCE_COMMANDS = {"schedulemaintenance", "clearmaintenance", "forcemaintenance"}
REMOVED = {
    "chemistry", "mapstats", "reportcheater", "bestsquad", "matches", "refreshranked", "updateranked", "postnow",
    "posthighlights", "achievements", "streaks", "weeklyawards", "pingtoggle", "linkme", "linkplayer", "unlinkme",
    "links", "rankedsquad", "rankedduo", "rankedsolo", "rankedsquadfpp", "rankedduofpp", "rankedsolofpp",
}


def run_bot(code: str) -> dict:
    env = dict(os.environ, DISCORD_TOKEN="x.y.z", PUBG_API_KEY="k")
    proc = subprocess.run([sys.executable, "-c", PRELUDE + code], capture_output=True, text=True, cwd=ROOT, env=env, timeout=180)
    assert proc.returncode == 0, proc.stderr[-2500:]
    return json.loads(proc.stdout.strip().splitlines()[-1])


def registry() -> dict:
    return run_bot('''
tree = b.bot.tree
glob = tree._get_all_commands(guild=None)
admin = list(tree._guild_commands.get(b.ADMIN_SERVER_ID, {}).values())
print(json.dumps({"admin_id": b.ADMIN_SERVER_ID,
                  "global": [[c.name, c.description] for c in glob],
                  "admin": [[c.name, c.description] for c in admin]}))
''')


def test_every_command_is_valid_for_discord():
    data = registry()
    for name, description in data["global"] + data["admin"]:
        assert 1 <= len(name) <= 32, name
        assert 1 <= len(description) <= 100, f"/{name}: description is {len(description)} characters (Discord's limit is 100)"
    assert len(data["global"]) <= 100 and len(data["admin"]) <= 100


def test_the_admin_commands_exist_only_in_the_admin_server():
    data = registry()
    global_names = {n for n, _ in data["global"]}
    admin_names = {n for n, _ in data["admin"]}
    assert admin_names == ADMIN_COMMANDS
    assert not ADMIN_COMMANDS & global_names, "an admin command is also registered for every server"
    assert data["admin_id"] == 1539320166318481459


def test_the_maintenance_commands_are_available_in_every_server():
    data = registry()
    global_names = {n for n, _ in data["global"]}
    admin_names = {n for n, _ in data["admin"]}
    assert MAINTENANCE_COMMANDS <= global_names
    assert not MAINTENANCE_COMMANDS & admin_names
    descriptions = dict(data["global"])
    assert not any("[Admin]" in descriptions[n] for n in MAINTENANCE_COMMANDS)
    # each server looks after its own notices: the commands must not promise to reach other servers
    assert all("this server" in descriptions[n] for n in MAINTENANCE_COMMANDS)
    assert not any("every server" in descriptions[n] for n in MAINTENANCE_COMMANDS)


def test_admin_commands_are_labelled_as_admin():
    data = registry()
    assert all("[Admin]" in description for _, description in data["admin"])


def test_removed_commands_are_really_gone():
    data = registry()
    names = {n for n, _ in data["global"]} | {n for n, _ in data["admin"]}
    assert not REMOVED & names, sorted(REMOVED & names)


def test_the_commands_people_rely_on_are_still_there():
    names = {n for n, _ in registry()["global"]}
    assert {"clanstats", "lastactive", "dailyhighlights", "ranked", "reportstatus", "runallreports",
            "addprotected", "addtempprotected", "addleadership", "listprotected", "masterystats"} <= names


def test_syncing_sends_both_the_global_and_the_admin_server_commands():
    data = run_bot('''
calls = []
async def fake_sync(guild=None):
    calls.append(None if guild is None else guild.id)
    return [object()] * (60 if guild is None else 10)
b.bot.tree.sync = fake_sync
ok = asyncio.run(b.sync_application_commands())

async def admin_fails(guild=None):
    if guild is not None:
        raise RuntimeError("Missing Access")
    return [object()] * 60
b.bot.tree.sync = admin_fails
failed = asyncio.run(b.sync_application_commands())
print(json.dumps({"calls": calls, "ok": ok, "failed": failed, "admin_id": b.ADMIN_SERVER_ID}))
''')
    assert data["calls"] == [None, data["admin_id"]]      # the global sync, then the admin server's own sync
    assert data["ok"] == [60, 10]
    assert data["failed"] == [60, None]                   # a failed admin sync is reported, not raised


def test_the_only_syncs_in_the_bot_are_inside_that_one_function():
    import ast
    tree = ast.parse((ROOT / "bot.py").read_text(encoding="utf-8"))
    inside, outside = 0, 0
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        for call in [c for c in ast.walk(fn) if isinstance(c, ast.Call) and ast.unparse(c.func) == "bot.tree.sync"]:
            if fn.name == "sync_application_commands":
                inside += 1
            else:
                outside += 1
    assert inside == 2 and outside == 0          # the global sync and the admin-server sync, nowhere else
    assert "await sync_application_commands()" in (ROOT / "bot.py").read_text(encoding="utf-8")
