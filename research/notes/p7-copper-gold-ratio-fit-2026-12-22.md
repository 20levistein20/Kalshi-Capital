# P7-02 copper/gold ratio: what the OU fit says, and what the bot will do before its idle date (2026-12-22, quant P7)

Paper only. Nothing under data/, engine/, fund/, config/, scripts/, tests/ or ops/ edited, no orders, no account tools.
Data: the synced ledger only (ledger tick 123, 14:11Z): `data/meta/perp_bars.json` (30-min bars), `data/cache/perp_candles.json`
(hourly candles, fetched 12-22 00:21Z), `data/snaps/*/*.json.gz` (123 recorded slow-tick frames), `config/fund.json`.
Scripts (run from the repo root with `python3 -I`, outputs beside them): `research/notes/code/p7_cuau_lib.py`,
`p7_cuau_measure.py` -> `p7_cuau_measure.out.txt`, `p7_cuau_replay.py` -> `p7_cuau_replay.out.txt`.
Requests: trader's #2 and #3 in `pods/P7/desk/2026-12-22.md`. Idea: RATIOMR-702.

## Bottom line

1. **No edge was measured, in either regime.** Walk-forward (fit on the past only, the bot's own entry/exit rules, net of 51.75 bps
   round-trip cost): 6 pre-registered cells, every one has 2 to 5 independent episodes (needed: 10) and five of the six have a negative
   mean net (-31 to -61 bps per trade); the sixth is +17.1 bps on 2 trades (t +0.20). The best mean GROSS in a cell with n >= 4 is +19 bps against a 51.75 bps cost.
   The same machine on a random walk built from the real steps loses -44 to -67 bps per trade; the observed cells are not distinguishable from it (p 0.10 to 0.86).
