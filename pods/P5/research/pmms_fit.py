"""P5 research 2026-12-13: pre-declared offline kill test for the weekly PMMS ladder (KX30YMORTW) lead.

Census 2026-12-13 §4 item 2: fair = last PMMS + beta x d10Y; "before any build, residual sd of PMMS minus the fair must be
under 3bp on 2 years of history." This script runs that test from verbatim FRED CSVs, without look-ahead.

Read-only. Inputs (in pods/P5/research/data_pmms/):
  MORTGAGE30US.csv  verbatim https://fred.stlouisfed.org/graph/fredgraph.csv?id=MORTGAGE30US  (weekly, Thursday)
  DGS10.csv         verbatim https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10         (daily, '.'/blank = no value)
  kx30ymortw_26dec17_ladder.csv  hand-transcribed Kalshi get_event_odds output (fetched_at in its header)
Lines starting with '#' are provenance comments and are skipped.
On 2026-12-13 the FRED files could NOT be fetched (see data_pmms/README.txt), so sections 1-2 print DATA MISSING.
Sections 3-4 (live ladder, Gaussian Brier arithmetic) need no FRED data.

Run: python3 pods/P5/research/pmms_fit.py
"""
import csv
import math
import os
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
DD = os.path.join(HERE, "data_pmms")
BAR_BP = 3.0  # pre-declared: walk-forward residual sd must be < 3bp


def read_fred(path):
    """FRED fredgraph.csv -> {date: float}. Accepts DATE or observation_date headers; skips '.', blanks, '#' lines."""
    out = {}
    with open(path) as f:
        rows = [ln for ln in f if not ln.startswith("#")]
    rd = csv.reader(rows)
    next(rd)  # header
    for r in rd:
        if len(r) < 2 or r[1].strip() in ("", "."):
            continue
        out[date.fromisoformat(r[0].strip())] = float(r[1])
    return out


def window_mean(d10, end_wed):
    """Mean DGS10 over the PMMS survey window Thu (end_wed-6) .. Wed end_wed, business days with a value."""
    vals = [d10[end_wed - timedelta(days=k)] for k in range(7) if (end_wed - timedelta(days=k)) in d10]
    return sum(vals) / len(vals) if vals else None


def last_on_or_before(d10, d, maxback=6):
    for k in range(maxback + 1):
        if d - timedelta(days=k) in d10:
            return d10[d - timedelta(days=k)]
    return None


def build_rows(pmms, d10):
    """One row per consecutive pair of releases (t-1, t): dPMMS (bp), d10Y window-mean (bp), d10Y Wed-Wed (bp)."""
    rel = sorted(pmms)
    rows = []
    for a, b in zip(rel, rel[1:]):
        if (b - a).days != 7:  # holiday-shifted release: skip rather than guess its window
            continue
        wa, wb = a - timedelta(days=1), b - timedelta(days=1)  # Wednesday before each release
        ma, mb = window_mean(d10, wa), window_mean(d10, wb)
        sa, sb = last_on_or_before(d10, wa), last_on_or_before(d10, wb)
        if None in (ma, mb, sa, sb):
            continue
        rows.append({"t": b, "prev": pmms[a], "pmms": pmms[b], "dp": round((pmms[b] - pmms[a]) * 100, 6),
                     "dmean": (mb - ma) * 100, "dwed": (sb - sa) * 100})
    return rows


def beta_origin(xs, ys):
    sxx = sum(x * x for x in xs)
    return sum(x * y for x, y in zip(xs, ys)) / sxx if sxx else 0.0


def rms(v):
    return math.sqrt(sum(e * e for e in v) / len(v)) if v else float("nan")


def sd(v):
    if len(v) < 2:
        return float("nan")
    m = sum(v) / len(v)
    return math.sqrt(sum((e - m) ** 2 for e in v) / (len(v) - 1))


def Phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def ladder_brier(fair, sig_bp, actual, strikes):
    """Sum over 1bp strikes of (P(PMMS > k) - outcome)^2, with PMMS ~ N(fair, sig) rounded to 0.01."""
    tot = 0.0
    for k in strikes:
        p = 1 - Phi((k + 0.005 - fair) / (sig_bp / 100))
        o = 1.0 if actual > k + 1e-9 else 0.0
        tot += (p - o) ** 2
    return tot


