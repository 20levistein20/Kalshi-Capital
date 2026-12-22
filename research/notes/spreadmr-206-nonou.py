"""SPREADMR-206: non-OU relative-value tests on the 11-perp universe (Kalman hedge, rolling-cointegration regime filter,
one-day trend continuation), walk-forward, taker cost from config + tape spreads, episode/day-cluster bootstrap, family-wise
max-T null, Deflated Sharpe, power.  Everything is pre-registered in research/notes/spreadmr-206-prereg.txt (written before any
outcome was computed); the constants below are those of the pre-registration and are NOT tuned.

Run from anywhere:   python3 -I research/notes/spreadmr-206-nonou.py            (observed + family null on the ARCHIVED 2026-12-22 input; add --live for data/)
                     python3 -I research/notes/spreadmr-206-nonou.py --nosim     (observed only)
                     python3 -I research/notes/spreadmr-206-nonou.py --fresh-from 2026-12-22T00:00  (forward test: only trades whose
                         entry fill is at/after that UTC time are scored; decisions still use all earlier rows; no simulation)
Reads research/notes/spreadmr-206-input-20261222.json.gz (default) or data/cache/perp_candles.json + data/meta/perp_tape.json (--live), config/fund.json (read-only).  numpy + stdlib only (scipy not needed)."""
import json, os, sys, math, hashlib, bisect, time, datetime as dt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ARGS = sys.argv[1:]
NOSIM = "--nosim" in ARGS
FRESH = None
if "--fresh-from" in ARGS:
    FRESH = dt.datetime.fromisoformat(ARGS[ARGS.index("--fresh-from") + 1]).replace(tzinfo=dt.UTC).timestamp()
    NOSIM = True
B_SIM = 200
SEED_SIM, SEED_BOOT = 2061, 2062

# ----------------------------------------------------------------------------- pre-registered constants
UNI = ["GOLD", "SILVER", "PLATINUM", "PALLADIUM", "COPPER", "ALUMINUM", "WTI", "BRENT", "HH"]   # orientation: A = earlier name
TK = {"GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP", "PLATINUM": "KXPLATINUMPERP", "PALLADIUM": "KXPALLADIUMPERP",
      "COPPER": "KXCOPPERPERP", "ALUMINUM": "KXALUMINUMPERP", "WTI": "KXWTIFUTURE", "BRENT": "KXBRENTFUTURE",
      "HH": "KXHHGASFUTURE", "RBOB": "KXRBOBFUTURE", "DIESEL": "KXDIESELFUTURE"}
N0 = 96                    # first decision row / Kalman warm-up rows
Z_IN, Z_OUT, Z_STOP, Z_MAX = 2.0, 0.4, 4.5, 5.0
HOLD_H = 24.0              # time stop, hours elapsed
BETA_LO, BETA_HI = 0.2, 5.0
GAP_OK = 7200              # a fill needs the next row within 2 h
M2_W, M2_W_ALT, M2_MINROWS, M2_T = 120, 168, 96, -2.5
M1_RHO_A, M1_RHO_B, M1_FAST = 1.0, 0.10, 3.0
M1_WEEK = 115.0
M1_LAM = 0.5 ** (1.0 / 96.0)
M3_LB, M3_LB_ALT, M3_HOLD, M3_THR = 23, 69, 23, 1.0
MADK = 1.4826
BAD_K, BAD_REV = 8.0, 0.5
DAY = 86400
GROSS_UNIT_NOTE = "all bps below are of GROSS notional (|A leg| + |B leg|); x(1+beta) gives bps of the A leg alone (about x2)"

# ----------------------------------------------------------------------------- data
LIVE = "--live" in ARGS or FRESH is not None
ARCH = os.path.join(HERE, "spreadmr-206-input-20261222.json.gz")
if LIVE or not os.path.exists(ARCH):
    cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))
    tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
    SRC = "LIVE data/cache/perp_candles.json + data/meta/perp_tape.json"
else:
    import gzip
    _a = json.load(gzip.open(ARCH, "rt"))
    cand, tape = _a["candles"], _a["tape"]
    SRC = "ARCHIVED copy research/notes/spreadmr-206-input-20261222.json.gz (verbatim copy of the 2026-12-22 sync; use --live for current data)"
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
TAKER = float(cfg["perps"]["fees"]["taker_bps"])
assert TAKER == 12.0
FEE_RT = 2.0 * TAKER      # entry + exit, per unit of each leg's notional = per unit of gross
FEE_PDF_NOTE = "maker not used: the paper broker is taker-only on perps (engine/broker.py), so the 2 bps maker line is irrelevant here"

PREREG = os.path.join(HERE, "spreadmr-206-prereg.txt")
prereg_sha = hashlib.sha256(open(PREREG, "rb").read()).hexdigest() if os.path.exists(PREREG) else "MISSING"

F = lambda ts: dt.datetime.fromtimestamp(int(ts), dt.UTC).strftime("%a %m-%d %H:%M")
FD = lambda ts: dt.datetime.fromtimestamp(int(ts), dt.UTC).strftime("%m-%d")


