#!/usr/bin/env python3
"""P6 quant (PLACEBO variant of p6_hist_pit_v2.py on KXWTI, KXBRENTD, KXCOPPERD, KXNATGASD): ladder PIT / width / centre calibration and leave-one-out ladder entries on Kalshi's own history
(KXGOLDD, KXSILVERD, KXGOLDW, KXSILVERW; hourly closing quotes). Read-only, deterministic, numpy + scipy, prints markdown.

Design fixed in research/notes/p6-hist-pit-2026-12-25.prereg.txt BEFORE any outcome statistic was computed.
Run from anywhere:  python3 -I research/notes/code/p6_hist_pit_v2.py > research/notes/p6_hist_pit.out.txt
Reads only data/ through engine.panel (history_markets, prints, history_frames) and engine.fees. Writes nothing.

Caveats carried by every number: yb / ya are the CLOSING quotes of the hour (one quote an hour), sizes are 0 (depth unknown,
so a taker fill at the touch is an assumption), no perps in these frames, a rung with no candle that hour is absent.
"""
import bisect
import collections
import datetime
import math
import statistics
import sys
from pathlib import Path

import numpy as np
from scipy import stats as sps
from scipy.optimize import least_squares
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import fees as efees  # noqa: E402
from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
SERIES = ("KXWTI", "KXBRENTD", "KXCOPPERD", "KXNATGASD")
ROWS = {"KXWTI": ("KXWTI",), "KXBRENTD": ("KXBRENTD",), "KXCOPPERD": ("KXCOPPERD",), "KXNATGASD": ("KXNATGASD",), "DAILY": ("KXWTI","KXBRENTD","KXCOPPERD","KXNATGASD")}
HORIZONS = (2, 4, 8, 24)
MARGINS = (0.01, 0.03, 0.05)
MARGIN = 0.05
MAXGAP = 5400.0
SD_LO, SD_HI = 5e-4, 0.2
Z68, Z90 = float(sps.norm.ppf(0.84)), float(sps.norm.ppf(0.95))
FUND_BAR = 3.34
N_CONF = len(ROWS) * len(HORIZONS) * 4
BONF = float(sps.norm.isf(0.05 / (2 * N_CONF)))
BAR = max(FUND_BAR, BONF)


# ------------------------------------------------------------------ fee (scorer definition, checked against engine.fees)
def fee(p):
    return math.ceil(7.0 * p * (1.0 - p) * 100.0 - 1e-9) / 10000.0


def check_fee():
    bad = 0
    for i in range(1, 100):
        p = i / 100.0
        if abs(fee(p) - efees.kalshi_fee(p, 100) / 100.0) > 1e-12:
            bad += 1
    return bad


# ------------------------------------------------------------------ fits
def loo_fair(rungs, k):
    """the scorer's function, verbatim: fit (L, sd) to every rung but k, predict k. rungs: list of (K, mid)."""
    others = [(K, mid) for j, (K, mid) in enumerate(rungs) if j != k]
    Ks = np.array([o[0] for o in others], float)
    ms = np.array([o[1] for o in others], float)
    L0 = float(np.sort(Ks)[np.argmin(abs(ms[np.argsort(Ks)] - 0.5))])

    def res(x):
        L, sd = x
        return ndtr(np.log(max(L, 1e-9) / Ks) / max(sd, 1e-6)) - ms

    r = least_squares(res, [L0, 0.003], bounds=([Ks.min() * 0.8, 5e-4], [Ks.max() * 1.2, 0.2]))
    L, sd = r.x
    return float(ndtr(math.log(L / rungs[k][0]) / sd)), float(np.sqrt(np.mean(r.fun ** 2)))


