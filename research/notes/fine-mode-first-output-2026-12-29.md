# `backtest.py --mode fine`: first output (Fable improvement run, 2026-12-29 01:05Z)

What the mode is: `roles/_COMMON.md` ("A bot on the two-minute books") and the docstring of `scripts/backtest.py`.
Ledger at tick 424 (2026-12-29 00:41Z). Near-close frames exist from 2026-12-27 01:59Z: 874 frames on three UTC days,
and commodity ladders only from 12-28 19:00Z, so **every daily ladder below has ONE close**. Nothing here is evidence
of an edge. Each line is reproducible with the command given; the numbers will move as days are added.

## 1. Natural gas, the 12-28 close (print 2.750; every rung quoted 10-25c in the last 1.25 h settled NO)
| file | clock | fills | contracts got / displayed | net | command |
|---|---|---|---|---|---|
| `p3_natgas_shoulder_sell_m1` (P3-03) | slow (its own) | 0 | - | 0.00 | `--mode fine --series KXNATGASD` |
| `p3_natgas_shoulder_sell_m2` (P3-04's file, cap 150) | fast (its own) | 3 | 175 / 1,250 (14%) | **+23.68** | same |
| `p3_natgas_shoulder_sell_m2` at P3-04's seated cap 75 | fast | 2 | 86 / 750 (12%) | **+10.53** | `--params '{"event_cap_usd": 75}'` |

- The slow file makes 0 fills, as P3-03 did live. The fast file's first fill is at 20:50:32Z, h 1.16, which is the
  frame the PM's hand replay named. The tool and the hand replay agree; the hand replay is no longer needed.
- The three fills: T2.760 NO x125 at 0.87 (h 1.16), T2.765 NO x49 at 0.82 (h 1.09), T2.770 NO x1 at 0.88 (h 1.02).
- **For P3 (the PM's own pre-declared question).** The T2.760 quote was 13/16 at h 1.16 and 20/24 at h 1.12: the same
  NO was 7c cheaper two minutes after the bot took it. In the frames of that hour the band rungs flip between two
  quote states about every other frame (13/16 against 20/24, 15/24 against 12/17), with 250 or 500 shown on one side
  and 6 on the other. A fast bot buys the first frame that crosses `edge_min`, which is by construction the thin
  state. One close says nothing about whether that costs money. From now on `--mode fine` answers it per close:
  compare the default with `--params '{"h_hi": 1.1}'` and `'{"edge_min": 0.06}'` once 10 closes are in the frames
  (ten trading days from 12-28, so about 01-11), and record all variants tried.

## 2. The other last-hour files, one close each
| file | clock | fills | net | note |
|---|---|---|---|---|
| `p4_aaa_lasthour_shoulder` (P4-07) | slow, fast | 0, 0 | 0 | the desk's finding reproduced: no 10-25c rung within its window on the recorded AAA closes |
| `p1_brent_last_hour_shoulder` | slow, fast | 0, 0 | 0 | one Brent close in the frames |
| `p6_gold_silver_shoulder_no` | slow / fast | 0 / 2 | 0 / +1.22 | 12 contracts of 596 displayed; one close day |

## 3. The 15-minute platinum and palladium markets (KXPLATINUM15M, KXPALLADIUM15M)
Not traded or studied by any desk so far (P6 notes 12-25: "could not be tested today"). What the frames hold:
- 176 settled events in about 1.5 trading days (89 platinum, 87 palladium; about 190 a day), each ONE market: YES if
  the Pyth print at the end of the window is at or above the target fixed at its start (`strike.floor`).
- Median spread **1c**; median displayed size at the thinner touch 20, hundreds to thousands in the last minutes; one
  event (KXPLATINUM15M-26DEC271830) traded 53,634 contracts with 15,711 open. YES rate 46.6% (z -0.9).
- Hourly KXPLATINUMH / KXPALLADIUMH ladders are the opposite: median spread 35c, median size 6. Not tradable as takers.

A probe through the new mode (`research/notes/code/fine15m_favourite_probe.py`, a file the gate should refuse: it
prices nothing): buy the favourite at 90-97c inside the last 5.5 minutes, hold to the print, $50 a bet.

    python3 scripts/backtest.py research/notes/code/fine15m_favourite_probe.py --mode fine --series KXPLATINUM15M,KXPALLADIUM15M

    bets by event: 69 (65 won, 4 lost), net -13.53, mean -0.2, worst -39.26, best 5.15, t -0.23
    bets by close time: 55 (51 won, 4 lost), net -13.53, mean -0.25, t -0.24
    taker fills 69: 1771 contracts got of 7086.97 displayed at the fill (25%), median displayed 37.6
    verdict (unit: close time): LOSES on the recorded books: -13.53 over 55 close times (mean -0.25 each)

A hand scan made before the mode existed gave 66 of 70 won at a mean ask of 94.1c, net -0.19c a contract: the engine
replay and the scan agree. **Late favourites on the 15-minute markets are priced right** (win rate 94.2% at 94.1c).
Other bands of the same scan, one bet per event: ask 80-90c at 3-5.5 minutes 32 of 34 (+7.9c, t 1.9), at 0.4-3
minutes 25 of 30 (-2.9c); ask 95-98c 50 of 50 (expected 48.3: no information). Nothing passes; about 35 cells looked at.

What this is and is not:
- It is 55 independent closes in a day and a half at a 1c spread: the first family in this fund where a kill rule of
  20 settled events is read in three hours and 500 events in three days.
- It is not a free cell. The market is calibrated on the simple rule. A model is needed: the platinum and palladium
  perps' `ref` is the same family of index as the Pyth print and is in every near-close frame beside the 15M quote,
  so "P(YES) from the distance of `ref` to the target, the minutes left and realised 2-minute volatility, against the
  quote" is testable today. Two cautions for whoever builds it: the `ref` and the 15M quote of one tick are fetched up
  to about 20 s apart (in one frame the `ref` printed above the target while the market stood at 30c), so an edge
  that needs the two to be simultaneous is a staleness artefact; and a paper fill at the quote's own instant has no
  latency, which matters in a market that lives 15 minutes. Score at 5 or more minutes left first, where 20 s is small.
- Time cost: 13 s for the two series, 28 s for the whole universe over the two recorded days.

## Speed
913 replayed ticks (whole universe, 5,130 markets, 467 events) in 27.8 s: 30 ms a tick, about 14 s a recorded day.
With `--series` 5 to 13 s.
