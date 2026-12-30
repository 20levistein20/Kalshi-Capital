---
id: MAKER-701
title: Copper pair maker - post-only YES and NO bids on near-the-money KXCOPPERD/KXCOPPERW rungs, only matched pairs credited, lone remainder capped and sold at the bid before the close
family: maker
desk: P7
mandate: P7
author: Quant P7 developer (subagent), 2026-12-30
status: gated
claimed_by: null
created: 2026-12-30
---

## Hypothesis
The copper daily (KXCOPPERD, 72k contracts 12-19 to 12-29) is the widest-spread liquid book in the metals (about 3c). A retail taker who crosses it pays the half-spread to whoever rests. A post-only bid on the YES side and a post-only bid on the NO side of the same rung, both at the best bid, lock `1 - yes_bid - no_bid` (the rung's spread, 3c or more) once both fill, because the pair pays exactly 1 at settlement whatever copper does. The pair is the product; a side that fills alone is a directional position and is not credited to the spread.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: the retail taker who sells YES into the best YES bid or sells NO into the best NO bid (hits a bid on a 3-tick book) for convenience, and pays up to the half-spread; not an informed flow by assumption.
- Why it may persist: the spread is wide because copper is thin and the book is 2-sided by only a few resting makers (observed: 500-lot walls at the best bid on the recorded books).
- Why it may not (and the measured prior against it): a bid that fills is a bid that the market moved through, so the lone fill is adverse selection; LESSONS Batch 12 (P8-05) found 34 matched sets (+$0.76) against 81 naked lots (+$18.66, one move). `research/notes/p8-copper-mandate-m4-2026-12-29.md` and `maker-replay-first-output-2026-12-29.md` found passive two-sided quotes on the 15-minute metals lose 19c a contract. This idea tests whether capping and exiting the remainder changes that on copper.
- The book and the sizes: 5 lots a side at most, 3 rungs per event, so the arithmetic ceiling of the idea is a few cents to a few dollars a day (see below).

## Markets and data
- Series (compared exactly with `m.series`, intersected in code with `config universe.series_by_pod["P7"]`): KXCOPPERD, KXCOPPERW. Perp: KXCOPPERPERP.
- Data: ladder top of book and displayed size, perp `ref` and `perp_realized_vol` from `ctx` only; positions and resting orders from the account. Nothing dated or priced is hard-coded.
- Rung filter: spread of 3 ticks or more and book mid between 0.15 and 0.85; the 3 rungs nearest 50c per event; no fresh quotes inside 1.0 h of the close, nothing further than 30 h out.
- Clock: fast (2 min). The quote must be pulled when the perp moves, which a 30-minute clock cannot do.
- Fair on every buy: the perp-lognormal P(YES) (perp index level `ref`, realised vol floored at 0.22, driftless lognormal over the OPEN hours to the close, the Fri 22Z to Sun 23Z closure not counted), like `p7_copper_ladder_fair.py` but without its band and entry rule. It is used two ways: it is the `fair` logged on every buy (so edge at fill is `fair_side - price`), and a rung is skipped when `|fair - book mid| > fair_band` (0.10), so the bot does not quote a rung where the perp and the book disagree. When no fair can be computed the book mid is used (it is then not a model fair). Basis between the perp index and the Pyth print is a risk, not an edge (`p7-copper-settlement-basis-2026-12-22.md`).
- Quote rules: post-only at the best bid on each side (`improve` 0); the side that completes a held lone leg is priced at `min(best bid + complete_improve, 1 - avg_lone_cost - lock_min ticks)`, so the pair still locks at least `lock_min` (2) ticks. Lone remainder caps: 5 lots a side over the other on a rung (`lone_cap`), 10 lots of unmatched remainder per event (`event_cap`, the sum of |YES - NO| over the event's rungs), 15 lots a side per rung. Pull: a resting quote is cancelled when `|ln(S / S_at_posting)| > pull_frac * max(|ln(S / strike)|, min_dist)` (0.5; floor 0.003), and the rung stays out for 240 s. Exit: a lone remainder is SOLD AT THE BID (taker sell, limit = bid) inside 0.75 h of the close or after 4 h held; `carry_lots` = 0, so it carries NOTHING past the exit window. Why exit and not carry: the lone leg is direction the idea has no model for; carrying it makes the P&L the outcome of one print (P7-01, P8-05); selling costs the exit half-spread and a 1-lot-at-a-time fill at thin bids, which the replay shows (the exited lots sold for 8.29, the same lots held to settlement paid 8.00 on the two settled days, so on this window the exit rule neither cost nor saved money: it is risk control).

## Expected edge net of fees and spread, and capacity
- Maker fee on KXCOPPERD/W is 0 (neither is in `fees.maker_series`); the taker exit pays `ceil(0.07 * C * P * (1 - P))` per fill (booked: 0.46 on 19 sells).
- Arithmetic if every posted pair completed: 3c a pair (spread) at 5 lots = $0.15 a rung-pair, 3 rungs, 1-2 events a day: at most about $0.45 to $0.90 a day at full completion. Per half-spread: 1.5c a contract on each side. Capacity: the daily trades 6.5k contracts a day across the whole ladder, the fund gets `maker_print_fraction` 0.5 of a step behind the displayed queue. This is a probe of the mechanism, not a business: it cannot move a $100k desk.
- To be worth a seat the pairs must lock the spread: the measured number to beat is `pairs formed x spread - remainder loss > 0` over 20 close days.

## Variants tried (every `--params` run; 3 parameter sets in all including the default, no other was run)
All on `--mode fine --series KXCOPPERD,KXCOPPERW`, each with `--prints volume`, `--prints strict`, and both again with `--perp-lag 1`. Variants 1 and 2 were chosen after the baseline lost, from the mechanism (not from their own results), and none was dropped.

| # | params | what it tests | volume | strict | volume, lag 1 | strict, lag 1 |
|---|---|---|---|---|---|---|
| 0 | `{}` (defaults) | the design as written | -4.97 | -4.29 | -5.92 | -5.24 |
| 1 | `{"improve":1,"lock_min":1}` | leapfrog the 500-lot queue by one tick on both sides; pair lock falls to 1c | -6.38 | -6.23 | -7.53 | -7.38 |
| 2 | `{"pull_frac":0.25,"fair_band":0.05}` | stricter adverse-selection filters (pull at a quarter of the distance, skip rungs where perp fair and book mid differ by more than 5c) | +0.18 | -0.63 | -5.96 | -5.96 |

All on the same 3 close days (see the note). Variant 2's one positive number (+0.18, volume, unlagged) is an upper bound on both counts (volume fills and a perp index newer than the quote) and is not confirmed by strict or by the lagged runs; it is not counted. No variant clears the bar; the baseline is the file's default.

## Kill condition (pre-declared; in the THESIS)
Wrong if, over 20 independent close days or by 2027-01-31, completed pairs lock less than 1.0c a pair net of fees, or fewer than 30 pairs form, or the exits of the lone remainder lose more than the pairs earn. Also dead if, in any replay, `--prints volume` and `--prints strict` disagree in sign, or the perp-lagged run is not positive.

## Risks and failure modes
- Repeats LESSONS Batch 12 (a maker credited with the outcome of a move): the split of completed pairs from the naked remainder is the first line of every result, and fills are never the unit (close days are).
- A pair formed after the market has moved (YES at 0.71 then NO at 0.05) is the lone leg's gain locked by a cheap completing bid, not the 3c spread; it is reported as a pair but is not the mechanism. A pair of two JOINED bids (the mechanism) is counted separately in the note.
- Queue: the best bid is often a 500-lot wall; joining it fills rarely (volume mode counts 115%/162% of what could hit a joined bid, strict 63%/89%).
- The replay starts flat, sees a market more than 3 h from its close every 30 minutes before 2026-12-29 19Z, and puts one print per market per tick; far-from-close fills are undercounted for most of the window.
- The perp reading is an upper bound before 2026-12-29 (index newer than the quote); `--perp-lag 1` is the lower bound.
- Idle rule: a bot with no fill for 5 days and nothing open is retired; at most about 17 maker fills in 3.5 days here.

## Sources (each opened by the author)
- `LESSONS.md` Batch 12 (CRO, 2026-12-30) and its rules: split completed pairs from the naked remainder; count close days; take the series from `series_by_pod`.
- `research/notes/p8-copper-mandate-m4-2026-12-29.md`: P8-05's copper fills and the parent's one copper day (+7.60, n = 1).
- `research/notes/maker-replay-first-output-2026-12-29.md`: the replay's accuracy (volume 115%/162% and strict 63%/89% on a joined bid) and the 15-minute metals maker loss (-19c a contract).
- `pods/P7/CHARTER.md` and `pods/P7/NOTES.md` (copper ladder nulls, settlement basis).
- `strategies/p8_flow/p8_fastclock_flat_maker.py` read for the SDK post-only idiom only; this file is a separate design (two-sided pair accounting, perp-move pull with a distance fraction, lone-leg caps and exits).
