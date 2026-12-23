"""OVERREACT-828 datum: per morning (12-20..12-23), gas AND diesel: D-ladder centre c_D before the 04:59Z close, previous print A, realised print p,
W and M centres at pre-close, 05:00 (entry), 07:30, 08:32, 09:32, 10:00 (exit), 12:00, 14:00, 16:00 Z. Writes morning_table.json. python3 -I from repo root."""
import sys,json,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
frames=load(); tab=centres(frames)
OUT='research/notes/p4-overreact-828-datum-2026-12-23/'
LEGS={'gas':{'D':'KXAAAGASD','W':'KXAAAGASW','M':'KXAAAGASM','A':GAS,'HW':GAS_HW},
      'diesel':{'D':'KXDIESELD','W':'KXDIESELW','M':'KXDIESELMON','A':DSL,'HW':DSL_HW}}
WEV={20:'26DEC21',21:None,22:'26DEC28',23:'26DEC28'}   # W event live on the morning (12-21 morning: W-21 closed 04:54Z, W-28 not yet listed)
WNOTE={20:'W-21 settles in ~19h: it is a day-ahead ladder, not comparable'}
PTS=[('pre',None),('05:00',(5,0)),('07:30',(7,30)),('08:32',(8,32)),('09:32',(9,32)),('10:00',(10,0)),('12:00',(12,0)),('14:00',(14,0)),('16:00',(16,0))]
def pick(ser,day,key):
    name,hm=key
    if name=='pre': return last_before(ser,dt(day,4,59))
    t=dt(day,*hm)
    return first_at_or_after(ser,t,45) if name in('05:00','10:00') else nearest(ser,t,25)
res={}
for fuel,L in LEGS.items():
    for day in (20,21,22,23):
        ev=f'26DEC{day}'
        Dser=tab.get((L['D'],ev),{})
        tl=last_before(Dser,dt(day,4,59))
        if tl is None: continue
        cD=Dser[tl]; A=L['A'][day-1]; p=L['A'][day]
        row={'fuel':fuel,'day':day,'A':A,'p':p,'cD':cD,'cD_frame':utc(tl).strftime('%m-%d %H:%MZ'),
             'x_c':100*(cD-A),'p_minus_A_c':100*(p-A),'p_minus_cD_c':100*(p-cD),'p_hw_c':100*L['HW'][day],'A_hw_c':100*L['HW'][day-1],'legs':{}}
        for leg,sk in (('W',WEV[day]),('M','26DEC31')):
            if sk is None: continue
            ser=tab.get((L[leg],sk),{}); r={'event':sk,'c':{}}
            for key in PTS:
                ts=pick(ser,day,key)
                r['c'][key[0]]=None if ts is None else {'t':utc(ts).strftime('%H:%MZ'),'v':ser[ts]}
            res_=r['c']
            if leg=='W' and day in WNOTE: r['note']=WNOTE[day]
            row['legs'][leg]=r
        res[f'{fuel}|{day}']=row
json.dump(res,open(OUT+'morning_table.json','w'),indent=1)
for k,r in res.items():
    print(f"\n{r['fuel'].upper()} morning {r['day']}-Dec: A={r['A']:.4f}  c_D={r['cD']:.4f} (frame {r['cD_frame']})  x=c_D-A={r['x_c']:+.2f}c | print p={r['p']:.4f}(+-{r['p_hw_c']:.2f}c) p-A={r['p_minus_A_c']:+.2f}c p-c_D={r['p_minus_cD_c']:+.2f}c")
    for leg,lr in r['legs'].items():
        c=lr['c']; base=c['07:30']
        s=' '.join(f"{k}:{('%.4f'%v['v'])+'@'+v['t'] if v else '  -  '}" for k,v in c.items())
        print(f"   {leg}-{lr['event']} centres: {s}"+(f"  [{lr['note']}]" if 'note' in lr else ''))
        if base:
            d=' '.join(f"{k}:{100*(v['v']-base['v']):+.2f}" if v else f'{k}:-' for k,v in c.items())
            print(f"        change vs 07:30Z (c): {d}")
