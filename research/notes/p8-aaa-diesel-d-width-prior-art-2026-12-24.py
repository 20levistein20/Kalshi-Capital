"""P8 quant 2026-12-24 (after the 15:13Z frame): is the KXAAAGASD / KXDIESELD day-ahead ladder too NARROW?
Economics of a wing-buy / core-sell on the open 12-25 ladders IF the sd were inflated, and a pre-registered test design.

NOT a measurement of edge. Section 2 is a MODEL-CONDITIONAL table: the model P(YES) is the ladder's own probit
centre with the sd multiplied by k; whether k > 1 is the hypothesis, not a result.

Inputs (read only, nothing written): data/snaps/*/*.json.gz (newest frame, or argv[1]),
research/notes/p8-aaa-diesel-d-forward-2026-12-24.out.txt (the centre-vs-print table that raised the question),
engine/fees.py (cross-check of the fee only).  Nothing from `data/` is edited, no Kalshi account tool is used.

Run from anywhere:  python3 -I -W ignore research/notes/p8-aaa-diesel-d-width-prior-art-2026-12-24.py [data/snaps/2026-12-24/1513.json.gz]
Tags: [measured] = computed here from files; [asserted] = a rule, an assumption or a number taken from a document.
"""
import os, sys, re, math, gzip, json, glob, random, datetime
from statistics import NormalDist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
N = NormalDist()
CAP_USD = 0.005 * 100_000          # [asserted] FUND.md s5: worst-case loss per market <= 0.5% of pod capital ($100,000 desk)
C_FEE = 100                        # [asserted] fee evaluated for a 100-lot order as asked


# ---------------------------------------------------------------- fee
def fee_usd(p, c):
    """Kalshi taker fee in dollars for c contracts at price p, rounded UP to the cent (engine/fees.py; the brief's
    'ceil(0.07*C*P*(1-P)) dollars' is read as cents because 100 lots at 0.50 = $1.75, as the repo documents)."""
    raw = 0.07 * c * p * (1 - p)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0


def fee_cpc(p):                    # cents per contract on a 100-lot
    return fee_usd(p, C_FEE) / C_FEE * 100


assert abs(fee_usd(0.5, 100) - 1.75) < 1e-12
try:
    sys.path.insert(0, ROOT)
    from engine.fees import kalshi_fee as _kf
    for p in (0.02, 0.1, 0.3, 0.5, 0.735, 0.98):
        for c in (1, 30, 100, 2500):
            assert abs(_kf(p, c) - fee_usd(p, c)) < 1e-9, (p, c)
    print('fee cross-check vs engine/fees.py: identical on 24 (price, size) points [measured]')
except ImportError:
    print('engine.fees not importable; fee cross-check skipped')


# ---------------------------------------------------------------- chi-square (stdlib)
def _gser(a, x):
    ap, s, d = a, 1.0 / a, 1.0 / a
    for _ in range(2000):
        ap += 1; d *= x / ap; s += d
        if abs(d) < abs(s) * 1e-15: break
    return s * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gcf(a, x):
    b = x + 1 - a; c = 1e300; d = 1 / b; h = d
    for i in range(1, 2000):
        an = -i * (i - a); b += 2
        d = an * d + b; d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c; c = 1e-300 if abs(c) < 1e-300 else c
        d = 1 / d; de = d * c; h *= de
        if abs(de - 1) < 1e-15: break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def chi2_cdf(x, n):
    if x <= 0: return 0.0
    a, xx = n / 2.0, x / 2.0
    return _gser(a, xx) if xx < a + 1 else 1 - _gcf(a, xx)


def chi2_sf(x, n): return 1 - chi2_cdf(x, n)


def chi2_ppf(q, n):
    lo, hi = 0.0, 10.0 + 10 * n
    for _ in range(200):
        mid = (lo + hi) / 2
        if chi2_cdf(mid, n) < q: lo = mid
        else: hi = mid
    return (lo + hi) / 2


for n, ref in ((1, 3.841), (4, 9.488), (10, 18.307), (27, 40.113)):
    assert abs(chi2_ppf(0.95, n) - ref) < 0.002, (n, chi2_ppf(0.95, n))
