---
id: CRYPTOVOL-001
title: Bracket = threshold difference — 3-leg lock scan and sibling-anchored maker quotes on thin KXBTC/KXETH brackets
family: cryptovol
mandate: P3
author: senior researcher (P3/P4 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
A KXBTC range bracket [k, k+w) and the two KXBTCD thresholds of the same hourly event are the
same random variable: 1{k ≤ S < k+w} = 1{S ≥ k} − 1{S ≥ k+w}, with S the identical settlement
value (60-second simple average of CF Benchmarks BRTI before the hour). The threshold book is
deep and active; the bracket book is thin. So the bracket's fair value can be read off Kalshi's
own liquid sibling — no external model — and the bracket can be (a) locked against the two
thresholds when quotes cross, or (b) quoted post-only inside its own spread around the
sibling-implied mid. Same for KXETH vs KXETHD ($5 strikes).

## Mechanism (why the edge exists and who is on the other side)
- Liquidity is split across two products on one underlying. At 22:30Z on 2026-12-01 (event
  KXBTC/KXBTCD-26DEC0118), the ATM threshold KXBTCD …T60199.99 showed 24h volume ~63.9k and
  ~900–1,800 contracts per level for 10 levels, while the matching bracket KXBTC …B60250 showed
  24h volume ~2.1k and touch sizes of 1–262 contracts (B60350 ask size 1.0). Market makers
  concentrate on the threshold ladder; bracket quotes are wider and refreshed less.
- Counterparty: bracket takers (retail "pick the range" demand) who cross the bracket spread,
  and resting bracket orders left stale relative to the sibling ladder.
- Why this is not "model vs Kalshi": the fair comes from Kalshi's own deeper book, which the
  lessons say is usually right. We bet only that the thin book converges to the thick one.

## Markets and data
- Kalshi series: KXBTC (brackets, $100 wide, ~186 strikes per hourly event, e.g. B49700 tail to
  T68299.99 tail on 26DEC0118), KXBTCD (thresholds every $100); KXETH ($5 brackets), KXETHD ($5
  thresholds). Hourly events close on the hour (close_time …T23:00Z for the 6 pm EST event),
  expected_expiration 5 min later; settle inside any evaluation window.
- Data: yes/no bid/ask + sizes for the bracket and both bounding thresholds (all from ctx
  markets); top-5 depth and prints for watched brackets; settled results. No external feed is
  needed for the fair; Coinbase spot (ctx.ext) is used only to select which strikes to watch
  (within ±3 brackets of spot).
- Clock: fast (2 min). The sibling mid moves with spot; quotes must be re-anchored every fast
  tick or cancelled.

## Expected edge net of fees and spread, and capacity
Fees: KXBTC/KXBTCD/KXETH/KXETHD are not in the July 2026 schedule's maker-fee list, so maker
fee = 0; taker = ceil(0.07·C·P·(1−P)). (The engine's per-market fee settings override this.)

(a) Lock. Buy bracket YES at a_B, buy T(k+w) YES at a_H, buy T(k) NO at (1 − b_L). Payoff is $1 in
every state. Profit per set = b_L − a_H − a_B − fees.
Observed snapshot (22:30Z): b_L(≥60,200)=0.52, a_H(≥60,300)=0.23, a_B(60,200–60,299)=0.32 →
0.52 − 0.23 − 0.32 = −0.03 before fees. No lock. Fees for C=100 at those prices:
ceil(0.07·100·0.32·0.68)= $1.53; ceil(0.07·100·0.23·0.77)= $1.24; ceil(0.07·100·0.48·0.52)= $1.75 →
4.52c per set. A lock therefore needs b_L − a_H − a_B ≥ 4.6c. Expect this to be rare; the module
is cheap to run and has zero model risk, but no P&L is budgeted for it.
The adjacent bracket B60150 (0.28/0.29) also sat inside its sibling band (0.80−0.53=0.27 to
0.81−0.52=0.29). The two books were coherent at the snapshot.

(b) Anchored maker (the main leg). Sibling-implied band for the bracket:
[ b_L − a_H , a_L − b_H ] (here [0.29, 0.31]). Post bracket YES bid at floor(mid_sib − 1c) and YES
ask (= NO bid) at ceil(mid_sib + 1c), only when that is inside the bracket's current spread, and
cancel/replace every fast tick. Gross capture ≈ 1c per filled contract vs sibling mid; maker fee 0.
Adverse selection is the unknown: fills happen only when a print sweeps our level (queue model),
which is more likely when spot has just moved against us. Target net edge at fill, measured
against the sibling mid 5 min after fill: +0.5c/contract. This is a target, not a measurement.
Capacity: bracket near-ATM 24h volume ~2–3.5k contracts per strike per hourly event (snapshot);
the binding limit is sizing: worst-case loss ≤ $50 per market and ≤ $150 per subject on a $10k
bot. The subject is the whole hourly event for that underlying across BOTH series (KXBTC +
KXBTCD of the same hour). At 0.30 entry, $50 buys ≈166 contracts in one bracket. Expected P&L at
target ≈ 0.5c × ~300 filled contracts/hour-event × fill rate (unknown) — on the order of $1 per
event, $10–25/day if fills come.

## Kill condition (pre-declared)
- Maker leg: kill if after 400 maker fills or 14 calendar days (whichever first) the mean signed
  edge (sibling mid at fill+5 min − fill price, for YES buys; reversed for sells) is below +0.3c
  per contract, or net P&L at settlement is < 0.
- Lock module: drop (no P&L effect) if no lock with ≥ 4.6c net appears in 7 days of fast ticks.

## Risks and failure modes
- Sibling also stale: if the threshold book is stale too, anchoring to it adds nothing. Mitigate:
  skip quoting when the sibling spread > 3c or the sibling touch size < 50.
- Legging (lock): one leg fills, others move. Take the thinnest leg first, and only fire the lock
  when all three touch sizes ≥ set size.
- Lesson "a ladder is one SUBJECT sized as one bet": brackets and thresholds of one hourly event
  are one subject; the sizer must aggregate KXBTC and KXBTCD (and not treat them as separate).
- Lesson "price-pattern takers were removed": the maker leg uses no Kalshi price history; the lock
  is a payoff identity, not a pattern.
- Fee-schedule drift: if a maker multiplier is added to these series, recompute (at P=0.3 the
  maker fee would be ceil(0.0175·C·0.21) ≈ 0.37c/contract, eating most of the 0.5c target).

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi market KXBTC-26DEC0118-B60250 (public API via Kalshi MCP get_market / get_market_orderbook, 2026-12-01 22:30Z)](https://kalshi.com/markets/kxbtc/bitcoin-range/kxbtc-26dec0118) — rule: settles on the simple average of 60 s of BRTI before 6 pm EST; quotes 0.30/0.32 (book 0.31/0.32); 24h volume ~2.1k.
- [Kalshi market KXBTCD-26DEC0118 thresholds (same tools, same time)](https://kalshi.com/markets/kxbtcd/bitcoin-price-abovebelow/kxbtcd-26dec0118) — T60099.99 0.80/0.81, T60199.99 0.52/0.53 (10 levels of ~900–1,800 each side), T60299.99 0.22/0.23; 24h volume 64–75k.
- [Kalshi BTC contract terms](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/BTC.pdf) — Source Agency CF Benchmarks; underlying is the simple BRTI average for the minute before the time; post-expiration revisions ignored.
- [Kalshi fee schedule (effective July 7, 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — taker 0.07·C·P·(1−P); maker 0.0175 with multiplier 0 unless the series is listed; KXBTC/KXBTCD/KXETH not listed; rounding to a centicent.
- [Allium: Kalshi series fee changes](https://docs.allium.so/historical-data/predictions/kalshi/series-fee-changes) — standard schedule = taker multiplier 1, maker multiplier 0.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- Kalshi KXBTC-26DEC0118 (public get_market, 22:56Z) — checked; rule is the simple 60 s BRTI average before 6 pm EST; B60250 exists. The 22:30Z quotes could not be re-observed because the event was 4 min from close (book at 0.01). Volume had grown to ~3.9k, consistent with ~2.1k at 22:30Z.
- Kalshi KXBTCD-26DEC0118-T60199.99 (public get_market) — checked; same rule; deep book (10.9k at the ask); 24h vol now 168k (was quoted 64–75k earlier); quotes not re-observable near close.
- https://kalshi-public-docs.s3.amazonaws.com/contract_terms/BTC.pdf — opened; CF Benchmarks is Source Agency; simple BRTI average over the 60 s before the time; post-expiration revisions excluded. Claim found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. KXBTC/KXBTCD/KXETH/KXETHD are not in the maker list. Claim found.
- https://docs.allium.so/historical-data/predictions/kalshi/series-fee-changes — opened; standard schedule = quadratic, taker 1, maker 0. Claim found.
- fee arithmetic: correct (1.53 + 1.24 + 1.75 = 4.52c per set at C=100; maker-if-added ≈0.37c at P=0.30). Cent ceilings are conservative vs the PDF's centicent rounding.
