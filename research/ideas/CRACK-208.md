---
id: CRACK-208
title: Does the one-day diesel pass-through / persistence forecast beat the CLOSING KXDIESELD ladder? - REJECTED, the ladder is already on the print (0.875 mean probability on the realised half-cent bin, 20 event-days; the best persistence rule hits that bin on 2 of 20), so the 1-day horizon holds no pass-through edge; only the 6-day W/M horizon is left and it cannot be tested yet
family: crack
desk: P4
mandate: P4
author: "Head of Research subagent"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
The diesel retail print is a slow, persistent slew toward wholesale (51 days, 0 up-days, mean -2.52c/day, sd 1.14c; ULSD perp 3.374 vs AAA diesel 5.0175 = a retail margin of about 1.64 against the 1.29-1.43 long-run range in `p4-passthrough-calibration-2026-12-21.md`). I looked for a mechanism of the form "the day-ahead ladder (KXDIESELD, 0.5c strikes, the most liquid diesel book) is anchored on the last print, so a known drift is stale-priced". Pre-declared test (script header, written before the benchmark was computed): on event-days where the ladder's CLOSING prices are known, compare the probability the ladder put on the half-cent bin that happened with the hit rate of a persistence rule (previous print + mean of the previous 5 changes) and of a random walk; **kill** if mean ladder mass >= 0.80 and the best rule hits the bin <= 40% of days.

**Result: killed.** On 20 event-days (2026-12-01..12-22; 12-02 and 12-18 unusable, see below) the closing ladder put a mean **0.875** (median 0.94, minimum 0.63, 13 days >= 0.90) on the 0.5c bin in which AAA's print landed. The persistence rule hit that bin on **2 of 20** days (RMSE 1.38c, unbiased), the random walk on 0 of 20 (RMSE 3.23c, bias +2.98c), the half-slope rule on 1 of 20. The newest datum is the clearest: 12-22 persistence says 4.9895 (-3.3c), the print is in (5.015, 5.020] (-0.5c, the first slowdown in 51 days), and the ladder's closing centre was 5.0151 with 0.68 on the right bin. A forecaster that is right to half a cent on 87% of days leaves no room for a one-day model.

## Mechanism (why the edge would exist, and who is on the other side)
What I hoped for: slow makers who quote "last print + small drift". What I found instead is the reverse: the closing book is informed, so the counterparty to a model-based taker is someone who knows the print hours before AAA publishes it (about 08:00-08:45Z, per OVERREACT-828). Where that knowledge comes from is not visible in anything I can read (the ladder centre moved +1.9c from listing to close on gas D-22 with wholesale flat, OVERREACT-826). A mechanism-free consequence: any resting maker quote on the near rungs of D diesel/gas in the evening is adverse-selected (consistent with MAKER-803/806), and any taker without the same information is on the wrong side. This idea names no counterparty that pays, which is why it is rejected.

## Markets and data
- Kalshi: `KXDIESELD-26DEC01..26DEC22`, the two rungs bracketing each settled print, `last_price_dollars` read with public `get_market` on 2026-12-22 13:54-13:57Z (fixture `research/notes/crack-208-closing-ladder.json`, header explains the fields). Prints: `research/notes/p4-aaa-history-2026-12-22/diesel_prints.csv` (51 days, each a 0.5c bracket) plus 12-22 read directly (5.015 yes, 5.020 no, status determined 13:35Z). Perp: `data/cache/perp_candles.json` (KXDIESELFUTURE, KXRBOBFUTURE).
- Caveats: `last_price` has no timestamp (the 12-21 5.020 rung was 0.85/0.90 at 04:54Z and 0.66 finalised; the gas 3.34 rung 0.07/0.08 and 0.20), so the "mass" is the difference of two last trades that may be minutes apart: approximate, not a mid. Both rungs are chosen by the outcome (they bracket the print), so this measures sharpness, not calibration; calibration needs days when the print landed OUTSIDE the ladder's body, and there were none in 20 (that is itself the evidence: 0 misses in 20, 95% upper bound on the miss rate about 14%, Clopper-Pearson, not computed in the script). 12-18 excluded (zero volume on both rungs, a flat print equal to 12-17); 12-02 excluded (one read hit HTTP 429 and was not retried).
- Side finding: `gas_prints.csv` rows are not in date order (12-21 sits before 12-19, 12-20) and mix precisions (12-10..12-18 from a fixture at 1-2c width, 12-19/12-20 AAA page figures at 4 decimals); the gas series is therefore NOT a clean 0.5c series, only diesel is. I first read this as a transposition; it is not (the connector confirms 12-19 > 3.345 yes, 12-20 > 3.345 no).
- Clock: slow (30 min); every number is a daily print or a closing price.

