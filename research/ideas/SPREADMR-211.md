---
id: SPREADMR-211
title: Listing-window convergence of the day-ahead AAA ladder (KXAAAGASD / KXDIESELD) to the weekly ladder's term structure - the cost wall is about 5% of the information ceiling, so only forecasting power matters; first replay 3 of 3 sides right (placebo 2 of 3) but post-hoc, 2 day-clusters, UNDERPOWERED - a frozen forward test, NOT a seat
family: spreadmr
desk: P4
mandate: P4
author: Head of Research subagent
status: open
claimed_by: null
created: 2026-12-24
---

## Hypothesis
The day-ahead AAA ladder lists about 13:05-13:20Z the day before (15.8 h before its 04:59Z close) with a wide, seed-sized book whose centre is NOT the best forecast of tomorrow's print; by the 04:59Z close it is sharp to a 0.5c bin (CRACK-208, P4 note 12-23). The weekly ladder of the same fuel (KXAAAGASW / KXDIESELW, a different horizon on the SAME AAA number) already carries a multi-day drift. Define, at the first listing frame, `Wint = S0 + (cW - S0)/n` (S0 = last published print, cW = the next weekly's fitted centre, n = days from S0 to the weekly date) and `gap = Wint - cD` (cD = the day-ahead ladder's fitted centre). **Claim: the print lands on the Wint side of cD more often than not, and by enough to clear one taker fee plus the touch spread.** Trade, if the gap is at least 0.30c: take the two-sided day-ahead rung whose mid is nearest 0.5; YES at the ask if gap > 0, NO at 1 - bid if gap < 0; hold to settlement (one fee, one leg, no hedge, no perp, no exit cost). This is a convergence of one book to a settled number, not an OU spread. It is not 616 (weekly-to-month-end dispersion), not 828 (re-centring of W/M after the print), not 209 (state books) and not 208/837 (closing-ladder sharpness; 837 looked at the 15 h centre error but not at the weekly as a predictor).

## Mechanism (why the edge would exist and who is on the other side)
Counterparty (INFERRED, not observed; the ledger holds no trade-level counterparty identities): whoever posts the opening quotes of a freshly listed day-ahead event. First-frame near-money rungs are 4-20c wide on diesel (median 17.5c in the 14-17 h bucket) and 1c-37c wide on gas, with round sizes (25/25, 50/1,020) and vol24 0-153, i.e. seed quotes, not a market. They are replaced by informed flow during the evening: the day-ahead centre error falls from 0.98c (14-16 h, gas) to 0.73c (10-14 h) to 0.42c (6-10 h) before it is essentially exact at the close. Why they keep paying: a new event has to be quoted from some anchor, the previous bin or a formula, and nobody sells that quote a better anchor because the book is dust; the weekly ladder, which is deep (W-28 gas vol24 about 250k) and already prices the drift, is a better anchor sitting one tab away. **Honest limit:** on gas at 14-16 h the last print alone (|S0 - print| 0.44c) is a better predictor than the ladder (0.98c), so the listing book is noisy as much as it is stale; why the weekly term structure should beat S0 is exactly the thing the forward test decides (the placebo below says S0's sign gets 2 of 3).

## Markets and data
- Series (verified in `data/snaps`, fee flag `['k', 1.0, 0]` on all four): `KXAAAGASD`, `KXDIESELD` (day-ahead, 0.5c strikes, close 04:59Z on the event date), `KXAAAGASW`, `KXDIESELW` (weekly, 2c strikes, next Monday). Connector read `get_market KXAAAGASD-26DEC24-3.3550` (fetched 2026-12-24T02:38:29Z): rules "strictly greater than $3.3550 on Dec 24, 2026 according to AAA", close_time 2026-12-24T04:59:00Z, expected_expiration 2026-12-24T15:00:00Z.
- Fields: `yb, ya, ybs, yas, strike.floor, event, close` of 193 frames 2026-12-19T23:36Z to 12-24T01:57Z; prints `research/notes/p4-aaa-history-2026-12-24/{gas,diesel}_prints.csv` (settled brackets, 0.5c). No config change needed; both series are already recorded.
- Scripts and raw output (stdlib, read-only, `python3 -I -W ignore <script>` from the repo root; outputs saved beside them): `research/notes/spreadmr-211-listing-convergence.{py,out.txt}`, `spreadmr-211-ceiling-by-lead.{py,out.txt}`, `spreadmr-211-rule-replay.{py,out.txt}`, `spreadmr-211-robust-s0.{py,out.txt}`.
- Clock: slow (30 min). The signal is read once, at the first listing frame (13:05-13:20Z), and the position is held to the next day's print, so a 30-min tick is enough; the trade is exposed to the fill-at-tick-start / depth-later problem in LESSONS (quotes are fetched 91-121 s after the tick stamp).

## Measurements (every number is a line of an .out.txt above)
**M1. Where is the information, and where is a quote? (`ceiling-by-lead`, settled D events 12-21..12-23, gas and diesel, 31-32 frames per event).** Perfect-foresight ceiling per frame = best near-money rung (mid 0.10-0.90, two-sided) of `outcome - ask - fee` or `bid - outcome - fee`, fee at C = 25. This is an upper bound for any signal, not an estimate of one.

| lead (h) | gas: median spread / median min-size / ceiling mean | diesel: median spread / min-size / ceiling mean |
|---|---|---|
| 14-17 | 3.5c / 44 / 67.0c | 17.5c / 25 / 54.4c |
| 10-14 | 2.2c / 11 / 73.4c | 6.0c / 1000 / 46.2c |
| 6-10 | 4.8c / 50 / 56.2c | 6.5c / 2 / 39.5c |
| 3-6 | 2.5c / 22 / 34.3c | 3.0c / 10 / 49.7c |
| 1-3 | 1.0c / 47 / 24.1c | 12.0c / 2 / 44.4c |

Reading: cost at the touch on gas at 14-17 h is about half the spread plus the fee = 0.5 x 3.5 + 1.75 = 3.5c against a 67c ceiling, so a signal must capture only about 5% of the ceiling; on diesel at 14-17 h it is 0.5 x 17.5 + 1.75 = 10.5c against 54c (about 19%). **The wall is structurally low; the whole question is forecasting power.** (The ceiling takes the best of 3-5 rungs with hindsight, so it overstates the headroom.)

**M2. Centre error by lead (`listing-convergence`, section A; 3 gas events, diesel 1-2 events per bucket).** Gas mean |centre - print|: 0.98c at 14-16 h (events 0.37 / 2.01 / 0.56), 0.73c at 10-14 h, 0.42c at 6-10 h; |S0 - print| 0.44 / 0.73 / 0.83c. Diesel: 0.43c (one event) / 0.60c; |S0 - print| 1.50 / 1.21c.

**M3. The pre-declared signal at the first usable frame (lead at least 12 h, `listing-convergence` section B; the rule, threshold 0.30c, was fixed in `rule-replay.py` BEFORE it ran, but AFTER I had seen the section-B gaps, so it is post-hoc).** Usable = a daily fit (3 tight two-sided rungs) and a next-weekly fit exist at the listing frame: 4 of the 6 fuel-events (12-21 has no weekly listed yet: W-28 first appears 12-21 15:37Z; selection is on data availability, not on outcome).

| event | S0 | cD | Wint | gap | print | print - cD | rule | net per contract |
|---|---|---|---|---|---|---|---|---|
| gas 12-22 | 334.25 | 333.68 | 334.08 | +0.40 | 335.25 | +1.57 | YES 3.335 at 0.61 (size 50) | +37.3c |
| gas 12-23 | 335.25 | 336.27 | 335.60 | -0.67 | 335.75 | -0.52 | NO 3.365 at 0.62 (size 1,020) | +36.3c |
| diesel 12-22 | 502.25 | 500.66 | 500.58 | -0.08 | 501.75 | +1.09 | does not fire | - |
| diesel 12-23 | 501.75 | 500.68 | 500.26 | -0.42 | 500.25 | -0.43 | NO 5.005 at 0.46 (size 25, spread 19c) | +52.2c |

3 fired trades, 3 sides correct, mean net +42.0c per contract after fee. Controls on the same rungs and costs: sign from the last print (S0 - cD) hits 2 of 3 with mean -0.3c; the opposite of the rule 0 of 3, -53.3c. Chance of 3 of 3 under a fair coin: 1/8. **Independent episodes: 2 day-clusters (12-22, 12-23; gas and diesel on 12-23 share a day), 3 trades.**
Robustness (`robust-s0`): if the d-1 print were NOT public at the 13:05Z frame (I did not verify AAA's publication time; the 09:30Z cut-off comes from a P4 note) and S0 were the d-2 print, the gap keeps its sign on both gas trades and flips on diesel 12-23 (+0.22c, wrong side): 2 of 3 survive.

**Verdict on the first measurement: UNDERPOWERED, not passed and not failed.** Two day-clusters cannot support an interval. A booked +42c per contract is 10x the desk's usual 3-5c edge, which is exactly the "stale input or model error" flag in LESSONS, so no size follows from it.

## Expected edge net of fees and spread, and capacity
Fee: taker `ceil(0.07*C*P*(1-P))` (engine/fees.py), C = 25 at P 0.5 = ceil(0.4375) = $0.44 = 1.76c a contract (C = 100: 1.75c); the series flag `['k', 1.0, 0]` means a post-only quote pays 0. Cost at the touch = fee + half-spread: 3.5c (gas, 14-17 h median) to 10.5c (diesel). Break-even sign accuracy at a 0.50 rung = 0.50 + cost = 53.5% (gas) to 60.5% (diesel at its listing spread). The replay's per-trade net is about +36c to +52c only because all three sides were right; the standard deviation of one rung trade is about 50c, so a +3c mean can never be confirmed by P&L inside weeks. **The test is the sign accuracy**, and it can only detect a large effect (60-65% or more). Capacity: displayed touch size 25-1,020 contracts at the three trades (about $12-$600 at risk each), about one fired trade a day across both fuels (3 fired in 4 usable of 6 fuel-events): dust-to-small, **not a P&L driver**, a signal-validity measurement that could later steer P4/P8 maker quotes on a zero-maker-fee series.

## Kill condition (pre-declared; frozen now, the 12-21..12-23 replays are in-sample and do not count)
Sample: every `KXAAAGASD` and `KXDIESELD` event listed from 2026-12-24 13:00Z (D-25) onward; rule frozen as in `spreadmr-211-rule-replay.py` (first frame with lead at least 12 h and a daily and a next-weekly fit; fire if |gap| at least 0.30c; nearest-mid two-sided rung; taker at the touch, C = 25; S0 = last print dated before the event date; month parsing fixed in the scripts so January events work; prints appended from the connector's finalized `result` as `build_series.py` does).
- **Evaluate at the 20th fired trade or 2027-01-31, whichever is first.**
- **KILL** if sign accuracy is at most 12 of 20 (60%), or mean net per contract (fee and touch spread included) is below +3c, or the weekly-sign rule does not beat the last-print placebo by at least 2 hits on the same trades.
- **PASS (to a paper probe only, size capped at the displayed touch and 0.5% of pod capital)** if at least 15 of 20 sides are right (one-sided binomial p 0.021 against 0.5), mean net is at least +3c, the day-cluster bootstrap 5th percentile of the mean is above 0, and the placebo test above holds. A pass is still 12-16 day-clusters.
- **Closed for coverage** if fewer than 12 trades have fired by 2027-01-31 (the listing book is too often empty or too wide to fit).
- Earliest decision date: about 2027-01-13 if the fire rate holds at one a day; re-test no earlier than that.

## Risks and failure modes
- **Post-hoc:** I looked at the section-B gaps before freezing the 0.30c threshold; 3 of 3 is p = 0.125 by chance and is not evidence. The forward sample is the only test.
- **Publication-time look-ahead risk:** S0 assumes the d-1 print is public at 13:05Z; one note says AAA publishes about 07:30-09:30Z, the contract's expected expiration is 15:00Z, and I did not open AAA to check (fetch refused). The d-2 robustness above loses one of three signs.
- **Executability:** first-frame quotes are seed-sized (25-50 lots on diesel) and up to 19c wide; the diesel winner was 25 lots at 0.46 into a 19c book. LESSONS: fills are stamped at tick start while depth is fetched 91-121 s later; the depth ask was worse than the summary ask on 36% of quotes near close; a 30-min tick may miss the window in which the seed quote exists.
- **Booked edge several times the usual (+42c vs 3-5c)** is the LESSONS stale-input flag; expect it to shrink to the cost wall.
- **Adverse selection:** the seed quote may be pulled the moment informed flow arrives; MAKER-806/810 found post-only markouts on AAA D/W negative on tiny samples. The taker version avoids that but pays the wide spread.
- **Same-number overlap:** gas and diesel share days, so trades are not independent; the evaluation counts day-clusters in the bootstrap.
- **Repeats checked:** CRACK-208 / 837 (closing sharpness: not contradicted; this idea trades the hours before it), 828 (post-print re-centring: null, a different window), 616 (weekly-to-month-end), 209 (state books), PASSTHROUGH-405/406 (pass-through rules: none is used here; only the weekly's drift is read off the ladder). No wholesale input enters, so this is a cross-horizon ladder idea, not pass-through.

## Sources (each opened by the author)
- Kalshi public connector `get_market KXAAAGASD-26DEC24-3.3550`, fetched_at 2026-12-24T02:38:29Z: rules text "strictly greater than $3.3550 on Dec 24, 2026 according to AAA", close_time 2026-12-24T04:59:00Z, expected_expiration_time 2026-12-24T15:00:00Z, YES bid/ask 0.11/0.12 with sizes 2,057 / 607.54, volume_24h 64,615.
- Repo files read: `FUND.md` section 1, `roles/_COMMON.md`, `roles/RESEARCH.md`, `research/IDEA_TEMPLATE.md`, `LESSONS.md` (batches 1-3), `pods/P4/NOTES.md`, `engine/fees.py` (taker `round_up_to_cent(0.07*C*P*(1-P))`, maker only where the market flag's third element is 1), `data/snaps/2026-12-19..24` (193 frames; D/W fee flag `['k', 1.0, 0]`), `research/notes/p4-aaa-history-2026-12-24/{gas,diesel}_prints.csv`, ideas SPREADMR-209, CROSSTENOR-616, PASSTHROUGH-406, BARRIER-503 and `research/notes/overreact-837-aaa-d-priced.py`.
- NOT opened (blocked, PROVENANCE_REQUIRED): `https://kalshi.com/docs/kalshi-fee-schedule.pdf` and `https://gasprices.aaa.com/`. No external web page was opened; the fee formula is taken from `engine/fees.py` and the series flag, and AAA's publication time is unverified.

## Review (source check, 2026-12-24, Head of Research bell B)
VERIFIED WITH CORRECTIONS. No external page was opened by the author (fee PDF and AAA blocked); the fee formula and series flags come from `engine/fees.py` and the repo. Re-read `research/notes/spreadmr-211-rule-replay.out.txt`: 3 fired trades, 2 day clusters, 3/3 sides right, +42.0c mean net, last-print placebo 2/3 at -0.3c, opposite -53.3c; chance of 3/3 on a coin 1/8. The rule was fixed after the gaps were seen, so this is post-hoc and UNDERPOWERED, not evidence. Keep `status: open` strictly as a frozen forward measurement (20 fired trades or 2027-01-31); not a seat, no capital. Unverified: when AAA publishes the d-1 print (if after the 13:05Z listing the diesel 12-23 sign flips).
