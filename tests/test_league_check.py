import pytest

from src.league_check import (ScoringMismatch, check_scoring, compare_scoring,
                              load_scoring_config, outcome_points)


def config():
    return load_scoring_config()


def test_config_has_the_eleven_default_weights():
    assert config() == {"PTS": 1, "3PM": 1, "FGM": 2, "FGA": -1, "FTM": 1, "FTA": -1,
                        "REB": 1, "AST": 2, "STL": 4, "BLK": 4, "TOV": -2}


def test_outcome_values_match_hand_checked_cases():
    pts = outcome_points(config())
    assert pts["made two"] == 3
    assert pts["made three"] == 5
    assert pts["missed two"] == -1
    assert pts["missed three"] == -1
    assert pts["made free throw"] == 1
    assert pts["missed free throw"] == -1


def test_identical_scoring_passes():
    check_scoring(config(), config())


def test_missed_shot_encoding_is_treated_as_equivalent():
    # FGM +1 and missed FG -1 gives the same points as FGM +2, FGA -1.
    league = dict(config())
    del league["FGA"], league["FTA"]
    league.update({"FGM": 1, "FGMI": -1, "FTM": 0, "FTMI": -1})
    assert compare_scoring(config(), league) == []


def test_different_weight_stops():
    league = dict(config(), STL=3)
    with pytest.raises(ScoringMismatch, match="steal"):
        check_scoring(league, config())


def test_stat_the_config_does_not_model_stops():
    league = dict(config(), DD=5)
    with pytest.raises(ScoringMismatch, match="DD"):
        check_scoring(league, config())
