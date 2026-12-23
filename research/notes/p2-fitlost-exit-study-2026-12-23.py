#!/usr/bin/env python3
"""CRACK-209 / P2-04 "fit lost" exit study (quant, desk P2, 2026-12-23). Read-only: nothing under data/, engine/, fund/,
config/, scripts/, tests/ or another desk is touched; no Kalshi account tool is used.

Question and every definition, arm and the decision rule were pre-registered in research/ideas/CRACK-209.md BEFORE this
script produced a number. Arms (the whole set): P0 parent z_in 2.0 | V1 parent z_in 1.5 | V2 mutant z_in 2.0 | V3 mutant z_in 1.5
(mutant = frozen entry fit, NOFIT_N = 4). Everything else is P2-04's live PARAMS.

Run (from anywhere):
    python3 -B research/notes/p2-fitlost-exit-study-2026-12-23.py [path/to/mutant_source] >   (default mutant source: the .mutant-candidate.py.txt next to this file)\n     research/notes/p2-fitlost-exit-study-2026-12-23.out.txt

Method: the bot's OWN classes (strategies/p2_spreads/p2_crack_ou_m1.py = parent; the mutant file given on the command line) are
driven through engine.sdk.Context over every replayable tick of
  D30 = the engine's own slow ticks: data/snaps/*/*.json.gz (the quotes each live tick saw, at its real timestamp) for the CURRENT bar and
        quote, and data/meta/perp_bars.json rows of EARLIER slots only for the history. (Amendment 1: the stored bar row of the current
        slot is overwritten by the fast ticks that follow the slow tick, so it holds an end-of-slot quote up to ~25 min after the tick
        saw it; using it is look-ahead. Run 0, which did, is discarded; see research/ideas/CRACK-209.md.)
  DH  = hourly candles (data/cache/perp_candles.json), label = END of the hour, close known at the label, quotes = close -+ half the
        ticker's median open-bar spread (the backtester's convention); weekend / 23:00Z labels = closed.
A stub broker fills every order at the displayed quote (buy at the ask, sell at the bid, full size) and charges
config/fund.json perps.fees.taker_bps = 12 bps of notional per fill. No funding.
"""
import datetime as dt
import glob
import gzip
import importlib
import importlib.util
import json
import math
import statistics as stt
import sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)

from engine.model import Obj                      # noqa: E402
from engine.perptape import PerpHistory           # noqa: E402
from engine.sdk import Context                    # noqa: E402

CFG = json.load(open(ROOT + "/config/fund.json"))
BARS = json.load(open(ROOT + "/data/meta/perp_bars.json"))
CAND = json.load(open(ROOT + "/data/cache/perp_candles.json"))["candles"]
WTI, DSL, RBOB = "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE"
CS = {WTI: 0.01, DSL: 1.0, RBOB: 1.0}          # confirmed in data/snaps (feasibility note)
LEGS = (WTI, DSL, RBOB)
GAL = 42.0
TAKER = CFG["perps"]["fees"]["taker_bps"]


