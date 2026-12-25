#!/usr/bin/env python3
"""INVENTORY refinery-utilization monthly-vs-weekly gap (Nov, 1991-2025), stdlib only.
Inputs typed from pages opened with WebFetch on 2026-12-25 (see .md Sources):
  MONTHLY = EIA MOPUEUS2 (monthly U.S. refinery percent utilization), Nov column (current vintage = REVISED, not first print).
  WK4     = EIA WPULEUS3 f=4 (weekly series, 4-week average), Nov/Dec rows, as returned by the fetch tool.
Proxy for the calendar month = 4-wk average interpolated (linear in days) to the month-end date Nov 30:
  the 4-wk avg printed at week-ending E covers E-27..E, so it equals the Nov 3..Nov 30 window only when E = Nov 30.
No Kalshi data is read here; quotes are in the .md.
"""
import math, statistics as st, datetime as dt
MONTHLY_NOV = {1991:83.7,1992:90.1,1993:91.9,1994:92.7,1995:92.1,1996:94.2,1997:95.8,1998:94.8,1999:92.0,2000:92.6,
2001:92.2,2002:92.6,2003:93.6,2004:94.4,2005:89.3,2006:88.0,2007:88.9,2008:85.8,2009:81.1,2010:86.5,2011:87.0,
2012:88.6,2013:90.6,2014:91.9,2015:91.7,2016:89.5,2017:92.6,2018:94.1,2019:90.6,2020:79.3,2021:89.1,2022:94.1,
2023:89.9,2024:91.6,2025:93.4}
# (month, day) -> 4wk avg ; Nov and Dec rows
WK4 = {
1991:{(11,1):83.3,(11,8):82.0,(11,15):81.8,(11,22):82.8,(11,29):83.3,(12,6):83.8,(12,13):84.8},
1992:{(11,6):89.5,(11,13):90.0,(11,20):89.8,(11,27):89.8,(12,4):89.8,(12,11):89.0},
1993:{(11,5):91.7,(11,12):91.6,(11,19):91.8,(11,26):91.7,(12,3):91.9,(12,10):92.0},
1994:{(11,4):89.3,(11,11):89.2,(11,18):90.0,(11,25):92.1,(12,2):93.3,(12,9):93.7},
1995:{(11,3):89.4,(11,10):89.3,(11,17):89.4,(11,24):89.9,(12,1):91.1,(12,8):92.7},
1996:{(11,1):93.6,(11,8):93.2,(11,15):93.3,(11,22):93.5,(11,29):93.4,(12,6):94.3},
1997:{(11,7):94.6,(11,14):93.7,(11,21):93.9,(11,28):94.3,(12,5):94.9,(12,12):96.0},
1998:{(11,6):90.5,(11,13):92.9,(11,20):94.5,(11,27):94.5,(12,4):94.2,(12,11):93.7},
1999:{(11,5):90.1,(11,12):90.3,(11,19):90.9,(11,26):91.1,(12,3):91.3,(12,10):91.1},
2000:{(11,3):92.5,(11,10):92.9,(11,17):92.9,(11,24):92.0,(12,1):91.7,(12,8):91.8},
2001:{(11,2):91.8,(11,9):91.1,(11,16):90.5,(11,23):90.1,(11,30):90.1,(12,7):90.3},
2002:{(11,1):86.1,(11,8):88.4,(11,15):89.4,(11,22):90.0,(11,29):90.6,(12,6):91.3},
2003:{(11,7):92.7,(11,14):92.7,(11,21):92.2,(11,28):92.2,(12,5):92.8,(12,12):92.7},
2004:{(11,5):89.8,(11,12):91.2,(11,19):92.1,(11,26):93.2,(12,3):93.6,(12,10):93.6},
2005:{(11,4):81.6,(11,11):83.4,(11,18):85.2,(11,25):86.9,(12,2):88.5,(12,9):89.4},
2006:{(11,3):87.4,(11,10):87.6,(11,17):87.9,(11,24):87.6,(12,1):88.2,(12,8):88.7},
2007:{(11,2):86.7,(11,9):86.8,(11,16):86.8,(11,23):87.6,(11,30):88.4,(12,7):88.7},
2008:{(11,7):85.0,(11,14):85.0,(11,21):85.2,(11,28):85.0,(12,5):85.7,(12,12):85.5},
2009:{(11,6):80.8,(11,13):80.4,(11,20):80.1,(11,27):79.8,(12,4):80.1,(12,11):80.2},
2010:{(11,5):82.6,(11,12):83.0,(11,19):83.4,(11,26):83.6,(12,3):84.9,(12,10):85.9},
2011:{(11,4):83.9,(11,11):84.4,(11,18):84.5,(11,25):84.4,(12,2):85.7,(12,9):85.7},
2012:{(11,2):86.9,(11,9):86.6,(11,16):86.7,(11,23):86.9,(11,30):88.2,(12,7):89.2},
2013:{(11,1):86.6,(11,8):87.2,(11,15):87.8,(11,22):88.4,(11,29):89.7,(12,6):90.7},
2014:{(11,7):88.0,(11,14):89.1,(11,21):90.3,(11,28):91.5,(12,5):92.9,(12,12):93.4},
2015:{(11,6):88.1,(11,13):89.0,(11,20):90.1,(11,27):91.6,(12,4):92.5,(12,11):92.9},
2016:{(11,4):85.7,(11,11):86.8,(11,18):88.1,(11,25):89.2,(12,2):90.1,(12,9):90.4},
2017:{(11,3):87.5,(11,10):89.1,(11,17):90.0,(11,24):91.1,(12,1):92.2,(12,8):92.8},
2018:{(11,2):89.3,(11,9):89.7,(11,16):90.6,(11,23):92.1,(11,30):93.5,(12,7):94.8},
2019:{(11,1):85.5,(11,8):86.6,(11,15):87.7,(11,22):88.1,(11,29):89.6,(12,6):90.3},
2020:{(11,6):74.3,(11,13):75.4,(11,20):76.5,(11,27):77.2,(12,4):78.5,(12,11):79.0},
2021:{(11,5):85.7,(11,12):86.5,(11,19):87.4,(11,26):88.0,(12,3):88.8,(12,10):89.2},
2022:{(11,4):90.3,(11,11):91.1,(11,18):92.4,(11,25):93.5,(12,2):94.4,(12,9):94.2},
2023:{(11,3):85.6,(11,10):85.6,(11,17):85.9,(11,24):87.0,(12,1):88.4,(12,8):89.4},
2024:{(11,1):89.2,(11,8):90.1,(11,15):90.3,(11,22):90.6,(11,29):91.4,(12,6):91.6},
2025:{(11,7):87.6,(11,14):88.0,(11,21):89.4,(11,28):91.5,(12,5):92.7,(12,12):93.9},
}
WK4_2026 = {(11,6):94.0,(11,13):94.5,(11,20):95.7,(11,27):96.5,(12,4):97.2,(12,11):97.5,(12,18):97.6}
def proxy(y,d):
    pts=sorted((dt.date(y,m,dd),v) for (m,dd),v in d.items())
    me=dt.date(y,11,30)
    before=[p for p in pts if p[0]<=me][-1]; after=[p for p in pts if p[0]>=me][0]
    if before[0]==after[0]: return before[1], before[1], before[1]
    f=(me-before[0]).days/(after[0]-before[0]).days
    return before[1]+f*(after[1]-before[1]), before[1], after[1]
