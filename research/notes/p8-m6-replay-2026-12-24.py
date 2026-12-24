"""P8 quant 2026-12-24: replay the REAL m6 PerpLadderMaker (fair_inputs + roll_shift) on recorded KXWTI ladder frames, score out of sample.
Adapted from p8-roll-shift-replay-2026-12-24.py (m5).  Read-only (data/snaps), no network, writes nothing.  Run: python3 -I research/notes/p8-m6-replay-2026-12-24.py
No parameter is changed or tuned: the bot is PerpLadderMaker() from strategies/p8_flow/p8_perp_ladder_maker_m6.py, self.p = Obj(PARAMS).

Per frame (every frame from 2026-12-21 00:00Z in time order where the KXWTIFUTURE perp is open, with a ref):
  PRE  = bot.roll_shift(Ctx(now, memory, []), ser, S): EMPTY market list -> no memory update; w(t) x median(kept fits) from strictly EARLIER frames.
         Predictor B.  Look-ahead free.  (raw roll_shift value: the 1.2% index cap only, NOT the sigma cap.)
  LIVE = bot.fair_inputs(Ctx(now, memory, markets), ser, perp) -> (S0 + shift, vol): what the bot applies in that tick.  It calls roll_shift with
         the frame's markets, so this frame's own fit may enter the kept-fit list first (contaminated by the target; side column only).
  fair_inputs' internal roll_shift call is wrapped to record RAW (before the sigma cap) so cap binding is counted from the real code path.
Fake ctx for fair_inputs: now, memory, markets (engine.model.Market objects), perp(ticker) -> {open, ref, cs} from the frame, perp_mid(), and
  perp_hist() -> [] (empty hourly history).  CONSEQUENCE: fewer than 24 hourly steps -> v None -> vol = the prior 0.34 for KXWTI (no realised-vol blend).
  The real vol blend would be 0.5*0.34 + 0.5*realised, floored at 0.75x prior = 0.255, capped 0.68; the sigma cap scales linearly with vol.
Target b_t = scipy least-squares probit centre (imported from p8-session-basis-log-2026-12-24.py: same-day event, >= 5 rungs, mid 0.03-0.97) - S.
  0 = zero; A = median of fitted bases in [t-24h, t) (needs >= 8); B = PRE.  Error = actual - predicted; centre-rung cents = 100 phi(0) |err| / width.
"""
import contextlib, copy, datetime as dt, importlib.util, io, math, os, statistics as st, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine.model import Market           # noqa: E402
from engine.sdk import norm_ppf, YEAR_S   # noqa: E402

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

m6 = load("strategies/p8_flow/p8_perp_ladder_maker_m6.py", "m6")
with contextlib.redirect_stdout(io.StringIO()):
    bl = load("research/notes/p8-session-basis-log-2026-12-24.py", "bl")
import glob, gzip, json                   # noqa: E402

U = lambda s: dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
ZT = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")
DAYOF = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%Y-%m-%d")
PHI0 = 1 / math.sqrt(2 * math.pi)
SER, PERP = "KXWTI", "KXWTIFUTURE"
T0 = U("2026-12-21")
bot = m6.PerpLadderMaker()
P = bot.p
E1, E2 = float(P.roll[SER]["e1"]), float(P.roll[SER]["e2"])
wof = lambda t: (t + 30 * 86400.0 - E1) / (E2 - E1)

# wrap roll_shift so the raw (pre sigma-cap) value of the call made inside fair_inputs is recorded
_real_roll = bot.roll_shift
_rec = []
def _wrapped(ctx, ser, S):
    v = _real_roll(ctx, ser, S)
    _rec.append(v)
    return v
bot.roll_shift = _wrapped

class Ctx:
    def __init__(self, now, memory, markets, perp_q=None):
        self.now, self.memory, self.markets, self._q = now, memory, markets, perp_q
    def perp(self, ticker):
        return self._q
    def perp_mid(self, ticker, und=False):
        q = self._q
        if not q: return None
        b, a = q.get("bid"), q.get("ask")
        m = (b + a) / 2.0 if (b and a) else (q.get("mark") or q.get("last"))
        if m is None: return None
        return m / (q.get("cs") or 1.0) if und else m
    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False):
        return []                                  # empty hourly history -> vol falls back to the prior

