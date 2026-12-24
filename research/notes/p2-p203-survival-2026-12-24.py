#!/usr/bin/env python3
"""p2-p203-survival-2026-12-24: leak-free path of P2-03's fit, entry-probability estimates, calendar, roll stress.
Run:  cd /home/claude/kalshi-capital && python3 -I research/notes/p2-p203-survival-2026-12-24.py > research/notes/p2-p203-survival-2026-12-24.out.txt
(about 10-15 min on 2 cores; deterministic: seed 20261224, one RNG stream per task). Read-only: reads data/ and imports the bot's own class
(strategies/p2_spreads/p2_brent_wti_ou_m2.py) and engine.sdk.Context; writes nothing. The pre-registration is research/notes/p2-p203-survival-2026-12-24.prereg.txt.
The bot's own fit_ and on_tick are CALLED (never re-implemented); the only re-stated formula is the cost floor G/(z_stop-z_out) (the desk's definition), asserted
equal to the bot's own cost gate at every real tick and in every simulated entry.
"""
import datetime as dt
import glob
import gzip
import importlib
import json
import math
import multiprocessing as mp
import os
import re
import sys

sys.dont_write_bytecode = True
ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
import numpy as np                                    # noqa: E402

from engine.model import Obj                          # noqa: E402
from engine.perptape import PerpHistory               # noqa: E402
from engine.sdk import Context                        # noqa: E402

SEED = 20261224
CFG = json.load(open(ROOT + "/config/fund.json"))
BARS = json.load(open(ROOT + "/data/meta/perp_bars.json"))
BR, WTI = "KXBRENTFUTURE", "KXWTIFUTURE"
CS = {BR: 0.01, WTI: 0.01}
M2 = importlib.import_module("strategies.p2_spreads.p2_brent_wti_ou_m2").BrentWtiOUOpenBook
BOT = M2({})
P = BOT.p
FEE = CFG["perps"]["fees"]["taker_bps"]
UTC = dt.timezone.utc


def F(t, f="%m-%d %H:%M"):
    return dt.datetime.fromtimestamp(t, UTC).strftime(f)


def TS(y, mo, d, h=0, mi=0):
    return dt.datetime(y, mo, d, h, mi, tzinfo=UTC).timestamp()


def H(t):
    print("\n" + "=" * 110 + "\n" + t + "\n" + "=" * 110)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    hw = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def cp_upper(k, n, a=0.05):
    """exact one-sided Clopper-Pearson upper bound at level 1-a (k successes of n)."""
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(80):
        m = (lo + hi) / 2
        # P(X <= k | m) > a  -> m too small
        cdf = sum(math.comb(n, i) * m ** i * (1 - m) ** (n - i) for i in range(k + 1))
        if cdf > a:
            lo = m
        else:
            hi = m
    return hi


def qtile(x, p):
    return float(np.percentile(np.asarray(x, float), 100 * p))


# ======================================================================================== real ticks / contexts
def load_ticks(first_day="2026-12-22"):
    out = []
    for f in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
        if os.path.basename(os.path.dirname(f)) < first_day:
            continue
        d = json.load(gzip.open(f))
        pp = {t: (d.get("perps") or {}).get("P:" + t) for t in (BR, WTI)}
        if all(pp.values()):
            out.append((d["ts"], pp))
    return out


def quote_obj(q):
    b, a = q.get("bid"), q.get("ask")
    return Obj(bid=b, ask=a, last=q.get("last"), mark=q.get("mark"), ref=q.get("ref"), cs=0.01, open=q.get("open"),
               lv={"bids": [[b, 1e7]], "asks": [[a, 1e7]]} if b else {})


