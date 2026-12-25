"""
Settings command implementations for PUBG Tracker bot.
"""

import logging
import storage
import translations
import discord
from modules.utils import discord_time

logger = logging.getLogger(__name__)


async def setgamemode_impl(interaction, mode):
    """Implementation of setgamemode command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")

    def modifier(guild_cfg):
        guild_cfg["game_mode"] = mode.value
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "mode_set").format(mode=mode.value))


async def setchannel_impl(interaction):
    """Implementation of setchannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["post_channel_id"] = interaction.channel_id
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "digest_channel_set").format(channel=interaction.channel.mention, schedule="at the configured time"))


async def setinterval_impl(interaction, hours):
    """Implementation of setinterval command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["post_interval_hours"] = hours
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "interval_set").format(hours=hours))


async def setdigesttime_impl(interaction, hour, minute):
    """Implementation of setdigesttime command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["digest_hour_utc"] = hour
        guild_cfg["digest_minute_utc"] = minute
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "digest_time_set").format(hour=hour, minute=minute))


async def setactivitychannel_impl(interaction):
    """Implementation of setactivitychannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["last_activity_channel_id"] = interaction.channel_id
        guild_cfg["activity_enabled"] = True
        guild_cfg["last_activity_message_id"] = None
    await storage.modify_guild(interaction.guild_id, modifier)
    
    await interaction.followup.send(translations.get_translation(lang, "activity_channel_set", channel=interaction.channel.mention))


async def setrankedchannel_impl(interaction):
    """Implementation of setrankedchannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["ranked_channel_id"] = interaction.channel_id
        guild_cfg["ranked_enabled"] = True
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "ranked_channel_set", channel=interaction.channel.mention))


async def setrankedqueue_impl(interaction, queue):
    """Implementation of setrankedqueue command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["ranked_queue"] = queue.value
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "ranked_queue_set").format(queue=queue.value))


async def sethighlightschannel_impl(interaction):
    """Implementation of sethighlightschannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["highlights_channel_id"] = interaction.channel_id
        guild_cfg["highlights_enabled"] = True
        # Hardcode to 02:00 UTC - not configurable
        guild_cfg["highlights_hour_utc"] = 2
        guild_cfg["highlights_minute_utc"] = 0
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "highlights_channel_set").format(channel=interaction.channel.mention))


async def setsurvivalchannel_impl(interaction):
    """Implementation of setsurvivalchannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["survival_channel_id"] = interaction.channel_id
        guild_cfg["survival_enabled"] = True
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "survival_channel_set", channel=interaction.channel.mention))


async def setsurvivaltime_impl(interaction, day, hour, minute):
    """Implementation of setsurvivaltime command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")

    def modifier(guild_cfg):
        guild_cfg["survival_day_utc"] = day
        guild_cfg["survival_hour_utc"] = hour
        guild_cfg["survival_minute_utc"] = minute
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "survival_time_set").format(day=day, hour=hour, minute=minute))


async def setmaintenancechannel_impl(interaction):
    """Implementation of setmaintenancechannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["maintenance_channel_id"] = interaction.channel_id
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(f"✅ Maintenance notifications will be posted to {interaction.channel.mention}\n"
                                    f"The bot will automatically detect when PUBG servers go into or come out of maintenance "
                                    f"and post notifications here.")


async def setscheduledmaintenancechannel_impl(interaction):
    """Implementation of setscheduledmaintenancechannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["scheduled_maintenance_channel_id"] = interaction.channel_id
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(f"✅ Scheduled maintenance notices will be posted to {interaction.channel.mention}\n"
                                    f"This is where advance warning announcements for planned maintenance will appear.\n"
                                    f"Use /setmaintenancechannel for actual maintenance status updates (when servers go down/up).")


