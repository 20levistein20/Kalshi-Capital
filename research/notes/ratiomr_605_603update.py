"""RATIOMR-605 side check: what the pre-registered RATIOMR-603 statistic (AR(1) t of ln(aluminium/copper) on consecutive hourly steps) says on the
data that ARRIVED AFTER 603 was written (2026-12-22 00:00 UTC onward; 603's own sample ended 12-22 00:00).  Uses 603's helper (ar1_pairs, halflife).
This is NOT the confirmation test (that needs >= 360 new consecutive steps, ~2027-01-12); it is the running count.
Run from the repo root:  python3 -I research/notes/ratiomr_605_603update.py"""
import os, sys, math, datetime as dt
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import ratiomr_603_common as C
cand, bars, tape, cfg = C.load()
A = C.hourly_close(cand, "KXALUMINUMPERP"); B = C.hourly_close(cand, "KXCOPPERPERP")
ks = np.array(sorted(set(A) & set(B)), dtype=np.int64)
x = np.log(np.array([A[k] for k in ks]) / np.array([B[k] for k in ks]))
CUT = int(dt.datetime(2026, 12, 22, 0, 0, tzinfo=dt.UTC).timestamp())
for label, sel in (("603 sample (<= 12-22 00:00)", ks <= CUT), ("fresh (>= 12-22 00:00)", ks >= CUT), ("all 30 days", ks > 0)):
    kk, xx = ks[sel], x[sel]
    u, y, n, gaps = C.consec_pairs(kk, xx)
    a, b, t, se, rs = C.ar1_pairs(u, y)
    print("%-28s rows %3d consecutive steps %3d gaps %d | b %.4f t %.2f half-life %.1f h | level sd %.0f bps" % (label, len(kk), n, gaps, b, t, C.halflife(b), xx.std() * 1e4))
# fresh steps still needed
kk = ks[ks >= CUT]; u, y, n, gaps = C.consec_pairs(kk, x[ks >= CUT])
print("fresh consecutive steps so far %d; 603 needs 360 (date at ~24 steps/weekday: %.0f more weekdays)" % (n, (360 - n) / 24.0))