def fit_ladder(Ks, ms, starts=(0.001, 0.003, 0.01, 0.03)):
    """PIT fit: all rungs, several sd starts, lowest sum of squares wins (ties: first). Returns dict."""
    Ks = np.asarray(Ks, float)
    ms = np.asarray(ms, float)
    L0 = float(np.sort(Ks)[np.argmin(abs(ms[np.argsort(Ks)] - 0.5))])
    lo = [Ks.min() * 0.8, SD_LO]
    hi = [Ks.max() * 1.2, SD_HI]

    def res(x):
        L, sd = x
        return ndtr(np.log(max(L, 1e-9) / Ks) / max(sd, 1e-6)) - ms

    best = None
    costs = {}
    for s0 in starts:
        r = least_squares(res, [L0, s0], bounds=(lo, hi))
        c = float(np.sum(r.fun ** 2))
        costs[s0] = c
        if best is None or c < best[0] - 1e-15:
            best = (c, r.x)
    L, sd = float(best[1][0]), float(best[1][1])
    atb = (abs(L - lo[0]) <= 1e-6 * lo[0] or abs(L - hi[0]) <= 1e-6 * hi[0]
           or abs(sd - SD_LO) <= 1e-6 * SD_LO or abs(sd - SD_HI) <= 1e-6 * SD_HI)
    single = costs.get(0.003, best[0])
    return dict(L=L, sd=sd, cost=best[0], atbound=atb, multi_better=single > best[0] + 1e-9)


# ------------------------------------------------------------------ data
def load():
    hm = panel.history_markets(DATA)
    pr = panel.prints(DATA)
    ev = {}
    for mid, rec in hm.items():
        m = rec["m"]
        if m.get("series") not in SERIES:
            continue
        e = ev.setdefault(m["event"], dict(series=m["series"], close=float(m["close"]), rungs={}, closes=set(), vs=set()))
        e["closes"].add(float(m["close"]))
        e["vs"].add(rec.get("v"))
        st = m.get("strike") or {}
        e["rungs"][mid] = dict(K=st.get("floor") if st.get("type") == "greater" else None, res=rec.get("res"))
    for eid, e in ev.items():
        p = pr.get(eid)
        e["print"] = float(p["v"]) if p and p.get("v") is not None else None
        e["psrc"] = p.get("src") if p else None
    frames = collections.defaultdict(list)
    nfr = 0
    dup = 0
    offhour = 0
    first_ts = last_ts = None
    for f in panel.history_frames(DATA):
        nfr += 1
        if f["ts"] % 3600 != 0:
            offhour += 1
        first_ts = f["ts"] if first_ts is None else first_ts
        last_ts = f["ts"]
        per = collections.defaultdict(dict)
        for m in f["markets"]:
            if m.get("series") in SERIES:
                if m["id"] in per[m["event"]]:
                    dup += 1
                per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            frames[eid].append((float(f["ts"]), d))
    for eid in frames:
        frames[eid].sort(key=lambda x: x[0])
    return ev, frames, dict(nfr=nfr, dup=dup, offhour=offhour, first=first_ts, last=last_ts)


def pick_frame(fl, close, h):
    """last frame with ts <= close - 3600 h; None when absent or older than 90 minutes beyond the horizon."""
    tgt = close - 3600.0 * h
    ts = [t for t, _ in fl]
    i = bisect.bisect_right(ts, tgt) - 1
    if i < 0:
        return None, "none"
    if tgt - ts[i] > MAXGAP:
        return None, "gap"
    assert ts[i] <= tgt, "look-ahead guard"
    return fl[i], "ok"


def two_sided(m):
    return m.get("yb") is not None and m.get("ya") is not None and m["ya"] >= m["yb"]


def filt(m):
    return two_sided(m) and (m["ya"] - m["yb"]) <= 0.10 + 1e-12 and 0.02 <= (m["ya"] + m["yb"]) / 2 <= 0.98


# ------------------------------------------------------------------ per-event, per-horizon computations
NEVAL = [0]


def loo_entries(rg, resmap, passfilter):
    """rg: list of frame records sorted by strike, all two-sided. returns list of (edge, pnl_cents, side)."""
    out = []
    mids = [(m["_K"], (m["yb"] + m["ya"]) / 2) for m in rg]
    for k, m in enumerate(rg):
        try:
            fair, _ = loo_fair(mids, k)
        except Exception:
            continue
        if not passfilter or filt(m):
            NEVAL[0] += 1
        ya = m["ya"]
        na = m["na"] if m.get("na") is not None else 1 - m["yb"]
        o = resmap[m["id"]]
        if passfilter and not filt(m):
            continue
        if 0.02 <= ya <= 0.98:
            edge = fair - ya - fee(ya)
            if edge >= MARGINS[0]:
                out.append((edge, (o - ya - fee(ya)) * 100.0, "Y"))
        if 0.02 <= na <= 0.98:
            edge = (1 - fair) - na - fee(na)
            if edge >= MARGINS[0]:
                out.append((edge, ((1 - o) - na - fee(na)) * 100.0, "N"))
    return out


