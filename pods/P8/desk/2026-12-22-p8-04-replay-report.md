# P8-04 (perp-anchored ladder maker m1): bot fair vs the ladder's own leave-one-out fit

Read-only audit, 2026-12-22 ~02:30Z. Nothing in the repo was written (git status clean; every script runs as `python3 -I`, bytecode off); outputs are only in this folder. All numbers are printed by the scripts here; `n` = what is counted, `src` = the ledger file.

## 0. What was run, and the checks that it is the real bot

- **Frames (src `data/snaps/<day>/<HHMM>.json.gz`)**: the requested window is **13 frames**, 12-21 19:43, 20:14, 20:44, 21:16, 21:47, 22:17, 22:49, 23:20, 23:50 and 12-22 00:21, 00:52, 01:23, 01:54 (there is no frame at 19:30; the first one at or after is 19:43; newest = 12-22 01:54). Task 3 additionally uses all 51 frames from 12-21 00:01 (47 on 12-21, 4 on 12-22).
- **Bot code is the real module, not a reimplementation.** `strategies/p8_flow/p8_perp_ladder_maker_m1.py` is imported unmodified with the engine's own `Context`, `build_view`, `PerpHistory`, `prob_above`, `strike_prob`, fee code and `config/fund.json`; the perp history (tape, 30-min bars, hourly candles) is cut to what existed at each frame's timestamp (no look-ahead; the current bar slot gets that frame's perp mid, as the engine does). Params = class defaults (the roster entry carries no override; `pods/P8/overrides.json` only pauses). Each frame is run from a fresh account: zero inventory, empty memory, no print flow.
- **Vol reproduction (`repro_vol.py`)**: real `fair_inputs` on the 12-21 20:14Z frame (the nearest frame to the desk's 20:18Z read) gives **gold vol 0.1804, WTI 0.3630**, S = 3613.70 / 81.57: matches the desk book's 0.180 / 0.363 (n = 1 frame; also 19:43: 0.1803 / 0.3633; 20:44: 0.1804 / 0.3629). This holds under my assumption that the engine's daily candle cache at that time ended at the 00:00Z label of the day (the ledger only holds today's cache, ts 12-22 00:21Z). With candles up to the frame ts instead I get 0.182 / 0.361, so the third decimal depends on that assumption.
- **Ladder fit**: copied from `research/notes/maker_replay_2026_12_21.py`: anchors = two-sided 'greater' rungs with mid 3-97c and spread <= 5c, at least 6 needed; least squares on P(S>K) over (c, sigma); leave-one-out refit per anchor; rungs that are not anchors are scored against the full fit (they are not in it). "End" = lowest/highest anchor strike, "interior" = the rest. LOO rms of a frame = rms of (LOO - mid) over its anchors.
- **Reproduction of the desk book's Dec-22-ladder numbers (`desk_repro.py`, 12-21 19:43/20:14/20:44, second close)**: fitted sigma gold 0.230-0.232 (desk 0.226-0.232), WTI 0.283-0.289 (desk 0.283); LOO rms 0.84-1.18c (desk 1.0-1.2), LOO max 1.5-2.7c (desk 1.9-2.6): reproduced. **Not reproduced:** "3.2-5.2c on 11 of 13 gold wing rungs": in those frames the Dec 22 gold ladder had only 8 two-sided rungs; |bot - LOO| on its wings (mid < 0.2 or > 0.8) was 1.3-6.4c, >= 3c on 5 of 8. The desk's simulated 21:15Z quote "gold NO 422 @ 0.71 on T3640" cannot be replayed (that frame did not exist then); the actual 21:16Z frame gives NO T3640 @ 0.65, 461 lots, booked +7.47c, +2.89c against the LOO fair (table B).
- **Funnel check against the desk book**: the real bot on frames 12-21 00:01..20:14 (n = 40 frames) posts **35** times, the desk's "35 posts in 40 frames of today in a mirror run" (src `posts.csv`, `show3.py`).
- **Independent cross-checks**: my own gate/funnel code and the real `on_tick` agree on the post count in all 102 frame-series (`funnel_v0.py`), and the independent repair funnel agrees with the real-bot runs of the repaired variants in all 51 frames (`repair_funnel.py`, 0 mismatches).
- **Fees**: maker fee is 0 on both series (every KXGOLDD/KXWTI market carries `fee = ['k', 1.0, 0]`, src `data/snaps/2026-12-22/0154.json.gz`, n = 44 markets), so "ex-fee" equals "with fee".

## Answers in brief

1. **Bot vs ladder (13 frames, 26 frame-series).** An LOO fit exists in 18 of 26 (gold 10 of 13, WTI 8 of 13); in the other 8 the nearest ladder is a Dec 21 ladder 1.2-3.8 h from close with 0 anchors (WTI 21:16 and 22:17: 2 and 1 rungs), so no ladder fit is possible and none is reported. Gold: bot vol 0.180-0.183 against fitted sigma 0.230-0.250; mean |bot - LOO| 3.4-4.8c per frame (average 4.0c), max 6.0-9.2c. WTI: bot vol 0.361-0.367 against 0.288-0.319 (bot too HIGH, gold too LOW); mean 2.0-3.5c (average 2.8c), max 3.0-6.5c. Mean |LOO - mid| is 0.75-2.0c (gold) and 0.84-1.32c (WTI) per frame; by position, window n in brackets: gold end 1.32c (20) vs interior 1.11c (120); WTI end 1.42c (16) vs interior 0.87c (58); over all 51 frames WTI end rungs reach 6.3c, interior 5.5c. Counting rung-sides whose bot quote price is postable (137 in the 18 fits): booked edge exceeds 2x the frame's LOO rms on **134**, edge against the LOO fair is still >= 2c on **35**.
2. **Posts.** The real gates give **9 posts in 7 of 13 frames** (table B). Booked edge 7.13-8.19c (mean 7.57c); of that the bot-minus-LOO disagreement is 4.66c (62%), the rest (LOO edge, mean 2.91c, >= 2c on 7 of 9) is the quote sitting 1-2 ticks under the bid (mean 2.11c under the side mid) plus the LOO-minus-mid error. So it is **not** "pure disagreement" in the window, but the model-driven part of the edge is 100% disagreement: whatever a model-free bid 1-2 ticks under the bid would also show against the LOO fair is the remainder. Over all 47 frames of 12-21: 40 posts, disagreement 7.18c of 8.56c booked (84%), LOO edge >= 2c on 14 of 35 with a fit and <= 0 on 8.
3. **Repair (sigma = ladder-fitted, S = c when |c - perp| small, require LOO edge >= 2c): ZERO posts**, in all 51 frames (0 of 47 on 12-21, 0 of 4 on 12-22, 0 of 13 in the window), at every centre tolerance tried (0.10%, 0.25%, 0.50%, none). The closest rung-side was 1 tick (1c) short of a valid price (median 6c short, n = 688 rung-sides). The two weaker variants: sigma_fit with S = perp 4 posts (3 with LOO edge >= 2c), all WTI on 12-21; fair = per-rung LOO 1 post.
4. **Eligibility**: table in section 4.

## 1-3. Tables (generated by make_tables.py)

### A. Per frame and ladder (bot ladder = nearest close with > 45 min left; c = cents)
| frame (UTC) | series | ladder close, h left | two-sided / anchors | bot vol (S) | fitted sigma (c) | mean / max abs(bot-LOO) c | mean abs(LOO-mid) c: all / end / interior (n end, n int) | rung-sides postable: booked > 2xLOO-rms / LOO edge >= 2c |
|---|---|---|---|---|---|---|---|---|
| 12-21 19:43 | KXGOLDD | 22:00, 2.3 | 7 / 0 | 0.180 (3616.90) | no fit (< 6 anchors) | – | – | – |
| 12-21 19:43 | KXWTI | 23:30, 3.8 | 4 / 0 | 0.363 (81.48) | no fit (< 6 anchors) | – | – | – |
| 12-21 20:14 | KXGOLDD | 22:00, 1.8 | 5 / 0 | 0.180 (3613.70) | no fit (< 6 anchors) | – | – | – |
| 12-21 20:14 | KXWTI | 23:30, 3.3 | 3 / 0 | 0.363 (81.57) | no fit (< 6 anchors) | – | – | – |
| 12-21 20:44 | KXGOLDD | 22:00, 1.2 | 5 / 0 | 0.180 (3617.80) | no fit (< 6 anchors) | – | – | – |
| 12-21 20:44 | KXWTI | 23:30, 2.8 | 2 / 0 | 0.363 (81.67) | no fit (< 6 anchors) | – | – | – |
| 12-21 21:16 | KXGOLDD | 22:00, 24.7 | 9 / 9 | 0.180 (3619.40) | 0.231 (3619.51) | 3.75 / 5.99 | 0.76 / 1.22 / 0.63 (2, 7) | 9: 9 / 1 |
| 12-21 21:16 | KXWTI | 23:30, 2.2 | 2 / 0 | 0.363 (81.76) | no fit (< 6 anchors) | – | – | – |
| 12-21 21:47 | KXGOLDD | 22:00, 24.2 | 9 / 9 | 0.180 (3618.00) | 0.232 (3616.69) | 3.85 / 6.78 | 0.75 / 1.15 / 0.63 (2, 7) | 8: 8 / 2 |
| 12-21 21:47 | KXWTI | 23:30, 25.7 | 11 / 8 | 0.363 (81.86) | 0.289 (81.82) | 3.10 / 6.29 | 0.84 / 1.05 / 0.47 (2, 6) | 7: 7 / 4 |
| 12-21 22:17 | KXGOLDD | 22:00, 23.7 | 11 / 11 | 0.180 (3621.40) | 0.235 (3621.09) | 3.48 / 6.36 | 0.90 / 1.56 / 0.75 (2, 9) | 8: 8 / 0 |
| 12-21 22:17 | KXWTI | 23:30, 1.2 | 1 / 0 | – (–) | no fit (< 6 anchors) | – | – | – |
| 12-21 22:49 | KXGOLDD | 22:00, 23.2 | 14 / 14 | 0.180 (3622.80) | 0.230 (3623.55) | 3.43 / 6.61 | 1.28 / 1.41 / 1.26 (2, 12) | 8: 8 / 2 |
| 12-21 22:49 | KXWTI | 23:30, 24.7 | 10 / 9 | – (–) | 0.290 (81.83) | perp closed: bot has no fair | 1.06 / 1.53 / 0.95 (2, 7) | 0: 0 / 0 |
| 12-21 23:20 | KXGOLDD | 22:00, 22.7 | 15 / 15 | 0.181 (3627.70) | 0.238 (3627.03) | 4.00 / 7.52 | 2.00 / 1.92 / 2.02 (2, 13) | 11: 8 / 3 |
| 12-21 23:20 | KXWTI | 23:30, 24.2 | 11 / 9 | 0.367 (81.74) | 0.288 (81.78) | 3.47 / 6.45 | 1.32 / 2.09 / 1.04 (2, 7) | 5: 5 / 2 |
| 12-21 23:50 | KXGOLDD | 22:00, 22.2 | 17 / 17 | 0.181 (3627.30) | 0.232 (3626.43) | 3.87 / 6.85 | 1.27 / 1.30 / 1.26 (2, 15) | 12: 12 / 4 |
| 12-21 23:50 | KXWTI | 23:30, 23.7 | 10 / 9 | 0.367 (81.81) | 0.300 (81.84) | 3.32 / 5.60 | 1.03 / 1.18 / 1.01 (2, 7) | 4: 4 / 1 |
| 12-22 00:21 | KXGOLDD | 22:00, 21.6 | 17 / 17 | 0.181 (3622.20) | 0.236 (3623.37) | 4.06 / 7.23 | 0.99 / 1.52 / 0.92 (2, 15) | 12: 12 / 0 |
| 12-22 00:21 | KXWTI | 23:30, 23.1 | 11 / 9 | 0.367 (81.79) | 0.308 (81.79) | 2.64 / 4.48 | 1.00 / 0.97 / 1.00 (2, 7) | 5: 5 / 4 |
| 12-22 00:52 | KXGOLDD | 22:00, 21.1 | 17 / 16 | 0.182 (3614.90) | 0.249 (3615.66) | 4.82 / 8.18 | 1.00 / 0.99 / 1.02 (2, 14) | 13: 13 / 2 |
| 12-22 00:52 | KXWTI | 23:30, 22.6 | 11 / 10 | 0.362 (81.75) | 0.309 (81.79) | 2.51 / 4.51 | 1.00 / 1.40 / 0.84 (2, 8) | 4: 4 / 3 |
| 12-22 01:23 | KXGOLDD | 22:00, 20.6 | 17 / 15 | 0.183 (3608.30) | 0.246 (3609.70) | 4.53 / 8.23 | 1.08 / 1.36 / 1.08 (2, 13) | 13: 13 / 2 |
| 12-22 01:23 | KXWTI | 23:30, 22.1 | 10 / 10 | 0.361 (81.70) | 0.319 (81.69) | 2.02 / 3.01 | 0.89 / 1.63 / 0.70 (2, 8) | 1: 1 / 1 |
| 12-22 01:54 | KXGOLDD | 22:00, 20.1 | 18 / 17 | 0.183 (3614.20) | 0.250 (3616.46) | 4.60 / 9.19 | 0.92 / 0.77 / 0.98 (2, 15) | 14: 14 / 2 |
| 12-22 01:54 | KXWTI | 23:30, 21.6 | 12 / 10 | 0.362 (81.29) | 0.316 (81.38) | 2.33 / 5.16 | 1.03 / 1.53 / 0.87 (2, 8) | 3: 3 / 2 |

### A2. Aggregates over the 13 frames (fit available only)
- KXGOLDD: fit available in 10 of 13 frames; bot vol 0.180-0.183 vs fitted sigma 0.230-0.250 (n=10 frames with bot fair); mean abs(bot-LOO) per frame 3.43-4.82c (mean of means 4.04c), max per frame 5.99-9.19c; mean abs(LOO-mid) per frame 0.75-2.00c; frame LOO rms 0.86-2.39c; postable rung-sides 108: booked > 2xLOO-rms 105, LOO edge >= 2c 18
- KXWTI: fit available in 8 of 13 frames; bot vol 0.361-0.367 vs fitted sigma 0.288-0.319 (n=7 frames with bot fair); mean abs(bot-LOO) per frame 2.02-3.47c (mean of means 2.77c), max per frame 3.01-6.45c; mean abs(LOO-mid) per frame 0.84-1.32c; frame LOO rms 0.70-1.49c; postable rung-sides 29: booked > 2xLOO-rms 29, LOO edge >= 2c 17

### A3. LOO error |LOO - mid| by rung position (rungs in the 13-frame window, bot ladders; n = rung-frames)
- KXGOLDD end: n=20 mean 1.32c, median 1.35c, max 3.35c
- KXGOLDD interior: n=120 mean 1.11c, median 0.93c, max 4.45c
- KXGOLDD nonanchor: n=4 mean 0.67c, median 0.57c, max 1.43c
- KXWTI end: n=16 mean 1.42c, median 1.44c, max 2.65c
- KXWTI interior: n=58 mean 0.87c, median 0.77c, max 2.42c
- KXWTI nonanchor: n=12 mean 1.26c, median 1.44c, max 2.09c
- all 51 frames (12-21 00:01 .. 12-22 01:54):
  - KXGOLDD end: n=94 mean 1.43c, median 1.40c, max 3.35c
  - KXGOLDD interior: n=583 mean 0.95c, median 0.86c, max 4.94c
  - KXGOLDD nonanchor: n=95 mean 1.25c, median 1.34c, max 1.88c
  - KXWTI end: n=84 mean 1.73c, median 1.58c, max 6.34c
  - KXWTI interior: n=326 mean 1.20c, median 1.02c, max 5.47c
  - KXWTI nonanchor: n=49 mean 1.21c, median 1.15c, max 2.29c

### B. Real on_tick posts (V0), frames from 12-21 19:30Z (fresh account, no flow history, no inventory)
| frame | rung | side | limit | side bid / ask | side mid | bot side-fair | LOO side-fair | booked edge c | disagreement (bot-LOO) c | edge vs LOO c | limit below mid c | below bid ticks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-21 21:16 | KXGOLDD-26DEC2217-T3640 | N | 0.65 | 0.66/0.7 | 0.680 | 0.7247 | 0.6789 | 7.47 | 4.58 | 2.89 | 3.0 | 1 |
| 12-21 21:47 | KXWTI-26DEC2218-T82.49 | Y | 0.27 | 0.29/0.3 | 0.295 | 0.3446 | 0.2994 | 7.46 | 4.52 | 2.94 | 2.5 | 2 |
| 12-21 23:20 | KXGOLDD-26DEC2217-T3610 | Y | 0.63 | 0.65/0.66 | 0.655 | 0.7013 | 0.6475 | 7.13 | 5.37 | 1.75 | 2.5 | 2 |
| 12-21 23:20 | KXWTI-26DEC2218-T80.99 | N | 0.24 | 0.25/0.26 | 0.255 | 0.3198 | 0.2673 | 7.98 | 5.25 | 2.73 | 1.5 | 1 |
| 12-21 23:50 | KXWTI-26DEC2218-T80.99 | N | 0.23 | 0.24/0.25 | 0.245 | 0.302 | 0.2563 | 7.2 | 4.57 | 2.63 | 1.5 | 1 |
| 12-22 00:21 | KXWTI-26DEC2218-T80.99 | N | 0.23 | 0.25/0.26 | 0.255 | 0.3043 | 0.2762 | 7.43 | 2.82 | 4.62 | 2.5 | 2 |
| 12-22 00:52 | KXWTI-26DEC2218-T80.99 | N | 0.23 | 0.25/0.26 | 0.255 | 0.3089 | 0.274 | 7.89 | 3.49 | 4.4 | 2.5 | 2 |
| 12-22 01:54 | KXGOLDD-26DEC2217-T3630 | N | 0.61 | 0.62/0.63 | 0.625 | 0.6919 | 0.6246 | 8.19 | 6.72 | 1.46 | 1.5 | 1 |
| 12-22 01:54 | KXWTI-26DEC2218-T80.49 | N | 0.22 | 0.23/0.24 | 0.235 | 0.294 | 0.2479 | 7.4 | 4.61 | 2.79 | 1.5 | 1 |
- n=9 posts in 7 of 13 frames: booked edge mean 7.57c (range 7.13-8.19); bot-minus-LOO disagreement mean 4.66c (62% of booked); LOO edge mean 2.91c, >= 2c on 7 of 9; below 2c: [1.75, 1.46]

### B2. Same count for all 51 frames, 12-21 (47 frames) and 12-22 (4 frames)
- 12-21 (47 frames): posts 40 (5 on ladders with no LOO fit, excluded below); booked mean 8.56c; bot-LOO disagreement mean 7.18c; LOO edge mean 1.38c; LOO edge >= 2c on 14; LOO edge <= 0 on 8; < 1c on 14
- 12-22 (4 frames): posts 4 (0 on ladders with no LOO fit, excluded below); booked mean 7.73c; bot-LOO disagreement mean 4.41c; LOO edge mean 3.32c; LOO edge >= 2c on 3; LOO edge <= 0 on 0; < 1c on 0
- 13-frame window: posts 9 (0 on ladders with no LOO fit, excluded below); booked mean 7.57c; bot-LOO disagreement mean 4.66c; LOO edge mean 2.91c; LOO edge >= 2c on 7; LOO edge <= 0 on 0; < 1c on 0

### B3. Funnel of the real bot per frame (why 0 posts), 13 frames
| frame | series | ladder | h left | perp open | two-sided rungs | fair in [0.12,0.88] | pass max_gap 0.12 | candidates (<= 4) | posts | reason if 0 |
|---|---|---|---|---|---|---|---|---|---|---|
| 12-21 19:43 | KXGOLDD | 12-21 22:00 | 2.28 | 1 | 7 | 3 | 3 | 3 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-21 19:43 | KXWTI | 12-21 23:30 | 3.78 | 1 | 4 | 3 | 0 | 0 | 0 | all in-range rungs fail max_gap 0.12 vs mid |
| 12-21 20:14 | KXGOLDD | 12-21 22:00 | 1.76 | 1 | 5 | 2 | 2 | 2 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-21 20:14 | KXWTI | 12-21 23:30 | 3.26 | 1 | 3 | 3 | 0 | 0 | 0 | all in-range rungs fail max_gap 0.12 vs mid |
| 12-21 20:44 | KXGOLDD | 12-21 22:00 | 1.25 | 1 | 5 | 1 | 1 | 1 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-21 20:44 | KXWTI | 12-21 23:30 | 2.75 | 1 | 2 | 2 | 0 | 0 | 0 | all in-range rungs fail max_gap 0.12 vs mid |
| 12-21 21:16 | KXGOLDD | 12-22 22:00 | 24.73 | 1 | 9 | 1 | 1 | 1 | 1 |  |
| 12-21 21:16 | KXWTI | 12-21 23:30 | 2.23 | 1 | 2 | 2 | 0 | 0 | 0 | all in-range rungs fail max_gap 0.12 vs mid |
| 12-21 21:47 | KXGOLDD | 12-22 22:00 | 24.21 | 1 | 9 | 1 | 1 | 1 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-21 21:47 | KXWTI | 12-22 23:30 | 25.71 | 1 | 11 | 7 | 7 | 4 | 1 |  |
| 12-21 22:17 | KXGOLDD | 12-22 22:00 | 23.7 | 1 | 11 | 3 | 3 | 3 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-21 22:17 | KXWTI | 12-21 23:30 | 1.2 | 0 | 1 |  |  | 0 | 0 | perp closed (fair_inputs None): bot cancels and posts nothing |
| 12-21 22:49 | KXGOLDD | 12-22 22:00 | 23.18 | 1 | 14 | 6 | 6 | 4 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-21 22:49 | KXWTI | 12-22 23:30 | 24.68 | 0 | 10 |  |  | 0 | 0 | perp closed (fair_inputs None): bot cancels and posts nothing |
| 12-21 23:20 | KXGOLDD | 12-22 22:00 | 22.67 | 1 | 15 | 7 | 7 | 4 | 1 |  |
| 12-21 23:20 | KXWTI | 12-22 23:30 | 24.17 | 1 | 11 | 7 | 7 | 4 | 1 |  |
| 12-21 23:50 | KXGOLDD | 12-22 22:00 | 22.16 | 1 | 17 | 8 | 8 | 4 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-21 23:50 | KXWTI | 12-22 23:30 | 23.66 | 1 | 10 | 7 | 7 | 4 | 1 |  |
| 12-22 00:21 | KXGOLDD | 12-22 22:00 | 21.65 | 1 | 17 | 8 | 8 | 4 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-22 00:21 | KXWTI | 12-22 23:30 | 23.15 | 1 | 11 | 7 | 7 | 4 | 1 |  |
| 12-22 00:52 | KXGOLDD | 12-22 22:00 | 21.12 | 1 | 17 | 8 | 8 | 4 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-22 00:52 | KXWTI | 12-22 23:30 | 22.62 | 1 | 11 | 7 | 7 | 4 | 1 |  |
| 12-22 01:23 | KXGOLDD | 12-22 22:00 | 20.61 | 1 | 17 | 7 | 7 | 4 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-22 01:23 | KXWTI | 12-22 23:30 | 22.11 | 1 | 10 | 7 | 7 | 4 | 0 | bid >2 ticks above the bot quote on every candidate side |
| 12-22 01:54 | KXGOLDD | 12-22 22:00 | 20.1 | 1 | 18 | 8 | 8 | 4 | 1 |  |
| 12-22 01:54 | KXWTI | 12-22 23:30 | 21.6 | 1 | 12 | 7 | 7 | 4 | 1 |  |

### C. Candidate repairs: posts per frame (posts / of which edge vs LOO >= 2c)
| variant | 12-21 all 47 frames | 12-22 4 frames | 13-frame window (12-21 19:30..12-22 01:54) |
|---|---|---|---|
| V0 real bot | 40 / 14 | 4 / 3 | 9 / 7 |
| V1 sigma_fit, S=perp | 4 / 3 | 0 / 0 | 0 / 0 |
| V2 sigma_fit, S=c always | 0 / 0 | 0 / 0 | 0 / 0 |
| V2 sigma_fit, S=c if |c-S|<=0.10% else skip | 0 / 0 | 0 / 0 | 0 / 0 |
| V2 sigma_fit, S=c if |c-S|<=0.25% else skip | 0 / 0 | 0 / 0 | 0 / 0 |
| V2 sigma_fit, S=c if |c-S|<=0.50% else skip | 0 / 0 | 0 / 0 | 0 / 0 |
| V3 fair = per-rung LOO fit (c,sigma) | 1 / 1 | 0 / 0 | 0 / 0 |

Per-frame posts (V0 | V1 | V2 any tau | V3) in the 13-frame window: 21 19:43: 0|0|0|0; 21 20:14: 0|0|0|0; 21 20:44: 0|0|0|0; 21 21:16: 1|0|0|0; 21 21:47: 1|0|0|0; 21 22:17: 0|0|0|0; 21 22:49: 0|0|0|0; 21 23:20: 2|0|0|0; 21 23:50: 1|0|0|0; 22 00:21: 1|0|0|0; 22 00:52: 1|0|0|0; 22 01:23: 0|0|0|0; 22 01:54: 2|0|0|0

### C2. Survivors of the weaker repairs (survivors.py)

```
V3 12-21 00:32 KXWTI-26DEC2118-T80.49 N lim 0.25 booked 7.8c loo-edge 7.8c | bot vol 0.365 fit sig 0.332 | S 81.23 c 81.17 (c-S=-0.06, -0.079%) | frame LOO rms 2.67c max-anchor-err n/a | rung LOO err -5.26c (2.0x rms) pos interior n_anchor 12 h2c 22.97
V1 12-21 06:57 KXWTI-26DEC2118-T80.99 N lim 0.51 booked 9.2c loo-edge 5.8c | bot vol 0.361 fit sig 0.364 | S 80.67 c 80.81 (c-S=0.14, 0.177%) | frame LOO rms 1.93c max-anchor-err n/a | rung LOO err -4.28c (2.2x rms) pos interior n_anchor 11 h2c 16.55
V1 12-21 08:59 KXWTI-26DEC2118-T79.99 N lim 0.32 booked 9.3c loo-edge 4.2c | bot vol 0.361 fit sig 0.353 | S 80.25 c 80.44 (c-S=0.19, 0.234%) | frame LOO rms 1.78c max-anchor-err n/a | rung LOO err -3.67c (2.1x rms) pos interior n_anchor 11 h2c 14.51
V1 12-21 17:10 KXWTI-26DEC2118-T80.99 N lim 0.31 booked 12.1c loo-edge 3.6c | bot vol 0.363 fit sig 0.286 | S 81.10 c 81.26 (c-S=0.16, 0.195%) | frame LOO rms 1.25c max-anchor-err n/a | rung LOO err -2.07c (1.7x rms) pos interior n_anchor 6 h2c 6.32
V1 12-21 17:10 KXWTI-26DEC2118-T81.49 N lim 0.63 booked 10.5c loo-edge 1.2c | bot vol 0.363 fit sig 0.286 | S 81.10 c 81.26 (c-S=0.16, 0.195%) | frame LOO rms 1.25c max-anchor-err n/a | rung LOO err 0.79c (0.6x rms) pos interior n_anchor 6 h2c 6.32
```
Reading: the 4 V1 posts are WTI rungs where the perp S sits 0.14-0.19 below the fitted centre c (0.18-0.23%); the 3 that pass LOO edge >= 2c are 1.7-2.2x the frame's LOO rms away from their own LOO fair, i.e. at the 2x-error line LESSONS calls a bug, and the fourth fails the 2c filter. The single V3 post is a rung whose LOO fair is 5.3c from the market (2.0x that frame's rms of 2.67c). None is a clean edge, and none is gold.

