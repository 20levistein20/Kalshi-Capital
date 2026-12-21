---
id: MAKER-806
title: Passive two-sided liquidity provision on the AAA gas and diesel daily/weekly ladders, measured against settlement outcomes (REJECTED: no defensible outcome-based edge, 4 subject-days)
family: maker
desk: P8
mandate: P8
author: "Quant P8"
status: rejected
claimed_by: null
created: 2026-12-21
---

## Hypothesis
P8's mandate names KXAAAGASD/W and KXDIESELD/W as the most liquid books for post-only quoting. P4's economics note (`p4-ladder-maker-economics-2026-12-21.md`) could not test the outcome side because no settlement existed.
Now six ladders have settled. Tested against outcomes: (a) the ladder mid is biased in some class (favourites, longshots, end rungs, an hours-to-close bucket), so a joined bid on the cheap side earns more than the half-spread;
(b) a persistence fair (latest known level plus a random-walk step) is a better value than the mid, so quoting around it would collect the gap; (c) the fee-free maker earns the half-spread net of adverse selection on live rungs.
**Verdict: rejected.** No class shows an edge that survives; the sample is 4 independent subject-days and cannot show one. Nothing here should be seated, and no bot design was written because nothing promising showed.
Full evidence: `research/notes/p8-aaa-ladder-outcomes-2026-12-21.md`; script `research/notes/p8-aaa-ladder-outcomes-2026-12-21.py` (read-only, `python3 -I`), output `.out.txt`, outcomes fixture `.outcomes.json`.

## Mechanism (why the edge would exist and who is on the other side)
The counterparty a fee-free AAA maker needs is a taker who crosses a 2-6c spread on a live rung without knowing the settlement number: a retail or flow taker on a book whose one live rung is re-priced by more than half the spread in most frames (P4).
The ledger does not show that counterparty paying:
- On prints priced 0.05-0.95 (334 prints, 40,527 contracts, floor sample), the **takers** earned **+12.68c per contract gross** against the outcome (the makers lost it): gas 12-21 +16.42c (29,286 contracts), diesel 12-21 +2.16c, diesel 12-20 +8.29c. Takers who bought YES earned +77.6c, takers who bought NO lost 48.5c.
  It is one subject-day's sign (the gas 3.340 rung), not a finding, but it is the opposite of the mechanism.
- Fill-supported maker result: 32 fills, 1,430 contracts, +4.51c per contract gross = net (fee 0), SE 10.15c on 2 subject-days, +14.57c on gas 12-21 and -13.64c on diesel 12-21. 53% of the contracts are on the two gas 3.340 rungs, where the maker bought 463 contracts on YES-bids (+$395.17) and sold 293 on NO-bids (-$238.68): the net is the imbalance of which side was hit, not a spread capture.
- The ladder mid is not stale in the usual way: its drift view was right on diesel (priced a 3.1c fall, realised 3.0-4.0c) and wrong on gas (the daily's last-frame median sat 0.48c under the settled bracket midpoint and the weekly's 0.97c under it; the 12-20 to 12-21 step was within +-0.5c); that is a pass-through question for P4, whose EIA calibration found no skill against a random walk at one day.
- No tail-pricing counterparty either: P4's re-open condition (rungs quoted at a 2c ask settle YES clearly below 1%) is **not met**: 2 of 19 such rungs settled YES (Wilson 95% 2.9-31.4%), both on one subject-day.

## Markets and data
- Series: KXAAAGASD, KXAAAGASW, KXDIESELD, KXDIESELW. Six ladders settled by 12-21 21:20Z: AAAGASD 12-20 and 12-21, AAAGASW 12-21, DIESELD 12-20 and 12-21, DIESELW 12-21 (68 rungs, 4 subject-days: the D and W ladder of one date are one number).
  Settled values: gas 12-20 and 12-21 in (3.340, 3.345], weekly (3.340, 3.350]; diesel 12-20 (5.055, 5.060], 12-21 (5.020, 5.025], weekly (5.020, 5.040].
- Ledger: `data/snaps` (89 frames, 12-19 23:36Z to 12-21 20:44Z; 1,760 quoted rung-frames on the six ladders), `data/episodes` (851 deduplicated prints on them), `data/cache/kalshi_series.json` (fee types), `data/meta/settled.json`.
  **`settled.json` holds only 3 outcomes (diesel 12-21 rungs), no AAA gas rung.** The other 65 results came from the public `get_market` tool (field `result`, `finalized`), one call per rung, transcribed into `p8-aaa-ladder-outcomes-2026-12-21.outcomes.json`; the 3 ledger outcomes are checked against it by the script.
- Live sample: in-band (two-sided, mid 0.05-0.95) = 155 rung-frames on **8 rungs**, 5 ladders, 3 subject-days (gas 12-20 has none). Spread mean 3.26c, median 2.0c; 29.7% of frames at 1c, 45.8% at 3c or wider.
  Volume after an in-band frame: median 218 contracts per 30 minutes, p90 3,293; displayed size on the bid median 93.
- Coverage (as MAKER-804): tape 20,985 contracts against a cumulative-volume change of 159,498 on in-band windows = **13.2%** (gas weekly 4.6%); 56.8% of in-band windows have no recorded print, so every fill count is a floor.
  No ledger fill exists on these series, so the replay (broker rules: other-side taker, print at or through the limit, 50% of the print, queue ahead at level, a fresh quote each frame) is verified by hand on two fills, not against live fills.
- Clock: slow (30 minutes), as the replay; the fast cadence is not measurable.

