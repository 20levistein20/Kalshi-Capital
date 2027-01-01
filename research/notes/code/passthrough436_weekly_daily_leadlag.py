"""PASSTHROUGH-436 angle A (declared before any number): does the AAA WEEKLY ladder lag the AAA DAILY ladder?
Read-only: engine.panel with its default readers (the locked months are hidden and never requested).
For gas (KXAAAGASW vs KXAAAGASD) and diesel (KXDIESELW vs KXDIESELD), every hour frame t on which one weekly event and one
daily event (the daily's date earlier than the weekly's) both show a centre (0.5 crossing of the YES mids between two rungs
with spread <= 30c): dD(t) = cD(t)-cD(t-1h), dW(t) = cW(t)-cW(t-1h), both for the SAME two events (consecutive hours only).
Declared tests (first run: 2 fuels x lags -1,0,+1 = 6 cells, Bonferroni t bar 2.64; second run widened to lags -3..+3 = 14 cells, bar 2.99, after the first run showed a positive slope at every lag): regress dW(t+k) on dD(t) for k = -1, 0, +1 (k=+1: the
weekly follows the daily; k=-1: the daily follows the weekly). Unit = the UTC day (cluster-robust t over day sums).
Tradable bar declared: k=+1 slope >= 0.15 AND cluster t >= 2.64 AND the weekly's stale move (slope x |dD|>=0.3c) exceeds the fee wall.
Run: python3 -I research/notes/code/passthrough436_weekly_daily_leadlag.py > ...out.txt
"""
import collections, datetime, math, statistics as st, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
DATA = ROOT / "data"
UTC = datetime.timezone.utc
PAIRS = {"gas": ("KXAAAGASW", "KXAAAGASD"), "diesel": ("KXDIESELW", "KXDIESELD")}


def centre(rs):
    pts = []
    for k, yb, ya in sorted(rs):
        if yb is None and ya is None:
            continue
        b = yb if yb is not None else 0.0
        a = ya if ya else 1.0
        pts.append((k, (a + b) / 2, a - b))
    for (k0, p0, s0), (k1, p1, s1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1 and s0 <= 0.3 and s1 <= 0.3:
            return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return None


def main():
    want = {s for p in PAIRS.values() for s in p}
    rows = collections.defaultdict(lambda: collections.defaultdict(list))   # ev -> ts -> rungs
    meta = {}
    for src in (panel.history_frames(DATA), panel.frames(DATA)):
        for fr in src:
            ts = fr["ts"]
            for m in fr.get("markets") or []:
                if m.get("series") in want and (m.get("strike") or {}).get("floor") is not None:
                    rows[m["event"]][ts].append((m["strike"]["floor"], m.get("yb"), m.get("ya")))
                    meta[m["event"]] = (m["series"], m.get("close"))
    # hourly grid: keep the frame closest to each whole hour (recorded frames are every 30 min)
    cent = {}
    for ev, d in rows.items():
        c = {}
        for ts, rs in d.items():
            h = round(ts / 3600.0)
            if abs(ts - h * 3600) > 900:
                continue
            x = centre(rs)
            if x is not None:
                c[h] = x
        cent[ev] = c
    print("events with at least one centre:", sum(1 for v in cent.values() if v))
    for fuel, (W, D) in PAIRS.items():
        ws = [e for e, (s, _) in meta.items() if s == W]
        ds = [e for e, (s, _) in meta.items() if s == D]
        X = collections.defaultdict(list)   # lag k -> list of (day, dD, dW)
        pairs_used = set()
        for w in ws:
            cw = cent[w]
            wclose = meta[w][1]
            for dd in ds:
                dclose = meta[dd][1]
                if not (dclose < wclose - 3600):
                    continue
                cd = cent[dd]
                for h in sorted(cd):
                    if h - 1 in cd and h in cw and h - 1 in cw:
                        dD = cd[h] - cd[h - 1]
                        for k in (-3, -2, -1, 0, 1, 2, 3):
                            if h + k in cw and h + k - 1 in cw:
                                dW = cw[h + k] - cw[h + k - 1]
                                day = datetime.datetime.fromtimestamp(h * 3600, UTC).date()
                                X[k].append((day, dD, dW))
                                pairs_used.add((w, dd))
        print(f"\n{fuel}: weekly events {len(ws)}, daily events {len(ds)}, (weekly, daily) pairs with usable hours {len(pairs_used)}")
        for k in (-3, -2, -1, 0, 1, 2, 3):
            rs = X[k]
            if len(rs) < 20:
                print(f"  k={k:+d}: n={len(rs)} too few"); continue
            sxx = sum(a * a for _, a, _ in rs)
            b = sum(a * c for _, a, c in rs) / sxx
            byday = collections.defaultdict(float)
            for day, a, c in rs:
                byday[day] += a * (c - b * a)
            se = math.sqrt(sum(v * v for v in byday.values())) / sxx
            ndays = len(byday)
            corr = sum(a * c for _, a, c in rs) / math.sqrt(sxx * sum(c * c for _, _, c in rs))
            big = [(a, c) for _, a, c in rs if abs(a) >= 0.003]
            print(f"  k={k:+d}: n={len(rs)} hours on {ndays} days; slope dW on dD {b:+.3f} (cluster se {se:.3f}, t {b / se:+.2f}); corr {corr:+.3f}; "
                  f"hours with |dD|>=0.3c: {len(big)}, mean dW there {100 * st.mean([c * (1 if a > 0 else -1) for a, c in big]) if big else float('nan'):+.3f}c signed with dD")
        # tradable-size arithmetic
        b1 = None


if __name__ == "__main__":
    main()
