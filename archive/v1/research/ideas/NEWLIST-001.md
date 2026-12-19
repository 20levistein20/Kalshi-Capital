---
id: NEWLIST-001
title: Newly listed markets/strikes — identity checks at listing + post-only quotes inside fixed-width LP spreads at sibling-implied fair
family: newlist
mandate: P8
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
When Kalshi lists a new event, or adds a strike to an existing ladder, the first quotes usually
come from a programmatic liquidity provider. In the live examples, every strike was quoted at
a fixed width and size:
- KXNUMSHUTDOWNS-27DEC31: every strike 10c wide, 200 contracts each side.
- KXSTOPGAPLEN-27JAN01: every strike 10c wide, 200 contracts each side.

Several strikes had never traded. During the first hours and days, two things are true:
- (a) newly added strikes can be inconsistent with traded siblings, which makes them
  STRUCTARB candidates;
- (b) the mid sits inside a wide band that sibling prices already narrow down. Post-only
  quotes 1-3c inside the LP, at the fair implied by the siblings, should earn spread with
  limited adverse selection.

New markets are also where TimeSeek found the market weakest. LLM forecasters beat the market
at Open+1 (Claude +0.167). This bot therefore also hands each new listing to the P7
forecasters.

## Mechanism (why the edge exists and who is on the other side)
- **Who quotes.** Kalshi's DLP program pays a fixed reward per market to providers who keep
  two-sided resting orders within a maximum spread at a minimum size. Rewards fall with uptime,
  and nothing is paid at 50% uptime or below. Kalshi chooses contracts by need, including
  "nascency" and bid-ask spread patterns. The provider is paid for being present, not for
  sharp prices, so it quotes wide and symmetric.
- **Who is on the other side of our quotes.** Takers who arrive in a new market, often
  retail drawn by a new headline. They currently pay the provider's full half-spread (5c). We
  offer them 1-3c better, using sibling information the provider's fixed-width template does
  not use.
- **How new markets appear.** Markets go from `initialized` to `active` at `open_time` with no
  `activated` event. Kalshi warns a market "may not be queryable immediately" after `created`.
  Early discovery therefore needs a frequent scan.

## Markets and data
- **Kalshi scope:** markets with lifecycle progress at most 0.05, or open for at most 24h, or
  strikes with volume 0 inside an event whose other strikes have traded. Any category the
  P8 mandate allows.
- **Data:**
  - Engine fields: open_time, volume, quotes and sizes, top-5 depth, trade prints, strike
    floor and cap, event, fee tuple (maker flag).
  - Required gap: `normalise()` does not carry `open_time` today. Detect new listings by
    their first appearance in the scan, and record `first_seen`.
- **Fair value:**
  - Ladders: monotone interpolation between the nearest traded strikes on each side, using
    mids.
  - Mutually exclusive events: 1 minus the sum of the other legs' mids, capped to the band.
  - If neither works, do not quote. Pass the market to P7 instead.
- **Clock:** fast (2 min), to detect listings and requote. Cancel and requote when a sibling's
  mid moves more than 2c.

## Expected edge net of fees and spread, and capacity
Worked example from live quotes on KXSTOPGAPLEN-27JAN01 (2026-12-01 22:39:46Z):

| Strike | Bid/ask | Traded? |
|---|---|---|
| AL14 | 0.78/0.88 | no (volume 0) |
| AL30 | 0.77/0.87 | no (volume 0) |
| AL50 | 0.75/0.85 | yes |

Sibling-implied AL30 fair is about 0.80-0.83.
- Post a YES bid of 0.79 and a NO bid of 0.15 (an effective YES ask of 0.85), each 1-2c inside
  the provider.
- If filled at 0.79 with fair 0.82: gross 3c per contract. Maker fee is $0 under the default
  maker multiplier of 0. Where the series charges it, the fee is
  ceil(0.0175·100·0.79·0.21)/100 = 0.30c, leaving net 2.7c.
- Net round trip, if both sides fill and the position is flattened: 6c minus maker fees.
- Adverse selection is the unknown. If takers who hit us are informed, the markout at
  settlement eats the 3c. The kill condition tests this.

**Taker side, for identity violations at listing.** These use STRUCTARB-001 and STRUCTARB-002
arithmetic. For example, a mid-ladder violation must exceed about 3.5c (C=100).

**Capacity.** Small. Fills happen only on printed trades that sweep our level. Observed new
strikes had volume 0 and liquidity providers showed 200 lots. Expect tens of contracts per
market per day. Quote at most 50 contracts per side, within the 0.5%-of-pod worst-case cap
per market.

## Kill condition (pre-declared)
- **Edge kill.** After 30 days or 60 maker fills, whichever comes first, mean markout of fills
  is below +1c per contract net of fees. Markout is mid at fill+24h, or the settlement value if
  sooner.