rows=[]
for y in sorted(WK4):
    p,b,a=proxy(y,WK4[y]); rows.append((y,MONTHLY_NOV[y],p,b,a,MONTHLY_NOV[y]-p))
print("year monthly proxy(interp@11/30) wk_before wk_after gap")
for r in rows: print("%d %5.1f %6.2f %5.1f %5.1f %+5.2f"%r)
def summ(name,g):
    print("%-28s n=%2d mean %+5.2f sd %4.2f median %+5.2f min %+5.2f max %+5.2f"%(name,len(g),st.mean(g),st.stdev(g),st.median(g),min(g),max(g)))
G=[r[5] for r in rows]
summ("all 1991-2025",G)
summ("2005-2025",[r[5] for r in rows if r[0]>=2005])
summ("2010-2025",[r[5] for r in rows if r[0]>=2010])
summ("2015-2025",[r[5] for r in rows if r[0]>=2015])
summ("2015-2025 ex-2020",[r[5] for r in rows if r[0]>=2015 and r[0]!=2020])
# alt proxy: last printed week on or before 11/30 (what 705 used) and next-week-after
G2=[r[1]-r[3] for r in rows]; summ("gap vs wk_before (705 proxy)",G2)
G3=[r[1]-r[4] for r in rows]; summ("gap vs wk_after",G3)
# regression monthly = a + b*proxy, residual sd
xs=[r[2] for r in rows]; ys=[r[1] for r in rows]
mx,my=st.mean(xs),st.mean(ys)
b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs); a=my-b*mx
res=[y-(a+b*x) for x,y in zip(xs,ys)]
print("OLS monthly=a+b*proxy: a %.2f b %.3f resid sd %.2f (n=%d)"%(a,b,st.stdev(res),len(res)))
# 2026
p26,b26,a26=proxy(2026,WK4_2026)
print("\n2026: wk_before(11/27) %.1f wk_after(12/04) %.1f proxy@11/30 %.2f"%(b26,a26,p26))
def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def pgt(thr,mu,sd): # published value has 1 decimal; 'Above thr' => value >= thr+0.1 => continuous cut at thr+0.05
    return 1-ncdf((thr+0.05-mu)/sd)