def per_event(eid, e, fl):
    """dict h -> record or skip reason."""
    out = {}
    resmap = {i: r["res"] for i, r in e["rungs"].items()}
    for h in HORIZONS:
        fr, why = pick_frame(fl, e["close"], h)
        if fr is None:
            out[h] = dict(skip=why)
            continue
        ts, d = fr
        rec = dict(skip=None, ts=ts, hh=(e["close"] - ts) / 3600.0)
        # rungs
        allr = []
        for i, m in d.items():
            r = e["rungs"].get(i)
            if r is None or r["K"] is None or r["res"] is None:
                continue
            mm = dict(m)
            mm["_K"] = float(r["K"])
            allr.append(mm)
        allr.sort(key=lambda m: m["_K"])
        two = [m for m in allr if two_sided(m)]
        flt = [m for m in two if filt(m)]
        rec["n_all"], rec["n_two"], rec["n_flt"] = len(allr), len(two), len(flt)
        # bias (scorer): >= 3 two-sided rungs
        if len(two) >= 3:
            rec["bias"] = float(np.mean([resmap[m["id"]] - (m["yb"] + m["ya"]) / 2 for m in two])) * 100.0
        # monotonicity in the filtered ladder
        rec["mono_viol"] = sum(1 for a, b in zip(two, two[1:]) if (b["yb"] + b["ya"]) / 2 > (a["yb"] + a["ya"]) / 2 + 1e-9)
        rec["mono_pairs"] = max(0, len(two) - 1)
        # PIT
        if len(flt) >= 5 and e["print"] is not None:
            f = fit_ladder([m["_K"] for m in flt], [(m["yb"] + m["ya"]) / 2 for m in flt])
            rec["fit"] = f
            if not f["atbound"]:
                rec["z"] = (math.log(e["print"]) - math.log(f["L"])) / f["sd"]
                rec["gap"] = f["L"] - e["print"]
                rec["gap_bp"] = (f["L"] - e["print"]) / e["print"] * 1e4
        # LOO
        if len(two) >= 5:
            NEVAL[0] = 0
            rec["loo_S"] = loo_entries(two, resmap, False)
            rec["loo_S_n"] = NEVAL[0]
        if len(flt) >= 5:
            NEVAL[0] = 0
            rec["loo_F"] = loo_entries(flt, resmap, True)
            rec["loo_F_n"] = NEVAL[0]
        out[h] = rec
    return out


# ------------------------------------------------------------------ statistics
def cstats(vals):
    n = len(vals)
    if n == 0:
        return dict(n=0, mean=None, sd=None, t=None, p=None)
    m = float(np.mean(vals))
    if n < 2:
        return dict(n=n, mean=m, sd=None, t=None, p=None)
    sd = float(np.std(vals, ddof=1))
    if sd == 0:
        t = math.inf if m > 0 else (-math.inf if m < 0 else 0.0)
        return dict(n=n, mean=m, sd=sd, t=t, p=0.0 if m != 0 else 1.0)
    t = m / (sd / math.sqrt(n))
    p = float(2 * sps.t.sf(abs(t), n - 1))
    return dict(n=n, mean=m, sd=sd, t=t, p=p)


def clusters(items):
    """items: list of (key, close, [values]) -> list of (close, key, mean over all values of the key) sorted by close."""
    d = {}
    for key, close, vals in items:
        c = d.setdefault(key, [close, []])
        c[0] = min(c[0], close)
        c[1].extend(vals)
    out = [(c[0], k, float(np.mean(c[1]))) for k, c in d.items() if c[1]]
    out.sort()
    return out


