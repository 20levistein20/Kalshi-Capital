#!/usr/bin/env python3
"""P3 frozen call: KXNATGASD-26DEC3117 (daily) and KXNATGASMON-26DEC3117 (month-end) settle on the SAME Pyth print
(5pm ET 12-31, close 22:00Z).  Two ladders, one number: do they agree on the centre, and where does the print land?
Usage:  python3 -I research/notes/p3-samprint-1231-scorer-2026-12-31.py fit   -> fits both ladders on the frozen frame
        python3 -I research/notes/p3-samprint-1231-scorer-2026-12-31.py score -> after settle: z of the print under each fit
Frame: data/snaps/2026-12-31/1755.json.gz only (nothing after it).  Fit: normal CDF to two-sided mids (spread <= 0.12),
least squares on a grid; no variants.  Read-only."""
import gzip, json, math, sys
FRAME = 'data/snaps/2026-12-31/1755.json.gz'
EVENTS = {'D': 'K:KXNATGASD-26DEC3117', 'M': 'K:KXNATGASMON-26DEC3117'}
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def pts(d, ev):
    out = []
    for m in d['markets']:
        if m.get('event') != ev: continue
        yb, ya = m.get('yb'), m.get('ya')
        fl = (m.get('strike') or {}).get('floor')
        if yb is None or ya is None or fl is None or ya - yb > 0.12 or yb <= 0 or ya >= 1: continue
        out.append((fl, (yb + ya) / 2))
    return out
def fit(p):
    best = None
    for i in range(0, 241):
        c = 2.4 + 0.0025 * i
        for j in range(1, 80):
            s = 0.005 * j
            e = sum((q - (1 - ncdf((k - c) / s))) ** 2 for k, q in p)
            if best is None or e < best[0]: best = (e, c, s)
    return best
def fits():
    d = json.load(gzip.open(FRAME, 'rt'))
    res = {}
    for k, ev in EVENTS.items():
        p = pts(d, ev); e, c, s = fit(p)
        res[k] = (len(p), c, s, math.sqrt(e / len(p)))
    ref = d['perps']['P:KXHHGASFUTURE']['ref'] * 10
    return d['ts'], res, ref
if __name__ == '__main__':
    ts, res, ref = fits()
    print('frame ts', ts, 'perp ref x10 %.4f' % ref)
    for k, (n, c, s, r) in res.items():
        print(f'{k} {EVENTS[k]}: n {n} centre {c:.4f} width {s:.4f} rmse {r:.4f} centre-ref {c-ref:+.4f}')
    if len(sys.argv) > 1 and sys.argv[1] == 'score':
        sv = json.load(open('data/meta/settle_values.json'))
        for k, ev in EVENTS.items():
            v = sv.get(ev)
            if v is None: print(k, 'not settled yet'); continue
            n, c, s, r = res[k]
            print(f'{k} print {v["v"]}: z = {(v["v"]-c)/s:+.2f} under the frozen fit; print - frozen ref {v["v"]-ref:+.4f}')
        # context only (not part of the frozen call): the perp ref x10 on the last recorded frame at or before the close
        import glob
        if EVENTS['D'] not in sv: sys.exit(0)
        last = None
        for f in sorted(glob.glob('data/snaps/2026-12-31/*.json.gz')):
            dd = json.load(gzip.open(f, 'rt'))
            if dd['ts'] <= sv[EVENTS['D']]['close']: last = dd
        if last: print('last frame before close: ts', last['ts'], 'ref x10 %.4f' % (last['perps']['P:KXHHGASFUTURE']['ref'] * 10),
                       'print - that ref %+.4f' % (sv[EVENTS['D']]['v'] - last['perps']['P:KXHHGASFUTURE']['ref'] * 10))
