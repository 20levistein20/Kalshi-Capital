#!/usr/bin/env python3
"""Pre-registered, re-runnable scorer for the P5 touch families and the touch-vs-terminal package.

Implements PROTOCOL_touch.md (same folder) exactly; if this file and the protocol disagree the protocol wins.
Paper money only. Read-only on data/: it reads frames (engine.panel), outcomes (only with --score), prints, the hourly
perp candle cache and the 30-min perp bars. It writes only files next to itself.

  python3 score_touch.py --dry-run     what exists today (no outcome VALUES read); writes dryrun_touch.md/json
  python3 score_touch.py --score       scores settled events only (unsettled are silently skipped); writes
                                       results_touch.json and results_touch.md
  python3 score_touch.py --score --out DIR   write elsewhere (tests)

No look-ahead: every model input at a frame time t is stamped <= t (see PROTOCOL section 1).
"""
import argparse
import bisect
import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("KC_ROOT") or HERE.parents[2])
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
YEAR_S = 365.0 * 86400.0
HORIZONS = [48, 24, 6, 1]                 # hours before the anchor
STALE_S = 90 * 60                         # skip a (market, horizon) if the frame is older than target by more than this
BRACKET = (0.75, 1.0, 1.25)
HURDLE = 0.06
HURDLES = (0.04, 0.06, 0.08)
ASK_LO, ASK_HI = 0.03, 0.97
MON_S = 60.0
SHIFT = 0.5826
MIN_PTS = 100
WIN_D = 14
EARLY_D = 7                               # event settled more than 7 d before its scheduled close => early stratum
STALE_REF_S = 3600
BOOT_N, BOOT_SEED = 10000, 20261231
GAP_MAX_S = 35 * 60

WHEN_SERIES = {"KXWHENWTIHIT": "WTI", "KXWHENGOLDHIT": "GOLD", "KXWHENSILVERHIT": "SILVER", "KXWHENBRENTHIT": "BRENT"}
RACE_SERIES = {"KXWTIHIT": "WTI", "KXGOLDHIT": "GOLD", "KXSILVERHIT": "SILVER", "KXBRENTHIT": "BRENT"}
PERP = {"WTI": "KXWTIFUTURE", "GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP", "BRENT": "KXBRENTFUTURE"}
TERM = {"WTI": ["KXWTIDIRY", "KXWTIW", "KXWTI"], "GOLD": ["KXGOLDDIRY", "KXGOLDW", "KXGOLDD", "KXGOLDMON"],
        "SILVER": ["KXSILVERW", "KXSILVERD", "KXSILVERMON"], "BRENT": ["KXBRENTW", "KXBRENTD", "KXBRENTMON"]}
TERM_SERIES = {s: u for u, ss in TERM.items() for s in ss}
PKG_WINDOW_S = 24 * 3600


# ------------------------------------------------------------------------------------------------- maths
def N(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def shift_c(sigma, mon_s=MON_S):
    return SHIFT * sigma * math.sqrt(mon_s / YEAR_S)


def p_touch_when(S, B, T, sigma, up=True):
    """P(a one-minute close at or beyond B before T), martingale lognormal; WhenTouch.p_touch for up, mirrored for down."""
    if S <= 0 or B <= 0 or T <= 0 or sigma <= 0:
        return None
    c = shift_c(sigma)
    s = sigma * math.sqrt(T)
    h = 0.5 * s * s
    if up:
        if B <= S:
            return None
        Be = B * math.exp(c)
        b = math.log(Be / S)
        return max(0.0, min(1.0, N((h - b) / s) * (S / Be) + N(-(b + h) / s)))
    if B >= S:
        return None
    Be = B * math.exp(-c)
    a = math.log(S / Be)
    return max(0.0, min(1.0, N((-a + h) / s) + (S / Be) * N((-a - h) / s)))


def exit_up(x, w, tau, nu):
    """TouchRaceM1.exit_up: P(BM with drift nu started at x in (0,w) exits at w before tau)."""
    if tau <= 0:
        return 0.0
    if nu == 0.0:
        tot, pref = x / w, 1.0
    else:
        tot = math.expm1(-2.0 * nu * x) / math.expm1(-2.0 * nu * w)
        pref = math.exp(nu * (w - x))
    c = 0.5 * nu * nu
    for n in range(1, 400):
        lam = 0.5 * n * n * math.pi ** 2 / (w * w) + c
        term = pref * ((-1) ** n) * (n * math.pi / (w * w)) * math.sin(n * math.pi * x / w) * math.exp(-lam * tau) / lam
        tot += term
        if abs(term) < 1e-7 and n > 3:
            break
    return min(1.0, max(0.0, tot))


def p_race(S, A, Bb, T, sigma):
    """P(A first), price-martingale ruin with deadline, both barriers shifted outward for one-minute monitoring."""
    if T <= 0 or sigma <= 0 or S <= 0:
        return None
    c = shift_c(sigma)
    L, U = min(A, Bb) * math.exp(-c), max(A, Bb) * math.exp(c)
    if not (L < S < U):
        return None
    w = math.log(U / L)
    x = math.log(S / L)
    tau = sigma * sigma * T
    up = exit_up(x, w, tau, -0.5)
    dn = exit_up(w - x, w, tau, 0.5)
    return up if A >= Bb else dn


def fee100(p):
    """Taker fee per contract averaged over a 100-lot: ceil_to_cent(0.07*100*p*(1-p))/100 (engine/fees.py rule)."""
    raw = 0.07 * 100 * max(0.0, p * (1 - p))
    return (math.ceil(raw * 100 - 1e-9) / 100.0) / 100.0 if raw > 0 else 0.0


def fee1(p, qty=1):
    raw = 0.07 * qty * max(0.0, p * (1 - p))
    return math.ceil(raw * 100 - 1e-9) / 100.0 if raw > 0 else 0.0


def iso(t):
    return time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(t)) if t is not None else "-"


# ------------------------------------------------------------------------------------------------- parsing
NUM = r"\d+(?:P\d+)?"
RACE_RE = re.compile(r"^(%s)V(%s)$" % (NUM, NUM))


def _num(s):
    try:
        v = float(str(s).upper().replace("P", ".", 1))
        return v if v > 0 else None
    except ValueError:
        return None


def parse_when(mid, event, series):
    """Barrier = segment 2 of the id split on ':' and '-' ('K', series, barrier, window, deadline); must agree with event."""
    a = str(mid or "").replace(":", "-").split("-")
    e = str(event or mid or "").replace(":", "-").split("-")
    if len(a) < 4 or a[1] != series or len(e) < 3 or e[1] != series or a[2] != e[2]:
        return None
    return _num(a[2])


def parse_race(mid, series):
    segs = str(mid or "").replace(":", "-").split("-")
    if len(segs) < 4 or segs[1] != series:
        return None
    for s in segs[2:]:
        g = RACE_RE.match(s.upper())
        if g:
            a, b = _num(g.group(1)), _num(g.group(2))
            if a and b:
                return a, b
    return None


def when_direction(title):
    t = (title or "").lower()
    if "at most" in t or "fall to" in t or "drop to" in t or "below" in t:
        return False
    return True


