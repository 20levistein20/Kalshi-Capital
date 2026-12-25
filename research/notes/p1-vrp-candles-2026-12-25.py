"""P1 VRP-CANDLES: does the crude ladder charge more vol than the crude perp realised?  (research only, paper only)

Run:  python3 -I research/notes/p1-vrp-candles-2026-12-25.py > research/notes/p1-vrp-candles-2026-12-25.out.txt
Reads only: data/snaps/*/*.json.gz (the recorded 30-min frames; data/episodes holds the same frames in another
format and is not used), data/cache/perp_candles.json.  Writes nothing.  No outcome (settlement) is used anywhere.

PRE-DECLARED DESIGN (written before the first run; nothing below was changed after seeing a result)

 Units.  "ann vol" = sd of the log move over a window / sqrt(T_open / 8760), T_open = OPEN perp hours in the window
         (an hour counts as open iff the perp has a candle for it; candle ts is the period END).  8760 open hours =
         "one year" is a unit, not a claim; the ratio realised/implied does not depend on it.
 (a) IMPLIED side.
   Universe  KXWTI (greater), KXWTIW (between brackets), KXBRENTD, KXBRENTW (greater)  -> daily/weekly ladder-days;
             KXBRENTMON, KXWTIDIRY (greater, close 12-31, descriptive only: no 4h / 24h frame exists yet).
   Settle clock S.  Brent: close (22:00Z).  WTI clock A: 19:30Z (KXWTI: close - 4 h; KXWTIW, KXWTIDIRY: close);
             WTI clock B: A + 2.5 h = 22:00Z.  Brent results are identical under A and B.
   Frame gate  per (frame, event): active rungs of the right strike type, two-sided (yb and ya present, ya-yb <= 0.06);
             >= 4 two-sided rungs; fit uses the two-sided rungs with mid in [0.05, 0.95], need >= 3 of them.
   Fit  lognormal, weighted least squares in probability space:  P(rung) = Phi((ln hi - mu)/s) - Phi((ln lo - mu)/s);
             greater K: lo = K, hi = inf; between [f, c]: lo = f - 0.005, hi = c + 0.005 (2-decimal settle);
             weights sqrt(4 m (1-m) + 0.02); start = best point of a (mu, ln s) grid, then Levenberg-Marquardt;
             frame rejected if rms probability residual > 0.05 or s outside (1e-4, 1).  s = implied sd of ln(settle).
   Bucket  b in {4 h, 24 h} of calendar time to S: all gated frames with |hours-to-S - b| <= 0.5; a ladder-day's value =
             mean of ann vol over those frames (n frames printed); ann = s / sqrt(T_open(frame ts, S)/8760).
   Pools   per underlying, one value per ladder-day (equal weight): WTI(A), WTI(B), BRENT.  Per-ladder mean/min/max/n printed.
   MON/DIRY  every gated frame with >= 24 h to S, ann computed with T_open ~ f * T_calendar, f = candles / calendar hours of
             the candle sample (the future calendar is unknown).  Printed as descriptive; no realised comparison is claimed.
 (b) REALISED side.  Perp candles KXWTIFUTURE / KXBRENTFUTURE, close series c_i at the candle END; log returns
   r_i = ln c_i / c_{i-1}; a weekend / holiday / daily-break gap is ONE return (trading time).  Window = k consecutive
   open candles, k in {4, 24}; window return = sum of k returns.  Price level = price/cs (cs = 0.01, checked against
   the snaps' perp 'cs' and 'ref' field); returns are scale-free.
   R1 (primary)  every overlapping window; realised ann = sqrt(mean(w^2)) / sqrt(k/8760)  (zero-mean RMS).
        Non-overlapping count = floor(#returns / k).  Moving-block bootstrap of the hourly returns, block L = 2k, 5000
        draws, seed 625, 90% = 5th..95th percentile.
   R2  R1 restricted to windows containing no gap of more than 3 h between consecutive candle ends (drops weekend /
        holiday, keeps the 1-2 h daily break and Thursday maintenance).  Point estimate and n only.
   R3  windows ending at the candle whose END hour is the settle clock hour (Brent 22; WTI 19, 20 (the two candles that
        flank 19:30Z), 22), greedy non-overlapping in time order.  Point estimate and n only.
 Ratio  realised ann / implied ann, per (BRENT, WTI-A, WTI-B) x (4h, 24h).  Two 90% intervals: (i) realised block
   bootstrap with the implied pool mean held fixed; (ii) joint: also resample the ladder-days of the pool with replacement
   (independent), same 5000 draws.  Sensitivity: ratio when implied is 10% higher and 10% lower (ratio / 1.1, / 0.9).
 Standardised-move table  z = window return / (implied ann x sqrt(k/8760)) with the pool-mean implied ann.  NON-overlapping
   windows tiled from the first return (offset 0).  Fraction |z| > 1.0, 1.5, 2.0 vs normal 31.73%, 13.36%, 4.55%, Wilson
   90% interval; also with implied +10% / -10%; also first half vs second half (first n//2 windows vs the rest); also the
   same fraction averaged over all k tiling offsets (overlapping, so no interval) as the offset-robustness check.
 Hours-of-day check (diagnostic): rms hourly return of candles ending at hours 18..22 over rms of all hours.
 Verdict rule (cells = BRENT-4h, BRENT-24h, WTI(A)-4h, WTI(A)-24h; joint 90% interval [lo, hi] of the ratio):
   PREMIUM       hi < 1 in >= 3 of 4 cells;
   NO PREMIUM    >= 3 of 4 cells with (lo >= 0.75 and hi <= 1.33) or lo > 1 (realised at or above implied);
   UNDERPOWERED  anything else.
 P&L gate  The short-vol P&L is computed ONLY if the verdict is PREMIUM (argv 'forcepnl' runs the code path as a unit
   check, its output is labelled and is not evidence).  Structure SV1 "sell the wings": at the 4h and the 24h bucket frames of
   every 'greater' ladder-day, for each two-sided rung with fitted |z_k| = |ln K - mu|/s >= 1.0: sell the unlikely side at
   its bid (upper wing: sell YES at yb; lower wing: sell NO at 1-ya), 1 contract, hold to settlement.  Outcome distribution
   = the standardised-move table: P(tail) = 0.5 x (fraction of non-overlapping windows with |z| > |z_k|, empirical,
   same bucket and underlying).  Net per contract = price received - P(tail) - fee, fee = 0.07 P (1-P) with P the price
   received (continuous approximation; the ceil() version at C=10 is printed beside it), the half spread is already paid
   by trading at the bid (printed separately as a measured hurdle).  Per ladder-day = sum over its rungs.
 Cost hurdle (a measurement, printed whatever the verdict): median half-spread of band rungs in the bucket frames, and the
   fee 0.07 P (1-P) at P = 0.05, 0.10, 0.20.
 POST-HOC ADDITIONS (added AFTER run 1, whose verdict by the rule above was NO PREMIUM; they cannot change that verdict and are
   labelled POST-HOC in the output): (H1) R3 ratio realised/implied with an iid bootstrap over the R3 windows (n 9-22) joint with the
   ladder-day resample; (H2) the implied pool recomputed without ladder-days whose T_open < half the bucket (the 12-24 holiday
   days, annualised on 1 open hour) and the R1 ratio against it; (H3) R1 realised on windows ending on/after 12-21 00:00Z (the
   period of the ladder-days) vs before, to show whether the implied sample sat in a calm or a wild stretch.
 Look-ahead: implied values use one frame at a time; realised values use the candle history; no outcome is joined.  The
   comparison is in-sample (the candle sample includes the 4 ladder days); ASSUMPTION: implied vol on the 4-9 ladder-days is
   representative of the whole 30-day candle sample.
"""
import datetime as dt
import glob
import gzip
import json
import math
import pathlib
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
HY = 8760.0
SPREAD_MAX, BAND, MIN_TWO, MIN_BAND, RMS_MAX = 0.06, (0.05, 0.95), 4, 3, 0.05
BUCKETS = (4.0, 24.0)
TOL = 0.5
NB, SEED, Z90 = 5000, 625, 1.6449
NORMAL = {1.0: 0.3173, 1.5: 0.1336, 2.0: 0.0455}
LAD = {"KXWTI": ("WTI", "greater"), "KXWTIW": ("WTI", "between"), "KXBRENTD": ("BRENT", "greater"),
       "KXBRENTW": ("BRENT", "greater"), "KXBRENTMON": ("BRENT", "greater"), "KXWTIDIRY": ("WTI", "greater")}
