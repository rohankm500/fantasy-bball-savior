import pytest

from src import espn_client
from tests import fake_espn


def test_scoring_is_translated_from_stat_ids():
    weights = espn_client.parse_scoring(fake_espn.raw_league())
    assert weights["TOV"] == -2 and weights["FGA"] == -1 and weights["BLK"] == 4


def test_unknown_stat_ids_are_kept_so_the_check_can_flag_them():
    raw = fake_espn.raw_league(items=fake_espn.DEFAULT_ITEMS + [(99, 3)])
    assert espn_client.parse_scoring(raw)["stat_99"] == 3


def test_position_overrides_stop():
    raw = fake_espn.raw_league()
    raw["settings"]["scoringSettings"]["scoringItems"][0]["pointsOverrides"] = {"4": 2}
    with pytest.raises(ValueError, match="overrides"):
        espn_client.parse_scoring(raw)


def test_settings_come_from_the_league():
    s = espn_client.parse_settings(fake_espn.raw_league())
    assert s["lineup_slots"] == {"PG": 1, "SG": 1, "UT": 3, "BE": 3, "IR": 1}
    assert s["matchup_acquisition_limit"] == 4
    assert s["current_matchup_period"] == 9


def test_negative_limit_means_no_limit():
    s = espn_client.parse_settings(fake_espn.raw_league(matchup_limit=-1))
    assert s["matchup_acquisition_limit"] is None


def test_my_team_found_ignoring_braces_and_case():
    assert espn_client.find_my_team_id(fake_espn.raw_league(), fake_espn.SWID) == 1
    assert espn_client.find_my_team_id(fake_espn.raw_league(), "{nobody}") is None


def test_adds_used_counts_only_the_current_matchup():
    raw = fake_espn.raw_league(my_adds=2)
    assert espn_client.adds_used(raw, 1, 9) == 2
    assert espn_client.adds_used(raw, 2, 9) == 0


def test_missing_credentials_name_the_variables_not_values(monkeypatch):
    monkeypatch.setattr(espn_client, "load_dotenv", lambda **kw: None)
    for name in espn_client.CREDENTIAL_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ESPN_S2", "secret-value")
    with pytest.raises(espn_client.MissingCredentials) as err:
        espn_client.load_credentials()
    assert "SWID" in str(err.value) and "LEAGUE_ID" in str(err.value)
    assert "secret-value" not in str(err.value)
