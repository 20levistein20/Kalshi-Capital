"""PASSTHROUGH-436 angle A, step 2 (pre-declared here, before the first number of this script prints).
Step 1 (passthrough436_weekly_daily_leadlag.py) found the weekly centre's hourly change follows the daily centre's hourly change
(lags -1..+2 all positive), but the k=-1 slope is also positive, so it may be common autocorrelation, not a lead.
Test G (Granger, 2 fuels x 2 directions = 4 cells, bar |t| 2.5): dW(t+1) = a*dD(t) + b1*dW(t) + b2*dW(t-1) + b3*dD(t-1) + e, and the reverse
dD(t+1) = a'*dW(t) + ... . Lead claim needs a >= 0.2 with t >= 2.5 AND a' not significant.
Test M (markout, declared cell): at hour t with |dD(t)| >= 0.3c, take the weekly rung whose mid is nearest 0.5 (two-sided, spread <= 4c, mid 0.2-0.8),
buy YES if dD > 0 else buy NO; entry at the touch (ask of the side bought); mark at the same rung's MID at t+2h, and the value HELD TO THE RESULT;
taker fee ceil(0.07*C*p*(1-p)) at C=30, entry only (hold) or entry+exit fee and exit at the touch (round trip). Unit = UTC day. Cells: 2 fuels x thresholds
{0.3c, 0.5c} x marks {+1h, +2h, +4h, result} = 24 cells, Bonferroni t bar 3.0. Hold-out months are never read (default readers).
"""
import collections, datetime, math, statistics as st, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
DATA = ROOT / "data"
UTC = datetime.timezone.utc
PAIRS = {"gas": ("KXAAAGASW", "KXAAAGASD"), "diesel": ("KXDIESELW", "KXDIESELD")}


def fee(c, p):
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100.0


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


def cluster_ols(X, y, g):
    X = np.asarray(X); y = np.asarray(y)
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ X.T @ y
    e = y - X @ b
    meat = np.zeros((X.shape[1], X.shape[1]))
    for key in set(g):
        idx = [i for i, k in enumerate(g) if k == key]
        s = X[idx].T @ e[idx]
        meat += np.outer(s, s)
    V = XtXi @ meat @ XtXi
    return b, np.sqrt(np.diag(V))


