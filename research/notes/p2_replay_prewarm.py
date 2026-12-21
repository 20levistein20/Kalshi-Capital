"""P2-03 / P2-04 replay, part 2: pre-warm the seated bots' own fit_ / z / entry gates on the hourly candle cache.

Read-only (data/cache/perp_candles.json, data/meta/perp_bars.json, data/meta/perp_tape.json). No Kalshi calls.
Run:  python3 -B research/notes/p2_replay_prewarm.py > research/notes/p2_replay_prewarm.out.txt
-B: do not write __pycache__ under strategies/.

What is the bot's own code and what is mine
  * The bot classes are IMPORTED from strategies/p2_spreads/*.py. fit_ is called on the real class (unchanged).
    on_tick is run unchanged against a stub ctx for the state-machine entry count (variant "SM").
  * min_bars and the unit-bearing params are overridden (stated per variant). Nothing else is changed.
  * The funnel (per-gate counts) re-states the entry gates of on_tick line for line; it is cross-checked against the real
    on_tick (flat, fresh memory) at every hour and the script aborts on any disagreement.
Conventions: candle ts = END of the hourly period (cache built 00:01Z, last label 00:00Z, volume present); candle close =
last trade of the hour (not a mid, so it carries bounce noise ~ half a spread). Underlying = price / cs (crude cs 0.01,
products 1.0). Engine bars are stitched after the candles from slots at :30 (value ~ slot end), labelled slot + 30 min,
and only if the bot's own open filter (spread <= 50 bps of mid on both legs) passes.
No look-ahead: the decision at label L uses joint points with label <= L only.
"""
import json
import math
import statistics as st
import sys
from datetime import datetime, timezone

ROOT = "/home/claude/kalshi-capital/"
sys.path.insert(0, ROOT)
from engine.model import Obj                                            # noqa: E402
from strategies.p2_spreads.p2_brent_wti_ou_m2 import BrentWtiOUOpenBook  # noqa: E402
from strategies.p2_spreads.p2_crack_ou_m1 import CrackOUOpenBook         # noqa: E402

CS = {"KXBRENTFUTURE": 0.01, "KXWTIFUTURE": 0.01, "KXDIESELFUTURE": 1.0, "KXRBOBFUTURE": 1.0}
BR, WT, DI, RB = "KXBRENTFUTURE", "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE"
FEE = 12.0     # taker bps per fill (config/fund.json perps.fees.taker_bps)
GAL = 42.0


def f(t, fmt="%a %m-%d %H:%MZ"):
    return datetime.fromtimestamp(t, timezone.utc).strftime(fmt)


# ------------------------------------------------------------------ data
cc = json.load(open(ROOT + "data/cache/perp_candles.json"))
bars = json.load(open(ROOT + "data/meta/perp_bars.json"))
tape = json.load(open(ROOT + "data/meta/perp_tape.json"))
cand = {tk: {r[0]: r[4] for r in cc["candles"][tk] if r[4] is not None} for tk in CS}     # label -> close (contract price)
print(f"candle cache built {f(cc['ts'])}; labels per ticker:", {k.replace('KX', '').replace('FUTURE', ''): len(v) for k, v in cand.items()})
print("first labels:", {k.replace('KX', '').replace('FUTURE', ''): f(min(v)) for k, v in cand.items()}, " last:", f(max(cand[WT])))

# engine bars that pass the bots' own open filter (50 bps of mid), stitched after the candles
LIM = 50.0e-4


def open_bars(tk):
    out = {}
    for r in bars[tk]:
        if r[1] and len(r) > 3 and r[3] is not None and r[3] <= LIM * r[1]:
            out[r[0]] = (r[1], r[3])
    return out


ob = {tk: open_bars(tk) for tk in CS}
last_c = max(cand[WT])
stitched = {tk: dict(cand[tk]) for tk in CS}
for tk in CS:
    for slot, (m, sp) in ob[tk].items():
        if slot % 3600 == 1800 and slot + 1800 > last_c:
            stitched[tk][slot + 1800] = m          # a bar's stored mid is its slot-end state; label = slot end
# open-book bar spreads (engine bars): median / p90 per ticker, in bps of mid
SPB = {}
for tk in CS:
    v = sorted(sp / m * 1e4 for m, sp in ob[tk].values())
    SPB[tk] = (st.median(v), v[int(0.9 * (len(v) - 1))], len(v))