print('chi-square quantile self-check (df 1,4,10,27 at 0.95 = 3.841, 9.488, 18.307, 40.113): ok [measured]')

# ================================================================ SECTION 1: the observation, re-read from its own output
print('\n=== 1. the observation (parsed from p8-aaa-diesel-d-forward-2026-12-24.out.txt) ===')
rows = []
zlist = {}
for ln in open(os.path.join(ROOT, 'research/notes/p8-aaa-diesel-d-forward-2026-12-24.out.txt')):
    m = re.match(r'(gas|diesel)\s+DEC(\d\d)\s+\w+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+[|]\s+([+-][\d.]+)\s+([+-][\d.]+)\s+\(sd ([\d.]+)c, (\d) rungs\)', ln)
    if m:
        s, d, lead, cen, pr, last, naive, e, en, sd, nr = m.groups()
        rows.append(dict(series=s, day=int(d), lead=float(lead), centre=float(cen), print_=float(pr), last=float(last), err=float(e), err_naive=float(en), sd=float(sd), rungs=int(nr)))
    m = re.search(r'z=\(centre-print\)/fit sd: \[([^\]]+)\]', ln)
    if m:
        zlist['gas' if 'gas' not in zlist else 'diesel'] = [float(x) for x in m.group(1).split(',')]
for s in ('gas', 'diesel'):
    rs = [r for r in rows if r['series'] == s]
    z = zlist[s]
    assert len(z) == len(rs)
    for r, zz in zip(rs, z):
        r['z'] = zz
        assert abs(r['err'] / r['sd'] - zz) < 0.03, (r, zz)        # printed z agrees with err/sd to rounding
    rms = lambda v: math.sqrt(sum(x * x for x in v) / len(v))
    z2 = [x * x for x in z]
    print(f"{s}: n={len(rs)} rms centre err {rms([r['err'] for r in rs]):.2f}c vs naive {rms([r['err_naive'] for r in rs]):.2f}c [measured]; "
          f"z = {z}; z^2 = {[round(x, 2) for x in z2]}; mean z^2 = {sum(z2) / len(z2):.2f} [measured]")
    dates = [r['day'] for r in rs]
    ex = [x for x, d in zip(z2, dates) if d != 22]
    print(f"   leave 12-22 out: n={len(ex)} mean z^2 = {sum(ex) / len(ex):.2f} [measured]")
    # calibrated-ladder floor: the print is a 0.5c bracket (uniform, sd 0.5/sqrt(12) = 0.144c); a perfectly calibrated ladder then shows
    floor = [1 + (0.5 / math.sqrt(12)) ** 2 / r['sd'] ** 2 for r in rs]
    print(f"   expected mean z^2 of a CALIBRATED ladder given bracket noise 0.144c: {sum(floor) / len(floor):.2f} (per event {[round(x, 2) for x in floor]}) [measured arithmetic]")
    for h0 in (1.0, 1.5):
        T = sum(z2) / h0
        print(f"   one-sided chi-square p for H0 E[z^2]={h0}: T={T:.2f} on {len(z2)} df -> p={chi2_sf(T, len(z2)):.3f}; "
              f"without 12-22: T={sum(ex) / h0:.2f} on {len(ex)} df -> p={chi2_sf(sum(ex) / h0, len(ex)):.3f} [measured; Gaussian-z assumption, 12-22 gas+diesel are one cluster]")
for s_ in ('gas', 'diesel'):
    rs_ = [r for r in rows if r['series'] == s_]
    e_last = [r['last'] - r['print_'] for r in rs_]
    print(f"{s_}: a second benchmark, the PREVIOUS PRINT (random walk): errors {[round(x, 2) for x in e_last]} rms {math.sqrt(sum(x * x for x in e_last) / len(e_last)):.2f}c "
          f"vs ladder centre {math.sqrt(sum(r['err'] ** 2 for r in rs_) / len(rs_)):.2f}c vs trend-naive {math.sqrt(sum(r['err_naive'] ** 2 for r in rs_) / len(rs_)):.2f}c [measured from the forward .out.txt columns]")
