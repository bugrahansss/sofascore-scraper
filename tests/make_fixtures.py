"""Write the fictional JSON fixtures the tests read.

The shapes follow Sofascore's /api/v1 responses; every team, player and
number is invented.
"""

import json
import os

HERE = os.path.join(os.path.dirname(__file__), "fixtures")


def team(tid, name):
    return {"id": tid, "name": name, "slug": name.lower().replace(" ", "-"), "shortName": name}


def event(eid, rnd, home, away, hs, as_, hs1, as1, status="finished", winner=1, ts=1790000000):
    return {
        "id": eid,
        "slug": f"{home[1].lower().replace(' ', '-')}-{away[1].lower().replace(' ', '-')}",
        "customId": "AbC",
        "startTimestamp": ts,
        "status": {"code": 100 if status == "finished" else 0, "type": status},
        "winnerCode": winner if status == "finished" else None,
        "roundInfo": {"round": rnd},
        "season": {"id": 900, "year": "26/27", "name": "Example League 26/27"},
        "tournament": {
            "name": "Example League",
            "category": {"sport": {"slug": "football"}},
            "uniqueTournament": {"id": 9001, "name": "Example League"},
        },
        "homeTeam": team(*home),
        "awayTeam": team(*away),
        "homeScore": {"current": hs, "period1": hs1} if status == "finished" else {},
        "awayScore": {"current": as_, "period1": as1} if status == "finished" else {},
        "venue": {"name": "Example Park"},
        "referee": {"name": "Sam Whistle"},
    }


A, B, C = (1, "Examplefield FC"), (2, "Sample Town"), (3, "Demo United")

events_round = {"events": [event(101, 3, A, B, 2, 1, 1, 0), event(102, 3, C, A, 0, 0, 0, 0, winner=3)]}
events_last = {"events": [event(102, 3, C, A, 0, 0, 0, 0, winner=3), event(103, 2, B, C, 1, 3, 0, 2, winner=2)], "hasNextPage": False}
events_next = {"events": [event(104, 4, B, A, None, None, None, None, status="notstarted")], "hasNextPage": False}


def item(key, name, hv, av, **extra):
    d = {"key": key, "name": name, "home": str(hv), "away": str(av), "homeValue": hv, "awayValue": av}
    d.update(extra)
    return d


statistics = {
    "statistics": [
        {
            "period": "ALL",
            "groups": [
                {"groupName": "Match overview", "statisticsItems": [
                    item("ballPossession", "Ball possession", 55, 45),
                    item("expectedGoals", "Expected goals", 1.84, 0.71),
                    item("totalShotsOnGoal", "Total shots", 15, 7),
                ]},
                {"groupName": "Shots", "statisticsItems": [
                    item("totalShotsOnGoal", "Total shots", 15, 7),
                    item("shotsOnGoal", "Shots on target", 6, 2),
                ]},
                {"groupName": "Passes", "statisticsItems": [
                    item("accurateLongBalls", "Long balls", 20, 14, homeTotal=40, awayTotal=35),
                ]},
            ],
        },
        {"period": "1ST", "groups": [{"groupName": "Match overview", "statisticsItems": [
            item("ballPossession", "Ball possession", 60, 40),
        ]}]},
    ]
}

incidents = {
    "incidents": [
        {"incidentType": "period", "text": "FT", "time": 90, "addedTime": 999, "homeScore": 2, "awayScore": 1},
        {"incidentType": "goal", "incidentClass": "penalty", "time": 90, "addedTime": 3, "isHome": True,
         "homeScore": 2, "awayScore": 1, "player": {"name": "Alex Example"}},
        {"incidentType": "substitution", "time": 70, "isHome": False, "playerIn": {"name": "Robin Sample"}},
        {"incidentType": "card", "incidentClass": "yellow", "time": 55, "isHome": False, "player": {"name": "Casey Demo"}},
        {"incidentType": "goal", "incidentClass": "regular", "time": 48, "isHome": False,
         "homeScore": 1, "awayScore": 1, "player": {"name": "Jordan Test"}},
        {"incidentType": "goal", "incidentClass": "regular", "time": 12, "isHome": True,
         "homeScore": 1, "awayScore": 0, "player": {"name": "Alex Example"}, "assist1": {"name": "Morgan Mock"}},
    ]
}

seasons = {"seasons": [{"id": 900, "name": "Example League 26/27", "year": "26/27"}, {"id": 800, "name": "Example League 25/26", "year": "25/26"}]}
rounds = {"currentRound": {"round": 3}, "rounds": [{"round": 1}, {"round": 2}, {"round": 3}, {"round": 4}]}

FILES = {
    "events_round.json": events_round,
    "events_last.json": events_last,
    "events_next.json": events_next,
    "statistics.json": statistics,
    "incidents.json": incidents,
    "seasons.json": seasons,
    "rounds.json": rounds,
}

if __name__ == "__main__":
    os.makedirs(HERE, exist_ok=True)
    for name, data in FILES.items():
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=1)
    print(f"wrote {len(FILES)} fixtures")
