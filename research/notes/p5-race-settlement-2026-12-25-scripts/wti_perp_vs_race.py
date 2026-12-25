"""PART 1 support: where was the WTI perp (underlying Commodities.Index.WTI1M/USD) relative to the race's 81 barrier while the race
(settled on Commodities.Index.PYTHOIL/USD, CL hours) stayed open?  Read-only on data/; uses connector_reads.json for the venue close_time."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *   # noqa
from perp_vs_barriers import session, cls_period, LISTING   # noqa

cr = json.load(open(os.path.join(HERE, "connector_reads.json")))
rec = cr["KXWTIHIT-30DEC272359-73V81-YES"]
import datetime as _dt
CLOSE = _dt.datetime(2026, 12, 21, 15, 21, 18, tzinfo=_dt.timezone.utc).timestamp()      # connector close_time
settle = jl(DATA / "meta" / "settled.json", {})[RACE]
print("settled.json %s -> yes_payout %s, settle_ts %.1f = %s UTC" % (RACE, settle[0], settle[1], utc(settle[1], "%Y-%m-%d %H:%M:%S")))
print("connector close_time %s ; metadata_updated_at %s ; result %s" % (rec["close_time"], rec["metadata_updated_at"], rec["result"]))
sv = jl(DATA / "meta" / "settle_values.json", {})
print("settle_values.json entries for this event or series KXWTIHIT: %s" % [k for k in sv if "KXWTIHIT" in k])
print("rules.json entry for the race: %s" % ("present" if any("KXWTIHIT" in k for k in jl(DATA / "meta" / "rules.json", {})) else "ABSENT (only KXGOLDHIT and KXSILVERHIT primary texts are cached)"))
cs = 0.01
c = jl(DATA / "cache" / "perp_candles.json", {})["candles"]["KXWTIFUTURE"]
pre = [r for r in c if r[0] >= LISTING and r[0] - 3600 < CLOSE]       # candles that started before the venue close
print("\nWTI perp hourly candles from listing (12-14 19:00Z) whose period began before the 12-21 15:21:18Z close: %d" % len(pre))
hi81 = [r for r in pre if r[2] / cs >= 81.0]
cl81 = [r for r in pre if r[4] / cs >= 81.0]
print("  candles with high >= 81.00: %d ; with CLOSE >= 81.00: %d" % (len(hi81), len(cl81)))
print("  first candle with high >= 81.00: period ending %s (high %.2f, class %s)" % (utc(hi81[0][0]), hi81[0][2] / cs, cls_period(hi81[0][0] - 3600, hi81[0][0])))
first_close = cl81[0]
print("  first candle with close >= 81.00: period ending %s (close %.2f)" % (utc(first_close[0]), first_close[4] / cs))
print("  max high before the close: %.2f in the candle ending %s" % (max(r[2] for r in pre) / cs, utc(max(pre, key=lambda r: r[2])[0])))
print("  min low  before the close: %.2f (barrier 73)" % (min(r[3] for r in pre) / cs))
mx_before_hit = [r for r in pre if r[0] <= CLOSE]
print("  candles ending by the close with close >= 81: %d of %d ; with high >= 81.5: %d ; >= 82.0: %d" % (
    sum(1 for r in mx_before_hit if r[4] / cs >= 81.0), len(mx_before_hit), sum(1 for r in mx_before_hit if r[2] / cs >= 81.5), sum(1 for r in mx_before_hit if r[2] / cs >= 82.0)))
print("  Of the candles with close >= 81.00 ending before the venue close: %d began in proxy CL session 'open', rest: %s" % (
    sum(1 for r in mx_before_hit if r[4] / cs >= 81.0 and cls_period(r[0] - 3600, r[0]) == "open"),
    {k: sum(1 for r in mx_before_hit if r[4] / cs >= 81.0 and cls_period(r[0] - 3600, r[0]) == k) for k in ("break", "weekend", "holiday")}))
# the ledger frames (index ref, what the bot reads as S)
fr = [f for f in frames() if f["ts"] < CLOSE and f["ts"] >= LISTING]
rows = [(f["ts"], f["perps"]["P:KXWTIFUTURE"]["ref"] / cs, f["perps"]["P:KXWTIFUTURE"]["open"]) for f in fr if "P:KXWTIFUTURE" in f["perps"]]
open_rows = [r for r in rows if r[2]]
print("\nledger frames before the close: %d (perp open on %d). Index 'ref' (the bot's S) >= 81.00 on %d of the %d open frames (%d of all %d, incl. the closed-perp frames that carry the Friday ref 81.11)" % (
    len(rows), len(open_rows), sum(1 for r in open_rows if r[1] >= 81.0), len(open_rows), sum(1 for r in rows if r[1] >= 81.0), len(rows)))
last = rows[-1]
print("last frame before the close: %s ref %.2f -> ref minus barrier = %+.2f ($/bbl) = %+.2f%%" % (utc(last[0]), last[1], last[1] - 81.0, (last[1] / 81.0 - 1) * 100))
b = [r for r in jl(DATA / "meta" / "perp_bars.json", {})["KXWTIFUTURE"] if LISTING <= r[0] <= CLOSE and r[4] == 1]
print("30-min bars (perp open) up to the close: %d ; bar ref >= 81.00 on %d ; first at %s ; max bar ref %.2f (%s)" % (
    len(b), sum(1 for r in b if r[2] / cs >= 81.0), utc(next(r[0] for r in b if r[2] / cs >= 81.0)), max(r[2] for r in b) / cs, utc(max(b, key=lambda r: r[2])[0])))
print("\nWTI perp candles by the proxy session classes since the relaunch (does it follow CL hours, unlike gold/silver?):")
rel = [r for r in c if r[0] >= 1797723000]
d = {}
for r in rel:
    k = cls_period(r[0] - 3600, r[0]); d[k] = d.get(k, 0) + 1
print("  ", d, "(weekend and break hours have no candle: the WTI perp follows the CL schedule; gold/silver candles exist in all of them)")
