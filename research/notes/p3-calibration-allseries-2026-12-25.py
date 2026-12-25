"""P3 natgas/TTF calibration cells: how surprising is 'no losing event' under a calibrated price?
Inputs are the cell mids and event counts printed by scripts/calibration.py for KXNATGASD (see the .out.txt and
research/calibration/latest.md). Pure arithmetic, no data access: P(no loss in n independent events) = q**n where
q = P(the held side wins) if the quoted mid is calibrated. Bonferroni over the m cells the scanner tested."""
cells = [  # (label, side, yes mid, events)
    ("0-2h 25-50", "NO", 0.391, 4), ("0-2h 10-25", "NO", 0.182, 4), ("0-2h 0-10", "NO", 0.036, 4),
    ("2-6h 75-90", "YES", 0.825, 4), ("6-24h 75-90", "YES", 0.839, 4), ("24-72h 75-90", "YES", 0.836, 4),
    ("2-6h 90-100", "YES", 0.961, 4),
]
m = 146  # calibration.py cell tests for --series KXNATGAS (m=146 incl. both sides)
for lab, side, mid, n in cells:
    q = (1 - mid) if side == "NO" else mid
    p = q ** n
    print(f"{lab:14s} {side:3s} mid {mid:.3f} n={n}  P(no loss | calibrated) = {p:.3f}  Bonferroni-adjusted {min(1, p*m/2):.2f}")
print("Independent KXNATGASD underlying-days so far: 4 (12-21..12-24). 12-25 has no listing; next 12-28 22:00Z.")
