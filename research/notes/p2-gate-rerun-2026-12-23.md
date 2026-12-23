# P2-03 / P2-04 gate re-run, Wed 2026-12-23 (desk P2 quant)

**Conclusion (ledger as synced 12-23 ~16:05Z; last slow tick in `data/snaps` 15:43:18Z).**
1. **Verdict on the 12-22 pre-registered rule for P2-03: INSUFFICIENT DATA, rule not triggered as written, evidence leans retire.** 32 native fits exist (96 to 128 joint bars, 33 of the 95 bar-counts in the 96-190 window). First-fit sd 0.1256 (predicted 0.145; floor 0.143), sd < 0.143 at 31 of 32 fits (one tick, 09:37Z, 0.1478), hl < 4 at 15 of 32 (>= 4 at 17; latest 4.03). Neither prong "stays below". The 190-bar end of the window is reachable by 12-27 only if Thu/Fri trade normally (232 bars); with the Thu 12-24 close it stops at about 177.
2. **P2-03 has not come close to entry:** 0 of 32 ticks pass; max |z| 1.97 (09:37Z, needs >= 3.79 under the cost gate); best cost-gate ratio gain/threshold 0.48 (28.9 vs 60.4 bps); the spread never got more than 0.291 $/bbl from mu against 0.560 needed. P(entry before the Referee retire Sun 12-27 00:00Z): 0% (levels bootstrap) to 2.5-5.7% (steps bootstrap, Thu close) and 11-15% (steps, Thu and Fri trade): bracketed, not pinned (section 5). If it did enter, the 12-22 evidence is 0 of 6 proxy winners.
3. **P2-04 (diesel/RBOB crack):** the 07:35Z entry and the 14:12Z "fit lost" exit reproduce exactly from the snapshots (diesel z -2.06, hl 5.7; at 14:12 the diesel t-stat is -1.47 vs t_max -1.5, a 0.03 miss). Diesel fit invalid at the last 4 ticks (t -0.93 to -1.47); RBOB fit invalid at 32 of 32 ticks since 96 bars (t -0.6 to -1.49; the block is `t_max`, not `hl_min` as the 12-22 note said). **P2-04 is still exposed to the idle rule: last fill 14:12:32Z, retire at the first tick of Tue 12-29 00:00Z without a new fill.** Chance of another entry by then is not determinable: 0.1% to 75% across two bootstrap methods, and the 74% is an artefact (section 5); one observed entry in 32 ticks.
4. **Holiday:** both seated P2 bots (P2-03 m2, P2-04 m1) have no Thursday guard (only the Friday >= 20:00Z flatten); both are flat now, no `pods/P2/overrides.json`, no HALT. Exposure needs an entry first; products close Thu 12-24 18:45Z, orders reject while closed, so a position open then is stuck until reopen (unknown).
5. Rerun: `cd /home/claude/kalshi-capital && python3 -B research/notes/p2-gate-rerun-2026-12-23.py > research/notes/p2-gate-rerun-2026-12-23.out.txt` (about 45 s, deterministic: seed 20261223; two runs on this ledger were byte-identical). Raw output: `research/notes/p2-gate-rerun-2026-12-23.out.txt`.

Not committed, not pushed. Nothing outside `research/notes/p2-gate-rerun-2026-12-23.*` was written. The original `p2_gate_feasibility.py` is untouched.

## 1. What was run

- `p2-gate-rerun-2026-12-23.py` = a copy of `p2_gate_feasibility.py` (sections A-I, same arithmetic, stale hard-coded sentences ("tick 100", the 96th-bar projection, "NO possible fit so far") replaced by computed ones, the 12-22 expected-entries lines in G2 labelled legacy) plus new sections J-P (exact-tick replay, per-tick funnels, closest approach, Referee rule, bootstrap, hindcast, holiday, rule check). Imports the bots' own classes and `engine.sdk.Context`; reads `data/snaps`, `data/meta`, `data/cache`, `data/accounts`, `data/fills`, `config/fund.json`, `fund/risk.py` constants; writes nothing but stdout.
- Self-checks that passed in the run: the funnel's `pass` equals the bots' own `on_tick` at every valid open tick (Brent-WTI 0 of 32 disagree, diesel 0 of 28; section I: 242 prefixes, 0 disagreements); the vectorised fit used in the bootstrap equals `fit_` to 1e-9 on the three live windows.
- **Exact-tick replay (new, section J).** The 12-22 note said bars are written at the tick about 25 min after the slot label. That is wrong: `engine/perptape.py update()` overwrites the current slot's bar on every tick, so `perp_bars.json` holds each slot's LAST tick, while a slow tick (which drifts about +30.5 min per tick against the 30-min slots) sees earlier slots final and its own slot at the tick's quote. Sections C/D (final bars) therefore differ slightly from what the bot saw (diesel z at the 07:30 slot is -2.37 on the stored bar, -2.06 at the 07:35:02 tick). Sections J-P rebuild each tick from `data/snaps/<day>/<HHMM>.json.gz` (the tick's own quotes). **Validation against the ledger:** the rebuilt diesel fit at 07:35:02Z has z -2.06, hl 5.7, all gates pass (fill tag `crack +1 z=-2.06`); no earlier tick passes (real fills before: 0); at 14:12:32Z the diesel fit is refused with t -1.47 (> t_max -1.5), exactly the recorded `fit lost` exit; no tick passes while in the 14:12-22:12Z cool-down.

