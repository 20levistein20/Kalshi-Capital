# The last-hour shoulder, series by series (2026-12-26, Fable improvement run)

Backlog item 4 of `ops/IMPROVE/LOG.md` asked whether P3's natgas lead (LADDERFAIR-321: buy NO on the rungs priced
10-25c in the last hour before a daily close) is a natgas fact or a fund-wide one. This note answers it with the new
`scripts/cell.py` (one command per cell; outputs beside this file). Nothing here is a seat.

## Commands (each runs in about 6 s; byte-reproducible on the same data)
```
python3 scripts/cell.py --series KXNATGASD,KXBRENTD,KXGOLDD,KXSILVERD,KXCOPPERD --placebo KXWTI \
    --band 10-25 --side no --tried 12 --out research/notes/last-hour-shoulder-2026-12-26.cell.md
python3 scripts/cell.py --series KXNATGASD --placebo KXWTI --band 10-25 --side no --tried 12 \
    --out research/notes/last-hour-shoulder-2026-12-26.natgas.cell.md
```
Data: Kalshi's hourly candle closes, 2026-09-22 to 2026-12-19 (the closing bid and ask of each hour, size unknown),
scored against `panel.outcomes`. One observation per rung at the last candle 0.5-1.5 h before the market's own
close; net of the taker fee; nested rungs one bet; events sharing a close day one day.

## What it shows
1. **Natgas is a real lead and it is narrow.** KXNATGASD, YES mid 10-25c, the candle one hour before the close: 35
   events, 70 rungs, YES hit 1%, **+12.39c a contract, t 12.2, one losing event (-19.8c), halves +12.32c and
   +12.45c**. One hour earlier the same cell earns +1.69c (t 0.36); three and six hours out it loses (-4.76c,
   -3.19c). So the claim is about the LAST hourly quote, not "the last two hours".
2. **It is one-sided on natgas.** The mirror cell (buy YES on the 75-90c rungs, same frame) earns +1.58c, t 0.30,
   5 losing events of 37, and its two halves have opposite signs. A ladder that was simply too wide would pay on
   both sides. What the data support is narrower: the upper rungs are overpriced in the last hour (a longshot
   premium, a small upward bias of the ladder's centre against the print, or both). The cause is not shown.
3. **It is not yet a fund-wide edge.** Same cell, same hour, by event: Brent +9.96c (t 2.76, 28 events, 1 loss of
   -85.9c), gold +6.61c (t 1.19), silver +5.88c (t 0.94), copper +2.21c (t 0.28, first half negative). All four
   have the right sign and only Brent clears t 2. Pooled by close day WITHOUT natgas: +4.76c, t 1.20 over 47 days,
   "not told apart from luck". With natgas the pool is +8.41c, t 3.91 over 49 days, 6 losing days, both halves
   +8.4c: that t is natgas's. Item 4's bar was "holds on 3+ series". It holds on two.
4. **The placebo behaves like one.** KXWTI, which settles on the 2:30 PM ET settlement price inside the busiest
   half hour of the session instead of the 5:00 PM ET minute: -2.45c (t -0.32), YES hit 17% against a 16.6c mid,
   i.e. calibrated. The same code and the same candle stamps on a ladder with a different clock find nothing,
   which argues against a time-stamp or selection artefact in the candles and for something about the 5 PM close.
5. **The quote exists in size on the recorded books.** The engine's own frames (12-19 on, real depth): 4 events
   on 2 close days in the pool of five, every rung with **500 contracts displayed** at the price a NO buyer pays
   (history mode assumes 20; the paper engine fills half of what is shown). Two days say the size is there. They
   say nothing about whether it pays.

## Sensitivity (all looked at in this run; they are the 12 in `--tried`)
| variant (pool of five unless said) | close days | net / day | t | note |
|---|---|---|---|---|
| spread at most 5c (the bot's rule) | 49 | +8.41c | 3.91 | the headline |
| spread at most 8c | 49 | +8.05c | 3.56 | natgas alone falls to +9.59c, t 3.37: one more event, a -84c loss on a 5-8c spread |
| spread at most 3c | 45 | +9.46c | 4.14 | natgas 15 events, none lost |
| YES mid 25-50c, NO | 48 | +6.37c | 1.24 | 16 losing days; natgas +13.2c, t 2.16 with 10 losing events of 36 |
| YES mid 0-10c, NO | 51 | +1.71c | 3.15 | pennies: 2 losing days, copper lost -98c twice; natgas, Brent, gold, silver never lost |
| natgas alone | 35 | +12.39c | 12.2 | 1 losing day |
| the four others alone | 47 | +4.76c | 1.20 | mirror +6.01c, t 1.83: for these four both sides are mildly positive |
| KXAAAGASD + KXDIESELD (not market-price ladders) | 40 | +6.32c | 1.54 | same sign, a different mechanism |

Two things in that table deserve a sentence each. The natgas t of 12 is what a short-tail book looks like before
its loss: widening the spread filter by 3c admits one event that loses 84c and the t drops to 3.4, still positive
in both halves. And for Brent, gold, silver and copper the last hour pays a little on BOTH sides (cell +4.8c,
mirror +6.0c), which is the shape a width error would have; neither is told apart from luck on its own.

## What it does not show
- Size and repeatability. Every history number is one closing quote an hour with unknown depth. Two recorded days.
- A cause. "The 5 PM ET hour is quiet" (LADDERFAIR-111, -320: hourly vol 0.4-0.6x average at 21-22Z for crude;
  natgas last two hours 0.77) fits the 5 PM series and the WTI placebo; it does not explain why natgas is one-sided.
- Independence. Five ladders on one close day are about 2.2 independent bets (LADDERFAIR-320), which is why every
  pooled row here is by close day. 35 natgas days in one regime (October to December) is one season.
- An unbiased search. The natgas cell was named by a scan of 652 tests (it clears that scan's Bonferroni bar,
  3.95, by event) and I then looked at 12 variants around it. The pooled t of 3.91 would not clear that bar.
- Seen in passing, NOT tested and to be counted as a 13th look by whoever picks it up: natgas at 6 h, buy YES on
  the 75-90c rungs, +10.36c, t 3.45 over 35 days, while the upper side loses at that horizon.

## What follows
- **P3 (natgas):** `strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py` is the gated file narrowed to this: 10-25c,
  window ending 1.25 h before the close, and a kill rule that tests the claim (see pods/P3/NOTES.md, READY TO SEAT).
  `backtest.py --mode history`: 36 fills on 29 close days, 28 won, 1 lost, t 4.49, out-of-sample half positive.
- **P1 (Brent):** the only other series that clears t 2 (28 events, one loss). A lead worth a pre-registered bot of
  the desk's own; 20 more closes decide it.
- **P6, P7 (gold, silver, copper):** right sign, not told apart from luck. Record; do not build on this alone.
- **Head of Research:** re-run the first command weekly. If the four-series pool (no natgas) reaches t 2 with both
  halves positive it becomes a shared edge; if natgas's forward events lose 3 of 10 the lead is dead.
