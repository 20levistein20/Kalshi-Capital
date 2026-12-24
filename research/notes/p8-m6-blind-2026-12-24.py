#!/usr/bin/env python3 -I
"""Blind re-implementation of the WTI ladder roll-weight basis shift SPEC (median of kept b/w, hourly keep, sigma cap).
Pure python (statistics.NormalDist). Reads data/snaps only. Writes p8-m6-blind-2026-12-24.out.txt.
Also exports run_synthetic() so the comparison script can reuse the same synthetic frames."""
import glob, gzip, json, os, math, datetime, statistics
from statistics import NormalDist

ROOT = '/home/claude/kalshi-capital'
E1, E2, E_OFF = 1800403200, 1803254400, 1799971200
ND = NormalDist()
VOL = 0.34
YEAR = 31557600.0

def w_of(now): return (now + 30 * 86400 - E1) / (E2 - E1)

def median(v):
    s = sorted(v); n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])

class Shifter:
    def __init__(self, vol=VOL):
        self.vol = vol; self.kept = []; self.t_last = None
    def reset(self):
        self.kept = []; self.t_last = None
    def step(self, now, S, rungs):
        """rungs: list of dict(yb, ya, close, floor, type, event). Returns dict(w, n, s_hat, raw, shift)."""
        w = w_of(now)
        if now >= E_OFF or w >= 1 or w <= 0:
            self.reset()
            return dict(w=w, n=0, s_hat=None, raw=0.0, shift=0.0)
        if w >= 0.10:
            self._fit(now, S, w, rungs)
        n = len(self.kept)
        s_hat = median(self.kept) if n else None
        if n < 8 or now - self.t_last > 24 * 3600:
            return dict(w=w, n=n, s_hat=s_hat, raw=0.0, shift=0.0)
        raw = w * s_hat
        cap = 0.012 * S
        raw = max(-cap, min(cap, raw))
        opens = [r['close'] for r in rungs if r['close'] is not None and r['close'] > now]
        if not opens:
            return dict(w=w, n=n, s_hat=s_hat, raw=raw, shift=0.0)   # ambiguity: no c_near -> no sigma; choose 0
        sigma = S * self.vol * math.sqrt((min(opens) - now) / YEAR)
        lim = 0.3 * sigma
        return dict(w=w, n=n, s_hat=s_hat, raw=raw, shift=max(-lim, min(lim, raw)))
    def _fit(self, now, S, w, rungs):
        ms = [r for r in rungs if r['yb'] is not None and r['ya'] is not None and r['close'] is not None
              and now < r['close'] and r['type'] == 'greater' and r['floor'] is not None]
        if not ms: return
        c0 = min(r['close'] for r in ms)
        at = [r for r in ms if r['close'] == c0]
        if len({r['event'] for r in at}) > 1: return
        xs, ys = [], []
        for r in at:
            yb, ya = r['yb'], r['ya']
            if ya >= yb and ya - yb <= 0.05:
                mid = (yb + ya) / 2
                if 0.10 <= mid <= 0.90:
                    xs.append(ND.inv_cdf(1 - mid)); ys.append(r['floor'])
        if len(xs) < 5: return
        n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx <= 0: return
        s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
        c = my - s * mx
        if not (s > 0 and abs(c - S) <= 0.05 * S): return
        if self.t_last is None or now - self.t_last >= 3600 - 1:
            self.kept.append((c - S) / w); self.kept = self.kept[-24:]; self.t_last = now

def utc(t): return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%d %H:%MZ')
def f(x, k=5): return 'NA' if x is None else format(x, '.%df' % k)

# ---------- loader (copied from p8-roll-shift-blind-2026-12-24.py)
def load_frames(first_day='2026-12-21'):
    paths = sorted(p for p in glob.glob(ROOT + '/data/snaps/*/*.json.gz')
                   if os.path.basename(os.path.dirname(p)) >= first_day)
    frames = []
    for p in paths:
        with gzip.open(p, 'rt') as fh:
            d = json.load(fh)
        frames.append(d)
    frames.sort(key=lambda d: d['ts'])
    return frames, paths

def real_rungs(d):
    return [dict(yb=m.get('yb'), ya=m.get('ya'), close=m.get('close'), floor=(m.get('strike') or {}).get('floor'),
                 type=(m.get('strike') or {}).get('type'), event=m.get('event'))
            for m in d['markets'] if m.get('series') == 'KXWTI']

