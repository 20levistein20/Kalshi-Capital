"""BASISMR-302 kill condition: (1) half-life of the bot's own series (basis on OPEN 30-min bars), (2) the sd of a 15 h HH price move (what rides on every
round trip of an unhedged perp bot) from Kalshi hourly candles in data/cache/perp_candles.json, (3) power of 'net P&L < 0 after 40 round trips'.
Usage (repo root): python3 -I research/notes/basismr_2026_12_22_p3_02_power.py"""
import json, math, datetime as dt
import numpy as np
from math import erf, sqrt
K = "KXHHGASFUTURE"
B = json.load(open("data/meta/perp_bars.json"))[K]
op = [b for b in B if b[4] == 1]; x = np.array([(b[1] - b[2]) / b[2] * 1e4 for b in op]); t = np.array([b[0] for b in op])
cont = np.diff(t) <= 1800 + 1
a, b0 = x[:-1][cont], x[1:][cont]
phi = np.polyfit(a - a.mean(), b0 - b0.mean(), 1)[0]
print(f"(1) open 30-min bars: {len(op)} bars, {int(cont.sum())} consecutive pairs; basis mean {x.mean():+.1f} bps sd {x.std(ddof=1):.1f}; AR(1) phi {phi:.3f} -> half-life {math.log(.5)/math.log(phi)*0.5 if 0<phi<1 else float('nan'):.1f} h (kill line: 72 h)")
rng = np.random.default_rng(0); half = []
for _ in range(2000):
    i = rng.integers(0, len(a) - 6, size=len(a) // 6 + 1); idx = np.concatenate([np.arange(j, j + 6) for j in i])[:len(a)]
    p = np.polyfit(a[idx] - a[idx].mean(), b0[idx] - b0[idx].mean(), 1)[0]
    half.append(math.log(.5) / math.log(p) * .5 if 0 < p < 1 else float("inf"))
print(f"    block-bootstrap (6-bar blocks, 2000) 95% half-life [{np.percentile(half,2.5):.1f}, {np.percentile(half,97.5):.1f}] h; share >= 72 h: {np.mean(np.array(half)>=72):.3f}")
C = json.load(open("data/cache/perp_candles.json"))["candles"][K]
cl = np.array([c[4] for c in C]); tt = np.array([c[0] for c in C])
lr = np.diff(np.log(cl)); print(f"(2) hourly candles {len(C)}: {dt.datetime.fromtimestamp(tt[0],dt.UTC):%m-%d} -> {dt.datetime.fromtimestamp(tt[-1],dt.UTC):%m-%d %H}Z; hourly log-ret sd {lr.std(ddof=1)*1e4:.1f} bps; zero-return hours {np.mean(lr==0)*100:.0f}%")
for L in (15, 24):
    r = np.log(cl[L:] / cl[:-L]); print(f"    {L}-hour log-return sd (overlapping, all hours) {r.std(ddof=1)*1e4:.0f} bps; n {len(r)}")
sd15 = float((np.log(cl[15:] / cl[:-15])).std(ddof=1) * 1e4)
print("(3) power of 'net P&L after fees and funding < 0 after N round trips'; per-trip net ~ mean m, sd s=%.0f bps (15h move; ignores edge-trade variance)" % sd15)
Phi = lambda z: .5 * (1 + erf(z / sqrt(2)))
for m in (-30, -10, 0, 10, 20, 40):
    for N in (1, 10, 40):
        print(f"    true mean {m:+4d} bps/trip, N={N:2d}: P(kill fires i.e. sample mean < 0) = {Phi(-m*sqrt(N)/sd15):.2f}")