sets={"all 1991-2025":G,"2005-2025":[r[5] for r in rows if r[0]>=2005],"2015-2025":[r[5] for r in rows if r[0]>=2015],"2015-25 ex2020":[r[5] for r in rows if r[0]>=2015 and r[0]!=2020]}
print("\nfair P(Nov monthly > K), normal on the gap, cut at K+0.05 (one-decimal print):")
print("%-16s %6s %6s | %s"%("sample","mu","sd","P>96 / P>97 / P>98 / P>95 / P>99"))
for k,g in sets.items():
    mu=p26+st.mean(g); sd=st.stdev(g)
    print("%-16s %6.2f %6.2f | "%(k,mu,sd)+" / ".join("%.3f"%pgt(t,mu,sd) for t in (96,97,98,95,99)))
# empirical (no normal): share of years with gap > needed
print("\nempirical share of years (all 35) with proxy26+gap > K+0.05:")
for K in (95,96,97,98,99):
    need=K+0.05-p26
    print("K=%d need gap > %+.2f : %d of %d (%.2f); 2015-25: %d of 11"%(K,need,sum(g>need for g in G),len(G),sum(g>need for g in G)/len(G),sum(r[5]>need for r in rows if r[0]>=2015)))
# gap by sign when Nov trend is rising (proxy slope) -- does trend into Dec inflate the gap?
sl=[(r[4]-r[3]) for r in rows]
mxs=st.mean(sl); mg=st.mean(G)
cov=sum((s-mxs)*(g-mg) for s,g in zip(sl,G))/(len(G)-1)
print("\ncorr(gap, wk_after-wk_before): %.2f"%(cov/(st.stdev(sl)*st.stdev(G))))

# ---- section 2: all months 2025-2026 (regime check; 705's side note had 2026-only gap -0.2 on n=3) ----
import calendar
WK4_ALL = {
(2025,1):{(1,3):92.6,(1,10):92.5,(1,17):90.9,(1,24):88.6,(1,31):86.4},(2025,2):{(2,7):84.7,(2,14):84.5,(2,21):85.2,(2,28):85.6},
(2025,3):{(3,7):86.0,(3,14):86.5,(3,21):86.6,(3,28):86.6},(2025,4):{(4,4):86.7,(4,11):86.5,(4,18):86.8,(4,25):87.4},
(2025,5):{(5,2):88.0,(5,9):89.0,(5,16):89.6,(5,23):90.0,(5,30):91.1},(2025,6):{(6,6):92.2,(6,13):92.8,(6,20):93.9,(6,27):94.3},
(2025,7):{(7,4):94.4,(7,11):94.6,(7,18):94.7,(7,25):94.9},(2025,8):{(8,1):95.4,(8,8):96.0,(8,15):96.3,(8,22):96.1,(8,29):95.5},
(2025,9):{(9,5):95.1,(9,12):94.3,(9,19):93.9,(9,26):93.1},(2025,10):{(10,3):92.5,(10,10):90.6,(10,17):89.5,(10,24):88.3,(10,31):86.7},
(2025,11):{(11,7):87.6,(11,14):88.0,(11,21):89.4,(11,28):91.5},(2025,12):{(12,5):92.7,(12,12):93.9,(12,19):94.5,(12,26):94.6},
(2026,1):{(1,2):94.7,(1,9):94.8,(1,16):94.5,(1,23):93.6,(1,30):92.5},(2026,2):{(2,6):91.0,(2,13):90.5,(2,20):89.9,(2,27):89.6},
(2026,3):{(3,6):89.9,(3,13):90.0,(3,20):91.1,(3,27):91.8},(2026,4):{(4,3):92.1,(4,10):91.6,(4,17):90.7,(4,24):90.1},
(2026,5):{(5,1):89.6,(5,8):90.1,(5,15):90.8,(5,22):92.0,(5,29):93.1},(2026,6):{(6,5):94.1,(6,12):95.3,(6,19):95.7,(6,26):96.2},
(2026,7):{(7,3):96.3,(7,10):96.2,(7,17):96.2,(7,24):96.3,(7,31):96.5},
}
MON = {(2025,m):v for m,v in enumerate([87.1,85.2,89.5,90.8,94.3,95.6,95.8,95.4,93.2,88.1,93.4,95.7],1)}
MON.update({(2026,m):v for m,v in enumerate([91.4,89.0,91.6,90.1,94.0,96.5,96.5],1)})
allpts = {}
for (y,m),d in WK4_ALL.items():
    for (mm,dd),v in d.items():
        allpts[dt.date(y,mm,dd)]=v
