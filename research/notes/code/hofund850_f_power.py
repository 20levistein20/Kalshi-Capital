#!/usr/bin/env python3
"""HOFUND-850 candidate (f): the metals overnight NO cell, power of the DRAFT specs via holdout.do_power
(the `holdout.py power` path: in sample + a COUNT of hold-out close days; no hold-out quote or outcome read).
Nothing is filed under research/holdout/prereg/. Run: python3 -I research/notes/code/hofund850_f_power.py"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import holdout                   # noqa: E402
DATA = str(ROOT / "data")
M = ["KXCOPPERD", "KXSILVERD", "KXGOLDD"]
SPECS = [("F9_metals_no_2_10_9h", M, [8.5, 9.5]), ("F12_metals_no_2_10_12h", M, [11.5, 12.5]), ("F15_metals_no_2_10_15h", M, [14.5, 15.5]),
         ("P6_gold_silver_no_2_10_9h", ["KXGOLDD", "KXSILVERD"], [8.5, 9.5]), ("P7_copper_no_2_10_9h", ["KXCOPPERD"], [8.5, 9.5])]
for name, ser, h in SPECS:
    reg = {"id": "DRAFT-" + name, "pod": "FUND", "author": "HOFUND-850 researcher", "tool": "cell",
           "args": {"series": ser, "band": [2, 10], "side": "no", "h": h, "max_spread": 5.0}, "hypothesis": "draft", "kill": "draft"}
    errs = holdout.problems(reg, reg["id"], ROOT)
    pw, s, own, lines = holdout.do_power(reg, DATA, None, ROOT)
    print(f"{name}: valid={not errs} {errs or ''} in sample n={s['n']} mean={s['mean']:.3f} t={s['t']:.2f} lost={s['lost']} worst={s['worst']:.1f}")
    for ln in lines:
        print("   ", ln)
    print("   tool line:", own)
    print()
