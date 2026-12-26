# P6: the two crossed-barrier rungs the desk does not hold (gold T3600, silver T43-T47), 2026-12-26 23:3xZ, quant P6

Reads only: public connector `get_market` / `get_market_orderbook` at 23:29Z, `engine.panel.prints` and `panel.perp_candles`, recorded frames 12-19 to 12-26. Nothing under `data/`, `engine/`, `fund/`, `scripts/`, `tests/` touched. No subagent: nothing here is testable on the ledger before the 12-31 settle.

## 1. Gold T3600 is as certain as T3650 by the settlement source's own prints (not in the earlier notes)
- Rules (23:29Z): YES if any Pyth one-minute close is strictly below 3,600 after 12-09 22:20Z, feed 3712, same text as T3650.
- Primary prints inside the window, both below 3,600: `KXGOLDD-26DEC2217` (12-22 22:00Z) **3,599.44**; `KXGOLDEVENT-23DEC260930` (12-23 14:30Z) **3,578.05**. The perp's hourly close reached 3,572.70 (12-22 13:00Z). The first is 0.56 under the line, the second 21.95; the D ladder's feed is not named in its rules text (silver note), so the tie is the perp-ref = print equality seen for gold, not a stated fact.
- Why P6-05 does not hold it: its rule needs an hourly perp close 1.0% beyond the strike (3,564); the lowest close, 3,572.70, is 0.76% beyond. The bot reads no prints, so the margin rule, not the evidence, excludes T3600.

## 2. The 0.35-0.50 YES bids on T3600 are not information
Book at 23:29Z: YES bids 0.01 x50000, 0.45 x25, 0.46 x1; no NO bid, no ask. Since 12-22 14:42Z the ask is gone and the best bid has wandered 0.02-0.92 on 1-lot to 49-lot sizes, yet every trade after the crossing printed 0.93-0.99 (`last` 0.98 at 12-22 13:08Z, 0.99 at 14:42Z, 0.94 at 12-23 14:12Z, 0.93 at 12-24 08:05Z, 0.99 at 12-24 14:12Z). The low bids are resting junk or a bait; nobody has sold YES below 0.93 in the ledger. This closes the "T3600 unexplained" item of the 12-25 note as: stale fringe bids, not a signal that the rung may fail.

## 3. What a 0.96 bid on T3600 would have caught (arithmetic from the flow note, side guesses are guesses)
Volume steps after the crossing: 2.0, 2.0, 1.5, 1.0, 2.0 contracts = 8.5 in about 4.0 days. Steps that printed below 0.96 (a bid at 0.96 or above would be hit): 12-23 14:12Z (0.94, 1.5) and 12-24 08:05Z (0.93, 1.0) = 2.5 contracts, gain 2.5 x about 0.035 = **about $0.09**. Capacity is cents; this is not a seat and not a bot.

## 4. Silver T43-T47: same state, still no seat
Perp hourly closes 40.80 (12-23), KXSILVERD prints 41.58 (12-22) and 42.11 (12-23), KXSILVEREVENT 40.758 (12-23 14:30Z): all five strikes crossed by 5% to 13% margins. Bids 0.95 x200 on T43-T47, no ask, 0 volume on all five (0 steps in the frame sample). T41 (below 40.80 hourly close, wick 40.711): YES bid 0.30 x25, last 0.49, OI 8.16; the 40.758 print sits 0.24 under it, so T41 is probably crossed too but only by a print whose feed is unnamed. The binding gap is unchanged: barrier text names `Metal.Index.SILVER/USD` feed 3154, the perp names `Metal.XAG/USD`, and the silver perp `ref` is frozen (about 53 h). Nothing to add to the 12-26 15:50Z note; the first silver settle decides it.

## Verdict
No edge to build: the only certain-YES rungs left are held (T3650-T3800) or have no counterparty (T3600 flow about 2 contracts a day at 0.93-0.99; silver zero). Seat nothing. Retest after 2027-01-01, when the first LOWM results exist.