def dow_hr(ts):
    d = int(ts) // DAY
    return int((d + 3) % 7), int((int(ts) % DAY) // 3600)      # Mon=0 .. Sun=6, UTC hour


def no_entry(dec):
    d, h = dow_hr(dec)
    return (d == 4 and h >= 16) or d in (5, 6)


def must_flat(dec):
    d, h = dow_hr(dec)
    return (d == 4 and h >= 20) or d in (5, 6)


def leg_series(name):
    rows = cand["candles"][TK[name]]
    ts = np.array([int(r[0]) for r in rows], dtype=np.int64)
    cl = np.array([float(r[4]) for r in rows], dtype=float)
    return ts, cl


BAD = {}


def remove_bad_prints(name):
    ts, cl = leg_series(name)
    r = np.diff(np.log(cl))
    st = np.diff(ts)
    sig = MADK * np.median(np.abs(r[st == 3600] - np.median(r[st == 3600])))
    bad = []
    for k in range(len(r) - 1):
        if st[k] <= GAP_OK and st[k + 1] <= GAP_OK and abs(r[k]) >= BAD_K * sig and r[k + 1] * r[k] < 0 and abs(r[k + 1]) >= BAD_REV * abs(r[k]):
            bad.append(k + 1)          # row k+1 holds the bad close
    keep = np.ones(len(ts), bool)
    keep[bad] = False
    BAD[name] = [(F(ts[k]), round(float(r[k - 1] / sig), 1)) for k in bad]
    return dict(zip(ts[keep].tolist(), cl[keep].tolist())), sig


CL, SIG = {}, {}
for nm in UNI + ["RBOB", "DIESEL"]:
    CL[nm], SIG[nm] = remove_bad_prints(nm)


def weekday_ts(ts):
    return [t for t in ts if dow_hr(t)[0] <= 4]


def grid(names):
    common = sorted(set.intersection(*[set(CL[n]) for n in names]))
    common = weekday_ts(common)
    ts = np.array(common, dtype=np.int64)
    LP = np.log(np.array([[CL[n][t] for t in common] for n in names], dtype=float))
    return ts, LP


# tape-based spreads and mid-ref premia (24 h of 2-minute quotes)
SPR, SPR90, PREM = {}, {}, {}
for nm in UNI + ["RBOB", "DIESEL"]:
    a = np.array([[r[1] or np.nan, r[2] or np.nan, r[4] or np.nan] for r in tape[TK[nm]]], float)
    mid = (a[:, 0] + a[:, 1]) / 2.0
    sp = (a[:, 1] - a[:, 0]) / mid * 1e4
    ok = np.isfinite(sp) & (sp > 0) & (sp < 100)
    SPR[nm] = float(np.median(sp[ok])); SPR90[nm] = float(np.percentile(sp[ok], 90))
    pr = (mid - a[:, 2]) / a[:, 2] * 1e4
    PREM[nm] = float(np.nanmedian(pr[ok]))


def et_offset_h(ts):
    from zoneinfo import ZoneInfo
    d = dt.datetime.fromtimestamp(ts, dt.UTC).astimezone(ZoneInfo("America/New_York"))
    return d.utcoffset().total_seconds() / 3600.0


def funding_instants(t0, t1):
    out, d = [], (int(t0) // DAY) * DAY - DAY
    while d <= t1 + DAY:
        for h in (0, 8, 16):
            t = d + h * 3600 - et_offset_h(d + 43200) * 3600
            if t0 < t <= t1:
                out.append(t)
        d += DAY
    return sorted(set(out))


# ----------------------------------------------------------------------------- signals
def sig_m1(la, lb, rho_scale=1.0):
    """Kalman dynamic hedge: arrays z, beta, c, sd, ok per row (state BEFORE row i's update, i.e. strictly past info)."""
    n = len(la)
    z = np.full(n, np.nan); beta = np.full(n, np.nan); c = np.full(n, np.nan); sd = np.full(n, np.nan)
    lbm = lb[:N0].mean()
    X = np.column_stack([np.ones(N0), lb[:N0] - lbm])
    th = np.linalg.lstsq(X, la[:N0], rcond=None)[0]
    res = la[:N0] - X @ th
    s0 = float(res.std(ddof=2))
    Pm = s0 ** 2 * np.linalg.inv(X.T @ X)
    p00, p01, p11 = float(Pm[0, 0]), float(Pm[0, 1]), float(Pm[1, 1])
    a, b = float(th[0]), float(th[1])
    b0 = max(abs(b), BETA_LO)
    q0 = (rho_scale * M1_RHO_A * s0) ** 2 / M1_WEEK
    q1 = (rho_scale * M1_RHO_B * b0) ** 2 / M1_WEEK
    ve = s0 ** 2
    for i in range(N0, n):
        xb = lb[i] - lbm
        pp00, pp01, pp11 = p00 + q0, p01, p11 + q1
        ph0 = pp00 + pp01 * xb
        ph1 = pp01 + pp11 * xb
        S = ph0 + ph1 * xb + ve
        e = la[i] - (a + b * xb)
        z[i] = e / math.sqrt(S); beta[i] = b; c[i] = a - b * lbm; sd[i] = math.sqrt(S)
        k0, k1 = ph0 / S, ph1 / S
        a += k0 * e; b += k1 * e
        p00 = pp00 - k0 * ph0; p01 = pp01 - k0 * ph1; p11 = pp11 - k1 * ph1
        ve = M1_LAM * ve + (1 - M1_LAM) * e * e
    ok = np.isfinite(z) & (beta >= BETA_LO) & (beta <= BETA_HI)
    return dict(z=z, beta=beta, c=c, sd=sd, ok=ok)


def sig_m2(ts, la, lb, W):
    """Rolling OLS cointegration regime filter on the last W rows (>= M2_MINROWS)."""
    n = len(la)
    z = np.full(n, np.nan); beta = np.full(n, np.nan); c = np.full(n, np.nan); sd = np.full(n, np.nan); tt = np.full(n, np.nan)
    st = np.diff(ts) == 3600
    for i in range(N0 - 1, n):
        lo = max(0, i - W + 1)
        if i - lo + 1 < M2_MINROWS:
            continue
        x_, y_ = lb[lo:i + 1], la[lo:i + 1]
        xm, ym = x_.mean(), y_.mean()
        sxx = ((x_ - xm) ** 2).sum()
        bb = ((x_ - xm) * (y_ - ym)).sum() / sxx
        cc = ym - bb * xm
        r = y_ - bb * x_ - cc
        m = st[lo:i]
        u = r[:-1][m]; d = np.diff(r)[m]
        if len(u) < 60:
            continue
        um, dm = u.mean(), d.mean()
        suu = ((u - um) ** 2).sum()
        b1 = ((u - um) * (d - dm)).sum() / suu
        a1 = dm - b1 * um
        rs = d - a1 - b1 * u
        s2 = (rs ** 2).sum() / (len(u) - 2)
        t = b1 / math.sqrt(s2 / suu) if s2 > 0 else np.nan
        sdr = float(r.std(ddof=2))
        z[i] = r[-1] / sdr; beta[i] = bb; c[i] = cc; sd[i] = sdr; tt[i] = t
    ok = np.isfinite(z) & (tt <= M2_T) & (beta >= BETA_LO) & (beta <= BETA_HI)
    return dict(z=z, beta=beta, c=c, sd=sd, ok=ok)


# ----------------------------------------------------------------------------- trade engines
def cost_bps(sa, sb, beta, stress=False):
    wa, wb = 1.0 / (1.0 + beta), beta / (1.0 + beta)
    return FEE_RT + wa * sa + wb * sb


def fill_idx(ts, i, L):
    """row index where a decision taken at row i is filled with lag L rows, or None if the next row is beyond GAP_OK"""
    if L == 0:
        return i
    j = i + L
    if j >= len(ts) or ts[j] - ts[i] > GAP_OK * L:
        return None
    return j


def run_mr(ts, la, lb, S, sa, sb, L, z_in=Z_IN):
    n = len(ts); pos = None; trades = []; openn = 0; nsig = 0
    for i in range(N0, n):
        dec = ts[i] + 3600
        if pos is None:
            if no_entry(dec) or not S["ok"][i]:
                continue
            z = S["z"][i]
            if not (z_in <= abs(z) < Z_MAX):
                continue
            nsig += 1
            j = fill_idx(ts, i, L)
            if j is None:
                continue
            pos = dict(side=1 if z < 0 else -1, beta=S["beta"][i], c=S["c"][i], sd=S["sd"][i], j=j, z0=z)
            continue
        if i < pos["j"] + 1:
            continue
        zz = (la[i] - pos["beta"] * lb[i] - pos["c"]) / pos["sd"]
        held = (ts[i] - ts[pos["j"]]) / 3600.0
        reason = None
        if pos["side"] * zz >= -Z_OUT:
            reason = "revert"
        elif -pos["side"] * zz >= Z_STOP:
            reason = "stop"
        elif held >= HOLD_H:
            reason = "time"
        elif must_flat(dec) or (i + 1 < n and ts[i + 1] - ts[i] > GAP_OK):
            reason = "flat"
        if reason is None and i == n - 1:
            openn += 1; pos = None
            continue
        if reason:
            k = fill_idx(ts, i, L)
            if k is None:
                k = i
            bt = pos["beta"]
            g = pos["side"] * ((la[k] - la[pos["j"]]) - bt * (lb[k] - lb[pos["j"]])) * 1e4 / (1.0 + bt)
            cs = cost_bps(sa, sb, bt)
            trades.append(dict(ent=int(ts[pos["j"]] + 3600), ext=int(ts[k] + 3600), gross=g, cost=cs, net=g - cs, beta=bt,
                               side=pos["side"], reason=reason, hold=(ts[k] - ts[pos["j"]]) / 3600.0, z0=pos["z0"]))
            pos = None
    return trades, nsig, openn


def run_trend(ts, la, lb, sa, sb, L, lb_rows):
    n = len(ts); r = la - lb
    ch = np.full(n, np.nan)
    ch[lb_rows:] = r[lb_rows:] - r[:-lb_rows]
    trades = []; openn = 0; nsig = 0
    i = N0
    while i < n:
        dec = ts[i] + 3600
        if no_entry(dec) or not np.isfinite(ch[i]):
            i += 1; continue
        hist = ch[lb_rows:i]
        if len(hist) < 40:
            i += 1; continue
        sdc = hist.std(ddof=1)
        if abs(ch[i]) < M3_THR * sdc:
            i += 1; continue
        nsig += 1
        j = fill_idx(ts, i, L)
        if j is None:
            i += 1; continue
        side = 1 if ch[i] > 0 else -1
        end = None
        for q in range(j + 1, n):
            decq = ts[q] + 3600
            if q - i >= M3_HOLD or must_flat(decq) or (q + 1 < n and ts[q + 1] - ts[q] > GAP_OK):
                end = q; reason = "time" if q - i >= M3_HOLD else "flat"; break
        if end is None:
            openn += 1; break
        k = fill_idx(ts, end, L)
        if k is None:
            k = end
        g = side * ((la[k] - la[j]) - (lb[k] - lb[j])) * 1e4 / 2.0
        cs = cost_bps(sa, sb, 1.0)
        trades.append(dict(ent=int(ts[j] + 3600), ext=int(ts[k] + 3600), gross=g, cost=cs, net=g - cs, beta=1.0, side=side,
                           reason=reason, hold=(ts[k] - ts[j]) / 3600.0, z0=ch[i] / sdc))
        i = end + 1
    return trades, nsig, openn


# ----------------------------------------------------------------------------- statistics
def episodes(trs):
    ids, e, last = [], -1, None
    for t in sorted(trs, key=lambda r: r["ent"]):
        if last is None or t["ent"] - last > DAY:
            e += 1
        ids.append(e); last = max(last or 0, t["ext"])
    return ids


def boot(vals, ids, rng, nb=4000):
    vals = np.asarray(vals, float); ids = np.asarray(ids)
    u = sorted(set(ids.tolist()))
    sums = np.array([vals[ids == k].sum() for k in u]); cnt = np.array([(ids == k).sum() for k in u], float)
    pick = rng.integers(0, len(u), (nb, len(u)))
    m = sums[pick].sum(1) / cnt[pick].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)), float(np.percentile(m, 5.0))


