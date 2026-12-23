---
id: BARRIER-506
title: P5-03 mutant M4 - hit-mode market-contradiction guard (a perp touch the market bid does not corroborate is not priced)
family: barrier
desk: P5
mandate: P5
author: "quant P5 (bell D, 2026-12-23)"
status: gated
claimed_by: null
created: 2026-12-23
parent: P5-03
---

## Hypothesis
BARRIER-505's M3 fixed the window (B1) but prices an "already touched" barrier at 0.97 whenever the perp's hourly closes passed it by more than the 0.4% buffer. Settlement is Pyth one-minute closes, not the perp. For natgas the perp (HHGAS1M) sits 2.3-6.8% above the Pyth settle on six settled days (research/notes/p8-natgas-settle-offset-2026-12-22.md), so a perp touch is not a Pyth touch. M4 changes exactly one thing: in hit mode it prices the touch only if the market's own YES bid is at least `p_hit - hit_guard` (0.97 - 0.30 = 0.67); otherwise it stands aside. This is a risk-removal fix of a measured loss mechanism, not a source of edge.

## Mechanism (why the edge exists and who is on the other side)
Unchanged from BARRIER-501 (retail pays for far-barrier YES tickets). What M4 removes: buying YES at 0.14 on a "certain" hit that the market (bid 0.02-0.07 for 46 rung-frames, 12-20 to 12-21) does not believe. When the market bid corroborates the touch, the remaining gap (ask to 0.97) is what is left to trade, and on the recorded frames it is about nil.

## Markets and data
As BARRIER-505. New evidence: research/notes/p5-hitmode-market-agreement-2026-12-23.md (33 rungs, 2237 rung-frames, 177 frames) tabulates the perp overshoot against the YES bid per underlying.

## Expected edge net of fees and spread, and capacity
None claimed. Over all 177 frames (12-19 23:36Z to 12-23 17:46Z) the best gated net edge is -0.008 in model mode (Brent LOWM T80 NO) and -0.002 in hit mode (WTI HIGHM T84 YES). Capacity as BARRIER-501: size_usd x max_open 4.

## Kill condition (pre-declared)
Retire M4 if: any fill in hit mode on a market whose YES bid was below 0.67 at the fill; any NO fill on an already-touched barrier; first 8 fills average <= 0 marked at the bid 1 h later; life P&L <= -$50; any fill booking edge >= 0.15 (pause and audit); fewer than 5 fills by 2027-01-31; or after 30 settled trades net P&L < 0 / sold-side hit rate more than 10 points over the model.

## Risks and failure modes
- The guard trusts the market bid. Bids on hit rungs are thin (many 1-lot) and follow live spot, not the window extreme (Gold LOWM T3600: bid 0.92 at 16:14Z, 0.35 at 17:46Z with the extreme unchanged), so a 1-lot bid can open the gate: sizes are not checked (a different mutant).
- The guard shrinks the hit set from 288 to 156 rung-frames (M3 to M4, iso); stand-asides 219 to 351. It cannot create edge; a bot that never trades earns nothing.
- Inherited from M3: seeds are hourly closes, not highs/lows (ops/requests/P5-hourly-hilo.md); the candle cache ended at the 12-23 00:00Z candle in the measurement; the 0.4% buffer is a guess.
- Monthly markets expire 12-31: M4 will have at most 8 days on these rungs before the January ladder; a fill-less bot is retired at 5 idle days.

## Results (all numbers I got)
- Diff M3 to M4: one guard (3 lines) plus a PARAMS key `hit_guard` 0.30 (checked with diff).
- Gate: `admit.py strategies/p5_path/p5_reflect_extremum_m4.py --parent strategies/p5_path/p5_reflect_extremum_m3.py`: SHIP, warning "never traded in three synthetic worlds".
- Replay on all 177 frames through the real run_tick (research/backtests/p5-m4-hitguard-replay-2026-12-23.py, analysis .out.txt): M4 0 orders (seq and iso); M3 10 orders iso / 1 seq (all NATGAS HIGHM T3.7 YES, best net edge +0.843, market bid 0.02-0.07).
- Parameter variants tried (all of them): default hit_guard 0.30; hit_guard 0.0 (needs bid >= 0.97): 0 orders. No other.
- No outcome data: nothing settles before 2026-12-31. No edge is measured.

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/p5-hitmode-market-agreement-2026-12-23.md and its script (rerun byte-identical).
- research/notes/p8-natgas-settle-offset-2026-12-22.md - the perp-above-Pyth offset on six settled days.
- data/meta/rules.json - 'any one-minute closing price ... Pyth - NATGAS strictly above $3.8 ... after 5:20 PM ET on Dec 9, 2026'.
