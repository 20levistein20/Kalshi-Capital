#!/usr/bin/env python3
"""P1 (Crude) quant: do the WTI / Brent perps show a short-horizon mean-reversion or momentum
pattern in HOURLY candles that survives the paper broker's costs?  2026-12-25.

Run:  python3 -I research/notes/p1-perp-hourly-mr-2026-12-25.py > research/notes/p1-perp-hourly-mr-2026-12-25.out.txt
Reads only: data/cache/perp_candles.json, data/meta/perp_bars.json, data/meta/perp_tape.json (spread
cross-check only), data/snaps/* (contract size only).  Writes nothing.  Deterministic (fixed seed).

======================================================================================================
PRE-DECLARATION (written BEFORE the first run of this script; nothing below was tuned after seeing data)
======================================================================================================
DATA.  Hourly candles [ts,o,h,l,c,vol], ts = period END (STRATEGY_GUIDE s3).  Price per contract; level =
price/cs (cs read from a snap; crude is 0.01).  Only CLOSES are used for returns: r_i = ln(c_i/c_{i-1}) in
bps, and only when ts_i - ts_{i-1} == 3600 s ("continuous return").  Every other step (daily 22:00-23:00Z
break, the weekly Thursday ~08-11Z pause, holiday and weekend closures) is ONE gap return, never an hourly
move, and is excluded from tests 1, 2, 4, 5.  Session day = UTC date of the candle END ts.
HALVES.  H1 = candle end ts <= 2026-12-10 00:00Z, H2 = after (15 calendar days each).  A lag-k pair, an
event or a trade is assigned to the half of its LATER return / its entry candle.
COSTS.  Paper broker: 12 bps of notional per fill => 24 bps per round trip, plus the spread.  Spread =
mean over perp_bars bars with open==1 and not stale (stale = mid,ref,spread identical to the previous
stored bar) of spread/mid in bps.  Cost wall W = 24 + that mean spread (per perp).  Caveats declared now:
perp_bars holds only ~5 days (not 30), so the spread is measured on those days and ASSUMED constant over
the 30-day candle sample; entry/exit are assumed at the candle close (no slippage, no 50%-of-level cap).
Funding (paper engine: premium (mid-ref)/ref charged per interval at 05Z/13Z/21Z, zero inside 1 bp, longs
pay) is NOT in the net numbers (the premium is observed only on the ~5 bar days); it is measured on the
bars and reported separately as a drag per instant crossed.
BOOTSTRAP.  Day-cluster bootstrap (resample session days with replacement), B = 2000, seed 20261225, 95%
percentile CI.  Day clustering is the 'independent trading days' unit.

T1  Lag-1..lag-4 autocorrelation (Pearson over pairs) of continuous hourly returns; pairs need all k+1
    returns between them continuous.  Per perp, full sample / H1 / H2; n pairs; day-cluster bootstrap CI;
    iid +-1.96/sqrt(n) shown for reference; also the break-even rho = W / mean|r| of events with
    |r| > 1.5 trailing sd (linear conditional-mean approximation) to compare with the CI.
T2  Event study.  Trailing sd s_i = RMS of the previous 48 continuous hourly returns (needs >= 24; the return
    at i is excluded).  Event at candle i if continuous and |r_i| > k*s_i, k in {1.5, 2.0}.  Outcome
    f_h = ln(c_{i+h}/c_i) in bps, h in {1, 4}, requires candles i+1..i+h continuous (events whose forward
    window crosses a gap are dropped and COUNTED).  Reversal = -sign(r_i)*f_h, continuation = +sign(r_i)*f_h.
    Report n (all events), n non-overlapping (greedy, next entry index >= previous exit index), distinct
    session days, mean (bps) with day-cluster CI, hit rate, for full / H1 / H2, both perps.  16 cells x 3.
T3  Reopen.  For each closure reopen (candle i with ts_i - ts_{i-1} > 3600): weekend/holiday class =
    gap >= 24 h (primary; n = number of weekend reopens in the sample, stated plainly, UNDERPOWERED when
    < 10); daily-break class = gap exactly 7200 s ending 00:00Z (secondary, declared now).  y = ln(c_{i+3}/o_i)
    (first 4 open hours; candles i..i+3 contiguous).  Predictors: (a) the OTHER crude perp's closed-period
    move ln(o/c_prev) over the same closure, (b) own closed-period move, (c) previous session's last-4h move
    ln(c_{i-1}/c_{i-5}) (candles i-5..i-1 contiguous).  Report Pearson r, OLS slope (bps/bp), mean reversal
    -sign(x)*y with CI (secondary class only; weekend n is too small for a CI), and the raw table.
    Entry at the first candle's OPEN is optimistic (opening book is wide); this test yields no trading rule.
T4  Mean hourly continuous return by UTC end-hour (0..22) and by end-ts weekday, per half and full, with
    naive t = mean/(sd/sqrt n).  A bucket is a rule CANDIDATE only if same sign in both halves, |t| >= 2 in
    each half, n >= 10 in each half; it would then still have to beat W.  Also Pearson r between the H1 and
    H2 bucket means and the number of candidates expected by chance (normal approx).
T5  Walk-forward.  Rule: at candle i with an event as in T2 (k, h), open a position at c_i, close at c_{i+h};
    at most one position per perp (greedy non-overlap).  Exactly THREE variants (recorded here, no others
    run): V1 (k=1.5,h=1), V2 (k=2.0,h=1), V3 (k=2.0,h=4); each with a direction in {fade, follow}.  Net =
    dir*f_h - W.  TRAIN on H1 only: pick the (variant, direction) with the highest mean net among combos with
    >= 10 H1 trades; if none has mean net > 0 the walk-forward says NO TRADE.  APPLY ONCE to H2 (no
    re-fitting).  Report trades, distinct trading days, mean net bps/trade with CI, hit rate (net>0 and
    gross>0).  All 6 combos x 2 halves x 2 perps are printed for the record; only the H1-picked one counts.
GATE (an effect counts only if ALL hold): in BOTH halves the signed gross mean >= W AND the day-cluster 95%
CI lower bound of the NET mean > 0 AND >= 10 distinct trading days in that half AND same direction in
both halves.  Else: NO EDGE if the 95% CI upper bound of the best-direction gross mean is below W in the
full sample (a wall-beating effect is excluded); UNDERPOWERED if the CI cannot exclude W.  Multiplicity
is NOT corrected in the CIs (the number of cells is printed so the reader can apply it).
VERDICT RULE for the whole note: EDGE only if some test passes the gate; NO EDGE if T1/T2/T5 all exclude a
wall-beating effect; otherwise UNDERPOWERED.
======================================================================================================
AMENDMENT 1 (written AFTER run 1; run 1's output is reproduced unchanged inside the current output apart from
the items below, and was kept as a scratch copy to diff against).  Nothing here changes a pre-declared test,
threshold, variant, split, gate or verdict rule; these are extra DESCRIPTIVE lines, added because run 1
raised the questions, and they are labelled "A-" in the output:
  A1  The line "stress with p90 spread" printed in run 1 was mislabelled (p90 is below the mean because a few
      very wide bars lift the mean); replaced by the wall computed with the MEDIAN spread, a sensitivity.
  A2  Power lines for the 8 full-sample T2 cells: per-event sd, bootstrap se, minimum detectable mean at 80%
      power (2.8 se) and the number of events needed to detect a true NET +5 bps/trade (2.8*sd/5)^2.
  A3  T3 diagnostic: run 1 showed the daily-break own-gap predictor correlating NEGATIVELY with y = ln(c[i+3]/o[i]).
      Both contain ln(o[i]) with opposite signs, so a noisy first print makes that mechanical.  A3 recomputes
      the same correlations with y2 = ln(c[i+3]/c[i]) (first open hour excluded, no shared term).  Also counts
      reopens whose candle open equals the previous close exactly (a carried, not traded, price).
  A4  T4: lists buckets with full-sample |t| >= 2 (descriptive near-misses) next to W.
No new rule variant was run; T5 still has exactly V1, V2, V3.  The T2 cell (k=1.5, h=4) that run 1 showed as the
nearest miss is NOT a T5 variant and was not turned into one (3-variant cap).
======================================================================================================
"""
import os
import sys
import json
import math
import random
import hashlib
import glob
import gzip
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def P(*a):
    return os.path.join(ROOT, *a)


