---
id: SPREADMR-209
title: Disaggregate-vs-aggregate spread - do the 50 state daily-change books (KXAAAGASCD<ST>) imply a national AAA change that the national ladder (KXAAAGASD) has not priced, so that ONE national rung (one fee, bounded, no hedge leg) converges to it at settlement? - REJECTED on the first measurement (state aggregate is 0.35c noisy, biased -0.28c and has a larger error than the ladder on 3 of 4 day-clusters); pre-registered re-test 2027-01-14
family: spreadmr
desk: P4
mandate: P4
author: Researcher (Head of Research, bell B)
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
The national AAA daily change is (a gallon-weighted) sum of 50 state daily changes. Each state has its own five-bucket daily-change book (`KXAAAGASCD<ST>`: <=-1.5c, (-1.5,-0.5], (-0.5,0.5), [0.5,1.5), >=1.5c), quoted by different (thin, one-sided near the close) liquidity than the national ladder. The "spread" is S = (aggregate of state-implied changes) - (national ladder median - last print). It must go to zero by the AAA print, a known date. If the state books carry state-specific information the national quoters lack (Midwest price-cycling restorations such as IN/OH/MI/IL, one regional wholesale move), then S predicts (realised national change - ladder-implied change), and one national rung (KXAAAGASD, fee-free maker / 1.75c taker at p 0.5, loss capped at the premium) is bought or sold in the direction of S. The state books are a SIGNAL only: no state leg is ever traded (they are dust, see Risks), and there is no hedge leg, so the two-leg perp wall (51 bps) does not apply. This is not the state-LEVEL ladder test of `research/notes/p4-state-series-rv-2026-12-21.md` (TX/NJ month-end levels vs the national level) and not the exclusive-set sum test of CROSSTENOR-611; neither used the aggregation identity.

## Mechanism (why the edge would exist and who is on the other side)
Counterparty (hypothesised, NOT observed): the national D-ladder makers (500-3,000 lot clips, 131k contracts of 24 h volume) who price "yesterday's print plus a momentum drift" and have no view of the within-day state mix; the state books are quoted by other, small quoters. Why they would keep paying: the national book is liquid, so nobody trades it off a thin 50-book aggregate. Honest status: the measurement below shows the opposite flow of information (the national ladder is the sharper object), so there is no evidence that anyone is paying.

## Markets and data
- Tickers (verified in `data/snaps`): `KXAAAGASCD<ST>-26DEC20..26DEC24` for 50 states (every event listed from about 13:40Z the day before, 37-38 frames per closed event, 5 events 12-20..12-24); national `KXAAAGASD-26DEC20..24` strike ladder (0.5c spacing); all `fee = ["k", 1.0, 0]` (taker quadratic, maker 0). Fields used: `yb`, `ya`, `strike.floor`, `event`, `ts`.
- Realised national prints: `research/notes/p4-aaa-history-2026-12-24/gas_prints.csv` (12-19 and 12-20 are AAA page figures, not ladder-bracket prints; 12-21..12-23 ladder brackets of 0.5c).
- NOT in the ledger: state-bucket outcomes (`data/meta/settled.json` holds only 55 watched markets, no `KXAAAGASCD`) and any state price history. I tried to read AAA's state table (`https://gasprices.aaa.com/todays-state-averages/`) for a cross-section of realised state changes: the fetch permission was not granted, so the state-level calibration (does a state's implied change predict that state's change?) is UNTESTED.
- Script and output: `research/notes/spreadmr-208-state-vs-national.py`, `.out.txt` (stdlib, read-only, causal: every frame uses only its own quotes and prints dated before the event day; run `python3 -I research/notes/spreadmr-208-state-vs-national.py`).
- Clock: slow (30 min); the signal lives about 15-20 h per event.

## Measurement (as run; every number is a line of the .out.txt)
Per frame: for each state with all five buckets two-sided and bid-ask <= 0.30, mid-normalised bucket probabilities times bucket representative changes (-2.5, -1, 0, +1, +2.5 c), equal-weighted across the states that qualify; national ladder median from two-sided rungs with spread <= 0.05, linear crossing of 0.5, minus the last print.
- Coverage is thin: 93 usable frames; 6-20 qualifying states per frame in the middle of the day and only 1-12 at the last frame before close (4 states at the 12-22 04:57Z frame, 1 at 12-23 04:31Z).
- Tracking: frame-level correlation of state aggregate and ladder delta 0.77 (93 frames, 4 day-clusters, so a descriptive number, not a test).
- Spread S = state aggregate - ladder: mean -0.28c, sd 0.35c (71 frames with >=8 states). The offset comes partly from my bucket representative values and equal weights, so it is not an edge; the sd is the noise floor of the signal.
- Error against the realised national change, per day cluster (frames with >=8 states): 12-20 state 0.36c vs ladder 0.01c (1 frame); 12-21 0.91 vs 0.50 (3 frames); 12-22 1.12 vs 0.64 (26 frames, realised +1.00); 12-23 0.23 vs 0.40 (24 frames, realised +0.50). Day-cluster mean absolute error: state aggregate 0.65c, ladder 0.39c; the ladder is better on 3 of 4 clusters. 4 clusters cannot support an interval; the point is only that there is no sign of an information advantage.

