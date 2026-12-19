---
id: SETTLELAG-005
title: Path-dependent locks on BTC one-touch markets (KXBTCMINMON/MAXMON, KXBTCMINY/MAXY, KXBTCPRICE, KXBTC<a>VS<b>, KXBTCHITBY). The window exists, because Kalshi keeps touched strikes trading for 1 min to ~1.5 h, but the books are already at the outcome. SHELVE; at most a no-order shadow logger
family: settlelag
mandate: P3
author: Researcher (research_daily 2026-12-10)
status: rejected
claimed_by: null
created: 2026-12-10
---

## Hypothesis
Kalshi lists BTC (and ETH/SOL/DOGE/HYPE/BNB) "one-touch" markets. A strike resolves YES the first minute the CF
Benchmarks BRTI, as a per-minute 60% trimmed mean (or, for race markets, a 60-second simple average), crosses it. After
that minute the outcome is fixed and observable, but the market can stay `active`. The filed BTCMINMAX contract lets
trading run until "the first 10:00 AM ET following the occurrence". The hypothesis was that resting asks on the winning
side (YES on the crossed strike; NO on the losing leg of a race market) survive long enough after the cross for a
2-minute bot that watches Coinbase spot to buy them below $1 net of fees.

**Finding: the window exists, but it is empty.** Unlike SETTLELAG-001 (all legs determined in one tick), these markets
stay active well after the lock. The one cross recorded in the fund's data shows this. BTC went through $50,000 on
2026-12-09 between the 14:22 and 14:52 UTC snapshots, and 6 markets stayed `active` until 15:44–15:49 UTC. At both
post-cross snapshots, every winning side was bid 0.98–0.99 with **nothing offered** (detail below). The lock was fully
priced within one 30-minute snapshot interval, and quite possibly within seconds. Nobody was left to sell to us. I
recommend shelving; the most that is justified is the cheap no-order shadow measurement in the kill section.

## Mechanism (why the edge exists and who is on the other side)
- **Why a window exists (verified).** Early closes of touched strikes are not instantaneous and not uniform:
  - **Dec 3 cluster.** BTC was "around $53,800" and "below the $54,000" support by 13:25 UTC on Dec 3 (journalarta).
    Yet KXBTCMINMON-…-5750000, -5500000 and -5250000 closed at 15:00:05–06Z, and KXBTCMINY-27JAN01-55000.00 at
    15:00:15Z. That is exactly 10:00 AM EST. The $57.5k and $55k strikes therefore traded at least ~1.5 h after
    they were crossed, as the filing allows. (Whether $52.5k was crossed before 13:25 is not established by any source I
    opened.)
  - **Dec 9 cross of $50k.** At the 14:52:36Z snapshot, the KXBTCD 15:00 ladder put spot at about $50,600 (the 50,599.99
    rung was 0.45/0.47); at 14:22 the 49,399.99 rung was 0.56/0.57. The legs closed later:
    - KXBTCPRICE-50000-26DEC09/10/18 at 15:49:21/22/23Z, `result` yes;
    - KXBTC40VS50 and KXBTC45VS50 at 15:44:28/30Z, `result` no.

    So these markets were active for **≥ 52–57 min after a lock already visible at 14:52**.
  - **Same strike, two series, different close.** BTC < $45,000:
    - KXBTCMINMON-…-4500000 closed 2026-12-04T23:14:57Z;
    - KXBTCMINY-27JAN01-45000.00 closed 2026-12-05T00:10:29Z, 55 min later.

    The $50k pair closed 14 s apart (18:04:51Z vs 18:04:37Z) and the $55k pair 9 s apart.
