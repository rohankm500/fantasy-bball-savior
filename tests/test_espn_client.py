"""Offline tests for src/espn_client.py, using a hand-made fake of ESPN's raw JSON."""

import copy

import pytest

from src import espn_client as espn

WEIGHTS = espn.load_weights()

# ESPN default points scoring, in ESPN's raw format.
DEFAULT_ITEMS = [
    {"statId": 0, "points": 1.0},    # PTS
    {"statId": 17, "points": 1.0},   # 3PM
    {"statId": 13, "points": 2.0},   # FGM
    {"statId": 14, "points": -1.0},  # FGA
    {"statId": 15, "points": 1.0},   # FTM
    {"statId": 16, "points": -1.0},  # FTA
    {"statId": 6, "points": 1.0},    # REB
    {"statId": 3, "points": 2.0},    # AST
    {"statId": 2, "points": 4.0},    # STL
    {"statId": 1, "points": 4.0},    # BLK
    {"statId": 11, "points": -2.0},  # TOV
]

FAKE_RAW = {
    "seasonId": 2027,
    "status": {"currentMatchupPeriod": 8},
    "settings": {
        "scoringSettings": {"scoringItems": DEFAULT_ITEMS},
        "rosterSettings": {"lineupSlotCounts": {"0": 1, "1": 1, "4": 1, "11": 3, "12": 3, "13": 1, "14": 0}},
        "acquisitionSettings": {"matchupAcquisitionLimit": 4},
    },
    "teams": [
        {"id": 1, "record": {"overall": {"wins": 5, "losses": 2, "ties": 0}},
         "transactionCounter": {"matchupAcquisitionTotals": {"7": 4, "8": 2}},
         "roster": {"entries": [
             {"playerId": 101, "lineupSlotId": 0,
              "playerPoolEntry": {"player": {"fullName": "Player A", "eligibleSlots": [0, 5, 11],
                                             "injuryStatus": "ACTIVE"}}},
         ]}},
        {"id": 2, "record": {"overall": {"wins": 2, "losses": 5, "ties": 0}}},
    ],
    "schedule": [
        {"matchupPeriodId": 7, "home": {"teamId": 1, "totalPoints": 900}, "away": {"teamId": 2, "totalPoints": 850}},
        {"matchupPeriodId": 8, "home": {"teamId": 1, "totalPoints": 410.5}, "away": {"teamId": 2, "totalPoints": 388}},
    ],
}


# ---- scoring weights

def test_hand_checked_box_score_is_53():
    box = {"PTS": 25, "FGM": 9, "FGA": 18, "3PM": 3, "FTM": 4, "FTA": 5,
           "REB": 8, "AST": 6, "STL": 2, "BLK": 1, "TOV": 3}
    assert sum(WEIGHTS["weights"][s] * v for s, v in box.items()) == 53


def test_default_scoring_matches_config():
    assert espn.check_scoring(DEFAULT_ITEMS, WEIGHTS) == []


def test_changed_weight_is_flagged():
    items = copy.deepcopy(DEFAULT_ITEMS)
    items[-1]["points"] = -1.0  # TOV
    problems = espn.check_scoring(items, WEIGHTS)
    assert len(problems) == 1 and "TOV" in problems[0]


def test_missing_stat_is_flagged():
    items = [i for i in DEFAULT_ITEMS if i["statId"] != 2]  # league drops STL
    assert any("STL" in p for p in espn.check_scoring(items, WEIGHTS))


def test_extra_scored_stat_is_flagged():
    items = DEFAULT_ITEMS + [{"statId": 37, "points": 5.0}]  # double-double bonus
    assert any("37" in p for p in espn.check_scoring(items, WEIGHTS))


def test_extra_zero_point_stat_is_fine():
    items = DEFAULT_ITEMS + [{"statId": 37, "points": 0}]
    assert espn.check_scoring(items, WEIGHTS) == []


def test_position_overrides_are_flagged():
    items = copy.deepcopy(DEFAULT_ITEMS)
    items[0]["pointsOverrides"] = {"16": 2.0}
    assert any("override" in p for p in espn.check_scoring(items, WEIGHTS))


# ---- .env loading

def test_missing_league_id_gives_clear_error(tmp_path, monkeypatch):
    monkeypatch.delenv("LEAGUE_ID", raising=False)
    env = tmp_path / ".env"
    env.write_text("LEAGUE_ID=\nESPN_S2=\nSWID=\n")
    with pytest.raises(espn.ConfigError, match="LEAGUE_ID"):
        espn.load_env(env)


