#!/usr/bin/env python3 -I
"""INVENTORY-709: Q4-completion model for the annual EIA Pennsylvania marketed-gas ladder KXPAGAS-27FEB26-T7.675792.
Stdlib only. Every input below was read on a page opened this session (see the note); nothing is invented.
Paper only. No Kalshi account tools. Run: python3 -I inventory-709-pa-q4-completion-2026-12-22.py
"""
import math, statistics as st, calendar

# --- Inputs read from EIA (monthly page n9050pa2m.htm, stored copy retrieved 2026-10-14, MMcf; original vintage) ---
PA = {
2015:[408019,370836,413155,392752,391332,376856,401777,409771,398110,407234,409344,433795],
2016:[442434,426244,444309,426424,439310,431137,440575,439910,414330,417455,431708,456371],
2017:[460047,414569,459451,446734,457522,442640,456133,449310,442607,446747,472918,504961],
2018:[506627,464245,512261,479217,504572,496644,531811,541144,537370,562502,554480,573960],
2019:[576440,519802,578820,560062,571803,556708,583186,585405,568646,589800,597779,608342],
2020:[607508,573083,608611,587519,592791,561050,605095,615949,567259,596140,605718,648178],
2021:[652283,585293,649393,620194,635492,616203,638130,646670,627305,651674,646383,678051],
2022:[657816,577435,634530,614765,638730,616815,644242,635607,618560,637253,613196,624618],
2023:[645116,571130,639305,613311,641713,620765,635103,638619,604935,636766,645599,673269],
2024:[666020,617929,601193,583413,602978,611021,649924,621102,589542,615138,600083,663960],
2025:[661844,591278,657896,633473,652821,644572,651416,646896,615177,616283,632897,671238],
}
# --- 2026 Jan-Sep from Natural Gas Monthly Nov-2026 Table 7 (flags E/RE = estimated; Jun-Jul already revised +2.5% vs the 9/30 page) ---
PA26 = [660820,599029,658889,630456,658571,649717,663458,671176,629056]
YTD9_PUB = 5821172          # printed "9-month YTD 2026"
assert sum(PA26) == YTD9_PUB, (sum(PA26), YTD9_PUB)
K = 7675792                 # Kalshi fixed threshold (rules_secondary); equals sum of 2025 months in the original vintage
assert sum(PA[2025]) == 7675791  # off by 1 MMcf: rounding in Kalshi's number
Q4_2025_REV = 626541+643905+679316   # NGM Nov-2026 revised 2025 Oct-Dec
ANNUAL_2025_REV = 7823055

def dim(y,m): return calendar.monthrange(y,m)[1]
def rate(y,m,v): return v/dim(y,m)               # MMcf/day
Q4days = 31+30+31
need = K - YTD9_PUB
need_rate = need/Q4days
sep26 = rate(2026,9,PA26[8])
print("YTD9 2026 =", YTD9_PUB, " K =", K, " Q4 must exceed", need, "MMcf =", round(need_rate/1000,3), "bcfd over", Q4days, "days")
print("Sep-26 rate %.3f bcfd; Jul %.3f; Aug %.3f; required Q4 / Sep ratio = %.4f" % (sep26/1000, rate(2026,7,PA26[6])/1000, rate(2026,8,PA26[7])/1000, need_rate/sep26))
print("Q4-2025 revised %.3f bcfd, original %.3f bcfd; required Q4-26 vs Q4-25 revised %.1f%%, vs original %.1f%%" % (
  Q4_2025_REV/Q4days/1000, sum(PA[2025][9:])/Q4days/1000, 100*(need/Q4_2025_REV-1), 100*(need/sum(PA[2025][9:])-1)))

# --- Out-of-sample style table: for each year Y, ratio r_Y = Q4 daily rate / Sep daily rate and / Q3 daily rate ---
rows=[]
for y,v in sorted(PA.items()):
    q4 = sum(v[9:])/Q4days
    sep = v[8]/30
    q3 = sum(v[6:9])/(31+31+30)
    rows.append((y, q4/sep, q4/q3))
print("\nyear  Q4/Sep   Q4/Q3avg")
for y,a,b in rows: print(y, "%.4f  %.4f"%(a,b))
rs=[a for _,a,_ in rows]; rq=[b for _,_,b in rows]
print("Q4/Sep: mean %.4f sd %.4f min %.4f max %.4f n=%d" % (st.mean(rs), st.stdev(rs), min(rs), max(rs), len(rs)))
print("Q4/Q3 : mean %.4f sd %.4f min %.4f max %.4f" % (st.mean(rq), st.stdev(rq), min(rq), max(rq)))

