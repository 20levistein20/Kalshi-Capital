# P8 quote-state flicker, re-run on all two-minute data (2026-12-29 15:51Z). MEASUREMENT ONLY, numbers only. Not an edge.

Command (script unchanged, original not edited): `bash scripts/sync_data.sh && python3 research/notes/p8-quote-state-flicker-2026-12-29.py --start 2026-12-27 > research/notes/p8-quote-state-flicker-2026-12-29-rerun.out.txt`
Second run to `...-rerun.run2.out.txt`: byte-identical (sha256 0a56427f...bb99fd, both 338 lines). Data: tick 454, frames 12-27 01:59Z..12-29 15:47Z.
Cells are pooled/EV (EV = mean of each event's own rate). 3 independent close days (<10): a lead at most.

## Sample, old -> new
Close days 2 -> 3 (12-27, 12-28, 12-29). Events 8 -> 10. Near-close frames 941 -> 1,341. Looks 262 -> 282 (the extra 20 are per-day rows for 12-29).
Events per series old -> new: NATGAS 1 -> 1, BRENT 1 -> 1, GOLD 1 -> 1, SILVER 1 -> 1, AAA 2 -> 3, DIESEL 2 -> 3, WTI 0 -> 0 (all rungs one-sided). Only the 12-29 04:59Z AAA and diesel closes were added; the natgas/Brent/gold/silver closes are still one day (12-28).
Old-event reproduction: all 32 per-day rows for 12-27/12-28 and all 102 natgas/Brent/gold/silver rows are byte-identical in the new output.

## Headline numbers, old -> new (pooled/EV)
- Last-hour size flip (doubles or halves), ALL: ask 29.5/30.9 -> 27.0/26.7; bid 26.9/27.5 -> 24.3/23.3. Natgas unchanged 37.6 / 36.6.
- Last-hour price moves per frame pair, ALL: bid 36.8/38.6 -> 34.0/33.8; ask 35.7/39.4 -> 33.1/34.7; either 43.2/45.3 -> 39.8/39.6 (1-3 h either 52.1/42.4 -> 48.7/37.4). Mean |move| bid 1.71/1.29 -> 1.53/1.09c, ask 1.57/1.28 -> 1.41/1.09c. Moves of 5c or more, share of moves (ask): 29/22 -> 28/24.
- Reversal to the t-2 level, last hour: ask 7.8/9.0 -> 7.4/7.2; bid 13.0/16.9 -> 12.4/13.5.
- Mean reversion toward the 5-frame median, rv at k=3 (cents), last hour: ask_up +0.34/+0.39 -> +0.31/+0.31; ask_dn -2.07/-0.80 -> -2.02/-0.82; bid_up +0.07/+1.56 -> -0.03/+0.99; bid_dn -1.27/-0.27 -> -1.26/-0.36.
  1-3 h: ask_up +1.96/+0.70 -> +1.63/+0.13; ask_dn +1.26/+0.86 -> +1.23/+0.65; bid_up +0.90/+0.51 -> +0.57/-0.36; bid_dn +1.44/+1.34 -> +1.42/+1.17.
  Share at or through the median at k=1 (pooled, 8 cells): 6.5-18.4% -> 6.2-18.3%; at k=3: 13.7-29.9% -> 13.1-27.8%.
- Post-only quote at the trailing-median price, share crossed at the next frame, bid | ask, last hour: 7.3/6.9 | 7.4/11.6 -> 6.8/6.4 | 7.0/10.2; 1-3 h: 9.1/9.2 | 8.0/8.4 -> 8.3/7.7 | 7.8/8.0. Any of next 3 frames, last hour: 14.6/14.9 | 15.0/22.9 -> 14.2/14.4 | 15.0/21.6.
  Bid quote inside the touch, last hour / 1-3 h: 22.9/20.4 (n 48/225) -> 22.9/19.3 (n 48/238); at: 6.2/6.9 -> 6.0/6.3; behind: 5.3/10.2 -> 4.8/9.3. Ask inside: 26.0/23.7 -> 25.5/23.4.
- Mid move after a bid fill at t+1 (maker-signed, last hour / 1-3 h): -7.06 (EV -5.28) / -5.24 (EV -3.79) -> -6.73 (EV -4.59) / -5.14 (EV -3.29); unfilled +0.36/+0.33 -> +0.34/+0.32. Fills 48/205 -> 52/210.
  Drift after the fill frame, bid, last hour j=1,2: -0.22, -1.28 (EV -0.92, -2.72) -> -0.16, -1.16 (EV -0.64, -2.08); 1-3 h +0.10, +0.34 -> +0.10, +0.33.
  Ask fills, last hour j=1,2: +0.48, -0.65 (EV +0.15, -0.15) -> +0.35, -0.70 (EV -0.18, -0.45); 1-3 h +0.27, +0.95 -> +0.27, +0.88.

## Changes of sign or by more than a third
- 1-3 h bid_up reversion: EV rv k=3 +0.51 -> -0.36 (sign; k=2 +0.44 -> -0.17); pooled +0.90 -> +0.57 (-37%).
- 1-3 h ask_up reversion: EV rv k=3 +0.70 -> +0.13 (-81%; k=1 +0.20 -> +0.03, k=2 +0.40 -> +0.05); pooled +1.96 -> +1.63 (-17%).
- Last-hour bid_up: pooled k=3 +0.07 -> -0.03 (sign, both about zero); EV +1.56 -> +0.99 (-37%).
- Last-hour ask-fill drift j=1 EV +0.15 -> -0.18 (sign; 9 events; both within noise).
- Everything else moved less than a third (largest: bid reversal EV 16.9 -> 13.5, -20%; bid f<=3 EV 1-3 h 18.6 -> 15.9, -15%).
- The earlier note's "weak reversion in 1-3 h in every direction" holds pooled (all four +1.2 to +1.6c except bid_up +0.6) but not event-weighted: two of four directions are about zero or negative. The 12-29 closes were quiet AAA/diesel (1-3 h either-side moves 17% of pairs), which dilutes the EV cells. Last-hour ask_dn/bid_dn continuation, the 6-9% next-frame cross, 20%+ inside the touch and the negative mid drift after bid fills all stand at the same size.

## Looks counted (282; one parameter setting, none tuned, no tests printed)
By table: T0 14, T1a 16, T1a-day 6, T1a-interior 16, T1b ask 16, T1b bid 16, T1c 16, T1c-day 6, T2 12, T2-day 24, T2-series 56, T3a 16, T3a-day 12, T3a-series 28, T3b 16, T3b-day 12. Every row is a cut of series x bucket (0-1h, 1-3h) x cell x day. Eight T2 cells x 3 k horizons are inside the rows. Per-row ids are in the .out.txt.

## Not reproduced / caveats
The earlier 2-day output cannot be re-run alone (the script has no end date); instead all old per-day and single-event series rows match byte for byte. The earlier note's cross-check by separate code was not redone. Run-time effect: the 12-29 22:00Z closes (natgas, Brent, gold, silver) are not in the ledger yet. Fills are "touch crossed at the next frame": no queue, size or fee. 3 close days, 10 events: no edge is claimed.