print("engine open-book bar spread bps (median, p90, n):", {k.replace('KX', '').replace('FUTURE', ''): (round(a, 1), round(b, 1), n) for k, (a, b, n) in SPB.items()})


def joint(tkA, tkB, store):
    ts = sorted(set(store[tkA]) & set(store[tkB]))
    return ts


# ------------------------------------------------------------------ stub ctx (what on_tick calls)
class Ctx:
    def __init__(self, store, spread_bps, free_cash=5000.0):
        self.store, self.sb, self.memory, self.pos = store, spread_bps, {}, {}
        self.now, self.orders, self.logs = 0, [], []
        self.limits, self.free_cash = Obj(size_mult=1.0), free_cash

    def px(self, tk):
        return self.store[tk].get(self.now)

    def perp(self, tk):
        m = self.px(tk)
        if m is None:
            return None
        h = m * self.sb[tk] * 1e-4 / 2.0
        big = [[m, 1e9]] * 3
        return Obj(open=1, cs=CS[tk], bid=m - h, ask=m + h, lv={"asks": big, "bids": big})

    def perp_mid(self, tk, und=False):
        m = self.px(tk)
        return None if m is None else (m / CS[tk] if und else m)

    def perp_hist(self, tk, field="mid", res="tape", n=None, und=False):
        assert res == "bars"
        out = []
        for t in sorted(self.store[tk]):
            if t > self.now:
                break
            m = self.store[tk][t]
            v = m if field == "mid" else m * self.sb[tk] * 1e-4          # "spread" field (price units), assumed constant bps
            out.append((t, v / CS[tk] if und else v))
        return out[-n:] if n else out

    def perp_pos(self, tk):
        return self.pos.get(tk, 0.0)

    def perp_cost_bps(self, tk):
        return 2.0 * FEE + self.sb[tk]

    def perp_order(self, tk, qty, fair, limit=None, tag="", reduce_only=False):
        self.orders.append((self.now, tk, qty, tag))
        self.pos[tk] = self.pos.get(tk, 0.0) + qty
        if abs(self.pos[tk]) < 1e-9:
            self.pos[tk] = 0.0

    def perp_close(self, tk, tag="close"):
        q = self.perp_pos(tk)
        if q:
            self.perp_order(tk, -q, self.perp_mid(tk), tag=tag, reduce_only=True)

    def log(self, m):
        self.logs.append(m)


def mk(cls, **over):
    return cls(over)        # Strategy.__init__ merges PARAMS with overrides: exactly how the engine builds a bot


# ------------------------------------------------------------------ fit with a reason (copy of fit_, checked against the real one)
def fit_reason(p, s):
    m = len(s) - 1
    if m < p.min_bars:
        return None, "too few bars"
    x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
    mx, my = sum(x) / m, sum(y) / m
    sxx = sum((v - mx) ** 2 for v in x)
    if sxx <= 1e-12:
        return None, "flat"
    b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
    a = my - b * mx
    sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
    rv = sse / max(1, m - 2)
    if rv <= 0 or b >= 0:
        return None, "b>=0 (not mean reverting)"
    t = b / math.sqrt(rv / sxx)
    phi = 1.0 + b
    if not (0.0 < phi < 1.0):
        return None, "phi outside (0,1)"
    if t > p.t_max:
        return None, "t > t_max (%.1f)" % p.t_max
    hl = math.log(2.0) / -math.log(phi)
    mu = -a / b
    sd = math.sqrt(rv / (1.0 - phi * phi))
    ms = sum(s) / len(s)
    ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
    if abs(mu - ms) > 2.0 * ssd or sd <= 0:
        return None, "|mu - sample mean| > 2 sample sd"
    return {"hl": hl, "mu": mu, "sd": sd, "t": t}, "ok"


# ------------------------------------------------------------------ one spread definition per bot
class Spec:
    def __init__(self, name, bot, legs, prod=None):
        self.name, self.bot, self.prod = name, bot, prod
        self.legs = legs         # (leg A key, leg B key)

    def s_of(self, store, t):
        a, b = store[self.legs[0]].get(t), store[self.legs[1]].get(t)
        if a is None or b is None:
            return None
        sa, sb = a / CS[self.legs[0]], b / CS[self.legs[1]]
        return (sa - sb) if self.prod is None else (GAL * sa - sb)

    def legsz(self, store, t):
        sa = store[self.legs[0]][t] / CS[self.legs[0]]
        sb = store[self.legs[1]][t] / CS[self.legs[1]]
        return sa, sb, (0.5 * (sa + sb) if self.prod is None else 0.5 * (GAL * sa + sb))


