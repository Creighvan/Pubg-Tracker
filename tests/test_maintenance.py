"""Tests for modules/maintenance.py: detection, restart-safe state, scheduled reminder, posting."""
import asyncio
import copy
from datetime import datetime, timedelta, timezone

import pytest

import modules.maintenance as m


@pytest.fixture(autouse=True)
def fresh_state(tmp_path, monkeypatch):
    # modules.scheduler (imported lazily by some tests) reads these when first imported
    monkeypatch.setenv("DISCORD_TOKEN", "test-token")
    monkeypatch.setenv("PUBG_API_KEY", "test-key")
    monkeypatch.setattr(m, "STATE_FILE", str(tmp_path / "maintenance_state.json"))
    m.MAINTENANCE_STATE.update(
        is_maintenance=False, down_since=None, consecutive_failures=0,
        consecutive_successes=0, last_check=None,
    )
    yield


def run(coro):
    return asyncio.run(coro)


def _signals(monkeypatch, steam, status_ok=True, data_ok=True):
    async def _steam(): return steam
    async def _status(): return status_ok
    async def _data(): return data_ok
    monkeypatch.setattr(m, "get_steam_player_count", _steam)
    monkeypatch.setattr(m, "check_pubg_api_status", _status)
    monkeypatch.setattr(m, "check_pubg_api_data", _data)


# ---------- detection ----------
@pytest.mark.parametrize("steam,status_ok,data_ok,expected", [
    (240_000, True, True, False),    # normal small-hours count
    (700_000, True, True, False),    # peak
    (18_009, True, True, True),      # real maintenance reading, API still answering
    (80_000, True, True, True),      # partial recovery: still treated as down
    (240_000, False, False, False),  # API trouble alone, Steam normal: not maintenance
    (None, False, False, True),      # Steam unavailable AND API down
    (None, True, True, False),       # Steam unavailable but API fine
])
def test_detection(monkeypatch, steam, status_ok, data_ok, expected):
    _signals(monkeypatch, steam, status_ok, data_ok)
    is_down, _ = run(m.check_maintenance_status())
    assert is_down is expected


# ---------- state survives a restart ----------
def test_corrupt_state_file_is_ignored():
    with open(m.STATE_FILE, "w") as f:
        f.write("{not json")
    m._load_state()
    assert m.MAINTENANCE_STATE["is_maintenance"] is False


def test_restart_during_maintenance_still_posts_back_online(monkeypatch):
    """Bot restarts mid-maintenance; when servers return it must post 'back online' with the real downtime."""
    down_since = datetime.now(timezone.utc) - timedelta(hours=3, minutes=5)
    m.MAINTENANCE_STATE.update(is_maintenance=True, down_since=down_since)
    m._save_state()
    m.MAINTENANCE_STATE.update(is_maintenance=False, down_since=None)   # what a restart does
    m._load_state()

    posts = []
    async def _post(embed, scheduled=False): posts.append(embed.title)
    monkeypatch.setattr(m, "post_maintenance_notification", _post)
    _signals(monkeypatch, 250_000)

    import modules.scheduler as sched
    async def _recover(): pass
    monkeypatch.setattr(sched, "trigger_maintenance_recovery", _recover)

    run(m._maintenance_tick()); run(m._maintenance_tick())
    assert posts == ["✅ PUBG Servers Back Online"]
    assert m.MAINTENANCE_STATE["is_maintenance"] is False
    assert run(m.calculate_downtime(down_since)).startswith("3h")


def test_restart_during_maintenance_does_not_repost_detected(monkeypatch):
    m.MAINTENANCE_STATE.update(is_maintenance=True, down_since=datetime.now(timezone.utc) - timedelta(hours=1))
    m._save_state(); m._load_state()
    posts = []
    async def _post(embed, scheduled=False): posts.append(embed.title)
    monkeypatch.setattr(m, "post_maintenance_notification", _post)
    _signals(monkeypatch, 18_000)
    for _ in range(5):
        run(m._maintenance_tick())
    assert posts == []   # already in maintenance: no second "detected" notice