def test_public_league_needs_only_league_id(tmp_path, monkeypatch):
    for k in ("LEAGUE_ID", "ESPN_S2", "SWID", "MY_TEAM_ID"):
        monkeypatch.delenv(k, raising=False)
    env = tmp_path / ".env"
    env.write_text("LEAGUE_ID=12345\nESPN_S2=\nSWID=\n")
    creds = espn.load_env(env)
    assert creds == {"league_id": 12345, "espn_s2": None, "swid": None, "my_team_id": None}
    with pytest.raises(espn.ConfigError, match="MY_TEAM_ID"):
        espn.require_my_team_id(creds)


def test_my_team_id_is_read(tmp_path, monkeypatch):
    for k in ("LEAGUE_ID", "MY_TEAM_ID"):
        monkeypatch.delenv(k, raising=False)
    env = tmp_path / ".env"
    env.write_text("LEAGUE_ID=12345\nMY_TEAM_ID=7\n")
    assert espn.require_my_team_id(espn.load_env(env)) == 7


def test_team_name_in_my_team_id_is_rejected(tmp_path, monkeypatch):
    for k in ("LEAGUE_ID", "MY_TEAM_ID"):
        monkeypatch.delenv(k, raising=False)
    env = tmp_path / ".env"
    env.write_text("LEAGUE_ID=12345\nMY_TEAM_ID=Some Team\n")
    with pytest.raises(espn.ConfigError, match="number"):
        espn.load_env(env)


# ---- raw JSON parsing

def test_settings_parsing():
    assert espn.season_year(FAKE_RAW) == 2027
    assert espn.current_matchup_period(FAKE_RAW) == 8
    assert espn.lineup_slots(FAKE_RAW) == {"PG": 1, "SG": 1, "C": 1, "UT": 3, "BE": 3, "IR": 1}


# ---- acquisition budget (FAKE_RAW is matchup period 8)

def _raw_with_acq(**acq):
    raw = copy.deepcopy(FAKE_RAW)
    raw["settings"]["acquisitionSettings"] = acq
    return raw


def test_per_matchup_limit_is_flat():
    b = espn.acquisition_budget(_raw_with_acq(matchupAcquisitionLimit=4))
    assert b == {"limit": 4, "source": "ESPN: per matchup"}


def test_per_day_limit_times_days():
    raw = _raw_with_acq(matchupAcquisitionLimit=1.0, matchupLimitPerScoringPeriod=True)
    b = espn.acquisition_budget(raw, days_in_matchup=7)
    assert b["limit"] == 7 and repr(b["limit"]) == "7"


def test_per_day_limit_without_days_is_unknown_not_a_guess():
    raw = _raw_with_acq(matchupAcquisitionLimit=1, matchupLimitPerScoringPeriod=True)
    b = espn.acquisition_budget(raw)
    assert b["limit"] is None and "unknown" in b["source"]


def test_no_acquisition_limit_is_none():
    b = espn.acquisition_budget(_raw_with_acq(matchupAcquisitionLimit=-1))
    assert b["limit"] is None and "no limit" in b["source"]


def test_override_for_current_period_wins():
    raw = _raw_with_acq(matchupAcquisitionLimit=1, matchupLimitPerScoringPeriod=True)
    b = espn.acquisition_budget(raw, override={"matchup_period": 8, "limit": 7})
    assert b == {"limit": 7, "source": "manual override"}


def test_override_for_old_period_is_ignored():
    raw = _raw_with_acq(matchupAcquisitionLimit=4)
    b = espn.acquisition_budget(raw, override={"matchup_period": 7, "limit": 9})
    assert b["limit"] == 4


def test_adds_left():
    assert espn.adds_left(7, 4) == 3
    assert espn.adds_left(7, 9) == 0
    assert espn.adds_left(None, 4) is None


def test_override_file(tmp_path):
    f = tmp_path / "adds_override.local.json"
    assert espn.load_adds_override(f) is None
    f.write_text('{"matchup_period": 9, "limit": 7}')
    assert espn.load_adds_override(f) == {"matchup_period": 9, "limit": 7}
    f.write_text('{"matchup_period": 9, "limit": "seven"}')
    with pytest.raises(espn.ConfigError):
        espn.load_adds_override(f)


def test_adds_used_counts_only_current_matchup():
    teams = espn.teams_table(FAKE_RAW).set_index("team_id")
    assert teams.loc[1, "adds_used_this_matchup"] == 2
    assert teams.loc[2, "adds_used_this_matchup"] == 0
    assert "name" not in teams.columns


def test_rosters_and_matchups():
    rosters = espn.rosters_table(FAKE_RAW)
    assert rosters.iloc[0].to_dict()["eligible_slots"] == "PG|G|UT"
    matchups = espn.matchup_table(FAKE_RAW)
    assert len(matchups) == 1 and matchups.iloc[0]["home_points"] == 410.5
