# P4 gas ladder-drift bot (`p4_gas_ladder_drift`): gate, backtest and live-input replay, 2026-12-21

Author: quant P4 developer. Paper only; read-only on data/, engine/, scripts/. Files: `strategies/p4_fuel/p4_gas_ladder_drift.py`,
`research/ideas/PASSTHROUGH-404.md` (status draft), this note, and `research/notes/p4-gas-ladder-drift-2026-12-21/` (`replay.py`,
`calendar.py`, `anchor_vs_print.py`, `public_results.json`, and every output text). Reproduce from the repo root:
`python3 research/notes/p4-gas-ladder-drift-2026-12-21/replay.py [--results .../public_results.json] [--backtest-like] [--params '{...}']`.
**No edge is claimed.** Nothing below measures profit; it measures whether the bot can see, decide and order.

## 1. What it is (independent of the P4-01/P4-03 lineage)
Anchor on the live ladder, drift to later events. Level = 0.5 crossing of the nearest-closing open KXAAAGASD event (probit-linear between the
last rung >= 0.5 and the next, adjacent in the FULL sorted list; a bid-only rung counts when its bid >= 0.5). Centre for every open D/W event whose
ticker date is later: daily partial adjustment toward RBOB(day - lag_days) + margin (k_up 0.05, k_down 0.022, lag 6, margin prior 0.75 vs the perp,
shrunk toward print medians with weight 120 = about 26 weeks, so prints barely move it). RBOB is the perp `ref` (bars) behind the 30-day hourly
candles (cut at the first engine bar), via ctx.perp_hist only. Trade only where centre minus the later ladder's own crossing clears fee + half spread
+ margin_z x margin_sd x sensitivity + 0.15c, and is under max_gap 4c. Fair = the later ladder's own curve moved by trust 0.5 x shift (cap 0.15 from
the rung mid). No hindcast, no 3-print requirement; prints (if any) only cross-check the margin (3+ prints, |median - prior| > 0.30 -> `margin_off`).
Different structure from the old files (module functions, no walk-from-last-print, no normal fair, no hindcast RMSE gate); the gate's AST
similarity check passed without `--parent`.

PARAMS/BANDS visible to the desk trader: `lag_days` 6.0 [4, 7], `margin` 0.75 [0.65, 1.0], `margin_z` 1.0 [0.5, 2.5], `trust` 0.5 [0.25, 1.0],
`max_gap` 0.04 [0.025, 0.06], `edge_min` 0.04 [0.03, 0.10], `fair_cap` 0.15 [0.08, 0.25], `notional` 150 [0, 400].

## 2. Gate, risk_check, backtest
- `admit.py` full run: **SHIP**, hash `f16fcf6e3f1e2d9f` (research/gate/p4_gas_ladder_drift.json), clock slow, 0.56-0.70 ms/tick, 0 exceptions, 0 REWORK, no
  near-duplicate. One warning: "never traded in three synthetic worlds" (160-tick sim worlds hold no 6-day RBOB history, so each tick is `no_bars`; a
  10-day sim does trade). Section 3 names the live condition.
- `risk_check.py`: 0 rejected orders, limits market 500 / subject 1,500, worst loss seen 0 (the 144-tick sim never fires it), correlation null (P4-05 has no P&L).
- `backtest.py` default: sim#0 +455.92 (10 fills, fees 22.08), sim#1 -653.25 (10 fills, fees 28.11): plumbing only; **snaps 0 fills, candles 0 fills**.
- Variants (3, all recorded in the idea file): lag_days 5 -> sim +455.92 / -626.95, snaps 0, candles 0; margin 0.9 -> sim +140.90 (2 fills) / 0.0 (0 fills), snaps 0, candles 0;
  trust 1.0 -> sim +471.80 / -610.17, snaps 0, candles 0.
- **Snaps 0 is a backtester artefact, not a result** (`replay_backtest_like.txt` reproduces it): its sandbox has no candle cache, so with bars from 12-19 23:30
  only the 6-day lag finds nothing (`no_bars` on the 16 frames that reach the event stage), and the recorded frames carry no nbs/nas, so a NO buy never fills.
  The live engine does hold the candle cache (149 hourly closes from 12-10).

