"""Command line entry point.

    sofascore-scraper matches "https://www.sofascore.com/football/tournament/england/premier-league/17" --rounds 1-14 -f csv -o pl.csv
    sofascore-scraper matches 17 --rounds 14 --stats -f csv -o round14.csv
    sofascore-scraper match "https://www.sofascore.com/football/match/arsenal-tottenham-hotspur/IsR#id:16363708"
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import List, Optional

from . import __version__
from .client import TOKEN_ENV, ScrapeError, SofascoreScraper
from .parser import INCIDENT_FIELDS, MATCH_FIELDS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sofascore-scraper", description="Scrape Sofascore matches, match statistics and incidents into JSON or CSV.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    m = sub.add_parser("matches", help="Matches of a tournament season")
    m.add_argument("tournament", help="A sofascore.com/.../tournament/... URL or a unique tournament id (17 = Premier League)")
    m.add_argument("--season", type=int, help="Season id (default: the one in the URL, else the latest)")
    m.add_argument("--rounds", help="Rounds to read, e.g. 14 or 1-14 or 1,3,5 (default: every finished match)")
    m.add_argument("--upcoming", action="store_true", help="Also list fixtures not played yet")
    m.add_argument("--stats", action="store_true", help="Add match statistics columns (1 extra request per finished match)")
    m.add_argument("--max-requests", type=int, default=60, help="Most list pages to read (1 credit each)")

    d = sub.add_parser("match", help="Statistics and incidents for match URLs or ids")
    d.add_argument("matches", nargs="+")
    d.add_argument("--period", choices=("ALL", "1ST", "2ND"), default="ALL")
    d.add_argument("--incidents", action="store_true", help="Output goals, cards and VAR decisions instead of statistics")

    for s in (m, d):
        s.add_argument("-t", "--token", help=f"Scrape.do API token (default: ${TOKEN_ENV})")
        s.add_argument("--delay", type=float, default=1.0, help="Seconds between requests")
        s.add_argument("-f", "--format", choices=("json", "csv"), default="json")
        s.add_argument("-o", "--output", help="Write to this file instead of stdout")
    return parser


def _fields(rows, base):
    fields = list(base)
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    return fields


def _write(rows, fields, fmt, stream) -> None:
    if fmt == "csv":
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    else:
        json.dump(rows, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        scraper = SofascoreScraper(token=args.token, delay=args.delay)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    rows: List[dict] = []
    failures = 0
    try:
        if args.command == "matches":
            rows = scraper.season_matches(
                args.tournament,
                season_id=args.season,
                rounds=args.rounds,
                include_upcoming=args.upcoming,
                max_requests=args.max_requests,
            )
            if args.stats:
                rows = list(scraper.with_stats(rows))
            fields = _fields(rows, MATCH_FIELDS)
        elif args.incidents:
            for item in args.matches:
                try:
                    rows.extend(scraper.match_incidents(item))
                except (ScrapeError, ValueError) as exc:
                    failures += 1
                    print(f"{item}: {exc}", file=sys.stderr)
            fields = INCIDENT_FIELDS
        else:
            for item in args.matches:
                try:
                    row = scraper.match(item)
                    row.update(scraper.match_stats(row["id"], args.period))
                    rows.append(row)
                except (ScrapeError, ValueError) as exc:
                    failures += 1
                    print(f"{item}: {exc}", file=sys.stderr)
            fields = _fields(rows, MATCH_FIELDS + ["venue", "referee"])
    except (ScrapeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            _write(rows, fields, args.format, handle)
    else:
        _write(rows, fields, args.format, sys.stdout)
    print(f"{len(rows)} rows, {scraper.requests} requests", file=sys.stderr)
    return 1 if failures and not rows else 0


if __name__ == "__main__":
    sys.exit(main())
