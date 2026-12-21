"""Storage-census arithmetic (2026-12-21). Read-only; quotes below were typed in from public connector reads, see PROVENANCE.
Run: python3 -I research/notes/storage_ladder_fit.py /home/claude/kalshi-capital
PROVENANCE (Kalshi connector get_event_odds, public):
  KXEIACRUDEW-26DEC23  fetched_at 2026-12-21T00:11:09.707Z   KXSPRLVL-26DEC23 fetched_at 2026-12-21T00:11:09.735Z
  KXEIAGASINVM-27JAN29 fetched_at 2026-12-21T00:19:39.277Z
Weekly EIA levels (million bbl) come from pages opened with WebFetch (see the note's source list); the fedprimerate PDFs and
oilandgas360 pages are third-party copies of the EIA release, not EIA itself.
"""
import sys, math, importlib.util
root = sys.argv[1]
spec = importlib.util.spec_from_file_location('fees', root + '/engine/fees.py'); fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))

def fit(strikes, mids, above=True):
    """least squares of P on normal CDF; grid search mu, sd"""
    best = None
    for i in range(0, 4001):
        mu = strikes[0] - 5 + i * (strikes[-1] - strikes[0] + 10) / 4000.0
        for sd in [x * 0.1 for x in range(5, 120)]:
            e = 0.0
            for k, p in zip(strikes, mids):
                q = (1 - Phi((k - mu) / sd)) if above else Phi((k - mu) / sd)
                e += (q - p) ** 2
            if best is None or e < best[0]: best = (e, mu, sd)
    return best

# ---- 1. KXEIACRUDEW (P(above K), bid/ask $) ----
cr = {428: (.03, .04), 427: (.06, .07), 426: (.11, .12), 425: (.19, .20), 424: (.28, .29), 423: (.38, .39), 422: (.46, .51), 421: (.58, .63), 420: (.71, .73), 419: (.81, .82), 418: (.89, .90), 417: (.91, .92)}
ks = sorted(cr); mids = [sum(cr[k]) / 2 for k in ks]
e, mu, sd = fit(ks, mids)
print('CRUDE weekly ladder: normal fit mu=%.2f sd=%.2f rmse=%.3f (12 rungs); last print 422.5 (week ending 2026-12-11)' % (mu, sd, math.sqrt(e / len(ks))))
print('  spreads (c):', {k: round(100 * (cr[k][1] - cr[k][0])) for k in ks})
print('  implied change vs last print: %.2f Mbbl, sd of weekly change %.2f Mbbl' % (mu - 422.5, sd))
# non-monotone check
print('  monotone mids:', all(mids[i] >= mids[i + 1] for i in range(len(mids) - 1)), '(strikes ascending) mids=', mids)

# ---- 2. KXSPRLVL ----
spr = [(2026, '11-13', 276.4), ('', '11-20', 273.5), ('', '11-27', 270.5), ('', '12-04', 267.1), ('', '12-11', 263.1)]
lv = [x[2] for x in spr]; ch = [round(lv[i + 1] - lv[i], 1) for i in range(len(lv) - 1)]
print('SPR weekly levels', lv, 'changes', ch)
print('  next-week level if draw = last (4.0): %.1f ; if draw = mean of last 4 (%.2f): %.2f ; if trend +0.35/wk (4.35): %.2f' % (lv[-1] - 4.0, -sum(ch) / 4, lv[-1] + sum(ch) / 4, lv[-1] - 4.35))
print('  ladder: above 259 bid/ask .50/.58 (4 on bid, 90 on ask), above 260 .05/.15, above 258 .83/.93; above 261..269 bid none, ask .05-.06 (size 90)')
print('  P(>259) mid .54 -> implied median level ~259.1 -> implied draw ~4.0 (== last print draw)')

