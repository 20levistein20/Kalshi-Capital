# P2-03 / P2-04 seated-bot replay (LESSONS batch 1 rule 2), 2026-12-21

Quant research subagent, desk P2. Paper only; read-only on `data/`, `engine/`, `strategies/`. Every number below is printed by
`research/notes/p2_replay_gate_count.py` (raw: `p2_replay_gate_count.out.txt`) or `research/notes/p2_replay_prewarm.py`
(raw: `p2_replay_prewarm.out.txt`), run 2026-12-21 about 22:30Z against the store as it stood at the 22:17Z slow tick. Two small facts come from
one public read of `get_perps_market` (Brent, Diesel) at 22:32Z and are marked "connector".

## Headline

1. **Neither bot has a fit yet: 46 joint open-book bars of 96** (Brent+WTI, Diesel+WTI, RBOB+WTI all 46; the desk note's 44 was the 20:00Z count). The first slow tick that can fit is
   **Wed 12-23 about 01:00-01:30Z** (96th bar = slot 01:00Z; model tick 01:29Z; 00:30 slot / 00:58Z if the 21:30 slot before each crude break is kept). The desk note's "Tue 22:00-24:00Z" is about 3 h early: the crude perps shut 22:00-23:00Z every Mon-Thu and
   the bar store loses three slots per night (21:30, 22:00, 22:30), which the note did not take out. That is still about 3 days inside the idle window (below).
2. **The idle clock is later than the note says and the planned Wednesday pause would waste it.** The accounts were born 12-21 01:50:08Z, so `born + 5 d` = Sat 12-26 01:50Z, but the Referee's idle check runs once per UTC day on the first tick after 00:00Z
   (`engine/runner.py:491-509`), so the first tick that can retire either bot is **Sun 12-27 00:0xZ**. A paused bot is not exempt (`fund/referee.py:47` ignores `paused`). The PM kill dates (P2-03 2027-01-04, P2-04 2027-01-09) are therefore
   moot unless a bot fills by Sat 12-26: the real deadline is the idle retire on 12-27. Entries are possible only from the first fit (Wed ~01:30Z) to the bots' Friday no-entry line (Fri 12-25 16:00Z): **59 hourly decision points** if both books trade normally on Thu/Fri,
   **40** if everything shuts Thu 12-24 about 20:00Z and Friday is closed (unknown). The desk plan "pause both on the Wed 12-23 shift" would remove every entry after the pause.
3. **Expected entries before the idle retire are small and not estimable with error bars.** Hourly-proxy rate times the 59 (40) eligible hours:
   P2-03 Brent-WTI **0.14 (0.09)** expected entries at the 4-7-day windows it will have, **0** at the 2-day window it has at first fit (P(>=1) about 9-13% naive); P2-04 cracks **0** at 4-7-day windows and **1.0 (0.68)** at a 2-day window, from two episodes in 5 days of product history (n is tiny).
   At z_in 2.3 (the PM kill line) P2-03 is the same 0.14 and P2-04 is 0.
4. **Binding gate, per bot (no parameter proposed):**
   - **P2-03: the |z| hurdle, i.e. z_in together with the cost gate.** On the hourly proxy |z| >= 2 is 2-5% of valid hours and all 17 passing hours in 29 days sit in one 20-hour cluster (12-09 18:00Z to 12-10 13:00Z). At the 2-day window the fit sd is about 0.25 so the cost gate needs |z| >= 2.30 (median) and removes both |z| >= 2 hours; at 4-7 days z_in itself binds. **On the engine's own 30-min bars the fit sd is 0.128 today, below the 0.142 floor (cost gate / (z_stop - z_out)): the cost gate then needs |z| >= 4.42 > z_stop 4, so no entry is possible at all.** Whether sd stays that small at 96-336 bars is the open question; the hourly proxy says 0.25-0.37.
   - **P2-04: z_in (|z| >= 2 in 0-7% of valid hours) with fit validity second** (diesel's t_max refuses 51-75% of hours at 2-4-day windows; RBOB 1-32%). The cost gate is not binding for cracks (needed |z| 0.6-1.5; RBOB native-bar fit needs 2.45, so it can bind there).

## Method

**Part 1 (gate count).** `open_` copied from the bots: a bar of a leg counts iff mid and spread exist and spread <= 50 bps of mid (bar spread and mid both divided by cs, so the ratio is unchanged). Joint = both legs at the same slot. The engine writes the current slot's bar before the strategy runs
(`engine/runner.py:230`), so the 96-bar gate (m = len(s) - 1 >= `min_bars` with s = history + live) is 96 joint bars in the store at a slow tick. Counts by the open flag (row[4]) and by the spread filter are identical (46 = 46).
Schedule model from evidence: hourly candle cache gaps (label = end of the hour, cache built 00:01Z with a last label 00:00Z; missing label 23:00 every Mon-Thu for crude and not for products; weekend missing 23:00 Fri to 23:00 Sun), the tape (crude book closes at 22:00:00Z, Sunday reopen about 22:59Z), connector (Brent
`is_open` false, `next_open_ts` 1797894000 = 12-21 23:00Z; Diesel `next_close_ts` 1798137900 = Thu 12-24 20:25Z). Slow ticks: 92 recorded, mean spacing 30.79 min (min 29.7, max 46.6), last 22:17:59Z, projected at the mean spacing. Scenarios for Thu/Fri 12-24/25 do not change the first-fit time (they are after it).

**Part 2 (pre-warm).** The bot classes are imported from `strategies/p2_spreads/p2_brent_wti_ou_m2.py` and `p2_crack_ou_m1.py`; `fit_` and `on_tick` run unchanged. Overridden parameters per variant (nothing else): `min_bars` lowered, `n`, and unit-conversion for hourly steps (`hl_min` 2 / `hl_max` 120 steps, `hold_hl` 6, so the hourly proxy's half-life and time stop equal the bot's 4..240 / 3 in 30-min bars).
`on_tick` is run against a stub ctx (quotes = candle close +- half the assumed spread; fills at the close; depth unlimited; no fees in the P&L because only entries are counted). The per-gate funnel re-states the on_tick gates line for line and the script asserts agreement with the real `on_tick` at every hourly decision (Brent exact; cracks: funnel union over diesel and RBOB equals the real entry hours at windows 168, 48 and 96; run passed).
Series = hourly candle closes (11-23 to 12-21 00:00Z; products from 12-10 16:00Z) stitched to the engine's open-filter bars (slots at :30, labelled slot + 30 min) through label 21:00Z, plus the last tape tick with all four books inside the filter (21:58Z) as the live point. Decision at label L uses points <= L only (no look-ahead; one mild exception: the assumed spread is the median of the engine's open bars through 12-21, a constant).
Cost gate exactly as coded: `margin 1.1 x (ca + cb)` with ca, cb = 2 x 12 bps taker + the leg's spread, compared with `(1 - z_out/|z|) x |s - mu| / leg x 1e4`; in $/bbl the gate is `1.1 x (ca+cb) x leg / 1e4` and it needs `|z| >= z_out + gate/sd`.

**Variants run (all reported):** Part 2A current state: windows 168 and 336 (min_bars 48), live spreads. Part 2B funnel: V1-med (n 168, min 48, median open-bar spread: Brent 5.6, WTI 2.5, diesel 9.1, RBOB 6.3 bps), V1-p90 (p90 spreads 6.8/3.7/17.6/9.7), V1-w48 (n 48), V1-w96 (n 96), V2 literal (n 336, min_bars 96, hl 4..240 hours = the bot's numbers applied to hourly points, a stricter and unit-inconsistent reading). Each at z_in 2.0 (as seated) and 2.3 (kill line). 2C: state machine with persistent memory for V1, n=48, n=96, and z_in 2.3. 2D: fit validity by window. 2E: the engine's own 30-min bars (`min_bars` 24). 2F: naive Poisson entries.

## 1. Gate count and first fit

| Pair | joint open bars now (store to 22:00Z slot) | first joint open bar | needed | 96th bar at slot | first slow tick able to fit (model) |
|---|---|---|---|---|---|
| Brent+WTI (P2-03) | 46 | Sun 12-20 22:30 slot | 96 | Wed 12-23 01:00Z (00:30Z if the 21:30 slot is kept) | Wed 12-23 01:29Z (00:58Z) |
| Diesel+WTI (P2-04) | 46 | same | 96 | same | same |
| RBOB+WTI (P2-04) | 46 | same | 96 | same | same |

Bars per day: Sun 12-20 3, Mon 12-21 43 (23:00Z reopen to the 21:00Z slot; the 21:30 slot of Mon holds a closed-book quote because the tick that closed it was fetched after 22:00Z, and the 22:00/22:30 slots are the break). Products stay open through the crude break (diesel/RBOB spreads 3-15 bps at 22:00-22:22Z Mon) but the joint set needs WTI, so the crude break alone sets the count.
Earliest conceivable tick: Wed 12-23 00:30Z; **realistic first-fit attempt: Wed 12-23 01:00-02:00Z**; a refused fit (below) delays the first usable z beyond that.
Fit validity at the first attempt is not guaranteed: share of hourly 48-point windows the bot's `fit_` accepts: Brent-WTI 71% (2 d), 77% (3 d), 84% (4 d), 100% (7 d); diesel crack 49% / 32% / 25% (4 d: 17 of 69 hours); RBOB 68% / 88% / 99%. So P2-04's diesel leg is likely to start (and stay) refused more often than not.

Idle: accounts born Mon 12-21 01:50:08Z (roster `seated` 01:24:46Z; the account clock is what the Referee reads). Daily check Sat 12-26 00:01Z: age 4.92 d, not yet; Sun 12-27 00:01Z: 5.92 d, retired if still no fill. Pause does not stop it. A fill (even one) restarts the 5-day clock.

## 2. Pre-warmed fit, levels and cost gate (now)

Hourly proxy, bot's own `fit_`, `min_bars` 48 (the 96-bar/2-day equivalent), live point = 21:58Z tick (spreads Brent 6.7, WTI 2.5, diesel 4.1, RBOB 4.4 bps; mids Brent 89.33, WTI 81.59, diesel 3.376, RBOB 2.4827).

| Spread (window) | now $/bbl | mu | sd | half-life | t | z now | z=2 levels (low / high) | z=2.3 levels | cost gate | needs abs z | binding |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Brent-WTI 7 d (168 pts) | 7.740 | 7.457 | 0.370 | 14.9 h | -1.92 | +0.76 | 6.717 / 8.198 | 6.606 / 8.309 | $0.537 (62.9 bps on $85.5 leg) | 1.75 | z_in |
| Brent-WTI 14 d (336 pts) | 7.740 | 7.831 | 0.564 | 16.8 h | -2.69 | -0.16 | 6.703 / 8.958 | 6.534 / 9.128 | $0.537 | 1.25 | z_in |
| Diesel crack (165 pts, all) | 60.202 | 58.016 | 1.961 | 20.5 h | -1.65 | +1.11 | 54.093 / 61.939 (diesel 3.2306 / 3.4174 $/gal at WTI 81.59) | 53.505 / 62.527 | $0.671 (60.1 bps on $111.7 leg) | 0.64 | z_in (t -1.65 is borderline vs -1.5) |
| RBOB crack (165 pts, all) | 22.681 | 22.292 | 0.628 | 7.3 h | -2.79 | +0.62 | 21.036 / 23.548 (RBOB 2.4435 / 2.5033 $/gal) | 20.847 / 23.737 | $0.561 (60.4 bps on $92.9 leg) | 1.19 | z_in |

Nothing is closer than 0.46 $/bbl (Brent-WTI 7 d, to 8.198) or 1.74 $/bbl (diesel crack, to 61.939) from an entry. The 7 d and 14 d anchors for Brent-WTI sit 0.37 apart (mean 7.457 vs 7.831) and put z at +0.76 and -0.16 for the same market.

**The engine's own 30-min bars (the real input; `min_bars` lowered to 24, 46 joint bars, 23 h of open book):**

| Spread | fit at the 21:00Z bar | z | range of the 46 bars | cost gate (median spreads) | needs abs z | z=2 levels |
|---|---|---|---|---|---|---|
| Brent-WTI | mu 7.629, sd **0.128**, hl 4.2 bars (hl_min 4), t -2.04 | +0.82 | 7.305..7.885 | $0.527 | **4.42 = impossible (z_stop 4)**; sd floor 0.142 | 7.374 / 7.885 |
| Diesel crack | mu 59.591, sd 0.647, hl 4.7, t -1.81 | +0.92 | 58.248..60.458 | $0.732 | 1.43 | 58.298 / 60.884 |
| RBOB crack | mu 22.264, sd 0.270, hl 2.5 (below hl_min 4: hl window would refuse), t -2.44 | +1.39 | 21.614..22.638 | $0.580 | 2.45 | 21.724 / 22.803 |

Brent-WTI native fit sd by bar (valid fits only): 0.088 (11:30Z), 0.086 (13:00), 0.094 (14:30), 0.131 (19:00), 0.126 (20:30). Max |z| over the valid native bars so far: Brent-WTI 1.30, diesel 2.13, RBOB 1.90 (the diesel 2.13 is a 23-bar fit, not a signal the bot could have traded).
The hourly proxy and the native bars disagree by a factor of 2-3 on sd (0.25-0.37 vs 0.13 for Brent-WTI) and on half-life; last-trade hourly closes carry bounce noise that mid bars do not, and 23 h is too short to call either right. This is the largest single uncertainty in the entry forecast.

## 3. Hours in the last 30 days that pass ALL entry gates (hourly proxy)

Evaluable hours = hours with at least `min_bars` joint points behind them (Brent-WTI 423 of 470 joint points since 11-23; cracks 118 of 165 since 12-10, about 5 trading days, thin). "All gates" = fit valid (b < 0, t <= -1.5, 0 < phi < 1, |mu - sample mean| <= 2 sample sd) and hl window and z_in <= |z| < z_stop and the cost gate and not Friday-late (no entry from 16:00Z).

| Variant | spread | Brent-WTI: valid / hl ok / |z|>=2 / ALL (z_in 2.0) / ALL (z_in 2.3) | Diesel crack: valid / hl ok / ALL 2.0 / 2.3 | RBOB crack: valid / hl ok / ALL 2.0 / 2.3 |
|---|---|---|---|---|
| V1, n 168 (7 d) | median | 367 / 244 / 17 / **17** / **9** | 75 / 75 / 0 / 0 | 96 / 96 / 0 / 0 |
| V1, n 168 | p90 | 367 / 244 / 17 / 16 / 9 | 75 / 75 / 0 / 0 | 96 / 96 / 0 / 0 |
| V1, n 96 (4 d) | median | 315 / 200 / 5 / **5** / 5 | 35 / 35 / 0 / 0 | 95 / 95 / 0 / 0 |
| V1, n 48 (2 d) | median | 300 / 161 / 2 / **0** / 0 | 57 / 36 / **3** / 0 | 79 / 66 / 0 / 0 |
| V2 literal (n 336, min 96, hl 4..240 h) | median | 367 / 89 / 0 / 0 / 0 (375 evaluable) | 58 / 58 / 0 / 0 (70 evaluable) | 70 / 70 / 0 / 0 |

Details: Brent-WTI passes (7 d window) are Wed 12-09 18:00Z through Thu 12-10 13:00Z, 17 hours in one cluster (z -2.04 to -3.15, fit sd 0.27-0.36, hl 2.1-4.1 h, close to the 2 h `hl_min`); at n 96 five hours Wed 12-09 17:00-21:00Z. The 2-day window gives 2 hours with |z| >= 2 and the cost gate (needed |z| median 2.30, sd median 0.251; the gate needs more than z_in in 115 of 161 hl-ok hours) removes both.
Diesel passes at n 48: Wed 12-16 16:00Z (z +2.13, sd 0.806) and 17:00Z (+2.07), Mon 12-21 18:00Z (z -2.07, sd 0.608). Brent-WTI fit refusals: 56 hours `phi outside (0,1)` (the 11-24 22:00Z bad Brent print is in the window, no spike filter in m2) and 52-78 hours t > t_max at short windows. Diesel refusals: all t > t_max (43 at 7 d, 83 at 4 d).
Max |z| over valid hours: Brent-WTI 3.15 (7 d), 2.91 (4 d), 2.36 (2 d), 2.40 (V2); diesel 1.52 / 1.91 / 2.13; RBOB 1.47 / 1.47 / 2.30.

**State machine (real on_tick, persistent memory, fills at the close; entry counts only, not P&L):**

| Variant | P2-03 Brent-WTI entries | P2-04 crack entries |
|---|---|---|
| V1 n 168, z_in 2.0 | 2 (12-09 18:00Z z -2.96, time-stop 12-10 01:00Z; 12-10 11:00Z z -2.04, take profit 12-11 00:00Z) | 0 |
| V1 n 96 | 1 (12-09 17:00Z z -2.53, time stop 12-10 00:00Z) | 0 |
| V1 n 48 | 0 | 2 (12-16 16:00Z z +2.13, exit "fit lost" 18:00Z; 12-21 18:00Z z -2.07, take profit 21:00Z) |
| V1 n 168, z_in 2.3 | 1 (12-09 18:00Z) | 0 |

**Expected entries before the idle retire (2F, naive Poisson = independent-episode count / evaluable hours x eligible hours; episodes = passing hours grouped with gaps < 12 h):**

| Bot / window | z_in | episodes in the proxy | expected entries, normal Thu/Fri (59 h) / shut Thu 20Z (40 h) | P(>=1) |
|---|---|---|---|---|
| P2-03, 7 d | 2.0 / 2.3 | 1 / 1 | 0.14 / 0.09 | 13% / 9% |
| P2-03, 4 d | 2.0 / 2.3 | 1 / 1 | 0.14 / 0.09 | 13% / 9% |
| P2-03, 2 d | 2.0 / 2.3 | 0 / 0 | 0 | 0 |
| P2-04, 7 d and 4 d | 2.0 / 2.3 | 0 / 0 | 0 | 0 |
| P2-04, 2 d | 2.0 | 2 | 1.00 / 0.68 | 63% / 49% |
| P2-04, 2 d | 2.3 | 0 | 0 | 0 |

The windows the bots actually have: 96 bars (2 d) at the first fit growing to about 4 d by Fri 12-25, so the 2 d and 4 d rows are the relevant ones and the 7 d rows are the proxy's typical state, not theirs. The P2-04 2-day-window figure (the only nonzero crack row) rests on 2 episodes in 118 evaluable hours and on a diesel fit that is accepted in only half of those hours; do not quote it as a probability.
Eligible-hour counts assume Thu 08-10Z has no entries (candle labels 09:00 and 10:00 are missing every Thursday in the cache, crude and products alike, 12-17 for all four; unverified whether that is a halt or no trades; 61 hours without that assumption).

## Caveats

- **Proxy, not the bot's input.** Hourly last-trade closes at the bot's min_bars/n expressed in hours; the bot fits 30-min mid bars of open book. sd differs 2-3x on the only overlap (Part 2E). Entry rates from the proxy may be too high (larger sd, more events) or the gate arithmetic too lenient; the native-bar fit says the Brent-WTI cost gate is currently unpayable.
- **Sample size.** Brent-WTI: 29 days, one cluster of |z| >= 2 passing hours. Cracks: 118 evaluable hours (5 trading days), two episodes. The bad Brent print 11-24 22:00Z blinds fits for the first 7-10 days of the sample.
- **Unit conversion.** V1 maps hl 4..240 bars to 2..120 hourly steps and hold_hl 3 to 6; V2 does not and so over-refuses on half-life (89 of 367 valid Brent hours survive). V1 is the faithful reading.
- **Not modeled:** fills and slippage (entries at the close), depth, fees and funding in P&L (the cost gate is modeled, P&L is not), cool-down interaction across crack products, the engine's slow-tick phase for hourly decisions, `free_cash` limits (n >= 50 never binds in the stub).
- **Schedule.** Thu 12-24 crude close and Fri 12-25 are unknown (Thanksgiving 11-26/27 in the cache shut crude Thu 20:00-23:00Z and again from Fri 20:00Z, i.e. the analogue is an early close; products' Thu close 20:25Z is connector-sourced, reopen unknown); none of it affects the first-fit time. Candle label = end of period is inferred (cache built 00:01Z with a 00:00 label; Brent `next_open_ts` 23:00Z matches the missing 23:00 label).
- **21:30 slot.** Whether the slot before the crude break is kept depends on the last tick's start relative to 22:00:00Z plus a 20-100 s fetch lag; it moved the first-fit tick by about 30 min (Mon's was lost). Slow-tick spacing ranges 29.7-46.6 min, so +-1 tick.
- **Other desks' files untouched.** Another P2 quant has untracked `p2_anchor_replay*`, `m3`/`m2` strategy and gate files in the tree; I read only the first 40 lines of `p2_anchor_replay.py` (its candle-label convention, which matches mine); none of its results are used.

## Findings for the lead (facts, no parameter proposals)

1. Desk note first-fit time (Tue 12-22 22:00-24:00Z) is early by about 3 h; corrected Wed 12-23 about 01:00-01:30Z.
2. Idle retire is Sun 12-27 00:0xZ, not Sat 12-26 01:24Z, and `paused` does not stop it: a Wednesday pause of both bots converts the idle clock into a certain retire unless the desk wants that; the PM kill dates are unreachable because the idle rule fires first.
3. The cost gate is unpayable on the native Brent-WTI fit while sd < 0.142 $/bbl (it needs |z| 4.42 against z_stop 4); this is an interaction between `margin`/costs, `z_stop` and the fit sd, not a bad z_in. It is the single fact most worth measuring on the first 96 bars (log fit sd and needed |z| per tick: LESSONS rule 3).
4. P2-04's diesel fit is accepted in 25-49% of 2-4-day windows (t_max), so the crack bot may spend its first days refused, not patient.