fit_by_ts = {}
for r in bl.rows:
    if r["s"] == SER and r["ts"] >= T0:
        fit_by_ts.setdefault(r["ts"], []).append(r)
fit_by_ts = {k: v[0] for k, v in fit_by_ts.items()}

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
    nk0 = mem.get("roll", {}).get(SER, {}).get("n", 0)
    _rec.clear()
    pre = _real_roll(Ctx(ts, mem, [], q), SER, S)               # forecast from strictly earlier frames only (no memory update)
    out = bot.fair_inputs(Ctx(ts, mem, mk, q), SER, PERP)       # the real m6 fair_inputs
    assert out is not None
    S_out, vol = out
    raw = _rec[-1] if _rec else 0.0
    applied = S_out - S
    s0 = mem["s0"][SER]
    assert abs(s0 - S) < 1e-12                                    # memory['s0'] holds the unshifted index
    cl = [m.close for m in mk if m.series == SER and m.close and m.close > ts]
    sig = S * vol * math.sqrt(max(min(cl) - ts, 0.0) / YEAR_S) if cl else None
    cap = P.roll_cap_sig * sig if sig is not None else None
    ms_ = mem["roll"][SER]
    kept_now = ms_["n"] > nk0 or (ms_["n"] == int(P.roll_n_keep) and ms_.get("t") == ts)
    fit = fit_by_ts.get(ts)
    pre_cap = 0.0 if (pre == 0.0 or cap is None) else max(-cap, min(cap, pre))
    ms0 = [m for m in mk if m.series == SER and m.yb is not None and m.ya is not None and m.close and ts < m.close
           and (m.get("strike") or {}).get("type") == "greater" and (m.get("strike") or {}).get("floor") is not None]
    c0_ = min((m.close for m in ms0), default=None)
    nrung = sum(1 for m in ms0 if m.close == c0_ and m.ya >= m.yb and (m.ya - m.yb) <= P.roll_max_spread and P.roll_mid_lo <= 0.5 * (m.yb + m.ya) <= P.roll_mid_hi)
    log.append(dict(nrung=nrung, ts=ts, S=S, w=w, vol=vol, pre=pre, pre_cap=pre_cap, raw=raw, applied=applied, n=ms_["n"], s=ms_["s"], kept=kept_now,
                    sig=sig, cap=cap, bind=(raw != 0.0 and cap is not None and abs(applied) < abs(raw) - 1e-12),
                    fit=fit, b=(fit["b"] if fit else None), width=(fit["w"] if fit else None)))

assert all(abs(r["applied"]) <= (r["cap"] or 0.0) + 1e-12 for r in log if r["raw"] != 0.0)
print("p8-m6-replay: real m6 PerpLadderMaker.fair_inputs / roll_shift, params from PARAMS (self.p = Obj(PARAMS)), nothing tuned")
print("  fake ctx: now, memory, markets (engine.model.Market), perp() {open, ref, cs, bid, ask..} from the frame, perp_mid(), perp_hist() = [] (EMPTY)")
print(f"  => vol for every frame = the KXWTI prior {P.vol_prior[SER]} (realised-vol blend NOT replayed); returned vol values seen: {sorted({round(r['vol'], 6) for r in log})}")
print(f"  frames from 12-21 00:00Z: {frames_seen}; with WTI perp open: {frames_open}; with a scipy ladder fit: {sum(1 for r in log if r['fit'])}")
print(f"  e1 {ZT(E1)}Z, e2 {DAYOF(E2)}; w at first frame {log[0]['w']:.4f}, at last {log[-1]['w']:.4f} ({ZT(log[-1]['ts'])}Z); "
      f"roll_seed_w {P.roll_seed_w}, roll_min_obs {P.roll_min_obs}, roll_n_keep {P.roll_n_keep}, roll_obs_gap_h {P.roll_obs_gap_h}, roll_cap_sig {P.roll_cap_sig}")
tw = next((r for r in log if r["w"] >= P.roll_seed_w), None)
print(f"  first recorded frame with w >= {P.roll_seed_w}: {ZT(tw['ts']) + 'Z' if tw else 'NONE (w never reaches it on recorded frames)'}")

