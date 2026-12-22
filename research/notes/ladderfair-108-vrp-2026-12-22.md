# LADDERFAIR-108: is there a volatility risk premium in the daily commodity ladders? (2026-12-22, research, read-only)

**Verdict.** Unproven, leaning positive on the one day that can be scored, and not testable beyond that before March 2027. On Monday 2026-12-21 the ladder's implied sd was above the perp's forward realised sd on all 6 settled ladder-days (mean 1.67 over buckets, 1.31 Brent to 2.31 gold) and a wide short-vol bracket on real quotes netted +19.8c per contract after fees and spread (8 of 8 cells settled inside). That is **6 ladder-days on 1 date, about 2-3 independent series**, and most of the ratio is a quiet last session against the 7-day vol, not a premium: implied/V7 averaged 1.13 and the month of candles shows realised(window)/V7 of only 0.63 to 0.86 in the last 1-4 hours before the 22:00Z settle. Net of V7 the premium estimate is 1.14-1.45 (inference, implied side from 1-2 ladder-days). The narrow bracket lost (-4.5c at the signal), long vol lost on every side tried, and a proxy backtest on 19 weekday settle days breaks even at implied/V7 of about 0.97 (4 h), 0.98 (8 h) and 1.20 (16 h). Everything below is printed by `research/notes/ladderfair-108-vrp-2026-12-22.py` into `.out.txt` (run twice: byte-identical; also from `/`); tags: [S] script output, [R] read from a source, [I] inference.

Reproduce: `python3 -I research/notes/ladderfair-108-vrp-2026-12-22.py` (6 s). It reads `data/snaps` (104 frames to 12-22 04:26Z), `data/meta/{settled,perp_tape}.json`, `data/cache/perp_candles.json`; data frozen at `ASOF`, so a later sync does not change the output. No network, nothing written, no Kalshi account tool. Fit code copied from `p8-leadlag-2026-12-22.py`; the bracket fit is leave-one-out (both legs removed; |sigma_LOO/sigma_full - 1| mean 0.9%, max 4.3%) [S].

## Q1. Implied / forward realised sd, by series and hours to close [S]
Forward realised = hourly candle path from the frame to the settle (tape 10-minute grid as cross-check). One cell per ladder-day (mean over its frames in the bucket); n = ladder-days, **all on one date**.

| bucket | n | mean | median | series > 1 | tape-based mean |
|---|---|---|---|---|---|
| 0.5-1.5 h | 1 | 1.38 | 1.38 | 1 of 1 | 1.91 |
| 1.5-3 h | 3 | 4.05 | 2.05 | 3 of 3 | 1.50 |
| 3-6 h | 6 | 2.24 | 2.14 | 6 of 6 | 1.42 |
| 6-12 h | 6 | 1.75 | 1.59 | 6 of 6 | 1.29 |
| 12-24 h | 6 | 1.38 | 1.29 | 6 of 6 | 1.22 |

Per series, 12-24 h: WTI 1.24, Brent 1.21, gold 1.78, silver 1.34, copper 1.63, natgas 1.09. The 1.5-3 h mean is gold's single frame (8.23) and should be ignored. The tape-based realised vol is 1.0-1.9x the hourly one (10-minute noise), so the pooled ratio is 1.32 on the tape and 1.82 on candles over the same 171 frames. Ex-ante implied/V7 on the same days: WTI 1.36, Brent 1.18, gold 1.16, silver 1.18, copper 0.83, natgas 1.06.

