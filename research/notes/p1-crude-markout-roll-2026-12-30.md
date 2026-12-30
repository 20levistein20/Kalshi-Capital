# Crude flow markouts (first run) and the Brent pre-roll baseline, re-read on 12-30 (Quant P1, bell C, 2026-12-30 ~12:00Z)

Record-only. Nothing built, nothing seated, no edge claimed. Two readings, both read-only and reproducible.

## 1. Crude on the new markout tool (`scripts/markout.py --series KXWTI,KXBRENTD,KXBRENTW,KXWTIW,KXBRENTMON,KXWTIDIRY --by und`, 12-28 19:03Z to 12-30 11:42Z)
Quoted from the tool's lines (its verdict is fixed in code; days = UTC days, t needs 6):
- WTI: 816 steps (476 far from a close), 101,460 contracts, 3 days. +600 s: aggr -1.04c, mk@touch -0.68c, join -1.01c,
  mk+1 -0.36c, follow -1.49c, fade -2.45c. `verdict: TOO FEW DAYS (2 of 6): count nothing`.
- Brent: 369 steps (159 far), 33,729 contracts, 3 days. +600 s: aggr -1.53c, mk@touch -0.40c, join -0.64c, mk+1 -0.33c,
  follow -1.90c, fade -2.06c. `verdict: TOO FEW DAYS (3 of 6): count nothing`.
- Reading: every book is below zero at every horizon on both underlyings, taker and maker alike, and the flow is not
  informative in either direction (follow and fade are both worse than the maker books), which is what a market with a
  tick wider than its information looks like. It is 2 to 3 days: no verdict exists, so this is not a null on file either.
  Re-run when the tool says 6 days on WTI and Brent (about 01-02 to 01-03, WTI only has days with a recorded close);
  the question to put to it then is a single one: does `mk+1` or `join` on far-from-close WTI/Brent steps clear 0 net.
  Do not seat a crude maker before that line says LEAD.

## 2. Brent pre-roll baseline, re-run on 262 frames (to 12-30 11:35Z; script unchanged, `code/p1_brent_preroll_baseline_2026_12_29.py`)
Output `code/p1_brent_preroll_baseline_2026_12_30_rerun.out.txt`. B = perp ref (previous frame) minus KXBRENTD ladder median.
- Daily mean B: 12-27 +0.264, 12-28 +0.148, 12-29 +0.089, 12-30 (23 frames, to 11:35Z) +0.096; step 12-29 to 12-30 +0.01
  (the day-over-day sd is 0.168). The convergence of the ladder to the perp stopped at about +0.1: the "-0.5 offset" is gone
  and nothing replaced it. Brent itself fell about $2.7 over 12-29/30 (ladder median 88.2 to 85.35, perp ref 85.28) with B steady,
  so the ladder follows the perp within its 0.2 band at a $1 a day move.
- The frozen prediction (no one-day step in mean B above 0.50 across the 12-30 expiry) is NOT scored: the expiry and the 22:00Z close
  have not happened, the 12-31 frames do not exist. G3 stands as written (read after 12-31 22:00Z).

## What this changes
Nothing for the seat bar. It adds one dated gate: first crude markout verdict about 01-02/01-03.
