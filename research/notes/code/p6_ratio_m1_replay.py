"""P6-02 mutant m1 replay. Read-only on data/, stdlib only. Run: python3 research/notes/code/p6_ratio_m1_replay.py

Replays strategies/p6_metals/p6_gold_silver_ratio_m1.py hour by hour over the 30-day hourly candles in
data/cache/perp_candles.json. The mutant's OWN code runs: the class is imported (not copied) and its on_tick is driven
by the real engine.sdk.Context (subclassed only to (a) pin the cost to the flat 51.4 bps pair cost, (b) fix free cash at
5,000, (c) assert no look-ahead inside perp_hist). ctx.perp_hist(res="hourly") is served by the real
engine.perptape.PerpHistory, built at every hour from the candles with ts <= now only.

Conventions (all assumptions are printed in section 0):
 * candle ts = Kalshi end_period_ts (engine/adapters/perps.py:176), i.e. the candle stamped T closed at T. The cache was
   fetched at 00:01:10 and holds a 00:00 candle, so the stamp is a close time. The mutant at hour T sees candles <= T.
 * mid = candle close (what perp_hist(res="hourly", field="mid") returns); book mid in on_tick = same close.
 * entries and exits fill at that hour's close; cost = flat 51.4 bps of leg notional per round trip (both legs);
   gross bps of leg notional = (s_exit/s_entry - g_exit/g_entry) x 1e4 for side +1 (short gold / long silver), negated for -1.
 * the bot ticks hourly here (live it ticks every 30 min); positions fill in full (no depth limit); no funding.
"""
import json
import math
import subprocess
import sys
import datetime as dt
import importlib.util
from pathlib import Path

R = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(R))
from engine.sdk import Context            # noqa: E402  (read-only import of the real SDK)
from engine.perptape import PerpHistory   # noqa: E402

COST_G, COST_S = 25.4, 26.0               # only the sum is used: flat 51.4 bps pair cost (task spec)
PAIR_COST = COST_G + COST_S
G, S = "KXGOLDPERP", "KXSILVERPERP"

spec = importlib.util.spec_from_file_location("p6_m1", R / "strategies/p6_metals/p6_gold_silver_ratio_m1.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
CLS = M.GoldSilverRatio
H2W = CLS.hours_to_weekend

cache = json.load(open(R / "data/cache/perp_candles.json"))
CG = {r[0]: r for r in cache["candles"][G]}
CS_ = {r[0]: r for r in cache["candles"][S]}
T = sorted(set(CG) & set(CS_))            # aligned hours, oldest first
bars = json.load(open(R / "data/meta/perp_bars.json"))
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
dow = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%a %m-%d %H:%M")
MIDT = (T[0] + T[-1]) / 2.0               # split of the 30 days: entries before MIDT = first half


class ReplayCtx(Context):
    """Real engine Context; only cost, free cash and a look-ahead assert differ from live."""
    free_cash = 5000.0

    def perp_cost_bps(self, ticker):
        return COST_G if ticker == G else COST_S

    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False):
        assert res == "hourly" and field == "mid", "mutant must read hourly mids"
        out = Context.perp_hist(self, ticker, field, res, n, und)
        assert out, "empty history"
        assert all(ts <= self.now for ts, _ in out), "LOOK-AHEAD: history after now"
        assert out[-1][0] == self.now, "last candle must be the current hour"
        self.max_hist_ts = max(getattr(self, "max_hist_ts", 0), out[-1][0])
        return out


def make_ctx(i, acct, cs, drop):
    """Context at hour T[i]: candles with ts <= T[i] only (minus `drop` for the sensitivity)."""
    t = T[i]
    rows = {G: [CG[x] for x in T[:i + 1] if x not in drop], S: [CS_[x] for x in T[:i + 1] if x not in drop]}
    assert all(r[0] <= t for k in rows for r in rows[k])
    ph = PerpHistory(None, {}, {"candles": rows})
    px = {G: CG[t][4], S: CS_[t][4]}
    view = {"markets": {}, "by_id": {},
            "perp_hist": ph,
            "perps": {"P:" + k: {"bid": px[k], "ask": px[k], "cs": cs[0 if k == G else 1], "open": 1}
                      for k in (G, S)}}
    return ReplayCtx(now=t, tick=i, bot="P6-02", pod="P6", cfg={}, acct=acct, equity=5000.0, view=view,
                     history=None, limits={"size_mult": 1.0, "blocked": False})


