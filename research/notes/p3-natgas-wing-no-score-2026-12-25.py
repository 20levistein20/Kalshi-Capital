"""p3-natgas-wing-no-score-2026-12-25: score the T5 wing-NO rule of crosstenor-r-20261224-natgas-twin on the settled KXNATGASW-26DEC2417.
Read-only (data/snaps, data/meta/settled.json), stdlib only, deterministic, no network.  Run from repo root: python3 -I research/notes/p3-natgas-wing-no-score-2026-12-25.py

PRE-DECLARED RULE (carried over unchanged from the T5 section of the twin note; the rule and filters were fixed there, before outcomes existed; this script
only re-implements them in stdlib and prints the frame-level trade table BEFORE the settlement constants are joined; honesty note: the author already knew the
settle bracket from get_market reads when writing this file, so the join code is kept after the frame section and nothing in the rule depends on it):
 Frame filter: frame has KXNATGASD-26DEC2417 and KXNATGASW-26DEC2417 markets with yb and ya.  Ladder points = rungs with ask-bid<=0.10 and 0.03<mid<0.97.
   Both ladders need >=3 points; normal fit 1-Phi((k-m)/s) by least squares on mids (3 starts, Nelder-Mead, deterministic); both fit rms<=0.03.
 Candidate rung: W rung with floor k > max(D point floors)+0.05, yb>0, C=min(10,ybs)>=1.   Pf = D-fit P(>k) = 1-Phi((k-m_D)/s_D).
 RULE: if Pf < yb (W yes bid), buy NO at the NO ask recorded as 1-yb (the yes-bid-implied NO ask), hold to settlement.
 P&L per contract = 1[NO wins] - (1-yb) - fee100/100,  fee100 = ceil(0.07*100*P*(1-P)) in dollars rounded UP to the cent (total for 100 lots), P = 1-yb  (100-lot basis).
   Displayed depth (ybs) is reported but NOT used to cap the size: 100 contracts are mostly not displayed (see depth column).
 Also printed, for fidelity to the note: the 'all candidate' (no Pf<yb condition) scoring.
 Independence: ALL frames and rungs of one weekly event share ONE settlement print -> one cluster.  Cluster-level P&L = mean over that event's trades.
 Required clusters for a 3c edge: n = ((z_a+z_b)*sigma/0.03)^2 with sigma = sqrt(p(1-p)) of the NO payoff (p = rung yes prob), z_a=1.645 (one-sided 5%), z_b=0.84 (80% power).
 NOT claimed: any edge.  Verdict wording is in the .md note.
"""
import gzip,json,glob,math,datetime,collections,statistics as st
Phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
U=lambda ts:datetime.datetime.fromtimestamp(ts,datetime.timezone.utc)
def fee100(P): return math.ceil(0.07*100*P*(1-P)*100-1e-9)/100.0   # TOTAL dollars for a 100-lot, rounded up to the cent; per contract = /100
def nm(f,x0,step,it=600):
    n=len(x0);S=[list(x0)]+[[x0[j]+(step[j] if j==i else 0) for j in range(n)] for i in range(n)]
    V=[f(s) for s in S]
    for _ in range(it):
        o=sorted(range(n+1),key=lambda i:V[i]);S=[S[i] for i in o];V=[V[i] for i in o]
        c=[sum(S[i][j] for i in range(n))/n for j in range(n)]
        r=[c[j]+(c[j]-S[-1][j]) for j in range(n)];fr=f(r)
        if fr<V[0]:
            e=[c[j]+2*(c[j]-S[-1][j]) for j in range(n)];fe=f(e)
            S[-1],V[-1]=(e,fe) if fe<fr else (r,fr)
        elif fr<V[-2]: S[-1],V[-1]=r,fr
        else:
            k=[c[j]+0.5*(S[-1][j]-c[j]) for j in range(n)];fk=f(k)
            if fk<V[-1]: S[-1],V[-1]=k,fk
            else:
                for i in range(1,n+1):
                    S[i]=[S[0][j]+0.5*(S[i][j]-S[0][j]) for j in range(n)];V[i]=f(S[i])
    i=min(range(n+1),key=lambda i:V[i]);return S[i],V[i]
def fit(pts):
    pts=sorted(pts);K=[k for k,_ in pts];P=[p for _,p in pts]
    # mu0: strike where P crosses 0.5 (linear interpolation on descending P)
    mu0=K[0]
    if P[0]>=0.5>=P[-1]:
        for i in range(len(K)-1):
            if P[i]>=0.5>=P[i+1]:
                mu0=K[i] if P[i]==P[i+1] else K[i]+(P[i]-0.5)/(P[i]-P[i+1])*(K[i+1]-K[i]);break
    elif P[0]<0.5: mu0=K[0]
    else: mu0=K[-1]
    sd0=max((K[-1]-K[0])/3,1e-9);best=None
    for s0 in (sd0*.3,sd0,sd0*3):
        f=lambda x:sum((1-Phi((k-x[0])/max(abs(x[1]),1e-9))-p)**2 for k,p in zip(K,P))
        x,v=nm(f,[mu0,s0],[sd0*.2,sd0*.2])
        if best is None or v<best[1]:best=(x,v)
    return best[0][0],abs(best[0][1]),math.sqrt(best[1]/len(K))