## 2. Corrections to the 12-22 notes (each from the output)

1. First possible fit was the **12-22 23:55Z tick** (96th joint bar = slot 23:30Z), not 12-23 01:25Z: the 22:00/22:30Z break slots keep a bar that passes the 50 bps spread filter (12-22 22:00Z slot: Brent spread 48 bps, WTI 8 bps of mid, quote `open` 0) so only the quote-closed slots cannot trade, the bars still count. The "three slots lost each night" arithmetic overstated the delay.
2. RBOB crack is not "blocked by `hl_min`" at 96+ bars: the fit is refused by `t_max` at 32 of 32 ticks (t -0.59 to -1.49; -1.49 at the last tick, a hair from valid). On 24-53 bars it had hl 0.9-3.0; on 96-128 bars the window's reversion is too weak to pass the t test at all.
3. The idle test reads `acct["pos"]` (event contracts) and `acct["orders"]`; a PERP position sits in `acct["perp"]` and does **not** block the retire, which then liquidates it (`broker.py:535-541`). (Any position blocking it is true only for event contracts.) Any fill (entry or exit) resets the clock.

## 3. P2-03 Brent-WTI: per-slow-tick funnel since the first valid fit (section K; every row is a real slow tick)

Gates in the bot's order after the fit: hl in [4, 240]; |z| >= 2; |z| < 4; cost `gain_bps >= 1.1 x (ca+cb)`. "needed z" = 0.3 + G/sd with G = 1.1 (ca+cb) leg / 1e4 at that tick's spreads; "floor" = G/3.7 (an entry exists only if sd > floor). The first-failing-gate column stops at the first failed gate; every row also fails the cost gate (gain < thr) and none has |z| >= 2.

