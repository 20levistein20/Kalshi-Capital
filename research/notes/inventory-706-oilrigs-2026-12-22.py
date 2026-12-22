"""INVENTORY-706: KXOILRIGS-26 (US oil rigs, Baker Hughes 'Oil' column, last 2026 print = Wed 2026-12-30).
Run: python3 -I research/notes/inventory-706-oilrigs-2026-12-22.py   (no network, no ledger writes)
Inputs are the weekly 'Oil' counts read from the AOGR tables (WebFetch 2026-12-21/22 stored copies):
 https://www.aogr.com/web-exclusives/us-rig-count/2025 (retrieved 2026-12-21 13:31 UTC)
 https://www.aogr.com/web-exclusives/us-rig-count     (2026 table, stored copy, stamp not shown)
Dec-04..Dec-18 2026 levels cross-checked with boereport (470/472/476) and newsquawk (Dec 18: 476, prev 472).
Everything below is computed from those numbers; nothing is modelled on the ledger (the ledger has only
~3 days of KXOILRIGS quotes, all after the Dec-18 print)."""
import math
y25 = """12/30/2025 412 +3
12/23/2025 409 +3
12/19/2025 406 -8
12/12/2025 414 +1
12/05/2025 413 +6
11/26/2025 407 -12
11/21/2025 419 +2
11/14/2025 417 +3
11/07/2025 414 0
10/31/2025 414 -6
10/24/2025 420 +2
10/17/2025 418 0
10/10/2025 418 -4
10/03/2025 422 -2
09/26/2025 424 +6
09/19/2025 418 +2
09/12/2025 416 +2
09/05/2025 414 +2
08/29/2025 412 +1
08/22/2025 411 -1
08/15/2025 412 +1
08/08/2025 411 +1
08/01/2025 410 -5
07/25/2025 415 -7
07/18/2025 422 -2
07/11/2025 424 -1
07/03/2025 425 -7
06/27/2025 432 -6
06/20/2025 438 -1
06/13/2025 439 -3
06/06/2025 442 -9
05/30/2025 461 -4
05/23/2025 465 -8
05/16/2025 473 -1
05/09/2025 474 -5
05/02/2025 479 -4
04/25/2025 483 +2
04/17/2025 481 +1
04/11/2025 480 -9
04/04/2025 489 +5
03/28/2025 484 -2
03/21/2025 486 -1
03/14/2025 487 +1
03/07/2025 486 0
02/28/2025 486 -2
02/21/2025 488 +7
02/14/2025 481 +1
02/07/2025 480 +1
01/31/2025 479 +7
01/24/2025 472 -6
01/17/2025 478 -2
01/10/2025 480 -2
01/03/2025 482 -1"""
y26 = """12/18/2026 476 +4
12/11/2026 472 +2
12/04/2026 470 0
11/25/2026 470 +1
11/20/2026 469 +6
11/13/2026 463 0
11/06/2026 463 +1
10/30/2026 462 +2
10/23/2026 460 +1
10/16/2026 459 -3
10/09/2026 462 +6
10/02/2026 456 +1
09/25/2026 455 +3
09/18/2026 452 +2
09/11/2026 450 +1
09/04/2026 449 +2
08/28/2026 447 -5
08/21/2026 452 -3
08/14/2026 455 +1
08/07/2026 454 +3
07/31/2026 451 +1
07/24/2026 450 -2
07/17/2026 452 +7
07/10/2026 445 0
07/02/2026 445 +5
06/26/2026 440 +7
06/18/2026 433 0
06/12/2026 433 +2
06/05/2026 431 +2
05/29/2026 429 +4
05/22/2026 425 +10
05/15/2026 415 +5
05/08/2026 410 +2
05/01/2026 408 +1
04/24/2026 407 -3
04/17/2026 410 -1
04/10/2026 411 0
04/02/2026 411 +2
03/27/2026 409 -5
03/20/2026 414 +2
03/13/2026 412 +1
03/06/2026 411 +4
02/27/2026 407 -2
02/20/2026 409 0
02/13/2026 409 -3
02/06/2026 412 +1
01/30/2026 411 0
01/23/2026 411 +1
01/16/2026 410 +1
01/09/2026 409 -3"""
def parse(s):
    out=[]
    for ln in s.strip().splitlines():
        d,l,c=ln.split(); out.append((d,int(l),int(c)))
    return out[::-1]  # oldest first
