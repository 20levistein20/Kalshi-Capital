"""OVERREACT-828 datum: the 45 state daily-change books KXAAAGASCD<ST> for 12-22 and 12-23 (read-only on data/snaps).
Buckets (rules text, connector): LD <=-1.5c, SD (-1.5,-0.5], MC (-0.5,0.5), SI [0.5,1.5), LI >=1.5 (cents per gallon vs the previous calendar day).
Winner of a state-event = bucket with last trade >= 0.95 in the final recorded frame (unique), as in overreact_828_state_books.py; a few are cross-checked by connector (see note).
Outputs: decided-count timeline, pre-close implied mean change (mid-price weighted) vs national print, realised state-minus-national dispersion,
naive 'national print -> state bucket' hit rate vs the market's own pre-publication favourite, and the book-sum (lock) check. python3 -I from repo root."""
import sys,os,json,gzip,glob,collections,statistics as S
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT='research/notes/p4-overreact-828-datum-2026-12-23/'
W=json.load(open('research/notes/overreact_828_state_weights.json'))['kbbl']
B=['LD','SD','MC','SI','LI']; REP={'LD':-2.0,'SD':-1.0,'MC':0.0,'SI':1.0,'LI':2.0}
NAT={'26DEC22':(100*(GAS[22]-GAS[21]),25),'26DEC23':(100*(GAS[23]-GAS[22]),25)}   # national change, cents (+- bracket hw: 12-22 +-0.25 ; 12-23 +-0.5 since both ends are brackets)
panel=collections.defaultdict(lambda:collections.defaultdict(dict))
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f))
    for m in d['markets']:
        s=m['series']
        if s.startswith('KXAAAGASCD') and m['event'].split('-')[-1] in NAT:
            panel[(s[10:],m['event'].split('-')[-1])][d['ts']][m['id'].split('-')[-1]]=m
WIN={}; FINAL={}
for k,fr in panel.items():
    tl=max(fr); FINAL[k]=tl
    w=[b for b in B if (fr[tl].get(b,{}).get('last') or 0)>=.95]
    if len(w)==1: WIN[k]=w[0]
print('states per event:',{ev:sum(1 for (s,e) in panel if e==ev) for ev in NAT})
print('winners identified from final-frame last>=0.95:',{ev:sum(1 for (s,e) in WIN if e==ev) for ev in NAT})
print('final recorded frame (UTC):',{ev:sorted({utc(FINAL[k]).strftime('%m-%d %H:%MZ') for k in FINAL if k[1]==ev}) for ev in NAT})
print('\n1. DECIDED COUNT by frame (states with a bucket last>=0.95 / states in frame), 04-10Z:')
for ev in NAT:
    fr_ts=sorted({t for k,fr in panel.items() if k[1]==ev for t in fr}); row=[]
    for t in fr_ts:
        h=utc(t).hour+utc(t).minute/60
        if not 4<=h<=10: continue
        n=sum(1 for k,fr in panel.items() if k[1]==ev and t in fr and any((fr[t].get(b,{}).get('last') or 0)>=.95 for b in B)); tot=sum(1 for k,fr in panel.items() if k[1]==ev and t in fr)
        row.append(f'{utc(t).strftime("%H:%M")} {n}/{tot}')
    print(' ',ev,' | '.join(row))
print('\n2. PRE-CLOSE IMPLIED vs NATIONAL: at each frame 07:00-09:00Z, EIA-weighted mean over states of the mid-price-weighted bucket representative (reps -2,-1,0,+1,+2 c; tails are open so this is coarse), states whose book is not yet decided only')
for ev,(nat,_) in NAT.items():
    print(f'  {ev}: national print change {nat:+.2f}c (bracket-mid, +-0.25c/-0.5c)')
    for t in sorted({t for k,fr in panel.items() if k[1]==ev for t in fr}):
        h=utc(t).hour+utc(t).minute/60
        if not 6.5<=h<=9.2: continue
        num=den=0;n=0;und=0
        for k,fr in panel.items():
            if k[1]!=ev or t not in fr: continue
            rows=fr[t]; lasts={b:(rows.get(b,{}).get('last') or 0) for b in B}
            if max(lasts.values())>=.95: continue
            ps={}
            for b in B:
                m=rows.get(b)
                if m and m.get('yb') is not None and m.get('ya') is not None: ps[b]=(m['yb']+m['ya'])/2
                elif m and m.get('last') is not None: ps[b]=m['last']
                else: ps[b]=0.0
            z=sum(ps.values())
            if z<=0: continue
            e=sum(REP[b]*ps[b] for b in B)/z; num+=W[k[0]]*e; den+=W[k[0]]; n+=1
        decided=sum(1 for k,fr in panel.items() if k[1]==ev and t in fr)-n
        print(f'     {utc(t).strftime("%H:%M")}Z undecided states {n}, weight {100*den/sum(W.values()):.0f}% US, implied mean change {num/den if den else float("nan"):+.2f}c  (decided {decided})')
print('\n3. REALISED state-minus-national change (winner bucket rep, EIA-weighted mean) and dispersion:')
for ev,(nat,_) in NAT.items():
    ks=[k for k in WIN if k[1]==ev]; reps=[REP[WIN[k]] for k in ks]; wts=[W[k[0]] for k in ks]
    mean=sum(r*w for r,w in zip(reps,wts))/sum(wts)
    cnt=collections.Counter(WIN[k] for k in ks)
    print(f'  {ev}: n={len(ks)} states ({100*sum(wts)/sum(W.values()):.0f}% US weight); bucket counts {dict(cnt)}; weighted mean rep {mean:+.2f}c vs national {nat:+.2f}c (error {mean-nat:+.2f}c); unweighted sd of rep {S.pstdev(reps):.2f}c; share of states in the bucket containing the national change: ',end='')
    nb='LD' if nat<=-1.5 else 'SD' if nat<=-0.5 else 'MC' if nat<0.5 else 'SI' if nat<1.5 else 'LI'
    print(f'{nb} -> {sum(1 for k in ks if WIN[k]==nb)}/{len(ks)} = {100*sum(1 for k in ks if WIN[k]==nb)/len(ks):.0f}%')
