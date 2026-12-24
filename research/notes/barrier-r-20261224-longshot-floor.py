#!/usr/bin/env python3
"""barrier-r-20261224: far-barrier touch rungs vs the same underlying's own terminal ladder (market vs market, no perp vol).
Read-only on data/. No outcomes used (none exist before 2026-12-31). Run: python3 -I research/notes/barrier-r-20261224-longshot-floor.py
Method: per frame, per underlying, fit (F, sigma) to the two-sided mids of the Dec-31 terminal ladder (spread<=0.10, 0.03<=mid<=0.97,
>=3 rungs) under a zero-drift lognormal; price each untouched path rung (monthly HIGHM/LOWM, WTI WHEN-hit) with the continuous
reflection formula using that F, sigma; compare with the path rung's YES bid/ask. Perp is used only to drop rungs the perp extreme
(hourly candle high/low since 12-09 22:20Z, candles visible at the frame, +30-min bars) has come within 3% of."""
import glob, gzip, json, math, os, re, sys, collections, statistics
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
N = lambda x: 0.5 * math.erfc(-x / math.sqrt(2))
YEAR = 365.0 * 86400
WIN0 = 1796854800.0   # 2026-12-09 22:20Z? computed below
import datetime as dt
WIN0 = dt.datetime(2026, 12, 9, 22, 20, tzinfo=dt.timezone.utc).timestamp()
UND = {  # underlying: (perp ticker, terminal series, path series (hi, lo), price = ref / cs)
 "WTI": ("KXWTIFUTURE", ["KXWTIDIRY"], ["KXWTIHIGHM", "KXWTILOWM", "KXWHENWTIHIT"]),
 "BRENT": ("KXBRENTFUTURE", ["KXBRENTMON"], ["KXBRENTHIGHM", "KXBRENTLOWM"]),
 "GOLD": ("KXGOLDPERP", ["KXGOLDMON", "KXGOLDDIRY"], ["KXGOLDHIGHM", "KXGOLDLOWM"]),
 "SILVER": ("KXSILVERPERP", ["KXSILVERMON"], ["KXSILVERHIGHM", "KXSILVERLOWM"]),
 "COPPER": ("KXCOPPERPERP", ["KXCOPPERMON"], ["KXCOPPERHIGHM", "KXCOPPERLOWM"]),
 "NATGAS": ("KXHHGASFUTURE", ["KXNATGASMON"], ["KXNATGASHIGHM", "KXNATGASLOWM"]),
}
def fee(p, c=100):  # taker, per contract
    return math.ceil(0.07 * c * p * (1 - p) - 1e-12) / c
def pabove(F, K, s, T):
    v = s * math.sqrt(T)
    return N((math.log(F / K) - v * v / 2) / v)
def fit(rungs, T, F0):
    best = None
    for fi in range(-40, 41):
        F = F0 * (1 + fi * 0.0025)
        for si in range(10, 160):
            s = si * 0.005
            e = sum((pabove(F, K, s, T) - p) ** 2 for K, p in rungs)
            if best is None or e < best[0]: best = (e, F, s)
    return best
def touch(S, B, s, T, up):
    v = s * math.sqrt(T); b = math.log(B / S)
    if up:
        if b <= 0: return 1.0
        return N(-(b + v * v / 2) / v) + (S / B) * N((-b + v * v / 2) / v)
    b = -b                       # mirror: down barrier at distance b below S
    if b <= 0: return 1.0
    return N(-(b - v * v / 2) / v) + (B / S) * N((-b - v * v / 2) / v)