## Expected edge net of fees and spread, and capacity
Fee (engine/fees.py: `ceil(0.07*C*P*(1-P))` in dollars): one national rung at P 0.5, C 100: 0.07*100*0.25 = $1.75, i.e. 1.75c a contract (C 1: 2c; C 10: 1.8c); maker fee 0 on `KXAAAGASD` (flag 0). Half-spread of the daily AAA rung about 0.5c (1c tick). Taker wall about 2.25c a contract.
Conversion: the realised national daily change has sd 1.24c (58 days, `p4-aaa-history-2026-12-24/findings.md`), so an ATM rung moves about 0.4/1.24 = 0.32 of probability per cent of change: the wall needs S to carry at least 2.25/32 = 0.07c of real, unpriced information after the bias is removed. The measured noise of S is 0.35c, 5x that. Breakeven needs a regression slope of realised-minus-ladder on S above roughly 0.07/0.35 -> an R^2 of order 4%, which the 4 clusters cannot confirm or exclude. Gross edge at a slope of 0.3 would be 0.3 * 0.35c * 32%/c = 3.4c a contract, 1.1c net of the wall: positive only if the slope is real and above ~0.2. Capacity: the national D book trades 131k contracts a day, so one subject-day takes a few hundred contracts at the 0.5% market cap.

## Kill condition (pre-declared)
Rejected now on the measurement above. Re-test once, on 2027-01-14: re-run the script after appending the AAA national prints for 12-24..01-13 (connector `get_market` on `KXAAAGASD`, as `p4-aaa-history-2026-12-24/build_series.py` does). Pass only if, on at least 15 day-clusters (a cluster = one event day, frames with >=8 qualifying states), the regression of (realised change - ladder-implied change) on (S minus the mean of S over the PRIOR days only) has slope >= 0.2 with a day-cluster bootstrap 5th percentile > 0, AND the state aggregate's cluster-mean absolute error is below the ladder's. Otherwise closed. If fewer than 15 clusters have >=8 qualifying states (the state books disappear near the close), the idea is closed for coverage, not for edge.

## Risks and failure modes
- LESSONS "adjacent rungs ... quoted by the same liquidity providers": the national and state books may share one quoter (corr 0.77 supports it); then S is only the quoter's own rounding.
- LESSONS "a booked edge several times the usual is a stale input": the state mids on thin books (spreads 6-61c, P4 note) are the stalest inputs in the ledger; a fair price from them is a stale quote.
- LESSONS "judge makers by markout ... independent value": the realised print is the only independent value and the sample is 4 clusters.
- Untested: equal weights (national is gallon-weighted: CA, TX, FL dominate and TX/CA books are among the thinnest), the bucket representative values, the state-level information claim (needs the AAA state table).
- The two earliest events use AAA page figures for the previous print, 12-19/12-20.

## Sources (each opened by the author)
- No external web page was opened: the one fetch tried (AAA state averages) was refused. Everything above is from files in this repo: `data/snaps/2026-12-19..24` (state and national books), `research/notes/p4-aaa-history-2026-12-24/gas_prints.csv` and `findings.md` (prints; sd 1.24c of the daily change), `research/notes/p4-state-series-rv-2026-12-21.md` (state-level ladders are dust: TX month-end vol24 50 vs national 11,313, spreads 6-61c; the state CD bucket rule text and 5-bucket definitions), `engine/fees.py` (fee formula and the maker-0 rule), `research/ideas/CROSSTENOR-611.md` (state CD sets were tested for exclusive-set sums only).

## Review (source check, 2026-12-24, Head of Research bell B)
VERIFIED (null). No external page was opened by the author (the AAA state table was refused PROVENANCE_REQUIRED), so nothing external is claimed. Re-ran `research/notes/spreadmr-208-state-vs-national.py` from the repo root: numbers identical to the saved output (only a Python deprecation warning differs). Corrections: equal state weights and bucket representative values are the author's choices and part of the -0.28c offset is an artefact of them; 4 day-clusters resolve nothing. Status stays rejected; re-test 2027-01-14 with at least 15 day-clusters as pre-registered in the file.


_Renumbered from SPREADMR-208 to SPREADMR-209 on 2026-12-24 after an id collision with bell D's same-day files; the scripts and outputs in research/notes keep the `spreadmr-208` prefix._
