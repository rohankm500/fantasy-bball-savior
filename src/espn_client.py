"""The only module that talks to ESPN.

Everything else in the project works with the plain dicts returned here, so if
the unofficial `espn_api` library breaks, this is the one file to fix.

Read-only: nothing in this module adds, drops, trades, or edits lineups.
Credentials come from the environment (or a gitignored `.env`) and are never
printed, logged, or returned.
"""

import os
from datetime import datetime, timezone

from espn_api.basketball import League
from espn_api.basketball.constant import POSITION_MAP, PRO_TEAM_MAP, STATS_MAP

CREDENTIAL_NAMES = ("LEAGUE_ID", "ESPN_S2", "SWID")


class MissingCredentialsError(RuntimeError):
    """Raised when a credential is absent. The message names it, never a value."""


def load_credentials():
    """Read credentials from the environment, falling back to a local .env file."""
    try:
        from dotenv import load_dotenv

        load_dotenv(override=False)  # real environment variables win
    except ImportError:
        pass
    missing = [name for name in CREDENTIAL_NAMES if not os.environ.get(name)]
    if missing:
        raise MissingCredentialsError(
            "Missing credentials: " + ", ".join(missing) + ". Set them in .env."
        )
    return {name: os.environ[name] for name in CREDENTIAL_NAMES}


def connect(year):
    """Open a read-only connection to the league for the given season year."""
    creds = load_credentials()
    return League(
        league_id=int(creds["LEAGUE_ID"]),
        year=year,
        espn_s2=creds["ESPN_S2"],
        swid=creds["SWID"],
    )


def _my_team_id(raw_league):
    """Find my team by matching the SWID cookie to a team owner."""
    swid = load_credentials()["SWID"]
    ids = [t["id"] for t in raw_league["teams"] if swid in t.get("owners", [])]
    if len(ids) != 1:
        raise RuntimeError(f"Expected to own exactly one team, found {len(ids)}.")
    return ids[0]


def scoring_weights_from_raw(raw_settings):
    """League scoring as {stat abbreviation: points}, e.g. {"STL": 4.0}."""
    weights = {}
    for item in raw_settings["scoringSettings"]["scoringItems"]:
        stat = STATS_MAP.get(str(item["statId"]), f"stat_{item['statId']}")
        weights[stat] = item["points"]
        if item.get("pointsOverrides"):
            # Per-slot overrides would break the "one weight per stat" model.
            weights[stat + "_overrides"] = item["pointsOverrides"]
    return weights


def _settings_summary(raw_league):
    s = raw_league["settings"]
    roster = s["rosterSettings"]
    acq = s["acquisitionSettings"]
    return {
        "scoring_type": s["scoringSettings"].get("scoringType"),
        "scoring_weights": scoring_weights_from_raw(s),
        "lineup_slots": {
            POSITION_MAP.get(int(slot), slot): count
            for slot, count in roster["lineupSlotCounts"].items()
            if count
        },
        # Recorded as ESPN reports them. How to read the limit (per matchup or
        # per scoring day) is still an open question, so nothing is derived here.
        "acquisitions": {
            "matchup_acquisition_limit": acq.get("matchupAcquisitionLimit"),
            "matchup_limit_per_scoring_period": acq.get("matchupLimitPerScoringPeriod"),
            "season_acquisition_limit": acq.get("acquisitionLimit"),
            "uses_faab": acq.get("isUsingAcquisitionBudget"),
        },
        "matchup_periods": s["scheduleSettings"]["matchupPeriods"],
        "team_count": s["size"],
    }


def _player_summary(p):
    return {
        "player_id": p.playerId,
        "name": p.name,
        "pro_team": p.proTeam,
        "position": p.position,
        "eligible_slots": p.eligibleSlots,
        "lineup_slot": p.lineupSlot,
        "injury_status": p.injuryStatus,
        "season_avg_points": p.avg_points,
        "season_total_points": p.total_points,
        "espn_projected_avg_points": p.projected_avg_points,
        # Per-split stats (season, last 7/15/30, per-game) as ESPN provides them.
        "stats": p.stats,
    }


def _matchups(raw_league, matchup_period):
    out = []
    for m in raw_league["schedule"]:
        if m["matchupPeriodId"] != matchup_period:
            continue
        sides = {}
        for side in ("home", "away"):
            if side in m:
                sides[side] = {
                    "team_id": m[side]["teamId"],
                    "total_points": m[side].get("totalPoints"),
                    "points_by_scoring_period": m[side].get("pointsByScoringPeriod", {}),
                }
        out.append({"matchup_id": m["id"], "winner": m["winner"], **sides})
    return out


def fetch_league_data(league, free_agent_count):
    """Pull everything Milestone 1 needs, as plain JSON-ready dicts."""
    raw = league.espn_request.get_league()
    matchup_period = raw["status"]["currentMatchupPeriod"]
    my_team_id = _my_team_id(raw)

    raw_by_id = {t["id"]: t for t in raw["teams"]}
    teams = []
    for team in league.teams:
        counter = raw_by_id[team.team_id].get("transactionCounter", {})
        totals = counter.get("matchupAcquisitionTotals", {})
        teams.append(
            {
                "team_id": team.team_id,
                "name": team.team_name,
                "wins": team.wins,
                "losses": team.losses,
                "ties": team.ties,
                "points_for": team.points_for,
                "adds_this_matchup": totals.get(str(matchup_period), 0),
                "adds_by_matchup": totals,
                "roster": [_player_summary(p) for p in team.roster],
            }
        )

    free_agents = league.free_agents(size=free_agent_count)

    return {
        "meta": {
            "taken_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "season_year": league.year,
            "current_matchup_period": matchup_period,
            "current_scoring_period": raw["scoringPeriodId"],
            "my_team_id": my_team_id,
        },
        "settings": _settings_summary(raw),
        "teams": teams,
        "matchups": _matchups(raw, matchup_period),
        # Ordered by ESPN's percent-owned ranking.
        "free_agents": [_player_summary(p) for p in free_agents],
        # {pro team abbrev: {scoring period: [game, ...]}} for games-left counts.
        "pro_schedule": {
            PRO_TEAM_MAP.get(team_id, str(team_id)): games
            for team_id, games in league.pro_schedule.items()
        },
        # Unmodified league payload, kept so nothing is lost if needs change.
        "raw_league": raw,
    }
