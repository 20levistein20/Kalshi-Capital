"""Monthly EIA first-print ladders vs the weekly path (researcher, 2026-12-21). python3 -I research/notes/inventory_monthly_gap_2026-12-21.py <repo>
Every input was read from a page opened this session (provenance in research/notes/inventory-monthly-weekly-2026-12-21.md). No input from memory.
gap = monthly first-print (EIA MCREXUS2 / MOPUEUS2 series) minus the 4-week average of the weekly estimate ending nearest month-end (fedprimerate.com
copies of EIA WPSR Table 9, 4-week-average columns; window offset noted per row).  The Kalshi books are connector reads 2026-12-22T00:17-00:29Z."""
import sys, math, statistics as st, importlib.util
root = sys.argv[1]
spec = importlib.util.spec_from_file_location('fees', root + '/engine/fees.py'); fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))

# ---- crude exports (kb/d): monthly first print minus 4wk weekly average
exp_gap = {'Apr26 (4wk to 4/24: 5,153; monthly 5,593)': 5593 - 5153, 'Jul26 (4wk to 8/7: 3,391, window shifted 1 wk; monthly 3,556)': 3556 - 3391, 'Aug26 (4wk to 8/28: 3,850; monthly 3,992)': 3992 - 3850}
g = list(exp_gap.values())
print('EXPORTS gaps kb/d:', exp_gap)
print('  n=%d mean %.0f sd %.0f min %d max %d  (all positive; sign test under H0 symmetric: p=%.3f one-sided)' % (len(g), st.mean(g), st.stdev(g), min(g), max(g), 0.5 ** len(g)))
wk = 3734.0   # EIA summary page 4-wk avg crude exports to 11/27/26 (weeks 11/6..11/27) = Nov proxy
print('  Nov-2026 weekly proxy (4wk to 11/27, EIA pet_sum_sndw_dcus_nus_4): %.0f kb/d' % wk)
mk = {4.0: (.30, .35), 4.5: (.01, .11), 5.0: (.01, .11)}
print('  ladder KXEIACRUDEXPM-27JAN29 (P above K, bid/ask):', mk, ' sizes at touch ~200-246 (T4.0: bid 206 ask 219.69)')
mid4 = sum(mk[4.0]) / 2
for label, gm, sd in (('gap 0 (weekly is unbiased)', 0, 250), ('gap +142 (min seen)', 142, 250), ('gap +249 (mean, n=3)', 249, 250), ('gap +440 (max seen)', 440, 250)):
    c = wk + gm
    print('  %-28s centre %.0f sd %d -> P(>4.0)=%.2f  P(>4.5)=%.3f  P(>5.0)=%.4f' % (label, c, sd, 1 - Phi((4000 - c) / sd), 1 - Phi((4500 - c) / sd), 1 - Phi((5000 - c) / sd)))
# ladder-implied centre if sd 250: solve P(>4.0)=mid by bisection on the centre
lo, hi = 3000.0, 5000.0
for _ in range(80):
    m = (lo + hi) / 2
    if 1 - Phi((4000 - m) / 250.0) < mid4: lo = m
    else: hi = m
print('  ladder mid P(>4.0)=%.3f implies centre %.0f kb/d at sd 250 => implied gap %.0f kb/d (observed gaps mean +%.0f, se %.0f, min +%d)' % (mid4, m, m - wk, st.mean(g), st.stdev(g) / math.sqrt(len(g)), min(g)))
for px in (.35,):
    print('  fee on 100 YES >4.0 at ask %.2f: $%.2f = %.2fc/ct;  breakeven fair %.3f' % (px, fees.fee({}, {'fee': ['k', 1.0, 0]}, px, 100), fees.fee({}, {'fee': ['k', 1.0, 0]}, px, 100), px + fees.fee({}, {'fee': ['k', 1.0, 0]}, px, 100) / 100))

# ---- refinery utilization (pct points)
u_gap = {'Nov25 (4wk to 12/5/25 92.7; monthly 93.4; window +1wk into Dec so true gap larger)': 93.4 - 92.7, 'Dec25 (4wk to 12/26/25 94.6; monthly 95.7)': 95.7 - 94.6, 'Dec24 (92.4; 93.0)': 93.0 - 92.4,
         'Feb26 (89.6; 89.0)': 89.0 - 89.6, 'Feb25 (85.6; 85.2)': 85.2 - 85.6, 'Apr26 (90.1; 90.1)': 90.1 - 90.1, 'Apr25 (87.4; 90.8)': 90.8 - 87.4, 'Aug25 (95.5; 95.4)': 95.4 - 95.5, 'Jul26 (4wk to 8/7: 96.5; monthly 96.5)': 96.5 - 96.5}
ug = list(u_gap.values()); ug26 = [-0.6, 0.0, 0.0]; ugx = [x for k, x in u_gap.items() if not k.startswith('Apr25')]
print('\nUTILIZATION gaps (pts):', {k.split(' (')[0]: round(v, 1) for k, v in u_gap.items()})
print('  all n=%d mean %.2f sd %.2f ; ex Apr25 n=%d mean %.2f sd %.2f ; 2026 only (same capacity base as Nov-26) n=3 mean %.2f' % (len(ug), st.mean(ug), st.stdev(ug), len(ugx), st.mean(ugx), st.stdev(ugx), st.mean(ug26)))
uw = 96.5   # EIA 4-wk avg utilization to 11/27/26
print('  Nov-2026 weekly proxy (4wk to 11/27): %.1f ; weekly 12/4 97.2 (4wk), single weeks 11/27 97.8, 12/4 97.7 (last 3 Nov days)' % uw)
book = {96: (.85, .92), 97: (.44, .51), 98: (.07, .17)}
print('  ladder KXEIAREFUTILM-27JAN29 (P above K, bid/ask):', book, '(sizes ~100 at touch)')
for label, gm, sd in (('gap -0.2 (2026 mean)', -0.2, 1.0), ('gap +0.16 (ex Apr25)', 0.16, 0.7), ('gap +0.52 (all n=9)', 0.52, 1.2), ('gap +1.0 (2025 months)', 1.0, 1.2)):
    c = uw + gm
    print('  %-24s centre %.2f sd %.1f -> P(>96)=%.2f P(>97)=%.2f P(>98)=%.2f   | ladder mids %.3f %.3f %.3f' % (label, c, sd, 1 - Phi((96 - c) / sd), 1 - Phi((97 - c) / sd), 1 - Phi((98 - c) / sd), sum(book[96]) / 2, sum(book[97]) / 2, sum(book[98]) / 2))
print('  fees (taker, 100 lots): YES>97 at .51 $%.2f ; NO>96 at .15 (=1-.85 bid) $%.2f ; YES>98 at .17 $%.2f' % tuple(fees.fee({}, {'fee': ['k', 1.0, 0]}, p, 100) for p in (.51, .15, .17)))
