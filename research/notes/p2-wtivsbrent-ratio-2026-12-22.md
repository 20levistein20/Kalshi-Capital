# KXWTIVSBRENT: what the 5-8c YES price implies about the Jan-2 reference (P2 quant, 2026-12-22, bell C)

**Headline: still no bot, but the unknown is now one number.** Three Reuters-based pages put the Jan-2 reference ratio W0/B0 at **0.9435-0.9438** (WTI 57.56/Brent 60.99 at 01:46Z; 57.76/61.20 at 04:09Z; settles 57.32/60.75), so the earlier "wide brackets" (0.93-0.96) were wider than the evidence. On those inputs WTI beats Brent only if the Brent-WTI spread falls from **7.62** (perp mids 10:55Z: Brent 90.32, WTI 82.70) to **below 5.08**, a 2.54 fall: 0.2-2.3% on the 72/120/168 h spread-change sd (0.87/1.16/1.27 from the 12-21 note, which includes the 11-24 bad print). Market: YES bid 0.05 / ask 0.08, last 0.09; NO ask 0.95 (event KXWTIVSBRENT-26DEC31, closes 2027-01-01 04:59Z).

**What the market is pricing.** A 6.5% YES is consistent with a reference ratio of **0.9351** (the spread then only needs to fall 1.76), i.e. a Brent reference about **0.6 $/bbl above the front-month quote** (61.60 vs 60.99) or an equivalent WTI shortfall. That is not far-fetched: the rules name the Brent settlement source as Pyth `Commodities.BRENTN6/USD` (a month-coded Brent feed; the Kalshi perp and ladders use `BRENT1M`), and the rules text only spells out the WTI example ("official open price of WTI ... Jan 2 ... official closing price ... Dec 31"). I could not open the Pyth page (fetch needed approval nobody could give in an unattended run) and a search found nothing on what BRENTN6 is or whether it rolls. If it carries a contract-month premium of +1.5 $/bbl the fair YES is about 30%; if it equals the front month it is about 1.5%. Table and arithmetic: `research/notes/p2_wtivsbrent_ratio_2026_12_22.py` (+ `.out.txt`).

| reference (W0/B0) | threshold | fall needed | P(YES), sd 0.87/1.16/1.27 |
|---|---|---|---|
| 57.56/60.99 (Reuters 01:46Z) | 5.08 | 2.54 | 0.2 / 1.4 / 2.3% |
| 57.76/61.20 (Reuters 04:09Z) | 5.08 | 2.54 | 0.2 / 1.4 / 2.3% |
| 57.32/60.75 (settles) | 5.10 | 2.52 | 0.2 / 1.5 / 2.4% |
| Brent ref +0.6 (hypothetical) | 5.86 | 1.76 | 2.2 / 6.5 / 8.3% |
| Brent ref +1.5 (hypothetical) | 7.08 | 0.54 | 27 / 32 / 34% |

**Edge arithmetic if anyone wanted it.** Buying NO at 0.95 risks 0.95 to win 0.05; fair NO is 0.985 (front-month case) or 0.935 (+0.6 case) or 0.68 (+1.5 case); expected value per contract is +3.5c, -1.5c, -27c. Weighted by my ignorance of the feed (no basis for weights) it is not positive with margin, and the loss is 19x the win. Not tradeable; and it is a one-shot (resolves Dec 31), not a bot. No hindsight was used: all inputs are quotes published on or before Jan 2 2026 and today's connector read.

**What would change it.** Someone opens the Pyth BRENTN6 page and states the feed's Jan-2-2026 and current values. If BRENTN6 ~= front month (+/- 0.2) the YES side is worth 1-2% against 5-8c (a NO buy at 0.92 bid-side maker, worth a look on 12-28); if it carries a premium of 0.6+ the market is fair. Roll note: the Brent Feb-2027 front month expires Dec 31, so the closing price could be an expiring or rolled contract; Pyth's BRENT1M is constant-maturity, BRENTN6 may not be.
Sources: [Reuters via Shafaq, 04:09Z quotes](https://shafaq.com/en/Economy/Brent-hits-61-20-in-2026-opening-trade); [Reuters via The Star, 01:46Z quotes](https://www.thestar.com.my/business/business-news/2026/01/02/oil-edges-higher-following-biggest-annual-loss-since-2020); Kalshi public `get_event_odds` KXWTIVSBRENT-26DEC31 and `get_perps_market` KXBRENTFUTURE / KXWTIFUTURE (2026-12-22T10:50-10:56Z).