## 3. Live-input replay (the engine's run_tick over the 92 recorded frames 12-19 23:36Z to 12-21 22:17Z)
How the live path was imitated (`replay.py`): bot seated at the first frame with an empty watch list; `ctx.settled` receives a result only for ids in the
bot's own watch/held/resting list and only after the result is known; perp bars are rebuilt by the engine from the frames (so only the bars the ledger holds); the
candle cache is cut to candles stamped at or before each frame; nbs/nas are rebuilt from the YES side as the live adapter does (kalshi.py:122). Real ids throughout:
71 of 71 live D/W ids in data/snaps parse (e.g. `K:KXAAAGASD-26DEC22-3.3300`), 0 of the 30 D/W ids in the last frame are unparsable.

**A. Ledger only** (data/meta/settled.json holds zero gas results, so prints stay 0, which is exactly what the live bot would see today):
| gate (furthest reached per frame) | frames |
|---|---|
| no_bars | 0 |
| no_anchor | 45 (31 `no_open_daily`, 14 `daily_no_crossing`) |
| margin_off | 0 |
| no_events_beyond | 31 |
| shift_small | 7 |
| held (already entered that event) | 8 |
| sized_ok | 1 |
| total | 92 |
Event level: shift_small 7, held 8, sized_ok 1 (one event beyond the anchor per eligible frame; no_cross, close_soon, gap_too_big, edge_small, no_size, blocked all 0).
Watched ids 4 on the first frame, 20 (engine cap) from 12-21 13:05Z, wanted 16 by design; the bot's mirror equals the engine's list on 92 of 92 frames; the list changed on 12 frames.
Errors 0, rejects 0, memory about 2 KB. RBOB curve 241 points (candles + 92 bars + live ref) at the last frame.

**B. Same, plus the real results of the finalised D-20, D-21 and W-21 rungs the bot had watched** (public `get_market` reads, `public_results.json`; known at their
`metadata_updated_at`: D-20 15:05Z, W-21 13:59Z, D-21 14:20Z): 2 prints captured through the watch filter and parsed (dates 12-20 and 12-21; both brackets (3.340, 3.345], width 0.005), margin
obs 2 (median about 1.00 vs the prior 0.75), margin used 0.754, 3-print check not armed (min_obs 3). Funnel: no_anchor 45, no_events_beyond 31, shift_small 8, held 7, sized_ok 1.
**C. Backtester-like** (no candles, no nas patch): no_bars 16, no_anchor 45, no_events_beyond 31; no order. This is the artefact of section 2.

**Earliest order.** In A: first `sized_ok` and first fill **12-21 18:11Z** (the 39th of 47 anchor frames): two NO buys on the weekly Dec 28 event, 296 @ 0.24 (fair P(YES) 0.69) and 164 @ 0.44
(fair 0.47), $143 notional, fees $6.61, booked edge 0.070 / 0.086. In B: 12-21 18:42Z (a slightly smaller shift). Earlier frames from 15:37Z (when the weekly Dec 28 ladder first appears)
failed `shift_small` (shift -0.56c to -1.52c vs need 1.6-2.0c). At the last frame the two positions marked at the bid were -$78.84 (-55% of cost): hypothetical marks, not results.
The weekly ladder repriced up 4c in 6 h while the bot was short; this is the "model came to the market" pattern of LESSONS, seen on one event.

