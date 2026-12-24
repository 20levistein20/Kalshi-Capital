"""RATIOMR-608: session-conditioned ratio reversion. Pre-registered in ratiomr_608_prereg.txt (hash printed below).
Read-only on data/. numpy only. Run from the repo root:  python3 -I research/notes/ratiomr_608_run.py"""
import json, os, math, gzip, hashlib, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PRE = os.path.join(ROOT, "research/notes/ratiomr_608_prereg.txt")
print("prereg sha256", hashlib.sha256(open(PRE, "rb").read()).hexdigest())
CAND = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))
BARS = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
CFG = json.load(open(os.path.join(ROOT, "config/fund.json")))
FEE = float(CFG["perps"]["fees"]["taker_bps"]); assert FEE == 12.0
print("candles fetched ts", CAND["ts"], dt.datetime.fromtimestamp(CAND["ts"], dt.UTC).isoformat())
PAIRS = {"AUAG": ("KXGOLDPERP", "KXSILVERPERP"), "CUAU": ("KXCOPPERPERP", "KXGOLDPERP"),
         "ALCU": ("KXALUMINUMPERP", "KXCOPPERPERP"), "PTPD": ("KXPLATINUMPERP", "KXPALLADIUMPERP")}
W, WMIN, ZOUT, STOP, MAXH, LAG = 240, 120, 0.4, 4.5, 48, 1
OVL_H = set(range(14, 20))     # candle labels 14..19 UTC (periods 13:00-19:00)
B_AR, B_TR, B_CL = 2000, 300, 1000
rng = np.random.default_rng(608)

# frozen copy for reproducibility (the candle file keeps only 30 days)
with gzip.open(os.path.join(ROOT, "research/notes/ratiomr_608_candles_2026-12-24.json.gz"), "wt") as f:
    json.dump({t: CAND["candles"][t] for t in sorted({t for p in PAIRS.values() for t in p})}, f)


def legdata(t):
    a = sorted(CAND["candles"][t], key=lambda r: r[0])
    out = {}
    prev = None
    for r in a:
        ts = int(r[0]); c = float(r[4]); v = float(r[5]) if r[5] is not None else 0.0
        out[ts] = (c, (v > 0) and (prev is not None and c != prev))
        prev = c
    return out


def venue_open(ts):
    d = dt.datetime.fromtimestamp(ts, dt.UTC); wd, h = d.weekday(), d.hour
    return not ((wd == 4 and h == 23) or wd in (5, 6))


def spreads(t):
    allv, ov, ot = [], [], []
    for r in BARS[t]:
        if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]:
            s = r[3] / r[1] * 1e4
            h = dt.datetime.fromtimestamp(r[0], dt.UTC).hour
            allv.append(s); (ov if 13 <= h <= 18 else ot).append(s)
    return float(np.median(allv)), float(np.median(ov)), float(np.median(ot)), len(ov), len(ot)