def gates(strat, ctx):
    """Stateless funnel for this hour, in the order of the mutant's code path (note convention). No mutation."""
    p = strat.p
    gm, sm = ctx.perp_mid(G), ctx.perp_mid(S)
    ug, us = gm / ctx.perp(G)["cs"], sm / ctx.perp(S)["cs"]
    r_now = ug / us
    hrs = H2W(ctx.now)
    hg = dict(ctx.perp_hist(G, field="mid", res="hourly", n=p.n_bars, und=True))
    hs = dict(ctx.perp_hist(S, field="mid", res="hourly", n=p.n_bars, und=True))
    n_hist = len(set(hg) & set(hs))
    rec = {k: False for k in ("hist", "blocked", "fit_ok", "hl", "adf", "z", "hurdle")}
    rec.update(n_hist=n_hist, z=None, side=0)
    rec["z_val"] = None
    if n_hist < p.min_bars:
        return rec
    rec["hist"] = True
    if hrs < p.no_entry_hours:
        rec["blocked"] = True
        return rec
    f = strat.fit(ctx, ug, us)
    if f is None:
        return rec
    mu, sd, hl, tstat, _ = f
    rec.update(fit_ok=True, mu=mu, sd=sd, hl=hl, tstat=tstat)
    if sd <= 0 or not (p.hl_min <= hl <= p.hl_max):
        return rec
    rec["hl"] = True
    if tstat > p.adf_t:
        return rec
    rec["adf"] = True
    z = (r_now - mu) / sd
    rec["z_val"] = z
    if abs(z) < p.z_in:
        return rec
    rec["z"] = True
    rec["side"] = 1 if z > 0 else -1
    gross = (abs(z) - p.z_out) * sd / r_now * 1e4
    rec["gross_model"] = gross
    if gross < p.hurdle_mult * PAIR_COST:
        return rec
    rec["hurdle"] = True
    return rec


def run(cs=(1.0, 1.0), drop=frozenset()):
    strat = CLS()
    acct = {"mem": {}, "perp": {}, "watch": [], "cash": 5000.0}
    recs, trips, cur = [], [], None
    mismatches = 0
    flat_hours_checked = 0
    for i, t in enumerate(T):
        ctx = make_ctx(i, acct, cs, drop)
        rec = gates(strat, ctx)
        rec["t"] = t
        was_flat = not acct["perp"].get(G, {}).get("q") and not acct["perp"].get(S, {}).get("q")
        strat.on_tick(ctx)
        entered = [o for o in ctx.orders if not o["reduce_only"]]
        exited = [o for o in ctx.orders if o["reduce_only"]]
        if was_flat:                                   # on_tick must enter exactly when the stateless gates say so
            flat_hours_checked += 1
            if bool(entered) != rec["hurdle"]:
                mismatches += 1
        else:
            assert not entered, "entry while holding"
        for o in ctx.orders:                           # fill at this hour's close
            tk = o["inst"][2:]
            q = o["qty"] if o["side"] == "buy" else -o["qty"]
            pos = acct["perp"].setdefault(tk, {"q": 0.0})
            pos["q"] = round(pos["q"] + q, 12)
        if entered:
            tr = acct["mem"]["trade"]
            cur = {"t_in": t, "z": tr["z"], "mu": tr["mu"], "sd": tr["sd"], "hl": tr["hl"],
                   "side": 1 if tr["z"] > 0 else -1, "g_in": CG[t][4], "s_in": CS_[t][4]}
        if exited:
            why = [l for l in ctx._logs if l.startswith("exit ")][0]
            z_out = float(why[why.rindex(" z=") + 3:])
            why = why[5:why.rindex(" z=")]
            g_x, s_x = CG[t][4], CS_[t][4]
            gross = cur["side"] * (s_x / cur["s_in"] - g_x / cur["g_in"]) * 1e4
            gross_log = cur["side"] * (math.log(cur["g_in"] / cur["s_in"]) - math.log(g_x / s_x)) * 1e4
            cur.update(t_out=t, why=why, z_out=z_out, hold_h=(t - cur["t_in"]) / 3600.0, gross=gross, gross_log=gross_log,
                       net=gross - PAIR_COST)
            trips.append(cur)
            cur = None
        recs.append(rec)
    open_trip = None
    if cur is not None:
        g_x, s_x = CG[T[-1]][4], CS_[T[-1]][4]
        open_trip = dict(cur, mtm_gross=cur["side"] * (s_x / cur["s_in"] - g_x / cur["g_in"]) * 1e4)
    return recs, trips, open_trip, mismatches, flat_hours_checked


