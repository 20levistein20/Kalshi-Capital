---
id: MAKER-004
title: Two-sided quotes on the central rungs of the maker-free TSA checkpoint ladders (KXTSAD, KXTSAW)
family: maker
mandate: P2
author: P2 strategy developer
status: claimed
claimed_by: P2 (strategies/p2_maker/p2_tsa_ladder.py)
created: 2026-12-02
---

## Hypothesis
Kalshi's TSA ladders ("TSA passenger screenings on <day>: at least N?" daily, KXTSAD; "TSA average daily
check-ins this week: above N?" weekly, KXTSAW) charge no maker fee and print hundreds of contracts a day on
their central rungs with 2-7c spreads. No bot in the fund quotes them. Resting a bid and an ask at or one
tick inside the touch on 27-73c rungs earns the half-spread from takers, provided we are off the book when
information arrives (TSA's morning publication of the previous day's count).

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: retail takers expressing a view on holiday-travel headlines who pay the spread for
  immediacy. The books are thin (5-60 contracts per level), so takers cross 2-7c spreads.
- The maker leg pays only spread capture net of adverse selection; the fee is zero.
- Who hurts us: (1) traders reacting to TSA's daily publication (the weekly ladder reprices every morning;
  the daily ladder's outcome is published then); (2) anyone with a better seasonal model (same weekday
  last year). Defences: no quotes in a 10:00-15:30Z window that covers the morning publication in EST and
  EDT; daily ladders stop ~23:00 ET on the measured day, weekly ladders 36 h before the Sunday close; pull
  on ladder moves of 4c+, fade on big or through prints, pull an event after 3 quick fills.
- Not claimed: any favourite-longshot lean. The 27-73c band is chosen so the bot never overlaps P1's
  p1_fav_maker (75-87c favourite bids in economics, which includes these series).

## Markets and data
- Series (exact): KXTSAD, KXTSAW. Both category Economics.
- Live reads, Kalshi public connector, 2026-12-02 ~04:47Z:
  - get_event_odds KXTSAW-26DEC06 (close 12-07 04:59Z, expected expiration 12-07 15:00Z):
    A2.35 YES 0.47/0.49, last 0.42, vol24 587.53, volume 1,184.31, OI 989.90;
    A2.40 YES 0.05/0.07, last 0.04, vol24 603.32, OI 1,348.82; A2.45 ask 0.08, last 0.03, vol24 238;
    A2.30 0.74/0.98, vol24 6; rungs A2.50-A2.80 untraded (volume 0).
  - get_market_orderbook KXTSAW-26DEC06-A2.35: YES bids 0.47x30.01, 0.46x25, 0.45x25, 0.44x25 ...;
    NO bids 0.51x10, 0.47x20.01, 0.46x60 ... (5-60 contracts a level).
  - get_market_orderbook KXTSAW-26DEC06-A2.40: YES bids 0.05x5, 0.04x23.34 ...; NO bids 0.93x23.34,
    0.92x100, 0.85x58.02 ...
  - get_event_odds KXTSAD-26DEC01 (close 12-02 11:59Z, expected expiration 12-02 14:30Z):
    T2200000 YES 0.48/0.55, last 0.50, vol24 1,113.46, OI 653.30; T2100000 0.87/0.93, last 0.94,
    vol24 287.10; T2300000 0.03/0.05, vol24 223; T2400000 ask 0.01, vol24 965.03.
  - Rules (from the same reads): daily = "first published number of nationwide TSA passenger screenings"
    on TSA's Passenger Volumes page; weekly = weekly average for the week ending Sunday, expiring the first
    9:00 AM after the data's release or one week after the Sunday.
- Fees: data/cache/kalshi_series.json (the engine's GET /series cache) lists KXTSAD and KXTSAW as
  fee_type "quadratic", multiplier 1.0; neither is in config/fund.json fees.maker_series. Maker fee 0.
- Clock: fast (2 min), for the pulls and fades.
- Universe: neither series is in config/fund.json universe.series_by_pod; Engineering must add KXTSAD
  and KXTSAW to P2's list or the bot sees nothing.

## Expected edge net of fees and spread, and capacity
Maker fee 0, so edge = captured half-spread minus adverse selection. On the A2.35-type rung (2c wide) a
round trip at the touch makes 2c per pair; on the 7c-wide daily rung, one tick inside gives up to 5c per
pair. Planning number +0.5 to +1c per filled contract after adverse selection (unverified). Capacity: the
paper broker credits 50% of each print, and our size is min(15, 5% of vol24) per side on <= 10 rungs, so
roughly 30-120 contracts a day; worst case <= 0.4% of equity per market, 1% per event, 2% across all TSA.

## Kill condition (pre-declared)
Kill if, after 600 filled contracts or 21 days, the mean signed markout at settlement is below +0.5c per
contract, or net P&L falls below -$200.

## Risks and failure modes
- Adverse selection at publication; the window was set without reading TSA's page (the fetch was blocked),
  from KXTSAD's 14:30Z expected expiration. If TSA publishes later than 15:30Z the guard misses it.
- Thin books: our quote is often the touch, so a seasonal-model taker picks us off ("the model usually
  comes to Kalshi's price" does not protect a maker who IS the price).
- The daily and weekly ladders are one travel path: correlated across subjects (capped by tsa_frac).
- Holiday weeks move counts sharply (Thanksgiving / Christmas); the weekly ladder can gap at publication.
- Mandate: TSA is an Economics release; P5 (macro releases) has no bot on it today. If P5 claims it, one
  of us should stand down.

## Sources (each opened by the author)
- Kalshi public connector reads listed above (get_event_odds KXTSAW-26DEC06 and KXTSAD-26DEC01;
  get_market_orderbook KXTSAW-26DEC06-A2.35 and -A2.40), fetched 2026-12-02 04:46-04:47Z.
- data/cache/kalshi_series.json (read-only) for fee_type; engine/broker.py for the maker queue rules.
- Not opened (fetch blocked): https://www.tsa.gov/travel/passenger-volumes (the settlement source).
