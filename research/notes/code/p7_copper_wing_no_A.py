#!/usr/bin/env python3
"""P7 quant: does selling the far-OTM YES wing of the Kalshi copper ladders (buy 1 NO at the taker NO ask, hold to settlement) earn a positive
net P&L per contract after the taker fee, measured PER INDEPENDENT CLOSE (not per rung)?   Measurement only, paper fund, read-only.

PRE-REGISTERED DESIGN (fixed before any result was looked at; nothing below was tuned afterwards):
 * series KXCOPPERD and KXCOPPERW; sample = Kalshi's own history (hourly candle frames, closing best bid/ask of the hour, sizes 0)
   PLUS the fund's recorded frames (2026-12-19 on) for the events that are not in the history (the two sets are disjoint; checked).
 * cluster = one settle/close timestamp (a daily and a weekly sharing a close are ONE cluster; nested strikes of a close are ONE bet).
 * horizons H in {24 h, 8 h, 2 h} before the close: take the LAST frame with ts <= close - H, no more than 90 min older than that instant,
   else the event has no observation at H.  (look-ahead guard: asserted.)
 * candidate rungs in that frame: two-sided quote (yb and ya present, ya >= yb), YES bid >= 0.02 and YES mid (yb+ya)/2 <= 0.10.
 * entry: buy 1 NO at the taker NO ask = 1 - YES bid (kalshi-api bid-ladder convention; checked against the recorded `na` field), hold to
   settlement, payout from panel.outcomes.  Net P&L per contract in cents = 100*(NO payout - NO ask) - taker fee, the fee being
   engine.fees.kalshi_fee(p, 100) (dollars on a 100-lot == cents per contract).
 * cluster P&L = equal-weight mean over that cluster's candidate rungs.  Report also the worst single rung.
 * 3 horizons x 3 groups (DAILY, WEEKLY, POOLED) = 9 cells = the multiple-comparison family; PRIMARY cell = H 24 h, POOLED.
 * primary cell also split into first / second half by close date, and repeated with the entry price shifted adversely by 1c.
 * verdict (fund rule): 'candidate' needs >= 30 clusters, favourable mean, t >= max(3.34, Bonferroni over 9 cells) AND >= 1 losing cluster
   (cluster mean net P&L < 0; clusters with >= 1 rung hit are printed too); 'no edge' needs >= 10 clusters and |t| < 1; else 'unproven'.
Run:  python3 -I research/notes/code/p7_copper_wing_no_A.py > research/notes/p7_copper_wing_no_A.out.txt
Writes nothing.  Reads data/ only through engine.panel and engine.fees.
"""
import bisect
import collections
import datetime
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import fees as efees  # noqa: E402
from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
SERIES = ("KXCOPPERD", "KXCOPPERW")
GROUPS = {"DAILY": ("KXCOPPERD",), "WEEKLY": ("KXCOPPERW",), "POOLED": ("KXCOPPERD", "KXCOPPERW")}
HORIZONS = (24, 8, 2)
MAXGAP = 5400.0                 # 90 minutes
YB_MIN, MID_MAX = 0.02, 0.10
NCELL = len(GROUPS) * len(HORIZONS)
FUND_BAR = 3.34
BONF = float(sps.norm.isf(0.05 / (2 * NCELL)))
BAR = max(FUND_BAR, BONF)
START_REC = 1798000000.0 * 0 + float(__import__("calendar").timegm((2026, 12, 19, 0, 0, 0)))
SHIFT = 0.01
PRIMARY = (24, "POOLED")


def utc(t, fmt="%Y-%m-%d %H:%MZ"):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime(fmt)


def fee_c(p):
    """taker fee in cents per contract on a 100-lot at price p (engine.fees)."""
    return efees.kalshi_fee(p, 100)        # dollars for 100 contracts == cents per contract