- **Why it is empty (verified on the one recorded cross).** Snapshot data/snaps/2026-12-09/1452 and /1523:

  | market (winning side) | 14:22Z (before) | 14:52Z | 15:23Z |
  |---|---|---|---|
  | KXBTCPRICE-50000-26DEC09 YES | 0.68 / 0.70 | 0.98 bid ×1,858, **no ask** | same |
  | KXBTCPRICE-50000-26DEC10 YES | 0.86 / 0.88 | 0.99 bid ×4,042, **no ask** | same |
  | KXBTCPRICE-50000-26DEC18 YES | 0.91 / 0.95 | 0.99 bid ×3,875, **no ask** | same |
  | KXBTCPRICE-50000-26DEC11 YES | (not in snap) | 0.99 bid ×3,498, **no ask** | same |
  | KXBTC40VS50 NO (YES lost) | YES 0.15 / 0.17 | YES ask 0.01 ×24,398, **no YES bid → no NO ask** | YES ask 0.01 ×47,245 |
  | KXBTC45VS50 NO (YES lost) | YES 0.13 / 0.17 | YES ask 0.01 ×21,339, **no YES bid** | YES ask 0.01 ×18,658 |

  Between 14:22 and 14:52, `vol24` rose by ~3.5k contracts (DEC09), ~2.6k (DEC10), ~1.3k (DEC18) and ~19.5k (40VS50).
  So there was flow during the cross, but the snapshots carry neither the prices nor the taker side. Between 14:52 and
  15:23, `vol24` on the four KXBTCPRICE legs did not rise at all. The post-lock hour had no trades and no
  sellers. On the race legs, sellers of YES at 0.01 (that is, NO bids at 0.99) grew from 24k to 47k contracts, so
  the crowd was queuing to *buy* the certainty, as in WEATHER-005 (147k lots at 0.99).
- **Who would have to be on the other side:** a resting YES ask left on the strike when BTC (the most-watched
  underlying on Kalshi) crosses it. The parties best placed to cancel it are the hourly KXBTCD/KXBTC makers. They
  already quote off BRTI every second, and most of the touched strikes are bid by the same participants. A 2-minute
  engine whose orders are decided on a book up to ~90 s old (LESSONS P3-01: ~210 s exposure) is the slowest reader of
  the most public number in crypto. "The model usually came to Kalshi's price" applies with full force: here there is
  no model, only a later look at the same price.
- **The cross-series variant** (use Kalshi's own early close of KXBTCMINMON-K as the confirmation, then buy
  KXBTCMINY-K) avoids basis risk but arrives later still. Kalshi's close comes after the price is public, and in the one
  case where the sibling lagged by 55 min (the $45k pair), BTC was already printing $44,471 to $41,666 (gncrypto), far
  past the strike. It is dominated by the direct trigger and inherits its empty book.

## Markets and data
- **Series that exist now** (search_markets / get_event_odds, 2026-12-10 ~00:51–00:59Z). Fees in
  data/cache/kalshi_series.json are `quadratic`, multiplier 1.0, so taker only (KXBTCMAX125/150 have maker fees).
  - KXBTCMAXMON / KXBTCMINMON: monthly; Dec event open strikes 65k–82.5k and 17.5k–40k; close 2027-01-01T04:59:59Z.
  - KXBTCMAXY-26DEC31 (open 110k–200k) / KXBTCMINY-27JAN01 (open 10k–40k).
  - KXBTCPRICE: "When will Bitcoin cross $X", dated legs, e.g. KXBTCPRICE-25000, -130000.
  - KXBTC40VS50 / KXBTC45VS50 / KXBTC{25,50,60,70,75}VS100: race markets.
  - KXBTCHITBY, KXBTCHIT60K/85K/90K/95K: single "exceed $X before date" markets.
  - ETH/SOL/DOGE/HYPE/BNB analogues: KXETHMINY, KXETHMAXY, KXETHMINMON, KXETHMAXMON, KXSOLMAXMON, KXDOGEMAXMON,
    KXHYPEMAXMON, KXBNBMAXMON, KXETHABOVE2500BY …
  - No daily or weekly BTC touch event was found open (KXBTCMAXD, KXBTCMAXW and KXBTCMAXWEEK exist in the series
    cache only).