RES_EVAL = {}


def funnel(spec, store, P, sb, zins=(2.0, 2.3), verbose=False, label=""):
    """Per-gate counts at every label where both legs have a point. P = params object of the bot (already overridden)."""
    bot = mk(spec.bot, **P)
    p = bot.p
    ts = joint(spec.legs[0], spec.legs[1], store)
    ser = [(t, spec.s_of(store, t)) for t in ts]
    n_eval = n_valid = n_hl = n_zstop = 0
    n_zin = {z: 0 for z in zins}
    n_cost = {z: 0 for z in zins}
    n_cal = {z: 0 for z in zins}
    n_all = {z: [] for z in zins}
    reasons = {}
    zs = []
    n_inf = n_bind = 0
    sds = []
    zcs = []
    for i, (t, snow) in enumerate(ser):
        hist = [v for _, v in ser[: i + 1]][-p.n:]
        s = hist + [snow]
        fit = bot.fit_(s)
        fr, why = fit_reason(p, s)
        assert (fit is None) == (fr is None), (t, fit, fr)      # my reason-copy agrees with the bot's fit_
        if len(s) - 1 < p.min_bars:
            continue
        n_eval += 1
        if fit is None:
            reasons[why] = reasons.get(why, 0) + 1
            continue
        n_valid += 1
        z = (snow - fit["mu"]) / fit["sd"]
        zs.append(z)
        hl_ok = p.hl_min <= fit["hl"] <= p.hl_max
        n_hl += hl_ok
        _sa, _sb, _leg = spec.legsz(store, t)
        _gate = p.margin * (2 * FEE + sb[spec.legs[0]] + 2 * FEE + sb[spec.legs[1]]) * _leg / 1e4
        _zc = p.z_out + _gate / fit["sd"]
        if hl_ok:
            n_inf += _zc >= p.z_stop
            n_bind += _zc > p.z_in
            sds.append(fit["sd"])
            zcs.append(_zc)
        n_zstop += hl_ok and abs(z) < p.z_stop
        sa, sbb, leg = spec.legsz(store, t)
        ca, cb = 2 * FEE + sb[spec.legs[0]], 2 * FEE + sb[spec.legs[1]]
        dev = abs(snow - fit["mu"])
        gain = (1.0 - p.z_out / abs(z)) * dev / leg * 1e4 if abs(z) > 0 else 0.0
        cost_ok = gain >= p.margin * (ca + cb)
        wd, hr = bot.clock_(t)
        cal_ok = not ((wd == 4 and hr >= 22.0 - p.close_h) or (wd == 4 and hr >= 22.0 - p.noentry_h))
        for zi in zins:
            zin_ok = hl_ok and zi <= abs(z) < p.z_stop
            n_zin[zi] += zin_ok
            n_cost[zi] += zin_ok and cost_ok
            n_cal[zi] += zin_ok and cost_ok and cal_ok
            if zin_ok and cost_ok and cal_ok:
                n_all[zi].append((t, z, fit["sd"], fit["hl"], fit["t"], gain, p.margin * (ca + cb)))
        # cross-check against the real on_tick at the as-seated z_in
        if zins[0] == p.z_in:
            c = Ctx(store, sb)
            c.now = t
            bot2 = mk(spec.bot, **P)
            bot2.on_tick(c)
            ent = bool([o for o in c.orders if o[3].startswith(("spread", "crack"))])
            mine = bool(n_all[zins[0]] and n_all[zins[0]][-1][0] == t)
            if spec.prod is None:
                assert ent == mine, ("on_tick disagrees with funnel", f(t), ent, z)
            else:                       # the crack bot looks at both products: funnel pass of THIS product must imply an entry
                assert (not mine) or ent, ("on_tick refused a funnel pass", f(t), z)
    RES_EVAL[(label, spec.name)] = n_eval
    print(f"  [{label}] {spec.name}: joint points {len(ser)} ({f(ser[0][0])} .. {f(ser[-1][0])}); evaluable hours {n_eval}")
    print(f"     fit valid {n_valid} | hl window {n_hl} | +|z|<z_stop(4) {n_zstop}")
    for zi in zins:
        print(f"     z_in {zi}: |z|>=z_in {n_zin[zi]} -> cost gate {n_cost[zi]} -> not Friday-late {n_cal[zi]} (= ALL gates {len(n_all[zi])} hours)")
    if sds:
        print(f"     among fit-valid, hl-ok hours ({len(sds)}): fit sd median {st.median(sds):.3f} (min {min(sds):.3f}, max {max(sds):.3f}); cost gate needs |z| >= z_out + gate/sd: median {st.median(zcs):.2f}; "
              f"cost gate needs more than z_in ({n_bind} h) ; cost gate needs >= z_stop so NO entry is possible ({n_inf} h)")
    if reasons:
        print("     fit refused because:", dict(sorted(reasons.items(), key=lambda kv: -kv[1])))
    if zs:
        print(f"     |z| over valid hours: max {max(abs(v) for v in zs):.2f}, share >=1.5 {sum(abs(v) >= 1.5 for v in zs) / len(zs):.1%}, share >=2.0 {sum(abs(v) >= 2.0 for v in zs) / len(zs):.1%}")
    if verbose:
        for zi in zins:
            for r in n_all[zi]:
                print(f"       z_in {zi} pass: {f(r[0])} z={r[1]:+.2f} sd={r[2]:.3f} hl={r[3]:.1f} t={r[4]:.2f} gain={r[5]:.1f}bps vs gate={r[6]:.1f}bps")
    return n_all


