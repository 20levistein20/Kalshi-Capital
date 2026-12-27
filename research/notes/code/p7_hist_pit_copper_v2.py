#!/usr/bin/env python3
"""P7 quant: ladder PIT / width / centre calibration, leave-one-out ladder entries, and the copper-perp drift split on Kalshi's own
history (KXCOPPERD, KXCOPPERW; hourly closing quotes), plus the recorded frames (2026-12-19 on) as a labelled out-of-sample sample.

DECLARED FORK of research/notes/code/p6_hist_pit.py (desk P6, gold and silver, 2026-12-25), per FUND.md section 1.4: the look-ahead guard,
the fee check against engine.fees, loo_fair (verbatim), the event clustering, the cstats / halves / verdict machinery and the verdict rule
are P6's. Changes, all declared in research/notes/p7-hist-pit-copper-2026-12-25.prereg.txt (written before any outcome statistic):
 - series KXCOPPERD / KXCOPPERW, rows DAILY / WEEKLY / ALL; every row clusters by the UTC date of the close (a daily and a weekly that share a close are ONE cluster);
 - the PIT fit uses K_eff = K + 0.005 (2-dp settle, YES iff print > K strictly); the raw-K fit is printed as a descriptive sensitivity; LOO stays on raw K (scorer verbatim);
 - rungs without a result stay in the fit and are skipped in scoring (recorded sample);
 - 6 statistics (S1 mean z, S2 width, S3 scorer bias, S4 LOO-S, S5 LOO-F, S6 centre error net of the perp's own move) -> 72 confirmatory cells;
 - the copper perp (data/cache/perp_candles.json, KXCOPPERPERP, hourly candles, USD/lb) for the drift / mispricing split; the half-session split; sample B.
Read-only, deterministic, numpy + scipy, prints markdown.   Run from anywhere:  python3 -I research/notes/code/p7_hist_pit_copper.py > research/notes/p7_hist_pit_copper.out.txt
Reads only data/ through engine.panel (history_markets, prints, history_frames, frames, outcomes), engine.fees and data/cache/perp_candles.json. Writes nothing.

Caveats carried by every history number: yb / ya are the CLOSING quotes of the hour (one quote an hour), sizes are 0 (depth unknown, a taker fill at the touch is an
ASSUMPTION), no perps in those frames (the perp comes from the candle file), a rung with no candle that hour is absent.
"""
import bisect
import calendar
import collections
import datetime
import json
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
SERIES = ("KXCOPPERD", "KXCOPPERW")
ROWS = {"DAILY": ("KXCOPPERD",), "WEEKLY": ("KXCOPPERW",), "ALL": ("KXCOPPERD", "KXCOPPERW")}
HORIZONS = (2, 4, 8, 24)
MARGINS = (0.01, 0.03, 0.05)
MARGIN = 0.05
MAXGAP = 5400.0
SHIFT = 0.005                       # K_eff = K + 0.005: YES iff the 2-dp print is strictly above K
SD_LO, SD_HI = 5e-4, 0.2
Z68, Z90 = float(sps.norm.ppf(0.84)), float(sps.norm.ppf(0.95))
FUND_BAR = 3.34
STATS = ("S1 mean z", "S2 width", "S3 bias", "S4 LOO-S", "S5 LOO-F", "S6 net of perp")
N_CONF = len(ROWS) * len(HORIZONS) * len(STATS)
BONF = float(sps.norm.isf(0.05 / (2 * N_CONF)))
BAR = max(FUND_BAR, BONF)
START_B = float(calendar.timegm((2026, 12, 19, 0, 0, 0)))
PERP_KEY = "KXCOPPERPERP"
FULL_SESSION = (21 * 3600, 22 * 3600)       # UTC seconds of day of a full-session close


def utc(t, fmt="%Y-%m-%d %H:%MZ"):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime(fmt)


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
def load_history():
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


def load_recorded(hist_events):
    """Sample B: events of the two series not in the history, with a print, from panel.frames (2026-12-19 on)."""
    pr = panel.prints(DATA)
    oc = panel.outcomes(DATA)
    ev = {}
    frames = collections.defaultdict(list)
    nfr = 0
    for f in panel.frames(DATA, start=START_B):
        nfr += 1
        per = collections.defaultdict(dict)
        for m in f["markets"]:
            if m.get("series") not in SERIES or m["event"] in hist_events:
                continue
            e = ev.setdefault(m["event"], dict(series=m["series"], close=float(m["close"]), rungs={}, closes=set(), vs=set()))
            st = m.get("strike") or {}
            K = st.get("floor") if st.get("type") == "greater" else None
            r = oc.get(m["id"])
            e["rungs"][m["id"]] = dict(K=K, res=(float(r[0]) if r else None))
            per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            frames[eid].append((float(f["ts"]), d))
    for eid, e in ev.items():
        p = pr.get(eid)
        e["print"] = float(p["v"]) if p and p.get("v") is not None else None
        e["psrc"] = p.get("src") if p else None
        e["closes"].add(e["close"])
    keep = {eid: e for eid, e in ev.items() if e["print"] is not None}
    drop = sorted(eid for eid in ev if eid not in keep)
    fr = {eid: sorted(frames[eid], key=lambda x: x[0]) for eid in keep}
    return keep, fr, dict(nfr=nfr, dropped=drop)


