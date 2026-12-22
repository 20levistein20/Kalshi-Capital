"""New-idea screen: do the energy perps carry a persistent mid-vs-index basis that funding would pay for (carry leg of a spread)?
Funding = premium of mid over the reference index, deadband 1 bp (config perps.funding_deadband 0.0001), paid 3x a day.
Open-book bars only (bar spread <= 50 bps of mid). python3 -B -I <file> from repo root."""
import json, statistics as st
bars = json.load(open('data/meta/perp_bars.json'))
print("ticker  n_open_bars  basis bps: median / mean / sd / p10 / p90   share of bars with |basis| > 1 bp (funding deadband)")
for k in ('KXBRENTFUTURE', 'KXWTIFUTURE', 'KXDIESELFUTURE', 'KXRBOBFUTURE', 'KXHHGASFUTURE'):
    rows = [r for r in bars[k] if r[4] and r[2] and r[3] is not None and r[3] <= 50e-4 * r[1]]
    b = sorted((r[1] - r[2]) / r[2] * 1e4 for r in rows)
    print(k, len(b), "%.1f / %.1f / %.1f / %.1f / %.1f" % (st.median(b), st.mean(b), st.pstdev(b), b[len(b) // 10], b[9 * len(b) // 10]), " share>1bp %.2f" % (sum(abs(x) > 1 for x in b) / len(b)))
print("A carry of c bps per 8 h pays 3c per day against a 56-57 bps spread-leg round trip (48 fees + ~8 spread): breakeven hold in days = 56/(3c).")
for k, c in (('crude/products', 2.0), ('HH (BASISMR-303 territory)', 45.0)):
    print("  %s: c = %.0f bps per 8 h -> %.1f days" % (k, c, 56 / (3 * c)))