**Eligibility per frame.** Frames with a ladder anchor 47 of 92 (51%); with at least one event beyond the anchor 16 (17%, first 2 are weekly Dec 21 one day past a Dec 20 anchor, shift -0.05c vs need 0.50c);
events beyond per such frame: 1 (always the weekly); rungs that would clear edge_min if every earlier gate were open: 0-5 (3 at 18:11Z, 5 at 22:17Z); rungs bought: 2 (max_rungs).
The other frames: 45 have no anchor (no daily ladder listed from about 05:00Z to 13:05Z; or the listed daily ladder has no adjacent two-sided crossing, 14 frames), and 31 have an anchor but nothing beyond it (the only weekly open shares the daily's date).

**Next 5 days** (`calendar_projection.txt`, a frozen-state projection, not a forecast: last frame's anchor 3.3509, weekly crossing 3.3659, density 12.8/$, RBOB flat, no prints, listing pattern as recorded):
anchor D-22 until 04:59Z Dec 22; none open 05:00-13:04Z (no_anchor) each day; anchor D-23 from about 13:05Z Dec 22, then D-24, D-25, D-26, D-27 on the following days. The weekly Dec 28 event is beyond the anchor
at +6, +5, +4, +3, +2, +1 days. Shift at the frozen prices -3.3c, -2.9c, -2.6c, -2.3c, -2.1c, -1.8c against need 1.6c, 1.4c, 1.2c, 1.0c, 0.8c, 0.6c, so it would pass shift and gap every day **if the ladders did not move**;
edge and size gates need live prices. After the first fill the event is `held` (no adding). From 13:05Z Dec 27 the D event dated Dec 28 has the weekly's date: no_events_beyond. A newly listed weekly after Dec 28 04:59Z is the next candidate.
Seat time: if seated before 04:59Z Dec 22 it can order on its first slow tick (D-22 and weekly Dec 28 both open) and also watches the D-22 rungs a-1..b+1 (3.345-3.360 at the last frame), the first gas print since Dec 21.

**Anchor accuracy (n = 2, `anchor_vs_print.txt`).** D-20 anchor 3.3424-3.3425 vs the settled print in (3.340, 3.345] (error 0.0c); D-21 anchor 3.3374-3.3385 (frames to 04:54Z) vs (3.340, 3.345] (-0.4c to -0.5c from the bracket mid).
That is 0.4-0.5c on the one miss, against a need of 0.6-2c: not negligible, and two dates cannot calibrate it.

**Replay sensitivity** (replay only, not backtests, not used to choose defaults): margin 0.65 -> shift_small 3, gap_too_big 5, held 7, sized_ok 1 (first 16:08Z); margin 0.90 -> shift_small 16, sized_ok 0;
margin 1.00 -> shift_small 11, gap_too_big 1, held 3, sized_ok 1 (first 16:08Z, opposite side to the 0.75 run); lag 5 -> same counts as lag 6 (first 18:42Z); margin_z 0.5 -> shift_small 4, held 11, sized_ok 1 (16:08Z).
The side and timing of any trade are set by the margin prior.

## 4. Doubts (what I could not verify)
1. **The margin decides the sign.** 0.75 is the calibration note's low-confidence perp-basis estimate (four days of basis); the anchor-minus-lagged-RBOB margin the ladder implies today is about 1.00. At 0.90-1.00 the replay trades the other way or not at all. I did not measure whether the later ladders already price the drift.
2. Calibration evidence is EIA weekly vs NYH spot (gas FIT_fixed 7-day ratio 0.90, t 2.1, below the multiple-testing bar); 1- and 3-day horizons were proxies. Lag 5 vs 6 changed nothing in the replay.
3. Zero settled gas trades exist; the replay's fills are at snapshot quotes, taker only, and the hypothetical marks are against the bot. `fair` is a function of the market's own curve (shifted), so edge at fill is a booked claim, not evidence.
4. The ledger holds no gas results; the print path is demonstrated on 14 public results I read through the connector (2 dates), not on ledger settlements.
5. Frozen-state calendar assumes the recorded listing pattern (daily lists about 13:05Z, nothing 05:00-13:04Z); holiday listing and AAA posting for Dec 24-25 are unknown. After Dec 28 there is no weekly beyond the anchor until the next one lists.
6. The watch list holds 20 ids on the 12-21 frames (cap 20) because closed events stay until their results arrive; the mirror assumption (engine list = last 20 insertions) matched on all 92 frames, but a re-seat with a non-empty list is untested.
7. The gate and backtester cannot reach the live path (no candle cache, no nbs/nas, sim ids with hour suffixes); `snaps 0 fills` and the sim P&L (+456 / -653) are not evidence. The regex accepts an optional hour suffix only so the sim exercises the code; live gas ids have none.
8. Idle rule: if the shift never clears the gate for 5 days with nothing open, it is retired; the projection says it would trade first day if prices hold, but prices will move.
9. I did not edit pods/P4/NOTES.md or run seating tools; the PM/trader owns the seat, the roster hash, and the P4-03 file conflict.