# ------------------------------------------------------------------------------------------------- perp history
class Perp:
    """Hourly candles (stamp = period END, price/cs), frozen candles dropped, plus 30-min bars ending on the hour after the
    last cached candle. Everything is queried with a time t and only uses stamps <= t."""

    def __init__(self, tk, cs, candles, bars):
        self.tk, self.cs = tk, cs
        ck = [r for r in candles]
        self.last_candle = ck[-1][0] if ck else 0.0
        pts, hi_t, hi_v, lo_v = [], [], [], []
        prev = None
        for ts, o, h, l, c, v in ck:
            if not (prev is not None and o == h == l == c == prev):
                pts.append((ts, c / cs))
                hi_t.append(ts)
                hi_v.append(h / cs)
                lo_v.append(l / cs)
            prev = c
        self.n_frozen = len(ck) - len(pts)
        self.cand_t, self.cand_hi, self.cand_lo = hi_t, hi_v, lo_v
        # bars after the last cached candle: price points (open, not frozen, end on the hour) and refs for the seen flag
        self.bar_t, self.bar_ref = [], []
        pv = None
        for ts, mid, ref, spr, op in bars or []:
            end = ts + 1800
            stale = pv is not None and (mid, ref, spr) == pv
            pv = (mid, ref, spr)
            if end <= self.last_candle:
                continue
            if ref:
                self.bar_t.append(end)
                self.bar_ref.append(ref / cs)
            if op == 1 and not stale and end % 3600 == 0 and mid:
                pts.append((end, mid / cs))
        pts.sort()
        self.t = np.array([p[0] for p in pts], float)
        self.px = np.array([p[1] for p in pts], float)
        self._cache = {}

    def vol(self, t):
        """-> (sigma, npts, sigma_trading_only, last_point_age_h) over kept points with stamp in (t-14d, t]."""
        key = round(t)
        if key in self._cache:
            return self._cache[key]
        j = int(np.searchsorted(self.t, t, side="right"))
        i = int(np.searchsorted(self.t, t - WIN_D * 86400, side="right"))
        n = j - i
        out = (None, n, None, None)
        if n >= MIN_PTS:
            tt, pp = self.t[i:j], self.px[i:j]
            dt = np.diff(tt)
            r = np.diff(np.log(pp))
            m = dt > 0
            sig = math.sqrt(float(np.sum(r[m] ** 2) / np.sum(dt[m]) * YEAR_S))
            mt = m & (dt <= 5400)
            sth = math.sqrt(float(np.sum(r[mt] ** 2) / np.sum(dt[mt]) * YEAR_S)) if mt.any() else None
            out = (sig, n, sth, (t - tt[-1]) / 3600.0)
        self._cache[key] = out
        return out

    def extremes(self, t0, t1, frames_ref=()):
        """(max high, min low, src) since t0 (candle END > t0) up to t1, from candles, then bars after the last candle, then
        recorded frame refs (ts in (t0, t1]); the later sources are spot samples and can miss wicks."""
        hi, lo, src = -math.inf, math.inf, "candle"
        a = bisect.bisect_right(self.cand_t, t0)
        b = bisect.bisect_right(self.cand_t, t1)
        for k in range(a, b):
            hi, lo = max(hi, self.cand_hi[k]), min(lo, self.cand_lo[k])
        sp = []
        a = bisect.bisect_right(self.bar_t, t0)
        b = bisect.bisect_right(self.bar_t, t1)
        sp += self.bar_ref[a:b]
        sp += [v for ts, v in frames_ref if t0 < ts <= t1]
        if sp:
            hi, lo = max(hi, max(sp)), min(lo, min(sp))
            if t1 > self.last_candle:
                src = "candle+spot"
        return hi, lo, src


# ------------------------------------------------------------------------------------------------- data load
class World:
    def __init__(self, data=DATA):
        self.data = Path(data)
        want = set(WHEN_SERIES) | set(RACE_SERIES) | set(TERM_SERIES)
        self.frames = []                      # [{'ts','ok','m':{id: row},'p':{tk: dict}}]
        for f in panel.frames(self.data):
            ms = {m["id"]: m for m in f.get("markets", []) if m.get("series") in want}
            ps = {}
            for k, p in (f.get("perps") or {}).items():
                tk = p.get("ticker") or k.split(":", 1)[-1]
                if tk in PERP.values():
                    ps[tk] = {x: p.get(x) for x in ("ref", "cs", "open", "ref_ts", "mark")}
            self.frames.append({"ts": f["ts"], "ok": bool(f.get("ok")), "m": ms, "p": ps})
        self.frames.sort(key=lambda x: x["ts"])
        self.fts = [f["ts"] for f in self.frames]
        self.last_ts = self.fts[-1] if self.fts else 0.0
        cs = {}
        for f in self.frames:
            for tk, p in f["p"].items():
                if p.get("cs"):
                    cs[tk] = p["cs"]
        try:
            cj = json.load(open(self.data / "cache" / "perp_candles.json")).get("candles", {})
        except (OSError, ValueError):
            cj = {}
        try:
            bj = json.load(open(self.data / "meta" / "perp_bars.json"))
        except (OSError, ValueError):
            bj = {}
        self.perps = {u: Perp(tk, cs[tk], cj.get(tk, []), bj.get(tk, [])) for u, tk in PERP.items() if tk in cs and cj.get(tk)}
        # frame refs for the seen flag (spot samples), per underlying
        self.fref = {u: [(f["ts"], f["p"][tk]["ref"] / cs[tk]) for f in self.frames
                         if f["ok"] and tk in f["p"] and f["p"][tk].get("ref")] for u, tk in PERP.items() if tk in cs}
        # static info and per-market frame index
        self.info, self.index = {}, {}
        for i, f in enumerate(self.frames):
            for mid, r in f["m"].items():
                self.index.setdefault(mid, []).append(i)
                if mid not in self.info:
                    self.info[mid] = self._static(mid, r)
                else:
                    if r.get("close"):
                        self.info[mid]["close"] = r["close"]
        self.info = {k: v for k, v in self.info.items() if v is not None}

    @staticmethod
    def _static(mid, r):
        s = r.get("series")
        d = {"id": mid, "series": s, "event": r.get("event") or mid, "close": r.get("close"), "open": r.get("open"),
             "title": r.get("title"), "strike": r.get("strike")}
        if s in WHEN_SERIES:
            d.update(kind="when", und=WHEN_SERIES[s], B=parse_when(mid, r.get("event"), s), up=when_direction(r.get("title")))
        elif s in RACE_SERIES:
            d.update(kind="race", und=RACE_SERIES[s], AB=parse_race(mid, s))
        elif s in TERM_SERIES:
            st = r.get("strike") or {}
            d.update(kind="term", und=TERM_SERIES[s], K=st.get("floor") if st.get("type") == "greater" else None)
        else:
            return None
        return d

    def frame_at(self, mid, target):
        """Latest ok frame with ts <= target that carries a row for the market -> frame index or None."""
        idx = self.index.get(mid, [])
        k = bisect.bisect_right([self.frames[i]["ts"] for i in idx], target) - 1
        while k >= 0:
            if self.frames[idx[k]]["ok"]:
                return idx[k]
            k -= 1
        return None


# ------------------------------------------------------------------------------------------------- rows
def price_of(r):
    yb, ya = r.get("yb"), r.get("ya")
    if yb is not None and ya is not None:
        return 0.5 * (yb + ya), "two"
    if ya is not None:
        return ya, "ask_only"
    if yb is not None:
        return yb, "bid_only"
    return None, None


