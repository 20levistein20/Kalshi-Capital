# P2: maker markout on REAL energy-perp prints (2026-12-29, Quant P2, bell C)

**Verdict: measured null, no bot, nothing seated.** Pre-registration (written before any number):
`p2-maker-markout-real-prints-2026-12-29.prereg.txt`. Script/output: `code/p2_maker_markout_real_prints_2026_12_29.py` / `.out.txt`.
This is the test the 12-25 maker wall (p2-maker-wall) and SPREADMR-223 asked for: recorded prints instead of a proxy.

## Data (state it in any reuse)
78,194 prints on Brent, WTI, RBOB, diesel, HH gas (recorder: first energy print 12-27 23:00Z, last 12-29 13:46Z; 3 UTC days, first and last partial, so
< 8 day clusters: even a pass would be a lead). Quotes: the 2-minute perp tape archive. 43-69% of consecutive tape rows have an identical mid, so
the pre-mid can lag the true mid; 63% of prints sit outside the pre-quote; the 12-27 23:00Z reopen hour carries stale pre-weekend quotes (HH gas
capture +19.7 bp offset by drift -20 bp is that artefact; trimming |capture| > 100 bp moves the primary by 0.2 bp). A print is treated as a fill for a
maker at the touch with NO queue position, so every number is an UPPER bound on what a real resting order gets.

## Result (bp of price; maker fee 5 bp each way; exit assumed as maker at the mid, optimistic)
Primary cell, pooled h = 15 min, round trip: n 77,546, 39 hour clusters, mean **-3.81**, SE 2.07, lo80 **-6.46**; halves +1.13 / -8.74; tickers positive **0 of 5**
(Brent -0.87, WTI -7.48, RBOB -4.13, diesel -2.11, HH gas -10.28). PASS needed lo80 > 0, both halves > 0, >= 3 tickers: FAIL on three of four.
Gross markout before any fee: +4.2 / +6.2 / +6.3 bp at 5 / 15 / 60 min pooled (half-spread capture 4.7, drift +1.5); median quoted spread 2.5-7 bp
(WTI 2.5, diesel 4.1, Brent 4.6, RBOB 5.8, HH gas 7.0). The maker earns about 6 bp gross against a 10 bp round trip. Even holding to h and exiting free (entry fee only)
the pooled mean is only +1.2 bp (Brent +4.1 and diesel +2.9 are the best, WTI and HH gas negative), and the notional-weighted round trip is -6.6 to -10.4 bp (size is on the wrong side: big prints are adverse).
Context cells (15, Bonferroni 15, not claims): every ticker x horizon round-trip mean is negative.

## What it closes and what it does not
- Closes: a passive maker at the touch on these five perps has no edge after the 5 bp fee in the sample; stacking it under a Brent-WTI reversion
  signal (gross 15 bp, p2-spread-wall-archive) adds at most about 2 bp per leg of capture and runs straight into the 20-30 bp spread wall. The 12-26 reopen
  condition "recorded maker prints with markout >= 0" is now MEASURED: gross markout is positive (+6 bp) but net of the 10 bp round trip it is not.
- Does not: say anything about a taker or a pairs signal, about queue position (no data), or about days beyond 12-29. Re-run unchanged when 8 UTC days
  of prints exist (about 2027-01-05); it would need a pooled lo80 > 0, which needs roughly a +10 bp gross improvement, so it will not pass by sample size alone.
- Prereg slip: I wrote the print start as 12-27 09:13Z; that is the fund-wide start (gold prints); energy prints start 23:00Z (the reopen). Nothing else changed.

## Replication and audit
A blind subagent coded the prereg without my script or numbers and matched every cell (primary -3.81 / SE 2.07 / lo80 -6.46, halves +1.13 / -8.74, 0 of 5).
Its robustness checks: trimming |capture| > 100 bp (436 prints) -3.81 -> -4.01; dropping 91 duplicate-print rows -3.80; alternative SE reading lo80 -6.15. Verdict unchanged.
Looks counted: this one spec, no parameter search; extra reads were the notional-weighted mean and the entry-fee-only line, both in the prereg.