- **Fill kill.** Fewer than 20 maker fills in 30 days, meaning there is not enough flow to
  matter.
- **Hard stop.** Any identity-arb leg loses at settlement.

## Risks and failure modes
- **Adverse selection.** The first takers in a new market may hold news (for example, a bill
  text release). Pause quoting for 30 minutes after any sibling mid jumps more than 5c.
- **Leaving stale quotes ourselves.** We would become the counterparty of SETTLELAG-001.
  Post-only quotes must be cancelled on any status change or sibling determination.
- **Interpolation is wrong at regime breaks.** Example: KXSTOPGAPLEN's AL80→AL110→AL140 cliff
  (0.74 → 0.48 → 0.095 mids). Do not interpolate across gaps wider than 30 days or 20c between
  traded neighbours.
- **Paper realism.** Fills only on printed sweeps is conservative for queue position but
  ignores hidden size.
- **Lessons repeated.** LESSONS.md is absent.

## Sources (each opened by the author; the reviewer opens them again)
- [CFTC filing, Kalshi DLP Market Making Program (Oct 14, 2026)](https://www.cftc.gov/filings/orgrules/rules10142633803.pdf).
  - Quotes are required within a maximum spread at a minimum size, across all markets in an
    Incentivized Series.
  - Uptime-weighted rewards, with nothing paid at 50% uptime or below.
  - Kalshi selects contracts by need, citing nascency and bid-ask spread.
- [Kalshi Help, Market Maker Program](https://help.kalshi.com/markets/market-maker-program).
  Market makers provide "consistent, two-sided liquidity", with reduced fees and adjusted
  position limits, and a 98% availability standard per 1-hour increment on listed products.
- [Kalshi docs, Market lifecycle](https://docs.kalshi.com/getting_started/market_lifecycle).
  Markets move from initialized to active at open_time with no activated event, and may not be
  queryable right after `created`.
- [TimeSeek, arXiv 2604.04220](https://arxiv.org/html/2604.04220). Four models beat the market at
  Open+1 (Claude +0.167). None did at Close-1.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf?). Maker fee is
  0.0175·C·P·(1-P), times M, where M defaults to 0.
- Kalshi MCP public reads, 2026-12-01:
  - KXNUMSHUTDOWNS-27DEC31 (22:41:49Z; event last_updated 2026-11-25): AL1 0.76/0.85,
    AL2 0.49/0.59, AL3 0.22/0.32, AL4 0.05/0.15 (volume 0), all at 200 lots.
  - KXSTOPGAPLEN-27JAN01 (22:39:46Z): quotes above.
  - Orderbook KXSTOPGAPLEN-27JAN01-AL30: best YES bid 0.77×200 and best NO bid 0.13×200, with
    a deeper YES ladder 0.69×25.57 and 0.68×200.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://www.cftc.gov/filings/orgrules/rules10142633803.pdf — opened; max spread, min size, all markets in the series, nothing paid at ≤50% uptime, nascency and spread patterns. Found.
- https://help.kalshi.com/markets/market-maker-program — opened; consistent two-sided liquidity, reduced fees, adjusted limits, 98% per 1h. Found.
- https://docs.kalshi.com/getting_started/market_lifecycle — opened; no `activated` event; may not be queryable right after `created`. Found.
- arXiv 2604.04220 (TimeSeek) — opened via https://arxiv.org/html/2604.04220 (abs and v1 variants are the same paper). Four models beat the market at Open+1; none at Close-1. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened. Found.
- Kalshi KXSTOPGAPLEN-27JAN01 / KXNUMSHUTDOWNS-27DEC31 (public MCP) — AL14 0.78/0.88, AL30 0.77/0.87 (vol 0), AL50 0.75/0.85, 200 lots; NUMSHUTDOWNS AL2 0.49/0.59, metadata updated 11-25. Match. Orderbook depth not re-pulled.
- fee arithmetic: correct (maker 100@0.79 → $0.30; net 2.7c).

## Evidence note (P6, 2026-12-09 22:10Z): sibling-implied fair on count ladders
On live Dec 10 NBA prop ladders (CHI-ORL, 175 rungs), a probit-linear leave-one-out fit misses held-out mids
with a systematic sign: the end rungs come out 2-11.5c low (threes: -11.5c on the 1+ rung, 10 of 10 negative)
and the interior +1.5 to +3c high. Prop templates are count-coherent (Poisson/negative binomial), and even a
negative binomial sibling fit misses by 1.4-3c on average. Before quoting at "sibling fair + 1c", measure the
leave-one-out error of your fit family on the ladder type, and make the edge larger than that error. Details:
`pods/P6/research/2026-12-09-prop-ladder-fit-audit.md`. Game totals (near-normal) fit within 1c.
