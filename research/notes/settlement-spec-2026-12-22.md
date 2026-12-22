# Settlement definitions and settlement-basis table from PUBLIC history (2026-12-22, research, read-only)

Author: researcher subagent for the Head of Research, family `ladderfair`. A measurement note, not a trading claim. Nothing under `data/`, `engine/`, `fund/`, `strategies/`, `tests/` was touched; no Kalshi account tool was called; nothing committed.
Reproduce: `python3 -I research/notes/settlement-basis-2026-12-22.py` (about 2 s; two runs and a run from `/` are byte-identical, checked with `cmp`; output in `settlement-basis-2026-12-22.out.txt`). sha256 of the script is in section 9.
**Where every number comes from.** Rung results (YES/NO) were read by the author through the Kalshi connector's public `get_market` on 2026-12-22 04:11-04:33Z and copied by hand into the `RUNGS` table of the script (the script prints a cross-check: its 14 rungs that are also in `data/meta/settled.json` agree, 0 disagreements). The perp levels come from `data/cache/perp_candles.json` (hourly) and `data/meta/perp_tape.json` (24 h). Every other figure in sections 3-6 is printed by the script and pasted below. Rules text is quoted from `get_market` (`rules_primary`, `rules_secondary`) unless tagged. Anything tagged **unverified** was not checked against a primary source.

## 0. Headline (read this first)

1. **History IS retrievable through the connector, but only by exact ticker.** `get_market` returns `status finalized`, `result yes|no` for settled rungs back to at least 2026-11-30 (month-end Brent, silver, natgas, copper) and 2026-12-07 (Brent and WTI dailies). What fails is guessing the ticker: the connector has no status filter, `search_markets` lists only upcoming events and `get_event_odds` returns 429 on finished events, so a past ticker must be built by hand. The 404s that looked like "not retrievable" were wrong tickers: WTI's daily event code changed from `14` (close 19:30Z, to 2026-12-17) to `18` (close 23:30Z, from 2026-12-18); Fridays are a *weekly* event (`KXGOLDW-26DEC1817`, `KXBRENTW-26DEC1817`), not a daily; daily strike grids shift by day (gold daily strikes end in 4, 2, 8, 0 on 12-16, 12-17, 12-21, 12-22).
2. **The connector gives only `result`, never a settlement value** (no `expiration_value`). Every day is therefore a bracket (highest YES strike, lowest NO strike], as wide as the strike step.
3. **Table result (section 1-2):** 37 two-sided brackets over 6 underlyings (Brent 10, WTI 10, natgas 4, silver 5, copper 4, gold 4). **No constant perp-to-settlement offset exists for Brent, WTI or natgas**: the intersection of the daily intervals is empty for all three, the midpoints drift (Brent +0.34 on 12-07 to -1.32 on 12-17, lag-1 autocorrelation +0.76), WTI flips sign at the January-to-February contract change (+0.70 on 12-15, -0.50 on 12-16) and natgas flips sign between 11-30 (+0.06) and 12-10 (-0.12). **For silver, copper and gold a constant offset is feasible and the raw perp sits inside the settle bracket on 4/5, 3/4 and 4/4 days**, but the brackets (silver 0.25, copper 0.02, gold 10 to 20) are too coarse to measure a basis smaller than about one strike step.
4. **A trailing offset helps Brent only.** Section 5: against the bracket midpoint the raw perp has RMS level error 0.752 on Brent (n 8) and the trailing-3 corrected level 0.443 (6 of 8 days smaller, centre-rung error 34.6c to 22.2c at 3 h); WTI 0.449 to 0.449 (unchanged RMS: the roll flip defeats a trailing median, though its 3 h Brier does improve, see section 4); natgas 0.108 to 0.081 (n 2); silver, copper, gold: no gain. What remains for Brent (0.44 against a noise floor of 0.17) is still far larger than any ladder edge.
5. Mechanism candidate (sources opened; the link is **unverified**): the perps reference Pyth 30-day constant-maturity indices (`...BRENT1M`, `...WTI1M`, `...HHGAS1M`), a synthetic contract "always 30 days forward" with "no discrete roll date" (Pyth, via Solana Compass), while Kalshi's Brent ladders settle on the separate Pyth 24/7 index `Index.BRENT/USD` and WTI on the ICE daily settle of a named contract month. The basis is then a term-structure and construction difference, which moves daily and jumps at contract changes, not a constant.

## 1A. Retrievability: exactly what was tried and what each call returned

All calls: Kalshi connector, public tools only, 2026-12-22 04:11Z to 04:33Z. "Result" is what came back.

| Call | Result |
|---|---|
| `search_markets` query "Brent settled December 2026", limit 20 | error `limit must be between 1 and 10` |
| `search_markets` "Brent crude close 5pm" (limit 10); "gold price Dec 18, 2026 5:00 PM EST" (limit 10) | 10 events each, **all open or upcoming** (earliest event date 2026-12-22); `upstream_total_results` 142 and 211; note says "bounded page, not a historical aggregate". The tool has **no status or date-range parameter** (schema: `query`, `cursor`, `limit`), so "settled/closed filters" do not exist. A past event can only be reached by its ticker. |
| `get_event_odds` on settled events: `KXBRENTD-26DEC2117`, `KXGOLDD-26DEC2117`, `KXAAAGASD-26DEC19`, `KXWTI-26DEC1818` (twice) | **HTTP 429 every time (5 of 5)**, sequential and parallel. The tool's own text says it returns "open outcomes", so a finished event returns no list. |
| `get_event_odds` on active events `KXBRENTD-26DEC2217`, `KXWTI-26DEC2218` | works; adds `settlement_sources` (WTI: name "ICE", url `https://www.theice.com/products/213/WTI-Crude-Futures`; Brent daily: "Pyth - Brent"), `strike_date`, `product_metadata.cadence`. |
| `get_event_odds` `KXGOLDD-26DEC1817` | HTTP 404 (no such event: Fridays are weekly events) |
| `get_market` on a settled ticker (many calls) | **works**: `status finalized`, `result yes|no`, `close_time`, `expected_expiration_time`, `rules_primary`, `rules_secondary`, `last_price_dollars`, `open_interest_fp`, `volume_fp`, `metadata_updated_at`, `yes_sub_title`; **no settlement value, no open time, no settlement source**. Bid/ask null. |
| `get_market` on a ticker that does not exist | HTTP 404 (indistinguishable from "gone"; many of the 404s were a wrong strike or event code, e.g. `KXWTI-26DEC1718` vs the real `KXWTI-26DEC1714`) |
| `get_market` rate behaviour | intermittent 429 when several calls are issued in parallel; a single retry worked |
| `get_market_links` on a settled market | works (returns `event_url`) |
| `get_market_orderbook` on a settled market | works, empty books |

