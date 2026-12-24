#!/usr/bin/env python3
"""P2-04 legs study, 2026-12-24 (quant, desk P2). READ-ONLY. Pre-registration: research/notes/p2-p204-legs-2026-12-24.md
(written before this script was first run).

Part 1  RBOB crack leg of P2-04: the path of the bot's own fit at every slow tick since seating, which test refuses it, and the
        excursion that would make `fit_` pass; support for that excursion in the hourly candles.
Part 2  Hysteresis on t_max (exit on "fit lost" only above t_exit in {-1.2, -1.0, -0.8}, entry unchanged at -1.5), replayed with the
        bot's own on_tick through engine.sdk.Context on every diesel-crack entry over the whole sample.

No look-ahead: at slow tick T the bot saw final perp_bars.json rows of slots < slot(T) plus ONE row for slot(T) built from the quotes of
T's own snapshot (data/snaps) with engine.perptape._mid. The stored perp_bars.json row of slot(T) is an end-of-slot quote and is never used.

Run:  python3 -I research/notes/p2-p204-legs-2026-12-24.py > research/notes/p2-p204-legs-2026-12-24.out.txt
"""
import datetime as dt
import glob
import gzip
import importlib
import json
import math
import statistics as stt
import sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)

from engine.model import Obj                      # noqa: E402
from engine.perptape import PerpHistory, _mid     # noqa: E402
from engine.sdk import Context                    # noqa: E402

M1 = importlib.import_module("strategies.p2_spreads.p2_crack_ou_m1").CrackOUOpenBook
CFG = json.load(open(ROOT + "/config/fund.json"))
BARS = json.load(open(ROOT + "/data/meta/perp_bars.json"))
CAND = json.load(open(ROOT + "/data/cache/perp_candles.json"))["candles"]
ROSTER = {b["id"]: b for b in json.load(open(ROOT + "/fund/roster.json"))["bots"]}
WTI, DSL, RBOB = "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE"
LEGS = (WTI, DSL, RBOB)
CS = {WTI: 0.01, DSL: 1.0, RBOB: 1.0}
GAL = 42.0
TAKER = CFG["perps"]["fees"]["taker_bps"]
SEATED = ROSTER["P2-04"]["seated"]


