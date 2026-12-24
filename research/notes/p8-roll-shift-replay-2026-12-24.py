"""P8 quant 2026-12-24: replay the REAL m5 PerpLadderMaker.roll_shift on recorded WTI frames and score it out of sample.
Read-only (data/snaps, data/meta/rules.json), no network, writes nothing. Run: python3 -I research/notes/p8-roll-shift-replay-2026-12-24.py

Harness: every frame from 2026-12-21 00:00Z in time order where the KXWTIFUTURE perp is open -> a minimal fake ctx
(now = frame ts, memory dict persisted across frames, markets = engine.model.Market objects, the same class the engine
passes) -> the real m5 roll_shift, bot built exactly as the engine does (PerpLadderMaker() -> self.p = Obj(PARAMS)).
S = ref/cs as in fair_inputs.  Per frame two calls are made:
  PRE  = roll_shift with an EMPTY market list: no memory update, returns w(t) x S_hat from frames strictly BEFORE this one
         (cap applied).  This is the look-ahead-free forecast and is what the table scores as predictor B.
  LIVE = roll_shift with the frame's markets: what the bot would apply in that tick.  It folds this frame's own ladder fit
         into the EMA (weight 0.03, or 1.0 on the first accepted obs) before returning, so it is slightly contaminated by
         the target; reported separately (B_live), never used as the headline.
Target b_t = scipy least-squares probit centre (imported from p8-session-basis-log-2026-12-24.py, same-day event, >= 5 rungs,
mid 0.03-0.97) minus S.  Predictors use only fits from frames strictly earlier than t:
  0 = zero; A = median of the fitted bases in [t-24h, t) (needs >= 8); B = PRE.
Error = actual - predicted.  Centre-rung cents = 100 x phi(0) x |err| / s, s = that frame's fitted ladder width.
Diagnostic replica of roll_shift's internal OLS fit (copy of lines 107-131, to compare with scipy and to know which event and
how many rungs it used); a consistency assert checks it accepts exactly when the real function's n obs increments.
"""
import contextlib, copy, datetime as dt, importlib.util, io, math, os, statistics as st, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine.model import Market           # noqa: E402
from engine.sdk import norm_ppf           # noqa: E402

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

m5 = load("strategies/p8_flow/p8_perp_ladder_maker_m5.py", "m5")
with contextlib.redirect_stdout(io.StringIO()):
    bl = load("research/notes/p8-session-basis-log-2026-12-24.py", "bl")      # bl.rows: scipy fits per frame (all series); bl.json/gzip/glob
import glob, gzip, json                   # noqa: E402

U = lambda s: dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
ZT = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")
DAYOF = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%Y-%m-%d")
PHI0 = 1 / math.sqrt(2 * math.pi)
SER, PERP = "KXWTI", "KXWTIFUTURE"
T0 = U("2026-12-21")
bot = m5.PerpLadderMaker()
P = bot.p
E1, E2 = float(P.roll[SER]["e1"]), float(P.roll[SER]["e2"])
wof = lambda t: (t + 30 * 86400.0 - E1) / (E2 - E1)

class Ctx:
    def __init__(self, now, memory, markets):
        self.now, self.memory, self.markets = now, memory, markets

def replica(markets, now, S):
    """Copy of roll_shift's fit block; returns (accepted, c_ols, b, nrungs_used, event, nrungs_in_event_after_filter)."""
    ms = [m for m in markets if m.series == SER and m.yb is not None and m.ya is not None and m.close
          and now < m.close and (m.get("strike") or {}).get("type") == "greater"
          and (m.get("strike") or {}).get("floor") is not None]
    if not ms:
        return (False, None, None, 0, None)
    c0 = min(m.close for m in ms)
    ev = sorted({m.event for m in ms if m.close == c0})
    xs, ys = [], []
    for m in ms:
        if m.close != c0:
            continue
        mid = 0.5 * (m.yb + m.ya)
        if m.ya < m.yb or (m.ya - m.yb) > P.roll_max_spread or not (P.roll_mid_lo <= mid <= P.roll_mid_hi):
            continue
        ys.append(float(m["strike"]["floor"])); xs.append(norm_ppf(1.0 - mid))
    if len(xs) < int(P.roll_min_rungs):
        return (False, None, None, len(xs), ev)
    n = float(len(xs)); mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 1e-9:
        return (False, None, None, len(xs), ev)
    sl = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    c = my - sl * mx; b = c - S
    return (sl > 0 and abs(b) <= 0.05 * S, c, b, len(xs), ev)

