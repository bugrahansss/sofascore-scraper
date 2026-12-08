"""Scrape Sofascore matches, match statistics (xG, possession, shots) and incidents with Python."""

from .client import ScrapeError, SofascoreScraper
from .parser import (
    INCIDENT_FIELDS,
    MATCH_FIELDS,
    api_url,
    event_id,
    parse_event,
    parse_events,
    parse_ids,
    parse_incidents,
    parse_statistics,
)

__version__ = "0.1.0"

__all__ = [
    "SofascoreScraper",
    "ScrapeError",
    "INCIDENT_FIELDS",
    "MATCH_FIELDS",
    "api_url",
    "event_id",
    "parse_event",
    "parse_events",
    "parse_ids",
    "parse_incidents",
    "parse_statistics",
]
