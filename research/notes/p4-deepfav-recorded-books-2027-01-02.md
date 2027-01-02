# P4 deep-favourite NO on recorded books: size, P4-07 / P4-08 overlap, band swings (Quant P4, 2027-01-02)

Script `research/notes/p4-deepfav-recorded-books-2027-01-02.py` (11 s, read-only on `data/`), output
`...out.txt`. Re-run: `python3 research/notes/p4-deepfav-recorded-books-2027-01-02.py`.

## Question (trader's request 2)
(a) How often does a deep AAA / diesel rung (YES mid 1-10c, and 1-4c) show 77+ contracts on the side a NO taker hits,
0.25-1.9 h before the close, and what does a $20 cap allow? (b) Do P4-07's and P4-08's cells both have a rung on the
same event, and how often does a rung leave the 1-10c band between two frames? (c) Seated P4-08 file through
`backtest.py --mode fine`, and `late.py`.

## Method
- **Field.** A NO taker buys at `1 - yb` and gets `ybs`, the size of the best YES bid (`engine/fetch.py`: `na = 1 - yb`
  with `nas = ybs`; both bot files say "contracts bid for YES = contracts offered as NO"). Check against the ledger: P4-08's
  fill (77 NO on >3.340 at 0.97, 03:09:11Z) sits on a book `yb 0.03 / ya 0.04`, **`ybs` 2,032** (1,052 two minutes earlier).
  `yas` was 2,050, so the fill was against `ybs`, and the bot took 3.8% of what was shown.
- **Data.** `panel.frames(data, start=2026-12-26 13:00Z, fine=True)`: recorded 30-minute full frames and two-minute near-close
  frames, KXAAAGASD and KXDIESELD, 7 close days (12-27 to 01-02), 7 events a series. No hold-out reader. Rung = a two-sided
  quote, spread <= 5c, mid in the band, horizon in [lo, hi). Each row says how many rungs, events and close days (UTC)
  stand behind it; nested rungs of an event are ONE bet, the two series of one close day ONE day.