def model_values(inf, S, T, sigma):
    """-> ([P at 0.75, 1.0, 1.25 sigma], reason)."""
    out = []
    for k in BRACKET:
        v = sigma * k
        if inf["kind"] == "when":
            if inf.get("B") is None:
                return None, "parse"
            p = p_touch_when(S, inf["B"], T, v, inf.get("up", True))
        else:
            if inf.get("AB") is None:
                return None, "parse"
            p = p_race(S, inf["AB"][0], inf["AB"][1], T, v)
        if p is None:
            return None, "beyond"
        out.append(p)
    return out, None


ANCHOR_HOOK = None   # selftest only: callable(mid) -> (anchor, class); None in every real run


def anchors(world, mid, outcomes):
    """-> (anchor ts, class) with class in close | early. `outcomes` may be None (dry-run: only ts of known settles is used)."""
    if ANCHOR_HOOK is not None:
        return ANCHOR_HOOK(mid)
    inf = world.info[mid]
    close = inf["close"]
    o = (outcomes or {}).get(mid)
    if o is not None and o[1] is not None and close and o[1] < close - EARLY_D * 86400:
        return o[1], "early"
    return close, "close"


def seen_flag(world, inf, t, S=None):
    """-> (seen, src, near_pct): has the perp's own hourly high (low for a down barrier) crossed the barrier since the
    contract's open, using only stamps <= t (PROTOCOL 5.1)."""
    perp = world.perps.get(inf["und"])
    if perp is None:
        return False, None, None
    hi, lo, src = perp.extremes(inf.get("open") or 0.0, t, world.fref.get(inf["und"], ()))
    seen, near = False, None
    if inf["kind"] == "when" and inf.get("B"):
        B = inf["B"]
        seen = (hi >= B) if inf.get("up", True) else (lo <= B)
        near = abs(math.log(B / S)) * 100.0 if S else None
    elif inf["kind"] == "race" and inf.get("AB"):
        L, U = min(inf["AB"]), max(inf["AB"])
        seen = hi >= U or lo <= L
        near = min(abs(math.log(U / S)), abs(math.log(S / L))) * 100.0 if S else None
    return bool(seen), src, near


def make_row(world, mid, h, anchor, cls, outcomes_y=None):
    """One (market, horizon) row or a dict with skip reason."""
    inf = world.info[mid]
    target = anchor - h * 3600.0
    fi = world.frame_at(mid, target)
    base = {"id": mid, "event": inf["event"], "series": inf["series"], "und": inf["und"], "kind": inf["kind"],
            "h": h, "anchor": anchor, "anchor_class": cls, "target": target}
    if fi is None:
        base["skip"] = "future" if target > world.last_ts else "no_frame"
        return base
    fr = world.frames[fi]
    stale = target - fr["ts"]
    if target > world.last_ts:
        base["skip"] = "future"
        return base
    if stale > STALE_S:
        base["skip"] = "stale_frame"
        base["frame_ts"] = fr["ts"]
        return base
    r = fr["m"][mid]
    t = fr["ts"]
    price, sided = price_of(r)
    pk = PERP[inf["und"]]
    pp = fr["p"].get(pk) or {}
    perp = world.perps.get(inf["und"])
    row = dict(base, frame_ts=t, stale_min=round(stale / 60.0, 1), close=inf["close"], yb=r.get("yb"), ya=r.get("ya"),
               ybs=r.get("ybs"), yas=r.get("yas"), price=price, sided=sided, T_days=None, S=None, sigma=None, n_pts=None,
               sigma_trading=None, vol_lag_h=None, P_lo=None, P_c=None, P_hi=None, ref_age_s=None, perp_open=pp.get("open"),
               seen=False, seen_src=None, stale_ref=False, ref_age_unknown=False, near_pct=None, no_model=None)
    ref, cs = pp.get("ref"), pp.get("cs")
    if not ref or not cs or perp is None:
        row["no_model"] = "no_perp"
    else:
        S = ref / cs
        row["S"] = S
        rts = pp.get("ref_ts")
        if rts:
            row["ref_age_s"] = max(0.0, t - rts)
            row["stale_ref"] = bool(pp.get("open") == 1 and row["ref_age_s"] > STALE_REF_S)
        else:
            row["ref_age_unknown"] = True
        T = (inf["close"] - t) / YEAR_S if inf["close"] else 0.0
        row["T_days"] = T * 365.0
        sig, n, sth, lag = perp.vol(t)
        row.update(sigma=sig, n_pts=n, sigma_trading=sth, vol_lag_h=lag)
        # seen flag: perp's own hourly high/low since the contract's open, stamps <= t
        row["seen"], row["seen_src"], row["near_pct"] = seen_flag(world, inf, t, S)
        if sig is None:
            row["no_model"] = "no_vol"
        elif T <= 0:
            row["no_model"] = "T"
        else:
            vals, why = model_values(inf, S, T, sig)
            if vals is None:
                row["no_model"] = why
            else:
                row.update(P_lo=min(vals), P_c=vals[1], P_hi=max(vals))
    if price is None:
        row["skip"] = "no_price"
    # edges (bracket worst case), information at the ask
    row.update(edge_y=None, edge_n=None, edge_yc=None, edge_nc=None, cost_y=None, cost_n=None, fee_y=None, fee_n=None)
    if row["P_lo"] is not None:
        ya, yb = r.get("ya"), r.get("yb")
        if ya is not None and ASK_LO <= ya <= ASK_HI:
            row["fee_y"] = fee100(ya)
            row["cost_y"] = ya + row["fee_y"]
            row["edge_y"] = row["P_lo"] - row["cost_y"]
            row["edge_yc"] = row["P_c"] - row["cost_y"]
        if yb is not None and ASK_LO <= 1 - yb <= ASK_HI:
            na = 1 - yb
            row["fee_n"] = fee100(na)
            row["cost_n"] = na + row["fee_n"]
            row["edge_n"] = (1 - row["P_hi"]) - row["cost_n"]
            row["edge_nc"] = (1 - row["P_c"]) - row["cost_n"]
    # stratum
    if cls == "early":
        row["stratum"] = "early"
    elif row["seen"]:
        row["stratum"] = "seen"
    elif row["stale_ref"]:
        row["stratum"] = "stale_ref"
    elif row["no_model"]:
        row["stratum"] = "no_model"
    else:
        row["stratum"] = "headline"
    row["perp_closed"] = pp.get("open") == 0
    return row


def build_rows(world, outcomes):
    """All (market, horizon) rows of WHEN and RACE markets; outcomes may be {} (dry-run)."""
    rows = []
    for mid, inf in world.info.items():
        if inf["kind"] not in ("when", "race") or not inf.get("close"):
            continue
        anchor, cls = anchors(world, mid, outcomes)
        for h in HORIZONS:
            rows.append(make_row(world, mid, h, anchor, cls))
    return rows


def attach_outcomes(rows, outcomes):
    n_unsettled = 0
    for r in rows:
        o = outcomes.get(r["id"])
        r["y"] = None if o is None else float(o[0])
        r["settle_ts"] = None if o is None else o[1]
    return rows


