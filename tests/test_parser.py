import json
import os

import pytest

from sofascore_scraper import SofascoreScraper, api_url, event_id, parse_events, parse_ids, parse_incidents, parse_statistics
from sofascore_scraper.client import ScrapeError, _rounds

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def load(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as handle:
        return json.load(handle)


def test_parse_ids():
    assert parse_ids("https://www.sofascore.com/football/tournament/england/premier-league/17#id:96668") == (17, 96668)
    assert parse_ids("https://www.sofascore.com/football/tournament/england/premier-league/17") == (17, None)
    assert parse_ids(17) == (17, None)
    assert event_id("https://www.sofascore.com/football/match/a-b/IsR#id:16363708") == 16363708
    assert event_id("123") == 123
    with pytest.raises(ValueError):
        event_id("https://www.sofascore.com/football/match/a-b/IsR")


def test_robots_guard():
    assert api_url("event/1/statistics") == "https://www.sofascore.com/api/v1/event/1/statistics"
    with pytest.raises(ValueError):
        api_url("unique-tournament/17/season/1/standings/total")
    with pytest.raises(ValueError):
        api_url("sport/football/scheduled-events/2024-05-01")
    assert api_url("sport/football/scheduled-events/2026-12-08").endswith("2026-12-08")


def test_parse_events():
    rows = parse_events(load("events_round.json"))
    assert len(rows) == 2
    first = rows[0]
    assert first["home_team"] == "Examplefield FC" and first["away_team"] == "Sample Town"
    assert (first["home_score"], first["away_score"], first["home_score_ht"]) == (2, 1, 1)
    assert first["winner"] == "home" and first["round"] == 3
    assert first["tournament"] == "Example League" and first["season"] == "26/27"
    assert first["start_time"] == "2026-09-21T14:13:20Z"
    assert first["url"] == "https://www.sofascore.com/football/match/examplefield-fc-sample-town/AbC#id:101"
    assert rows[1]["winner"] == "draw"


def test_parse_statistics():
    stats = parse_statistics(load("statistics.json"))
    assert stats["home_ball_possession"] == 55
    assert stats["away_expected_goals"] == 0.71
    assert stats["home_shots_on_goal"] == 6
    assert stats["home_accurate_long_balls"] == 20 and stats["home_accurate_long_balls_total"] == 40
    assert list(stats).count("home_total_shots_on_goal") == 1
    assert parse_statistics(load("statistics.json"), "1ST") == {"home_ball_possession": 60, "away_ball_possession": 40}


def test_parse_incidents():
    rows = parse_incidents(load("incidents.json"), 101)
    assert [r["type"] for r in rows] == ["goal", "goal", "card", "goal"]
    assert rows[0]["assist"] == "Morgan Mock" and rows[0]["team"] == "home"
    assert rows[-1]["detail"] == "penalty" and rows[-1]["added_time"] == 3
    assert rows[2]["home_score"] is None
    assert all(r["event_id"] == 101 for r in rows)


def test_rounds_spec():
    assert _rounds("1-3,7") == [1, 2, 3, 7]
    assert _rounds(5) == [5]
    assert _rounds(None) is None


class FakeScraper(SofascoreScraper):
    def __init__(self, pages):
        super().__init__(token="test", delay=0)
        self.pages = pages
        self.calls = []

    def get(self, path):
        self.calls.append(path)
        for key, name in self.pages.items():
            if path.endswith(key):
                return load(name)
        raise ScrapeError("not found", 404)


def test_season_matches_by_round():
    s = FakeScraper({"seasons": "seasons.json", "events/round/3": "events_round.json"})
    rows = s.season_matches(9001, rounds="3")
    assert [r["id"] for r in rows] == [101, 102]
    assert s.calls == ["unique-tournament/9001/seasons", "unique-tournament/9001/season/900/events/round/3"]


def test_season_matches_paged_dedup_and_upcoming():
    s = FakeScraper({"events/last/0": "events_last.json", "events/next/0": "events_next.json"})
    url = "https://www.sofascore.com/football/tournament/x/example-league/9001#id:900"
    assert [r["id"] for r in s.season_matches(url)] == [102, 103]
    rows = s.season_matches(url, include_upcoming=True)
    assert [r["id"] for r in rows] == [102, 103, 104]
    assert rows[-1]["status"] == "notstarted" and rows[-1]["home_score"] is None


def test_match_stats_missing_returns_empty():
    s = FakeScraper({})
    assert s.match_stats(55) == {}
    assert s.match_incidents(55) == []


def test_with_stats_skips_unplayed():
    s = FakeScraper({"statistics": "statistics.json"})
    rows = list(s.with_stats([{"id": 1, "status": "finished"}, {"id": 2, "status": "notstarted"}]))
    assert rows[0]["home_expected_goals"] == 1.84
    assert "home_expected_goals" not in rows[1]
    assert s.calls == ["event/1/statistics"]


def test_token_required(monkeypatch):
    monkeypatch.delenv("SCRAPEDO_TOKEN", raising=False)
    with pytest.raises(ValueError):
        SofascoreScraper()
