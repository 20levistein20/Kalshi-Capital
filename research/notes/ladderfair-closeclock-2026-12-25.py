"""LADDERFAIR close-clock: do the non-crude perp-linked daily ladders price the LAST hours before the 22:00Z settle on a flat
trading-hour clock while their perps realise a quiet close?  (research only, paper only; reads data/, writes nothing)

Run:  python3 -I research/notes/ladderfair-closeclock-2026-12-25.py > research/notes/ladderfair-closeclock-2026-12-25.out.txt
Reads: data/snaps/*/*.json.gz (recorded 30-min frames), data/cache/perp_candles.json (hourly perp candles, candle ts = period END),
       data/meta/settled.json ({market id: [yes_payout, settle_ts]}).  No network, no connector, nothing under data/ is written.

PRE-DECLARED DESIGN (written BEFORE the first run; nothing below was changed after seeing a number)
 Universe  gold KXGOLDD, silver KXSILVERD, copper KXCOPPERD, natgas KXNATGASD, Brent KXBRENTD (greater rungs; Brent is the control that
           LADDERFAIR-111 already measured; WTI is left out because its settle clock is 19:30Z, off the hourly candle grid).
           Perps: KXGOLDPERP, KXSILVERPERP, KXCOPPERPERP, KXHHGASFUTURE, KXBRENTFUTURE.  Settle clock S = event close = 22:00Z.
           The 12-24 daily events of gold/silver/copper close 18:45Z (CME early close): excluded from every pooled number, listed apart.
 (a) IMPLIED  per (frame, event): the two-sided rungs (spread <= 0.06) with mid in [0.05, 0.95] (>= 3, and >= 4 two-sided in the event)
           are fitted by a lognormal in probability space (same fit as research/notes/p1-vrp-candles-2026-12-25.py; frame rejected if
           rms > 0.05).  ann implied vol = s / sqrt(T_open/8760), T_open = open perp hours between frame and S (candle present = open).
           Bucket b in {2, 4, 6} h of calendar time to S, +-0.5 h.  One value per ladder-day and bucket (mean of its frames).
 (b) REALISED  hourly log returns of the perp candle closes, gap (weekend / halt) = one return.  ALIGNED windows: the k consecutive
           contiguous one-hour returns whose last candle END is 22:00Z, k in {2, 4, 6}; ann realised = sqrt(mean(w^2)) / sqrt(k/8760).
           FLAT windows (the clock a flat-variance quoter assumes): every contiguous k-hour window, any end hour.  CLOCK FACTOR
           phi_k = ann_aligned / ann_flat (outcome-free, candles only).
 (c) RATIO  rho_k = ann_aligned(k) / pooled implied(k).  POOLED = geometric mean of the five underlying ratios (equal weight).
           Interval: 5000 draws; resample TRADING DAYS jointly across underlyings for the realised side (keeps the cross-correlation) and
           resample ladder-days within each underlying for the implied side; 90% = 5th..95th percentile.
 (d) VERDICT (k = 4 primary, fixed now):
           SUPPORTED  pooled rho_4 joint 90% upper bound < 1.00 AND at least 4 of 5 underlyings have point rho_4 < 1.
           NULL       pooled joint 90% interval contains 1.00 or lies above it.
           UNDERPOWERED  not decidable: fewer than 3 ladder-days in the 4 h bucket for 3 or more underlyings.
 (e) N_eff  the five underlyings' aligned 4 h moves, standardised by their own aligned rms, correlated over trading days; N_eff =
           (sum of eigenvalues)^2 / sum of squared eigenvalues of the correlation matrix (participation ratio) = how many independent
           ladder bets one close-day of the five ladders is worth.  Same bootstrap over days.
 (f) CONSEQUENCE, one bet per ladder-day (nested rungs are ONE bet): at the frame nearest 4.0 h (|tts-4| <= 0.5), the favourite-side rung
           (YES with ask in [0.75, 0.97], or NO with price 1-yb in [0.75, 0.97]) whose price is closest to 0.85.  Fair under the
           measured ratio: refit the ladder WITHOUT that rung when >= 3 band rungs remain (leave-one-out), then P = Phi(+-(mu - ln K)/(rho*s)).
           Net edge = P - price - fee, fee = ceil(0.07*100*p*(1-p) dollars to the cent)/100 per contract (a 100-lot taker), no exit fee,
           fill at the recorded best price.  Realised payoff from settled.json, if the rung is settled.  The realised payoff is a
           consistency check on 4-5 ladder-days per underlying, NOT evidence; the idea's test is forward (see the idea file).
 Look-ahead: implied uses one frame at a time; realised uses candles only; rho in (f) is computed on the candles including the
 ladder-day period (in-sample, disclosed).
"""
import datetime as dt
import glob
import gzip
import json
import math
import pathlib

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr, ndtri

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
HY = 8760.0
SPREAD_MAX, BAND, MIN_TWO, MIN_BAND, RMS_MAX = 0.06, (0.05, 0.95), 4, 3, 0.05
TOL = 0.5
NB, SEED = 5000, 1225
KS = (2, 4, 6)
U = {"GOLD": ("KXGOLDD", "KXGOLDPERP"), "SILVER": ("KXSILVERD", "KXSILVERPERP"), "COPPER": ("KXCOPPERD", "KXCOPPERPERP"),
     "NATGAS": ("KXNATGASD", "KXHHGASFUTURE"), "BRENT": ("KXBRENTD", "KXBRENTFUTURE")}