## 4. Eligibility calendar, 2026-12-22 .. 12-26 (UTC; from the bot's gates, the hourly candle history and the listing times seen in the ledger)

Rules read from the code: a series is quoted only while its perp is `open` at the tick (else `fair_inputs` is None, `quotable` False and every resting order on the series is cancelled: verified with a stub order at 12-21 22:17 and 22:49, `pull_test.py`), the nearest two-sided close with more than 45 min left exists and is <= 30 h away, and the per-rung gates pass. Ticks are every ~30.7 min (12-21 frames at :16/:47, 12-22 at :21/:52, the phase drifts ~0.7 min per tick), so the edges below are windows, not tick times.

Measured inputs (n; src): WTI perp has **no candle for the 22:00-23:00Z hour on 17 of 17 Mon-Thu nights since 11-23 (incl. 12-21)** (`data/cache/perp_candles.json`, 12-21 22:17 and 22:49 frames show `open` = 0, 23:20 = 1), and none from Fri 22:00Z to Sun 23:00Z (4 of 4 weekends fully in the data). The gold perp has a candle for every hour of the week except the Thursday gap below, and its `open` flag stayed 1 all weekend (`data/meta/perp_bars.json`, n = 102 bars), with a flat stale ref until the Sunday 23:00Z reopen (so a "perp open" gate does not protect gold on weekends). WTI ladders were listed >= 46-72 h ahead (Wed 12-23 first two-sided at 12-22 01:23, 46.1 h before close; 2 two-sided rungs at 01:54); the gold Tue 12-22 ladder first appeared two-sided at 12-21 11:02Z, 35.0 h before its close (one observation; earlier ladders were already listed at the first 12-19 frame).

