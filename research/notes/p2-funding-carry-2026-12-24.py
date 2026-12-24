"""P2 funding carry / leg-basis lead, 2026-12-24.  Run: python3 -I research/notes/p2-funding-carry-2026-12-24.py  (from repo root, read-only).
Pre-registration: research/notes/p2-funding-carry-2026-12-24.prereg.txt (written before the first run). Panel = data/snaps slow-tick frames only (no perp_bars current-slot row in any signal)."""
import sys, os, json, gzip, glob, math, hashlib, datetime as dt
ROOT = os.getcwd()
sys.path.insert(0, ROOT)
import numpy as np
from scipy import stats
import engine.perps as EP

rng = np.random.default_rng(20261224)
CFG = json.load(open("config/fund.json"))["perps"]
PREREG = "research/notes/p2-funding-carry-2026-12-24.prereg.txt"
print("prereg sha256", hashlib.sha256(open(PREREG, "rb").read()).hexdigest())
FILT_BPS = 50.0
COST_WALL = (25.0, 31.0)       # bps per gross notional, earlier notes
FEE_BPS = float(CFG["fees"]["taker_bps"])
T = ["KXBRENTFUTURE", "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE"]
PAIRS = [("KXBRENTFUTURE", "KXWTIFUTURE"), ("KXDIESELFUTURE", "KXWTIFUTURE"), ("KXRBOBFUTURE", "KXWTIFUTURE")]
HS = [1, 3, 6]
HOLDS = [3, 6, 12]
def iso(t): return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%MZ")
def day(t): return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d")

# ---------------- load panel
PANEL = "research/notes/p2-funding-carry-2026-12-24.panel.json.gz"     # snapshot retention is 7 days: a compact copy of the four perps' quotes keeps the run reproducible
TS, Q = [], {k: [] for k in T}
fr_count = {k: 0 for k in T}
keys_seen = set()
if os.path.exists(PANEL):
    P = json.load(gzip.open(PANEL)); TS = P["ts"]; Q = P["q"]; fr_count = P["fr_count"]; keys_seen = set(P["keys_seen"])
else:
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        d = json.load(gzip.open(f))
        TS.append(d["ts"])
        for k in T:
            q = (d.get("perps") or {}).get("P:" + k)
            if q is not None:
                keys_seen |= set(q)
                if "fr" in q: fr_count[k] += 1
            Q[k].append({a: q[a] for a in ("bid", "ask", "ref", "open", "mark", "last") if a in q} if q else None)
    json.dump({"ts": TS, "q": Q, "fr_count": fr_count, "keys_seen": sorted(keys_seen)}, gzip.open(PANEL, "wt"))
TS = np.array(TS); N = len(TS)
print(f"\n=== Q1 observability. frames {N}, {iso(TS[0])} .. {iso(TS[-1])}, snapshot keys per perp quote: {sorted(keys_seen)}")
print("frames carrying an `fr` key per perp:", fr_count, " (the adapter maps funding_rate/predicted/estimated/next_funding_rate if the API sends one; engine/adapters/perps.py:65-68)")

def leg(k, i):
    q = Q[k][i]
    if not q or not q.get("open") or not (q.get("bid") and q.get("ask") and q.get("ref")): return None
    mid = (q["bid"] + q["ask"]) / 2
    if (q["ask"] - q["bid"]) / mid * 1e4 > FILT_BPS: return None
    return q
LV = {k: [leg(k, i) for i in range(N)] for k in T}
def basis(q): return ((q["bid"] + q["ask"]) / 2 - q["ref"]) / q["ref"] * 1e4

# ---------------- Q1 paper funding at engine instants
inst = EP.funding_instants(TS[0] - 1, TS[-1], CFG)
print("engine funding instants inside the panel:", [iso(t) for t in inst])
def rate_at(k, t, tol=2400):
    j = int(np.searchsorted(TS, t))
    if j >= N or TS[j] - t > tol: return None
    q = Q[k][j]
    if not q or not q.get("open") or not (q.get("bid") and q.get("ask") and q.get("ref")): return None
    return EP.funding_rate({"bid": q["bid"], "ask": q["ask"], "ref": q["ref"]}, CFG), basis(q)