# ---------------- scipy fits per WTI frame (independent target)
fit_by_ts = {}
for r in bl.rows:
    if r["s"] == SER and r["ts"] >= T0:
        fit_by_ts.setdefault(r["ts"], []).append(r)
multi = sum(1 for v in fit_by_ts.values() if len(v) > 1)
fit_by_ts = {k: v[0] for k, v in fit_by_ts.items()}

# ---------------- replay
mem = {}
log = []
files = sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz")))
frames_seen = frames_open = 0
for fn in files:
    d = json.load(gzip.open(fn)); ts = float(d["ts"])
    if ts < T0:
        continue
    frames_seen += 1
    q = next((p for p in d["perps"].values() if p["ticker"] == PERP), None)
    if not q or not q.get("open") or not q.get("ref"):
        continue
    frames_open += 1
    S = q["ref"] / (q.get("cs") or 1.0)
    mk = [Market(m) for m in d["markets"]]
    w = wof(ts)
    n0 = mem.get("roll", {}).get(SER, {}).get("n", 0)
    pre = bot.roll_shift(Ctx(ts, mem, []), SER, S)               # forecast from strictly earlier frames only
    rep = replica(mk, ts, S)
    live = bot.roll_shift(Ctx(ts, mem, mk), SER, S)              # what the bot applies this tick (updates memory)
    ms_ = mem["roll"][SER]
    updated = ms_["n"] > n0
    assert updated == (bool(rep[0]) and P.roll_min_w < w < 1.0), (fn, updated, rep)   # replica == real function on every frame (real one only fits when w > roll_min_w)
    fit = fit_by_ts.get(ts)
    log.append(dict(ts=ts, S=S, w=w, pre=pre, live=live, n=ms_["n"], s=ms_["s"], upd=updated, rep=rep, fit=fit,
                    b=(fit["b"] if fit else None), width=(fit["w"] if fit else None), fn=os.path.relpath(fn, ROOT), raw=d["markets"]))
final_mem = copy.deepcopy(mem)

print("p8-roll-shift-replay: real m5 roll_shift, class PerpLadderMaker, params from PARAMS (self.p = Obj(PARAMS))")
print(f"  frames from 12-21 00:00Z: {frames_seen}; with WTI perp open: {frames_open}; with a scipy ladder fit (same-day event, >=5 rungs): "
      f"{sum(1 for r in log if r['fit'])}; frames with >1 fit row: {multi}")
print(f"  e1 {ZT(E1)}Z ({dt.datetime.fromtimestamp(E1, dt.timezone.utc):%Y-%m-%d}), e2 {dt.datetime.fromtimestamp(E2, dt.timezone.utc):%Y-%m-%d}; "
      f"w at first frame {log[0]['w']:.4f}, at last {log[-1]['w']:.4f}; roll_min_w {P.roll_min_w}, roll_min_obs {P.roll_min_obs}, alpha {P.roll_alpha}")

# ---------------- per-frame audit trail
print("\n== per-frame log (PRE = oos forecast, LIVE = shift applied in tick; c_ols/c_scipy = OLS centre inside roll_shift vs scipy centre)")
print("  ts(Z)        S       w      PRE     LIVE   n  s_hat    upd rungs  c_ols-c_scipy  b_scipy  width  ev_used==ev_fit")
for r in log:
    rep, f = r["rep"], r["fit"]
    d_c = (rep[1] - f["c"]) if (rep[1] is not None and f) else float("nan")
    same = "-" if not (rep[4] and f) else ("Y" if f["ev"] in rep[4] else "N")
    print(f"  {ZT(r['ts'])}  {r['S']:7.3f} {r['w']:.4f} {r['pre']:+.4f} {r['live']:+.4f} {r['n']:3d} {r['s']:+7.3f}  {'Y' if r['upd'] else '.'}   {rep[3]:2d}   "
          f"{d_c:+9.4f}   {(r['b'] if r['b'] is not None else float('nan')):+8.4f} {(r['width'] or float('nan')):6.3f}  {same}")

