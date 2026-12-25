---
id: PASSTHROUGH-410
title: Execution-cost structure of the AAA/diesel ladders (wall attack, not forecast) - REJECTED - fee rounding and lot size are worth 0.009c, no series has a cheaper fee flag, no time or tenor cell has a lower body wall at 8+ events, the delta-cheapest rung is the body, and the tail-carry (hold-to-settle cheap token) sample is 8 events with its only wins on 2 of them; one reachable forward count (100 D events, 2027-02-13) is registered
family: passthrough
desk: P4
mandate: P4
author: "Researcher (passthrough, bell E 2026-12-25)"
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
P4's binding problem is the cost wall (PASSTHROUGH-407: 2.35c body, PASSTHROUGH-408: 2.1-2.8c), not the forecast. The brief asked for ONE structural execution-cost edge, measurable from `engine/fees.py` and the ledger, that lowers the wall for the books P4 trades. Four candidates were pre-declared in the scripts' docstrings before any number printed, each with its own kill line:
- **F (fee rounding / lot / price)**: some lot size C or price level lowers the taker fee per contract by at least 0.10c below a plain 100-lot, beyond the smooth P(1-P) term. **KILLED**: the best gap over all P in 0.01-0.99 and C in 25-1000 is **0.0092c** (P=0.16, C=625 vs 100).
- **B (fee flag / maker)**: some fuel series has a cheaper multiplier or a different maker flag from its siblings. **KILLED**: all 160 fuel-ticker series in the cached `/series` table have M = 1.0; the only maker-fee series is KXAAAGASM; the 59,249 recorded fuel rung-frames carry `['k',1.0,0]` (57,228) or `['k',1.0,1]` (2,021, KXAAAGASM only).
- **W (time / tenor cell with a lower wall)**: a (tenor x hours-to-close) or (series x UTC hour block) cell of the body with a one-way wall at least 0.35c below the pooled body, over at least 8 events. **KILLED at the declared bar**: no cell reaches 8 events and 0.35c. The only cells below the pool are the weekly (W) cells (24 h and beyond: mean 2.7-2.9c, median 2.26-2.82c, against a pooled 3.35c / 2.60c), which hold 2 events each, and the gap is tenor (a 1c half-spread on W versus 1.7-7.8c on the thin early D books), not time of day.
- **T (tail carry, hold to settlement)**: a taker who buys the cheap token (ask <= 0.10) and holds to settlement, avoiding the exit fee and exit spread, is paid by an over- or under-priced tail. **NOT SUPPORTED, NOT POWERED**: see Results; the sample is 8 settled events and the only winning cheap tokens sit on 2 of them.
Verdict: no cost-side edge exists that this ledger can show. The wall is fee 1.75c at the body plus a half-spread, and nothing in the fee schedule, the lot arithmetic or the clock moves it by more than the noise. Nothing is seated.

## Mechanism (why the edge would exist and who is on the other side)
**No counterparty can be named, so this is rejected.** The fee is paid to the exchange by formula; it has no behavioural counterparty. The half-spread is paid to the makers on the book, who are measured to be adversely selected (MAKER-803/806/810/813/816: post-only markout -1.4 to -10.8c at the next frame; the one ex-ante non-toxic cell holds 4% of the flow-spread ceiling). The only place a payer could exist is the tail (T): lottery buyers at 1-10c. In the ledger the cheap tokens bought at 3-10c show a YES frequency of 0.106 (5 of 47 unique rungs) against a mean ask of 0.053, but all 5 wins are YES-side tokens of two events (gas D-22 and diesel D-22, the one up print in a falling regime) and the 22 NO-side cheap tokens won 0 times (Results, section E). That is clustering and drift, not a payer.

## Markets and data (every number below is script output; `python3 -I -W ignore <script>` from the repo root)
- Retail fuel series in `data/snaps` (237 frames, 2026-12-19 23:36Z to 12-25 00:26Z): KXAAAGASD/W/M, KXDIESELD/W/MON, the 45 state KXAAAGASCD books, MAX/MIN and year-end books. Settled outcomes: `data/meta/settled.json` holds 37 AAA/diesel rungs on 8 events (gas D 12-22/23/24; diesel D 12-21..24; diesel W 12-21). Outcome of every other rung of those events is the monotone consequence of the settled bracket (print > K is YES for K <= the highest settled YES strike, NO for K >= the lowest settled NO strike; rungs inside a gap are skipped; script 1 prints the brackets). No weekly gas event has settled.
- P4 fills: `data/fills/*.jsonl`, pod P4: 7 fills (P4-06 six, P4-05 one). All 7 recompute exactly to the ledger fee with `engine/fees.py` (`passthrough-20261225-e-fee-arithmetic.out.txt`, F).
- Fee flags: `data/snaps` market `fee` field and `data/cache/kalshi_series.json` (18,354 series).
- Clock: slow (30 min) is enough; nothing here needs 2 minutes.

