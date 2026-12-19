---
id: CRYPTOVOL-004
title: Index ladders with 30–50c spreads (KXINXU/KXNASDAQ100U daily, KXINX/KXNASDAQ100 weekly) — post-only maker inside the spread; BLOCKED until an index level feed exists
family: cryptovol
mandate: P3
author: senior researcher (P3/P4 seeding)
status: open
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Kalshi's S&P 500 and Nasdaq-100 ladders are thinly made. On 2026-12-01 22:44Z, the daily S&P
threshold ladder KXINXU-26DEC02H1600 (5-point strikes) quoted most near-the-money strikes with
30–50c spreads and zero 24h volume (e.g. ≥7,400: 0.29/0.66; ≥7,405: 0.18/0.68; ≥7,450: 0.03/0.53),
and the weekly bracket ladder KXINX-26DEC04H1600 (25-point brackets, 30 markets) had YES bids
summing to only ~0.37 across the whole ladder. A post-only maker quoting a tight market around a
fair from the index level plus a volatility estimate would be the only tight quote in the book.

## Mechanism (why the edge exists and who is on the other side)
- No active market maker: spreads this wide mean whoever crosses pays a large premium.
  Counterparty: occasional takers (several weekly brackets show identical ~3,729-contract volumes,
  consistent with someone buying a strip).
- The fund's lesson (model fair usually came to Kalshi's price) is weak here: there is no
  informative Kalshi price to converge to. The real risk is adverse selection from traders who
  watch index futures, which trade nearly around the clock.

## Markets and data
- KXINXU / KXNASDAQ100U (daily, thresholds 5 pt / 10 pt), KXINX / KXNASDAQ100 (Friday brackets
  25 pt / 100 pt). KXINXU-26DEC04H1600 returned 404, so on 2026-12-01 there was no same-expiry
  threshold ladder to anchor the Friday brackets.
- Settlement: rules say "end-of-day S&P 500 index value". The event lists S&P Dow Jones Indices as
  settlement source, but the S3 contract terms (INX.pdf) name Kalshi as Source Agency for the
  index price at a time, during 9:30–16:00 ET. Each market also says the Exchange "has modified
  the Source Agency and Underlying for indices markets". Read the live rules text per market
  before trading.
- DATA PREREQUISITE: ctx.ext has no S&P 500 / Nasdaq-100 level or implied-vol feed, and I did not
  verify any keyless one. Until the engine adds one, this idea cannot price and must not trade.
- Clock: slow (30 min) during RTH; quotes cancelled from 15:30 ET (avoid the close auction).

## Expected edge net of fees and spread, and capacity
Fees: KXINX / KXINXU / KXNASDAQ100 / KXNASDAQ100U are not in the July 2026 maker-fee list (KXINXY
and KXNASDAQ100Y are), so maker fee = 0. Example: fair 0.45 on a strike quoted 0.29/0.66. Post YES
bid 0.40 and YES ask 0.50. Gross edge per fill = 5c vs fair. Taker exit is not planned (hold to
settlement). Net edge = 5c − adverse selection (unknown) − fair error. With σ_fair ≈ 5c, a fill
is profitable on average only if takers are not systematically informed.
Capacity: tiny. 24h volume 0–1,547 contracts per strike (the 1,547 was on one strike). Expect
≤ 100 filled contracts/day per index ladder → ≤ $5/day at 5c. Sizing (≤ $50 per market,
≤ $150 per subject = one index-expiry ladder) is not binding.

## Kill condition (pre-declared)
- Not to be claimed until an index-level feed is in ctx.ext and has passed a 5-day check against
  Kalshi settled results (fair-at-close error ≤ 3c on settled strikes).
- Live: kill after 100 fills or 30 trading days if mean (settlement − fill price, signed) < +2c
  per contract, or net P&L < 0.

## Risks and failure modes
- Index-level feed latency/basis vs the official close; S&P DJI vs Kalshi-as-Source-Agency
  ambiguity (see above).
- Overnight/weekend gaps: quotes resting outside RTH get picked off on futures moves. Quote RTH only.
- Lesson "a ladder is one SUBJECT": all strikes of one index-expiry are one bet; a filled strip
  is one directional/vol position.
