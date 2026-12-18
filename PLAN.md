# Project Plan

## The question
Given my roster, my opponent's roster, and who is available, which pickup
raises my chance of winning this week the most?

## Why points leagues suit this
Every box score becomes one number, so a matchup is two totals racing each
other. That makes the simulation simple enough to explain and test properly.

The catch is lineup slots. A player only helps on days he can be started, so a
good player on a crowded night can be worth less than an average one on a quiet
night. Measuring that is the most interesting part of the project.

## Version one

### 0. Safe setup
Create the repo, `.gitignore`, `.env.example`, and an empty test suite. The
`.gitignore` also covers the local protect-list config (`config/*.local.*`).

**Done when:** a fake secret in `.env` does not show up in `git status`.

### 1. Connect and start saving data
Pull settings, rosters, the current matchup, and free agents. Save a dated
snapshot each day. Settings include the acquisition limit per matchup, and the
snapshot records how many adds have been used so far this matchup.

Start this early. The free-agent pool changes daily and may not be recoverable
later, so missed days could limit the backtest.

**Done when:** scoring matches the league settings and one snapshot is saved.

### 2. Scoring
Convert box scores into fantasy points.

**Done when:** the test cases in `CLAUDE.md` pass and several real games match
ESPN's totals.

### 3. Projections
Estimate each player's average, game-to-game spread, and chance of playing.

- Baseline: season average
- Challenger: recent games blended with the season average
- Notebook question: how many recent games best predict the next week?

**Done when:** both are tested on past weeks using only data from before each week.

### 4. Matchup simulator
For each remaining day, choose the best legal lineup for both teams, draw player
scores, and add them to the current totals. Repeat thousands of times.

Scope: in normal use, simulate only my matchup (`MY_TEAM_ID` against this week's
opponent). The other matchups are simulated only for the scorecard.

**Done when:** it outputs a win probability and a likely score range, and an
evenly matched test case lands near 50%.

### 5. Pickup ranker
For each realistic add and drop pair, rerun the simulation and measure the
change in win probability. Use the same random draws for every comparison so
noise does not decide the ranking. Only moves for my roster are considered.

- **Add budget.** Adds are limited per matchup. Each move costs one add, and the
  ranker never suggests more moves than the adds left. It works greedily: it
  ranks the best single move now. Known limit: greedy can spend an add early
  that a later day needed. The README says so.
- **Drop guard.** A player is never a drop candidate if their rest-of-season
  value beats the best available free agent's, or if they are on a manual
  protect list kept in a gitignored local config. A player with no games this
  week is not droppable for that reason alone.

**Done when:** it prints the top five moves with the gain, usable games, and a
one-line reason for each; it shows adds used and left this matchup; and a test
proves a protected player is never suggested as a drop.

### 6. Scorecard
Save predictions before games start, then compare them with results.

- Projections: average error against the baseline
- Win odds: Brier score, plus whether 70% calls win about 70% of the time
- Predict every matchup in the league, not just mine. About 100 graded matchups
  a season instead of about 20, which is enough to start judging calibration.
  The extra cost is a few simulations a week.

**Done when:** one command updates the scorecard and the README shows it, wins
and misses included.

## Version two: trades
1. Find swaps that improve both teams' expected startable points.
2. Score the chance of a yes from roster need, standings, and perceived value.
3. Label that score a heuristic. One league has too few trades to train a model.
4. Keep real targets and notes on managers private. Publish anonymized examples.
5. Search consolidation trades first (give 2 or 3 players, get 1 better one).
   My roster starts weaker overall, so the main goal is more rest-of-season
   startable value. The second goal is standings: being behind justifies taking
   on more variance. The current matchup is mostly a pickup problem.
6. Value the freed roster spot. A 2-for-1 loses games in a points league unless
   the open spot is filled, so show each trade's value with and without the best
   free agent in that spot.

## Showing the thinking
- `README.md`: question, approach, results, limits, and how AI was used
- `DECISIONS.md`: one short entry per real choice, written by me
- Notebooks: a question first, then the answer
- Commits: small, with messages that say why

### Decision entry template
```
## [Date] Short title
Question:
Options I considered:
What I chose and why:
What would change my mind:
```

### Good first entries
- Why win probability instead of total projected points?
- How much should recent games count?
- How should a questionable player be treated?

## Main risks
- The ESPN library is unofficial and could break. All calls sit in one file.
- Injury news moves faster than the data. Show when data was last updated.
- One season is a small sample. State that next to every result.

## First prompt for Claude Code
> Read CLAUDE.md and PLAN.md. Walk me through Milestone 0 only. Show me the plan
> first, explain each file in a sentence, and wait for my OK before creating anything.
