# P7 census of KXHORMUZNORM (Hormuz "7-day MA above 60" deadline ladder), 2027-01-01

Desk P7, quant researcher, paper only. Script `research/notes/code/p7_hormuznorm_census.py` (deterministic: frames cut at 2027-01-01 05:50Z; last frame used 05:43Z), output `research/notes/p7-hormuznorm-census-2027-01-01.out.txt`, **md5 f8df043f6cb89606263078867d661093 identical on three runs** (the output file and two more runs of the final script). Reads `engine.panel.frames('data')`, `data/meta/rules.json`, `data/meta/settle_values.json` (read only) and `engine/fees.py`. No holdout argument anywhere, nothing under `data/` written, PortWatch not fetched. Every number below is from the output file except the two connector reads, which are marked.

**Verdict in one paragraph.** The ladder is coherent: 0 violations in 38,803 earlier/later pair-frames (574 frames, 14 days), the closest approach is a 0.00c touch on 12 lots, so there is no lock after fees. The book is two-sided 98.0% of rung-frames with 1c spreads except the sub-cent Jan-27 rung, but the depth is uneven (five of fifteen rungs - Jun, Aug, Sep, Nov-27 and Jan-29 - have a median bid under 250 contracts). The mid path is flat with one week-long slide of about 2c and **no jump of 3c or more in any day**; the weekly ladder's centre did not lead any NORM move (1 of 11 moves, against a base rate of 3.8% per frame pair). The weekly ladder cannot speak to the 60 threshold: its top rung is 50 calls a week, 60 a day is 420. Verdict on question 4: **cannot tell** (3 independent weekly events, 2 prints). The flow in dollars is small: 764k contracts in the window are about **$34k** (0.044 $ per contract) because 75% of the contracts are Jan-27 at 0.1-0.3c.

## 1. Settlement rule and the rungs

`data/meta/rules.json`, one string per rung, identical except the date (15 rungs, one template):

> "If the 7-day moving average of transit calls through the Strait of Hormuz as reported by the IMF PortWatch is above 60 after Issuance and before January 1, 2027 (ET), then the market resolves to Yes."

What the text supports, and no more:
- **YES iff the 7-day MA is above 60 at some time after the rung's Issuance and before 00:00 ET on the date.** That is a touch (running-max) event. "Issuance" is not defined in the text; the AVG series (`KXHORMUZAVG-28JAN01`) writes the same clause with a date ("after Nov 27, 2026"), which is that rung's open date, so I read Issuance as the rung's own open time. Open times differ by rung: Jan-27 2026-03-17; Apr-27 and Jul-27 2026-04-14; Feb, Mar, May, Jun, Aug-Dec 2027 2026-10-08; Jan-28, Jul-28, Jan-29 2026-08-24. The rungs are nested only from the latest open date; a crossing between 03-17 and 10-08 2026 would count for Jan-27 but not for Feb-27. I cannot check that (PortWatch not fetched), and the unresolved Jan-27 rung trading at 0.1-0.2c suggests no crossing has happened.
- The text has **no "otherwise No" clause and no early-resolution clause**. The recorder's `cce` flag (`can_close_early`, `engine/adapters/kalshi.py`) is 1 on all 7,045 NORM rows, which is consistent with "resolves YES at the first crossing, NO at the deadline". That is an inference from the flag and the text, not a quoted rule. **No rung has ever settled in the repo's data** (`panel.outcomes()` holds 0 of 15), so what happens to the other rungs when one resolves is unobserved. By the text each rung is its own market, so a NO at an earlier deadline changes nothing for a later rung, and a crossing before an earlier deadline makes every rung opened before the crossing YES.
- Deadline vs close: the deadline is 00:00 ET on the 1st (Jan-27 = 2027-01-01 05:00Z, Apr-27 = 04:00Z). `close_time` in the frame is later (Jan-27 2027-01-05 14:59Z, Apr-27 2027-04-01 13:59Z, Jun-27 2027-06-08 12:59Z): the venue closes after the data lag. `rules_secondary` is empty in the connector read (below).
- **Connector reads (2 public `get_market` calls, 2027-01-01 05:52Z, not in the script):** Apr-27 YES 0.05 x 2,250.76 / 0.06 x 1,464.96, last 0.05, OI 264,808, volume 955,436, `rules_secondary` "", status active (the frame at 05:43Z shows 0.05/0.06, matching). Oct-27 YES 0.24 x 404.97 / 0.25 x 7,349, last 0.24, volume 19,197, active.