SER2U = {v[0]: k for k, v in U.items()}
Z = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")  # noqa: E731
SET = json.load(open(ROOT / "data" / "meta" / "settled.json"))


class Cal:
    def __init__(self, candles):
        a = np.array(candles, float)
        self.E, self.c = a[:, 0], a[:, 4]
        self.r = np.diff(np.log(self.c))
        self.gap = np.diff(self.E)  # gap[i] is the spacing before candle i+1; r[i] is the return into candle i+1
        self.endr = self.E[1:]

    def topen(self, t, S):
        if S <= t:
            return 0.0
        ov = np.minimum(S, self.E) - np.maximum(t, self.E - 3600.0)
        return float(np.clip(ov, 0, None).sum() / 3600.0)


def load_frames():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p, "rt")))
        except (OSError, ValueError):
            pass
    out = [s for s in out if s.get("ok")]
    out.sort(key=lambda s: s["ts"])
    return out


def fit_ln(rungs):
    lo = np.array([r[0] for r in rungs], float)
    m = np.array([r[2] for r in rungs], float)
    lnlo = np.log(lo)
    wt = np.sqrt(4.0 * m * (1.0 - m) + 0.02)

    def mod(mu, s):
        return 1.0 - ndtr((lnlo - mu) / s)

    best = None
    for mu in np.linspace(lnlo.min(), lnlo.max(), 61):
        for ls in np.linspace(-6.0, -1.0, 26):
            sse = float((((mod(mu, math.exp(ls)) - m) * wt) ** 2).sum())
            if best is None or sse < best[0]:
                best = (sse, mu, ls)
    try:
        sol = least_squares(lambda p: (mod(p[0], math.exp(p[1])) - m) * wt, [best[1], best[2]], method="lm")
    except Exception:
        return None
    mu, s = float(sol.x[0]), math.exp(float(sol.x[1]))
    if not (np.isfinite(mu) and 1e-4 < s < 1.0):
        return None
    return mu, s, float(np.sqrt(np.mean((mod(mu, s) - m) ** 2)))


def ladder_rows(frames):
    rows = []
    for s in frames:
        byev = {}
        for m in s["markets"]:
            if m["series"] in SER2U and m.get("status") == "active" and (m.get("strike") or {}).get("type") == "greater":
                byev.setdefault(m["event"], []).append(m)
        for ev, ms in byev.items():
            two = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None and m["ya"] - m["yb"] <= SPREAD_MAX + 1e-9]
            if len(two) < MIN_TWO:
                continue
            band, full = [], []
            for m in two:
                mid = (m["yb"] + m["ya"]) / 2.0
                lo = m["strike"]["floor"]
                full.append((m["id"], lo, m["yb"], m["ya"], mid, m.get("ybs"), m.get("yas")))
                if BAND[0] <= mid <= BAND[1]:
                    band.append((lo, math.inf, mid, m["id"]))
            if len(band) < MIN_BAND:
                continue
            f = fit_ln([b[:3] for b in band])
            if f is None or f[2] > RMS_MAX:
                continue
            rows.append({"ts": s["ts"], "ev": ev, "series": ms[0]["series"], "close": ms[0]["close"], "mu": f[0], "s": f[1],
                         "rms": f[2], "band": band, "full": full})
    return rows


