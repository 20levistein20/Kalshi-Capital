---
id: STRUCTARB-003
title: "SHELVE: cross-series dominance taker baskets (15-minute up/down vs hourly ladders; weekly vs Friday daily commodities) - identities are exact, but no fee-positive gap on simultaneous live books; snapshot 'gaps' are fetch-vintage"
family: structarb
mandate: P8, P3
author: "Researcher (research_daily 2026-12-10)"
status: rejected
claimed_by: null
created: 2026-12-10
---

## Hypothesis
Some Kalshi series settle on **the same number at the same instant** as another series, under a different
contract shape. Their prices must then nest:

1. **15-minute "up" contracts vs the hourly threshold ladder** (crypto: KXBTC15M/KXETH15M/KXSOL15M/KXXRP15M
   vs KXBTCD/KXETHD/KXSOLD/KXXRPD, and KXBTC/KXETH brackets). The 15M window that ends on the hour settles YES iff
   S_T ≥ X. S_T is the 60-second CF RTI average before T, the same print the hourly ladder uses. X is the target
   fixed at the window start. Every hourly rung "above K" is then either a subset (K ≥ X) or a superset (K < X)
   of the 15M YES, and each bracket is a subset of, or disjoint from, the 15M YES:
   - K ≥ X: buy 15M YES + rung NO; pays ≥ $1 in every outcome.
   - K < X: buy rung YES + 15M NO; pays ≥ $1.
   - Bracket disjoint from [X, ∞): buy both NOs; pays ≥ $1.
2. **Weekly vs Friday daily commodities** (KXGOLDW vs KXGOLDD, KXBRENTW vs KXBRENTD, and silver the same way). Both
   settle on the 1-minute candle close at Friday 5:00 PM EST from the same Pyth feed, so "above 3743.99" and
   "above 3740 / 3750" nest. The same holds for monthly (KXGOLDMON, KXBRENTMON) vs the Dec 31 daily.
3. **Gold 15M vs gold hourly** (KXGOLD15M vs KXGOLDH): same Pyth 1-minute candle at the same hour.

These are taker baskets, not fitted fairs: the payoff floor of $1 comes from the rules alone. The questions were
how often the books violate the nesting by more than both legs' taker fees, and at what displayed size.

**Answer: on simultaneous live reads, never.** The nesting band is 30-93c wide at the straddling rungs, and both
books sat well inside it. The only gaps are in engine snapshots, and those were fetched up to ~160 s apart across
series, so a gap there is time, not mispricing (LESSONS P8-01). **Recommend shelving.**

## Mechanism (why the edge exists and who is on the other side)
- **Who would be on the other side.** Retail 15M "up/down" takers; the 15M books are very deep (BTC 15M volume
  ~4.2M contracts on one window). The hourly ladder's fixed-width liquidity providers (ETH rungs show ~126-lot
  template stacks), whose quotes lag a fast BRTI move by seconds.
- **Why it mostly does not exist.**
  - The 15M target X is a 2-decimal average and almost never equals a rung. So the binding rungs are the two
    that straddle X: KXBTCD every $100 (…99.99), KXETHD every $5 (…4.99 / …9.99).
  - The slack between them, P(K_lo < S ≤ K_hi), is where the probability mass sits near expiry. It was 32c and
    38c for BTC and 50-93c for ETH in the live reads below.
  - A violation needs one book to be wrong by more than that band plus fees. Both books are re-quoted
    continuously by market makers who watch the same CF index.
- **The only plausible pocket** is the deep tails, where the band shrinks to about zero. Example: the 15M at
  0.999 (0.001 tick) against a rung whose last ask sits at 0.97 (0.01 tick, 1c floor). Fees there are tiny
  (0.22c/set at C=100), but the size is tens of lots and the gross is 1-3c.

