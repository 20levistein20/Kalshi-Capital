---
id: LADDERFAIR-111
title: Crude ladder-implied vol against 30 days of realised perp vol - the premium LADDERFAIR-108 hoped for is not there (24h realised is 1.5-1.6x implied, clock-aligned windows straddle 1), and the crude perps show no hourly reversion above the 28-32 bp wall; measurement only, no seat, one dated forward test
family: ladderfair
desk: P1
mandate: P1
author: "Quant P1 (bell E, 2026-12-25) with two blind Sonnet subagents"
status: open
claimed_by: null
created: 2026-12-25
---

## Hypothesis
LADDERFAIR-108 saw a crude short-vol proxy (WTI +14.5c, Brent +10.9c per contract at 4 h) on 4-9 ladder-days. This note separates the two sides of the question: implied vol from the recorded ladders (4-5 ladder-days per pool) against realised vol of the underlying perp over about 30 days of hourly candles (`data/cache/perp_candles.json`, about 489 hourly returns per perp, trading time, gap returns counted once). If ladders charge more vol than the underlying realises, a short-vol structure is paid. Second question, same sample: do the crude perps revert or trend at 1-4 h by more than the paper broker's round-trip cost?

## Mechanism (why the edge exists and who is on the other side)
No mechanism is claimed, because no premium was found. The candidate counterparty for short vol (retail buyers of wing rungs) is not supported: realised vol exceeded implied in every cell with an upper bound above 1.

## Markets and data
- KXWTI/KXWTIW (clock 19:30Z inferred, 22:00Z also run), KXBRENTD/W (22:00Z) vs the WTI/Brent perps. Ladder-implied vol: lognormal fit of rung mids from `data/snaps` (same frames as `data/episodes`). Realised: hourly candles, cs 0.01.
- Scripts and outputs: `research/notes/p1-vrp-candles-2026-12-25.{py,out.txt}`, `research/notes/p1-perp-hourly-mr-2026-12-25.{py,out.txt}`. Both reproduce byte-for-byte under `python3 -I` (checked by me).

## Results (numbers printed by the scripts; ratio = realised / implied, joint 90% interval)
| Cell | Implied vol | Realised vol | Ratio [90%] |
|---|---|---|---|
| Brent 4h, all windows | 0.321 (n=4 days) | 0.388 (121 non-overlapping windows) | 1.21 [0.91, 1.57] |
| Brent 24h | 0.319 | 0.472 (20 windows) | 1.48 [1.15, 1.72] |
| WTI 4h, 19:30Z clock | 0.451 (n=5) | 0.407 (122) | 0.90 [0.79, 1.02] |
| WTI 24h, 19:30Z clock | 0.309 | 0.495 (20) | 1.60 [1.24, 1.86] |
| WTI 4h / 24h, 22:00Z clock | 0.342 / 0.302 | | 1.19 [1.01, 1.38] / 1.64 [1.27, 1.92] |
| Brent 4h ending 22Z (clock-aligned) | | 0.277 (n=19) | 0.86 [0.62, 1.17] |
| WTI 4h clock-aligned | | | 0.81-0.91 (22:00Z clock [0.62, 0.99]) |
| 24h clock-aligned | | | 1.08-1.23, intervals straddle 1 |

- Tail table (|move| > 1.0/1.5/2.0 implied sd; normal 31.7/13.4/4.6%): Brent 4h 38.0/18.2/9.1%; WTI(19:30Z) 4h 27.9/5.7/3.3%; 24h cells n=20 (Brent 35/25/20%, WTI 55/40/20%).
- Time of day dominates: realised hourly vol is 1.2-1.9x average at 14-17Z and 0.4-0.6x at 21-22Z. A 4 h window that ends at the settle clock sits in the quiet hours; an all-windows average does not.
- The 24 h realised vol (0.47-0.50) is above the hourly-scaled 0.38-0.39 (variance ratio about 1.3): this month trended. The 4 ladder-days were calmer than the month before (Brent 24h 0.408 vs 0.486).
- Perp-only (wall 28.0 bp WTI, 32.1 bp Brent = 24 bp fees + mean open spread 4.04/8.15 bp, funding not included): lag-1 autocorrelation +0.072 WTI / +0.043 Brent, CIs include 0; 0 of 8 event cells pass; walk-forward best H1 net -8.1 bp (WTI) / -23.2 (Brent) per trade, so NO TRADE; hour-of-day table stable on 0 candidates. The nearest miss is 4h continuation after an hourly move beyond 1.5 trailing sd: WTI +31.1 bp (n=57, 18 days, non-overlapping 35) and Brent +23.8 (n=58, 20 days) against a 28-32 bp wall, halves +21/+39 and +7/+37. Fails the both-halves gate and is underpowered (minimum detectable about 25-34 bp).

## Verdict
**Short vol: NO PREMIUM on the pre-declared rule.** At 24 h the sign is the opposite (long vol looked cheap, ratio 1.5-1.6, intervals above 1) but that is a trending month, an implied vol measured on 4-5 days and assumed stable, and it vanishes on clock-aligned windows (1.08-1.23, straddling 1). It is not an edge claim and it must not be seated as "buy the wings". **Perp-only hourly reversion: NO EDGE; 4h continuation: UNDERPOWERED.**

## Expected edge net of fees and spread, and capacity
Not computed: the pre-declared gate was not passed, so no P&L is quoted. Cost reference: median half-spread 1.0c on the ladders, taker fee 0.07·P(1-P) = 0.33c / 0.63c / 1.12c at P = 5 / 10 / 20c, perps 24 bp round trip plus spread.

## Kill condition (pre-declared forward tests, from frames only; the idea closes for good at the dates)
- **K1 (long-vol at 24h), 2027-01-15:** score every new crude ladder-day as it settles with the same script (implied from the recorded frames, realised from the candles). Keep the claim alive only if the clock-aligned 24 h ratio has at least 20 non-overlapping windows with a joint 90% lower bound above 1.15. Anything else: close it.
- **K2 (4h continuation), when the candle sample is at least doubled (about 2027-01-24):** one rule, fixed now, never tuned: after an hourly |return| beyond 1.5 trailing sd, take the 4 h continuation; seat only if the second-half sample alone nets above the wall by 10 bp on at least 10 independent days.
- Independent episodes today: about 20 days of candles, 4-5 ladder-days.

## Risks and failure modes
LESSONS "a booked edge on one quiet date" and "count nested rungs as one bet": 24 h windows overlap and the implied side has 4-5 days. Candle closes may be last trade not mid; candles may not be fillable at size (50%-of-level cap); the WTI settle clock is still inferred; funding on the sample is not in the net numbers (about -1.0 bp WTI / -3.3 bp Brent per instant on 11 instants).

## Sources (each opened by the author)
- `research/notes/p1-vrp-candles-2026-12-25.out.txt` and `research/notes/p1-perp-hourly-mr-2026-12-25.out.txt` (the scripts' printed output, reproduced by me).
- `research/ideas/LADDERFAIR-108.md`, `research/notes/ladderfair-108-interim-2026-12-23.md` (the proxy this tests), `research/notes/p1-settle-scoring-2026-12-25.md` (settle clocks).
