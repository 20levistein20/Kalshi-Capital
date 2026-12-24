#!/usr/bin/env python3
"""barrier-r-20261224: which vol do the touch books quote? Invert sigma_touch from each tight path-rung mid (reflection, forward F from the
terminal-ladder fit) and compare with sigma_ladder (same frame fit) and sigma_real (14d hourly perp, 24x365). Run: python3 -I <this file>"""
import os, io, contextlib, runpy, statistics, collections, math, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, "barrier-r-20261224-longshot-floor.py"))
rows, touch = g["rows"], g["touch"]
def inv(F, B, T, up, target):
    lo, hi = 0.02, 3.0
    if not (touch(F, B, lo, T, up) <= target <= touch(F, B, hi, T, up)): return None
    for _ in range(60):
        m = (lo + hi) / 2
        if touch(F, B, m, T, up) < target: lo = m
        else: hi = m
    return (lo + hi) / 2
res = []
for r in rows:
    if r["yb"] is None or r["ya"] is None or r["ya"] - r["yb"] > 0.10 or r["sreal"] is None: continue
    mid = (r["yb"] + r["ya"]) / 2
    if not (0.05 <= mid <= 0.85) or r["days"] < 3: continue
    sig = inv(r["F"], r["B"], r["days"] / 365, r["up"], mid)
    if sig: res.append((r, sig))
print("informative tight rung-frames (0.05<=mid<=0.85, days>=3): %d, rungs %d" % (len(res), len({r['id'] for r, _ in res})))
print("%-8s %5s %6s %8s %8s %8s %12s %12s" % ("und", "n", "rungs", "s_touch", "s_ladder", "s_real", "touch/ladder", "touch/real"))
byu = collections.defaultdict(list)
for r, s in res: byu[r["u"]].append((r, s))
for u, v in sorted(byu.items()):
    st = statistics.median(s for _, s in v); sl = statistics.median(r["s"] for r, _ in v); sr = statistics.median(r["sreal"] for r, _ in v)
    print("%-8s %5d %6d %8.3f %8.3f %8.3f %12.2f %12.2f" % (u, len(v), len({r['id'] for r, _ in v}), st, sl, sr, st / sl, st / sr))
# per-frame log-ratio dispersion: which anchor is closer, per underlying-direction cluster
def lr(a, b): return math.log(a / b)
dl = [abs(lr(s, r["s"])) for r, s in res]; dr = [abs(lr(s, r["sreal"])) for r, s in res]
print("\nmean |ln(s_touch / s_ladder)| = %.3f ; mean |ln(s_touch / s_real)| = %.3f ; share of rung-frames closer to realised: %.0f%%" % (statistics.mean(dl), statistics.mean(dr), 100 * sum(1 for a, b in zip(dl, dr) if b < a) / len(dl)))
print("\nper rung medians:")
byr = collections.defaultdict(list)
for r, s in res: byr[r["id"]].append((r, s))
for k, v in sorted(byr.items()):
    print("  %-44s n %3d mid %.3f z %.2f s_touch %.3f s_ladder %.3f s_real %.3f" % (k[2:], len(v), statistics.median((r['yb'] + r['ya']) / 2 for r, _ in v), statistics.median(r['z'] for r, _ in v),
          statistics.median(s for _, s in v), statistics.median(r['s'] for r, _ in v), statistics.median(r['sreal'] for r, _ in v)))
# cross-cluster: does the cluster-level touch/ladder ratio line up with ladder/real ratio?
print("\ncluster level (und,deadline,dir): median s_touch/s_real vs s_ladder/s_real")
cl = collections.defaultdict(list)
for r, s in res: cl[(r["u"], r["ev"], r["up"])].append((s / r["sreal"], r["s"] / r["sreal"]))
for k, v in sorted(cl.items()):
    print("  %-8s %s %-4s n %3d  s_touch/s_real %.2f   s_ladder/s_real %.2f" % (k[0], dt.datetime.utcfromtimestamp(k[1]).strftime("%m-%d"), "up" if k[2] else "down", len(v), statistics.median(a for a, _ in v), statistics.median(b for _, b in v)))

print("\n######## what a reflection bot sees at different vol multipliers on trailing realised vol (YES taker at ask; NO taker at 1-bid), tight rung-frames, untouched rungs ########")
tight = [r for r in rows if r["yb"] is not None and r["ya"] is not None and r["ya"] - r["yb"] <= 0.10 and r["sreal"] is not None and r["days"] >= 3]
print("tight rung-frames with realised vol and days>=3: %d, rungs %d" % (len(tight), len({r['id'] for r in tight})))
print("%-6s %12s %12s %14s %14s %16s %16s" % ("mult", "med mid/fair", "mean |net|", "YESbuy net>0", "NOsell net>0", "YES net>=3c (rungs)", "NO net>=3c (rungs)"))
fee = g["fee"]
for mult in (0.75, 0.87, 1.0, 1.15, 1.30):
    yn = nn = y3 = n3 = 0; ry = set(); rn = set(); ratios = []
    for r in tight:
        f = touch(r["S"], r["B"], r["sreal"] * mult, r["days"] / 365, r["up"])
        mid = (r["yb"] + r["ya"]) / 2
        if f > 0.001: ratios.append(mid / f)
        ey = f - r["ya"] - fee(r["ya"]); en = r["yb"] - f - fee(1 - r["yb"])
        yn += ey > 0; nn += en > 0
        if ey >= 0.03: y3 += 1; ry.add(r["id"])
        if en >= 0.03: n3 += 1; rn.add(r["id"])
    print("%-6.2f %12.2f %12s %7d/%d %9d/%d %10d (%d) %17d (%d)" % (mult, statistics.median(ratios), "", yn, len(tight), nn, len(tight), y3, len(ry), n3, len(rn)))
