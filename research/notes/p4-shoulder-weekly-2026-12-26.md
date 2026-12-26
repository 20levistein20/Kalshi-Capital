# P4 shoulder (NO on 10-25c 'above' rungs, last hour): replication on the AAA WEEKLY ladders, 2026-12-26

Quant P4. Read-only. Script `research/notes/p4-shoulder-weekly-2026-12-26.py`, its output `...out.txt`, the four `cell.py` reports
`...h05-15.cell.md`, `...h15-3.cell.md`, `...pooled-h05-15.cell.md`, `...pooled-h15-3.cell.md`. Nothing tuned: band 10-25c, NO, spread <= 5c,
windows 0.5-1.5 h and 1.5-3 h, placebo KXWTI, fixed before the first run. Candle quotes (hourly closes, size unknown) throughout, except section 5.

## Bottom line
**The weekly ladders cannot confirm or refute the daily lead. A null here is no information, and so is the null we got.** Only 7 of 34 weekly events
have a tradable rung (NO, 10-25c, spread <= 5c) in the last hour, on 5 close days, and 4 of those 5 days are days the daily cell already counts, on the
same AAA print. The weekly adds one new close day. Pooling daily + weekly changes nothing (+8.45c t 2.79 on 55 days becomes +7.77c t 2.58 on 56).
Recorded frames hold no weekly rung in the band at all, and this checkout of `data/` has no near-close (fine) frames.

## 1. The pre-registered cells (cell.py, `--tried 4`)
Verdict lines, whole:
- Weekly, 0.5-1.5 h: **Verdict (pool by close day): not evidence yet: 5 close days, 20 needed.**
- Weekly, 1.5-3 h: **Verdict (pool by close day): not evidence yet: 4 close days, 20 needed.**

| cell | close days | events | net / day | t | losing days | mirror (YES 75-90c) |
|---|---|---|---|---|---|---|
| weekly NO 10-25c, 0.5-1.5 h | 5 | 7 | +0.60c | 0.06 | 1 (worst -38.7c a day) | 4 days, +12.46c, "t 4.88", 0 losing |
| weekly NO 10-25c, 1.5-3 h | 4 | 4 | -10.65c | -0.41 | 1 (-87.8c) | 5 days, +14.40c, "t 7.39", 0 losing |

By series, 0.5-1.5 h: KXAAAGASW 4 events, 6 rungs, -13.03c, t -0.53, one loss (2026-08-31, -86.85c); KXDIESELW 3 events, 3 rungs, +9.05c, 0 losses (its
"t 28.59" is 3 near-identical wins; ignore it). Placebo KXWTI: +1.55c, t 0.26, 31 events (as in PASSTHROUGH-420; no edge, as it should be).
Do not read the mirror's t of 4.88 or 7.39: four or five days with no losing day and a tiny spread. It does say the weekly mirror is not -2.37c as on
the dailies, but on n = 4 it neither supports nor contradicts "one-sided".

## 2. Pooled with the dailies, by close day
- 0.5-1.5 h: **Verdict (pool by close day): holds on candle quotes: +7.77c a contract, t 2.58, 4 losing of 56 close days, worst -86.8c, halves +8.78c / +6.75c. A lead to confirm on recorded books, not a seat on its own.**
- 1.5-3 h: **Verdict (pool by close day): holds on candle quotes: +7.37c a contract, t 2.52, 5 losing of 62 close days, worst -85.9c, halves +10.47c / +4.27c. A lead to confirm on recorded books, not a seat on its own.**

This is not a second sample. The weekly and the daily that close on the same Monday 04:59Z settle on one AAA print (checked in `panel.prints`: same `v` and
same close for KXAAAGASW/D 08-31, 09-14, 11-09 and KXDIESELW/D 08-31, 11-09). Of the 5 weekly close days in the cell, 4 are also daily cell days; the only
weekly-only day is 2026-09-28 (+10.31c). Daily alone 55 days +8.45c t 2.79; daily + weekly 56 days +7.77c t 2.58. The one thing the weekly adds is the
2026-08-31 gas-weekly loss (-86.85c), a loss day the daily cell did not have (the daily gas had no rung in the band that day; the daily diesel made +16.96c).
So the weekly's only real contribution to the pool is one losing event, and the pool's t falls from 2.79 to 2.58.
Within the pooled run the 1.5-3 h row for KXAAAGASD alone is +4.70c, t 0.94, 4 losing events (daily gas is weaker earlier in the day; diesel +10.38c, t 4.08).

## 3. Minimum detectable effect; would a null count?
Day-level sd of the daily cell: 22.4c (a 5% chance of an -85c loss against +15c wins). One-sided alpha 0.05, power 0.80, t critical value with n-1 d.f.:

| n | what it is | MDE | power to detect the daily +8.45c |
|---|---|---|---|
| 5 | the weekly close days we have | 29.8c | 10% |
| 7 | the weekly events we have | 23.6c | 17% |
| 17 | ceiling: every event of ONE weekly series has a rung | 14.1c | 42% |
| 34 | ceiling: both weekly series, and they share prints so they are not 34 draws | 9.8c | 69% |

Counting instead of averaging: the trade loses only when the rung hits. Daily YES hit rate 0.044 against a mid of 0.157. To reject "hit rate = mid" at 5%
one needs at least 18 events with zero hits (0.843^18 = 0.047), so with 7 or 17 events no outcome rejects it; at 34 events power is 55%, at 60 events 88%. The weekly
sample has 1 hit in 7 events, a likelihood ratio of 0.60 for "daily claim" against "priced fairly": nothing. **A null on the weeklies is no information, not a
failure to replicate.** It would only become evidence of failure if the weekly ladders produced about 60 events with a rung in the band, which at the
observed 7 of 34 (about 20%) means about 300 weekly events: years, not weeks. Even a positive weekly would not have been strong support: the MDE of 24-30c is
three times the claimed 8.45c, so only a lucky draw could have shown it.

## 4. Is the weekly ladder tradable in the last hour?
Hourly candle closes (size unknown), 34 weekly events (17 gas, 17 diesel; 2026-08-24 to 12-14):
- Window 0.5-1.5 h: 30 of 34 events have a two-sided quote on some rung, but the median is **2 quoted rungs out of 15 listed** (max 9). 55% of the quoted rungs
  sit at <10c or >=90c (decided). **8 events have a rung in 10-25c, 7 of them with spread <= 5c** (gas 4 of 17, diesel 3 of 17); 10 band rungs in all, 9 with spread <= 5c.
  Band spreads: median 3c, mean 3.8c, max 12c. So where a rung exists it is tight, the problem is that there is almost never one.
- Window 1.5-3 h: 4 events with a tradable rung; band spreads median 6c, 50% above 5c (diesel weekly: 5 of 6 band rungs wider than 5c, spreads up to 34c).
- For scale the dailies in the same window: 66 of 239 events (28%) have a tradable rung, 102 band rungs, median spread 4c, 33% above 5c.
So the weekly last-hour ladder is tradable on about 20% of events (7 of 34), one rung each at about 3c spread, and not at all for diesel in the 1.5-3 h window.
Capacity is about one weekly bet every 5 weeks per series pair; the displayed size is unknown on candles.

## 5. Recorded frames only
`panel.frames(data, fine=True)` yielded 326 frames, 2026-12-19 23:36Z to 2026-12-26 21:54Z, **0 of them fine frames**. `data/fine` does not exist in this checkout and
`scripts/status.py` prints "near-close frames: 0 days". The note that fine frames exist from 2026-12-26 13:30Z could not be reproduced from the synced data (the data
checkout is the 21:55Z ledger commit); the "last 1.5 h" is therefore the ordinary 30-minute frames, about three per event, and the minute of an entry cannot be named.
- Weekly: 4 events seen (2 each), 2 closed (the 12-21 pair), 0 with a two-sided quote at 10-25c in the last 1.5 h. **No weekly rung is NO-able in the band on recorded books.**
- Daily: 16 events seen, 3 with a 10-25c rung with spread <= 5c, all KXAAAGASD (12-23, 12-24, 12-25), 4 frame observations; displayed NO size 1,012 to 2,030
  contracts (median 1,093). KXDIESELD: none. This is the same recorded sample PASSTHROUGH-420 quotes (1,134 displayed). It shows the quote and size exist on the daily
  ladder; it says nothing about whether the cell pays.

## What I could not reproduce, and caveats
- Fine frames (section 5) as above.
- The daily-only numbers reproduce PASSTHROUGH-420's: +8.45c, t 2.79, 55 days (script, section 2c), and the pooled run's daily rows match (gas 39 events +9.10c, diesel 27 events +9.16c).
- `--tried`: I passed 4 for the two pre-registered windows and 5 and 6 for the two pooled runs. Honestly the cells looked at in this task are 6 (two windows weekly,
  two pooled, and the mirror of each), on top of whatever the daily cell already cost (PASSTHROUGH-420's own note puts the honest count at 170-500).
  cell.py prints the same count it is given and does not adjust t for it. The pooled t of 2.58 is not a multiple-comparison-adjusted number.
- History frames end 2026-12-19, so the 12-21 weekly (recorded) is scored only in the recorded-books section, and it had no band rung.
- Weekly candle quotes are one closing quote an hour; "2 quoted rungs" may be thin because a rung with no trade that hour has no candle, not because it is unquoted live.
