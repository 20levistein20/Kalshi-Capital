"""P2-03 reach audit: which upcoming earnings-mention calls can P2-03 ever quote, and for how many hours?

Read-only. Inputs: one engine snapshot (data/snaps/...json.gz) for end times, and the engine's prefix budget
(prefix_series on the cached series/event lists) for whether the series is fetched at all.
P2-03 eligibility (strategies/p2_maker/p2_mention_noskew.py eligible(), roster override max_settle_days=20):
  call - lead_days <= now < call + cutoff_utc_h  AND  end - now <= max_settle_days.
Usage: python3 pods/P2/research/mention_reach.py data/snaps/2026-12-10/1923.json.gz
"""
import collections, datetime as dt, gzip, json, os, re, sys
sys.path.insert(0, os.getcwd())
from engine.adapters.kalshi import prefix_series

LEAD, CUT_H, MAXSET = 6, 4, 20  # PARAMS lead_days, cutoff_utc_h; roster override max_settle_days
CODE = re.compile(r"-(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
MON = ("JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC")
U = dt.timezone.utc

def call_day(e):
    g = CODE.search(e)
    return dt.datetime(2000+int(g.group(1)), MON.index(g.group(2))+1, int(g.group(3)), tzinfo=U) if g else None

snap = json.load(gzip.open(sys.argv[1]))
u = json.load(open("config/fund.json"))["universe"]
sm = json.load(open("data/cache/kalshi_series.json"))["v"]; mx = json.load(open("data/cache/event_flags.json"))["v"]
order = [s for p in u["pod_priority"] for s in u["series_by_pod"].get(p, [])]
fetched = set(prefix_series(u, sm, mx, taken=set(order)))
ends = collections.defaultdict(list); band = collections.Counter()
for m in snap["markets"]:
    e = m["event"][2:]
    if not e.startswith(("KXEARNINGSMENTION", "KXMENTIONEARN")):
        continue
    ends[e].append(m.get("exp") or m.get("close"))
    if m.get("yb") is not None and m.get("ya") is not None and .15 <= (m["yb"]+m["ya"])/2 <= .85 and m["ya"]-m["yb"] >= .0299:
        band[e] += 1
lo, hi = dt.datetime(2026, 12, 10, tzinfo=U), dt.datetime(2027, 1, 31, tzinfo=U)
rows = []
for e in sorted(x for x in mx if x.startswith(("KXEARNINGSMENTION", "KXMENTIONEARN"))):
    c = call_day(e)
    if c is None or not (lo <= c <= hi):
        continue
    ser = e.split("-")[0]
    if ser not in fetched:
        rows.append((c.date(), e, "NOT FETCHED (prefix budget/naming)", 0.0, None)); continue
    if not ends[e]:
        rows.append((c.date(), e, "fetched, no market in snapshot", 0.0, None)); continue
    end = min(ends[e]) / 1.0
    start = max(c.timestamp() - LEAD*86400, end - MAXSET*86400)
    stop = c.timestamp() + CUT_H*3600
    hrs = max(0.0, (stop - start) / 3600)
    lag = (end - c.timestamp()) / 86400
    why = "ok" if hrs >= (LEAD*24 + CUT_H) - 1e-6 else ("NEVER: end = call+%.1fd > %dd cap" % (lag, MAXSET) if hrs == 0 else "short: end = call+%.1fd" % lag)
    rows.append((c.date(), e, why, hrs, band[e]))
rows.sort()
tot = collections.Counter()
for d, e, why, hrs, b in rows:
    k = why.split(":")[0].split(" (")[0]; tot[k] += 1
    print(f"{d} {e:40s} {hrs:6.1f}h band={b} {why}")
print(dict(tot), "of", len(rows), "calls", lo.date(), "->", hi.date())
