# OVERREACT-813: favourite-longshot calibration of settled commodity markets from public Kalshi history (2026-12-22)

Author: researcher subagent for the Head of Research. Paper only. Read-only on `data/`; no account tool called; nothing under `engine/ fund/ scripts/ strategies/` touched; no git.
Script: `research/notes/overreact-813-calibration-2026-12-22.py` (stdlib, about 3 s, `python3 -I`, reads only `research/notes/overreact-813-raw/` and `data/`). Output: `research/notes/overreact-813-calibration-2026-12-22.out.txt`
(292 lines, sha256 prefix 984491cdc613d8aa; **run twice after the final edit, once from the repo root and once from `/tmp`, byte-identical to the saved file**). Every number below is a line of that file.
Raw: `research/notes/overreact-813-raw/markets.jsonl` (104 finalized markets, fields transcribed by the author from `get_market` results), `probes.jsonl` (every call that returned 404/429 or only event metadata), three saved `search_markets` results, `sources.json` (figures read from the three papers).
Limits of the raw files: `get_market`/`get_event_odds` results came back inline, so `markets.jsonl` is the author's transcription of the fields below, not a byte copy of the tool output; any row can be re-checked with `get_market <ticker>` (the finalized fields do not change; `volume_24h` and `fetched_at` do).

## Verdict (read this first)

1. **The public connector cannot supply a pre-close price history, so it cannot calibrate the favourite-longshot bias; the sample says nothing about the rule.** `get_market` on a finalized market returns `result`, `last_price_dollars`, volume and open interest, **no trade timestamp, no quote history, an empty order book**. `search_markets` never listed a settled event in 3 queries (all returned events were open), and `get_event_odds` returns `markets: []` for a settled event. A settled market is reachable only by guessing its ticker.
2. **The one price field, `last`, is mostly terminal.** 55 of 104 reached markets (52.9%) print at exactly 1c or 99c and all 55 point at the realised outcome (script section 2). On the 26 markets of 12-20/12-21 that the ledger also saw, the ledger's last trade at close minus 1 h differs from the connector's terminal last by 0.113 on average, and 5 markets whose terminal print is 1c/99c traded between 3c and 97c an hour earlier (gold 3618: 0.44 → 0.94; natural gas 3.135: 0.44 → 0.02; silver 42: 0.53 → 0.99; section 3b). A calibration table built on `last` is therefore close to a table of the outcomes themselves.
3. **Reach: about 8 weeks, and only series whose strikes can be guessed.** 104 settled markets in 28 independent settlement events across 16 series, from 2026-10-26 (AAA weekly gas) to 2026-12-21. Nothing earlier was found for AAA weekly (404 on 7 strikes of 2026-10-19 and 3 strikes each of 10-12 and 10-05; the 09-14 event lookup hit a 429 and counts as not probed), AAA monthly (Oct 31 reached; Sep 30 404 on 9 strikes, Aug 31, Jun 30 and May 31 on 1 each), or Brent monthly (Nov 30 reached; Oct 30 404 on 8 strikes). The ceiling may be a venue archive cut-off, or only my strike guesses failing: **I cannot tell them apart** (INFERENCE). Daily ladders before 12-20 return 404 (matches earlier notes).
4. **What the sample shows, with every caveat attached (n = 104 markets, 28 clusters):** 28 markets with a YES last of 2-10c: 0 YES (15 events), BUY-NO net +3.43c/contract after fee, 90% event-cluster bootstrap [+2.39, +4.21]; 14 markets with a YES last of 90-98c: 14 YES, BUY-YES net +3.73c. That is the textbook shape, **but** these are mostly terminal prints (not tradable before close), the strikes were chosen by me near the settle, the sample is 8 weeks, and 10 of the 28 longshots sit in two events (Brent month end 6, diesel month end 4) on one date.
5. **The rule I pre-register is not supported or contradicted by this sample: SILENT.** Applied to the connector's terminal prints as if they were 4 h prices it would have won 8 of 8 (+5.72c) on 3 events of one date, but its parameters were fixed after the raw results were read, and the timing of the prints is unknown (section 4a). On dated ledger prices (12-21 only) 5 qualifying rungs on 2 settled subjects all expired NO, +3.54c (4b); at the NO ask with a YES bid of 3-10c at 4 h: 5 rungs, 4 subjects, 0 YES, +4.29c, but 70 of the 83 rungs with a last trade at or below 10c had **no YES bid at all** (4c). One day, 4 subjects: consistent with luck under a calibrated ladder, and with a real bias.
6. **Pre-registered re-test:** see the idea file, `research/ideas/OVERREACT-813.md`. Resolving +1c/contract at 2 SE at a 5c wing needs about 1,900 independent contracts (section 5): at the script's assumption of about 3 independent contracts a day that is 633 days, so only a large effect (about +1.7c net, the Kalshi paper's illustration) is testable, in about 422 contracts.

