import pytest

from src.league_check import ScoringMismatch
from src.snapshot import SeasonMismatch, build_snapshot, save_snapshot
from tests import fake_espn


def raw(**kw):
    return {"league": fake_espn.raw_league(**kw), "free_agents": fake_espn.raw_free_agents()}


def test_snapshot_writes_raw_json_and_tidy_csvs(tmp_path):
    snap = build_snapshot(raw(), fake_espn.SWID, 2027)
    out = save_snapshot(snap, tmp_path / "2026-12-21")
    names = sorted(p.name for p in out.iterdir())
    assert names == ["free_agents.csv", "free_agents.json", "league.json",
                     "matchups.csv", "rosters.csv", "settings.json"]
    assert len(snap["csv"]["rosters"]) == 3
    assert snap["csv"]["rosters"]["is_mine"].sum() == 2
    assert len(snap["csv"]["matchups"]) == 1  # current period only


def test_adds_used_and_left_are_recorded():
    s = build_snapshot(raw(my_adds=1, matchup_limit=4), fake_espn.SWID, 2027)["summary"]
    assert s["adds_used_this_matchup"] == 1
    assert s["adds_left_this_matchup"] == 3


def test_wrong_season_stops():
    with pytest.raises(SeasonMismatch):
        build_snapshot(raw(season=2026), fake_espn.SWID, 2027)


def test_scoring_mismatch_stops_before_anything_is_built():
    items = [(s, 3 if s == 2 else p) for s, p in fake_espn.DEFAULT_ITEMS]
    with pytest.raises(ScoringMismatch):
        build_snapshot(raw(items=items), fake_espn.SWID, 2027)