TAG='26DEC2417'
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
def scan(frames):
  trades=[];nboth=0;nfit=0
  for fp in frames:
    d=json.load(gzip.open(fp));T=U(d['ts']).strftime('%m-%d %H:%MZ')
    D=[m for m in d['markets'] if m['series']=='KXNATGASD' and TAG in m['id'] and m.get('yb') is not None and m.get('ya') is not None]
    W=[m for m in d['markets'] if m['series']=='KXNATGASW' and TAG in m['id'] and m.get('yb') is not None and m.get('ya') is not None]
    if not D or not W: continue
    nboth+=1;mid=lambda q:(q['yb']+q['ya'])/2
    pts=lambda L:[(m['strike']['floor'],mid(m)) for m in L if m['ya']-m['yb']<=0.10 and 0.03<mid(m)<0.97]
    pd_,pw=pts(D),pts(W)
    if len(pd_)<3 or len(pw)<3: continue
    fd,fw=fit(pd_),fit(pw)
    if not(fd[2]<=0.03 and fw[2]<=0.03): continue
    nfit+=1;kmax=max(k for k,_ in pd_)
    for m in W:
        k=m['strike']['floor']
        if k>kmax+0.05 and m['yb']>0 and int(min(10,m['ybs']))>=1:
            Pf=1-Phi((k-fd[0])/fd[1]);no=round(1-m['yb'],2)
            trades.append(dict(T=T,tk=m['id'][2:],k=k,yb=m['yb'],ybs=m['ybs'],Pf=Pf,no=no,fee=fee100(no)/100,rule=Pf<m['yb']))
  return trades,nboth,nfit
trades,nboth,nfit=scan(frames)
# replication check against the twin note's ledger (its output said 201 frames, 30 both-quoted, T5 medians 3.299: yb .130 / D-fit .091; 3.399: .040/.011)
r0,nb0,nf0=scan(frames[:201])
print('REPLICATION on first 201 frames (twin note ledger): both-quoted',nb0,'(note: 30); fit-pass',nf0,'(note T2 rows: 22)')
for tk in sorted(set(t['tk'] for t in r0)):
    v=[t for t in r0 if t['tk']==tk];print('  ',tk,'n=%d median yb=%.3f median D-fit P=%.3f'%(len(v),st.median(t['yb'] for t in v),st.median(t['Pf'] for t in v)))
print('(note T5 frames/ yb / Pf: 3.199 11/.380/.358; 3.299 22/.130/.091; 3.399 22/.040/.011; 3.499 22/.010/.001; 3.599 18/.010/.000; 3.699 6/.010/.000)\n')
print('FULL LEDGER (240 frames, to 2026-12-25 01:58Z):')
print('frames in ledger',len(frames),'; frames with D and W of',TAG,':',nboth,'; passing fit filters:',nfit,'; candidate rung-frames:',len(trades),'; rule-true:',sum(t['rule'] for t in trades))
print('frame range of candidates:',min(t['T'] for t in trades),'..',max(t['T'] for t in trades))
byk=collections.defaultdict(list)
for t in trades: byk[t['tk']].append(t)
print('\nFRAME TABLE (before outcomes): rung, frames, rule-true frames, median yes-bid, median D-fit P, median NO ask, fee100/ct, median displayed yes-bid size')
for tk,v in sorted(byk.items()):
    print('%-28s n=%2d rule=%2d  yb=%.3f  Pf=%.3f  noask=%.2f  fee=%.3f  ybs_med=%.1f  share ybs>=100: %.2f'%(tk,len(v),sum(t['rule'] for t in v),st.median(t['yb'] for t in v),st.median(t['Pf'] for t in v),st.median(t['no'] for t in v),st.median(t['fee'] for t in v),st.median(t['ybs'] for t in v),sum(t['ybs']>=100 for t in v)/len(v)))

