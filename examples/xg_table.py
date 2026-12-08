"""Goals vs expected goals per team for the first rounds of a season.

    SCRAPEDO_TOKEN=... python examples/xg_table.py 17 1-14
"""

import sys
from collections import defaultdict

from sofascore_scraper import SofascoreScraper

tournament = sys.argv[1] if len(sys.argv) > 1 else "17"
rounds = sys.argv[2] if len(sys.argv) > 2 else "1-5"

s = SofascoreScraper()
rows = list(s.with_stats(s.season_matches(tournament, rounds=rounds)))

table = defaultdict(lambda: {"played": 0, "goals": 0, "xg": 0.0, "xga": 0.0})
for m in rows:
    if m["status"] != "finished" or m.get("home_expected_goals") is None:
        continue
    for side, other in (("home", "away"), ("away", "home")):
        t = table[m[f"{side}_team"]]
        t["played"] += 1
        t["goals"] += m[f"{side}_score"] or 0
        t["xg"] += m[f"{side}_expected_goals"]
        t["xga"] += m[f"{other}_expected_goals"]

print(f"{'Team':<26}{'P':>3}{'G':>5}{'xG':>7}{'G-xG':>7}{'xGA':>7}")
for team, t in sorted(table.items(), key=lambda kv: kv[1]["goals"] - kv[1]["xg"], reverse=True):
    print(f"{team:<26}{t['played']:>3}{t['goals']:>5}{t['xg']:>7.1f}{t['goals'] - t['xg']:>+7.1f}{t['xga']:>7.1f}")
print(f"\n{s.requests} requests", file=sys.stderr)
