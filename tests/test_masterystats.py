"""/masterystats: honest time estimate, one run per server, and the result (or the failure) is always posted."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = '''
import sys, json, logging, asyncio
logging.disable(logging.CRITICAL)
sys.argv = ["bot.py"]
import bot as b
import discord
import modules.scheduler as sch

sent, posts, state = [], [], {"mode": "ok", "players": []}

class Resp:
    async def send_message(self, content, ephemeral=False):
        sent.append(content)

class Inter:
    def __init__(self, gid=1):
        self.guild_id, self.channel_id, self.response = gid, 5, Resp()

class Chan:
    async def send(self, content=None, **kw):
        posts.append(content if content is not None else "embed")

async def get_guild(gid): return {"players": list(state["players"])}
async def lookup(cid, gid=None): return Chan()
async def fetch(gid, name):
    if state["mode"] == "error": raise RuntimeError("boom")
    if state["mode"] == "none": return None
    return (discord.Embed(title="Mastery"), [])

b.storage.get_guild = get_guild
sch._get_channel_cached = lookup
b.fetch_mastery_report = fetch
b.pubg._minimum_gap = 7

async def finish():
    await asyncio.gather(*list(b._mastery_tasks))

async def scenario():
    out = {}
    await b.masterystats.callback(Inter()); out["no_players"] = sent[-1]
    state["players"] = ["p%d" % i for i in range(74)]
    await b.masterystats.callback(Inter()); out["start_74"] = sent[-1]
    await b.masterystats.callback(Inter()); out["while_running"] = sent[-1]
    await b.masterystats.callback(Inter(gid=2)); out["other_server_is_allowed"] = sent[-1]
    await finish()
    out["posts_after_ok"] = list(posts); out["running_after_ok"] = sorted(b._mastery_running)
    state["players"] = ["p%d" % i for i in range(14)]
    await b.masterystats.callback(Inter()); out["start_14"] = sent[-1]
    await finish()
    posts.clear(); state["mode"] = "none"
    await b.masterystats.callback(Inter()); await finish(); out["posts_none"] = list(posts)
    posts.clear(); state["mode"] = "error"
    await b.masterystats.callback(Inter()); await finish(); out["posts_error"] = list(posts); out["running_after_error"] = sorted(b._mastery_running)
    return out

print(json.dumps(asyncio.run(scenario())))
'''


def result() -> dict:
    env = dict(os.environ, DISCORD_TOKEN="x.y.z", PUBG_API_KEY="k")
    proc = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, cwd=ROOT, env=env, timeout=180)
    assert proc.returncode == 0, proc.stderr[-2500:]
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_the_estimate_comes_from_the_real_roster_size():
    r = result()
    assert "74 tracked players" in r["start_74"] and "17 minute" in r["start_74"]       # 74 players x 2 requests x 7 s
    assert "14 tracked players" in r["start_14"] and "3 minute" in r["start_14"]
    assert "77" not in r["start_74"] and "35 minutes" not in r["start_74"]               # the old hard-coded numbers


def test_an_empty_roster_is_explained():
    assert "No players are tracked" in result()["no_players"]


def test_only_one_run_per_server_at_a_time():
    r = result()
    assert "already running" in r["while_running"]
    assert "Processing mastery data for 74" in r["other_server_is_allowed"]               # another server is not blocked


def test_the_report_is_posted_and_the_lock_is_released():
    r = result()
    assert r["posts_after_ok"].count("embed") == 2 and r["running_after_ok"] == []        # server 1 and server 2 each got theirs


def test_no_data_and_failures_are_posted_instead_of_vanishing():
    r = result()
    assert r["posts_none"] == ["No mastery data was found for the tracked players."]
    assert len(r["posts_error"]) == 1 and r["posts_error"][0].startswith("❌ The mastery report could not be completed")
    assert r["running_after_error"] == []                                                  # a failure never leaves the server locked