2. **The "two regimes" are one near-random-walk read through different window lengths.** The 30-min fit (hl 3.6 h, sd 36 bps) is what a
   40-hour window of a random walk produces (P(hl <= 3.79 h) = 0.28 on a 30-min random walk); the full 30-day hourly fit is hl 51 h, sd 217 bps,
   Dickey-Fuller t -1.97 (gap-aware -1.94, same as RATIOMR-603's copper/gold line): the unit root is not rejected. The trader's "median hl 21.6 h, sd 165 bps"
   is reproduced exactly, but it is the median of 429 expanding-window fits that start at 60 rows, not a stationary estimate.
3. **Closed bars do distort the fit (trader's finding (a) holds) but fixing it changes nothing that matters**: hl 3.60 -> 3.53 h, sd 36.2 -> 40.6 bps at tick 96; today
   4.32 -> 3.70 h and 39.5 -> 39.8 bps. Replayed through the engine's real Context the fixed fit never exceeds |z| 0.79, the unmodified bot never exceeds 1.78 (z_in is 1.8).
4. **Expected entries before 12-25 20:49Z for the unmodified bot: about 1 (range 0.7 to 2.2; P(at least one) 0.63 to 0.96).** Each entry has an expected net of about
   -50 bps on $2,000 per leg, i.e. -$10; the expected cost of keeping the bot to the idle date is about -$7 to -$22 and it cannot produce evidence
   (episodes needed to see +30 bps at t = 2: 29 to 62; the bot makes 2 to 5 per 20 trading days).
5. **Recommendation: retire P7-02 explicitly; do not wait for the idle clock, do not mutate it, do not replace it with the same idea.** The idle rule will probably not
   fire (63 to 96% chance of an entry first, and a fill resets idleness), so waiting means carrying a negative-EV probe. No mutant `_m1.py` was written because the
   pre-registered condition for it (n_episodes >= 10 with a positive net) was not met by any cell.

## 1. Data, timing and cost (script section 0)

- **30-min engine bars**: 126 (12-19 23:30 to 12-22 14:00 UTC). 46 are closed-market bars (open flag 0), all copper, all in one block
  12-19 23:30 to 12-20 22:00; copper's mid is frozen there (5.54325, then 5.5196) with a spread of 325 to 412 bps while gold (flag 1 all weekend, spread under 2.2 bps) moves, so the
  ratio drifts on gold alone. 80 bars are open for both legs (39.5 h). Open-bar spreads: copper median 2.92 bps (max 8.0), gold 0.83 (max 2.2); the two populations do not overlap
  (open <= 8 bps, closed >= 325 bps).
- **Hourly candles**: copper 488 (trading hours only: no flat or zero-volume candle, none on closed hours), gold 715; the inner join has 488 aligned rows, 11-23 00:00 to 12-22 00:00.
  Timestamps are on the hour for both legs and **align** (all 488 copper stamps are gold stamps; gold's 227 extra candles are weekend/holiday hours). 9 gaps in the grid:
  four Thursday holes of 3 h (candles missing at 09Z and 10Z), one 4 h hole on Thanksgiving evening, and four weekend holes (three of 50 h and the Thanksgiving weekend, 52 h). I extend the candles with engine bars after 12-22 00:00 (14 rows, label T = slot + 1800) -> 502 rows.
- **Timing finding**: candle stamped T equals the engine bar with slot **T - 1800** (sd of candle close minus that bar's mid 3.3 bps copper, 2.3 gold; at slot T it is 12.7 / 12.5 bps). A bar slot holds the
  last tick of [slot, slot + 30 min). `engine/perptape.py` `series(res="hourly")` stitches bars at `slot % 3600 == 0`, so stitched points are about 28 min later than their label.
- **Cost** (`engine/perps.py`, `engine/broker.py`, `ctx.perp_cost_bps`, `config/fund.json`): the broker charges 12 bps of notional at every fill (4 fills for two legs, entry and exit) and fills at the displayed touch (half the
  spread each way, one full spread per leg per round trip). **Cost = 48 + 2.92 + 0.83 = 51.75 bps** of one leg's notional (trader's 49.9 is the same formula on that tick's book). Not charged here, so this is a floor:
  depth beyond the touch (the copper touch was $250 in one read; `fill_fraction` 0.5 of each level, shared fund-wide), funding (3 instants a day), an orphan leg when one side fills partly.
  Cost hurdle: 1.5 x 51.75 = 77.6 bps, so the bot needs (|z| - 0.4) x sd >= 77.6 bps.

## 2. Reproducing the trader's numbers (script section 1)

| quantity | trader | reproduced | which bars, which window |
|---|---|---|---|
| all-bar fit, hl / sd / z | 3.60 h / 36.2 bps / +0.94 | **3.599 h / 36.19 bps / +0.948** | the first 98 bars (slots to 12-22 00:00), the bot's own `fit`, `* 0.5` correct on 30-min bars |
| open-bar fit | 3.53 h / 40.6 bps | **3.534 h / 40.63 bps** | the same window, the 52 bars with both legs open |
| 30-day hourly, median hl / sd | 21.6 h / 165 bps | **21.6 h / 165 bps** | the bot's `fit` on EXPANDING windows of the 488 hourly candles (min 60 rows), 429 fits, steps taken as consecutive rows, step 1.0 h |
| hourly replay z 2.0 | 3 trades, 0/3, -58.1 | **3, 0/3, -58.1** | naive steps (gaps as ordinary steps) |
| hourly replay z 1.5 | 8 trades, +12.4, t 0.41 | **8, +12.4, t +0.41** | same |

Two things the reproduction shows. (1) At tick 96 only 52 bars were open: a fit with the bot's warm-up of 60 rows would have been silent until the 60th open bar (slot 12-22 04:00). (2) The trader's
+12.4 at z 1.5 depends on treating the 50 h weekend holes and 3 h Thursday holes as one ordinary hourly step: with only exact 1 h steps (gap-aware, which is the correct way, and the way a mutant that drops closed
bars must do it) the same cell is 6 trades, **-36.5 bps**, t -0.82. Both are inside about one standard error (40 bps) of zero and of each other.

## 3. Reconciling the two regimes (script section 2)

Same x = ln(Cu/Au), same instants. DF-t is the Dickey-Fuller t of b (5% critical value about -2.9 for 40 to 80 steps, -2.87 for 490). "Bias-corrected" applies rho + (1 + 3 rho)/n (Kendall/Hurwicz).

| fit | steps | hl (h) | sd (bps) | DF-t | bias-corrected hl |
|---|---|---|---|---|---|
| 30-min, open bars only (80 bars, 12-20 22:30 to 12-22 14:00) | 79 | 3.79 | 39.8 | -2.24 | 8.5 h |
| the same bars sub-sampled to the candle instants | 39 | 3.37 | 41.6 | -2.28 | 6.8 h |
| hourly candles over the same span | 38 | 2.30 | 34.6 | -3.15 | 3.6 h |
| hourly, trailing 48 rows | 46 | 6.81 | 56.5 | -1.68 | 42 h |
| **hourly, all 502 rows (about 23 trading days)** | 492 | **51.3** | **217** | **-1.97** | 129 h |
| 30-min, all 126 bars (what P7-02 fits) | 125 | 4.45 | 39.8 | -2.18 | 7.6 h |

- **Window length, not regime.** Rolling windows of the hourly data against a pure random walk with the same step sd (35.6 bps/h; 400 paths):
  40 rows hl 4.4 h vs 5.9 h on the random walk, sd 66 vs 74 bps; 48 rows 5.1 vs 7.1 h; 96 rows 14.1 vs 14.6 h; 168 rows 31.7 vs 25.3 h; 336 rows 93 vs 51 h; sd 152 vs 153 at 168 rows. The data sits inside the random-walk band at every window;
  both hl and sd_eq grow with the window. A 30-min random walk with the open-bar step sd (16.8 bps) over 80 bars gives median hl 6.0 h (10-90%: 2.4 to 23.2) and sd 49 bps (32 to 96).
- **The only visible reversion is small.** Hourly step autocorrelation -0.138 (se 0.05) and VR(2) 0.87 (random walk 0.99, 5-95%: 0.89 to 1.09), VR(4) 0.68 (RW 0.93), VR(8) 0.59 (RW 0.83), VR(24) 0.46 (RW 0.67, band 0.37 to 1.08):
  the 2- to 8-hour ratios sit just below the 5% random-walk band (VR(24) is inside it), so some short-horizon reversion is probably real, but the implied reversal of the last hourly step is about 5 bps, one tenth of the cost. 30-min open bars: step autocorrelation +0.142, VR(2) 1.14, no bounce.
- **Hurdles.** 30-min open fit: (|z| - 0.4) x 39.8 >= 77.6 -> |z| >= 2.35, a stretch of 94 bps from mu. Full 30-day fit: |z| >= 0.76, a stretch of 164 bps. The two "different hurdles" are the same order of
  stretch (94 to 164 bps above the fitted mean) because sd_eq absorbs the window. At the 30-min fit z_in 1.8 is cosmetic (the hurdle binds); on an hourly fit z_in binds.
- **Unit (c) confirmed.** `* 0.5` hard-codes the 30-min bar. The same fit pointed at `res="hourly"` returns half the half-life (median 10.8 h instead of 21.6 h), which also shifts the 3 h / 168 h band
  and the 3-half-life time stop. A fit must take the step from the timestamps (median spacing), not from a constant.

## 4. Walk-forward (script section 3; pre-registered in the script header before it ran)

Pre-registration: thresholds |z| >= 1.5, 2.0, 2.5 only; regimes **S** (48-row window, >= 40 steps; time-matched to the 40 to 48 h of open 30-min bars) and **L** (expanding window to 720 rows, >= 95 steps; the 30-day fit);
the bot's own gates and exits (hl 3 to 168 h, hurdle 1.5 x cost, z_out 0.4, z_stop 4.0, time stop 3 hl, no entry Fri from 15:30Z, flat Fri from 19:30Z, one position, fit refreshed every hour); cost 51.75 bps; primary cell = hurdle on, fill at the
signal bar (lag 0), lag 1 as robustness. A regime "shows edge" only if n_episodes >= 10 AND mean net > 0 AND t >= 1.65 at lag 0 AND mean net > 0 at lag 1. Episodes = trades whose entry is within 24 h of the previous exit merged. Fits only use rows <= t,
only exact one-hour steps; the 502-row series is the data above. Test spans: S from 11-24 16:00 (462 rows, 21 trading days), L from 11-27 06:00 (405 rows, 18.4 trading days).

| regime, z_in | trades | episodes | mean gross | mean net | t | wins | net at lag 1 | RW-null mean net | p (total >= obs) | entries / 20 trading days | episodes / 20 td |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S 1.5 | 11 | 5 | +19.2 | **-32.5** | -1.22 | 5/11 | -31.1 | -52.8 | 0.21 | 10.5 | 4.8 |
| S 2.0 | 4 | 3 | +8.8 | **-43.0** | -0.88 | 1/4 | -27.6 | -52.7 | 0.21 | 3.8 | 2.9 |
| S 2.5 | 2 | 2 | +68.8 | +17.1 | +0.20 | 1/2 | +12.2 | -55.3 | 0.10 | 1.9 | 1.9 |
| L 1.5 | 6 | 4 | +15.3 | **-36.5** | -0.82 | 3/6 | -43.8 | -67.3 | 0.65 | 6.5 | 4.3 |
| L 2.0 | 3 | 2 | -8.8 | **-60.6** | -1.30 | 1/3 | -98.7 | -44.2 | 0.81 | 3.3 | 2.2 |
| L 2.5 | 2 | 2 | +20.2 | **-31.5** | -0.50 | 1/2 | -58.6 | -56.8 | 0.86 | 2.2 | 2.2 |

- Hurdle off changes almost nothing (S 1.5: 12 trades, -29.6; the other cells identical). The cost hurdle is not what keeps the P&L down; there is no gross edge to protect.
- **RW null**: 300 wild-bootstrap paths (the real hourly steps with random signs, gaps kept) run through the same fit and machine. Null mean gross is about zero (-1 to -15 bps) and null mean net -44 to -67 bps per trade; the null also fires
  3.0 (L) to 11.7 (S) entries per 20 trading days at z 1.5 (L 2.0 1.2, L 2.5 0.4, S 2.0 6.9, S 2.5 3.7), so a firing bot is not evidence of reversion. The observed S entry rates (10.5, 3.8, 1.9) match the null's (11.7, 6.9, 3.7); L fires more than the null at 1.5 (6.5 vs 3.0), the one hint of structure, and it still loses.
- **Power**: per-trade sd of net 81 to 118 bps, so about 29 to 62 independent episodes are needed to see a true +30 bps at t = 2; the bot produces 2 to 5 episodes per 20 trading days, i.e. 7 to 31 trading months for one cell. Nothing in this sample is a test of anything; it fails to reject "no edge" and shows
  no positive point estimate beyond n = 2.
- **(i) 30-min open bars walk-forward**: 80 open bars, a 60-row warm-up, 20 test rows, max |z| 0.81, no row near the hurdle's |z| of 2.24: n_episodes = 0 at every threshold. It cannot be evaluated until weeks of open bars exist.
- **Verdict by the pre-registered rule**: no cell qualifies. All six read "no edge shown". The trade list (L, 1.5 and 2.0) is in the output: it includes -207 bps (12-04 Friday, weekend flat after -155 gross), -95 (83 h time stop) and a +79.

## 5. Replay at seat time, the engine's real Context (replay script A)

The unmodified `p7_copper_gold_ratio.py` `on_tick` driven by `engine.sdk.Context` with `engine.perptape.PerpHistory` and the real `config/fund.json`, on the 123 recorded snapshots (bars strictly before each tick as recorded, the current bar rebuilt from the snapshot quote),
free cash $5,000. The funnel agrees with `on_tick` on all 246 (snapshot, bot) pairs. The scratch "open-only" variant lives only in the replay script (spread < 50 bps on both legs as the open proxy, exact-spacing steps only, hl from the median bar spacing); nothing was added to `strategies/`.

| | unmodified P7-02 | open-bars-only scratch |
|---|---|---|
| snapshots | 123: 46 closed (copper), 12 "fit None" (rows < 60), 65 with a fit | 46 closed, 57 "fit None", 20 with a fit |
| first snapshot with a fit | 12-21 05:24 (row 60 of 126) | **12-22 04:26** (60th open bar) |
| max / median \|z\| over fit ticks | **1.78** / 0.73 | 0.79 / 0.33 |
| fit ticks with \|z\| >= 1.5 / >= 1.8 (z_in) / >= the hurdle's \|z\| | 5 / 0 / 0 | 0 / 0 / 0 |
| hurdle \|z\| needed (median) | 2.52 | 2.26 |
| entries | 0 | 0 |
| latest tick (14:11Z) | 126 rows incl. 46 closed; hl 4.32 h, sd 39.5, z +0.26, gate \|z\| < z_in | 80 rows; hl 3.70, sd 39.8, z -0.22, gate \|z\| < z_in |

Gate that binds: **|z| < z_in on all 65 fit ticks** (max 1.78 vs z_in 1.8); behind it the cost hurdle (needs |z| about 2.3 to 2.5) would bind next, so the trader's reading holds: lowering z_in to 1.5 would not have produced a fill (0 ticks reached the hurdle's |z|).
The bot warmed up at 12-21 05:24, about 8.5 h after seating, and has been fitting for 65 ticks.

## 6. Expected entries before 12-25 20:49Z (replay script B)

The real bot class run on the real 126 bars plus simulated 30-min bars from the next tick (12-22 14:41Z) to the idle date: 157 ticks, 100 paths per cell, entries counted when `on_tick` issues an opening order; entries end Fri 12-25 15:30Z by the bot's own rule.
Step models: random walk with the recent 30-min step sd (16.7 bps), random walk with the 30-day hourly step distribution (35.6 bps/h, per 30 min / sqrt 2), and an OU with the trader's hourly regime (hl 21.6 h, sd 165 bps, the upper bound).
Calendars: normal (open every weekday hour but Thursday 09-11Z) and holiday (Dec 24 closes 18:00Z, Dec 25 closed: an assumption from Thanksgiving's candles, not a published schedule).

| step model | calendar | unmodified: mean entries | P(>=1) | P(>=2) | open-only scratch: mean | P(>=1) |
|---|---|---|---|---|---|---|
| RW, recent vol | normal | 0.91 | 0.75 | 0.13 | 1.21 | 0.82 |
| RW, recent vol | holiday | 0.67 | 0.63 | 0.04 | 0.87 | 0.68 |
| RW, 30-day vol | normal | 1.49 | 0.93 | 0.41 | 1.72 | 0.95 |
| RW, 30-day vol | holiday | 1.30 | 0.91 | 0.33 | 1.37 | 0.88 |
| OU hl 21.6 h, sd 165 | normal | 2.24 | 0.95 | 0.68 | 1.98 | 0.96 |
| OU hl 21.6 h, sd 165 | holiday | 1.82 | 0.94 | 0.56 | 1.56 | 0.92 |

**For the PM: 1 entry expected (0.7 to 2.2 across all 12 cells), P(at least one) 63% to 96%, P(none) 4% to 37%.** Cross-checks: the walk-forward base rates (S 1.5 and L 1.5-2.0: 3.3 to 10.5 entries per 20 trading days) times the 3.1 trading days left give 0.5 to 1.6;
the 65 fit ticks so far had 0 entries against 0.38 expected under the recent-vol model. The simulation fills at the mid with full size; the real copper touch is thin, so a partial fill is an orphan leg that the bot closes next tick (extra entries and fees not counted here).
The open-bars fix does not change the count materially (0.87 to 1.97 vs 0.67 to 2.24).

## 7. Recommendation to the PM

- **Retire P7-02** (explicit `retire`, a PM decision). Reasons: no measured edge (section 4); the entries it will make are a random-walk coin flip at about -50 bps net (-$10 on $2,000 a leg), 1 expected before the idle date;
  the idle rule probably will not catch it (P(at least one entry) 63 to 96%), and a fill resets idleness, after which the bot carries on for weeks to produce 2 to 5 episodes per 20 trading days with 29 to 62 needed to see +30 bps.
  Its own kill condition (40 round trips) is roughly 4 to 12 months away. Waiting costs about -$7 to -$22 expected and buys no information. The honest limits of this "no edge": 6 cells, 2 to 11 trades each, one 23-trading-day sample; it says "no evidence", not "proved zero".
- **No mutant.** The one-change mutant (open-bars-only fit, exact-spacing steps, hl from the bar spacing) is correct engineering for the bug in (a) and (c), but the measurement gives it nothing to correct toward, and the replay shows it is silent for 57 of 123 snapshots and
  changes the expected entries by less than the simulation's noise. A seat spent on it would only repeat the probe above. If the PM nevertheless wants to keep the seat, the mutant must (1) drop bars where either leg's spread is >= 50 bps (the SDK does not expose the open flag in `perp_hist`; the spread is the visible proxy, with a clean gap of 8 vs 325 bps in this store),
  (2) skip steps that are not exactly one bar apart (dropping closed bars otherwise turns every weekend into one ordinary step), (3) take hl from the median bar spacing instead of `* 0.5`, (4) keep the 60-row warm-up on the filtered series (reached 12-22 04:26Z), and (5) keep THESIS "Wrong if", PARAMS and BANDS unchanged. It would need `admit.py` SHIP and a snaps/candles backtest first; none was run.
- **Replacement**: not this idea. If the desk wants a ratio bot, RATIOMR-603 (aluminium/copper, hourly, `res="hourly"`) is the only live candidate and is itself unproven (family-wise p 0.21, falsifier on fresh data about 2027-01-12); the copper/gold line in that screen (t -1.94, hl 51.3 h, 3 trades, -90 bps net) is the same
  series reproduced here to the digit (hl 51.29, t -1.94).

## 8. Things that looked wrong or need an owner

1. **The SDK hides the open flag.** `perp_bars.json` rows carry it (index 4) but `PerpHistory.series(res="bars")` returns only mid, ref, basis and spread, so a strategy cannot filter closed bars cleanly (the spread proxy works in this store, one weekend of evidence). Request for Engineering: expose `field="open"`. I may not write `ops/requests/`; the lead should.
2. **Hourly stitch label.** Stitched bars are labelled at `slot` but hold the tick at about slot + 28 min, so the seam between the last candle (00:00) and the first stitched bar (01:00 label, about 01:28 value) is a 1.5 h step labelled 1 h. Candles refresh only daily (cache from 00:21Z), so a bot reading `res="hourly"` carries up to a day of stitched points.
3. The trader's 21.6 h / 165 bps is a median of expanding fits, not a stationary estimate; the single 30-day fit is 43 h (naive) to 51 h (gap-aware), sd 208 to 217 bps. The comparison "3.6 h vs 21.6 h" mixes window length with regime.
4. The bot's `fit` treats rows as consecutive steps. Dropping closed bars (or reading hourly candles) turns weekend and holiday holes into ordinary steps; this alone moves the trader's hourly z 1.5 replay from +12.4 (n 8) to -36.5 (n 6).
5. The replay's closest approach to an entry is |z| 1.78 against z_in 1.8, and an entry would still have needed |z| about 2.35 to clear the hurdle: z_in is not the binding parameter at the 30-min fit; the trader's call to leave `params` alone was right.
6. Copper's flag is 0 on the weekend while gold's is 1 with a moving mid; any ratio bot that fits across that block is fitting gold alone. The one weekend in the store is the first block of the bars, so the next weekend (Fri 22:00Z 12-25 to Sun 23:00Z 12-27, about 98 half-hour bars, after the idle date) will add roughly twice as many frozen-copper bars to any all-bar fit.

## Method limits (so nothing here is read as more than it is)

- Hourly "close" is a candle close, not a book mid; vs the engine's mid the difference is 3.3 / 2.3 bps (sd) so lag 0 is a fair proxy for the bot's mid-at-tick, lag 1 shows the sensitivity. Depth, partial fills, funding and the orphan-leg path are not in the P&L.
- One 23-trading-day sample, one weekend of 30-min bars, six pre-registered cells (no look beyond them; the trader-replay lines in 3b and the MC are labelled as such and not selected). The sign-flip RW null keeps the empirical step sizes (heavy tails, volatility clustering in magnitude) and the gaps and removes any dependence of a step on the level, which is what a unit root means.
- The forward counts are model-based (random walk or the trader's OU), not a forecast of copper/gold; the holiday calendar is an assumption.
