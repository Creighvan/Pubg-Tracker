"""
Historical data storage for trend tracking and analytics.

Stores daily player snapshots (matches, kills, wins, K/D, survival level, ranked points, ...) in a
separate JSON file (history.json) to avoid bloating the main data.json with historical records.

Player identity: the PUBG account ID (player_id) is the canonical identity; the player name is only
presentation data and can change.
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone, timedelta

from modules.utils import normalize_player_name

logger = logging.getLogger(__name__)

HISTORY_PATH = os.path.join(os.path.dirname(__file__), "history.json")
_lock = asyncio.Lock()

# Maximum history to retain (days)
MAX_DAILY_SNAPSHOTS = 90  # 3 months

_DEFAULT_HISTORY = {
    # guild_id -> {
    #   "daily_snapshots": {
    #     "YYYY-MM-DD": {
    #       normalize_player_name -> {
    #         "matches": int,
    #         "wins": int,
    #         "kills": int,
    #         "deaths": int,
    #         "damage": float,
    #         "top10": int,
    #         "win_rate": float,
    #         "kd": float,
    #         "avg_placement": float,
    #         "survival_level": int,
    #         "survival_tier": int,
    #         "top_weapon": str,
    #         "ranked_points": Optional[int],
    #         "ranked_tier": Optional[str],
    #         "season_id": Optional[str],
    #         "ranked_status": Optional[str],
    #       }
    #     }
    #   },
    # }
}


def _load_history() -> dict:
    """Load history data from disk (internal, assumes lock held)."""
    try:
        with open(HISTORY_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            logger.debug(f"Loaded history from {HISTORY_PATH}")
            return data
    except FileNotFoundError:
        logger.debug(f"History file not found, creating new one: {HISTORY_PATH}")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"History file corrupted, starting fresh: {e}")
        return {}


def _save_history(data: dict) -> None:
    """Save history data to disk atomically (internal, assumes lock held)."""
    try:
        tmp_path = HISTORY_PATH + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, HISTORY_PATH)
        logger.debug(f"Saved history to {HISTORY_PATH}")
    except Exception as e:
        logger.error(f"Failed to save history: {e}")


async def get_guild_history(guild_id: int) -> dict:
    """Get history data for a specific guild."""
    async with _lock:
        data = _load_history()
        guild_id_str = str(guild_id)
        if guild_id_str not in data:
            data[guild_id_str] = {
                "daily_snapshots": {},
            }
            _save_history(data)
        return data[guild_id_str]


async def record_daily_snapshot(
    guild_id: int,
    date: str,  # YYYY-MM-DD
    player_stats: dict,  # normalize_player_name -> stats dict
) -> None:
    """
    Record a daily snapshot for tracked players.

    player_stats should contain:
    - matches
    - wins
    - kills
    - deaths
    - damage
    - top10
    - win_rate
    - kd
    - avg_placement
    - survival_level (optional)
    - survival_tier (optional)
    - top_weapon (optional)
    - ranked_points (optional)
    - ranked_tier (optional)
    """
    async with _lock:
        data = _load_history()
        guild_id_str = str(guild_id)

        if guild_id_str not in data:
            data[guild_id_str] = {
                "daily_snapshots": {},
            }

        if "daily_snapshots" not in data[guild_id_str]:
            data[guild_id_str]["daily_snapshots"] = {}

        # Clean up old snapshots beyond retention period
        cutoff_date = (datetime.now(timezone.utc) - timedelta(days=MAX_DAILY_SNAPSHOTS)).strftime("%Y-%m-%d")
        data[guild_id_str]["daily_snapshots"] = {
            k: v for k, v in data[guild_id_str]["daily_snapshots"].items()
            if k >= cutoff_date
        }

        # Record today's snapshot
        data[guild_id_str]["daily_snapshots"][date] = player_stats

        _save_history(data)
        logger.info(f"Recorded daily snapshot for guild {guild_id} on {date}: {len(player_stats)} players")


async def get_player_snapshots(
    guild_id: int,
    player_name: str,
    days: int = 30,
) -> list[dict]:
    """
    Get daily snapshots for a player over the last N days.

    Returns list of (date, stats) tuples, sorted chronologically.
    """
    async with _lock:
        data = _load_history()
        guild_id_str = str(guild_id)

        if guild_id_str not in data:
            return []

        daily_snapshots = data[guild_id_str].get("daily_snapshots", {})
        normalized_name = normalize_player_name(player_name)

        cutoff_date = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")

        snapshots = []
        for date, players in daily_snapshots.items():
            if date >= cutoff_date and normalized_name in players:
                snapshots.append({"date": date, "stats": players[normalized_name]})

        # Sort chronologically
        snapshots.sort(key=lambda x: x["date"])
        return snapshots


def fix_invalid_snapshots():
    """
    Fix invalid win_rate and kd values in existing snapshots.
    This is a one-time migration to correct data where matches or deaths were 0
    but wins/kills were non-zero, causing infinite ratios.
    Also removes invalid snapshots to prevent trend calculation issues.
    """
    data = _load_history()

    deleted_count = 0

    for guild_id in data.keys():
        if guild_id == "snapshots":
            continue  # Skip old structure if present

        guild_data = data.get(guild_id, {})
        daily_snapshots = guild_data.get("daily_snapshots", {})

        dates_to_delete = []

        for date in daily_snapshots:
            snapshot = daily_snapshots[date]
            all_invalid = True

            for player_name in snapshot:
                player_stats = snapshot[player_name]

                matches = player_stats.get("matches", 0)
                wins = player_stats.get("wins", 0)
                kills = player_stats.get("kills", 0)
                deaths = player_stats.get("deaths", 0)

                # Check if this snapshot has invalid data
                if (matches == 0 and wins > 0) or (deaths == 0 and kills > 0):
                    # Invalid snapshot for this player
                    continue
                else:
                    # At least one player has valid data
                    all_invalid = False

                    # Fix win_rate
                    if matches > 0:
                        player_stats["win_rate"] = round(wins / matches * 100, 2)
                    else:
                        player_stats["win_rate"] = 0.0

                    # Fix kd
                    if deaths > 0:
                        player_stats["kd"] = round(kills / deaths, 2)
                    else:
                        player_stats["kd"] = 0.0

            # If all players in this snapshot have invalid data, delete the entire snapshot
            if all_invalid:
                dates_to_delete.append(date)

        for date in dates_to_delete:
            del daily_snapshots[date]
            deleted_count += 1

    _save_history(data)
    logger.info(f"[fix_invalid_snapshots] Fixed invalid win_rate and kd values in history.json, deleted {deleted_count} invalid snapshots")


async def calculate_trend(
    guild_id: int,
    player_name: str,
    days: int = 7,
) -> dict:
    """
    Calculate trend statistics for a player over the last N days.

    Returns dict with:
    - stats_start: stats at start of period
    - stats_end: stats at end of period
    - delta: change in each stat
    - percent_change: percentage change for key stats
    """
    snapshots = await get_player_snapshots(guild_id, player_name, days)

    # Filter out invalid snapshots (where matches=0 or deaths=0 but has wins/kills)
    valid_snapshots = []
    for snapshot in snapshots:
        stats = snapshot["stats"]
        matches = stats.get("matches", 0)
        deaths = stats.get("deaths", 0)
        wins = stats.get("wins", 0)
        kills = stats.get("kills", 0)

        # Skip snapshots with invalid data (0 matches but wins, or 0 deaths but kills)
        if (matches == 0 and wins > 0) or (deaths == 0 and kills > 0):
            continue
        valid_snapshots.append(snapshot)

    if len(valid_snapshots) < 2:
        return {
            "error": "insufficient_data",
            "message": f"Need at least 2 valid snapshots over {days} days to calculate trend (skipped {len(snapshots) - len(valid_snapshots)} invalid snapshots)",
        }

    stats_start = valid_snapshots[0]["stats"]
    stats_end = valid_snapshots[-1]["stats"]

    delta = {}
    percent_change = {}

    # For raw cumulative stats, calculate percentage change
    for key in ["matches", "wins", "kills", "deaths", "damage", "top10"]:
        start_val = stats_start.get(key, 0)
        end_val = stats_end.get(key, 0)
        delta[key] = end_val - start_val

        if start_val > 0:
            percent_change[key] = ((end_val - start_val) / start_val) * 100
        else:
            percent_change[key] = None

    # For rate-based stats (already percentages/ratios), calculate percentage change correctly
    # win_rate is already a percentage (0-100), kd is a ratio, avg_placement is a number
    for key in ["win_rate", "kd", "avg_placement"]:
        start_val = stats_start.get(key, 0)
        end_val = stats_end.get(key, 0)
        delta[key] = end_val - start_val

        # For rate-based stats, use absolute change in percentage points for win_rate
        # For kd and avg_placement, calculate relative percentage change
        if key == "win_rate":
            # win_rate change in percentage points (e.g., 5.0% -> 6.0% = +1.0%)
            percent_change[key] = delta[key]  # Already in percentage points
        elif start_val > 0:
            percent_change[key] = ((end_val - start_val) / start_val) * 100
        else:
            percent_change[key] = None

    return {
        "stats_start": stats_start,
        "stats_end": stats_end,
        "delta": delta,
        "percent_change": percent_change,
        "period_days": days,
        "snapshots_count": len(valid_snapshots),
    }


def calculate_rank_progression(previous: dict, current: dict) -> dict:
    """
    Calculate rank progression between two snapshots.

    Explicit outcomes:
    - same season + valid RP → delta
    - different season → season_reset
    - missing previous data → insufficient_history
    - missing current RP → unavailable
    - API error → unavailable

    Args:
        previous: dict with ranked_points, ranked_tier, season_id, ranked_status
        current: dict with ranked_points, ranked_tier, season_id, ranked_status

    Returns:
        dict with:
        - status: "delta", "season_reset", "insufficient_history", "unavailable"
        - point_change: int (only if status is "delta")
        - previous_tier: str
        - current_tier: str
        - previous_points: int
        - current_points: int
    """
    prev_points = previous.get("ranked_points")
    curr_points = current.get("ranked_points")
    prev_season = previous.get("season_id")
    curr_season = current.get("season_id")
    prev_status = previous.get("ranked_status")
    curr_status = current.get("ranked_status")

    # Handle API errors or unavailable data
    if curr_status == "error" or prev_status == "error":
        return {
            "status": "unavailable",
            "reason": "ranked data unavailable due to API error"
        }

    # Handle missing data
    if prev_points is None or curr_points is None:
        return {
            "status": "insufficient_history",
            "reason": "missing ranked data in one or both snapshots"
        }

    # Handle season transition
    if prev_season != curr_season:
        return {
            "status": "season_reset",
            "reason": "season changed",
            "previous_season": prev_season,
            "current_season": curr_season,
            "previous_points": prev_points,
            "current_points": curr_points,
            "previous_tier": previous.get("ranked_tier"),
            "current_tier": current.get("ranked_tier"),
        }

    # Same season, valid data - calculate delta
    point_change = curr_points - prev_points
    return {
        "status": "delta",
        "point_change": point_change,
        "previous_points": prev_points,
        "current_points": curr_points,
        "previous_tier": previous.get("ranked_tier"),
        "current_tier": current.get("ranked_tier"),
    }
