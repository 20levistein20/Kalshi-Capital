"""p4-roll-risk-2026-12-26.py -- P4 quant, PAPER MONEY. Anchor-roll risk of the daily AAA ladders (KXAAAGASD, KXDIESELD).
Run from the repo root:  python3 -I -W ignore research/notes/p4-roll-risk-2026-12-26.py
Writes research/notes/p4-roll-risk-2026-12-26.out.txt (and prints it). READ-ONLY on data/, engine/, strategies/.

=====================================================================================================================
PRE-REGISTRATION (written BEFORE any outcome was computed; the script only implements it, no threshold is tuned)
=====================================================================================================================
CELL (gas):  'the D ladder centre sits >= 1.0c below the last exact print, after a run of >= 3 consecutive days with
              |print change| <= 0.6c'.
 - D ladder      = the daily event D(T) (event date T) read at its EVALUATION FRAME: the first frame of D(T) with ts >=
                   max(16:00Z of the UTC day D(T) is listed on, settle-ts of the print P(T-1)) and ts <= close, that has
                   >= 3 two-sided rungs and a 0.5 crossing. That is the first frame at which P(T-1) is publicly known,
                   so no later information enters. Centre = the bot's own `crossing` (probit-linear).
 - last print    = P(T-1), the exact print of D(T-1). Run = number k of consecutive most recent daily changes
                   P(j)-P(j-1), j = T-1, T-2, ..., with |change| <= 0.6c (gas). Cell = (k >= 3) AND
                   (P(T-1) - centre >= 1.0c).
 - diesel        = same cell with both thresholds (0.6c and 1.0c) multiplied by
                   ratio = median|daily print change|(diesel) / median|daily print change|(gas), each median taken over
                   the changes dated <= T-1 only (expanding window, >= 20 changes each, else the event is 'not ratable').
                   (A full-sample ratio is printed as a diagnostic only.)
 - scored outcomes (computed only after membership is fixed): e = P(T) - centre (cents); s = sign(P(T) - P(T-1)).
 - cell vs outside: n, mean e, sd e, mean |e|, share(s<0), share(s>0), binomial test of share(s<0) vs 0.5, Fisher exact
   in-cell vs outside; MDE of both. n episodes (runs of consecutive event dates in the cell) is reported as the
   effective n. The live D-27 event (print not yet published) is shown as 'LIVE' and not scored.
 - 'N tried' counts every cell computed in the PART 2 section (including the extra descriptive ones, which are
   labelled so; the two pre-registered cells are gas and diesel).
PART 1 definitions (also fixed in advance):
 - qualifying frame = >= 3 two-sided rungs (yb and ya both quoted) AND a 0.5 crossing by the bot's `crossing`
   (rung value = mid if two-sided, else the bid if >= 0.5; adjacent in the full strike list). frame ts <= close.
 - d(n) = centre(D(n+1) at its FIRST qualifying frame) - centre(D(n) at its LAST frame <= close that has a 0.5 crossing;
   no rung-count minimum there, as in the brief: it asks for >= 3 two-sided rungs only at the FIRST frame).
   [CORRECTION logged: the first version of this script also demanded >= 3 two-sided rungs at the last frame; that was my
   own over-reading of the brief and gave d = -0.87c for the 12-26 -> D-27 roll against the desk's -1.5c. I changed the
   last-frame rule to the brief's wording after seeing that one number; the stricter rule is kept as a sensitivity.
   PART 2 does not use the last-frame rule and is unaffected.]
 - e(n) = P(D(n)) - centre(D(n) at its FIRST qualifying frame)  (a day ahead: the first frame after listing).
 - decomposition: a = c_first(n+1) - P(n) (the print change the new ladder calls from the last print),
   b = P(n) - c_last(n) (the old ladder's error at its last frame), so d = a + b exactly; r = P(n+1) - P(n) the realised
   next print change, r = a + e(n+1) exactly. Test: sign(d) vs sign(r) exact binomial (zeros dropped), also sign(a).
 - CIs: moving week blocks (ISO week of the later event date), 4000 resamples, seeded; n_eff = var_iid / var_block-boot.

DATA CAVEAT (state in any result): panel.history_frames are HOURLY CLOSING bid/ask (ts = end of the hour, one quote an
hour, sizes 0, no perps); panel.frames(data) (recorded, from 2026-12-19 23:36Z) are every ~30 min with real sizes. Rolls
and errors are therefore measured on hourly closing quotes for 2026-08-22..12-19 and on 30-min books afterwards.
=====================================================================================================================
"""
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, ".")
import csv, math, random, datetime as dt
from collections import defaultdict
from types import SimpleNamespace
from engine import panel
from strategies.p4_fuel.p4_gas_ladder_drift import crossing, rung_value

DATA = "data"
OUTF = "research/notes/p4-roll-risk-2026-12-26.out.txt"
CSVF = "research/notes/p4-aaa-exact-prints-2026-12-26/aaa_exact_prints.csv"
SERIES = {"KXAAAGASD": "gas", "KXDIESELD": "diesel"}
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
B = 4000
NEED_C = 0.50          # the bot's shift 'need' at its last judge, from pods/P4/desk/2026-12-26.md (17:35Z); illustrative only
EPS = 1e-9
out = []


def P(s=""):
    out.append(s)


def evdate(ev):
    t = ev.split("-")[-1]
    return dt.date(2000 + int(t[:2]), MON[t[2:5]], int(t[5:7]))


