#!/usr/bin/env python3
"""END-LABEL RE-EXECUTION (2026-12-26) of research/notes/p1-hist-perpfair-wti-2026-12-25.py under
research/notes/p1-hist-perpfair-2026-12-26.prereg-addendum.txt: a perp candle with label s ENDS at s and covers [s-3600, s).
Only the candle-label logic differs from the 12-25 script (Perp class, spot, returns, basis observation, event filter 'close >= first
candle end', the candle-label prints, the second-path self-check, plus a look-ahead assertion).  No parameter, margin, horizon,
split or bar was changed.  Copy kept in the scratchpad; ROOT points at the repo.
Run: python3 -I <this file> > <out file>

P1 quant: does a fair built OUTSIDE the ladder (WTI perp hourly candle + trading-time realised vol) price the WTI daily /
weekly ladders (KXWTI, KXWTIW) better than the ladder's own mid, net of the taker fee?  Kalshi's own history.

Executes research/notes/p1-hist-perpfair-2026-12-25.prereg.txt exactly as frozen (written before any statistic was computed).
Read-only, deterministic, numpy + scipy only, prints markdown-ish text.
    python3 -I research/notes/p1-hist-perpfair-wti-2026-12-25.py > research/notes/p1-hist-perpfair-wti-2026-12-25.out.txt
Reads only data/ (engine.panel: history_markets, prints, history_frames, frames, outcomes; data/cache/perp_candles.json) and
engine.fees.  Writes nothing.  No network, no connector.

IMPLEMENTATION DECISIONS the prereg leaves open (made before any statistic, listed again in the output header; none tuned):
  D1 fee per contract = engine.fees.kalshi_fee(p, 100) / 100 (the 100-lot, rounded up to the cent, spread per contract; equals
     ceil(7 p (1-p) 100 - 1e-9) / 10000, checked on all 99 prices).  The task text's "/100" is per 100 contracts.
  D2 non-threshold rungs (KXWTIW has bracket 'between' and tail 'less' rungs): with G(K) = P(S > K) = Phi((ln S' - ln K)/s):
     greater(floor) = G(floor); less(cap) = 1 - G(cap); between(floor, cap) = G(floor) - G(cap), at the strike numbers as listed.
  D3 spot S_t = close of the last perp candle that ENDS at or before the frame ts (END-LABEL: label <= t), allowed only if at most
     2 repo-open hours lie between that end and t (a stale spot skips the cell).
  D4 trading hours = hours outside the repo's weekend closure (Fri 22:00Z to Sun 23:00Z, scripts/backtest.py in_weekend_closure);
     T = those hours between t and the event close (fractional, closes are on :30).  H = 119 open hours x 52 weeks = 6188.
     Because the perp candle file never has a 23:00Z candle, T over-counts that daily hour by 1 h when it is inside the span
     (only the 24 h horizon and the 23:30Z closes cross it).  Kept literal; flagged in the caveats.
  D5 realised vol: sample sd (ddof 1) of close-to-close hourly log returns r_s = ln(c_s / c_{s-1h}) where candle s and candle s-1h
     both exist and both lie in repo-open hours (a missing hour, the closure, or a return across either is dropped = closed),
     over the last 167 repo-open hours (= 7 trading days x 119/5) before t; annualised by sqrt(H); floor 0.15; at least 24 returns
     or the cell is skipped (the candle file starts 2026-11-25 01:00Z, so the first events lack history).
  D6 basis b: one observation per distinct event CLOSE (a daily and a weekly on the same close share the print and the perp
     close) = (print/100) / (close of the last perp candle ending at or before that close, <= 2 repo-open hours stale) - 1;
     b(t) = mean over observations whose close < t, 0 while fewer than 3 observations exist.
  D7 frame = last hourly frame with ts <= close - h, no older than 90 min before that target (else the cell is skipped).
  D8 scored rungs: two-sided (yb, ya present, ya >= yb), spread <= 0.10, mid in [0.03, 0.97].  Entries use the same rungs.
     Entry cluster value = mean over that event's entries; events with no entry are not in that cell's cluster mean.
  D9 C = the scorer's loo_fair (research/notes/code/p6_ladder_event_scorer.py, copied verbatim) fitted to ALL two-sided rungs of
     the event in the frame (>= 5), predicting the held-out rung.  KXWTIW also has bracket rungs, which that function cannot
     take: loo_gen extends the identical fit (same (L, sd) lognormal, same bounds and start) to brackets; it is asserted equal
     to loo_fair on threshold-only ladders and uses sd starts (0.003, 0.01, 0.03), lowest cost.
  D10 log-loss clips probabilities to [0.001, 0.999].
  D11 split = events (distinct event ids with at least one valid cell) sorted by (close, id); first floor(n/2) = train, rest = test.
"""
import bisect
import collections
import datetime
import hashlib
import json
import math
import sys

sys.dont_write_bytecode = True
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy import stats as sps  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402
from scipy.special import ndtr  # noqa: E402

ROOT = Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT))
from engine import fees as efees  # noqa: E402
from engine import panel  # noqa: E402

DATA = ROOT / "data"
PREREG = ROOT / "research/notes/p1-hist-perpfair-2026-12-25.prereg.txt"
SERIES = ("KXWTI", "KXWTIW")
PERP = "KXWTIFUTURE"
HORIZONS = (2, 4, 8, 24)
MARGINS = (0.03, 0.05)
H_YEAR = 119 * 52
SIG_FLOOR = 0.15
WIN_OPEN_H = 167
MIN_RET = 24
MAXGAP = 5400.0
STALE_OPEN_H = 2
SPREAD_MAX = 0.10
MID_LO, MID_HI = 0.03, 0.97
CLIP = 1e-3
SEED = 20261225
NBOOT = 10000
BAR_T = 3.3
BAR_CLUSTERS = 30
NOEDGE_CLUSTERS = 10
NOEDGE_T = 1.0
N_REPORTED = 36          # P&L (8) + Brier (4) cells x 3 splits, pooled WTI headline tables
LAST_HIST_FRAME = None
LOOKAHEAD = {"cells": 0, "max_gap_h": 0.0}


def out(s=""):
    print(s)


def short(i):
    return i.split(":", 1)[1] if ":" in i else i


def D(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


# ------------------------------------------------------------------------------------------------ fee
def fee(p):
    return efees.kalshi_fee(p, 100) / 100.0


def fee_scorer(p):
    return math.ceil(7.0 * p * (1.0 - p) * 100.0 - 1e-9) / 10000.0


# ------------------------------------------------------------------------------------------------ calendar
def in_closure(ts):
    d = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)
    wd, h = d.weekday(), d.hour
    return (wd == 4 and h >= 22) or wd == 5 or (wd == 6 and h < 23)


