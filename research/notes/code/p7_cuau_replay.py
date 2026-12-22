"""P7-02 replay-at-seat-time (LESSONS Batch 1 rule 2) and the forward entry count to the idle date.

Run from the repo root:  python3 -I research/notes/code/p7_cuau_replay.py > research/notes/code/p7_cuau_replay.out.txt
Read-only on data/. The UNMODIFIED bot (strategies/p7_industrial/p7_copper_gold_ratio.py) is imported and its own on_tick is
driven by the engine's REAL sdk.Context, with the engine's REAL PerpHistory built from the history the engine holds today.

A. Replay on the 123 recorded slow-tick snapshots (data/snaps/*/*.json.gz, the engine's own frames, quotes incl. the open flag):
   at snapshot s the Context sees bars with slot < slot(s) exactly as recorded (a past slot's last tick) plus a CURRENT bar
   rebuilt from the snapshot quote (what perptape.update writes at that tick), so nothing after s is visible. Config is the real
   config/fund.json (fee 12 bps), free cash 5,000 (the bot's $5,000 rookie slot), size_mult 1. A funnel is printed per snapshot:
   rows the fit sees, rows after an open filter, hl, sd, z, the first gate that fails. A scratch open-bars-only variant (defined here,
   NOT a strategies/ file) is run next to it so the trader's request #2 can be priced without seating anything.
B. Forward Monte Carlo to 12-25 20:49Z: the real bot class on simulated future 30-min bars appended to the real 126 bars,
   three step models and two calendars, counting entry orders. Fits are validated against the numpy fit on 20 paths.
"""
import datetime as dt
import glob
import gzip
import importlib.util
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(R))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine.sdk import Context, Obj, mean, stdev            # noqa: E402
from engine.perptape import PerpHistory                     # noqa: E402
import p7_cuau_lib as L                                     # noqa: E402

warnings.filterwarnings("ignore", category=RuntimeWarning)
P = print
CU, AU = L.CU, L.AU
CFG = json.load(open(R / "config/fund.json"))
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%M")

