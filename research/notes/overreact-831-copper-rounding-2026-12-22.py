#!/usr/bin/env python3
"""OVERREACT-831: does the copper daily ladder price Kalshi's own settlement rule (value rounded to 2 dp, strict "above")?
READ-ONLY, no network, no writes.  Run:  python3 -I research/notes/overreact-831-copper-rounding-2026-12-22.py
Inputs: data/snaps/*/*.json.gz (30-min frames), data/cache/perp_candles.json (hourly), data/fills/*.jsonl (P7-01 only), data/accounts/P7-01.json.

The rule (rules text read through the public connector by earlier notes, research/notes/settlement-spec-2026-12-22.md):
  "If the close price of the 1-minute candlestick for copper ... at 5:00 PM EST is above K USD/Lbs, then YES.
   The settlement value is rounded to the nearest 2 decimal places."
So YES  <=>  round(S, 2) > K  <=>  S >= K + 0.005  for K on the cent grid.  A continuous digital P(S > K) is therefore
too high by the mass in (K, K+0.005).  Two pricing models are compared everywhere below:
   CONT  : P(S > K)          centre = index ref, strike K
   ROUND : P(S >= K + 0.005) centre = index ref, strike K + HALF_TICK
Pre-declared (before any frame after DESIGN_END was read): DESIGN = frames with ts <= DESIGN_END (every frame in the repo on
2026-12-22 12:40Z); EVAL = frames after it.  EVAL is empty today; the rules in section 6 are applied to it unchanged.
"""
import glob, gzip, json, math, os, collections, datetime as dt, warnings
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
warnings.filterwarnings("ignore")
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESIGN_END = 1797943088.5           # 2026-12-22 12:38:08.43Z, the last frame read while designing (frame ts 1797943088.4277)
HALF_TICK = {"KXCOPPERD": 0.005, "KXSILVERD": 0.005, "KXBRENTD": 0.005, "KXWTI": 0.005, "KXGOLDD": 0.005, "KXNATGASD": 0.0005}
SER = [("copper", "KXCOPPERD", "KXCOPPERPERP"), ("silver", "KXSILVERD", "KXSILVERPERP"), ("brent", "KXBRENTD", "KXBRENTFUTURE"),
       ("gold", "KXGOLDD", "KXGOLDPERP"), ("natgas", "KXNATGASD", "KXHHGASFUTURE"), ("wti", "KXWTI", "KXWTIFUTURE")]
MAXSP, MIDLO, MIDHI = 0.06, 0.04, 0.96
rng = np.random.default_rng(831)
def utc(ts): return dt.datetime.fromtimestamp(ts, dt.timezone.utc)

FR = [json.load(gzip.open(p)) for p in sorted(glob.glob(os.path.join(R, "data/snaps/2026-12-*/*.json.gz")))]
FR = [f for f in FR if f.get("ok", True)]
print(f"frames {len(FR)}  {utc(FR[0]['ts']):%m-%d %H:%MZ} .. {utc(FR[-1]['ts']):%m-%d %H:%MZ}   DESIGN_END {utc(DESIGN_END):%m-%d %H:%M:%SZ}; "
      f"design frames {sum(f['ts'] <= DESIGN_END for f in FR)}, EVAL frames {sum(f['ts'] > DESIGN_END for f in FR)}")

def fit(K, y, s0):
    K = np.array(K); y = np.array(y); best = None
    for c0 in (float(np.median(K)), float(K.min()), float(K.max())):
        for m in (.5, 1., 2.):
            try:
                r = least_squares(lambda p: norm.cdf((p[0] - K) / abs(p[1])) - y, [c0, s0 * m])
            except Exception:
                continue
            if best is None or r.cost < best.cost: best = r
    return float(best.x[0]), float(abs(best.x[1])), math.sqrt(2 * best.cost / len(K))