| day | gold (ladder close 22:00Z) | WTI (ladder close 23:30Z) |
|---|---|---|
| Tue 12-22 | 00:00-24:00. Tue ladder until 21:15 (stop_min 45), then the Wed ladder (24.75 h out, within the 30 h limit) if listed ~11:00Z as Tue's was | 00:00 to the last tick before 22:00 (about 21:47-21:52), then **no quoting 22:00-23:00** (perp closed; the next tick cancels); first tick after the reopen ~23:20 quotes the Wed 12-23 ladder (the Tue ladder is dropped when it has no two-sided rung, seen 12-21 21:47; the NYMEX settle is printed ~19:30Z so it is already decided) |
| Wed 12-23 | same as Tue | same as Tue |
| Thu 12-24 | 00:00-24:00 only if the Fri 12-25 ladder is listed (otherwise 00:00-21:15, Thu ladder only); **not in the ledger** | 00:00-22:00 and from the post-23:00 tick as above, **Christmas Eve hours unverified**: Thanksgiving Thu 11-26 the WTI perp had no candle 20:00-23:00Z, Fri 11-27 none from 20:00Z (gold unaffected) |
| Fri 12-25 | unknown: no Fri 12-25 ladder or Christmas schedule in the ledger. If a ladder exists, 00:00-21:15 at most; after 21:15 the next close (Mon 12-28 22:00) is 72 h out, > 30 h, so nothing | unknown; a normal Friday would be 00:00-22:00 then closed until Sun 23:00Z |
| Sat 12-26 | none expected: no Sat/Sun close ladder is in the ledger and the Mon ladder is > 30 h away until Sun 16:00Z | none (perp closed) |

