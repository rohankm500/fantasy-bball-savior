"""Project-wide league settings that are safe to commit.

Scoring weights live here and nowhere else. On every connection the snapshot
step compares them with the league's real settings and stops if they differ.
"""

# ESPN labels a season by its ending year: 2026-27 is 2027.
# Confirmed against the live league on first connection (2026-12-21).
SEASON_YEAR = 2027

# ESPN default points scoring, keyed by stat abbreviation.
SCORING_WEIGHTS = {
    "PTS": 1,
    "3PM": 1,
    "FGM": 2,
    "FGA": -1,
    "FTM": 1,
    "FTA": -1,
    "REB": 1,
    "AST": 2,
    "STL": 4,
    "BLK": 4,
    "TO": -2,  # ESPN's abbreviation for turnovers (TOV)
}

# Add (acquisition) limit. ESPN reports this too; each snapshot compares the
# two and warns if they differ, but still saves so no day of data is lost.
# Edit these two lines if the league changes the rule.
ADD_LIMIT = 1             # adds allowed per period
ADD_LIMIT_PERIOD = "day"  # "day" (per scoring day) or "matchup"

# How many free agents to save per snapshot, ranked by percent owned.
FREE_AGENT_POOL_SIZE = 250
