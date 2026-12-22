# P2-03 / P2-04 cost-gate feasibility check, 2026-12-22

Quant verification subagent, desk P2. Paper only, read-only on `data/`, `engine/`, `strategies/`. Every number below is printed by
`research/notes/p2_gate_feasibility.py` (raw output `research/notes/p2_gate_feasibility.out.txt`, section letters A-I below match it), run
2026-12-22 about 02:45Z on the ledger as synced at slow tick 100 (02:24:49Z; bars to the 02:00Z slot, hourly candles built 00:21Z). The bots'
own classes (`p2_brent_wti_ou_m2`, `p2_crack_ou_m1`) are imported and driven through the real `engine.sdk.Context`; the script asserts its
re-statement of `fit_` equals the bot's at every prefix and that its gate arithmetic equals the real `on_tick` (73 valid prefixes, 0
disagreements, section I). Nothing was committed or published.

## Verdict (read this first)

1. **"P2-03 can never enter" is wrong as stated; "it cannot enter on today's native bars" is right.** The previous quant's arithmetic reproduces
   to the digit (21:00Z bar: mu 7.629, sd 0.128, hl 4.2, t -2.04; needed |z| 4.41 at median spreads, 4.25 at that tick's own spreads; sd floor 0.142). But the bot has no fit yet (53 of 96 joint open
   bars; the 96th is the Wed 12-23 01:00Z slot, tick about 01:25Z), and the sd is a function of the window: 0.108 on the last 24-48 bars, 0.126 on all 53.
   On the hourly proxy at 12-22 00:00Z the same fit gives sd 0.133 / 0.164 / 0.293 for 24 / 48 / 96 hourly points, and 90% of the 30-day proxy
   windows have an sd above 0.182 / 0.279 / 0.337 (p10 at 48 / 96 / 168 points, valid fits only). The proxy's like-for-like inflation over mid bars is 1.13 (22 overlapping hours), not 2-3x. So the gate
   is **on a knife edge at the first fit (about 0.145 native-equivalent vs a 0.142 floor) and opens as the window grows** (about 0.26 at 190 bars by Fri 12-25 if the
   proxy holds). When it opens the entry band is real: needed |z| 2.3-2.9 up to the stop at 4, i.e. 0.59-0.60 $/bbl (69-71 bps of a leg) off mu up to 4 sd.
2. **Entries are rare, and the ones the bot's rules would have taken lost.** Hourly-proxy state machine with the bots' own gates and exits: 6 Brent-WTI
   trades across the three window choices (1 / 3 / 2 at w = 48 / 96 / 168; 3 distinct episodes in 30 days), 0 winners, gross -0.01 to +0.35, net -0.13 to -0.49 $/bbl against a 0.479 round trip. Expected entries
   before the idle retire (Sun 12-27 00:0xZ): 0.09-0.47, P(>=1) 9-38%. A causal rule family (enter at k x cost off the trailing 7-day mean) is net negative at every k and fill
   convention (net mean -0.24 to -0.53 $/bbl/trade; 10 trades at k=1, 3 winners).
3. **The model-free "excursion bound" cannot decide anything.** Brent-WTI beat the 0.479 cost on 14 of 16 eligible days (87.5%) and 8 independent episodes, but a
   random walk with the same hourly changes does so on 96.8% of days (p5 87.5%) and 7.8 episodes. It shows hindsight is always profitable and nothing about a rule.
   Cracks: 6-7 trading days of history, 2-4 episodes, not an independent sample.
4. **P2-04 is a different animal.** Diesel crack: gate feasible (sd 0.25-0.65 vs floor 0.17-0.23), `z_in` 2.0 binds (needs 1.2 $/bbl off mu, latest z +0.74), 0 of 22
   valid prefixes in the band. **RBOB crack: structurally blocked by `hl_min` 4 bars: the native fit's half-life is 0.9-3.0 bars at all 28 valid prefixes (2.4-2.6 at any n up to 336), so the RBOB leg
   cannot enter regardless of sd or z** (m1 PARAMS line 28; not a code bug, a parameter in the wrong scale for 30-minute mids).

