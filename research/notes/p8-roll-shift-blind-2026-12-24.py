#!/usr/bin/env python3 -I
"""Blind independent implementation of the KXWTI / KXWTIFUTURE shift_series spec.
Pure python + math (statistics.NormalDist for Phi^-1). Reads data/snaps only."""
import glob, gzip, json, os, math, datetime
from statistics import NormalDist

ROOT = '/home/claude/kalshi-capital'
E1 = 1800403200
E2 = 1803254400
ND = NormalDist()

def load_frames(first_day='2026-12-21'):
    paths = sorted(p for p in glob.glob(ROOT + '/data/snaps/*/*.json.gz')
                   if os.path.basename(os.path.dirname(p)) >= first_day)
    frames = []
    for p in paths:
        with gzip.open(p, 'rt') as f:
            d = json.load(f)
        d['_path'] = p
        frames.append(d)
    frames.sort(key=lambda d: d['ts'])      # time order
    return frames, paths

def ols(xs, ys):
    n = len(xs); mx = sum(xs)/n; my = sum(ys)/n
    sxx = sum((x-mx)**2 for x in xs)
    if sxx <= 0:
        return None
    sxy = sum((x-mx)*(y-my) for x, y in zip(xs, ys))
    slope = sxy/sxx; c = my - slope*mx
    syy = sum((y-my)**2 for y in ys)
    r2 = (sxy*sxy/(sxx*syy)) if syy > 0 else float('nan')
    return c, slope, r2

class State:
    def __init__(self): self.s = 0.0; self.n = 0
    def reset(self): self.s = 0.0; self.n = 0

def clip(x, lo, hi): return max(lo, min(hi, x))

def shift_series(frames):
    st = State(); rows = []
    for d in frames:
        t = d['ts']
        p = d['perps'].get('P:KXWTIFUTURE')
        if p is None:
            p = next((v for v in d['perps'].values() if v.get('ticker') == 'KXWTIFUTURE'), None)
        if p is None or not p.get('open') or not p.get('ref') or not p.get('cs'):
            continue
        S = p['ref'] / p['cs']
        w = (t + 30*86400 - E1) / (E2 - E1)
        if t >= E1 or w >= 1 or w <= 0:
            st.reset()
            rows.append(dict(ts=t, S=S, nr=0, c=None, b=None, s=st.s, n=st.n, shift=0.0, note='reset', ok=d.get('ok'))); continue
        ms = [m for m in d['markets'] if m.get('series') == 'KXWTI'
              and (m.get('strike') or {}).get('type') == 'greater'
              and m['strike'].get('floor') is not None
              and m.get('yb') is not None and m.get('ya') is not None
              and m.get('close') is not None and m['close'] > t]
        c = b = None; nr = 0; note = ''; r2 = float('nan'); nd = 0; nev = 0
        if ms:
            c0 = min(m['close'] for m in ms)
            ms = [m for m in ms if m['close'] == c0]
            nev = len({m['event'] for m in ms})
            rungs = []
            for m in ms:
                yb, ya = m['yb'], m['ya']
                if ya >= yb and (ya - yb) <= 0.05:
                    mid = (yb + ya) / 2
                    if 0.10 <= mid <= 0.90:
                        rungs.append((m['strike']['floor'], mid))
            nr = len(rungs)
            if nr >= 5 and w > 0.03:
                ks = [r[0] for r in rungs]
                zs = [ND.inv_cdf(1 - r[1]) for r in rungs]
                nd = len(set(ks))
                fit = ols(zs, ks)
                if fit is None:
                    note = 'degenerate(all mids equal)'
                else:
                    c, slope, r2 = fit
                    if slope > 0:
                        b = c - S
                        if abs(b) <= 0.05*S:
                            s_im = b / w
                            if st.n == 0: st.s = s_im
                            else: st.s = 0.97*st.s + 0.03*s_im
                            st.n += 1; note = 'accepted'
                        else: note = 'reject |b|>5%S'
                    else: note = 'reject slope<=0'
            elif nr < 5: note = 'rungs<5'
            else: note = 'w<=0.03'
        else: note = 'no markets'
        sh = 0.0 if st.n < 8 else clip(w*st.s, -0.012*S, 0.012*S)
        rows.append(dict(ts=t, S=S, nr=nr, c=c, b=b, s=st.s, n=st.n, shift=sh, note=note, r2=r2, nd=nd, nev=nev, ok=d.get('ok'), w=w))
    return rows, st

def utc(t): return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%d %H:%MZ')
def f(x, k=4): return 'NA' if x is None else format(x, '.%df' % k)

if __name__ == '__main__':
    frames, paths = load_frames()
    rows, st = shift_series(frames)
    out = []
    out.append('# ts_utc S nrungs c b s n shift | note r2 ndistinct_strikes nEvents ok')
    for r in rows:
        out.append('%s S=%s nr=%d c=%s b=%s s=%s n=%d shift=%s | %s r2=%s nd=%s nev=%s ok=%s' % (
            utc(r['ts']), f(r['S']), r['nr'], f(r['c']), f(r['b']), f(r['s'], 5), r['n'], f(r['shift'], 5),
            r['note'], f(r.get('r2'), 3) if r.get('r2') == r.get('r2') else 'nan', r.get('nd', '-'), r.get('nev', '-'), r.get('ok')))
    out.append('')
    out.append('frames_files=%d frames_used=%d' % (len(paths), len(rows)))
    out.append('FINAL STATE: s=%.6f n=%d' % (st.s, st.n))
    Sl = rows[-1]['S']
    out.append('last frame %s S=%.4f' % (utc(rows[-1]['ts']), Sl))
    # per-day last shift
    last = {}
    for r in rows: last[utc(r['ts'])[:10]] = r
    for dday, r in last.items():
        out.append('DAY-LAST %s %s shift=%.5f n=%d s=%.5f' % (dday, utc(r['ts']), r['shift'], r['n'], r['s']))
    out.append('FORECAST (final s, S=last frame S, clip +-0.012*S):')
    for ds in ['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31']:
        t = int(datetime.datetime.strptime(ds + ' 20:00', '%Y-%m-%d %H:%M').replace(tzinfo=datetime.timezone.utc).timestamp())
        w = (t + 30*86400 - E1) / (E2 - E1)
        sh = 0.0 if st.n < 8 else clip(w*st.s, -0.012*Sl, 0.012*Sl)
        out.append('  %s 20:00Z w=%.5f unclipped=%.5f shift=%.5f' % (ds, w, w*st.s, sh))
    open(ROOT + '/research/notes/p8-roll-shift-blind-2026-12-24.out.txt', 'w').write('\n'.join(out) + '\n')