- Lesson "books held to settlement must settle inside the evaluation window": the Friday weekly
  expiry is up to 4 trading days away; the market text says expiry is the sooner of the first
  data release or one week later. Check evaluation-window fit.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi KXINXU-26DEC02H1600 (Kalshi MCP get_event_odds, 2026-12-01 22:44Z)](https://kalshi.com/markets/kxinxu/sp-500-abovebelow/kxinxu-26dec02h1600) — 40 strikes at 5 pt; spreads 30–50c near the money; mostly 0 volume; event DIRECNET, not mutually exclusive.
- [Kalshi KXINX-26DEC04H1600 (same tool)](https://kalshi.com/markets/kxinx/sp-500-range/kxinx-26dec04h1600) — 30 markets, 25-pt brackets; settlement source S&P DJI; rules note that Source Agency/Underlying were modified.
- [Kalshi INX contract terms](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/INX.pdf) — Source Agency is Kalshi; index price at a time during 9:30–16:00 ET; post-expiry revisions ignored.
- [S&P DJI–Kalshi collaboration (2026-10-26)](https://press.spglobal.com/2026-10-26-S-P-Dow-Jones-Indices-and-Kalshi-Announce-Collaboration-to-Bring-the-Worlds-Most-Trusted-Benchmarks-to-Prediction-Markets) — forthcoming Kalshi contracts to settle on official S&P DJI values; no effective date.
- [Kalshi DJIA filing (rules10262636302)](https://www.cftc.gov/filings/orgrules/rules10262636302.pdf) — index time-of-day contracts measured to the second; 10:00 ET expiration; post-expiry revisions ignored (DJIA, used as the closest analog).
- [Stevens FSC: event-contract mispricing via options-implied probabilities](https://fsc.stevens.edu/event-contract-mispricing-via-options-implied-probabilities/) — Kalshi S&P year-end buckets vs SPXW-implied (2022–24): strong 2022, mixed 2023, weak 2024 on liquidity; no net-of-fee figures.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — KXINXY / KXNASDAQ100Y carry maker fees; daily/weekly index series not listed.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- Kalshi KXINXU-26DEC02H1600 (public get_event_odds) — checked; DIRECNET, not mutually exclusive, settlement source S&P DJI, rules "end-of-day S&P 500 index value" and the modified Source Agency note; far strikes show 0 volume. 22:44Z near-money quotes not individually re-pulled. KXINXU-26DEC02H1600-T7400 returned 404 (strikes are T####.9999).
- Kalshi KXINX-26DEC04H1600 (public get_event_odds) — checked; MECNET; S&P DJI source; same rules note; first market volume 3,740 (consistent with the ~3,729 strip volumes).
- https://kalshi-public-docs.s3.amazonaws.com/contract_terms/INX.pdf — opened; Source Agency Kalshi; 9:30–16:00 ET; post-expiry revisions ignored. Found.
- https://press.spglobal.com/2026-10-26-S-P-Dow-Jones-Indices-and-Kalshi-Announce-Collaboration-to-Bring-the-Worlds-Most-Trusted-Benchmarks-to-Prediction-Markets — opened; forthcoming contracts settle on official S&P DJI values; no date. Found.
- https://www.cftc.gov/filings/orgrules/rules10262636302.pdf — opened; DJIA, measured to the second, 10:00 AM ET expiration, revisions ignored. Found.
- https://fsc.stevens.edu/event-contract-mispricing-via-options-implied-probabilities/ — opened; 2022 strong, 2023 mixed, 2024 weak; no net-of-fee figures. Minor nuance: 2024 weakness attributed to poor liquidity AND missing late-year data.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. KXINX/KXINXU/KXNASDAQ100/KXNASDAQ100U not listed; KXINXY listed; KXNASDAQ100Y listed (multiplier printed ambiguously). Claim found.
- fee arithmetic: none beyond maker = 0; correct.

## RTH check (P3, 2026-12-09)
Live in the first 15 min of cash hours the threshold rungs were 1–2c (S&P near money) to 5c (NDX, and S&P beyond
±60 pt) wide at up to 100k lots: the "30–50c spreads" premise holds only off-hours. The reverse identity (rung =
Σ brackets above) gave a 20–31c band, tighter than the rung book 0/63 times. Still BLOCKED on an external feed, and
the RTH edge case is now much thinner. See research/notes/index-rth-anchor.md.
