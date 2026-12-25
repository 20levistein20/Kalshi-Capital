#!/usr/bin/env python3
"""P3 KXNATGASD ladder calibration, researcher B. stdlib only, deterministic, read-only on data/.
Run from repo root:  python3 -I research/notes/p3-ladder-calibration-B-2026-12-25.py
Spec: research/notes/p3-ladder-calibration-B-2026-12-25.prereg.txt (written before outcomes were loaded)."""
import gzip, json, os, math, datetime, sys

SNAPS = 'data/snaps'
LEADS_H = [24, 12, 6, 3, 1]
DAYS = {'2026-12-21': 'KXNATGASD-26DEC2117', '2026-12-22': 'KXNATGASD-26DEC2217',
        '2026-12-23': 'KXNATGASD-26DEC2317', '2026-12-24': 'KXNATGASD-26DEC2417'}
FLOOR_P = 1e-4

# ---- SETTLE BRACKETS (K1 = highest yes rung, K2 = next rung up, result no), from the Kalshi connector.
# Filled in AFTER the pre-registration file was written.  None = UNVERIFIED.
SETTLE = {'2026-12-21': (3.130, 3.135),   # T3.130 yes, T3.135 no (connector get_market, status finalized)
          '2026-12-22': (3.160, 3.165),   # T3.160 yes, T3.165 no
          '2026-12-23': (3.175, 3.180),   # T3.175 yes, T3.180 no
          '2026-12-24': (3.100, 3.105)}   # T3.100 yes, T3.105 no
# ---- end settle block

def close_ts(day):
    return datetime.datetime.fromisoformat(day + 'T22:00:00+00:00').timestamp()

def load_frames():
    fr = []; defects = {'ok_false': 0, 'name_ts_mismatch': 0, 'unreadable': 0}
    for d in sorted(os.listdir(SNAPS)):
        p = os.path.join(SNAPS, d)
        if not os.path.isdir(p): continue
        for f in sorted(os.listdir(p)):
            try:
                j = json.load(gzip.open(os.path.join(p, f)))
            except Exception:
                defects['unreadable'] += 1; continue
            if not j.get('ok'):
                defects['ok_false'] += 1; continue
            ts = j['ts']
            try:
                hh, mm = int(f[:2]), int(f[2:4])
                nm = datetime.datetime.fromisoformat(d + 'T00:00:00+00:00').timestamp() + hh * 3600 + mm * 60
                if abs(nm - ts) > 600: defects['name_ts_mismatch'] += 1
            except Exception:
                pass
            fr.append((ts, d + '/' + f, j))
    fr.sort(key=lambda x: x[0])
    return fr, defects

def pav_nonincreasing(vals):
    # isotonic non-increasing fit, equal weights: negate to non-decreasing
    blocks = []  # [sum, count]
    for v in [-x for x in vals]:
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            b = blocks.pop(); blocks[-1][0] += b[0]; blocks[-1][1] += b[1]
    out = []
    for s, c in blocks: out += [-(s / c)] * c
    return out

class Cdf:
    def __init__(self, ks, F):
        self.k = ks; self.F = F
    def __call__(self, x):
        k, F = self.k, self.F
        if x < k[0]: return 0.0
        if x >= k[-1]: return 1.0 if x > k[-1] else F[-1]   # right-continuous: F(k_max) fitted value, 1 above
        # k[0] <= x < k[-1]
        lo, hi = 0, len(k) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            if k[m] <= x: lo = m
            else: hi = m
        t = (x - k[lo]) / (k[hi] - k[lo])
        return F[lo] + t * (F[hi] - F[lo])
    def quantile(self, q):
        k, F = self.k, self.F
        # inf and sup of {K: F(K)=q}; segments linear
        inf = None; sup = None
        for i in range(len(k) - 1):
            a, b = F[i], F[i + 1]
            if a == b:
                if a == q:
                    inf = k[i] if inf is None else min(inf, k[i]); sup = k[i + 1] if sup is None else max(sup, k[i + 1])
            elif min(a, b) <= q <= max(a, b):
                x = k[i] + (q - a) / (b - a) * (k[i + 1] - k[i])
                inf = x if inf is None else min(inf, x); sup = x if sup is None else max(sup, x)
        return 0.5 * (inf + sup)

