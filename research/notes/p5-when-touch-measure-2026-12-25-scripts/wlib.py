"""Independent replica for the KXWHEN*HIT touch measurement (desk P5, 2026-12-25). Paper only, reads data/ as data.
Nothing here imports the strategy or the engine: formula, vol estimator and fee are written from the spec."""
import bisect, glob, gzip, json, math, os

ROOT = os.environ.get("KC_ROOT", "/home/claude/kalshi-capital")
YEAR_S = 365.0 * 86400.0
PERP = {"KXWHENWTIHIT": "KXWTIFUTURE", "KXWHENGOLDHIT": "KXGOLDPERP", "KXWHENSILVERHIT": "KXSILVERPERP"}
LADDER = {"KXWTIFUTURE": ["KXWTIDIRY", "KXWTI"], "KXGOLDPERP": ["KXGOLDDIRY", "KXGOLDD"], "KXSILVERPERP": ["KXSILVERD"]}


def N(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def touch(S, B, T, vol):
    """P(touch B before T), martingale price, continuous monitoring (reflection principle)."""
    if S <= 0 or B <= 0 or T <= 0 or vol <= 0:
        return None
    s = vol * math.sqrt(T)
    if B > S:
        b = math.log(B / S)
        return min(1.0, N((-b - s * s / 2) / s) + (S / B) * N((-b + s * s / 2) / s))
    if B < S:
        a = math.log(S / B)
        return min(1.0, N((-a + s * s / 2) / s) + (S / B) * N((-a - s * s / 2) / s))
    return 1.0


def p_above(S, K, T, vol):
    """P(S_T > K), martingale lognormal."""
    s = vol * math.sqrt(T)
    return N((math.log(S / K) - s * s / 2) / s)


def solve_touch_vol(S, B, T, p):
    """Vol such that touch(S,B,T,vol)=p (touch is increasing in vol). None if outside (0.002, 6)."""
    lo, hi = 0.002, 6.0
    flo, fhi = touch(S, B, T, lo), touch(S, B, T, hi)
    if flo is None or p < flo or p > fhi:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if touch(S, B, T, mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def solve_above_vol(S, K, T, p):
    """Vol such that P(S_T>K)=p; smallest root on a grid (P(sigma) is not monotone for K>S). None if no root."""
    grid = [0.005 * 1.05 ** i for i in range(0, 130)]
    vals = [p_above(S, K, T, v) - p for v in grid]
    for i in range(len(grid) - 1):
        if vals[i] == 0:
            return grid[i]
        if vals[i] * vals[i + 1] < 0:
            lo, hi = grid[i], grid[i + 1]
            flo = vals[i]
            for _ in range(60):
                m = 0.5 * (lo + hi)
                fm = p_above(S, K, T, m) - p
                if flo * fm <= 0:
                    hi = m
                else:
                    lo, flo = m, fm
            return 0.5 * (lo + hi)
    return None


def fee_100(px, mult=1.0):
    """Taker fee per contract averaged over a 100-lot: ceil_cent(0.07*mult*100*p*(1-p))/100 (engine/fees.py rule)."""
    raw = 0.07 * mult * 100 * max(0.0, px * (1 - px))
    return (math.ceil(raw * 100 - 1e-9) / 100.0) / 100.0 if raw > 0 else 0.0


def fee_lot(px, qty, mult=1.0):
    raw = 0.07 * mult * qty * max(0.0, px * (1 - px))
    return math.ceil(raw * 100 - 1e-9) / 100.0 if raw > 0 else 0.0


# ---------------------------------------------------------------- data
def frames():
    out = []
    for f in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
        d = json.load(gzip.open(f))
        out.append(d)
    return out


class Hist:
    """Per perp: hourly candle closes (ts = period END), underlying units, stitched after the last candle with
    30-min bars that END on the hour (bar ts is the slot START; value = slot's last tick). Open and non-stale only."""

    def __init__(self, tk, cs):
        c = json.load(open(ROOT + "/data/cache/perp_candles.json"))["candles"][tk]
        self.tk, self.cs = tk, cs
        pts = []
        prev_c = None
        n_stale = 0
        for ts, o, h, l, cl, v in c:
            if prev_c is not None and o == h == l == cl == prev_c:
                n_stale += 1  # frozen candle: no information
            else:
                pts.append((ts, cl / cs))
            prev_c = cl
        self.n_stale_candles = n_stale
        self.last_candle = c[-1][0]
        self.first_candle = c[0][0]
        bars = json.load(open(ROOT + "/data/meta/perp_bars.json"))[tk]
        prev = None
        n_bar = 0
        for ts, mid, ref, spr, op in bars:
            stale = prev is not None and (mid, ref, spr) == (prev[1], prev[2], prev[3])
            prev = (ts, mid, ref, spr)
            end = ts + 1800
            if op == 1 and not stale and end % 3600 == 0 and end > self.last_candle:
                pts.append((end, mid / cs))
                n_bar += 1
        self.n_stitched = n_bar
        pts.sort()
        self.t = [p[0] for p in pts]
        self.px = [p[1] for p in pts]

    def window(self, ts, days):
        j = bisect.bisect_right(self.t, ts)
        i = bisect.bisect_left(self.t, ts - days * 86400)
        return i, j

    def vol(self, ts, days, min_pts=100):
        """Annualised calendar-time vol: sqrt(sum r^2 / sum dt * YEAR), returns between consecutive usable points
        stamped <= ts and >= ts-days. -> (vol, npts, span_days) or (None, npts, span)."""
        i, j = self.window(ts, days)
        n = j - i
        if n < min_pts:
            return None, n, (self.t[j - 1] - self.t[i]) / 86400 if n > 1 else 0.0
        acc = span = 0.0
        for k in range(i, j - 1):
            dt = self.t[k + 1] - self.t[k]
            if dt > 0:
                r = math.log(self.px[k + 1] / self.px[k])
                acc += r * r
                span += dt
        return math.sqrt(acc / span * YEAR_S), n, (self.t[j - 1] - self.t[i]) / 86400