async def schedulemaintenance_impl(interaction, start_date, start_hour, duration_hours):
    """Implementation of schedulemaintenance: a maintenance notice for THIS server only."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    try:
        from datetime import datetime, timezone, timedelta
        from modules.maintenance import set_scheduled_maintenance, maintenance_channel_for

        guild_cfg = await storage.get_guild(interaction.guild_id)
        channel_id = maintenance_channel_for(guild_cfg, scheduled=True)
        if channel_id is None:
            await interaction.followup.send(
                "❌ This server has no maintenance channel yet. Run /setmaintenancechannel (or "
                "/setscheduledmaintenancechannel) in the channel where notices should appear, then try again.",
                ephemeral=True)
            return

        # Parse the date and time
        start_time = datetime.strptime(f"{start_date} {start_hour}", "%Y-%m-%d %H").replace(tzinfo=timezone.utc)
        end_time = start_time + timedelta(hours=float(duration_hours))

        # Validate times
        now = datetime.now(timezone.utc)
        if start_time < now:
            await interaction.followup.send("❌ Start time must be in the future.", ephemeral=True)
            return

        if end_time > now + timedelta(days=7):
            await interaction.followup.send("❌ Maintenance duration cannot exceed 7 days.", ephemeral=True)
            return

        # Schedule the maintenance for this server
        result = await set_scheduled_maintenance(interaction.guild_id, start_time, end_time, "Manual")

        message = (
            f"✅ Maintenance scheduled for this server: {start_time.strftime('%Y-%m-%d %H:%M UTC')} ({discord_time(start_time, 'F')}) "
            f"to {end_time.strftime('%Y-%m-%d %H:%M UTC')} ({discord_time(end_time, 'F')}) ({duration_hours} hours)\n"
            f"The announcement is posted in <#{channel_id}>, and a reminder follows 30 minutes before the start."
        )
        if not result["posted"]:
            message += f"\n⚠️ I could not post in <#{channel_id}>. Check that I can view and send messages there."
        await interaction.followup.send(message)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in schedulemaintenance_impl: {e}", exc_info=True)
        await interaction.followup.send(f"❌ Error: {str(e)}", ephemeral=True)


async def clearmaintenance_impl(interaction):
    """Implementation of clearmaintenance: clears THIS server's scheduled notice only."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    try:
        from modules.maintenance import clear_scheduled_maintenance

        cleared = await clear_scheduled_maintenance(interaction.guild_id)
        if cleared:
            await interaction.followup.send("✅ This server's scheduled maintenance notice was cleared.")
        else:
            await interaction.followup.send("ℹ️ This server has no scheduled maintenance notice to clear.", ephemeral=True)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in clearmaintenance_impl: {e}", exc_info=True)
        await interaction.followup.send(f"❌ Error: {str(e)}", ephemeral=True)


async def forcemaintenance_impl(interaction, status):
    """Implementation of forcemaintenance: post a maintenance status update in THIS server's channel only."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    try:
        from modules.maintenance import (
            build_maintenance_embed, build_back_online_embed, get_steam_player_count,
            maintenance_channel_for, post_maintenance_notification,
        )
        from datetime import datetime, timezone

        wanted = status.lower().strip()
        if wanted not in ("down", "online"):
            await interaction.followup.send("❌ Invalid status. Use 'down' or 'online'.", ephemeral=True)
            return

        guild_cfg = await storage.get_guild(interaction.guild_id)
        channel_id = maintenance_channel_for(guild_cfg)
        if channel_id is None:
            await interaction.followup.send(
                "❌ This server has no maintenance channel yet. Run /setmaintenancechannel in the channel where "
                "maintenance notices should appear, then try again.", ephemeral=True)
            return

        # Post a manual status update, with the real Steam player count when it can be read
        now = datetime.now(timezone.utc)
        player_count = await get_steam_player_count()
        if wanted == "down":
            embed = await build_maintenance_embed(now, player_count=player_count)
            embed.description = "PUBG servers are under maintenance. (Posted manually by a member of this server.)"
        else:
            embed = await build_back_online_embed(now, "N/A", player_count=player_count)
            embed.description = "PUBG servers are back online. (Posted manually by a member of this server.)"

        result = await post_maintenance_notification(embed, scheduled=False, guild_id=interaction.guild_id)
        if result["posted"]:
            await interaction.followup.send(f"✅ Maintenance status posted in <#{channel_id}>.")
        else:
            await interaction.followup.send(
                f"⚠️ I could not post in <#{channel_id}>. Check that I can view and send messages there.", ephemeral=True)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in forcemaintenance_impl: {e}", exc_info=True)
        await interaction.followup.send(f"❌ Error: {str(e)}", ephemeral=True)


async def setstatuschannel_impl(interaction):
    """Implementation of setstatuschannel command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    def modifier(guild_cfg):
        guild_cfg["status_channel_id"] = interaction.channel_id
    await storage.modify_guild(interaction.guild_id, modifier)
    await interaction.followup.send(translations.get_translation(lang, "status_channel_set", channel=interaction.channel.mention))


class _AuditTarget:
    """Lets an audit command act on a different server than the one it was typed in.

    Everything about who asked and where to reply stays the real interaction; only the server
    (and for /setauditchannel, the channel) the command works on is swapped.
    """

    def __init__(self, interaction, guild, channel=None):
        self._interaction = interaction
        self.guild = guild
        self.guild_id = guild.id
        self.channel = channel if channel is not None else interaction.channel
        self.channel_id = channel.id if channel is not None else interaction.channel_id

    def __getattr__(self, name):
        return getattr(self._interaction, name)