def run_history():
    frames, paths = load_frames()
    sh = Shifter(); out = []; nused = 0
    for d in frames:
        p = d['perps'].get('P:KXWTIFUTURE') or next((v for v in d['perps'].values() if v.get('ticker') == 'KXWTIFUTURE'), None)
        if p is None or not p.get('open') or not p.get('ref') or not p.get('cs'):
            continue
        S = p['ref'] / p['cs']; nused += 1
        r = sh.step(d['ts'], S, real_rungs(d))
        out.append('%s w=%.5f kept=%d S_hat=%s raw=%s shift=%s' % (utc(d['ts']), r['w'], r['n'], f(r['s_hat']), f(r['raw']), f(r['shift'])))
    return out, len(paths), nused

# ---------- synthetic scenario
def synth_frames(dup_event_at=None):
    from zoneinfo import ZoneInfo
    S = 80.0
    def close_of(day):   # 17:00 US/Eastern on `day`
        return datetime.datetime(day.year, day.month, day.day, 17, 0, tzinfo=ZoneInfo('America/New_York')).timestamp()
    t0 = datetime.datetime(2026, 12, 27, 12, 0, tzinfo=datetime.timezone.utc).timestamp()
    frames = []
    for i in range(49):
        now = t0 + 1800 * i
        w = w_of(now); centre = S + w * 0.8; width = 1.2
        d0 = datetime.datetime.fromtimestamp(now, datetime.timezone.utc).date()
        c_today = close_of(d0)
        close = c_today if c_today > now else close_of(d0 + datetime.timedelta(days=1))
        def ladder(cl, ctr, tag, n=9, step=0.3):
            ev = 'K:KXWTI-' + tag
            base = round(ctr / step) * step
            out = []
            for j in range(-(n // 2), n // 2 + 1):
                K = round(base + j * step, 2)
                mid = 1 - ND.cdf((K - ctr) / width)
                out.append(dict(yb=round(mid - 0.01, 2), ya=round(mid + 0.01, 2), close=cl, floor=K, type='greater', event=ev))
            return out
        dt_ = datetime.datetime.fromtimestamp(close, datetime.timezone.utc)
        rungs = ladder(close, centre, dt_.strftime('%y%b%d').upper())
        # next-day ladder (later close, different centre) must be ignored by the c0 filter
        rungs += ladder(close + 86400, centre + 3.0, 'NEXT', n=5)
        if dup_event_at is not None and i in dup_event_at:   # a second event sharing c0 -> frame must be skipped for fitting
            rungs += ladder(close, centre + 0.2, 'DUP', n=5)
        frames.append(dict(now=now, S=S, rungs=rungs))
    return frames

def run_synthetic(frames):
    sh = Shifter(); return [sh.step(fr['now'], fr['S'], fr['rungs']) for fr in frames]

if __name__ == '__main__':
    out = ['# WTI ladder roll-weight shift, blind impl of SPEC (vol=%.2f)' % VOL,
           '# time w kept S_hat raw shift']
    hist, nfiles, nused = run_history()
    out += ['== RECORDED HISTORY (frames from 2026-12-21 00:00Z, KXWTIFUTURE open)'] + hist
    out.append('files=%d frames_used=%d max_kept=%s' % (nfiles, nused, max(int(h.split('kept=')[1].split()[0]) for h in hist)))
    for name, dup in (('SYNTHETIC main (9 rungs, centre S+0.8w, width 1.2, S=80, 30min rebuild)', None),
                      ('SYNTHETIC variant: frames 14,15,30 also carry a 2nd event at c0 (fit must be skipped)', {14, 15, 30})):
        fr = synth_frames(dup); res = run_synthetic(fr)
        out.append('== ' + name)
        for x, r in zip(fr, res):
            out.append('%s w=%.5f kept=%d S_hat=%s raw=%s shift=%s' % (utc(x['now']), r['w'], r['n'], f(r['s_hat']), f(r['raw']), f(r['shift'])))
    open(ROOT + '/research/notes/p8-m6-blind-2026-12-24.out.txt', 'w').write('\n'.join(out) + '\n')
    print('\n'.join(out[:3])); print('...'); print('\n'.join(l for l in out if l.startswith(('files=', '=='))))