## Results

**1. Fee arithmetic (`passthrough-20261225-e-fee-arithmetic.{py,out.txt}`)**. Taker fee = `ceil_cent(0.07*C*P*(1-P))` per fill (`engine/fees.py`). Fee per contract in cents, selected rows (the out file has all):

| P | C=1 | C=5 | C=25 | C=100 | C=295 | unrounded |
|---|---|---|---|---|---|---|
| 0.05 | 1.000 | 0.400 | 0.360 | 0.340 | 0.336 | 0.333 |
| 0.20 | 2.000 | 1.200 | 1.120 | 1.120 | 1.122 | 1.120 |
| 0.44 | 2.000 | 1.800 | 1.760 | 1.730 | 1.725 | 1.725 |
| 0.50 | 2.000 | 1.800 | 1.760 | 1.750 | 1.753 | 1.750 |
| 0.97 | 1.000 | 0.400 | 0.240 | 0.210 | 0.207 | 0.204 |

- The rounding overhead per contract is bounded by 1/C cents (0.04c at C=25, 0.01c at C=100); the best lot size per price is worth at most **0.0092c** against a plain 100-lot (bar 0.10c): claim F killed. Splitting a 100-lot into 4x25 / 10x10 / 100x1 costs $1.76 / $1.80 / $2.00 against $1.75 at P=0.50 (the per-fill ceil makes splitting never cheaper).
- The 7 P4 fills: ledger fees $15.08, unrounded $15.036, rounding excess **$0.044 = 0.29%** of fees (MAKER-808 measured 0.4% fund-wide). Clips of 295, 149, 118, 14, 13: overhead at most 0.003c per contract on the big ones.
- Kalshi's own rule rounds fee plus position cost to a centicent, and rebates accumulated rounding per order (both opened; Sources), so the paper per-cent ceil can only overcharge small clips. That is the engine's accounting, not a lever, and `engine/` is not mine to edit.

**2. Fee per unit of view (what a pass-through VIEW actually buys; same script, section E)**. A view is a centre shift b, whose value on a rung z standard deviations from the ladder centre is `phi(z)*b/sd`. Cost per unit of that exposure, `(fee at C=100 + half-spread)/phi(z)` in cents:

| z (rung distance) | P | fee c/ct | fee/phi | (fee+0.5c)/phi | (fee+1.0c)/phi |
|---|---|---|---|---|---|
| 0.00 | 0.50 | 1.750 | 4.39 | **5.64** | **6.89** |
| 1.00 | 0.159 | 0.940 | 3.89 | 5.95 | 8.02 |
| 1.50 | 0.067 | 0.440 | 3.40 | 7.26 | 11.12 |
| 2.00 | 0.023 | 0.160 | 2.96 | 12.22 | 21.49 |
| 3.00 | 0.001 | 0.010 | 2.26 | 115.1 | 227.9 |

The wings are cheaper per contract (fee 0.16c at P=0.023, as OVERREACT-833 found) but not per unit of exposure: fee per unit of delta falls only 32% by z=2, while the 1c tick adds 0.5c+ to a rung with 14% of the body's density. The argmin of (fee + half-spread)/phi is z = 0.00 at both half-spreads (0.5c and 1.0c). So the wall-minimising rung for a view is the body rung, and the lot-size and price-level levers of candidate (a) do not exist. Measured on the real books (`passthrough-20261225-e-wall-cells.out.txt`, part C, rung-frames with a probit fit): median break-even centre shift b* = 0.036-0.061c (D, 12-24 h, ladder sd 0.50c), 0.114-0.179c (W 72-120 h, sd 1.8-1.9c), 0.236-0.365c (W > 120 h, sd 3.9-4.2c). Every cell is about **0.06-0.09 ladder sd**, minimum at |z| < 0.5 or 0.5-1.5; rung choice moves it by at most 25%. The wall is small in model-precision units; it is the precision a model needs (a centre error smaller than 0.04-0.24c with the right sign) that is out of reach, which is PASSTHROUGH-407's finding stated in cost units.

