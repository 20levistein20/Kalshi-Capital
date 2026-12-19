---
id: MACRO-009
title: PCE headline-vs-core spread pinned by the already-published CPI energy/food prints (KXPCEHEAD vs KXPCECORE), plus the "PCE is known after CPI+PPI" favourite harvest - measured negative, shelve
family: macro
mandate: P5
author: "Researcher (Opus), research_daily 2026-12-14"
status: rejected
claimed_by: null
created: 2026-12-14
---

**Verdict up front: shelve.** I measured both shapes on the live Nov-2026 ladders and the settled Sep and Oct 2026
ladders, and neither shows an edge. The only thing left is a free forward check on the Dec 23 release, set out in
the kill section. Nothing here needs a bot. All Kalshi reads are public `get_market`, `get_event_odds` and
`get_market_orderbook` calls, fetched 2026-12-14 19:51-19:59Z.

## Hypothesis
Two Kalshi series settle on the same BEA Personal Income and Outlays release (Nov 2026 data, Dec 23 08:30 ET):
- KXPCECORE-26NOV: core PCE MoM, 1 dp, "above x".
- KXPCEHEAD-26DEC23: headline PCE MoM, 1 dp, "above x".

Headline minus core, G = headline − core, is mostly the food and energy contribution. PCE energy prices come largely
from CPI components, and the Nov CPI is already out (Dec 10): energy −4.6%, gasoline −8.6%, food +0.5% (sources
below). So G should be close to known before the release, and the headline ladder should equal the core ladder
shifted by G. If the thin headline book (vol24 0.34 on its pivotal T0.0) lags the more active core book (vol24 431
on T0.2), a cross-series fair would show it.

A second, related claim: once CPI and PPI are out, the PCE print is "known". Final-day favourites (≥ 90c) on the PCE
ladders should then almost never lose, so buying them would harvest the residual premium.

## Mechanism (who is on the other side and why they keep paying)
If an edge existed, the other side would be the stale resting quotes on the headline PCE ladder. The 200-lot YES bid
at 56c and the 470-lot NO bid at 43c on T0.0 look like a single liquidity provider. Headline gets far less flow than
core, so those quotes may not be updated when the core book moves. For the favourite harvest, the other side would be
longshot buyers of the pivotal strike.

**Measured result: both counterparties are pricing correctly, so there is no one to take from.**

## Markets and data
- **Kalshi series:**
  - KXPCECORE-<YYMON>-T<x.x>: closes 08:25 ET on release day.
  - KXPCEHEAD-<release date>-T<x.x>: closes 08:29 ET. The event ticker carries the release date, not the
    reference month, e.g. KXPCEHEAD-26DEC23 = Nov data and KXPCEHEAD-26NOV25 = Oct data.
  - Anchor ladders: KXCPI and KXCPICORE for the same reference month. These are in P5's universe.
- **Engine visibility:**
  - KXPCECORE and KXPCEHEAD appear in **0 of 200** archived frames in `data/snaps/2026-12-09..14` (python gzip
    scan, this shift).
  - Neither is in `config/fund.json` `universe.series_by_pod.P5`.
  - Neither is in `fees.maker_series`.
  - `fund/subjects.py` has no PCE mapping.
  - A bot would need a universe request first, and a subject mapping so headline and core PCE net as one release.
- **External data the engine lacks:** the CPI energy, food and core indexes, unrounded and seasonally adjusted.
  `engine/adapters/ext.py` has only generic `url` feeds, and `data/health.json` lists no macro feed (P5 census
  12-13). The named keyless source would be the BLS public API v1 series CUSR0000SA0E (energy), CUSR0000SAF1 (food)
  and CUSR0000SA0L1E (core). The PCE energy and food expenditure shares would come from BEA NIPA Table 2.4.5. I did
  **not** open or probe either source this shift.
- **Clock:** slow. G is fixed from the CPI release (Dec 10) onward, and only core-PCE news (PPI, Dec 15) moves the
  ladders.