PR = {k: {t: rate_at(k, t) for t in inst} for k in T}
print("\nper perp: open frames (any spread) / pair-grade frames; paper-engine instants evaluated open; paper rate range (bps, + longs pay); corr(rate, basis) at instants [tautological]")
for k in T:
    nopen = sum(1 for q in Q[k] if q and q.get("open")); ng = sum(1 for x in LV[k] if x)
    ev = [(t, PR[k][t]) for t in inst if PR[k][t]]
    rates = [v[0] * 1e4 for _, v in ev]; bs = [v[1] for _, v in ev]
    nz = sum(1 for r in rates if r != 0)
    c = np.corrcoef(rates, bs)[0, 1] if len(rates) > 2 and np.std(rates) > 0 else float("nan")
    print(f"  {k:15s} open {nopen:3d} grade {ng:3d} | instants open {len(ev):2d} of {len(inst)} nonzero {nz:2d} | rate min/med/max {min(rates):+.1f}/{np.median(rates):+.1f}/{max(rates):+.1f} | corr {c:+.2f}")
    print("     instants:", ", ".join(f"{iso(t)}:{v[0]*1e4:+.1f}(b{v[1]:+.1f})" for t, v in ev))

# real once-a-day rule (BASISMR-303 as quoted, not re-verified)
REALEV = []
d0 = dt.datetime.fromtimestamp(TS[0], dt.UTC).replace(hour=0, minute=0, second=0, microsecond=0)
for n in range(0, 7):
    t = (d0 + dt.timedelta(days=n, hours=19, minutes=30)).timestamp()
    if t <= TS[-1]: REALEV.append(t)
def real_rate(k, ev):
    idx = [i for i in range(N) if TS[i] > ev - 86400 and TS[i] <= ev and LV[k][i]]
    if len(idx) < 20: return None, len(idx)
    prem = []
    for i in idx:
        q = LV[k][i]
        prem.append((max(0, q["bid"] - q["ref"]) - max(0, q["ref"] - q["ask"])) / q["ref"] * 1e4)
    avg = float(np.mean(prem)); mk = (LV[k][idx[-1]]["bid"] + LV[k][idx[-1]]["ask"]) / 2
    lim = avg / 1e4 * mk
    cap = 0.05 if k in ("KXDIESELFUTURE", "KXRBOBFUTURE") else 0.01
    lim = 0.0 if abs(lim) < 0.0001 else max(-cap, min(cap, lim))
    return lim / mk * 1e4, len(idx)
RR = {k: {ev: real_rate(k, ev) for ev in REALEV} for k in T}
print("\nREAL once-a-day rule proxy (19:30Z window end, touch = upper bound on |premium|; bps/day, + longs pay; windows with <20 grade frames shown as n/a):")
for k in T:
    print(f"  {k:15s}", "  ".join(f"{iso(ev)[:5]}:" + ("n/a(%d)" % RR[k][ev][1] if RR[k][ev][0] is None else "%+.2f(%d)" % RR[k][ev]) for ev in REALEV))
# tape cross-check of the paper-instant rates
tapes = {}
for p in ("research/notes/basismr304_tape_merged.json.gz", None):
    tp = json.load(gzip.open(p)) if p else json.load(open("data/meta/perp_tape.json"))
    for k in T:
        for r in tp.get(k, []):
            tapes.setdefault(k, {})[r[0]] = r