def wins_end(cal, k, H=None):
    """contiguous k-hour windows (k one-hour returns, no gap), optionally only those whose last candle END hour == H (UTC).
    returns (window return array, end timestamps)."""
    r, g, E = cal.r, cal.gap, cal.endr
    ok1 = (g == 3600.0)
    out, ends = [], []
    for i in range(k - 1, len(r)):
        if not ok1[i - k + 1: i + 1].all():
            continue
        if H is not None and int((E[i] % 86400) // 3600) != H:
            continue
        out.append(float(r[i - k + 1: i + 1].sum()))
        ends.append(E[i])
    return np.array(out), np.array(ends)


def ann(w, k):
    return float(np.sqrt(np.mean(w ** 2)) / math.sqrt(k / HY))


def fee_pc(p, C=100):
    raw = 0.07 * C * p * (1 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0) / C if raw > 0 else 0.0


def main():
    cd = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))["candles"]
    cal = {u: Cal(cd[t[1]]) for u, t in U.items()}
    frames = load_frames()
    print(f"frames {len(frames)}  {Z(frames[0]['ts'])} .. {Z(frames[-1]['ts'])}")
    for u, c in cal.items():
        print(f"candles {u:7s} n {len(c.E)}  {Z(c.E[0])} .. {Z(c.E[-1])}  returns {len(c.r)}  1h-spaced {int((c.gap == 3600).sum())}  "
              f"gap>1h {int((c.gap > 3600).sum())}")
    rows = ladder_rows(frames)
    print(f"gated (frame, event) fits {len(rows)}: " + ", ".join(f"{s} {sum(1 for r in rows if r['series'] == s)}" for s in SER2U))

    # ---------------- (a) implied ----------------
    EARLY = lambda close: int((close % 86400) // 3600) != 22  # not a 22:00Z close   # noqa: E731
    days = {}
    for r in rows:
        u = SER2U[r["series"]]
        tts = (r["close"] - r["ts"]) / 3600.0
        for b in KS:
            if abs(tts - b) <= TOL:
                To = cal[u].topen(r["ts"], r["close"])
                if To > 0:
                    days.setdefault((u, r["ev"]), {}).setdefault(b, []).append((r["s"] / math.sqrt(To / HY), To, r))
    print("\n=== A. IMPLIED ann vol per ladder-day and bucket ('*' = early close 18:45Z, excluded from pools) ===")
    imp = {(u, b): [] for u in U for b in KS}
    for (u, ev), d in sorted(days.items()):
        close = next(iter(d.values()))[0][2]["close"]
        star = "*" if EARLY(close) else " "
        line = f"  {u:7s} {ev[2:]:24s}{star}"
        for b in KS:
            if b in d:
                v = float(np.mean([x[0] for x in d[b]]))
                line += f" {b}h: {v:6.3f} (n{len(d[b])}, T_open {np.mean([x[1] for x in d[b]]):4.2f})"
                if not EARLY(close):
                    imp[(u, b)].append(v)
        print(line)
    print("  POOLS (pooled-eligible ladder-days: 22:00Z closes only):")
    for u in U:
        print("   " + f"{u:7s} " + "  ".join(f"{b}h mean {np.mean(imp[(u, b)]):6.3f} n {len(imp[(u, b)])}" if imp[(u, b)] else f"{b}h n 0" for b in KS))

    # ---------------- (b) realised ----------------
    print("\n=== B. REALISED (candles, trading time): aligned (window ends 22:00Z) vs flat (any end hour) ===")
    real = {}
    for u, c in cal.items():
        base = np.sqrt(np.mean(c.r[c.gap == 3600] ** 2))
        hr = ((c.endr % 86400) // 3600).astype(int)
        prof = " ".join(f"{h}:{np.sqrt(np.mean(c.r[(hr == h) & (c.gap == 3600)] ** 2)) / base:.2f}" for h in (13, 14, 15, 16, 17, 18, 19, 20, 21, 22) if ((hr == h) & (c.gap == 3600)).sum() > 3)
        print(f"  {u:7s} rms 1h-return / overall 1h rms by candle-end hour(UTC): {prof}")
        for k in KS:
            wa, ea = wins_end(c, k, 22)
            wf, _ = wins_end(c, k, None)
            real[(u, k)] = {"wa": wa, "ea": ea, "aa": ann(wa, k), "af": ann(wf, k), "nf": len(wf)}
            print(f"  {u:7s} k={k}  aligned ann {ann(wa, k):6.3f} (n days {len(wa)})   flat ann {ann(wf, k):6.3f} (n overlapping {len(wf)}, ~non-overlap {len(wf) // k})   "
                  f"clock factor phi = {ann(wa, k) / ann(wf, k):5.2f}")

    # ---------------- (c) ratio with joint bootstrap ----------------
    print("\n=== C. RATIO rho_k = aligned realised / pooled implied, geometric mean over five underlyings ===")
    rng = np.random.default_rng(SEED)
    day_all = sorted({int(e // 86400) for u in U for k in KS for e in real[(u, k)]["ea"]})
    res = {}
    for k in KS:
        pt = {}
        for u in U:
            v = imp[(u, k)]
            pt[u] = real[(u, k)]["aa"] / np.mean(v) if v else float("nan")
        okU = [u for u in U if imp[(u, k)]]
        gm = float(np.exp(np.mean([math.log(pt[u]) for u in okU]))) if okU else float("nan")
        dmap = {u: {int(e // 86400): w for w, e in zip(real[(u, k)]["wa"], real[(u, k)]["ea"])} for u in U}
        bs = []
        for _ in range(NB):
            dd = rng.choice(day_all, size=len(day_all), replace=True)
            lr = []
            for u in okU:
                ws = np.array([dmap[u][d] for d in dd if d in dmap[u]])
                if len(ws) < 3:
                    continue
                v = np.array(imp[(u, k)])
                vs = v[rng.integers(0, len(v), size=len(v))].mean()
                lr.append(math.log(ann(ws, k) / vs))
            if lr:
                bs.append(math.exp(np.mean(lr)))
        lo, hi = np.percentile(bs, [5, 95])
        res[k] = (gm, lo, hi, pt)
        print(f"  k={k}h  pooled rho {gm:5.2f}  joint 90% [{lo:5.2f}, {hi:5.2f}]   per underlying: " +
              "  ".join(f"{u} {pt[u]:5.2f} (n_imp {len(imp[(u, k)])}, n_real {len(real[(u, k)]['wa'])})" for u in U))
    gm, lo, hi, pt = res[4]
    n_lt1 = sum(1 for u in U if imp[(u, 4)] and pt[u] < 1)
    n_imp3 = sum(1 for u in U if len(imp[(u, 4)]) >= 3)
    if n_imp3 < 3:
        verdict = "UNDERPOWERED"
    elif hi < 1.0 and n_lt1 >= 4:
        verdict = "SUPPORTED"
    else:
        verdict = "NULL"
    print(f"\n  VERDICT (pre-declared rule, k=4): pooled rho {gm:.2f} [{lo:.2f}, {hi:.2f}], underlyings with point rho<1: {n_lt1} of "
          f"{sum(1 for u in U if imp[(u, 4)])}, underlyings with >=3 implied ladder-days: {n_imp3}  ->  {verdict}")

    # ---------------- POST-HOC (added AFTER run 1; the pre-declared verdict above is NULL and cannot be changed by these) ----------------
    print("\n=== POST-HOC (labelled: written after seeing run 1; cannot change the verdict) ===")
    print("  Why: run 1 (i) pools the 12-24 Brent/natgas ladder-days whose T_open is about 1 h of a 4 h bucket (CME Christmas-Eve early"
          " close, annualised on one open hour), (ii) lets the 24/7 gold/silver perps contribute weekend 22:00Z windows although daily"
          " ladders list Mon-Thu only.")
    dow = lambda e: int(((e // 86400) + 3) % 7)  # 1970-01-01 was a Thursday -> 0 = Monday (checked: 2026-12-25 -> 4 = Friday)   # noqa: E731
    impH = {(u, b): [] for u in U for b in KS}
    for (u, ev), d in sorted(days.items()):
        close = next(iter(d.values()))[0][2]["close"]
        if EARLY(close):
            continue
        for b in KS:
            if b in d and np.mean([x[1] for x in d[b]]) >= 0.5 * b:
                impH[(u, b)].append(float(np.mean([x[0] for x in d[b]])))
    wk = {}
    for u in U:
        for k in KS:
            wa, ea = real[(u, k)]["wa"], real[(u, k)]["ea"]
            keep = np.array([dow(e) <= 3 for e in ea])
            wk[(u, k)] = (wa[keep], ea[keep])
    print("  H1 realised aligned ann, Mon-Thu windows only (n days), and H2 implied pool without T_open < b/2 ladder-days (n):")
    for u in U:
        print(f"   {u:7s} " + " | ".join(f"{k}h real {ann(wk[(u, k)][0], k):6.3f} (n{len(wk[(u, k)][0])}) imp {np.mean(impH[(u, k)]) if impH[(u, k)] else float('nan'):6.3f} (n{len(impH[(u, k)])}) rho {ann(wk[(u, k)][0], k) / np.mean(impH[(u, k)]) if impH[(u, k)] else float('nan'):5.2f}" for k in KS))
    rngH = np.random.default_rng(SEED + 7)
    dayH = sorted({int(e // 86400) for u in U for e in wk[(u, 4)][1]})

    def gm_boot(ul, k):
        ok = [u for u in ul if impH[(u, k)]]
        pt = math.exp(np.mean([math.log(ann(wk[(u, k)][0], k) / np.mean(impH[(u, k)])) for u in ok]))
        dm = {u: {int(e // 86400): w for w, e in zip(*wk[(u, k)])} for u in ok}
        out = []
        for _ in range(NB):
            dd = rngH.choice(dayH, size=len(dayH), replace=True)
            lr = []
            for u in ok:
                ws = np.array([dm[u][d] for d in dd if d in dm[u]])
                v = np.array(impH[(u, k)])
                if len(ws) >= 3:
                    lr.append(math.log(ann(ws, k) / v[rngH.integers(0, len(v), size=len(v))].mean()))
            if lr:
                out.append(math.exp(np.mean(lr)))
        return pt, np.percentile(out, 5), np.percentile(out, 95), np.array(out)

    for k in KS:
        a = gm_boot(list(U), k)
        m = gm_boot(["GOLD", "SILVER", "COPPER"], k)
        e = gm_boot(["NATGAS", "BRENT"], k)
        print(f"  H5 k={k}h  POOLED-5 rho {a[0]:5.2f} [{a[1]:5.2f}, {a[2]:5.2f}]   METALS (gold, silver, copper) {m[0]:5.2f} [{m[1]:5.2f}, {m[2]:5.2f}]   "
              f"ENERGY (natgas, Brent) {e[0]:5.2f} [{e[1]:5.2f}, {e[2]:5.2f}]")
    print("  H4 variance decomposition (ann^2 x hours, i.e. total log variance in 1/8760 units): hours (-4h,-2h] before the 22:00Z settle,"
          " implied (ladder 4 h minus 2 h) vs realised (aligned 4 h minus 2 h, Mon-Thu), ratio realised/implied:")
    for u in U:
        if impH[(u, 4)] and impH[(u, 2)]:
            vi = np.mean(impH[(u, 4)]) ** 2 * 4 - np.mean(impH[(u, 2)]) ** 2 * 2
            vr = ann(wk[(u, 4)][0], 4) ** 2 * 4 - ann(wk[(u, 2)][0], 2) ** 2 * 2
            v2i, v2r = np.mean(impH[(u, 2)]) ** 2 * 2, ann(wk[(u, 2)][0], 2) ** 2 * 2
            print(f"   {u:7s} (-4,-2]: implied {vi:6.3f}  realised {vr:6.3f}  ratio {vr / vi if vi > 0 else float('nan'):5.2f}     (-2,0]: implied {v2i:6.3f} realised {v2r:6.3f} ratio {v2r / v2i:5.2f}")
    print("  H3 calm-week check: aligned 4 h realised ann, windows ending before 12-21 00:00Z vs on/after (Mon-Thu only):")
    cut = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc).timestamp()
    for u in U:
        w, e = wk[(u, 4)]
        a, b_ = w[e < cut], w[e >= cut]
        print(f"   {u:7s} before {ann(a, 4):6.3f} (n{len(a)})   on/after {ann(b_, 4) if len(b_) else float('nan'):6.3f} (n{len(b_)})")

    # ---------------- (e) N_eff ----------------
    print("\n=== E. N_eff of one close-day of the five ladders (aligned 4 h moves, standardised, correlation over days) ===")
    dmap4 = {u: {int(e // 86400): w for w, e in zip(real[(u, 4)]["wa"], real[(u, 4)]["ea"])} for u in U}
    common = sorted(set.intersection(*[set(d) for d in dmap4.values()]))
    X = np.array([[dmap4[u][d] / math.sqrt(np.mean(real[(u, 4)]["wa"] ** 2)) for u in U] for d in common])
    print(f"  days with all five aligned 4 h windows: {len(common)}")

    def neff(Xm):
        R = np.corrcoef(Xm.T)
        lam = np.clip(np.linalg.eigvalsh(R), 0, None)
        return float(lam.sum() ** 2 / (lam ** 2).sum()), R, float((R.sum() - len(R)) / (len(R) * (len(R) - 1)))

    n0, R, rbar = neff(X)
    names = list(U)
    print("  correlation matrix of aligned 4 h moves:")
    print("          " + " ".join(f"{n:>7s}" for n in names))
    for i, n in enumerate(names):
        print(f"  {n:7s} " + " ".join(f"{R[i, j]:7.2f}" for j in range(len(names))))
    bn = []
    for _ in range(NB):
        idx = rng.integers(0, len(X), size=len(X))
        try:
            bn.append(neff(X[idx])[0])
        except Exception:
            pass
    print(f"  mean pairwise corr {rbar:+.2f};  N_eff (participation ratio) {n0:.2f} of 5   90% [{np.percentile(bn, 5):.2f}, {np.percentile(bn, 95):.2f}]")
    print(f"  closes needed for 20 independent ladder bets: {20 / n0:.1f} close-days; for 60: {60 / n0:.1f}")

    # ---------------- (f) consequence ----------------
    print("\n=== F. CONSEQUENCE: one favourite-side rung per ladder-day at the 4 h frame; fair = LOO ladder centre, sd scaled by rho ===")
    rho_pt, rho_lo, rho_hi = res[4][0], res[4][1], res[4][2]
    print(f"  rho used: point {rho_pt:.2f}, joint-90% bounds {rho_lo:.2f} / {rho_hi:.2f}; also rho=1 (the ladder's own vol)")
    SECR = {"GOLD": gm_boot(["GOLD", "SILVER", "COPPER"], 4)[0], "SILVER": gm_boot(["GOLD", "SILVER", "COPPER"], 4)[0],
            "COPPER": gm_boot(["GOLD", "SILVER", "COPPER"], 4)[0], "NATGAS": gm_boot(["NATGAS", "BRENT"], 4)[0],
            "BRENT": gm_boot(["NATGAS", "BRENT"], 4)[0]}
    print(f"  POST-HOC sector rho (Mon-Thu, T_open-filtered, k=4): metals {SECR['GOLD']:.2f}, energy {SECR['NATGAS']:.2f}")
    UR = {u: ann(wk[(u, 4)][0], 4) / np.mean(impH[(u, 4)]) for u in U}
    print("  POST-HOC per-underlying rho (Mon-Thu, T_open-filtered, k=4): " + ", ".join(f"{u} {UR[u]:.2f}" for u in U))
    tot = {r_: [] for r_ in ("1", "pt", "lo", "hi", "sec", "und")}
    RL = []
    UND_NET = []
    for (u, ev), d in sorted(days.items()):
        if 4 not in d:
            continue
        cand = min(d[4], key=lambda x: abs((x[2]["close"] - x[2]["ts"]) / 3600.0 - 4.0))
        r = cand[2]
        close = r["close"]
        if EARLY(close):
            print(f"  {u:7s} {ev[2:]:24s} early close, skipped from pool")
            continue
        picks = []
        for (rid, K, yb, ya, mid, ybs, yas) in r["full"]:
            if 0.75 <= ya <= 0.97:
                picks.append((abs(ya - 0.85), "YES", rid, K, ya, yas))
            if 0.75 <= 1 - yb <= 0.97:
                picks.append((abs(1 - yb - 0.85), "NO", rid, K, 1 - yb, ybs))
        if not picks:
            print(f"  {u:7s} {ev[2:]:24s} frame {Z(r['ts'])}: no favourite-side rung priced 0.75-0.97")
            continue
        _, side, rid, K, price, size = min(picks)
        rest = [b for b in r["band"] if b[3] != rid]
        f = fit_ln([b[:3] for b in rest]) if len(rest) >= 3 else None
        mu, s = (f[0], f[1]) if f else (r["mu"], r["s"])
        loo = "LOO" if f else "in-sample"
        out = {}
        for tag, rho in (("1", 1.0), ("pt", rho_pt), ("lo", rho_lo), ("hi", rho_hi), ("sec", SECR[u]), ("und", UR[u])):
            pyes = float(ndtr((mu - math.log(K)) / (rho * s)))
            p = pyes if side == "YES" else 1 - pyes
            out[tag] = p - price - fee_pc(price)
        res_ = SET.get(rid)
        pay = None
        if res_ is not None:
            y = res_[0]
            pay = (y if side == "YES" else 1 - y) - price - fee_pc(price)
        for t in tot:
            tot[t].append(out[t])
        UND_NET.append((u, out["und"]))
        if pay is not None:
            RL.append((u, pay))
        print(f"  {u:7s} {ev[2:]:24s} frame {Z(r['ts'])} {side} {rid.split('-')[-1]:>8s} price {price:.2f} ({loo}, s {s:.5f})  model net c/ct: "
              f"rho=1 {100 * out['1']:+5.1f}  pt {100 * out['pt']:+5.1f}  lo {100 * out['lo']:+5.1f}  hi {100 * out['hi']:+5.1f}   "
              f"realised net {('%+6.1f' % (100 * pay)) if pay is not None else 'unsettled'}  displayed size {size}")
    for t in ("1", "pt", "lo", "hi", "sec"):
        v = np.array(tot[t])
        if len(v):
            print(f"  mean model net over {len(v)} ladder-days, rho {t:>2s}: {100 * v.mean():+5.2f} c/ct  (min {100 * v.min():+5.1f}, max {100 * v.max():+5.1f})")
    for u in U:
        vv = [o for (uu, o) in UND_NET if uu == u]
        if vv:
            print(f"  POST-HOC model net at the per-underlying rho, {u:7s} n {len(vv)}: mean {100 * np.mean(vv):+5.2f} c/ct  (" + ", ".join(f"{100 * x:+.1f}" for x in vv) + ")")
    fee50 = fee_pc(0.5)
    print(f"  reference: taker fee at p=0.50 on 100 lots {100 * fee50:.2f} c/ct; at p=0.85 {100 * fee_pc(0.85):.2f}; at p=0.95 {100 * fee_pc(0.95):.2f}")
    if RL:
        pv = np.array([x[1] for x in RL])
        rb = np.random.default_rng(SEED + 9)
        bm = [pv[rb.integers(0, len(pv), size=len(pv))].mean() for _ in range(NB)]
        print(f"  REALISED hold-to-settle, {len(pv)} ladder-days: mean {100 * pv.mean():+.2f} c/ct, wins {int((pv > 0).sum())} of {len(pv)}, "
              f"losses {sorted(round(100 * x, 1) for x in pv if x < 0)}, iid bootstrap 90% [{100 * np.percentile(bm, 5):+.1f}, {100 * np.percentile(bm, 95):+.1f}] c/ct")
        for grp in (("GOLD", "SILVER", "COPPER"), ("NATGAS", "BRENT")):
            g = np.array([x[1] for x in RL if x[0] in grp])
            print(f"     {'+'.join(grp)}: n {len(g)} mean {100 * g.mean():+.2f} c/ct wins {int((g > 0).sum())}")
    # realised hold-to-settle payoff summary
    print("\n  Realised-payoff note: counted by ladder-day (nested rungs are one bet); n is 4-5 per underlying at most; see per-line values above.")


if __name__ == "__main__":
    main()