**3. Fee flags and maker (`passthrough-20261225-e-fee-flags.{py,out.txt}`)**. 160 fuel-ticker series in the `/series` table: 159 `quadratic` M=1.0, 1 `quadratic_with_maker_fees` M=1.0 (KXAAAGASM). The only 15 series in the whole table with M != 1 are politics / sports / crypto (KXTRUMPOUT ... KXBTCY, KXMLBEXTRAS 0.5); none is a fuel series. Kalshi's schedule page, opened today, lists exactly the zero-fee series KXBTCY, KXCITRINI, KXDOED, KXELECTIRAN, KXETHY, KXGAMBLINGREPEAL, KXGREENLAND, KXIRANDEMOCRACY, KXLAYOFFSYINFO, KXPAHLAVIHEAD, with default maker multiplier 0 (so zero maker fee wherever a series states none) - consistent with the table. So a post-only entry on D/W/diesel/MON saves the full 1.75c fee at the body (KXAAAGASM would charge a maker fee of 0.44c at P=0.50, $0.44 per 100), and it is already measured to lose more than that to adverse selection (MAKER-803/806/810/813: next-frame markout -2.9c to -10.8c). **What remains untested, stated honestly**: post-only markout conditional on queue position and on time-to-close. MAKER-803's own reopen condition (recorded prints at least 60% of the change in `vol`, at least 10 settled event-days, 2027-01-03) is the gate; I did not try a book-only proxy because it cannot condition on being filled (tape coverage is 9-19%).

**4. Time and tenor cells of the wall (`passthrough-20261225-e-wall-cells.{py,out.txt}`)**. 697 two-sided body rung-frames (mid 0.25-0.75, at least 25 lots on the lifted side) on 13 events; pooled one-way wall mean 3.35c, median 2.60c (fee mean 1.57c plus half-spread 1.78c; C=25). By tenor and hours to close: D 0-3 h 5.97c (4 events), D 3-6 h 3.36c (4), D 6-12 h 4.99c (8), D 12-24 h 6.65c (9); W 0-24 h 3.47c, W 24-72 h 2.72c, W 72-120 h 2.74c, W > 120 h 2.88c (2 events each). By series and UTC hour: KXAAAGASW 2.38-2.81c in every 4-hour block (1-2 events per block), KXDIESELW 2.60-5.21c, the D books 2.50-9.28c. **Claim W is killed at its bar (8 events and 0.35c below the pool): no cell qualifies**; the W blocks are 0.3-1.0c below the pool but have 1-2 events and the gap is the tenor, so no clock lever. Descriptive result for whoever sizes a taker: the cheapest place to cross is the weekly body 72 h or more out (median wall 2.26-2.56c); the D body costs 3.2-7.4c median (half-spread 1.7-5.1c), cheapest in the 3-6 h cell (3.22c, 4 events).

**5. Tail carry, hold to settlement (`passthrough-20261225-e-tail-hold.{py,out.txt}`)**. A token (YES at the ask, or NO at the NO ask) at 3-24 h before close, size >= 25, paper taker fee at C=25, held to the monotone-implied settlement; the unit of independence is the event.

| token / hours to close | unique rungs | events | mean ask | realised frequency (unique rungs) | net P&L per contract, event-mean (n events, sd) |
|---|---|---|---|---|---|
| cheap 0.03-0.10, 12-24 h | 32 | 7 | 0.055 | 0.156 | +6.07c (7, 18.5c) |
| cheap 0.03-0.10, 6-12 h | 25 | 8 | 0.051 | 0.040 | -1.54c (8, 10.6c) |
| cheap 0.03-0.10, 3-6 h | 16 | 8 | 0.047 | 0.000 | -4.97c (8, 1.3c) |
| cheap 0.03-0.10, all | 47 | 8 | 0.053 | 0.106 | +0.79c (8, 11.2c) |
| cheap <= 0.10 incl. 1-2c dust, all | 92 | 8 | 0.025 | 0.054 | +1.05c (8, 7.2c) |
| rich >= 0.90, all | 57 | 8 | 0.965 | 0.860 | -7.21c (8, 11.0c) |

