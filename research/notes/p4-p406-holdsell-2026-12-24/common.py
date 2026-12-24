"""Shared helpers for the P4-06 hold-vs-sell note (read-only on data/, strategies/, engine/; stdlib + the real bot code).
Reuses the validated harness of p4-p406-d25-2026-12-24 (which loads the one of p4-p406-margin-state-2026-12-24)."""
import csv, datetime, importlib.util, math, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_p = ROOT / "research" / "notes" / "p4-p406-d25-2026-12-24"
_s = importlib.util.spec_from_file_location("d25c", _p / "common.py")
C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(C)
H, G, T, ladder, W28, D25, R34, R36 = C.H, C.G, C.T, C.ladder, C.W28, C.D25, C.R34, C.R36
UTC = datetime.timezone.utc
T0 = 1797811200.0 + 0     # placeholder, not used
START = datetime.datetime(2026, 12, 21, 0, 0, tzinfo=UTC).timestamp()


def load_prints():
    """AAA gas daily prints {date: (lo, hi)} from the repo CSV (10-27..12-24, 59 days), cross-checked against settled.json."""
    pr = {}
    for r in csv.DictReader(open(ROOT / "research/notes/p4-aaa-history-2026-12-24-d24/gas_prints.csv")):
        pr[datetime.date.fromisoformat(r["date"])] = (float(r["lo"]), float(r["hi"]))
    br = {}
    for mid, (pay, _ts) in H.SETTLED.items():
        g = G.parse_id(mid)
        if g and g[0] == G.DAILY:
            d = datetime.date.fromordinal(g[1])
            lo, hi = br.get(d, (0.0, 99.0))
            br[d] = (max(lo, g[2]), hi) if pay >= .5 else (lo, min(hi, g[2]))
    diff = [d for d in br if d in pr and pr[d] != br[d]]
    return pr, diff


def pub_ts(d):
    """When the print of date d is first on the ledger: settled.json first-seen for 12-22..12-24 (~14:16Z); for earlier days the
    same ~14:17Z clock is ASSUMED (the connector archive has no publish time)."""
    return datetime.datetime(d.year, d.month, d.day, 14, 17, tzinfo=UTC).timestamp()


def fit_normal(rows, lo=0.03, hi=0.97):
    """OLS of probit(P(YES)) on strike over two-sided rungs with lo<=mid<=hi: P(>K)=Phi((mu-K)/sd). Returns (mu, sd, n) or None."""
    pts = [(k, G.norm_ppf(v)) for k, v, m in rows if v is not None and lo <= v <= hi and m.yb is not None and m.ya is not None]
    if len(pts) < 2:
        return None
    n = len(pts)
    mk = sum(k for k, _ in pts) / n
    mz = sum(z for _, z in pts) / n
    sxx = sum((k - mk) ** 2 for k, _ in pts)
    b = sum((k - mk) * (z - mz) for k, z in pts) / sxx
    if b >= 0:
        return None
    a = mz - b * mk
    return -a / b, -1.0 / b, n


def mean(x):
    return sum(x) / len(x)


def sd(x, ddof=0):
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - ddof))


def acf(x, k):
    m = mean(x)
    den = sum((v - m) ** 2 for v in x)
    return sum((x[i] - m) * (x[i + k] - m) for i in range(len(x) - k)) / den


def ncdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
