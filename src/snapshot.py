"""Save a dated snapshot of the league: settings, rosters, matchup, free agents.

Run from the repo root:
    python -m src.snapshot           # take today's snapshot
    python -m src.snapshot --check   # list missing days, exit 1 if any

Snapshots go to data/raw/ (gitignored) because they hold real names.
The free-agent pool changes daily and cannot be rebuilt later, so run this
once a day.
"""

import argparse
import gzip
import json
import sys
import warnings
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from config.league_config import (
    ADD_LIMIT,
    ADD_LIMIT_PERIOD,
    FREE_AGENT_POOL_SIZE,
    SCORING_WEIGHTS,
    SEASON_YEAR,
)

# The NBA schedules its day in US Eastern time, so snapshots are dated that way.
# A 9 PM Pacific run is still "today", not tomorrow as a UTC date would say.
NBA_TZ = ZoneInfo("America/New_York")

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "snapshots"


class ScoringMismatchError(RuntimeError):
    """League scoring differs from config/league_config.py. Stop and look."""


def scoring_differences(league_weights, config_weights):
    """Return a list of human-readable differences; empty means they match."""
    diffs = []
    for stat in sorted(set(league_weights) | set(config_weights)):
        league_val = league_weights.get(stat)
        config_val = config_weights.get(stat)
        if league_val is None:
            diffs.append(f"{stat}: config {config_val}, league does not score it")
        elif config_val is None:
            diffs.append(f"{stat}: league {league_val}, missing from config")
        elif float(league_val) != float(config_val):
            diffs.append(f"{stat}: league {league_val}, config {config_val}")
    return diffs


def check_scoring(league_weights, config_weights=SCORING_WEIGHTS):
    diffs = scoring_differences(league_weights, config_weights)
    if diffs:
        raise ScoringMismatchError(
            "League scoring does not match config:\n  " + "\n  ".join(diffs)
        )


class AddLimitMismatchWarning(UserWarning):
    """League add limit differs from config. Snapshot is still saved."""


def league_add_limit(acquisitions):
    """ESPN's add limit as (limit, "day" or "matchup")."""
    period = "day" if acquisitions["matchup_limit_per_scoring_period"] else "matchup"
    return acquisitions["matchup_acquisition_limit"], period


def add_limit_differences(acquisitions, limit=ADD_LIMIT, period=ADD_LIMIT_PERIOD):
    league_limit, league_period = league_add_limit(acquisitions)
    diffs = []
    if league_limit is None or float(league_limit) != float(limit):
        diffs.append(f"limit: league {league_limit}, config {limit}")
    if league_period != period:
        diffs.append(f"period: league {league_period}, config {period}")
    return diffs


def check_add_limit(acquisitions, limit=ADD_LIMIT, period=ADD_LIMIT_PERIOD):
    """Warn, never stop: a missed snapshot day can't be recovered."""
    diffs = add_limit_differences(acquisitions, limit, period)
    if diffs:
        warnings.warn(
            "WARNING: league add limit differs from config/league_config.py: "
            + "; ".join(diffs) + ". Snapshot saved anyway; update the config.",
            AddLimitMismatchWarning,
            stacklevel=2,
        )
    return diffs


def nba_date(moment=None):
    """The NBA (US Eastern) calendar date for a UTC datetime, default now."""
    moment = moment or datetime.now(timezone.utc)
    return moment.astimezone(NBA_TZ).date()


def snapshot_path(data, root=RAW_DIR):
    """data/raw/snapshots/<Eastern date>_sp<scoring period>.json.gz"""
    day = nba_date(datetime.fromisoformat(data["meta"]["taken_at_utc"]))
    sp = data["meta"]["current_scoring_period"]
    return Path(root) / f"{day}_sp{sp:03d}.json.gz"


def save_snapshot(data, root=RAW_DIR):
    """Check scoring, then write the gzipped snapshot. Refuses to overwrite."""
    check_scoring(data["settings"]["scoring_weights"])
    check_add_limit(data["settings"]["acquisitions"])
    path = snapshot_path(data, root)
    plain = path.with_suffix("")  # older uncompressed snapshots: .json
    if path.exists() or plain.exists():
        raise FileExistsError(f"Snapshot already exists: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f, default=str)
    return path


def load_snapshot(path):
    """Read a snapshot, gzipped or plain."""
    path = Path(path)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def snapshot_dates(root=RAW_DIR):
    """Eastern dates that have at least one snapshot."""
    root = Path(root)
    if not root.exists():
        return set()
    return {date.fromisoformat(p.name[:10]) for p in root.glob("????-??-??_sp*.json*")}


def missing_dates(root=RAW_DIR, today=None):
    """Days from the first snapshot through today with no snapshot."""
    have = snapshot_dates(root)
    if not have:
        return []
    today = today or nba_date()
    day, gaps = min(have), []
    while day <= today:
        if day not in have:
            gaps.append(day)
        day += timedelta(days=1)
    return gaps


def summary_lines(data):
    """A short report with counts only: no team or player names."""
    meta, settings = data["meta"], data["settings"]
    me = next(t for t in data["teams"] if t["team_id"] == meta["my_team_id"])
    league_limit, league_period = league_add_limit(settings["acquisitions"])
    match = ("matches config" if not add_limit_differences(settings["acquisitions"])
             else "DIFFERS from config")
    return [
        f"Season year {meta['season_year']}, matchup {meta['current_matchup_period']}, "
        f"scoring day {meta['current_scoring_period']}",
        f"Scoring: {len(settings['scoring_weights'])} stats, matches config",
        f"Lineup slots: {settings['lineup_slots']}",
        f"Teams: {len(data['teams'])}, my roster: {len(me['roster'])} players",
        f"Matchups this period: {len(data['matchups'])}",
        f"Free agents saved: {len(data['free_agents'])}",
        f"Add limit: {ADD_LIMIT} per {ADD_LIMIT_PERIOD} "
        f"(league: {league_limit} per {league_period}, {match})",
        f"My adds this matchup: {me['adds_this_matchup']}",
    ]


def check_main(root=RAW_DIR):
    have, gaps = snapshot_dates(root), missing_dates(root)
    if not have:
        print("No snapshots yet.")
        return 1
    print(f"{len(have)} snapshot days, {min(have)} to {max(have)}")
    if gaps:
        print(f"MISSING {len(gaps)} day(s): " + ", ".join(map(str, gaps)))
        return 1
    print("No missing days.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="list missing days")
    if parser.parse_args(argv).check:
        sys.exit(check_main(RAW_DIR))

    today = nba_date()
    if today in snapshot_dates(RAW_DIR):
        print(f"Already have a snapshot for {today} (US Eastern). Nothing to do.")
        return

    from src import espn_client

    league = espn_client.connect(SEASON_YEAR)
    data = espn_client.fetch_league_data(league, FREE_AGENT_POOL_SIZE)
    path = save_snapshot(data)
    for line in summary_lines(data):
        print(line)
    print(f"Saved {path.relative_to(RAW_DIR.parent.parent.parent)} "
          f"({path.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
