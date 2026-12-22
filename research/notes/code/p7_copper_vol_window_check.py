#!/usr/bin/env python3
"""Descriptive check of the trailing-window vol input for the P7 copper ladders (read-only on data/cache/perp_candles.json).
For every UTC trading day D with 7+ days of history before it in the 30-day candle cache: forecast = RMS vol of consecutive one-hour
steps wholly outside the weekend closure over the trailing W days ending at D 00:00Z (W = 3, 7, 14), outcome = the same RMS over D's own steps.
Candle ts is the END of the hour. Nothing here selects the m2 window (7 days was fixed before any result); it only shows how far
a trailing window is from what the next day did. n is ~15 days, so it proves nothing about forward vol.   python3 research/notes/code/p7_copper_vol_window_check.py"""
import json, math, statistics as st, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
YEAR_S = 365.0 * 86400
c = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]["KXCOPPERPERP"]
h = [(r[0], r[4]) for r in c if r[4]]

def closed_hours(t0, t1):
    wk = 7 * 86400.0
    mon0 = (math.floor((t0 / 86400.0 + 3) / 7.0) * 7 - 3) * 86400.0
    tot = 0.0
    while mon0 < t1:
        a, b = mon0 + 4 * 86400 + 22 * 3600, mon0 + 6 * 86400 + 23 * 3600
        tot += max(0.0, min(b, t1) - max(a, t0)); mon0 += wk
    return tot / 3600.0

steps = [(b, math.log(y / x)) for (a, x), (b, y) in zip(h, h[1:]) if abs(b - a - 3600) < 60 and closed_hours(a, b) < 1e-9]
def rms(lo, hi):
    r = [v for t, v in steps if lo < t <= hi]
    return (math.sqrt(sum(v * v for v in r) / (len(r) * 3600.0) * YEAR_S), len(r)) if len(r) >= 8 else (None, len(r))
day0 = math.floor(h[0][0] / 86400) * 86400
days = [day0 + i * 86400 for i in range(int((h[-1][0] - day0) // 86400) + 1)]
rows = []
for d in days:
    if d - h[0][0] < 7 * 86400:
        continue
    out, n = rms(d, d + 86400)
    if out is None:
        continue
    f = {w: rms(d - w * 86400, d)[0] for w in (3, 7, 14)}
    rows.append((d, out, n, f))
print("trading days scored: %d (days with >= 8 one-hour steps)" % len(rows))
print("%-8s %6s %3s | trailing 3d  7d  14d" % ("day", "next", "n"))
import datetime as dt
for d, o, n, f in rows:
    print("%-8s %6.3f %3d | %s" % (dt.datetime.fromtimestamp(d, dt.UTC).strftime("%m-%d"), o, n, "  ".join("%s" % ("  n/a" if f[w] is None else "%.3f" % f[w]) for w in (3, 7, 14))))
def stats(w):
    xs = [(f[w], o) for d, o, n, f in rows if f[w]]
    # compare variance (annualised^2): bias in variance and log-vol error
    le = [math.log(a / b) for a, b in xs]
    return len(xs), st.mean(le), math.sqrt(st.mean(e * e for e in le))
for w in (3, 7, 14):
    n, b, r = stats(w)
    print("trailing %2dd: n %d, mean log(forecast/next-day) %+.3f, rms log error %.3f" % (w, n, b, r))
allr = [v for t, v in steps]
print("all 30-day steps (%d): RMS %.3f ; median |step| based robust %.3f" % (len(allr), math.sqrt(sum(v * v for v in allr) / (len(allr) * 3600.0) * YEAR_S), 1.4826 * st.median(abs(v) for v in allr) / math.sqrt(3600.0) * math.sqrt(YEAR_S)))
big = sorted(steps, key=lambda x: -x[1] ** 2)[:6]
tot = sum(v * v for t, v in steps)
print("largest 6 one-hour steps (end ts, return %%, share of 30d variance):", [(dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M"), round(v * 100, 2), round(v * v / tot, 3)) for t, v in big])
