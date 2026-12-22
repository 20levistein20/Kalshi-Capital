#!/usr/bin/env python3 -I
"""INVENTORY-711: KXMARCELLUSGAS-27MAR31 (EIA STEO Marcellus dry gas, 2026 total) and control KXOKOIL-27FEB26.
Stdlib only, no network, paper only. Every input below was read on a page opened or a connector call made on 2026-12-22
(sources in research/ideas/INVENTORY-711.md). Run: python3 -I inventory-711-marcellus-ok-2026-12-22.py
"""
import math, statistics as st

def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def tcdf(x, df):  # numeric integral of Student t pdf, df integer >=1
    from math import gamma, pi, sqrt
    c = gamma((df+1)/2)/(sqrt(df*pi)*gamma(df/2))
    f = lambda u: c*(1+u*u/df)**(-(df+1)/2)
    lo, n = -60.0, 120000
    h = (x-lo)/n
    s = 0.5*(f(lo)+f(x))+sum(f(lo+i*h) for i in range(1,n))
    return s*h
def fee_c(price, n=100):  # taker fee in CENTS for an order of n contracts: ceil(0.07*n*P*(1-P)) dollars rounded up to the cent
    return math.ceil(100*0.07*n*price*(1-price)-1e-9)

# ---- 1. Marcellus: Dec-2026 STEO Table 10b (completed Dec 2026; stored copy retrieved 2026-12-21), Bcf/d, quarters of 2026
Q = {1:26.4, 2:26.6, 3:27.0}          # 1Q26, 2Q26, 3Q26 (4Q26 blank in the table)
DAYS = {1:90, 2:91, 3:92, 4:92}
ytd = sum(Q[i]*DAYS[i] for i in Q)     # Bcf
print("YTD Q1-Q3 (Dec-26 STEO vintage): %.1f Bcf = %.4f Tcf" % (ytd, ytd/1000))
print("Oct-26 STEO vintage per third-party scan (26.4/26.9/27.1): %.1f Bcf (NOT used, unconfirmed)" % (26.4*90+26.9*91+27.1*92))
print("\nQ4-26 rate needed (Bcf/d) and ratio to Q3 (27.0), for each Kalshi rung:")
RUNGS = {9.25:(0.98,0.99), 9.50:(0.96,0.97), 9.75:(0.60,0.61), 10.00:(0.04,0.05), 10.25:(0.01,0.02)}  # YES bid/ask, connector 2026-12-22T08:55-08:58Z
need = {}
for k in RUNGS:
    need[k] = (k*1000-ytd)/92
    print("  K=%5.2f Tcf: Q4 >= %6.2f Bcf/d  (Q4/Q3 = %.4f)" % (k, need[k], need[k]/Q[3]))

# ---- 2. How much does the series move between vintages?  2025 quarters (Bcf/d), as printed in four STEO vintages
V = {
 "Dec-25 (compl. 2025-12-04)": [26.7,26.9,26.9,None, None],
 "Feb-26 (compl. 2026-02-05)": [26.7,26.9,27.0,27.1, 26.9],
 "Apr-26 (compl. 2026-04-06)": [26.7,26.9,26.2,27.0, 26.7],
 "Dec-26 (this one)":          [27.0,27.3,26.7,26.5, 26.9],
}
d25 = [90,91,92,92]
print("\n2025 vintages (Q1 Q2 Q3 Q4 annual), annual Tcf from quarters:")
for k,v in V.items():
    tot = sum(v[i]*d25[i] for i in range(4) if v[i] is not None)
    print("  %-28s %s  sum of listed quarters %.0f Bcf" % (k, v, tot))
print("  Q4-first-print / Q3 same vintage: Feb-26 27.1/27.0 = %.4f; Feb-26 vs Dec-25 Q3 (26.9) = %.4f" % (27.1/27.0, 27.1/26.9))
print("  Q4/Q3 current vintage: 2025 26.5/26.7 = %.4f ; 2024 (Dec-25 vintage) 26.3/26.2 = %.4f" % (26.5/26.7, 26.3/26.2))
# annual-level steps
ann = [26.9, 26.7, 26.9]
steps = [ann[i+1]-ann[i] for i in range(2)]
print("  annual-average vintage steps Feb->Apr->Dec: %s Bcf/d = %s Tcf" % (steps, [round(s*365/1000,3) for s in steps]))
print("  Q3-25 path across vintages: 26.9, 27.0, 26.2, 26.7 (range 0.8 Bcf/d = %.3f Tcf on one quarter x 92d)" % (0.8*92/1000))

# ---- 3. Model of the 2026 total (first print in the Feb/Mar-2027 STEO): total = ytd + R + 92*Q4
g_obs = [27.1/26.9-1, 26.5/26.7-1, 26.3/26.2-1]
print("\nQ4/Q3 growth observations (n=3): %s mean %.4f sd %.4f" % ([round(g,4) for g in g_obs], st.mean(g_obs), st.stdev(g_obs)))
g_mu, g_sd = 0.0012, 0.0100          # mean ~ observed mean; sd inflated 30% above observed
Q4_mu = Q[3]*(1+g_mu)
R_sd = 0.2*365/1000*1000/1000        # annual-level revision sd 0.2 Bcf/d (observed steps +-0.2) -> Tcf
tot_mu = (ytd + 92*Q4_mu)/1000
tot_sd_Q4 = 92*Q[3]*g_sd/1000
tot_sd = math.sqrt(tot_sd_Q4**2 + (0.2*365/1000)**2)
print("Model: Q4 = %.3f Bcf/d, total centre %.3f Tcf; sd from Q4 %.3f, from revisions %.3f, combined %.3f Tcf" % (Q4_mu, tot_mu, tot_sd_Q4, 0.2*365/1000, tot_sd))
# ladder-implied normal from mids at 9.50 and 10.00 and 9.75
mid = {k:(a+b)/2 for k,(a,b) in RUNGS.items()}
def inv(p):
    lo,hi=-8,8
    for _ in range(80):
        m=(lo+hi)/2
        if ncdf(m)<p: lo=m
        else: hi=m
    return (lo+hi)/2
