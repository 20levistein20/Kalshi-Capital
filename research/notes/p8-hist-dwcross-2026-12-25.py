"""P8 pre-registered study, 2026-12-25: do a WEEKLY and a DAILY ladder on the same underlying agree when they close
on the same instant (so they settle on the same print)?

READ-ONLY on data/ (through engine.panel); no network, no writes except stdout. Nothing under engine/, fund/, config/,
scripts/, tests/ is touched. Run:  python3 -I research/notes/p8-hist-dwcross-2026-12-25.py > research/notes/p8-hist-dwcross-2026-12-25.out.txt

Steps (all fixed before the first run; no variants other than the ones labelled EXTRA):
  1. Pairs: every (daily event, weekly event) on one underlying whose close timestamps differ by <= 300 s, per series
     pair discovered from the data; close-time evidence for series that never pair; settlement prints compared.
  2. For each pair, the hourly horizons k = 1..24 h before close: the frame with the smallest lead >= k hours (inside
     one frame spacing: 1.0 h for candle frames, 0.6 h for recorded 30-minute frames). Both ladders are read at the SAME
     frame ts, so nothing later than the decision time is used. For rungs of identical strike (floor equal to 1e-6)
     the YES mid difference (weekly - daily, cents) and the executable cross
        buy YES of the cheaper ladder at its ask a, buy NO of the dearer ladder at 1 - its YES bid b;
        payoff is exactly 1 either way, so net = b - a - fee(a) - fee(1 - b)   (fee = engine.fees.kalshi_fee, 0.07 p (1-p),
        rounded UP to the cent on the quantity traded; the headline uses ONE contract per leg, so every leg pays >= 1c,
        the 100-lot average fee and a zero-fee gross version are printed next to it as reporting columns)
     is a lock when net > 0. Splits: train = close before 2026-12-01 UTC, test = after. FITTED centres: per ladder and
     frame, least-squares normal-CDF fit P(S > x) = 1 - Phi((x - mu)/sigma) to the rung mids with 0.02 <= mid <= 0.98
     (at least 3 such rungs), difference (mu_W - mu_D)/mean(mu) in basis points. KXWTIW is a bracket ladder: each
     $1 bracket rung is fitted as P(floor-0.005 < S < cap+0.005) (a first draft summed bracket mids into a cumulative
     curve; that sum is biased up by the many dead 1c brackets and was replaced before any result was used).
     Fit quality: rms of the fit residual; fits with rms > 0.05 are counted and also shown screened out (post hoc).
  3. Recorded 30-minute frames (sizes known) of the pairs closing since 2026-12-19: every frame, every identical
     strike, both directions; locks with both displayed sizes > 0; max size = floor(0.5 * min(size)); P&L at that size.
Hours/frames: candle yb/ya are the CLOSING quote of the hour ending at ts (sizes unknown); recorded frames carry sizes.
"""
import sys, os, math, calendar, time, collections, json
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, R)
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
from engine import panel
from engine.fees import kalshi_fee

DATA = os.path.join(R, "data")
TRAIN_END = calendar.timegm((2026, 12, 1, 0, 0, 0))
TOL_CLOSE = 300.0
KS = range(1, 25)


def z(ts):
    return time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(ts))


def fee1(px, q=1):
    return kalshi_fee(px, q)


# ---------------------------------------------------------------------------------------------- events
hist = panel.history_markets(DATA)
EV = {}            # event -> {series, close, und, src, rungs{mid: strike dict}}
for mid, ln in hist.items():
    m = ln["m"]
    e = EV.setdefault(m["event"], {"series": m["series"], "close": m["close"], "und": m.get("und"), "src": "hist", "rungs": {}})
    e["rungs"][mid] = m["strike"]
REC_TS = []
for fr in panel.frames(DATA):
    REC_TS.append(fr["ts"])
    for m in fr["markets"]:
        e = EV.get(m["event"])
        if e is None:
            e = EV[m["event"]] = {"series": m["series"], "close": m["close"], "und": m.get("und"), "src": "rec", "rungs": {}}
        if e["src"] == "rec" and m["id"] not in e["rungs"]:
            e["rungs"][m["id"]] = m.get("strike") or {}