Earliest settled rungs retrieved, by series (a lower bound on depth: I stopped looking, not the connector): month-end `KXBRENTMON-26NOV3017`, `KXSILVERMON-26NOV3017`, `KXNATGASMON-26NOV3017`, `KXCOPPERMON-26NOV3017` (11-30, 22 days back); dailies `KXBRENTD` 12-07, `KXWTI` 12-07 (event code 14), `KXNATGASD` 12-10, `KXSILVERD` 12-15, `KXCOPPERD` 12-16, `KXGOLDD` 12-16; weekly Friday `KXGOLDW-26DEC1817`; AAA daily `KXAAAGASD` 12-18, 12-19, 12-20 (all `yes` at 3.3400; AAA has no perp so no basis can be measured, not pursued). Not found (tickers guessed, 404; **unverified whether the events exist**): `KXGOLDMON-26NOV3017` (several strike guesses), `KXWTIW-26DEC1714`, Thursday weeklies for 12-17, `KXNATGASD-26DEC1517` (strikes outside the ladder).
Public web history is deeper: `kalshi.com/markets/kxgoldd/gold-daily/kxgoldd-26jul0817` is a settled July 2026 gold ladder (WebFetch of a stored copy: above 4058 Yes, 4068 Yes, 4078 No; the summer reference clock was not checked, so the UTC time of the instant outside December is **unverified**). Only URLs that WebSearch surfaced could be fetched; constructed URLs, `api.elections.kalshi.com` REST and `theice.com` were refused by the fetch tool (`PROVENANCE_REQUIRED`; blocked URLs are listed in section 9).

## 1B. Settlement-definition table (rules text from `get_market`; short verbatim quotes)

Pyth ladders (gold, silver, copper, Brent, natgas), daily, weekly and month-end share one text. `rules_primary`: *"If the close price of the 1-minute candlestick for brent crude oil on December 21, 2026 at 5:00 PM EST is above 86 USD/Bbl, then the market resolves to Yes."* `rules_secondary`: *"The settlement value is rounded to the nearest 2 decimal places. When confirming the settlement value, note the close price for the 1-minute candlestick at a given time is the price at the end of the immediately preceding one-minute interval. For example, the candlestick timestamped 4:59 PM reflects trading during 4:59:00 PM to 4:59:59 PM and closes at 5:00:00 PM. If no data is published by the specified source agency for the specified time, then the most recently available published data will be used to resolve the market."* Natgas says "rounded to the nearest 3 decimal places". Strict "above" (YES iff settle > strike).