# --- Walk-forward backtest of the 'would the threshold K_Y = prior-year total be cleared' question is not the point;
#     what is testable is the Q4 forecast error. Expanding-window forecast of the Q4 sum from Sep rate x mean ratio (needs >=4 prior years).
errs=[]
print("\nWalk-forward forecast of Q4 sum (Sep rate x mean prior ratio), error in %:")
for i,(y,a,b) in enumerate(rows):
    if i<4: continue
    r = st.mean(rs[:i])
    pred = r*(PA[y][8]/30)*Q4days
    act = sum(PA[y][9:])
    e = 100*(act/pred-1)
    errs.append(e)
    print(y, "pred %d act %d err %+.2f%%" % (pred, act, e))
print("walk-forward error: mean %+.2f%% sd %.2f%% min %+.2f%% max %+.2f%% n=%d" % (st.mean(errs), st.stdev(errs), min(errs), max(errs), len(errs)))
# pooled: leave-one-out error (all years)
loo=[]
for i,(y,a,b) in enumerate(rows):
    r = st.mean(rs[:i]+rs[i+1:])
    loo.append(100*(a/r-1))
print("leave-one-out Q4/Sep error: sd %.2f%% min %+.2f%% max %+.2f%%" % (st.stdev(loo), min(loo), max(loo)))

# --- Fair probabilities for 2026 ---
r_mean=st.mean(rs); r_sd=st.stdev(rs)
pred_q4 = r_mean*sep26*Q4days
print("\nPredicted Q4-26 = %.0f MMcf (ratio %.4f); annual = %.0f MMcf; margin over K = %+.0f MMcf (%+.2f%%)" % (pred_q4, r_mean, YTD9_PUB+pred_q4, YTD9_PUB+pred_q4-K, 100*(YTD9_PUB+pred_q4-K)/K))
def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
# (a) normal on ratio with the full-sample sd
z=(need_rate/sep26 - r_mean)/r_sd
print("(a) normal on ratio: z=%.2f  P(fail)=%.5f" % (z, ncdf(z)))
# (b) Student-t (df=n-1) predictive: sd*sqrt(1+1/n)
n=len(rs); sdp=r_sd*math.sqrt(1+1/n)
# t cdf via numeric integration
def tcdf(x, df):
    # integrate pdf from -inf (use -60) to x by Simpson
    def pdf(t):
        c = math.gamma((df+1)/2)/(math.sqrt(df*math.pi)*math.gamma(df/2))
        return c*(1+t*t/df)**(-(df+1)/2)
    a=-80.0; N=40000; h=(x-a)/N
    s=pdf(a)+pdf(x)
    for k in range(1,N):
        s+= (4 if k%2 else 2)*pdf(a+k*h)
    return s*h/3
zt=(need_rate/sep26 - r_mean)/sdp
print("(b) Student-t predictive df=%d: t=%.2f  P(fail)=%.5f" % (n-1, zt, tcdf(zt,n-1)))
# (c) worst-case: shift the whole ratio distribution down by the largest walk-forward under-prediction (stress)
worst = min(errs)
stress_pred = pred_q4*(1+worst/100)
print("(c) stress: worst walk-forward miss %+.2f%% -> Q4 %.0f vs need %.0f : %s" % (worst, stress_pred, need, "CLEARS" if stress_pred>need else "FAILS"))
# (d) how far below the worst historical ratio is the requirement
print("(d) required ratio %.4f vs worst historical %.4f (gap %.1f points) vs mean %.4f" % (need_rate/sep26, min(rs), 100*(need_rate/sep26-min(rs)), r_mean))
# (e) YoY check on prelim-vs-prelim basis: 2026 E vs 2025 original, each month Jan-Sep
print("\n2026 (E/RE) vs 2025 original-vintage, daily-rate yoy:")
for m in range(9):
    a=rate(2026,m+1,PA26[m]); b=rate(2025,m+1,PA[2025][m])
    print(m+1, "%.2f%%" % (100*(a/b-1)))
print("Jan-Sep 2026 vs Jan-Sep 2025 original: %+.2f%% ; (2025 original Jan-Sep sum %d)" % (100*(YTD9_PUB/sum(PA[2025][:9])-1), sum(PA[2025][:9])))
print("Q4 needed vs 2025 original Q4 %d: %.2f%%" % (sum(PA[2025][9:]), 100*(need/sum(PA[2025][9:])-1)))


# --- Regime robustness (added before the edge table is quoted): sub-samples, Student-t with few df, Q3-average base, Oct/Sep ratio for the kill line ---
def tcdf_(x, df):
    def pdf(t):
        c = math.gamma((df+1)/2)/(math.sqrt(df*math.pi)*math.gamma(df/2))
        return c*(1+t*t/df)**(-(df+1)/2)
    a=-400.0; N=200000; h=(x-a)/N
    s=pdf(a)+pdf(x)
    for k in range(1,N): s+= (4 if k%2 else 2)*pdf(a+k*h)
    return s*h/3