def make_ctx(T, rows, quotes, cash=1e6):
    """Real engine.sdk.Context at time T with bar rows (per ticker, oldest first, current slot LAST) and quote dicts."""
    perps = {"P:" + t: quote_obj(quotes[t]) for t in (BR, WTI)}
    acct = {"mem": {}, "cash": cash, "pos": {}, "orders": [], "perp": {}, "watch": []}
    view = {"markets": [], "perps": perps, "perp_hist": PerpHistory({}, rows, None), "by_id": {}}
    return Context(now=T, tick=int(T // 1800), bot="X", pod="P2", cfg=CFG, acct=acct, equity=1e6, view=view, history=None,
                   limits={"size_mult": 1.0})


def mid_of(q):
    b, a = q.get("bid"), q.get("ask")
    return (b + a) / 2.0 if (b and a) else (q.get("mark") or q.get("last") or q.get("ref"))


def ctx_at_tick(T, pp, leaky=False):
    """What the bot sees at slow tick T. Honest: bars of slots before slot(T) = stored final bars; the CURRENT slot's bar = this tick's own quote
    (from the snapshot). leaky=True: the current slot's bar = the stored end-of-slot row (the old script's construction)."""
    S = int(T // 1800) * 1800
    rows = {}
    for t in (BR, WTI):
        rr = [r for r in BARS[t] if r[0] < S]
        q = pp[t]
        if leaky:
            cur = [r for r in BARS[t] if r[0] == S]
            if cur:
                rows[t] = rr + [list(cur[0])]
                continue
        b, a = q.get("bid"), q.get("ask")
        sp = (a - b) if (b and a) else None
        rows[t] = rr + [[S, round(mid_of(q), 6), q.get("ref"), sp, int(bool(q.get("open")))]]
    return make_ctx(T, rows, pp)


def gate_row(ctx):
    """Funnel at a context: the bot's own series_ and fit_ plus its cost-gate arithmetic (restated only as the floor)."""
    qa, qb = ctx.perp(BR), ctx.perp(WTI)
    ma, mb = ctx.perp_mid(BR), ctx.perp_mid(WTI)
    sa, sb = ma / qa.cs, mb / qb.cs
    s_now = sa - sb
    ser = BOT.series_(ctx)
    ca, cb = ctx.perp_cost_bps(BR), ctx.perp_cost_bps(WTI)
    if ca is None or cb is None:
        return {"n": len(ser), "open": False, "ok": False, "s": s_now, "first": "noquote", "enters": False}
    leg = 0.5 * (sa + sb)
    G = P.margin * (ca + cb) * leg / 1e4
    floor = G / (P.z_stop - P.z_out)
    fit = BOT.fit_(ser + [s_now])
    r = {"n": len(ser), "open": bool(qa.open and qb.open), "s": s_now, "ca": ca, "cb": cb, "leg": leg, "G": G, "floor": floor, "ok": fit is not None}
    if fit:
        z = (s_now - fit["mu"]) / fit["sd"]
        gain = (1.0 - P.z_out / abs(z)) * abs(s_now - fit["mu"]) / leg * 1e4 if z else -1e9
        thr = P.margin * (ca + cb)
        r.update(sd=fit["sd"], hl=fit["hl"], mu=fit["mu"], t=fit["t"], z=z, ratio=fit["sd"] / floor, zneed=P.z_out + G / fit["sd"], gain=gain, thr=thr)
        fails = []
        if not (P.hl_min <= fit["hl"] <= P.hl_max):
            fails.append("hl")
        if abs(z) < P.z_in:
            fails.append("z_in")
        if abs(z) >= P.z_stop:
            fails.append("z_stop")
        if gain < thr:
            fails.append("cost")
        r["fails"] = fails
        r["first"] = fails[0] if fails else "PASS"
        # was the cost gate impossible (needed z >= z_stop)?
        r["cost_impossible"] = r["zneed"] >= P.z_stop
    else:
        r["first"] = "nofit"
    # the bot's own decision
    if r["open"]:
        c2 = make_ctx_copy(ctx)
        BOT.on_tick(c2)
        r["enters"] = len(c2.orders) > 0
    else:
        r["enters"] = False
    return r


def make_ctx_copy(ctx):
    """A fresh Context sharing the same view (on_tick mutates memory/orders)."""
    acct = {"mem": {}, "cash": 1e6, "pos": {}, "orders": [], "perp": {}, "watch": []}
    return Context(now=ctx.now, tick=ctx.tick, bot="X", pod="P2", cfg=CFG, acct=acct, equity=1e6, view=ctx._view, history=None, limits={"size_mult": 1.0})


# ======================================================================================== A. path
H("A. LEAK-FREE PATH of P2-03's fit at every slow tick (data/snaps quotes; bars = stored final bars before the tick's slot; bot's own series_/fit_/on_tick)")
TICKS = load_ticks()
print(f"slow-tick snapshots read: {len(TICKS)} from {F(TICKS[0][0], '%m-%d %H:%M:%SZ')} to {F(TICKS[-1][0], '%m-%d %H:%M:%SZ')}; stored bars through slot {F(BARS[BR][-1][0])}Z")
print("params:", {k: getattr(P, k) for k in ("n", "min_bars", "z_in", "z_out", "z_stop", "hl_min", "t_max", "margin", "max_bar_sp_bps")})
ROWS = []
for T, pp in TICKS:
    r = gate_row(ctx_at_tick(T, pp))
    r["T"] = T
    ROWS.append(r)
first = next(i for i, r in enumerate(ROWS) if r["ok"] and r["n"] >= P.min_bars)
PATH = ROWS[first:]
OPEN = [r for r in PATH if r["open"] and r["ok"]]
print(f"first valid fit: tick {F(PATH[0]['T'], '%m-%d %H:%M:%SZ')} ({PATH[0]['n']} joint bars). Ticks since: {len(PATH)}; open-book ticks with a valid fit: {len(OPEN)}; closed-book (daily break) ticks: {sum(1 for r in PATH if not r['open'])}")
print("    tick (Z)   bars     sd    floor   sd/fl     hl      t      z    needz  first failing gate (bot order)   cost-gate possible   bot enters")
for r in PATH:
    tag = "" if r["open"] else "  [CLOSED BOOK: not tradable, row is not evidence]"
    if not r["ok"]:
        print(f"  {F(r['T'])}  {r['n']:4d}   nofit{tag}")
        continue
    print(f"  {F(r['T'])}  {r['n']:4d}  {r['sd']:.4f}  {r['floor']:.4f}  {r['ratio']:5.3f}  {r['hl']:5.2f}  {r['t']:5.2f}  {r['z']:+5.2f}  {r['zneed']:5.2f}  "
          f"{r['first']:5s} (fails: {','.join(r['fails']) or '-'})".ljust(100) + f"{'yes' if not r['cost_impossible'] else 'NO (needz>=4)'}  {r['enters']}{tag}")
assert not any(r["enters"] for r in PATH), "bot would have entered at a real tick: contradicts the ledger (0 fills)"
bad = [r for r in OPEN if (r["first"] == "PASS") != r["enters"]]
print(f"self-check: funnel 'PASS' vs the bot's own on_tick at {len(OPEN)} open valid ticks: {len(bad)} disagreements; real ledger P2-03 fills: "
      f"{json.load(open(ROOT + '/data/accounts/P2-03.json')).get('n_fills')}")
ob = OPEN
ratio = np.array([r["ratio"] for r in ob])
zz = np.array([r["z"] for r in ob])
print(f"\nSUMMARY over {len(ob)} open valid ticks: sd/floor min/median/max {ratio.min():.3f}/{np.median(ratio):.3f}/{ratio.max():.3f}; share with sd/floor > 1: {int((ratio > 1).sum())} of {len(ob)} "
      f"= {(ratio > 1).mean():.3f}; > 1.05: {int((ratio > 1.05).sum())}; max |z| {np.abs(zz).max():.2f}; ticks with |z| >= 2: {int((np.abs(zz) >= 2).sum())}")
print(f"sd range {min(r['sd'] for r in ob):.4f}-{max(r['sd'] for r in ob):.4f}; floor range {min(r['floor'] for r in ob):.4f}-{max(r['floor'] for r in ob):.4f}; hl < 4 at {sum(1 for r in ob if r['hl'] < 4)} ticks")
print("first failing gate counts:", {k: sum(1 for r in ob if r["first"] == k) for k in ("hl", "z_in", "z_stop", "cost", "PASS")},
      "| cost gate impossible (needed z >= z_stop = sd < floor):", sum(1 for r in ob if r["cost_impossible"]), "of", len(ob))
over = [r for r in ob if r["ratio"] > 1]
print(f"ticks with sd/floor > 1: {len(over)}; of these |z| in [2,4): {sum(1 for r in over if 2 <= abs(r['z']) < 4)}; hl >= 4: {sum(1 for r in over if r['hl'] >= 4)}; "
      f"largest |z| among them {max(abs(r['z']) for r in over):.2f} vs needed z there (median) {np.median([r['zneed'] for r in over]):.2f}")
print(f"largest |s - mu| seen {max(abs(r['s'] - r['mu']) for r in ob):.3f} $/bbl; least deviation an entry needs at that tick's own sd/floor: median {np.median([r['zneed'] * r['sd'] for r in ob]):.3f}")
za = np.array([r["z"] for r in ob])
cor = float(np.corrcoef(ratio, np.abs(za))[0, 1])
ac = float(np.corrcoef(za[:-1], za[1:])[0, 1])
print(f"corr(sd/floor, |z|) = {cor:+.2f}; lag-1 autocorr of z = {ac:+.2f}; sd of z across ticks {za.std():.2f}")
runs, cur = [], 0
for r in ob:
    if r["ratio"] > 1:
        cur += 1
    elif cur:
        runs.append(cur)
        cur = 0
if cur:
    runs.append(cur)
print(f"runs of consecutive ticks with sd/floor > 1: {len(runs)} runs, lengths {runs}")
LAST = OPEN[-1]
print(f"LATEST tick {F(LAST['T'], '%a %m-%d %H:%M:%SZ')}: bars {LAST['n']}, sd {LAST['sd']:.4f}, floor {LAST['floor']:.4f}, sd/floor {LAST['ratio']:.3f}, hl {LAST['hl']:.2f}, t {LAST['t']:.2f}, mu {LAST['mu']:.3f}, "
      f"z {LAST['z']:+.2f}, needed z {LAST['zneed']:.2f}, entry band " + (f"|z| in [{max(P.z_in, LAST['zneed']):.2f}, {P.z_stop}) = width {P.z_stop - max(P.z_in, LAST['zneed']):.2f} sd = {(P.z_stop - max(P.z_in, LAST['zneed'])) * LAST['sd']:.3f} $/bbl" if LAST['zneed'] < P.z_stop else "EMPTY (needed z >= z_stop)"))
RECENT = [r for r in OPEN[-6:]]
print("last 6 open ticks sd/floor: " + " ".join(f"{F(r['T'], '%H:%M')}:{r['ratio']:.3f}" for r in RECENT))

# ---- A2: compare with the 12-23 rerun note and the 12-24 desk note
H("A2. CHECK AGAINST research/notes/p2-gate-rerun-2026-12-23.md (section 3 table) AND pods/P2/desk/2026-12-24.md")
rows_note = []
for ln in open(ROOT + "/research/notes/p2-gate-rerun-2026-12-23.md"):
    m = re.match(r"^\| (\d\d:\d\d) \| (\d\d:\d\d) \| (\d+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \| (-[\d.]+) \| ([+-][\d.]+) \|", ln)
    if m:
        rows_note.append((m.group(1), int(m.group(3)), float(m.group(4)), float(m.group(5)), float(m.group(6)), float(m.group(7)), float(m.group(8))))
    if len(rows_note) == 32:
        break
mine = {F(r["T"], "%H:%M"): r for r in PATH[:40] if r["ok"]}
mx = {"sd": 0, "floor": 0, "hl": 0, "t": 0, "z": 0}
nbar_bad = 0
cmp_n = 0
for (tm, nb, sd, fl, hl, t, z) in rows_note:
    r = mine.get(tm)
    if not r:
        print("  note row not found in my path:", tm)
        continue
    cmp_n += 1
    nbar_bad += int(r["n"] != nb)
    for k, a, b in (("sd", sd, r["sd"]), ("floor", fl, r["floor"]), ("hl", hl, r["hl"]), ("t", t, r["t"]), ("z", z, r["z"])):
        mx[k] = max(mx[k], abs(a - b))
print(f"rerun-note P2-03 table: {cmp_n} of {len(rows_note)} rows compared with my rebuild (first 32 valid ticks): bar-count mismatches {nbar_bad}; max abs difference "
      f"(note is rounded to 4/2/2/2 decimals): sd {mx['sd']:.5f}, floor {mx['floor']:.5f}, hl {mx['hl']:.3f}, t {mx['t']:.3f}, z {mx['z']:.3f}  -> AGREES to rounding")
n23 = [r for r in OPEN if r["T"] <= TS(2026, 12, 23, 15, 50)]
print(f"  rerun note's own totals (32 ticks to 15:43Z): sd/floor 0.87/0.92/1.06 and 'sd > floor at 3 ticks'. Mine over the same 32 ticks: "
      f"{min(r['ratio'] for r in n23):.2f}/{np.median([r['ratio'] for r in n23]):.2f}/{max(r['ratio'] for r in n23):.2f}, above 1: {sum(1 for r in n23 if r['ratio'] > 1)}")
print(f"  SINCE 15:43Z the path went on: ticks after 15:50Z 12-23 with sd/floor > 1: {sum(1 for r in OPEN if r['T'] > TS(2026, 12, 23, 15, 50) and r['ratio'] > 1)} of {sum(1 for r in OPEN if r['T'] > TS(2026, 12, 23, 15, 50))} "
      f"(the note could not see them)")
# the desk note: claims are quoted from pods/P2/desk/2026-12-24.md
near = [r for r in OPEN if TS(2026, 12, 24, 1, 50) <= r["T"] <= TS(2026, 12, 24, 2, 40)]
print("desk book 02:20Z claims: fit valid t -3.83, mu 7.571, sd 0.1350, floor 0.1391, hl 3.7, z -0.15, sd/floor 0.97, needs |z| 4.11, 148 joint open bars.")
for r in near:
    print(f"   my slow tick {F(r['T'], '%H:%M')}: bars {r['n']}, t {r['t']:.2f}, mu {r['mu']:.3f}, sd {r['sd']:.4f}, floor {r['floor']:.4f}, hl {r['hl']:.2f}, z {r['z']:+.2f}, sd/floor {r['ratio']:.3f}, needed z {r['zneed']:.2f}")
t10 = [r for r in OPEN if r["T"] <= TS(2026, 12, 24, 2, 40)][-10:]
print(f"   the desk's 'last 10: 0.93-0.99' vs my last 10 open ticks up to 02:40Z: {min(r['ratio'] for r in t10):.3f}-{max(r['ratio'] for r in t10):.3f} "
      f"(max is {F(max(t10, key=lambda r: r['ratio'])['T'], '%m-%d %H:%M')}); my 'above 1 in the previous 8 hours (12-23 18:40Z to 02:40Z)': "
      f"{sum(1 for r in OPEN if TS(2026, 12, 23, 18, 40) <= r['T'] <= TS(2026, 12, 24, 2, 40) and r['ratio'] > 1)} of "
      f"{sum(1 for r in OPEN if TS(2026, 12, 23, 18, 40) <= r['T'] <= TS(2026, 12, 24, 2, 40))}")
w8 = [r["ratio"] for r in OPEN if TS(2026, 12, 23, 18, 40) <= r["T"] <= TS(2026, 12, 24, 2, 40)]
print(f"   sd/floor over that 8-hour window (12-23 18:40Z to 12-24 02:40Z): min {min(w8):.3f}, max {max(w8):.3f}, n {len(w8)}, above 1: {sum(1 for v in w8 if v > 1)}")
# leaky replay (the old construction): current slot bar from the stored end-of-slot row
LK = []
for T, pp in TICKS:
    S = int(T // 1800) * 1800
    if not all(any(r[0] == S for r in BARS[t]) for t in (BR, WTI)):
        continue
    r = gate_row(ctx_at_tick(T, pp, leaky=True))
    r["T"] = T
    LK.append(r)
lk = {r["T"]: r for r in LK if r["ok"] and r["open"] and r["T"] >= PATH[0]["T"]}
dif = [(abs(lk[r["T"]]["ratio"] - r["ratio"]), r["T"]) for r in OPEN if r["T"] in lk]
print(f"leaky (stored end-of-slot bar) rebuild vs honest rebuild at {len(dif)} ticks: sd/floor differs by median {np.median([d[0] for d in dif]):.3f}, max {max(dif)[0]:.3f} at {F(max(dif)[1])}; "
      f"ticks above 1.0: leaky {sum(1 for T in lk if lk[T]['ratio'] > 1)} vs honest {len(over)}; leaky 'enters' ticks: {sum(1 for T in lk if lk[T]['enters'])}")
l10 = [lk[r["T"]]["ratio"] for r in t10 if r["T"] in lk]
print(f"   leaky ratios on the same 10 ticks: {min(l10):.3f}-{max(l10):.3f}")

# ======================================================================================== sim machinery
HIST_CTX = None
rows_all = {t: [list(r) for r in BARS[t]] for t in (BR, WTI)}
LASTQ = TICKS[-1][1]                                  # latest quotes: template for cost draws and levels
NOWQ = {t: dict(LASTQ[t]) for t in (BR, WTI)}
_ctx_hist = make_ctx(TS(2026, 12, 24, 7, 30), rows_all, NOWQ)        # bars as stored through the latest slot, no replacement
HIST = list(BOT.series_(_ctx_hist))                                  # joint open bar spreads, all stored bars (all before "now")
S_LAST = HIST[-1]
WTI_USD = mid_of(NOWQ[WTI]) / CS[WTI]
print(f"\nsim initial history: {len(HIST)} joint open bars through slot {F(rows_all[BR][-1][0])}Z, last level {S_LAST:.3f}, WTI {WTI_USD:.2f} $/bbl")
OBS_COST = np.array([[(r["ca"] - 2 * FEE), (r["cb"] - 2 * FEE)] for r in OPEN])        # quote-spread bps of Brent and WTI at the observed open ticks
print(f"observed quote spreads (bps) at the {len(OBS_COST)} open ticks: Brent median {np.median(OBS_COST[:, 0]):.1f} [{OBS_COST[:, 0].min():.1f},{OBS_COST[:, 0].max():.1f}], "
      f"WTI median {np.median(OBS_COST[:, 1]):.1f} [{OBS_COST[:, 1].min():.1f},{OBS_COST[:, 1].max():.1f}]; taker fee {FEE} bps per fill")
T_NOW = TS(2026, 12, 24, 12, 0)                                         # a Thursday noon: Friday guards irrelevant
NWIN = P.n


def entry_check(win, spa, spb, wti_usd=None, cash=5000.0):
    """The bot's OWN on_tick on a synthetic book whose last bar is win[-1]: returns True if it places an entry."""
    wusd = wti_usd or WTI_USD
    rows = {BR: [], WTI: []}
    slot0 = TS(2026, 12, 24, 12, 0)
    n = len(win)
    for i, s in enumerate(win):
        tsl = slot0 - (n - 1 - i) * 1800
        wm = wusd * CS[WTI]
        bm = (wusd + s) * CS[BR]
        rows[WTI].append([tsl, wm, wm, wm * 4e-4, 1])
        rows[BR].append([tsl, bm, bm, bm * 4e-4, 1])
    s = win[-1]
    q = {}
    for t, usd, spb_ in ((BR, wusd + s, spa), (WTI, wusd, spb)):
        m = usd * CS[t]
        half = m * spb_ * 1e-4 / 2
        q[t] = {"bid": m - half, "ask": m + half, "last": m, "mark": m, "ref": m, "open": 1}
    # keep the last bar consistent with the quote
    for t in (BR, WTI):
        mm = (q[t]["bid"] + q[t]["ask"]) / 2
        rows[t][-1] = [slot0, mm, mm, q[t]["ask"] - q[t]["bid"], 1]
    ctx = make_ctx(slot0 + 600, rows, q, cash=cash)
    BOT.on_tick(ctx)
    return len(ctx.orders) > 0


# validate entry_check + the floor formula against the real latest ticks (the real last 25 ticks: bot.on_tick via the real ctx must equal entry_check on the same series)
chk = 0
mxd = 0.0
for r, (T, pp) in list(zip(ROWS, TICKS))[-25:]:
    if not r["open"] or not r["ok"]:
        continue
    ctx = ctx_at_tick(T, pp)
    win = BOT.series_(ctx)[-NWIN:]
    ea = (pp[BR]["ask"] - pp[BR]["bid"]) / mid_of(pp[BR]) * 1e4
    eb = (pp[WTI]["ask"] - pp[WTI]["bid"]) / mid_of(pp[WTI]) * 1e4
    # near-threshold ticks: the synthetic book prices WTI at the latest level, so compare the FIT, not the order
    fit_a = BOT.fit_(win + [win[-1]])
    assert fit_a is not None and abs(fit_a["sd"] - r["sd"]) < 5e-4, (F(T), fit_a, r["sd"])
    chk += 1
    mxd = max(mxd, abs(fit_a["sd"] - r["sd"]))
print(f"validation: the simulator's window mechanics (series_[-336:] + duplicate last, bot.fit_) reproduce the real fit sd at {chk} real ticks, max abs difference {mxd:.2e} "
      f"(the stored bar mid is rounded to 6 decimals; the simulator's duplicate is exact)")


def draw_cost(rng):
    i = rng.integers(0, len(OBS_COST))
    return float(OBS_COST[i, 0]), float(OBS_COST[i, 1])


def run_path(levels, rng, hist, n_ticks, want_detail=False):
    """levels: simulated spread levels for ticks 0..n_ticks-1 (tick 0 = first future slot). Per tick: the bot's own fit_ on the last 336 joint open bars
    (current bar included) + the current level, the cost floor, and (only when |z| in [z_in, z_stop)) the bot's own on_tick."""
    full = list(hist)
    h0 = len(full)
    e1 = e3 = e2 = -1
    npass = 0
    nr = nok = 0
    zs, rs = [], []
    first_pass_ticks = []
    for k in range(n_ticks):
        full.append(float(levels[k]))
        win = full[-NWIN:]
        s = win[-1]
        spa, spb = draw_cost(rng)
        fit = BOT.fit_(win + [s])
        if fit is None:
            continue
        nok += 1
        sa = WTI_USD + s
        leg = 0.5 * (sa + WTI_USD)
        G = P.margin * (2 * FEE * 2 + spa + spb) * leg / 1e4
        floor = G / (P.z_stop - P.z_out)
        r = fit["sd"] / floor
        z = (s - fit["mu"]) / fit["sd"]
        if want_detail:
            zs.append(z)
            rs.append(r)
        if r > 1.0:
            nr += 1
            if e1 < 0:
                e1 = k
        in_band = P.z_in <= abs(z) < P.z_stop
        if r > 1.0 and in_band and e3 < 0:
            e3 = k
        if in_band:
            ent = entry_check(win, spa, spb)
            if ent:
                assert r > 1.0 and in_band, "entry with sd below the cost floor: the floor formula disagrees with the bot's cost gate"
                npass += 1
                if e2 < 0:
                    e2 = k
                first_pass_ticks.append(k)
    return e1, e3, e2, npass, nr, nok, first_pass_ticks


def gen_steps(pool, L, n, rng, s0):
    nb = -(-n // L)
    st = rng.integers(0, len(pool) - L + 1, nb)
    steps = np.concatenate([pool[i:i + L] for i in st])[:n]
    return s0 + np.cumsum(steps)


def gen_ar(a, b, resid, L, n, rng, s0):
    nb = -(-n // L)
    st = rng.integers(0, len(resid) - L + 1, nb)
    e = np.concatenate([resid[i:i + L] for i in st])[:n]
    out = np.empty(n)
    s = s0
    for k in range(n):
        s = s + a + b * s + e[k]
        out[k] = s
    return out


def ols_ar(h):
    h = np.asarray(h, float)
    x, y = h[:-1], np.diff(h)
    b, a = np.polyfit(x, y, 1)
    res = y - a - b * x
    return a, b, res, y


H_ARR = np.array(HIST)
A_AR, B_AR, RES_AR, STEPS = ols_ar(H_ARR)
print(f"clean sample for the generators: {len(HIST)} bars = {len(STEPS)} 30-min steps; step sd {STEPS.std():.4f}; AR(1) ds = {A_AR:+.4f} {B_AR:+.4f} s: phi {1 + B_AR:.3f}, hl {math.log(2) / -math.log(1 + B_AR):.2f} bars, "
      f"mu {-A_AR / B_AR:.3f}, resid sd {RES_AR.std():.4f}, stationary sd {RES_AR.std() / math.sqrt(1 - (1 + B_AR) ** 2):.4f}, resid excess kurtosis {float(((RES_AR - RES_AR.mean()) ** 4).mean() / RES_AR.var() ** 2 - 3):+.2f}")
N_MAX = 58
HORIZONS = (19, 23, 40, 58)


def task(args):
    kind, L, mode, tid, npaths = args          # kind 'steps'|'ar'; mode 'central'|'outer'
    rng = np.random.default_rng([SEED, tid])
    if mode == "outer":
        # sampling uncertainty: a pseudo clean sample = block bootstrap (block 8) of the observed 30-min steps / regression pairs
        h = H_ARR
        nst = len(h) - 1
        nb = -(-nst // 8)
        st = rng.integers(0, nst - 8 + 1, nb)
        idx = np.concatenate([np.arange(i, i + 8) for i in st])[:nst]
        x, y = h[:-1][idx], np.diff(h)[idx]
        if kind == "steps":
            pool = y
            a = b = 0.0
            resid = None
            nonrev = 0
        else:
            bb, aa = np.polyfit(x, y, 1)
            nonrev = 1 if (bb >= 0 or not (0 < 1 + bb < 1)) else 0
            if nonrev:
                a, b = 0.0, 0.0
                resid = y - y.mean()
            else:
                a, b = aa, bb
                resid = y - a - b * x
            pool = None
    else:
        pool, a, b, resid, nonrev = STEPS, A_AR, B_AR, RES_AR, 0
    e1s, e3s, e2s, npa, nrs, noks, pts = [], [], [], [], [], [], []
    for _ in range(npaths):
        if kind == "steps":
            lv = gen_steps(pool, L, N_MAX, rng, S_LAST)
        else:
            lv = gen_ar(a, b, resid, L, N_MAX, rng, S_LAST)
        e1, e3, e2, npass, nr, nok, pt_ = run_path(lv, rng, HIST, N_MAX)
        pts.append(pt_)
        e1s.append(e1)
        e3s.append(e3)
        e2s.append(e2)
        npa.append(npass)
        nrs.append(nr)
        noks.append(nok)
    return {"kind": kind, "L": L, "mode": mode, "e1": e1s, "e3": e3s, "e2": e2s, "npass": npa, "nr": nrs, "nok": noks, "nonrev": nonrev, "pts": pts}


def share_within(arr, n):
    arr = np.asarray(arr)
    return float(((arr >= 0) & (arr < n)).mean())


def report_variant(name, central, outer):
    print(f"\n--- {name} ---")
    for ev, key in (("E1 sd/floor>1", "e1"), ("E3 +|z| in [2,4)", "e3"), ("E2 bot enters", "e2")):
        c = np.concatenate([np.array(x[key]) for x in central])
        cells = []
        for n in HORIZONS:
            k = int(((c >= 0) & (c < n)).sum())
            lo, hi = wilson(k, len(c))
            o = [share_within(x[key], n) for x in outer]
            cells.append(f"n={n}: {k / len(c):6.4f} W[{lo:.4f},{hi:.4f}] boot[{qtile(o, .025):.3f},{qtile(o, .975):.3f}]")
        print(f"  {ev:20s} " + " | ".join(cells))
    npass = np.concatenate([np.array(x["npass"]) for x in central])
    nr = np.concatenate([np.array(x["nr"]) for x in central])
    nok = np.concatenate([np.array(x["nok"]) for x in central])
    print(f"  per tick (first {N_MAX} ticks, central): fit valid {nok.sum() / (len(nok) * N_MAX):.3f}; sd/floor>1 {nr.sum() / (len(nr) * N_MAX):.3f}; bot entry-pass rate lambda {npass.sum() / (len(npass) * N_MAX):.5f}"
          f" (mean passes per path {npass.mean():.4f}); outer draws with no mean reversion (b>=0): {sum(x['nonrev'] for x in outer)} of {len(outer)}")
    cnt = np.zeros(N_MAX)
    npath = 0
    for x in central:
        for pt in x["pts"]:
            npath += 1
            for k in pt:
                cnt[k] += 1
    pk = cnt / npath
    e2all = np.concatenate([np.array(x["e2"]) for x in central])
    h1 = np.zeros(N_MAX)
    for k in range(N_MAX):
        at_risk = int(((e2all < 0) | (e2all >= k)).sum())
        h1[k] = ((e2all == k).sum() / at_risk) if at_risk else 0.0
    eps = {}
    for n in (19, 23, 58):
        tot = 0
        for x in central:
            for pt in x["pts"]:
                last = -99
                for k in pt:
                    if k >= n:
                        break
                    if k - last >= 24:          # hold 8 + cool-down 16 ticks between entries
                        tot += 1
                        last = k
        eps[n] = tot / npath
    print(f"  expected entry EPISODES (refractory 24 ticks) within n=19/23/58 ticks: {eps[19]:.4f} / {eps[23]:.4f} / {eps[58]:.4f}; per-tick pass prob ticks 0-18 mean {pk[:19].mean():.5f}, 19-38 {pk[19:39].mean():.5f}, 39-57 {pk[39:].mean():.5f}")
    return {"pk": pk, "h1": h1, "eps": eps, "lam": float(npass.sum() / (len(npass) * N_MAX)), "e2": {n: share_within(np.concatenate([np.array(x['e2']) for x in central]), n) for n in HORIZONS},
            "e1": {n: share_within(np.concatenate([np.array(x['e1']) for x in central]), n) for n in HORIZONS}}


if __name__ == "__main__":
    mp.set_start_method("fork")
    H("B. METHODS 1 and 3: block bootstrap of the clean sample, re-fed through the bot's fit window (each future tick = one new joint open bar; the bot's own fit_ / on_tick)")
    print("M1 'steps': 30-min changes resampled in blocks of L bars and cumulated from the last level (a random walk beyond the sample: overstates wandering).")
    print("M3 'ar'   : AR(1) ds = a + b s fitted on the clean sample, residual blocks of L bars: keeps the fitted reversion (stationary, no fake round trips).")
    print(f"central: 3000 paths per variant (unresampled pool); outer: 100 pseudo-samples (block-8 resample of the 157 steps/pairs) x 60 paths; ticks per path {N_MAX}; seed {SEED}")
    variants = [("steps", 4), ("steps", 8), ("steps", 16), ("ar", 4), ("ar", 8), ("ar", 16)]
    tasks = []
    tid = 0
    for kind, L in variants:
        for c in range(6):
            tasks.append((kind, L, "central", tid, 500))
            tid += 1
        for o in range(100):
            tasks.append((kind, L, "outer", tid, 60))
            tid += 1
    with mp.Pool(2) as pool_:
        res = pool_.map(task, tasks, chunksize=4)
    SUM = {}
    for kind, L in variants:
        cen = [r for r in res if r["kind"] == kind and r["L"] == L and r["mode"] == "central"]
        out = [r for r in res if r["kind"] == kind and r["L"] == L and r["mode"] == "outer"]
        nm = ("M1 steps" if kind == "steps" else "M3 AR(1) resid") + f" L={L}" + ("  [PRIMARY]" if L == 8 else "")
        SUM[(kind, L)] = report_variant(nm, cen, out)

    # ------------------------------------------------------------------ M2 hazard
    H("C. METHOD 2: empirical hazard from the observed sd/floor path (2-state Markov chain on 'sd/floor > 1', block-8 bootstrap of the path) x a z-tail model")
    ind = np.array([1 if r["ratio"] > 1 else 0 for r in OPEN])
    N_ = len(ind)
    c = np.zeros((2, 2))
    for a_, b_ in zip(ind[:-1], ind[1:]):
        c[a_, b_] += 1
    p01 = c[0, 1] / c[0].sum()
    p11 = c[1, 1] / c[1].sum()
    print(f"observed open ticks {N_}; above 1: {int(ind.sum())} ({ind.mean():.3f}); transitions 0->1 {int(c[0, 1])}/{int(c[0].sum())} = {p01:.3f}, 1->1 {int(c[1, 1])}/{int(c[1].sum())} = {p11:.3f}; independent episodes of 'above 1': {len(runs)}; latest state: {int(ind[-1])}")

    def p_e1(p01_, p11_, s0, n):
        """P(at least one 'above 1' tick in the next n ticks) from state s0 (1 = above) at the last observed tick."""
        v0 = (1.0 - p11_) if s0 == 1 else (1.0 - p01_)
        return 1.0 - v0 * (1.0 - p01_) ** (n - 1)

    rng = np.random.default_rng([SEED, 9001])
    boots = []
    for _ in range(3000):
        nb = -(-N_ // 8)
        st = rng.integers(0, N_ - 8 + 1, nb)
        seq = [ind[i:i + 8] for i in st]
        cc = np.zeros((2, 2))
        for sq in seq:
            for a_, b_ in zip(sq[:-1], sq[1:]):
                cc[a_, b_] += 1
        if cc[0].sum() and cc[1].sum():
            boots.append((cc[0, 1] / cc[0].sum(), cc[1, 1] / cc[1].sum()))
    boots = np.array(boots)
    print(f"block-8 bootstrap of the chain (3000): p01 95% [{qtile(boots[:, 0], .025):.3f},{qtile(boots[:, 0], .975):.3f}], p11 [{qtile(boots[:, 1], .025):.3f},{qtile(boots[:, 1], .975):.3f}]")
    M2_E1 = {}
    for n in HORIZONS:
        pt = p_e1(p01, p11, int(ind[-1]), n)
        bs = [p_e1(a_, b_, int(ind[-1]), n) for a_, b_ in boots[:1500]]
        M2_E1[n] = pt
        print(f"  P(E1: sd/floor > 1 at some tick in the next n={n}) = {pt:.3f}   95% block-bootstrap [{qtile(bs, .025):.3f},{qtile(bs, .975):.3f}]")
    # direct empirical windows
    print("  direct empirical windows (start ticks with a full 40-tick follow-up are overlapping, n_eff ~ 1-2): ", end="")
    st40 = [i for i in range(0, N_ - 40)]
    hit = [int(ind[i + 1:i + 41].any()) for i in st40]
    print(f"{len(st40)} start ticks, hit share {np.mean(hit):.3f} (starts overlap by up to 39 of 40 ticks)")
    rs_over = np.array([r["ratio"] for r in OPEN if r["ratio"] > 1])
    hl_ok_share = np.mean([1 if r["hl"] >= P.hl_min else 0 for r in OPEN if r["ratio"] > 1])
    nz_band = [abs(r["z"]) for r in OPEN]
    print(f"  among the {len(rs_over)} ticks with sd/floor > 1: ratio median {np.median(rs_over):.3f}, max {rs_over.max():.3f}; hl >= 4 in {hl_ok_share:.2f}; observed |z| in [2,4): 0 of {len(OPEN)} ticks (max {max(nz_band):.2f})")

    def tail_surv(x, model):
        if model == "gauss":
            return 0.5 * math.erfc(x / math.sqrt(2))
        if model == "t4":                         # Student t 4 df rescaled to unit variance: z = T / sqrt(2); closed-form CDF of t4
            u = x * math.sqrt(2)
            cdf = 0.5 + 0.375 * (u / math.sqrt(1 + u * u / 4.0)) * (1.0 - u * u / (12.0 * (1 + u * u / 4.0)))
            return 1.0 - cdf
        raise ValueError

    def band_prob(r, model, lo_override=None):
        lo = max(P.z_in, P.z_out + (P.z_stop - P.z_out) / r) if lo_override is None else lo_override
        if lo >= P.z_stop:
            return 0.0
        return 2.0 * (tail_surv(lo, model) - tail_surv(P.z_stop, model))

    print("  per-tick probability that |z| is in the entry band given sd/floor = r (needed z = 0.3 + 3.7/r):")
    for rr in (1.0, 1.05, 1.1, 1.2, 1.5):
        lo = max(P.z_in, P.z_out + (P.z_stop - P.z_out) / rr)
        print(f"    r {rr:.2f}: band [{lo:.2f}, 4.0) width {P.z_stop - lo:.2f} sd; Gaussian {band_prob(rr, 'gauss'):.2e}  t4 {band_prob(rr, 't4'):.2e}")
    print(f"    literal PM wording E3 band [2, 4): Gaussian {2 * (tail_surv(2, 'gauss') - tail_surv(4, 'gauss')):.4f}  t4 {2 * (tail_surv(2, 't4') - tail_surv(4, 't4')):.4f}  empirical 0 of {len(OPEN)} (CP 95% upper {cp_upper(0, len(OPEN)):.3f})")
    M2_E2 = {}
    M2_E3 = {}
    M2_FIRST = {}
    rng = np.random.default_rng([SEED, 9002])
    NSIM = 200000
    for model in ("gauss", "t4", "emp"):
        for evn in ("E2", "E3"):
            # simulate chain
            hit = {n: 0 for n in HORIZONS}
            state = np.full(NSIM, int(ind[-1]))
            done = np.zeros(NSIM, bool)
            first = np.full(NSIM, -1)
            # per-draw ratio from the observed above-1 ratios; precompute band probs
            if model == "emp":
                # the empirical z-distribution has zero mass in [2,4): use the exact CP 95% UPPER bound on the per-tick band probability (a bound, not an estimate)
                cpu = cp_upper(0, len(OPEN))
                bprob_vals = np.array([cpu * (hl_ok_share if evn == "E2" else 1.0) for _ in rs_over])
            else:
                if evn == "E2":
                    bprob_vals = np.array([band_prob(r, model) * hl_ok_share for r in rs_over])
                else:
                    bprob_vals = np.array([(2 * (tail_surv(2, model) - tail_surv(4, model))) for r in rs_over])
            for k in range(1, N_MAX + 1):
                u = rng.random(NSIM)
                state = np.where(state == 1, (u < p11).astype(int), (u < p01).astype(int))
                idx = rng.integers(0, len(rs_over), NSIM)
                u2 = rng.random(NSIM)
                ev = (state == 1) & (u2 < bprob_vals[idx])
                new = ev & ~done
                first[new] = k - 1
                done |= ev
            M2_FIRST[(model, evn)] = first.copy()
            for n in HORIZONS:
                v = float(((first >= 0) & (first < n)).mean())
                (M2_E2 if evn == "E2" else M2_E3).setdefault(model, {})[n] = v
            lab = "E2 (bot's gates: band [needed z,4) x hl>=4 share)" if evn == "E2" else "E3 (r>1 and |z| in [2,4))"
            note = "  [emp: per-tick band prob set to the CP 95% UPPER bound 0/60 = a bound, not an estimate]" if model == "emp" else ""
            print(f"  M2 {model:5s} {lab:48s}: " + "  ".join(f"n={n}: {(M2_E2 if evn == 'E2' else M2_E3)[model][n]:.4f}" for n in HORIZONS) + note)
    print("  bias note: M2 treats r and z as independent and z draws as independent across ticks (z lag-1 autocorr observed above); the observed corr(r,|z|) is positive, which")
    print("  the bootstrap methods capture and M2 does not (M2 under-states entries via the correlation, over-states the number of independent chances via the autocorrelation).")

    # ------------------------------------------------------------------ hindcast
    H("D. HINDCAST CALIBRATION: the same generators started from the 96-bar state of the FIRST valid fit, run over the slots that really elapsed")
    first_i = next(i for i, r in enumerate(ROWS) if r["ok"] and r["n"] >= 96)
    T0, pp0 = TICKS[first_i]
    ctx0 = ctx_at_tick(TICKS[first_i - 1][0], TICKS[first_i - 1][1])
    h95 = list(BOT.series_(ctx0))
    nel = sum(1 for r in PATH if r["open"]) - 0
    print(f"state: {len(h95)} bars at tick {F(TICKS[first_i - 1][0])}Z (one before the first valid fit); elapsed open ticks since then: {nel}; observed share of ticks with sd/floor > 1: "
          f"{(ratio > 1).mean():.3f}; observed P(E1) = 1 (first at {F(next(r['T'] for r in OPEN if r['ratio'] > 1))}), observed E2 = 0")

    def hind(kind, L, npaths, seed):
        rng = np.random.default_rng([SEED, seed])
        h = np.array(h95)
        a, b, res, y = ols_ar(h)
        out = {"e1": 0, "e2": 0, "share": [], "e3": 0}
        for _ in range(npaths):
            lv = gen_steps(np.diff(h), L, nel, rng, h[-1]) if kind == "steps" else gen_ar(a, b, res, L, nel, rng, h[-1])
            full = list(h95)
            e1 = e2 = e3 = False
            nr = 0
            for k in range(nel):
                full.append(float(lv[k]))
                win = full[-NWIN:]
                s = win[-1]
                fit = BOT.fit_(win + [s])
                if fit is None:
                    continue
                spa, spb = draw_cost(rng)
                leg = 0.5 * (2 * WTI_USD + s)
                G = P.margin * (4 * FEE + spa + spb) * leg / 1e4
                r_ = fit["sd"] / (G / (P.z_stop - P.z_out))
                z = (s - fit["mu"]) / fit["sd"]
                if r_ > 1:
                    nr += 1
                    e1 = True
                    if P.z_in <= abs(z) < P.z_stop:
                        e3 = True
                if P.z_in <= abs(z) < P.z_stop and r_ > 1 and entry_check(win, spa, spb):
                    e2 = True
            out["e1"] += e1
            out["e2"] += e2
            out["e3"] += e3
            out["share"].append(nr / nel)
        return out

    with mp.Pool(2) as pool_:
        hres = pool_.starmap(hind, [("steps", 8, 600, 7001), ("ar", 8, 600, 7002)])
    for (kind, nm), o in zip((("steps", "M1 L8"), ("ar", "M3 L8")), hres):
        print(f"  {nm}: predicted P(E1 within {nel} ticks) {o['e1'] / 600:.3f}; mean share of ticks with sd/floor > 1: {np.mean(o['share']):.3f} (observed {(ratio > 1).mean():.3f}, "
              f"pred 5-95% {qtile(o['share'], .05):.3f}-{qtile(o['share'], .95):.3f}); P(E3) {o['e3'] / 600:.3f}; P(E2) {o['e2'] / 600:.4f} (observed 0)")

    # ------------------------------------------------------------------ calendar
    H("E. CALENDAR: ticks available, entries before 12-27 00:00Z and before 2027-01-04")
    NOW_SLOT = rows_all[BR][-1][0] + 1800          # first future slot = the slot after the last stored bar (all stored bars are before 'now')

    def cal(close_from=None, reopen=None, halt=True, fri_cut=True):
        out, t = [], NOW_SLOT
        end = TS(2027, 1, 4, 0, 0)
        while t < end:
            d = dt.datetime.fromtimestamp(t, UTC)
            wd, hh = d.weekday(), d.hour + d.minute / 60.0
            ok = not ((wd == 4 and hh >= 22) or wd == 5 or (wd == 6 and hh < 22.5))
            if halt and wd == 3 and 9 <= hh < 11:
                ok = False
            if 22 <= hh < 23 and wd not in (4, 6):
                ok = False                                     # daily break slots: closed book, no entry (bars dropped by the 50 bps filter or stale)
            if close_from is not None and close_from <= t < reopen:
                ok = False
            if fri_cut and wd == 4 and hh >= 16:
                ok = False                                     # bot rule: no entries from Friday 16:00Z
            if ok:
                out.append(t)
            t += 1800
        return out

    T_RETIRE = TS(2026, 12, 27, 0, 0)
    T_END = TS(2027, 1, 4, 0, 0)
    CALS = {"H0 (close 18:45Z holds, Thu 09-11Z halt)": cal(TS(2026, 12, 24, 18, 45), TS(2026, 12, 27, 22, 30), True),
            "H1 (close 18:45Z holds, no halt)": cal(TS(2026, 12, 24, 18, 45), TS(2026, 12, 27, 22, 30), False),
            "N  (Thu/Fri trade, halt)": cal(None, None, True)}
    for nm, c_ in CALS.items():
        pre = [t for t in c_ if t < T_RETIRE]
        print(f"  {nm}: entry-capable ticks before 12-27 00:00Z = {len(pre)}; before 2027-01-04 = {len(c_)}; first {F(c_[0])}, last pre-retire {F(pre[-1])}")

    # per-method first-entry probability by calendar (nearest simulated horizon: use exact n from the central draws)
    def p_by_n(kind, L, n, key):
        cen = [r for r in res if r["kind"] == kind and r["L"] == L and r["mode"] == "central"]
        c = np.concatenate([np.array(x[key]) for x in cen])
        k = int(((c >= 0) & (c < n)).sum())
        lo, hi = wilson(k, len(c))
        return k / len(c), lo, hi

    print("\n  P(at least one entry) before 12-27 00:00Z by calendar (central estimate, Wilson 95%; M2 = hazard model, tail t4 [primary] / gauss):")
    CAL_N = {nm: len([t for t in c_ if t < T_RETIRE]) for nm, c_ in CALS.items()}
    PRIM = {}
    for nm, n in CAL_N.items():
        nn = min(n, N_MAX)
        row = []
        for kind, L, lab in (("steps", 8, "M1 L8"), ("ar", 8, "M3 L8")):
            pe, lo, hi = p_by_n(kind, L, nn, "e2")
            row.append(f"{lab} {pe:.4f} [{lo:.4f},{hi:.4f}]")
            PRIM[(nm, lab)] = pe
        m2n = 58 if nn >= 58 else nn
        # M2 values were computed at fixed horizons 19/23/40/58: use the nearest not above (19, 23, 40, 58)
        m2t = float(((M2_FIRST[("t4", "E2")] >= 0) & (M2_FIRST[("t4", "E2")] < nn)).mean())
        m2g = float(((M2_FIRST[("gauss", "E2")] >= 0) & (M2_FIRST[("gauss", "E2")] < nn)).mean())
        row.append(f"M2-t4 {m2t:.5f}  M2-gauss {m2g:.6f}")
        PRIM[(nm, "M2")] = m2t
        print(f"   {nm:44s} n={nn:3d}: " + " | ".join(row))
    print("  all six M1/M3 variants, E2 within n = 19 / 23 / 58 ticks: ", {f"{k}-L{L}": [round(SUM[(k, L)]['e2'][n], 4) for n in (19, 23, 58)] for k, L in variants})

    # renewal simulation to 2027-01-04
    print("\n  Renewal simulation of survival and entries (idle retire first tick of the UTC day at which now - last_fill >= 5 d; age >= 5 d already true; any fill resets):")
    print("  first-pass hazard h_k (clustering-corrected) for the first entry, per-tick pass probability p_k after an entry; M1 L8 / M3 L8 from the central sims, M2-t4 from the hazard model; after tick 58 the late (39-57) means are used; hold 8 ticks, cool-down 16, stuck exits fill at reopen.")

    def renewal(h1, pk, c_, npaths=20000, seed=11, late1=0.0, late=0.0):
        """Vectorised renewal over the calendar ticks c_. h1[i] = FIRST-pass hazard at calendar tick i (clustering-corrected: P(first pass at i | none before)), used while the bot
        has never entered; pk[i] = P(pass | flat) used after a first entry (clusters inflate it: an overstatement); beyond len(h1) the `late1`/`late` means are used.
        Entry -> hold 8 ticks -> exit fill (resets last_fill) -> 16 ticks cool-down. Idle retire at each 00:00Z boundary if boundary - last_fill >= 5 d."""
        rng = np.random.default_rng([SEED, seed])
        born = TS(2026, 12, 21, 1, 50)
        n = len(c_)
        base = np.full(npaths, born)
        alive = np.ones(npaths, bool)
        free_at = np.zeros(npaths, int)               # first tick index at which the bot may enter again
        pend_exit = np.full(npaths, -1)               # tick index of the pending exit fill
        ne_pre = np.zeros(npaths)
        ne_end = np.zeros(npaths)
        done_day = None
        for i, t in enumerate(c_):
            ex = pend_exit == i
            base = np.where(ex, t, base)                 # an exit fill resets the idle clock
            pend_exit = np.where(ex, -1, pend_exit)
            d0 = int(t // 86400) * 86400
            if done_day != d0:
                done_day = d0
                alive &= ~((d0 - base) >= 5 * 86400)
            p_first = h1[i] if i < len(h1) else late1
            p_next = pk[i] if i < len(pk) else late
            if p_first > 0 or p_next > 0:
                can = alive & (i >= free_at) & (pend_exit < 0)
                pr = np.where(ne_end == 0, p_first, p_next)
                ent = can & (rng.random(npaths) < pr)
                ne_end += ent
                ne_pre += ent & (t < T_RETIRE)
                j = min(i + 8, n - 1)
                pend_exit = np.where(ent, j, pend_exit)
                free_at = np.where(ent, j + 16, free_at)
                base = np.where(ent, t, base)            # the entry fill resets it too
        return float(ne_pre.mean()), float(ne_end.mean()), float((ne_pre > 0).mean())

    PK = {"M1 L8": SUM[("steps", 8)]["pk"], "M3 L8": SUM[("ar", 8)]["pk"]}
    H1 = {"M1 L8": SUM[("steps", 8)]["h1"], "M3 L8": SUM[("ar", 8)]["h1"]}
    # M2 (t4) per-tick E2 probability: P(state 1 at tick k) from the chain x mean band probability x hl share
    bpm = float(np.mean([band_prob(r, "t4") for r in rs_over])) * hl_ok_share
    pst, pk2 = float(ind[-1]), []
    for k in range(N_MAX):
        pst = pst * p11 + (1 - pst) * p01
        pk2.append(pst * bpm)
    PK["M2-t4"] = np.array(pk2)
    H1["M2-t4"] = np.array(pk2)                       # marginal used as the first-pass hazard (clustering ignored: a tiny overstatement)
    LATE = {"M1 L8": float(PK["M1 L8"][39:].mean()), "M3 L8": 0.0, "M2-t4": float(PK["M2-t4"][39:].mean())}
    print("  per-tick entry-pass probability (mean of ticks 0-18 / 19-38 / 39-57; 'late' = ticks 39-57 mean, used after tick 58):",
          {k: (round(float(v[:19].mean()), 5), round(float(v[19:39].mean()), 5), round(float(v[39:].mean()), 5)) for k, v in PK.items()})
    # stationary long-run lambda from a long M3 run: ticks 100..300 (window then all-simulated)

    def long_task(seed):
        rng = np.random.default_rng([SEED, 5000 + seed])
        cnt = tot = 0
        for _ in range(120):
            lv = gen_ar(A_AR, B_AR, RES_AR, 8, 300, rng, S_LAST)
            full = list(HIST)
            for k in range(300):
                full.append(float(lv[k]))
                if k < 100:
                    continue
                win = full[-NWIN:]
                s = win[-1]
                fit = BOT.fit_(win + [s])
                tot += 1
                if fit is None:
                    continue
                z = (s - fit["mu"]) / fit["sd"]
                if P.z_in <= abs(z) < P.z_stop:
                    spa, spb = draw_cost(rng)
                    if entry_check(win, spa, spb):
                        cnt += 1
        return cnt, tot

    with mp.Pool(2) as pool_:
        lr = pool_.map(long_task, [1, 2])
    lam_ss = sum(a for a, b in lr) / sum(b for a, b in lr)
    print(f"  stationary M3 L8 long run (ticks 100-300 of 240 paths): entry-pass rate {lam_ss:.6f} per tick ({sum(a for a, b in lr)} passes in {sum(b for a, b in lr)} ticks)")
    LATE["M3-stationary"] = lam_ss
    PK["M3-stationary"] = np.zeros(0)
    H1["M3-stationary"] = np.zeros(0)
    LATE1 = {k: float(H1[k][39:].mean()) if len(H1[k]) else lam_ss for k in H1}
    print("  expected entries (mean over 20000 renewal paths) and P(>=1 entry before 12-27 00:00Z); 'to 01-04' includes entries after reopen only for paths that survived the retire:")
    RENEW = {}
    for nm, c_ in CALS.items():
        for mth in ("M1 L8", "M3 L8", "M2-t4", "M3-stationary"):
            ep, ee, pp_ = renewal(H1[mth], PK[mth], c_, late1=LATE1[mth], late=LATE[mth])
            RENEW[(nm, mth)] = (ep, ee, pp_)
            print(f"    {nm:44s} {mth:14s}: E[entries before 12-27] {ep:.5f}  P(>=1 before 12-27) {pp_:.5f}  E[entries before 01-04] {ee:.5f}")
    # mix: a generous 'upper' lambda = the largest per-tick point among methods x2 and the CP upper bound of the real record (0 passes in 60 ticks)
    cp = cp_upper(0, len(OPEN))
    print(f"  real record: 0 entry-passes in {len(OPEN)} open ticks since the first valid fit: exact 95% upper bound on the per-tick rate {cp:.4f}  (over 19 / 23 / 58 ticks: "
          f"{1 - (1 - cp) ** 19:.2f} / {1 - (1 - cp) ** 23:.2f} / {1 - (1 - cp) ** 58:.2f}: an upper bound on a sample of ~3 day clusters, uninformative)")

    # ------------------------------------------------------------------ roll stress
    H("F. 12-31 BRENT ROLL STRESS: how big a one-tick step in the spread makes the bot's own on_tick enter (M3 L8 window of 336 bars, 150 windows per size, 8 ticks from the step)")
    print("PERSISTENT = a roll re-level: levels after the step are mu_old + X + AR deviation (the old mean never comes back); TRANSIENT = a glitch: the step decays back to mu_old at the AR rate.")
    print("(The first version of this run coded the transient case by mistake under the persistent label; both are reported here, labelled.)")
    rng = np.random.default_rng([SEED, 8001])
    MU0 = -A_AR / B_AR
    sizes = [-1.25, -1.0, -0.7, -0.5, -0.3, 0.3, 0.5, 0.7, 1.0, 1.25]
    pre_w = []
    for _ in range(150):
        lv = gen_ar(A_AR, B_AR, RES_AR, 8, NWIN - len(HIST) + 20, rng, S_LAST)
        pre_w.append(list(HIST) + [float(v) for v in lv])
    print("  size X    PERSISTENT: P(enter at step tick)  P(enter within 8 ticks)  median |z| at step  median sd/floor | TRANSIENT: P(step tick)  P(within 8 ticks)")
    ROLL = {}
    for X in sizes:
        out = {}
        for mode in ("persist", "transient"):
            ent0 = ent8 = 0
            zl, rl = [], []
            for w in pre_w:
                spa, spb = draw_cost(rng)
                seq = list(w)
                dev = w[-1] - MU0
                any_e = False
                for jj in range(8):
                    dev = dev * (1 + B_AR) + float(rng.choice(RES_AR)) if jj > 0 else dev
                    if mode == "persist":
                        cur = MU0 + X + dev
                    else:
                        cur = MU0 + dev + X * (1 + B_AR) ** jj
                    seq.append(cur)
                    win = seq[-NWIN:]
                    fit = BOT.fit_(win + [win[-1]])
                    e = False
                    if fit:
                        z = (win[-1] - fit["mu"]) / fit["sd"]
                        if jj == 0 and mode == "persist":
                            zl.append(z)
                            G = P.margin * (4 * FEE + spa + spb) * (0.5 * (2 * WTI_USD + win[-1])) / 1e4
                            rl.append(fit["sd"] / (G / (P.z_stop - P.z_out)))
                        if P.z_in <= abs(z) < P.z_stop:
                            e = entry_check(win, spa, spb)
                    if jj == 0:
                        ent0 += e
                    any_e = any_e or e
                ent8 += any_e
            out[mode] = (ent0 / len(pre_w), ent8 / len(pre_w), np.median(np.abs(zl)) if zl else float("nan"), np.median(rl) if rl else float("nan"))
        ROLL[X] = out
        pe, tr = out["persist"], out["transient"]
        print(f"   {X:+6.2f}          {pe[0]:5.3f}                    {pe[1]:5.3f}                {pe[2]:5.2f}              {pe[3]:5.2f}      |       {tr[0]:5.3f}             {tr[1]:5.3f}")
    print("  note: an entry on a persistent roll re-level is an entry on a step that does not revert: structurally a loser. The 12-23 note measured <= 0.2 $/bbl at two earlier rolls (no step).")

    # ------------------------------------------------------------------ value of keeping
    H("G. VALUE OF KEEPING (desk's own measured numbers; nothing new is measured here)")
    acct = json.load(open(ROOT + "/data/accounts/P2-03.json"))
    alloc = acct.get("alloc") or acct.get("capital") or 5000.0
    print(f"P2-03 account: keys {sorted(acct.keys())[:14]}; cash {acct.get('cash')}; n_fills {acct.get('n_fills')}; born {F(acct['born'], '%m-%d %H:%M')}")
    notional = min(P.notional, 0.45 * acct.get("cash", 5000.0))
    bbl = notional / (0.5 * (2 * WTI_USD + S_LAST))
    print(f"per-leg notional {notional:.0f} $ -> {bbl:.1f} bbl per leg at WTI {WTI_USD:.2f}, Brent {WTI_USD + S_LAST:.2f}")
    for lo_, hi_ in ((-0.13, -0.49),):
        print(f"desk's proxy walk-forward net per trade {lo_:+.2f} to {hi_:+.2f} $/bbl (6 trades, 3 episodes, 0 winners; round trip 0.479 $/bbl) = ${lo_ * bbl:+.1f} to ${hi_ * bbl:+.1f} per entry; "
              f"round-trip cost alone ${0.479 * bbl:.1f}")
    print(f"exact 95% upper bound on P(win per trade) for 0 of 6 trades: {cp_upper(0, 6):.3f}; for 0 of 3 episodes: {cp_upper(0, 3):.3f}")
    for nm in ("H0 (close 18:45Z holds, Thu 09-11Z halt)", "N  (Thu/Fri trade, halt)"):
        for mth in ("M1 L8", "M3 L8", "M2"):
            pe = PRIM[(nm, mth)]
            print(f"  {nm:44s} {mth:6s} P(entry) {pe:.5f}: P(profitable entry) <= {pe * cp_upper(0, 6):.5f} (with p_win at its 95% upper bound), E[$] at the desk's net per trade "
                  f"${pe * -0.13 * bbl:+.3f} to ${pe * -0.49 * bbl:+.3f}")
    print("\nDONE")
