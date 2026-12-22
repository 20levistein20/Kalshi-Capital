# Pyth vs perp: how far apart are the settlement feed and the perp? (P5 quant, measured 2026-12-22 ~01:40Z)

Read-only. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` or `pods/` was touched; no account tools; public connector reads only.
Re-run: `python3 research/backtests/p5-pyth-basis-2026-12-22.py` (full output: `research/backtests/p5-pyth-basis-2026-12-22.out.txt`).
Ledger used: 98 frames `data/snaps` 12-19 23:36Z .. 12-22 01:23Z (30 min), `data/meta/settled.json` (17 entries), `data/meta/perp_bars.json` (30-min, from 12-19 23:30Z), `data/cache/perp_candles.json` (hourly, fetched 12-22 00:21Z; gold/silver from 11-22, others from 11-23), `data/meta/rules.json`.

## 0. Bottom line

1. **Settled Pyth datapoints: exactly one instant per underlying, 2026-12-21 22:00Z (5:00 PM EST), n = 1.** `settled.json` holds 17 results, all from that day; the connector's `get_market` on a finalised rung returns only `result` yes/no (no settlement value), and `get_event_odds` lists open outcomes only. Probes of the 12-18 daily events and the 12-17 weekly returned HTTP 404 (section 6). Every number below that says "basis interval" is the bracket those strikes give, one day, one minute.
2. **The perp is not one basis away from Pyth: it differs by underlying.** Pyth minus perp at the 12-21 22:00Z settle (perp = hourly candle close of the hour ending 22:00Z; the interpolated perp `ref` gives the same within 0.04 pt):

| underlying | Pyth 1-min close in | strike gap | perp (candle close) | **basis interval, Pyth - perp** | as fraction of perp | midpoint |
|---|---|---|---|---|---|---|
| gold (KXGOLDD) | (3618, 3628] | $10 (0.28%) | 3619.6 | (-1.6, +8.4] | **(-0.04%, +0.23%]** | +0.09% |
| Brent (KXBRENTD) | (88.50, 89.00] | $0.50 (0.56%) | 89.35 | (-0.85, -0.35] | **(-0.95%, -0.39%]** | -0.67% |
| silver (KXSILVERD) | (42.00, 42.25] | $0.25 (0.59%) | 42.088 | (-0.088, +0.162] | **(-0.21%, +0.38%]** | +0.09% |
| copper (KXCOPPERD) | (5.48, 5.50] | $0.02 (0.36%) | 5.5002 | (-0.0202, -0.0002] | **(-0.37%, -0.00%]** | -0.19% |
| natgas (KXNATGASD vs HH perp) | (3.130, 3.135] | $0.005 (0.16%) | 3.207 | (-0.077, -0.072] | **(-2.40%, -2.25%]** | -2.32% |
| WTI | no Pyth daily ladder (KXWTI/KXWTIDIRY settle on ICE) | | | **not measurable** | | |

   Against the interpolated perp `ref` (the index the strategy uses; frames 21:47:11Z and 22:17:59Z): gold (-0.04%, +0.24%], Brent (-0.97%, -0.41%], silver (-0.18%, +0.41%], copper (-0.31%, +0.06%], natgas (-2.72%, -2.57%]. Median over n = 1 day = the midpoint above; range = the interval; there is no dispersion to report.
3. **Independent corroboration (market-implied, not Pyth data):** the median of the daily ladders in the last 4 h before each close sat at a gap to the perp ref of gold +0.02%, Brent -0.66%, silver +0.03%, copper -0.09%, natgas -2.61% (n = 7 frames each). Each lies inside the settlement bracket above, i.e. the market's own read of Pyth was right at the one settle we can score (5 of 5). Over all frames within 26 h of a close the same gap is stable for Brent (n = 52: median -0.73%, range -1.00..-0.54%) but wanders for natgas (n = 48: -3.44%, range -4.03..-2.44%).
4. **Brent T90 and the gold LOWM rungs are explained by two different things.** Brent HIGHM T90: the market is right to discount a perp print above 90, because the Pyth Brent feed sat 0.39-0.95% below the perp on 12-21; a perp wick of 90.30 maps to a Pyth level of at most 89.98 under that whole bracket. Gold LOWM T3750: no basis can reconcile it (it would take +4.2%, the gold bracket is -0.04..+0.25%); the quote is a lone 0.95 bid with no seller, 216 contracts of volume since listing. It is a dead book, not evidence about the basis.
5. **hit_buf = 0.4% is supported for gold (and copper), is below the measured basis for Brent and natgas on the high side, and cannot be tested for silver (bracket wider than the buffer) or WTI (no data).** Details in section 5.

## 1. Settlement datapoints (question 1)

**Source of the results.** `settled.json` (ledger): KXBRENTD T88 yes, T89 no, T89.50 no, T90 no; KXCOPPERD T5.42, T5.44, T5.46, T5.48 yes; KXGOLDD T3608, T3618 yes. Connector `get_market` (public, fetched 2026-12-22T01:30Z, status `finalized`): KXGOLDD T3608 yes, T3618 yes, **T3628 no**; KXBRENTD **T88.50 yes**; KXSILVERD **T42 yes, T42.25 no**; KXCOPPERD **T5.50 no**; KXNATGASD **T3.125 yes, T3.130 yes, T3.135 no**. (KXCOPPERD T5.5 and T5.49 return 404: the ticker is `T5.50` and no 5.49 rung exists; rung steps are gold 10, Brent 0.5, silver 0.25, copper 0.02, gas 0.005.) The rules text for all of them: "close price of the 1-minute candlestick ... on December 21, 2026 at 5:00 PM EST is above X"; settlement "rounded to the nearest 2 decimal places" (3 for gas); the 4:59 candle "closes at 5:00:00 PM". 5 PM EST = 22:00Z (winter), the CME Globex 5-6 PM ET halt starts there.
Not used: KXWTI-26DEC2118 (ICE settle), AAA/diesel (not Pyth).

**Which perp instant.** The 30-min bars and the real frame timestamps agree that **a candle labelled h closes at instant h** (end-labelled): at bar offset -1800 the sd of (candle close - bar ref) is 3.0 bps for gold (n = 49), 7.2 Brent (24), 6.8 silver (49), 4.1 copper (25), 9.5 WTI (24), against 12-22 bps at offset 0 and 16-45 at +1800/+3600; frames within 10 min after an hour sit 8.5 bps (Brent, n = 9) from the candle labelled h but 38 bps from the one labelled h-3600. So the candle labelled 22:00Z (21:00-22:00Z) is the perp at the settle instant. If the labels were instead open-times the perp numbers move by 0.04-0.2 pt and no conclusion changes (the `alt` rows in the .out.txt: gold (-0.03%, +0.25%], Brent (-0.86%, -0.30%], silver (-0.01%, +0.58%], copper (-0.24%, +0.12%], natgas (-2.58%, -2.43%]).
**What the candle is:** its close tracks the perp mid, not the index `ref`: mean (candle close - bar ref) gold +0.034% (n = 49), Brent -0.022% (24), silver -0.052% (49), copper +0.017% (25), WTI +0.011% (24), **natgas -0.373% (25)**; versus mid -0.004%, -0.024%, -0.006%, +0.012%, -0.022%, -0.019%. For natgas the traded perp sits 0.37% below its ref, so the natgas basis is -2.3% against the candle and -2.6% against the ref. Both are in the table.

**Precision the strikes allow.** Bracket width as a share of the level: natgas 0.16%, gold 0.28%, copper 0.36%, Brent 0.56%, silver 0.59%. Anything finer than that is not identified for that underlying on that day; the Brent and silver brackets are wider than the 0.4% buffer itself.

Full table (all perp measures, incl. bar ref/mid and the interpolated frame ref) is part B of the .out.txt.

## 2. Cross-sectional check (question 2)

### 2a. Market-implied Pyth level from the daily ladders vs the perp ref (all frames, perp open, 0.25 h < time to close <= 26 h)
Method: ladder median = strike where P(above) = 0.5, linear between adjacent two-sided rungs (spread <= 0.10, monotone fix, rung gap <= 5 nominal steps); gap = (median - perp ref)/perp ref. Snapshots list only a subset of rungs (2-41 two-sided rungs used).

| underlying | n (<=26 h) | median | min .. max | n (<=4 h) | median (<=4 h) | settle bracket |
|---|---|---|---|---|---|---|
| gold | 56 | +0.02% | -0.07 .. +0.10 | 7 | +0.02% | (-0.04, +0.25] |
| Brent | 52 | -0.73% | -1.00 .. -0.54 | 7 | -0.66% | (-0.97, -0.36] |
| silver | 60 | +0.00% | -0.26 .. +0.15 | 7 | +0.03% | (-0.24, +0.41] |
| copper | 47 | -0.11% | -0.20 .. +0.00 | 7 | -0.09% | (-0.37, +0.06] |
| natgas | 48 | -3.44% | -4.03 .. -2.44 | 7 | -2.61% | (-2.72, -2.25] |

Caveat: these are the market's belief about Pyth, so they are not independent of the perp (traders may anchor on it); the check is that they match the one settle (5 of 5 inside the bracket). Natgas frames more than 4 h from a close read 3-4% below the perp (the 12-21 event: median -3.46% over 43 frames, -4.03..-2.44%), against -2.58..-2.74% in the last 4 h; I did not find why, so for natgas only the <=4 h read is compared with the settle. The Brent gap is stable (sd 0.12 pt over 52 frames, 12-20 23:30Z to 12-22 01:23Z), gold/silver/copper within +-0.3%.

### 2b. Monthly rungs (latest frame 12-22 01:23Z; vol = realised, last 336 hourly closes: gold 0.249, Brent 0.308, silver 0.457, copper 0.281, natgas 0.537, WTI 0.313)
Reflection price = the `reflect()` of `p5_reflect_extremum_m1` (1-min discretisation), S = perp ref, T to 2027-01-01 04:59:59Z. "Excess" = (perp extreme - barrier)/barrier for highs, (barrier - extreme)/barrier for lows, window = candle hours fully inside 12-09 22:20Z..now, two bounds: hourly **wick** (upper bound of the perp's 1-min-close extreme) and hourly **close** (lower bound). Sizes are YES bid/ask depth in contracts.

| rung | excess wick / close | YES bid / ask (size) | last | volume | reflect @ basis 0 | model @ ladder-median basis | model @ settle-bracket ends |
|---|---|---|---|---|---|---|---|
| **Brent HIGHM T90** | **+0.33% / +0.01%** | 0.66 / 0.75 (2 / 203) | 0.70 | 1,621 | **0.86** (0.83-0.89 at vol +-20%) | 0.76 | 0.72 .. 0.81 |
| **gold LOWM T3750** | +3.86% / +3.78% (touched) | 0.95 / none (200 / 0) | 0.99 | 216 | 1.00 | 1.00 | 1.00 |
| gold LOWM T3600 | -0.14% / -0.23% | 0.87 / 0.97 (200 / 100) | 0.87 | 209 | 0.95 | 0.95 | 0.96 .. 0.91 |
| gold HIGHM T3850 | -0.17% / -0.66% | 0.16 / 0.26 (200 / 100) | 0.21 | 548 | 0.11 | 0.11 | 0.11 .. 0.13 |
| Brent LOWM T80 | -2.47% / -2.80% | 0.09 / 0.18 (2 / 106) | 0.18 | 469 | 0.03 | 0.05 | 0.05 .. 0.04 |
| copper LOWM T5 | -5.00% / -5.29% | 0.02 / 0.12 (200 / 200) | 0.11 | 251 | 0.05 | 0.05 | 0.06 .. 0.05 |
| natgas LOWM T2.8 | -11.8% / -11.8% | 0.15 / 0.25 (100 / 200) | 0.20 | 90 | 0.12 | **0.21** | 0.22 .. 0.20 |
| WTI HIGHM T84 / T86 / T88 | -1.5% / -3.8% / -6.0% | 0.04/0.45, 0.02/0.37, 0.02/0.16 | 0.47/0.02/0.09 | 3040/859/260 | 0.58 / 0.32 / 0.15 | n/a (no Pyth WTI daily) | n/a |
| WTI LOWM T72 / T74 | -4.4% / -1.6% | none / 0.07, none / 0.10 | 0.02 / 0.04 | 1126 / 2382 | 0.02 / 0.06 | n/a | n/a |
| *earlier frames:* Brent HIGHM T92 (12-21 05:24Z) | -2.0% / -2.2% | 0.45 / 0.53 (4 / 14) | 0.52 | 904 | 0.53 | 0.45 | 0.42 .. 0.49 |
| Brent HIGHM T94 (12-21 02:51Z) | -4.1% / -4.2% | 0.21 / 0.31 (200 / 100) | 0.98 | 1 | 0.30 | 0.25 | 0.23 .. 0.27 |
| natgas HIGHM T3.7 (12-21 03:53Z) | +8.1% / +2.65% (perp-touched) | 0.03 / 0.13 (100 / 200) | 0.13 | 158 | 1.00 | 0.06 | 0.05 .. 1.00 |

Reading the untouched rows: where the basis is large the quote follows the basis-shifted model, not the basis-0 one: natgas LOWM T2.8 mid 0.20 vs 0.12 at basis 0 and 0.21 at -2.6%; Brent HIGHM T92 mid 0.49 vs 0.53 / 0.45; T94 mid 0.26 vs 0.30 / 0.25. Where the basis is ~0 (gold HIGHM T3850, copper LOWM T5, gold LOWM T3600) the two columns coincide and nothing is learned. Rows for the earlier frames use the extremes and ref as of that frame; full columns for every rung are in the .out.txt (part D, D4).

**Brent HIGHM T90 (the desk trader's case).**
- Perp extreme: hourly closes max 90.01 (12-10 15:00Z candle, volume 29.6k), wicks 90.17 (12-10 15:00Z) and 90.08 (14:00Z). The 90.30 high in the 12-22 00:00Z candle (hour 23:00-00:00Z) opened at 88.98 after a 89.35 close and sits on the 90.30 ask that the frames at 22:17Z and 22:49Z show in the halted book (bid/ask 85.91/90.30 while ref stayed 89.31-89.33, `open` = 0). It is a reopening/book wick, not a ref print. The ref in the frames never exceeded 89.40.
- Market: not a dead book. 74 frames, YES bid 0.59-0.67, ask 0.68-0.76 throughout; connector book at ~01:34Z: YES best bid 0.63 x 200, best NO bid 0.27 x 108 (= YES ask 0.73), further NO bids 0.26 x 100, 0.25 x 2; volume 1,621 and open interest 1,315 contracts. Spread 10c, depth 100-200 per side.
- If the perp max close of 90.01 were a Pyth close the rung would be YES at ~1.0; the market quotes 0.66-0.75. Under the 12-21 basis (Pyth 0.39-0.95% below the perp) the perp's 90.01 corresponds to a Pyth level of 89.16-89.66, the 90.17 wick to 89.3-89.8, even the 90.30 wick to at most 89.98: under the whole bracket the rung was **not** touched, and the remaining 8-9 days of reflection price at S = 89.26 x (1+basis) is 0.72-0.81 (0.76 at the ladder-implied -0.66%). The quote (bid 0.66 / ask 0.75, mid 0.705) sits at or just below that: the basis solved from the quote is **-1.35% (bid), -1.04% (mid), -0.74% (ask)** at vol 0.308. The ask side agrees with both the ladder and the settle bracket; the mid implies a somewhat larger offset than either, which a 5-point lottery/vol-skew premium or a vol 15% lower would also explain. At basis 0 the model says 0.86 (0.83-0.89 at vol +-20%): that is above the market's ask by 11 points, which is the "basis or stale" evidence the desk asked about, and here the basis explains it.
- The 12-10 15:00Z perp close of 90.01 was 0.01% above the barrier; a buffer of 0.4% (barrier x 1.004 = 90.36) would have stood aside from it, as the strategy does.

**Gold LOWM T3750.** Perp hourly closes below 3750: 264 of the last 264 (desk quoted 248 of 264; I count on the same cache, `candles`); window min hourly low 3605.1 (12-16 23:00Z), 3.9% through. The rung appears in the frames only from 12-21 16:08Z (19 frames; snapshots drop rungs with no 24 h volume); the YES bid is 0.95 in 10 of them and 0.79 in 9, alternating, **no YES ask in any**; last 0.99; volume 216 and open interest 216 contracts since listing 12-09; connector book (~01:34Z): YES bids only, 0.95 x 200, 0.75 x 16, 0.12 x 125, 0.09 x 1, 0.03 x 500, 0.02 x 503, 0.01 x 50,000, and **no NO bids at all** (nobody sells YES at any price). To make a 0.95 bid fair the Pyth min close would have to be >= 3750 throughout, i.e. a basis of +4.2% (the model's number at the bid); gold's measured basis is -0.04..+0.25%. Last trade 0.99. The market is still `active` with `result` blank at 01:34Z and `close_time` 2027-01-01T04:59:59Z, so a touched YES pays about 10 days from now; the 5c discount with no seller is a resting bid, not a price (why nobody offers at 0.96-0.99 is not something the data shows). Evidence on the basis: none. (The barrier-bounds note's observation that Pyth HIGHM/LOWM do not finalise early is the n = 1 reason a touched rung can sit below par.)

**Gold LOWM T3600.** Not touched in the perp (excess -0.14% wick, -0.23% close), now 8 below. Quote 0.87/0.97 (mid 0.92, last 0.87, depth 200/100, 71 frames, bid 0.68-0.89) against 0.95 at basis 0 and 0.91-0.96 over the gold bracket: consistent, no basis signal beyond "gold basis is small".

**Natgas HIGHM T3.7 (12-21 03:53Z frame, no longer listed).** Perp hourly close max 3.798 (+2.65%), wick 4.00; YES 0.03 / 0.13 (100 / 200), last 0.13, volume 158. A perp-only reading says touched (1.0). The quote is consistent with a basis of -2.6% or lower (model price 0.05-1.00 over the bracket (-2.72%, -2.25%], 0.06 at the ladder -2.61%). Same sign and size as the natgas settle (-2.3% to -2.7%) and the P3 note's ladder gap; the P5 `hit_buf` 0.4% would call it touched.

**WTI.** No Pyth daily ladder exists (KXWTI is an ICE settle), so the WTI basis has no settled datapoint and the WTI rungs' books are too wide to read (HIGHM T84 bid 0.04 / ask 0.45; T86 0.02/0.37). The Brent result is a warning that an oil perp on a 1M continuous index can sit 0.4-1.0% from the base Pyth feed (the universe note lists WTI1M as the WTI perp's index), but it is not a WTI measurement.

**Perp underlying vs Pyth feed (connector `get_perps_market`, fetched 01:38Z).** KXBRENTFUTURE: `underlying_ticker` Commodities.Index.BRENT1M/USD; KXHHGASFUTURE: Commodities.Index.HHGAS1M/USD. The Pyth markets name feed 3446 (Brent) and 3265 (NATGAS). A 1M-continuous index versus a different Pyth series is the obvious mechanism for the Brent and gas offsets; I did not measure it (no Pyth price series in `data/`).

## 3. What is and is not identified

Identified (with n):
- The basis interval at one instant (12-21 22:00Z) for gold, Brent, silver, copper, natgas (n = 1 each, bracket widths 0.16-0.59%).
- That gold's Pyth-minus-perp was within (-0.04%, +0.25%] and cannot be +4% (so the gold LOWM T3750 quote is not a basis signal); that Brent's was negative (Pyth below perp) by between 0.36% and 0.97% under every perp measure used, and natgas's by between 2.25% and 2.72%.
- That the daily-ladder medians (<= 4 h to close, n = 7 frames each) matched the settle on all five underlyings, and that Brent's market-implied gap was steady (-0.54..-1.00%, 52 frames over ~2 days).
- That perp candle labels are end-labelled and that candle closes follow the perp mid rather than the index ref (natgas by -0.37%).

Not identified:
- Any dispersion or time series: one settle per underlying, so no sd, no stationarity test, and no evidence the offset on 12-10 .. 12-16 (when the monthly extremes printed) equalled the 12-21 value. The Brent and gas offsets may be roll/term-structure effects that change with the calendar.
- Anything finer than the bracket width: silver (0.59%) and Brent (0.56%) are wider than the 0.4% buffer.
- WTI, platinum, palladium (no Pyth daily ladder in this universe; the P6 metals were not in scope).
- Weekly 13:45 ET settles (Dec 24) and the Dec 31 5 PM monthly ladders: not yet settled.
- Whether the perp's 1-min closes (not the hourly wicks/closes I have) exceeded a barrier: the hourly high/low is an upper bound of the minute-close extreme and the hourly close a lower bound; the tables use both.
- The market's implied basis (2a, 2b) assumes the market prices Pyth correctly; it is corroborated at the 12-21 settle only.

## 4. The one-line check per desk-trader claim
- "gold LOWM T3750: perp below 3750 on 248/264 closes, market bids 0.79 with no ask": 264/264 on the cache; bid is 0.95 now (0.79 earlier), no ask in any of 19 frames, no seller on the connector book, 216 contracts ever traded. Not basis evidence (needs +4.2%).
- "Brent HIGHM T90 trades 0.65-0.76 after a perp hourly high of 90.17": the book is two-sided and deep; the discount is the Pyth-below-perp basis (-0.39..-0.95% on 12-21).

## 5. hit_buf supported by the evidence (fraction of the barrier; `p5_reflect_extremum_m1.py` has 0.004 for both sides)

Basis d = Pyth/perp - 1, union of the bracket over candle close / bar ref / interpolated frame ref. For a **high** rung the perp extreme must exceed the barrier by at least -d to guarantee the Pyth close did; for a **low** rung, by at least +d. "At least" is the offset the bracket proves was present; "enough" is the worst the bracket allows. One instant per underlying; a range for that instant, not a distribution.

| underlying | basis (Pyth - perp), union | HIGH rung buffer: at least .. enough | LOW rung buffer: at least .. enough | ladder-implied (<= 4 h) | does 0.4% cover it |
|---|---|---|---|---|---|
| gold | (-0.04%, +0.25%] | 0.00% .. 0.04% | 0.00% .. 0.25% | +0.02% | covered on that day |
| Brent | (-0.97%, -0.36%] | **0.36% .. 0.97%** | 0 (Pyth below perp helps lows) | -0.66% | 0.4% sits inside the range: sufficiency not shown (bracket 0.61% wide) |
| silver | (-0.24%, +0.41%] | 0.00% .. 0.24% | 0.00% .. 0.41% | +0.03% | sufficiency not shown (bracket 0.65% wide) |
| copper | (-0.37%, +0.06%] | 0.00% .. 0.37% | 0.00% .. 0.06% | -0.09% | covered on that day |
| natgas | (-2.72%, -2.25%] | **2.25% .. 2.72%** | 0 | -2.61% | **not covered (needs >= 2.25%)** |
| WTI | not measurable | n/a | n/a | n/a | n/a |

Caveats on these ranges: (i) a symmetric 0.4% is wrong in kind for Brent and natgas: the offset is one-signed, so the HIGH-rung buffer must be large and the LOW-rung buffer is zero or negative (a perp low that touches the barrier already implies Pyth touched); (ii) they bound the basis, not the minute-level noise between a perp and a Pyth 1-min close (not measurable here), so a margin for that is additional; (iii) the offset at the date the extreme printed is unobserved; (iv) the ranges describe what the evidence supports, not a trading recommendation.

## 6. Connector reads made (public only; times Z on 2026-12-22)
- `get_market` finalised rungs, 01:30: the 10 results in section 1. 404: KXCOPPERD-26DEC2117-T5.5 and T5.49, KXGOLDD-26DEC1817-T3600 and T3650, KXBRENTD-26DEC1817-T89 and T90, KXGOLDW-26DEC1713-T3600 (strikes guessed; absence of a result is not absence of the market).
- `get_event_odds`: KXGOLDD-26DEC2117 returned 0 open outcomes (settled); KXGOLDD-26DEC1817, KXBRENTD-26DEC1817, KXGOLDW-26DEC1713 404; KXGOLDMON-26NOV3017 429 (rate limit, not retried). `search_markets` returns open events only.
- `get_market_orderbook` KXGOLDLOWM-31DEC26-T3750 and KXBRENTHIGHM-31DEC26-T90 (~01:34); `get_market` KXGOLDLOWM-31DEC26-T3750 (status active, result blank, close 2027-01-01T04:59:59Z).
- `get_perps_market` KXBRENTFUTURE and KXHHGASFUTURE, 01:38 (underlying tickers).
The script embeds the 10 connector results as `CONNECTOR_SETTLED` (the shell cannot reach Kalshi, so those are hand-transcribed with their tickers).

## 7. To extend the sample (not done here)
Each weekday at 22:00Z five Pyth daily ladders settle; after each, read the bracket strikes with `get_market` (finalised, `result`), add them to `CONNECTOR_SETTLED`, and re-run: every day adds one bracket per underlying (the ledger's `settled.json` keeps only some rungs). The 12-31 22:00Z monthly ladders (KXBRENTMON, KXGOLDMON, KXNATGASMON, ...) and the KXGOLDHIGHM/LOWM windows close 2027-01-01 04:59Z; the HIGHM/LOWM settlements will say directly whether the perp wicks (Brent 90.17, gold lows, natgas 3.798 closes) counted. The Dec 22 22:00Z settle (KXGOLDD-26DEC2217, KXBRENTD-26DEC2217, ...) is the next datapoint.