| rung | deadline (UTC) | open (Issuance) | first quote | last quote | frames | lifetime vol | vol in window | OI last |
|---|---|---|---|---|---|---|---|---|
| Jan-27 | 2027-01-01 05:00 | 2026-03-17 | 12-19 23:36Z | 01-01 05:43Z | 574 | 6,475,199 | 571,502 | 1,236,527 |
| Feb-27 | 02-01 05:00 | 2026-10-08 | 12-22 00:52Z | 01-01 05:43Z | 450 | 137,005 | 36,015 | 79,776 |
| Mar-27 | 03-01 05:00 | 2026-10-08 | 12-19 23:36Z | 01-01 05:43Z | 549 | 45,602 | 4,857 | 33,704 |
| Apr-27 | 04-01 04:00 | 2026-04-14 | 12-19 23:36Z | 01-01 05:43Z | 574 | 955,436 | 33,791 | 264,808 |
| May-27 | 05-01 04:00 | 2026-10-08 | 12-20 15:21Z | 01-01 05:43Z | 346 | 33,616 | 4,758 | 19,149 |
| Jun-27 | 06-01 04:00 | 2026-10-08 | 12-20 00:06Z | 01-01 05:43Z | 491 | 59,622 | 5,404 | 45,987 |
| Jul-27 | 07-01 04:00 | 2026-04-14 | 12-19 23:36Z | 01-01 05:43Z | 535 | 1,793,754 | 36,720 | 416,791 |
| Aug-27 | 08-01 04:00 | 2026-10-08 | 12-20 06:43Z | 01-01 05:43Z | 395 | 23,242 | 7,464 | 14,640 |
| Sep-27 | 09-01 04:00 | 2026-10-08 | 12-20 09:16Z | 01-01 05:43Z | 352 | 30,780 | 5,023 | 23,838 |
| Oct-27 | 10-01 04:00 | 2026-10-08 | 12-20 02:08Z | **12-26 15:45Z** | 173 | 19,197 | 5,008 | 11,988 |
| Nov-27 | 11-01 04:00 | 2026-10-08 | 12-19 23:36Z | 01-01 05:43Z | 387 | 90,494 | 215 | 33,885 |
| Dec-27 | 12-01 05:00 | 2026-10-08 | 12-19 23:36Z | 01-01 05:43Z | 530 | 63,925 | 9,448 | 32,077 |
| Jan-28 | 2028-01-01 05:00 | 2026-08-24 | 12-19 23:36Z | 01-01 05:43Z | 571 | 170,922 | 26,020 | 88,894 |
| Jul-28 | 2028-07-01 04:00 | 2026-08-24 | 12-19 23:36Z | 01-01 05:43Z | 559 | 100,538 | 9,300 | 48,595 |
| Jan-29 | 2029-01-01 05:00 | 2026-08-24 | 12-19 23:36Z | 01-01 05:43Z | 559 | 106,808 | 8,727 | 43,041 |

Volume in window = last vol minus first-seen vol (a rung first seen after 12-19 23:36Z misses its earlier trading). Sum 764,253 contracts; up to 12-29 23:59Z 505,483 (the 12-29 freeze note says 498,056; a 1.5% difference I did not chase). Lifetime 10.1M, open interest 2.39M.

- **The flow is mostly Jan-27 at sub-cent prices.** 571,502 of the 764,253 contracts are Jan-27 (tick 0.001, bid/ask 0.001-0.003). Approximate dollars traded, summed over frame steps (vol step x last price): **all rungs $33,798; Jan-27 $1,171; Apr-27 $2,181; Jul-27 $5,185; Jan-28 $7,716.** Three steps of 50k+ contracts, all Jan-27: 12-23 05:32Z +50,000, 12-24 01:26Z +92,392, **01-01 01:07Z +177,434** at 0.001 (its YES bid disappeared in that step). "Second-largest flow in P7's mandate" is a contract count, not dollars.
- **Recorder gap: Oct-27 has no rows after 12-26 15:45Z** (401 of 574 frames missing) though the venue lists it active. The frame's `exp` field for it reads 2027-01-01 15:00Z, which does not match the other rungs; I did not find the cause. It is not a market event. Other rungs with fewer rows than frames started later or were skipped (Feb-27 from 12-22; May, Aug, Sep, Nov about 190-230 frames short).
- Jan-27 is in its last hours: deadline 05:00Z today, one frame (05:43Z) after it still quotes, excluded from all term-structure work. It has had no YES bid since 12-27 18:26Z (143 frames).

## 2. Term-structure coherence