def zt(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%MZ")


# ------------------------------------------------------------------ data
ev_frames = defaultdict(list)     # event -> [(ts, src, [(floor, yb, ya)])]
ev_open, ev_close, ev_fuel = {}, {}, {}
WSERIES = {"KXAAAGASW": "gas", "KXDIESELW": "diesel"}
w_frames = defaultdict(dict)      # weekly event -> ts -> rungs   (PART 4 only)
w_close, w_fuel = {}, {}
for src, it in (("hist", panel.history_frames(DATA)), ("rec", panel.frames(DATA))):
    for fr in it:
        rows = defaultdict(list)
        for m in fr["markets"]:
            f = SERIES.get(m.get("series"))
            if f and m.get("strike") and m["strike"].get("floor") is not None:
                e = m["event"]
                rows[e].append((float(m["strike"]["floor"]), m.get("yb"), m.get("ya")))
                ev_open[e], ev_close[e], ev_fuel[e] = m["open"], m["close"], f
        for e, r in rows.items():
            ev_frames[e].append((fr["ts"], src, sorted(r)))
        wr = defaultdict(list)
        for m in fr["markets"]:
            f = WSERIES.get(m.get("series"))
            if f and m.get("strike") and m["strike"].get("floor") is not None:
                wr[m["event"]].append((float(m["strike"]["floor"]), m.get("yb"), m.get("ya")))
                w_close[m["event"]], w_fuel[m["event"]] = m["close"], f
        for e, r in wr.items():
            w_frames[e][fr["ts"]] = sorted(r)
for e in ev_frames:
    ev_frames[e].sort(key=lambda x: x[0])

PR = panel.prints(DATA)
prints = {f: {} for f in SERIES.values()}          # fuel -> date -> (v, settle ts)
for e, v in PR.items():
    f = ev_fuel.get(e) or SERIES.get(v.get("series"))
    if f and e.split("-")[0][2:] in SERIES:
        prints[f][evdate(e)] = (float(v["v"]), v.get("ts"))
csvp = {r["date"]: r for r in csv.DictReader(open(CSVF))}
mism = {f: sum(1 for d, (v, _) in prints[f].items() if d.isoformat() in csvp and abs(float(csvp[d.isoformat()][f]) - v) > 1e-9) for f in SERIES.values()}
nincsv = {f: sum(1 for d in prints[f] if d.isoformat() in csvp) for f in SERIES.values()}

events = {f: sorted((e for e in ev_frames if ev_fuel[e] == f), key=lambda e: evdate(e)) for f in SERIES.values()}


# ------------------------------------------------------------------ centres
def n2(rungs):
    return sum(1 for _, b, a in rungs if b is not None and a is not None)


def centre_bot(rungs):
    """The bot's own crossing on the full strike list (value None = unusable)."""
    rows = []
    for k, b, a in rungs:
        m = SimpleNamespace(yb=b, ya=a)
        rows.append((k, rung_value(m), m))
    c = crossing(rows)
    return None if c is None else c["x"]


def centre_lin(rungs):
    """Sensitivity: linear crossing of two-sided mids only (both rungs two-sided and adjacent)."""
    mid = [((b + a) / 2 if b is not None and a is not None else None) for _, b, a in rungs]
    for i in range(1, len(rungs)):
        if mid[i] is not None and mid[i] < 0.5:
            if mid[i - 1] is None or mid[i - 1] < 0.5:
                return None
            k0, k1, v0, v1 = rungs[i - 1][0], rungs[i][0], mid[i - 1], mid[i]
            return k0 + (k1 - k0) * (v0 - 0.5) / (v0 - v1)
    return None


def centre_nowide(rungs):
    """Sensitivity: the bot's crossing with rungs whose spread is > 0.20 made unusable."""
    r2 = [(k, (None if (b is not None and a is not None and a - b > 0.20 + EPS) else b),
           (None if (b is not None and a is not None and a - b > 0.20 + EPS) else a)) for k, b, a in rungs]
    return centre_bot(r2)


def qual(fr_rungs, cf):
    if n2(fr_rungs) < 3:
        return None
    return cf(fr_rungs)


def ends(e, cf, lastn2=0):
    """(first, last) frames of event e as dicts, honouring open <= ts <= close. first = first frame with >= 3 two-sided
    rungs and a crossing; last = last frame with a crossing and >= lastn2 two-sided rungs (0 = no minimum)."""
    fr = [x for x in ev_frames[e] if ev_open[e] <= x[0] <= ev_close[e]]
    first = last = None
    for ts, src, r in fr:
        c = qual(r, cf)
        if c is not None:
            first = dict(ts=ts, src=src, c=c, nr=len(r), n2=n2(r), lead=(ev_close[e] - ts) / 3600, after=(ts - ev_open[e]) / 3600)
            break
    for ts, src, r in reversed(fr):
        c = cf(r) if n2(r) >= lastn2 else None
        if c is not None:
            last = dict(ts=ts, src=src, c=c, nr=len(r), n2=n2(r), lead=(ev_close[e] - ts) / 3600, after=(ts - ev_open[e]) / 3600)
            break
    nfirst_n2 = next((x[0] for x in fr if n2(x[2]) >= 3), None)
    return first, last, (nfirst_n2 is not None and first is not None and nfirst_n2 != first["ts"])


# ------------------------------------------------------------------ stats helpers
def mean(x): return sum(x) / len(x)
def var(x):
    m = mean(x); return sum((a - m) ** 2 for a in x) / (len(x) - 1) if len(x) > 1 else float("nan")
def sd(x): return math.sqrt(var(x))
def med(x):
    s = sorted(x); n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])
def f2(x, d=2): return "nan" if x != x else f"{x:.{d}f}"
def pct(x): return "nan" if x != x else f"{100 * x:.1f}%"


def blockkey(d):
    y, w, _ = d.isocalendar()
    return y * 100 + w


def block_boot(vals, blocks, stat, seed, nb=B):
    keys = sorted(set(blocks))
    G = [[v for v, b in zip(vals, blocks) if b == k] for k in keys]
    rng = random.Random(seed)
    res = []
    for _ in range(nb):
        s = []
        for _ in keys:
            s.extend(G[rng.randrange(len(keys))])
        try:
            r = stat(s)
        except (ZeroDivisionError, ValueError):
            continue
        if r == r:
            res.append(r)
    res.sort()
    n = len(res)
    return res[int(0.025 * n)], res[int(0.975 * n) - 1], var(res)


def lag1(x):
    if len(x) < 3:
        return float("nan")
    m = mean(x); den = sum((a - m) ** 2 for a in x)
    return sum((x[i] - m) * (x[i + 1] - m) for i in range(len(x) - 1)) / den if den else float("nan")