def day_ids(trs):
    return [dt.datetime.fromtimestamp(t["ent"], dt.UTC).strftime("%Y%m%d") for t in trs]


def summarize(trs, rng, pooled=False, split=None):
    trs = sorted(trs, key=lambda r: r["ent"])
    if FRESH is not None:
        trs = [t for t in trs if t["ent"] >= FRESH]
    n = len(trs)
    out = dict(n=n, trades=trs)
    if n == 0:
        out.update(ep=0, days=0, mean=np.nan, lb5=np.nan, lo=np.nan, hi=np.nan, dlo=np.nan, dhi=np.nan, gross=np.nan, cost=np.nan,
                   sd=np.nan, tstat=-np.inf, wins=0, h1=np.nan, h2=np.nan, n1=0, n2=0)
        return out
    net = np.array([t["net"] for t in trs]); gr = np.array([t["gross"] for t in trs]); cs = np.array([t["cost"] for t in trs])
    eid = day_ids(trs) if pooled else episodes(trs)
    did = day_ids(trs)
    lo, hi, lb5 = boot(net, eid, rng) if len(set(eid)) > 1 else (np.nan, np.nan, np.nan)
    dlo, dhi, _ = boot(net, did, rng) if len(set(did)) > 1 else (np.nan, np.nan, np.nan)
    ent = np.array([t["ent"] for t in trs])
    h1 = net[ent < split].mean() if split and (ent < split).any() else np.nan
    h2 = net[ent >= split].mean() if split and (ent >= split).any() else np.nan
    sd = float(net.std(ddof=1)) if n > 1 else np.nan
    out.update(ep=len(set(eid)), days=len(set(did)), mean=float(net.mean()), lb5=lb5, lo=lo, hi=hi, dlo=dlo, dhi=dhi, gross=float(gr.mean()),
               cost=float(cs.mean()), sd=sd, tstat=(float(net.mean()) / (sd / math.sqrt(n)) if n >= 5 and sd > 0 else -np.inf),
               wins=int((net > 0).sum()), h1=h1, h2=h2, n1=int((ent < split).sum()) if split else 0, n2=int((ent >= split).sum()) if split else 0)
    return out


def passes(r, pooled=False):
    p1 = r["n"] >= 10 and (r["days"] if pooled else r["ep"]) >= 8
    p2 = r["n"] > 0 and r["mean"] > 0 and np.isfinite(r["lb5"]) and r["lb5"] > 0
    p3 = np.isfinite(r["h1"]) and np.isfinite(r["h2"]) and r["h1"] > 0 and r["h2"] > 0
    return p1, p2, p3


# ----------------------------------------------------------------------------- run one data set through all cells
PAIRS = [(a, b) for ia, a in enumerate(UNI) for b in UNI[ia + 1:]]
METHODS = ["M1", "M2", "M3"]


CALIB = {"M1": [], "M2": []}
COLLECT = [False]


