"""P6-02 gold/silver ratio funnel. Read-only on data/. Run: python3 research/notes/code/p6_ratio_funnel.py
Replays the bot's own fit() (copied verbatim in maths) on (a) the engine's 30-min bars (what ctx.perp_hist(res='bars')
returns live) and (b) 30 days of hourly candles (what the bot does NOT read). No parameter is tuned; the bot's
PARAMS are used as-is, with bar-count params halved for hourly bars (30-min -> 1h)."""
import json, math, sys, datetime as dt
from pathlib import Path
R = Path(__file__).resolve().parents[3]
P = {"n_bars": 480, "z_in": 2.0, "z_out": 0.4, "z_stop": 4.0, "hl_min": 3.0, "hl_max": 300.0, "hl_stop_mult": 3.0,
     "adf_t": -1.0, "hurdle_mult": 1.5, "min_bars": 96, "max_hold_bars": 336, "flat_hours": 2.0, "no_entry_hours": 6.0}
FEE = json.load(open(R / "config/fund.json"))["perps"]["fees"]["taker_bps"]          # 12.0 bps per fill
mean = lambda x: sum(x) / len(x)

def hours_to_weekend(now):  # verbatim from the bot
    wk = 7 * 86400.0; mon0 = 4 * 86400.0
    w = math.floor((now - mon0) / wk)
    s = mon0 + w * wk + 4 * 86400 + 22 * 3600
    e = mon0 + w * wk + 6 * 86400 + 23 * 3600
    if now >= e: s += wk
    elif now >= s: return 0.0
    return (s - now) / 3600.0

def ou_fit(ratio):  # verbatim maths of GoldSilverRatio.fit after the length check; returns (reason, mu, sd, hl, t)
    x, dx = ratio[:-1], [b - a for a, b in zip(ratio, ratio[1:])]
    n = len(x); mx, md = mean(x), mean(dx)
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx <= 0: return ("sxx0",)
    b = sum((a - mx) * (d - md) for a, d in zip(x, dx)) / sxx
    a0 = md - b * mx
    res = [d - (a0 + b * a) for a, d in zip(x, dx)]
    s2 = sum(r * r for r in res) / max(n - 2, 1); se = math.sqrt(s2 / sxx)
    if b >= 0 or se <= 0 or 1.0 + b <= 0: return ("not_mr", b, se)
    phi = 1.0 + b
    return ("ok", -a0 / b, math.sqrt(s2 / max(1.0 - phi * phi, 1e-9)), math.log(2.0) / -math.log(phi), b / se)

bars = json.load(open(R / "data/meta/perp_bars.json"))
cand = json.load(open(R / "data/cache/perp_candles.json"))["candles"]
spread = json.load(open(R / "data/meta/perp_tape.json"))["_spread"]
cs = {"KXGOLDPERP": 0.01, "KXSILVERPERP": 0.01}   # ratio is scale-free; cs cancels, kept for clarity

out = {}
# ---- (a) live path: res='bars', n=480 -> only what the engine has recorded
bg, bs = bars["KXGOLDPERP"], bars["KXSILVERPERP"]
ts = sorted({r[0] for r in bg} & {r[0] for r in bs})
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
out["bars_available"] = len(ts); out["bars_first"] = iso(ts[0]); out["bars_last"] = iso(ts[-1])
out["bars_open_flags_all_1"] = all(r[4] == 1 for r in bg + bs)
out["min_bars_needed"] = P["min_bars"]
out["bars_short_by"] = P["min_bars"] - len(ts)
out["bars_96th_bar_at"] = iso(ts[0] + 95 * 1800)
ratio_b = [dict((r[0], r[1]) for r in bg)[t] / dict((r[0], r[1]) for r in bs)[t] for t in ts]
out["fit_on_bars_if_min_bars_were_waived"] = ou_fit(ratio_b)[0] if len(ratio_b) > 3 else "n/a"
if len(ratio_b) > 3:
    f = ou_fit(ratio_b); out["fit_on_bars_detail"] = [round(v, 5) if isinstance(v, float) else v for v in f]
# live bar-by-bar replay: how many of the bot's 30-min slow ticks would have passed the min_bars check
out["replay_ticks_blocked_by_min_bars"] = sum(1 for i in range(len(ts)) if i + 1 < P["min_bars"])
out["replay_ticks_total"] = len(ts)

