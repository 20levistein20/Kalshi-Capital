#!/usr/bin/env python3
"""P7 quant: does a perp-built copper fair (KXCOPPERPERP hourly candle close + trading-time realised vol + expanding settlement basis)
price the KXCOPPERD / KXCOPPERW ladders better than the ladder's own mid or its own leave-one-out fit, on Kalshi's own history, and does
acting on its disagreements make money net of the taker fee?  Read-only, deterministic, numpy + scipy, prints text.

Design frozen in research/notes/p7-hist-perpfair-copper-2026-12-25.prereg.txt BEFORE any number below was computed; it is a declared fork of
research/notes/p1-hist-perpfair-2026-12-25.prereg.txt (desk P1, Brent / WTI) and of its script p1-hist-perpfair-brent-2026-12-25.py (read, adapted).
Three models in total (M0 frozen primary, V1 basis off, V2 vol-matched control); everything else is labelled DESCRIPTIVE in the output.

Run:  python3 -I research/notes/code/p7_hist_perpfair_copper.py > research/notes/p7_hist_perpfair_copper.out.txt
Reads only data/ through engine.panel (history_markets, history_frames, frames, prints, outcomes), data/cache/perp_candles.json and engine.fees.
Writes nothing.  No Kalshi connector.  Caveats carried by every number: history yb/ya are the CLOSING best bid and ask of one hour (sizes 0, so a taker
fill at the touch is an assumption), there are no perps in history frames, and the sample is a few weeks long.

IMPLEMENTATION CHOICES the prereg left open (fixed before the first run, none tuned):
  I1 candle units: USD/lb, same scale as strikes and prints (no /100).  Spot = close of the last candle whose END is <= the frame ts; a cell whose spot is
     older than 3 h has no fair.  T = open hours (observed weekly schedule only, fractional first hour); H = open slots per week * 365.25/7.
  I2 returns: hourly log returns of consecutive candles only (a gap is NOT a return); window = returns of the 7 most recent UTC dates that have candles
     ending <= t; zero-mean RMS; >= 24 returns needed; sigma = RMS * sqrt(H), floored at 0.15.
  I3 basis b: one value per distinct event close (print / close of the candle ENDING at that close - 1), mean over closes < t whose print time <= t,
     b = 0 when fewer than 3 such closes.  K_eff = K + 0.005.
  I4 frame: the last frame of that event with ts <= close - h, rejected if older than target - 90 minutes.
  I5 rungs: two-sided, not crossed, spread <= 0.10, mid in [0.03, 0.97], outcome known.  (C) is the scorer's loo_fair on ALL two-sided uncrossed rungs of the
     frame (>= 5 needed), read at the held-out rung; its fitted sd is also returned (used only by V2 and by the vol-ratio diagnostic).
  I6 log-loss clips at 1e-4; fee = engine.fees.kalshi_fee(p, 1) (one contract, rounded up to the cent) = ceil(0.07 p (1-p) 100)/100; the 100-lot average is DESCRIPTIVE.
  I7 cluster = distinct close timestamp (events sharing a close are merged: their rungs and entries are pooled).
  I8 split: clusters with a valid model fair at h = 2, by close; first n//2 = train, the rest = test.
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

DATA = ROOT / "data"
SEED = 20261225
NBOOT = 10000
HORIZONS = (2, 4, 8, 24)
MARGINS = (0.03, 0.05)
FLOOR = 0.15
SPREAD_MAX = 0.10
MID_LO, MID_HI = 0.03, 0.97
MINRET = 24
MAXSTALE = 5400.0            # frame at most 90 min older than the target
MAX_SPOT_AGE_H = 3.0
KOFF = 0.005
EPS = 1e-4
SCHED_FRAC = 0.75
SERIES = ("KXCOPPERD", "KXCOPPERW")
PERP = "KXCOPPERPERP"
FUND_BAR = 3.3
MODELS = ("M0", "V1", "V2")
MKEY = {"M0": "A", "V1": "A1", "V2": "A2"}
MLAB = {"M0": "M0 frozen primary", "V1": "V1 basis off (b=0)", "V2": "V2 vol-matched (ladder LOO sd)"}
GROUPS = {"COPPER": ("KXCOPPERD", "KXCOPPERW"), "COPPERD": ("KXCOPPERD",), "COPPERW": ("KXCOPPERW",)}
SECOND_START = 1797638400.0   # 2026-12-19 00:00Z: recorded frames only exist from here
NORM_BONF_CELLS = len(MODELS) * len(HORIZONS) * 3     # 36 reported cells per sample


def pr(s=""):
    print(s)


def fmt(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%a %m-%d %H:%M")


# ------------------------------------------------------------------------------------------------ fees, fits
def fee1(p):
    return efees.kalshi_fee(p, 1)


def fee100(p):
    return efees.kalshi_fee(p, 100) / 100.0


def _fit(Ks, ms):
    """research/notes/code/p6_ladder_event_scorer.py loo_fair body, verbatim: least-squares (L, sd) of N((ln L - ln K)/sd) to the mids."""
    L0 = float(np.sort(Ks)[np.argmin(abs(ms[np.argsort(Ks)] - 0.5))])

    def res(x):
        L, sd = x
        return ndtr(np.log(max(L, 1e-9) / Ks) / max(sd, 1e-6)) - ms

    r = least_squares(res, [L0, 0.003], bounds=([Ks.min() * 0.8, 5e-4], [Ks.max() * 1.2, 0.2]))
    L, sd = r.x
    return float(L), float(sd), float(np.sqrt(np.mean(r.fun ** 2)))


def loo_fair(rungs, k):
    """the scorer's loo_fair (fit to every rung but k, predict k) returning also the fitted (L, sd).  rungs: list of (K, mid)."""
    others = [(K, mid) for j, (K, mid) in enumerate(rungs) if j != k]
    Ks = np.array([o[0] for o in others], float)
    ms = np.array([o[1] for o in others], float)
    L, sd, rms = _fit(Ks, ms)
    return float(ndtr(math.log(L / rungs[k][0]) / sd)), rms, L, sd


def full_fit(rungs):
    Ks = np.array([o[0] for o in rungs], float)
    ms = np.array([o[1] for o in rungs], float)
    return _fit(Ks, ms)


# ------------------------------------------------------------------------------------------------ perp candles, schedule
CAND = json.load(open(DATA / "cache" / "perp_candles.json"))["candles"][PERP]
CAND = sorted(CAND, key=lambda r: r[0])
C_OPEN = [float(r[0]) for r in CAND]
C_END = [t + 3600.0 for t in C_OPEN]
C_CLOSE = [float(r[4]) for r in CAND]