## Q2. Persistent? Stable sign? [S, I]
- Realised(window)/V7(start) over 19 weekday settle days per series (hourly candles, WTI window ends 19:00Z as a proxy for 19:30Z), rms q pooled over series: **0.63 (1 h), 0.78 (2 h), 0.86 (4 h), 1.05 (8 h), 0.99 (16 h)**. The end of the session is quiet by about a fifth to a third in vol: a seasonal effect a ladder can price, which is why the raw ratio overstates the premium.
- Day-to-day persistence of ln q: lag-1 autocorrelation 0.11, 0.07, 0.14, 0.26, 0.10 for h = 1, 2, 4, 8, 16: weak. Cross-series correlation 0.16-0.36, so **2.1-3.4 effective independent series per date**; 34-64 effective series-days in the history, versus **1 settled date (+1 partial date) on the implied side**.
- Combined estimate [I] = implied/V7 (frames) / rms q (history): pooled 1.45 (1 h), 1.41 (2 h), 1.28 (4 h), 1.15 (8 h), 1.14 (16 h); above 1 for 6 of 6 series at 4, 8 and 16 h. By series at 4 h: WTI 1.28, Brent 1.63, gold 1.09, silver 1.32, copper 1.37, natgas 1.02. Sign stable across series on this day; it is a common factor, not six confirmations.
- The unsettled 12-22 ladders (partial window 00:00-04:00Z, realised/V7 vs the same clock window's history rms q): WTI 1.09 vs 0.73, Brent 1.15 vs 0.71, gold 0.67 vs 1.33, silver 1.20 vs 1.57, copper 0.75 vs 1.45, natgas 0.25 vs 0.52: mixed, and not a VRP estimate.

## Q3. Short-vol bracket, net of fees and spread [S]
Taker at the ask on both legs; fee per leg `ceil_to_cent(0.07*100*P*(1-P))/100` (engine/fees.py); ex-ante signal SIG = sigma_imp(LOO)/V7, grid 1.0-1.3 fixed beforehand, primary 1.20; frames at settle - 8, 4, 2, 1 h (2 h and 1 h mostly have too few anchors: 9 of 24 ladder-day-horizons had no fit).

| rule | selection | cells / ladder-days | net per contract | gross at mid | spread | fees | per $ max loss | wins |
|---|---|---|---|---|---|---|---|---|
| WIDE (K1 <= c - w, K2 >= c + w) | all cells | 8 / 5 | +19.8c | +22.4c | 1.2c | 1.3c | +0.25 | 8 |
| WIDE | SIG >= 1.2 (primary) | 4 / 3 | +18.3c | +20.8c | 1.2c | 1.2c | +0.22 | 4 |
| WIDE | oracle ORA >= 1.2 (look-ahead) | 8 / 5 | +19.8c | | | | +0.25 | 8 |
| NARROW (adjacent rungs around c) | all cells | 11 / 6 | +23.5c | +29.1c | 2.3c | 3.4c | | 5 |
| NARROW | SIG >= 1.2 | 5 / 4 | -4.5c | +0.8c | 2.0c | 3.3c | -0.18 | 1 |
| long vol WIDE | all cells | 6 / 4 | -25.3c | | | | -1.00 | 0 |

Friction 2.6c per WIDE cell means the ladder sd must exceed the true sd by **6.6% (median 5.1%)** to break even (dP/dln sd peaks at 0.484 at a half-width of one sd). Cash out per $ of cash laid out +0.110 for all WIDE cells. Every WIDE bracket settled inside, so the realised figure is the same for every selection rule (the ex-ante and oracle selections pick the same cells) and says nothing about how the rule discriminates.

**Proxy backtest (simulated ladder prices, perp-close outcomes, NOT ladder data)** [S]: pooled short-vol net per contract at implied = k x V7: k = 1.0: +2.7c (4 h), +1.5c (8 h), -6.7c (16 h); break-even k* 0.97, 0.98, 1.20. At each series' own observed implied/V7: +10.8c (2 h), +5.4c (4 h), +6.5c (8 h), -2.1c (16 h), series-day sd 30.5-44.1c. Crude positive (WTI +14.5c, Brent +10.9c at 4 h), metals negative (gold -10.8c, silver -5.9c). Power: +5c needs 325-338 series-days (about 125-160 dates), +10c needs 81-84 (31-39 dates), +3c about 900 (345-436 dates).

## Q4. Outside evidence [R] (details and URLs in `research/ideas/LADDERFAIR-108.md`)
- Trolle and Schwartz (crude and natural gas, NYMEX 1996-2006): variance risk premia negative, i.e. implied above realised; long variance swap -2.96 USD (crude) and -3.58 USD (gas) per 100 USD notional; shorting variance Sharpe 0.59 (crude), 0.35 (gas).
- Prokopczuk, Symeonidis, Wese Simen (21 commodity markets, 1984-2011, 60-day swaps): variance swap payoffs significantly negative in most markets (abstract; no figures read).
- BIS WP 619: OVX minus realised mean 1.52 vol points (sd 1.80; 2007-2014), GVZ minus realised 0.92 (sd 1.24; 2008-2014).
- Kang (crude, 1990-2010): all VRP negative: -1.65% (1 m, not significant), -1.87% (3 m), -2.46% (6 m, significant); persistent (autocorrelation 0.83 at 1 m).
- Energy option demand pressure (JBF 2023, abstract): speculators net long, producers net short; call returns lower the larger the speculators' net long; VRP negative.
- Digital strips differ: payoff is a cliff, delta at the strike grows like 1/sqrt(time) (a worked example needs a USD 83.8m hedge per USD 1m payout one trading hour out), pin risk is not hedgeable, skew rather than level is the main exposure (riskhub simulation, not a refereed source). All of these studies measure index or ETF-implied variance over days to months; none covers a same-day 5 pm candle settle.

## What would change my mind / next steps
Pre-registered in the idea: evaluate on ladder-days settling 12-22 to 01-14 with this script (`--asof`, `--ext`); kill if the money, premium, cost or event-day tests (K1-K4) fail. Archive the tape within a day of each settle (it is a rolling 24 h window), and fetch each settle's bracketing rungs with public `get_market`. Spot-checks done here: gold T3628 `no`, natural gas T3.135 `no`, Brent T88.50 `yes`, all finalized, matching the LADDERFAIR-106 results.
