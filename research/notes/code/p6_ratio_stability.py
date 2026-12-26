"""P6-04 gold/silver ratio: 7-day-window stability of mu and half-life, desk request 2 (2026-12-26, quant P6).

Read-only on data/, stdlib only. Run from the repo root: python3 research/notes/code/p6_ratio_stability.py
Design is pre-registered in research/notes/p6-ratio-stability-2026-12-26.md (section 'Pre-registration'), written before the first run.
The bot's OWN fit() and on_tick() (strategies/p6_metals/p6_gold_silver_ratio_m1.py) run through the real engine.sdk.Context
for part (c); only cost, free cash and a look-ahead assert are replaced. Nothing is written except stdout.
"""
import datetime as dt
import importlib.util
import json
import math
import random
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(R))
from engine.sdk import Context            # noqa: E402  read-only import of the real SDK
from engine.perptape import PerpHistory   # noqa: E402

G, S = "KXGOLDPERP", "KXSILVERPERP"
GOLD_COST, SILVER_COST = 25.4, 26.0       # only the sum is used: 2 x 12 bps per leg + spread, 51.4 bps pair (task spec)
PAIR_COST = GOLD_COST + SILVER_COST
HOUR = 3600.0
N_TRIED = {"a_step_defs": 0, "b_model_horizon_cells": 0, "c_variants": 0, "c_fill_lags": 0}