NOW = max(REC_TS)
PR = panel.prints(DATA)

sers = {e["series"] for e in EV.values()}
SPAIRS = []
for w in sorted(s for s in sers if s.endswith("W")):
    d = "KXWTI" if w == "KXWTIW" else w[:-1] + "D"
    if d in sers:
        SPAIRS.append((d, w))

print("=" * 100)
print("P8 daily-vs-weekly cross study; last recorded frame %s; recorded frames %d; history markets %d; events %d" % (z(NOW), len(REC_TS), len(hist), len(EV)))
print("series pairs discovered (daily, weekly):", SPAIRS)
print("weekly series without a daily series:", sorted(s for s in sers if s.endswith("W") and s not in {w for _, w in SPAIRS}))

# ---------------------------------------------------------------------------------------------- step 1
print("\n" + "=" * 100 + "\nSTEP 1  pairs with close within %d s, and the close-time evidence\n" % TOL_CLOSE + "=" * 100)
PAIRS = []          # dicts
rows1 = []
for d, w in SPAIRS:
    de = sorted((e["close"], k) for k, e in EV.items() if e["series"] == d)
    we = sorted((e["close"], k) for k, e in EV.items() if e["series"] == w)
    n_same, gaps, near6h = 0, [], []
    for cw, kw in we:
        best = min(de, key=lambda x: abs(x[0] - cw)) if de else None
        if best is None:
            continue
        gaps.append(best[0] - cw)
        if abs(best[0] - cw) <= TOL_CLOSE:
            n_same += 1
            PAIRS.append({"d": best[1], "w": kw, "ds": d, "ws": w, "close": cw, "und": EV[kw]["und"]})
        elif abs(best[0] - cw) <= 6 * 3600:
            near6h.append((kw, best[1], best[0] - cw))
    rows1.append((d, w, len(de), len(we), n_same, gaps, near6h))