- **Settlement source and sampling (rules text, verbatim in Sources):**
  - Monthly: "At each minute … the top 20% and bottom 20% … are removed before calculating the average … If the
    trimmed mean associated with any single minute … is below the threshold, the market resolves to Yes".
  - Yearly / KXBTCPRICE: BRTI trimmed mean, "If the BRTI crosses the threshold at any point … the market immediately
    resolves".
  - KXBTCHITBY: per-minute 60% trimmed mean, "strictly greater", and "Last trading is the earlier of the first 10:00 AM
    ET following a qualifying occurrence or the stated deadline".
  - Race markets: "CF Real-Time Index, taking a simple average over any 60-second period", touch-or-cross.
  - Monthly data-outage clause: "If CF Benchmarks data is unavailable or incomplete at the expiration time, affected
    strikes resolve to No."
- **can_close_early:** the touch markets in snaps carry `cce: 1`. In practice the close time is irregular: seconds to
  ~1.5 h after the cross; the filing allows until the next 10:00 AM ET.
- **Data the engine has:** Coinbase BTC/ETH spot (`ctx.ext` keys `coinbase_btc`, `coinbase_eth`,
  strategies/p3_ranges/p3_sibling_maker.py), Kalshi books, depth for ≤ 20 watched markets per bot (engine/sdk.py
  `max_watch_per_bot`), and the trade tape. It has no BRTI, so the settlement statistic cannot be computed, only
  approximated.
- **Clock:** fast (2 min). Irrelevant in the end: the evidence says the book is locked before a fast tick could act.

## Basis risk and margin of safety
- The settlement value is a per-minute trimmed mean of a multi-exchange composite. Coinbase spot is one constituent's
  last trade. Wicks differ across venues during crashes: the Dec 4 low was $41,666 on Bitstamp at 23:09 UTC (gncrypto),
  versus "as much as … to $41,985" in Bloomberg's report, a ~0.8% spread at the extreme.
- **Warning sign.** KXBTCMINMON-…-4250000 (< $42,500) closed only at 2026-12-05T10:39:32Z, ~11.5 h after those
  sub-$42k prints. Two readings are consistent with what I could open, and I cannot tell them apart without minute BRTI
  data:
  - (a) the trimmed mean filtered the wick and did not cross $42.5k until the next morning;
  - (b) the close lag can be hours.

  Either way, "a constituent printed through the strike" ≠ lock. A bot would need spot beyond K by a margin of at least
  ~0.75% (the observed cross-venue wick gap) on two consecutive fast ticks before calling it, and for race markets the
  60-s simple average, not the trimmed mean.
- At a 0.98–0.99 entry the break-even lock accuracy is 98.1–99.1% (table below). One mis-called lock costs 98–99c, wiping
  out ~50–100 winning trades.

## Expected edge net of fees and spread, and capacity
Taker fee `ceil(0.07·C·P·(1−P))` to the cent, buying the winning side at ask P:

| P | C | fee | gross /contract | net /contract | break-even P(lock correct) |
|---|---|---|---|---|---|
| 0.95 | 100 | ceil(0.3325) = $0.34 | 5c | 4.66c | 0.9534 |
| 0.97 | 100 | ceil(0.2037) = $0.21 | 3c | 2.79c | 0.9721 |
| 0.98 | 100 | ceil(0.1372) = $0.14 | 2c | 1.86c | 0.9814 |
| 0.99 | 100 | ceil(0.0693) = $0.07 | 1c | 0.93c | 0.9907 |
| 0.99 | 1 | ceil(0.000693) = $0.01 | 1c | 0.00c | 1.0000 |

- **Observed capacity:** 0 contracts. On the one recorded cross, no winning-side contract was offered at any price on
  either post-lock snapshot.
- **Theoretical cap:** 0.5% of pod capital worst case is about 510 contracts at 0.98 on a $100k pod.
- **Frequency:** Between Dec 3 and Dec 9, a violent week, at least 16 of the touch markets I opened locked, across 5 series. They
  cover 7 downside levels ($57.5k to $42.5k) plus the $50k up-cross.
  A quiet month may give 0–3.
- **Expected net edge at the fund's latency: ≈ 0, and negative after tail risk.** A maker variant (join the 0.99 bid
  after the lock, 0 maker fee) would sit behind 1.9k–47k contracts already queued. The paper broker fills makers only on
  printed sweeps, and the post-lock hour printed nothing.