# ---------------- zero counts
print("\n== frames where LIVE roll_shift returned exactly 0.0")
z = [r for r in log if r["live"] == 0.0]
def reason(r):
    if r["w"] <= P.roll_min_w: return "w<=roll_min_w (no fit attempted)"
    if r["n"] < int(P.roll_min_obs): return "w>min_w but n<min_obs (warm-up)"
    return "other (shift exactly 0)"
for k in sorted({reason(r) for r in z}):
    print(f"  {k:40s} {sum(1 for r in z if reason(r) == k)}")
print(f"  total {len(z)} of {len(log)} frames; PRE (oos) exactly 0: {sum(1 for r in log if r['pre'] == 0.0)}")
first_act = next((r for r in log if r["live"] != 0.0), None)
print(f"  first frame with nonzero LIVE shift: {ZT(first_act['ts']) if first_act else 'none'}Z")
print(f"  frames where the fit was rejected/not run while w > roll_min_w: {sum(1 for r in log if r['w'] > P.roll_min_w and not r['upd'])} "
      f"(of {sum(1 for r in log if r['w'] > P.roll_min_w)})")
print(f"  accepted fits (n obs) at end: {final_mem['roll'][SER]['n']}; s_hat {final_mem['roll'][SER]['s']:+.4f}")
dup = [r for r in log if r['rep'][4] and r['fit'] and r['fit']['ev'] not in r['rep'][4]]
print(f"  frames where roll_shift's nearest-close event != the scipy fit's same-day event: {len(dup)}"
      + (" e.g. " + ", ".join(ZT(r['ts']) for r in dup[:6]) if dup else ""))

# ---------------- last frame of each day
print("\n== last open frame of each UTC day (LIVE shift, as the bot would apply at the day's final tick)")
days = sorted({DAYOF(r["ts"]) for r in log})
for dname in days:
    r = [x for x in log if DAYOF(x["ts"]) == dname][-1]
    print(f"  {dname} last frame {ZT(r['ts'])}Z S {r['S']:.3f} w {r['w']:.4f} shift LIVE {r['live']:+.4f} PRE {r['pre']:+.4f} n {r['n']} s_hat {r['s']:+.4f}"
          f"  scipy b {(r['b'] if r['b'] is not None else float('nan')):+.4f}")
print("  daily implied spread, median of scipy b / w over frames with w>0.03:")
for dname in days:
    v = [x["b"] / x["w"] for x in log if DAYOF(x["ts"]) == dname and x["b"] is not None and x["w"] > 0.03]
    if v:
        print(f"    {dname} n {len(v):2d} median {st.median(v):+.3f}  sd {st.pstdev(v):.3f}  min {min(v):+.3f} max {max(v):+.3f}")

# ---------------- out-of-sample score
t_first = log[0]["ts"]
t_score = t_first + 12 * 3600.0
fits = sorted([r for r in log if r["fit"]], key=lambda r: r["ts"])
rows = []
for r in fits:
    if r["ts"] < t_score:
        continue
    prior = [x["b"] for x in fits if r["ts"] - 86400.0 <= x["ts"] < r["ts"]]
    if len(prior) < 8:
        continue
    A = st.median(prior)
    pred = {"0": 0.0, "A": A, "B": r["pre"], "Blive": r["live"]}
    e = {k: r["b"] - v for k, v in pred.items()}
    c = {k: 100 * PHI0 * abs(x) / r["width"] for k, x in e.items()}
    rows.append(dict(ts=r["ts"], day=DAYOF(r["ts"]), e=e, c=c, act=r["pre"] != 0.0, w=r["w"]))

