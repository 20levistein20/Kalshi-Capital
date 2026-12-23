# P2-04 "fit lost" post-mortem, 2026-12-23 (desk P2, quant research)

**Conclusion (n = 1 trade; every number below is printed by `p2-fitlost-postmortem-2026-12-23.py`, raw output in `.out.txt`)**
1. **Binding condition at the 14:12:32Z exit tick: the t-stat test, `t > t_max`.** t = **-1.469** vs bound -1.5 (misses by 0.031). Every other test in `fit_` passed: b = -0.0508 (<0), phi = 0.9492 (in 0..1), |mu - mean| = 0.55 sample sd (limit 2), 125 joint open bars (need 96; store keeps 30 days, nothing aged out).
2. **No flicker.** Diesel fit was valid at all 13 earlier ticks of the hold, None at 14:12, and stayed None at 14:42, 15:12, 15:43 (t -1.08, -0.93, -0.96). It was fragile before: t was within 0.3 of the bound at 8 of 14 ticks and passed at -1.518 (08:04) and -1.521 (12:40).
3. **z path of the held diesel crack:** entry -2.06 (mu 59.447, sd 0.610, hl 5.7 bars, t -2.33, 112 bars), then live z between -2.22 and -1.18 for 13 ticks; never > -0.30 (take profit) and never < -4.0 (stop). At 14:12 z did not exist; against the entry-time fit it was -3.40. **RBOB crack: no valid fit at any of the 14 ticks** (t -0.70 to -1.28, always the t test), so the bot never had an RBOB z (z with only the t test waived: -0.28 to +0.10).
4. **Net -29.69 = crack move at mid -16.40 (55%) + spread/book-walk -2.58 (9%) + taker fees -10.72 (36%) + funding 0.** Fees = 4 fills x 12 bps of notional (config `perps.fees.taker_bps` = 12), matched to the ledger to 4 dp. The crack moved -0.817 $/bbl (x 20.07 bbl) against an expected +1.075.
5. **Counterfactuals (no look-ahead, exit at the tick's best bid/ask + 12 bps fees):** (3) actual -29.69; (1) never exit on "fit lost", entry fit frozen: stop z fires at 14:42 (frozen z -4.18), **-39.30**; (2) require 2 consecutive fit-less ticks: same exit at 14:42, **-39.30**. Freezing the last valid fit instead: no rule fires by 15:43, -41.11 open. In this one path the "fit lost" exit was the cheapest of the exits available after 14:12 (by 9.61).
6. **What n = 1 shows / cannot show:** it shows the mechanism (a marginal t-stat test is the exit trigger, 8/14 ticks near the bound) and that the replay reproduces the ledger exactly. It cannot show that "fit lost" is a good or a bad exit rule: one path, one sign, no variance. The crack kept falling after the exit (frozen z -3.40 -> -4.4); in a path that recovered, the same exit would have cost the recovery.
7. The replay is validated against the ledger (section 2): the bot's own `on_tick` rebuilt from the slow-tick snapshots reproduces the entry (qty 842.94 / 2007, tag z=-2.06, `fair` 3.374095 / 0.824476), no order at the 105 earlier ticks, no order at the 12 hold ticks, and the exact exit orders at 14:12.

## 1. Setup (what was replayed, and how look-ahead was avoided)
- Bot: `strategies/p2_spreads/p2_crack_ou_m1.py` (P2-04, hash 44e4e6257d595d00), class PARAMS unchanged (n 336, min_bars 96, z_in 2, z_out 0.3, z_stop 4, t_max -1.5, hold_hl 3, max_bar_sp_bps 50). Crack = 42 x diesel $/gal - WTI $/bbl.
- Slow ticks: 122 since seating; entry = tick #105 (07:35:02Z), exit = tick #118 (14:12:32Z), 12 ticks held between. The three later slow ticks (14:42, 15:12, 15:43) are the end of the ledger data.
- Bars the bot saw at tick T = `perp_bars.json` rows with slot < slot(T) (final) + one row for slot(T) built from the slow-tick snapshot's quotes (`data/snaps/<day>/<HHMM>.json.gz`) with the engine's own formula. The engine writes the current bar before the bots run (`engine/runner.py:230`). The stored `perp_bars.json` row for slot(T) is **not** used (it holds the last fast tick of the slot, up to ~25 min later = look-ahead).
- Everything is driven through the bot's own `view_`, `series_`, `fit_`, `on_tick` and a real `engine.sdk.Context`. My diagnostic re-statement of `fit_` is asserted equal to the bot's `fit_` (mu, sd, hl, t to 1e-12; valid/None identical) at every one of 122 ticks x 2 products.

## 2. Validation against the ledger
| check | result |
|---|---|
| replayed entry orders at #105 (cash 5000 = rookie alloc, size_mult 1) | diesel buy 842.94 gal, WTI sell 2007 ct, tag "crack +1 z=-2.06" = fills (0.37 + 842.57 gal; 2007) |
| `fair` of the entry orders | 3.374095 / 0.824476 = fills' `fair` (embeds mu, sd, z) |
| flat replay at the 105 earlier ticks | 0 orders (ledger: no earlier trade) |
| hold replay, ticks #106-#117 with the bot's own memory | 0 orders each |
| tick #118 | sells diesel 842.94 / buys WTI 2007, tag "fit lost" = fills |
| cool-down memory | exit ts + 28800 s = ledger `mem.cool` |

## 3. Tick by tick, held DIESEL crack (what `view_`/`fit_` returned)
nb = joint open bars (incl. the current slot); hl in 30-min bars; z = (s - mu)/sd; "z waived" = z if only the t test were skipped (diagnostic).

| tick | Z | nb | fit | s $/bbl | mu | sd | hl | t | phi | z | z waived | action |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| #105 | 07:35 | 112 | Y | 58.190 | 59.447 | 0.610 | 5.7 | -2.332 | 0.8858 | -2.06 | -2.06 | ENTER |
| #106 | 08:04 | 113 | Y | 57.486 | 59.237 | 0.788 | 9.6 | **-1.518** | 0.9303 | -2.22 | -2.22 | hold |
| #107 | 08:35 | 114 | Y | 58.081 | 59.375 | 0.676 | 6.9 | -2.135 | 0.9042 | -1.91 | -1.91 | hold |
| #108 | 09:06 | 115 | Y | 57.673 | 59.235 | 0.779 | 9.6 | -1.657 | 0.9301 | -2.01 | -2.01 | hold |
| #109 | 09:37 | 116 | Y | 57.700 | 59.213 | 0.792 | 10.0 | -1.652 | 0.9329 | -1.91 | -1.91 | hold |
| #110 | 10:07 | 117 | Y | 58.092 | 59.306 | 0.721 | 8.1 | -2.025 | 0.9180 | -1.68 | -1.68 | hold |
| #111 | 10:38 | 118 | Y | 58.584 | 59.374 | 0.672 | 7.0 | -2.343 | 0.9058 | -1.18 | -1.18 | hold |
| #112 | 11:08 | 119 | Y | 58.153 | 59.293 | 0.722 | 8.2 | -2.058 | 0.9193 | -1.58 | -1.58 | hold |
| #113 | 11:39 | 120 | Y | 57.863 | 59.213 | 0.777 | 9.5 | -1.831 | 0.9299 | -1.74 | -1.74 | hold |
| #114 | 12:09 | 121 | Y | 57.636 | 59.140 | 0.828 | 10.7 | -1.662 | 0.9372 | -1.82 | -1.82 | hold |
| #115 | 12:40 | 122 | Y | 57.457 | 59.057 | 0.889 | 12.0 | **-1.521** | 0.9441 | -1.80 | -1.80 | hold |
| #116 | 13:11 | 123 | Y | 57.607 | 59.100 | 0.858 | 11.1 | -1.672 | 0.9392 | -1.74 | -1.74 | hold |
| #117 | 13:41 | 124 | Y | 57.617 | 59.086 | 0.863 | 11.2 | -1.678 | 0.9401 | -1.70 | -1.70 | hold |
| **#118** | **14:12** | 125 | **N** | 57.373 | 58.972 | 0.937 | 13.3 | **-1.469** | 0.9492 | **None** | -1.71 | **EXIT "fit lost"** |
| #119 | 14:42 | 126 | N | 56.899 | 58.664 | 1.133 | 18.9 | -1.078 | 0.9641 | None | -1.56 | (flat) |
| #120 | 15:12 | 127 | N | 56.753 | 58.459 | 1.240 | 23.0 | -0.932 | 0.9703 | None | -1.38 | (flat) |
| #121 | 15:43 | 128 | N | 56.784 | 58.446 | 1.241 | 23.2 | -0.956 | 0.9706 | None | -1.34 | (flat) |

The fit that flagged the entry (sd 0.61, hl 5.7) was the tightest of the hold; every refit afterwards had a wider sd (0.67-0.94) and a longer half-life, and as the crack drifted down the OLS slope b shrank toward 0 (-0.114 -> -0.051 at the exit), i.e. the series looked less mean-reverting, which is what the t test measures.

## 4. Exit tick: every test in `fit_` (diesel, 14:12:32Z)
| test (code order) | value | result |
|---|---|---|
| T1 m >= min_bars | m = 125 vs 96 | pass |
| T2 sxx > 1e-12 | 72.57 | pass |
| T3 b < 0 | b = -0.05084 | pass |
| T4 0 < phi < 1 | 0.94916 | pass |
| **T5 t <= t_max (-1.5)** | **t = -1.469** | **FAIL (first, binding)** |
| T6 abs(mu - mean) <= 2 x sample sd | 0.428 vs 1.561 (0.55 sd) | pass |
Same series without the duplicated last point (bar of the current slot == s_now): still invalid. Not "bars aged out": 125 joint bars, first bar of the store 12-19 23:30Z, window cap 336 not reached.

## 5. z paths over the whole hold
| tick | Z | diesel z live | RBOB s | RBOB fit | RBOB z waived | diesel z vs ENTRY fit (frozen) |
|---|---|---|---|---|---|---|
| #105 | 07:35 | -2.06 | 20.532 | N (t -0.71) | +0.06 | -2.06 |
| #106 | 08:04 | -2.22 | 20.505 | N (-0.70) | +0.10 | -3.22 |
| #107 | 08:35 | -1.91 | 20.575 | N (-0.78) | -0.01 | -2.24 |
| #108 | 09:06 | -2.01 | 20.650 | N (-0.87) | -0.10 | -2.91 |
| #109 | 09:37 | -1.91 | 20.681 | N (-0.91) | -0.12 | -2.87 |
| #110 | 10:07 | -1.68 | 21.063 | N (-1.22) | -0.16 | -2.22 |
| #111 | 10:38 | -1.18 | 21.151 | N (-1.28) | -0.12 | -1.42 |
| #112 | 11:08 | -1.58 | 21.063 | N (-1.25) | -0.18 | -2.12 |
| #113 | 11:39 | -1.74 | 21.090 | N (-1.27) | -0.16 | -2.60 |
| #114 | 12:09 | -1.82 | 20.918 | N (-1.18) | -0.24 | -2.97 |
| #115 | 12:40 | -1.80 | 20.894 | N (-1.18) | -0.26 | -3.27 |
| #116 | 13:11 | -1.74 | 20.811 | N (-1.14) | -0.28 | -3.02 |
| #117 | 13:41 | -1.70 | 20.661 | N (-1.03) | -0.28 | -3.00 |
| #118 | 14:12 | None | 20.658 | N (-1.04) | -0.28 | -3.40 |

The RBOB crack is flat (20.5-21.5 $/bbl) with a near-unit-root fit all along (phi 0.972-0.987, hl 25-51 bars): it never qualified, so diesel was the only candidate. The two z columns differ because the entry fit's sd (0.61) is narrower than every later refit: against the entry-time model the position looked 3.4 sd wrong at the exit; against the live refit (t test waived) it looked 1.7 sd cheap.

## 6. Fee arithmetic and attribution
Fills (all taker; 12 bps x notional, ledger-exact to 4 dp):
| fill | qty | px | notional $ | 12 bp fee $ |
|---|---|---|---|---|
| 07:35 buy diesel (0.37 + 842.57 gal, VWAP 3.36330) | 842.94 | 3.3616 / 3.3633 | 2835.06 | 3.4021 |
| 07:35 sell WTI | 2007 | 0.8298 | 1665.41 | 1.9985 |
| 14:12 sell diesel | 842.94 | 3.3096 | 2789.79 | 3.3478 |
| 14:12 buy WTI | 2007 | 0.8167 | 1639.12 | 1.9669 |
| **fees** | | | | **10.7153** (ledger `fees` 10.7153) |

Size: 842.94 gal = 20.07 bbl; WTI 2007 ct x 0.01 = 20.07 bbl (barrel matched).
Price P&L: diesel 842.94 x (3.3096 - 3.36330) = -45.27; WTI 2007 x (0.8298 - 0.8167) = +26.29; sum -18.97. Net = -18.97 - 10.72 = **-29.69** (ledger `real` -29.6888; per leg incl. fees -52.02 / +22.33 = ledger `perp_closed`). Funding 0.0 on both legs.

| component | $ | share of -29.69 |
|---|---|---|
| crack move at mid, 07:35 -> 14:12 (58.190 -> 57.373 = -0.817 $/bbl x 20.07 bbl) | -16.40 | 55.2% |
| crossing the book (entry -1.79, exit -0.79) | -2.58 | 8.7% |
| taker fees | -10.72 | 36.1% |
| funding | 0.00 | 0% |
| **total** | **-29.69** | |

Cost of the round trip (fees + crossing) = 13.29 = 45% of the loss; with the crack flat the trade would still have lost ~13.3. At entry the model expected +1.075 $/bbl x 20.07 = +21.57 gross vs 10.72 fees (2.0x; gate: 95.9 bps vs 56.1 bps needed).

## 7. Counterfactuals (same entry fills; decisions use only the data at each tick)
Rules as in `on_tick`: take profit z > -0.30; stop z < -4.00; time stop age > 3 x entry hl (5.72) = 17.2 bars = 8.6 h = 16:09Z (after the last slow tick, so it never binds). A fit-less tick uses the frozen fit for z. Exit priced at the tick's best bid (diesel) / ask (WTI) + 12 bps; entry fees 5.40 included. Variant B takes a further 0.0017 $/gal off the diesel bid (the book-walk the entry paid above its touch).

| scenario | exit | rule | gross | exit fee | NET A | NET B |
|---|---|---|---|---|---|---|
| **(3) actual** | 14:12 | fit lost | -18.97 | 5.31 | **-29.69** (ledger) | -31.12 |
| (1) never exit on fit loss; entry fit frozen | 14:42 | stop z (frozen z -4.18) | -28.62 | 5.28 | **-39.30** | -40.73 |
| (2) exit only after 2 consecutive fit-less ticks (entry fit frozen) | 14:42 | stop z fires first (frozen z -4.18; the 2-tick confirm is also met at 14:42) | -28.62 | 5.28 | **-39.30** | -40.73 |
| (1b) as (1), freeze the LAST VALID fit (mu 59.086, sd 0.863) | none by 15:43 | (frozen-last z -2.53 at 14:42; no rule fires) | -30.44 (marked at 15:43) | 5.27 | -41.11 open | -42.54 |
| (2b) as (2), last valid fit | 14:42 | fit lost x2 | -28.62 | 5.28 | -39.30 | -40.73 |
| (X) extra: waive only the t test (live OLS mu/sd), never exit on fit loss | none by 15:43 | (waived z -1.71 .. -1.34; no rule fires) | -30.44 (marked) | 5.27 | -41.11 open | -42.54 |

Net P&L if the position were flattened at each later tick (hindsight table, A): 08:04 -28.76 | 08:35 -15.81 | 09:06 -23.60 | 09:37 -22.88 | 10:07 -15.52 | 10:38 **-5.62 (best)** | 11:08 -13.83 | 11:39 -19.91 | 12:09 -24.26 | 12:40 -27.84 | 13:11 -24.92 | 13:41 -24.64 | **14:12 -29.69** | 14:42 -39.30 | 15:12 -41.86 | 15:43 -41.11. No rule would have taken the 10:38 exit (live z -1.18, take-profit needs > -0.30). At the last 2-minute tape row (16:04Z, not a bot tick) the crack is 57.180 (frozen z -3.72), still below the exit level.
Caveats on the counterfactual prices: depth is not in the ledger; top-of-book size covered the position at 14:12 and 14:42 but not at 15:12/15:43 (so those are optimistic, flagged "NO" in the output). No new funding instant falls in the window (13:00Z paid 0.0).

## 8. What this one trade can and cannot show
- **n = 1** (one entry, one exit, one path, 13 usable ticks that are serially dependent: windows at adjacent ticks share all but one bar). There is no variance estimate and no test.
- **Shows:** (a) the exit was the T5 t-stat test failing by 0.031; (b) the same test was within 0.3 of its bound at 8/14 ticks, so the exit time is close to a coin flip on 30-minute noise; (c) the diesel fit has otherwise been valid 28 of 32 ticks since 96 bars existed, with a single state change (12-23 14:12), and the RBOB fit has been invalid at all 32; (d) the replay reproduces the ledger, so the reconstructed numbers are the bot's own.
- **Shows only for this path:** exiting on "fit lost" lost 9.61 less than holding to the stop (or 11.42 less than holding open to 15:43), because the crack kept falling after 14:12. A confirm-2 rule would have cost 9.61 on this path.
- **Cannot show:** whether "fit lost" is a good exit in general (it would have been a bad one on a path where the crack snapped back), whether the t_max = -1.5 bound should move, or whether the entry edge exists: 36% of the loss was fees and 9% crossing; the move itself was 1.34 entry-sd against the position, which is one draw. The bot's own THESIS kill criterion (40 round trips) is the real test.

## Inputs
Read: `data/ticks.jsonl`, all 122 slow-tick snapshots since seating `data/snaps/*/*.json.gz`, `data/meta/perp_bars.json`, `data/meta/perp_tape.json` (last row only), `data/fills/2026-12-23.jsonl`, `data/accounts/P2-04.json`, `config/fund.json`, `fund/roster.json`, the bot source. **Could not read / not stored:** order-book depth per tick (`lv` is not in the snapshots; exit prices are top-of-book), the bot's `ctx.log` line from the entry tick (replay reproduces z and hl directly instead). No Kalshi tool of any kind was called. Nothing was edited outside `research/notes/p2-fitlost-postmortem-2026-12-23.*`.

## Rerun
```
cd /home/claude/kalshi-capital
python3 -B research/notes/p2-fitlost-postmortem-2026-12-23.py > research/notes/p2-fitlost-postmortem-2026-12-23.out.txt
```
Pure read-only; deterministic (two runs byte-identical; asserts abort the run if the replay ever disagrees with the ledger fills, `fair` values, fees or P&L).