def statemachine(spec, store, P, sb, label):
    """Real on_tick with persistent memory/positions (fills at the candle close): entries, exits, cool-downs, Friday flatten."""
    bot = mk(spec.bot, **P)
    c = Ctx(store, sb)
    ts = joint(spec.legs[0], spec.legs[1], store) if spec.prod is None else sorted(set(store[WT]) & (set(store[DI]) | set(store[RB])))
    for t in ts:
        c.now = t
        bot.on_tick(c)
    ent = [o for o in c.orders if o[3].startswith(("spread +", "spread -", "crack +", "crack -"))]
    print(f"  [{label}] state machine (real on_tick, persistent state) {spec.name}: entries {len(ent)}; orders {len(c.orders)}")
    for o in c.orders:
        print("       ", f(o[0]), o[1].replace("KX", "").replace("FUTURE", ""), f"{o[2]:+.2f}", o[3])
    return ent


# ------------------------------------------------------------------ definitions
BRENT = Spec("Brent-WTI (P2-03)", BrentWtiOUOpenBook, (BR, WT))
CRK_D = Spec("Diesel crack (P2-04)", CrackOUOpenBook, (DI, WT), prod=DI)
CRK_R = Spec("RBOB crack (P2-04)", CrackOUOpenBook, (RB, WT), prod=RB)
# time-equivalent unit conversion: 1 hourly step = 2 of the bot's 30-min bars. n 336->168 (7 d), min_bars 96->48 (2 d),
# hl window 4..240 bars -> 2..120 steps, hold_hl 3 -> 6 (time stop is compared with 30-min units of real time),
# cool_h and the clock rules are in real time and stay.
V1 = dict(n=168, min_bars=48, hl_min=2.0, hl_max=120.0, hold_hl=6.0)
# literal: the bot's numbers applied to hourly points (14 d window, 4 d minimum, hl 4..240 h)
V2 = dict(n=336, min_bars=96)
SB_MED = {tk: SPB[tk][0] for tk in CS}
SB_P90 = {tk: SPB[tk][1] for tk in CS}
print("assumed per-leg spread bps  median:", {k: round(v, 1) for k, v in SB_MED.items()})
print("                              p90:", {k: round(v, 1) for k, v in SB_P90.items()})

# ------------------------------------------------------------------ A. current state
print("\n" + "=" * 100 + "\nA. CURRENT z, LEVELS AND COST GATE (bot's fit_, min_bars 48 hourly points = the 96-bar / 2-day equivalent)\n" + "=" * 100)
# live s_now: last tape row where both legs are inside the open filter
rows = {tk: {r[0]: r for r in tape[tk]} for tk in CS}
tlast = None
for t in sorted(rows[BR], reverse=True):
    ok = True
    for tk in (BR, WT, DI, RB):
        r = rows[tk].get(t)
        if not r or not r[1] or not r[2] or (r[2] - r[1]) / ((r[1] + r[2]) / 2) > LIM:
            ok = False
    if ok:
        tlast = t
        break
