"""P1 blind measurement: out-of-sample test of the FAIR for KXEIACRUDEW-26DEC30-T418 (INVENTORY-113), 2026-12-25.
Paper-only, reads only research/notes/ files, prints to stdout. Pure python (no numpy), fixed seed, deterministic.
Run from the repo root:  python3 -I research/notes/p1-eia-tail-oos-2026-12-25.py > research/notes/p1-eia-tail-oos-2026-12-25.out.txt

Definitions
  change      weekly change of EIA WCESTUS1 (Mbbl), consecutive Fridays of the stored EIA table.
  season(d)   year of the Dec 25 nearest to date d (so Jan 2017 weeks belong to season 2016; season 2015 and 2026 are partial).
  W1, W2      Friday in Dec 22-28 / Friday Dec 29-Jan 4 of season Y, Y = 2016..2025 (20 weeks, 10 clusters).
  event       NO wins iff change <= T  (YES = level > last + T).  Live T418: T = 418.000 - 423.309 = -5.309.
  fair        P(change <= T) under Normal(c, s) (or an empirical frequency / constant).
  LOYO        leave one SEASON out: refit on all other seasons, score the held-out season's W1 and W2.
  scores      log loss = -ln P(outcome), Brier = (p-y)^2; both LOWER is better; probabilities clipped to [0.005, 0.995].
  bootstrap   resample clusters (seasons) with replacement, 10000 draws, 90% percentile interval, seed 20261225.
"""
import math, re, random, datetime as dt, statistics as st
from collections import defaultdict

random.seed(20261225)
D = "research/notes/"
NB = 10000
LAST = 423.309
T_LIVE = 418.000 - LAST          # -5.309
THRS = [-3.0, -4.0, T_LIVE, -7.0]
PLAN = (-1.5, 5.0)
SEED = (-1.11, 3.6)
CONST = 0.22
WINS = (10, 17, 24)

def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def clip(p): return min(0.995, max(0.005, p))

# ------------------------------------------------------------------ data (same parser as inventory-weekly-crude-shape-2026-12-25.py)
lv = {}
for line in open(D + "inventory-eia-wcestus1-weekly-2016-2026.txt"):
    m = re.match(r"(\d{4})-(\w{3}):\s*(.*)", line.strip())
    if not m: continue
    y = int(m.group(1))
    for md, v in re.findall(r"(\d\d/\d\d)\s+(\d+)", m.group(3)):
        lv[dt.date(y, int(md[:2]), int(md[3:]))] = int(v)
dates = sorted(lv)
chg = {dates[i]: (lv[dates[i]] - lv[dates[i - 1]]) / 1000.0 for i in range(1, len(dates))}
wk = sorted(chg)

def dist_season(d):
    best = None
    for y in (d.year - 1, d.year, d.year + 1):
        k = (d - dt.date(y, 12, 25)).days
        if best is None or abs(k) < abs(best[1]): best = (y, k)
    return best          # (season, signed days from that Dec 25)
SEAS = {d: dist_season(d) for d in wk}
season = {d: SEAS[d][0] for d in wk}
off = {d: SEAS[d][1] for d in wk}

def pick(lo, hi):
    c = [d for d in wk if lo <= d <= hi]
    assert len(c) == 1, (lo, hi, c)
    return c[0]
YEARS = list(range(2016, 2026))
W1d = {y: pick(dt.date(y, 12, 22), dt.date(y, 12, 28)) for y in YEARS}
W2d = {y: pick(dt.date(y, 12, 29), dt.date(y + 1, 1, 4)) for y in YEARS}
assert all(season[W1d[y]] == y and season[W2d[y]] == y for y in YEARS)
W1 = {y: chg[W1d[y]] for y in YEARS}
W2 = {y: chg[W2d[y]] for y in YEARS}

print("== 0. DATA")
print("weekly changes", len(chg), wk[0], "->", wk[-1], "| seasons present:", sorted(set(season.values())))
print("season sizes (weeks):", {s: sum(1 for d in wk if season[d] == s) for s in sorted(set(season.values()))})
print("live threshold T = 418.000 - %.3f = %.3f" % (LAST, T_LIVE))
print("year  W1 date     W1chg    W2 date     W2chg   hit(<=%.3f) W1 W2" % T_LIVE)
for y in YEARS:
    print(f"{y}  {W1d[y]} {W1[y]:8.3f}  {W2d[y]} {W2[y]:8.3f}      {int(W1[y]<=T_LIVE)}  {int(W2[y]<=T_LIVE)}")