def line(tag, R):
    if not R:
        print(f"  {tag:14s} n 0"); return
    out = f"  {tag:14s} n {len(R):3d}"
    for k, nm in (("0", "zero"), ("A", "trail-24h"), ("B", "roll_shift(oos)"), ("Blive", "roll_shift(live)")):
        me = st.mean(x["e"][k] for x in R); ma = st.mean(abs(x["e"][k]) for x in R); cc = st.mean(x["c"][k] for x in R)
        out += f" | {nm} {me:+.4f} {ma:.4f} {cc:5.2f}c"
    print(out)

print(f"\n== OUT-OF-SAMPLE SCORE: frames with a scipy fit, ts >= first frame + 12 h ({ZT(t_score)}Z), >= 8 earlier fits in 24 h for A")
print("   columns per predictor: mean err (actual - pred) | mean |err| | centre-rung cents.  'live' includes the frame's own fit (3% weight) = NOT look-ahead free")
line("ALL", rows)
for dname in days:
    line(dname, [x for x in rows if x["day"] == dname])
print("  -- only frames where PRE (roll_shift oos) is nonzero, i.e. roll_shift was 'on' (n>=8 accepted fits and w>0.03):")
line("ALL active", [x for x in rows if x["act"]])
for dname in days:
    line(dname + " act", [x for x in rows if x["day"] == dname and x["act"]])
print("  -- 12-22 00:00Z onward only (w>0.03 for the whole sample):")
line("ALL >=12-22", [x for x in rows if x["ts"] >= U("2026-12-22")])
act = [x for x in rows if x["act"]]
def paired(R, a, b, tag):
    if not R: return
    d = [abs(x["e"][a]) - abs(x["e"][b]) for x in R]
    wins = sum(1 for v in d if v > 0)
    sd = st.pstdev(d) if len(d) > 1 else 0.0
    print(f"  paired {tag}: mean(|e_{a}|-|e_{b}|) {st.mean(d):+.4f} naive se {sd / math.sqrt(len(d)):.4f} (frames are autocorrelated: se is optimistic); {b} closer on {wins}/{len(d)}")
print("  paired differences (positive = second predictor better):")
paired(rows, "A", "B", "ALL, A vs B(oos)")
paired(rows, "0", "B", "ALL, zero vs B(oos)")
paired(rows, "0", "A", "ALL, zero vs A")
paired(act, "A", "B", "active, A vs B(oos)")
paired(act, "0", "B", "active, zero vs B(oos)")
paired(act, "0", "A", "active, zero vs A")

# ---------------- OLS vs scipy centre
dd = [r["rep"][1] - r["fit"]["c"] for r in log if r["rep"][1] is not None and r["fit"]]
if dd:
    print(f"\n== roll_shift's OLS centre minus scipy centre, same frame (n {len(dd)}): mean {st.mean(dd):+.4f} median {st.median(dd):+.4f} sd {st.pstdev(dd):.4f} "
          f"|max| {max(abs(x) for x in dd):.4f}")
    dpos = [r["rep"][1] - r["fit"]["c"] for r in log if r["rep"][1] is not None and r["fit"] and r["w"] > 0.03]
    print(f"   (w>0.03 only) n {len(dpos)} mean {st.mean(dpos):+.4f}; implied by /w (x ~{1 / st.mean([r['w'] for r in log if r['w'] > .03]):.0f}) = {st.mean(dpos) / st.mean([r['w'] for r in log if r['w'] > .03]):+.3f} in S_hat units")
rg = [r["rep"][3] for r in log if r["w"] > P.roll_min_w]
print(f"   rungs passing roll_shift's filters (mid 0.10-0.90, spread<=0.05) per frame, w>0.03: min {min(rg)} median {st.median(rg)} max {max(rg)}; "
      f"frames <5: {sum(1 for x in rg if x < 5)} of {len(rg)}")
nfit = [r["fit"] for r in log if r["fit"]]