def F(t, fmt="%a %m-%d %H:%MZ"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(fmt)


def H(title):
    print("\n" + "=" * 118 + "\n" + title + "\n" + "=" * 118)


M1 = importlib.import_module("strategies.p2_spreads.p2_crack_ou_m1").CrackOUOpenBook
MOD_PATH = sys.argv[1] if len(sys.argv) > 1 else ROOT + "/research/notes/p2-fitlost-exit-study-2026-12-23.mutant-candidate.py.txt"
if MOD_PATH:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader("m3cand", SourceFileLoader("m3cand", MOD_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    M3 = [v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == "m3cand" and hasattr(v, "on_tick")][0]
else:
    M3 = None


# ------------------------------------------------------------------------------------------ data sets
def _qobj(bid, ask, bs, as_, last, mark, ref, op, t):
    """Perp quote as the bot sees it; lv = one unlimited level at the bid / ask (snapshots keep only the top size, not the depth)."""
    lv = {}
    if bid and ask:
        lv = {"bids": [[bid, 1e7]], "asks": [[ask, 1e7]]}       # snapshot top sizes (bs/as, often < 1 contract) are not depth: unlimited
    return Obj(bid=bid, ask=ask, last=last, mark=mark, ref=ref, cs=CS[t], open=op, lv=lv)


def _row(slot, q):
    b, a = q.bid, q.ask
    mid = (b + a) / 2.0 if (b and a) else (q.mark or q.last or q.ref)
    return [slot, round(mid, 6) if mid is not None else None, q.ref, (a - b) if (b and a) else None, int(bool(q.open))]


def build_d30():
    """Ticks = the ledger's slow-tick snapshots; history = engine bars of earlier slots."""
    ticks = []
    for pth in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
        sn = json.load(gzip.open(pth, "rt"))
        pq = sn.get("perps") or {}
        if not all(("P:" + t) in pq for t in LEGS):
            continue
        slot = int(sn["ts"] // 1800) * 1800
        q = {}
        for t in LEGS:
            d = pq["P:" + t]
            q[t] = _qobj(d.get("bid"), d.get("ask"), d.get("bs"), d.get("as"), d.get("last"), d.get("mark"), d.get("ref"), d.get("open"), t)
        ticks.append({"now": sn["ts"], "slot": slot, "q": q, "cur": {t: _row(slot, q[t]) for t in LEGS}})
    return {"base": {t: BARS[t] for t in LEGS}, "ticks": ticks}


def build_hourly():
    """DH: hourly candles as bar rows [label, close, close, spread|None, open]; one tick per label where all three legs have a candle.
    Spread = the ticker's median open-bar spread fraction x close (the backtester's convention). Label = END of the hour: the close
    is known at the label. Saturday / Sunday / 23:00Z labels are closed (open 0, no spread)."""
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
            q[t] = _qobj(bid, ask, 1e7, 1e7, r[1], r[1], r[2], r[4], t)
        ticks.append({"now": slot + 90.0, "slot": slot, "q": q, "cur": cur})
    return {"base": rows, "ticks": ticks}


DATA = {"D30": build_d30(), "DH": build_hourly()}


def make_ctx(ds, k, acct):
    """Real engine.sdk.Context at tick k of dataset ds: history rows of earlier slots plus the current tick's own row."""
    tk = ds["ticks"][k]
    slot = tk["slot"]
    trunc = {t: [r for r in ds["base"][t] if r[0] < slot] + [tk["cur"][t]] for t in LEGS}
    perps = {"P:" + t: tk["q"][t] for t in LEGS}
    view = {"markets": [], "perps": perps, "perp_hist": PerpHistory({}, trunc, None), "by_id": {}}
    return Context(now=tk["now"], tick=int(slot // 1800), bot="X", pod="P2", cfg=CFG, acct=acct, equity=1e6,
                   view=view, history=None, limits={"size_mult": 1.0})


# ------------------------------------------------------------------------------------------ diagnostic fit
def ou_diag(s, p):
    """Statement of fit_ with the same arithmetic that also returns the first failing condition and the statistics."""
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
    out["b"] = b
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
    out.update(hl=hl, mu=mu, sd=sd, ms=ms, ssd=ssd, mu_ratio=abs(mu - ms) / (2.0 * ssd) if ssd > 0 else 9.9)
    if abs(mu - ms) > 2.0 * ssd or sd <= 0:
        out["why"] = "mu far"
        return out
    out["ok"] = True
    out["why"] = "ok"
    return out


def diag_at(bot, ctx, prod):
    """(diag, view) for one product at this tick, asserting the diagnostic equals the bot's own fit_."""
    v = bot.view_(ctx, prod)
    if v is None:
        return None, None
    full = bot.series_(ctx, prod) + [v["s"]]
    d = ou_diag(full, bot.p)
    fit = bot.fit_(full)
    assert (fit is not None) == d["ok"], (F(ctx.now), prod, fit, d)
    assert (v["fit"] is not None) == d["ok"]
    if fit:
        assert abs(fit["sd"] - d["sd"]) < 1e-12 and abs(fit["mu"] - d["mu"]) < 1e-12 and abs(fit["hl"] - d["hl"]) < 1e-12
    return d, v


# ------------------------------------------------------------------------------------------ stub broker
def fill_orders(ctx, acct, trade_fills):
    """Fill ctx.orders at the displayed quote; update acct['perp']; return list of fills."""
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


# ------------------------------------------------------------------------------------------ replay
def run(dname, cls, params, prods, label):
    """Replay every tick of dataset dname. Returns dict(trades, open, ticks, held_log, episodes)."""
    ds = DATA[dname]
    ticks = ds["ticks"]
    slots = [tk["now"] for tk in ticks]
    bot = cls(params)
    if prods:
        bot.PRODS = tuple(prods)
    acct = {"mem": {}, "cash": 1e6, "pos": {}, "orders": [], "perp": {}, "watch": []}
    trades, cur = [], None
    held_ticks = []                       # per held evaluation tick: dict
    for i, slot in enumerate(slots):
        acct["mem"] = json.loads(json.dumps(acct["mem"]))      # the engine persists memory as JSON
        ctx = make_ctx(ds, i, acct)
        held = [t for t in (DSL, RBOB) if (acct["perp"].get(t) or {}).get("q")]
        hinfo = None
        if cur is not None and len(held) == 1:
            d, v = diag_at(bot, ctx, held[0])
            if d is not None:
                hinfo = {"slot": slot, "i": i, "prod": held[0], "ok": d["ok"], "why": d["why"],
                         "t": d.get("t"), "mu_ratio": d.get("mu_ratio"), "m": d["m"], "z": (v["z"] if v else None)}
        bot.on_tick(ctx)
        fills = fill_orders(ctx, acct, None)
        flat = not any(acct["perp"].get(t) for t in LEGS)
        if fills and cur is None and not flat:
            opened = [f for f in fills if f["tag"].startswith("crack")]
            prod = [f["t"] for f in fills if f["t"] in (DSL, RBOB)][0]
            side = 1 if [f for f in fills if f["t"] == prod][0]["q"] > 0 else -1
            z0 = float(opened[0]["tag"].split("z=")[1])
            legs_n = [abs(f["q"]) * f["px"] for f in fills]
            cur = {"i0": i, "slot0": slot, "prod": prod, "side": side, "z0": z0, "cf": 0.0, "fee": 0.0, "n_leg": sum(legs_n) / 2.0,
                   "nf": 0, "exit_tag": None, "held": [], "mem_hl": acct["mem"].get("st", {}).get("hl")}
        if cur is not None:
            if hinfo:
                cur["held"].append(hinfo)
            for f in fills:
                cur["cf"] += -f["q"] * f["px"]
                cur["fee"] += f["fee"]
                cur["nf"] += 1
                if cur["exit_tag"] is None and not f["tag"].startswith("crack"):
                    cur["exit_tag"] = f["tag"]
            if flat:
                cur.update(i1=i, slot1=slot)
                cur["net"] = cur["cf"] - cur["fee"]
                cur["bps"] = cur["net"] / cur["n_leg"] * 1e4
                cur["gross_bps"] = cur["cf"] / cur["n_leg"] * 1e4
                cur["fee_bps"] = cur["fee"] / cur["n_leg"] * 1e4
                trades.append(cur)
                cur = None
    open_trade = None
    if cur is not None:                                   # still open at the end of the data: mark at the last quote's taker exit
        last = slots[-1]
        ctx = make_ctx(ds, len(slots) - 1, acct)
        cf, fee = cur["cf"], cur["fee"]
        for t in LEGS:
            q = (acct["perp"].get(t) or {}).get("q", 0.0)
            if q:
                qq = ctx.perps[t]
                px = qq.bid if q > 0 else qq.ask
                if px is None:
                    mid = qq.mark
                    px = mid
                cf += q * px
                fee += abs(q) * px * TAKER / 1e4
        cur.update(net=cf - fee, bps=(cf - fee) / cur["n_leg"] * 1e4, slot1=last, open_end=True)
        open_trade = cur
    return {"trades": trades, "open": open_trade, "slots": slots, "label": label, "dname": dname}


def episodes_of(trade):
    """Maximal runs of consecutive held fit-less evaluation ticks and how each ended."""
    out, run_ = [], []
    hs = trade["held"]
    for k, h in enumerate(hs):
        if not h["ok"]:
            run_.append((k, h))
        else:
            if run_:
                out.append(("recovered", run_, hs[run_[0][0] - 1] if run_[0][0] > 0 else None))
                run_ = []
    if run_:
        out.append(("ended", run_, hs[run_[0][0] - 1] if run_[0][0] > 0 else None))
    return out


# ------------------------------------------------------------------------------------------ reporting
def trade_stats(trs, extra_open=None):
    n = len(trs)
    if n == 0:
        return {"n": 0}
    bps = [t["bps"] for t in trs]
    days = {F(t["slot0"], "%m-%d") for t in trs}
    ec = Counter(t["exit_tag"] or "?" for t in trs)
    return {"n": n, "win": sum(b > 0 for b in bps), "wr": sum(b > 0 for b in bps) / n, "mean_bps": stt.mean(bps),
            "gross_bps": stt.mean(t["gross_bps"] for t in trs), "fee_bps": stt.mean(t["fee_bps"] for t in trs),
            "net_usd": sum(t["net"] for t in trs), "days": len(days), "daylist": sorted(days), "worst_bps": min(bps),
            "best_bps": max(bps), "exits": dict(ec), "hold_h": stt.mean((t["slot1"] - t["slot0"]) / 3600.0 for t in trs)}


def fmt_stats(s):
    if s["n"] == 0:
        return "n=0"
    return (f"n={s['n']} wins={s['win']} wr={s['wr']:.0%} mean net={s['mean_bps']:+.1f} bps (gross {s['gross_bps']:+.1f}, fees {s['fee_bps']:.1f}; spread is inside gross) "
            f"sum net=${s['net_usd']:+.2f} day-clusters={s['days']} worst={s['worst_bps']:+.1f} best={s['best_bps']:+.1f} "
            f"mean hold={s['hold_h']:.1f}h exits={s['exits']}")


def list_trades(r, indent="    "):
    for t in r["trades"]:
        print(f"{indent}{F(t['slot0'])} -> {F(t['slot1'])}  {t['prod'][2:-6]:6s} side {t['side']:+d} z0 {t['z0']:+.2f}  net ${t['net']:+8.2f} = {t['bps']:+7.1f} bps "
              f"(gross {t['gross_bps']:+.1f}, fees {t['fee_bps']:.1f})  exit '{t['exit_tag']}'  held ticks {len(t['held'])}")
    if r["open"]:
        t = r["open"]
        print(f"{indent}OPEN AT DATA END {F(t['slot0'])} {t['prod'][2:-6]} side {t['side']:+d} z0 {t['z0']:+.2f}  marked at taker exit net {t['bps']:+.1f} bps (excluded from n)")


# ------------------------------------------------------------------------------------------ section A: all-ticks flicker stats
H("A. UNCONDITIONAL FIT VALIDITY OVER ALL REPLAYABLE TICKS (no position needed): P(fit None at t+1 | valid at t), run lengths, causes")
print("Tick = a slot where the three books are open and the product's joint open-bar count allows a fit (m >= min_bars 96 is the 'short' condition itself).")
UNC = {}
for dname in ("D30", "DH"):
    ds = DATA[dname]
    slots = [tk["now"] for tk in ds["ticks"]]
    for prod in (DSL, RBOB):
        bot = M1({})
        acct = {"mem": {}, "cash": 1e6, "pos": {}, "orders": [], "perp": {}, "watch": []}
        seq = []                                       # (slot, ok, why, t, mu_ratio, m)
        for i, slot in enumerate(slots):
            ctx = make_ctx(ds, i, acct)
            d, v = diag_at(bot, ctx, prod)
            if d is None:
                continue
            seq.append((slot, d["ok"], d["why"], d.get("t"), d.get("mu_ratio"), d["m"]))
        UNC[(dname, prod)] = seq
        ev = [s for s in seq if s[5] >= bot.p.min_bars]          # ticks where a fit could exist (enough joint open bars)
        print(f"\n{dname} {prod[2:-6]}: open-book ticks {len(seq)}; ticks with >= 96 joint open bars {len(ev)}; valid {sum(s[1] for s in ev)}; "
              f"first/last eligible {F(ev[0][0]) if ev else '-'} / {F(ev[-1][0]) if ev else '-'}")
        why = Counter(s[2] for s in seq if not s[1])
        print(f"   causes over ALL open-book ticks (first failing condition): {dict(why)}")
        cons = [s for s in ev]
        trans = [(a, b) for a, b in zip(cons, cons[1:]) if (b[0] - a[0]) <= 3700]     # consecutive ticks (no gap)
        v2n = [(a, b) for a, b in trans if a[1] and not b[1]]
        v2v = [(a, b) for a, b in trans if a[1] and b[1]]
        n2v = [(a, b) for a, b in trans if (not a[1]) and b[1]]
        n2n = [(a, b) for a, b in trans if (not a[1]) and (not b[1])]
        print(f"   transitions valid->None {len(v2n)}, valid->valid {len(v2v)}, None->valid {len(n2v)}, None->None {len(n2n)}; "
              f"P(None next | valid now) = {len(v2n) / max(1, len(v2n) + len(v2v)):.1%}; P(valid next | None now) = {len(n2v) / max(1, len(n2v) + len(n2n)):.1%}")
        runs, cur_run = [], 0
        for s in cons:
            if not s[1]:
                cur_run += 1
            else:
                if cur_run:
                    runs.append(cur_run)
                cur_run = 0
        open_run = cur_run
        print(f"   fit-None run lengths among eligible ticks (closed runs): {sorted(Counter(runs).items())}; still None at data end: {open_run} ticks")
        # causes of the first tick of each run that followed a valid tick
        on_c = Counter()
        for a, b in v2n:
            on_c[b[2]] += 1
        print(f"   cause at the onset (valid -> None): {dict(on_c)}")
        marg = []
        for a, b in v2n:
            if b[2] == "t>tmax":
                marg.append(f"t {a[3]:.2f}->{b[3]:.2f}")
            elif b[2] == "mu far":
                marg.append(f"mu_ratio {a[4]:.2f}->{b[4]:.2f}")
            else:
                marg.append(b[2])
        print(f"   onset margins (previous valid tick -> failing tick; valid needs t<=-1.5 and mu_ratio<=1): {marg[:24]}{' ...' if len(marg) > 24 else ''}")
        tick_list = [(F(s[0], '%m-%d %H:%M'), 'ok' if s[1] else s[2]) for s in ev]
        sm = "".join("." if s[1] else {"t>tmax": "t", "mu far": "M", "b>=0": "b", "phi": "p", "short": "s", "flat": "f"}[s[2]] for s in ev)
        print(f"   eligible-tick string (. valid, t=t bound, M=|mu-mean| check, b=b>=0, p=phi, s=short): {sm}")


# ------------------------------------------------------------------------------------------ section B: arms
H("B. ARMS ON EVERY REPLAYABLE TICK (as live = both products, bot picks the larger |z|; plus each product alone)")
ARMS = [("P0 parent z_in 2.0", M1, {"z_in": 2.0}), ("V1 parent z_in 1.5", M1, {"z_in": 1.5})]
if M3:
    ARMS += [("V2 mutant z_in 2.0", M3, {"z_in": 2.0}), ("V3 mutant z_in 1.5", M3, {"z_in": 1.5})]
RES = {}
for dname in ("D30", "DH"):
    for pname, prods in (("as-live", None), ("diesel", (DSL,)), ("rbob", (RBOB,))):
        for aname, cls, params in ARMS:
            RES[(dname, pname, aname)] = run(dname, cls, params, prods, aname)

for dname in ("D30", "DH"):
    sl = [tk["now"] for tk in DATA[dname]["ticks"]]
    print(f"\n--- dataset {dname}: {len(sl)} ticks, {F(sl[0])} .. {F(sl[-1])}")
    for pname in ("as-live", "diesel", "rbob"):
        print(f"  [{pname}]")
        for aname, _, _ in ARMS:
            r = RES[(dname, pname, aname)]
            print(f"   {aname:20s} {fmt_stats(trade_stats(r['trades']))}" + (f"  (+1 open at end)" if r["open"] else ""))

for dname in ("D30", "DH"):
    for aname, _, _ in ARMS:
        r = RES[(dname, "as-live", aname)]
        print(f"\nTRADE LIST {dname} as-live {aname}")
        list_trades(r)

# ------------------------------------------------------------------------------------------ section C: replay validation vs live trade
H("C. VALIDATION OF THE REPLAY AGAINST THE LIVE P2-04 TRADE (entry 07:35:02Z z=-2.06 diesel long / WTI short, exit 14:12:32Z 'fit lost', net -$29.69)")
r = RES[("D30", "as-live", "P0 parent z_in 2.0")]
first = r["trades"][0] if r["trades"] else None
if first:
    print(f"replay parent z_in 2.0 (as live) first trade: {F(first['slot0'])} -> {F(first['slot1'])} {first['prod']} side {first['side']:+d} z0 {first['z0']:+.2f} exit '{first['exit_tag']}' net {first['bps']:+.1f} bps")
print("live: entry tick 12-23 07:35Z (bar slot 07:30Z) z=-2.06 -> exit tick 14:12Z (bar slot 14:00Z) 'fit lost'; live net -$29.69 on legs of ~$2.25k = about -132 bps.")

# ------------------------------------------------------------------------------------------ section D: fit loss after entry
H("D. TICKS FROM ENTRY TO THE FIRST FIT-LESS TICK, CAUSES, AND FLICKER vs PERSISTENT (held positions)")
for dname in ("D30", "DH"):
    for pname in ("as-live", "diesel", "rbob"):
        for z in ("2.0", "1.5"):
            pa = RES[(dname, pname, f"{'P0' if z == '2.0' else 'V1'} parent z_in {z}")]
            print(f"\n{dname} [{pname}] z_in {z} PARENT: exit reasons and ticks after entry")
            for t in pa["trades"] + ([pa["open"]] if pa["open"] else []):
                ticks_to_exit = t["i1"] - t["i0"] if "i1" in t else None
                hr = (t["slot1"] - t["slot0"]) / 3600.0
                hl = [h for h in t["held"]]
                first_none = next((k + 1 for k, h in enumerate(hl) if not h["ok"]), None)
                why = next((h["why"] for h in hl if not h["ok"]), None)
                print(f"   {F(t['slot0'])} {t['prod'][2:-6]:6s} exit '{t.get('exit_tag')}' after {ticks_to_exit} ticks ({hr:.1f} h); first fit-less held eval tick #{first_none} cause {why}")
            ma = RES[(dname, pname, f"{'V2' if z == '2.0' else 'V3'} mutant z_in {z}")] if M3 else None
            if ma:
                print(f"{dname} [{pname}] z_in {z} MUTANT: held fit-less episodes (flicker = 1 tick then valid; short = <=3 then valid; persistent = reached 4)")
                for t in ma["trades"] + ([ma["open"]] if ma["open"] else []):
                    eps = episodes_of(t)
                    desc = []
                    for kind, run_, prev in eps:
                        why = [h["why"] for _, h in run_]
                        desc.append(f"{len(run_)}t {kind}/{','.join(why)}")
                    print(f"   {F(t['slot0'])} {t['prod'][2:-6]:6s} exit '{t.get('exit_tag')}' net {t['bps']:+.1f} bps; episodes: {desc if desc else 'none'}")

if M3:
    print("\nEPISODE SUMMARY under the mutant (all datasets / slices pooled as listed; D30 and DH overlap in calendar time 12-19..12-23, so they are NOT independent):")
    for key in (("as-live", "2.0", "V2"), ("as-live", "1.5", "V3"), ("diesel", "2.0", "V2"), ("diesel", "1.5", "V3"), ("rbob", "2.0", "V2"), ("rbob", "1.5", "V3")):
        pname, z, tag = key
        for dname in ("D30", "DH"):
            ma = RES[(dname, pname, f"{tag} mutant z_in {z}")]
            tot, flick, short, pers, cens = 0, 0, 0, 0, 0
            causes = Counter()
            for t in ma["trades"] + ([ma["open"]] if ma["open"] else []):
                for kind, run_, prev in episodes_of(t):
                    tot += 1
                    L = len(run_)
                    causes[run_[0][1]["why"]] += 1
                    if kind == "recovered" and L == 1:
                        flick += 1
                    if kind == "recovered" and L <= 3:
                        short += 1
                    if L >= 4:
                        pers += 1
                    if kind == "ended" and L < 4:
                        cens += 1
            print(f"   {dname} {pname:7s} z_in {z}: episodes {tot}; flicker(1 tick, recovered) {flick}; short(<=3, recovered) {short}; persistent(>=4) {pers}; censored(<4, ended by another exit/data end) {cens}; onset cause {dict(causes)}")


# ------------------------------------------------------------------------------------------ section E: pooled decision numbers
H("E. DECISION-RULE NUMBERS (pre-registered in CRACK-209): as-live, z_in 2.0, D30 + DH pooled (overlapping calendar days, not independent)")
if M3:
    for aname in ("P0 parent z_in 2.0", "V2 mutant z_in 2.0", "V1 parent z_in 1.5", "V3 mutant z_in 1.5"):
        trs = RES[("D30", "as-live", aname)]["trades"] + RES[("DH", "as-live", aname)]["trades"]
        s = trade_stats(trs)
        print(f"   {aname:22s} pooled {fmt_stats(s)}")
    for tagz, a, b in (("2.0", "P0 parent z_in 2.0", "V2 mutant z_in 2.0"), ("1.5", "V1 parent z_in 1.5", "V3 mutant z_in 1.5")):
        sp = trade_stats(RES[("D30", "as-live", a)]["trades"] + RES[("DH", "as-live", a)]["trades"])
        sm = trade_stats(RES[("D30", "as-live", b)]["trades"] + RES[("DH", "as-live", b)]["trades"])
        if sp["n"] and sm["n"]:
            print(f"   z_in {tagz}: mutant - parent: total net ${sm['net_usd'] - sp['net_usd']:+.2f}; mean bps {sm['mean_bps'] - sp['mean_bps']:+.1f}; "
                  f"worst-trade ratio mutant/parent = {abs(sm['worst_bps']) / max(1e-9, abs(sp['worst_bps'])):.2f} (rule (c): <= 1.5 when both worst trades are losses)")


# ------------------------------------------------------------------------------------------ section F: the live trade tick by tick
H("F. THE LIVE TRADE TICK BY TICK (D30 snapshots): current-fit z, frozen entry-fit z, and what the t statistic did after the exit")
ds = DATA["D30"]
bot = M1({})
acct = {"mem": {}, "cash": 1e6, "pos": {}, "orders": [], "perp": {}, "watch": []}
mu0 = sd0 = None
print("tick(Z)   s_now   fit  t       z(current fit)  z(frozen entry fit)   note")
for k, tk in enumerate(ds["ticks"]):
    if not (1798011000 < tk["now"] < 1798041000):
        continue
    ctx = make_ctx(ds, k, acct)
    d, v = diag_at(bot, ctx, DSL)
    if d is None:
        continue
    note = ""
    if mu0 is None and d["ok"]:
        mu0, sd0 = d["mu"], d["sd"]
        note = f"ENTRY fit: mu0 {mu0:.3f} sd0 {sd0:.3f} hl {d['hl']:.1f}"
    zc = ("%+.2f" % v["z"]) if v["z"] is not None else "  None"
    zf = (v["s"] - mu0) / sd0
    print(f"{F(tk['now'], '%H:%M:%S')}  {v['s']:7.3f}  {'ok  ' if d['ok'] else d['why'][:4]:4s} {d.get('t', float('nan')):6.2f}  {zc:>8s}        {zf:+7.2f}              {note}")
print("(valid fit needs t <= -1.5; the mutant would stop on the frozen z beyond +-4 in the adverse direction: long side, z_frozen < -4.)")
