"""Turn Sofascore's JSON API responses into flat rows.

Sofascore's web app is a client that reads JSON from ``/api/v1/...``. The
same endpoints answer through Scrape.do, so there is no HTML to parse: this
module only flattens the JSON (matches, match statistics, incidents) and keeps
the requests inside what Sofascore's robots.txt allows.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

BASE = "https://www.sofascore.com"
API_BASE = BASE + "/api/v1/"

# robots.txt (User-agent: *) disallows standings pages and dated paths from
# 2017 to 2025; those requests are refused before they are sent.
_BLOCKED = [
    re.compile(r"(^|/)standings/"),
    re.compile(r"/20(1[7-9]|2[0-5])-"),
    re.compile(r"^images/share/"),
]

MATCH_FIELDS = [
    "id",
    "tournament",
    "season",
    "round",
    "start_time",
    "status",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "home_score_ht",
    "away_score_ht",
    "winner",
    "home_team_id",
    "away_team_id",
    "url",
]

INCIDENT_FIELDS = [
    "event_id",
    "minute",
    "added_time",
    "type",
    "detail",
    "team",
    "player",
    "assist",
    "home_score",
    "away_score",
]

# Incident types worth a row; substitutions, period markers and injury time are dropped.
INCIDENT_TYPES = {"goal", "card", "varDecision", "penaltyShootout"}


def api_url(path: str) -> str:
    """Full API URL for ``path`` (``"event/123/statistics"``), refusing paths robots.txt disallows."""
    path = path.lstrip("/")
    if path.startswith("api/v1/"):
        path = path[len("api/v1/") :]
    for rule in _BLOCKED:
        if rule.search(path):
            raise ValueError(f"Sofascore's robots.txt disallows this path: {path}")
    return API_BASE + path


def parse_ids(value) -> Tuple[Optional[int], Optional[int]]:
    """Pull ids out of a Sofascore URL or a bare id.

    * ``.../tournament/england/premier-league/17#id:96668`` -> ``(17, 96668)``
      (unique tournament id, season id)
    * ``.../match/arsenal-tottenham-hotspur/IsR#id:16363708`` -> ``(None, 16363708)``
      (event id)
    * ``17`` or ``"17"`` -> ``(17, None)``
    """
    if isinstance(value, int):
        return value, None
    text = str(value).strip()
    if text.isdigit():
        return int(text), None
    parsed = urlparse(text)
    fragment_id = None
    m = re.search(r"id:(\d+)", parsed.fragment or "")
    if m:
        fragment_id = int(m.group(1))
    if "/match/" in parsed.path:
        return None, fragment_id
    m = re.search(r"/tournament/(?:[^/]+/)*?(\d+)/?$", parsed.path)
    if m:
        return int(m.group(1)), fragment_id
    raise ValueError(f"Not a Sofascore tournament or match URL: {value}")


def event_id(value) -> int:
    """Event id from a match URL (``...#id:16363708``) or a bare id."""
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    _, eid = parse_ids(text)
    if eid is None:
        raise ValueError(f"No event id in: {value} (match URLs end in #id:<number>)")
    return eid


def _iso(ts) -> Optional[str]:
    if not ts:
        return None
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _winner(code) -> Optional[str]:
    return {1: "home", 2: "away", 3: "draw"}.get(code)


def match_url(event: Dict) -> Optional[str]:
    slug, custom, eid = event.get("slug"), event.get("customId"), event.get("id")
    sport = (((event.get("tournament") or {}).get("category") or {}).get("sport") or {}).get("slug") or "football"
    if not (slug and custom and eid):
        return None
    return f"{BASE}/{sport}/match/{slug}/{custom}#id:{eid}"


def parse_event(event: Dict) -> Dict:
    """One match as a flat row (see ``MATCH_FIELDS``)."""
    home, away = event.get("homeTeam") or {}, event.get("awayTeam") or {}
    hs, as_ = event.get("homeScore") or {}, event.get("awayScore") or {}
    tournament = (event.get("tournament") or {}).get("uniqueTournament") or event.get("tournament") or {}
    return {
        "id": event.get("id"),
        "tournament": tournament.get("name"),
        "season": (event.get("season") or {}).get("year"),
        "round": (event.get("roundInfo") or {}).get("round"),
        "start_time": _iso(event.get("startTimestamp")),
        "status": (event.get("status") or {}).get("type"),
        "home_team": home.get("name"),
        "away_team": away.get("name"),
        "home_score": hs.get("current"),
        "away_score": as_.get("current"),
        "home_score_ht": hs.get("period1"),
        "away_score_ht": as_.get("period1"),
        "winner": _winner(event.get("winnerCode")),
        "home_team_id": home.get("id"),
        "away_team_id": away.get("id"),
        "url": match_url(event),
    }


def parse_events(payload: Dict) -> List[Dict]:
    return [parse_event(e) for e in payload.get("events") or []]


def _snake(key: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", key).lower()


def parse_statistics(payload: Dict, period: str = "ALL") -> Dict:
    """Match statistics as ``home_<stat>`` / ``away_<stat>`` numbers.

    ``period`` is ``"ALL"``, ``"1ST"`` or ``"2ND"``. Ratio stats such as
    accurate long balls also get ``home_<stat>_total`` / ``away_<stat>_total``
    (23 of 45 -> ``home_accurate_long_balls=23``, ``home_accurate_long_balls_total=45``).
    A stat listed in several groups is kept once.
    """
    row: Dict = {}
    for block in payload.get("statistics") or []:
        if block.get("period") != period:
            continue
        for group in block.get("groups") or []:
            for item in group.get("statisticsItems") or []:
                key = item.get("key")
                if not key:
                    continue
                name = _snake(key)
                if f"home_{name}" in row:
                    continue
                row[f"home_{name}"] = item.get("homeValue")
                row[f"away_{name}"] = item.get("awayValue")
                if "homeTotal" in item or "awayTotal" in item:
                    row[f"home_{name}_total"] = item.get("homeTotal")
                    row[f"away_{name}_total"] = item.get("awayTotal")
    return row


def parse_incidents(payload: Dict, eid: Optional[int] = None) -> List[Dict]:
    """Goals, cards and VAR decisions in match order (see ``INCIDENT_FIELDS``)."""
    rows = []
    for inc in payload.get("incidents") or []:
        kind = inc.get("incidentType")
        if kind not in INCIDENT_TYPES:
            continue
        is_home = inc.get("isHome")
        rows.append(
            {
                "event_id": eid,
                "minute": inc.get("time"),
                "added_time": inc.get("addedTime"),
                "type": kind,
                "detail": inc.get("incidentClass"),
                "team": None if is_home is None else ("home" if is_home else "away"),
                "player": (inc.get("player") or {}).get("name") or inc.get("playerName"),
                "assist": (inc.get("assist1") or {}).get("name"),
                "home_score": inc.get("homeScore") if kind == "goal" else None,
                "away_score": inc.get("awayScore") if kind == "goal" else None,
            }
        )
    rows.sort(key=lambda r: ((r["minute"] or 0), (r["added_time"] or 0)))
    return rows
