#!/usr/bin/env python3
"""END-LABEL RE-EXECUTION (2026-12-26) of research/notes/p1-hist-perpfair-brent-2026-12-25.py under
research/notes/p1-hist-perpfair-2026-12-26.prereg-addendum.txt: a perp candle with label s ENDS at s and covers [s-3600, s).
Only the candle-label logic differs from the 12-25 script: C_OPEN = label - 3600 and C_END = label (so the observed weekly schedule,
the consecutive-candle returns and their dates, the spot, the basis observation 'candle ending at the close' and the frame start all
follow 'label s ends at s'), the second-path verification, the printed candle texts, plus a look-ahead assertion.  No parameter,
margin, horizon, split or bar was changed.  Also added: sys.dont_write_bytecode (so the run writes nothing in the repo).
Run: python3 -I <this file> > <out file>

P1 quant: does a perp-based fair (hourly perp candle + trading-time realised vol) price the BRENT daily/weekly ladders
better than the ladder's own mid, on Kalshi's own history?  Read-only, deterministic, numpy + scipy, prints text.

Design frozen in research/notes/p1-hist-perpfair-2026-12-25.prereg.txt BEFORE any number below was computed.  This file
implements it as written.  Nothing is tuned; there is exactly one model (A) and the two frozen alternatives (B ladder mid,
C ladder leave-one-out lognormal fit).  Anything not in the prereg is labelled DESCRIPTIVE in the output.

Run:  python3 -I research/notes/p1-hist-perpfair-brent-2026-12-25.py > research/notes/p1-hist-perpfair-brent-2026-12-25.out.txt
Reads only data/ (engine.panel: history_markets, history_frames, prints, outcomes, frames; data/cache/perp_candles.json) and
engine.fees.  Writes nothing.  No Kalshi connector.  Caveats carried by every number: history yb/ya are the CLOSING best
bid/ask of one hour (sizes 0, so a taker fill at the touch is an assumption), there are no perps in history frames.

IMPLEMENTATION CHOICES the prereg left open (all fixed here before the first run, none tuned):
  I1 trading hours: the repo's closure rule (Fri 22:00-Sun 23:00Z) is intersected with the perp's OBSERVED weekly schedule
     (an hour-of-week slot is open if candles exist in >= 75% of the weekday-matched dates 2026-11-30..2026-12-23); Brent's
     perp has no Sat/Sun candles, a daily gap 23:00-24:00Z and a Thursday gap 09:00-11:00Z.  T = open hours (fractional for
     a frame not on the hour) between the frame ts and the event close; H = open slots per week * 365.25/7.
     A repo-closure-only T is run once as DESCRIPTIVE (section 9b).
  I2 returns: hourly log returns of consecutive candles only (a gap is NOT a return); window = returns of the 7 most recent
     UTC dates that have candles ending <= t; zero-mean RMS; >= 24 returns needed else the frame has no model fair.
  I3 basis b: one value per distinct event close (print/100 / close of the candle ENDING at that close - 1); b_t = mean over
     events with close < t; b = 0 when fewer than 3 such events.  The print is taken from engine.panel.prints.
  I4 frame: the last frame of that event with ts <= close - h, rejected if older than target - 90 minutes.
  I5 rungs: two-sided (yb and ya present), not crossed (ya >= yb), spread <= 0.10, mid in [0.03, 0.97]; (C) is fitted to ALL
     two-sided uncrossed rungs of the frame (>= 5 needed, the scorer's rule) and read on the held-out rung.
  I6 log-loss clips probabilities at 1e-4; fee = engine.fees.kalshi_fee(p, 1) (one contract, rounded up to the cent), which
     is the prereg's ceil(7p(1-p)100)/100 read as ceil(0.07 p (1-p) 100)/100; the 100-lot average is DESCRIPTIVE.
  I7 events: one cluster per event id.
  I8 split: events with a valid model fair at h = 2, by close time; first n//2 = train, the rest = test.
"""
import sys
sys.dont_write_bytecode = True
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

ROOT = Path("/home/claude/kalshi-capital")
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
MAXSTALE = 5400.0
EPS = 1e-4
SCHED_FRAC = 0.75
SERIES = ("KXBRENTD", "KXBRENTW")
PERP = "KXBRENTFUTURE"
FUND_BAR = 3.3          # prereg: candidate needs >= 30 clusters and t >= 3.3 (then Bonferroni on top)
GROUPS = {"BRENT": ("KXBRENTD", "KXBRENTW"), "BRENTD": ("KXBRENTD",), "BRENTW": ("KXBRENTW",)}
SECOND_START = 1797638400.0   # 2026-12-19 00:00Z: recorded frames only exist from here


def pr(s=""):
    print(s)


def fmt(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%a %m-%d %H:%M")


# ------------------------------------------------------------------------------------------------ fees, loo_fair
def fee1(p):
    return efees.kalshi_fee(p, 1)


def fee100(p):
    return efees.kalshi_fee(p, 100) / 100.0


def in_weekend_closure(ts):
    """scripts/backtest.py verbatim: Friday 22:00 to Sunday 23:00 UTC."""
    d = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)
    wd, h = d.weekday(), d.hour
    return (wd == 4 and h >= 22) or wd == 5 or (wd == 6 and h < 23)


def loo_fair(rungs, k):
    """research/notes/code/p6_ladder_event_scorer.py (the scorer), verbatim: fit (L, sd) to every rung but k, predict k.
    rungs: list of (K, mid)."""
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


# ------------------------------------------------------------------------------------------------ perp candles
CAND = json.load(open(DATA / "cache" / "perp_candles.json"))["candles"][PERP]
CAND = sorted(CAND, key=lambda r: r[0])
C_END = [float(r[0]) for r in CAND]            # END-LABEL (addendum): label s ends at s ...
C_OPEN = [t - 3600.0 for t in C_END]            # ... and covers [s - 3600, s)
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
H_REPO = 119 * 365.25 / 7.0


