"""The audit commands can act on another server from the admin server; with no options they work as before."""
import asyncio
import copy
from types import SimpleNamespace

import pytest

import storage
from commands import settings as cmd

ADMIN_USERS = [1]


class Channel:
    def __init__(self, cid, name, can_send=True):
        self.id, self.name, self.mention, self._can_send = cid, name, f"<#{cid}>", can_send

    async def send(self, *a, **k): pass
    def permissions_for(self, member): return SimpleNamespace(send_messages=self._can_send)


class Guild:
    def __init__(self, gid, name, channels):
        self.id, self.name, self.me = gid, name, object()
        self._channels = {c.id: c for c in channels}

    def get_channel(self, cid): return self._channels.get(cid)


class Interaction:
    def __init__(self, guild, channel, client):
        self.guild, self.guild_id, self.channel, self.channel_id = guild, guild.id, channel, channel.id
        self.user = SimpleNamespace(id=1)
        self.client = client
        self.sent, self._done = [], False
        self.response = SimpleNamespace(defer=self._defer, is_done=lambda: self._done)
        self.followup = SimpleNamespace(send=self._send)

    async def _defer(self, *a, **k): self._done = True
    async def _send(self, content=None, **kw): self.sent.append((content, kw))


@pytest.fixture
def world(monkeypatch):
    admin_chan = Channel(100, "admin-audit")
    clan_audit, clan_locked = Channel(200, "audit-log"), Channel(201, "locked", can_send=False)
    admin = Guild(1, "Admin HQ", [admin_chan])
    clan = Guild(2, "Clan ODIN", [clan_audit, clan_locked])
    client = SimpleNamespace(get_guild=lambda gid: {1: admin, 2: clan}.get(gid))
    cfgs = {1: {"language": "en", "audit_channel_id": None}, 2: {"language": "en", "audit_channel_id": 999}}

    async def get_guild(gid): return copy.deepcopy(cfgs[gid])
    async def modify_guild(gid, fn): return fn(cfgs[gid])
    monkeypatch.setattr(storage, "get_guild", get_guild)
    monkeypatch.setattr(storage, "modify_guild", modify_guild)
    return SimpleNamespace(admin=admin, clan=clan, admin_chan=admin_chan, clan_audit=clan_audit, client=client, cfgs=cfgs)


def run(coro):
    return asyncio.run(coro)


def at_admin(w):
    return Interaction(w.admin, w.admin_chan, w.client)


def test_with_no_options_it_still_works_on_this_server_exactly_as_before(world):
    i = at_admin(world)
    run(cmd.setauditchannel_impl(i, ADMIN_USERS))
    assert world.cfgs[1]["audit_channel_id"] == 100 and world.cfgs[2]["audit_channel_id"] == 999
    assert "**Admin HQ**" not in i.sent[0][0]                     # no server name when it is this server
    i = at_admin(world)
    run(cmd.clearauditchannel_impl(i, ADMIN_USERS))
    assert world.cfgs[1]["audit_channel_id"] is None


def test_setting_another_servers_audit_channel_from_the_admin_server(world):
    i = at_admin(world)
    run(cmd.setauditchannel_impl(i, ADMIN_USERS, server_id="2", channel_id="200"))
    assert world.cfgs[2]["audit_channel_id"] == 200               # the other server changed
    assert world.cfgs[1]["audit_channel_id"] is None              # the admin server did not
    assert i.sent[0][0].startswith("**Clan ODIN**") and "<#200>" in i.sent[0][0]


def test_showing_and_clearing_another_server(world):
    i = at_admin(world)
    run(cmd.showauditconfig_impl(i, ADMIN_USERS, server_id="2"))
    assert i.sent[0][0].startswith("**Clan ODIN**") and "ID: 999" in i.sent[0][0]
    i = at_admin(world)
    run(cmd.clearauditchannel_impl(i, ADMIN_USERS, server_id="2"))
    assert world.cfgs[2]["audit_channel_id"] is None and i.sent[0][0].startswith("**Clan ODIN**")
    i = at_admin(world)
    run(cmd.showauditconfig_impl(i, ADMIN_USERS))                  # this server, as before
    assert not i.sent[0][0].startswith("**")


@pytest.mark.parametrize("server_id,channel_id,expected", [
    ("2", None, "give both server_id and channel_id"),
    ("abc", "200", "numeric ID of a server"),
    ("77", "200", "not in a server with ID 77"),
    ("2", "xyz", "numeric ID of a channel"),
    ("2", "555", "can't find a text channel"),
    ("2", "201", "can't post in #locked"),
])
def test_bad_input_gets_a_clear_message_and_changes_nothing(world, server_id, channel_id, expected):
    before = copy.deepcopy(world.cfgs)
    i = at_admin(world)
    run(cmd.setauditchannel_impl(i, ADMIN_USERS, server_id=server_id, channel_id=channel_id))
    assert expected in i.sent[0][0] and i.sent[0][1].get("ephemeral") is True
    assert world.cfgs == before


def test_clear_and_show_reject_an_unknown_server(world):
    for impl in (cmd.clearauditchannel_impl, cmd.showauditconfig_impl):
        before = copy.deepcopy(world.cfgs)
        i = at_admin(world)
        run(impl(i, ADMIN_USERS, server_id="77"))
        assert "not in a server with ID 77" in i.sent[0][0] and world.cfgs == before


def test_a_channel_id_alone_means_a_channel_in_this_server(world):
    admin_other = Channel(101, "more-audit")
    world.admin._channels[101] = admin_other
    i = at_admin(world)
    run(cmd.setauditchannel_impl(i, ADMIN_USERS, channel_id="101"))
    assert world.cfgs[1]["audit_channel_id"] == 101
