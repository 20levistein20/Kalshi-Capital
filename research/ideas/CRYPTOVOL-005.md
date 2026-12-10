---
id: CRYPTOVOL-005
title: Year-end BTC ladder vs its touch siblings — sell KXBTCY brackets whose bid exceeds both the KXBTCMINY reflection value and the DVOL-lognormal value (shadow until a 12-12 persistence test)
family: cryptovol
mandate: P3
author: PM P3 (Ilse Varga), 2026-12-10
status: open
claimed_by: null
created: 2026-12-10
---

## Hypothesis
KXBTCY-27JAN0100 (BTC 60-s BRTI average at Jan 1 00:00 ET, $5k brackets) and KXBTCMINY-27JAN01 / KXBTCMINMON
("BTC below $K at any time before Jan 1") price one distribution. When one thin bracket reprices on flow that
the deeper touch book ignores, the bracket is rich against two independent references:
- reflection, (touch(K2) − touch(K1)) / 2, which comes from Kalshi's own touch book;
- a lognormal at Deribit DVOL from the engine's ext feed.

Selling YES (buying NO) above the larger of the two is positive expectancy.

## Mechanism (why the edge exists and who is on the other side)
- The counterparty is a buyer lifting a 10–60-lot bracket bid on a 22-day contract (B30-35k, 12-10 04:07Z:
  2.9c → 5.5c in one tick).
- touch30 (10.6k lots) and B35-40k did not move, so the move was flow, not crash information.
- Evidence and data: research/notes/year-ladder-touch.md; script pods/P3/research/year_ladder_touch.py.

## Markets and data
- KXBTCY, KXBTCMINY and KXBTCMINMON are all in the engine snapshot universe. Coverage of the deep tails rotates:
  touch30 and T20000 are not in every snapshot.
- DVOL and Coinbase spot are in ctx.ext.

## Expected edge net of fees and spread, and capacity
- Live 08:11Z: bid 5.7c vs references 3.25c and 3.6c, so +2.1c to +2.5c at the touch.
- Taker fee on the NO is about 0.4c per contract; posting a maker ask avoids it.
- Capacity is about 530 contracts per bracket (0.5% worst-case-loss cap), roughly $13 EV per episode.
- Annual series: too few events alone for the paper bar.

## Kill condition (pre-declared)
Re-run year_ladder_touch.py at 12-12 08:00Z. Seat only if all three hold:
- bid − max(reflection, DVOL-lognormal) >= +1.5c in >= 80% of the snapshots after 12-10 04:00Z;
- the gap survives one full US session;
- the bracket's vol24 stays >= 10k.

Otherwise set `status: killed`: "long-tau ladders consistent; one flow dislocation".

## Risks and failure modes
- Reflection is not an identity. Jump-and-stay crash dynamics raise P(S_T<K)/touch(K) toward 1. The book's own
  baseline of 0.6 is the guard.
- DVOL-lognormal has no skew; it is only a second reference near the money, never in the 20–30k tail.
- Holding to Jan 1 ties up the worst-case loss for 3 weeks, and one crash below 35k loses about 94c per contract.

## Sources
- KXBTCY event, rules (60-s BRTI average before Jan 1 00:00 EST) and live book, read 2026-12-10 08:11Z via the connector's public get_event_odds: https://kalshi.com/markets/kxbtcy/btc-price-range-eoy/kxbtcy-27jan0100
- KXBTCMINY event and rules (BRTI touch at any time before Jan 1 12:00am ET; early resolution on a cross), read the same way: https://kalshi.com/markets/kxbtcminy/how-low-will-bitcoin-fall-this-year/kxbtcminy-27jan01
- Settlement index named in both rules: https://www.cfbenchmarks.com/data/indices/BRTI
- Study: research/notes/year-ladder-touch.md, pods/P3/research/year_ladder_touch.py (+ .out.txt)