def check_fee():
    bad = 0
    for i in range(1, 100):
        p = i / 100.0
        mine = math.ceil(7.0 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0
        if abs(mine - fee_c(p)) > 1e-12:
            bad += 1
    return bad


# ------------------------------------------------------------------ loading
def load():
    oc = panel.outcomes(DATA)
    hm = panel.history_markets(DATA)
    ev = {}
    frames = collections.defaultdict(list)          # event -> [(ts, {mid: rec}, src)]
    for mid, rec in hm.items():
        m = rec["m"]
        if m.get("series") in SERIES:
            e = ev.setdefault(m["event"], dict(series=m["series"], close=float(m["close"]), src="hist", rungs=set()))
            e["rungs"].add(mid)
    hist_events = set(ev)
    nh = 0
    for f in panel.history_frames(DATA):
        nh += 1
        per = collections.defaultdict(dict)
        for m in f["markets"]:
            if m.get("series") in SERIES and m["event"] in ev:
                per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            frames[eid].append((float(f["ts"]), d, "hist"))
    nr = 0
    overlap = 0
    for f in panel.frames(DATA, start=START_REC):
        nr += 1
        per = collections.defaultdict(dict)
        for m in f["markets"]:
            if m.get("series") not in SERIES:
                continue
            if m["event"] in hist_events:
                overlap += 1
                continue
            e = ev.setdefault(m["event"], dict(series=m["series"], close=float(m["close"]), src="rec", rungs=set()))
            e["rungs"].add(m["id"])
            per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            frames[eid].append((float(f["ts"]), d, "rec"))
    for eid in frames:
        frames[eid].sort(key=lambda x: x[0])
    return ev, frames, oc, dict(nh=nh, nr=nr, overlap=overlap)


def pick_frame(fl, close, h):
    tgt = close - 3600.0 * h
    ts = [t for t, _, _ in fl]
    i = bisect.bisect_right(ts, tgt) - 1
    if i < 0:
        return None, None, "none"
    if tgt - ts[i] > MAXGAP:
        return None, None, "gap"
    assert ts[i] <= tgt, "look-ahead guard"
    return i, tgt, "ok"


def pnl(res, na, shift=0.0):
    p = round(na + shift, 6)
    assert 0.0 < p < 1.0
    return 100.0 * ((1.0 - res) - p) - fee_c(p)


# ------------------------------------------------------------------ observations
def observe(ev, frames, oc):
    """obs[(h, eid)] = dict(close, series, rungs=[...]) or a drop reason."""
    obs = {}
    drops = collections.Counter()
    na_mismatch = 0
    for eid, e in sorted(ev.items()):
        have_res = [r for r in e["rungs"] if r in oc]
        if not have_res:
            drops[("unsettled event", None, e["src"])] += 1
            continue
        fl = frames.get(eid, [])
        for h in HORIZONS:
            i, tgt, why = pick_frame(fl, e["close"], h)
            if i is None:
                drops[(why, h, e["src"])] += 1
                continue
            ts, d, src = fl[i]
            prev = fl[i - 1][1] if i > 0 else {}
            rungs = []
            for mid, m in sorted(d.items()):
                yb, ya = m.get("yb"), m.get("ya")
                if yb is None or ya is None or ya < yb:
                    continue
                if not (yb >= YB_MIN - 1e-12 and (yb + ya) / 2.0 <= MID_MAX + 1e-12):
                    continue
                if mid not in oc:
                    drops[("rung without result", h, e["src"])] += 1
                    continue
                na = round(1.0 - yb, 6)
                if src == "rec" and m.get("na") is not None and abs(m["na"] - na) > 1e-9:
                    na_mismatch += 1
                res = float(oc[mid][0])
                pm = prev.get(mid)
                rep = (pm is not None and pm.get("yb") == yb and pm.get("ya") == ya)
                rungs.append(dict(mid=mid, K=m["strike"]["floor"], yb=yb, ya=ya, ymid=(yb + ya) / 2.0, na=na, res=res,
                                  pnl=pnl(res, na), pnl_s=pnl(res, na, SHIFT), fee=fee_c(na), fee_s=fee_c(round(na + SHIFT, 6)),
                                  rep=rep, src=src))
            if not rungs:
                drops[("no candidate rung", h, e["src"])] += 1
                continue
            obs[(h, eid)] = dict(close=e["close"], series=e["series"], ts=ts, tgt=tgt, src=src, rungs=rungs)
    return obs, drops, na_mismatch


def build_cells(ev, obs):
    """cells[(h, group)] = list of clusters (sorted by close): dict(close, rungs=[...], obs_ts=[...])"""
    cells = {}
    for h in HORIZONS:
        for g, ss in GROUPS.items():
            d = {}
            for (hh, eid), o in obs.items():
                if hh != h or o["series"] not in ss:
                    continue
                c = d.setdefault(o["close"], dict(close=o["close"], rungs=[], obs=[], series=set()))
                c["rungs"].extend(o["rungs"])
                c["obs"].append((o["ts"], o["tgt"]))
                c["series"].add(o["series"])
            cells[(h, g)] = [d[k] for k in sorted(d)]
    return cells


# ------------------------------------------------------------------ statistics
def cp_upper(k, n, conf=0.95):
    if n <= 0:
        return None
    if k >= n:
        return 1.0
    return float(sps.beta.ppf(conf, k + 1, n - k))


def cstat(vals):
    n = len(vals)
    if n == 0:
        return dict(n=0, mean=None, sd=None, se=None, t=None)
    m = float(np.mean(vals))
    if n < 2:
        return dict(n=n, mean=m, sd=None, se=None, t=None)
    sd = float(np.std(vals, ddof=1))
    se = sd / math.sqrt(n)
    t = (math.inf if m > 0 else -math.inf if m < 0 else 0.0) if sd == 0 else m / se
    return dict(n=n, mean=m, sd=sd, se=se, t=t)


def cell_stats(cl, key="pnl", feekey="fee", shift=0.0):
    cm = [float(np.mean([r[key] for r in c["rungs"]])) for c in cl]
    rungs = [r for c in cl for r in c["rungs"]]
    st = cstat(cm)
    n_r = len(rungs)
    hits_r = sum(1 for r in rungs if r["res"] >= 0.5)
    hit_c = sum(1 for c in cl if any(r["res"] >= 0.5 for r in c["rungs"]))
    lose_c = sum(1 for v in cm if v < 0)
    # cluster-weighted average NO cost (price + fee), then break-even YES hit rate q* = 1 - cost
    cost_c = [float(np.mean([r["na"] + shift + r[feekey] / 100.0 for r in c["rungs"]])) for c in cl]
    na_c = [float(np.mean([r["na"] + shift for r in c["rungs"]])) for c in cl]
    fee_cc = [float(np.mean([r[feekey] for r in c["rungs"]])) for c in cl]
    ymid_c = [float(np.mean([r["ymid"] for r in c["rungs"]])) for c in cl]
    out = dict(st=st, n_c=len(cl), n_r=n_r, hits_r=hits_r, hit_c=hit_c, lose_c=lose_c, cm=cm,
               hr_r=hits_r / n_r if n_r else None, hr_c=hit_c / len(cl) if cl else None,
               ub_r=cp_upper(hits_r, n_r), ub_c=cp_upper(hit_c, len(cl)),
               na_c=float(np.mean(na_c)) if cl else None, fee_c=float(np.mean(fee_cc)) if cl else None,
               na_r=float(np.mean([r["na"] + shift for r in rungs])) if rungs else None,
               ymid_c=float(np.mean(ymid_c)) if cl else None,
               cost_c=float(np.mean(cost_c)) if cl else None,
               worst_rung=min(r[key] for r in rungs) if rungs else None,
               best_rung=max(r[key] for r in rungs) if rungs else None,
               worst_cluster=min(cm) if cm else None,
               exp_hits_r=float(sum(r["ymid"] for r in rungs)))
    out["be"] = None if out["cost_c"] is None else 1.0 - out["cost_c"]
    return out


def verdict(S):
    st = S["st"]
    if st["t"] is None:
        return "unproven", "fewer than 2 clusters"
    fav = st["mean"] > 0
    if S["n_c"] >= 30 and fav and st["t"] >= BAR and S["lose_c"] >= 1:
        return "candidate", "n>=30, favourable, t>=bar, a losing cluster observed"
    if S["n_c"] >= 10 and abs(st["t"]) < 1.0:
        return "no edge", "n>=10 and |t|<1"
    why = []
    if S["n_c"] < 30:
        why.append(f"{S['n_c']} clusters < 30")
    if S["lose_c"] == 0:
        why.append("no losing cluster observed")
    if not fav:
        why.append("mean not favourable")
    if st["t"] < BAR:
        why.append(f"t {st['t']:.2f} < bar {BAR:.2f}")
    return "unproven", "; ".join(why)


def ff(x, nd=2, sign=True):
    if x is None:
        return "-"
    if isinstance(x, float) and math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def pc(x, nd=2):
    return "-" if x is None else f"{100 * x:.{nd}f}%"


def zero_hit_n(q):
    """smallest n with 1 - 0.05^(1/n) < q  (zero hits in n independent trials)."""
    n = max(1, int(math.log(0.05) / math.log(1.0 - q)))
    while 1.0 - 0.05 ** (1.0 / n) >= q:
        n += 1
    while n > 1 and 1.0 - 0.05 ** (1.0 / (n - 1)) < q:
        n -= 1
    return n


def main():
    bad = check_fee()
    ev, frames, oc, info = load()
    obs, drops, na_mismatch = observe(ev, frames, oc)
    cells = build_cells(ev, obs)

    print("# P7 copper wing NO (sell the far-OTM YES wing as a taker) - run output")
    print()
    print(f"fee check vs engine.fees (cents/contract, 99 prices): mismatches = {bad}")
    print(f"fee examples (cents per contract, 100-lot): " + ", ".join(f"NO {p:.2f}: {fee_c(p):.2f}" for p in (0.90, 0.93, 0.95, 0.96, 0.97, 0.98, 0.99)))
    print(f"Bonferroni bar over {NCELL} cells (two-sided 5%): z = {BONF:.3f}; fund bar {FUND_BAR}; bar used = {BAR:.2f}")
    print(f"history frames read: {info['nh']}; recorded frames read: {info['nr']}; recorded copper records belonging to history events (skipped): {info['overlap']}")
    print(f"recorded rungs whose `na` differs from 1 - yb: {na_mismatch}")
    nh = sum(1 for e in ev.values() if e["src"] == "hist")
    nrc = sum(1 for e in ev.values() if e["src"] == "rec")
    print(f"copper events: {len(ev)} (history {nh}, recorded-only {nrc}); series: " + ", ".join(f"{s} {sum(1 for e in ev.values() if e['series']==s)}" for s in SERIES))
    closes = collections.defaultdict(set)
    for e in ev.values():
        closes[e["close"]].add(e["series"])
    print(f"distinct close timestamps: {len(closes)}; closes shared by a daily and a weekly: {sum(1 for s in closes.values() if len(s) > 1)}"
          f" ({', '.join(utc(t) for t, s in sorted(closes.items()) if len(s) > 1) or 'none'})")
    fst = sorted(t for lst in frames.values() for t, _, sr in lst if sr == "hist")
    print(f"first / last history candle frame carrying a copper rung: {utc(fst[0])} / {utc(fst[-1])}; events with no frame at or before the horizon are dropped (no quote to trade)")
    print(f"first / last event close: {utc(min(closes))} / {utc(max(closes))}")
    print("drops (reason, H, source): count -> " + "; ".join(f"{k[0]} H={k[1]} {k[2]}: {v}" for k, v in sorted(drops.items(), key=lambda x: (x[0][0], str(x[0][1]), x[0][2]))))
    print()

    # ---------------------------------------------------------------- the 9 cells
    print("## Table 1. The 9 cells (cluster = one close; mean/SE/t over cluster means, cents per contract net of the taker fee)")
    print()
    print("| H | group | clusters | rungs | YES hits rungs | hit rate rungs | clusters with a hit | hit rate clusters | mean net c | SE | t | losing clusters | worst rung c | worst cluster c | CP95 upper (rungs) | CP95 upper (clusters) | avg NO price | avg fee c | break-even YES rate | verdict |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    ALL = {}
    for h in HORIZONS:
        for g in GROUPS:
            S = cell_stats(cells[(h, g)])
            ALL[(h, g)] = S
            v, why = verdict(S)
            st = S["st"]
            tag = " (PRIMARY)" if (h, g) == PRIMARY else ""
            print(f"| {h}h | {g}{tag} | {S['n_c']} | {S['n_r']} | {S['hits_r']} | {pc(S['hr_r'])} | {S['hit_c']} | {pc(S['hr_c'])} | "
                  f"{ff(st['mean'])} | {ff(st['se'], 3, False)} | {ff(st['t'], 1)} | {S['lose_c']} | {ff(S['worst_rung'])} | {ff(S['worst_cluster'])} | "
                  f"{pc(S['ub_r'])} | {pc(S['ub_c'])} | {ff(S['na_c'], 4, False)} | {ff(S['fee_c'], 3, False)} | {pc(S['be'])} | {v} |")
    print()
    print("Verdict reasons:")
    for h in HORIZONS:
        for g in GROUPS:
            v, why = verdict(ALL[(h, g)])
            print(f"- {h}h {g}: {v} ({why})")
    print()

    # ---------------------------------------------------------------- primary cell detail
    P = ALL[PRIMARY]
    cl = cells[PRIMARY]
    print("## Table 2. Primary cell (24 h, DAILY+WEEKLY pooled): the market's own pricing vs the outcome")
    print()
    print(f"- clusters {P['n_c']}, rungs {P['n_r']}, YES hits {P['hits_r']} rungs / {P['hit_c']} clusters; losing clusters {P['lose_c']}")
    print(f"- average YES mid of the candidate rungs (cluster-weighted) = {pc(P['ymid_c'])}; sum of the rung mids = {P['exp_hits_r']:.2f} expected rung-hits if the ladder were calibrated and rungs independent (observed {P['hits_r']})")
    print(f"- average NO price paid: cluster-weighted {P['na_c']*100:.2f}c, rung-weighted {P['na_r']*100:.2f}c; average fee {P['fee_c']:.3f}c per contract; cost incl. fee {P['cost_c']*100:.2f}c")
    print(f"- break-even YES hit rate (1 - cost) = {pc(P['be'])}; absorbable YES-hit clusters at {P['n_c']} clusters = {math.floor(P['n_c'] * P['be'])}; absorbable hit rungs at {P['n_r']} rungs = {math.floor(P['n_r'] * P['be'])}")
    wins = [r["pnl"] for c in cl for r in c["rungs"] if r["res"] < 0.5]
    print(f"- average win per rung {np.mean(wins):.2f}c; loss if one rung hits = {-(P['na_r']*100 + P['fee_c']):.2f}c (one hit repays {abs(P['na_r']*100 + P['fee_c'])/np.mean(wins):.1f} average wins)")
    print(f"- worst single rung {ff(P['worst_rung'])}c ({'a YES hit' if P['hits_r'] else 'the smallest win; nothing has lost'}); worst cluster mean {ff(P['worst_cluster'])}c; best rung {ff(P['best_rung'])}c")
    tcrit = float(sps.t.ppf(0.975, P['n_c'] - 1))
    print(f"- 95% CI of the cluster mean (t, df {P['n_c']-1}): {ff(P['st']['mean'] - tcrit*P['st']['se'])} .. {ff(P['st']['mean'] + tcrit*P['st']['se'])} c per contract; one-sided 95% lower bound {ff(P['st']['mean'] - float(sps.t.ppf(0.95, P['n_c']-1))*P['st']['se'])} c")
    print(f"- simple rung-weighted mean {ff(float(np.mean([r['pnl'] for c in cl for r in c['rungs']])))}c per contract (for reference; clusters are the unit)")
    print()

    # cluster list
    print("### Primary-cell clusters (24 h)")
    print()
    print("| close | series | weekday of the observation | obs frame | frame age vs target (min) | src | rungs | strikes (YES bid c) | YES hits | mean net c |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for c, m in zip(cl, P["cm"]):
        ots, otg = c["obs"][0]
        srcs = ",".join(sorted({r["src"] for r in c["rungs"]}))
        stk = " ".join(f"{r['K']:.2f}({100*r['yb']:.0f})" for r in c["rungs"])
        print(f"| {utc(c['close'])} | {'+'.join(sorted(s[-1] for s in c['series']))} | {utc(ots, '%a')} | {utc(ots)} | {(otg-ots)/60:.0f} | {srcs} | {len(c['rungs'])} | {stk} | {sum(1 for r in c['rungs'] if r['res']>=0.5)} | {m:+.2f} |")
    print()

    # ---------------------------------------------------------------- halves and shift
    print("## Table 3. Primary cell: first half vs second half by close date, and the 1c adverse entry shift")
    print()
    print("| variant | clusters | rungs | hits (rungs) | losing clusters | mean net c | SE | t | avg NO price | break-even YES rate | CP95 upper (rungs) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    n = len(cl)
    variants = [("full", cl, "pnl", "fee", 0.0),
                (f"first half ({utc(cl[0]['close'], '%Y-%m-%d')}..{utc(cl[n//2-1]['close'], '%Y-%m-%d')})", cl[: n // 2], "pnl", "fee", 0.0),
                (f"second half ({utc(cl[n//2]['close'], '%Y-%m-%d')}..{utc(cl[-1]['close'], '%Y-%m-%d')})", cl[n // 2:], "pnl", "fee", 0.0),
                ("full, NO ask +1c", cl, "pnl_s", "fee_s", SHIFT)]
    SHIFTED = None
    for name, c_, k, fk, sh in variants:
        S = cell_stats(c_, k, fk, sh)
        if name.startswith("full, NO"):
            SHIFTED = S
        st = S["st"]
        print(f"| {name} | {S['n_c']} | {S['n_r']} | {S['hits_r']} | {S['lose_c']} | {ff(st['mean'])} | {ff(st['se'], 3, False)} | {ff(st['t'], 1)} | {ff(S['na_c'], 4, False)} | {pc(S['be'])} | {pc(S['ub_r'])} |")
    print()
    print("Primary cell with the entry shifted 1c adversely, also in the other cells (mean net c / t):")
    for h in HORIZONS:
        for g in GROUPS:
            S = cell_stats(cells[(h, g)], "pnl_s", "fee_s", SHIFT)
            print(f"- {h}h {g}: {ff(S['st']['mean'])} / t {ff(S['st']['t'], 1)}, break-even YES rate {pc(S['be'])}")
    print()

    # ---------------------------------------------------------------- fee wall
    print("## Table 4. The fee wall (primary cell): NO price paid and the taker fee")
    print()
    rs = [r for c in cl for r in c["rungs"]]
    print("| NO price bucket | rungs | avg NO price c | fee c per contract (100-lot) | fee as % of the gross win (1-p) | gross win c | net win c |")
    print("|---|---|---|---|---|---|---|")
    for lo, hi in ((0.90, 0.93), (0.93, 0.95), (0.95, 0.97), (0.97, 0.99)):
        b = [r for r in rs if lo - 1e-9 <= r["na"] < hi - 1e-9] if hi < 0.99 else [r for r in rs if lo - 1e-9 <= r["na"] <= 0.98 + 1e-9]
        if not b:
            continue
        a = float(np.mean([r["na"] for r in b]))
        fe = float(np.mean([r["fee"] for r in b]))
        print(f"| {lo:.2f}-{hi:.2f} | {len(b)} | {a*100:.2f} | {fe:.3f} | {100*fe/(100*(1-a)):.1f}% | {100*(1-a):.2f} | {100*(1-a)-fe:.2f} |")
    print(f"| all | {len(rs)} | {P['na_r']*100:.2f} | {float(np.mean([r['fee'] for r in rs])):.3f} | {100*float(np.mean([r['fee'] for r in rs]))/(100*(1-P['na_r'])):.1f}% | {100*(1-P['na_r']):.2f} | {100*(1-P['na_r'])-float(np.mean([r['fee'] for r in rs])):.2f} |")
    print()
    print("NO ask range in the primary cell: " + ", ".join(f"{r*100:.0f}c: {sum(1 for x in rs if abs(x['na']-r)<1e-9)}" for r in sorted({x['na'] for x in rs})))
    print()

    # ---------------------------------------------------------------- expected net at assumed true hit rates
    print("## Table 5. Expected net cents per contract if the true YES hit rate were q (primary cell cost: cluster-weighted NO price + fee)")
    print()
    print("| q | EV net c / contract (as quoted) | EV net c (entry +1c) | EV per $ risked (as quoted) |")
    print("|---|---|---|---|")
    for q in (0.0, 0.01, 0.02, 0.03, 0.04, P["be"], 0.05, 0.06, 0.08):
        ev1 = 100.0 * (1.0 - q - P["cost_c"])
        ev2 = 100.0 * (1.0 - q - SHIFTED["cost_c"])
        lab = f"{100*q:.2f}%" + (" (break-even)" if q == P["be"] else "")
        print(f"| {lab} | {ev1:+.2f} | {ev2:+.2f} | {ev1/(100*P['cost_c']):+.3f} |")
    print(f"(break-even with the entry shifted 1c: {pc(SHIFTED['be'])})")
    print()

    # ---------------------------------------------------------------- rule of three
    print("## Table 6. Rule-of-three arithmetic: closes with zero hits needed for the 95% upper bound to fall under the break-even rate")
    print()
    print("| basis | break-even q | zero-hit n needed (1-0.05^(1/n) < q*) | n observed | further n needed with zero hits | 95% bound now (0 hits) |")
    print("|---|---|---|---|---|---|")
    for lab, S in (("as quoted", P), ("entry +1c", SHIFTED)):
        q = S["be"]
        nn = zero_hit_n(q)
        print(f"| closes (clusters), {lab} | {pc(q)} | {nn} | {P['n_c']} | {max(0, nn - P['n_c']) if P['hit_c']==0 else 'n/a (hits seen)'} | {pc(cp_upper(S['hit_c'], S['n_c']))} |")
    for lab, S in (("as quoted", P), ("entry +1c", SHIFTED)):
        q = S["be"]
        nn = zero_hit_n(q)
        print(f"| rungs (if they were independent; they are not), {lab} | {pc(q)} | {nn} | {P['n_r']} | {max(0, nn - P['n_r']) if P['hits_r']==0 else 'n/a (hits seen)'} | {pc(cp_upper(S['hits_r'], S['n_r']))} |")
    print()
    print("Same arithmetic for every cell that has ZERO YES hits (clusters are the independent unit):")
    print()
    print("| cell | clusters | break-even q* | zero-hit n needed | further closes with zero hits needed | 95% bound now (clusters) | rule of three 3/n |")
    print("|---|---|---|---|---|---|---|")
    for (h, g), S in sorted(ALL.items(), key=lambda x: (-x[0][0], x[0][1])):
        if S["hit_c"] == 0 and S["hits_r"] == 0:
            nn = zero_hit_n(S["be"])
            print(f"| {h}h {g} | {S['n_c']} | {pc(S['be'])} | {nn} | {max(0, nn - S['n_c'])} | {pc(S['ub_c'])} | {pc(3.0/S['n_c'])} |")
    print()
    print(f"rule of three (for reference; it applies only to a cell with ZERO hits, and the primary cell has {P['hit_c']} hit clusters): 3/n = {pc(3.0/P['n_c'])} at n = {P['n_c']} clusters; closes needed with zero hits about 3/q* = {3.0/P['be']:.0f}.")
    print("Closes arrive at about one per trading day (daily) plus the weekly; the closes needed here are in addition to those listed.")
    print()

    # ---------------------------------------------------------------- caveat quantification
    print("## Table 7. Caveat counters")
    print()
    print("| H | group | clusters | observation on Sat/Sun UTC | observation on Sun, close on Mon | recorded-source clusters | rungs whose (yb, ya) repeat the previous frame (hist only) | max frame age vs target (min) | median frame age (min) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for h in HORIZONS:
        for g in GROUPS:
            cc = cells[(h, g)]
            if not cc:
                continue
            wk = sum(1 for c in cc if utc(c["obs"][0][0], "%a") in ("Sat", "Sun"))
            sm = sum(1 for c in cc if utc(c["obs"][0][0], "%a") == "Sun" and utc(c["close"], "%a") == "Mon")
            rec = sum(1 for c in cc if any(r["src"] == "rec" for r in c["rungs"]))
            hr = [r for c in cc for r in c["rungs"] if r["src"] == "hist"]
            rep = sum(1 for r in hr if r["rep"])
            ages = [(o[1] - o[0]) / 60.0 for c in cc for o in c["obs"]]
            print(f"| {h}h | {g} | {len(cc)} | {wk} | {sm} | {rec} | {rep}/{len(hr)} ({100*rep/len(hr) if hr else 0:.0f}%) | {max(ages):.0f} | {float(np.median(ages)):.0f} |")
    print()
    cm = collections.Counter(utc(c["close"], "%a") for c in cl)
    print("primary-cell clusters by close weekday: " + ", ".join(f"{k} {v}" for k, v in sorted(cm.items())))
    cm = collections.Counter(utc(c["close"], "%H:%M") for c in cl)
    print("primary-cell clusters by close time UTC: " + ", ".join(f"{k} {v}" for k, v in sorted(cm.items())))
    print()
    print("Every history quote is the CLOSING best bid/ask of an hour (depth unknown, sizes 0); a taker fill at the touch of 1 contract is an ASSUMPTION, not an observation.")


if __name__ == "__main__":
    main()