def DAYNUM(t):
    return int(t // 86400)


def WDAY(t):
    return (int(t // 86400) + 3) % 7      # Monday = 0 (1970-01-01 was a Thursday)


def build_schedule():
    d0 = calendar.timegm((2026, 11, 30, 0, 0, 0)) // 86400
    d1 = calendar.timegm((2026, 12, 23, 0, 0, 0)) // 86400
    have = collections.defaultdict(set)
    for t in C_OPEN:
        have[DAYNUM(t)].add(int(t % 86400 // 3600))
    openslot = set()
    freq = {}
    for wd in range(7):
        days = [d for d in range(d0, d1 + 1) if (d + 3) % 7 == wd]
        for h in range(24):
            fr_ = (sum(1 for d in days if h in have.get(d, ())) / len(days)) if days else 0.0
            freq[(wd, h)] = fr_
            if fr_ >= SCHED_FRAC:
                openslot.add((wd, h))
    return openslot, freq


SLOTS, SLOTFREQ = build_schedule()
H_YEAR = len(SLOTS) * 365.25 / 7.0


def open_hours(t, close):
    """open perp hours inside [t, close): overlap of each open hour slot with the interval (fractional first hour)."""
    x = math.floor(t / 3600.0) * 3600.0
    tot = 0.0
    while x < close:
        lo, hi = max(x, t), min(x + 3600.0, close)
        if hi > lo and (WDAY(x), int(x % 86400 // 3600)) in SLOTS:
            tot += (hi - lo) / 3600.0
        x += 3600.0
    return tot


RET = []     # (end_ts, date, r)
for i in range(1, len(CAND)):
    if abs(C_OPEN[i] - C_OPEN[i - 1] - 3600.0) < 1e-6 and C_CLOSE[i] > 0 and C_CLOSE[i - 1] > 0:
        RET.append((C_END[i], DAYNUM(C_OPEN[i]), math.log(C_CLOSE[i] / C_CLOSE[i - 1])))
RET_END = [r[0] for r in RET]


def spot(t):
    j = bisect.bisect_right(C_END, t + 1e-6) - 1
    if j < 0:
        return None, None
    return C_CLOSE[j], C_END[j]


def realised(t):
    """(hourly RMS, n returns) over the returns of the 7 most recent UTC dates that have candles ending <= t."""
    j = bisect.bisect_right(RET_END, t + 1e-6)
    dates, sel = [], []
    for k in range(j - 1, -1, -1):
        d = RET[k][1]
        if d not in dates:
            if len(dates) == 7:
                break
            dates.append(d)
        sel.append(RET[k][2])
    if not sel:
        return None, 0
    return math.sqrt(sum(r * r for r in sel) / len(sel)), len(sel)


# ------------------------------------------------------------------------------------------------ events, frames
HM = panel.history_markets(str(DATA))
PRINTS = panel.prints(str(DATA))
OUTC = panel.outcomes(str(DATA))
EV = {}
for _mid, _rec in HM.items():
    _m = _rec["m"]
    if _m.get("series") in SERIES:
        _e = EV.setdefault(_m["event"], dict(series=_m["series"], close=float(_m["close"]), src="history", frames=[], ids=set()))
        _e["ids"].add(_mid)
FIRST_END = C_END[0]
HAZ = dict(frames_hist=0, frames_rec=0, dup_in_frame=0, offhour=0, hist_all_frames=0)
REC_PERP = {}      # recorded frame ts -> (bid, ask, ref, open) of the copper perp
ALLHIST = collections.defaultdict(list)    # event -> frames (all history events, from the first frame; descriptive section 9f only)


def _slim(d):
    out = []
    for mid, m in d.items():
        st = m.get("strike") or {}
        out.append(dict(id=mid, K=st.get("floor") if st.get("type") == "greater" else None, yb=m.get("yb"), ya=m.get("ya"), na=m.get("na"), nb=m.get("nb")))
    return out


def load_frames():
    for fr in panel.history_frames(str(DATA)):
        HAZ["hist_all_frames"] += 1
        per = collections.defaultdict(dict)
        for m in fr["markets"]:
            if m.get("series") not in SERIES:
                continue
            if m["id"] in per[m["event"]]:
                HAZ["dup_in_frame"] += 1
            per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            if eid in EV:
                sl = _slim(d)
                ALLHIST[eid].append((float(fr["ts"]), sl))
                if fr["ts"] >= FIRST_END:
                    EV[eid]["frames"].append((float(fr["ts"]), sl))
        if fr["ts"] >= FIRST_END:
            HAZ["frames_hist"] += 1
            if fr["ts"] % 3600 != 0:
                HAZ["offhour"] += 1
    for fr in panel.frames(str(DATA), start=SECOND_START):
        HAZ["frames_rec"] += 1
        pp = (fr.get("perps") or {}).get("P:" + PERP)
        if pp:
            REC_PERP[float(fr["ts"])] = (pp.get("bid"), pp.get("ask"), pp.get("ref"), pp.get("open"))
        per = collections.defaultdict(dict)
        for m in fr["markets"]:
            if m.get("series") not in SERIES:
                continue
            if m["id"] in per[m["event"]]:
                HAZ["dup_in_frame"] += 1
            per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            e = EV.get(eid)
            if e is None:
                first = next(iter(d.values()))
                e = EV.setdefault(eid, dict(series=first["series"], close=float(first["close"]), src="recorded", frames=[], ids=set()))
            if e["src"] == "recorded":
                e["ids"].update(d.keys())
                e["frames"].append((float(fr["ts"]), _slim(d)))


load_frames()
for _eid, _e in EV.items():
    _e["frames"].sort(key=lambda x: x[0])
    _p = PRINTS.get(_eid)
    _e["print"] = float(_p["v"]) if _p and _p.get("v") is not None else None
    _e["settle_ts"] = float(_p["ts"]) if _p and _p.get("ts") is not None else None

CL = collections.defaultdict(list)       # close -> [event ids] (cluster membership)
for _eid in sorted(EV):
    CL[EV[_eid]["close"]].append(_eid)

# basis events: one per distinct close with a print, a settle time and a candle ending exactly at the close
BASIS = []       # (close, b, print, perp_close_at_close, settle_ts)
NO_TS = []
for _c in sorted(CL):
    _evs = [EV[x] for x in CL[_c]]
    _pv = [x["print"] for x in _evs if x["print"] is not None]
    if not _pv:
        continue
    _st = [x["settle_ts"] for x in _evs if x["settle_ts"] is not None]
    if not _st:
        NO_TS.append(_c)
        continue
    _j = bisect.bisect_left(C_END, _c - 1e-6)
    if _j < len(C_END) and abs(C_END[_j] - _c) < 1e-6:
        BASIS.append((_c, _pv[0] / C_CLOSE[_j] - 1.0, _pv[0], C_CLOSE[_j], min(_st)))
BASIS.sort()


def basis_at(t):
    """expanding mean over closes < t whose print time is <= t (a print not yet public at t is never used); 0 below 3 closes."""
    prior = [x for x in BASIS if x[0] < t and x[4] <= t]
    if len(prior) < 3:
        return 0.0, len(prior)
    return sum(x[1] for x in prior) / len(prior), len(prior)


def model_inputs(t, close):
    S, send = spot(t)
    if S is None:
        return None, "no_candle"
    if (t - send) / 3600.0 > MAX_SPOT_AGE_H + 1e-9:
        return None, "stale_spot"
    hr, n = realised(t)
    if hr is None or n < MINRET:
        return None, "few_returns"
    T = open_hours(t, close)
    if T <= 0:
        return None, "T0"
    raw = hr * math.sqrt(H_YEAR)
    sig = max(FLOOR, raw)
    b, nb = basis_at(t)
    return dict(S=S, stale=(t - send) / 3600.0, nret=n, raw=raw, sigma=sig, floor_hit=raw < FLOOR, T=T, H=H_YEAR, b=b, nb=nb,
                Sp=S * (1.0 + b), hsd=sig * math.sqrt(T / H_YEAR)), None


def pyes(Sp, K, sd):
    """P(YES) = P(S_close > K + 0.005) for a lognormal centred (median) at Sp with log-sd sd."""
    return float(1.0 - ndtr((math.log(K + KOFF) - math.log(Sp)) / sd))


# ------------------------------------------------------------------------------------------------ per (event, horizon)
def pick_frame(e, h):
    target = e["close"] - h * 3600.0
    frs = e["frames"]
    keys = [x[0] for x in frs]
    j = bisect.bisect_right(keys, target + 1e-6) - 1
    if j < 0:
        return None, "no_frame"
    if target - frs[j][0] > MAXSTALE:
        return None, "stale_frame"
    return frs[j], None


def clipp(p):
    return min(1.0 - EPS, max(EPS, p))


def evaluate(e, h):
    out = dict(reason=None)
    fr, why = pick_frame(e, h)
    if fr is None:
        out["reason"] = why
        return out
    ts, rungs = fr
    out["ts"] = ts
    out["n_all"] = len(rungs)
    inp, why = model_inputs(ts, e["close"])
    if inp is None:
        out["reason"] = why
        return out
    out["inp"] = inp
    two = [r for r in rungs if r["yb"] is not None and r["ya"] is not None and r["K"] is not None]
    out["n_two_raw"] = len(two)
    out["n_crossed"] = sum(1 for r in two if r["ya"] < r["yb"])
    two = sorted([r for r in two if r["ya"] >= r["yb"]], key=lambda r: r["K"])
    out["n_two"] = len(two)
    out["n_onesided"] = sum(1 for r in rungs if (r["yb"] is None) != (r["ya"] is None))
    mids = [(r["K"], (r["yb"] + r["ya"]) / 2.0) for r in two]
    out["fit"] = None
    if len(two) >= 5:
        try:
            Lf, sdf, rmsf = full_fit(mids)
            out["fit"] = dict(L=Lf, sd=sdf, rms=rmsf, ratio=inp["hsd"] / sdf, ladder_ann=sdf / math.sqrt(inp["T"] / inp["H"]))
        except Exception:
            out["fit"] = None
    rows = []
    for k, r in enumerate(two):
        mid = mids[k][1]
        if not (r["ya"] - r["yb"] <= SPREAD_MAX + 1e-9 and MID_LO <= mid <= MID_HI):
            continue
        if r["id"] not in OUTC:
            out["n_no_outcome"] = out.get("n_no_outcome", 0) + 1
            continue
        o = float(OUTC[r["id"]][0])
        c = a2 = sdc = None
        if len(two) >= 5:
            try:
                c, _rms, _L, sdc = loo_fair(mids, k)
                a2 = pyes(inp["Sp"], r["K"], sdc)
            except Exception:
                c = a2 = sdc = None
        na = r["na"] if r["na"] is not None else 1.0 - r["yb"]
        rows.append(dict(id=r["id"], ev=e["series"], K=r["K"], yb=r["yb"], ya=r["ya"], na=na, mid=mid, o=o,
                         A=pyes(inp["Sp"], r["K"], inp["hsd"]), A1=pyes(inp["S"], r["K"], inp["hsd"]), A2=a2, C=c, sdC=sdc))
    out["rows"] = rows
    return out


def entries(rows, m, key="A"):
    res = []
    for r in rows:
        A = r[key]
        if A is None:
            continue
        if A - r["ya"] - fee1(r["ya"]) >= m - 1e-12:
            res.append(dict(id=r["id"], side="Y", px=r["ya"], pnl=(r["o"] - r["ya"] - fee1(r["ya"])) * 100.0, pnl100=(r["o"] - r["ya"] - fee100(r["ya"])) * 100.0, A=A))
        elif (1.0 - A) - r["na"] - fee1(r["na"]) >= m - 1e-12:
            res.append(dict(id=r["id"], side="N", px=r["na"], pnl=((1.0 - r["o"]) - r["na"] - fee1(r["na"])) * 100.0,
                            pnl100=((1.0 - r["o"]) - r["na"] - fee100(r["na"])) * 100.0, A=A))
    return res


# ------------------------------------------------------------------------------------------------ statistics
def cstats(vals):
    """cluster mean, sd, t, bootstrap 95% CI (10,000 resamples of clusters, seed 20261225)."""
    v = np.array(vals, float)
    n = len(v)
    if n == 0:
        return dict(n=0, mean=None, sd=None, t=None, lo=None, hi=None)
    mean = float(v.mean())
    if n < 2:
        return dict(n=n, mean=mean, sd=None, t=None, lo=None, hi=None)
    sd = float(v.std(ddof=1))
    if sd > 0:
        t = mean / (sd / math.sqrt(n))
    else:
        t = float("inf") if mean > 0 else (float("-inf") if mean < 0 else 0.0)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, n, size=(NBOOT, n))
    bm = v[idx].mean(axis=1)
    return dict(n=n, mean=mean, sd=sd, t=t, lo=float(np.percentile(bm, 2.5)), hi=float(np.percentile(bm, 97.5)))


def f(x, spec="%+.4f"):
    return "n/a" if x is None else spec % x


def fs(s, spec="%+.4f", tspec="%+.2f"):
    if s["n"] == 0:
        return "n=0"
    return "n=%d mean %s sd %s t %s CI[%s,%s]" % (s["n"], f(s["mean"], spec), f(s["sd"], "%.4f"), f(s["t"], tspec), f(s["lo"], spec), f(s["hi"], spec))


def bonf(ncells):
    return float(sps.norm.isf(0.05 / (2.0 * ncells)))


BAR = max(FUND_BAR, bonf(NORM_BONF_CELLS))


def verdict_pnl(s):
    if s["n"] >= 30 and s["t"] is not None and s["t"] >= BAR:
        return "candidate"
    if s["n"] >= 10 and s["t"] is not None and abs(s["t"]) < 1.0:
        return "no edge"
    return "unproven"


def verdict_brier(s):
    """same rule on the Brier difference A - B, where a favourable result is NEGATIVE."""
    if s["n"] >= 30 and s["t"] is not None and -s["t"] >= BAR:
        return "candidate"
    if s["n"] >= 10 and s["t"] is not None and abs(s["t"]) < 1.0:
        return "no edge"
    return "unproven"


# ================================================================================================ report
pr("P7 PERP-FAIR ON COPPER HISTORY  (paper only, read-only; prereg research/notes/p7-hist-perpfair-copper-2026-12-25.prereg.txt)")
pr("run date 2026-12-25; numpy %s scipy %s; bootstrap %d resamples seed %d" % (np.__version__, __import__("scipy").__version__, NBOOT, SEED))
pr("")

# ---- section 0: fee
pr("=" * 110)
pr("0. FEE")
bad = 0
for i in range(1, 100):
    p_ = i / 100.0
    mine = math.ceil(0.07 * p_ * (1.0 - p_) * 100.0 - 1e-9) / 100.0
    if abs(mine - fee1(p_)) > 1e-12:
        bad += 1
pr("fee used: engine.fees.kalshi_fee(p, 1) = ceil(0.07 p (1-p) 100 - 1e-9)/100 dollars for ONE contract (series fee multiplier 1, taker); "
   "an independent formula differs from the module on %d of 99 prices" % bad)
pr("examples (1 contract / 100-lot average, cents): p=0.50 %.2f / %.4f ; p=0.20 %.2f / %.4f ; p=0.90 %.2f / %.4f" % (
    fee1(.5) * 100, fee100(.5) * 100, fee1(.2) * 100, fee100(.2) * 100, fee1(.9) * 100, fee100(.9) * 100))
pr("")

# ---- section 1: data hygiene
pr("=" * 110)
pr("1. DATA HYGIENE")
raw_ids = collections.Counter()
raw_rows = 0
with open(DATA / "meta" / "panel" / "history" / "markets.jsonl", "r", encoding="utf-8") as fh:
    for ln in fh:
        try:
            r_ = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r_, dict) and (r_.get("m") or {}).get("series") in SERIES:
            raw_ids[r_["id"]] += 1
            raw_rows += 1
pr("history markets.jsonl lines for %s: %d, distinct ids %d, ids with more than one line: %d (history_markets keeps the first)" % (
    "/".join(SERIES), raw_rows, len(raw_ids), sum(1 for c in raw_ids.values() if c > 1)))
dupK = 0
for eid, e in EV.items():
    ks = collections.Counter()
    for mid in sorted(e["ids"]):
        rec = HM.get(mid)
        if rec:
            ks[(rec["m"].get("strike") or {}).get("floor")] += 1
    dupK += 1 if any(c > 1 for c in ks.values()) else 0
pr("events with two market ids at the same strike: %d" % dupK)
hist_ev = [e for e in EV.values() if e["src"] == "history"]
pr("history events %d (D %d, W %d); recorded-only events %d (closes %s)" % (
    len(hist_ev), sum(1 for e in hist_ev if e["series"] == "KXCOPPERD"), sum(1 for e in hist_ev if e["series"] == "KXCOPPERW"),
    sum(1 for e in EV.values() if e["src"] == "recorded"), [fmt(c) for c in sorted(set(e["close"] for e in EV.values() if e["src"] == "recorded"))]))
n_cand_ev = sum(1 for e in hist_ev if e["close"] > FIRST_END)
pr("history events closing after the first candle end (%s): %d (D %d, W %d); the rest (%d) have ladder history but no perp candle" % (
    fmt(FIRST_END), n_cand_ev, sum(1 for e in hist_ev if e["close"] > FIRST_END and e["series"] == "KXCOPPERD"),
    sum(1 for e in hist_ev if e["close"] > FIRST_END and e["series"] == "KXCOPPERW"), len(hist_ev) - n_cand_ev))
pr("history frames in total %d; history frames from the first candle end (%s): %d (off-the-hour ts: %d); duplicate market ids inside one frame: %d; recorded frames from 2026-12-19: %d" % (
    HAZ["hist_all_frames"], fmt(FIRST_END), HAZ["frames_hist"], HAZ["offhour"], HAZ["dup_in_frame"], HAZ["frames_rec"]))
tot = cross = bidonly = askonly = none = both = nacheck = nabad = 0
for e in EV.values():
    if e["src"] != "history":
        continue
    for ts, rs in e["frames"]:
        for r_ in rs:
            tot += 1
            if r_["yb"] is None and r_["ya"] is None:
                none += 1
            elif r_["yb"] is None:
                askonly += 1
            elif r_["ya"] is None:
                bidonly += 1
            else:
                both += 1
                if r_["ya"] < r_["yb"]:
                    cross += 1
                if r_["na"] is not None:
                    nacheck += 1
                    if abs(r_["na"] - (1.0 - r_["yb"])) > 1e-9:
                        nabad += 1
pr("rung-quote observations in HISTORY copper frames (from the first candle): %d; two-sided %d; bid only %d; ask only %d; neither %d; crossed (ya < yb, among two-sided) %d" % (
    tot, both, bidonly, askonly, none, cross))
pr("history two-sided quotes with a stored NO ask: %d, of which na != 1 - yb: %d" % (nacheck, nabad))
ties = mism = nres = 0
tie_rows = []
for mid in sorted(HM):
    rec = HM[mid]
    m = rec["m"]
    if m.get("series") not in SERIES:
        continue
    if rec.get("v") is None or rec.get("res") is None:
        nres += 1
        continue
    K = (m.get("strike") or {}).get("floor")
    if abs(rec["v"] - K) < 1e-9:
        ties += 1
        tie_rows.append((m["event"][2:], K, rec["v"], rec.get("res"), fmt(float(m["close"]))))
    if (1.0 if rec["v"] > K else 0.0) != float(rec["res"]):
        mism += 1
pr("history rungs without print or result: %d; rungs with print == strike (ties): %d; rungs whose result differs from (print > strike): %d" % (nres, ties, mism))
pr("  ties (event, strike, print, result, close), all history incl. before the candles: %s" % tie_rows[:12])
oc_bad = sum(1 for mid, rec in HM.items() if rec["m"].get("series") in SERIES and mid in OUTC and rec.get("res") is not None and float(OUTC[mid][0]) != float(rec["res"]))
pr("panel.outcomes vs history result disagreements: %d" % oc_bad)
rec_ids = [mid for e in EV.values() if e["src"] == "recorded" for mid in sorted(e["ids"])]
pr("recorded rung ids %d, of which with an outcome in panel.outcomes %d" % (len(rec_ids), sum(1 for mid in rec_ids if mid in OUTC)))
cl_hours = collections.Counter(fmt(c)[-5:] for c in CL)
pr("ladder close times of day seen over all %d distinct closes (Z): %s" % (len(CL), dict(sorted(cl_hours.items()))))
pr("clusters with more than one event (shared close): %s" % [(fmt(c), [x[2:] for x in v]) for c, v in sorted(CL.items()) if len(v) > 1])
pr("settlement prints: events with a print %d of %d; events whose print time is missing %d" % (
    sum(1 for e in EV.values() if e["print"] is not None), len(EV), sum(1 for e in EV.values() if e["print"] is not None and e["settle_ts"] is None)))
_strk = [r_["K"] for e in EV.values() if e["src"] == "history" and e["close"] > FIRST_END for _, rs in e["frames"] for r_ in rs if r_["K"]]
_prn = [e["print"] for e in EV.values() if e["print"] is not None and e["close"] > FIRST_END]
pr("UNITS check: strikes in the scoreable history frames %.2f..%.2f USD/lb; prints %.2f..%.2f; perp candle closes %.4f..%.4f (same scale, no /100)" % (
    min(_strk), max(_strk), min(_prn), max(_prn), min(C_CLOSE), max(C_CLOSE)))
pr("")

# ---- section 2: perp hours
pr("=" * 110)
pr("2. PERP %s CANDLES AND HOURS" % PERP)
pr("candles %d, first open %s (ts %d), last open %s (a candle at ts_open covers [ts_open, ts_open+1h)); duplicate opens %d" % (
    len(CAND), fmt(C_OPEN[0]), C_OPEN[0], fmt(C_OPEN[-1]), len(C_OPEN) - len(set(C_OPEN))))
ohlc_bad = sum(1 for r_ in CAND if not (r_[2] >= max(r_[1], r_[4]) - 1e-12 and r_[3] <= min(r_[1], r_[4]) + 1e-12))
pr("candles failing high >= max(o,c) / low <= min(o,c): %d; zero-volume candles: %d; close range %.4f..%.4f USD/lb" % (
    ohlc_bad, sum(1 for r_ in CAND if not r_[5]), min(C_CLOSE), max(C_CLOSE)))
gaps = collections.Counter()
big = []
for i in range(1, len(C_OPEN)):
    d = (C_OPEN[i] - C_OPEN[i - 1]) / 3600.0
    if d != 1.0:
        gaps[int(d)] += 1
        if d > 3:
            big.append((fmt(C_OPEN[i - 1]), fmt(C_OPEN[i]), d))
pr("gaps between consecutive candle opens (hours step: count): %s" % dict(sorted(gaps.items())))
pr("gaps over 3 h: %s" % big)
pr("observed weekly schedule: hour slots counted open (>= %.0f%% of weekday-matched dates 2026-11-30..12-23): %d per week; H = %.1f open hours/year (the perp's observed trading-time year)" % (
    100 * SCHED_FRAC, len(SLOTS), H_YEAR))
pr("annualisation basis: vols here are per sqrt(open-hour year, H = %.1f h); the desk's earlier copper notes use a wall-clock year (8766 h) with closed hours removed from T, so a vol on that basis = a vol here x sqrt(%.1f/8766) = x %.3f" % (H_YEAR, H_YEAR, math.sqrt(H_YEAR / 8766.0)))
names = "Mon Tue Wed Thu Fri Sat Sun".split()
for wd in range(7):
    openh = [h for h in range(24) if (wd, h) in SLOTS]
    closed = [h for h in range(24) if (wd, h) not in SLOTS]
    pr("  %s open slots %d, closed hour-starts (Z): %s" % (names[wd], len(openh), closed if len(closed) < 24 else "all"))
part = [(names[wd], h, round(fr_, 2)) for (wd, h), fr_ in sorted(SLOTFREQ.items()) if 0 < fr_ < 1]
pr("  slots with a candle on some but not all of those dates: %s" % part)
pr("candle hours per UTC date over the window (count of dates by number of candles): %s" % dict(sorted(collections.Counter(
    sum(1 for t in C_OPEN if DAYNUM(t) == d) for d in sorted(set(DAYNUM(t) for t in C_OPEN))).items())))
pr("Friday: the perp has a candle opening Fri 22:00 and none Fri 23:00; Sunday: none at all (a Sunday 23:00 reopening is not in the candle file); weekly ladders close Fri 22:00Z so T never includes the Friday 22:00 hour.")
pr("")

# ---- section 3: basis
pr("=" * 110)
pr("3. BASIS  b_e = print / (perp close of the candle ending at the event close) - 1   (expanding mean over closes < t whose print time <= t)")
pr("%-16s %-6s %9s %9s %9s %9s %9s %s" % ("close", "series", "print", "perp_cl", "b_e %", "d_b pp", "settle_h", "note"))
prev = None
jumps = []
by_close = {}
for eid, e in EV.items():
    by_close.setdefault(e["close"], []).append(e["series"][-1])
for c, b, pv, pc, st in BASIS:
    d = None if prev is None else (b - prev) * 100
    note = ""
    if d is not None and abs(d) >= 0.5:
        note = "JUMP>=0.5pp"
        jumps.append((fmt(c), round(d, 3)))
    pr("%-16s %-6s %9.2f %9.4f %9.3f %9s %9s %s" % (fmt(c), "/".join(sorted(set(by_close[c]))), pv, pc, b * 100, "" if d is None else "%+.3f" % d,
                                                   "" if st is None else "%.2f" % ((st - c) / 3600.0), note))
    prev = b
_seen = set(x[0] for x in BASIS)
missing = [(fmt(c), "/".join(sorted(set(by_close[c])))) for c in sorted(CL) if c >= FIRST_END and c not in _seen and any(EV[x]["print"] is not None for x in CL[c])]
pr("closes in the candle period with a print but no candle ending at the close (excluded from the basis, still scored): %s ; closes with a print but no print time: %s" % (missing, [fmt(c) for c in NO_TS]))
bs = np.array([x[1] for x in BASIS])
pr("basis over %d closes: mean %.3f%%, sd %.3f%%, min %.3f%%, max %.3f%%; consecutive-change jumps >= 0.5pp (descriptive threshold, set before running): %s" % (
    len(bs), 100 * bs.mean(), 100 * bs.std(ddof=1), 100 * bs.min(), 100 * bs.max(), jumps))
pr("(for scale: one cent on a 5.50 level is %.3f%%; the P7 settle-basis note found a constant basis between -0.15 and +0.43 cents consistent with four closes)" % (100 * 0.01 / 5.5))
pr("")

# ---- section 4: evaluate everything
CELL = {}
reasons = collections.Counter()
for eid in sorted(EV):
    e = EV[eid]
    if e["src"] != "history":
        continue
    for h in HORIZONS:
        CELL[(eid, h)] = evaluate(e, h)
        if CELL[(eid, h)]["reason"]:
            reasons[(h, CELL[(eid, h)]["reason"])] += 1


def crows(close, h, cells=None):
    """pooled rows of all events of the cluster at horizon h; None if no event has a model fair."""
    cells = cells if cells is not None else CELL
    cs = [cells[(x, h)] for x in CL[close] if (x, h) in cells and cells[(x, h)]["reason"] is None]
    if not cs:
        return None
    return [r_ for c in cs for r_ in c["rows"]]


def cvalid(close, h, cells=None):
    cells = cells if cells is not None else CELL
    return any((x, h) in cells and cells[(x, h)]["reason"] is None for x in CL[close])


hist_closes = sorted(c for c in CL if any(EV[x]["src"] == "history" for x in CL[c]) and c > FIRST_END)
universe = [c for c in hist_closes if cvalid(c, 2)]
ntot = len(universe)
ntrain = ntot // 2
SPLIT = {}
for i, c_ in enumerate(universe):
    SPLIT[c_] = "train" if i < ntrain else "test"
D_OF = lambda c_: all(EV[x]["series"] == "KXCOPPERD" for x in CL[c_])    # noqa: E731


def in_group(c_, g):
    return any(EV[x]["series"] in GROUPS[g] for x in CL[c_])


pr("=" * 110)
pr("4. OVERLAP: clusters and rungs actually available (history frames x perp candles)")
pr("universe (history clusters with a valid model fair at h = 2): %d -> train %d (closes %s .. %s), test %d (closes %s .. %s)" % (
    ntot, ntrain, fmt(universe[0]) if universe else "", fmt(universe[ntrain - 1]) if ntrain else "",
    ntot - ntrain, fmt(universe[ntrain]) if ntot > ntrain else "", fmt(universe[-1]) if universe else ""))
for g in GROUPS:
    ne = sum(1 for c_ in universe if in_group(c_, g))
    pr("  %-8s universe clusters %d%s" % (g, ne, "   <-- FEWER THAN 10: descriptive only" if ne < 10 else ""))
pr("history clusters closing after the first candle: %d; with no model fair at h = 2: %d" % (len(hist_closes), len(hist_closes) - ntot))
pr("  those without a fair at h=2: %s" % [(fmt(c), sorted(set(CELL[(x, 2)]["reason"] for x in CL[c]))) for c in hist_closes if c not in set(universe)])
pr("reasons an (event, h) cell is not evaluated, over ALL history events (key (h, reason): count): %s" % dict(sorted(reasons.items())))
pr("")
pr("per horizon (pooled COPPER universe): clusters with a model fair; clusters with >= 1 scored rung; frame rungs; two-sided; crossed; one-sided; scored (spread<=0.10 & mid in [0.03,0.97]); scored with loo (C / V2); entries M0 at 3c / 5c")
pr("%-8s %3s %6s %8s %8s %9s %8s %9s %8s %8s %8s %8s" % ("group", "h", "clust", "cl_scr", "rungs", "two-sided", "crossed", "one-sided", "scored", "with_C", "ent3c", "ent5c"))
OVER = {}
for g in GROUPS:
    for h in HORIZONS:
        cs = [x for c_ in universe if in_group(c_, g) for x in CL[c_] if EV[x]["series"] in GROUPS[g] and CELL[(x, h)]["reason"] is None]
        ncl = sum(1 for c_ in universe if in_group(c_, g) and cvalid(c_, h))
        ncs = sum(1 for c_ in universe if in_group(c_, g) and (crows(c_, h) or []))
        row = dict(n_all=sum(CELL[(x, h)]["n_all"] for x in cs), n_two=sum(CELL[(x, h)]["n_two"] for x in cs), cr=sum(CELL[(x, h)]["n_crossed"] for x in cs),
                   one=sum(CELL[(x, h)]["n_onesided"] for x in cs), sc=sum(len(CELL[(x, h)]["rows"]) for x in cs),
                   wc=sum(1 for x in cs for r_ in CELL[(x, h)]["rows"] if r_["C"] is not None),
                   e3=sum(len(entries(CELL[(x, h)]["rows"], 0.03)) for x in cs), e5=sum(len(entries(CELL[(x, h)]["rows"], 0.05)) for x in cs))
        OVER[(g, h)] = (ncl, ncs, row)
        pr("%-8s %3d %6d %8d %8d %9d %8d %9d %8d %8d %8d %8d" % (g, h, ncl, ncs, row["n_all"], row["n_two"], row["cr"], row["one"], row["sc"], row["wc"], row["e3"], row["e5"]))
ok_cells = [c for k_, c in CELL.items() if c["reason"] is None]
pr("model inputs over %d evaluated cells: max staleness of the spot candle vs the frame ts %.1f h; cells with spot older than 1 h: %d" % (
    len(ok_cells), max(c["inp"]["stale"] for c in ok_cells), sum(1 for c in ok_cells if c["inp"]["stale"] > 1.0)))
raw_s = [c["inp"]["raw"] for c in ok_cells]
pr("realised vol (annualised on open hours, before the floor) over evaluated cells: min %.3f median %.3f max %.3f; below the %.2f floor in %d of %d cells" % (
    min(raw_s), statistics.median(raw_s), max(raw_s), FLOOR, sum(1 for c in ok_cells if c["inp"]["floor_hit"]), len(ok_cells)))
for part_ in ("train", "test"):
    cs = [c for (eid, h), c in CELL.items() if c["reason"] is None and SPLIT.get(EV[eid]["close"]) == part_]
    xs = [c["inp"]["raw"] for c in cs]
    bb = [c["inp"]["b"] for c in cs]
    pr("  %s cells %d: realised vol min %.3f median %.3f max %.3f, floor binds in %d; basis b used: min %.3f%% median %.3f%% max %.3f%%" % (
        part_, len(cs), min(xs), statistics.median(xs), max(xs), sum(1 for c in cs if c["inp"]["floor_hit"]), 100 * min(bb), 100 * statistics.median(bb), 100 * max(bb)))
FLOORSHARE = {}
for h in HORIZONS:
    cs = [c for (eid, hh), c in CELL.items() if hh == h and c["reason"] is None and EV[eid]["close"] in SPLIT]
    FLOORSHARE[h] = sum(1 for c in cs if c["inp"]["floor_hit"]) / len(cs) if cs else 0.0
pr("floor binds per horizon (share of evaluated universe cells; > 10%% = FLOOR-DRIVEN): %s" % {h: "%.1f%%" % (100 * FLOORSHARE[h]) for h in HORIZONS})
lookahead = 0
unpub = 0
for (eid, h), c in CELL.items():
    if c["reason"] is None:
        t = c["ts"]
        for cl, b, pv, pc, st in BASIS:
            if cl < t and st > t:
                unpub += 1
        used = [x for x in BASIS if x[0] < t and x[4] <= t]
        if any(x[4] > t for x in used):
            lookahead += 1
pr("look-ahead check: evaluated cells whose basis uses a print published after the frame ts: %d (by construction); (cell, close) pairs with a close before the frame but the print not yet public, hence NOT used: %d" % (lookahead, unpub))
pr("")

# ---- section 5: per (cluster, horizon) detail, incl. the vol-ratio diagnostic
pr("=" * 110)
pr("5. DETAIL per (cluster, horizon): inputs, rungs, Brier of M0 / V1 / V2 / B / C (cluster mean over scored rungs), entries, and the VOL-RATIO DIAGNOSTIC")
pr("   hsd = model log-sd to the close (sigma*sqrt(T/H), floor included, %); lsd = the ladder's own fitted log-sd (all two-sided uncrossed rungs, >= 5; %); R = hsd / lsd;")
pr("   sig = model annualised vol; lann = ladder fitted sd on the same open-hour annualisation (lsd / sqrt(T/H))")
pr("%-18s %-5s %3s %-14s %6s %6s %6s %6s %5s %5s %4s %4s | %6s %6s %5s %6s %6s | %6s %6s %6s %6s %6s %6s | %3s %3s" % (
    "close", "split", "h", "frame_ts", "S", "b%", "T_h", "nret", "stale", "two", "scr", "wC", "sig", "lann", "R", "hsd%", "lsd%", "brM0", "brV1", "brV2", "brB", "brC", "rms", "e3", "e5"))
RATIO = {h: [] for h in HORIZONS}
for c_ in universe:
    for h in HORIZONS:
        for x in CL[c_]:
            c = CELL[(x, h)]
            if c["reason"]:
                pr("%-18s %-5s %3d %s %s" % (fmt(c_) + EV[x]["series"][-1], SPLIT[c_], h, x[2:], "not evaluated: " + c["reason"]))
                continue
            i_ = c["inp"]
            rs = c["rows"]
            rc = [r_ for r_ in rs if r_["C"] is not None]
            fit = c["fit"]
            if fit:
                RATIO[h].append((c_, x, fit["ratio"], i_["sigma"], fit["ladder_ann"]))

            def mb(key, rr):
                return np.mean([(r_[key] - r_["o"]) ** 2 for r_ in rr]) if rr else float("nan")
            pr("%-18s %-5s %3d %-14s %6.4f %6.3f %6.2f %6d %5.1f %5d %4d %4d | %6.3f %6s %5s %6.3f %6s | %6.4f %6.4f %6.4f %6.4f %6.4f %6s | %3d %3d" % (
                fmt(c_) + EV[x]["series"][-1], SPLIT[c_], h, fmt(c["ts"]), i_["S"], 100 * i_["b"], i_["T"], i_["nret"], i_["stale"], c["n_two"], len(rs), len(rc),
                i_["sigma"], ("%.3f" % fit["ladder_ann"]) if fit else "n/a", ("%.2f" % fit["ratio"]) if fit else "n/a", 100 * i_["hsd"], ("%.3f" % (100 * fit["sd"])) if fit else "n/a",
                mb("A", rs), mb("A1", rs), mb("A2", rc), np.mean([(r_["mid"] - r_["o"]) ** 2 for r_ in rs]) if rs else float("nan"), mb("C", rc),
                ("%.4f" % fit["rms"]) if fit else "n/a", len(entries(rs, 0.03)), len(entries(rs, 0.05))))
pr("")
pr("VOL-RATIO SUMMARY (model log-sd / the ladder's own fitted log-sd, one value per evaluated event cell with a >= 5-rung fit; DESCRIPTIVE diagnostic frozen in the prereg; 'UNDER' = median R < 0.9)")
VR = {}
for h in HORIZONS:
    rr = [x[2] for x in RATIO[h]]
    if rr:
        med = statistics.median(rr)
        VR[h] = med
        pr("  h=%2d cells %2d (clusters %2d): median R %.3f  min %.3f  max %.3f | R < 1: %d  R < 0.9: %d  R < 0.75: %d | median model sigma %.3f, median ladder-fitted annualised %.3f | %s | floor binds %.1f%%%s" % (
            h, len(rr), len(set(x[0] for x in RATIO[h])), med, min(rr), max(rr), sum(1 for x in rr if x < 1), sum(1 for x in rr if x < 0.9), sum(1 for x in rr if x < 0.75),
            statistics.median([x[3] for x in RATIO[h]]), statistics.median([x[4] for x in RATIO[h]]), "UNDER" if med < 0.9 else "not under",
            100 * FLOORSHARE[h], " FLOOR-DRIVEN" if FLOORSHARE[h] > 0.10 else ""))
    else:
        VR[h] = None
        pr("  h=%2d no cell with a ladder fit" % h)
_nb = sum(1 for (eid, hh), c in CELL.items() if c["reason"] is None and c["fit"] and (c["fit"]["sd"] <= 5.0e-4 * 1.0001 or c["fit"]["sd"] >= 0.2 * 0.9999))
pr("  ladder fits whose sd sits at an optimiser bound (5e-4 or 0.2): %d of %d fitted cells" % (_nb, sum(1 for c in CELL.values() if c["reason"] is None and c["fit"])))
pr("  by split (median R): " + " | ".join("h=%d train %s test %s" % (h, f(statistics.median([x[2] for x in RATIO[h] if SPLIT[x[0]] == "train"]) if [x for x in RATIO[h] if SPLIT[x[0]] == "train"] else None, "%.3f"),
                                                                       f(statistics.median([x[2] for x in RATIO[h] if SPLIT[x[0]] == "test"]) if [x for x in RATIO[h] if SPLIT[x[0]] == "test"] else None, "%.3f")) for h in HORIZONS))
pr("")
pr("VOL-RATIO PER CLUSTER (R = model log-sd / the ladder's own fitted log-sd; n/a = fewer than 5 two-sided uncrossed rungs or no model fair; events sharing a close are shown separately)")
pr("%-18s %-5s | %6s %6s %6s %6s" % ("close", "split", "h=2", "h=4", "h=8", "h=24"))
for c_ in universe:
    for x in CL[c_]:
        cells_ = []
        for h in HORIZONS:
            c = CELL[(x, h)]
            cells_.append("%6.2f" % c["fit"]["ratio"] if (c["reason"] is None and c["fit"]) else "   n/a")
        pr("%-18s %-5s | %s" % (fmt(c_) + " " + EV[x]["series"][-1], SPLIT[c_], " ".join(cells_)))
pr("")


# ---- section 6: Brier / log-loss
def cvals(group, sample, h, fn, need="A", cells=None):
    """one value per cluster for the rung set; fn(rows) -> value; need = key that must be non-None for a rung to count."""
    out = {}
    for c_ in universe:
        if not in_group(c_, group):
            continue
        if sample != "ALL" and SPLIT[c_] != sample:
            continue
        rs = crows(c_, h, cells)
        if rs is None:
            continue
        rs = [r_ for r_ in rs if r_[need] is not None and (group == "COPPER" or r_["ev"] in GROUPS[group])]
        if not rs:
            continue
        out[c_] = fn(rs)
    return out


def mean_of(fn):
    return lambda rs: float(np.mean([fn(r_) for r_ in rs]))


def ll(p, o):
    p = clipp(p)
    return -(o * math.log(p) + (1 - o) * math.log(1 - p))


pr("=" * 110)
pr("6. BRIER AND LOG-LOSS  (cluster = one close; rung set = two-sided, spread <= 0.10, mid in [0.03, 0.97]; lower is better; model - B negative = model better)")
pr("   Bonferroni over the %d reported cells per sample (3 models x 4 horizons x {Brier, P&L 3c, P&L 5c}): z = %.3f; bar used for 'candidate' = max(3.3, z) = %.3f" % (NORM_BONF_CELLS, bonf(NORM_BONF_CELLS), BAR))
pr("   V2 is defined only where the ladder has >= 5 two-sided rungs (it is scored, and compared with B, on that rung set).")
pr("")
BRIER_RES = {}
for g in ("COPPER", "COPPERD", "COPPERW"):
    lab = "PRIMARY (prereg series: D + W pooled, clusters = closes)" if g == "COPPER" else "DESCRIPTIVE sub-split"
    pr("--- %s (%s) ---" % (g, lab))
    for sample in ("ALL", "train", "test"):
        for h in HORIZONS:
            for mdl in MODELS:
                key = MKEY[mdl]
                a = cvals(g, sample, h, mean_of(lambda r_, key=key: (r_[key] - r_["o"]) ** 2), need=key)
                b = cvals(g, sample, h, mean_of(lambda r_: (r_["mid"] - r_["o"]) ** 2), need=key)
                keys = sorted(a)
                sA, sB, sD = cstats([a[k] for k in keys]), cstats([b[k] for k in keys]), cstats([a[k] - b[k] for k in keys])
                la = cvals(g, sample, h, mean_of(lambda r_, key=key: ll(r_[key], r_["o"])), need=key)
                lb = cvals(g, sample, h, mean_of(lambda r_: ll(r_["mid"], r_["o"])), need=key)
                lD = cstats([la[k] - lb[k] for k in keys])
                nr = sum(len([r_ for r_ in (crows(k, h) or []) if r_[key] is not None and (g == "COPPER" or r_["ev"] in GROUPS[g])]) for k in keys)
                BRIER_RES[(g, sample, h, mdl)] = sD
                pr("[%-5s h=%2d %s] vs B, scored rungs: clusters %2d rungs %3d | Brier model %s B %s | model-B %s -> %s" % (
                    sample, h, mdl, len(keys), nr, f(sA["mean"], "%.4f"), f(sB["mean"], "%.4f"), fs(sD), verdict_brier(sD)))
                pr("                     log-loss model %s B %s | model-B %s" % (
                    f(cstats([la[k] for k in keys])["mean"], "%.4f"), f(cstats([lb[k] for k in keys])["mean"], "%.4f"), fs(lD)))
                if mdl == "M0":
                    bias_a = cvals(g, sample, h, mean_of(lambda r_: r_["o"] - r_["A"]), need=key)
                    bias_b = cvals(g, sample, h, mean_of(lambda r_: r_["o"] - r_["mid"]), need=key)
                    gap = cvals(g, sample, h, mean_of(lambda r_: r_["A"] - r_["mid"]), need=key)
                    pr("                     DESCRIPTIVE bias o-M0 %s o-B %s, mean(M0-mid) %s" % (
                        f(cstats(list(bias_a.values()))["mean"], "%+.4f"), f(cstats(list(bias_b.values()))["mean"], "%+.4f"), f(cstats(list(gap.values()))["mean"], "%+.4f")))
            # common set with C: M0, V1, V2, B, C all on the same rungs
            a3 = cvals(g, sample, h, mean_of(lambda r_: (r_["A"] - r_["o"]) ** 2), need="C")
            a1 = cvals(g, sample, h, mean_of(lambda r_: (r_["A1"] - r_["o"]) ** 2), need="C")
            a2 = cvals(g, sample, h, mean_of(lambda r_: (r_["A2"] - r_["o"]) ** 2), need="C")
            b3 = cvals(g, sample, h, mean_of(lambda r_: (r_["mid"] - r_["o"]) ** 2), need="C")
            c3 = cvals(g, sample, h, mean_of(lambda r_: (r_["C"] - r_["o"]) ** 2), need="C")
            k3 = sorted(c3)
            if k3:
                n3 = sum(len([r_ for r_ in (crows(k, h) or []) if r_["C"] is not None and (g == "COPPER" or r_["ev"] in GROUPS[g])]) for k in k3)
                pr("     common set with C (>= 5 two-sided rungs): clusters %d rungs %d | Brier M0 %.4f V1 %.4f V2 %.4f B %.4f C %.4f" % (
                    len(k3), n3, np.mean([a3[k] for k in k3]), np.mean([a1[k] for k in k3]), np.mean([a2[k] for k in k3]), np.mean([b3[k] for k in k3]), np.mean([c3[k] for k in k3])))
                pr("        M0-C %s" % fs(cstats([a3[k] - c3[k] for k in k3])))
                pr("        B-C  %s" % fs(cstats([b3[k] - c3[k] for k in k3])))
                pr("        M0-V2 %s   (centre-and-vol vs centre only)" % fs(cstats([a3[k] - a2[k] for k in k3])))
                pr("        V2-C %s   (same ladder vol, perp centre vs the ladder's own centre)" % fs(cstats([a2[k] - c3[k] for k in k3])))
            else:
                pr("     common set with C: no cluster with >= 5 two-sided rungs and a loo fit")
        pr("")
    pr("")

# ---- section 7: P&L
pr("=" * 110)
pr("7. ENTRY P&L (cents per contract, net of the taker fee, held to settlement, fill at the quoted touch; cluster value = mean over its entries)")
pr("   enter YES if fair - ask - fee >= m; NO if (1-fair) - noask - fee >= m.  verdict rule: candidate >= 30 clusters and t >= %.3f; no edge >= 10 clusters and |t| < 1; else unproven." % BAR)
pr("")
PNL = {}
for g in ("COPPER", "COPPERD", "COPPERW"):
    lab = "PRIMARY (prereg series)" if g == "COPPER" else "DESCRIPTIVE sub-split"
    pr("--- %s (%s) ---" % (g, lab))
    pr("%-6s %-3s %2s %4s | %5s %5s %6s %8s %7s %7s %6s %18s | %-9s | DESCRIPTIVE cluster mean at 100-lot fee" % ("sample", "mdl", "h", "m", "ent", "clus", "clall", "mean_c", "sd", "t", "win%", "boot95 CI", "verdict"))
    for mdl in MODELS:
        key = MKEY[mdl]
        for sample in ("ALL", "train", "test"):
            for h in HORIZONS:
                for m in MARGINS:
                    vals, v100, nent, nw, evn = [], [], 0, 0, 0
                    for c_ in universe:
                        if not in_group(c_, g):
                            continue
                        if sample != "ALL" and SPLIT[c_] != sample:
                            continue
                        rs = crows(c_, h)
                        if rs is None:
                            continue
                        rs = [r_ for r_ in rs if g == "COPPER" or r_["ev"] in GROUPS[g]]
                        evn += 1
                        en = entries(rs, m, key)
                        if en:
                            vals.append(float(np.mean([x["pnl"] for x in en])))
                            v100.append(float(np.mean([x["pnl100"] for x in en])))
                            nent += len(en)
                            nw += sum(1 for x in en if x["pnl"] > 0)
                    s = cstats(vals)
                    s100 = cstats(v100)
                    PNL[(g, sample, h, m, mdl)] = (s, nent, evn, nw)
                    pr("%-6s %-3s %2d %3.0fc | %5d %5d %6d %8s %7s %7s %5.1f%% %18s | %-9s | %s" % (
                        sample, mdl, h, 100 * m, nent, s["n"], evn, f(s["mean"], "%+.2f"), f(s["sd"], "%.2f"), f(s["t"], "%+.2f"), 100.0 * nw / nent if nent else float("nan"),
                        "n/a" if s["lo"] is None else "[%+.2f,%+.2f]" % (s["lo"], s["hi"]), verdict_pnl(s), f(s100["mean"], "%+.2f")))
            pr("")
    pr("")

# ---- section 8: verdict
rec_closes_8 = sorted(c for c in CL if all(EV[x]["src"] == "recorded" for x in CL[c]) and any(EV[x]["print"] is not None for x in CL[c]))
pr("=" * 110)
pr("8. VERDICT PER THE PREREG")
ne_all = OVER[("COPPER", 2)][0]
pr("clusters in the copper universe: %d (clusters containing D %d, W %d); prereg stop rule (< 10 events per series): %s" % (
    ne_all, OVER[("COPPERD", 2)][0], OVER[("COPPERW", 2)][0], "NOT triggered for the pooled series (>= 10 clusters); the W series alone is below 10" if ne_all >= 10 else "TRIGGERED: descriptive table only"))
pr("test-half clusters: %d (below 10: no 'no edge' call is possible on the test half)" % (ntot - ntrain))
mxn = max([v_[0]["n"] for k_, v_ in PNL.items() if k_[0] == "COPPER"] + [v_["n"] for k_, v_ in BRIER_RES.items() if k_[0] == "COPPER"])
pr("the 'candidate' bar needs >= 30 clusters: the largest cluster count in any COPPER cell is %d, so %s." % (mxn, "no cell can be a candidate" if mxn < 30 else "a candidate is possible"))
pr("clusters short of the 30-cluster bar: %d (history universe %d); history + recorded settled clusters if both were pooled (not done; different frame cadence): %d" % (
    max(0, 30 - ne_all), ne_all, ne_all + len(rec_closes_8)))
pr("")
pr("pass bar to build a bot (test half): model beats ladder mid on Brier with the cluster bootstrap CI wholly below 0,")
pr("AND >= 10 test entries on >= 8 clusters with positive mean at m = 5c; a FLOOR-DRIVEN horizon cannot pass.  All 12 (model, horizon) combinations:")
PASS = {}
for mdl in MODELS:
    for h in HORIZONS:
        sD = BRIER_RES[("COPPER", "test", h, mdl)]
        s5, nent5, evn5, nw5 = PNL[("COPPER", "test", h, 0.05, mdl)]
        c1 = sD["n"] > 1 and sD["hi"] is not None and sD["hi"] < 0
        c2 = nent5 >= 10 and s5["n"] >= 8 and s5["mean"] is not None and s5["mean"] > 0
        c3 = FLOORSHARE[h] <= 0.10
        PASS[(mdl, h)] = c1 and c2 and c3
        pr("  %s h=%2d  Brier model-B n=%d mean %s CI[%s,%s] wholly below 0: %s | 5c: entries %d clusters %d mean %s positive: %s | not floor-driven: %s | PASS: %s" % (
            mdl, h, sD["n"], f(sD["mean"], "%+.4f"), f(sD["lo"], "%+.4f"), f(sD["hi"], "%+.4f"), "yes" if c1 else "no", nent5, s5["n"], f(s5["mean"], "%+.2f"),
            "yes" if (s5["mean"] or 0) > 0 else "no", "yes" if c3 else "no", "YES" if PASS[(mdl, h)] else "no"))
HOR = list(HORIZONS)
real_pass = []
single = []
for mdl in MODELS:
    for i_, h in enumerate(HOR):
        if PASS[(mdl, h)]:
            nb_ = [HOR[j] for j in (i_ - 1, i_ + 1) if 0 <= j < len(HOR)]
            (real_pass if any(PASS[(mdl, x)] for x in nb_) else single).append((mdl, h))
pr("PASS BAR MET (a pass with a neighbouring horizon of the same model also passing): %s" % (real_pass if real_pass else "NO"))
pr("single-cell passes, not a bot (12 looks): %s" % (single if single else "none"))
pr("")
for sample in ("ALL", "test"):
    for mdl in MODELS:
        pr("cell verdicts, COPPER, %s, %s:" % (sample, mdl))
        for h in HORIZONS:
            pr("  h=%2d  Brier model-B: %s | P&L 3c: %s | P&L 5c: %s" % (h, verdict_brier(BRIER_RES[("COPPER", sample, h, mdl)]), verdict_pnl(PNL[("COPPER", sample, h, 0.03, mdl)][0]),
                                                                       verdict_pnl(PNL[("COPPER", sample, h, 0.05, mdl)][0])))
pr("")

# ---- section 9: descriptive extras
pr("=" * 110)
pr("9. DESCRIPTIVE (declared in the prereg, not tested)")
pr("9a. SECOND SAMPLE: RECORDED frames (2026-12-19 on; ~30-minute snapshots, sizes ignored), M0 from the same candles, settled clusters only.  Frame ts is a snapshot time, not an hour close.")
rec_closes = sorted(c for c in CL if all(EV[x]["src"] == "recorded" for x in CL[c]) and any(EV[x]["print"] is not None for x in CL[c]))
pr("recorded clusters with a print: %d %s" % (len(rec_closes), [(fmt(c), [x[2:] for x in CL[c]]) for c in rec_closes]))
REC = {}
for c_ in rec_closes:
    for x in CL[c_]:
        for h in HORIZONS:
            REC[(x, h)] = evaluate(EV[x], h)
pr("%-34s %3s %-14s %6s %6s %6s %6s %5s %5s | %5s %6s | %6s %6s %6s %6s | %3s %3s | candle spot vs recorded perp ref" % (
    "close / event", "h", "frame_ts", "S", "b%", "sig", "T_h", "two", "scr", "R", "lsd%", "brM0", "brV2", "brB", "brC", "e3", "e5"))
for c_ in rec_closes:
    for x in CL[c_]:
        for h in HORIZONS:
            c = REC[(x, h)]
            if c["reason"]:
                pr("%-34s %3d not evaluated: %s" % (fmt(c_) + " " + x[2:], h, c["reason"]))
                continue
            i_ = c["inp"]
            rs = c["rows"]
            rc = [r_ for r_ in rs if r_["C"] is not None]
            rp = REC_PERP.get(c["ts"])
            fit = c["fit"]
            pr("%-34s %3d %-14s %6.4f %6.3f %6.3f %6.2f %5d %5d | %5s %6s | %6.4f %6.4f %6.4f %6.4f | %3d %3d | %s" % (
                fmt(c_) + " " + x[2:], h, fmt(c["ts"]), i_["S"], 100 * i_["b"], i_["sigma"], i_["T"], c["n_two"], len(rs), ("%.2f" % fit["ratio"]) if fit else "n/a",
                ("%.3f" % (100 * fit["sd"])) if fit else "n/a",
                np.mean([(r_["A"] - r_["o"]) ** 2 for r_ in rs]) if rs else float("nan"), np.mean([(r_["A2"] - r_["o"]) ** 2 for r_ in rc]) if rc else float("nan"),
                np.mean([(r_["mid"] - r_["o"]) ** 2 for r_ in rs]) if rs else float("nan"), np.mean([(r_["C"] - r_["o"]) ** 2 for r_ in rc]) if rc else float("nan"),
                len(entries(rs, 0.03)), len(entries(rs, 0.05)),
                "perp ref %s bid %s ask %s open %s -> candle spot/ref - 1 = %+.3f%%" % (rp[2], rp[0], rp[1], rp[3], 100 * (i_["S"] / rp[2] - 1.0)) if rp and rp[2] else "no recorded perp row"))
pr("second-sample cluster stats (Brier M0 - B pooled over each cluster's events; 5c P&L of M0); n is tiny, descriptive only:")
for h in HORIZONS:
    ks = [c_ for c_ in rec_closes if any(not REC[(x, h)]["reason"] and REC[(x, h)]["rows"] for x in CL[c_])]
    d, pv = [], []
    for k in ks:
        rs = [r_ for x in CL[k] if not REC[(x, h)]["reason"] for r_ in REC[(x, h)]["rows"]]
        d.append(np.mean([(r_["A"] - r_["o"]) ** 2 for r_ in rs]) - np.mean([(r_["mid"] - r_["o"]) ** 2 for r_ in rs]))
        e5 = entries(rs, 0.05)
        if e5:
            pv.append(np.mean([x_["pnl"] for x_ in e5]))
    pr("  h=%2d Brier M0-B %s | 5c P&L %s" % (h, fs(cstats(d)), fs(cstats(pv), "%+.2f")))
pr("")

pr("9b. which side M0 leans (COPPER, ALL, m = 5c): rung-level entries by side (NOT clustered)")
for h in HORIZONS:
    ys, ns = [], []
    for c_ in universe:
        for x in entries(crows(c_, h) or [], 0.05):
            (ys if x["side"] == "Y" else ns).append(x["pnl"])
    pr("  h=%2d YES entries %d mean %s | NO entries %d mean %s" % (h, len(ys), f(np.mean(ys) if ys else None, "%+.2f"), len(ns), f(np.mean(ns) if ns else None, "%+.2f")))
pr("")

pr("9c. does M0's edge survive the ladder's own vol?  share of M0's 5c entries that V2 (same centre, the ladder's LOO sd) also takes on the SAME side at 5c (rung level, ALL; entries with a V2 value)")
for h in HORIZONS:
    n0 = n_same = n_noV2 = 0
    for c_ in universe:
        rs = crows(c_, h) or []
        e0 = entries(rs, 0.05, "A")
        e2 = {x["id"]: x["side"] for x in entries(rs, 0.05, "A2")}
        have2 = {r_["id"] for r_ in rs if r_["A2"] is not None}
        for x in e0:
            if x["id"] not in have2:
                n_noV2 += 1
                continue
            n0 += 1
            if e2.get(x["id"]) == x["side"]:
                n_same += 1
    pr("  h=%2d M0 entries with a V2 value %d, also taken by V2 on the same side %d (%.1f%%); M0 entries with no V2 value (< 5 two-sided rungs) %d" % (
        h, n0, n_same, 100.0 * n_same / n0 if n0 else float("nan"), n_noV2))
pr("")

SPLIT_B = None
pr("9d. is the basis noise the same size as the model's own diffusion?  (model log-sd to the close, % of price; basis b_e = print / perp close at each close)")
bsd = float(np.std([x[1] for x in BASIS], ddof=1))
pr("  basis b_e: sd across the %d closes %.3f%%; mean %.3f%%" % (len(BASIS), 100 * bsd, 100 * np.mean([x[1] for x in BASIS])))
for h in HORIZONS:
    sds = [100 * c["inp"]["hsd"] for (eid, hh), c in CELL.items() if hh == h and c["reason"] is None]
    pr("  h=%2d model sd of the move to the close: median %.3f%% (min %.3f%%, max %.3f%%); basis sd / median model sd = %.2f" % (
        h, statistics.median(sds), min(sds), max(sds), 100 * bsd / statistics.median(sds)))
pr("")

pr("9e. POST-HOC (written after seeing sections 5 and 9d; not pre-registered, no model uses it): hourly return RMS by UTC hour of the candle END, annualised on open hours, all candle history incl. the test half")
_byh = collections.defaultdict(list)
for _e_, _d_, _r_ in RET:
    _byh[int(_e_ % 86400 // 3600)].append(_r_)
_all = [r_ for v_ in _byh.values() for r_ in v_]
_rms = lambda v_: math.sqrt(sum(x_ * x_ for x_ in v_) / len(v_)) * math.sqrt(H_YEAR)    # noqa: E731
pr("  all consecutive-candle returns %d: annualised RMS %.3f" % (len(_all), _rms(_all)))
pr("  by candle end hour (Z): " + " ".join("%02d:%.2f(n%d)" % (h_, _rms(_byh[h_]), len(_byh[h_])) for h_ in sorted(_byh)))
_last2 = [r_ for h_ in (21, 22) for r_ in _byh.get(h_, [])]
_last2b = [r_ for h_ in (19, 20, 21, 22) for r_ in _byh.get(h_, [])]
pr("  the last two returns before a 22:00Z close (ending 21:00 and 22:00): annualised RMS %.3f (n %d); the last four (ending 19-22): %.3f (n %d); ratio to all returns %.2f and %.2f" % (
    _rms(_last2), len(_last2), _rms(_last2b), len(_last2b), _rms(_last2) / _rms(_all), _rms(_last2b) / _rms(_all)))
pr("")

pr("9f. MODEL-FREE B vs C over ALL history copper events with frames (no candle needed; frames from the first history frame; cluster = close; same rung filter; C needs >= 5 two-sided uncrossed rungs)")
pr("  note: this uses events from before the perp candle file starts; 'closes' counts distinct closes with >= 1 scored rung with a C value")
for h in HORIZONS:
    ds = []
    ncl = 0
    for c_ in sorted(CL):
        rs_all = []
        for x in CL[c_]:
            if x not in ALLHIST or EV[x]["src"] != "history":
                continue
            frs = ALLHIST[x]
            keys_ = [y[0] for y in frs]
            tg = EV[x]["close"] - h * 3600.0
            j = bisect.bisect_right(keys_, tg + 1e-6) - 1
            if j < 0 or tg - frs[j][0] > MAXSTALE:
                continue
            rungs_ = frs[j][1]
            two_ = sorted([r for r in rungs_ if r["yb"] is not None and r["ya"] is not None and r["K"] is not None and r["ya"] >= r["yb"]], key=lambda r: r["K"])
            if len(two_) < 5:
                continue
            mids_ = [(r["K"], (r["yb"] + r["ya"]) / 2.0) for r in two_]
            for k, r in enumerate(two_):
                if not (r["ya"] - r["yb"] <= SPREAD_MAX + 1e-9 and MID_LO <= mids_[k][1] <= MID_HI) or r["id"] not in OUTC:
                    continue
                try:
                    cf = loo_fair(mids_, k)[0]
                except Exception:
                    continue
                o = float(OUTC[r["id"]][0])
                rs_all.append(((mids_[k][1] - o) ** 2, (cf - o) ** 2))
        if rs_all:
            ncl += 1
            ds.append(float(np.mean([a for a, b in rs_all]) - np.mean([b for a, b in rs_all])))
    pr("  h=%2d closes %2d  Brier B - C %s" % (h, ncl, fs(cstats(ds))))
pr("")

# ---- section 10: verification in a second code path
pr("=" * 110)
pr("10. VERIFICATION: a model fair and a whole P&L cell recomputed in a second code path (pure python, math.erf, own weekday / schedule / basis / sigma / fee code)")


def erf_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def v_fee(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


_V_C = sorted((int(r_[0]), float(r_[4])) for r_ in json.load(open(DATA / "cache" / "perp_candles.json"))["candles"][PERP])
_V_OPEN = {t for t, _ in _V_C}
_V_CNT = collections.Counter()
_V_TOT = collections.Counter()
for _d in range(calendar.timegm((2026, 11, 30, 0, 0, 0)) // 86400, calendar.timegm((2026, 12, 23, 0, 0, 0)) // 86400 + 1):
    for _h in range(24):
        _V_TOT[((_d + 3) % 7, _h)] += 1
        if _d * 86400 + _h * 3600 in _V_OPEN:
            _V_CNT[((_d + 3) % 7, _h)] += 1
_V_NSLOT = sum(1 for _w in range(7) for _h in range(24) if _V_CNT[(_w, _h)] / _V_TOT[(_w, _h)] >= 0.75)
_V_H = _V_NSLOT * 365.25 / 7.0
_V_BY = {}                # close -> (print, print time)
for _ev, _v in panel.prints(str(DATA)).items():
    if _v.get("series") in SERIES and _v.get("v") is not None and _v.get("ts") is not None:
        _k = float(_v["close"])
        if _k not in _V_BY or float(_v["ts"]) < _V_BY[_k][1]:
            _V_BY[_k] = (float(_v["v"]), float(_v["ts"]))
_V_CL = {t + 3600: cl for t, cl in _V_C}
_V_CACHE = {}


def v_inputs(ts_frame, close):
    key = (ts_frame, close)
    if key in _V_CACHE:
        return _V_CACHE[key]
    T = 0.0
    x = (int(ts_frame) // 3600) * 3600
    while x < close:
        a, b2 = max(x, ts_frame), min(x + 3600, close)
        wd = (int(x // 86400) + 3) % 7
        hh = int(x % 86400 // 3600)
        if b2 > a and _V_CNT[(wd, hh)] / _V_TOT[(wd, hh)] >= 0.75:
            T += (b2 - a) / 3600.0
        x += 3600
    S = [cl for t, cl in _V_C if t + 3600 <= ts_frame][-1]
    rets = []
    for i in range(1, len(_V_C)):
        if _V_C[i][0] - _V_C[i - 1][0] == 3600 and _V_C[i][0] + 3600 <= ts_frame:
            rets.append((_V_C[i][0] // 86400, math.log(_V_C[i][1] / _V_C[i - 1][1])))
    dts = sorted({d for d, _ in rets})[-7:]
    sel = [r for d, r in rets if d in dts]
    hr = math.sqrt(sum(r * r for r in sel) / len(sel))
    sig = max(0.15, hr * math.sqrt(_V_H))
    bl = [(_V_BY[k][0] / _V_CL[int(k)] - 1.0) for k in sorted(_V_BY) if k < ts_frame and _V_BY[k][1] <= ts_frame and int(k) in _V_CL]
    bb = sum(bl) / len(bl) if len(bl) >= 3 else 0.0
    _V_CACHE[key] = dict(S=S, T=T, sig=sig, b=bb, nret=len(sel), Sp=S * (1.0 + bb))
    return _V_CACHE[key]


def v_fair(K, ts_frame, close):
    q = v_inputs(ts_frame, close)
    return 1.0 - erf_cdf((math.log(K + 0.005) - math.log(q["Sp"])) / (q["sig"] * math.sqrt(q["T"] / _V_H))), q


vk = None
for c_ in universe:
    if SPLIT[c_] == "test":
        for x in CL[c_]:
            if not CELL[(x, 4)]["reason"] and CELL[(x, 4)]["rows"]:
                vk = (x, CELL[(x, 4)])
                break
    if vk:
        break
if vk:
    eid, c = vk
    r_ = c["rows"][len(c["rows"]) // 2]
    fv, aux = v_fair(r_["K"], c["ts"], EV[eid]["close"])
    pr("VER1 model fair of %s strike %.2f, h=4 frame %s: main path A = %.10f ; second path = %.10f ; abs diff %.2e" % (
        eid[2:], r_["K"], fmt(c["ts"]), r_["A"], fv, abs(r_["A"] - fv)))
    pr("   second-path inputs: S %.4f T %.3f sigma %.5f b %.5f nret %d | main-path inputs: S %.4f T %.3f sigma %.5f b %.5f nret %d" % (
        aux["S"], aux["T"], aux["sig"], aux["b"], aux["nret"], c["inp"]["S"], c["inp"]["T"], c["inp"]["sigma"], c["inp"]["b"], c["inp"]["nret"]))
vals = []
nent_v = 0
for c_ in universe:
    pl = []
    for x in CL[c_]:
        c = CELL[(x, 4)]
        if c["reason"]:
            continue
        for r_ in c["rows"]:
            fv, _ = v_fair(r_["K"], c["ts"], EV[x]["close"])
            yb, ya = r_["yb"], r_["ya"]
            na = r_["na"]
            if fv - ya - v_fee(ya) >= 0.05 - 1e-12:
                pl.append((r_["o"] - ya - v_fee(ya)) * 100.0)
            elif (1.0 - fv) - na - v_fee(na) >= 0.05 - 1e-12:
                pl.append(((1.0 - r_["o"]) - na - v_fee(na)) * 100.0)
    if pl:
        vals.append(sum(pl) / len(pl))
        nent_v += len(pl)
mv = sum(vals) / len(vals) if vals else float("nan")
sdv = math.sqrt(sum((x - mv) ** 2 for x in vals) / (len(vals) - 1)) if len(vals) > 1 else float("nan")
tv = mv / (sdv / math.sqrt(len(vals))) if len(vals) > 1 and sdv > 0 else float("nan")
s_main, nent_m, evn_m, nw_m = PNL[("COPPER", "ALL", 4, 0.05, "M0")]
pr("VER2 COPPER ALL h=4 m=5c M0: main path entries %d clusters %d mean %s t %s ; second path entries %d clusters %d mean %.6f t %.6f" % (
    nent_m, s_main["n"], f(s_main["mean"], "%.6f"), f(s_main["t"], "%.6f"), nent_v, len(vals), mv, tv))
pr("   abs diff of cluster mean %.2e, of t %.2e" % (abs((s_main["mean"] or 0) - mv), abs((s_main["t"] or 0) - tv) if s_main["t"] is not None and tv == tv else float("nan")))
pr("")
pr("END")
