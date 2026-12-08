"""Fetch Sofascore's JSON API through Scrape.do.

A plain request to sofascore.com gets HTTP 403, and the HTML pages sit behind
a Turnstile check. The web app reads its data from JSON endpoints under
``/api/v1/``; through Scrape.do those answer with HTTP 200 for 1 credit in 2 to
3 seconds, so no browser and no HTML parsing are needed.
"""

from __future__ import annotations

import os
import time
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Union

import requests

from .parser import api_url, event_id, parse_events, parse_ids, parse_incidents, parse_statistics

API_URL = "https://api.scrape.do/"
TOKEN_ENV = "SCRAPEDO_TOKEN"


class ScrapeError(RuntimeError):
    """Raised when an endpoint cannot be fetched."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


def _rounds(value: Union[None, str, int, Iterable[int]]) -> Optional[List[int]]:
    """``"1-5,8"`` -> ``[1, 2, 3, 4, 5, 8]``."""
    if value is None or value == "":
        return None
    if isinstance(value, int):
        return [value]
    if isinstance(value, str):
        out: List[int] = []
        for part in value.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                out.extend(range(int(a), int(b) + 1))
            else:
                out.append(int(part))
        return out
    return [int(v) for v in value]


class SofascoreScraper:
    """Matches, match statistics and incidents from Sofascore.

    >>> s = SofascoreScraper(token="YOUR_SCRAPEDO_TOKEN")
    >>> matches = s.season_matches("https://www.sofascore.com/football/tournament/england/premier-league/17", rounds="14")
    >>> stats = s.match_stats(matches[0]["id"])
    """

    def __init__(
        self,
        token: Optional[str] = None,
        delay: float = 1.0,
        timeout: float = 120.0,
        retries: int = 2,
        session: Optional[requests.Session] = None,
    ):
        self.token = token or os.environ.get(TOKEN_ENV, "")
        if not self.token:
            raise ValueError(f"A Scrape.do API token is required. Pass token=... or set {TOKEN_ENV}.")
        self.delay = max(0.0, delay)
        self.timeout = timeout
        self.retries = max(0, retries)
        self.session = session or requests.Session()
        self.requests = 0
        self._last = 0.0

    # -- transport ---------------------------------------------------------

    def get(self, path: str) -> Dict:
        """JSON of ``/api/v1/<path>``. A 404 means Sofascore has no such data."""
        params = {"token": self.token, "url": api_url(path)}
        last_error: Optional[ScrapeError] = None
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if self._last and wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            self.requests += 1
            try:
                response = self.session.get(API_URL, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = ScrapeError(f"Request failed: {exc}")
            else:
                if response.status_code == 200:
                    try:
                        return response.json()
                    except ValueError:
                        last_error = ScrapeError("Response was not JSON", 200)
                else:
                    last_error = ScrapeError(f"Request failed with status {response.status_code}", response.status_code)
                    if 400 <= response.status_code < 500 and response.status_code != 429:
                        break
            if attempt < self.retries:
                time.sleep(2 * (attempt + 1))
        assert last_error is not None
        raise last_error

    # -- tournaments -------------------------------------------------------

    def seasons(self, tournament) -> List[Dict]:
        """Seasons of a tournament, newest first: ``[{"id", "name", "year"}, ...]``."""
        tid, _ = parse_ids(tournament)
        data = self.get(f"unique-tournament/{tid}/seasons")
        return [{"id": s.get("id"), "name": s.get("name"), "year": s.get("year")} for s in data.get("seasons") or []]

    def _resolve(self, tournament, season_id: Optional[int]):
        tid, sid = parse_ids(tournament)
        if tid is None:
            raise ValueError("Give a tournament URL or id, not a match URL.")
        sid = season_id or sid
        if not sid:
            seasons = self.seasons(tid)
            if not seasons:
                raise ScrapeError(f"No seasons for tournament {tid}")
            sid = seasons[0]["id"]
        return tid, sid

    def season_info(self, tournament, season_id: Optional[int] = None) -> Dict:
        """Season totals: goals, home wins, away wins, draws, cards."""
        tid, sid = self._resolve(tournament, season_id)
        info = self.get(f"unique-tournament/{tid}/season/{sid}/info").get("info") or {}
        keys = ("goals", "homeTeamWins", "awayTeamWins", "draws", "yellowCards", "redCards")
        out = {"tournament_id": tid, "season_id": sid, "season": (info.get("season") or {}).get("name")}
        out.update({k: info.get(k) for k in keys})
        return out

    def rounds(self, tournament, season_id: Optional[int] = None) -> Dict:
        """``{"current": 14, "rounds": [1, ..., 38]}``. Cups may have none."""
        tid, sid = self._resolve(tournament, season_id)
        try:
            data = self.get(f"unique-tournament/{tid}/season/{sid}/rounds")
        except ScrapeError as exc:
            if exc.status_code == 404:
                return {"current": None, "rounds": []}
            raise
        return {
            "current": (data.get("currentRound") or {}).get("round"),
            "rounds": [r.get("round") for r in data.get("rounds") or [] if r.get("round") is not None],
        }

    def iter_season_matches(
        self,
        tournament,
        season_id: Optional[int] = None,
        rounds: Union[None, str, int, Sequence[int]] = None,
        include_upcoming: bool = False,
        max_requests: int = 60,
    ) -> Iterator[Dict]:
        """Matches of a season, each once.

        With ``rounds`` (``"1-5"``, ``14`` or a list) one request per round.
        Without it the finished matches are paged newest first (30 per page)
        and, with ``include_upcoming``, the fixtures still to play are added.
        """
        tid, sid = self._resolve(tournament, season_id)
        wanted = _rounds(rounds)
        seen = set()
        budget = max(1, max_requests)

        def take(payload):
            for row in parse_events(payload):
                if row["id"] in seen:
                    continue
                if not include_upcoming and wanted is None and row["status"] == "notstarted":
                    continue
                seen.add(row["id"])
                yield row

        if wanted:
            for r in wanted[:budget]:
                yield from take(self.get(f"unique-tournament/{tid}/season/{sid}/events/round/{r}"))
            return
        directions = ["last"] + (["next"] if include_upcoming else [])
        for direction in directions:
            page = 0
            while budget > 0:
                try:
                    payload = self.get(f"unique-tournament/{tid}/season/{sid}/events/{direction}/{page}")
                except ScrapeError as exc:
                    if exc.status_code == 404:
                        break
                    raise
                budget -= 1
                yield from take(payload)
                if not payload.get("hasNextPage"):
                    break
                page += 1

    def season_matches(self, tournament, **kwargs) -> List[Dict]:
        return list(self.iter_season_matches(tournament, **kwargs))

    # -- matches -----------------------------------------------------------

    def match(self, match) -> Dict:
        """One match row (the same columns as ``season_matches``) plus referee and venue."""
        from .parser import parse_event

        eid = event_id(match)
        ev = self.get(f"event/{eid}").get("event") or {}
        row = parse_event(ev)
        row["venue"] = (ev.get("venue") or {}).get("name")
        row["referee"] = (ev.get("referee") or {}).get("name")
        return row

    def match_stats(self, match, period: str = "ALL") -> Dict:
        """``home_<stat>`` / ``away_<stat>`` numbers for one match; ``{}`` if Sofascore has none."""
        eid = event_id(match)
        try:
            payload = self.get(f"event/{eid}/statistics")
        except ScrapeError as exc:
            if exc.status_code == 404:
                return {}
            raise
        return parse_statistics(payload, period)

    def match_incidents(self, match) -> List[Dict]:
        """Goals, cards and VAR decisions of one match."""
        eid = event_id(match)
        try:
            payload = self.get(f"event/{eid}/incidents")
        except ScrapeError as exc:
            if exc.status_code == 404:
                return []
            raise
        return parse_incidents(payload, eid)

    def with_stats(self, rows: Iterable[Dict], period: str = "ALL") -> Iterator[Dict]:
        """Add match statistics to finished match rows (one request each)."""
        for row in rows:
            if row.get("status") == "finished":
                row = {**row, **self.match_stats(row["id"], period)}
            yield row