print("%-10s %-10s %6s %7s %7s | weekly->nearest daily close gap: min / median / max hours (absolute)" % ("daily", "weekly", "n_D", "n_W", "pairs"))
for d, w, nd, nw, ns, gaps, near in rows1:
    ag = sorted(abs(g) for g in gaps)
    print("%-10s %-10s %6d %7d %7d | %.2f / %.2f / %.2f" % (d, w, nd, nw, ns, ag[0] / 3600, ag[len(ag) // 2] / 3600, ag[-1] / 3600))
by_und = collections.Counter()
for p in PAIRS:
    by_und[p["ws"]] += 1
print("\nPairs per weekly series (all, incl. not yet closed):", dict(by_und), " total", len(PAIRS))
for p in PAIRS:
    p["closed"] = p["close"] <= NOW and p["w"] in PR and p["d"] in PR
    p["src"] = "hist" if EV[p["w"]]["src"] == "hist" and EV[p["d"]]["src"] == "hist" else "rec"
    p["split"] = "train" if p["close"] < TRAIN_END else "test"
closed = [p for p in PAIRS if p["closed"]]
openp = [p for p in PAIRS if not p["closed"]]
print("closed and printed:", len(closed), " not yet settled (excluded from steps 2-3):", [(q["w"], z(q["close"])) for q in openp])
print("closed pairs per weekly series and source:", dict(collections.Counter((p["ws"], p["src"]) for p in closed)))
print("closed pairs per split:", dict(collections.Counter((p["split"]) for p in closed)))

print("\nEvidence: weekdays of weekly vs daily closes (a weekly's Friday has no daily) and weeklies with a same-day daily whose close differs")
for d, w, nd, nw, ns, gaps, near in rows1:
    wd = collections.Counter(time.strftime("%a", time.gmtime(e["close"])) for k, e in EV.items() if e["series"] == w)
    dd = collections.Counter(time.strftime("%a", time.gmtime(e["close"])) for k, e in EV.items() if e["series"] == d)
    print("  %-10s weekly weekdays %s | %-10s daily weekdays %s" % (w, dict(wd), d, dict(dd)))
    if near:
        mism = [(kw[-12:], dk[-12:], "%+.2fh" % (g / 3600)) for (kw, dk, g) in near]
        print("     weeklies with a daily within 6h but not within 5 min: %d %s" % (len(near), mism[:6]))

print("\nSETTLEMENT PRINT CHECK (pairs within 5 min): equal prints required")
bad = []
for p in closed:
    pv, dv = PR[p["w"]]["v"], PR[p["d"]]["v"]
    p["print_w"], p["print_d"] = pv, dv
    p["print_eq"] = abs(pv - dv) < 1e-9
    if not p["print_eq"]:
        bad.append(p)
print("closed pairs checked: %d; equal prints: %d; DIFFERENT prints: %d" % (len(closed), sum(p["print_eq"] for p in closed), len(bad)))
for p in bad:
    print("  DIFFERENT:", p["w"], PR[p["w"]]["v"], p["d"], PR[p["d"]]["v"], z(p["close"]))
by_series_eq = collections.defaultdict(lambda: [0, 0])
for p in closed:
    by_series_eq[p["ws"]][0] += 1
    by_series_eq[p["ws"]][1] += p["print_eq"]
print("equal/checked by weekly series:", {k: "%d/%d" % (v[1], v[0]) for k, v in by_series_eq.items()})
print("\nSide check (NOT in the pair set): weekly and daily events within 6h of each other but more than 5 min apart, prints compared")
for d, w, nd, nw, ns, gaps, near in rows1:
    for kw, dk, g in near:
        pw, pd = PR.get(kw), PR.get(dk)
        if pw and pd:
            print("  %-22s %-22s close gap %+.2fh prints %s vs %s %s" % (kw, dk, g / 3600, pw["v"], pd["v"], "EQUAL" if abs(pw["v"] - pd["v"]) < 1e-9 else "DIFFERENT"))
print("\nIdentical-strike overlap per closed pair (floor equal to 1e-6, type 'greater'):")


def greater_rungs(event):
    return {round(s["floor"], 6): mid for mid, s in EV[event]["rungs"].items() if s.get("type") == "greater" and s.get("floor") is not None}


for p in closed:
    gw, gd = greater_rungs(p["w"]), greater_rungs(p["d"])
    p["common"] = sorted(set(gw) & set(gd))
    p["gw"], p["gd"] = gw, gd
tab = collections.defaultdict(list)
for p in closed:
    tab[p["ws"]].append(len(p["common"]))
for s, L in tab.items():
    print("  %-10s pairs %2d  pairs with >=1 identical strike %2d  identical strikes per pair: mean %.2f min %d max %d" % (s, len(L), sum(1 for x in L if x), sum(L) / len(L), min(L), max(L)))

# ---------------------------------------------------------------------------------------------- quotes
want = set()
for p in closed:
    for e in (p["w"], p["d"]):
        want.update(EV[e]["rungs"])
Q = collections.defaultdict(dict)     # mid -> ts -> (yb, ya, ybs, yas)
ev_of = {mid: ev for ev, e in EV.items() for mid in e["rungs"]}
need_hist = {mid for mid in want if EV[ev_of[mid]]["src"] == "hist"}
need_rec = want - need_hist
t0 = time.time()
nh = 0
if need_hist:
    for fr in panel.history_frames(DATA):
        nh += 1
        for m in fr["markets"]:
            if m["id"] in need_hist:
                Q[m["id"]][fr["ts"]] = (m.get("yb"), m.get("ya"), m.get("ybs") or 0.0, m.get("yas") or 0.0)
for fr in panel.frames(DATA):
    for m in fr["markets"]:
        if m["id"] in need_rec:
            Q[m["id"]][fr["ts"]] = (m.get("yb"), m.get("ya"), m.get("ybs") or 0.0, m.get("yas") or 0.0)
print("\nquotes loaded: %d candle frames scanned, %d markets with quotes" % (nh, len(Q)))


def ladder_ts(event):
    s = set()
    for mid in EV[event]["rungs"]:
        s.update(Q.get(mid, {}))
    return s


def pick(tsset, close, tol):
    out = {}
    arr = sorted(tsset)
    for k in KS:
        c = [t for t in arr if k - 1e-9 <= (close - t) / 3600.0 < k + tol]
        if c:
            out[k] = max(c)
    return out


def midq(q):
    yb, ya = q[0], q[1]
    if yb is None or ya is None:
        return None
    return (yb + ya) / 2.0


def fit_normal(ivs):
    """ivs: [(lo, hi, mid)] = P(lo < S <= hi) (lo/hi may be -inf/inf). Least squares over rungs with 0.02 <= mid <= 0.98."""
    ivs = [(lo, hi, m) for lo, hi, m in ivs if m is not None and 0.02 <= m <= 0.98]
    if len(ivs) < 3:
        return None
    edges = [e for lo, hi, _ in ivs for e in (lo, hi) if math.isfinite(e)]
    xmin, xmax = min(edges), max(edges)
    span = max(xmax - xmin, 1e-9)
    # start: probability-weighted centre of the interval midpoints (crude), sigma from the span
    cs = [((lo + hi) / 2.0 if math.isfinite(lo) and math.isfinite(hi) else (lo if math.isfinite(lo) else hi)) for lo, hi, _ in ivs]
    mu0 = float(np.mean(cs))
    lo_b = np.array([xmin - 5 * span, math.log(span / 100.0)])
    hi_b = np.array([xmax + 5 * span, math.log(span * 100.0)])
    LO = np.array([i[0] for i in ivs], float)
    HI = np.array([i[1] for i in ivs], float)
    MS = np.array([i[2] for i in ivs], float)

    def res(t):
        sg = math.exp(t[1])
        return (norm.cdf((HI - t[0]) / sg) - norm.cdf((LO - t[0]) / sg)) - MS
    best = None
    for sg0 in (span / 6.0, span / 2.0, span * 2.0):
        x0 = np.clip(np.array([mu0, math.log(max(sg0, 1e-9))]), lo_b + 1e-12, hi_b - 1e-12)
        try:
            r = least_squares(res, x0, bounds=(lo_b, hi_b))
        except Exception:
            continue
        if best is None or r.cost < best.cost:
            best = r
    if best is None:
        return None
    return {"mu": float(best.x[0]), "sigma": math.exp(float(best.x[1])), "rms": float(np.sqrt(np.mean(best.fun ** 2))), "n": len(ivs)}


def ladder_ivs(event, ts):
    """[(lo, hi, mid)] probabilities of the rungs of a ladder at ts. 'greater' rung = P(S > floor); 'between' = P(floor <= S <= cap)
    taken on the cent grid (edges floor-0.005 .. cap+0.005); 'less' = P(S < cap) (edge cap - 0.005)."""
    out = []
    for mid, s in EV[event]["rungs"].items():
        q = Q.get(mid, {}).get(ts)
        if q is None:
            continue
        m = midq(q)
        t = s.get("type")
        if t == "greater":
            out.append((s["floor"], math.inf, m))
        elif t == "between":
            out.append((s["floor"] - 0.005, s["cap"] + 0.005, m))
        elif t == "less":
            out.append((-math.inf, s["cap"] - 0.005, m))
    return out


# ---------------------------------------------------------------------------------------------- step 2
RUNG = []      # one row per (pair, k, identical strike)
FITS = []      # one row per (pair, k)
for p in closed:
    tol = 1.0 if p["src"] == "hist" else 0.6
    both = ladder_ts(p["w"]) & ladder_ts(p["d"])
    p["frames"] = pick(both, p["close"], tol)
    for k, ts in p["frames"].items():
        lead = (p["close"] - ts) / 3600.0
        for K in p["common"]:
            qw, qd = Q[p["gw"][K]].get(ts), Q[p["gd"][K]].get(ts)
            if qw is None or qd is None:
                continue
            row = {"pair": p["w"], "ws": p["ws"], "src": p["src"], "split": p["split"], "k": k, "lead": lead, "K": K,
                   "mid": None, "dirs": []}
            mw, md = midq(qw), midq(qd)
            if mw is not None and md is not None:
                row["mid"] = (mw - md) * 100.0
                row["mw"], row["md"] = mw, md
            for name, a, b in (("buyW_YES+D_NO", qw[1], qd[0]), ("buyD_YES+W_NO", qd[1], qw[0])):
                if a is None or b is None:
                    continue
                gross = round(b - a, 6)
                net1 = round(gross - fee1(a) - fee1(1 - b), 6)
                net100 = round(gross - (fee1(a, 100) + fee1(1 - b, 100)) / 100.0, 6)
                row["dirs"].append({"dir": name, "a": a, "b": b, "gross": gross, "net1": net1, "net100": net100})
            RUNG.append(row)
        fw, fd = fit_normal(ladder_ivs(p["w"], ts)), fit_normal(ladder_ivs(p["d"], ts))
        FITS.append({"pair": p["w"], "ws": p["ws"], "src": p["src"], "split": p["split"], "k": k, "lead": lead, "fw": fw, "fd": fd,
                     "bps": ((fw["mu"] - fd["mu"]) / ((fw["mu"] + fd["mu"]) / 2.0) * 1e4) if fw and fd else None,
                     "good": bool(fw and fd and fw["rms"] <= 0.05 and fd["rms"] <= 0.05)})


def desc(v):
    v = np.array([x for x in v if x is not None], float)
    if len(v) == 0:
        return "n=0"
    return "n=%d mean %+.3f sd %.3f p5 %+.3f median %+.3f p95 %+.3f" % (len(v), v.mean(), v.std(ddof=1) if len(v) > 1 else float("nan"), np.percentile(v, 5), np.median(v), np.percentile(v, 95))


GROUPS = collections.OrderedDict()
GROUPS["train (candles, close < 12-01)"] = lambda r: r["split"] == "train"
GROUPS["test, candles (close >= 12-01, < 12-19)"] = lambda r: r["split"] == "test" and r["src"] == "hist"
GROUPS["test, recorded frames (close >= 12-19)"] = lambda r: r["src"] == "rec"
GROUPS["test total"] = lambda r: r["split"] == "test"
GROUPS["ALL"] = lambda r: True

print("\n" + "=" * 100 + "\nCOVERAGE per closed pair (candles exist only for closes from 2026-10-29; recorded frames from 2026-12-19)\n" + "=" * 100)
print("%-26s %-5s %-5s %7s %7s %9s %7s %8s %10s" % ("weekly event", "src", "split", "ident.K", "frames", "rows(K,h)", "fits ok", "good fit", "print eq"))
for p in closed:
    nrow = sum(1 for r in RUNG if r["pair"] == p["w"])
    nf = [f for f in FITS if f["pair"] == p["w"]]
    print("%-26s %-5s %-5s %7d %7d %9d %7d %8d %10s" % (p["w"], p["src"], p["split"], len(p["common"]), len(p["frames"]), nrow, sum(1 for f in nf if f["bps"] is not None), sum(1 for f in nf if f["good"]), p["print_eq"]))
print("pairs with at least one hourly frame (both ladders quoted):", sum(1 for p in closed if p["frames"]), "of", len(closed),
      "| by weekly series:", dict(collections.Counter(p["ws"] for p in closed if p["frames"])))

print("\n" + "=" * 100 + "\nSTEP 2a  identical-strike rungs: YES mid difference (weekly - daily, cents) and executable locks\n" + "=" * 100)
print("closed pairs %d; pairs with >=1 identical-strike row: %d; rung-hour rows: %d" % (len(closed), len({r['pair'] for r in RUNG}), len(RUNG)))
print("pairs with rows by weekly series:", dict(collections.Counter(s for s in [r['ws'] for r in {r['pair']: r for r in RUNG}.values()])))


def report_rungs(rows, label):
    mids = [r["mid"] for r in rows if r["mid"] is not None]
    ev = [r for r in rows if r["dirs"]]
    L1 = [r for r in ev if any(d["net1"] > 0 for d in r["dirs"])]
    L100 = [r for r in ev if any(d["net100"] > 0 for d in r["dirs"])]
    G = [r for r in ev if any(d["gross"] > 0 for d in r["dirs"])]
    print("  %-38s rung-hours %5d | mid diff cents: %s" % (label, len(rows), desc(mids)))
    print("  %-38s evaluable %5d | gross>0 %d (%.2f%%) | lock, 1-lot fees %d (%.2f%%) | lock, 100-lot avg fee %d (%.2f%%) | 1-lot locks / all rung-hours %.2f%%" % (
        "", len(ev), len(G), 100.0 * len(G) / max(1, len(ev)), len(L1), 100.0 * len(L1) / max(1, len(ev)),
        len(L100), 100.0 * len(L100) / max(1, len(ev)), 100.0 * len(L1) / max(1, len(rows))))
    return L1, L100, G


LOCKS = []
for gname, f in GROUPS.items():
    rows = [r for r in RUNG if f(r)]
    npairs = len([p for p in closed if f({'split': p['split'], 'src': p['src']})])
    print("\n%s: closed pairs %d, pairs with identical-strike rows %d" % (gname, npairs, len({r['pair'] for r in rows})))
    L1, L100, G = report_rungs(rows, "all identical-strike rungs")
    if gname == "ALL":
        LOCKS = L1
evr = [r for r in RUNG if r["dirs"]]
best_g = [max(d["gross"] for d in r["dirs"]) * 100.0 for r in evr]
print("\nBest-direction GROSS edge b - a per evaluable rung-hour, cents (negative = the books are not crossed): max %.2f, p95 %.2f, median %.2f; count >= 1c: %d, >= 2c: %d, >= 3c: %d of %d" % (
    max(best_g), np.percentile(best_g, 95), np.median(best_g), sum(g >= 0.999 for g in best_g), sum(g >= 1.999 for g in best_g), sum(g >= 2.999 for g in best_g), len(best_g)))
print("minimum round-trip fee for one contract per leg is 2c (1c per leg after rounding up); ~3.5c per contract at p=0.5 on 100 lots: a lock needs a gross cross of at least that.")
print("\nBy weekly series (ALL):")
for s in sorted({r["ws"] for r in RUNG}):
    rows = [r for r in RUNG if r["ws"] == s]
    report_rungs(rows, s + " (pairs %d)" % len({r['pair'] for r in rows}))
print("\nBy weekly series and split (mid difference, cents):")
for s in sorted({r["ws"] for r in RUNG}):
    for sp in ("train", "test"):
        rows = [r for r in RUNG if r["ws"] == s and r["split"] == sp]
        if rows:
            print("  %-10s %-5s pairs %2d %s" % (s, sp, len({r['pair'] for r in rows}), desc([r["mid"] for r in rows])))

print("\nEXTRA (not pre-registered; the all-rung statistic is dominated by saturated 0.01/0.99 rungs): mid difference on rungs where both mids lie in [0.05, 0.95]:")
for gname, f in GROUPS.items():
    rows = [r for r in RUNG if f(r) and r["mid"] is not None and 0.05 <= r["mw"] <= 0.95 and 0.05 <= r["md"] <= 0.95]
    print("   %-40s %s | pairs %d" % (gname, desc([r["mid"] for r in rows]), len({r['pair'] for r in rows})))
print("\nLocks (net > 0 after 1-lot taker fees, any direction), every one: count", len(LOCKS))
for r in LOCKS:
    for d in r["dirs"]:
        if d["net1"] > 0:
            print("  %-26s k=%2dh lead %.2f K=%s %s a=%.2f b=%.2f gross %+.2fc net1 %+.2fc net100 %+.2fc [%s %s]" % (r["pair"], r["k"], r["lead"], r["K"], d["dir"], d["a"], d["b"], d["gross"] * 100, d["net1"] * 100, d["net100"] * 100, r["split"], r["src"]))
print("\nLock counts by horizon k (hours before close) over evaluable rungs: evaluable / lock 1-lot / lock 100-lot / gross>0 (zero fee)")
for k in KS:
    rows = [r for r in RUNG if r["k"] == k and r["dirs"]]
    print("  k=%2d: %5d %4d %4d %4d" % (k, len(rows), sum(any(d["net1"] > 0 for d in r["dirs"]) for r in rows), sum(any(d["net100"] > 0 for d in r["dirs"]) for r in rows), sum(any(d["gross"] > 0 for d in r["dirs"]) for r in rows)))
byp = collections.defaultdict(lambda: [0, 0, 0, 0])
for r in RUNG:
    if r["dirs"]:
        c = byp[(r["pair"], z(EV[r["pair"]]["close"])[:10])]
        c[0] += 1
        c[1] += any(d["net1"] > 0 for d in r["dirs"])
        c[2] += any(d["net100"] > 0 for d in r["dirs"])
        c[3] += any(d["gross"] > 0 for d in r["dirs"])
print("\nLock counts per pair-day (only days with any gross>0 / lock shown): evaluable / lock1 / lock100 / gross")
shown = 0
for (pr, day), c in sorted(byp.items(), key=lambda x: x[0][1]):
    if c[1] or c[2] or c[3]:
        print("  %-26s %s evaluable %3d lock1 %d lock100 %d gross %d" % (pr, day, c[0], c[1], c[2], c[3]))
        shown += 1
print("  (%d of %d pair-days shown)" % (shown, len(byp)))
print("Pair-days with a 1-lot lock:", sum(1 for c in byp.values() if c[1]), "of", len(byp), "| total 1-lot lock rung-hours:", len(LOCKS))

# ---- fitted centres
print("\n" + "=" * 100 + "\nSTEP 2b  fitted centres (normal-CDF fit of rung mids), weekly - daily, basis points of the level\n" + "=" * 100)
print("fit rows (pair, hour):", len(FITS), " both fits ok:", sum(1 for f in FITS if f["bps"] is not None))
print("fit missing (fewer than 3 rungs with mid in [0.02,0.98] or no convergence): weekly", sum(1 for f in FITS if f["fw"] is None), "daily", sum(1 for f in FITS if f["fd"] is None))
for gname, f in GROUPS.items():
    rows = [r for r in FITS if f(r)]
    print("  %-40s pairs %2d | bps diff: %s" % (gname, len({r['pair'] for r in rows if r['bps'] is not None}), desc([r["bps"] for r in rows])))
print("poor fits (rms > 0.05 in either ladder) among both-fit rows:", sum(1 for f in FITS if f["bps"] is not None and not f["good"]))
for gname, f in GROUPS.items():
    rows = [r for r in FITS if f(r) and r["good"]]
    print("  SCREENED (post hoc: both fit rms <= 0.05) %-34s pairs %2d | bps diff: %s | mean|diff| %s" % (gname, len({r['pair'] for r in rows}), desc([r["bps"] for r in rows]), ("%.2f" % np.mean([abs(r["bps"]) for r in rows])) if rows else "n/a"))
print("\nBy weekly series, bps:")
for s in sorted({r["ws"] for r in FITS}):
    rows = [r for r in FITS if r["ws"] == s]
    print("  %-10s pairs %2d | %s" % (s, len({r['pair'] for r in rows if r['bps'] is not None}), desc([r["bps"] for r in rows])))
    for sp in ("train", "test"):
        rr = [r for r in rows if r["split"] == sp]
        if rr:
            print("      %-5s %s" % (sp, desc([r["bps"] for r in rr])))
print("\nBy horizon (ALL), bps:")
for k in KS:
    v = np.array([r["bps"] for r in FITS if r["k"] == k and r["bps"] is not None], float)
    if len(v):
        print("  k=%2d n=%3d mean %+7.2f sd %7.2f median %+7.2f mean|diff| %6.2f" % (k, len(v), v.mean(), v.std(ddof=1) if len(v) > 1 else float('nan'), np.median(v), np.abs(v).mean()))
print("\nScale reference: median fitted sigma in bps of level, by weekly series:")
for s in sorted({r["ws"] for r in FITS}):
    sw = [r["fw"]["sigma"] / r["fw"]["mu"] * 1e4 for r in FITS if r["ws"] == s and r["fw"]]
    sd = [r["fd"]["sigma"] / r["fd"]["mu"] * 1e4 for r in FITS if r["ws"] == s and r["fd"]]
    print("  %-10s weekly ladder %.1f bps (n=%d)  daily ladder %.1f bps (n=%d)" % (s, np.median(sw) if sw else float('nan'), len(sw), np.median(sd) if sd else float('nan'), len(sd)))
print("\nPer pair (ws, weekly event, split, source): n fits, mean bps, mean |bps|")
pp = collections.defaultdict(list)
for r in FITS:
    if r["bps"] is not None:
        pp[(r["ws"], r["pair"], r["split"], r["src"])].append(r["bps"])
for key, v in sorted(pp.items(), key=lambda x: (x[0][0], EV[x[0][1]]["close"])):
    print("  %-10s %-26s %-5s %-4s n=%2d mean %+7.2f median %+7.2f mean|.| %6.2f" % (key[0], key[1], key[2], key[3], len(v), np.mean(v), np.median(v), np.mean(np.abs(v))))

# ---------------------------------------------------------------------------------------------- step 3
print("\n" + "=" * 100 + "\nSTEP 3  recorded 30-minute frames with sizes (pairs closing since 2026-12-19)\n" + "=" * 100)
recp = [p for p in closed if p["src"] == "rec"]
for p in recp:
    print("  recorded pair %-26s close %s identical strikes %d prints equal %s" % (p["w"], z(p["close"]), len(p["common"]), p["print_eq"]))
n_frames = n_eval = n_gross = n_lock1 = n_lock_sized = n_gross_sized = 0
allrec = []
for p in recp:
    for ts in sorted(ladder_ts(p["w"]) & ladder_ts(p["d"])):
        if ts > p["close"]:
            continue
        n_frames += 1
        for K in p["common"]:
            qw, qd = Q[p["gw"][K]].get(ts), Q[p["gd"][K]].get(ts)
            if qw is None or qd is None:
                continue
            for name, a, b, sa, sb in (("buyW_YES+D_NO", qw[1], qd[0], qw[3], qd[2]), ("buyD_YES+W_NO", qd[1], qw[0], qd[3], qw[2])):
                if a is None or b is None:
                    continue
                n_eval += 1
                gross = round(b - a, 6)
                net1 = round(gross - fee1(a) - fee1(1 - b), 6)
                size = int(math.floor(0.5 * min(sa, sb)))
                pnl = None
                if size > 0:
                    pnl = round(size * gross - kalshi_fee(a, size) - kalshi_fee(1 - b, size), 2)
                if gross > 0:
                    n_gross += 1
                    n_gross_sized += (sa > 0 and sb > 0)
                if net1 > 0:
                    n_lock1 += 1
                    n_lock_sized += (sa > 0 and sb > 0)
                if gross > 0 or net1 > 0:
                    allrec.append((p["w"], z(ts), (p["close"] - ts) / 3600.0, K, name, a, b, sa, sb, gross, net1, size, pnl))
print("frames (both ladders present, ts <= close):", n_frames, "| evaluable identical-strike rung-direction-frames (ask and bid present):", n_eval)
print("gross>0 (b > a, before fees):", n_gross, "| of which both displayed sizes > 0:", n_gross_sized)
print("locks net of 1-lot taker fees > 0:", n_lock1, "| of which both displayed sizes > 0:", n_lock_sized)
for row in allrec:
    print("  %-26s %s lead %5.2fh K=%s %s a=%.2f b=%.2f sizes(ask %.1f, bid %.1f) gross %+.2fc net1 %+.2fc size50%%=%d P&L@size=%s" % (row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9] * 100, row[10] * 100, row[11], row[12]))
mx = [r for r in allrec if r[12] is not None and r[12] > 0]
print("opportunity-frames with positive net P&L at the 50%% size: %d; max size %s; max single-frame P&L $%s; sum over frames (double-counts persistent quotes) $%.2f" % (
    len(mx), max([r[11] for r in mx], default=0), max([r[12] for r in mx], default=0), sum(r[12] for r in mx)))
print("\nRecorded pairs with no identical strike have nothing to lock on exact strikes; their fitted-centre difference (STEP 2b) is the only comparison.")
print("\nDONE. Look-ahead: quotes used are the frame at ts only; prints were used only for the equality check of step 1.")
