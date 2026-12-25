#!/usr/bin/env python3
"""P4 month/path ladders vs a daily-print random walk (KXAAAGASM / MAXM / MINM, 2026-12-31). MEASUREMENT, no strategy.

Run from anywhere:  python3 -I research/notes/code/p4_month_path_2026-12-25.py > research/notes/p4-month-path-2026-12-25.out.txt
Read-only: reads data/snaps, data/meta/settle_values.json and the committed AAA history CSV; writes nothing; no network;
no account tools. Deterministic: numpy default_rng(SEED), common random numbers for every Monte Carlo cell.

Sections: 0 inputs  1 history statistics  2 latest-frame model vs quotes  3 leave-one-out ladder fit
          4 model vs ladder over time  5 cell counts.
Look-ahead rule: a print is "known" at a frame only from the engine's settle timestamp of its D ladder (12-20..12-24) or
13:30Z of its date (older rows); nothing after the frame is used. Section 1 uses history through 12-24 only.
"""
import csv
import datetime as dt
import glob
import gzip
import json
import math
import pathlib
import sys

import numpy as np
from scipy import stats as ss
from scipy.special import ndtr, ndtri

ROOT = pathlib.Path(__file__).resolve().parents[3]
SEED = 20261225
N_PATHS = 200000
N_PATHS_T = 40000            # section 4 (many frames)
HIST = ROOT / "research/notes/p4-aaa-history-2026-12-24-d24/gas_prints.csv"
SETTLE = ROOT / "data/meta/settle_values.json"
END = dt.date(2026, 12, 31)
CELLS = {"model": 0, "loo": 0, "time": 0}

sys.path.insert(0, str(ROOT))
from engine.fees import kalshi_fee  # noqa: E402  (read-only import: the fee formula is checked against it below)


def fee100(p, q=100):
    """Per-contract taker fee: ceil_to_cent(0.07*q*p*(1-p))/q (the engine formula, multiplier 1)."""
    if p is None or p <= 0 or p >= 1:
        return 0.0
    raw = 0.07 * q * p * (1 - p)
    return math.ceil(raw * 100 - 1e-9) / 100 / q


assert all(abs(fee100(p, q) - kalshi_fee(p, q) / q) < 1e-12 for p in (0.02, 0.2, 0.5, 0.83, 0.99) for q in (1, 100))


def sec(t):
    print("\n" + "=" * 100 + "\n" + t + "\n" + "=" * 100)


# ------------------------------------------------------------------------------------------------ 0 inputs
sec("0. INPUTS")
rows = list(csv.DictReader(open(HIST)))
SV = json.load(open(SETTLE))
S = {r["date"]: float(r["mid"]) for r in rows}
def _cat(r):
    w = float(r["width"])
    if w == 0:
        return "page-figure"
    if "fixture" in r["source"]:
        return "fixture-%.1fc" % (w * 100)
    return "bin-%.1fc" % (w * 100)


SRC = {r["date"]: _cat(r) for r in rows}
PRINT_TS = {}
for d in range(20, 25):
    k = "K:KXAAAGASD-26DEC%d" % d
    S["2026-12-%d" % d] = SV[k]["v"]            # exact ledger print replaces the 0.5c bin mid
    SRC["2026-12-%d" % d] = "ledger-exact"
    PRINT_TS["2026-12-%d" % d] = SV[k]["ts"]
