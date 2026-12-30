# P8 maker-markout re-run on the full ledger window (2026-12-30 ~06:15Z). MEASUREMENT ONLY, no edge claimed

Paper only; read-only on `data/`; the three scripts are NOT edited and were run as they are. Frames in the ledger run 2026-12-27 00:29Z .. 2026-12-30 06:05Z (last frame ts 1798610756). The 12-29 22:00Z closes (Brent, gold, natgas, silver, copper) and the 12-29 23:30Z WTI close ARE in; the 12-30 22:00Z closes are NOT recorded yet (it is 06:15Z on 12-30), so the only "12-30 close day" in any study is the 12-30 04:59Z KXAAAGASD / KXDIESELD close.

## What I ran (nothing edited; one non-default argument)

| script | command | output |
|---|---|---|
| (1) print markout | `python3 -I research/notes/p8-ladder-printmarkout-2026-12-29.py --start 1798329600` | `p8-ladder-printmarkout-2026-12-30.out.txt` |
| (2) quote-state flicker | `python3 -I research/notes/p8-quote-state-flicker-2026-12-29.py` | `p8-quote-state-flicker-2026-12-30.out.txt` |
| (3) print follow | `python3 -I research/notes/p8-print-follow-2026-12-29.py` | `p8-print-follow-2026-12-30.out.txt` |

- Only change: script (1) defaults to `--start` 2026-12-28 19:00Z, which would drop the 12-27 AAA/diesel close; I passed `--start 1798329600` (2026-12-27 00:00Z), the same argument the earlier `-rerun` used. No file copy was needed (the date window is a command-line argument in all three). The default-start run is kept as `p8-ladder-printmarkout-2026-12-30.defaultstart.out.txt` (AAAGASD and DIESELD then have 2 close days, net_evt -0.86 and +0.20; the rest identical).
- Scripts (2) and (3) already read from 12-27 / 12-26 by default; their frames start 12-27 01:59Z / 12-26 00:23Z.
- Each script was run twice: stdout byte-identical. Exit code 0 and empty stderr on all. No field changed shape; `pv` rows are read by script (3) as before.
- Extra (not asked): script (1) with `--series` extended by KXCOPPERD (copper is not in its default SERIES): `p8-ladder-printmarkout-2026-12-30.with-copper.out.txt`. The other nine series' verdict lines are identical in it.
- "12-29 orig" below = the original `.out.txt` (frames to 12-29 02:50Z, one close day for the daily metals). "12-29 rerun" = `p8-ladder-printmarkout-2026-12-29-rerun.out.txt` (frames to 12-29 15:37Z).

## Counts that matter (the unit is the close day; fills and steps are not independent)

| study | 12-29 | 12-30 run | looks printed |
|---|---|---|---|
| (1) print markout | orig: 2 close days with a usable step (12-28, 12-29), 6 events; rerun: 3 days (12-27..12-29), 12 events | **4 close days** (12-27, 12-28, 12-29, 12-30), 18 events (20 with copper). Brent, gold, natgas, silver, copper: **2 close days** each (12-28, 12-29); AAAGASD, DIESELD: 4 | `looks=135` (150 with copper); cells with \|t_day\|>=3 on >=10 close days: 0 of 108 |
| (2) flicker | 2 close days (12-27, 12-28), 8 events | **4 close days** (12-27..12-30), 16 events (natgas, Brent, gold, silver 2 each; AAAGASD, DIESELD 4 each; WTI 0, all rungs one-sided) | `LOOKS: 302` (262 before) |
| (3) print follow | 3 close days, 17 events, 1,730 classified steps (per the P8 NOTES line; its own output: 34 pooled observations) | **4 close days** (12-27..12-30), 19 events, 1,819 classified steps, 38 pooled observations | `looks = 130` |

Every script says it needs 10 close days (script 3 needs 5 for an interval); none has them.

## The table: 10-minute maker markout, script (1), `all<3h` bucket, h = 10 min

`markout` = mean per-step markout in cents (half-spread included, maker fee 0 on these series); `net_evt` is the event-mean the verdict line quotes. steps/days/events = the cell's `steps` (uncensored), `n_day`, `n_evt`. Verdict text is the script's own line.

