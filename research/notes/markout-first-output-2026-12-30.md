# `scripts/markout.py`: first output (2026-12-30 06:55Z, Fable improvement run)

Reproduce: `bash scripts/sync_data.sh && python3 scripts/markout.py --brief --min-steps 40` (7 s). The files beside this
note (`markout-first-output-2026-12-30/*.out.txt`) are the runs quoted here. Paper only, read-only on `data/`.

**Nothing here is countable: every cell says `TOO FEW DAYS` (4 of 6 at most; the step rows far from a close are 11 hours
old).** The first cells can reach 6 days on 2027-01-01 (near a close) and 2027-01-04 (far from one). What follows is
what to watch, written down before those days exist.

Window: 10,057 classified volume steps, 12-27 02:01Z to 12-30 06:40Z (3,857 far from a close, from 12-29 19:05Z);
1,477 dropped inside the old spread, 199 one-sided, 11,238 with no book under 200 s old (30-minute frames).
Cents a contract net of each book's fee, mean of the UTC-day means (positive days / days), at +600 s and at the result.

| series | steps | `aggr` +600 | `mk@touch` +600 / result | `join` +600 / result | `mk+1` +600 / result |
|---|---|---|---|---|---|
| KXAAAGASD | 1,008 | -1.24 (0/4) | +0.22 (3/4) / +1.17 (2/3) | -0.68 (2/4) / -0.73 (2/3) | -0.69 (1/3) / -6.59 (2/3) |
| KXGOLDD | 658 | -2.29 (0/3) | -0.09 (1/3) / -0.17 (1/2) | +0.69 (3/3) / +2.53 (2/2) | +0.88 (2/3) / -3.96 (1/2) |
| KXDIESELD | 439 | -1.17 (0/4) | +0.52 (3/4) / +1.95 (2/3) | +0.04 (3/4) / +0.70 (1/3) | +0.12 (2/4) / +1.45 (1/3) |
| KXNATGASD | 589 | -1.52 (0/3) | -2.06 (1/3) / -1.19 (1/2) | -3.68 (0/2) / -0.45 (1/2) | -2.76 (1/3) / -1.10 (1/2) |
| KXWTI | 579 | -0.82 (0/2) | -0.96 (0/2) / -1.14 (1/2) | -1.10 (0/2) / +0.34 (1/2) | -0.96 (1/2) / -4.88 (0/1) |
| KXSILVERD | 326 | -1.77 (0/3) | -0.48 (1/3) / -0.85 (1/2) | -2.25 (0/3) / -5.16 (0/2) | -1.36 (1/3) / +0.03 (1/2) |
| KXBRENTD | 273 | -1.74 (0/3) | -0.34 (1/3) / -3.92 (0/2) | -0.15 (1/3) / -1.00 (1/2) | -0.21 (1/3) / -9.57 (0/2) |
| KXCOPPERD | 141 | -2.97 (0/3) | +1.12 (3/3) / +2.29 (2/2) | +1.82 (3/3) / +8.97 (2/2) | +0.28 (2/3) / +2.31 (2/2) |
| KXAAAGASW | 141 | -1.23 (0/3) | +0.05 (1/3) / +1.23 (1/1) | -0.87 (0/3) / +1.00 (1/1) | +0.17 (1/2) / . |
| KXAAAGASM | 144 | -1.12 (0/2) | -0.15 (1/2) / . | -3.27 (0/2) / . | -1.13 (0/2) / . |

What the table says so far (descriptions of four days, not results):
1. **The taker who prints loses on every ladder on every day** (`aggr` 0 of N days positive on all ten rows, -0.8 to
   -3.0c at +10 min): the flow on these ladders is not informed at a ten-minute horizon; it pays its fee and a little
   more. `follow` and `fade` lose 0.4 to 3.5c on every row (the row's half-spread plus the fee): no taker book here.
2. **The money the taker loses does not reach a quote that improves the touch.** `mk+1` is negative at the mark on
   six of ten ladders (its best is +0.88c) and negative held to the result on five of the eight that have one. On the fuel ladders the incumbent at the touch (`mk@touch`) is
   a little positive (+0.2 to +0.5c at +10 min, +1.2 to +2.0c at the result) and the quote behind the queue (`join`) is
   not: what is paid there is paid to queue priority.
3. **Three cells to watch, none a lead:** KXCOPPERD (every maker book positive on every day so far, 141 steps, 8,414
   contracts: a P7 series), KXDIESELD at the touch, KXGOLDD behind the queue (+0.69c, 3 of 3 days; +2.53c at the
   result on 2 close days). With over a hundred cells on the page, three such rows are what luck prints.
4. The 15-minute platinum and palladium markets: a resting order at the touch is run over (-9.68c and -11.79c held to
   the result, 0 of 4 days positive on both): the 12-29 maker verdict on that family (-19c, t -8.7) has the same sign
   from a different tool.
5. Markets more than 7 days from their close (the state gasoline ladders, 930 steps): every book loses 3 to 17c. Wide
   books, tiny size, no one to trade with.

Reconciliation with the desks' own scripts (same sign in both, different windows and units):
- MAKER-823 (Research): AAA and diesel ladders, old spread 3+ ticks, a quote one tick inside, about +5 min: -1.12c on
  18 units. Here (`--series KXAAAGASD,KXAAAGASW,KXDIESELD,KXDIESELW --by all --split spread --h 120,300,1800 --mark 300
  --from 2026-12-29T19:00`): `mk+1` -0.44c at +300 (real lag 600 s), 70 steps, 2 days.
- P6 flow markout (gold and silver, fade): net -3.97c against a 4.26c wall. Here (`--series` the eight gold and silver
  series `--by all --h 300,600 --mark 300 --from 2026-12-29T19:00`): `fade` -1.67c at +300, 1,439 steps, 2 days.

Caveats (the tool's docstring): one print a step at `last`; the queue of `join` is the size displayed up to 200 s
before; a horizon mark far from a close is the next recorded row (median lag printed); the size a resting quote would
really get is the replay's job (`backtest.py --mode fine --prints`).