hits = [(W1[y] <= T_LIVE) + (W2[y] <= T_LIVE) for y in YEARS]
print("hits W1 %d/10  W2 %d/10  pooled %d/20 ; years with >=1 hit %d/10 ; years with both %d/10" % (
    sum(W1[y] <= T_LIVE for y in YEARS), sum(W2[y] <= T_LIVE for y in YEARS), sum(hits), sum(h >= 1 for h in hits), sum(h == 2 for h in hits)))
mw1, mw2 = st.mean(W1.values()), st.mean(W2.values())
cov = sum((W1[y] - mw1) * (W2[y] - mw2) for y in YEARS) / 9
print("corr(W1,W2) across the 10 years: %.2f (n=10, se about 0.3)" % (cov / (st.stdev(W1.values()) * st.stdev(W2.values()))))

def binom_tail(n, k, p): return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))
allfreq = sum(v <= T_LIVE for v in chg.values()) / len(chg)
print("exact binomial P(X>=7 | n=20): p=0.125 -> %.4f ; p=all-weeks %.3f -> %.4f ; p=0.22 -> %.4f   (treats the 20 weeks as independent; they are not)" % (
    binom_tail(20, 7, 0.125), allfreq, binom_tail(20, 7, allfreq), binom_tail(20, 7, 0.22)))

# ------------------------------------------------------------------ predictors
def window_weeks(h, excl=None, only_before=None):
    out = []
    for d in wk:
        if abs(off[d]) > h: continue
        s = season[d]
        if excl is not None and s == excl: continue
        if only_before is not None and s >= only_before: continue
        out.append(chg[d])
    return out

def fit_norm(x): return (st.mean(x), st.stdev(x))
def p_norm(cs, T): return ncdf((T - cs[0]) / cs[1])

def models(Y, T, walk=False):
    """probabilities P(change<=T) by model for held-out season Y (LOYO) ; walk=True uses only seasons < Y."""
    r = {}
    r["a_plan"] = p_norm(PLAN, T)
    for h in WINS:
        x = window_weeks(h, excl=None if walk else Y, only_before=Y if walk else None)
        r[f"b{h}"] = p_norm(fit_norm(x), T)
    r["c_seed"] = p_norm(SEED, T)
    ow = [chg[d] for d in wk if season[d] != Y and (not walk or season[d] < Y)]
    r["d_allw"] = (sum(v <= T for v in ow) + 0.5) / (len(ow) + 1)
    r["e_const"] = CONST
    return r

def scores(p, y):
    p = clip(p)
    return (-math.log(p if y else 1 - p), (p - y) ** 2)

def boot(clusters, nb=NB, stat=None):
    """clusters: dict cid -> list of values. returns (mean, lo90, hi90) of pooled mean over resampled clusters."""
    ids = list(clusters)
    sums = {c: sum(v) for c, v in clusters.items()}; cnt = {c: len(v) for c, v in clusters.items()}
    est = sum(sums.values()) / sum(cnt.values())
    r = []
    for _ in range(nb):
        pick_ = [random.choice(ids) for _ in ids]
        r.append(sum(sums[c] for c in pick_) / sum(cnt[c] for c in pick_))
    r.sort()
    return est, r[int(0.05 * nb)], r[int(0.95 * nb) - 1]

NAMES = ["a_plan", "b10", "b17", "b24", "c_seed", "d_allw", "e_const"]
PAIRS = [("a_plan", "c_seed"), ("b10", "c_seed"), ("b17", "c_seed"), ("b24", "c_seed"), ("d_allw", "c_seed"), ("e_const", "c_seed"),
         ("a_plan", "e_const"), ("a_plan", "b17"), ("b17", "d_allw")]