### Measurement 1: is the live headline ladder consistent with core + G?
Live mids, read 2026-12-14 19:51Z:
- **Core (P(core > x)):** T0.0 0.97, T0.1 0.92, T0.2 0.305 (book 29/32), T0.3 0.015, T0.4 ≤0.01.
  - Implied buckets: ≤0.0 3%, 0.1 5%, 0.2 61.5%, 0.3 29%, ≥0.4 1.5%.
  - Mean 0.220.
- **Headline:** T0.0 0.565 (book 56/57), T0.1 0.135 (13/14), T0.2 0.025, T0.3 ≤0.02. The ladder lists no strike
  below 0.0.

**Model (scratch `pce.py`, not committed).**
- Sample core uniformly within the market's buckets.
- headline = core + G + ε, with ε ~ N(0, sd) and sd = 0.03 or 0.05.
- Round to 1 dp.
- Find the G that reproduces the headline ladder.

| G | sd | P(head > 0.0) | P(head > 0.1) |
|---|---|---|---|
| −0.18 | 0.03 | 0.442 | 0.087 |
| **−0.16** | 0.03 | **0.555** | **0.136** |
| −0.15 | 0.03 | 0.612 | 0.165 |
| −0.14 | 0.03 | 0.668 | 0.194 |
| −0.12 | 0.03 | 0.773 | 0.262 |

- **Market-implied G is about −0.16.** That one value fits both pivotal headline strikes at once (0.555 vs 0.565
  mid, 0.136 vs 0.135 mid). The two ladders agree with each other.
- **Component estimate of G** (everything from opened sources except one weight):
  - Energy term = PCE energy share × (energy − core). That is 0.04 × (−4.6 − 0.22) ≈ **−0.19pp**.
  - The 4% PCE energy share is RBC's figure ("8% of the CPI basket ... only 4% of the PCE basket"). It is dated to
    about 2015, so it is stale.
  - Food term = PCE food share × (0.5 − 0.22). It is positive and small, but I did **not** open a PCE food weight.
    A share of 5-10% puts it at +0.014 to +0.028.
  - **Component G is therefore about −0.18 to −0.16.** The market's −0.16 sits at the edge of that range.
- **Sensitivity kills it.** dP(T0.0)/dG is about 5.7c per 0.01pp. My uncertainty on G is at least ±0.03pp (stale
  energy share, unopened food share, CPI-to-PCE energy concept differences), which is **±17c** on T0.0. No fair
  built from public weights can be tighter than the 1c book.
- **Settled sanity check (1 dp, Kalshi `result` fields):**
  - Sep 2026: CPI headline ≥0.6, core 0.3, so the CPI gap is ≥ +0.3. PCE headline 0.5, core 0.3, so the PCE gap is
    +0.2.
  - Oct 2026: CPI headline 0.4, core 0.3, gap +0.1. PCE headline 0.3, core 0.3, gap 0.0.
  - Nov (live): CPI gap −0.3 at 1 dp, PCE gap about −0.16 implied.
  - The PCE/CPI gap ratio is about 0.5-0.67, which agrees with the half-weight energy story. Nothing is mispriced.

### Measurement 2: are final PCE favourites near-certain? (settled Sep and Oct, `last_price_dollars` and `result`)
| Market | last | result | ≥90c favourite side | won? |
|---|---|---|---|---|
| KXPCECORE-26OCT-T0.1 | 0.99 | yes | YES 0.99 | yes |
| KXPCECORE-26OCT-T0.2 | 0.94 | yes | YES 0.94 | yes |
| KXPCECORE-26OCT-T0.3 | 0.05 | no | NO 0.95 | yes |
| KXPCECORE-26OCT-T0.4 | 0.01 | no | NO 0.99 | yes |
| KXPCECORE-26SEP-T0.1 | 0.99 | yes | YES 0.99 | yes |
| KXPCECORE-26SEP-T0.2 | 0.98 | yes | YES 0.98 | yes |
| **KXPCECORE-26SEP-T0.3** | **0.94** | **no** | YES 0.94 | **lost** |
| KXPCECORE-26SEP-T0.4 | 0.04 | no | NO 0.96 | yes |
| KXPCEHEAD-26OCT29-T0.2 (Sep) | 0.99 | yes | YES 0.99 | yes |
| KXPCEHEAD-26OCT29-T0.3 (Sep) | 0.99 | yes | YES 0.99 | yes |
| **KXPCEHEAD-26OCT29-T0.4 (Sep)** | **0.03** | **yes** | NO 0.97 | **lost** |
| KXPCEHEAD-26NOV25-T0.2 (Oct) | 0.99 | yes | YES 0.99 | yes |