def _retarget_audit(interaction, server_id=None, channel_id=None, needs_channel=False):
    """Work out which server (and channel) an audit command should act on.

    Returns (interaction_to_use, error_message). With no server_id and no channel_id nothing changes:
    the command acts on the server it was typed in, exactly as before. IDs arrive as text because
    Discord's number options cannot hold a full server ID.
    """
    if not server_id and not channel_id:
        return interaction, None

    guild = interaction.guild
    if server_id:
        try:
            wanted = int(str(server_id).strip())
        except ValueError:
            return interaction, "❌ server_id must be the numeric ID of a server (turn on Developer Mode, right-click the server, Copy Server ID)."
        guild = interaction.client.get_guild(wanted)
        if guild is None:
            return interaction, f"❌ I am not in a server with ID {wanted}."

    channel = None
    if needs_channel:
        if not channel_id:
            return interaction, "❌ To set another server's audit channel, give both server_id and channel_id."
        try:
            wanted_channel = int(str(channel_id).strip())
        except ValueError:
            return interaction, "❌ channel_id must be the numeric ID of a channel (right-click the channel, Copy Channel ID)."
        channel = guild.get_channel(wanted_channel)
        if channel is None or not hasattr(channel, "send"):
            return interaction, f"❌ I can't find a text channel with ID {wanted_channel} in {guild.name}."
        me = guild.me
        if me is None or not channel.permissions_for(me).send_messages:
            return interaction, (f"❌ I can't post in #{channel.name} ({guild.name}). "
                                 "Give me View Channel and Send Messages there first.")
    return _AuditTarget(interaction, guild, channel), None


def _audit_prefix(interaction) -> str:
    """When an audit command acted on ANOTHER server, say which one in the reply."""
    return f"**{interaction.guild.name}**: " if isinstance(interaction, _AuditTarget) else ""


async def _report_audit_problem(interaction, message):
    if not interaction.response.is_done():
        await interaction.response.defer(ephemeral=True)
    await interaction.followup.send(message, ephemeral=True)


async def setauditchannel_impl(interaction, admin_ids, server_id=None, channel_id=None):
    """Implementation of setauditchannel command (this channel, or another server's channel by ID)."""
    interaction, problem = _retarget_audit(interaction, server_id, channel_id, needs_channel=True)
    if problem:
        await _report_audit_problem(interaction, problem)
        return
    # User is already authorized by the decorator check
    # The command wrapper in bot.py already deferred (ephemeral); only defer if called directly
    if not interaction.response.is_done():
        await interaction.response.defer(ephemeral=True)

    try:
        guild_cfg = await storage.get_guild(interaction.guild_id)
        lang = guild_cfg.get("language", "en")

        def modifier(guild_cfg):
            guild_cfg["audit_channel_id"] = interaction.channel_id
        await storage.modify_guild(interaction.guild_id, modifier)
        await interaction.followup.send(_audit_prefix(interaction) + translations.get_translation(lang, "audit_channel_set", channel=interaction.channel.mention))
    except Exception as e:
        logger.error(f"Error in setauditchannel_impl: {e}", exc_info=True)
        await interaction.followup.send(f"❌ An error occurred: {str(e)}", ephemeral=True)


async def clearauditchannel_impl(interaction, admin_ids, server_id=None):
    """Implementation of clearauditchannel command."""
    interaction, problem = _retarget_audit(interaction, server_id)
    if problem:
        await _report_audit_problem(interaction, problem)
        return
    # User is already authorized by the decorator check
    # The command wrapper in bot.py already deferred (ephemeral); only defer if called directly
    if not interaction.response.is_done():
        await interaction.response.defer(ephemeral=True)

    try:
        guild_cfg = await storage.get_guild(interaction.guild_id)
        lang = guild_cfg.get("language", "en")

        def modifier(guild_cfg):
            guild_cfg["audit_channel_id"] = None
        await storage.modify_guild(interaction.guild_id, modifier)
        await interaction.followup.send(_audit_prefix(interaction) + translations.get_translation(lang, "audit_channel_cleared"))
    except Exception as e:
        logger.error(f"Error in clearauditchannel_impl: {e}", exc_info=True)
        await interaction.followup.send(f"❌ An error occurred: {str(e)}", ephemeral=True)