def F(t, fmt="%m-%d %H:%MZ"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(fmt)


def H(title):
    print("\n" + "=" * 118 + "\n" + title + "\n" + "=" * 118)


def fs(x, f="%.3f", na="  -  "):
    return na if x is None else f % x


# ------------------------------------------------------------------------------------------------ data sets
def _qobj(d, t):
    """Quote as the bot sees it; lv = one level of unlimited size at the bid / ask (the snapshots keep no depth)."""
    q = Obj(d)
    q["cs"] = q.get("cs") or CS[t]
    if q.get("bid") and q.get("ask"):
        q["lv"] = {"bids": [[q["bid"], 1e7]], "asks": [[q["ask"], 1e7]]}
    return q


def build_d30():
    """Ticks = the ledger's slow-tick snapshots. cur = the current slot's bar row from THIS tick's quote (engine formula)."""
    ticks = []
    for pth in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
        sn = json.load(gzip.open(pth, "rt"))
        pq = sn.get("perps") or {}
        if not all(("P:" + t) in pq for t in LEGS):
            continue
        slot = int(sn["ts"] // 1800) * 1800
        q, cur = {}, {}
        for t in LEGS:
            q[t] = _qobj(pq["P:" + t], t)
            m = _mid(q[t])
            sp = (q[t]["ask"] - q[t]["bid"]) if (q[t].get("bid") and q[t].get("ask")) else None
            cur[t] = [slot, round(m, 6) if m is not None else None, q[t].get("ref"), sp, int(bool(q[t].get("open")))]
        ticks.append({"now": sn["ts"], "slot": slot, "q": q, "cur": cur})
    return {"base": {t: BARS[t] for t in LEGS}, "ticks": ticks}


def build_hourly():
    """DH: hourly candles as bar rows [label, close, close, spread|None, open], one tick per label where all three legs have a candle.
    Spread = the ticker's median open-bar spread fraction x close (the backtester's convention). Label = END of the hour (close known at
    the label). Saturday / Sunday / 23:00Z labels are closed. Same construction as p2-fitlost-exit-study-2026-12-23.py."""
    rows = {}
    for t in LEGS:
        fr = sorted(r[3] / r[1] for r in BARS[t] if r[3] and r[4] and r[1])
        frac = fr[len(fr) // 2] if fr else 0.00025
        out = []
        for ts, o, h, l, cl, v in CAND[t]:
            if cl is None:
                continue
            d = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
            closed = d.weekday() in (5, 6) or d.hour == 23
            out.append([ts, cl, cl, None if closed else cl * frac, 0 if closed else 1])
        rows[t] = out
    common = None
    for t in LEGS:
        ss = {r[0] for r in rows[t]}
        common = ss if common is None else (common & ss)
    byts = {t: {r[0]: r for r in rows[t]} for t in LEGS}
    ticks = []
    for slot in sorted(common):
        q, cur = {}, {}
        for t in LEGS:
            r = byts[t][slot]
            cur[t] = r
            bid = ask = None
            if r[3] is not None:
                bid, ask = r[1] - r[3] / 2.0, r[1] + r[3] / 2.0
            d = {"bid": bid, "ask": ask, "bs": 1e7, "as": 1e7, "last": r[1], "mark": r[1], "ref": r[2], "open": r[4]}
            q[t] = _qobj(d, t)
        ticks.append({"now": slot + 90.0, "slot": slot, "q": q, "cur": cur})
    return {"base": rows, "ticks": ticks}


DATA = {"D30": build_d30(), "DH": build_hourly()}


def make_ctx(ds, k, acct):
    tk = ds["ticks"][k]
    slot = tk["slot"]
    trunc = {t: [r for r in ds["base"][t] if r[0] < slot] + [tk["cur"][t]] for t in LEGS}
    perps = {"P:" + t: tk["q"][t] for t in LEGS}
    view = {"markets": [], "perps": perps, "perp_hist": PerpHistory({}, trunc, None), "by_id": {}}
    return Context(now=tk["now"], tick=int(slot // 1800), bot="P2-04", pod="P2", cfg=CFG, acct=acct, equity=1e6,
                   view=view, history=None, limits={"size_mult": 1.0})


# ------------------------------------------------------------------------------------------------ diagnostics
def ou_diag(s, p):
    """Line-by-line statement of fit_ that also returns every statistic and the first failing test. Asserted equal to the bot's
    own fit_ wherever it is used (diag_at)."""
    m = len(s) - 1
    o = {"m": m, "ok": False, "why": None}
    if m < p.min_bars:
        o["why"] = "T1 short"
        return o
    x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
    mx, my = sum(x) / m, sum(y) / m
    sxx = sum((v - mx) ** 2 for v in x)
    if sxx <= 1e-12:
        o["why"] = "T2 flat"
        return o
    b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
    a = my - b * mx
    sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
    rv = sse / max(1, m - 2)
    o.update(b=b, a=a, rv=rv, sdds=(stt.stdev(y) if m > 1 else None))
    if rv <= 0 or b >= 0:
        o["why"] = "T3 b>=0"
        return o
    t = b / math.sqrt(rv / sxx)
    phi = 1.0 + b
    o.update(t=t, phi=phi)
    if not (0.0 < phi < 1.0):
        o["why"] = "T4 phi"
        return o
    o["hl"] = math.log(2.0) / -math.log(phi)
    o["mu"] = -a / b
    o["sd"] = math.sqrt(rv / (1.0 - phi * phi))
    ms = sum(s) / len(s)
    ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
    o.update(ms=ms, ssd=ssd)
    if t > p.t_max:
        o["why"] = "T5 t>t_max"
        return o
    if abs(o["mu"] - ms) > 2.0 * ssd or o["sd"] <= 0:
        o["why"] = "T6 mu far"
        return o
    o["ok"] = True
    o["why"] = "ok"
    return o


def with_tmax(p, tm):
    q = Obj(dict(p))
    q["t_max"] = tm
    return q


def diag_at(bot, ctx, prod, p_eff=None):
    """(diag, view) for one product at this tick; the diagnostic (with the t bound the bot is using) must equal the bot's own fit_."""
    v = bot.view_(ctx, prod)
    if v is None:
        return None, None
    full = bot.series_(ctx, prod) + [v["s"]]
    d = ou_diag(full, p_eff or bot.p)
    fit = v["fit"]
    assert (fit is not None) == d["ok"], (F(ctx.now), prod, fit, d)
    if fit:
        assert abs(fit["sd"] - d["sd"]) < 1e-12 and abs(fit["mu"] - d["mu"]) < 1e-12 and abs(fit["hl"] - d["hl"]) < 1e-12 and abs(fit["t"] - d["t"]) < 1e-12
    d["full"] = full
    d["z"] = v["z"]
    d["s"] = v["s"]
    d["z_nt"] = (v["s"] - d["mu"]) / d["sd"] if ("mu" in d and d.get("sd")) else None
    return d, v


# ================================================================================================ PART 1
H("PART 1. RBOB crack leg of P2-04: the bot's own fit at every slow tick since seating (%s)" % F(SEATED, "%m-%d %H:%M:%SZ"))
D = DATA["D30"]
bot = M1({})
acct0 = {"mem": {}, "cash": 1e6, "pos": {}, "orders": [], "perp": {}, "watch": []}
print("bot P2-04 PARAMS (roster has no override):", json.dumps(M1.PARAMS, sort_keys=True))
print("snapshots with all three legs: %d  (%s .. %s); slow ticks since seating: %d" % (
    len(D["ticks"]), F(D["ticks"][0]["now"]), F(D["ticks"][-1]["now"]), sum(1 for t in D["ticks"] if t["now"] >= SEATED)))
ROWS = {RBOB: [], DSL: []}
for k, tk in enumerate(D["ticks"]):
    if tk["now"] < SEATED:
        continue
    ctx = make_ctx(D, k, dict(acct0))
    for prod in (RBOB, DSL):
        d, v = diag_at(bot, ctx, prod)
        ROWS[prod].append({"k": k, "now": tk["now"], "d": d, "v": v})
print("\nRBOB crack (42 x RBOB - WTI, $/bbl). nb = joint open bars incl. the current slot; hl in 30-min bars; sd(dS) = sd of the 30-min changes of the series;")
print("z = bot's z (None when the fit is refused); z_nt = z if the refusing test were skipped (diagnostic). 'refuses' = first failing test in fit_'s order.")
print("tick  time(Z)       | nb   s       mu      sd     sd(dS)  hl     t       z      z_nt  | refuses")
for r in ROWS[RBOB]:
    d = r["d"]
    if d is None:
        print(f"{r['k']:<4d}  {F(r['now'])}    | view_ None (a leg book closed / no quote)")
        continue
    if d["m"] < bot.p.min_bars:
        continue                                         # short-history ticks are summarised below
    print(f"{r['k']:<4d}  {F(r['now'])}    | {d['m']:3d}  {d['s']:7.3f} {fs(d.get('mu'), '%7.3f'):>7s} {fs(d.get('sd'), '%6.3f'):>6s} {fs(d.get('sdds'), '%6.3f'):>6s}  {fs(d.get('hl'), '%5.1f'):>5s} "
          f"{fs(d.get('t'), '%+6.3f'):>7s} {fs(d['z'], '%+5.2f'):>6s} {fs(d['z_nt'], '%+5.2f'):>6s}  | {d['why']}")


def summarise(prod, label):
    rr = ROWS[prod]
    allv = [r for r in rr if r["d"] is not None]
    elig = [r for r in allv if r["d"]["m"] >= bot.p.min_bars]
    valid = [r for r in elig if r["d"]["ok"]]
    why = Counter(r["d"]["why"] for r in elig)
    short = Counter(r["d"]["why"] for r in allv if r["d"]["m"] < bot.p.min_bars)
    ts_ = [(r["d"]["t"], r["now"]) for r in elig if r["d"].get("t") is not None]
    best = min(ts_) if ts_ else None
    worst = max(ts_) if ts_ else None
    print(f"\n{label}: slow ticks since seating {len(rr)}; with a view (both books open) {len(allv)}; short history (nb < 96) {len(allv) - len(elig)}; "
          f"ELIGIBLE (nb >= 96) {len(elig)} [{F(elig[0]['now']) if elig else '-'} .. {F(elig[-1]['now']) if elig else '-'}]; VALID fits {len(valid)}")
    print(f"   refusing test over eligible ticks: {dict(why)}; of these, ticks where T6 (|mu - sample mean| <= 2 sample sd) would ALSO fail: "
          f"{sum(1 for r in elig if not r['d']['ok'] and 'mu' in r['d'] and abs(r['d']['mu'] - r['d']['ms']) > 2.0 * r['d']['ssd'])}; ticks with b >= 0 or phi outside (0,1): "
          f"{sum(1 for r in elig if r['d']['why'] in ('T3 b>=0', 'T4 phi'))}")
    if best:
        print(f"   t over eligible ticks: best (most negative) {best[0]:+.3f} at {F(best[1])}; worst {worst[0]:+.3f} at {F(worst[1])}; bound t_max {bot.p.t_max}; "
              f"shortfall of the best tick = {best[0] - bot.p.t_max:+.3f} t-units")
        sdv = [r["d"]["sd"] for r in elig if r["d"].get("sd")]
        sdd = [r["d"]["sdds"] for r in elig if r["d"].get("sdds")]
        hls = [r["d"]["hl"] for r in elig if r["d"].get("hl")]
        print(f"   fit sd range {min(sdv):.3f}..{max(sdv):.3f}; sd(dS) range {min(sdd):.3f}..{max(sdd):.3f}; hl range {min(hls):.1f}..{max(hls):.1f} bars")
        zn = [r["d"]["z_nt"] for r in elig if r["d"]["z_nt"] is not None]
        print(f"   z with the refusing test skipped: {len(zn)} ticks, min {min(zn):+.2f}, max {max(zn):+.2f} (entry needs |z| >= {bot.p.z_in})")
    return elig, valid


elig_r, valid_r = summarise(RBOB, "RBOB crack")
elig_d, valid_d = summarise(DSL, "DIESEL crack (comparison)")

# ---- same bot, same fit_, on the hourly-candle proxy (DH): is the RBOB refusal a 30-minute-scale effect?
DHs = DATA["DH"]
rows_h = []
for k in range(len(DHs["ticks"])):
    ctx = make_ctx(DHs, k, dict(acct0))
    d, v = diag_at(bot, ctx, RBOB)
    if d is not None and d["m"] >= bot.p.min_bars:
        rows_h.append((DHs["ticks"][k]["now"], d))
vh = [r for r in rows_h if r[1]["ok"]]
th = [r[1]["t"] for r in rows_h if r[1].get("t") is not None]
print(f"\nHOURLY PROXY (DH, plumbing only): RBOB crack eligible ticks {len(rows_h)} ({F(rows_h[0][0])} .. {F(rows_h[-1][0])}); VALID {len(vh)}; t range {min(th):+.2f} .. {max(th):+.2f}; "
      f"refusing tests {dict(Counter(r[1]['why'] for r in rows_h))}; |z| >= z_in on valid ticks: {sum(1 for r in vh if abs(r[1]['z']) >= bot.p.z_in)}")

# ---- excursion needed (latest tick)
last = [r for r in ROWS[RBOB] if r["d"] is not None][-1]
Ld = last["d"]
full = list(Ld["full"])
L = len(full)
rng = max(full) - min(full)
ssd_w = stt.pstdev(full)
print(f"\nLATEST TICK {F(last['now'])}: series of {L} points (window cap n = {bot.p.n}); refused by {Ld['why']}: t {Ld['t']:+.3f}, b {Ld['b']:+.5f}, "
      f"hl {Ld['hl']:.1f}, fit sd {Ld['sd']:.3f}, sd(dS) {Ld['sdds']:.3f}, window sample sd {ssd_w:.3f}, window range (max-min) {rng:.3f} $/bbl, s_now {Ld['s']:.3f}")
m_now = Ld["m"]
print(f"HEURISTIC (not a replay): OLS t scales with sqrt(m) at a constant b and variance ratio, so t = {Ld['t']:+.3f} at m = {m_now} bars would reach {bot.p.t_max} at m = {m_now * (bot.p.t_max / Ld['t']) ** 2:.0f} bars "
      f"(+{m_now * (bot.p.t_max / Ld['t']) ** 2 - m_now:.0f} joint open bars, about {(m_now * (bot.p.t_max / Ld['t']) ** 2 - m_now) / 46.0:.1f} open trading days at ~46 bars/day), if b and the residual ratio did not move.")
print("\nEXCURSION SEARCH: triangular bump of peak A added to the last K+1 points of the bot's own series (zero at both ends, so the live crack is unchanged),")
print("smallest A on a 0.05 grid in [0, 6] for which the bot's OWN fit_ returns a fit (every test). Shapes K = 24, 48, 96 bars (12, 24, 48 h): the whole set.")
EXC = {}
for K in (24, 48, 96):
    for sgn in (+1, -1):
        passes = []
        for i in range(0, 121):
            A = i * 0.05
            s2 = list(full)
            i0 = L - 1 - K
            for j in range(K + 1):
                s2[i0 + j] += sgn * A * (1.0 - abs(2.0 * j / K - 1.0))
            f_ = bot.fit_(s2)
            if f_ is not None:
                passes.append((A, f_))
        if passes:
            A0, f0 = passes[0]
            EXC[(K, sgn)] = A0
            s2 = list(full)
            for j in range(K + 1):
                s2[L - 1 - K + j] += sgn * A0 * (1.0 - abs(2.0 * j / K - 1.0))
            d2 = ou_diag(s2, bot.p)
            print(f"   K {K:2d} bars sign {sgn:+d}: min A = {A0:.2f} $/bbl = {A0 / rng:.1%} of the window range = {A0 / ssd_w:.2f} window sd; passing grid points {len(passes)} of 121 "
                  f"(A {passes[0][0]:.2f}..{passes[-1][0]:.2f}); at min A: t {f0['t']:+.3f} hl {f0['hl']:.1f} sd {f0['sd']:.3f}; refit z of the live crack {(Ld['s'] - f0['mu']) / f0['sd']:+.2f}")
        else:
            EXC[(K, sgn)] = None
            print(f"   K {K:2d} bars sign {sgn:+d}: NO pass for any A up to 6.00 $/bbl ({6.0 / rng:.0%} of the window range)")

print("\nSAME SEARCH, FUTURE PATH (POST-HOC ADDITION 1, not pre-registered; ARTEFACT, DISCARDED: the K appended bars are noise-free, so they shrink the residual variance and inflate |t|. Printed because it was tried; do not use):")
print("append K future bars to the series that start at the live crack, rise (sign +) or fall (sign -) by A at K/2 and return to the live crack at K; same fit_ test.")
EXCF = {}
for K in (24, 48, 96):
    for sgn in (+1, -1):
        passes = []
        for i in range(0, 121):
            A = i * 0.05
            fut = [full[-1] + sgn * A * (1.0 - abs(2.0 * j / K - 1.0)) for j in range(1, K + 1)]
            s2 = (full + fut)[-(bot.p.n + 1):]
            f_ = bot.fit_(s2)
            if f_ is not None:
                passes.append((A, f_, s2))
        if passes:
            A0, f0, s2 = passes[0]
            EXCF[(K, sgn)] = A0
            print(f"   K {K:2d} bars sign {sgn:+d}: min A = {A0:.2f} $/bbl = {A0 / rng:.1%} of the window range = {A0 / ssd_w:.2f} window sd; passing grid points {len(passes)} of 121 (A {passes[0][0]:.2f}..{passes[-1][0]:.2f}); "
                  f"at min A: t {f0['t']:+.3f} hl {f0['hl']:.1f} sd {f0['sd']:.3f}; z of the final point {(s2[-1] - f0['mu']) / f0['sd']:+.2f}")
        else:
            EXCF[(K, sgn)] = None
            print(f"   K {K:2d} bars sign {sgn:+d}: NO pass for any A up to 6.00 $/bbl ({6.0 / rng:.0%} of the window range)")

# ---- support in the hourly candles
print("\nRAMP SEARCH (POST-HOC ADDITION 2, not pre-registered; reported with the other 12 shapes: 6 in-window, 6 future-path, 6 ramp = 18 excursion shapes tried in all):")
print("the live crack MOVES by D $/bbl over the last R bars of the bot's own series (linear ramp, the current slot bar and s_now both end at s_now + D), then the bot's own fit_ runs at that tick.")
print("'fit' = fit_ returns a fit (t <= -1.5 and the other tests); 'entry-capable' = fit AND z_in <= |z| < z_stop AND hl_min <= hl <= hl_max (the cost gate is not evaluated; it passes at |z| 2 with room).")
base = list(full[:-1])
EXR = {}
for R in (2, 8, 24):
    for sgn in (+1, -1):
        fit_pts, ent_pts, rows_ = [], [], {}
        for i in range(0, 121):
            Dl = sgn * i * 0.05
            b2 = list(base)
            for r in range(R):
                b2[len(b2) - R + r] += Dl * (r + 1) / R
            s2 = b2 + [b2[-1]]
            f_ = bot.fit_(s2)
            if f_ is not None:
                z_ = (s2[-1] - f_["mu"]) / f_["sd"]
                fit_pts.append((abs(Dl), f_, z_))
                if bot.p.z_in <= abs(z_) < bot.p.z_stop and bot.p.hl_min <= f_["hl"] <= bot.p.hl_max:
                    ent_pts.append((abs(Dl), f_, z_))
            if abs(i * 0.05 - round(i * 0.05)) < 1e-9 and round(i * 0.05) in (1, 2, 3):
                d_ = ou_diag(s2, bot.p)
                rows_[round(i * 0.05)] = (d_.get("t"), d_.get("why"))
        fz = fit_pts[0] if fit_pts else None
        ez = ent_pts[0] if ent_pts else None
        EXR[(R, sgn)] = (fz[0] if fz else None, ez[0] if ez else None)
        print(f"   R {R:2d} bars ({R / 2:.0f} h) sign {sgn:+d}: t at |D| 1/2/3 = " + " / ".join(f"{rows_[k][0]:+.2f}" if rows_.get(k) and rows_[k][0] is not None else "n/a" for k in (1, 2, 3))
              + "; fit passes from |D| = " + (f"{fz[0]:.2f} $/bbl = {fz[0] / rng:.0%} of the window range (z there {fz[2]:+.2f})" if fz else "NEVER up to 6.00")
              + "; entry-capable from |D| = " + (f"{ez[0]:.2f} $/bbl = {ez[0] / rng:.0%} of the window range (t {ez[1]['t']:+.2f}, z {ez[2]:+.2f}, hl {ez[1]['hl']:.1f})" if ez else "NEVER up to 6.00"))

print("\nSUPPORT in the hourly candles (data/cache/perp_candles.json): crack = 42 x RBOB close - WTI close, $/bbl.")
cw = {r[0]: r[4] for r in CAND[WTI] if r[4] is not None}
cr = {r[0]: r[4] for r in CAND[RBOB] if r[4] is not None}
common = sorted(set(cw) & set(cr))
crack = {t: GAL * cr[t] / CS[RBOB] - cw[t] / CS[WTI] for t in common}
print(f"   WTI candles {len(cw)} ({F(min(cw))}..{F(max(cw))}); RBOB candles {len(cr)} ({F(min(cr))}..{F(max(cr))}) = {(max(cr) - min(cr)) / 86400:.1f} days, NOT 30; common hourly points {len(common)}")
ser = [(t, crack[t]) for t in common]
vals = [v for _, v in ser]
tsx = [t for t, _ in ser]
print(f"   hourly RBOB crack: min {min(vals):.3f} max {max(vals):.3f} range {max(vals) - min(vals):.3f} $/bbl; sd of consecutive hourly changes {stt.stdev([b_ - a_ for (t0, a_), (t1, b_) in zip(ser, ser[1:]) if t1 - t0 == 3600]):.3f}")
byday = defaultdict(list)
for t, v in ser:
    byday[F(t, "%m-%d")].append(v)
dr = {d: max(v) - min(v) for d, v in byday.items() if len(v) >= 12}
print(f"   daily range (max-min of hourly closes, days with >= 12 points, n={len(dr)}): median {stt.median(dr.values()):.3f}, max {max(dr.values()):.3f} on {max(dr, key=dr.get)}")
print("   Windows are calendar windows of K/2 hours between two candle labels, kept only if no internal gap exceeds 3 h (the crude 22-23Z break is inside; weekends excluded) and >= 70% of the hours are present.")


def chord_devs(ts_, vs_, hrs):
    out = []
    pos = {t: i for i, t in enumerate(ts_)}
    for i, t in enumerate(ts_):
        e = t + 3600 * hrs
        if e not in pos:
            continue
        j = pos[e]
        w = list(zip(ts_[i:j + 1], vs_[i:j + 1]))
        if len(w) < 0.7 * (hrs + 1) or any(b_[0] - a_[0] > 3 * 3600 for a_, b_ in zip(w, w[1:])):
            continue
        v0, v1 = w[0][1], w[-1][1]
        out.append((max(abs(v - (v0 + (v1 - v0) * (tt - t) / (3600.0 * hrs))) for tt, v in w), t))
    return out


def count_support(devs, A, hrs):
    n_ge = sum(1 for d, _ in devs if d >= A)
    cnt, end = 0, -1
    for d, t in sorted(devs, key=lambda x: x[1]):
        if d >= A and t >= end:
            cnt += 1
            end = t + 3600 * hrs
    return n_ge, cnt


for K in (24, 48, 96):
    hrs = K // 2
    devs = chord_devs(tsx, vals, hrs)
    ds_ = sorted(d for d, _ in devs)
    if not ds_:
        print(f"   K {K:2d} ({hrs} h): no qualifying windows")
        continue
    q = lambda p_: ds_[min(len(ds_) - 1, int(p_ * len(ds_)))]
    print(f"   K {K:2d} ({hrs} h) windows {len(devs)}: peak deviation from the chord: median {q(0.5):.3f}, p90 {q(0.9):.3f}, max {ds_[-1]:.3f} $/bbl")
    for lab, E_ in (("in-window", EXC), ("future path", EXCF)):
        for sgn in (+1, -1):
            A = E_.get((K, sgn))
            if A is None:
                print(f"        {lab} sign {sgn:+d}: no A <= 6.00 passes the fit, nothing to support")
                continue
            n_ge, cnt = count_support(devs, A, hrs)
            print(f"        {lab} sign {sgn:+d}: needed A {A:.2f}: windows >= A {n_ge} of {len(devs)} ({n_ge / len(devs):.1%}), non-overlapping {cnt}, max observed = {ds_[-1] / A:.2f} x A")
print("   (chord deviation is unsigned, so each count supports either sign; it is a necessary condition only: the excursion must also end where the fit sees it.)")
fl = list(full)
print("   Same measure on the bot's own 30-min open bars of the latest tick (%d points, %s .. now; index-based windows of K bars):" % (len(fl), F(D["ticks"][-len(fl)]["now"]) if len(D["ticks"]) >= len(fl) else "-"))
for K in (24, 48, 96):
    devs = []
    for i in range(0, len(fl) - K):
        w = fl[i:i + K + 1]
        devs.append(max(abs(w[j] - (w[0] + (w[-1] - w[0]) * j / K)) for j in range(K + 1)))
    ds_ = sorted(devs)
    print(f"      K {K:2d}: windows {len(devs)}, peak chord deviation median {ds_[len(ds_) // 2]:.3f}, max {ds_[-1]:.3f} $/bbl")

print("   Support for the RAMP moves (E3): signed change of the hourly crack over h hours (h = R/2) between two candle labels (same gap rules), counts of windows with change >= +D / <= -D:")
pos_ = {t: i for i, t in enumerate(tsx)}
for R in (2, 8, 24):
    hrs = max(1, R // 2)
    chg = []
    for i, t in enumerate(tsx):
        e = t + 3600 * hrs
        if e not in pos_:
            continue
        j = pos_[e]
        w = tsx[i:j + 1]
        if len(w) < 0.7 * (hrs + 1) or any(b_ - a_ > 3 * 3600 for a_, b_ in zip(w, w[1:])):
            continue
        chg.append((vals[j] - vals[i], t))
    for sgn in (+1, -1):
        fz, ez = EXR[(R, sgn)]
        ups = sorted(c for c, _ in chg)
        mx_ = max(sgn * c for c, _ in chg)
        txt = f"      R {R:2d} ({hrs} h) sign {sgn:+d}: windows {len(chg)}, largest observed move {mx_:+.2f} $/bbl, 95th pct of |move| {sorted(abs(c) for c, _ in chg)[int(0.95 * len(chg))]:.2f}"
        for lab, D_ in (("fit", fz), ("entry-capable", ez)):
            if D_ is None:
                txt += f"; {lab}: no D <= 6 works"
            else:
                n_ge = sum(1 for c, _ in chg if sgn * c >= D_)
                cnt, end = 0, -1
                for c, t in sorted(chg, key=lambda x: x[1]):
                    if sgn * c >= D_ and t >= end:
                        cnt += 1
                        end = t + 3600 * hrs
                txt += f"; {lab} needs {D_:.2f}: {n_ge} of {len(chg)} windows ({cnt} non-overlapping)"
        print(txt)
    fl_ = list(base)
    chg30 = [fl_[i + R] - fl_[i] for i in range(len(fl_) - R)]
    print(f"      own 30-min bars (R {R}): {len(chg30)} overlapping windows, largest rise {max(chg30):+.2f}, largest fall {min(chg30):+.2f} $/bbl")

# ---- would RBOB have entered even with the t test waived?
nz = [(r["now"], r["d"]["z_nt"], r["d"].get("t")) for r in elig_r if r["d"]["z_nt"] is not None]
print(f"\nRBOB entries if the t test were waived: ticks with |z_nt| >= z_in {bot.p.z_in}: {sum(1 for _, z, _ in nz if abs(z) >= bot.p.z_in)} of {len(nz)}; ticks with t <= t_max AND |z| >= z_in: "
      f"{sum(1 for _, z, t in nz if t <= bot.p.t_max and abs(z) >= bot.p.z_in)}; |z_nt| max {max(abs(z) for _, z, _ in nz):.2f}; z_nt at the best-t tick: "
      + ", ".join("%.2f" % z for n_, z, t in nz if t == min(x[2] for x in nz)))

# ================================================================================================ PART 2
H("PART 2. Hysteresis on t_max: parent vs t_exit -1.2 / -1.0 / -0.8 (entry t_max -1.5 unchanged), bot's own on_tick, diesel crack")


class Hyst(M1):
    """P2-04 with ONE behavioural change: while a position in the product is held, view_ evaluates the bot's own fit_ with t_max := T_EXIT."""
    T_EXIT = None

    def view_(self, ctx, prod):
        if self.T_EXIT is None or not ctx.perp_pos(prod):
            return super().view_(ctx, prod)
        old = self.p.t_max
        self.p.t_max = self.T_EXIT
        try:
            return super().view_(ctx, prod)
        finally:
            self.p.t_max = old


def fill_orders(ctx, acct):
    """Stub broker: buy at the ask, sell at the bid, full size, 12 bps taker fee per fill; updates acct['perp']."""
    book = acct.setdefault("perp", {})
    fills = []
    for o in ctx.orders:
        t = o["inst"][2:]
        q = ctx.perps[t]
        qty = float(o["qty"])
        if qty <= 0 or not q.open or not q.bid or not q.ask:
            continue
        cur = (book.get(t) or {}).get("q", 0.0)
        sgn = 1.0 if o["side"] == "buy" else -1.0
        if o.get("reduce_only"):
            if cur * sgn >= 0:
                continue
            qty = min(qty, abs(cur))
        px = q.ask if sgn > 0 else q.bid
        fee = abs(qty) * px * TAKER / 1e4
        newq = cur + sgn * qty
        if abs(newq) < 1e-9:
            book.pop(t, None)
        else:
            book[t] = {"q": newq, "avg": px, "mk": px}
        fills.append({"t": t, "q": sgn * qty, "px": px, "fee": fee, "tag": o.get("tag", "")})
    return fills


def run(dname, t_exit, prods):
    ds = DATA[dname]
    ticks = ds["ticks"]
    bot = Hyst({})
    bot.T_EXIT = t_exit
    bot.PRODS = tuple(prods)
    p_hold = with_tmax(bot.p, t_exit if t_exit is not None else bot.p.t_max)
    acct = {"mem": {}, "cash": 1e6, "pos": {}, "orders": [], "perp": {}, "watch": []}
    trades, cur = [], None
    for i, tk in enumerate(ticks):
        acct["mem"] = json.loads(json.dumps(acct["mem"]))
        ctx = make_ctx(ds, i, acct)
        held = [t for t in (DSL, RBOB) if (acct["perp"].get(t) or {}).get("q")]
        hinfo = None
        if cur is not None and len(held) == 1:
            d, v = diag_at(bot, ctx, held[0], p_eff=p_hold)
            if d is not None:
                dp = ou_diag(d["full"], with_tmax(bot.p, -1.5))
                hinfo = {"now": tk["now"], "t": d.get("t"), "ok": d["ok"], "parent_ok": dp["ok"], "why": d["why"], "z": d["z"]}
        bot.on_tick(ctx)
        fills = fill_orders(ctx, acct)
        flat = not any(acct["perp"].get(t) for t in LEGS)
        if fills and cur is None and not flat:
            opened = [f for f in fills if f["tag"].startswith("crack")]
            prod = [f["t"] for f in fills if f["t"] in (DSL, RBOB)][0]
            side = 1 if [f for f in fills if f["t"] == prod][0]["q"] > 0 else -1
            z0 = float(opened[0]["tag"].split("z=")[1])
            cur = {"i0": i, "now0": tk["now"], "prod": prod, "side": side, "z0": z0, "cf": 0.0, "fee": 0.0,
                   "n_leg": sum(abs(f["q"]) * f["px"] for f in fills) / 2.0, "bbl": abs([f for f in fills if f["t"] == prod][0]["q"]) / GAL, "exit_tag": None, "held": [], "open_end": False}
        if cur is not None:
            if hinfo:
                cur["held"].append(hinfo)
            for f in fills:
                cur["cf"] += -f["q"] * f["px"]
                cur["fee"] += f["fee"]
                if cur["exit_tag"] is None and not f["tag"].startswith("crack"):
                    cur["exit_tag"] = f["tag"]
            if flat:
                cur.update(i1=i, now1=tk["now"], net=cur["cf"] - cur["fee"])
                cur["bps"] = cur["net"] / cur["n_leg"] * 1e4
                cur["gross_bps"] = cur["cf"] / cur["n_leg"] * 1e4
                cur["fee_bps"] = cur["fee"] / cur["n_leg"] * 1e4
                trades.append(cur)
                cur = None
    if cur is not None:                                 # open at the end of the data: marked at the taker exit (not a closed trade)
        ctx = make_ctx(ds, len(ticks) - 1, acct)
        cf, fee = cur["cf"], cur["fee"]
        for t in LEGS:
            q = (acct["perp"].get(t) or {}).get("q", 0.0)
            if q:
                qq = ctx.perps[t]
                px = (qq.bid if q > 0 else qq.ask) or qq.mark
                cf += q * px
                fee += abs(q) * px * TAKER / 1e4
        cur.update(net=cf - fee, bps=(cf - fee) / cur["n_leg"] * 1e4, now1=ticks[-1]["now"], open_end=True, exit_tag="OPEN at data end")
    return trades, cur


ARMS = [("PARENT t_exit=-1.5", None), ("H1 t_exit=-1.2", -1.2), ("H2 t_exit=-1.0", -1.0), ("H3 t_exit=-0.8", -0.8)]
RES = {}
for dname in ("D30", "DH"):
    ds = DATA[dname]
    first_fit = None
    print(f"\n--- dataset {dname}: {len(ds['ticks'])} ticks {F(ds['ticks'][0]['now'])} .. {F(ds['ticks'][-1]['now'])}")
    for label, te in ARMS:
        closed, opn = run(dname, te, (DSL,))
        RES[(dname, label)] = (closed, opn)
        n = len(closed)
        if n:
            bps = [t["bps"] for t in closed]
            print(f"  {label:20s} closed {n} wins {sum(b > 0 for b in bps)} mean net {stt.mean(bps):+8.1f} bps (gross {stt.mean(t['gross_bps'] for t in closed):+.1f}, fees {stt.mean(t['fee_bps'] for t in closed):.1f}) "
                  f"net ${sum(t['net'] for t in closed):+8.2f} (${sum(t['net'] for t in closed) / n:+.2f}/trade) day clusters {len({F(t['now0'], '%m-%d') for t in closed})} exits {dict(Counter(t['exit_tag'] for t in closed))}"
                  + (f"; plus OPEN at end: entry {F(opn['now0'])} marked {opn['bps']:+.1f} bps" if opn else ""))
        else:
            print(f"  {label:20s} closed 0" + (f"; OPEN at end: entry {F(opn['now0'])} marked {opn['bps']:+.1f} bps" if opn else ""))
        for t in closed + ([opn] if opn else []):
            hs = t["held"]
            hyst_ticks = sum(1 for h in hs if h["ok"] and not h["parent_ok"])
            print(f"      {F(t['now0'])} -> {F(t['now1'])} {'long' if t['side'] > 0 else 'short'} diesel z0 {t['z0']:+.2f} net ${t['net']:+7.2f} = {t['bps']:+7.1f} bps (gross {t.get('gross_bps', float('nan')):+.1f}) exit '{t['exit_tag']}' "
                  f"held {len(hs)} eval ticks, {hyst_ticks} held on hysteresis only (t between -1.5 and t_exit)")

# ---- episodes
H("EPISODES (entries of ALL four arms in one dataset chained by gaps <= 24 h) and the per-episode comparison")
EPI = {}
for dname in ("D30", "DH"):
    ents = []
    for label, _ in ARMS:
        closed, opn = RES[(dname, label)]
        for t in closed + ([opn] if opn else []):
            ents.append((t["now0"], label))
    ents.sort()
    eps, cur_ep = [], []
    for t0, lab in ents:
        if cur_ep and t0 - cur_ep[-1][0] > 24 * 3600:
            eps.append(cur_ep)
            cur_ep = []
        cur_ep.append((t0, lab))
    if cur_ep:
        eps.append(cur_ep)
    EPI[dname] = [(e[0][0], e[-1][0]) for e in eps]
    print(f"\n{dname}: {len(eps)} episode(s)")
    for ei, (lo, hi) in enumerate(EPI[dname]):
        row = {}
        for label, _ in ARMS:
            closed, opn = RES[(dname, label)]
            ts_ = [t for t in closed + ([opn] if opn else []) if lo <= t["now0"] <= hi]
            row[label] = ts_
        print(f"  episode {ei + 1}: entries {F(lo)} .. {F(hi)} (day cluster {F(lo, '%m-%d')})")
        for label, _ in ARMS:
            ts_ = row[label]
            print(f"     {label:20s} trades {len(ts_)} net ${sum(t['net'] for t in ts_):+8.2f}  " + "; ".join(f"{F(t['now0'], '%m-%d %H:%M')}->{F(t['now1'], '%m-%d %H:%M')} {t['exit_tag']}" for t in ts_))
        EPI[dname][ei] = (lo, hi, row)

# ---- rule
H("PRE-REGISTERED RULE for writing p2_crack_ou_m3.py")


def sig(ts_):
    return [(t["now0"], t["now1"], round(t["net"], 6), t["exit_tag"]) for t in ts_]


diff_eps, fail, mech_ok = [], [], True
power_in = {}
for dname in ("D30", "DH"):
    for ei, (lo, hi, row) in enumerate(EPI[dname]):
        par = row["PARENT t_exit=-1.5"]
        differs = [lab for lab, _ in ARMS[1:] if sig(row[lab]) != sig(par)]
        if differs:
            diff_eps.append((dname, ei + 1, lo))
        for lab, _ in ARMS[1:]:
            nv, npar = sum(t["net"] for t in row[lab]), sum(t["net"] for t in par)
            if not nv > npar:
                fail.append((dname, ei + 1, lab, round(nv - npar, 2)))
        # mechanical: every parent 'fit lost' exit avoided by each variant with the fit still short of t_exit
        for t in par:
            if t["exit_tag"] == "fit lost":
                last_h = t["held"][-1] if t["held"] else None
                for lab, te in ARMS[1:]:
                    vt = [x for x in row[lab] if x["now0"] == t["now0"]]
                    avoided = bool(vt) and vt[0]["exit_tag"] != "fit lost"
                    print(f"   {dname} ep{ei + 1}: parent 'fit lost' exit {F(t['now1'])} (held-tick t {fs(last_h['t'] if last_h else None, '%+.3f')}); {lab}: "
                          + ("exit avoided -> " + vt[0]["exit_tag"] + f" at {F(vt[0]['now1'])}, net ${vt[0]['net']:+.2f} vs parent ${t['net']:+.2f}" if avoided else "NOT avoided (same or later 'fit lost')"))
                    if not avoided:
                        mech_ok = False
days = {F(lo, "%m-%d") for _, _, lo in diff_eps}
print(f"\n(a) independent episodes (per dataset) where some variant differs from the parent: {len(diff_eps)} -> {'MET' if len(diff_eps) >= 3 else 'NOT MET (needs >= 3)'}")
print(f"(b) episodes x variants where the variant's episode net $ is NOT strictly above the parent's: {len(fail)} {fail} -> {'MET' if not fail else 'NOT MET'}")
print(f"(c) differing episodes lie on {len(days)} day cluster(s) {sorted(days)} (needs >= 2); all parent 'fit lost' exits avoided by every variant with the fit short of t_exit: {mech_ok}")
WRITE = len(diff_eps) >= 3 and not fail and len(days) >= 2 and mech_ok
print("=> WRITE m3:", WRITE)

# ---- merged independent episodes (wall-clock) and power
H("INDEPENDENT EPISODES POOLED (D30 and DH merged when their entry spans overlap in wall-clock) AND POWER")
spans = sorted([(lo, hi, dn) for dn in EPI for lo, hi, _ in EPI[dn]])
merged = []
for lo, hi, dn in spans:
    if merged and lo <= merged[-1][1] + 24 * 3600:
        merged[-1][1] = max(merged[-1][1], hi)
        merged[-1][2].add(dn)
    else:
        merged.append([lo, hi, {dn}])
print(f"episodes D30 {len(EPI['D30'])}, DH {len(EPI['DH'])}; pooled independent episodes {len(merged)}: " + "; ".join(f"{F(a)}..{F(b)} {sorted(c)}" for a, b, c in merged))
alld = {F(lo, "%m-%d") for dn in EPI for lo, _, _ in EPI[dn]}
print(f"pooled day clusters (entry UTC dates, any arm): {len(alld)} {sorted(alld)}")
par_trades = [t for dn in ("D30", "DH") for t in RES[(dn, 'PARENT t_exit=-1.5')][0]]
print("parent closed trades pooled over D30 + DH (NOT independent where the two overlap in time):", len(par_trades))
# fallback noise scale: sd of the change of the diesel crack over the parent's typical hold (17 bars = 3 x entry hl 5.7), in the bot's own open bars, x barrels per trade
ctx_l = make_ctx(D, len(D["ticks"]) - 1, dict(acct0))
bd = Hyst({})
dser = bd.series_(ctx_l, DSL)
H_BARS = 17
dch = [dser[i + H_BARS] - dser[i] for i in range(len(dser) - H_BARS)]
bbl = par_trades[0]["bbl"] if par_trades else 22.0
sd_h = stt.stdev(dch)
print(f"fallback noise scale: sd of the diesel-crack change over {H_BARS} bars (overlapping windows, {len(dch)} of them, own open bars {len(dser)} points) = {sd_h:.3f} $/bbl x {bbl:.2f} bbl per trade = ${sd_h * bbl:.2f} per trade (gross move only)")
sd_tr = stt.stdev([t["net"] for t in par_trades]) if len(par_trades) > 1 else None
for lab, _ in ARMS[1:]:
    dif = []
    for dn in ("D30", "DH"):
        for lo, hi, row in EPI[dn]:
            dif.append(sum(t["net"] for t in row[lab]) - sum(t["net"] for t in row["PARENT t_exit=-1.5"]))
    md = stt.mean(dif)
    sdd = stt.stdev(dif) if len(dif) > 1 else None
    n1 = (2.8 * sdd / md) ** 2 if (sdd and abs(md) > 1e-9) else None
    n2 = (2.8 * sd_h * bbl / md) ** 2 if abs(md) > 1e-9 else None
    print(f"  {lab}: per-episode difference (variant - parent, $) over {len(dif)} episode(s) {[round(x, 2) for x in dif]}: mean {md:+.2f}; sd of differences {fs(sdd, '%.2f')};"
          f" independent episodes needed for a paired test (alpha 0.05, power 0.8): from the observed sd {fs(n1, '%.0f')}; from the fallback noise ${sd_h * bbl:.2f} per trade {fs(n2, '%.0f')}")

# ---- secondary: as live, both products
H("SECONDARY: as live (both products, bot picks the larger |z|): entries of parent and variants")
for dname in ("D30", "DH"):
    for label, te in ARMS:
        closed, opn = run(dname, te, (DSL, RBOB))
        print(f"  {dname} {label:20s} closed {len(closed)} (RBOB {sum(1 for t in closed if t['prod'] == RBOB)}), net ${sum(t['net'] for t in closed):+8.2f}"
              + (f"; OPEN at end {opn['prod'][2:-6]} entry {F(opn['now0'])} marked {opn['bps']:+.1f} bps" if opn else "")
              + "  " + "; ".join(f"{t['prod'][2:-6]} {F(t['now0'], '%m-%d %H:%M')} {t['net']:+.2f} '{t['exit_tag']}'" for t in closed))