def funnel(recs, sel=lambda t: True):
    F = dict(hours_replayed=0, pass_hist_len=0, blocked_weekend_window=0, fit_ok=0, pass_hl_band=0,
             pass_adf_t=0, abs_z_ge_2=0, pass_cost_hurdle=0)
    for r in recs:
        if not sel(r["t"]):
            continue
        F["hours_replayed"] += 1
        F["pass_hist_len"] += r["hist"]
        F["blocked_weekend_window"] += r["blocked"]
        F["fit_ok"] += r["fit_ok"]
        F["pass_hl_band"] += r["hl"]
        F["pass_adf_t"] += r["adf"]
        F["abs_z_ge_2"] += bool(r["z"])
        F["pass_cost_hurdle"] += r["hurdle"]
    F["entries_hours"] = F["pass_cost_hurdle"]
    F["eligible_after_weekend_window"] = F["pass_hist_len"] - F["blocked_weekend_window"]
    return F


def episodes(recs):
    eps, cur = [], None
    for r in recs:
        if r["hurdle"]:
            if cur and r["t"] - cur["last"] == 3600:
                cur["last"] = r["t"]; cur["n"] += 1; cur["z"].append(r["z_val"])
            else:
                cur = {"first": r["t"], "last": r["t"], "n": 1, "z": [r["z_val"]]}; eps.append(cur)
    return eps


def trip_stats(tr):
    n = len(tr)
    if not n:
        return "0 round trips"
    net = [x["net"] for x in tr]
    w = sum(1 for x in net if x > 0)
    m = sum(net) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in net) / (n - 1)) if n > 1 else float("nan")
    return ("n=%d  gross_sum=%+.1f  net_sum=%+.1f bps  wins=%d/%d (%.0f%%)  mean_net=%+.1f  sd_net=%s  mean_hold=%.1f h" % (
        n, sum(x["gross"] for x in tr), sum(net), w, n, 100.0 * w / n, m, ("%.1f" % sd) if n > 1 else "n/a",
        sum(x["hold_h"] for x in tr) / n))


def print_funnel(title, recs):
    A = funnel(recs)
    B = funnel(recs, lambda t: t < MIDT)
    C = funnel(recs, lambda t: t >= MIDT)
    print(title)
    print("  %-34s %8s %12s %12s" % ("gate (cumulative, mutant code order)", "all 30d", "1st half", "2nd half (OOS)"))
    for k, lab in (("hours_replayed", "hours replayed"), ("pass_hist_len", "history >= min_bars 96"),
                   ("blocked_weekend_window", "  of which blocked: <6h to Fri 22:00 close"),
                   ("eligible_after_weekend_window", "eligible (hist ok, not blocked)"),
                   ("fit_ok", "OU fit valid (b<0, phi>0)"), ("pass_hl_band", "half-life in [3,300] bars"),
                   ("pass_adf_t", "t-stat <= -1.0"), ("abs_z_ge_2", "|z| >= 2.0"),
                   ("pass_cost_hurdle", "gross >= 1.5 x 51.4 = %.1f bps (ENTRY hours)" % (1.5 * PAIR_COST))):
        print("  %-34s %8d %12d %12d" % (lab, A[k], B[k], C[k]))
    return A, B, C


# =============================================================================================== 0. setup
print("=" * 100)
print("0. SETUP")
print("mutant file      :", "strategies/p6_metals/p6_gold_silver_ratio_m1.py (imported; its own fit() and on_tick() run)")
print("params           :", dict(CLS.PARAMS), " BAR_S =", CLS.BAR_S)
print("candles          : %d aligned hours, %s to %s UTC (gold %d, silver %d raw rows; %d silver-only ts dropped)" % (
    len(T), iso(T[0]), iso(T[-1]), len(CG), len(CS_), len(set(CS_) - set(CG))))