| tick Z | slot | bars | sd | floor | hl | t | z | needed z | gain / thr bps | first failing gate |
|---|---|---|---|---|---|---|---|---|---|---|
| 23:55 | 23:30 | 96 | 0.1256 | 0.1436 | 3.9 | -3.07 | +0.72 | 4.53 | 6.0 / 60.3 | hl |
| 00:26 | 00:00 | 97 | 0.1285 | 0.1430 | 4.1 | -2.96 | +1.28 | 4.42 | 14.3 / 60.1 | z_in |
| 00:56 | 00:30 | 98 | 0.1282 | 0.1431 | 4.1 | -2.98 | +1.20 | 4.43 | 13.1 / 60.1 | z_in |
| 01:26 | 01:00 | 99 | 0.1262 | 0.1398 | 3.6 | -3.22 | -0.46 | 4.40 | 2.3 / 58.9 | hl |
| 01:57 | 01:30 | 100 | 0.1282 | 0.1458 | 3.7 | -3.16 | -0.96 | 4.51 | 9.6 / 61.4 | hl |
| 02:28 | 02:00 | 101 | 0.1282 | 0.1455 | 3.7 | -3.16 | -0.95 | 4.50 | 9.4 / 61.4 | hl |
| 02:58 | 02:30 | 102 | 0.1272 | 0.1429 | 3.7 | -3.21 | -0.76 | 4.46 | 6.7 / 60.2 | hl |
| 03:29 | 03:00 | 103 | 0.1262 | 0.1458 | 3.7 | -3.25 | -0.58 | 4.57 | 4.0 / 61.4 | hl |
| 04:00 | 04:00 | 105 | 0.1265 | 0.1395 | 3.8 | -3.23 | -0.78 | 4.38 | 6.9 / 58.9 | hl |
| 04:31 | 04:30 | 106 | 0.1261 | 0.1426 | 3.8 | -3.25 | -0.74 | 4.49 | 6.3 / 60.2 | hl |
| 05:01 | 05:00 | 107 | 0.1254 | 0.1396 | 3.7 | -3.29 | -0.70 | 4.42 | 5.8 / 59.0 | hl |
| 05:32 | 05:30 | 108 | 0.1267 | 0.1423 | 3.8 | -3.25 | -0.94 | 4.46 | 9.3 / 60.3 | hl |
| 06:03 | 06:00 | 109 | 0.1298 | 0.1424 | 4.0 | -3.12 | -1.33 | 4.36 | 15.3 / 60.3 | z_in |
| 06:33 | 06:30 | 110 | 0.1322 | 0.1422 | 4.2 | -3.04 | -1.50 | 4.28 | 18.2 / 60.3 | z_in |
| 07:04 | 07:00 | 111 | 0.1402 | 0.1415 | 4.8 | -2.77 | -1.90 | 4.04 | 25.9 / 60.3 | z_in |
| 07:35 | 07:30 | 112 | 0.1358 | 0.1353 | 4.5 | -2.95 | -1.56 | 3.99 | 19.7 / 57.8 | z_in |
| 08:04 | 08:00 | 113 | 0.1330 | 0.1413 | 4.3 | -3.09 | -1.16 | 4.23 | 13.3 / 60.4 | z_in |
| 08:35 | 08:30 | 114 | 0.1334 | 0.1500 | 4.4 | -3.08 | -1.18 | 4.46 | 13.6 / 64.1 | z_in |
| 09:06 | 09:00 | 115 | 0.1348 | 0.1430 | 4.5 | -3.03 | -1.29 | 4.22 | 15.6 / 61.6 | z_in |
| 09:37 | 09:30 | 116 | 0.1478 | 0.1394 | 5.4 | -2.63 | -1.97 | 3.79 | 28.9 / 60.4 | z_in |
| 10:07 | 10:00 | 117 | 0.1332 | 0.1422 | 4.3 | -3.23 | -0.59 | 4.25 | 4.5 / 61.7 | z_in |
| 10:38 | 10:30 | 118 | 0.1325 | 0.1394 | 4.1 | -3.31 | -0.49 | 4.19 | 3.0 / 60.4 | z_in |
| 11:08 | 11:00 | 119 | 0.1336 | 0.1421 | 4.2 | -3.27 | -0.87 | 4.24 | 8.9 / 61.7 | z_in |
| 11:39 | 11:30 | 120 | 0.1330 | 0.1389 | 4.2 | -3.29 | -0.76 | 4.17 | 7.2 / 60.3 | z_in |
| 12:09 | 12:00 | 121 | 0.1308 | 0.1428 | 4.0 | -3.41 | -0.02 | 4.34 | -4.3 / 61.8 | z_in |
| 12:40 | 12:30 | 122 | 0.1308 | 0.1428 | 4.0 | -3.41 | +0.55 | 4.34 | 3.8 / 61.6 | z_in |
| 13:11 | 13:00 | 123 | 0.1311 | 0.1427 | 3.9 | -3.44 | +0.77 | 4.33 | 7.1 / 61.6 | hl |
| 13:41 | 13:30 | 124 | 0.1300 | 0.1457 | 3.9 | -3.47 | +0.51 | 4.45 | 3.2 / 62.9 | hl |
| 14:12 | 14:00 | 125 | 0.1294 | 0.1395 | 3.9 | -3.51 | +0.14 | 4.29 | -2.4 / 60.4 | hl |
| 14:42 | 14:30 | 126 | 0.1290 | 0.1390 | 3.9 | -3.51 | +0.21 | 4.29 | -1.3 / 60.5 | hl |
| 15:12 | 15:00 | 127 | 0.1331 | 0.1442 | 4.0 | -3.42 | +1.19 | 4.31 | 13.9 / 63.0 | hl |
| 15:43 | 15:30 | 128 | 0.1330 | 0.1299 | 4.0 | -3.43 | +1.14 | 3.91 | 13.2 / 56.6 | z_in |
Totals over the 32 ticks: valid fits 32; first failing gate hl 15, |z| < 2 17, pass 0. sd min/median/max 0.1254 / 0.1304 / 0.1478; sd/tick-floor 0.87 / 0.92 / 1.06 (sd > tick floor at 3 ticks: 07:35 equal, 09:37 and 15:43). hl min/median/max 3.6 / 4.0 / 5.4. max |z| 1.97.
Last tick (15:43Z, 128 bars): mu 7.563, sd 0.1330, hl 4.03, z +1.14, needed z 3.91 (floor 0.1299).

**Prediction vs outcome (12-22 PM line):** first-fit sd predicted ~0.145, observed 0.1256 (13% low); 190-bar sd predicted ~0.26 (hourly proxy), trend observed +2.1e-4 $/bbl per bar (se 0.8e-4, optimistic: windows overlap) giving 0.147 at 190 bars (+-2 se 0.117-0.177); 0.26 would need about 10x the observed slope. hl predicted >= 4, observed 3.6-5.4, below 4 on 15 of 32 ticks. Even at sd 0.15 the entry band is |z| in [3.81, 4) = 0.028 $/bbl wide; at 0.20 it is 0.213 wide; the spread has to be about 0.57 $/bbl (67 bps of a leg) from mu at any sd (section P).

## 4. P2-04 diesel and RBOB legs (section L)

Diesel crack (state column from the ledger fills; the bot was HELD 07:35-14:12Z and in cool-down to 22:12Z, so PASS rows after 07:35 are "would pass if flat"):