def run_scoring(T, walk=False, years=YEARS, verbose=True):
    # per-year per-model mean log loss / brier over the 2 weeks
    LL = {n: {} for n in NAMES}; BR = {n: {} for n in NAMES}; PM = {n: [] for n in NAMES}
    for Y in years:
        pr = models(Y, T, walk)
        for n in NAMES:
            ll = []; br = []
            for W in (W1, W2):
                y = 1 if W[Y] <= T else 0
                a, b = scores(pr[n], y); ll.append(a); br.append(b); PM[n].append(pr[n])
            LL[n][Y] = ll; BR[n][Y] = br
    nobs = sum(len(LL["a_plan"][Y]) for Y in years)
    hit = sum((W1[Y] <= T) + (W2[Y] <= T) for Y in years)
    if verbose:
        print(f"  T = {T:+.3f}: hits {hit}/{nobs}   mean predicted P by model: " + "  ".join(f"{n} {st.mean(PM[n]):.3f}" for n in NAMES))
        print("  model     logloss   brier   | (lower is better; mean over %d weeks)" % nobs)
        for n in NAMES:
            print(f"  {n:8s} {st.mean(sum(LL[n].values(), [])):8.4f} {st.mean(sum(BR[n].values(), [])):8.4f}")
        print("  difference (first minus second; NEGATIVE = first is better), year-cluster bootstrap 90%% [lo, hi]; years where first better (of %d):" % len(years))
    res = {}
    for A, B in PAIRS:
        row = []
        for nm, M in (("logloss", LL), ("brier", BR)):
            cl = {Y: [x - z for x, z in zip(M[A][Y], M[B][Y])] for Y in years}
            e, lo, hi = boot(cl)
            nb_ = sum(st.mean(v) < 0 for v in cl.values())
            row.append((nm, e, lo, hi, nb_))
        res[(A, B)] = row
        if verbose:
            print(f"  {A:7s} - {B:7s}  " + " | ".join(f"{nm} {e:+.4f} [{lo:+.4f},{hi:+.4f}] yrs {nb_}" for nm, e, lo, hi, nb_ in row))
    return res

print("\n== 1. LEAVE-ONE-YEAR-OUT SCORING of the fair (held-out season refit excludes the whole season; 20 weeks, 10 clusters)")
print("candidates: a_plan = Normal(%.1f, %.1f) fixed; b10/b17/b24 = Normal refit (mean, sd) on other seasons' weeks within +-10/17/24 days of Dec 25;" % PLAN)
print("            c_seed = Normal(%.2f, %.1f) ; d_allw = all-weeks frequency of change<=T in the other seasons (+0.5/n+1 smoothing); e_const = %.2f" % (SEED + (CONST,)))
print("fitted (c, s) per held-out season (window +-10 | +-17 | +-24):")
for Y in YEARS:
    f = [fit_norm(window_weeks(h, excl=Y)) for h in WINS]
    print(f"  hold out {Y}: " + " | ".join("c %+.2f s %.2f" % x for x in f))
full = [fit_norm(window_weeks(h)) for h in WINS]
print("  all seasons pooled: " + " | ".join("c %+.2f s %.2f (n=%d)" % (x[0], x[1], len(window_weeks(h))) for x, h in zip(full, WINS)))
print("  implied P(change<=%.3f): plan %.3f seed %.3f pooled fits %s all-weeks freq %.3f const %.2f" % (
    T_LIVE, p_norm(PLAN, T_LIVE), p_norm(SEED, T_LIVE), " ".join("%.3f" % p_norm(f, T_LIVE) for f in full), allfreq, CONST))
print("\n-- 1a. PRIMARY threshold (the live rung distance)")
primary = run_scoring(T_LIVE)
print("\n-- 1b. other thresholds (so the answer does not hinge on one number; e_const is only meaningful at the live rung)")
for T in THRS:
    if T == T_LIVE: continue
    run_scoring(T)
print("\n-- 1c. walk-forward variant of (b): fit only on seasons BEFORE the held-out year, scored 2018..2025 (needs >=2 earlier seasons incl. partial 2015)")
run_scoring(T_LIVE, walk=True, years=list(range(2018, 2026)))
print("\n-- 1d. caveat on (a): the planning cell was chosen after the 2016-2025 table was read (INVENTORY-113 section 9 scans the grid and quotes the sd 5.0 cell), so 'a' is NOT out of sample;")
print("   only the LOYO-refit 'b' rows and the walk-forward rows are. Also the seed's sd 3.6 is a post-API residual width, not a pre-API forecast width.")

# ------------------------------------------------------------------ 2. trading simulation
print("\n== 2. TRADING SIMULATION (honestly labelled: the price paid is the SEED'S OWN implied price for the threshold, not a historical market price)")
print("NO wins iff change<=T. Seed NO price = P_seed(change<=T) = 1 - P_seed(YES) (task text said '1 - P_seed(change<=T)'; read literally that would be the YES price 0.878 at T418,")
print("which is not what NO costs live (0.13); the economically correct NO price is used). Price variants: 'live-like' = seed prob rounded UP to the cent (T418: 0.122 -> 0.13 = live ask); 'exact' = seed prob.")
print("Fee = ceil-to-cent(0.07*C*p*(1-p)) dollars at C=1000, divided by C. Net cents/contract = 100*(win - price - fee/C).")
def ceil_cent(x): return math.ceil(round(x * 100, 9)) / 100
def fee_per(p, C=1000): return math.ceil(round(0.07 * C * p * (1 - p) * 100, 9)) / 100 / C
def net_cents(win, price): return 100 * (win - price - fee_per(price))
print("price/fee at each threshold:")
PR = {}
for T in THRS:
    ps = p_norm(SEED, T)
    PR[T] = (ps, ceil_cent(ps))
    print(f"  T {T:+.3f}: seed P(change<=T) {ps:.4f}  live-like NO price {PR[T][1]:.2f}  fee/contract {100*fee_per(PR[T][1]):.3f}c  break-even prob {PR[T][1]+fee_per(PR[T][1]):.4f}  (exact price {ps:.4f} -> break-even {ps+fee_per(ps):.4f})")

