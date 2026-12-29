# P7: where the desk's flow is (Hormuz, not copper) and the first measurement of the Hormuz weekly ladder (Quant P7, 2026-12-29)

Paper only. Measurement, no bot, no seat, no account tool. Scripts and outputs beside this note:
`code/p7_mandate_flow_census.py` / `.out.txt` and `code/p7_hormuz_weekly_implied.py` / `.out.txt` (both run `python3 -I`, read only `engine.panel` and `data/meta/settle_values.json`; ledger as of 2026-12-29 19:49Z).

## 1. Census: contracts traded 12-19 to 12-29 (9.8 days, sum of positive `vol` steps between recorded 30-minute frames)
Steps between frames are a floor on flow (several trades in an interval count once as a volume step, not a miss). Whole mandate, recorded series only:

| series | contracts | events | two-sided share of rung-frames | median spread |
|---|---|---|---|---|
| KXHORMUZWEEKLY | 750,341 | 3 | 0.90 | 2c |
| KXHORMUZNORM | 498,056 | 1 | 0.99 | 1c |
| KXHORMUZMAX | 206,367 | 3 | 0.98 | 1c |
| KXHORMUZPEAK | 186,392 | 3 | 0.94 | 2c |
| KXCOPPERD | 71,600 | 7 | 0.76 | 3c |
| KXMARCELLUSGAS | 59,057 | 1 | 1.00 | 1c |
| KXEIACRUDEW | 12,970 | 2 | 0.99 | 6c |
| KXCOPPERW | 7,454 | 2 | 0.94 | 3c |
| every other P7 series (rigs, SPR, power, ND oil, barrels, copper monthly/HIGHM/LOWM) | each under 7,000 | | | |

**The four Hormuz series above trade 1.64 M contracts against 0.08 M in all copper (KXCOPPERD+W+MON), and their books are 1-2c wide.** P7's dozen copper nulls sit in the series with about 5% of the desk's flow. Only KXHORMUZWEEKLY, KXHORMUZPEAK and KXMAXSHIPSHORMUZ are in `series_by_pod.P7`; NORM, MAX, AVG, ZERO and GASCOMBO are recorded but sit outside every pod's list (to check with the CIO before any seat; LESSONS P6-05). Hormuz is not a new area for the fund: MAKER-809 (P7/P8) measured a post-only maker there at -1.38c at the next-frame mid, and P8 measured weekly/peak implication bounds. This note adds what neither did: a read of whether the ladder's centre is right.

## 2. The weekly ladder's implied mean against the settled print (script 2; two settled events, so a measurement, not evidence)
Implied mean = sum over K of the rung mids P(X > K), interpolated between quoted rungs; each frame uses only its own quotes.

| event (print) | 168 h | 120 h | 72 h | 48 h | 24 h | 12 h | 6 h | 3 h | 1 h |
|---|---|---|---|---|---|---|---|---|---|
| 26DEC20 (26) | n/a | n/a | n/a | 27.79 | 25.98 | 25.96 | 25.89 | 24.22 | 26.39 |
| 26DEC27 (17) | 20.95 | 18.31 | 17.96 | 18.45 | 17.76 | 17.52 | 18.23 | 17.93 | 18.60 |

From 48 h out (26DEC20) and 120 h out (26DEC27) the ladder's centre is within 1.8 calls of the print in all 15 readings and within 1.0 in 8. Its centre is **not** wrong by a margin that a taker could harvest after the fee and a 1-2c spread: on 26DEC27 it sat 0.5-1.6 above the print at every horizon from 120 h in (one event, one sign: the same event, not seven bets), on 26DEC20 it was within 0.4 at 24, 12, 6 and 1 h (the 3 h frame was 1.8 low). The 168 h readings (+3.95 on 26DEC27) are the only place the centre was loose, before the week's first days were known. n_eff = 2 events; the sign of the 26DEC27 bias would need roughly ten more weeks to read.

## 3. Frozen forecast (written before the print; nothing here is a trade)
Live event KXHORMUZWEEKLY-27JAN03 (week Dec 28 to Jan 3, close 2027-01-05 15:00Z), frame 2026-12-29 19:13:35Z, 163.8 h before close, 18 rungs: implied mean **17.89** (rungs 14). Mids: P(>10) .975, P(>12) .92, P(>13) .855, P(>14) .755, P(>15) .565, P(>17) .44, P(>18) .355, P(>20) .255, P(>22) .145, P(>25) .085, P(>27) .035. Depth at the touch is 2k-26k lots on the near-money rungs. **Pre-registered**: score the implied mean at 24 h and 6 h before close against the print. If |error| <= 1.5 at both, the ladder's centre was within 1.5 calls from 24 h in three of three weeks and no model bot is worth building without an outside count series (PortWatch pages are blocked in this sandbox: a model needs the days already elapsed, which only a human or Engineering can supply). If |error| >= 3 at 24 h, the ladder was loose and the days-elapsed model is the first thing to build. Score with `p7_hormuz_weekly_implied.py` after the print (settle expected 2027-01-05 15:00Z).

## 4. What follows for the desk
- No bot. The only P7 series with real flow already has a measured negative maker (MAKER-809) and a centre that was right to within about one call in two weeks. A model is only possible with the elapsed daily counts; `ops/requests/` would need Engineering to record the PortWatch daily series. I did not file it: PortWatch was reported blocked from Actions by P8 on 12-24 and nothing here shows otherwise.
- Copper, rigs, SPR, EIA and power have 0.1-5% of the desk's flow; their dated tests remain the 12-30, 12-31 and 01-01 items in `p7-scorekit-2026-12-29.md`.
- Not done: weekly NORM/MAX flow tests (outside the P7 universe list), the 15-minute-step flow markout on Hormuz (the book-before-trade rows exist only from 12-29 19:00Z, one hour of data; 7 rows on Hormuz so far).
