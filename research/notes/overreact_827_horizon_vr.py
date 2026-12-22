#!/usr/bin/env python3
"""OVERREACT-827 part 3: is the 0.5-0.8 'implied / realised-hourly-sd' ratio real or a variance-ratio artefact?
Realised sd of the 12:00Z -> 22:00Z log return on weekdays (hourly candle closes, 30 days, release days excluded), vs sqrt(10) x hourly sd,
vs ladder-implied sd (s/S) at the 12:0xZ frame of 12-21 (Mon) for the same 10 h.  Read-only.  python3 -I research/notes/overreact_827_horizon_vr.py"""
import json, os, math, datetime, statistics as st
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
U = datetime.timezone.utc
C = json.load(open(f'{R}/data/cache/perp_candles.json'))['candles']
F = json.load(open(f'{R}/research/notes/overreact_827_fits.json'))  # ts,ser,event,tau,S,c,s,n,rmse
M = {'KXGOLDD':'KXGOLDPERP','KXSILVERD':'KXSILVERPERP','KXCOPPERD':'KXCOPPERPERP','KXBRENTD':'KXBRENTFUTURE','KXWTI':'KXWTIFUTURE'}
EX = {'2026-12-04','2026-12-10','2026-12-15'}
for ser,p in M.items():
    by = {datetime.datetime.fromtimestamp(r[0],U).strftime('%Y-%m-%d %H'):r for r in C[p]}
    # candle labelled 12:00 closes at 13:00Z; use close of the 11:00-12:00 candle (=12:00Z) to close of 21:00 candle (=22:00Z)
    d10=[]; h1=[]
    days = sorted({k[:10] for k in by})
    for d in days:
        wd = datetime.datetime.strptime(d,'%Y-%m-%d').weekday()
        if wd>=5 or d in EX: continue
        a=by.get(d+' 11'); b=by.get(d+' 21')
        if a and b and a[2]>a[3] and b[2]>b[3]: d10.append(math.log(b[4]/a[4]))
        for h in range(12,21):
            x=by.get(f'{d} {h:02d}'); y=by.get(f'{d} {h-1:02d}')
            if x and y and x[2]>x[3]: h1.append(math.log(x[4]/y[4]))
    sd10=math.sqrt(sum(v*v for v in d10)/len(d10)); sdh=st.pstdev(h1)
    imp=[(r[6]/r[4], r[3]) for r in F if r[1]==ser and 'GOLDD'==ser or False]
    fr=[r for r in F if r[1]==ser and abs(datetime.datetime.fromtimestamp(r[0],U).hour+datetime.datetime.fromtimestamp(r[0],U).minute/60-12.0)<0.3 and datetime.datetime.fromtimestamp(r[0],U).day==21 and 9.5<r[3]<10.6]
    iv=[(r[6]/r[4]*1e4, r[3]) for r in fr]
    print(f'{ser:10s} 12->22Z realised rms {sd10*1e4:6.1f}bp (n={len(d10)} days) | sqrt(10) x hourly sd {sdh*math.sqrt(10)*1e4:6.1f}bp (VR={ (sd10/(sdh*math.sqrt(10)))**2:.2f}) | implied sd at Mon 12-21 ~12Z frame: '+(', '.join(f'{a:.1f}bp (tau {t:.2f}h)' for a,t in iv) or 'n/a'))
