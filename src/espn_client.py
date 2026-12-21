"""The only module that talks to ESPN or knows its JSON format.

espn_api is unofficial and can break. Keeping every call and every piece of
ESPN-specific parsing here means a breakage is fixed in one file.

Credentials come from the environment (a cloud environment's variables) or
from a local .env file. Their values are never printed or logged.
"""

import json
import os

from dotenv import load_dotenv

CREDENTIAL_NAMES = ("ESPN_S2", "SWID", "LEAGUE_ID")

# ESPN stat ids -> names used in config/scoring.json. Turnovers are "TO" at
# ESPN; we call them TOV. Unknown ids become "stat_<id>" so the scoring check
# flags them instead of silently ignoring them.
STAT_NAMES = {
    0: "PTS", 1: "BLK", 2: "STL", 3: "AST", 4: "OREB", 5: "DREB", 6: "REB",
    7: "EJ", 8: "FF", 9: "PF", 10: "TF", 11: "TOV", 12: "DQ", 13: "FGM",
    14: "FGA", 15: "FTM", 16: "FTA", 17: "3PM", 18: "3PA", 23: "FGMI",
    24: "FTMI", 25: "3PMI", 37: "DD", 38: "TD", 39: "QD", 40: "MIN",
    41: "GS", 42: "GP", 43: "TW",
}


class MissingCredentials(Exception):
    """One or more of ESPN_S2, SWID, LEAGUE_ID is not set."""


def load_credentials():
    """Read credentials. Environment variables win over .env values."""
    load_dotenv(override=False)
    creds = {name: os.environ.get(name, "").strip() for name in CREDENTIAL_NAMES}
    missing = [name for name, value in creds.items() if not value]
    if missing:
        raise MissingCredentials(
            "Not set: " + ", ".join(missing)
            + ". Add them to .env locally, or to the cloud environment's variables."
        )
    return creds


def _requester(year, creds):
    # Imported here so the rest of the project (and the tests) never need it.
    from espn_api.basketball import League

    league = League(
        league_id=int(creds["LEAGUE_ID"]),
        year=year,
        espn_s2=creds["ESPN_S2"],
        swid=creds["SWID"],
        fetch_league=False,
    )
    return league.espn_request


def fetch_raw(year, free_agent_limit=250, creds=None):
    """Download today's raw data. Read-only: nothing here changes the league.

    Returns {"league": <settings, teams, rosters, schedule>,
             "free_agents": <free agent and waiver player pool>}.
    """
    creds = creds or load_credentials()
    req = _requester(year, creds)
    league = req.get_league()
    filters = {
        "players": {
            "filterStatus": {"value": ["FREEAGENT", "WAIVERS"]},
            "limit": free_agent_limit,
            "sortPercOwned": {"sortPriority": 1, "sortAsc": False},
        }
    }
    free_agents = req.league_get(
        params={"view": "kona_player_info", "scoringPeriodId": league["scoringPeriodId"]},
        headers={"x-fantasy-filter": json.dumps(filters)},
    )
    return {"league": league, "free_agents": free_agents}


# ---------- Parsing: raw ESPN JSON -> plain Python ----------


def _slot_names():
    from espn_api.basketball.constant import POSITION_MAP

    return {k: v for k, v in POSITION_MAP.items() if isinstance(k, int)}


def _pro_teams():
    from espn_api.basketball.constant import PRO_TEAM_MAP

    return PRO_TEAM_MAP


def parse_scoring(raw_league):
    """League scoring as {stat name: points}."""
    items = raw_league["settings"]["scoringSettings"].get("scoringItems", [])
    weights = {}
    for item in items:
        if item.get("pointsOverrides"):
            raise ValueError(
                "League uses position-specific scoring overrides, which this "
                "project does not model. Stopping."
            )
        name = STAT_NAMES.get(item["statId"], f"stat_{item['statId']}")
        weights[name] = weights.get(name, 0) + item.get("points", 0)
    return weights


def parse_settings(raw_league):
    """Settings the later milestones need, all taken from the league."""
    s = raw_league["settings"]
    slots = _slot_names()
    counts = s.get("rosterSettings", {}).get("lineupSlotCounts", {})
    limit = s.get("acquisitionSettings", {}).get("matchupAcquisitionLimit")
    return {
        "season_id": raw_league.get("seasonId"),
        "scoring_type": s["scoringSettings"].get("scoringType"),
        "current_matchup_period": raw_league["status"]["currentMatchupPeriod"],
        "scoring_period": raw_league["scoringPeriodId"],
        "lineup_slots": {
            slots.get(int(k), f"slot_{k}"): n for k, n in counts.items() if n
        },
        "lineup_lock": s.get("rosterSettings", {}).get("lineupLocktimeType"),
        # None or a negative value means ESPN sets no per-matchup limit.
        "matchup_acquisition_limit": limit if limit is not None and limit >= 0 else None,
    }


def _norm_swid(value):
    return str(value).strip().strip("{}").lower()


def find_my_team_id(raw_league, swid):
    """The team whose owners include this SWID, or None."""
    mine = _norm_swid(swid)
    for team in raw_league["teams"]:
        if any(_norm_swid(o) == mine for o in team.get("owners", [])):
            return team["id"]
    return None


def adds_used(raw_league, team_id, matchup_period):
    """Adds this team has made in the given matchup, or None if ESPN didn't say."""
    for team in raw_league["teams"]:
        if team["id"] == team_id:
            totals = team.get("transactionCounter", {}).get("matchupAcquisitionTotals")
            if totals is None:
                return None
            return int(totals.get(str(matchup_period), 0))
    return None


def _player_row(player, slots, pro_teams):
    return {
        "player_id": player.get("id"),
        "name": player.get("fullName"),
        "pro_team": pro_teams.get(player.get("proTeamId"), ""),
        "eligible_slots": "|".join(
            slots.get(i, str(i)) for i in player.get("eligibleSlots", [])
        ),
        "injury_status": player.get("injuryStatus", ""),
    }


def parse_rosters(raw_league):
    """One row per rostered player. Teams appear by id only, never by name."""
    slots, pro_teams = _slot_names(), _pro_teams()
    rows = []
    for team in raw_league["teams"]:
        for entry in team.get("roster", {}).get("entries", []):
            player = entry["playerPoolEntry"]["player"]
            row = {"team_id": team["id"]}
            row.update(_player_row(player, slots, pro_teams))
            row["lineup_slot"] = slots.get(entry.get("lineupSlotId"), "")
            rows.append(row)
    return rows


def parse_free_agents(raw_free_agents):
    """One row per available player."""
    slots, pro_teams = _slot_names(), _pro_teams()
    rows = []
    for entry in raw_free_agents.get("players", []):
        player = entry["player"]
        row = _player_row(player, slots, pro_teams)
        row["status"] = entry.get("status", "")
        row["percent_owned"] = player.get("ownership", {}).get("percentOwned")
        rows.append(row)
    return rows


def parse_matchups(raw_league, matchup_period):
    """Every matchup in the given period with current point totals."""
    rows = []
    for m in raw_league.get("schedule", []):
        if m.get("matchupPeriodId") != matchup_period:
            continue
        home, away = m.get("home", {}), m.get("away", {})
        rows.append({
            "matchup_period": matchup_period,
            "home_team_id": home.get("teamId"),
            "away_team_id": away.get("teamId"),
            "home_points": home.get("totalPointsLive", home.get("totalPoints")),
            "away_points": away.get("totalPointsLive", away.get("totalPoints")),
        })
    return rows
