"""The only module that talks to ESPN.

espn_api is unofficial and can break, so everything that knows about it or about
ESPN's raw JSON lives here. The rest of the project uses plain dicts and
DataFrames returned by this module.

Network functions are thin wrappers. Parsing is done by pure functions that take
the raw JSON, so they can be tested offline.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
WEIGHTS_PATH = REPO_ROOT / "config" / "scoring_weights.json"

# ESPN lineup slot ids -> names (from espn_api.basketball.constant.POSITION_MAP).
SLOT_NAMES = {
    0: "PG", 1: "SG", 2: "SF", 3: "PF", 4: "C", 5: "G", 6: "F", 7: "SG/SF",
    8: "G/F", 9: "PF/C", 10: "F/C", 11: "UT", 12: "BE", 13: "IR", 15: "Rookie",
}


class ConfigError(RuntimeError):
    """Missing or invalid local configuration (.env)."""


# ---------------------------------------------------------------- config

def load_env(env_path: Path | None = None) -> dict:
    """Read league credentials from .env. Never prints the values.

    LEAGUE_ID is required. ESPN_S2 and SWID are only needed for private leagues
    and may be blank.
    """
    from dotenv import dotenv_values

    path = env_path or REPO_ROOT / ".env"
    values = dotenv_values(path) if Path(path).exists() else {}
    # Real environment variables win over the file (handy for schedulers).
    merged = {k: os.environ.get(k) or values.get(k) or "" for k in ("LEAGUE_ID", "ESPN_S2", "SWID", "MY_TEAM_ID")}

    if not merged["LEAGUE_ID"]:
        raise ConfigError(
            "LEAGUE_ID is not set. Copy .env.example to .env and fill it in."
        )
    if not merged["LEAGUE_ID"].isdigit():
        raise ConfigError("LEAGUE_ID in .env should be a number.")
    if merged["MY_TEAM_ID"] and not merged["MY_TEAM_ID"].isdigit():
        raise ConfigError("MY_TEAM_ID in .env should be a number (team_id in teams.csv).")
    return {
        "league_id": int(merged["LEAGUE_ID"]),
        "espn_s2": merged["ESPN_S2"] or None,
        "swid": merged["SWID"] or None,
        "my_team_id": int(merged["MY_TEAM_ID"]) if merged["MY_TEAM_ID"] else None,
    }


def require_my_team_id(creds: dict) -> int:
    """MY_TEAM_ID, for code that focuses on my matchup. Errors clearly if unset."""
    if creds.get("my_team_id") is None:
        raise ConfigError(
            "MY_TEAM_ID is not set. Add your team number (team_id in teams.csv) to .env."
        )
    return creds["my_team_id"]


ADDS_OVERRIDE_PATH = REPO_ROOT / "config" / "adds_override.local.json"


def load_adds_override(path: Path = ADDS_OVERRIDE_PATH) -> dict | None:
    """Optional manual add limit: {"matchup_period": 9, "limit": 7}. Gitignored."""
    if not Path(path).exists():
        return None
    with open(path) as f:
        data = json.load(f)
    if not isinstance(data.get("matchup_period"), int) or not isinstance(data.get("limit"), int):
        raise ConfigError(f"{Path(path).name} needs integer matchup_period and limit.")
    return data


def load_weights(path: Path = WEIGHTS_PATH) -> dict:
    """Return {'weights': {stat: pts}, 'espn_stat_id': {stat: id}}."""
    with open(path) as f:
        cfg = json.load(f)
    return {"weights": cfg["weights"], "espn_stat_id": cfg["espn_stat_id"]}


# ---------------------------------------------------------------- network

def connect(year: int, creds: dict | None = None):
    """Open a read-only connection to the league. Returns an espn_api League."""
    from espn_api.basketball import League

    creds = creds or load_env()
    return League(
        league_id=creds["league_id"],
        year=year,
        espn_s2=creds["espn_s2"],
        swid=creds["swid"],
    )


def fetch_raw_league(league) -> dict:
    """Raw league JSON: settings, teams, rosters, schedule, status."""
    return league.espn_request.get_league()


def fetch_free_agents(league, size: int = 150) -> pd.DataFrame:
    """Current free agents as a DataFrame (one row per player)."""
    players = league.free_agents(size=size)
    return pd.DataFrame([_player_row(p) for p in players])


def _player_row(p) -> dict:
    return {
        "player_id": p.playerId,
        "name": p.name,
        "position": p.position,
        "eligible_slots": "|".join(p.eligibleSlots),
        "pro_team": p.proTeam,
        "injury_status": p.injuryStatus,
        "season_avg_points": getattr(p, "avg_points", None),
        "season_total_points": getattr(p, "total_points", None),
        "espn_projected_avg": getattr(p, "projected_avg_points", None),
    }


# ---------------------------------------------------------------- parsing (pure)

def scoring_items(raw: dict) -> list[dict]:
    """ESPN's scoring rules: [{'statId': int, 'points': float, ...}]."""
    return raw["settings"]["scoringSettings"]["scoringItems"]