# ---- OUTCOME JOIN (after the frame section).  Source: Kalshi connector get_market, all status=finalized, fetched 2026-12-25T02:10Z.  YES>k means close print > k.
RESULT={'T3.099':'yes','T3.199':'no','T3.299':'no','T3.399':'no','T3.499':'no','T3.599':'no','T3.699':'no','T3.799':'no'}
print('\nSETTLE (get_market result, finalized): '+', '.join('%s=%s'%(k,v) for k,v in RESULT.items()))
yes=[float(k[1:]) for k,v in RESULT.items() if v=='yes'];no_=[float(k[1:]) for k,v in RESULT.items() if v=='no']
print('=> settle bracket: %.3f < S <= %.3f  (highest YES rung %.3f, lowest NO rung %.3f); every wing rung >= 3.199 resolved NO, so a NO buyer wins on all of them'%(max(yes),min(no_),max(yes),min(no_)))
def pnl(t): return (1.0 if RESULT[t['tk'].split('-')[-1]]=='no' else 0.0)-t['no']-t['fee']
print('\nPER-RUNG realised P&L per contract, buy NO at 1-yb, held to settlement, fee on 100-lot basis (cents)')
print('%-28s %s   %s'%('rung','RULE (Pf<yb): n  mean  min  max  | gross-of-fee mean','ALL candidates: n mean'))
for tk,v in sorted(byk.items()):
    r=[t for t in v if t['rule']];a=[pnl(t) for t in v]
    rr=[pnl(t) for t in r];g=[pnl(t)+t['fee'] for t in r]
    print('%-28s rule n=%2d mean=%6.2fc min=%6.2fc max=%6.2fc gross=%6.2fc | all n=%2d mean=%6.2fc | settle=%s'%(tk,len(r),100*st.mean(rr) if rr else float('nan'),100*min(rr) if rr else float('nan'),100*max(rr) if rr else float('nan'),100*st.mean(g) if g else float('nan'),len(a),100*st.mean(a),RESULT[tk.split('-')[-1]]))
R=[t for t in trades if t['rule']]
print('\nPOOLED rule trades: n rung-frames=%d (NOT independent); mean P&L=%.2fc/ct; per-frame-equal-weight and per-rung-equal-weight means below'%(len(R),100*st.mean(pnl(t) for t in R)))
rung_means=[st.mean(pnl(t) for t in v if t['rule']) for tk,v in sorted(byk.items()) if any(t['rule'] for t in v)]
print('mean of per-rung means=%.2fc ; this single number is the CLUSTER-LEVEL result for the one weekly event (n_clusters=1)'%(100*st.mean(rung_means)))
print('\nPAIRED NOTE: realised edge vs the claimed edge column of the note is not testable at n=1: a NO seller wins with prob 1-p; a single win is expected under H0 and H1 alike.')
print('\nLIKELIHOOD OF THE ONE OUTCOME (S<=3.199 so NO wins on every wing rung) under the two rival probabilities, per rung (median over rule-true frames): market yes-bid vs D-fit')
for tk,v in sorted(byk.items()):
    r=[t for t in v if t['rule']]
    if r:
        yb=st.median(t['yb'] for t in r);pf=st.median(t['Pf'] for t in r)
        print('%-28s P(NO wins) market=%.3f  D-fit=%.3f  likelihood ratio (D-fit : market)=%.3f'%(tk,1-yb,1-pf,(1-pf)/(1-yb)))
print('\nCLUSTERS NEEDED for a 3c/ct edge at 5% one-sided, 80% power (sigma=sqrt(p(1-p)) of one NO payoff, p=D-fit yes prob and market yes-bid; each weekly event gives one independent draw at best because all rungs share one settle print)')
for tk,v in sorted(byk.items()):
    r=[t for t in v if t['rule']]
    if r:
        for lab,p in (('p=yes-bid',st.median(t['yb'] for t in r)),('p=D-fit',st.median(t['Pf'] for t in r))):
            sg=math.sqrt(p*(1-p));n=((1.645+0.84)*sg/0.03)**2
            print('%-28s %-10s p=%.3f sigma=%.3f  n_clusters>=%7.0f (%.1f years of weekly events)'%(tk,lab,p,sg,n,n/52))
# other settled natgas events
s=json.load(open('data/meta/settled.json'))
ng=[k for k in s if 'NATGAS' in k]
print('\nSETTLED LEDGER (data/meta/settled.json): %d entries, natgas entries: %d'%(len(s),len(ng)))
ev=collections.defaultdict(lambda:[0,0])
for fp in frames:
    d=json.load(gzip.open(fp))
    for m in d['markets']:
        if m['series'].startswith('KXNATGAS'):
            e=m['id'].split('-')[1];ev[(m['series'],e)][0]+=1
            ev[(m['series'],e)][1]=max(ev[(m['series'],e)][1],m['close'])
print('natgas events with frames in data/snaps (series,event: market-rows, close UTC, closed by last frame?)')
lastts=json.load(gzip.open(frames[-1]))['ts']
for k,(n,c) in sorted(ev.items()): print(' ',k,n,U(c).strftime('%Y-%m-%d %H:%MZ'),'closed' if c<=lastts else 'OPEN at last frame')
print('last frame:',U(lastts).strftime('%Y-%m-%d %H:%MZ'),'; first frame:',frames[0])
print('KXNATGASW events with frames: ',sorted(e for (s_,e) in ev if s_=='KXNATGASW'),'; KXNATGASMON events with frames:',sorted(e for (s_,e) in ev if s_=='KXNATGASMON'))
print('=> weekly clusters scoreable: 1 (26DEC2417); monthly KXNATGASMON-26DEC3117 closes 2026-12-31 22:00Z, unsettled (connector get_market status=active at 2026-12-25T02:10Z), so 0 scoreable; no earlier KXNATGASW/MON ladder has frames (ledger starts 2026-12-19, connector search for KXNATGASW returned 0 events).')