srt=sorted(allpts.items())
def proxy_month(y,m):
    me=dt.date(y,m,calendar.monthrange(y,m)[1])
    b=[p for p in srt if p[0]<=me][-1]; a=[p for p in srt if p[0]>=me][0]
    if a[0]==b[0]: return a[1]
    return b[1]+(me-b[0]).days/(a[0]-b[0]).days*(a[1]-b[1])
print("\nsection 2: month-end interpolated 4wk proxy vs monthly (EIA MOPUEUS2), 2025-2026")
g25=[];g26=[]
for (y,m),v in sorted(MON.items()):
    try: p=proxy_month(y,m)
    except IndexError: continue
    g=v-p; (g25 if y==2025 else g26).append(g)
    print("%d-%02d monthly %5.1f proxy %6.2f gap %+5.2f"%(y,m,v,p,g))
summ("2025 all months",g25); summ("2026 Jan-Jul",g26)
summ("2025-26 pooled",g25+g26)
# seasonal subset: months where weekly series is rising into month end (Nov-like)?

# ---- section 3: add Aug-Sep 2026 (EIA monthly page pet_pnp_unc_dcu_nus_m.htm, release 11/30/2026: Aug 97.6, Sep 94.5 = first print) ----
WK4_ALL.update({(2026,8):{(8,7):96.5,(8,14):96.8,(8,21):96.8,(8,28):97.2},(2026,9):{(9,4):97.6,(9,11):97.5,(9,18):96.6,(9,25):95.3},
 (2026,10):{(10,2):94.0,(10,9):93.2,(10,16):93.0,(10,23):93.1,(10,30):93.6},(2026,11):{(11,6):94.0,(11,13):94.5,(11,20):95.7,(11,27):96.5},
 (2026,12):{(12,4):97.2,(12,11):97.5,(12,18):97.6}})
MON.update({(2026,8):97.6,(2026,9):94.5})
allpts={}
for (y,m),d in WK4_ALL.items():
    for (mm,dd),v in d.items(): allpts[dt.date(y,mm,dd)]=v
srt=sorted(allpts.items())
print("\nsection 3: 2026 Jan-Sep with Aug (97.6) and Sep (94.5, first print 11/30)")
g26=[]
for (y,m),v in sorted(MON.items()):
    if y!=2026: continue
    p=proxy_month(y,m); g26.append(v-p); print("2026-%02d monthly %5.1f proxy %6.2f gap %+5.2f"%(m,v,p,v-p))
summ("2026 Jan-Sep",g26)
g25=[MON[(2025,m)]-proxy_month(2025,m) for m in range(1,13)]
summ("2025 Jan-Dec (final vintage)",g25)
def welch(a,b):
    va,vb=st.variance(a)/len(a),st.variance(b)/len(b)
    t=(st.mean(a)-st.mean(b))/math.sqrt(va+vb); return t