# ---- (b) hourly candles (30 d): what the ratio did
g = {r[0]: r[4] for r in cand["KXGOLDPERP"]}; s = {r[0]: r[4] for r in cand["KXSILVERPERP"]}
T = sorted(set(g) & set(s)); R_ = [g[t] / s[t] for t in T]; L = [math.log(v) for v in R_]
out["hourly_n"] = len(T); out["hourly_first"] = iso(T[0]); out["hourly_last"] = iso(T[-1])
out["ratio_min_mean_max"] = [round(min(R_), 3), round(mean(R_), 3), round(max(R_), 3)]
out["ratio_last"] = round(R_[-1], 3)
dtc = {}
for a, b in zip(T, T[1:]): dtc[int(b - a)] = dtc.get(int(b - a), 0) + 1
out["hourly_step_counts_s"] = dtc
# AR(1) on consecutive 1h steps only (trading hours: 24/7 market, 4 gaps dropped)
def ar1(series, tt):
    xs, ds = [], []
    for i in range(len(series) - 1):
        if tt[i + 1] - tt[i] == 3600: xs.append(series[i]); ds.append(series[i + 1] - series[i])
    mx, md = mean(xs), mean(ds); sxx = sum((a - mx) ** 2 for a in xs)
    b = sum((a - mx) * (d - md) for a, d in zip(xs, ds)) / sxx
    a0 = md - b * mx; res = [d - (a0 + b * a) for a, d in zip(xs, ds)]
    s2 = sum(r * r for r in res) / (len(xs) - 2); se = math.sqrt(s2 / sxx)
    hl = math.log(2) / -math.log(1 + b) if -1 < b < 0 else float("inf")
    return {"n": len(xs), "b": b, "t": b / se, "half_life_h": hl, "step_sd_bps": math.sqrt(s2) * 1e4,
            "stationary_sd_pct": (math.sqrt(s2 / max(1 - (1 + b) ** 2, 1e-9)) * 100 if b < 0 else None)}