| Series (ticker pattern) | Source and instrument | Reference instant | Rounding | Roll / contract month | Strike grid seen | Daily vs weekly vs month-end |
|---|---|---|---|---|---|---|
| KXGOLDD `KXGOLDD-26DEC2117` (YYMONDDHH, HH = hour ET) | Pyth gold feed 3712 `Metal.Index.1OZGOLD/USD` (commodity-universe note; Kalshi page note; the rules text names no feed) | 17:00 EST = **22:00:00Z** in December (summer instant unverified) | 2 dp | none (spot index) | $10; offset moves by day: ...4 (12-16), ...2 (12-17), ...8 (12-21), ...0 (12-22) | **Friday is the weekly** `KXGOLDW-26DEC1817` (close 22:00Z, strikes 3654.99/3674.99/3694.99, step $20); the **12-24 weekly is Thursday 1:45 PM EST** (`close_time` 18:45Z, `KXGOLDW-26DEC2413`); month-end `KXGOLDMON-26DEC3117` 5 PM, strikes x.99 step $40 (3606.99, 3646.99, ...) |
| KXSILVERD | Pyth silver feed (commodity-universe note; not in rules text) | 22:00:00Z | 2 dp | none | $0.25 (42, 42.25, ...) | weekly 12-24 1:45 PM EST (18:45Z), strikes x.99 step $1; month-end 5 PM x.99 step $1 |
| KXCOPPERD | Pyth copper feed (rules: USD/Lbs) | 22:00:00Z | 2 dp | none | $0.02 (even cents) | weekly 12-24 1:45 PM EST, step $0.03 (5.47, 5.50, ...); month-end step $0.06 (5.45, 5.51, 5.57) |
| KXBRENTD | **Pyth Brent feed** (universe note: `Commodities.Index.BRENT/USD`, feed 3446; Kalshi page: "Pyth Brent Crude Oil 24/7 index (Index.BRENT/USD)"; event `settlement_sources`: "Pyth - Brent"); Kalshi page note: from markets settling Mon 2026-08-31 it replaces front-month Brent futures settlement | 22:00:00Z | 2 dp | n/a (index) | $0.50 (88, 88.50, ...) | **Friday = weekly** `KXBRENTW-26DEC1817`, strikes x.99 step $2 (85.99 Yes, 87.99 Yes, 89.99 No), page note: before 2026-09-04 front-month futures; 12-24 weekly is Thursday 5 PM; month-end `KXBRENTMON` x.99 step $2 |
| KXNATGASD | Pyth NATGAS `Commodities.Index.NATGAS/USD`, feed 3265 (universe note) | 22:00:00Z | **3 dp** | n/a | **$0.005** (3.105, 3.125, 3.130, 3.135, 3.140 all exist) | weekly 12-24 5 PM, strikes x.099 step $0.10; month-end x.099 step $0.10 (3.399, 3.499) |
| KXWTI daily | **ICE** (event `settlement_sources` name "ICE") daily settle of a named month: *"If the daily settlement price for WTI crude oil(February 2027 contract) on December 21, 2026 is above 80.99 USD/Bbl, then the market resolves to Yes."* (`rules.json`, `KXWTI-26DEC2118-T80.99`) | the rules name **no time**. Event code `14` and `close_time` 19:30Z through 12-17; code `18` and `close_time` 23:30Z from 12-18. 19:30Z = 14:30 ET is the ICE settle per LADDERFAIR-104 (**unverified**: the ICE page was blocked) | 2 dp | **"rolling forward to the next contract 2 business days before the current contract's last trading day"**; rules say "January 2027 contract" on 12-07..12-15 and "February 2027 contract" from 12-16 | $0.50 at x.49/x.99 | weekly `KXWTIW` (Fridays code 14, 12-24 Thursday close 19:30Z): *"between 81.00-81.99 USD/Bbl"* (`KXWTIW-26DEC2414-B81.50`), $1 buckets; year-end `KXWTIDIRY-26DEC31H1430`: *"settlement price of WTI Crude Oil on December 31, 2026 at 02:30 PM EST"*, *"Settlement is based on the February 2027 contract released on December 31, 2026."* |
| KXAAAGASD/W/M, KXDIESEL* | AAA (rules: "according to AAA") | `close_time` 04:59Z of the event date, `expected_expiration_time` 15:00Z | none stated | n/a | $0.005 daily | *"strictly greater than $3.3400 on Dec 20, 2026 according to AAA"*; diesel text *"If the Diesel Price on December 21, 2026 is above $5.025"* (ledger `rules.json`); `rules_secondary` is empty for AAA |
| Perp (for comparison) | `underlying_ticker` `Commodities.Index.WTI1M/USD`, `BRENT1M`, `HHGAS1M` (30-day constant maturity), gold `Metal.Index.1OZGOLD/USD`, silver `Metal.XAG/USD`, copper `Commodities.Index.COPPER/USD` (ledger `commodity-universe-2026-12-19.md`) | tape row, engine fetch time | | | | gold is the only underlying whose perp underlying and ladder feed carry the same name (`Metal.Index.1OZGOLD/USD`); silver perp is `Metal.XAG/USD`, copper `Commodities.Index.COPPER/USD` |

Things in this table that matter to a model: (a) the Friday daily does not exist for Pyth series (a weekly with a coarser grid takes its place), (b) three clocks (22:00Z, 18:45Z, 19:30Z) and one that moves with daylight saving, (c) strike grids shift daily so a bot that hard-codes spacing mis-parses, (d) WTI's `close_time` and its settle are 4 h apart, and its event code changed on 12-18, which is the P4-04 hazard in LESSONS again.

## 2. Result tables (pasted from the script; section numbers are the script's)