def check_scoring(espn_items: list[dict], weights_cfg: dict) -> list[str]:
    """Compare the league's scoring with our config. Returns a list of
    differences; an empty list means they match."""
    weights = weights_cfg["weights"]
    id_to_stat = {v: k for k, v in weights_cfg["espn_stat_id"].items()}
    problems = []
    seen = set()

    for item in espn_items:
        stat_id = item["statId"]
        pts = item.get("points", 0)
        if item.get("pointsOverrides"):
            problems.append(f"stat {stat_id} has position-specific point overrides")
        if stat_id not in id_to_stat:
            if pts != 0:
                problems.append(f"league scores ESPN stat {stat_id} ({pts} pts), config has no weight for it")
            continue
        stat = id_to_stat[stat_id]
        seen.add(stat)
        if pts != weights[stat]:
            problems.append(f"{stat}: league gives {pts}, config gives {weights[stat]}")

    for stat in sorted(set(weights) - seen):
        if weights[stat] != 0:
            problems.append(f"{stat}: config gives {weights[stat]}, league does not score it")
    return problems


def season_year(raw: dict) -> int:
    return raw["seasonId"]


def current_matchup_period(raw: dict) -> int:
    return raw["status"]["currentMatchupPeriod"]


def lineup_slots(raw: dict) -> dict[str, int]:
    """Starting and bench slot counts, e.g. {'PG': 1, ..., 'UT': 3, 'BE': 3}."""
    counts = raw["settings"]["rosterSettings"]["lineupSlotCounts"]
    return {SLOT_NAMES.get(int(k), str(k)): v for k, v in counts.items() if v}


def acquisition_budget(raw: dict, days_in_matchup: int | None = None,
                       override: dict | None = None) -> dict:
    """This matchup's add limit and where it came from.

    Returns {'limit': int or None, 'source': str}. Order of trust:
    1. A manual override for the current matchup period (ignored for any other
       period, so last week's number never carries over).
    2. ESPN's setting. If the league limits adds per day (scoring period), the
       matchup limit is that number times the days in the matchup.
    ESPN uses -1 for no limit.
    """
    period = current_matchup_period(raw)
    if override and override.get("matchup_period") == period:
        return {"limit": int(override["limit"]), "source": "manual override"}

    acq = raw["settings"].get("acquisitionSettings", {})
    base = acq.get("matchupAcquisitionLimit")
    if base is None or base < 0:
        return {"limit": None, "source": "ESPN: no limit"}
    base = int(base)
    if not acq.get("matchupLimitPerScoringPeriod"):
        return {"limit": base, "source": "ESPN: per matchup"}
    if days_in_matchup:
        return {"limit": base * days_in_matchup,
                "source": f"ESPN: {base} per day x {days_in_matchup} days"}
    return {"limit": None,
            "source": f"ESPN: {base} per day, days in matchup unknown; set an override"}


def adds_left(limit: int | None, used: int) -> int | None:
    """Adds remaining this matchup (None means no limit or unknown)."""
    return None if limit is None else max(limit - used, 0)


def teams_table(raw: dict) -> pd.DataFrame:
    """One row per team: id, record, adds used in the current matchup.
    Team names are deliberately left out."""
    period = str(current_matchup_period(raw))
    rows = []
    for t in raw["teams"]:
        counter = t.get("transactionCounter", {})
        adds = counter.get("matchupAcquisitionTotals", {}).get(period, 0)
        rec = t.get("record", {}).get("overall", {})
        rows.append({
            "team_id": t["id"],
            "wins": rec.get("wins"),
            "losses": rec.get("losses"),
            "ties": rec.get("ties"),
            "adds_used_this_matchup": adds,
        })
    return pd.DataFrame(rows)


def rosters_table(raw: dict) -> pd.DataFrame:
    """One row per rostered player."""
    rows = []
    for t in raw["teams"]:
        for entry in t.get("roster", {}).get("entries", []):
            player = entry.get("playerPoolEntry", {}).get("player", {})
            rows.append({
                "team_id": t["id"],
                "player_id": entry.get("playerId"),
                "name": player.get("fullName"),
                "lineup_slot": SLOT_NAMES.get(entry.get("lineupSlotId"), ""),
                "eligible_slots": "|".join(
                    SLOT_NAMES[s] for s in player.get("eligibleSlots", []) if s in SLOT_NAMES
                ),
                "injury_status": player.get("injuryStatus"),
            })
    return pd.DataFrame(rows)


def matchup_table(raw: dict) -> pd.DataFrame:
    """Every matchup in the current period with running totals."""
    period = current_matchup_period(raw)
    rows = []
    for m in raw.get("schedule", []):
        if m.get("matchupPeriodId") != period:
            continue
        home, away = m.get("home", {}), m.get("away", {})
        rows.append({
            "matchup_period": period,
            "home_team_id": home.get("teamId"),
            "home_points": home.get("totalPoints"),
            "away_team_id": away.get("teamId"),
            "away_points": away.get("totalPoints"),
        })
    return pd.DataFrame(rows)
