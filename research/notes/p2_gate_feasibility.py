#!/usr/bin/env python3
"""P2-03 / P2-04 cost-gate feasibility check (quant verification, desk P2, 2026-12-22).

Question: is the previous quant's claim right that the Brent-WTI native-bar fit sd (~0.128 $/bbl) sits below the
floor implied by the cost gate (~0.142), so P2-03 can never enter, and that entries are rare anyway?

Everything below is read-only. Inputs: data/meta/perp_bars.json (engine 30-min bars), data/cache/perp_candles.json
(hourly candles), config/fund.json. The bots' OWN classes (strategies/p2_spreads/p2_brent_wti_ou_m2.py,
p2_crack_ou_m1.py) are imported and driven through the real engine.sdk.Context with a stub account/view; nothing in
strategies/, engine/, data/ is touched. Run (from anywhere):

    python3 -B research/notes/p2_gate_feasibility.py > research/notes/p2_gate_feasibility.out.txt

Sections: A code facts | B data inventory | C/D prefix replay (Brent-WTI, diesel/RBOB cracks) | E logical feasibility grid |
F native bars vs hourly candles | G hourly proxy sd by window | H model-free excursion bound | I consistency checks.
"""
import bisect
import datetime as dt
import importlib
import json
import math
import statistics as stt
import sys

sys.dont_write_bytecode = True
ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)

from engine.model import Obj                      # noqa: E402
from engine.perptape import PerpHistory           # noqa: E402
from engine.sdk import Context                    # noqa: E402

CFG = json.load(open(ROOT + "/config/fund.json"))
BARS = json.load(open(ROOT + "/data/meta/perp_bars.json"))
CAND = json.load(open(ROOT + "/data/cache/perp_candles.json"))
BR, WTI, DSL, RBOB = "KXBRENTFUTURE", "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE"
CS = {BR: 0.01, WTI: 0.01, DSL: 1.0, RBOB: 1.0}          # confirmed in data/snaps/2026-12-22/0224.json.gz
GAL = 42.0
TAKER = CFG["perps"]["fees"]["taker_bps"]


