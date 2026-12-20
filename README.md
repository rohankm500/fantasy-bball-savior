# fantasy-bball-savior

A decision tool for one ESPN head-to-head **points** league. It answers one
question: *given my roster, my opponent's, and who is available, which pickup
raises my chance of winning this week the most?*

Roadmap: [`PLAN.md`](PLAN.md). Rules for working on it: [`CLAUDE.md`](CLAUDE.md).

## Status
| Milestone | State |
|---|---|
| 0. Safe setup | done |
| 1. Connect and save daily snapshots | built; first live run pending |
| 2-6. Scoring, projections, simulator, pickups, scorecard | not started |

Nothing here writes to ESPN. The tool is read-only.

## Setup
```bash
pip install -r requirements.txt
cp .env.example .env
```
Fill in `LEAGUE_ID` in `.env`. The league ID is the `leagueId=` number in your
ESPN league URL. For a public league, leave `ESPN_S2` and `SWID` blank. For a
private league, copy those two cookies from your browser. `.env` is gitignored.

Also set `MY_TEAM_ID` to your team's number: the `team_id` column in
`teams.csv` after the first snapshot. Use the number, never the team name.
Simulations and pickups focus on that team. Snapshots still save the whole
league, since ESPN returns it in one request and past days can't be re-fetched.

## Daily snapshot
```bash
python -m src.snapshot            # season 2026-27 (ESPN calls it 2027)
python -m src.snapshot --year 2027
```
It first checks that the league's scoring matches
[`config/scoring_weights.json`](config/scoring_weights.json) and that the season
year is right. If either is off, it stops and saves nothing. Otherwise it
writes `data/raw/YYYY-MM-DD/` (gitignored):

| File | Contents |
|---|---|
| `league_raw.json` | ESPN's raw response, kept so it can be re-parsed later |
| `settings.json` | season, matchup period, lineup slots, this matchup's add limit (and its source), my adds used and left |
| `teams.csv` | team id, record, adds used this matchup (no names) |
| `rosters.csv` | every rostered player and lineup slot |
| `matchups.csv` | this period's matchups and running totals |
| `free_agents.csv` | top free agents with season and ESPN-projected averages |

Why daily: the free-agent pool changes every day, and past pools can't be
fetched later. Missed days are gaps in the backtest.

### Setting this matchup's add limit
If your league limits adds **per day**, ESPN's data gives the daily number, not
the matchup total. Until the tool reads matchup lengths itself, tell it the
limit at the start of each matchup with a gitignored file,
`config/adds_override.local.json`:
```json
{"matchup_period": 9, "limit": 7}
```
`matchup_period` is printed by every snapshot. The override applies only to
that period, so a stale number is never used for next week. The snapshot shows
the limit, where it came from, and your adds left.

### Run it automatically
**Mac (launchd, recommended):**
```bash
scripts/install_launchd.sh
```
This runs the snapshot daily at 9:07 am. Use `--hour 7` for a different hour,
`--dry-run` to preview the job file, or `--uninstall` to remove it. If the Mac is
asleep at that time, launchd runs the job when it wakes. If the Mac is shut
down, that day is skipped. Output goes to `logs/snapshot.log` (gitignored).

**Linux (cron):** add `7 9 * * * /full/path/to/scripts/daily_snapshot.sh` with
`crontab -e`.

**Windows (Task Scheduler):** create a daily basic task. Set the program to
`python`, the arguments to `-m src.snapshot`, and "Start in" to the repo folder.

## Tests
```bash
pytest
```
The tests run offline against a hand-made copy of ESPN's JSON format. They never
touch the network.

## Layout
- `src/espn_client.py`: the only code that talks to ESPN (the library is unofficial and can break)
- `src/snapshot.py`: the daily snapshot command
- `config/scoring_weights.json`: the one place scoring weights live
- `data/raw/`: real league data, never committed
- `data/sample/`: anonymized data, safe to commit
