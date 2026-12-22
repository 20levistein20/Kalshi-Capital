"""Shared helpers for the P7-02 copper/gold OU measurement (read-only on data/, numpy only).

Data (all from the synced ledger, nothing fetched):
  data/meta/perp_bars.json    engine 30-min bars, per perp rows [slot_ts, mid, ref, spread, open_flag]
  data/cache/perp_candles.json hourly candles [end_ts, open, high, low, close, volume] (end_ts = close time)

Timing convention (measured in p7_cuau_measure.py section 0): the candle stamped T matches the engine bar whose SLOT is
T - 1800 (bar slot S holds the LAST tick seen in [S, S+30 min), i.e. about S + 28 min; sd of candle close vs that bar mid
is 3.3 bps copper / 2.3 bps gold, against 12.7 / 12.5 bps at lag 0). The engine's own 'hourly' stitch
(engine/perptape.py series) appends bars at slot % 3600 == 0, so its stitched points are about 28 min later than their
label. This module therefore re-labels bars as T = slot + 1800 when it extends the candles.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[3]
CU, AU = "KXCOPPERPERP", "KXGOLDPERP"
STEP_H = 3600
STEP_B = 1800
FEE_BPS = 12.0          # config/fund.json perps.fees.taker_bps, charged per fill on notional (engine/perps.fee)


def load_bars():
    b = json.load(open(R / "data/meta/perp_bars.json"))
    return {r[0]: r for r in b[CU]}, {r[0]: r for r in b[AU]}


def load_candles():
    c = json.load(open(R / "data/cache/perp_candles.json"))
    return c["candles"][CU], c["candles"][AU], c["ts"]


def bar_series(open_only):
    """30-min bars: (ts array, x = ln(Cu/Au) array). open_only keeps bars where BOTH legs' open flag is 1."""
    C, G = load_bars()
    ts = sorted(set(C) & set(G))
    if open_only:
        ts = [t for t in ts if C[t][4] == 1 and G[t][4] == 1]
    x = [math.log(C[t][1] / G[t][1]) for t in ts]
    return np.array(ts, float), np.array(x)


def hourly_candle_series(extend_with_bars=True):
    """Aligned hourly series of ln(Cu/Au) on candle closes (trading hours: copper has no candle when closed).
    extend_with_bars appends engine bars (both legs open) at T = slot + 1800 for slots after the last candle."""
    cu, au, _ = load_candles()
    dc = {r[0]: r[4] for r in cu}
    dg = {r[0]: r[4] for r in au}
    ts = sorted(set(dc) & set(dg))
    xs = [math.log(dc[t] / dg[t]) for t in ts]
    if extend_with_bars:
        C, G = load_bars()
        last = ts[-1]
        for s in sorted(set(C) & set(G)):
            T = s + 1800
            if s % 3600 == 1800 and T > last and C[s][4] == 1 and G[s][4] == 1:
                ts.append(T)
                xs.append(math.log(C[s][1] / G[s][1]))
    return np.array(ts, float), np.array(xs)


def bars_to_hourly(open_only=True):
    """30-min bars sub-sampled to the hourly instants the candles use: slot % 3600 == 1800, labelled T = slot + 1800."""
    ts, x = bar_series(open_only)
    m = (ts % 3600) == 1800
    return ts[m] + 1800, x[m]


# ----------------------------------------------------------------------------------------------- OU fit
def ou_fit(x, valid, step_h, min_steps):
    """Bot-style OU fit (regress dx on x, mu = -a/b, sd_eq = sd(res)/sqrt(1-(1+b)^2), hl = ln2/-ln(1+b) * step_h) on the
    steps marked valid. Returns dict or None. Same formulas as strategies/p7_industrial/p7_copper_gold_ratio.py
    (stdev with n-1) plus the Dickey-Fuller t of b. step_h is the bar length in HOURS (0.5 for 30-min, 1.0 hourly)."""
    x0, x1 = x[:-1][valid], x[1:][valid]
    n = len(x0)
    if n < min_steps:
        return None
    dx = x1 - x0
    mx, md = x0.mean(), dx.mean()
    vx = ((x0 - mx) ** 2).sum()
    if vx <= 0:
        return None
    b = ((x0 - mx) * (dx - md)).sum() / vx
    a0 = md - b * mx
    res = dx - (a0 + b * x0)
    sdr = math.sqrt((res ** 2).sum() / (n - 1) - (res.sum() ** 2) / (n * (n - 1)))   # == stdev(res), n-1
    s2 = (res ** 2).sum() / (n - 2)
    t = b / math.sqrt(s2 / vx) if s2 > 0 else float("nan")
    out = dict(n=n, b=b, t=t, step_sd_bps=sdr * 1e4)
    if b >= -1e-5 or b < -0.5:
        out.update(ok=False, hl=float("inf") if b >= -1e-5 else 0.0, sd=float("nan"), mu=float("nan"))
        return out
    mu = -a0 / b
    sd = sdr / math.sqrt(1.0 - (1.0 + b) ** 2)
    hl = math.log(2.0) / -math.log(1.0 + b) * step_h
    out.update(ok=True, mu=mu, sd=sd, hl=hl, sd_bps=sd * 1e4)
    return out


def valid_steps(ts, step_s):
    """Boolean per step k -> k+1: True when the two rows are exactly one bar apart."""
    return np.diff(ts) == step_s