def halves(cl):
    n = len(cl)
    a = [v for _, _, v in cl[: n // 2]]
    b = [v for _, _, v in cl[n // 2:]]
    return a, b


def verdict(st, signed, nmin=30):
    n, t, m = st["n"], st["t"], st["mean"]
    if t is None:
        return "unproven"
    tt = t if signed else abs(t)
    if n >= nmin and tt >= BAR and (m > 0 or not signed):
        return "candidate"
    if n >= 10 and tt < 1.0:
        return "no edge"
    return "unproven"


def key_of(row, e, eid):
    if row in SERIES:
        return eid
    if row == "DAILY":
        return datetime.datetime.fromtimestamp(e["close"], datetime.timezone.utc).strftime("%Y-%m-%d")
    return "%d" % e["close"]


def f1(x, nd=2):
    if x is None:
        return "-"
    if isinstance(x, float) and math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return f"{x:+.{nd}f}"


def f2(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


# ------------------------------------------------------------------ main
def main():
    ev, frames, finfo = load()
    out = []
    P = out.append
    P("# P6 history PIT / width / centre calibration and leave-one-out ladder entries (script p6_hist_pit.py)\n")
    P("Design: research/notes/p6-hist-pit-2026-12-25.prereg.txt (written before any outcome statistic). Read-only, deterministic.")
    P("CAVEATS: `yb`/`ya` are the CLOSING best bid / ask of that hour (one quote an hour); sizes are 0 so depth is unknown and a taker fill at the touch is an ASSUMPTION; no perps in these frames; "
      "a rung with no candle in the hour is absent from the frame (not carried forward).\n")
    P(f"fee self-check: {check_fee()} of 99 prices differ between the scorer's formula and engine.fees.kalshi_fee(p, 100)/100 (0 expected).")
    P(f"history frames read: {finfo['nfr']} (first {datetime.datetime.fromtimestamp(finfo['first'], datetime.timezone.utc):%Y-%m-%d %H:%MZ}, last "
      f"{datetime.datetime.fromtimestamp(finfo['last'], datetime.timezone.utc):%Y-%m-%d %H:%MZ}); frames with ts off the hour: {finfo['offhour']}; duplicate market records inside a frame: {finfo['dup']}.")
    P(f"confirmatory cells = {len(ROWS)} rows x {len(HORIZONS)} horizons x 4 statistics = {N_CONF}; fund bar t >= {FUND_BAR}; two-sided normal Bonferroni bar for {N_CONF} cells at 5% = {BONF:.2f}; bar applied = {BAR:.2f}.\n")

    # ---------------- per-event computations
    R = {}
    for eid in sorted(ev):
        if eid in frames and ev[eid]["print"] is not None:
            R[eid] = per_event(eid, ev[eid], frames[eid])

    # ---------------- hygiene
    P("## 0. Data hygiene\n")
    P("| series | events in history | with print | with >= 1 frame | rungs/event min-median-max | print vs rung result: disagree (print > K) / ties (print == K) | rungs without res | events whose rungs disagree on print or close | first close | last close (events with frames) |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    for s in SERIES:
        es = sorted(e for e in ev if ev[e]["series"] == s)
        nr = [len(ev[e]["rungs"]) for e in es]
        dis = ties = nores = inc = 0
        for e in es:
            E = ev[e]
            if len(E["closes"]) > 1 or len(E["vs"]) > 1:
                inc += 1
            for r in E["rungs"].values():
                if r["res"] is None:
                    nores += 1
                    continue
                if E["print"] is None or r["K"] is None:
                    continue
                if E["print"] == r["K"]:
                    ties += 1
                if (E["print"] > r["K"]) != (r["res"] == 1.0):
                    dis += 1
        wf = [e for e in es if e in frames]
        cl = sorted(ev[e]["close"] for e in wf)
        fm = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d") if t else "-"
        P(f"| {s} | {len(es)} | {sum(1 for e in es if ev[e]['print'] is not None)} | {len(wf)} | {min(nr)}-{int(statistics.median(nr))}-{max(nr)} | {dis} / {ties} | {nores} | {inc} | "
          f"{fm(cl[0]) if cl else '-'} | {fm(cl[-1]) if cl else '-'} |")
    P("")
    # quote hygiene over all relevant records
    crossed = onesided = tot = 0
    same = comp = 0
    postclose = 0
    for eid, fl in frames.items():
        for i, (ts, d) in enumerate(fl):
            if ts > ev[eid]["close"] + 1:
                postclose += 1
            for m in d.values():
                tot += 1
                if m.get("yb") is None or m.get("ya") is None:
                    onesided += 1
                elif m["ya"] < m["yb"]:
                    crossed += 1
            if i > 0 and abs(ts - fl[i - 1][0] - 3600.0) < 1:
                prev = fl[i - 1][1]
                for k, m in d.items():
                    if k in prev and m.get("yb") is not None and m.get("ya") is not None and prev[k].get("yb") is not None and prev[k].get("ya") is not None:
                        comp += 1
                        if m["yb"] == prev[k]["yb"] and m["ya"] == prev[k]["ya"]:
                            same += 1
    ties_l = []
    for e in sorted(ev):
        E = ev[e]
        for i, r in sorted(E["rungs"].items()):
            if E["print"] is not None and r["K"] is not None and E["print"] == r["K"]:
                ties_l.append(f"{e[2:]} print {E['print']} = strike {r['K']} res {r['res']}")
    P("- print equal to a strike (tie): " + ("; ".join(ties_l) if ties_l else "none") + ". A rung is YES iff print > K strictly in every other case (0 disagreements above).")
    P("- events with a print and rungs but no frame (not scorable): per series " + ", ".join(
        f"{s} {sum(1 for e in ev if ev[e]['series'] == s and e not in frames)}" for s in SERIES)
      + "; earliest close without a frame " + min([datetime.datetime.fromtimestamp(ev[e]["close"], datetime.timezone.utc).strftime("%Y-%m-%d") for e in ev if e not in frames] or ["none"])
      + ", latest " + max([datetime.datetime.fromtimestamp(ev[e]["close"], datetime.timezone.utc).strftime("%Y-%m-%d") for e in ev if e not in frames] or ["none"]) + ".")
    sk = [f"{e[2:]} h{h} ({R[e][h]['skip']})" for e in sorted(R) for h in HORIZONS if R[e][h].get("skip")]
    P("- scorable events skipped at a horizon (no frame at or before close - h, or older than 90 min beyond): " + (", ".join(sk) if sk else "none") + ".")
    P(f"- rung records in frames of the four series: {tot}; one-sided (no yb or no ya): {onesided} ({100.0 * onesided / max(tot, 1):.1f}%); crossed (ya < yb): {crossed}; frames of an event stamped after its close: {postclose}.")
    P(f"- staleness: of {comp} rung records whose previous hourly frame also quotes it two-sided, {same} ({100.0 * same / max(comp, 1):.1f}%) have yb and ya both unchanged from the previous hour.")
    P("")
    P("| series | h | events | frame none | frame > 90 min away | frame used | mean frame age beyond h (min) | two-sided rungs med [min,max] | filtered rungs med [min,max] | >= 5 filtered | >= 5 two-sided | monotonicity violations / adjacent pairs (events with >= 1) |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in SERIES:
        for h in HORIZONS:
            es = [e for e in sorted(ev) if ev[e]["series"] == s and e in R]
            recs = [R[e][h] for e in es]
            none = sum(1 for r in recs if r.get("skip") == "none")
            gap = sum(1 for r in recs if r.get("skip") == "gap")
            used = [r for r in recs if r.get("skip") is None]
            age = [r["hh"] * 60 - h * 60 for r in used]
            tw = [r["n_two"] for r in used]
            fl = [r["n_flt"] for r in used]
            mv = sum(r["mono_viol"] for r in used)
            mp = sum(r["mono_pairs"] for r in used)
            me = sum(1 for r in used if r["mono_viol"] > 0)
            rng = lambda v: f"{int(statistics.median(v))} [{min(v)},{max(v)}]" if v else "-"
            P(f"| {s} | {h} | {len(es)} | {none} | {gap} | {len(used)} | {f2(float(np.mean(age)), 0) if age else '-'} | {rng(tw)} | {rng(fl)} | "
              f"{sum(1 for x in fl if x >= 5)} | {sum(1 for x in tw if x >= 5)} | {mv} / {mp} ({me}) |")
    P("")
    P("| series | h | PIT fits | at a bound (excluded) | where | 4-start beat the 0.003 start | median implied sd (log, to close) | median implied annualised vol |")
    P("|---|---|---|---|---|---|---|---|")
    for s in SERIES:
        for h in HORIZONS:
            fits = [(e, R[e][h]["fit"], R[e][h]["hh"]) for e in sorted(ev) if ev[e]["series"] == s and e in R and R[e][h].get("fit")]
            atb = [(e, f) for e, f, _ in fits if f["atbound"]]
            mb = sum(1 for _, f, _ in fits if f["multi_better"])
            inter = [(f["sd"], hh) for _, f, hh in fits if not f["atbound"]]
            msd = statistics.median([x[0] for x in inter]) if inter else None
            mv = statistics.median([x[0] * math.sqrt(8760.0 / x[1]) for x in inter]) if inter else None
            where = ", ".join(f"{e.split('-')[-1] if False else e[2:]} (L {f['L']:.4g}, sd {f['sd']:.4g})" for e, f in atb)
            P(f"| {s} | {h} | {len(fits)} | {len(atb)} | {where or '-'} | {mb} | {f2(msd, 5) if msd else '-'} | {f2(mv, 3) if mv else '-'} |")
    P("")

    # ---------------- Question 1
    P("## 1. PIT: width and centre of the ladder-implied lognormal\n")
    P("z = (ln print - ln L) / sd. mean z > 0: the print is above the ladder centre. std z = 1 means the width is right; > 1: the ladder is too narrow (tails underpriced). "
      "t is over independent clusters (daily rows: UTC day, so gold and silver daily share one cluster; weekly rows: the weekly close). Cluster = event on the single-series rows. "
      "Coverage nominal 0.68 / 0.90. Verdict per the pre-registered rule (bar %.2f; `candidate` needs >= 30 clusters)." % BAR)
    P("")
    P("| row | h | events | clusters | mean z | t | p | std z [95% CI] | mean z^2 (t vs 1) | cov 68% | cov 90% | verdict |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|")
    pit_cells = {}
    for row, ss in ROWS.items():
        for h in HORIZONS:
            items, zs = [], []
            for eid, e in sorted(ev.items()):
                if e["series"] not in ss or eid not in R:
                    continue
                r = R[eid][h]
                if r.get("z") is None:
                    continue
                zs.append(r["z"])
                items.append((key_of(row, e, eid), e["close"], [r["z"]]))
            cl = clusters(items)
            st = cstats([v for _, _, v in cl])
            pit_cells[(row, h)] = (cl, st, items)
            n = len(zs)
            if n >= 2:
                sdz = float(np.std(zs, ddof=1))
                lo = sdz * math.sqrt((n - 1) / sps.chi2.ppf(0.975, n - 1))
                hi = sdz * math.sqrt((n - 1) / sps.chi2.ppf(0.025, n - 1))
                z2 = cstats([v for _, _, v in clusters([(k, c, [x ** 2]) for k, c, vv in items for x in vv])])
                z2t = (z2["mean"] - 1) / (z2["sd"] / math.sqrt(z2["n"])) if z2["sd"] and z2["n"] > 1 else None
                c68 = sum(1 for x in zs if abs(x) <= Z68) / n
                c90 = sum(1 for x in zs if abs(x) <= Z90) / n
                P(f"| {row} | {h} | {n} | {st['n']} | {f1(st['mean'])} | {f1(st['t'])} | {f2(st['p'], 3)} | {sdz:.2f} [{lo:.2f}, {hi:.2f}] | {z2['mean']:.2f} ({f1(z2t)}) | {c68:.2f} | {c90:.2f} | {verdict(st, False)} |")
            else:
                P(f"| {row} | {h} | {n} | {st['n']} | {f1(st['mean'])} | - | - | - | - | - | - | unproven |")
    P("")
    P("### 1b. Signed centre gap L - print and split-half by date (first floor(n/2) clusters by close vs the rest)\n")
    P("| row | h | clusters | mean gap $ (t) | sd $ | mean gap bp of print (t) | z first half (n) | z second half (n) | gap bp first half | gap bp second half |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    for row, ss in ROWS.items():
        for h in HORIZONS:
            cl, st, items = pit_cells[(row, h)]
            g_items, b_items = [], []
            for eid, e in sorted(ev.items()):
                if e["series"] not in ss or eid not in R:
                    continue
                r = R[eid][h]
                if r.get("gap") is None:
                    continue
                g_items.append((key_of(row, e, eid), e["close"], [r["gap"]]))
                b_items.append((key_of(row, e, eid), e["close"], [r["gap_bp"]]))
            gcl, bcl = clusters(g_items), clusters(b_items)
            gs = cstats([v for _, _, v in gcl])
            bs = cstats([v for _, _, v in bcl])
            za, zb = halves(cl)
            ba, bb = halves(bcl)
            gtxt = f"{f1(gs['mean'])} ({f1(gs['t'])})" if row in SERIES else "n/a (mixed metals)"
            sdtxt = f2(gs["sd"]) if row in SERIES else "-"
            P(f"| {row} | {h} | {gs['n']} | {gtxt} | {sdtxt} | {f1(bs['mean'], 1)} ({f1(bs['t'])}) | {f1(float(np.mean(za))) if za else '-'} ({len(za)}) | "
              f"{f1(float(np.mean(zb))) if zb else '-'} ({len(zb)}) | {f1(float(np.mean(ba)), 1) if ba else '-'} | {f1(float(np.mean(bb)), 1) if bb else '-'} |")
    P("")
    P("### 1c. Gold-silver daily z on the same day (descriptive: why the two are pooled by day)\n")
    P("| h | days with both | Pearson r | mean z gold | mean z silver |")
    P("|---|---|---|---|---|")
    for h in HORIZONS:
        g = {}
        sv = {}
        for eid, e in ev.items():
            if eid not in R or R[eid][h].get("z") is None:
                continue
            k = key_of("DAILY", e, eid)
            if e["series"] == "KXGOLDD":
                g[k] = R[eid][h]["z"]
            elif e["series"] == "KXSILVERD":
                sv[k] = R[eid][h]["z"]
        both = sorted(set(g) & set(sv))
        if len(both) >= 3:
            a = [g[k] for k in both]
            b = [sv[k] for k in both]
            P(f"| {h} | {len(both)} | {np.corrcoef(a, b)[0, 1]:+.2f} | {f1(float(np.mean(a)))} | {f1(float(np.mean(b)))} |")
        else:
            P(f"| {h} | {len(both)} | - | - | - |")
    P("")

    # ---------------- scorer bias
    P("## 2. The scorer's calibration bias on the history (mean over two-sided rungs of res - mid, cents; >= 3 rungs; mean over clusters)\n")
    P("The 9-event note found +14.4c at 120 min (t +3.39, gold daily, silver daily and gold weekly). Here the same statistic on the history frame at h = 2 and the other horizons.")
    P("")
    P("| row | h | events | clusters | mean bias c | sd | t | p | first half (n) | second half (n) | verdict |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for row, ss in ROWS.items():
        for h in HORIZONS:
            items = []
            for eid, e in sorted(ev.items()):
                if e["series"] not in ss or eid not in R:
                    continue
                r = R[eid][h]
                if r.get("bias") is None:
                    continue
                items.append((key_of(row, e, eid), e["close"], [r["bias"]]))
            cl = clusters(items)
            st = cstats([v for _, _, v in cl])
            a, b = halves(cl)
            P(f"| {row} | {h} | {len(items)} | {st['n']} | {f1(st['mean'], 1)} | {f2(st['sd'], 1)} | {f1(st['t'])} | {f2(st['p'], 3)} | "
              f"{f1(float(np.mean(a)), 1) if a else '-'} ({len(a)}) | {f1(float(np.mean(b)), 1) if b else '-'} ({len(b)}) | {verdict(st, False)} |")
    P("")

    # ---------------- Question 2
    loo_tables = {}
    for var, title in (("loo_S", "3. Leave-one-out ladder entries, LOO-S (scorer rung set: every two-sided rung, >= 5), margin 0.05"),
                       ("loo_F", "4. Leave-one-out ladder entries, LOO-F (rungs with spread <= 0.10 and mid in [0.02, 0.98], >= 5), margin 0.05")):
        P(f"## {title}\n")
        P("Taker entry on the held-out rung at the touch (assumed fill): YES if fair - ask - fee >= margin, NO if (1 - fair) - na - fee >= margin; P&L per contract = payoff - cost - fee, held to settlement, cents. "
          "Cluster P&L = mean over all entries in the cluster; mean / sd / t over clusters with entries. `eligible` = clusters with a frame holding >= 5 rungs.")
        P("")
        P("| row | h | eligible clusters | held-out rungs evaluated | entries at >= 1c | entries at 5c | NO share | clusters with entries | mean P&L c / contract | sd (clusters) | t | p | first half (n) | second half (n) | verdict |")
        P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for row, ss in ROWS.items():
            for h in HORIZONS:
                items, elig, nent, nno, neval, n1c = [], set(), 0, 0, 0, 0
                for eid, e in sorted(ev.items()):
                    if e["series"] not in ss or eid not in R:
                        continue
                    r = R[eid][h]
                    if r.get(var) is None:
                        continue
                    elig.add(key_of(row, e, eid))
                    neval += r[var + "_n"]
                    n1c += len(r[var])
                    en = [x for x in r[var] if x[0] >= MARGIN]
                    nent += len(en)
                    nno += sum(1 for x in en if x[2] == "N")
                    if en:
                        items.append((key_of(row, e, eid), e["close"], [x[1] for x in en]))
                cl = clusters(items)
                st = cstats([v for _, _, v in cl])
                a, b = halves(cl)
                loo_tables[(var, row, h)] = (st, nent, len(elig))
                P(f"| {row} | {h} | {len(elig)} | {neval} | {n1c} | {nent} | {f2(nno / nent, 2) if nent else '-'} | {st['n']} | {f1(st['mean'])} | {f2(st['sd'], 1)} | {f1(st['t'])} | {f2(st['p'], 3)} | "
                  f"{f1(float(np.mean(a))) if a else '-'} ({len(a)}) | {f1(float(np.mean(b))) if b else '-'} ({len(b)}) | {verdict(st, True)} |")
        P("")
    P("## 5. Margin sensitivity, LOO-S (descriptive only, no verdict): entries / clusters with entries / mean P&L c (t)\n")
    P("| row | h | 1c | 3c | 5c |")
    P("|---|---|---|---|---|")
    for row, ss in ROWS.items():
        for h in HORIZONS:
            cells = []
            for mg in MARGINS:
                items, nent = [], 0
                for eid, e in sorted(ev.items()):
                    if e["series"] not in ss or eid not in R:
                        continue
                    r = R[eid][h]
                    if r.get("loo_S") is None:
                        continue
                    en = [x for x in r["loo_S"] if x[0] >= mg]
                    nent += len(en)
                    if en:
                        items.append((key_of(row, e, eid), e["close"], [x[1] for x in en]))
                st = cstats([v for _, _, v in clusters(items)])
                cells.append(f"{nent} / {st['n']} / {f1(st['mean'])} ({f1(st['t'])})" if st["n"] else f"{nent} / 0 / -")
            P(f"| {row} | {h} | {cells[0]} | {cells[1]} | {cells[2]} |")
    P("")

    # ---------------- verdict census
    P("## 6. Verdict census over the confirmatory cells\n")
    cnt = collections.Counter()
    best = []
    for row in ROWS:
        for h in HORIZONS:
            cl, st, _ = pit_cells[(row, h)]
            cnt[("mean z", verdict(st, False))] += 1
            if st["t"] is not None:
                best.append((abs(st["t"]), f"mean z {row} h{h} (n={st['n']})", st["t"]))
    for row, ss in ROWS.items():
        for h in HORIZONS:
            items = []
            for eid, e in sorted(ev.items()):
                if e["series"] in ss and eid in R and R[eid][h].get("bias") is not None:
                    items.append((key_of(row, e, eid), e["close"], [R[eid][h]["bias"]]))
            st = cstats([v for _, _, v in clusters(items)])
            cnt[("bias", verdict(st, False))] += 1
            if st["t"] is not None:
                best.append((abs(st["t"]), f"bias {row} h{h} (n={st['n']})", st["t"]))
    for var in ("loo_S", "loo_F"):
        for row in ROWS:
            for h in HORIZONS:
                st = loo_tables[(var, row, h)][0]
                cnt[(var, verdict(st, True))] += 1
                if st["t"] is not None:
                    best.append((abs(st["t"]), f"{var} {row} h{h} (n={st['n']})", st["t"]))
    P("| statistic | candidate | unproven | no edge |")
    P("|---|---|---|---|")
    for s in ("mean z", "bias", "loo_S", "loo_F"):
        P(f"| {s} | {cnt[(s, 'candidate')]} | {cnt[(s, 'unproven')]} | {cnt[(s, 'no edge')]} |")
    P("")
    best.sort(reverse=True)
    P("Largest |t| over the confirmatory cells (bar %.2f; clusters needed >= 30):" % BAR)
    P("")
    for a, lab, t in best[:8]:
        P(f"- {lab}: t {t:+.2f}")
    P("")
    print("\n".join(out))


if __name__ == "__main__":
    main()