# ---- 3. KXEIAGASINVM ----
gb = {230: (.90, .99), 225: (.63, .71), 220: (.07, .15), 215: (.01, .10), 210: (.01, .11), 205: (.02, .08), 200: (.01, .07), 195: (.01, .04)}  # P(below K)
ks = sorted(gb); mids = [sum(gb[k]) / 2 for k in ks]
print('GASOLINE month-end ladder P(below K) mids:', dict(zip(ks, [round(m, 3) for m in mids])))
e, mu, sd = fit([220, 225, 230], [sum(gb[k]) / 2 for k in (220, 225, 230)], above=False)
print('  3-rung normal fit (220,225,230): mu=%.2f sd=%.2f ; linear-interp median between 220 and 225: %.2f' % (mu, sd, 220 + 5 * (0.5 - 0.11) / (0.69 - 0.11)))
w = [('11-13', 215.9), ('11-20', 217.7), ('11-27', 218.8), ('12-04', 223.2), ('12-11', 226.3)]
print('  weekly total motor gasoline (EIA via third-party copies):', w)
proxy = 218.8 + 3 / 7.0 * (223.2 - 218.8)
print('  proxy for 2026-11-30 by linear interpolation of Nov 27 and Dec 4 weekly: %.2f ; latest weekly (Dec 11) %.1f' % (proxy, 226.3))
print('  UNMEASURED weekly-vs-monthly gap g. Scenario P(below K) if month-end ~ N(proxy, sd_g):')
for sdg in (1.0, 2.0, 3.0, 4.0):
    print('   sd_g=%.0f: P(<220)=%.2f  P(<225)=%.2f  P(<230)=%.2f   (market mids .11 / .67 / .945)' % (sdg, Phi((220 - proxy) / sdg), Phi((225 - proxy) / sdg), Phi((230 - proxy) / sdg)))
print('  market median minus proxy: %.2f Mbbl' % (220 + 5 * (0.5 - 0.11) / (0.69 - 0.11) - proxy))

# ---- 4. fees (engine/fees.py) ----
mk = {'fee': ['k', 1.0, 0]}
def row(label, px, qty):
    t = fees.fee(None, mk, px, qty); m = fees.fee(None, mk, px, qty, maker=True)
    print('  %-34s px %.2f qty %4d taker $%.2f (%.2fc/ct) maker $%.2f ; breakeven P(taker) %.3f' % (label, px, qty, t, 100 * t / qty, m, px + t / qty))
print('FEES via engine/fees.fee, fee list [k,1.0,0] as recorded in data/snaps for these series:')
row('GAS Below220 YES ask', .15, 100); row('GAS Below220 YES ask', .15, 200); row('GAS Below225 YES ask', .71, 100)
row('CRUDE >422 YES ask', .51, 100); row('CRUDE >423 YES ask', .39, 1000); row('CRUDE >428 YES ask', .04, 1000)
row('SPR >259 YES ask', .58, 90); row('SPR >260 YES ask', .15, 90)
print('  hand check 100 ct @0.15: 0.07*100*0.15*0.85 = %.4f -> ceil to cent = $0.90' % (0.07 * 100 * .15 * .85))
# ---- 5. capacity ----
print('CAPACITY (best-level sizes from the reads): GAS T220 ask 200 ct (=$30 at risk), bid side 200; T225 ask 240 ct (=$170); OI T220 150.70, T225 566.22')
# ---- 6. storage jump sizes ----
infl = 3550.0  # Bcf, order of magnitude only: 2026-10-16 level 3,644 (EIA table, opened) less ~2 months of withdrawals; ASSUMPTION flagged
coef = 2.4     # % futures move per 1% unexpected level change (Halova, Kurov, Kucher 2013, OLS, 2003-2012, n=435)
per_bcf = coef * (1 / infl) * 100  # percent move per 1 Bcf surprise
print('STORAGE JUMP: paper OLS -2.4%% price per +1%% unexpected level => %.3f%% per Bcf at ~%d Bcf stocks (ASSUMED level)' % (per_bcf, infl))
for s in (4, 7, 10):
    print('   surprise sd %2d Bcf (ASSUMED, no sample opened) -> price sd %.2f%% ; bot storage_jump 2.5%% would need sd %.0f Bcf' % (s, s * per_bcf, 2.5 / per_bcf))
print('   measured release-hour excess from perp candles (n=3): sqrt(1.472^2-0.910^2)=%.2f%%' % math.sqrt(1.472 ** 2 - 0.910 ** 2))
