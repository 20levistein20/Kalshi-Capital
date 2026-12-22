#!/usr/bin/env python3 -I
"""INVENTORY-709 companion: same Q4-completion arithmetic on the four EIA state crude ladders (TX, ND, AK; NM by hand).
Inputs typed from EIA dnav pages opened this session (thousand barrels per month). Stdlib only."""
import math, statistics as st, calendar
def dim(y,m): return calendar.monthrange(y,m)[1]
TX = {
2012:[53525,51426,55831,56142,59346,58515,61955,63736,62744,66836,66623,69263],
2013:[70525,65442,74084,72758,77408,76032,80117,81173,80149,83475,80890,86304],
2014:[88208,81201,91888,91541,95211,94349,99863,101507,98584,104185,103533,109949],
2015:[106701,99602,112194,107127,108827,103703,106744,105674,102304,105194,101675,102993],
2016:[103671,95857,101158,96797,98276,94389,97531,97478,93860,98072,95147,98262],
2017:[99150,92717,103003,99882,105667,103213,107452,104368,106516,116629,116727,122030],
2018:[120782,112683,129757,126890,131421,131191,137041,142038,140353,145654,144490,150880],
2019:[149128,136649,150967,149183,155082,151280,158505,160228,157486,165441,161969,168832],
2020:[169059,156765,168985,153705,131018,137978,146284,144797,138995,143821,139680,143606],
2021:[143758,105545,148349,143816,148626,143350,149796,151664,149592,154841,150662,156280],
2022:[151644,137468,156860,153031,156595,152366,158749,161102,158829,164839,159896,162013],
2023:[165436,148869,169883,163224,169865,163805,171648,172312,166258,173029,169879,173755],
2024:[165824,160919,172892,169079,176223,171797,176049,178676,173534,181130,173768,176867],
2025:[172644,157961,177226,173728,178525,172690,181046,180908,174371,178780,174918,179817],
}
TX26=[172442,162789,179490,175525,179876,172374,178740,177578,171192]
ND = {
2012:[16922,16140,17958,18285,19886,19866,20884,21747,21785,23149,21999,23733],
2013:[22815,21790,24280,23699,25033,24616,26942,28136,27917,29174,29214,28741],
2014:[28897,26468,30032,29887,31917,32486,34285,34827,35224,36381,35369,37789],
2015:[36686,32773,36648,34951,37086,36114,37213,36611,34659,36133,35226,35495],
2016:[34770,32469,34465,31261,32462,30821,31925,30456,29152,32364,31040,29207],
2017:[30499,28959,31801,31527,32255,30987,32507,33767,33224,36712,35920,36668],
2018:[36505,32926,36025,36807,38679,36934,39466,40150,40834,43212,41366,43489],
2019:[43521,37427,43218,41776,43244,42755,44821,45915,43319,47080,45571,45784],
2020:[44382,42199,44495,36768,26733,26857,32358,36179,36754,38189,36817,36954],
2021:[35579,30347,34379,33653,35023,34043,33447,34351,33419,34449,34881,35533],
2022:[33850,30675,35010,27247,32890,32939,33256,33308,33715,34716,32978,29744],
2023:[32950,32452,34872,34076,35347,35213,36777,37824,38713,38976,38483,39611],
2024:[34261,36428,38176,37291,37169,35602,36345,36605,36136,36673,36860,37049],
2025:[36676,32626,37051,35272,34951,35172,36691,36435,35167,36535,35970,35016],
}
ND26=[34940,31471,34898,34052,34714,34824,35877,36217,35103]
AK = {
2019:[15383,13653,14913,14264,14708,13658,13954,11858,13482,14718,14523,14922],
2020:[14956,13823,14556,13881,12528,10857,13764,13751,13252,14240,13919,14352],
2021:[14207,12786,14079,13413,13743,13199,11779,12664,12890,13546,13381,13985],
2022:[13943,12618,13635,13246,13865,12581,13379,12835,12927,13508,13365,13874],
2023:[13925,12515,13517,13056,13360,12718,12400,12293,12494,13230,12865,13447],
2024:[13266,12565,13466,12921,12940,12017,12657,12280,12260,13277,13174,13463],
2025:[13656,12275,13532,13068,13483,12702,11101,12011,12579,13293,12887,13447],
}
AK26=[13271,11638,12961,12658,12881,12378,13062,13229,13935]
def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def fee(C,p): return math.ceil(0.07*C*p*(1-p)*100-1e-9)/100
def analyse(name, H, y26, years, thresholds):
    ytd=sum(y26); sep=y26[8]/30; Q4d=92
    rs=[(sum(H[y][9:])/Q4d)/(H[y][8]/30) for y in years]
    rm, rsd = st.mean(rs), st.stdev(rs)
    # walk-forward error of Q4 sum (needs >=4 prior in `years`)
    errs=[]
    for i,y in enumerate(years):
        if i<4: continue
        pred=st.mean(rs[:i])*(H[y][8]/30)*Q4d; errs.append(100*(sum(H[y][9:])/pred-1))
    pred=rm*sep*Q4d
    print(f"\n== {name}: YTD9 2026 = {ytd:,} kb, Sep-26 rate {sep:,.1f} kb/d; Q4/Sep ratio n={len(rs)} mean {rm:.4f} sd {rsd:.4f} min {min(rs):.4f} max {max(rs):.4f}")
    print(f"   walk-forward Q4-sum error: sd {st.stdev(errs):.2f}% min {min(errs):+.2f}% max {max(errs):+.2f}% (n={len(errs)})  predicted Q4 {pred:,.0f} -> annual {ytd+pred:,.0f}")
    sdp=rsd*math.sqrt(1+1/len(rs))
    out=[]
    for label,K,book in thresholds:
        need=K-ytd; needr=need/Q4d/sep
        z=(needr-rm)/sdp
        p_yes=1-ncdf(z)       # P(annual > K), normal on ratio, predictive sd
        # stress: shift sd to 2x
        p_yes2=1-ncdf((needr-rm)/(2*sdp))
        print(f"   {label}: Q4 must exceed {need:,.0f} kb = ratio {needr:.4f} vs Sep (z={z:+.2f}); fair P(YES)={p_yes:.4f} (2x-sd stress {p_yes2:.4f}); book {book}")
        out.append((label,K,p_yes,p_yes2,needr))
    return out
