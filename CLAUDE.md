# Fantasy Basketball Decision Tool

Python project that reads one ESPN head-to-head points league, estimates my odds
of winning the current matchup, and ranks free-agent pickups by how much they
raise those odds. Trades come in version two. Full roadmap: `PLAN.md`.

This is a public portfolio project. The reasoning matters as much as the code.

## How to work with me
- I'm learning Claude Code. Work in small steps and explain each one briefly.
- Propose a short plan before any change that touches more than one file.
- Do one `PLAN.md` milestone at a time. Stop when its "done when" check passes.
- When there is a real modeling choice, give me 2-3 options with tradeoffs and let me pick.
- Never write entries in `DECISIONS.md`. Remind me when a choice deserves one; I write it.
- Say so when a result looks too good, a sample is too small, or my reasoning is off.

## Scoring (ESPN default points)
PTS 1, 3PM 1, FGM 2, FGA -1, FTM 1, FTA -1, REB 1, AST 2, STL 4, BLK 4, TOV -2

Keep weights in one config file. On first connection, compare them with the
league's actual settings and stop if they differ.

Hand-checked test cases:
- Made two = 3, made three = 5, missed field goal = -1
- Made free throw = 1, missed free throw = -1
- 25 PTS, 9-18 FG, 3 3PM, 4-5 FT, 8 REB, 6 AST, 2 STL, 1 BLK, 3 TOV = 53

Roster slots, lineup rules, and the acquisition limit per matchup come from the
league settings. Never hardcode a guess.

## Stack
- Python, pandas, numpy, pytest, matplotlib
- `espn_api` for league data: `from espn_api.basketball import League`
- It is an unofficial library and can break. Keep all ESPN calls in
  `src/espn_client.py` so nothing else depends on it.
- ESPN labels a season by its ending year, so 2026-27 is `year=2027`. Confirm on first run.

## Layout
- `src/espn_client.py`: the only file that talks to ESPN
- `src/scoring.py`: box score to fantasy points
- `src/projections.py`: expected points and spread per player
- `src/simulate.py`: matchup simulation
- `src/pickups.py`: free-agent ranking
- `src/scorecard.py`: predictions against results
- `notebooks/`: one question per notebook
- `data/raw/`: real league data, gitignored
- `data/sample/`: anonymized data, safe to commit
- `tests/`

## Privacy and secrets: hard rules
- `ESPN_S2`, `SWID`, and `LEAGUE_ID` live only in `.env`, which is gitignored.
- Never print, log, or commit those values, and never ask me to paste them in chat.
- Commit `.env.example` with blank values.
- Real team and manager names never reach a commit, including in notebook output.
- My current pickup and trade targets stay out of the public repo.
- The manual protect list (players never to drop) lives in a gitignored local
  config, because it reveals strategy.
- Before every commit, check the staged diff for all of the above.

## Modeling rules
- Scope: snapshots save the whole league (one ESPN request either way, and lost
  days can't be recovered). Simulation and pickup ranking focus on my team,
  identified only by `MY_TEAM_ID` in `.env`, never by name. The scorecard
  grades every matchup.
- Use only information available at prediction time. No future data in backtests.
- Seed every simulation so results can be reproduced.
- Compare every model with a simple baseline, such as season average times games left.
- Report uncertainty and sample size next to every result.
- Drop suggestions account for rest-of-season value, not just this week.
- Read-only: never add, drop, or trade on ESPN.

## Done means
Tests pass, the README still matches the code, and the staged diff is clean.