def pxmult(p): return 1.0 / p["cs"]
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
rows = []; fitlog = collections.defaultdict(list); wing = []
for fp in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(fp)); ts = d["ts"]
    for u, (pk, tser, pser) in UND.items():
        pp = d["perps"].get("P:" + pk)
        if not pp or not pp.get("open"): continue
        S = pp["ref"] / pp["cs"]
        term = [m for m in d["markets"] if m["series"] in tser and m.get("strike") and m["strike"]["type"] == "greater"
                and m.get("yb") is not None and m.get("ya") is not None and m["ya"] - m["yb"] <= 0.10]
        if not term: continue
        # one close per fit: use the latest close among ladders (all Dec 31)
        T = (min(m["close"] for m in term) - ts) / YEAR
        if T <= 0: continue
        rung = [(m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in term]
        core = [(K, p) for K, p in rung if 0.05 <= p <= 0.95]
        if len(core) < 3: continue
        e, F, s = fit(core, T, S)
        rms = math.sqrt(e / len(core))
        if rms > 0.03: continue
        fitlog[u].append((ts, F, s, rms, len(core), F / S - 1))
        # terminal far wing residual (rungs with mid<0.05 or >0.95 not used in the fit)
        for K, p in rung:
            if p < 0.05:
                wing.append((u, K, p, pabove(F, K, s, T)))
        # path rungs
        cl = cand.get(pk, [])
        vis = [c for c in cl if WIN0 <= c[0] and c[0] + 3600 <= ts]   # candle ts = close instant (end label) -> visible when ts<=frame
        vis = [c for c in cl if c[0] > WIN0 and c[0] <= ts]
        past = [c for c in cl if c[0] <= ts][-337:]
        rr = [math.log(b[4] / a[4]) for a, b in zip(past, past[1:]) if b[0] - a[0] == 3600]
        sreal = statistics.pstdev(rr) * math.sqrt(8760) if len(rr) >= 200 else None
        hi = max([c[2] for c in vis] + [S * pp["cs"]]) / pp["cs"]; lo = min([c[3] for c in vis] + [S * pp["cs"]]) / pp["cs"]
        for m in d["markets"]:
            if m["series"] not in pser or not m.get("strike"): continue
            st = m["strike"]; up = st["type"] == "greater"; B = st["floor"] if up else st["cap"]
            Tp = (m["close"] - ts) / YEAR
            if Tp <= 0: continue
            if m["series"] == "KXWHENWTIHIT": pass
            ext_ok = (hi < B * 0.97) if up else (lo > B * 1.03)
            if not ext_ok: continue
            if m.get("ya") is None and m.get("yb") is None: continue
            fair = touch(F, B, s, Tp, up)
            z = abs(math.log(B / F)) / (s * math.sqrt(Tp))
            freal = touch(S, B, sreal, Tp, up) if sreal else None
            rows.append(dict(sreal=sreal, freal=freal, ts=ts, u=u, id=m["id"], up=up, B=B, days=Tp * 365, z=z, fair=fair, yb=m.get("yb"), ya=m.get("ya"),
                             s=s, F=F, S=S, ev=m["close"]))
print("frames used per underlying (frames with a usable terminal fit):")
for u, v in fitlog.items():
    ss = [x[2] for x in v]
    print("  %-7s n=%3d  sigma median %.3f (min %.3f max %.3f)  fit rms median %.4f  F/perp-1 median %+.2f%%" % (
        u, len(v), statistics.median(ss), min(ss), max(ss), statistics.median(x[3] for x in v), 100 * statistics.median(x[5] for x in v)))
print("\npath rung-frames priced (untouched by perp within 3%%): %d, distinct rungs %d" % (len(rows), len({r['id'] for r in rows})))
# terminal far wing premium
if wing:
    mk = sum(w[2] for w in wing) / len(wing); md = sum(w[3] for w in wing) / len(wing)
    print("\nterminal ladder far wing (mid<0.05, not in fit): n=%d mean mid %.4f vs lognormal-from-core fit %.4f (ratio %.2f)" % (len(wing), mk, md, mk / md if md else float('nan')))
    byu = collections.defaultdict(list)
    for w in wing: byu[w[0]].append(w)
    for u, v in byu.items():
        print("   %-7s n=%4d mean mid %.4f fit %.4f" % (u, len(v), sum(x[2] for x in v) / len(v), sum(x[3] for x in v) / len(v)))
# buckets by z
def bucket(z): return "<1.0" if z < 1 else "1.0-1.5" if z < 1.5 else "1.5-2.0" if z < 2 else "2.0-2.5" if z < 2.5 else ">=2.5"
print("\n== path YES mid vs reflection fair, by distance z = |ln(B/F)|/(sigma sqrt(T)) ==")
print("%-8s %6s %6s %9s %9s %9s %9s %9s" % ("z", "n", "rungs", "mid(med)", "fair(med)", "mid/fair", "yb-fair", "net NO-taker"))
tab = collections.defaultdict(list)
for r in rows:
    if r["yb"] is None or r["ya"] is None: continue
    tab[bucket(r["z"])].append(r)
for b in ["<1.0", "1.0-1.5", "1.5-2.0", "2.0-2.5", ">=2.5"]:
    v = tab.get(b, [])
    if not v: print("%-8s %6d" % (b, 0)); continue
    mid = [(x["yb"] + x["ya"]) / 2 for x in v]; fr = [x["fair"] for x in v]
    net = [x["yb"] - x["fair"] - fee(1 - x["yb"]) for x in v]   # NO taker buys at 1-yb; wins 1 if no touch
    print("%-8s %6d %6d %9.3f %9.3f %9.2f %+9.3f %+9.3f" % (b, len(v), len({x['id'] for x in v}), statistics.median(mid), statistics.median(fr),
          statistics.median([m / f for m, f in zip(mid, fr) if f > 0.001]) if any(f > 0.001 for f in fr) else float('nan'),
          statistics.median([x['yb'] - x['fair'] for x in v]), statistics.median(net)))
print("\n== one-sided quotes: YES bid present and >= 0.03, z >= 1.5 (the NO-taker candidates) ==")
c = [r for r in rows if r["yb"] is not None and r["yb"] >= 0.03 and r["z"] >= 1.5]
print("rung-frames %d, distinct rungs %d" % (len(c), len({r['id'] for r in c})))
for r in sorted(c, key=lambda r: -(r["yb"] - r["fair"] - fee(1 - r["yb"])))[:15]:
    print("  %s %s B=%g days=%.1f z=%.2f yb=%.2f ya=%s fair=%.3f sigma=%.2f net=%+.3f" % (
        dt.datetime.utcfromtimestamp(r["ts"]).strftime("%m-%d %H:%MZ"), r["id"][2:], r["B"], r["days"], r["z"], r["yb"], r["ya"], r["fair"], r["s"], r["yb"] - r["fair"] - fee(1 - r["yb"])))
pos = [r for r in c if r["yb"] - r["fair"] - fee(1 - r["yb"]) > 0]
print("net-positive NO-taker rung-frames: %d of %d; distinct rungs %d; distinct (underlying,deadline,direction) clusters %d" % (
    len(pos), len(c), len({r['id'] for r in pos}), len({(r['u'], r['ev'], r['up']) for r in pos})))
print("\n== per-rung summary of NO-taker candidates (median over its frames) ==")
byr = collections.defaultdict(list)
for r in c: byr[r["id"]].append(r)
for k, v in sorted(byr.items()):
    print("  %-52s frames %3d z med %.2f yb med %.3f fair med %.3f net med %+.3f sigma_fit med %.2f" % (k[2:], len(v), statistics.median(x['z'] for x in v),
          statistics.median(x['yb'] for x in v), statistics.median(x['fair'] for x in v), statistics.median(x['yb'] - x['fair'] - fee(1 - x['yb']) for x in v), statistics.median(x['s'] for x in v)))

print("\n\n######## TIGHT QUOTES ONLY (YES spread <= 0.10, both sides present) ########")
tight = [r for r in rows if r["yb"] is not None and r["ya"] is not None and r["ya"] - r["yb"] <= 0.10]
print("tight rung-frames %d, distinct rungs %d" % (len(tight), len({r['id'] for r in tight})))
tab = collections.defaultdict(list)
for r in tight: tab[bucket(r["z"])].append(r)
print("%-8s %6s %6s %9s %9s %9s" % ("z", "n", "rungs", "mid(med)", "fair(med)", "mid/fair(med)"))
for b in ["<1.0", "1.0-1.5", "1.5-2.0", "2.0-2.5", ">=2.5"]:
    v = tab.get(b, [])
    if not v: print("%-8s %6d" % (b, 0)); continue
    mid = [(x["yb"] + x["ya"]) / 2 for x in v]
    print("%-8s %6d %6d %9.3f %9.3f %9.2f" % (b, len(v), len({x['id'] for x in v}), statistics.median(mid), statistics.median(x['fair'] for x in v),
          statistics.median([m / x['fair'] for m, x in zip(mid, v) if x['fair'] > 0.001])))
print("\nper rung (tight frames): ")
byr = collections.defaultdict(list)
for r in tight: byr[r["id"]].append(r)
print("%-48s %5s %5s %5s %6s %6s %6s %7s %7s %7s" % ("rung", "n", "days", "z", "yb", "ya", "fair", "mid/fair", "YESbuy", "NOtake"))
for k, v in sorted(byr.items()):
    med = lambda f: statistics.median(f(x) for x in v)
    mf = med(lambda x: (x['yb'] + x['ya']) / 2 / x['fair'] if x['fair'] > 0.001 else float('nan'))
    yesbuy = med(lambda x: x['fair'] - x['ya'] - fee(x['ya']))
    notak = med(lambda x: x['yb'] - x['fair'] - fee(1 - x['yb']))
    print("%-48s %5d %5.1f %5.2f %6.3f %6.3f %6.3f %7.2f %+7.3f %+7.3f" % (k[2:], len(v), med(lambda x: x['days']), med(lambda x: x['z']), med(lambda x: x['yb']), med(lambda x: x['ya']), med(lambda x: x['fair']), mf, yesbuy, notak))
yp = [r for r in tight if r["fair"] - r["ya"] - fee(r["ya"]) > 0]
print("\nYES-taker net-positive tight rung-frames: %d of %d; distinct rungs %d; clusters (und,deadline,dir) %d" % (len(yp), len(tight), len({r['id'] for r in yp}), len({(r['u'], r['ev'], r['up']) for r in yp})))
npz = [r for r in tight if r["yb"] - r["fair"] - fee(1 - r["yb"]) > 0]
print("NO-taker net-positive tight rung-frames: %d of %d; distinct rungs %d; clusters %d" % (len(npz), len(tight), len({r['id'] for r in npz}), len({(r['u'], r['ev'], r['up']) for r in npz})))
print("clusters in tight set: %d" % len({(r['u'], r['ev'], r['up']) for r in tight}))

print("\n\n######## PRE-DECLARED ENTRY RULE E (YES taker), evaluated on the ledger frames (signal census, NOT an outcome test) ########")
print("E: spread<=0.10, 0.5<=z<=1.8, ask<=0.60, days to deadline>=3, perp extreme >=3% from barrier, ladder-fair - ask - taker fee >= 0.05")
print("   AND realised-vol fair (14d hourly perp closes, 24x365, spot S) - ask - fee >= 0.02  (two independent vols, LESSONS P5-01 rule)")
sig = [r for r in tight if 0.5 <= r["z"] <= 1.8 and r["ya"] <= 0.60 and r["days"] >= 3 and r["freal"] is not None
       and r["fair"] - r["ya"] - fee(r["ya"]) >= 0.05 and r["freal"] - r["ya"] - fee(r["ya"]) >= 0.02]
print("signal rung-frames %d, distinct rungs %d, clusters %d" % (len(sig), len({r['id'] for r in sig}), len({(r['u'], r['ev'], r['up']) for r in sig})))
first = {}
for r in sig:
    first.setdefault(r["id"], r)
print("%-44s %-11s %5s %5s %6s %6s %6s %6s %7s %7s" % ("rung (first signal frame)", "when", "days", "z", "ask", "fairL", "fairR", "fee", "netL", "netR"))
for k, r in first.items():
    print("%-44s %-11s %5.1f %5.2f %6.3f %6.3f %6.3f %6.3f %+7.3f %+7.3f" % (k[2:], dt.datetime.utcfromtimestamp(r["ts"]).strftime("%m-%d %H:%MZ"), r["days"], r["z"], r["ya"], r["fair"], r["freal"], fee(r["ya"]),
          r["fair"] - r["ya"] - fee(r["ya"]), r["freal"] - r["ya"] - fee(r["ya"])))
if first:
    nl = [r["fair"] - r["ya"] - fee(r["ya"]) for r in first.values()]; nr = [r["freal"] - r["ya"] - fee(r["ya"]) for r in first.values()]
    print("mean net edge at first signal per contract: ladder-vol %+.3f, realised-vol %+.3f over %d rungs (%d clusters)" % (statistics.mean(nl), statistics.mean(nr), len(nl), len({(r['u'], r['ev'], r['up']) for r in first.values()})))
print("\nsigma check at the last frame per underlying: ladder-fit sigma vs 14d realised")
last = {}
for r in rows: last[r["u"]] = r
for u, r in last.items(): print("  %-7s ladder %.3f realised %s" % (u, r["s"], "%.3f" % r["sreal"] if r["sreal"] else "n/a"))
