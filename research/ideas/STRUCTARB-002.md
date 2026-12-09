---
id: STRUCTARB-002
title: Monotone ladders and cross-event identities — "at least k", "above X", "before date D" ladders and ladder-vs-bucket mappings
family: structarb
mandate: P8
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Within one subject, some probabilities must be ordered:
- **Count ladders:** P(count ≥ k+1) ≤ P(count ≥ k). Examples: KXNUMSHUTDOWNS, KXSTOPGAPLEN.
- **Threshold ladders:** P(X > t_high) ≤ P(X > t_low). Example: KXFED.
- **Date ladders:** P(event before D1) ≤ P(event before D2) when D1 < D2. Examples:
  KXGOVAIKILLSWITCH, KXAITRAININGHALT.

Across events, a threshold ladder maps to sums of buckets. For example,
P(KXFED-26DEC > 4.00%) = P(KXFEDDECISION-26DEC Hike 25) + P(Hike >25) when the current upper
bound is 4.00%. Whenever YES bid(stricter) > YES ask(looser), buying YES on the looser leg and
NO on the stricter leg pays at least 1 in every outcome. The cost is ya_loose + (1 − yb_strict).

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side.** Strikes are separate books, often quoted by independent
  fixed-width liquidity providers or updated at different speeds. A taker who lifts one strike
  on news can push it through a neighbouring strike's stale quote.
- **Strikes added later.** New strikes can be added to an existing event at a default price.
  In the observed data, the never-traded AL14 and AL30 strikes sat between traded strikes.
- **Cross-event mappings.** Few participants watch the bucket event and the ladder event
  together. This is mechanical and does not depend on views. The edge exists only while
  ordering is violated by more than fees.

## Markets and data
- **Kalshi scope:** any event whose markets share a subject and carry `strike_type` with
  floor and cap (the engine keeps `strike` for non-custom types). Also "before date" events,
  where the ordering comes from the dates in the market subtitles or rules.
- **Cross-event pairs:** explicit mapping tables, starting with KXFED-{mtg} vs
  KXFEDDECISION-{mtg}. Each mapping is pre-registered with its rules-text justification.
- **Data:** yes bid/ask/sizes per strike, strike floor/cap, rules excerpt. For date ladders,
  also settlement order: the earlier-date leg settles first, so capital is locked until the
  later leg resolves.
- **Clock:** fast (2 min). Ordering violations come from stale quotes after news.

## Expected edge net of fees and spread, and capacity
Profit is at least yb_strict − ya_loose − fee(ya_loose) − fee(1 − yb_strict). Brief fee formula
(ceil to the cent), per contract:

| ya_loose | yb_strict | Gross | Fees (C=100) | Net |
|---|---|---|---|---|
| 0.50 | 0.53 | 3.0c | 3.50c | **-0.50c** |
| 0.80 | 0.82 | 2.0c | 2.16c | -0.16c |
| 0.10 | 0.13 | 3.0c | 1.43c | +1.57c |
| 0.95 | 0.97 | 2.0c | 0.55c | +1.45c |

Violations in the middle of the ladder must exceed about 3.5c. In the tails, about 1.5c is
enough.

**Live snapshot, 2026-12-01 (Kalshi MCP public reads).** No violations.
- **KXSTOPGAPLEN-27JAN01 (22:39:46Z).** The largest yb_strict − ya_loose over all pairs was
  -11c. Quotes:

  | Strike | Bid/ask |
  |---|---|
  | AL7 | 0.79/0.89 |
  | AL14 | 0.78/0.88 |
  | AL30 | 0.77/0.87 |
  | AL50 | 0.75/0.85 |
  | AL80 | 0.69/0.79 |
  | AL110 | 0.43/0.53 |
  | AL140 | 0.05/0.14 |
  | AL293 | 0.01/0.07 |

- **KXNUMSHUTDOWNS-27DEC31 (22:41:49Z).** The largest was -27c.
- **KXFED-26DEC vs KXFEDDECISION-26DEC (22:39:00-22:39:17Z).** T4.00 was 0.98/0.99. H25 + H26
  bids sum to 0.98 and asks to 1.00. The two are consistent, with no arb.

**Expected net edge.** Unknown; it depends on how often violations occur. Gate: at least 1c net
of fees at displayed size.

**Capacity.** Bounded by the thinner leg's touch size. Observed 200 contracts on the
KXSTOPGAPLEN and KXNUMSHUTDOWNS strikes. KXFED-26DEC T4.25 YES ask was 28 contracts and T4.00
YES ask was 207, while KXFEDDECISION legs ran to tens of thousands. Worst-case loss of a filled
pair is no greater than 0.

## Kill condition (pre-declared)
- Kill if after 21 days the shadow scan logs fewer than 5 ordering violations that clear 1c net
  at displayed size.
- Kill if after 30 executed pairs realised net per pair is below +0.5c, or any pair loses
  money at settlement. That would mean the mapping or ordering was wrong, which is a hard
  stop and requires a rules review.

## Risks and failure modes
- **Ordering that is not truly monotone.**
  - Conditional strikes such as KXSTOPGAPLEN's "if it becomes law before Jan 1" are monotone
    within the event. Pairing them with another event is NOT automatically monotone.
  - Date ladders can contain rule differences between dates; read every leg's rules.
- **Cross-event mappings break on the definition of the current rate or on rule edge cases.**
  For example, a cancelled FOMC meeting resolves "maintains" in KXFEDDECISION, while KXFED
  expires on a one-week fallback. Each mapping must list its edge cases.
- **Capital lock on date ladders.** The return per day can be tiny even when the arb is real.
  Report annualised return.
- **Lessons repeated.** LESSONS.md is absent.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi API, Get Event](https://docs.kalshi.com/api-reference/events/get-event). DIRECNET
  is directional netting. Ladders such as KXFED and KXSTOPGAPLEN are `mutually_exclusive =
  false`, confirmed in live reads.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf?). Taker fee formula;
  the maker multiplier defaults to 0.
- [Kalshi docs, Fee rounding](https://docs.kalshi.com/getting_started/fee_rounding). Fees are
  rounded per fill with a per-order rebate accumulator.
- Kalshi MCP public reads, 2026-12-01:
  - KXSTOPGAPLEN-27JAN01 (22:39:46Z) and KXNUMSHUTDOWNS-27DEC31 (22:41:49Z), quotes as above.
  - KXFED-26DEC (22:39:17Z, DIRECNET; closes 18:55Z on Dec 9; expected expiration 19:05Z).
  - KXFEDDECISION-26DEC (22:39:00Z, MECNET; closes 18:59Z).

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://docs.kalshi.com/api-reference/events/get-event — opened; DIRECNET = directional netting (label only). Found. Live reads confirm KXSTOPGAPLEN and KXFED are DIRECNET / not mutually exclusive.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened. Found.
- https://docs.kalshi.com/getting_started/fee_rounding — opened. Found.
- Kalshi public MCP — KXSTOPGAPLEN-27JAN01 quotes all match (AL7…AL293); KXFED-26DEC-T4.25 ask size 28, close 18:55Z, expected expiration 19:05Z; KXFEDDECISION MECNET, close 18:59Z. Match.
- fee arithmetic: correct (3.50, 2.16, 1.43, 0.55c).
