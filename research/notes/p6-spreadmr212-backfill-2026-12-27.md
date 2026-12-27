# SPREADMR-212 on the whole perp-candle archive: the Thursday-halt fade does not survive the Thursdays it had not seen (P6 quant, 2026-12-27)

**Question.** SPREADMR-212 (platinum/palladium ln-ratio fade after the weekly Thursday 3-5 AM ET halt) was found on 4 Thursdays (11-26 .. 12-17) because the candle cache held only 30 days. The permanent archive (`engine.panel.perp_candles`) now holds both legs from 2026-09-23 (1,577 / 1,578 hourly candles). So the same rule can be scored on Thursdays the idea never saw.

**Rule: unchanged** from `research/notes/spreadmr211_forward.py` (|m| >= 30 bps at 11:00Z vs 08:00Z, fade, enter 11:00Z, exit 15:00Z, wall 54.5 bps). One added mapping, disclosed: the halt is 3-5 AM **ET**, so before the US clock change (2026-11-01) the same rule sits one UTC hour earlier (hole 08,09; pre 07; entry 10; exit 14). I added it after the first run showed 7 early Thursdays as VOID (hole at the wrong UTC hours); I saw voids, not P&L, when I did. No threshold, hour count or leg was tuned. Script `research/notes/code/p6_spreadmr212_backfill.py`, output `.out.txt` (python3 -I, stdlib + engine.panel, read-only, 3 s).

**Result (fade gross, bps of one leg's notional; wall 54.5).**

| group | n qualifying | mean gross | net of wall | gross>0 | gross>wall |
|---|---|---|---|---|---|
| A, the 4 it was found on | 4 | +145.5 | +91.0 | 4/4 | 4/4 |
| B, 11-19 (UTC rule, after DST, before the idea) | 1 | -92.9 | -147.4 | 0/1 | 0/1 |
| D, 10-01 .. 10-29 under the ET-clock map | 5 | -61.5 | -116.0 | 1/5 | 1/5 |
| **B+D, everything the idea had not seen** | **6** | **-66.7** | **-121.2** | **1/6** | **1/6** |
| pooled A+B+D | 10 | +18.2 | -36.3 | 5/10 | 5/10 |

- Out-of-sample sign test (gross > 0): 1 of 6, one-sided p 0.98 for "fade pays"; mean t -2.25 (wrong sign). Bootstrap 10th percentile of the pooled mean NET, seed 212: -85.6 bps.
- Placebo, same clock hours on 31 ordinary non-Thursday weekday episodes with |m| >= 30: +1.8 bps gross (t +0.08), 10/31 clear the wall. Thursday halts do move more (mean |m| 68.8 bps over 11 episodes vs 49.7), but the move after the reopen is not reliably reversed.
- Void dates, logged not counted: 09-24 (palladium hole only one hour), 11-05 (hole only the 10:00Z hour, first Thursday after the clock change), 12-24 (holiday schedule, hole 10:00Z only). 12-24 was the only "forward" Thursday so far and it is void, so formal forward n = 0.
- Worst cases for the idea: 11-12 (no signal, but the ratio then moved +178 bps against a fade) and 10-29 (-145 bps).

**Reading.** The first four Thursdays were all the same sign; the other six are almost all the opposite sign. With 10 episodes the pooled mean is under the wall and the bootstrap lower bound is far below zero, which is the pre-declared "n >= 10: no seat request unless ... bootstrap 10th percentile of the pooled mean net above 0" test, failed. This is a post-hoc extension, not the pre-registered forward test (forward n is 0), so I record it as the cause of death, not as a replacement for the 12-31 / 01-07 forward Thursdays. Cheap to keep running the forward script; no seat is requested and none would be defensible: the wall is 54.5 bps and dust capacity (~$2-3k per leg) was already the idea's own stated ceiling.

**What this does not say.** Nothing about the mechanism on the 4 in-sample days; nothing about spreads at the first post-reopen tick (candles only); the DST map is a reading of Kalshi's stated 3-5 AM ET window and the candle holes, checked on 7 Thursdays only.

**Why this matters for the desk.** It removes the one remaining "lead" in the desk's open list that had a numerical in-sample edge (+145 bps), and it is an example of the archive converting a 4-sample story into 10 episodes in one command.