def build(frame, event, spread_max=0.10, min_size=None, dfx=None):
    """returns (Cdf or None, reason, nusable)"""
    rungs = {}
    raw = []
    for m in frame['markets']:
        if m.get('series') != 'KXNATGASD' or m.get('event') != 'K:' + event: continue
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or st.get('floor') is None: continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None:
            if dfx is not None: dfx['null_quote'] += 1
            continue
        if ya < yb:
            if dfx is not None: dfx['crossed'] += 1
            continue
        K = float(st['floor'])
        if K in rungs:
            if dfx is not None: dfx['dup_strike'] += 1
            continue
        mid = 0.5 * (yb + ya)
        raw.append((K, mid))
        if ya - yb > spread_max + 1e-12: continue
        if not (0.03 < mid < 0.97): continue
        if min_size is not None and ((m.get('ybs') or 0) < min_size or (m.get('yas') or 0) < min_size): continue
        rungs[K] = (mid, m.get('ybs'), m.get('yas'))
    if dfx is not None:
        rs = sorted(raw); mx = 0.0; viol = 0
        for a, b in zip(rs, rs[1:]):
            if b[1] > a[1] + 1e-12: viol += 1; mx = max(mx, b[1] - a[1])
        dfx['mono_viol_pairs'] += viol; dfx['mono_viol_max'] = max(dfx['mono_viol_max'], mx)
        dfx['rungs_total'] += len(raw)
        for K, (mid, bs, as_) in rungs.items():
            if (bs is not None and bs < 1) or (as_ is not None and as_ < 1): dfx['dust_usable'] += 1
            dfx['usable_total'] += 1
    if len(raw) == 0: return None, 'no rungs for event', 0
    if len(rungs) < 4: return None, 'lt4 usable', len(rungs)
    ks = sorted(rungs)
    s = pav_nonincreasing([rungs[k][0] for k in ks])
    F = [1 - x for x in s]
    if not (F[0] <= 0.25 and F[-1] >= 0.75): return None, 'no 25-75 span', len(rungs)
    return Cdf(ks, F), 'ok', len(rungs)

def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))

def lg(p, cnt):
    if p < FLOOR_P: cnt[0] += 1; p = FLOOR_P
    return math.log(p)

def hh_centre(frame):
    p = (frame.get('perps') or {}).get('P:KXHHGASFUTURE')
    if not p or p.get('open') != 1 or p.get('ref') is None or not p.get('cs'): return None
    return p['ref'] / p['cs']

def pick_frame(frames, t):
    best = None
    for ts, name, j in frames:
        if ts <= t: best = (ts, name, j)
        else: break
    if best and t - best[0] <= 25 * 60: return best
    return None

