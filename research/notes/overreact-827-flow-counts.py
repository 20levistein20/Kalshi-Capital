"""OVERREACT-827 step 1 of 2: COUNTS ONLY (no outcome is read: no mid at frame i+1, no perp move after frame i).
Run: python3 -I research/notes/overreact-827-flow-counts.py   (read-only on data/, no network)

Question: what trade-print / volume data does the ledger hold, how complete is it per rung-frame (audit of the
print tape against the cumulative `vol` field the snapshots carry), and how many rung-frames and clusters would a
signed-flow test have?  The cell constants for step 2 (overreact-827-flow.py) are frozen AFTER this output is read and
BEFORE any outcome is computed; step 2 repeats these counts so the freeze can be audited.
"""
import gzip, glob, json, os, math, collections, datetime, bisect
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
SERIES = {'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE',
          'KXCOPPERD': 'KXCOPPERPERP', 'KXNATGASD': 'KXHHGASFUTURE'}
def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%MZ')
def day(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d')

SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
STEPS = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for l in gzip.open(p, 'rt'): STEPS.append(json.loads(l))
STEPS.sort(key=lambda s: float(s['ts']))
TS = [s['ts'] for s in SN]
assert [float(s['ts']) for s in STEPS] == TS, 'steps and frames differ'
print(f'frames {len(SN)}  {iso(TS[0])} .. {iso(TS[-1])}   steps {len(STEPS)}')

# ---- what a frame row holds for a rung, and what the recorded step holds
ex = [m for m in SN[40]['markets'] if m['series'] == 'KXGOLDD'][0]
print('frame market keys:', sorted(ex.keys()))
print('step keys:', sorted(STEPS[40].keys()), ' trade keys:', sorted(STEPS[40]['trades'][0].keys()) if STEPS[40]['trades'] else None)

# ---- prints: keep within-step multiplicity (one taker sweep = several same-ts fills), drop cross-step repeats
seen, PR = {}, []
for k, s in enumerate(STEPS):
    c = collections.Counter((p['t'], p['ts'], p['yp'], p['n'], p['side']) for p in s['trades'])
    for key, m in c.items():
        if key in seen: continue
        seen[key] = k
        PR += [dict(t=key[0], ts=key[1], yp=key[2], n=key[3], side=key[4], step=k)] * m
print(f'prints (unique keys, within-step multiplicity kept) {len(PR)}  contracts {sum(p["n"] for p in PR):,.0f}')
print('print ts - tick ts (s): ' + ' '.join(f'p{q}={np.percentile([p["ts"]-TS[p["step"]] for p in PR], q):.0f}' for q in (1, 50, 99)) +
      f'   share after tick start {np.mean([p["ts"] > TS[p["step"]] for p in PR]):.3f}')
print('side counts', dict(collections.Counter(p['side'] for p in PR)))
sz = np.array([p['n'] for p in PR])
print('print size (contracts): ' + ' '.join(f'p{q}={np.percentile(sz, q):.1f}' for q in (10, 25, 50, 75, 90, 95, 99)) + f' max={sz.max():.0f}')

# ---- rung registry per frame
def rung_rows(i):
    out = {}
    for m in SN[i]['markets']:
        if m['series'] in SERIES and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None:
            out[m['id']] = m
    return out
RR = [rung_rows(i) for i in range(len(SN))]
REC = [set('K:' + t for t in s['books']) for s in STEPS]       # rungs whose prints were fetched at tick i
def settle_ts(ser, close): return close - 4 * 3600 if ser == 'KXWTI' else close      # WTI struck at close-4h (LADDERFAIR-104, not verified)

by_rung = collections.defaultdict(list)
for p in PR: by_rung['K:' + p['t']].append(p)
for v in by_rung.values(): v.sort(key=lambda p: p['ts'])
def window(rid, i):                      # prints with TS[i-1] < ts <= TS[i]: known at tick i's start
    ps = by_rung.get(rid, [])
    ts_ = [p['ts'] for p in ps]
    return ps[bisect.bisect_right(ts_, TS[i - 1]):bisect.bisect_right(ts_, TS[i])]

funnel = collections.Counter(); rows = []
for i in range(1, len(SN) - 1):
    dt0, dt1 = (TS[i] - TS[i - 1]) / 60, (TS[i + 1] - TS[i]) / 60
    for rid, m in RR[i].items():
        funnel['rung-frames (six ladders, all frames)'] += 1
        ser = m['series']
        if rid not in REC[i] or rid not in REC[i - 1]: continue
        funnel['recorded at i-1 and i (prints fetched over the whole window)'] += 1
        if not (20 <= dt0 <= 40): funnel['dropped: window i-1..i not 20-40 min'] += 1; continue
        if not (20 <= dt1 <= 40): funnel['dropped: next frame not 20-40 min later'] += 1; continue
        if rid not in RR[i + 1]: funnel['dropped: rung absent at i+1'] += 1; continue
        a, b = RR[i][rid], RR[i + 1][rid]
        if a.get('yb') is None or a.get('ya') is None or not (a['ya'] > a['yb']): funnel['dropped: no two-sided book at i'] += 1; continue
        if b.get('yb') is None or b.get('ya') is None or not (b['ya'] > b['yb']): funnel['dropped: no two-sided book at i+1'] += 1; continue
        sp = a['ya'] - a['yb']; mid = (a['ya'] + a['yb']) / 2
        if sp > 0.04 + 1e-9: funnel['dropped: spread > 4c at i'] += 1; continue
        if not (0.20 <= mid <= 0.80): funnel['dropped: mid outside 0.20-0.80 at i'] += 1; continue
        tts = (settle_ts(ser, m['close']) - TS[i]) / 3600
        if not (1.0 <= tts <= 24.0): funnel['dropped: hours to settle outside 1-24 at i'] += 1; continue
        funnel['ELIGIBLE rung-frames'] += 1
        w = window(rid, i)
        prev = RR[i - 1].get(rid)
        dv = (m['vol'] - prev['vol']) if (prev and prev.get('vol') is not None and m.get('vol') is not None) else None
        V = sum(p['n'] for p in w); F = sum(p['n'] * (1 if p['side'] == 'yes' else -1) for p in w)
        big = max(w, key=lambda p: p['n']) if w else None
        rows.append(dict(rid=rid, ser=ser, ev=m['event'], i=i, day=day(TS[i]), np=len(w), V=V, F=F, dv=dv,
                         big=(big['n'] * (1 if big['side'] == 'yes' else -1)) if big else 0.0, tts=tts, sp=sp, mid=mid))
print('\nFUNNEL'); [print(f'  {k:70s} {v:6d}') for k, v in funnel.items()]
print(f'\neligible rung-frames {len(rows)}; by series ' + str(dict(collections.Counter(r["ser"] for r in rows))))
print('by UTC day ' + str(dict(sorted(collections.Counter(r["day"] for r in rows).items()))))
print('with >=1 print in window: ' + str(sum(r['np'] > 0 for r in rows)) + f'  ({np.mean([r["np"] > 0 for r in rows]):.1%})')

# ---- coverage of the tape against cumulative volume (audit, units: contracts)
print('\nCOVERAGE: print contracts in window vs delta of cumulative `vol` between frames (same rung)')
cv = [r for r in rows if r['dv'] is not None]
dvs = np.array([r['dv'] for r in cv]); Vs = np.array([r['V'] for r in cv])
print(f'  rung-frames with a vol delta {len(cv)}; total delta vol {dvs.sum():,.0f}; total printed {Vs.sum():,.0f}; pooled coverage {Vs.sum()/dvs.sum():.3f}')
print(f'  delta vol negative: {(dvs < 0).sum()}   zero: {(dvs == 0).sum()}   zero delta with prints: {((dvs == 0) & (Vs > 0)).sum()}')
pos = dvs > 0
cov = Vs[pos] / dvs[pos]
print('  per rung-frame coverage printed/deltaVol (deltaVol>0): ' + ' '.join(f'p{q}={np.percentile(cov, q):.2f}' for q in (10, 25, 50, 75, 90)))
for lo, hi in ((0, 1), (1, 10), (10, 50), (50, 200), (200, 1e9)):
    sel = pos & (dvs >= lo) & (dvs < hi)
    if sel.sum(): print(f'  deltaVol in [{lo},{hi}): n={sel.sum():4d} pooled coverage {Vs[sel].sum()/dvs[sel].sum():.3f}  median per-frame {np.median(Vs[sel]/dvs[sel]):.2f}')
bys = collections.defaultdict(lambda: [0.0, 0.0])
for r in cv:
    if r['dv'] > 0: bys[r['ser']][0] += r['V']; bys[r['ser']][1] += r['dv']
print('  pooled coverage by series: ' + ' '.join(f'{k} {a/b:.2f} (dVol {b:,.0f})' for k, (a, b) in bys.items()))
bd = collections.defaultdict(lambda: [0.0, 0.0])
for r in cv:
    if r['dv'] > 0: bd[r['day']][0] += r['V']; bd[r['day']][1] += r['dv']
print('  pooled coverage by day: ' + ' '.join(f'{k} {a/b:.2f} (dVol {b:,.0f})' for k, (a, b) in sorted(bd.items())))

# ---- cell sizes for candidate thresholds (counts only)
print('\nSIGNED FLOW F (contracts, +yes aggressor) in eligible rung-frames with a print')
Fa = np.array([abs(r['F']) for r in rows if r['np'] > 0])
print('  |F|: ' + ' '.join(f'p{q}={np.percentile(Fa, q):.0f}' for q in (25, 50, 75, 90, 95)) + f' max={Fa.max():.0f}')
cumcov = lambda r: (r['dv'] is not None and r['dv'] > 0 and r['V'] >= 0.5 * r['dv'])
for th in (10, 25, 50, 100, 200):
    sel = [r for r in rows if abs(r['F']) >= th]
    selc = [r for r in sel if cumcov(r)]
    print(f'  |F|>={th:4d}: rung-frames {len(sel):4d} (yes-flow {sum(r["F"]>0 for r in sel)}, no-flow {sum(r["F"]<0 for r in sel)})  days {len({r["day"] for r in sel})} '
          f'events {len({r["ev"] for r in sel})} (event,frame) {len({(r["ev"], r["i"]) for r in sel})}  coverage>=50%: {len(selc)}  by day {dict(sorted(collections.Counter(r["day"] for r in sel).items()))}')
print('LARGE single print (largest print in window, contracts)')
for th in (50, 100, 200, 500):
    sel = [r for r in rows if abs(r['big']) >= th]
    print(f'  largest print >= {th:4d}: rung-frames {len(sel):4d}  days {len({r["day"] for r in sel})} events {len({r["ev"] for r in sel})} (event,frame) {len({(r["ev"], r["i"]) for r in sel})}   by series {dict(collections.Counter(r["ser"] for r in sel))}')
sel = [r for r in rows if abs(r['F']) >= 50]
print('\nSPREAD/FEE for eligible rung-frames with |F|>=50 (no outcome): '
      f'median half-spread {np.median([r["sp"]/2*100 for r in sel]):.2f}c  mean fee@100lots '
      f'{np.mean([math.ceil(0.07*100*r["mid"]*(1-r["mid"])*100-1e-9)/100 for r in sel]):.2f}c')
print('NOTE: one trading day = one set of daily-ladder events per series; rung-frames within it are not independent.')


# =====================================================================================================
# PART 2 (counts only): is the tape COMPLETE?  The cumulative `vol` delta says how many contracts traded; the tape
# either reconciles with it (|printed - dVol| <= max(0.5, 2% of dVol)) or it does not.
# =====================================================================================================
print('\n==== PART 2: tape completeness against cumulative volume (all recorded rungs of the six ladders, all hours) ====')
def Vsh(rid, i, d):
    ps = by_rung.get(rid, []); ts_ = [p['ts'] for p in ps]
    return sum(p['n'] for p in ps[bisect.bisect_right(ts_, TS[i - 1] + d):bisect.bisect_right(ts_, TS[i] + d)])
print('share of rung-frames (dVol>0.5, recorded at i-1 and i, 20-40 min apart) whose printed volume reconciles, by clock shift d of the window:')
for d in (-60, 0, 30, 60, 120):
    tot = ok = 0
    for i in range(1, len(SN)):
        if not (20 <= (TS[i] - TS[i - 1]) / 60 <= 40): continue
        for rid in RR[i]:
            if rid not in REC[i] or rid not in REC[i - 1] or rid not in RR[i - 1]: continue
            dv = RR[i][rid]['vol'] - RR[i - 1][rid]['vol']
            if dv <= 0.5: continue
            tot += 1; ok += abs(Vsh(rid, i, d) - dv) <= max(0.5, 0.02 * dv)
    print(f'  d={d:4d}s: {ok}/{tot} = {ok/tot:.3f}')
for r in rows:
    r['complete'] = (r['dv'] is not None) and abs(r['V'] - r['dv']) <= max(0.5, 0.02 * r['dv'])
print('eligible rung-frames: complete ' + str(sum(r['complete'] for r in rows)) + ' of ' + str(len(rows)) +
      '; of those with dVol>0.5: complete ' + str(sum(r['complete'] for r in rows if r['dv'] > 0.5)) + ' of ' + str(sum(r['dv'] > 0.5 for r in rows)))
print('dVol>0.5 and zero printed contracts: ' + str(sum(r['dv'] > 0.5 and r['V'] == 0 for r in rows)) + ' rung-frames; dVol>0.5 and 0<printed<dVol: ' +
      str(sum(r['dv'] > 0.5 and 0 < r['V'] < r['dv'] - max(0.5, 0.02 * r['dv']) for r in rows)) + '; printed>dVol: ' + str(sum(r['V'] > r['dv'] + max(0.5, 0.02 * r['dv']) for r in rows)))
by_step = collections.defaultdict(lambda: [0, 0])
for r in rows:
    if r['dv'] > 0.5: by_step[r['i']][0] += r['complete']; by_step[r['i']][1] += 1
fr = sorted(by_step.items())
print('per-frame share complete (frames with >=3 eligible active rungs): ' + ' '.join(f'{iso(TS[i])}:{a}/{b}' for i, (a, b) in fr if b >= 3)[:1800])
print('\nCOMPLETE-TAPE cells (counts only; complete = reconciles with dVol):')
for th in (10, 25, 50, 100):
    sel = [r for r in rows if r['complete'] and abs(r['F']) >= th]
    print(f'  |F|>={th:4d}: rung-frames {len(sel):3d} (yes {sum(r["F"]>0 for r in sel)}, no {sum(r["F"]<0 for r in sel)}) days {sorted({r["day"] for r in sel})} events {len({r["ev"] for r in sel})} (event,frame) {len({(r["ev"], r["i"]) for r in sel})} by series {dict(collections.Counter(r["ser"] for r in sel))}')
for th in (50, 100):
    sel = [r for r in rows if r['complete'] and abs(r['big']) >= th]
    print(f'  largest print >= {th:4d}: rung-frames {len(sel):3d} days {sorted({r["day"] for r in sel})} events {len({r["ev"] for r in sel})} (event,frame) {len({(r["ev"], r["i"]) for r in sel})}')
sel = [r for r in rows if r['complete'] and r['V'] > 0]
print(f'  complete with >=1 print, any size: {len(sel)} rung-frames; V median {np.median([r["V"] for r in sel]):.1f}; one-sided share (|F|=V) {np.mean([abs(r["F"]) == r["V"] for r in sel]):.2f}')

# ---- does the frame field `last` identify the last print, and does last-vs-mid carry the aggressor side? (counts/agreement only)
agree = tot = eq = 0
for r in rows:
    if r['np'] == 0: continue
    w = window(r['rid'], r['i']); lastp = max(w, key=lambda p: p['ts'])
    m = RR[r['i']][r['rid']]
    if m.get('last') is None: continue
    tot += 1; eq += abs(m['last'] - lastp['yp']) < 1e-6
print(f'frame `last` equals the price of the last print in the window: {eq}/{tot}')
print('\nCONNECTOR (public, checked 2026-12-22 in this session; see overreact-827-flow.md): get_market and get_market_orderbook return the same summary fields as the frames; no trade list; see the note.')

# =====================================================================================================
# PART 3 (counts only): the zero-tape PROXY.  Every rung of the six ladders (not just the 69 recorded) has, in every frame,
# cumulative `vol`, `oi`, `last`, and the touch.  Proxy flow sign at frame i: +1 if last_i >= ya_i (last trade at/through the ask:
# buyer aggressor), -1 if last_i <= yb_i, else 0; proxy size = dVol_i since frame i-1.  Validity is checked against the tape.
# =====================================================================================================
print('\n==== PART 3: proxy flow sign from the frame fields (last vs touch, dVol), all rungs of the six ladders ====')
def proxy_sign(m):
    if m.get('last') is None or m.get('yb') is None or m.get('ya') is None: return 0
    if m['last'] >= m['ya'] - 1e-9: return 1
    if m['last'] <= m['yb'] + 1e-9: return -1
    return 0
pf = collections.Counter(); prow = []
for i in range(1, len(SN) - 1):
    if not (20 <= (TS[i] - TS[i - 1]) / 60 <= 40 and 20 <= (TS[i + 1] - TS[i]) / 60 <= 40): continue
    for rid, m in RR[i].items():
        pf['rung-frames, 20-40 min frames either side'] += 1
        a = RR[i - 1].get(rid); b = RR[i + 1].get(rid)
        if a is None or b is None: continue
        if any(x.get('yb') is None or x.get('ya') is None or not x['ya'] > x['yb'] for x in (m, a, b)): continue
        sp = m['ya'] - m['yb']; mid = (m['ya'] + m['yb']) / 2
        if sp > 0.04 + 1e-9 or not 0.20 <= mid <= 0.80: continue
        tts = (settle_ts(m['series'], m['close']) - TS[i]) / 3600
        if not 1.0 <= tts <= 24.0: continue
        dv = m['vol'] - a['vol']
        pf['two-sided, spread<=4c, mid .2-.8, 1-24h, rung in i-1,i,i+1'] += 1
        if dv < 20: continue
        pf['... and dVol since i-1 >= 20 contracts'] += 1
        s = proxy_sign(m)
        if s == 0: continue
        pf['... and last at/through the touch (proxy sign +-1)'] += 1
        prow.append(dict(rid=rid, ser=m['series'], ev=m['event'], i=i, day=day(TS[i]), s=s, dv=dv))
for k, v in pf.items(): print(f'  {k:70s} {v:6d}')
print(f'proxy rung-frames {len(prow)}: by day {dict(sorted(collections.Counter(r["day"] for r in prow).items()))}; events {len({r["ev"] for r in prow})}; (event,frame) {len({(r["ev"], r["i"]) for r in prow})}; '
      f'by series {dict(collections.Counter(r["ser"] for r in prow))}; yes-sign share {np.mean([r["s"] > 0 for r in prow]):.2f}')
# validity of the proxy sign against the tape, on rung-frames where the tape reconciles with dVol and has prints
ok = tot = 0; ok_all = tot_all = 0
for r in prow:
    w = window(r['rid'], r['i'])
    if not w: continue
    lastp = max(w, key=lambda p: p['ts']); sg = 1 if lastp['side'] == 'yes' else -1
    m = RR[r['i']][r['rid']]; prev = RR[r['i'] - 1][r['rid']]
    comp = abs(sum(p['n'] for p in w) - (m['vol'] - prev['vol'])) <= max(0.5, 0.02 * (m['vol'] - prev['vol']))
    tot_all += 1; ok_all += (sg == r['s'])
    if comp: tot += 1; ok += (sg == r['s'])
print(f'proxy sign vs aggressor side of the LAST print in the window: any tape {ok_all}/{tot_all}; complete tape {ok}/{tot}')
ok = tot = 0
for r in prow:
    w = window(r['rid'], r['i'])
    if not w or sum(p['n'] for p in w) < 1: continue
    Fw = sum(p['n'] * (1 if p['side'] == 'yes' else -1) for p in w)
    if Fw == 0: continue
    tot += 1; ok += ((Fw > 0) == (r['s'] > 0))
print(f'proxy sign vs sign of the window net flow F (any tape, F != 0): {ok}/{tot}')