def window_fit(ts, x, i, win, step_s, min_steps):
    """Fit using rows [i-win+1 .. i] only (history at or before row i), consecutive steps only."""
    lo = max(0, i - win + 1)
    xs, tt = x[lo:i + 1], ts[lo:i + 1]
    if len(xs) < 3:
        return None
    f = ou_fit(xs, valid_steps(tt, step_s), step_s / 3600.0, min_steps)
    if f is not None:
        f["x"] = xs[-1]
        if f["ok"]:
            f["z"] = (xs[-1] - f["mu"]) / f["sd"]
    return f


def fit_series(ts, x, step_s, win, min_steps):
    """Walk-forward fits: fits[i] uses only rows <= i. win = max rows in the window."""
    return [window_fit(ts, x, i, win, step_s, min_steps) for i in range(len(ts))]


# ----------------------------------------------------------------------------------------------- walk-forward trader
def utc_wd_hod(t):
    """(weekday Monday=0, hour of day float) exactly as the bot computes them."""
    d = t % 86400.0 / 3600.0
    wd = int((t // 86400 + 3) % 7)
    return wd, d


def near_close(t, flat_hour=19.5):
    wd, d = utc_wd_hod(t)
    return (wd == 4 and d >= flat_hour) or wd == 5 or (wd == 6 and d < 23.0)


def walk_forward(ts, x, fits, z_in, cost_bps, hurdle=True, z_out=0.4, z_stop=4.0, cost_mult=1.5, min_hl=3.0,
                 max_hl=168.0, max_hold_hl=3.0, lag=0, hl_gate=True, flat_hour=19.5):
    """The bot's own entry/exit logic (strategies/p7_industrial/p7_copper_gold_ratio.py on_tick) driven by the
    walk-forward fits (fits[i] uses rows <= i only). One position at a time. Fills at the close of row i (lag 0) or of
    row i+1 when it is exactly one bar later (lag 1; skipped otherwise). Returns (closed trades, open trade or None).
    Trade = dict(t_in, t_out, side (+1 = long copper / short gold, i.e. entered at z < 0), gross, net, why, z_in, hold_h).
    gross is in bps of ONE leg's notional on the log ratio: side * (x_exit - x_in) * 1e4."""
    n = len(ts)
    step = ts[1] - ts[0] if n > 1 else 3600.0
    pos = None
    trades = []

    def px_idx(i):
        if lag == 0:
            return i
        j = i + 1
        return j if j < n and ts[j] - ts[i] == step else None

    for i in range(n):
        f = fits[i]
        t = ts[i]
        nc = near_close(t, flat_hour)
        if pos is not None:
            why = None
            if nc:
                why = "weekend flat"
            elif f is None or not f["ok"]:
                why = "no fit"
            else:
                z = f["z"]
                held = t - pos["t_in"]
                if abs(z) < z_out:
                    why = "exit z"
                elif abs(z) > z_stop:
                    why = "stop z"
                elif z * pos["side"] > 0:
                    why = "crossed"
                elif held > max_hold_hl * f["hl"] * 3600.0:
                    why = "time stop"
            if why:
                j = px_idx(i)
                if j is None:
                    j = i
                gross = pos["side"] * (x[j] - pos["x_in"]) * 1e4
                trades.append(dict(pos, t_out=ts[j], why=why, gross=gross, net=gross - cost_bps,
                                   hold_h=(ts[j] - pos["t_in"]) / 3600.0))
                pos = None
            continue
        if f is None or not f["ok"] or nc:
            continue
        z = f["z"]
        if abs(z) < z_in or abs(z) >= z_stop:
            continue
        if hl_gate and not (min_hl <= f["hl"] <= max_hl):
            continue
        wd, d = utc_wd_hod(t)
        if wd == 4 and d >= flat_hour - 4.0:
            continue
        if hurdle and (abs(z) - z_out) * f["sd"] * 1e4 < cost_mult * cost_bps:
            continue
        j = px_idx(i)
        if j is None:
            continue
        pos = dict(t_in=ts[j], x_in=x[j], side=1 if z < 0 else -1, z_in=z, hl_in=f["hl"], sd_in=f["sd_bps"])
    return trades, pos


def episodes(trades, gap_h=24.0):
    """Cluster closed trades into independent episodes: a trade whose entry is within gap_h of the previous trade's exit
    belongs to the same episode (same macro move). Returns list of lists."""
    eps = []
    for tr in sorted(trades, key=lambda r: r["t_in"]):
        if eps and (tr["t_in"] - eps[-1][-1]["t_out"]) / 3600.0 < gap_h:
            eps[-1].append(tr)
        else:
            eps.append([tr])
    return eps


def tstat(v):
    v = np.asarray(v, float)
    if len(v) < 2 or v.std(ddof=1) == 0:
        return float("nan")
    return v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))


def summarize(trades):
    nets = [t["net"] for t in trades]
    grs = [t["gross"] for t in trades]
    eps = episodes(trades)
    en = [np.mean([t["net"] for t in e]) for e in eps]
    return dict(n=len(trades), n_ep=len(eps), gross=float(np.mean(grs)) if grs else float("nan"),
                net=float(np.mean(nets)) if nets else float("nan"), t=tstat(nets),
                net_ep=float(np.mean(en)) if en else float("nan"), t_ep=tstat(en),
                wins=sum(1 for v in nets if v > 0), total=float(np.sum(nets)) if nets else 0.0)