def binom_two_sided(k, n, p=0.4):
    pm = [math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    return min(1.0, sum(x for x in pm if x <= pm[k] + 1e-15))

def run_variant(label, frames, spread_max, min_size, verbose_defects=False):
    print('=' * 100); print('VARIANT', label, 'spread<=%.2f' % spread_max, 'min_size', min_size)
    dfx = {'null_quote': 0, 'crossed': 0, 'dup_strike': 0, 'mono_viol_pairs': 0, 'mono_viol_max': 0.0,
           'rungs_total': 0, 'dust_usable': 0, 'usable_total': 0}
    rows = []
    hdr = '%-10s %-4s %-14s %4s %7s %7s %6s %6s %6s %7s %7s %6s %8s %8s %8s %8s' % (
        'day', 'lead', 'frame', 'nrg', 'median', 'sd', 'PIT', 'z', 'zperp', 'hhctr', 'lag_m', 'floor', 'L_ladder', 'L_N125', 'L_N080', 'L_N100')
    print(hdr)
    for day, ev in DAYS.items():
        br = SETTLE.get(day)
        T = close_ts(day)
        for L in LEADS_H:
            t = T - L * 3600
            fr = pick_frame(frames, t)
            if fr is None:
                print('%-10s %-4s MISSING (no frame within 25 min)' % (day, '%dh' % L)); continue
            ts, name, j = fr
            cdf, why, nr = build(j, ev, spread_max, min_size, dfx)
            if cdf is None:
                print('%-10s %-4s %-14s MISSING (%s, usable=%d)' % (day, '%dh' % L, name, why, nr)); continue
            med = cdf.quantile(0.5); sd = (cdf.quantile(0.75) - cdf.quantile(0.25)) / 1.349
            hh = hh_centre(j)
            if br is None:
                print('%-10s %-4s %-14s nrg=%d median=%.4f sd=%.4f hh=%s (UNVERIFIED settle; no scores)' % (day, '%dh' % L, name, nr, med, sd, hh)); continue
            K1, K2 = br; m = 0.5 * (K1 + K2)
            pit = 0.5 * (cdf(K1) + cdf(K2))
            z = (m - med) / sd
            zp = (m - hh) / sd if hh is not None else None
            cnt = [0]
            Ll = lg(cdf(K2) - cdf(K1), cnt)
            def Ln(c, s): return lg(Phi((K2 - c) / s) - Phi((K1 - c) / s), cnt)
            L125 = Ln(med, 1.25 * sd); L080 = Ln(med, 0.8 * sd); L100 = Ln(med, sd)
            rows.append(dict(day=day, lead=L, pit=pit, z=z, zp=zp, Ll=Ll, L125=L125, L080=L080, L100=L100, med=med, sd=sd, hh=hh, m=m, fl=cnt[0]))
            print('%-10s %-4s %-14s %4d %7.4f %7.4f %6.3f %6.2f %6s %7s %7.1f %6d %8.3f %8.3f %8.3f %8.3f' % (
                day, '%dh' % L, name, nr, med, sd, pit, z, ('%.2f' % zp) if zp is not None else 'n/a',
                ('%.4f' % hh) if hh is not None else 'n/a', (t - ts) / 60, cnt[0], Ll, L125, L080, L100))
    # pooled
    print('-' * 100); print('POOLED per lead (n = days with a usable frame; days are the independent unit)')
    print('%-6s %3s %7s %7s %7s %9s %9s %6s | %4s %7s %7s' % ('lead', 'n', 'meanz', 'rmsz', 'meanPIT', 'tail(.2/.8)', 'exp', 'binom_p', 'n_pp', 'mean_zp', 'rms_zp'))
    groups = [(('%dh' % L), [r for r in rows if r['lead'] == L]) for L in LEADS_H] + [('ALL*', rows)]
    for lab, rs in groups:
        n = len(rs)
        if n == 0: print('%-6s %3d' % (lab, 0)); continue
        mz = sum(r['z'] for r in rs) / n; rz = math.sqrt(sum(r['z'] ** 2 for r in rs) / n)
        mp = sum(r['pit'] for r in rs) / n
        tail = sum(1 for r in rs if r['pit'] < 0.2 or r['pit'] > 0.8)
        zps = [r['zp'] for r in rs if r['zp'] is not None]
        npp = len(zps)
        mzp = sum(zps) / npp if npp else float('nan'); rzp = math.sqrt(sum(x * x for x in zps) / npp) if npp else float('nan')
        print('%-6s %3d %7.2f %7.2f %7.3f %9d %9.1f %6.3f | %4d %7.2f %7.2f' % (lab, n, mz, rz, mp, tail, 0.4 * n, binom_two_sided(tail, n), npp, mzp, rzp))
    print('perp ref/cs minus ladder median (basis check), per cell:', ', '.join('%s %dh %+.3f' % (r['day'][5:], r['lead'], r['hh'] - r['med']) for r in rows if r['hh'] is not None))
    print('* ALL stacks (day,lead) cells that share days; NOT independent; descriptive only.')
    print('-' * 100); print('LOG SCORES (sum over cells; higher is better)  width-edge test: N125 vs N080')
    print('%-6s %3s %9s %9s %9s %9s | %s' % ('lead', 'n', 'ladder', 'N1.25sd', 'N0.80sd', 'N1.00sd', 'better(N125 vs N080); wins N125/N080 per cell; floor hits'))
    for lab, rs in groups:
        n = len(rs)
        if n == 0: continue
        S = {k: sum(r[k] for r in rs) for k in ('Ll', 'L125', 'L080', 'L100')}
        w125 = sum(1 for r in rs if r['L125'] > r['L080']); w080 = sum(1 for r in rs if r['L080'] > r['L125'])
        print('%-6s %3d %9.3f %9.3f %9.3f %9.3f | %s ; %d/%d ; floors %d' % (lab, n, S['Ll'], S['L125'], S['L080'], S['L100'],
              'N125' if S['L125'] > S['L080'] else 'N080', w125, w080, sum(r['fl'] for r in rs)))
    print('PER DAY (sum over its available leads):')
    for day in DAYS:
        rs = [r for r in rows if r['day'] == day]
        if not rs: continue
        S = {k: sum(r[k] for r in rs) for k in ('Ll', 'L125', 'L080', 'L100')}
        print('  %s cells=%d ladder=%.3f N1.25=%.3f N0.80=%.3f N1.00=%.3f better(125 vs 080)=%s ladder_vs_best_normal=%s' % (
            day, len(rs), S['Ll'], S['L125'], S['L080'], S['L100'], 'N125' if S['L125'] > S['L080'] else 'N080',
            'ladder' if S['Ll'] >= max(S['L125'], S['L080']) else 'normal'))
    print('DEFECT COUNTS in the frames actually used (event rungs):', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in dfx.items()})
    return rows