Excluded as not a ≥90c favourite: KXPCEHEAD-26OCT29-T0.5 last 0.17 → no; KXPCEHEAD-26NOV25-T0.3 last 0.15 → no.
KXPCEHEAD-26NOV25-T0.1 (0.99, yes) was read after the tally and is not in it. It would make 13 favourites, cost
12.67, 11 wins, −1.67 (−12.8c/lot).

- **Tally: 12 favourites cost 11.68 and paid 10.00, so −1.68, or −14.0c a contract before fees.** Two of twelve
  "≥ 94c" favourites lost, both in the Sep release.
- Caveat: `last_price` is the last trade, which may be hours or days before close. It is not a T-1h quote, so this
  is weak evidence. It still contradicts "PCE is known after CPI+PPI": in Sep the market was wrong at the end on
  **both** ladders, in opposite directions (core came in lower than priced, headline higher).
- **Data limit, by-product for the fund:** settled history is short.
  - `KXPCECORE-26AUG-T0.2`/`T0.3`, `KXPCECORE-26JUL-*`, `KXPCECORE-26JUN-*`, `PCECORE-26AUG-T0.2` and
    `KXCPICORE-26AUG-T0.3` all return HTTP 404.
  - Event `KXPCECORE-26AUG` resolves but lists 0 markets.
  - The earliest settled ladders the connector served were Sep 2026 reference months (closed Oct 14-29).
  - So any PCE or CPI calibration study must log forward. History older than about 2 months is not retrievable
    through the connector. I did not resolve whether the Aug tickers were pruned or used other strike names.

## Expected edge net of fees and spread, and capacity
- **Cross-series taker** on KXPCEHEAD-26DEC23-T0.0, 100 lots at the 57c ask:
  - Fee = ceil(0.07 × 100 × 0.57 × 0.43) = ceil(1.7157) = $1.72, i.e. 1.72c a lot.
  - Breakeven needs |fair − mid| > 0.5c half-spread + 1.72c ≈ 2.2c.
  - Measured |fair − mid| at the market-implied G is about 1c (0.555 vs 0.565). At the component G the band is
    −12c to +10c, centred near the market.
  - **Edge: 0, not distinguishable from zero.**
  - Maker: KXPCE* is not in `fees.maker_series`, so the fee would be 0 if the config is right. The fair's ±17c
    uncertainty still swamps any quoting edge.
- **Favourite harvest:** −14.0c a contract gross on 12 obs. The fee at 95c is ceil(0.07 × 100 × 0.95 × 0.05) =
  ceil(0.3325) = $0.34 per 100 lots, so **net −14.3c a contract.**
- **Capacity even if there were an edge:**
  - Headline T0.0: YES bid 196 @56, YES ask 470.66 @57 (NO bid 43). The next NO bid is at 15c, so the YES ask jumps
    to 85c after 470 lots.
  - Core T0.2: YES bid 200 @29 and YES ask 3 lots @32 (orderbook 19:59Z). The book is truncated beyond 10 levels.
  - One release a month, one subject. That is about $100-250 at risk per release, far below anything worth a seat.

## Kill condition (pre-declared)
This idea is **shelved now**, and no bot is to be built.

It may be re-opened only if a no-order forward log over the next **3 PCE releases** passes. Those are Nov data on
2026-12-23, Dec data in late Jan 2027 and Jan data in late Feb 2027. Deadline 2027-03-15.