Test: YES price non-decreasing in the deadline. Violation = bid of the earlier rung's YES above the ask of a later rung's YES (sell YES_i = buy NO_i at 1 - yb_i, buy YES_j at ya_j: payout at least 1 in every state, cost 1 + ya_j - yb_i). All 105 pairs per frame, rungs past their deadline excluded, fee from `engine/fees.py` (`fee(cfg, market, px, qty)`: taker 0.07 x C x P x (1-P), rounded up to the cent per leg per order; series fee `['k', 1.0, 0]`).

- **Violations: 0 of 38,803 pair-frames, 0 frames.** Mid inversions (mid_i > mid_j): 10 pair-frames (Jun/Jul-27 on 12-25 02:28-05:31Z, 7 frames; Dec-27/Jan-28 on 12-28 22:41Z-12-29 00:43Z, 3 frames).
- **Best lock after fees: none; all are negative.** Closest approach, by distinct pair:

| frames | earlier bid x size | later ask x size | gross | net after fees |
|---|---|---|---|---|
| 12-25 02:28Z (7 frames) | Jun-27 0.140 x 12 | Jul-27 0.140 x 10,298 | 0.00c (locked) | q=12 (the bid size) -$0.22; q=1 -$0.02; q=100 -$1.70 |
| 12-23 13:11Z (108 frames) | Dec-27 0.290 x 95 | Jan-28 0.300 x 664 | -1.00c | q=95 -$3.72; q=100 -$3.92 |
| 12-22 21:22Z (51 frames) | Jan-27 0.003 x 9,302 | Feb-27 0.020 x 3,209 | -1.70c | q=3,209 -$59.64 |

  Fees are at least 1c a leg per order (ceil), so even the locked pair loses the fee. Share of pair-frames within 1c of a violation: 0.02%. This agrees with the P5 barrier-bounds finding cited in the 12-31 P7 notes (1 violation in 25,923 frames, net -2c): ladder monotonicity is not a lock here.
- The NO book is the mirror of the YES book in every row (`nb == 1 - ya`, `na == 1 - yb`, 7,045 of 7,045), so the NO side adds no independent check.
- **Hazard shape** (F = mid of a two-sided rung, h = (F_j - F_i)/(1 - F_i) between consecutive deadlines, monthly equivalent hm = 1-(1-h)^(30.44/gap); bands from the worst case inside the quotes). At the last frame (05:43Z, 13 rungs, Oct-27 missing) mids are: Feb 1.5%, Mar 3.5, Apr 5.5, May 6.0, Jun 10.5, Jul 13.5, Aug 17.5, Sep 21.5, Nov 27.5, Dec 28.5, Jan-28 29.5, Jul-28 41.5, **Jan-29 60.5%**. Monthly hazard by interval there: Feb 1.5, Mar 2.2, Apr 2.0, May 0.5 (band -1.1 to 2.1), Jun 4.7, Jul 3.4, Aug 4.5, Sep 4.8, Nov 3.9, Dec 1.4, Jan-28 1.4, H1-28 3.1, **H2-28 6.3 %/mo**.
  - Smooth, not front-loaded: over the 13 daily 00Z snapshots the median Spearman of hazard against horizon is +0.45 (min 0.00, max 0.86): the hazard rises with horizon (1.2-2.2%/mo for Jan-Apr 2027, 3-5% from Jun onward). Zero intervals are inverted by more than the quotes allow (0 of 135).
  - Suspicious features: (a) **Jul-28 -> Jan-29 runs at about 6%/mo, twice the 3.1%/mo of the preceding half-year, outside the neighbour's band in 12 of 12 snapshots** (the only persistent kink; a 0.6 mid on a 1-2c book with median bid size 115 on Jan-29); (b) 37 of 135 adjacent interval pairs have non-overlapping bands, mostly local flicker on thin rungs (Jun-27/Jul-27 5, Jan-28/Jul-28 5); (c) one transient, Jul-27 -> Aug-27 at 7.95%/mo on 12-26 when Jul-27 sat at 13.5 and Aug-27 at 20.5 (4.5% by the last frame).
  - n_eff: the 13 snapshots are one static curve observed daily, not 13 curves. The hazard is a description of prices, not a model: the flat 2-5%/mo reads as a regime-switch probability (see section 4).

## 3. Quote and book