def load_perp():
    c = json.load(open(Path(DATA) / "cache" / "perp_candles.json"))["candles"][PERP_KEY]
    c = sorted(c, key=lambda r: r[0])
    return c, [r[0] + 3600.0 for r in c]


PERP, PERP_END = load_perp()


def perp_at(t):
    """close of the last candle that has ended at or before t; None if that is more than 90 minutes old (closed market / gap)."""
    i = bisect.bisect_right(PERP_END, t) - 1
    if i < 0 or t - PERP_END[i] > MAXGAP:
        return None
    assert PERP_END[i] <= t, "look-ahead guard (perp)"
    return float(PERP[i][4])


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
    """rg: list of frame records sorted by strike, all two-sided. returns list of (edge, pnl_cents, side). Held-out rungs
    without a result are not scored (the fit still uses them as 'others')."""
    out = []
    mids = [(m["_K"], (m["yb"] + m["ya"]) / 2) for m in rg]
    for k, m in enumerate(rg):
        o = resmap.get(m["id"])
        if o is None:
            continue
        if passfilter and not filt(m):
            continue
        try:
            fair, _ = loo_fair(mids, k)
        except Exception:
            continue
        NEVAL[0] += 1
        ya = m["ya"]
        na = m["na"] if m.get("na") is not None else 1 - m["yb"]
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
        allr = []
        for i, m in d.items():
            r = e["rungs"].get(i)
            if r is None or r["K"] is None:
                continue
            mm = dict(m)
            mm["_K"] = float(r["K"])
            allr.append(mm)
        allr.sort(key=lambda m: m["_K"])
        two = [m for m in allr if two_sided(m)]
        flt = [m for m in two if filt(m)]
        rec["n_all"], rec["n_two"], rec["n_flt"] = len(allr), len(two), len(flt)
        # bias (scorer): >= 3 two-sided rungs with a result
        sc = [m for m in two if resmap.get(m["id"]) is not None]
        if len(sc) >= 3:
            rec["bias"] = float(np.mean([resmap[m["id"]] - (m["yb"] + m["ya"]) / 2 for m in sc])) * 100.0
        rec["mono_viol"] = sum(1 for a, b in zip(two, two[1:]) if (b["yb"] + b["ya"]) / 2 > (a["yb"] + a["ya"]) / 2 + 1e-9)
        rec["mono_pairs"] = max(0, len(two) - 1)
        # PIT: primary on K_eff = K + 0.005, sensitivity on raw K
        if len(flt) >= 5 and e["print"] is not None:
            Ks = [m["_K"] for m in flt]
            ms = [(m["yb"] + m["ya"]) / 2 for m in flt]
            f = fit_ladder([k + SHIFT for k in Ks], ms)
            rec["fit"] = f
            lp = math.log(e["print"])
            if not f["atbound"]:
                rec["sd"] = f["sd"]
                rec["e"] = lp - math.log(f["L"])
                rec["z"] = rec["e"] / f["sd"]
                rec["gap"] = f["L"] - e["print"]
                rec["gap_bp"] = (f["L"] - e["print"]) / e["print"] * 1e4
                pf, pc = perp_at(ts), perp_at(e["close"])
                if pf is not None and pc is not None:
                    rec["M"] = math.log(pc / pf)
                    rec["O"] = math.log(pf / f["L"])
                    rec["B"] = lp - math.log(pc)
                    rec["pf_over_L"] = pf / f["L"]
            fr_ = fit_ladder(Ks, ms)
            rec["fit_raw"] = fr_
            if not fr_["atbound"]:
                rec["z_raw"] = (lp - math.log(fr_["L"])) / fr_["sd"]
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


def key_of(e):
    return utc(e["close"], "%Y-%m-%d")


def f1(x, nd=2):
    if x is None:
        return "-"
    if isinstance(x, float) and math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return f"{x:+.{nd}f}"