## Markets and data
- **Kalshi series** (rules confirmed with `get_market` / `get_event_odds`; see Sources):
  - KXBTC15M vs KXBTCD: same source, same instant.
    - 15M: "simple average of the sixty seconds of CF Benchmarks' BRTI before 8:00 PM EST … is at least the
      simple average … before 7:45 PM EST".
    - KXBTCD: "simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 8 PM
      EST is above 49999.99".
    - Both: close_time 2026-12-10T01:00:00Z, expected_expiration 01:05:00Z.
    - **Edge case:** the 15M secondary rules round the final average "to the nearest 2 decimal places"; KXBTCD's
      text has no rounding clause. That matters only when |X − K| < 0.01, so skip such pairs.
  - KXETH15M vs KXETHD: same instant.
    - 15M names "CF Benchmarks' ETHUSDRTI"; KXETHD names "CF Benchmarks' Ethereum Real-Time Index (ERTI)".
      Both secondaries say "CF Benchmarks' corresponding Real Time Index (RTI)".
    - Very likely the same index, but the **name differs in the rules text**. Treat it as needing a rulebook
      confirmation before money.
  - KXGOLDW vs KXGOLDD: both events list settlement source "Pyth - Gold" with the same URL, and identical
    1-minute-candle rules text.
    - KXGOLDW-26DEC1117 closes 2026-12-11T22:00Z. The matching KXGOLDD-26DEC1117 was **not yet listed** at
      00:13Z Dec 10.
    - KXGOLDD-26DEC0417 returned 404, so no past Friday pair could be read. The daily lists about 36 h ahead:
      KXGOLDD-26DEC1017 shows last_updated 2026-12-09T09:50Z.
  - KXBRENTW-26DEC1117 (source "Pyth - Brent", 1-minute candle 5:00 PM EST): KXBRENTD-26DEC1117 returned
    HTTP 404 at 00:11Z. The KXBRENTD rules were **not opened**, so this pair is unconfirmed.
  - KXGOLD15M vs KXGOLDH: both use the Pyth gold 1-minute candle close at the hour (KXGOLDH-26DEC0920 lists
    "Pyth - Gold"). Identity exact.
  - **Excluded (source or time mismatch):**
    - KXINX15M vs KXINXU hourly. The 15M says "value of the S&P 500 index, as calculated by S&P Dow Jones
      Indices, … at 12:00 PM EST", with the target taken from a "1-minute candlestick". KXINXU says "S&P 500
      index value … at 12pm EST" under a "modified Source Agency". The wording does not establish the same
      print, so it is not an identity until the rulebook says so.
    - KXWTI15M vs KXWTI: KXWTI's title says "settlement price" (14:30 ET close_time). It is a different print.
  - **Already covered elsewhere, not repeated here:**
    - KXFED vs KXFEDDECISION: MACRO-001, MACRO-006.
    - KXCPICOMBO: MACRO-002.
    - CPI MoM vs YoY: MACRO-005.
    - KXECONSTAT duplicates: MACRO-007.
    - AAA gas daily/weekly/monthly: MACRO-008.
    - KXBTC/KXETH brackets vs KXBTCD/KXETHD: CRYPTOVOL-001 and the P8 bracket-ladder bots.
    - KXINX vs KXINXU: research/notes/index-sibling-identity.md.
- **Data it would need:**
  - Same-tick depth (`lv`) on both legs. The snapshot summary is unusable, because the engine fetches KXBTCD,
    KXETHD and KXINXU by series name first (config/fund.json `series_by_pod`). The 15M series come later in the
    same slow tick, and that tick takes ~164 s (data/ticks.jsonl, `ms` 164212).
  - Episodes hold depth for only one 15M book in all of 12-09 (KXBTC15M-26DEC082045-45), so the snapshot gaps
    cannot be cleaned retroactively.
  - Needs: the 15M target (snapshot `strike.floor`, type greater_or_equal) and `ctx.watch` of the 15M market plus
    the two straddling rungs from window start.
- **Clock:** fast (2 min) at best. A 2-minute tick sees each 15M window ~7 times, and fills can only come off
  the same tick's depth.

## Expected edge net of fees and spread, and capacity
Fee per leg = ceil(0.07 × C × P × (1−P)) in dollars, rounded up to the cent. All four series have maker fee 0 and
multiplier 1 (snapshot `fee` ['k', 1.0, 0]).

**Live, simultaneous reads (Kalshi connector, both legs fetched within ≤ 0.45 s):**

