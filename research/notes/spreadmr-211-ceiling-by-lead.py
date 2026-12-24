"""SPREADMR-211 step 2 (read-only, stdlib, python3 -I from repo root): where in the life of a daily AAA event does a taker quote
exist AND is there still something to gain?  For every frame of the settled D events 12-21..12-23 (gas and diesel):
 - near-money rungs = two-sided, mid in [0.10,0.90]; spread = ask-bid; size = min(displayed bid size, ask size) in contracts
 - PERFECT-FORESIGHT ceiling per frame: best over near-money rungs of (outcome - ask - fee) [buy YES] or (bid - outcome - fee) [sell YES],
   fee = ceil(0.07*C*p*(1-p)) per contract at C=25 (engine/fees.py), outcome from the settled print bin (0.5c bin; rung outcome = print > strike).
   This is an UPPER bound on any signal: a real signal captures a fraction f of it; f must exceed the printed breakeven f*.
No signal is tested here; this is the structural cost map. Outcome = published print (known only after the event)."""
import csv,datetime,gzip,glob,json,math,collections,statistics as st
def load(n):
    r=list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']):(float(x['lo']),float(x['hi'])) for x in r}
PR={'gas':load('gas'),'diesel':load('diesel')}
SER={'KXAAAGASD':'gas','KXDIESELD':'diesel'}
def fee(p,C=25): return math.ceil(0.07*C*p*(1-p)*100-1e-9)/100/C
rows=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f,'rt'))
    ev=collections.defaultdict(list)
    close={}
    for m in d['markets']:
        if m['series'] in SER and m.get('strike') and m['strike'].get('floor') is not None:
            ev[(m['series'],m['event'])].append(m); close[(m['series'],m['event'])]=m['close']
    for (s,e),ms in ev.items():
        fu=SER[s]; t_=e.split('-')[-1]; dt=datetime.date(2000+int(t_[:2]),'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split().index(t_[2:5])+1,int(t_[5:7]))
        if dt not in PR[fu] or dt<datetime.date(2026,12,21): continue
        lo,hi=PR[fu][dt]
        lead=(close[(s,e)]-d['ts'])/3600
        best=-9;bsz=0;sp=[];sz=[];n=0
        for m in ms:
            if m.get('yb') is None or m.get('ya') is None: continue
            mid=(m['yb']+m['ya'])/2
            if not 0.10<=mid<=0.90: continue
            k=m['strike']['floor']; out=1.0 if (lo+hi)/2>k else 0.0   # bins are 0.5c wide and strikes sit on bin edges: no ambiguity
            n+=1; sp.append(m['ya']-m['yb']); sz.append(min(m['ybs'],m['yas']))
            for v in (out-m['ya']-fee(m['ya']), m['yb']-out-fee(m['yb'])):
                if v>best: best=v
        rows.append((fu,e[-5:],lead,n,st.median(sp) if sp else None,st.median(sz) if sz else None,best if n else None))
print('lead bucket (h to 04:59Z close) | frames | frames with >=1 near-money two-sided rung | median spread (c) | median min-size | perfect-foresight ceiling, mean / median (c per contract, net of fee, at the touch)')
for fu in('gas','diesel'):
    print(fu)
    for a,b in((14,17),(10,14),(6,10),(3,6),(1,3),(0,1)):
        s=[r for r in rows if r[0]==fu and a<=r[2]<b]
        q=[r for r in s if r[3]>0]
        if not s: continue
        print('  %2d-%2d h | %3d | %3d | %s | %s | %s'%(a,b,len(s),len(q),
          '%.1f'%(100*st.median(r[4] for r in q)) if q else '-', '%.0f'%st.median(r[5] for r in q) if q else '-',
          '%.1f / %.1f'%(100*st.mean(r[6] for r in q),100*st.median(r[6] for r in q)) if q else '-'))
print('\nframes by event:',{(fu,e):sum(1 for r in rows if r[0]==fu and r[1]==e) for fu in('gas','diesel') for e in sorted({r[1] for r in rows})})
