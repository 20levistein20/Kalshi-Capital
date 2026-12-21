# KXWTIVSBRENT (WTI vs Brent 2026 return) priced off the spread, 2026-12-21 (P2 quant)

**Headline: no tradable edge proven; do not build a bot.** Market 5c bid / 8c ask YES ("WTI outperforms"), last 9c, resolves 2026-12-31 (about 7 trading days left). The market asks whether the Brent-WTI spread falls below a threshold by the year-end close.

**Mechanics.** WTI beats Brent iff `W_T/W0 > B_T/B0`, i.e. spread_T < (1 - W0/B0) x B_T. Reference prices are the *official Jan-2-2026 opens*, which I could not read; I used the Jan-2 settlements reported by Reuters (WTI 57.32, Brent 60.75; Dec-31 implied 57.42/60.85) and two wide brackets. Sources: streetinsider/Reuters and nationthailand pages for 2026-01-02 (WebFetch).

| reference (W0/B0) | WTI YTD | Brent YTD | spread must fall below | now 7.87 (perp candle) | gap |
|---|---|---|---|---|---|
| 57.32/60.75 | +41.6% | +46.6% | 5.03 | 7.87 | 2.84 |
| 57.42/60.85 | +41.4% | +46.3% | 5.02 | 7.87 | 2.85 |
| 57.0/61.2 (wide) | +42.4% | +45.5% | 6.11 | 7.87 | 1.76 |
| 58.0/60.5 (wide) | +40.0% | +47.2% | 3.68 | 7.87 | 4.19 |

Spread-change distribution (30 days of hourly perp candles, includes the 11-24 bad print): sd of the 72/120/168-hour change 0.87/1.16/1.27 $/bbl, worst fall -1.40/-1.93/-1.96, never reached -2.0. A fall of 2.8 is 2.2-3.0 sd on those windows (Gaussian tail 0.1-1.4%); the wide-low reference needs 1.76 (about 1.4 sd, ~8%). So the 5-8c market lies inside the range my model cannot pin down (the Jan-2 opens) and above the central estimate (about 1-2%).

**Why not trade it.** (1) The one input that decides the answer, the official Jan-2 opens, is unverified (+-1.1 $/bbl on the threshold per 1% of ratio). (2) Roll risk I cannot price: the Brent Feb-2027 contract expires 2026-12-31, so "closing price" may be the expiring contract or a rolled one; Feb/Mar spread under backwardation changes the answer. (3) Edge arithmetic: selling YES at 0.92-0.95 NO risks 0.95 to win 0.05; at p = 2% that is +2c/contract, fee 0.07 x 0.05 x 0.95 = 0.3c; a 0.5% market-loss cap ($500) buys about 526 contracts, +$10 expected, with a 1-in-30 tail. (4) The idle rule and a Dec-31 expiry make it a one-shot, not a bot.
Script: `research/notes/p2_wtivsbrent_fair.py`, output beside it. Public Kalshi reads only (get_market).

**What would change this:** the official Jan-2 opens (ICE/Pyth) and the market's settlement-contract wording on the Brent roll; with both, a NO-side maker quote is worth a look on 12-28 if the YES bid is still 5c+.
