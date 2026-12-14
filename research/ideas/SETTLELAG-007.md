---
id: SETTLELAG-007
title: NFL season-futures clinch/elimination lag (KXNFLPLAYOFF, division winners, conference champs, KXSB, KXNFLSEED, KXNFLPLAYOFFHOST, KXNFLDIVISIONQUAL, KXNFLPLAYOFFC, KXNFLMATCHUP). The window is real (about 2 h to about 2 days from the deciding game to Kalshi's batch close), but every dependent series closes in the same batch, the engine has no clinch feed, and the decided legs are already at the floor. Measurement only, prior no edge, recommend SHELVE
family: settlelag
mandate: P6, P8
author: "Researcher (Opus), research_daily 2026-12-14"
status: rejected
claimed_by: null
created: 2026-12-14
---

## Verdict first
**Measured negative. Recommend shelving. At most, run the cheap no-order check in the kill section on the two live cases
this week.**

This is a new settlelag class. No earlier file covers it:
- SETTLELAG-006 covers win ladders decided by **one** game result.
- STRUCTARB-004 covers static implication arbs between **live** futures legs.

This class is the **season state**: a team is eliminated from, or clinches, a playoff spot, a division or a seed. That
fixes a whole family of season-futures legs across at least nine series, while every one of them stays `active` until
Kalshi's operator closes it.

What today's reads show:
1. **The window exists and is longer than 006's.**
   - ATL and NO lost on Dec 13. Their game markets were at a 0.01 YES ask by the 20:05Z (ATL) and 21:05Z (NO) ledger
     snapshots. Their playoff legs closed at **2026-12-14T00:00:01Z**, 3–4 h later.
   - SF's game was at a 0.99 bid with no ask by 00:07Z. KXNFLPLAYOFF-27-SF closed YES at **01:59:52Z**, about 2 h later.
   - TEN, LAC and MIA closed at **2026-12-07T21:10:52Z**, a Monday afternoon.
   - ARI closed at **2026-12-09T22:00:27Z**, a Wednesday.
2. **Kalshi closes all dependent legs in one batch, so no Kalshi field leads.**
   - For NO, eight legs in seven series closed between **00:00:01Z and 00:00:04Z**: KXNFLPLAYOFF, KXNFLNFCSOUTH,
     KXNFLNFCCHAMP, KXSB, KXNFLMATCHUP-27SB-BUFNO, KXNFLSEED NFC4/NFC7 and KXNFLPLAYOFFHOST.
   - For ARI, the playoff leg closed at 22:00:27Z and KXNFLDIVISIONQUAL-27NFCWEST-4 at 22:00:29Z.
   - So `ctx.settled` (Kalshi's own `result`) arrives for every dependent leg at the same moment. It can never be the
     trigger for another leg, which is what killed SETTLELAG-001 trigger 1 ("all legs determined in the same tick").
3. **The engine has no feed that sees elimination or clinching.**
   - `engine/adapters/ext.py` and DATA_SOURCES.md list only Kalshi, Coinbase, Deribit and NWS. There is no standings
     or clinch source.
   - Elimination needs tiebreaker logic over the whole conference. It cannot be inferred from one KXNFLGAME `result`,
     unlike 006's W+1 / 17−L rule.
4. **The books on decided or floor legs are already at the outcome.**
   - Eliminated-looking legs (PHI, NYJ, BAL, IND, LV playoffs, and all five LV legs across series) show **no YES bid at
     all**, so nobody is left to sell YES to.
   - LV's playoff book has **79.5k lots of NO bids queued at 0.97–0.99**, so the harvesting is already crowded on the
     maker side.
   - On the lock side, near-clinched legs show a 0.99 bid and no ask (MIN, JAC, DEN, CIN), or a 0.99 ask (KC). Both
     fail the 1c gate.
   - The one non-floor quote is on a dead-volume derivative: KXNFLPLAYOFFHOST-26-JAC, YES ask 0.98 × 136.76, open
     interest 17.41. That is a $2.55 pool if JAC clinches.

## Hypothesis
When an NFL result eliminates a team, or clinches a playoff spot, division or seed, every season-futures leg that
depends on that fact is decided. Kalshi keeps those legs `active` until a batch close 2 h to about 2 days later. During
that gap, opposite-side resting quotes might survive at least 1c (net of the taker fee) away from the decided value:
- **Kill side:** YES bids of 0.02 or more on a decided-NO leg. We would buy NO.
- **Lock side:** YES asks of 0.98 or less on a decided-YES leg. We would buy YES.

These quotes would be most likely in the thin derivative series (KXNFLSEED, KXNFLPLAYOFFHOST, KXNFLDIVISIONQUAL,
KXNFLPLAYOFFC, KXNFLMATCHUP), which nobody re-quotes.

**Measured answer today: no**, on every leg I could read. Details are in the tables below.

## Mechanism (why the edge would exist and who is on the other side)
- **Who would be on the other side.** Season-long quoters who do not watch clinch scenarios:
  - lottery YES bidders on long-shot teams;
  - the thin-series quoters on seed, host and combo markets.

  Their resting order becomes a free option once the deciding game ends. This is the P1-01 / P1-03 pull-time
  mechanism.
- **Why the window exists (verified).** Kalshi's close is a manual or periodic batch, not tied to the deciding game:
  - 00:00:01Z, 3–4 h after the ATL and NO losses;
  - 01:59:52Z for SF, about 2 h after its game. That is the same HH:59:5x batch minute SETTLELAG-006 found for
    KXNFLWINS;
  - Monday 21:10:52Z for TEN, LAC and MIA;
  - Wednesday 22:00:27Z for ARI.
- **Why it fails (measured, not assumed).**
  1. **The informed side is already there.** On KXNFLPLAYOFF-27-LV the YES side of the book is empty, and NO bids sit
     at 0.99 × 705.07, 0.98 × 54,678.10 and 0.97 × 24,145.80. Floor harvesters queue for the last cent before
     elimination is final, and they are the counterparty we would need, not a competitor we can beat.
     KXNFLPLAYOFFC-27NYJNYG-Y shows the same pattern. Its YES ask went from 0.02 × 201,476.93 (ledger, 12-14 06:11Z) to
     0.01 × 1,517.14 (19:54Z) on 24 h volume of 86,377. Someone bought about 200k NO at 0.98 before any batch close.
  2. **No trigger we can see first.** Anyone who watches the game knows the result before Kalshi's game market closes.
     Elimination also needs the standings, which the engine lacks. And Kalshi's own result for every dependent leg lands
     in the same 3-second batch.
  3. **The thin series are thin both ways.** KXNFLPLAYOFFHOST-26-JAC has open interest 17.41 and lifetime volume
     22.68. Even a surviving stale quote is worth a few dollars.

## Markets and data
- **Kalshi series (fee type from `data/cache/kalshi_series.json`):**
  - **Taker fee only (`quadratic`, multiplier 1.0):** KXNFLPLAYOFF, KXNFLSEED, KXNFLPLAYOFFHOST, KXNFLDIVISIONQUAL,
    KXNFLPLAYOFFC, KXNFLMATCHUP.
  - **Maker fee as well (`quadratic_with_maker_fees`):** KXSB, KXNFLAFCCHAMP, KXNFLAFCWEST (and, by series naming,
    the other division and conference series; I checked only KXNFLAFCCHAMP and KXNFLAFCWEST).
  - **Dates:** KXNFLPLAYOFF and the division series have expected expiration 2027-01-11T15:00Z and close
    2027-01-25T15:00Z. KXSB closes 2029-02-13T23:30Z.
- **What the engine has.**
  - Kalshi markets, depth for held, resting or watched markets, and `ctx.settled` for those markets
    (`engine/adapters/kalshi.py`).
  - `engine/adapters/ext.py` reads only configured keyless URL or NWS `points` feeds. DATA_SOURCES.md lists Kalshi,
    Coinbase, Deribit and NWS. **There is no standings or clinch feed.** Adding one (e.g. a league or ESPN JSON) is a
    Head of Engineering change, with a terms check and an Actions probe. I did not verify any such feed in this shift.
- **The ledger cannot replay this class.**
  - The Dec 13–14 snapshots hold 74 NFL season-futures and wins tickers.
  - **None of the decided legs** (ATL, NO, SF, ARI, TEN, LAC, MIA in any futures series) appears during its window.
    The recorder carries futures legs only through discovery (vol24 rank) or a watch.
  - The game markets are recorded. They give the deciding-game timestamps used above.
- **Clock:** fast (2 min) if it were ever built. Today it is measurement by public reads only.

## Expected edge net of fees, and capacity
**Taker fee** = ceil(0.07 · C · P · (1−P)) dollars per order. Per contract at C = 100:

| P paid | Fee | Net per contract |
|---|---|---|
| 0.95 | ceil(0.3325) = $0.34 | 4.66c |
| 0.97 | ceil(0.2037) = $0.21 | 2.79c |
| 0.98 | ceil(0.1372) = $0.14 | 1.86c |
| 0.99 | ceil(0.0693) = $0.07 | 0.93c (fails the 1c gate) |

**Today's books on decided or floor legs:**

| Leg (state) | What a taker could do | Net |
|---|---|---|
| KXNFLPLAYOFF-27-LV, PHI, NYJ, BAL, IND (floor, likely dead) | buy NO: impossible, YES bid empty | $0 |
| LV in KXNFLAFCWEST / KXSB / KXNFLAFCCHAMP / KXNFLSEED-27AFC7 | buy NO: impossible, YES bid empty on all four | $0 |
| KXNFLPLAYOFF-27-MIN, JAC, DEN, CIN (near-locked YES) | buy YES: impossible, no YES ask | $0 |
| KXNFLPLAYOFF-27-KC | YES at 0.99 × 7,545.84 | 0.93c/ct, fails the gate |
| KXNFLPLAYOFFHOST-26-JAC, **if** JAC clinches the AFC South | YES 136.76 @ 0.98; fee ceil(0.07·136.76·0.98·0.02 = 0.188) = $0.19 | **$2.55** (1.86c/ct); at the broker's 50% fill, 68 @ 0.98 = $1.26 |

**Maker alternative on the kill side** (post a NO bid on a dead leg and wait for a lottery YES buyer before the batch):
- The fill rate is unknowable from the ledger.
- The queue is 79.5k lots deep at 0.97–0.99 on KXNFLPLAYOFF-27-LV.
- At 0.99 it earns 1c gross. On KXSB the maker fee ceil(0.0175·100·0.99·0.01) = $0.02 per 100 leaves 0.98c.

This is LONGSHOT floor harvesting, not a settlement lag.

**Capacity if the class worked.**
- About 26 teams will be eliminated or clinch over the last 4 weeks (Kalshi's expected expiration is 2027-01-11). Each
  decides 5–9 legs.
- The only non-floor quotes seen are single-digit dollars on the thin series.
- Realistic fund-level value: **under $50 for the season**. That is below the cost of a seat and below the locked idle
  rule's tolerance for an event-driven taker (SETTLELAG-001 kill note).

## Kill condition (pre-declared)
**Recommendation: shelve now.** If the Head of Research wants the cheap confirmation, run it **with no orders** by
Kalshi public reads, in shifts that overlap a deciding result. The test ends at the first of 15 observed events or
**2027-01-11T15:00Z**.

**What one observation is.**
- **The event:** a decided team-state, read from a later Kalshi close with `result`, while at least one dependent leg
  is still `active` at read 1.
- **Read 1:** at least 10 min after the deciding game's KXNFLGAME market shows a 0.99 / none book.
- **Read 2:** at least 2 min after read 1.

**Qualifying window.** On any dependent leg, in both reads:
- kill side: a YES bid of at least 0.02 with at least 20 lots at or better than that price;
- or lock side: a YES ask of at most 0.98 with at least 20 lots at or better than that price;
- and the simulated taker net (50% of the read-2 size, the fee above, the $500 per-market cap) is at least $2.

**Two live cases to log first.** Neither is evidence of a lock until Kalshi's close confirms it:
1. **LV's five legs.** LV lost to LAC (game at 0.01 by 00:07Z Dec 14), and all five legs were still active with no
   YES bid at 19:54Z. If Kalshi closes them NO in the next batch, this is one observed event that did not qualify.
2. **JAC after Monday night (PIT@JAC).** Check whether KXNFLAFCSOUTH-27-JAC, KXNFLPLAYOFF-27-JAC and
   KXNFLPLAYOFFHOST-26-JAC lock, and whether the HOST ask of 0.98 × 136.76 is still there at read 1 and read 2.

**Kill:** set `status: rejected` and close the season-state branch of settlelag if **any** of these holds:
1. Fewer than **3 qualifying windows among the first 15 observed events**.
2. Summed simulated net across all observed events is below **$25**.
3. Fewer than **8 events** could be observed by 2027-01-11, so the class is not observable at our cadence.

**Hard stop:** any leg we logged as decided that Kalshi settles the other way. Stop and review.

**Reopen only if both of these are true:**
- a dependent leg is seen closing **at least 10 min after** its team's KXNFLPLAYOFF or division leg. That would make
  `ctx.settled` a usable Kalshi-only trigger, which it is not today (3-second batches);
- the summed net clears $25 on the thin series.

A standings feed in DATA_SOURCES.md would be needed for any earlier trigger.

## Risks and failure modes
- **Crowded close (the observed case).** This repeats SETTLELAG-001's kill ("books were priced at the outcome before the
  result was recorded"), SETTLELAG-005 (BTC touch winners bid 0.98–0.99 with nothing offered) and the LESSONS
  inheritance line "the model usually came to Kalshi's price".
- **Same-tick determination (SETTLELAG-001 kill).** The cross-series trigger fails because Kalshi closes every dependent
  leg in the same batch (00:00:01–04Z for NO; 22:00:27/29Z for ARI).
- **Taker arrives late (LESSONS P3-01).** A fast tick plus about 90 s of fetch time means we see a result 2–3.5 min
  after Kalshi records it, and well after anyone watching the game.
- **Inferring "decided" from the price is a forecast, not a lock.** A 0.01 ask with no bid on LV is not proof of
  elimination. Any bot that buys NO at 0.99 on "looks dead" legs is a longshot-NO harvester with a fat tail
  (LONGSHOT family), and it pays 0.07c per contract in taker fees for 1c of gross.
- **Rules nuance.** KXNFLPLAYOFFHOST resolves on whether the team is *scheduled* to host (the championship game
  excluded). A division title implies hosting a wild-card game unless the team is the #1 seed, which hosts the
  divisional round, so "division winner ⇒ host" holds. KXNFLDIVISIONQUAL "4 teams" is "exactly 4" (rules text). One
  event is not one quantity (LESSONS 2026-12-09): the dependency map must be built per team and per rules text.
- **For makers (the useful takeaway for P1 and P2).** A resting YES bid on any season-futures leg of a team whose
  elimination can be decided in today's games is a free option from the final whistle until Kalshi's batch. That is
  3 h to about 2 days by today's evidence. This is LESSONS P1-01 and P1-03: set pull time by when the answer becomes
  knowable, i.e. kickoff of the deciding game, not by `close` (2027-01-25) or `exp` (2027-01-11).
- **Same identity, two bots (LESSONS P8-09).** P6's futures-chain screen (`pods/P6/research/p6_futures_chain_screen.py`,
  STRUCTARB-004) reads the same tickers. Any build from this file must have one owner fund-wide.

## Sources (each opened by the author; the reviewer opens them again)
**Kalshi public reads (connector). `fetched_at` is 2026-12-14 UTC; each item gives what the read showed.**

- **search_markets**, three queries:
  - "NFL make the playoffs" (19:51:17Z): lists KXNFLPLAYOFFC, KXNFLDIVISIONQUAL, KXNFLENDSTREAK.
  - "NFL division winner" (19:51:17Z): the 8 division events. The KXNFLNFCSOUTH-27 sample lists only CAR and TB.
  - "Pro Football playoffs team qualify 2026-27" (19:51:23Z): KXNFLPLAYOFF-27, KXSB-27, KXNFLNFCCHAMP-27,
    KXNFLAFCCHAMP-27, KXNFLMATCHUP-27SB.
- **get_event_odds KXNFLDIVISIONQUAL-27NFCNORTH** (19:51:22Z):
  - -4 at 0.21 × 5 / 0.68 × 1;
  - -3 bid 0.50 × 3;
  - -2 bid 0.90 × 2;
  - 0 volume in 24 h; not mutually exclusive.
- **get_event_odds KXNFLNFCNORTH-27** (19:51:22Z): GB YES ask 0.01 × 53,526.35, no bid. MIN 0.34/0.35, DET 0.16/0.17,
  CHI 0.46/0.47.
- **get_event_odds KXNFLPLAYOFF-27** (19:51:28Z), first page of 12:
  - PHI, NYJ, LV: YES ask 0.01 (65,467.10 / 65,432.17 / 735.20), no YES bid;
  - MIN: bid 0.99 × 1,807.16, no ask;
  - KC: 0.98 × 42.76 / 0.99 × 7,545.84;
  - WAS 0.30/0.31, TB 0.10/0.12, SEA 0.67/0.68, PIT 0.86/0.87, NYG 0.66/0.67, NE 0.39/0.40, LAR 0.20/0.21.

  The cursor for page 2 was rejected ("invalid or expired").
- **get_event_odds KXNFLPLAYOFFC-27NYJNYG**: HTTP 429. Re-read with get_market (below).
- **get_event_odds KXNFLDIVISIONQUAL-27NFCSOUTH**: HTTP 404, so I did not see that event.
- **get_market, New Orleans legs** (19:51:59Z–19:52:43Z), all `finalized`, result no:

  | Ticker | Close (Z) | Last | Open interest |
  |---|---|---|---|
  | KXNFLNFCSOUTH-27-NO | 2026-12-14T00:00:02 | 0.01 | 610,304.93 |
  | KXNFLPLAYOFF-27-NO | 00:00:01 | 0.01 | 61,298.76 |
  | KXSB-27-NO | 00:00:02 | 0.01 | 5,291,825.29 |
  | KXNFLNFCCHAMP-27-NO | 00:00:02 | 0.01 | — |
  | KXNFLPLAYOFFHOST-26-NO | 00:00:04 | — | 0 |
  | KXNFLSEED-27NFC7-NO | 00:00:04 | 0.07 | 141 |
  | KXNFLSEED-27NFC4-NO | 00:00:04 | 0.02 | — |
  | KXNFLMATCHUP-27SB-BUFNO | 00:00:02 | — | — |

  KXNFLPLAYOFF-27-NO's metadata was updated at 00:03:00Z. Volume for KXNFLSEED-27NFC7-NO was 141.
- **get_market, other KXNFLPLAYOFF-27 legs** (19:52:43Z–19:55:09Z):

  | Ticker | Status | Close (Z) | Book |
  |---|---|---|---|
  | KXNFLPLAYOFF-27-PHI | active | — | ask 0.01 × 65,467.10, no bid |
  | KXNFLPLAYOFF-27-BAL | active | — | ask 0.01 × 56,597.96, no bid; vol24 15,389.76 |
  | KXNFLPLAYOFF-27-ARI | finalized, no | 2026-12-09T22:00:27 | metadata 22:03:31Z |
  | KXNFLPLAYOFF-27-ATL | finalized, no | 2026-12-14T00:00:01 | — |
  | KXNFLPLAYOFF-27-TEN | finalized, no | 2026-12-07T21:10:52 | — |
  | KXNFLPLAYOFF-27-LAC | finalized, no | 2026-12-07T21:10:52 | — |
  | KXNFLPLAYOFF-27-MIA | finalized, no | 2026-12-07T21:10:52 | — |
  | KXNFLPLAYOFF-27-SF | finalized, **yes** | 2026-12-14T01:59:52 | metadata 02:02:55Z |
  | KXNFLPLAYOFF-27-JAC | active | — | bid 0.99 × 702, no ask |
  | KXNFLPLAYOFF-27-DEN | active | — | bid 0.99 × 4.78, no ask |
  | KXNFLPLAYOFF-27-CIN | active | — | bid 0.99 × 4.78, no ask |
  | KXNFLPLAYOFF-27-IND | active | — | ask 0.01 × 63,720.47, no bid |
  | KXNFLPLAYOFF-27-CAR | active | — | 0.90 × 471.60 / 0.91 × 752.72 |

- **get_market, KXNFLDIVISIONQUAL legs:**
  - -27NFCWEST-4 (19:54:31Z): finalized, no; closed 2026-12-09T22:00:29Z; volume 0.
  - -27AFCWEST-4 and -27AFCSOUTH-4: HTTP 404.
- **get_market, Las Vegas legs** (19:54:11Z), all `active` with no YES bid:

  | Ticker | YES ask × size | Open interest |
  |---|---|---|
  | KXNFLAFCWEST-27-LV | 0.01 × 28,083.93 | — |
  | KXSB-27-LV | 0.01 × 3,281,763.51 | 6,801,267.58 |
  | KXNFLAFCCHAMP-27-LV | 0.01 × 633,213.47 | — |
  | KXNFLSEED-27AFC7-LV | 0.02 × 1,050 | — |

- **get_market KXNFLPLAYOFFC-27NYJNYG-Y** (19:54:25Z): active; YES ask 0.01 × 1,517.14, no bid; vol24 86,377.28;
  open interest 119,579.98.
- **get_market KXNFLPLAYOFFHOST-26-JAC** (19:54:45Z): active; 0.95 × 4.17 / 0.98 × 136.76; open interest 17.41;
  volume 22.68. The rules say "scheduled to host", championship game excluded.
- **get_market_orderbook KXNFLPLAYOFF-27-LV** (about 19:55Z; the connector gives no timestamp):
  - YES bids: none.
  - NO bids, top ten: 0.79 × 2,070.32, 0.80 × 36.14, 0.91 × 863, 0.92 × 112.52, 0.94 × 125, 0.95 × 90.88, 0.96 × 200,
    0.97 × 24,145.80, 0.98 × 54,678.10, 0.99 × 705.07 (truncated, more levels exist).
- **get_market_orderbook KXNFLPLAYOFFHOST-26-JAC** (about 19:55Z):
  - YES bids: 0.01 × 50,000, 0.02 × 505, 0.12 × 1, 0.13 × 111, 0.22 × 53, 0.25 × 2,645, 0.94 × 1,000, 0.95 × 4.17.
  - NO bids: 0.01 × 200, 0.02 × 136.76.
- **search_markets**, two more queries:
  - "New Orleans Saints playoffs" (19:52:11Z): KXNFLSEED-27NFC2…7 events, KXNFLPLAYOFFHOST-26, KXNFLTSPEC-27NO.
  - "Arizona Cardinals game December 6" (19:54:35Z): KXNFLWINS-27ARI has strikes 5–8 open. It did not identify
    ARI's deciding game.

**Ledger (read-only).**
- **`data/snaps/2026-12-13/*.json.gz` and `2026-12-14/*.json.gz`**, read with python gzip/json. Times are snapshot `ts`.
  - KXNFLGAME-26DEC13ATLCLE-ATL: 0.06/0.07 at 19:34Z, then none/0.01 at 20:05Z and 20:35Z.
  - KXNFLGAME-26DEC13NOCAR-NO: 0.08/0.09 at 20:35Z, then none/0.01 at 21:05Z.
  - KXNFLGAME-26DEC13LARSF-SF: 0.98/0.99 at 23:36Z, then 0.99/none at 12-14 00:07Z.
  - KXNFLGAME-26DEC13LACLV-LV: 0.01/0.02 at 23:36Z, then none/0.01 at 00:07Z.
  - KXNFLPLAYOFFC-27NYJNYG-Y: none/0.02 × 201,476.93 at 12-14 06:11Z, then none/0.01 × 1,516.14 at 19:19Z.
  - 74 NFL futures and wins tickers appear across the two days. None is an ATL, NO, SF, ARI, TEN, LAC or MIA futures leg.
  - Across all snapshot dates (12-09…12-14), the only such leg is KXNFLNFCSOUTH-27-NO on 12-10, at 0.01/0.02 with a
    14,639.84 YES bid, while the leg was still active (4 days before its close).
- **`data/cache/kalshi_series.json`** (field `v`):
  - KXNFLPLAYOFF, KXNFLSEED, KXNFLPLAYOFFHOST, KXNFLDIVISIONQUAL, KXNFLPLAYOFFC, KXNFLMATCHUP: `quadratic`, m 1.0.
  - KXSB, KXNFLAFCCHAMP, KXNFLAFCWEST: `quadratic_with_maker_fees`, m 1.0.

**Repo files read.**
- `engine/adapters/ext.py`: URL or NWS `points` feeds only.
- `DATA_SOURCES.md`: Kalshi, Coinbase, Deribit, NWS; no sports standings source.
- `research/ideas/SETTLELAG-001…006.md`, `research/ideas/STRUCTARB-004.md`,
  `pods/P6/research/p6_futures_chain_screen.py`, `LESSONS.md` (P1-01, P1-03, P3-01, P8-09, inheritance notes).

**Web.**
- WebSearch "NFL Week 15 2026 eliminated from playoff contention Saints clinched" and "Saints eliminated playoffs loss
  Panthers December 13 2026". The results were 2024–2025-season pages (e.g. si.com, foxnews.com,
  nbcsports.com/profootballtalk). **None opened**, and none was used. I verified no 2026 clinch or elimination fact
  from the web. Which game eliminated ATL, NO, ARI, TEN, LAC or MIA is therefore inferred only from Kalshi's close
  times and the ledger's game prices.
- [Kalshi, KXNFLPLAYOFF-27 event page](https://kalshi.com/markets/kxnflplayoff/pro-football-playoff-qualifiers/kxnflplayoff-27).
  This is the `event_url` the connector returned. **Not opened**: WebFetch was blocked because the permission request
  timed out. Nothing in this file relies on it; every KXNFLPLAYOFF fact above comes from the connector reads.
- [Kalshi, KXNFLPLAYOFFHOST-26 event page](https://kalshi.com/markets/kxnflplayoffhost/team-to-host-a-playoff-game/kxnflplayoffhost-26).
  This is the connector's `event_url`. **Not opened**.

## Review (source check, 2026-12-14)
VERIFIED. Reviewer re-read `KXNFLPLAYOFF-27-NO` (get_market, fetched 2026-12-14T20:03:26Z): close_time 2026-12-14T00:00:01Z,
status finalized, result no, no quotes on either side — matches the file's same-batch-close fact. The kill side is already at
the outcome and Kalshi closes dependent legs in one batch (the SETTLELAG-001 failure), and the engine has no standings feed.
No web page was opened by researcher or reviewer; the URLs in Sources are not evidence. **Shelved: `status: rejected`.**
The optional no-order check in the kill section may be run by any researcher with spare shift time; it does not reopen the idea
unless it clears the stated bar.
