#!/usr/bin/env python3
"""SPREADMR-250: tie-state mass for the one exact-tier crossing (KXAAAGASMINM-26DEC31-3.30 vs KXAAAGASM-26DEC31-3.30).
Rules (connector get_market, fetched 2026-12-25T00:46:16Z): MINM = YES if AAA price is LOWER than $3.30 at any time Dec 1-31;
terminal = YES if STRICTLY GREATER than $3.30 on Dec 31. If the Dec-31 price is exactly $3.300 and the month never printed
below it, BOTH are NO and the YES+YES package pays 0. AAA reports 3 decimals, so the tie state is one 0.001 cell.
Estimate its mass from the ladder itself: mass(cell) ~ (P(S>K_lo)-P(S>K_hi)) mid prices over the rung spacing * 0.001.
Run: python3 -I -W ignore research/notes/spreadmr-20261225-e-aaa-tie.py"""
import glob, gzip, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fs = sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz")))
for fi in (160, 167, 168, 171):
    d = json.load(gzip.open(fs[fi]))
    lad = {}
    for m in d["markets"]:
        if m["series"] == "KXAAAGASM" and m.get("yb") is not None and m.get("ya") is not None:
            lad[float(m["id"].split("-")[-1])] = (m["yb"] + m["ya"]) / 2
    ks = sorted(lad)
    print(f"frame {fi}: AAAGASM rung mids", {k: round(lad[k], 3) for k in ks})
    if 3.30 in lad:
        i = ks.index(3.30)
        lo = ks[i - 1] if i > 0 else None
        hi = ks[i + 1] if i + 1 < len(ks) else None
        if lo and hi:
            dens = (lad[lo] - lad[hi]) / (hi - lo)       # probability per $ around 3.30
            print(f"   density around 3.30 ~ {dens:.2f} per $ -> mass of one $0.001 cell ~ {100*dens*0.001:.2f}c; "
                  f"cell mass is the expected loss per contract of the 'lock' if the price ends exactly on the strike and never printed lower")