# date-level (gas and diesel of one date are one cluster: average within the date, as OVERREACT-838 does)
bydate = {}
for r in rows: bydate.setdefault(r['day'], []).append(r['z'] ** 2)
dl = {d: sum(v) / len(v) for d, v in sorted(bydate.items())}
print('date-level z^2 (gas and diesel of one date averaged) [measured]:', {f'12-{d}': round(v, 2) for d, v in dl.items()},
      f"mean over {len(dl)} dates = {sum(dl.values()) / len(dl):.2f}; leave 12-22 out = {sum(v for d, v in dl.items() if d != 22) / (len(dl) - 1):.2f}; "
      f"median = {sorted(dl.values())[len(dl) // 2 - 1] / 2 + sorted(dl.values())[len(dl) // 2] / 2:.2f}")
print('   OVERREACT-838 date-level mean on 12-21..12-23 was 3.96 (its out.txt, V0); adding 12-24 moves it to the figure above [measured]')
# the naive comparison per event
print('centre error vs naive (trend) error per event, cents [measured]:')
for r in rows:
    print(f"   {r['series']:6s} 12-{r['day']}  centre {r['err']:+.2f}  naive {r['err_naive']:+.2f}  lead {r['lead']:.1f}h  sd {r['sd']:.2f}c  z {r['z']:+.2f}")
r22 = [r for r in rows if r['day'] == 22]
print('on the 12-22 turn day the centre missed as badly as the naive trend: gas %+.2f vs %+.2f, diesel %+.2f vs %+.2f [measured]' %
      (r22[0]['err'], r22[0]['err_naive'], r22[1]['err'], r22[1]['err_naive']))

# ================================================================ SECTION 2: economics on the open 12-25 ladders
snaps = sorted(glob.glob(os.path.join(ROOT, 'data/snaps/*/*.json.gz')))
frame_path = os.path.join(ROOT, sys.argv[1]) if len(sys.argv) > 1 else snaps[-1]
print(f"\n=== 2. economics (model-conditional, NOT a measurement of edge) ===\nnewest frame on disk at run time: {os.path.relpath(snaps[-1], ROOT)}; frame used: {os.path.relpath(frame_path, ROOT)} [measured]")
fr = json.load(gzip.open(frame_path, 'rt'))
print('frame time', datetime.datetime.utcfromtimestamp(fr['ts']).strftime('%Y-%m-%d %H:%MZ'), '[measured]')

EV = {'KXAAAGASD': 'K:KXAAAGASD-26DEC25', 'KXDIESELD': 'K:KXDIESELD-26DEC25'}
KS = (1.0, 1.4, 1.8)


def ladder(series):
    out = []
    for m in fr['markets']:
        if m['event'] == EV[series] and m.get('status', 'active') == 'active':
            out.append(dict(K=m['strike']['floor'], yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0,
                            close=m['close']))
    return sorted(out, key=lambda r: r['K'])