def fit_section():
    pm, dg = os.path.join(DD, "MORTGAGE30US.csv"), os.path.join(DD, "DGS10.csv")
    if not (os.path.exists(pm) and os.path.exists(dg)):
        print("== 1-2. FIT: DATA MISSING ==")
        print(f"   need {pm} and {dg} (verbatim FRED). Kill test NOT RUN.\n")
        return None
    pmms, d10 = read_fred(pm), read_fred(dg)
    rows = [r for r in build_rows(pmms, d10) if r["t"] >= date(2024, 12, 1)]
    n = len(rows)
    if n < 60:
        print(f"== FIT: only n={n} weekly pairs since 2024-12-01; test needs ~104. NOT RUN. ==\n")
        return None
    split = rows[0]["t"] + timedelta(days=365)
    tr = [r for r in rows if r["t"] < split]
    te = [r for r in rows if r["t"] >= split]
    print(f"== 1-2. FIT  n={n} weekly pairs {rows[0]['t']}..{rows[-1]['t']}; train n={len(tr)} (<{split}), test n={len(te)} ==")
    res = {}
    for name in ("naive", "dmean", "dwed"):
        if name == "naive":
            b = 0.0
            ins = [r["dp"] for r in rows]
            oos = [r["dp"] for r in te]
            btr = 0.0
        else:
            b = beta_origin([r[name] for r in rows], [r["dp"] for r in rows])  # in-sample, all data
            btr = beta_origin([r[name] for r in tr], [r["dp"] for r in tr])  # train year only
            ins = [r["dp"] - b * r[name] for r in rows]
            oos = [r["dp"] - btr * r[name] for r in te]
        res[name] = (btr, rms(oos))
        print(f"   {name:6s} beta_in={b:6.3f} in-sample rms={rms(ins):5.2f}bp sd={sd(ins):5.2f}bp | "
              f"beta_train={btr:6.3f} walk-forward rms={rms(oos):5.2f}bp sd={sd(oos):5.2f}bp  "
              f"{'PASS' if rms(oos) < BAR_BP else 'FAIL'} (<{BAR_BP}bp)")
    # Brier of each fair on the test year vs the naive fair, sigma = train-year residual rms (no look-ahead)
    print("   test-year summed ladder Brier (strikes fair-10..+10bp around last print), sigma from train year:")
    for name in ("naive", "dmean", "dwed"):
        btr = res[name][0]
        tr_res = [r["dp"] - btr * (r[name] if name != "naive" else 0) for r in tr]
        sig = max(rms(tr_res), 0.5)
        tot = 0.0
        for r in te:
            fair = r["prev"] + btr * (r[name] if name != "naive" else 0) / 100
            ks = [round(r["prev"] + j / 100, 2) for j in range(-10, 11)]
            tot += ladder_brier(fair, sig, r["pmms"], ks)
        print(f"     {name:6s} sigma={sig:4.2f}bp mean Brier/week={tot / len(te):.3f}")
    r0 = rows[-1]
    print(f"   re-check row: PMMS {r0['t']} = {r0['pmms']:.2f} (prev {r0['prev']:.2f})\n")
    return res


def ladder_section():
    path = os.path.join(DD, "kx30ymortw_26dec17_ladder.csv")
    with open(path) as f:
        rows = list(csv.DictReader(ln for ln in f if not ln.startswith("#")))
    print("== 3. LIVE LADDER KX30YMORTW-26DEC17 (get_event_odds fetched_at 2026-12-13T11:34:33.835Z) ==")
    pts = []
    for r in rows:
        k = float(r["strike"])
        bid = float(r["yes_bid"]) if r["yes_bid"] else 0.0
        ask = float(r["yes_ask"])
        mid = (bid + ask) / 2
        pts.append((k, mid))
        print(f"   >{k:.2f}  {bid:.2f}/{ask:.2f}  mid {mid:.3f}  sizes {r['yes_bid_size']}/{r['yes_ask_size']}  "
              f"vol24 {r['volume_24h']}")
    # implied median: linear interpolation of P(>k) through 0.5
    med = None
    for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
        if p1 >= 0.5 >= p2 and p1 != p2:
            med = k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1) + 0.005
            break
    # implied sd: least-squares fit of probit(P) = (mu - k - 0.005)/s on strikes with 0.03 <= mid <= 0.97
    xs, zs = [], []
    for k, p in pts:
        if 0.03 <= p <= 0.97:
            lo, hi = -6.0, 6.0
            for _ in range(60):
                m = (lo + hi) / 2
                if 1 - Phi(m) > p:
                    lo = m
                else:
                    hi = m
            xs.append(k + 0.005)
            zs.append(m)  # z = (k+0.005 - mu)/s
    mx, mz = sum(xs) / len(xs), sum(zs) / len(zs)
    slope = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sum((x - mx) ** 2 for x in xs)
    s_bp = 100 / slope
    mu = mx - mz / slope
    print(f"   implied median (interp of mids) ~ {med:.3f}%  ; probit fit on {len(xs)} strikes: mu={mu:.3f}% sd={s_bp:.1f}bp")
    print("   last print (Dec 10, from settled KX30YMORTW-26DEC10: T7.22 yes, T7.23 no) = 7.23%")
    print(f"   market-implied weekly change ~ {(mu - 7.23) * 100:+.1f}bp. No fitted beta -> no 10Y fair computed.\n")


def brier_arithmetic():
    """Calibrated N(0, s) forecast summed over a 1bp ladder: E[sum Brier] ~ s * integral Phi(1-Phi) dz = s/sqrt(pi)."""
    print("== 4. ARITHMETIC (no data): what a fair with residual sd s buys on a 1bp ladder ==")
    print("   s(bp)  E[summed Brier], calibrated   P(nearest-to-fair strike) swing per 1bp of centre error")
    for s in (2, 3, 4, 5, 6):
        eb = s / math.sqrt(math.pi)
        swing = (Phi(0.5 / s) - Phi(-0.5 / s))
        print(f"   {s:4d}   {eb:5.2f}                           {swing * 100:4.1f}c")
    print("   A 6c spread costs 3c per side before fees; a taker edge needs |fair - mid| > ~3c + fee at the strike.\n")


if __name__ == "__main__":
    res = fit_section()
    ladder_section()
    brier_arithmetic()
    if res is None:
        print("VERDICT: kill test NOT RUN (no verbatim FRED history). Per the pre-declared rule the lead stays unbuildable.")
        sys.exit(0)
    best = min(v[1] for k, v in res.items() if k != "naive")
    print(f"VERDICT: best walk-forward rms {best:.2f}bp -> {'PASS' if best < BAR_BP else 'KILL'} (bar {BAR_BP}bp)")
