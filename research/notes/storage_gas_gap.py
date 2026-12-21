"""Weekly -> monthly total-gasoline stocks gap (EIA WGTSTUS1 last week of month vs MGTSTUS1 month-end), thousand bbl -> Mbbl.
Data typed from two EIA pages opened with WebFetch on 2026-12-21 (see research/notes/storage-census-2026-12-21.md sources 8,9).
Run: python3 -I research/notes/storage_gas_gap.py
"""
import math, statistics as st
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
monthly = {  # MGTSTUS1, thousand bbl
 '2024-01':252096,'2024-02':240686,'2024-03':233532,'2024-04':233705,'2024-05':231654,'2024-06':232519,'2024-07':224380,'2024-08':220700,'2024-09':219773,'2024-10':212575,'2024-11':221030,'2024-12':238217,
 '2025-01':251128,'2025-02':243727,'2025-03':234212,'2025-04':228284,'2025-05':228884,'2025-06':233080,'2025-07':229626,'2025-08':222943,'2025-09':223093,'2025-10':209448,'2025-11':219418,'2025-12':243853,
 '2026-01':261034,'2026-02':253922,'2026-03':242995,'2026-04':221699,'2026-05':220389,'2026-06':219441,'2026-07':214632,'2026-08':209337,'2026-09':204827}
weekly = {  # WGTSTUS1 last week ending in the month: (week-ending day-of-month, month length, value)
 '2024-01':(26,31,254134),'2024-02':(23,29,244205),'2024-03':(29,31,227816),'2024-04':(26,30,227087),'2024-05':(31,31,230946),'2024-06':(28,30,231672),'2024-07':(26,31,223757),'2024-08':(30,31,219242),'2024-09':(27,30,221202),'2024-10':(25,31,210868),'2024-11':(29,30,214603),'2024-12':(27,31,231384),
 '2025-01':(31,31,251088),'2025-02':(28,28,246838),'2025-03':(28,31,237577),'2025-04':(25,30,225540),'2025-05':(30,31,228300),'2025-06':(27,30,232126),'2025-07':(25,31,228405),'2025-08':(29,31,218539),'2025-09':(26,30,220694),'2025-10':(31,31,206009),'2025-11':(28,30,214422),'2025-12':(26,31,234334),
 '2026-01':(30,31,257898),'2026-02':(27,28,253130),'2026-03':(27,31,240861),'2026-04':(24,30,222299),'2026-05':(29,31,214955),'2026-06':(26,30,213966),'2026-07':(31,31,209658),'2026-08':(28,31,205669),'2026-09':(25,30,204362)}
rows = []
for m in sorted(monthly):
    d, n, w = weekly[m]
    rows.append((m, n - d, (monthly[m] - w) / 1000.0))
print('month   days_between_last_weekly_and_month_end   monthly-minus-weekly (Mbbl)')
for m, off, g in rows: print(m, off, '%+.2f' % g)
allg = [g for _, _, g in rows]; near = [g for _, off, g in rows if off <= 3]
print('ALL  n=%d mean %+.2f sd %.2f min %+.2f max %+.2f' % (len(allg), st.mean(allg), st.stdev(allg), min(allg), max(allg)))
print('<=3 days  n=%d mean %+.2f sd %.2f' % (len(near), st.mean(near), st.stdev(near)))
nov = [(m, g) for m, off, g in rows if m.endswith('-11')]
print('November rows', nov, ' (month-end 1-2 days after last weekly)')
print('months with gap>0: %d of %d' % (sum(g > 0 for g in allg), len(allg)))
# Prediction for 2026-11: weekly 2026-11-27 = 218.820 (3 days before month-end)
w = 218.820
for lab, mu, sd in (('all-months gap', st.mean(allg), st.stdev(allg)), ('<=3-day gap', st.mean(near), st.stdev(near)), ('Nov-only (2 obs)', st.mean([g for _, g in nov]), 1.0)):
    m = w + mu
    print('%-18s centre %.2f sd %.2f : P(<220)=%.3f  P(<225)=%.3f  P(<230)=%.3f   [market mids .110 / .670 / .945]' % (lab, m, sd, Phi((220 - m) / sd), Phi((225 - m) / sd), Phi((230 - m) / sd)))
print('market 3-rung fit centre 223.71 sd 3.10 (storage_ladder_fit.py)')