# fit mu, sd by 9.75 & 10.00 mids (YES = P(total>K))
z975, z100 = inv(1-mid[9.75]), inv(1-mid[10.00])
sd_m = (10.00-9.75)/(z100-z975); mu_m = 9.75 - z975*sd_m
print("Ladder-implied normal (9.75 & 10.00 mids): centre %.3f sd %.3f Tcf ; implied P(YES) 9.25 %.3f 9.50 %.3f 10.25 %.3f vs mids %.3f %.3f %.3f" % (
  mu_m, sd_m, 1-ncdf((9.25-mu_m)/sd_m), 1-ncdf((9.50-mu_m)/sd_m), 1-ncdf((10.25-mu_m)/sd_m), mid[9.25], mid[9.50], mid[10.25]))

# ---- 4. Fair P(YES) and net edge per contract at the touch, three tail assumptions
def pyes(K, mu, sd, kind):
    z = (K-mu)/sd
    if kind=="normal": return 1-ncdf(z)
    df = 4; s = sd/math.sqrt(df/(df-2))   # t4 scaled to the same sd
    return 1-tcdf((K-mu)/s, df)
print("\nFair P(YES) by tail assumption (sd %.3f combined; 'wide' = sd 0.130 ladder-like; t4 = fat tails same sd)" % tot_sd)
print("   K     ladder-mid  normal  t4     wide-normal(0.13)")
for K in RUNGS:
    print("  %5.2f   %.3f      %.4f  %.4f  %.4f" % (K, mid[K], pyes(K,tot_mu,tot_sd,"normal"), pyes(K,tot_mu,tot_sd,"t4"), pyes(K,tot_mu,0.13,"normal")))
print("\nNet edge per contract, cents, taker at the touch (fee ceil(0.07*100*P*(1-P)) per 100 lots, divided by 100):")
for K,side in ((10.00,"NO"),(10.25,"NO"),(9.50,"YES"),(9.25,"YES"),(9.75,"YES"),(9.75,"NO")):
    b,a = RUNGS[K]
    price = a if side=="YES" else 1-b          # buy YES at ask, or buy NO at 1-yes_bid
    f = fee_c(price)/100.0
    out=[]
    for kind in ("normal","t4"):
        p = pyes(K,tot_mu,tot_sd,kind)
        fair = p if side=="YES" else 1-p
        out.append("%s fair %.4f edge %+.2fc" % (kind, fair, 100*(fair-price-f/10000.0)))
    print("  %s %.2f at %.2f fee/100lots=%dc (=%.2fc per contract) : %s" % (side, K, price, fee_c(price), fee_c(price)/100.0, " | ".join(out)))
# maker (post-only) check: fee class here is quadratic, maker flag 0 on sibling STEO ladders is NOT verified for this series
print("\nBreak-even fair (taker) at 0.96 NO: %.4f ; at 0.97 YES(9.50): %.4f" % (0.96+fee_c(0.96)/10000.0, 0.97+fee_c(0.97)/10000.0))

# ---- 5. Control: Oklahoma KXOKOIL-27FEB26-T147.89 (annual 2026 > 147,890 kb)
OK = [380,396,396,384,386,392,394,387,393]   # kb/d Jan..Sep 2026, usoilgauge.com table (cites EIA), rounded to integer kb/d
days = [31,28,31,30,31,30,31,31,30]
ok_ytd = sum(r*d for r,d in zip(OK,days))
K_ok = 147890
q4need = (K_ok-ok_ytd)/92
print("\nOklahoma: Jan-Sep sum %d kb (rounded rates, +-%d kb rounding); need Q4 %d kb = %.1f kb/d = %.1f%% above Sep (%d) and %.1f%% above the best month (396)" % (
  ok_ytd, int(0.5*sum(days)), K_ok-ok_ytd, q4need, 100*(q4need/OK[-1]-1), OK[-1], 100*(q4need/396-1)))
flat = ok_ytd + 92*OK[-1]
print("  Q4 flat at Sep rate -> annual %d kb = %.2f%% below K; K/365 = %.1f kb/d vs 2025 printed 404 kb/d (threshold %.2f%% above it)" % (
  flat, 100*(flat/K_ok-1), K_ok/365, 100*(K_ok/(404*365)-1)))
print("  uniform upward revision needed to reach K with flat Q4: %.2f%% (2025 revision observed in threshold vs 404: +0.3%%)" % (100*(K_ok/flat-1)))
for price in (0.98,):
    f = fee_c(price)
    print("  NO at 0.98 (YES bid .02 x33,180): fee/100 lots %dc; edge if fair(NO)=0.999: %+.2fc/contract; return over 73 days to 2027-03-05: %.2f%%" % (
        f, 100*(0.999-price)-f/100.0, 100*((0.999-price)-f/10000.0)/price))