live = {tk: (rows[tk][tlast][1] + rows[tk][tlast][2]) / 2 for tk in CS}
livesp = {tk: (rows[tk][tlast][2] - rows[tk][tlast][1]) / live[tk] * 1e4 for tk in CS}
print("live tick used (last tape row with all four books inside the filter):", f(tlast, "%a %m-%d %H:%M:%SZ"), " [tape stamp = round(tick start); quote fetched up to ~100 s later]")
print("  live underlying mids:", {k.replace('KX', '').replace('FUTURE', ''): round(v / CS[k], 4) for k, v in live.items()}, " spreads bps:", {k.replace('KX', '').replace('FUTURE', ''): round(v, 1) for k, v in livesp.items()})

LIVE_STORE = {tk: dict(stitched[tk]) for tk in CS}
for tk in CS:
    LIVE_STORE[tk][tlast] = live[tk]
tab = []
for spec in (BRENT, CRK_D, CRK_R):
    bot = mk(spec.bot, **V1)
    ts = joint(spec.legs[0], spec.legs[1], stitched)
    for nwin in (168, 336):
        bot = mk(spec.bot, **dict(V1, n=nwin))
        hist = [spec.s_of(stitched, t) for t in ts][-nwin:]
        snow = spec.s_of(LIVE_STORE, tlast)
        fit = bot.fit_(hist + [snow])
        sa, sbb, leg = spec.legsz(LIVE_STORE, tlast)
        ca, cb = 2 * FEE + livesp[spec.legs[0]], 2 * FEE + livesp[spec.legs[1]]
        gate_bps = bot.p.margin * (ca + cb)
        gate_usd = gate_bps * leg / 1e4
        print(f"\n{spec.name}: window = last {min(nwin, len(hist))} hourly joint points ({f(ts[-min(nwin, len(hist))])} .. {f(ts[-1])}) + live; now {snow:.3f} $/bbl")
        print(f"   cost gate: margin {bot.p.margin} x (round trip leg A {ca:.1f} + leg B {cb:.1f} bps = {ca + cb:.1f}) = {gate_bps:.1f} bps of notional = ${gate_usd:.3f}/bbl on leg size ${leg:.1f}/bbl")
        if fit is None:
            _, why = fit_reason(bot.p, hist + [snow])
            print("   fit REFUSED by the bot's fit_:", why)
            continue
        z = (snow - fit["mu"]) / fit["sd"]
        zc = bot.p.z_out + gate_usd / fit["sd"]
        eff = max(bot.p.z_in, zc)
        print(f"   fit: mu {fit['mu']:.3f}  sd {fit['sd']:.3f}  half-life {fit['hl']:.1f} h ({2 * fit['hl']:.0f} bars)  t {fit['t']:.2f}  hl window ok {bot.p.hl_min <= fit['hl'] <= bot.p.hl_max}")
        print(f"   z now {z:+.2f}")
        print(f"   |z|>=2.0 levels: <= {fit['mu'] - 2 * fit['sd']:.3f}  or  >= {fit['mu'] + 2 * fit['sd']:.3f}   (distance from now: {fit['mu'] - 2 * fit['sd'] - snow:+.3f} / {fit['mu'] + 2 * fit['sd'] - snow:+.3f} $/bbl)")
        print(f"   |z|>=2.3 levels: <= {fit['mu'] - 2.3 * fit['sd']:.3f}  or  >= {fit['mu'] + 2.3 * fit['sd']:.3f}")
        print(f"   cost gate needs |z| >= z_out + gate/sd = {zc:.2f}; effective entry |z| = max(z_in 2.0, {zc:.2f}) = {eff:.2f} -> levels <= {fit['mu'] - eff * fit['sd']:.3f} or >= {fit['mu'] + eff * fit['sd']:.3f}; binding gate: {'cost gate' if zc > bot.p.z_in else 'z_in'}")
        if spec.prod:
            w = LIVE_STORE[WT][tlast] / 0.01
            print(f"   same levels as the product price at WTI {w:.2f}: eff. low {(fit['mu'] - eff * fit['sd'] + w) / GAL:.4f} / high {(fit['mu'] + eff * fit['sd'] + w) / GAL:.4f} $/gal (now {(snow + w) / GAL:.4f})")
        tab.append((spec.name, nwin, snow, fit, z, gate_usd, zc))