### Recommendation to the PM (three lines)

- **P2-03: do not retire on the "never enters" argument (refuted), do not replace with m3 for gate reasons (m3 = same fit and gates, only logging and a holiday flatten); KEEP m2 unchanged to its first fit and re-run `python3 -B research/notes/p2_gate_feasibility.py` Wed 12-23 02:00Z.** Retire when sd/floor is still < 1 on the first 96-190 bars (by Fri 12-25 12:00Z) or at the 12-27 idle retire if no fill: the expected value is zero-to-negative (0/6 winners, net negative at every k) but the cost of waiting is zero (0 fills, 0 positions).
- **P2-04: KEEP the diesel leg unchanged (feasible, z_in binds, 0 evidence either way); the RBOB leg is dead weight at its current fit (hl 0.9-3.0 < 4 bars at 28/28), so count P2-04 as a diesel-only bot with 1 crack episode of history.** The proxy's 3 crack trades (diesel w=48, RBOB w=24 and w=48) exited on "fit lost" within 1-2 h at net -0.85 to -1.21 $/bbl.
- **What changes my mind:** retire P2-03 at once if the first fits at 96-190 bars show sd < 0.143 or hl < 4 (a gate that never opens); upgrade it if sd is >= 0.2 with hl >= 4 AND a >= 2.4-sigma event has gross >= 0.6 $/bbl (cost 0.479); retire both if their first live entry is a "fit lost"/time-stop loss like all 9 proxy trades; treat the hourly replay as unchanged evidence (n = 3 episodes) until 40 trades exist.

## 1. What the code does (section A; line refs are `p2_brent_wti_ou_m2.py` / `p2_crack_ou_m1.py`)

- **Series** (m2 46-56, m1 44-54): joint slots of both legs kept if each leg's bar spread <= 50 bps of its mid (`open_`), the last `n` = 336 of them, leg A - leg B ($/bbl; crack = 42 x $/gal - WTI), plus the live
  spread `s_now` appended (m2:112, m1:107). **`min_bars` 96** is compared with `m = len(s) - 1` = the number of joint bars incl. the current slot (fit_ m2:59-62).
- **Fit** (m2 58-85): OLS ds = a + b s; `rv` = sse/(m-2); t = b/sqrt(rv/sxx) <= `t_max` -1.5; phi = 1+b in (0,1); hl = ln2/-ln(phi) in bars; mu = -a/b;
  **sd = sqrt(rv/(1-phi^2))**, the stationary sd of the fitted AR(1) (not the sample sd); refused if |mu - sample mean| > 2 sample sd. Half-life must lie in [`hl_min` 4, `hl_max` 240] bars (m2:159).
- **Entry** (m2 150-182): flat, not Fri >= 16:00Z, no cool-down, both books open; z_in 2.0 <= |z| < z_stop 4.0; cost gate
  `(|z| - z_out) * sd / leg * 1e4 >= 1.1 * (ca + cb)` with ca, cb = `ctx.perp_cost_bps` = 2 x 12 bps + that leg's current spread (engine/sdk.py:272-280).
  In $/bbl: **G = 1.1 (ca + cb) leg / 1e4**, needed **|z| >= 0.3 + G/sd**, and since |z| < 4 an entry exists only if **sd > G/3.7**. z_out 0.3, stop at adverse |z| > 4, time stop 3 x hl, Friday flatten 20:00Z.
- Brent-WTI at median open-bar spreads (5.6 + 2.5 bps; B): ca + cb = 56.1 bps, **G = $0.5258/bbl (61.7 bps of the $85.26 leg), sd floor 0.1421** (0.1482 at p90 spreads). Per tick the floor ran 0.133-0.148 on the 23 valid fits.

## 2. P2-03 Brent-WTI: prefix replay on the engine's bars (section C)

Joint open bars 53 (first Sun 12-20 22:30Z; Mon 12-21 had 45 per day, 3 slots lost each crude break). With the seated `min_bars` 96 there is **no valid prefix** (max 53 bars). `min_bars` lowered to 24 (only change):