| tick Z | slot | bars | sd | floor | hl | t | z | needed z | gain / thr bps | first failing gate |
|---|---|---|---|---|---|---|---|---|---|---|
| 23:55 | 23:30 | 96 | 0.1256 | 0.1436 | 3.9 | -3.07 | +0.72 | 4.53 | 6.0 / 60.3 | hl |
| 00:26 | 00:00 | 97 | 0.1285 | 0.1430 | 4.1 | -2.96 | +1.28 | 4.42 | 14.3 / 60.1 | z_in |
| 00:56 | 00:30 | 98 | 0.1282 | 0.1431 | 4.1 | -2.98 | +1.20 | 4.43 | 13.1 / 60.1 | z_in |
| 01:26 | 01:00 | 99 | 0.1262 | 0.1398 | 3.6 | -3.22 | -0.46 | 4.40 | 2.3 / 58.9 | hl |
| 01:57 | 01:30 | 100 | 0.1282 | 0.1458 | 3.7 | -3.16 | -0.96 | 4.51 | 9.6 / 61.4 | hl |
| 02:28 | 02:00 | 101 | 0.1282 | 0.1455 | 3.7 | -3.16 | -0.95 | 4.50 | 9.4 / 61.4 | hl |
| 02:58 | 02:30 | 102 | 0.1272 | 0.1429 | 3.7 | -3.21 | -0.76 | 4.46 | 6.7 / 60.2 | hl |
| 03:29 | 03:00 | 103 | 0.1262 | 0.1458 | 3.7 | -3.25 | -0.58 | 4.57 | 4.0 / 61.4 | hl |
| 04:00 | 04:00 | 105 | 0.1265 | 0.1395 | 3.8 | -3.23 | -0.78 | 4.38 | 6.9 / 58.9 | hl |
| 04:31 | 04:30 | 106 | 0.1261 | 0.1426 | 3.8 | -3.25 | -0.74 | 4.49 | 6.3 / 60.2 | hl |
| 05:01 | 05:00 | 107 | 0.1254 | 0.1396 | 3.7 | -3.29 | -0.70 | 4.42 | 5.8 / 59.0 | hl |
| 05:32 | 05:30 | 108 | 0.1267 | 0.1423 | 3.8 | -3.25 | -0.94 | 4.46 | 9.3 / 60.3 | hl |
| 06:03 | 06:00 | 109 | 0.1298 | 0.1424 | 4.0 | -3.12 | -1.33 | 4.36 | 15.3 / 60.3 | z_in |
| 06:33 | 06:30 | 110 | 0.1322 | 0.1422 | 4.2 | -3.04 | -1.50 | 4.28 | 18.2 / 60.3 | z_in |
| 07:04 | 07:00 | 111 | 0.1402 | 0.1415 | 4.8 | -2.77 | -1.90 | 4.04 | 25.9 / 60.3 | z_in |
| 07:35 | 07:30 | 112 | 0.1358 | 0.1353 | 4.5 | -2.95 | -1.56 | 3.99 | 19.7 / 57.8 | z_in |
| 08:04 | 08:00 | 113 | 0.1330 | 0.1413 | 4.3 | -3.09 | -1.16 | 4.23 | 13.3 / 60.4 | z_in |
| 08:35 | 08:30 | 114 | 0.1334 | 0.1500 | 4.4 | -3.08 | -1.18 | 4.46 | 13.6 / 64.1 | z_in |
| 09:06 | 09:00 | 115 | 0.1348 | 0.1430 | 4.5 | -3.03 | -1.29 | 4.22 | 15.6 / 61.6 | z_in |
| 09:37 | 09:30 | 116 | 0.1478 | 0.1394 | 5.4 | -2.63 | -1.97 | 3.79 | 28.9 / 60.4 | z_in |
| 10:07 | 10:00 | 117 | 0.1332 | 0.1422 | 4.3 | -3.23 | -0.59 | 4.25 | 4.5 / 61.7 | z_in |
| 10:38 | 10:30 | 118 | 0.1325 | 0.1394 | 4.1 | -3.31 | -0.49 | 4.19 | 3.0 / 60.4 | z_in |
| 11:08 | 11:00 | 119 | 0.1336 | 0.1421 | 4.2 | -3.27 | -0.87 | 4.24 | 8.9 / 61.7 | z_in |
| 11:39 | 11:30 | 120 | 0.1330 | 0.1389 | 4.2 | -3.29 | -0.76 | 4.17 | 7.2 / 60.3 | z_in |
| 12:09 | 12:00 | 121 | 0.1308 | 0.1428 | 4.0 | -3.41 | -0.02 | 4.34 | -4.3 / 61.8 | z_in |
| 12:40 | 12:30 | 122 | 0.1308 | 0.1428 | 4.0 | -3.41 | +0.55 | 4.34 | 3.8 / 61.6 | z_in |
| 13:11 | 13:00 | 123 | 0.1311 | 0.1427 | 3.9 | -3.44 | +0.77 | 4.33 | 7.1 / 61.6 | hl |
| 13:41 | 13:30 | 124 | 0.1300 | 0.1457 | 3.9 | -3.47 | +0.51 | 4.45 | 3.2 / 62.9 | hl |
| 14:12 | 14:00 | 125 | 0.1294 | 0.1395 | 3.9 | -3.51 | +0.14 | 4.29 | -2.4 / 60.4 | hl |
| 14:42 | 14:30 | 126 | 0.1290 | 0.1390 | 3.9 | -3.51 | +0.21 | 4.29 | -1.3 / 60.5 | hl |
| 15:12 | 15:00 | 127 | 0.1331 | 0.1442 | 4.0 | -3.42 | +1.19 | 4.31 | 13.9 / 63.0 | hl |
| 15:43 | 15:30 | 128 | 0.1330 | 0.1299 | 4.0 | -3.43 | +1.14 | 3.91 | 13.2 / 56.6 | z_in |
| 23:55 | 23:30 | 96 | 0.4942 | 0.1986 | 3.3 | -3.17 | -0.28 | 1.79 | -0.7 / 64.4 | hl |
| 00:26 | 00:00 | 97 | 0.4924 | 0.1854 | 3.3 | -3.18 | -0.35 | 1.69 | 2.3 / 60.2 | hl |
| 00:56 | 00:30 | 98 | 0.4891 | 0.1796 | 3.3 | -3.21 | -0.20 | 1.66 | -4.4 / 58.3 | hl |
| 01:26 | 01:00 | 99 | 0.4916 | 0.1812 | 3.4 | -3.18 | -0.67 | 1.66 | 15.8 / 58.9 | hl |
| 01:57 | 01:30 | 100 | 0.4939 | 0.1743 | 3.4 | -3.15 | -0.85 | 1.61 | 24.0 / 56.7 | hl |
| 02:28 | 02:00 | 101 | 0.4869 | 0.1771 | 3.4 | -3.22 | -0.49 | 1.65 | 8.2 / 57.7 | hl |
| 02:58 | 02:30 | 102 | 0.4839 | 0.1843 | 3.4 | -3.25 | -0.37 | 1.71 | 2.9 / 59.9 | hl |
| 03:29 | 03:00 | 103 | 0.4848 | 0.1901 | 3.4 | -3.24 | -0.62 | 1.75 | 13.7 / 61.9 | hl |
| 04:00 | 04:00 | 105 | 0.5031 | 0.1736 | 3.7 | -3.07 | -1.32 | 1.58 | 45.1 / 56.7 | hl |
| 04:31 | 04:30 | 106 | 0.4992 | 0.1857 | 3.6 | -3.12 | -1.15 | 1.68 | 37.6 / 60.6 | hl |
| 05:01 | 05:00 | 107 | 0.5059 | 0.1894 | 3.8 | -3.05 | -1.30 | 1.69 | 44.8 / 61.9 | hl |
| 05:32 | 05:30 | 108 | 0.5236 | 0.2050 | 4.1 | -2.89 | -1.60 | 1.75 | 60.4 / 67.1 | z_in |
| 06:03 | 06:00 | 109 | 0.5266 | 0.1833 | 4.2 | -2.88 | -1.58 | 1.59 | 59.5 / 60.0 | z_in |
| 06:33 | 06:30 | 110 | 0.5374 | 0.1791 | 4.4 | -2.81 | -1.62 | 1.53 | 62.8 / 58.7 | z_in |
| 07:04 | 07:00 | 111 | 0.5574 | 0.2032 | 4.8 | -2.66 | -1.79 | 1.65 | 73.6 / 66.9 | z_in |
| 07:35 | 07:30 | 112 | 0.6096 | 0.1699 | 5.7 | -2.33 | -2.06 | 1.33 | 95.9 / 56.1 | PASS |
| 08:04 | 08:00 | 113 | 0.7878 | 0.2128 | 9.6 | -1.52 | -2.22 | 1.30 | 135.8 / 70.6 | PASS |
| 08:35 | 08:30 | 114 | 0.6756 | 0.1896 | 6.9 | -2.13 | -1.91 | 1.34 | 97.5 / 62.7 | z_in |
| 09:06 | 09:00 | 115 | 0.7790 | 0.1783 | 9.6 | -1.66 | -2.01 | 1.15 | 119.7 / 59.4 | PASS |
| 09:37 | 09:30 | 116 | 0.7915 | 0.1738 | 10.0 | -1.65 | -1.91 | 1.11 | 115.3 / 58.1 | z_in |
| 10:07 | 10:00 | 117 | 0.7208 | 0.1857 | 8.1 | -2.02 | -1.68 | 1.25 | 90.2 / 62.1 | z_in |
| 10:38 | 10:30 | 118 | 0.6719 | 0.1851 | 7.0 | -2.34 | -1.18 | 1.32 | 53.1 / 61.8 | z_in |
| 11:08 | 11:00 | 119 | 0.7219 | 0.1748 | 8.2 | -2.06 | -1.58 | 1.20 | 83.5 / 58.5 | z_in |
| 11:39 | 11:30 | 120 | 0.7772 | 0.1794 | 9.5 | -1.83 | -1.74 | 1.15 | 101.1 / 60.1 | z_in |
| 12:09 | 12:00 | 121 | 0.8278 | 0.1778 | 10.7 | -1.66 | -1.82 | 1.09 | 113.6 / 59.5 | z_in |
| 12:40 | 12:30 | 122 | 0.8889 | 0.1758 | 12.0 | -1.52 | -1.80 | 1.03 | 120.5 / 58.8 | z_in |
| 13:11 | 13:00 | 123 | 0.8583 | 0.1778 | 11.1 | -1.67 | -1.74 | 1.07 | 111.6 / 59.5 | z_in |
| 13:41 | 13:30 | 124 | 0.8634 | 0.1760 | 11.2 | -1.68 | -1.70 | 1.05 | 109.2 / 58.8 | z_in |
| 14:12 | 14:00 | 125 | no fit | | | | | | | fit:t>tmax (-1.47) |
| 14:42 | 14:30 | 126 | no fit | | | | | | | fit:t>tmax (-1.08) |
| 15:12 | 15:00 | 127 | no fit | | | | | | | fit:t>tmax (-0.93) |
| 15:43 | 15:30 | 128 | no fit | | | | | | | fit:t>tmax (-0.96) |
Diesel totals (32 ticks): valid fits 28, `t_max` refusals 4 (all after 14:12Z), first-failing gate hl 11 (hl 3.3-3.8 until 05:01Z), |z| < 2 14, PASS 3 (07:35, 08:04, 09:06). sd 0.48-0.89 vs floor 0.17-0.21 (sd/floor 2.5-5.1: the cost gate is wide open for diesel); needed z 1.0-1.8 so `z_in` 2.0 is the binding gate; hl 3.3-12.0. The only real entry (07:35, z -2.06, hl 5.7, gain 95.9 vs thr 56.1 bps) came when the crack fell to about 58.2 (z -2.06 x sd 0.61 below mu 59.45); the fit then absorbed the level shift (mu 59.45 to 59.06, sd 0.61 to 0.89, hl 5.7 to 12) and lost its t-stat (-2.33 at entry, -1.47 at exit).
RBOB crack: fit refused (`t_max`) at 32 of 32 ticks since 96 bars (t -0.59 to -1.49), so it never reaches a gate; first-failing gate `fit:t>tmax` x 32.