# Texas: annual avg > X mb/d ; K in kb = X*365
tx_th=[(f"TX >{x}", x*1000*365, b) for x,b in ((5.6,"YES .98/.99"),(5.7,"YES .96/.97"),(5.8,"YES .04/.05"),(5.9,"YES .01/.02"))]
print("TX uses 365-day annual average; K_kb = X*1000*365")
analyse("Texas (2013-2025)", TX, TX26, list(range(2013,2026)), tx_th)
analyse("Texas (2021-2025 only)", TX, TX26, list(range(2021,2026)), tx_th) if False else None
analyse("North Dakota (2013-2025)", ND, ND26, list(range(2013,2026)), [("ND >421,101 kb",421101,"YES .02/.04")])
analyse("North Dakota (2016-2025, post-boom)", ND, ND26, list(range(2016,2026)), [("ND >421,101 kb",421101,"YES .02/.04")])
analyse("Alaska (2019-2025)", AK, AK26, list(range(2019,2026)), [("AK >153,607 kb",153607,"YES .96/.97")])
# Reference: ND 2025 prelim threshold vs current-vintage 2025
print("\nND 2025 monthly sum (current vintage) =", sum(ND[2025]), "vs Kalshi fixed K 421,101 (launch vintage): revision +%.2f%%" % (100*(sum(ND[2025])/421101-1)))
print("AK 2025 monthly sum (current vintage) =", sum(AK[2025]), "vs K 153,607: +%.2f%%" % (100*(sum(AK[2025])/153607-1)))
# Texas hand checks
need57=5.7*1000*365-sum(TX26); need58=5.8*1000*365-sum(TX26)
print("\nTX check: Jan-Sep 2026 sum %d kb (avg %.1f kb/d over 273 d). Q4 needs avg %.0f kb/d for >5.7 and %.0f kb/d for >5.8 (Sep-26 rate %.0f, best 2026 month %.0f)" % (
  sum(TX26), sum(TX26)/273, need57/92, need58/92, TX26[8]/30, max(v/dim(2026,i+1) for i,v in enumerate(TX26))))
# NM by hand: Aug 2.442, Sep 2.445 Mb/d (Reuters via boereport) -> floor on Q4; K=819,225 kb
print("NM: K=819,225 kb = %.0f kb/d average; Reuters Sep-26 NM = 2,445 kb/d -> a full year at that rate = %.0f kb; K is %.1f%% below it" % (819225/365, 2445*365, 100*(1-819225/(2445*365))))
# Edge arithmetic for the near-certain rungs (taker, ceil(0.07*C*p*(1-p)))
print("\nEdge arithmetic, taker, C=100 (fair from the model, capped at .99/.01):")
for label,ask,fair in (("TX>5.7 YES",0.97,0.99),("TX>5.8 NO (YES bid .04 -> NO ask .96)",0.96,0.99),("AK YES",0.97,0.99),("NM YES",0.99,0.99),("ND NO (YES bid .02 -> NO ask .98)",0.98,0.97)):
    f=fee(100,ask); net=(fair-ask)*100-f
    print(f"  {label}: ask {ask:.2f} fair {fair:.2f} gross {100*(fair-ask):+.1f}c fee {100*f/100:.2f}c/ct(at C=100: ${f:.2f}) net per 100 = ${net:+.2f}")

# --- Flat-era sub-samples (added to check the regime statements in INVENTORY-709) ---
print("\n--- flat/recent-era sub-samples ---")
def ratios(H, yrs): return [(sum(H[y][9:])/92)/(H[y][8]/30) for y in yrs]
print("TX Q4/Sep by year 2021-2025:", " ".join("%d:%.4f"%(y,r) for y,r in zip(range(2021,2026), ratios(TX, range(2021,2026)))))
print("ND Q4/Sep by year 2021-2025:", " ".join("%d:%.4f"%(y,r) for y,r in zip(range(2021,2026), ratios(ND, range(2021,2026)))))
for name,H,y26,yrs,Ks in (("ND 2022-25",ND,ND26,range(2022,2026),[("ND>421,101",421101)]),
                          ("ND 2023-25",ND,ND26,range(2023,2026),[("ND>421,101",421101)]),
                          ("TX 2022-25",TX,TX26,range(2022,2026),[("TX>5.7",5.7*365000),("TX>5.8",5.8*365000)])):
    rs=ratios(H,yrs); m=st.mean(rs); sd=st.stdev(rs); n=len(rs); sdp=sd*math.sqrt(1+1/n)
    ytd=sum(y26); sep=y26[8]/30
    for lab,K in Ks:
        need=(K-ytd)/92/sep
        z=(need-m)/sdp
        print(f"{name} n={n} mean {m:.4f} sd {sd:.4f}: {lab} required ratio {need:.4f}, z={z:+.2f}, P(YES) normal {1-ncdf(z):.4f}")
