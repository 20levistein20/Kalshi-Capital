#!/usr/bin/env python3
"""Blind implementation of the P2 daily-print Brent-WTI spread prereg (2026-12-25).
Run from /home/claude/kalshi-capital:  python3 <this file>
Read-only: only panel.prints('data').  Variants other than PRIMARY are labelled EXPLORATORY."""
import sys, re, math, datetime as dt, collections
sys.path.insert(0, '/home/claude/kalshi-capital')
import numpy as np
from engine import panel

P = panel.prints('data')
PAT = re.compile(r'K:([A-Z]+)-(\d\d)([A-Z]{3})(\d\d)(\d\d)?$')


def parse(series_set):
    out = collections.defaultdict(list)   # (series, date) -> [(key, v, src)]
    for k, v in P.items():
        m = PAT.match(k)
        if not m or m.group(1) not in series_set:
            continue
        d = dt.datetime.strptime(m.group(2) + m.group(3) + m.group(4), '%y%b%d').date()
        out[(m.group(1), d)].append((k, float(v['v']), v.get('src')))
    return out


RAW = parse({'KXWTI', 'KXBRENTD', 'KXBRENTW', 'KXWTIW'})


def series_dict(name, dupe_report=None):
    r = {}
    for (s, d), lst in RAW.items():
        if s != name:
            continue
        vals = {x[1] for x in lst}
        if len(lst) > 1 and dupe_report is not None:
            dupe_report.append((name, d, [(x[0], x[1]) for x in lst], 'identical' if len(vals) == 1 else 'CONFLICT'))
        r[d] = lst[0][1]          # duplicates are identical (checked) -> keep first
    return r


DUPES = []
WTI = series_dict('KXWTI', DUPES)
BRD = series_dict('KXBRENTD', DUPES)
WTIW = series_dict('KXWTIW')
BRW = series_dict('KXBRENTW')


def build(brent, wti):
    ds = sorted(set(brent) & set(wti))
    return ds, np.array([brent[d] for d in ds]), np.array([wti[d] for d in ds])


# ---------------------------------------------------------------- core study
def iso(d):
    c = d.isocalendar()
    return (c[0], c[1])


def cluster_mean_se(c, wk):
    c = np.asarray(c, float)
    n = len(c)
    if n == 0:
        return float('nan'), float('nan'), 0, float('nan')
    m = c.mean()
    g = collections.defaultdict(float)
    for ci, w in zip(c, wk):
        g[w] += ci - m
    G = len(g)
    se = math.sqrt(sum(v * v for v in g.values())) / n
    se_c = se * math.sqrt(G / (G - 1)) if G > 1 else float('nan')
    return m, se, G, se_c


def cluster_slope(x, y, wk):
    x = np.asarray(x, float); y = np.asarray(y, float)
    xm, ym = x.mean(), y.mean()
    sxx = ((x - xm) ** 2).sum()
    b = ((x - xm) * (y - ym)).sum() / sxx
    a = ym - b * xm
    e = y - a - b * x
    g = collections.defaultdict(float)
    for xi, ei, w in zip(x - xm, e, wk):
        g[w] += xi * ei
    G = len(g)
    se = math.sqrt(sum(v * v for v in g.values())) / sxx
    return b, se, G