print("\n== per-frame log, frames with w >= roll_seed_w or any nonzero value (kept=this frame's fit was kept; n=kept fits so far; RAW=roll_shift before sigma cap;")
print("   APPLIED=fair_inputs shift; cap=0.3 x sigma of nearest-close ladder; BIND=|raw|>cap; PRE=oos roll_shift; scipy b = actual basis)")
print("  ts(Z)        S       w      kept n  s_hat     PRE     RAW  APPLIED   cap     sigma  bind  scipy_b  rungs_ok(roll_shift filter, need >=5)")
for r in log:
    if r["w"] >= P.roll_seed_w or r["raw"] != 0.0 or r["pre"] != 0.0 or r["n"]:
        print(f"  {ZT(r['ts'])}  {r['S']:7.3f} {r['w']:.4f}   {'Y' if r['kept'] else '.'}  {r['n']:2d} {r['s']:+7.3f} {r['pre']:+.4f} {r['raw']:+.4f} {r['applied']:+.4f} "
              f"{(r['cap'] if r['cap'] is not None else float('nan')):.4f} {(r['sig'] if r['sig'] is not None else float('nan')):.4f}  {'BIND' if r['bind'] else '.   '}  "
              f"{(r['b'] if r['b'] is not None else float('nan')):+.4f}   {r['nrung']}")

print("\n== counts")
nz_raw = [r for r in log if r["raw"] != 0.0]; nz_app = [r for r in log if r["applied"] != 0.0]; nz_pre = [r for r in log if r["pre"] != 0.0]
print(f"  frames (WTI perp open): {len(log)}")
print(f"  frames where fair_inputs applies a NON-ZERO shift: {len(nz_app)}; roll_shift raw non-zero: {len(nz_raw)}; PRE (oos roll_shift) non-zero: {len(nz_pre)}")
for dname in sorted({DAYOF(r['ts']) for r in log}):
    R = [r for r in log if DAYOF(r["ts"]) == dname]
    print(f"    {dname}: frames {len(R):3d}  w range {min(r['w'] for r in R):.4f}-{max(r['w'] for r in R):.4f}  frames w>=0.10: {sum(1 for r in R if r['w'] >= P.roll_seed_w):3d}  "
          f"fits kept {sum(1 for r in R if r['kept']):2d}  applied non-zero {sum(1 for r in R if r['applied'] != 0.0):3d}  PRE non-zero {sum(1 for r in R if r['pre'] != 0.0):3d}")
print(f"  kept fits at end: {mem['roll'][SER]['n']}; s_hat {mem['roll'][SER]['s']:+.4f}")
k8 = next((r for r in log if r["n"] >= int(P.roll_min_obs)), None)
print(f"  first recorded frame at which m6 has >= {P.roll_min_obs} kept fits (after that frame's own fit): "
      f"{(ZT(k8['ts']) + 'Z') if k8 else 'NONE in the recorded frames'}; max kept fits reached: {max(r['n'] for r in log)}")
print(f"  frames where the sigma cap BINDS (|raw|>cap, raw non-zero): {sum(1 for r in log if r['bind'])} of {len(nz_raw)} frames with a non-zero raw shift (of {len(log)} frames)")
if nz_raw:
    print("  frame-by-frame binding (raw non-zero frames):")
    for r in nz_raw:
        print(f"    {ZT(r['ts'])}Z raw {r['raw']:+.4f} cap {r['cap']:.4f} -> applied {r['applied']:+.4f}  {'BINDS' if r['bind'] else 'no bind'}  (|raw|/cap = {abs(r['raw']) / r['cap']:.2f})")
else:
    print("  no frame has a non-zero raw shift, so the cap has nothing to bind on (0 binds is a null, not evidence the cap is slack).")
# what the cap would be at the last frames, for context
print("  context, cap on the last 6 frames with a close ahead: " + ", ".join([f"{ZT(r['ts'])}Z {r['cap']:.3f}" for r in log if r['cap'] is not None][-6:]))