print("\ncross-check: paper rate from the 2-min tape tick at/after each instant vs the snap frame's (bps), instants where both exist and snap book is open:")
diffs = []
for k in T:
    ks = sorted(tapes.get(k, {}))
    for t in inst:
        if PR[k][t] is None: continue
        j = np.searchsorted(ks, t)
        if j >= len(ks) or ks[j] - t > 300: continue
        r = tapes[k][ks[j]]
        if not (r[1] and r[2] and r[4]): continue
        tr = EP.funding_rate({"bid": r[1], "ask": r[2], "ref": r[4]}, CFG) * 1e4
        diffs.append((k, iso(t), tr, PR[k][t][0] * 1e4))
print(f"  n {len(diffs)}; mean |tape - snap| {np.mean([abs(a-b) for _,_,a,b in diffs]):.2f} bps; max {max(abs(a-b) for _,_,a,b in diffs):.2f}; same-sign-or-both-zero {sum(1 for _,_,a,b in diffs if (a==0)==(b==0) and a*b>=0)}/{len(diffs)}")
# bars cross-check
B = json.load(open("data/meta/perp_bars.json"))
bd = []
for k in T:
    bm = {int(r[0]): r for r in B[k]}
    for i in range(N):
        q = LV[k][i]
        r = bm.get(int(TS[i] // 1800 * 1800))
        if q and r and r[2] and r[4]: bd.append(abs(basis(q) - (r[1] - r[2]) / r[2] * 1e4))
print(f"cross-check: |snap basis - perp_bars basis of the same slot| (bars row = end-of-slot quote): n {len(bd)}, median {np.median(bd):.2f} bps, p90 {np.percentile(bd, 90):.2f} bps")

# ---------------- pair panel
def pair_panel(A, B):
    v = [i for i in range(N) if LV[A][i] and LV[B][i]]
    return v
def day_of(i): return day(TS[i])
PP = {}
for A, B in PAIRS:
    v = pair_panel(A, B)
    PP[(A, B)] = v
    days = {}
    for i in v: days[day_of(i)] = days.get(day_of(i), 0) + 1
    g10 = sum(1 for n in days.values() if n >= 10)
    print(f"\npair {A[2:-6]}/{B[2:-6]}: pair-valid frames {len(v)} ({iso(TS[v[0]])}..{iso(TS[v[-1]])}); per-day frames {days}; day clusters >=10 frames: {g10}")

# ---------------- Q2 carry
def hold_target(i, H, valid):
    """AMENDMENT 1: target = the frame 2*H frames ahead (the cadence is 30.6 min, so H hours = 2H frames = H*1.02 h); elapsed must be within +-20 min of H hours and the frame pair-valid.
    (Run 1 used 'nearest frame within +-12 min of t+H h', which dropped most 12 h holds because 24 frames = 12.25 h; see the prereg amendment.)"""
    j = i + int(round(2 * H))
    return j if j < N and abs(TS[j] - TS[i] - H * 3600) <= 1200 and valid[j] else None
def carry_stats(A, B, H, evs, rates):
    valid = np.zeros(N, bool); valid[PP[(A, B)]] = True
    out, nclosed, nhold = [], 0, 0
    for i in PP[(A, B)]:
        j = hold_target(i, H, valid)
        if j is None: continue
        nhold += 1
        s, bad = 0.0, False
        for t in evs:
            if TS[i] < t <= TS[j]:
                ra, rb = rates[A].get(t), rates[B].get(t)
                if ra is None or rb is None: bad = True; break
                s += (ra - rb) * 1e4
        if bad: nclosed += 1; continue
        out.append((TS[i], s))
    return out, nhold, nclosed
paper_rates = {k: {t: (PR[k][t][0] if PR[k][t] else None) for t in inst} for k in T}
real_rates = {k: {ev: (RR[k][ev][0] / 1e4 if RR[k][ev][0] is not None else None) for ev in REALEV} for k in T}
print("\n=== Q2 carry of long-A/short-B per $2,500 per leg; bps of per-leg notional (per gross = half); cost wall 25-31 bps per gross = 50-62 per leg")
print("columns: holds evaluated / dropped for a closed instant | mean, sd, min, max (bps per leg) | share with nonzero charge | best-sign mean |x| per gross | $ per $2,500-per-leg trade (mean, max abs)")
CARRY = {}
for A, B in PAIRS:
    for H in HOLDS:
        for lab, evs, rates in (("paper-engine", inst, paper_rates), ("real-rule  ", REALEV, real_rates)):
            o, nh, nc = carry_stats(A, B, H, evs, rates)
            if not o: print(f"  {A[2:-6]:6s}/{B[2:-6]} H{H:2d}h {lab}: no usable holds ({nh} holds, {nc} dropped)"); continue
            x = np.array([s for _, s in o])
            CARRY[(A, H, lab.strip())] = x
            print(f"  {A[2:-6]:6s}/WTI H{H:2d}h {lab}: {len(x):3d}/{nc:2d} | mean {x.mean():+6.2f} sd {x.std():5.2f} min {x.min():+6.1f} max {x.max():+6.1f} | nonzero {np.mean(x != 0)*100:3.0f}% | best-sign |mean|/gross {abs(x).mean()/2:5.2f} bps | $ mean {x.mean()*0.25:+.3f} max|.| {abs(x).max()*0.25:.2f}")
mx = max((abs(v).max() / 2 for v in CARRY.values()), default=0)
print(f"largest single-hold |net funding| over all pairs/holds/rules: {mx:.2f} bps per gross notional vs wall {COST_WALL[0]}-{COST_WALL[1]}")

# ---------------- Q3 regressions
def ols(X, y):
    XtX = X.T @ X; b = np.linalg.solve(XtX, X.T @ y); e = y - X @ b
    return b, e, np.linalg.inv(XtX)
def se_ols(X, e, inv): n, k = X.shape; return np.sqrt(np.diag(inv) * (e @ e) / (n - k))
def se_nw(X, e, inv, L):
    n = len(e); u = X * e[:, None]; S = u.T @ u
    for l in range(1, L + 1):
        w = 1 - l / (L + 1); G = u[l:].T @ u[:-l]; S += w * (G + G.T)
    return np.sqrt(np.diag(inv @ S @ inv) * n / (n - X.shape[1]) * 1.0)
def se_cl(X, e, inv, cl):
    n, k = X.shape; u = X * e[:, None]; S = np.zeros((k, k)); ids = sorted(set(cl)); G = len(ids)
    for g in ids:
        s = u[np.array(cl) == g].sum(0); S += np.outer(s, s)
    c = G / (G - 1) * (n - 1) / (n - k) if G > 1 else float("nan")
    return np.sqrt(np.diag(inv @ S @ inv) * c), G
def block_boot(x, y, blk=12, reps=2000):
    n = len(y); nb = math.ceil(n / blk); out = np.empty(reps)
    for r in range(reps):
        st = rng.integers(0, max(1, n - blk + 1), nb); idx = np.concatenate([np.arange(s, min(s + blk, n)) for s in st])[:n]
        xx, yy = x[idx], y[idx]
        vx = xx.var()
        out[r] = ((xx - xx.mean()) * (yy - yy.mean())).mean() / vx if vx > 0 else np.nan
    return np.nanpercentile(out, [5, 95])
def zscore(sv, pos):
    w = sv[max(0, pos - 48):pos]
    if len(w) < 24 or w.std() == 0: return None
    return (sv[pos] - w.mean()) / w.std()
def build_obs(A, B, h):
    v = PP[(A, B)]; valid = np.zeros(N, bool); valid[v] = True
    xs = np.array([basis(LV[A][i]) - basis(LV[B][i]) for i in v])
    sv = np.array([math.log((LV[A][i]["bid"] + LV[A][i]["ask"]) / 2) - math.log((LV[B][i]["bid"] + LV[B][i]["ask"]) / 2) for i in v])
    rows = []
    for p, i in enumerate(v):
        j = hold_target(i, h, valid)
        if j is None: continue
        mA = lambda t: (LV[A][t]["bid"] + LV[A][t]["ask"]) / 2
        mB = lambda t: (LV[B][t]["bid"] + LV[B][t]["ask"]) / 2
        y = 1e4 * (math.log(mA(j) / mA(i)) - math.log(mB(j) / mB(i)))
        prev = xs[max(0, p - 48):p]
        x2 = xs[p] - np.median(prev) if len(prev) >= 24 else None
        z = zscore(sv, p)
        rows.append((i, j, xs[p], y, x2, z))
    return rows
print("\n=== Q3 regressions: y (bps per leg, mid-to-mid spread move) on x = basisA - basisB (bps).  b<0 = fade works.")
print("cell: n | G_all/G10 | eff windows | b  t(OLS) t(NW) t(cluster,df=G-1) p_cl | block-boot 90% CI | R2")
RES = {}
for A, B in PAIRS:
    for h in HS:
        rows = build_obs(A, B, h)
        i_ = np.array([r[0] for r in rows]); x = np.array([r[2] for r in rows]); y = np.array([r[3] for r in rows])
        cl = [day(TS[i]) for i in i_]
        span_h = (TS[PP[(A, B)][-1]] - TS[PP[(A, B)][0]]) / 3600
        G10 = sum(1 for g in set(cl) if cl.count(g) >= 10)
        eff = len(PP[(A, B)]) * 0.5 / h
        for var in ("V1", "V2", "V3"):
            if var == "V1": m = np.ones(len(rows), bool); xv = x; Z = None
            elif var == "V2": m = np.array([r[4] is not None for r in rows]); xv = np.array([r[4] if r[4] is not None else 0 for r in rows])
            else: m = np.array([r[5] is not None for r in rows]); xv = x; Z = np.array([r[5] if r[5] is not None else 0 for r in rows])
            if m.sum() < 20: continue
            Xc = [np.ones(m.sum()), xv[m]] + ([Z[m]] if var == "V3" else [])
            X = np.column_stack(Xc); yy = y[m]; cc = [c for c, mm in zip(cl, m) if mm]
            b, e, inv = ols(X, yy); so = se_ols(X, e, inv); sn = se_nw(X, e, inv, 2 * h); sc, G = se_cl(X, e, inv, cc)
            tcl = b[1] / sc[1]; pcl = 2 * (1 - stats.t.cdf(abs(tcl), G - 1)) if G > 1 else float("nan")
            ci = block_boot(xv[m], yy)
            r2 = 1 - (e @ e) / ((yy - yy.mean()) @ (yy - yy.mean()))
            g10 = sum(1 for g in set(cc) if cc.count(g) >= 10)
            RES[(A, h, var)] = dict(b=b[1], tcl=tcl, pcl=pcl, ci=ci, G10=g10, n=int(m.sum()), tnw=b[1] / sn[1])
            extra = f"  c(z)={b[2]:+.1f} t_cl {b[2]/sc[2]:+.2f}" if var == "V3" else ""
            print(f"  {var} {A[2:-6]:6s}/WTI h{h}: n {m.sum():3d} | G {G}/{g10} | eff {eff:5.1f} | b {b[1]:+7.3f} t_ols {b[1]/so[1]:+5.2f} t_nw {b[1]/sn[1]:+5.2f} t_cl {tcl:+6.2f} p {pcl:.3f} | CI [{ci[0]:+.2f}, {ci[1]:+.2f}] | R2 {r2:.3f}{extra}")
prim = [(k, v) for k, v in RES.items() if k[2] == "V1"]
ps = sorted([(v["pcl"], k) for k, v in prim])
print("\nHolm over the 9 primary V1 cells (day-cluster p):")
for rank, (p, k) in enumerate(ps):
    print(f"  {k[0][2:-6]}/WTI h{k[1]}: p {p:.3f} holm-adj {min(1, p*(9-rank)):.3f}  b {RES[k]['b']:+.3f} t_cl {RES[k]['tcl']:+.2f} CI [{RES[k]['ci'][0]:+.2f},{RES[k]['ci'][1]:+.2f}] G10={RES[k]['G10']}")
npass = sum(1 for k, v in prim if v["b"] < 0 and abs(v["tcl"]) >= 2 and v["ci"][1] < 0 and v["G10"] >= 10)
print("primary cells meeting the pre-registered pass rule (b<0, |t_cl|>=2, CI excludes 0, G10>=10):", npass, "of 9")

# ---------------- top decile rule
print("\n=== top-decile rule: |x| >= expanding 90th pct of prior |x|; fade (-sign x); non-overlapping; executable prices; fees 4 x %.0f bps; $ per $2,500 per leg" % FEE_BPS)
print("columns: frames above thr | trades | episodes | days(trade) | gross@mid per gross | net (ex funding) per gross | day-boot 90% CI | win | net incl paper funding | $ per trade")
RULE = {}
for A, B in PAIRS:
    v = PP[(A, B)]; valid = np.zeros(N, bool); valid[v] = True
    xs = {i: basis(LV[A][i]) - basis(LV[B][i]) for i in v}
    for h in HS:
        trades = []; free = -1; above = 0; hist = []
        for p, i in enumerate(v):
            ax = abs(xs[i])
            thr = np.percentile(hist, 90) if len(hist) >= 48 else None
            hist.append(ax)
            if thr is None or ax < thr: continue
            above += 1
            if TS[i] < free: continue
            j = hold_target(i, h, valid)
            if j is None: continue
            d = -1 if xs[i] > 0 else 1                       # +1: long A / short B
            a0, b0, a1, b1 = LV[A][i], LV[B][i], LV[A][j], LV[B][j]
            if d == 1:
                rA = a1["bid"] / a0["ask"] - 1; rB = 1 - b1["ask"] / b0["bid"]
            else:
                rA = 1 - a1["ask"] / a0["bid"]; rB = b1["bid"] / b0["ask"] - 1
            mid = lambda q: (q["bid"] + q["ask"]) / 2
            gm = d * 1e4 * (math.log(mid(a1) / mid(a0)) - math.log(mid(b1) / mid(b0)))
            net_leg = 1e4 * (rA + rB) - 4 * FEE_BPS
            fund = 0.0
            for t in inst:
                if TS[i] < t <= TS[j]:
                    ra, rb = paper_rates[A].get(t), paper_rates[B].get(t)
                    if ra is not None and rb is not None: fund += d * (ra - rb) * 1e4
            trades.append((TS[i], gm / 2, net_leg / 2, (net_leg - fund) / 2))
            free = TS[j]
        if not trades: print(f"  {A[2:-6]:6s}/WTI h{h}: above {above}, 0 trades"); continue
        t_ = np.array([(r[1], r[2], r[3]) for r in trades]); dd = [day(r[0]) for r in trades]
        ep = 1
        for a, b in zip(trades[:-1], trades[1:]):
            if b[0] - a[0] >= 6 * 3600: ep += 1
        days = sorted(set(dd)); boots = []
        if len(days) >= 2:
            for _ in range(4000):
                pick = rng.choice(len(days), len(days)); idx = np.concatenate([[k for k, x in enumerate(dd) if x == days[q]] for q in pick]).astype(int)
                boots.append(t_[idx, 1].mean())
            ci = np.percentile(boots, [5, 95])
        else: ci = (float("nan"), float("nan"))
        RULE[(A, h)] = dict(n=len(trades), ep=ep, days=len(days), net=t_[:, 1].mean(), lo=ci[0])
        print(f"  {A[2:-6]:6s}/WTI h{h}: above {above:3d} | trades {len(trades):2d} | episodes {ep:2d} | days {len(days)} | gross {t_[:,0].mean():+6.1f} | net {t_[:,1].mean():+6.1f} | CI [{ci[0]:+.1f},{ci[1]:+.1f}] | win {np.mean(t_[:,1] > 0):.2f} | net incl fund {t_[:,2].mean():+6.1f} | ${t_[:,1].mean()*2*0.25:+.2f}/trade (sd gross {t_[:,0].std():.1f})")
print("(all per gross notional of $5,000, i.e. bps of per-leg notional / 2; wall 25-31)")

# ---------------- power and re-test date from candles
C = json.load(open("data/cache/perp_candles.json"))["candles"]
def cl(k): return {int(r[0]): r[4] for r in C[k]}
cw = cl("KXWTIFUTURE")
print("\n=== power: hourly candles, sd of the h-hour spread move per GROSS notional (bps), non-overlapping h-hour steps; episodes needed for t=2 on a net +5 bps per gross edge = (2 sd/5)^2")
SD = {}
for A, B in PAIRS:
    ca = cl(A); ts_ = sorted(set(ca) & set(cw))
    for h in HS:
        y = []
        for t in ts_:
            if (t + h * 3600) in ca and (t + h * 3600) in cw and t % (h * 3600) == 0:
                y.append(1e4 * (math.log(ca[t + h * 3600] / ca[t]) - math.log(cw[t + h * 3600] / cw[t])) / 2)
        y = np.array(y); mad = 1.4826 * np.median(abs(y - np.median(y)))
        SD[(A, h)] = y.std()
        print(f"  {A[2:-6]:6s}/WTI h{h}: candles {iso(ts_[0])[:5]}..{iso(ts_[-1])[:5]} steps {len(y)}  sd {y.std():5.1f}  (MAD-sd {mad:5.1f})  episodes needed {(2*y.std()/5)**2:6.0f}")
# re-test date
hol = {dt.date(2026, 12, 25), dt.date(2027, 1, 1), dt.date(2027, 1, 18)}
def bdays_from(d0, n):
    d = d0; c = 0
    while c < n:
        d += dt.timedelta(days=1)
        if d.weekday() < 5 and d not in hol: c += 1
    return d
today = dt.date(2026, 12, 24)
g10_now = min(sum(1 for g in set(day(TS[i]) for i in PP[p]) if sum(1 for i in PP[p] if day(TS[i]) == g) >= 10) for p in PAIRS)
d20 = bdays_from(today, max(0, 20 - g10_now))
print(f"\nday clusters (>=10 pair-valid frames) now, min over pairs: {g10_now}; 20 clusters reached about {d20} (business days, assumed holidays 12-25, 01-01, 01-18; products reopen date unknown)")
for (A, h), r in sorted(RULE.items()):
    rate = r["ep"] / max(1, g10_now)
    need = (2 * SD[(A, h)] / 5) ** 2
    dd = bdays_from(today, math.ceil(max(0, 30 - r["ep"]) / max(rate, 1e-9))) if rate > 0 else None
    dn = bdays_from(today, math.ceil(max(0, need - r["ep"]) / max(rate, 1e-9))) if rate > 0 else None
    print(f"  {A[2:-6]:6s}/WTI h{h}: episodes {r['ep']} in {g10_now} clusters = {rate:.2f}/cluster; 30 episodes at about {dd}; power-need {need:.0f} episodes at about {dn}")

# ---------------- stale-ref indicator
print("\n=== data-field check: share of consecutive open-grade frames (<= 45 min apart) where ref is bit-identical to the previous frame's ref; and where it is identical while mid moved > 1 bp")
for k in T:
    n = same = same_mv = 0
    for i in range(1, N):
        a, b = LV[k][i - 1], LV[k][i]
        if a and b and TS[i] - TS[i - 1] <= 2700:
            n += 1
            if a["ref"] == b["ref"]:
                same += 1
                if abs(math.log(((b["bid"] + b["ask"]) / 2) / ((a["bid"] + a["ask"]) / 2))) * 1e4 > 1: same_mv += 1
    print(f"  {k:15s} pairs {n}  ref unchanged {100*same/n:.1f}%  unchanged while mid moved>1bp {100*same_mv/n:.1f}%")