async def showauditconfig_impl(interaction, admin_ids, server_id=None):
    """Implementation of showauditconfig command."""
    interaction, problem = _retarget_audit(interaction, server_id)
    if problem:
        await _report_audit_problem(interaction, problem)
        return
    # User is already authorized by the decorator check
    # The command wrapper in bot.py already deferred (ephemeral); only defer if called directly
    if not interaction.response.is_done():
        await interaction.response.defer(ephemeral=True)

    try:
        guild_cfg = await storage.get_guild(interaction.guild_id)
        lang = guild_cfg.get("language", "en")

        audit_channel_id = guild_cfg.get("audit_channel_id")
        if audit_channel_id:
            channel = interaction.guild.get_channel(audit_channel_id)
            channel_name = channel.mention if channel else translations.get_translation(lang, "unknown_deleted")
            await interaction.followup.send(
                f"{_audit_prefix(interaction)}{translations.get_translation(lang, 'custom_audit_channel')} {channel_name} (ID: {audit_channel_id})"
            )
        else:
            await interaction.followup.send(_audit_prefix(interaction) + translations.get_translation(lang, "using_central_audit"))
    except Exception as e:
        logger.error(f"Error in showauditconfig_impl: {e}", exc_info=True)
        await interaction.followup.send(f"❌ An error occurred: {str(e)}", ephemeral=True)


async def setlanguage_impl(interaction, language):
    """Implementation of setlanguage command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    current_lang = guild_cfg.get("language", "en")
    
    VALID_LANGUAGES = {"en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur"}
    LANGUAGE_NAMES = {
        "en": "English",
        "zh": "Mandarin Chinese",
        "hi": "Hindi",
        "es": "Spanish",
        "ar": "Arabic",
        "fr": "French",
        "bn": "Bengali",
        "pt": "Portuguese",
        "id": "Indonesian",
        "ur": "Urdu"
    }
    
    language = language.lower()
    if language not in VALID_LANGUAGES:
        await interaction.followup.send(
            f"❌ {translations.get_translation(current_lang, 'invalid_language').format(languages=', '.join(VALID_LANGUAGES))}\n"
            f"Example: English (en), Spanish (es), Chinese (zh)"
        )
        return
    
    success = await storage.set_language(interaction.guild_id, language)
    if success:
        language_name = LANGUAGE_NAMES[language]
        await interaction.followup.send(
            translations.get_translation(language, "language_set").format(language=language_name)
        )
    else:
        await interaction.followup.send(f"❌ {translations.get_translation(current_lang, 'language_set_failed')}")


async def language_impl(interaction):
    """Implementation of language command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    VALID_LANGUAGES = {"en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur"}
    LANGUAGE_NAMES = {
        "en": "English",
        "zh": "Mandarin Chinese",
        "hi": "Hindi",
        "es": "Spanish",
        "ar": "Arabic",
        "fr": "French",
        "bn": "Bengali",
        "pt": "Portuguese",
        "id": "Indonesian",
        "ur": "Urdu"
    }
    
    language_name = LANGUAGE_NAMES.get(lang, lang)
    await interaction.followup.send(translations.get_translation(lang, "language_current").format(language=language_name))


async def reportstatus_impl(interaction):
    """Implementation of reportstatus command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")

    # The full builder lists every configured report (digest, Last Active, Ranked,
    # Daily Highlights, Clan Level, Survival Mastery, ...) with next-run times shown
    # in each reader's local time. This command used to build only the digest field.
    from modules.embeds import build_report_status_embed

    embed = build_report_status_embed(guild_cfg)
    await interaction.followup.send(embed=embed)


async def reporttoggle_impl(interaction, report):
    """Implementation of reporttoggle command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    report_key = f"{report.value}_enabled"
    current = guild_cfg.get(report_key, True)
    
    def modifier(guild_cfg):
        guild_cfg[report_key] = not current
        return not current
    
    new_state = await storage.modify_guild(interaction.guild_id, modifier)
    status = translations.get_translation(lang, "enabled") if new_state else translations.get_translation(lang, "disabled")
    await interaction.followup.send(f"{report.value} {status}")


async def donate_impl(interaction):
    """Implementation of donate command."""
    # Defer immediately to prevent timeout
    try:
        await interaction.response.defer()
    except discord.NotFound:
        # Interaction already expired, nothing we can do
        return

    guild_cfg = await storage.get_guild(interaction.guild_id)
    lang = guild_cfg.get("language", "en")
    
    from modules.config import DONATION_URL, BUY_ME_A_COFFEE_URL
    message = translations.get_translation(lang, "donate_message").format(
        donation_url=DONATION_URL,
        coffee_url=BUY_ME_A_COFFEE_URL
    )
    await interaction.followup.send(message)