## Reachability table

| series | what | settled events reached | markets | closes | 404 probes | earliest event date probed (any outcome that proved the call worked) |
|---|---|---|---|---|---|---|
| KXAAAGASW | AAA gas, weekly (Monday) | 9 | 24 | 2026-10-26 … 12-21 | 22 | 2026-10-05 |
| KXAAAGASM | AAA gas, month end | 2 (Oct 31, Nov 30) | 18 | 10-31, 11-30 | 13 | 2026-05-31 |
| KXAAAGASD | AAA gas, daily | 2 (12-20, 12-21) | 5 | 12-20, 12-21 | 1 | 2026-12-19 (event 404; daily ladders start 12-20) |
| KXAAAGASMINM | AAA gas, monthly min (path) | 1 (Nov) | 3 | 11-25, 11-30 | 0 | 2026-11-25 |
| KXDIESELD | AAA diesel, daily | 2 | 4 | 12-20, 12-21 | 0 | 2026-12-20 |
| KXDIESELW | AAA diesel, weekly | 2 (12-14, 12-21) | 3 | 12-14, 12-21 | 4 | 2026-12-07 |
| KXDIESELMON | AAA diesel, month end | 1 (Nov 30) | 7 | 11-30 | 3 | 2026-11-30 |
| KXBRENTMON | Brent 5pm ET month end (Pyth) | 1 (Nov 30) | 11 | 11-30 | 8 | 2026-10-30 (404 at 8 strikes) |
| KXNATGASMON | natural gas month end (Pyth) | 1 (Nov 30) | 9 | 11-30 | 0 | 2026-11-30 |
| KXSILVERMON | silver month end (Pyth) | 1 (Nov 30) | 8 | 11-30 | 0 | 2026-11-30 |
| KXWTI, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD, KXNATGASD | daily ladders | 1 each (12-21) | 2 each, 12 | 12-21 | 1 (KXWTI-26DEC2018 event 404) | 2026-12-20 |
| KXGOLDMON | gold month end | event exists (get_event_odds) but 0 markets reached | 0 | – | 8 | 2026-11-30 (strike grid not guessed) |
| KXGOLDW | gold weekly | event KXGOLDW-26DEC1713 → 404 | 0 | – | 9 | 2026-12-17 |
| KXCOPPERMON, KXAAAGASMAXM, KXWTIHIGHM, KXWTIDIRY | month end copper, month max, WTI month high, WTI year end | 0 | 0 | – | 2, 3, 1, 1 | 2026-11-30 |
| ALL | | 28 | 104 | | 52 | |

How I reached them: ledger ticker shapes (`data/snaps`) give the grids (AAA weekly 0.02 steps in 4 decimals; Pyth monthly `.99` / `.x99` steps); then one `get_market` call per guessed rung, up to 8 in parallel (`get_event_odds` returned HTTP 429 on most attempts, `get_market` rarely). Hit rate 67% on the series where at least one market was reached (104 hits to 52 404s).
**Independent settlement events per family (clusters):** AAA retail fuel 18 events (61 markets), exchange/Pyth ladders 9 (40), path 1 (3). **Independent subjects** are fewer: D and W ladders of one date are one number, Brent and WTI co-move, and all three Nov-30 Pyth ladders share one date.

## What the connector does not return (survivorship and reporting limits)