def build(pair):
    A, Bn = PAIRS[pair]
    da, db = legdata(A), legdata(Bn)
    ts = np.array(sorted(set(da) & set(db)), dtype=np.int64)
    x = np.array([math.log(da[t][0] / db[t][0]) for t in ts])
    upd = np.array([da[t][1] and db[t][1] for t in ts])
    ven = np.array([venue_open(t) for t in ts])
    hr = ((ts % 86400) // 3600).astype(int)
    clean = upd & ven
    ovl = np.isin(hr, list(OVL_H))
    day = (ts // 86400).astype(int)
    return ts, x, clean, ovl, day, upd, ven


def step_masks(ts, clean, ovl):
    n = len(ts); k = np.arange(1, n)
    cons = (ts[1:] - ts[:-1]) == 3600
    cc = clean[1:] & clean[:-1] & cons
    return {"RAW": np.ones(n - 1, bool), "GAP": cons, "CLEAN": cc,
            "OVL": cc & ovl[1:] & ovl[:-1], "OUT": cc & ~ovl[1:] & ~ovl[:-1]}


def ar1(x, mask):
    u = x[:-1][mask]; y = np.diff(x)[mask]; n = len(u)
    if n < 10: return None
    um, ym = u.mean(), y.mean(); suu = ((u - um) ** 2).sum(); suy = ((u - um) * (y - ym)).sum()
    if suu <= 0: return None
    b = suy / suu; a = ym - b * um; res = y - a - b * u; s2 = (res ** 2).sum() / (n - 2)
    se = math.sqrt(s2 / suu)
    return dict(n=n, b=b, t=b / se, sd=math.sqrt(s2))


def hl(b): return math.log(2) / -math.log1p(b) if -1 < b < 0 else float("inf")
def sdeq(b, sd): return sd / math.sqrt(1 - (1 + b) ** 2) if -1 < b < 0 else float("nan")


def zstats(x, pts):
    """trailing (current excluded) mean/sd of x over the last W points of the list pts (indices), min WMIN"""
    n = len(x); mu = np.full(n, np.nan); sd = np.full(n, np.nan)
    xp = x[pts] - x[pts].mean()
    c1 = np.r_[0, np.cumsum(xp)]; c2 = np.r_[0, np.cumsum(xp ** 2)]
    for j in range(WMIN, len(pts)):
        lo = max(0, j - W); m = j - lo
        s1 = c1[j] - c1[lo]; s2 = c2[j] - c2[lo]
        v = (s2 - s1 * s1 / m) / (m - 1)
        mu[pts[j]] = s1 / m + x[pts].mean(); sd[pts[j]] = math.sqrt(max(v, 1e-18))
    return mu, sd


def machine(ts, x, inS, raw, mu, sd, zin, wall):
    n = len(x); trades = []
    def ok(k):
        if k + 1 >= n or not (inS[k] and inS[k + 1]): return False
        return raw or (ts[k + 1] - ts[k] == 3600)
    i = 0
    while i < n - 3:
        if inS[i] and not math.isnan(mu[i]):
            z = (x[i] - mu[i]) / sd[i]
            f = i + LAG
            if abs(z) >= zin and abs(z) < STOP and ok(i) and ok(f) :
                s = -1.0 if z > 0 else 1.0; m0, s0 = mu[i], sd[i]; ent = x[f]; j = f
                while True:
                    if (not ok(j)) or (j - f >= MAXH):
                        ex = j; break
                    zf = (x[j] - m0) / s0
                    if abs(zf) <= ZOUT or abs(zf) >= STOP:
                        ex = j + 1; break
                    j += 1
                g = s * (x[ex] - ent) * 1e4
                trades.append((f, ex, g, ex - f, int(ts[f] // 86400)))
                i = max(ex, i + 1); continue
        i += 1
    return trades


def episodes(trades):
    seen = set(); out = []
    for t in trades:
        if t[4] not in seen: seen.add(t[4]); out.append(t)
    return out


def boot_mean(vals, B=2000, seed=1):
    v = np.array(vals); r = np.random.default_rng(seed)
    if len(v) < 2: return (float("nan"), float("nan"))
    m = r.choice(v, size=(B, len(v)), replace=True).mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def cellstat(trades, wall):
    ep = episodes(trades)
    if not ep: return dict(nt=len(trades), ne=0)
    g = np.array([e[2] for e in ep]); net = g - wall
    lo, hi = boot_mean(net)
    return dict(nt=len(trades), ne=len(ep), gross=g.mean(), net=net.mean(), lo=lo, hi=hi, win=(net > 0).mean(), hold=np.mean([e[3] for e in ep]), sd=float(np.std(g, ddof=1)) if len(g) > 1 else float('nan'),
                gross_all=np.mean([t[2] for t in trades]))


report = {}
for pair in PAIRS:
    A, Bn = PAIRS[pair]
    ts, x, clean, ovl, day, upd, ven = build(pair)
    sa, sb = spreads(A), spreads(Bn)
    wall = {"ALL": 4 * FEE + sa[0] + sb[0], "OVL": 4 * FEE + sa[1] + sb[1], "OUT": 4 * FEE + sa[2] + sb[2]}
    print("=" * 100)
    print(f"{pair} = ln({A}/{Bn})  rows {len(ts)} {dt.datetime.fromtimestamp(ts[0], dt.UTC):%m-%d %H} .. {dt.datetime.fromtimestamp(ts[-1], dt.UTC):%m-%d %H}")
    print(f"  spreads median bps (all/OVL/OUT, n OVL/OUT bars): {A} {sa[0]:.2f}/{sa[1]:.2f}/{sa[2]:.2f} ({sa[3]}/{sa[4]})  {Bn} {sb[0]:.2f}/{sb[1]:.2f}/{sb[2]:.2f} ({sb[3]}/{sb[4]})")
    print(f"  wall bps ALL {wall['ALL']:.1f}  OVL {wall['OVL']:.1f}  OUT {wall['OUT']:.1f};  1.5x: {1.5*wall['ALL']:.1f} / {1.5*wall['OVL']:.1f} / {1.5*wall['OUT']:.1f}")
    print(f"  rows: updated-both {upd.sum()}, venue-open {ven.sum()}, CLEAN {clean.sum()}, CLEAN in OVL {(clean & ovl).sum()}, CLEAN out {(clean & ~ovl).sum()}; "
          f"rows dropped as stale/closed: {(~clean).sum()} of {len(ts)} (stale-but-venue-open {(~upd & ven).sum()}, venue-closed {(~ven).sum()})")
    masks = step_masks(ts, clean, ovl)
    for k, m in masks.items():
        st = np.diff(x)[m]
        print(f"  steps {k:6s} n {m.sum():4d}  step sd {st.std()*1e4 if len(st) else float('nan'):7.1f} bps")
    # ----- statistical cells
    fits = {k: ar1(x, m) for k, m in masks.items()}
    dx = np.diff(x)
    # null: sign flips of every row's step
    nullt = {k: [] for k in masks}
    for _ in range(B_AR):
        s = rng.choice([-1.0, 1.0], size=len(dx)); xs = x[0] + np.r_[0, np.cumsum(s * dx)]
        for k, m in masks.items():
            f = ar1(xs, m)
            if f: nullt[k].append(f["t"])
    print("  AR(1) cells (b per 1h step; HL in step-hours; sd_eq bps; null p = P(null t <= obs t), B=%d):" % B_AR)
    for k, f in fits.items():
        if not f: print(f"   {k:6s} too few steps"); continue
        p = float(np.mean(np.array(nullt[k]) <= f["t"]))
        e = sdeq(f["b"], f["sd"]) * 1e4
        gross_is = (2.0 - ZOUT) * e if e == e else float("nan")
        print(f"   {k:6s} n {f['n']:4d} b {f['b']:+.4f} t {f['t']:+.2f} HL {hl(f['b']):8.1f} h  sd_eq {e:8.1f}  in-sample gross@z2 {gross_is:7.1f}  null p {p:.3f}")
    # diff b_OVL - b_OUT, day-cluster bootstrap
    days = np.unique(day)
    xs_idx = np.arange(1, len(x)); stepday = day[1:]
    def fit_days(sel_days, key):
        # concat steps of the resampled days (levels x_{t-1}, dx)
        idx = np.concatenate([np.where((stepday == d) & masks[key])[0] for d in sel_days])
        if len(idx) < 10: return None
        u = x[:-1][idx]; y = dx[idx]; um, ym = u.mean(), y.mean(); suu = ((u - um) ** 2).sum()
        return ((u - um) * (y - ym)).sum() / suu if suu > 0 else None
    dif = []
    for _ in range(B_CL):
        sd_ = rng.choice(days, size=len(days), replace=True)
        bo, bt = fit_days(sd_, "OVL"), fit_days(sd_, "OUT")
        if bo is not None and bt is not None: dif.append(bo - bt)
    d0 = fits["OVL"]["b"] - fits["OUT"]["b"] if fits["OVL"] and fits["OUT"] else float("nan")
    print(f"   b_OVL - b_OUT = {d0:+.4f}  95% day-cluster CI [{np.percentile(dif,2.5):+.4f}, {np.percentile(dif,97.5):+.4f}]  (days {len(days)})")
    # ----- power / days needed for the OVL and OUT AR(1) tests
    for k, steps_per_day in (("OVL", None), ("OUT", None)):
        f = fits[k]
        nd = len(np.unique(stepday[masks[k]]))
        spd = masks[k].sum() / max(nd, 1)
        def power(n, b, sd_, B=600):
            rej = 0; crits = []
            for _ in range(B):
                e = rng.normal(0, sd_, n); xx = np.zeros(n + 1)
                for i in range(n): xx[i + 1] = xx[i] * (1 + b) + e[i]
                crits.append(ar1(xx, np.ones(n, bool))["t"])
            return np.array(crits)
        sd0 = f["sd"] if f else 0.0005
        null = power(300, 0.0, sd0, 800)
        crit = np.percentile(null, 5)
        res = []
        for b_alt, lab in ((-0.129, "HL 5 h"), (f["b"] if f and f["b"] < 0 else None, "fitted")):
            if b_alt is None: res.append(f"{lab}: fitted b >= 0, no reversion to detect"); continue
            pw = {}
            for n in (50, 100, 200, 400, 800):
                nl = power(n, 0.0, sd0, 500); c = np.percentile(nl, 5)
                al = power(n, b_alt, sd0, 500); pw[n] = float(np.mean(al <= c))
            res.append(f"{lab} (b {b_alt:+.3f}) power by n steps: " + ", ".join(f"{n}:{p:.2f}" for n, p in pw.items()))
        print(f"   power {k}: {spd:.1f} steps/day, {nd} days with steps; " + " | ".join(res))
    # ----- trading cells
    allpts = np.arange(len(x)); cpts = np.where(clean)[0]
    mu_r, sd_r = zstats(x, allpts); mu_c, sd_c = zstats(x, cpts)
    inS = {"RAW_ALL": np.ones(len(x), bool), "CLEAN_ALL": clean, "OVL": clean & ovl, "OUT": clean & ~ovl}
    wk = {"RAW_ALL": wall["ALL"], "CLEAN_ALL": wall["ALL"], "OVL": wall["OVL"], "OUT": wall["OUT"]}
    first_oos = {}
    for nm in inS:
        mu = mu_r if nm == "RAW_ALL" else mu_c
        ok_ = inS[nm] & ~np.isnan(mu)
        first_oos[nm] = len(np.unique(day[ok_]))
    print(f"  TRADING cells (lag {LAG} h, W {W}, z_out {ZOUT}); days with eligible bars after warm-up: " + ", ".join(f"{k} {v}" for k, v in first_oos.items()))
    obs = {}
    for nm in inS:
        for zin in (1.5, 2.0):
            raw = nm == "RAW_ALL"
            mu, sd_ = (mu_r, sd_r) if raw else (mu_c, sd_c)
            tr = machine(ts, x, inS[nm], raw, mu, sd_, zin, wk[nm])
            obs[(nm, zin)] = (tr, cellstat(tr, wk[nm]))
    # RW null of the machine
    nullres = {key: [] for key in obs}; nullne = {key: [] for key in obs}
    for _ in range(B_TR):
        s = rng.choice([-1.0, 1.0], size=len(dx)); xs = x[0] + np.r_[0, np.cumsum(s * dx)]
        mr, sr = zstats(xs, allpts); mc, sc = zstats(xs, cpts)
        for (nm, zin) in obs:
            raw = nm == "RAW_ALL"
            tr = machine(ts, xs, inS[nm], raw, mr if raw else mc, sr if raw else sc, zin, wk[nm])
            ep = episodes(tr); nullne[(nm, zin)].append(len(ep))
            if ep: nullres[(nm, zin)].append(np.mean([e[2] for e in ep]) - wk[nm])
    print("   cell            wall hurdle | trades eps | gross  net   [95% CI day-boot]  win  hold | null: eps  net  p(net>=obs) | eps/day -> days to 10 eps (calendar)")
    for (nm, zin), (tr, st) in obs.items():
        w = wk[nm]
        nn = np.array(nullres[(nm, zin)]); ne_ = np.mean(nullne[(nm, zin)])
        if st["ne"] == 0:
            print(f"   {nm:9s} z{zin}  {w:5.1f} {1.5*w:6.1f} | {st['nt']:3d} {0:3d} | no trades | null eps {ne_:.1f}")
            continue
        p = float(np.mean(nn >= st["net"])) if len(nn) else float("nan")
        rate = st["ne"] / first_oos[nm]
        dn = 10 / rate if rate > 0 else float("inf")
        print(f"   {nm:9s} z{zin}  {w:5.1f} {1.5*w:6.1f} | {st['nt']:3d} {st['ne']:3d} | {st['gross']:+7.1f} {st['net']:+7.1f} [{st['lo']:+7.1f},{st['hi']:+7.1f}] {st['win']:.2f} {st['hold']:5.1f} | "
              f"{ne_:4.1f} {nn.mean() if len(nn) else float('nan'):+7.1f} {p:.3f} | {rate:.3f}/day -> {dn:5.1f} elig. days = {dn*7/5:5.1f} cal. days")
        report[(pair, nm, zin)] = dict(st, wall=w, p=p, rate=rate, days10=dn)
    # list trades of OVL/OUT
    for nm in ("OVL", "OUT"):
        for zin in (1.5, 2.0):
            tr = obs[(nm, zin)][0]
            print(f"   trades {nm} z{zin}: " + "; ".join(f"{dt.datetime.fromtimestamp(ts[t[0]], dt.UTC):%m-%d %H} h{t[3]} g{t[2]:+.0f}" for t in tr))

print("=" * 100)
prim = [(k, v) for k, v in report.items() if k[1] in ("OVL", "OUT")]
print("PRIMARY FAMILY (16 cells) pass check: need ne>=10, gross>=1.5*wall, net>0, CI lo>0, null p<=0.0031")
npass = 0
for (pair, nm, zin), v in prim:
    c = [v["ne"] >= 10, v["gross"] >= 1.5 * v["wall"], v["net"] > 0, v["lo"] > 0, v["p"] <= 0.05 / 16]
    npass += all(c)
    print(f"  {pair} {nm:3s} z{zin}: eps {v['ne']:2d} gross {v['gross']:+7.1f} (hurdle {1.5*v['wall']:.1f}) net {v['net']:+7.1f} lo {v['lo']:+7.1f} p {v['p']:.3f}  checks {c}")
print("cells passing ALL criteria:", npass, "of", len(prim), "(primary family); total counted cells 56")

# ---------------------------------------------------------------- days needed (arithmetic on the cells above, no new cells)
print("=" * 100)
print("DAYS NEEDED for a primary cell to show a true mean gross = 1.5 x wall (net +0.5 x wall) at one-sided 5%, 80% power, using the observed per-episode sd of gross")
for (pair, nm, zin), v in prim:
    if v["ne"] < 2 or v["sd"] != v["sd"]: print(f"  {pair} {nm} z{zin}: n/a (episodes {v['ne']})"); continue
    n = ((1.645 + 0.842) * v["sd"] / (0.5 * v["wall"])) ** 2
    print(f"  {pair} {nm:3s} z{zin}: per-episode sd {v['sd']:6.1f} bps -> {n:5.0f} episodes -> {n/v['rate']:6.0f} eligible days = {n/v['rate']*7/5:6.0f} calendar days ({n/v['rate']*7/5/30:.1f} months); observed gross {v['gross']:+.1f} vs hurdle {1.5*v['wall']:.1f}")

# ---------------------------------------------------------------- EXPLORATORY (not pre-registered; counted: total looks = 56 + 4)
print("=" * 100)
print("EXPLORATORY looks at the one off-pattern cell, PTPD CLEAN_OUT AR(1) (4 extra looks, counted; total cells/looks = 60)")
ts, x, clean, ovl, day, upd, ven = build("PTPD")
masks = step_masks(ts, clean, ovl); mo = masks["OUT"]
f = ar1(x, mo); print(f"  base: n {f['n']} b {f['b']:+.4f} t {f['t']:+.2f} HL {hl(f['b']):.1f} h")
# exact null p with a larger B
dx = np.diff(x); cnt = 0; Bn = 5000
for _ in range(Bn):
    sgn = rng.choice([-1.0, 1.0], size=len(dx)); xs = x[0] + np.r_[0, np.cumsum(sgn * dx)]
    g = ar1(xs, mo); cnt += g["t"] <= f["t"]
print(f"  look 1: wild-bootstrap p with B={Bn}: {cnt/Bn:.4f}  (x24 statistical cells = {min(1,24*cnt/Bn):.3f}; x56 = {min(1,56*cnt/Bn):.3f}; x60 = {min(1,60*cnt/Bn):.3f})")
# halves
stepidx = np.where(mo)[0]; mid = stepidx[len(stepidx) // 2]
for lab, sel in (("first half", stepidx[stepidx < mid]), ("second half", stepidx[stepidx >= mid])):
    m2 = np.zeros_like(mo); m2[sel] = True; g = ar1(x, m2)
    print(f"  look 2 {lab}: n {g['n']} b {g['b']:+.4f} t {g['t']:+.2f} HL {hl(g['b']):.1f} h")
# leave-one-day-out
ts_d = day[1:]; ts_ = []
for d in np.unique(ts_d[mo]):
    m2 = mo & (ts_d != d); g = ar1(x, m2); ts_.append(g["t"])
print(f"  look 3 leave-one-day-out t: min {min(ts_):+.2f} max {max(ts_):+.2f} over {len(ts_)} days")
# mid-range series (H+L)/2 instead of the close (bounce check)
cp = {t: {int(r[0]): r for r in CAND["candles"][t]} for t in PAIRS["PTPD"]}
A_, B_ = PAIRS["PTPD"]
xm = np.array([math.log(((cp[A_][t][2] + cp[A_][t][3]) / 2) / ((cp[B_][t][2] + cp[B_][t][3]) / 2)) for t in ts])
g = ar1(xm, mo); print(f"  look 4 same steps on the (high+low)/2 series: b {g['b']:+.4f} t {g['t']:+.2f} HL {hl(g['b']):.1f} h")

# ---------------------------------------------------------------- EXPLORATORY 2: the same reversion regression with a CAUSAL mean (12 more looks, counted: total looks = 56 + 4 + 12 = 72)
print("=" * 100)
print("EXPLORATORY 2: dx_t = a + b*(x_{t-1} - mu_{t-1}) with mu = trailing-240 clean-point mean (current excluded, min 120); steps as in each series; null p by sign-flip B=500")
for pair in PAIRS:
    ts, x, clean, ovl, day, upd, ven = build(pair)
    masks = step_masks(ts, clean, ovl); cpts = np.where(clean)[0]
    def causal(xv):
        mu, sd_ = zstats(xv, cpts)
        d = xv[:-1] - mu[:-1]
        out = {}
        for k in ("CLEAN", "OVL", "OUT"):
            m = masks[k] & ~np.isnan(d)
            u = d[m]; y = np.diff(xv)[m]; n = len(u)
            if n < 30: out[k] = None; continue
            um, ym = u.mean(), y.mean(); suu = ((u - um) ** 2).sum(); b = ((u - um) * (y - ym)).sum() / suu
            res = y - ym - b * (u - um); se = math.sqrt((res ** 2).sum() / (n - 2) / suu)
            out[k] = (n, b, b / se)
        return out
    obs_ = causal(x); dxx = np.diff(x); nl = {k: [] for k in obs_}
    for _ in range(500):
        sgn = rng.choice([-1.0, 1.0], size=len(dxx)); xs = x[0] + np.r_[0, np.cumsum(sgn * dxx)]
        o = causal(xs)
        for k in o:
            if o[k]: nl[k].append(o[k][2])
    for k, v in obs_.items():
        if not v: print(f"  {pair} {k}: too few"); continue
        print(f"  {pair} {k:5s} n {v[0]:4d} b_causal {v[1]:+.4f} t {v[2]:+.2f} HL {hl(v[1]):7.1f} h  null p {np.mean(np.array(nl[k]) <= v[2]):.3f}")