# ---------------- EMA warm-up
acc = [r for r in log if r["upd"]]
print("\n== EMA warm-up (accepted fits only): the first accepted fit sets s_hat outright; the shift is applied from the 8th")
for r in acc[:10]:
    print(f"   obs {r['n']:3d} {ZT(r['ts'])}Z w {r['w']:.4f} s_hat {r['s']:+.3f} implied b/w this frame {(r['rep'][2] / r['w']):+.3f} LIVE shift {r['live']:+.4f}")
print(f"   first-obs weight left in s_hat after 8 obs: {(1 - P.roll_alpha) ** 7:.2f}; after 48 obs {(1 - P.roll_alpha) ** 47:.2f}; after 150 obs {(1 - P.roll_alpha) ** 149:.2f}")
if acc:
    fo = acc[0]
    print(f"   first accepted fit: implied s {fo['rep'][2] / fo['w']:+.3f} (single frame, w {fo['w']:.4f}); final s_hat {final_mem['roll'][SER]['s']:+.3f}; "
          f"median of daily b/w above for comparison")

# ---------------- forecast + boundaries
print("\n== pure forecast from the FINAL memory state (no new fits; markets=[]; memory deep-copied per call). Not a score.")
Sfin = log[-1]["S"]
print(f"   S used for the cap: last frame S {Sfin:.3f} (cap = roll_max_frac x S = {P.roll_max_frac * Sfin:.3f}); s_hat {final_mem['roll'][SER]['s']:+.4f} n {final_mem['roll'][SER]['n']}")
def fc(t, S=Sfin):
    m2 = copy.deepcopy(final_mem)
    v = bot.roll_shift(Ctx(t, m2, []), SER, S)
    return v, m2["roll"][SER]
for d_ in ("2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"):
    t = U(d_) + 20 * 3600
    v, mm = fc(t)
    print(f"   {d_} 20:00Z w {wof(t):.4f} -> shift {v:+.4f}   (w x s_hat uncapped {wof(t) * final_mem['roll'][SER]['s']:+.4f})")
probe = [("e1 - 1 s (just before CLG27 last trade)", E1 - 1), ("e1 (ctx.now == e1)", E1), ("e1 + 1 d", E1 + 86400.0),
         ("w == 1 exactly (now = e2 - 30 d = e1 + 3 d)", E2 - 30 * 86400.0), ("w == 0 exactly (now = e1 - 30 d)", E1 - 30 * 86400.0),
         ("2027-01-18 00:00Z (Kalshi's WTI ladder rolls Feb->Mar per OVERREACT-812)", U("2027-01-18"))]
for nm, t in probe:
    v, mm = fc(t)
    print(f"   {nm:78s} w {wof(t):+.4f} shift {v:+.4f}  memory after: s {mm['s']:+.3f} n {mm['n']}")
print(f"   w>=1 reachable with now<e1? w>=1 <=> now >= e2-30d = e1+{(E2 - 30 * 86400.0 - E1) / 86400.0:.1f} d, so the 'ctx.now >= e1' test fires first: branch `w >= 1.0` is dead code.")

# ---------------- extra diagnostics
print("\n== last frame of each day that HAS a scipy fit (the day's final open frame is usually post-close / <5 rungs)")
for dname in days:
    R_ = [x for x in log if DAYOF(x["ts"]) == dname and x["b"] is not None]
    if R_:
        r = R_[-1]
        print(f"  {dname} {ZT(r['ts'])}Z w {r['w']:.4f} PRE {r['pre']:+.4f} LIVE {r['live']:+.4f} scipy b {r['b']:+.4f} width {r['width']:.3f}")
print("\n== event roll_shift fits (nearest unexpired close) vs the frame's calendar-date event (what the scipy target uses)")
tag_of = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%y%b%d").upper()
diff = [r for r in log if r["rep"][4] and not any(bl.evdate(e) == tag_of(r["ts"]) for e in r["rep"][4])]
print(f"  frames where the nearest-close event is NOT the frame's own-date event: {len(diff)} of {len(log)}; "
      f"hours (Z) of those frames: {sorted({dt.datetime.fromtimestamp(r['ts'], dt.timezone.utc).hour for r in diff})}")