# ------------------------------------------------------------------ B. funnel
RES = {}
for tag, P, store, sb, title in [
    ("V1-med", V1, stitched, SB_MED, "V1 time-equivalent (n 168, min_bars 48, hl 2..120 h, hold_hl 6), spread = median open-bar spread"),
    ("V1-p90", V1, stitched, SB_P90, "V1 with the p90 open-bar spread per leg"),
    ("V1-w48", dict(V1, n=48), stitched, SB_MED, "V1 with a 48-point window (2 d: the window the bot has at its FIRST fit; min_bars 48)"),
    ("V1-w96", dict(V1, n=96), stitched, SB_MED, "V1 with a 96-point window (4 d: roughly what it has by the idle date; min_bars 48)"),
    ("V2-med", V2, stitched, SB_MED, "V2 literal bot numbers on hourly points (n 336, min_bars 96, hl 4..240 h)"),
]:
    print("\n" + "=" * 100 + f"\nB. FUNNEL {title}\n" + "=" * 100)
    for spec in (BRENT, CRK_D, CRK_R):
        RES[(tag, spec.name)] = funnel(spec, store, P, sb, zins=(2.0, 2.3), verbose=(tag in ("V1-med", "V1-w48", "V1-w96")), label=tag)

# union of the two products for P2-04 (it trades the product with the largest |z| that passes)
print("\n" + "=" * 100 + "\nB2. P2-04 union over diesel and RBOB (hours when at least one product passes), V1-med\n" + "=" * 100)
for zi in (2.0, 2.3):
    a = funnel(CRK_D, stitched, V1, SB_MED, zins=(2.0, 2.3), label="union")[zi] if False else None
import io, contextlib
for zi in (2.0, 2.3):
    with contextlib.redirect_stdout(io.StringIO()):
        a = funnel(CRK_D, stitched, V1, SB_MED, zins=(2.0, 2.3))[zi]
        b = funnel(CRK_R, stitched, V1, SB_MED, zins=(2.0, 2.3))[zi]
    u = sorted({r[0] for r in a} | {r[0] for r in b})
    print(f"  z_in {zi}: diesel {len(a)} h, RBOB {len(b)} h, union {len(u)} h", [f(t) for t in u])

def entry_hours(spec, store, P, sb):
    """hours at which the REAL on_tick (flat, fresh memory) emits an entry."""
    ts = sorted(set(store[WT]) & (set(store[DI]) | set(store[RB])))
    out = set()
    for t in ts:
        c = Ctx(store, sb)
        c.now = t
        mk(spec.bot, **P).on_tick(c)
        if [o for o in c.orders if o[3].startswith(("crack", "spread"))]:
            out.add(t)
    return out


print("\nB3. cross-check: real on_tick entry hours (flat, fresh memory) vs union of my per-product funnels, V1 windows 168/48/96:")
for wn in (168, 48, 96):
    P_ = dict(V1, n=wn)
    with contextlib.redirect_stdout(io.StringIO()):
        u = {r[0] for z_ in (2.0,) for r in funnel(CRK_D, stitched, P_, SB_MED, zins=(2.0, 2.3))[z_]} | \
            {r[0] for z_ in (2.0,) for r in funnel(CRK_R, stitched, P_, SB_MED, zins=(2.0, 2.3))[z_]}
    real = entry_hours(CRK_D, stitched, P_, SB_MED)
    assert real == u, (wn, sorted(real ^ u))
    print(f"  n={wn}: on_tick entry hours {len(real)} == funnel union {len(u)}  OK")

# ------------------------------------------------------------------ C. state machine (entries as the bot would take them)
print("\n" + "=" * 100 + "\nC. STATE MACHINE: real on_tick, persistent memory, V1 units, median spread\n" + "=" * 100)
for spec in (BRENT,):
    statemachine(spec, stitched, V1, SB_MED, "SM V1")
