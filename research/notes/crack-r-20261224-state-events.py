"""CRACK-210: what the state daily-change 'Large increase' (>= +1.5c) results say about the day-by-day profile
of a tax reinstatement, with same-day controls, and what the evidence can and cannot support.
Run: python3 -I research/notes/crack-r-20261224-state-events.py  (repo root)"""
import json, os, math, sys
root = os.getcwd()
sys.path.insert(0, root)
from engine.fees import kalshi_fee   # read-only import of the fund fee formula
d = json.load(open(os.path.join(root, "research/notes/crack-r-20261224-inputs.json")))
r = d["state_li_results"]
def row(st, dates):
    return [(dt, r[st].get(dt)) for dt in dates]
dates = ["2026-11-29","2026-11-30","2026-12-01","2026-12-02","2026-12-03","2026-12-04","2026-12-05","2026-12-06","2026-12-07"]
print("LI = state AAA regular average rose >= 1.5c vs previous day.  Y/n, volume (contracts) in brackets")
print("date        " + "".join(f"{s:>16}" for s in ("NC(tax D0=12-01)","IN(tax D0=12-05)","SC ctrl","VA ctrl","TN ctrl")))
for dt in dates:
    cells = []
    for st in ("NC","IN","SC","VA","TN"):
        v = r[st].get(dt)
        cells.append("." if v is None else f"{'Y' if v[0]=='yes' else 'n'}({v[1]:.0f})")
    print(dt + "  " + "".join(f"{c:>16}" for c in cells))
print()
# national context from the AAA history the repo holds
import csv
g = {x["date"]: float(x["mid"]) for x in csv.DictReader(open(os.path.join(root, "research/notes/p4-aaa-history-2026-12-24/gas_prints.csv")))}
ks = sorted(g)
print("national AAA regular daily change (c) on the same dates:",
      {k[5:]: round((g[k]-g[ks[i-1]])*100,2) for i,k in enumerate(ks) if k in dates and i>0})
print()
print("IDENTIFICATION CHECK")
print(" NC day 0 (12-01): n; NC day +1 (12-02): Y  -- but SC and TN (no tax change) are also Y on 12-02 and SC Y on 12-03,")
print(" so a regional wholesale rebound explains NC's 12-02 without the tax: day-offset NOT identified by the buckets.")
print(" IN: Y on 12-03 and 12-04 (before the tax), n on day 0 (12-05, volume 9,381 contracts), Y on 12-06 and 12-07:")
print(" increases arrived on both sides of the date (Indiana is a price-cycling state): timing NOT identified either.")
print()
# the one statement the data do support: day-0 LI on the day the tax returned was NO in both events
def cp_lower(k, n, a=0.10):
    # one-sided exact Clopper-Pearson lower bound on a binomial proportion at confidence 1-a (bisection)
    if k == 0: return 0.0
    lo, hi = 0.0, 1.0
    for _ in range(80):
        m = (lo + hi) / 2
        tail = sum(math.comb(n, j) * m**j * (1-m)**(n-j) for j in range(k, n+1))
        if tail > a: hi = m
        else: lo = m
    return hi
n, k = 2, 2
print(f"day-0 LI = NO in {k} of {n} events (NC 12-01, IN 12-05).  Beta(1,1) posterior mean {(k+1)/(n+2):.2f};")
print(f"  exact one-sided 90% lower bound on P(day-0 NO) = {cp_lower(k,n):.3f}  -> any ask on the day-0 NO side above ~{cp_lower(k,n):.2f} is not supported by this sample.")
print()
print("Break-even NO ask on a day-0 LI contract (taker, 100 lots), fee = ceil(0.07*C*P*(1-P)) with P = YES price:")
for p_no_true in (0.75, 0.60, 0.50):
    for ask_no in (0.40, 0.55, 0.70):
        yes = 1 - ask_no
        f = kalshi_fee(yes, 100) / 100.0
        ev = p_no_true - ask_no - f
        print(f"  P(NO)={p_no_true:.2f} ask_no={ask_no:.2f}  fee/ct={f:.4f}  EV/ct={ev:+.4f}")
print()
print("Ohio START analogue (down-leg): Cleveland day-0 -10c of 38.5c (26%); AAA Ohio 4.24 (09-30) -> 3.74 (10-07) = -50c in 7 days incl. a pre-existing fall.")
print("Capacity evidence: IN day-0 LI market traded 9,381 contracts (OI 8,780) vs 25-470 on neighbouring days: the tax-return day is where the volume is.")

print()
print("DAY-0 PASS-THROUGH BOUNDS from the two NO results (state average rose < 1.5c on the day the tax returned):")
cs = d["eia_motor_gasoline_2024_kbbl"]; US = cs["US"]
for st, tax, nm in (("NC", 41.0, "NC 12-01"), ("IN", 62.5, "IN 12-05")):
    f0 = 1.5 / tax
    print(f"  {nm}: f(day0) < 1.5/{tax} = {100*f0:.1f}% of the tax; national contribution < {cs[st]/US*100*f0*tax/100:.3f}c (= state weight {100*cs[st]/US:.2f}% x 1.5c)")
oh = cs["OH"] / US
print(f"  Ohio 2027-01-03 by the same bound: day-0 national contribution < {100*oh*1.5/100:.3f}c, so the Monday 2027-01-04 print (day +1) is unlikely to hold more than a fraction of the {oh*38.5:.2f}c step;")
print("  the bulk lands after 2027-01-04 -> the instruments are the W-11JAN weekly (listed ~01-04), the D ladders of 01-05..01-10 and the Ohio state buckets, not W-04JAN.")