steps = {}
for a, b in zip(T, T[1:]):
    steps[int(b - a)] = steps.get(int(b - a), 0) + 1
print("step counts (s)  :", steps, "(the mutant treats every candle as one 3600 s bar, gaps included)")
print("cache fetched at :", iso(cache["ts"]), "UTC; last candle", iso(T[-1]))
print("split            : first half = entries before %s UTC, second half (out-of-sample) = from then" % iso(MIDT))
print("pair cost        : %.1f bps flat (gold %.1f + silver %.1f; only the sum matters), hurdle %.1f bps" % (
    PAIR_COST, COST_G, COST_S, 1.5 * PAIR_COST))

# =============================================================================================== 1. replay
recs, trips, open_trip, mism, nflat = run()
print("=" * 100)
print("1. FUNNEL (stateless: every hour is evaluated whether or not a position is held)")
A, B, C = print_funnel("", recs)
print("  cross-check: on %d hours where the book was flat, on_tick ordered an entry exactly when the gates said so: mismatches = %d" % (nflat, mism))
assert mism == 0
print("  look-ahead asserts: every perp_hist call returned only ts <= now and ended at the current hour (would have raised)")
ep = episodes(recs)
print()
print("ENTRY EPISODES (consecutive entry hours = one episode): %d episodes covering %d entry hours" % (len(ep), A["pass_cost_hurdle"]))
for e in ep:
    zs = e["z"]
    print("  %s -> %s  hours=%d  z %+.2f..%+.2f" % (dow(e["first"]), dow(e["last"]), e["n"], zs[0], zs[-1]))
for lab, sel in (("first half", lambda t: t < MIDT), ("second half", lambda t: t >= MIDT)):
    print("  %-11s episodes: %d" % (lab, sum(1 for e in ep if sel(e["first"]))))
cl = []                                              # descriptive only: episodes closer than 24 h apart = one market event
for e in ep:
    if cl and e["first"] - cl[-1]["last"] <= 24 * 3600:
        cl[-1]["last"] = e["last"]; cl[-1]["n"] += e["n"]
    else:
        cl.append({"first": e["first"], "last": e["last"], "n": e["n"]})
print("  clusters (episodes <= 24 h apart merged; descriptive, not a gate): %d  %s" % (
    len(cl), ["%s -> %s, %d entry hours in %d h" % (dow(c_["first"]), dow(c_["last"]), c_["n"], (c_["last"] - c_["first"]) / 3600 + 1) for c_ in cl]))
w480 = T[479]
print("  fit window grows from 96 candles (first hour tradable: %s) to the full 480 at %s; all entry hours above used a full window: %s" % (
    iso(T[95]), iso(w480), all(e["first"] >= w480 for e in ep)))

print("=" * 100)
print("2. SIMULATED ROUND TRIPS (stateful: the mutant's own on_tick, one pair at a time)")
print("  %-16s %5s %6s %7s %-14s %7s %6s %9s %9s %9s %5s" % ("entry UTC", "side", "z_in", "hl_bars", "exit reason", "hold_h", "z_out", "gross", "net", "gross_log", "half"))
for x in trips:
    print("  %-16s %5s %+6.2f %7.1f %-14s %7.1f %+6.2f %+9.1f %+9.1f %+9.1f %5s" % (
        dow(x["t_in"]), "S/L" if x["side"] > 0 else "L/S", x["z"], x["hl"], x["why"], x["hold_h"], x["z_out"], x["gross"],
        x["net"], x["gross_log"], "1st" if x["t_in"] < MIDT else "2nd"))
if open_trip:
    print("  OPEN at the end of data: entered %s z=%+.2f, mark-to-market gross %+.1f bps (not in totals)" % (
        dow(open_trip["t_in"]), open_trip["z"], open_trip["mtm_gross"]))