def sim(T, weeks, mode="live"):
    pr = PR[T][1] if mode == "live" else PR[T][0]
    cl = defaultdict(list)
    for d in weeks: cl[season[d]].append(net_cents(1 if chg[d] <= T else 0, pr))
    return cl
ye_weeks = [W1d[y] for y in YEARS] + [W2d[y] for y in YEARS]
def near(center_md, h):
    return [d for d in wk if min(abs((d - dt.date(y, *center_md)).days) for y in range(d.year - 1, d.year + 2)) <= h]
sets = {
    "year-end W1+W2 (20 wk, 10 clusters)": ye_weeks,
    "ALL 572 weeks": wk,
    "all weeks OUTSIDE +-24d of Dec 25": [d for d in wk if abs(off[d]) > 24],
    "June Fridays (all)": [d for d in wk if d.month == 6],
    "August Fridays (all)": [d for d in wk if d.month == 8],
    "+-10d around Jun 25": near((6, 25), 10),
    "+-10d around Aug 25": near((8, 25), 10),
}
for T in THRS:
    print(f"\n-- 2a. T = {T:+.3f}  (live-like price {PR[T][1]:.2f}, break-even {PR[T][1]+fee_per(PR[T][1]):.4f})")
    print("  sample                                   n    hit rate   mean net c/contract   cluster-boot90 [lo, hi]   (clusters = seasons or calendar years)")
    for lab, ws in sets.items():
        cl = sim(T, ws)
        if lab.startswith("June") or lab.startswith("August") or "Jun" in lab or "Aug" in lab:
            cl = defaultdict(list)
            for d in ws: cl[d.year].append(net_cents(1 if chg[d] <= T else 0, PR[T][1]))
        e, lo, hi = boot(cl)
        nn = sum(len(v) for v in cl.values()); hr = sum(chg[d] <= T for d in ws) / len(ws)
        print(f"  {lab:40s} {nn:4d}   {hr:6.3f}     {e:+8.2f}            [{lo:+7.2f}, {hi:+7.2f}]  ({len(cl)} clusters)")
    # year-end minus the same seasons' non-year-end weeks (paired by season)
    ye = set(ye_weeks)
    cl = {}
    seasons = sorted({season[d] for d in ye_weeks})
    diffs = {}
    for Y in seasons:
        a = [net_cents(1 if chg[d] <= T else 0, PR[T][1]) for d in (W1d[Y], W2d[Y])]
        b = [net_cents(1 if chg[d] <= T else 0, PR[T][1]) for d in wk if season[d] == Y and abs(off[d]) > 24]
        diffs[Y] = st.mean(a) - st.mean(b)
    ds = list(diffs.values()); es = st.mean(ds)
    rr = sorted(st.mean(random.choice(ds) for _ in ds) for _ in range(NB))
    print(f"  year-end minus SAME-season weeks outside +-24d (paired, per season): mean {es:+.2f}c  boot90 [{rr[int(.05*NB)]:+.2f}, {rr[int(.95*NB)-1]:+.2f}]  seasons where year-end better {sum(v>0 for v in ds)}/10")
    # exact price variant
    cl = sim(T, ye_weeks, "exact"); e, lo, hi = boot(cl)
    print(f"  year-end with EXACT seed price {PR[T][0]:.4f}: mean net {e:+.2f}c  boot90 [{lo:+.2f}, {hi:+.2f}]")

print("\n-- 2b. calendar-position placebo: shift the (W1,W2) pair by k weeks (k=0 is Dec 22-Jan 4), score each position over the years where both weeks exist")
def pair_weeks(k, y):
    a = dt.date(y, 12, 22) + dt.timedelta(days=7 * k)
    ws = [d for d in wk if a <= d <= a + dt.timedelta(days=13)]
    return ws if len(ws) == 2 else None