rows=parse(y25)+parse(y26)
lv=[r[1] for r in rows]; stated=[r[2] for r in rows]
# consistency: stated change == level difference
bad=[(rows[i][0],stated[i],lv[i]-lv[i-1]) for i in range(1,len(rows)) if lv[i]-lv[i-1]!=stated[i]]
print("prints:",len(rows),"first",rows[0][:2],"last",rows[-1][:2])
print("stated change != level diff (should be empty):",bad)
K_BAD=[i for i in range(1,len(rows)) if lv[i]-lv[i-1]!=stated[i]]   # table inconsistency (06/06/2025: stated -9, levels give -19)
d_all=[lv[i]-lv[i-1] for i in range(1,len(rows))]
d=[lv[i]-lv[i-1] for i in range(1,len(rows)) if i not in K_BAD]  # weekly changes EXCLUDING the inconsistent week
n25=sum(1 for r in rows if r[0].endswith('2025'))
dates=[r[0] for r in rows]
mean=lambda x: sum(x)/len(x)
sd=lambda x: math.sqrt(sum((v-mean(x))**2 for v in x)/(len(x)-1))
d26=[lv[i]-lv[i-1] for i in range(len(rows)) if rows[i][0].endswith('2026')]
print(f"weekly changes incl. inconsistent week n={len(d_all)} sd {sd(d_all):.2f}")
print(f"weekly changes: ex inconsistent week n={len(d)} mean {mean(d):+.2f} sd {sd(d):.2f}; 2026 n={len(d26)} mean {mean(d26):+.2f} sd {sd(d26):.2f}")
dl=[lv[i]-lv[i-1] for i in range(1,len(rows))]
for k in (4,8,13,26):
    print(f" last {k} weekly changes: mean {mean(dl[-k:]):+.2f} sd {sd(dl[-k:]):.2f}  (level change {lv[-1]-lv[-1-k]:+d})")
# 2-print-ahead changes (overlapping windows)
two=[lv[i]-lv[i-2] for i in range(2,len(lv)) if not any(k in (i,i-1) for k in K_BAD)]
print("\n2-print changes, all overlapping windows n=%d: mean %+.2f sd %.2f; P(>=+4) %.3f P(>=+14) %.3f P(<=-7) %.3f"%(
  len(two),mean(two),sd(two),mean([x>=4 for x in two]),mean([x>=14 for x in two]),mean([x<=-7 for x in two])))
two26=[lv[i]-lv[i-2] for i in range(2,len(lv)) if rows[i-2][0].endswith('2026')]
print("2-print changes with both origin and end in 2026 n=%d: mean %+.2f sd %.2f; P(>=+4) %.3f"%(len(two26),mean(two26),sd(two26),mean([x>=4 for x in two26])))
non=[lv[i]-lv[i-2] for i in range(len(lv)-1,1,-2) if not any(k in (i,i-1) for k in K_BAD)]
print("non-overlapping 2-print changes counted back from Dec-18 n=%d: mean %+.2f P(>=+4) %.3f"%(len(non),mean(non),mean([x>=4 for x in non])))

# Walk-forward test: at origin t (levels up to index t known), predict L[t+2]-L[t] >= +4.
def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def p_ge(mu,s,thr=4):  # integer-valued: P(X>=thr) = P(N>=thr-0.5)
    return 1-ncdf((thr-0.5-mu)/s)
S=sd(d)  # pooled weekly sd ex the inconsistent week (full sample: mild look-ahead on the sd only; same for both models)
S26=sd(d26)
res=[]
K=13
for t in range(K+1,len(lv)-2):
    if any(t-K+1<=k<=t+2 for k in K_BAD): continue
    hist=[lv[i]-lv[i-1] for i in range(t-K+1,t+1)]
    mu_t=mean(hist)
    y=1.0 if lv[t+2]-lv[t]>=4 else 0.0
    p0=p_ge(0,S*math.sqrt(2))
    p1=p_ge(2*mu_t,S*math.sqrt(2))
    res.append((rows[t][0],mu_t,y,p0,p1,lv[t+2]-lv[t]))
