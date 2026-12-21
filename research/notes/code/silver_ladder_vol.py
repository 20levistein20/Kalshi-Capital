#!/usr/bin/env python3
"""Read-only: silver perp candle vol (weekday / weekend / horizon-matched) and the KXSILVERD/W ladder's
implied vol per snapshot (single vol fitted to rung mids vs the perp ref).  python3 research/notes/code/silver_ladder_vol.py"""
import glob, gzip, json, math, pathlib, sys, collections, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.sdk import prob_above, YEAR_S


def closed_seconds(a, b):
    if b <= a:
        return 0.0
    wk, mon0 = 7 * 86400.0, 4 * 86400.0
    w, tot = math.floor((a - mon0) / wk) - 1, 0.0
    for _ in range(60):
        s, e = mon0 + w * wk + 4 * 86400 + 22 * 3600, mon0 + w * wk + 6 * 86400 + 23 * 3600
        if s >= b:
            break
        tot += max(0.0, min(b, e) - max(a, s))
        w += 1
    return tot


def vol(rs, step_s):
    return math.sqrt(sum(x * x for x in rs) / len(rs) / step_s * YEAR_S)


def candle_vol(tk="KXSILVERPERP"):
    s = {int(r[0]): r[4] for r in json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"][tk]}
    ks = sorted(s)
    print(tk, "candles", len(ks), dt.datetime.fromtimestamp(ks[0], dt.UTC), "->", dt.datetime.fromtimestamp(ks[-1], dt.UTC))
    # candle ts = open time, value = close, so step k-1 -> k covers [t0+3600, t1+3600]
    wd, we = [], []
    for a, b in zip(ks, ks[1:]):
        if b - a != 3600:
            continue
        r = math.log(s[b] / s[a])
        (we if closed_seconds(a + 3600, b + 3600) > 0 else wd).append((b, r))
    print("  hourly steps: weekday n=%d vol %.3f | weekend n=%d vol %.3f | all %.3f" % (
        len(wd), vol([r for _, r in wd], 3600), len(we), vol([r for _, r in we], 3600), vol([r for _, r in wd + we], 3600)))
    last = ks[-1]
    for d in (7, 14):
        rs = [r for t, r in wd if t > last - d * 86400]
        print("  last %2dd weekday hourly vol %.3f (n=%d)" % (d, vol(rs, 3600), len(rs)))
    for H in (1, 4, 24, 48, 96):
        rs = [math.log(s[k + H * 3600] / s[k]) for k in ks if k + H * 3600 in s and closed_seconds(k, k + H * 3600 + 3600) == 0]
        print("  horizon %3dh trading-time vol %.3f (overlapping windows n=%d)" % (H, vol(rs, H * 3600), len(rs)))
    cl = [(k, s[k]) for k in ks if dt.datetime.fromtimestamp(k, dt.UTC).hour == 21]
    r = [math.log(p2 / p1) for (k1, p1), (k2, p2) in zip(cl, cl[1:]) if k2 - k1 == 86400]
    print("  close-to-close 22:00Z weekday-to-weekday sd %.4f n=%d -> x sqrt(252) = %.3f" % (
        math.sqrt(sum(x * x for x in r) / len(r)), len(r), math.sqrt(sum(x * x for x in r) / len(r) * 252)))


def fit(rows, spot, T):
    best = None
    for i in range(20, 1500):
        v = i / 1000.0
        err = sum((prob_above(spot, k, T, v) - mid) ** 2 for k, mid in rows)
        if best is None or err < best[0]:
            best = (err, v)
    return best[1], math.sqrt(best[0] / len(rows))


def ladder_iv():
    for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(f))
        q = (d.get("perps") or {}).get("P:KXSILVERPERP")
        if not q:
            continue
        spot, ts = q["ref"] / q["cs"], d["ts"]
        ev = collections.defaultdict(list)
        for m in d["markets"]:
            if m["series"] in ("KXSILVERD", "KXSILVERW") and m.get("yb") is not None and m.get("ya") is not None:
                ev[m["event"]].append(m)
        for e, ms in ev.items():
            rows = [(m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in ms if 0.05 <= (m["yb"] + m["ya"]) / 2 <= 0.95]
            if len(rows) < 2:
                continue
            close = ms[0]["close"]
            tt = (close - ts) - closed_seconds(ts, close)
            vc, ec = fit(rows, spot, (close - ts) / YEAR_S)
            vt, et = fit(rows, spot, tt / YEAR_S)
            print("%s %-22s rungs=%2d spot=%.3f cal_h=%.1f trd_h=%.1f IV cal %.3f trd %.3f (rmse %.3f)" % (
                dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%d %H%M"), e[2:], len(rows), spot,
                (close - ts) / 3600, tt / 3600, vc, vt, et))


if __name__ == "__main__":
    for t in ("KXSILVERPERP", "KXGOLDPERP"):
        candle_vol(t)
    ladder_iv()