Cheap 0.03-0.10: 5 wins in 47 unique tokens, exact P(X >= 5 | p = 0.053) = 0.100, Wilson 95% interval for the frequency 0.046-0.226; **all 5 wins are YES-side tokens** (25 unique YES rungs, 5 wins; 22 NO rungs, 0 wins) **on two events** (gas D-22 3.340/3.345/3.350 and diesel D-22 T5.010/T5.015), the one up day in a falling regime (section E of the out file lists every token). At 3-6 h before close 0 of 87 cheap rungs (ask <= 0.10, mean 0.020) won: the late tail is simply a 2c loss for the buyer (a 2c ask costs 2c plus 0.15c fee, net -2.0c) and a +2c gain only for whoever can sell it, which needs a resting YES bid that the books mostly do not have. Power: to detect a 2c gap between realised frequency and a 5.3c ask at 2 standard errors takes **499 independent tokens** (222 for 3c, 1,993 for 1c); the ledger holds 47, strongly clustered in 8 events (the event-level sd is 11c, so the event count that matters is about (2 x 11 / 2)^2 = 120 for a 2c effect).

**6. Hold versus exit on P4's own two closed round trips (fee-arithmetic script, G and H)**. P4-06 bought NO 295 @ 0.20 (fee $3.31) and sold at 0.44 (fee $5.09); NO 149 @ 0.40 ($2.51) sold at 0.79 ($1.74); gross $128.91, entry fees $5.82, **exit fees $6.83 = 5.3% of gross** (11.9% on the first trip, 7.3% on the second), then the thesis-flip re-entries paid $2.04 + $0.16 more. The fee-aware exit rule: selling a long token at bid b pays `fee(b)/C`; holding to settlement pays none; so exit only if fair < b - fee(b)/C (a hysteresis band equal to the fee: 1.73c at b=0.44, 1.75c at 0.50, 0.63c at 0.10 or 0.90). With the bot's own fair (0.295 NO against a 0.44 bid) the 12-23 exits were rational under that rule; the rule is arithmetic, not an edge, and with two closed trips there is nothing to measure (LESSONS: a realised gain on a closed position is unproven until the subject settles).

## Expected edge net of fees and spread, and capacity
Net edge claimed: **none.** Arithmetic of the wall at the body, C=100, W (spread 1c): fee 1.75c + half-spread 0.5c = **2.25c** one way, round trip 4.5c if exited (3.5c fee plus the exit half-spread), 2.25c if held to settlement. The only lever the ledger can exercise is hold-to-settlement (halves the round trip). The tail carry (cheap 0.03-0.10, held) has an event-mean of +0.79c with sd 11.2c over 8 events: a point estimate with a 90% interval wider than 10c, not an edge. Capacity if a tail carry existed: the locked cap of $500 worst loss per market (0.5% of $100,000, `fund/risk.py`) would allow 10,000 contracts of a 5c token, so displayed size (low thousands at best, often 25-100 on the wings) binds first; a +2c carry on 1,000 contracts is $20 per market-event. Dust either way.

## Kill condition (pre-declared; status is rejected, so this is the single registered forward count)
Nothing is seated and nothing is requested. The only live item is claim T (the cheap-token carry), which the ledger can reach:
- **Metric** (script `passthrough-20261225-e-tail-hold.py`, section F, run as `python3 -I -W ignore research/notes/passthrough-20261225-e-tail-hold.py 2026-12-26` after `sync_data.sh`): D events only (KXAAAGASD, KXDIESELD) whose ticker date is on or after the date given (events NOT among the 8 in the sample, so no overlap with the selection of the 0.03-0.10 and 6-24 h cut, which I chose after seeing the horizon table); cheap token ask 0.03-0.10, size >= 25, 6-24 h before close, hold to settlement, C=25; event-mean net P&L per contract, 90% bootstrap over events. Baseline on the 7 in-sample D events: +3.14c, sd 13.35c, bootstrap -5.22c to +12.23c.
- **Early kill at 40 forward D events (about 20 days, 2027-01-14 at two D events a day)**: if the event-mean is <= 0, claim T is dead and nothing further is run.
- **Decision at 100 forward D events (about 50 days, 2027-02-13)**: supported only if the event-mean is >= +2.5c per contract AND the 90% bootstrap lower bound is above 0. Then (and only then) a P4 seat discussion for a hold-to-settlement cheap-token taker at the capacity above, with a second 100 events as the out-of-sample. Otherwise the family is closed on tails. With the sample sd of 13c the 100-event standard error is 1.3c, so this CAN fire either way (it cannot see anything below about +2c). Condition: the series keep listing and each event has one settled YES and one settled NO rung in `settled.json` (true for 7 of 7 D events so far).
- **Reopen conditions for the dead claims**: F, B: a change in `engine/fees.py` or in a series' fee flag (the census re-runs in a second). W: the W-cell result must be re-run once at least 8 weekly events exist (about 2027-02-15); expected null. Queue-and-time-to-close markout: MAKER-803's gate (2027-01-03, 60% tape coverage).

