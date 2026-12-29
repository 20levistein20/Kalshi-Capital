# A maker on the recorded two-minute books: first output of `--mode fine --prints` (2026-12-29 13:00Z)

Head of Engineering (Fable improvement run). Tool: `scripts/backtest.py --mode fine --prints volume|strict`; prompt
`ops/IMPROVE/prompts/20261229T1300Z-maker-replay-on-volume-steps.md`. Nothing here is a seat or a claim of edge.

## What the option does
The fine frames hold no prints, so until today a resting order never filled in any replay. Every row keeps `vol` and
`last`. Between two frames of one market the step in `vol` is what traded and `last` the price of the last trade; the
replay turns it into one print for the tick, on the side `last` names against the PREVIOUS book (at or under the old
bid: a taker sold YES; at or over the old ask: a taker bought YES; inside the old spread: the side of the mid).
`volume` puts the whole step at `last`, behind the displayed queue; `strict` fills only when the last trade went through
the order's price. Steps between frames more than 300 s apart are trade-through only in both modes.

## 1. Against the real print tape (reproduce: `python3 research/notes/code/synthetic_prints_vs_tape.py`)
The episode tape holds 48,761 real prints on 765 markets. Of 1,829 volume steps between frames at most 200 s apart on
taped markets, the tape is complete (its contracts equal the step within 2%) on 281. On those 281 intervals:
- 127 (45%) hold prints at more than one price or side; the median interval has 3 prints.
- The frame's `last` is the last print's price in 249; the side read from `last` is the last print's side in 228 of 279.
- What a hypothetical resting order could have been hit by (contracts of prints that hit it, before the queue and the
  fund's share), and in how many intervals:

| order | real contracts | volume | strict | real hits | volume (false) | strict (false) |
|---|---|---|---|---|---|---|
| YES bid joining the best bid | 50,561 | 58,053 (115%) | 32,006 (63%) | 151 | 112 (4) | 30 (3) |
| YES bid one tick better | 52,136 | 58,245 (112%) | 58,053 (111%) | 153 | 113 (5) | 112 (4) |
| NO bid joining the best NO bid | 53,400 | 86,290 (162%) | 47,572 (89%) | 191 | 158 (3) | 53 (2) |
| NO bid one tick better | 59,064 | 87,123 (148%) | 86,290 (146%) | 197 | 163 (5) | 158 (3) |

Reading: for an order that JOINS the best price the two rules bracket the truth in contracts (63 to 115%, 89 to 162%).
For an order that IMPROVES it they are one rule and overcount contracts by 11 to 48%, because the whole step is put
on one side. In intervals the volume rule finds about 4 of 5 real hits (74%, 83%) and is wrong about 3% of the time: a
small order is filled a little too rarely, a large one too fully. The sample is the liquid, recorder-followed markets
(AAA gasoline, the 15-minute metals, Brent), not the universe.

## 2. Against a live maker (P8-05, `p8_fastclock_flat_maker.py`, 12-27 00:29Z to 12-29 12:38Z)
| | maker fills | contracts | fees |
|---|---|---|---|
| live ledger | 10 | 50 | 0 |
| `--prints volume` | 7 | 36 | 0 |
| `--prints strict` | 7 | 36 | 0 |
| `--prints volume --perp-lag 1` | 6 | 35 | 0 |

Two of the seven replay fills are the live fills to the lot and the cent, stamped at the next 30-minute frame: copper
T5.54 NO 10 at 0.52 (live 12-27 08:51Z, replay 09:11Z) and copper T5.58 YES 4 at 0.42 (live 18:28Z, replay 18:57Z).
The rest differ for reasons that are limits of the replay, not noise: it starts flat while the live bot carried WTI
inventory into the window (so the replay quotes and fills WTI rungs the live bot was full on); and every live fill in
the window was more than 3 h from its close, where the replay sees the market every 30 minutes and counts only a
trade-through (the two natgas fills of 12-28 03Z and the Brent fill of 12-29 03Z are not found). The file improves
the bid, so volume and strict are the same run. Net at settlement: replay +$3.07 on one close day, live +$17.20 on
its 12-28 closes: neither is evidence of anything.

P8's two mutants on the same window (`--prints volume`, both improve the bid):
- `p8_fastclock_flat_maker_m2.py` (P8-06, inventory skew): 6 fills, 29 contracts, -$1.41: the parent's fills less one.
- `p8_fastclock_flat_maker_m3.py` (MAKER-821, rungs 3-4, READY TO SEAT): **1 fill, 1 contract** in 2.5 days. The
  quant's eligibility study expected lower flow than the parent; the replay says close to none. A seat would test the
  idle rule, not a markout.

## 3. A passive maker on the 15-minute platinum and palladium markets: closed with a number
`research/notes/code/fine15m_maker_probe.py` (a probe, not a candidate): 10 lots post-only at the best YES bid and at
the best NO bid while the market has 3 to 13 minutes left and its mid is 25 to 75c, re-posted every tick, held to the
print, at most 20 a side. 264 events on the recorded books of 12-27 to 12-29:

| | fills | contracts | net | events won/lost | close times | t (close times) |
|---|---|---|---|---|---|---|
| `--prints volume` | 247 | 2,470 | -$466.10 | 21 / 99 | 77 | -8.72 |
| `--prints strict` | 237 | 2,370 | -$472.80 | 20 / 100 | 77 | -8.97 |

About 19 to 20c lost per contract at a zero fee, in both modes, in both halves (out-of-sample half -$338), on both
metals (palladium t -7.2, platinum t -5.8). The strict run, which fills only on a trade-through, makes 237 fills
against 247: a bid that stands for two minutes in a market that settles in ten is filled when the index has already
left it and rarely when it has not. With P6's result
on the taker side (the perp-ref model wins only with an index newer than the quote) the 15-minute metals are closed
for a two-minute engine on both sides; what is left is the taker re-test on honest clocks (500+ events by about 12-31).

## What the replay cannot say
One print per market per tick (no path inside two minutes); the step includes the trades of the 10 to 25 s before the
order could have rested; far from the close only trade-throughs at 30-minute resolution; your own quote would have
changed the flow; no cancel latency. It turns "the only test is a live seat" into a first screen in a minute: a maker
that loses here, in both modes, does not need a seat to be refused; one that wins here still needs the seat.