print("  (side S/L = short gold / long silver; gross = exact two-leg P&L in bps of one leg's notional; gross_log = log-ratio move, the funnel note's convention; net = gross - %.1f)" % PAIR_COST)
print()
print("  ALL    :", trip_stats(trips))
print("  1st half:", trip_stats([x for x in trips if x["t_in"] < MIDT]))
print("  2nd half:", trip_stats([x for x in trips if x["t_in"] >= MIDT]))
rt_by_25 = [x for x in trips if x["t_out"] <= dt.datetime(2026, 12, 25, 23, 59, tzinfo=dt.timezone.utc).timestamp()]
print("  round trips closed in the data window (all of them end before 2026-12-21 00:01):", len(trips))

# comparison with the parent-in-hourly-candles harness numbers (funnel note section 3)
print("=" * 100)
print("3. COMPARISON WITH THE FUNNEL NOTE (parent logic on hourly candles, 'harness convention' column)")
NOTE = dict(hours_replayed=715, pass_hist_len=620, blocked_weekend_window=216, fit_ok=404, pass_hl_band=404,
            pass_adf_t=392, abs_z_ge_2=8, pass_cost_hurdle=8)
out = subprocess.run([sys.executable, str(R / "research/notes/code/p6_ratio_funnel.py")], capture_output=True, text=True, check=True).stdout
fs = json.loads(out)
HS = fs["funnel_hourly_harness_convention"]
print("  funnel script re-run now: pair cost %.2f bps (it reads data/meta/perp_tape.json _spread; the note quoted 51.4), hurdle %.2f bps" % (
    fs["cost_bps"]["total_both_legs"], fs["cost_bps"]["hurdle_1.5x"]))
print("  %-24s %10s %12s %12s" % ("gate", "note", "script re-run", "m1 replay"))
allsame = True
for k, v in NOTE.items():
    mine = A[k]
    allsame &= (mine == v == HS[k])
    print("  %-24s %10d %12d %12d %s" % (k, v, HS[k], mine, "" if mine == v == HS[k] else "  <-- differs"))
print("  entries (hours): note 8, script", HS["entries"], ", m1 replay", A["pass_cost_hurdle"])
print("  identical on every row:", allsame)
print("  note says the 8 entry hours are one episode 12-14 to 12-15, z 2.0 to 2.13; m1 replay episodes:",
      ["%s..%s" % (dow(e["first"]), dow(e["last"])) for e in ep], " z max |z| = %.2f" % max([abs(z) for e in ep for z in e["z"]] or [0]))
print("  note's backtest candles mode: 0 fills, status retired; m1 replay trades (stateful): %d" % len(trips))

# =============================================================================================== 4. calendar
print("=" * 100)
print("4. ELIGIBILITY CALENDAR (state at the last candle %s UTC)" % iso(T[-1]))
strat = CLS()
acct0 = {"mem": {}, "perp": {}, "watch": [], "cash": 5000.0}
ctxL = make_ctx(len(T) - 1, acct0, (1.0, 1.0), frozenset())
rL = gates(strat, ctxL)
ug, us = CG[T[-1]][4], CS_[T[-1]][4]
f = strat.fit(ctxL, ug, us)
mu, sd, hl, tst, _ = f
r_now = ug / us
z_now = (r_now - mu) / sd
print("  candle-only state: n_hist=%d ratio_now=%.5f  mu=%.5f  sd=%.5f (%.1f bps of ratio)  hl=%.1f h  t=%.2f  z_now=%+.2f" % (
    min(rL["n_hist"], 480), r_now, mu, sd, sd / r_now * 1e4, hl, tst, z_now))
print("  screens now: hl band %s, t<=-1.0 %s  (a fit that fails a screen blocks entry whatever z does)" % (
    CLS.PARAMS["hl_min"] <= hl <= CLS.PARAMS["hl_max"], tst <= CLS.PARAMS["adf_t"]))