statemachine(CRK_D, stitched, V1, SB_MED, "SM V1")      # CRK bot trades the best of both products; run once (it reads both)
for wn in (48, 96):
    print(f"-- window n={wn} (min_bars 48) --")
    statemachine(BRENT, stitched, dict(V1, n=wn), SB_MED, f"SM V1 n={wn}")
    statemachine(CRK_D, stitched, dict(V1, n=wn), SB_MED, f"SM V1 n={wn}")
for z2 in (2.3,):
    print(f"-- z_in {z2} --")
    statemachine(BRENT, stitched, dict(V1, z_in=z2), SB_MED, "SM V1 z_in 2.3")
    statemachine(CRK_D, stitched, dict(V1, z_in=z2), SB_MED, "SM V1 z_in 2.3")

# ------------------------------------------------------------------ D. fit validity by window length (hourly)
print("\n" + "=" * 100 + "\nD. FIT VALIDITY BY WINDOW LENGTH (fraction of hours where the bot's fit_ is not None; hourly points)\n" + "=" * 100)
for spec in (BRENT, CRK_D, CRK_R):
    ts = joint(spec.legs[0], spec.legs[1], stitched)
    ser = [spec.s_of(stitched, t) for t in ts]
    line = []
    for w in (48, 72, 96, 168):
        bot = mk(spec.bot, **dict(V1, n=w, min_bars=w))
        ok = tot = 0
        for i in range(w, len(ser)):
            tot += 1
            ok += bot.fit_(ser[i - w + 1: i + 1] + [ser[i]]) is not None   # w history points + live = what on_tick passes with n=w
        line.append(f"{w}h: {ok}/{tot} = {ok / max(tot, 1):.0%}")
    print(f"  {spec.name:24s}", " | ".join(line))

# ------------------------------------------------------------------ E. the engine's own 30-min bars (real input, thin), min_bars lowered
print("\n" + "=" * 100 + "\nE. ENGINE'S OWN 30-MIN BARS, native units, min_bars lowered to 24 (n 336, hl 4..240 bars as seated) -- state at the last bar\n" + "=" * 100)
b30 = {tk: {r[0]: r[1] for r in bars[tk] if r[1] and len(r) > 3 and r[3] is not None and r[3] <= LIM * r[1]} for tk in CS}
for spec in (BRENT, CRK_D, CRK_R):
    ts = joint(spec.legs[0], spec.legs[1], b30)
    ser = [spec.s_of(b30, t) for t in ts]
    bot = mk(spec.bot, min_bars=24)
    ok_t = []
    for i in range(len(ser)):
        s = ser[: i + 1] + [ser[i]]
        fit = bot.fit_(s)
        if len(s) - 1 >= 24:
            ok_t.append((ts[i], fit, (ser[i] - fit["mu"]) / fit["sd"] if fit else None))
    nvalid = sum(1 for _, fit, _ in ok_t if fit)
    last = ok_t[-1]
    print(f"  {spec.name}: {len(ser)} joint open bars; fit attempted at {len(ok_t)} bars, valid at {nvalid}; last bar {f(last[0])}: "
          + (f"mu {last[1]['mu']:.3f} sd {last[1]['sd']:.3f} hl {last[1]['hl']:.1f} bars t {last[1]['t']:.2f} z {last[2]:+.2f}" if last[1] else "fit refused: " + fit_reason(bot.p, ser + [ser[-1]])[1]))
    if last[1]:
        sa_, sb_, leg_ = spec.legsz(b30, ts[-1])
        gate_ = 1.1 * (4 * FEE + SB_MED[spec.legs[0]] + SB_MED[spec.legs[1]]) * leg_ / 1e4
        zc_ = 0.3 + gate_ / last[1]["sd"]
        print(f"      range of the {len(ser)} bars {min(ser):.3f}..{max(ser):.3f}; cost gate (median spreads) ${gate_:.3f}/bbl -> needs |z| >= {zc_:.2f} ({'IMPOSSIBLE, >= z_stop 4' if zc_ >= 4 else 'possible'}); |z|=2 levels {last[1]['mu'] - 2 * last[1]['sd']:.3f} / {last[1]['mu'] + 2 * last[1]['sd']:.3f}")
    if last[1]:
        print(f"      cost-gate feasibility floor: fit sd must be >= gate/(z_stop - z_out) = {gate_ / 3.7:.3f} $/bbl, else no |z| < 4 can pay the gate")
        print("      fit sd by bar (valid fits only):", [(f(t, "%H:%M"), round(fit['sd'], 3)) for t, fit, _ in ok_t[::3] if fit])
    zz = [abs(z) for _, fit, z in ok_t if z is not None]
    print(f"      max |z| over valid bars {max(zz) if zz else float('nan'):.2f}")