PERP = {"WTI": "KXWTIFUTURE", "BRENT": "KXBRENTFUTURE"}
DAILY = ("KXWTI", "KXWTIW", "KXBRENTD", "KXBRENTW")
FORCE = "forcepnl" in sys.argv[1:]
Z = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")  # noqa: E731


def clock(series, close, which):
    a = close - 14400.0 if series == "KXWTI" else close
    return a + 9000.0 if (which == "B" and LAD[series][0] == "WTI") else a


class Cal:
    def __init__(self, candles):
        a = np.array(candles, float)
        self.E, self.c = a[:, 0], a[:, 4]
        self.r = np.diff(np.log(self.c))
        self.gap = np.diff(self.E)
        self.f = len(self.E) / ((self.E[-1] - self.E[0]) / 3600.0)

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
    """rungs: list of (lo, hi, mid); lo = 0 means -inf, hi = inf means +inf.  Returns (mu, s, rms) or None."""
    lo = np.array([r[0] for r in rungs], float)
    hi = np.array([r[1] for r in rungs], float)
    m = np.array([r[2] for r in rungs], float)
    lnlo = np.where(lo > 0, np.log(np.where(lo > 0, lo, 1.0)), -np.inf)
    lnhi = np.where(np.isfinite(hi), np.log(np.where(np.isfinite(hi), hi, 1.0)), np.inf)
    wt = np.sqrt(4.0 * m * (1.0 - m) + 0.02)

    def mod(mu, s):
        return ndtr((lnhi - mu) / s) - ndtr((lnlo - mu) / s)

    fin = np.concatenate([lnlo[np.isfinite(lnlo)], lnhi[np.isfinite(lnhi)]])
    best = None
    for mu in np.linspace(fin.min(), fin.max(), 61):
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
            if m["series"] in LAD and m.get("status") == "active" and (m.get("strike") or {}).get("type") == LAD[m["series"]][1]:
                byev.setdefault(m["event"], []).append(m)
        for ev, ms in byev.items():
            two = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None and m["ya"] - m["yb"] <= SPREAD_MAX + 1e-9]
            if len(two) < MIN_TWO:
                continue
            rungs, full, hs = [], [], []
            for m in two:
                mid = (m["yb"] + m["ya"]) / 2.0
                st = m["strike"]
                lo, hi = (st["floor"], math.inf) if st["type"] == "greater" else (st["floor"] - 0.005, st["cap"] + 0.005)
                full.append((lo, hi, m["yb"], m["ya"], mid))
                if BAND[0] <= mid <= BAND[1]:
                    rungs.append((lo, hi, mid))
                    hs.append((m["ya"] - m["yb"]) / 2.0)
            if len(rungs) < MIN_BAND:
                continue
            f = fit_ln(rungs)
            if f is None or f[2] > RMS_MAX:
                continue
            rows.append({"ts": s["ts"], "ev": ev, "series": m["series"], "close": ms[0]["close"], "mu": f[0], "s": f[1],
                         "rms": f[2], "nb": len(rungs), "hs": float(np.median(hs)), "full": full})
    return rows


