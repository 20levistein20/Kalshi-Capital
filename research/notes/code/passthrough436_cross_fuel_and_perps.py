"""PASSTHROUGH-436 angles B and C (declared before the first number prints).
B  gas vs diesel: KXAAAGASD and KXDIESELD of the SAME date share the wholesale drivers. Hourly centre change dG(t), dX(t) (0.5 crossing of the YES mids,
   spread <= 30c on both bracketing rungs). Granger cells (2, bar |t| 3.0): dX(t+1) ~ dG(t) + own lags;  dG(t+1) ~ dX(t) + own lags. Unit: UTC day (cluster se).
C  perp -> ladder: hourly log return (%) of the perp candle ending at t (WTI, Brent, and RBOB for gas / ULSD for diesel) against the centre change of the
   weekly (KXAAAGASW / KXDIESELW, nearest closing) and the daily of the following hour: dC(t+j) ~ r(t) + r(t-1) + dC(t) + dC(t-1), j = 1, 2.
   Cells: 2 fuels x 3 perps x 2 ladders x 2 lags = 24, Bonferroni |t| bar 3.1. Perp moves while its book is closed are zero (candle flat).
Read-only engine.panel, default readers (hold-out hidden).
"""
import collections, datetime, math, statistics as st, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
DATA = ROOT / "data"
UTC = datetime.timezone.utc
SER = {"gasW": "KXAAAGASW", "gasD": "KXAAAGASD", "dieW": "KXDIESELW", "dieD": "KXDIESELD"}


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
    X = np.asarray(X, float); y = np.asarray(y, float)
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ X.T @ y
    e = y - X @ b
    meat = np.zeros((X.shape[1],) * 2)
    bykey = collections.defaultdict(list)
    for i, k in enumerate(g):
        bykey[k].append(i)
    for idx in bykey.values():
        s = X[idx].T @ e[idx]
        meat += np.outer(s, s)
    V = XtXi @ meat @ XtXi
    return b, np.sqrt(np.diag(V))


def day(h):
    return datetime.datetime.fromtimestamp(h * 3600, UTC).date().isoformat()


def main():
    want = set(SER.values())
    q = collections.defaultdict(lambda: collections.defaultdict(list))
    meta = {}
    for src in (panel.history_frames(DATA), panel.frames(DATA)):
        for fr in src:
            ts = fr["ts"]; h = round(ts / 3600.0)
            if abs(ts - h * 3600) > 900:
                continue
            for m in fr.get("markets") or []:
                if m.get("series") in want and (m.get("strike") or {}).get("floor") is not None:
                    q[m["event"]][h].append((m["strike"]["floor"], m.get("yb"), m.get("ya")))
                    meta[m["event"]] = (m["series"], m.get("close"))
    cent = {ev: {h: c for h, rs in d.items() if (c := centre(rs)) is not None} for ev, d in q.items()}
    bydate = collections.defaultdict(dict)   # (series) -> date part of event -> event
    for ev, (s, c) in meta.items():
        bydate[s][ev.split("-")[-1]] = ev
    # ---- B
    print("== B gas vs diesel daily ladders of the same date")
    rows = []
    for dt, eg in bydate["KXAAAGASD"].items():
        ex = bydate["KXDIESELD"].get(dt)
        if not ex:
            continue
        cg, cx = cent[eg], cent[ex]
        for h in sorted(cg):
            need_g = (h, h - 1, h - 2, h + 1); need_x = (h, h - 1, h - 2, h + 1)
            if all(t in cg for t in need_g) and all(t in cx for t in need_x):
                rows.append((day(h), cg[h] - cg[h - 1], cg[h - 1] - cg[h - 2], cg[h + 1] - cg[h], cx[h] - cx[h - 1], cx[h - 1] - cx[h - 2], cx[h + 1] - cx[h]))
    print(f"  {len(rows)} hour rows on {len({r[0] for r in rows})} days, {len({dt for dt in bydate['KXAAAGASD'] if dt in bydate['KXDIESELD']})} dates")
    g = [r[0] for r in rows]
    X = np.column_stack([np.ones(len(rows)), [r[1] for r in rows], [r[4] for r in rows], [r[2] for r in rows], [r[5] for r in rows]])
    b, se = cluster_ols(X, [r[6] for r in rows], g)
    print("  B1 dDiesel(t+1) ~ dGas(t): a=%+.3f (se %.3f, t %+.2f); own dX(t) %+.3f (t %+.2f)" % (b[1], se[1], b[1] / se[1], b[2], b[2] / se[2]))
    b, se = cluster_ols(X, [r[3] for r in rows], g)
    print("  B2 dGas(t+1) ~ dDiesel(t): a=%+.3f (se %.3f, t %+.2f); own dG(t) %+.3f (t %+.2f)" % (b[2], se[2], b[2] / se[2], b[1], b[1] / se[1]))
    # ---- C
    print("\n== C perp hourly return (%) -> ladder centre change (cents) at t+1, t+2")
    pc = panel.perp_candles(DATA)
    pr = {}
    for tk in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE"):
        c = {round(r[0] / 3600.0): r[4] for r in pc[tk]}
        pr[tk] = {h: 100 * math.log(c[h] / c[h - 1]) for h in c if h - 1 in c and c[h - 1] > 0 and c[h] > 0}
    cells = []
    for fuel, perps in (("gas", ("KXWTIFUTURE", "KXBRENTFUTURE", "KXRBOBFUTURE")), ("diesel", ("KXWTIFUTURE", "KXBRENTFUTURE", "KXDIESELFUTURE"))):
        Wser, Dser = ("KXAAAGASW", "KXAAAGASD") if fuel == "gas" else ("KXDIESELW", "KXDIESELD")
        for lad in ("W", "D"):
            ser = Wser if lad == "W" else Dser
            evs = [e for e, (s, _) in meta.items() if s == ser]
            for tk in perps:
                for j in (1, 2):
                    rows = []
                    for ev in evs:
                        cc = cent[ev]
                        for h in sorted(cc):
                            if all(t in cc for t in (h, h - 1, h - 2, h + j, h + j - 1)) and all(t in pr[tk] for t in (h, h - 1)):
                                rows.append((day(h), cc[h + j] - cc[h + j - 1], pr[tk][h], pr[tk][h - 1], cc[h] - cc[h - 1], cc[h - 1] - cc[h - 2]))
                    if len(rows) < 100:
                        cells.append((fuel, lad, tk, j, len(rows), None, None, None)); continue
                    X = np.column_stack([np.ones(len(rows)), [r[2] for r in rows], [r[3] for r in rows], [r[4] for r in rows], [r[5] for r in rows]])
                    b, se = cluster_ols(X, [r[1] for r in rows], [r[0] for r in rows])
                    cells.append((fuel, lad, tk, j, len(rows), b[1] * 100, b[1] / se[1], len({r[0] for r in rows})))
    for c in cells:
        if c[5] is None:
            print(f"  {c[0]:6s} {c[1]} {c[2]:15s} j=+{c[3]}: n={c[4]} too few")
        else:
            print(f"  {c[0]:6s} {c[1]} {c[2]:15s} j=+{c[3]}: n={c[4]:5d} days={c[7]:3d} slope {c[5]:+.3f} c per 1% perp move (cluster t {c[6]:+.2f})")
    big = [c for c in cells if c[6] is not None and abs(c[6]) >= 3.1]
    print(f"\ncells: {len(cells)}; |t| >= 3.1: {len(big)}")


if __name__ == "__main__":
    main()
