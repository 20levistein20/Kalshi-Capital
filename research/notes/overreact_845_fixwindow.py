"""OVERREACT-845: does a scheduled benchmark-fix / settlement hour in the metals and crude perps over-shoot and revert?

Pre-declared (before any number was printed):
  PRIMARY A  LBMA Gold Price PM auction 15:00 London = 15:00Z in December (lbma.org.uk). Perps gold, silver, platinum,
             palladium (24/7 candles). Decision time 15:00Z (the candle ending 15:00Z, i.e. the hour [14:00,15:00), is
             known). Fade it over [15:00,16:00]. Weekdays only; Sat/Sun at the same hour are a placebo (no fix is set).
  PRIMARY B  22:00Z daily close (the settle minute of KXGOLDD/KXSILVERD/KXBRENTD/KXCOPPERD/KXNATGASD), all 11 perps:
             hour [21,22) -> hour [22,23).
  PLACEBO    the same slope at each of the other 23 decision hours (metals, weekdays): where does 15Z rank?
  SECONDARY  (descriptive only, n = 2-3 days) 2-minute tape around COMEX/NYMEX settlement windows:
             copper 12:59-13:00 ET (17:59-18:00Z), silver 13:24-13:25 ET (18:24-18:25Z), gold 13:29-13:30 ET
             (18:29-18:30Z), energy 14:28-14:30 ET (19:28-19:30Z)  [CME 'Daily Settlement Time Details' page].
  Rule: a = pre-hour return in causal-sd units; fade if |a| >= 1; P&L = -sign(pre) * post_return - 24 bps (12 bps/fill, 2 fills).
  Kill (pre-declared): the 90% day-bootstrap UPPER bound of the fade's net P&L (|pre| >= 1 sd, 24 bps wall) is <= 0 at A or B.
  A negative-slope CI that cannot exclude the break-even slope is reported as 'not excluded', not as support.
Candle timestamps are END-labelled: the candle with ts=15:00Z covers [14:00,15:00) (checked below against the 2-min tape, corr 0.98
at shift -1h vs -0.08 at shift 0). Python 3 + numpy, run with `python3 -I -W ignore`, seed 845.
"""
import json, gzip, glob, bisect, datetime as dt, collections
import numpy as np

rng = np.random.default_rng(845)
D = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc)
FEE = 0.0024  # 2 x 12 bps
METALS = ["KXGOLDPERP", "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP"]

cd = json.load(open("data/cache/perp_candles.json"))["candles"]

# ---------- candle hourly returns, end-labelled ----------
R = {}   # perp -> {E: ret}
for k, v in cd.items():
    d = {}
    for ts, o, h, l, c, vol in v:
        if o == h == l == c or o <= 0 or c <= 0:
            continue  # flat / halted candle
        d[int(ts)] = float(np.log(c / o))
    R[k] = d

def causal_sd(perp, E, minobs=72):
    xs = [r for t, r in R[perp].items() if t <= E]
    return float(np.std(xs)) if len(xs) >= minobs else None

SD = {}
def sd_at(perp, E):
    # cache expanding sd by E (all candles up to and including E: the pre-hour candle is known at decision time E)
    key = (perp, E)
    if key not in SD:
        SD[key] = causal_sd(perp, E)
    return SD[key]

def pairs(perps, hour, weekday_set):
    """one obs per (perp, day): pre = candle ending at `hour`:00Z, post = candle ending hour+1."""
    out = []
    for p in perps:
        for E, rpre in R[p].items():
            e = D(E)
            if e.hour != hour % 24 or e.weekday() not in weekday_set:
                continue
            E2 = E + 3600
            if E2 not in R[p]:
                continue
            s = sd_at(p, E)
            if s is None:
                continue
            out.append((e.strftime("%m-%d"), p, rpre, R[p][E2], s))
    return out

def slope(obs):
    a = np.array([o[2] / o[4] for o in obs]); b = np.array([o[3] / o[4] for o in obs])
    return float((a * b).sum() / (a * a).sum()), a, b

def boot_slope(obs, nb=4000):
    days = sorted({o[0] for o in obs}); idx = collections.defaultdict(list)
    for o in obs: idx[o[0]].append(o)
    bs = []
    for _ in range(nb):
        samp = [o for dday in rng.choice(days, len(days)) for o in idx[dday]]
        bs.append(slope(samp)[0])
    return np.percentile(bs, [2.5, 97.5]), float(np.std(bs))

