"""Shared loader / ticker parser / fee for the P4 same-print duplicates study (read-only on data/ and engine/)."""
import sys, os, re, gzip, json, glob, datetime
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, ROOT)
from engine.fees import kalshi_fee   # read-only import of the engine's fee function

UTC = datetime.timezone.utc
FRAMES = sorted(glob.glob(os.path.join(ROOT, 'data/snaps/*/*.json.gz')))

def load(path):
    d = json.load(gzip.open(path, 'rt'))
    return d

def fts(path):
    return os.path.basename(os.path.dirname(path))[5:] + ' ' + os.path.basename(path)[:2] + ':' + os.path.basename(path)[2:4]

# series -> (fuel, geo, kind). kind: T terminal print, MAX/MIN path. window start: 'M' = first of month of event date, 'I' = issuance
SERIES = {
 'KXAAAGASD': ('gas', 'US', 'T', None), 'KXAAAGASW': ('gas', 'US', 'T', None), 'KXAAAGASM': ('gas', 'US', 'T', None),
 'KXAAAGASMAXM': ('gas', 'US', 'MAX', 'M'), 'KXAAAGASMAX': ('gas', 'US', 'MAX', 'I'),
 'KXAAAGASMINM': ('gas', 'US', 'MIN', 'M'), 'KXAAAGASMIN': ('gas', 'US', 'MIN', 'I'),
 'KXAAAGASMTX': ('gas', 'TX', 'T', None), 'KXAAAGASMAXTX': ('gas', 'TX', 'MAX', 'I'), 'KXAAAGASMINTX': ('gas', 'TX', 'MIN', 'I'),
 'KXAAAGASMAXCA': ('gas', 'CA', 'MAX', 'I'), 'KXAAAGASMINCA': ('gas', 'CA', 'MIN', 'I'),
 'KXAAAGASMAXFL': ('gas', 'FL', 'MAX', 'I'), 'KXAAAGASMINFL': ('gas', 'FL', 'MIN', 'I'),
 'KXAAAGASMAXNY': ('gas', 'NY', 'MAX', 'I'), 'KXAAAGASMINNY': ('gas', 'NY', 'MIN', 'I'), 'KXAAAGASEOYNJ': ('gas', 'NJ', 'T', None),
 'KXDIESELD': ('dsl', 'US', 'T', None), 'KXDIESELW': ('dsl', 'US', 'T', None), 'KXDIESELMON': ('dsl', 'US', 'T', None),
 'KXDIESELYE': ('dsl', 'US', 'T', None), 'KXDIESELMAXY': ('dsl', 'US', 'MAX', 'I'), 'KXDIESELMINY': ('dsl', 'US', 'MIN', 'I'),
}
ID_RE = re.compile(r'^K:(KX[A-Z]+)-(\d\d[A-Z]{3}\d\d)-T?([0-9.]+)$')

def edate(s):
    return datetime.datetime.strptime(s, '%y%b%d').date()

def parse(m):
    """-> dict(series, fuel, geo, kind, date, strike, ev, yb, ya, ybs, yas, fm) or None"""
    mm = ID_RE.match(m['id'])
    if not mm or mm.group(1) not in SERIES:
        return None
    ser, ds, k = mm.groups()
    fuel, geo, kind, win = SERIES[ser]
    d = edate(ds)
    wstart = None
    if win == 'M': wstart = d.replace(day=1)
    elif win == 'I': wstart = datetime.date(2026, 3, 23)
    return dict(id=m['id'], series=ser, fuel=fuel, geo=geo, kind=kind, date=d, wstart=wstart, strike=round(float(k), 4),
                ev=m['event'], yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0,
                fm=(m.get('fee') or ['k', 1.0, 0])[1], vol24=m.get('vol24'), close=m.get('close'))

def fee1(px, qty, fm):
    return kalshi_fee(px, qty, fm, maker=False)

class Side:
    """One tradeable contract side: ('Y'|'N', market). bid/ask in dollars with sizes (top of book only)."""
    __slots__ = ('mk', 'side')
    def __init__(self, mk, side): self.mk, self.side = mk, side
    @property
    def ask(self):
        m = self.mk
        if self.side == 'Y': return (m['ya'], m['yas']) if m['ya'] is not None else (None, 0)
        return (round(1 - m['yb'], 4), m['ybs']) if m['yb'] is not None else (None, 0)
    @property
    def bid(self):
        m = self.mk
        if self.side == 'Y': return (m['yb'], m['ybs']) if m['yb'] is not None else (None, 0)
        return (round(1 - m['ya'], 4), m['yas']) if m['ya'] is not None else (None, 0)

def lock_net(pxA, szA, fmA, pxB, szB, fmB, cap_frac=1.0):
    """Buy leg A at pxA and leg B at pxB (both taker asks), payoff >= $1 per pair.
    Returns (gross_per, C, net_total, net_per, cost_total, best_C) maximising net over integer C in 1..cap."""
    cap = int(min(szA, szB) * cap_frac)
    if cap < 1: return None
    best = None
    gross = 1 - pxA - pxB
    # net(C) = C*gross - feeA(C) - feeB(C); scan a coarse grid of C then the cap
    cands = sorted(set([1, 5, 10, 25, 50, 100, 250, 500, 1000, 2000, cap] + list(range(1, min(cap, 40) + 1))))
    for C in cands:
        if C > cap: continue
        net = C * gross - fee1(pxA, C, fmA) - fee1(pxB, C, fmB)
        if best is None or net > best[0]:
            best = (net, C)
    netcap = cap * gross - fee1(pxA, cap, fmA) - fee1(pxB, cap, fmB)
    return dict(gross=round(gross, 4), cap=cap, net_cap=round(netcap, 2), net_best=round(best[0], 2), C_best=best[1],
                cost_cap=round(cap * (pxA + pxB), 2))
