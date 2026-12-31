"""P7 perp-jump / ladder-lag study: shared helpers (read-only on data/; stdlib only; no network; deterministic).

Everything is read through the DEFAULT engine.panel readers (markets closing on or after 2026-08-22). No holdout argument is
ever passed.  No order, no credential, no Kalshi account tool.

Conventions (written before any P&L was computed):
  * Perp candles: panel.perp_candles(data), ts = candle END, trade-price OHLCV.  A candle with o == h == l == c is an hour in
    which nothing traded (closure) and is dropped, so a move never spans it.  A move uses ONLY consecutive hourly candles
    (every ts present): r1(T) = ln(c_T / c_{T-1h}); r2(T) = ln(c_T / c_{T-2h}) with c_{T-1h} also present.
    A venue closure (weekend, the Thursday break, a holiday, a flat hour) is therefore a hole in the ts sequence and no move
    crosses it; the reopen gap itself (ln(first reopen close / last close before the hole)) is counted separately.
  * Ladder frames: panel.history_frames (hourly, ts = hour end, yb/ya = CLOSING best bid/ask of that hour, sizes 0) and
    panel.frames (recorded; per hour H the last frame with ts in (H-1800, H+120 s], quotes up to ~90 s after its ts).  Where
    both exist the recorded frame wins.  Perps are never read from frames: they come from the candles.
  * Pairing: a quote at hour H is paired with the candle that ENDS at H-1h (the previous hourly frame's perp), never H's.
  * Ladder centre: the driftless lognormal fit of research/notes/code/p7_coppermon_ladder_study.py (fit2: probit start +
    Nelder-Mead on rung MIDS, P(S>K) = N((u - ln K' - s^2/2)/s), centre S* = exp(u)), copied below unchanged; rungs usable when both
    sides are quoted, spread <= 0.10 (as p7_scorekit_copper_horizon.py) and 0.03 <= mid <= 0.97; at least 4 usable rungs.
    K' = K + 0.005 for KXCOPPERD only (the copper bot's ROUND: a 2-dp print strictly above K), K otherwise.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = str(ROOT / "data")
H1 = 3600.0
ND = NormalDist()
N = ND.cdf

# perp -> the daily ladder series that settles on it (None: no daily ladder on file)
PERP_LADDER = {
    "KXCOPPERPERP": "KXCOPPERD",
    "KXALUMINUMPERP": None,
    "KXGOLDPERP": "KXGOLDD",
    "KXSILVERPERP": "KXSILVERD",
    "KXWTIFUTURE": "KXWTI",
    "KXBRENTFUTURE": "KXBRENTD",
    "KXHHGASFUTURE": "KXNATGASD",
    "KXPLATINUMPERP": None,
    "KXPALLADIUMPERP": None,
}
NAME = {"KXCOPPERPERP": "copper", "KXALUMINUMPERP": "aluminium", "KXGOLDPERP": "gold", "KXSILVERPERP": "silver",
        "KXWTIFUTURE": "WTI", "KXBRENTFUTURE": "Brent", "KXHHGASFUTURE": "natgas HHGAS", "KXPLATINUMPERP": "platinum",
        "KXPALLADIUMPERP": "palladium"}
ORDER = ["KXCOPPERPERP", "KXALUMINUMPERP", "KXGOLDPERP", "KXSILVERPERP", "KXWTIFUTURE", "KXBRENTFUTURE", "KXHHGASFUTURE",
         "KXPLATINUMPERP", "KXPALLADIUMPERP"]
ROUND = {"KXCOPPERD": 0.005}
WTI_OFFSET = (14400.0, 1797636600.0)   # config/fund.json fine.settle_offset_s / _since: KXWTI is decided 4 h before its close from 12-18
MAX_SPREAD = 0.10
MIN_RUNGS = 4


def utc(ts):
    import datetime as dt
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def day_of(ts):
    import time
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


# ------------------------------------------------------------------------------------------------- perp candles
def load_candles():
    """{ticker: {ts_end: (o, h, l, c, v)}} without the flat (untraded) hours."""
    raw = panel.perp_candles(DATA)
    out, flat = {}, {}
    for t, rows in raw.items():
        d = {}
        nf = 0
        for r in rows:
            if None in r[1:5]:
                continue
            if r[1] == r[2] == r[3] == r[4]:
                nf += 1
                continue
            d[float(r[0])] = (r[1], r[2], r[3], r[4], r[5])
        out[t], flat[t] = d, nf
    return out, flat


def cs_by_ticker():
    """contract size per perp, read from the last recorded frame that carries the perps (price / cs = the underlying)."""
    last = None
    for fr in panel.frames(DATA):
        if fr.get("perps"):
            last = fr
    out = {}
    for k, v in (last or {}).get("perps", {}).items():
        out[k[2:]] = float(v.get("cs") or 1.0)
    return out


def moves(cand):
    """[(T, r1, r2)] for every candle end T (r1/r2 None where a needed hour is missing)."""
    out = []
    for T in sorted(cand):
        c = cand[T][3]
        a = cand.get(T - H1)
        b = cand.get(T - 2 * H1)
        r1 = math.log(c / a[3]) if a else None
        r2 = math.log(c / b[3]) if (a and b) else None
        out.append((T, r1, r2))
    return out


def jumps(cand, J):
    """Qualifying jump times [(T, signed move, w_hours)]: |r1| >= J or |r2| >= J (the larger of the two is the move)."""
    out = []
    for T, r1, r2 in moves(cand):
        best = None
        for w, r in ((1, r1), (2, r2)):
            if r is not None and abs(r) >= J and (best is None or abs(r) > abs(best[1])):
                best = (w, r)
        if best:
            out.append((T, best[1], best[0]))
    return out


def clusters(js, link_h=6.0):
    """single-linkage clusters of jump times (consecutive qualifying times <= link_h apart are one jump); returns the list of
    clusters, each a list of (T, move, w).  The event is the FIRST member (the earliest instant the move was >= J)."""
    out = []
    for j in js:
        if out and j[0] - out[-1][-1][0] <= link_h * H1 + 1e-6:
            out[-1].append(j)
        else:
            out.append([j])
    return out


def reopen_gaps(cand, J):
    """moves from the last close before a hole in the candles to the first close after it (the closure / reopen gap) that
    are >= J in size: [(T_first_after, gap_hours, ln move)].  These are EXCLUDED from the jump list."""
    ts = sorted(cand)
    out = []
    for a, b in zip(ts, ts[1:]):
        if b - a > H1 + 1e-6:
            r = math.log(cand[b][3] / cand[a][3])
            if abs(r) >= J:
                out.append((b, (b - a) / H1 - 1, r))
    return out


def prior_vol(cand, t_end, hours=24, min_n=12):
    """hourly log-return sd (zero mean, sqrt(mean r^2)) from consecutive candles ENDING in (t_end - hours h, t_end]."""
    rs = []
    for k in range(hours):
        T = t_end - k * H1
        a, b = cand.get(T), cand.get(T - H1)
        if a and b:
            rs.append(math.log(a[3] / b[3]))
    if len(rs) < min_n:
        return None, len(rs)
    return math.sqrt(sum(r * r for r in rs) / len(rs)), len(rs)


def open_hours(cand, t0, t1, hist_end):
    """trading hours between t0 and t1 (fractional): calendar hours minus the whole hour-slots inside (t0, t1] that the perp's
    own schedule leaves closed.  An hour-of-week slot counts as CLOSED when it was observable at least once in the candles up to
    hist_end (first candle .. hist_end) and had a candle in fewer than half of those occurrences; a slot never yet observable
    counts as open (P7 FIX after the first run: the first version divided by a week count of 1 and read every slot not yet seen
    as closed, which gave h_open = 0 for the September entries; both outputs are filed).  Past candles only, no price used."""
    ts = sorted(t for t in cand if t <= hist_end)
    if not ts:
        return None
    pres, tot = defaultdict(int), defaultdict(int)
    for t in ts:
        pres[int(t // H1 + 3 * 24) % 168] += 1
    T = ts[0]
    while T <= hist_end + 1e-6:
        tot[int(T // H1 + 3 * 24) % 168] += 1
        T += H1
    closed = 0
    T = math.floor(t0 / H1) * H1 + H1                    # hour slots END at T; those with T - 1h >= t0 and T <= t1 lie wholly inside
    while T <= t1 + 1e-6:
        sl = int(T // H1 + 3 * 24) % 168
        if T - H1 >= t0 - 1e-6 and tot[sl] > 0 and pres[sl] < 0.5 * tot[sl]:
            closed += 1
        T += H1
    return max(0.0, (t1 - t0) / H1 - closed)


# ------------------------------------------------------------------------------------------------- the ladders
def settle_ts(series, close):
    if series == "KXWTI" and close >= WTI_OFFSET[1]:
        return close - WTI_OFFSET[0]
    return close


def load_ladders():
    """{event: {"series","close","st","k": {rid: strike}, "fee": {rid: mult}, "q": {H: {rid: (yb, ya)}}}} for the six daily
    ladders, on the hour grid.  History frames (ts is an hour end) first, recorded frames on top."""
    want = {s for s in PERP_LADDER.values() if s}
    ev = {}

    def slot(e, mid, m):
        e["k"][mid] = float(m["strike"]["floor"])
        f = m.get("fee") or ["k", 1.0, 0]
        e["fee"][mid] = f[1] if len(f) > 1 and f[1] is not None else 1.0

    for fr in panel.history_frames(DATA):
        H = float(fr["ts"])
        if H % H1:
            continue
        for m in fr["markets"]:
            if m.get("series") in want and m.get("strike", {}).get("type") == "greater":
                e = ev.setdefault(m["event"], {"series": m["series"], "close": float(m["close"]), "k": {}, "fee": {}, "q": {}})
                slot(e, m["id"], m)
                if m.get("yb") is not None and m.get("ya") is not None:
                    e["q"].setdefault(H, {})[m["id"]] = (float(m["yb"]), float(m["ya"]))
    seen_rec = defaultdict(dict)       # event -> {H: (frame ts, {rid: q})}
    for fr in panel.frames(DATA):
        ts = float(fr["ts"])
        H = math.ceil((ts - 120.0) / H1) * H1          # frame belongs to the hour grid point H with ts in (H-1h+120s, H+120s]
        # a frame within 30 min before H (or up to 120 s after) is that hour's closing quote; earlier ones are skipped
        if not (H - 1800.0 < ts <= H + 120.0):
            continue
        for m in fr["markets"]:
            if m.get("series") in want and m.get("strike", {}).get("type") == "greater" and m.get("status", "active") == "active":
                e = ev.setdefault(m["event"], {"series": m["series"], "close": float(m["close"]), "k": {}, "fee": {}, "q": {}})
                slot(e, m["id"], m)
                if m.get("yb") is not None and m.get("ya") is not None:
                    cur = seen_rec[m["event"]].get(H)
                    if cur is None or ts > cur[0]:
                        seen_rec[m["event"]][H] = (ts, {})
                    if seen_rec[m["event"]][H][0] == ts:
                        seen_rec[m["event"]][H][1][m["id"]] = (float(m["yb"]), float(m["ya"]))
    for k, hs in seen_rec.items():
        for H, (_, q) in hs.items():
            ev[k]["q"][H] = q                              # recorded wins over history
    for k, e in ev.items():
        e["st"] = settle_ts(e["series"], e["close"])
    return ev


# ------------------------------------------------------------------------------------------------- ladder fit (copied from p7_coppermon_ladder_study.py)
def pabove(u, lnK, s):
    return N((u - lnK - 0.5 * s * s) / s)


def sse2(u, s, pts):
    return sum((pabove(u, lk, s) - p) ** 2 for lk, p in pts)


def nm(f, x0, step, iters=220):
    n = len(x0)
    sim = [list(x0)]
    for i in range(n):
        x = list(x0)
        x[i] += step[i]
        sim.append(x)
    fv = [f(x) for x in sim]
    for _ in range(iters):
        order = sorted(range(n + 1), key=lambda i: (fv[i], i))
        sim = [sim[i] for i in order]
        fv = [fv[i] for i in order]
        c = [sum(sim[i][j] for i in range(n)) / n for j in range(n)]
        xr = [c[j] + (c[j] - sim[-1][j]) for j in range(n)]
        fr = f(xr)
        if fr < fv[0]:
            xe = [c[j] + 2 * (c[j] - sim[-1][j]) for j in range(n)]
            fe = f(xe)
            sim[-1], fv[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < fv[-2]:
            sim[-1], fv[-1] = xr, fr
        else:
            xc = [c[j] + 0.5 * (sim[-1][j] - c[j]) for j in range(n)]
            fc = f(xc)
            if fc < fv[-1]:
                sim[-1], fv[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    sim[i] = [sim[0][j] + 0.5 * (sim[i][j] - sim[0][j]) for j in range(n)]
                    fv[i] = f(sim[i])
    i = min(range(n + 1), key=lambda i: (fv[i], i))
    return sim[i], fv[i]


def fit2(pts):
    """pts [(lnK, p)] -> (u, s, rmse) or None."""
    if len(pts) < 3:
        return None
    zs = [(lk, ND.inv_cdf(min(0.995, max(0.005, p)))) for lk, p in pts]
    mx = sum(a for a, _ in zs) / len(zs)
    mz = sum(b for _, b in zs) / len(zs)
    sxx = sum((a - mx) ** 2 for a, _ in zs)
    sl = sum((a - mx) * (b - mz) for a, b in zs) / sxx if sxx > 0 else 0.0
    s0 = (-1.0 / sl) if sl < -1e-9 else 0.05
    ic = mz - sl * mx
    u0 = ic * s0 + 0.5 * s0 * s0          # P7 FIX vs p7_coppermon_ladder_study.py: u0 from the UNclamped s0 (the original clamped s0 to
    s0 = min(max(s0, 0.002), 0.5)         # >= 0.01 first, which moves u0 by ic * (clamp - s0) ~ +1.0 in ln units when a daily ladder's
                                          # s is under 1%: gold/silver/Brent dailies in their last hours; the floor is now 0.002)
    f = lambda x: sse2(x[0], math.exp(max(-7.0, min(0.0, x[1]))), pts)
    x, v = nm(f, [u0, math.log(s0)], [0.002, 0.2])
    s = math.exp(max(-7.0, min(0.0, x[1])))
    return x[0], s, math.sqrt(v / len(pts))


def usable_rungs(e, H):
    """[(strike, mid, yb, ya, rid)] sorted by strike, usable for the fit at hour H."""
    out = []
    for rid, (yb, ya) in (e["q"].get(H) or {}).items():
        if ya - yb <= MAX_SPREAD + 1e-9 and ya >= yb:
            mid = 0.5 * (yb + ya)
            if 0.03 <= mid <= 0.97:
                out.append((e["k"][rid], mid, yb, ya, rid))
    return sorted(out)


_CENTRE = {}


def centre(e_id, e, H):
    """(centre S*, total sd s, rmse, n rungs) of the ladder at hour H, or None."""
    key = (e_id, H)
    if key in _CENTRE:
        return _CENTRE[key]
    rs = usable_rungs(e, H)
    res = None
    if len(rs) >= MIN_RUNGS and min(r[1] for r in rs) <= 0.5 <= max(r[1] for r in rs):      # the usable mids straddle 0.5: the centre is inside the strikes
        adj = ROUND.get(e["series"], 0.0)
        f = fit2([(math.log(k + adj), mid) for k, mid, *_ in rs])
        if f and rs[0][0] + adj <= math.exp(f[0]) <= rs[-1][0] + adj and f[2] <= 0.10:        # and the fit lies inside them with rmse <= 10c
            res = (math.exp(f[0]), f[1], f[2], len(rs))
    _CENTRE[key] = res
    return res


def next_ladder(ladders, series, T, cap_h=24.0):
    """the daily ladder of `series` whose settle instant is nearest after T (candle end of the move), and only if it settles
    within cap_h hours of T.  The cap is how a missing session is detected: the dailies have no Friday event (Fridays settle on
    the weekly ladder), holidays have none, and a day the readers hold no candles for has none; the next one on file would then
    be 25 h to 3 days away and is NOT 'the ladder that settles next'."""
    best = None
    for k, e in ladders.items():
        if e["series"] == series and e["st"] > T + 1e-6 and (best is None or e["st"] < best[1]["st"]):
            best = (k, e)
    if best and best[1]["st"] - T > cap_h * H1 + 1e-6:
        return None
    return best


def outcome_map():
    out = {}
    for mid, v in panel.outcomes(DATA).items():
        if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0):
            out[mid] = float(v[0])
    return out


def fee_pc(px, mult=1.0, lot=100):
    return kalshi_fee(px, lot, mult) / lot