def F(t, fmt="%a %m-%d %H:%MZ"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(fmt)


def H(title):
    print("\n" + "=" * 118 + "\n" + title + "\n" + "=" * 118)


def q(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


M2 = importlib.import_module("strategies.p2_spreads.p2_brent_wti_ou_m2").BrentWtiOUOpenBook
M1 = importlib.import_module("strategies.p2_spreads.p2_crack_ou_m1").CrackOUOpenBook


# ----------------------------------------------------------------------------------------------- stub Context
def make_ctx(slot, now_off=90.0, mem=None):
    """Real engine.sdk.Context at the slow tick whose bar slot is `slot`: bars <= slot, quotes rebuilt from the
    slot's bar row [ts, mid, ref, spread, open] (bid/ask = mid -+ spread/2, so perp_mid == bar mid exactly)."""
    trunc = {t: [r for r in rows if r[0] <= slot] for t, rows in BARS.items()}
    perps = {}
    for t in (BR, WTI, DSL, RBOB):
        r = trunc[t][-1]
        if r[0] != slot:
            return None
        _, mid, ref, sp, op = r[:5]
        if sp is None or mid is None:
            bid = ask = None
        else:
            bid, ask = mid - sp / 2.0, mid + sp / 2.0
        perps["P:" + t] = Obj(bid=bid, ask=ask, last=mid, mark=mid, ref=ref, cs=CS[t], open=op,
                              lv={"bids": [[bid, 1e7]], "asks": [[ask, 1e7]]} if bid else {})
    acct = {"mem": mem if mem is not None else {}, "cash": 1e6, "pos": {}, "orders": [], "perp": {}, "watch": []}
    view = {"markets": [], "perps": perps, "perp_hist": PerpHistory({}, trunc, None), "by_id": {}}
    return Context(now=slot + now_off, tick=int(slot // 1800), bot="X", pod="P2", cfg=CFG, acct=acct, equity=1e6,
                   view=view, history=None, limits={"size_mult": 1.0})


# ----------------------------------------------------------------------------------------------- diagnostic fit
def ou_diag(s, p):
    """Re-statement of fit_ (identical arithmetic) that also returns the reason and every statistic. The bots' fit_
    is called separately and asserted equal (section C/D/I)."""
    out = {"m": len(s) - 1, "ok": False, "why": None}
    m = len(s) - 1
    if m < p.min_bars:
        out["why"] = "short"
        return out
    x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
    mx, my = sum(x) / m, sum(y) / m
    sxx = sum((v - mx) ** 2 for v in x)
    if sxx <= 1e-12:
        out["why"] = "flat"
        return out
    b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
    a = my - b * mx
    sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
    rv = sse / max(1, m - 2)
    out["sig_eps"] = math.sqrt(rv) if rv > 0 else 0.0           # sd of the one-step (30-min) residual
    out["sd_dS"] = stt.pstdev(y)                                  # raw sd of 30-min changes
    if rv <= 0 or b >= 0:
        out["why"] = "b>=0"
        return out
    t = b / math.sqrt(rv / sxx)
    phi = 1.0 + b
    out["t"], out["phi"] = t, phi
    if not (0.0 < phi < 1.0):
        out["why"] = "phi"
        return out
    if t > p.t_max:
        out["why"] = "t>tmax"
        return out
    hl = math.log(2.0) / -math.log(phi)
    mu = -a / b
    sd = math.sqrt(rv / (1.0 - phi * phi))
    ms = sum(s) / len(s)
    ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
    out.update(hl=hl, mu=mu, sd=sd, ms=ms, ssd=ssd)
    if abs(mu - ms) > 2.0 * ssd or sd <= 0:
        out["why"] = "mu far"
        return out
    out["ok"] = True
    out["why"] = "ok"
    return out


def gate(p, ca, cb, leg, sd):
    """Cost gate in $/bbl: G = margin*(ca+cb)*leg/1e4; needed |z| = z_out + G/sd; sd floor = G/(z_stop - z_out)."""
    G = p.margin * (ca + cb) * leg / 1e4
    return G, p.z_out + G / sd, G / (p.z_stop - p.z_out)


# ----------------------------------------------------------------------------------------------- A. code facts
H("A. CODE FACTS (read from the two seated bots; every constant below is printed from the class, not typed)")
for name, cls in (("P2-03 p2_brent_wti_ou_m2.BrentWtiOUOpenBook", M2), ("P2-04 p2_crack_ou_m1.CrackOUOpenBook", M1)):
    print(name)
    print("  PARAMS:", json.dumps(cls.PARAMS, sort_keys=True))
print("config perps.fees taker_bps =", TAKER, " (ctx.perp_cost_bps = 2*taker + (ask-bid)/mid*1e4, engine/sdk.py:272-280)")
print("roster fund/roster.json P2-03 / P2-04: no 'params' override key -> class PARAMS apply as printed.")
print("""
Series (m2 lines 46-56; m1 lines 44-54): open_(tk) keeps bar t iff mid and spread exist and spread <= 50 bps of mid (und=True divides
both by cs, ratio unchanged). series_ = sorted(joint slots of both legs)[-n:] (n=336) of leg_A - leg_B (Brent-WTI: $/bbl;
crack: 42*product $/gal - WTI $/bbl). on_tick appends the LIVE spread s_now (m2 line 112 / m1 line 107). The engine writes the current slot's
bar before the bot runs (engine/runner.py perptape.update), so the last bar and s_now are the SAME mid: the fitted series ends in a duplicate
point (last step exactly 0). Effect measured in section I.
fit_ (m2 58-85): m = len(s)-1 must be >= min_bars (96) -> 96 joint open bars incl. the current slot. OLS ds = a + b*s; rv = sse/(m-2);
t = b/sqrt(rv/sxx) must be <= t_max (-1.5); phi = 1+b in (0,1); hl = ln2/-ln(phi) in BARS; mu = -a/b; SD = sqrt(rv/(1-phi^2)) = the
STATIONARY sd of the fitted AR(1) (NOT the sample sd of the window); fit refused if |mu - sample mean| > 2 sample sd.
Entry (m2 150-182), flat, not Friday >= 16:00Z (noentry_h 6), not in cool-down, both books open:
  z = (s_now - mu)/sd ;  z_in <= |z| < z_stop  and  hl_min <= hl <= hl_max (4..240 bars)
  gain_bps = (1 - z_out/|z|) * |s_now-mu| / (0.5*(sa+sb)) * 1e4 = (|z| - z_out) * sd / leg * 1e4      [leg = mean of the two legs in $/bbl]
  require gain_bps >= margin(1.1) * (ca + cb),  ca,cb = ctx.perp_cost_bps(leg) = 2*12 + that leg's CURRENT book spread in bps
  => in $/bbl:  (|z| - z_out)*sd >= G := 1.1*(ca+cb)*leg/1e4   <=>   |z| >= z_out + G/sd
  and |z| < z_stop  =>  an entry exists only if  sd > G/(z_stop - z_out) = G/3.7  ("sd floor").   Stop: adverse |z| > z_stop = 4; time stop 3*hl.
P2-04 (m1 164-206): same, per product, leg = 0.5*(42*sa + sb); trades the product with the largest |z| among those passing.
""")

# ----------------------------------------------------------------------------------------------- B. inventory
H("B. DATA INVENTORY")
print("perp_bars.json:", {t: len(BARS[t]) for t in (BR, WTI, DSL, RBOB)}, " first", F(BARS[BR][0][0]), " last", F(BARS[BR][-1][0]))
print("perp_candles.json built", F(CAND["ts"]), "; candles per ticker:", {t: len(CAND["candles"][t]) for t in (BR, WTI, DSL, RBOB)})
LIM = M2.PARAMS["max_bar_sp_bps"] * 1e-4


def open_set(tk):
    cs = CS[tk]
    d = {}
    for r in BARS[tk]:
        if r[1] is None or r[3] is None:
            continue
        v, sp = r[1] / cs, r[3] / cs
        if v and sp <= LIM * v:
            d[r[0]] = (v, sp / v * 1e4, r[4])
    return d


OPEN = {t: open_set(t) for t in (BR, WTI, DSL, RBOB)}
for nm, a in (("Brent+WTI", BR), ("Diesel+WTI", DSL), ("RBOB+WTI", RBOB)):
    j = sorted(set(OPEN[a]) & set(OPEN[WTI]))
    byday = {}
    for t in j:
        byday[F(t, "%a %m-%d")] = byday.get(F(t, "%a %m-%d"), 0) + 1
    print(f"joint open bars {nm:11s}: {len(j)}  first {F(j[0])}  last {F(j[-1])}  need 96 -> short by {96 - len(j)}  per day {byday}")
SPB = {t: [v[1] for v in OPEN[t].values()] for t in OPEN}
print("open-bar spread bps (median / p10 / p90):", {t: (round(q(SPB[t], .5), 2), round(q(SPB[t], .1), 2), round(q(SPB[t], .9), 2)) for t in SPB})

jj = sorted(set(OPEN[BR]) & set(OPEN[WTI]))
cnt, slot = len(jj), jj[-1]
while cnt < 96:
    slot += 1800
    d_ = dt.datetime.fromtimestamp(slot, dt.timezone.utc)
    wd_, hm_ = d_.weekday(), d_.hour + d_.minute / 60.0
    if wd_ < 4 and 21.5 <= hm_ <= 22.5:      # Mon-Thu 21:30, 22:00, 22:30 slots: absent from the joint open set on Monday (see 'per day' above)
        continue
    if wd_ >= 5:
        continue
    cnt += 1
print(f"projection: joint open bars {len(jj)} at {F(jj[-1])}; with Tue's 21:30/22:00/22:30 slots lost as on Mon 12-21, the 96th joint bar is the slot {F(slot)} (first possible fit tick, plus ~25 min tick lag)")
print("tick timing: data/health.json says the latest slow tick (tick 100) ran at", json.load(open(ROOT + "/data/health.json"))["iso"], "while its bar slot is", F(BARS[WTI][-1][0], "%H:%MZ"),
      "-> bars are ~25 min older than their slot label implies at the tick (relevant to the candle alignment in F)")

# ----------------------------------------------------------------------------------------------- C/D. prefix replay
SLOTS = sorted(r[0] for r in BARS[WTI])


def replay_brent(min_bars, n=None):
    p = {"min_bars": min_bars}
    if n:
        p["n"] = n
    bot = M2(p)
    rows = []
    for slot in SLOTS:
        ctx = make_ctx(slot)
        if ctx is None:
            continue
        qa, qb = ctx.perp(BR), ctx.perp(WTI)
        if not (qa.open and qb.open):
            continue
        ma, mb = ctx.perp_mid(BR), ctx.perp_mid(WTI)
        sa, sb = ma / qa.cs, mb / qb.cs
        s_now = sa - sb
        ser = bot.series_(ctx)
        full = ser + [s_now]
        d = ou_diag(full, bot.p)
        fit = bot.fit_(full)
        assert (fit is not None) == d["ok"], (F(slot), fit, d)
        if fit:
            assert abs(fit["sd"] - d["sd"]) < 1e-12 and abs(fit["mu"] - d["mu"]) < 1e-12 and abs(fit["hl"] - d["hl"]) < 1e-12
        ca, cb = ctx.perp_cost_bps(BR), ctx.perp_cost_bps(WTI)
        leg = 0.5 * (sa + sb)
        r = {"slot": slot, "nbars": len(ser), "ok": d["ok"], "why": d["why"], "s": s_now, "leg": leg, "ca": ca, "cb": cb, "diag": d}
        if d["ok"]:
            z = (s_now - d["mu"]) / d["sd"]
            G, zneed, floor = gate(bot.p, ca, cb, leg, d["sd"])
            hl_ok = bot.p.hl_min <= d["hl"] <= bot.p.hl_max
            zlo = max(bot.p.z_in, zneed)
            r.update(z=z, G=G, zneed=zneed, floor=floor, hl_ok=hl_ok, zlo=zlo, sd_above=zlo < bot.p.z_stop, poss=hl_ok and zlo < bot.p.z_stop,
                     enter=hl_ok and zlo <= abs(z) < bot.p.z_stop)
            c2 = make_ctx(slot)                       # what the real on_tick does here (fresh memory: no cool-down, no position)
            bot.on_tick(c2)
            r["ot_orders"] = len(c2.orders)
        rows.append(r)
    return rows


def replay_crack(prod, min_bars, n=None):
    p = {"min_bars": min_bars}
    if n:
        p["n"] = n
    bot = M1(p)
    rows = []
    for slot in SLOTS:
        ctx = make_ctx(slot)
        if ctx is None:
            continue
        qa, qb = ctx.perp(prod), ctx.perp(WTI)
        if not (qa.open and qb.open):
            continue
        v = bot.view_(ctx, prod)
        if v is None:
            continue
        ser = bot.series_(ctx, prod)
        full = ser + [v["s"]]
        d = ou_diag(full, bot.p)
        fit = bot.fit_(full)
        assert (fit is not None) == d["ok"], (F(slot), fit, d)
        assert (v["fit"] is not None) == d["ok"]
        ca, cb = ctx.perp_cost_bps(prod), ctx.perp_cost_bps(WTI)
        leg = 0.5 * (GAL * v["sa"] + v["sb"])
        r = {"slot": slot, "nbars": len(ser), "ok": d["ok"], "why": d["why"], "s": v["s"], "leg": leg, "ca": ca, "cb": cb, "diag": d}
        if d["ok"]:
            z = (v["s"] - d["mu"]) / d["sd"]
            G, zneed, floor = gate(bot.p, ca, cb, leg, d["sd"])
            hl_ok = bot.p.hl_min <= d["hl"] <= bot.p.hl_max
            zlo = max(bot.p.z_in, zneed)
            r.update(z=z, G=G, zneed=zneed, floor=floor, hl_ok=hl_ok, zlo=zlo, sd_above=zlo < bot.p.z_stop, poss=hl_ok and zlo < bot.p.z_stop,
                     enter=hl_ok and zlo <= abs(z) < bot.p.z_stop)
            c2 = make_ctx(slot)
            bot.on_tick(c2)
            # the crack bot picks the best of the two products; with one product's fit alone, attribute orders to this product
            r["ot_orders"] = len([o for o in c2.orders if o["inst"] == "P:" + prod])
        rows.append(r)
    return rows


def print_rows(rows, title, bot_p):
    print("\n" + title)
    print("slot(bar)     bars  fit why        mu      sd     hl(b)   t      z      G($/bbl) sd_floor needed|z|  poss enter | s_now   leg$  ca+cb bps")
    for r in rows:
        d = r["diag"]
        if r["ok"]:
            print(f"{F(r['slot'], '%m-%d %H:%MZ')}  {r['nbars']:4d}  Y   ok     {d['mu']:7.3f} {d['sd']:7.4f} {d['hl']:6.1f} {d['t']:6.2f} {r['z']:+7.2f}  "
                  f"{r['G']:8.4f} {r['floor']:8.4f} {r['zneed']:8.2f}    {'Y' if r['poss'] else 'N'}    {'Y' if r['enter'] else 'N'}  | "
                  f"{r['s']:7.3f} {r['leg']:6.1f} {r['ca'] + r['cb']:6.1f}")
        else:
            extra = f"sd(dS)={d['sd_dS']:.4f}" if "sd_dS" in d else ""
            print(f"{F(r['slot'], '%m-%d %H:%MZ')}  {r['nbars']:4d}  N   {r['why']:7s} {extra}  s_now {r['s']:.3f}  ca+cb {r['ca'] + r['cb']:.1f}")


def summarize(rows, label):
    v = [r for r in rows if r["ok"]]
    if not v:
        print(f"  {label}: prefixes {len(rows)}  valid 0 (no fit possible)")
        return
    sds = [r["diag"]["sd"] for r in v]
    above = [r for r in v if r["sd_above"]]
    hlok = [r for r in v if r["hl_ok"]]
    pos = [r for r in v if r["poss"]]
    print(f"  {label}: prefixes {len(rows)}  valid fits {len(v)}  sd min/median/max {min(sds):.4f}/{q(sds, .5):.4f}/{max(sds):.4f}  "
          f"sd_floor min/median/max {min(r['floor'] for r in v):.4f}/{q([r['floor'] for r in v], .5):.4f}/{max(r['floor'] for r in v):.4f}")
    print(f"      of the valid fits: sd > floor at {len(above)}; hl in [4,240] bars at {len(hlok)}; BOTH (= entry logically possible) at {len(pos)}; "
          f"|z| also in the entry band at {sum(r['enter'] for r in v)}; max|z| {max(abs(r['z']) for r in v):.2f}; real on_tick orders {sum(r.get('ot_orders', 0) for r in v)}")
    rat = [r["diag"]["sd"] / r["floor"] for r in v]
    print(f"      sd / sd_floor over the valid fits: min {min(rat):.2f} median {q(rat, .5):.2f} max {max(rat):.2f} (>1 needed); last 10 valid fits: {[round(x, 2) for x in rat[-10:]]}")


H("C. P2-03 BRENT-WTI: PREFIX REPLAY OF THE BOT'S OWN fit_/on_tick ON THE ENGINE'S CURRENT 30-MIN BARS")
print("Each row = one slow tick (30-min slot) at which both legs' books are open; bars = joint open bars behind it (the fit's m).")
print("The bot's real min_bars is 96; with the store as it is that many joint bars do not exist yet, so min_bars is also LOWERED (24, 36, 48) to see")
print("what the fit would say. Only min_bars is changed; code, n=336, hl window, t_max, margin, z_* are the seated values.")
B96 = replay_brent(96)
print(f"\nmin_bars=96 (seated): prefixes {len(B96)}, max joint bars reached {max(r['nbars'] for r in B96)} -> valid fits {sum(r['ok'] for r in B96)}. "
      f"P2-03 has had NO possible fit so far; the first possible fit is when joint open bars reach 96.")
B24 = replay_brent(24)
print_rows(B24, "min_bars=24 (every prefix with >= 24 joint bars; n=336 -> the window is all bars so far):", M2({}).p)
summarize(B24, "Brent-WTI min_bars=24")
summarize(replay_brent(36), "Brent-WTI min_bars=36")
summarize(replay_brent(48), "Brent-WTI min_bars=48")
print("\nWindow n sweep at the LAST prefix (min_bars=24; n caps how many joint bars the fit sees):")
for n in (24, 36, 48, 96, 336):
    rr = replay_brent(24, n=n)
    last = rr[-1]
    d = last["diag"]
    if last["ok"]:
        print(f"  n={n:3d}: bars used {min(n, last['nbars'])}  mu {d['mu']:.3f} sd {d['sd']:.4f} hl {d['hl']:.1f} t {d['t']:.2f} z {last['z']:+.2f} sample sd {d['ssd']:.4f} "
              f"sd_floor {last['floor']:.4f} needed|z| {last['zneed']:.2f}")
    else:
        print(f"  n={n:3d}: fit refused ({last['why']})")
lastB = B24[-1]
print("\n30-min step statistics on the joint open bars at the last prefix (model-free): sd of dS =", round(lastB["diag"].get("sd_dS", float('nan')), 4),
      " sd of the one-step residual =", round(lastB["diag"].get("sig_eps", float('nan')), 4), "; sample sd of the level over the window =",
      round(lastB["diag"].get("ssd", float('nan')), 4) if lastB["ok"] else "n/a (fit refused)")

H("D. P2-04 CRACKS: PREFIX REPLAY (diesel/WTI and RBOB/WTI, 42 x $/gal - WTI)")
CR = {}
for nm, prod in (("DIESEL crack", DSL), ("RBOB crack", RBOB)):
    r96 = replay_crack(prod, 96)
    print(f"\n{nm}: min_bars=96 (seated): prefixes {len(r96)}, max joint bars {max(r['nbars'] for r in r96)} -> valid fits {sum(r['ok'] for r in r96)}")
    r24 = replay_crack(prod, 24)
    CR[nm] = r24
    print_rows(r24, f"{nm}: min_bars=24", M1({}).p)
    summarize(r24, f"{nm} min_bars=24")
    summarize(replay_crack(prod, 36), f"{nm} min_bars=36")
    summarize(replay_crack(prod, 48), f"{nm} min_bars=48")
    print("  window n sweep at the LAST prefix (min_bars=24):")
    for n in (24, 36, 48, 96, 336):
        rr = replay_crack(prod, 24, n=n)[-1]
        d = rr["diag"]
        if rr["ok"]:
            print(f"    n={n:3d}: mu {d['mu']:.3f} sd {d['sd']:.4f} hl {d['hl']:.1f} t {d['t']:.2f} z {rr['z']:+.2f} sd_floor {rr['floor']:.4f} needed|z| {rr['zneed']:.2f} hl_ok {rr['hl_ok']}")
        else:
            print(f"    n={n:3d}: fit refused ({rr['why']})  t={d.get('t', float('nan')):.2f}")

# ----------------------------------------------------------------------------------------------- E. logical grid
H("E. LOGICAL FEASIBILITY GRID (no data: pure arithmetic of the gate as coded; spreads = the engine's open-bar medians and p90)")
print("An entry needs sd > floor = G/(z_stop - z_out) and then |z| in [max(z_in, z_out + G/sd), z_stop). Deviation from mu needed = |z|*sd.")
LEGS = {"Brent-WTI": (BR, WTI, lambda a, b: 0.5 * (a + b), M2), "Diesel crack": (DSL, WTI, lambda a, b: 0.5 * (GAL * a + b), M1),
        "RBOB crack": (RBOB, WTI, lambda a, b: 0.5 * (GAL * a + b), M1)}
for nm, (a, b, legf, cls) in LEGS.items():
    la, lb = max(OPEN[a]), max(OPEN[b])
    pa, pb = OPEN[a][la][0], OPEN[b][lb][0]
    leg = legf(pa, pb)
    p = cls({}).p
    for tag, pq in (("median", 0.5), ("p90", 0.9)):
        spa, spb = q(SPB[a], pq), q(SPB[b], pq)
        cab = 2 * TAKER + spa + 2 * TAKER + spb
        G = p.margin * cab * leg / 1e4
        floor = G / (p.z_stop - p.z_out)
        print(f"\n{nm} [{tag} spreads {spa:.1f}+{spb:.1f} bps; latest open-bar levels {pa:.2f}/{pb:.2f}, leg ${leg:.2f}/bbl]: ca+cb = {cab:.1f} bps, G = ${G:.4f}/bbl "
              f"({G / leg * 1e4:.1f} bps of leg), sd floor = G/3.7 = ${floor:.4f}")
        print("   sd($/bbl) | needed |z| = 0.3+G/sd | entry possible? | min dev from mu = |z|*sd ($/bbl, bps of leg) | stop-line 4*sd | entry band width $/bbl")
        for sd in (0.08, 0.10, 0.128, 0.143, 0.15, 0.20, 0.25, 0.30, 0.37, 0.50, 0.75, 1.0, 1.5, 2.0):
            zn = p.z_out + G / sd
            zlo = max(p.z_in, zn)
            ok = zlo < p.z_stop
            print(f"   {sd:6.3f}   | {zn:6.2f}              | {'YES' if ok else 'NO '}             | {zlo * sd:6.3f} $ ({zlo * sd / leg * 1e4:6.1f} bps)           | "
                  f"{p.z_stop * sd:6.3f}        | {max(0.0, (p.z_stop - zlo) * sd):6.3f}")

print("\nWhy sd is hard to push up on 30-min bars: sd = sig_eps/sqrt(1-phi^2); hl >= hl_min = 4 bars means phi >= 0.841, so sd >= 1.85*sig_eps at the")
print("shortest accepted half-life. The multiplier and the sig_eps a fit needs to reach sd = 0.143 (Brent-WTI floor):")
for hl_b in (4, 8, 16, 48, 96, 240):
    phi = 0.5 ** (1.0 / hl_b)
    print(f"   hl={hl_b:3d} bars  phi={phi:.4f}  sd/sig_eps = {1 / math.sqrt(1 - phi * phi):6.2f}  -> sig_eps needed for sd 0.143: {0.143 * math.sqrt(1 - phi * phi):.4f}")


# ----------------------------------------------------------------------------------------------- hourly helpers
def hourly(tk):
    return [(r[0], r[4]) for r in CAND["candles"][tk] if r[4] is not None]


def keep_label(ts):
    """Trading-hour label filter (candle label = END of the hour): drop Saturday, Sunday (incl. the Sunday 23:00 label) and the 23:00 label
    of every other day (the 22:00-23:00Z crude break; also the Friday 23:00 label = after the close)."""
    d = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    return d.weekday() not in (5, 6) and d.hour != 23


def joint_series(a, b, fn):
    ha, hb = dict(hourly(a)), dict(hourly(b))
    n0 = len(set(ha) & set(hb))
    ts = sorted(t for t in set(ha) & set(hb) if keep_label(t))
    return [(t, fn(ha[t], hb[t])) for t in ts], n0


PAIRS = {
    "Brent-WTI": (BR, WTI, lambda a, b: (a - b) / 0.01, lambda a, b: (a / 0.01, b / 0.01)),
    "Diesel-WTI crack": (DSL, WTI, lambda a, b: GAL * a - b / 0.01, lambda a, b: (GAL * a, b / 0.01)),
    "RBOB-WTI crack": (RBOB, WTI, lambda a, b: GAL * a - b / 0.01, lambda a, b: (GAL * a, b / 0.01)),
    "Diesel-RBOB": (DSL, RBOB, lambda a, b: GAL * (a - b), lambda a, b: (GAL * a, GAL * b)),
}

# ----------------------------------------------------------------------------------------------- F. native vs hourly
H("F. NATIVE 30-MIN BARS vs HOURLY CANDLE CLOSES ON THEIR OVERLAP (does the hourly proxy inflate sd?)")
sers, _ = joint_series(BR, WTI, PAIRS["Brent-WTI"][2])
cd = dict(sers)
jb = sorted(set(OPEN[BR]) & set(OPEN[WTI]))
bs = {t: OPEN[BR][t][0] - OPEN[WTI][t][0] for t in jb}
print("overlap alignment test: sd of (candle-close spread at label L) - (bar-mid spread at slot L+off), on hours where both exist")
best = None
for off in (-3600, -1800, 0, 1800, 3600):
    diffs = [cd[L] - bs[L + off] for L in cd if (L + off) in bs]
    if len(diffs) >= 10:
        print(f"   off {off:+6d}s: n={len(diffs):3d}  mean {stt.mean(diffs):+.4f}  sd {stt.pstdev(diffs):.4f}")
        if best is None or stt.pstdev(diffs) < best[1]:
            best = (off, stt.pstdev(diffs), len(diffs))
off = best[0]
print(f"   best alignment off={off:+d}s (n={best[2]}, sd of the difference {best[1]:.4f} $/bbl) -> candle last-trade closes carry about this much noise vs the bar mid")
idx = [L for L in sorted(cd) if (L + off) in bs]
runs, cur = [], [0]
for i in range(1, len(idx)):
    if idx[i] - idx[i - 1] <= 3600:
        cur.append(i)
    else:
        runs.append(cur)
        cur = [i]
runs.append(cur)
runs.sort(key=len, reverse=True)
print("contiguous hourly runs on the overlap (lengths):", [len(r) for r in runs[:5]])
pp = M2({"min_bars": 12}).p
cs_ = [cd[L] for L in idx]
bs_ = [bs[L + off] for L in idx]
F_SD = {}
for nm, vals in (("candle closes", cs_), ("engine bar mids (same hours)", bs_)):
    sub = [vals[i] for i in runs[0]]
    d = ou_diag(sub, pp)
    if d["ok"]:
        F_SD[nm] = d["sd"]
        print(f"   {nm:30s}: run of {len(sub)} hourly pts  mu {d['mu']:.3f}  OU sd {d['sd']:.4f}  hl {d['hl']:.2f} h  t {d['t']:.2f}  sig_eps {d['sig_eps']:.4f}  sample sd {d['ssd']:.4f}")
    else:
        print(f"   {nm:30s}: run of {len(sub)} hourly pts  fit refused ({d['why']}) sig_eps {d.get('sig_eps', float('nan')):.4f} sd(dS) {d.get('sd_dS', float('nan')):.4f}")


F_RATIO = F_SD["candle closes"] / F_SD["engine bar mids (same hours)"]
print(f"   like-for-like ratio of OU sd, candle closes / engine bar mids, on the same {len(runs[0])} hours: {F_RATIO:.2f} (n is small: one 22-hour run)")

# ----------------------------------------------------------------------------------------------- G. hourly proxy sd by window
def spike_flags(ser, K=1.0):
    """Indices of single-point spikes: |s_i - mean(s_{i-1}, s_{i+1})| > K $/bbl and the neighbours agree with each other
    (|s_{i+1}-s_{i-1}| < half the jump), neighbours within 3 h. A DATA-CLEANING flag only (it looks one point ahead; never used as a trading rule)."""
    bad = set()
    for i in range(1, len(ser) - 1):
        a, b, c = ser[i - 1][1], ser[i][1], ser[i + 1][1]
        jump = abs(b - 0.5 * (a + c))
        if jump > K and abs(c - a) < 0.5 * jump and (ser[i + 1][0] - ser[i - 1][0]) <= 3 * 3600:
            bad.add(i)
    return bad


H("G. HOURLY-CANDLE PROXY: the bot's fit_ at windows of 24/48/96/168/336 hourly points (30 days of candles)")
print("Not the bot's input (hourly last-trade closes, section F), only a guide to how the stationary OU sd grows with the window. A window is kept if")
print("fit_ is valid (t_max etc.; min_bars lowered to window-1, nothing else changed) and hl in 2..120 h (= hl_min 4 .. hl_max 240 bars). Compare with the")
print("section-E sd floors (Brent-WTI ~0.143, diesel crack ~0.18-0.2, RBOB crack ~0.14-0.15; exact values in E).")
HS = {}
for nm, (a, b, fn, parts) in PAIRS.items():
    ser, n0 = joint_series(a, b, fn)
    HS[nm] = ser
    bad = spike_flags(ser)
    print(f"\n{nm}: {len(ser)} trading-hour joint points ({n0} joint candles before the weekend/break filter); spike-flagged points: {len(bad)}")
    for i in sorted(bad):
        print(f"    spike flagged {F(ser[i][0])}: s={ser[i][1]:.3f}  prev {ser[i - 1][1]:.3f} next {ser[i + 1][1]:.3f}")
    dS = [ser[i + 1][1] - ser[i][1] for i in range(len(ser) - 1) if ser[i + 1][0] - ser[i][0] == 3600]
    print(f"    hourly |dS| quantiles p50/p90/p99/max: {q([abs(x) for x in dS], .5):.3f}/{q([abs(x) for x in dS], .9):.3f}/{q([abs(x) for x in dS], .99):.3f}/{max(abs(x) for x in dS):.3f}")
    for variant in ("raw", "spikes dropped"):
        if variant != "raw" and not bad:
            continue
        s_only = [v for i, (t, v) in enumerate(ser) if variant == "raw" or i not in bad]
        for w in (24, 48, 96, 168, 336):
            if len(s_only) < w + 5:
                continue
            bot = (M2 if nm == "Brent-WTI" else M1)({"min_bars": w - 1})
            sds, hls, n_ok, n_tot = [], [], 0, 0
            for i in range(w, len(s_only)):
                win = s_only[i - w:i + 1]
                n_tot += 1
                d = ou_diag(win, bot.p)
                if d["ok"] and 2.0 <= d["hl"] <= 120.0:
                    n_ok += 1
                    sds.append(d["sd"])
                    hls.append(d["hl"])
            if sds:
                print(f"    {variant:15s} window {w:3d} pts: windows {n_tot:3d}  valid+hl-ok {n_ok:3d}  OU sd p10/p50/p90 {q(sds, .1):.3f}/{q(sds, .5):.3f}/{q(sds, .9):.3f}  hl(h) p50 {q(hls, .5):.1f}")
            else:
                print(f"    {variant:15s} window {w:3d} pts: windows {n_tot:3d}  valid+hl-ok 0")

# ----------------------------------------------------------------------------------------------- H. excursion bound
H("H. MODEL-FREE BOUND: max excursion of the spread from its trailing-7-day mean within 24 h, hourly candles, trading hours only")
print("Definitions (no look-ahead): points = joint hourly candle closes after dropping weekends and the 23:00Z-label crude break; mean_t = mean of the")
print("points with t-7d <= ts < t (strictly earlier; >= 24 points), history span >= 7 d (full) or >= 3 d (relaxed, flagged); dev_t = s_t - mean_t. Day = UTC date,")
print("a day counts if >= 12 trading-hour points. Cost = round trip on a dollar-matched pair = 4 fills x 12 bps = 48 bps of leg notional + both legs' full")
print("spreads (engine open-bar medians), in $/bbl at the sample-mean leg value; also shown with the bots' 1.1 margin and at 2x. 'excursion >= cost' is a NECESSARY")
print("condition for any mean-reversion rule to profit (entry exactly at the extreme, exit at the mean). 'best capture' is stricter: the best hindsight round trip")
print("within 24 h against the sign of the displacement. The raw Brent-WTI series holds the bad Brent print on 11-24 22:00Z; all numbers are shown raw and with")
print("single-point spikes dropped (flag = section G).")


def poisson_ci(k, expo, conf=0.95):
    """Exact (Garwood) CI on a Poisson rate from k events in `expo` exposure, by bisection on the Poisson cdf."""
    def cdf(kk, lam):
        s, term = 0.0, math.exp(-lam)
        for i in range(kk + 1):
            if i > 0:
                term *= lam / i
            s += term
        return s
    al = (1 - conf) / 2
    lo = 0.0
    if k > 0:
        a, b = 0.0, 10.0 * (k + 5)
        for _ in range(100):
            mid = (a + b) / 2
            if 1 - cdf(k - 1, mid) > al:
                b = mid
            else:
                a = mid
        lo = a
    a, b = 0.0, 10.0 * (k + 5)
    for _ in range(100):
        mid = (a + b) / 2
        if cdf(k, mid) > al:
            a = mid
        else:
            b = mid
    return lo / expo, a / expo


def study(ser, bad, span_days, cost, label):
    pts = [(t, v) for i, (t, v) in enumerate(ser) if i not in bad]
    ts = [t for t, _ in pts]
    vs = [v for _, v in pts]
    first = ts[0]
    dev = []                                   # (t, dev, level, index) for points with enough trailing history
    for i, t in enumerate(ts):
        j0 = bisect.bisect_left(ts, t - 7 * 86400)
        if t - first < span_days * 86400 or i - j0 < 24:
            continue
        m = sum(vs[j0:i]) / (i - j0)
        dev.append((t, vs[i] - m, vs[i], i))
    days = {}
    for t, d, v, i in dev:
        days.setdefault(F(t, "%Y-%m-%d"), []).append((t, d, i))
    days = {k: x for k, x in days.items() if len(x) >= 12}
    if not days:
        print(f"  [{label}] no eligible days")
        return
    dmax = {k: max(abs(d) for _, d, _ in x) for k, x in days.items()}
    best = {}
    for k, x in days.items():
        bb = 0.0
        for t1, d1, i1 in x:
            sg = 1.0 if d1 > 0 else -1.0
            j = i1 + 1
            while j < len(ts) and ts[j] - t1 <= 86400:
                bb = max(bb, sg * (vs[i1] - vs[j]))
                j += 1
        best[k] = bb
    nd = len(days)
    exc = [dmax[k] for k in sorted(days)]
    print(f"  [{label}] eligible days {nd} ({min(days)} .. {max(days)}), eligible points {sum(len(x) for x in days.values())}")
    print(f"     daily max |dev| $/bbl: p10 {q(exc, .1):.3f}  p25 {q(exc, .25):.3f}  p50 {q(exc, .5):.3f}  p75 {q(exc, .75):.3f}  p90 {q(exc, .9):.3f}  max {max(exc):.3f}")
    bb_ = [best[k] for k in sorted(days)]
    print(f"     daily best hindsight 24h capture $/bbl: p10 {q(bb_, .1):.3f}  p50 {q(bb_, .5):.3f}  p90 {q(bb_, .9):.3f}  max {max(bb_):.3f}")
    for cm, cl in ((1.0, "cost"), (1.1, "cost x1.1 margin"), (2.0, "2 x cost")):
        c = cost * cm
        nex = sum(1 for k in days if dmax[k] >= c)
        nb = sum(1 for k in days if best[k] >= c)
        print(f"     threshold {cl:17s} ${c:.3f}: days with excursion >= it {nex:2d}/{nd} ({100 * nex / nd:4.1f}%) | days with best-hindsight 24h capture >= it {nb:2d}/{nd} ({100 * nb / nd:4.1f}%)")
    roll = []
    for t0, d0, v0, i0 in dev:
        w = [abs(d) for t, d, v, i in dev if t0 - 86400 < t <= t0]
        if len(w) >= 12:
            roll.append(max(w))
    if roll:
        print(f"     rolling 24 h windows ending at each eligible hourly point: {len(roll)}; share with max|dev| >= cost: {100 * sum(1 for x in roll if x >= cost) / len(roll):.1f}%  >= 1.1 x cost: {100 * sum(1 for x in roll if x >= 1.1 * cost) / len(roll):.1f}%")
    E = [(t, d) for t, d, v, i in dev if abs(d) >= cost]
    eps = []
    for t, d in E:
        if eps and t - eps[-1][1] < 12 * 3600:
            eps[-1][1] = t
            if abs(d) >= eps[-1][2]:
                eps[-1][2], eps[-1][3] = abs(d), d
            eps[-1][4] += 1
        else:
            eps.append([t, t, abs(d), d, 1])
    print(f"     independent episodes (points with |dev| >= cost, merged when < 12 h apart): {len(eps)}   (hours above cost: {len(E)})")
    for e in eps:
        print(f"        {F(e[0])} -> {F(e[1])}  {e[4]:2d} pts  peak |dev| {e[2]:.3f} $/bbl ({'spread above its mean' if e[3] > 0 else 'spread below its mean'})")
    lo, hi = poisson_ci(len(eps), nd)
    print(f"     episodes per eligible day {len(eps) / nd:.3f}  (exact 95% Poisson CI {lo:.3f} .. {hi:.3f})  -> about one per {nd / max(1, len(eps)):.1f} trading days")
    print(f"     days with excursion >= cost: {sorted(k for k in days if dmax[k] >= cost)}")


for nm, (a, b, fn, parts) in PAIRS.items():
    ser = HS[nm]
    ha, hb = dict(hourly(a)), dict(hourly(b))
    leg = stt.mean(0.5 * sum(parts(ha[t], hb[t])) for t, _ in ser)
    spa, spb = q(SPB[a], .5), q(SPB[b], .5)
    cost_bps = 4 * TAKER + spa + spb
    cost = cost_bps * leg / 1e4
    p90bps = 4 * TAKER + q(SPB[a], .9) + q(SPB[b], .9)
    print(f"\n--- {nm}: mean leg ${leg:.2f}/bbl; round trip = 48 + {spa:.1f} + {spb:.1f} = {cost_bps:.1f} bps of leg = ${cost:.3f}/bbl (x1.1 margin ${1.1 * cost:.3f}); "
          f"at p90 spreads {p90bps:.1f} bps = ${p90bps * leg / 1e4:.3f}")
    bad = spike_flags(ser)
    study(ser, set(), 7, cost, "RAW (spikes kept), full 7-day trailing history")
    if bad:
        study(ser, bad, 7, cost, "CLEAN (flagged spikes dropped), full 7-day trailing history")
    else:
        print("  [CLEAN] identical to RAW: no spikes flagged")
    if nm != "Brent-WTI":
        study(ser, bad, 3, cost, "RELAXED >= 3-day history, mean over what exists (short sample)")


# ----------------------------------------------------------------------------------------------- G2. proxy funnel + state machine
H("G2. HOURLY-PROXY FUNNEL AND STATE MACHINE (the bots' gates, hourly points; spikes dropped; costs at engine median spreads, margin 1.1)")
print("For every hourly decision the bot's fit_ on the last w points (w = 24/48/96/168), then the bots' gates in order: fit valid, hl in 2..120 h, |z| >= z_in (2.0),")
print("|z| < 4, cost gate (|z| >= 0.3 + G/sd). Entries come from a state machine with the bots' exits (take profit side*z > -0.3, stop -side*z > 4, time stop 3*hl, fit lost,")
print("8 h cool-down after a non-profit exit; forced exit before a data gap >= 3 h = weekend/break) filled at the decision-hour close (OPTIMISTIC: no latency).")
print("P&L = side*(exit - entry) per bbl of spread minus the round-trip cost (48 bps + both median spreads, no margin) in $/bbl. Hourly closes are last-trade prices, so this is")
print("only a guide; the bots trade 30-min mids.")


def proxy_run(ser, p, G, cost_usd, w, z_in=2.0, z_out=0.3, z_stop=4.0, hlr=(2.0, 120.0), hold_hl=3.0, cool_h=8.0):
    pts = ser
    funnel = {"decisions": 0, "valid": 0, "hl_ok": 0, "z_in": 0, "lt_stop": 0, "cost_ok": 0}
    pass_ts, trades = [], []
    pos = None
    cool_until = 0
    for i in range(w, len(pts)):
        win = [v for _, v in pts[i - w:i + 1]]
        t = pts[i][0]
        d = ou_diag(win, p)
        funnel["decisions"] += 1
        z = None
        if d["ok"]:
            funnel["valid"] += 1
            z = (win[-1] - d["mu"]) / d["sd"]
        gap_next = i + 1 >= len(pts) or pts[i + 1][0] - t > 3 * 3600
        if pos:
            reason = None
            if z is None:
                reason = "fit lost"
            elif pos["side"] * z > -z_out:
                reason = "take profit"
            elif -pos["side"] * z > z_stop:
                reason = "stop z"
            elif (t - pos["t0"]) / 3600.0 > hold_hl * pos["hl"]:
                reason = "time stop"
            elif gap_next:
                reason = "gap"
            if reason:
                pnl = pos["side"] * (win[-1] - pos["s0"])
                trades.append({"t0": pos["t0"], "t1": t, "side": pos["side"], "z0": pos["z0"], "gross": pnl, "net": pnl - cost_usd, "why": reason, "hold_h": (t - pos["t0"]) / 3600.0})
                pos = None
                if reason != "take profit":
                    cool_until = t + cool_h * 3600
            continue
        if z is None:
            continue
        if not (hlr[0] <= d["hl"] <= hlr[1]):
            continue
        funnel["hl_ok"] += 1
        if abs(z) < z_in:
            continue
        funnel["z_in"] += 1
        if abs(z) >= z_stop:
            continue
        funnel["lt_stop"] += 1
        if abs(z) < z_out + G / d["sd"]:
            continue
        funnel["cost_ok"] += 1
        pass_ts.append(t)
        if t < cool_until or gap_next:
            continue
        pos = {"side": -1 if z > 0 else 1, "t0": t, "s0": win[-1], "hl": d["hl"], "z0": z}
    return funnel, pass_ts, trades


def episodes_of(ts, gap_h=12):
    eps = []
    for t in ts:
        if eps and t - eps[-1][1] < gap_h * 3600:
            eps[-1][1] = t
        else:
            eps.append([t, t])
    return eps


for nm, (a, b, fn, parts) in PAIRS.items():
    ser = HS[nm]
    bad = spike_flags(ser)
    clean = [x for i, x in enumerate(ser) if i not in bad]
    ha, hb = dict(hourly(a)), dict(hourly(b))
    leg = stt.mean(0.5 * sum(parts(ha[t], hb[t])) for t, _ in ser)
    cost_bps = 4 * TAKER + q(SPB[a], .5) + q(SPB[b], .5)
    cost_usd = cost_bps * leg / 1e4
    G = 1.1 * cost_usd
    print(f"\n{nm}: G = ${G:.3f}/bbl, round-trip cost ${cost_usd:.3f}/bbl, {len(clean)} points")
    for w in (24, 48, 96, 168):
        if len(clean) < w + 10:
            continue
        pcls = M2({"min_bars": w - 1}).p
        fu, pts_, tr = proxy_run(clean, pcls, G, cost_usd, w)
        eps = episodes_of(pts_)
        net = [x["net"] for x in tr]
        print(f"   w={w:3d}: decisions {fu['decisions']:3d} valid {fu['valid']:3d} hl_ok {fu['hl_ok']:3d} |z|>=2 {fu['z_in']:3d} <4 {fu['lt_stop']:3d} cost-gate pass {fu['cost_ok']:3d} -> "
              f"pass-hours {len(pts_)} in {len(eps)} episode(s); state-machine trades {len(tr)}"
              + (f", net/trade mean {stt.mean(net):+.3f} $/bbl, total {sum(net):+.3f}, winners {sum(1 for x in net if x > 0)}; gross mean {stt.mean(x['gross'] for x in tr):+.3f}" if tr else ""))
        for x in tr:
            print(f"        trade {F(x['t0'])} -> {F(x['t1'])} side {x['side']:+d} z0 {x['z0']:+.2f} hold {x['hold_h']:.0f} h exit '{x['why']}' gross {x['gross']:+.3f} net {x['net']:+.3f} $/bbl")

print("\nExpected entries before the idle retire, same method as the previous note (episodes / decisions x eligible hours; eligible hours from the first fit Wed 12-23 ~01:30Z to Fri 12-25 16:00Z = 59 hourly")
print("decisions if Thu/Fri trade normally, 40 if everything shuts Thu 12-24 ~20Z). Brent-WTI only (the proxy is the only history long enough):")
ser = HS["Brent-WTI"]
bad = spike_flags(ser)
clean = [x for i, x in enumerate(ser) if i not in bad]
ha, hb = dict(hourly(BR)), dict(hourly(WTI))
leg = stt.mean(0.5 * sum(PAIRS["Brent-WTI"][3](ha[t], hb[t])) for t, _ in ser)
cost_usd = (4 * TAKER + q(SPB[BR], .5) + q(SPB[WTI], .5)) * leg / 1e4
for w in (48, 96, 168):
    fu, pts_, tr = proxy_run(clean, M2({"min_bars": w - 1}).p, 1.1 * cost_usd, cost_usd, w)
    k = len(episodes_of(pts_))
    for hrs in (59, 40):
        lam = k / fu["decisions"] * hrs
        print(f"   w={w:3d}: {k} episode(s) in {fu['decisions']} decisions -> expected entries {lam:.2f} over {hrs} h, P(>=1) = {100 * (1 - math.exp(-lam)):.0f}%")

# ----------------------------------------------------------------------------------------------- G3. recent proxy windows
H("G3. HOW TYPICAL IS TODAY'S QUIET? Brent-WTI hourly-proxy OU sd at each 00:00Z label (spikes dropped), vs the floor and the floor inflated by the F ratio")
print("floor (median spreads) = G/3.7 = %.4f; native-equivalent threshold on the proxy = floor x F ratio (%.2f) = %.4f" % (1.1 * cost_usd / 3.7, F_RATIO, F_RATIO * 1.1 * cost_usd / 3.7))
lab = {t: i for i, (t, _) in enumerate(clean)}
print("label        w=24: sd hl t | w=48: sd hl t | w=96: sd hl t   (x = fit refused)")
for day in range(1, 24):
    t0 = dt.datetime(2026, 12, 22, 0, 0, tzinfo=dt.timezone.utc).timestamp() - (day - 1) * 86400
    if t0 not in lab:
        continue
    i = lab[t0]
    cells = []
    for w in (24, 48, 96):
        if i < w:
            cells.append("   n/a          ")
            continue
        win = [v for _, v in clean[i - w:i + 1]]
        d = ou_diag(win, M2({"min_bars": w - 1}).p)
        cells.append(f"{d['sd']:.3f} {d['hl']:5.1f}h {d['t']:5.2f}" if d["ok"] else f"x ({d['why']})        ")
    print(f"{F(t0, '%a %m-%d %H:%MZ')}  " + " | ".join(cells))

# ----------------------------------------------------------------------------------------------- H2. permutation null
H("H2. IS THE EXCURSION BOUND INFORMATIVE? RANDOM-WALK NULL (shuffled hourly changes, same points/timestamps, same cost, same eligibility)")
print("The hindsight bound of section H would be met by ANY volatile series. Null: keep the real timestamps, shuffle the pair's hourly changes (iid, destroys any mean")
print("reversion and any level shift/vol clustering, keeps the marginal distribution), 300 draws, seed 12345; same statistics as section H (spikes dropped).")
import random


def core(pts, span_days, cost):
    ts = [t for t, _ in pts]
    vs = [v for _, v in pts]
    first = ts[0]
    dev = []
    for i, t in enumerate(ts):
        j0 = bisect.bisect_left(ts, t - 7 * 86400)
        if t - first < span_days * 86400 or i - j0 < 24:
            continue
        dev.append((t, vs[i] - sum(vs[j0:i]) / (i - j0), i))
    days = {}
    for t, d, i in dev:
        days.setdefault(F(t, "%Y-%m-%d"), []).append((t, d, i))
    days = {k: x for k, x in days.items() if len(x) >= 12}
    if not days:
        return None
    dmax = {k: max(abs(d) for _, d, _ in x) for k, x in days.items()}
    best = {}
    for k, x in days.items():
        bb = 0.0
        for t1, d1, i1 in x:
            sg = 1.0 if d1 > 0 else -1.0
            j = i1 + 1
            while j < len(ts) and ts[j] - t1 <= 86400:
                bb = max(bb, sg * (vs[i1] - vs[j]))
                j += 1
        best[k] = bb
    E = [t for t, d, i in dev if abs(d) >= cost]
    return {"nd": len(days), "sh_exc": sum(1 for k in days if dmax[k] >= cost) / len(days), "sh_best": sum(1 for k in days if best[k] >= cost) / len(days),
            "eps": len(episodes_of(E)), "med_exc": q(list(dmax.values()), .5)}


rng = random.Random(12345)
for nm, (a, b, fn, parts) in PAIRS.items():
    ser = HS[nm]
    bad = spike_flags(ser)
    clean = [x for i, x in enumerate(ser) if i not in bad]
    ha, hb = dict(hourly(a)), dict(hourly(b))
    leg = stt.mean(0.5 * sum(parts(ha[t], hb[t])) for t, _ in ser)
    cost = (4 * TAKER + q(SPB[a], .5) + q(SPB[b], .5)) * leg / 1e4
    for span in ((7,) if nm == "Brent-WTI" else (3,)):
        real = core(clean, span, cost)
        if not real:
            continue
        dl = [clean[i + 1][1] - clean[i][1] for i in range(len(clean) - 1)]
        sims = []
        for _ in range(300):
            rng.shuffle(dl)
            v, out = clean[0][1], [clean[0]]
            for i, d_ in enumerate(dl):
                v += d_
                out.append((clean[i + 1][0], v))
            r_ = core(out, span, cost)
            if r_:
                sims.append(r_)
        def sm(key):
            xs = [x[key] for x in sims]
            return f"{stt.mean(xs):.3f} (p5 {q(xs, .05):.3f}, p95 {q(xs, .95):.3f})"
        print(f"\n{nm} (history span >= {span} d, cost ${cost:.3f}), eligible days {real['nd']}:")
        print(f"   share of days with max|dev| >= cost : real {real['sh_exc']:.3f}   null mean {sm('sh_exc')}")
        print(f"   share of days with hindsight capture >= cost: real {real['sh_best']:.3f}   null mean {sm('sh_best')}")
        print(f"   independent episodes above cost      : real {real['eps']}   null mean {sm('eps')}")
        print(f"   median daily max|dev| $/bbl          : real {real['med_exc']:.3f}   null mean {sm('med_exc')}")

# ----------------------------------------------------------------------------------------------- H3. causal rule sweep
H("H3. CAUSAL RULE SWEEP (no tuning on the outcome): enter when |dev from the trailing-7-day mean| >= k x round-trip cost, exit when |dev| <= 0.1 $/bbl, 48 h time stop")
print("dev_t uses only points strictly before t. 'same-close' fills at the decision hour's close (optimistic); 'next-close' fills one hour later (conservative). A position is")
print("closed at the last point before a data gap >= 3 h (weekend/break). Net = side*(exit-entry) - round-trip cost (48 bps + both median spreads). Spikes dropped. One trade per episode by")
print("construction. This is a quick implementable analogue of 'any mean-reversion rule', not an optimised strategy.")


def rule_sweep(pts, span_days, cost, kmult, fill):
    ts = [t for t, _ in pts]
    vs = [v for _, v in pts]
    first = ts[0]

    def dev_at(i):
        j0 = bisect.bisect_left(ts, ts[i] - 7 * 86400)
        if ts[i] - first < span_days * 86400 or i - j0 < 24:
            return None
        return vs[i] - sum(vs[j0:i]) / (i - j0)
    trades = []
    pos = None
    for i in range(len(pts) - 1):
        d = dev_at(i)
        if d is None:
            continue
        gap_next = ts[i + 1] - ts[i] > 3 * 3600
        if pos:
            held = (ts[i] - pos["t0"]) / 3600.0
            if abs(d) <= 0.1 or d * pos["dsign"] < 0 or held >= 48 or gap_next:
                px = vs[i + 1] if (fill == "next" and not gap_next) else vs[i]
                g = pos["side"] * (px - pos["px"])
                trades.append((pos["t0"], ts[i], g, g - cost))
                pos = None
            continue
        if abs(d) >= kmult * cost and not gap_next:
            px = vs[i + 1] if fill == "next" else vs[i]
            pos = {"side": -1 if d > 0 else 1, "dsign": 1 if d > 0 else -1, "px": px, "t0": ts[i]}
    return trades


for nm, (a, b, fn, parts) in PAIRS.items():
    ser = HS[nm]
    bad = spike_flags(ser)
    clean = [x for i, x in enumerate(ser) if i not in bad]
    ha, hb = dict(hourly(a)), dict(hourly(b))
    leg = stt.mean(0.5 * sum(parts(ha[t], hb[t])) for t, _ in ser)
    cost = (4 * TAKER + q(SPB[a], .5) + q(SPB[b], .5)) * leg / 1e4
    span = 7 if nm == "Brent-WTI" else 3
    print(f"\n{nm} (cost ${cost:.3f}, history span >= {span} d)")
    for fill in ("same", "next"):
        for km in (1.0, 1.25, 1.5, 2.0, 3.0):
            tr = rule_sweep(clean, span, cost, km, fill)
            if not tr:
                print(f"   {fill}-close k={km:4.2f} (|dev| >= ${km * cost:.2f}): 0 trades")
                continue
            net = [x[3] for x in tr]
            gro = [x[2] for x in tr]
            print(f"   {fill}-close k={km:4.2f} (|dev| >= ${km * cost:.2f}): trades {len(tr):2d}  winners {sum(1 for x in net if x > 0):2d}  gross mean {stt.mean(gro):+.3f}  net mean {stt.mean(net):+.3f}  net total {sum(net):+.3f} $/bbl")

# ----------------------------------------------------------------------------------------------- I. checks
H("I. CONSISTENCY CHECKS")
tot = bad_ = 0
for nm, rows in (("Brent-WTI", B24), ("Diesel", CR["DIESEL crack"]), ("RBOB", CR["RBOB crack"])):
    for r in rows:
        if r["ok"]:
            tot += 1
            if r["enter"] != (r.get("ot_orders", 0) > 0):
                bad_ += 1
                print("  MISMATCH", nm, F(r["slot"]), r["enter"], r.get("ot_orders"))
print(f"  gate arithmetic vs the real on_tick: {tot} valid prefixes (min_bars=24), {bad_} disagreements about 'enter' (0 = my funnel == the bots' on_tick).")
print("  fit_ asserted identical to the diagnostic fit at every prefix (the assertions in C/D did not trip).")
rr = B24[-1]
ctx = make_ctx(rr["slot"])
bot = M2({"min_bars": 24})
ser = bot.series_(ctx)
a = ou_diag(ser + [rr["s"]], bot.p)
b = ou_diag(ser, bot.p)
print(f"  duplicate live point: last bar == s_now ? {abs(ser[-1] - rr['s']) < 1e-9} (bar {ser[-1]:.4f}, s_now {rr['s']:.4f}).")
print(f"     fit with the duplicate: sd {a.get('sd', float('nan')):.4f} hl {a.get('hl', float('nan')):.2f} t {a.get('t', float('nan')):.2f}; "
      f"without: sd {b.get('sd', float('nan')):.4f} hl {b.get('hl', float('nan')):.2f} t {b.get('t', float('nan')):.2f}")
print("DONE")