def report(name, obs):
    if len(obs) < 8:
        print(f"{name}: n={len(obs)} too few"); return None
    b, a, z = slope(obs)
    ci, se = boot_slope(obs)
    ndays = len({o[0] for o in obs})
    print(f"{name}: n_obs={len(obs)} days={ndays} slope_post_on_pre={b:+.3f} 95% day-bootstrap CI [{ci[0]:+.3f}, {ci[1]:+.3f}] se={se:.3f} MDE80%~{2.8*se:.2f}")
    return b, ci, se

WK = {0, 1, 2, 3, 4}; WE = {5, 6}

print("=== 0. alignment check: candle ts is END of hour (gold, vs 2-min tape) ===")
rows = {}
for p in glob.glob("research/notes/*tape*.json*"):
    try: d = json.load(gzip.open(p)) if p.endswith("gz") else json.load(open(p))
    except Exception: continue
    if isinstance(d, dict) and "KXGOLDPERP" in d and len(d["KXGOLDPERP"][0]) == 5:
        for k, v in d.items():
            if k.startswith("_") or not isinstance(v, list): continue
            for r in v: rows.setdefault(k, {})[int(r[0])] = r
for k, v in json.load(open("data/meta/perp_tape.json")).items():
    if k.startswith("_"): continue
    for r in v: rows.setdefault(k, {})[int(r[0])] = r
TS = {k: sorted(v) for k, v in rows.items()}
def tmid(perp, t, maxage=400):
    ts = TS[perp]; i = bisect.bisect_right(ts, t) - 1
    if i < 0 or t - ts[i] > maxage: return None
    r = rows[perp][ts[i]]; return (r[1] + r[2]) / 2
g = cd["KXGOLDPERP"]; t0 = TS["KXGOLDPERP"][0]; t1 = TS["KXGOLDPERP"][-1]
for sh in (-3600, 0, 3600):
    a = []; b = []
    for ts, o, h, l, c, v in g:
        if ts + sh < t0 + 100 or ts + sh + 3600 > t1 - 100: continue
        m0 = tmid("KXGOLDPERP", ts + sh); m1 = tmid("KXGOLDPERP", ts + sh + 3600)
        if m0 and m1 and not (o == h == l == c):
            a.append(np.log(c / o)); b.append(np.log(m1 / m0))
    print(f"  tape interval = [ts{sh//3600:+d}h, ts{sh//3600+1:+d}h]: n={len(a)} corr with candle return {np.corrcoef(a,b)[0,1]:+.3f}")
print("  tape rows per perp:", {k.replace('KX',''): len(v) for k, v in rows.items()})

print("\n=== 1. PRIMARY A: LBMA PM fix 15:00Z, metals (4 perps), pre [14,15) -> post [15,16) ===")
A = pairs(METALS, 15, WK)
resA = report("A weekdays 15Z", A)
report("A weekend placebo 15Z", pairs(METALS, 15, WE))
for p in METALS:
    report("  " + p, [o for o in A if o[1] == p])
# fade trade
def fade(obs, thr=1.0, label=""):
    tr = [(o[0], -np.sign(o[2]) * o[3] - FEE, abs(o[2])) for o in obs if abs(o[2]) / o[4] >= thr]
    if len(tr) < 4:
        print(f"  fade {label} thr={thr}: n={len(tr)}"); return
    x = np.array([t[1] for t in tr]) * 1e4
    days = sorted({t[0] for t in tr}); idx = collections.defaultdict(list)
    for t in tr: idx[t[0]].append(t[1] * 1e4)
    bs = [np.mean([v for dday in rng.choice(days, len(days)) for v in idx[dday]]) for _ in range(4000)]
    gross = x.mean() + FEE * 1e4
    print(f"  fade {label} |pre|>={thr}sd: n={len(tr)} days={len(days)} mean |pre|={np.mean([t[2] for t in tr])*1e4:.1f} bps gross={gross:+.1f} net={x.mean():+.1f} bps  90% day-boot [{np.percentile(bs,5):+.1f},{np.percentile(bs,95):+.1f}]  hit(net>0)={np.mean(x>0):.2f}")
fade(A, 1.0, "A 15Z"); fade(A, 1.5, "A 15Z"); fade(A, 0.0, "A 15Z all")
if resA:
    meanpre = np.mean([abs(o[2]) for o in A if abs(o[2]) / o[4] >= 1.0]) * 1e4
    print(f"  break-even slope: need |b| x mean|pre| > 24 bps -> |b| > {24/meanpre:.2f} at mean |pre| {meanpre:.1f} bps; lower CI end {resA[1][0]:+.3f}, upper {resA[1][1]:+.3f}")

