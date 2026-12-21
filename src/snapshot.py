"""Save a dated snapshot of the league: settings, rosters, matchup, free agents.

Run from the repo root:
    python -m src.snapshot

Snapshots go to data/raw/ (gitignored) because they hold real names.
The free-agent pool changes daily and cannot be rebuilt later, so run this
once a day.
"""

import json
from pathlib import Path

from config.league_config import FREE_AGENT_POOL_SIZE, SCORING_WEIGHTS, SEASON_YEAR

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


def snapshot_path(data, root=RAW_DIR):
    """data/raw/snapshots/<date>_sp<scoring period>.json, date in UTC."""
    date = data["meta"]["taken_at_utc"][:10]
    sp = data["meta"]["current_scoring_period"]
    return Path(root) / f"{date}_sp{sp:03d}.json"


def save_snapshot(data, root=RAW_DIR):
    """Check scoring, then write the snapshot. Refuses to overwrite."""
    check_scoring(data["settings"]["scoring_weights"])
    path = snapshot_path(data, root)
    if path.exists():
        raise FileExistsError(f"Snapshot already exists: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, default=str))
    return path


def summary_lines(data):
    """A short report with counts only: no team or player names."""
    meta, settings = data["meta"], data["settings"]
    me = next(t for t in data["teams"] if t["team_id"] == meta["my_team_id"])
    acq = settings["acquisitions"]
    return [
        f"Season year {meta['season_year']}, matchup {meta['current_matchup_period']}, "
        f"scoring day {meta['current_scoring_period']}",
        f"Scoring: {len(settings['scoring_weights'])} stats, matches config",
        f"Lineup slots: {settings['lineup_slots']}",
        f"Teams: {len(data['teams'])}, my roster: {len(me['roster'])} players",
        f"Matchups this period: {len(data['matchups'])}",
        f"Free agents saved: {len(data['free_agents'])}",
        f"Acquisition limit: {acq['matchup_acquisition_limit']} "
        f"(per scoring period: {acq['matchup_limit_per_scoring_period']})",
        f"My adds this matchup: {me['adds_this_matchup']}",
    ]


def main():
    from src import espn_client

    league = espn_client.connect(SEASON_YEAR)
    data = espn_client.fetch_league_data(league, FREE_AGENT_POOL_SIZE)
    path = save_snapshot(data)
    for line in summary_lines(data):
        print(line)
    print(f"Saved {path.relative_to(RAW_DIR.parent.parent.parent)} "
          f"({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