def study(dates, s, gap_max=None, label='PRIMARY', mid_override=None):
    """gap_max: dict h -> max calendar days (None = prereg literal: 5 for every h)."""
    N = len(s)
    if gap_max is None:
        gap_max = {1: 5, 3: 5, 5: 5}
    dev = np.full(N, np.nan); z = np.full(N, np.nan)
    for i in range(N):
        w = s[max(0, i - 20):i]          # up to 20 prior paired observations
        if len(w) >= 15:
            dev[i] = s[i] - w.mean()
            sd = w.std(ddof=1)
            z[i] = dev[i] / sd if sd > 0 else np.nan
    mid = dates[0] + (dates[-1] - dates[0]) / 2 if mid_override is None else mid_override
    res = {}
    for h in (1, 3, 5):
        f = np.full(N, np.nan); gap = np.full(N, -1)
        for i in range(N - h):
            g = (dates[i + h] - dates[i]).days
            gap[i] = g
            if g <= gap_max[h]:
                f[i] = s[i + h] - s[i]
        ok = ~np.isnan(dev) & ~np.isnan(f)
        wk_all = [iso(d) for d in dates]
        # slope of f on dev: all eligible days (no k filter)
        if ok.sum() >= 3:
            sl = cluster_slope(dev[ok], f[ok], [wk_all[i] for i in np.where(ok)[0]])
        else:
            sl = (float('nan'), float('nan'), 0)
        res[('slope', h)] = dict(n=int(ok.sum()), b=sl[0], se=sl[1], G=sl[2])
        res[('droppedgap', h)] = int(((~np.isnan(dev)) & np.isnan(f) & (np.arange(N) < N - h)).sum())
        for k in (1.0, 1.5, 2.0):
            sel = ok & (np.abs(z) >= k)
            idx = np.where(sel)[0]
            c = -np.sign(dev[idx]) * f[idx]
            wk = [wk_all[i] for i in idx]
            m, se, G, se_c = cluster_mean_se(c, wk)
            h1 = [ci for ci, i in zip(c, idx) if dates[i] <= mid]
            h2 = [ci for ci, i in zip(c, idx) if dates[i] > mid]
            res[(k, h)] = dict(n=len(idx), mean=m, se=se, se_c=se_c, G=G,
                               h1=(float(np.mean(h1)) if h1 else float('nan'), len(h1)),
                               h2=(float(np.mean(h2)) if h2 else float('nan'), len(h2)),
                               c=c, idx=idx, lcb=m - 1.28 * se if len(idx) else float('nan'))
    res['dev'] = dev; res['z'] = z; res['mid'] = mid
    return res


def print_table(res, title):
    print('\n=== %s ===  (halves split at %s: first half <= , second half >)' % (title, res['mid']))
    print('k    h |  n | mean c (bp) | clustSE | G wk | 1st half mean (n) | 2nd half mean (n) | LCB=m-1.28*SE | SE*sqrt(G/(G-1))')
    for k in (1.0, 1.5, 2.0):
        for h in (1, 3, 5):
            r = res[(k, h)]
            f = lambda x: 'nan' if x != x else '%.1f' % x
            print('%-4s %d | %2d | %11s | %7s | %4d | %9s (%2d)    | %9s (%2d)    | %13s | %s' % (
                k, h, r['n'], f(r['mean']), f(r['se']), r['G'], f(r['h1'][0]), r['h1'][1], f(r['h2'][0]), r['h2'][1],
                f(r['lcb']), f(r['se_c'])))
    for h in (1, 3, 5):
        r = res[('slope', h)]
        print('slope f(h=%d) on dev (all eligible days, no k filter): n=%d  b=%.3f  clustSE=%.3f  weeks=%d  | pairs dropped by gap>%s rule: %d'
              % (h, r['n'], r['b'], r['se'], r['G'], '5(or variant)', res[('droppedgap', h)]))


def decision(res):
    r = res[(2.0, 3)]
    ok1 = r['n'] > 0 and r['lcb'] >= 30
    ok2 = r['G'] >= 8
    ok3 = r['h1'][1] > 0 and r['h2'][1] > 0 and r['h1'][0] > 0 and r['h2'][0] > 0
    return ok1, ok2, ok3, r


# ---------------------------------------------------------------- AR(1) and roll test
def ar1(dates, s):
    x = s[:-1]; y = s[1:]
    gaps = np.array([(dates[i + 1] - dates[i]).days for i in range(len(s) - 1)])
    keep = gaps <= 5
    x = x[keep]; y = y[keep]
    xm, ym = x.mean(), y.mean()
    phi = ((x - xm) * (y - ym)).sum() / ((x - xm) ** 2).sum()
    a = ym - phi * xm
    e = y - a - phi * x
    se = math.sqrt((e ** 2).sum() / (len(x) - 2) / ((x - xm) ** 2).sum())
    hl = -math.log(2) / math.log(phi) if 0 < phi < 1 else float('nan')
    return dict(n=len(x), phi=phi, a=a, se=se, hl=hl, mu=a / (1 - phi) if phi != 1 else float('nan'),
                bias=-(1 + 3 * phi) / len(x))