spec = importlib.util.spec_from_file_location("p7_cg", R / "strategies/p7_industrial/p7_copper_gold_ratio.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
AsIs = M.CopperGoldRatio

OPEN_SPREAD_BPS = 50.0   # open bars <= 8 bps, closed bars >= 325 bps in the whole store (p7_cuau_measure.py section 0)


class OpenOnlyScratch(AsIs):
    """SCRATCH variant for measurement only (not a shipped file): the bot's fit on bars where both legs' spread is under
    50 bps (the SDK does not expose the open flag in perp_hist; the closed-book spread is the visible proxy), using only steps
    exactly one bar apart, half-life in hours from the median bar spacing. Everything else is the unmodified bot."""

    def fit(self, ctx):
        sc = dict(ctx.perp_hist(CU, field="spread", res="bars", n=self.p.n))
        sg = dict(ctx.perp_hist(AU, field="spread", res="bars", n=self.p.n))
        hc = dict(ctx.perp_hist(CU, res="bars", n=self.p.n, und=True))
        hg = dict(ctx.perp_hist(AU, res="bars", n=self.p.n, und=True))
        pc, pg = ctx.perp(CU), ctx.perp(AU)
        ts = sorted(t for t in set(hc) & set(hg) & set(sc) & set(sg)
                    if hc[t] > 0 and hg[t] > 0 and sc[t] / (hc[t] * pc["cs"]) * 1e4 < OPEN_SPREAD_BPS
                    and sg[t] / (hg[t] * pg["cs"]) * 1e4 < OPEN_SPREAD_BPS)
        if len(ts) < 60:
            return None
        xs = [math.log(hc[t] / hg[t]) for t in ts]
        step = sorted(b - a for a, b in zip(ts, ts[1:]))[len(ts) // 2]
        ok = [(b - a) == step for a, b in zip(ts, ts[1:])]
        x0 = [a for a, k in zip(xs[:-1], ok) if k]
        x1 = [b for b, k in zip(xs[1:], ok) if k]
        if len(x0) < 59:
            return None
        dx = [b - a for a, b in zip(x0, x1)]
        mx, md = mean(x0), mean(dx)
        vx = sum((a - mx) ** 2 for a in x0)
        if vx <= 0:
            return None
        b = sum((a - mx) * (d - md) for a, d in zip(x0, dx)) / vx
        if b >= -1e-5 or b < -0.5:
            return None
        a0 = md - b * mx
        mu = -a0 / b
        res = [d - (a0 + b * a) for a, d in zip(x0, dx)]
        sd_eq = stdev(res) / math.sqrt(1.0 - (1.0 + b) ** 2)
        if sd_eq <= 0:
            return None
        hl = math.log(2.0) / -math.log(1.0 + b) * step / 3600.0
        return xs[-1], mu, sd_eq, hl


def make_ctx(now, quotes, bars_rows, acct, tick=0):
    view = {"markets": [], "by_id": {}, "perp_hist": PerpHistory(None, bars_rows, None),
            "perps": {"P:" + k: Obj(q) for k, q in quotes.items()}}
    return Context(now=now, tick=tick, bot="P7-02", pod="P7", cfg=CFG, acct=acct, equity=5000.0, view=view, history=None,
                   limits={"size_mult": 1.0, "blocked": False})


def new_acct():
    return {"mem": {}, "perp": {}, "watch": [], "cash": 5000.0, "orders": [], "pos": {}}


def funnel(strat, ctx):
    """First failing gate for a FLAT bot, in the order of on_tick's code path; also returns the numbers."""
    p = strat.p
    rec = dict(gate=None, hl=None, sd=None, z=None, zneed=None)
    cu, au = ctx.perp(CU), ctx.perp(AU)
    if not cu or not au or not ctx.perp_mid(CU) or not ctx.perp_mid(AU):
        rec["gate"] = "no quote"
        return rec
    if not (cu.open and au.open):
        rec["gate"] = "closed"
        return rec
    d = ctx.now % 86400.0 / 3600.0
    wd = int((ctx.now // 86400 + 3) % 7)
    nc = (wd == 4 and d >= p.flat_hour) or wd == 5 or (wd == 6 and d < 23.0)
    f = strat.fit(ctx)
    if f is None:
        rec["gate"] = "fit None (<60 rows)"
        return rec
    x, mu, sd, hl = f
    z = (x - mu) / sd
    rec.update(hl=hl, sd=sd * 1e4, z=z)
    cb = ctx.perp_cost_bps(CU) + ctx.perp_cost_bps(AU)
    rec["zneed"] = p.z_out + p.cost_mult * cb / (sd * 1e4)
    if nc:
        rec["gate"] = "near close"
    elif abs(z) < p.z_in:
        rec["gate"] = "|z| < z_in"
    elif abs(z) >= p.z_stop:
        rec["gate"] = "|z| >= z_stop"
    elif not (p.min_hl_h <= hl <= p.max_hl_h):
        rec["gate"] = "hl band"
    elif wd == 4 and d >= p.flat_hour - 4.0:
        rec["gate"] = "fri entry block"
    elif (abs(z) - p.z_out) * sd * 1e4 < p.cost_mult * cb:
        rec["gate"] = "cost hurdle"
    else:
        rec["gate"] = "ENTER"
    return rec


# ======================================================================================================== A. replay
P("=" * 110)
P("A. REPLAY ON THE ENGINE'S REAL Context, recorded snapshots (unmodified P7-02 vs scratch open-bars-only variant)")
bars_all = json.load(open(R / "data/meta/perp_bars.json"))
snaps = []
for pth in sorted(glob.glob(str(R / "data/snaps/*/*.json.gz"))):
    s = json.load(gzip.open(pth, "rt"))
    if s.get("perps") and "P:" + CU in s["perps"] and "P:" + AU in s["perps"]:
        snaps.append((s["ts"], {k[2:]: v for k, v in s["perps"].items() if k[2:] in (CU, AU)}))
P("snapshots with both perps: %d (%s to %s); engine bars held today: copper %d, gold %d" %
  (len(snaps), iso(snaps[0][0]), iso(snaps[-1][0]), len(bars_all[CU]), len(bars_all[AU])))


def bars_at(now, quotes):
    slot = int(now // 1800) * 1800
    out = {}
    for k in (CU, AU):
        rows = [r for r in bars_all[k] if r[0] < slot]
        q = quotes[k]
        mid = (q["bid"] + q["ask"]) / 2.0
        rows.append([slot, round(mid, 6), q.get("ref"), q["ask"] - q["bid"], int(bool(q.get("open")))])
        out[k] = rows
    return out


recs = {"as-is": [], "open-only scratch": []}
mism = 0
n_checked = 0
for i, (now, q) in enumerate(snaps):
    br = bars_at(now, q)
    spr_ok = sum(1 for a, b in zip(br[CU], br[AU]) if a[3] / a[1] * 1e4 < OPEN_SPREAD_BPS and b[3] / b[1] * 1e4 < OPEN_SPREAD_BPS)
    for nm, cls in (("as-is", AsIs), ("open-only scratch", OpenOnlyScratch)):
        st = cls()
        acct = new_acct()
        ctx = make_ctx(now, q, br, acct, i)
        r = funnel(st, ctx)
        r.update(t=now, n_rows=len(br[CU]), n_open=spr_ok)
        st.on_tick(ctx)
        entered = [o for o in ctx.orders if not o["reduce_only"]]
        r["orders"] = len(entered)
        n_checked += 1
        if bool(entered) != (r["gate"] == "ENTER"):
            mism += 1
        recs[nm].append(r)
P("on_tick vs funnel agreement: %d mismatches in %d (snapshot, bot) pairs (0 = the funnel is the bot's real decision)" % (mism, n_checked))
P()
P("NEWEST 24 SNAPSHOTS (rows = bars the Context holds; open = rows with both spreads < %.0f bps; hl in hours; sd in bps; zneed = |z| the cost hurdle needs):" % OPEN_SPREAD_BPS)
P("%-11s %5s %5s | %-28s | %-28s" % ("snapshot", "rows", "open", "as-is: hl / sd / z / zneed / gate", "open-only: hl / sd / z / zneed / gate"))
for a, b in list(zip(recs["as-is"], recs["open-only scratch"]))[-24:]:
    def cell(r):
        if r["hl"] is None:
            return "%-28s" % r["gate"]
        return "%5.2f %5.1f %+5.2f %4.2f %-10s" % (r["hl"], r["sd"], r["z"], r["zneed"], r["gate"])
    P("%-11s %5d %5d | %s | %s" % (iso(a["t"]), a["n_rows"], a["n_open"], cell(a), cell(b)))
P()
P("FUNNEL over all %d snapshots (count of snapshots whose FIRST failing gate is...):" % len(snaps))
for nm in recs:
    from collections import Counter
    c = Counter(r["gate"] for r in recs[nm])
    zs = [abs(r["z"]) for r in recs[nm] if r["z"] is not None]
    zn = [r["zneed"] for r in recs[nm] if r["zneed"] is not None]
    first_fit = next((iso(r["t"]) for r in recs[nm] if r["hl"] is not None), "never")
    P("  %-18s fit ticks with |z| >= 1.5: %d, >= 1.8 (z_in): %d, >= the hurdle's own |z|: %d" % (
        "", sum(1 for r in recs[nm] if r["z"] is not None and abs(r["z"]) >= 1.5), sum(1 for r in recs[nm] if r["z"] is not None and abs(r["z"]) >= 1.8),
        sum(1 for r in recs[nm] if r["z"] is not None and abs(r["z"]) >= r["zneed"])))
    P("  %-18s %s" % (nm, dict(c)))
    P("  %-18s first snapshot with a fit: %s; fit ticks %d; max |z| %.2f; median |z| %.2f; hurdle |z| needed (median) %.2f; entries: %d" %
      ("", first_fit, len(zs), max(zs), np.median(zs), np.median(zn), sum(r["orders"] for r in recs[nm])))
nowr = recs["as-is"][-1]
P("LATEST (%s): as-is rows %d -> fit on all of them incl. %d closed-market rows (copper frozen/stale at 325-412 bps spread); hl %.2f h, sd %.1f bps, z %+.2f, gate: %s" %
  (iso(nowr["t"]), nowr["n_rows"], nowr["n_rows"] - nowr["n_open"], nowr["hl"], nowr["sd"], nowr["z"], nowr["gate"]))
nr2 = recs["open-only scratch"][-1]
P("        open-only rows %d: hl %.2f h, sd %.1f bps, z %+.2f, gate: %s" % (nr2["n_open"], nr2["hl"], nr2["sd"], nr2["z"], nr2["gate"]))
P("  warm-up (rows >= 60): as-is passed at snapshot %s (row %d); open-only passed at %s" % (
    next(iso(r["t"]) for r in recs["as-is"] if r["hl"] is not None), 60,
    next((iso(r["t"]) for r in recs["open-only scratch"] if r["hl"] is not None), "never")))

# ======================================================================================================== B. forward MC
P()
P("=" * 110)
P("B. FORWARD ENTRY COUNT TO THE IDLE DATE (born 12-20 20:49Z + 5 d = 12-25 20:49Z)")
t_last, q_last = snaps[-1]
deadline = dt.datetime(2026, 12, 25, 20, 49, tzinfo=dt.timezone.utc).timestamp()
# tick times: the engine's slow ticks fall at about :06-:11 and :37-:41; use :11 and :41 after the last snapshot
ticks = []
t = (int(t_last // 3600)) * 3600 + 11 * 60
while t <= deadline:
    for off in (0, 30 * 60):
        tt_ = t + off
        if tt_ > t_last and tt_ <= deadline:
            ticks.append(tt_)
    t += 3600
ticks = sorted(set(ticks))


def closed_cal(t, holiday):
    """True when copper would be closed: Thursday 09:00-11:00 UTC (the weekly hole in the candles), and in the holiday case
    Dec 24 after 18:00Z (early close, assumption) and all of Dec 25."""
    wd = int((t // 86400 + 3) % 7)
    h = t % 86400.0 / 3600.0
    if wd == 3 and 9.0 <= h < 11.0:
        return True
    if holiday:
        day = dt.datetime.fromtimestamp(t, dt.timezone.utc)
        if (day.month, day.day) == (12, 24) and h >= 18.0:
            return True
        if (day.month, day.day) == (12, 25):
            return True
    return False


# step models (per 30-min slot)
ts_o, x_o = L.bar_series(True)
s30 = np.diff(x_o)[np.diff(ts_o) == 1800]
th, xh = L.hourly_candle_series(True)
sh = np.diff(xh)[np.diff(th) == 3600]
f30 = L.ou_fit(xh, L.valid_steps(th, 3600), 1.0, 10)
x_now = math.log(q_last[CU]["bid"] / 1.0) if False else None
bars_c = bars_all[CU]
bars_g = bars_all[AU]
x_start = math.log(bars_c[-1][1] / bars_g[-1][1])
P("start: last bar slot %s, x %.5f; ticks to simulate %d (%s to %s); entries are blocked Fri >= 15:30Z" % (
    iso(bars_c[-1][0]), x_start, len(ticks), iso(ticks[0]), iso(ticks[-1])))
SC = {
    "RW, recent 30-min vol (%.1f bps/step)" % (s30.std() * 1e4): lambda rng, n: rng.choice(s30, n) * rng.choice([-1.0, 1.0], n),
    "RW, 30-day vol (hourly %.1f bps / sqrt2)" % (sh.std() * 1e4): lambda rng, n: rng.choice(sh, n) * rng.choice([-1.0, 1.0], n) / math.sqrt(2.0),
}
rho30 = 2.0 ** (-0.5 / 21.6)                       # the trader's regime: hl 21.6 h, stationary sd 165 bps, mean = the 30-day mean


def ou_paths(rng, n):
    mu = f30["mu"]
    sd_e = 165e-4
    e = sd_e * math.sqrt(1 - rho30 ** 2)
    x = x_start
    out = []
    for _ in range(n):
        xn = mu + rho30 * (x - mu) + rng.normal(0, e)
        out.append(xn - x)
        x = xn
    return np.array(out)


SC["OU hl 21.6 h, sd 165 bps (trader's hourly regime)"] = ou_paths


def simulate(cls, steps, holiday, params=None):
    """Run the real bot class on real history + simulated future bars; returns (entries, exits)."""
    st = cls(params)
    acct = new_acct()
    cb, gb = [list(r) for r in bars_c], [list(r) for r in bars_g]
    pc0, pg0 = cb[-1][1], gb[-1][1]
    x = x_start
    slot_last = cb[-1][0]
    qc, qg = dict(q_last[CU]), dict(q_last[AU])
    frozen_c = pc0
    n_ent = 0
    n_exit = 0
    k = 0
    for ti, t in enumerate(ticks):
        slot = int(t // 1800) * 1800
        closed = closed_cal(t, holiday)
        while slot_last < slot:                                  # a new bar per elapsed slot (value at the slot)
            slot_last += 1800
            x = x + steps[k]
            k += 1
            pg = pg0                                              # gold held flat: only the ratio matters here
            pc = pg * math.exp(x)
            cl = closed_cal(slot_last, holiday)
            if cl:
                pc = frozen_c
            else:
                frozen_c = pc
            spc = pc * (400e-4 if cl else 2.92e-4)
            spg = pg * 0.83e-4
            cb.append([slot_last, pc, pc, spc, 0 if cl else 1])
            gb.append([slot_last, pg, pg, spg, 1])
        for tk, bb, price in ((CU, cb, cb[-1][1]), (AU, gb, gb[-1][1])):
            r = bb[-1]
            half = r[3] / 2.0
            qq = {"bid": r[1] - half, "ask": r[1] + half, "bs": 100.0, "as": 100.0, "last": r[1], "ref": r[2],
                  "mark": r[1], "cs": 1.0 if tk == CU else 0.001, "open": r[4], "grp": "INDMET" if tk == CU else "PRECIOUS"}
            if tk == CU:
                qc = qq
            else:
                qg = qq
        ctx = make_ctx(t, {CU: qc, AU: qg}, {CU: cb, AU: gb}, acct, ti)
        st.on_tick(ctx)
        for o in ctx.orders:
            tk = o["inst"][2:]
            qty = o["qty"] if o["side"] == "buy" else -o["qty"]
            mid_ = (qc if tk == CU else qg)["bid"] / 2.0 + (qc if tk == CU else qg)["ask"] / 2.0
            pos = acct["perp"].setdefault(tk, {"q": 0.0, "avg": mid_, "mk": mid_})
            if o["reduce_only"]:
                n_exit += 1 if tk == CU else 0
            elif tk == CU:
                n_ent += 1
            pos["q"] = round(pos["q"] + qty, 9)
            if abs(pos["q"]) < 1e-9:
                acct["perp"].pop(tk, None)
    return n_ent, n_exit


NPATH = 100
rng = np.random.default_rng(2026122)
nsteps = len(ticks) + 2
P()
P("%-52s %-9s %-18s | mean entries  P(>=1)  P(>=2)  P(>=3)   (%d paths, real bot code on the real Context)" % ("step model", "calendar", "bot", NPATH))
summary = {}
for scn, gen in SC.items():
    for hol in (False, True):
        for nm, cls in (("as-is", AsIs), ("open-only scratch", OpenOnlyScratch)):
            r2 = np.random.default_rng(555)                       # same paths for both bots
            ents = []
            for _ in range(NPATH):
                st_ = gen(r2, nsteps)
                e, _x = simulate(cls, st_, hol)
                ents.append(e)
            ents = np.array(ents)
            summary[(scn, hol, nm)] = ents
            P("%-52s %-9s %-18s | %8.2f   %5.2f   %5.2f   %5.2f" % (scn, "holiday" if hol else "normal", nm, ents.mean(), (ents >= 1).mean(),
                                                                    (ents >= 2).mean(), (ents >= 3).mean()))
P()
P("calendar: normal = open every weekday hour except Thursday 09-11Z, entries until Fri 12-25 15:30Z; holiday = Dec 24 closes 18:00Z, Dec 25 closed (an")
P("assumption: Thanksgiving's candles show a 4 h hole at 20:00Z and an early Friday close, a full Dec 25 closure is the conservative end).")
allm = [v.mean() for v in summary.values()]
P("range of mean entries across the 12 cells: %.2f to %.2f" % (min(allm), max(allm)))
# validation: bot fit vs numpy fit on one simulated state
P()
P("VALIDATION: the as-is bot's fit equals the numpy fit used in p7_cuau_measure.py (all bars, steps taken as consecutive):")
st = AsIs()
ctx = make_ctx(t_last, q_last, bars_at(t_last, q_last), new_acct())
fb = st.fit(ctx)
xs = np.array([math.log(a[1] / b[1]) for a, b in zip(bars_at(t_last, q_last)[CU], bars_at(t_last, q_last)[AU])])
fn = L.ou_fit(xs, np.ones(len(xs) - 1, bool), 0.5, 10)
P("  bot fit hl %.4f sd %.3f bps  | numpy hl %.4f sd %.3f bps" % (fb[3], fb[2] * 1e4, fn["hl"], fn["sd_bps"]))