- No listing of settled markets: the sample is the tickers I guessed, chosen **near the settle bracket** (to find the bracket quickly), so near-money rungs are over-represented and the true wing population is under-sampled. Selection by outcome knowledge, not by price.
- A 404 does not distinguish "no such market" from "wrong strike string"; cancelled/delisted markets would be invisible to me. All 104 reached markets have status `finalized`; none was voided.
- No trade timestamp, no quote history, no volume by time: `last` may be minutes or days before close. `volume_24h_fp` on a finalized market is a rolling number as of the fetch (non-zero only for markets that traded in the last 24 h before my fetch), so it cannot date the last trade.
- Two events listed `closing 12-22 04:59Z` were still `active` at 05:00Z (AAA gas and diesel daily 12-22): close is not settlement; both excluded.
- The AAA min path market (KXAAAGASMINM-26NOV30, below $3.60) closed on 2026-11-25 14:23Z, long before the month end: `close_time` of a path market moves with its resolution.

## Calibration (all from the `.out.txt`, section numbers are its sections)

**Section 2a, connector `last`, pooled (n 104 markets, 28 events):** 1-4c: 41 markets, 24 events, YES 0, BUY-NO net +1.50c [+1.28, +1.78]; 5-9c: 6 markets, 2 events, YES 0, +5.91c [+5.37, +7.01]; 10-19c: 4 markets (4 events), YES 1 (a 15c AAA gas weekly 3.34 rung), −13.03c; 20-29c: 2 markets, YES 1; 60-69c: 1 market, YES 1; 80-89c: 2 markets, YES 2; 90-94c: 5 markets (3 events), YES 5; 95-99c: 43 markets (24 events), YES 43. Net after fee `ceil(0.07·C·P·(1−P))` at C = 100, at the last print as the fill price (no spread). Intervals resample events; they are narrow because almost every bucket is one-sided, which is a property of the terminal print, not of precision.
**By family (2b):** exchange/Pyth ladders 40 markets / 9 events (longshot 5-9c: 6 markets, 2 events, 0 YES); AAA retail 61 / 18 (the 10-19c, 20-29c and 60-69c prints that went YES are the 3.34 gas rungs of 12-21 and a diesel rung: stale mid-day prints on the one contested rung); path 3 / 1.
**Wings vs money (2c):** only 51 markets in 15 events have a settle bracket narrow enough (≤2% of its midpoint) to place; near (<1%) 32 markets, YES 0.531, mean price 0.467; mid (1-3%) 8; far (≥3%) 11. Not volatility-scaled; descriptive only.
**By time before close:** not possible from the connector (no timestamps). The only dated prices are the ledger's, section 3 (12 events closed 12-20/12-21 = 10 settled subjects, frames 4 h / 2 h / 1 h before close): 4 h: 211 rung-prints, 1-4c bucket 81 prints, 9 subjects, YES frequency 0.025 (2 of the 81 went YES) against a mean price 0.015; these reproduce the LADDERFAIR-106 / P8-AAA one-day picture and add no independent day.

## Sources (opened by me; figures are in `overreact-813-raw/sources.json`)

- Burgi, Deng, Whelan, "Makers and Takers: The Economics of the Kalshi Prediction Market", author-hosted PDF https://www.karlwhelan.com/Papers/Kalshi.pdf (stored copy retrieved 2026-12-21): 313,972 contract prices, 46,282 distinct Yes contracts, 12,403 events, Kalshi inception 2021 to April 2025; post-fee average return makers −9.64%, takers −31.46%; contracts costing 10c or less lose over 60% on average; categories tested: all, financials, climate/weather, crypto, politics, entertainment, economics, other; **no commodity, oil, gold or energy category**. The CESifo WP12122 PDF (ifo.de) was **not opened** (fetch refused); the −11.99% maker figure in the fund's notes is from that version and is not verified here.
- Page and Clemen (2013), Economic Journal, Intrade, https://people.duke.edu/~clemen/bio/Published%20Papers/45.PredictionMarkets-Page&Clemen-EJ-2013.pdf (stored copy 2026-12-20): 1,787 markets, 512,612 transactions; a 0.20 price corresponds to a 15.3% frequency, 0.80 to 87.4%; the bias grows with time to expiry; near 0 and 1 roughly calibrated.
- Nam Anh Le, "Decomposing Crowd Wisdom", arXiv 2602.19520v1, https://arxiv.org/html/2602.19520v1 (stored copy 2026-10-03; first 100,000 of 275,005 characters read): Kalshi 64.7M trades, 210,608 contracts to 2025-12-31; calibration slope 0.99 within one hour of resolution rising to 1.32 beyond one month; commodities not among the Kalshi domains listed. **Relevant to this note:** the bias is measured at long horizons and is absent in the last hour, which is where a terminal print lives.