out["ar1_full_30d_logratio"] = {k: round(v, 4) if isinstance(v, float) else v for k, v in ar1(L, T).items()}
halves = {}
for name, sl in (("first_half", slice(0, len(T) // 2)), ("second_half", slice(len(T) // 2, None))):
    halves[name] = {k: round(v, 3) if isinstance(v, float) else v for k, v in ar1(L[sl], T[sl]).items()}
out["ar1_halves"] = halves
sd_step = math.sqrt(mean([(b - a) ** 2 for a, b in zip(L, L[1:])])) * 1e4
out["hourly_logratio_step_sd_bps"] = round(sd_step, 2)
out["ratio_range_30d_pct"] = round((max(R_) / min(R_) - 1) * 100, 2)

# cost in ratio terms (what the bot computes): 2 x taker fee per leg + full spread per leg, both legs, bps of leg notional
sp_g = spread["KXGOLDPERP"] / (3.67445) * 1e4; sp_s = spread["KXSILVERPERP"] / 4.32955 * 1e4
cg, csv = 2 * FEE + sp_g, 2 * FEE + sp_s
out["cost_bps"] = {"fee_per_fill": FEE, "gold_leg": round(cg, 2), "silver_leg": round(csv, 2), "total_both_legs": round(cg + csv, 2),
                   "hurdle_1.5x": round(1.5 * (cg + csv), 2)}
COST = cg + csv

# ---- bot funnel replayed on hourly closes. Two conventions: "live-equivalent" (window 240 h = 480 half-hours, min 48 h,
# hl 1.5..150 h: same wall-clock span as the live 30-min config) and "harness" (scripts/backtest.py candles mode feeds one
# bar per HOUR, so the bot's own numbers apply unchanged: window 480 h, min 96 h, hl 3..300 h).
def funnel(NB, MINB, HLMIN, HLMAX, z_in=P["z_in"], hurdle=P["hurdle_mult"]):
    F = {k: 0 for k in ("hours_replayed", "pass_hist_len", "blocked_weekend_window", "fit_ok", "pass_hl_band",
                        "pass_adf_t", "abs_z_ge_2", "pass_cost_hurdle")}
    zs = []; entries = []; gross_at_cross = []; hl_seen = []
    for i in range(len(T)):
        F["hours_replayed"] += 1
        if i + 1 < MINB: continue
        F["pass_hist_len"] += 1
        if hours_to_weekend(T[i]) < P["no_entry_hours"]: F["blocked_weekend_window"] += 1; continue
        w = R_[max(0, i + 1 - NB): i + 1]
        f = ou_fit(w)
        if f[0] != "ok": continue
        F["fit_ok"] += 1
        _, mu, sd, hl, tstat = f; hl_seen.append(hl)
        z = (w[-1] - mu) / sd; zs.append(z)
        if not (HLMIN <= hl <= HLMAX): continue
        F["pass_hl_band"] += 1
        if tstat > P["adf_t"]: continue
        F["pass_adf_t"] += 1
        if abs(z) < z_in: continue
        F["abs_z_ge_2"] += 1
        gross = (abs(z) - P["z_out"]) * sd / w[-1] * 1e4
        gross_at_cross.append(gross)
        if gross < hurdle * COST: continue
        F["pass_cost_hurdle"] += 1
        entries.append((i, z, mu, sd, hl, gross))
    F["entries"] = len(entries)
    return F, zs, entries, gross_at_cross, hl_seen

NB, MINB, HLMIN, HLMAX = P["n_bars"] // 2, P["min_bars"] // 2, P["hl_min"] / 2, P["hl_max"] / 2
F, zs, entries, gross_at_cross, hl_seen = funnel(NB, MINB, HLMIN, HLMAX)
out["funnel_hourly_live_equivalent"] = F
F2, zs2, entries2, _, hl2 = funnel(480, 96, 3.0, 300.0)
out["funnel_hourly_harness_convention"] = F2
out["harness_hl_pctiles(10,50,90)"] = [round(sorted(hl2)[int(q * len(hl2))], 1) for q in (.1, .5, .9)] if hl2 else None
az2 = sorted(abs(z) for z in zs2)
out["harness_z_max_abs"] = round(az2[-1], 2) if az2 else None
out["harness_share_z_ge_2"] = round(sum(a >= 2 for a in az2) / max(len(az2), 1), 4)
# z-score distribution under the bot's own fit (all hours where fit ok, ignoring other screens)
az = sorted(abs(z) for z in zs)
out["z_dist_fit_ok"] = {"n": len(az), "max_abs": round(az[-1], 2) if az else None,
                        "p95": round(az[int(.95 * len(az))], 2) if az else None, "share_ge_2": round(sum(a >= 2 for a in az) / max(len(az), 1), 4),
                        "share_ge_1.5": round(sum(a >= 1.5 for a in az) / max(len(az), 1), 4)}
out["hl_hours_seen_pctiles(10,50,90)"] = [round(sorted(hl_seen)[int(q * len(hl_seen))], 1) for q in (.1, .5, .9)] if hl_seen else None
# sd/r in bps and the z needed to clear the hurdle
sds = []
for i in range(NB, len(T), 24):
    f = ou_fit(R_[i - NB:i]); 
    if f[0] == "ok": sds.append(f[2] / R_[i - 1] * 1e4)
out["stationary_sd_bps_of_ratio_median"] = round(sorted(sds)[len(sds) // 2], 1) if sds else None
if sds:
    m = sorted(sds)[len(sds) // 2]; out["z_needed_for_hurdle_at_median_sd"] = round(P["hurdle_mult"] * COST / m + P["z_out"], 2)
    out["gross_bps_at_|z|=2_median_sd"] = round((2 - P["z_out"]) * m, 1)
out["gross_bps_at_crossings"] = [round(x, 1) for x in gross_at_cross[:20]]
# fixed-window ablation (no screens): how often does the rolling |z|>=2 occur with a 240h window, ignoring hl/adf/hurdle
cnt = 0; cnt15 = 0; n_ = 0
for i in range(NB, len(T)):
    w = R_[i - NB + 1: i + 1]; m_, s_ = mean(w), (sum((a - mean(w)) ** 2 for a in w) / (len(w) - 1)) ** .5
    z_ = (w[-1] - m_) / s_; n_ += 1; cnt += abs(z_) >= 2; cnt15 += abs(z_) >= 1.5
out["naive_rolling_z_240h_share_ge2"] = round(cnt / n_, 4); out["naive_rolling_z_240h_share_ge1.5"] = round(cnt15 / n_, 4); out["naive_rolling_n"] = n_

# ---- mini-backtest of the exit logic on the entries the bot would take (bot exits: mean reached, stop z, time stop, weekend flat)
def sim(entries_, cost):
    res = []
    last_exit = -1
    for (i, z, mu, sd, hl, gross) in entries_:
        if i <= last_exit: continue
        side = 1 if z > 0 else -1; j = i; why = "end"
        hold_cap = min(P["hl_stop_mult"] * hl, P["max_hold_bars"] / 2)
        while j + 1 < len(T):
            j += 1; zz = (R_[j] - mu) / sd
            if hours_to_weekend(T[j]) < P["flat_hours"]: why = "weekend"; break
            if side * zz <= P["z_out"]: why = "mean"; break
            if side * zz >= P["z_stop"]: why = "stop"; break
            if (j - i) > hold_cap: why = "time"; break
        pnl = side * (math.log(R_[i]) - math.log(R_[j])) * 1e4 - cost
        res.append((T[i], round(z, 2), why, j - i, round(pnl, 1))); last_exit = j
    return res
tr = sim(entries, COST)
out["minibacktest_trades"] = tr; out["minibacktest_net_bps_sum"] = round(sum(t[4] for t in tr), 1)
print(json.dumps(out, indent=1, default=str))
