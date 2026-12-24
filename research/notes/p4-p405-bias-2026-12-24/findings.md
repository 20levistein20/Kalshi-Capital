# P4-05 (diesel pass-through M2): is the model-centre-above-ladder gap a margin bias? (desk request #1, 2026-12-24)

Paper only, read-only on data/, engine/, strategies/. Every number below is printed by a script in this folder
(`01_gap_frames`, `02_implied_margin`, `03_hindcast_and_counterfactual`, `04_lineage_probe`, `05_next_event_model_vs_ladder`, `06_admit_probe`; each has a `.txt`
output). The scripts drive the REAL bot code through the audit harness (`research/notes/p4-live-bot-audit-2026-12-23/common.py`) on the recorded frames in
`data/snaps`; the replay's print book equals the live one (D21 5.0225 / D22 5.0175 / D23 5.0025, obs 1.6595 / 1.656 / 1.6333) and my decomposition equals
`bot.centre()` on all 116 frames (asserted). No claim of edge is made anywhere here.

## Verdict (one line)
**Retire P4-05. No mutant is supportable.** The gap is real and one-signed, but it is **not** the margin prior: the prior moves the centre by 0.37c of a 6.3c gap,
and the margins the prints imply (1.63-1.72) cannot bring the bot inside `max_gap`; the only margin that does (about 1.5 or lower) is chosen by the gate, not by evidence.