DS = sorted(S)
V = np.array([S[d] for d in DS])
assert all((dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days == 1 for a, b in zip(DS, DS[1:]))
CH = np.diff(V) * 100.0                          # cents; CH[i] = change INTO DS[i+1]
CHD = DS[1:]
print("history file: %s" % HIST.relative_to(ROOT))
print("series: %d consecutive daily prints %s .. %s (%d changes); last known print %s = %.4f (settle_values.json)"
      % (len(DS), DS[0], DS[-1], len(CH), DS[-1], V[-1]))
cnt = {}
for d in DS:
    cnt[SRC[d]] = cnt.get(SRC[d], 0) + 1
print("row provenance counts:", ", ".join("%s=%d" % (k, cnt[k]) for k in sorted(cnt)))
print("  bin-0.5c / bin-1.0c = Kalshi finalized D-ladder rung bracket (connector public reads, bracket mid used; 1.0c = 10-27, 10-28);")
print("  fixture-* = rows carried from the PASSTHROUGH-405 fixture 12-10..12-18 (0.5-2c brackets: rounding error up to +-1c on those days);")
print("  page-figure = AAA page value quoted in CROSSTENOR-403 (12-19, NOT a ladder result); ledger-exact = data/meta/settle_values.json")
print("  4-decimal prints 12-20..12-24 (replace the bracket mids). The CSV is repo data built from Kalshi settled rungs; no outside source is used.")
print("  NOT used for any number: EIA weekly aggregates (data not in repo), AAA weekly web figures (WebFetch summaries, unverified).")

# ------------------------------------------------------------------------------------------------ 1 history
sec("1. HISTORY: one-day and 6-day changes of the AAA national average (cents)")


def desc(x, label):
    x = np.asarray(x, float)
    q = np.percentile(x, [5, 25, 50, 75, 95])
    print("%-34s n=%3d mean=%+6.2f sd=%5.2f  skew=%+5.2f exkurt=%+5.2f  min=%+6.2f p5=%+5.2f p25=%+5.2f med=%+5.2f p75=%+5.2f p95=%+5.2f max=%+5.2f"
          % (label, len(x), x.mean(), x.std(ddof=1), ss.skew(x, bias=False) if len(x) > 2 else float("nan"),
             ss.kurtosis(x, bias=False) if len(x) > 3 else float("nan"), x.min(), q[0], q[1], q[2], q[3], q[4], x.max()))


def acf(x, k):
    m = x.mean()
    return float(((x[:-k] - m) * (x[k:] - m)).sum() / ((x - m) ** 2).sum())


print("\n1a. one-day change, full sample and sub-periods (changes dated by the later print)")
desc(CH, "all %s..%s" % (CHD[0], CHD[-1]))
idx = lambda a, b: [i for i, d in enumerate(CHD) if a <= d <= b]  # noqa: E731
subs = [("10-28..11-15", "2026-10-28", "2026-11-15"), ("11-16..11-30", "2026-11-16", "2026-11-30"),
        ("12-01..12-14", "2026-12-01", "2026-12-14"), ("12-15..12-24", "2026-12-15", "2026-12-24"),
        ("clean 0.5c-bin era 10-29..12-09", "2026-10-29", "2026-12-09"), ("last 30 changes", CHD[-30], CHD[-1]),
        ("last 14 changes", CHD[-14], CHD[-1])]
for lab, a, b in subs:
    desc(CH[idx(a, b)], lab)
print("up/flat/down days (|c|<0.25 flat): up=%d flat=%d down=%d; largest up %+.2f, largest down %+.2f"
      % ((CH > 0.25).sum(), (np.abs(CH) <= 0.25).sum(), (CH < -0.25).sum(), CH.max(), CH.min()))
print("quantisation: 0.5c bins add roughly sd 0.14c per print (0.2c per change) of pure rounding noise; wide rows add more.")

print("\n1b. stability of the moments across blocks (is the mean or the sd stable enough to use?)")
blocks = [CH[-14 * (k + 1): len(CH) - 14 * k] for k in range(4)][::-1]
bl_lab = [CHD[len(CH) - 14 * (k + 1)] + ".." + CHD[len(CH) - 1 - 14 * k] for k in range(4)][::-1]
for lab, b in zip(bl_lab, blocks):
    print("  block %-24s n=%d mean=%+6.2f sd=%5.2f" % (lab, len(b), b.mean(), b.std(ddof=1)))
pooled = math.sqrt(sum(b.var(ddof=1) for b in blocks) / 4)
print("  pooled within-block sd (4 blocks of 14, the 'within-regime' daily sd) = %.3f c" % pooled)
first, second = CH[: len(CH) // 2], CH[len(CH) // 2:]
t = ss.ttest_ind(first, second, equal_var=False)
lv = ss.levene(first, second)
print("  halves %s..%s vs %s..%s: mean %+.2f vs %+.2f (Welch t=%.2f p=%.2g); sd %.2f vs %.2f (Levene p=%.2f)"
      % (CHD[0], CHD[len(CH) // 2 - 1], CHD[len(CH) // 2], CHD[-1], first.mean(), second.mean(), t.statistic, t.pvalue,
         first.std(ddof=1), second.std(ddof=1), lv.pvalue))
bm = [b.mean() for b in blocks]
print("  block means span %.2f..%.2f c/day; block sds span %.2f..%.2f c/day" % (min(bm), max(bm), min(b.std(ddof=1) for b in blocks), max(b.std(ddof=1) for b in blocks)))

print("\n1c. autocorrelation of the daily change (n=%d, 2/sqrt(n)=%.2f)" % (len(CH), 2 / math.sqrt(len(CH))))
print("  lag1..3 raw (full sample): %s" % ", ".join("%+.2f" % acf(CH, k) for k in (1, 2, 3)))
cm = np.array([CH[max(0, i - 7): i + 8].mean() for i in range(len(CH))])
det = CH - cm
print("  lag1..3 after removing the centred 15-day mean (trend removed; biased low): %s" % ", ".join("%+.2f" % acf(det, k) for k in (1, 2, 3)))
for lab, a, b in (("10-28..11-30", "2026-10-28", "2026-11-30"), ("12-01..12-24", "2026-12-01", "2026-12-24")):
    print("  lag1 within %s (n=%d): %+.2f" % (lab, len(idx(a, b)), acf(CH[idx(a, b)], 1)))
print("  reading: the raw +0.59 is mostly the slow change of the mean (regime slowdown Nov -> Dec), see 1b; it is not a stable daily-change law.")

print("\n1d. six-day change (overlapping windows; independent blocks = n/6)")
C6 = (V[6:] - V[:-6]) * 100
desc(C6, "6-day, %s..%s windows" % (DS[0], DS[-1]))
print("  n overlapping windows=%d, about %d independent. Variance ratio var(6d)/(6*var(1d)) = %.2f (iid walk would give 1.0)"
      % (len(C6), len(C6) // 6, C6.var(ddof=1) / (6 * CH.var(ddof=1))))
print("\n1e. out-of-sample forecast error of the drift rules, horizon h days ahead (origin t >= 14 changes in)")
ERR = {}
for h in (6, 7):
    e_t14, e_0, e_prev = [], [], []
    for t0 in range(14, len(V) - h):
        d14 = CH[t0 - 14:t0].mean()               # mean of the 14 changes ending at the origin print (known at t0)
        a = (V[t0 + h] - V[t0]) * 100
        e_t14.append(a - h * d14)
        e_0.append(a)
    e_t14, e_0 = np.array(e_t14), np.array(e_0)
    ERR[h] = (e_t14.std(ddof=1), np.sqrt((e_t14 ** 2).mean()))
    print("  h=%d windows n=%d (~%d independent): zero-drift error mean %+.2f RMSE %.2f | trailing-14-drift error mean %+.2f sd %.2f RMSE %.2f  (sd/sqrt(h)=%.2f c/day)"
          % (h, len(e_0), len(e_0) // h, e_0.mean(), math.sqrt((e_0 ** 2).mean()), e_t14.mean(), e_t14.std(ddof=1),
             math.sqrt((e_t14 ** 2).mean()), e_t14.std(ddof=1) / math.sqrt(h)))
print("  reading: trailing drift over-predicts the fall (positive mean error = the fall slowed); the error sd is about 1.6x the iid sd*sqrt(h).")

print("\n1f. day-of-week of the change (print weekday)")
wd = np.array([dt.date.fromisoformat(d).weekday() for d in CHD])
names = "Mon Tue Wed Thu Fri Sat Sun".split()
groups = [CH[wd == k] for k in range(7)]
groups_det = [det[wd == k] for k in range(7)]
for k in range(7):
    print("  %s n=%d mean %+5.2f sd %4.2f | detrended mean %+5.2f" % (names[k], len(groups[k]), groups[k].mean(), groups[k].std(ddof=1), groups_det[k].mean()))
f_raw, f_det = ss.f_oneway(*groups), ss.f_oneway(*groups_det)
rng_p = np.random.default_rng(SEED + 1)
perm = []
for _ in range(20000):
    pw = rng_p.permutation(wd)
    perm.append(ss.f_oneway(*[det[pw == k] for k in range(7)]).statistic)
p_perm = (np.array(perm) >= f_det.statistic).mean()
print("  one-way ANOVA raw: F=%.2f p=%.3f | detrended: F=%.2f p=%.3f | permutation p (detrended, 20000) = %.3f" % (f_raw.statistic, f_raw.pvalue, f_det.statistic, f_det.pvalue, p_perm))
half_n = len(CH) // 2
hm_a = np.array([det[:half_n][wd[:half_n] == k].mean() for k in range(7)])
hm_b = np.array([det[half_n:][wd[half_n:] == k].mean() for k in range(7)])
r_split = float(np.corrcoef(hm_a, hm_b)[0, 1])
cm21 = np.array([CH[max(0, i - 10): i + 11].mean() for i in range(len(CH))])
det21 = CH - cm21
f21 = ss.f_oneway(*[det21[wd == k] for k in range(7)])
dec_i = idx("2026-12-01", "2026-12-24")
f_dec = ss.f_oneway(*[det[dec_i][wd[dec_i] == k] for k in range(7)])
print("  robustness: split-half (first 29 vs last 29 changes) correlation of the 7 detrended weekday means = %+.2f (same sign on %d of 7); centred 21-day detrend ANOVA p=%.3f; Dec-only (n=%d) detrended ANOVA p=%.3f"
      % (r_split, int(((hm_a > 0) == (hm_b > 0)).sum()), f21.pvalue, len(dec_i), f_dec.pvalue))
wk_sum = sum(groups_det[k].mean() for k in range(7))
fut = [dt.date(2026, 12, 25) + dt.timedelta(days=i) for i in range(7)]
print("  the 7 remaining prints 12-25..12-31 cover each weekday once, so the detrended weekday means sum to %+.2f c over the 12-31 level (nil); to the 12-28 print (Fri,Sat,Sun,Mon): %+.2f c"
      % (sum(groups_det[d.weekday()].mean() for d in fut), sum(groups_det[d.weekday()].mean() for d in fut[:4])))
print("  reading: 7 groups x ~8 days, one falling regime, 6 weekday tests run (ANOVA raw, ANOVA detrended 15d and 21d, permutation, Dec-only, split-half). The detrended ANOVA is nominally p~0.01 but the raw is not (p=0.17)")
print("  and the effect nets to ~0 over a full week, so it does not move the month-end level; it is NOT used in the walk (hypothesis only, a Monday smaller fall of about +0.9c vs trend).")

SD_WITHIN = pooled
SD_FULL = float(CH.std(ddof=1))
SD_OOS = ERR[7][0] / math.sqrt(7)
SDS = [("within-regime", SD_WITHIN), ("full-sample", SD_FULL), ("out-of-sample-error", SD_OOS)]
print("\n1g. DECISION (declared before any quote is looked at): daily sd used in the walk = full-sample %.3f c (primary); sensitivity within-regime %.3f and out-of-sample forecast-error %.3f c/day."
      % (SD_FULL, SD_WITHIN, SD_OOS))
print("   mean drift is NOT stable (block means %.2f..%.2f) so no fitted drift is used; the three drift assumptions below are the requested ones." % (min(bm), max(bm)))
print("   sd is the stable moment (within-block %.2f..%.2f) but the 6/7-day error is 1.6x iid, hence the third sd. Tails: exkurt %+.2f (thin) but the UP tail is unobserved (largest up day %+.2f c, 0 of 53 rising 7-day windows)."
      % (min(b.std(ddof=1) for b in blocks), max(b.std(ddof=1) for b in blocks), ss.kurtosis(CH, bias=False), CH.max()))

# ------------------------------------------------------------------------------------------------ frames
FILES = sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz")))


def load(p):
    return json.load(gzip.open(p))


def known_ts(d):
    if d in PRINT_TS:
        return PRINT_TS[d]
    y, m, dd = map(int, d.split("-"))
    return dt.datetime(y, m, dd, 13, 30, tzinfo=dt.timezone.utc).timestamp()


def ladder(frame, event):
    """[(K, bid, ask, bs, as_)] greater-type rungs of one event, sorted by K."""
    out = []
    for m in frame["markets"]:
        if m["event"] == event and m.get("strike"):
            st = m["strike"]
            K = st["floor"] if st["type"] == "greater" else st["cap"]
            out.append((float(K), m.get("yb"), m.get("ya"), m.get("ybs") or 0.0, m.get("yas") or 0.0, st["type"]))
    return sorted(out)


def crossing(rungs):
    """0.5 crossing of P(above K): two-sided rungs, isotonic (PAV) decreasing, linear between the bracketing rungs."""
    pts = [(K, (b + a) / 2) for K, b, a, *_ in rungs if b is not None and a is not None]
    if len(pts) < 2:
        return None
    Ks = [p[0] for p in pts]
    y = [p[1] for p in pts]
    blocks_ = [[v, 1] for v in y]
    out = []
    for v, w in blocks_:                                      # pool adjacent violators for a NON-increasing sequence
        out.append([v, w])
        while len(out) > 1 and out[-2][0] < out[-1][0]:
            v2, w2 = out.pop()
            out[-1] = [(out[-1][0] * out[-1][1] + v2 * w2) / (out[-1][1] + w2), out[-1][1] + w2]
    fit = [b[0] for b in out for _ in range(b[1])]
    for i in range(len(Ks) - 1):
        if fit[i] >= 0.5 >= fit[i + 1] and fit[i] > fit[i + 1]:
            return Ks[i] + (Ks[i + 1] - Ks[i]) * (fit[i] - 0.5) / (fit[i] - fit[i + 1])
    return None


def month_events(frame):
    ev = {m["event"] for m in frame["markets"]}
    return ev


def pick_weekly(frame, L):
    """earliest weekly event with date > last known print date L and close in the future."""
    best = None
    for m in frame["markets"]:
        if m["series"] == "KXAAAGASW" and m["close"] > frame["ts"]:
            d = dt.datetime.strptime(m["event"].split("-")[1], "%y%b%d").date()
            if d > L and (best is None or d < best[0]):
                best = (d, m["event"])
    return best


def last_known(ts):
    ks = [d for d in DS if known_ts(d) <= ts]
    return ks[-1] if ks else None


def trailing14(L):
    i = DS.index(L)
    return float(np.diff(V[i - 14: i + 1]).mean() * 100) if i >= 14 else None


rngm = np.random.default_rng(SEED)
Z = rngm.standard_normal((N_PATHS, 8))                         # common random numbers, every cell uses these columns


def walk(S0, n, mu_c, s_c, Zm=Z):
    steps = (mu_c + s_c * Zm[:, :n]) / 100.0
    path = S0 + np.cumsum(steps, axis=1)
    return path[:, -1], path.min(axis=1), path.max(axis=1)


def p_for(kind, K, fin, mn, mx):
    if kind == "M":
        return float((fin > K).mean())
    if kind == "MINM":
        return float((mn <= K).mean())
    return float((mx >= K).mean())


# ------------------------------------------------------------------------------------------------ 2 latest frame
sec("2. LATEST FRAME: model P vs quotes (KXAAAGASM P(print 12-31 > K), MINM P(min<=K), MAXM P(max>=K))")
F = load(FILES[-1])
TS = F["ts"]
Ldate = last_known(TS)
S0 = S[Ldate]
Ld = dt.date.fromisoformat(Ldate)
n7 = (END - Ld).days
print("frame %s (%s, %d markets); last known print %s = %.4f (settle ts %s UTC); prints still to come 12-25..12-31 = %d"
      % (FILES[-1].split("snaps/")[1], dt.datetime.fromtimestamp(TS, dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"), len(F["markets"]),
         Ldate, S0, dt.datetime.fromtimestamp(PRINT_TS[Ldate], dt.timezone.utc).strftime("%m-%d %H:%M:%S"), n7))
print("the engine has no KXAAAGASD-26DEC26 in this frame (D-26 is listed after ~13:10Z); the newest D event is D-25 (closed 04:59Z, not yet in settle_values).")
wk = pick_weekly(F, Ld)
Wc = crossing(ladder(F, wk[1]))
dW = (Wc - S0) * 100 / (wk[0] - Ld).days
d14 = trailing14(Ldate)
print("W ladder %s crossing %.4f -> ladder-implied drift %+.3f c/day over %d days from %.4f; trailing-14 mean change %+.3f c/day; zero drift 0"
      % (wk[1], Wc, dW, (wk[0] - Ld).days, S0, d14))
MA = crossing(ladder(F, "K:KXAAAGASM-26DEC31"))
mr = ladder(F, "K:KXAAAGASM-26DEC31")
zz = [(K, ndtri(1 - (b + a) / 2)) for K, b, a, *_ in mr if b is not None and a is not None and 0.03 <= (b + a) / 2 <= 0.97]
pf = np.polyfit([k for k, _ in zz], [z for _, z in zz], 1)
M_s = 1 / pf[0]
M_c = -pf[1] / pf[0]
print("month ladder crossing (0.5) %.4f vs W-28 crossing %.4f (diff %+.2f c); probit fit centre %.4f scale %.3f c -> %.3f c/day over %d prints"
      % (MA, Wc, (MA - Wc) * 100, M_c, M_s * 100, M_s * 100 / math.sqrt(n7), n7))
print("model (W-implied drift, primary sd) 12-31 centre %.4f scale %.3f c vs month-ladder fit centre %.4f scale %.3f c (ladder sd %.3f c/day vs model %.3f)"
      % (S0 + n7 * dW / 100, SD_FULL * math.sqrt(n7), M_c, M_s * 100, M_s * 100 / math.sqrt(n7), SD_FULL))
print("month-ladder 10/90 percentile of the 12-31 print: %.4f / %.4f" % (M_c - 1.2816 * M_s, M_c + 1.2816 * M_s))
print("ladder-implied month-end drift from the last print: %+.3f c/day (n=%d)  [for reference, not one of the three assumptions]"
      % ((MA - S0) * 100 / n7, n7))
# D-25 closing ladder as a sensitivity start (ladder-derived level, NOT a print)
d25 = None
for p in FILES:
    fr = load(p)
    if fr["ts"] > TS:
        continue
    if any(m["event"] == "K:KXAAAGASD-26DEC25" for m in fr["markets"]):
        d25 = (p, fr)
D25c = crossing(ladder(d25[1], "K:KXAAAGASD-26DEC25"))
print("D-25 last frame %s (%s UTC, %.1f min before close): ladder crossing %.4f (a ladder-derived level; the print is not in settle_values yet)"
      % (d25[0].split("snaps/")[1], dt.datetime.fromtimestamp(d25[1]["ts"], dt.timezone.utc).strftime("%H:%M"),
         (min(m["close"] for m in d25[1]["markets"] if m["event"] == "K:KXAAAGASD-26DEC25") - d25[1]["ts"]) / 60, D25c))

# facts about the path so far (open rung not crossed)
dec = [(d, S[d]) for d in DS if d >= "2026-12-01"]
print("Dec prints so far (12-01..%s): min %.4f (%s), max %.4f (%s; bin/fixture rows up to 2c wide)"
      % (Ldate, min(v for _, v in dec), min(dec, key=lambda x: x[1])[0], max(v for _, v in dec), max(dec, key=lambda x: x[1])[0]))
minK = min(K for K, *_ in ladder(F, "K:KXAAAGASMAXM-26DEC31"))
maxK = max(K for K, *_ in ladder(F, "K:KXAAAGASMINM-26DEC31"))
assert maxK < min(v for _, v in dec) and minK > max(v for _, v in dec)
print("every open MINM strike (<=%.2f) is below the Dec min so far and every open MAXM strike (>=%.2f) above the Dec max so far, so each rung depends only on future prints." % (maxK, minK))

DR = [("zero", 0.0), ("W-implied", dW), ("trail14", d14)]
RUNGS = []
for ev, kind in (("K:KXAAAGASM-26DEC31", "M"), ("K:KXAAAGASMINM-26DEC31", "MINM"), ("K:KXAAAGASMAXM-26DEC31", "MAXM")):
    for K, b, a, bs, as_, tp in ladder(F, ev):
        RUNGS.append((kind, K, b, a, bs, as_))
print("rungs looked at: %d (KXAAAGASM %d, MINM %d, MAXM %d)" % (len(RUNGS), sum(r[0] == "M" for r in RUNGS), sum(r[0] == "MINM" for r in RUNGS), sum(r[0] == "MAXM" for r in RUNGS)))

# primary sd grid + sd sensitivity + D25 sensitivity
grid = {}
for si, (sl, sv) in enumerate(SDS):
    for dl, dv in DR:
        grid[(sl, dl)] = walk(S0, n7, dv, sv)
# D25 sensitivity: start at the D-25 ladder crossing, 6 prints left, same sd (primary), drifts: zero / W-implied from there / trail14
n6 = n7 - 1
dW25 = (Wc - D25c) * 100 / (wk[0] - dt.date(2026, 12, 25)).days
sens = {}
for dl, dv in (("zero", 0.0), ("W-implied", dW25), ("trail14", d14)):
    sens[dl] = walk(D25c, n6, dv, SD_FULL)
print("D-25-start sensitivity: S0=%.4f, 6 prints left, W-implied drift %+.3f c/day, same sd %.3f" % (D25c, dW25, SD_FULL))
# MC sanity vs analytic (terminal)
mx_err = 0.0
for (sl, dl), (fin, mn, mxx) in grid.items():
    mu = dict(DR)[dl]
    sv_ = dict(SDS)[sl]
    for kind, K, *_ in RUNGS:
        if kind == "M":
            an = 1 - ndtr((K - S0 - n7 * mu / 100) / (sv_ * math.sqrt(n7) / 100))
            mx_err = max(mx_err, abs(an - float((fin > K).mean())))
print("MC sanity: max |MC - analytic normal| for P(final > K) over all 9 (drift x sd) grids and M rungs = %.4f (N=%d paths)" % (mx_err, N_PATHS))

print("\nLegend: quote = YES bid/ask (sizes in contracts); mid only if two-sided. P columns are the model at the PRIMARY sd %.2f c/day for the three drifts" % SD_FULL)
print("(zero / W-implied %+.2f / trail14 %+.2f c/day). R9 = min..max over 3 drifts x 3 sds (%.2f/%.2f/%.2f). D25 = min..max with the D-25 start. All in cents.\n"
      % (dW, d14, SD_WITHIN, SD_FULL, SD_OOS))
hdr = "%-5s %5s %9s %9s %5s | %6s %6s %6s | %-13s | %-13s | %-13s | %-12s | %s"
print(hdr % ("kind", "K", "bid", "ask", "mid", "zero", "Wimp", "tr14", "range(3 drifts)", "R9 (3x3)", "W-drift@3sd", "D25 range", "marks (fee q=100 | q=1; half spread)"))
MARKS = {"prim": [], "r9": [], "d25": []}
ROWS = []
for kind, K, b, a, bs, as_ in RUNGS:
    pr = [p_for(kind, K, *grid[(SDS[1][0], dl)]) * 100 for dl, _ in DR]
    r9 = [p_for(kind, K, *grid[(sl, dl)]) * 100 for sl, _ in SDS for dl, _ in DR]
    d25r = [p_for(kind, K, *sens[dl]) * 100 for dl in ("zero", "W-implied", "trail14")]
    wsd = [p_for(kind, K, *grid[(sl, "W-implied")]) * 100 for sl, _ in SDS]
    CELLS["model"] += len(pr) + len(r9) + len(d25r) - 3          # r9 contains the 3 primary cells already
    mid = (b + a) / 2 * 100 if (b is not None and a is not None) else None
    half = (a - b) / 2 * 100 if (b is not None and a is not None) else None
    flags = []
    for tag, lo, hi in (("prim", min(pr), max(pr)), ("r9", min(r9), max(r9)), ("d25", min(d25r), max(d25r))):
        # YES buy at ask: model_lo > ask + fee ; NO buy at 1-bid: bid - model_hi > fee(1-bid)    (all in cents)
        if a is not None and lo > a * 100 + fee100(a) * 100:
            flags.append("%s:BUY-YES(+%.1fc net)" % (tag, lo - a * 100 - fee100(a) * 100)); MARKS[tag].append((kind, K, "BUY-YES"))
        if b is not None and (b * 100 - hi) > fee100(1 - b) * 100 and b > 0:
            flags.append("%s:BUY-NO(+%.1fc net)" % (tag, b * 100 - hi - fee100(1 - b) * 100)); MARKS[tag].append((kind, K, "BUY-NO"))
    f_ask = "%.2f|%.2f" % (fee100(a) * 100, fee100(a, 1) * 100) if a is not None else "-"
    f_nb = "%.2f|%.2f" % (fee100(1 - b) * 100, fee100(1 - b, 1) * 100) if b is not None else "-"
    ROWS.append((kind, K, b, a, bs, as_, mid, half, pr, r9, d25r, flags, f_ask, f_nb))
    print(hdr % (kind, "%.2f" % K, ("%.2f(%d)" % (b, bs)) if b is not None else "none", ("%.2f(%d)" % (a, as_)) if a is not None else "none",
                 ("%.1f" % mid) if mid is not None else "-", "%.1f" % pr[0], "%.1f" % pr[1], "%.1f" % pr[2],
                 "%.1f..%.1f" % (min(pr), max(pr)), "%.1f..%.1f" % (min(r9), max(r9)), "%.1f/%.1f/%.1f" % tuple(wsd), "%.1f..%.1f" % (min(d25r), max(d25r)),
                 (" ".join(flags) if flags else "none") + "  feeYES %s feeNO %s half %s" % (f_ask, f_nb, ("%.1f" % half) if half is not None else "-")))
print("\nMARKS with the model range entirely beyond the executable quote by more than the taker fee (ask-based, so half spread included):")
for tag, lab in (("prim", "primary sd, 3 drifts"), ("r9", "all 9 drift x sd combos"), ("d25", "D-25 start, 3 drifts")):
    print("  %-22s: %d of %d rungs: %s" % (lab, len({(k, K) for k, K, _ in MARKS[tag]}), len(RUNGS),
                                          ", ".join("%s %.2f %s" % m for m in MARKS[tag]) or "none"))

print("\nLadder-only bound for the path rungs (no model): P(min<=K) >= P(final<=K) and, for a driftless walk, <= about 2*P(final<=K) (reflection; discrete monitoring makes it a little lower).")
for kind, K, b, a, bs, as_, mid, half, *_ in ROWS:
    if kind == "MINM" and K == 3.30:
        Mrow = [r for r in ROWS if r[0] == "M" and r[1] == 3.30][0]
        pt = (1 - Mrow[6] / 100) * 100
        print("  MINM 3.30: P(final<=3.30) from the month ladder mid = %.1f c (bid %.2f / ask %.2f of the M rung give %.1f..%.1f); heuristic upper %.1f c; MINM quote bid %.0f / ask %.0f c."
              % (pt, Mrow[2], Mrow[3], (1 - Mrow[3]) * 100, (1 - Mrow[2]) * 100, 2 * pt, b * 100, a * 100))
print("\nSizes: touch sizes in contracts are in the table; MINM 3.30 YES bid size 311 / ask size 10 in this frame.")
print("Caveat on the 1c-floor tails (MAXM >= 3.55, MINM <= 3.25 and below, M 3.40/3.50): the walk puts P~0 there, but the model cannot measure an upside/downside shock tail, so a 'mark' on them is the longshot-premium artefact, not an edge.")

# ------------------------------------------------------------------------------------------------ 3 LOO
sec("3. LEAVE-ONE-OUT FIT OF THE MONTH LADDER (probit-linear: P(above K) = 1 - Phi((K-c)/s), OLS on two-sided rungs with mid in [0.03,0.97])")


def fit(pts):
    ks = np.array([p[0] for p in pts])
    zs = ndtri(1 - np.array([p[1] for p in pts]))
    a, b = np.polyfit(ks, zs, 1)
    return a, b


def pred(a, b, K):
    return float(1 - ndtr(a * K + b))


def eligible(rungs):
    return [(K, (b + a) / 2, b, a) for K, b, a, *_ in rungs if b is not None and a is not None and 0.03 <= (b + a) / 2 <= 0.97]


el = eligible(mr)
a, b = fit([(K, m) for K, m, *_ in el])
print("latest frame: %d eligible rungs %s; in-sample fit centre %.4f scale %.3f c" % (len(el), [K for K, *_ in el], -b / a, 100 / a))
print("in-sample residuals (fit - mid, c): " + ", ".join("%.2f: %+.2f" % (K, (pred(a, b, K) - m) * 100) for K, m, *_ in el) + "; RMS %.2f c" % (100 * math.sqrt(np.mean([(pred(a, b, K) - m) ** 2 for K, m, *_ in el]))))
print("%5s %6s %6s %6s %8s %7s %-9s %s" % ("drop K", "bid", "ask", "mid", "pred", "err c", "inside?", "LOO fit (centre, scale c)  | net edge after fee: BUY-YES / BUY-NO"))
tot_abs = []
for i, (K, mid, bid, ask) in enumerate(el):
    rest = [(k, m) for j, (k, m, *_) in enumerate(el) if j != i]
    aa, bb = fit(rest)
    p = pred(aa, bb, K)
    CELLS["loo"] += 1
    ey = (p - ask - fee100(ask)) * 100
    en = (bid - p - fee100(1 - bid)) * 100
    tot_abs.append(abs(p - mid) * 100)
    print("%5.2f %6.2f %6.2f %6.3f %8.3f %+7.2f %-9s (%.4f, %.3f)  | %+.2f / %+.2f"
          % (K, bid, ask, mid, p, (p - mid) * 100, "yes" if bid <= p <= ask else "no", -bb / aa, 100 / aa, ey, en))
print("latest-frame LOO: mean abs error %.2f c over %d dropped rungs (a LOO error beyond the half spread + fee is an edge only if it is also executable, last two columns)" % (np.mean(tot_abs), len(tot_abs)))

print("\nLOO across ALL recorded frames with a month ladder (one expiry; frames are heavily correlated, so treat as a few days, not as that many trials):")
stat = {}
span = []
nfr = 0
for p in FILES:
    fr = load(p)
    rr = ladder(fr, "K:KXAAAGASM-26DEC31")
    e_ = eligible(rr)
    if len(e_) < 5:
        continue
    nfr += 1
    span.append(fr["ts"])
    for i, (K, mid, bid, ask) in enumerate(e_):
        rest = [(k, m) for j, (k, m, *_) in enumerate(e_) if j != i]
        aa, bb = fit(rest)
        pp = pred(aa, bb, K)
        CELLS["loo"] += 1
        st_ = stat.setdefault(K, [0, [], 0, 0, 0])
        st_[0] += 1
        st_[1].append((pp - mid) * 100)
        st_[2] += int(bid <= pp <= ask)
        st_[3] += int(pp - ask - fee100(ask) > 0)
        st_[4] += int(bid - pp - fee100(1 - bid) > 0)
print("frames used (>=5 eligible rungs): %d of %d, %s .. %s UTC (earlier frames list fewer two-sided mid-range rungs)"
      % (nfr, len(FILES), dt.datetime.fromtimestamp(min(span), dt.timezone.utc).strftime("%m-%d %H:%MZ"), dt.datetime.fromtimestamp(max(span), dt.timezone.utc).strftime("%m-%d %H:%MZ")))
print("%5s %6s %9s %8s %12s %14s %14s" % ("K", "n", "mean err c", "MAE c", "pred in b/a", "exec BUY-YES>0", "exec BUY-NO>0"))
for K in sorted(stat):
    n_, e_, ins, ey, en = stat[K]
    print("%5.2f %6d %+9.2f %8.2f %12.2f %14.2f %14.2f" % (K, n_, np.mean(e_), np.mean(np.abs(e_)), ins / n_, ey / n_, en / n_))

# ------------------------------------------------------------------------------------------------ 4 over time
sec("4. MODEL vs LADDER OVER TIME (6-hourly frames, last print known at the frame, no look-ahead; primary sd %.2f c/day)" % SD_FULL)
Zt = Z[:N_PATHS_T]
targets = []
d0 = dt.date(2026, 12, 20)
while d0 <= dt.date(2026, 12, 25):
    for hh in (0, 6, 12, 18):
        targets.append(dt.datetime(d0.year, d0.month, d0.day, hh, 0, tzinfo=dt.timezone.utc).timestamp())
    d0 += dt.timedelta(days=1)
tsl = [(load(p)["ts"], p) for p in FILES]
chosen = []
seen = set()
first_ts, first_p = tsl[0]
chosen.append((first_ts, first_p)); seen.add(first_p)
for tg in targets:
    cand = [(t_, p) for t_, p in tsl if t_ >= tg]
    if cand and cand[0][1] not in seen and cand[0][0] - tg < 3 * 3600:
        chosen.append(cand[0]); seen.add(cand[0][1])
print("%d frames. Columns: frame, L=last known print (value), n prints left, M-ladder 0.5 crossing, weekly ladder (event, crossing), drifts c/day: W-implied / trail14,"
      % len(chosen))
print("then mean over the core M rungs (two-sided, mid 3..97c) of (model - mid) in cents for zero / W / tr14, and the MINM 3.30 quote vs model P (zero/W/tr14).")
print("%-15s %-6s %7s %2s %7s %-12s %6s %7s %7s | %6s %6s %6s %3s | %-12s %s" % ("frame(UTC)", "L", "S_L", "n", "Mcross", "weekly", "M-W c", "dW", "d14", "e_zero", "e_W", "e_t14", "k", "MINM3.30 b/a", "model zero/W/t14"))
TS_SUM = []
for t_, p in chosen:
    fr = load(p)
    Lk = last_known(t_)
    SL = S[Lk]
    LL = dt.date.fromisoformat(Lk)
    n = (END - LL).days
    rr = ladder(fr, "K:KXAAAGASM-26DEC31")
    mc = crossing(rr)
    wk_ = pick_weekly(fr, LL)
    wc = crossing(ladder(fr, wk_[1])) if wk_ else None
    dWt = (wc - SL) * 100 / (wk_[0] - LL).days if wc is not None else None
    d14t = trailing14(Lk)
    drs = [("zero", 0.0), ("W", dWt), ("t14", d14t)]
    res = {}
    for dl, dv in drs:
        if dv is None:
            res[dl] = None
            continue
        res[dl] = walk(SL, n, dv, SD_FULL, Zt)
    core = eligible(rr)
    errs = {}
    for dl, _ in drs:
        if res[dl] is None:
            errs[dl] = None
            continue
        errs[dl] = float(np.mean([(float((res[dl][0] > K).mean()) - m) * 100 for K, m, *_ in core])) if core else None
        CELLS["time"] += len(core)
    mn_row = [r for r in ladder(fr, "K:KXAAAGASMINM-26DEC31") if abs(r[0] - 3.30) < 1e-9]
    if mn_row and mn_row[0][1] is not None and mn_row[0][2] is not None:
        qb = "%.2f/%.2f" % (mn_row[0][1], mn_row[0][2])
    elif mn_row:
        qb = "%s/%s" % (("%.2f" % mn_row[0][1]) if mn_row[0][1] is not None else "-", ("%.2f" % mn_row[0][2]) if mn_row[0][2] is not None else "-")
    else:
        qb = "n/a"
    mp = "  ".join(("%.3f" % float((res[dl][1] <= 3.30).mean())) if res[dl] is not None else "  n/a" for dl, _ in drs) if mn_row else ""
    CELLS["time"] += (3 if mn_row else 0)
    fmt = lambda x: ("%+6.1f" % x) if x is not None else "   n/a"  # noqa: E731
    print("%-15s %-6s %7.4f %2d %7.4f %-12s %6s %7s %7s | %s %s %s %3d | %-12s %s"
          % (dt.datetime.fromtimestamp(t_, dt.timezone.utc).strftime("%m-%d %H:%MZ"), Lk[5:], SL, n, mc if mc else float("nan"),
             ("%s %.4f" % (wk_[1].split("-")[1], wc)) if wc is not None else "none", ("%+.2f" % ((mc - wc) * 100)) if wc is not None else "n/a", ("%+.2f" % dWt) if dWt is not None else "n/a", "%+.2f" % d14t,
             fmt(errs["zero"]), fmt(errs["W"]), fmt(errs["t14"]), len(core), qb, mp))
    TS_SUM.append((errs, len(core)))
for dl in ("zero", "W", "t14"):
    v_ = [e[dl] for e, k_ in TS_SUM if e[dl] is not None and k_ >= 3]
    print("mean over %d frames (>=3 core rungs) of (model - mid) averaged over core rungs, %s drift: %+.2f c; mean |.| %.2f c" % (len(v_), dl, np.mean(v_), np.mean(np.abs(v_))))
print("note: from ~05Z to ~14Z each day the model's last known print is one day staler than the market's (the engine records the print at ~13-14Z), which adds about one step (1.2 c) of noise to those frames.")
print("reading: the sign and size of the model-minus-mid error is a function of the drift rule; there are no realised outcomes yet (the 12-31 print is the only score).")

# ------------------------------------------------------------------------------------------------ 5 counts
sec("5. WHAT WAS LOOKED AT (no best-of-many)")
print("section 2: %d rungs (M %d, MINM %d, MAXM %d) x (3 drifts primary + 6 extra sd-combos + 3 D25 start) = %d model cells; marks counted from those cells only."
      % (len(RUNGS), sum(r[0] == "M" for r in RUNGS), sum(r[0] == "MINM" for r in RUNGS), sum(r[0] == "MAXM" for r in RUNGS), CELLS["model"]))
print("section 3: %d leave-one-out fits (latest frame + all frames)." % CELLS["loo"])
print("section 4: %d model-vs-mid cells over %d frames." % (CELLS["time"], len(chosen)))
print("independent bets: ONE expiry (the AAA path to the 12-31 print). M, MINM, MAXM rungs and the 12-28 weekly share that one path: 1 bet, not %d." % len(RUNGS))
print("seed %d, N paths %d (section 4: %d)." % (SEED, N_PATHS, N_PATHS_T))
