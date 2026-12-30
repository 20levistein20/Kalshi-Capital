#!/usr/bin/env python3
"""P5 path-market history coverage (read-only, 2026-12-30 20:1xZ).

Counts, for every settled event of the desk's path series in Kalshi's filed history, the rungs, YES results and the
number of hourly frames with a two-sided quote (yb and ya present), so a re-run after `data/health.json` stats.history
`todo` reaches 0 can say which events became scorable. No model, no outcome-based selection, nothing is traded.
Usage: python3 -I research/notes/code/p5_path_history_coverage_2026_12_30.py
"""
import sys, datetime as dt
sys.path.insert(0, '.')
from collections import defaultdict
from engine import panel

SER = ('KXWTIMAX', 'KXWTIMIN', 'KXAAAGASMAXM', 'KXAAAGASMINM', 'KXNGASMIN', 'KXWTIHIGHM')
D = 'data'
hm = panel.history_markets(D)
ev = defaultdict(lambda: {'n': 0, 'yes': 0, 'open': 1e18, 'close': 0, 'ids': set()})
for k, r in hm.items():
    m = r['m']
    if m['series'] not in SER:
        continue
    e = ev[(m['series'], m['event'])]
    e['n'] += 1
    e['yes'] += 1 if r.get('res') == 1 else 0
    e['open'] = min(e['open'], m['open'])
    e['close'] = max(e['close'], m['close'])
    e['ids'].add(m['id'])
two = defaultdict(int)
first = {}
last = {}
for fr in panel.history_frames(D):
    ts = fr.get('ts')
    for rec in fr.get('markets') or []:
        mid = rec.get('id')
        if rec.get('series') in SER:
            if rec.get('yb') is not None and rec.get('ya') is not None:
                key = (rec['series'], rec['event'])
                two[key] += 1
                first.setdefault(key, ts)
                last[key] = ts
f = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%d') if t else '-'
print('event | rungs | YES | window | two-sided rung-hours | first..last quote day')
for key in sorted(ev):
    e = ev[key]
    print(f"{key[1]} | {e['n']} | {e['yes']} | {f(e['open'])}..{f(e['close'])} | {two[key]} | {f(first.get(key))}..{f(last.get(key))}")
