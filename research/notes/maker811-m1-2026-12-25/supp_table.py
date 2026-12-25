"""Supplementary table (scratchpad only). Executes the copied simulator + outcome tape exactly as regime_markout.py does,
then prints the MAKER-811 table rows with BID-mark cluster CIs and the bot's cell (spread>=4, >12h, mid .05-.95, perp flat or shut).
Run from repo root: SCRATCH=<scratchpad> [FRAME_LAST_TS=...] python3 -I supp_table.py"""
import os, io, contextlib, re, collections
SD=os.environ['SCRATCH']
buf=io.StringIO(); g={'__name__':'x'}
head=open(SD+'/sim.py').read().split('survivors = []')[0]
with contextlib.redirect_stdout(buf): exec(compile(head,'flow','exec'),g)
buf2=io.StringIO(); g2={'__name__':'y'}
with contextlib.redirect_stdout(buf2): exec(compile(open(SD+'/outcome_tape.py').read(),'tape','exec'),g2)
g['settled'].update({'K:'+k:float(v) for k,v in g2['full'].items()})
recs,nq=g['simulate'](1,False)
from datetime import datetime,timezone
fr=g['ts_list']
iso=lambda t: datetime.fromtimestamp(t,timezone.utc).strftime('%Y-%m-%d %H:%MZ')
print(f"FRAMES USED: {len(fr)} ({iso(fr[0])} to {iso(fr[-1])}); intervals {len(g['intervals'])}; fills(all variant A) {len(recs)}")
def wm(rr,key):
    rr=[r for r in rr if r[key] is not None]
    return float('nan') if not rr else 100*sum(r['q']*r[key] for r in rr)/sum(r['q'] for r in rr)
def ci(rr,key):
    if not any(r[key] is not None for r in rr): return '[   n/a   ]'
    b=g['boot'](rr,key,1,g['LOHI']); lo,hi=b['cis']['raw']; return f'[{lo:+.2f},{hi:+.2f}]'
def edate(e): # expiry date token of event e.g. 'E:KXGOLDD-26DEC2413' -> 26DEC24
    m=re.search(r'-(\d\d[A-Z]{3}\d\d)',e); return m.group(1) if m else e
def row(label,rr):
    if not rr: print(f'{label:<52} none'); return
    cl={(r['event'],r['k']) for r in rr}; ev={r['event'] for r in rr}
    pd={r['date'] for r in rr}; ed={edate(r['event']) for r in rr}
    ms=[r for r in rr if r['m_set'] is not None]
    st=f"{wm(rr,'m_set'):+7.2f}c ({len(ms)} fills, {len({r['event'] for r in ms})} ev)" if ms else '   n/a (no settled outcome)'
    print(f"{label:<52} fills {len(rr):>3} ct {int(sum(r['q'] for r in rr)):>4} cl {len(cl):>3} ev {len(ev):>2} postdays {len(pd):>2} expirydays {len(ed):>2} | mid {wm(rr,'m_mid'):+6.2f}c {ci(rr,'m_mid'):<17} | bid {wm(rr,'m_bid'):+6.2f}c {ci(rr,'m_bid'):<17} | settle {st} | static {wm(rr,'static'):+5.2f}c")
sp=lambda r: round(r['spread'])
tok=lambda r: r['L'] if r['side']=='bid' else 1-r['L']
print('\n=== MAKER-811 table rows (variant A, 10 lots, half-size prints; mid & bid marks at next frame; CIs = 95% cluster bootstrap, clusters=(event,frame), seed 1, 20000 draws)')
row('perp shut, >12h',[r for r in recs if r['regime']=='perp closed' and r['bucket']=='>12h'])
row('perp flat, >12h',[r for r in recs if r['regime']=='flat' and r['bucket']=='>12h'])
row('perp flat, 3-12h',[r for r in recs if r['regime']=='flat' and r['bucket']=='3-12h'])
row('perp flat, <3h',[r for r in recs if r['regime']=='flat' and r['bucket']=='<3h'])
row('perp moving, all',[r for r in recs if r['regime']=='moving'])
row('spread >=4 ticks, >12h (any perp state)  [idea row]',[r for r in recs if sp(r)>=4 and r['bucket']=='>12h'])
cell=[r for r in recs if sp(r)>=4 and r['bucket']=='>12h' and r['regime'] in ('perp closed','flat')]
row('spread >=4, >12h, perp flat or shut  [BOT CELL]',cell)
row('   of which perp flat',[r for r in cell if r['regime']=='flat'])
row('   of which perp shut',[r for r in cell if r['regime']=='perp closed'])
row('spread >=4, >12h, perp moving',[r for r in recs if sp(r)>=4 and r['bucket']=='>12h' and r['regime']=='moving'])
row('spread == 3 ticks, >12h (any perp state)',[r for r in recs if sp(r)==3 and r['bucket']=='>12h'])
row('spread == 3, >12h, perp flat or shut',[r for r in recs if sp(r)==3 and r['bucket']=='>12h' and r['regime'] in ('perp closed','flat')])
row('spread >=3, >12h, perp flat or shut',[r for r in recs if sp(r)>=3 and r['bucket']=='>12h' and r['regime'] in ('perp closed','flat')])
row('token price >=0.50 only, >12h (any perp state)',[r for r in recs if tok(r)>=0.5 and r['bucket']=='>12h'])
row('ALL fills',recs)
print('\n=== BOT CELL fill list (spread>=4, >12h, perp flat/shut): every fill')
for r in sorted(cell,key=lambda r:(r['k'],r['mid'],r['side'])):
    print(f"  {iso(fr[r['k']])} {r['mid']:<28} {r['side']:<3} L={r['L']:.2f} q={r['q']:>2} spread={r['spread']:.0f} regime={r['regime']:<11} mid {100*r['m_mid']:+6.1f} bid {100*r['m_bid']:+6.1f} settle {('n/a' if r['m_set'] is None else format(100*r['m_set'],'+6.1f'))}")
print('\nindependent days in bot cell: posting dates (UTC)',sorted({r['date'] for r in cell}),'| expiry-day tokens',sorted({edate(r['event']) for r in cell}))
print('fills per posting date',dict(collections.Counter(r['date'] for r in cell)))
# day-level bootstrap on bid mark (cluster = posting UTC date) - descriptive only
import numpy as np
byd=collections.defaultdict(lambda:[0.0,0.0])
for r in cell:
    if r['m_bid'] is None: continue
    byd[r['date']][0]+=r['q']*r['m_bid']; byd[r['date']][1]+=r['q']
for d,(a,b) in sorted(byd.items()): print(f'  day {d}: contracts {int(b)} bid-mark {100*a/b:+.2f}c')
num=np.array([v[0] for v in byd.values()]); den=np.array([v[1] for v in byd.values()])
if len(num):
    rng=np.random.default_rng(1); idx=rng.integers(0,len(num),size=(20000,len(num)))
    e=num[idx].sum(1)/den[idx].sum(1)
    print(f'DAY-cluster bootstrap, bid mark, {len(num)} days (descriptive; too few clusters to mean much): {100*num.sum()/den.sum():+.2f}c [{100*np.percentile(e,2.5):+.2f},{100*np.percentile(e,97.5):+.2f}]')
# settled-outcome coverage of frames' rungs