| time (UTC, Dec 10) | 15M (target) bid/ask | lower rung K_lo bid/ask | upper rung K_hi bid/ask | band width | best set gross | net |
|---|---|---|---|---|---|---|
| 00:45:5x BTC (49,935.52) | 0.54/0.55 (book) | T49899.99 0.74/0.75 | T49999.99 0.42/0.43 | 32c | 15M Y .55 + T49999.99 N .58 = −13c | < 0 |
| 00:51:38 BTC | 0.25/0.26 | T49899.99 0.46/0.48 | T49999.99 0.08/0.09 | 38c | 15M Y .26 + T49999.99 N .92 = **−18c** | −19.87c (C=121) |
| 00:57:27 BTC | 0.002/0.003 | T49899.99 —/0.01 | T49999.99 —/0.01 | n/a | no NO offer on either rung (no YES bid) | — |
| 00:45:5x ETH (1,497.54) | 0.57/0.58 (book) | T1494.99 0.82/0.83 | T1499.99 0.31/0.34 | 50c | −26c | < 0 |
| 00:51:42 ETH | 0.49/0.50 | T1494.99 0.82/0.83 | T1499.99 0.19/0.21 | 62c | 15M Y .50 + T1499.99 N .81 = **−31c** | −33.84c (C=50) |
| 00:57:33 ETH | 0.52/0.53 | T1494.99 0.96/0.99 | T1499.99 0.04/0.05 | 93c | −47c | < 0 |

Arithmetic for the 00:51:38 BTC best set, at C = 121, the YES-bid size behind the NO ask:
- 15M YES leg at 0.26: 0.07 × 121 × 0.26 × 0.74 = 1.6296, so the fee is **$1.63**.
- T49999.99 NO leg at 0.92: 0.07 × 121 × 0.92 × 0.08 = 0.6234, so the fee is **$0.63**.
- Fees come to 1.87c per set, against a gross of −18c. **No live set came within 13c of zero gross.**

**Engine snapshots, 12-09 (45 slow-tick snaps; script in the session scratchpad, read-only on data/snaps):**
- Coverage: 28 observations of a 15M market with at least one same-close rung in another series.
  - BTC 8, ETH 7, SPX 6, GOLD 3, SOL 2, XRP 1, WTI 1.
  - The WTI pair is excluded (different print) and the SPX pairs are not confirmed (see above).
- 8 observations show gross > 0 and 6 show net ≥ 1c at displayed size. Worked fee arithmetic, as
  ceil(0.07·C·P·(1−P)):

| snapshot | set | C | fees | gross | net |
|---|---|---|---|---|---|
| 15:53 BTC | 15M Y .13 + T50699.99 N .80 | 1,947 | $15.42 + $21.81 = 1.91c/set | 7.0c | **5.09c, $99** |
| 20:58 BTC (1.4 min to close) | T49999.99 Y .84 + 15M N .001 | 129 | $1.22 + $0.01 | 15.9c | 14.95c |
| 19:57 BTC | T49799.99 Y .82 + 15M N .035 | 91 | $0.95 + $0.22 | 14.5c | 13.2c |
| 19:57 ETH | T1484.99 Y .97 + 15M N .001 | 68 | $0.14 + $0.01 | 2.9c | 2.68c, $1.82 |
| 17:55 ETH | T1499.99 Y .97 + 15M N .014 | 423 | $0.87 + $0.41 | 1.6c | 1.3c, $5.49 |

- **These are not trustworthy.**
  - The same pair swings from −19c to +16c between consecutive hours. The two big BTC gaps (14.5c, 15.9c) are on
    the deepest crypto book on Kalshi: 15M BTC YES bid size 1,016,650 at 20:58.
  - By LESSONS P6-07, an "edge" far above any plausible error is a bug. By P8-02, a 16c+ gross on a liquid book
    is a bug until both rules are read. Both rules were read and the identity holds, so the remaining
    explanation is fetch vintage, as in P8-01.
  - The KXBTC vs KXBTCD control, fetched adjacently by series, shows 2 gross > 0 out of 107,579 pairs over the
    same snaps.
- **Gold 15M vs KXGOLDH:** 8 pairs, max gross −0.8c, 0 ≥ 0.
  - Live: KXGOLDH-26DEC0920 at 00:14:21Z was a template: ask 0.10-0.12 × 82 lots, no bids, volume 0.
  - The KXGOLDW book (T3743.99 0.77/0.80, 100 × 1,025 lots) and the KXBRENTW book (T88.99 0.39/0.40, 500 × 3)
    are real. The Friday daily they would pair with was not listed, so that pair is unmeasured.