def run_pair(ts, la, lb, a, b, variants):
    """variants: list of (method, tag) -> dict tag -> (trades, nsig, open)"""
    sa, sb = SPR[a], SPR[b]
    out = {}
    cache = {}
    for meth, tag, L in variants:
        if meth == "M1":
            key = ("M1", tag)
            if key not in cache:
                cache[key] = sig_m1(la, lb, rho_scale=M1_FAST if tag == "alt" else 1.0)
            out[(meth, tag, L)] = run_mr(ts, la, lb, cache[key], sa, sb, L)
            if COLLECT[0] and tag == "pri" and L == 1:
                S_ = cache[key]; v = S_["z"][np.isfinite(S_["z"])]
                CALIB["M1"].append((len(v), int(S_["ok"].sum()), float(v.std()), float((np.abs(v) >= Z_IN).mean())))
        elif meth == "M2":
            key = ("M2", tag)
            if key not in cache:
                cache[key] = sig_m2(ts, la, lb, M2_W_ALT if tag == "alt" else M2_W)
            out[(meth, tag, L)] = run_mr(ts, la, lb, cache[key], sa, sb, L)
            if COLLECT[0] and tag == "pri" and L == 1:
                S_ = cache[key]; v = S_["z"][np.isfinite(S_["z"])]; okz = S_["z"][S_["ok"]]
                CALIB["M2"].append((len(v), int(S_["ok"].sum()), float(v.std()) if len(v) else np.nan, float((np.abs(okz) >= Z_IN).mean()) if len(okz) else np.nan))
        else:
            out[(meth, tag, L)] = run_trend(ts, la, lb, sa, sb, L, M3_LB_ALT if tag == "alt" else M3_LB)
    return out


VARIANTS_ALL = [(m, t, L) for m in METHODS for t, L in (("pri", 1), ("alt", 1), ("pri", 0))]
VARIANTS_PRI = [(m, "pri", 1) for m in METHODS]


def run_universe(ts, LP, variants):
    res = {}
    for ia, a in enumerate(UNI):
        for ib in range(ia + 1, len(UNI)):
            b = UNI[ib]
            res[(a, b)] = run_pair(ts, LP[ia], LP[ib], a, b, variants)
    return res


def primary_cell_tstats(res):
    """t-stat of every primary cell (108 pair cells + 3 pooled) for the max-T null"""
    ts_ = []
    for meth in METHODS:
        pool = []
        for pr, d in res.items():
            trs = d[(meth, "pri", 1)][0]
            pool += trs
            ts_.append(_t([t["net"] for t in trs]))
        ts_.append(_t([t["net"] for t in pool]))
    return np.array(ts_)


def pooled_gross(res):
    out = []
    for meth in METHODS:
        g = [t["gross"] for pr, d in res.items() for t in d[(meth, "pri", 1)][0]]
        out.append(np.mean(g) if g else np.nan)
    return np.array(out)


def _t(v):
    v = np.asarray(v, float)
    if len(v) < 5:
        return -np.inf
    s = v.std(ddof=1)
    return float(v.mean() / (s / math.sqrt(len(v)))) if s > 0 else -np.inf


def vr_pairs(LPx, h=M3_LB):
    """variance ratio VR(h) = Var(h-row change) / (h Var(1-row change)) of every pair's log ratio (rows incl. weekend steps)"""
    out = []
    for ia in range(len(UNI)):
        for ib in range(ia + 1, len(UNI)):
            r = LPx[ia] - LPx[ib]
            d1 = np.diff(r); dh = r[h:] - r[:-h]
            out.append(dh.var(ddof=1) / (h * d1.var(ddof=1)))
    return np.array(out)


# ----------------------------------------------------------------------------- Deflated Sharpe
def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p):
    lo, hi = -10.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if norm_cdf(mid) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def daily_series(trs, days):
    d = {k: 0.0 for k in days}
    for t in trs:
        k = dt.datetime.fromtimestamp(t["ext"], dt.UTC).strftime("%Y%m%d")
        if k in d:
            d[k] += t["net"]
    return np.array([d[k] for k in days])


def dsr(series, n_trials, var_sr):
    T = len(series)
    s = series.std(ddof=1)
    if s == 0 or T < 5:
        return np.nan, np.nan, np.nan
    sr = series.mean() / s
    g = 0.5772156649
    sr0 = math.sqrt(var_sr) * ((1 - g) * norm_ppf(1 - 1.0 / n_trials) + g * norm_ppf(1 - 1.0 / (n_trials * math.e)))
    z = (series - series.mean()) / s
    sk = float((z ** 3).mean()); ku = float((z ** 4).mean())
    den = math.sqrt(max(1e-9, 1 - sk * sr + (ku - 1) / 4.0 * sr * sr))
    return sr, sr0, norm_cdf((sr - sr0) * math.sqrt(T - 1) / den)