print("\n--- regime robustness ---")
for label, yrs in (("2015-2025 (n=11)", range(2015,2026)), ("2019-2025 (n=7)", range(2019,2026)), ("2022-2025 flat/declining era (n=4)", range(2022,2026))):
    xs=[a for y,a,_ in rows if y in yrs]
    m=st.mean(xs); sd=st.stdev(xs); nn=len(xs); sdp=sd*math.sqrt(1+1/nn)
    t=(need_rate/sep26-m)/sdp
    print("%-38s mean %.4f sd %.4f min %.4f | required %.4f | t=%.2f P(fail) normal %.4f, Student-t(df=%d) %.4f" % (label, m, sd, min(xs), need_rate/sep26, t, ncdf(t), nn-1, tcdf_(t, nn-1)))
q3_26 = (PA26[6]+PA26[7]+PA26[8])/(31+31+30)
xs=[b for _,_,b in rows]; m=st.mean(xs); sd=st.stdev(xs)
print("Q3-average base: Q3-26 rate %.3f bcfd, required Q4/Q3 = %.4f, history mean %.4f sd %.4f min %.4f -> z=%.2f P(fail)=%.5f" % (q3_26/1000, need_rate/q3_26, m, sd, min(xs), (need_rate/q3_26-m)/sd, ncdf((need_rate/q3_26-m)/sd)))
oct_sep=[(y, (v[9]/31)/(v[8]/30)) for y,v in sorted(PA.items())]
print("Oct/Sep daily-rate ratios:", " ".join("%d:%.3f"%(y,r) for y,r in oct_sep), "| min %.3f" % min(r for _,r in oct_sep))
print("Projection with Sep rate held flat for 92 days: %.0f MMcf = %+.2f%% vs K (the most pessimistic simple projection: Sep-26 is the lowest 2026 daily rate)" % (YTD9_PUB+92*sep26, 100*((YTD9_PUB+92*sep26)/K-1)))
print("Oct-26 first-print rate that would put Oct alone at the worst historical Oct/Sep ratio: %.3f bcfd (%.0f MMcf)" % (min(r for _,r in oct_sep)*sep26/1000, min(r for _,r in oct_sep)*sep26*31))
# Kill line: Q4 shortfall tolerance. Even a Nov+Dec at Sep's rate minus 4%: 
for shock in (0.0,-0.02,-0.04,-0.06):
    q4 = sep26*(1+shock)*Q4days
    print("Q4 at Sep rate %+d%%: annual %.0f, margin over K %+.2f%%" % (100*shock, YTD9_PUB+q4, 100*((YTD9_PUB+q4)/K-1)))

# --- Prices and edge arithmetic (connector reads 2026-12-22T08:30Z, orderbook) ---
ask, bid, ask_size = 0.90, 0.85, 1000
def fee_taker(C,p): return math.ceil(0.07*C*p*(1-p)*100 - 1e-9)/100.0   # dollars, ceil to cent
print("\nBook: YES bid %.2f x1000, YES ask %.2f x%d (NO bid .10 x1000), last .88, OI 1040.64, vol 30,703.57" % (bid, ask, ask_size))
for fair in (0.90,0.93,0.95,0.97,0.99):
    for C in (100, 555):
        f=fee_taker(C,ask)
        edge=(fair-ask)*C - f
        print("fair %.2f C=%4d: gross %+.2f fee %.2f net $%+.2f = %+.2fc/contract" % (fair, C, (fair-ask)*C, f, edge, 100*edge/C))
print("break-even fair at the ask with C=100: %.4f" % (ask+fee_taker(100,ask)/100))
# sizing: worst-case loss <= 0.5% of $100k = $500
C_max = int(500/ask)
print("sizing: worst-case loss = cost; $500 / %.2f = %d contracts (<= displayed ask size %d)" % (ask, C_max, ask_size))
for fair in (0.95,0.97):
    print("  at fair %.2f: expected $%.2f, fee $%.2f" % (fair, C_max*(fair-ask)-fee_taker(C_max,ask), fee_taker(C_max,ask)))

# --- What one settlement can and cannot show (min detectable) ---
print("\nPower of ONE binary outcome: under claim fair=0.97 P(NO)=0.03; under market 0.88/0.90 P(NO)=0.10-0.12.")
print("  A YES outcome has likelihood ratio 0.97/0.90 = %.3f in favour of the claim (uninformative); a NO outcome has LR 0.03/0.10 = 0.30 against." % (0.97/0.90))
print("  n subjects needed for 80%% power to see a 7c edge on a binary at p~0.9 (sd 0.3): n = (2.8*0.3/0.07)^2 = %.0f" % ((2.8*0.3/0.07)**2))
