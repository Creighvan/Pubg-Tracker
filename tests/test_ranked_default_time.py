"""The daily ranked report must not crash for servers that never set a time, and one crash must not silence a loop."""
import asyncio
from datetime import datetime, timedelta, timezone

import discord
import pytest
from discord.ext import tasks

from modules.embeds import build_report_status_embed
from modules.utils import RANKED_DEFAULT_UTC

H, M = RANKED_DEFAULT_UTC


@pytest.fixture
def sched(monkeypatch):
    monkeypatch.setenv("DISCORD_TOKEN", "x.y.z")
    monkeypatch.setenv("PUBG_API_KEY", "k")
    import modules.scheduler as s
    return s


def at(minutes, day=8):
    return datetime(2026, 11, day, H, M, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes, seconds=7)


def _run_ranked(sched, monkeypatch, cfgs, when):
    import modules.utils as utils
    fetched = []

    class Chan:
        async def fetch_message(self, mid): raise discord.NotFound(type("R", (), {"status": 404, "reason": "x"})(), "gone")
        async def send(self, embed=None): return type("M", (), {"id": 1})()

    async def ids(): return list(cfgs)
    async def get(gid): return cfgs[gid]
    async def modify(gid, fn): fn(cfgs[gid])
    async def lookup(cid, gid=None): return Chan()
    async def fetch(gid, queue=None):
        fetched.append(gid)
        return discord.Embed(title="Ranked"), [1, 2]
    async def audit(*a, **k): pass
    async def status(*a, **k): pass

    for name, value in (("all_guild_ids", ids), ("get_guild", get), ("modify_guild", modify)):
        monkeypatch.setattr(sched.storage, name, value)
    monkeypatch.setattr(sched, "_get_channel_cached", lookup)
    monkeypatch.setattr(sched, "fetch_ranked_report", fetch)
    monkeypatch.setattr(sched, "send_audit_log", audit)
    monkeypatch.setattr(sched, "_record_status_event", status)

    class D(datetime):
        @classmethod
        def now(cls, tz=None): return when

    monkeypatch.setattr(sched, "datetime", D)
    monkeypatch.setattr(utils, "datetime", D)
    asyncio.run(sched.auto_ranked.coro())
    return fetched


def cfg(**kw):
    base = {"ranked_enabled": True, "post_channel_id": 5, "ranked_hour_utc": None, "ranked_minute_utc": 0,
            "ranked_posted_at": at(5, 7).isoformat()}                                 # posted just after yesterday's slot
    base.update(kw)
    return base


def test_a_server_that_never_set_a_time_gets_the_default_instead_of_a_crash(sched, monkeypatch):
    # storage saves an unset time as None. This used to raise TypeError and stop the whole loop.
    assert _run_ranked(sched, monkeypatch, {1: cfg()}, at(3)) == [1]


def test_before_the_default_time_nothing_runs(sched, monkeypatch):
    assert _run_ranked(sched, monkeypatch, {1: cfg()}, at(-20)) == []


def test_one_server_without_a_time_does_not_stop_the_others(sched, monkeypatch):
    cfgs = {1: cfg(ranked_hour_utc=H, ranked_minute_utc=M), 2: cfg(), 3: cfg(ranked_hour_utc=H, ranked_minute_utc=M)}
    assert _run_ranked(sched, monkeypatch, cfgs, at(3)) == [1, 2, 3]


def test_a_set_hour_with_no_minute_means_minute_zero(sched, monkeypatch):
    c = cfg(ranked_hour_utc=H, ranked_minute_utc=None)
    assert _run_ranked(sched, monkeypatch, {1: c}, at(-1)) == [1]               # H:00 has passed by H:29


def test_the_status_page_shows_the_same_default():
    c = {"post_channel_id": 5, "ranked_channel_id": 6}
    value = next(f.value for f in build_report_status_embed(c).fields if "Ranked" in f.name)
    assert f"Daily at {H:02d}:{M:02d} UTC (updates in place)" in value


def test_a_crashed_loop_is_logged_and_started_again(sched, monkeypatch):
    monkeypatch.setattr(sched, "CRASH_RESTART_DELAY_SECONDS", 0.05)
    runs = []

    @tasks.loop(seconds=0.02)
    async def flaky():
        runs.append(1)
        if len(runs) == 1:
            raise TypeError("a bad value for one server")

    async def scenario():
        sched._start_loop(flaky, "flaky")
        await asyncio.sleep(0.6)
        alive = flaky.is_running()
        flaky.cancel()
        return alive

    assert asyncio.run(scenario()) is True and len(runs) >= 2


def test_crash_recovery_is_installed_only_once_per_loop(sched):
    @tasks.loop(seconds=1)
    async def quiet():
        pass

    sched._install_crash_recovery(quiet, "quiet")
    first = quiet._error
    sched._install_crash_recovery(quiet, "quiet")
    assert quiet._error is first