b=lambda ps,ys: mean([(p-y)**2 for p,y in zip(ps,ys)])
ys=[r[2] for r in res]
print("\nWalk-forward (origin needs 13 prior changes), n=%d windows (overlapping, ~%d independent), base rate P(>=+4)=%.3f"%(len(res),len(res)//2,mean(ys)))
print(" Brier zero-drift   %.4f   (mean p %.3f)"%(b([r[3] for r in res],ys),mean([r[3] for r in res])))
print(" Brier 13wk-drift   %.4f   (mean p %.3f)"%(b([r[4] for r in res],ys),mean([r[4] for r in res])))
print(" Brier climatology  %.4f"%b([mean(ys)]*len(ys),ys))
mu_all=[r[1] for r in res]; fut=[r[5] for r in res]
mx,my=mean(mu_all),mean(fut)
cor=sum((a-mx)*(c-my) for a,c in zip(mu_all,fut))/math.sqrt(sum((a-mx)**2 for a in mu_all)*sum((c-my)**2 for c in fut))
print(" corr(trailing-13wk mean change, next-2-print change) = %.3f (n=%d overlapping)"%(cor,len(res)))
# subset: origins where trailing 13-wk mean >= +1.0 (like today)
sub=[r for r in res if r[1]>=1.0]
print(" origins with trailing-13wk mean >= +1.0: n=%d (overlapping); realised P(next 2-print >=+4)=%.3f; mean next-2 change %+.2f; model p %.3f"%(len(sub),mean([r[2] for r in sub]),mean([r[5] for r in sub]),mean([r[4] for r in sub])))
print("   those origins:",[r[0] for r in sub][:3],"...",[r[0] for r in sub][-2:])
# run-count of distinct episodes
# today's inputs
mu_now=mean(dl[-13:])
print("\nToday: last 13 changes mean %+.3f; 2-print drift %+.2f; weekly sd pooled ex-anomaly %.2f, 2026-only %.2f"%(mu_now,2*mu_now,S,S26))
for sdname,Sx in (("pooled sd",S),("2026 sd",S26)):
  for name,mu in (("zero-drift",0.0),("half of 13wk drift",mu_now),("13wk drift",2*mu_now),("2026 YTD drift",2*mean(d26))):
    s2=Sx*math.sqrt(2)
    print(f" [{sdname} {Sx:.2f}] {name:20s} mu {mu:+.2f}  P(>=480 | 476) {p_ge(mu,s2,4):.3f}  P(>=490) {p_ge(mu,s2,14):.4f}  P(>=470) {p_ge(mu,s2,-6):.3f}")
# fees: taker ceil(0.07*C*P*(1-P)) at C=100, to the cent
def fee(p,C=100): return math.ceil(round(0.07*C*p*(1-p)*100,9))/100
print("\nFee per 100 YES at ask: ")
for p in (0.28,0.29,0.30,0.31,0.35):
    f=fee(p); print(f"  ask {p:.2f}: fee ${f:.2f} = {f:.2f}c/ct ; breakeven fair {p+f/100:.4f}")
# edge table
print("\nEdge per contract at ask 0.28 (fee 1.42c): fair - 0.28 - 0.0142")
rf_all=mean([x>=4 for x in two]); rf_26=mean([x>=4 for x in two26])
for name,fair in (("zero-drift pooled sd",p_ge(0,S*math.sqrt(2))),("zero-drift 2026 sd",p_ge(0,S26*math.sqrt(2))),("half drift, 2026 sd",p_ge(mu_now,S26*math.sqrt(2))),("13wk drift, 2026 sd",p_ge(2*mu_now,S26*math.sqrt(2))),("realised freq all windows",rf_all),("realised freq 2026-only",rf_26),("realised freq, origins w/ trailing drift>=+1",None)):
    if fair is None: fair=mean([r[2] for r in res if r[1]>=1.0])
    print(f"  {name:44s} fair {fair:.3f} edge {100*(fair-0.28-0.0142):+.1f}c")
# what the quote implies: solve mu such that P(>=480)=0.265 (mid) with sd S*sqrt2
lo,hi=-10,10
for _ in range(60):
    m=(lo+hi)/2
    if p_ge(m,S26*math.sqrt(2))>0.265: hi=m
    else: lo=m
print("\nmid 0.265 for >=480 implies 2-print mean change %+.2f (=%+.2f/wk) at sd %.2f (2026 weekly sd x sqrt2)"%(m,m/2,S26*math.sqrt(2)))
# holiday weeks: the two prints ahead are Wed Dec 23 and Wed Dec 30. Past year-end: Dec-19,23,30 2025 changes
print("\nDec-2025 prints (the only year-end in hand):",[(r[0],r[2]) for r in rows if r[0].startswith('12/') and r[0].endswith('2025')])
# largest 2-print moves seen
print("largest 2-print up/down in sample:",max(two),min(two))
print("share of 2-print windows >= +4 where trailing 13wk drift was negative:",
      sum(1 for r in res if r[2]==1 and r[1]<0),"of",sum(1 for r in res if r[1]<0),"negative-drift origins")