def power():
    za, zb = 1.6449, 0.8416
    print('=' * 100); print('POWER (independent days needed; one-sided alpha 5%, power 80%)')
    for r in (1.2, 0.8):
        r2 = r * r
        n1 = ((za * math.sqrt(2) + zb * math.sqrt(2) * r2) / (r2 - 1)) ** 2
        n2 = ((za + zb) / (math.sqrt(2) * abs(math.log(r)))) ** 2 + 1
        print('  r=%.1f  n(mean z^2, normal)= %.1f -> %d days ; cross-check log-sd approx %.1f -> %d days' % (r, n1, math.ceil(n1), n2, math.ceil(n2)))
    print('  formula: n = ((z_a*sqrt2 + z_b*sqrt2*r^2)/(r^2-1))^2, z_a=1.6449, z_b=0.8416 (H0 var(z^2)=2, H1 var=2 r^4)')

def diagnostics(frames):
    """Why frames are MISSING: listed vs usable rungs, strike window, fitted F at the window edges (primary filter)."""
    print('=' * 100); print('FRAME DIAGNOSTICS (primary filter; descriptive; does not feed any statistic)')
    print('%-10s %-4s %-24s %6s %6s %6s %-17s %-13s %s' % ('day', 'lead', 'frame', 'listed', 'bothq', 'usable', 'usable strike lo-hi', 'F(lo)..F(hi)', 'status'))
    for day, ev in DAYS.items():
        T = close_ts(day)
        for L in LEADS_H:
            fr = pick_frame(frames, T - L * 3600)
            if fr is None: print('%-10s %-4s no frame within 25 min' % (day, '%dh' % L)); continue
            ts, name, j = fr
            listed = [m for m in j['markets'] if m.get('series') == 'KXNATGASD' and m.get('event') == 'K:' + ev]
            bothq = [m for m in listed if m.get('yb') is not None and m.get('ya') is not None]
            cdf, why, nr = build(j, ev, 0.10, None, None)
            us = {}
            for m in bothq:
                mid = 0.5 * (m['yb'] + m['ya'])
                if m['ya'] >= m['yb'] and m['ya'] - m['yb'] <= 0.10 + 1e-12 and 0.03 < mid < 0.97: us[float(m['strike']['floor'])] = mid
            if us:
                ks = sorted(us); F = [1 - x for x in pav_nonincreasing([us[k] for k in ks])]
                rng = '%.3f-%.3f' % (ks[0], ks[-1]); fr_ = '%.2f..%.2f' % (F[0], F[-1])
            else: rng = fr_ = '-'
            print('%-10s %-4s %-24s %6d %6d %6d %-17s %-13s %s' % (day, '%dh' % L, name, len(listed), len(bothq), len(us), rng, fr_, 'ok' if cdf else why))

def defects_global(frames, dglob):
    print('=' * 100); print('GLOBAL FRAME DEFECTS', dglob, 'frames loaded ok =', len(frames))
    # event coverage + perp staleness
    prev = None; run = 0; maxrun = 0; closed = 0; null_ref = 0; nonopen_run = 0
    for ts, name, j in frames:
        p = (j.get('perps') or {}).get('P:KXHHGASFUTURE')
        if not p: null_ref += 1; continue
        if p.get('open') != 1: closed += 1
        if p.get('ref') is None: null_ref += 1; continue
        if prev is not None and p['ref'] == prev: run += 1; maxrun = max(maxrun, run)
        else: run = 0
        prev = p['ref']
    print('  HH perp: frames with open!=1: %d ; ref null/absent: %d ; longest run of identical ref over consecutive frames: %d repeats' % (closed, null_ref, maxrun))
    gaps = [(b[0] - a[0]) / 60 for a, b in zip(frames, frames[1:])]
    print('  frame gaps (min): max %.1f, count >40min: %d, median %.1f' % (max(gaps), sum(1 for g in gaps if g > 40), sorted(gaps)[len(gaps) // 2]))

def main():
    frames, dglob = load_frames()
    defects_global(frames, dglob)
    rows = run_variant('PRIMARY (pre-registered)', frames, 0.10, None)
    power()
    diagnostics(frames)
    print('\n' + '#' * 100); print('EXPLORATORY VARIANTS (not part of verdict)')
    run_variant('EXPLORATORY E1 size>=5 both sides', frames, 0.10, 5)
    run_variant('EXPLORATORY E2 spread<=0.05', frames, 0.05, None)

if __name__ == '__main__':
    main()
