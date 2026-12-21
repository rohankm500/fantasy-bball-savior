"""Save a dated snapshot of the league. Run daily:  python -m src.snapshot

Writes to data/raw/YYYY-MM-DD/ (gitignored):
  league.json, free_agents.json   ESPN's raw responses, so old days can be re-parsed
  settings.json                   parsed settings, scoring, and adds used/left
  rosters.csv, free_agents.csv, matchups.csv   tidy tables

Stops before saving anything if the season or scoring doesn't match the config.
Prints counts only: no secrets, no team or manager names.
"""

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from src import espn_client
from src.league_check import ScoringMismatch, check_scoring

ROOT = Path(__file__).resolve().parent.parent
LEAGUE_CONFIG = ROOT / "config" / "league.json"
RAW_DIR = ROOT / "data" / "raw"


class SeasonMismatch(Exception):
    """ESPN returned a different season than config/league.json asks for."""


def build_snapshot(raw, swid, expected_year):
    """Check raw data and turn it into the files to save. No I/O."""
    league = raw["league"]
    settings = espn_client.parse_settings(league)
    if settings["season_id"] != expected_year:
        raise SeasonMismatch(
            f"ESPN returned season {settings['season_id']}, "
            f"config/league.json expects {expected_year}. Stopping."
        )

    scoring = espn_client.parse_scoring(league)
    check_scoring(scoring)

    my_team = espn_client.find_my_team_id(league, swid)
    period = settings["current_matchup_period"]
    used = espn_client.adds_used(league, my_team, period) if my_team is not None else None
    limit = settings["matchup_acquisition_limit"]
    left = limit - used if limit is not None and used is not None else None

    rosters = pd.DataFrame(espn_client.parse_rosters(league))
    if not rosters.empty:
        rosters["is_mine"] = rosters["team_id"] == my_team
    matchups = pd.DataFrame(espn_client.parse_matchups(league, period))
    if not matchups.empty:
        matchups["is_mine"] = (matchups["home_team_id"] == my_team) | (
            matchups["away_team_id"] == my_team
        )

    summary = dict(settings)
    summary.update({
        "league_scoring": scoring,
        "my_team_id": my_team,
        "adds_used_this_matchup": used,
        "adds_left_this_matchup": left,
    })
    return {
        "json": {"league": league, "free_agents": raw["free_agents"], "settings": summary},
        "csv": {
            "rosters": rosters,
            "free_agents": pd.DataFrame(espn_client.parse_free_agents(raw["free_agents"])),
            "matchups": matchups,
        },
        "summary": summary,
    }


def save_snapshot(snapshot, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in snapshot["json"].items():
        with open(out_dir / f"{name}.json", "w") as f:
            json.dump(data, f, indent=1)
    for name, df in snapshot["csv"].items():
        df.to_csv(out_dir / f"{name}.csv", index=False)
    return out_dir


def _fmt(value):
    return "unknown" if value is None else value


def main(today=None):
    today = today or date.today().isoformat()
    config = json.loads(LEAGUE_CONFIG.read_text())
    year = config["season_year"]
    try:
        creds = espn_client.load_credentials()
    except espn_client.MissingCredentials as err:
        print(err)
        return 1
    raw = espn_client.fetch_raw(year, config["free_agent_pool_size"], creds)
    try:
        snap = build_snapshot(raw, creds["SWID"], year)
    except (SeasonMismatch, ScoringMismatch, ValueError) as err:
        print(err)
        return 1
    out = save_snapshot(snap, RAW_DIR / today)
    s = snap["summary"]
    print(f"Saved snapshot to {out.relative_to(ROOT)}")
    print(f"Season {s['season_id']}, matchup period {s['current_matchup_period']}, "
          f"scoring period {s['scoring_period']}")
    print("Scoring matches config/scoring.json")
    print(f"Lineup slots: {s['lineup_slots']}")
    print(f"Rostered players: {len(snap['csv']['rosters'])}, "
          f"free agents saved: {len(snap['csv']['free_agents'])}")
    if s["my_team_id"] is None:
        print("Could not find your team from SWID; adds used is unknown.")
    print(f"Adds this matchup: used {_fmt(s['adds_used_this_matchup'])}, "
          f"limit {_fmt(s['matchup_acquisition_limit'])}, "
          f"left {_fmt(s['adds_left_this_matchup'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
