"""storage-20261225-settle-lag: is the close->settle lag of the daily ladders different on EIA release days? (idea (c) of the brief)
Run: python3 -I research/notes/storage-20261225-settle-lag.py. Data: panel.prints (history 'ts' = venue settle time; recorded events from the engine).
Labels as in storage-20261225-releaseday-var.py. No outcome used."""
import sys, datetime as dt, statistics as st
from zoneinfo import ZoneInfo
sys.path.insert(0, '.')
from engine import panel
ET = ZoneInfo('America/New_York'); P = panel.prints('data')
GAS_REL = {dt.date(2026,11,25), dt.date(2026,12,23)}
for s in ('KXNATGASD', 'KXWTI', 'KXBRENTD'):
    g = {'R': [], 'C': []}; src = {}
    for k, v in P.items():
        if v['series'] != s or not v.get('ts'): continue
        d = dt.datetime.fromtimestamp(v['close'], dt.UTC).astimezone(ET).date(); wd = d.weekday()
        if s == 'KXNATGASD': lab = 'R' if (d in GAS_REL or (wd == 3 and d not in (dt.date(2026,11,26), dt.date(2026,12,24)))) else ('C' if wd in (1, 2) else None)
        else: lab = 'R' if wd == 2 else ('C' if wd in (1, 3) else None)
        if lab: g[lab].append((v['ts'] - v['close']) / 60); src.setdefault(v.get('src', 'recorded'), 0); src[v.get('src', 'recorded')] += 1
    f = lambda L: f"n={len(L)} median {st.median(L):.1f} min  p10 {sorted(L)[len(L)//10]:.1f}  p90 {sorted(L)[-1-len(L)//10]:.1f}  max {max(L):.1f}"
    print(s, src); print("   release:", f(g['R'])); print("   control:", f(g['C']))
