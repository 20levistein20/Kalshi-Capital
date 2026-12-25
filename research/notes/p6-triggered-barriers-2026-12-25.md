# P6: metals path markets whose barrier is already crossed (2026-12-25, quant P6, bell B)
Script: research/notes/code/p6_triggered_barriers.py (reads data/ only; rerun with `python3 -I`). Idea: TRIGBARRIER-611.

## Finding (measured)
- Rules (public get_market, KXGOLDLOWM-31DEC26-T3650, fetched 12-25 04:28Z): YES if any 1-minute Pyth gold close is strictly below K after 5:20 PM ET Dec 9 and before 12 AM ET Jan 1. Snapshot `open` = 1796854800 = Dec 9 22:20Z, the window start.
- Primary-source check without the perp: KXGOLDD-26DEC2217 T3600 and T3650 are both finalized `no` (public get_market), so the Pyth 5 PM ET close on 12-22 was at or below 3600, inside the window and below 3650 and 3800. LOWM T3650 and T3800 are therefore certain YES.
- Perp hourly closes confirm the path: min close 3572.70 (12-22 13:00Z), 0.76% under 3600, 2.1% under 3650, 6% under 3800; many closes under 3650 on 12-16, 12-21 to 12-23.
- Quotes at snapshot 12-25 04:00Z: T3650 YES bid 0.95 x 200, no ask; T3800 YES bid 0.95 x 200, no ask; T3600 YES bid 0.11 x 26, no ask. vol24 on T3650 89.95.
- Other metals path markets in the snapshot: HIGHM gold T3850/T3900 not crossed (max hourly close 3829.70, wick 3843.50); palladium HIGHM T950 crossed by a close of 950.70 (0.07% margin) and quoted 0.95/0.99, no edge after fee.

## Not shown
- No fill has ever been seen: the ledger has 0 trade prints on any HIGHM/LOWM market, so the backtester cannot fill a maker bid there (see idea file, Gate and backtest). Capacity at 90 contracts a day and 2-4c a contract is a few dollars a day.
- T3600 (YES bid 0.11) is unexplained: a stale low bid on a near-certain YES, or a resolution detail the rules text does not show. The bot skips it at its default 1.0% margin.
- This is a rules read, not a forecast: the first live evidence is a fill and the 12-31 settlement. n = 1 event per strike.
