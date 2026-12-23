#!/usr/bin/env python3
"""P2-04 'fit lost' post-mortem, 2026-12-23 (quant research, desk P2). READ-ONLY.

One trade: P2-04 entered a diesel crack +1 (long diesel / short WTI) at the 07:35Z slow tick and exited at the
14:12Z slow tick with tag "fit lost". This script reconstructs, tick by tick, what the bot's OWN class
(strategies/p2_spreads/p2_crack_ou_m1.CrackOUOpenBook: fit_, series_, view_, on_tick) saw and returned, and prices
three exit rules on the same entry.

No look-ahead. At slow tick T the engine (engine/runner.py:230) writes the CURRENT slot's bar from T's quotes
BEFORE the bots run, and every earlier slot's bar is final. So the bars the bot saw at T are:
    perp_bars.json rows with slot < slot(T)        (final: written by earlier ticks, never touched again)
  + one row for slot(T) built from the quotes of the slow tick itself (data/snaps/<day>/<HHMM>.json.gz, the exact
    view the bots got), with the engine's own formula (perptape._mid, spread = ask-bid, open flag).
The stored perp_bars.json row for slot(T) is NOT used: it holds the LAST fast tick of the slot (up to ~25 min after T).
Validation (section B): the replayed on_tick must reproduce the logged entry (tag z=-2.06, fills' qty, fair prices) and
must produce no order at any other tick of the hold except the exit.

Inputs (read-only ledger files): data/ticks.jsonl, data/snaps/*/*.json.gz, data/meta/perp_bars.json, data/fills/2026-12-23.jsonl,
data/accounts/P2-04.json, config/fund.json, fund/roster.json, and the bot's source. Nothing under data/ engine/ fund/ config/ is written.

Run (any cwd):  python3 -B research/notes/p2-fitlost-postmortem-2026-12-23.py > research/notes/p2-fitlost-postmortem-2026-12-23.out.txt
"""
import datetime as dt
import gzip
import importlib
import json
import math
import sys
from collections import Counter

sys.dont_write_bytecode = True
ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)

from engine.model import Obj                     # noqa: E402
from engine.perptape import PerpHistory, _mid     # noqa: E402
from engine.sdk import Context                   # noqa: E402

M1 = importlib.import_module("strategies.p2_spreads.p2_crack_ou_m1").CrackOUOpenBook
CFG = json.load(open(ROOT + "/config/fund.json"))
BARS = json.load(open(ROOT + "/data/meta/perp_bars.json"))
ACCT = json.load(open(ROOT + "/data/accounts/P2-04.json"))
ROSTER = {b["id"]: b for b in json.load(open(ROOT + "/fund/roster.json"))["bots"]}
FILLS = [json.loads(l) for l in open(ROOT + "/data/fills/2026-12-23.jsonl") if '"P2-04"' in l]
TAKER = CFG["perps"]["fees"]["taker_bps"]
WTI, DSL, RBOB = "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE"
GAL = 42.0
SLOT_S = CFG["perps"]["bar_minutes"] * 60.0