**Break-even.**
- Mid-ladder legs (0.50/0.50) need > 3.5c gross at C=100.
- Deep-tail legs (0.97 / 0.001) need only 0.22c at C=100 (0.40c at C=10, because of the cent ceilings).
- So the only fee-viable pocket is tails, where displayed size was 68-423 lots and gross 1.6-2.9c. That is
  under $6/set even if real.

**Capacity, if anything is real:** about $2-6 per tail set and a handful of sets per day. That is noise next to
the structarb arm's −$9/$10k, and below the cost of a depth-watch slot (fund depth is at its 220 cap per
pods/P8/NOTES.md).

## Kill condition (pre-declared)
Recommended now: **shelve** and seat nothing. If a PM still wants evidence, run shadow-only, with no orders:
- **Scope:** 14 days, 2026-12-10 to 2026-12-24.
- **What qualifies as a set:**
  - Both legs' `lv` depth comes from the same fast tick.
  - Each leg has at least 25 contracts at the price used.
  - The set is at least 3 minutes before close, so before the 60-second averaging window.
  - |X − K| ≥ 0.01.
  - Worst-case payoff is at least $1 by the rules.
  - Net is ≥ 1c per set after ceil-to-cent taker fees on both legs at that size.
- **Kill (status → killed)** if fewer than 10 qualifying sets are logged across BTC/ETH/SOL/XRP and gold, or if
  their summed capturable net is under $25.
- **Hard kill at once** if any logged set would have paid less than $1 at settlement. That means a rules or
  identity error: check the ETHUSDRTI/ERTI naming first.
- **Weekly vs Friday daily commodities:** log the 2 Fridays (Dec 11, Dec 18) with both events listed. Kill the
  sub-idea if 0 sets clear 1c net at ≥ 25 lots across gold, Brent and silver on both Fridays.
- **If the shadow log passes:** seat a taker with max_qty 50. Kill after 30 executed sets if realised net is
  below +0.5c/set or any set settles below its computed worst case.

## Risks and failure modes
- **LESSONS P8-01 (mixed vintage), the main one.** Every snapshot "arb" found here is a cross-series pair whose
  legs come from different stages of a ~160 s fetch. A paper bot that prices from the summary would "fill"
  stale quotes and book P&L that would not exist live. Only same-tick depth on both legs counts.
- **LESSONS P8-02 (same measured quantity).**
  - The 15M's 2-decimal rounding and the hourly ladder's unrounded average differ at the cent.
  - ETHUSDRTI vs ERTI naming.
  - KXINX15M vs KXINXU print definitions.
  - KXWTI settlement vs 1-minute candle.
- **LESSONS P6-07 (edge > 2× validated error is a bug).** The 15c snapshot gaps fail this test on their face.
- **LESSONS P1-03 / P1-01 (decision clock).** Inside the final 60 s the averaging window is partly observed. A
  set taken there is information-driven, not an identity, and partial fills are adversely selected.
- **Partial-set risk (P8-01, P8-03).** The 15M book is 10-1,000× deeper than the rungs, so the rung leg is the
  one that misses. Size each set as if the rung leg will not fill.
- **Overlap.** P3 and P8 already watch KXBTC/KXETH brackets and KXBTCD/KXETHD rungs on the same subject
  U:BTC@close, which shares the per-subject caps.

## Sources (each opened by the author; the reviewer opens them again)
No web page was successfully opened this session. Two fee pages were requested and **blocked** (permission not
granted), so nothing here relies on them:
- https://docs.kalshi.com/getting_started/fee_rounding (blocked)
- https://kalshi.com/docs/kalshi-fee-schedule.pdf (blocked)

The fee formula used is the brief's, matching STRUCTARB-001's reviewed sources.

**Kalshi connector, public reads only (timestamps = `fetched_at`, UTC, 2026-12-10):**
- `get_market` KXBTC15M-26DEC092000-00:
  - 00:13:34: status initialized, rules quoted above, incl. "rounded to the nearest 2 decimal places".
  - 00:45:50: target $49,935.52, 0.53/0.54.
  - 00:51:38: 0.25/0.26, sizes 3,347 / 7,506.
  - 00:57:27: 0.002/0.003.
- `get_market` KXBTCD-26DEC0920-T49999.99:
  - 00:13:32: rules "BRTI before 8 PM EST is above 49999.99", no rounding clause; close 01:00Z, exp 01:05Z.
  - 00:51:38: 0.08/0.09, bid size 121.
  - 00:57:27: —/0.01.
