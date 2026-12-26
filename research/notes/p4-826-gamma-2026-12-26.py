#!/usr/bin/env python3
"""OVERREACT-826 (desk P4): score the PRE-REGISTERED model  (y - c) = -gamma (c - A) + e  on every event-day now scoreable
(paper money; read-only; no look-ahead; run from anywhere:  python3 -I -W ignore research/notes/p4-826-gamma-2026-12-26.py).

PRE-DECLARATION (fixed before any y - c, gamma or print-vs-centre number was computed or looked at; only frame coverage and
strike grids were inspected)
--------------------------------------------------------------------------------------------------------------------
Unit        one event-day = one KXAAAGASD (gas) or KXDIESELD (diesel) event; D and the diesel twin are never pooled.
y           exact AAA print of the event's date (engine.panel.prints, 4 decimals; = aaa_exact_prints.csv, asserted equal).
A           exact AAA print of the previous calendar day (known to the market on the day before the decision).
c           closing centre of the day-ahead ladder in the DECISION FRAME = the last frame with ts <= close - 30 min (close =
            04:59Z, so the cut-off is 04:29Z), taken separately from two sources:
              recorded  panel.frames (30-min frames, real bid/ask with sizes), events closing 2026-12-20 onward;
              history   panel.history_frames (Kalshi hourly candles; each frame carries the CLOSING best bid/ask of its hour,
                        one quote an hour, sizes 0, no perps; the frame ts is the END of the hour, so the decision frame is the
                        last hourly frame ts <= 04:29Z, i.e. the 04:00Z frame holding the 03:00-04:00 closing quotes).
            Pooled = the recorded decision frame where the event has recorded frames, else the history one (the event sets
            do not overlap; the script prints the overlap count).
c rule      (fixed): a rung is TWO-SIDED if it has both a yes bid and a yes ask and ask - bid <= 5c; its mid = (yb+ya)/2.
            ONE-SIDED rungs (a bid or an ask missing) and spreads > 5c are DROPPED, never imputed (the A1 imputation of
            PASSTHROUGH-414 is NOT used).  Take the two-sided rungs sorted by strike; the first ADJACENT pair (k1,m1),(k2,m2)
            with k2 - k1 <= 0.011 (two native 0.5c steps: both series list 0.5c strikes, diesel included) and m1 > 0.5 >= m2
            gives c = k1 + (k2 - k1)(m1 - 0.5)/(m1 - m2) (linear interpolation of P(print > K) = 0.5).  Fewer than 2 two-sided
            rungs, or no bracketing pair, = the event is DROPPED (reason counted).  The decision frame itself must carry the
            bracket (no search for an earlier frame in the primary).  No minimum of 3 rungs in the primary.
Estimator   x = c - A and z = y - c in cents; primary = OLS THROUGH THE ORIGIN, gamma_hat = -sum(x z)/sum(x x) (the model has
            no intercept).  SE = delete-one JACKKNIFE (cluster = event-day; one event per day, so delete-one = cluster).
Verdict     literal OVERREACT-826 rule: KILL if |gamma_hat| < 0.10 and SE <= 0.10; SUPPORT-OVER if gamma_hat - 1.645 SE > 0.05;
            SUPPORT-UNDER if gamma_hat + 1.645 SE < -0.05; INCONCLUSIVE otherwise.  The registration needs n >= 14 for any
            verdict (and a later date for a KILL); the rule is applied to whatever n there is and that is stated.
            Headline = pooled gas.  Diesel = separate secondary series.  Triggered subset (|c - A| >= 0.8c) shown, NOT in verdict.
MDE         2.486 x SE (one-sided 5%, 80% power) -- the registration's own formula.
Perp split  event-day is CLOSED if the wholesale perp (gas: KXRBOBFUTURE, diesel: KXDIESELFUTURE) was shut at the decision
            time.  Source: data/cache/perp_candles.json, whose candle ts is the period END and which has NO candle while a perp
            is shut (engine/perptape.py): open iff a candle with ts == ceil_to_hour(decision ts) exists, used only where the
            file covers the decision time (first candle ts <= T <= the file's own ts).  Before that (the file starts
            2026-12-10 16:00Z for RBOB/diesel) the WEEKDAY CALENDAR: closed iff the event date (decision at ~04Z on that
            date) is a Saturday or Sunday, or 2026-12-25.  The script prints how many events each source labelled and how
            often the calendar disagrees with the candles where both exist.  perp_bars.json (30 days) is not used.
AR(1)       the AR of research/notes/p4-print-forecast-2026-12-26: AR order 1 on the daily print change, OLS with intercept,
            but fitted by EXPANDING window on all changes whose target day <= D-1 (at least 30 pairs) instead of its 50% split;
            forecast of y(D) = A + a + b (A - print(D-2)).  Compared with the ladder centre on the common set of events.
Sensitivity variants of c / estimator (each is a fit and is counted in `tried`; none changes the headline):
  V1 carry-back   if the decision frame has no bracket, use the latest earlier frame of the same source within 3 h of it that has;
  V2 min3         the decision frame must hold >= 3 two-sided rungs;
  V3 fresh        the decision frame must be within 3 h of the 04:29Z cut-off (frame ts >= close - 30 min - 3 h);
  V4 intercept    OLS with an intercept (slope = -gamma; the registered scorer's second estimator).
AMENDMENT (added after the first run, descriptive only, changes no fit, SE or verdict, not counted in `tried`): every fit line also
            prints "noise-floor gamma" = sum(z^2)/sum(x^2), the gamma that centre noise ALONE would produce.  Reason: c enters both
            z = y - c and x = c - A, so independent noise u in c (y = c - u) gives cov(z, x) = -var(u) and a POSITIVE gamma_hat of
            about var(u)/var(x) (it mimics an overreaction; the registration said noise "attenuates" gamma_hat, which is the wrong
            sign for this regression).  It is an upper reference: it treats the whole ladder error as noise independent of y - A.
Everything printed below is computed by this script; `tried` counts every gamma fit the script makes.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import json
import math
import pathlib
import re
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
UTC = dt.timezone.utc
MONS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
MON = {m: i for i, m in enumerate(MONS, 1)}
SERIES = {"KXAAAGASD": ("gas", "KXRBOBFUTURE"), "KXDIESELD": ("diesel", "KXDIESELFUTURE")}
CUT_S = 1800
GAP = 0.011 + 1e-9
SPREAD = 0.05 + 1e-9
TRIG = 0.8 - 1e-9          # cents
TRIED = [0]
Z90 = 1.645


def ev_date(ev):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)$", ev)
    return dt.date(2000 + int(m[1]), MON[m[2]], int(m[3]))


def ev_id(series, d):
    return f"K:{series}-{d.strftime('%y')}{MONS[d.month - 1]}{d.day:02d}"


def hdr(s):
    print("\n" + "=" * 110 + "\n" + s + "\n" + "=" * 110)


def hhmm(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%MZ")


# ------------------------------------------------------------------------------------------------ prints
P = panel.prints(DATA)
csvrows = {r["date"]: r for r in csv.DictReader(open(ROOT / "research/notes/p4-aaa-exact-prints-2026-12-26/aaa_exact_prints.csv"))}
PR = {}
for s in SERIES:
    PR[s] = {}
    for k, v in P.items():
        if v.get("series") == s:
            PR[s][ev_date(k)] = float(v["v"])
    col = "gas" if s == "KXAAAGASD" else "diesel"
    bad = [d for d, x in PR[s].items() if d.isoformat() in csvrows and abs(float(csvrows[d.isoformat()][col]) - x) > 1e-9]
    assert not bad, (s, bad)
    ds_ = sorted(PR[s])
    assert all((b - a).days == 1 for a, b in zip(ds_, ds_[1:])), "prints not contiguous"

# ------------------------------------------------------------------------------------------------ frames
FR = {s: {"rec": collections.defaultdict(dict), "his": collections.defaultdict(dict)} for s in SERIES}
CLOSE = {}


def absorb(f, tag):
    for m in f["markets"]:
        s = m.get("series")
        if s not in SERIES:
            continue
        st = (m.get("strike") or {}).get("floor")
        if st is None:
            continue
        ev = m["event"]
        CLOSE[ev] = m["close"]
        FR[s][tag][ev].setdefault(f["ts"], {})[round(st, 4)] = (m.get("yb"), m.get("ya"))


for f in panel.history_frames(DATA):
    absorb(f, "his")
for f in panel.frames(DATA):
    absorb(f, "rec")
FRAMES = {s: {tag: {e: sorted(d.items()) for e, d in FR[s][tag].items()} for tag in ("rec", "his")} for s in SERIES}


def two_sided(rungs):
    out = []
    for k, (yb, ya) in sorted(rungs.items()):
        if yb is None or ya is None or ya - yb > SPREAD:
            continue
        out.append((k, 0.5 * (yb + ya)))
    return out


def crossing(pts):
    for (k1, m1), (k2, m2) in zip(pts, pts[1:]):
        if k2 - k1 <= GAP and m1 > 0.5 >= m2:
            return k1 + (k2 - k1) * (m1 - 0.5) / (m1 - m2)
    return None


def decide(series, ev, tag, variant="primary"):
    """-> (c, frame_ts, n_two_sided, reason). reason is None when c exists."""
    fl = FRAMES[series][tag].get(ev)
    if not fl:
        return None, None, 0, "no_frames_in_source"
    cut = CLOSE[ev] - CUT_S
    idx = [i for i, (t, _) in enumerate(fl) if t <= cut]
    if not idx:
        return None, None, 0, "no_frame_before_cutoff"
    i0 = idx[-1]
    t0, r0 = fl[i0]
    if variant == "fresh" and t0 < cut - 3 * 3600:
        return None, t0, 0, "decision_frame_older_than_3h"
    pts = two_sided(r0)
    c = crossing(pts) if len(pts) >= 2 else None
    if variant == "min3" and len(pts) < 3:
        return None, t0, len(pts), "lt3_two_sided"
    if c is not None:
        return c, t0, len(pts), None
    reason = "lt2_two_sided" if len(pts) < 2 else "no_bracket_of_0.5"
    if variant == "carryback":
        j = i0 - 1
        while j >= 0 and fl[j][0] >= t0 - 3 * 3600:
            p2 = two_sided(fl[j][1])
            c2 = crossing(p2) if len(p2) >= 2 else None
            if c2 is not None:
                return c2, fl[j][0], len(p2), None
            j -= 1
        reason += "+no_carry_back_within_3h"
    return None, t0, len(pts), reason


# ------------------------------------------------------------------------------------------------ perp open / closed
PC = json.load(open(DATA / "cache" / "perp_candles.json"))
PC_TS = float(PC["ts"])


def perp_state(series, d, T):
    """-> (state, source, calendar's state)."""
    cal = "closed" if (d.weekday() >= 5 or d == dt.date(2026, 12, 25)) else "open"
    rows = PC["candles"].get(SERIES[series][1]) or []
    have = {r[0] for r in rows}
    if rows and rows[0][0] <= T <= PC_TS:
        h = math.ceil(T / 3600.0) * 3600.0
        return ("open" if h in have else "closed"), "candles", cal
    return cal, "calendar", cal


# ------------------------------------------------------------------------------------------------ statistics
def fit0(x, z):
    sxx = float(x @ x)
    return float("nan") if sxx <= 0 else -float(x @ z) / sxx


def fit1(x, z):
    xc = x - x.mean()
    sxx = float(xc @ xc)
    return float("nan") if sxx <= 0 else -float(xc @ (z - z.mean())) / sxx


def jack(fn, x, z):
    n = len(x)
    g = fn(x, z)
    if n < 4:
        return g, float("nan")
    loo = np.array([fn(np.delete(x, i), np.delete(z, i)) for i in range(n)])
    if np.isnan(loo).any():
        return g, float("nan")
    return g, math.sqrt((n - 1) / n * float(((loo - loo.mean()) ** 2).sum()))


def classical0(x, z, g):
    n = len(x)
    if n < 3:
        return float("nan")
    res = z + g * x
    return math.sqrt(float(res @ res) / (n - 1) / float(x @ x))


def verdict(g, se):
    if not (se == se) or not (g == g):
        return "NOT COMPUTABLE"
    if abs(g) < 0.10 and se <= 0.10:
        return "KILL"
    if g - Z90 * se > 0.05:
        return "SUPPORT-OVER"
    if g + Z90 * se < -0.05:
        return "SUPPORT-UNDER"
    return "INCONCLUSIVE"


def fmt(v, d=3):
    return "nan" if v != v else f"{v:.{d}f}"


def run_fit(label, rows, est="origin", verdict_on=True):
    """rows: list of dict(c, A, y). Returns (n, gamma, se_jack)."""
    n = len(rows)
    if n < 3:
        print(f"  {label:<46} n={n:<3} (too few to fit)")
        return n, float("nan"), float("nan")
    TRIED[0] += 1
    x = np.array([(r["c"] - r["A"]) * 100 for r in rows])
    z = np.array([(r["y"] - r["c"]) * 100 for r in rows])
    fn = fit0 if est == "origin" else fit1
    g, se = jack(fn, x, z)
    cs = classical0(x, z, g) if est == "origin" else float("nan")
    tail = f"  MDE {fmt(2.486 * se)}  rule: {verdict(g, se)}" if verdict_on else ""
    t = g / se if (se == se and se > 0) else float("nan")
    nf = float(z @ z) / float(x @ x) if est == "origin" else float("nan")
    print(f"  {label:<46} n={n:<3} gamma_hat {fmt(g):>7}  jackknife SE {fmt(se):>6}  (classical SE {fmt(cs)})  "
          f"t {fmt(t, 2)}  g-1.645SE {fmt(g - Z90 * se):>7}  g+1.645SE {fmt(g + Z90 * se):>7}  noise-floor gamma {fmt(nf)}{tail}")
    return n, g, se


# ------------------------------------------------------------------------------------------------ AR(1) of the 12-26 note
def ar_forecast_table(series):
    ds = sorted(PR[series])
    v = np.array([PR[series][d] for d in ds])
    ch = 100 * np.diff(v)                   # ch[j] = change INTO day ds[j+1]
    out = {}
    for i in range(2, len(ds)):             # forecast y(ds[i]) from prints up to ds[i-1]
        js = list(range(1, i - 1))          # pairs (ch[j-1] -> ch[j]) whose target day ds[j+1] <= ds[i-1]
        if len(js) < 30:
            continue
        X = np.array([[1.0, ch[j - 1]] for j in js])
        Y = np.array([ch[j] for j in js])
        beta = np.linalg.lstsq(X, Y, rcond=None)[0]
        pred_ch = beta[0] + beta[1] * ch[i - 2]       # ch[i-2] = v[i-1] - v[i-2]
        out[ds[i]] = float(v[i - 1] + pred_ch / 100.0)
    return out


# ------------------------------------------------------------------------------------------------ main
print("OVERREACT-826 gamma score (paper money; read-only; no look-ahead).  Model: (y - c) = -gamma (c - A) + e; x = c - A, z = y - c in cents.")
print("gamma > 0 = the drift away from the last print is an OVERREACTION (print lands between A and c); gamma < 0 = UNDER-reaction.")
print("Rule text: see the docstring of this script (fixed before any y - c was computed).")
t_rec0 = min(t for s in SERIES for e in FRAMES[s]["rec"] for t, _ in FRAMES[s]["rec"][e])
print(f"data: {sum(len(PR[s]) for s in PR)} exact prints; perp_candles.json file ts {hhmm(PC_TS)}; first recorded frame with an AAA/diesel D rung {hhmm(t_rec0)}")

for series, (name, perp) in SERIES.items():
    hdr(f"SERIES {series} ({name}); wholesale perp for the open/closed split: {perp}")
    ds = sorted(PR[series])
    seen = {e for tag in ("rec", "his") for e in FRAMES[series][tag]}
    print(f"events with a print: {len(ds)} ({ds[0]} .. {ds[-1]}); events seen in any frame: {len(seen)}; "
          f"recorded events {len(FRAMES[series]['rec'])}, history events {len(FRAMES[series]['his'])}, "
          f"in both {len(set(FRAMES[series]['rec']) & set(FRAMES[series]['his']))}")
    no_print = sorted(e for e in seen if ev_date(e) not in PR[series])
    print(f"events with frames but no print yet (cannot be scored): {[e.split('-')[-1] for e in no_print]}")
    ar = ar_forecast_table(series)

    def build(variant):
        rows, drops = [], collections.Counter()
        for d in ds:
            e = ev_id(series, d)
            tag = "rec" if e in FRAMES[series]["rec"] else "his"
            c, t, n2, why = decide(series, e, tag, variant)
            if c is None:
                drops[(tag if e in FRAMES[series][tag] else "none", why)] += 1
                continue
            A = PR[series].get(d - dt.timedelta(days=1))
            if A is None:
                drops[(tag, "no_previous_print")] += 1
                continue
            st, ssrc, cal = perp_state(series, d, t)
            rows.append(dict(d=d, e=e, tag=tag, c=c, A=A, y=PR[series][d], t=t, n2=n2, perp=st, psrc=ssrc, cal=cal,
                             lead=(CLOSE[e] - t) / 60.0))
        return rows, drops

    rows, drops = build("primary")
    # ---- coverage
    print(f"\nCOVERAGE / DROPS (primary rule): why each of the {len(ds)} priced events is or is not scored")
    n_rec = sum(1 for r in rows if r["tag"] == "rec")
    print(f"  scored events: {len(rows)}  (recorded decision frame {n_rec}, history decision frame {len(rows) - n_rec})")
    for (tag, why), k in sorted(drops.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        print(f"  dropped {k:>3}  source={tag:<4} reason={why}")
    print(f"  check: scored {len(rows)} + dropped {sum(drops.values())} = {len(rows) + sum(drops.values())} of {len(ds)} events with prints")
    for tag, lab in (("rec", "recorded"), ("his", "history")):
        sub = [r for r in rows if r["tag"] == tag]
        if sub:
            L = [r["lead"] for r in sub]
            N2 = [r["n2"] for r in sub]
            print(f"  {lab}: decision-frame minutes before close: min {min(L):.0f} median {np.median(L):.0f} max {max(L):.0f}; "
                  f"two-sided rungs in it: min {min(N2)} median {np.median(N2):.0f} max {max(N2)}; "
                  f"decision frames more than 3 h before the cut-off: {sum(1 for r in sub if r['lead'] > 30 + 180)}")
    # ---- per-event table
    print("\nPER-EVENT (cents; c-A = drift from last print, y-c = ladder error, y-A = naive error, AR1err = y minus the AR(1) forecast; perp = wholesale perp at the decision time)")
    print("  date        dow src  perp(src)    lead_min n2  c        A        y        c-A     y-c     y-A    AR1err")
    for r in rows:
        ar_e = (r["y"] - ar[r["d"]]) * 100 if r["d"] in ar else float("nan")
        print(f"  {r['d']}  {r['d'].strftime('%a')} {r['tag']}  {r['perp']:<6}({r['psrc'][:3]}) {r['lead']:>7.0f} {r['n2']:>3}  "
              f"{r['c']:.4f}  {r['A']:.4f}  {r['y']:.4f}  {(r['c'] - r['A']) * 100:+6.2f}  {(r['y'] - r['c']) * 100:+6.2f}  {(r['y'] - r['A']) * 100:+6.2f}  {fmt(ar_e, 2):>6}")
    # ---- primary fits
    print("\nPRIMARY MODEL (through the origin, jackknife SE) -- verdict rule applied literally")
    sets = {"pooled": rows, "recorded-only": [r for r in rows if r["tag"] == "rec"], "history-only": [r for r in rows if r["tag"] == "his"]}
    res = {}
    for k, v in sets.items():
        res[k] = run_fit(f"{name} {k}", v)
    n, g, se = res["pooled"]
    print(f"  HEADLINE {name} pooled: n={n} gamma_hat={fmt(g)} jackknife SE={fmt(se)}  literal rule -> {verdict(g, se)}; "
          f"MDE (2.486 SE) = {fmt(2.486 * se)}; registration needs n >= 14: {'met' if n >= 14 else 'NOT met'}.")
    print("  (the registration's own dates: KILL/SUPPORT only at n >= 14, KILL on 2027-01-19 if still inconclusive; this scoring does not move a status.)")
    # ---- triggered subset
    print("\nTRIGGERED SUBSET |c - A| >= 0.8c (shown, NOT used for the verdict)")
    for k, v in sets.items():
        tr = [r for r in v if abs(r["c"] - r["A"]) * 100 >= TRIG]
        run_fit(f"{name} triggered, {k}", tr, verdict_on=False)
        if k == "pooled":
            for nm, g_ in (("c above A", [r for r in tr if r["c"] > r["A"]]), ("c below A", [r for r in tr if r["c"] < r["A"]])):
                if g_:
                    print(f"      {nm}: n={len(g_)} mean y-c {np.mean([(r['y'] - r['c']) * 100 for r in g_]):+.3f}c   mean c-A {np.mean([(r['c'] - r['A']) * 100 for r in g_]):+.3f}c")
    # ---- closed / open perp split
    print("\nWHOLESALE PERP CLOSED vs OPEN AT THE DECISION TIME (pooled sample)")
    srcs = collections.Counter(r["psrc"] for r in rows)
    agree = [r for r in rows if r["psrc"] == "candles"]
    print(f"  label source: candles {srcs['candles']} events, weekday calendar {srcs['calendar']} events; "
          f"where candles exist the calendar agrees on {sum(1 for r in agree if r['cal'] == r['perp'])} of {len(agree)}")
    cl = [r for r in rows if r["perp"] == "closed"]
    op = [r for r in rows if r["perp"] == "open"]
    print(f"  closed days: {len(cl)} ({sorted(collections.Counter(r['d'].strftime('%a') for r in cl).items())}), open days: {len(op)}")
    run_fit(f"{name} perp CLOSED", cl)
    run_fit(f"{name} perp OPEN", op)
    if len(cl) >= 4 and len(op) >= 4:
        xs = np.array([(r["c"] - r["A"]) * 100 for r in rows])
        zs = np.array([(r["y"] - r["c"]) * 100 for r in rows])
        cm = np.array([r["perp"] == "closed" for r in rows])

        def dgam(xv, zv, cmv):
            return fit0(xv[cmv], zv[cmv]) - fit0(xv[~cmv], zv[~cmv])
        dg = dgam(xs, zs, cm)
        loo = np.array([dgam(np.delete(xs, i), np.delete(zs, i), np.delete(cm, i)) for i in range(len(xs))])
        dse = math.sqrt((len(xs) - 1) / len(xs) * float(((loo - loo.mean()) ** 2).sum()))
        print(f"  gamma_closed - gamma_open = {dg:+.3f}  jackknife SE {dse:.3f}  t {dg / dse:+.2f}  (descriptive, not a pre-registered test)")
    for lab, g_ in (("closed", cl), ("open", op)):
        if len(g_) > 1:
            zc = np.array([(r["y"] - r["c"]) * 100 for r in g_])
            xc_ = np.array([(r["c"] - r["A"]) * 100 for r in g_])
            print(f"  {lab}: mean y-c {zc.mean():+.3f}c (SE {zc.std(ddof=1) / math.sqrt(len(zc)):.3f}), RMSE y-c {math.sqrt((zc ** 2).mean()):.3f}c, "
                  f"sd of c-A {xc_.std(ddof=1):.3f}c, triggered {int((np.abs(xc_) >= TRIG).sum())}")
    # ---- centre bias / RMSE vs naive vs AR1
    print("\nLADDER-CENTRE BIAS (y - c) vs NAIVE (y - A) vs AR(1) of the 12-26 note (cents)")
    for k, v in sets.items():
        if len(v) < 2:
            continue
        zc = np.array([(r["y"] - r["c"]) * 100 for r in v])
        zn = np.array([(r["y"] - r["A"]) * 100 for r in v])
        com = [r for r in v if r["d"] in ar]
        line = (f"  {k:<14} n={len(v):<3} ladder mean {zc.mean():+.3f} (SE {zc.std(ddof=1) / math.sqrt(len(zc)):.3f}) RMSE {math.sqrt((zc ** 2).mean()):.3f} | "
                f"naive mean {zn.mean():+.3f} RMSE {math.sqrt((zn ** 2).mean()):.3f} | common set with AR(1): n={len(com)}")
        if com:
            za = np.array([(r["y"] - ar[r["d"]]) * 100 for r in com])
            zcc = np.array([(r["y"] - r["c"]) * 100 for r in com])
            znc = np.array([(r["y"] - r["A"]) * 100 for r in com])
            line += (f" ladder RMSE {math.sqrt((zcc ** 2).mean()):.3f}, naive {math.sqrt((znc ** 2).mean()):.3f}, AR(1) {math.sqrt((za ** 2).mean()):.3f} (AR mean {za.mean():+.3f});"
                     f" ladder |err| < AR(1) |err| on {int((np.abs(zcc) < np.abs(za)).sum())}/{len(com)} days, < naive on {int((np.abs(zcc) < np.abs(znc)).sum())}/{len(com)}")
        print(line)
    # ---- sensitivity variants
    print("\nSENSITIVITY VARIANTS (pooled; each counted in tried; none changes the headline)")
    for var, lab in (("carryback", "V1 carry-back <= 3h"), ("min3", "V2 >= 3 two-sided rungs"), ("fresh", "V3 decision frame <= 3h stale")):
        r2, d2 = build(var)
        run_fit(f"{name} {lab}", r2)
        print(f"      scored {len(r2)}, dropped {sum(d2.values())} of {len(ds)} events under this variant")
    run_fit(f"{name} V4 with intercept (slope of z on x = -gamma)", rows, est="intercept", verdict_on=False)

hdr("TRIED")
print(f"tried = {TRIED[0]}  (every gamma fit this script computed and printed, both series: primary x3 samples, triggered x3, closed/open x2, "
      f"variants V1-V4; the closed-minus-open difference and descriptive statistics are not counted as fits)")
