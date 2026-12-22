"""CROSSTENOR-609 S0: realised vol of the perps per TRADING hour (all returns incl. reopen gaps, divided by contiguous open hours),
7/14/30 calendar-day windows ending at the last candle, annualised with 252*23 trading hours. Read-only: data/cache/perp_candles.json.
Run: python3 -I research/notes/crosstenor-609-rv-2026-12-22.py"""
import json,math
d=json.load(open('data/cache/perp_candles.json'))['candles']
H=252*23
names={'KXBRENTFUTURE':'BRENT','KXWTIFUTURE':'WTI','KXGOLDPERP':'GOLD','KXSILVERPERP':'SILVER','KXHHGASFUTURE':'NATGAS','KXCOPPERPERP':'COPPER'}
print('perp last_candle_open_utc windows(cal days): annualised realised vol per trading hour; ntr=contiguous 1h returns; ngap=returns spanning a closure; gapshare=share of sum r^2 in gap returns')
for k,u in names.items():
    c=d[k]; last=c[-1][0]
    out=[]
    for w in (7,14,30):
        rs=[];gaps=[]
        for a,b in zip(c,c[1:]):
            if b[0]<last-w*86400: continue
            if a[4]<=0 or b[4]<=0: continue
            r=math.log(b[4]/a[4])
            if b[0]-a[0]<=3600+1: rs.append(r)
            else: gaps.append(r)
        n=len(rs)
        if n<20: out.append((w,None)); continue
        tot=sum(x*x for x in rs)+sum(x*x for x in gaps)
        vol=math.sqrt(tot/n*H)
        vol_nogap=math.sqrt(sum(x*x for x in rs)/n*H)
        gs=sum(x*x for x in gaps)/tot
        # trimmed: drop single largest |r|
        allr=sorted(rs+gaps,key=lambda x:-abs(x))
        tt=tot-allr[0]**2
        out.append((w,round(vol,3),round(vol_nogap,3),n,len(gaps),round(gs,2),round(math.sqrt(tt/n*H),3)))
    print(u,k,out)
