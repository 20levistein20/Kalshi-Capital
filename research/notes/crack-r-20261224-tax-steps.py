"""CRACK-210: size of the known, dated tax steps in the AAA national regular average.
step_national(cents) = sum_s  w_s * delta_tax_s * f   with w_s = state share of US motor gasoline use
(EIA SEDS 2024) and f = share of the tax change that has reached the AAA print by the print date.
Run:  python3 -I research/notes/crack-r-20261224-tax-steps.py   (from the repo root)"""
import json, os
root = os.getcwd()
d = json.load(open(os.path.join(root, "research/notes/crack-r-20261224-inputs.json")))
c = d["eia_motor_gasoline_2024_kbbl"]; US = c["US"]
w = lambda s: c[s] / US
print("state weights (share of US motor gasoline use, EIA SEDS 2024):")
for s in ("OH", "GA", "UT", "NC", "IN", "FL", "MI", "NY", "NJ", "WV", "MN"):
    print(f"  {s}: {100*w(s):5.2f}%")
print()
ts = d["tax_steps_cents_per_gal"]
fr = (0.25, 0.5, 0.75, 1.0)
print("national step (c/gal) by pass-through fraction f reached at the print:")
print("  event".ljust(34) + "".join(f"f={f:<6}" for f in fr))
def row(name, cents):
    print("  " + name.ljust(32) + "".join(f"{cents*f:<8.2f}" for f in fr))
oh = w("OH") * ts["OH_2027-01-03"]["cents"]
ga = w("GA") * ts["GA_2026-12-31_if_not_renewed"]["cents"]
ut_lo = w("UT") * ts["UT_2027-01-01"]["cents_low"]; ut_hi = w("UT") * ts["UT_2027-01-01"]["cents_high"]
row("OH 2027-01-03 (38.5c, full)", oh)
row("GA 2026-12-31 (33.3c, ONLY if not renewed)", ga)
row("UT 2027-01-01 low 3.6c", ut_lo)
row("UT 2027-01-01 high 6.0c", ut_hi)
idx = sum(w(s) * v for s, v in d["jan1_indexation_cents_per_gal"].items() if not s.startswith("_"))
print(f"  Jan-1 indexation basket (FL MI MN NJ NY WV): {idx:.3f} c at f=1 (not material)")
print()
print("OH full step =", f"{oh:.2f}c at f=1 (EIA consumption weights; AAA's own weighting is NOT verified; scale by 0.7-1.3 for that).")
print("Ohio START analogue: Cleveland day-0 pass-through 10c of 38.5c =", f"{100*10/38.5:.0f}%", "(cleveland19, 2026-10-05).")