# =============================================================================== main
def main():
    t_start = time.time()
    print("SPREADMR-206 non-OU relative value on the perp universe   (run %s UTC)" % dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M"))
    print("prereg file sha256 %s  (research/notes/spreadmr-206-prereg.txt)" % prereg_sha)
    print("input: " + SRC)
    print("candle cache fetched %s; tape %s .. %s UTC" % (F(cand["ts"]), F(tape["KXGOLDPERP"][0][0]), F(tape["KXGOLDPERP"][-1][0])))
    if FRESH is not None:
        print("FORWARD-TEST MODE: only trades with entry fill >= %s are scored" % F(FRESH))
    print(GROSS_UNIT_NOTE)
    print("taker fee %.1f bps per fill (config/fund.json); %s" % (TAKER, FEE_PDF_NOTE))
    print()
    print("=" * 110); print("1. DATA"); print("=" * 110)
    for nm in UNI + ["RBOB", "DIESEL"]:
        print("  %-9s rows %3d  hourly MAD-sigma %5.1f bps  bad-print rows removed: %s" % (nm, len(CL[nm]), SIG[nm] * 1e4, BAD[nm] or "none"))
    ts, LP = grid(UNI)
    n = len(ts)
    print("master grid (9 perps, Mon-Fri UTC): %d rows, %s .. %s; first decision row %d = %s" % (n, F(ts[0]), F(ts[-1]), N0, F(ts[N0])))
    split = int((ts[N0] + ts[-1]) // 2)
    ndays = len({dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y%m%d") for t in ts[N0:]})
    eval_days = sorted({dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y%m%d") for t in ts[N0:]})
    print("evaluation window: %d trading days (%s .. %s); half split at %s" % (ndays, eval_days[0], eval_days[-1], F(split)))
    print("  steps of 1 h: %d of %d; gaps > 2 h (weekends): %d" % ((np.diff(ts) == 3600).sum(), n - 1, (np.diff(ts) > GAP_OK).sum()))
    print("tape spreads (full, bps; median / p90) and median mid-ref premium (bps):")
    for nm in UNI + ["RBOB", "DIESEL"]:
        print("  %-9s %5.2f / %5.2f   prem %6.2f" % (nm, SPR[nm], SPR90[nm], PREM[nm]))
    print("round-trip wall per gross notional (24 bps fee + weighted spread), beta 1: min %.1f  max %.1f  (x2 = bps of ONE leg: %.0f-%.0f)" % (
        min(cost_bps(SPR[a], SPR[b], 1.0) for a, b in PAIRS), max(cost_bps(SPR[a], SPR[b], 1.0) for a, b in PAIRS),
        2 * min(cost_bps(SPR[a], SPR[b], 1.0) for a, b in PAIRS), 2 * max(cost_bps(SPR[a], SPR[b], 1.0) for a, b in PAIRS)))
    # funding bound
    print("engine-rule funding rate per 8 h instant (premium beyond the 1 bp deadband, bps): " + ", ".join(
        "%s %.1f" % (nm, (PREM[nm] if abs(PREM[nm]) > 1.0 else 0.0)) for nm in UNI))
    print("  (HH -37 bps is the BASISMR-304 paper-broker artefact; funding is NOT in any P&L below, only in section 6b)")

    rng = np.random.default_rng(SEED_BOOT)

    # ------------------------------------------------------------------------- D1 lead-lag
    print(); print("=" * 110); print("2. DIAGNOSTIC D1: hourly lead-lag  corr(r_A[t], r_B[t+1]) over ordered pairs (master grid, consecutive 1 h steps only)"); print("=" * 110)
    R = np.diff(LP, axis=1); st = np.diff(ts) == 3600
    dates = np.array([dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y%m%d") for t in ts[1:]])

    def d1_stats(R_):
        m = st[:-1] & st[1:]
        X = R_[:, :-1][:, m]; Y = R_[:, 1:][:, m]
        Xz = (X - X.mean(1, keepdims=True)) / X.std(1, keepdims=True); Yz = (Y - Y.mean(1, keepdims=True)) / Y.std(1, keepdims=True)
        C = Xz @ Yz.T / X.shape[1]
        np.fill_diagonal(C, 0.0)
        return C, m

    C_obs, m_obs = d1_stats(R)
    nobs = int(m_obs.sum())
    print("  consecutive-pair observations: %d (se of a null correlation about %.3f)" % (nobs, 1 / math.sqrt(nobs)))
    pairs_ord = [(i, j) for i in range(9) for j in range(9) if i != j]
    order = sorted(pairs_ord, key=lambda p: -abs(C_obs[p]))
    cmax_obs = abs(C_obs[order[0]])
    d1_null = None
    if not NOSIM:
        rs = np.random.default_rng(SEED_SIM + 1)
        d1_null = np.empty(2000)
        for bdx in range(2000):
            eps = rs.choice([-1.0, 1.0], size=R.shape[1])
            Cs, _ = d1_stats(R * eps[None, :])
            d1_null[bdx] = np.abs(Cs).max()
    sdv = R.std(1)
    print("  top 8 ordered pairs by |corr|:   lead -> lag   corr   [family max-|corr| p]   cond. gross of sign(r_lead)*r_lag over |r_lead|>=1sd (bps, day-cluster 95%)   single-leg wall")
    for (i, j) in order[:8]:
        pfam = float((d1_null >= abs(C_obs[i, j])).mean()) if d1_null is not None else float("nan")
        m = m_obs
        xa = R[i, :-1][m]; yb = R[j, 1:][m]; dd = dates[:-1][m]
        sel = np.abs(xa) >= sdv[i]
        if sel.sum() >= 5:
            v = np.sign(xa[sel]) * yb[sel] * 1e4
            lo, hi, _ = boot(v, dd[sel], rng, nb=2000)
            cg = "%6.1f [%6.1f, %6.1f] n %d" % (v.mean(), lo, hi, sel.sum())
        else:
            cg = "n<5"
        wall = FEE_RT + SPR[UNI[j]]
        print("    %-9s -> %-9s %6.3f   [%s]   %s   wall %.1f" % (UNI[i], UNI[j], C_obs[i, j], ("%.3f" % pfam) if d1_null is not None else "n/a", cg, wall))
    print("  max |corr| = %.3f; family-wise p(max|corr| >= observed under the sign-flip null, 2000 draws) = %s" % (
        cmax_obs, ("%.3f" % float((d1_null >= cmax_obs).mean())) if d1_null is not None else "n/a"))
    print("  (the conditional gross uses the full-sample sd for the |r|>=1sd bar: an in-sample diagnostic, not a strategy)")

    # ------------------------------------------------------------------------- primary table
    print(); print("=" * 110); print("3. TRADING CELLS (37 pairs x 3 methods x {primary, alt, L=0}); primary = L 1, pre-registered parameters"); print("=" * 110)
    variants = VARIANTS_PRI if FRESH is not None else VARIANTS_ALL
    t0 = time.time()
    COLLECT[0] = True
    res = run_universe(ts, LP, variants)
    COLLECT[0] = False
    # pair 37
    tsr, LPr = grid(["RBOB", "DIESEL"])
    print("pair #37 RBOB/DIESEL grid: %d rows %s .. %s" % (len(tsr), F(tsr[0]), F(tsr[-1])))
    N0_save = N0
    res37 = run_pair(tsr, LPr[0], LPr[1], "RBOB", "DIESEL", variants)
    print("(observed cells computed in %.0f s)" % (time.time() - t0))
    c1 = np.array(CALIB["M1"]); c2 = np.array(CALIB["M2"])
    print("calibration M1: rows with a z %d/pair on average; sd of z across pairs: mean %.2f (min %.2f, max %.2f); share |z| >= 2: mean %.3f (N(0,1) = 0.046)" % (
        c1[:, 0].mean(), c1[:, 2].mean(), c1[:, 2].min(), c1[:, 2].max(), c1[:, 3].mean()))
    print("calibration M2: rows with a window fit %d/pair, rows passing the AR(1) t <= %.1f filter: %.1f/pair (%.1f%% of rows); sd of z %.2f; share |z| >= 2 among passing rows %.3f" % (
        c2[:, 0].mean(), M2_T, c2[:, 1].mean(), 100 * c2[:, 1].sum() / c2[:, 0].sum(), np.nanmean(c2[:, 2]), np.nanmean(c2[:, 3])))

    cells = {}      # (pair, method, tag, L) -> summary
    for pr, d in res.items():
        for key, (trs, nsig, op) in d.items():
            r = summarize(trs, rng, split=split); r["nsig"] = nsig; r["open"] = op
            cells[(pr, key)] = r
    for key, (trs, nsig, op) in res37.items():
        r = summarize(trs, rng, split=int((tsr[N0] + tsr[-1]) // 2)); r["nsig"] = nsig; r["open"] = op
        cells[(("RBOB", "DIESEL"), key)] = r
    pooled = {}
    for key in variants:
        trs_all = []
        for pr in res:
            trs_all += res[pr][key][0]
        r = summarize(trs_all, rng, pooled=True, split=split)
        r["nsig"] = sum(res[pr][key][1] for pr in res); r["open"] = sum(res[pr][key][2] for pr in res)
        pooled[key] = r

    def line(tag, r, pooled_=False):
        p1, p2, p3 = passes(r, pooled_)
        if r["n"] == 0:
            return "  %-26s n  0  (signals %3d, open %d)" % (tag, r.get("nsig", 0), r.get("open", 0))
        return "  %-26s n %3d ep %2d  gross %6.1f cost %5.1f NET %7.1f  CI95[%7.1f,%7.1f] LB5 %7.1f dayCI[%7.1f,%7.1f]  wins %2d/%-2d H1 %7.1f(n%d) H2 %7.1f(n%d)  P1%s P2%s P3%s" % (
            tag, r["n"], r["days"] if pooled_ else r["ep"], r["gross"], r["cost"], r["mean"], r["lo"], r["hi"], r["lb5"], r["dlo"], r["dhi"],
            r["wins"], r["n"], r["h1"] if np.isfinite(r["h1"]) else float("nan"), r["n1"], r["h2"] if np.isfinite(r["h2"]) else float("nan"), r["n2"],
            "Y" if p1 else "n", "Y" if p2 else "n", "Y" if p3 else "n")

    for meth in METHODS:
        print("\n--- %s primary (L=1)   [n = closed round trips; ep = independent episodes (>24 h apart); bps of gross notional]" % meth)
        for pr in PAIRS:
            r = cells[(pr, (meth, "pri", 1))]
            print(line("%s/%s" % pr, r))
        print(line("POOLED 36 pairs (clusters=days)", pooled[(meth, "pri", 1)], True))
        print(line("RBOB/DIESEL (#37, 7 days)", cells[(("RBOB", "DIESEL"), (meth, "pri", 1))]))
        tot_sig = sum(cells[(pr, (meth, "pri", 1))]["nsig"] for pr in PAIRS)
        print("  entry signals fired across the 36 pairs: %d; closed trades %d; open at the end %d" % (
            tot_sig, sum(cells[(pr, (meth, "pri", 1))]["n"] for pr in PAIRS), sum(cells[(pr, (meth, "pri", 1))]["open"] for pr in PAIRS)))

    # ------------------------------------------------------------------------- sensitivities
    if FRESH is None:
        print(); print("=" * 110); print("4. SENSITIVITIES (alt parameter, L=0) pooled over the 36 pairs, and the best pair cell of each"); print("=" * 110)
        for meth in METHODS:
            for tag, L, name in (("alt", 1, {"M1": "fast Kalman x3", "M2": "window 168", "M3": "lookback 69"}[meth]), ("pri", 0, "fill lag 0 (optimistic)")):
                print(line("%s %-22s POOLED" % (meth, name), pooled[(meth, tag, L)], True))
                pc = [(pr, cells[(pr, (meth, tag, L))]) for pr in PAIRS if cells[(pr, (meth, tag, L))]["n"] >= 5]
                if pc:
                    pr, r = max(pc, key=lambda x: x[1]["mean"])
                    print(line("   best mean n>=5: %s/%s" % pr, r))
        print("  stress: all pooled primary cells re-costed at the tape p90 spread:")
        for meth in METHODS:
            trs_all = []
            for pr in PAIRS:
                a, b = pr
                for t in res[pr][(meth, "pri", 1)][0]:
                    d = dict(t); d["cost"] = cost_bps(SPR90[a], SPR90[b], t["beta"]); d["net"] = t["gross"] - d["cost"]; trs_all.append(d)
            r = summarize(trs_all, rng, pooled=True, split=split)
            print(line("%s primary @p90 spread" % meth, r, True))

    # ------------------------------------------------------------------------- family-wise null
    prim_names = []
    for meth in METHODS:
        for pr in PAIRS:
            prim_names.append("%s %s/%s" % (meth, pr[0], pr[1]))
        prim_names.append("%s POOLED" % meth)
    t_obs = primary_cell_tstats(res)
    finite = np.isfinite(t_obs)
    print(); print("=" * 110); print("5. FAMILY-WISE (max-T) NULL over the 111 primary cells, common-sign wild bootstrap of the nine perps' row returns"); print("=" * 110)
    print("  cells with n >= 5 (t defined): %d of 111; observed max t = %.2f (%s)" % (finite.sum(), t_obs[finite].max() if finite.any() else float("nan"),
          prim_names[int(np.argmax(np.where(finite, t_obs, -np.inf)))] if finite.any() else "-"))
    null_max = None; null_vr = None
    if not NOSIM:
        rs = np.random.default_rng(SEED_SIM)
        null_max = np.empty(B_SIM); null_cnt = np.empty(B_SIM); null_vr = np.empty(B_SIM); null_pg = np.empty((B_SIM, 3)); null_np = np.empty((B_SIM, 3))
        dR = np.diff(LP, axis=1)
        tS = time.time()
        for bdx in range(B_SIM):
            eps = rs.choice([-1.0, 1.0], size=dR.shape[1])
            LPs = np.concatenate([LP[:, :1], LP[:, :1] + np.cumsum(dR * eps[None, :], axis=1)], axis=1)
            rs_ = run_universe(ts, LPs, VARIANTS_PRI)
            tt = primary_cell_tstats(rs_)
            fin = np.isfinite(tt)
            null_max[bdx] = tt[fin].max() if fin.any() else -np.inf
            null_cnt[bdx] = fin.sum()
            null_vr[bdx] = vr_pairs(LPs).mean()
            null_pg[bdx] = pooled_gross(rs_)
            null_np[bdx] = [sum(len(d[(m_, "pri", 1)][0]) for d in rs_.values()) for m_ in METHODS]
            if bdx % 20 == 0:
                print("    sim %d/%d (%.0f s)" % (bdx, B_SIM, time.time() - tS), flush=True)
        print("  null: %d draws; cells with n>=5 per draw mean %.1f; null max-t: mean %.2f, 50%% %.2f, 90%% %.2f, 95%% %.2f, 99%% %.2f" % (
            B_SIM, null_cnt.mean(), np.mean(null_max[np.isfinite(null_max)]), *np.percentile(null_max, [50, 90, 95, 99])))
        top = np.argsort(-np.where(finite, t_obs, -np.inf))[:8]
        print("  top observed cells by t and their FWER-adjusted p (P[null max >= t]), +1 smoothing:")
        for k in top:
            if not finite[k]:
                continue
            print("    %-22s t %6.2f   p_fwer %.3f   (raw one-sided normal p %.4f; Bonferroni x111 = %.3f)" % (
                prim_names[k], t_obs[k], (1 + (null_max >= t_obs[k]).sum()) / (B_SIM + 1), 1 - norm_cdf(t_obs[k]), min(1.0, 111 * (1 - norm_cdf(t_obs[k])))))
        print("  null percentile of the observed pooled cells' t: " + ", ".join(
            "%s t %.2f -> p_fwer %.3f" % (m, t_obs[(i + 1) * 37 - 1], (1 + (null_max >= t_obs[(i + 1) * 37 - 1]).sum()) / (B_SIM + 1)) for i, m in enumerate(METHODS)))

    if null_max is not None:
        og = pooled_gross(res)
        print("  pooled GROSS mean per trade (before costs) against the same null (two-sided; the null mean is about 0 because a sign-flipped path has no continuation or reversal):")
        for i, m_ in enumerate(METHODS):
            col = null_pg[:, i]
            pl = (1 + (col <= og[i]).sum()) / (B_SIM + 1); ph = (1 + (col >= og[i]).sum()) / (B_SIM + 1)
            print("    %s observed %7.1f bps (n %d)  null mean %6.1f sd %5.1f (n per draw %.0f)  P(null <= obs) %.3f  P(null >= obs) %.3f  two-sided p %.3f" % (
                m_, og[i], sum(len(d[(m_, 'pri', 1)][0]) for d in res.values()), np.nanmean(col), np.nanstd(col), null_np[:, i].mean(), pl, ph, min(1.0, 2 * min(pl, ph))))

    # ------------------------------------------------------------------------- Deflated Sharpe
    if FRESH is None:
        print(); print("=" * 110); print("6. DEFLATED SHARPE (N = 342 cells), daily net P&L of the evaluation window, five best cells by LB5 among n >= 5"); print("=" * 110)
        allr = []
        for (pr, key), r in cells.items():
            if r["n"] >= 5 and np.isfinite(r["lb5"]):
                allr.append((r["lb5"], pr, key, r))
        allr.sort(key=lambda x: -x[0])
        srs = []
        for (pr, key), r in cells.items():
            if r["n"] >= 3:
                ser = daily_series(r["trades"], eval_days)
                if ser.std() > 0:
                    srs.append(ser.mean() / ser.std(ddof=1))
        var_sr = float(np.var(srs, ddof=1)) if len(srs) > 2 else 0.0
        print("  cross-cell variance of daily Sharpe ratios (%d cells with n>=3): %.4f; T = %d days" % (len(srs), var_sr, len(eval_days)))
        for lb5, pr, key, r in allr[:5]:
            ser = daily_series(r["trades"], eval_days)
            sr, sr0, p = dsr(ser, 342, var_sr)
            print("    %s/%s %s  n %d LB5 %.1f mean %.1f   daily SR %.3f  SR0(N=342) %.3f  DSR prob %.3f" % (pr[0], pr[1], key, r["n"], lb5, r["mean"], sr, sr0, p))
        for meth in METHODS:
            r = pooled[(meth, "pri", 1)]
            ser = daily_series(r["trades"], eval_days)
            sr, sr0, p = dsr(ser, 342, var_sr)
            print("    POOLED %s  n %d mean %.1f  daily SR %.3f  SR0 %.3f  DSR prob %.3f" % (meth, r["n"], r["mean"], sr, sr0, p))

    # ------------------------------------------------------------------------- verdict, funding, power
    print(); print("=" * 110); print("7. PRE-REGISTERED VERDICT, funding bound and power"); print("=" * 110)
    passers, leads, unpowered = [], [], []
    for meth in METHODS:
        for pr in PAIRS:
            r = cells[(pr, (meth, "pri", 1))]
            p1, p2, p3 = passes(r)
            if p1 and p2 and p3:
                leads.append((meth, pr, r))
            elif r["n"] > 0 and r["mean"] > 0 and not p1:
                unpowered.append((meth, pr, r))
        r = pooled[(meth, "pri", 1)]
        p1, p2, p3 = passes(r, True)
        if p1 and p2 and p3:
            leads.append((meth, ("POOLED", ""), r))
    print("  cells meeting P1+P2+P3 (raw, before the multiplicity gate P4): %d" % len(leads))
    for meth, pr, r in leads:
        print("    %s %s/%s n %d ep/days %d mean %.1f LB5 %.1f" % (meth, pr[0], pr[1], r["n"], r["days"] if pr[0] == "POOLED" else r["ep"], r["mean"], r["lb5"]))
    pos = [(meth, pr, r) for meth in METHODS for pr in PAIRS for r in [cells[(pr, (meth, "pri", 1))]] if r["n"] > 0 and r["mean"] > 0]
    print("  primary pair cells with a positive mean net but fewer than 10 trades or 8 episodes (UNPOWERED, cannot pass): %d of 108" % len(unpowered))
    for meth, pr, r in sorted(unpowered, key=lambda x: -x[2]["mean"])[:6]:
        print("    %s %s/%s n %d ep %d mean %.1f (LB5 %s)" % (meth, pr[0], pr[1], r["n"], r["ep"], r["mean"], "%.1f" % r["lb5"] if np.isfinite(r["lb5"]) else "n/a"))
    print("  primary pair cells with a positive mean net at all (any n): %d of 108; with LB5 > 0 (any n): %d" % (
        len(pos), sum(1 for m_, p_, r in pos if np.isfinite(r["lb5"]) and r["lb5"] > 0)))
    # funding bound for the best cells
    insts = funding_instants(ts[0], ts[-1] + 7 * DAY)
    def fund_bps(t, pr):
        a, b = pr
        bt = t["beta"]; wa, wb = 1 / (1 + bt), bt / (1 + bt)
        ra = PREM[a] if abs(PREM[a]) > 1.0 else 0.0
        rb = PREM[b] if abs(PREM[b]) > 1.0 else 0.0
        k = bisect.bisect_right(insts, t["ext"]) - bisect.bisect_right(insts, t["ent"])
        return k * t["side"] * (wa * ra - wb * rb)
    print("  funding (engine rule, tape median premia, signed by the actual position) for the five best pair cells by mean net with n >= 8:")
    cand_c = [(r["mean"], pr, key, r) for (pr, key), r in cells.items() if key[1] == "pri" and key[2] == 1 and r["n"] >= 8 and len(pr) == 2 and pr in PAIRS]
    for mean, pr, key, r in sorted(cand_c, key=lambda x: -x[0])[:5]:
        fb = np.mean([fund_bps(t, pr) for t in r["trades"]])
        print("    %s %s/%s n %d net %.1f  mean funding cost %.2f bps  -> %.1f" % (key[0], pr[0], pr[1], r["n"], mean, fb, mean - fb))

    # ------------------------------------------------------------------------- audit of the best cells' trades
    if FRESH is None:
        print(); print("  7b. AUDIT: trade lists of the five primary pair cells with the highest LB5 (n >= 5); gross recomputed from raw candle closes by a separate code path")
        bestc = sorted([(r["lb5"], pr, key, r) for (pr, key), r in cells.items() if key[1] == "pri" and key[2] == 1 and r["n"] >= 5 and len(pr) == 2
                        and pr in PAIRS and np.isfinite(r["lb5"])], key=lambda x: -x[0])[:5]
        maxdiff = 0.0
        for lb5, pr, key, r in bestc:
            a, b = pr
            print("    %s %s/%s  n %d  LB5 %.1f  mean %.1f" % (key[0], a, b, r["n"], lb5, r["mean"]))
            for t in r["trades"]:
                tn, tx = t["ent"] - 3600, t["ext"] - 3600
                ga = (math.log(CL[a][tx]) - math.log(CL[a][tn])); gb = (math.log(CL[b][tx]) - math.log(CL[b][tn]))
                g2 = t["side"] * (ga - t["beta"] * gb) * 1e4 / (1 + t["beta"])
                maxdiff = max(maxdiff, abs(g2 - t["gross"]))
                print("       %s -> %s %+d beta %.2f z0 %+.2f hold %4.1f h %-6s gross %7.1f cost %5.1f net %7.1f" % (
                    F(t["ent"]), F(t["ext"]), t["side"], t["beta"], t["z0"], t["hold"], t["reason"], t["gross"], t["cost"], t["net"]))
        print("    max |gross(engine) - gross(recomputed from raw closes)| over the listed trades: %.2e bps" % maxdiff)
    # power
    print("  POWER (one-sided 5%%, 80%% power, true net edge +20 bps per round trip; sd from the observed net per trade):")
    for meth in METHODS:
        r = pooled[(meth, "pri", 1)]
        if r["n"] > 2:
            nreq = ((1.645 + 0.8416) * r["sd"] / 20.0) ** 2
            rate = r["n"] / max(1, ndays)
            mde = (1.645 + 0.8416) * r["sd"] / math.sqrt(max(1, r["days"]))
            print("    POOLED %s: n %d over %d days (%.2f trades/day), %d day-clusters, per-trade sd %.0f bps -> need %.0f trades = %.0f trading days at this rate; "
                  "MDE at %d clusters = %.0f bps" % (meth, r["n"], ndays, rate, r["days"], r["sd"], nreq, nreq / max(rate, 1e-9), r["days"], mde))
    pc = [(meth, pr, cells[(pr, (meth, "pri", 1))]) for meth in METHODS for pr in PAIRS if cells[(pr, (meth, "pri", 1))]["n"] >= 5]
    if pc:
        meth, pr, r = max(pc, key=lambda x: x[2]["n"])
        nreq = ((1.645 + 0.8416) * r["sd"] / 20.0) ** 2
        rate = r["n"] / max(1, ndays)
        print("    busiest single pair cell %s %s/%s: n %d, sd %.0f bps, %.2f trades/day -> %.0f trades = %.0f trading days (%.1f years) for one pair" % (
            meth, pr[0], pr[1], r["n"], r["sd"], rate, nreq, nreq / rate, nreq / rate / 252))

    # ------------------------------------------------------------------------- post-hoc exploration (flagged)
    if FRESH is None:
        print(); print("=" * 110)
        print("8. POST-HOC EXPLORATION (NOT pre-registered; written after section 3 was seen; every look below is an extra look and is counted as such)")
        print("=" * 110)
        trsM3 = [dict(t, pair=pr) for pr in PAIRS for t in res[pr][("M3", "pri", 1)][0]]
        fade = [dict(t, net=-t["gross"] - t["cost"], gross=-t["gross"]) for t in trsM3]
        rf = summarize(fade, np.random.default_rng(SEED_BOOT + 5), pooled=True, split=split)
        print("  8a. M3 with the sign flipped (FADE the trailing one-day ratio move >= 1 sd, hold one day), pooled 36 pairs, same costs:")
        print(line("FADE pooled", rf, True))
        days = sorted({dt.datetime.fromtimestamp(t["ent"], dt.UTC).strftime("%m-%d") for t in fade})
        byday = {d: [t["net"] for t in fade if dt.datetime.fromtimestamp(t["ent"], dt.UTC).strftime("%m-%d") == d] for d in days}
        print("      per entry day: n, mean fade net (bps of gross):  " + "  ".join("%s %d %+.0f" % (d, len(v), np.mean(v)) for d, v in byday.items()))
        dm = np.array([np.mean(v) for v in byday.values()]); dn = np.array([len(v) for v in byday.values()])
        jk = [np.sum(dm[np.arange(len(dm)) != k] * dn[np.arange(len(dn)) != k]) / dn[np.arange(len(dn)) != k].sum() for k in range(len(dm))]
        print("      leave-one-day-out mean fade net: min %.1f  max %.1f; equal-weight mean of the %d day means %.1f (sd %.1f -> se %.1f); days with positive mean %d of %d" % (
            min(jk), max(jk), len(dm), dm.mean(), dm.std(ddof=1), dm.std(ddof=1) / math.sqrt(len(dm)), (dm > 0).sum(), len(dm)))
        metals = {"GOLD", "SILVER", "PLATINUM", "PALLADIUM", "COPPER", "ALUMINUM"}
        grp = lambda p: "metal-metal" if p[0] in metals and p[1] in metals else ("energy-energy" if p[0] not in metals and p[1] not in metals else "energy-metal")
        for g in ("metal-metal", "energy-metal", "energy-energy"):
            sub = [t for t in fade if grp(t["pair"]) == g]
            if sub:
                print(line("FADE %s" % g, summarize(sub, np.random.default_rng(SEED_BOOT + 6), pooled=True, split=split), True))
        print("  8b. variance ratio VR(23 rows) of the 36 log ratios (1.0 = random walk, < 1 = reversal) on the whole master grid:")
        vrs = vr_pairs(LP)
        order_v = np.argsort(vrs)
        pr_list = PAIRS
        print("      mean VR %.3f, median %.3f, pairs with VR < 1: %d of 36; lowest: %s; highest: %s" % (
            vrs.mean(), np.median(vrs), (vrs < 1).sum(), ", ".join("%s/%s %.2f" % (pr_list[k][0], pr_list[k][1], vrs[k]) for k in order_v[:4]),
            ", ".join("%s/%s %.2f" % (pr_list[k][0], pr_list[k][1], vrs[k]) for k in order_v[-3:])))
        if null_vr is not None:
            print("      sign-flip null of the cross-pair mean VR (%d draws): mean %.3f, 5%% %.3f, 1%% %.3f; P(null mean <= observed) = %.3f" % (
                B_SIM, null_vr.mean(), np.percentile(null_vr, 5), np.percentile(null_vr, 1), (1 + (null_vr <= vrs.mean()).sum()) / (B_SIM + 1)))
            print("      (caution: the sign-flip null removes all serial dependence INCLUDING volatility clustering across days, which biases VR near 1; "
                  "an honest p is larger)")
        print("  8c. looks taken in this section: FADE pooled (1), 3 groups (3), per-day/jackknife (2), VR (1) = 7 extra looks on top of N = 342.")

    print("\n(total run %.0f s)" % (time.time() - t_start))


main()