| series | 12-29 orig: steps/days/events, markout | 12-29 rerun: markout (days) | 12-30 run: steps/days/events, markout | 12-30 run verdict line, exactly as printed |
|---|---|---|---|---|
| KXBRENTD (Brent) | 71 / 1 / 1, -2.20 | -2.20 (1) | 118 / 2 / 2, **-2.60** | `KXBRENTD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -2.70 c, t_day -5.37, n_day=2, n_evt=2, steps=118)` |
| KXGOLDD (gold) | 117 / 1 / 1, -0.62 | -0.62 (1) | 214 / 2 / 2, **-1.23** | `KXGOLDD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -1.29 c, t_day -1.91, n_day=2, n_evt=2, steps=214)` |
| KXNATGASD (natgas) | 158 / 1 / 1, -3.54 | -3.54 (1) | 319 / 2 / 2, **-3.58** | `KXNATGASD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -3.58 c, t_day -97.17, n_day=2, n_evt=2, steps=319)` |
| KXSILVERD (silver) | 49 / 1 / 1, -0.20 | -0.20 (1) | 69 / 2 / 2, **-0.28** | `KXSILVERD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -0.33 c, t_day -2.66, n_day=2, n_evt=2, steps=69)` |
| KXAAAGASD (AAA gas) | 28 / 1 / 1, -5.79 | -0.69 (3) | 288 / 4 / 4, **-0.49** | `KXAAAGASD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -0.33 c, t_day -0.53, n_day=4, n_evt=4, steps=288)` |
| KXDIESELD (diesel) | 11 / 1 / 1, +1.68 | +2.17 (3) | 116 / 4 / 4, **+1.78** | `KXDIESELD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt +1.74 c, t_day +1.80, n_day=4, n_evt=4, steps=116)` |
| KXWTI (WTI) | 0 / 0 / 0, nan | nan | 0 / 0 / 0, nan | `KXWTI: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt nan c, t_day nan, n_day=0, n_evt=0, steps=0)` |
| KXCOPPERD (copper; with-copper run only, not in the original) | not in original | not in rerun | 63 / 2 / 2, **-0.98** | `KXCOPPERD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -1.00 c, t_day -2.63, n_day=2, n_evt=2, steps=63)` |
| KXAAAGASW (weekly) | 0 / 0 / 0, nan | +0.50 (1) | 1 / 1 / 1, +0.50 | `KXAAAGASW: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt +0.50 c, t_day nan, n_day=1, n_evt=1, steps=1)` |
| KXDIESELW (weekly) | 0 / 0 / 0, nan | +0.44 (1) | 9 / 1 / 1, +0.44 | `KXDIESELW: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt +0.44 c, t_day nan, n_day=1, n_evt=1, steps=9)` |

All ten verdicts: NOT TOLD APART FROM ZERO. Close days per series are 1-2 for the weekly series and the 22:00Z metals/natgas/Brent/copper, 4 for AAAGASD/DIESELD, 0 for WTI.

## Script (2) flicker and script (3) print follow, same window (these two print no 10-minute maker markout and no `NOT TOLD APART FROM ZERO` string)

- **(2) flicker**: measurement only, no verdict line and no per-series markout. Its nearest quantity is T3b, pooled across series only (post-only quote at the trailing median, "filled" = the opposite touch crossed it at t+1; mid change signed for the maker, cents, pooled/event-mean; h=1,2,3 frames = about 2/4/6 min): bid, last hour, h=3: 12-29 orig -8.23/-7.58 (48 fills, 7 events) -> 12-30 run -5.21/-5.20 (93 fills, 15 events); bid, 1-3 h, h=3: -4.90/-3.16 (205, 8) -> -4.60/-2.20 (236, 15); ask, last hour, h=3: -4.67/-3.31 (49, 7) -> -5.91/-3.72 (96, 14); ask, 1-3 h, h=3: -3.76/-3.46 (186, 7) -> -3.89/-2.89 (286, 13). Every one of these rows is negative for the maker in both runs. 4 close days, `LOOKS: 302`.
- **(3) print follow** (a taker who follows the aggressor, not a maker; its verdict word is `UNPROVEN`, with `interval n/a: too few days`). Pool, entry t, mean net cents after fees (12-29 orig -> 12-30 run): **2 min -7.30 -> -6.79; 6 min -6.88 -> -6.38; 10 min -5.84 -> -5.42; 20 min -3.33 -> -3.19** (n_obs 34 -> 38, close days 3 -> 4, events 17 -> 19). Entry t+1 pool, same horizons: -5.78/-6.54/-6.72/-5.01 -> -5.43/-6.07/-6.24/-4.70. Script's own line: `Pool, all 10 cells: mean net from -7.50c to -3.19c; every pool cell is below zero: True.` and `(unit, horizon) pairs that SURVIVE the placebo screen as defined in the design: 0 of 45.` `looks = 130`.