dacc = [r for r in diff if r["upd"] and r["w"] > P.roll_min_w]
print(f"  of those, accepted by roll_shift (fed the EMA, w>min_w): {len(dacc)}")
for r in dacc[:12]:
    ev = r["rep"][4][0]
    rs = bl.rungs(r["raw"], ev)
    if len(rs) >= 5:
        c, wd, rms = bl.fit(rs)
        print(f"    {ZT(r['ts'])}Z used {ev}: c_ols {r['rep'][1]:.3f} scipy c(own event, same rules) {c:.3f} width {wd:.3f} -> b_ols {r['rep'][2]:+.4f} b_scipy {c - r['S']:+.4f} rungs_ols {r['rep'][3]}")
    else:
        print(f"    {ZT(r['ts'])}Z used {ev}: c_ols {r['rep'][1]:.3f} rungs_ols {r['rep'][3]} (scipy: <5 rungs)")
print("\n== is there an intercept the model omits?  OLS of scipy b on w over all scored-window frames (diagnostic, not used to predict)")
xs_ = [r["w"] for r in log if r["b"] is not None]; ys_ = [r["b"] for r in log if r["b"] is not None]
mx_, my_ = st.mean(xs_), st.mean(ys_); sxx_ = sum((x - mx_) ** 2 for x in xs_)
sl_ = sum((x - mx_) * (y - my_) for x, y in zip(xs_, ys_)) / sxx_; ic_ = my_ - sl_ * mx_
res_ = [y - ic_ - sl_ * x for x, y in zip(xs_, ys_)]; sig_ = math.sqrt(sum(e * e for e in res_) / (len(xs_) - 2))
print(f"  n {len(xs_)}: b = {ic_:+.4f} + {sl_:+.3f} * w   (naive se slope {sig_ / math.sqrt(sxx_):.3f}, se intercept {sig_ * math.sqrt(1 / len(xs_) + mx_ ** 2 / sxx_):.4f}; frames autocorrelated so se optimistic); resid sd {sig_:.4f}")
r0 = [r["b"] for r in log if r["b"] is not None and r["w"] < 0.01]
print(f"  frames with w<0.01 (12-21): n {len(r0)} mean b {st.mean(r0):+.4f} median {st.median(r0):+.4f}  -> a nonzero intercept makes b/w = a/w + S, huge when w is small")
sl0 = sum(x * y for x, y in zip(xs_, ys_)) / sum(x * x for x in xs_)
print(f"  through-origin WLS (weights w^2) S = {sl0:+.3f} (what an efficient version of the EMA's target would estimate over the whole window), EMA s_hat at end {final_mem['roll'][SER]['s']:+.3f}")
for dname in days:
    xx = [r["w"] for r in log if DAYOF(r["ts"]) == dname and r["b"] is not None and r["w"] > 0.03]
    yy = [r["b"] for r in log if DAYOF(r["ts"]) == dname and r["b"] is not None and r["w"] > 0.03]
    if xx:
        print(f"    {dname} n {len(xx)} mean b {st.mean(yy):+.4f} mean w {st.mean(xx):.4f} mean b/w {st.mean([y / x for x, y in zip(xx, yy)]):+.3f}  sum(w b)/sum(w^2) {sum(x * y for x, y in zip(xx, yy)) / sum(x * x for x in xx):+.3f}")
last_fit_ts = max(r["ts"] for r in log if r["b"] is not None)
trail = [r["b"] for r in log if r["b"] is not None and last_fit_ts - 86400.0 <= r["ts"] <= last_fit_ts]
print(f"\n== for contrast: trailing-24h median basis at the last fit ({ZT(last_fit_ts)}Z), n {len(trail)}: {st.median(trail):+.4f}  "
      f"(a trailing-median fair would carry this unchanged into 12-28; roll_shift's 12-28 20:00Z value is printed above)")
print(f"   intercept+slope fit above, evaluated at 12-28 20:00Z: {ic_ + sl_ * wof(U('2026-12-28') + 20 * 3600):+.4f};  through-origin WLS S x w: {sl0 * wof(U('2026-12-28') + 20 * 3600):+.4f}")