def f2(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def half_session(e):
    return (e["close"] % 86400) not in FULL_SESSION


def items_for(ev, R, ss, h, getter):
    items = []
    for eid, e in sorted(ev.items()):
        if e["series"] not in ss or eid not in R:
            continue
        v = getter(R[eid][h])
        if v is None:
            continue
        items.append((key_of(e), e["close"], v if isinstance(v, list) else [v]))
    return items


def cell_stat(S, ev, R, ss, h):
    """returns (stat dict, clusters list) for confirmatory statistic S."""
    if S == "S1 mean z":
        cl = clusters(items_for(ev, R, ss, h, lambda r: r.get("z")))
    elif S == "S2 width":
        cl = clusters(items_for(ev, R, ss, h, lambda r: None if r.get("z") is None else r["z"] ** 2 - 1.0))
    elif S == "S3 bias":
        cl = clusters(items_for(ev, R, ss, h, lambda r: r.get("bias")))
    elif S in ("S4 LOO-S", "S5 LOO-F"):
        var = "loo_S" if S == "S4 LOO-S" else "loo_F"
        cl = clusters(items_for(ev, R, ss, h, lambda r: ([x[1] for x in r[var] if x[0] >= MARGIN] or None) if r.get(var) is not None else None))
    else:
        cl = clusters(items_for(ev, R, ss, h, lambda r: None if r.get("M") is None else 1e4 * (r["e"] - r["M"])))
    return cstats([v for _, _, v in cl]), cl


# ------------------------------------------------------------------ main
def main():
    ev, frames, finfo = load_history()
    evB, framesB, binfo = load_recorded(set(ev))
    out = []
    P = out.append
    P("# P7 copper: history PIT / width / centre calibration, leave-one-out ladder entries and the copper-perp drift split (script p7_hist_pit_copper.py)\n")
    P("Design: research/notes/p7-hist-pit-copper-2026-12-25.prereg.txt (written before any outcome statistic). A declared fork of research/notes/code/p6_hist_pit.py. Read-only, deterministic.")
    P("CAVEATS (history sample A): `yb`/`ya` are the CLOSING best bid / ask of that hour (one quote an hour); sizes are 0 so depth is unknown and a taker fill at the touch is an ASSUMPTION; "
      "no perps in those frames (the perp is the hourly candle file); a rung with no candle in the hour is absent from the frame (not carried forward).\n")
    P(f"fee self-check: {check_fee()} of 99 prices differ between the scorer's formula and engine.fees.kalshi_fee(p, 100)/100 (0 expected).")
    P(f"history frames read: {finfo['nfr']} (first {utc(finfo['first'])}, last {utc(finfo['last'])}); frames with ts off the hour: {finfo['offhour']}; duplicate market records inside a frame (copper): {finfo['dup']}.")
    P(f"perp candles {PERP_KEY}: {len(PERP)} hourly candles, first open {utc(PERP[0][0])}, last open {utc(PERP[-1][0])}; price unit USD/lb (see the unit check in section 6).")
    P(f"confirmatory cells = {len(ROWS)} rows x {len(HORIZONS)} horizons x {len(STATS)} statistics = {N_CONF}; fund bar t >= {FUND_BAR}; two-sided normal Bonferroni bar for {N_CONF} cells at 5% = {BONF:.2f}; bar applied = {BAR:.2f}.")
    P(f"effective strike K_eff = K + {SHIFT} for the PIT fit (2-dp settle, YES iff print > K strictly); LOO on raw K (scorer verbatim). Clusters are UTC dates of the close in every row.\n")

    R = {}
    for eid in sorted(ev):
        if eid in frames and ev[eid]["print"] is not None:
            R[eid] = per_event(eid, ev[eid], frames[eid])
    RB = {eid: per_event(eid, evB[eid], framesB[eid]) for eid in sorted(evB) if eid in framesB}

    # ---------------- hygiene
    P("## 0. Data hygiene (sample A, history)\n")
    P("| series | events in history | with print | with >= 1 frame | rungs/event min-median-max | median strike step (cents) | print vs rung result: disagree (print > K) / ties (print == K) / ties resolved YES | rungs without res | events whose rungs disagree on print or close | first close | last close (events with frames) |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for s in SERIES:
        es = sorted(e for e in ev if ev[e]["series"] == s)
        nr = [len(ev[e]["rungs"]) for e in es]
        dis = ties = tyes = nores = inc = 0
        steps = []
        for e in es:
            E = ev[e]
            if len(E["closes"]) > 1 or len(E["vs"]) > 1:
                inc += 1
            ks = sorted(r["K"] for r in E["rungs"].values() if r["K"] is not None)
            steps.extend(round((b - a) * 100.0, 4) for a, b in zip(ks, ks[1:]))
            for r in E["rungs"].values():
                if r["res"] is None:
                    nores += 1
                    continue
                if E["print"] is None or r["K"] is None:
                    continue
                if E["print"] == r["K"]:
                    ties += 1
                    if r["res"] == 1.0:
                        tyes += 1
                if (E["print"] > r["K"]) != (r["res"] == 1.0):
                    dis += 1
        wf = [e for e in es if e in frames]
        cl = sorted(ev[e]["close"] for e in wf)
        P(f"| {s} | {len(es)} | {sum(1 for e in es if ev[e]['print'] is not None)} | {len(wf)} | {min(nr)}-{int(statistics.median(nr))}-{max(nr)} | {statistics.median(steps):.2f} | {dis} / {ties} / {tyes} | {nores} | {inc} | "
          f"{utc(cl[0], '%Y-%m-%d') if cl else '-'} | {utc(cl[-1], '%Y-%m-%d') if cl else '-'} |")
    P("")
    shared_wf = collections.Counter(key_of(ev[e]) for e in R)
    P(f"- UTC dates that carry both a daily and a weekly close (history, all events): {sum(1 for k in set(key_of(e) for e in ev.values() if e['series'] == 'KXCOPPERD') & set(key_of(e) for e in ev.values() if e['series'] == 'KXCOPPERW'))}; "
      f"exact shared close minutes: {len(set(e['close'] for e in ev.values() if e['series'] == 'KXCOPPERD') & set(e['close'] for e in ev.values() if e['series'] == 'KXCOPPERW'))}; "
      f"events with frames {len(R)} on {len(shared_wf)} distinct close dates.")
    hs = sorted((ev[e]["close"], e) for e in ev if half_session(ev[e]))
    P("- half-session closes in the history (UTC time of day not 21:00 or 22:00): " + (", ".join(f"{e[2:]} {utc(c)}" + (" (frames)" if e in R else " (no frames)") for c, e in hs) or "none") + ".")
    P("- weekday of the close (UTC) of events with frames: " + "; ".join(
        s_ + " " + ", ".join(f"{d} {sum(1 for e in R if ev[e]['series'] == s_ and utc(ev[e]['close'], '%a') == d)}" for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")) for s_ in SERIES) + ".")
    ties_l = []
    for e in sorted(ev):
        E = ev[e]
        for i, r in sorted(E["rungs"].items()):
            if E["print"] is not None and r["K"] is not None and E["print"] == r["K"]:
                ties_l.append(f"{e[2:]} print {E['print']} = strike {r['K']} res {r['res']}")
    P("- print equal to a strike (tie): " + (str(len(ties_l)) + ": " + "; ".join(ties_l) if ties_l else "none") + ".")
    nof = [e for e in ev if e not in frames]
    P("- events with a print and rungs but no frame (not scorable): per series " + ", ".join(f"{s} {sum(1 for e in nof if ev[e]['series'] == s)}" for s in SERIES)
      + ("; earliest close without a frame " + utc(min(ev[e]["close"] for e in nof), "%Y-%m-%d") + ", latest " + utc(max(ev[e]["close"] for e in nof), "%Y-%m-%d") + "." if nof else "; none (every event has a frame)."))
    sk = [f"{e[2:]} h{h} ({R[e][h]['skip']})" for e in sorted(R) for h in HORIZONS if R[e][h].get("skip")]
    P("- scorable events skipped at a horizon (no frame at or before close - h, or older than 90 min beyond): " + (", ".join(sk) if sk else "none") + ".")
    crossed = onesided = tot = same = comp = postclose = 0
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
    P(f"- rung records in frames of the two series: {tot}; one-sided (no yb or no ya): {onesided} ({100.0 * onesided / max(tot, 1):.1f}%); crossed (ya < yb): {crossed}; frames of an event stamped after its close: {postclose}.")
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
    P("| series | h | PIT fits (K_eff) | at a bound (excluded) | where | 4-start beat the 0.003 start | median implied sd (log, to close) | median implied annualised vol |")
    P("|---|---|---|---|---|---|---|---|")
    for s in SERIES:
        for h in HORIZONS:
            fits = [(e, R[e][h]["fit"], R[e][h]["hh"]) for e in sorted(ev) if ev[e]["series"] == s and e in R and R[e][h].get("fit")]
            atb = [(e, f) for e, f, _ in fits if f["atbound"]]
            mb = sum(1 for _, f, _ in fits if f["multi_better"])
            inter = [(f["sd"], hh) for _, f, hh in fits if not f["atbound"]]
            msd = statistics.median([x[0] for x in inter]) if inter else None
            mv = statistics.median([x[0] * math.sqrt(8760.0 / x[1]) for x in inter]) if inter else None
            where = ", ".join(f"{e[2:]} (L {f['L']:.4g}, sd {f['sd']:.4g})" for e, f in atb)
            P(f"| {s} | {h} | {len(fits)} | {len(atb)} | {where or '-'} | {mb} | {f2(msd, 5) if msd else '-'} | {f2(mv, 3) if mv else '-'} |")
    P("")
    P(f"Sample B (recorded frames from {utc(START_B)}): frames read {binfo['nfr']}; events of the two series not in the history with a print: {len(evB)} "
      f"({', '.join(e[2:] for e in sorted(evB))}); dropped for no print: {', '.join(x[2:] for x in binfo['dropped']) or 'none'}; "
      f"rungs listed {sum(len(e['rungs']) for e in evB.values())}, without a result {sum(1 for e in evB.values() for r in e['rungs'].values() if r['res'] is None)}; "
      f"print vs result disagreements {sum(1 for e in evB.values() for r in e['rungs'].values() if r['res'] is not None and r['K'] is not None and (e['print'] > r['K']) != (r['res'] == 1.0))}; "
      f"ties {sum(1 for e in evB.values() for r in e['rungs'].values() if r['K'] is not None and e['print'] == r['K'])}; "
      f"dates with both series {len(set(key_of(e) for e in evB.values() if e['series'] == 'KXCOPPERD') & set(key_of(e) for e in evB.values() if e['series'] == 'KXCOPPERW'))}; "
      f"exact shared close minutes {len(set(e['close'] for e in evB.values() if e['series'] == 'KXCOPPERD') & set(e['close'] for e in evB.values() if e['series'] == 'KXCOPPERW'))}; "
      f"events also in the history: {len(set(evB) & set(ev))}.")
    P("")

    # ---------------- Question 1
    P("## 1. PIT: width and centre of the ladder-implied lognormal (confirmatory S1 mean z and S2 width)\n")
    P("z = (ln print - ln L) / sd on the K_eff = K + 0.005 fit. mean z > 0: the print is above the ladder centre. std z = 1: the width is right; > 1: the ladder is too narrow (tails underpriced). "
      "t is over independent clusters (UTC date of the close). S2 = cluster means of z^2 - 1, t against 0 (i.e. mean z^2 against 1; crude and heavy-tailed). Coverage nominal 0.68 / 0.90. Verdict per the pre-registered rule (bar %.2f; `candidate` needs >= 30 clusters)." % BAR)
    P("")
    P("| row | h | events | clusters | mean z | t | p | verdict S1 | std z [95% CI, chi-square, independent events] | mean z^2 | S2 t (z^2 vs 1) | verdict S2 | cov 68% | cov 90% |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    pit_cells = {}
    for row, ss in ROWS.items():
        for h in HORIZONS:
            zs = [R[eid][h]["z"] for eid, e in sorted(ev.items()) if e["series"] in ss and eid in R and R[eid][h].get("z") is not None]
            st, cl = cell_stat("S1 mean z", ev, R, ss, h)
            st2, cl2 = cell_stat("S2 width", ev, R, ss, h)
            pit_cells[(row, h)] = (cl, st)
            n = len(zs)
            if n >= 2:
                sdz = float(np.std(zs, ddof=1))
                lo = sdz * math.sqrt((n - 1) / sps.chi2.ppf(0.975, n - 1))
                hi = sdz * math.sqrt((n - 1) / sps.chi2.ppf(0.025, n - 1))
                c68 = sum(1 for x in zs if abs(x) <= Z68) / n
                c90 = sum(1 for x in zs if abs(x) <= Z90) / n
                z2m = 1.0 + st2["mean"] if st2["mean"] is not None else None
                P(f"| {row} | {h} | {n} | {st['n']} | {f1(st['mean'])} | {f1(st['t'])} | {f2(st['p'], 3)} | {verdict(st, False)} | {sdz:.2f} [{lo:.2f}, {hi:.2f}] | {f2(z2m)} | {f1(st2['t'])} | {verdict(st2, False)} | {c68:.2f} | {c90:.2f} |")
            else:
                P(f"| {row} | {h} | {n} | {st['n']} | {f1(st['mean'])} | - | - | unproven | - | - | - | unproven | - | - |")
    P("")
    P("### 1a. Sensitivity (descriptive): the same fit on raw K (the P6 convention). Mean z, t, std z over events; the rounding term K_eff - K is 0.5 cent, about 9 bp at 5.5\n")
    P("| row | h | events | mean z (raw K) | t | std z (raw K) | mean z (K_eff, primary) | std z (K_eff, primary) |")
    P("|---|---|---|---|---|---|---|---|")
    for row, ss in ROWS.items():
        for h in HORIZONS:
            zr = [(e["close"], key_of(e), R[eid][h]["z_raw"]) for eid, e in sorted(ev.items()) if e["series"] in ss and eid in R and R[eid][h].get("z_raw") is not None]
            zp = [R[eid][h]["z"] for eid, e in sorted(ev.items()) if e["series"] in ss and eid in R and R[eid][h].get("z") is not None]
            cl = clusters([(k, c, [v]) for c, k, v in zr])
            st = cstats([v for _, _, v in cl])
            sdr = float(np.std([v for _, _, v in zr], ddof=1)) if len(zr) > 1 else None
            sdp = float(np.std(zp, ddof=1)) if len(zp) > 1 else None
            P(f"| {row} | {h} | {len(zr)} | {f1(st['mean'])} | {f1(st['t'])} | {f2(sdr)} | {f1(pit_cells[(row, h)][1]['mean'])} | {f2(sdp)} |")
    P("")
    P("### 1b. Signed centre gap L - print (dollars per lb, and basis points of the print) and split-half by date (first floor(n/2) clusters by close vs the rest)\n")
    P("| row | h | clusters | mean gap $ (t) | sd $ | mean gap bp of print (t) | z first half (n) | z second half (n) | gap bp first half | gap bp second half | lag-1 autocorrelation of cluster z |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for row, ss in ROWS.items():
        for h in HORIZONS:
            cl, st = pit_cells[(row, h)]
            gcl = clusters(items_for(ev, R, ss, h, lambda r: r.get("gap")))
            bcl = clusters(items_for(ev, R, ss, h, lambda r: r.get("gap_bp")))
            gs = cstats([v for _, _, v in gcl])
            bs = cstats([v for _, _, v in bcl])
            za, zb = halves(cl)
            ba, bb = halves(bcl)
            zz = [v for _, _, v in cl]
            ac = float(np.corrcoef(zz[:-1], zz[1:])[0, 1]) if len(zz) >= 5 else None
            P(f"| {row} | {h} | {gs['n']} | {f1(gs['mean'], 4)} ({f1(gs['t'])}) | {f2(gs['sd'], 4)} | {f1(bs['mean'], 1)} ({f1(bs['t'])}) | {f1(float(np.mean(za))) if za else '-'} ({len(za)}) | "
              f"{f1(float(np.mean(zb))) if zb else '-'} ({len(zb)}) | {f1(float(np.mean(ba)), 1) if ba else '-'} | {f1(float(np.mean(bb)), 1) if bb else '-'} | {f1(ac)} |")
    P("")

    # ---------------- scorer bias
    P("## 2. S3: the scorer's calibration bias on the history (mean over two-sided rungs of res - mid, cents; >= 3 rungs; mean over clusters)\n")
    P("| row | h | events | clusters | mean bias c | sd | t | p | first half (n) | second half (n) | verdict |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for row, ss in ROWS.items():
        for h in HORIZONS:
            st, cl = cell_stat("S3 bias", ev, R, ss, h)
            nev = sum(1 for eid, e in ev.items() if e["series"] in ss and eid in R and R[eid][h].get("bias") is not None)
            a, b = halves(cl)
            P(f"| {row} | {h} | {nev} | {st['n']} | {f1(st['mean'], 1)} | {f2(st['sd'], 1)} | {f1(st['t'])} | {f2(st['p'], 3)} | "
              f"{f1(float(np.mean(a)), 1) if a else '-'} ({len(a)}) | {f1(float(np.mean(b)), 1) if b else '-'} ({len(b)}) | {verdict(st, False)} |")
    P("")

    # ---------------- Question 2
    loo_tables = {}
    for var, S, title in (("loo_S", "S4 LOO-S", "3. S4: leave-one-out ladder entries, LOO-S (scorer rung set: every two-sided rung, >= 5), margin 0.05"),
                          ("loo_F", "S5 LOO-F", "4. S5: leave-one-out ladder entries, LOO-F (rungs with spread <= 0.10 and mid in [0.02, 0.98], >= 5), margin 0.05")):
        P(f"## {title}\n")
        P("Taker entry on the held-out rung at the touch (assumed fill): YES if fair - ask - fee >= margin, NO if (1 - fair) - na - fee >= margin; P&L per contract = payoff - cost - fee, held to settlement, cents. "
          "Cluster P&L = mean over all entries in the cluster; mean / sd / t over clusters with entries. `eligible` = clusters with a frame holding >= 5 rungs.")
        P("")
        P("| row | h | eligible clusters | held-out rungs evaluated | entries at >= 1c | entries at 5c | NO share | clusters with entries | mean P&L c / contract | sd (clusters) | t | p | first half (n) | second half (n) | verdict |")
        P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for row, ss in ROWS.items():
            for h in HORIZONS:
                elig, nent, nno, neval, n1c = set(), 0, 0, 0, 0
                for eid, e in sorted(ev.items()):
                    if e["series"] not in ss or eid not in R:
                        continue
                    r = R[eid][h]
                    if r.get(var) is None:
                        continue
                    elig.add(key_of(e))
                    neval += r[var + "_n"]
                    n1c += len(r[var])
                    en = [x for x in r[var] if x[0] >= MARGIN]
                    nent += len(en)
                    nno += sum(1 for x in en if x[2] == "N")
                st, cl = cell_stat(S, ev, R, ss, h)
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
                        items.append((key_of(e), e["close"], [x[1] for x in en]))
                st = cstats([v for _, _, v in clusters(items)])
                cells.append(f"{nent} / {st['n']} / {f1(st['mean'])} ({f1(st['t'])})" if st["n"] else f"{nent} / 0 / -")
            P(f"| {row} | {h} | {cells[0]} | {cells[1]} | {cells[2]} |")
    P("")

    # ---------------- copper perp
    P("## 6. The copper perp: drift versus mispricing (S6 confirmatory, decomposition descriptive)\n")
    ratios = [R[eid][h]["pf_over_L"] for eid in sorted(R) for h in HORIZONS if R[eid][h].get("pf_over_L") is not None]
    P(f"Unit check: perp candle close at the frame / ladder centre L over {len(ratios)} event-horizons: median {statistics.median(ratios):.4f}, min {min(ratios):.4f}, max {max(ratios):.4f} (about 1.00 means the perp is in USD/lb like the strikes).")
    mx = 0.0
    for eid in R:
        for h in HORIZONS:
            r = R[eid][h]
            if r.get("M") is not None:
                mx = max(mx, abs(r["e"] - (r["O"] + r["M"] + r["B"])))
    P(f"Identity e = O + M + B (e = ln print - ln L, O = ln(perp at frame / L), M = ln(perp at close / perp at frame), B = ln(print / perp at close)): max |difference| over events = {mx:.2e}.")
    pf_ev = sorted(set(key_of(ev[eid]) for eid in R if any(R[eid][h].get("M") is not None for h in HORIZONS)))
    P(f"Closes with the perp at both ends at some horizon: {len(pf_ev)} dates (the perp history starts {utc(PERP[0][0], '%Y-%m-%d')}); event-horizons with a perp move: {sum(1 for eid in R for h in HORIZONS if R[eid][h].get('M') is not None)} of {sum(1 for eid in R for h in HORIZONS if R[eid][h].get('z') is not None)} with a z.")
    P("")
    P("| row | h | clusters with perp | mean e bp (t) | mean O bp (t) = ladder centre vs perp at frame (sign: perp above L) | mean M bp (t) = perp move frame -> close | mean B bp (t) = print vs perp at close | S6 = mean(e - M) bp | S6 t | S6 p | S6 first half (n) | S6 second half (n) | S6 verdict |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    s6 = {}
    for row, ss in ROWS.items():
        for h in HORIZONS:
            def gq(q):
                return clusters(items_for(ev, R, ss, h, lambda r, q=q: None if r.get("M") is None else 1e4 * r[q]))
            qs = {q: cstats([v for _, _, v in gq(q)]) for q in ("e", "O", "M", "B")}
            st, cl = cell_stat("S6 net of perp", ev, R, ss, h)
            s6[(row, h)] = st
            a, b = halves(cl)
            c = lambda q: f"{f1(qs[q]['mean'], 1)} ({f1(qs[q]['t'])})"
            P(f"| {row} | {h} | {st['n']} | {c('e')} | {c('O')} | {c('M')} | {c('B')} | {f1(st['mean'], 1)} | {f1(st['t'])} | {f2(st['p'], 3)} | "
              f"{f1(float(np.mean(a)), 1) if a else '-'} ({len(a)}) | {f1(float(np.mean(b)), 1) if b else '-'} ({len(b)}) | {verdict(st, False)} |")
    P("")
    P("### 6a. Is the centre error e related to the perp's move M? OLS of e (bp) on M (bp) over cluster means (descriptive); slope 1 = the perp's move is passed one-for-one into the print\n")
    P("| row | h | clusters | slope | se | t (slope = 0) | r | intercept bp | corr(e - M, M) |")
    P("|---|---|---|---|---|---|---|---|---|")
    for row in ("DAILY", "ALL"):
        ss = ROWS[row]
        for h in HORIZONS:
            ecl = {k: v for _, k, v in clusters(items_for(ev, R, ss, h, lambda r: None if r.get("M") is None else 1e4 * r["e"]))}
            mcl = {k: v for _, k, v in clusters(items_for(ev, R, ss, h, lambda r: None if r.get("M") is None else 1e4 * r["M"]))}
            ks = sorted(set(ecl) & set(mcl))
            if len(ks) >= 5:
                x = np.array([mcl[k] for k in ks])
                y = np.array([ecl[k] for k in ks])
                xm, ym = x.mean(), y.mean()
                sxx = float(np.sum((x - xm) ** 2))
                b1 = float(np.sum((x - xm) * (y - ym)) / sxx)
                b0 = float(ym - b1 * xm)
                resid = y - b0 - b1 * x
                se = math.sqrt(float(np.sum(resid ** 2)) / (len(ks) - 2) / sxx)
                r = float(np.corrcoef(x, y)[0, 1])
                rn = float(np.corrcoef(y - x, x)[0, 1])
                P(f"| {row} | {h} | {len(ks)} | {b1:+.3f} | {se:.3f} | {b1 / se:+.2f} | {r:+.2f} | {b0:+.1f} | {rn:+.2f} |")
            else:
                P(f"| {row} | {h} | {len(ks)} | - | - | - | - | - | - |")
    P("")

    # ---------------- half-session
    P("## 7. Half-session closes (descriptive; no test: too few clusters)\n")
    P("Half-session = UTC time of day of the close is not 21:00 or 22:00. z is the K_eff PIT z. Full-session mean z^2 is over events (rows ALL).\n")
    P("| h | full-session events | full mean z^2 | full std z | half-session event | close | z | z^2 | sd (log, to close) | perp window ends at close? |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    for h in HORIZONS:
        full = [R[eid][h]["z"] for eid, e in sorted(ev.items()) if eid in R and not half_session(e) and R[eid][h].get("z") is not None]
        halfs = [(e["close"], eid) for eid, e in ev.items() if eid in R and half_session(e) and R[eid][h].get("z") is not None]
        fm = f"{float(np.mean([z * z for z in full])):.2f}" if full else "-"
        fs = f"{float(np.std(full, ddof=1)):.2f}" if len(full) > 1 else "-"
        if not halfs:
            P(f"| {h} | {len(full)} | {fm} | {fs} | none with a z | - | - | - | - | - |")
        for c, eid in sorted(halfs):
            z = R[eid][h]["z"]
            P(f"| {h} | {len(full)} | {fm} | {fs} | {eid[2:]} | {utc(c)} | {f1(z)} | {z * z:.2f} | {R[eid][h]['sd']:.5f} | {'no (last whole hour <= close)' if c % 3600 else 'yes'} |")
    P("")

    # ---------------- sample B
    P("## 8. Sample B: the recorded frames from 2026-12-19, OUT OF SAMPLE of sample A (descriptive only; no verdicts; not in the confirmatory family)\n")
    P("Clusters = UTC date of the close (the 12-24 daily and weekly share one close and one cluster). Quotes are recorded frames (real time, sizes present), same code, same frame rule (<= close - h, within 90 min). "
      "I had read the earlier P7 notes with these closes' results before writing the pre-registration (disclosed there), so this sample is a labelled description, not a test.\n")
    P("| event | close | h | frame ts | two-sided rungs | filtered rungs | print | L (K_eff fit) | sd | z | bias c | LOO-S entries 5c / P&L c | LOO-F entries 5c / P&L c | M bp | O bp | B bp |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for eid in sorted(RB, key=lambda x: (evB[x]["close"], x)):
        for h in HORIZONS:
            r = RB[eid][h]
            if r.get("skip"):
                P(f"| {eid[2:]} | {utc(evB[eid]['close'])} | {h} | skipped ({r['skip']}) | - | - | - | - | - | - | - | - | - | - | - | - |")
                continue
            ls = [x for x in r.get("loo_S", []) if x[0] >= MARGIN]
            lf = [x for x in r.get("loo_F", []) if x[0] >= MARGIN]
            fit = r.get("fit")
            P(f"| {eid[2:]} | {utc(evB[eid]['close'])} | {h} | {utc(r['ts'])} | {r['n_two']} | {r['n_flt']} | {evB[eid]['print']} | {f2(fit['L'], 4) if fit else '-'} | {f2(fit['sd'], 5) if fit else '-'} | "
              f"{f1(r.get('z'))} | {f1(r.get('bias'), 1)} | {len(ls)} / {f1(float(np.mean([x[1] for x in ls])), 1) if ls else '-'} | {len(lf)} / {f1(float(np.mean([x[1] for x in lf])), 1) if lf else '-'} | "
              f"{f1(1e4 * r['M'], 1) if r.get('M') is not None else '-'} | {f1(1e4 * r['O'], 1) if r.get('O') is not None else '-'} | {f1(1e4 * r['B'], 1) if r.get('B') is not None else '-'} |")
    P("")
    P("| h | clusters with a z | mean z over clusters | mean z^2 | clusters with a bias | mean bias c | clusters with perp | mean (e - M) bp |")
    P("|---|---|---|---|---|---|---|---|")
    for h in HORIZONS:
        zc = clusters(items_for(evB, RB, SERIES, h, lambda r: r.get("z")))
        z2 = clusters(items_for(evB, RB, SERIES, h, lambda r: None if r.get("z") is None else r["z"] ** 2))
        bc = clusters(items_for(evB, RB, SERIES, h, lambda r: r.get("bias")))
        nc = clusters(items_for(evB, RB, SERIES, h, lambda r: None if r.get("M") is None else 1e4 * (r["e"] - r["M"])))
        mean = lambda cl: f1(float(np.mean([v for _, _, v in cl])), 2) if cl else "-"
        P(f"| {h} | {len(zc)} | {mean(zc)} | {mean(z2)} | {len(bc)} | {mean(bc)} | {len(nc)} | {mean(nc)} |")
    P("")

    # ---------------- verdict census
    P("## 9. Verdict census over the confirmatory cells (sample A)\n")
    cnt = collections.Counter()
    best = []
    for S in STATS:
        for row, ss in ROWS.items():
            for h in HORIZONS:
                st, _ = cell_stat(S, ev, R, ss, h)
                signed = S in ("S4 LOO-S", "S5 LOO-F")
                v = verdict(st, signed)
                cnt[(S, v)] += 1
                if st["t"] is not None:
                    best.append((abs(st["t"]), f"{S} {row} h{h} (n={st['n']})", st["t"], v, st["n"]))
    P("| statistic | candidate | unproven | no edge |")
    P("|---|---|---|---|")
    for S in STATS:
        P(f"| {S} | {cnt[(S, 'candidate')]} | {cnt[(S, 'unproven')]} | {cnt[(S, 'no edge')]} |")
    P("")
    P(f"Cells counted: {N_CONF}. Largest |t| over the confirmatory cells (bar {BAR:.2f}; clusters needed >= 30), all cells with a t listed in the top 12:")
    P("")
    best.sort(key=lambda x: (-x[0], x[1]))
    for a, lab, t, v, _n in best[:12]:
        P(f"- {lab}: t {t:+.2f} ({v})")
    P("")
    nb = [b for b in best if b[4] >= 10]
    P("Largest |t| among cells with >= 10 clusters:")
    P("")
    for a, lab, t, v, _n in nb[:8]:
        P(f"- {lab}: t {t:+.2f} ({v})")
    P("")
    print("\n".join(out))


if __name__ == "__main__":
    main()
