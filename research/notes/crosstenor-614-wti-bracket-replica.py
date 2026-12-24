"""CROSSTENOR-614: WTI weekly bucket (KXWTIW, between x.00-x.99) vs the WTI daily threshold ladder (KXWTI, greater than x.49 / x.99)
on the SAME ICE print (same date, same contract month). Bucket [b, b+.99] == D(>b-.01) - D(>b+.99).
Replication locks (3 legs, taker, exact fee ceil(0.07*C*p*(1-p)) in dollars per order):
 L1: buy weekly bucket YES + buy NO D(>b-.01) + buy YES D(>b+.99)   pays exactly $1 always
 L2: buy weekly bucket NO  + buy YES D(>b-.01) + buy NO D(>b+.99)   pays exactly $2 always
Read-only on data/snaps. Prints per frame the best net per contract at C = min(displayed sizes, CAP) and gross.
"""
import gzip, json, glob, math, sys, datetime
CAP = 100
def fee(C, p):
    return math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100.0   # dollars, rounded up to the cent
def load(f):
    d = json.load(gzip.open(f)); return d
def asks(m):
    ya = m.get('ya'); yb = m.get('yb')
    return ya, m.get('yas'), yb, m.get('ybs')
res = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = load(f); ts = d['ts']
    ev = {}
    for m in d['markets']:
        ev.setdefault(m['event'], []).append(m)
    for we, wm in ev.items():
        if not we.startswith('K:KXWTIW-'): continue
        de = 'K:KXWTI-' + we.split('-')[1][:-2] + '18'   # KXWTIW-26DEC2414 -> KXWTI-26DEC2418
        cand = [e for e in ev if e.startswith('K:KXWTI-') and e.split('-')[1][:7] == we.split('-')[1][:7]]
        if not cand: continue
        dm = ev[cand[0]]
        D = {round(m['strike']['floor'], 2): m for m in dm if m.get('strike') and m['strike'].get('type') == 'greater'}
        for b in wm:
            s = b.get('strike') or {}
            if s.get('type') != 'between': continue
            lo, hi = round(s['floor'], 2), round(s['cap'], 2)
            k1, k2 = round(lo - 0.01, 2), hi            # D(>lo-.01), D(>hi)
            if k1 not in D or k2 not in D: continue
            A, B1, B2 = b, D[k1], D[k2]
            def sz(x): return x or 0
            # L1: buy W YES (ask), buy NO D(k1) (1 - yb), buy YES D(k2) (ya)
            if A.get('ya') is not None and B1.get('yb') is not None and B2.get('ya') is not None:
                p = [A['ya'], 1 - B1['yb'], B2['ya']]
                n = min(CAP, int(min(sz(A.get('yas')), sz(B1.get('ybs')), sz(B2.get('yas')))))
                if n >= 1:
                    cost = sum(p) * n; fees = sum(fee(n, q) for q in p)
                    res.append((ts, 'L1', we, lo, (1 - sum(p)) * 100, (n * 1 - cost - fees) / n * 100, n, p))
            if A.get('yb') is not None and B1.get('ya') is not None and B2.get('yb') is not None:
                p = [1 - A['yb'], B1['ya'], 1 - B2['yb']]
                n = min(CAP, int(min(sz(A.get('ybs')), sz(B1.get('yas')), sz(B2.get('ybs')))))
                if n >= 1:
                    cost = sum(p) * n; fees = sum(fee(n, q) for q in p)
                    res.append((ts, 'L2', we, lo, (2 - sum(p)) * 100, (n * 2 - cost - fees) / n * 100, n, p))
frames = sorted(set(r[0] for r in res))
print('frames with a co-listed WTI weekly+daily pair and >=1 complete 3-leg set:', len(frames))
if frames:
    print('first/last frame', *(datetime.datetime.fromtimestamp(t, datetime.UTC).strftime('%m-%d %H:%MZ') for t in (frames[0], frames[-1])))
print('legsets evaluated:', len(res), ' with gross>0:', sum(1 for r in res if r[4] > 0), ' with net>0:', sum(1 for r in res if r[5] > 0))
for r in sorted(res, key=lambda r: -r[5])[:12]:
    print(datetime.datetime.fromtimestamp(r[0], datetime.UTC).strftime('%m-%d %H:%MZ'), r[1], r[2], 'bucket', r[3], 'gross %.2fc net %.2fc size %d legs %s' % (r[4], r[5], r[6], r[7]))
print('--- best per frame (net, gross, which)')
for t in frames:
    rr = [r for r in res if r[0] == t]; r = max(rr, key=lambda r: r[5])
    print(datetime.datetime.fromtimestamp(t, datetime.UTC).strftime('%m-%d %H:%MZ'), 'n=%d' % len(rr), r[1], r[3], 'net %.2f gross %.2f size %d' % (r[5], r[4], r[6]))