def boot_real(r, k, L, rng):
    n = len(r)
    nbk = -(-n // L)
    st = rng.integers(0, n - L + 1, size=(NB, nbk))
    idx = (st[:, :, None] + np.arange(L)).reshape(NB, -1)[:, :n]
    S = np.concatenate([np.zeros((NB, 1)), np.cumsum(r[idx], axis=1)], axis=1)
    w = S[:, k:] - S[:, :-k]
    return np.sqrt((w ** 2).mean(axis=1)) / math.sqrt(k / HY)


def wins(r, k):
    S = np.concatenate([[0.0], np.cumsum(r)])
    return S[k:] - S[:-k]


def ann_real(w, k):
    return float(np.sqrt(np.mean(w ** 2)) / math.sqrt(k / HY))


def wilson(x, n):
    if n == 0:
        return (float("nan"),) * 2
    p = x / n
    d = 1 + Z90 ** 2 / n
    c = (p + Z90 ** 2 / (2 * n)) / d
    h = Z90 * math.sqrt(p * (1 - p) / n + Z90 ** 2 / (4 * n * n)) / d
    return c - h, c + h


def tile(r, k, off=0):
    n = (len(r) - off) // k
    return np.array([r[off + i * k: off + (i + 1) * k].sum() for i in range(n)])


def fee_pc(p, C):
    raw = 0.07 * C * p * (1 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0) / C if raw > 0 else 0.0


def main():
    cd = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))["candles"]
    cal = {u: Cal(cd[t]) for u, t in PERP.items()}
    frames = load_frames()
    print(f"frames {len(frames)}  {Z(frames[0]['ts'])} .. {Z(frames[-1]['ts'])}")
    for u, c in cal.items():
        print(f"candles {u}: n {len(c.E)}  {Z(c.E[0])} .. {Z(c.E[-1])}  returns {len(c.r)}  open fraction f {c.f:.4f}  "
              f"gaps>3h {int((c.gap > 10800).sum())}  gaps 1-3h {int(((c.gap > 3600) & (c.gap <= 10800)).sum())}")
    # cs / level check
    cs = [p["cs"] for s in frames for k, p in s["perps"].items() if k in ("P:KXWTIFUTURE", "P:KXBRENTFUTURE") and p.get("cs")]
    print(f"cs values in snaps (WTI,Brent perps): {sorted(set(cs))}")
    for u, t in PERP.items():
        c = cal[u]
        dif = []
        for s in frames:
            p = s["perps"].get("P:" + t)
            if not p or not p.get("open") or not p.get("ref"):
                continue
            i = int(np.argmin(np.abs(c.E - s["ts"])))
            if abs(c.E[i] - s["ts"]) <= 600:
                dif.append(abs(c.c[i] / 0.01 / (p["ref"] / p["cs"]) - 1.0))
        print(f"level check {u}: candle close/0.01 vs snap ref/cs within 10 min of candle end: n {len(dif)} median |rel diff| "
              f"{np.median(dif) if dif else float('nan'):.4f}")
    rows = ladder_rows(frames)
    print(f"gated (frame, event) fits: {len(rows)}  by series: " + ", ".join(f"{k} {sum(1 for r in rows if r['series'] == k)}" for k in LAD))

    # ---------- implied by ladder-day and bucket ----------
    days = {}  # (series, event, clockname) -> {bucket: (value, nframes, [rows])}
    for r in rows:
        if r["series"] not in DAILY:
            continue
        u = LAD[r["series"]][0]
        for cn in ("A", "B"):
            if u == "BRENT" and cn == "B":
                continue
            S = clock(r["series"], r["close"], cn)
            tts = (S - r["ts"]) / 3600.0
            if tts <= 0:
                continue
            for b in BUCKETS:
                if abs(tts - b) <= TOL:
                    To = cal[u].topen(r["ts"], S)
                    if To <= 0:
                        continue
                    days.setdefault((r["series"], r["ev"], cn), {}).setdefault(b, []).append((r["s"] / math.sqrt(To / HY), To, tts, r))
    print("\n=== A. IMPLIED ann vol per ladder-day (calendar bucket +-0.5h; T_open = open perp hours to the settle clock) ===")
    pools = {}
    for (ser, ev, cn), d in sorted(days.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        for b in BUCKETS:
            if b in d:
                v = np.mean([x[0] for x in d[b]])
                To = np.mean([x[1] for x in d[b]])
                print(f"  {ser:9s} {ev[2:]:22s} clock {cn} {b:4.0f}h  n_frames {len(d[b])}  ann {v:6.3f}  s(log sd) {np.mean([x[3]['s'] for x in d[b]]):.5f}  "
                      f"T_open {To:5.2f}h  frames {','.join(Z(x[3]['ts'])[6:] for x in d[b])}")
                u = LAD[ser][0]
                key = ("WTI-" + cn if u == "WTI" else "BRENT", b)
                pools.setdefault(key, []).append((ser, ev, v, To))
    print("\n  by ladder (mean / min / max / n ladder-days), then pooled per underlying:")
    for ser in DAILY:
        for cn in ("A", "B"):
            if LAD[ser][0] == "BRENT" and cn == "B":
                continue
            for b in BUCKETS:
                vs = [np.mean([x[0] for x in d[b]]) for (s_, e_, c_), d in days.items() if s_ == ser and c_ == cn and b in d]
                if vs:
                    print(f"  {ser:9s} clock {cn} {b:4.0f}h  mean {np.mean(vs):6.3f}  min {min(vs):6.3f}  max {max(vs):6.3f}  n {len(vs)}")
    imp = {}
    for key in sorted(pools):
        vs = np.array([x[2] for x in pools[key]])
        imp[key] = vs
        print(f"  POOL {key[0]:6s} {key[1]:4.0f}h  mean {vs.mean():6.3f}  min {vs.min():6.3f}  max {vs.max():6.3f}  n ladder-days {len(vs)}")

    print("\n  KXBRENTMON / KXWTIDIRY (descriptive; ann = s / sqrt(f*T_cal/8760), f = open fraction of the candle sample):")
    for r in rows:
        pass
    for ser in ("KXBRENTMON", "KXWTIDIRY"):
        rr = [r for r in rows if r["series"] == ser]
        for cn in (("A", "B") if ser == "KXWTIDIRY" else ("A",)):
            vals = []
            for r in rr:
                S = clock(ser, r["close"], cn)
                Tc = (S - r["ts"]) / 3600.0
                if Tc >= 24.0:
                    vals.append((r["s"] / math.sqrt(cal[LAD[ser][0]].f * Tc / HY), Tc / 24.0))
            if vals:
                v = np.array([x[0] for x in vals])
                print(f"  {ser:10s} clock {cn} n_frames {len(v)}  days-to-S {min(x[1] for x in vals):.1f}..{max(x[1] for x in vals):.1f}  ann mean {v.mean():.3f} min {v.min():.3f} max {v.max():.3f}")
            else:
                print(f"  {ser:10s} clock {cn} no gated frame with >= 24 h to S")

    # ---------- realised ----------
    print("\n=== B. REALISED (perp candles, trading time; gap = one return) ===")
    real = {}
    r3 = {}
    rng = np.random.default_rng(SEED)
    for u in ("WTI", "BRENT"):
        c = cal[u]
        r = c.r
        print(f"  {u}: hourly rms {np.sqrt(np.mean(r ** 2)):.5f} -> ann {np.sqrt(np.mean(r ** 2)) * math.sqrt(HY):.3f};  rms excluding gap returns (gap>1h) "
              f"{np.sqrt(np.mean(r[c.gap == 3600] ** 2)):.5f} -> ann {np.sqrt(np.mean(r[c.gap == 3600] ** 2)) * math.sqrt(HY):.3f}  (n {int((c.gap == 3600).sum())})")
        hr = ((c.E[1:] % 86400) // 3600).astype(int)
        base = np.sqrt(np.mean(r ** 2))
        print("   rms hourly return by candle-end hour / overall rms: " + " ".join(f"{h}:{np.sqrt(np.mean(r[hr == h] ** 2)) / base:.2f}(n{int((hr == h).sum())})" for h in (14, 15, 16, 17, 18, 19, 20, 21, 22)))
        for k in (4, 24):
            w = wins(r, k)
            a1 = ann_real(w, k)
            bs = boot_real(r, k, 2 * k, rng)
            lo, hi = np.percentile(bs, [5, 95])
            lg = np.concatenate([[0], np.cumsum(c.gap[: len(r)] > 10800)])
            ok = (lg[k:] - lg[:-k]) == 0
            a2 = ann_real(w[ok], k)
            real[(u, k)] = {"w": w, "a1": a1, "bs": bs, "lo": lo, "hi": hi}
            print(f"  {u:5s} k={k:2d}  R1 ann {a1:6.3f}  90% block-boot [{lo:6.3f}, {hi:6.3f}]  overlapping windows {len(w)}  NON-overlapping {len(r) // k}"
                  f"   | R2 (no gap>3h) ann {a2:6.3f} n_overlap {int(ok.sum())}")
            cut = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc).timestamp()
            we = c.E[k:][: len(w)]
            late, early = w[we >= cut], w[we < cut]
            print(f"         POST-HOC H3: R1 ann for windows ending >= 12-21 00:00Z (ladder-day period) {ann_real(late, k):6.3f} (n_overlap {len(late)})  before {ann_real(early, k):6.3f} (n_overlap {len(early)})")
            hrs = {"BRENT": (22,), "WTI": (19, 20, 22)}[u]
            for H in hrs:
                end_idx = [i for i in range(k, len(c.E)) if int((c.E[i] % 86400) // 3600) == H]
                sel, last = [], -1
                for i in end_idx:
                    if i - k >= last:
                        sel.append(i)
                        last = i
                if sel:
                    ws = np.array([math.log(c.c[i] / c.c[i - k]) for i in sel])
                    r3[(u, k, H)] = ws
                    print(f"         R3 windows ending candle-end {H:02d}Z: n {len(ws)}  ann {ann_real(ws, k):6.3f}")

    # ---------- ratio ----------
    print("\n=== C. RATIO realised/implied (R1 realised; implied = pool mean over ladder-days) ===")
    cells = {}
    rng2 = np.random.default_rng(SEED + 1)
    for key in sorted(imp):
        u = "BRENT" if key[0] == "BRENT" else "WTI"
        k = int(key[1])
        v = imp[key]
        R = real[(u, k)]
        ratio = R["a1"] / v.mean()
        ci1 = np.percentile(R["bs"] / v.mean(), [5, 95])
        impd = v[rng2.integers(0, len(v), size=(NB, len(v)))].mean(axis=1)
        ci2 = np.percentile(R["bs"] / impd, [5, 95])
        cells[key] = (ratio, ci2[0], ci2[1])
        print(f"  {key[0]:6s} {k:2d}h  realised {R['a1']:6.3f}  implied {v.mean():6.3f} (n {len(v)})  ratio {ratio:5.2f}  "
              f"90% (realised-boot only) [{ci1[0]:5.2f}, {ci1[1]:5.2f}]  joint [{ci2[0]:5.2f}, {ci2[1]:5.2f}]  "
              f"| implied +10%: {ratio / 1.1:5.2f}  implied -10%: {ratio / 0.9:5.2f}")

    print("\n  POST-HOC H1: R3 (clock-aligned windows) ratio realised/implied, iid bootstrap over the windows x ladder-day resample, 90% joint:")
    rng3 = np.random.default_rng(SEED + 2)
    for key in sorted(imp):
        u = "BRENT" if key[0] == "BRENT" else "WTI"
        k = int(key[1])
        hrs3 = {"BRENT": (22,), "WTI-A": (19, 20), "WTI-B": (22,)}[key[0]]
        v = imp[key]
        for H in hrs3:
            ws = r3.get((u, k, H))
            if ws is None:
                continue
            a = ann_real(ws, k)
            bsw = np.sqrt((ws[rng3.integers(0, len(ws), size=(NB, len(ws)))] ** 2).mean(axis=1)) / math.sqrt(k / HY)
            impd = v[rng3.integers(0, len(v), size=(NB, len(v)))].mean(axis=1)
            ci = np.percentile(bsw / impd, [5, 95])
            print(f"  {key[0]:6s} {k:2d}h windows ending {H:02d}Z n {len(ws):2d}  realised {a:6.3f}  implied {v.mean():6.3f}  ratio {a / v.mean():5.2f}  joint 90% [{ci[0]:5.2f}, {ci[1]:5.2f}]")
    print("\n  POST-HOC H2: implied pool without ladder-days whose mean T_open < half the bucket; R1 ratio against it:")
    for key in sorted(pools):
        u = "BRENT" if key[0] == "BRENT" else "WTI"
        k = int(key[1])
        kept = [x for x in pools[key] if x[3] >= 0.5 * key[1]]
        dropped = [x[1][2:] for x in pools[key] if x[3] < 0.5 * key[1]]
        if dropped:
            vx = np.array([x[2] for x in kept])
            bsx = real[(u, k)]["bs"]
            impd = vx[rng2.integers(0, len(vx), size=(NB, len(vx)))].mean(axis=1)
            ci = np.percentile(bsx / impd, [5, 95])
            print(f"  {key[0]:6s} {k:2d}h dropped {dropped}  implied {vx.mean():6.3f} (n {len(vx)})  R1 ratio {real[(u, k)]['a1'] / vx.mean():5.2f}  joint 90% [{ci[0]:5.2f}, {ci[1]:5.2f}]")

    # ---------- standardised-move table ----------
    print("\n=== D. STANDARDISED MOVES: fraction of NON-overlapping windows with |move| > x implied-sd (normal: 31.7 / 13.4 / 4.6 %) ===")
    tab = {}
    for key in sorted(imp):
        u = "BRENT" if key[0] == "BRENT" else "WTI"
        k = int(key[1])
        r = cal[u].r
        for lab, mult in (("implied as measured", 1.0), ("implied +10%", 1.1), ("implied -10%", 0.9)):
            sd = imp[key].mean() * mult * math.sqrt(k / HY)
            zz = tile(r, k) / sd
            n = len(zz)
            h = n // 2
            parts = (("all", zz), ("1st half", zz[:h]), ("2nd half", zz[h:]))
            if mult == 1.0:
                tab[key] = zz
            out = []
            for nm, z in parts:
                if lab != "implied as measured" and nm != "all":
                    continue
                cs_ = []
                for x in (1.0, 1.5, 2.0):
                    nn = len(z)
                    xx = int((np.abs(z) > x).sum())
                    lo_, hi_ = wilson(xx, nn)
                    cs_.append(f"{100 * xx / nn:5.1f}% [{100 * lo_:4.1f},{100 * hi_:4.1f}]")
                out.append(f"{nm} n={len(z)}: " + "  ".join(cs_))
            print(f"  {key[0]:6s} {k:2d}h {lab:19s} sd {sd:.5f}  " + "  ||  ".join(out))
        # offset average (as measured)
        sd = imp[key].mean() * math.sqrt(k / HY)
        allz = np.concatenate([tile(r, k, o) for o in range(k)]) / sd
        print(f"  {key[0]:6s} {k:2d}h offset-averaged (all {k} tilings, {len(allz)} overlapping windows): " + "  ".join(f"{100 * (np.abs(allz) > x).mean():5.1f}%" for x in (1.0, 1.5, 2.0)))

    # ---------- verdict ----------
    print("\n=== E. VERDICT RULE ===")
    c4 = [cells[k] for k in cells if k[0] in ("BRENT", "WTI-A")]
    n_prem = sum(1 for (_, lo, hi) in c4 if hi < 1.0)
    n_null = sum(1 for (_, lo, hi) in c4 if (lo >= 0.75 and hi <= 1.33) or lo > 1.0)
    verdict = "PREMIUM" if n_prem >= 3 else ("NO PREMIUM" if n_null >= 3 else "UNDERPOWERED")
    for k, v in cells.items():
        print(f"  cell {k[0]:6s} {k[1]:4.0f}h ratio {v[0]:5.2f} joint 90% [{v[1]:5.2f}, {v[2]:5.2f}]  width hi/lo {v[2] / v[1]:4.2f}")
    print(f"  cells with hi < 1: {n_prem}/{len(c4)};  cells inside [0.75,1.33] or lo > 1: {n_null}/{len(c4)}  => VERDICT: {verdict}")

    # ---------- cost hurdle ----------
    hs = [x[3]["hs"] for d in days.values() for b in BUCKETS if b in d for x in d[b]]
    print(f"\n=== F. COST HURDLE (measurement): median half-spread of band rungs in bucket frames {np.median(hs):.4f} (n frames {len(hs)}); "
          f"fee 0.07P(1-P) at P=.05/.10/.20: {0.07 * .05 * .95:.4f}/{0.07 * .1 * .9:.4f}/{0.07 * .2 * .8:.4f}; ceil version C=10: "
          f"{fee_pc(.05, 10):.4f}/{fee_pc(.10, 10):.4f}/{fee_pc(.20, 10):.4f}")

    # ---------- P&L (gated) ----------
    print("\n=== G. SHORT-VOL STRUCTURE SV1 (sell wings) ===")
    if verdict != "PREMIUM" and not FORCE:
        print("  NOT COMPUTED: verdict is not PREMIUM, so there is no evidence of a premium to harvest (pre-declared gate).")
        return
    if FORCE and verdict != "PREMIUM":
        print("  *** UNIT CHECK ONLY (forcepnl): verdict is NOT PREMIUM; these numbers are not evidence ***")
    for key in sorted(imp):
        zz = np.abs(tab[key])
        tot = []
        for (ser, ev, cn), d in days.items():
            u = LAD[ser][0]
            if (("WTI-" + cn) if u == "WTI" else "BRENT") != key[0] or key[1] not in d or LAD[ser][1] != "greater":
                continue
            pnl = 0.0
            nr = 0
            for x in d[key[1]]:
                rw = x[3]
                for lo, hi, yb, ya, mid in rw["full"]:
                    zk = (math.log(lo) - rw["mu"]) / rw["s"]
                    if abs(zk) < 1.0:
                        continue
                    price = yb if zk > 0 else 1.0 - ya
                    ptail = 0.5 * float((zz > abs(zk)).mean())
                    pnl += price - ptail - 0.07 * price * (1 - price)
                    nr += 1
            nf = len(d[key[1]])
            tot.append(pnl / nf)
            print(f"  {key[0]:6s} {key[1]:4.0f}h {ev[2:]:22s} rungs/frame {nr / nf:4.1f}  expected net P&L per ladder-day (1 contract/rung, mean over frames) {pnl / nf:+.4f} $")
        if tot:
            print(f"  {key[0]:6s} {key[1]:4.0f}h mean over ladder-days {np.mean(tot):+.4f} $ (n {len(tot)})")


if __name__ == "__main__":
    main()