Two more observations: (i) **Thursday 09:00-10:00Z has no hourly candle for gold or WTI on 4 of 4 Thursdays** (11-26 also 08:00); whether that is a weekly halt or a candle gap is not knowable from the ledger (no snapshot of a Thursday yet); if it is a halt, Thu 12-24 09:00-10:00 drops out. (ii) **Sunday-style reopen (outside the 5 days, Sun 12-27)**: gold would be quotable from 16:00Z (Mon 12-28 ladder, 30 h out) with `open` = 1 and a stale ref, and the default ttl of 4 ticks (about 2 h) lets a quote rest across 23:00Z. Measured gold first-hour move after the Sunday 23:00Z reopen: |ret| mean 0.63%, max 1.02% (n = 5 Sundays), i.e. an ATM rung moves about 21c mean / 34c max (sigma 0.232, 23.5 h) against a booked edge of ~7.6c; the open gap itself is ~0 (0.02%), the move comes in the following minutes (src `reopen_gaps.py`, `data/cache/perp_candles.json`). WTI daily 23:00Z reopen: open gap |mean| 0.31%, max 1.67% (n = 16 Mon-Thu nights), ATM rung 8c mean / 44c max; no WTI quote rests across it because the first closed tick cancels, but a quote placed at the ~21:47 tick is exposed for the 30 min from 22:00 to the 22:17 tick while its ladder still trades and the perp is dark. WTI Sunday reopen gap |mean| 0.08% (n = 4).

