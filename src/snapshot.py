"""Save a dated snapshot of the league: python -m src.snapshot

Writes data/raw/YYYY-MM-DD/ (gitignored). Stops before saving anything if the
league's scoring differs from config/scoring_weights.json or the season year is
wrong. Prints only counts and dates: no league id, team names or manager names.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone

from src import espn_client as espn

# ESPN labels a season by its ending year: 2026-27 is 2027.
DEFAULT_YEAR = 2027


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=DEFAULT_YEAR,
                        help="season ending year (2026-27 = 2027)")
    parser.add_argument("--free-agents", type=int, default=150,
                        help="how many free agents to save")
    args = parser.parse_args(argv)

    try:
        creds = espn.load_env()
        league = espn.connect(args.year, creds)
        raw = espn.fetch_raw_league(league)
    except espn.ConfigError as e:
        print(f"Config problem: {e}")
        return 1
    except Exception as e:
        # espn_api error messages can contain the league id, so print only the
        # error type. Common causes: wrong LEAGUE_ID, league not public, wrong year.
        print(f"Could not load the league from ESPN ({type(e).__name__}). "
              "Check LEAGUE_ID, that the league is public (or cookies are set), and --year.")
        return 1

    if espn.season_year(raw) != args.year:
        print(f"Season mismatch: asked for {args.year}, ESPN returned {espn.season_year(raw)}.")
        return 1

    problems = espn.check_scoring(espn.scoring_items(raw), espn.load_weights())
    if problems:
        print("Scoring does NOT match config/scoring_weights.json. Nothing saved.")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("Scoring matches config/scoring_weights.json.")

    out = espn.REPO_ROOT / "data" / "raw" / date.today().isoformat()
    out.mkdir(parents=True, exist_ok=True)

    with open(out / "league_raw.json", "w") as f:
        json.dump(raw, f)

    teams = espn.teams_table(raw)
    rosters = espn.rosters_table(raw)
    matchups = espn.matchup_table(raw)
    free_agents = espn.fetch_free_agents(league, size=args.free_agents)

    teams.to_csv(out / "teams.csv", index=False)
    rosters.to_csv(out / "rosters.csv", index=False)
    matchups.to_csv(out / "matchups.csv", index=False)
    free_agents.to_csv(out / "free_agents.csv", index=False)

    settings = {
        "saved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "season_year": espn.season_year(raw),
        "matchup_period": espn.current_matchup_period(raw),
        "lineup_slots": espn.lineup_slots(raw),
    }
    try:
        override = espn.load_adds_override()
    except espn.ConfigError as e:
        print(f"Ignoring add-limit override: {e}")
        override = None
    # Days in the matchup: not wired in yet (pending a check of ESPN's data),
    # so a per-day league needs the override for now.
    budget = espn.acquisition_budget(raw, days_in_matchup=None, override=override)
    settings["matchup_acquisition_limit"] = budget["limit"]
    settings["matchup_acquisition_limit_source"] = budget["source"]

    limit = budget["limit"]
    limit_text = "unknown" if limit is None and "unknown" in budget["source"] else (
        "none" if limit is None else str(limit))

    my_id = creds["my_team_id"]
    my_adds = None
    if my_id is None:
        print("MY_TEAM_ID not set in .env (needed from Milestone 4 on).")
    elif my_id in set(teams["team_id"]):
        my_adds = int(teams.set_index("team_id").loc[my_id, "adds_used_this_matchup"])
        left = espn.adds_left(limit, my_adds)
        print(f"MY_TEAM_ID found in league; adds used this matchup: {my_adds}, "
              f"adds left: {'unknown' if left is None else left}")
        if limit is not None and my_adds > limit:
            print(f"WARNING: {my_adds} adds used but limit is {limit}. "
                  "The limit reading is probably wrong; set an override.")
    else:
        print("MY_TEAM_ID is not a team in this league. Check teams.csv.")

    settings["my_adds_used"] = my_adds
    settings["my_adds_left"] = espn.adds_left(limit, my_adds) if my_adds is not None else None
    with open(out / "settings.json", "w") as f:
        json.dump(settings, f, indent=2)

    print(f"Season {settings['season_year']}, matchup period {settings['matchup_period']}")
    print(f"Lineup slots: {settings['lineup_slots']}")
    print(f"Acquisition limit this matchup: {limit_text} ({budget['source']})")
    print(f"Saved {len(teams)} teams, {len(rosters)} rostered players, "
          f"{len(matchups)} matchups, {len(free_agents)} free agents")
    print(f"Snapshot: data/raw/{out.name}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