- **Bots' own tests** (file PARAMS + `pods/P4/overrides.json`: P4-07 cap $37, P4-08 cap $20): the file's `rung_row`, edge and
  price tests, the best-edge rung, qty = min(floor(cap / (NO ask + fee)), floor(fill_frac x displayed)).
  Live the bots act on **slow ticks** (P4-08's fill was on the 03:09:11Z full frame; ticks 03:09, 03:40, 04:11, 04:42: 3 to 4 looks an
  AAA event in its window, P4-07's 0.5-1.25 h window 1 to 2), so both the two-minute and the slow-tick view are given.

## (a) Displayed size at the NO-taker side, KXAAAGASD
Every two-minute frame, two-sided quote, spread <= 5c. n = rung-frames (heavily autocorrelated).

| YES mid | horizon | n | rungs | events | days | median | p10 | p25 | >=20 | >=77 | >=257 | NO ask min / med / max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-10c | 0.25-0.75 h | 124 | 12 | 7 | 7 | 3,063 | 639 | 1,956 | 95.2% | 94.4% | 92.7% | 0.91 / 0.97 / 0.99 |
| 1-10c | 0.75-1.25 h | 124 | 9 | 7 | 7 | 3,023 | 1,047 | 1,109 | 100% | 100% | 98.4% | 0.93 / 0.97 / 0.99 |
| 1-10c | 1.25-1.9 h | 158 | 10 | 7 | 7 | 3,011 | 224 | 1,001 | 98.7% | 94.3% | 88.0% | 0.93 / 0.96 / 0.99 |
| 1-10c | 0.25-1.9 h | 406 | 13 | 7 | 7 | 3,028 | 500 | 1,104 | 98.0% | 96.1% | 92.6% | 0.91 / 0.97 / 0.99 |
| 1-4c | 0.25-0.75 h | 79 | 9 | 6 | 6 | 3,107 | 1,645 | 2,530 | 100% | 100% | 98.7% | 0.97 / 0.97 / 0.99 |
| 1-4c | 0.75-1.25 h | 83 | 7 | 6 | 6 | 3,082 | 1,078 | 1,108 | 100% | 100% | 100% | 0.97 / 0.97 / 0.99 |
| 1-4c | 1.25-1.9 h | 77 | 9 | 7 | 7 | 2,032 | 279 | 602 | 100% | 96.1% | 92.2% | 0.97 / 0.98 / 0.99 |
| 1-4c | 0.25-1.9 h | 239 | 11 | 7 | 7 | 3,082 | 602 | 1,106 | 100% | 98.7% | 97.1% | 0.97 / 0.97 / 0.99 |

Slow ticks only (what the bot sees live): 1-10c 0.25-1.9 h n 26 rung-ticks on 11 rungs, 7 events: median 2,554, p10 196,
>=77 96.2%; 1-4c n 17 on 8 rungs, 5 events: median 3,001, p10 848, >=77 100%. Per event (the bet): every one of the 7 AAA
events had a 1-10c rung with displayed size >= 257 in each horizon; for 1-4c, 6 of 7 events in 0.25-0.75 h and 0.75-1.25 h
(the 7th event had no 1-4c two-sided rung then), 7 of 7 at 1.25-1.9 h. Restricted to rungs the P4-08 file passes
(edge >= 0.004, so YES bid >= 2c): 309 rung-frames, median 3,028, >=77 94.8%, >=257 91.3%, NO ask 0.91-0.98.

**KXDIESELD** (P4-08 does not trade it; same cell): 1-10c 0.25-1.9 h n 553 on 15 rungs, 7 events, 7 days, median 1,285,
p10 1,000, 100% >= 77, NO ask 0.95 / 0.98 / 0.99; 1-4c n 452, median 1,800, p10 1,000, 100% >= 77.
Every horizon is the same (p10 = 1,000, a standing 1,000-lot bid); slow ticks the same (37 rung-ticks, 100%).

**What it means for the quantity.** Fee included, a $20 cap buys **20 lots** at a NO ask of 0.95-0.99 (22 at 0.90); under the
0.3-rule that needs a displayed size >= 67 (the broker's own limit, 0.5 x displayed, is never the binding one). The old $75
cap gave 77 lots at 0.97 and needed >= 257 displayed. On the rungs the file passes in 0.25-1.9 h: qty at $20 median 20,
p10 20, **97.1% of rung-frames reach 20 lots, 2.9% get fewer, 0.3% get 0**; at $75: median 77, 91.3% reach the cap-lots.
So the size of one (77) is not a size finding: the cap set it, and the book had about 26x that on show (2,032 at the fill). Size is
not the binding constraint on AAA or diesel deep rungs in this sample; the $20 cap is, at about 0.7% of the displayed lots.
For contrast, P4-07's 10-25c cell is thin: n 44 rung-frames, 3 events, median 106 displayed, p10 50, 68% >= 77; the 01-01
pick had 50 displayed (20 lots, size-bound), the 01-02 pick 86 (34 lots: the live fill).

## (b) Overlap
P4-07's cell: YES mid 10-25c, spread <= 5c, 0.5-1.25 h, AAA and diesel. P4-08's cell: 1-10c, spread <= 5c, 0.25-1.9 h, AAA only.
A rung "in the cell" = the file's own rung test passes.

| unit (n) | 07 only | 08 only | both | neither |
|---|---|---|---|---|
| AAA events (7), any two-minute frame | 0 | 3 | 3 | 1 |
| AAA events (7), slow ticks only | 0 | 3 | 3 | 1 |
| close days (7; 07 = AAA or diesel that day, 08 = AAA) | 0 | 3 | 3 | 1 |
| diesel events (7), P4-08's cell as if it traded it | 0 | 6 | 0 | 1 |

So 08's cell has a rung on 6 of 7 AAA days; 07's on 3 of 7 (12-29, 01-01, 01-02), and **on every one of those 3 days 08 had one
too**. Diesel has no two-sided rung with a mid in 10-25c at all in 0.5-1.25 h (B5: 0 of 470 two-sided rung-frames; 252 sit at 1-10c, 28 at 25-75c, 190 at
75c+), so P4-07's diesel leg is empty. At the same two-minute frame both cells are met in 24% of the frames of 0.5-1.25 h (07 in
27%, 08 in 83%), on 2 of 7 events. "Most days" holds for 08, not for the pair: both on 3 of 7 days.

The 3 events with both, rungs each bot would take FIRST on slow ticks, sizes as recorded, caps $37 / $20:

| event | print | 07 rung (h, YES bid/ask, displayed, lots, $) | 08 rung | print above max K loses both | between the strikes |
|---|---|---|---|---|---|
| 12-29 | 3.329 | 0.66 h, 0.10/0.11, 1,154, 40, $36.26 (K 3.330) | 1.69 h, 0.05/0.06, 2,108, 20, $19.07 (K 3.330) | -$55.33 | **same strike**: one bet twice |
| 01-01 | 3.334 | 0.78 h, 0.13/0.18, 50, 20, $17.56 (K 3.335) | 1.82 h, 0.04/0.05, 3,037, 20, $19.26 (K 3.340) | -$36.82 | -$17.56 (07 only) |
| 01-02 | not settled | 0.79 h, 0.17/0.18, 86, 34, $28.56 (K 3.335) | 1.83 h, 0.03/0.04, 2,032, 20, $19.45 (K 3.340) | -$48.01 | -$28.56 (07 only) |

Strikes are always nested ('greater' rungs): the deep rung is the higher strike, a print above it loses both, a print between loses
07 only. On 12-29 both bots would sit on the SAME rung (it was 5c at 1.7 h and 10.5c at 0.7 h). **Worst case at the caps: $37 + $20 = $57
an event** (0.057% of the desk's ~$100k), against the 01-02 live book's $102.92 at the old $75 cap. Prints 3.329 and 3.334: all
wins. Stakes include fee; the desk book's $28.22 for 07 excludes its $0.34 fee.

**Swings.** Steps starting inside 1-10c (spread <= 5c) in 0.25-1.9 h, to the next recorded frame (<= 4 min):

| unit | steps | leave the band next frame |
|---|---|---|
| AAA, every 1-10c rung | 397 (7 events) | 10 = 2.5%: 2 mid above 10c, 8 the YES bid gone (all 8 started at a 1c bid = NO ask 0.99, which fails the file's edge test: C1b) |
| AAA, rungs the file passes | 301 (6 events) | **2 = 0.7%**, both to a mid above 10c (12-29, 01-02) |
| diesel, 1-10c / passing | 541 / 271 | 5 = 0.9% (side gone) / 0 |
| AAA, P4-07's 10-25c band, 0.5-1.25 h | 42 (3 events) | 2 = 4.8%: one +12c in 2 min (01-01, 3.335, 03:52Z, 0.205 -> 0.325), one spread > 5c |

From a 1-10c start the mid rose >= 5c within 10 min in 3 of 406 AAA rung-frames inside the window, >= 10c in 0, >= 15c in 0 (to the
close: 8, 1, 0; the one +10c is 27JAN01 3.335 from 0.055 at 04:36:50Z, past the window); diesel 0 of 553. **The "5c -> 27c within
minutes" swing is not in the recorded near-close frames.** On the 30-minute full frames (every hour to the close) one
pair of 550 that start <= 10c ends >= 20c (12-29 14:05Z 3.340: 0.045 -> 0.200, 14.9 h out). It may have lived between two frames
(under two minutes) or in a book the frames do not keep; I cannot tell which. What the record does show on 01-01 is the centre rung
3.335 sliding 0.73 -> 0.04/0.08 -> 0.13/0.17 across 02:00-04:50Z with mostly 1 to 200 lots displayed (a few 1,000-lot frames): the rung
that changes band is the thin one next to the centre; the deep 3.340 rung went 0.05 -> 0.02/0.03 on mostly 1,000-3,000 lots (once 73, at 03:31Z).

## (c) The replay and the live ledger
`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_deepfav_no.py --mode fine --series KXAAAGASD` (params from overrides: cap $20; the
run rewrites the tool's own `research/backtests/p4_aaa_deepfav_no.json`):
```
taker fills 6: 121 contracts got of 14517.5 displayed at the fill (1%), median displayed 3011, 0 fills under 5 contracts
one tick later (the same 6 taker orders as market orders at each market's next recorded row, median 120 s after the quote they took): 6 at the same price, 0 cheaper, 0 dearer, 0 with no quote left on that side and taken out of the result; +0.00c a contract over 121 contracts (-0.00 dollars). Bets by close day one tick later: 5 (5 won, 0 lost), net 4.52, mean 0.9, worst 0.55, best 1.37, t 6.64, best is 30% of the profit. Live, a quote is 10 to 100 s old when the bot decides (a tick scans the ladders for about 90 s and the bots run at its end), so a real fill lies between the table above and this line. Fees as booked, the size shown a tick later not checked
verdict (unit: close day): positive on only 5 independent close days: not evidence yet (20+ wanted)  [one tick later: net 4.52, t 6.64 on 5 close days]
```
(Six fills of about 20 lots on six events, one still open; 5 won 0 lost.) `python3 scripts/late.py --bot P4-08 --days 7`:
```
P4-08: 1 taker fills, 1 with a row of the market within 200 s after (median 120 s): 1 at the same price, 0 cheaper, 0 dearer, 0 with no quote left; +0.00c a contract over 77 contracts = +0.00 dollars dearer; booked edge at the fill of all its taker fills +1.50 dollars
```

## READ
- **P4-08 size:** not a problem on the recorded books. The deep AAA rung shows about 3,000 lots (p10 500, 96% >= 77 over 406 rung-frames,
  all 7 events) and diesel 1,000+; the replay takes 1% of the displayed lots. The quantity is set by the **cap**: $20 is 20 lots at 0.97,
  not 77; the fill of 77 was the old $75 cap, not depth. On the 2.9% of rung-frames with a thin book the file sends fewer than 20.
  The tail is the opposite of a size issue: a lost event at $20 is about -$19.5.
- **P4-07 / P4-08 overlap:** real but partial. 08 has a rung on 6 of 7 AAA days; both on 3 of 7, always nested, and on 12-29 on the same
  strike. Worst case both lose = $57 at the caps ($37 + $20), one event. Diesel adds nothing to 07 (empty cell).
- **Band swings:** a rung the 08 file passes leaves the band at the next frame in 0.7% of steps; the big swing of 01-01 is not in the
  recorded frames.

## Limits
7 close days, 7 events a series (12-27 to 01-02; near-close frames start 2026-12-26 13:30Z, panel since 2026-12-19): days, not months; rung-frames
are not independent, events and days are the unit and there are 7. Nothing here says the cell pays (the replay's 5 wins on 5 days count nothing,
and a tail bet loses 95c to win 1c). Other bots' takes in the same tick reduce what the broker leaves (`taken` is shared); budget limits
(`subject_loss`, `market_loss`, cash) are not modelled; the 01-02 event is unsettled.