# ---------------- out-of-sample score
fits = sorted([r for r in log if r["fit"]], key=lambda r: r["ts"])
rows = []
for r in fits:
    prior = [x["b"] for x in fits if r["ts"] - 86400.0 <= x["ts"] < r["ts"]]
    if len(prior) < 8:
        continue
    A = st.median(prior)
    pred = {"0": 0.0, "A": A, "B": r["pre"], "Bcap": r["pre_cap"]}
    e = {k: r["b"] - v for k, v in pred.items()}
    c = {k: 100 * PHI0 * abs(x) / r["width"] for k, x in e.items()}
    rows.append(dict(ts=r["ts"], day=DAYOF(r["ts"]), e=e, c=c, act=r["pre"] != 0.0, pred=pred))
def line(tag, R):
    if not R:
        print(f"  {tag:18s} n 0"); return
    out = f"  {tag:18s} n {len(R):3d}"
    for k, nm in (("0", "zero"), ("A", "trail-24h"), ("B", "m6 oos"), ("Bcap", "m6 oos+sigcap")):
        me = st.mean(x["e"][k] for x in R); ma = st.mean(abs(x["e"][k]) for x in R); cc = st.mean(x["c"][k] for x in R)
        out += f" | {nm} {me:+.4f} {ma:.4f} {cc:5.2f}c"
    print(out)
print(f"\n== OUT-OF-SAMPLE SCORE (target frames with a scipy fit and >= 8 earlier fits in 24 h for A; per predictor: mean err | MAE | centre-rung cents)")
print("   B = PRE (roll_shift from strictly earlier frames); 'm6 oos+sigcap' = PRE then clamped by 0.3 x sigma (cap replicated here with vol = prior; side column)")
print(f"   target frames eligible (all, B may be zero): {len(rows)}; frames where B is NON-ZERO: {sum(1 for x in rows if x['act'])}")
line("ALL eligible", rows)
act = [x for x in rows if x["act"]]
if act:
    print("  -- frames where B (m6 oos shift) is non-zero:")
    line("B non-zero", act)
    for dname in sorted({x['day'] for x in act}):
        line(dname, [x for x in act if x['day'] == dname])
    print("  per-frame (B non-zero): ts, actual b, pred 0 / A / B, err 0 / A / B")
    for x in act:
        print(f"    {ZT(x['ts'])}Z b {x['e']['0']:+.4f} | pred A {x['pred']['A']:+.4f} B {x['pred']['B']:+.4f} | err 0 {x['e']['0']:+.4f} A {x['e']['A']:+.4f} B {x['e']['B']:+.4f}")
    def paired(a, b, tag):
        dd = [abs(x["e"][a]) - abs(x["e"][b]) for x in act]
        sd = st.pstdev(dd) if len(dd) > 1 else 0.0
        print(f"  paired {tag}: mean(|e_{a}|-|e_{b}|) {st.mean(dd):+.4f} naive se {sd / math.sqrt(len(dd)):.4f} (autocorrelated, optimistic); {b} closer on {sum(1 for v in dd if v > 0)}/{len(dd)}")
    paired("0", "B", "zero vs B"); paired("A", "B", "A vs B")
else:
    print("  NO eligible frame has a non-zero B: the m6 out-of-sample score on B-non-zero frames is EMPTY (n = 0).  For B the error equals the zero-predictor error on every frame.")
    print("  reference only (NOT a score of m6's shift; B == 0 there): zero vs A on the eligible frames above.")
if rows:
    print("  last 12 h reference, eligible frames with ts >= 12-24 07:12Z (w >= 0.10 begins about here):")
    line("12-24 w>=0.10", [x for x in rows if wof(x['ts']) >= P.roll_seed_w])

print("\n== for contrast: what an m5-style shift would be (not scored): none.  Raw scipy b/w, frames with w >= 0.10 (what m6's kept fits estimate, scipy fit, not the OLS inside roll_shift):")
bw = [(r["ts"], r["b"] / r["w"]) for r in log if r["b"] is not None and r["w"] >= P.roll_seed_w]
if bw:
    print(f"  n {len(bw)} median {st.median(v for _, v in bw):+.3f} min {min(v for _, v in bw):+.3f} max {max(v for _, v in bw):+.3f}; last {ZT(bw[-1][0])}Z {bw[-1][1]:+.3f}")
else:
    print("  none")
print("  note: the m6 kept-fit estimate s_hat uses roll_shift's own OLS probit centre minus S (unshifted), as printed in the per-frame log above.")
