# P5 running-max/min model, scored on the 2026-12-31 closes (frozen protocol, run 2027-01-01 07:50Z)

Quant P5, bell C. Scorers run unedited from `research/notes/p5-prereg-score-2026-12-31/` (`score_extrema.py --score --candles <copy of
data/cache/perp_candles.json taken at 07:49Z>`, `score_touch.py --score`); outputs `results_extrema.{md,json}`, `results_touch.{md,json}` are
those files as printed. Extra analysis below reads `results_extrema.json` rows only (no new data, no edit to any protocol).

## 1. Verdict lines, whole
- `protocol sha256 82bfcd8192f4c4d530a3a83c631733572cc28f132d8d7a46f5b834010c7886f0; scorer 2b51a530320c; asof 01-01 07:50Z; settled events scored 19, skipped (unsettled) 12`
- Extrema: **`VERDICT: SEAT`** — "Events with headline rows 7 (5 underlyings); model beats the mid on 6; clearing rows 11, net P&L sum 0.773; chance a coin-flip model gets >= 6 wins on this N: 0.062."
- Touch: **INSUFFICIENT** — "Independent headline events 3 (need 6); events where the model beats the market on Brier 3; pooled mean Brier difference (model - market) -0.00235; clearing rows (>= 6c net) 0". Package (WHEN YES + terminal NO): **NOT A LOCK** on both GOLD (worst print-perp basis +1.21 $) and WTI (+0.96 $); 1 costed row, net -0.023.

## 2. Why the SEAT line is not an edge claim (PROTOCOL §6 says so itself: "passing it is not an edge claim")
- **All 20 headline rows resolved NO** (`y = 0`: 20 of 20). The model's probabilities on them are 0.00-0.13 and the mids 0.02-0.37. Any predictor that says
  a lower number than the mid on a row that resolves NO "beats" it: a constant 0.00 would win all 7 events too. The test never had a YES to get wrong.
- 7 events are 5 underlyings (Brent HIGHM+LOWM share a path, WTI HIGHM+LOWM share one): 6 wins of 7 is p 0.062 for a coin flip, before that correlation.
- The 11 clearing rows are all far-rung NO buys at a 1-lot, ask-side price, pooled over four horizons: Brent HIGHM 7 rows (+0.327), gold LOWM 2 (+0.408),
  Brent LOWM 1, WTI LOWM 1; zero clearing rows lost because zero rows had a YES. That is the fund's `unproven` cell (no losing event), ~+7c a row against a 90c+ tail.

## 3. What the SEAT line leaves out: the touched stratum (153 rows, 10 events; protocol §2 sets model = 1.0 once the perp record crossed the barrier)
| event | rows | resolved YES / NO | Brier model (=1) | Brier mid |
|---|---|---|---|---|
| KXNATGASHIGHM | 20 | 8 / **12** | 0.600 | 0.001 |
| KXWTIHIGHM | 16 | 4 / **12** | 0.750 | 0.005 |
| KXNATGASLOWM | 26 | 24 / 2 | 0.077 | 0.001 |
| Brent H/L, gold L, silver L, copper H, WTI L, palladium H (7 events) | 91 | 91 / 0 | 0.000 | 0.001-0.171 |
| **pooled** | 153 | 127 / 26 | **0.170** | **0.028** |
- Natgas HIGHM T3.7/3.8/3.9 (perp high 4.0, venue settles on Pyth 3265): the prediction filed 12-26 ("resolve NO despite the perp record") was right, the mid (0.02-0.08) was right, the model's 1.0 was wrong on 12 rows. NATGASLOWM T2.6 (perp low 2.437) likewise.
- WTI HIGHM: `ext = 199.99` on all 12 rows that resolved NO (the other 4 rows are lower rungs the perp really crossed). Cause found: **one corrupt hourly candle in `data/cache/perp_candles.json`: KXWTIFUTURE 2026-12-31 11:00Z period start, high 1.9999 (= $199.99), o 0.7921 c 0.8072** while the perp traded 0.79-0.81. The mid (0.03-0.11) ignored it. Same file: KXTTFFUTURE 2026-12-31 08:00Z low 0.1, close 0.1 (true ~0.70). No other candle in any of the 12 perps is beyond 1.5x / 0.5x its median. Engineering request filed: `ops/requests/P5-perp-candle-spikes.md`.
- So the touched rule fails twice, on two different causes (venue source basis, natgas; a bad candle, WTI), and the market beat it 0.028 to 0.170 Brier. n = 10 events / 5 underlyings, so this is a defect measurement, not a calibrated error rate; the two failing events are 24 of the 26 misses.

## 4. Real-engine replay of the desk's extrema files (`backtest.py --mode snaps`, 579 steps, run today, sim P&L is plumbing only but the engine is the real one)
- `p5_reflect_extremum_m4` (hit-guard): pnl **-23.39**, 5 fills, fees 2.75, sharpe -2.32, out-of-sample half -23.39; longest stretch without a fill 10.31 days (idle rule would retire it).
- `p5_reflect_extremum_m3` (rules window): pnl **-33.56**, 5 fills, fees 2.98, sharpe -3.32, out-of-sample half -30.13.
- Neither is gated for seating, neither is on the board, nothing was changed.

## 5. Decision (mine, and it departs from the printed line on purpose)
**Not seated, not registered on the forward board.** Reasons in order: the SEAT verdict is a sign test on rows that all resolved NO (section 2); the touched stratum, which is where an extrema model actually has to decide, loses to the market 0.170 to 0.028 (section 3); both extrema files lose in the engine replay (section 4). Protocol not edited; this note is the reading. What would change it: >= 6 events in which a headline rung resolves YES for the model to be wrong about, and a touched rule that requires a margin above the print-minus-perp sd (natgas, and the Pyth / ICE / EIA source generally) and rejects a candle high/low more than a few sd from its neighbours.
- Idea still open for a mutant: BARRIER-511 stale-book episodes (1 of 10 needed). No new idea filed; the next one worth building must start from a YES that happened.
