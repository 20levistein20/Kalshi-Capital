# P4-05 entry on 12-24 13:11Z: why the gate opened, D24 error, kill rule, position (paper only)

Scripts `01`..`04` (+ `h.py`), outputs beside them. Real, unmodified bot code (hash `e4b0ee744497bf19` = account hash), perp bars from
`data/meta/perp_bars.json` as the engine builds them. Data through the 12-24 15:13 frame. Replay at 13:11 gives **P(>4.92) = 0.7662 = the logged fair**.

## Recommendation
**Pause P4-05 now, hold the 13 contracts to the W-28 settlement, retire after it.** No mutant, no param change. No edge claim.

## (a) Why the gap fell inside `max_gap` (5.0c)
All 30 frames of 12-24 are in `01_frames_1224.txt`. 00:24 to 12:40: blocked by `max_gap` (+5.34 to +7.04c). 13:11 to 15:13: inside (+4.74, +4.08, +3.06, +2.98, +2.86c).

| | 12:40 (last blocked) | 13:11 (entry) |
|---|---|---|
| walk starts from | last print D23 5.0025 (no D ladder open 05:01-12:40) | **D25 ladder crossing 4.9734** (new listing) |
| model centre / sigma | 4.9886 / 0.0626 | 4.9647 / 0.0616 |
| W-28 0.5 crossing | 4.9299 | 4.9174 |
| gap / n_errs | +5.87c / 2 | +4.74c / 2 |

- Gap change -1.13c = model -2.38c minus ladder -1.26c. The ladder moved **away**; the model moved toward it.
- Model move: start level/time -2.39c, wholesale target +0.01c, learned margin (1.6780) 0.00c, hindcast errors 0.00c. Correction term -1.749c on both.
- With no D ladder at 13:11 the gap is +7.14c (blocked). Inside the gate by only 0.26c; a D25 crossing 0.34c higher would have blocked it. That crossing came from quotes 20c wide, 25 lots (4.970 0.67/0.87, 4.975 0.27/0.47).
- The ladder dip is why there was something to buy: >4.92 ask was 0.86 at 12:40 (above `px_hi` 0.8), 0.44 at 13:11, 0.65 at 13:41.
- **0.7662 is the bot's Gaussian, not a cap**: 1-Phi((4.92-4.96474)/0.06160). Sigma is set by the fixed `msd` 0.06 used while n_prints < 4. Logged edge 0.3262 = fair - 0.44 (bot's own, after fee: 0.309).
- Size: the bot asked for 874 contracts ($400 / 0.4573); the engine filled 13 (50% of 27.34 displayed).
- **After D24 (n_prints 4), `msd` becomes stdev(obs) floored at 0.02 and sigma halves to 0.0297** (14:12 on). Same centre, much more extreme probabilities (0.896 at 15:13).

## (b) One-step errors (actual - forecast), the bot's own `model_errors` (`03`)
| D24 value used | margin | D22 | D23 | D24 | n | mean | RMSE |
|---|---|---|---|---|---|---|---|
| 4.9875 (mid) | 1.6684 | -0.58 | -1.60 | **-1.80c** | 3 | -1.33c | 1.43c |
| 4.9850 (edge, excluded: `>4.985` is strict) | 1.6684 | -0.58 | -1.60 | -2.05c | 3 | -1.41c | 1.54c |
| 4.9900 (edge) | 1.6684 | -0.58 | -1.60 | -1.55c | 3 | -1.24c | 1.33c |

- D24 forecast 5.0055. Point-in-time (margin learned before D24, 1.6780): -1.88c at mid (-2.13 / -1.63 at the edges).
- D22/D23 differ from the 12-24 study (-0.65 / -1.68) only because the margin now includes D24.
- All three are over-forecasts. n = 3, one falling regime.

## (c) Pre-declared kill rule (12-24 bias study, section d), as written
- **(i) D24 and D25 errors both >= -0.5c: FAILED, already impossible.** D24 is -1.55 to -2.05c anywhere in the bin. D25 not yet in; it cannot change this.
- **(ii) unmodified bot inside `max_gap` with n_errs >= 2: MET** at 13:11, 13:41 (n_errs 2), 14:12, 14:43, 15:13 (n_errs 3).
- **Rule result: (i) AND (ii) is false, so the retire recommendation is not reversed.** Its stated reason "cannot trade" no longer holds.

"If kept" triggers:
| trigger | status |
|---|---|
| one-step error <= -2.0c on any print | **Not fired** (B1, mid: -1.80; 3-decimal values 4.986-4.990: -1.95 to -1.55). Close: 0.20c at mid. The excluded edge (-2.05) and the point-in-time variant at 4.986 (-2.03) would cross it |
| net P&L < -$100 | Not fired (+3.15 marked at 0.70). The held position can lose at most $5.95 |
| settled W/D print lost | Undecided (W-28 closes 12-28 04:59Z; 0 settled) |
| no settled trade by 12-31 | Undecided |

## (d) Position: 13 YES >4.92 @ 0.44, fee 0.23, cost $5.95 (`04`)
- 12-28 print > 4.92: **+$7.05**. <= 4.92: **-$5.95**. Break-even probability 0.458.
- Ladder at 15:13: >4.92 0.70/0.80 (mid 0.75, size 7/9), 0.5 crossing 4.9287. Model says 0.896. >4.92 mid ranged 0.42 to 0.84 on 12-24 (n=30 frames).
- Retiring or flattening now sells at 0.70: realised about +$2.95 (fee 0.20; the engine's liquidation ignores depth, so this is optimistic).
- Frozen record (00:55): seated centre 4.9804 vs ladder 4.9172, midpoint 4.9488. That scores which **centre** is closer. The **position** wins iff print > 4.92, so a print in (4.92, 4.9488) wins the trade while the ladder is closer than the model.
- Adds: none at 15:13. It never adds to the held token. Per-market worst-case limit 0.5% x P4 capital (~$100k) = **$500**; its own order cap is $400, book budget left $745.
- **Live risk: >4.94 is 0.17/0.18, just under `px_lo` 0.20.** Model P is 0.72 and the gap 2.86c (window 2.5-5.0c). If the ask reaches 0.20 while the gap holds, it buys up to $400 of >4.94 YES, subject to displayed depth. That loss alone could fire the -$100 trigger.

## (e) Why pause rather than retire now or leave running
- Leaving it running: the next buy would rest on a model that over-forecast 3 of 3 prints, with a sigma that just halved on n=4, and a gate opening that depended on a thin, fresh D25 ladder.
- `pause` in `pods/P4/overrides.json` (PM/trader action; not done here) stops `on_tick`, so no new buys and also no "edge gone" exit. Settlement still runs. Worst case stays $5.95.
- Retiring now is also consistent with the kill rule. It gives up one free out-of-sample W point for a certain ~+$3. Either is defensible; the dollars are trivial.

## Limits
- n = 1 fill, 3 one-step errors, 0 settled weeklies, one falling regime. Nothing here is evidence of edge or of its absence.
- D24 is known only as (4.985, 4.990] from `settled.json`. The 3-decimal reading assumes AAA publishes 3 decimals.
- Pod capital in the $500 limit is recomputed from `data/` accounts, not read from the engine's gate.