## Expected edge net of fees and spread, and capacity
None for a model. Fee arithmetic (taker `ceil(0.07*C*P*(1-P))`, D/W diesel maker fee 0): P 0.50 -> 1.75c per contract, 0.78 -> 1.21c, 0.90 -> 0.63c, 0.97 -> 0.21c (C = 100). Even a perfect-foresight buyer of the realised bin's lower rung at the mean closing price 0.915 earns at most 8.5c gross, 7.9c net: that is the information rent the informed side collects, not something a pass-through model can reach (its bin hit rate is 10%). Per-day arithmetic for a model trade: persistence says 4.9895 on 12-22, the ladder 5.0151; the 12-22 NO on `> 5.015` priced about 0.27 would have lost (print 5.0175 > 5.015). Capacity is moot.

**Clusters: 20 event-days (one cluster = one day), serially dependent in a trend, so the effective count is below 20.** That is enough for the sharpness claim (0 misses of 20), and not enough for any claim of edge or of calibration of a W/M ladder: the six-day horizon has no history at all (finalised W markets give only the closing price one day before the print).

## Kill condition (pre-declared)
Triggered on 2026-12-22 (mass 0.875 >= 0.80, hit 0.10 <= 0.40), status rejected. Reopen only if (a) someone documents a public pre-publication source for the AAA print that a 30-minute bot can read before 04:59Z (then it is a latency/information idea, not pass-through), or (b) the W horizon becomes testable: score the diesel W ladder's centre from the last frame at least 6 days before each Monday print against the persistence rule and gap-closing rule on at least 8 Mondays (12-28 is the first; 8 Mondays end 2027-02-15), kill if the ladder's mean absolute centre error is not above the rule's by 1c.

## Risks and failure modes
- LESSONS "when model and market disagree the model came to the market": this is that, measured at 20 clusters.
- One regime (a 50-day wholesale downtrend with zero up-days): sharpness could be lower in a reversal, but the 12-22 slowdown day (a regime hint) was still priced right.
- The bin mass uses last trades from two rungs, a selection by outcome, and no timestamps; a full-ladder closing snapshot (the recorder has 3 days) would be the stronger measure.
- Back-of-envelope, NOT in the script and not a claim: with a margin of 1.64 and the P4-calibrated diesel down-speed (0.064/day, long-run margin about 1.43) the gap-closing rule gives roughly -8c over 7 days against the W-28 ladder's -13c (4.892 at 12-21 20:44Z), i.e. the market is more bearish than that rule; the margin is the unidentified input (PASSTHROUGH-406). Also from `data/cache/perp_candles.json`: the ULSD perp bottomed at 3.1445 (12-15 22Z) and was 3.374 at 12-22 00Z (+23c), which is the likely reason the print slowed to -0.5c; whether the W ladder (-13c quoted 12-21 20:44Z) has absorbed that was not checked. Nothing here supports a weekly trade.

## Gap list (what this family still cannot test)
1. Where the market gets the next-day print before 04:59Z (the one fact that would turn this into an edge or a warning); AAA's pages were not openable by me and the repo has no intraday AAA series.
2. Weekly and monthly ladder calibration (W, M, MINM/MAXM, MINY/MAXY): no price history exists; only forward Mondays, at best 4 clusters by 2027-01-18.
3. Retail margin over wholesale (diesel 1.64, gas 0.86 vs the RBOB perp) is the only free variable in every pass-through rule and is not identified from 2026 data.
4. State `KXAAAGASCD<ST>` books: no history, vol24 about 54; only a clock (OVERREACT-828).
5. No Kalshi event contract exists on a wholesale product crack, so the crack family has no event-contract leg except retail pass-through (CRACK-206) and the perp spreads that the cost wall kills (CRACK-204, 205, 207).

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public connector `get_market`, 2026-12-22 13:54-13:57Z: 41 reads of `KXDIESELD-26DEC01..26DEC22` rungs (e.g. `KXDIESELD-26DEC21-T5.020` last 0.66 result yes, `KXDIESELD-26DEC22-T5.015` last 0.73 result yes status determined, `-T5.020` last 0.05 result no) and `KXAAAGASD-26DEC19/20/21/22-*` (confirms gas bracket order). Two reads returned HTTP 429.
- Repo (read only): `research/notes/p4-aaa-history-2026-12-22/diesel_prints.csv`, `diesel_README.md`; `data/snaps/2026-12-21/0454.json.gz` (04:54Z book, last price comparison); `data/cache/perp_candles.json`; `research/notes/p4-passthrough-calibration-2026-12-21.md` (margin ranges, speeds); `research/ideas/OVERREACT-826.md`, `OVERREACT-828.md`, `PASSTHROUGH-406.md`, `MAKER-806.md`. No external web page was opened.