## 5. Closest approach to entry (section M)

| series | max abs z (tick) | gain bps vs 1.1(ca+cb) at the best tick | largest abs(s-mu) / least deviation an entry needs | status |
|---|---|---|---|---|
| P2-03 Brent-WTI | 1.97 (09:37Z, sd 0.1478, hl 5.4) | 28.9 vs 60.4 (ratio 0.48; same tick) | 0.52 (0.291 vs 0.560 $/bbl) | never passes `z_in` or the cost gate |
| P2-04 diesel | 2.22 (08:04Z, sd 0.788, hl 9.6) | 135.8 vs 70.6 (ratio 1.92); best ratio 2.05 at 12:40 | 1.11 at 08:04 | passes: 1 real entry (07:35, closeness 1.03) plus 2 pass-if-flat ticks |
| P2-04 RBOB | no valid fit | n/a | n/a | blocked by `t_max` |

Closeness = min over gates of value/threshold (hl/4, 240/hl, |z|/2, 4/|z|, gain/thr). Brent-WTI top 5: 0.48, 0.43, 0.34, 0.30, 0.25 (09:37, 07:04, 07:35, 06:33, 06:03), all `z_in`. It is the Brent-WTI spread's low-volatility regime (sample sd 0.14, 30-min step sd 0.074) against a cost gate G of 0.49-0.57 $/bbl that stops it: the largest excursion from mu is about half the least entry deviation.

