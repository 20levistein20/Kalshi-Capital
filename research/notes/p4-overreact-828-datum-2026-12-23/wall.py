"""OVERREACT-828 datum: round-trip wall and realised S2-style taker markout. Entry = first frame >= 05:00Z, exit = first frame >= 10:00Z, rung = two-sided rung
whose mid is nearest 0.50 at entry, direction = sign(x) (x>0: buy YES on 'above K'; x<0: buy NO), taker both legs at the quoted side, fee ceil(7*C*P*(1-P)) cents per leg.
Break-even centre move = round-trip cost / (cents of price per cent of centre move). Reads data/snaps + morning_table.json. python3 -I from repo root."""
import sys,os,json,gzip,glob,math
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT='research/notes/p4-overreact-828-datum-2026-12-23/'
T=json.load(open(OUT+'morning_table.json'))
frames=load(); FR={ts:by for ts,by in frames}
SER={'gas':{'W':'KXAAAGASW','M':'KXAAAGASM'},'diesel':{'W':'KXDIESELW','M':'KXDIESELMON'}}
def two_sided(ms): return [m for m in ms if m.get('yb') is not None and m.get('ya') is not None]
def rung_slope(ms,tk):
    """probability per cent of strike (dP/dK) around rung tk using neighbouring two-sided mids (central difference when possible)"""
    rows=sorted((strike(m),(m['yb']+m['ya'])/2,m['id']) for m in two_sided(ms))
    i=[r[2] for r in rows].index(tk); lo=rows[max(i-1,0)]; hi=rows[min(i+1,len(rows)-1)]
    return (lo[1]-hi[1])/((hi[0]-lo[0])*100)
out=[]; WALL=[]
for key,r in T.items():
    for leg,lr in r['legs'].items():
        if r['day']==20 and leg=='W': continue
        c=lr['c']; ent=c['05:00']; ex=c['10:00']
        if not ent or not ex: continue
        tE=[ts for ts,_ in frames if utc(ts).strftime('%H:%MZ')==ent['t'] and utc(ts).day==r['day']][0]
        tX=[ts for ts,_ in frames if utc(ts).strftime('%H:%MZ')==ex['t'] and utc(ts).day==r['day']][0]
        sname=SER[r['fuel']][leg]; ms=FR[tE].get((sname,lr['event']),[]); msx={m['id']:m for m in FR[tX].get((sname,lr['event']),[])}
        ts_=two_sided(ms); m0=min(ts_,key=lambda m:abs((m['yb']+m['ya'])/2-.5)); tk=m0['id']
        side='YES' if r['x_c']>0 else 'NO'
        s=rung_slope(ms,tk)   # prob per cent of centre move (rung price moves ~ -dP/dK per unit centre shift)
        mx=msx.get(tk)
        if side=='YES': pe=m0['ya']; qe=m0['yas']; pb=m0['yb']
        else: pe=1-m0['yb']; qe=m0['ybs']; pb=1-m0['ya']
        spread=100*(m0['ya']-m0['yb'])
        row=dict(fuel=r['fuel'],day=r['day'],leg=leg,x=r['x_c'],trig=abs(r['x_c'])>=0.8,rung=tk.split('-')[-1],side=side,entry_t=ent['t'],exit_t=ex['t'],pe=pe,spread_c=spread,slope=s,depth_entry=qe)
        if mx is None or mx.get('yb') is None or mx.get('ya') is None: row['exit']='rung one-sided/absent at exit frame'; out.append(row); continue
        if side=='YES': px=mx['yb']; qx=mx['ybs']
        else: px=1-mx['ya']; qx=mx['yas']
        row.update(px=px,depth_exit=qx)
        for C in (1,100,1000):
            fee=(fee_cents(C,pe)+fee_cents(C,px))/C
            row[f'net_C{C}']=100*(px-pe)-fee; row[f'fee_C{C}']=fee
        row['gross_c']=100*(px-pe)
        # wall at entry: spread + two fees (per-contract, C=100, fee at entry price both legs)
        wall=spread+2*fee_cents(100,pe)/100
        row['wall_c']=wall; row['be_move_c']=wall/(100*s) if s else None
        row['be_slope']=row['be_move_c']/abs(r['x_c']) if s else None
        out.append(row)
json.dump(out,open(OUT+'wall.json','w'),indent=1)
print('TAKER ROUND TRIP per morning/leg: entry first frame >=05:00Z, exit first frame >=10:00Z, rung nearest 50c, direction sign(x); cents per contract')
print('(trig = |x|>=0.8c, the OVERREACT-826/828 trigger; untriggered rows are shown for the wall only)')
for o in out:
    if 'px' not in o: print(f"{o['fuel']:6s} {o['day']} {o['leg']} rung {o['rung']} : {o['exit']}"); continue
    print(f"{o['fuel']:6s} {o['day']} {o['leg']} {o['rung']:>7s} x={o['x']:+.2f}c trig={'Y' if o['trig'] else 'n'} {o['side']:3s} in {o['entry_t']} @{o['pe']:.2f} (spread {o['spread_c']:.1f}c, ask depth {o['depth_entry']:.0f}) out {o['exit_t']} @{o['px']:.2f} (bid depth {o['depth_exit']:.0f}) | gross {o['gross_c']:+.1f}c fee/ct(C=100) {o['fee_C100']:.2f}c NET C=1 {o['net_C1']:+.1f} C=100 {o['net_C100']:+.2f} C=1000 {o['net_C1000']:+.2f}c | slope {o['slope']:.3f}/c wall {o['wall_c']:.2f}c break-even centre move {o['be_move_c']:.2f}c -> break-even slope on |x| {o['be_slope']:.2f}")
tr=[o for o in out if 'px' in o and o['trig']]
print('\nTRIGGERED rows (|x|>=0.8c):',len(tr),'mean net C=100: %.2fc'%(sum(o['net_C100'] for o in tr)/len(tr)) if tr else '')
alln=[o for o in out if 'px' in o]
print('ALL rows with an exit quote:',len(alln),'mean net C=100 %.2fc, mean wall %.2fc, mean break-even centre move %.2fc, median break-even slope on observed |x| %.2f'%(sum(o['net_C100'] for o in alln)/len(alln),sum(o['wall_c'] for o in alln)/len(alln),sum(o['be_move_c'] for o in alln)/len(alln),sorted(o['be_slope'] for o in alln)[len(alln)//2]))
