#!/usr/bin/env python3
"""P6 quant: is the +14c 'calibration bias' of the daily metal ladders just the underlying's move from frame to close?
Read-only: data/snaps, data/meta/settle_values.json, data/cache/perp_candles.json. Nothing tuned.
bias_c = mean over two-sided rungs of (outcome - mid) in cents at the frame ~120 min before close (same rule as
p6_ladder_event_scorer.py). move = settlement print - perp price at the frame (hourly candle close at/before frame).
Run: python3 -I research/notes/code/p6_bias_vs_drift.py"""
import glob, gzip, json, os, re, statistics as st
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')
settled = json.load(open(R + '/data/meta/settled.json'))
sv = json.load(open(R + '/data/meta/settle_values.json'))
cand = json.load(open(R + '/data/cache/perp_candles.json'))['candles']
PERP = {'KXGOLDD': ('KXGOLDPERP', 0.001), 'KXSILVERD': ('KXSILVERPERP', 0.1)}
frames = sorted(glob.glob(R + '/data/snaps/*/*.json.gz'))
fts = []
for f in frames:
    try: fts.append((json.load(gzip.open(f, 'rt'))['ts'], f))
    except Exception: pass
rows = []
ev_close = {}
for ts, f in fts:
    pass
cache = {}
def load(f):
    if f not in cache: cache[f] = json.load(gzip.open(f, 'rt'))
    return cache[f]
# event close from any frame
events = {}
for ts, f in fts[::6]:
    for m in load(f)['markets']:
        if m.get('series') in PERP: events.setdefault(m['event'], m['close'])
cache.clear()
print('event,series,frame_utc,n_rungs,bias_c,move_usd_or_pct,sign_agree')
out = []
for ev, close in sorted(events.items()):
    series = ev.split(':')[1].split('-')[0]
    tgt = close - 7200
    ts, f = min(fts, key=lambda x: abs(x[0] - tgt))
    if abs(ts - tgt) > 900: continue
    ms = [m for m in load(f)['markets'] if m['event'] == ev and m.get('yb') is not None and m.get('ya') is not None and m['ya'] >= m['yb']]
    ms = [m for m in ms if m['id'] in settled]
    allm = [m for m in load(f)['markets'] if m['event'] == ev]
    if not ms or any(m['id'] not in settled for m in allm): continue
    bias = st.mean((settled[m['id']][0] - (m['yb'] + m['ya']) / 2) * 100 for m in ms)
    t, cs = PERP[series]
    px = [r for r in cand[t] if r[0] <= ts]
    if not px: continue
    p0 = px[-1][4] / cs
    pr = sv.get(ev) or sv.get(ev.replace('K:', ''))
    val = None
    if isinstance(pr, dict): val = pr.get('v')
    elif pr is not None: val = pr
    try: val = float(val)
    except Exception: val = None
    mv = None if val is None else (val - p0) / p0 * 100
    out.append((ev, series, bias, mv))
    print(f"{ev},{series},{ts},{len(ms)},{bias:+.1f},{'NA' if mv is None else f'{mv:+.3f}%'}," +
          ('NA' if mv is None else str((bias > 0) == (mv > 0))))
ok = [o for o in out if o[3] is not None]
print(f'events {len(out)}, with print {len(ok)}, sign agree {sum((o[2]>0)==(o[3]>0) for o in ok)}/{len(ok)}')
