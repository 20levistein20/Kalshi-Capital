#!/usr/bin/env python3
"""P2 mean-anchor study (2026-12-21): z7 vs z14 vs blended anchor on Brent-WTI hourly candles.

Read-only: reads data/cache/perp_candles.json, prints to stdout.  Run:
    python3 research/notes/p2_anchor_replay.py > research/notes/p2_anchor_replay.out.txt
No Kalshi calls, no writes under data/.  Every figure in the note is printed by this script.

Conventions (all stated in the note):
  * candle ts = END of the hourly period; the close stamped T is known at T. Underlying = close / cs, cs 0.01.
  * joint series = bars where Brent and WTI both have a candle; bad prints removed by a MAD step filter
    (spike = a step with |ds| > 6*MAD(ds) whose next step is also > 6*MAD(ds) and of opposite sign).
  * window for variant w in {168, 336}: the last w joint bars BEFORE t plus the bar t (w+1 points, as the parent
    does: n history bars + s_now).  A signal at t uses closes up to t only.
  * OU fit = the parent's fit_ (OLS ds = a + b s), same validity tests; half-life in hourly bars (= hours),
    bounds hl in [2, 120] h (parent 4..240 half-hour bars).
"""
import json
import math
import statistics as st
import sys
from datetime import datetime, timezone

CANDLES = "/home/claude/kalshi-capital/data/cache/perp_candles.json"
A, B = "KXBRENTFUTURE", "KXWTIFUTURE"
# MODE strict: z14 only where 336 prior bars exist. MODE expanding: for bars with 168..335 prior bars the "14-day"
# window is every bar available (so z14 == z7 at the first usable bar and they diverge as history grows).
MODE = sys.argv[1] if len(sys.argv) > 1 else "strict"
print("MODE =", MODE)
CS = {A: 0.01, B: 0.01}
W7, W14 = 168, 336
P = dict(z_in=2.0, z_out=0.3, z_stop=4.0, hl_min=2.0, hl_max=120.0, t_max=-1.5, hold_hl=3.0, margin=1.1,
         cool_h=8.0)
FEE_BPS, SPREAD_BPS = 12.0, 5.0
LEG_RT_BPS = 2 * FEE_BPS + SPREAD_BPS          # 29 bps per leg round trip (parent: ctx.perp_cost_bps)
RT_BPS = 2 * LEG_RT_BPS                         # 58 bps of notional for both legs
HZ = (1, 6, 24)