print('\nNOTE 12-23: 26 of 45 state books closed between the 08:04Z and 08:35Z frames (connector close_time: TX 08:13:53Z, CA 08:27:50Z, RI 08:28:04Z) and were NOT decided (last>=0.95) at 08:04Z, so the 12-23 winner set below is the 19 already-decided states only: a selected sample (confident favourites). Treat every 12-23 hit-rate as biased upward.')
print('\n4. MARKET FAVOURITE vs NATIONAL-PRINT RULE, last frame before 07:30Z and before 08:00Z (favourite = max last; hit if equals winner):')
for ev,(nat,_) in NAT.items():
    nb='LD' if nat<=-1.5 else 'SD' if nat<=-0.5 else 'MC' if nat<0.5 else 'SI' if nat<1.5 else 'LI'
    for hh,mm in ((7,30),(8,0)):
        tcut=dt(int(ev[-2:]),hh,mm).timestamp(); hit=hitn=tot=0
        for k,w in WIN.items():
            if k[1]!=ev: continue
            ts=[t for t in panel[k] if t<=tcut]
            if not ts: continue
            rows=panel[k][max(ts)]; lasts={b:(rows.get(b,{}).get('last') or 0) for b in B}; fav=max(lasts,key=lasts.get)
            tot+=1; hit+=(fav==w); hitn+=(nb==w)
        print(f'  {ev} frames<=~{hh:02d}:{mm:02d}Z: market favourite right {hit}/{tot} ({100*hit/max(tot,1):.0f}%); naive national-bucket rule ({nb} everywhere) right {hitn}/{tot} ({100*hitn/max(tot,1):.0f}%)')
print('\n5. BOOK-SUM CHECK in frames 07:00-final: min over states of sum of YES asks (<1 = lock) and max of sum of YES bids (>1 = lock), prices in dollars:')
for ev in NAT:
    lo=(9,None);hi=(0,None);nf=0
    for k,fr in panel.items():
        if k[1]!=ev: continue
        for t,rows in fr.items():
            h=utc(t).hour+utc(t).minute/60
            if h<7: continue
            if all(rows.get(b,{}).get('ya') is not None for b in B):
                s=sum(rows[b]['ya'] for b in B); nf+=1
                if s<lo[0]: lo=(s,(k[0],utc(t).strftime('%H:%M')))
            if all(rows.get(b,{}).get('yb') is not None for b in B):
                s=sum(rows[b]['yb'] for b in B)
                if s>hi[0]: hi=(s,(k[0],utc(t).strftime('%H:%M')))
    print(f'  {ev}: frames with a full ask set {nf}; min ask-sum {lo}; max bid-sum {hi}')
print('\n6. LAST frame before close: price of the eventual winner (YES mid / last / ask) and spread; money left on the table for a taker buying the winner at the ask at the last frame:')
for ev in NAT:
    rows=[]
    for k,w in WIN.items():
        if k[1]!=ev: continue
        m=panel[k][FINAL[k]].get(w)
        rows.append((k[0],utc(FINAL[k]).strftime('%H:%M'),m.get('yb'),m.get('ya'),m.get('last'),m.get('yas'),m.get('vol24')))
    asks=[r[3] for r in rows if r[3] is not None]; 
    print(f'  {ev}: n={len(rows)} winner ask present {len(asks)}; ask median {S.median(asks) if asks else None}; ask<0.97 in {sum(1 for a in asks if a<0.97)} state-events',
          [ (r[0],r[1],r[2],r[3],r[5]) for r in sorted(rows,key=lambda r:(r[3] if r[3] is not None else 9)) if r[3] is not None and r[3]<0.97][:12])
json.dump({f'{k[0]}|{k[1]}':{'win':WIN.get(k),'final':utc(FINAL[k]).strftime('%m-%d %H:%MZ')} for k in panel},open(OUT+'cd_winners.json','w'),indent=0)

print('\n7. BUY-THE-FAVOURITE AT THE ASK in the last frame at or before 08:02Z (12-22: all 45 winners known, unbiased; 12-23: decided-only, biased, shown for completeness). Per contract, cents; taker fee 0.07*P*(1-P) unrounded:')
for ev,cut in (('26DEC22',(8,3)),('26DEC23',(8,5))):
    tcut=dt(int(ev[-2:]),*cut).timestamp(); n=0;g=0;f=0;wins=0;skipped=0;rows=[]
    for k,w in WIN.items():
        if k[1]!=ev: continue
        ts=[t for t in panel[k] if t<=tcut]
        if not ts: continue
        r=panel[k][max(ts)]; fav=max(B,key=lambda b:(r.get(b,{}).get('last') or 0)); m=r.get(fav,{})
        if m.get('ya') is None: skipped+=1; continue
        P=m['ya']; n+=1; wins+=(fav==w); g+=100*((fav==w)-P); f+=7*P*(1-P); rows.append((k[0],fav,P,fav==w,m.get('yas')))
    print(f'  {ev}: favourites with an ask {n} (no ask: {skipped}); hit {wins}/{n}; mean gross {g/max(n,1):+.2f}c, mean taker fee {f/max(n,1):.2f}c, net {(g-f)/max(n,1):+.2f}c per contract; mean ask {sum(r[2] for r in rows)/max(n,1):.3f}; misses',[(r[0],r[1],r[2]) for r in rows if not r[3]])
