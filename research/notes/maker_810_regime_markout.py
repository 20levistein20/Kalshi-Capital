"""MAKER-810 support: passive one-tick-inside quote markout split by PERP STATE (closed / flat / moving),
bid-mark and hold-to-settlement. Re-uses the simulator of p8-ladder-flow-markout-2026-12-22.py (fill rule copied from
engine/broker.py there) unchanged, over every frame now in data/ (to 2026-12-23 23:54Z), and adds the
settled outcomes found by maker_810_outcome_tape.py. Run: python3 -I research/notes/maker_810_regime_markout.py
Read-only; prints only."""
import io, contextlib, re, math, json, collections, sys
src=open('research/notes/p8-ladder-flow-markout-2026-12-22.py').read()
head=src.split('survivors = []')[0]
buf=io.StringIO()
g={'__name__':'x'}
with contextlib.redirect_stdout(buf):
    exec(compile(head,'flow','exec'),g)
print(buf.getvalue().split('\n')[0:4])
# outcomes
buf2=io.StringIO()
g2={'__name__':'y'}
with contextlib.redirect_stdout(buf2):
    exec(compile(open('research/notes/maker_810_outcome_tape.py').read(),'tape','exec'),g2)
full=g2['full']
g['settled'].update({'K:'+k:float(v) for k,v in full.items()})
recs,nq=g['simulate'](1,False)
np=g['np']
print('frames',len(g['frames']),'intervals',len(g['intervals']),'A-variant fills',len(recs),'contracts',int(sum(r['q'] for r in recs)))
def wmean(rr,key):
    rr=[r for r in rr if r[key] is not None]
    if not rr: return None
    return 100*sum(r['q']*r[key] for r in rr)/sum(r['q'] for r in rr)
def show(label,rr):
    if not rr: print(f'{label:<46} none'); return
    cl={(r['event'],r['k']) for r in rr}; ev={r['event'] for r in rr}
    b=g['boot'](rr,'m_mid',1,g['LOHI']) if any(r['m_mid'] is not None for r in rr) else None
    ci=f"[{b['cis']['raw'][0]:+.2f},{b['cis']['raw'][1]:+.2f}]" if b else ''
    ms=[r for r in rr if r['m_set'] is not None]
    ms_ev={r['event'] for r in ms}
    print(f"{label:<46} fills {len(rr):>4} ct {int(sum(r['q'] for r in rr)):>5} clusters {len(cl):>3} events {len(ev):>2} | mid {wmean(rr,'m_mid') if wmean(rr,'m_mid') is not None else float('nan'):+6.2f}c {ci:<17} bid {wmean(rr,'m_bid') if wmean(rr,'m_bid') is not None else float('nan'):+6.2f}c | settle {wmean(rr,'m_set') if ms else float('nan'):+6.2f}c (fills {len(ms)}, events {len(ms_ev)}, ct {int(sum(r['q'] for r in ms))}) static {wmean(rr,'static'):+5.2f}c")
print('\nregime x hours-to-close (all six daily series pooled)')
for reg in ('perp closed','flat','moving'):
    for bk in ('>12h','3-12h','<3h'):
        show(f'{reg} / {bk}',[r for r in recs if r['regime']==reg and r['bucket']==bk])
    show(f'{reg} / all',[r for r in recs if r['regime']==reg])
print('\nperp closed or flat, by series')
for s in g['SERIES']:
    show(s,[r for r in recs if r['series']==s and r['regime'] in ('perp closed','flat')])
print('\nperp closed only: by UTC date and series')
for d in sorted({r['date'] for r in recs}):
    for s in g['SERIES']:
        rr=[r for r in recs if r['regime']=='perp closed' and r['date']==d and r['series']==s]
        if rr: show(f'{d} {s}',rr)
print('\nquote-sides posted per regime (all hours):')
cnt=collections.Counter()
for (s,bk),v in nq.items(): cnt[bk]+=v
print(dict(cnt))

print('\n=== wide-spread cells (spread in ticks of the book at posting), all six daily series, variant A one tick inside')
for lo,hi in ((2,2),(3,3),(4,99)):
    for bkt in ('>12h','all'):
        rr=[r for r in recs if lo<=round(r['spread'])<=hi and (bkt=='all' or r['bucket']==bkt)]
        show(f'spread {lo}-{hi if hi<99 else "+"} ticks / {bkt}',rr)
recs2,nq2=g['simulate'](2,False)
print('variant C (two ticks inside, needs >=3 ticks):')
for bkt in ('>12h','all'):
    rr=[r for r in recs2 if bkt=='all' or r['bucket']==bkt]
    show(f'C / {bkt}',rr)
for reg in ('perp closed','flat','moving'):
    show(f'C / >12h / {reg}',[r for r in recs2 if r['bucket']=='>12h' and r['regime']==reg])

print('\n=== census of the pre-registered cell: spread >= 4 ticks, mid 0.05-0.95, >12h to close, six daily series')
cell=collections.defaultdict(lambda:[0,set(),set()])
for k in g['intervals']:
    t0=g['ts_list'][k]
    for mid_id,m in g['fmk'][k].items():
        if m.get('status') not in (None,'active') or m.get('stale') or not m.get('close') or m['close']<=t0: continue
        yb,ya=m.get('yb'),m.get('ya')
        if yb is None or ya is None: continue
        tick=m.get('tick') or 0.01
        if (ya-yb)/tick<4-1e-6: continue
        mid0=0.5*(yb+ya)
        if not (0.05<=mid0<=0.95): continue
        if (m['close']-t0)/3600<=12: continue
        c=cell[(m['series'],g['regime'](m['series'],k))]
        c[0]+=1; c[1].add(m['event']); c[2].add(m['id'])
tot=0
for key,v in sorted(cell.items()):
    print(key,'rung-frames',v[0],'events',len(v[1]),'distinct rungs',len(v[2])); tot+=v[0]
print('total rung-frames',tot,'(x2 quote sides); fills in cell (variant A): 13 -> fill rate per quote-side',round(13/(2*tot),4))

print('\n=== maker token price split (favourite-side vs longshot-side bids): variant A, all regimes, six daily series')
def tokp(r): return r['L'] if r['side']=='bid' else 1-r['L']
for name,f in (('token price >= 0.50 (favourite side)',lambda r:tokp(r)>=0.5),('token price 0.50-0.90',lambda r:0.5<=tokp(r)<0.9),('token price < 0.50 (longshot side)',lambda r:tokp(r)<0.5)):
    show(name,[r for r in recs if f(r)])
    show(name+' / >12h',[r for r in recs if f(r) and r['bucket']=='>12h'])