def open_hours(t, close, repo_only=False):
    """open perp hours inside [t, close): overlap of each open hour slot with the interval (fractional first hour)."""
    x = math.floor(t / 3600.0) * 3600.0
    tot = 0.0
    while x < close:
        lo, hi = max(x, t), min(x + 3600.0, close)
        if hi > lo:
            if repo_only:
                ok = not in_weekend_closure(x)
            else:
                ok = (WDAY(x), int(x % 86400 // 3600)) in SLOTS and not in_weekend_closure(x)
            if ok:
                tot += (hi - lo) / 3600.0
        x += 3600.0
    return tot


# hourly returns of consecutive candles only
RET = []     # (end_ts, date, r)
for i in range(1, len(CAND)):
    if abs(C_OPEN[i] - C_OPEN[i - 1] - 3600.0) < 1e-6 and C_CLOSE[i] > 0 and C_CLOSE[i - 1] > 0:
        RET.append((C_END[i], DAYNUM(C_OPEN[i]), math.log(C_CLOSE[i] / C_CLOSE[i - 1])))
RET_END = [r[0] for r in RET]


LOOKAHEAD = {"cells": 0, "max_gap_h": 0.0}


def spot(t):
    j = bisect.bisect_right(C_END, t + 1e-6) - 1
    if j < 0:
        return None, None
    assert C_END[j] <= t + 1e-6, "NO LOOK-AHEAD: spot candle end <= frame ts"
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
HAZ = dict(frames_hist=0, frames_rec=0, dup_in_frame=0, offhour=0)


def _slim(d):
    out = []
    for mid, m in d.items():
        st = m.get("strike") or {}
        out.append(dict(id=mid, K=st.get("floor") if st.get("type") == "greater" else None, yb=m.get("yb"), ya=m.get("ya"), na=m.get("na"), nb=m.get("nb")))
    return out


def load_frames():
    for fr in panel.history_frames(str(DATA), start=FIRST_END):
        HAZ["frames_hist"] += 1
        if fr["ts"] % 3600 != 0:
            HAZ["offhour"] += 1
        per = collections.defaultdict(dict)
        for m in fr["markets"]:
            if m.get("series") not in SERIES:
                continue
            if m["id"] in per[m["event"]]:
                HAZ["dup_in_frame"] += 1
            per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            if eid in EV:
                EV[eid]["frames"].append((float(fr["ts"]), _slim(d)))
    for fr in panel.frames(str(DATA), start=SECOND_START):
        HAZ["frames_rec"] += 1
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

# basis events: one per distinct close
BASIS = []       # (close, b, print, perp_close_at_close, settle_ts)
_seen_close = set()
for _eid, _e in sorted(EV.items(), key=lambda x: (x[1]["close"], x[0])):
    if _e["print"] is None or _e["close"] in _seen_close:
        continue
    _j = bisect.bisect_left(C_END, _e["close"] - 1e-6)
    if _j < len(C_END) and abs(C_END[_j] - _e["close"]) < 1e-6:
        _seen_close.add(_e["close"])
        BASIS.append((_e["close"], (_e["print"] / 100.0) / C_CLOSE[_j] - 1.0, _e["print"], C_CLOSE[_j], _e["settle_ts"]))
BASIS.sort()


def basis_at(t):
    prior = [x for x in BASIS if x[0] < t]
    if len(prior) < 3:
        return 0.0, len(prior)
    return sum(x[1] for x in prior) / len(prior), len(prior)


def model_inputs(t, close, repo_only=False):
    S, send = spot(t)
    if S is None:
        return None, "no_candle"
    assert send <= t + 1e-6, "NO LOOK-AHEAD: spot candle end <= frame ts"
    LOOKAHEAD["cells"] += 1
    LOOKAHEAD["max_gap_h"] = max(LOOKAHEAD["max_gap_h"], (t - send) / 3600.0)
    hr, n = realised(t)
    if hr is None or n < MINRET:
        return None, "few_returns"
    T = open_hours(t, close, repo_only)
    if T <= 0:
        return None, "T0"
    H = H_REPO if repo_only else H_YEAR
    raw = hr * math.sqrt(H)
    sig = max(FLOOR, raw)
    b, nb = basis_at(t)
    return dict(S=S, stale=(t - send) / 3600.0, nret=n, raw=raw, sigma=sig, floor_hit=raw < FLOOR, T=T, H=H, b=b, nb=nb,
                Sp=S * 100.0 * (1.0 + b)), None


def fairA(inp, K):
    sd = inp["sigma"] * math.sqrt(inp["T"] / inp["H"])
    return float(1.0 - ndtr((math.log(K) - math.log(inp["Sp"])) / sd))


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


def evaluate(e, h, repo_only=False):
    out = dict(reason=None)
    fr, why = pick_frame(e, h)
    if fr is None:
        out["reason"] = why
        return out
    ts, rungs = fr
    out["ts"] = ts
    out["n_all"] = len(rungs)
    inp, why = model_inputs(ts, e["close"], repo_only)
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
    rows = []
    for k, r in enumerate(two):
        mid = mids[k][1]
        if not (r["ya"] - r["yb"] <= SPREAD_MAX + 1e-9 and MID_LO <= mid <= MID_HI):
            continue
        if r["id"] not in OUTC:
            continue
        o = float(OUTC[r["id"]][0])
        c = None
        if len(two) >= 5:
            try:
                c = loo_fair(mids, k)[0]
            except Exception:
                c = None
        na = r["na"] if r["na"] is not None else 1.0 - r["yb"]
        rows.append(dict(id=r["id"], K=r["K"], yb=r["yb"], ya=r["ya"], na=na, mid=mid, o=o, A=fairA(inp, r["K"]), C=c))
    out["rows"] = rows
    return out


def entries(rows, m):
    res = []
    for r in rows:
        A = r["A"]
        if A - r["ya"] - fee1(r["ya"]) >= m - 1e-12:
            res.append(dict(side="Y", px=r["ya"], pnl=(r["o"] - r["ya"] - fee1(r["ya"])) * 100.0, pnl100=(r["o"] - r["ya"] - fee100(r["ya"])) * 100.0, A=A))
        elif (1.0 - A) - r["na"] - fee1(r["na"]) >= m - 1e-12:
            res.append(dict(side="N", px=r["na"], pnl=((1.0 - r["o"]) - r["na"] - fee1(r["na"])) * 100.0,
                            pnl100=((1.0 - r["o"]) - r["na"] - fee100(r["na"])) * 100.0, A=A))
    return res


# ------------------------------------------------------------------------------------------------ statistics
def cstats(vals):
    """event-cluster mean, sd, t, bootstrap 95% CI (10,000 resamples of clusters, seed 20261225)."""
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


def verdict_pnl(s, bar):
    """prereg: candidate = >= 30 clusters, t >= 3.3 (and the Bonferroni z over the reported cells); no edge = >= 10 clusters
    and |t| < 1; else unproven."""
    if s["n"] >= 30 and s["t"] is not None and s["t"] >= bar:
        return "candidate"
    if s["n"] >= 10 and s["t"] is not None and abs(s["t"]) < 1.0:
        return "no edge"
    return "unproven"


def verdict_brier(s, bar):
    """same rule on the Brier difference A - B, where a favourable result is NEGATIVE (model better)."""
    if s["n"] >= 30 and s["t"] is not None and -s["t"] >= bar:
        return "candidate"
    if s["n"] >= 10 and s["t"] is not None and abs(s["t"]) < 1.0:
        return "no edge"
    return "unproven"


# ================================================================================================ report
pr("P1 PERP-FAIR ON BRENT HISTORY  (paper only, read-only; prereg research/notes/p1-hist-perpfair-2026-12-25.prereg.txt)")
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
    for mid in e["ids"]:
        rec = HM.get(mid)
        if rec:
            ks[(rec["m"].get("strike") or {}).get("floor")] += 1
    dupK += 1 if any(c > 1 for c in ks.values()) else 0
pr("events with two market ids at the same strike: %d" % dupK)
pr("history events %d (D %d, W %d); recorded-only events %d" % (
    sum(1 for e in EV.values() if e["src"] == "history"), sum(1 for e in EV.values() if e["src"] == "history" and e["series"] == "KXBRENTD"),
    sum(1 for e in EV.values() if e["src"] == "history" and e["series"] == "KXBRENTW"), sum(1 for e in EV.values() if e["src"] == "recorded")))
pr("history frames read from the first candle end (%s): %d (off-the-hour ts: %d); duplicate market ids inside one frame: %d; recorded frames from 2026-12-19: %d" % (
    fmt(FIRST_END), HAZ["frames_hist"], HAZ["offhour"], HAZ["dup_in_frame"], HAZ["frames_rec"]))
tot = cross = bidonly = askonly = none = both = 0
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
pr("rung-quote observations in HISTORY Brent frames (from the first candle): %d; two-sided %d; bid only %d; ask only %d; neither %d; crossed (ya < yb, among two-sided) %d" % (
    tot, both, bidonly, askonly, none, cross))
ties = mism = nres = 0
for mid, rec in HM.items():
    m = rec["m"]
    if m.get("series") not in SERIES:
        continue
    if rec.get("v") is None or rec.get("res") is None:
        nres += 1
        continue
    K = (m.get("strike") or {}).get("floor")
    if abs(rec["v"] - K) < 1e-9:
        ties += 1
    if (1.0 if rec["v"] > K else 0.0) != float(rec["res"]):
        mism += 1
pr("history rungs without print or result: %d; rungs with print == strike (ties): %d; rungs whose result differs from (print > strike): %d" % (nres, ties, mism))
tl = [(rec["m"]["event"][2:], rec["m"]["strike"]["floor"], rec["v"], rec.get("res")) for rec in HM.values() if rec["m"].get("series") in SERIES and rec.get("v") is not None
      and abs(rec["v"] - rec["m"]["strike"]["floor"]) < 1e-9]
pr("  ties (event, strike, print, result): %s ; close of the latest tie: %s (the candle window starts 2026-11-25, so no tie is in the overlap)" % (
    tl, fmt(max(float(HM[i]["m"]["close"]) for i in HM if HM[i]["m"].get("series") in SERIES and HM[i].get("v") is not None and abs(HM[i]["v"] - HM[i]["m"]["strike"]["floor"]) < 1e-9)) if tl else "none"))
c21 = sorted(set(float(r_["m"]["close"]) for r_ in HM.values() if r_["m"].get("series") in SERIES and datetime.datetime.fromtimestamp(float(r_["m"]["close"]), datetime.timezone.utc).hour == 21))
pr("  ladder closes at 21:00Z (EDT, before the clocks changed): %d, %s .. %s; all other closes are 22:00Z" % (
    len(c21), fmt(c21[0]) if c21 else "-", fmt(c21[-1]) if c21 else "-"))
oc_bad = sum(1 for mid, rec in HM.items() if rec["m"].get("series") in SERIES and mid in OUTC and rec.get("res") is not None and float(OUTC[mid][0]) != float(rec["res"]))
pr("panel.outcomes vs history result disagreements: %d" % oc_bad)
evs = sorted([(e["close"], eid) for eid, e in EV.items() if e["print"] is not None and e["src"] == "history"])
rep = [(fmt(c1), EV[i1]["print"]) for (c1, i1), (c2, i2) in zip(evs, evs[1:]) if EV[i1]["print"] == EV[i2]["print"]]
pr("history events whose print equals the previous event's print exactly: %d %s" % (len(rep), rep[:5]))
pr("")

# ---- section 2: perp hours
pr("=" * 110)
pr("2. PERP %s CANDLES AND HOURS" % PERP)
pr("candles %d, first covered-hour start %s, last covered-hour start %s (END-LABEL: a candle labelled s covers [s-1h, s), ends at s; first label %s, last label %s); duplicate labels %d" % (
    len(CAND), fmt(C_OPEN[0]), fmt(C_OPEN[-1]), fmt(C_END[0]), fmt(C_END[-1]), len(C_OPEN) - len(set(C_OPEN))))
ohlc_bad = sum(1 for r_ in CAND if not (r_[2] >= max(r_[1], r_[4]) - 1e-12 and r_[3] <= min(r_[1], r_[4]) + 1e-12))
pr("candles failing high >= max(o,c) / low <= min(o,c): %d; zero-volume candles: %d; close range %.4f..%.4f (x100 = USD)" % (
    ohlc_bad, sum(1 for r_ in CAND if not r_[5]), min(C_CLOSE), max(C_CLOSE)))
gaps = collections.Counter()
big = []
for i in range(1, len(C_OPEN)):
    d = (C_OPEN[i] - C_OPEN[i - 1]) / 3600.0
    if d != 1.0:
        gaps[int(d)] += 1
        if d > 4:
            big.append((fmt(C_OPEN[i - 1]), fmt(C_OPEN[i]), d))
pr("gaps between consecutive candle opens (hours step: count): %s" % dict(sorted(gaps.items())))
pr("gaps over 4 h: %s" % big)
pr("observed weekly schedule: hour slots counted open (>= %.0f%% of weekday-matched dates 2026-11-30..12-23): %d per week; H = %.1f open hours/year; repo-rule H = %.1f" % (
    100 * SCHED_FRAC, len(SLOTS), H_YEAR, H_REPO))
names = "Mon Tue Wed Thu Fri Sat Sun".split()
for wd in range(7):
    openh = [h for h in range(24) if (wd, h) in SLOTS]
    closed = [h for h in range(24) if (wd, h) not in SLOTS]
    pr("  %s open slots %d, closed hour-starts (Z): %s" % (names[wd], len(openh), closed if len(closed) < 24 else "all"))
part = [(names[wd], h, round(fr_, 2)) for (wd, h), fr_ in sorted(SLOTFREQ.items()) if 0 < fr_ < 1]
pr("  slots with a candle on some but not all of those dates: %s" % part)
pr("repo closure (Fri 22:00-Sun 23:00Z) vs observed: [the 12-25 text here described start-label candles; under END-LABEL the schedule slots above are covered-hour starts = label - 1 h, so read the slot lists above, not the 12-25 sentence]")
ev_close = sorted(set(datetime.datetime.fromtimestamp(e["close"], datetime.timezone.utc).strftime("%H:%M") for e in EV.values()))
pr("ladder settlement time (market close) hours seen: %s (22:00Z = 5pm EST); weekdays of closes: D %s, W %s" % (
    ev_close, sorted(set(names[WDAY(e["close"])] for e in EV.values() if e["series"] == "KXBRENTD")),
    sorted(set(names[WDAY(e["close"])] for e in EV.values() if e["series"] == "KXBRENTW"))))
pr("")

# ---- section 3: basis
pr("=" * 110)
pr("3. BASIS  b_e = (print/100) / (perp close of the candle ending at the event close) - 1   (prereg: expanding mean over events closed before t)")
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
missing = [(fmt(e["close"]), e["series"]) for e in sorted(EV.values(), key=lambda x: x["close"]) if e["print"] is not None and e["close"] not in _seen_close and e["close"] >= FIRST_END]
pr("events in the candle period with a print but no candle ending at the close (excluded from the basis, still scored): %s" % missing)
bs = np.array([x[1] for x in BASIS])
pr("basis over %d events: mean %.3f%%, sd %.3f%%, min %.3f%%, max %.3f%%; consecutive-change jumps >= 0.5pp (descriptive threshold, set before running): %s" % (
    len(bs), 100 * bs.mean(), 100 * bs.std(ddof=1), 100 * bs.min(), 100 * bs.max(), jumps))
pr("(Brent futures roll monthly; the January contract expired 2026-11-30.  Look at the rows around 11-30 / 12-01 above.)")
pr("")

# ---- section 4: evaluate everything
CELL = {}
reasons = collections.Counter()
for eid, e in EV.items():
    if e["src"] != "history":
        continue
    for h in HORIZONS:
        CELL[(eid, h)] = evaluate(e, h)
        if CELL[(eid, h)]["reason"]:
            reasons[(h, CELL[(eid, h)]["reason"])] += 1

universe = sorted([(e["close"], eid) for eid, e in EV.items() if e["src"] == "history" and CELL[(eid, 2)]["reason"] is None])
ntot = len(universe)
ntrain = ntot // 2
SPLIT = {}
for i, (c_, eid) in enumerate(universe):
    SPLIT[eid] = "train" if i < ntrain else "test"

pr("=" * 110)
pr("4. OVERLAP: events and rungs actually available (history frames x perp candles)")
pr("universe (history events with a valid model fair at h = 2): %d events -> train %d (closes %s .. %s), test %d (closes %s .. %s)" % (
    ntot, ntrain, fmt(universe[0][0]) if universe else "", fmt(universe[ntrain - 1][0]) if ntrain else "",
    ntot - ntrain, fmt(universe[ntrain][0]) if ntot > ntrain else "", fmt(universe[-1][0]) if universe else ""))
for g, ss in GROUPS.items():
    ne = sum(1 for c_, eid in universe if EV[eid]["series"] in ss)
    pr("  %-7s universe events %d%s" % (g, ne, "   <-- FEWER THAN 10: descriptive only" if ne < 10 else ""))
pr("history events with no model fair at h = 2 (not in the candle window or fewer than %d returns): %d of %d" % (
    MINRET, sum(1 for eid, e in EV.items() if e["src"] == "history" and CELL[(eid, 2)]["reason"]), sum(1 for e in EV.values() if e["src"] == "history")))
pr("reasons a (event, h) cell is not evaluated, over ALL history events (key (h, reason): count): %s" % dict(sorted(reasons.items())))
pr("")
pr("per group x horizon: events with a model fair; events with >= 1 scored rung; frame rungs; two-sided; crossed; one-sided; scored (spread<=0.10 & mid in [0.03,0.97]); scored with loo (C); entries at 3c / 5c")
pr("%-7s %3s %6s %8s %8s %9s %8s %9s %8s %8s %8s %8s" % ("group", "h", "events", "ev_scr", "rungs", "two-sided", "crossed", "one-sided", "scored", "with_C", "ent3c", "ent5c"))
OVER = {}
for g, ss in GROUPS.items():
    for h in HORIZONS:
        cells = [CELL[(eid, h)] for c_, eid in universe if EV[eid]["series"] in ss and CELL[(eid, h)]["reason"] is None]
        ne = len(cells)
        evs_scored = sum(1 for c in cells if c["rows"])
        row = dict(n_all=sum(c["n_all"] for c in cells), n_two=sum(c["n_two"] for c in cells), cr=sum(c["n_crossed"] for c in cells),
                   one=sum(c["n_onesided"] for c in cells), sc=sum(len(c["rows"]) for c in cells),
                   wc=sum(1 for c in cells for r_ in c["rows"] if r_["C"] is not None),
                   e3=sum(len(entries(c["rows"], 0.03)) for c in cells), e5=sum(len(entries(c["rows"], 0.05)) for c in cells))
        OVER[(g, h)] = (ne, evs_scored, row)
        pr("%-7s %3d %6d %8d %8d %9d %8d %9d %8d %8d %8d %8d" % (g, h, ne, evs_scored, row["n_all"], row["n_two"], row["cr"], row["one"], row["sc"], row["wc"], row["e3"], row["e5"]))
ok_cells = [c for c in CELL.values() if c["reason"] is None]
pr("model inputs over %d evaluated cells: max staleness of the spot candle vs the frame ts %.1f h; cells with spot older than 3 h: %d (weekend / holiday frames carry the last close)" % (
    len(ok_cells), max(c["inp"]["stale"] for c in ok_cells), sum(1 for c in ok_cells if c["inp"]["stale"] > 3.0)))
raw_s = [c["inp"]["raw"] for c in ok_cells]
pr("realised vol (annualised, before the floor) over evaluated cells: min %.3f median %.3f max %.3f; below the 0.15 floor in %d of %d cells" % (
    min(raw_s), statistics.median(raw_s), max(raw_s), sum(1 for c in ok_cells if c["inp"]["floor_hit"]), len(ok_cells)))
for part_ in ("train", "test"):
    cs = [c for (eid, h), c in CELL.items() if c["reason"] is None and SPLIT.get(eid) == part_]
    xs = [c["inp"]["raw"] for c in cs]
    bb = [c["inp"]["b"] for c in cs]
    pr("  %s cells %d: realised vol min %.3f median %.3f max %.3f, floor binds in %d; basis b used: min %.3f%% median %.3f%% max %.3f%%" % (
        part_, len(cs), min(xs), statistics.median(xs), max(xs), sum(1 for c in cs if c["inp"]["floor_hit"]), 100 * min(bb), 100 * statistics.median(bb), 100 * max(bb)))
lookahead = 0
for (eid, h), c in CELL.items():
    if c["reason"] is None:
        t = c["ts"]
        for cl, b, pv, pc, st in BASIS:
            if cl < t and st is not None and st >= t:
                lookahead += 1
                break
pr("look-ahead check: evaluated cells whose basis uses an event closed before the frame but not yet settled at the frame ts: %d" % lookahead)
_la = 0
for (eid, h), c in CELL.items():
    if c["reason"] is None:
        j = bisect.bisect_right(C_END, c["ts"] + 1e-6) - 1
        if not (C_END[j] <= c["ts"] + 1e-6 and (j + 1 >= len(C_END) or C_END[j + 1] > c["ts"] + 1e-6)) or c["ts"] > EV[eid]["close"] - h * 3600.0 + 1e-6:
            _la += 1
pr("NO-LOOK-AHEAD PROOF (END-LABEL): model_inputs asserted spot candle end (= label) <= frame ts in %d evaluations (all historical cells and every later evaluation incl. recorded / repo-only reruns, up to this point); "
   "audit over the %d evaluated historical cells: %d with a spot candle ending after the frame ts, a later candle also ending <= ts, or a frame later than close - h; largest frame-ts minus spot-candle-end %.2f h" % (
       LOOKAHEAD["cells"], len(ok_cells), _la, LOOKAHEAD["max_gap_h"]))
pr("")

# ---- section 5: per (event, horizon) detail
pr("=" * 110)
pr("5. DETAIL per (event, horizon): frame, inputs, rungs, Brier A / B / C (event mean over scored rungs; C over the rungs where it exists), entries")
pr("%-20s %-5s %3s %-14s %6s %6s %6s %6s %5s %5s %4s %4s %4s %7s %7s %7s %4s %4s" % (
    "event", "split", "h", "frame_ts", "S_usd", "b%", "sig", "T_h", "nret", "stale", "two", "scr", "wC", "brA", "brB", "brC", "e3", "e5"))
for c_, eid in universe:
    for h in HORIZONS:
        c = CELL[(eid, h)]
        if c["reason"]:
            pr("%-20s %-5s %3d %s" % (eid[2:], SPLIT[eid], h, "not evaluated: " + c["reason"]))
            continue
        i_ = c["inp"]
        rs = c["rows"]
        bra = np.mean([(r_["A"] - r_["o"]) ** 2 for r_ in rs]) if rs else float("nan")
        brb = np.mean([(r_["mid"] - r_["o"]) ** 2 for r_ in rs]) if rs else float("nan")
        rc = [r_ for r_ in rs if r_["C"] is not None]
        brc = np.mean([(r_["C"] - r_["o"]) ** 2 for r_ in rc]) if rc else float("nan")
        pr("%-20s %-5s %3d %-14s %6.2f %6.2f %6.3f %6.2f %5d %5.1f %4d %4d %4d %7.4f %7.4f %7.4f %4d %4d" % (
            eid[2:], SPLIT[eid], h, fmt(c["ts"]), i_["S"] * 100, 100 * i_["b"], i_["sigma"], i_["T"], i_["nret"], i_["stale"],
            c["n_two"], len(rs), len(rc), bra, brb, brc, len(entries(rs, 0.03)), len(entries(rs, 0.05))))
pr("")


# ---- section 6: Brier / log-loss
def event_vals(group, sample, h, fn, need_c=False, cells=None):
    """one value per event (cluster) for the rung set; fn(rows) -> value."""
    out = {}
    cells = cells or CELL
    for c_, eid in universe:
        if EV[eid]["series"] not in GROUPS[group]:
            continue
        if sample != "ALL" and SPLIT[eid] != sample:
            continue
        c = cells[(eid, h)]
        if c["reason"]:
            continue
        rs = [r_ for r_ in c["rows"] if (r_["C"] is not None or not need_c)]
        if not rs:
            continue
        out[eid] = fn(rs)
    return out


def mean_of(fn):
    return lambda rs: float(np.mean([fn(r_) for r_ in rs]))


def ll(p, o):
    p = clipp(p)
    return -(o * math.log(p) + (1 - o) * math.log(1 - p))


N_BAR_CELLS = len(HORIZONS) * 2 + len(HORIZONS)        # 8 P&L cells + 4 Brier A-B cells, primary group BRENT, per sample
BAR = max(FUND_BAR, bonf(N_BAR_CELLS))
pr("=" * 110)
pr("6. BRIER AND LOG-LOSS  (event = cluster; rung set = two-sided, spread <= 0.10, mid in [0.03, 0.97]; lower is better; differences A - B negative = model better)")
pr("   Bonferroni over the %d primary cells per sample (4 horizons x 2 margins P&L + 4 Brier A-B): z = %.3f; bar used for 'candidate' = max(3.3, z) = %.3f" % (N_BAR_CELLS, bonf(N_BAR_CELLS), BAR))
pr("")
BRIER_RES = {}
for g in ("BRENT", "BRENTD", "BRENTW"):
    lab = "PRIMARY (prereg series)" if g == "BRENT" else "DESCRIPTIVE sub-split"
    pr("--- %s (%s) ---" % (g, lab))
    for sample in ("ALL", "train", "test"):
        for h in HORIZONS:
            a = event_vals(g, sample, h, mean_of(lambda r_: (r_["A"] - r_["o"]) ** 2))
            b = event_vals(g, sample, h, mean_of(lambda r_: (r_["mid"] - r_["o"]) ** 2))
            keys = sorted(a)
            sA, sB, sD = cstats([a[k] for k in keys]), cstats([b[k] for k in keys]), cstats([a[k] - b[k] for k in keys])
            la = event_vals(g, sample, h, mean_of(lambda r_: ll(r_["A"], r_["o"])))
            lb = event_vals(g, sample, h, mean_of(lambda r_: ll(r_["mid"], r_["o"])))
            lD = cstats([la[k] - lb[k] for k in keys])
            nr = sum(len(CELL[(k, h)]["rows"]) for k in keys)
            bias_a = event_vals(g, sample, h, mean_of(lambda r_: r_["o"] - r_["A"]))
            bias_b = event_vals(g, sample, h, mean_of(lambda r_: r_["o"] - r_["mid"]))
            gap = event_vals(g, sample, h, mean_of(lambda r_: r_["A"] - r_["mid"]))
            BRIER_RES[(g, sample, h)] = sD
            pr("[%s h=%2d] A vs B, every scored rung: events %d rungs %d | Brier A %s B %s | A-B %s -> %s" % (
                sample, h, len(keys), nr, f(sA["mean"], "%.4f"), f(sB["mean"], "%.4f"), fs(sD), verdict_brier(sD, BAR)))
            pr("     log-loss A %s B %s | A-B %s | DESCRIPTIVE bias o-A %s o-B %s, mean(A-mid) %s" % (
                f(cstats([la[k] for k in keys])["mean"], "%.4f"), f(cstats([lb[k] for k in keys])["mean"], "%.4f"), fs(lD),
                f(cstats(list(bias_a.values()))["mean"], "%+.4f"), f(cstats(list(bias_b.values()))["mean"], "%+.4f"), f(cstats(list(gap.values()))["mean"], "%+.4f")))
            a3 = event_vals(g, sample, h, mean_of(lambda r_: (r_["A"] - r_["o"]) ** 2), need_c=True)
            b3 = event_vals(g, sample, h, mean_of(lambda r_: (r_["mid"] - r_["o"]) ** 2), need_c=True)
            c3 = event_vals(g, sample, h, mean_of(lambda r_: (r_["C"] - r_["o"]) ** 2), need_c=True)
            k3 = sorted(c3)
            if k3:
                sAB = cstats([a3[k] - b3[k] for k in k3])
                sAC = cstats([a3[k] - c3[k] for k in k3])
                sBC = cstats([b3[k] - c3[k] for k in k3])
                lA3 = event_vals(g, sample, h, mean_of(lambda r_: ll(r_["A"], r_["o"])), need_c=True)
                lB3 = event_vals(g, sample, h, mean_of(lambda r_: ll(r_["mid"], r_["o"])), need_c=True)
                lC3 = event_vals(g, sample, h, mean_of(lambda r_: ll(r_["C"], r_["o"])), need_c=True)
                n3 = sum(1 for k in k3 for r_ in CELL[(k, h)]["rows"] if r_["C"] is not None)
                pr("     common set with C (>= 5 two-sided rungs): events %d rungs %d | Brier A %.4f B %.4f C %.4f | A-B %s | A-C %s | B-C %s" % (
                    len(k3), n3, np.mean([a3[k] for k in k3]), np.mean([b3[k] for k in k3]), np.mean([c3[k] for k in k3]), fs(sAB), fs(sAC), fs(sBC)))
                pr("     common set log-loss: A %.4f B %.4f C %.4f" % (np.mean([lA3[k] for k in k3]), np.mean([lB3[k] for k in k3]), np.mean([lC3[k] for k in k3])))
            else:
                pr("     common set with C: no event with >= 5 two-sided rungs and a loo fit")
    pr("")

# ---- section 7: P&L
pr("=" * 110)
pr("7. ENTRY P&L (cents per contract, net of the taker fee, held to settlement, fill at the quoted touch; event = cluster, cluster value = mean over its entries)")
pr("   enter YES if A - ask - fee >= m; NO if (1-A) - noask - fee >= m.  verdict rule: candidate >= 30 clusters and t >= %.3f; no edge >= 10 clusters and |t| < 1; else unproven." % BAR)
pr("")
PNL = {}
for g in ("BRENT", "BRENTD", "BRENTW"):
    lab = "PRIMARY (prereg series)" if g == "BRENT" else "DESCRIPTIVE sub-split"
    pr("--- %s (%s) ---" % (g, lab))
    pr("%-6s %2s %4s | %5s %5s %6s %8s %7s %7s %6s %18s | %-9s | DESCRIPTIVE cluster mean at 100-lot fee" % ("sample", "h", "m", "ent", "clus", "events", "mean_c", "sd", "t", "win%", "boot95 CI", "verdict"))
    for sample in ("ALL", "train", "test"):
        for h in HORIZONS:
            for m in MARGINS:
                vals, v100, nent, nw, evn = [], [], 0, 0, 0
                for c_, eid in universe:
                    if EV[eid]["series"] not in GROUPS[g]:
                        continue
                    if sample != "ALL" and SPLIT[eid] != sample:
                        continue
                    c = CELL[(eid, h)]
                    if c["reason"]:
                        continue
                    evn += 1
                    en = entries(c["rows"], m)
                    if en:
                        vals.append(float(np.mean([x["pnl"] for x in en])))
                        v100.append(float(np.mean([x["pnl100"] for x in en])))
                        nent += len(en)
                        nw += sum(1 for x in en if x["pnl"] > 0)
                s = cstats(vals)
                s100 = cstats(v100)
                PNL[(g, sample, h, m)] = (s, nent, evn, nw)
                pr("%-6s %2d %3.0fc | %5d %5d %6d %8s %7s %7s %5.1f%% %18s | %-9s | %s" % (
                    sample, h, 100 * m, nent, s["n"], evn, f(s["mean"], "%+.2f"), f(s["sd"], "%.2f"), f(s["t"], "%+.2f"), 100.0 * nw / nent if nent else float("nan"),
                    "n/a" if s["lo"] is None else "[%+.2f,%+.2f]" % (s["lo"], s["hi"]), verdict_pnl(s, BAR), f(s100["mean"], "%+.2f")))
    pr("")

# ---- section 8: verdict
pr("=" * 110)
pr("8. VERDICT PER THE PREREG")
ne_all = OVER[("BRENT", 2)][0]
pr("clusters in the Brent universe: %d (D %d, W %d); prereg stop rule (< 10 events per series): %s" % (
    ne_all, OVER[("BRENTD", 2)][0], OVER[("BRENTW", 2)][0], "NOT triggered for the Brent series (>= 10 events)" if ne_all >= 10 else "TRIGGERED: descriptive table only"))
pr("test-half clusters: %d (below 10: no 'no edge' call is possible on the test half)" % (ntot - ntrain))
mxn = max([v_[0]["n"] for k_, v_ in PNL.items() if k_[0] == "BRENT"] + [v_["n"] for k_, v_ in BRIER_RES.items() if k_[0] == "BRENT"])
pr("the 'candidate' bar needs >= 30 clusters: the largest cluster count in any BRENT cell is %d, so no cell can be a candidate." % mxn)
pr("")
pr("pass bar to build a bot (test half): model beats ladder mid on Brier with the event-cluster bootstrap CI wholly below 0,")
pr("AND >= 10 test entries on >= 8 clusters with positive mean at m = 5c.  By horizon (BRENT, test):")
passes = []
for h in HORIZONS:
    sD = BRIER_RES[("BRENT", "test", h)]
    s5, nent5, evn5, nw5 = PNL[("BRENT", "test", h, 0.05)]
    c1 = sD["n"] > 1 and sD["hi"] is not None and sD["hi"] < 0
    c2 = nent5 >= 10 and s5["n"] >= 8 and s5["mean"] is not None and s5["mean"] > 0
    passes.append(c1 and c2)
    pr("  h=%2d  Brier A-B mean %s CI[%s,%s] wholly below 0: %s | 5c: entries %d clusters %d mean %s positive: %s | PASS: %s" % (
        h, f(sD["mean"], "%+.4f"), f(sD["lo"], "%+.4f"), f(sD["hi"], "%+.4f"), "yes" if c1 else "no", nent5, s5["n"], f(s5["mean"], "%+.2f"),
        "yes" if (s5["mean"] or 0) > 0 else "no", "YES" if (c1 and c2) else "no"))
pr("PASS BAR MET AT ANY HORIZON: %s" % ("YES" if any(passes) else "NO"))
pr("")
for sample in ("ALL", "test"):
    pr("cell verdicts, BRENT, %s:" % sample)
    for h in HORIZONS:
        pr("  h=%2d  Brier A-B: %s | P&L 3c: %s | P&L 5c: %s" % (h, verdict_brier(BRIER_RES[("BRENT", sample, h)], BAR), verdict_pnl(PNL[("BRENT", sample, h, 0.03)][0], BAR), verdict_pnl(PNL[("BRENT", sample, h, 0.05)][0], BAR)))
pr("")

# ---- section 9: descriptive extras
pr("=" * 110)
pr("9. DESCRIPTIVE (not pre-registered)")
pr("9a. SECOND SAMPLE: recorded frames (2026-12-19 on; ~30-minute cadence, sizes ignored), same model and rules, settled events only.  Frame ts is a snapshot time, not an hour close.")
rec_events = sorted([(e["close"], eid) for eid, e in EV.items() if e["src"] == "recorded" and e["print"] is not None])
pr("recorded events with a print: %d %s" % (len(rec_events), [(fmt(c), eid[2:]) for c, eid in rec_events]))
REC = {}
for c_, eid in rec_events:
    for h in HORIZONS:
        REC[(eid, h)] = evaluate(EV[eid], h)
pr("%-20s %3s %-14s %6s %6s %6s %6s %5s %5s | %7s %7s %7s | %4s %4s | mean P&L at 5c" % ("event", "h", "frame_ts", "S_usd", "b%", "sig", "T_h", "two", "scr", "brA", "brB", "brC", "e3", "e5"))
for c_, eid in rec_events:
    for h in HORIZONS:
        c = REC[(eid, h)]
        if c["reason"]:
            pr("%-20s %3d not evaluated: %s" % (eid[2:], h, c["reason"]))
            continue
        i_ = c["inp"]
        rs = c["rows"]
        rc = [r_ for r_ in rs if r_["C"] is not None]
        e5 = entries(rs, 0.05)
        pr("%-20s %3d %-14s %6.2f %6.2f %6.3f %6.2f %5d %5d | %7.4f %7.4f %7.4f | %4d %4d | %s" % (
            eid[2:], h, fmt(c["ts"]), i_["S"] * 100, 100 * i_["b"], i_["sigma"], i_["T"], c["n_two"], len(rs),
            np.mean([(r_["A"] - r_["o"]) ** 2 for r_ in rs]) if rs else float("nan"), np.mean([(r_["mid"] - r_["o"]) ** 2 for r_ in rs]) if rs else float("nan"),
            np.mean([(r_["C"] - r_["o"]) ** 2 for r_ in rc]) if rc else float("nan"), len(entries(rs, 0.03)), len(e5),
            "%+.2f" % np.mean([x["pnl"] for x in e5]) if e5 else "-"))
pr("second-sample cluster stats (Brier A - B; 5c P&L); n is tiny, descriptive only:")
for h in HORIZONS:
    ks = [eid for c_, eid in rec_events if not REC[(eid, h)]["reason"] and REC[(eid, h)]["rows"]]
    d = [np.mean([(r_["A"] - r_["o"]) ** 2 for r_ in REC[(k, h)]["rows"]]) - np.mean([(r_["mid"] - r_["o"]) ** 2 for r_ in REC[(k, h)]["rows"]]) for k in ks]
    pv = [np.mean([x["pnl"] for x in entries(REC[(k, h)]["rows"], 0.05)]) for k in ks if entries(REC[(k, h)]["rows"], 0.05)]
    pr("  h=%2d Brier A-B %s | 5c P&L %s" % (h, fs(cstats(d)), fs(cstats(pv), "%+.2f")))
pr("")

pr("9b. T and H from the repo closure rule only (Fri 22:00-Sun 23:00Z, no daily / Thursday gaps, H = 119 h/week), otherwise identical; BRENT ALL")
CELL_R = {}
for c_, eid in universe:
    for h in HORIZONS:
        CELL_R[(eid, h)] = evaluate(EV[eid], h, repo_only=True)
for h in HORIZONS:
    a = event_vals("BRENT", "ALL", h, mean_of(lambda r_: (r_["A"] - r_["o"]) ** 2), cells=CELL_R)
    b = event_vals("BRENT", "ALL", h, mean_of(lambda r_: (r_["mid"] - r_["o"]) ** 2), cells=CELL_R)
    pp_ = []
    for c_, eid in universe:
        c = CELL_R[(eid, h)]
        if c["reason"]:
            continue
        e5 = entries(c["rows"], 0.05)
        if e5:
            pp_.append(np.mean([x["pnl"] for x in e5]))
    pr("  h=%2d Brier A-B %s | 5c P&L %s" % (h, fs(cstats([a[k] - b[k] for k in sorted(a)])), fs(cstats(pp_), "%+.2f")))
pr("")

pr("9c. which side the model leans (BRENT, ALL, m = 5c): rung-level entries by side (NOT clustered)")
for h in HORIZONS:
    ys, ns = [], []
    for c_, eid in universe:
        c = CELL[(eid, h)]
        if c["reason"]:
            continue
        for x in entries(c["rows"], 0.05):
            (ys if x["side"] == "Y" else ns).append(x["pnl"])
    pr("  h=%2d YES entries %d mean %s | NO entries %d mean %s" % (h, len(ys), f(np.mean(ys) if ys else None, "%+.2f"), len(ns), f(np.mean(ns) if ns else None, "%+.2f")))
pr("")

SPLIT_B = float(calendar.timegm((2026, 12, 9, 22, 0, 0)))
pr("9d. is the basis noise the same size as the model's own diffusion?  (model sd of ln S over the horizon = sigma*sqrt(T/H), % of price; basis b_e is the print/100 over perp-close gap at each close)")
bsd = float(np.std([x[1] for x in BASIS], ddof=1))
pr("  basis b_e: sd across the %d events %.3f%%; mean of b_e for events closed up to Wed 12-09 22:00: %.3f%% (n=%d), from Thu 12-10 22:00 on: %.3f%% (n=%d)  [split chosen after looking at section 3: post-hoc]" % (
    len(BASIS), 100 * bsd, 100 * np.mean([x[1] for x in BASIS if x[0] <= SPLIT_B]), sum(1 for x in BASIS if x[0] <= SPLIT_B),
    100 * np.mean([x[1] for x in BASIS if x[0] > SPLIT_B]), sum(1 for x in BASIS if x[0] > SPLIT_B)))
for h in HORIZONS:
    sds = [100 * c["inp"]["sigma"] * math.sqrt(c["inp"]["T"] / c["inp"]["H"]) for (eid, hh), c in CELL.items() if hh == h and c["reason"] is None]
    pr("  h=%2d model sd of the move to the close: median %.3f%% (min %.3f%%, max %.3f%%); basis sd / median model sd = %.2f" % (
        h, statistics.median(sds), min(sds), max(sds), 100 * bsd / statistics.median(sds)))
pr("")

# ---- section 10: verification in a second code path
pr("=" * 110)
pr("10. VERIFICATION: two numbers recomputed in a second code path (pure python, math.erf, own weekday / schedule / basis / sigma / fee code)")


def erf_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def v_fee(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


_V_C = sorted((int(r_[0]) - 3600, float(r_[4])) for r_ in json.load(open(DATA / "cache" / "perp_candles.json"))["candles"][PERP])   # (covered-hour start = label - 1 h, close)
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
_V_BY = {}
for _ev, _v in panel.prints(str(DATA)).items():
    if _v.get("series") in SERIES and _v.get("v") is not None:
        _V_BY.setdefault(float(_v["close"]), float(_v["v"]))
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
        closure = (wd == 4 and hh >= 22) or wd == 5 or (wd == 6 and hh < 23)
        if b2 > a and _V_CNT[(wd, hh)] / _V_TOT[(wd, hh)] >= 0.75 and not closure:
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
    bl = [(_V_BY[k] / 100.0) / _V_CL[int(k)] - 1.0 for k in sorted(_V_BY) if k < ts_frame and int(k) in _V_CL]
    bb = sum(bl) / len(bl) if len(bl) >= 3 else 0.0
    _V_CACHE[key] = dict(S=S, T=T, sig=sig, b=bb, nret=len(sel), Sp=S * 100.0 * (1.0 + bb))
    return _V_CACHE[key]


def v_fair(K, ts_frame, close):
    q = v_inputs(ts_frame, close)
    return 1.0 - erf_cdf((math.log(K) - math.log(q["Sp"])) / (q["sig"] * math.sqrt(q["T"] / _V_H))), q


vk = None
for c_, eid in universe:
    if SPLIT[eid] == "test" and not CELL[(eid, 4)]["reason"] and CELL[(eid, 4)]["rows"]:
        vk = (eid, CELL[(eid, 4)])
        break
if vk:
    eid, c = vk
    r_ = c["rows"][len(c["rows"]) // 2]
    fv, aux = v_fair(r_["K"], c["ts"], EV[eid]["close"])
    pr("V1 model fair of %s strike %.2f, h=4 frame %s: main path A = %.10f ; second path = %.10f ; abs diff %.2e" % (
        eid[2:], r_["K"], fmt(c["ts"]), r_["A"], fv, abs(r_["A"] - fv)))
    pr("   second-path inputs: S %.4f T %.3f sigma %.5f b %.5f nret %d | main-path inputs: S %.4f T %.3f sigma %.5f b %.5f nret %d" % (
        aux["S"], aux["T"], aux["sig"], aux["b"], aux["nret"], c["inp"]["S"], c["inp"]["T"], c["inp"]["sigma"], c["inp"]["b"], c["inp"]["nret"]))
vals = []
nent_v = 0
for c_, eid in universe:
    c = CELL[(eid, 4)]
    if c["reason"]:
        continue
    pl = []
    for r_ in c["rows"]:
        fv, _ = v_fair(r_["K"], c["ts"], EV[eid]["close"])
        yb, ya = r_["yb"], r_["ya"]
        na = 1.0 - yb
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
s_main, nent_m, evn_m, nw_m = PNL[("BRENT", "ALL", 4, 0.05)]
pr("V2 BRENT ALL h=4 m=5c: main path entries %d clusters %d mean %s t %s ; second path entries %d clusters %d mean %.6f t %.6f" % (
    nent_m, s_main["n"], f(s_main["mean"], "%.6f"), f(s_main["t"], "%.6f"), nent_v, len(vals), mv, tv))
pr("   abs diff of cluster mean %.2e, of t %.2e" % (abs((s_main["mean"] or 0) - mv), abs((s_main["t"] or 0) - tv) if s_main["t"] is not None and tv == tv else float("nan")))
pr("")
pr("END")