z_hurdle = CLS.PARAMS["z_out"] + CLS.PARAMS["hurdle_mult"] * PAIR_COST * r_now / (sd * 1e4)
print("  trigger: z_in %.1f is binding; cost hurdle alone needs |z| >= %.2f" % (CLS.PARAMS["z_in"], z_hurdle))
for lab, zz in (("UP (short gold / long silver)", CLS.PARAMS["z_in"]), ("DOWN (long gold / short silver)", -CLS.PARAMS["z_in"])):
    lvl = mu + zz * sd
    print("    %-32s ratio >= %.5f" % (lab, lvl) if zz > 0 else "    %-32s ratio <= %.5f" % (lab, lvl),
          " = %+.0f bps (%+.2f%%) from the last close; model gross there = %.0f bps" % (
              (lvl / r_now - 1) * 1e4, (lvl / r_now - 1) * 100, (abs(zz) - CLS.PARAMS["z_out"]) * sd / lvl * 1e4))
print("  (ratio is gold/silver price per contract; the engine's und=True ratio is this x a constant, same z)")

# same state through the live data path (candles + engine bars stitched after the last candle, real PerpHistory)
ph_live = PerpHistory(None, bars, cache)
hg = ph_live.series(G, "mid", "hourly", 480)
hs = ph_live.series(S, "mid", "hourly", 480)
tlive = hg[-1][0]
dG, dS = dict(hg), dict(hs)
tt = sorted(set(dG) & set(dS))
view = {"markets": {}, "by_id": {}, "perp_hist": ph_live,
        "perps": {"P:" + G: {"bid": dG[tlive], "ask": dG[tlive], "cs": 1.0, "open": 1},
                  "P:" + S: {"bid": dS[tlive], "ask": dS[tlive], "cs": 1.0, "open": 1}}}
ctxB = Context(now=tlive, tick=0, bot="P6-02", pod="P6", cfg={}, acct=acct0, equity=5000.0, view=view, history=None, limits={})
fb = strat.fit(ctxB, dG[tlive] / dS[tlive], 1.0)
if fb:
    mu2, sd2, hl2, t2, _ = fb
    r2 = dG[tlive] / dS[tlive]
    print("  live data path  : candles + engine bars through %s (%d stitched hourly bars after the last candle): ratio=%.5f mu=%.5f sd=%.5f hl=%.1f h t=%.2f z=%+.2f; +2sd=%.5f (%+.0f bps), -2sd=%.5f (%+.0f bps)" % (
        iso(tlive), sum(1 for t_ in tt if t_ > T[-1]), r2, mu2, sd2, hl2, t2, (r2 - mu2) / sd2, mu2 + 2 * sd2,
        ((mu2 + 2 * sd2) / r2 - 1) * 1e4, mu2 - 2 * sd2, ((mu2 - 2 * sd2) / r2 - 1) * 1e4))
else:
    print("  live data path  : fit returns None")

for k_ in (G, S):
    cc = {r[0]: r[4] for r in cache["candles"][k_]}
    d_ = [(bb[1] / cc[bb[0]] - 1) * 1e4 for bb in bars[k_] if bb[0] in cc and int(bb[0]) % 3600 == 0]
    print("  stitch check %s: engine bar mid vs candle close at the %d on-the-hour overlaps: mean %+.1f bps, min %+.1f, max %+.1f (live fit mixes the two series after the last candle; the replay uses candles only)" % (
        k_, len(d_), sum(d_) / len(d_), min(d_), max(d_)))