def fmt(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%M")


def clock(ts):
    days = int(ts // 86400)
    return (days + 3) % 7, (ts % 86400) / 3600.0       # Monday = 0, hour UTC


# ------------------------------------------------------------------ data
raw = json.load(open(CANDLES))["candles"]
cl = {k: {r[0]: r[4] / CS[k] for r in raw[k]} for k in (A, B)}
joint = sorted(set(cl[A]) & set(cl[B]))
S0 = [(t, cl[A][t] - cl[B][t], 0.5 * (cl[A][t] + cl[B][t])) for t in joint]
print("=== DATA ===")
print("Brent candles %d, WTI candles %d, joint %d, first %s, last %s" % (len(cl[A]), len(cl[B]), len(joint),
                                                                       fmt(joint[0]), fmt(joint[-1])))
ds = [S0[i + 1][1] - S0[i][1] for i in range(len(S0) - 1)]
med = st.median(ds)
mad = st.median([abs(x - med) for x in ds])
print("steps %d, median ds %.3f, MAD %.3f, 6*MAD %.3f, max|ds| %.2f" % (len(ds), med, mad, 6 * mad, max(abs(x) for x in ds)))
flag = [i for i, x in enumerate(ds) if abs(x - med) > 6 * mad]
print("steps with |ds-med| > 6 MAD: %d  (%.1f%% of steps)" % (len(flag), 100.0 * len(flag) / len(ds)))
spikes = set()
for i in flag:
    if i + 1 in flag and ds[i] * ds[i + 1] < 0:
        spikes.add(i + 1)                                   # bar i+1 is the bad print
bad_bar_ts = sorted(S0[i][0] for i in spikes)
print("spike bars (a flagged step followed by a flagged step of opposite sign): %s" % [fmt(t) for t in bad_bar_ts])
for i in sorted(spikes):
    print("   %s: spread before %.2f, at %.2f, after %.2f; steps %.2f then %.2f" % (
        fmt(S0[i][0]), S0[i - 1][1], S0[i][1], S0[i + 1][1], ds[i - 1], ds[i]))
lone = [i for i in flag if not ((i + 1 in flag and ds[i] * ds[i + 1] < 0) or (i - 1 in flag and ds[i] * ds[i - 1] < 0))]
print("flagged steps NOT part of a spike pair (legit big moves, kept): %s" % [(fmt(S0[i + 1][0]), round(ds[i], 2)) for i in lone])
S = [(t, s, p) for i, (t, s, p) in enumerate(S0) if i not in spikes]
T = [x[0] for x in S]
SS = [x[1] for x in S]
PX = [x[2] for x in S]
IDX = {t: i for i, t in enumerate(T)}
print("joint bars after dropping spike bars: %d; weekly-gap steps (>=24h): %d" % (
    len(S), sum(1 for i in range(len(T) - 1) if T[i + 1] - T[i] >= 24 * 3600)))
print("spread level: min %.2f max %.2f mean %.2f; leg mid price mean %.1f $/bbl (min %.1f max %.1f)" % (
    min(SS), max(SS), sum(SS) / len(SS), sum(PX) / len(PX), min(PX), max(PX)))
print("round trip cost: fee %.0f bps/fill, spread %.0f bps => per leg %.0f, two legs %.0f bps of notional" % (
    FEE_BPS, SPREAD_BPS, LEG_RT_BPS, RT_BPS))
print("   in $/bbl of spread at leg price 85: %.3f ; at the sample mean leg price %.1f: %.3f" % (
    RT_BPS * 1e-4 * 85, sum(PX) / len(PX), RT_BPS * 1e-4 * sum(PX) / len(PX)))
print("   parent gate needs gain >= %.2f x %d = %.1f bps = %.3f $/bbl at 85" % (P["margin"], RT_BPS, P["margin"] * RT_BPS,
                                                                                P["margin"] * RT_BPS * 1e-4 * 85))


# ------------------------------------------------------------------ OU fit (parent fit_ with hourly bounds)
def fit(s):
    m = len(s) - 1
    x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
    mx, my = sum(x) / m, sum(y) / m
    sxx = sum((v - mx) ** 2 for v in x)
    if sxx <= 1e-12:
        return None
    b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
    a = my - b * mx
    sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
    rv = sse / max(1, m - 2)
    if rv <= 0 or b >= 0:
        return None
    t = b / math.sqrt(rv / sxx)
    phi = 1.0 + b
    if not (0.0 < phi < 1.0) or t > P["t_max"]:
        return None
    hl = math.log(2.0) / -math.log(phi)
    mu = -a / b
    sd = math.sqrt(rv / (1.0 - phi * phi))
    ms = sum(s) / len(s)
    ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
    if abs(mu - ms) > 2.0 * ssd or sd <= 0:
        return None
    return {"hl": hl, "mu": mu, "sd": sd, "t": t, "wmean": ms, "wsd": ssd}


rows = []     # one per bar index i >= W7
for i in range(W7, len(T)):
    f7 = fit(SS[i - W7:i + 1])
    f14 = fit(SS[i - W14:i + 1]) if i >= W14 else (fit(SS[0:i + 1]) if MODE == "expanding" else None)
    rows.append({"i": i, "t": T[i], "s": SS[i], "px": PX[i], "f7": f7, "f14": f14})
print("\n=== FIT AVAILABILITY ===")
n7 = sum(1 for r in rows if r["f7"])
print("bars with >=168 prior bars: %d (first %s); usable 7d fit: %d; bars with >=336 prior bars: %d; usable 14d fit (%s): %d" % (
    len(rows), fmt(rows[0]["t"]), n7, sum(1 for r in rows if r["i"] >= W14), MODE, sum(1 for r in rows if r["f14"])))
common = [r for r in rows if r["f7"] and r["f14"]]
print("COMMON SET (both fits usable, hl_ok for both): %d bars, %s to %s" % (len(common), fmt(common[0]["t"]), fmt(common[-1]["t"])))
for r in common:
    f7, f14 = r["f7"], r["f14"]
    r["z7"] = (r["s"] - f7["mu"]) / f7["sd"]
    r["z14"] = (r["s"] - f14["mu"]) / f14["sd"]
    r["mub"] = 0.5 * (f7["mu"] + f14["mu"])
    r["zb"] = (r["s"] - r["mub"]) / f7["sd"]
    r["hl_ok7"] = P["hl_min"] <= f7["hl"] <= P["hl_max"]
    r["hl_ok14"] = P["hl_min"] <= f14["hl"] <= P["hl_max"]
print("hl ok (2..120 h) on common set: 7d %d, 14d %d, both %d" % (
    sum(r["hl_ok7"] for r in common), sum(r["hl_ok14"] for r in common), sum(r["hl_ok7"] and r["hl_ok14"] for r in common)))
print("median 7d: mu %.2f sd %.3f hl %.1f h | median 14d: mu %.2f sd %.3f hl %.1f h | median |mu7-mu14| %.3f, max %.3f" % (
    st.median(r["f7"]["mu"] for r in common), st.median(r["f7"]["sd"] for r in common), st.median(r["f7"]["hl"] for r in common),
    st.median(r["f14"]["mu"] for r in common), st.median(r["f14"]["sd"] for r in common), st.median(r["f14"]["hl"] for r in common),
    st.median(abs(r["f7"]["mu"] - r["f14"]["mu"]) for r in common), max(abs(r["f7"]["mu"] - r["f14"]["mu"]) for r in common)))
print("median (mu7-mu14)/sd7: %.2f ; share of bars with |mu7-mu14| > 1 sd7: %.1f%% ; > 2 sd7: %.1f%%" % (
    st.median((r["f7"]["mu"] - r["f14"]["mu"]) / r["f7"]["sd"] for r in common),
    100.0 * sum(abs(r["f7"]["mu"] - r["f14"]["mu"]) > r["f7"]["sd"] for r in common) / len(common),
    100.0 * sum(abs(r["f7"]["mu"] - r["f14"]["mu"]) > 2 * r["f7"]["sd"] for r in common) / len(common)))

spans7 = sorted((T[r["i"]] - T[r["i"] - W7]) / 86400.0 for r in rows)
spans14 = sorted((T[r["i"]] - T[r["i"] - W14]) / 86400.0 for r in rows if r["i"] >= W14)
print("calendar span of the 168-bar window: median %.1f days (min %.1f, max %.1f); of the 336-bar window: median %.1f days (min %.1f, max %.1f)" % (
    st.median(spans7), spans7[0], spans7[-1], st.median(spans14), spans14[0], spans14[-1]))
print("max |z| on the common set: z7 %.2f, z14 %.2f, blend %.2f ; hours with |z7-z14| > 1: %d of %d ; hours with opposite signs and both |z|>=1: %d ; both >=1.5 and opposite: %d" % (
    max(abs(r["z7"]) for r in common), max(abs(r["z14"]) for r in common), max(abs(r["zb"]) for r in common),
    sum(abs(r["z7"] - r["z14"]) > 1 for r in common), len(common),
    sum(r["z7"] * r["z14"] < 0 and min(abs(r["z7"]), abs(r["z14"])) >= 1 for r in common),
    sum(r["z7"] * r["z14"] < 0 and min(abs(r["z7"]), abs(r["z14"])) >= 1.5 for r in common)))
print("z7 on its own over all %d bars with >=168 prior bars (%s to %s): hours |z7|>=2: %d, max |z7| %.2f" % (
    sum(1 for r in rows if r["f7"]), fmt(rows[0]["t"]), fmt(rows[-1]["t"]),
    sum(1 for r in rows if r["f7"] and abs((r["s"] - r["f7"]["mu"]) / r["f7"]["sd"]) >= 2),
    max(abs((r["s"] - r["f7"]["mu"]) / r["f7"]["sd"]) for r in rows if r["f7"])))

# weekly means (context)
print("\n=== spread weekly mean (ISO week of bar end), spike bar excluded ===")
wk = {}
for t, s in zip(T, SS):
    wk.setdefault(datetime.fromtimestamp(t, timezone.utc).isocalendar()[1], []).append(s)
for w, v in sorted(wk.items()):
    print("W%d n %3d mean %.2f sd %.2f" % (w, len(v), sum(v) / len(v), st.pstdev(v)))

VAR = [("z7", "z7"), ("z14", "z14"), ("blend", "zb")]

# ------------------------------------------------------------------ (a) disagreement
print("\n=== (a) AGREEMENT OF z7 AND z14 AT |z|>=2 (common set, %d bars) ===" % len(common))


def sg(z):
    return 0 if abs(z) < 2 else (1 if z > 0 else -1)


cnt = {"both>=2 same sign": 0, "both>=2 OPPOSITE sign": 0, "only z7>=2": 0, "only z14>=2": 0}
only7_opp = only14_opp = 0
ex7, ex14 = [], []
for r in common:
    a, b = sg(r["z7"]), sg(r["z14"])
    if a and b:
        cnt["both>=2 same sign" if a == b else "both>=2 OPPOSITE sign"] += 1
    elif a:
        cnt["only z7>=2"] += 1
        only7_opp += (r["z14"] * r["z7"] < 0)
    elif b:
        cnt["only z14>=2"] += 1
        only14_opp += (r["z14"] * r["z7"] < 0)
    if a:
        ex7.append(abs(r["z7"]) - 2)
    if b:
        ex14.append(abs(r["z14"]) - 2)
tot = sum(cnt.values())
print("hours with |z7|>=2 or |z14|>=2: %d" % tot)
for k, v in cnt.items():
    print("   %-24s %3d" % (k, v))
print("   of 'only z7>=2' hours, z14 has the OPPOSITE sign (|z14|<2): %d ; of 'only z14>=2', z7 opposite sign (|z7|<2): %d" % (only7_opp, only14_opp))
print("hours |z7|>=2: %d ; |z14|>=2: %d ; |zblend|>=2: %d" % (len(ex7), len(ex14), sum(abs(r["zb"]) >= 2 for r in common)))


def desc(v):
    if not v:
        return "n=0"
    v = sorted(v)
    return "n=%d mean %.2f median %.2f p90 %.2f max %.2f" % (len(v), sum(v) / len(v), st.median(v), v[int(0.9 * (len(v) - 1))], v[-1])


print("excess |z|-2 when |z7|>=2:  " + desc(ex7))
print("excess |z|-2 when |z14|>=2: " + desc(ex14))
exb = [abs(r["zb"]) - 2 for r in common if abs(r["zb"]) >= 2]
print("excess |z|-2 when |zb|>=2:  " + desc(exb))
bothz = [r for r in common if sg(r["z7"]) and sg(r["z14"])]
if bothz:
    print("on hours where both >=2: mean |z7|-|z14| = %.2f" % (sum(abs(r["z7"]) - abs(r["z14"]) for r in bothz) / len(bothz)))
print("\nlist of every common-set hour with |z7|>=2 or |z14|>=2 or |zb|>=2:")
print("  time(end)    s     mu7   sd7   mu14  sd14  mub   z7     z14    zb    hl7  hl14")
for r in common:
    if max(abs(r["z7"]), abs(r["z14"]), abs(r["zb"])) >= 2:
        print("  %s %5.2f %5.2f %5.2f %5.2f %5.2f %5.2f %6.2f %6.2f %6.2f %5.1f %5.1f" % (
            fmt(r["t"]), r["s"], r["f7"]["mu"], r["f7"]["sd"], r["f14"]["mu"], r["f14"]["sd"], r["mub"], r["z7"], r["z14"], r["zb"],
            r["f7"]["hl"], r["f14"]["hl"]))

# ------------------------------------------------------------------ (b) entries and forward changes


def fwd(r, h, sign):
    """spread change over h hours (exact timestamp), signed in the reversion direction (sign = -sign(z))."""
    t2 = r["t"] + h * 3600
    if t2 not in IDX:
        return None
    return sign * (SS[IDX[t2]] - r["s"])


def run_variant(name, key, use_hl):
    """State machine with the parent's rules, ungated by cost: flat -> entry on |z| in [2,4) with a valid fit,
    exit on take profit / stop / time stop / fit lost / Friday 20Z flatten, cooldown 8 h after a non-TP exit."""
    ent, cool, pos = [], 0.0, None
    sig_hours = []
    for r in common:
        z = r[key]
        hl = (r["f7"]["hl"] if use_hl == 7 else r["f14"]["hl"])
        hlok = P["hl_min"] <= hl <= P["hl_max"]
        wd, hr = clock(r["t"])
        if abs(z) >= P["z_in"] and abs(z) < P["z_stop"] and hlok:
            sig_hours.append(r)
        if pos:
            side = pos["side"]
            held = (r["t"] - pos["t0"]) / 3600.0
            why = None
            if wd == 4 and hr >= 20.0:
                why = "friday flatten"
            elif side * z > -P["z_out"]:
                why = "take profit"
            elif -side * z > P["z_stop"]:
                why = "stop z"
            elif held > P["hold_hl"] * pos["hl"]:
                why = "time stop"
            if why:
                pos["exit_t"], pos["exit_s"], pos["why"] = r["t"], r["s"], why
                if why not in ("take profit",):
                    cool = r["t"] + P["cool_h"] * 3600
                ent.append(pos)
                pos = None
            continue
        if abs(z) >= P["z_in"] and abs(z) < P["z_stop"] and hlok and r["t"] >= cool and not (wd == 4 and hr >= 16.0):
            side = -1 if z > 0 else 1
            sd = {"z7": r["f7"]["sd"], "z14": r["f14"]["sd"], "zb": r["f7"]["sd"]}[key]
            mu = {"z7": r["f7"]["mu"], "z14": r["f14"]["mu"], "zb": r["mub"]}[key]
            dev = abs(r["s"] - mu)
            gain_bps = (1.0 - P["z_out"] / abs(z)) * dev / r["px"] * 1e4
            pos = {"r": r, "t0": r["t"], "side": side, "hl": hl, "z": z, "s0": r["s"], "px": r["px"], "dev": dev, "sd": sd,
                   "gain_bps": gain_bps, "pass": gain_bps >= P["margin"] * RT_BPS}
    unfinished = 1 if pos else 0
    return ent, unfinished, sig_hours


res = {}
for name, key in VAR:
    ent, unf, sig = run_variant(name, key, 14 if name == "z14" else 7)
    res[name] = (ent, unf, sig)

print("\n=== (b) ENTRIES (state machine, |z| in [2,4), fit valid, hl in [2,120] h, no entry Fri>=16Z, cool 8 h) ===")
print("signal hours (|z| in [2,4) and hl ok, regardless of position): z7 %d, z14 %d, blend %d" % tuple(len(res[n][2]) for n, _ in VAR))
for name, key in VAR:
    ent, unf, sig = res[name]
    print("%-6s entries %d (unfinished at data end: %d); passing parent cost gate: %d" % (name, len(ent), unf, sum(e["pass"] for e in ent)))

CAP = {}


def cost_bbl(px):
    return RT_BPS * 1e-4 * px


print("\nforward spread change, signed in the reversion direction, per entry (cost = %d bps of notional = $/bbl at the leg price)" % RT_BPS)
for name, key in VAR:
    ent, unf, sig = res[name]
    print("\n-- %s : %d entries --" % (name, len(ent)))
    print("  entry(end)   side  z     s     mu_anchor sd    px    cost$/bbl  fwd1   fwd6   fwd24  | gross bps 1/6/24 | net bps 1/6/24 | gate")
    for e in ent:
        r = e["r"]
        mu = {"z7": r["f7"]["mu"], "z14": r["f14"]["mu"], "zb": r["mub"]}[key]
        f = [fwd(r, h, e["side"]) for h in HZ]
        g = [None if x is None else x / r["px"] * 1e4 for x in f]
        n = [None if x is None else x - RT_BPS for x in g]
        sf = lambda v, w=6, d=2: ("%*.*f" % (w, d, v)) if v is not None else " " * (w - 2) + "NA"
        print("  %s %+d  %5.2f %5.2f %5.2f     %4.2f %5.1f  %5.2f    %s %s %s | %s %s %s | %s %s %s | %s" % (
            fmt(r["t"]), e["side"], e["z"], r["s"], mu, e["sd"], r["px"], cost_bbl(r["px"]),
            sf(f[0]), sf(f[1]), sf(f[2]), sf(g[0], 6, 0), sf(g[1], 6, 0), sf(g[2], 6, 0), sf(n[0], 6, 0), sf(n[1], 6, 0), sf(n[2], 6, 0),
            "PASS" if e["pass"] else "fail (gain %.0f bps < %.0f)" % (e["gain_bps"], P["margin"] * RT_BPS)))
    print("  per-horizon summary over the entries that have the horizon (mean gross bps, mean net bps, #net>0):")
    for k, h in enumerate(HZ):
        gs = [fwd(e["r"], h, e["side"]) / e["r"]["px"] * 1e4 for e in ent if fwd(e["r"], h, e["side"]) is not None]
        fs = [fwd(e["r"], h, e["side"]) for e in ent if fwd(e["r"], h, e["side"]) is not None]
        if gs:
            print("   h=%2d n=%d  mean fwd %+.3f $/bbl  gross %+.1f bps  net %+.1f bps  net>0: %d  cost %.3f $/bbl (mean px)" % (
                h, len(gs), sum(fs) / len(fs), sum(gs) / len(gs), sum(gs) / len(gs) - RT_BPS, sum(1 for x in gs if x - RT_BPS > 0),
                cost_bbl(sum(e["px"] for e in ent) / len(ent))))
    print("  simulated round trips with the parent's exits (exit at the close of the exit bar; gross = signed spread move / leg px):")
    nets = []
    for e in ent:
        gross = e["side"] * (e["exit_s"] - e["s0"]) / e["px"] * 1e4 if "exit_t" in e else None
        if gross is None:
            continue
        nets.append(gross - RT_BPS)
        print("   %s -> %s %-14s held %5.1f h  gross %+6.1f bps  net %+6.1f bps" % (
            fmt(e["t0"]), fmt(e["exit_t"]), e["why"], (e["exit_t"] - e["t0"]) / 3600, gross, gross - RT_BPS))
    if nets:
        print("   sim totals: n %d, mean net %+.1f bps, winners (net>0) %d, take-profit exits %d" % (
            len(nets), sum(nets) / len(nets), sum(1 for x in nets if x > 0), sum(1 for e in ent if e.get("why") == "take profit")))

# ------------------------------------------------------------------ (c) cost gate
print("\n=== (c) COST GATE vs z_in ===")
print("gate: (1 - 0.3/|z|) * |s-mu| >= %.1f x %d bps of notional => |z| >= 0.3 + %.1f bps * px / sd ; z_in = 2.0" % (P["margin"], RT_BPS, P["margin"] * RT_BPS))
for name, key in VAR:
    use = 14 if name == "z14" else 7
    z_ge2 = [r for r in common if abs(r[key]) >= 2]
    z_in = [r for r in z_ge2 if abs(r[key]) < P["z_stop"]]
    zin_hl = [r for r in z_in if P["hl_min"] <= (r["f14"]["hl"] if use == 14 else r["f7"]["hl"]) <= P["hl_max"]]

    def passes(r):
        sd = r["f14"]["sd"] if name == "z14" else r["f7"]["sd"]
        mu = r["f14"]["mu"] if name == "z14" else (r["mub"] if name == "blend" else r["f7"]["mu"])
        z = r[key]
        gain = (1 - P["z_out"] / abs(z)) * abs(r["s"] - mu) / r["px"] * 1e4
        return gain >= P["margin"] * RT_BPS

    def zgate(r):
        sd = r["f14"]["sd"] if name == "z14" else r["f7"]["sd"]
        return P["z_out"] + P["margin"] * RT_BPS * 1e-4 * r["px"] / sd

    print("\n-- %s --" % name)
    print("   hours |z|>=2: %d ; in [2,4): %d ; and hl ok: %d ; of these pass the cost gate: %d (%d of the %d |z|>=2 hours before hl/z_stop filters)" % (
        len(z_ge2), len(z_in), len(zin_hl), sum(passes(r) for r in zin_hl), sum(passes(r) for r in z_ge2), len(z_ge2)))
    zg = [zgate(r) for r in common]
    print("   required |z| to pass the gate (all %d common hours): median %.2f, p10 %.2f, p90 %.2f, min %.2f, max %.2f; hours where required |z| > 2.0 (gate stricter than z_in): %.1f%%; > 4 (never fillable): %.1f%%" % (
        len(zg), st.median(zg), sorted(zg)[int(0.1 * (len(zg) - 1))], sorted(zg)[int(0.9 * (len(zg) - 1))], min(zg), max(zg),
        100.0 * sum(x > 2.0 for x in zg) / len(zg), 100.0 * sum(x >= 4.0 for x in zg) / len(zg)))
    sds = [(r["f14"]["sd"] if name == "z14" else r["f7"]["sd"]) for r in common]
    print("   fitted sd over common hours: median %.3f, p10 %.3f, p90 %.3f; sd needed for the gate to pass at |z|=2: %.3f $/bbl at px 85 (%.3f at the sample mean px)" % (
        st.median(sds), sorted(sds)[int(0.1 * (len(sds) - 1))], sorted(sds)[int(0.9 * (len(sds) - 1))],
        P["margin"] * RT_BPS * 1e-4 * 85 / (2 - P["z_out"]), P["margin"] * RT_BPS * 1e-4 * (sum(PX) / len(PX)) / (2 - P["z_out"])))
    fails = [r for r in zin_hl if not passes(r)]
    print("   z_in-qualifying hours that FAIL the gate: %d of %d" % (len(fails), len(zin_hl)))

# ------------------------------------------------------------------ effective sample size
print("\n=== EPISODES (signal hours in [2,4) with hl ok; distinct episodes separated by >= 24 h) ===")


def episodes(hrs, gap=24 * 3600):
    hrs = sorted(hrs)
    out = []
    for t in hrs:
        if not out or t - out[-1][-1] >= gap:
            out.append([t])
        else:
            out[-1].append(t)
    return out


for name, key in VAR:
    use = 14 if name == "z14" else 7
    sig = res[name][2]
    ep = episodes([r["t"] for r in sig])
    gp = []
    for r in sig:
        sd = r["f14"]["sd"] if name == "z14" else r["f7"]["sd"]
        mu = r["f14"]["mu"] if name == "z14" else (r["mub"] if name == "blend" else r["f7"]["mu"])
        z = r[key]
        if (1 - P["z_out"] / abs(z)) * abs(r["s"] - mu) / r["px"] * 1e4 >= P["margin"] * RT_BPS:
            gp.append(r["t"])
    ep2 = episodes(gp)
    print("%-6s signal hours %d -> episodes %d: %s | gate-passing hours %d -> episodes %d: %s" % (
        name, len(sig), len(ep), ["%s..%s(%dh)" % (fmt(e[0]), fmt(e[-1]), len(e)) for e in ep], len(gp), len(ep2),
        ["%s..%s" % (fmt(e[0]), fmt(e[-1])) for e in ep2]))
    # state-machine entries per episode
    ent = res[name][0]
    eps_with_entry = len({next(i for i, e in enumerate(ep) if e[0] <= x["t0"] <= e[-1]) for x in ent if any(e[0] <= x["t0"] <= e[-1] for e in ep)})
    print("       entries %d fall in %d distinct episodes" % (len(ent), eps_with_entry))

# false entries: one number per variant, same definition for all
print("\n=== FALSE ENTRIES (same definition for all variants): entry whose net-of-cost forward change is <= 0 ===")
for name, key in VAR:
    ent = res[name][0]
    line = []
    for h in HZ:
        v = [(fwd(e["r"], h, e["side"]) / e["r"]["px"] * 1e4 - RT_BPS) for e in ent if fwd(e["r"], h, e["side"]) is not None]
        gv = [(fwd(e["r"], h, e["side"])) for e in ent if fwd(e["r"], h, e["side"]) is not None]
        line.append("h%d: %d/%d net<=0, %d/%d gross<=0" % (h, sum(x <= 0 for x in v), len(v), sum(x <= 0 for x in gv), len(gv)))
    print("%-6s entries %d | %s" % (name, len(ent), " | ".join(line)))

# overlap of entries across variants
print("\n=== OVERLAP of entry timestamps across variants ===")
sets = {n: {e["t0"] for e in res[n][0]} for n, _ in VAR}
for a_, b_ in (("z7", "z14"), ("z7", "blend"), ("z14", "blend")):
    print("%s & %s: %d common entry times (of %d and %d)" % (a_, b_, len(sets[a_] & sets[b_]), len(sets[a_]), len(sets[b_])))
print("\nTOTAL LOOKS: 3 anchors (z7 baseline, z14, blend) x entries/forward at 3 horizons x gate; 2 non-baseline anchors; 2 windowing modes (strict, expanding); 1 hl-bound choice fixed ex ante; no parameter sweeps.")