print("\n=== 2. PLACEBO: slope post-on-pre at every decision hour, metals weekdays ===")
tab = []
for H in range(24):
    ob = pairs(METALS, H, WK)
    if len(ob) < 20: continue
    b = slope(ob)[0]; tab.append((H, b, len(ob)))
for H, b, n in tab: print(f"  H={H:02d}Z slope={b:+.3f} n={n}")
bs = np.array([t[1] for t in tab]); b15 = [t[1] for t in tab if t[0] == 15][0]
print(f"  slope at 15Z = {b15:+.3f}; rank by value (1 = most negative) = {1 + int((bs < b15).sum())} of {len(bs)}; mean of 24 hours {bs.mean():+.3f}, sd {bs.std(ddof=1):.3f}")
print(f"  P(a random hour has slope <= 15Z's) = {(bs <= b15).mean():.2f}")

print("\n=== 3. PRIMARY B: 22:00Z close, all 11 perps, pre [21,22) -> post [22,23) ===")
allp = list(cd)
B = pairs(allp, 22, WK)
report("B all perps weekdays 22Z", B)
report("B metals only weekdays", [o for o in B if o[1] in METALS])
report("B energy+base weekdays", [o for o in B if o[1] not in METALS])
fade(B, 1.0, "B 22Z all"); fade([o for o in B if o[1] in METALS], 1.0, "B 22Z metals")
print("  perp-days with a non-flat 22:00-23:00Z candle (halt hour):", collections.Counter(o[1] for o in B))

print("\n=== 4. SECONDARY (descriptive; 2-minute tape; 12-21, 12-22, 12-23 only where rows exist) ===")
# decision = last row at or before t_s; pre = mid(t_s)/mid(t_s-10m); post = mid(t_s+30m)/mid(t_s). Spread not charged here.
EV = [("KXGOLDPERP", 15, 0, "LBMA PM 15:00Z"), ("KXSILVERPERP", 15, 0, "LBMA PM 15:00Z"),
      ("KXPLATINUMPERP", 15, 0, "LBMA PM 15:00Z"), ("KXPALLADIUMPERP", 15, 0, "LBMA PM 15:00Z"),
      ("KXCOPPERPERP", 18, 0, "COMEX copper 13:00 ET"), ("KXSILVERPERP", 18, 25, "COMEX silver 13:25 ET"),
      ("KXGOLDPERP", 18, 30, "COMEX gold 13:30 ET")] + \
     [(p, 19, 30, "NYMEX energy 14:30 ET") for p in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE", "KXHHGASFUTURE")]
agg = collections.defaultdict(list)
for perp, hh, mm, lab in EV:
    for day in ("2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"):
        base = int(dt.datetime.fromisoformat(day + f"T{hh:02d}:{mm:02d}:00+00:00").timestamp())
        if day == "2026-12-24" and not (hh == 15): continue  # 12-24 is a CME early-close day; its settle schedule not verified
        m_pre = tmid(perp, base - 600, 150); m_0 = tmid(perp, base, 150); m_post = tmid(perp, base + 1800, 150)
        if None in (m_pre, m_0, m_post):
            print(f"  {perp:16s} {lab:24s} {day}: tape rows missing"); continue
        pre = np.log(m_0 / m_pre) * 1e4; post = np.log(m_post / m_0) * 1e4
        agg[lab].append((pre, post))
        print(f"  {perp:16s} {lab:24s} {day}: pre10m {pre:+7.1f} bps  post30m {post:+7.1f} bps  {'REVERT' if pre*post<0 else 'continue'}")
print("  pooled by event type (n = perp-days; not independent within a day):")
for lab, v in agg.items():
    v = np.array(v); b = (v[:, 0] * v[:, 1]).sum() / (v[:, 0] ** 2).sum()
    print(f"   {lab:24s} n={len(v):2d} revert in {int((v[:,0]*v[:,1]<0).sum())}/{len(v)}  slope={b:+.2f}  mean |pre|={np.abs(v[:,0]).mean():.1f} bps  mean fade gross={np.mean(-np.sign(v[:,0])*v[:,1]):+.1f} bps vs wall 24")

print("\n=== 5. month-end / year-end: what the ledger can say ===")
for p in ("KXGOLDPERP", "KXWTIFUTURE"):
    Es = sorted(R[p]); print(f"  {p}: candles {D(Es[0]).date()} .. {D(Es[-1]).date()}, month-ends inside: 11-30 only (12-31 is in the future)")
