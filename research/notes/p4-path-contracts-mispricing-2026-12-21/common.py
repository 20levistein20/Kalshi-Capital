"""Shared loaders and helpers for the P4 path-contract mispricing measurement (read-only, paper).
Reads data/snaps/*/*.json.gz only. Nothing under data/ is written.
"""
import gzip, json, glob, math, os, re, datetime as dt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SNAPS = os.path.join(REPO, "data", "snaps")
SETTLED = os.path.join(REPO, "data", "meta", "settled.json")

MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def ticker_date(event):
    """Date from the event ticker, e.g. K:KXAAAGASD-26DEC21 -> 2026-12-21 (never from `close`; LESSONS)."""
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", event)
    if not m:
        return None
    return dt.date(2000 + int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)))


def load_frames():
    out = []
    for f in sorted(glob.glob(os.path.join(SNAPS, "*", "*.json.gz"))):
        d = json.load(gzip.open(f))
        if not d.get("ok", True):
            continue
        out.append({"file": os.path.relpath(f, SNAPS), "ts": d["ts"], "markets": d["markets"]})
    return out


def utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc)


def strike_of(m):
    s = m.get("strike") or {}
    return s["floor"] if s.get("floor") is not None else s.get("cap")


def fee_per_contract(px, lot=100, mult=1.0):
    """Taker fee per contract as engine/fees.py: ceil_to_cent(0.07*mult*C*p*(1-p)) / C."""
    if px is None or px <= 0 or px >= 1:
        return 0.0
    raw = 0.07 * mult * lot * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100.0 / lot


def rung_prob(m):
    """P(YES) point estimate of a rung from its book: mid if two-sided; midpoint of [bid,1] or [0,ask] if one-sided."""
    yb, ya = m.get("yb"), m.get("ya")
    if yb is not None and ya is not None and ya >= yb:
        return 0.5 * (yb + ya)
    if yb is not None and ya is None:
        return 0.5 * (yb + 1.0)
    if ya is not None and yb is None:
        return 0.5 * ya
    return None


def pav_nonincreasing(y):
    """Pool-adjacent-violators for a non-increasing sequence (P(>K) falls with K)."""
    y = list(y)
    blocks = [[v, 1] for v in y]
    out = []
    for b in blocks:
        out.append(b)
        while len(out) > 1 and out[-2][0] < out[-1][0]:  # violation: earlier (lower K) lower than later
            v2, n2 = out.pop()
            v1, n1 = out.pop()
            out.append([(v1 * n1 + v2 * n2) / (n1 + n2), n1 + n2])
    res = []
    for v, n in out:
        res += [v] * n
    return res


def ladder_points(rows):
    """rows: markets of one ladder (type 'greater'). Returns (strikes, monotone-fixed P(>K)) sorted by strike."""
    pts = []
    for m in rows:
        k = strike_of(m)
        p = rung_prob(m)
        if k is None or p is None:
            continue
        pts.append((k, p))
    pts.sort()
    if not pts:
        return [], []
    ks = [k for k, _ in pts]
    ps = pav_nonincreasing([p for _, p in pts])
    return ks, ps


def _probit(p):
    from statistics import NormalDist
    p = min(max(p, 1e-4), 1 - 1e-4)
    return NormalDist().inv_cdf(p)


def ladder_median(ks, ps, use_probit=True):
    """Strike where P(>K)=0.5 by interpolation between bracketing rungs (probit-linear, else linear).
    Returns None if 0.5 is not bracketed by listed rungs (no extrapolation: LESSONS 'quote only between anchors')."""
    for i in range(len(ks) - 1):
        p0, p1 = ps[i], ps[i + 1]
        if p0 >= 0.5 >= p1 and p0 > p1:
            if use_probit:
                z0, z1 = _probit(p0), _probit(p1)
                # z = inverse-normal of P(>K) is decreasing in K
                w = (z0 - 0.0) / (z0 - z1)
            else:
                w = (p0 - 0.5) / (p0 - p1)
            return ks[i] + w * (ks[i + 1] - ks[i])
    return None