class Cal:
    """cumulative count of repo-open whole hours, to turn 'open hours between a and b' into a subtraction."""

    def __init__(self, t0, t1):
        self.h0 = int(t0 // 3600) - 24 * 14
        self.h1 = int(t1 // 3600) + 24 * 14
        self.cum = [0]
        for h in range(self.h0, self.h1):
            self.cum.append(self.cum[-1] + (0 if in_closure(h * 3600) else 1))

    def idx(self, ts):                     # open whole hours in [h0, floor(ts/3600))
        return self.cum[int(ts // 3600) - self.h0]

    def open_hours(self, a, b):
        """open (outside the closure) time in hours between a and b, fractional at both ends."""
        if b <= a:
            return 0.0
        tot = 0.0
        h = int(a // 3600)
        while h * 3600 < b:
            lo, hi = max(a, h * 3600), min(b, (h + 1) * 3600)
            if not in_closure(h * 3600):
                tot += (hi - lo) / 3600.0
            h += 1
        return tot


# ------------------------------------------------------------------------------------------------ ladder fits
def loo_fair(rungs, k):
    """the scorer's function, VERBATIM (research/notes/code/p6_ladder_event_scorer.py): fit (L, sd) to every rung but k,
    predict k. rungs: list of (K, mid)."""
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


def loo_gen(rungs, k, starts=(0.003, 0.01, 0.03)):
    """loo_fair extended to bracket / tail rungs. rungs: list of (lo, hi, mid), lo/hi None when open.  A threshold-only ladder
    (lo=K, hi=None) reproduces loo_fair (asserted in the self-check)."""
    others = [r for j, r in enumerate(rungs) if j != k]
    pts = np.array(sorted({b for r in others for b in r[:2] if b is not None}), float)
    ms = np.array([r[2] for r in others], float)
    lo = np.array([r[0] if r[0] is not None else np.nan for r in others], float)
    hi = np.array([r[1] if r[1] is not None else np.nan for r in others], float)

    def surv(L, sd, K):
        out_ = np.ones_like(K)
        ok = ~np.isnan(K)
        out_[ok] = ndtr(np.log(max(L, 1e-9) / K[ok]) / max(sd, 1e-6))
        return out_

    def prob(L, sd, lo_, hi_):
        pl = surv(L, sd, lo_)                      # open lower end -> 1
        ph = np.where(np.isnan(hi_), 0.0, surv(L, sd, hi_))   # open upper end -> 0
        return pl - ph

    def res(x):
        return prob(x[0], x[1], lo, hi) - ms

    j = int(np.argmax(ms))
    cand = [b for b in (others[j][0], others[j][1]) if b is not None]
    L0 = float(np.mean(cand))
    best = None
    for s0 in starts:
        r = least_squares(res, [L0, s0], bounds=([pts.min() * 0.8, 5e-4], [pts.max() * 1.2, 0.2]))
        c = float(np.sum(r.fun ** 2))
        if best is None or c < best[0] - 1e-15:
            best = (c, r.x, r.fun)
    L, sd = best[1]
    tk = rungs[k]
    p = float(prob(L, sd, np.array([tk[0] if tk[0] is not None else np.nan]),
                   np.array([tk[1] if tk[1] is not None else np.nan]))[0])
    return p, float(np.sqrt(np.mean(best[2] ** 2)))


# ------------------------------------------------------------------------------------------------ perp candles
class Perp:
    def __init__(self, rows, cal):
        self.raw_n = len(rows)
        self.rows = sorted(rows, key=lambda r: r[0])
        self.cal = cal
        self.ts = [r[0] for r in self.rows]
        self.c = {r[0]: r[4] for r in self.rows}
        self.has = set(self.ts)
        # END-LABEL (addendum): a candle labelled s covers [s-3600, s) and ends at s.
        # hourly returns: (end ts = s, open-hour index of the hour [s-3600, s), r); usable when the two hours it spans,
        # [s-7200, s-3600) and [s-3600, s), are both repo-open (closure test on s-3600 and s-7200).
        self.ret = []
        for r in self.rows:
            s = r[0]
            if (s - 3600) in self.has and not in_closure(s - 3600) and not in_closure(s - 7200):
                self.ret.append((s, cal.idx(s - 3600), math.log(self.c[s] / self.c[s - 3600])))
        self.ret_idx = [x[1] for x in self.ret]

    def spot(self, t):
        """(close, end ts) of the last candle with end <= t, or None when stale (> STALE_OPEN_H open hours old) / absent."""
        i = bisect.bisect_right(self.ts, t) - 1          # last candle with label s <= t (end = s)
        if i < 0:
            return None
        s = self.ts[i]
        end = s
        assert end <= t + 1e-9, "look-ahead guard"
        if self.cal.idx(t) - self.cal.idx(end) > STALE_OPEN_H:
            return None
        return self.c[s], end

    def vol(self, t):
        """(sd hourly, n returns) over the last WIN_OPEN_H open hours before t (candle end <= t)."""
        k1 = self.cal.idx(t)
        k0 = k1 - WIN_OPEN_H
        a = bisect.bisect_left(self.ret_idx, k0)
        b = bisect.bisect_left(self.ret_idx, k1)
        sel = [x for x in self.ret[a:b] if x[0] <= t + 1e-9]
        assert all(x[0] <= t + 1e-9 for x in sel)
        r = np.array([x[2] for x in sel], float)
        if len(r) < 2:
            return None, len(r)
        return float(np.std(r, ddof=1)), len(r)


# ------------------------------------------------------------------------------------------------ data
def rung_static(m):
    st = m.get("strike") or {}
    ty = st.get("type")
    if ty == "greater":
        return ty, st.get("floor"), None
    if ty == "less":
        return ty, None, st.get("cap")
    if ty == "between":
        return ty, st.get("floor"), st.get("cap")
    return ty, None, None


def load_hist():
    hm = panel.history_markets(DATA)
    pr = panel.prints(DATA)
    ev = {}
    for mid, rec in hm.items():
        m = rec["m"]
        if m.get("series") not in SERIES:
            continue
        e = ev.setdefault(m["event"], dict(id=m["event"], series=m["series"], close=float(m["close"]), rungs={}, src="hist",
                                           closes=set(), frames=[]))
        e["closes"].add(float(m["close"]))
        ty, lo, hi = rung_static(m)
        e["rungs"][mid] = dict(type=ty, lo=lo, hi=hi, res=rec.get("res"), v=rec.get("v"))
    for eid, e in ev.items():
        p = pr.get(eid)
        e["print"] = float(p["v"]) if p and p.get("v") is not None else None
    return ev, hm


def load_hist_frames(ev, start):
    hy = dict(nfr=0, dup_in_frame=0, dup_ts=0, first=None, last=None, off_hour=0)
    seen_ts = set()
    for f in panel.history_frames(DATA, start=start):
        hy["nfr"] += 1
        if f["ts"] in seen_ts:
            hy["dup_ts"] += 1
        seen_ts.add(f["ts"])
        if f["ts"] % 3600 != 0:
            hy["off_hour"] += 1
        hy["first"] = f["ts"] if hy["first"] is None else hy["first"]
        hy["last"] = f["ts"]
        per = collections.defaultdict(dict)
        for m in f["markets"]:
            if m.get("series") in SERIES:
                if m["id"] in per[m["event"]]:
                    hy["dup_in_frame"] += 1
                    continue
                per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            if eid in ev:
                ev[eid]["frames"].append((float(f["ts"]), d))
    for e in ev.values():
        e["frames"].sort(key=lambda x: x[0])
    return hy


def load_recorded(hist_ev):
    """recorded-frame events (a labelled second sample): every WTI event with frames from 2026-12-19, a print, and a result
    for every rung that ever showed."""
    outc = panel.outcomes(DATA)
    pr = panel.prints(DATA)
    ev = {}
    for f in panel.frames(DATA, start=1797600000.0):
        for m in f.get("markets", []):
            if m.get("series") not in SERIES or m["event"] in hist_ev:
                continue
            e = ev.setdefault(m["event"], dict(id=m["event"], series=m["series"], close=float(m["close"]), rungs={}, src="rec",
                                               closes=set(), frames=[], print=None))
            e["closes"].add(float(m["close"]))
            ty, lo, hi = rung_static(m)
            e["rungs"].setdefault(m["id"], dict(type=ty, lo=lo, hi=hi, res=None, v=None))
        per = collections.defaultdict(dict)
        for m in f.get("markets", []):
            if m.get("series") in SERIES and m["event"] in ev and m["id"] not in per[m["event"]]:
                per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            ev[eid]["frames"].append((float(f["ts"]), d))
    for eid, e in list(ev.items()):
        for rid, r in e["rungs"].items():
            if rid in outc:
                r["res"] = float(outc[rid][0])
        p = pr.get(eid)
        e["print"] = float(p["v"]) if p and p.get("v") is not None else None
        e["frames"].sort(key=lambda x: x[0])
    return ev


# ------------------------------------------------------------------------------------------------ model
def basis_obs(events, perp):
    """one observation per distinct event close: (close, b_obs, perp close, candle end, print, [event ids])."""
    by = {}
    for e in events:
        if e["print"] is None:
            continue
        by.setdefault(e["close"], []).append(e)
    obs = []
    for c in sorted(by):
        sp = perp.spot(c)
        prints_ = {e["print"] for e in by[c]}
        if sp is None or len(prints_) != 1:
            continue
        v = prints_.pop()
        obs.append(dict(close=c, b=(v / 100.0) / sp[0] - 1.0, perp=sp[0], end=sp[1], v=v, ids=[e["id"] for e in by[c]]))
    return obs


def basis_at(obs, t):
    prior = [o["b"] for o in obs if o["close"] < t]
    if len(prior) < 3:
        return 0.0, len(prior)
    return float(np.mean(prior)), len(prior)


def model_p(S_usd, s, lo, hi):
    def g(K):
        return float(ndtr((math.log(S_usd) - math.log(K)) / s))
    pl = 1.0 if lo is None else g(lo)
    ph = 0.0 if hi is None else g(hi)
    return pl - ph


def two_sided(m):
    return m.get("yb") is not None and m.get("ya") is not None and m["ya"] >= m["yb"]


def scored(m):
    return (two_sided(m) and (m["ya"] - m["yb"]) <= SPREAD_MAX + 1e-12
            and MID_LO <= (m["ya"] + m["yb"]) / 2.0 <= MID_HI)


def pick_frame(fl, close, h):
    tgt = close - 3600.0 * h
    ts = [t for t, _ in fl]
    i = bisect.bisect_right(ts, tgt) - 1
    if i < 0:
        return None, "no frame"
    if tgt - ts[i] > MAXGAP:
        return None, "frame gap"
    assert ts[i] <= tgt + 1e-9, "look-ahead guard"
    return fl[i], "ok"


def run_cell(e, h, perp, obs, cal, with_c=True):
    """one (event, horizon) cell: dict with skip reason or the scored rungs."""
    fr, why = pick_frame(e["frames"], e["close"], h)
    if fr is None:
        return dict(skip=why)
    t, d = fr
    if t > perp.ts[-1] + 1e-9:
        return dict(skip="perp candle file ends before the frame")
    sp = perp.spot(t)
    if sp is None:
        return dict(skip="no spot")
    assert sp[1] <= t + 1e-9, "NO LOOK-AHEAD: spot candle end <= frame ts"
    LOOKAHEAD["cells"] += 1
    LOOKAHEAD["max_gap_h"] = max(LOOKAHEAD["max_gap_h"], (t - sp[1]) / 3600.0)
    sd_h, nret = perp.vol(t)
    if sd_h is None or nret < MIN_RET:
        return dict(skip="vol history < %d returns" % MIN_RET)
    T = cal.open_hours(t, e["close"])
    if T <= 0:
        return dict(skip="T = 0")
    b, nb = basis_at(obs, t)
    sig_raw = sd_h * math.sqrt(H_YEAR)
    sig = max(sig_raw, SIG_FLOOR)
    s = sig * math.sqrt(T / H_YEAR)
    S_usd = sp[0] * 100.0 * (1.0 + b)
    rec = dict(skip=None, t=t, hh=(e["close"] - t) / 3600.0, T=T, S=sp[0], S_usd=S_usd, b=b, nb=nb, sig_raw=sig_raw, sig=sig,
               floored=sig_raw < SIG_FLOOR, nret=nret, s=s, rungs=[])
    allr = []
    for rid, m in d.items():
        r = e["rungs"].get(rid)
        if r is None or r["res"] is None or r["type"] not in ("greater", "less", "between"):
            continue
        if (r["lo"] is None and r["hi"] is None):
            continue
        allr.append((rid, m, r))
    allr.sort(key=lambda x: (x[2]["lo"] if x[2]["lo"] is not None else -1e9, x[2]["hi"] if x[2]["hi"] is not None else 1e9))
    two = [x for x in allr if two_sided(x[1])]
    rec["n_all"], rec["n_two"] = len(allr), len(two)
    thr_only = all(x[2]["type"] == "greater" for x in two)
    if with_c and len(two) >= 5:
        if thr_only:
            lad = [(x[2]["lo"], (x[1]["yb"] + x[1]["ya"]) / 2.0) for x in two]
        else:
            lad = [(x[2]["lo"], x[2]["hi"], (x[1]["yb"] + x[1]["ya"]) / 2.0) for x in two]
    else:
        lad = None
    pos = {x[0]: i for i, x in enumerate(two)}
    for rid, m, r in allr:
        if not scored(m):
            continue
        mid = (m["yb"] + m["ya"]) / 2.0
        ya = m["ya"]
        na = m["na"] if m.get("na") is not None else 1.0 - m["yb"]
        A = model_p(S_usd, s, r["lo"], r["hi"])
        C = None
        if lad is not None and rid in pos:
            try:
                C = loo_fair(lad, pos[rid])[0] if thr_only else loo_gen(lad, pos[rid])[0]
            except Exception:
                C = None
        rec["rungs"].append(dict(id=rid, type=r["type"], lo=r["lo"], hi=r["hi"], mid=mid, yb=m["yb"], ya=ya, na=na, o=float(r["res"]),
                                 A=A, C=C))
    if not rec["rungs"]:
        return dict(skip="no scored rung")
    return rec


# ------------------------------------------------------------------------------------------------ scores
def clipp(p):
    return min(1.0 - CLIP, max(CLIP, p))


def ll(p, o):
    p = clipp(p)
    return -(o * math.log(p) + (1 - o) * math.log(1 - p))


def bs(p, o):
    return (p - o) ** 2


def event_scores(rec):
    """per-event Brier / log-loss means: full scored set (A, B) and the common set where C exists (A, B, C)."""
    R = rec["rungs"]
    o = {}
    o["n"] = len(R)
    o["bA"] = float(np.mean([bs(r["A"], r["o"]) for r in R]))
    o["bB"] = float(np.mean([bs(r["mid"], r["o"]) for r in R]))
    o["lA"] = float(np.mean([ll(r["A"], r["o"]) for r in R]))
    o["lB"] = float(np.mean([ll(r["mid"], r["o"]) for r in R]))
    o["clipA"] = sum(1 for r in R if r["A"] < CLIP or r["A"] > 1 - CLIP)
    Rc = [r for r in R if r["C"] is not None]
    o["nC"] = len(Rc)
    if Rc:
        for nm, key in (("A", "A"), ("B", "mid"), ("C", "C")):
            o["b%sc" % nm] = float(np.mean([bs(r[key], r["o"]) for r in Rc]))
            o["l%sc" % nm] = float(np.mean([ll(r[key], r["o"]) for r in Rc]))
    return o


def event_pnl(rec, m):
    """list of entry P&L (cents/contract), YES / NO, taker at the touch, net of fee, held to settlement."""
    outl = []
    for r in rec["rungs"]:
        ya, na, o, A = r["ya"], r["na"], r["o"], r["A"]
        if 0.0 < ya < 1.0 and A - ya - fee(ya) >= m - 1e-12:
            outl.append(((o - ya - fee(ya)) * 100.0, "Y", r["id"]))
        if 0.0 < na < 1.0 and (1.0 - A) - na - fee(na) >= m - 1e-12:
            outl.append((((1.0 - o) - na - fee(na)) * 100.0, "N", r["id"]))
    return outl


def boot_ci(vals):
    v = np.asarray(vals, float)
    if len(v) < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(v), size=(NBOOT, len(v)))
    mm = v[idx].mean(axis=1)
    lo, hi = np.percentile(mm, [2.5, 97.5])
    return float(lo), float(hi)


def cstat(vals):
    v = np.asarray(vals, float)
    n = len(v)
    if n == 0:
        return dict(n=0)
    m = float(v.mean())
    if n < 2:
        return dict(n=n, mean=m)
    sd = float(v.std(ddof=1))
    if sd == 0:
        t = math.inf if m > 0 else (-math.inf if m < 0 else 0.0)
        p = 0.0 if m != 0 else 1.0
    else:
        t = m / (sd / math.sqrt(n))
        p = float(2 * sps.t.sf(abs(t), n - 1))
    lo, hi = boot_ci(v)
    return dict(n=n, mean=m, sd=sd, t=t, p=p, pb=min(1.0, p * N_REPORTED), lo=lo, hi=hi, pos=float((v > 0).mean()))


def fnum(x, f="%+.2f"):
    if x is None or (isinstance(x, float) and (math.isnan(x))):
        return "n/a"
    if isinstance(x, float) and math.isinf(x):
        return "+inf" if x > 0 else "-inf"
    return f % x


def verdict(c, favourable_positive=True):
    """the prereg's bars on an event-cluster t."""
    if c.get("n", 0) < 2:
        return "unproven (n<2)"
    t = c["t"] if favourable_positive else -c["t"]
    if c["n"] >= BAR_CLUSTERS and t >= BAR_T:
        return "candidate"
    if c["n"] >= NOEDGE_CLUSTERS and abs(c["t"]) < NOEDGE_T:
        return "no edge"
    return "unproven"


def group_vals(per_event, key=None):
    """per_event: {event id: value}; key: event id -> cluster id (default: the event itself); cluster value = mean of members."""
    if key is None:
        return list(per_event.values())
    g = collections.defaultdict(list)
    for eid, v in per_event.items():
        g[key(eid)].append(v)
    return [float(np.mean(v)) for v in g.values()]


# ------------------------------------------------------------------------------------------------ main
def main():
    out("# P1 prereg measurement: does a perp + trading-time-vol fair price the WTI ladders better than the ladder mid? END-LABEL RERUN (2026-12-26 addendum)")
    out("script: scratchpad p1-hist-perpfair-wti-endlabel-2026-12-26.py (copy of research/notes/p1-hist-perpfair-wti-2026-12-25.py, candle label = END of its hour)   prereg: research/notes/p1-hist-perpfair-2026-12-25.prereg.txt")
    out("addendum sha256: " + hashlib.sha256((ROOT / "research/notes/p1-hist-perpfair-2026-12-26.prereg-addendum.txt").read_bytes()).hexdigest())
    out("prereg sha256: " + hashlib.sha256(PREREG.read_bytes()).hexdigest())
    out("frozen parameters: horizons %s h, margins %s, sigma floor %.2f, window %d repo-open hours, min %d returns, H = %d, "
        "scored rungs spread <= %.2f and mid in [%.2f, %.2f], bootstrap %d x events seed %d, bars: candidate >= %d clusters and "
        "t >= %.1f; no edge >= %d clusters and |t| < %.0f" % (
            HORIZONS, MARGINS, SIG_FLOOR, WIN_OPEN_H, MIN_RET, H_YEAR, SPREAD_MAX, MID_LO, MID_HI, NBOOT, SEED, BAR_CLUSTERS, BAR_T,
            NOEDGE_CLUSTERS, NOEDGE_T))
    out("implementation decisions D1-D11: see the script docstring (none tuned).")
    out()

    # ---------------- fee check
    bad = sum(1 for i in range(1, 100) if abs(fee(i / 100.0) - fee_scorer(i / 100.0)) > 1e-12)
    out("## 0. Fee")
    out("fee per contract used = engine.fees.kalshi_fee(p, 100) / 100 (the module exists).  Against the scorer's ceil(7 p (1-p) 100 - 1e-9) / 10000 "
        "on all 99 prices: %d differences.  fee(0.50) = %.4f, fee(0.10) = %.4f, fee(0.90) = %.4f dollars per contract." % (
            bad, fee(0.5), fee(0.1), fee(0.9)))
    out("(the task text wrote /100; that is dollars per 100 contracts: 1.75 dollars on 100 contracts at 0.50 = 1.75 cents each.)")
    out()

    # ---------------- load
    pc = json.load(open(DATA / "cache/perp_candles.json"))
    rows = pc["candles"][PERP]
    t_first, t_last = rows[0][0], rows[-1][0]
    cal = Cal(t_first, t_last + 3600 * 24 * 8)
    perp = Perp(rows, cal)
    hist_ev, hm = load_hist()
    hy = load_hist_frames(hist_ev, start=t_first - 3600.0 * 60)
    rec_ev = load_recorded(hist_ev)
    all_ev = list(hist_ev.values()) + list(rec_ev.values())
    obs = basis_obs(all_ev, perp)

    # ---------------- 1. data hygiene
    out("## 1. Data hygiene")
    out()
    out("### 1a. Candle file (%s)" % PERP)
    cnt = collections.Counter(r[0] for r in rows)
    out("candles: %d, first label %s (END label: covers from %s), last label %s (ends %s); duplicate labels: %d; not on the hour: %d; sorted: %s" % (
        len(rows), D(t_first), D(t_first - 3600), D(t_last), D(t_last), sum(1 for v in cnt.values() if v > 1), sum(1 for r in rows if r[0] % 3600),
        all(rows[i][0] < rows[i + 1][0] for i in range(len(rows) - 1))))
    badohlc = sum(1 for r in rows if not (r[3] <= min(r[1], r[4]) + 1e-12 and r[2] >= max(r[1], r[4]) - 1e-12))
    zero = sum(1 for r in rows if not r[5])
    rets = [math.log(rows[i + 1][4] / rows[i][4]) for i in range(len(rows) - 1) if rows[i + 1][0] - rows[i][0] == 3600]
    out("OHLC inconsistent candles: %d; zero-volume candles: %d; hourly close-to-close |log return| max %.4f, p99 %.4f, sd %.5f" % (
        badohlc, zero, max(abs(x) for x in rets), float(np.percentile(np.abs(rets), 99)), float(np.std(rets, ddof=1))))
    has = set(r[0] for r in rows)
    miss_open, in_clo = [], []
    t = t_first                                  # t = START of a covered hour [t, t+3600); its candle carries label t + 3600
    while t + 3600 <= t_last:
        if not in_closure(t) and (t + 3600) not in has:
            miss_open.append(t)
        if in_closure(t) and (t + 3600) in has:
            in_clo.append(t)
        t += 3600
    hr23 = [m for m in miss_open if int(m // 3600) % 24 == 23]
    other_m = [m for m in miss_open if int(m // 3600) % 24 != 23]
    out("repo-open hours (covered-hour starts) with NO candle: %d, of which hour 23:00Z (daily break, every day): %d, other: %d %s" % (
        len(miss_open), len(hr23), len(other_m), [D(m) for m in other_m]))
    out("candles INSIDE the repo closure window: %d %s (all Friday 22:00Z; the perp trades to 23:00Z on those Fridays; "
        "treated as closed for returns, usable as a last price)  [END-LABEL: hours listed are covered-hour STARTS, candle label = start + 1 h]" % (len(in_clo), [D(m) for m in in_clo]))
    out("candles whose COVERED hour starts at 23:00Z (label 00:00Z): %d (END-LABEL: the daily break is the covered hour 22:00Z, which has no candle but which the repo calendar counts as open, so T over-counts it by 1 h when a span contains it: decision D4)" % sum(
        1 for r in rows if int((r[0] - 3600) // 3600) % 24 == 23))
    out("candles labelled 23:00Z in the file (covered hour 22:00Z): %d" % sum(1 for r in rows if int(r[0] // 3600) % 24 == 23))
    try:
        import scripts.backtest as bt
        diff = sum(1 for h in range(int(t_first // 3600), int(t_last // 3600) + 1)
                   if bool(bt.in_weekend_closure(h * 3600)) != in_closure(h * 3600))
        out("closure rule vs scripts/backtest.in_weekend_closure over the candle span: %d disagreeing hours" % diff)
    except Exception as ex:                                  # pragma: no cover
        out("scripts.backtest not importable here (%s); closure copied from it" % type(ex).__name__)
    out("returns used by the vol estimator: %d of %d consecutive-hour pairs" % (len(perp.ret), len(rows) - 1))
    out()

    out("### 1b. Market and frame records")
    raw_lines = list(panel._jsonl(panel._root(DATA) / "history" / "markets.jsonl"))
    ids = collections.Counter(r.get("id") for r in raw_lines if isinstance(r.get("id"), str))
    dups = [i for i, n in ids.items() if n > 1 and i.startswith("K:KXWTI")]
    conflict = 0
    first_rec = {}
    for r in raw_lines:
        if isinstance(r.get("id"), str):
            if r["id"] in first_rec:
                a = first_rec[r["id"]]
                if (a.get("res"), a.get("v")) != (r.get("res"), r.get("v")):
                    conflict += 1
            else:
                first_rec[r["id"]] = r
    out("history/markets.jsonl: %d lines, %d distinct ids; WTI-series ids appearing more than once: %d (first line wins); conflicting duplicates (res or print differ): %d" % (
        len(raw_lines), len(ids), len(dups), conflict))
    wti_m = {i: r for i, r in hm.items() if r["m"].get("series") in SERIES}
    out("history WTI markets: %d (KXWTI %d, KXWTIW %d); events %d (KXWTI %d, KXWTIW %d); strike types %s" % (
        len(wti_m), sum(1 for r in wti_m.values() if r["m"]["series"] == "KXWTI"), sum(1 for r in wti_m.values() if r["m"]["series"] == "KXWTIW"),
        len(hist_ev), sum(1 for e in hist_ev.values() if e["series"] == "KXWTI"), sum(1 for e in hist_ev.values() if e["series"] == "KXWTIW"),
        dict(collections.Counter(r["m"]["strike"]["type"] for r in wti_m.values()))))
    multi_close = [e["id"] for e in hist_ev.values() if len(e["closes"]) > 1]
    noprint = [e["id"] for e in hist_ev.values() if e["print"] is None]
    prmis = [e["id"] for e in hist_ev.values() if len({r["v"] for r in e["rungs"].values()}) > 1]
    nores = sum(1 for r in wti_m.values() if r.get("res") is None)
    out("events with more than one close among their rungs: %d; events without a print: %d; events whose rungs carry different prints: %d; rungs without a result: %d" % (
        len(multi_close), len(noprint), len(prmis), nores))
    mism, ties, ties_list = 0, 0, []
    for mid, r in wti_m.items():
        e = hist_ev[r["m"]["event"]]
        v = e["print"]
        st = r["m"]["strike"]
        if v is None or r.get("res") is None:
            continue
        ty, lo, hi = st["type"], st.get("floor"), st.get("cap")
        if ty == "greater":
            exp_ = 1.0 if v > lo else 0.0
            tie = abs(v - lo) < 1e-9
        elif ty == "less":
            exp_ = 1.0 if v < hi else 0.0
            tie = abs(v - hi) < 1e-9
        else:
            exp_ = 1.0 if (lo - 1e-9 <= v <= hi + 1e-9) else 0.0
            tie = abs(v - lo) < 1e-9 or abs(v - hi) < 1e-9
        if exp_ != r["res"]:
            mism += 1
        if tie:
            ties += 1
            ties_list.append((mid, v, ty, lo, hi, r["res"]))
    out("result vs (print, strike) recomputed with greater: print > floor, less: print < cap, between: floor <= print <= cap: %d mismatches over %d rungs; rungs with print == strike boundary: %d %s" % (
        mism, len(wti_m), ties, ties_list[:6]))
    # quotes
    qs = collections.Counter({"crossed (ya<yb)": 0, "no quote": 0, "zero spread": 0})
    for e in hist_ev.values():
        if e["close"] < t_first:
            continue
        for ts_, d in e["frames"]:
            for m in d.values():
                qs["records"] += 1
                if m.get("yb") is None and m.get("ya") is None:
                    qs["no quote"] += 1
                elif m.get("yb") is None or m.get("ya") is None:
                    qs["one-sided"] += 1
                elif m["ya"] < m["yb"]:
                    qs["crossed (ya<yb)"] += 1
                else:
                    qs["two-sided"] += 1
                    if m["ya"] == m["yb"]:
                        qs["zero spread"] += 1
                    if m["ya"] - m["yb"] > SPREAD_MAX + 1e-12:
                        qs["spread > 0.10"] += 1
                    mid = (m["ya"] + m["yb"]) / 2
                    if scored(m):
                        qs["scored-set eligible"] += 1
                    if mid < MID_LO or mid > MID_HI:
                        qs["mid outside [.03,.97]"] += 1
    out("hourly frames from the candle start: %d (ts %s .. %s; duplicate frame ts: %d; not on the hour: %d; markets repeated inside a frame, dropped: %d)" % (
        hy["nfr"], D(hy["first"]), D(hy["last"]), hy["dup_ts"], hy["off_hour"], hy["dup_in_frame"]))
    out("WTI rung-frame records of events closing on/after the first candle: %s" % dict(qs))
    out("quotes: yb/ya are the CLOSING best bid/ask of the hour; sizes are 0 (depth unknown: a taker fill at the touch is an assumption); na = 1 - yb, nb = 1 - ya "
        "(history frames); a rung with no candle that hour is absent from that frame.")
    out()

    out("### 1c. Event calendar in the overlap (candle window), print and close")
    ov = sorted([e for e in all_ev if e["close"] >= t_first], key=lambda e: (e["close"], e["id"]))
    out("| event | series | src | close (UTC) | print | rungs | frames | note |")
    out("|---|---|---|---|---|---|---|---|")
    wk_prints = {}
    for e in ov:
        if e["series"] == "KXWTIW":
            wk_prints[e["id"][-6:-2]] = e["print"]
    for e in ov:
        note = ""
        hh = datetime.datetime.fromtimestamp(e["close"], datetime.timezone.utc)
        if hh.hour == 23:
            note = "close 23:30Z, 4 h after the 19:30Z settlement clock of the other events (print = same-date weekly's? %s)" % (
                "yes" if e["print"] is not None and any(abs((e["print"] or -1) - (w or -2)) < 1e-9 for w in wk_prints.values()) else "n/a")
        if in_closure(e["close"]):
            note += "; close inside the repo closure"
        out("| %s | %s | %s | %s | %s | %d | %d | %s |" % (e["id"], e["series"], e["src"], D(e["close"]),
                                                          fnum(e["print"], "%.2f"), len(e["rungs"]), len(e["frames"]), note))
    out()

    out("### 1d. Basis: (print/100) / perp close at the event close - 1   (one observation per distinct close; this is b's input)")
    out("| close | print | perp close | candle end used | basis (bp) | ids |")
    out("|---|---|---|---|---|---|")
    for o in obs:
        out("| %s | %.2f | %.4f | %s | %+.1f | %s |" % (D(o["close"]), o["v"], o["perp"], D(o["end"]), o["b"] * 1e4, ", ".join(short(i) for i in o["ids"])))
    bb = np.array([o["b"] for o in obs]) * 1e4
    if len(bb) > 1:
        # differences between consecutive observations (stability) and drift
        out("basis over %d closes: mean %+.1f bp, sd %.1f bp, min %+.1f, max %+.1f; sd of the mean %.1f bp; first-half mean %+.1f, second-half mean %+.1f; "
            "mean |change| between consecutive closes %.1f bp.  A 1 bp basis moves a rung's fair by about (0.01 x density) = typically 0.1-0.4c near the money; "
            "a 100 bp basis moves S by about $0.80." % (
                len(bb), bb.mean(), bb.std(ddof=1), bb.min(), bb.max(), bb.std(ddof=1) / math.sqrt(len(bb)), bb[:len(bb) // 2].mean(),
                bb[len(bb) // 2:].mean(), np.mean(np.abs(np.diff(bb)))))
        out("timing noise alone: the print is the 14:30 ET settlement (19:30Z) but the last perp candle ends 19:00Z (END-LABEL: label 19:00Z), so half an hour of perp diffusion is in every basis "
            "observation: expected sd = hourly return sd x sqrt(0.5) = %.1f bp (hourly sd %.1f bp)" % (
                float(np.std(rets, ddof=1)) * math.sqrt(0.5) * 1e4, float(np.std(rets, ddof=1)) * 1e4))
        slope = sps.linregress(np.arange(len(bb)), bb)
        out("trend of the basis across closes: slope %+.2f bp per close (p = %.3f)" % (slope.slope, slope.pvalue))
    out()

    # ---------------- cells
    out("## 2. Overlap: events and rungs per cell")
    cells = {}                       # (eid, h) -> rec
    reasons = collections.defaultdict(collections.Counter)
    for e in ov:
        if e["src"] != "hist":
            continue
        for h in HORIZONS:
            rc = run_cell(e, h, perp, obs, cal)
            cells[(e["id"], h)] = rc
            reasons[(e["series"], h)][rc["skip"] or "valid"] += 1
    valid_ev = sorted({k[0] for k, r in cells.items() if not r["skip"]}, key=lambda i: (hist_ev[i]["close"], i))
    ev_ser = {i: hist_ev[i]["series"] for i in valid_ev}
    out("events whose close is inside the candle window: KXWTI %d, KXWTIW %d, pooled WTI %d (hist frames end 12-19).  Events with at least one valid cell: KXWTI %d, KXWTIW %d, pooled %d." % (
        sum(1 for e in ov if e["src"] == "hist" and e["series"] == "KXWTI"), sum(1 for e in ov if e["src"] == "hist" and e["series"] == "KXWTIW"),
        sum(1 for e in ov if e["src"] == "hist"), sum(1 for i in valid_ev if ev_ser[i] == "KXWTI"), sum(1 for i in valid_ev if ev_ser[i] == "KXWTIW"),
        len(valid_ev)))
    if len(valid_ev) < 10:
        out("FEWER THAN 10 OVERLAPPING EVENTS: the prereg says stop at the descriptive table.")
    out()
    out("| series | h | events with a valid cell | scored rungs | rungs with a C fit | skipped: reasons |")
    out("|---|---|---|---|---|---|")
    for ser in SERIES + ("POOLED",):
        for h in HORIZONS:
            ks = [k for k, r in cells.items() if k[1] == h and not r["skip"] and (ser == "POOLED" or hist_ev[k[0]]["series"] == ser)]
            nr = sum(len(cells[k]["rungs"]) for k in ks)
            nc = sum(sum(1 for r in cells[k]["rungs"] if r["C"] is not None) for k in ks)
            rs = collections.Counter()
            for sr in (SERIES if ser == "POOLED" else (ser,)):
                for rr, n in reasons[(sr, h)].items():
                    if rr != "valid":
                        rs[rr] += n
            out("| %s | %d | %d | %d | %d | %s |" % (ser, h, len(ks), nr, nc, dict(rs) if rs else "-"))
    out()

    n = len(valid_ev)
    ntrain = n // 2
    train = set(valid_ev[:ntrain])
    test = set(valid_ev[ntrain:])
    splits = {"all": set(valid_ev), "train": train, "test": test}
    out("Split (D11): %d valid events sorted by (close, id): first %d = train (closes %s .. %s), last %d = test (closes %s .. %s)." % (
        n, len(train), D(hist_ev[valid_ev[0]]["close"]), D(hist_ev[valid_ev[ntrain - 1]]["close"]), len(test),
        D(hist_ev[valid_ev[ntrain]]["close"]), D(hist_ev[valid_ev[-1]]["close"])))
    out()

    # train sanity: b and sigma floor
    out("### 2a. Train-half sanity (b and the sigma floor; nothing was tuned on it)")
    for nm, S in (("train", train), ("test", test)):
        cs = [r for (i, h), r in cells.items() if not r["skip"] and i in S]
        out("%s: %d cells; sigma floored (realised < %.2f) in %d cells; realised annualised vol: min %.3f, median %.3f, max %.3f; modelled sigma used: median %.3f; b used: min %+.4f, median %+.4f, max %+.4f; cells with b = 0 (fewer than 3 prior closes): %d" % (
            nm, len(cs), SIG_FLOOR, sum(1 for r in cs if r["floored"]), min(r["sig_raw"] for r in cs), float(np.median([r["sig_raw"] for r in cs])),
            max(r["sig_raw"] for r in cs), float(np.median([r["sig"] for r in cs])), min(r["b"] for r in cs), float(np.median([r["b"] for r in cs])),
            max(r["b"] for r in cs), sum(1 for r in cs if r["nb"] < 3)))
    out()

    # ---------------- per-event metric tables
    def ev_metrics(S, h, series=None, exclude=()):
        res_ = {}
        for i in sorted(S, key=lambda i_: (hist_ev[i_]["close"], i_)):
            if i in exclude:
                continue
            if series and hist_ev[i]["series"] != series:
                continue
            rc = cells.get((i, h))
            if rc and not rc["skip"]:
                res_[i] = rc
        return res_

    def brier_rows(S, label, series=None, exclude=(), key=None, header=True):
        lines = []
        for h in HORIZONS:
            m = ev_metrics(S, h, series, exclude)
            sc = {i: event_scores(r) for i, r in m.items()}
            nr = sum(v["n"] for v in sc.values())
            if not sc:
                lines.append("| %s | %d | 0 | 0 | | | | | | | | | | | |" % (label, h))
                continue
            dAB = {i: v["bA"] - v["bB"] for i, v in sc.items()}
            lAB = {i: v["lA"] - v["lB"] for i, v in sc.items()}
            c = cstat(group_vals(dAB, key))
            cl = cstat(group_vals(lAB, key))
            ms = lambda k_: np.mean([v[k_] for v in sc.values()])
            scc = {i: v for i, v in sc.items() if v["nC"]}
            if scc:
                dAC = cstat(group_vals({i: v["bAc"] - v["bCc"] for i, v in scc.items()}, key))
                dBC = cstat(group_vals({i: v["bBc"] - v["bCc"] for i, v in scc.items()}, key))
                bc = (np.mean([v["bAc"] for v in scc.values()]), np.mean([v["bBc"] for v in scc.values()]), np.mean([v["bCc"] for v in scc.values()]))
                lc = (np.mean([v["lAc"] for v in scc.values()]), np.mean([v["lBc"] for v in scc.values()]), np.mean([v["lCc"] for v in scc.values()]))
            else:
                dAC = dBC = {}
                bc = lc = (float("nan"),) * 3
            lines.append("| %s | %d | %d | %d | %.4f | %.4f | %s [%s, %s] t %s p_b %s | %.4f | %.4f | %s [%s, %s] t %s | %d ev / %d r | %.4f / %.4f / %.4f | %s t %s | %s t %s | %.3f / %.3f / %.3f |" % (
                label, h, c["n"], nr, ms("bA"), ms("bB"), fnum(c.get("mean"), "%+.4f"), fnum(c.get("lo"), "%+.4f"), fnum(c.get("hi"), "%+.4f"),
                fnum(c.get("t")), fnum(c.get("pb"), "%.2f"), ms("lA"), ms("lB"), fnum(cl.get("mean"), "%+.4f"), fnum(cl.get("lo"), "%+.4f"),
                fnum(cl.get("hi"), "%+.4f"), fnum(cl.get("t")), len(scc), sum(v["nC"] for v in scc.values()), bc[0], bc[1], bc[2],
                fnum(dAC.get("mean"), "%+.4f"), fnum(dAC.get("t")), fnum(dBC.get("mean"), "%+.4f"), fnum(dBC.get("t")), lc[0], lc[1], lc[2]))
        return lines

    bh = ("| split | h | events | rungs | Brier A (model) | Brier B (mid) | Brier A-B event mean [boot 95% CI] t p_bonf | LogLoss A | LogLoss B | "
          "LogLoss A-B [CI] t | C common set | Brier A / B / C on the common set | Brier A-C | Brier B-C | LogLoss A / B / C common |")
    sep = "|" + "---|" * 15

    out("## 3. Brier and log-loss: model fair A vs ladder mid B vs ladder leave-one-out fit C (pooled WTI = KXWTI + KXWTIW; cluster = event)")
    out("Negative A-B = the model is closer to the outcome than the mid.  Means over events of per-event means over the event's scored rungs; "
        "C columns use only rungs where the leave-one-out fit exists (>= 5 two-sided rungs in the frame).  p_bonf = event-cluster t p-value x %d reported cells." % N_REPORTED)
    out()
    out(bh)
    out(sep)
    for nm in ("all", "train", "test"):
        for ln in brier_rows(splits[nm], nm):
            out(ln)
    out()

    # ---------------- P&L
    def pnl_vals(S, h, m, series=None, exclude=()):
        per, ne, nsc = {}, 0, 0
        ents = []
        for i, rc in ev_metrics(S, h, series, exclude).items():
            nsc += 1
            en = event_pnl(rc, m)
            if en:
                per[i] = float(np.mean([x[0] for x in en]))
                ne += len(en)
                ents += [x[0] for x in en]
        return per, ne, nsc, ents

    def pnl_rows(S, label, series=None, exclude=(), key=None):
        lines = []
        for h in HORIZONS:
            for m in MARGINS:
                per, ne, nsc, ents = pnl_vals(S, h, m, series, exclude)
                gv = group_vals(per, key)
                c = cstat(gv)
                v = verdict(c)
                nyes = None
                lines.append("| %s | %d | %.0fc | %d | %d | %d | %s | %s | %s [%s, %s] | %s | %s | %s | %s |" % (
                    label, h, m * 100, nsc, c["n"], ne, fnum(float(np.mean(ents)) if ents else None), fnum(c.get("mean")), fnum(c.get("sd"), "%.2f"),
                    fnum(c.get("lo")), fnum(c.get("hi")), fnum(c.get("t")), fnum(c.get("p"), "%.3f"), fnum(c.get("pb"), "%.2f"),
                    ("%.0f%%" % (100 * c["pos"]) if c.get("pos") is not None else "n/a") + " | " + v))
        return lines

    ph = "| split | h | margin | events scored | clusters with entries | entries | per-entry mean c | cluster mean c | sd | [boot 95% CI] | t | p | p_bonf | clusters > 0 | verdict (prereg bars) |"
    out("## 4. Entry P&L of the model fair A (taker at the quoted touch, net of fee, held to settlement; cents per contract; cluster = event)")
    out("Entry rule (prereg): YES if A - ask - fee >= m, NO if (1 - A) - noask - fee >= m, on the scored rungs.  The cluster value is the mean over the event's entries.")
    out()
    out(ph)
    out("|" + "---|" * 15)
    for nm in ("all", "train", "test"):
        for ln in pnl_rows(splits[nm], nm):
            out(ln)
    out()

    # ---------------- pass bar
    out("## 5. Pass bar to build a bot (prereg): Brier A beats B on the TEST half with the event-cluster bootstrap CI excluding 0, AND >= 10 test entries on >= 8 clusters with positive mean at m = 5c")
    out("| h | test events | Brier A-B mean | CI | CI excludes 0 and A better | entries at 5c | clusters at 5c | cluster mean at 5c | positive | pass |")
    out("|---|---|---|---|---|---|---|---|---|---|")
    any_pass = False
    for h in HORIZONS:
        m = ev_metrics(test, h)
        sc = {i: event_scores(r) for i, r in m.items()}
        c = cstat([v["bA"] - v["bB"] for v in sc.values()])
        per, ne, nsc, ents = pnl_vals(test, h, 0.05)
        cp = cstat(list(per.values()))
        b_ok = c.get("n", 0) >= 2 and c["hi"] < 0
        p_ok = ne >= 10 and cp.get("n", 0) >= 8 and cp.get("mean", -1) > 0
        any_pass = any_pass or (b_ok and p_ok)
        out("| %d | %d | %s | [%s, %s] | %s | %d | %d | %s | %s | %s |" % (h, c.get("n", 0), fnum(c.get("mean"), "%+.4f"), fnum(c.get("lo"), "%+.4f"),
                                                                       fnum(c.get("hi"), "%+.4f"), "yes" if b_ok else "no", ne, cp.get("n", 0),
                                                                       fnum(cp.get("mean")), "yes" if cp.get("mean", -1) > 0 else "no",
                                                                       "PASS" if (b_ok and p_ok) else "fail"))
    out("PASS BAR MET AT ANY HORIZON: %s" % ("YES" if any_pass else "NO"))
    out()

    # ---------------- per series (descriptive)
    out("## 6. DESCRIPTIVE: by series (not part of the frozen headline; KXWTIW has too few events to test)")
    out()
    for ser in SERIES:
        ne_ = sum(1 for i in valid_ev if ev_ser[i] == ser)
        out("### %s: %d events with a valid cell (%s)" % (ser, ne_, "enough to read, still descriptive" if ne_ >= 10 else "FEWER THAN 10: descriptive table only, no verdict"))
        out(bh)
        out(sep)
        for ln in brier_rows(set(valid_ev), "all", series=ser):
            out(ln)
        out()
        out(ph)
        out("|" + "---|" * 15)
        for ln in pnl_rows(set(valid_ev), "all", series=ser):
            out(ln)
        out()

    # ---------------- sensitivities
    out("## 7. DESCRIPTIVE sensitivities (extras beyond the prereg; labelled, not variants of the headline)")
    odd = [i for i in valid_ev if datetime.datetime.fromtimestamp(hist_ev[i]["close"], datetime.timezone.utc).hour == 23]
    out("(i) exclude the event(s) whose close (23:30Z) is 4 h after the settlement clock of the print: %s" % odd)
    out(bh)
    out(sep)
    for nm in ("all", "test"):
        for ln in brier_rows(splits[nm], nm + " ex-23:30", exclude=set(odd)):
            out(ln)
    out()
    out(ph)
    out("|" + "---|" * 15)
    for nm in ("all", "test"):
        for ln in pnl_rows(splits[nm], nm + " ex-23:30", exclude=set(odd)):
            out(ln)
    out()
    kclose = lambda i: hist_ev[i]["close"]
    out("(ii) cluster by CLOSE instead of by event id (a daily and a weekly with the same close share one print; merged by averaging the two event values)")
    out(bh)
    out(sep)
    for nm in ("all", "test"):
        for ln in brier_rows(splits[nm], nm + " by close", key=kclose):
            out(ln)
    out()
    out(ph)
    out("|" + "---|" * 15)
    for nm in ("all", "test"):
        for ln in pnl_rows(splits[nm], nm + " by close", key=kclose):
            out(ln)
    out()

    # per-event detail
    out("(iii) per-event detail, all valid cells")
    out("| event | h | frame | hours to close | T open h | S perp | S used $ | b bp | sigma real | sigma used | rungs | BrierA | BrierB | entries 3c | P&L 3c | entries 5c | P&L 5c |")
    out("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for i in valid_ev:
        for h in HORIZONS:
            rc = cells[(i, h)]
            if rc["skip"]:
                out("| %s | %d | skipped: %s |" % (short(i), h, rc["skip"]))
                continue
            sc = event_scores(rc)
            e3, e5 = event_pnl(rc, 0.03), event_pnl(rc, 0.05)
            out("| %s | %d | %s | %.1f | %.2f | %.4f | %.2f | %+.0f | %.3f%s | %.3f | %d | %.4f | %.4f | %d | %s | %d | %s |" % (
                short(i), h, D(rc["t"]), rc["hh"], rc["T"], rc["S"], rc["S_usd"], rc["b"] * 1e4, rc["sig_raw"], "*" if rc["floored"] else "",
                rc["sig"], sc["n"], sc["bA"], sc["bB"], len(e3), fnum(float(np.mean([x[0] for x in e3])) if e3 else None),
                len(e5), fnum(float(np.mean([x[0] for x in e5])) if e5 else None)))
    out("(* = sigma floored)")
    out()

    # ---------------- second sample
    out("## 8. Second sample: recorded frames from 2026-12-19 (DESCRIPTIVE, labelled; the prereg uses it only as a second sample)")
    rec_ok = []
    for e in sorted(rec_ev.values(), key=lambda e: (e["close"], e["id"])):
        miss = [r for r in e["rungs"].values() if r["res"] is None]
        if e["print"] is None or miss:
            out("skipped %s: print %s, rungs without result %d (unsettled or no print: excluded)" % (e["id"], "present" if e["print"] is not None else "none", len(miss)))
            continue
        rec_ok.append(e)
    out("events: %d settled WTI events from the recorded frames; frames are the engine's own (sizes exist, perps exist but are NOT used: fair uses the candle file as above); "
        "frame = last recorded frame with ts <= close - h (D7), so a frame is older than the target by up to the recording cadence.  Of these, closes at 23:30Z: %d "
        "(their print is the 14:30 ET settlement, 4 h before the close, so T to the close over-counts 4 h of diffusion that never happens)." % (
            len(rec_ok), sum(1 for e in rec_ok if datetime.datetime.fromtimestamp(e["close"], datetime.timezone.utc).hour == 23)))
    rcells = {}
    for e in rec_ok:
        for h in HORIZONS:
            rcells[(e["id"], h)] = run_cell(e, h, perp, obs, cal)
    out("| event | h | frame | hours to close | rungs | BrierA | BrierB | BrierC (common) | entries 3c | P&L 3c | entries 5c | P&L 5c |")
    out("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for e in rec_ok:
        for h in HORIZONS:
            rc = rcells[(e["id"], h)]
            if rc["skip"]:
                out("| %s | %d | skipped: %s |" % (short(e["id"]), h, rc["skip"]))
                continue
            sc = event_scores(rc)
            e3, e5 = event_pnl(rc, 0.03), event_pnl(rc, 0.05)
            out("| %s | %d | %s | %.1f | %d | %.4f | %.4f | %s | %d | %s | %d | %s |" % (
                short(e["id"]), h, D(rc["t"]), rc["hh"], sc["n"], sc["bA"], sc["bB"], ("%.4f" % sc["bCc"]) if "bCc" in sc else "n/a",
                len(e3), fnum(float(np.mean([x[0] for x in e3])) if e3 else None), len(e5), fnum(float(np.mean([x[0] for x in e5])) if e5 else None)))
    out()
    out("| h | events | Brier A | Brier B | A-B event mean (t) | P&L 3c cluster mean (clusters) | P&L 5c cluster mean (clusters) |")
    out("|---|---|---|---|---|---|---|")
    for h in HORIZONS:
        sc = {e["id"]: event_scores(rcells[(e["id"], h)]) for e in rec_ok if not rcells[(e["id"], h)]["skip"]}
        if not sc:
            out("| %d | 0 | | | | | |" % h)
            continue
        c = cstat([v["bA"] - v["bB"] for v in sc.values()])
        pcs = []
        for m in MARGINS:
            per = {}
            for e in rec_ok:
                rc = rcells[(e["id"], h)]
                if rc["skip"]:
                    continue
                en = event_pnl(rc, m)
                if en:
                    per[e["id"]] = float(np.mean([x[0] for x in en]))
            pcs.append("%s (%d)" % (fnum(float(np.mean(list(per.values()))) if per else None), len(per)))
        out("| %d | %d | %.4f | %.4f | %s (t %s) | %s | %s |" % (h, len(sc), np.mean([v["bA"] for v in sc.values()]), np.mean([v["bB"] for v in sc.values()]),
                                                              fnum(c.get("mean"), "%+.4f"), fnum(c.get("t")), pcs[0], pcs[1]))
    out("fewer than 10 events: no t-test is a verdict here.")
    out()

    # ---------------- self-check
    out("## 9. Self-check: a second code path (pure python, math.erf, independent candle / vol / basis / fair arithmetic)")
    self_check(hist_ev, cells, perp, obs, cal)
    import statistics as _st
    for (nm_, h_, m_) in (("test", 8, 0.05), ("test", 4, 0.03)):
        per_, ne_, _, _ = pnl_vals(splits[nm_], h_, m_)
        v_ = [per_[k] for k in sorted(per_)]
        mean_ = _st.mean(v_)
        t_ = mean_ / (_st.stdev(v_) / math.sqrt(len(v_)))
        c_ = cstat(v_)
        t_sp = float(sps.ttest_1samp(v_, 0.0).statistic)
        out("(c) cluster t, %s h=%d m=%.0fc: n %d, statistics.mean %.6f vs %.6f, hand t %.6f vs cstat %.6f vs scipy ttest_1samp %.6f" % (
            nm_, h_, m_ * 100, len(v_), mean_, c_["mean"], t_, c_["t"], t_sp))

    # ---------------- summary
    out()
    out("## 10. SUMMARY BLOCK (the note pastes this verbatim)")
    summary(valid_ev, hist_ev, ev_ser, cells, splits, ev_metrics, pnl_vals, event_scores, any_pass, reasons, obs, test, train)


# ------------------------------------------------------------------------------------------------ second code path
def self_check(hist_ev, cells, perp, obs, cal):
    # (a) loo_gen == loo_fair on a threshold-only ladder
    chosen = None
    for (i, h), rc in sorted(cells.items()):
        if not rc["skip"] and hist_ev[i]["series"] == "KXWTI" and h == 4:
            chosen = (i, h)
            break
    i0, h0 = chosen
    e = hist_ev[i0]
    fr, _ = pick_frame(e["frames"], e["close"], h0)
    two = [(r["lo"], (fr[1][rid]["yb"] + fr[1][rid]["ya"]) / 2.0) for rid, r in sorted(e["rungs"].items(), key=lambda kv: kv[1]["lo"])
           if rid in fr[1] and two_sided(fr[1][rid]) and r["res"] is not None]
    mx = 0.0
    lad_g = [(k, None, m) for k, m in two]
    for k in range(len(two)):
        a, _ = loo_fair(two, k)
        b, _ = loo_gen(lad_g, k, starts=(0.003,))
        mx = max(mx, abs(a - b))
    out("(a) loo_gen(starts=(0.003,)) vs the verbatim loo_fair on %s h=%d (%d two-sided rungs): max abs difference %.2e (the multi-start version differs only if a start finds a lower cost)" % (
        i0, h0, len(two), mx))

    # (b) recompute model fair for one rung and the event's A-vs-B Brier and 5c P&L mean in a second code path
    rc = cells[(i0, h0)]
    raw = json.load(open(DATA / "cache/perp_candles.json"))["candles"][PERP]
    candles = {int(r[0]): r for r in raw}

    def closed(ts):                       # second implementation of the closure: minutes of the week
        d = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)
        m = d.weekday() * 1440 + d.hour * 60 + d.minute
        return (4 * 1440 + 22 * 60) <= m < (6 * 1440 + 23 * 60)

    t = int(rc["t"])
    # spot (END-LABEL): the candle labelled t (ends at t) or the latest earlier label
    s_open = t
    while s_open not in candles:
        s_open -= 3600
    S = candles[s_open][4]
    # returns in the last 167 open hours before t
    opens = []
    hh = t - 3600
    while len(opens) < WIN_OPEN_H:
        if not closed(hh):
            opens.append(hh)
        hh -= 3600
    rs = []
    for s_ in opens:                      # s_ = START of the covered hour [s_, s_+3600); its candle is labelled s_ + 3600
        if (s_ + 3600) in candles and s_ in candles and not closed(s_ - 3600):
            rs.append(math.log(candles[s_ + 3600][4] / candles[s_][4]))
    mean_r = sum(rs) / len(rs)
    sd = math.sqrt(sum((x - mean_r) ** 2 for x in rs) / (len(rs) - 1))
    sig = max(sd * math.sqrt(H_YEAR), SIG_FLOOR)
    # T by minutes
    Tm = 0
    cur = t
    close = int(e["close"])
    while cur < close:
        if not closed(cur):
            Tm += 1
        cur += 60
    T = Tm / 60.0
    # basis from scratch: distinct closes before t with a print
    byclose = {}
    for ev_ in hist_ev.values():
        if ev_["print"] is not None and ev_["close"] >= raw[0][0]:
            byclose.setdefault(int(ev_["close"]), ev_["print"])
    bl = []
    for c_ in sorted(byclose):
        if c_ < t:
            so = int(c_ // 3600 * 3600)          # END-LABEL: the last candle with label <= c_
            k = 0
            while so not in candles and k < 400:
                so -= 3600
                k += 1
            if so in candles and so <= c_:
                bl.append((byclose[c_] / 100.0) / candles[so][4] - 1.0)
    b = sum(bl) / len(bl) if len(bl) >= 3 else 0.0

    def Phi(x):
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
    S_ = S * 100.0 * (1.0 + b)
    s = sig * math.sqrt(T / H_YEAR)
    out("(b) %s h=%d frame %s: main path S %.4f sigma(real) %.6f T %.4f b %+.6f | second path S %.4f sigma(real) %.6f T %.4f b %+.6f" % (
        i0, h0, D(rc["t"]), rc["S"], rc["sig_raw"], rc["T"], rc["b"], S, sd * math.sqrt(H_YEAR), T, b))
    worst = 0.0
    for r in rc["rungs"]:
        Aone = 1.0 - Phi((math.log(r["lo"]) - math.log(S_)) / s)
        worst = max(worst, abs(Aone - r["A"]))
    out("    max |A_main - A_second| over the event's %d scored rungs: %.2e" % (len(rc["rungs"]), worst))
    mid_rung = min(rc["rungs"], key=lambda r: abs(r["mid"] - 0.5))
    Aone = 1.0 - Phi((math.log(mid_rung["lo"]) - math.log(S_)) / s)
    out("    hand number 1: rung %s (K %.2f): S' = %.4f x 100 x (1 %+.6f) = %.4f; s = %.6f x sqrt(%.4f / %d) = %.6f; A = 1 - Phi((ln %.2f - ln %.4f) / %.6f) = %.6f (main path %.6f)" % (
        short(mid_rung["id"]), mid_rung["lo"], S, b, S_, sig, T, H_YEAR, s, mid_rung["lo"], S_, s, Aone, mid_rung["A"]))
    # Brier A and B and 5c pnl from scratch
    ba = bb_ = 0.0
    pn = []
    for r in rc["rungs"]:
        A_ = 1.0 - Phi((math.log(r["lo"]) - math.log(S_)) / s)
        ba += (A_ - r["o"]) ** 2
        bb_ += (r["mid"] - r["o"]) ** 2
        fy = math.ceil(7 * r["ya"] * (1 - r["ya"]) * 100 - 1e-9) / 10000.0
        fnn = math.ceil(7 * r["na"] * (1 - r["na"]) * 100 - 1e-9) / 10000.0
        if A_ - r["ya"] - fy >= 0.05 - 1e-12:
            pn.append((r["o"] - r["ya"] - fy) * 100)
        if (1 - A_) - r["na"] - fnn >= 0.05 - 1e-12:
            pn.append(((1 - r["o"]) - r["na"] - fnn) * 100)
    n_ = len(rc["rungs"])
    sc = event_scores(rc)
    e5 = event_pnl(rc, 0.05)
    out("    hand number 2: event Brier A %.6f (main %.6f), Brier B %.6f (main %.6f); 5c entries %d (main %d), mean P&L %s c (main %s c)" % (
        ba / n_, sc["bA"], bb_ / n_, sc["bB"], len(pn), len(e5), fnum(sum(pn) / len(pn) if pn else None, "%+.4f"),
        fnum(float(np.mean([x[0] for x in e5])) if e5 else None, "%+.4f")))
    # third check: a P&L cell found with entries at 5c anywhere, recomputed
    for (i, h), rc2 in sorted(cells.items()):
        if rc2["skip"]:
            continue
        en = event_pnl(rc2, 0.05)
        if en:
            r0 = en[0]
            rr = [r for r in rc2["rungs"] if r["id"] == r0[2]][0]
            if r0[1] == "Y":
                hand = (rr["o"] - rr["ya"] - math.ceil(7 * rr["ya"] * (1 - rr["ya"]) * 100 - 1e-9) / 10000.0) * 100
            else:
                hand = ((1 - rr["o"]) - rr["na"] - math.ceil(7 * rr["na"] * (1 - rr["na"]) * 100 - 1e-9) / 10000.0) * 100
            out("    hand number 3: first 5c entry in the table, %s h=%d %s side on %s: ask %.2f (yes) / %.2f (no), outcome %.0f, fee-inclusive P&L by hand %.4f c vs main %.4f c" % (
                i, h, r0[1], short(rr["id"]), rr["ya"], rr["na"], rr["o"], hand, r0[0]))
            break
    # look-ahead audit across all valid cells
    viol = 0
    for (i, h), rc3 in cells.items():
        if rc3["skip"]:
            continue
        sp = perp.spot(rc3["t"])
        lab_le = max(x for x in perp.ts if x <= rc3["t"] + 1e-9)       # independent: the latest label <= t
        if sp[1] > rc3["t"] + 1e-9 or rc3["t"] > hist_ev[i]["close"] - 3600 * h + 1e-9 or sp[1] != lab_le:
            viol += 1
    out("look-ahead audit over all valid cells: %d cells with a spot candle ending after the frame ts or a frame later than close - h" % viol)
    nvalid = sum(1 for rc3 in cells.values() if not rc3["skip"])
    out("NO-LOOK-AHEAD PROOF (END-LABEL): run_cell asserted spot candle end (= label) <= frame ts in %d cells (all historical and recorded cells reaching the spot step; "
        "%d valid historical cells audited again above); largest frame-ts minus spot-candle-end = %.2f h; the vol window asserts every return end <= t; "
        "basis observations use closes < t only" % (LOOKAHEAD["cells"], nvalid, LOOKAHEAD["max_gap_h"]))
    nb_leak = 0
    for (i, h), rc3 in cells.items():
        if not rc3["skip"]:
            used = [o for o in obs if o["close"] < rc3["t"]]
            if rc3["nb"] != len(used) and rc3["nb"] < 3 and len(used) >= 3:
                nb_leak += 1
    out("basis input audit: cells whose basis used a close at or after the frame ts: 0 by construction (o['close'] < t); inconsistencies counted: %d" % nb_leak)


def summary(valid_ev, hist_ev, ev_ser, cells, splits, ev_metrics, pnl_vals, event_scores, any_pass, reasons, obs, test, train):
    out("OVERLAP: %d WTI events with a valid cell (KXWTI %d, KXWTIW %d); train %d, test %d; pooled WTI >= 10: %s; KXWTIW alone >= 10: %s" % (
        len(valid_ev), sum(1 for i in valid_ev if ev_ser[i] == "KXWTI"), sum(1 for i in valid_ev if ev_ser[i] == "KXWTIW"), len(train), len(test),
        "yes" if len(valid_ev) >= 10 else "NO", "yes" if sum(1 for i in valid_ev if ev_ser[i] == "KXWTIW") >= 10 else "NO"))
    out("BASIS: %d distinct closes, mean %+.1f bp, sd %.1f bp" % (len(obs), np.mean([o["b"] for o in obs]) * 1e4, np.std([o["b"] for o in obs], ddof=1) * 1e4))
    lab = {"test": "TEST half (second 10 events by close)", "train": "TRAIN half (first 10 events by close)", "all": "ALL 20 events"}
    for nm in ("test", "train", "all"):
        out("%s, Brier A - B (negative = model better), event-cluster mean [boot CI], t, p_bonf(N=%d):" % (lab[nm], N_REPORTED))
        for h in HORIZONS:
            m = ev_metrics(splits[nm], h)
            sc = {i: event_scores(r) for i, r in m.items()}
            c = cstat([v["bA"] - v["bB"] for v in sc.values()])
            out("  h=%2d  events %2d  rungs %3d  A %.4f  B %.4f  A-B %s [%s, %s]  t %s  p_bonf %s" % (
                h, c.get("n", 0), sum(v["n"] for v in sc.values()), np.mean([v["bA"] for v in sc.values()]), np.mean([v["bB"] for v in sc.values()]),
                fnum(c.get("mean"), "%+.4f"), fnum(c.get("lo"), "%+.4f"), fnum(c.get("hi"), "%+.4f"), fnum(c.get("t")), fnum(c.get("pb"), "%.2f")))
    vc = collections.Counter()
    for nm in ("test", "train", "all"):
        out("%s, entry P&L of A, cents/contract, cluster mean [boot CI], t, p_bonf, clusters, entries, verdict:" % lab[nm])
        for h in HORIZONS:
            for m_ in MARGINS:
                per, ne, nsc, ents = pnl_vals(splits[nm], h, m_)
                c = cstat(list(per.values()))
                vd = verdict(c)
                vc[(nm, vd)] += 1
                out("  h=%2d m=%.0fc  events scored %2d  clusters %2d  entries %3d  mean %s [%s, %s]  t %s  p_bonf %s  %s" % (
                    h, m_ * 100, nsc, c.get("n", 0), ne, fnum(c.get("mean")), fnum(c.get("lo")), fnum(c.get("hi")), fnum(c.get("t")), fnum(c.get("pb"), "%.2f"), vd))
    out("VERDICT COUNTS over the 8 P&L cells per split (prereg bars: candidate needs >= %d clusters; no edge needs >= %d clusters and |t| < %d): %s" % (
        BAR_CLUSTERS, NOEDGE_CLUSTERS, NOEDGE_T, {k[0] + ":" + k[1]: v for k, v in sorted(vc.items())}))
    out("PASS BAR TO BUILD A BOT MET (formal, test half, any horizon): %s" % ("YES" if any_pass else "NO"))


if __name__ == "__main__":
    main()