# ---------- scheduled maintenance ----------
# ---------- detected / posting ----------
def test_detected_after_three_failures_posts_once(monkeypatch):
    posts = []
    async def _post(embed, scheduled=False): posts.append(embed.title)
    monkeypatch.setattr(m, "post_maintenance_notification", _post)
    _signals(monkeypatch, 18_009)
    for _ in range(6):
        run(m._maintenance_tick())
    assert posts == ["⚠️ PUBG Servers Under Maintenance"]
    assert m.MAINTENANCE_STATE["is_maintenance"] is True


class _Chan:
    def __init__(self, fail=False): self.sent, self.fail = [], fail
    async def send(self, embed=None):
        if self.fail: raise RuntimeError("403")
        self.sent.append(embed)


def test_post_uses_channel_lookup_and_reports_skips(monkeypatch):
    import discord
    import modules.scheduler as sched
    cfgs = {1: {"maintenance_channel_id": 11}, 2: {"maintenance_channel_id": 22},
            3: {"maintenance_channel_id": 33}, 4: {}}
    chans = {11: _Chan(), 22: None, 33: _Chan(fail=True)}

    async def _ids(): return list(cfgs)
    async def _get(gid): return cfgs[gid]
    async def _lookup(channel_id, guild_id=None): return chans[channel_id]
    monkeypatch.setattr(m.storage, "all_guild_ids", _ids)
    monkeypatch.setattr(m.storage, "get_guild", _get)
    monkeypatch.setattr(sched, "_get_channel_cached", _lookup)

    run(m.post_maintenance_notification(discord.Embed(title="x")))
    assert len(chans[11].sent) == 1          # posted
    assert chans[33].sent == []              # send failed, did not crash the loop


# ---------- state that survives a restart ----------
def test_state_round_trip():
    start = datetime(2026, 11, 8, 22, 0, tzinfo=timezone.utc)
    m.MAINTENANCE_STATE.update(is_maintenance=True, down_since=start)
    m._save_state()
    m.MAINTENANCE_STATE.update(is_maintenance=False, down_since=None)
    m._load_state()
    assert m.MAINTENANCE_STATE["is_maintenance"] is True
    assert m.MAINTENANCE_STATE["down_since"] == start


def test_an_old_shared_schedule_in_the_state_file_is_ignored_safely():
    import json
    with open(m.STATE_FILE, "w") as f:
        json.dump({"is_maintenance": False, "down_since": None,
                   "scheduled_maintenance": {"start_time": "2026-11-08T22:00:00+00:00", "end_time": "2026-11-09T06:00:00+00:00"}}, f)
    m._load_state()
    assert m.MAINTENANCE_STATE["is_maintenance"] is False and "scheduled_maintenance" not in m.MAINTENANCE_STATE


# ---------- every server looks after its own maintenance notices ----------
class Servers:
    """Three servers, each with its own settings and its own maintenance channel."""

    def __init__(self):
        self.cfgs = {
            1: {"maintenance_channel_id": 11, "language": "en"},
            2: {"maintenance_channel_id": 22, "language": "en"},
            3: {"language": "en"},                                   # no maintenance channel set
        }
        self.channels = {11: _Chan(), 22: _Chan()}

    async def all_guild_ids(self): return list(self.cfgs)
    async def get_guild(self, gid): return copy.deepcopy(self.cfgs[gid])
    async def modify_guild(self, gid, fn): return fn(self.cfgs[gid])
    async def lookup(self, channel_id, guild_id=None): return self.channels.get(channel_id)


@pytest.fixture
def servers(monkeypatch):
    import modules.scheduler as sched
    srv = Servers()
    monkeypatch.setattr(m.storage, "all_guild_ids", srv.all_guild_ids)
    monkeypatch.setattr(m.storage, "get_guild", srv.get_guild)
    monkeypatch.setattr(m.storage, "modify_guild", srv.modify_guild)
    monkeypatch.setattr(sched, "_get_channel_cached", srv.lookup)
    return srv