- `get_market` KXBTCD-26DEC0920-T49899.99: 00:51:38 0.46/0.48 (859 / 67.46); 00:57:27 —/0.01.
- `get_market_orderbook`, ~00:46 (no timestamp field): KXBTC15M-26DEC092000-00, KXBTCD-26DEC0920-T49899.99,
  KXBTCD-26DEC0920-T49999.99, KXETH15M-26DEC092000-00, KXETHD-26DEC0920-T1494.99, KXETHD-26DEC0920-T1499.99.
  Top levels as in the table.
- `get_market` KXETH15M-26DEC092000-00:
  - 00:19:50: rules "CF Benchmarks' ETHUSDRTI".
  - 00:45:50: target $1,497.54, 0.62/0.63.
  - 00:51:42: 0.49/0.50.
  - 00:57:33: 0.52/0.53.
- `get_market` KXETHD-26DEC0920-T1494.99: 00:51:42 0.82/0.83, rules "CF Benchmarks' Ethereum Real-Time Index
  (ERTI)"; 00:57:32 0.96/0.99.
- `get_market` KXETHD-26DEC0920-T1499.99: 00:51:42 0.19/0.21 (50 / 15); 00:57:33 0.04/0.05.
- `get_event_odds` KXBRENTW-26DEC1117 (00:11:16): source "Pyth - Brent", 1-minute candle 5:00 PM EST Dec 11,
  DIRECNET; T88.99 0.39/0.40.
- `get_event_odds` KXBRENTD-26DEC1117 (00:11): HTTP 404.
- `search_markets` "brent crude oil price Dec 11 2026" (00:11:19): lists KXBRENTD-26DEC1017, KXBRENTW-26DEC1117,
  KXBRENTMON-26DEC3117, KXBRENT15M, and KXWTIW-26DEC1114 (close 19:30Z).
- `get_market` KXGOLDW-26DEC1117-T3743.99 (00:13:39): 1-minute candle rules, 0.77/0.80.
- `get_event_odds` KXGOLDW-26DEC1117 (00:13:52) and KXGOLDD-26DEC1017 (00:13:49): both "Pyth - Gold", same URL.
- `get_event_odds` KXGOLDD-26DEC0417: HTTP 404.
- `search_markets` "gold price Dec 11 2026 5:00 PM" (00:13:45): no KXGOLDD-26DEC1117 listed yet.
- `get_market` KXGOLD15M-26DEC092000-00 (00:13:55): "close price of the 1-minute Pyth GOLD candlestick".
- `get_event_odds` KXGOLDH-26DEC0920 (00:14:21): "Pyth - Gold"; asks 0.10-0.12 × 82, no bids.
- `get_market` KXINX15M-26DEC091200-00 and KXINXU-26DEC09H1200-T7254.9999 (00:13:59): rules texts as quoted
  above; both result "no".

**Repo data (read-only):**
- data/snaps/2026-12-09/*.json.gz and data/snaps/2026-12-10/0001.json.gz: 45 snaps.
- data/episodes/2026-12-09/steps.jsonl.gz: only 1 15M depth book.
- data/ticks.jsonl: slow tick `ms` 164212.
- config/fund.json: series_by_pod lists KXBTCD/KXETHD/KXINXU.
- engine/adapters/kalshi.py `fetch()`: series first, then close-time windows.

## Review (source check, 2026-12-10)
- verdict: PENDING. The Head of Research (bell A) did not open the cited sources: the shift overran its 25 minutes while the researchers worked, and the claim expired. The next research_daily must source-check this file before any PM claims it. See research/REVIEW-2026-12-10-bellA.md.

## Review (source check, 2026-12-11, bell A)
- verdict: VERIFIED; `status: rejected` on the author's own SHELVE (no fee-positive gap on simultaneous books).
- The file cites no web sources. Re-read via Kalshi `get_event_odds` KXBRENTW-26DEC1117 (00:20:45Z): source "Pyth - Brent", 1-minute candle at 5:00 PM EST Dec 11, "rounded to the nearest 2 decimal places", DIRECNET. Matches the file.
- The 15M/hourly reads are of markets that have since settled and can't be re-checked. The conclusion that snapshot gaps are fetch-vintage artifacts rests on the author's timestamps and is consistent with LESSONS P8-01/P8-09.