def roll_test(dates, s):
    N = len(s)
    ds = np.full(N, np.nan)
    for i in range(1, N):
        if (dates[i] - dates[i - 1]).days <= 5:
            ds[i] = s[i] - s[i - 1]
    months = sorted({(d.year, d.month) for d in dates})
    roll = set(); windows = []
    for (y, m) in months:
        ny, nm = (y + (m == 12), m % 12 + 1)
        last = [i for i, d in enumerate(dates) if (d.year, d.month) == (y, m)]
        nxt = [i for i, d in enumerate(dates) if (d.year, d.month) == (ny, nm)]
        if not nxt:          # month end not yet reached/observed -> no window
            continue
        idx = last[-3:] + nxt[:2]
        windows.append(((y, m), idx))
        roll.update(idx)
    isroll = np.array([i in roll for i in range(N)])
    valid = ~np.isnan(ds)
    ra = np.abs(ds[isroll & valid]); oa = np.abs(ds[~isroll & valid])
    out = dict(n_roll=len(ra), n_other=len(oa), mabs_roll=ra.mean(), mabs_other=oa.mean(),
               ratio=ra.mean() / oa.mean(), signed_roll=ds[isroll & valid].mean(), signed_other=ds[~isroll & valid].mean(),
               rms_roll=math.sqrt((ds[isroll & valid] ** 2).mean()), rms_other=math.sqrt((ds[~isroll & valid] ** 2).mean()))
    wins = []
    for (ym, idx) in windows:
        d_ = [(dates[i].isoformat(), None if np.isnan(ds[i]) else round(float(ds[i]), 1)) for i in idx]
        v = [ds[i] for i in idx if not np.isnan(ds[i])]
        l3 = [ds[i] for i in idx[:3] if not np.isnan(ds[i])]
        f2 = [ds[i] for i in idx[3:] if not np.isnan(ds[i])]
        wins.append((ym, d_, float(np.mean(v)), float(np.sum(v)), float(np.sum(l3)), float(np.sum(f2))))
    out['windows'] = wins
    out['ds'] = ds
    out['isroll'] = isroll
    return out


# ---------------------------------------------------------------- main
def report(label, dates, br, wt, gap_max=None, exploratory=False):
    s = 1e4 * np.log(br / wt)
    print('\n' + '#' * 100)
    print('%s%s: %d paired dates %s..%s' % ('EXPLORATORY (not in verdict) ' if exploratory else '', label, len(dates), dates[0], dates[-1]))
    print('spread bp: mean %.1f sd %.1f min %.1f max %.1f | USD Brent-WTI: mean %.2f min %.2f max %.2f, last %.2f'
          % (s.mean(), s.std(ddof=1), s.min(), s.max(), (br - wt).mean(), (br - wt).min(), (br - wt).max(), (br - wt)[-1]))
    res = study(dates, s, gap_max, label)
    print_table(res, label)
    a = ar1(dates, s)
    print('AR(1) levels: n=%d phi=%.4f (se %.4f) const=%.2f  half-life=%s days (paired obs steps; Kendall small-sample bias of phi approx %.3f) implied mean=%.1f bp'
          % (a['n'], a['phi'], a['se'], a['a'], '%.2f' % a['hl'] if a['hl'] == a['hl'] else 'undefined', a['bias'], a['mu']))
    rt = roll_test(dates, s)
    print('ROLL test (last 3 paired days of month + first 2 of next vs all other days): roll n=%d other n=%d' % (rt['n_roll'], rt['n_other']))
    print('  mean|ds| roll %.1f bp, other %.1f bp, ratio %.2f ; rms roll %.1f other %.1f ; mean signed ds roll %.1f other %.1f'
          % (rt['mabs_roll'], rt['mabs_other'], rt['ratio'], rt['rms_roll'], rt['rms_other'], rt['signed_roll'], rt['signed_other']))
    sgn = []
    for ym, d_, mean_, sum_, s3, s2 in rt['windows']:
        print('  window %s-%02d: mean signed ds %.1f  sum %.1f (last3 sum %.1f, first2 sum %.1f)  days: %s' % (ym[0], ym[1], mean_, sum_, s3, s2, d_))
        sgn.append(np.sign(sum_))
    pos = sum(1 for x in sgn if x > 0); neg = sum(1 for x in sgn if x < 0)
    print('  months with window: %d ; positive %d negative %d -> same sign in all? %s ; ratio>=3? %s'
          % (len(sgn), pos, neg, 'YES' if (pos == len(sgn) or neg == len(sgn)) and len(sgn) >= 4 else 'NO', 'YES' if rt['ratio'] >= 3 else 'NO'))
    return s, res, a, rt