print()
print("  Hour-by-hour eligibility, next 120 hourly ticks after the last candle (weekend window + history screens only):")
rows = {}
for k in range(1, 121):
    t = T[-1] + 3600 * k
    key = "day %d (%s - %s)" % ((k - 1) // 24 + 1, dow(T[-1] + 3600 * (24 * ((k - 1) // 24) + 1))[4:], dow(T[-1] + 3600 * 24 * ((k - 1) // 24 + 1))[4:])
    e = (H2W(t) >= CLS.PARAMS["no_entry_hours"]) and (len(T) + k >= CLS.PARAMS["min_bars"])
    rows.setdefault(key, [0, 0])
    rows[key][0] += 1
    rows[key][1] += e
n_el = 0
for key, (n, e) in rows.items():
    n_el += e
    print("    %-34s ticks %2d  entry-eligible %2d  blocked %2d" % (key, n, e, n - e))
last_el = max(T[-1] + 3600 * k for k in range(1, 121) if H2W(T[-1] + 3600 * k) >= CLS.PARAMS["no_entry_hours"])
print("  eligible hours: %d of 120; 24 h blocks with at least one eligible hour: %d of %d (the last block only until %s)" % (
    n_el, sum(1 for v in rows.values() if v[1] > 0), len(rows), dow(last_el)))
born = json.load(open(R / "data/accounts/P6-02.json"))["born"]
ret = born + 5 * 86400
print("  Referee idle clock: P6-02 born %s UTC, +5 days = %s UTC; last entry-eligible tick before it: %s (hrs to close = %.1f)" % (
    iso(born), iso(ret), dow(last_el), H2W(last_el)))
print("  A round trip needs the exit too: weekend flat triggers at hours_to_weekend < 2 (Fri 20:00-21:00 UTC), so any trade entered by Fri 12-25 16:00 UTC is closed by then; the entry fill is what resets the idle clock.")
elig_hours = A["eligible_after_weekend_window"]
lam = len(ep) / elig_hours
rem = n_el
import math as _m
print("  crude base rate (in-sample, autocorrelated, n tiny): %d episodes / %d eligible replay hours = %.5f per hour; x %d eligible hours left = %.2f expected episodes, P(>=1) = %.0f%%" % (
    len(ep), elig_hours, lam, rem, lam * rem, 100 * (1 - _m.exp(-lam * rem))))
lamc = len(cl) / elig_hours
print("  same with clusters as the unit (%d cluster / %d eligible hours): expected %.2f, P(>=1) = %.0f%%. Exact Poisson 95%% interval for k=1 event: 0.03 to 5.57 events per %d eligible hours, i.e. the data cannot tell 'rare' from 'every few days'" % (
    len(cl), elig_hours, lamc * rem, 100 * (1 - _m.exp(-lamc * rem)), elig_hours))
print("  the same rate within the 2nd (OOS) half only: %d episodes / %d eligible hours" % (
    sum(1 for e in ep if e["first"] >= MIDT), C["eligible_after_weekend_window"]))

# =============================================================================================== 5. sensitivity
print("=" * 100)
print("5. SENSITIVITY (the one run): drop weekend-flat candles from the fit")
flat = set()
inwin = 0
for a, b in zip(T, T[1:]):
    if b - a != 3600:
        continue
    if H2W(b - 1) == 0.0:                            # candle b covers (b-1h, b]; inside Fri 22:00 to Sun 23:00 UTC
        inwin += 1
        if CG[b][4] == CG[a][4] and CS_[b][4] == CS_[a][4]:
            flat.add(b)
allflat = sum(1 for a, b in zip(T, T[1:]) if CG[b][4] == CG[a][4] and CS_[b][4] == CS_[a][4])
print("  candles inside the Fri 22:00 to Sun 23:00 UTC closure: %d; of those with BOTH hourly mids unchanged: %d; both-unchanged candles anywhere: %d" % (inwin, len(flat), allflat))
recs2, trips2, open2, mism2, _ = run(drop=frozenset(flat))
F2 = funnel(recs2)
same = (F2 == funnel(recs)) and [(x["t_in"], x["t_out"], round(x["net"], 6)) for x in trips2] == [(x["t_in"], x["t_out"], round(x["net"], 6)) for x in trips]
print("  removed %d candles. entry hours %d vs %d, episodes %d vs %d, round trips %d vs %d, net %+.1f vs %+.1f bps. Identical result: %s" % (
    len(flat), F2["pass_cost_hurdle"], A["pass_cost_hurdle"], len(episodes(recs2)), len(ep), len(trips2), len(trips),
    sum(x["net"] for x in trips2), sum(x["net"] for x in trips), same))
print("  Reading: the perps trade through the weekend here (gold and silver print non-flat hourly candles on Saturday and Sunday), so there is nothing to strip and the sensitivity is a null by construction. No substitute variant was run.")

# invariance (not a parameter): the contract-size scale must not change anything
recs3, trips3, _, _, _ = run(cs=(0.001, 0.01))
inv = [(x["t_in"], x["t_out"]) for x in trips3] == [(x["t_in"], x["t_out"]) for x in trips] and funnel(recs3) == funnel(recs)
print("  scale-invariance check (cs gold 0.001, silver 0.01 instead of 1, 1): identical funnel and trades: %s" % inv)
assert inv
print("=" * 100)