## 6. Referee idle rule and the probability of another entry (section N)

Rule (`fund/referee.py:42-47`, `fund/risk.py` QUANT_IDLE_DAYS 5, run once per UTC day on the first tick, `engine/runner.py:491-509`): retire iff age >= 5 d and now - (last_fill or born) >= 5 d and no event position and no resting order. `paused` is ignored.

| bot | born | last fill | test true from | retired at the first tick of | exposed? |
|---|---|---|---|---|---|
| P2-03 | 12-21 01:50:08Z | none | Sat 12-26 01:50:08Z | **Sun 12-27 00:00Z** (matches the 12-22 note) | yes, unless it fills first |
| P2-04 | 12-21 01:50:08Z | 12-23 14:12:32Z (the exit) | Mon 12-28 14:12:32Z | **Tue 12-29 00:00Z** | yes, unless it fills (entry or exit) first |

**Method (stated, reproducible, seed 20261223, 2000 paths):** take the real joint-open-bar history (128 bars, up to 12-23 15:43Z) of Brent-WTI, diesel crack, RBOB crack; append future bars from a moving-block bootstrap of that history with block length L = 4, 8, 16 bars (2, 4, 8 h), the three series sharing block indices; at each future slot where the bot can act run its own fit and gates (cost inputs fixed at the median of the last 24 ticks: ca+cb 54.9 / 54.3 / 56.4 bps, legs 84.9 / 109.4 / 91.8 $/bbl); count paths with >= 1 entry before the retire time. Two resampling variants: **steps** (resample 30-min changes, cumulate: a random walk beyond the block, so levels wander further than they did and the crack fits stay invalid) and **levels** (resample level blocks: stationary, but block joins are fake round trips). Calendars: **N** normal (Thu/Fri trade, Fri entries stop 16:00Z, reopen Sun 22:30Z; 88 entry-capable slots before 12-27, 124 for P2-04 after its cool-down to 12-29) and **H** holiday (everything closed from the Thu 12-24 18:30 slot to Sun 22:30Z; 47 / 83 slots). Break slots 22:00/22:30Z add a stale bar but no entry; the Thursday 08-10Z halt is excluded (an unverified 12-22 observation).

