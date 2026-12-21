# fantasy-bball-savior
I need this bad boy to save me from punishment.

A Python tool for one ESPN head-to-head points league: estimate the odds of
winning the current matchup and rank free-agent pickups by how much they raise
those odds. Roadmap: `PLAN.md`.

## Status
- Milestone 0, safe setup: done
- Milestone 1, connect and save daily snapshots: built and tested offline;
  first live run pending

## Setup
```bash
pip install -r requirements.txt
```
Credentials (`ESPN_S2`, `SWID`, `LEAGUE_ID`) come from environment variables or
a local `.env` (copy `.env.example`). They are never printed or committed.

## Daily snapshot
```bash
python -m src.snapshot
```
Read-only. It checks that ESPN's season matches `config/league.json` and that
league scoring matches `config/scoring.json` (compared per outcome, so equivalent
encodings such as "FGA -1" vs "missed FG -1" pass). If either differs, it stops
without saving. Otherwise it writes `data/raw/YYYY-MM-DD/` (gitignored): ESPN's
raw JSON, parsed settings with adds used and left this matchup, and CSVs of
rosters, free agents and current matchups.

## Tests
```bash
python -m pytest
```
Tests use a fake league in `tests/fake_espn.py` and never touch the network.
