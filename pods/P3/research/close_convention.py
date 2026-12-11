"""Close-convention audit for every series a P3 bot reads (read-only, data/snaps).

Newest LESSONS rule (P4-04 post-mortem, 2026-12-11): derive a contract's identity from the ticker, never from a
schedule field the venue can move; when a venue convention changes, grep every live bot the same day. Kalshi moved
KXHIGH's `close` from ~1 h after the LST day to 23:59 LST with the Dec 11 ladders, and a bot keyed on `close`
went dark silently.

Every live P3 bot keys its subject on `close`:
  - P3-03 p3_monotone_arb.ladders(): subject "U:<und>@<close>" joins threshold rungs AND bracket tails;
  - P3-05 p3_stale_pickoff.collect(): ths/brs dicts keyed (und, close) join KXBTC/KXETH brackets to KXBTCD/KXETHD rungs;
  - P3-06 p3_tail_maker: window = close - now in [min_hours, max_days], withdraw at close - min_hours.
So a change would not drop events like P4-04 did; it would silently SPLIT one underlying-close into two subjects
(bracket and threshold no longer pair: P3-05 sees no ladder, P3-03 loses the cross-series pairs), or shift
P3-06's withdraw clock.

For every market of those series in every ok snapshot this checks:
  1. close == the ticker's own settle time (event suffix YYMONDDHH for crypto, YYMONDDHhhmm for indices; ET,
     December = UTC-5). Mismatches tabulated by series and by listing day (open).
  2. per (underlying, ticker time): the set of distinct closes across all its series (must be 1).
  3. close vs exp (expiration): reported, since the index ladders carry exp = close + 3 h.
Usage: python3 pods/P3/research/close_convention.py
"""
import calendar, collections, glob, gzip, json, re, time

SERIES = {"KXBTC": "BTC", "KXBTCD": "BTC", "KXETH": "ETH", "KXETHD": "ETH", "KXINX": "SPX", "KXINXU": "SPX",
          "KXNASDAQ100": "NDX", "KXNASDAQ100U": "NDX"}
MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
RX = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)(?:H(\d\d)(\d\d)|(\d\d))$")


def et_offset_h(y, mo, d):
    """US Eastern offset: EDT (-4) from 2nd Sun Mar to 1st Sun Nov, else EST (-5). Day resolution is enough here."""
    def nth_sunday(month, n):
        first = calendar.weekday(y, month, 1)            # Mon=0
        return 1 + (6 - first) % 7 + 7 * (n - 1)
    start, end = (3, nth_sunday(3, 2)), (11, nth_sunday(11, 1))
    return -4 if start <= (mo, d) < end else -5


def ticker_ts(event):
    m = RX.search(event)
    if not m:
        return None
    yy, mon, dd, hh, mm, hh2 = m.groups()
    y, mo, d = 2000 + int(yy), MON[mon], int(dd)
    h, mi = (int(hh), int(mm)) if hh is not None else (int(hh2), 0)
    return calendar.timegm((y, mo, d, h, mi, 0)) - 3600 * et_offset_h(y, mo, d)


def day(ts):
    return time.strftime("%m-%d", time.gmtime(ts))


frames = 0
seen = {}                                   # market id -> (series, event, close, exp, open)
mismatch = collections.Counter()            # (series, listing day, close - ticker in min) -> n markets
ok_by = collections.Counter()               # (series, listing day) -> n markets
unparsed = collections.Counter()
closes_per_key = collections.defaultdict(set)   # (und, ticker ts) -> {close}
series_per_key = collections.defaultdict(set)
exp_gap = collections.Counter()
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f))
    if not s.get("ok"):
        continue
    frames += 1
    for d in s["markets"]:
        ser = d.get("series")
        if ser not in SERIES or d.get("close") is None:
            continue
        ev = (d.get("event") or "").split(":")[-1]
        tt = ticker_ts(ev)
        if tt is None:
            unparsed[(ser, ev)] += 1
            continue
        mid = d.get("id")
        prev = seen.get(mid)
        rec = (ser, ev, float(d["close"]), d.get("exp"), d.get("open"))
        if prev is not None and prev[2] != rec[2]:
            mismatch[(ser, "CLOSE MOVED IN LIFE", mid, prev[2], rec[2])] += 1
        seen[mid] = rec
        closes_per_key[(SERIES[ser], tt)].add(float(d["close"]))
        series_per_key[(SERIES[ser], tt)].add(ser)

for mid, (ser, ev, c, exp, op) in seen.items():
    tt = ticker_ts(ev)
    lday = day(op) if op else "?"
    gap = round((c - tt) / 60.0, 1)
    if gap == 0:
        ok_by[(ser, lday)] += 1
    else:
        mismatch[(ser, lday, gap)] += 1
    if exp is not None:
        exp_gap[(ser, round((exp - c) / 60.0))] += 1

print(f"ok snapshots: {frames}; distinct markets: {len(seen)}; unparsed events: {len(unparsed)}")
for k, v in sorted(unparsed.items())[:10]:
    print("  unparsed", k, v)
print("\n1. close == ticker settle time, by series and listing day (n markets)")
for k in sorted(ok_by):
    print(f"  OK   {k[0]:<13} listed {k[1]}: {ok_by[k]}")
print("  mismatches:", "none" if not mismatch else "")
for k, v in sorted(mismatch.items(), key=str):
    print("  BAD ", k, v)
split = {k: v for k, v in closes_per_key.items() if len(v) > 1}
print(f"\n2. (underlying, ticker time) keys: {len(closes_per_key)}; with >1 distinct close: {len(split)}")
for k, v in sorted(split.items()):
    print("  SPLIT", k[0], time.strftime('%m-%d %H:%MZ', time.gmtime(k[1])), sorted(v), sorted(series_per_key[k]))
multi = collections.Counter(tuple(sorted(v)) for v in series_per_key.values())
print("   series mixes per key:", dict(multi))
print("\n3. exp - close (min), by series:", dict(sorted(exp_gap.items())))
