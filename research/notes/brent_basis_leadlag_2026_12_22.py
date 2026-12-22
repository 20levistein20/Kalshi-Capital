"""Does the ladder centre LAG the perp?  (P1 Crude, quant subagent, 2026-12-22.  READ-ONLY: reads data/snaps only.)

Question: when the perp ref sits far from where the ladder is centred (beyond the usual offset between the
two), does the ladder close that gap by the next 30-min snapshot?  If yes the perp leads the ladder and a bot
that trades the ladder from the perp (after netting the usual offset) has something to harvest; if no, the
gap is noise or a structural offset and there is nothing to trade.

Definitions (one event = one expiry, e.g. one KXBRENTD day)
  centre_t   strike where the YES mid crosses 0.5 (linear interpolation between adjacent 'greater' rungs, both
             sides quoted with ask-bid <= 0.08, bracket <= 2.0 USD), the median of the ladder's distribution.
  ref_t      perp ref / cs (USD per barrel).
  basis_t    ref_t - centre_t.
  trail_t    median of the previous N=12 basis values of the SAME event with the perp open (>= 6 needed; the
             current snapshot is excluded).
  x_t        basis_t - trail_t     (= ref_t - centre_t - trail_t)
  y_t        centre_{t+1} - centre_t   (next-snapshot change in the ladder centre)
  Regression A (the question):  y_t = a + b x_t.   b > 0 means the centre moves toward the perp.
  Regression B (supplement):    y_t = a + b x_t + c (ref_{t+1} - ref_t).  c soaks up the move the perp makes
                                over the same half hour (the ladder follows that one at once or not at all).
  Regression C (noise-bounce check): y_t = a + b x_{t-1}, x of the PREVIOUS snapshot.  The centre is read off noisy
                                quotes; if centre_t carries noise e_t then x_t contains -e_t and y_t contains +e_t, so
                                Regression A gets a positive slope from bid-ask bounce alone even when the ladder does not
                                lag at all.  x_{t-1} shares no snapshot with y_t, so a slope that survives there is not
                                bounce (unless the noise itself is autocorrelated).  IV = cov(x_{t-1}, y) / cov(x_{t-1}, x).
Pairs kept: the perp is open at BOTH snapshots (open flag in the snapshot), the two snapshots are <= 45 min
apart and adjacent for that event, and the later one is >= 90 min before the event's close (settle).
WTI daily: the market `close` field says 23:30Z but the rules text is the exchange daily settlement, which the
desk notes infer at about 19:30Z; a sensitivity run also drops every pair whose later snapshot is at or after 17:30Z on the
event's settle date.
KXWTIW (WTI weekly) is listed only as 3-4 'between' buckets (about 0.3 of probability mass), so it has no
centre: reported as n = 0.
Overlap warning: consecutive 30-min pairs share a snapshot (y_t and x_{t+1} both contain centre_{t+1}), the
basis is persistent (AC(1) printed), and events on the same series overlap in time.  OLS t-stats are therefore
too large; the Newey-West (4 lags, computed on each event's time-ordered pairs and summed) t is printed beside
them, and even that is a guide, not a p-value.  n is the number of PAIRS, not independent observations.
"""
import glob
import gzip
import json
import math
import sys
from collections import defaultdict

import numpy as np

N_TRAIL, MIN_TRAIL = 12, 6
MAX_SPREAD, MAX_GAP = 0.08, 2.0
MAX_PAIR_S, SETTLE_BUF_S = 2700.0, 5400.0
SERIES = {"KXBRENTD": "KXBRENTFUTURE", "KXBRENTW": "KXBRENTFUTURE", "KXWTI": "KXWTIFUTURE", "KXWTIW": "KXWTIFUTURE"}


def centre(ms):
    pts = sorted((m["strike"]["floor"], (m["yb"] + m["ya"]) / 2.0) for m in ms
                 if (m.get("strike") or {}).get("type") == "greater" and m["strike"].get("floor")
                 and m.get("yb") and m.get("ya") and m["ya"] - m["yb"] <= MAX_SPREAD)
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1 and k1 - k0 <= MAX_GAP + 1e-9:
            return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)
    return None