**Per release, the log records** (both ladders' events, no frames needed):
- At T-24h and T-1h:
  - read `get_event_odds` on both ladders;
  - compute market-implied G as above;
  - compute component G from unrounded BLS energy, food and core indexes and BEA NIPA 2.4.5 shares. The component
    G must be written down before the release.
- After the release:
  - record the 1-dp headline and core results;
  - record every ≥90c favourite and its outcome.

**Kill for good if either holds:**
- In fewer than 2 of 3 releases, |G_mkt − G_comp| ≥ 0.04 **and** the 1-dp outcome pair sides with G_comp.
- Across the 3 releases, the T-1h ≥90c favourites' realised return, net of the taker fee, is below 0 on ≥20
  observations.

**If the Dec 23 release alone shows G_mkt within 0.02 of the realised 1-dp gap, skip the remaining two releases and
kill.**

## Risks and failure modes
- **LESSONS, inherited strategy list:** "When a model's fair value disagreed with Kalshi, the model usually came to
  Kalshi's price." Here the model and Kalshi agree to about 0.01pp of G before any trade, so there is nothing to fade.
- **LESSONS P5-01: "a derived fair is not a price."** A G built from stale public weights is one more derived
  estimate. Quoting it against a direct book repeats P5-01, which took the cheapest side of three estimates.
- **MACRO-005's lesson** (SA vs NSA g was not knowable from public data, and the market was closer than the
  pre-registered estimate) applies directly. G depends on BEA's own energy and food weights and on concept
  differences (PCE energy includes items CPI weights differently). The market likely has sell-side
  "CPI → PCE translations" after PPI that no keyless feed provides.
- **LESSONS P8-05 / CRO note in pods/P5/NOTES.md:** a neighbour-interpolated distribution (uniform within buckets
  here) has an unmeasured shape error of the same order as the gaps it is trying to find.
- **Archive blindness** (pods/P5/research/2026-12-13-archive-vs-live-universe.md): KXPCE* are in 0 frames, so no
  replay is possible. The forward log above must use connector reads.
