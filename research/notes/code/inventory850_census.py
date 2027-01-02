"""INVENTORY-850 step 0: census of the release-ladder events on file (in sample only; panel defaults, no hold-out).
Run: python3 -I research/notes/code/inventory850_census.py   (read-only, no network)"""
import sys, collections, time
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
D = '/home/claude/kalshi-capital/data'
SER = ('KXHORMUZWEEKLY', 'KXHORMUZPEAK', 'KXEIACRUDEW', 'KXSPRLVL')
hm = panel.history_markets(D)
pr = panel.prints(D)
out = panel.outcomes(D)
ev = collections.defaultdict(lambda: {'rungs': 0, 'close': 0, 'res': 0})
for mid, r in hm.items():
    m = r['m']
    if m.get('series') in SER:
        e = ev[(m['series'], m['event'])]
        e['rungs'] += 1; e['close'] = max(e['close'], m['close'])
        if out.get(mid) is not None: e['res'] += 1
nfr = collections.Counter()
for fr in panel.history_frames(D):
    seen = {m['event'] for m in fr['markets'] if m.get('series') in SER}
    for s in seen: nfr[s] += 1
print('history_frames per event (first/last) ...')
for (s, e), v in sorted(ev.items(), key=lambda x: (x[0][0], x[1]['close'])):
    p = pr.get(e, {}).get('v')
    print(s, e, time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(v['close'])), 'rungs', v['rungs'], 'settled', v['res'], 'print', p, 'frames', nfr[e] if e in nfr else 0)
c = collections.Counter(s for (s, e) in ev)
print(c)