def median(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def ols(X, y):
    X = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    n, k = X.shape
    s2 = e @ e / (n - k)
    cov = s2 * np.linalg.inv(X.T @ X)
    sst = ((y - y.mean()) ** 2).sum()
    return beta, np.sqrt(np.diag(cov)), 1.0 - (e @ e) / sst, e, X


def nw_se(X, e, groups, lags=4):
    """Newey-West HAC covariance with the lag products formed inside each group (event) only."""
    XtXi = np.linalg.inv(X.T @ X)
    S = np.zeros((X.shape[1], X.shape[1]))
    for g in set(groups):
        idx = [i for i, gg in enumerate(groups) if gg == g]
        Z = X[idx] * e[idx][:, None]
        S += Z.T @ Z
        for L in range(1, lags + 1):
            if len(idx) <= L:
                break
            w = 1.0 - L / (lags + 1.0)
            G = Z[L:].T @ Z[:-L]
            S += w * (G + G.T)
    return np.sqrt(np.diag(XtXi @ S @ XtXi))


def ac1(v):
    v = np.asarray(v) - np.mean(v)
    return float((v[1:] * v[:-1]).sum() / (v * v).sum()) if len(v) > 2 else float("nan")


def main():
    paths = sorted(glob.glob("data/snaps/*/*.json.gz"))
    ev = defaultdict(list)           # (series, event) -> [(ts, centre, ref_u, open, close)]
    n_snap, n_closed = 0, defaultdict(int)
    for p in paths:
        d = json.load(gzip.open(p, "rt"))
        ts = d["ts"]
        n_snap += 1
        byev = defaultdict(list)
        for m in d["markets"]:
            if m["series"] in SERIES:
                byev[(m["series"], m["event"])].append(m)
        for (ser, e), ms in byev.items():
            q = (d.get("perps") or {}).get("P:" + SERIES[ser])
            if not q or not q.get("ref") or not q.get("cs"):
                continue
            ev[(ser, e)].append((ts, centre(ms), q["ref"] / q["cs"], int(bool(q.get("open"))), ms[0]["close"]))
    print("snapshots read: %d (%s .. %s)" % (n_snap, paths[0][-17:-8], paths[-1][-17:-8]))
    print("settings: trailing median of previous N=%d same-event basis values (min %d, perp open only); centre needs both"
          " sides quoted (spread<=%.2f) and bracket<=%.1f USD; pair <= %d s apart; later point >= %d s before close\n"
          % (N_TRAIL, MIN_TRAIL, MAX_SPREAD, MAX_GAP, MAX_PAIR_S, SETTLE_BUF_S))
    print("event-level inputs (all snapshots / perp open / open with a centre):")
    for k in sorted(ev):
        r = ev[k]
        print("  %-8s %-26s %3d / %3d / %3d" % (k[0], k[1], len(r), sum(x[3] for x in r), sum(1 for x in r if x[3] and x[1] is not None)))

    def build(wti_cut):
        rows = defaultdict(list)     # series -> list of dicts
        for (ser, e), r in sorted(ev.items()):
            r = sorted(r)
            hist = []                # basis of previous open snapshots with a centre
            prev = None              # (ts, centre, ref, trail, x, x_before) of the last chained open snapshot
            for ts, c, ref, op, close in r:
                if op and c is not None:
                    trail = median(hist[-N_TRAIL:]) if len(hist) >= MIN_TRAIL else None
                    x_now = (ref - c) - trail if trail is not None else None
                    if prev is not None and prev[4] is not None and ts - prev[0] <= MAX_PAIR_S and close - ts >= SETTLE_BUF_S:
                        ok = True
                        if wti_cut and ser == "KXWTI" and ts >= int(close // 86400) * 86400 + 17.5 * 3600:
                            ok = False       # later snapshot is inside the settle-day window from 17:30Z
                        if ok:
                            rows[ser].append({"ev": e, "ts": prev[0], "x": prev[4], "y": c - prev[1], "xlag": prev[5],
                                              "dref": ref - prev[2], "basis": prev[2] - prev[1]})
                    chained = prev is not None and ts - prev[0] <= MAX_PAIR_S
                    prev = (ts, c, ref, trail, x_now, prev[4] if chained else None)
                    hist.append(ref - c)
                else:
                    prev = None      # a closed or centre-less snapshot breaks the pair chain (and is never learned from)
        return rows

    def report(rows, title):
        print("\n" + title)
        print("  %-22s %5s %8s %7s %7s %7s %7s | %8s %7s %7s" % (
            "ladder", "n", "slope b", "t(OLS)", "t(NW4)", "R^2", "AC1(x)", "b|dref", "t(NW4)", "c(dref)"))
        groups = [("Brent daily  KXBRENTD", ["KXBRENTD"]), ("Brent weekly KXBRENTW", ["KXBRENTW"]),
                  ("Brent D+W pooled", ["KXBRENTD", "KXBRENTW"]), ("WTI daily    KXWTI", ["KXWTI"]),
                  ("WTI weekly   KXWTIW", ["KXWTIW"])]
        extra = []
        for label, sers in groups:
            R = [r for s in sers for r in rows.get(s, [])]
            if len(R) < 8:
                print("  %-22s %5d   (no usable pairs)" % (label, len(R)))
                continue
            x = np.array([r["x"] for r in R])
            y = np.array([r["y"] for r in R])
            dref = np.array([r["dref"] for r in R])
            grp = [r["ev"] for r in R]
            b, se, r2, e, X = ols(x, y)
            nw = nw_se(X, e, grp)
            b2, se2, r22, e2, X2 = ols(np.column_stack([x, dref]), y)
            nw2 = nw_se(X2, e2, grp)
            acs = np.mean([ac1([r["x"] for r in R if r["ev"] == g]) for g in set(grp)])
            print("  %-22s %5d %8.3f %7.2f %7.2f %7.3f %7.2f | %8.3f %7.2f %7.2f" % (
                label, len(R), b[1], b[1] / se[1], b[1] / nw[1], r2, acs, b2[1], b2[1] / nw2[1], b2[2]))
            L = [r for r in R if r["xlag"] is not None]
            if len(L) >= 8:
                xl = np.array([r["xlag"] for r in L])
                yl = np.array([r["y"] for r in L])
                xc = np.array([r["x"] for r in L])
                bc, sec, r2c, ec, Xc = ols(xl, yl)
                nwc = nw_se(Xc, ec, [r["ev"] for r in L])
                iv = float(np.cov(xl, yl)[0, 1] / np.cov(xl, xc)[0, 1])
                extra.append("  %-22s %5d %8.3f %7.2f %7.2f %7.3f | %6.3f   %.3f %.3f" % (
                    label, len(L), bc[1], bc[1] / sec[1], bc[1] / nwc[1], r2c, iv, x.std(), y.std()))
        print("  (slope b: change in centre per 1 USD of x; b = 1 would be the whole gap closed by the next snapshot, 0 none."
              " b|dref and c(dref) are Regression B.)")
        print("  Regression C (y on the PREVIOUS snapshot's x: bounce check) and IV:")
        print("  %-22s %5s %8s %7s %7s %7s | %s" % ("ladder", "n", "slope b", "t(OLS)", "t(NW4)", "R^2", "IV slope (x_{t-1} instruments x_t), sd(x), sd(y)"))
        for line in extra:
            print(line)

    rows = build(False)
    report(rows, "REGRESSION: next-snapshot change in ladder centre on (ref - centre - trailing median basis)")
    print("\nper-event detail (Regression A):")
    for ser in ("KXBRENTD", "KXBRENTW", "KXWTI"):
        for e in sorted({r["ev"] for r in rows.get(ser, [])}):
            R = [r for r in rows[ser] if r["ev"] == e]
            if len(R) < 8:
                print("  %s n=%d (too few)" % (e, len(R)))
                continue
            b, se, r2, ee, X = ols(np.array([r["x"] for r in R]), np.array([r["y"] for r in R]))
            print("  %-28s n=%3d slope %7.3f t(OLS) %6.2f t(NW4) %6.2f R^2 %.3f" % (
                e, len(R), b[1], b[1] / se[1], b[1] / nw_se(X, ee, [0] * len(R))[1], r2))
    report(build(True), "SENSITIVITY: WTI daily pairs touching 17:30-24:00Z of the day dropped (assumed exchange settle 19:30Z, unverified)")

    # How big is the signal relative to the cost of acting on it?
    print("\nscale check:")
    for ser, label in (("KXBRENTD", "Brent daily"), ("KXBRENTW", "Brent weekly"), ("KXWTI", "WTI daily")):
        R = rows.get(ser, [])
        if len(R) >= 8:
            print("  %-12s n %3d  sd(x) %.3f USD/bbl; basis mean %.3f sd %.3f" % (
                label, len(R), np.std([r["x"] for r in R]), np.mean([r["basis"] for r in R]), np.std([r["basis"] for r in R])))
    print("  A digital at the centre moves 0.399 / sigma_T per USD, sigma_T = 89 * 0.30 * sqrt(T): 1 day -> 1.4 USD -> 2.8c per 0.1 USD;"
          " 3 h left -> 0.5 USD -> 8c per 0.1 USD.  Compare with fee ~1.75c + half-spread 1-2c + the 3.5c margin.")


if __name__ == "__main__":
    sys.exit(main())