- **Release calendar:** Dec 23 also carries a GDP release (Kalshi KXAUDUSDEVENT-23DEC260930 is titled "US PCE
  inflation + GDP"). The headline event's `expected_expiration_time` is 2026-12-30, a week after the release, which
  is metadata, not the print time.

## Sources (each opened by the author; the reviewer opens them again)
**Kalshi public reads, 2026-12-14 (fetched_at shown):**
- `get_event_odds KXPCECORE-26NOV`, 19:51:20Z.
  - T0.0 96/98, T0.1 89/95, T0.2 29/32 (vol24 431.04, OI 1,613.01), T0.3 1/2 (OI 4,456.94), T0.4 no bid/1.
  - Close 2026-12-23T13:25Z. Rule: single-decimal core PCE MoM, BEA.
- `get_event_odds KXPCEHEAD-26DEC23`, 19:52:18Z.
  - T0.0 56/57 (vol24 0.34, OI 615), T0.1 13/14 (OI 2,886.16), T0.2 2/3, T0.3 no bid/2, T0.4-T0.6 no bid/8,
    T0.7 no bid/1.
  - Close 2026-12-23T13:29Z. Rule: first published SA MoM headline PCE for Nov 2026.
- `get_market_orderbook KXPCEHEAD-26DEC23-T0.0`, read about 19:59Z (no fetched_at field). YES bids 56 (196), 21 (68),
  14 (119) …; NO bids 43 (470.66), 15 (122), 14 (3) …
- `get_market_orderbook KXPCECORE-26NOV-T0.2`, read about 19:59Z. YES bids 29 (200), 27 (3), 22 (33) …; NO bids up to
  68 (3), 65 (3), 63 (5), 62 (289) …; truncated.
- **Settled reads** (last, result), fetched 19:51:45-19:59:31Z:
  - KXPCECORE-26OCT: T0.1 0.99 yes, T0.2 0.94 yes (vol 12,921.43), T0.3 0.05 no (vol 34,918.79), T0.4 0.01 no.
  - KXPCECORE-26SEP: T0.1 0.99 yes, T0.2 0.98 yes, T0.3 0.94 **no** (vol 8,991.02), T0.4 0.04 no.
  - KXPCEHEAD-26OCT29 (Sep data): T0.2 0.99 yes, T0.3 0.99 yes, T0.4 0.03 **yes** (vol 1,220.70), T0.5 0.17 no.
  - KXPCEHEAD-26NOV25 (Oct data): T0.1 0.99 yes, T0.2 0.99 yes, T0.3 0.15 no.
  - KXCPI-26SEP: T0.3 0.99 yes, T0.4 0.91 yes, T0.5 0.68 yes.
  - KXCPICORE-26SEP: T0.2 0.08 yes, T0.3 0.06 no.
  - KXCPI-26OCT: T0.2 0.53 yes, T0.3 0.09 yes, T0.4 0.02 no.
  - KXCPICORE-26OCT: T0.2 0.12 yes, T0.3 0.01 no.
- **404s:** KXPCECORE-26AUG-T0.2/T0.3, KXPCECORE-26JUL-T0.2/T0.3, KXPCECORE-26JUN-T0.2/T0.3, PCECORE-26AUG-T0.2,
  KXCPICORE-26AUG-T0.3; KXJOBLESSCLAIMS-26DEC24 and -26DEC31 (not yet listed).
- `get_event_odds KXPCECORE-26AUG`: event exists (last_updated 2026-07-26), 0 markets.
- `search_markets "PCE inflation November 2026"`, 19:51:21Z: lists KXPCECORE-26NOV and KXPCEHEAD-26DEC23, plus
  KXAUDUSDEVENT-23DEC260930 titled "US PCE inflation + GDP · 9:30am ET".

**Repo files (read-only):**
- `data/snaps/2026-12-09..2026-12-14/*.json.gz`: 200 frames, 0 containing KXPCECORE or KXPCEHEAD.
- `config/fund.json`: P5 series list; maker_series without KXPCE*.
- `engine/adapters/ext.py`: generic url feeds, no macro feed.

**Web:**
- [US CPI Nov 2026 (usinflationcalculator.com)](https://www.usinflationcalculator.com/inflation/us-cpi-nov-2026-prices-fall-as-inflation-holds-at-3-7/100073434/)
  — **opened**. All items −0.1%, energy −4.6%, gasoline −8.6%, food +0.5%, food at home +0.6%, core +0.2%
  (November 2026, SA).
- [RBC, Understanding PCE deflators](https://www.rbc.com/en/economics/us-analysis/us-featured-analysis/understanding-pce-deflators-a-primer-on-the-feds-preferred-inflation-measure/)
  — **opened**. "Energy accounted for 8% of the CPI basket at the time and only 4% of the PCE basket", around 2015.
  No food weights.
- [CEA, Crosswalk talk: PCE vs CPI](https://bidenwhitehouse.archives.gov/cea/written-materials/2023/09/29/crosswalk-talk-whats-the-difference-between-the-pce-and-the-cpi)
  — **opened**. Housing is 33% of CPI vs 15% of PCE; no energy or food figure.
- [BLS CPI news release](https://www.bls.gov/news.release/cpi.nr0.htm) — **not opened** (permission request timed
  out).
- BLS relative-importance tables, BEA NIPA Table 2.4.5, BLS API v1 — **not opened**. They are named only as the
  sources the forward log would need.

## Review (source check, 2026-12-14)
VERIFIED WITH CORRECTIONS. Reviewer re-read `KXPCECORE-26SEP-T0.3` (get_market, fetched 2026-12-14T20:03:26Z): last 0.94, result no,
finalized — matches. Correction: `last_price` on a finalized market is the last trade, not a closing quote, so the
"favourites lose" figure (12 at ≥90c, 2 lost) is not a price anyone could have traded at close; treat it as anecdote, n=2
months. The usinflationcalculator and RBC pages were opened by the researcher but not re-opened by the reviewer this shift;
the shelve verdict does not depend on them (the PCE ladders agree with each other on the Kalshi reads alone, about 1c vs a
2.2c fee breakeven). **Shelved: `status: rejected`**; the forward-log reopen test (deadline 2027-03-15) stands.