## Risks and failure modes
- **Post-hoc selection in claim T**: I looked at three horizon buckets and two price cuts and then wrote the registered metric on 6-24 h and 0.03-0.10; the registered count uses only events after the sample for that reason. The +6.07c at 12-24 h is one regime (a 55-day fall), one up day, 7 events: LESSONS "a booked edge several times the usual one is a stale input or an artefact"; the 12-24 h frames are mostly the listing-window D book (SPREADMR-211's territory) and are noisy.
- **Implied outcomes**: rungs outside the settled bracket are assigned by monotonicity, not read from `result` fields; adjacent-rung brackets exist for all 7 D events and the diesel W has only a YES side (it contributes only YES-implied rungs).
- **Wall census** uses frames of 13 events, 2 of them weekly; the weekly walls are measured on a sample of two clusters.
- **Fee model**: paper per-cent ceil and a 25-lot clip; Kalshi's real rounding is to a centicent with a rebate, so real costs for small clips are lower (not measured).
- Lessons it could repeat: "a kill test the fund cannot reach is no test" (answered by the 40/100-event counts), "judge makers by markout against an independent value" (the maker leg is not re-tested here), P5-01 (a first reading several times the normal edge is a stale input: the +6c).

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi docs: fee rounding](https://docs.kalshi.com/getting_started/fee_rounding.md) - opened with WebFetch on 2026-12-25 (copy retrieved 2026-10-28): balances are aligned to $0.0001 for direct members and $0.01 otherwise; the trade fee is the model fee rounded up to $0.000001; the rounding difference goes to a per-order accumulator that is rebated in increments of the member's precision, so the net fee is never negative. It does not state the 0.07 formula.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf) - opened with WebFetch on 2026-12-25 (copy retrieved 2026-12-24): taker fee = round up(M x 0.07 x C x P x (1-P)); maker fee = round up(M x 0.0175 x C x P x (1-P)) with default maker M = 0, so maker fees apply only where a series specifies a multiplier; "fee + positionCost is rounded to a centicent"; zero-fee series KXBTCY, KXCITRINI, KXDOED, KXELECTIRAN, KXETHY, KXGAMBLINGREPEAL, KXGREENLAND, KXIRANDEMOCRACY, KXLAYOFFSYINFO, KXPAHLAVIHEAD. The fetch tool warned the table rows were duplicated and out of order; no AAA or diesel series appears on it, which is all this file uses.
- Repo files read (not web pages): `FUND.md` section 1, `roles/_COMMON.md`, `roles/RESEARCH.md`, `research/IDEA_TEMPLATE.md`, `LESSONS.md`, `pods/P4/CHARTER.md`, `pods/P4/NOTES.md`, `engine/fees.py`, `data/snaps` (237 frames), `data/meta/settled.json`, `data/fills/*.jsonl`, `data/accounts/P4-06.json`, `data/cache/kalshi_series.json`, `research/ideas/PASSTHROUGH-401..409`, `SPREADMR-209/211/215`, `MAKER-803/806/808/810`, `OVERREACT-833`, `research/notes/p8-hold-settle-2026-12-22.md`, `p4-ladder-maker-economics-2026-12-21.md`, `passthrough_407_ceiling.py` (the probit `fit`, re-implemented).
- Not opened: `https://gasprices.aaa.com/` (refused by earlier authors, PROVENANCE_REQUIRED; not retried). No Kalshi connector call was made and no account tool was used.

## Reproduce
`python3 -I -W ignore research/notes/passthrough-20261225-e-fee-arithmetic.py`, `-fee-flags.py`, `-wall-cells.py`, `-tail-hold.py [YYYY-MM-DD]` from the repo root; outputs `research/notes/passthrough-20261225-e-*.out.txt`. They read `data/` and `engine/fees.py` only and write nothing.

## Review (source check, 2026-12-25, Head of Research bell E)
VERIFIED. I opened https://kalshi.com/docs/kalshi-fee-schedule.pdf myself (WebFetch, stored copy retrieved 2026-12-24 03:14Z): taker round up(M x 0.07 x C x P x (1-P)), default M 1 taker / 0 maker, only KXAAAGASM listed among gas series (M 1), no oil or metals; this supports (a) and (b). I re-ran `passthrough-20261225-e-fee-arithmetic.py` unmodified: byte-identical to the saved output. The forward tail-hold count (events from 2026-12-26) is the only reachable measurement and is not an edge claim; the 0.03-0.10 / 6-24 h cut was chosen after seeing the horizon table, which the file says. Status rejected (documented null) stands.