## 5. Findings that were not asked for

- **The bot does not pull a resting quote when its ladder enters the 45-min stop zone**, unless nothing at all is quotable. Test (`pull_test.py`, frame 12-21 21:16, real `on_tick`, stub resting bid on a Dec 21 gold rung): the stub is still resting after `on_tick` while the bot posts on the Dec 22 ladder. `stop_min` only stops new quotes, so a bid posted at the 20:44 tick (ttl 4 ticks) stays on the expiring ladder through the 22:00Z close. (WTI is different: perp-closed ticks cancel everything.) This is the desk-book request 2 gap, and it applies to the 22:00Z gold close as well as the reopen.
- **"Edge against the LOO fair >= 2c" is not a disagreement detector on the unrepaired bot**: 7 of the 9 window posts pass it, because a bid 1-2 ticks under the best bid in a 1-4c wide book is 1.5-3c under mid by construction. It becomes informative only after the fair is the ladder fit (task 3: then nothing passes).
- If-filled outcomes on the 13 of 44 posts (12-21 00:01 .. 12-22 01:54) that sit on rungs with a settlement in `data/meta/settled.json`: mean -7.7c per contract (n = 13 posts, but these are 2 independent outcomes, one gold and one WTI ladder, and no fill is simulated): an anecdote, not evidence (`settled_check.py`).