def main():
    want = {s for p in PAIRS.values() for s in p}
    quotes = collections.defaultdict(dict)    # ev -> hour -> {strike: (yb, ya)}
    meta = {}
    for src in (panel.history_frames(DATA), panel.frames(DATA)):
        for fr in src:
            ts = fr["ts"]
            h = round(ts / 3600.0)
            if abs(ts - h * 3600) > 900:
                continue
            for m in fr.get("markets") or []:
                if m.get("series") in want and (m.get("strike") or {}).get("floor") is not None:
                    quotes[m["event"]].setdefault(h, {})[m["strike"]["floor"]] = (m.get("yb"), m.get("ya"))
                    meta[m["event"]] = (m["series"], m.get("close"))
    cent = {ev: {h: c for h, q in d.items() if (c := centre([(k, a, b) for k, (a, b) in q.items()])) is not None} for ev, d in quotes.items()}
    res = panel.outcomes(DATA)
    for fuel, (W, D) in PAIRS.items():
        ws = sorted([e for e, (s, _) in meta.items() if s == W], key=lambda e: meta[e][1])
        ds = [e for e, (s, _) in meta.items() if s == D]
        rows = []   # (day, w, h, cD-change series lookups)
        for dd in ds:
            dclose = meta[dd][1]
            cand = [w for w in ws if meta[w][1] > dclose + 3600]
            if not cand:
                continue
            w = cand[0]
            cw, cd = cent[w], cent[dd]
            for h in sorted(cd):
                if all(x in cd for x in (h, h - 1, h - 2)) and all(x in cw for x in (h + 1, h, h - 1, h - 2)):
                    day = datetime.datetime.fromtimestamp(h * 3600, UTC).date().isoformat()
                    rows.append((day, w, dd, h, cd[h] - cd[h - 1], cd[h - 1] - cd[h - 2], cw[h + 1] - cw[h], cw[h] - cw[h - 1], cw[h - 1] - cw[h - 2]))
        print(f"\n== {fuel}: {len(rows)} hour-rows on {len({r[0] for r in rows})} days, {len({r[1] for r in rows})} weekly events")
        g = [r[0] for r in rows]
        dD0 = [r[4] for r in rows]; dD1 = [r[5] for r in rows]
        dW_f = [r[6] for r in rows]; dW0 = [r[7] for r in rows]; dW1 = [r[8] for r in rows]
        # forward: dW(t+1) on dD(t), dW(t), dW(t-1), dD(t-1)
        X = np.column_stack([np.ones(len(rows)), dD0, dW0, dW1, dD1])
        b, se = cluster_ols(X, dW_f, g)
        print("  G1 dW(t+1) ~ dD(t): a=%+.3f (se %.3f, t %+.2f) | own lags dW(t) %+.3f (t %+.2f), dW(t-1) %+.3f (t %+.2f), dD(t-1) %+.3f (t %+.2f)" % (b[1], se[1], b[1]/se[1], b[2], b[2]/se[2], b[3], b[3]/se[3], b[4], b[4]/se[4]))
        # reverse needs dD(t+1): rebuild with shifted data
        rev = []
        for dd in ds:
            dclose = meta[dd][1]
            cand = [w for w in ws if meta[w][1] > dclose + 3600]
            if not cand:
                continue
            w = cand[0]; cw, cd = cent[w], cent[dd]
            for h in sorted(cd):
                if all(x in cd for x in (h + 1, h, h - 1, h - 2)) and all(x in cw for x in (h, h - 1, h - 2)):
                    day = datetime.datetime.fromtimestamp(h * 3600, UTC).date().isoformat()
                    rev.append((day, cd[h + 1] - cd[h], cw[h] - cw[h - 1], cd[h] - cd[h - 1], cd[h - 1] - cd[h - 2], cw[h - 1] - cw[h - 2]))
        Xr = np.column_stack([np.ones(len(rev)), [r[2] for r in rev], [r[3] for r in rev], [r[4] for r in rev], [r[5] for r in rev]])
        br, ser = cluster_ols(Xr, [r[1] for r in rev], [r[0] for r in rev])
        print("  G2 dD(t+1) ~ dW(t): a'=%+.3f (se %.3f, t %+.2f) | own lags dD(t) %+.3f (t %+.2f), dD(t-1) %+.3f (t %+.2f), dW(t-1) %+.3f (t %+.2f); n=%d" % (br[1], ser[1], br[1]/ser[1], br[2], br[2]/ser[2], br[3], br[3]/ser[3], br[4], br[4]/ser[4], len(rev)))
        # Test M: markout
        print("  -- Test M (weekly rung nearest 50c, follow the daily centre's last hourly move; cents a contract, unit = UTC day)")
        for th in (0.003, 0.005):
            trades = []
            for (day, w, dd, h, dD, *_r) in rows:
                if abs(dD) < th:
                    continue
                q0 = quotes[w].get(h)
                if not q0:
                    continue
                best = None
                for k, (yb, ya) in q0.items():
                    if yb is None or ya is None or ya - yb > 0.04:
                        continue
                    mid = (yb + ya) / 2
                    if 0.2 <= mid <= 0.8 and (best is None or abs(mid - 0.5) < abs(best[1] - 0.5)):
                        best = (k, mid, yb, ya)
                if not best:
                    continue
                k, mid, yb, ya = best
                sgn = 1 if dD > 0 else -1
                entry = ya if sgn > 0 else 1 - yb
                out = res.get(f"{w}-{k:.4f}") or res.get(f"{w}-{k:.2f}") or res.get(f"{w}-T{k:.2f}") or res.get(f"{w}-{k}")
                rec = {"day": day, "entry": entry}
                if out is not None:
                    rec["result"] = (out[0] if sgn > 0 else 1 - out[0]) - entry
                for hh in (1, 2, 4):
                    q1 = quotes[w].get(h + hh, {}).get(k)
                    if q1 and q1[0] is not None and q1[1] is not None:
                        m1 = (q1[0] + q1[1]) / 2
                        exit_touch = q1[0] if sgn > 0 else 1 - q1[1]
                        rec[f"mid{hh}"] = (sgn * (m1 - mid) + (mid - entry) * 0) if False else (m1 if sgn > 0 else 1 - m1) - entry
                        rec[f"touch{hh}"] = exit_touch - entry
                trades.append(rec)
            # result: find outcome by matching strike text in ids
            print(f"    |dD| >= {th*100:.1f}c: {len(trades)} trades on {len({t['day'] for t in trades})} days")
            for key in ("mid1", "mid2", "mid4", "touch1", "touch2", "touch4", "result"):
                xs = [t for t in trades if key in t]
                if len(xs) < 10:
                    continue
                days = collections.defaultdict(list)
                for t in xs:
                    f2 = fee(30, t["entry"]) / 30 * (2 if key.startswith("touch") else 1)
                    days[t["day"]].append(100 * (t[key] - f2))
                dm = [st.mean(v) for v in days.values()]
                tt = st.mean(dm) / (st.stdev(dm) / math.sqrt(len(dm))) if len(dm) > 2 and st.stdev(dm) > 0 else float("nan")
                print(f"      {key:7s} n={len(xs):3d} days={len(dm):3d} net mean of day means {st.mean(dm):+6.2f}c  t {tt:+5.2f}  positive days {sum(x > 0 for x in dm)}/{len(dm)}  ({'entry+exit fee, exit at the touch' if key.startswith('touch') else 'entry fee only, held to the print' if key == 'result' else 'entry fee only, marked at the mid'})")


if __name__ == "__main__":
    main()
