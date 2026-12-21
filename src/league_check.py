"""Check that the league's scoring matches config/scoring.json.

ESPN can encode the same scoring in more than one way. For example,
"FGM +2, FGA -1" and "FGM +1, missed FG -1" both make a made two worth 3
and a miss worth -1. Comparing raw stat weights would call those different,
so this module compares the points each basketball *outcome* is worth.
"""

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "scoring.json"

# Each outcome is the set of stat counters one event bumps.
# Stat names follow ESPN's labels, except turnovers, which we call TOV.
OUTCOMES = {
    "made two": {"PTS": 2, "FGM": 1, "FGA": 1},
    "made three": {"PTS": 3, "FGM": 1, "FGA": 1, "3PM": 1, "3PA": 1},
    "missed two": {"FGA": 1, "FGMI": 1},
    "missed three": {"FGA": 1, "3PA": 1, "FGMI": 1, "3PMI": 1},
    "made free throw": {"PTS": 1, "FTM": 1, "FTA": 1},
    "missed free throw": {"FTA": 1, "FTMI": 1},
    "offensive rebound": {"REB": 1, "OREB": 1},
    "defensive rebound": {"REB": 1, "DREB": 1},
    "assist": {"AST": 1},
    "steal": {"STL": 1},
    "block": {"BLK": 1},
    "turnover": {"TOV": 1},
}

COVERED_STATS = {stat for counts in OUTCOMES.values() for stat in counts}


class ScoringMismatch(Exception):
    """The league scores players differently from config/scoring.json."""


def load_scoring_config(path=CONFIG_PATH):
    """Return the configured weights as {stat: points}, ignoring _note keys."""
    with open(path) as f:
        raw = json.load(f)
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def outcome_points(weights):
    """Points each outcome is worth under a {stat: points} weight table."""
    return {
        name: sum(weights.get(stat, 0) * n for stat, n in counts.items())
        for name, counts in OUTCOMES.items()
    }


def compare_scoring(config_weights, league_weights):
    """Return a list of human-readable differences. Empty means they match."""
    problems = []
    ours = outcome_points(config_weights)
    theirs = outcome_points(league_weights)
    for name in OUTCOMES:
        if abs(ours[name] - theirs[name]) > 1e-9:
            problems.append(
                f"{name}: config gives {ours[name]:g}, league gives {theirs[name]:g}"
            )
    for stat, pts in sorted(league_weights.items()):
        if stat not in COVERED_STATS and pts != 0:
            problems.append(
                f"league scores {stat} ({pts:g} pts), which the config does not model"
            )
    return problems


def check_scoring(league_weights, config_weights=None):
    """Raise ScoringMismatch if the league's scoring differs from the config."""
    if config_weights is None:
        config_weights = load_scoring_config()
    problems = compare_scoring(config_weights, league_weights)
    if problems:
        raise ScoringMismatch(
            "League scoring differs from config/scoring.json. Stopping.\n  "
            + "\n  ".join(problems)
        )
