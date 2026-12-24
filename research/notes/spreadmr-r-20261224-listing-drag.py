"""SPREADMR-214 lead (not claimed): fair P(A beats B) for a NEW year-return head-to-head at listing (base = first open, so ratio = 1), when prices are martingales.
ln(A1/A0) - ln(B1/B0) has median -(sA^2 - sB^2)/2 and sd sqrt(sA^2 + sB^2 - 2 rho sA sB) over one year.  Vols and rho from 30 d of hourly perp candles (open hours, jump-trimmed),
annualised on 5,980 open hours a year (23 h x 5 d x 52 w).  A coin-flip listing price of 0.50 would be rich/cheap by this amount.  Read-only.
Run: python3 -I -W ignore research/notes/spreadmr-r-20261224-listing-drag.py
"""
import json, math, numpy as np
from scipy import stats
d = json.load(open('data/cache/perp_candles.json'))['candles']
HRS = 23 * 5 * 52
def pair(a, b, na, nb):
    A = {int(r[0]): r[4] for r in d[a]}; B = {int(r[0]): r[4] for r in d[b]}
    t = sorted(set(A) & set(B)); la = np.log([A[x] for x in t]); lb = np.log([B[x] for x in t])
    ok = np.diff(t) <= 3600 * 1.01; da, db = np.diff(la)[ok], np.diff(lb)[ok]
    def trim(x): return np.abs(x - np.median(x)) < 8 * 1.4826 * np.median(np.abs(x - np.median(x)))
    m = trim(da) & trim(db) & trim(da - db); da, db = da[m], db[m]
    sa, sb = da.std(ddof=1) * math.sqrt(HRS), db.std(ddof=1) * math.sqrt(HRS); rho = np.corrcoef(da, db)[0, 1]
    sr = math.sqrt(sa**2 + sb**2 - 2 * rho * sa * sb); shift = -(sa**2 - sb**2) / 2
    p = stats.norm.cdf(shift / sr)
    print(f'{na} vs {nb}: n {len(da)} steps, annual vol {na} {sa:.3f} {nb} {sb:.3f}, hourly corr {rho:.3f}, ratio sd {sr:.3f}, median ln-ratio shift {shift:+.4f}; P({na} beats {nb}) = {100*p:.1f}%  -> {nb} {100*(1-p):.1f}%')
    for r_ in (0.9, 0.95):
        sr2 = math.sqrt(sa**2 + sb**2 - 2 * r_ * sa * sb); print(f'    with rho {r_}: ratio sd {sr2:.3f}  P({na}) {100*stats.norm.cdf(shift/sr2):.1f}%')
pair('KXSILVERPERP', 'KXGOLDPERP', 'silver', 'gold')
pair('KXBRENTFUTURE', 'KXWTIFUTURE', 'Brent', 'WTI')
pair('KXPLATINUMPERP', 'KXPALLADIUMPERP', 'platinum', 'palladium')