for T in (T_LIVE, -4.0, -7.0):
    rows = []
    for k in range(52):
        ws = []
        for y in YEARS:
            p = pair_weeks(k, y)
            if p: ws += p
        if len(ws) < 16: continue
        hit = sum(chg[d] <= T for d in ws)
        mid = dt.date(2025, 12, 22) + dt.timedelta(days=7 * k)
        rows.append((k, mid, len(ws), hit, hit / len(ws), st.mean(net_cents(1 if chg[d] <= T else 0, PR[T][1]) for d in ws)))
    ye = [r for r in rows if r[0] == 0][0]
    rank = 1 + sum(r[5] > ye[5] + 1e-9 for r in rows); ties = sum(abs(r[5] - ye[5]) < 1e-9 for r in rows) - 1
    allnets = sorted((r[5] for r in rows), reverse=True)
    print(f"  T={T:+.3f}: year-end position hits {ye[3]}/{ye[2]} net {ye[5]:+.2f}c ranks {rank} of {len(rows)} positions by mean net (ties with {ties} others); median position net {st.median(allnets):+.2f}c; positions with net>0: {sum(r[5]>0 for r in rows)}")
    if T == T_LIVE:
        for r in sorted(rows, key=lambda r: -r[5])[:12]:
            print(f"      k={r[0]:2d} start Fri-pair ~{(r[1]).strftime('%b %d')}: hits {r[3]}/{r[2]} = {r[4]:.3f}  net {r[5]:+.2f}c")

# ------------------------------------------------------------------ 3. my own fair
print("\n== 3. WHAT FAIR DOES THE EVIDENCE SUPPORT? (T = %.3f)" % T_LIVE)
ye_cl = {y: [1.0 * (W1[y] <= T_LIVE), 1.0 * (W2[y] <= T_LIVE)] for y in YEARS}
e, lo, hi = boot(ye_cl)
print("year-end hit rate 7/20 = %.3f, year-cluster boot90 [%.3f, %.3f]" % (e, lo, hi))
# bootstrap pooled normal fit over seasons
def boot_window_fit(h):
    sea = sorted({season[d] for d in wk if abs(off[d]) <= h})
    byS = {s: [chg[d] for d in wk if season[d] == s and abs(off[d]) <= h] for s in sea}
    ests = []
    for _ in range(NB):
        x = [v for s in [random.choice(sea) for _ in sea] for v in byS[s]]
        ests.append(p_norm(fit_norm(x), T_LIVE))
    ests.sort()
    xs = [v for s in sea for v in byS[s]]
    emp = sum(v <= T_LIVE for v in xs) / len(xs)
    return p_norm(fit_norm(xs), T_LIVE), ests[int(.05 * NB)], ests[int(.95 * NB) - 1], emp, len(xs), len(sea)
for h in WINS:
    pf, lo, hi, emp, n, ns = boot_window_fit(h)
    print(f"  window +-{h}d: pooled normal P {pf:.3f} season-cluster boot90 [{lo:.3f}, {hi:.3f}] ; empirical freq {emp:.3f} (n={n} weeks, {ns} seasons)")
cl_all = defaultdict(list)
for d in wk: cl_all[season[d]].append(1.0 * (chg[d] <= T_LIVE))
e, lo, hi = boot(cl_all)
print("  all 572 weeks: frequency %.3f season-cluster boot90 [%.3f, %.3f]" % (e, lo, hi))
print("  all weeks OUTSIDE +-24d of Dec 25: frequency %.3f" % (sum(chg[d] <= T_LIVE for d in wk if abs(off[d]) > 24) / sum(1 for d in wk if abs(off[d]) > 24)))
base = sum(v <= T_LIVE for v in window_weeks(17)) / len(window_weeks(17))
print("  Beta-binomial shrinkage of the 7/20 year-end hits toward the +-17d window rate %.3f with prior strength n0 weeks (arbitrary; sensitivity only):" % base)
for n0 in (10, 20, 40, 80):
    a0 = base * n0; b0 = (1 - base) * n0
    post = (a0 + 7) / (n0 + 20)
    # posterior 90% by sampling beta
    sm = sorted(random.betavariate(a0 + 7, b0 + 13) for _ in range(20000))
    print(f"     n0={n0:3d}: posterior mean {post:.3f}  90% [{sm[1000]:.3f}, {sm[18999]:.3f}]")
print("  break-even at the live NO ask 0.13 incl. fee: %.4f" % (0.13 + fee_per(0.13)))