## Expected edge net of fees and spread, and capacity
**Fees.** All four series are fee type `quadratic`, multiplier 1.0 (`data/cache/kalshi_series.json`; all 1,760 rung-frames carry `['k', 1.0, 0]`): **maker fee 0**; only `quadratic_with_maker_fees` (KXAAAGASM) charges makers. Taker `ceil(0.07 C p (1-p))`: 100 lots at 0.50 = $1.75; a taker exit costs +0.89c per contract on the replayed fills plus the spread.
Sensitivity only: a KXAAAGASM-style maker fee would be $3.27 on those fills (0.23c per contract).

**Ladder mid against outcome.** Favourites: all 31 rungs ever priced 0.90 or more settled YES (735 frames, Wilson lower bound 0.89); 30 of 30 at 0.98 or more. Longshots: 35 of 37 rungs priced 0.10 or less settled NO; the two YES are the gas 3.340 rung on the daily and the weekly.
Brier on in-band frames 0.274 (0.049 without that rung); all quoted frames 0.0397 (0.0030 without it).

**Persistence** (previous ladder's decided rungs as the level, uniform in the bracket, plus a normal step): in-band Brier gas 0.006-0.227 over a step s.d. of 0.1-5c against the ladder's 0.539; diesel 0.117-0.144 against 0.054. Opposite signs on two subject-days; no verdict.

**Joined bids held to settlement, quote-level:** YES-bid +36.22c, NO-bid -32.96c, half-spread +1.63c (the sides average to the half-spread by identity). By subject-day gas 12-21 +69.77c / -67.50c; diesel 12-21 +8.67c / -4.45c; diesel 12-20 +7.71c / -5.29c.
Without the gas 3.340 rung +8.40c / -4.55c (favourites that happened to win).
Arithmetic for the spread cap: 1.63c half-spread x 159,498 contracts traded in the in-band windows = $2,600 over the 3 live subject-days if one maker had captured the half-spread on all of it with no adverse selection and no queue; the replay supports $64.48 gross on 1,430 contracts (13.2% coverage). This is a ceiling, not an estimate.

**Class tests** (cluster bootstrap by subject-day, G at most 3, and by ladder, G at most 5): 16 one-sided cells exceed 2 SE; **0 are confirmed** by the calibration z (one outcome per subject-day and strike); every flag is the 3.340 rung or 2-3 favourites that won (bootstrap SE collapses when resampled outcomes are all YES).
Fill-supported classes have fills on at most 2 subject-days, so no SE is defined.

**Capacity:** a fee-free maker's ceiling is the spread on the live rung; in-band windows carried 159,498 contracts over 3 subject-days (23.5% of all contracts traded on these ladders; the rest trades at 1-2c from 0 or 1).

## Kill condition (pre-declared)
Status is rejected, so this is the re-open test, not a seating test. Re-open only when **all** hold:
1. At least **30 settled subject-days** on these series with the ladders' outcomes pulled and the fixture extended (4 today; 26 more is 13 days at 2 per day, earliest 2027-01-03, if the fixture is extended daily; the sample must include days on which AAA or diesel moves by 1c or more).
2. At least **200 live maker fills** on `ctx.trades` (P4's re-open number), on at least **1,500 contracts with no rung over 40% of them** (MAKER-804's), with the bot calling `ctx.watch` on its live rungs and logging funnel counters each tick (LESSONS, P4-01, P4-04).
3. A bid-marked +1-step markout of at least **+0.5c per contract** with a 95% CI above zero, against an independent value (not the mid it quotes around), and settled maker P&L not negative.
4. No single subject-day over half of net P&L, and the gas 3.340-style miss (a day on which the ladder's drift view is wrong by 0.5c or more) shown to cost less than the spread earned on the other days.
If someone seats it anyway: kill after 50 settled fills or 10 subject-days, whichever is first, if net P&L per filled contract is negative or the bid-marked markout is below 0.

## Risks and failure modes
- Evidence limits: 4 subject-days (one adjacent day pair per fuel); 8 live rungs; the one miss (the gas 12-21 3.340 rung, daily and weekly) is 61 of 155 in-band frames (39%) and gas 12-21 as a whole 45%; tape coverage 13.2%; the fill replay is unvalidated against live fills and restarts the queue each frame; step-size estimates for persistence are in-sample.
- Outcome evidence cannot do the job: resolving a true +1.0c per contract at 2 SE needs about 6,900 independent rung-days (s.d. 41c), at most 2 per calendar day, about 9.4 years. The gate has to be a markout against an independent value.
- Lessons it would repeat if seated: "A resting bid on the favourite is filled by takers who have already seen the underlying move" (P3-02: the +77.6c taker result on in-band YES buys); "A quote is exposed from its tick's start to the next tick's tape fetch" (with the quote live only 150 s after the tick start 24 fills / 989 contracts remain at +8.71c: the fill set is not stable);
  "An eligibility filter that selects the absence of takers" (13.2% coverage, 57% of windows with no prints); "A model's fair that is a function of the price you pay" (the persistence fair here is independent of the mid, but its step size is in-sample); P4-01/P4-04 (a patient bot and a blind bot look the same in the ledger).
- A fee-free maker is not safe from a fee change: the same family's KXAAAGASM charges makers; the flag is read from the ledger, not checked against the live schedule.

## Sources (each opened by the author; the reviewer opens them again)
No external web source is cited. Repo and ledger files read: FUND.md, roles/_COMMON.md, LESSONS.md, STRATEGY_GUIDE.md section 5, pods/P8/CHARTER.md, research/notes/commodity-universe-2026-12-19.md, research/ideas/MAKER-804.md, research/IDEA_TEMPLATE.md,
research/notes/p4-passthrough-calibration-2026-12-21.md, research/notes/p4-ladder-maker-economics-2026-12-21.md, engine/broker.py, engine/fees.py, config/fund.json, and the ledger files listed under Markets and data.
Public connector tool results: `get_market` for 68 rungs (fixture), one `get_event_odds` call that returned no markets.
