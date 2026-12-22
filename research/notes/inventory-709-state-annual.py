#!/usr/bin/env python3
"""INVENTORY-709: EIA state annual-production ladders (KXNDKOIL, KXNMCOIL, KXOKOIL, KXAKCRUDEOIL, KXTXOIL).

Pure stdlib, no network, no repo reads. Run:  python3 -I research/notes/inventory-709-state-annual.py
Every input below is typed from a page opened on 2026-12-22 (source in the comment). Nothing is invented:
 - EIA monthly state tables (thousand barrels): WebFetch of eia.gov LeafHandler MCRFPND1 / MCRFPTX2 / MCRFPOK1 / MCRFPNM1 / MCRFPAK2 (stored copies,
   Jan-Mar and 2014-2025 rows) and of eia.gov/dnav/pet/pet_crd_crpdn_adc_mbbl_m.htm (Apr-Sep 2026, release 2026-11-30).
 - North Dakota DMR 2026monthlystats.pdf (retrieved 2026-12-22 07:15 UTC).
 - Kalshi strikes and quotes: connector get_market / get_market_orderbook 2026-12-22 08:35-08:40Z.
"""
import math, statistics as st, itertools

# ---------------------------------------------------------------- North Dakota (thousand barrels per month)
ND = {  # EIA MCRFPND1 monthly, stored copy retrieved 2026-10-19 06:08 UTC (2014-2022 rows from a second query of the same page)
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
# 2026: Jan-Mar from the 10-19 stored copy (Apr-May identical in the 11-30 table, so Jan-Mar taken as unrevised);
# Apr-Sep from eia.gov/dnav/pet/pet_crd_crpdn_adc_mbbl_m.htm, release 2026-11-30.
ND26 = [34940,31471,34898, 34052,34714,34824,35877,36217,35103]
STRIKE_ND = 421101           # Kalshi KXNDKOIL-27FEB26-T421.101 ("above 421,101 thousand barrels"), get_market 2026-12-22T08:36:50Z
EIA_ND_2025_FINAL = 427561   # EIA annual MCRFPND1, release 2026-09-30 (stored copy 2026-10-06)
# DMR (state regulator) 2026 monthly barrels, dmr.nd.gov/oilgas/stats/2026monthlystats.pdf retrieved 2026-12-22 07:15Z
DMR26 = [35050180,31740815,35431931,34259519,34883615,34643844,35855862,36004228,35298137,36689444]
DMR26k = [x/1000 for x in DMR26]
DAYS = [31,28,31,30,31,30,31,31,30,31,30,31]

print("== 1. North Dakota: arithmetic of the strike ==")
ytd = sum(ND26)
print(f"EIA Jan-Sep 2026 sum (thousand bbl) = {ytd}")
print(f"strike {STRIKE_ND}; needed Oct+Nov+Dec (EIA basis) > {STRIKE_ND-ytd}  = {(STRIKE_ND-ytd)/92:.1f} kb/d over 92 days; Sep 2026 EIA = {ND26[8]/30:.1f} kb/d")
print(f"strike / current-vintage 2025 annual = {STRIKE_ND/EIA_ND_2025_FINAL:.4f}  (strike is {100*(1-STRIKE_ND/EIA_ND_2025_FINAL):.2f}% below EIA's 2025 value of {EIA_ND_2025_FINAL})")
print(f"Jan-Sep 2026 vs Jan-Sep 2025 (current vintage): {ytd/sum(ND[2025][:9])-1:+.4f}")
print("EIA / DMR by month 2026 (Jan-Sep):")
ratios=[]
for i in range(9):
    r=ND26[i]/DMR26k[i]; ratios.append(r)
    print(f"  m{i+1}: EIA {ND26[i]:>6}  DMR {DMR26k[i]:>9.1f}  ratio {r:.4f}")
k_mean=st.mean(ratios); k_sd=st.stdev(ratios)
print(f"  mean ratio {k_mean:.4f} sd {k_sd:.4f}; Jan-Sep sums: EIA {ytd}, DMR {sum(DMR26k[:9]):.1f}, ratio {ytd/sum(DMR26k[:9]):.4f}")
dmr_oct=DMR26k[9]
print(f"DMR Oct 2026 = {dmr_oct:.1f} thousand bbl = {dmr_oct/31:.1f} kb/d (Sep DMR {DMR26k[8]/30:.1f}, +{(dmr_oct/31)/(DMR26k[8]/30)-1:.4f})")
print(f"If EIA Oct = DMR Oct exactly: need Nov+Dec > {STRIKE_ND-ytd-dmr_oct:.0f} = {(STRIKE_ND-ytd-dmr_oct)/61:.1f} kb/d, ratio to Oct {(STRIKE_ND-ytd-dmr_oct)/61/(dmr_oct/31):.4f}")

print("\n== 2. Historical R = (Nov+Dec daily avg)/(Oct daily), EIA ND, 2014-2025 (current vintage) ==")
R={}
for y,m in ND.items():
    R[y]=(m[10]+m[11])/61/(m[9]/31)
    q=(m[9]+m[10]+m[11])/92/(m[8]/30)
    print(f"  {y}: R={R[y]:.4f}   Q4/Sep={q:.4f}   Dec/Nov={m[11]/31/(m[10]/30):.4f}")
for name,ys in [("all 2014-2025",list(R)),("2017-2025 ex 2020",[y for y in R if y>=2017 and y!=2020]),("2021-2025",[y for y in R if y>=2021]),("2023-2025",[2023,2024,2025])]:
    v=[R[y] for y in ys]
    print(f"  {name}: n={len(v)} mean {st.mean(v):.4f} sd {st.stdev(v):.4f} min {min(v):.4f} max {max(v):.4f}")

print("\n== 3. P(YES) = P(Oct+Nov+Dec EIA > needed) ==")
need_q4 = STRIKE_ND-ytd
def pyes(Rlist, kvals, label):
    hits=0; tot=0
    for r in Rlist:
        for k in kvals:
            oct_eia = dmr_oct*k
            nd = oct_eia/31*61*r
            tot+=1; hits += (oct_eia+nd) > need_q4
    print(f"  {label}: {hits}/{tot} = {hits/tot:.3f}")
    return hits/tot
ks=ratios
for name,ys in [("all 2014-2025",list(R)),("2017-2025 ex 2020",[y for y in R if y>=2017 and y!=2020]),("2021-2025",[y for y in R if y>=2021]),("2023-2025",[2023,2024,2025])]:
    pyes([R[y] for y in ys], ks, "E1 bootstrap (EIA Oct = DMR Oct x monthly k), R "+name)
# E1 with k fixed at the Jan-Sep aggregate ratio
kagg = ytd/sum(DMR26k[:9])
for name,ys in [("all",list(R)),("2017-2025 ex 2020",[y for y in R if y>=2017 and y!=2020]),("2021-2025",[y for y in R if y>=2021])]:
    pyes([R[y] for y in ys],[kagg],f"E1 aggregate k={kagg:.4f}, R {name}")
pyes([R[y] for y in R],[1.0],"E1 k=1 (EIA Oct = DMR Oct), R all")
# normal approximation, E1 with aggregate k
for name,ys in [("all",list(R)),("2017-2025 ex 2020",[y for y in R if y>=2017 and y!=2020]),("2021-2025",[y for y in R if y>=2021])]:
    v=[R[y] for y in ys]; mu=st.mean(v); sd=st.stdev(v)
    oct_eia=dmr_oct*kagg
    Rstar=(need_q4-oct_eia)/(oct_eia/31*61)
    z=(Rstar-mu)/sd
    p=0.5*math.erfc(z/math.sqrt(2))
    print(f"  normal: R* = {Rstar:.4f}, R mean {mu:.4f} sd {sd:.4f} ({name}) -> z={z:.2f}, P(YES)={p:.3f}")
# E2: ignore DMR Oct; Q4 vs Sep ratio history
print("  E2 (ignores the DMR October print): Q4/Sep needed = %.4f" % (need_q4/92/(ND26[8]/30)*1))
Q={y:(m[9]+m[10]+m[11])/92/(m[8]/30) for y,m in ND.items()}
for name,ys in [("all",list(Q)),("2017-2025 ex 2020",[y for y in Q if y>=2017 and y!=2020]),("2021-2025",[y for y in Q if y>=2021])]:
    v=[Q[y] for y in ys]
    need=need_q4/92/(ND26[8]/30)
    print(f"    {name}: share of years with Q4/Sep >= needed = {sum(x>=need for x in v)}/{len(v)}; mean {st.mean(v):.4f} sd {st.stdev(v):.4f}")

print("\n== 4. Edge arithmetic at the quoted book (get_market_orderbook 2026-12-22T08:3xZ) ==")
def fee_c(price,C): return math.ceil(0.07*C*price*(1-price)*100-1e-9)/100   # dollars
for px,C in [(0.04,995),(0.05,781),(0.04,100),(0.05,100)]:
    f=fee_c(px,C)
    print(f"  YES {C} @ {px:.2f}: fee ${f:.2f} = {100*f/C:.3f}c/ct;  breakeven fair = {px+f/C:.4f}")
for p in [0.02,0.05,0.10,0.15,0.20,0.30,0.40]:
    px=0.04; C=100
    print(f"  fair {p:.2f}: edge at ask 0.04 = {100*(p-px-fee_c(px,C)/C):+.2f}c/ct;  at 0.05 = {100*(p-0.05-fee_c(0.05,C)/C):+.2f}c/ct")
print("  full clip 995 @0.04 + 781 @0.05: cost $%.2f + $%.2f, fees $%.2f + $%.2f" % (995*.04,781*.05,fee_c(.04,995),fee_c(.05,781)))
print("  break-even fair for the whole 1,776-lot clip: %.4f" % (((995*.04+fee_c(.04,995))+(781*.05+fee_c(.05,781)))/1776))

print("\n== 5. Other state ladders: is each one decided by YTD arithmetic? ==")
# Texas: monthly kb/d Jan-Mar (stored copy), Apr-Sep thousand barrels (11-30 release) -> convert
TX_kbd_JanMar=[5563,5814,5790]
TX_tb_AprSep=[175525,179876,172374,178740,177578,171192]
tx_tb=[TX_kbd_JanMar[0]*31,TX_kbd_JanMar[1]*28,TX_kbd_JanMar[2]*31]+TX_tb_AprSep
tx_ytd=sum(tx_tb); print(f"Texas Jan-Sep 2026 = {tx_ytd} thousand bbl; Sep = {171192/30:.0f} kb/d")
for K in (5.6,5.7,5.8,5.9):
    need=K*1000*365-tx_ytd
    print(f"  TX > {K}: Oct-Dec must total > {need:.0f} = {need/92:.0f} kb/d average (Sep {171192/30:.0f}; Q4-2025 {sum([5767*31,5831*30,5801*31])/92:.0f})")
TXm={2023:[5337,5317,5480,5441,5480,5460,5537,5558,5542,5582,5663,5605],2024:[5349,5549,5577,5636,5685,5727,5679,5764,5784,5843,5792,5705],2025:[5569,5641,5717,5791,5759,5756,5840,5836,5812,5767,5831,5801]}
for y,m in TXm.items():
    q4=(m[9]*31+m[10]*30+m[11]*31)/92
    print(f"    Q4/Sep {y}: {q4/m[8]:.4f}")
# New Mexico (thousand barrels): Jan-Mar stored copy, Apr-Sep 11-30 release
NM=[65652,64494,71360,70714,74467,71221,75064,75289,73359]
need=819225-sum(NM); print(f"NM Jan-Sep {sum(NM)}; strike 819225 needs Oct-Dec > {need} = {need/3:.0f}/month vs Sep {NM[8]} (EIA 2025 current-vintage annual 804,950; strike is {819225/804950-1:+.4f} above it)")
# Oklahoma
OK=[11770,11088,12291,11524,11967,11757,12204,12012,11786]
need=147890-sum(OK); print(f"OK Jan-Sep {sum(OK)}; strike 147890 needs Oct-Dec > {need} = {need/3:.0f}/month vs Sep {OK[8]} and Sep-max 2023-25 about 13.1k (2025 Oct 13062)")
# Alaska: Jan-Mar kb/d (stored copy) -> barrels; Apr-Sep thousand bbl (11-30 release)
AK=[428*31,416*28,418*31,12658,12881,12378,13062,13229,13935]
need=153607-sum(AK); print(f"AK Jan-Sep {sum(AK)}; strike 153607 needs Oct-Dec > {need} = {need/92:.1f} kb/d (Sep {13935/30:.1f}; Q4 2025 {(429*31+430*30+434*31)/92:.1f}; min Oct-Dec month 2023-25 about 427)")

print("\n== 6. Sequential view: what Nov (DMR, due ~2027-01-22) and Dec must look like ==")
oct_eia = dmr_oct*kagg                      # EIA October estimate = DMR Oct x aggregate Jan-Sep EIA/DMR ratio
print(f"EIA Oct estimate = {oct_eia:.0f} thousand bbl ({oct_eia/31:.1f} kb/d); Nov+Dec needed > {need_q4-oct_eia:.0f}")
print("Historical daily ratios 2014-2025: Nov/Oct and Dec/Nov")
nov=[(ND[y][10]/30)/(ND[y][9]/31) for y in ND]; dec=[(ND[y][11]/31)/(ND[y][10]/30) for y in ND]
print("  Nov/Oct: "+" ".join(f"{x:.3f}" for x in nov)+f"   mean {st.mean(nov):.4f} sd {st.stdev(nov):.4f}")
print("  Dec/Nov: "+" ".join(f"{x:.3f}" for x in dec)+f"   mean {st.mean(dec):.4f} sd {st.stdev(dec):.4f}")
print("Needed Dec/Nov (EIA basis) for YES given Nov/Oct (Oct = EIA estimate above):")
for g in (0.98,0.99,1.00,1.01,1.02,1.03):
    nov_d=oct_eia/31*g; nov_t=nov_d*30
    dec_need=(need_q4-oct_eia-nov_t)/31
    print(f"  Nov/Oct={g:.2f}: Nov {nov_t:.0f}; need Dec > {dec_need*31:.0f} = {dec_need:.1f} kb/d  = Dec/Nov {dec_need/nov_d:.4f}")
print("Kill/confirm lines (pre-registered): Dec/Nov needed > 1.035 (above all 12 historical Dec/Nov ratios, max %.3f) -> treat P(YES) as < 5%%; needed < 0.95 -> P(YES) > 80%% (3 of 12 historical ratios are at or below 0.95)." % max(dec))
print("Historical Dec/Nov >= 1.035: %d of 12; <= 0.95: %d of 12" % (sum(x>=1.035 for x in dec), sum(x<=0.95 for x in dec)))

print("\n== 7. Clip arithmetic: 995.57 lots @0.04 then 781.32 lots @0.05 (orderbook 2026-12-22T08:3xZ; yes ask = 1 - best NO bid) ==")
c1,p1,c2,p2=995,0.04,781,0.05          # lots rounded down to whole contracts
cost=c1*p1+c2*p2; fees=fee_c(p1,c1)+fee_c(p2,c2); lots=c1+c2
print(f"lots {lots}, premium ${cost:.2f}, fees ${fees:.2f}, all-in ${cost+fees:.2f} (= worst-case loss; 0.5% of a $100,000 desk = $500)")
for p in (0.05,0.10,0.15,0.20,0.30,0.40):
    print(f"  true P(YES)={p:.2f}: EV = ${p*lots-cost-fees:+.2f}  (first clip only: ${p*c1-c1*p1-fee_c(p1,c1):+.2f})")
print("  P(YES) at which the whole clip breaks even: %.4f; first clip only: %.4f" % ((cost+fees)/lots, (c1*p1+fee_c(p1,c1))/c1))

print("\n== 8. What the EIA October print (PSM 2026-12-31) does to the answer: R* = needed (Nov+Dec daily avg)/(Oct daily) ==")
Rall=[R[y] for y in R]; R17=[R[y] for y in R if y>=2017 and y!=2020]
print("  EIA Oct (kb)  Oct kb/d   R*      share of 12 R >= R*   share of 8 R(2017-25 ex 2020) >= R*")
for o in (35500,35808,36000,36300,36564,36800,37000,37300,37600):
    rs=(need_q4-o)/(o/31*61)
    print(f"  {o:>8}   {o/31:8.1f}  {rs:.4f}   {sum(x>=rs for x in Rall):>2}/12              {sum(x>=rs for x in R17)}/8")
print("  EIA Oct at which R* equals the largest historical R (%.4f): %.0f" % (max(Rall), need_q4/(1+max(Rall)*61/31)))