## (a) Gap on every frame since seating
Seated 12-21 02:26Z; 138 frames to 12-24 00:55Z. The bot has a model centre only after its first print (12-21 14:05Z), so 22 frames have none; 116 frames have a centre and a W-28 ladder crossing.
`gap = model centre - W-28 ladder 0.5-crossing` (bot's own `centre()` with `min_err` 0, HYPOTHETICAL before 12-23 13:41Z when the live bot was also blocked by `min_err`).

| | frames | mean gap (c) | model centre | W-28 crossing | D-ladder crossing |
|---|---|---|---|---|---|
| 12-21 | 20 | +12.81 | 5.0245 | 4.8964 | 5.0086 |
| 12-22 | 47 | +11.31 | 5.0264 | 4.9133 | 5.0078 |
| 12-23 | 47 | +7.66 | 4.9999 | 4.9233 | 4.9912 |
| 12-24 (00:24, 00:55) | 2 | +6.33 | 4.9804 | 4.9171 | 4.9874 |

- **Above the W ladder on 116 of 116 frames.** Mean **+10.00c**, median 9.93, **min +5.43c (12-23 14:42)**, max +14.44c (12-21 20:44), sd 2.59.
- Trend over the sample **-3.33c/day** (OLS, frames overlap: descriptive). It is the model that came down (5.021 -> 4.980), not the ladder (4.9145 -> 4.9172). On the 23 frames since the bot satisfied `min_err` (12-23 13:41Z) the gap was 5.43..6.34c (mean 5.96), flat, never inside the 5.0c `max_gap`.
- Where the gap comes from (83 frames that have a D crossing): centre minus D crossing **+0.78c** (the bot's drift is about flat) vs D crossing minus W crossing **8.79c** (the W-28 ladder prices 8.8c below the daily anchor, now about 7.0c over 4 days = 1.7c/day). The gap is about 92% "ladder prices a continued fall, model does not". On the 33 frames with no D crossing (the 8h/day D-listing gap) the walk starts at the last print and the gap is larger (11.1c vs 9.6c).
- With the hindcast-correction term the bot has applied -1.75c since 12-22 (it is the bot's own 0.5 x mean one-step error x 3 days).

## (b) Is it a persistent upward bias from the margin prior? No (the margin cannot be the main cause)
- The learned margin = (n x median(obs) + 3.0 x 1.70) / (n + 3.0). **n = 3 settled prints** (D21, D22, D23), so the prior has 50% weight (75% on the first frames, 60% at n = 2). Learned margin 1.678 vs median obs 1.656: the prior adds **2.2c** to the margin.
- Sensitivity: **d(centre)/d(margin_prior) = 0.084** (the walk closes only 15-28% of the gap to target+margin in 4 days at k 0.04/0.08, the prior has 50% weight in the margin, and the hindcast-correction term offsets part of it). Re-fitting 1.70 -> 1.656 (median of the three actual obs) moves the last-frame centre **-0.37c**: gap 6.32 -> 5.95c; mean over frames 10.00 -> 9.15c; **0 of 23 live-tradable frames** inside 5c. With the latest obs 1.633: 5.70c, 4 of 23 frames inside 5c.
- The margin that would zero the gap on each frame (bisection on the bot's own centre): **0.94-1.24, mean 1.09**, i.e. 50-65c below any margin ever observed. At the last frame it is 1.021.
- What margin do the prints imply? Using the bot's own `target()`:
  - on the bot's own bars (EMA starts 12-19 23:30, the only wholesale history the live bot has): 1.6595, 1.656, 1.6333 (D21-D23);
  - with the hourly candles stitched back to 12-10 (`02_implied_margin.txt`, 12 prints): 1.963 (12-12) falling to **1.677 (12-23)**, same three prints 1.720 / 1.707 / 1.677; 12-12..12-20 median 1.924. EMA warm-up changes the 12-23 value by -4.3c (bot series) to +1.9c (start 12-14); e0 +-10c a week earlier moves it +-0.4c. Over SPOT instead of the EMA: 1.86 (12-17) -> 1.60 (12-23).
  - So the margin is **not stationary**: it fell about 28c in 11 days (-2.6c/day; sd of the 12 values 0.106). Retail is still converging down to wholesale. A pre-seating "re-fit" (prints 12-12..12-20, public at seating) would have given about 1.92, i.e. HIGHER than the 1.70 prior and a larger gap. `research/notes/p4-passthrough-calibration-2026-12-21.md` puts the long-run diesel margin vs the perp at about 1.43 (EIA 2019-26, perp basis assumed -0.04..0.00): an independent number, but a long-run level that the prints are still 20c above.
- Counterfactual centre with a different prior, same 116 frames (gap in c: mean / min / last frame / frames inside 5c): 1.70 seated: 10.00 / 5.43 / 6.32 / 0; 1.656: 9.15 / 5.06 / 5.95 / 0; 1.633: 8.76 / 4.80 / 5.70 / 4; 1.60: 8.30 / 4.58 / 5.50 / 12; 1.50: 7.19 / 4.13 / 5.05 / 19; **1.43: 6.42 / 3.81 / 4.73 / 24 (23 of 23 live-tradable frames)**; 1.30: 4.99 / 3.22 / 4.14 / 49; 1.00: 1.70 / -1.54 / 2.78 / 116.
- Reading: the bias in the sense "model above ladder" is persistent and one-signed, but its cause is the pass-through speed (the model's slow k_down 0.04 against a ladder that extrapolates the 1-2c/day fall), not the margin prior. A margin value under about 1.5 only helps because it drags the centre toward the gate.

## (c) Scoring on settled prints (n stated)
- **The bot's own one-step hindcast (its model_errors on its live book): n = 2** (D22, D23; D21 has no earlier print in the bot's book so the bot cannot hindcast it). Errors (actual - forecast): D22 **-0.65c**, D23 **-1.68c**; mean -1.16c, RMSE 1.27c. Both over-forecast, in the direction of the gap.
- Same model on the candle-stitched wholesale (point-in-time margin: prior 1.70 w3 plus obs of earlier prints; warm-up and in-sample caveats): **D21 -4.36c, D22 -1.67c, D23 -2.69c (n = 3)**, mean -2.91c vs persistence -1.83c. Over 12-13..12-23 (**n = 11**): model mean -2.81c, MAE 2.84c, 10 of 11 over-forecast; persistence mean -2.73c, MAE 2.73c; last-change momentum mean +0.10c, MAE 2.50c (n = 10). The model adds nothing over persistence and sits on the same side. All of it is one regime: the diesel print never rose in the 50 day-to-day changes 11-01..12-21 (0 up-days, one flat day), so any rule with a persistent fall wins mechanically and the k_up side is untestable.
- Fixed-margin descriptive table (`03...txt` B4, NOT a fit): at margin 1.43 the bot-series errors are +0.42 / -0.60c (mean -0.09c, n = 2) and the stitched n = 11 mean -1.00c (vs -2.08c at 1.70). The hindcast prefers lower margins because retail is still converging; that is 2 and 11 points of one falling regime, and it is the same fact as the falling implied margin.
- The recorded daily ladder, scored the same way: 0.5-crossing at the last frame before close vs print: D21 +0.03c (4 min before close), D22 +0.02c (2 min), D23 -0.36c (28 min). The daily ladder is the sharpest instrument in the room; the bot's centre starts from it and then adds a drift the ladder rejects.
- NOT scorable: the W-28 print (12-28), which is the only thing P4-05 would trade; no weekly event has closed since seating after the bot had a print. A later daily event is never listed together with the nearest one (0 of 116 frames have two D events open), so model-vs-ladder cannot be scored on a second D event (`05`).

## (d) Recommendation: RETIRE P4-05 (any time up to its idle retirement 2026-12-26 02:26Z; the idle clock will do it if nobody does)
Why not a mutant:
1. **margin_prior re-fit to what the data supports (1.63-1.66) is a no-op**: the bot stays blocked on 23 of 23 live frames.
2. **margin_prior about 1.43 unblocks it, but the evidence does not pick the value**: it would put the bot long YES on the W-28 ladder against a crossing that has been within 0.4c on every daily close, on two settled hindcast points of one falling regime; the margin has moved 1.96 -> 1.68 in 11 days, so no "exact value" exists to be fitted; and a value chosen so that the gap lands at 3.8-4.7c is gate-fitting.
3. **`max_gap` into BANDS** hands the trader the same lever for the same reason (it is the guard that is correctly firing). Not recommended.
4. **Lineage** (reading `scripts/new_bot.py`, `scripts/admit.py`, `fund/compliance.duplicates`, `ops/requests/P4-gate-mutant-lineage.md`): P4-05 -> parent P4-04 (m1) -> P4-02 (original). `admit.py --parent` exempts exactly ONE file; a file mutant of m2 is 0.967 similar to m1 and 0.889 to the original (probe `04`, threshold 0.9), so with `--parent m2` the gate answers REWORK on m1 (open Engineering request, same family as P8). `new_bot.py --parent` takes the bot id and writes it to the roster; it blacklists a graveyard hash unless `--parent` is given. A `--params '{"margin_prior": x}'` seat of the SAME file keeps the hash and the existing SHIP report (no duplicate check), but it is a new Rookie (7 days at half allocation) that would need the same idle clock again, and everything above still applies. `admit.py` cannot be run on a temp copy outside the repo: `load()` needs the path under the repo root (REWORK "import failed: ValueError", `06_admit_probe.txt`; a non-quick run would also write `research/gate/<stem>.json`). So no admit verdict exists for a mutant, and I did not write `*_m1.py.txt`.
5. Retiring costs nothing: 0 fills, 0 rejects, 0 P&L, a $5,000 Rookie allocation that cannot trade. Waiting to 12-26 only buys D24 and D25 prints (two more one-step points), not the W-28 print.

**Pre-declared kill rule (written before D24 prints, 12-24 about 14:00Z).** The retire recommendation is WRONG, and P4-05 should be kept untouched, iff BOTH hold on the frames before 2026-12-26 02:26Z: (i) the bot's own one-step errors on the D24 and D25 prints (re-run `03...py` section B1) are both >= -0.5c, i.e. the over-forecast stops (so n = 4 errors, mean >= -0.7c); AND (ii) the unmodified bot is inside `max_gap` on a live frame with `n_errs >= 2`. If a PM instead keeps or mutates it against this advice, kill it at the first of: a settled W/D print on which its position lost, or a one-step error <= -2.0c on any print, or net P&L below -$100 (2% of its $5,000), or no settled trade by 12-31.

**Frozen, free out-of-sample record for the W-28 print (12-28):** at the last recorded frame (12-24 00:55Z) the seated model centre is **4.9804**, the 1.43-prior centre 4.9645, the W-28 ladder crossing **4.9172**, the D-24 anchor 4.9874. The seated model is closer than the ladder iff the 12-28 print is above the midpoint **4.9488**. That is one weekly observation, not evidence, and it does not change the recommendation; the desk's other pre-registered diesel marks (<= 4.90 supports persistence, > 4.95 falsifies; `pods/P4/NOTES.md` 12-22) stand.

## Limits
- Pre-12-23 13:41Z the gaps use `min_err` 0 (the live bot had no centre); the correction term is absent on frames with no hindcast error.
- Bars: the live bot's wholesale history starts 12-19 23:30Z, so its EMA target is biased by warm-up (the stitched series gives margins 4-6c higher for the same prints); both are shown, and the margin values are not comparable across the two series.
- n is 2 (bot's own hindcast), 3 (D21-D23) or 11 (stitched, in-sample structural parameters tau 6, k 0.08/0.04 not re-fit by me); the effective sample for weekly pass-through is 0 settled weeklies.
- `ladder_centre` uses rung mids (both sides quoted); `ctx.settled` for each frame is taken from settled.json by first-seen time, so no print is used before it was visible.