def _soon(minutes):
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def test_scheduling_affects_only_the_server_that_scheduled(servers):
    start = _soon(120)
    result = run(m.set_scheduled_maintenance(1, start, start + timedelta(hours=8)))
    assert result == {"posted": 1, "skipped": 0, "failed": 0}
    assert len(servers.channels[11].sent) == 1 and servers.channels[22].sent == []       # nothing reaches server 2
    assert servers.cfgs[1]["scheduled_maintenance"]["reminded"] is False
    assert servers.cfgs[2].get("scheduled_maintenance") is None and servers.cfgs[3].get("scheduled_maintenance") is None


def test_clearing_affects_only_that_server(servers):
    start = _soon(120)
    run(m.set_scheduled_maintenance(1, start, start + timedelta(hours=8)))
    run(m.set_scheduled_maintenance(2, start, start + timedelta(hours=8)))
    assert run(m.clear_scheduled_maintenance(1)) is True
    assert servers.cfgs[1]["scheduled_maintenance"] is None and servers.cfgs[2]["scheduled_maintenance"] is not None
    assert run(m.clear_scheduled_maintenance(1)) is False                                  # nothing left to clear


def test_each_server_gets_its_own_reminder_at_its_own_time(servers):
    soon, later = _soon(20), _soon(300)
    run(m.set_scheduled_maintenance(1, soon, soon + timedelta(hours=8)))
    run(m.set_scheduled_maintenance(2, later, later + timedelta(hours=8)))
    servers.channels[11].sent.clear(); servers.channels[22].sent.clear()
    run(m._process_scheduled_reminders(datetime.now(timezone.utc)))
    run(m._process_scheduled_reminders(datetime.now(timezone.utc)))
    assert [e.title for e in servers.channels[11].sent] == ["⏰ PUBG Maintenance Starting Soon"]   # once, not every check
    assert servers.channels[22].sent == []                                                         # server 2 is not due yet
    assert servers.cfgs[1]["scheduled_maintenance"]["reminded"] is True


def test_an_ended_schedule_is_forgotten_per_server(servers):
    past = _soon(-600)
    servers.cfgs[1]["scheduled_maintenance"] = {"start_time": past.isoformat(), "end_time": (past + timedelta(hours=8)).isoformat(),
                                                "source": "Manual", "reminded": True}
    future = _soon(900)
    servers.cfgs[2]["scheduled_maintenance"] = {"start_time": future.isoformat(), "end_time": (future + timedelta(hours=8)).isoformat(),
                                                "source": "Manual", "reminded": False}
    run(m._process_scheduled_reminders(datetime.now(timezone.utc)))
    assert servers.cfgs[1]["scheduled_maintenance"] is None and servers.cfgs[2]["scheduled_maintenance"] is not None


def test_a_broken_entry_in_one_server_does_not_stop_the_others(servers):
    servers.cfgs[1]["scheduled_maintenance"] = {"start_time": "garbage", "end_time": "garbage"}
    soon = _soon(15)
    servers.cfgs[2]["scheduled_maintenance"] = {"start_time": soon.isoformat(), "end_time": (soon + timedelta(hours=8)).isoformat(),
                                                "source": "Manual", "reminded": False}
    run(m._process_scheduled_reminders(datetime.now(timezone.utc)))
    assert servers.cfgs[1]["scheduled_maintenance"] is None and len(servers.channels[22].sent) == 1


def test_automatic_notices_still_reach_every_server_that_opted_in(servers):
    import discord
    result = run(m.post_maintenance_notification(discord.Embed(title="PUBG down")))
    assert result == {"posted": 2, "skipped": 0, "failed": 0}                              # servers 1 and 2; server 3 has no channel
    result = run(m.post_maintenance_notification(discord.Embed(title="only one"), guild_id=2))
    assert result["posted"] == 1 and len(servers.channels[22].sent) == 2 and len(servers.channels[11].sent) == 1


