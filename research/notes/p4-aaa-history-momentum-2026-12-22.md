# P4: 51 days of AAA gas and diesel daily prints, and what they say about drift persistence (Quant P4, 2026-12-22, measurement, NO EDGE claimed)

**What was built.** The previously "untestable" AAA history is now 51 continuous days (2026-11-01 to 12-21) for BOTH gasoline and
diesel, read by exact ticker from the connector's finalized `result` (public `get_market` only). Every date resolves to a 0.5c
bracket (gas) or 0.5c bracket (diesel); monotone in strike on all 102 dates; the diesel convention (YES iff print > strike) was
checked on 12-21 against the ledger (5.020 yes / 5.025 no vs print 5.0225); the gas fixture agrees with the new rungs at the
seam (11-20 bracket (3.685, 3.69]). Files: `research/notes/p4-aaa-history-2026-12-22/` (gas_prints.csv, diesel_prints.csv, raw
probe logs, READMEs). Subagent reports were checked: the series files exist, the seam and convention checks above were
re-read from their output, and the statistics below were recomputed by me from the two CSVs (script: `research/notes/p4-aaa-history-2026-12-22/momentum_stats.py`, midpoints, first differences in cents).

**Facts (from the CSVs).**
| | days | mean daily change | sd | up-days (>+0.25c) | down-days (<-0.25c) | lag-1 autocorr of changes | next-7d change given trailing-5d mean (slope) | mean / sd of 7d change |
|---|---|---|---|---|---|---|---|---|
| gas | 51 | -1.66c | 1.21c | 3 | 43 | +0.53 | 0.76 | -10.9c / 5.8c |
| diesel | 51 | -2.56c | 1.10c | 0 | 49 | -0.12 | 0.08 | -18.9c / 2.2c |
- Gas fell 4.1725 -> 3.3425 (-83c), diesel 6.3025 -> 5.0225 (-128c). AAA posts every calendar day including Thanksgiving and
  weekends: no missing-print case in 51 days. Largest one-day moves: gas -3.5c, diesel -7.0c (12-18 -> 12-19, rung-bounded).
- Gas slowed from about -3c/day (November) to about -1c/day (December) and has a few genuine reversals (12-02, 12-04 +0.5/+1.0c,
  12-09 +0.5c). Diesel never rose.
- AAA's own day-to-day change is persistent for gas (lag-1 0.53): a fall tends to be followed by another fall of similar size.

**What this does and does not say.**
1. It supports the premise of PASSTHROUGH-405 (the retail print is a slow, persistent slew, not a random walk) and it
   re-states its weakness: the sample is ONE regime (a 50-day wholesale downtrend). Three up-days in gas, zero in diesel: the
   "rockets" side of rockets-and-feathers is still untested; this history cannot test it. Do not read the lag-1 autocorrelation as a
   forecastable edge: in a monotone downtrend any trend rule beats the random walk, and a 7-day horizon has about 7 independent
   non-overlapping windows here, not 44.
2. The ladders already price some persistence on the way down for diesel. W-28 diesel 0.5 crossing 4.892 (12-21 20:44Z, pods/P4/desk)
   against the 12-21 print 5.0225 is -13c over 7 days; the realised 7-day pace has been -19c with sd 2c (trailing 7d now -22c). The
   gap of about 6c at one standard deviation of the 7-day change (2.2c) is the one structured disagreement this data raises. It is
   NOT an edge claim: diesel's wholesale has been falling for the whole window, the crossing is a single read taken 12 h ago,
   the ladder may know the ULSD move after 12-21, and the diesel bot P4-05 already encodes the pass-through. **Pre-registered check
   (no size, no trade): the 12-28 diesel print. If it is at or below 4.90 the ladder's -13c was too small and the persistence
   reading is supported once; above 4.95 it is falsified once. One Monday, one cluster: it can never be significant.**
3. For gas the W-28 crossing 3.363-3.371 is ABOVE the 12-21 print (3.3425), i.e. the market already prices a turn up: against a
   sample whose 7-day mean is -10.9c this is the opposite disagreement, and it is exactly PASSTHROUGH-405's test (S 3.423 vs ladder
   3.363 vs persistence-extrapolation about 3.295). Three-way scoring on 12-28 is therefore informative for the first time: add the
   "trailing-7d-slope persistence" rule P (3.3425 + 0.65 x (-7.25c) = about 3.295) to the set scored at 12-28 along with S, E, R, L.
   Do not trade on P: it is trend-following at a regime end and has no named counterparty.
4. Daily-ladder sd: the 7-day change sd is 5.8c (gas) in this sample against 3.5c assumed in PASSTHROUGH-405's rung arithmetic: its
   probabilities for W-28 rungs are over-confident by that factor if the regime persists. That makes S's "+57c per contract" case
   less certain, not more.

**Verdict: nothing to build.** The history is the deliverable: the next researcher can calibrate daily vol and test persistence on
51 days instead of 11 and extend further back for free (ladders exist at least to 10-31 for gas, 11-01 for diesel; nothing before
11-01 was resolved to 0.5c). Counterparty: none found; no look-ahead (every print is a settled result).

**Next.** (a) After the 12-22 / 12-23 prints, re-run the table with 53 days. (b) Pull gas 10-01..10-31 (the gas agent saw 10-31 (4.18, 4.19]
and an unbounded 10-30 only; ladders for earlier dates may sit outside the probed strikes) to get a second regime (October's level
was 4.2+). (c) Extend with the first Wednesday-EIA week to separate the weekly step in wholesale from retail adjustment.