def main():
    print('Duplicates collapsed:', DUPES)
    ds, br, wt = build(BRD, WTI)
    print('WTI dates %d, Brent daily dates %d, paired %d; WTI-only %d (all Fridays? %s); Brent-only %d'
          % (len(WTI), len(BRD), len(ds), len(set(WTI) - set(BRD)), all(d.weekday() == 4 for d in set(WTI) - set(BRD)), len(set(BRD) - set(WTI))))
    print('weekday counts of paired dates (Mon=0):', dict(collections.Counter(d.weekday() for d in ds)))
    # PRIMARY literal
    s, res, a, rt = report('PRIMARY (KXWTI x KXBRENTD, prereg literal, gap<=5d)', ds, br, wt)
    ok1, ok2, ok3, r = decision(res)
    print('\nDECISION cell k=2,h=3: n=%d mean=%.1f SE=%.1f LCB=%.1f (need >=30: %s); weeks=%d (need >=8: %s); halves %s/%s (n %d/%d) both>0: %s'
          % (r['n'], r['mean'], r['se'], r['lcb'], ok1, r['G'], ok2, r['h1'][0], r['h2'][0], r['h1'][1], r['h2'][1], ok3))
    print('VERDICT (literal):', 'BUILD' if (ok1 and ok2 and ok3) else 'NULL')

    # EXPLORATORY 1: relaxed gap rule on same pairing (Mon-Thu only)
    report('E1 same pairing, gap limit relaxed to 7d for h=3, 14d for h=5', ds, br, wt, gap_max={1: 5, 3: 7, 5: 14}, exploratory=True)

    # EXPLORATORY 2: add Brent Friday prints from KXBRENTW (Friday weekly settle = same 17:00 ET Brent print)
    b2 = dict(BRD)
    mism = []
    for d, v in BRW.items():
        if d in b2:
            if abs(b2[d] - v) > 1e-9:
                mism.append((d, b2[d], v))
        else:
            b2[d] = v
    print('\nKXBRENTW vs KXBRENTD overlapping dates mismatches:', mism, ' weekly-only dates added:', len(set(BRW) - set(BRD)))
    wmis = [(d, WTI[d], WTIW[d]) for d in WTIW if d in WTI and abs(WTI[d] - WTIW[d]) > 1e-9]
    print('KXWTIW vs KXWTI mismatches:', wmis, ' (WTIW dates not in WTI:', sorted(set(WTIW) - set(WTI)), ')')
    ds2, br2, wt2 = build(b2, WTI)
    s2, res2, a2, rt2 = report('E2 Brent daily + Brent weekly Friday prints (5-day weeks), prereg gap<=5d', ds2, br2, wt2, exploratory=True)
    o1, o2, o3, r2 = decision(res2)
    print('E2 decision-cell: n=%d mean=%.1f SE=%.1f LCB=%.1f weeks=%d halves %s/%s -> %s (EXPLORATORY, not the verdict)'
          % (r2['n'], r2['mean'], r2['se'], r2['lcb'], r2['G'], r2['h1'], r2['h2'], 'would-BUILD' if (o1 and o2 and o3) else 'NULL'))

    s3, res3, a3, rt3 = report('E3 Brent daily+weekly Friday prints AND gap limit relaxed (h=3: 7d, h=5: 9d)', ds2, br2, wt2, gap_max={1: 5, 3: 7, 5: 9}, exploratory=True)
    q1, q2, q3, r3 = decision(res3)
    print('E3 decision-cell: n=%d mean=%.1f SE=%.1f LCB=%.1f weeks=%d halves %s/%s -> %s (EXPLORATORY, not the verdict)'
          % (r3['n'], r3['mean'], r3['se'], r3['lcb'], r3['G'], r3['h1'], r3['h2'], 'would-BUILD' if (q1 and q2 and q3) else 'NULL'))

    # sensitivity of the PRIMARY decision cell to the half-split definition
    r = res[(2.0, 3)]
    print('\nPRIMARY decision-cell raw capture list (date, dev, z, f3, c):')
    for i, c in zip(r['idx'], r['c']):
        print('  ', ds[i], 'dev %.1f z %.2f c %.1f' % (res['dev'][i], res['z'][i], c))

    # ---- data oddities
    print('\n' + '#' * 100 + '\nDATA ODDITIES')
    lw = np.log(wt); lb = np.log(br)
    print('Day-to-day |log move| >10% (consecutive paired rows):')
    for i in range(1, len(ds)):
        for nm, l, v in (('WTI', lw, wt), ('Brent', lb, br)):
            if abs(l[i] - l[i - 1]) > 0.10:
                print('  %s %s -> %s: %.2f -> %.2f (%.1f%%)' % (nm, ds[i - 1], ds[i], v[i - 1], v[i], 100 * (v[i] / v[i - 1] - 1)))
    print('  (none above means none)')
    print('Same on full WTI series (incl. Fridays), consecutive dates:')
    wd = sorted(WTI)
    for i in range(1, len(wd)):
        if abs(math.log(WTI[wd[i]] / WTI[wd[i - 1]])) > 0.10:
            print('  WTI', wd[i - 1], wd[i], WTI[wd[i - 1]], WTI[wd[i]])
    dsp = np.diff(s)
    order = np.argsort(-np.abs(dsp))[:12]
    print('Largest 12 |ds| of the spread (bp) on PRIMARY pairing [date, ds, USD level, in roll window?]:')
    isroll = rt['isroll']
    for j in sorted(order):
        i = j + 1
        print('  %s ds=%7.1f bp  level %.2f USD (Brent %.2f WTI %.2f) roll=%s' % (ds[i], dsp[j], br[i] - wt[i], br[i], wt[i], bool(isroll[i])))
    print('Spread percentiles bp: ', np.percentile(s, [0, 5, 25, 50, 75, 95, 100]).round(1))
    print('USD spread by month (mean, min, max):')
    for ym in sorted({(d.year, d.month) for d in ds}):
        ii = [i for i, d in enumerate(ds) if (d.year, d.month) == ym]
        u = br[ii] - wt[ii]
        print('  %s-%02d n=%d mean %.2f min %.2f max %.2f  bp mean %.0f' % (ym[0], ym[1], len(ii), u.mean(), u.min(), u.max(), s[ii].mean()))
    print('Calendar gaps >3 days between consecutive PAIRED dates:', [(str(ds[i - 1]), str(ds[i])) for i in range(1, len(ds)) if (ds[i] - ds[i - 1]).days > 4])
    print('Distribution of gaps (days) between consecutive paired dates:', dict(collections.Counter((ds[i] - ds[i - 1]).days for i in range(1, len(ds)))))
    # horizon coverage under literal rule
    for h in (1, 3, 5):
        gs = [(ds[i + h] - ds[i]).days for i in range(len(ds) - h)]
        print('h=%d: calendar gaps min %d max %d; share <=5d: %.0f%%' % (h, min(gs), max(gs), 100 * np.mean(np.array(gs) <= 5)))


if __name__ == '__main__':
    main()