# ------------------------------------------------------------------ F. rough expected entries before the idle date
print("\n" + "=" * 100 + "\nF. ROUGH EXPECTED ENTRIES in the window the bots can actually trade (naive Poisson on the 29-day (crude) / 11-day (products) hourly proxy)\n" + "=" * 100)
print("Entry window: first fit tick about Wed 12-23 01:30Z (gate-count script) to the bots' Friday no-entry line (Fri 12-25 16:00Z).")
print("Referee: idle check runs on the first tick of each UTC day with age>=5d: born 12-21 01:24Z -> first possible retire tick Sun 12-27 00:0xZ")
print("(fund/referee.py:47, engine/runner.py:491-509), so the last entry day is Sat 12-26 in principle, but the weekend closure (Fri 22:00Z - Sun 23:00Z) and the Friday no-entry line cap it at Fri 16:00Z.")


def hours(a, b, crude_break=True, thu_halt=True, closed_after=None, prod_close=None):
    n = 0
    t = a
    while t <= b:
        d = datetime.fromtimestamp(t, timezone.utc)
        h = d.hour
        ok = True
        if crude_break and h == 23:                    # label 23:00 = period 22-23Z, crude break (candle labels missing)
            ok = False
        if thu_halt and d.weekday() == 3 and h in (9, 10):   # candle labels missing on Thursdays 09,10 (unverified: halt or no trades)
            ok = False
        if closed_after is not None and t > closed_after:
            ok = False
        n += ok
        t += 3600
    return n


t0 = int(datetime(2026, 12, 23, 2, 0, tzinfo=timezone.utc).timestamp())
t1 = int(datetime(2026, 12, 25, 16, 0, tzinfo=timezone.utc).timestamp())
tc = int(datetime(2026, 12, 24, 20, 0, tzinfo=timezone.utc).timestamp())
H_open = hours(t0, t1)
H_close = hours(t0, t1, closed_after=tc)
H_open_nh = hours(t0, t1, thu_halt=False)
print(f"eligible hourly decision points: normal Thu/Fri {H_open} (without the unverified Thu 09-10Z gap {H_open_nh}); both books shut from Thu 12-24 20:00Z (early close, no Friday) {H_close}")


def episodes(hs, gap=12 * 3600):
    hs = sorted(hs)
    out = []
    for t in hs:
        if not out or t - out[-1] > gap:
            out.append(t)
        else:
            out[-1] = t
    return len(out)


import math as _m
print("\n%-30s %-9s %9s %8s %9s | %s" % ("variant (window)", "z_in", "eval hrs", "pass hrs", "episodes", "expected entries before Fri 16:00Z (normal / closed Thu 20Z)  ; P(>=1) naive"))
for tag, lab in [("V1-med", "7d window"), ("V1-w96", "4d window"), ("V1-w48", "2d window")]:
    for nm, spec_names in [("P2-03 Brent-WTI", ["Brent-WTI (P2-03)"]), ("P2-04 cracks (either product)", ["Diesel crack (P2-04)", "RBOB crack (P2-04)"])]:
        ne = max(RES_EVAL[(tag, n_)] for n_ in spec_names)
        for zi in (2.0, 2.3):
            hs = set()
            for n_ in spec_names:
                hs |= {r[0] for r in RES[(tag, n_)][zi]}
            ep = episodes(hs)
            lam1 = ep / ne * H_open
            lam2 = ep / ne * H_close
            print("%-30s %-9s %9d %8d %9d | %.2f / %.2f ; P(>=1) %.0f%% / %.0f%%" % (f"{nm} {lab}", f"z_in {zi}", ne, len(hs), ep, lam1, lam2, 100 * (1 - _m.exp(-lam1)), 100 * (1 - _m.exp(-lam2))))
print("episodes = passing hours grouped with gaps < 12 h (one cluster = one trade at most). The rate is episodes per evaluable hour of the proxy; the proxy has 1 independent Brent-WTI cluster in 29 days and 0-2 crack clusters in 5 days, so these are order-of-magnitude figures, not estimates with error bars.")