## 6. What I could not verify

- Fills: this is a post-and-edge audit; no fill, queue or adverse-selection simulation (print flow is not in `data/snaps`). Posts are upper bounds on activity: the flow/queue gate (`max_eta`) needs >= 3 print observations and a zero-memory run never trips it; inventory skew and the adverse-selection margin are 0 by construction (fresh account).
- The engine's candle-cache state at each past frame (approximated, see section 0): vol agrees with the desk to 3 decimals only under that assumption.
- LOO fits do not exist for the 8 frame-series on ladders with < 6 anchors (12-21 19:43-20:44 gold and WTI, 21:16 and 22:17 WTI).
- Anything about Dec 24-26 ladders, Christmas hours, the Thursday 09:00Z gap, and whether the next gold ladder is listed at ~11:00Z (one observation).
- The desk's "11 of 13 gold wing rungs" and its 0.71 T3640 quote (section 0).
- The perp-vs-settlement basis (Brent/natgas offsets in the 00:49Z quant note) is not modelled here: S = ref/cs as in the bot; the fitted centre c stays within 0.234% of S (median 0.038%, p90 0.110%, n = 88 fitted frame-series), so on gold/WTI the centre is not the problem; the vol is.

## Files (all in this folder)
`lib.py` (loader, as-of perp history, fit) · `repro_vol.py` · `desk_repro.py` · `analyze.py` (tasks 1-3: writes `rungs.csv` n=1231 rung rows, `frames.csv`, `posts.csv`) · `funnel_v0.py` (+`funnel_v0.csv`) · `repair_funnel.py` · `survivors.py` · `settled_check.py` · `pull_test.py` · `calendar_data.py`, `calendar_data2.py`, `reopen_gaps.py` · `make_tables.py` (writes `tables.md`, pasted below).
Run order: `python3 -I analyze.py; python3 -I funnel_v0.py; python3 -I repair_funnel.py; python3 -I make_tables.py`.