# ------------------------------------------------------------------------------------------------- stats
def boot_ci(vals, seed=BOOT_SEED, n=BOOT_N):
    v = np.asarray(vals, float)
    if len(v) < 2:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), size=(n, len(v)))
    m = v[idx].mean(axis=1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def usable(rows):
    return [r for r in rows if r.get("y") is not None and r.get("price") is not None and r.get("P_c") is not None
            and "skip" not in r]


def cluster_scores(rows):
    """Per cluster: mean over horizons of the row-mean within the horizon. -> {cluster: dict}"""
    byc = {}
    for r in rows:
        byc.setdefault(r["event"], {}).setdefault(r["h"], []).append(r)
    out = {}
    for c, hs in byc.items():
        bm, bk, dm, dk, gap, ymean = [], [], [], [], [], []
        for h, rr in hs.items():
            bm.append(np.mean([(r["P_c"] - r["y"]) ** 2 for r in rr]))
            bk.append(np.mean([(r["price"] - r["y"]) ** 2 for r in rr]))
            dm.append(np.mean([r["P_c"] - r["y"] for r in rr]))
            dk.append(np.mean([r["price"] - r["y"] for r in rr]))
            gap.append(np.mean([r["P_c"] - r["price"] for r in rr]))
            ymean.append(np.mean([r["y"] for r in rr]))
        out[c] = {"cluster": c, "n_rows": sum(len(v) for v in hs.values()), "horizons": sorted(hs), "brier_model": float(np.mean(bm)),
                  "brier_market": float(np.mean(bk)), "d": float(np.mean(bm) - np.mean(bk)), "bias_model": float(np.mean(dm)),
                  "bias_market": float(np.mean(dk)), "gap": float(np.mean(gap)), "y": float(np.mean(ymean)),
                  "und": rr[0]["und"], "kind": rr[0]["kind"]}
    return out


def summarize(rows):
    """Cluster-weighted Brier / bias summary for usable rows."""
    rows = usable(rows)
    cs = cluster_scores(rows)
    if not cs:
        return {"n_clusters": 0, "n_rows": 0}
    d = [v["d"] for v in cs.values()]
    out = {"n_clusters": len(cs), "n_rows": len(rows), "brier_model": float(np.mean([v["brier_model"] for v in cs.values()])),
           "brier_market": float(np.mean([v["brier_market"] for v in cs.values()])), "d_mean": float(np.mean(d)),
           "d_ci95": boot_ci(d), "n_beats": int(sum(1 for x in d if x < 0)),
           "bias_model": float(np.mean([v["bias_model"] for v in cs.values()])),
           "bias_market": float(np.mean([v["bias_market"] for v in cs.values()])),
           "gap_mean": float(np.mean([v["gap"] for v in cs.values()])), "clusters": cs}
    return out


def clearing(rows, hurdle=HURDLE, centre=False):
    """Clearing taker buys among rows with outcomes. -> list of dicts with side, ask, fee, cost, net."""
    out = []
    for r in rows:
        if r.get("y") is None or "skip" in r or r.get("P_lo") is None:
            continue
        ey = r["edge_yc"] if centre else r["edge_y"]
        en = r["edge_nc"] if centre else r["edge_n"]
        for side, e in (("Y", ey), ("N", en)):
            if e is not None and e >= hurdle - 1e-9:
                ask = r["ya"] if side == "Y" else 1 - r["yb"]
                fee = r["fee_y"] if side == "Y" else r["fee_n"]
                cost = ask + fee
                pay = r["y"] if side == "Y" else 1 - r["y"]
                out.append({"id": r["id"], "event": r["event"], "h": r["h"], "side": side, "ask": ask, "fee": fee,
                            "cost": cost, "edge": e, "y": r["y"], "net": pay - cost, "frame_ts": r["frame_ts"]})
    return out


def clearing_summary(cl):
    if not cl:
        return {"n_rows": 0, "n_clusters": 0}
    byc = {}
    for c in cl:
        byc.setdefault(c["event"], []).append(c["net"])
    cm = [float(np.mean(v)) for v in byc.values()]
    return {"n_rows": len(cl), "n_clusters": len(byc), "mean_net_cluster": float(np.mean(cm)),
            "mean_net_row": float(np.mean([c["net"] for c in cl])), "total_net": float(sum(c["net"] for c in cl)),
            "ci95": boot_ci(cm), "mean_ask": float(np.mean([c["ask"] for c in cl])),
            "mean_fee": float(np.mean([c["fee"] for c in cl])), "n_yes": sum(1 for c in cl if c["side"] == "Y"),
            "n_no": sum(1 for c in cl if c["side"] == "N")}


def per_horizon(rows):
    out = {}
    for h in HORIZONS:
        rr = [r for r in rows if r["h"] == h]
        s = summarize(rr)
        s.pop("clusters", None)
        out[h] = s
    return out


# ------------------------------------------------------------------------------------------------- feed gap
def feed_gaps(world, before=None):
    """Settlement print minus the perp's hourly candle close nearest the print's observation time (PROTOCOL 10)."""
    prints = panel.prints(world.data)
    cj = json.load(open(world.data / "cache" / "perp_candles.json")).get("candles", {})
    series = {}
    for und, tk in PERP.items():
        c = cj.get(tk) or []
        cs = world.perps[und].cs if und in world.perps else None
        if not c or not cs:
            continue
        ends, closes, frozen = [], [], []
        prev = None
        for ts, o, h, l, cl, v in c:
            fz = prev is not None and o == h == l == cl == prev
            ends.append(ts)
            closes.append(cl / cs)
            frozen.append(fz)
            prev = cl
        series[und] = (np.array(ends), np.array(closes), np.array(frozen))
    out = []
    for ev, p in prints.items():
        s = p.get("series")
        und = TERM_SERIES.get(s)
        if not und or und not in series or p.get("v") is None or not p.get("close"):
            continue
        if before is not None and p["close"] >= before:
            continue
        ends, closes, frozen = series[und]
        t = float(p["close"])
        k = int(np.argmin(np.abs(ends - t)))
        if abs(ends[k] - t) > GAP_MAX_S or frozen[k]:
            continue
        px = float(closes[k])
        row = {"event": ev, "series": s, "und": und, "close": t, "print": float(p["v"]), "perp": px, "dt_s": float(ends[k] - t),
               "gap": float(p["v"]) - px, "gap_bp": (float(p["v"]) - px) / px * 1e4}
        # interpolated variant (diagnostic)
        j = int(np.searchsorted(ends, t))
        if 0 < j < len(ends) and ends[j] - ends[j - 1] == 3600 and not frozen[j] and not frozen[j - 1] and ends[j - 1] <= t <= ends[j]:
            w = (t - ends[j - 1]) / 3600.0
            pi = float(closes[j - 1] * (1 - w) + closes[j] * w)
            row["gap_interp"] = float(p["v"]) - pi
            row["gap_interp_bp"] = row["gap_interp"] / pi * 1e4
        out.append(row)
    return out


def gap_stats(gaps, key="gap"):
    v = [g[key] for g in gaps if g.get(key) is not None]
    if not v:
        return {"n": 0}
    a = np.array(v)
    return {"n": len(a), "mean": float(a.mean()), "sd": float(a.std(ddof=1)) if len(a) > 1 else None, "min": float(a.min()),
            "max": float(a.max())}


# ------------------------------------------------------------------------------------------------- packages
def find_pairs(world):
    """(WHEN id, terminal id) with same underlying, strike floor == barrier, C_w-24h <= C_t <= C_w. Also the excluded ones."""
    pairs, excluded = [], []
    for wid, w in world.info.items():
        if w["kind"] != "when" or not w.get("B") or not w.get("close"):
            continue
        for tid, t in world.info.items():
            if t["kind"] != "term" or t["und"] != w["und"] or t.get("K") is None or not t.get("close"):
                continue
            if abs(t["K"] - w["B"]) > 1e-9:
                continue
            if w["close"] - PKG_WINDOW_S <= t["close"] <= w["close"]:
                pairs.append((wid, tid))
            elif t["series"] in ("KXWTIDIRY", "KXGOLDDIRY") and t["close"] < w["close"]:
                excluded.append((wid, tid))
    return pairs, excluded


def pair_frames(world, wid, tid):
    """Every frame carrying both rows: [(frame idx)]."""
    a = set(world.index.get(wid, []))
    return [i for i in world.index.get(tid, []) if i in a and world.frames[i]["ok"]]


def package_row(world, wid, tid, h, outcomes):
    w, t = world.info[wid], world.info[tid]
    anchor = ANCHOR_HOOK(tid)[0] if ANCHOR_HOOK is not None else t["close"]
    target = anchor - h * 3600.0
    base = {"wid": wid, "tid": tid, "event": w["event"], "und": w["und"], "h": h, "anchor": anchor, "target": target,
            "barrier": w["B"], "touch_close": w["close"]}
    if target > world.last_ts:
        base["skip"] = "future"
        return base
    ok = [i for i in pair_frames(world, wid, tid) if world.frames[i]["ts"] <= target]
    if not ok:
        base["skip"] = "no_frame"
        return base
    fi = max(ok, key=lambda i: world.frames[i]["ts"])
    fr = world.frames[fi]
    if target - fr["ts"] > STALE_S:
        base["skip"] = "stale_frame"
        return base
    rw, rt = fr["m"][wid], fr["m"][tid]
    ya, ybt = rw.get("ya"), rt.get("yb")
    base.update(frame_ts=fr["ts"], ya_w=ya, yb_w=rw.get("yb"), ya_t=rt.get("ya"), yb_t=ybt, yas_w=rw.get("yas"), ybs_t=rt.get("ybs"))
    base["two_sided"] = all(x is not None for x in (rw.get("ya"), rw.get("yb"), rt.get("ya"), rt.get("yb")))
    if ya is None or ybt is None:
        base["skip"] = "no_cost"
        return base
    na = 1 - ybt
    gross = round(ya + na, 6)
    base.update(na_t=na, gross=gross, fee100=fee100(ya) + fee100(na), fee1=fee1(ya) + fee1(na))
    base["cost"] = round(gross + base["fee100"], 6)
    base["cost1"] = round(gross + base["fee1"], 6)
    # touch-leg flags at the frame time
    base["seen"] = seen_flag(world, w, fr["ts"])[0]
    ow, ot = (outcomes or {}).get(wid), (outcomes or {}).get(tid)
    if ow is not None and ot is not None:
        base["y_w"], base["y_t"] = float(ow[0]), float(ot[0])
        base["payout"] = base["y_w"] + (1 - base["y_t"])
        base["net"] = base["payout"] - base["cost"]
        base["net1"] = base["payout"] - base["cost1"]
    return base


def package_mc(S, B, T_term, T_touch, sigma, M0, gaps, offset=0.0, n=100000, seed=7):
    """Illustrative MC: perp path from S (running max M0 already seen), terminal print = perp(C_t) + gap (bootstrapped from
    `gaps`, $), touch source = perp - offset. Package pays [touch] + [print <= B]. -> dict(P_zero, mean_payoff)."""
    rng = np.random.default_rng(seed)
    steps = max(8, int(T_touch * 365 * 24 * 4))
    dt = T_touch / steps
    k_term = max(1, min(steps, int(round(T_term / dt))))
    x = np.zeros(n)
    runmax = np.full(n, math.log(max(M0, S * 1e-9) / S))
    mu = -0.5 * sigma * sigma * dt
    sg = sigma * math.sqrt(dt)
    term_x = None
    lb = math.log((B + offset) / S)
    c = shift_c(sigma)
    for k in range(1, steps + 1):
        x2 = x + mu + sg * rng.standard_normal(n)
        # Brownian bridge sup between x and x2 (continuous), barrier lifted by the one-minute shift
        u = rng.random(n)
        bridge = 0.5 * (x + x2 + np.sqrt((x2 - x) ** 2 - 2 * sg * sg * np.log(np.maximum(u, 1e-300))))
        runmax = np.maximum(runmax, np.maximum(bridge, x2))
        x = x2
        if k == k_term:
            term_x = x.copy()
    hit = runmax >= lb + c
    gp = np.asarray(gaps, float)
    g = rng.choice(gp, size=n) if len(gp) else np.zeros(n)
    prt = S * np.exp(term_x) + g
    pay = hit.astype(float) + (prt <= B).astype(float)
    return {"P_zero": float(np.mean(pay == 0)), "mean_payoff": float(pay.mean()), "n": n}


# ------------------------------------------------------------------------------------------------- dry run
def dry_run(world, outcomes_keys):
    now = world.last_ts
    rows = build_rows(world, {k: [None, v] for k, v in outcomes_keys.items()})
    ev = {}
    for r in rows:
        ev.setdefault((r["series"], r["event"]), []).append(r)
    inv = []
    for (series, event), rr in sorted(ev.items()):
        mids = sorted({r["id"] for r in rr})
        closes = sorted({world.info[m]["close"] for m in mids})
        fr_idx = sorted({i for m in mids for i in world.index.get(m, [])})
        two = sum(1 for i in fr_idx if any(world.frames[i]["m"].get(m, {}).get("yb") is not None and world.frames[i]["m"].get(m, {}).get("ya") is not None for m in mids))
        hs = {}
        for h in HORIZONS:
            x = [r for r in rr if r["h"] == h]
            c = {"have": 0, "future": 0, "missing": 0}
            for r in x:
                if "skip" in r and r["skip"] == "future":
                    c["future"] += 1
                elif "skip" in r and r["skip"] in ("no_frame", "stale_frame"):
                    c["missing"] += 1
                else:
                    c["have"] += 1
            hs[h] = c
        # latest-frame preview
        prev = []
        last_rows = []
        for m in mids:
            if world.index.get(m):
                li = world.index[m][-1]
                lt = world.frames[li]["ts"]
                last_rows.append((m, li))
        for m, li in last_rows:
            fr = world.frames[li]
            r = make_row(world, m, 0, fr["ts"], "close")
            r["target"] = fr["ts"]
            prev.append(r)
        seen_ever = any(r.get("seen") for r in rows if r["event"] == event and "skip" not in r)
        inv.append({"series": series, "event": event, "und": world.info[mids[0]]["und"], "kind": world.info[mids[0]]["kind"],
                    "rungs": len(mids), "closes": [iso(c) for c in closes], "first_frame": iso(world.frames[fr_idx[0]]["ts"]) if fr_idx else "-",
                    "last_frame": iso(world.frames[fr_idx[-1]]["ts"]) if fr_idx else "-", "frames": len(fr_idx), "two_sided_frames": two,
                    "settled": any(m in outcomes_keys for m in mids), "horizons": hs,
                    "targets": {h: iso(min(closes) - h * 3600) for h in HORIZONS},
                    "preview": [{"id": p["id"], "close": iso(p["close"]), "S": p.get("S"), "sigma": p.get("sigma"), "T_days": p.get("T_days"),
                                 "P_lo": p.get("P_lo"), "P_c": p.get("P_c"), "P_hi": p.get("P_hi"), "price": p.get("price"), "sided": p.get("sided"),
                                 "seen": p.get("seen"), "stale_ref": p.get("stale_ref"), "ref_age_h": None if p.get("ref_age_s") is None else p["ref_age_s"] / 3600,
                                 "perp_open": p.get("perp_open"), "stratum": p.get("stratum"), "no_model": p.get("no_model"),
                                 "edge_y": p.get("edge_y"), "edge_n": p.get("edge_n"), "near_pct": p.get("near_pct")} for p in prev],
                    "seen_ever_at_horizons": bool(seen_ever)})
    pairs, excluded = find_pairs(world)
    pk = []
    for wid, tid in pairs:
        fis = pair_frames(world, wid, tid)
        gross, two, lt1, nlt1, both_q = [], 0, 0, 0, 0
        for i in fis:
            fr = world.frames[i]
            rw, rt = fr["m"][wid], fr["m"][tid]
            if rw.get("ya") is None or rt.get("yb") is None:
                continue
            both_q += 1
            g = round(rw["ya"] + 1 - rt["yb"], 6)
            gross.append(g)
            c = round(g + fee100(rw["ya"]) + fee100(1 - rt["yb"]), 6)
            lt1 += g < 1
            nlt1 += c < 1
            two += all(x is not None for x in (rw.get("ya"), rw.get("yb"), rt.get("ya"), rt.get("yb")))
        last = None
        if gross:
            li = [i for i in fis if world.frames[i]["m"][wid].get("ya") is not None and world.frames[i]["m"][tid].get("yb") is not None][-1]
            last = (iso(world.frames[li]["ts"]), gross[-1])
        pk.append({"wid": wid, "tid": tid, "pair_frames": len(fis), "costed_frames": both_q, "both_two_sided_frames": two, "gross_lt_1": int(lt1),
                   "net_cost_lt_1": int(nlt1), "gross_min": min(gross) if gross else None, "gross_median": float(np.median(gross)) if gross else None,
                   "gross_last": last, "touch_close": iso(world.info[wid]["close"]), "term_close": iso(world.info[tid]["close"])})
    excl = [{"wid": a, "tid": b} for a, b in excluded]
    rungs = []
    for mid, inf in sorted(world.info.items()):
        if inf["kind"] not in ("when", "race"):
            continue
        c = {"two": 0, "ask_only": 0, "bid_only": 0, "none": 0}
        for i in world.index.get(mid, []):
            c[price_of(world.frames[i]["m"][mid])[1] or "none"] += 1
        rungs.append({"id": mid, "series": inf["series"], "close": iso(inf["close"]), "frames": len(world.index.get(mid, [])), **c,
                      "settled": mid in outcomes_keys})
    return {"as_of": iso(now), "rungs": rungs, "frames": len(world.frames), "first_frame": iso(world.frames[0]["ts"]), "events": inv, "pairs": pk,
            "excluded_pairs": excl}


def md_dry(d):
    L = ["# Dry run: touch families and package (generated by `score_touch.py --dry-run`)", "",
         "As of the last frame %s (%d frames). No outcome VALUES read; `settled` only says an outcome exists (its settle time classifies the early stratum). "
         "Horizon cells are `have/future/missing` counts of rungs; `future` = target time after the last frame, `missing` = target in the past with no frame within 90 min." % (d["as_of"], d["frames"]), ""]
    L += ["## Events", "", "| series | event | rungs | closes | frames (first .. last) | two-sided frames | settled | T-48h | T-24h | T-6h | T-1h |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in d["events"]:
        hz = " | ".join("%d/%d/%d" % (e["horizons"][h]["have"], e["horizons"][h]["future"], e["horizons"][h]["missing"]) for h in HORIZONS)
        L.append("| %s | %s | %d | %s | %d (%s .. %s) | %d | %s | %s |" % (e["series"], e["event"], e["rungs"], ", ".join(e["closes"]), e["frames"], e["first_frame"], e["last_frame"], e["two_sided_frames"], "yes" if e["settled"] else "no", hz))
    L += ["", "## Rungs: frames by book state", "", "| rung | close | frames | two-sided | ask only | bid only | settled |", "|---|---|---|---|---|---|---|"]
    for r in d["rungs"]:
        L.append("| %s | %s | %d | %d | %d | %d | %s |" % (r["id"], r["close"], r["frames"], r["two"], r["ask_only"], r["bid_only"], "yes" if r["settled"] else "no"))
    L += ["", "## Latest-frame preview (model at the last frame; NOT a horizon row, never scored)", "",
          "| rung | close | S | sigma | T days | P lo / c / hi | price (sided) | seen | ref age h | perp open | stratum | YES edge | NO edge |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    f = lambda x, n=3: "-" if x is None else ("%." + str(n) + "f") % x
    for e in d["events"]:
        for p in e["preview"]:
            L.append("| %s | %s | %s | %s | %s | %s / %s / %s | %s (%s) | %s | %s | %s | %s%s | %s | %s |" % (
                p["id"], p["close"], f(p["S"], 3), f(p["sigma"], 3), f(p["T_days"], 2), f(p["P_lo"]), f(p["P_c"]), f(p["P_hi"]), f(p["price"], 3), p["sided"],
                "SEEN" if p["seen"] else "no", f(p["ref_age_h"], 1), p["perp_open"], p["stratum"], "" if not p["no_model"] else " (" + p["no_model"] + ")", f(p["edge_y"]), f(p["edge_n"])))
    L += ["", "## Package pairs found (WHEN YES + terminal NO, same barrier, terminal close within 24 h before the touch close)", "",
          "| WHEN rung | terminal rung | frames with both rows | frames costed (ya_w and yb_t) | both books two-sided | gross < 1 | net cost < 1 | gross min / median / last | touch close | terminal close |", "|---|---|---|---|---|---|---|---|---|---|"]
    for p in d["pairs"]:
        L.append("| %s | %s | %d | %d | %d | %d | %d | %s / %s / %s | %s | %s |" % (p["wid"][-40:], p["tid"][-30:], p["pair_frames"], p["costed_frames"], p["both_two_sided_frames"], p["gross_lt_1"], p["net_cost_lt_1"],
                                                                               f(p["gross_min"], 2), f(p["gross_median"], 2), (f(p["gross_last"][1], 2) + " @" + p["gross_last"][0]) if p["gross_last"] else "-", p["touch_close"], p["term_close"]))
    if d["excluded_pairs"]:
        L += ["", "Excluded (terminal ladder rung of the same barrier, but the WHEN deadline is more than 24 h later): %d pairs, e.g. %s." % (len(d["excluded_pairs"]), d["excluded_pairs"][0]["wid"][-40:])]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------- score
def fm(x, n=4):
    return "-" if x is None else ("%." + str(n) + "f") % x


def ci(x):
    return "n/a" if not x else "[%.4f, %.4f]" % (x[0], x[1])


def score(world, outcomes):
    rows = attach_outcomes(build_rows(world, outcomes), outcomes)
    settled_rows = [r for r in rows if r.get("y") is not None]
    strata = {}
    for r in settled_rows:
        strata.setdefault(r.get("stratum", "skip") if "skip" not in r else "skipped:" + r["skip"], []).append(r)
    head = strata.get("headline", [])
    res = {"headline": {}, "strata": {}}
    res["headline"]["all"] = summarize(head)
    res["headline"]["two_sided"] = summarize([r for r in head if r["sided"] == "two"])
    res["headline"]["per_horizon"] = per_horizon(head)
    cl = clearing(head)
    res["headline"]["clearing"] = {"h06": clearing_summary(cl), "h04": clearing_summary(clearing(head, 0.04)), "h08": clearing_summary(clearing(head, 0.08)),
                                   "centre_h06": clearing_summary(clearing(head, 0.06, True)), "rows": cl}
    for k in ("seen", "stale_ref", "early", "no_model"):
        rr = strata.get(k, [])
        s = summarize(rr)
        res["strata"][k] = {"n_rows": len(rr), "summary": s, "clearing06": clearing_summary(clearing(rr)), "clearing_rows": clearing(rr)}
    res["skipped"] = {k: len(v) for k, v in strata.items() if k.startswith("skipped")}
    unsettled_events = sorted({r["event"] for r in rows if r.get("y") is None and r["kind"] in ("when", "race")})
    res["n_unsettled_events_skipped"] = len(unsettled_events)
    # decision: touch bot
    hs, ht = res["headline"]["all"], res["headline"]["two_sided"]
    cs = res["headline"]["clearing"]["h06"]
    n_ev = hs.get("n_clusters", 0)
    beats = hs.get("n_beats", 0)
    cond_ev = n_ev >= 6
    cond_brier = cond_ev and beats >= 6 and hs.get("d_mean", 1) < 0 and (ht.get("n_clusters", 0) > 0 and ht.get("d_mean", 1) < 0)
    cond_clear = cs.get("n_rows", 0) > 0 and cs.get("mean_net_cluster", -1) > 0
    verdict = "SEAT FOR REVIEW" if (cond_ev and cond_brier and cond_clear) else ("INSUFFICIENT" if not cond_ev else "NO SEAT")
    res["decision_touch"] = {"independent_events": n_ev, "needed": 6, "events_model_beats_market": beats, "pooled_d_mean": hs.get("d_mean"),
                             "two_sided_d_mean": ht.get("d_mean"), "clearing_rows": cs.get("n_rows", 0), "clearing_mean_net_cluster": cs.get("mean_net_cluster"),
                             "verdict": verdict}
    # packages
    pairs, excluded = find_pairs(world)
    pk_rows = []
    for wid, tid in pairs:
        for h in HORIZONS:
            pk_rows.append(package_row(world, wid, tid, h, outcomes))
    done = [r for r in pk_rows if "net" in r]
    res["package"] = {"pairs": len(pairs), "excluded_pairs": len(excluded), "rows": pk_rows,
                      "n_costed": sum(1 for r in pk_rows if "gross" in r), "n_two_sided": sum(1 for r in pk_rows if r.get("two_sided")),
                      "n_gross_lt_1": sum(1 for r in pk_rows if r.get("gross") is not None and r["gross"] < 1),
                      "n_net_cost_lt_1": sum(1 for r in pk_rows if r.get("cost") is not None and r["cost"] < 1),
                      "n_settled_rows": len(done)}
    if done:
        byc = {}
        for r in done:
            byc.setdefault(r["event"], []).append(r["net"])
        res["package"]["settled_clusters"] = len(byc)
        res["package"]["mean_net_cluster"] = float(np.mean([np.mean(v) for v in byc.values()]))
        res["package"]["mean_gross"] = float(np.mean([r["gross"] for r in done]))
        res["package"]["mean_payout"] = float(np.mean([r["payout"] for r in done]))
        res["package"]["ci95"] = boot_ci([float(np.mean(v)) for v in byc.values()])
    # lock verdict per underlying, using prior settles only
    lock = {}
    for und in sorted({r["und"] for r in pk_rows}):
        tc = min(r["anchor"] for r in pk_rows if r["und"] == und)
        g = feed_gaps(world, before=tc)
        gu = [x for x in g if x["und"] == und]
        st = gap_stats(gu)
        gplus = st.get("max") if st["n"] else None
        ok_n = st["n"] >= 5
        if not ok_n:
            v = "NOT A LOCK: basis measured on %d prior settles (<5)" % st["n"]
        elif gplus is not None and gplus > 0:
            v = "NOT A LOCK: worst measured basis print-perp = +%.2f $ (> 0) can flip the package payout" % gplus
        else:
            v = "LOCK-ELIGIBLE only: print never above perp on %d settles, but the touch-feed (Pyth) basis is unmeasured" % st["n"]
        lock[und] = {"basis": st, "verdict": v, "bp": gap_stats(gu, "gap_bp")}
    res["package"]["lock"] = lock
    res["meta"] = {"protocol_sha256": hashlib.sha256(open(HERE / "PROTOCOL_touch.md", "rb").read()).hexdigest(), "last_frame": iso(world.last_ts),
                   "frames": len(world.frames), "run_utc": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()),
                   "settled_event_clusters": sorted({r["event"] for r in settled_rows}), "rows_total": len(rows), "rows_settled": len(settled_rows)}
    res["rows"] = [r for r in rows if r.get("y") is not None]
    return res


def md_score(res):
    m = res["meta"]
    L = ["# Results: touch families and package (generated by `score_touch.py --score`)", "",
         "Run %s on %d frames, last frame %s. Protocol SHA-256 `%s`. Settled event clusters: %d (%s); unsettled WHEN/RACE events skipped silently: %d. Rows scored (with outcome): %d of %d built." % (
             m["run_utc"], m["frames"], m["last_frame"], m["protocol_sha256"][:16], len(m["settled_event_clusters"]), ", ".join(c[-34:] for c in m["settled_event_clusters"]) or "none",
             res["n_unsettled_events_skipped"], m["rows_settled"], m["rows_total"]), ""]
    d = res["decision_touch"]
    L += ["## Decision lines (rules fixed in PROTOCOL section 9)", "",
          "- Touch bot: **%s**. Independent headline events %d (need 6); events where the model beats the market on Brier %d; pooled mean Brier difference (model - market) %s; two-sided subset %s; clearing rows (>= 6c net) %d, cluster-weighted mean realised net %s per contract." % (
              d["verdict"], d["independent_events"], d["events_model_beats_market"], fm(d["pooled_d_mean"], 5), fm(d["two_sided_d_mean"], 5), d["clearing_rows"], fm(d["clearing_mean_net_cluster"], 4))]
    for und, v in sorted(res["package"].get("lock", {}).items()):
        L.append("- Package lock, %s: **%s**." % (und, v["verdict"]))
    h = res["headline"]
    L += ["", "## Headline (stratum `headline` only: close-anchored, not already-seen, not stale-ref, model defined)", "",
          "| horizon | clusters | rows | Brier model | Brier market | mean diff (model-market) [95% cluster-bootstrap] | clusters model beats | bias model | bias market | model-market gap |", "|---|---|---|---|---|---|---|---|---|---|"]
    def line(lbl, s):
        if not s.get("n_clusters"):
            return "| %s | 0 | 0 | - | - | - | - | - | - | - |" % lbl
        return "| %s | %d | %d | %s | %s | %s %s | %d | %s | %s | %s |" % (lbl, s["n_clusters"], s["n_rows"], fm(s["brier_model"], 5), fm(s["brier_market"], 5), fm(s["d_mean"], 5), ci(s["d_ci95"]), s["n_beats"], fm(s["bias_model"]), fm(s["bias_market"]), fm(s["gap_mean"]))
    for hh in HORIZONS:
        L.append(line("T-%dh" % hh, h["per_horizon"][hh]))
    L.append(line("pooled (cluster rule)", h["all"]))
    L.append(line("pooled, two-sided rows only", h["two_sided"]))
    if h["all"].get("clusters"):
        L += ["", "| cluster | und | kind | outcome mean y | rows | horizons | mean model Brier | mean market Brier | d_c |", "|---|---|---|---|---|---|---|---|---|"]
        for c, v in sorted(h["all"]["clusters"].items()):
            L.append("| %s | %s | %s | %.2f | %d | %s | %s | %s | %s |" % (c[-40:], v["und"], v["kind"], v["y"], v["n_rows"], v["horizons"], fm(v["brier_model"], 5), fm(v["brier_market"], 5), fm(v["d"], 5)))
    L += ["", "## Clearing rows (headline)", "", "| hurdle | rows | clusters | YES / NO | mean ask | mean fee | mean net per contract (rows) | cluster-weighted mean net [95% CI] | total net $ per 1 contract each |", "|---|---|---|---|---|---|---|---|---|"]
    for k, lbl in (("h04", ">= 4c"), ("h06", ">= 6c (registered)"), ("h08", ">= 8c"), ("centre_h06", ">= 6c at centre vol (info)")):
        s = h["clearing"][k]
        if not s["n_rows"]:
            L.append("| %s | 0 | 0 | - | - | - | - | - | - |" % lbl)
        else:
            L.append("| %s | %d | %d | %d / %d | %s | %s | %s | %s %s | %s |" % (lbl, s["n_rows"], s["n_clusters"], s["n_yes"], s["n_no"], fm(s["mean_ask"], 3), fm(s["mean_fee"], 3), fm(s["mean_net_row"]), fm(s["mean_net_cluster"]), ci(s["ci95"]), fm(s["total_net"], 2)))
    if h["clearing"]["rows"]:
        L += ["", "| event | horizon | side | ask | fee | cost | edge (worst of bracket) | y | realised net |", "|---|---|---|---|---|---|---|---|---|"]
        for c in h["clearing"]["rows"]:
            L.append("| %s | T-%dh | %s | %.2f | %.3f | %.3f | %+.3f | %.0f | %+.3f |" % (c["event"][-40:], c["h"], c["side"], c["ask"], c["fee"], c["cost"], c["edge"], c["y"], c["net"]))
    L += ["", "## Reported separately, never in the headline", "", "| stratum | rows with outcome | clusters | Brier model | Brier market | bias model | bias market | clearing >= 6c rows | mean net (rows) |", "|---|---|---|---|---|---|---|---|---|"]
    for k in ("seen", "stale_ref", "early", "no_model"):
        s = res["strata"][k]
        sm = s["summary"]
        cl = s["clearing06"]
        L.append("| %s | %d | %d | %s | %s | %s | %s | %d | %s |" % (k, s["n_rows"], sm.get("n_clusters", 0), fm(sm.get("brier_model"), 5), fm(sm.get("brier_market"), 5), fm(sm.get("bias_model")), fm(sm.get("bias_market")), cl["n_rows"], fm(cl.get("mean_net_row"))))
    if res["skipped"]:
        L += ["", "Rows skipped (settled events, no usable row): " + ", ".join("%s %d" % (k.split(":")[1], v) for k, v in sorted(res["skipped"].items()))]
    p = res["package"]
    L += ["", "## Package: YES(WHEN) + NO(terminal), terminal-close horizons", "",
          "Pairs found %d (excluded for deadline more than 24 h after the terminal close: %d). Rows costed %d, with both books two-sided %d, gross cost < 1: %d, net cost (after fees) < 1: %d, settled rows %d." % (p["pairs"], p["excluded_pairs"], p["n_costed"], p["n_two_sided"], p["n_gross_lt_1"], p["n_net_cost_lt_1"], p["n_settled_rows"])]
    if p["rows"]:
        L += ["", "| WHEN rung | terminal rung | horizon | frame | WHEN ya | term yb | gross cost | fees (100-lot avg) | net cost | payout | net | net at 1-lot fees | both two-sided | touch leg seen |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in p["rows"]:
            if "gross" not in r:
                L.append("| %s | %s | T-%dh | - | - | - | skip: %s | | | | | | | |" % (r["wid"][-32:], r["tid"][-22:], r["h"], r.get("skip")))
                continue
            L.append("| %s | %s | T-%dh | %s | %s | %s | %.3f | %.3f | %.3f | %s | %s | %s | %s | %s |" % (r["wid"][-32:], r["tid"][-22:], r["h"], iso(r["frame_ts"]), fm(r["ya_w"], 2), fm(r["yb_t"], 2), r["gross"], r["fee100"], r["cost"],
                                                                                              fm(r.get("payout"), 2), fm(r.get("net"), 3), fm(r.get("net1"), 3), r["two_sided"], r.get("seen")))
    for und, v in sorted(p.get("lock", {}).items()):
        b, bp = v["basis"], v["bp"]
        L.append("")
        L.append("Basis %s (prints before the terminal close; print minus perp hourly candle close nearest): n %d, mean %s, sd %s, min %s, max %s dollars; bp mean %s, min %s, max %s. Verdict: **%s**." % (
            und, b["n"], fm(b.get("mean"), 3), fm(b.get("sd"), 3), fm(b.get("min"), 3), fm(b.get("max"), 3), fm(bp.get("mean"), 1), fm(bp.get("min"), 1), fm(bp.get("max"), 1), v["verdict"]))
    L += ["", "A realised package payout of at least 1 is not evidence of a lock (PROTOCOL 9). Everything above is silent about unsettled events."]
    return "\n".join(L) + "\n"


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(x) for x in o]
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--score", action="store_true")
    ap.add_argument("--out", default=str(HERE))
    a = ap.parse_args()
    t0 = time.time()
    world = World()
    out = Path(a.out)
    if a.dry_run:
        oc = panel.outcomes(DATA)
        d = dry_run(world, {k: v[1] for k, v in oc.items() if k in world.info})
        (out / "dryrun_touch.json").write_text(json.dumps(jsonable(d), indent=1))
        (out / "dryrun_touch.md").write_text(md_dry(d))
        print(md_dry(d))
    else:
        oc = {k: v for k, v in panel.outcomes(DATA).items()}
        res = score(world, oc)
        (out / "results_touch.json").write_text(json.dumps(jsonable(res), indent=1))
        (out / "results_touch.md").write_text(md_score(res))
        print(md_score(res))
    print("elapsed %.1fs" % (time.time() - t0), file=sys.stderr)


if __name__ == "__main__":
    main()