def test_scheduled_notices_may_use_their_own_channel(servers):
    servers.cfgs[1]["scheduled_maintenance_channel_id"] = 22
    assert m.maintenance_channel_for(servers.cfgs[1], scheduled=True) == 22
    assert m.maintenance_channel_for(servers.cfgs[1], scheduled=False) == 11
    assert m.maintenance_channel_for(servers.cfgs[3]) is None


# ---------- the three commands ----------
class Interaction:
    def __init__(self, guild_id):
        self.guild_id = guild_id
        self.sent = []
        self.response = type("R", (), {"defer": staticmethod(self._defer)})()
        self.followup = type("F", (), {"send": staticmethod(self._send)})()

    async def _defer(self, *a, **k): pass
    async def _send(self, content=None, **kw): self.sent.append((content, kw))


def _date(hours_ahead):
    when = datetime.now(timezone.utc) + timedelta(hours=hours_ahead)
    return when.strftime("%Y-%m-%d"), when.hour


def test_schedule_command_needs_a_channel_and_only_touches_its_own_server(servers, monkeypatch):
    from commands.settings import clearmaintenance_impl, schedulemaintenance_impl
    day, hour = _date(30)
    i = Interaction(3)
    run(schedulemaintenance_impl(i, day, hour, 4))
    assert "no maintenance channel" in i.sent[0][0] and servers.cfgs[3].get("scheduled_maintenance") is None

    i = Interaction(1)
    run(schedulemaintenance_impl(i, day, hour, 4))
    assert "scheduled for this server" in i.sent[0][0] and "<#11>" in i.sent[0][0]
    assert servers.cfgs[1]["scheduled_maintenance"] and servers.cfgs[2].get("scheduled_maintenance") is None
    assert servers.channels[22].sent == []                                                    # server 2 hears nothing

    i = Interaction(2)
    run(clearmaintenance_impl(i))
    assert "no scheduled maintenance" in i.sent[0][0] and servers.cfgs[1]["scheduled_maintenance"]    # server 1 is untouched
    i = Interaction(1)
    run(clearmaintenance_impl(i))
    assert "was cleared" in i.sent[0][0] and servers.cfgs[1]["scheduled_maintenance"] is None


def test_schedule_command_keeps_its_checks(servers):
    from commands.settings import schedulemaintenance_impl
    past_day, past_hour = _date(-30)
    i = Interaction(1)
    run(schedulemaintenance_impl(i, past_day, past_hour, 4))
    assert "must be in the future" in i.sent[0][0]
    day, hour = _date(30)
    i = Interaction(1)
    run(schedulemaintenance_impl(i, day, hour, 24 * 8))
    assert "cannot exceed 7 days" in i.sent[0][0]


def test_force_command_posts_only_in_the_servers_own_channel(servers, monkeypatch):
    from commands.settings import forcemaintenance_impl

    async def players(): return 250_000
    monkeypatch.setattr(m, "get_steam_player_count", players)

    i = Interaction(3)
    run(forcemaintenance_impl(i, "down"))
    assert "no maintenance channel" in i.sent[0][0]
    i = Interaction(1)
    run(forcemaintenance_impl(i, "sideways"))
    assert "Invalid status" in i.sent[0][0]

    i = Interaction(1)
    run(forcemaintenance_impl(i, "down"))
    assert "posted in <#11>" in i.sent[0][0]
    assert len(servers.channels[11].sent) == 1 and servers.channels[22].sent == []             # nothing goes to server 2
    assert "under maintenance" in servers.channels[11].sent[0].description

    i = Interaction(2)
    run(forcemaintenance_impl(i, "ONLINE"))
    assert "back online" in servers.channels[22].sent[0].description and len(servers.channels[11].sent) == 1