| quantity over the 23 valid prefixes (bars 24-53) | value |
|---|---|
| valid fits of the 30 prefixes with >= 24 bars | 23 (the 7 refusals are t > t_max at bars 24, 31, 35-39) |
| sd min / median / max | 0.0800 / 0.1246 / 0.1396 |
| sd floor min / median / max | 0.1330 / 0.1396 / 0.1479 |
| sd / floor min / median / max | 0.55 / 0.88 / 0.95 (**never >= 1**; last 10: 0.94 0.88 0.94 0.90 0.93 0.91 0.88 0.87 0.95 0.89) |
| half-life >= 4 bars | 11 of 23 (hl 2.7-4.0 at the other 12, e.g. 3.8-3.9 at 23:00Z, 00:00Z, 00:30Z, 01:00Z) |
| max abs z; real `on_tick` orders | 1.30; 0 |

Last prefix (Tue 12-22 02:00Z, 53 bars): mu 7.589, **sd 0.1256**, hl 4.2, t -2.18, z -0.75, G $0.5249, floor 0.1419, **needed |z| 4.48 > 4**. Sample sd of the level 0.131, one-step residual sd 0.0666, sd of 30-min changes 0.0683.
The whole 53-bar range of the spread is 7.305-7.885 (0.58 $/bbl), about the deviation the gate needs.

Window sweep at the last prefix (n caps the bars used): n 24 sd 0.1086 (needed |z| 5.13), n 36 0.1078 (5.17), n 48 0.1094 (5.10), n >= 53 0.1256 (4.48). sd grows with the window because a longer window absorbs the slower level moves.
Also: sd = sig_eps/sqrt(1-phi^2) and hl_min 4 means sd >= 1.85 sig_eps; a floor of 0.143 needs sig_eps 0.0774 at hl 4 bars or 0.0570 at hl 8 (section E), and the measured sig_eps is 0.0666, so the fit needs a half-life between 4 and 8 bars (or a larger sig_eps) just to reach the floor.

### Is an entry logically possible, and what deviation does it need? (section E, median spreads, G = $0.5258)

| fit sd $/bbl | needed abs z | entry possible | min dev from mu | stop line 4 sd | entry band width |
|---|---|---|---|---|---|
| 0.128 (previous note) | 4.41 | **no** | 0.564 $ (66 bps of leg) | 0.512 | 0 |
| 0.143 | 3.98 | barely | 0.569 $ (67 bps) | 0.572 | 0.003 |
| 0.150 | 3.81 | yes, thin | 0.571 $ (67 bps) | 0.600 | 0.029 |
| 0.200 | 2.93 | yes | 0.586 $ (69 bps) | 0.800 | 0.214 |
| 0.250 | 2.40 | yes | 0.601 $ (71 bps) | 1.000 | 0.399 |
| 0.370 | 1.72 -> z_in 2.0 binds | yes | 0.740 $ (87 bps) | 1.480 | 0.740 |

