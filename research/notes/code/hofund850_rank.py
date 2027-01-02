#!/usr/bin/env python3
"""HOFUND-850: the ranking arithmetic. Inputs are copied from the outputs named in each line (no data read here).
P = mean of the power tool's 'at the full in-sample mean' and 'at half' chances; value = in-sample mean (c a contract)
x contracts per event x 1 event per bet, with contracts per rung = min(0.5% of a $100k desk / price paid, half the median
displayed size on recorded books) (FUND.md section 5 sizing and the paper engine's half fill) and rungs per event from cell.py.
Run: python3 -I research/notes/code/hofund850_rank.py"""
DESK = 100_000.0
rows = [
    # name, p_full, p_half, mean_c, rungs, events, price, displayed_median, events_per_day
    ("F9 metals NO 2-10c 9h", 1.00, 0.86, 2.396, 1023, 196, 0.9684, 525, 196 / 67),
    ("E  AAAGASD YES 90-98c 3h", 0.80, 0.14, 3.01, 71, 64, 0.951, 2040, 1.0),
    ("B  COPPERD NO 2-10c 12h", 0.87, 0.17, 2.11, 287, 45, 0.955, 1, 1.0),
    ("A  DIESELD NO 10-25c 2h", 0.07, 0.01, 10.38, 40, 40, 0.85, None, 1.0),
]
for name, pf, ph, mean, rungs, ev, px, disp, epd in rows:
    p = (pf + ph) / 2
    cap = 0.005 * DESK / px
    per_rung = min(cap, disp / 2) if disp is not None else cap
    per_event = per_rung * rungs / ev
    val_event = per_event * mean / 100.0
    print(f"{name:28s} P={p:.2f} (full {pf:.2f}, half {ph:.2f}) contracts/rung={per_rung:7.1f} rungs/event={rungs / ev:.2f} "
          f"$ per event at full mean={val_event:7.2f} events/day={epd:.2f} $ a day={val_event * epd:7.2f}  P x $ a day={p * val_event * epd:7.2f}")
