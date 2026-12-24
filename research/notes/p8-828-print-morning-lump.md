# P8 / OVERREACT-828: AAA print-morning lump, measurement run 2026-12-24 ~06:15Z (measurement, no edge claimed)

Script `p8-828-print-morning-lump.py`, output `p8-828-print-morning-lump.out.txt`, data dump `p8-828-print-morning-lump.json`. Run from the repo root with `python3 -I`. Sources: `data/snaps` (201 frames, 12-19 23:36Z to 12-24 06:03Z), `data/meta/settled.json` (12-22 and 12-23 print brackets), `research/notes/p4-aaa-history-2026-12-24/diesel_prints.csv`. Nothing under data/, engine/, fund/, config/, scripts/, tests/ was touched; no Kalshi tool was called.

## Verdict by the idea's own rule: INCONCLUSIVE (n far below the minimum of 14); neither KILL nor SUPPORT can fire. Direction of the evidence: against.
- Usable complete mornings: **4 (12-20 to 12-23) for M, 2 for W (12-22, 12-23)**; forward sample (from 12-23) = **1 morning**. 12-24 is pending: the print settles about 15:00Z and the frames end 06:03Z (publication about 08:15-08:45Z; V1 needs a 12:00Z frame). Its x is recorded: gas -0.49c, diesel -1.50c (diesel triggers).
- First datum (p22 - A >= +0.5c): passed, +1.22c. The idea stays open by that rule.
- Variants (3, fixed in the script header before the run): V1 pre-registered clock window 07:30Z to 12:00Z on x; V2 publication-aligned window (last frame before the state-book publication frame to the first frame >= 90 min after it) on x; V3 regressor = print minus the leg's 07:30Z centre (ex post, descriptive only). Everything else is a diagnostic, not a variant.

## Numbers (cents; cluster = morning; legs of one morning are one cluster)
**Does the ladder re-centre?** Not distinguishable from noise. Percentile of the publication-window |move| among control windows (windows not touching 07:30-10:00Z, same leg, same length): mean **51** for V1 and **62** for V2 over 12 leg-mornings (null 50; legs correlated), 1 of 12 above the 90th. Examples: gas W +0.50 / -1.22 (64th / 87th pct), diesel W +0.60 / +1.47 (51st / 95th), gas M -0.12 / -0.06 / +0.31 / -0.88. The control noise sd of a 4.5 h centre change is 0.72-1.52c (the idea assumed 0.23c per frame, about 0.5c over 4.5 h).

**Predictable from x?** Slope b of the centre move on x, OLS through the origin:

| leg | V1 b (n) | 1-sided 95% upper / SUPPORT test lower | V2 b (n) |
|---|---|---|---|
| gas W (primary) | -0.03 (2) | +1.08 / -1.14 (noise-floor SE 0.67) | +0.13 (2) |
| gas M (check) | +0.00 (4) | +0.76 / -0.75 | +0.13 (4) |
| diesel W | -1.26 (2), 0 of 2 signs | -0.14 / -2.38 | -1.44 (2) |
| diesel M | -0.06 (4) | +0.53 / -0.65 | -0.10 (4) |
| pooled, 4 mornings | -0.13, exact bootstrap 5-95% -0.43 to +0.01 | | -0.15, -0.42 to -0.02 |

Sign agreement of the V1 move with sign(x): 6 of 12 leg-mornings; with the same-window wholesale perp (RBOB/ULSD) move: 7 of 12. Gas W 12-23 moved -1.22c on x = +0.55c with RBOB -2.0c; diesel W moved +1.47c on x = -1.14c with ULSD -4.3c. No interval is anywhere near the 0.33 SUPPORT line: every `b - 1.645 SE` is negative.