TICKERS = ["KXWTIFUTURE", "KXBRENTFUTURE"]
SHORT = {"KXWTIFUTURE": "WTI", "KXBRENTFUTURE": "BRENT"}
FEE_RT = 24.0
SPLIT = datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc).timestamp()
B = 2000
SEED = 20261225
WIN, MINHIST = 48, 24
VARIANTS = [("V1", 1.5, 1), ("V2", 2.0, 1), ("V3", 2.0, 4)]
NOTES = []


def D(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%MZ")


def DD(day):
    return datetime.fromtimestamp(day * 86400, timezone.utc).strftime("%m-%d")


def mean(x):
    return sum(x) / len(x)


def sd(x):
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sxx * syy)


def slope(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    return None if sxx == 0 else sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx


def f1(v, w=7, d=2):
    return " " * (w - 3) + "n/a" if v is None else f"{v:{w}.{d}f}"


def boot_mean_ci(vals, days):
    """Day-cluster bootstrap CI of the mean (ratio estimator over resampled days)."""
    g = {}
    for v, d in zip(vals, days):
        g.setdefault(d, []).append(v)
    keys = sorted(g)
    sums = [sum(g[k]) for k in keys]
    cnts = [len(g[k]) for k in keys]
    rng = random.Random(SEED)
    m = len(keys)
    out = []
    for _ in range(B):
        s = c = 0
        for _ in range(m):
            j = rng.randrange(m)
            s += sums[j]
            c += cnts[j]
        out.append(s / c)
    out.sort()
    return out[int(0.025 * B)], out[int(0.975 * B) - 1]


def boot_corr_ci(x, y, days):
    g = {}
    for a, b, d in zip(x, y, days):
        s = g.setdefault(d, [0, 0.0, 0.0, 0.0, 0.0, 0.0])
        s[0] += 1
        s[1] += a
        s[2] += b
        s[3] += a * a
        s[4] += b * b
        s[5] += a * b
    keys = sorted(g)
    m = len(keys)
    rng = random.Random(SEED)
    out = []
    for _ in range(B):
        n = sx = sy = sxx = syy = sxy = 0.0
        for _ in range(m):
            s = g[keys[rng.randrange(m)]]
            n += s[0]
            sx += s[1]
            sy += s[2]
            sxx += s[3]
            syy += s[4]
            sxy += s[5]
        den = (n * sxx - sx * sx) * (n * syy - sy * sy)
        if den > 0:
            out.append((n * sxy - sx * sy) / math.sqrt(den))
    out.sort()
    k = len(out)
    return out[int(0.025 * k)], out[int(0.975 * k) - 1]


# ---------------------------------------------------------------- data
def fingerprint(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:12]


class Series:
    def __init__(self, tk, rows):
        rows = sorted(rows, key=lambda r: r[0])
        self.tk = tk
        self.T = [r[0] for r in rows]
        self.O = [r[1] for r in rows]
        self.H = [r[2] for r in rows]
        self.L = [r[3] for r in rows]
        self.C = [r[4] for r in rows]
        self.V = [r[5] for r in rows]
        n = self.n = len(rows)
        assert all(b > a for a, b in zip(self.T, self.T[1:])), "timestamps not strictly increasing"
        assert all(c > 0 for c in self.C)
        self.cont = [False] * n
        self.ret = [None] * n
        for i in range(1, n):
            if self.T[i] - self.T[i - 1] == 3600:
                self.cont[i] = True
                self.ret[i] = math.log(self.C[i] / self.C[i - 1]) * 1e4
        self.day = [int(t // 86400) for t in self.T]
        self.half = [1 if t <= SPLIT else 2 for t in self.T]

    def run_ok(self, a, b):
        """True if candles a..b are contiguous hourly (all steps 3600)."""
        if a < 0 or b >= self.n:
            return False
        return all(self.T[j] - self.T[j - 1] == 3600 for j in range(a + 1, b + 1))


def load():
    cpath = P("data", "cache", "perp_candles.json")
    bpath = P("data", "meta", "perp_bars.json")
    tpath = P("data", "meta", "perp_tape.json")
    cand = json.load(open(cpath))
    bars = json.load(open(bpath))
    tape = json.load(open(tpath))
    ser = {tk: Series(tk, cand["candles"][tk]) for tk in TICKERS}
    return cand, bars, tape, ser, (cpath, bpath, tpath)


def contract_size():
    for f in sorted(glob.glob(P("data", "snaps", "*", "*.json.gz"))):
        try:
            d = json.load(gzip.open(f, "rt"))
            out = {}
            for tk in TICKERS:
                out[tk] = d["perps"]["P:" + tk]["cs"]
            return out, os.path.relpath(f, ROOT)
        except Exception:
            continue
    return {tk: 0.01 for tk in TICKERS}, "FALLBACK 0.01 (no snap readable)"


# ---------------------------------------------------------------- spreads, funding (bars)
def bar_info(bars, tk):
    rows = bars[tk]
    use, allrows = [], []
    for i, r in enumerate(rows):
        op = r[4] == 1
        stale = op and i > 0 and rows[i - 1][1:4] == r[1:4]
        allrows.append((r[0], r[1], r[2], r[3], op, stale))
        if op and not stale:
            use.append(r[3] / r[1] * 1e4)
    return rows, allrows, use


def pct(x, q):
    s = sorted(x)
    return s[min(len(s) - 1, int(q * len(s)))]


def funding_stats(rows):
    """Paper-engine premium at 05/13/21Z instants from the bar whose slot ENDS at the instant."""
    by_ts = {r[0]: r for r in rows}
    t0, t1 = rows[0][0], rows[-1][0]
    day0 = int(t0 // 86400)
    rates = []
    for d in range(day0, int(t1 // 86400) + 2):
        for h in (5, 13, 21):
            inst = d * 86400 + h * 3600
            r = by_ts.get(inst - 1800)
            if r is None or r[4] != 1:
                continue
            prem = (r[1] - r[2]) / r[2]
            if abs(prem) <= 1e-4:
                prem = 0.0
            rates.append(max(-0.02, min(0.02, prem)) * 1e4)
    return rates


# ---------------------------------------------------------------- events
def events(S, k, h):
    ev, hist, trig, dropped = [], [], 0, 0
    for i in range(1, S.n):
        if not S.cont[i]:
            continue
        r = S.ret[i]
        if len(hist) >= MINHIST:
            w = hist[-WIN:]
            sig = math.sqrt(sum(v * v for v in w) / len(w))
            if abs(r) > k * sig:
                trig += 1
                if S.run_ok(i, i + h):
                    f = math.log(S.C[i + h] / S.C[i]) * 1e4
                    ev.append({"i": i, "s": 1 if r > 0 else -1, "r": r, "thr": k * sig, "f": f,
                               "day": S.day[i], "half": S.half[i]})
                else:
                    dropped += 1
        hist.append(r)
    return ev, trig, dropped


def non_overlap(ev, h):
    out, last = [], -10 ** 9
    for e in ev:
        if e["i"] >= last:
            out.append(e)
            last = e["i"] + h
    return out


def hsel(ev, half):
    return ev if half is None else [e for e in ev if e["half"] == half]


# ================================================================ main
def main():
    cand, bars, tape, ser, paths = load()
    cs, cs_src = contract_size()
    print("P1 perp hourly mean-reversion / momentum study, 2026-12-25 (python3 -I, deterministic, seed %d, B=%d)" % (SEED, B))
    print("files (sha256[:12]):", ", ".join(f"{os.path.basename(p)}={fingerprint(p)}" for p in paths))
    print("contract size from", cs_src, ":", cs)
    print("candle cache ts:", D(cand["ts"]), "err:", cand["err"])
    print("split H1/H2 at", datetime.fromtimestamp(SPLIT, timezone.utc).strftime("%Y-%m-%d %H:%MZ"))

    # ---------- 0 data audit
    print("\n=== 0. DATA AUDIT ===")
    wall = {}
    spread_mean = {}
    bar_use = {}
    for tk in TICKERS:
        S = ser[tk]
        ncont = sum(S.cont)
        gaps = [(S.T[i - 1], S.T[i]) for i in range(1, S.n) if not S.cont[i]]
        assert ncont + len(gaps) == S.n - 1
        kinds = {}
        for a, b in gaps:
            dtt = b - a
            kind = "weekend/long>=24h" if dtt >= 86400 else ("daily-break 2h" if dtt == 7200 and b % 86400 == 0 else "other(%dh)" % (dtt // 3600))
            kinds[kind] = kinds.get(kind, 0) + 1
        zero = sum(1 for i in range(1, S.n) if S.cont[i] and S.ret[i] == 0.0)
        flat = sum(1 for i in range(S.n) if S.H[i] == S.L[i])
        rets = [S.ret[i] for i in range(1, S.n) if S.cont[i]]
        print(f"{SHORT[tk]}: {S.n} candles {D(S.T[0])} .. {D(S.T[-1])}; level last close {S.C[-1] / cs[tk]:.2f}; continuous returns {ncont}; gap returns {len(gaps)} {kinds}")
        print(f"   zero-return continuous hours {zero}, flat (h==l) candles {flat}; hourly sd {sd(rets):.1f} bps, max|r| {max(abs(v) for v in rets):.1f} bps; "
              f"H1 cont {sum(1 for i in range(S.n) if S.cont[i] and S.half[i] == 1)}, H2 cont {sum(1 for i in range(S.n) if S.cont[i] and S.half[i] == 2)}; "
              f"session days H1 {len({S.day[i] for i in range(S.n) if S.cont[i] and S.half[i] == 1})}, H2 {len({S.day[i] for i in range(S.n) if S.cont[i] and S.half[i] == 2})}")
        rows, allrows, use = bar_info(bars, tk)
        bar_use[tk] = (rows, allrows, use)
        n = len(use)
        spread_mean[tk] = mean(use)
        wall[tk] = FEE_RT + spread_mean[tk]
        print(f"   perp_bars: {len(rows)} bars {D(rows[0][0])}..{D(rows[-1][0])}, open {sum(1 for r in rows if r[4] == 1)}, "
              f"usable (open, not stale) {n}; spread bps mean {spread_mean[tk]:.2f} median {pct(use, .5):.2f} p10 {pct(use, .1):.2f} p90 {pct(use, .9):.2f} max {max(use):.2f}")
        print(f"   COST WALL W = 24 + {spread_mean[tk]:.2f} = {wall[tk]:.2f} bps per round trip (A1 sensitivity, median spread: {FEE_RT + pct(use, .5):.2f}; p90 spread: {FEE_RT + pct(use, .9):.2f}; the mean is lifted by a few very wide bars)")
        sp_tape = tape["_spread"][tk]
        last_mid = [r for r in tape[tk]][-1]
        print(f"   cross-check perp_tape _spread[{SHORT[tk]}] = {sp_tape} per contract = {sp_tape / S.C[-1] * 1e4:.2f} bps of last candle close")
    # alignment check: candle close at ts t vs bar mid of slot start t-1800 (last tick before t) vs placebo slots
    print("\nTimestamp-convention check (candle close at ts t vs bar mid, open non-stale bars; median |diff| bps; the true alignment should be smallest):")
    for tk in TICKERS:
        S = ser[tk]
        rows, allrows, use = bar_use[tk]
        bm = {r[0]: r for r in allrows if r[4] and not r[5]}
        res = {}
        for off, lab in ((-1800, "slot t-30m (matches 'ts=END')"), (0, "slot t (placebo, 30m later)"), (-5400, "slot t-90m (placebo, 90m earlier)")):
            diffs = []
            for i in range(S.n):
                b = bm.get(S.T[i] + off)
                if b:
                    diffs.append(abs(math.log(S.C[i] / b[1])) * 1e4)
            res[lab] = (len(diffs), pct(diffs, .5) if diffs else None, mean(diffs) if diffs else None)
        for lab, (n, md, mn) in res.items():
            print(f"   {SHORT[tk]:5s} {lab:36s} n={n:3d} median {f1(md)} mean {f1(mn)}")

    # ---------- funding
    print("\nFunding premium at 05Z/13Z/21Z instants (paper-engine rule on open bars; bps per interval, + = longs pay):")
    for tk in TICKERS:
        rates = funding_stats(bar_use[tk][0])
        nz = [r for r in rates if r != 0]
        print(f"   {SHORT[tk]:5s} instants with open bar {len(rates)}, nonzero {len(nz)}, mean {mean(rates):.2f}, mean|.| {mean([abs(r) for r in rates]):.2f}, min {min(rates):.1f}, max {max(rates):.1f}  (NOT in net numbers; ~14 instants, ~5 days)")

    # ---------- T1
    print("\n=== T1. AUTOCORRELATION of continuous hourly returns (Pearson over pairs; CI = day-cluster bootstrap) ===")
    t1cells = {}
    for tk in TICKERS:
        S = ser[tk]
        ev15, _, _ = events(S, 1.5, 1)
        mabs = mean([abs(e["r"]) for e in ev15])
        be = wall[tk] / mabs
        print(f"{SHORT[tk]}: break-even rho (linear approx) = W/mean|r| of >1.5sd events = {wall[tk]:.1f}/{mabs:.1f} = {be:.2f}")
        for lag in (1, 2, 3, 4):
            line = []
            for lab, half in (("full", None), ("H1", 1), ("H2", 2)):
                xs, ys, ds = [], [], []
                for i in range(lag + 1, S.n):
                    if half and S.half[i] != half:
                        continue
                    if all(S.cont[j] for j in range(i - lag, i + 1)):
                        xs.append(S.ret[i - lag])
                        ys.append(S.ret[i])
                        ds.append(S.day[i])
                r = pearson(xs, ys)
                lo, hi = boot_corr_ci(xs, ys, ds)
                t1cells[(tk, lag, lab)] = (r, lo, hi, len(xs))
                line.append(f"{lab}: n={len(xs):3d} rho={r:+.3f} CI[{lo:+.3f},{hi:+.3f}] iid+-{1.96 / math.sqrt(len(xs)):.3f} days={len(set(ds))}")
            print(f"  {SHORT[tk]:5s} lag{lag}  " + " | ".join(line))
    n_t1_excl = sum(1 for (tk, lag, lab), (r, lo, hi, n) in t1cells.items() if lo > 0 or hi < 0)
    print(f"T1 summary: {len(t1cells)} cells, {n_t1_excl} with a 95% CI excluding 0 (expected by chance ~{0.05 * len(t1cells):.1f}); "
          f"largest |rho| {max(abs(v[0]) for v in t1cells.values()):.3f} vs break-even rho {min(wall[t] / mean([abs(e['r']) for e in events(ser[t], 1.5, 1)[0]]) for t in TICKERS):.2f}")

    # ---------- T2
    print("\n=== T2. EVENT STUDY: signed next-h return after an hourly move beyond k trailing sd (bps) ===")
    print("rev = -sign(r)*f_h (profit of fading), cont = -rev. CI = day-cluster bootstrap of rev. W = wall. hit = share of events with rev>0. n_no = non-overlapping events")
    t2 = {}
    for tk in TICKERS:
        S = ser[tk]
        for k in (1.5, 2.0):
            for h in (1, 4):
                ev, trig, drop = events(S, k, h)
                print(f"{SHORT[tk]} k={k} h={h}: triggers {trig}, dropped for forward gap {drop}, kept {len(ev)}, mean threshold {mean([e['thr'] for e in ev]):.1f} bps, mean|r| {mean([abs(e['r']) for e in ev]):.1f} bps, W={wall[tk]:.1f}")
                for lab, half in (("full", None), ("H1", 1), ("H2", 2)):
                    es = hsel(ev, half)
                    nn = non_overlap(es, h)
                    if len(es) < 2:
                        print(f"    {lab:4s} n={len(es)} (too few)")
                        t2[(tk, k, h, lab)] = None
                        continue
                    rev = [-e["s"] * e["f"] for e in es]
                    lo, hi = boot_mean_ci(rev, [e["day"] for e in es])
                    m = mean(rev)
                    revn = [-e["s"] * e["f"] for e in nn]
                    mn = mean(revn) if revn else None
                    days = len({e["day"] for e in es})
                    hit = sum(1 for v in rev if v > 0) / len(rev)
                    best_hi = max(hi, -lo)
                    t2[(tk, k, h, lab)] = dict(n=len(es), nn=len(nn), days=days, m=m, lo=lo, hi=hi, best_hi=best_hi, hit=hit)
                    print(f"    {lab:4s} n={len(es):3d} n_no={len(nn):3d} days={days:2d} | rev mean {m:+7.2f} CI[{lo:+7.2f},{hi:+7.2f}] hit {hit:.2f} | cont mean {-m:+7.2f} | n_no rev mean {f1(mn)} | net(best dir)={abs(m) - wall[tk]:+7.2f}")
    # gate
    print("T2 gate per (perp,k,h): both halves |mean| >= W, same direction, CI of NET (|mean|-W side) lower bound > 0 in each half, days >= 10 in each half")
    t2_pass = 0
    t2_excl = 0
    t2_cells = 0
    for tk in TICKERS:
        for k in (1.5, 2.0):
            for h in (1, 4):
                c1, c2, cf = t2.get((tk, k, h, "H1")), t2.get((tk, k, h, "H2")), t2.get((tk, k, h, "full"))
                t2_cells += 1
                ok = False
                if c1 and c2:
                    sg = 1 if c1["m"] > 0 else -1
                    ok = (c1["m"] * sg >= wall[tk] and c2["m"] * sg >= wall[tk] and c2["m"] * c1["m"] > 0
                          and ((c1["lo"] if sg > 0 else -c1["hi"]) - wall[tk] > 0) and ((c2["lo"] if sg > 0 else -c2["hi"]) - wall[tk] > 0)
                          and c1["days"] >= 10 and c2["days"] >= 10)
                excl = cf is not None and cf["best_hi"] < wall[tk]
                t2_pass += ok
                t2_excl += excl
                print(f"   {SHORT[tk]:5s} k={k} h={h}: PASS={ok}  full-sample best-direction CI upper bound {cf['best_hi']:+.1f} vs W {wall[tk]:.1f} -> wall-beating effect excluded: {excl}" if cf else f"   {SHORT[tk]} k={k} h={h}: no data")
    print(f"T2 summary: {t2_pass} of {t2_cells} cells pass the gate; {t2_excl} of {t2_cells} have a full-sample CI that excludes a wall-beating effect")
    print("A2 power (descriptive): per cell, full sample: sd of rev per event, bootstrap se of the mean, MDE80 = 2.8*se, events needed to detect a true NET +5 bps (2.8*sd/5)^2, events per session day, session days needed")
    for tk in TICKERS:
        S = ser[tk]
        nsess = len({S.day[i] for i in range(S.n) if S.cont[i]})
        for k in (1.5, 2.0):
            for h in (1, 4):
                ev, _, _ = events(S, k, h)
                rev = [-e["s"] * e["f"] for e in ev]
                lo, hi = boot_mean_ci(rev, [e["day"] for e in ev])
                se = (hi - lo) / 3.92
                sdv = sd(rev)
                need = (2.8 * sdv / 5.0) ** 2
                per_day = len(ev) / nsess
                print(f"   {SHORT[tk]:5s} k={k} h={h}: n={len(ev)} sd/event {sdv:6.1f} se {se:5.1f} MDE80 {2.8 * se:5.1f} bps (W={wall[tk]:.1f}) | events for net +5: {need:7.0f} = {need / per_day:6.0f} session days at {per_day:.2f}/day")

    # ---------- T3
    print("\n=== T3. REOPEN: first 4 open hours' return y = ln(c[i+3]/o[i]) vs predictors (bps) ===")
    A, Bk = ser["KXWTIFUTURE"], ser["KXBRENTFUTURE"]
    idx = {tk: {t: i for i, t in enumerate(ser[tk].T)} for tk in TICKERS}
    t3rows = {}
    for tk, ot in (("KXWTIFUTURE", "KXBRENTFUTURE"), ("KXBRENTFUTURE", "KXWTIFUTURE")):
        S, O = ser[tk], ser[ot]
        rows = {"weekend": [], "break": []}
        other_kinds = 0
        for i in range(1, S.n):
            dtt = S.T[i] - S.T[i - 1]
            if dtt == 3600:
                continue
            if dtt >= 86400:
                cls = "weekend"
            elif dtt == 7200 and S.T[i] % 86400 == 0:
                cls = "break"
            else:
                other_kinds += 1
                continue
            if not (S.run_ok(i, i + 3) and S.run_ok(i - 5, i - 1)):
                continue
            j = idx[ot].get(S.T[i])
            if j is None or j < 1 or O.T[j] - O.T[j - 1] != dtt:
                continue
            y = math.log(S.C[i + 3] / S.O[i]) * 1e4
            own = math.log(S.O[i] / S.C[i - 1]) * 1e4
            oth = math.log(O.O[j] / O.C[j - 1]) * 1e4
            prev4 = math.log(S.C[i - 1] / S.C[i - 5]) * 1e4
            rows[cls].append(dict(ts=S.T[i], pts=S.T[i - 1], y=y, own=own, oth=oth, prev4=prev4, day=S.day[i]))
        t3rows[tk] = rows
        print(f"{SHORT[tk]}: reopens usable: weekend/holiday>=24h n={len(rows['weekend'])}, daily-break n={len(rows['break'])}; other gap types not tested: {other_kinds}")
        print("  weekend/holiday reopens (bps): closure end | y(first4h) | own gap | other-perp gap | prev session last 4h")
        for r in rows["weekend"]:
            print(f"    reopen {D(r['ts'])} (last close {D(r['pts'])}) y={r['y']:+7.1f} own={r['own']:+7.1f} other={r['oth']:+7.1f} prev4={r['prev4']:+7.1f}")
        for cls in ("weekend", "break"):
            rs = rows[cls]
            n = len(rs)
            flag = "  [n<10: UNDERPOWERED, descriptive only]" if n < 10 else ""
            print(f"  {cls}: n={n}{flag}")
            for lab, key in (("other-perp gap", "oth"), ("own gap", "own"), ("prev-session last 4h", "prev4")):
                xs = [r[key] for r in rs]
                ys = [r["y"] for r in rs]
                r_ = pearson(xs, ys)
                b_ = slope(xs, ys)
                agree = sum(1 for a, b in zip(xs, ys) if a * b > 0)
                rev = [-(1 if a > 0 else -1) * b for a, b in zip(xs, ys) if a != 0]
                if cls == "break" and n >= 10:
                    lo, hi = boot_corr_ci(xs, ys, [r["day"] for r in rs])
                    rl, rh = boot_mean_ci(rev, [r["day"] for r in rs if r[key] != 0])
                    print(f"    y vs {lab:22s}: r={f1(r_, 6, 3)} CI[{lo:+.3f},{hi:+.3f}] slope={f1(b_, 6, 3)} same-sign {agree}/{n}; mean reversal profit {mean(rev):+.1f} CI[{rl:+.1f},{rh:+.1f}] vs W {wall[tk]:.1f}")
                else:
                    print(f"    y vs {lab:22s}: r={f1(r_, 6, 3)} slope={f1(b_, 6, 3)} same-sign {agree}/{n}; mean reversal profit {f1(mean(rev) if rev else None)} (no CI, n too small)")
    # reopen spread from bars
    print("Reopen spread in perp_bars (first open bars after a closed run; bps of mid; bars exist only from the 12-19 session):")
    for tk in TICKERS:
        rows = bar_use[tk][1]
        out = []
        for i in range(1, len(rows)):
            if rows[i][4] and not rows[i - 1][4]:
                j = i
                sps = []
                while j < len(rows) and rows[j][4] and len(sps) < 3:
                    sps.append(rows[j][3] / rows[j][1] * 1e4)
                    j += 1
                out.append((rows[i][0], sps))
        print(f"   {SHORT[tk]:5s} " + "; ".join(f"{D(t)}: " + "/".join(f"{s:.1f}" for s in sp) for t, sp in out))
        print(f"          open-session usable-bar mean {spread_mean[tk]:.2f} bps")

    print("A3 diagnostic (post-hoc, descriptive): y2 = ln(c[i+3]/c[i]) in bps (excludes the first open hour; no shared ln(o[i]) term)")
    for tk in TICKERS:
        S = ser[tk]
        for cls in ("weekend", "break"):
            rs = t3rows[tk][cls]
            ys2 = []
            carried = 0
            for r in rs:
                i = idx[tk][r["ts"]]
                ys2.append(math.log(S.C[i + 3] / S.C[i]) * 1e4)
                carried += 1 if S.O[i] == S.C[i - 1] else 0
            line = f"   {SHORT[tk]:5s} {cls:7s} n={len(rs)} reopens with candle open == previous close exactly: {carried};"
            for lab, key in (("other gap", "oth"), ("own gap", "own"), ("prev4", "prev4")):
                xs = [r[key] for r in rs]
                r_ = pearson(xs, ys2)
                if cls == "break" and len(rs) >= 10:
                    lo, hi = boot_corr_ci(xs, ys2, [r["day"] for r in rs])
                    line += f" y2~{lab} r={f1(r_, 6, 3)} CI[{lo:+.3f},{hi:+.3f}];"
                else:
                    line += f" y2~{lab} r={f1(r_, 6, 3)};"
            print(line)

    # ---------- T4
    print("\n=== T4. HOUR-OF-DAY and WEEKDAY mean continuous hourly return (bps; naive t) ===")
    exp_chance = 0.0455 ** 2 / 2
    for tk in TICKERS:
        S = ser[tk]
        for title, keyf, keys in (("UTC end-hour", lambda i: int(S.T[i] // 3600 % 24), list(range(23))),
                                  ("weekday of end ts (0=Mon)", lambda i: datetime.fromtimestamp(S.T[i], timezone.utc).weekday(), list(range(7)))):
            print(f"{SHORT[tk]} by {title}: key | H1 n mean t | H2 n mean t | full n mean t | stable-candidate")
            m1s, m2s = [], []
            cands = []
            for kx in keys:
                cells = []
                for half in (1, 2, None):
                    v = [S.ret[i] for i in range(1, S.n) if S.cont[i] and keyf(i) == kx and (half is None or S.half[i] == half)]
                    if len(v) >= 2 and sd(v) > 0:
                        cells.append((len(v), mean(v), mean(v) / (sd(v) / math.sqrt(len(v)))))
                    else:
                        cells.append((len(v), None if not v else mean(v), None))
                (n1, a1, t1_), (n2, a2, t2_), (nf, af, tf) = cells
                cand_ok = (t1_ is not None and t2_ is not None and a1 * a2 > 0 and abs(t1_) >= 2 and abs(t2_) >= 2 and n1 >= 10 and n2 >= 10)
                if a1 is not None and a2 is not None and n1 >= 3 and n2 >= 3:
                    m1s.append(a1)
                    m2s.append(a2)
                if cand_ok:
                    cands.append(kx)
                if nf:
                    print(f"   {kx:2d} | {n1:3d} {f1(a1, 7, 1)} {f1(t1_, 5, 1)} | {n2:3d} {f1(a2, 7, 1)} {f1(t2_, 5, 1)} | {nf:3d} {f1(af, 7, 1)} {f1(tf, 5, 1)} | {'CANDIDATE' if cand_ok else ''}")
            rr = pearson(m1s, m2s)
            print(f"   buckets used for H1-H2 comparison {len(m1s)}; Pearson r between H1 and H2 bucket means = {f1(rr, 6, 3)} (null ~0 +-{1 / math.sqrt(max(1, len(m1s) - 1)):.2f}); candidates {cands}; expected by chance ~{exp_chance * len(keys):.3f}")

    print("A4 near-misses (descriptive): UTC end-hour buckets with full-sample |t| >= 2, by perp (mean bps, t, n), vs W")
    for tk in TICKERS:
        S = ser[tk]
        out = []
        for kx in range(23):
            v = [S.ret[i] for i in range(1, S.n) if S.cont[i] and int(S.T[i] // 3600 % 24) == kx]
            if len(v) >= 10 and sd(v) > 0:
                t_ = mean(v) / (sd(v) / math.sqrt(len(v)))
                if abs(t_) >= 2:
                    out.append(f"h{kx}: {mean(v):+.1f} t={t_:.1f} n={len(v)}")
        print(f"   {SHORT[tk]:5s} W={wall[tk]:.1f}: " + "; ".join(out))

    # ---------- T5
    print("\n=== T5. WALK-FORWARD: train on H1, apply once to H2 (net of W = 24 + mean open spread; funding excluded) ===")
    print("variants recorded (the only ones run): " + ", ".join(f"{n}(k={k},h={h})" for n, k, h in VARIANTS) + "; directions fade/follow")
    t5pick = {}
    for tk in TICKERS:
        S = ser[tk]
        W = wall[tk]
        res = {}
        for name, k, h in VARIANTS:
            ev, _, _ = events(S, k, h)
            for half in (1, 2):
                nn = non_overlap(hsel(ev, half), h)
                for dr, sgn in (("fade", -1), ("follow", 1)):
                    gross = [sgn * e["s"] * e["f"] for e in nn]
                    net = [g - W for g in gross]
                    res[(name, dr, half)] = dict(n=len(nn), days=len({e["day"] for e in nn}), dayl=[e["day"] for e in nn], gross=gross, net=net)
        print(f"{SHORT[tk]} W={W:.2f}: variant direction half | trades days | gross mean | net mean CI | hit(net>0) hit(gross>0)")
        for name, k, h in VARIANTS:
            for dr in ("fade", "follow"):
                for half in (1, 2):
                    r = res[(name, dr, half)]
                    if r["n"] >= 2:
                        lo, hi = boot_mean_ci(r["net"], r["dayl"])
                        print(f"   {name} {dr:6s} H{half}: trades {r['n']:3d} days {r['days']:2d} | gross {mean(r['gross']):+7.2f} | net {mean(r['net']):+7.2f} CI[{lo:+7.2f},{hi:+7.2f}] | hit net {sum(1 for v in r['net'] if v > 0) / r['n']:.2f} gross {sum(1 for v in r['gross'] if v > 0) / r['n']:.2f}")
                    else:
                        print(f"   {name} {dr:6s} H{half}: trades {r['n']} (too few)")
        elig = [(mean(res[(nm, dr, 1)]["net"]), nm, dr) for nm, k, h in VARIANTS for dr in ("fade", "follow") if res[(nm, dr, 1)]["n"] >= 10]
        if not elig:
            print("   TRAIN: no combo has >= 10 H1 trades -> NO RULE")
            t5pick[tk] = None
            continue
        best = max(elig)
        print(f"   TRAIN (H1 only): best mean net = {best[0]:+.2f} bps/trade for {best[1]} {best[2]}; combos with >=10 H1 trades: {len(elig)}")
        if best[0] <= 0:
            print("   TRAIN verdict: NO combo has positive H1 net -> walk-forward says NO TRADE (nothing to apply).")
            r = res[(best[1], best[2], 2)]
            lo, hi = boot_mean_ci(r["net"], r["dayl"])
            print(f"   (information only, NOT a pass) best-by-train combo applied to H2: trades {r['n']} days {r['days']} net {mean(r['net']):+.2f} CI[{lo:+.2f},{hi:+.2f}] gross {mean(r['gross']):+.2f} hit net {sum(1 for v in r['net'] if v > 0) / max(1, r['n']):.2f} hit gross {sum(1 for v in r['gross'] if v > 0) / max(1, r['n']):.2f}")
            t5pick[tk] = ("notrade", best, r)
        else:
            r = res[(best[1], best[2], 2)]
            lo, hi = boot_mean_ci(r["net"], r["dayl"])
            ok = mean(r["net"]) > 0 and lo > 0 and r["days"] >= 10
            print(f"   APPLY ONCE to H2: {best[1]} {best[2]}: trades {r['n']} days {r['days']} net {mean(r['net']):+.2f} CI[{lo:+.2f},{hi:+.2f}] gross {mean(r['gross']):+.2f} hit net {sum(1 for v in r['net'] if v > 0) / max(1, r['n']):.2f} hit gross {sum(1 for v in r['gross'] if v > 0) / max(1, r['n']):.2f}  PASS={ok}")
            t5pick[tk] = ("trade", best, r, ok)

    # ---------- summary
    print("\n=== SUMMARY OF GATES (computed above, not typed) ===")
    print(f"T1: {n_t1_excl}/{len(t1cells)} autocorrelation CIs exclude 0 (chance ~{0.05 * len(t1cells):.1f}).")
    print(f"T2: {t2_pass}/{t2_cells} cells pass; {t2_excl}/{t2_cells} CIs exclude a wall-beating effect (full sample).")
    for tk in TICKERS:
        p = t5pick[tk]
        if p is None:
            print(f"T5 {SHORT[tk]}: no rule")
        elif p[0] == "notrade":
            print(f"T5 {SHORT[tk]}: NO TRADE after training (best H1 net {p[1][0]:+.2f} bps/trade)")
        else:
            print(f"T5 {SHORT[tk]}: picked {p[1][1]} {p[1][2]}, H2 pass={p[3]}")
    print("Cells run: T1 24 (2 perps x 4 lags x 3 samples), T2 48 (2x2x2 cells x 3 samples + CI), T3 2 perps x 2 classes x 3 predictors, T4 2 x (23+7) buckets x 3 samples, T5 2 perps x 3 variants x 2 directions x 2 halves.")


if __name__ == "__main__":
    main()