spec = importlib.util.spec_from_file_location("p6_m1", R / "strategies/p6_metals/p6_gold_silver_ratio_m1.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
CLS = M.GoldSilverRatio
H2W = CLS.hours_to_weekend
P = CLS.PARAMS

iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
dow = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%a %m-%d %H:%M")
closed = lambda t: H2W(t) == 0.0          # inside the bot's Fri 22:00 to Sun 23:00 UTC window


def pct(xs, q):
    ys = sorted(xs)
    if not ys:
        return float("nan")
    k = (len(ys) - 1) * q
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return ys[lo] + (ys[hi] - ys[lo]) * (k - lo)


def dist(xs, fmt="%.3f"):
    if not xs:
        return "n=0"
    return "n=%d  min %s  p10 %s  p25 %s  p50 %s  p75 %s  p90 %s  max %s" % (
        len(xs), *(fmt % v for v in (min(xs), pct(xs, .1), pct(xs, .25), pct(xs, .5), pct(xs, .75), pct(xs, .9), max(xs))))


# ================================================================================================ 0. data
cache = json.load(open(R / "data/cache/perp_candles.json"))
CG = {r[0]: r for r in cache["candles"][G]}
CS_ = {r[0]: r for r in cache["candles"][S]}
T = sorted(set(CG) & set(CS_))
X = {t: math.log(CG[t][4] / CS_[t][4]) for t in T}          # log ratio at each aligned hour
print("=" * 110)
print("0. DATA")
print("candles: gold %d rows, silver %d rows, aligned %d hours, %s to %s UTC (cache fetched %s)" % (
    len(CG), len(CS_), len(T), iso(T[0]), iso(T[-1]), iso(cache["ts"])))
steps = {}
for a, b in zip(T, T[1:]):
    steps[int(b - a)] = steps.get(int(b - a), 0) + 1
print("step counts (s -> n):", steps, " span %.2f days = %.2f weeks; about %d non-overlapping 168 h windows" % (
    (T[-1] - T[0]) / 86400.0, (T[-1] - T[0]) / 604800.0, int((T[-1] - T[0]) // (168 * HOUR))))
n_closed = sum(1 for t in T if closed(t))
print("candles stamped inside the bot's closed window (Fri 22:00 to Sun 23:00): %d of %d" % (n_closed, len(T)))
bars = json.load(open(R / "data/meta/perp_bars.json"))
bg = bars.get(G, [])
print("data/meta/perp_bars.json (30-min engine bars): gold %d bars, %s to %s UTC; used for nothing below" % (
    len(bg), iso(bg[0][0]), iso(bg[-1][0])))
hist_dir = R / "data/meta/panel/history/candles"
files = sorted(hist_dir.glob("*.jsonl"))
ids, perp_ids = set(), set()
for f in files:
    with open(f) as fh:
        for line in fh:
            m = re.match(r'\{"id":"([^"]+)"', line)
            if m:
                ids.add(m.group(1))
                if re.search(r"PERP|FUTURE", m.group(1)):
                    perp_ids.add(m.group(1))
print("longer history: data/meta/panel/history/candles has %d files (%s to %s), %d distinct market ids, %d of them perp ids "
      "(contain PERP or FUTURE): event-contract candles only." % (len(files), files[0].stem, files[-1].stem, len(ids), len(perp_ids)))
print("  engine.panel.history_frames has no perps (_COMMON.md says so); the only perp history is the 30 days above.")


# ================================================================================================ 1. AR(1)
def ar1(pairs):
    """OLS of dx on x over (x, x_next) pairs. Returns dict or None."""
    n = len(pairs)
    if n < 30:
        return None
    x = [p[0] for p in pairs]
    dx = [p[1] - p[0] for p in pairs]
    mx, md = sum(x) / n, sum(dx) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx <= 0:
        return None
    b = sum((a - mx) * (d - md) for a, d in zip(x, dx)) / sxx
    a0 = md - b * mx
    s2 = sum((d - a0 - b * a) ** 2 for a, d in zip(x, dx)) / max(n - 2, 1)
    se = math.sqrt(s2 / sxx)
    out = {"n": n, "b": b, "t": b / se if se > 0 else float("nan"), "phi": 1.0 + b, "mu": None, "hl": None, "sd": None,
           "sd1": math.sqrt(s2)}
    if b < 0 and 1.0 + b > 0:
        out["hl"] = math.log(2.0) / -math.log(1.0 + b)
        out["mu"] = -a0 / b
        out["sd"] = math.sqrt(s2 / max(1.0 - (1.0 + b) ** 2, 1e-12))
    return out


def window_pairs(e, defn):
    """Pairs of consecutive 3600 s steps in the 168 candles ending at e. defn 'A' all steps, 'B' drop steps touching the closed window."""
    lo = e - 167 * HOUR
    ts = [t for t in T if lo <= t <= e]
    prs = []
    for a, b in zip(ts, ts[1:]):
        if b - a != HOUR:
            continue
        if defn == "B" and (closed(a) or closed(b)):
            continue
        prs.append((X[a], X[b]))
    return prs, len(ts)


ENDS = []
e = T[-1]
while e - 167 * HOUR >= T[0]:
    ENDS.append(e)
    e -= 24 * HOUR
ENDS.sort()
gate_ok = lambda f: f is not None and f["hl"] is not None and f["t"] <= P["adf_t"] and P["hl_min"] <= f["hl"] <= P["hl_max"]

print("=" * 110)
print("1. (a) ROLLING 168-HOUR WINDOWS, stepped 24 h, anchored at the last candle: %d windows (%s to %s)" % (len(ENDS), iso(ENDS[0]), iso(ENDS[-1])))
print("   bot gate: b<0, t <= %.1f, half-life in [%.0f, %.0f] h. mu shown as the ratio level exp(mu) (gold/silver price per contract)." % (
    P["adf_t"], P["hl_min"], P["hl_max"]))
FITS = {}
for defn in ("A", "B"):
    N_TRIED["a_step_defs"] += 1
    fits = []
    print()
    print("   step definition %s (%s)" % (defn, "every 1-hour step: the bot's convention" if defn == "A" else "steps touching Fri 22:00-Sun 23:00 dropped"))
    print("   %-17s %5s %5s %9s %8s %8s %9s %5s" % ("window end (UTC)", "steps", "nc", "mu ratio", "hl (h)", "t", "sd bps", "gate"))
    for e in ENDS:
        prs, nc = window_pairs(e, defn)
        f = ar1(prs)
        fits.append(f)
        if f is None:
            print("   %-17s %5d %5d  (too few steps)" % (dow(e), len(prs), nc))
            continue
        print("   %-17s %5d %5d %9.4f %8s %8.2f %9s %5s" % (
            dow(e), f["n"], nc, math.exp(f["mu"]) if f["mu"] is not None else float("nan"),
            ("%.1f" % f["hl"]) if f["hl"] is not None else "b>=0", f["t"],
            ("%.0f" % (f["sd"] * 1e4)) if f["sd"] is not None else "-", "PASS" if gate_ok(f) else "fail"))
    FITS[defn] = fits
    ok = [f for f in fits if f is not None]
    nb = sum(1 for f in ok if f["b"] < 0)
    nt = sum(1 for f in ok if f["t"] <= P["adf_t"])
    nh = sum(1 for f in ok if f["hl"] is not None and P["hl_min"] <= f["hl"] <= P["hl_max"])
    ng = sum(1 for f in ok if gate_ok(f))
    print("   counts (def %s) of %d windows: b<0 %d | t<=-1.0 %d | half-life in band %d | whole gate %d (%.0f%%)" % (
        defn, len(fits), nb, nt, nh, ng, 100.0 * ng / len(fits)))
    print("   mu ratio: " + dist([math.exp(f["mu"]) for f in ok if f["mu"] is not None], "%.4f"))
    print("   half-life h: " + dist([f["hl"] for f in ok if f["hl"] is not None], "%.1f"))
    print("   t-stat: " + dist([f["t"] for f in ok], "%.2f"))
    print("   stationary sd bps: " + dist([f["sd"] * 1e4 for f in ok if f["sd"] is not None], "%.0f"))
    pg = [f for f in ok if gate_ok(f)]
    hls = [f["hl"] for f in pg]
    print("   gate-passing windows: n=%d; half-life max/min = %s" % (len(pg), ("%.2f (%.1f / %.1f h)" % (max(hls) / min(hls), max(hls), min(hls))) if hls else "n/a"))
    dm = []
    for f1, f2 in zip(fits, fits[1:]):
        if f1 and f2 and f1["mu"] is not None and f2["mu"] is not None and f1["sd"]:
            dm.append(abs(f2["mu"] - f1["mu"]) / f1["sd"])
    print("   |mu(k+1)-mu(k)| / sd(k): " + (dist(dm, "%.2f") + "  mean %.2f" % (sum(dm) / len(dm)) if dm else "n/a"))
    jumps = [(abs(f2["mu"] - f1["mu"]) / f1["sd"], e1, e2, f1, f2) for (e1, f1), (e2, f2) in zip(zip(ENDS, fits), zip(ENDS[1:], fits[1:]))
             if f1 and f2 and f1["mu"] is not None and f2["mu"] is not None and f1["sd"]]
    if jumps:
        j = max(jumps, key=lambda x: x[0])
        print("   [descriptive, after the fact] largest one-step move of mu: %.2f sd, window ending %s (mu ratio %.4f) -> %s (%.4f); pairs above 1 sd: %d of %d" % (
            j[0], dow(j[1]), math.exp(j[3]["mu"]), dow(j[2]), math.exp(j[4]["mu"]), sum(1 for x in jumps if x[0] > 1.0), len(jumps)))
    mus = [f["mu"] for f in ok if f["mu"] is not None]
    sds = [f["sd"] for f in ok if f["sd"] is not None]
    if mus:
        print("   mu range across windows: %.0f bps of ratio (max-min of log mu) vs median window stationary sd %.0f bps" % (
            (max(mus) - min(mus)) * 1e4, pct(sds, .5) * 1e4))

# ================================================================================================ 2. (b)
print("=" * 110)
print("2. (b) DOES mu FROM WINDOW k PREDICT THE NEXT 24 h / 72 h OF THE LOG RATIO BETTER THAN A RANDOM WALK? (definition A windows)")
print("   MSE ratio = MSE(model)/MSE(last value). <1: mu helps. Bootstrap: circular moving blocks of 7 windows, 5000 resamples, seed 1, 90%% interval.")
print("   Effective sample: %.2f weeks of data = about 4 independent 168 h windows; overlapping windows share 6/7 of their data." % ((T[-1] - T[0]) / 604800.0))
FA = FITS["A"]
Xat = lambda t: X.get(t)


def boot_ratio(pairs, block=7, B=5000, seed=1):
    n = len(pairs)
    rng = random.Random(seed)
    out = []
    for _ in range(B):
        idx = []
        while len(idx) < n:
            s0 = rng.randrange(n)
            idx.extend((s0 + j) % n for j in range(block))
        idx = idx[:n]
        sm = sum(pairs[i][0] for i in idx)
        sr = sum(pairs[i][1] for i in idx)
        out.append(sm / sr if sr > 0 else float("nan"))
    out = [v for v in out if v == v]
    return pct(out, .05), pct(out, .95), sum(1 for v in out if v < 1.0) / len(out)


B_RES = {}
for h in (24, 72):
    for model in ("OU", "CONST"):
        N_TRIED["b_model_horizon_cells"] += 1
        pairs, fb = [], 0
        for e, f in zip(ENDS, FA):
            y = Xat(e + h * HOUR)
            if f is None or y is None or Xat(e) is None:
                continue
            x0 = X[e]
            if f["mu"] is None:
                fb += 1                      # b>=0 window: both models fall back to the random walk, as pre-registered
                fm = x0
            elif model == "OU":
                phi = min(max(f["phi"], 0.0), 1.0)
                fm = f["mu"] + phi ** h * (x0 - f["mu"])
            else:
                fm = f["mu"]
            pairs.append(((y - fm) ** 2, (y - x0) ** 2))
        n = len(pairs)
        mm, mr = sum(p[0] for p in pairs) / n, sum(p[1] for p in pairs) / n
        lo, hi, pl1 = boot_ratio(pairs)
        wins = sum(1 for p in pairs if p[0] < p[1])
        B_RES[(model, h)] = (mm / mr, lo, hi)
        print("   %-5s h=%2d  windows %2d (fallback to RW in %d)  RMSE model %.1f bps  RMSE RW %.1f bps  MSE ratio %.3f  90%% boot [%.3f, %.3f]  P(ratio<1) %.2f  model closer in %d/%d windows" % (
            model, h, n, fb, math.sqrt(mm) * 1e4, math.sqrt(mr) * 1e4, mm / mr, lo, hi, pl1, wins, n))

# ================================================================================================ 3. (c)
print("=" * 110)
print("3. (c) OUT-OF-SAMPLE REPLAY OF THE BOT'S OWN RULE (its fit() and on_tick() through engine.sdk.Context; candles with ts <= now only)")
print("   fills at the decision hour's close; pair cost %.1f bps of leg notional per round trip (per leg 2 x 12 bps fees + spread, both legs), hurdle %.1f bps; no funding, full fills." % (
    PAIR_COST, 1.5 * PAIR_COST))


class ReplayCtx(Context):
    free_cash = 5000.0

    def perp_cost_bps(self, ticker):
        return GOLD_COST if ticker == G else SILVER_COST

    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False, open_only=False):
        assert res == "hourly" and field == "mid", "bot must read hourly mids"
        out = Context.perp_hist(self, ticker, field, res, n, und)
        assert out and all(ts <= self.now for ts, _ in out), "LOOK-AHEAD or empty history"
        assert out[-1][0] == self.now, "last candle must be the current hour"
        return out


def make_ctx(i, acct):
    t = T[i]
    rows = {G: [CG[x] for x in T[:i + 1]], S: [CS_[x] for x in T[:i + 1]]}
    ph = PerpHistory(None, {}, {"candles": rows}, now=t)
    px = {G: CG[t][4], S: CS_[t][4]}
    view = {"markets": {}, "by_id": {}, "perp_hist": ph,
            "perps": {"P:" + k: {"bid": px[k], "ask": px[k], "cs": 1.0, "open": 1} for k in (G, S)}}
    return ReplayCtx(now=t, tick=i, bot="P6-04", pod="P6", cfg={}, acct=acct, equity=5000.0, view=view,
                     history=None, limits={"size_mult": 1.0, "blocked": False})


def signal(strat, ctx):
    """Stateless entry gates of this hour in the bot's code order (no mutation): returns dict."""
    p = strat.p
    pg, ps = ctx.perp_mid(G), ctx.perp_mid(S)
    r_now = pg / ps
    out = {"hist": False, "blocked": False, "gate": False, "z": None, "entry": False}
    hg = dict(ctx.perp_hist(G, field="mid", res="hourly", n=p.n_bars, und=True))
    hs = dict(ctx.perp_hist(S, field="mid", res="hourly", n=p.n_bars, und=True))
    out["n_hist"] = len(set(hg) & set(hs))
    if out["n_hist"] < p.min_bars:
        return out
    out["hist"] = True
    if H2W(ctx.now) < p.no_entry_hours:
        out["blocked"] = True
        return out
    f = strat.fit(ctx, pg, ps)
    if f is None:
        return out
    mu, sd, hl, tstat, _ = f
    if sd <= 0 or not (p.hl_min <= hl <= p.hl_max) or tstat > p.adf_t:
        return out
    out["gate"] = True
    z = (r_now - mu) / sd
    out["z"] = z
    if abs(z) < p.z_in:
        return out
    if (abs(z) - p.z_out) * sd / r_now * 1e4 < p.hurdle_mult * PAIR_COST:
        return out
    out["entry"] = True
    return out


def run_variant(params):
    class V(CLS):
        PARAMS = dict(CLS.PARAMS, **params)
    strat = V()
    acct = {"mem": {}, "perp": {}, "watch": [], "cash": 5000.0}
    trips, cur, sig, mism, nflat = [], None, [], 0, 0
    for i, t in enumerate(T):
        ctx = make_ctx(i, acct)
        sg = signal(strat, ctx)
        sg["t"] = t
        sig.append(sg)
        flat = not acct["perp"].get(G, {}).get("q") and not acct["perp"].get(S, {}).get("q")
        strat.on_tick(ctx)
        ent = [o for o in ctx.orders if not o["reduce_only"]]
        ext = [o for o in ctx.orders if o["reduce_only"]]
        if flat:
            nflat += 1
            mism += bool(ent) != sg["entry"]
        else:
            assert not ent, "entry while holding"
        for o in ctx.orders:
            tk = o["inst"][2:]
            q = o["qty"] if o["side"] == "buy" else -o["qty"]
            pos = acct["perp"].setdefault(tk, {"q": 0.0})
            pos["q"] = round(pos["q"] + q, 12)
        if ent:
            tr = acct["mem"]["trade"]
            cur = {"i_in": i, "t_in": t, "z": tr["z"], "hl": tr["hl"], "side": 1 if tr["z"] > 0 else -1}
        if ext:
            why = [l for l in ctx._logs if l.startswith("exit ")][0]
            cur.update(i_out=i, t_out=t, why=why[5:why.rindex(" z=")], z_out=float(why[why.rindex(" z=") + 3:]))
            trips.append(cur)
            cur = None
    open_trade = cur
    return trips, sig, mism, nflat, open_trade


def pnl(tr, lag):
    """Gross and net bps of one round trip with every fill `lag` hours after the decision hour; None if the exit candle is missing."""
    i0, i1 = tr["i_in"] + lag, tr["i_out"] + lag
    if i1 >= len(T) or i0 >= len(T):
        return None
    g0, s0, g1, s1 = CG[T[i0]][4], CS_[T[i0]][4], CG[T[i1]][4], CS_[T[i1]][4]
    gross = tr["side"] * (s1 / s0 - g1 / g0) * 1e4
    return gross, gross - PAIR_COST


def episodes(trips, nets):
    """Same-side round trips whose entry is within 24 h of the previous exit are one episode; nets summed."""
    eps = []
    for tr, nt in zip(trips, nets):
        if eps and eps[-1]["side"] == tr["side"] and tr["t_in"] - eps[-1]["t_out"] <= 24 * HOUR:
            eps[-1]["net"] += nt
            eps[-1]["t_out"] = tr["t_out"]
            eps[-1]["n_trips"] += 1
        else:
            eps.append({"side": tr["side"], "t_in": tr["t_in"], "t_out": tr["t_out"], "net": nt, "n_trips": 1})
    return eps


def tstat(xs):
    n = len(xs)
    if n < 3:
        return None
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m / (sd / math.sqrt(n)) if sd > 0 else None


VARIANTS = [("V1 bot as is: n_bars 480, z_in 2.0", {}),
            ("V2 z_in 1.5, n_bars 480", {"z_in": 1.5}),
            ("V3 n_bars 168, z_in 2.0", {"n_bars": 168})]
SEATED = 1797824230.0                       # fund/roster.json "seated"
SEAT_END = SEATED + 5 * 86400.0
RES = {}
for name, prm in VARIANTS:
    N_TRIED["c_variants"] += 1
    trips, sig, mism, nflat, open_trade = run_variant(prm)
    RES[name] = (trips, sig)
    ne_hist = sum(1 for s in sig if s["hist"])
    ne_blk = sum(1 for s in sig if s["blocked"])
    ne_gate = sum(1 for s in sig if s["gate"])
    ne_ent = [s["t"] for s in sig if s["entry"]]
    # signal episodes: consecutive entry-signal hours
    sep = 0
    prev = None
    for t in ne_ent:
        if prev is None or t - prev != HOUR:
            sep += 1
        prev = t
    print()
    print("   " + "-" * 104)
    print("   %s" % name)
    print("   stateless funnel hours: replayed %d | history ok %d | blocked by weekend window %d | eligible %d | passes OU gate %d | entry signal %d (%d consecutive-hour clusters)" % (
        len(sig), ne_hist, ne_blk, ne_hist - ne_blk, ne_gate, len(ne_ent), sep))
    print("   consistency: on %d flat hours on_tick entered exactly when the stateless gates said so, mismatches = %d" % (nflat, mism))
    full = [s_["t"] for s_ in sig if s_["entry"] and s_["n_hist"] >= prm.get("n_bars", P["n_bars"])]
    print("   window fill: entry-signal hours with the full n_bars window available: %d of %d; first full window at %s" % (
        len(full), len(ne_ent), iso(next((s_["t"] for s_ in sig if s_["n_hist"] >= prm.get("n_bars", P["n_bars"])), 0))))
    nb_ = prm.get("n_bars", P["n_bars"])
    fe = [s_ for s_ in sig if s_["n_hist"] >= nb_ and s_["hist"] and not s_["blocked"]]
    print("   with the full window: eligible hours %d (%.1f days), pass the OU gate %d, entry signals %d" % (
        len(fe), len(fe) / 24.0, sum(1 for s_ in fe if s_["gate"]), sum(1 for s_ in fe if s_["entry"])))
    print("   round trips: %d%s" % (len(trips), ("   (a position was still open at the last candle: entered %s, z %+.2f)" % (iso(open_trade["t_in"]), open_trade["z"])) if open_trade else ""))
    for lag in (0, 1):
        N_TRIED["c_fill_lags"] += 1
        rows = [(tr, pnl(tr, lag)) for tr in trips]
        rows = [(tr, p) for tr, p in rows if p is not None]
        nets = [p[1] for tr, p in rows]
        trs = [tr for tr, p in rows]
        print("   -- fill lag %d h: %d round trips priced" % (lag, len(rows)))
        if lag == 0:
            for tr, p in rows:
                print("      [window %3d h] %-15s -> %-15s %s z_in %+.2f hl %.0f h exit '%s' z_out %+.2f hold %.0f h  gross %+7.1f  net %+7.1f bps" % (
                    sig[tr["i_in"]]["n_hist"], dow(tr["t_in"]), dow(tr["t_out"]), "S-gold/L-silver" if tr["side"] > 0 else "L-gold/S-silver", tr["z"], tr["hl"], tr["why"],
                    tr["z_out"], (tr["t_out"] - tr["t_in"]) / HOUR, p[0], p[1]))
        eps = episodes(trs, nets)
        if rows:
            m = sum(nets) / len(nets)
            print("      round trips: n=%d  gross mean %+.1f  net sum %+.1f  net mean %+.1f  wins %d/%d  worst %+.1f  mean hold %.1f h" % (
                len(nets), sum(p[0] for tr, p in rows) / len(rows), sum(nets), m, sum(1 for x in nets if x > 0), len(nets), min(nets),
                sum((tr["t_out"] - tr["t_in"]) / HOUR for tr in trs) / len(trs)))
            en = [e_["net"] for e_ in eps]
            ts_ = tstat(en)
            print("      episodes: n=%d  net per episode %s  mean %+.1f bps  t-stat %s" % (
                len(eps), ", ".join("%+.1f" % x for x in en), sum(en) / len(en), ("%.2f" % ts_) if ts_ is not None else "n/a (n<3)"))
        else:
            print("      round trips: 0; episodes: 0; net n/a")
    if open_trade:
        g1, s1 = CG[T[-1]][4], CS_[T[-1]][4]
        g0, s0 = CG[T[open_trade["i_in"]]][4], CS_[T[open_trade["i_in"]]][4]
        print("   open position mark at last candle (not counted): gross %+.1f bps before exit cost, held since %s" % (
            open_trade["side"] * (s1 / s0 - g1 / g0) * 1e4, iso(open_trade["t_in"])))
    in_win = [t for t in ne_ent if SEATED <= t <= SEAT_END]
    print("   entry signal hours between seating (%s) and +5 days (%s; last candle %s): %d" % (iso(SEATED), iso(SEAT_END), iso(T[-1]), len(in_win)))
    trip_in = [tr for tr in trips if SEATED <= tr["t_in"] <= SEAT_END]
    print("   round trips entered in that interval: %d" % len(trip_in))
    elig_after = [s for s in sig if s["t"] >= SEATED and s["hist"] and not s["blocked"]]
    print("   eligible (history ok, not weekend-blocked) hours since seating: %d of %d candles since seating" % (
        len(elig_after), sum(1 for s in sig if s["t"] >= SEATED)))

# ================================================================================================ 3b. Wrong-if W1 timing
print("=" * 110)
print("3b. WRONG-IF W1 (no entry in 5 days): calendar of the bot's own weekend rule and the Referee's daily idle check")
acct = json.load(open(R / "data/accounts/P6-04.json"))
print("   ledger (read only) data/accounts/P6-04.json: status %s, n_fills %s, open pos %s, resting orders %d, born %s, last_fill %s" % (
    acct.get("status"), acct.get("n_fills"), acct.get("pos") or "none", len(acct.get("orders") or []) + len(acct.get("perp_orders") or []),
    iso(acct["born"]), acct.get("last_fill")))
print("   Referee: fund/referee.py daily_exits retires a quant bot iff age >= 5 d and now - (last_fill or born) >= 5 d and no position and no resting order; engine/runner.py runs it once per UTC day on the first tick of the new day.")
b5 = acct["born"] + 5 * 86400
print("   born + 5 d = %s UTC. Daily checks: Sat 12-26 00:00 (age %.2f d, below 5: no retire); Sun 12-27 00:00 (age %.2f d)." % (
    iso(b5), (1798243200.0 - acct["born"]) / 86400.0, (1798329600.0 - acct["born"]) / 86400.0))
for lab, t in (("Fri 12-25 15:00", 1798210800.0), ("Fri 12-25 16:00", 1798214400.0), ("Sat 12-26 18:00", 1798308000.0), ("Sun 12-27 00:00", 1798329600.0),
               ("Sun 12-27 22:00", 1798408800.0), ("Sun 12-27 23:00", 1798412400.0), ("Mon 12-28 00:00", 1798416000.0)):
    print("   %-16s %s  hours_to_weekend = %5.1f h  -> entry %s" % (lab, iso(t), H2W(t), "ALLOWED" if H2W(t) >= P["no_entry_hours"] else "BLOCKED (< no_entry_hours %.0f)" % P["no_entry_hours"]))

# ================================================================================================ 4. summary
print("=" * 110)
print("4. SUMMARY OF WHAT WAS RUN")
print("   (a) step definitions looked at: %d (A primary, B sensitivity)" % N_TRIED["a_step_defs"])
print("   (b) model x horizon cells looked at: %d (OU and CONST at 24 h and 72 h; OU primary)" % N_TRIED["b_model_horizon_cells"])
print("   (c) variants looked at: %d; P&L evaluations (variant x fill lag): %d; state-machine runs: %d" % (N_TRIED["c_variants"], N_TRIED["c_fill_lags"], N_TRIED["c_variants"]))
fa = FITS["A"]
ok = [f for f in fa if f is not None]
ng = sum(1 for f in ok if gate_ok(f))
hls = [f["hl"] for f in ok if gate_ok(f)]
print("   verdict inputs (pre-registered rule):")
print("     (i)   A windows passing the bot's gate: %d/%d = %.0f%%  (stable needs >= 75%%; unstable if < 50%%)" % (ng, len(fa), 100.0 * ng / len(fa)))
print("     (ii)  half-life max/min among passing windows: %s  (stable needs <= 3)" % (("%.2f" % (max(hls) / min(hls))) if hls else "n/a"))
for h in (24, 72):
    r, lo, hi = B_RES[("OU", h)]
    print("     (iii) OU MSE ratio h=%d: %.3f, 90%% boot upper bound %.3f  (stable needs both < 1)" % (h, r, hi))
r24, r72 = B_RES[("OU", 24)][0], B_RES[("OU", 72)][0]
st = (ng / len(fa) >= 0.75 and hls and max(hls) / min(hls) <= 3 and B_RES[("OU", 24)][2] < 1 and B_RES[("OU", 72)][2] < 1)
un = (ng / len(fa) < 0.5) or (r24 >= 1 and r72 >= 1)
print("     rule output: %s" % ("STABLE" if st else "UNSTABLE" if un else "UNPROVEN"))