def rungs_of(f, ser):
    ev = collections.defaultdict(list)
    for m in f["markets"]:
        if m["series"] != ser or m.get("yb") is None or m.get("ya") is None or not (m["yb"] > 0 and m["ya"] >= m["yb"]): continue
        if m["ya"] - m["yb"] > MAXSP + 1e-9: continue
        mid = (m["yb"] + m["ya"]) / 2
        if MIDLO <= mid <= MIDHI: ev[m["event"]].append((float(m["strike"]["floor"]), mid, m["close"]))
    return ev

def block_ci(vals, blocks, B=4000):
    """mean and 90% interval, resampling whole blocks (blocks = hashable labels)"""
    vals = np.array(vals); labs = sorted(set(blocks)); idx = {b: np.array([i for i, x in enumerate(blocks) if x == b]) for b in labs}
    means = []
    for _ in range(B):
        pick = rng.choice(len(labs), len(labs))
        sel = np.concatenate([idx[labs[i]] for i in pick]); means.append(vals[sel].mean())
    return float(vals.mean()), float(np.percentile(means, 5)), float(np.percentile(means, 95))

# ------------------------------------------------------------------ 1. ladder centre minus index ref
print("\n== 1. free-centre normal-digital fit per (frame, event): centre c minus perp index ref (perp open; >=3 two-sided rungs, mid .04-.96, spread <= .06)")
rows = {}
for name, ser, perp in SER:
    out = []
    for f in FR:
        p = f["perps"].get("P:" + perp)
        if not p or not p.get("open"): continue
        ref = p["ref"] / p["cs"]
        for e, r in rungs_of(f, ser).items():
            if len(r) < 3: continue
            ttc = (r[0][2] - f["ts"]) / 3600.0
            if ttc <= 0: continue
            span = max(x[0] for x in r) - min(x[0] for x in r)
            c, s, rms = fit([x[0] for x in r], [x[1] for x in r], max(span, 1e-6) / 2)
            out.append(dict(ts=f["ts"], ev=e, ttc=ttc, c=c, s=s, rms=rms, ref=ref, d=c - ref, n=len(r), day=utc(f["ts"]).strftime("%m-%d"), blk=int(f["ts"] // (6 * 3600)), eval=f["ts"] > DESIGN_END))
    rows[name] = out
for name, ser, perp in SER:
    o = [x for x in rows[name] if not x["eval"]]
    if not o: print(name, "no frames"); continue
    h = HALF_TICK[ser]
    m, lo, hi = block_ci([x["d"] for x in o], [x["blk"] for x in o])
    print(f"{name:7s} n={len(o):3d} frames  {len(set(x['blk'] for x in o)):2d} six-hour blocks  mean(c-ref) {m:+.5f}  90% block-bootstrap [{lo:+.5f}, {hi:+.5f}]   half-tick {h}  "
          f"-> ROUND predicts {-h:+.4f} (inside CI: {lo <= -h <= hi}), CONT predicts 0 (inside CI: {lo <= 0 <= hi})")
print("\ncopper by UTC day of the frame and by hours to close (design sample):")
o = [x for x in rows["copper"] if not x["eval"]]
for day in sorted(set(x["day"] for x in o)):
    v = [x["d"] for x in o if x["day"] == day]
    print(f"  day {day}: n={len(v):2d} mean {np.mean(v):+.5f} sd {np.std(v):.5f} min {min(v):+.4f} max {max(v):+.4f}")
for lo_, hi_ in [(0, 2), (2, 4), (4, 8), (8, 16), (16, 30), (30, 60)]:
    v = [x["d"] for x in o if lo_ <= x["ttc"] < hi_]
    if v: print(f"  ttc {lo_:2d}-{hi_:2d} h: n={len(v):2d} mean {np.mean(v):+.5f} sd {np.std(v):.5f}   median fitted sd {np.median([x['s'] for x in o if lo_ <= x['ttc'] < hi_]):.4f}")
v = [x for x in o if x["ref"] > 0]
print(f"  does the shift scale with level or with sigma? corr(c-ref, ref) {np.corrcoef([x['d'] for x in v], [x['ref'] for x in v])[0,1]:+.2f}, corr(c-ref, fitted sd) {np.corrcoef([x['d'] for x in v], [x['s'] for x in v])[0,1]:+.2f}  (ref range {min(x['ref'] for x in v):.3f}-{max(x['ref'] for x in v):.3f}, so level cannot separate a 0.09% basis from a half tick)")
# robustness: drop frames within 2 h after a perp reopen (ref can lag) and the first and last 6 h of the ladder's life
def robust(x):
    t = utc(x["ts"]); return not (22 <= t.hour or t.hour < 2 and False)
ro = [x for x in o if utc(x["ts"]).hour not in (23, 0, 1)]
print(f"  excluding frames stamped 23-01Z (reopen hours): n={len(ro)} mean {np.mean([x['d'] for x in ro]):+.5f} sd {np.std([x['d'] for x in ro]):.5f}")
print("  same index? ladder und vs perp und (first frame):", {m["und"] for m in FR[0]["markets"] if m["series"] == "KXCOPPERD"}, FR[0]["perps"]["P:KXCOPPERPERP"].get("und"))


print("\ncopper, <= 4 h to close: exact two-rung solve (the two adjacent rungs, mids .03-.97, whose mids are nearest 0.5) -> centre c and sd, minus ref  (design frames only)")
tw = []
for f in FR:
    if f["ts"] > DESIGN_END: continue
    p = f["perps"].get("P:KXCOPPERPERP")
    if not p or not p.get("open"): continue
    for e, r in rungs_of(f, "KXCOPPERD").items():
        ttc = (r[0][2] - f["ts"]) / 3600.0
        if not (0 < ttc <= 4.0): continue
        r = sorted(r); best = None
        for a, b in zip(r, r[1:]):
            if a[1] > b[1] and .03 <= b[1] and a[1] <= .97 and norm.ppf(a[1]) > norm.ppf(b[1]):
                sd = (b[0] - a[0]) / (norm.ppf(a[1]) - norm.ppf(b[1])); c = a[0] + sd * norm.ppf(a[1]); sc = abs(a[1] - .5) + abs(b[1] - .5)
                if best is None or sc < best[0]: best = (sc, a, b, c, sd)
        if best: tw.append((f["ts"], ttc, best[3] - p["ref"] / p["cs"], best[4]))
for x in tw: print(f"  {utc(x[0]):%m-%d %H:%MZ} ttc {x[1]:.2f} h  c-ref {x[2]:+.4f}  sd {x[3]:.4f}")
if tw: print(f"  n={len(tw)} mean {np.mean([x[2] for x in tw]):+.5f}  (all on the 12-21 event: one subject-day, so a sign check and a size, not a test)")

# ------------------------------------------------------------------ 2. last hours: which pricer does the book follow?
print("\n== 2. copper, <= 4 h to close, rung mids vs CONT and ROUND fair at the index ref; sigma = trailing realised hourly vol from the candle cache x {0.8, 1, 1.25} (sd per sqrt(hour), trading time)")
cd = json.load(open(os.path.join(R, "data/cache/perp_candles.json")))["candles"]["KXCOPPERPERP"]
def hourly_sd(tcut, days=14):
    a = [c for c in cd if c[0] < tcut and c[0] >= tcut - days * 86400 and c[5] > 0 and c[2] > c[3]]   # volume > 0 and a real range
    r = []
    for x, y in zip(a, a[1:]):
        if abs(y[0] - x[0] - 3600) < 1: r.append(math.log(y[4] / x[4]))
    r = np.array(r)
    r = r[np.abs(r) < 6 * np.std(r)] if len(r) > 10 else r
    return float(np.std(r)), len(r)
res = collections.defaultdict(list)
for f in FR:
    if f["ts"] > DESIGN_END: continue
    p = f["perps"].get("P:KXCOPPERPERP")
    if not p or not p.get("open"): continue
    ref = p["ref"] / p["cs"]
    for e, r in rungs_of(f, "KXCOPPERD").items():
        ttc = (r[0][2] - f["ts"]) / 3600.0
        if not (0.2 < ttc <= 4.0) or len(r) < 2: continue
        sd_h, nh = hourly_sd(f["ts"])
        for vm in (0.8, 1.0, 1.25):
            s = ref * sd_h * vm * math.sqrt(ttc)
            for K, mid, _ in r:
                if not (0.05 <= mid <= 0.95): continue
                pc = 1 - norm.cdf((K - ref) / s); pr = 1 - norm.cdf((K + 0.005 - ref) / s)
                res[vm].append((f["ts"], e, ttc, K, mid, pc, pr))
for vm in (0.8, 1.0, 1.25):
    v = res[vm]
    if not v: continue
    ec = np.array([x[4] - x[5] for x in v]); er = np.array([x[4] - x[6] for x in v])
    frames = sorted(set(x[0] for x in v))
    print(f"  vol x{vm}: {len(v)} rung-observations in {len(frames)} frames; mean(mid - CONT) {ec.mean()*100:+.2f}c  mean(mid - ROUND) {er.mean()*100:+.2f}c ;  rms CONT {np.sqrt((ec**2).mean())*100:.2f}c  rms ROUND {np.sqrt((er**2).mean())*100:.2f}c;  "
          f"|err| smaller under ROUND in {int((np.abs(er) < np.abs(ec)).sum())}/{len(v)} rungs, in {sum(1 for t in frames if np.mean([abs(x[4]-x[6]) < abs(x[4]-x[5]) for x in v if x[0] == t]) > .5)}/{len(frames)} frames")
print("  detail at vol x1.0 (frame, hours to close, K, mid, CONT, ROUND):")
for x in res[1.0]: print(f"    {utc(x[0]):%m-%d %H:%MZ} ttc {x[2]:.2f} K {x[3]:.2f} mid {x[4]:.3f} CONT {x[5]:.3f} ROUND {x[6]:.3f}")

# ------------------------------------------------------------------ 3. how big is the rounding term, by series and hours to close?
print("\n== 3. size of the rounding term: max over strikes of P(S > K) - P(S >= K + h) = 2*Phi(h/(2 sd)) - 1, h = half tick x 2 = one tick/2 shift of the threshold")
print("   (sd = level x trailing 14-day trading-hour hourly sd x sqrt(hours to close); the taker wall on a 50c rung is about 1.75c fee + half the spread)")
PC = json.load(open(os.path.join(R, "data/cache/perp_candles.json")))["candles"]
LV = {}
for f in reversed(FR):
    if all(("P:" + p) in f["perps"] for _, _, p in SER):
        for _, _, p in SER: LV[p] = f["perps"]["P:" + p]["ref"] / f["perps"]["P:" + p]["cs"]
        break
TT = (0.1, 0.25, 0.5, 1, 2, 4, 8, 24)
print("series   level      hourly sd | " + " ".join(f"{t:>6}h" for t in TT))
tabs = {}
for name, ser, perp in SER:
    cc = PC[perp]; a = [c for c in cc if c[5] > 0 and c[2] > c[3]][-336:]
    r = np.array([math.log(y[4] / x[4]) for x, y in zip(a, a[1:]) if abs(y[0] - x[0] - 3600) < 1]); r = r[np.abs(r) < 6 * r.std()]
    sd_h = float(r.std()); lvl = LV[perp]; h = HALF_TICK[ser]
    vals = [100 * (2 * norm.cdf(h / (2 * lvl * sd_h * math.sqrt(t))) - 1) for t in TT]
    tabs[name] = vals
    print(f"{name:7s} {lvl:9.4f}  {sd_h*1e4:6.1f} bp | " + " ".join(f"{v:6.2f}c" for v in vals))

# ------------------------------------------------------------------ 4. P7-01: how much of its booked edge is the rounding term?
print("\n== 4. P7-01 (copper ladder vs perp): every entry fill, fair re-derived from the logged fairs, then repriced with the threshold at K + 0.005")
def d2p(s, K, w):  # engine prob_above with t folded into w = vol*sqrt(t)
    return norm.cdf((math.log(s / K) - 0.5 * w * w) / w)
fills = []
for p in sorted(glob.glob(os.path.join(R, "data/fills/*.jsonl"))):
    for l in open(p):
        d = json.loads(l)
        if d["bot"] == "P7-01" and d["side"] == "buy": fills.append(d)
groups = collections.defaultdict(list)
for d in fills:
    ev = d["inst"].split("-T")[0]; groups[(round(d["ts"], 1), ev)].append(d)
tot = collections.Counter()
print("group (fill ts, event)             n rungs  solved s   snap ref   w=vol*sqrt(t)  fit rms(c) | rung  px   fee/ct  fair(base) worst-case  edge(bot) | rounded: base  worst  worst-edge  passes 0.05?")
for (ts, ev), g in sorted(groups.items()):
    Ks = [float(d["inst"].split("-T")[1].split(":")[0]) for d in g]; fb = [d["fair"] for d in g]
    # snap ref nearest in time (within 35 min)
    fr = min(FR, key=lambda f: abs(f["ts"] - ts)); sref = fr["perps"]["P:KXCOPPERPERP"]["ref"]
    if len(g) >= 3:
        r = least_squares(lambda x: [d2p(x[0], K, abs(x[1])) - p for K, p in zip(Ks, fb)], [sref, 0.05]); s, w = r.x[0], abs(r.x[1]); rms = math.sqrt(2 * r.cost / len(g))
    else:
        rb_ = min((least_squares(lambda x: [d2p(sref, K, abs(x[0])) - p for K, p in zip(Ks, fb)], [w0], bounds=([1e-4], [0.5])) for w0 in (0.003, 0.01, 0.03, 0.1)), key=lambda r: r.cost)
        s, w = sref, abs(rb_.x[0]); rms = math.sqrt(2 * rb_.cost / len(g))
    for d, K in zip(g, Ks):
        fee_ct = d["fee"] / d["qty"]
        base = d2p(s, K, w)
        worst = d2p(s, K, w * 0.85); cost = d["px"] + fee_ct          # parent strategy (P7-01 runs p7_copper_ladder_fair.py): YES side is priced at the LOW-vol fair `lo`, vol band 15%
        rb = d2p(s, K + 0.005, w); rworst = d2p(s, K + 0.005, w * 0.85)
        e0 = worst - cost; e1 = rworst - cost
        ok0, ok1 = e0 >= 0.05, e1 >= 0.05
        tot["fills"] += 1; tot["lots"] += d["qty"]; tot["ok0"] += ok0; tot["ok1"] += ok1; tot["lots_ok1"] += d["qty"] * ok1
        tot["edge_sum0"] += (base - d["px"]) * d["qty"]; tot["edge_sum1"] += (rb - d["px"]) * d["qty"]
        # ladder-implied value at the same tick: free-centre normal fit of the same event's rungs in the nearest frame (same tick)
        lr = rungs_of(fr, "KXCOPPERD" if "KXCOPPERD" in ev else "KXCOPPERW").get(ev, [])
        if len(lr) >= 3:
            cL, sL, _ = fit([x[0] for x in lr], [x[1] for x in lr], 0.03); C = float(norm.cdf((cL - K) / sL))
            tot["dec_n"] += d["qty"]; tot["dec_round"] += d["qty"] * (base - rb); tot["dec_vol"] += d["qty"] * (rb - C); tot["dec_resid"] += d["qty"] * (C - d["px"])
        print(f"{utc(ts):%m-%d %H:%M} {ev[-14:]:14s} {len(g):3d}    {s:8.4f}  {sref:8.4f}   {w:.5f}      {rms*100:.2f}c  | {K:5.2f} {d['px']:.2f}  {fee_ct*100:.2f}c   {d['fair']:.4f}->{base:.4f} {worst:.4f}   {d['edge']:+.4f} | {rb:.4f} {rworst:.4f}  {e1:+.4f}   {'yes' if ok1 else 'NO'} (orig {'yes' if ok0 else 'NO'})")
print(f"entries {tot['fills']} ({tot['lots']} lots): pass the bot's own min_edge 0.05 on its `lo` fair (parent file: YES uses vol x 0.85): as coded {tot['ok0']}/{tot['fills']} (reconstruction check: all should pass); with the rounded threshold {tot['ok1']}/{tot['fills']} ({tot['lots_ok1']} lots)")
print(f"booked edge (base fair - px) summed over lots: as coded ${tot['edge_sum0']:.2f}; rounded ${tot['edge_sum1']:.2f}; rounding term = ${tot['edge_sum0']-tot['edge_sum1']:.2f} = {100*(1-tot['edge_sum1']/tot['edge_sum0']):.0f}% of the booked edge")
if tot["dec_n"]:
    print(f"decomposition of the booked edge (bot fair - px) over the {tot['dec_n']} lots whose frame has >= 3 fit rungs: rounding term ${tot['dec_round']:.2f} + vol/centre term (rounded bot fair minus the ladder's own free fit) ${tot['dec_vol']:.2f} + residual (ladder fit minus price paid) ${tot['dec_resid']:.2f} = ${tot['dec_round']+tot['dec_vol']+tot['dec_resid']:.2f}")
a = json.load(open(os.path.join(R, "data/accounts/P7-01.json")))
print(f"P7-01 ledger: realised {a['real']:.2f}, fees {a['fees']:.2f}, n_settled {a['n_settled']}, paused {a['paused']}; open YES rungs (qty, avg cost, bid mark):", [(k[-17:], round(v['q']), v['avg'], v['mk']) for k, v in a['pos'].items()])
print(f"  open book marked at the bid: {sum(v['q']*(v['mk']-v['avg']) for v in a['pos'].values()):+.2f} (a mark at 12-22 ~12:40Z, not a result; the copper ref fell from 5.50 to 5.44)")

# ------------------------------------------------------------------ 5. what a trade would be worth IF the book stopped pricing the rule near close (copper), and the pre-registered forward verdicts
print("\n== 5a. conditional trade arithmetic (only alive if section 6 K2 finds the last-hour book continuous): the rung nearest the money on the 2c grid, phantom = P(S>K) - P(S>=K+0.005)")
lvl = LV["KXCOPPERPERP"]; cc = PC["KXCOPPERPERP"]; a_ = [c for c in cc if c[5] > 0 and c[2] > c[3]][-336:]
r_ = np.array([math.log(y[4] / x[4]) for x, y in zip(a_, a_[1:]) if abs(y[0] - x[0] - 3600) < 1]); r_ = r_[np.abs(r_) < 6 * r_.std()]; sdh = float(r_.std())
for t in (0.25, 0.5, 1.0, 2.0):
    sd = lvl * sdh * math.sqrt(t); xs = np.linspace(-0.01, 0.01, 2001)    # S - K for the nearest even-cent strike: uniform in +-1c
    ph = norm.cdf(xs / sd) - norm.cdf((xs - 0.005) / sd); p_mid = norm.cdf(xs / sd)
    fee = np.ceil(0.07 * 100 * p_mid * (1 - p_mid) * 100 - 1e-9) / 100          # taker fee on a 100-lot, dollars per 100 -> per contract in $ below
    net = ph - fee / 100 - 0.02                                                  # minus a 2c half-spread (template books are 4c wide, MAKER-803)
    print(f"  {t:4.2f} h to close: sd {sd:.4f}; phantom at the nearest rung: mean {100*ph.mean():5.1f}c, p10 {100*np.percentile(ph,10):5.1f}c, max {100*ph.max():5.1f}c; net of 100-lot taker fee and 2c half-spread: mean {100*net.mean():+5.1f}c")
print("   per-event ceiling at P7's 0.5%-of-pod market cap ($500 worst-case loss): at 0.5 that is 1,000 lots; at P7-01's own $120 rung risk 240 lots -> mean net x 240 lots, one rung per event, one event per day.")

print("\n== 5b. EVAL 1 (pre-registered): frames after DESIGN_END, copper daily events, same estimator as section 1")
ev1 = [x for x in rows["copper"] if x["eval"]]
days = sorted(set(x["day"] for x in ev1))
print(f"  EVAL frames {len(ev1)} over {len(days)} UTC days {days}")
if len(ev1) >= 40 and len(days) >= 3:
    m, lo, hi = block_ci([x["d"] for x in ev1], [x["blk"] for x in ev1])
    verdict = ("ROUND CONFIRMED (mean in [-0.0075,-0.0025] and 0 outside the 90% CI)" if -0.0075 <= m <= -0.0025 and not (lo <= 0 <= hi) else
               "CONTINUOUS (rounding not priced; trade leg of section 5a alive)" if abs(m) <= 0.002 and not (lo <= -0.005 <= hi) else "INCONCLUSIVE")
    print(f"  mean {m:+.5f} 90% [{lo:+.5f}, {hi:+.5f}] -> {verdict}")
else:
    print("  NOT YET: needs >= 40 EVAL frames on >= 3 UTC days")
print("\n== 5c. EVAL 2 (pre-registered): last hour. Rows read by a research bell through the public connector (get_event_odds KXCOPPERD-<event> + get_perps_market KXCOPPERPERP ref) are saved in")
fn = os.path.join(R, "research/notes/overreact-831-final-hour-rows.json")
print("   ", fn, " as [{'t': iso utc, 'event': ..., 'close': iso utc, 'ref': float, 'rungs': [[K, yes_bid, yes_ask], ...]}, ...]")
tw2 = []
if os.path.exists(fn):
    for row in json.load(open(fn)):
        t = dt.datetime.fromisoformat(row["t"].replace("Z", "+00:00")).timestamp(); cl = dt.datetime.fromisoformat(row["close"].replace("Z", "+00:00")).timestamp()
        ttc = (cl - t) / 3600
        r = sorted((K, (b + a) / 2) for K, b, a in row["rungs"] if b and a and a - b <= MAXSP and .03 <= (a + b) / 2 <= .97)
        best = None
        for a, b in zip(r, r[1:]):
            if a[1] > b[1] and norm.ppf(a[1]) > norm.ppf(b[1]):
                sd = (b[0] - a[0]) / (norm.ppf(a[1]) - norm.ppf(b[1])); c = a[0] + sd * norm.ppf(a[1]); sc = abs(a[1] - .5) + abs(b[1] - .5)
                if best is None or sc < best[0]: best = (sc, c)
        if best and 0 < ttc <= 1.0: tw2.append((row["event"], ttc, best[1] - row["ref"]))
ev2 = {e for e, _, _ in tw2}
print(f"  last-hour solves {len(tw2)} over {len(ev2)} events")
if len(tw2) >= 6 and len(ev2) >= 3:
    m = np.mean([x[2] for x in tw2])
    print(f"  mean c-ref {m:+.5f} -> " + ("ROUND (still priced inside the last hour)" if -0.0075 <= m <= -0.0025 else "CONTINUOUS: trade leg alive" if abs(m) <= 0.002 else "INCONCLUSIVE"))
else:
    print("  NOT YET: needs >= 6 solves from >= 3 events (design sample has 7 solves, all from the 12-21 event, ttc 0.73-3.8 h, mean -0.0053)")