print("Welch t, 2026 minus 2025 gap: %.2f ; 2026 minus 35-yr Nov history: %.2f"%(welch(g26,g25),welch(g26,G)))
p_oct=proxy_month(2026,10); p_nov=proxy_month(2026,11)
print("proxy Oct-31 %.2f ; proxy Nov-30 %.2f"%(p_oct,p_nov))
m26,s26=st.mean(g26),st.stdev(g26)
mH,sH=st.mean(G),st.stdev(G)
print("\nH_A (2026 preliminary-print regime): gap mean %+.2f sd %.2f (n=%d, se %.2f)"%(m26,s26,len(g26),s26/math.sqrt(len(g26))))
print("H_B (35-yr Nov history, revised vintage): gap mean %+.2f sd %.2f (n=35)"%(mH,sH))
print("Oct-2026 PSM print due 2026-12-31: H_A predicts %.1f (+-%.1f); H_B predicts %.1f (+-%.1f); midpoint %.1f"%(p_oct+m26,s26,p_oct+mH,sH,p_oct+(m26+mH)/2))
# ---- section 4: edge arithmetic, live quotes 2026-12-25 09:32Z (connector get_market) ----
def fee(C,p): return math.ceil(round(0.07*C*p*(1-p)*100,9))/100   # dollars, ceil to cent
quotes={96:(0.84,0.92,113,100),97:(0.50,0.52,189,426),98:(0.07,0.17,100,100)}  # yes bid, yes ask, bid size, ask size
print("\nlive quotes (YES bid/ask): "+"; ".join("%d: %.2f/%.2f"%(k,v[0],v[1]) for k,v in quotes.items()))
def fairY(K,mu,sd): return pgt(K,mu,sd)
scen={"H_A mean %+.2f sd 0.60"%m26:(p_nov+m26,0.60),"H_A sd 0.80 (inflated)":(p_nov+m26,0.80),"gap +0.25 sd 0.6 (market-ish)":(p_nov+0.25,0.6),"H_B mean %+.2f sd %.2f"%(mH,sH):(p_nov+mH,sH),"H_B 2015-25 +0.64 sd .73":(p_nov+0.64,0.73)}
print("%-34s %6s | P(Y>96) P(Y>97) P(Y>98)"%("scenario","centre"))
for k,(mu,sd) in scen.items():
    print("%-34s %6.2f | %.3f %.3f %.3f"%(k,mu,*(fairY(K,mu,sd) for K in (96,97,98))))
C=100
print("\nBuy NO on >97 at NO ask = 1 - YES bid = %.2f, C=%d, fee $%.2f (%.2fc/ct); break-even P(YES)=%.4f"%(1-quotes[97][0],C,fee(C,1-quotes[97][0]),fee(C,1-quotes[97][0]),1-quotes[97][0]-fee(C,1-quotes[97][0])/C))
nask=1-quotes[97][0]; f=fee(C,nask)/C
for k,(mu,sd) in scen.items():
    pY=fairY(97,mu,sd); ev=(1-pY)-nask-f
    print("  %-34s P(YES)=%.3f  EV/contract NO = %+.3f  on %d lots = $%+.1f"%(k,pY,ev,C,ev*C))
# break-even gap mean for NO97 at sd 0.6
lo,hi=-1.0,2.0
for _ in range(60):
    mid=(lo+hi)/2
    if fairY(97,p_nov+mid,0.6) > nask+f: hi=mid
    else: lo=mid
print("  break-even true mean gap (sd 0.6): %+.2f -> NO97 pays only if the first-print gap mean is below this"%lo)
# mixture: posterior weight on H_A needed
pA=fairY(97,p_nov+m26,0.6); pB=fairY(97,p_nov+mH,sH)
w=(pB-(nask+f and (1-nask-f)))/(pB-pA)
print("  mixture: P(YES)=w*%.3f+(1-w)*%.3f ; NO97 break-even P(YES)=%.3f -> needs w(H_A) > %.2f"%(pA,pB,1-nask-f,w))
for K,(yb,ya,bs,as_) in quotes.items():
    for side,price in (("buy YES",ya),("buy NO",1-yb)):
        pass
print("\nother rungs, fee at C=100: YES96 ask .92 fee $%.2f ; NO98 at %.2f fee $%.2f ; YES97 ask .52 fee $%.2f"%(fee(100,.92),1-.07,fee(100,.93),fee(100,.52)))
for name,(mu,sd) in (("H_A",(p_nov+m26,0.6)),("H_B",(p_nov+mH,sH))):
    print("  %s: YES96 EV %+.3f ; NO98 EV %+.3f"%(name,fairY(96,mu,sd)-.92-fee(100,.92)/100,(1-fairY(98,mu,sd))-.93-fee(100,.93)/100))