So at any sd the bot needs the spread **about 0.57-0.60 $/bbl (67-70 bps of one leg's notional) away from mu** (more once z_in binds, from sd 0.30 up); that is G + 0.3 sd. The previous note's sd floor and 4.42 are right; what fails is "at all": at sd >= 0.2 the band exists.

### Hourly proxy (sections G, G2, G3; last-trade hourly closes, 30 days, spikes dropped)

- Calibration (F): on the 22 contiguous overlapping hours (candle label L vs bar slot L-1800 s, best alignment, difference sd 0.041 $/bbl) the OU sd is 0.132 (candles) vs 0.117 (bar mids): **ratio 1.13**. Bars are written at the tick (about 25 min after the slot label; health.json tick 100 at 02:24:49Z for slot 02:00Z), which is why -1800 s aligns.
  At comparable windows the proxy now reads 0.133 (24 hourly points) against the native 0.126 (53 half-hours): the previous note's "2-3x" (0.25-0.37 vs 0.13) compares 2-7 day windows with a 23-hour one.
- Proxy OU sd p10 / p50 / p90 (spikes dropped), valid fits with hl in 2-120 h: w=24 0.149/0.183/0.337 (84 windows), w=48 0.182/0.249/0.374 (159), w=96 0.279/0.344/0.567 (227), w=168 0.337/0.461/0.595 (291), w=336 0.542/0.582/0.602 (135). Valid fits are 70-100% of windows (t_max refuses the rest, 12-21 included).
- G3: at 12-22 00:00Z sd(w=24/48/96) = 0.133/0.164/0.293 (hl 1.8/3.0/11.3 h); the native-equivalent threshold on the proxy is 0.142 x 1.13 = 0.161. The first fit (96 bars = 48 points) therefore sits at about the floor and 4-day windows well above it.
- G2 funnel with the bots' gates (G = $0.527, cost $0.479, entries at the decision close, optimistic): **w=48: 1 cost-gate pass hour (1 episode), 1 trade; w=96: 8 pass hours (3 episodes: Mon 11-30 05:00Z, Mon 11-30 20:00Z, Wed 12-09 18:00Z), 3 trades; w=168: 9 pass hours (1 episode), 2 trades.**
  All 6 trades exit on "time stop" after 7-11 h, 0 winners, gross +0.24 / +0.27 / -0.01 / +0.09 / +0.09 / +0.35, net -0.24 / -0.21 / -0.49 / -0.39 / -0.39 / -0.13 $/bbl. Expected entries before 12-27 over 59 (40) eligible hours: w=48 0.14 (0.09), w=96 0.47 (0.32), w=168 0.19 (0.13); P(>=1) 13% (9%), 38% (27%), 18% (12%).
  The previous note's 0.14 / 0.09 reproduces at w=48 only; the 3-episode count at w=96 includes two on 11-30, the start of the sample where the 7-day history is 7 days of data.

## 3. P2-04 cracks: prefix replay (section D)

Same stub, `min_bars` 96 -> no valid prefix (53 bars). Lowered to 24:

| | Diesel crack | RBOB crack |
|---|---|---|
| valid / 53 prefixes | 22 | 28 |
| sd min / median / max | 0.2514 / 0.5704 / 0.6466 | 0.1014 / 0.2508 / 0.2859 |
| sd floor (median / range) | 0.1826 / 0.1667-0.2261 | 0.1539 / 0.1469-0.1695 |
| sd / floor | 1.12-3.71 (always > 1) | 0.65-1.95 (> 1 at 21 of 28) |
| half-life in [4, 240] bars | **11 of 22** (the last 11, hl 4.3-4.7; hl 1.0-3.5 before) | **0 of 28** (hl 0.9-3.0) |
| entry logically possible | 11 | **0** |
| max abs z (and why blocked) | 2.13 at 13:30Z (hl 1.7; cost gate wanted 2.52) | 1.90 |
| `on_tick` orders | 0 | 0 |

Last prefix: diesel mu 59.607, sd 0.6002, hl 4.4, t -2.02, z +0.74, needed |z| 1.39, so **z_in 2.0 binds**: an entry needs the crack at least 1.2 $/bbl (107 bps of the $111.5 leg) from mu, i.e. >= 60.81 or <= 58.41 (now 60.054). Window sweep: n 36 hl 3.8 (refused by hl), n 48 / 96 / 336 sd 0.629 / 0.600 / 0.600.
RBOB: mu 22.285, sd 0.2579, hl 2.5, t -2.62, z +1.16, needed 2.52; hl 2.4-2.6 for n = 36, 48, 96, 336 (n 24 is refused by t_max), so the half-life rule alone refuses it.
Diesel's t_max also refuses 8 of the 30 prefixes with >= 24 bars (15:00Z, 16:00-19:00Z). Hourly proxy cost-gate passes: diesel 1 at w=48 (12-16 16:00Z), 0 at w=24 and 96; RBOB 1 at w=24 (12-17 16:00Z) and 1 at w=48 (12-16 15:00Z), 0 at w=96; the state machine exits all three on "fit lost" after 1-2 h, net -1.21, -1.14, -0.85 $/bbl.

## 4. Model-free bound: max excursion from the trailing 7-day mean within 24 h (sections H, H2, H3)

Definitions: joint hourly candle closes, weekends and every 23:00Z label (crude break) dropped, mean over points strictly before t within 7 days (>= 24 points), full 7-day history (Brent-WTI from 11-30; products only from 12-17/18) or a relaxed 3-day history for products (flagged); day = UTC date with >= 12 points.
Cost = 48 bps (four 12 bps fills) + both legs' full median open-bar spreads, at the sample-mean leg: **Brent-WTI $0.479 (56.1 bps of $85.41; $0.527 with the 1.1 margin)**, diesel-WTI $0.627, RBOB-WTI $0.508, diesel-RBOB $0.736.
The one single-hour spike (Brent 11-24 22:00Z, spread -1.52) is flagged and shown raw and dropped; the Brent-WTI results barely move.

| Brent-WTI, 16 eligible days 11-30 to 12-21 | raw | spike dropped |
|---|---|---|
| daily max abs dev $/bbl p10 / p50 / p90 / max | 0.492 / 0.745 / 1.176 / 1.505 | 0.492 / 0.745 / 1.134 / 1.422 |
| days with excursion >= cost | 14/16 (87.5%) | 14/16 |
| >= 1.1 x cost / >= 2 x cost | 13/16 (81%) / 3/16 (19%) | same |
| rolling 24 h windows >= cost | 84.6% of 319 | 84.6% |
| independent episodes above cost (gap < 12 h) | 8 (rate 0.50/day, exact 95% CI 0.22-0.99) | 8 |
| best hindsight 24 h round trip >= cost | 14/16 | 14/16 |

Episodes (spike dropped): Mon 11-30 01:00Z to Thu 12-03 05:00Z (65 hourly points, peak 1.42, spread above its mean, a level shift not a spike), 12-03 18:00Z (5 pts, 0.70), 12-07 15:00Z (1 pt, 0.60), 12-09 12:00Z to 12-10 16:00Z (22 pts, 0.89, below mean), 12-11 (8, 0.71), Mon 12-14 to Wed 12-16 12:00Z (55 pts, 0.94, below mean), 12-18 (8, 0.80), 12-21 00:00-11:00Z (3, 0.59). Two multi-day level shifts hold 120 of 167 hours.

**Null (H2): 300 draws shuffling the pair's hourly changes (random walk, same timestamps, same cost, same eligibility):** share of days with excursion >= cost 0.968 (p5 0.875, p95 1.0) vs real 0.875; hindsight capture 0.905 (p5 0.75) vs 0.875; episodes 7.8 (p5 5, p95 11) vs 8; median daily max 1.22 (p5 0.85, p95 1.70) vs real 0.745.
Reading: the real spread wanders **less** than a random walk (median excursion below the null's p5), so there is some multi-day mean reversion, but "excursions beat cost on 87% of days" is what a no-edge series also gives, so the bound is not a constraint on any rule and not a signal.
Products (H2, relaxed 3-day history, 6 days): shares 100% real and 99-100% null; episodes 2 / 4 / 2 (diesel-WTI / RBOB-WTI / diesel-RBOB) vs null 2.3 / 3.1 / 2.9; with the full 7-day history only 2 days exist (12-18, 12-21). **Independent episodes: Brent-WTI 8 in 16 days (but 2 level shifts), products 2-4 in 6 days: not an independent sample.**

Causal rule sweep (H3): enter at the hour |dev| >= k x cost (dev from strictly earlier points), exit at |dev| <= 0.1 $/bbl or 48 h or before a data gap, cost deducted.
Brent-WTI same-close fills, k = 1 / 1.25 / 1.5 / 2 / 3: trades 10 / 9 / 5 / 2 / 0, winners 3 / 3 / 2 / 1 / -, gross mean +0.097 / +0.149 / +0.224 / +0.235, **net mean -0.382 / -0.330 / -0.255 / -0.244 $/bbl**; next-close fills -0.396 / -0.333 / -0.269 / -0.534. Gross per trade is 20-50% of cost because most trades time-stop or hit a weekend before the mean is reached.
Cracks and diesel-RBOB: net negative at every k except RBOB-WTI at k >= 2 (n = 2 and 1 trades; total +0.71 / +1.62 same-close, +0.84 / +0.98 next-close, k 1.5 next-close +0.03): nothing to conclude from 1-2 trades.

## 5. Discrepancies and findings (file:line)

1. `research/notes/p2-seated-replay-2026-12-21.md:21` and `:129` ("so no entry is possible at all"; "cost gate is unpayable on the native Brent-WTI fit while sd < 0.142"): true of today's 23-53-bar window, false as a statement about the bot's life, because sd depends on the window (0.108 -> 0.126 over 24 -> 53 bars; 0.16-0.29 on the proxy at 2-4 days) and because the bot cannot fit until 96 bars. The note itself says "whether sd stays that small ... is the open question" (line 21); `pods/P2/NOTES.md:13` hedges ("may be ~0.13"). The "never" is a paraphrase, not the note.
2. `p2-seated-replay-2026-12-21.md:74` and `:117` ("hourly proxy and the native bars disagree by a factor of 2-3 on sd ... largest single uncertainty"): not a like-for-like comparison (2-7 day proxy windows vs a 23 h native one). Same hours: 0.132 vs 0.117 (1.13, section F); at comparable windows 0.133 vs 0.126 (G3). The uncertainty is window length and regime, not bar type.
3. `p2_brent_wti_ou_m2.py:112` / `p2_crack_ou_m1.py:107` (live point appended after the engine has already written the current bar): the series ends in a duplicate point; effect sd 0.1256 vs 0.1259, hl 4.20 vs 4.13, t -2.18 vs -2.16 (section I). Harmless, not a bug that changes a decision.
4. `p2_brent_wti_ou_m2.py:31` / `p2_crack_ou_m1.py:28` (`hl_min` 4 bars; BANDS has no `hl_min`): blocks 12 of 23 Brent-WTI valid prefixes (hl 2.7-3.9 around the boundary) and all 28 RBOB-crack prefixes (0.9-3.0 bars), as hard as the cost gate. Not a code bug: the parameter is unit-correct (bars) but sits where 30-minute mids' noise lives.
5. The replacement candidates (`p2_brent_wti_ou_m3.py`, `p2_crack_ou_m2.py`): `diff` against m2/m1 shows only the holiday guard and `ctx.log` funnel lines; `fit_`, gates and parameters are identical, so every number here applies to them unchanged. Nothing in them changes whether the gate opens. Seating them restarts the 5-day idle clock (`fund/risk.py:29` `QUANT_IDLE_DAYS` 5; `fund/referee.py` idle test needs `age >= 5 d` and no fill for 5 d; accounts born 12-21 01:50:08Z, `n_fills` 0 in `data/accounts/P2-0[34].json`).

## 6. Could not verify

- How either bot behaves at its first real fit (Wed 12-23 01:25Z at the earliest) and whether the native sd opens the gate: this is the one number that matters and it does not exist yet. The script is re-runnable (`python3 -B research/notes/p2_gate_feasibility.py`).
- The stub rebuilds quotes from each bar's mid and spread (symmetric bid/ask, 1e7 depth); mid and spread are exact so `perp_mid`/`perp_cost_bps` match, but real book asymmetry, depth and the slow-tick phase are not simulated, and no fills, fees or funding enter the P&L numbers (the cost is the modelled round trip).
- The hourly candles are last-trade closes with label = end of period (inferred; the best overlap alignment was -1800 s with n = 23, and alignment 0 gave sd 0.071 vs 0.041); the calibration ratio 1.13 rests on one 22-hour run.
- Thursday 12-24 / Friday 12-25 closures, products' next_close, and the m3 calendar rules (read by diff only, not run).
- I did not run `scripts/sync_data.sh` (it fetches over the network, which the brief forbids); the tree was already at tick 100 (02:24:49Z).
- Product history is 7 trading days (candles from 12-10 16:00Z); nothing about cracks is a statistic yet.