Convention: basis = settle minus perp, as an interval from the bracket and the perp hourly-candle close at the instant (the candle's `ts` is its END time; convention from `gold-vol-calibration-2026-12-20.md`, tested there). WTI instant = 19:30Z by linear interpolation of the 19:00 and 20:00 closes (+- half the difference is printed); this uses the assumed ICE time. Section 3 shows how far the candle close (perp trade price) sits from the engine `ref` (gold +1.30; the rest within 0.05).

### 2.1 Per instrument-day brackets and basis intervals
```
## 1. Per instrument-day: bracket, perp candle close at the instant, basis interval (settle minus perp candle close)
series kind day      instant  rungs lo        hi        width     perp@inst  (interp +-)  basis interval (lo-P, hi-P]        mid     ref-in-bracket?
BRENT  D  2026-12-07 22:00Z  5   89        89.5      0.500     88.9100    exact   (0.0900, 0.5900]  +0.3400  no
BRENT  D  2026-12-08 22:00Z  5   90        90.5      0.500     90.0100    exact   (-0.0100, 0.4900]  +0.2400  YES
BRENT  D  2026-12-09 22:00Z  2   89        89.5      0.500     89.4600    exact   (-0.4600, 0.0400]  -0.2100  YES
BRENT  D  2026-12-10 22:00Z  2   88        88.5      0.500     88.8400    exact   (-0.8400, -0.3400]  -0.5900  no
BRENT  D  2026-12-14 22:00Z  2   83        83.5      0.500     83.9400    exact   (-0.9400, -0.4400]  -0.6900  no
BRENT  D  2026-12-15 22:00Z  2   81.5      82        0.500     82.6000    exact   (-1.1000, -0.6000]  -0.8500  no
BRENT  D  2026-12-16 22:00Z  4   84.5      85        0.500     85.6300    exact   (-1.1300, -0.6300]  -0.8800  no
BRENT  D  2026-12-17 22:00Z  2   86.5      87.5      1.000     88.3200    exact   (-1.8200, -0.8200]  -1.3200  no
BRENT  D  2026-12-21 22:00Z  5   88.5      89        0.500     89.3500    exact   (-0.8500, -0.3500]  -0.6000  no
BRENT  M  2026-11-30 22:00Z  2   89.99     91.99     2.000     90.7100    exact   (-0.7200, 1.2800]  +0.2800  YES
WTI    D  2026-12-07 19:30Z  2   81.49     81.99     0.500     81.1350    +-0.365  (0.3550, 0.8550]  +0.6050  no
WTI    D  2026-12-08 19:30Z  3   81.99     82.49     0.500     81.3750    +-0.045  (0.6150, 1.1150]  +0.8650  no
WTI    D  2026-12-09 19:30Z  3   81.99     82.49     0.500     81.6650    +-0.155  (0.3250, 0.8250]  +0.5750  no
WTI    D  2026-12-10 19:30Z  2   81.49     81.99     0.500     81.2950    +-0.105  (0.1950, 0.6950]  +0.4450  no
WTI    D  2026-12-14 19:30Z  2   77.49     77.99     0.500     77.2550    +-0.145  (0.2350, 0.7350]  +0.4850  no
WTI    D  2026-12-15 19:30Z  3   75.99     76.49     0.500     75.5450    +-0.125  (0.4450, 0.9450]  +0.6950  no
WTI    D  2026-12-16 19:30Z  3   77.49     77.99     0.500     78.2400    +-0.030  (-0.7500, -0.2500]  -0.5000  no
WTI    D  2026-12-17 19:30Z  2   80.49     80.99     0.500     80.7650    +-0.035  (-0.2750, 0.2250]  -0.0250  YES
WTI    D  2026-12-18 19:30Z  4   80.49     80.99     0.500     80.9800    +-0.150  (-0.4900, 0.0100]  -0.2400  YES
WTI    D  2026-12-21 19:30Z  4   81.49     81.99     0.500     81.5000    +-0.010  (-0.0100, 0.4900]  +0.2400  YES
NATGAS M  2026-11-30 22:00Z  2   3.399     3.499     0.100     3.3860     exact   (0.0130, 0.1130]  +0.0630  no
NATGAS D  2026-12-10 22:00Z  3   3.63      3.68      0.050     3.7780     exact   (-0.1480, -0.0980]  -0.1230  no
NATGAS D  2026-12-17 22:00Z  5   3.155     3.205     0.050     3.3130     exact   (-0.1580, -0.1080]  -0.1330  no
NATGAS D  2026-12-21 22:00Z  5   3.13      3.135     0.005     3.2070     exact   (-0.0770, -0.0720]  -0.0745  no
SILVER M  2026-11-30 22:00Z  2   41.99     42.99     1.000     43.0200    exact   (-1.0300, -0.0300]  -0.5300  no
SILVER D  2026-12-15 22:00Z  2   42.75     43        0.250     42.7930    exact   (-0.0430, 0.2070]  +0.0820  YES
SILVER D  2026-12-16 22:00Z  2   42.25     42.5      0.250     42.3790    exact   (-0.1290, 0.1210]  -0.0040  YES
SILVER D  2026-12-17 22:00Z  2   43.25     43.5      0.250     43.4110    exact   (-0.1610, 0.0890]  -0.0360  YES
SILVER D  2026-12-21 22:00Z  2   42        42.25     0.250     42.0880    exact   (-0.0880, 0.1620]  +0.0370  YES
COPPER M  2026-11-30 22:00Z  2   5.49      5.55      0.060     5.5441     exact   (-0.0541, 0.0059]  -0.0241  YES
COPPER D  2026-12-16 22:00Z  2   5.32      5.34      0.020     5.3378     exact   (-0.0178, 0.0022]  -0.0078  YES
COPPER D  2026-12-17 22:00Z  2   5.48      5.5       0.020     5.4875     exact   (-0.0075, 0.0125]  +0.0025  YES
COPPER D  2026-12-21 22:00Z  5   5.48      5.5       0.020     5.5002     exact   (-0.0202, -0.0002]  -0.0102  no
GOLD   D  2026-12-16 22:00Z  2   3654      3664      10.000    3658.0000  exact   (-4.0000, 6.0000]  +1.0000  YES
GOLD   D  2026-12-17 22:00Z  2   3692      3702      10.000    3695.2000  exact   (-3.2000, 6.8000]  +1.8000  YES
GOLD   W  2026-12-18 22:00Z  2   3654.99   3674.99   20.000    3660.2000  exact   (-5.2100, 14.7900]  +4.7900  YES
GOLD   D  2026-12-21 22:00Z  3   3618      3628      10.000    3619.6000  exact   (-1.6000, 8.4000]  +3.4000  YES
```
### 2.2 Per series
```
## 2. Per series: distribution of the basis interval midpoints and whether ONE constant offset is feasible
(sd_obs = population sd of the interval midpoints; floor = sqrt(mean(width^2)/12) = the sd a constant would show from interval noise alone;
 sd_true_est = sqrt(max(0, sd_obs^2 - floor^2)); intersection = the set of constant offsets consistent with EVERY day's interval)
series  n_days n_2sided  mean_mid  median_mid  sd_obs   floor    sd_true_est  mean_width  intersection_of_intervals           feasible_constant?  raw-perp-in-bracket (days)
BRENT   10     10          -0.4280    -0.5950 0.5373   0.2415   0.4800       0.7000      (+0.0900, -0.8200] EMPTY   NO                  3/10
WTI     10     10          +0.3145    +0.4650 0.4169   0.1443   0.3911       0.5000      (+0.6150, -0.2500] EMPTY   NO                  3/10
NATGAS  4      4           -0.0669    -0.0987 0.0782   0.0177   0.0762       0.0513      (+0.0130, -0.1080] EMPTY   NO                  0/4
SILVER  5      5           -0.0902    -0.0040 0.2234   0.1443   0.1706       0.4000      (-0.0430, -0.0300]   yes                 4/5
COPPER  4      4           -0.0099    -0.0090 0.0095   0.0100   0.0000       0.0300      (-0.0075, -0.0002]   yes                 3/4
GOLD    4      4           +2.7475    +2.6000 1.4619   3.8188   0.0000       12.5000     (-1.6000, +6.0000]   yes                 4/4

By day (series: day -> midpoint offset, interval):
  BRENT: 12-07 +0.340 (0.090..0.590); 12-08 +0.240 (-0.010..0.490); 12-09 -0.210 (-0.460..0.040); 12-10 -0.590 (-0.840..-0.340); 12-14 -0.690 (-0.940..-0.440); 12-15 -0.850 (-1.100..-0.600); 12-16 -0.880 (-1.130..-0.630); 12-17 -1.320 (-1.820..-0.820); 12-21 -0.600 (-0.850..-0.350); 11-30M +0.280 (-0.720..1.280)
  WTI: 12-07 +0.605 (0.355..0.855); 12-08 +0.865 (0.615..1.115); 12-09 +0.575 (0.325..0.825); 12-10 +0.445 (0.195..0.695); 12-14 +0.485 (0.235..0.735); 12-15 +0.695 (0.445..0.945); 12-16 -0.500 (-0.750..-0.250); 12-17 -0.025 (-0.275..0.225); 12-18 -0.240 (-0.490..0.010); 12-21 +0.240 (-0.010..0.490)
  NATGAS: 11-30M +0.063 (0.013..0.113); 12-10 -0.123 (-0.148..-0.098); 12-17 -0.133 (-0.158..-0.108); 12-21 -0.075 (-0.077..-0.072)
  SILVER: 11-30M -0.530 (-1.030..-0.030); 12-15 +0.082 (-0.043..0.207); 12-16 -0.004 (-0.129..0.121); 12-17 -0.036 (-0.161..0.089); 12-21 +0.037 (-0.088..0.162)
  COPPER: 11-30M -0.024 (-0.054..0.006); 12-16 -0.008 (-0.018..0.002); 12-17 +0.003 (-0.007..0.013); 12-21 -0.010 (-0.020..-0.000)
  GOLD: 12-16 +1.000 (-4.000..6.000); 12-17 +1.800 (-3.200..6.800); 12-18W +4.790 (-5.210..14.790); 12-21 +3.400 (-1.600..8.400)

Lag-1 autocorrelation of the interval midpoints (daily D events, date order; indicative only):
  BRENT   n=9  rho1=+0.76
  WTI     n=10  rho1=+0.37
```
### 2.3 Candle close vs engine `ref`
```
## 3. Perp candle close vs the engine's `ref` (so a candle-based basis can be read against `ref`): tape rows [ts,bid,ask,last,ref], last 24 h
series   n_rows  median(last-ref)  p25      p75      row at 22:00:00Z of 12-21 (or 19:30 for WTI): last, ref, last-ref
BRENT    747     -0.0200           -0.0500 +0.0200  22:00:00: last 89.3500 ref 89.3200 diff +0.0300
WTI      747     +0.0100           -0.0200 +0.0300  19:28:42: last 81.7300 ref 81.6800 diff +0.0500
NATGAS   747     -0.0110           -0.0150 -0.0040  22:00:00: last 3.2060 ref 3.2170 diff -0.0110
SILVER   747     +0.0040           -0.0090 +0.0130  22:00:00: last 42.0980 ref 42.1000 diff -0.0020
COPPER   747     +0.0009           -0.0005 +0.0021  22:00:00: last 5.5011 ref 5.4986 diff +0.0025
GOLD     747     +1.3000           +1.1000 +1.6000  22:00:00: last 3620.7000 ref 3618.8000 diff +1.9000
```

## 3. Reading the tables

- **Brent** (10 days). Daily brackets are $0.50 wide. Raw perp inside the bracket on 3 of 10 days. Interval midpoints run +0.34, +0.24, -0.21, -0.59, -0.69, -0.85, -0.88, -1.32 (12-07 to 12-17) and -0.60 (12-21); the 11-30 month-end bracket is $2 wide, (-0.72, +1.28], and uninformative. Against the engine `ref` on 12-21 the interval is (-0.82, -0.32] (section 6).
- **WTI** (10 days, settle minus the interpolated 19:30Z perp price). Positive and steady while the rules named the January contract (midpoints +0.445 to +0.865 on 12-07..12-15), negative on the first February day (12-16: (-0.75, -0.25]) and near zero after (12-17: (-0.28, +0.23], 12-18: (-0.49, +0.01], 12-21: (-0.01, +0.49]). The date of the sign flip equals the date the rules text changes month, and the perp is a 30-day constant-maturity index that blends the front two contracts: **consistent with a roll/term-structure effect, unverified** (no ICE curve in the repo; the CL expiry date and ICE roll timing are not from a source I opened).
- **Natgas** (4 days, the only series whose grid ($0.005) is finer than the basis). 11-30 month-end (+0.013, +0.113], 12-10 (-0.148, -0.098], 12-17 (-0.158, -0.108], 12-21 (-0.077, -0.072]. Against `ref` on 12-21 the settle was 0.082 to 0.087 below it; the settle was 0.07 to 0.16 below the perp candle close on the three December days. The basis changes sign inside 11 days (11-30 to 12-10), so a constant fails; the three December midpoints span 0.058 (-0.123, -0.133, -0.075).
- **Silver, copper** (5 and 4 days) and **gold** (4 days): the perp is inside the bracket on 4/5, 3/4, 4/4 days; the bracket widths (0.25, 0.02, $10-20) are as large as or larger than the candle-vs-ref gaps in section 3 of the output (silver 0.004, copper 0.0009), so these data cannot resolve a basis smaller than about one strike step. They bound it: silver (-0.043, -0.030] feasible constant, copper (-0.0075, -0.0002], gold (-1.6, +6.0]. Gold is the series where the candle close sits $1.3 above `ref` (section 3 of the output), which is bigger than anything the gold brackets can resolve.
- **Month-end vs daily vs weekly.** Only one month-end bracket per series (11-30; grids $2, $1, $0.10, $0.06 for Brent, silver, natgas, copper) and one weekly (gold 12-18, $20 grid): all wide. The natgas month-end midpoint (+0.063) has the opposite sign to the three December dailies (-0.075 to -0.133); that is the only visible tenor difference and it is confounded with the date. **A difference between daily, weekly and month-end cannot be measured with n = 1 per tenor.**

## 4. Would a trailing offset have improved the fair? (script section 4, horizon 3 h; 1 h and 6 h in the `.out.txt`)

Method: lognormal digital, zero drift, vol = trailing 14-day hourly-candle realised, forecast from the perp price H hours before the instant; corrected S = P + offset with offset = midpoint of earlier days' basis intervals. `trail1`/`trail3` are causal (previous day / median of previous up to 3 available days); `LODO` is leave-one-day-out over ALL other days (non-causal); `oracle` uses the same day (in-sample bound). Scored on the 2-5 rungs read per day (chosen around the settle, so absolute losses are overstated for every variant alike).

```
### horizon H = 3 h
series  variant  n_days n_rungs  Brier      logloss    vs raw: days better/worse   mean paired dBrier (corr - raw)  [min, max]
BRENT   raw      10     31      0.1961     0.5852
BRENT   trail1   9      29      0.1621     0.4837   6/3   -0.0688   [-0.2621, +0.1943]
BRENT   trail3   8      24      0.1714     0.5402   5/3   -0.0627   [-0.2589, +0.0735]
BRENT   LODO     10     31      0.1565     0.4661   5/5   -0.0631   [-0.2073, +0.1263]
BRENT   oracle   10     31      0.1204     0.3802   6/4   -0.0931   [-0.2414, +0.0137]
WTI     raw      10     28      0.1998     0.5917
WTI     trail1   9      26      0.1488     0.4537   6/3   -0.0611   [-0.2570, +0.1191]
WTI     trail3   8      23      0.1341     0.4230   5/3   -0.0301   [-0.1674, +0.1576]
WTI     LODO     10     28      0.1700     0.5000   6/4   -0.0276   [-0.1845, +0.1576]
WTI     oracle   10     28      0.1246     0.4021   8/2   -0.0684   [-0.3596, +0.1851]
NATGAS  raw      4      15      0.3622     1.3939
NATGAS  trail1   3      13      0.2375     0.8639   1/2   -0.1056   [-0.4036, +0.0836]
NATGAS  trail3   2      10      0.3203     0.9781   2/0   -0.0898   [-0.1153, -0.0643]
NATGAS  LODO     4      15      0.2326     0.8183   3/1   -0.0870   [-0.2864, +0.1983]
NATGAS  oracle   4      15      0.1193     0.3673   4/0   -0.2224   [-0.4054, -0.0263]
SILVER  raw      5      10      0.1747     0.5119
SILVER  trail1   4      8       0.1823     0.5412   2/2   +0.0029   [-0.0331, +0.0413]
SILVER  trail3   3      6       0.2108     0.6137   1/2   +0.0361   [-0.0011, +0.1090]
SILVER  LODO     5      10      0.1761     0.5145   2/3   +0.0014   [-0.0069, +0.0073]
SILVER  oracle   5      10      0.1536     0.4727   3/2   -0.0211   [-0.1306, +0.0330]
COPPER  raw      4      11      0.1146     0.3793
COPPER  trail1   3      9       0.1414     0.4267   1/2   +0.0460   [-0.0012, +0.1195]
COPPER  trail3   2      7       0.1169     0.3755   0/2   +0.0329   [+0.0115, +0.0542]
COPPER  LODO     4      11      0.1293     0.4113   1/3   +0.0160   [-0.0181, +0.0419]
COPPER  oracle   4      11      0.1206     0.3999   2/2   +0.0018   [-0.0378, +0.0303]
GOLD    raw      4      9       0.1946     0.5700
GOLD    trail1   3      7       0.1449     0.4579   2/1   -0.0069   [-0.0182, +0.0101]
GOLD    trail3   2      5       0.1107     0.3922   2/0   -0.0100   [-0.0101, -0.0100]
GOLD    LODO     4      9       0.1883     0.5518   3/1   -0.0059   [-0.0364, +0.0355]
GOLD    oracle   4      9       0.1853     0.5503   3/1   -0.0085   [-0.0263, +0.0185]
```

Reading (all from the tables above; "days" = days where the corrected Brier is below / above raw):
- Brent at 3 h: raw 0.1961, `trail1` 0.1621 (6/3 days, mean paired change -0.0688), `trail3` 0.1714 (5/3, -0.0627), LODO 0.1565 (5/5, -0.0631), oracle 0.1204. At 1 h `trail1` 0.1090 vs raw 0.2155 (8/1, -0.1595). At 6 h the pooled Brier gets worse (`trail1` 0.1889 vs raw 0.1724; mean paired change -0.0118 with 5/4 days): the gain decays with horizon because the perp's own move over 3-6 h swamps the offset.
- WTI at 3 h: raw 0.1998, `trail1` 0.1488 (6/3), `trail3` 0.1341 (5/3); at 6 h worse (`trail1` 2/7 days, +0.0352; `trail3` 3/5, +0.0237), and the 6 h oracle is also worse than raw (+0.0337). WTI's level RMS does not change (section 5) and its offset sign flips at the contract change; the Brier gain at 1-3 h is real in this sample but unstable across horizons, so WTI is excluded from R1.
- Natgas (n = 2-4 days): 3 h `trail1` 0.2375 vs 0.3622 (1/2 days, -0.1056), `trail3` 2/0 days on n = 2. No inference possible.
- Silver and copper: the correction is worse or flat in the `trail1`/`trail3` rows (3 h paired: silver +0.0029 / +0.0361, copper +0.0460 / +0.0329). Gold changes by about 0.01 either way.
Sample: 8-10 days per series; one day is one cluster; no interval worth quoting; the offsets in LODO/oracle use the scored brackets, the `trail` rows are causal; the rungs scored were chosen where the outcome flipped.

## 5. Level error and what it is worth in cents

```
## 5. Level error against the bracket midpoint, in dollars and in cents of fair at the rung struck at the settle level
error = (P + offset) - bracket midpoint (the midpoint itself is uncertain by +-width/2: RMS floor = sqrt(mean(w^2)/12)).
centre-rung cents = 100 x (Phi(|error| / sd) - 0.5), sd = S x sigma x sqrt(H/8760), sigma = trailing 14-day hourly realised vol, H = 3 h (median over the days scored)
series  n(trail3)  RMS raw    RMS trail3  RMS floor  median sd(3h)   centre cents raw  centre cents trail3   | mean|err| raw  trail3  days |err| smaller with trail3
BRENT   8          0.7521     0.4426      0.1693     0.6438          34.6              22.2                  | 0.6725  0.3837  6/8
WTI     8          0.4490     0.4487      0.1443     0.5885          28.0              14.5                  | 0.4006  0.3512  5/8
NATGAS  2          0.1078     0.0805      0.0103     0.0379          48.8              44.9                  | 0.1038  0.0757  2/2
SILVER  3          0.0299     0.1305      0.0722     0.4285          3.3               4.6                   | 0.0257  0.0977  1/3
COPPER  2          0.0074     0.0132      0.0058     0.0354          7.3               10.9                  | 0.0064  0.0104  1/2
GOLD    2          4.1536     2.6507      4.5644     17.2425         9.3               5.7                   | 4.0950  2.4950  2/2
```

Brent: 34.6c of fair at the settle-level rung with the raw perp, 22.2c with the trailing-3 offset (6 of 8 days smaller); WTI 28.0c vs 14.5c on the median but the RMS is unchanged (0.449 vs 0.449) and 5 of 8 days improve, i.e. one regime break dominates; natgas 48.8c vs 44.9c (n 2: the ladder sd at 3 h is only 0.038, so even 0.08 is a miss). Taker fee for comparison: `ceil(0.07*C*p*(1-p))`, 1.75c at p = 0.5 and 0.34c at p = 0.95 per contract at C = 100. A corrected level error of 22c is about 13x that fee: **a correction of this size does not create edge, it only shrinks the phantom edge a raw-ref fair books.**

## 6. 2026-12-21 against the engine's own `ref`

```
## 6. 2026-12-21 against the engine tape `ref` (the quantity the bots use) at the instant
series  bracket                 tape ref@instant   settle-minus-ref interval         (candle-based interval, for comparison)
BRENT   (88.5, 89]  89.3200    (row 22:00:00)  (-0.8200, -0.3200]   (-0.8500, -0.3500]
WTI     (81.49, 81.99]  81.6800    (row 19:28:42)  (-0.1900, +0.3100]   (-0.0100, +0.4900]
NATGAS  (3.13, 3.135]  3.2170     (row 22:00:00)  (-0.0870, -0.0820]   (-0.0770, -0.0720]
SILVER  (42, 42.25]  42.1000    (row 22:00:00)  (-0.1000, +0.1500]   (-0.0880, +0.1620]
COPPER  (5.48, 5.5]  5.4986     (row 22:00:00)  (-0.0186, +0.0014]   (-0.0202, -0.0002]
GOLD    (3618, 3628]  3618.8000  (row 22:00:00)  (-0.8000, +9.2000]   (-1.6000, +8.4000]
```

These are the quantities the engine's `ref` implies. Brent: the settle was 0.32 to 0.82 below `ref` (candle basis -0.85 to -0.35). WTI: -0.19 to +0.31 against the row at 19:28:42, no information on sign. Natgas: 0.082 to 0.087 below `ref`, from a 0.005-wide bracket, the only day in the table where the bracket is narrower than the basis. Silver, copper, gold: brackets include zero or are 0.02 or wider. The ref-based and candle-based intervals differ by at most 0.03 (Brent, natgas), 0.18 (WTI, interpolation), 0.8 (gold), so using the candle close in sections 1-5 instead of `ref` changes no conclusion except possibly for gold.

## 7. Pre-registered accumulation and rule (fixed 2026-12-22, before any 12-22 settlement exists)

**Because history is retrievable, n >= 10 days exists today for Brent and WTI (10 each, in-sample).** The pre-registration therefore tests the rule only out of sample: days that settle on or after 2026-12-22 22:00Z.

*Daily log (research shift, any time after 23:40Z, for the day just settled; nothing under `data/` is written; the log is a file under `research/notes/`).* For each series in {Brent daily `KXBRENTD`, WTI `KXWTI`, natgas `KXNATGASD`, silver, copper, gold}: (1) rung list = the tickers of that event in the last `data/snaps/<date>/*.json.gz` frame before close (`markets[].id`, `strike.floor`); (2) bisect `get_market` on `result` over the rung list until the YES/NO transition is bracketed (at most 6 calls per series; stop at one strike step); (3) record `ticker`, `result`, `fetched_at`, `close_time`, `rules_secondary` hash; (4) record the perp at the instant from `data/meta/perp_tape.json` (row `[ts,bid,ask,last,ref]` at or before 22:00:00Z, 19:30Z for WTI) **within 24 h, because the tape keeps 24 h only**, and `data/cache/perp_candles.json` close at the instant; (5) record the same rungs' `yb, ya` from the frame nearest the instant. Cost: about 25-35 connector calls a day. A cheaper path with no connector use: desks `ctx.watch` the two rungs either side of the ladder centre each day so `data/meta/settled.json` carries the bracket (`settled.json` holds only watched or held ids: 17 today, which is why the ledger alone cannot do this).
*Date by which n >= 10 new days exist (counted by hand from the strike-date patterns seen; only the daily calendar is in the script, section 7; every event-existence assumption is **unverified**).* Brent has narrow-grid dailies Mon-Thu (12-22, 12-23, 12-28, 12-29, 12-30, 01-04, 01-05, 01-06, 01-07, then 01-11 is the 10th) because Fridays are weeklies with a $2 grid, 12-24 is a Thursday weekly on the $2 grid and 12-31 a month-end on the $2 grid. WTI has dailies on Fridays too (`KXWTI-26DEC1818`), so its 10th day is 2027-01-06 only if 12-24 and 12-31 have WTI dailies (the ledger has `KXWTIW-26DEC2414` but no `KXWTI-26DEC24`). Evaluate at the first date with n = 10 narrow-bracket days for a series; hard stop **2027-01-15**; fewer than 10 by then is UNDECIDED.

**Pre-registered rule R1 (Brent and natgas only).** Fair for the ladders of series X in {KXBRENTD/W/MON, KXNATGASD/W/MON} uses `S = level + off_X`, where `level` = the engine perp `ref/cs` at the tick and `off_X` = the median of the last 3 settled-day offsets `o_d = bracket midpoint_d - ref_d`, `ref_d` the tape `ref/cs` at the settlement instant of day d (level and offset use the same quantity the engine uses), using only days with a bracket width <= 0.50 (Brent) or <= 0.02 (natgas; the 12-21 natgas bracket qualifies, the 12-10 and 12-17 ones, 0.05 wide, do not). **No fair (abstain) if** fewer than 3 such days settled in the previous 10 calendar days, or if `max - min` of the 3 offsets exceeds 1.0 (Brent) or 0.08 (natgas) (my judgement of a roll-sized move; the thresholds are not fitted to the data). WTI is excluded (trailing offset did not improve its level error and its basis flips at the contract change); gold, silver and copper are excluded (raw perp inside the bracket 4/4, 4/5, 3/4; brackets too coarse).
**Out-of-sample test.** For each new day and series, level error `e_raw = |ref_d - m_d|` and `e_R1 = |ref_d + off_d - m_d|` where `m_d` is the bracket midpoint and `off_d` uses only days before d. **R1 is confirmed for a series only if, over the first 10 new days, mean(e_R1) <= 0.75 x mean(e_raw) AND e_R1 < e_raw on >= 7 of 10 days, and R1 abstained on <= 3 of the 10.** Brent in-sample (not evidence): 0.384 vs 0.673 (ratio 0.57), 6 of 8 days.
**Kill condition.** R1 is dropped for a series if after the first 10 new days either criterion fails (Brent: ratio above 0.75 or fewer than 7 of 10 days better), or earlier if 4 consecutive new days have `e_R1 > e_raw`. Dropping R1 closes the idea for that series; a series with fewer than 10 usable days by 2027-01-15 is UNDECIDED and R1 is not used. Natgas has only one qualifying day (12-21), so R1 can fire for natgas only after two further narrow-bracket days; its 10 evaluation days start at the first day with a defined offset.

## 8. What could not be verified

- The WTI settle instant (19:30Z) and that the settle is ICE's Feb contract at 14:30 ET: the ICE page and `settlement_sources` URL were refused by the fetch tool; the CME contract-specs page opened but contains no termination-of-trading text.
- That the perp indices are the Pyth 1M constant-maturity product and that the Brent 24/7 index is front-month based: the Pyth methodology pages were not opened (Solana Compass articles say the 1M index is a 30-day-forward interpolation, launched 2026-09-15, and that the 24/7 oil indices went live 2026-06-17; neither article describes the 24/7 construction).
- The sign-flip explanation for WTI and natgas (term structure / roll).
- Gold, silver, copper daily bracket tickers beyond 12-15..12-21; Brent, WTI and natgas before 12-07; every weekly except gold 12-18; all July-November history (existence of the events is not established except the public July pages).
- Whether events exist on Dec 24 (dailies) and Dec 25/Jan 1 (assumption for the calendar).
- `get_event_odds` returning 429 on settled events is observed 5 of 5 times, cause not established.

## 9. Files, hash, blocked URLs

- `research/notes/settlement-basis-2026-12-22.py` (sha256 `fcd5881a23ce89f9be1fdc3403c0c4f3ea1cc7353328cec036db638c80dfa518`), `research/notes/settlement-basis-2026-12-22.out.txt`, this note.
- Blocked by the fetch tool (`PROVENANCE_REQUIRED`, the permission request was not answered): `https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBRENTD&status=settled&limit=100`, `https://kalshi.com/markets/kxwti/wti-oil-on-day/kxwti-26dec1818`, `https://kalshi.com/markets/kxgoldd/gold-daily/kxgoldd-26dec1817` (constructed), `https://www.theice.com/products/213/WTI-Crude-Futures`.