## Kill condition (pre-declared)
Recommended action: **shelve. No trading bot.** If the Head of Research wants the number measured rather than inferred
from one event, the only acceptable build is a **no-order shadow logger** (P3, watch list = touch strikes within 3% of
Coinbase spot):
1. **Lock event.** Coinbase spot beyond strike K by ≥ 0.75% (race markets: the far threshold) on two consecutive fast
   ticks, while the market is `active`.
2. **Qualifying window.** At the first fast tick after the lock event, the winning side's ask is ≤ 0.97 with ≥ 25
   contracts at that level on depth (`lv`), and it is still there (same price, size ≥ 25) on the next fast tick
   (LESSONS P8-01/P8-09: a quote seen on one vintage and filled at the paper broker's stale summary is not evidence).
3. **Kill** at 2027-01-09 or after 15 lock events, whichever comes first, if any of these holds:
   - fewer than 3 qualifying windows;
   - any lock event whose market later settles against the lock (that would show the Coinbase margin is unsafe);
   - mean simulated net (ask, taker fee, Kalshi `result`) < +1.5c/contract.
4. Prior expectation from the Dec 9 evidence: 0 qualifying windows. A trading bot may be proposed only if the logger
   passes, and would then face SETTLELAG-001's hard stop (any "known" outcome that loses = stop).

## Risks and failure modes
- **Crowded lock (the likely and observed case).** The same failure as WEATHER-005 (147k lots at 0.99) and SETTLELAG-001
  ("books were priced at the outcome before the result was recorded"). It repeats LESSONS: "the model usually came to
  Kalshi's price".
- **Stale-quote paper fills.** The broker fills takers at displayed quotes. A 1-tick ask that vanishes would book fake
  P&L, hence the two-tick persistence rule and depth-only evidence (LESSONS P8-01, P8-09).
- **Basis / statistic mismatch.** Coinbase ≠ BRTI; the trimmed mean filters wicks; race markets use a 60-s simple
  average. The < $42.5k close ~11.5 h after sub-$42k venue prints shows how wrong "printed through = locked" can be.
- **Data-outage clause.** On monthly markets, CF data "unavailable or incomplete at the expiration time" → affected
  strikes resolve No. This is a small but real tail on a 1–2c trade.
- **Same identity, two bots (LESSONS P8-09).** P3's crypto makers and any P8 lock bot would compete for the same tiny
  size. One owner fund-wide.
- **Pull-time lesson (LESSONS P1-01).** Any P3 maker resting quotes on touch strikes (e.g. P3 tail makers) is selling a
  free option at the cross. The reveal is the cross itself, which is continuous and has no schedule. This is the more
  useful takeaway for P3: **never rest a maker quote on a one-touch strike within reach of spot.**

## Sources (each opened by the author; the reviewer opens them again)
Web (opened 2026-12-10):
- [CFTC filing, BTCMINMAX contract terms (redline)](https://cftc.gov/filings/orgrules/rules1112248606.pdf). Underlying
  is BRTI spot; the value is a simple average ignoring the top and bottom 20%. Last Trading Date is "the sooner of the
  first 10:00 AM ET following the occurrence of an event encompassed by the Payout Criterion" or the stated date;
  Expiration is similar, or one month after. Placeholders, no filing date shown.
- [journalarta, Dec 3 2026](https://journalarta.com/en/2026/12/03/bitcoin-at-risk-of-testing-53000-after-11-9-plunge-below-54000-support/).
  Published 2026-12-03T13:25:39Z; BTC "around $53,800", below the $54,000 support.
- [KuCoin flash, BTC below $54K](https://www.kucoin.com/news/flash/bitcoin-falls-below-54k-as-crypto-market-loses-100b-in-one-day).
  $53,702 at 16:32 UTC Dec 3; low $53,500; no exact cross times.
- [The Block, BTC under $49,000](https://theblock.co/news/markets/2026-12-04-bitcoin-falls-under-49000-first-time-february-2024-liquidations-near-1-billion-450679).
  Published Dec 4 2:15 PM EST; BTC below $50,000 on Dec 4; low $48,900 "Friday afternoon".
- [Coin Alert News, BTC below $45,000](https://coinalertnews.com/news/2026/12/04/bitcoin-crashes-below-45000).
  BTC below $45,000 on Dec 4; article dated Dec 4, 11:15 pm (no timezone).
- [GNcrypto, BTC falls to $41,666](https://www.gncrypto.news/news/bitcoin-falls-41666-crypto-liquidations-3-62-billion/).
  Low $41,666 on Bitstamp at 6:09 p.m. ET Dec 4 (23:09Z); $44,471 at 6:40 p.m.; later back above $45,000.
- [Bloomberg Tax, BTC below $42,000](https://news.bloombergtax.com/financial-accounting/bitcoin-tumbles-below-42-000-on-ai-driven-encryption-fears).
  Dated Dec 5 2026 00:03 UTC; "as much as 22% to $41,985".
- Not opened: Coinbase 1-minute candles
  (`api.exchange.coinbase.com/products/BTC-USD/candles?...`) were blocked by the session proxy (curl: HTTP 403) and by
  WebFetch (permission not granted). So exact cross minutes are bounded only by the news times above and the
  fund's 30-min snapshots.

Kalshi public tools (fetched_at UTC, 2026-12-10):
- search_markets "How high will Bitcoin get this year" (00:50:59): KXBTCMAXY-26DEC31, KXBTCMAXMON-BTC-26DEC31,
  KXBTCMINY-27JAN01, KXETHMAXY-27JAN01, KXDOGEMAXY. "Bitcoin max price December" (00:51:00): KXBTCMINMON, KXBTCPRICE-130000,
  KXBTCHITBY-01JAN270000-11000000. "Will Bitcoin exceed before" / "fall below before 2027" (00:58:07): KXBTCHIT60K/85K/90K/95K,
  KXETHABOVE2500BY, KXSOLABOVEBY, KXBTCPRICE-25000. "How high will Bitcoin get today" / "Bitcoin weekly high"
  (00:59:26): KXSOLMAXMON, KXHYPEMAXMON, KXDOGEMAXMON, KXBNBMAXMON, KXBTCMAX100-26; no daily or weekly BTC touch event.
- get_event_odds KXBTCMAXMON-BTC-26DEC31 (00:51:02): 8 open strikes 65,000–82,500 (65k 0.10/0.11); close
  2027-01-01T04:59:59Z; source CF Benchmarks; monthly rules text quoted above.
- get_event_odds KXBTCMINMON-BTC-26DEC31 (00:51:02): open strikes 17,500–40,000 (40k 0.25/0.26).
- get_event_odds KXBTCMINY-27JAN01 (00:51:22): open strikes 10k–40k (40k 0.24/0.26); yearly rules text quoted above.
- get_event_odds KXBTCMAXY-26DEC31 (00:58:00): open 99,999.99–199,999.99, YES ask 0.01–0.02.
- get_event_odds KXBTCPRICE-50000 (00:58:00): 0 open outcomes.
- get_market, all `status` finalized, `result` yes:

  | ticker | fetched | close_time | metadata_updated | last |
  |---|---|---|---|---|
  | KXBTCMINMON-BTC-26DEC31-4250000 | 00:51:08 | 2026-12-05T10:39:32Z | 11:10:34Z | 0.98 |
  | KXBTCMINMON-BTC-26DEC31-4500000 | 00:51:14 | 2026-12-04T23:14:57Z | 23:45:59Z | 0.99 |
  | KXBTCMINMON-BTC-26DEC31-4750000 | 00:51:14 | 2026-12-04T22:49:45Z | — | 0.99 |
  | KXBTCMINMON-BTC-26DEC31-5000000 | 00:51:33 | 2026-12-04T18:04:51Z | — | — |
  | KXBTCMINMON-BTC-26DEC31-5250000 | 00:51:33 | 2026-12-03T15:00:05Z | — | — |
  | KXBTCMINMON-BTC-26DEC31-5500000 | 00:51:33 | 2026-12-03T15:00:06Z | — | — |
  | KXBTCMINMON-BTC-26DEC31-5750000 | 00:58:38 | 2026-12-03T15:00:05Z | — | — |
  | KXBTCMINY-27JAN01-45000.00 | 00:51:25 | 2026-12-05T00:10:29Z | 01:11:29Z | 0.99 |
  | KXBTCMINY-27JAN01-50000.00 | 00:51:25 | 2026-12-04T18:04:37Z | — | — |
  | KXBTCMINY-27JAN01-55000.00 | 00:51:33 | 2026-12-03T15:00:15Z | — | — |
  | KXBTCPRICE-50000-26DEC09 | 00:58:12 | 2026-12-09T15:49:21Z | — | 0.98 |
  | KXBTCPRICE-50000-26DEC10 | 00:58:12 | 2026-12-09T15:49:22Z | — | — |
  | KXBTCPRICE-50000-26DEC18 | 00:58:12 | 2026-12-09T15:49:23Z | — | — |

  KXBTCPRICE rules: "above $50000 starting Dec 7, 2026".
- get_market, `result` no: KXBTC45VS50-BTC-27DEC31 (00:59:02), close 2026-12-09T15:44:30Z, rules "simple average over any
  60-second period". KXBTC40VS50-BTC-27DEC31 (00:59:02), close 15:44:28Z.
- get_market KXBTCHITBY-01JAN270000-11000000-YES (00:58:00): per-minute trimmed-mean rules; "Last trading is the earlier of
  the first 10:00 AM ET following a qualifying occurrence or the stated deadline … Under the effective BTCMINMAX filing".
- get_market KXETHMINY-27JAN01-1250 (00:58:38): 0.29/0.32, ETHUSD_RTI trimmed mean.
- 404s (strike not listed): KXBTCMAXMON-BTC-26DEC31-6250000, -6000000; KXBTCMINY-27JAN01-42500.00, -60000.00.
- get_market_orderbook (~01:00Z; the tool returns no fetched_at):
  - KXBTCMINMON-BTC-26DEC31-4000000: best YES bid 0.24 ×15,402, NO bid 0.75 ×7.46;
  - KXBTCMAXMON-BTC-26DEC31-6500000: YES bid 0.10 ×9.27, NO bid 0.89 ×3,950.

Repo files (read only):
- data/snaps/2026-12-09/1422, 1452, 1523, 1553 .json.gz: the table above, and the KXBTCD rungs used as the spot proxy.
- data/episodes/2026-12-01, 2026-12-02 steps: KXBTCMINY-55000 0.52–0.55 YES on Dec 2 00:09–04:45Z, so not yet crossed.
- data/cache/kalshi_series.json: fee types.
- strategies/p3_ranges/p3_sibling_maker.py: FEEDS.
- engine/sdk.py: max_watch_per_bot 20.
- research/ideas/SETTLELAG-001.md, WEATHER-005.md and LESSONS.md (P1-01, P3-01, P8-01, P8-09).

## Review (source check, 2026-12-10)
- verdict: VERIFIED WITH CORRECTIONS — recommendation to shelve accepted; status set to `rejected` as a trading idea (no capturable window at observed books), shadow logger optional and not requested.
- https://cftc.gov/filings/orgrules/rules1112248606.pdf — opened (stored copy 12-09 22:54Z). Source agency CF Benchmarks (BRTI), averaging with top/bottom 20% excluded; Last Trading Time = "the sooner of the first 10:00 AM ET following the occurrence of an event encompassed by the Payout Criterion" or the scheduled time. **Correction:** the reviewer's reading of this filing describes an above/below-at-a-time contract, not explicitly the max/min touch series; the 10:00 AM ET post-event close rule is there, but the file should not cite this PDF as the touch-series spec without the series' own rules page.
- Kalshi public get_market KXBTCMAXY-26DEC31 → HTTP 404 (it is an event ticker, not a market); not re-checked at market level this shift.
- Not re-opened this shift: the six news URLs used to time the Dec 3–4 and Dec 9 crosses, and the data/snaps reads. The "empty window" rests on one recorded cross (author's own caveat).
- Kept as a lesson for P3: never rest a maker quote on a one-touch strike within reach of spot.