def binom_p(k, n):
    """exact two-sided binomial p, p0 = 0.5"""
    if n == 0:
        return float("nan")
    tail = sum(math.comb(n, i) for i in range(max(k, n - k), n + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def fisher_p(a, b, c, d):
    """two-sided Fisher exact for [[a,b],[c,d]]"""
    n1, n2_, k = a + b, c + d, a + c
    N = n1 + n2_
    def pr(x): return math.comb(n1, x) * math.comb(n2_, k - x) / math.comb(N, k)
    p0 = pr(a)
    return min(1.0, sum(pr(x) for x in range(max(0, k - n2_), min(n1, k) + 1) if pr(x) <= p0 * (1 + 1e-12)))


def mde_exact(n, power=0.8, alpha=0.05):
    """smallest |p1-0.5| such that the exact two-sided binomial test (p0 = .5, n trials) has power >= 0.8"""
    if n < 1:
        return float("nan")
    crit = [k for k in range(n + 1) if binom_p(k, n) <= alpha]
    if not crit:
        return float("nan")
    for step in range(1, 500):
        p1 = 0.5 + step / 1000
        pw = sum(math.comb(n, k) * p1 ** k * (1 - p1) ** (n - k) for k in crit)
        if pw >= power:
            return step / 1000
    return float("nan")


def summ(name, vals, blocks, seed, kind="cents"):
    """n, mean, median, sd, shares |x|>=1.0c, >=1.1c, mean|x| with week-block-bootstrap 95% CIs and n_eff."""
    n = len(vals)
    if n < 3:
        P(f"  {name}: n {n} (too few)")
        return
    mu, m_, s_ = mean(vals), med(vals), sd(vals)
    shares = {t: mean([1.0 if abs(v) >= t - EPS else 0.0 for v in vals]) for t in (1.0, 1.1)}
    ma = mean([abs(v) for v in vals])
    lo, hi, vm = block_boot(vals, blocks, mean, seed)
    nweek = len(set(blocks))
    neff = s_ ** 2 / vm if vm > 0 else float("nan")
    tlo, thi = mu - 1.96 * s_ / math.sqrt(n), mu + 1.96 * s_ / math.sqrt(n)
    P(f"  {name}: n {n} (weeks {nweek}, lag-1 autocorr {f2(lag1(vals), 2)})")
    P(f"    mean {f2(mu)}c  [block95 {f2(lo)}, {f2(hi)}]  [iid95 {f2(tlo)}, {f2(thi)}]  n_eff(mean) {f2(neff, 1)}")
    mlo, mhi, _ = block_boot(vals, blocks, med, seed + 1)
    P(f"    median {f2(m_)}c  [block95 {f2(mlo)}, {f2(mhi)}]")
    slo, shi, _ = block_boot(vals, blocks, sd, seed + 2)
    P(f"    sd {f2(s_)}c  [block95 {f2(slo)}, {f2(shi)}]")
    alo, ahi, va = block_boot([abs(v) for v in vals], blocks, mean, seed + 3)
    P(f"    mean|x| {f2(ma)}c  [block95 {f2(alo)}, {f2(ahi)}]  n_eff {f2(var([abs(v) for v in vals]) / va, 1) if va > 0 else 'nan'}")
    for t in (1.0, 1.1):
        sh = shares[t]
        thr = lambda s_list, t=t: mean([1.0 if abs(v) >= t - EPS else 0.0 for v in s_list])
        lo2, hi2, v2 = block_boot(vals, blocks, thr, seed + 10 + int(t * 10))
        ne = sh * (1 - sh) / v2 if v2 > 0 and 0 < sh < 1 else float("nan")
        k = sum(1 for v in vals if abs(v) >= t - EPS)
        P(f"    share |x| >= {t:.1f}c: {k}/{n} = {pct(sh)}  [block95 {pct(lo2)}, {pct(hi2)}]  n_eff {f2(ne, 1)}")


# ------------------------------------------------------------------ PART 1
P("p4-roll-risk-2026-12-26.out: anchor-roll risk of the AAA daily ladders (PAPER MONEY; read-only; re-runnable)")
P("DATA: history frames (panel.history_frames) = HOURLY CLOSING bid/ask, ts = end of hour, sizes 0, no perps, 2026-08-17..12-19 04:00Z;")
P("      recorded frames (panel.frames) = ~30 min, real sizes, from 2026-12-19 23:36Z. Quotes of the two kinds are mixed in one series.")
P(f"prints: panel.prints; csv cross-check (aaa_exact_prints.csv): events matched gas {nincsv['gas']} diesel {nincsv['diesel']}, value mismatches gas {mism['gas']} diesel {mism['diesel']}")
for f in SERIES.values():
    es = events[f]
    P(f"  {f}: {len(es)} D events {evdate(es[0])} .. {evdate(es[-1])}; prints {len(prints[f])}; frames per event min {min(len(ev_frames[e]) for e in es)} max {max(len(ev_frames[e]) for e in es)}")
P()

CF = {"bot crossing (primary)": (centre_bot, 0), "bot crossing, last frame needs >= 3 two-sided rungs (sensitivity)": (centre_bot, 3),
      "linear two-sided mids (sensitivity)": (centre_lin, 0), "bot crossing, spread>0.20 rungs dropped (sensitivity)": (centre_nowide, 0)}
ROLLS = {}   # (cfname, fuel) -> list of dicts


def build(cfn, cf, f, lastn2=0):
    es = events[f]
    E = {e: ends(e, cf, lastn2) for e in es}
    rolls, evs = [], []
    for i, e in enumerate(es):
        first, last, shifted = E[e]
        T = evdate(e)
        pv = prints[f].get(T)
        evs.append(dict(e=e, T=T, first=first, last=last, P=pv[0] if pv else None, shifted=shifted))
    for x, y in zip(evs, evs[1:]):
        if (y["T"] - x["T"]).days != 1 or x["last"] is None or y["first"] is None:
            continue
        d = (y["first"]["c"] - x["last"]["c"]) * 100
        r = dict(T0=x["T"], T1=y["T"], d=d, c_last=x["last"]["c"], c_first=y["first"]["c"], last=x["last"], first=y["first"],
                 P0=x["P"], P1=y["P"], blk=blockkey(y["T"]))
        r["a"] = (y["first"]["c"] - x["P"]) * 100 if x["P"] is not None else None
        r["b"] = (x["P"] - x["last"]["c"]) * 100 if x["P"] is not None else None
        r["r"] = (y["P"] - x["P"]) * 100 if (x["P"] is not None and y["P"] is not None) else None
        r["e_next"] = (y["P"] - y["first"]["c"]) * 100 if y["P"] is not None else None
        r["src"] = "hist" if (x["last"]["src"] == "hist" and y["first"]["src"] == "hist") else ("rec" if (x["last"]["src"] == "rec" and y["first"]["src"] == "rec") else "mixed")
        rolls.append(r)
    ROLLS[(cfn, f)] = (rolls, evs)


for cfn, (cf, ln2) in CF.items():
    for f in SERIES.values():
        build(cfn, cf, f, ln2)

PRIM = "bot crossing (primary)"
P("=" * 100)
P("PART 1a  COVERAGE (primary centre: the bot's crossing)")
for f in SERIES.values():
    rolls, evs = ROLLS[(PRIM, f)]
    nf = sum(1 for x in evs if x["first"]); nl = sum(1 for x in evs if x["last"])
    sh = sum(1 for x in evs if x["shifted"])
    P(f"  {f}: events {len(evs)}; with a qualifying FIRST frame {nf}; with a LAST frame (any crossing) {nl}; rolls measurable {len(rolls)} of {len(evs) - 1};"
      f" events whose first >=3-two-sided-rung frame has no crossing (so first qualifying is later) {sh}")
    fl = [x["first"]["after"] for x in evs if x["first"]]; ll = [x["last"]["lead"] for x in evs if x["last"]]
    fn = [x["first"]["n2"] for x in evs if x["first"]]; ln = [x["last"]["n2"] for x in evs if x["last"]]
    P(f"      first frame: hours after listing (open) min {f2(min(fl), 1)} median {f2(med(fl), 1)} max {f2(max(fl), 1)}; two-sided rungs min {min(fn)} median {f2(med(fn), 1)}")
    P(f"      last frame: hours before close min {f2(min(ll), 1)} median {f2(med(ll), 1)} max {f2(max(ll), 1)}; two-sided rungs min {min(ln)} median {f2(med(ln), 1)}")
    late = [x for x in evs if x["first"] and x["first"]["after"] > 3]
    P(f"      events whose first qualifying frame is > 3h after listing: {len(late)} ({', '.join(str(x['T']) for x in late) or 'none'})")
    srcs = defaultdict(int)
    for r in rolls:
        srcs[r["src"]] += 1
    P(f"      rolls by quote source: {dict(sorted(srcs.items()))}")
    gap = [(r["first"]["ts"] - r["last"]["ts"]) / 3600 for r in rolls]
    P(f"      hours from the old ladder's last frame to the new ladder's first frame: min {f2(min(gap), 1)} median {f2(med(gap), 1)} max {f2(max(gap), 1)}")
P()

P("=" * 100)
P("PART 1b  ROLL d = centre(D(n+1) first qualifying frame) - centre(D(n) last frame with a crossing), cents (includes the 12-26 -> D-27 roll that triggered the request)")
for f in SERIES.values():
    rolls, _ = ROLLS[(PRIM, f)]
    summ(f"{f} d, all rolls", [r["d"] for r in rolls], [r["blk"] for r in rolls], 1000 + len(f))
    ex = [r for r in rolls if r["T1"] != dt.date(2026, 12, 27)]
    ds = [r["d"] for r in ex]
    k = sum(1 for v in ds if abs(v) >= 1.0 - EPS); k2 = sum(1 for v in ds if abs(v) >= 1.1 - EPS)
    P(f"    ex the 12-26 -> D-27 roll: n {len(ds)} mean {f2(mean(ds))}c sd {f2(sd(ds))}c mean|d| {f2(mean([abs(v) for v in ds]))}c share>=1.0c {k}/{len(ds)} share>=1.1c {k2}/{len(ds)}")
    pos = sum(1 for r in rolls if r["d"] > 0)
    P(f"    sign of d: positive {pos}, negative {sum(1 for r in rolls if r['d'] < 0)}, zero {sum(1 for r in rolls if r['d'] == 0)}; mean d is the drift of the anchor per roll")
    for srcn in ("hist", "rec", "mixed"):
        sub = [r["d"] for r in rolls if r["src"] == srcn]
        if sub:
            P(f"    by source {srcn}: n {len(sub)} mean {f2(mean(sub))}c mean|d| {f2(mean([abs(v) for v in sub]))}c sd {f2(sd(sub)) if len(sub) > 1 else 'nan'}c share>=1.0c {sum(1 for v in sub if abs(v) >= 1 - EPS)}/{len(sub)}")
    sub = [r for r in rolls if r["first"]["after"] <= 3]
    sd_ = [r["d"] for r in sub]
    P(f"    robustness: rolls whose new ladder's first qualifying frame is <= 3h after listing: n {len(sd_)} mean|d| {f2(mean([abs(v) for v in sd_]))}c sd {f2(sd(sd_))}c share>=1.0c {sum(1 for v in sd_ if abs(v) >= 1 - EPS)}/{len(sd_)}")
    for cfn in CF:
        if cfn == PRIM:
            continue
        rr, _ = ROLLS[(cfn, f)]
        v = [r["d"] for r in rr]
        P(f"    robustness [{cfn}]: n {len(v)} mean {f2(mean(v))}c sd {f2(sd(v))}c mean|d| {f2(mean([abs(x) for x in v]))}c share>=1.0c {sum(1 for x in v if abs(x) >= 1 - EPS)}/{len(v)} share>=1.1c {sum(1 for x in v if abs(x) >= 1.1 - EPS)}/{len(v)}")
    # diff between centres on same rolls
    prim = {r["T1"]: r["d"] for r in rolls}
    for cfn in CF:
        if cfn == PRIM:
            continue
        rr, _ = ROLLS[(cfn, f)]
        df = [abs(r["d"] - prim[r["T1"]]) for r in rr if r["T1"] in prim]
        P(f"    d under [{cfn}] vs primary on {len(df)} common rolls: mean |difference| {f2(mean(df))}c max {f2(max(df))}c")
P()

P("=" * 100)
P("PART 1c  FORECAST ERROR e = P(D(n)) - centre(D(n) at its first qualifying frame), cents (about a day ahead)")
for f in SERIES.values():
    rolls, evs = ROLLS[(PRIM, f)]
    ee = [((x["P"] - x["first"]["c"]) * 100, blockkey(x["T"]), x["first"]["lead"], x["first"]["src"]) for x in evs if x["first"] and x["P"] is not None]
    summ(f"{f} e", [v[0] for v in ee], [v[1] for v in ee], 2000 + len(f))
    P(f"    first-frame lead to close: min {f2(min(v[2] for v in ee), 1)}h median {f2(med([v[2] for v in ee]), 1)}h max {f2(max(v[2] for v in ee), 1)}h")
    for srcn in ("hist", "rec"):
        sub = [v[0] for v in ee if v[3] == srcn]
        if len(sub) > 1:
            P(f"    by source {srcn}: n {len(sub)} mean {f2(mean(sub))}c sd {f2(sd(sub))}c mean|e| {f2(mean([abs(v) for v in sub]))}c")
    # e at the last frame (final-day error b), for reference
    bb = [r["b"] for r in rolls if r["b"] is not None]
    P(f"    reference: error of the OLD ladder at its last frame b = P - c_last: n {len(bb)} mean {f2(mean(bb))}c sd {f2(sd(bb))}c mean|b| {f2(mean([abs(v) for v in bb]))}c")
P()

P("=" * 100)
P("PART 1d  d vs the realised print change: d = a + b, r = a + e(n+1), a = c_first(n+1) - P(n), b = P(n) - c_last(n), r = P(n+1) - P(n)  (cents)")
SIGNTEST = {}
for f in SERIES.values():
    rolls, _ = ROLLS[(PRIM, f)]
    R = [r for r in rolls if r["r"] is not None]
    bad = max(abs(r["d"] - (r["a"] + r["b"])) for r in R), max(abs(r["r"] - (r["a"] + r["e_next"])) for r in R)
    P(f"  {f}: n {len(R)} rolls with prints on both sides; identity check max|d-(a+b)| {bad[0]:.2e}c, max|r-(a+e')| {bad[1]:.2e}c")
    dv = [r["d"] for r in R]; av = [r["a"] for r in R]; bv = [r["b"] for r in R]; rv = [r["r"] for r in R]; ev_ = [r["e_next"] for r in R]
    blk = [r["blk"] for r in R]
    P(f"    sd: d {f2(sd(dv))}  a {f2(sd(av))}  b {f2(sd(bv))}  r {f2(sd(rv))}  e' {f2(sd(ev_))};  mean: d {f2(mean(dv))}  a {f2(mean(av))}  b {f2(mean(bv))}  r {f2(mean(rv))}")
    cov_ab = sum((x - mean(av)) * (y - mean(bv)) for x, y in zip(av, bv)) / (len(R) - 1)
    P(f"    share of var(d) from a {f2(var(av) / var(dv), 2)}, from b {f2(var(bv) / var(dv), 2)}, from 2cov(a,b) {f2(2 * cov_ab / var(dv), 2)}")

    def ols(pairs):
        xs = [p[0] for p in pairs]; ys = [p[1] for p in pairs]
        mx, my = mean(xs), mean(ys); sxx = sum((x - mx) ** 2 for x in xs)
        return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    for lab, xv in (("d", dv), ("a", av)):
        pairs = list(zip(xv, rv))
        bt = ols(pairs)
        lo, hi, _ = block_boot(pairs, blk, ols, 3000 + len(f) + ord(lab))
        mx, my = mean(xv), mean(rv); sxx = sum((x - mx) ** 2 for x in xv); sxy = sum((x - mx) * (y - my) for x, y in zip(xv, rv)); syy = sum((y - my) ** 2 for y in rv)
        P(f"    OLS r on {lab}: slope {f2(bt, 3)}  [block95 {f2(lo, 3)}, {f2(hi, 3)}]  corr {f2(sxy / math.sqrt(sxx * syy), 3)}  (slope 1 = ladder fully forecasts the next print change)")
    for lab, xv, sel in (("d", dv, None), ("a", av, None), ("d, |d| >= 1.0c only", dv, 1.0)):
        pairs = [(x, y, bk) for x, y, bk in zip(xv, rv, blk) if (sel is None or abs(x) >= sel - EPS)]
        nz = [(x, y, bk) for x, y, bk in pairs if abs(x) > EPS and abs(y) > EPS]
        ag = sum(1 for x, y, _ in nz if (x > 0) == (y > 0))
        n = len(nz)
        hit = lambda s: mean([1.0 if (p[0] > 0) == (p[1] > 0) else 0.0 for p in s])
        lo, hi, vv = block_boot([(x, y) for x, y, _ in nz], [bk for _, _, bk in nz], hit, 4000 + len(f) + len(lab)) if n > 5 else (float("nan"),) * 3
        pb = binom_p(ag, n)
        P(f"    sign({lab}) == sign(r): {ag}/{n} = {pct(ag / n) if n else 'nan'} (zeros dropped: {len(pairs) - n}); exact binomial p (vs 0.5) {f2(pb, 4)}; block95 hit rate [{pct(lo)}, {pct(hi)}]; MDE(80% power) of hit rate +-{f2(mde_exact(n), 3)}")
        SIGNTEST[(f, lab)] = (ag, n, pb)
P()

# ------------------------------------------------------------------ PART 2
P("=" * 100)
P("PART 2  REGIME CELL (pre-registered at the top of the script)")
CLOCK_H = 16
tried = []


def known_print_chain(f, T):
    """prints dated < T as list of (date, v, ts) ascending"""
    return sorted((d, v, t) for d, (v, t) in prints[f].items() if d < T)


def abs_changes_upto(f, L):
    ds = sorted(d for d in prints[f] if d <= L)
    return [abs(prints[f][b][0] - prints[f][a][0]) * 100 for a, b in zip(ds, ds[1:]) if (b - a).days == 1]


def eval_frame(e, f, cf=centre_bot):
    """first qualifying frame at ts >= max(16Z of the listing UTC day, settle ts of P(T-1)) and <= close"""
    T = evdate(e)
    p0 = prints[f].get(T - dt.timedelta(1))
    if p0 is None or p0[1] is None:
        return None, "no P(T-1)"
    day0 = int(ev_open[e] // 86400) * 86400
    tmin = max(day0 + CLOCK_H * 3600, p0[1])
    for ts, src, r in ev_frames[e]:
        if tmin <= ts <= ev_close[e]:
            c = qual(r, cf)
            if c is not None:
                return dict(ts=ts, src=src, c=c, lead=(ev_close[e] - ts) / 3600, p_ts=p0[1]), None
    return None, "no qualifying frame after the print"


def classify(f, e, fr):
    """membership of the information set only; returns dict (never touches P(T))"""
    T = evdate(e); L = T - dt.timedelta(1)
    pl = prints[f][L][0]
    if f == "gas":
        scale, why = 1.0, None
    else:
        mg, md = abs_changes_upto("gas", L), abs_changes_upto("diesel", L)
        if len(mg) < 20 or len(md) < 20:
            return dict(rat=False, why="diesel scale needs >= 20 changes")
        scale = med(md) / med(mg)
    thr_run, thr_gap = 0.6 * scale, 1.0 * scale
    k = 0
    j = L
    while True:
        a, b = prints[f].get(j - dt.timedelta(1)), prints[f].get(j)
        if a is None or b is None or abs(b[0] - a[0]) * 100 > thr_run + EPS:
            break
        k += 1; j -= dt.timedelta(1)
    gap = (pl - fr["c"]) * 100          # +ve: ladder centre BELOW last print
    return dict(rat=True, k=k, gap=gap, thr_run=thr_run, thr_gap=thr_gap, scale=scale, P_last=pl, c=fr["c"])


rows = {f: [] for f in SERIES.values()}
skipped = {f: defaultdict(int) for f in SERIES.values()}
live = {}
for f in SERIES.values():
    for e in events[f]:
        T = evdate(e)
        fr, why = eval_frame(e, f)
        if fr is None:
            skipped[f][why] += 1; continue
        cl = classify(f, e, fr)
        if not cl["rat"]:
            skipped[f][cl["why"]] += 1; continue
        pt = prints[f].get(T)
        if pt is None:
            live[f] = (T, fr, cl); continue
        rows[f].append(dict(T=T, blk=blockkey(T), fr=fr, **cl, below=cl["gap"] >= cl["thr_gap"] - EPS, above=-cl["gap"] >= cl["thr_gap"] - EPS,
                            flat=cl["k"] >= 3, e=(pt[0] - fr["c"]) * 100, ds=(pt[0] - cl["P_last"]) * 100, impl=-cl["gap"]))

P(f"scale diagnostics: median |daily print change| (cents), FULL sample (diagnostic only; the cell uses the expanding window): " +
  ", ".join(f"{f} {f2(med(abs_changes_upto(f, dt.date(2100, 1, 1))), 3)}" for f in SERIES.values()) +
  f"; full-sample ratio diesel/gas {f2(med(abs_changes_upto('diesel', dt.date(2100, 1, 1))) / med(abs_changes_upto('gas', dt.date(2100, 1, 1))), 3)}")
for f in SERIES.values():
    P(f"  {f}: evaluation frames found for {len(rows[f])} events with a published outcome; not ratable/skipped: {dict(sorted(skipped[f].items())) or 'none'}")
    lead = [r["fr"]["lead"] for r in rows[f]]
    wait = [(r["fr"]["ts"] - r["fr"]["p_ts"]) / 3600 for r in rows[f]]
    P(f"      eval frame: hours before close min {f2(min(lead), 1)} median {f2(med(lead), 1)} max {f2(max(lead), 1)}; hours after the print's settle ts min {f2(min(wait), 1)} median {f2(med(wait), 1)}; sources {dict((s, sum(1 for r in rows[f] if r['fr']['src'] == s)) for s in ('hist', 'rec'))}")
    if f == "diesel":
        sc = [r["scale"] for r in rows[f]]
        P(f"      diesel scale (expanding median ratio) min {f2(min(sc), 3)} median {f2(med(sc), 3)} max {f2(max(sc), 3)}; thresholds: run {f2(0.6 * med(sc), 2)}c, gap {f2(1.0 * med(sc), 2)}c at the median ratio")
for f, (T, fr, cl) in sorted(live.items()):
    P(f"  LIVE (not scored; print not published): {f} D({T}) eval frame {zt(fr['ts'])} centre {fr['c']:.4f}, last print {cl['P_last']:.4f}, gap {f2(cl['gap'])}c (need {f2(cl['thr_gap'])}c), flat-run k {cl['k']} -> "
      f"{'IN CELL' if (cl['k'] >= 3 and cl['gap'] >= cl['thr_gap'] - EPS) else 'outside cell'}")


P()
P("PART 2b  LATE ROLL: the same roll read at the post-print evaluation frame (new ladder >= 16:00Z and after P(n) is public) instead of its first frame")
P("  d_late = centre(D(n+1) at its evaluation frame) - centre(D(n) at its last frame). This is what the desk saw at 17:35Z (the first frame is ~13Z, before the print).")
for f in SERIES.values():
    rolls_f, evs_f = ROLLS[(PRIM, f)]
    ebyT = {x["T"]: x["e"] for x in evs_f}
    dl, bl, dfirst = [], [], []
    for r in rolls_f:
        fr, _ = eval_frame(ebyT[r["T1"]], f)
        if fr is None:
            continue
        dl.append((fr["c"] - r["c_last"]) * 100); bl.append(r["blk"]); dfirst.append(r["d"])
    summ(f"{f} d_late", dl, bl, 7000 + len(f))
    P(f"    same rolls, first-frame d: mean {f2(mean(dfirst))}c mean|d| {f2(mean([abs(v) for v in dfirst]))}c; mean(d_late - d_first) {f2(mean([x - y for x, y in zip(dl, dfirst)]))}c sd {f2(sd([x - y for x, y in zip(dl, dfirst)]))}c (the intraday drift of the new ladder between listing and the print)")
P()
def cell_report(name, sel, fuels, preregistered, with_e=True):
    tried.append((name, preregistered))
    rr = [(f, r) for f in fuels for r in rows[f]]
    inn = [r for f, r in rr if sel(r)]
    outn = [r for f, r in rr if not sel(r)]
    P()
    P(f"  CELL [{name}] ({'PRE-REGISTERED' if preregistered else 'extra, descriptive, counted in N tried'}) fuels {'+'.join(fuels)}")
    nin, nout = len(inn), len(outn)
    ep = 0
    ds_ = sorted((r["T"], f) for f, r in rr if sel(r))
    for i, (d, f) in enumerate(ds_):
        if i == 0 or ds_[i - 1][1] != f or (d - ds_[i - 1][0]).days != 1:
            ep += 1
    P(f"    n in cell {nin} (episodes of consecutive event dates {ep}); n outside {nout}")
    if nin == 0:
        P("    EMPTY cell")
        return
    def line(lab, S):
        if not S:
            return
        es = [r["e"] for r in S]; ss = [r["ds"] for r in S]
        neg = sum(1 for v in ss if v < -EPS); posn = sum(1 for v in ss if v > EPS); z = len(ss) - neg - posn
        s_ = f"sd {f2(sd(es))}" if len(es) > 1 else "sd nan"
        P(f"    {lab}: n {len(S)}  e: mean {f2(mean(es))}c {s_}c mean|e| {f2(mean([abs(v) for v in es]))}c   implied (centre - last print) mean {f2(mean([r['impl'] for r in S]))}c, realised (P - last print) mean {f2(mean(ss))}c;"
          f"  s<0 {neg}, s>0 {posn}, s=0 {z}")
    line("in cell ", inn); line("outside ", outn)
    if len(set(fuels)) > 1:
        P("    (e pooled over fuels mixes units; the sign counts below are what is compared across fuels)")
    negin = sum(1 for r in inn if r["ds"] < -EPS); nzin = sum(1 for r in inn if abs(r["ds"]) > EPS)
    negout = sum(1 for r in outn if r["ds"] < -EPS); nzout = sum(1 for r in outn if abs(r["ds"]) > EPS)
    P(f"    share(s<0) among s!=0: in cell {negin}/{nzin} = {pct(negin / nzin) if nzin else 'nan'}; outside {negout}/{nzout} = {pct(negout / nzout) if nzout else 'nan'}")
    P(f"    exact binomial p (in-cell share vs 0.5) {f2(binom_p(negin, nzin), 4)}; Fisher exact in-cell vs outside p {f2(fisher_p(negin, nzin - negin, negout, nzout - negout), 4) if nzin and nzout else 'nan'}")
    P(f"    MDE (80% power, 5% two-sided): share(s<0) of +-{f2(mde_exact(nzin), 3)} around 0.5 at n={nzin} (exact binomial)")
    if with_e and len(inn) >= 2 and len(outn) >= 2 and len(set(fuels)) == 1:
        sp = math.sqrt(((len(inn) - 1) * var([r["e"] for r in inn]) + (len(outn) - 1) * var([r["e"] for r in outn])) / (len(inn) + len(outn) - 2))
        mde = 2.8 * sp * math.sqrt(1 / len(inn) + 1 / len(outn))
        dif = mean([r["e"] for r in inn]) - mean([r["e"] for r in outn])
        se = math.sqrt(var([r["e"] for r in inn]) / len(inn) + var([r["e"] for r in outn]) / len(outn))
        lo, hi, _ = block_boot([r["e"] for r in inn], [r["blk"] for r in inn], mean, 5000 + len(name)) if len(inn) > 3 else (float("nan"),) * 3
        P(f"    mean e in minus outside {f2(dif)}c (Welch se {f2(se)}c, t {f2(dif / se, 2)}); in-cell mean e block95 [{f2(lo)}, {f2(hi)}] (blocks are weeks; few blocks, read with care)")
        P(f"    MDE for the e difference at 80% power: {f2(mde)}c (pooled sd {f2(sp)}c); MDE in units of outside sd(e): {f2(mde / sd([r['e'] for r in outn]), 2)}")
    if nin <= 15:
        for r in sorted(inn, key=lambda r: r["T"]):
            P(f"      {r['T']} centre {r['c']:.4f} last print {r['P_last']:.4f} gap {f2(r['gap'])}c k {r['k']} -> P {r['P_last'] + r['ds'] / 100:.4f} e {f2(r['e'])}c s {r['ds']:+.2f}c")


CELL = lambda r: r["flat"] and r["below"]
cell_report("gas: flat>=3 & centre>=1.0c below last print", CELL, ["gas"], True)
cell_report("diesel: flat>=3 & centre>=1.0c*scale below last print", CELL, ["diesel"], True)
cell_report("pooled gas+diesel, same cell", CELL, ["gas", "diesel"], False, with_e=False)
cell_report("pooled: centre below by the gap threshold but NO flat run (k<3)", lambda r: (not r["flat"]) and r["below"], ["gas", "diesel"], False, with_e=False)
cell_report("gas: flat run k>=3, ANY gap (cell's parent)", lambda r: r["flat"], ["gas"], False)
cell_report("diesel: flat run k>=3, ANY gap (cell's parent)", lambda r: r["flat"], ["diesel"], False)
cell_report("pooled MIRROR: flat>=3 & centre above last print by the gap threshold", lambda r: r["flat"] and r["above"], ["gas", "diesel"], False, with_e=False)
P()
P(f"N tried (cells computed in PART 2): {len(tried)} = {sum(1 for t in tried if t[1])} pre-registered (gas, diesel) + {sum(1 for t in tried if not t[1])} extra descriptive. No threshold was changed after any result.")
P("Other tests run, not cells: PART 1d sign-agreement binomial tests 6 (d, a, d with |d| >= 1.0c; x 2 fuels) and 4 OLS slopes; PART 4 (extra) 2 slope tests + 1 sign test per fuel; no other looks.")
for f in SERIES.values():
    allr = rows[f]
    P(f"  {f} rule of three: 0 cell events in {len(allr)} rated events -> 95% upper bound on the daily cell rate {pct(3 / len(allr))} (only if the count is 0)" if not any(CELL(r) for r in allr) else f"  {f} cell events {sum(1 for r in allr if CELL(r))}")
    fg = sorted((r["gap"] / r["thr_gap"] for r in allr if r["flat"]), reverse=True)
    P(f"  {f} descriptive: the {len(fg)} flat-run events have (gap / gap threshold) = " + ", ".join(f2(v, 2) for v in fg) + "  (1.00 or more would be in the cell; negative = centre above the last print)")
    b = sum(1 for r in allr if r["below"]); fl = sum(1 for r in allr if r["flat"])
    P(f"  {f} base rates over {len(allr)} rated events: flat run k>=3 {fl}; centre below by gap threshold {b}; both {sum(1 for r in allr if CELL(r))}")
P()

# ------------------------------------------------------------------ PART 3
P("=" * 100)
P("PART 3  HAIRCUT ARITHMETIC (illustrative; derived from PART 1 only; the desk's W-ladder P&L is NOT measured here)")
for f in SERIES.values():
    rolls, _ = ROLLS[(PRIM, f)]
    ds = [r["d"] for r in rolls]
    sd_d = sd(ds)
    p_need = mean([1.0 if abs(v) >= NEED_C - EPS else 0.0 for v in ds])
    P(f"  {f}: sd(d) {f2(sd_d)}c, mean|d| {f2(mean([abs(v) for v in ds]))}c, share |d| >= need {NEED_C:.2f}c (the bot's last 'need', desk note 12-26 17:35Z) {pct(p_need)}")
    P(f"      quadrature haircut: need' = sqrt(need^2 + sd(d)^2) = {f2(math.sqrt(NEED_C ** 2 + sd_d ** 2))}c vs need {NEED_C:.2f}c (arithmetic only, not a tested rule)")
    adv = [r for r in rolls if r["d"] <= -1.0 + EPS]
    P(f"      rolls down by >= 1.0c: {len(adv)}/{len(rolls)}; up by >= 1.0c: {sum(1 for r in rolls if r['d'] >= 1.0 - EPS)}/{len(rolls)}")
P()

# ------------------------------------------------------------------ PART 4 (extra, not asked; labelled)
P("=" * 100)
P("PART 4  EXTRA (not asked; counted separately from N tried): does the WEEKLY ladder move with the daily roll?")
P("  W event = the weekly event with the first close >= the new D ladder's close; W centre = the bot's crossing of that W ladder in the SAME frame")
P("  as the old D ladder's last qualifying frame (t0) and the new D ladder's first qualifying frame (t1); needs >= 3 two-sided W rungs and a crossing in both.")
for f in SERIES.values():
    rolls, evs = ROLLS[(PRIM, f)]
    wev = sorted((e for e in w_frames if w_fuel[e] == f), key=lambda e: w_close[e])
    rows4 = []
    for r in rolls:
        close1 = ev_close[next(x["e"] for x in evs if x["T"] == r["T1"])]
        we = next((e for e in wev if w_close[e] >= close1), None)
        if we is None:
            continue
        w0, w1 = w_frames[we].get(r["last"]["ts"]), w_frames[we].get(r["first"]["ts"])
        if w0 is None or w1 is None or n2(w0) < 3 or n2(w1) < 3:
            continue
        c0, c1 = centre_bot(w0), centre_bot(w1)
        if c0 is None or c1 is None:
            continue
        rows4.append(dict(r=r, dW=(c1 - c0) * 100, gap0=(c0 - r["c_last"]) * 100, gap1=(c1 - r["c_first"]) * 100, blk=r["blk"], we=we))
    P(f"  {f}: rolls with a usable W centre at both ends: {len(rows4)} of {len(rolls)}")
    if len(rows4) < 10:
        continue
    dd = [x["r"]["d"] for x in rows4]; dw = [x["dW"] for x in rows4]; g0 = [x["gap0"] for x in rows4]; g1 = [x["gap1"] for x in rows4]; bk = [x["blk"] for x in rows4]

    def ols(pairs):
        xs = [p[0] for p in pairs]; ys = [p[1] for p in pairs]
        mx, my = mean(xs), mean(ys); sxx = sum((x - mx) ** 2 for x in xs)
        return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    pr_ = list(zip(dd, dw)); bt = ols(pr_); lo, hi, _ = block_boot(pr_, bk, ols, 6000 + len(f))
    mx, my = mean(dd), mean(dw); cr = sum((x - mx) * (y - my) for x, y in zip(dd, dw)) / math.sqrt(sum((x - mx) ** 2 for x in dd) * sum((y - my) ** 2 for y in dw))
    P(f"    OLS dW on d (pass-through of the roll into the weekly centre): slope {f2(bt, 3)} [block95 {f2(lo, 3)}, {f2(hi, 3)}] corr {f2(cr, 3)}; mean dW {f2(mean(dw))}c sd {f2(sd(dw))}c; sd d {f2(sd(dd))}c")
    pr2 = list(zip(g0, dd)); b2 = ols(pr2); lo2, hi2, _ = block_boot(pr2, bk, ols, 6100 + len(f))
    mx, my = mean(g0), mean(dd); cr2 = sum((x - mx) * (y - my) for x, y in zip(g0, dd)) / math.sqrt(sum((x - mx) ** 2 for x in g0) * sum((y - my) ** 2 for y in dd))
    P(f"    OLS d on the PRE-roll W-minus-D gap (W centre at t0 minus D centre at t0; mean {f2(mean(g0))}c sd {f2(sd(g0))}c): slope {f2(b2, 3)} [block95 {f2(lo2, 3)}, {f2(hi2, 3)}] corr {f2(cr2, 3)}  (slope 1 = the weekly ladder already knew the roll)")
    P(f"    POST-roll W-minus-D gap (t1): mean {f2(mean(g1))}c sd {f2(sd(g1))}c;  |gap| pre mean {f2(mean([abs(v) for v in g0]))}c vs post {f2(mean([abs(v) for v in g1]))}c")
    big = [x for x in rows4 if abs(x["gap0"]) >= 1.0 - EPS]
    if len(big) >= 5:
        ag = sum(1 for x in big if abs(x["r"]["d"]) > EPS and (x["r"]["d"] > 0) == (x["gap0"] > 0))
        nn_ = sum(1 for x in big if abs(x["r"]["d"]) > EPS)
        P(f"    pre-roll |W-D gap| >= 1.0c: n {len(big)}; sign(d) == sign(gap) in {ag}/{nn_} (exact binomial p {f2(binom_p(ag, nn_), 4)})")
P()
P("=" * 100)
P("FULL ROLL TABLE (primary centre): T1 = event date of the NEW ladder; cents unless stated")
P("fuel   T0 -> T1                last frame (lead h, n2) c_last   first frame (after h, n2) c_first        d       a       b       r      e'  src")
for f in SERIES.values():
    for r in ROLLS[(PRIM, f)][0]:
        fm = lambda v: "   n/a " if v is None else f"{v:+7.2f}"
        P(f"{f:6} {r['T0']} -> {r['T1']}  {zt(r['last']['ts'])} ({r['last']['lead']:4.1f},{r['last']['n2']:2d}) {r['c_last']:.4f}   {zt(r['first']['ts'])} ({r['first']['after']:4.1f},{r['first']['n2']:2d}) {r['c_first']:.4f}  {r['d']:+7.2f} {fm(r['a'])} {fm(r['b'])} {fm(r['r'])} {fm(r['e_next'])}  {r['src']}")
P()
P("END")
text = "\n".join(out) + "\n"
open(OUTF, "w").write(text)
print(text)
