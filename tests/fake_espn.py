"""A tiny fake ESPN league in ESPN's raw JSON shape. All names are made up."""

import copy

SWID = "{ABC-123}"

# ESPN default points, as ESPN encodes them (stat ids).
DEFAULT_ITEMS = [
    (0, 1), (17, 1), (13, 2), (14, -1), (15, 1), (16, -1),
    (6, 1), (3, 2), (2, 4), (1, 4), (11, -2),
]


def _player(pid, name, slots=(0, 5, 11, 12)):
    return {"id": pid, "fullName": name, "proTeamId": 2,
            "eligibleSlots": list(slots), "injuryStatus": "ACTIVE",
            "ownership": {"percentOwned": 12.5}}


def raw_league(items=DEFAULT_ITEMS, season=2027, matchup_limit=4, my_adds=1):
    league = {
        "seasonId": season,
        "scoringPeriodId": 60,
        "status": {"currentMatchupPeriod": 9},
        "settings": {
            "scoringSettings": {
                "scoringType": "H2H_POINTS",
                "scoringItems": [{"statId": s, "points": p} for s, p in items],
            },
            "rosterSettings": {
                "lineupSlotCounts": {"0": 1, "1": 1, "11": 3, "12": 3, "13": 1, "2": 0},
                "lineupLocktimeType": "INDIVIDUAL_GAME",
            },
            "acquisitionSettings": {"matchupAcquisitionLimit": matchup_limit},
        },
        "teams": [
            {"id": 1, "owners": ["{abc-123}"],
             "transactionCounter": {"matchupAcquisitionTotals": {"9": my_adds, "8": 4}},
             "roster": {"entries": [
                 {"lineupSlotId": 0, "playerPoolEntry": {"player": _player(101, "Player A")}},
                 {"lineupSlotId": 12, "playerPoolEntry": {"player": _player(102, "Player B")}},
             ]}},
            {"id": 2, "owners": ["{OTHER}"],
             "transactionCounter": {"matchupAcquisitionTotals": {}},
             "roster": {"entries": [
                 {"lineupSlotId": 11, "playerPoolEntry": {"player": _player(201, "Player C")}},
             ]}},
        ],
        "schedule": [
            {"matchupPeriodId": 9, "home": {"teamId": 1, "totalPointsLive": 410.0},
             "away": {"teamId": 2, "totalPointsLive": 388.5}},
            {"matchupPeriodId": 8, "home": {"teamId": 2, "totalPoints": 900},
             "away": {"teamId": 1, "totalPoints": 850}},
        ],
    }
    return copy.deepcopy(league)


def raw_free_agents():
    return {"players": [
        {"status": "FREEAGENT", "player": _player(301, "Player D")},
        {"status": "WAIVERS", "player": _player(302, "Player E", slots=(4, 11, 12))},
    ]}
