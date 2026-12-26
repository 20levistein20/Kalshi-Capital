# P5: the natgas perp is not the venue's natgas (basis study), 2026-12-26 — Ingrid Castellanos-Weir (PM)

Scripts: `p5-natgas-copper-basis-2026-12-26.py` (+ `.out.txt`, `.json`), `p5-natgas-highm-basis-adjusted-2026-12-26.py` (+ `.out.txt`).
Inputs: `engine.panel.prints` (venue settlement print per event) and `data/cache/perp_candles.json`. Same pairing rule as `score_touch.py::feed_gaps`
(candle END stamp nearest the close, within 35 min, frozen dropped). Control: my WTI +$0.218 (n 23), gold -$1.148, silver -$0.014, Brent -$0.314 match the
12-25 study's +$0.216 / -$1.154 / -$0.014 / -$0.323. One blind subagent reproduced the natgas, copper and window numbers from raw inputs only (all agree).

## Findings
1. **Natgas basis (print minus HH perp close), n = 18 pairs, 11-30 to 12-23:** mean -170 bp, sd 338 bp, range +302 to -673 bp. It is a slow drift, not noise:
   +65 bp (11-30), +302 (12-07), zero crossing 12-08/09, -673 (12-14), -127 (12-23). Lag-1 autocorrelation 0.92; carrying the last print's basis forward
   gives a one-step RMSE of 134 bp against 380 bp for "basis = 0". Likeliest cause is a different contract month or reference between the venue's index and
   the HH perp (not measured here; Pyth feed 3265 is not stored). The basis moves by ~140 bp between prints.
2. **Copper basis, n = 22 (21 independent):** mean -3 bp, sd 9 bp, no persistence (autocorrelation -0.38, predicting 0 beats the last print). The copper perp is a
   sound underlying for copper HIGHM/LOWM; natgas is not. WTI (+27 bp, sd 37), Brent (-37 bp, sd 55), gold and silver (-3 bp) were already measured.
3. **KXNATGASHIGHM since the window start (12-09 22:20Z), 252 hourly candles:** perp max close 3.798 / max high 4.000; carrying the interpolated basis, the
   venue-scale max close is 3.646 and max high 3.745. The only candle that reaches 3.70 on the venue scale is the Sunday reopen bar ending 12-14 00:00Z
   (range 3.574 to 4.000, volume 959k against 50-200k beside it). Excluding it the venue-scale max high is 3.653.
4. **Correction to the 12-26 quant's filed prediction** ("T3.7/T3.8/T3.9 resolve NO"): it stands for the perp-close reading (no venue-scale close reaches 3.70) but it
   is not a clean call. T3.7 hangs on one wick bar that the venue's index may or may not have printed; T3.8 would need the venue's true max 147 bp above my estimate
   (about one 138 bp basis step); T3.9 needs +414 bp. The market's T3.7 bid 0.08 / ask 0.18 and T3.8 0.08-0.12 is not obviously wrong. **No mispricing is established;
   nothing here supports buying NO.**

## Limits
18 pairs, one regime change in them; the basis between daily 22:00Z prints is interpolated, not observed; the venue settles on one-minute Pyth closes, which can
exceed an hourly close (the high-based column is the upper reading); the candle cache ends 12-24 19:00Z, so the basis after 12-23 is carried flat at -127 bp.

## Rule for any P5 natgas bot
Never take the HH perp's `ref` or its running max as the venue's natgas. Price on `ref x (1 + b)` with `b` the latest venue print minus perp (and re-anchor at every
daily close), with an uncertainty of at least 140 bp per print step, or price against the ladder's own fit. A bot that sets fair = 1.0 on a perp crossing is wrong
for natgas. The scorers' natgas extrema rows (`score_extrema.py`, 12-31 / 01-01) should be read with this basis in view; the protocol is not edited.
