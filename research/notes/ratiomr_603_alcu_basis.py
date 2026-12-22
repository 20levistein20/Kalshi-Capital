"""RATIOMR-603 step 4: is the Al/Cu reversion in the perp's premium to its index, or in the index? (engine 30-min bars only: 2.2 days)
Run from the repo root: python3 -I research/notes/ratiomr_603_alcu_basis.py"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ratiomr_603_common import *
cand, bars, tape, cfg = load()
AL, CU = "KXALUMINUMPERP", "KXCOPPERPERP"
ba = {int(r[0]): r for r in bars[AL]}; bc = {int(r[0]): r for r in bars[CU]}
kk = [k for k in sorted(set(ba) & set(bc)) if ba[k][4] == 1 and bc[k][4] == 1 and ba[k][1] and bc[k][1] and ba[k][2] and bc[k][2]]
tb = np.array(kk)
for name, f in (("perp mid ratio", lambda k: math.log(ba[k][1] / bc[k][1])), ("index (ref) ratio", lambda k: math.log(ba[k][2] / bc[k][2])),
                ("Al basis mid/ref", lambda k: math.log(ba[k][1] / ba[k][2])), ("Cu basis mid/ref", lambda k: math.log(bc[k][1] / bc[k][2]))):
    x = np.array([f(k) for k in kk]); m = np.diff(tb) == 1800
    r = ar1_pairs(x[:-1][m], np.diff(x)[m])
    print("%-20s n=%d steps  sd %.1f bps  b %.3f t %.2f hl %.1f h   mean %.1f bps" % (name, m.sum(), x.std() * 1e4, r[1], r[2], halflife(r[1]) / 2, x.mean() * 1e4))
print("bars used: %d open-book 30-min bars with both mids and refs" % len(kk))
