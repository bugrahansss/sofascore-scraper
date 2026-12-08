# sofascore-scraper

[![PyPI](https://img.shields.io/pypi/v/sofascore-scraper)](https://pypi.org/project/sofascore-scraper/)
[![Python](https://img.shields.io/pypi/pyversions/sofascore-scraper)](https://pypi.org/project/sofascore-scraper/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A Python scraper for [Sofascore](https://www.sofascore.com) match data. Three jobs:

- **Season matches:** every match of a tournament season (Premier League, La Liga, Champions League, ...) with round, kick-off time, status, full-time and half-time score and winner.
- **Match statistics:** xG, possession, shots, shots on target, big chances, passes, duels, tackles, saves, distance covered and the rest of the statistics tab, as `home_*` / `away_*` numbers, for the whole match or either half.
- **Incidents:** goals (with assist and running score), cards and VAR decisions with the minute.

Output as Python dicts, JSON or CSV.

```bash
pip install sofascore-scraper
```

## Why a plain request fails

| Request | Status | Body |
| --- | --- | --- |
| `requests` to sofascore.com | 403 | `{"error": {"code": 403, "reason": "Forbidden"}}` |
| A match page, through a proxy | 200 | a Turnstile "Verifying you are human" page, no data |
| The JSON API (`/api/v1/...`) through Scrape.do | 200 | the data, about 2.5 seconds |

The Sofascore web app is a client that reads JSON from `/api/v1/...`. The scraper asks those endpoints directly through the [Scrape.do](https://scrape.do/?utm_source=github&utm_medium=readme&utm_campaign=sofascore-scraper) API: 1 credit per request, no browser and no HTML parsing. You need a Scrape.do API token; the free plan includes 1,000 credits a month.

## Endpoints used

| Data | Endpoint | Requests |
| --- | --- | --- |
| Seasons of a tournament | `unique-tournament/{id}/seasons` | 1 |
| Matches of one round | `unique-tournament/{id}/season/{season}/events/round/{n}` | 1 per round (10 matches in the Premier League) |
| Finished / upcoming matches | `.../events/last/{page}`, `.../events/next/{page}` | 1 per 30 matches |
| Match statistics | `event/{id}/statistics` | 1 per match |
| Goals, cards, VAR | `event/{id}/incidents` | 1 per match |

A whole Premier League season so far (14 rounds, 140 matches) with statistics is 155 requests.

## Quick start

```python
from sofascore_scraper import SofascoreScraper

s = SofascoreScraper(token="YOUR_SCRAPEDO_TOKEN")  # or set SCRAPEDO_TOKEN

# Tournament URL from the address bar, or the id (17 = Premier League).
matches = s.season_matches("https://www.sofascore.com/football/tournament/england/premier-league/17", rounds="1-14")
for m in matches[:3]:
    print(m["round"], m["home_team"], m["home_score"], "-", m["away_score"], m["away_team"])

stats = s.match_stats(matches[0]["id"])
print(stats["home_expected_goals"], stats["away_expected_goals"], stats["home_ball_possession"])

for goal in s.match_incidents(matches[0]["id"]):
    print(goal["minute"], goal["type"], goal["player"])
```

The season comes from the URL fragment (`#id:96668`) when there is one, otherwise the latest season is used; `season_id=` picks another one.

### Command line

```bash
export SCRAPEDO_TOKEN=your_token

sofascore-scraper matches "https://www.sofascore.com/football/tournament/england/premier-league/17" --rounds 1-14 -f csv -o pl.csv
sofascore-scraper matches 17 --rounds 14 --stats -f csv -o round14.csv
sofascore-scraper matches 7 --upcoming -f csv -o ucl.csv          # every match, finished and to come
sofascore-scraper match "https://www.sofascore.com/football/match/arsenal-tottenham-hotspur/IsR#id:16363708"
sofascore-scraper match 16363708 --incidents
```

Without `--rounds`, `matches` pages through the finished matches (cups have no rounds). `--stats` adds 50+ statistics (about 120 home/away columns) to each finished match.

### Output

Match row (from the fictional fixtures in [`tests/fixtures`](tests/fixtures)):

```json
{
  "id": 101,
  "tournament": "Example League",
  "season": "26/27",
  "round": 3,
  "start_time": "2026-09-21T14:13:20Z",
  "status": "finished",
  "home_team": "Examplefield FC",
  "away_team": "Sample Town",
  "home_score": 2,
  "away_score": 1,
  "home_score_ht": 1,
  "away_score_ht": 0,
  "winner": "home",
  "home_team_id": 1,
  "away_team_id": 2,
  "url": "https://www.sofascore.com/football/match/examplefield-fc-sample-town/AbC#id:101"
}
```

Statistics (a few of the columns):

```json
{
  "home_ball_possession": 55,
  "away_ball_possession": 45,
  "home_expected_goals": 1.84,
  "away_expected_goals": 0.71,
  "home_total_shots_on_goal": 15,
  "home_shots_on_goal": 6,
  "home_accurate_long_balls": 20,
  "home_accurate_long_balls_total": 40
}
```

`total_shots_on_goal` is Sofascore's key for all shots; `shots_on_goal` is shots on target. Ratio stats (long balls, crosses, duels) come with a `_total`. Incidents:

```json
{"event_id": 101, "minute": 12, "added_time": null, "type": "goal", "detail": "regular", "team": "home",
 "player": "Alex Example", "assist": "Morgan Mock", "home_score": 1, "away_score": 0}
```

## Using it responsibly

Sofascore's robots.txt disallows standings pages and dated pages from 2017 to 2025; the scraper refuses those paths before sending anything, and waits one second between requests by default. Use the data for analysis, read Sofascore's terms of use before any commercial use or redistribution, and keep volumes modest. This is not legal advice.

## Run it at scale with Scrape.do

Every endpoint is one Scrape.do call at 1 credit: no proxy pool, no Turnstile page. 1,000 free credits cover a full league season with statistics several times over. [Get 1000 free credits and start scraping with Scrape.do](https://dashboard.scrape.do/sign-up?utm_source=github&utm_medium=readme&utm_campaign=sofascore-scraper).

Also: [Apify actor](https://apify.com/scrapedo/sofascore-scraper) (no code) · [Hugging Face Space](https://huggingface.co/spaces/bugrahans/sofascore-scraper) (demo).

## License

MIT
