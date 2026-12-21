"""Offline tests for Milestone 1. No network, no real league data."""

from datetime import date, datetime, timezone

import pytest

from config.league_config import SCORING_WEIGHTS
from src import espn_client
from src.snapshot import (
    AddLimitMismatchWarning,
    ScoringMismatchError,
    check_add_limit,
    load_snapshot,
    missing_dates,
    nba_date,
    check_scoring,
    save_snapshot,
    scoring_differences,
    summary_lines,
)

# ESPN stat ids paired with the league's points, as the raw payload sends them.
RAW_SCORING_ITEMS = [
    (0, 1.0), (17, 1.0), (13, 2.0), (14, -1.0), (15, 1.0), (16, -1.0),
    (6, 1.0), (3, 2.0), (2, 4.0), (1, 4.0), (11, -2.0),
]


def raw_settings(items=RAW_SCORING_ITEMS):
    return {"scoringSettings": {"scoringItems": [
        {"statId": sid, "points": pts, "pointsOverrides": {}} for sid, pts in items
    ]}}


def fake_snapshot(weights=None):
    return {
        "meta": {"taken_at_utc": "2026-12-21T15:00:00+00:00", "season_year": 2027,
                 "current_matchup_period": 9, "current_scoring_period": 62,
                 "my_team_id": 1},
        "settings": {"scoring_weights": weights or dict(SCORING_WEIGHTS),
                     "lineup_slots": {"PG": 1, "UT": 3},
                     "acquisitions": {"matchup_acquisition_limit": 1.0,
                                      "matchup_limit_per_scoring_period": True}},
        "teams": [{"team_id": 1, "roster": [{}] * 13, "adds_this_matchup": 2}],
        "matchups": [{}],
        "free_agents": [{}] * 5,
    }


def test_espn_stat_ids_translate_to_config_weights():
    weights = espn_client.scoring_weights_from_raw(raw_settings())
    assert scoring_differences(weights, SCORING_WEIGHTS) == []


def test_matching_scoring_passes():
    check_scoring(dict(SCORING_WEIGHTS))


def test_changed_weight_stops():
    league = dict(SCORING_WEIGHTS, STL=3)
    with pytest.raises(ScoringMismatchError, match="STL: league 3, config 4"):
        check_scoring(league)


def test_extra_league_stat_stops():
    league = dict(SCORING_WEIGHTS, DD=5)
    with pytest.raises(ScoringMismatchError, match="DD"):
        check_scoring(league)


def test_missing_league_stat_stops():
    league = {k: v for k, v in SCORING_WEIGHTS.items() if k != "BLK"}
    with pytest.raises(ScoringMismatchError, match="BLK"):
        check_scoring(league)


def test_snapshot_written_with_date_and_day(tmp_path):
    path = save_snapshot(fake_snapshot(), root=tmp_path)
    assert path.name == "2026-12-21_sp062.json.gz"
    assert load_snapshot(path)["meta"]["season_year"] == 2027


def test_snapshot_refuses_to_overwrite(tmp_path):
    save_snapshot(fake_snapshot(), root=tmp_path)
    with pytest.raises(FileExistsError):
        save_snapshot(fake_snapshot(), root=tmp_path)


def test_mismatched_scoring_writes_nothing(tmp_path):
    with pytest.raises(ScoringMismatchError):
        save_snapshot(fake_snapshot(dict(SCORING_WEIGHTS, AST=1)), root=tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_summary_has_no_names():
    snap = fake_snapshot()
    snap["teams"][0]["name"] = "Secret Team Name"
    assert "Secret Team Name" not in "\n".join(summary_lines(snap))


def test_missing_credentials_names_variable_not_value(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("ESPN_S2", "fake-s2-value")
    monkeypatch.setenv("SWID", "fake-swid-value")
    monkeypatch.delenv("LEAGUE_ID", raising=False)
    with pytest.raises(espn_client.MissingCredentialsError) as err:
        espn_client.load_credentials()
    assert "LEAGUE_ID" in str(err.value)
    assert "fake" not in str(err.value)


PER_DAY = {"matchup_acquisition_limit": 1.0, "matchup_limit_per_scoring_period": True}


def test_add_limit_matches_config():
    assert check_add_limit(PER_DAY, limit=1, period="day") == []


def test_changed_add_limit_warns():
    league = dict(PER_DAY, matchup_acquisition_limit=2.0)
    with pytest.warns(AddLimitMismatchWarning, match="limit: league 2.0, config 1"):
        check_add_limit(league, limit=1, period="day")


def test_changed_add_period_warns():
    league = dict(PER_DAY, matchup_limit_per_scoring_period=False)
    with pytest.warns(AddLimitMismatchWarning, match="period: league matchup, config day"):
        check_add_limit(league, limit=1, period="day")


def test_add_limit_mismatch_still_saves(tmp_path):
    snap = fake_snapshot()
    snap["settings"]["acquisitions"]["matchup_acquisition_limit"] = 3.0
    with pytest.warns(AddLimitMismatchWarning):
        path = save_snapshot(snap, root=tmp_path)
    assert path.exists()


def test_refuses_when_older_uncompressed_snapshot_exists(tmp_path):
    (tmp_path / "2026-12-21_sp062.json").write_text("{}")
    with pytest.raises(FileExistsError):
        save_snapshot(fake_snapshot(), root=tmp_path)


def test_missing_dates_finds_gaps(tmp_path):
    for name in ("2026-12-21_sp062.json", "2026-12-23_sp064.json.gz"):
        (tmp_path / name).write_text("")
    assert missing_dates(tmp_path, today=date(2026, 12, 25)) == [
        date(2026, 12, 22), date(2026, 12, 24), date(2026, 12, 25)
    ]


def test_missing_dates_empty_when_no_snapshots(tmp_path):
    assert missing_dates(tmp_path / "nope") == []


def test_us_evening_run_keeps_the_eastern_date(tmp_path):
    # 02:00 UTC on Dec 21 is 9 PM Eastern on Dec 20.
    snap = fake_snapshot()
    snap["meta"]["taken_at_utc"] = "2026-12-21T02:00:00+00:00"
    assert save_snapshot(snap, root=tmp_path).name == "2026-12-20_sp062.json.gz"


def test_nba_date_rolls_over_at_eastern_midnight():
    assert nba_date(datetime(2026, 12, 21, 4, 59, tzinfo=timezone.utc)) == date(2026, 12, 20)
    assert nba_date(datetime(2026, 12, 21, 5, 0, tzinfo=timezone.utc)) == date(2026, 12, 21)


def test_second_run_same_day_skips_without_calling_espn(tmp_path, monkeypatch, capsys):
    import sys
    from src import snapshot

    (tmp_path / f"{nba_date()}_sp001.json.gz").write_text("")
    monkeypatch.setattr(snapshot, "RAW_DIR", tmp_path)
    monkeypatch.setitem(sys.modules, "src.espn_client", None)  # import would fail
    snapshot.main([])
    assert "Already have a snapshot" in capsys.readouterr().out
