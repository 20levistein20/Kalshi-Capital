"""Shared pieces for the spreadmr-r-20261227 studies (read-only: data/ through engine.panel only).
Hourly CLOSING quotes of Kalshi's history candles (size unknown); one event = one ladder of 'greater' rungs."""
import math, pathlib, statistics, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from _common import DATA            # noqa: E402
from engine import panel            # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DAILY = ["KXNATGASD", "KXBRENTD", "KXWTI", "KXGOLDD", "KXSILVERD", "KXCOPPERD"]
WEEKLY = ["KXNATGASW", "KXBRENTW", "KXGOLDW", "KXSILVERW", "KXCOPPERW"]
PERP = {"NATGAS": "KXHHGASFUTURE", "BRENT": "KXBRENTFUTURE", "WTI": "KXWTIFUTURE", "GOLD": "KXGOLDPERP",
        "SILVER": "KXSILVERPERP", "COPPER": "KXCOPPERPERP"}


def und(series):
    for k in ("NATGAS", "BRENT", "GOLD", "SILVER", "COPPER", "WTI"):
        if k in series:
            return k


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def capture(frames, series, windows, results, need_result=True):
    """For each (series, event, window): the rows of the NEWEST frame whose hours-to-close lies in the window.
    rows: (strike, yb, ya, pay, fee_mult, yb_size, ya_size). Two-sided 'greater' rungs only."""
    series = set(series)
    got = {}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") not in series:
                continue
            close = m.get("close")
            st = m.get("strike") or {}
            if not close or close <= ts or st.get("type") != "greater" or st.get("floor") is None:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            pay = results.get(m.get("id"))
            if pay is None and need_result:
                continue
            f = m.get("fee") or []
            per.setdefault((m["series"], m.get("event"), close), []).append(
                (float(st["floor"]), yb, ya, pay, f[1] if len(f) > 1 and f[1] is not None else 1.0,
                 m.get("ybs") or 0.0, m.get("yas") or 0.0))
        for (s, ev, close), rows in per.items():
            h = (close - ts) / 3600.0
            for w, (lo, hi) in windows.items():
                if lo <= h <= hi:
                    cur = got.get((s, ev, w))
                    if cur is None or ts > cur["ts"]:
                        got[(s, ev, w)] = {"ts": ts, "close": close, "rows": sorted(rows)}
    return got


def binary(outcomes):
    return {k: float(v[0]) for k, v in (outcomes or {}).items()
            if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0)}


def pava_down(ys):
    """Non-increasing least-squares fit (equal weights) of ys against increasing strike."""
    blocks = []                                  # [sum, count]
    for y in ys:
        blocks.append([y, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] < blocks[-1][0] / blocks[-1][1]:
            b = blocks.pop(); blocks[-1][0] += b[0]; blocks[-1][1] += b[1]
    out = []
    for s, c in blocks:
        out += [s / c] * c
    return out


def fit(rows, max_spread=0.10, min_rungs=5):
    """Survival curve S(K) = P(print > K) from the rung mids. Returns None, or dict with strikes ks, fitted p."""
    r = [x for x in rows if x[2] - x[1] <= max_spread + 1e-9]
    if len(r) < min_rungs:
        return None
    ks = [x[0] for x in r]
    p = pava_down([(x[1] + x[2]) / 2 for x in r])
    return {"ks": ks, "p": p}


def surv(fitd, x):
    """S(x) by linear interpolation of the fitted p over strike; clamp outside (flag)."""
    ks, p = fitd["ks"], fitd["p"]
    if x <= ks[0]:
        return p[0], True
    if x >= ks[-1]:
        return p[-1], True
    for i in range(1, len(ks)):
        if x <= ks[i]:
            w = (x - ks[i - 1]) / (ks[i] - ks[i - 1])
            return p[i - 1] + w * (p[i] - p[i - 1]), False


def quantile(fitd, q):
    """x with S(x) = 1-q (q-quantile of the print), linear in the fit; None if q is outside the fitted range."""
    ks, p = fitd["ks"], fitd["p"]
    target = 1.0 - q
    if not (p[-1] <= target <= p[0]):
        return None
    for i in range(1, len(ks)):
        if p[i] <= target <= p[i - 1]:
            if p[i - 1] == p[i]:
                return (ks[i - 1] + ks[i]) / 2
            w = (p[i - 1] - target) / (p[i - 1] - p[i])
            return ks[i - 1] + w * (ks[i] - ks[i - 1])
    return None


def tstat(vals):
    v = [x for x in vals if x is not None]
    if len(v) < 3:
        return None
    sd = statistics.stdev(v)
    return statistics.fmean(v) / (sd / math.sqrt(len(v))) if sd > 0 else None


def fee_c(px, mult=1.0, lot=100):
    return kalshi_fee(px, lot, mult) / lot