def probit_fit(L, lo, hi, spread, minr):
    pts = []
    for r in L:
        if r['yb'] is None or r['ya'] is None: continue
        mid = round((r['yb'] + r['ya']) / 2, 4); sp = round(r['ya'] - r['yb'], 4)
        if lo < mid < hi and sp <= spread: pts.append((r['K'], mid))
    if len(pts) < minr: return None, len(pts), pts
    xs = [N.inv_cdf(1 - m) for _, m in pts]; ys = [k for k, _ in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    res = [y - (my - s * mx) - s * x for x, y in zip(xs, ys)]
    return dict(centre=(my - s * mx) * 100, sd=s * 100, n=len(pts), resid_rms=100 * math.sqrt(sum(e * e for e in res) / len(res))), len(pts), pts


def pyes(K, centre, sd, k):  # all in cents; YES iff print > K
    return 1 - N.cdf((K * 100 - centre) / (k * sd))


def cap_contracts(p):
    """largest C with C*p + fee(p,C) <= CAP_USD (worst-case loss of a long = its full cost incl. fee)"""
    c = int(CAP_USD / p)
    while c > 0 and c * p + fee_usd(p, c) > CAP_USD + 1e-9: c -= 1
    return c


def legs(L, fitr, k):
    """every executable taker leg held to settlement: YES at the ask, NO at 1-yes_bid; EV in cents per contract net of the 100-lot fee.
    ev_mid = the same leg if the ladder itself were right (P = the rung's own mid): minus the half-spread and the fee."""
    out = []
    for r in L:
        P = pyes(r['K'], fitr['centre'], fitr['sd'], k)
        mid = (r['yb'] + r['ya']) / 2 if (r['yb'] is not None and r['ya'] is not None) else None
        if r['ya'] is not None:
            out.append(dict(K=r['K'], side='YES@ask', px=r['ya'], size=r['yas'], P=P, fee=fee_cpc(r['ya']), ev=100 * (P - r['ya']) - fee_cpc(r['ya']),
                            ev_mid=None if mid is None else 100 * (mid - r['ya']) - fee_cpc(r['ya'])))
        if r['yb'] is not None:
            pn = round(1 - r['yb'], 4)
            out.append(dict(K=r['K'], side='NO@1-bid', px=pn, size=r['ybs'], P=P, fee=fee_cpc(pn), ev=100 * (r['yb'] - P) - fee_cpc(pn),
                            ev_mid=None if mid is None else 100 * (r['yb'] - mid) - fee_cpc(pn)))
    return out


def leg_tag(leg):
    """band by the model P(YES) at k=1.0 (not by any outcome): extreme < 2% from 0/1, shoulder 2-35%, core 35-65%; underdog = the leg wins with prob < 0.5 at k=1.0"""
    q = min(leg['P'], 1 - leg['P'])
    band = 'extreme' if q < 0.02 else ('shoulder' if q < 0.35 else 'core')
    win = leg['P'] if leg['side'] == 'YES@ask' else 1 - leg['P']
    return band, ('underdog' if win < 0.5 else 'favourite')


FITS = {'STRICT': (0.04, 0.96, 0.04, 3), 'RELAXED': (0.02, 0.98, 0.08, 3)}
RESULTS = {}
for series in EV:
    L = ladder(series)
    print(f"\n--- {series} {EV[series]} : {len(L)} open rungs, close {datetime.datetime.utcfromtimestamp(L[0]['close']).strftime('%m-%d %H:%MZ')} [measured]")
    for r in L:
        print(f"    K {r['K']:.3f}  yes bid {r['yb']} (size {r['ybs']:.0f})  ask {r['ya']} (size {r['yas']:.0f})")
    for name, (lo, hi, sp, mr) in FITS.items():
        f, nq, pts = probit_fit(L, lo, hi, sp, mr)
        tag = 'as specified' if name == 'STRICT' else 'declared before any EV was computed; used only where STRICT cannot fit'
        if f is None:
            print(f"  fit {name} ({tag}): mid in ({lo},{hi}), spread <= {sp}, >= {mr} rungs: UNAVAILABLE, {nq} qualifying rung(s) {pts} [measured]")
            continue
        print(f"  fit {name} ({tag}): mid in ({lo},{hi}), spread <= {sp}: {f['n']} rungs {pts} -> centre {f['centre']:.2f}c, sd {f['sd']:.3f}c, OLS residual rms {f['resid_rms']:.3f}c [measured]")
        RESULTS[(series, name)] = (L, f)

use = {}
for series in EV:
    use[series] = ('STRICT' if (series, 'STRICT') in RESULTS else 'RELAXED') if ((series, 'STRICT') in RESULTS or (series, 'RELAXED') in RESULTS) else None
    print(f"fit used for {series}: {use[series]}")
# for transparency also run diesel on RELAXED (STRICT is the one asked for; RELAXED shown as a sensitivity)
SENS = [(s, n) for (s, n) in RESULTS if n != use[s]]

summ = {}


def run_table(series, fname):
    L, f = RESULTS[(series, fname)]
    print(f"\n##### {series} fit {fname}: centre {f['centre']:.2f}c sd {f['sd']:.3f}c  (k multiplies sd, centre unchanged) #####")
    byk = {k: legs(L, f, k) for k in KS}
    print('  per-leg net EV, cents per contract, held to settlement, fee for a 100-lot order. YES@ask buys YES at the ask; NO@1-bid buys NO at 1-YES bid.')
    print('  EV_mid = the same leg if the LADDER is right (P = rung mid) = minus half-spread minus fee.')
    print('  strike  side      price   size  fee_c | model P(YES) k=1.0/1.4/1.8 | EV_c k=1.0   k=1.4   k=1.8 | EV_mid | band/leg(by k=1.0 P)')
    for i in range(len(byk[1.0])):
        a = [byk[k][i] for k in KS]
        a[0]['band'], a[0]['type'] = leg_tag(a[0])
        em = 'n/a' if a[0]['ev_mid'] is None else f"{a[0]['ev_mid']:+6.2f}"
        print(f"  {a[0]['K']:.3f}  {a[0]['side']:9s} {a[0]['px']:.2f} {a[0]['size']:6.0f}  {a[0]['fee']:.2f} |  {a[0]['P']:.3f} {a[1]['P']:.3f} {a[2]['P']:.3f}   | {a[0]['ev']:+7.2f} {a[1]['ev']:+7.2f} {a[2]['ev']:+7.2f} | {em:>6s} | {a[0]['band']}/{a[0]['type']}")
    print('  [measured arithmetic given the fit]')
    for k in KS:
        best = max(byk[k], key=lambda x: x['ev'])
        npos = sum(1 for x in byk[k] if x['ev'] > 0)
        print(f"  k={k}: best leg by EV/contract: K {best['K']:.3f} {best['side']} @ {best['px']:.2f} (displayed size {best['size']:.0f}) EV {best['ev']:+.2f}c; legs with EV>0: {npos} of {len(byk[k])} [measured]")
    # sign pattern: gain from k=1.0 to 1.8 by group
    print('  mean EV change k=1.0 -> 1.8 (cents/contract) and mean EV at k=1.0 / 1.8, by leg type and band [measured]:')
    for ty in ('underdog', 'favourite'):
        for bd in ('extreme', 'shoulder', 'core'):
            g = [i for i in range(len(byk[1.0])) if byk[1.0][i]['type'] == ty and byk[1.0][i]['band'] == bd]
            if g:
                print(f"     {ty:9s} {bd:8s} n={len(g):2d}: change {sum(byk[1.8][i]['ev'] - byk[1.0][i]['ev'] for i in g) / len(g):+6.2f}c   EV@1.0 {sum(byk[1.0][i]['ev'] for i in g) / len(g):+6.2f}c   EV@1.8 {sum(byk[1.8][i]['ev'] for i in g) / len(g):+6.2f}c")
    # capacity-aware best leg per k: maximise dollars at min(cap contracts, displayed size)
    def usd(leg, k_leg, C):
        if C <= 0: return 0.0
        pp = k_leg['P']
        return C * ((pp - leg['px']) if leg['side'] == 'YES@ask' else ((1 - pp) - leg['px'])) - fee_usd(leg['px'], C)
    print(f"  worst-case-loss cap ${CAP_USD:,.0f} per market (0.5% of $100,000, FUND.md s5; a long's worst loss = its cost + fee):")
    for sel in ('best EV per contract at k=1.8', 'best dollars at k=1.8 after the displayed-size limit'):
        if sel.startswith('best EV'):
            i = max(range(len(byk[1.8])), key=lambda j: byk[1.8][j]['ev'])
        else:
            i = max(range(len(byk[1.8])), key=lambda j: usd(byk[1.0][j], byk[1.8][j], int(min(cap_contracts(byk[1.0][j]['px']), byk[1.0][j]['size']))))
        b = byk[1.0][i]; px = b['px']; Ccap = cap_contracts(px); Cdep = int(min(Ccap, b['size']))
        print(f"   [{sel}] K {b['K']:.3f} {b['side']} at {px:.2f}: cap = {Ccap:,} contracts (cost ${Ccap * px:,.2f} + fee ${fee_usd(px, Ccap):,.2f}); displayed size {b['size']:,.0f} -> depth-limited {Cdep:,}")
        for k in KS:
            for lab, C in (('cap-sized', Ccap), ('depth-limited', Cdep)):
                print(f"       k={k}: {lab:13s} {C:>7,} contracts: model net ${usd(b, byk[k][i], C):+10,.2f}   fee paid ${fee_usd(px, C):,.2f}"
                      + ('' if b['ev_mid'] is None else f"   if the ladder is right (P=mid): ${C * b['ev_mid'] / 100:+,.2f}") + '  [model-conditional]')
        summ[(series, fname, sel)] = (b, Ccap, Cdep)


for series in EV:
    if use[series]:
        run_table(series, use[series])
for (series, fname) in SENS:
    run_table(series, fname)

# ---- the one datum already fixed before its print: 12-25 centre/sd at the first strict-fit frame at lead >= 12 h (print posts about 10-15Z on 12-25)
print('\n12-25 events: first strict (>=3 rungs) fit at lead >= 12 h, recorded BEFORE the 12-25 print exists (to be scored as z = (centre - print)/sd) [measured]')
for series in EV:
    done = False
    for f_ in snaps:
        d_ = json.load(gzip.open(f_, 'rt'))
        L_ = sorted([dict(K=m['strike']['floor'], yb=m.get('yb'), ya=m.get('ya'), close=m['close']) for m in d_['markets'] if m['event'] == EV[series]], key=lambda r: r['K'])
        if not L_ or (L_[0]['close'] - d_['ts']) / 3600 < 12: continue
        fr_, nq_, _ = probit_fit(L_, 0.04, 0.96, 0.04, 3)
        if fr_:
            print(f"   {series} 12-25: frame {os.path.relpath(f_, ROOT)} lead {(L_[0]['close'] - d_['ts']) / 3600:.1f} h centre {fr_['centre']:.2f}c sd {fr_['sd']:.3f}c rungs {fr_['n']}")
            done = True; break
    if not done: print(f"   {series} 12-25: no strict fit yet at lead >= 12 h")

# ================================================================ SECTION 3: forward test
print('\n=== 3. what would test it ===')
H0 = 1.5
print(f"H0: E[z^2] = {H0} per event (z = (centre - print)/fitted sd, one z per event); statistic T = sum z^2 / {H0} ~ chi-square(n) when z ~ N(0, s^2) with s^2 = {H0}; reject if T > chi2_0.95(n). [asserted design]")
print('critical mean z^2 needed to reject H0 at p<0.05, by n (chi-square, Gaussian z) [measured]:')
print('   n:    ' + ' '.join(f'{n:6d}' for n in (3, 4, 7, 10, 12, 15, 20, 23, 27, 30, 40)))
print('   mean: ' + ' '.join(f'{H0 * chi2_ppf(0.95, n) / n:6.2f}' for n in (3, 4, 7, 10, 12, 15, 20, 23, 27, 30, 40)))


def power(n, s1, h0=H0, a=0.05):
    return chi2_sf(chi2_ppf(1 - a, n) * h0 / s1, n)


def n_for(s1, pw, h0=H0):
    for n in range(1, 2000):
        if power(n, s1, h0) >= pw: return n
    return None


print('events n needed for power, one-sided p<0.05, H0 E[z^2]=1.5, if the TRUE E[z^2] is s1 (z Gaussian; one z per date) [measured]:')
print('   true E[z^2]   n for 80% power   n for 90% power   power at n=23   power at n=15   power at n=8')
for s1 in (1.75, 2.0, 2.5, 3.0, 3.4, 4.0):
    print(f"   {s1:11.2f}   {n_for(s1, 0.8):15d}   {n_for(s1, 0.9):15d}   {power(23, s1):13.2f}   {power(15, s1):13.2f}   {power(8, s1):12.2f}")
print(f"size check: probability to reject when E[z^2]=1.0 (the ladder is calibrated) at n=23: {power(23, 1.0):.4f}; when E[z^2]=1.5: {power(23, 1.5):.3f} [measured]")

# heavy tails: z ~ scaled Student t5 (the observed z^2 has one dominant event)
rng = random.Random(20261224)


def draw_t(df, s2):
    g = rng.gauss(0, 1); c = rng.gammavariate(df / 2, 2)
    return g / math.sqrt(c / df) * math.sqrt(s2 * (df - 2) / df)


print('Monte Carlo (seeded 20261224, 20,000 runs): same chi-square rule when z is a scaled Student-t5 (heavier tails) [measured]:')
for n in (15, 23):
    crit = H0 * chi2_ppf(0.95, n)
    res = {}
    for s2 in (1.0, 1.5, 2.5, 3.4):
        rej = sum(1 for _ in range(20000) if sum(draw_t(5, s2) ** 2 for _ in range(n)) > crit)
        res[s2] = rej / 20000
    print(f"   n={n}: P(reject) at E[z^2]=1.0 {res[1.0]:.3f}, 1.5 {res[1.5]:.3f} (nominal 0.05), 2.5 {res[2.5]:.3f}, 3.4 {res[3.4]:.3f}")

# calendar
first, last = datetime.date(2026, 12, 25), datetime.date(2027, 1, 20)
alld = [first + datetime.timedelta(i) for i in range((last - first).days + 1)]
hol = [d for d in alld if d <= datetime.date(2026, 12, 28)]
pooled = [d for d in alld if d > datetime.date(2026, 12, 28)]
print(f"\nD events dated 2026-12-25 .. 2027-01-20 per series (one per calendar day, if listed daily [asserted: 12-25 is already listed]): {len(alld)} [measured arithmetic]")
print(f"   of which tagged holiday-week 12-25..12-28 by OVERREACT-838 (reported apart, not pooled): {len(hol)}; pooled confirmatory dates 12-29..01-20: {len(pooled)} [measured arithmetic]")
print(f"   dates already observed 12-21..12-24 (they raised the hypothesis, so they are NOT confirmatory): 4 (gas 4, diesel 3) [measured]")
print(f"   including the 01-21 event (print about 10-15Z on 01-21, so only if the test is run that afternoon): {len(alld) + 1} [measured arithmetic]")
d15 = [datetime.date(2026, 12, 21) + datetime.timedelta(i) for i in range(40)]
cnt, k15 = 0, None
for d in d15:
    if not (datetime.date(2026, 12, 25) <= d <= datetime.date(2026, 12, 28)):
        cnt += 1
        if cnt == 15: k15 = d
print(f"   OVERREACT-838's K1 arms at the 15th scored non-holiday date counting 12-21: {k15} (12-21..12-24 are dates 1-4) [measured arithmetic]")

# fit availability so far: how often does a >=3-rung strict fit exist at lead >= 12 h (the rule 838 uses) in the recorded events
print('\nstrict (>=3 rungs) fit availability by event at some frame with lead >= 12 h, from data/snaps [measured]:')
ev = {}
for f in snaps:
    d = json.load(gzip.open(f, 'rt'))
    for m in d['markets']:
        if m['series'] in EV and m.get('yb') is not None and m.get('ya') is not None:
            ev.setdefault((m['series'], m['event']), {}).setdefault(d['ts'], []).append(dict(K=m['strike']['floor'], yb=m['yb'], ya=m['ya'], close=m['close']))
avail = {}
for (s, e), frs in sorted(ev.items(), key=lambda kv: (kv[0][1][-5:], kv[0][0])):
    ok = 0; tot = 0
    for ts, L in frs.items():
        if (L[0]['close'] - ts) / 3600 >= 12:
            tot += 1
            f, nq, _ = probit_fit(sorted(L, key=lambda r: r['K']), 0.04, 0.96, 0.04, 3)
            ok += f is not None
    avail.setdefault(s, []).append((e[-5:], ok, tot))
    print(f"   {s:10s} {e[-5:]}: {ok} of {tot} frames at lead >= 12 h have a strict >=3-rung fit")
for s, v in avail.items():
    has = sum(1 for _, ok, tot in v if ok > 0)
    print(f"   {s}: {has} of {len(v)} listed events have at least one fitted frame at lead >= 12 h (12-20 has no frame that early; 12-25 still open) [measured]")