`two-sided` = YES bid and ask both present with size above zero. Per rung (frames before the rung's deadline), median spread and touch size:

| rung | frames | two-sided % | bid size >=100 and ask size >=100 % | median spread (c) | bid size median (p10) | ask size median (p10) |
|---|---|---|---|---|---|---|
| Jan-27 | 572 | 75.0 (no bid from 12-27 18:26Z) | 70.6 | 0.10 | 125,031 (1,017) | 14,224 (4,053) |
| Feb-27 | 450 | 100 | 92.4 | 1.0 | 65,677 (2,527) | 3,209 (2,925) |
| Mar-27 | 549 | 100 | 92.3 | 1.0 | 2,782 (184) | 6,937 (3,213) |
| Apr-27 | 574 | 100 | 99.8 | 1.0 | 2,404 (144) | 7,815 (3,249) |
| May-27 | 346 | 100 | 54.9 | 2.0 | 1,267 (20) | 3,000 (75) |
| Jun-27 | 491 | 100 | 37.7 | 1.0 | **32 (3)** | 1,998 (25) |
| Jul-27 | 535 | 100 | 98.5 | 1.0 | 4,574 (1,975) | 9,363 (942) |
| Aug-27 | 395 | 100 | 37.7 | 1.0 | **238 (1)** | 189 (5) |
| Sep-27 | 352 | 100 | 36.4 | 2.0 | **45 (7)** | 206 (20) |
| Oct-27 | 173 | 100 | 78.0 | 1.0 | 1,754 (418) | 4,506 (30) |
| Nov-27 | 387 | 100 | 26.9 | 1.0 | **72 (13)** | 2,485 (1,171) |
| Dec-27 | 530 | 100 | 36.6 | 1.0 | 627 (9) | 1,500 (35) |
| Jan-28 | 571 | 100 | 83.7 | 1.0 | 3,628 (114) | 2,763 (878) |
| Jul-28 | 559 | 100 | 77.6 | 1.0 | 7,046 (93) | 7,931 (30) |
| Jan-29 | 559 | 100 | 37.2 | 2.0 | **115 (10)** | 2,399 (14) |

- All rung-frames: 7,043, **98.0% two-sided**, 2.0% no YES bid (all Jan-27). Two-sided share by UTC day 91-100%; the dips (12-28 to 12-30, 91-94%) are the Jan-27 bid pulling. The YES book is two-sided through all 14 recorded days for every rung except Jan-27 after 12-27. NO is its mirror (NO bid size = YES ask size, NO ask size = YES bid size; the recorder stores no separate NO sizes).
- Jan-27, Feb-27, Mar-27, Apr-27, May-27, Jul-27, Oct-27, Jan-28 and Jul-28 have a median touch of a thousand or more on both sides. Jun, Aug, Sep, Nov-27 and Jan-29 have median bids of 32 to 238 contracts (and the Dec-27 bid 627), so the displayed depth there is a few dozen dollars.
- **Mid path** (last two-sided frame at or before 00:00Z, 13 daily snapshots 12-20 to 01-01; table in the output). Examples (cents): Apr-27 6.5 -> 5.5; Jul-27 17.5 -> 13.5 (down about 4c to 12-26, flat after); Jun-27 14.5 -> 10.5 (12-25 to 12-28, with 1,700-lot bids at 0.11, not a thin-quote artefact); Jan-28 31.5 -> 29.5; Jan-29 60.0 -> 60.5.
  - **Curve-level index** (equal-weight mean daily change over the rungs Feb-27 to Jan-29 with a valid change): -2.03c cumulative, 9 of 12 days negative; **-1.87c in the first six days, -0.17c in the last six**. So the curve slid about 2c in the week of 12-20 to 12-26 and has been flat since.
  - Classification (rule fixed in the script before the run): 8 of the 10 rungs with enough days are inside one spread or bounce-like (one-tick flicker; lag-1 autocorrelations of -0.4 to -0.6 on a 1c grid are the bid-ask bounce, not evidence of mean reversion); Jun-27 is "TREND" by the rule (net -4.0c, one 2.5c day); Jul-28 "DRIFT/MIXED". Rungs with under 6 valid daily changes (May, Aug, Sep, Oct, Nov) are not classified. **No daily change is 3c or larger in any rung (max 2.5c, Jun-27 on 12-26); the 11 frame-level moves of 1.5c or more (max 2.0c) are one-tick shifts of the mid.** Verdict: not jump-driven, not mean-reverting by anything measurable, a one-week downward drift of about 2c then flat; 14 days is one regime.
- **Jump dating against the weekly/PEAK centre.** The centre here is the same implied mean as `p7_hormuz_weekly_implied.py` (reproduced: 17.89 at 12-29 19:13Z). Of 11 NORM frame moves of 1.5c or more, in the window [-2 h, +2 h] around the pair a weekly centre move of 0.5 calls or more occurred: first (before) 1 (Jan-29 12-22 02:24Z, the 26DEC27 centre -0.65), in the same pair 0, only after 2, none 8. The weekly centre moves 0.5 or more in 3.8% of frame pairs (33 of 878), so a handful of coincidences is expected. **No lead**, n = 11 moves, most not more than a one-tick flicker.

## 4. What the weekly ladder can say about the Jan/Apr/Jul-2027 rungs

- Units: the WEEKLY ladder is the **sum** of daily transit calls over 7 days (title "more than N transit calls ... from Dec 14 to Dec 20"); NORM is the 7-day **average** above 60. If both use the same PortWatch series (I cannot check that: not fetched, licence), a weekly sum S is a 7-day MA of S/7, and **60 corresponds to a weekly sum of 420.** The front open week (27JAN03) has implied centre 14.51 calls = **2.07 a day**; settled weeks: 26 (3.71/day) and 17 (2.43/day); front-event centre by 00Z snapshot: 26.4-26.8 (26DEC20), 17.3-20.5 (26DEC27), 14.2-17.8 (27JAN03, falling on 12-30 and 12-31). The level is **down**, not recovering, over the window.
- The weekly ladder's top rung is 50 calls (7.1/day) and the PEAK ladder's top rung is 9 calls in a day: 420 is 8.4 times the top weekly rung, 60 a day is 6.7 times the top PEAK rung. The ladder measures today's level; nothing in it sits near the threshold, so it cannot price a recovery.
- Arithmetic of the requirement from the last frame (MA 2.07/day), not a forecast: to touch 60 by Feb-1 needs a constant doubling time of 6.4 days (mid 1.5%), by Mar-1 12.1 days (3.5%), by **Apr-1 18.5 days (5.5%; a ramp of 4.5 MA points a week)**, by **Jul-1 37.3 days (13.5%)**, by Jan-28 75 days (29.5%), by Jan-29 151 days (60.5%). Nothing in the repo tells how fast traffic comes back: the only counts are the 14 days of weekly prints (down), and the pre-12-14 daily series is PortWatch's, not fetched.
- Lead/lag (Spearman of the daily NORM mid change against the centre change of the front WEEKLY or PEAK ladder, lags -1/0/+1, for Apr-27, Jul-27, Jan-28 and the curve index; 24 cells): every coefficient is between -0.49 and +0.32 on 9-12 days with 2-10 non-zero NORM changes; the curve index (9-10 non-zero changes) gives, for WEEKLY, +0.18 (centre a day later), -0.09 (same day) and -0.04 (centre a day earlier). The rule fixed before the run ("lead" needs |rho| at least 0.80 and at least 20 independent weekly events) is not met; independent weekly events in the window: **3** (2 prints), daily centre changes inside one week are the week filling up with recorded days.
- **Verdict: cannot tell**, n = 3 independent weekly events (12 serially dependent daily pairs). What the data supports: the weekly level fell over the window while the NORM curve slid about 2c and then went flat, in the same sign but with no test that separates them. A recovery-speed model has no data behind it here; the prices (1.5% for Feb, 5.5% for Apr, 13.5% for Jul) are consistent with a step-change probability of about 2-5% a month, not with an extrapolated ramp.

## Tried cells and caveats

- **Tried cells: 54** (counted in the script footer: 1 violation test over all pairs and frames, 1 hazard table over 13 snapshots, 15 rung path classifications, 1 curve index, 11 frame-level jumps dated, 1 centre base rate, 24 lead/lag cells). Exploration not in the count: the field/tick checks, a first scan of frame moves with the same 1.5c threshold, and the two connector reads. No cell is a selected winner; nothing here is an edge claim, so no multiple-comparison correction is applied.
- Caveats: 14 days, one static curve and one regime; PortWatch not opened, so the current MA and the weekly/NORM series equivalence are unverified; no rung has settled, so the early-close behaviour and the effect of an earlier resolution on the other rungs are from the rule text and the `cce` flag only; Jan-27 has sub-cent ticks and its flow is dollars-small; Oct-27 rows are missing after 12-26 (recorder, cause unknown); sizes are top-of-book, frames are about 30 minutes apart (near-close fine frames do not cover these rungs), so a quote that lived minutes is invisible; fee rounding at q=1 makes small locks impossible by construction.
- Not done: the maker/taker flow markout on NORM (book-before-trade rows exist only from 12-29 19:00Z), comparison with KXHORMUZAVG A60 (CROSSTENOR-607 did it: a one-quote pair, n = 1), the hold-out.