| P(>= 1 entry), L = 4 / 8 / 16 | steps | levels |
|---|---|---|
| P2-03 before 12-27, calendar N | 15.4 / 15.1 / 10.8 % | 0 / 0 / 0 % |
| P2-03 before 12-27, calendar H | 5.3 / 5.7 / 2.5 % | 0 / 0 / 0 % |
| P2-04 before 12-29, calendar N | 1.2 / 0.6 / 0.8 % | 74.5 / 73.1 / 53.0 % |
| P2-04 before 12-29, calendar H | 0.1 / 0.3 / 0.2 % | 68.6 / 52.5 / 29.1 % |
| P2-04 before Thu 12-24 18:30Z | 0 / 0 / 0 % | 36.7 / 18.6 / 5.8 % (N); 38.4 / 19.4 / 5.3 % (H) |

Wilson 95% half-widths are 0.1-2 points (all intervals in the output). Fraction of simulated slots with a valid fit: diesel 17-20% (steps) vs 100% (levels); this is the whole difference: the live diesel fit is invalid (t -0.96), a random walk never makes it valid, while shuffling levels from the two diesel regimes (mean 59.6 to 12:00Z, about 57 after) builds artificial two-level reversion, large sd, easy |z| >= 2. **The P2-04 "levels" numbers are an artefact of the 12:00Z level shift; read them as an upper bracket, not an estimate.** For P2-03 the bracket is tighter and its top end ("steps") is the one that overstates (a random walk wanders further than the 32-tick record, whose largest excursion from mu was 0.29 $/bbl).

Calibration hindcast (section N2): starting from the 96-bar state of the first fit and running over the 32 slots that elapsed: P2-03 0.0% for all L, both methods (observed 0); P2-04 50-59% (steps) and 18-33% (levels) against 1 observed. Both methods are consistent with what happened; it does not discriminate between them.
Empirical, no model: P2-03 0 entries in 32 slow ticks (exact Poisson upper bound on the per-tick rate 0.115, i.e. uninformative); P2-04 1 entry episode in 32 ticks (rate 0.0008-0.174 per tick; over the ~83-124 slots before 12-29, P(>= 1) between 6-9% and about 100%, point 93-98%).

**Headline numbers:** P2-03 enters again before Sun 12-27 00:00Z with probability **about 0-6% if the Thu 12-24 close holds** (steps upper), **at most about 15% if Thu and Fri trade normally**. P2-04 before Tue 12-29 00:00Z: **cannot be bounded usefully (0.1% to 75%)**; its diesel leg is the only leg that can enter, an entry needs the crack 1.0-1.8 $/bbl (2 sd) from mu and a valid fit (currently invalid), the RBOB leg adds ~nothing (1 of 12 entering paths).

## 7. Holiday exposure (section O)