**Print vs ladder centre before it (V3, ex post).** The D ladder predicts the print (p - c_D: gas -0.01, +0.28, 0.00, -0.05; diesel 0.00, +0.03, +0.02, -0.36), so there is no surprise for the W/M ladders to react to beyond x itself. On the W/M centres the surprise s = p - centre(07:30Z) is dominated by the drift the weekly/monthly strikes already price (diesel s = +8 to +19c), so the slope of move on s is not interpretable at n = 2-4 (gas M -0.15 through the origin, corr -0.41 with intercept, n = 4). Descriptive only.

**Placebo windows** (04:59-07:30Z and 12:00-16:00Z on x): slopes of both signs (-0.39 to +0.57 on 2-4 points); x does not predict the moves outside the publication window either.

**Net of fees and half-spread (S2 as defined: taker entry at the first frame >= 05:00Z, exit at the first frame >= 10:00Z, rung nearest 50c, ceil(0.07 C P (1-P)) both legs, 100 lots).**
- W triggered (|x| >= 0.8c): **2 mornings, 2 clusters**: gas W 12-22 mid-to-mid +9.0c, half-spreads -1.0c, fees -3.39c, **net +4.61c**; diesel W 12-23 mid-to-mid -34.0c, half-spreads -4.0c, fees -2.33c, **net -40.33c**. Mean of the two -17.9c; no interval is possible below 3 clusters (range -40.3 to +4.6).
- All legs triggered (6 rows, 4 mornings): mean of morning means **-7.8c**, sd 10.2, one-sided 95% interval **-19.8c to +4.2c** (t, 3 df). All 12 rows, 4 mornings: -8.6c, interval -17.5c to +0.2c. M rungs never clear their wall (net -2.1c to -11.4c).
- Wall on W: spread 1.0c plus fees 3.4c = 4.4c per contract, break-even centre move 0.40c (slope 0.33 at |x| = 1.22c). At the gas W central b = -0.03 the expected net is **-4.8c per contract** before the +-10c wholesale noise of one morning; even the upper 95% bound (b = +1.08) gives only +10.1c, which one morning of wholesale noise swamps.
- Power: with the real 4.5 h noise (0.72-0.90c on gas) and rms x 1.6c, the idea's MDE formula gives 0.56-0.70 at n = 4, 0.30-0.37 at n = 14, 0.23-0.29 at n = 24, against a 0.33 break-even. At n = 14 SUPPORT is barely reachable for gas; diesel M (s_e 1.5c) never.

## What the idea's rules say next, and caveats
- KILL needs n = 14 (b_hat <= 0.05 or upper bound < 0.20): the b_hat clause already holds on gas W, gas M and diesel (V1), but n = 4 cannot fire it. The upper-bound clause does not hold on the gas legs (+0.76 to +1.08), so the earlier kill date is not pre-empted. Hard stop 2027-01-19 stands.
- 12-20 and 12-21 gas x use D frames 00:37Z and 00:01Z (no later two-sided crossing), 4-5 h before the close, and A for those mornings is the second-hand AAA page value. A for 12-22 to 12-24 is a bracket midpoint (+-0.25c); this does not change a sign statement (see P4's sensitivity table in `p4-overreact-828-datum-2026-12-23.md`).
- The publication clock is the state-book frame grid (12-20 08:46Z, 12-21 08:59Z, 12-22 08:32Z, 12-23 08:35Z); publication is only bounded to a 30-minute frame. V2 uses the frame before as "pre", so V2's pre point is 08:02-08:28Z, not 07:30Z.
- Noise windows are overlapping and include real wholesale moves; effective n is much smaller than the window counts.
- The results reproduce the P4 datum note (gas M 0.00, gas W -0.03, diesel M -0.06, diesel W -1.26 on V1, S2 +4.6c / -23.3c / -40.3c); the noise sd differs slightly (0.90 vs 0.99 for gas W) because the control-window rule here excludes windows touching 07:30-10:00Z.
- Not done: 12-24 outcome (frames do not exist yet), a wholesale-controlled slope (n too small; only a sign table), any trade built on the print (the ledger only learns p after the 15:00Z settlement), a Holiday check (12-25 excluded ex ante).
