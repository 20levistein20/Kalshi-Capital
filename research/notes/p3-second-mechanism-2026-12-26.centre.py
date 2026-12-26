#!/usr/bin/env python3 -I
"""Parts 2a and 2b of p3-second-mechanism-2026-12-26.prereg.txt.
2a centre bias: print minus the ladder's own interpolated 50% strike, at 1, 3, 6, 24 h, KXNATGASW and KXNATGASD.
2b weekend gap: KXNATGASD Monday events vs Tue-Thu, rms z at 24 h.
Quotes: history candle closes (size 0) then recorded frames for events with no candle frame. Read only. python3 -I from repo root."""
import sys, math, pathlib, random, statistics, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import cell
from engine import panel
DATA = str(ROOT / "data")
prints = panel.prints(DATA)
res = cell.binary(panel.outcomes(DATA))
HS = (1.0, 3.0, 6.0, 24.0)
W = {f"h{h:g}": (h - 0.5, h + 0.5) for h in HS}
SERIES = ["KXNATGASW", "KXNATGASD"]
hist = cell.collect(panel.history_frames(DATA), res, SERIES, W)
rec = cell.collect(panel.frames(DATA), res, SERIES, W)

def quantile_strike(pts, q):
    """pts: [(strike, mid)] sorted by strike; mid should fall with strike. Interpolated strike where mid crosses q (first crossing)."""
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= q >= p1 and p0 > p1:
            return k0 + (k1 - k0) * (p0 - q) / (p0 - p1)
    return None

def ladder(rows):
    pts = []
    for r in rows:
        if round((r["ya"] - r["yb"]) * 100, 6) > 5.0 + 1e-9:
            continue
        k = float(r["id"].rsplit("-T", 1)[1])
        pts.append((k, (r["yb"] + r["ya"]) / 2))
    pts.sort()
    # monotone envelope: running min of mid, so a stale rung cannot create a false crossing
    out, lo = [], 1.0
    for k, p in pts:
        lo = min(lo, p); out.append((k, lo))
    if len(out) < 5:
        return None
    med = quantile_strike(out, 0.5)
    q25, q75 = quantile_strike(out, 0.75), quantile_strike(out, 0.25)
    if med is None:
        return None
    sd = (q75 - q25) / 1.349 if q25 is not None and q75 is not None and q75 > q25 else None
    return med, sd, len(out)

def records(series, w):
    out = []
    got = dict(hist[w]); src = {k: "candle" for k in got}
    for k, v in rec[w].items():
        if k not in got:
            got[k] = v; src[k] = "recorded"
    for (s, ev), v in got.items():
        if s != series or ev not in prints:
            continue
        L = ladder(v["rows"])
        if L is None:
            continue
        med, sd, n = L
        pr = prints[ev]["v"]
        close = v["close"]
        out.append({"ev": ev, "day": cell.day_of(close), "wd": time.strftime("%a", time.gmtime(close)), "print": pr, "med": med, "sd": sd, "n": n,
                    "d": (pr - med), "z": (pr - med) / sd if sd else None, "src": src[(s, ev)]})
    return sorted(out, key=lambda r: r["day"])

def tstat(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd > 0 else None

print("2a CENTRE BIAS: print minus ladder median (in cents of the underlying), and in ladder sd (IQR/1.349) units")
print(f"{'series':>10} {'h':>3} | {'n':>3} {'mean d(c)':>9} {'t':>6} {'pos':>4} | {'nz':>3} {'mean z':>7} {'t':>6} | halves d(c)")
looks = 0
for s in SERIES:
    for h in HS:
        r = records(s, f"h{h:g}")
        looks += 1
        d = [x["d"] * 100 for x in r]
        z = [x["z"] for x in r if x["z"] is not None]
        k = len(d) // 2
        h1 = statistics.fmean(d[:k]) if d[:k] else float("nan"); h2 = statistics.fmean(d[k:]) if d[k:] else float("nan")
        t = tstat(d); tz = tstat(z)
        if not d:
            print(f"{s:>10} {h:>3g} |   0 (no event has >= 5 two-sided rungs (spread <= 5c) spanning 50%)"); continue
        print(f"{s:>10} {h:>3g} | {len(d):>3} {statistics.fmean(d):>+9.2f} {t if t is None else round(t,2)!s:>6} {sum(1 for x in d if x>0):>4} | {len(z):>3} {statistics.fmean(z) if z else float('nan'):>+7.2f} {tz if tz is None else round(tz,2)!s:>6} | {h1:+.2f} / {h2:+.2f}")
print(f"(2a looks: {looks})")

print("\n2b WEEKEND GAP: KXNATGASD, ladder z at 24 h by weekday of the close")
r = [x for x in records("KXNATGASD", "h24") if x["z"] is not None]
by = {}
for x in r:
    by.setdefault(x["wd"], []).append(x["z"])
for wd in ("Mon", "Tue", "Wed", "Thu"):
    zs = by.get(wd, [])
    rms = math.sqrt(statistics.fmean([z * z for z in zs])) if zs else float("nan")
    print(f"  {wd}: n {len(zs)} rms z {rms:.2f} mean z {statistics.fmean(zs) if zs else float('nan'):+.2f}")
mon = by.get("Mon", []); oth = [z for wd in ("Tue", "Wed", "Thu") for z in by.get(wd, [])]
rms = lambda zs: math.sqrt(statistics.fmean([z * z for z in zs]))
random.seed(20261226)
boots = sorted(rms([random.choice(mon) for _ in mon]) for _ in range(10000)) if mon else [float("nan")] * 10000
lo, hi = boots[500], boots[9500]
allz = mon + oth; ob = rms(mon) ** 2 / rms(oth) ** 2 if mon and oth else float("nan")
cnt = 0
for _ in range(10000):
    random.shuffle(allz)
    m2, o2 = allz[:len(mon)], allz[len(mon):]
    if rms(m2) ** 2 / rms(o2) ** 2 >= ob:
        cnt += 1
print(f"  Monday rms z {rms(mon):.2f}, bootstrap 90% [{lo:.2f}, {hi:.2f}] (n {len(mon)}); Tue-Thu rms z {rms(oth):.2f} (n {len(oth)}); variance ratio {ob:.2f}, one-sided permutation p {cnt/10000:.3f}")
print("(2b looks: 2 = Monday vs Tue-Thu at 24 h, rms and mean z)")
print("\nper-event rows (24 h):")
for x in records("KXNATGASD", "h24"):
    print(f"  {x['day']} {x['wd']} {x['src']:>8} rungs {x['n']:>2} median {x['med']:.4f} print {x['print']:.4f} d {x['d']*100:+.2f}c sd {x['sd'] if x['sd'] is None else round(x['sd'],4)} z {x['z'] if x['z'] is None else round(x['z'],2)}")
print("\nW per-event rows (6 h and 24 h):")
for h in (6.0, 24.0):
    for x in records("KXNATGASW", f"h{h:g}"):
        print(f"  h{h:g} {x['day']} {x['wd']} {x['src']:>8} rungs {x['n']:>2} median {x['med']:.3f} print {x['print']:.3f} d {x['d']*100:+.2f}c sd {x['sd'] if x['sd'] is None else round(x['sd'],3)} z {x['z'] if x['z'] is None else round(x['z'],2)}")
