"""OVERREACT-837 step 4: what would the long-width ('outside') bracket have paid at the first usable frame >= 12 h before the close?
Per event (gas and diesel D, settled print known): at the first frame >=12h to close with a probit fit, take the adjacent strikes
K1 < centre <= K2 that both have two-sided quotes; buy NO@K1 (pays if print <= K1) and YES@K2 (pays if print > K2) at the ASKS,
100 contracts each, taker fee from engine/fees.kalshi_fee (series fee flag ['k',1.0,0]).  payoff = 1 if outside [K1,K2] else 0.
Outcome rule: print bracket (lo,hi] from the P4 csv: YES@K iff hi_print > K  (strictly: print > K); a strike inside (lo,hi) is undecided -> event flagged.
Also the mirror 'inside' (short-width) bracket for comparison.  This is a MEASUREMENT on 3 dates, not evidence.
python3 -I research/notes/overreact-837-d-bracket.py"""
import csv,datetime,json,gzip,glob,collections,sys
sys.path.insert(0,'.')
from engine.fees import kalshi_fee
from statistics import NormalDist
N=NormalDist()
def prints(n):
    r=list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']):(float(x['lo']),float(x['hi'])) for x in r}
PR={'KXAAAGASD':prints('gas'),'KXDIESELD':prints('diesel')}
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
ev=collections.defaultdict(lambda:collections.defaultdict(list))
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    for m in d['markets']:
        if m['series'] in PR and m.get('yb') is not None and m.get('ya') is not None and m.get('strike'):
            ev[(m['series'],m['event'])][d['ts']].append(dict(k=m['strike']['floor'],yb=m['yb'],ya=m['ya'],close=m['close'],ybs=m.get('ybs'),yas=m.get('yas')))
def fit(rows):
    pts=[(r['k'],(r['yb']+r['ya'])/2) for r in rows if 0.04<(r['yb']+r['ya'])/2<0.96 and r['ya']-r['yb']<=0.04]
    if len(pts)<3: return None
    xs=[N.inv_cdf(1-m) for k,m in pts]; ys=[k for k,m in pts]
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys); sxx=sum((x-mx)**2 for x in xs)
    if sxx==0: return None
    s=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx
    return (my-s*mx) if s>0 else None
C=100
tot=[]
for (ser,e),fr in sorted(ev.items()):
    ds=datetime.date(2026,12,int(e[-2:]))
    if ds not in PR[ser]: continue
    lo,hi=PR[ser][ds]
    close=fr[min(fr)][0]['close']
    for ts in sorted(fr):
        if (close-ts)/3600<12: break
        c=fit(fr[ts])
        if c is None: continue
        rows=sorted(fr[ts],key=lambda r:r['k'])
        below=[r for r in rows if r['k']<=c]; above=[r for r in rows if r['k']>c]
        if not below or not above: continue
        r1=below[-1]; r2=above[0]
        # outcome: YES@K iff print>K ; print in (lo,hi]
        def yes(K):
            if K<=lo: return 1
            if K>=hi: return 0
            return None
        y1,y2=yes(r1['k']),yes(r2['k'])
        no_ask1=1-r1['yb']; yes_ask2=r2['ya']
        cost=no_ask1+yes_ask2; fees=(kalshi_fee(no_ask1,C)+kalshi_fee(yes_ask2,C))/C
        # inside bracket = YES@K1 + NO@K2
        yes_ask1=r1['ya']; no_ask2=1-r2['yb']
        cost_in=yes_ask1+no_ask2; fees_in=(kalshi_fee(yes_ask1,C)+kalshi_fee(no_ask2,C))/C
        if y1 is None or y2 is None:
            print(ser[2:5],ds,'strike inside print bracket - outcome undecided',r1['k'],r2['k'],(lo,hi)); break
        out=1 if (y1==0 or y2==1) else 0   # outside: print<=K1 (YES@K1 false) or print>K2
        pay=out; pay_in=1+(1-out)   # inside bracket (YES@K1 + NO@K2) pays 1, or 2 if K1<print<=K2
        imp=(1-(r1['yb']+r1['ya'])/2)+(r2['yb']+r2['ya'])/2   # mid-implied P(outside)
        print('%s %s lead %.1fh centre %.4f K1 %.3f K2 %.3f | outside: cost %.3f+fee %.3f payoff %d net %+.3f | inside: cost %.3f+fee %.3f payoff %d net %+.3f | sizes yb1 %s ya2 %s'%(
          ser[2:5],ds,(close-ts)/3600,c,r1['k'],r2['k'],cost,fees,pay,pay-cost-fees,cost_in,fees_in,pay_in,pay_in-cost_in-fees_in,r1['ybs'],r2['yas']))
        print('     mid-implied P(outside) %.3f vs realised %d ; min displayed size on the two ask legs %s'%(imp,out,min(r1['ybs'] or 0,r2['yas'] or 0)))
        tot.append((ser,ds,pay-cost-fees,pay_in-cost_in-fees_in,imp,out))
        break
print('mean mid-implied P(outside) %.3f vs realised %.3f over %d events (3 distinct dates; gas and diesel of one date are one cluster)'%(sum(t[4] for t in tot)/len(tot),sum(t[5] for t in tot)/len(tot),len(tot)))
print('events',len(tot),'mean net outside %.3f  inside %.3f (dollars per 1 contract-pair)'%(sum(t[2] for t in tot)/max(1,len(tot)),sum(t[3] for t in tot)/max(1,len(tot))))
