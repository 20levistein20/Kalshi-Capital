"""P4 tax-step calendar, 2026-12-25: dated national AAA step (cents) at the 12-31, 01-04 and 01-11 prints.
step_national(c) = sum_s  w_s * tax_change_s * f_s(d)      w_s = EIA SEDS 2024 motor-gasoline share (UPPER BOUND: AAA's own
weights are not verified), f = share of the tax change already in the AAA print d days after the tax is back.
MEASURED : weights/tax sizes typed in research/notes/crack-r-20261224-inputs.json (EIA table could NOT be re-opened 12-25: blocked);
           day-0 flat in 2 of 2 returns (Kalshi LI buckets NC 12-01, IN 12-05, finalized NO) -> f(0) < 3.7% (NC) / 2.4% (IN).
ASSUMED  : f(d) for d >= 1. Scenario LOW = linear 0% (d0) -> 50% (d7), flat after; HIGH = linear 5% (d0) -> 100% (d7), flat after
           (the task's day-0 0-5% and day-7 50-100%). Day 4 and day 11 are interpolation/extension, not observations.
SECONDHAND (not re-opened today): the 12-24 status note reads AAA state prints NC +20c on day+1 (49% of 41c) and IN ~+32-34c (52%)
           on day+1, 73% by day+2; both confounded by wholesale moves. Shown as a sensitivity row, not used in LOW/HIGH.
Run: python3 -I research/notes/p4-tax-steps-2026-12-25-steps.py  (repo root)"""
import json, os, datetime as dt
root = os.getcwd()
d = json.load(open(os.path.join(root, "research/notes/crack-r-20261224-inputs.json")))
c = d["eia_motor_gasoline_2024_kbbl"]; US = c["US"]
w = lambda s: c[s] / US
D = dt.date
prints = {"12-31 (KXAAAGASM-26DEC31)": D(2026, 12, 31), "01-04 (KXAAAGASW-27JAN04)": D(2027, 1, 4), "01-11 (W-27JAN11)": D(2027, 1, 11)}
def f_low(n):  return 0.0 if n < 0 else min(0.5, 0.5 * n / 7)
def f_high(n): return 0.0 if n < 0 else min(1.0, 0.05 + 0.95 * n / 7)
# events: name, state, cents, first day the higher tax is in force
ev = {
 "GA lapse (33.3c)":      ("GA", 33.3, D(2026, 12, 31)),
 "OH not extended (38.5c)": ("OH", 38.5, D(2027, 1, 3)),
 "UT cut ends (6.0c; 3.6c alt)": ("UT", 6.0, D(2027, 1, 1)),
 "IL freeze ends (+1.3c, disputed)": ("IL", 1.3, D(2027, 1, 1)),
 "Jan-1 indexation basket (net, 6 states)": (None, None, D(2027, 1, 1)),
}
basket = sum(w(s) * v for s, v in d["jan1_indexation_cents_per_gal"].items() if not s.startswith("_"))  # cents at f=1
print("weights (EIA 2024 share of US motor gasoline): " + "  ".join(f"{s} {100*w(s):.2f}%" for s in ("GA", "OH", "UT", "IL", "NC", "IN")))
print(f"full national step at f=1: GA {w('GA')*33.3:.3f}c  OH {w('OH')*38.5:.3f}c  UT {w('UT')*6.0:.3f}c (3.6c: {w('UT')*3.6:.3f})  IL {w('IL')*1.3:.3f}c  Jan-1 basket {basket:.3f}c")
print("Georgia day-0 national bound from the task band: 0 to", f"{w('GA')*33.3*0.05:.3f}c;  from measured NC/IN day-0 bound (<3.7%/<2.4% of tax): <{w('GA')*33.3*0.037:.3f}c / <{w('GA')*33.3*0.024:.3f}c")
print("Day counts d = print date - first day the tax is back (print taken the morning of its date):\n")
def step(name, pdate, f):
    if name.startswith("Jan-1"):
        n = (pdate - ev[name][2]).days; return basket * f(n)
    s, cents, start = ev[name]; n = (pdate - start).days
    return w(s) * cents * f(n)
def table(title, names):
    print(title)
    print("  print".ljust(30) + "d".ljust(4) + "component".ljust(42) + "LOW c".ljust(9) + "HIGH c")
    out = {}
    for lab, pd in prints.items():
        lo = hi = 0.0
        for nm in names:
            n = (pd - ev[nm][2]).days
            a, b = step(nm, pd, f_low), step(nm, pd, f_high)
            lo += a; hi += b
            print("  " + lab.ljust(28) + str(n).ljust(4) + nm.ljust(42) + f"{a:7.3f}  {b:7.3f}")
        print("  " + lab.ljust(28) + "    " + "TOTAL".ljust(42) + f"{lo:7.3f}  {hi:7.3f}")
        out[lab] = (lo, hi)
    print()
    return out
A = table("(a) GEORGIA LAPSES, Ohio not extended (headline)", ["GA lapse (33.3c)", "OH not extended (38.5c)"])
B = table("(b) GEORGIA RENEWED, Ohio not extended", ["OH not extended (38.5c)"])
C = table("(c) GEORGIA LAPSES, Ohio EXTENDED (K0 for Ohio)", ["GA lapse (33.3c)"])
O = table("(d) small items, upper bound each (UT 6.0c, IL +1.3c, Jan-1 basket) - each < 0.1c on its own", ["UT cut ends (6.0c; 3.6c alt)", "IL freeze ends (+1.3c, disputed)", "Jan-1 indexation basket (net, 6 states)"])
print("INCREMENTS for the weekly pair (01-11 print minus 01-04 print), case (a):", f"LOW {A['01-11 (W-27JAN11)'][0]-A['01-04 (KXAAAGASW-27JAN04)'][0]:.3f}c  HIGH {A['01-11 (W-27JAN11)'][1]-A['01-04 (KXAAAGASW-27JAN04)'][1]:.3f}c")
print("Georgia-only difference (a)-(b), i.e. what the Georgia decision alone is worth in the print:")
for lab in prints: print(f"  {lab}: LOW {A[lab][0]-B[lab][0]:.3f}c  HIGH {A[lab][1]-B[lab][1]:.3f}c")
print("\nSENSITIVITY (secondhand day+1 observations, NC 49% / IN ~52% on the first print after day 0; NOT in LOW/HIGH):")
print(f"  Ohio 01-04 print (d=1) at f=0.50: {w('OH')*38.5*0.5:.3f}c   vs LOW {w('OH')*38.5*f_low(1):.3f}c / HIGH {w('OH')*38.5*f_high(1):.3f}c")
print(f"  Georgia 01-04 print (d=4) at f=0.73 (IN day+2): {w('GA')*33.3*0.73:.3f}c;  12-31 print (d=0) stays 0-{w('GA')*33.3*0.05:.3f}c")
print(f"  AAA-weight uncertainty: scale every number by 0.7-1.3 (unverified).")
