# P6 shoulder-NO re-measured on five recorded days, plus the metals line of the markout brief (2026-12-31 ~15:00Z)

Quant P6, bell C, claim quant:P6:2026123114. A measurement, no bot built or seated, nothing registered new. Outputs are
filed beside it in `research/notes/code/*.out.txt` (names below); every number here is read from those files.

## 1. The one in-mandate lead, cell.py again (`--tried 13`, placebo KXWTI)
`p6_shoulder_cell_tried13_2026-12-31.out.txt`: **"positive but not told apart from luck: +6.17c over 41 close days, t 1.46
(bar 2.0)"**, unchanged from the 12-30 and 12-31 00:xx runs (no new candle close days in the window). Per series: gold
+4.26c (29 events, t 0.76, 3 losing, worst -84.0c), silver +7.34c (28 events, t 1.48, 2 losing); WTI placebo +2.09c (t 0.37).
Mirror YES 75-90c -1.54c (t -0.27, 7 losing days): one-sided. Other horizons: 2 h -1.79c, 3 h -1.77c, **6 h +7.34c (t 2.65)**
(a look, not a lead: HO-P6-001 already says a failed hold-out closes it). Recorded books: still 2 events on 2 close days
(12-29 +14.1c, 12-30 KXGOLDD -88.7c). Entry-time table: size median 36 at 120 min (3 days), 0 at 90 (2 days), 272-1192 at 60-30.

## 2. The bot on the two-minute books (`backtest.py --mode fine --series KXGOLDD,KXSILVERD`)
`p6_shoulder_fine_slow_2026-12-31.out.txt`, `..._fast_...out.txt`. Both runs carry the engine's own caveat: 192 of 1320 ticks with
perps pre-date the perps-first fix (the file reads no perp, so it is not affected).
- slow clock (seated cadence): 1 close day, 1 taker fill, 6 contracts of 42 displayed, net +0.84; one tick later +0.60 (the
  fill was 1 tick dearer, +4.00c a contract). Verdict line: "positive on only 1 independent close day: not evidence yet (20+ wanted)".
- fast clock: 3 close days (2 won, 1 lost), 5 fills, 31 contracts of 2,257.22 displayed (the $6 market cap, by design), net -1.80,
  mean -0.6 a day, t -0.25; one tick later -0.77c a contract, -1.56 net. Verdict line: "LOSES on the recorded books: -1.8 over 3
  close days (mean -0.6 each)".
- Neither says anything about the cell. They say the fair (0.60 x mid) is circular and a seat's evidence is 1 to 3 days.

## 3. The metals line of `scripts/markout.py --brief` (12-27 to 12-31 14:46Z, 26,668 classified steps)
`p6_markout_brief_metals_2026-12-31.out.txt`. **No metals cell reaches the 6 days the verdict needs** (every row is "TOO FEW
DAYS", 3 to 5 of 6). Read as sign only: the aggressor's book (aggr, +600 s) is negative on KXGOLDD (-2.14c, 0/4 days), KXGOLDMON
(-2.53c, 0/3), KXGOLDW (-1.30c), KXGOLDDIRY (-2.05c), KXSILVERMON (-0.30c) and about flat on KXSILVERD (+0.07c, 1/4);
the two taker follow/fade books lose on gold and silver D/W/MON at about the same size (follow -2.50c, fade -0.60c on
KXGOLDD). The resting books are +0.10c (join, 2/4 days) and +0.60c (mk+1, 3/4 days) on KXGOLDD and -3.99c / -4.36c on KXSILVERD: a maker
on gold is the only row that is not clearly negative, and it is P8's lane. Nothing here is a lead; it confirms the 12-30 flow
markout (taker fade does not pay on a 1-2c ladder) with the fund's one comparable tool.

## What is not done and why
No new model was built: every taker route on the desk's ladders (centre lean, rung-fit basis, last-hour fav/longshot,
flow fade, 15-minute perp ref, ratio and pair reversion, lead-lag) is a measured null on file, and the one lead (above)
has its look registered (HO-P6-001) and cannot be run before the backfill completes (about 2027-01-01 12Z). Writing a
replacement for the circular fair now would be work that the hold-out can erase. Next, in order: 22:05Z the frozen
year-end scorer (`research/notes/code/p6_yearend_1231_score.py`, hourly until 7 prints PRESENT; raw `data/fine` is deleted
2 days after filing); `holdout.py run HO-P6-001` after 2027-01-01 12Z; the 15-minute platinum/palladium model stays closed.