- Schedule (public `get_perps_market`, fetched 12-23 16:14:52Z): Brent and WTI `next_close_ts` 12-23 22:00Z (the daily break), `next_open_ts` null, **Thursday crude schedule unpublished**; diesel and RBOB `next_close_ts` **Thu 12-24 18:45Z**, `next_open_ts` null (reopen unknown). All four open, `halt_sources` empty.
- **Seated P2 bots with no holiday/early-close guard: P2-03 (`p2_brent_wti_ou_m2`) and P2-04 (`p2_crack_ou_m1`), i.e. both.** P2-01/P2-02 are retired (0 fills). Source search for holiday/early-close/next_close/12-24 words: none in all four. The only flatten is `near_close` Friday >= 20:00Z. The guard mutants `p2_brent_wti_ou_m3` (flat 15:00Z Thu) and `p2_crack_ou_m2` (flat 17:00Z Thu) exist but are not seated (diff-only read in the 12-22 note, not run by me). `pods/P2/overrides.json` and `ops/HALT` do not exist: no pause or flatten stamp.
- Both bots are flat (0 event and 0 perp positions, 0 orders). Exposure exists only after an entry. An entry at t0 with fit half-life hl bars has a time stop at t0 + 3 hl x 30 min (earlier on take-profit, stop or fit loss), so it can still be open at 18:45Z if t0 > 18:45Z - 1.5 hl hours (hl 4: after 12:45Z; hl 12: after 00:45Z). Bootstrap (steps, N): P2-03 enters before the close in 2.9-5.8% of paths and has a time stop after the close in 2.3-4.3%; P2-04 about 0% (steps); the levels P2-04 figures (6-37% entering, 4.5-15% exposed) carry the artefact above. One real trade lasted 6 h 37 min.
- Mechanics if caught: `broker.py:216-217` rejects a perp order while the quote is closed, so neither the bot's exit nor a time stop can fire until reopen; `engine/perps.py mark()` marks at the settlement mark less half the last open spread (longs) or plus (shorts) while closed; funding still accrues. A position left open also does not protect against the idle retire (section 2, item 3).
- Cheapest protection that needs no code from me: if the PM wants it, the desk trader's pause (keeps both flat from the pause on) is available, but pausing does nothing for the idle clock (retire dates above). Seating m3/m2 would restart the idle clock (new accounts); not my call.

## 8. Verdict against the pre-registered rule

Rule (pods/P2/NOTES.md 12-22 PM line; p2-gate-feasibility-2026-12-22.md): retire P2-03 if the first-fit sd stays below 0.143 $/bbl, or the half-life stays below 4 bars, on 96-190 native joint bars.

- sd prong: first fit 0.1256 < 0.143; 31 of 32 fits < 0.143, one 0.1478 (09:37Z) -> "stays below" is **not** strictly true, and is **not** established either (33 of 95 bar-counts observed; extrapolated 0.147 at 190 bars, +-2 se 0.117-0.177).
- hl prong: 15 of 32 below 4, 17 at or above, last six 3.94, 3.94, 3.89, 3.92, 3.99, 4.03: it sits on the boundary, not below it.
- The window cannot be completed before the Referee date if the holiday close holds (177 bars reachable vs 190 needed); 232 on a normal calendar.
- Upgrade conditions of the same note (sd >= 0.2 with hl >= 4 and a >= 2.4-sigma event with gross >= 0.6 $/bbl): not met (max sd 0.148; max |z| 1.97).

**VERDICT: INSUFFICIENT DATA for a literal retire; the rule is not triggered. Every number points to retire:** 0 of 32 ticks pass; largest excursion 52% of the deviation an entry needs; best cost-gate ratio 0.48; entry probability before the 12-27 retire 0-6% (holiday close) and at most 15%; and if it did enter, 0 of 6 comparable proxy trades won (12-22). Keeping it costs nothing until 12-27 (0 fills, 0 positions); retiring it now changes the outcome only by freeing the seat. The PM decides.
P2-04 is outside this rule; its status is: entered once (5 fills; account `real` -29.69, `fees` 10.72 as recorded), fit lost at t -1.47, diesel fit invalid since, RBOB never valid, exposed to the idle retire on 12-29.

## 9. Limits and what I could not read

- The exact-tick replay rebuilds quotes from the snapshot (best bid/ask, sizes, open flag); order-book levels are not in the snapshots, so the depth gate (`n >= 50`) is not tested. The real P2-04 entry was cash-sized, so it did not bind there.
- The newest snapshot is the 15:43:18Z slow tick; `health.json` shows a fast tick at 16:04:50Z; the 16:13Z slow tick is not in the sync. Projected entry counts start at the 16:00Z slot.
- The block bootstrap resamples 128 native bars (2.7 days, one regime for Brent-WTI, two for diesel). It has no information on holiday-session behaviour, thin-book gaps, or the 12-31 index roll. The two variants bracket rather than estimate; the P2-04 bracket is too wide to use.
- Brent/WTI Thursday 12-24 schedule is unpublished; the Thursday 08-10Z halt in the calendar is an unverified earlier observation; the reopen after the holiday is unknown (Sun 22:30Z assumed in N and H).
- I did not run `scripts/sync_data.sh` (network) and did not read `pods/P2/desk/2026-12-23.md` (does not exist at this tree). Untracked files from other shifts (`p2-fitlost-*`, `research/ideas/CRACK-209.md`) were present in `research/notes`; I did not read or touch them. No Kalshi account tool was called; only public `get_perps_market` on the four perps.
- Hourly-candle sections G-H3 are unchanged from 12-22 (candles built 12-23 00:26Z; they now carry 494 / 496 / 197 / 197 candles) and are not re-interpreted here.
