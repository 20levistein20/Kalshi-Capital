"""OVERREACT-816 data builder (shared by the counts script and the outcome script). Read-only on data/ and research/notes/*tape*.
Builds, for every recorded ladder print on the six daily ladders: the print, the causal perp-move signal known at the tick before it,
the ladder fit that gives the rung's delta, and (separately, never used to define a cell) the later frame marks.
"""
import gzip, glob, json, math, os, datetime, bisect
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
SERIES = {'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE',
          'KXCOPPERD': 'KXCOPPERPERP', 'KXNATGASD': 'KXHHGASFUTURE'}
def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%MZ')
def fee_c(p, C=100):
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / C   # cents per contract on a C-lot (engine/fees.py rule)

# ---- frames, steps
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
STEPS = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for l in gzip.open(p, 'rt'): STEPS.append(json.loads(l))
STEPS.sort(key=lambda s: float(s['ts']))
TS = [s['ts'] for s in SN]
assert [float(s['ts']) for s in STEPS] == TS, 'steps and frames differ'

# ---- perp tape: union of the merged archive (to 12-22 03:26Z) and the live 24 h file
TAPE = {}
mg = json.load(gzip.open(os.path.join(R, 'research', 'notes', 'basismr303_tape_merged.json.gz'), 'rt'))
lv = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))
for src in (mg, lv):
    for k, rows in src.items():
        if k.startswith('_'): continue
        m = TAPE.setdefault(k, {})
        for r in rows: m[r[0]] = r
for k in TAPE:
    TAPE[k] = [TAPE[k][t] for t in sorted(TAPE[k])]
TT = {k: np.array([r[0] for r in v], float) for k, v in TAPE.items()}
# perp 'ref' is the 5th column; cs from frames (contract size)
CS = {}
for s in SN:
    for pid, p in s['perps'].items():
        CS.setdefault(p['ticker'], p.get('cs') or 1)
def ref_at(perp, j):
    return TAPE[perp][j][4] / CS.get(perp, 1)

# ---- prints, de-duplicated like the earlier notes
prints_all = {}
for k, s in enumerate(STEPS):
    for p in s.get('trades') or []:
        key = (p['t'], p['ts'], p['yp'], p['n'], p['side'])
        prints_all.setdefault(key, k)
# ---- ladders per frame: rungs of the nearest-close event per series
def settle_ts(ser, close):
    return close - 4 * 3600 if ser == 'KXWTI' else close     # WTI struck at close-4h (LADDERFAIR-104, unverified); others at close

def rungs_of(i, ser):
    rows = [m for m in SN[i]['markets'] if m['series'] == ser and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None]
    return rows

def anchors(rows):
    A = []
    for m in rows:
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not (ya > yb) or ya - yb > 0.05 + 1e-9: continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97: A.append((float(m['strike']['floor']), mid))
    A.sort(); return A

def fit_norm(A):
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    rng_ = K[-1] - K[0]
    if rng_ <= 0: return None
    o = np.argsort(P); c0 = float(np.interp(0.5, P[o], K[o]))
    pad = max(rng_, 0.01 * abs(c0)); lo = [K[0] - pad, 1e-4 * abs(c0)]; hi = [K[-1] + pad, 0.5 * abs(c0)]
    best = None
    for wd_ in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rng_ / wd_, 2e-4 * abs(c0)), hi[1] * 0.99)
        try:
            r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost: best = r
    if best is None: return None
    c, w = best.x
    onb = (abs(c - lo[0]) < 1e-6 * pad) or (abs(c - hi[0]) < 1e-6 * pad) or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return dict(c=float(c), w=float(w), n=len(A), ok=bool(best.success) and not onb)

FIT = {}      # (ser, i) -> dict(ev, c, w, S)  ; the nearest-close event at frame i
for ser, perp in SERIES.items():
    for i, s in enumerate(SN):
        rows = rungs_of(i, ser)
        evc = {}
        for m in rows: evc[m['event']] = min(evc.get(m['event'], 1e18), m['close'])
        cand = [(c, e) for e, c in evc.items() if settle_ts(ser, c) > s['ts']]
        if not cand: continue
        c_, e_ = min(cand)
        rows = [m for m in rows if m['event'] == e_]
        pp = s['perps'].get('P:' + perp) or {}
        if not pp.get('open') or not pp.get('ref'): continue
        A = anchors(rows)
        if len(A) < 5: continue
        f = fit_norm(A)
        if f is None or not f['ok']: continue
        f.update(ev=e_, close=c_, S=pp['ref'] / (pp.get('cs') or 1), i=i)
        FIT[(ser, i)] = f

# ---- rung registry
RUNG = {}
for s in SN:
    for m in s['markets']:
        if m['series'] in SERIES and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None:
            RUNG.setdefault(m['id'], dict(K=float(m['strike']['floor']), ev=m['event'], close=m['close'], ser=m['series']))

# ---- print table with causal signal (no outcome fields here)
TICK_MIN, TICK_MAX = 10.0, 150.0     # print must fall 10 s .. 150 s after the tape row that carries the signal
def build():
    out = []
    frame_i = np.array(TS)
    for key, k in prints_all.items():
        t, ts, yp, n, side = key
        rid = 'K:' + t
        if rid not in RUNG: continue
        rg = RUNG[rid]; ser = rg['ser']; perp = SERIES[ser]
        row = dict(id=rid, t=t, ser=ser, ts=ts, yp=yp, n=n, side=side, K=rg['K'], ev=rg['ev'], tts=settle_ts(ser, rg['close']) - ts, drop=None)
        # tape rows: last row with T_j <= ts - TICK_MIN
        tt = TT[perp]
        j = int(np.searchsorted(tt, ts - TICK_MIN, side='right')) - 1
        if j < 1: row['drop'] = 'no_tape'; out.append(row); continue
        if ts - tt[j] > TICK_MAX or tt[j] - tt[j - 1] > 150: row['drop'] = 'tape_gap'; out.append(row); continue
        Sj, Sp = ref_at(perp, j), ref_at(perp, j - 1)
        row.update(Sj=Sj, dS=Sj - Sp, Tj=tt[j])
        # last fit of the same event at a frame <= T_j, within 40 min
        fi = int(np.searchsorted(frame_i, tt[j], side='right')) - 1
        fit = None
        for ii in range(fi, max(fi - 2, -1), -1):
            f = FIT.get((ser, ii))
            if f and f['ev'] == rg['ev'] and tt[j] - TS[ii] <= 40 * 60: fit = f; break
        if not fit: row['drop'] = 'no_fit'; out.append(row); continue
        c_now = fit['c'] + (Sj - fit['S'])
        w = fit['w']
        delta = norm.pdf((c_now - rg['K']) / w) / w          # d price(yes) / d S, per unit of underlying
        row.update(e=100.0 * delta * (Sj - Sp), delta=delta, w=w, fi=fit['i'])
        out.append(row)
    out.sort(key=lambda r: r['ts'])
    return out