def F(t, fmt="%m-%d %H:%M:%S"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(fmt)


def H(title):
    print("\n" + "=" * 130 + "\n" + title + "\n" + "=" * 130)


def fs(x, f="%.3f", na="  -  "):
    return na if x is None else f % x


# ------------------------------------------------------------------------------------------------ slow ticks
def load_slow_ticks(t_from):
    out = []
    for l in open(ROOT + "/data/ticks.jsonl"):
        d = json.loads(l)
        if d.get("slow") and d["ts"] >= t_from and d.get("ok"):
            p = dt.datetime.fromtimestamp(d["ts"], dt.timezone.utc).strftime(ROOT + "/data/snaps/%Y-%m-%d/%H%M.json.gz")
            s = json.load(gzip.open(p))
            assert abs(s["ts"] - d["ts"]) < 1.0, (p, s["ts"], d["ts"])      # ticks.jsonl rounds ts to the second
            out.append((s["ts"], s))
    return out


SEATED = ROSTER["P2-04"]["seated"]
TICKS = load_slow_ticks(SEATED)
IDX = {int(t): i for i, (t, _) in enumerate(TICKS)}
ENTRY_TS = min(f["ts"] for f in FILLS)
EXIT_TS = max(f["ts"] for f in FILLS)
K0, K1 = IDX[int(ENTRY_TS)], IDX[int(EXIT_TS)]
NTK = len(TICKS)


def make_ctx(i, mem, perp_pos=None, cash=None, deep_books=False):
    """Real engine.sdk.Context at slow tick i, bars as the bot saw them (see module docstring)."""
    T, snap = TICKS[i]
    slot = int(T // SLOT_S) * SLOT_S
    quotes = {pid: Obj(q) for pid, q in snap["perps"].items()}
    bars = {}
    for t, rows in BARS.items():
        rr = [r for r in rows if r[0] < slot]
        q = quotes.get("P:" + t)
        if q is not None:
            m = _mid(q)
            if m is not None:
                sp = (q["ask"] - q["bid"]) if (q.get("bid") and q.get("ask")) else None
                rr.append([slot, round(m, 6), q.get("ref"), sp, int(bool(q.get("open")))])
        bars[t] = rr
    if deep_books:
        for q in quotes.values():
            if q.get("bid") and q.get("ask"):
                q["lv"] = {"bids": [[q["bid"], 1e7]], "asks": [[q["ask"], 1e7]]}
    acct = {"mem": mem, "cash": cash if cash is not None else ACCT["start"], "pos": {}, "orders": [],
            "perp": {t: {"q": q, "avg": 0.0, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": T, "grp": "CRUDE", "mk": 0.0}
                     for t, q in (perp_pos or {}).items()}, "watch": []}
    view = {"markets": [], "perps": quotes, "perp_hist": PerpHistory({}, bars, None), "by_id": {}}
    return Context(now=T, tick=int(T // 1800), bot="P2-04", pod="P2", cfg=CFG, acct=acct, equity=ACCT["start"], view=view,
                   history=None, limits={"size_mult": 1.0})


# ------------------------------------------------------------------------------------------------ diagnostics
def ou_diag(s, p):
    """fit_ re-stated line for line, but computing EVERY statistic and every test, to say which test binds.
    Tests in fit_'s order: T1 m >= min_bars | T2 sxx > 1e-12 | T3 rv > 0 and b < 0 | T4 0 < phi < 1 | T5 t <= t_max |
    T6 |mu - sample mean| <= 2 x sample sd (and sd > 0). The bot's own fit_ is asserted equal in probe()."""
    m = len(s) - 1
    o = {"m": m, "tests": {}, "first_fail": None, "ok": False}
    o["tests"]["T1 m>=min_bars"] = (m >= p.min_bars, f"m={m} vs {p.min_bars}")
    if m < p.min_bars:
        o["first_fail"] = "T1 too few bars"
        return o
    x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
    mx, my = sum(x) / m, sum(y) / m
    sxx = sum((v - mx) ** 2 for v in x)
    o["tests"]["T2 sxx>1e-12"] = (sxx > 1e-12, f"sxx={sxx:.4g}")
    if sxx <= 1e-12:
        o["first_fail"] = "T2 flat"
        return o
    b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
    a = my - b * mx
    sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
    rv = sse / max(1, m - 2)
    o.update(b=b, a=a, rv=rv)
    o["tests"]["T3 b<0 (and rv>0)"] = (rv > 0 and b < 0, f"b={b:+.5f}")
    phi = 1.0 + b
    o["phi"] = phi
    o["tests"]["T4 0<phi<1"] = (0.0 < phi < 1.0, f"phi={phi:.5f}")
    t = b / math.sqrt(rv / sxx) if rv > 0 else float("nan")
    o["t"] = t
    o["tests"]["T5 t<=t_max"] = (t <= p.t_max, f"t={t:+.3f} vs {p.t_max}")
    ms = sum(s) / len(s)
    ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
    o.update(ms=ms, ssd=ssd)
    if 0.0 < phi < 1.0 and b != 0:
        o["hl"] = math.log(2.0) / -math.log(phi)
        o["mu"] = -a / b
        o["sd"] = math.sqrt(rv / (1.0 - phi * phi))
        o["tests"]["T6 |mu-mean|<=2*ssd"] = (abs(o["mu"] - ms) <= 2.0 * ssd and o["sd"] > 0,
                                              f"|mu-mean|={abs(o['mu'] - ms):.3f} vs 2*ssd={2 * ssd:.3f}")
    else:
        o["tests"]["T6 |mu-mean|<=2*ssd"] = (None, "not evaluable")
    for k, (ok, _) in o["tests"].items():
        if ok is False:
            o["first_fail"] = k
            break
    o["ok"] = o["first_fail"] is None
    return o


def probe(bot, i, prod):
    """What the bot's own view_ returns for `prod` at tick i, plus diagnostics; asserts diag == fit_/view_."""
    ctx = make_ctx(i, {})
    v = bot.view_(ctx, prod)
    nb = len(bot.series_(ctx, prod))
    if v is None:
        return {"i": i, "prod": prod, "view": None, "nb": nb, "fit": None, "z": None, "z_nt": None}
    s = bot.series_(ctx, prod) + [v["s"]]
    d = ou_diag(s, bot.p)
    fit = bot.fit_(s)
    assert (fit is not None) == d["ok"], (F(TICKS[i][0]), prod, fit, d)
    assert (v["fit"] is not None) == (fit is not None)
    if fit:
        assert abs(fit["mu"] - d["mu"]) < 1e-12 and abs(fit["sd"] - d["sd"]) < 1e-12 and abs(fit["hl"] - d["hl"]) < 1e-12 and abs(fit["t"] - d["t"]) < 1e-12
    d_nodup = ou_diag(s[:-1], bot.p)     # diagnostic only: drop the duplicated last point (slot bar == s_now)
    leg = 0.5 * (GAL * v["sa"] + v["sb"])
    others_ok = all(ok for k, (ok, _) in d["tests"].items() if not k.startswith("T5"))
    z_nt = (v["s"] - d["mu"]) / d["sd"] if (others_ok and "mu" in d) else None       # z if ONLY the t-stat test T5 were waived
    return {"i": i, "z_nt": z_nt, "prod": prod, "view": v, "diag": d, "fit": fit, "z": v["z"], "s": v["s"], "nb": nb, "leg": leg,
            "nodup_ok": d_nodup["ok"], "ca": ctx.perp_cost_bps(prod), "cb": ctx.perp_cost_bps(WTI)}


# ================================================================================================ A. facts
H("A. FACTS: the bot, the config, the ledger")
bot = M1({})
print("bot P2-04 =", ROSTER["P2-04"]["module"], " hash", ROSTER["P2-04"]["hash"], "(roster has no 'params' override -> class PARAMS apply)")
print("PARAMS:", json.dumps(M1.PARAMS, sort_keys=True))
print("config/fund.json perps.fees: taker_bps =", TAKER, " maker_bps =", CFG["perps"]["fees"]["maker_bps"], "| perps.bar_minutes =", CFG["perps"]["bar_minutes"],
      "| bar_days =", CFG["perps"]["bar_days"], "| funding_hours_et =", CFG["perps"]["funding_hours_et"], "| funding_deadband =", CFG["perps"]["funding_deadband"])
print(f"slow ticks since seating ({F(SEATED)}): {NTK};  entry tick = #{K0} {F(TICKS[K0][0])};  exit tick = #{K1} {F(TICKS[K1][0])};  ticks in between: {K1 - K0 - 1}")
print("Ledger account P2-04: real %.4f  fees %.4f  n_fills %d  'funding' key present: %s  perp_closed %s" % (
    ACCT["real"], ACCT["fees"], ACCT["n_fills"], "funding" in ACCT, ACCT["perp_closed"]))
print("Fills (data/fills/2026-12-23.jsonl, bot P2-04):")
print("  ts(Z)            side  inst                 qty        px        fee      notional  fee/notional(bps)  tag")
tot_fee = 0.0
for f in FILLS:
    nt = f["qty"] * f["px"]
    tot_fee += f["fee"]
    print(f"  {F(f['ts'])}  {f['side']:4s}  {f['inst']:20s} {f['qty']:9.2f}  {f['px']:.4f}  {f['fee']:8.4f}  {nt:9.2f}  {f['fee'] / nt * 1e4:8.3f}          {f['tag']}")
print(f"  total fees = {tot_fee:.4f}  (ledger acct.fees {ACCT['fees']:.4f})")
assert abs(tot_fee - ACCT["fees"]) < 1e-3     # fills carry fees rounded to 4 dp

# ================================================================================================ B. validation of the replay
H("B. VALIDATION: does the replayed bot reproduce what the ledger shows? (entry tick and every other tick)")
mem = {}
ctx = make_ctx(K0, mem, deep_books=True, cash=ACCT["start"])
bot = M1({})
bot.on_tick(ctx)
print(f"on_tick at the entry tick {F(TICKS[K0][0])} (flat, cash {ACCT['start']:.0f}, deep fake books so depth does not bind) -> orders:")
for o in ctx.orders:
    print("   ", {k: (round(v, 6) if isinstance(v, float) else v) for k, v in o.items()})
real = {}
for f in FILLS:
    if f["ts"] == ENTRY_TS:
        real[f["inst"]] = real.get(f["inst"], 0.0) + f["qty"] * (1 if f["side"] == "buy" else -1)
print("   actual entry fills, signed qty by instrument:", {k: round(v, 2) for k, v in real.items()})
oq = {o["inst"]: o["qty"] * (1 if o["side"] == "buy" else -1) for o in ctx.orders}
assert abs(oq["P:" + DSL] - real["P:" + DSL]) < 1e-9 and abs(oq["P:" + WTI] - real["P:" + WTI]) < 1e-9, "replayed entry size != ledger"
fills_fair = {f["inst"]: f["fair"] for f in FILLS if f["ts"] == ENTRY_TS}
for o in ctx.orders:
    assert abs(o["fair"] - fills_fair[o["inst"]]) < 5e-7, (o, fills_fair)
assert ctx.orders[0]["tag"] == [f["tag"] for f in FILLS if f["ts"] == ENTRY_TS][0]
print("   OK: replayed order qty, `fair` and tag equal the entry fills (qty to 1e-9, fair to 5e-7). `fair` embeds mu, sd and z, so this pins the quotes,")
print("       bars, mu, sd and z at the entry tick to the ledger (the fills' fair values are an independent record of the fit).")
ENT = dict(ctx.memory["st"])
bot = M1({})
ENT_V = probe(bot, K0, DSL)
mu0, sd0, hl0, z0 = ENT_V["fit"]["mu"], ENT_V["fit"]["sd"], ENT_V["fit"]["hl"], ENT_V["z"]
print(f"   entry state: side {ENT['side']:+d}  z0 {ENT['z0']:.4f}  hl0 {ENT['hl']:.3f} bars  t0 {ENT['t0']:.1f}  | crack s0 {ENT_V['s']:.4f} $/bbl  mu0 {mu0:.4f}  sd0 {sd0:.4f}  t {ENT_V['fit']['t']:.3f}  joint bars {ENT_V['nb']}")

n_pre, bad = 0, []
for i in range(0, K0):
    c = make_ctx(i, {}, deep_books=True)
    M1({}).on_tick(c)
    n_pre += 1
    if c.orders:
        bad.append((F(TICKS[i][0]), c.orders))
print(f"   flat replay at the {n_pre} earlier slow ticks since seating: ticks where the bot would have ordered = {len(bad)} {bad[:3]}  (ledger: first trade at the entry tick)")
assert not bad

pos = {DSL: real["P:" + DSL], WTI: real["P:" + WTI]}
mem = {"st": dict(ENT), "exiting": False}
print("   hold replay with the bot's own memory, position as filled, real on_tick at every slow tick after entry up to the exit:")
HOLD_ORDERS = {}
for i in range(K0 + 1, K1 + 1):
    c = make_ctx(i, mem, perp_pos=pos)
    bot.on_tick(c)
    HOLD_ORDERS[i] = [(o["inst"], o["side"], round(o["qty"], 2), o["tag"]) for o in c.orders]
    print(f"      tick #{i} {F(TICKS[i][0])}: {HOLD_ORDERS[i] if HOLD_ORDERS[i] else '-- no order (holds)'}")
assert all(not o for i, o in HOLD_ORDERS.items() if i < K1), "replay exits before the real exit"
real_exit = sorted((f["inst"], f["side"], round(f["qty"], 2), f["tag"]) for f in FILLS if f["ts"] == EXIT_TS)
assert sorted(HOLD_ORDERS[K1]) == real_exit, (HOLD_ORDERS[K1], real_exit)
print("   OK: replay holds at every tick before the exit and, at the real exit tick, sends exactly the real exit orders (same side, qty, tag 'fit lost').")
print("   memory after exit: cool = exit ts + %.0f s (ledger mem.cool %.1f, exit ts %.1f -> 8 h = 28800 s)" % (mem["cool"] - TICKS[K1][0], ACCT["mem"]["cool"], EXIT_TS))

# ================================================================================================ probes for all ticks
ROWS = {DSL: [probe(bot, i, DSL) for i in range(NTK)], RBOB: [probe(bot, i, RBOB) for i in range(NTK)]}

# ================================================================================================ C. tick table
H("C. TICK BY TICK, 07:30Z-14:30Z (+ the 3 slow ticks after the exit): what the bot's fit_/view_ returned")
print("nb = joint open bars of the two legs in series_ (includes the current slot's bar); fit_ adds s_now and needs m = nb+1-1 = nb >= 96.")
print("s = live crack 42 x diesel - WTI ($/bbl); mu, sd = fitted OU mean and stationary sd; hl = half-life in 30-min bars; t = OLS t of b (must be <= -1.5);")
print("z = (s - mu)/sd as the bot computes it; fit 'N' = fit_ returned None (z None); first_fail = first test in fit_'s order that failed.")
print("z(T5 waived) = the z the bot would have had if ONLY the t-stat test were skipped (diagnostic; the bot does not compute it).\n")
HDR = "tick  time(Z)  | nb   fit  s        mu       sd      hl      t        phi      b         z    z(T5 waived)| first_fail          | bot action"
for prod, label in ((DSL, "DIESEL crack (the HELD leg pair, long +1)"), (RBOB, "RBOB crack (not held)")):
    print(label)
    print(HDR)
    for i in range(K0, min(NTK, K1 + 4)):
        pr = ROWS[prod][i]
        T = TICKS[i][0]
        if pr["view"] is None:
            print(f"#{i:<4d} {F(T, '%H:%M:%S')} | view_ None (book closed / no quote)")
            continue
        d, fit = pr["diag"], pr["fit"]
        act = ""
        if prod == DSL:
            act = "ENTER diesel +1 (z=%.2f)" % pr["z"] if i == K0 else ("hold" if i < K1 else ("EXIT 'fit lost'" if i == K1 else "flat, cool-down (post-exit)"))
        print(f"#{i:<4d} {F(T, '%H:%M:%S')} | {pr['nb']:3d}   {'Y' if fit else 'N'}  {pr['s']:7.3f} {fs(d.get('mu')):>8s} {fs(d.get('sd'), '%.4f'):>7s} {fs(d.get('hl'), '%.1f'):>6s} "
              f"{fs(d.get('t'), '%+.3f'):>7s} {fs(d.get('phi'), '%.4f'):>8s} {fs(d.get('b'), '%+.4f'):>8s} {fs(pr['z'], '%+.2f'):>6s} {fs(pr['z_nt'], '%+.2f'):>9s}   | {(d['first_fail'] or 'ok'):19s} | {act}")
    print()

# ================================================================================================ D. why None at the exit tick
H("D. WHICH CONDITION INSIDE fit_ RETURNED None AT THE EXIT TICK (diesel crack, tick #%d %s)" % (K1, F(TICKS[K1][0])))
px = ROWS[DSL][K1]
d = px["diag"]
print(f"series: {px['nb']} joint open bars + the live s_now = {d['m'] + 1} points;  m = {d['m']} (min_bars {bot.p.min_bars}).")
print("Every test fit_ applies, in code order, with the exit-tick numbers (the first FAIL is what returns None):")
for k, (ok, txt) in d["tests"].items():
    print(f"   {k:24s} {'PASS' if ok else ('FAIL' if ok is False else 'n/a ')}   {txt}")
print("   => binding condition (first FAIL in fit_'s order):", d["first_fail"])
print(f"   other statistics: a={d['a']:+.5f}  b={d['b']:+.5f}  phi={d['phi']:.5f}  hl={fs(d.get('hl'), '%.1f')} bars  mu={fs(d.get('mu'), '%.3f')}  sd={fs(d.get('sd'), '%.4f')}  sample mean {d['ms']:.3f}  sample sd {d['ssd']:.4f}")
print(f"   room on the tests that PASSED: b<0 by {-d['b']:.5f};  phi {d['phi']:.5f} (room to 1.0: {1 - d['phi']:.5f});  t = {d['t']:+.3f} vs bound {bot.p.t_max} -> misses by {d['t'] - bot.p.t_max:+.3f} t-units")
if "mu" in d:
    print(f"   T6: |mu-mean| = {abs(d['mu'] - d['ms']):.3f} = {abs(d['mu'] - d['ms']) / d['ssd']:.2f} sample sd (limit 2.00)")
print(f"   Diagnostic only: the same series WITHOUT the duplicated final point (bar of the current slot == s_now): fit valid = {px['nodup_ok']}")
print("   'Bars aged out'?  store keeps %g days (perps.bar_days), first bar %s; joint open bars at the exit tick = %d (need 96) -> T1 %s;  n=%d window cap not reached (%d bars used)." % (
    CFG["perps"]["bar_days"], F(BARS[DSL][0][0]), px["nb"], "PASSES: not the cause" if d["tests"]["T1 m>=min_bars"][0] else "FAILS", bot.p.n, min(bot.p.n, px["nb"])))

# ================================================================================================ E. flicker
H("E. FIT FLICKER: valid -> None -> valid?  (diesel and RBOB, every slow tick since the first with >= 96 joint bars)")
for prod in (DSL, RBOB):
    rr = ROWS[prod]
    elig = [r for r in rr if r["nb"] >= bot.p.min_bars and r["view"] is not None]
    why = Counter((r["diag"]["first_fail"] if not r["fit"] else "valid") for r in elig)
    print(f"\n{prod}: ticks with a view and >= 96 joint bars: {len(elig)} (first {F(TICKS[elig[0]['i']][0], '%m-%d %H:%M')}); valid {sum(1 for r in elig if r['fit'])}; first-fail reasons: {dict(why)}")
    seq = [(r["i"], bool(r["fit"])) for r in elig]
    flips = [(b[0], a[1], b[1]) for a, b in zip(seq, seq[1:]) if a[1] != b[1]]
    print("   state changes (at tick, from -> to):", [(F(TICKS[k][0], '%m-%d %H:%M'), ("valid" if f_ else "None") + "->" + ("valid" if t_ else "None")) for k, f_, t_ in flips])
    fl = [seq[j][0] for j in range(1, len(seq) - 1) if seq[j - 1][1] != seq[j][1] and seq[j][1] != seq[j + 1][1]]
    print("   one-tick states (a state that lasts exactly 1 tick between two opposite neighbours):", [F(TICKS[k][0], '%m-%d %H:%M') for k in fl] or "none")
    hold = [r for r in elig if K0 <= r["i"] <= K1]
    print(f"   inside the hold (ticks #{K0}..#{K1}, {len(hold)} ticks): fit None at", [F(TICKS[r['i']][0], '%H:%M') for r in hold if not r["fit"]] or "none", "| valid at", sum(1 for r in hold if r["fit"]))
    post = [r for r in elig if r["i"] > K1]
    print(f"   after the exit ({len(post)} slow ticks): ", " ".join("%s:%s" % (F(TICKS[r['i']][0], '%H:%M'), 'Y' if r['fit'] else 'N[' + (r['diag']['first_fail'] or '')[:2] + ']') for r in post))
    ts_ = [r["diag"]["t"] for r in hold]
    print("   t-stat inside the hold: min %.2f  max %.2f; ticks with t within 0.3 of the -1.5 bound: %d of %d; t path: %s" % (
        min(ts_), max(ts_), sum(1 for x in ts_ if abs(x - bot.p.t_max) < 0.3), len(ts_), [round(x, 2) for x in ts_]))
    if prod == DSL:
        print("   valid-fit hl path inside the hold (bars):", [round(r['diag']['hl'], 1) if r['fit'] else None for r in hold])

# ================================================================================================ F. z paths and prices
H("F. Z PATHS OF THE HELD DIESEL CRACK AND OF THE RBOB CRACK, WHOLE HOLD (bot's own view_; z None where fit_ is None)")
print("z_frozen = (s - mu0)/sd0 with the ENTRY fit (mu0 %.4f, sd0 %.4f), what the position looked like against the entry-time model." % (mu0, sd0))
print("tick  time(Z)  | diesel s   z_live fit z(T5 waived) | RBOB s    z_live fit z(T5 waived) | z_frozen(diesel) | diesel bid    ask    | WTI bid    ask")
Z = {}
for i in range(K0, min(NTK, K1 + 4)):
    pd_, pr_ = ROWS[DSL][i], ROWS[RBOB][i]
    q = TICKS[i][1]["perps"]
    Z[i] = (pd_["s"] - mu0) / sd0
    print(f"#{i:<4d} {F(TICKS[i][0], '%H:%M')}   | {pd_['s']:8.3f}  {fs(pd_['z'], '%+.2f'):>6s}  {'Y' if pd_['fit'] else 'N'}   {fs(pd_['z_nt'], '%+.2f'):>7s}     | {pr_['s']:8.3f} {fs(pr_['z'], '%+.2f'):>6s}  {'Y' if pr_['fit'] else 'N'}   {fs(pr_['z_nt'], '%+.2f'):>7s}     | {Z[i]:+8.2f}         | {q['P:' + DSL]['bid']:.4f} {q['P:' + DSL]['ask']:.4f} | {q['P:' + WTI]['bid']:.4f} {q['P:' + WTI]['ask']:.4f}")
zl = [ROWS[DSL][i]["z"] for i in range(K0, K1) if ROWS[DSL][i]["z"] is not None]
print(f"\nHeld diesel crack, live z at ticks #{K0}..#{K1 - 1} ({len(zl)} valid): min {min(zl):+.2f}  max {max(zl):+.2f}  (stop line -4.00, take-profit line -0.30)")
zr = [ROWS[RBOB][i]["z"] for i in range(K0, K1 + 1) if ROWS[RBOB][i]["z"] is not None]
zrn = [ROWS[RBOB][i]["z_nt"] for i in range(K0, K1 + 1) if ROWS[RBOB][i]["z_nt"] is not None]
print(f"RBOB crack with only the t-test waived (diagnostic), {len(zrn)} of {K1 - K0 + 1} ticks: min {min(zrn):+.2f}  max {max(zrn):+.2f}")
print(f"RBOB crack, live z at ticks #{K0}..#{K1} ({len(zr)} of {K1 - K0 + 1} valid): " + (f"min {min(zr):+.2f}  max {max(zr):+.2f}" if zr else "NO valid fit at any tick of the hold, so the bot had no RBOB z"))
print(f"Held crack with the ENTRY fit frozen, ticks #{K0}..#{K1}: min {min(Z[i] for i in range(K0, K1 + 1)):+.2f}  max {max(Z[i] for i in range(K0, K1 + 1)):+.2f}  at the exit tick {Z[K1]:+.2f}")

# ================================================================================================ G. fees vs adverse move
H("G. FEE ARITHMETIC AND ATTRIBUTION OF THE -29.69")
ent = [f for f in FILLS if f["ts"] == ENTRY_TS]
ext = [f for f in FILLS if f["ts"] == EXIT_TS]


def vwap(fs_, inst):
    xs = [f for f in fs_ if f["inst"] == inst]
    q = sum(f["qty"] for f in xs)
    return q, sum(f["qty"] * f["px"] for f in xs) / q, sum(f["fee"] for f in xs)


qd_e, pd_e, fd_e = vwap(ent, "P:" + DSL)
qw_e, pw_e, fw_e = vwap(ent, "P:" + WTI)
qd_x, pd_x, fd_x = vwap(ext, "P:" + DSL)
qw_x, pw_x, fw_x = vwap(ext, "P:" + WTI)
print(f"entry : diesel BUY {qd_e:.2f} gal @ VWAP {pd_e:.5f} (fee {fd_e:.4f});  WTI SELL {qw_e:.0f} ct @ {pw_e:.4f} (fee {fw_e:.4f})")
print(f"exit  : diesel SELL {qd_x:.2f} gal @ {pd_x:.5f} (fee {fd_x:.4f});  WTI BUY {qw_x:.0f} ct @ {pw_x:.4f} (fee {fw_x:.4f})")
assert abs(qd_e - qd_x) < 1e-9 and qw_e == qw_x
bbl = qd_e / GAL
print(f"size  : {bbl:.4f} bbl diesel = {qd_e:.2f} gal / 42;  WTI {qw_e:.0f} ct x cs 0.01 = {qw_e * 0.01:.2f} bbl  (barrel matched)")
print("fee   : taker_bps %.0f x notional per fill: " % TAKER)
for f in FILLS:
    calc = f["qty"] * f["px"] * TAKER * 1e-4
    print(f"        {F(f['ts'], '%H:%M:%S')} {f['inst'][2:]:15s} {f['side']:4s} {f['qty']:9.2f} x {f['px']:.4f} = ${f['qty'] * f['px']:9.2f} x 12bp = {calc:.4f}   ledger {f['fee']:.4f}")
    assert abs(calc - f["fee"]) < 6e-4, f
gross_d = qd_x * (pd_x - pd_e)
gross_w = qw_e * (pw_e - pw_x)
fees = tot_fee
net = gross_d + gross_w - fees
print(f"price P&L: diesel {qd_e:.2f} x ({pd_x:.5f} - {pd_e:.5f}) = {gross_d:+.4f};  WTI {qw_e:.0f} x ({pw_e:.4f} - {pw_x:.4f}) = {gross_w:+.4f};  sum {gross_d + gross_w:+.4f};  funding 0 (ledger perp_closed funding column 0.0: 13:00Z instant inside the deadband)")
print(f"net = {gross_d + gross_w:+.4f} - fees {fees:.4f} = {net:+.4f}   (ledger acct.real {ACCT['real']:+.4f}; per leg incl. fees: diesel {gross_d - fd_e - fd_x:+.2f}, WTI {gross_w - fw_e - fw_x:+.2f}; ledger perp_closed {[x[2] for x in ACCT['perp_closed']]})")
assert abs(net - ACCT["real"]) < 0.01


def mid(i, t):
    q = TICKS[i][1]["perps"]["P:" + t]
    return (q["bid"] + q["ask"]) / 2.0


d_e, d_x, w_e, w_x = mid(K0, DSL), mid(K1, DSL), mid(K0, WTI), mid(K1, WTI)
mid_pnl = qd_e * (d_x - d_e) + qw_e * (w_e - w_x)
crack_e, crack_x = GAL * d_e - w_e / 0.01, GAL * d_x - w_x / 0.01
print(f"mid-to-mid (slow-tick books): diesel mid {d_e:.5f} -> {d_x:.5f}; WTI mid {w_e:.5f} -> {w_x:.5f}; crack {crack_e:.4f} -> {crack_x:.4f} = {crack_x - crack_e:+.4f} $/bbl x {bbl:.4f} bbl = {bbl * (crack_x - crack_e):+.4f}; leg-by-leg mid P&L {mid_pnl:+.4f}")
slip_e = qd_e * (d_e - pd_e) + qw_e * (pw_e - w_e)
slip_x = qd_x * (pd_x - d_x) + qw_x * (w_x - pw_x)
print(f"crossing the book (fill vs mid): entry {slip_e:+.4f}  exit {slip_x:+.4f}  sum {slip_e + slip_x:+.4f}")
assert abs(mid_pnl + slip_e + slip_x - (gross_d + gross_w)) < 1e-6
print(f"check: mid P&L {mid_pnl:+.4f} + crossing {slip_e + slip_x:+.4f} = price P&L {mid_pnl + slip_e + slip_x:+.4f} (fills: {gross_d + gross_w:+.4f})")
print("\nATTRIBUTION of net %+.2f:" % net)
print(f"   adverse crack move at mid (07:35 -> 14:12)    {mid_pnl:+8.2f}   = {mid_pnl / net * 100:5.1f}% of the net loss")
print(f"   spread + book walk (entry + exit crossing)    {slip_e + slip_x:+8.2f}   = {(slip_e + slip_x) / net * 100:5.1f}%")
print(f"   taker fees (4 fills x 12 bps of notional)     {-fees:+8.2f}   = {-fees / net * 100:5.1f}%")
print(f"   funding                                       {0:+8.2f}")
print(f"   total                                         {mid_pnl + slip_e + slip_x - fees:+8.2f}")
nt_e = qd_e * pd_e + qw_e * pw_e
print(f"   fees + crossing = {fees - slip_e - slip_x:.2f} ({(fees - slip_e - slip_x) / -net * 100:.0f}% of the loss) = cost of the round trip; round-trip fees alone = {fees:.2f} = {fees / nt_e * 1e4:.1f} bps of entry gross notional ${nt_e:.0f} (4 x 12 bp = 48 bp on each leg's notional)")
exp_move = (abs(ENT_V["s"] - mu0) * (1.0 - bot.p.z_out / abs(z0)))
print(f"   entry expectation: s0 {ENT_V['s']:.3f} vs mu0 {mu0:.3f} (dev {ENT_V['s'] - mu0:+.3f} = z {z0:+.2f} x sd {sd0:.3f}); reversion to z=-0.3 = {exp_move:+.3f} $/bbl x {bbl:.2f} bbl = ${exp_move * bbl:.2f} gross vs ${fees:.2f} fees ({exp_move * bbl / fees:.2f}x)")
print(f"   actual crack move {crack_x - crack_e:+.3f} $/bbl vs expected {exp_move:+.3f} = the wrong way by {abs(crack_x - crack_e):.3f} $/bbl ({abs(crack_x - crack_e) / sd0:.2f} entry-sd); z_frozen went {z0:+.2f} -> {Z[K1]:+.2f}")

# ================================================================================================ H. counterfactuals
H("H. COUNTERFACTUALS (same entry fills; exits priced at the slow tick's book; every decision uses only data up to that tick)")
side = ENT["side"]
t0_ = ENT["t0"]
hl_ent = ENT["hl"]
fees_entry = fd_e + fw_e
SLIP = pd_e - ENT_V["view"]["qa"]["ask"]


def exit_value(i, slip_dsl=0.0):
    """Close at tick i's best bid/ask (sell diesel at bid, buy WTI at ask) + 12 bps taker on both legs."""
    q = TICKS[i][1]["perps"]
    bd, aw = q["P:" + DSL]["bid"] - slip_dsl, q["P:" + WTI]["ask"]
    g = qd_e * (bd - pd_e) + qw_e * (pw_e - aw)
    fx = (qd_e * bd + qw_e * aw) * TAKER * 1e-4
    ok = q["P:" + DSL]["bs"] >= qd_e and q["P:" + WTI]["as"] >= qw_e
    return g, fx, g - fees_entry - fx, ok


print(f"entry fees {fees_entry:.4f}. Variant A = exit at the tick's best bid/ask (the real exit did exactly that: diesel 3.3096 = bid, WTI 0.8167 = ask).")
print(f"Variant B = A with diesel a further {SLIP:.4f} $/gal below the bid (the book-walk the diesel entry paid above its touch), a stress for thin diesel books.")
print("Order-book depth is not stored in the ledger, so 'covers qty' below only checks the top-of-book size against the position.\n")
print("P&L if the position were flattened at each tick (hindsight table; net of entry fees AND the exit fees):")
print("tick  time(Z)   | live fit | z_live  z_frozen | age(bars) | gross$   exit_fee$   NET A$    NET B$  | top covers qty?")
PATH = {}
for i in range(K0 + 1, NTK):
    g, fx, n_, ok = exit_value(i)
    n_b = exit_value(i, SLIP)[2]
    pr = ROWS[DSL][i]
    age = (TICKS[i][0] - t0_) / 1800.0
    PATH[i] = (g, fx, n_, n_b, ok, age)
    print(f"#{i:<4d} {F(TICKS[i][0], '%m-%d %H:%M')} |   {'Y' if pr['fit'] else 'N'}      | {fs(pr['z'], '%+.2f'):>6s}  {(pr['s'] - mu0) / sd0:+7.2f}  | {age:6.2f}    | {g:+8.2f}  {fx:8.2f}  {n_:+8.2f}  {n_b:+8.2f}  | {'yes' if ok else 'NO'}")


def run_cf(k_confirm, frozen="entry"):
    """Walk the ticks after entry applying the bot's rules in the bot's own order. A tick with no live fit uses the FROZEN fit
    (entry-time mu/sd, or the last valid fit's mu/sd if frozen='last') for take-profit and stop; the time stop is age > hold_hl x
    entry hl exactly as on_tick. 'fit lost' fires only after k_confirm consecutive fit-less ticks (k_confirm=0: never)."""
    miss = 0
    mu_f, sd_f = mu0, sd0
    for i in range(K0 + 1, NTK):
        pr = ROWS[DSL][i]
        if pr["view"] is None:
            continue
        age = (TICKS[i][0] - t0_) / 1800.0
        if pr["fit"]:
            miss = 0
            z = pr["z"]
            mu_f, sd_f = (pr["fit"]["mu"], pr["fit"]["sd"]) if frozen == "last" else (mu0, sd0)
            src = "live"
        else:
            miss += 1
            if frozen == "ignore_t" and pr["z_nt"] is not None:
                z, src = pr["z_nt"], "T5 waived"
            else:
                z = (pr["s"] - mu_f) / sd_f
                src = "frozen"
        reason = None
        if side * z > -bot.p.z_out:
            reason = "take profit"
        elif -side * z > bot.p.z_stop:
            reason = "stop z"
        elif age > bot.p.hold_hl * hl_ent:
            reason = "time stop"
        elif (not pr["fit"]) and k_confirm and miss >= k_confirm:
            reason = "fit lost (x%d)" % k_confirm
        if reason:
            return i, reason, z, src
    return None, None, None, None


def report(label, k_confirm, frozen="entry"):
    i, reason, z, src = run_cf(k_confirm, frozen)
    if i is None:
        i = NTK - 1
        mark = "NO EXIT before the last slow tick; position still open, marked at the touch %s" % F(TICKS[i][0], "%m-%d %H:%M")
    else:
        mark = "exit %s '%s' z(%s)=%+.2f" % (F(TICKS[i][0], "%m-%d %H:%M"), reason, src, z)
    g, fx, n_, n_b, ok, age = PATH[i]
    print(f"   {label}")
    print(f"        {mark}")
    print(f"        gross {g:+.2f}  fees entry {fees_entry:.2f} + exit {fx:.2f}  ->  NET A {n_:+.2f}   NET B {n_b:+.2f}   (A vs actual {n_ - ACCT['real']:+.2f})   top-of-book covers qty: {'yes' if ok else 'NO'}")
    return i, reason, n_, n_b


print(f"\nRules, as in on_tick: take profit z > -0.30 | stop z < -4.00 | time stop age > {bot.p.hold_hl:g} x entry hl ({hl_ent:.2f} bars) = {bot.p.hold_hl * hl_ent:.1f} bars = {bot.p.hold_hl * hl_ent / 2:.1f} h -> {F(t0_ + bot.p.hold_hl * hl_ent * 1800, '%m-%d %H:%M')}Z")
print("A fit-less tick uses the frozen entry-time mu0/sd0 for z.\n")
print("RESULTS")
print(f"   (3) ACTUAL: exit {F(TICKS[K1][0], '%m-%d %H:%M')} tag 'fit lost'   NET {ACCT['real']:+.2f}   (gross price P&L {gross_d + gross_w:+.2f}, fees {fees:.2f})")
R = {}
R[1] = report("(1) other rules only; entry-time fit frozen once the fit is lost (never exit on 'fit lost')", 0, "entry")
R["1b"] = report("(1b) same, freezing the LAST VALID fit instead of the entry fit", 0, "last")
R[2] = report("(2) as (1) but 'fit lost' exits only after 2 consecutive fit-less ticks", 2, "entry")
R["2b"] = report("(2b) as (2), freezing the last valid fit", 2, "last")
R["X"] = report("(X, extra, not asked) waive ONLY the t-stat test at fit-less ticks (live OLS mu/sd), exit on the other rules, never on 'fit lost'", 0, "ignore_t")
R["2c"] = report("(2c) as (2) with 3 consecutive fit-less ticks", 3, "entry")

# ================================================================================================ I. entry-eligibility during the hold
H("I. CONTEXT: base rate of a valid fit, and would the bot have been ALLOWED to enter at the ticks where |z| >= 1.5?")
for prod in (DSL, RBOB):
    el = [r for r in ROWS[prod] if r["nb"] >= bot.p.min_bars and r["view"] is not None]
    print(f"{prod}: valid fit at {sum(1 for r in el if r['fit'])} of {len(el)} ticks with >= 96 joint bars ({sum(1 for r in el if r['fit']) / len(el) * 100:.0f}%)")
print("Ticks with |z| >= 1.5 inside the hold (gate: |z|>=2, <4, hl in [4,240] bars, gain_bps >= 1.1 x (ca+cb)):")
for i in range(K0, K1 + 1):
    for prod in (DSL, RBOB):
        r = ROWS[prod][i]
        if not r["fit"] or abs(r["z"]) < 1.5:
            continue
        z = r["z"]
        gain = (1.0 - bot.p.z_out / abs(z)) * abs(r["s"] - r["fit"]["mu"]) / r["leg"] * 1e4
        need = bot.p.margin * (r["ca"] + r["cb"])
        okk = bot.p.z_in <= abs(z) < bot.p.z_stop and bot.p.hl_min <= r["fit"]["hl"] <= bot.p.hl_max and gain >= need
        print(f"   #{i} {F(TICKS[i][0], '%H:%M')} {prod[2:6]:5s} z {z:+.2f} hl {r['fit']['hl']:.1f} gain {gain:.1f} bps vs need {need:.1f} bps -> {'entry-eligible' if okk else 'not eligible'}")

TAPE = json.load(open(ROOT + "/data/meta/perp_tape.json"))
td, tw = TAPE[DSL][-1], TAPE[WTI][-1]
print(f"\nBeyond the last slow tick: last 2-min tape row {F(td[0], '%m-%d %H:%M')}Z (not a bot tick): diesel mid {(td[1] + td[2]) / 2:.4f}, WTI mid {(tw[1] + tw[2]) / 2:.4f} -> crack "
      f"{GAL * (td[1] + td[2]) / 2 - (tw[1] + tw[2]) / 2 / 0.01:.3f} $/bbl (entry {crack_e:.3f}, exit {crack_x:.3f}); frozen-entry z {(GAL * (td[1] + td[2]) / 2 - (tw[1] + tw[2]) / 2 / 0.01 - mu0) / sd0:+.2f}")

H("J. LIMITS / INPUTS NOT AVAILABLE")
print("- Order-book depth (lv) is not stored in data/snaps; exit prices are the best bid/ask per tick (flagged where its size < position).")
print("- Funding: the ledger shows 0.0 on both legs for the 13:00Z (8 AM ET) instant; counterfactual holds add no funding instant before the last slow tick (next 21:00Z).")
print("- The counterfactual horizon ends at the last slow tick in the ledger (%s). Anything after is unknown." % F(TICKS[-1][0], "%m-%d %H:%M"))
print("- No Kalshi account or market tools were called; all inputs are the synced ledger files named in the docstring.")