## Positive 10-minute maker markout whose verdict is not `NOT TOLD APART FROM ZERO`

None. Positive 10-minute maker markouts in script (1): KXDIESELD +1.78c, KXAAAGASW +0.50c (1 step), KXDIESELW +0.44c; all three verdict lines read `NOT TOLD APART FROM ZERO`, so none qualifies.

Separate, NOT a maker markout, listed because its verdict string is not the null one: script (3) prints for the taker follower in KXSILVERD, entry t, h = 10 min, a positive point estimate:
`KXSILVERD: UNPROVEN (point estimate positive; interval n/a: too few days).  n_obs 4, n_evt 2, n_day 2; entry t h=10 mean +2.86c (gross +4.25, fees 1.39), CI n/a: too few days, p_rand 0.035, cross-series -0.01c (n 4); entry t+1 h=10 -1.44c; hold-to-close entry t -0.43c (n_obs 4, n_day 2, p_rand 0.480)`. The script's own PLAIN STATEMENT: "No (unit, horizon) pair survives the placebo screen ... the cells are UNPROVEN, and none is a measured null". It is 4 observations on 2 close days, one of 90 cells and the script expects about 4.5 of 90 to clear its placebo by chance; it is the same cell as in the 12-29 run (+2.86c, p_rand 0.040 then).

## Things that looked wrong or stale (reported, not fixed)

1. `t_day` on 2 clusters is not a statistic: natgas -97.17, Brent -5.37, gold -1.91, silver -2.66 come from 2 days. The script's rule needs >=10 days, so the verdicts are right by that rule, but do not read the t's.
2. Script (1)'s hard-coded CAVEATS are stale: "Every series has n_evt = 1 and n_day = 1 in the recorded window (3 close days overall, 12 events)" and "Coverage is 2-3 days ... from 2026-12-28 19:00Z" are false in this run (2-4 days; 18 events; `--start` 12-27). Script (3)'s printed caveats use live counts.
3. Script (1) gets zero usable KXWTI steps (census: 304 steps in `>3h/post`, 59 two-minute steps all one-sided, 0 classified) while script (3) classifies 241 WTI steps on 12-29 (1 close day). My reading, not tested here: script (3) keys the window on the settle instant (WTI settles 4 h before its stated close), script (1) on the close.
4. Script (3): `p_rand` values moved slightly with identical `n_obs` (e.g. Brent entry t h=10 0.350 -> 0.330, silver 0.040 -> 0.035) between the 12-29 and 12-30 outputs; cause not investigated (the placebo draws probably use the whole step pool, which grew).
5. Gain between the 12-29 rerun (15:37Z) and now for Brent, gold, natgas, silver is the 12-29 22:00Z close only (2nd day); the maker markouts in cents moved by -0.4 / -0.6 / -0.04 / -0.08 and stay negative. AAAGASD and DIESELD gained the 12-30 04:59Z close (4th day).
6. Anything beyond each script's own verdict line (e.g. what the negative cents "mean" for MAKER-820) is not drawn here.

## Files

- `/home/claude/kalshi-capital/research/notes/p8-ladder-printmarkout-2026-12-30.out.txt` (+ `.defaultstart.out.txt`, `.with-copper.out.txt`)
- `/home/claude/kalshi-capital/research/notes/p8-quote-state-flicker-2026-12-30.out.txt`
- `/home/claude/kalshi-capital/research/notes/p8-print-follow-2026-12-30.out.txt`
- `/home/claude/kalshi-capital/research/notes/p8-maker-markout-rerun-2026-12-30.md` (this file)
