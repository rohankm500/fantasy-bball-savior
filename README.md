# fantasy-bball-savior
I need this bad boy to save me from punishment

## Status
Milestone 1 of [PLAN.md](PLAN.md): connect to ESPN and save a daily snapshot.

## Setup
```bash
pip install -r requirements.txt
cp .env.example .env   # then fill in LEAGUE_ID, ESPN_S2, SWID
```
Credentials can also come from environment variables. They are never printed.

## Daily snapshot
```bash
python -m src.snapshot
```
Each run checks the league's scoring against `config/league_config.py` and
stops if they differ. It also compares the add limit (`ADD_LIMIT`,
`ADD_LIMIT_PERIOD` in the same file) and warns, but still saves, if ESPN
reports something different. It then saves settings, all rosters, the current matchup,
the top 250 free agents, and adds used per matchup to
`data/raw/snapshots/<date>_sp<scoring day>.json.gz` (about 0.9 MB). That
folder is gitignored because it holds real names. Run it once a day, before
games start: the free-agent pool cannot be rebuilt later.

To find days you missed (exits 1 if any are missing):
```bash
python -m src.snapshot --check
```

All ESPN access lives in `src/espn_client.py`, and it is read-only.

## Tests
```bash
python -m pytest
```
